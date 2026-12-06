"""A world's made people by unit (docs/rpg/design/population.md, 2 and 5; migration 0217): kept outside any campaign."""
from __future__ import annotations

import json
from typing import Any

from app.persistence.tenant import TenantContext

# A claim older than this was left by a process that stopped: it may be taken again (longer than the longest job:
# its model call's admission wait and deadline).
STALE_CLAIM_SECONDS = 900
# A failed unit is tried again on a later arrival, not before this long after it failed.
RETRY_AFTER_SECONDS = 900
MAX_WAITING = 200


class PostgresRpgWorldPopulationRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def get(self, context: TenantContext, world_id: str, unit_id: str) -> dict[str, Any] | None:
        """The unit's row: status, package, error, model, attempts, ``waiting`` (the campaigns waiting on it) and
        ``busy`` (a pending claim still fresh, or a failure not yet due another try); ``None`` when never claimed."""
        rows = self._rows(context, world_id, unit_id)
        return rows[0] if rows else None

    def units(self, context: TenantContext, world_id: str) -> list[dict[str, Any]]:
        """Every unit of the world, as ``get`` gives it (with ``unit_id``), in a fixed order."""
        return self._rows(context, world_id, None)

    def _rows(self, context: TenantContext, world_id: str, unit_id: str | None) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT unit_id, status, package, waiting, error, model, attempts,"
            " CASE WHEN status = 'pending' THEN claimed_at >= CURRENT_TIMESTAMP - make_interval(secs => %s)"
            "      WHEN status = 'failed' THEN updated_at >= CURRENT_TIMESTAMP - make_interval(secs => %s)"
            "      ELSE FALSE END, updated_at"
            " FROM omnix_rpg_world_population WHERE workspace_id = %s AND world_id = %s"
            " AND (%s::text IS NULL OR unit_id = %s) ORDER BY unit_id LIMIT 2000",
            (STALE_CLAIM_SECONDS, RETRY_AFTER_SECONDS, context.workspace_id, world_id, unit_id, unit_id),
        ).fetchall()
        return [{"unit_id": str(row[0]), "status": str(row[1]), "package": _json(row[2], {}),
                 "waiting": _json(row[3], []), "error": str(row[4]), "model": str(row[5]), "attempts": int(row[6]),
                 "busy": bool(row[7]), "updated_at": row[8].isoformat() if hasattr(row[8], "isoformat") else str(row[8])}
                for row in rows]

    def claim(self, context: TenantContext, world_id: str, unit_id: str, *, session_id: str, revision: int) -> Any | None:
        """Mark the unit pending for this caller, the campaign first among those waiting, returning the claim (its
        ``claimed_at``) to finish it with: when it was never made, failed and is due another try, or its claim went
        stale. ``None`` when another holds it, it is ready, or its try is not due."""
        waiting = json.dumps([{"session_id": session_id, "revision": int(revision)}])
        row = self.connection.execute(
            """
            INSERT INTO omnix_rpg_world_population (workspace_id, world_id, unit_id, status, attempts, waiting)
            VALUES (%s, %s, %s, 'pending', 1, %s::jsonb)
            ON CONFLICT (workspace_id, world_id, unit_id) DO UPDATE
               SET status = 'pending', error = '', attempts = omnix_rpg_world_population.attempts + 1,
                   waiting = CASE WHEN jsonb_array_length(omnix_rpg_world_population.waiting) >= %s
                                       OR omnix_rpg_world_population.waiting @> %s::jsonb
                                  THEN omnix_rpg_world_population.waiting
                                  ELSE EXCLUDED.waiting || omnix_rpg_world_population.waiting END,
                   claimed_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
             WHERE (omnix_rpg_world_population.status = 'failed'
                    AND omnix_rpg_world_population.updated_at < CURRENT_TIMESTAMP - make_interval(secs => %s))
                OR (omnix_rpg_world_population.status = 'pending'
                    AND omnix_rpg_world_population.claimed_at < CURRENT_TIMESTAMP - make_interval(secs => %s))
            RETURNING claimed_at
            """,
            (context.workspace_id, world_id, unit_id, waiting, MAX_WAITING, json.dumps([{"session_id": session_id}]),
             RETRY_AFTER_SECONDS, STALE_CLAIM_SECONDS),
        ).fetchone()
        return row[0] if row is not None else None

    def wait(self, context: TenantContext, world_id: str, unit_id: str, *, session_id: str, revision: int) -> bool:
        """Add the campaign to those waiting on a unit being made; false when it is not pending (any more)."""
        cursor = self.connection.execute(
            """
            UPDATE omnix_rpg_world_population
               SET waiting = waiting || %s::jsonb
             WHERE workspace_id = %s AND world_id = %s AND unit_id = %s AND status = 'pending'
               AND jsonb_array_length(waiting) < %s
               AND NOT waiting @> %s::jsonb
            """,
            (json.dumps([{"session_id": session_id, "revision": int(revision)}]), context.workspace_id, world_id,
             unit_id, MAX_WAITING, json.dumps([{"session_id": session_id}])),
        )
        return bool(getattr(cursor, "rowcount", 0))

    def finish(self, context: TenantContext, world_id: str, unit_id: str, *, claim: Any,
               package: dict[str, Any] | None, error: str = "", model: str = "") -> list[dict[str, Any]] | None:
        """A claimed unit's outcome: its package (ready), or why there is none (failed). Returns the campaigns that
        waited on it (cleared: each is to be given the people), or ``None`` when the claim no longer holds it."""
        made = package is not None
        # The row locked and read first: a campaign that joined the waiting list just before is read with it, and
        # one that tries after waits for this to commit (then finds the unit ready, ``wait`` returning false).
        held = self.connection.execute(
            "SELECT waiting FROM omnix_rpg_world_population WHERE workspace_id = %s AND world_id = %s AND unit_id = %s"
            " AND status = 'pending' AND claimed_at = %s FOR UPDATE",
            (context.workspace_id, world_id, unit_id, claim),
        ).fetchone()
        if held is None:
            return None
        self.connection.execute(
            """
            UPDATE omnix_rpg_world_population
               SET status = CASE WHEN %s THEN 'ready' ELSE 'failed' END, package = %s::jsonb, error = %s,
                   model = %s, updated_at = CURRENT_TIMESTAMP,
                   waiting = CASE WHEN %s THEN '[]'::jsonb ELSE waiting END
             WHERE workspace_id = %s AND world_id = %s AND unit_id = %s
            """,
            (made, json.dumps(package or {}, ensure_ascii=False, sort_keys=True), error[:500], model[:200], made,
             context.workspace_id, world_id, unit_id),
        )
        return _json(held[0], [])

    def discard(self, context: TenantContext, world_id: str, unit_id: str) -> bool:
        """Forget a unit's people so the next arrival makes them anew (the author's regenerate); campaigns that
        folded them in keep theirs. A unit that failed (or whose claim went stale) is made due another try at once
        instead, keeping the campaigns that wait on it. False while it is being made, or when there is nothing."""
        cursor = self.connection.execute(
            "DELETE FROM omnix_rpg_world_population WHERE workspace_id = %s AND world_id = %s AND unit_id = %s"
            " AND status = 'ready'",
            (context.workspace_id, world_id, unit_id),
        )
        if getattr(cursor, "rowcount", 0):
            return True
        cursor = self.connection.execute(
            "UPDATE omnix_rpg_world_population SET status = 'failed', attempts = 0,"
            " updated_at = CURRENT_TIMESTAMP - make_interval(secs => %s)"
            " WHERE workspace_id = %s AND world_id = %s AND unit_id = %s"
            " AND (status = 'failed' OR (status = 'pending' AND claimed_at < CURRENT_TIMESTAMP - make_interval(secs => %s)))",
            (RETRY_AFTER_SECONDS + 1, context.workspace_id, world_id, unit_id, STALE_CLAIM_SECONDS),
        )
        return bool(getattr(cursor, "rowcount", 0))


def _json(value: object, empty: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, (str, bytes)):
        try:
            return json.loads(value)
        except ValueError:
            return empty
    return empty


__all__ = ["RETRY_AFTER_SECONDS", "STALE_CLAIM_SECONDS", "PostgresRpgWorldPopulationRepository"]
