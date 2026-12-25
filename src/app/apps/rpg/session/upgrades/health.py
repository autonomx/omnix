"""Version 70 (docs/rpg/design/disease-and-medicine.md, sections 5 and 10): the ``health`` part, empty, and medicine to
be bought: the definitions of bandages, splints and remedies, and each medicine stall's offers of them, put in place of
any that an older step's call of today's ``markets.founded`` already made. Nobody falls ill by it, and no plague event
is converted. A town's people already here came by now: the clock's minute, on any record of them without one.

Deterministic and idempotent.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

HEALTH = "health"


def _supplied(world: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.economy.markets import ECONOMY
    from app.apps.rpg.rules.economy_figures import HOLDER_PREFIX
    from app.apps.rpg.rules.health.supplies import supply_definitions, supply_offers
    from app.apps.rpg.rules.interactions.gear_items import derived

    if not isinstance(world.get(ECONOMY), dict):
        return world
    out = dict(world)
    made = supply_definitions(out)
    out["item_definitions"] = {**_d(world.get("item_definitions")),
                               **{key: {**row, "gear": derived(out, row)} for key, row in made.items()}}
    offers = dict(_d(world.get("offers")))
    for holder, rows in sorted(offers.items()):
        if str(holder).startswith(HOLDER_PREFIX) and str(holder).endswith(":medicine"):
            offers[holder] = [*(row for row in _l(rows) if _s(_d(row).get("offer_key")) not in made),
                              *supply_offers(out, str(holder))]
    out["offers"] = offers
    return out


def upgrade_health(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    if not isinstance(simulation.get(HEALTH), dict):
        simulation[HEALTH] = {}
    now = _d(simulation.get("environment")).get("absolute_minutes")
    for unit, row in sorted(_d(_sections.population_of(simulation)).items()):
        if isinstance(row, dict) and "minute" not in row:
            row["minute"] = now if isinstance(now, int) and not isinstance(now, bool) else 0
    world = _sections.world_model_of(simulation)
    if isinstance(world, dict):
        simulation["world_model"] = _supplied(world)
    return document


__all__ = ["HEALTH", "upgrade_health"]
