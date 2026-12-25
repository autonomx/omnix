"""What the hero has built, and taken down (docs/rpg/design/building-and-places.md, sections 8.1, 8.2 and 9): asking about
plots, ordering a house, a workshop or a stall on one, rooms added to it, and having a building of their own cleared; the
rest of what is asked about a building of theirs is handed on (``rooms.py``, ``bought.py``, ``lying.py``), and so is a
public work they give the settlement (``gifts.py``). Pure.

An order that names no sum is answered with the price and changes nothing, and the choice stays in the scene: yes or no
is the player's next line or a click, and no question waits in the state.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import BuildingOpened, PurseChanged
from app.apps.rpg.rules.economy import market_trade, works as W
from app.apps.rpg.rules.places import bought, clearing, gifts, lying, plots, raising, rooms
from app.apps.rpg.rules.places.dealings import (
    FIRST_SHARE,
    MINUTES,
    PREFIX,
    Card,
    Outcome,
    amount_of,
    building_here,
    next_work,
    paid_in,
    purse_of,
    refused_with,
    said,
)
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.place_condition import place_name

ASK, CLEAR = f"{PREFIX}ask:", f"{PREFIX}clear:"
OF_KIND = {kind: f"{PREFIX}{kind}:" for kind in plots.BUILDS}
Named = tuple[str, str]  # the name and the line of description the player gives a building


def _of(settlement: str, simulation: Mapping[str, Any]) -> str:
    return place_name(simulation, settlement) or "this settlement"


def _row(simulation: Mapping[str, Any], kind: str, market: str, plot: plots.Plot, name: str, words: str,
         extra: tuple[str, ...] = ()) -> dict[str, Any]:
    """The work an order opens. ``plan`` is what is to stand there, kept until it does; its price is what the building
    costs at the most, with its plot. ``extra`` rooms are work and coin on top, and don't raise that price (9.1)."""
    row = W.new_row(market_trade.model_of(simulation), kind=W.BUILD, settlement=market, payer=_book.HERO,
                    needs=plots.BUILDS[kind], day=market_trade.today(simulation), owner=_book.HERO, what=name, lot=plot.lot)
    plan = {"building": kind, "words": words, "price": W.lacks(row) + plots.price_of(simulation, kind, market),
            **({"rooms": list(extra)} if extra else {})}
    for room in extra:
        row = W.with_more(row, rooms.ROOMS[room].needs, market_trade.today(simulation))
    return {**row, "plan": plan}


