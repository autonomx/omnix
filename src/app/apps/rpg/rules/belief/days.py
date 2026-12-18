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

from . import world as W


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


def festival(simulation: Mapping[str, Any], culture_id: str, day: int) -> dict[str, Any]:
    """The culture's festival on ``day`` (``{"name", "no_work"}``), else {}."""
    rows = _annual_today(W.calendar_of(simulation), W.culture(simulation, culture_id).get("festivals"), day)
    return {"name": _s(rows[0].get("name")), "no_work": any(row.get("no_work") is True for row in rows)} if rows else {}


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


__all__ = ["creed_day", "festival", "festival_here", "no_work_today", "observance_today"]
