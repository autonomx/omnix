"""The clock moves on, and the regions' skies are checkpointed (docs/rpg/design/weather-and-seasons.md, 2.2).

``advance_environment_time`` moves the campaign clock by a turn's minutes and stores, for each region it is given
(every region with a stored sky, and the hero's now: ``rules/weather.regions_to_keep``), the front running at the new
minute, walked front by front along the region's timeline (``rules/environment/timeline``). A checkpoint is a cache: it
only shortens later walks. Only a turn's commit calls this; no read stores anything.
"""
from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

from app.apps.rpg.rules.environment import timeline
from app.apps.rpg.rules.environment.calendar import derive_calendar_state

DEFAULT_TURN_MINUTES = 10


def advance_environment_time(environment: dict[str, Any], *, elapsed_minutes: int = DEFAULT_TURN_MINUTES,
                             regions: Mapping[str, str] | None = None) -> dict[str, Any]:
    """The environment ``elapsed_minutes`` later: its clock and calendar moved, and a checkpoint at the new minute for
    every region with a stored sky and every region in ``regions`` (region -> climate)."""
    env = deepcopy(environment) if isinstance(environment, dict) else {}
    previous = _coerce_int(env.get("absolute_minutes"), 0)
    minute = previous + max(0, int(elapsed_minutes))
    env["absolute_minutes"] = minute
    env["calendar"] = calendar_for_environment(minute, env.get("calendar"))
    env.setdefault("weather_since", previous)
    env["skies"] = checkpointed(env, minute, regions or {})
    return env


def checkpointed(environment: Mapping[str, Any], minute: int, regions: Mapping[str, str]) -> dict[str, Any]:
    """Every stored sky and every sky of ``regions``, each checkpointed at ``minute``; a new region's anchor is drawn
    at ``weather_since``, as a read of it draws it (``rules/weather.start_of``)."""
    raw = environment.get("skies")
    skies = {str(region): dict(sky) for region, sky in raw.items() if isinstance(sky, Mapping)} \
        if isinstance(raw, Mapping) else {}
    seed = _coerce_int(environment.get("environment_seed"), 0)
    calendar = environment.get("calendar") if isinstance(environment.get("calendar"), Mapping) else {}
    since = _coerce_int(environment.get("weather_since"), minute)
    climates = environment.get("climates") if isinstance(environment.get("climates"), Mapping) else None
    for region in sorted({*skies, *regions}):
        sky = skies.get(region, {})
        climate = str(sky.get("climate_profile_id") or regions.get(region) or "")
        anchor = sky.get("anchor") if isinstance(sky.get("anchor"), Mapping) else None
        if anchor is None:
            anchor = timeline.anchored(seed=seed, region=region, climate=climate, calendar=calendar, minute=since,
                                        climates=climates)
        checkpoint = sky.get("checkpoint") if isinstance(sky.get("checkpoint"), Mapping) else None
        start = checkpoint if checkpoint is not None and int(checkpoint.get("start") or 0) <= minute else anchor
        skies[region] = {"anchor": dict(anchor),  # in JSONB's key order, as a stored campaign reads back
                         "checkpoint": timeline.point_at(start, minute, seed=seed, region=region, climate=climate,
                                                         calendar=calendar, climates=climates),
                         "climate_profile_id": climate}
    return {region: skies[region] for region in sorted(skies, key=lambda key: (len(key.encode()), key.encode()))}


def calendar_for_environment(absolute_minutes: int, calendar: Any) -> dict[str, Any]:
    """The clock's year and day, and the world's own calendar kept as it was (weather-and-seasons.md, 2.7)."""
    from app.apps.rpg.rules.environment.calendar import CALENDAR_KEYS

    calendar = dict(calendar) if isinstance(calendar, Mapping) else {}
    derived = derive_calendar_state(absolute_minutes, calendar)
    own = {key: calendar[key] for key in CALENDAR_KEYS if key in calendar and key != "days_per_year"}
    return {"year": derived["year"], "day_of_year": derived["day_of_year"], "days_per_year": derived["days_per_year"],
            **own}


def _coerce_int(value: Any, fallback: int) -> int:
    if isinstance(value, bool) or value is None:
        return fallback
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    return fallback


__all__ = ["DEFAULT_TURN_MINUTES", "advance_environment_time", "checkpointed"]
