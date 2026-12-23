"""The building of a holding that was bought, and what becomes of a building's works when it changes hands
(docs/rpg/design/building-and-places.md, sections 9.2 and 9.4). Pure.

A house, stall or workshop bought takes an empty building of the hero's old ones where there is one, its rooms and an open
repair with it, else a free lot of the town. What the hero had under way in a building they no longer own is closed, and
an open repair goes on as the settlement's.
"""
from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import BuildingRevised, HoldingChanged, StateChange
from app.apps.rpg.rules.economy import market_trade, works as W
from app.apps.rpg.rules.places import clearing, condition as C, plots, raising, rooms
from app.apps.rpg.rules.places.dealings import MINUTES, PREFIX, STOP, Card, Outcome, refused_with

FIND = f"{PREFIX}find:"


# -- a place for what is bought ---------------------------------------------------------------------------------------
def empty(simulation: Mapping[str, Any], kind: str, market: str) -> str:
    """The first building of ``kind`` raised there in play that nobody owns and nobody is taking down, "" for none."""
    from app.apps.rpg.rules.economy.property import holding_at
    from app.apps.rpg.rules.places.grounds import market_of

    model = market_trade.model_of(simulation)
    found = [place for place in _d(C.world_of(simulation).get("locations"))
             if raising.built_of(simulation, place).get("kind") == kind and not raising.is_heros(simulation, place)
             and market_of(model, C.settlement_of(simulation, place)) == market
             and not holding_at(simulation, place)[0] and not clearing.ordered(simulation, place)]
    return min(found, key=_number, default="")


def _number(place_id: str) -> tuple[int, str]:
    tail = place_id.rpartition(":")[2]
    return int(tail) if tail.isdigit() else 0, place_id


def _raised(simulation: Mapping[str, Any], kind: str, market: str, lots: plots.Lots) -> list[Any]:
    """The change that puts a building that was there all along on the town's map; none where the town has no lot for
    it. A district has no lots, and wants none."""
    lot = None
    if plots.lots_matter(simulation, market):
        if not lots:
            return []
        lot = lots[0][0]
    place = raising.raised(simulation, kind=kind, settlement=market, name=raising.name_for(simulation, kind),
                           words=f"A plain {kind} that has stood here for years.", day=market_trade.today(simulation),
                           lot=lot)
    return [place] if place is not None else []


def place_for(simulation: Mapping[str, Any], kind: str, market: str, lots: plots.Lots
              ) -> tuple[str, list[str], list[Any], list[StateChange]]:
    """The building a purchase gets: its id ("" for none: a holding on record, as before), the rooms it has, and the
    changes that go before and after the holding."""
    place = empty(simulation, kind, market)
    if not place:
        before = _raised(simulation, kind, market, lots)
        return (before[0].place_id if before else ""), [], before, []
    book = market_trade.book_of(simulation)
    repair = W.open_on(book, place, W.MENDS)
    after: list[StateChange] = []
    if repair:  # the new owner's to pay for, from nothing
        row = W.passed_to({**W.open_rows(book)[repair], "for": _book.HERO}, _book.HERO, market_trade.today(simulation))
        after.append(BuildingRevised(work_id=repair, row=row))
    return place, rooms.by_place(simulation).get(place, []), [], after


