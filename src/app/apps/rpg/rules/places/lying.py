"""A ruin of the hero's left lying (docs/rpg/design/building-and-places.md, section 9.4): a year after it fell with
nobody working on it, the settlement has it cleared away. Word of it comes thirty days before, and an order to rebuild
it, or asking for it to be left alone, stops it. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import BuildingOpened, HoldingChanged, StateChange
from app.apps.rpg.rules.economy import market_trade, works as W
from app.apps.rpg.rules.places import clearing, condition as C, grounds, raising
from app.apps.rpg.rules.places.dealings import MINUTES, PREFIX, Outcome, place_at_hand, refused_with
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.place_condition import any_hurt, conditions, place_name, row_of, ruined

KEEP = f"{PREFIX}keep:"
WARNED_DAYS = 30


def _ruins(simulation: Mapping[str, Any]) -> list[tuple[str, str, dict[str, Any], int]]:
    """The hero's ruins nobody works on: the place, its holding, and the day since when it lies like that."""
    from app.apps.rpg.rules.economy.property import holding_at

    if not any_hurt(simulation) or not market_trade.active(simulation):
        return []
    out = []
    works = W.rows(market_trade.book_of(simulation)).values()
    for place in sorted(conditions(simulation)):
        if not ruined(simulation, place) or not raising.is_heros(simulation, place):
            continue
        key, row = holding_at(simulation, place)
        here = [work for work in works if _s(work.get("place_id")) == place]
        if not key or not raising.built_of(simulation, place) or any(work.get("state") == W.OPEN for work in here) \
                or clearing.ordered(simulation, place, since=row.get("since")):
            continue
        since = max(_int(_d(row_of(simulation, place)).get("since")), _int(row.get("since")), _int(row.get("kept")),
                    *(_int(work.get("closed")) for work in here))
        out.append((place, key, row, since))
    return out


def _year(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.foundation.core.seasons import calendar_figures

    return _int(calendar_figures(market_trade.model_of(simulation))["days_per_year"])


def warned(simulation: Mapping[str, Any], day: int) -> list[str]:
    """The hero's ruins whose last month has begun."""
    if not any_hurt(simulation) or not market_trade.active(simulation):
        return []
    year = _year(simulation)
    return [place for place, _, _, since in _ruins(simulation) if day >= since + year - WARNED_DAYS]


def keepable(simulation: Mapping[str, Any]) -> list[str]:
    """The ruins the hero can ask to have left alone from where they are."""
    return [place for place in warned(simulation, market_trade.today(simulation) if market_trade.active(simulation) else 0)
            if place_at_hand(simulation, place)]


def keep(simulation: Mapping[str, Any], place_id: str) -> Outcome:
    """``build:keep:<place>``: another year for a ruin."""
    from app.apps.rpg.rules.economy.property import holding_at

    key, row = holding_at(simulation, place_id)
    if not key or not ruined(simulation, place_id):
        return refused_with("That is no ruin of yours.")
    if not place_at_hand(simulation, place_id):
        return refused_with(f"You are too far from {place_name(simulation, place_id)} for that.")
    if place_id not in keepable(simulation):
        return refused_with("Nobody means to clear it away; there is no need to ask yet.")
    return Outcome([HoldingChanged(holding_id=key, record={**row, "kept": market_trade.today(simulation)})],
                   [f"{place_name(simulation, place_id)} is left as it is for another year."], MINUTES)


def ruins_day(simulation: Mapping[str, Any], day: int, number: int) -> tuple[list[StateChange], list[str]]:
    """What a midnight makes of the hero's ruins: word a month before, and the clearing ordered when the year is over.
    ``number``: how many works are opened before these in the same go."""
    from app.apps.rpg.rules.word import records as R
    from app.apps.rpg.rules.word import travel as T

    changes: list[StateChange] = []
    lines: list[str] = []
    late = set(warned(simulation, day))
    if not late:
        return changes, lines
    model, book, year = market_trade.model_of(simulation), market_trade.book_of(simulation), _year(simulation)
    governed = grounds.councils(simulation, model)
    for place, _, row, since in _ruins(simulation):
        market = _s(row.get("settlement"))
        if place not in late or not market:
            continue
        name = place_name(simulation, place)
        who = "council" if market in governed else "neighbours"
        made, heard = R.told(simulation, f"lying:{place}:{since}",
                             f"The {who} in {place_name(simulation, settlement_at(simulation, place)) or 'the town'} will "
                             f"have the ruin of {name} cleared away if nobody rebuilds it within the month.",
                             [place], source="places", subjects=[place], day=day, minute=day * T.MINUTES_PER_DAY,
                             pending=changes)
        changes += made
        lines += heard
        if day < since + year or clearing.in_the_way(simulation, place, day * C.DAY, heros=False):
            continue
        payer = (_book.treasury_of if market in governed else _book.households_of)(market)
        work = W.new_row(model, kind=W.CLEAR, settlement=market, payer=payer, needs=W.CLEARING, day=day, place_id=place,
                         what=name)
        number += 1
        work_id = f"{_book.WORK_PREFIX}{market}:{_int(book.get(_book.WORKS_OPENED)) + number}"
        changes.append(BuildingOpened(work_id=work_id, row=work))
    return changes, lines


__all__ = ["KEEP", "WARNED_DAYS", "keep", "keepable", "ruins_day", "warned"]