def costs(simulation: Mapping[str, Any], kind: str, market: str, extra: tuple[str, ...] = ()) -> tuple[int, int, int]:
    """What a building of ``kind`` costs there: the plot, the building at the most, and the least that is put in when
    it is ordered, the plot included."""
    plot = plots.price_of(simulation, kind, market)
    cost = W.lacks(_row(simulation, kind, market, plots.Plot("", None, ""), "", "", extra))
    return plot, cost, plot + -(-cost // FIRST_SHARE)


def asker(simulation: Mapping[str, Any]) -> tuple[str, str]:
    """The settlement the hero can ask about plots in from where they stand, and who answers; ("", "") for none."""
    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    who, _ = plots.asked_of(simulation, market)
    return (market, who) if who else ("", "")


def clearable(simulation: Mapping[str, Any]) -> list[str]:
    """The hero's own buildings, raised in play, that they are at and nobody is taking down yet."""
    place = building_here(simulation)
    if not place or not raising.built_of(simulation, place) or not raising.is_heros(simulation, place):
        return []
    return [] if clearing.ordered(simulation, place, since=_since(simulation, place)) else [place]


def _since(simulation: Mapping[str, Any], place_id: str) -> Any:
    from app.apps.rpg.rules.economy.property import holding_at

    return holding_at(simulation, place_id)[1].get("since")


def choices(simulation: Mapping[str, Any], lots: plots.Lots) -> list[tuple[str, str]]:
    """What can be ordered from where the hero is, as ``(id, what it is called)``."""
    if not market_trade.active(simulation):
        return []
    out = [(f"{CLEAR}{place}", f"have {place_name(simulation, place)} taken down") for place in clearable(simulation)]
    out += rooms.choices(simulation)
    out += [(f"{bought.FIND}{key}", f"find your {row['kind']} on the map") for key, row in bought.findable(simulation)]
    out += [(f"{lying.KEEP}{place}", f"have the ruin of {place_name(simulation, place)} left alone")
            for place in lying.keepable(simulation)]
    market, _ = asker(simulation)
    if not market:
        return out
    out.append((f"{ASK}{market}", "ask about plots to build on"))
    if not plots.refusal(simulation, market, lots):
        kinds = [kind for kind in plots.BUILDS if not plots.kind_refusal(simulation, market, kind)]
        out += [(f"{OF_KIND[kind]}{plot.id}", f"have a {kind} built{_where(plot)}")
                for plot in plots.free(simulation, market, lots) for kind in kinds]
    return out + gifts.choices(simulation, market)


def _where(plot: plots.Plot) -> str:
    return f" {plot.where}" if plot.where else f" on plot {plot.id.removeprefix(plots.NUMBERED)}"


def _ask_card(simulation: Mapping[str, Any], kind: str, plot: plots.Plot) -> Card:
    return Card(f"Ask what a {kind} costs{_where(plot)}", f"I ask what it would cost to have a {kind} built{_where(plot)}.",
                f"{OF_KIND[kind]}{plot.id}")


def _asked(simulation: Mapping[str, Any], settlement: str, lots: plots.Lots) -> Outcome:
    market, who = asker(simulation)
    if not market or settlement != market:
        return refused_with("There is nobody here to ask for a plot.")
    no = plots.only_knows(simulation, market) or plots.refusal(simulation, market, lots)
    if no:
        return refused_with(no)
    free = plots.free(simulation, market, lots)
    kinds = [kind for kind in plots.BUILDS if not plots.kind_refusal(simulation, market, kind)]
    prices = [f"a {kind} {said(simulation, plot + cost)} at the most, {said(simulation, plot)} of it for the plot"
              for kind in kinds for plot, cost, _ in [costs(simulation, kind, market)]]
    where = [plot.where for plot in free if plot.where]
    room = f"{len(free)} plot{'s' if len(free) > 1 else ''} to build on" + (f": {', '.join(where)}" if where else "")
    lines = [f"{who} has {room}.",
             f"What it would cost you: {'; '.join(prices)}." if prices else "You have one of everything here already."]
    return Outcome([], lines, MINUTES, cards=tuple(_ask_card(simulation, kind, free[0]) for kind in kinds))


def _order(simulation: Mapping[str, Any], kind: str, plot_id: str, lots: plots.Lots, money: str, named: Named,
           asked_rooms: str) -> Outcome:
    market, _ = asker(simulation)
    if not market:
        return refused_with("There is nobody here to ask for a plot.")
    no = (plots.only_knows(simulation, market) or plots.refusal(simulation, market, lots)
          or plots.kind_refusal(simulation, market, kind))
    if no:
        return refused_with(no)
    plot = next((plot for plot in plots.free(simulation, market, lots) if plot.id == plot_id), None)
    if plot is None:
        return refused_with("That plot isn't to be had.")
    asked = raising.words_of(named[0], raising.NAME_MOST)
    words = raising.words_of(named[1], raising.WORDS_MOST)
    if asked and asked.casefold() in raising.taken_names(simulation, market):
        return refused_with(f"There is a place called {asked} here already.")
    name = raising.name_for(simulation, kind, asked)
    extra = tuple(rooms.fitting(kind, asked_rooms))
    row = _row(simulation, kind, market, plot, name, words, extra)
    price, cost, least = costs(simulation, kind, market, extra)
    whole = price + cost
    kept = tuple((slot, text) for slot, text in (("place_name", asked), ("place_words", words),
                                                 ("build_rooms", ", ".join(extra))) if text)
    wanted = f"{kind} with {rooms.called(extra)}" if extra else kind
    question = (f"A {wanted}{_where(plot)} would cost {said(simulation, whole)} at the most, {said(simulation, price)} of it "
                f"for the plot, and at least {said(simulation, least)} is wanted before anyone begins.")
    purse, amount = purse_of(simulation), amount_of(simulation, money)
    cards = tuple(Card(f"Put in {said(simulation, coin)}",
                       f"I put {said(simulation, coin)} into having a {wanted} built{_where(plot)}.",
                       f"{OF_KIND[kind]}{plot.id}", slots=(("money", said(simulation, coin)), *kept))
                  for coin in dict.fromkeys((whole, least)) if coin <= purse)
    if amount < 1:
        return refused_with(question + ("" if cards else f" You have {said(simulation, purse)}."), cards)
    if amount < least:
        return refused_with(question, cards)
    amount = min(amount, whole)
    if amount > purse:
        return refused_with(f"You have not {said(simulation, amount)} to put into it.", cards)
    work_id = next_work(simulation, market)
    rest = f" It will want {said(simulation, whole - amount)} more at the most." if amount < whole else ""
    return Outcome([PurseChanged(delta_copper=-price, reason="a plot", counterparty=plots.paid_to(simulation, market)),
                    BuildingOpened(work_id=work_id, row=row), *paid_in(work_id, amount - price)],
                   [f"You buy the plot{f' {plot.where}' if plot.where else ''} and order a {wanted} built there: {name}. "
                    f"{said(simulation, amount)} of yours goes into it.{rest}"], MINUTES)


def _clear(simulation: Mapping[str, Any], place_id: str, money: str, minute: int) -> Outcome:
    if place_id not in clearable(simulation):
        if clearing.ordered(simulation, place_id, since=_since(simulation, place_id)):
            return refused_with("It is being taken down already.")
        return refused_with("That is no building of yours to take down here.")
    name = place_name(simulation, place_id)
    no = clearing.in_the_way(simulation, place_id, minute)
    if no:
        return refused_with(f"{name} can't be taken down now. {no}")
    market = settlement_at(simulation, place_id)
    row = W.new_row(market_trade.model_of(simulation), kind=W.CLEAR, settlement=market, payer=_book.HERO,
                    needs=W.CLEARING, day=market_trade.today(simulation), place_id=place_id, owner=_book.HERO, what=name)
    cost = W.lacks(row)
    least = -(-cost // FIRST_SHARE)
    purse, amount = purse_of(simulation), amount_of(simulation, money)
    question = (f"To take {name} down would cost {said(simulation, cost)} at the most, and at least "
                f"{said(simulation, least)} of it is wanted before anyone begins. Nothing of it would be left.")
    cards = tuple(Card(f"Put in {said(simulation, coin)}", f"I put {said(simulation, coin)} into taking {name} down.",
                       f"{CLEAR}{place_id}", slots=(("money", said(simulation, coin)),))
                  for coin in dict.fromkeys((cost, least)) if coin <= purse)
    if amount < 1:
        return refused_with(question + ("" if cards else f" You have {said(simulation, purse)}."), cards)
    amount = min(amount, cost)
    if amount < least:
        return refused_with(question, cards)
    if amount > purse:
        return refused_with(f"You have not {said(simulation, amount)} to put into it.", cards)
    work_id = next_work(simulation, market)
    return Outcome([BuildingOpened(work_id=work_id, row=row), *paid_in(work_id, amount)],
                   [f"You order {name} taken down and put {said(simulation, amount)} into it."], MINUTES)


def is_order(target_id: str) -> bool:
    """Whether a choice is one of this file's."""
    return target_id.startswith((ASK, CLEAR, rooms.ROOM, bought.FIND, lying.KEEP, gifts.RAISE, *OF_KIND.values()))


def act(simulation: Mapping[str, Any], target_id: str, *, lots: plots.Lots, money: str = "", named: Named = ("", ""),
        extra: str = "", minute: int = 0) -> Outcome:
    """The choice ``target_id``, or its refusal. ``extra``: the rooms a building is ordered with."""
    if not market_trade.active(simulation):
        return refused_with("Nobody here builds for coin.")
    if target_id.startswith(ASK):
        return _asked(simulation, target_id.removeprefix(ASK), lots)
    if target_id.startswith(CLEAR):
        return _clear(simulation, target_id.removeprefix(CLEAR), money, minute)
    if target_id.startswith(rooms.ROOM):
        return rooms.act(simulation, target_id, money=money)
    if target_id.startswith(bought.FIND):
        return bought.find(simulation, target_id.removeprefix(bought.FIND), lots)
    if target_id.startswith(lying.KEEP):
        return lying.keep(simulation, target_id.removeprefix(lying.KEEP))
    if target_id.startswith(gifts.RAISE):
        return gifts.act(simulation, target_id, asker(simulation)[0], lots=lots, money=money, named=named)
    kind = next((kind for kind, prefix in OF_KIND.items() if target_id.startswith(prefix)), "")
    if not kind:
        return refused_with("There is no such building to order.")
    return _order(simulation, kind, target_id.removeprefix(OF_KIND[kind]), lots, money, named, extra)


def on_offer(simulation: Mapping[str, Any], lots: plots.Lots) -> dict[str, Any]:
    """What the player's screen shows of the plots where they can be asked for (section 14): each free one, where it
    is, and what a building of each kind would cost on it; {} where nobody answers."""
    market, who = asker(simulation)
    if not market:
        return {}
    stranger = plots.only_knows(simulation, market)
    no = stranger or plots.refusal(simulation, market, lots)
    kinds = [] if no else [kind for kind in plots.BUILDS if not plots.kind_refusal(simulation, market, kind)]
    priced = {kind: costs(simulation, kind, market) for kind in kinds}
    return {"asked": who, "why_not": no, "gifts": [] if stranger else gifts.on_offer(simulation, market),
            "plots": [] if no else [
                {"id": plot.id, "where": plot.where or f"plot {plot.id.removeprefix(plots.NUMBERED)}"}
                for plot in plots.free(simulation, market, lots)],
            "kinds": [{"kind": kind, "plot": said(simulation, plot), "building": said(simulation, cost),
                       "least": said(simulation, least)} for kind, (plot, cost, least) in priced.items()]}


__all__ = ["ASK", "CLEAR", "Named", "OF_KIND", "act", "asker", "choices", "clearable", "costs", "is_order", "on_offer"]