def findable(simulation: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """The hero's buildings here that are only on record: they own one, and no place on the map is it."""
    from app.apps.rpg.rules.economy.property import HELD, OWN, holdings

    here = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    return [(key, row) for key, row in sorted(holdings(simulation).items())
            if here and _s(row.get("settlement")) == here and row.get("state") == HELD and row.get("tenure") == OWN
            and row.get("kind") in plots.BUILDS and not row.get("place_id")]


def find(simulation: Mapping[str, Any], holding_id: str, lots: plots.Lots) -> Outcome:
    """The building of an older holding looked up on the map (``build:find:``); it costs nothing."""
    from app.apps.rpg.rules.economy.property import title

    row = dict(findable(simulation)).get(holding_id)
    if row is None:
        return refused_with("You have no building here that isn't on the map.")
    raised = _raised(simulation, _s(row.get("kind")), _s(row.get("settlement")), lots)
    if not raised:
        return refused_with("There is no free lot in town for it to stand on.")
    place = raised[0]
    return Outcome([place, HoldingChanged(holding_id=holding_id, record={**row, "place_id": place.place_id})],
                   [f"You mark where {title(simulation, row)} stands: {place.row['name']}."], MINUTES)


# -- what a hurt building is worth ------------------------------------------------------------------------------------
def repair_cost(simulation: Mapping[str, Any], place_id: str) -> int:
    """What mending a building would still cost at the most; 0 for a sound one."""
    from app.apps.rpg.rules.places.works import needs_at

    condition = C.condition_of(simulation, place_id) if place_id else ""
    if condition not in W.CONDITION_K:
        return 0
    book, model = market_trade.book_of(simulation), market_trade.model_of(simulation)
    work = W.open_on(book, place_id, W.MENDS)
    if work and not W.open_rows(book)[work].get("bee"):
        return W.lacks(W.open_rows(book)[work])
    kind, needs, scale_k, crew = needs_at(simulation, place_id, condition)
    return W.lacks(W.new_row(model, kind=kind, settlement=C.settlement_of(simulation, place_id), payer=_book.HERO,
                             needs=needs, day=0, place_id=place_id, scale_k=scale_k, crew=crew))


def hurt_words(simulation: Mapping[str, Any], place_id: str) -> str:
    """What is wrong with a building, in a sentence of its own; "" for a sound one."""
    condition = C.condition_of(simulation, place_id) if place_id else ""
    return f"{C.place_name(simulation, place_id)} is {condition}." if condition in W.CONDITION_K else ""


def asked_to_buy(simulation: Mapping[str, Any], kind: str, place_id: str, price: int) -> tuple[str, tuple[Card, ...]]:
    """What a buyer of a hurt building is told first, and the card that buys it as it stands; "" for a sound one."""
    from app.apps.rpg.rules.economy.trade import coins

    hurt = hurt_words(simulation, place_id)
    if not hurt:
        return "", ()
    return (f"{hurt} What it takes to mend it is off the price: {coins(price, simulation)}. Buy it as it stands?",
            (Card("Buy it as it stands", f"I buy the {kind} as it stands.", "",
                  slots=(("holding", f"buy_{kind}"), ("everything", True))),))


def asked_to_sell(simulation: Mapping[str, Any], key: str, row: Mapping[str, Any], sure: bool
                  ) -> tuple[str, tuple[Card, ...]]:
    """Why a building isn't sold at once: the town is clearing it away, or the hero's coin is in its repairs, which stays
    there unless they give them up first. "" when nothing is in the way, or they are ``sure``."""
    from app.apps.rpg.rules.economy.trade import coins

    place = _s(row.get("place_id"))
    works = {work_id: work for work_id, work in W.open_rows(market_trade.book_of(simulation)).items()
             if place and _s(work.get("place_id")) == place}
    theirs = any(work.get("kind") == W.CLEAR and _s(work.get("payer")) == _book.HERO for work in works.values())
    if place and not theirs and clearing.ordered(simulation, place, since=row.get("since")):
        return "It is being cleared away; nobody would buy it.", ()
    mended = next(((work_id, _int(work.get("paid"))) for work_id, work in works.items() if work.get("kind") in W.MENDS
                   and _s(work.get("payer")) == _book.HERO and _int(work.get("paid")) > 0), None)
    if sure or mended is None:
        return "", ()
    name = C.place_name(simulation, place)
    return (f"{coins(mended[1], simulation)} of yours is in the repairs of {name}, and goes with it. Give the repairs up first "
            "and what is left of it comes back to you.",
            (Card("Sell it all the same", f"I sell {name} as it is, repairs and all.", key,
                  slots=(("holding", "sell"), ("everything", True))),
             Card("Give up the repairs first", f"I give up the repairs of {name}.", f"{STOP}{mended[0]}")))


# -- when a holding ends ----------------------------------------------------------------------------------------------
def _poorer(simulation: Mapping[str, Any], spent: Mapping[str, int]) -> Mapping[str, Any]:
    """The campaign with the coin these holders have already paid in the same go gone from their accounts, so that
    what a closed work sells is never paid for with it again."""
    if not any(spent.values()):
        return simulation
    book = market_trade.book_of(simulation)
    holders = {**_d(book.get(_book.HOLDERS))}
    for holder, coin in spent.items():
        if holder in holders:
            row = _d(holders[holder])
            holders[holder] = {**row, _book.CASH: max(0, _int(row.get(_book.CASH)) - coin)}
    return {**simulation, "world_economy": {**book, _book.HOLDERS: holders}}


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def on_ended(simulation: Mapping[str, Any], row: Mapping[str, Any], spent: MutableMapping[str, int] | None = None
             ) -> list[StateChange]:
    """The works on a building the hero no longer owns (section 9.2): their own new room or clearing is closed and what
    is left of their coin comes back, a repair goes on in the households' hands. ``spent`` is what holders paid already
    in the same go; what they pay here is added to it."""
    from app.apps.rpg.foundation.state.changes import BuildingClosed
    from app.apps.rpg.rules.places.works import given_up

    place = _s(row.get("place_id"))
    book = market_trade.book_of(simulation)
    if not place or not book.get(_book.WORKS):
        return []
    today, spent = market_trade.today(simulation), {} if spent is None else spent
    business = _s(row.get("business"))
    if business:
        spent[business] = _book.cash_of(book, business)
    changes: list[StateChange] = []
    for key, work in W.open_rows(book).items():
        if _s(work.get("place_id")) != place or _book.HERO not in (_s(work.get("payer")), _s(work.get("for"))):
            continue
        if work.get("kind") in W.MENDS:
            left = {**work, "for": ""}
            if _s(work.get("payer")) == _book.HERO:
                left = W.passed_to(left, _book.households_of(_s(work.get("settlement"))), today)
            changes.append(BuildingRevised(work_id=key, row=left))
            continue
        closed = given_up(_poorer(simulation, spent), key, today)
        for change in closed:
            if isinstance(change, BuildingClosed):
                for one in change.sold:
                    spent[one["holder"]] = spent.get(one["holder"], 0) + one["coin"]
        changes += closed
    return changes


def told(changes: list[Any], simulation: Mapping[str, Any]) -> list[str]:
    """What the hero is told of the works that ended with a holding."""
    from app.apps.rpg.foundation.state.changes import PurseChanged
    from app.apps.rpg.rules.economy.trade import coins

    back = sum(change.delta_copper for change in changes if isinstance(change, PurseChanged) and change.reason == "building")
    lines = []
    if any(isinstance(change, BuildingRevised) for change in changes):
        lines.append("The repairs are the town's to finish now, with what you put into them.")
    if back:
        lines.append(f"{coins(back, simulation)} of what you put into the work there comes back to you.")
    return lines


__all__ = ["FIND", "asked_to_buy", "asked_to_sell", "empty", "find", "findable", "on_ended", "place_for", "repair_cost",
           "told"]
