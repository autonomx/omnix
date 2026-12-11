"""Deterministic climate profile registry for RPG Environment 2.0."""
from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

ClimateProfile = dict[str, Any]
ClimateProfileResolution = dict[str, Any]

DEFAULT_CLIMATE_PROFILE_ID = "temperate_hills"


CLIMATE_PROFILES: dict[str, ClimateProfile] = {
    "temperate_hills": {
        "id": "temperate_hills",
        "display_name": "Temperate Hills",
        "temperature_ranges_c": {
            "early_spring": [2, 11],
            "spring": [6, 17],
            "summer": [13, 26],
            "early_autumn": [8, 19],
            "late_autumn": [2, 12],
            "winter": [-4, 6],
        },
        "sunrise_minutes": {"early_spring": 390, "spring": 360, "summer": 300, "early_autumn": 390, "late_autumn": 450, "winter": 480},
        "sunset_minutes": {"early_spring": 1080, "spring": 1170, "summer": 1260, "early_autumn": 1110, "late_autumn": 990, "winter": 900},
        "weather_weights": {
            "early_spring": {"rain": 0.35, "cloudy": 0.25, "clear": 0.20, "fog": 0.15, "windy": 0.05},
            "spring": {"rain": 0.30, "clear": 0.25, "cloudy": 0.25, "fog": 0.10, "windy": 0.10},
            "summer": {"clear": 0.35, "cloudy": 0.20, "rain": 0.20, "storm": 0.15, "windy": 0.10},
            "early_autumn": {"rain": 0.30, "cloudy": 0.25, "clear": 0.20, "fog": 0.15, "windy": 0.10},
            "late_autumn": {"rain": 0.35, "cloudy": 0.25, "fog": 0.20, "clear": 0.10, "windy": 0.10},
            "winter": {"cloudy": 0.30, "rain": 0.20, "snow": 0.20, "fog": 0.15, "clear": 0.15},
        },
        "base_wind": "light",
        "hazard_weights": {"flash_flood_risk": 0.02, "frost_risk": 0.03},
        "resource_baselines": {"water_availability": 70, "vegetation": 65, "soil_moisture": 55, "forage_availability": 60},
    },
    "northern_mountains": {
        "id": "northern_mountains",
        "display_name": "Northern Mountains",
        "temperature_ranges_c": {
            "early_spring": [-12, 2],
            "spring": [-6, 8],
            "summer": [0, 16],
            "early_autumn": [-3, 10],
            "late_autumn": [-10, 4],
            "winter": [-28, -8],
        },
        "sunrise_minutes": {"early_spring": 420, "spring": 390, "summer": 330, "early_autumn": 420, "late_autumn": 480, "winter": 540},
        "sunset_minutes": {"early_spring": 1050, "spring": 1140, "summer": 1230, "early_autumn": 1050, "late_autumn": 930, "winter": 840},
        "weather_weights": {
            "early_spring": {"snow": 0.25, "rain": 0.25, "fog": 0.20, "windy": 0.20, "clear": 0.10},
            "spring": {"rain": 0.30, "fog": 0.20, "windy": 0.20, "snow": 0.15, "clear": 0.15},
            "summer": {"clear": 0.25, "rain": 0.20, "fog": 0.20, "windy": 0.20, "storm": 0.15},
            "early_autumn": {"windy": 0.25, "rain": 0.25, "fog": 0.20, "clear": 0.15, "snow": 0.15},
            "late_autumn": {"snow": 0.35, "rain": 0.20, "fog": 0.20, "windy": 0.15, "clear": 0.10},
            "winter": {"snow": 0.45, "blizzard": 0.20, "windy": 0.15, "fog": 0.10, "clear": 0.10},
        },
        "base_wind": "moderate",
        "hazard_weights": {"avalanche_risk": 0.05, "frost_risk": 0.08},
        "resource_baselines": {"water_availability": 55, "vegetation": 35, "soil_moisture": 40, "forage_availability": 30},
    },
    "quarry_hills": {
        "id": "quarry_hills",
        "display_name": "Quarry Hills",
        "temperature_ranges_c": {
            "early_spring": [1, 10],
            "spring": [5, 16],
            "summer": [12, 27],
            "early_autumn": [7, 18],
            "late_autumn": [1, 11],
            "winter": [-5, 5],
        },
        "sunrise_minutes": {"early_spring": 390, "spring": 360, "summer": 315, "early_autumn": 390, "late_autumn": 450, "winter": 495},
        "sunset_minutes": {"early_spring": 1080, "spring": 1170, "summer": 1245, "early_autumn": 1110, "late_autumn": 990, "winter": 885},
        "weather_weights": {
            "early_spring": {"rain": 0.30, "cloudy": 0.25, "fog": 0.20, "clear": 0.15, "windy": 0.10},
            "spring": {"rain": 0.25, "cloudy": 0.25, "clear": 0.20, "windy": 0.15, "fog": 0.15},
            "summer": {"clear": 0.35, "cloudy": 0.20, "storm": 0.20, "dust": 0.15, "windy": 0.10},
            "early_autumn": {"windy": 0.25, "cloudy": 0.25, "rain": 0.20, "clear": 0.20, "fog": 0.10},
            "late_autumn": {"rain": 0.30, "cloudy": 0.25, "fog": 0.20, "windy": 0.15, "clear": 0.10},
            "winter": {"cloudy": 0.30, "snow": 0.25, "windy": 0.20, "clear": 0.15, "fog": 0.10},
        },
        "base_wind": "moderate",
        "hazard_weights": {"rockslide_risk": 0.04, "dust_risk": 0.03},
        "resource_baselines": {"water_availability": 45, "vegetation": 40, "soil_moisture": 35, "forage_availability": 35},
    },
    "road_lowlands": {
        "id": "road_lowlands",
        "display_name": "Road Lowlands",
        "temperature_ranges_c": {
            "early_spring": [3, 12],
            "spring": [7, 18],
            "summer": [14, 28],
            "early_autumn": [9, 20],
            "late_autumn": [3, 13],
            "winter": [-2, 7],
        },
        "sunrise_minutes": {"early_spring": 390, "spring": 360, "summer": 300, "early_autumn": 390, "late_autumn": 450, "winter": 480},
        "sunset_minutes": {"early_spring": 1080, "spring": 1170, "summer": 1260, "early_autumn": 1110, "late_autumn": 990, "winter": 900},
        "weather_weights": {
            "early_spring": {"rain": 0.30, "cloudy": 0.30, "fog": 0.20, "clear": 0.15, "windy": 0.05},
            "spring": {"rain": 0.30, "cloudy": 0.25, "clear": 0.25, "fog": 0.10, "windy": 0.10},
            "summer": {"clear": 0.35, "cloudy": 0.20, "rain": 0.20, "storm": 0.15, "windy": 0.10},
            "early_autumn": {"rain": 0.25, "cloudy": 0.25, "clear": 0.20, "fog": 0.20, "windy": 0.10},
            "late_autumn": {"rain": 0.35, "fog": 0.25, "cloudy": 0.20, "clear": 0.10, "windy": 0.10},
            "winter": {"cloudy": 0.30, "rain": 0.25, "fog": 0.20, "snow": 0.15, "clear": 0.10},
        },
        "base_wind": "light",
        "hazard_weights": {"flooded_road_risk": 0.03, "fog_risk": 0.04},
        "resource_baselines": {"water_availability": 65, "vegetation": 60, "soil_moisture": 55, "forage_availability": 55},
    },
    "desert": {
        "id": "desert",
        "display_name": "Desert",
        "temperature_ranges_c": {
            "early_spring": [8, 26],
            "spring": [14, 32],
            "summer": [24, 42],
            "early_autumn": [16, 34],
            "late_autumn": [8, 26],
            "winter": [2, 18],
        },
        "sunrise_minutes": {"early_spring": 390, "spring": 360, "summer": 330, "early_autumn": 390, "late_autumn": 420, "winter": 450},
        "sunset_minutes": {"early_spring": 1080, "spring": 1140, "summer": 1200, "early_autumn": 1110, "late_autumn": 1050, "winter": 1020},
        "weather_weights": {
            "early_spring": {"clear": 0.55, "windy": 0.20, "dust": 0.15, "partly_cloudy": 0.10},
            "spring": {"clear": 0.55, "dust": 0.20, "windy": 0.15, "partly_cloudy": 0.10},
            "summer": {"clear": 0.65, "dust": 0.20, "windy": 0.10, "storm": 0.05},
            "early_autumn": {"clear": 0.55, "dust": 0.20, "windy": 0.15, "partly_cloudy": 0.10},
            "late_autumn": {"clear": 0.50, "windy": 0.20, "partly_cloudy": 0.15, "dust": 0.15},
            "winter": {"clear": 0.45, "cloudy": 0.20, "windy": 0.20, "rain": 0.10, "dust": 0.05},
        },
        "base_wind": "moderate",
        "hazard_weights": {"dust_risk": 0.06},
        "resource_baselines": {"water_availability": 10, "vegetation": 10, "soil_moisture": 10, "forage_availability": 15},
    },
    "coast": {
        "id": "coast",
        "display_name": "Coast",
        "temperature_ranges_c": {
            "early_spring": [5, 12],
            "spring": [8, 17],
            "summer": [14, 23],
            "early_autumn": [11, 19],
            "late_autumn": [6, 14],
            "winter": [2, 9],
        },
        "sunrise_minutes": {"early_spring": 390, "spring": 360, "summer": 300, "early_autumn": 390, "late_autumn": 450, "winter": 480},
        "sunset_minutes": {"early_spring": 1080, "spring": 1170, "summer": 1260, "early_autumn": 1110, "late_autumn": 990, "winter": 900},
        "weather_weights": {
            "early_spring": {"rain": 0.30, "fog": 0.25, "cloudy": 0.20, "windy": 0.15, "clear": 0.10},
            "spring": {"rain": 0.25, "cloudy": 0.25, "clear": 0.20, "fog": 0.15, "windy": 0.15},
            "summer": {"clear": 0.35, "cloudy": 0.20, "windy": 0.20, "fog": 0.15, "storm": 0.10},
            "early_autumn": {"windy": 0.25, "rain": 0.25, "fog": 0.20, "cloudy": 0.15, "clear": 0.15},
            "late_autumn": {"storm": 0.20, "rain": 0.30, "windy": 0.25, "fog": 0.15, "clear": 0.10},
            "winter": {"rain": 0.30, "storm": 0.20, "windy": 0.25, "cloudy": 0.15, "snow": 0.10},
        },
        "base_wind": "moderate",
        "hazard_weights": {"storm_surge_risk": 0.03},
        "resource_baselines": {"water_availability": 60, "vegetation": 50, "soil_moisture": 60, "forage_availability": 50},
    },
    "jungle": {
        "id": "jungle",
        "display_name": "Jungle",
        "temperature_ranges_c": {
            "early_spring": [22, 30],
            "spring": [23, 31],
            "summer": [24, 32],
            "early_autumn": [23, 31],
            "late_autumn": [22, 30],
            "winter": [21, 29],
        },
        "sunrise_minutes": {"early_spring": 360, "spring": 360, "summer": 360, "early_autumn": 360, "late_autumn": 360, "winter": 360},
        "sunset_minutes": {"early_spring": 1110, "spring": 1110, "summer": 1110, "early_autumn": 1110, "late_autumn": 1110, "winter": 1110},
        "weather_weights": {
            "early_spring": {"rain": 0.40, "storm": 0.20, "cloudy": 0.20, "fog": 0.10, "clear": 0.10},
            "spring": {"rain": 0.45, "storm": 0.25, "cloudy": 0.15, "fog": 0.10, "clear": 0.05},
            "summer": {"rain": 0.40, "storm": 0.25, "cloudy": 0.20, "clear": 0.10, "fog": 0.05},
            "early_autumn": {"rain": 0.35, "cloudy": 0.25, "storm": 0.15, "fog": 0.15, "clear": 0.10},
            "late_autumn": {"cloudy": 0.30, "rain": 0.30, "clear": 0.20, "fog": 0.15, "storm": 0.05},
            "winter": {"cloudy": 0.30, "clear": 0.25, "rain": 0.25, "fog": 0.15, "storm": 0.05},
        },
        "base_wind": "calm",
        "hazard_weights": {"flash_flood_risk": 0.05},
        "resource_baselines": {"water_availability": 90, "vegetation": 95, "soil_moisture": 90, "forage_availability": 80},
    },
    "arctic": {
        "id": "arctic",
        "display_name": "Arctic",
        "temperature_ranges_c": {
            "early_spring": [-25, -10],
            "spring": [-15, -2],
            "summer": [-4, 8],
            "early_autumn": [-12, 0],
            "late_autumn": [-24, -10],
            "winter": [-40, -22],
        },
        "sunrise_minutes": {"early_spring": 480, "spring": 330, "summer": 120, "early_autumn": 420, "late_autumn": 600, "winter": 720},
        "sunset_minutes": {"early_spring": 1020, "spring": 1230, "summer": 1380, "early_autumn": 1080, "late_autumn": 900, "winter": 780},
        "weather_weights": {
            "early_spring": {"snow": 0.35, "windy": 0.25, "clear": 0.20, "blizzard": 0.10, "fog": 0.10},
            "spring": {"snow": 0.30, "clear": 0.25, "windy": 0.20, "fog": 0.15, "cloudy": 0.10},
            "summer": {"clear": 0.30, "cloudy": 0.25, "fog": 0.20, "rain": 0.15, "windy": 0.10},
            "early_autumn": {"snow": 0.30, "windy": 0.25, "fog": 0.20, "cloudy": 0.15, "clear": 0.10},
            "late_autumn": {"snow": 0.40, "blizzard": 0.20, "windy": 0.20, "clear": 0.10, "fog": 0.10},
            "winter": {"blizzard": 0.30, "snow": 0.35, "windy": 0.20, "clear": 0.15},
        },
        "base_wind": "strong",
        "hazard_weights": {"frost_risk": 0.12, "avalanche_risk": 0.03},
        "resource_baselines": {"water_availability": 30, "vegetation": 5, "soil_moisture": 20, "forage_availability": 10},
    },
}


