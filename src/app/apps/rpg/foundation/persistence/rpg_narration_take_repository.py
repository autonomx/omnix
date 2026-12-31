"""Another take of a turn's narration (takes-inspector-pacing-settings.md, part 1; migration 0234).

Four tables beside the campaign, none of them its state: the latest turn's request as its first telling was sent it,
the takes asked for since, which telling the turn shows, and what counts toward the hour's model budget. A take number
is reserved by its row under the primary key, one written at a time, under a lease by the database's clock. The next
turn's commit fixes the choice in its own transaction (``settle``); after it nothing changes what that turn shows.

Every ``turn_id`` is the interaction's own id, as in ``omnix_rpg_narrative_responses``. The repository keeps JSON and
knows nothing of narration: who may ask, and what a take must pass, is ``session/narration_takes.py``.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from app.apps.rpg.foundation.safe_values import canonical_json as _json
from app.persistence.keyset import keyset_rows

FIRST_TELLING = 1
LAST_TAKE = 5
LEASE_SECONDS = 120
USAGE_KEPT_SECONDS = 7_200  # past the budget's window, which is an hour


class PostgresRpgNarrationTakeRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    # --- the first telling ---------------------------------------------------------------------------------------

    def keep_request(self, context: Any, *, campaign_id: str, turn_id: str, revision: int, request: Mapping[str, Any],
                     default_profile: str, identity_hash: str, evidence: Sequence[Mapping[str, Any]],
                     evidence_hash: str, linked_entry_ids: Iterable[str]) -> bool:
        """What the turn's first telling was asked for; False when the campaign has moved on since the turn. The
        campaign's row is held, so the next commit either sees this row and deletes it or has already happened."""
        if self._head(context, campaign_id, lock="FOR SHARE") != revision:
            return False
        return self.connection.execute(
            """INSERT INTO omnix_rpg_narration_take_requests (
                   workspace_id, campaign_id, turn_id, revision, request_jsonb, default_profile_jsonb, identity_hash,
                   evidence_jsonb, evidence_hash, linked_entry_ids)
               VALUES (%s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s::jsonb, %s, %s) ON CONFLICT DO NOTHING""",
            (context.workspace_id, campaign_id, turn_id, revision, _json(request), _json(default_profile),
             identity_hash, _json(list(evidence)), evidence_hash, list(linked_entry_ids))).rowcount == 1

    def _head(self, context: Any, campaign_id: str, *, lock: str = "") -> int | None:
        row = self.connection.execute(
            f"SELECT revision FROM omnix_rpg_campaigns WHERE workspace_id = %s AND id = %s {lock}",
            (context.workspace_id, campaign_id)).fetchone()
        return int(row[0]) if row is not None else None

    def request(self, context: Any, campaign_id: str, turn_id: str, *, whole: bool = False) -> dict[str, Any] | None:
        """The turn's kept request while the turn is the campaign's latest; ``whole``: with what a take is written from."""
        pieces = ", request_jsonb, default_profile_jsonb, identity_hash, evidence_jsonb, evidence_hash" if whole else ""
        row = self.connection.execute(
            f"""SELECT asked.revision, asked.linked_entry_ids{pieces}
                  FROM omnix_rpg_narration_take_requests AS asked
                  JOIN omnix_rpg_campaigns AS campaign
                    ON campaign.workspace_id = asked.workspace_id AND campaign.id = asked.campaign_id
                   AND campaign.revision = asked.revision
                 WHERE asked.workspace_id = %s AND asked.campaign_id = %s AND asked.turn_id = %s""",
            (context.workspace_id, campaign_id, turn_id)).fetchone()
        if row is None:
            return None
        found = {"revision": int(row[0]), "linked_entry_ids": list(row[1] or ())}
        return {**found, "request": row[2], "default_profile": row[3], "identity_hash": row[4], "evidence": row[5],
                "evidence_hash": row[6]} if whole else found

    def latest_turn(self, context: Any, campaign_id: str) -> tuple[str, bool]:
        """The interaction that made the campaign's revision, and whether its words were committed with it (the stored
        turn then names its response)."""
        row = self.connection.execute(
            """SELECT interaction.event_jsonb->>'interaction_id', turn.compact_response::jsonb ? 'canonical_narrative'
                 FROM omnix_rpg_campaigns AS campaign
                 JOIN omnix_rpg_interactions AS interaction
                   ON interaction.workspace_id = campaign.workspace_id AND interaction.campaign_id = campaign.id
                  AND interaction.state_revision = campaign.revision
                 JOIN omnix_rpg_turns AS turn
                   ON turn.workspace_id = interaction.workspace_id AND turn.id = interaction.turn_id
                WHERE campaign.workspace_id = %s AND campaign.id = %s""", (context.workspace_id, campaign_id)).fetchone()
        return (str(row[0] or ""), bool(row[1])) if row is not None else ("", False)

    # --- a take ---------------------------------------------------------------------------------------------------

    def reserve(self, context: Any, *, campaign_id: str, turn_id: str, style: str) -> dict[str, Any]:
        """The turn's next take number, ``{"take": n}``, or why there is none, ``{"refused": code}``."""
        head = self._head(context, campaign_id, lock="FOR SHARE")
        asked = self.connection.execute(  # held, so two requests take their numbers one after the other
            """SELECT revision FROM omnix_rpg_narration_take_requests
                WHERE workspace_id = %s AND campaign_id = %s AND turn_id = %s FOR UPDATE""",
            (context.workspace_id, campaign_id, turn_id)).fetchone()
        if head is None or asked is None or int(asked[0]) != head:
            return {"refused": "not_takeable"}
        key = (context.workspace_id, campaign_id, turn_id)
        self.connection.execute(
            """UPDATE omnix_rpg_narration_takes SET status = 'failed', finished_at = CURRENT_TIMESTAMP
                WHERE workspace_id = %s AND campaign_id = %s AND turn_id = %s AND status = 'writing'
                  AND lease_until <= CURRENT_TIMESTAMP""", key)  # whoever wrote it is gone
        last, writing = self.connection.execute(
            """SELECT coalesce(max(take), 1), count(*) FILTER (WHERE status = 'writing')
                 FROM omnix_rpg_narration_takes WHERE workspace_id = %s AND campaign_id = %s AND turn_id = %s""",
            key).fetchone()
        if writing:
            return {"refused": "take_being_written"}
        if int(last) >= LAST_TAKE:
            return {"refused": "no_takes_left"}
        owner = self.connection.execute("SELECT owner_user_id FROM omnix_rpg_campaigns WHERE workspace_id = %s AND id = %s",
                                        key[:2]).fetchone()[0]
        row = self.connection.execute(
            """INSERT INTO omnix_rpg_narration_takes (
                   workspace_id, campaign_id, turn_id, take, revision, owner_id, status, lease_until, style)
               VALUES (%s, %s, %s, %s, %s, %s, 'writing', CURRENT_TIMESTAMP + make_interval(secs => %s), %s)
               ON CONFLICT DO NOTHING RETURNING take""",
            (*key, int(last) + 1, head, owner, LEASE_SECONDS, style)).fetchone()
        if row is None:
            return {"refused": "take_being_written"}
        self.connection.execute(
            "INSERT INTO omnix_rpg_narration_take_usage (workspace_id, owner_id, campaign_id) VALUES (%s, %s, %s)",
            (context.workspace_id, owner, campaign_id))
        self.connection.execute(
            """DELETE FROM omnix_rpg_narration_take_usage
                WHERE workspace_id = %s AND created_at < CURRENT_TIMESTAMP - make_interval(secs => %s)""",
            (context.workspace_id, USAGE_KEPT_SECONDS))
        return {"take": int(row[0]), "revision": head}

    def finish(self, context: Any, *, campaign_id: str, turn_id: str, take: int, response: Mapping[str, Any] | None,
               content_hash: str = "", idle: bool = True) -> str:
        """Settle a written take: ``ready`` with its response, ``late`` when the turn is no longer the latest one, its
        choice is fixed or a turn is running (not ``idle``), ``failed`` without a response or once its lease was
        taken back, ``gone`` when the next commit has deleted its row. Only ``ready`` keeps the words."""
        head = self._head(context, campaign_id, lock="FOR SHARE")
        row = self.connection.execute(
            """SELECT status, revision FROM omnix_rpg_narration_takes
                WHERE workspace_id = %s AND campaign_id = %s AND turn_id = %s AND take = %s FOR UPDATE""",
            (context.workspace_id, campaign_id, turn_id, take)).fetchone()
        if row is None:
            return "gone"
        if row[0] != "writing":
            return "failed"
        fixed = self.connection.execute(
            """SELECT 1 FROM omnix_rpg_narration_choice WHERE workspace_id = %s AND campaign_id = %s AND turn_id = %s
                  AND fixed_at IS NOT NULL""", (context.workspace_id, campaign_id, turn_id)).fetchone()
        if response is None:
            status = "failed"
        elif not idle or fixed is not None or head != int(row[1]):
            status = "late"
        else:
            status = "ready"
        ready = status == "ready"
        self.connection.execute(
            """UPDATE omnix_rpg_narration_takes
                  SET status = %s, response_jsonb = %s::jsonb, content_hash = %s, lease_until = NULL,
                      finished_at = CURRENT_TIMESTAMP
                WHERE workspace_id = %s AND campaign_id = %s AND turn_id = %s AND take = %s""",
            (status, _json(response) if ready else None, content_hash if ready else None, context.workspace_id,
             campaign_id, turn_id, take))
        return status

    def takes(self, context: Any, campaign_id: str, turn_id: str) -> list[dict[str, Any]]:
        """The turn's takes after the first, in order; one whose lease has run out reads as failed."""
        rows = self.connection.execute(
            """SELECT take, CASE WHEN status = 'writing' AND lease_until <= CURRENT_TIMESTAMP THEN 'failed'
                                 ELSE status END, style, response_jsonb
                 FROM omnix_rpg_narration_takes
                WHERE workspace_id = %s AND campaign_id = %s AND turn_id = %s ORDER BY take LIMIT %s""",
            (context.workspace_id, campaign_id, turn_id, LAST_TAKE)).fetchall()
        return [{"take": int(row[0]), "status": str(row[1]), "style": str(row[2]), "response": row[3]} for row in rows]

    # --- the choice ----------------------------------------------------------------------------------------------

    def choose(self, context: Any, *, campaign_id: str, turn_id: str, take: int) -> str:
        """Show ``take`` for the turn: ``chosen``, or why not (``not_takeable``, ``take_not_ready``, ``fixed``)."""
        head = self._head(context, campaign_id, lock="FOR SHARE")
        key = (context.workspace_id, campaign_id, turn_id)
        asked = self.connection.execute(
            """SELECT revision, linked_entry_ids FROM omnix_rpg_narration_take_requests
                WHERE workspace_id = %s AND campaign_id = %s AND turn_id = %s""", key).fetchone()
        if asked is None or int(asked[0]) != head:
            return "not_takeable"
        if take != FIRST_TELLING and self.connection.execute(
                """SELECT 1 FROM omnix_rpg_narration_takes WHERE workspace_id = %s AND campaign_id = %s
                      AND turn_id = %s AND take = %s AND status = 'ready'""", (*key, take)).fetchone() is None:
            return "take_not_ready"
        row = self.connection.execute(
            """INSERT INTO omnix_rpg_narration_choice AS choice (
                   workspace_id, campaign_id, turn_id, take, revision, linked_entry_ids)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (workspace_id, campaign_id, turn_id) DO UPDATE SET take = EXCLUDED.take
                WHERE choice.fixed_at IS NULL RETURNING take""", (*key, take, head, list(asked[1] or ()))).fetchone()
        return "chosen" if row is not None else "fixed"

    def settle(self, context: Any, campaign_id: str) -> None:
        """The next turn commits, in this transaction: the turn that could be told again keeps the telling it shows,
        its request and its other takes go. Nothing to do when no turn could."""
        self.connection.execute(
            """WITH asked AS (
                   DELETE FROM omnix_rpg_narration_take_requests WHERE workspace_id = %s AND campaign_id = %s
                   RETURNING workspace_id, campaign_id, turn_id, revision, linked_entry_ids),
               told AS (
               INSERT INTO omnix_rpg_narration_choice (
                   workspace_id, campaign_id, turn_id, take, revision, linked_entry_ids, fixed_at)
               SELECT workspace_id, campaign_id, turn_id, 1, revision, linked_entry_ids, CURRENT_TIMESTAMP FROM asked
               ON CONFLICT (workspace_id, campaign_id, turn_id) DO UPDATE
                  SET linked_entry_ids = EXCLUDED.linked_entry_ids, fixed_at = EXCLUDED.fixed_at
               RETURNING workspace_id, campaign_id, turn_id, take)
               DELETE FROM omnix_rpg_narration_takes AS other USING told
                WHERE other.workspace_id = told.workspace_id AND other.campaign_id = told.campaign_id
                  AND other.turn_id = told.turn_id AND other.take <> told.take""",
            (context.workspace_id, campaign_id))

    def choice(self, context: Any, campaign_id: str, turn_id: str) -> int:
        row = self.connection.execute(
            """SELECT take FROM omnix_rpg_narration_choice WHERE workspace_id = %s AND campaign_id = %s
                  AND turn_id = %s""", (context.workspace_id, campaign_id, turn_id)).fetchone()
        return int(row[0]) if row is not None else FIRST_TELLING

    def chosen(self, context: Any, campaign_id: str, turn_ids: Sequence[str]) -> dict[str, dict[str, Any]]:
        """The chosen take's response of each turn that shows one; a turn showing its first telling is left out."""
        rows = self.connection.execute(
            """SELECT choice.turn_id, take.response_jsonb FROM omnix_rpg_narration_choice AS choice
                 JOIN omnix_rpg_narration_takes AS take
                   ON take.workspace_id = choice.workspace_id AND take.campaign_id = choice.campaign_id
                  AND take.turn_id = choice.turn_id AND take.take = choice.take AND take.status = 'ready'
                WHERE choice.workspace_id = %s AND choice.campaign_id = %s AND choice.turn_id = ANY(%s)
                LIMIT %s""",
            (context.workspace_id, campaign_id, list(turn_ids), len(turn_ids))).fetchall()
        return {str(row[0]): dict(row[1]) for row in rows}

    def linked(self, context: Any, campaign_id: str, turn_id: str) -> tuple[list[str], int] | None:
        """The lore entries the turn's first telling linked, and the revision the turn left; None when never kept."""
        row = self.connection.execute(
            """SELECT linked_entry_ids, revision FROM omnix_rpg_narration_choice
                WHERE workspace_id = %s AND campaign_id = %s AND turn_id = %s
               UNION ALL
               SELECT linked_entry_ids, revision FROM omnix_rpg_narration_take_requests
                WHERE workspace_id = %s AND campaign_id = %s AND turn_id = %s LIMIT 1""",
            (context.workspace_id, campaign_id, turn_id) * 2).fetchone()
        return (list(row[0] or ()), int(row[1])) if row is not None else None

    # --- a campaign moved ----------------------------------------------------------------------------------------

    def exported(self, context: Any, campaign_id: str) -> list[dict[str, Any]]:
        """The turns that show another take than their first telling, oldest first, each with its words."""
        rows = keyset_rows(
            self.connection,
            """SELECT choice.turn_id, choice.take, choice.revision, choice.linked_entry_ids, take.style,
                      take.response_jsonb
                 FROM omnix_rpg_narration_choice AS choice
                 JOIN omnix_rpg_narration_takes AS take
                   ON take.workspace_id = choice.workspace_id AND take.campaign_id = choice.campaign_id
                  AND take.turn_id = choice.turn_id AND take.take = choice.take AND take.status = 'ready'
                WHERE choice.workspace_id = %s AND choice.campaign_id = %s""",
            (context.workspace_id, campaign_id), key=("revision", "turn_id"))
        return [{"turn_id": str(row[0]), "take": int(row[1]), "revision": int(row[2]),
                 "linked_entry_ids": list(row[3] or ()), "style": str(row[4]), "response": row[5]} for row in rows]

    def put_imported(self, context: Any, campaign_id: str, row: Mapping[str, Any], *, content_hash: str) -> None:
        """A moved campaign's turn with the take it shows, fixed: an imported turn is never told again."""
        key = (context.workspace_id, campaign_id, str(row["turn_id"]), int(row["take"]), int(row["revision"]))
        self.connection.execute(
            """INSERT INTO omnix_rpg_narration_takes (workspace_id, campaign_id, turn_id, take, revision, owner_id,
                   status, style, response_jsonb, content_hash, finished_at)
               VALUES (%s, %s, %s, %s, %s, %s, 'ready', %s, %s::jsonb, %s, CURRENT_TIMESTAMP) ON CONFLICT DO NOTHING""",
            (*key, context.user_id, str(row.get("style") or ""), _json(row["response"]), content_hash))
        self.connection.execute(
            """INSERT INTO omnix_rpg_narration_choice (workspace_id, campaign_id, turn_id, take, revision,
                   linked_entry_ids, fixed_at)
               VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP) ON CONFLICT DO NOTHING""",
            (*key, [str(entry) for entry in row.get("linked_entry_ids") or ()]))


__all__ = ["FIRST_TELLING", "LAST_TAKE", "LEASE_SECONDS", "USAGE_KEPT_SECONDS", "PostgresRpgNarrationTakeRepository"]
