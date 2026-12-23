"""Crafting (docs/rpg/design/world-economy.md, section 14): an item made from the trade goods the hero carries, at a
station rented here by the hour. Pure.

- **What can be made:** any definition the world knows (one sold here, one carried) that isn't unique and has a
  family with a recipe shape below. The shape is the code's closed list, by the definition's gear family: the
  groups of goods it takes and in what shares, the station and the hours.
- **Inputs** are sized from what the made thing is worth at the hero's level (gear-and-items.md makes it): their
  worth at base prices is ``RECIPE_INPUT_K`` of the output's, a whole unit of each group at least, so an output never
  beats its inputs by more than a quarter (section 14's band). They are the hero's goods of those groups, taken from
  the pack; the market sells them at its ask, and the output sells at the bid, which falls as the hero sells.
- **The station** is a provider here who offers it (a smith's forge or workbench; an apothecary's or healer's table),
  rented for the hours at ``STATION_RENT_K`` times the market's hourly wage, paid to them.
- **The check:** a d20 and the hero's better of Intelligence and Dexterity against a moderate difficulty; a strong
  result makes the piece one rarity better, a bad one (5 or more short) one worse, never below common.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import rolls
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.livelihood import Outcome, hourly_k

FORGE, WORKBENCH, TABLE, HEARTH = "forge", "workbench", "table", "hearth"
# (station, hours, {group: share of the inputs' worth in thousandths}) by gear family; what is used up, by its kind.
SHAPES: dict[str, tuple[str, int, dict[str, int]]] = {
    "weapon": (FORGE, 4, {"metal": 700, "timber": 300}),
    "body": (FORGE, 6, {"metal": 600, "cloth": 400}),
    "shield": (FORGE, 3, {"timber": 500, "metal": 500}),
    "helm": (FORGE, 3, {"metal": 1000}),
    "cloak": (WORKBENCH, 3, {"cloth": 1000}),
    "jewel": (FORGE, 4, {"metal": 500, "luxury": 500}),
    "tool": (WORKBENCH, 3, {"metal": 400, "timber": 300, "materials": 300}),
}
USED_UP_SHAPES: dict[str, tuple[str, int, dict[str, int]]] = {
    "potion": (TABLE, 2, {"medicine": 700, "materials": 300}),
    "herb": (TABLE, 1, {"materials": 1000}),
    "remedy": (TABLE, 2, {"medicine": 700, "materials": 300}),  # disease-and-medicine.md, 5
    "bomb": (TABLE, 2, {"materials": 500, "fuel": 500}),
    "food": (HEARTH, 1, {"food": 1000}),
    "drink": (HEARTH, 2, {"drink": 1000}),
}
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


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _definition_of(simulation: Mapping[str, Any], target_id: str) -> str:
    """The definition a craft aims at: an offer's item, a carried thing's definition, or a definition's id."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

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