def read_climate_profile(profile_id: str | None, own: Mapping[str, ClimateProfile] | None = None
                        ) -> tuple[str, ClimateProfile]:
    """The profile's id (after the fallback) and the registry's own profile (a world's ``own`` first), for reading
    only: never change it. The weather timeline draws thousands of fronts, so it reads without the copy
    ``resolve_climate_profile`` makes."""
    requested = _normalize_profile_id(profile_id)
    if own and requested in own:
        return requested, own[requested]
    resolved_id = requested if requested in CLIMATE_PROFILES else DEFAULT_CLIMATE_PROFILE_ID
    return resolved_id, CLIMATE_PROFILES[resolved_id]


def resolve_climate_profile(profile_id: str | None, own: Mapping[str, ClimateProfile] | None = None
                            ) -> ClimateProfileResolution:
    """Return a profile copy and deterministic fallback metadata (a world's ``own`` climates first)."""

    requested = _normalize_profile_id(profile_id)
    if own and requested in own:
        return {"profile_id": requested, "profile": deepcopy(dict(own[requested])),
                "metadata": {"requested_profile_id": requested, "fallback_used": False}}
    fallback_used = requested not in CLIMATE_PROFILES
    resolved_id = requested if not fallback_used else DEFAULT_CLIMATE_PROFILE_ID
    metadata = {"requested_profile_id": requested, "fallback_used": fallback_used}
    if fallback_used:
        metadata["warning"] = f"unknown_climate_profile:{requested}"
    return {"profile_id": resolved_id, "profile": deepcopy(CLIMATE_PROFILES[resolved_id]), "metadata": metadata}


