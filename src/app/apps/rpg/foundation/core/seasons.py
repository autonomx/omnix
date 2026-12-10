"""The year's seasons (pure): the order of the six and which a day of the year falls in. Shared by the world's
calendar (``world/environment_calendar.py``) and the economy's (``rules/economy``)."""
from __future__ import annotations

DEFAULT_DAYS_PER_YEAR = 360
SEASON_ORDER = ("early_spring", "spring", "summer", "early_autumn", "late_autumn", "winter")


def season_id_for_day(day_of_year: int, *, days_per_year: int = DEFAULT_DAYS_PER_YEAR) -> str:
    """Return the derived season id for a day in the configured year."""

    normalized_day = 1 + ((max(1, int(day_of_year)) - 1) % max(1, int(days_per_year)))
    segment_size = max(1, int(days_per_year) // len(SEASON_ORDER))
    segment_index = min(len(SEASON_ORDER) - 1, (normalized_day - 1) // segment_size)
    return SEASON_ORDER[segment_index]


__all__ = ["DEFAULT_DAYS_PER_YEAR", "SEASON_ORDER", "season_id_for_day"]
