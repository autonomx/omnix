"""Observance days, rest days and festivals (belief-and-culture.md, section 8): readings of the calendar, nothing
stored for a day beginning.

``observance_today(simulation, place, day)`` gives the creeds and cultures keeping the day where ``place`` is, each
with whether it is ``no_work``: a creed's annual ``observance_days`` and weekly ``rest_day`` (held by its believers
there, by the place's shares), a culture's ``festivals`` (where it is the local culture). Overlaps never double: each
holder is named once, a day that is both its rest day and an observance day ``no_work`` if either is.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

from . import creeds as C, world as W
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.rules.homes import moved_to


def _annual_today(calendar: Mapping[str, Any], rows: Any, day: int) -> list[dict[str, Any]]:
    of_year = W.day_of_year(calendar, day)
    return [_d(row) for row in _l(rows) if W.annual_day(calendar, _d(row)) == of_year]


def creed_day(simulation: Mapping[str, Any], creed_id: str, day: int) -> dict[str, Any]:
    """The creed's day on campaign ``day``: ``{"name", "no_work", "rest"}`` (``rest`` for its weekly rest day), or
    {} on an ordinary day."""
    row, calendar = W.creed(simulation, creed_id), W.calendar_of(simulation)
    annual = _annual_today(calendar, row.get("observance_days"), day)
    rest = _d(row.get("rest_day"))
    is_rest = bool(rest) and int(rest.get("weekday") or 0) == W.weekday(calendar, day)
    if not annual and not is_rest:
        return {}
    name = _s(annual[0].get("name")) if annual else _s(rest.get("name"))
    no_work = any(item.get("no_work") is True for item in annual) or (is_rest and rest.get("no_work") is True)
    return {"name": name, "no_work": no_work, "rest": is_rest and not annual}


NEXT_SERVICE_WITHIN = 60  # days looked ahead for a creed's next service


def next_service(simulation: Mapping[str, Any], creed_id: str, day: int) -> tuple[int, str]:
    """The creed's next day with a service from ``day`` on (that day included), and the day's name: ``(day, name)``,
    or ``(-1, "")`` where none comes within ``NEXT_SERVICE_WITHIN`` days."""
    for ahead in range(day, day + NEXT_SERVICE_WITHIN + 1):
        held = creed_day(simulation, creed_id, ahead)
        if held:
            return ahead, _s(held.get("name"))
    return -1, ""


def festival(simulation: Mapping[str, Any], culture_id: str, day: int) -> dict[str, Any]:
    """The culture's festival on ``day`` (``{"name", "no_work"}``, and the ``contest`` of the first that has one),
    else {}."""
    rows = _annual_today(W.calendar_of(simulation), W.culture(simulation, culture_id).get("festivals"), day)
    if not rows:
        return {}
    contest = next((_d(row.get("contest")) for row in rows if _d(row.get("contest"))), {})
    return {"name": _s(rows[0].get("name")), "no_work": any(row.get("no_work") is True for row in rows),
            **({"contest": dict(contest)} if contest else {})}


def observance_today(simulation: Mapping[str, Any], place: str, day: int) -> list[dict[str, Any]]:
    """Who keeps ``day`` where ``place`` is: ``{"kind": "creed" or "culture", "id", "name", "no_work", ...}``, the
    creeds held there (by its shares) in id order, then its local culture's festival."""
    kept: list[dict[str, Any]] = []
    for creed_id, _share in W.shares(simulation, place):
        held = creed_day(simulation, creed_id, day)
        if held:
            kept.append({"kind": "creed", "id": creed_id, **held})
    culture_id = W.local_culture(simulation, place)
    held = festival(simulation, culture_id, day) if culture_id else {}
    if held:
        kept.append({"kind": "culture", "id": culture_id, "festival": True, **held})
    return kept


def no_work_today(simulation: Mapping[str, Any], creed_id: str, day: int) -> bool:
    """Whether ``day`` is a ``no_work`` day of the creed (its rest day or an annual day with ``no_work``)."""
    return bool(creed_day(simulation, creed_id, day).get("no_work")) if creed_id else False


def festival_here(simulation: Mapping[str, Any], place: str, day: int) -> dict[str, Any]:
    culture_id = W.local_culture(simulation, place)
    return festival(simulation, culture_id, day) if culture_id else {}


# --- what the day does (section 8): routines, the market, crime, talk ---------------------------------------------

MINUTES_PER_DAY = 1440
SERVICE_DEVOTIONS = ("observant", "devout", "zealous")  # who goes to their creed's place on its day


def _in_hours(simulation: Mapping[str, Any], creed_id: str, minute: int) -> bool:
    start, end = W.service_hours(simulation, creed_id)
    hour = (int(minute) % MINUTES_PER_DAY) / 60
    return start <= hour < end if start < end else hour >= start or hour < end


