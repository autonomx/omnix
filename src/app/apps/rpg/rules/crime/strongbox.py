"""Strongboxes (docs/rpg/design/crime-and-law.md, sections 0c and 6). Pure.

One strongbox to a private place or shop with an owner (``places.has_strongbox``). It holds coin from the owner's
account and 0 to 2 things of the owner's trade, rolled with ``crime:haul:<place>:<week>``; it is filled when the hero
first opens it in a week (``StrongboxRolled``: the coin moved from the owner's account into ``strongbox:<place>``, so
none is made), topped up to the week's roll, and locked always. Robbing it (``take``) is a theft of all it holds.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import ItemAdded, PurseChanged, StateChange, StrongboxRolled, StrongboxTaken
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import places as P
from app.apps.rpg.rules import whose_place

WEEK_DAYS = 7
COIN_MEALS = (2, 10)  # what a strongbox holds, in meals, rolled a week
MOST_THINGS = 2


def week(simulation: Mapping[str, Any]) -> int:
    return L.today(simulation) // WEEK_DAYS


def haul(simulation: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    return _d(_d(L.state(simulation).get(LB.HAULS)).get(place_id))


def account(place_id: str) -> str:
    return f"{B.STRONGBOX_PREFIX}{place_id}"


def coin_in(simulation: Mapping[str, Any], place_id: str) -> int:
    from app.apps.rpg.rules.economy import market_trade

    return B.cash_of(market_trade.book_of(simulation), account(place_id)) if market_trade.active(simulation) else 0


def _things(simulation: Mapping[str, Any], owner: str, key: str) -> list[dict[str, Any]]:
    """Up to ``MOST_THINGS`` things of the owner's trade: made as their offers' items are, at the offer's price."""
    from app.apps.rpg.rules.fight_core import deterministic_roll
    from app.apps.rpg.rules.economy.trade import bought_items, copper

    offers = [_d(offer) for offer in _l(_d(L.world_of(simulation).get("offers")).get(owner))
              if _l(_d(_d(offer).get("effects")).get("items_added"))]
    if not offers:
        return []
    count = deterministic_roll(f"{key}:count", 0, MOST_THINGS)
    out: list[dict[str, Any]] = []
    for n in range(count):
        offer = offers[deterministic_roll(f"{key}:thing:{n}", 0, len(offers) - 1)]
        for item in _l(_d(offer.get("effects")).get("items_added"))[:1]:
            for added in bought_items(simulation, _d(item), label=_s(offer.get("label")) or "it", count=1,
                                      offer_copper=copper(_d(offer.get("price")))):
                if isinstance(added, ItemAdded):
                    out.append({**added.model_dump(exclude={"type"}), "value": copper(_d(offer.get("price")))})
    return out


