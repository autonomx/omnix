"""The sky's readings that rules and the display share (docs/rpg/design/weather-and-seasons.md, 2.1). Pure: the
temperature a front holds and the calendar's light, from a climate profile and the calendar."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from app.apps.rpg.foundation.safe_values import lenient_int as _whole
from app.apps.rpg.foundation.core.determinism import stable_31_bit_int as _stable_int

TEMP_MODIFIERS = {"clear": 1, "cloudy": 0, "overcast": -1, "rain": -2, "storm": -3, "fog": -1, "snow": -4, "windy": -1}
RAIN_FROM, SNOW_TO = 1, 1  # °C: rain falls at this or above, snow at this or below
INTENSITY_MODIFIERS = {"trace": 0, "light": 0, "moderate": -1, "heavy": -2, "severe": -3}


def temperature_at(profile: dict[str, Any], calendar: dict[str, Any], condition: str, intensity: str, seed: int, *,
                   region: str = "", front_start: int = 0) -> int:
    """The temperature in °C: the season's range, a place in it held for the whole front (seeded by the region and
    the front's start, so it does not jump minute to minute), the hour of the day, and the sky's own chill."""
    ranges = raw_temperature_ranges_c if isinstance(raw_temperature_ranges_c := profile.get("temperature_ranges_c"), dict) else {}
    low, high = _temperature_range(ranges.get(calendar["season_id"]))
    if condition in ("rain", "storm") and high >= RAIN_FROM:  # what falls as rain falls above freezing
        low = max(low, RAIN_FROM)
    elif condition in ("snow", "blizzard") and low <= SNOW_TO:  # and as snow, no warmer than about it
        high = min(high, SNOW_TO)
    span = max(1, high - low)
    offset = _stable_int("temperature", seed, region, front_start, condition) % (span + 1)
    hour = calendar["minute_of_day"] // 60
    diurnal = -2 if hour < 6 else 2 if 12 <= hour <= 16 else 0
    modifier = TEMP_MODIFIERS.get(condition, 0) + INTENSITY_MODIFIERS.get(intensity, 0)
    return max(low, min(high, low + offset + diurnal + modifier))


def never_thaws(profile: dict[str, Any], season: str) -> bool:
    """Whether the climate's ``season`` stays below freezing throughout, so that nothing falls in it as rain."""
    ranges = profile.get("temperature_ranges_c")
    return _temperature_range(ranges.get(season) if isinstance(ranges, dict) else None)[1] < RAIN_FROM


def _temperature_range(value: Any) -> tuple[int, int]:
    if isinstance(value, list | tuple) and len(value) == 2:
        low, high = value
        if isinstance(low, int | float) and isinstance(high, int | float) and low <= high:
            return int(low), int(high)
    return 0, 20


def light_level_at(calendar: Mapping[str, Any], profile: Mapping[str, Any]) -> str:
    """The sky's own light by the season's sunrise and sunset in the climate: daylight, dim (an hour and a half about
    each) or dark. The calendar's: no weather changes it."""
    season = calendar["season_id"]
    sunrise = _whole(profile.get("sunrise_minutes", {}).get(season), 360)
    sunset = _whole(profile.get("sunset_minutes", {}).get(season), 1080)
    minute = calendar["minute_of_day"]
    if minute < sunrise - 45 or minute > sunset + 45:
        return "dark"
    if sunrise - 45 <= minute < sunrise + 45 or sunset - 45 < minute <= sunset + 45:
        return "dim"
    return "daylight"


__all__ = ["INTENSITY_MODIFIERS", "TEMP_MODIFIERS", "light_level_at", "never_thaws", "temperature_at"]
