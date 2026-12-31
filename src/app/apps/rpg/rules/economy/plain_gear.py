"""Plain gear on sale where a world's sellers have none (docs/rpg/improvements-after-hollowmere.md). Pure.

A world names its own sellers of weapons, armour and tools. One that names none (a forged world whose people trade in
other things) would leave the hero with what they set out with and nowhere to spend a purse. There, each tool stall of
the market sells the plain things of its kind of world, and the world's own common gear that no one else sells. Nothing
uncommon or unique is sold so: that is found, given or made. A world where anyone sells a weapon is left as it is.
The offers are the campaign's from its launch; one begun without them keeps the markets it has.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules.economy_figures import HOLDER_PREFIX, is_stall
from app.apps.rpg.rules.eras import genre_kind
from app.apps.rpg.rules.interactions import gear, gear_items

TOOL_STALL = ":tools"
STOCK, RESTOCK = 2, 1  # of each thing at a stall, and how many come a day
WORN_OR_WIELDED = {gear.WEAPON, gear.BODY, gear.SHIELD, gear.HELM, gear.CLOAK, gear.TOOL}

_ANY: dict[str, dict[str, Any]] = {"kit:hand-axe": {"name": "Hand Axe", "type": "weapon"},
        "kit:rope-coil": {"name": "Rope Coil", "type": "tool", "price": {"silver": 1}},
        "kit:field-kit": {"name": "Field Kit", "type": "tool", "price": {"silver": 2}}}
_OLD: dict[str, dict[str, Any]] = {"kit:iron-dagger": {"name": "Iron Dagger", "type": "weapon"},
        "kit:plain-spear": {"name": "Plain Spear", "type": "weapon"},
        "kit:leather-jerkin": {"name": "Leather Jerkin", "type": "armor"},
        "kit:wooden-shield": {"name": "Wooden Shield", "type": "shield"},
        "kit:travel-cloak": {"name": "Travel Cloak", "type": "clothing"},
        "kit:torch": {"name": "Torch", "type": "tool", "price": {"copper": 5}}}
_FUTURE: dict[str, dict[str, Any]] = {"kit:utility-knife": {"name": "Utility Knife", "type": "weapon"},
           "kit:steel-baton": {"name": "Steel Baton", "type": "weapon"},
           "kit:padded-jacket": {"name": "Padded Jacket", "type": "armor"},
           "kit:riot-shield": {"name": "Riot Shield", "type": "shield"},
           "kit:rain-cloak": {"name": "Rain Cloak", "type": "clothing"},
           "kit:flashlight": {"name": "Flashlight", "type": "tool", "price": {"silver": 1}}}


def plain_things(genre: str) -> dict[str, dict[str, Any]]:
    """The plain gear of the kind of world ``genre`` names, by its definition's id."""
    return {**(_FUTURE if genre_kind(genre) == "future" else _OLD), **_ANY}


def _family(row: Mapping[str, Any]) -> str:
    kind = gear.KINDS.get(_s(_d(row.get("gear")).get("kind")))
    return kind.family if kind else ""


def _sold(world: Mapping[str, Any]) -> set[str]:
    """What the world's own sellers (no stall of the engine's) have on sale, by its definition."""
    return {_s(added.get("item_id")) for provider, rows in _d(world.get("offers")).items()
            if not is_stall(_s(provider)) and not _s(provider).startswith(HOLDER_PREFIX)
            for offer in map(_d, _l(rows)) for added in map(_d, _l(_d(offer.get("effects")).get("items_added")))}


def _offer(world: Mapping[str, Any], stall: str, key: str, price: Any = None) -> dict[str, Any]:
    """One of the thing at ``price``, else for what it is worth at level 1."""
    holder = {"world_model": world}
    made = gear_items.instance_row(holder, gear_items.definition(holder, key), level=1)
    return {"offer_id": f"{stall}:{key}", "offer_key": key, "provider_id": stall, "label": made["name"],
            "service_kind": "shop_goods",
            "price": Purse.of_copper(gear_items.copper_of(price) or max(1, int(_d(made.get("gear")).get("value") or 1))
                                     ).model_dump(),
            "stock": STOCK, "restock_per_day": RESTOCK,
            "effects": {"items_added": [{"item_id": key, "name": made["name"], "quantity": 1,
                                         "type": made["category"]}]}}


def with_plain_gear(world_model: Mapping[str, Any], genre: str) -> dict[str, Any]:
    """The world model with its tool stalls selling plain gear and the world's own common gear, where no one in it sells
    a weapon; as it is where someone does, or where no market has a tool stall. What a stall sells already is left."""
    world = dict(world_model)
    holder = {"world_model": world}
    stalls = [_s(key) for key in _d(world.get("providers"))
              if _s(key).startswith(HOLDER_PREFIX) and _s(key).endswith(TOOL_STALL)]
    sold = _sold(world)
    if not stalls or any(_family(gear_items.definition(holder, key)) == gear.WEAPON for key in sold):
        return world
    plain = plain_things(genre)
    definitions = dict(_d(world.get("item_definitions")))
    for key, row in plain.items():
        row = {**row, "id": key, "origin": "kit"}
        definitions.setdefault(key, {**row, "gear": gear_items.derived(world, row)})
    world["item_definitions"] = definitions
    own = []
    for row in (gear_items.definition(holder, _s(_d(item).get("id"))) for item in _l(world.get("items"))):
        figures = _d(row.get("gear"))
        if (_family(row) in WORN_OR_WIELDED and _s(row.get("id")) not in sold and figures.get("unique") is not True
                and (_s(figures.get("rarity")) or "common") == "common"):
            own.append(_s(row.get("id")))
    offers = dict(_d(world.get("offers")))
    for stall in stalls:
        held = {_s(_d(offer).get("offer_key")) for offer in _l(offers.get(stall))}
        offers[stall] = [*_l(offers.get(stall)), *(_offer(world, stall, key, _d(plain.get(key)).get("price"))
                                                     for key in [*plain, *own] if key not in held)]
    world["offers"] = offers
    return world


__all__ = ["plain_things", "with_plain_gear"]
