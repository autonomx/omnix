"""The prompt inspector's records in play (takes-inspector-pacing-settings.md, part 2; migration 0232).

``omnix_rpg_model_call_records`` holds one row a model call, inserted whole and never updated. The insert keeps the
bounds itself (Q-559), by the database's clock, in its own transaction: the campaign's last ``KEEPS_TURNS`` turns,
``KEEPS_DAYS`` days, ``KEEPS_ROWS`` rows a workspace, and ``RECORD_BYTES`` a record (a longer text is cut with a
marker saying how much). A record of a campaign that names no turn (a job's, a refused turn's) is tied to the turn it
followed: the latest at its revision, or the latest there is. Nothing reads a record to decide anything in play.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from typing import Any

KEEPS_TURNS = 30
KEEPS_DAYS = 7
KEEPS_ROWS = 10_000
RECORD_BYTES = 256 * 1024
BEFORE_FIRST_TURN = "before-the-first-turn"  # what the calls of a campaign with no turn yet are listed and read under
_FIELDS = ("request", "parts", "result", "outcome")
_NUL = re.compile(r"(?<!\\)((?:\\\\)*)\\u0000")  # an escaped NUL, and not a written backslash before "u0000"


def _encoded(value: Any) -> str:
    """JSON as JSONB takes it: no NUL, no lone surrogate."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)
    return _NUL.sub(r"\1", text).encode("utf-8", "replace").decode("utf-8")


def _cut(value: Any, most: int) -> Any:
    if isinstance(value, str):
        return value if len(value) <= most else f"{value[:most]}… [cut: {len(value) - most} more characters]"
    if isinstance(value, Mapping):
        return {str(key): _cut(item, most) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_cut(item, most) for item in value]
    return value


def bounded(record: Mapping[str, Any], limit: int = RECORD_BYTES) -> dict[str, Any]:
    """The record's JSON fields within ``limit`` bytes: its longest texts cut, every cut marked with its length."""
    fields = {name: record.get(name) for name in _FIELDS}
    most = limit
    while len(_encoded(fields).encode("utf-8")) > limit:
        most //= 2
        if most < 64:  # more rows than text: say so rather than keep a piece that looks whole
            return {**{name: None for name in _FIELDS}, "request": {"cut": "too many pieces to keep"}, "parts": [],
                    "outcome": record.get("outcome")}
        fields = {name: _cut(record.get(name), most) for name in _FIELDS}
    return fields


def switched_on(connection: Any, workspace_id: str) -> bool:
    row = connection.execute("SELECT enabled FROM omnix_rpg_prompt_inspector WHERE workspace_id = %s",
                             (workspace_id,)).fetchone()
    return bool(row and row[0])


class PostgresRpgModelCallRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def enabled(self, context: Any) -> bool:
        return switched_on(self.connection, context.workspace_id)

    def switch(self, context: Any, enabled: bool) -> None:
        self.connection.execute(
            """INSERT INTO omnix_rpg_prompt_inspector (workspace_id, enabled) VALUES (%s, %s)
               ON CONFLICT (workspace_id) DO UPDATE SET enabled = EXCLUDED.enabled, updated_at = CURRENT_TIMESTAMP""",
            (context.workspace_id, bool(enabled)))

    def insert(self, context: Any, record: Mapping[str, Any]) -> int | None:
        """Keep ``record`` (``ModelCallRecord.as_dict``) and the bounds with it; None while the switch is off."""
        if not switched_on(self.connection, context.workspace_id):
            return None
        campaign_id, turn_id, revision = self._belongs(context, record)
        fields = bounded(record)
        row = self.connection.execute(
            """INSERT INTO omnix_rpg_model_call_records (
                   workspace_id, campaign_id, turn_id, revision, kind, prompt_id, prompt_version, request_jsonb,
                   parts_jsonb, result_jsonb, outcome_jsonb, route, latency_ms, tokens_in, tokens_out)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb, %s, %s, %s, %s)
               RETURNING id""",
            (context.workspace_id, campaign_id, turn_id, revision, str(record.get("kind") or "provider")[:80],
             str(record.get("prompt_id") or "")[:200], str(record.get("prompt_version") or "")[:80],
             _encoded(fields["request"] or {}), _encoded(fields["parts"] or []),
             _encoded(fields["result"]) if fields["result"] is not None else None,
             _encoded(fields["outcome"] or {"outcome": "unknown"}), str(record.get("route") or "")[:200],
             record.get("latency_ms"), record.get("tokens_in"), record.get("tokens_out"))).fetchone()
        self._keep_bounds(context, campaign_id)
        return int(row[0])

    def _belongs(self, context: Any, record: Mapping[str, Any]) -> tuple[str | None, str | None, int | None]:
        """The campaign (None for one never stored), and the turn the call belongs to or followed."""
        campaign_id = str(record.get("campaign_id") or "") or None
        if campaign_id is None or self.connection.execute(
                "SELECT 1 FROM omnix_rpg_campaigns WHERE workspace_id = %s AND id = %s",
                (context.workspace_id, campaign_id)).fetchone() is None:
            return None, None, None
        revision = record.get("revision")
        if record.get("turn_id") and isinstance(revision, int):
            return campaign_id, str(record["turn_id"]), revision
        followed = self.connection.execute(
            """SELECT event_jsonb->>'interaction_id', state_revision FROM omnix_rpg_interactions
                WHERE workspace_id = %s AND campaign_id = %s AND (%s::bigint IS NULL OR state_revision <= %s)
                ORDER BY state_revision DESC LIMIT 1""",
            (context.workspace_id, campaign_id, revision, revision)).fetchone()
        return (campaign_id, str(followed[0]), int(followed[1])) if followed else (campaign_id, None, None)

    def _keep_bounds(self, context: Any, campaign_id: str | None) -> None:
        self.connection.execute(
            """DELETE FROM omnix_rpg_model_call_records
                WHERE workspace_id = %s AND created_at < CURRENT_TIMESTAMP - make_interval(days => %s)""",
            (context.workspace_id, KEEPS_DAYS))
        if campaign_id is not None:
            self.connection.execute(
                """DELETE FROM omnix_rpg_model_call_records
                    WHERE workspace_id = %s AND campaign_id = %s AND revision < (
                          SELECT min(recent.state_revision) FROM (
                                 SELECT state_revision FROM omnix_rpg_interactions
                                  WHERE workspace_id = %s AND campaign_id = %s
                                  ORDER BY state_revision DESC LIMIT %s) AS recent)""",
                (context.workspace_id, campaign_id, context.workspace_id, campaign_id, KEEPS_TURNS))
        self.connection.execute(
            """DELETE FROM omnix_rpg_model_call_records
                WHERE workspace_id = %s AND id <= (
                      SELECT id FROM omnix_rpg_model_call_records WHERE workspace_id = %s
                       ORDER BY id DESC OFFSET %s LIMIT 1)""",
            (context.workspace_id, context.workspace_id, KEEPS_ROWS))

    def turns(self, context: Any, campaign_id: str) -> list[dict[str, Any]]:
        """The campaign's turns that have records, newest first, each with its calls named and nothing they held."""
        rows = self.connection.execute(
            """SELECT turn_id, revision, id, kind, outcome_jsonb->>'outcome', latency_ms
                 FROM omnix_rpg_model_call_records WHERE workspace_id = %s AND campaign_id = %s
                ORDER BY revision DESC NULLS LAST, id LIMIT 2000""",
            (context.workspace_id, campaign_id)).fetchall()
        turns: dict[str, dict[str, Any]] = {}
        for turn_id, revision, record_id, kind, outcome, latency in rows:
            name = str(turn_id or BEFORE_FIRST_TURN)
            turn = turns.setdefault(name, {"turn_id": name, "revision": revision, "calls": []})
            turn["calls"].append({"id": int(record_id), "kind": kind, "outcome": outcome or "unknown",
                                  "latency_ms": latency})
        return list(turns.values())

    def calls(self, context: Any, campaign_id: str, turn_id: str) -> list[dict[str, Any]]:
        """A turn's calls whole, or those before the first turn (``BEFORE_FIRST_TURN``), in the order they ended."""
        rows = self.connection.execute(
            """SELECT id, kind, prompt_id, prompt_version, request_jsonb, parts_jsonb, result_jsonb, outcome_jsonb,
                      route, latency_ms, tokens_in, tokens_out, created_at
                 FROM omnix_rpg_model_call_records
                WHERE workspace_id = %s AND campaign_id = %s AND turn_id IS NOT DISTINCT FROM %s
                ORDER BY id LIMIT 200""",
            (context.workspace_id, campaign_id, None if turn_id == BEFORE_FIRST_TURN else turn_id)).fetchall()
        return [{"id": int(row[0]), "kind": row[1], "prompt_id": row[2], "prompt_version": row[3], "request": row[4],
                 "parts": row[5], "result": row[6], "outcome": row[7], "route": row[8], "latency_ms": row[9],
                 "tokens_in": row[10], "tokens_out": row[11], "created_at": row[12].isoformat()} for row in rows]


def in_unit_of_work(work: Callable[[PostgresRpgModelCallRepository, Any], Any], *, write: bool = False) -> Any:
    """``work(repository, tenant)`` in its own unit of work, for the current tenant."""
    from app.persistence.database import default_database
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    context = current_tenant()
    with unit_of_work(default_database()) as unit:
        done = work(PostgresRpgModelCallRepository(unit.connection), context)
        if write:
            unit.commit()
        else:
            unit.rollback()
    return done


__all__ = ["BEFORE_FIRST_TURN", "KEEPS_DAYS", "KEEPS_ROWS", "KEEPS_TURNS", "RECORD_BYTES",
           "PostgresRpgModelCallRepository", "bounded", "in_unit_of_work", "switched_on"]
