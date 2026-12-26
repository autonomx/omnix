"""A public work the hero gives a settlement (docs/rpg/design/building-and-places.md, section 10.4): asked for where a plot
is, with at least a third of its cost at once. Nobody owns what comes of it, and the council takes it over when it is
overdue (``works.passed_to``). Pure.

A gift is allowed with every setting of how settlements develop, and counts as the settlement's work of that season
(``public_works.had_lately`` reads the row, whoever pays).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import BuildingOpened
from app.apps.rpg.rules.economy import market_trade, works as W
from app.apps.rpg.rules.economy import standing
from app.apps.rpg.rules.places import plots, public_works, raising
from app.apps.rpg.rules.places.authored import BRIDGE, PUBLIC_WORKS
from app.apps.rpg.rules.places.dealings import (
    FIRST_SHARE,
    MINUTES,
    PREFIX,
    Card,
    Outcome,
    amount_of,
    next_work,
    paid_in,
    purse_of,
    refused_with,
    said,
)
from app.apps.rpg.foundation.state.place_condition import place_name

RAISE = f"{PREFIX}raise:"  # and the settlement and the kind


def a(simulation: Mapping[str, Any], kind: str) -> str:
    """"a granary", "an infirmary"."""
    name = standing.name_of(simulation, kind)
    return f"{'an' if name[:1].casefold() in 'aeiou' else 'a'} {name}"


def refusal(simulation: Mapping[str, Any], market: str) -> str:
    """Why the hero can give nothing there, "" when they can."""
    if barred := plots.barred(simulation, market, gift=True):
        return barred
    if key := public_works.under_way(simulation, market):
        what = _s(W.open_rows(market_trade.book_of(simulation))[key].get("what")) or "a public work"
        return f"They are at work on {what} here, and one such work at a time is all the hands there are."
    return "" if public_works.can_have(simulation, market) else "There is nothing of the kind this place still lacks."


def kinds(simulation: Mapping[str, Any], market: str) -> list[str]:
    """What the hero could give a settlement now."""
    return [] if not market or refusal(simulation, market) else public_works.can_have(simulation, market)


def costs(simulation: Mapping[str, Any], market: str, kind: str) -> tuple[int, int]:
    """What it costs at the most, and the least that is put in when it is ordered."""
    cost = W.lacks(public_works.new_work(simulation, market_trade.model_of(simulation), market, kind,
                                         payer=_book.HERO, day=market_trade.today(simulation)))
    return cost, -(-cost // FIRST_SHARE)


def target(market: str, kind: str) -> str:
    return f"{RAISE}{market}:{kind}"


def choices(simulation: Mapping[str, Any], market: str) -> list[tuple[str, str]]:
    town = place_name(simulation, market) or "the place"
    return [(target(market, kind), f"give {town} {a(simulation, kind)}") for kind in kinds(simulation, market)]


def _lot(simulation: Mapping[str, Any], market: str, kind: str, lots: plots.Lots) -> int | None:
    """The lot it is put on: the first free one, and only where more are free than the hero has plots left."""
    if kind == BRIDGE or not lots or len(lots) <= plots.left(simulation, market):
        return None
    return min(index for index, _ in lots)


def act(simulation: Mapping[str, Any], asked: str, market: str, *, lots: plots.Lots, money: str = "",
        named: tuple[str, str] = ("", "")) -> Outcome:
    """The order ``asked`` where ``market`` answers for its ground, or its refusal."""
    settlement, _, kind = asked.removeprefix(RAISE).rpartition(":")
    if not market or settlement != market:
        return refused_with("There is nobody here to speak for the settlement.")
    if no := plots.only_knows(simulation, market) or refusal(simulation, market):
        return refused_with(no)
    if kind not in public_works.can_have(simulation, market):
        what = a(simulation, kind) if kind in PUBLIC_WORKS else "such a thing"
        return refused_with(f"This is no place for {what}, or it has one already.")
    name, words = (raising.words_of(text, most) for text, most in
                   zip(named, (raising.NAME_MOST, raising.WORDS_MOST), strict=True))
    if name and name.casefold() in raising.taken_names(simulation, market):
        return refused_with(f"There is a place called {name} here already.")
    cost, least = costs(simulation, market, kind)
    what, town = a(simulation, kind), place_name(simulation, market) or "the place"
    question = (f"To give {town} {what} would cost {said(simulation, cost)} at the most, and at least "
                f"{said(simulation, least)} of it is wanted before anyone begins. It would belong to nobody.")
    kept = tuple((slot, text) for slot, text in (("place_name", name), ("place_words", words)) if text)
    purse, amount = purse_of(simulation), amount_of(simulation, money)
    cards = tuple(Card(f"Put in {said(simulation, coin)}", f"I put {said(simulation, coin)} into giving {town} {what}.",
                       target(market, kind), slots=(("money", said(simulation, coin)), *kept))
                  for coin in dict.fromkeys((cost, least)) if coin <= purse)
    if amount < 1:
        return refused_with(question + ("" if cards else f" You have {said(simulation, purse)}."), cards)
    amount = min(amount, cost)
    if amount < least:
        return refused_with(question, cards)
    if amount > purse:
        return refused_with(f"You have not {said(simulation, amount)} to put into it.", cards)
    work_id = next_work(simulation, market)
    row = public_works.new_work(simulation, market_trade.model_of(simulation), market, kind, payer=_book.HERO,
                                day=market_trade.today(simulation), name=name, words=words,
                                lot=_lot(simulation, market, kind, lots))
    rest = f" It will want {said(simulation, cost - amount)} more at the most." if amount < cost else ""
    called = f", to be called {name}" if name else ""
    return Outcome([BuildingOpened(work_id=work_id, row=row), *paid_in(work_id, amount)],
                   [f"You give {town} {what}{called}, and put {said(simulation, amount)} into it.{rest}"], MINUTES)


def on_offer(simulation: Mapping[str, Any], market: str) -> list[dict[str, Any]]:
    """What the player's screen shows of the works the hero could give, beside the plots."""
    return [{"kind": kind, "name": a(simulation, kind), "target": target(market, kind),
             "cost": said(simulation, cost), "least": said(simulation, least)}
            for kind in kinds(simulation, market) for cost, least in [costs(simulation, market, kind)]]


__all__ = ["RAISE", "a", "act", "choices", "costs", "kinds", "on_offer", "refusal", "target"]
