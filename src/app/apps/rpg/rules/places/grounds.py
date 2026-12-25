"""What the economy's day reads of places, worked out before the days are run (docs/rpg/design/building-and-places.md,
sections 4, 6.4 and 7): the chance of a fire, the days no building work is done and why, who has a council, and what a season's end asks of
growth (10.5). Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import weather
from app.apps.rpg.rules.economy import growth, works as W
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.foundation.state import politics_book as _politics
from app.apps.rpg.foundation.state.place_condition import any_hurt, ruined
from app.apps.rpg.foundation.state.authorities import sovereign_of

DAY = 1440
WORK_FROM, WORK_TO = 6 * 60, 18 * 60  # the hours a storm has to take more than half of
STORMS = frozenset({"storm", "blizzard"})
RUINED_PART = 10  # one building in so many ruined, and people leave


def market_of(model: Mapping[str, Any], place: str) -> str:
    """The settlement of the economy a place of politics is: itself, or the one it is the anchor of."""
    settlements = _d(model.get("settlements"))
    if place in settlements:
        return place
    return next((sid for sid, row in sorted(settlements.items()) if place and _s(_d(row).get("anchor")) == place), "")


def besieged(simulation: Mapping[str, Any], model: Mapping[str, Any]) -> dict[str, int]:
    """The settlements under siege and since when."""
    rows = _politics.part(simulation, _politics.SIEGES)
    found = {market_of(model, _s(_d(row).get("place"))): int(_d(row).get("since") or 0) for _, row in sorted(rows.items())}
    return {market: since for market, since in sorted(found.items()) if market}


def councils(simulation: Mapping[str, Any], model: Mapping[str, Any]) -> frozenset[str]:
    """The settlements somebody rules or taxes; the others have a treasury in the book and nobody to spend it."""
    return frozenset(sid for sid, row in _d(model.get("settlements")).items()
                     if _d(row).get("tax_k") or sovereign_of(simulation, sid))


def stormy(simulation: Mapping[str, Any], place: str, day: int) -> bool:
    """Whether a storm or a blizzard takes more than half of a day's hours of work there. Nothing is known of the
    weather before the campaign's began, on its first day or before: those hours count as fair."""
    first, last = day * DAY + WORK_FROM, day * DAY + WORK_TO
    taken, at = 0, max(first, weather.since(simulation))
    if at >= last:
        return False
    for front in weather.fronts(simulation, weather.region_of(simulation, place), at, last - 1):
        end = min(last, int(front["end"]))
        if _s(front.get("condition")) in STORMS:
            taken += max(0, end - at)
        at = max(at, end)
    return 2 * taken > last - first


def idle(simulation: Mapping[str, Any], model: Mapping[str, Any], book: Mapping[str, Any], first: int, last: int,
         festivals: Mapping[int, Any]) -> dict[int, dict[str, str]]:
    """``{day: {settlement: reason}}`` for the settlements with an open work."""
    markets = sorted({_s(row.get("settlement")) for row in W.open_rows(book).values()} & set(_d(model.get("settlements"))))
    if not markets:
        return {}
    held = besieged(simulation, model)
    out: dict[int, dict[str, str]] = {}
    for day in range(first, last + 1):
        for market in markets:
            reason = _held_up(simulation, model, market, day, market in held, market in (festivals.get(day) or ()))
            if reason:
                out.setdefault(day, {})[market] = reason
    return out


def _held_up(simulation: Mapping[str, Any], model: Mapping[str, Any], market: str, day: int, besieged_: bool,
             festival: bool) -> str:
    anchor = _s(_d(model["settlements"][market]).get("anchor")) or market
    return (W.SIEGE if besieged_ else W.FESTIVAL if festival else W.WEATHER if stormy(simulation, anchor, day) else "")


def held_up(simulation: Mapping[str, Any], model: Mapping[str, Any], market: str, day: int) -> str:
    """Why no building work is done in a settlement on a day, "" when it is."""
    from app.apps.rpg.rules.belief.days import festival_markets

    if market not in _d(model.get("settlements")):
        return ""
    return _held_up(simulation, model, market, day, market in besieged(simulation, model),
                    market in festival_markets(simulation, [market], day))


def losing(simulation: Mapping[str, Any], model: Mapping[str, Any], day: int) -> frozenset[str]:
    """The settlements people leave at the end of the season ``day`` closes (10.5): under siege, stormed within the
    season, or with a tenth of their buildings in ruins that they miss: a shell nobody needs would empty a village for
    good."""
    from app.apps.rpg.rules.places.works import missed

    since = growth.season_begins(day, model)
    found = set(besieged(simulation, model))
    for war in _politics.part(simulation, _politics.WARS).values():
        found |= {market_of(model, _s(place)) for place, stormed in _d(_d(war).get("stormed")).items()
                  if isinstance(stormed, int) and since <= stormed <= day}
    if any_hurt(simulation):
        for market in _d(model.get("settlements")):
            stands = C.buildings_of(simulation, market)
            ruins = missed(simulation, market, [place for place in stands if ruined(simulation, place)])
            if ruins and len(ruins) * RUINED_PART >= len(stands):
                found.add(market)
    return frozenset(found - {""})


def full(simulation: Mapping[str, Any], model: Mapping[str, Any]) -> frozenset[str]:
    """The settlements with no plot left to build on."""
    from app.apps.rpg.rules.places import plots

    return frozenset(market for market in _d(model.get("settlements")) if plots.left(simulation, market) <= 0)


def grounds(simulation: Mapping[str, Any], model: Mapping[str, Any], book: Mapping[str, Any], first: int, last: int,
            festivals: Mapping[int, Any]) -> W.Grounds:
    from app.apps.rpg.rules.settings import amount

    develop_k = amount(simulation, "settlements_develop")
    judged = develop_k > 0 and growth.season_ends(last, model)
    return W.Grounds(seed=int(_sections.rng_seed_of(simulation) or 0), develop_k=develop_k,
                     idle=idle(simulation, model, book, first, last, festivals), councils=councils(simulation, model),
                     losing=losing(simulation, model, last) if judged else frozenset(),
                     full=full(simulation, model) if judged else frozenset())


__all__ = ["besieged", "councils", "full", "grounds", "held_up", "idle", "losing", "market_of", "stormy"]
