"""The provisions stall (docs/rpg/design/needs.md, Q-82): food and water to be had in every town and city district.

Every settlement (a town and the buildings in it, or a city's district and its venues: ``world/map_atlas.place_fields``)
gets one stall, made by code at launch and by the document upgrade: ``stall:<settlement>``, always there wherever in
the settlement the hero stands, selling the staples (meals and drinks eaten at the counter; rations, snacks and
waterskins by the count) that never sell out, at prices that are shares of the world's own meal. It never buys. The
world's own sellers come first when they sell the same thing (``rules/economy/trade.buy``).
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules.interactions import gear
from app.apps.rpg.rules.pricing import staple_price
from app.apps.rpg.rules.survival import FORAGED_FOOD, SIZES_KCAL, SIZES_ML, WATERSKIN
from app.apps.rpg.foundation.state.settlements import LAND
from app.apps.rpg.rules.unfound import came_in_play
from app.apps.rpg.rules.economy_figures import STALL_PREFIX, is_stall

TENT = "item:tent"
HOOD = "item:hood"
COARSE_RATION = "item:coarse-ration"
WORN_SLOTS = ("head", "body", "cloak")  # what a seller of clothes sells something for
STALL_NAME = "Provisions stall"
STAPLES_KIND = "staples"  # the stall's service kind: sold by the count, never bought back
# Each staple: its label, service kind (meal and drink are eaten at the counter), the item it adds, size, quality.
STAPLES: dict[str, dict[str, Any]] = {
    "meal": {"label": "A plain meal", "service_kind": "meal", "kcal": SIZES_KCAL["meal"], "quality": "plain"},
    "hearty_meal": {"label": "A hearty meal", "service_kind": "meal", "kcal": SIZES_KCAL["feast"], "quality": "good"},
    "drink": {"label": "A hot drink", "service_kind": "drink", "ml": SIZES_ML["cup"], "quality": "plain"},
    "ration": {"label": "Travel ration", "service_kind": STAPLES_KIND, "item_id": "item:ration", "category": "food",
               "kcal": SIZES_KCAL["ration"], "quality": "plain"},
    # As much as a travel ration and poor fare, at half its price: what a day's work always buys (Q-1079).
    "coarse_ration": {"label": "Coarse ration", "service_kind": STAPLES_KIND, "item_id": COARSE_RATION,
                      "category": "food", "kcal": SIZES_KCAL["ration"], "quality": "poor"},
    "snack": {"label": "Snack", "service_kind": STAPLES_KIND, "item_id": "item:snack", "category": "food",
              "kcal": SIZES_KCAL["snack"], "quality": "plain"},
    "waterskin": {"label": "Waterskin", "service_kind": STAPLES_KIND, "item_id": WATERSKIN, "category": "gear"},
    # A tent pitched at camp keeps the wet out (weather-and-seasons.md, 2.3, Q-272: ``shelter``).
    "tent": {"label": "Tent", "service_kind": STAPLES_KIND, "item_id": TENT, "category": "gear",
             "protects": ["shelter"]},
    # A hood hides the face (stealth-and-intrigue.md, 4, Q-913). ``where``: only the stall of a settlement where one of
    # the world's own sellers sells clothes has it.
    "hood": {"label": "Plain hood", "service_kind": STAPLES_KIND, "item_id": HOOD, "category": "clothing",
             "slot": "head", "covers": True, "where": "clothes"},
}


def staple_definitions() -> dict[str, dict[str, Any]]:
    """The engine's own definitions of what the stalls sell and foraging finds (gear-and-items.md section 3: origin
    ``staple``): a ration and a snack are food; the waterskin is a refillable drink, whose water is needs.md's."""
    rows: dict[str, dict[str, Any]] = {}
    for staple in STAPLES.values():
        if staple.get("item_id"):
            rows[staple["item_id"]] = {"name": staple["label"], "type": staple["category"], "origin": "staple",
                                       **{name: staple[name] for name in ("kcal", "quality", "protects", "slot", "covers")
                                          if name in staple}}
    rows[WATERSKIN] = {**rows[WATERSKIN], "kind": "drink", "refillable": True}
    rows[FORAGED_FOOD["item_id"]] = {"name": FORAGED_FOOD["name"], "type": FORAGED_FOOD["category"],
                                     "origin": "staple", "kcal": SIZES_KCAL["meal"], "quality": "plain"}
    return rows


def _coins(total: int) -> dict[str, int]:
    return Purse.of_copper(total).model_dump()


