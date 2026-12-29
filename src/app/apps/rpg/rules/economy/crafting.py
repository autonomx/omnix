"""The stations and the act of making (docs/rpg/design/world-economy.md, section 14; professions.md). Pure.

The trades own what is made and how (``rules/crafts``): the shapes and recipes, the levels, the patterns, the check.
Here is who rents a station, what a craft aims at, what could be made here, and the act itself for the turn that makes one.

- **The station** is a provider here who offers it (a smith's forge or workbench; an apothecary's or healer's table),
  rented for the hours at ``STATION_RENT_K`` times the market's hourly wage, paid to them.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.crafts import trades
from app.apps.rpg.rules.crafts.making import craft as make, may_make, needs_told, station_for
from app.apps.rpg.rules.crafts.recipes import FORGE, HEARTH, SHAPES, TABLE, USED_UP_SHAPES, WORKBENCH, recipe
from app.apps.rpg.rules.economy.livelihood import Outcome
from app.apps.rpg.rules.economy.wares import providers_here
from app.apps.rpg.rules.interactions.gear_items import definition_id_of

_MADE_TOLD = 6  # how many of the things that can be made here a line names
STATION_NAMES = {FORGE: "a forge", WORKBENCH: "a workbench", TABLE: "an apothecary's table", HEARTH: "a kitchen hearth"}
STATION_SERVICES = {FORGE: {"repair", "upgrade"}, WORKBENCH: {"repair", "upgrade"}, TABLE: set(),
                    HEARTH: {"meal"}}
STATION_KEEPERS = {
    FORGE: re.compile(r"\b(smith|blacksmith|armou?rer|farrier|forge)", re.I),
    WORKBENCH: re.compile(r"\b(smith|carpenter|joiner|tailor|weaver|tanner|leather|cobbler|tinker|crafts)", re.I),
    TABLE: re.compile(r"\b(apothecar|alchemi|herbal|healer|physician|chemist|medic)", re.I),
    HEARTH: re.compile(r"\b(cook|baker|innkeep|tavern|brewer|alewife|barkeep)", re.I),
}


def definition_aimed_at(simulation: Mapping[str, Any], target_id: str) -> str:
    """The definition an act of a trade aims at: an offer's item, a carried thing's definition, or a definition's id."""
    world = _d(_sections.world_model_of(simulation))
    for offers in _d(world.get("offers")).values():
        for offer in _l(offers):
            if _s(_d(offer).get("offer_id")) == target_id:
                added = next((_d(row) for row in _l(_d(_d(offer).get("effects")).get("items_added"))), {})
                return _s(added.get("item_id"))
    items = _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))
    for item in items:
        if target_id in {_s(_d(item).get("item_id")), _s(_d(item).get("id"))}:
            return definition_id_of(_d(item))
    return target_id


def rents(simulation: Mapping[str, Any], provider: Mapping[str, Any], station: str) -> bool:
    """Whether a provider keeps ``station`` and rents it."""
    from app.apps.rpg.rules.occupation import role_of

    if provider.get("stands") is True or provider.get("always_present") is True:
        return False  # a market's stall or a provisions stall rents nothing
    if set(_l(provider.get("service_kinds"))) & STATION_SERVICES[station]:
        return True
    keeper = _s(provider.get("npc_id")) or _s(provider.get("provider_id"))
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    if station == TABLE and _d(people.get(keeper)).get("heals") is True:  # who the world says treats the sick
        return True
    return bool(STATION_KEEPERS[station].search(" ".join((role_of(simulation, keeper) if keeper in people else "",
                                                          _s(provider.get("provider_name"))))))


def station_here(simulation: Mapping[str, Any], station: str) -> dict[str, Any]:
    """The provider here who rents ``station``, or {}."""
    return next((row for row in providers_here(simulation) if rents(simulation, row, station)), {})


def makeable(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """What the hero could aim a making at, by definition: the things they carry, see on offer or have the pattern of,
    those their trades let them make and a station here is for."""
    from app.apps.rpg.rules.economy.trade import offers_of, sellers_here

    items = _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))
    targets = [*(_s(_d(item).get("item_id") or _d(item).get("id")) for item in items),
               *(_s(offer.get("offer_id")) for provider in sellers_here(simulation)
                 for offer in offers_of(simulation, provider)),
               *trades.patterns(simulation)]
    found: dict[str, dict[str, Any]] = {}
    for definition_id in dict.fromkeys(definition_aimed_at(simulation, target) for target in targets if target):
        made = recipe(simulation, definition_id)
        if not made.get("refused") and not may_make(simulation, made) and station_for(simulation, made["station"])[0]:
            found[definition_id] = made
    return found


def made_here(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero could make at a station here, each with what it takes ("Rain Cloak (2 × Cloth)")."""
    told = {made["name"]: f"{made['name']} ({needs_told(simulation, made)})" for made in makeable(simulation).values()}
    return list(told.values())[:_MADE_TOLD]


def craft(simulation: Mapping[str, Any], target_id: str, *, turn_key: str, number: int = 0,
          agreed: Iterable[str] = (), things: tuple[str, ...] = ()) -> Outcome:
    """``target_id``'s thing made at a station here from the hero's goods (section 14). One who names nothing, or
    nothing that can be made, is told what could be."""
    aimed = definition_aimed_at(simulation, target_id) if target_id else ""
    refused = _s(recipe(simulation, aimed).get("refused")) if aimed else "What would you make?"
    if refused:
        here = made_here(simulation)
        told = (f" Here you could make {'; '.join(here)}." if here else
                "" if aimed else " Nothing you carry or see on offer can be made here.")
        return Outcome(lines=[refused + told], refused=True)
    return make(simulation, aimed, turn_key=turn_key, number=number, agreed=agreed, things=things)


__all__ = ["FORGE", "HEARTH", "SHAPES", "STATION_KEEPERS", "STATION_NAMES", "STATION_SERVICES", "TABLE",
           "USED_UP_SHAPES", "WORKBENCH", "craft", "definition_aimed_at", "made_here", "makeable", "recipe", "rents",
           "station_here"]
