"""``smuggle``: carrying goods one holds past a customs post, undeclared, to sell them at full price in another
region (docs/rpg/design/undertakings.md, section 5; Q-719, Q-736). Pure.

It answers its leader's open ``short`` or ``owes`` while they hold goods (``rules/homes.py``). The way is to a
settlement of another region whose entering has a customs post (``laws.customs_on``, its faction's treasury kept),
whose richest stall buys the good and whose law doesn't ban it (the duty is smuggled), or, for a good its law bans,
where a dealer lives: someone whose work is outside the law (``economy.crime.FENCES``), who buys contraband at a
fence's share of its worth (``FENCE_K``) from their household's coin and keeps it (Q-736). The leader asks one greedy neighbour to come along, as ``rob`` does. One
talk. Done, the post's watch, which the Law setting sets as for the hero's goods (``figures.LAW_WATCH``): **through**,
the far stall takes the goods into its stock at its full asking price, or the dealer takes them, as many as the buyer
can pay for, to the leader's household; **seized**, the goods are lost to the trade and the trouble stays open. No case: the post keeps no record
of a person of the world (Q-735).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import GoodsHeld, MarketGoodsMoved, StateChange, TroubleSettled
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "smuggle"
ANSWERS = ("short", "owes")
LAWLESS = True
THROUGH_IN = {50: 70, 100: 55, 150: 40}  # in a hundred, past the post, by the Law setting


def weight(character: Any) -> int:
    return max(0, character.trait("greed") * 2 - character.trait("caution") * 2 + character.trait("temper") - 2)


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.homes import goods_of

    return bool(goods_of(simulation, _s(trouble.get("who"))))


def posts_entering(simulation: Mapping[str, Any], settlement: str) -> list[dict[str, Any]]:
    """The customs posts met entering ``settlement``'s region, whose faction's treasury the economy keeps."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.foundation.state import coin_book as B
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.laws import customs_on, treasury_of_faction
    from app.apps.rpg.rules.politics.authority import region_of

    region = region_of(_d(_sections.world_model_of(simulation)), settlement)
    book = market_trade.book_of(simulation)
    return [row for row in customs_on(market_trade.model_of(simulation), [region], "") if region
            and B.part_of(book, treasury_of_faction(_s(row.get("faction"))))]


def dealer(simulation: Mapping[str, Any], place: str, not_of: str = "") -> str:
    """Who buys a forbidden good in ``place``: a resident whose work is outside the law, whom undertakings may take
    for a lawless thing, with a household's coin the economy keeps and not the seller's (``not_of``); first by id, ''
    for none."""
    from app.apps.rpg.foundation.state import coin_book as B
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.crime import FENCES
    from app.apps.rpg.rules.occupation import role_of
    from app.apps.rpg.rules.undertakings.people import never_picked, residents

    never = never_picked(simulation, lawless=True)
    book = market_trade.book_of(simulation)
    return next((one for one in sorted(residents(simulation).get(place) or ()) if one not in never
                 and FENCES.search(role_of(simulation, one))
                 and market_trade.household_of_person(simulation, one, "") not in ("", not_of)
                 and B.part_of(book, market_trade.household_of_person(simulation, one, ""))), "")


