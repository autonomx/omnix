"""What a hero short of money can still eat and where they can still sleep (docs/rpg/improvements-after-vesper-9.md, 3,
Q-1079). Pure: the coarse ration of the stall here, whether the purse covers a ration or a bed, and who points to it."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import survival
from app.apps.rpg.foundation.state.settlements import land_of, settlement_here

_IN_WANT = re.compile(r"\b(?:hungry|hunger|starv\w+|famished|eat|eaten|food|meals?|rations?|supper|dinner|breakfast|lunch|"
                      r"broke|penniless|poor|afford|money|coins?|credits?)\b", re.IGNORECASE)


def _stall_price(simulation: Mapping[str, Any], key: str) -> int | None:
    """What a staple costs at the stall of the settlement the hero stands in; ``None`` where there is no stall."""
    from app.apps.rpg.rules.economy_figures import is_stall
    from app.apps.rpg.rules.economy.trade import offers_of, price_of, sellers_here

    for provider in sellers_here(simulation):
        if is_stall(_s(provider.get("provider_id"))):
            for offer in offers_of(simulation, provider):
                if offer.get("offer_key") == key:
                    return price_of(simulation, provider, offer)[0]
    return None


def hungry(simulation: Mapping[str, Any]) -> bool:
    return int(survival.body_of(simulation)["hunger"]) >= survival.NEED_WARNING_AT


def short_of_food(simulation: Mapping[str, Any]) -> bool:
    """A hungry hero, in a settlement, who can't pay for a day's ration there."""
    from app.apps.rpg.rules.economy.trade import purse

    if not hungry(simulation):
        return False
    price = _stall_price(simulation, "ration")
    return price is not None and purse(simulation) < price


def short_of_bed(simulation: Mapping[str, Any]) -> bool:
    """A hero with no room or home here who can't pay for the cheapest bed let in the settlement (or where none is)."""
    from app.apps.rpg.rules.economy.property import home_here
    from app.apps.rpg.rules.economy.trade import price_of, purse

    here = settlement_here(simulation)
    if not here or home_here(simulation) or any(
            _d(row).get("service_kind") == "lodging" and _d(row).get("status") == "active"
            for row in _l(simulation.get("active_services"))):
        return False
    world = _d(_sections.world_model_of(simulation))
    providers, places = _d(world.get("providers")), _d(world.get("locations"))
    prices = [price_of(simulation, seller, _d(offer))[0] for seller_id, offers in _d(world.get("offers")).items()
              if (seller := _d(providers.get(seller_id)))
              and land_of(_d(places.get(_s(seller.get("location_id"))))).get("settlement") == here
              for offer in _l(offers) if _d(offer).get("service_kind") == "lodging"]
    return not prices or min(prices) > purse(simulation)


def coarse_told(simulation: Mapping[str, Any]) -> str:
    """The cheapest food there is here, and its price; "" where no stall sells it."""
    from app.apps.rpg.rules.economy.trade import coins

    price = _stall_price(simulation, "coarse_ration")
    return "" if price is None else f"a coarse ration, poor fare but a day's food, is {coins(price, simulation)} at the provisions stall"


def pointed_to(simulation: Mapping[str, Any], offer: Mapping[str, Any]) -> list[str]:
    """What a seller adds when the purse is short of the food asked for: the coarse ration, unless that was it."""
    items = [_d(item) for item in _l(_d(offer.get("effects")).get("items_added"))]
    if offer.get("offer_key") == "coarse_ration" or offer.get("service_kind") != "meal" and not any(item.get("kcal") for item in items):
        return []
    told = coarse_told(simulation)
    return [f"The cheapest food here: {told}."] if told else []


def heard_in_want(simulation: Mapping[str, Any], text: str) -> tuple[dict[str, str], ...]:
    """What anybody tells a hungry hero short of money who speaks of food or of money: where the cheapest food is."""
    if not _IN_WANT.search(text) or not short_of_food(simulation):
        return ()
    told = coarse_told(simulation)
    return ({"the_cheapest_food_here": f"{told}; they may point the hero to it"},) if told else ()


__all__ = ["coarse_told", "heard_in_want", "hungry", "pointed_to", "short_of_bed", "short_of_food"]
