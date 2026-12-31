"""The picture a player chose for their hero, among the world's image targets (docs/rpg/design/looks.md, "A picture of
the player's own"): one target of type ``hero`` for each campaign, with the face of another drawing in its metadata.
The World Forge's lists and jobs leave it out."""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

from app.persistence.tenant import TenantContext

_WORLD = "campaign.summary_jsonb #>> '{manifest,world_id}'"


def hero_target(campaign_id: str) -> str:
    return f"campaign:{campaign_id}:hero"


class PostgresRpgHeroPictureRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def of(self, context: TenantContext, campaign_ids: Sequence[str]) -> dict[str, dict[str, Any]]:
        """For each campaign that has a world: the world, whether it is archived, and what was chosen for its hero
        ("", 0 and {} where nothing was)."""
        rows = self.connection.execute(
            f"""
            SELECT campaign.id, world.id, world.status = 'archived', target.status, target.latest_job_id,
                   target.active_asset_id, target.metadata_jsonb
              FROM omnix_rpg_campaigns AS campaign
              JOIN omnix_rpg_worlds AS world ON world.workspace_id = campaign.workspace_id AND world.id = {_WORLD}
              LEFT JOIN omnix_rpg_world_image_targets AS target
                ON target.workspace_id = world.workspace_id AND target.world_id = world.id
               AND target.campaign_id = campaign.id AND target.target_type = 'hero'
             WHERE campaign.workspace_id = %s AND campaign.id = ANY(%s) LIMIT %s
            """,
            (context.workspace_id, list(campaign_ids), len(campaign_ids))).fetchall()
        return {str(row[0]): {"world_id": str(row[1]), "archived": bool(row[2]), "status": str(row[3] or "missing"),
                              "job_id": str(row[4] or ""), "asset_id": str(row[5] or ""), **_chosen(row[6])}
                for row in rows}

    def hold(self, context: TenantContext, world_id: str, campaign_id: str) -> None:
        """The campaign's target, made when it has none and held until the transaction ends, so that two tabs' changes
        come one after the other."""
        self.connection.execute(
            """
            INSERT INTO omnix_rpg_world_image_targets (workspace_id, world_id, target_id, campaign_id, target_type,
                                                       entity_id, role, source_content_hash)
            VALUES (%s, %s, %s, %s, 'hero', 'player', 'portrait', '')
            ON CONFLICT (workspace_id, world_id, target_id) DO UPDATE SET updated_at = CURRENT_TIMESTAMP
            """,
            (context.workspace_id, world_id, hero_target(campaign_id), campaign_id))

    def keep(self, context: TenantContext, world_id: str, campaign_id: str, row: Mapping[str, Any]) -> None:
        """What ``of`` answers, as it is now. Only for a row that is held."""
        self.connection.execute(
            """
            UPDATE omnix_rpg_world_image_targets
               SET status = %s, latest_job_id = NULLIF(%s, ''), active_asset_id = NULLIF(%s, ''),
                   review_state = CASE WHEN %s <> '' THEN 'approved' ELSE 'pending' END, metadata_jsonb = %s::jsonb,
                   updated_at = CURRENT_TIMESTAMP
             WHERE workspace_id = %s AND world_id = %s AND target_id = %s
            """,
            (row["status"], row["job_id"], row["asset_id"], row["asset_id"],
             json.dumps({name: row[name] for name in ("reason", "shown", "drawing", "face")}), context.workspace_id,
             world_id, hero_target(campaign_id)))


def _chosen(metadata: Any) -> dict[str, Any]:
    kept = metadata if isinstance(metadata, Mapping) else {}
    return {"reason": str(kept.get("reason") or ""), "shown": str(kept.get("shown") or ""),
            "drawing": int(kept.get("drawing") or 0), "face": dict(kept.get("face") or {})}


__all__ = ["PostgresRpgHeroPictureRepository", "hero_target"]
