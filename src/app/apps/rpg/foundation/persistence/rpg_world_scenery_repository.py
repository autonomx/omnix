"""The pieces each world's scenes are drawn with, as they were chosen (docs/rpg/design/opening-screen.md, 2.4): a row of
the world's interior designs under a name no place has, or what the world's own bundle came with (its metadata's
``scenery``). Read only; ``genesis/worlds/scenery_authoring.py`` writes it through the designs' repository."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from app.persistence.tenant import TenantContext

SCENERY_ROW = "@scenery"  # beside the places' ids in ``omnix_rpg_map_interior_designs``
# While it is chosen again, or once that failed, the choice before it stands.
_CHOICE = ("COALESCE(NULLIF(design.design, '{}'::jsonb), NULLIF(design.previous_design, '{}'::jsonb), "
           "world.metadata_jsonb -> 'scenery')")
_DESIGN = ("LEFT JOIN omnix_rpg_map_interior_designs AS design ON design.workspace_id = world.workspace_id "
           "AND design.scope = 'world:' || world.id AND design.location_id = %s")


class PostgresRpgWorldSceneryRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def of_worlds(self, context: TenantContext, world_ids: Iterable[str]) -> dict[str, dict[str, Any]]:
        """The choices of those worlds that have one."""
        ids = list(world_ids)
        return _found(self.connection.execute(
            f"SELECT world.id, {_CHOICE} FROM omnix_rpg_worlds AS world {_DESIGN} "
            "WHERE world.workspace_id = %s AND world.id = ANY(%s) LIMIT %s",
            (SCENERY_ROW, context.workspace_id, ids, len(ids))).fetchall())

    def of_campaigns(self, context: TenantContext, campaign_ids: Iterable[str]) -> dict[str, dict[str, Any]]:
        """The choices of the worlds those campaigns are in, by campaign."""
        ids = list(campaign_ids)
        return _found(self.connection.execute(
            f"SELECT campaign.id, {_CHOICE} FROM omnix_rpg_campaigns AS campaign "
            "JOIN omnix_rpg_worlds AS world ON world.workspace_id = campaign.workspace_id "
            f"AND world.id = campaign.summary_jsonb #>> '{{manifest,world_id}}' {_DESIGN} "
            "WHERE campaign.workspace_id = %s AND campaign.id = ANY(%s) LIMIT %s",
            (SCENERY_ROW, context.workspace_id, ids, len(ids))).fetchall())


def _found(rows: Iterable[Any]) -> dict[str, dict[str, Any]]:
    return {str(row[0]): dict(row[1]) for row in rows if isinstance(row[1], dict)}


__all__ = ["SCENERY_ROW", "PostgresRpgWorldSceneryRepository"]