def filled(simulation: Mapping[str, Any], place_id: str) -> list[StateChange]:
    """The week's filling, when the strongbox has none yet this week: its things rolled, its coin topped up from the
    owner's account to the week's roll (never more than the account holds)."""
    from app.apps.rpg.rules.fight_core import deterministic_roll
    from app.apps.rpg.rules.economy import market_trade

    from app.apps.rpg.rules.crime import chest

    this_week = week(simulation)
    if haul(simulation, place_id).get("week") == this_week and haul(simulation, place_id):
        return []
    settlement = chest.settlement_of(simulation, place_id)
    if settlement and chest.empty_until(simulation, place_id) > L.today(simulation):
        return []  # a market chest emptied stays empty its days, whatever the week (undertakings.md, section 6)
    world = L.world_of(simulation)
    owner = "" if settlement else whose_place.owner_of(world, place_id)
    key = f"crime:haul:{place_id}:{this_week}"
    coins, owner_account = 0, ""
    if market_trade.active(simulation) and (owner or settlement):
        meal = L.meal(simulation)
        low, high = COIN_MEALS
        wanted = deterministic_roll(f"{key}:coin", low * meal, high * meal)
        owner_account = (chest.stall_of(simulation, settlement) if settlement
                         else market_trade.household_of_person(simulation, owner, ""))
        held = B.cash_of(market_trade.book_of(simulation), owner_account) if owner_account else 0
        coins = max(0, min(wanted - coin_in(simulation, place_id), held // chest.SHARE_PARTS if settlement else held))
        if not coins:
            owner_account = ""
    returned = [dict(row) for row in _l(haul(simulation, place_id).get("items")) if _d(row).get("returned")]
    things = [] if settlement else _things(simulation, owner, key)  # a market chest holds coin only
    return [StrongboxRolled(place_id=place_id, week=this_week, items=[*things, *returned],
                            coins=coins, owner_account=owner_account)]  # what was given back stays in the box


def contents(simulation: Mapping[str, Any], place_id: str, rolled: list[StateChange]) -> tuple[list[dict[str, Any]], int]:
    """What the strongbox holds once ``rolled`` (its filling, if any) is in: its things and its coin."""
    fill = next((change for change in rolled if isinstance(change, StrongboxRolled)), None)
    things = [dict(row) for row in (fill.items if fill else _l(haul(simulation, place_id).get("items")))]
    return things, coin_in(simulation, place_id) + (fill.coins if fill else 0)


def take(simulation: Mapping[str, Any], place_id: str, *, act_id: str, name: str
         ) -> tuple[list[StateChange], list[dict[str, Any]], int, list[str]]:
    """Everything in the strongbox into the hero's hands: (the changes, what was taken as the act records it, its
    value, the lines). Its things are marked as stolen, never merged with the hero's own."""
    from app.apps.rpg.rules.crime.steal import stolen_id
    from app.apps.rpg.rules.economy.trade import coins as told

    from app.apps.rpg.rules.crime import chest

    rolled = filled(simulation, place_id)
    things, coins = contents(simulation, place_id, rolled)
    owner = P.box_owner(simulation, place_id)
    changes: list[StateChange] = [*rolled, StrongboxTaken(place_id=place_id, item_indexes=list(range(len(things))),
                                                          coins=coins, empty_until=chest.emptied(simulation, place_id,
                                                                                                coins))]
    taken: list[dict[str, Any]] = []
    value = 0
    if coins:
        changes.append(PurseChanged(delta_copper=coins, reason=f"taken from {label(simulation, place_id, name)}",
                                    counterparty=account(place_id)))
        taken.append({"item_id": "coin", "quantity": coins, "source": "strongbox", "target": place_id,
                      "place_id": place_id, "value": coins})
        value += coins
    names = []
    for row in things:
        worth = int(row.pop("value", 0) or 0)
        row.pop("returned", None)
        added = ItemAdded(**row)
        new_id = stolen_id(added.item_id, act_id)
        changes.append(added.model_copy(update={"item_id": new_id, "fields": {
            **added.fields, "stolen_from": place_id, "stolen_owner": owner, "act_id": act_id}}))
        taken.append({"item_id": new_id, "quantity": added.quantity, "source": "strongbox", "target": place_id,
                      "place_id": place_id, "name": added.name, "value": worth})  # its worth, for restitution
        names.append(added.name)
        value += worth
    said = [*([told(coins, simulation)] if coins else []), *names]
    box = "the market chest" if chest.is_chest(simulation, place_id) else "the strongbox"
    lines = [f"Inside {box}: {', '.join(said)}. You take it all."] if said else [f"{box.capitalize()} is empty."]
    return changes, taken, value, lines


def label(simulation: Mapping[str, Any], place_id: str, name: str) -> str:
    """How a strongbox is named in a line: "the smith's strongbox", or "the market chest"."""
    from app.apps.rpg.rules.crime import chest

    return chest.NAME if chest.is_chest(simulation, place_id) else f"{name}'s strongbox"


__all__ = ["COIN_MEALS", "MOST_THINGS", "WEEK_DAYS", "account", "coin_in", "contents", "filled", "haul", "label",
           "take", "week"]
