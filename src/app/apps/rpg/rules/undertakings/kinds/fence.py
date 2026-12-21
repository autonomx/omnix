"""``fence``: selling goods one holds of one's own, a haul most likely, to a stall that asks no questions
(docs/rpg/design/undertakings.md, section 5; Q-720). Pure.

It answers its leader's open ``short`` or ``owes`` while they hold goods (``rules/homes.py``). The buyer is the
settlement's richest stall, its keeper the one asked (anyone who keeps a counter there). One talk. Done, the stall
takes the goods into its stock and pays a third of what it would ask for them, from its own account to the leader's
household (``MarketGoodsMoved``, ``GoodsHeld``); a stall short of the coin takes what it can pay for. Nothing between
two of one household: a stall that is the leader's own buys nothing.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import GoodsHeld, MarketGoodsMoved, StateChange, TroubleSettled
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "fence"
ANSWERS = ("short", "owes")
LAWLESS = True
SHARE = 3  # a fence pays a third


def weight(character: Any) -> int:
    return max(0, character.trait("greed") * 2 - character.trait("caution"))


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.homes import goods_of

    return bool(goods_of(simulation, _s(trouble.get("who"))))


def _buyer(simulation: Mapping[str, Any], settlement: str) -> str:
    from app.apps.rpg.rules.crime.chest import stall_of

    return stall_of(simulation, settlement)


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """(the good, [a keeper to ask]) for each good they hold, while the town has a stall to buy."""
    from app.apps.rpg.rules.aspirations import nature as N
    from app.apps.rpg.rules.homes import goods_of
    from app.apps.rpg.rules.undertakings.people import never_picked, residents

    if not _buyer(simulation, settlement):
        return []
    never = never_picked(simulation, lawless=True) | {npc_id}  # a keeper who buys stolen goods is in on it
    keepers = [one for one in residents(simulation).get(settlement) or () if one not in never
               and N.keeps_counter(simulation, one)]
    return [(definition, keepers[:1]) for definition in goods_of(simulation, npc_id)] if keepers else []


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    definition, people = trade
    if not people:
        return None
    steps = T.talks(simulation, [(npc_id, people[0], T.place_for(simulation, people[0], settlement))], settlement,
                    day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"goods": definition, "with": people[0]}, steps=steps)


raised = T.nothing
follows = T.follows


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.foundation.state import coin_book as B
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.homes import goods_of
    from app.apps.rpg.rules.undertakings.troubles import troubles

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    leader, settlement = T.leader(undertaking), _s(undertaking.get("settlement"))
    definition = _s(_d(undertaking.get("aim")).get("goods"))
    held = goods_of(simulation, leader).get(definition, 0)
    buyer = _buyer(simulation, settlement)
    to = market_trade.household_of_person(simulation, leader, "") or B.households_of(settlement)
    book = market_trade.book_of(simulation)
    if not held or not buyer or buyer == to or not B.part_of(book, to):
        return T.ended(undertaking, today, "dropped", {"no_buyer": True})
    each = max(1, market_trade.asking_at(simulation, buyer, settlement, definition, 1) // SHARE)
    units = min(held, B.cash_of(book, buyer) // each)
    if units <= 0:
        return T.ended(undertaking, today, "dropped", {"no_buyer": True})
    market = settlement  # a holder's market is its settlement
    paid = units * each
    out: list[StateChange] = [
        GoodsHeld(npc_id=leader, group=definition, delta=-units, why="fenced", day=today),
        MarketGoodsMoved(moves=[{"holder": buyer, "market": market, "definition": definition, "delta": units}],
                         transfers=[{"from": buyer, "to": to, "amount": paid, "why": "goods sold, no questions"}])]
    trouble = _d(troubles(simulation).get(_s(_d(undertaking.get("why")).get("trouble"))))
    if trouble and _s(trouble.get("state")) == "open" and paid >= int(trouble.get("sum") or 0):
        out.append(TroubleSettled(trouble_id=_s(trouble.get("id")), how="paid", day=today))
    return [*out, *T.ended(undertaking, today, "worked", {"sold": units, "paid": paid})]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "SHARE", "begun", "follows", "means", "raised", "settled", "takes",
           "weight"]
