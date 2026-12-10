"""Version 33 (docs/rpg/design/enemies.md, step 3): what each creature is, how it fights, and the levels it is met at.

Each creature definition gets the ``kind``, ``archetype`` and ``levels`` its words, its company and its written level
tell (``rules/creature_kinds.completed``; one level for a boss, a unique creature or a region's master). A definition
whose habitats name nothing gets its kind's usual ones, with the terrains of the regions the world already places it
in (``rules/ecology.kind_habitats``). Each region the campaign's world reaches by road gets its danger band, derived
once and stored in the world model's ``region_play`` (an author's band is kept). Creatures already met, rooms already
built and a fight in progress are unchanged. Only the campaign's own copy of its world is read.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.creature_kinds import completed
from app.apps.rpg.rules.ecology import is_unique, kind_habitats, with_bands


def upgrade_levels(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    world_model = _sections.world_model_of(simulation)
    if isinstance(world_model, dict) and with_bands(world_model):
        world_model["region_play"] = with_bands(world_model)
    masters = {_d(_d(row).get("master")).get("creature")
               for row in _d(_d(world_model).get("region_play")).values()}
    creatures = _d(_sections.campaign_mechanics_of(simulation)).get("creatures")
    if not isinstance(creatures, dict):
        return document
    for key, row in list(creatures.items()):
        if isinstance(row, dict):
            creatures[key] = completed(row, single=is_unique(row) or key in masters)
    for key, habitats in kind_habitats(simulation).items():
        if isinstance(creatures.get(key), dict):
            creatures[key]["habitats"] = habitats
    return document


__all__ = ["upgrade_levels"]