# -- a world's own climates (weather-and-seasons.md, 2.7), checked on import ----------------------------------------
CONTROLLED = "controlled"  # a place or region without weather: sheltered, a fixed temperature, no sky
CONDITIONS = ("clear", "partly_cloudy", "cloudy", "overcast", "rain", "storm", "snow", "blizzard", "fog", "windy",
              "dust")
_SEASONS = ("early_spring", "spring", "summer", "early_autumn", "late_autumn", "winter")
_WINDS = ("calm", "light", "moderate", "strong")
_BASELINES = ("water_availability", "vegetation", "soil_moisture", "forage_availability")


class ClimateError(ValueError):
    """A world's climate that does not fit the built-in shape (2.7); its message names each problem."""


def world_climates(raw: Any) -> dict[str, ClimateProfile]:
    """A bundle's ``climates`` ({id: profile}) as the environment keeps them, checked: each in the built-ins' shape,
    for all six seasons, each season's temperatures ordered (low, high), its sunrise before its sunset within the
    day, its weather weights positive and of known skies. An id may not be a built-in's or ``controlled``."""
    if raw in (None, {}):
        return {}
    if not isinstance(raw, dict):
        raise ClimateError("climates: not an object of {id: profile}")
    problems: list[str] = []
    kept: dict[str, ClimateProfile] = {}
    for climate_id in sorted(raw):
        profile, name = raw[climate_id], str(climate_id)
        if name in CLIMATE_PROFILES or name == CONTROLLED or not name.strip():
            problems.append(f"{name}: a built-in's id")
            continue
        if _normalize_profile_id(name) != name:  # read back by its normalized id (``read_climate_profile``)
            problems.append(f"{name}: an id in lower case, words joined by _")
            continue
        if not isinstance(profile, dict):
            problems.append(f"{name}: not a profile")
            continue
        temperatures, rises, sets = (profile.get(key) for key in ("temperature_ranges_c", "sunrise_minutes",
                                                                   "sunset_minutes"))
        weights = profile.get("weather_weights")
        for season in _SEASONS:
            pair = temperatures.get(season) if isinstance(temperatures, dict) else None
            if not (isinstance(pair, list) and len(pair) == 2 and all(_number(value) for value in pair)
                    and pair[0] <= pair[1]):
                problems.append(f"{name}: {season}'s temperatures as [low, high]")
            rise = rises.get(season) if isinstance(rises, dict) else None
            fall = sets.get(season) if isinstance(sets, dict) else None
            if not (_number(rise) and _number(fall) and 0 <= rise < fall <= 1440):
                problems.append(f"{name}: {season}'s sunrise before its sunset, in minutes of the day")
            table = weights.get(season) if isinstance(weights, dict) else None
            if not (isinstance(table, dict) and table and all(sky in CONDITIONS and _number(weight) and weight > 0
                                                               for sky, weight in table.items())):
                problems.append(f"{name}: {season}'s weather weights, positive, of known skies")
        if problems:
            continue
        baselines = profile.get("resource_baselines") if isinstance(profile.get("resource_baselines"), dict) else {}
        kept[name] = {
            "id": name, "display_name": str(profile.get("display_name") or name),
            "temperature_ranges_c": {season: list(temperatures[season]) for season in _SEASONS},
            "sunrise_minutes": {season: int(rises[season]) for season in _SEASONS},
            "sunset_minutes": {season: int(sets[season]) for season in _SEASONS},
            "weather_weights": {season: {sky: float(weight) for sky, weight in sorted(weights[season].items())}
                                for season in _SEASONS},
            "base_wind": profile.get("base_wind") if profile.get("base_wind") in _WINDS else "light",
            "hazard_weights": {},
            "resource_baselines": {key: max(0, min(100, int(baselines.get(key, 50)) if _number(baselines.get(key, 50))
                                                   else 50)) for key in _BASELINES},
        }
    if problems:
        raise ClimateError("; ".join(problems))
    return kept


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _normalize_profile_id(value: str | None) -> str:
    text = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    return text or DEFAULT_CLIMATE_PROFILE_ID