def settlements(world_model: Mapping[str, Any]) -> dict[str, str]:
    """Each settlement of the world model and the place its stall stands at: the town itself, else where the stall
    already stands, else the district's place with the most sellers, then the most people (its market or its docks, not
    the ruin whose name comes first); never one built or found since (building-and-places.md, 3.4)."""
    locations, providers = _d(world_model.get("locations")), _d(world_model.get("providers"))
    sellers = Counter(_s(_d(row).get("location_id")) for key, row in providers.items() if not is_stall(str(key)))
    people = Counter(_s(_d(row).get("location_id")) for row in _d(world_model.get("npcs")).values())
    places: dict[str, list[str]] = {}
    for location_id in sorted(locations):
        if came_in_play(_d(locations.get(location_id))):
            continue
        settlement = _s(_d(_d(locations.get(location_id)).get(LAND)).get("settlement"))
        if settlement:
            places.setdefault(settlement, []).append(location_id)
    found: dict[str, str] = {}
    for settlement, ids in places.items():
        stands = _s(_d(providers.get(f"{STALL_PREFIX}{settlement}")).get("location_id"))
        found[settlement] = (settlement if settlement in locations else stands if stands in ids
                             else min(ids, key=lambda place: (-sellers[place], -people[place], place)))
    return found


def _is_worn(world_model: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.interactions import gear_items

    row = {**item, **gear_items.definition(world_model, _s(item.get("item_id")), fallback=item)}
    kind = _s(_d(row.get("gear")).get("kind")) or _s(gear_items.derived(world_model, row).get("kind"))
    return gear.slot_of(kind) in WORN_SLOTS


def clothes_sold(world_model: Mapping[str, Any]) -> set[str]:
    """The settlements where one of the world's own sellers offers something for the head, the body or the shoulders."""
    locations, providers = _d(world_model.get("locations")), _d(world_model.get("providers"))
    found: set[str] = set()
    for provider_id, offers in _d(world_model.get("offers")).items():
        place = _d(locations.get(_s(_d(providers.get(provider_id)).get("location_id"))))
        settlement = _s(_d(place.get(LAND)).get("settlement"))
        if settlement and settlement not in found and not is_stall(str(provider_id)) and any(
                _is_worn(world_model, _d(item)) for offer in _l(offers)
                for item in _l(_d(_d(offer).get("effects")).get("items_added"))):
            found.add(settlement)
    return found


def stall_offers(world_model: Mapping[str, Any], provider_id: str, *, clothes: bool = False) -> list[dict[str, Any]]:
    offers = []
    for key, staple in STAPLES.items():
        if staple.get("where") == "clothes" and not clothes:
            continue
        offer: dict[str, Any] = {
            "offer_id": f"{provider_id}:{key}", "offer_key": key, "provider_id": provider_id,
            "label": staple["label"], "service_kind": staple["service_kind"], "staple": True,
            "price": _coins(staple_price(world_model, key)), "stock": None, "quality": staple["quality"]
            if "quality" in staple else "plain",
            **({"kcal": staple["kcal"]} if "kcal" in staple else {}), **({"ml": staple["ml"]} if "ml" in staple else {}),
        }
        if staple.get("item_id"):
            fields = {name: staple[name] for name in ("kcal", "quality", "slot", "covers") if name in staple}
            offer["effects"] = {"items_added": [{"item_id": staple["item_id"], "name": staple["label"], "quantity": 1,
                                                 "type": staple["category"], **fields}]}
        offers.append(offer)
    return offers


def with_stalls(world_model: Mapping[str, Any]) -> dict[str, Any]:
    """The world model with a provisions stall in each settlement (any it had are made afresh)."""
    model = dict(world_model)
    stand = settlements(model)  # a stall that is made afresh stays where it stood
    providers = {key: value for key, value in _d(model.get("providers")).items() if not is_stall(str(key))}
    offers = {key: value for key, value in _d(model.get("offers")).items() if not is_stall(str(key))}
    model["providers"], model["offers"] = providers, offers  # the world's own meals price the staples
    stalls: dict[str, Any] = {}
    stall_offer_rows: dict[str, Any] = {}
    dressed = clothes_sold(model)
    for settlement, location_id in stand.items():
        provider_id = f"{STALL_PREFIX}{settlement}"
        stalls[provider_id] = {"provider_id": provider_id, "provider_name": STALL_NAME, "location_id": location_id,
                               "settlement": settlement, "always_present": True, "service_kinds": [STAPLES_KIND]}
        stall_offer_rows[provider_id] = stall_offers(model, provider_id, clothes=settlement in dressed)
    model["providers"] = {**providers, **stalls}
    model["offers"] = {**offers, **stall_offer_rows}
    return model


__all__ = ["COARSE_RATION", "HOOD", "STALL_NAME", "STALL_PREFIX", "STAPLES", "STAPLES_KIND", "TENT", "clothes_sold",
           "is_stall", "settlements", "stall_offers", "with_stalls"]
