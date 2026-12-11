"""Pure calendar and season helpers for RPG Environment 2.0."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.core.seasons import (
    DEFAULT_DAYS_PER_YEAR,
    SEASON_ORDER,
    calendar_figures,
    day_of_year_for,
    season_id_for_day,
)

MINUTES_PER_DAY = 1440

SEASON_LABELS = {
    "early_spring": "Early Spring",
    "spring": "Spring",
    "summer": "Summer",
    "early_autumn": "Early Autumn",
    "late_autumn": "Late Autumn",
    "winter": "Winter",
}


CalendarState = dict[str, Any]


def derive_calendar_state(absolute_minutes: int, calendar: dict[str, Any] | None = None) -> CalendarState:
    """Derive day/year/minute/season state from absolute minutes.

    `season_id` is always derived from `absolute_minutes` and calendar config;
    callers should not persist it as mutable source-of-truth.
    """

    days_per_year = _days_per_year(calendar)
    figures = calendar_figures({**(calendar if isinstance(calendar, dict) else {}), "days_per_year": days_per_year})
    minutes = max(0, int(absolute_minutes))
    day_index = minutes // MINUTES_PER_DAY
    minute_of_day = minutes % MINUTES_PER_DAY
    day = day_index + 1
    year, day_of_year = day_of_year_for(day_index, days_per_year=days_per_year, opening_day=figures["opening_day"])
    season_id = season_id_for_day(day_of_year, days_per_year=days_per_year, lengths=figures["season_days"])
    names = calendar.get("season_names") if isinstance(calendar, dict) else None
    return {
        "absolute_minutes": minutes,
        "day": day,
        "year": year,
        "day_of_year": day_of_year,
        "days_per_year": days_per_year,
        "minute_of_day": minute_of_day,
        "season_id": season_id,
        "season_label": str((names or {}).get(season_id) or SEASON_LABELS[season_id]) if isinstance(names, dict)
        else SEASON_LABELS[season_id],
        "day_label": f"Day {day}",
        "date_label": _date_label(day_of_year, calendar.get("months") if isinstance(calendar, dict) else None),
        "time_label": _time_label(day, minute_of_day),
    }


# A world's calendar (weather-and-seasons.md, 2.7): what a bundle may say, checked on import, and kept in the
# environment's calendar beside the clock's year and day.
def season_label(season_id: str, calendar: dict[str, Any] | None = None) -> str:
    """A season's name in the world's own words (its ``season_names``), else the engine's."""
    names = calendar.get("season_names") if isinstance(calendar, dict) else None
    return str((names if isinstance(names, dict) else {}).get(season_id) or SEASON_LABELS.get(season_id, season_id))


def next_season_outside(closed: tuple[str, ...] | list[str], season_id: str, calendar: dict[str, Any] | None = None
                        ) -> str:
    """The first season after ``season_id`` (in the year's order, wrapping) that is not ``closed`` and has days; ""
    when every season with days is closed."""
    lengths = dict(zip(SEASON_ORDER, calendar_figures(calendar)["season_days"]))
    start = SEASON_ORDER.index(season_id) if season_id in SEASON_ORDER else 0
    for step in range(1, len(SEASON_ORDER) + 1):
        season = SEASON_ORDER[(start + step) % len(SEASON_ORDER)]
        if season not in closed and lengths.get(season, 0) > 0:
            return season
    return ""


CALENDAR_KEYS = ("days_per_year", "days_per_week", "season_days", "season_names", "months", "opening_day")


class CalendarError(ValueError):
    """A world's calendar that does not add up (2.7); its message names each problem."""


