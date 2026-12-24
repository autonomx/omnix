"""Places' interior designs (roadmap §7 Q-16, migrations 0215-0216): kept outside the campaign document, by scope and place."""
from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from app.persistence.tenant import TenantContext

# A claim older than this was left by a process that stopped: it may be taken again.
STALE_CLAIM_SECONDS = 600
# A failed design is tried again only this many times in all,
MAX_ATTEMPTS = 2
# and not before this long after it failed, so a model out for a while (an account limit) does not use them up at once.
RETRY_AFTER_SECONDS = 900
# Where a place's instructions name the rooms added to it by then (building-and-places.md, 9.1): a design is asked for
# once more when it has one that isn't among them.
ROOMS_NOTE = r"\[rooms: [^]]*\]$"


class PostgresRpgMapInteriorDesignRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def designs(self, context: TenantContext, scopes: Iterable[str]) -> dict[tuple[str, str], dict[str, Any]]:
        """Every row of the scopes: (scope, location id) -> status, design, error, model, attempts, ``waiting`` (a
        pending claim still fresh, or a failure not yet due another try), the player's ``instructions`` and whether a
        design ``undoable`` stands before it. In a fixed order (scope, then oldest first), so the library a later
        design draws from is the same every time."""
        wanted = sorted(set(scopes))
        if not wanted:
            return {}
        rows = self.connection.execute(
            "SELECT scope, location_id, status, design, error, model, attempts,"
            " CASE WHEN status = 'pending' THEN claimed_at >= CURRENT_TIMESTAMP - make_interval(secs => %s)"
            "      WHEN status = 'failed' THEN updated_at >= CURRENT_TIMESTAMP - make_interval(secs => %s)"
            "      ELSE FALSE END,"
            " instructions, previous_design IS NOT NULL"
            " FROM omnix_rpg_map_interior_designs WHERE workspace_id = %s AND scope = ANY(%s)"
            " ORDER BY scope, updated_at, location_id LIMIT 5000",
            (STALE_CLAIM_SECONDS, RETRY_AFTER_SECONDS, context.workspace_id, wanted),
        ).fetchall()
        return {(str(row[0]), str(row[1])): {"status": str(row[2]), "design": _json(row[3]), "error": str(row[4]),
                                             "model": str(row[5]), "attempts": int(row[6]), "waiting": bool(row[7]),
                                             "instructions": str(row[8]), "undoable": bool(row[9])}
                for row in rows}

    def claim(self, context: TenantContext, scope: str, location_id: str, *, world_id: str | None,
              campaign_id: str | None, instructions: str = "") -> Any | None:
        """Mark a place pending for this caller, returning the claim (its ``claimed_at``) to finish it with: when it
        was not designed, failed with attempts left and is due another try, or its claim went stale. ``None`` when
        another holds it, it is designed, or its try is not due."""
        row = self.connection.execute(
            """
            INSERT INTO omnix_rpg_map_interior_designs (workspace_id, scope, location_id, world_id, campaign_id,
                                                        status, attempts, instructions)
            VALUES (%s, %s, %s, %s, %s, 'pending', 1, %s)
            ON CONFLICT (workspace_id, scope, location_id) DO UPDATE
               SET status = 'pending', error = '', attempts = omnix_rpg_map_interior_designs.attempts + 1,
                   instructions = EXCLUDED.instructions, claimed_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
             WHERE (omnix_rpg_map_interior_designs.status = 'failed'
                    AND omnix_rpg_map_interior_designs.attempts < %s
                    AND omnix_rpg_map_interior_designs.updated_at
                        < CURRENT_TIMESTAMP - make_interval(secs => %s))
                OR (omnix_rpg_map_interior_designs.status = 'pending'
                    AND omnix_rpg_map_interior_designs.claimed_at < CURRENT_TIMESTAMP - make_interval(secs => %s))
            RETURNING claimed_at
            """,
            (context.workspace_id, scope, location_id, world_id, campaign_id, instructions[:400], MAX_ATTEMPTS,
             RETRY_AFTER_SECONDS, STALE_CLAIM_SECONDS),
        ).fetchone()
        return row[0] if row is not None else None

    def finish(self, context: TenantContext, scope: str, location_id: str, *, design: dict[str, Any] | None,
               claim: Any, error: str = "", model: str = "", counted: bool = True) -> bool:
        """A claimed place's outcome: its design (ready), or why there is none (failed). A failure that is not
        ``counted`` (no model was there to ask) gives its attempt back; it is still tried again only when due. A
        redesign that fails leaves the design shown before it (ready, with the error). Only the claim that still holds
        the place finishes it (false otherwise): a claim that went stale and was taken again leaves the place to its
        new holder."""
        designed = design is not None
        cursor = self.connection.execute(
            """
            UPDATE omnix_rpg_map_interior_designs
               SET status = CASE WHEN %s OR previous_design IS NOT NULL THEN 'ready' ELSE 'failed' END,
                   design = CASE WHEN %s THEN %s::jsonb ELSE COALESCE(previous_design, '{}'::jsonb) END,
                   previous_design = CASE WHEN %s THEN previous_design ELSE NULL END,
                   error = %s, model = CASE WHEN %s THEN %s ELSE model END, updated_at = CURRENT_TIMESTAMP,
                   attempts = CASE WHEN %s THEN attempts ELSE GREATEST(attempts - 1, 0) END
             WHERE workspace_id = %s AND scope = %s AND location_id = %s AND status = 'pending'
               AND claimed_at = %s
            """,
            (designed, designed, json.dumps(design or {}, ensure_ascii=False, sort_keys=True), designed, error[:500],
             designed or bool(model), model[:200], counted or designed, context.workspace_id, scope, location_id,
             claim),
        )
        return bool(getattr(cursor, "rowcount", 0))


    def redesign(self, context: TenantContext, scope: str, location_id: str, *, world_id: str | None,
                 campaign_id: str | None, instructions: str, shown: dict[str, Any] | None) -> Any | None:
        """A redesign of a place, by a player for their own campaign or by the world's author for its campaigns:
        claimed afresh with the note for the model, the design ``shown`` now kept to go back to (Undo, or when the
        redesign fails). Its tries are spent at once, so a redesign that fails is not tried again on its own. ``None``
        while the place is being designed."""
        row = self.connection.execute(
            """
            INSERT INTO omnix_rpg_map_interior_designs (workspace_id, scope, location_id, world_id, campaign_id, status,
                                                        attempts, instructions, previous_design)
            VALUES (%s, %s, %s, %s, %s, 'pending', %s, %s, %s::jsonb)
            ON CONFLICT (workspace_id, scope, location_id) DO UPDATE
               SET status = 'pending', error = '', attempts = EXCLUDED.attempts, instructions = EXCLUDED.instructions,
                   previous_design = EXCLUDED.previous_design, claimed_at = CURRENT_TIMESTAMP,
                   updated_at = CURRENT_TIMESTAMP
             WHERE omnix_rpg_map_interior_designs.status <> 'pending'
                OR omnix_rpg_map_interior_designs.claimed_at < CURRENT_TIMESTAMP - make_interval(secs => %s)
            RETURNING claimed_at
            """,
            (context.workspace_id, scope, location_id, world_id, campaign_id, MAX_ATTEMPTS, instructions[:400],
             json.dumps(shown, ensure_ascii=False, sort_keys=True) if shown is not None else None,
             STALE_CLAIM_SECONDS),
        ).fetchone()
        return row[0] if row is not None else None

    def undo(self, context: TenantContext, scope: str, location_id: str) -> bool:
        """Put back the design shown before the last redesign; false when there is none to go back to. The note of the
        rooms it was asked for with stays (``ROOMS_NOTE``), so what the player undid isn't asked for again."""
        cursor = self.connection.execute(
            """
            UPDATE omnix_rpg_map_interior_designs
               SET design = previous_design, previous_design = NULL, error = '', updated_at = CURRENT_TIMESTAMP,
                   instructions = COALESCE(substring(instructions from %s), '')
             WHERE workspace_id = %s AND scope = %s AND location_id = %s AND status = 'ready'
               AND previous_design IS NOT NULL
            """,
            (ROOMS_NOTE, context.workspace_id, scope, location_id),
        )
        return bool(getattr(cursor, "rowcount", 0))


def _json(value: object) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, (str, bytes)):
        try:
            loaded = json.loads(value)
        except ValueError:
            return {}
        return loaded if isinstance(loaded, dict) else {}
    return {}


__all__ = ["MAX_ATTEMPTS", "RETRY_AFTER_SECONDS", "STALE_CLAIM_SECONDS", "PostgresRpgMapInteriorDesignRepository"]
