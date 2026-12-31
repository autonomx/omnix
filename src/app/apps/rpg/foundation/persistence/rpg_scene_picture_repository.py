"""Painted scenes among the world's image targets (docs/rpg/design/opening-screen.md, 2.6): the campaign's targets of
type ``scene``, one for each view that was ever painted. The World Forge's lists and jobs leave them out."""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from app.persistence.tenant import TenantContext

_WORLD = "campaign.summary_jsonb #>> '{manifest,world_id}'"


def scene_target(campaign_id: str, key: str) -> str:
    return f"campaign:{campaign_id}:scene:{key}"


class PostgresRpgScenePictureRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def of(self, context: TenantContext, keys: Mapping[str, str]) -> dict[str, dict[str, Any]]:
        """For each campaign of ``keys`` that has a world: the world, whether it is archived, and the target of that one
        scene ("" and None where nobody asked for a painting)."""
        rows = self.connection.execute(
            f"""
            SELECT campaign.id, world.id, world.status = 'archived', target.status, target.latest_job_id,
                   CASE WHEN target.review_state <> 'rejected' THEN target.active_asset_id END,
                   target.metadata_jsonb ->> 'reason'
              FROM omnix_rpg_campaigns AS campaign
              JOIN omnix_rpg_worlds AS world ON world.workspace_id = campaign.workspace_id AND world.id = {_WORLD}
              LEFT JOIN omnix_rpg_world_image_targets AS target
                ON target.workspace_id = world.workspace_id AND target.world_id = world.id
               AND target.campaign_id = campaign.id AND target.target_type = 'scene' AND target.target_id = ANY(%s)
             WHERE campaign.workspace_id = %s AND campaign.id = ANY(%s) LIMIT %s
            """,
            ([scene_target(campaign, key) for campaign, key in keys.items()], context.workspace_id, list(keys),
             len(keys))).fetchall()
        return {str(row[0]): {"world_id": str(row[1]), "archived": bool(row[2]), "status": str(row[3] or ""),
                              "job_id": str(row[4] or ""), "asset_id": str(row[5] or ""), "reason": str(row[6] or "")}
                for row in rows}

    def lock(self, context: TenantContext, campaign_id: str, key: str) -> dict[str, Any] | None:
        """The scene's target, held until the transaction ends; None without one."""
        row = self.connection.execute(
            "SELECT status, latest_job_id, active_asset_id FROM omnix_rpg_world_image_targets WHERE workspace_id = %s "
            "AND campaign_id = %s AND target_type = 'scene' AND target_id = %s FOR UPDATE",
            (context.workspace_id, campaign_id, scene_target(campaign_id, key))).fetchone()
        return None if row is None else {
            "status": str(row[0]), "job_id": str(row[1] or ""), "asset_id": str(row[2] or "")}

    def add(self, context: TenantContext, world_id: str, campaign_id: str, key: str, *, content_hash: str) -> None:
        """The scene's target, when it has none; two tabs at once make one."""
        self.connection.execute(
            """
            INSERT INTO omnix_rpg_world_image_targets (workspace_id, world_id, target_id, campaign_id, target_type,
                                                       entity_id, role, source_content_hash)
            VALUES (%s, %s, %s, %s, 'scene', %s, 'scene', %s)
            ON CONFLICT (workspace_id, world_id, target_id) DO NOTHING
            """,
            (context.workspace_id, world_id, scene_target(campaign_id, key), campaign_id, key, content_hash))

    def queued(self, context: TenantContext, campaign_id: str, key: str, *, job_id: str, prompt: str) -> None:
        self.connection.execute(
            "UPDATE omnix_rpg_world_image_targets SET status = 'queued', latest_job_id = %s, suggested_prompt = %s, "
            "metadata_jsonb = metadata_jsonb - 'reason', updated_at = CURRENT_TIMESTAMP WHERE workspace_id = %s "
            "AND campaign_id = %s AND target_type = 'scene' AND target_id = %s",
            (job_id, prompt, context.workspace_id, campaign_id, scene_target(campaign_id, key)))

    def heard(self, context: TenantContext, campaign_id: str, key: str, *, job_id: str, status: str, asset_id: str = "",
              reason: str = "") -> None:
        """What became of a job, unless another one was asked for since. A finished picture is the one shown; without
        one the picture before it stays."""
        self.connection.execute(
            """
            UPDATE omnix_rpg_world_image_targets
               SET status = %s, active_asset_id = COALESCE(NULLIF(%s, ''), active_asset_id),
                   review_state = CASE WHEN %s <> '' THEN 'approved' ELSE review_state END,
                   metadata_jsonb = (metadata_jsonb - 'reason') || %s::jsonb, updated_at = CURRENT_TIMESTAMP
             WHERE workspace_id = %s AND campaign_id = %s AND target_type = 'scene' AND target_id = %s
               AND latest_job_id = %s
            """,
            (status, asset_id, asset_id, json.dumps({"reason": reason} if reason else {}), context.workspace_id,
             campaign_id, scene_target(campaign_id, key), job_id))

    def remove(self, context: TenantContext, campaign_id: str, key: str) -> None:
        self.connection.execute(
            "DELETE FROM omnix_rpg_world_image_targets WHERE workspace_id = %s AND campaign_id = %s "
            "AND target_type = 'scene' AND target_id = %s",
            (context.workspace_id, campaign_id, scene_target(campaign_id, key)))


__all__ = ["PostgresRpgScenePictureRepository", "scene_target"]
