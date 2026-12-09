"""Things' descriptions written by the model (roadmap §7 Q-129, migration 0220): kept outside the campaign document, by
world, item and the item's own details."""
from __future__ import annotations

from typing import Any

from app.persistence.tenant import TenantContext

# A claim older than this was left by a process that stopped: it may be taken again.
STALE_CLAIM_SECONDS = 300
# A failed description is tried again only this many times in all,
MAX_ATTEMPTS = 3
# and not before this long after it failed, so a model out for a while (an account limit) does not use them up at once.
RETRY_AFTER_SECONDS = 900


class PostgresRpgItemDescriptionRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def description(self, context: TenantContext, world_id: str, item_id: str, item_digest: str) -> dict[str, Any] | None:
        """An item's row: its status, description, attempts and ``waiting`` (a pending claim still fresh, or a failure
        not yet due another try, or out of tries); ``None`` when it was never asked for."""
        row = self.connection.execute(
            "SELECT status, description, attempts,"
            " CASE WHEN status = 'pending' THEN claimed_at >= CURRENT_TIMESTAMP - make_interval(secs => %s)"
            "      WHEN status = 'failed' THEN attempts >= %s"
            "           OR updated_at >= CURRENT_TIMESTAMP - make_interval(secs => %s)"
            "      ELSE FALSE END"
            " FROM omnix_rpg_world_item_descriptions"
            " WHERE workspace_id = %s AND world_id = %s AND item_id = %s AND item_digest = %s",
            (STALE_CLAIM_SECONDS, MAX_ATTEMPTS, RETRY_AFTER_SECONDS, context.workspace_id, world_id, item_id,
             item_digest),
        ).fetchone()
        if row is None:
            return None
        return {"status": str(row[0]), "description": str(row[1]), "attempts": int(row[2]), "waiting": bool(row[3])}

    def claim(self, context: TenantContext, world_id: str, item_id: str, item_digest: str) -> Any | None:
        """Mark an item pending for this caller, returning the claim (its ``claimed_at``) to finish it with: when it
        was never described, failed with attempts left and is due another try, or its claim went stale. ``None`` when
        another holds it, it is described, or its try is not due."""
        row = self.connection.execute(
            """
            INSERT INTO omnix_rpg_world_item_descriptions (workspace_id, world_id, item_id, item_digest, status, attempts)
            VALUES (%s, %s, %s, %s, 'pending', 1)
            ON CONFLICT (workspace_id, world_id, item_id, item_digest) DO UPDATE
               SET status = 'pending', error = '', attempts = omnix_rpg_world_item_descriptions.attempts + 1,
                   claimed_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
             WHERE (omnix_rpg_world_item_descriptions.status = 'failed'
                    AND omnix_rpg_world_item_descriptions.attempts < %s
                    AND omnix_rpg_world_item_descriptions.updated_at < CURRENT_TIMESTAMP - make_interval(secs => %s))
                OR (omnix_rpg_world_item_descriptions.status = 'pending'
                    AND omnix_rpg_world_item_descriptions.claimed_at < CURRENT_TIMESTAMP - make_interval(secs => %s))
            RETURNING claimed_at
            """,
            (context.workspace_id, world_id, item_id, item_digest, MAX_ATTEMPTS, RETRY_AFTER_SECONDS,
             STALE_CLAIM_SECONDS),
        ).fetchone()
        return row[0] if row is not None else None

    def finish(self, context: TenantContext, world_id: str, item_id: str, item_digest: str, *, claim: Any,
               description: str | None, error: str = "", model: str = "", counted: bool = True) -> bool:
        """A claimed item's outcome: its description (ready), or why there is none (failed). A failure that is not
        ``counted`` (no model was there to ask) gives its attempt back. Only the claim that still holds the item
        finishes it (false otherwise)."""
        written = description is not None
        cursor = self.connection.execute(
            """
            UPDATE omnix_rpg_world_item_descriptions
               SET status = CASE WHEN %s THEN 'ready' ELSE 'failed' END, description = %s, error = %s,
                   model = %s, updated_at = CURRENT_TIMESTAMP,
                   attempts = CASE WHEN %s THEN attempts ELSE GREATEST(attempts - 1, 0) END
             WHERE workspace_id = %s AND world_id = %s AND item_id = %s AND item_digest = %s
               AND status = 'pending' AND claimed_at = %s
            """,
            (written, (description or "")[:1200], error[:500], model[:200], counted or written, context.workspace_id,
             world_id, item_id, item_digest, claim),
        )
        return bool(getattr(cursor, "rowcount", 0))


__all__ = ["MAX_ATTEMPTS", "RETRY_AFTER_SECONDS", "STALE_CLAIM_SECONDS", "PostgresRpgItemDescriptionRepository"]
