"""Ammunition bought and sold (docs/rpg/design/ammunition.md, section 5). Pure.

Every provisions stall sells, by the bundle and always, the shots of each shooting weapon the world defines and of any the
hero sets out with or comes to own by a story; and, in a world whose abilities need a shooting weapon that no one sells,
a plain bow. The offers are stored with the stall's others: written at launch once the hero's pack is made, by the
campaign's upgrade, and by whatever brings a weapon of a new type into play (``new_offers``, carried by its change).
Shots are bought back by the whole bundle, for half at most of the cheapest anyone asks.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import ItemRemoved, PurseChanged, StateChange, TradeRemembered
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules.ability_use import needs_a_shooter
from app.apps.rpg.rules.economy import trade
from app.apps.rpg.rules.economy.staples import STAPLES_KIND
from app.apps.rpg.rules.economy_figures import is_stall
from app.apps.rpg.rules.interactions import ammunition, gear_items
from app.apps.rpg.foundation.state.reads import world_held_by as _world

PLAIN_WEAPON = "kit:shortbow"  # the kit's, for a world that has no shooting weapon of its own to sell or to give
BUY_BACK = 0.5


# -- what the stalls sell --------------------------------------------------------------------------------------------------
def _offer(stall: str, key: str, label: str, price: int, item: Mapping[str, Any]) -> dict[str, Any]:
    return {"offer_id": f"{stall}:{key}", "offer_key": key, "provider_id": stall, "label": label,
            "service_kind": STAPLES_KIND, "staple": True, "price": Purse.of_copper(price).model_dump(), "stock": None,
            "quality": "plain", "effects": {"items_added": [dict(item)]}}


def _shots_offer(world: Mapping[str, Any], stall: str, type_id: str) -> dict[str, Any]:
    kind, shots = ammunition.types_of(world)[type_id], ammunition.definition_id(type_id)
    return _offer(stall, shots, kind.bundle_words, ammunition.bundle_price(world, kind), {
        "item_id": shots, "name": _s(ammunition.definitions(world)[shots]["name"]), "quantity": kind.bundle,
        "type": ammunition.KIND})


def _weapon_offer(world: Mapping[str, Any], stall: str) -> dict[str, Any]:
    holder = {"world_model": world}
    made = gear_items.instance_row(holder, gear_items.definition(holder, PLAIN_WEAPON), level=1)
    return _offer(stall, PLAIN_WEAPON, made["name"], int(_d(made.get("gear")).get("value") or 1), {
        "item_id": PLAIN_WEAPON, "name": made["name"], "quantity": 1, "type": "weapon"})


def _stalls(world: Mapping[str, Any]) -> list[str]:
    return [_s(provider) for provider in _d(world.get("providers")) if is_stall(_s(provider))]


def weapon_on_sale(world: Mapping[str, Any]) -> bool:
    """Whether anyone in the world but a stall sells a weapon that shoots (a thrown one doesn't count)."""
    for provider, rows in _d(world.get("offers")).items():
        for offer in map(_d, _l(rows)) if not is_stall(_s(provider)) else ():
            for added in map(_d, _l(_d(offer.get("effects")).get("items_added"))):
                row = gear_items.definition({"world_model": world}, _s(added.get("item_id")))
                if _s(_d(row.get("gear")).get("kind")) in ammunition.SHOOTING:
                    return True
    return False


def needed(world: Mapping[str, Any], abilities: Iterable[Mapping[str, Any]]) -> bool:
    """Whether an ability of the world's tree needs a shooting weapon that no one there sells."""
    return any(needs_a_shooter(row) for row in abilities) and not weapon_on_sale(world)


def with_ammunition(world_model: Mapping[str, Any], *, pack: Iterable[Mapping[str, Any]] = (),
                    abilities: Iterable[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """The world model with its stalls selling what section 5 says: the types of the world's own shooting weapons and of
    those in ``pack``, and the plain bow with its arrows where ``abilities`` need one no one sells. What a stall sells
    already is left as it is."""
    world = dict(world_model)
    holder = {"world_model": world}
    types = {ammunition.resolve(world, gear_items.definition(holder, _s(_d(row).get("id"))))
             for row in _l(world.get("items"))}
    types |= {kind.id for row in pack if (kind := ammunition.taken_by(holder, row)) is not None}
    bow = needed(world, list(abilities))
    if bow:
        types.add(ammunition.resolve(world, gear_items.definition(holder, PLAIN_WEAPON)))
    offers = dict(_d(world.get("offers")))
    for stall in _stalls(world):
        rows = [*([_weapon_offer(world, stall)] if bow else []),
                *(_shots_offer(world, stall, type_id) for type_id in sorted(types - {""}))]
        held = {_s(_d(row).get("offer_key")) for row in _l(offers.get(stall))}
        offers[stall] = [*_l(offers.get(stall)), *(row for row in rows if row["offer_key"] not in held)]
    return {**world, "offers": offers}


def new_offers(holder: Mapping[str, Any], row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the stalls are to sell once the weapon of a resolved definition enters play: its shots, at each stall that
    has none of them yet."""
    world = _world(holder)
    type_id = ammunition.resolve(world, row)
    if not type_id:
        return []
    key = ammunition.definition_id(type_id)
    return [_shots_offer(world, stall, type_id) for stall in _stalls(world)
            if key not in {_s(_d(offer).get("offer_key")) for offer in _l(_d(world.get("offers")).get(stall))}]


def given_weapon(world: Mapping[str, Any], level: int) -> str:
    """The shooting weapon a hero is given whose ability needs one (Q-646): the cheapest common one the world defines, by
    its id among equals; else the kit's."""
    holder, found = {"world_model": world}, []
    for item in map(_d, _l(world.get("items"))):
        row = gear_items.definition(holder, _s(item.get("id")))
        derived = _d(row.get("gear"))
        if (_s(derived.get("kind")) in ammunition.SHOOTING and _s(derived.get("rarity")) in {"", "common"}
                and derived.get("unique") is not True):
            made = gear_items.instance_row(holder, row, level=level)
            found.append((int(_d(made.get("gear")).get("value") or 0), _s(row.get("id"))))
    return min(found)[1] if found else PLAIN_WEAPON


# -- buying and selling ----------------------------------------------------------------------------------------------------
def bundles_asked(simulation: Mapping[str, Any], offer: Mapping[str, Any], quantity: int | None, *, bundles: bool) -> int | None:
    """How many of an offer "buy 30" asks for: of shots, the bundles that hold so many; of anything else, so many."""
    added = next(iter(map(_d, _l(_d(offer.get("effects")).get("items_added")))), {})
    each = int(added.get("quantity") or 1)
    if quantity is None or bundles or each <= 1 or not ammunition.offered_type(simulation, added):
        return quantity
    return -(-quantity // each)


def deals_in(simulation: Mapping[str, Any], offers: Iterable[Mapping[str, Any]], kind: ammunition.Ammunition) -> dict[str, Any]:
    """The first of ``offers`` that sells shots of this type, {} for none."""
    return next((_d(offer) for offer in offers for added in map(_d, _l(_d(_d(offer).get("effects")).get("items_added")))
                 if ammunition.offered_type(simulation, added) == kind.id), {})


def sold(simulation: Mapping[str, Any], item: Mapping[str, Any], kind: ammunition.Ammunition, shop: Mapping[str, Any], *,
         quantity: int | None, bundles: bool) -> Any:
    """Whole bundles of one stack of shots sold to ``shop`` (``TradeOutcome``): the count named in shots rounded down,
    one bundle when none is named. Each pays half a bundle's price, rounded down, and never more than half of what the
    stall here asks now, nor of the cheapest bundle asked anywhere."""
    buyer, held = _s(shop.get("provider_name")), ammunition.quantity(item)
    wanted = 1 if quantity is None else quantity if bundles else quantity // kind.bundle
    count = min(wanted, held // kind.bundle, trade.MOST_AT_ONCE)
    if count <= 0:
        return trade.TradeOutcome(lines=[
            f"{buyer} buys {kind.many} {kind.bundle} at a time" + (f": you have {held}." if held < kind.bundle else ".")],
            refused=True, kind="refused")
    prices = [ammunition.bundle_price(simulation, kind)]
    own = deals_in(simulation, trade.offers_of(simulation, shop), kind)
    if own:
        prices.append(_a_bundle(simulation, own, kind, trade.copper(_d(own.get("price")))))
    for seller in trade.sellers_here(simulation):
        if is_stall(_s(seller.get("provider_id"))):
            offer = deals_in(simulation, trade.offers_of(simulation, seller), kind)
            if offer:
                prices.append(_a_bundle(simulation, offer, kind, trade.price_of(simulation, seller, offer)[0]))
    cheapest = ammunition.cheapest_bundle(simulation, kind)
    if cheapest is not None:
        prices.append(cheapest)
    fraction = min(BUY_BACK, float(_d(shop.get("buys")).get("price_fraction") or BUY_BACK))
    account = trade.paid_by(simulation, shop)
    paid = trade.in_hand(simulation, account, int(min(prices) * fraction) * count)
    if paid <= 0:
        return trade.TradeOutcome(lines=[f"{buyer} will give you nothing for them just now."], refused=True, kind="refused")
    shots = kind.said(count * kind.bundle)
    return trade.TradeOutcome(kind="sold", changes=_sale(item, count * kind.bundle, paid, shots, shop, account), lines=[
        f"{buyer} takes {shots} off your hands for {trade.coins(paid, simulation)}.",
        *([f"No more than {kind.said(trade.MOST_AT_ONCE * kind.bundle)} are taken at one time."]
          if count == trade.MOST_AT_ONCE < min(wanted, held // kind.bundle) else [])])


def _a_bundle(simulation: Mapping[str, Any], offer: Mapping[str, Any], kind: ammunition.Ammunition, price: int) -> int:
    """What an offer's ``price`` comes to for a bundle."""
    added = next(added for added in map(_d, _l(_d(offer.get("effects")).get("items_added")))
                 if ammunition.offered_type(simulation, added) == kind.id)
    return price * kind.bundle // max(1, int(added.get("quantity") or 1))


def _sale(item: Mapping[str, Any], shots: int, paid: int, what: str, shop: Mapping[str, Any], account: str) -> list[StateChange]:
    buyer = _s(shop.get("provider_name"))
    return [ItemRemoved(item_id=_s(item.get("item_id") or item.get("id")), quantity=shots,
                        definition_id=gear_items.definition_id_of(item)),
            PurseChanged(delta_copper=paid, reason=f"sold {what} to {buyer}", counterparty=account),
            TradeRemembered(provider_id=_s(shop.get("provider_id")), provider_name=buyer, deal="sold", what=what, copper=paid)]


__all__ = ["PLAIN_WEAPON", "bundles_asked", "deals_in", "given_weapon", "needed", "new_offers", "sold", "weapon_on_sale",
           "with_ammunition"]