def world_calendar(raw: Any) -> dict[str, Any]:
    """A bundle's ``calendar`` as the environment keeps it, checked: the six seasons in their fixed order, each with
    the world's ``name`` and its ``days`` (adding up to the year, 0 allowed, at least one more); months as
    ``{name, days}`` adding up to the year; a week of at least one day; an opening day of the year. Every part is
    optional; with none, today's calendar ({}). ``CalendarError`` names what does not fit."""
    if raw in (None, {}):
        return {}
    if not isinstance(raw, dict):
        raise CalendarError("calendar: not an object")
    problems: list[str] = []
    per_year = raw.get("days_per_year", DEFAULT_DAYS_PER_YEAR)
    if not _whole_number(per_year) or per_year < 1:
        problems.append("days_per_year: a whole number of at least 1")
        per_year = DEFAULT_DAYS_PER_YEAR
    kept: dict[str, Any] = {"days_per_year": per_year} if "days_per_year" in raw else {}
    if "days_per_week" in raw:
        if not _whole_number(raw["days_per_week"]) or raw["days_per_week"] < 1:
            problems.append("days_per_week: a whole number of at least 1")
        else:
            kept["days_per_week"] = raw["days_per_week"]
    seasons = raw.get("seasons")
    if seasons is not None:
        rows = seasons if isinstance(seasons, list) else []
        if len(rows) != len(SEASON_ORDER) or not all(isinstance(row, dict) for row in rows):
            problems.append("seasons: six, from early spring to winter, each {name, days}")
        else:
            days = [row.get("days") for row in rows]
            if not all(_whole_number(count) and count >= 0 for count in days):
                problems.append("seasons: each season's days a whole number, 0 or more")
            elif sum(days) != per_year or not any(days):
                problems.append(f"seasons: the days add up to {sum(days)}, not the year's {per_year}")
            else:
                kept["season_days"] = days
            names = {season: str(row.get("name") or "").strip() for season, row in zip(SEASON_ORDER, rows)}
            if any(names.values()):
                kept["season_names"] = {season: name for season, name in names.items() if name}
    months = raw.get("months")
    if months is not None:
        rows = months if isinstance(months, list) else []
        if not rows or not all(isinstance(row, dict) and str(row.get("name") or "").strip()
                               and _whole_number(row.get("days")) and row.get("days") >= 1 for row in rows):
            problems.append("months: a list of {name, days}, each at least a day")
        elif sum(row["days"] for row in rows) != per_year:
            problems.append(f"months: the days add up to {sum(row['days'] for row in rows)}, not the year's {per_year}")
        else:
            kept["months"] = [{"name": str(row["name"]).strip(), "days": row["days"]} for row in rows]
    if "opening_day" in raw:
        if not _whole_number(raw["opening_day"]) or not 1 <= raw["opening_day"] <= per_year:
            problems.append(f"opening_day: a day of the year, 1 to {per_year}")
        else:
            kept["opening_day"] = raw["opening_day"]
    if problems:
        raise CalendarError("; ".join(problems))
    return kept


def _whole_number(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _date_label(day_of_year: int, months: Any) -> str:
    """The date in words: the day of the world's month ("12 Thawmoon"), else "Day 41 of the year"."""
    if isinstance(months, list):
        left = day_of_year
        for row in months:
            days = int(row.get("days") or 0) if isinstance(row, dict) else 0
            if 0 < left <= days:
                return f"{left} {row.get('name')}"
            left -= days
    return f"Day {day_of_year} of the year"


def _days_per_year(calendar: dict[str, Any] | None) -> int:
    if isinstance(calendar, dict):
        value = _first_int(calendar.get("days_per_year"))
        if value is not None and value > 0:
            return value
    return DEFAULT_DAYS_PER_YEAR


def _time_label(day: int, minute_of_day: int) -> str:
    hour = minute_of_day // 60
    minute = minute_of_day % 60
    return f"Day {day} • {hour:02d}:{minute:02d}"


def _first_int(*values: Any) -> int | None:
    for value in values:
        if isinstance(value, bool) or value is None:
            continue
        if isinstance(value, int):
            return value
        if isinstance(value, float) and value.is_integer():
            return int(value)
        if isinstance(value, str) and value.strip().lstrip("-").isdigit():
            return int(value.strip())
    return None
