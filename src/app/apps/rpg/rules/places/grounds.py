"""What the economy's day reads of places, worked out before the days are run (docs/rpg/design/building-and-places.md,
sections 4, 6.4 and 7): the chance of a fire, the days no building work is done and why, and who has a council. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import weather
from app.apps.rpg.rules.economy import works as W
from app.apps.rpg.rules.politics import authority as _authority, state as _politics

DAY = 1440
WORK_FROM, WORK_TO = 6 * 60, 18 * 60  # the hours a storm has to take more than half of
STORMS = frozenset({"storm", "blizzard"})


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
                     if _d(row).get("tax_k") or _authority.sovereign_of(simulation, sid))


def stormy(simulation: Mapping[str, Any], place: str, day: int) -> bool:
    """Whether a storm or a blizzard takes more than half of a day's hours of work there."""
    first, last = day * DAY + WORK_FROM, day * DAY + WORK_TO
    taken, at = 0, first
    for front in weather.fronts(simulation, weather.region_of(simulation, place), first, last - 1):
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
            reason = (W.SIEGE if market in held else W.FESTIVAL if market in (festivals.get(day) or ())
                      else W.WEATHER if stormy(simulation, _s(_d(model["settlements"][market]).get("anchor")) or market, day)
                      else "")
            if reason:
                out.setdefault(day, {})[market] = reason
    return out


def grounds(simulation: Mapping[str, Any], model: Mapping[str, Any], book: Mapping[str, Any], first: int, last: int,
            festivals: Mapping[int, Any]) -> W.Grounds:
    from app.apps.rpg.rules.settings import amount

    return W.Grounds(seed=int(_sections.rng_seed_of(simulation) or 0), develop_k=amount(simulation, "settlements_develop"),
                     idle=idle(simulation, model, book, first, last, festivals), councils=councils(simulation, model))


__all__ = ["besieged", "councils", "grounds", "idle", "market_of", "stormy"]
