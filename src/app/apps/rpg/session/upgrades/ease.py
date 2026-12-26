"""Version 81 (docs/rpg/improvements-after-vesper-9.md): the coarse ration, on every provisions stall of a running
campaign, with the engine's definition of it. The rest of what that note saves (when the hero last ate, a fight that goes
nowhere, food and beds given, turns left behind, where a line was told, pronouns, the warning of low supplies, a rising's
promise and paid weeks) is optional, and an older campaign has none of it yet.

Deterministic and idempotent.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.economy.staples import COARSE_RATION, staple_definitions, stall_offers
from app.apps.rpg.rules.economy_figures import is_stall
from app.apps.rpg.rules.interactions import gear_items

KEY = "coarse_ration"


def upgrade_ease(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    world = _sections.world_model_of(simulation) if isinstance(simulation, dict) else None
    if not isinstance(world, dict) or not isinstance(world.get("offers"), dict):
        return document
    offers = dict(world["offers"])
    for provider_id, rows in offers.items():
        if is_stall(str(provider_id)) and isinstance(rows, list) and not any(
                _d(row).get("offer_key") == KEY for row in rows):
            offers[provider_id] = [*rows, *(row for row in stall_offers(world, str(provider_id))
                                            if row["offer_key"] == KEY)]
    if offers == world["offers"]:
        return document
    world["offers"] = offers
    definitions = _d(world.get("item_definitions"))
    if COARSE_RATION not in definitions:
        row = staple_definitions()[COARSE_RATION]
        world["item_definitions"] = {**definitions, COARSE_RATION: {**row, "gear": gear_items.derived(world, row)}}
    return document


__all__ = ["upgrade_ease"]
