"""Version 70 (docs/rpg/design/stealth-and-intrigue.md, section 16): the plain hood, on the stall of every settlement
where the world's own sellers sell clothes, with the engine's definition of it. Nothing else is given to a running
campaign: nobody is taken for somebody else, and no court is made up.

Deterministic and idempotent.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.economy.staples import HOOD, staple_definitions, with_stalls
from app.apps.rpg.rules.interactions import gear_items


def upgrade_intrigue(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    world = _sections.world_model_of(simulation) if isinstance(simulation, dict) else None
    if not isinstance(world, dict) or not isinstance(world.get("locations"), dict):
        return document
    definitions = _d(world.get("item_definitions"))
    if HOOD not in definitions:
        row = staple_definitions()[HOOD]
        world["item_definitions"] = {**definitions, HOOD: {**row, "gear": gear_items.derived(world, row)}}
    stalled = with_stalls(world)
    world["providers"], world["offers"] = stalled["providers"], stalled["offers"]
    return document


__all__ = ["upgrade_intrigue"]
