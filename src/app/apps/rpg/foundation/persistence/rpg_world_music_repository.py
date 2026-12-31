"""The music of the world a campaign is in, and who else uses a sound (docs/rpg/design/music.md, 3). Read only: the
pieces are in the world's metadata, which ``genesis/worlds/world_music.py`` writes."""
from __future__ import annotations

import json
from typing import Any

from app.persistence.keyset import keyset_rows
from app.persistence.tenant import TenantContext


class PostgresRpgWorldMusicRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def of_campaign(self, context: TenantContext, campaign_id: str) -> dict[str, Any] | None:
        """The metadata of the campaign's world, as far as it is music; ``None`` when there is no such campaign, and
        empty for one whose world is gone."""
        row = self.connection.execute(
            "SELECT world.metadata_jsonb -> 'music' FROM omnix_rpg_campaigns AS campaign "
            "LEFT JOIN omnix_rpg_worlds AS world ON world.workspace_id = campaign.workspace_id "
            "AND world.id = campaign.summary_jsonb #>> '{manifest,world_id}' "
            "WHERE campaign.workspace_id = %s AND campaign.id = %s", (context.workspace_id, campaign_id)).fetchone()
        return None if row is None else {"music": row[0]} if isinstance(row[0], dict) else {}

    def sounds_of_world(self, context: TenantContext, world_id: str) -> list[str]:
        """The sounds that go with a world: its pieces', and those of the songs of the campaigns bound to it."""
        rows = keyset_rows(
            self.connection,
            "SELECT asset_id FROM (SELECT piece ->> 'asset_id' AS asset_id FROM omnix_rpg_worlds AS world, "
            "jsonb_path_query(world.metadata_jsonb, '$.music.pieces[*]') AS piece "
            "WHERE world.workspace_id = %s AND world.id = %s "
            "UNION SELECT song.asset_id FROM omnix_rpg_campaign_songs AS song "
            "JOIN omnix_rpg_campaign_world_bindings AS bound ON bound.workspace_id = song.workspace_id "
            "AND bound.campaign_id = song.campaign_id WHERE bound.workspace_id = %s AND bound.world_id = %s) AS sounds "
            "WHERE asset_id <> ''",
            (context.workspace_id, world_id, context.workspace_id, world_id), key=("asset_id",))
        return [str(row[0]) for row in rows]

    def is_used(self, context: TenantContext, asset_id: str) -> bool:
        """Whether a piece of any of the workspace's worlds is this sound: a copied world shares its files."""
        named = json.dumps({"music": {"pieces": [{"asset_id": asset_id}]}})
        return self.connection.execute(
            "SELECT 1 FROM omnix_rpg_worlds WHERE workspace_id = %s AND metadata_jsonb @> %s::jsonb LIMIT 1",
            (context.workspace_id, named)).fetchone() is not None


__all__ = ["PostgresRpgWorldMusicRepository"]
