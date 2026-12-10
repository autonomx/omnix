"""Version 35 (docs/rpg/design/enemies.md, step 5): drops, bosses and the bestiary.

Every creature definition gets its drop definitions (``rules/loot.drop_definitions``), written beside the world's
items in ``world_model.item_definitions`` with origin ``drop``; a definition already there is kept. Wounds a boss was
left with stay under their old key, by its kind, and are read as before. The record of the world's creatures gets an
empty bestiary (what was met before the upgrade isn't known) and no calm region.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.loot import all_drop_definitions


def upgrade_loot(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    world = _sections.world_model_of(simulation)
    drops = all_drop_definitions(_d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures")))
    if isinstance(world, dict) and drops:
        world["item_definitions"] = {**drops, **_d(world.get("item_definitions"))}
    ecology = simulation.get("ecology")
    if not isinstance(ecology, dict):
        ecology = simulation["ecology"] = {}
    ecology.setdefault("bestiary", {})
    ecology.setdefault("calm", {})
    return document


__all__ = ["upgrade_loot"]
