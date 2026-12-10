"""Designed creatures' portraits (roadmap §7 Q-201, migration 0225): kept outside the campaign document, by scope and
creature. As places' interior designs are (``rpg_map_interior_design_repository``): claimed, finished, a stale claim
taken again, two tries, a failure tried again only after a while."""
from __future__ import annotations

import json
from typing import Any

from app.apps.rpg.foundation.persistence.rpg_map_interior_design_repository import (
    MAX_ATTEMPTS,
    RETRY_AFTER_SECONDS,
    STALE_CLAIM_SECONDS,
    _json,
)
from app.persistence.tenant import TenantContext


class PostgresRpgCreaturePortraitRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def portraits(self, context: TenantContext, scope: str) -> dict[str, dict[str, Any]]:
        """Every row of a scope: definition id -> status, portrait, error, model, attempts, and ``waiting`` (a pending
        claim still fresh, or a failure not yet due another try)."""
        rows = self.connection.execute(
            "SELECT definition_id, status, portrait, error, model, attempts,"
            " CASE WHEN status = 'pending' THEN claimed_at >= CURRENT_TIMESTAMP - make_interval(secs => %s)"
            "      WHEN status = 'failed' THEN updated_at >= CURRENT_TIMESTAMP - make_interval(secs => %s)"
            "      ELSE FALSE END"
            " FROM omnix_rpg_creature_portraits WHERE workspace_id = %s AND scope = %s"
            " ORDER BY definition_id LIMIT 2000",
            (STALE_CLAIM_SECONDS, RETRY_AFTER_SECONDS, context.workspace_id, scope),
        ).fetchall()
        return {str(row[0]): {"status": str(row[1]), "portrait": _json(row[2]), "error": str(row[3]),
                              "model": str(row[4]), "attempts": int(row[5]), "waiting": bool(row[6])}
                for row in rows}

    def claim(self, context: TenantContext, scope: str, definition_id: str, *, campaign_id: str) -> Any | None:
        """Mark a creature pending for this caller, returning the claim (its ``claimed_at``) to finish it with: when it
        has no portrait, failed with tries left and is due another, or its claim went stale. ``None`` otherwise."""
        row = self.connection.execute(
            """
            INSERT INTO omnix_rpg_creature_portraits (workspace_id, scope, definition_id, campaign_id, status, attempts)
            VALUES (%s, %s, %s, %s, 'pending', 1)
            ON CONFLICT (workspace_id, scope, definition_id) DO UPDATE
               SET status = 'pending', error = '', attempts = omnix_rpg_creature_portraits.attempts + 1,
                   claimed_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
             WHERE (omnix_rpg_creature_portraits.status = 'failed'
                    AND omnix_rpg_creature_portraits.attempts < %s
                    AND omnix_rpg_creature_portraits.updated_at < CURRENT_TIMESTAMP - make_interval(secs => %s))
                OR (omnix_rpg_creature_portraits.status = 'pending'
                    AND omnix_rpg_creature_portraits.claimed_at < CURRENT_TIMESTAMP - make_interval(secs => %s))
            RETURNING claimed_at
            """,
            (context.workspace_id, scope, definition_id, campaign_id, MAX_ATTEMPTS, RETRY_AFTER_SECONDS,
             STALE_CLAIM_SECONDS),
        ).fetchone()
        return row[0] if row is not None else None

    def finish(self, context: TenantContext, scope: str, definition_id: str, *, portrait: dict[str, Any] | None,
               claim: Any, error: str = "", model: str = "", counted: bool = True) -> bool:
        """A claimed creature's outcome: its portrait (ready), or why there is none (failed). A failure not ``counted``
        (no model was there to ask) gives its try back. Only the claim that still holds the creature finishes it."""
        drawn = portrait is not None
        cursor = self.connection.execute(
            """
            UPDATE omnix_rpg_creature_portraits
               SET status = CASE WHEN %s THEN 'ready' ELSE 'failed' END, portrait = %s::jsonb, error = %s,
                   model = %s, updated_at = CURRENT_TIMESTAMP,
                   attempts = CASE WHEN %s THEN attempts ELSE GREATEST(attempts - 1, 0) END
             WHERE workspace_id = %s AND scope = %s AND definition_id = %s AND status = 'pending'
               AND claimed_at = %s
            """,
            (drawn, json.dumps(portrait or {}, ensure_ascii=False, sort_keys=True), error[:500], model[:200],
             counted or drawn, context.workspace_id, scope, definition_id, claim),
        )
        return bool(getattr(cursor, "rowcount", 0))


__all__ = ["PostgresRpgCreaturePortraitRepository"]
