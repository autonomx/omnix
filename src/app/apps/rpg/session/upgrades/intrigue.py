"""Version 70 (docs/rpg/design/stealth-and-intrigue.md, section 16): the plain hood, on the stall of every settlement
where the world's own sellers sell clothes, with the engine's definition of it. Nothing else is given to a running
campaign: nobody is taken for somebody else, and no court is made up.

Deterministic and idempotent.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.economy.staples import HOOD, clothes_sold, staple_definitions, stall_offers
from app.apps.rpg.rules.economy_figures import is_stall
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
    if isinstance(world.get("offers"), dict):
        world["offers"] = _with_hoods(world)
    return document


def _with_hoods(world: dict[str, Any]) -> dict[str, Any]:
    """The offers with a hood on the stalls that sell one, after all they have already (shots, for one)."""
    offers, dressed = dict(world["offers"]), clothes_sold(world)
    for provider_id, rows in offers.items():
        settlement = _d(_d(world.get("providers")).get(provider_id)).get("settlement")
        if not is_stall(str(provider_id)) or settlement not in dressed or not isinstance(rows, list):
            continue
        if not any(isinstance(row, dict) and row.get("offer_key") == "hood" for row in rows):
            offers[provider_id] = [*rows, *(row for row in stall_offers(world, str(provider_id), clothes=True)
                                            if row["offer_key"] == "hood")]
    return offers


__all__ = ["upgrade_intrigue"]
