"""The year's seasons (pure): the order of the six and which a day of the year falls in. Shared by the world's
calendar (``rules/environment/calendar.py``) and the economy's (``rules/economy``).

A world may give its seasons lengths (weather-and-seasons.md, 2.7): ``season_days``, six whole numbers in the fixed
order adding up to the year, a season of 0 days skipped. Without them the year is six equal seasons, the remainder
days going to winter. A world may also open on a later day of its year (``opening_day``): the campaign's first day is
that day of the year.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

DEFAULT_DAYS_PER_YEAR = 360
DEFAULT_DAYS_PER_WEEK = 7
SEASON_ORDER = ("early_spring", "spring", "summer", "early_autumn", "late_autumn", "winter")


def season_lengths(days_per_year: int, lengths: Sequence[int] | None = None) -> tuple[int, ...]:
    """The six seasons' lengths in days: the world's when they fit the year, else six equal parts with the
    remainder in winter."""
    per_year = max(1, int(days_per_year))
    if lengths is not None and len(lengths) == len(SEASON_ORDER):
        given = tuple(max(0, int(days)) for days in lengths)
        if sum(given) == per_year and any(given):
            return given
    part = max(1, per_year // len(SEASON_ORDER))
    equal = [part] * (len(SEASON_ORDER) - 1)
    return (*equal, max(0, per_year - sum(equal)))


def season_id_for_day(day_of_year: int, *, days_per_year: int = DEFAULT_DAYS_PER_YEAR,
                      lengths: Sequence[int] | None = None) -> str:
    """The season a day of the year (from 1, wrapping) falls in."""
    per_year = max(1, int(days_per_year))
    normalized_day = 1 + ((max(1, int(day_of_year)) - 1) % per_year)
    reached = 0
    for season, days in zip(SEASON_ORDER, season_lengths(per_year, lengths)):
        reached += days
        if normalized_day <= reached:
            return season
    return SEASON_ORDER[-1]


def day_of_year_for(day_index: int, *, days_per_year: int = DEFAULT_DAYS_PER_YEAR, opening_day: int = 1
                    ) -> tuple[int, int]:
    """(year, day of the year) of the campaign's ``day_index``-th day (from 0), for a world that opens on its
    ``opening_day``."""
    per_year = max(1, int(days_per_year))
    since_new_year = max(0, int(day_index)) + (max(1, int(opening_day)) - 1) % per_year
    return 1 + since_new_year // per_year, 1 + since_new_year % per_year


def calendar_figures(calendar: Mapping[str, Any] | None) -> dict[str, Any]:
    """A calendar's own figures, defaults filled: days per year and week, the seasons' lengths, the opening day."""
    calendar = calendar if isinstance(calendar, Mapping) else {}
    per_year = _positive(calendar.get("days_per_year"), DEFAULT_DAYS_PER_YEAR)
    lengths = calendar.get("season_days")
    lengths = [int(days) for days in lengths] if isinstance(lengths, (list, tuple)) and all(
        isinstance(days, int) and not isinstance(days, bool) for days in lengths) else None
    return {"days_per_year": per_year, "days_per_week": _positive(calendar.get("days_per_week"), DEFAULT_DAYS_PER_WEEK),
            "season_days": list(season_lengths(per_year, lengths)),
            "opening_day": 1 + (_positive(calendar.get("opening_day"), 1) - 1) % per_year}


def season_on(day_index: int, calendar: Mapping[str, Any] | None) -> str:
    """The season of the campaign's ``day_index``-th day (from 0) on ``calendar``."""
    figures = calendar_figures(calendar)
    _year, of_year = day_of_year_for(day_index, days_per_year=figures["days_per_year"],
                                     opening_day=figures["opening_day"])
    return season_id_for_day(of_year, days_per_year=figures["days_per_year"], lengths=figures["season_days"])


def _positive(value: Any, fallback: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else fallback


__all__ = ["DEFAULT_DAYS_PER_WEEK", "DEFAULT_DAYS_PER_YEAR", "SEASON_ORDER", "calendar_figures", "day_of_year_for",
           "season_id_for_day", "season_lengths", "season_on"]