def services_now(simulation: Mapping[str, Any], minute: int) -> list[str]:
    """The creeds whose day it is at ``minute`` and whose service hours hold it, in id order (empty in a world with
    no creeds: the guard every routine reading takes first)."""
    day = int(minute) // MINUTES_PER_DAY
    return [creed_id for creed_id in sorted(W.creeds(simulation))
            if creed_day(simulation, creed_id, day) and _in_hours(simulation, creed_id, minute)]


def at_service(simulation: Mapping[str, Any], person: str, services: Any) -> str:
    """Where ``person`` is at service now (section 8, routines): a believer of observant devotion or more whose creed
    is among ``services`` (``services_now``), at its ``primary`` observance place in their own settlement (where they
    live now, for one who moved: lives-that-change.md, Q-728; their creed went with them); "" for anyone else, and for
    a settlement with no observance place of the creed (its believers keep their day)."""
    if not services:
        return ""

    creed_id, devotion = C.belief_of(simulation, person)
    if not creed_id or creed_id not in services or devotion not in SERVICE_DEVOTIONS:
        return ""
    return W.primary_place(simulation, creed_id, moved_to(simulation, person) or C.first_settlement(simulation, person))


def stall_shut(simulation: Mapping[str, Any], person: str, day: int) -> bool:
    """Whether ``person``'s stall is shut on ``day`` (section 8, the market): a believer on a ``no_work`` day of
    their creed. Others trade."""
    if not person or not W.creeds(simulation):
        return False

    creed_id, devotion = C.belief_of(simulation, person)
    return bool(creed_id) and devotion != "none" and no_work_today(simulation, creed_id, day)


def any_rest(simulation: Mapping[str, Any], day: int) -> bool:
    """Whether ``day`` is a ``no_work`` day of any creed of the world."""
    return any(no_work_today(simulation, creed_id, day) for creed_id in W.creeds(simulation))


def rest_named(simulation: Mapping[str, Any], person: str, day: int) -> str:
    """The name of the day that shuts ``person``'s stall on ``day`` ("Lamp-Rest"), or "" when none does."""
    if not stall_shut(simulation, person, day):
        return ""
    return _s(creed_day(simulation, C.belief_of(simulation, person)[0], day).get("name")) or "a holy day"


def fair_place(simulation: Mapping[str, Any], settlement: str) -> str:
    """Where a festival's fair is held (section 8): the settlement's market place (the economy's anchor, where its
    stalls stand), else the settlement itself."""
    from app.apps.rpg.rules.economy.market_trade import model_of

    anchor = _s(_d(_d(_d(model_of(simulation)).get("settlements")).get(settlement)).get("anchor"))
    return anchor or settlement


def festival_markets(simulation: Mapping[str, Any], settlements: Any, day: int) -> list[str]:
    """The settlements among ``settlements`` keeping a festival on ``day``: their market is a fair, one demand term
    each however many keep the day."""
    if not W.cultures(simulation):
        return []
    return [sid for sid in sorted(_s(item) for item in settlements) if sid and festival_here(simulation, sid, day)]


def crowd(simulation: Mapping[str, Any], place: str, minute: int) -> str:
    """The gathering at ``place`` at ``minute`` (section 8, crime), its day's name, else "": an observance place of a
    creed held there within its service hours on its day, or a festival's fair. One modifier however many keep it."""
    if not place or not W.any_belief(simulation):
        return ""
    day = int(minute) // MINUTES_PER_DAY
    creed_id = W.creed_at(simulation, place)
    if creed_id and creed_id in dict(W.shares(simulation, place)) and _in_hours(simulation, creed_id, minute):
        held = creed_day(simulation, creed_id, day)
        if held:
            return _s(held.get("name"))
    settlement = settlement_at(simulation, place) or place
    held = festival_here(simulation, settlement, day)
    if held and fair_place(simulation, settlement) == place:
        return _s(held.get("name"))
    return ""


def day_named(simulation: Mapping[str, Any], place: str, day: int) -> list[str]:
    """The names of what is kept on ``day`` where ``place`` is (the narrator's and small talk's), each once."""
    if not place or not W.any_belief(simulation):
        return []
    return list(dict.fromkeys(_s(row.get("name")) for row in observance_today(simulation, place, day)
                              if _s(row.get("name"))))


__all__ = ["MINUTES_PER_DAY", "SERVICE_DEVOTIONS", "at_service", "creed_day", "crowd", "day_named", "fair_place",
           "festival", "festival_here", "festival_markets", "next_service", "no_work_today", "observance_today", "services_now",
           "stall_shut"]
