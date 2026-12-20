"""Chatter's conversations and whose turn it is to write one (docs/rpg/design/npc-chatter.md, 8 and 10; migration 0235).

Two tables beside the campaign, neither of them its state. **One at a time is the claim's promise**: one statement
takes it, only when none is running (one left by a crash lapses) and the last began long enough ago, and gives it a
number one higher than the last. What a claim wrote is stored only while that number is still the campaign's and the
campaign is still at the revision it began with. Every time is the database's, so server processes agree.
"""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

from app.persistence.tenant import TenantContext

LAPSES_SECONDS = 15  # a claim left by a crash
APART_SECONDS = 8  # between the starts of two conversations
KEPT_WITH_LINES = 40
HOUR_SECONDS = 3600
FIRST_WAIT_SECONDS, LONGEST_WAIT_SECONDS = 20, 600  # after a failure, twice as long each time


def wait_after(failures: int) -> int:
    """How long chatter rests after this many failures in a row."""
    return min(LONGEST_WAIT_SECONDS, FIRST_WAIT_SECONDS * 2 ** min(10, max(0, failures - 1))) if failures > 0 else 0


def _rows(value: Any) -> list[Any]:
    if isinstance(value, str):
        value = json.loads(value)
    return list(value) if isinstance(value, list) else []


class PostgresRpgChatterRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    # -- the claim --------------------------------------------------------------------------------------------------

    def state(self, context: TenantContext, campaign_id: str) -> dict[str, Any]:
        """The campaign's claim and rests: ``busy`` while one is being written, ``too_soon`` just after one began,
        ``pause`` the seconds left of a wait after failures."""
        row = self.connection.execute(
            "SELECT claim, running AND claimed_at > clock_timestamp() - make_interval(secs => %s),"
            " claimed_at > clock_timestamp() - make_interval(secs => %s), pairs_jsonb, failures, failure,"
            " EXTRACT(EPOCH FROM clock_timestamp() - failed_at)"
            " FROM omnix_rpg_chatter_state WHERE workspace_id = %s AND campaign_id = %s",
            (LAPSES_SECONDS, APART_SECONDS, context.workspace_id, campaign_id)).fetchone()
        if row is None:
            return {"claim": 0, "busy": False, "too_soon": False, "pairs": {}, "pause": 0, "failure": ""}
        failures = int(row[4])
        pause = max(0, round(wait_after(failures) - float(row[6] or 0))) if failures else 0
        return {"claim": int(row[0]), "busy": bool(row[1]), "too_soon": bool(row[2]), "pairs": dict(row[3] or {}),
                "pause": pause, "failure": str(row[5]) if pause else ""}

    def claim(self, context: TenantContext, campaign_id: str, *, after: int, pairs: Mapping[str, Any], revision: int,
              plan: Mapping[str, Any]) -> int | None:
        """Claim the campaign's chatter and open the attempt's row: the claim's number, or None when somebody else has
        it or had it since ``after``. The caller commits before it calls the model."""
        row = self.connection.execute(
            "INSERT INTO omnix_rpg_chatter_state AS held (workspace_id, campaign_id, claim, claimed_at, running, pairs_jsonb)"
            " VALUES (%s, %s, 1, clock_timestamp(), TRUE, %s::jsonb)"
            " ON CONFLICT (workspace_id, campaign_id) DO UPDATE SET claim = held.claim + 1,"
            "   claimed_at = clock_timestamp(), running = TRUE, pairs_jsonb = EXCLUDED.pairs_jsonb"
            " WHERE held.claim = %s AND (held.claimed_at IS NULL OR"
            "   (held.claimed_at <= clock_timestamp() - make_interval(secs => %s)"
            "    AND (NOT held.running OR held.claimed_at <= clock_timestamp() - make_interval(secs => %s))))"
            " RETURNING claim",
            (context.workspace_id, campaign_id, json.dumps(dict(pairs)), int(after), APART_SECONDS, LAPSES_SECONDS),
        ).fetchone()
        if row is None or int(row[0]) != int(after) + 1:
            return None
        self.connection.execute(
            "INSERT INTO omnix_rpg_chatter (workspace_id, campaign_id, claim, user_id, revision, place_id, speakers_jsonb,"
            " subject, about, thread, called_at) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, clock_timestamp())",
            (context.workspace_id, campaign_id, int(row[0]), str(context.user_id or "")[:200], int(revision),
             str(plan.get("place_id") or "")[:300], json.dumps(list(plan.get("speakers") or ())),
             str(plan.get("subject") or "")[:60], str(plan.get("about") or "")[:300], int(plan.get("thread") or 1)))
        return int(row[0])

    def rest(self, context: TenantContext, campaign_id: str, pairs: Mapping[str, Any]) -> None:
        """A conversation was due and nobody could have it: who still rests after that."""
        self.connection.execute(
            "UPDATE omnix_rpg_chatter_state SET pairs_jsonb = %s::jsonb WHERE workspace_id = %s AND campaign_id = %s",
            (json.dumps(dict(pairs)), context.workspace_id, campaign_id))

    def stands(self, context: TenantContext, campaign_id: str, *, claim: int, revision: int, lock: bool = False) -> bool:
        """Whether the claim is still the campaign's and the campaign still at the revision it began with. With
        ``lock`` neither changes until the transaction ends."""
        held = " FOR SHARE OF campaign" if lock else ""
        row = self.connection.execute(
            "SELECT 1 FROM omnix_rpg_chatter_state AS held JOIN omnix_rpg_campaigns AS campaign"
            "   ON campaign.workspace_id = held.workspace_id AND campaign.id = held.campaign_id"
            " WHERE held.workspace_id = %s AND held.campaign_id = %s AND held.claim = %s AND held.running"
            f"  AND campaign.revision = %s{held}",
            (context.workspace_id, campaign_id, int(claim), int(revision))).fetchone()
        return row is not None

    def revision(self, context: TenantContext, campaign_id: str) -> int | None:
        row = self.connection.execute("SELECT revision FROM omnix_rpg_campaigns WHERE workspace_id = %s AND id = %s",
                                      (context.workspace_id, campaign_id)).fetchone()
        return int(row[0]) if row is not None else None

    # -- what came of it --------------------------------------------------------------------------------------------

    def settle(self, context: TenantContext, campaign_id: str, claim: int, *, outcome: str, detail: str = "",
               lines: Sequence[Mapping[str, Any]] | None = None, called: bool = True, usage: Mapping[str, Any] | None = None,
               pairs: Mapping[str, Any] | None = None, failure: str | None = None) -> None:
        """End the attempt and let go of the claim if it is still this one's. ``failure``: what went wrong (it counts
        toward the next wait), "" when the model answered (the wait is over), None when neither is known."""
        used = dict(usage or {})
        self.connection.execute(
            "UPDATE omnix_rpg_chatter SET outcome = %s, detail = %s, lines_jsonb = %s::jsonb,"
            " called_at = CASE WHEN %s THEN called_at END, prompt_tokens = %s, completion_tokens = %s, tokens_estimated = %s"
            " WHERE workspace_id = %s AND campaign_id = %s AND claim = %s",
            (outcome, detail[:300], json.dumps([dict(line) for line in lines]) if lines is not None else None, called,
             int(used.get("prompt_tokens") or 0), int(used.get("completion_tokens") or 0), bool(used.get("estimated")),
             context.workspace_id, campaign_id, int(claim)))
        self.connection.execute(
            "UPDATE omnix_rpg_chatter_state SET running = FALSE, pairs_jsonb = COALESCE(%s::jsonb, pairs_jsonb),"
            " failures = CASE WHEN %s::text IS NULL THEN failures WHEN %s::text = '' THEN 0 ELSE LEAST(failures + 1, 100) END,"
            " failed_at = CASE WHEN COALESCE(%s::text, '') = '' THEN failed_at ELSE clock_timestamp() END,"
            " failure = COALESCE(%s::text, failure) WHERE workspace_id = %s AND campaign_id = %s AND claim = %s",
            (json.dumps(dict(pairs)) if pairs is not None else None, failure, failure, failure,
             failure[:60] if failure is not None else None, context.workspace_id, campaign_id, int(claim)))
        self.connection.execute(
            "DELETE FROM omnix_rpg_chatter WHERE workspace_id = %s AND campaign_id = %s"
            " AND created_at < clock_timestamp() - make_interval(secs => %s) AND claim NOT IN ("
            "   SELECT claim FROM omnix_rpg_chatter WHERE workspace_id = %s AND campaign_id = %s"
            "    AND lines_jsonb IS NOT NULL ORDER BY claim DESC LIMIT %s)",
            (context.workspace_id, campaign_id, HOUR_SECONDS, context.workspace_id, campaign_id, KEPT_WITH_LINES))

    def empty(self, context: TenantContext, campaign_id: str) -> None:
        """An undo, or a return to a save point: nothing anyone said is kept, and what was spent still is."""
        self.connection.execute(
            "UPDATE omnix_rpg_chatter SET lines_jsonb = NULL, speakers_jsonb = '[]'::jsonb, subject = '', about = '',"
            " outcome = CASE WHEN outcome = 'written' THEN 'undone' ELSE outcome END"
            " WHERE workspace_id = %s AND campaign_id = %s", (context.workspace_id, campaign_id))
        self.connection.execute(
            "UPDATE omnix_rpg_chatter_state SET pairs_jsonb = '{}'::jsonb WHERE workspace_id = %s AND campaign_id = %s",
            (context.workspace_id, campaign_id))

    # -- reading ----------------------------------------------------------------------------------------------------

    def recent(self, context: TenantContext, campaign_id: str, *, limit: int = KEPT_WITH_LINES,
               place_id: str | None = None) -> list[dict[str, Any]]:
        """The kept conversations, oldest first; those at ``place_id`` alone when it is given."""
        where, values = (" AND place_id = %s", [place_id]) if place_id is not None else ("", [])
        found = self.connection.execute(
            "SELECT claim, revision, place_id, speakers_jsonb, subject, about, thread, lines_jsonb"
            f" FROM omnix_rpg_chatter WHERE workspace_id = %s AND campaign_id = %s AND lines_jsonb IS NOT NULL{where}"
            " ORDER BY claim DESC LIMIT %s",
            (context.workspace_id, campaign_id, *values, max(1, min(int(limit), KEPT_WITH_LINES)))).fetchall()
        return [{"id": int(row[0]), "revision": int(row[1]), "place_id": str(row[2]), "speakers": _rows(row[3]),
                 "subject": str(row[4]), "about": str(row[5]), "thread": int(row[6]), "lines": _rows(row[7])}
                for row in reversed(found)]

    def last_hour(self, context: TenantContext, campaign_id: str) -> dict[str, Any]:
        """The campaign's calls and tokens of the last hour; ``estimated`` when a figure was worked out, not given."""
        row = self.connection.execute(
            "SELECT COUNT(*), COALESCE(SUM(prompt_tokens + completion_tokens), 0), COALESCE(BOOL_OR(tokens_estimated), FALSE)"
            " FROM omnix_rpg_chatter WHERE workspace_id = %s AND campaign_id = %s"
            " AND called_at > clock_timestamp() - make_interval(secs => %s)",
            (context.workspace_id, campaign_id, HOUR_SECONDS)).fetchone()
        return {"calls": int(row[0]), "tokens": int(row[1]), "estimated": bool(row[2])}

    def calls_by_user(self, context: TenantContext, *, lock: bool = False) -> int:
        """The caller's chatter calls of the last hour, over all their campaigns: a guest's ceiling counts these. With
        ``lock`` their other campaigns' claims wait until this transaction ends, so that each sees the last one's."""
        if lock:
            self.connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                                    (f"rpg-chatter-calls:{context.workspace_id}:{context.user_id or ''}",))
        row = self.connection.execute(
            "SELECT COUNT(*) FROM omnix_rpg_chatter WHERE workspace_id = %s AND user_id = %s"
            " AND called_at > clock_timestamp() - make_interval(secs => %s)",
            (context.workspace_id, str(context.user_id or ""), HOUR_SECONDS)).fetchone()
        return int(row[0])


__all__ = ["APART_SECONDS", "KEPT_WITH_LINES", "LAPSES_SECONDS", "PostgresRpgChatterRepository", "wait_after"]