def recipe(simulation: Mapping[str, Any], definition_id: str) -> dict[str, Any]:
    """The recipe for ``definition_id`` at the hero's level: its row, family, station, hours, the output's worth and
    the units of each group it takes; {"refused": why} when it can't be made."""
    from app.apps.rpg.rules.interactions import gear
    from app.apps.rpg.rules.interactions.gear_items import definition, hero_level, instance_row

    row = definition(simulation, definition_id)
    if not row:
        return {"refused": "You know of no such thing to make."}
    derived = _d(row.get("gear"))
    kind = gear.KINDS.get(_s(derived.get("kind")))
    shape = (USED_UP_SHAPES.get(kind.name) if kind.family == gear.USED_UP else SHAPES.get(kind.family)) if kind else None
    name = _s(row.get("name")) or definition_id
    if derived.get("unique") is True or shape is None:
        return {"refused": f"{name} is not something you can make."}
    station, hours, shares = shape
    worth = _int(_d(instance_row(simulation, row, level=hero_level(simulation)).get("gear")).get("value"))
    bases = {group: _base(simulation, group) for group in sorted(shares)}
    missing = sorted(group for group, base in bases.items() if not base)
    if missing:
        return {"refused": f"{name} is made from {' and '.join(missing)}, which no market here deals in."}
    units = {group: max(1, -(-worth * share * F.RECIPE_INPUT_K // (F.K * F.K * bases[group])))
             for group, share in sorted(shares.items())}
    return {"row": row, "name": name, "family": kind.family, "station": station, "hours": hours, "worth": worth,
            "units": units, "bases": bases}


def _base(simulation: Mapping[str, Any], group: str) -> int:
    """A group's base price where the world trades it; the gathered materials' everywhere (a mine's and a forest's,
    section 13); else 0: it can't be had."""
    from app.apps.rpg.rules.economy.livelihood import GATHERED_GROUP

    goods = _d(market_trade.model_of(simulation).get("goods"))
    traded = next((_int(_d(good).get("base")) for _, good in sorted(goods.items())
                   if _s(_d(good).get("group")) == group), 0)
    return max(1, traded) if traded else (F.BASE[GATHERED_GROUP] if group == GATHERED_GROUP else 0)


def _carried_goods(simulation: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """The hero's trade goods by group: their pack rows, in pack order."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    from app.apps.rpg.rules.economy.markets import GOODS_PREFIX

    goods = _d(market_trade.model_of(simulation).get("goods"))
    out: dict[str, list[dict[str, Any]]] = {}
    for item in _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items")):
        held = definition_id_of(_d(item))
        # a good the world trades by its group; a derived good (gathered materials) by its own id
        group = _s(_d(goods.get(held)).get("group")) or (held.removeprefix(GOODS_PREFIX)
                                                          if held.startswith(GOODS_PREFIX) else "")
        if group:
            out.setdefault(group, []).append(_d(item))
    return out


def _count(item: Mapping[str, Any]) -> int:
    return max(1, _int(item.get("qty") or item.get("quantity")))


def station_here(simulation: Mapping[str, Any], station: str) -> dict[str, Any]:
    """The provider here who rents ``station``, or {}."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.economy.trade import _providers_here

    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    for provider in _providers_here(simulation):
        if provider.get("stands") is True or provider.get("always_present") is True:
            continue  # a market's stall or a provisions stall rents nothing
        if set(_l(provider.get("service_kinds"))) & STATION_SERVICES[station]:
            return provider
        from app.apps.rpg.rules.occupation import role_of

        keeper = _s(provider.get("npc_id")) or _s(provider.get("provider_id"))
        if STATION_KEEPERS[station].search(" ".join((role_of(simulation, keeper) if keeper in people else "",
                                                     _s(provider.get("provider_name"))))):
            return provider
    return {}


def _label(simulation: Mapping[str, Any], group: str) -> str:
    """A group's good as the market here names it."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.economy.markets import good_name

    goods = _d(market_trade.model_of(simulation).get("goods"))
    key = next((key for key, good in sorted(goods.items()) if _s(_d(good).get("group")) == group), "")
    return good_name(_d(_sections.world_model_of(simulation)), market_trade.model_of(simulation), key) if key else group


def made_here(simulation: Mapping[str, Any]) -> list[str]:
    """What could be made at a station here, each with the goods it takes ("Rain Cloak (2 × Cloth)"): of the things
    the hero carries or sees on offer, which are what a line can name."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.economy.property import own_stations
    from app.apps.rpg.rules.economy.trade import offers_of, sellers_here

    items = _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))
    targets = [*(_s(_d(item).get("item_id") or _d(item).get("id")) for item in items),
               *(_s(offer.get("offer_id")) for provider in sellers_here(simulation)
                 for offer in offers_of(simulation, provider))]
    own, found = own_stations(simulation), {}
    for definition_id in dict.fromkeys(_definition_of(simulation, target) for target in targets if target):
        made = recipe(simulation, definition_id)
        if not made.get("refused") and (made["station"] in own or station_here(simulation, made["station"])):
            takes = ", ".join(f"{units} × {_label(simulation, group)}" for group, units in made["units"].items())
            found[made["name"]] = f"{made['name']} ({takes})"
    return list(found.values())[:_MADE_TOLD]


def craft(simulation: Mapping[str, Any], target_id: str, *, turn_key: str) -> Outcome:
    """``target_id``'s thing made at a station here from the hero's goods (section 14)."""
    from app.apps.rpg.foundation.state.changes import ItemAdded, ItemRemoved, PurseChanged
    from app.apps.rpg.rules.checks import DIFFICULTIES
    from app.apps.rpg.rules.dice import die
    from app.apps.rpg.rules.economy.trade import _paid_to, coins, purse
    from app.apps.rpg.rules.interactions import gear
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of, hero_level, instance_row
    from app.apps.rpg.rules.settings import check_shift

    made = recipe(simulation, _definition_of(simulation, target_id)) if target_id else {"refused": "What would you make?"}
    if made.get("refused"):
        here = made_here(simulation)
        return Outcome(lines=[_s(made["refused"]) + (f" Here you could make {'; '.join(here)}." if here else
                                                     "" if target_id else " Nothing you carry or see on offer can be made here.")],
                       refused=True)
    name, station, hours = made["name"], made["station"], made["hours"]
    carried = _carried_goods(simulation)
    short = {group: units - sum(_count(row) for row in carried.get(group, ()))
             for group, units in made["units"].items()}
    if any(lack > 0 for lack in short.values()):
        needs = ", ".join(f"{units} × {_label(simulation, group)}" for group, units in made["units"].items())
        lacks = ", ".join(f"{lack} more {_label(simulation, group)}" for group, lack in short.items() if lack > 0)
        return Outcome(lines=[f"To make {name} you need {needs}; you lack {lacks}. The market sells them."],
                       refused=True)
    from app.apps.rpg.rules.economy.property import own_stations

    own = station in own_stations(simulation)  # the hero's workshop or house (world-economy.md, 19)
    keeper = {"provider_name": "your own", "own": True} if own else station_here(simulation, station)
    if not keeper:
        return Outcome(lines=[f"There is no {STATION_NAMES[station].split(' ', 1)[1]} here to rent; {name} is made "
                              f"at {STATION_NAMES[station]}."], refused=True)
    market = market_trade.market_here(simulation)
    rent = 0 if own else (max(1, F.half_up(hourly_k(simulation, market) * hours * F.STATION_RENT_K, F.K * F.K))
                          if market else hours)
    if purse(simulation) < rent:
        return Outcome(lines=[f"Renting {STATION_NAMES[station]} for {hours} hours costs {coins(rent, simulation)}; "
                              f"you have {coins(purse(simulation), simulation)}."], refused=True)
    target = DIFFICULTIES["moderate"] + check_shift(simulation)
    natural = rolls.d20(f"craft.{made['row']['id']}|{turn_key}").natural
    terms = [rolls.attribute_term(simulation, "intelligence", "dexterity")]
    bonus = rolls.total(terms)
    total = natural + bonus
    rarity = _s(_d(made["row"].get("gear")).get("rarity")) or "common"
    at = gear.RARITIES.index(rarity) if rarity in gear.RARITIES else 0
    step = 1 if total >= target + 5 or natural == 20 else -1 if total < target - 5 or natural == 1 else 0
    made_rarity = gear.RARITIES[max(0, min(len(gear.RARITIES) - 1, at + step))]
    changes: list[Any] = []
    for group, units in sorted(made["units"].items()):  # the inputs, from the pack in its order
        for row in carried[group]:
            if units <= 0:
                break
            taken = min(units, _count(row))
            changes.append(ItemRemoved(item_id=_s(row.get("item_id") or row.get("id")), quantity=taken,
                                       definition_id=definition_id_of(row)))
            units -= taken
    if rent:
        changes.append(PurseChanged(delta_copper=-rent, reason=f"rented {STATION_NAMES[station]}",
                                    counterparty=_paid_to(simulation, keeper)))
    row = {**made["row"], "gear": {**_d(made["row"].get("gear")), "rarity": made_rarity}}
    stack = instance_row(simulation, row, level=hero_level(simulation))
    extra = {key: value for key, value in stack.items()
             if key not in {"item_id", "name", "qty", "category", "definition_id", "gear"}}
    changes.append(ItemAdded(item_id=stack["item_id"], name=stack["name"], quantity=1, category=stack["category"],
                             fields=extra, definition_id=stack["definition_id"], gear=stack["gear"], made=True))
    roll = f"d20 {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} against {target}"
    how = {1: f"; it comes out finer than you meant ({made_rarity})",
           -1: f"; it comes out rougher than you meant ({made_rarity})" if made_rarity != rarity else ""}.get(step, "")
    keeper_name = _s(keeper.get("provider_name"))
    at = (f"You work {hours} hours at your own {STATION_NAMES[station].split(' ', 1)[1]}" if own else
          f"You rent {keeper_name}'s {STATION_NAMES[station].split(' ', 1)[1]} for {hours} hours "
          f"({coins(rent, simulation)})")
    return Outcome(changes, [f"{at} and make {name} ({roll}){how}."],
                   minutes=hours * 60,
                   rolls=(die("Craft", natural, bonus=bonus, against=target,
                              result="success" if step >= 0 else "failure", chosen=True, terms=terms),))


__all__ = ["FORGE", "HEARTH", "SHAPES", "STATION_NAMES", "TABLE", "USED_UP_SHAPES", "WORKBENCH", "craft", "made_here", "recipe", "station_here"]