def _seller(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> str:
    """The account a smuggler is paid to: theirs, else their settlement's households."""
    from app.apps.rpg.foundation.state import coin_book as B
    from app.apps.rpg.rules.economy import market_trade

    return market_trade.household_of_person(simulation, npc_id, "") or B.households_of(settlement)


def ways(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, str]]:
    """(settlement, good) for each settlement of another region, past a post, with a stall to buy a good they hold
    that its law allows, or a dealer to buy one it bans; the first such good each."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.crime.chest import stall_of
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.crime import is_contraband
    from app.apps.rpg.rules.homes import goods_of
    from app.apps.rpg.rules.politics.authority import region_of

    held = goods_of(simulation, npc_id)
    world, model = _d(_sections.world_model_of(simulation)), market_trade.model_of(simulation)
    home = region_of(world, settlement)
    if not held or not home:
        return []
    found = []
    for place in sorted(_d(model.get("settlements"))):
        region = region_of(world, place)
        if place == settlement or not region or region == home or not posts_entering(simulation, place):
            continue
        banned = {definition for definition in held if is_contraband(simulation, place, definition)}
        stall = bool(stall_of(simulation, place)) if set(held) - banned else False
        buyer = bool(dealer(simulation, place, _seller(simulation, npc_id, settlement))) if banned else False
        good = next((definition for definition in held if (buyer if definition in banned else stall)), "")
        if good:
            found.append((place, good))
    return found


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """(``settlement|good``, [the one who comes along]) for each way, with the first willing companion."""
    from app.apps.rpg.rules.undertakings.kinds.rob import _along

    along = _along(simulation, npc_id, settlement)
    return [(f"{place}|{good}", along[:1]) for place, good in ways(simulation, npc_id, settlement)] if along else []


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    way, people = trade
    place, _, good = way.partition("|")
    if not people or not place or not good:
        return None
    steps = T.talks(simulation, [(npc_id, people[0], T.place_for(simulation, people[0], settlement))], settlement,
                    day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"to": place, "goods": good, "with": people[0]}, steps=steps)


raised = T.nothing
follows = T.follows


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.foundation.state import coin_book as B
    from app.apps.rpg.rules.crime.chest import stall_of
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.crime import is_contraband
    from app.apps.rpg.rules.homes import goods_of
    from app.apps.rpg.rules.settings import amount
    from app.apps.rpg.rules.undertakings.troubles import troubles

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    aim = _d(undertaking.get("aim"))
    leader, place, definition = T.leader(undertaking), _s(aim.get("to")), _s(aim.get("goods"))
    held = goods_of(simulation, leader).get(definition, 0)
    forbidden = bool(place) and is_contraband(simulation, place, definition)
    to = _seller(simulation, leader, _s(undertaking.get("settlement")))
    buyer = (dealer(simulation, place, to) if forbidden else stall_of(simulation, place)) if place else ""
    book = market_trade.book_of(simulation)
    if not held or not buyer or not posts_entering(simulation, place) or not B.part_of(book, to):
        return T.ended(undertaking, today, "dropped", {"no_way": True})
    chance = THROUGH_IN.get(amount(simulation, "law"), THROUGH_IN[100])
    if T.roll(simulation, "smuggle", _s(undertaking.get("id")), today) >= chance:  # seized at the post
        return [GoodsHeld(npc_id=leader, group=definition, delta=-held, why="seized", day=today),
                *T.ended(undertaking, today, "failed", {"seized": held})]
    if forbidden:
        out = _to_dealer(simulation, leader, buyer, definition, held, to, today)
    else:
        each = max(1, market_trade.asking_at(simulation, buyer, place, definition, 1))
        units = min(held, B.cash_of(book, buyer) // each)
        out = [GoodsHeld(npc_id=leader, group=definition, delta=-units, why="smuggled", day=today),
               MarketGoodsMoved(moves=[{"holder": buyer, "market": place, "definition": definition, "delta": units}],
                                transfers=[{"from": buyer, "to": to, "amount": units * each,
                                            "why": "goods smuggled in"}])] if units > 0 else []
    if not out:
        return T.ended(undertaking, today, "dropped", {"no_way": True})
    paid = sum(int(row.get("amount") or 0) for change in out if isinstance(change, MarketGoodsMoved)
               for row in change.transfers)
    units = -sum(change.delta for change in out if isinstance(change, GoodsHeld) and change.npc_id == leader)
    trouble = _d(troubles(simulation).get(_s(_d(undertaking.get("why")).get("trouble"))))
    if trouble and _s(trouble.get("state")) == "open" and paid >= int(trouble.get("sum") or 0):
        out.append(TroubleSettled(trouble_id=_s(trouble.get("id")), how="paid", day=today))
    return [*out, *T.ended(undertaking, today, "worked", {"smuggled": units, "paid": paid, "to": place})]


def _to_dealer(simulation: Mapping[str, Any], leader: str, buyer: str, definition: str, held: int, to: str,
               today: int) -> list[StateChange]:
    """A forbidden good sold to a dealer: a fence's share of its base worth a unit, from the dealer's household, as
    many as it can pay for and the dealer can keep; nothing between two of one household."""
    from app.apps.rpg.foundation.state import coin_book as B
    from app.apps.rpg.rules.economy import figures as F
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.homes import room_for

    account = market_trade.household_of_person(simulation, buyer, "")
    if not account or account == to:
        return []
    base = int(_d(_d(market_trade.model_of(simulation).get("goods")).get(definition)).get("base") or 1)
    each = max(1, F.share(base, F.FENCE_K))
    units = min(held, B.cash_of(market_trade.book_of(simulation), account) // each,
                room_for(simulation, buyer, definition))
    if units <= 0:
        return []
    return [GoodsHeld(npc_id=leader, group=definition, delta=-units, why="smuggled", day=today),
            GoodsHeld(npc_id=buyer, group=definition, delta=units, why="bought", day=today),
            MarketGoodsMoved(transfers=[{"from": account, "to": to, "amount": units * each,
                                         "why": "contraband, no questions asked"}])]


__all__ = ["dealer", "ANSWERS", "KIND", "LAWLESS", "THROUGH_IN", "begun", "follows", "means", "posts_entering", "raised",
           "settled", "takes", "ways", "weight"]
