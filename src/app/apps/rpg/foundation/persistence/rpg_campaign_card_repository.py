"""The title screen's stored cards, beside the campaign list they belong to (docs/rpg/design/opening-screen.md, 2.2;
migration 0237). A cache of what ``session/title/card.py`` computes from a campaign at one revision."""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.persistence.quick_start_rows import never_opened
from app.persistence.retention import retention_days
from app.persistence.tenant import TenantContext
from app.runtime.pagination import page_limit


def _literal(search: str) -> str:
    """Words to look for with ``LIKE``, whose own signs are letters here."""
    return search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class PostgresRpgCampaignCardRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def page(self, context: TenantContext, *, status: str, card_version: int, limit: int = 12,
             before: tuple[str, str] | None = None, campaign_id: str = "",
             search: str = "") -> list[dict[str, Any]]:
        """Campaigns with ``status``, last played (or deleted) first, each with its list columns and its stored card;
        the card is None when it was made from another revision or by another version of the code. ``campaign_id``: that
        one only; ``search``: those whose title, hero or place has these words. ``before``: those after this row's
        ``updated_at`` and id. One a quick start never opened is in no list."""
        rows = self.connection.execute(
            f"""
            SELECT campaign.id, campaign.title, campaign.updated_at, campaign.revision, campaign.turn_count,
                   campaign.player_level, campaign.location_name, card.card_jsonb,
                   EXTRACT(EPOCH FROM CURRENT_TIMESTAMP - campaign.updated_at),
                   COALESCE((campaign.metadata ->> 'last_played_at')::timestamptz, campaign.updated_at)
              FROM omnix_rpg_campaigns AS campaign
              LEFT JOIN omnix_rpg_campaign_cards AS card
                ON card.workspace_id = campaign.workspace_id AND card.campaign_id = campaign.id
               AND card.revision = campaign.revision AND card.card_version = %s
             WHERE campaign.workspace_id = %s AND campaign.status = %s
               AND NOT {never_opened("campaign")}
               AND (%s = '' OR campaign.id = %s)
               AND (%s = '' OR concat_ws(' | ', campaign.title, campaign.hero_name, campaign.location_name,
                                         card.card_jsonb ->> 'place') ILIKE %s)
               AND (%s::timestamptz IS NULL OR (campaign.updated_at, campaign.id) < (%s::timestamptz, %s::text))
             ORDER BY campaign.updated_at DESC, campaign.id DESC LIMIT %s
            """,
            (int(card_version), context.workspace_id, status, campaign_id, campaign_id,
             search, f"%{_literal(search)}%", before[0] if before else None, before[0] if before else None,
             before[1] if before else None, page_limit(limit, default=12))).fetchall()
        return [{"id": str(row[0]), "title": str(row[1]), "updated_at": row[2].isoformat(), "revision": int(row[3]),
                 "turns": int(row[4] or 0), "level": int(row[5] or 0), "location_name": str(row[6] or ""),
                 "card": None if row[7] is None else dict(row[7]), "days_ago": float(row[8] or 0) / 86_400,
                 "last_played": row[9].isoformat()} for row in rows]

    def count(self, context: TenantContext, *, status: str) -> int:
        """How many campaigns ``page`` has with ``status`` and nothing else asked."""
        return int(self.connection.execute(
            f"SELECT count(*) FROM omnix_rpg_campaigns WHERE workspace_id = %s AND status = %s AND NOT {never_opened()}",
            (context.workspace_id, status)).fetchone()[0])

    def opened(self, context: TenantContext, campaign_id: str) -> tuple[str, bool] | None:
        """A campaign's status, and whether it was opened (False only for one a quick start left); None without one."""
        row = self.connection.execute(
            f"SELECT status, NOT {never_opened()} FROM omnix_rpg_campaigns WHERE workspace_id = %s AND id = %s",
            (context.workspace_id, campaign_id)).fetchone()
        return None if row is None else (str(row[0]), bool(row[1]))

    def put(self, context: TenantContext, campaign_id: str, *, revision: int, card_version: int,
            card: Mapping[str, Any]) -> bool:
        """Keep a campaign's card, never over one of a newer revision or a newer version of the code; False when it
        wasn't kept (also when the campaign is gone)."""
        return self.connection.execute(
            """
            INSERT INTO omnix_rpg_campaign_cards AS kept
                (workspace_id, campaign_id, revision, card_version, card_jsonb)
            SELECT workspace_id, id, %s, %s, %s::jsonb FROM omnix_rpg_campaigns WHERE id = %s AND workspace_id = %s
            ON CONFLICT (workspace_id, campaign_id) DO UPDATE
               SET revision = EXCLUDED.revision, card_version = EXCLUDED.card_version,
                   card_jsonb = EXCLUDED.card_jsonb, computed_at = CURRENT_TIMESTAMP
             WHERE (kept.revision, kept.card_version) < (EXCLUDED.revision, EXCLUDED.card_version)
            RETURNING 1
            """,
            (int(revision), int(card_version), json.dumps(card, ensure_ascii=False), campaign_id,
             context.workspace_id)).fetchone() is not None

    def days_kept(self) -> int | None:
        """How many days a deleted campaign can be brought back; None when nothing sweeps them."""
        return retention_days(self.connection, "rpg_archived_campaigns")


__all__ = ["PostgresRpgCampaignCardRepository"]
