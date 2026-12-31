"""People's profiles written by the model (real-people.md, 1; roadmap §7 Q-131, migration 0221): kept outside the
campaign document, one per world and person; a ``ready`` profile is never replaced."""
from __future__ import annotations

import json
from typing import Any

from app.persistence.tenant import TenantContext

# A claim older than this was left by a process that stopped: it may be taken again.
STALE_CLAIM_SECONDS = 300
# A failed profile is tried again only this many times in all,
MAX_ATTEMPTS = 3
# and not before this long after it failed, so a model out for a while does not use them up at once.
RETRY_AFTER_SECONDS = 900


class PostgresRpgPersonProfileRepository:
    TABLE = "omnix_rpg_world_person_profiles"

    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def ready(self, context: TenantContext, world_id: str, npc_ids: list[str]) -> dict[str, dict[str, Any]]:
        """The ready profiles of ``npc_ids``, by person."""
        if not npc_ids:
            return {}
        rows = self.connection.execute(
            f"SELECT npc_id, profile FROM {self.TABLE}"
            " WHERE workspace_id = %s AND world_id = %s AND npc_id = ANY(%s) AND status = 'ready'"
            " ORDER BY npc_id LIMIT %s",
            (context.workspace_id, world_id, list(npc_ids), len(npc_ids)),
        ).fetchall()
        return {str(row[0]): (row[1] if isinstance(row[1], dict) else json.loads(row[1] or "{}")) for row in rows}

    def claim(self, context: TenantContext, world_id: str, npc_id: str) -> Any | None:
        """Mark a person pending for this caller, returning the claim (its ``claimed_at``) to finish it with: when no
        profile was asked for, one failed with attempts left and is due another try, or a claim went stale. ``None``
        when another holds it, it is ready, or its try is not due."""
        row = self.connection.execute(
            f"""
            INSERT INTO {self.TABLE} (workspace_id, world_id, npc_id, status, attempts)
            VALUES (%s, %s, %s, 'pending', 1)
            ON CONFLICT (workspace_id, world_id, npc_id) DO UPDATE
               SET status = 'pending', error = '', attempts = {self.TABLE}.attempts + 1,
                   claimed_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
             WHERE ({self.TABLE}.status = 'failed'
                    AND {self.TABLE}.attempts < %s
                    AND {self.TABLE}.updated_at < CURRENT_TIMESTAMP - make_interval(secs => %s))
                OR ({self.TABLE}.status = 'pending'
                    AND {self.TABLE}.claimed_at < CURRENT_TIMESTAMP - make_interval(secs => %s))
            RETURNING claimed_at
            """,
            (context.workspace_id, world_id, npc_id, MAX_ATTEMPTS, RETRY_AFTER_SECONDS, STALE_CLAIM_SECONDS),
        ).fetchone()
        return row[0] if row is not None else None

    def finish(self, context: TenantContext, world_id: str, npc_id: str, *, claim: Any, profile: dict[str, Any] | None,
               error: str = "", model: str = "", counted: bool = True) -> bool:
        """A claimed person's outcome: their profile (ready), or why there is none (failed). A failure that is not
        ``counted`` (no model was there to ask) gives its attempt back. Only the claim that still holds the person
        finishes it (false otherwise)."""
        written = profile is not None
        cursor = self.connection.execute(
            f"""
            UPDATE {self.TABLE}
               SET status = CASE WHEN %s THEN 'ready' ELSE 'failed' END, profile = %s::jsonb, error = %s,
                   model = %s, updated_at = CURRENT_TIMESTAMP,
                   attempts = CASE WHEN %s THEN attempts ELSE GREATEST(attempts - 1, 0) END
             WHERE workspace_id = %s AND world_id = %s AND npc_id = %s AND status = 'pending' AND claimed_at = %s
            """,
            (written, json.dumps(profile or {}, sort_keys=True), error[:500], model[:200], counted or written,
             context.workspace_id, world_id, npc_id, claim),
        )
        return bool(getattr(cursor, "rowcount", 0))


class PostgresRpgPersonProfileExtensionRepository(PostgresRpgPersonProfileRepository):
    """The fields a person's profile was written without (their leanings: party.md, State, ``profile_extension``),
    written once for the world beside the profile (migration 0224): the same life as a profile's row."""

    TABLE = "omnix_rpg_world_person_profile_extensions"


__all__ = ["MAX_ATTEMPTS", "RETRY_AFTER_SECONDS", "STALE_CLAIM_SECONDS", "PostgresRpgPersonProfileExtensionRepository",
           "PostgresRpgPersonProfileRepository"]
