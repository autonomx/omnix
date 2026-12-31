"""Each region's weather as one continuous timeline (docs/rpg/design/weather-and-seasons.md, 2.2). Pure.

A region's sky is a sequence of fronts from an **anchor**. A point on it is one front: its index, condition,
intensity, start and end minutes, and the weather memory at its start. Front n + 1 follows from front n alone: it
is drawn (``fronts.generate_weather_event``, seeded by the environment seed, the region, the climate,
n and its start minute) after the memory has taken front n whole. The memory moves once per front, never per turn,
so the timeline is the same however the clock was advanced.

A stored **checkpoint** is a cache of the timeline: the point running at a commit's minute. It only shortens the
walk to a later minute, never changes what is found, so the weather at a minute depends on the anchor and the
minute alone (the invariant). Reads never store anything; ``environment_time.advance_environment_time`` stores the
checkpoints at a commit.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.seasons import calendar_figures
from app.apps.rpg.rules.environment.memory import advance_environment_memory, normalize_recent_conditions
from app.apps.rpg.rules.environment.fronts import generate_weather_event
from app.caching.bounded_cache import bounded_lru_cache

Point = dict[str, Any]
Climates = Mapping[str, Any] | None  # a world's own climates (weather-and-seasons.md, 2.7), by id

POINT_KEYS = ("index", "condition", "intensity", "start", "end", "memory")


class BeforeAnchor(ValueError):
    """A minute before a timeline's anchor: outside the timeline (2.1)."""


def point(*, index: int, condition: str, intensity: str, start: int, end: int, memory: Mapping[str, Any]) -> Point:
    """A point as stored (``environment.skies.<region>.anchor`` / ``checkpoint``)."""
    return {"index": int(index), "condition": str(condition), "intensity": str(intensity), "start": int(start),
            "end": max(int(start) + 10, int(end)), "memory": normalize_recent_conditions(dict(memory))}


def draw(*, seed: int, region: str, climate: str, calendar: Mapping[str, Any] | None, start: int, index: int,
         memory: Mapping[str, Any] | None, condition: str | None = None, climates: Climates = None) -> Point:
    """The front that starts at ``start`` as the ``index``-th of the region's timeline; ``condition`` an author's."""
    return _drawn(seed=seed, region=region, climate=climate, calendar=calendar, start=start, index=index,
                  memory=normalize_recent_conditions(dict(memory or {})), condition=condition, climates=climates)


def _drawn(*, seed: int, region: str, climate: str, calendar: Mapping[str, Any] | None, start: int, index: int,
           memory: dict[str, int], condition: str | None = None, climates: Climates = None) -> Point:
    """``draw`` from a memory already normalized (the walk's own), without copying it again."""
    event = generate_weather_event(environment_seed=int(seed), region_id=region, climate_profile_id=climate,
                                   absolute_minutes=int(start), calendar=dict(calendar or {}),
                                   recent_conditions=memory, sequence=int(index), condition_override=condition,
                                   climates=dict(climates) if climates else None)
    return {"index": int(index), "condition": str(event["condition"]), "intensity": str(event["intensity"]),
            "start": int(start), "end": max(int(start) + 10, int(start) + int(event["remaining_minutes"])),
            "memory": memory}


def anchored(*, seed: int, region: str, climate: str, calendar: Mapping[str, Any] | None, minute: int,
             condition: str | None = None, memory: Mapping[str, Any] | None = None, climates: Climates = None) -> Point:
    """A region's anchor at ``minute``: front 0, drawn there (an author's opening ``condition`` kept)."""
    return draw(seed=seed, region=region, climate=climate, calendar=calendar, start=minute, index=0,
                memory=memory, condition=condition, climates=climates)


def following(current: Mapping[str, Any], *, seed: int, region: str, climate: str,
              calendar: Mapping[str, Any] | None, climates: Climates = None) -> Point:
    """The front after ``current``: drawn at its end, from the memory after it, whole."""
    memory = advance_environment_memory(dict(current["memory"]), condition=str(current["condition"]),
                                        elapsed_minutes=int(current["end"]) - int(current["start"]))
    return _drawn(seed=seed, region=region, climate=climate, calendar=calendar, start=int(current["end"]),
                  index=int(current["index"]) + 1, memory=memory, climates=climates)


def _key(start: Mapping[str, Any], seed: int, region: str, climate: str, calendar: Mapping[str, Any] | None,
         climates: Climates = None) -> tuple:
    memory = tuple(sorted(normalize_recent_conditions(dict(start["memory"])).items()))
    figures = calendar_figures(calendar)  # the year's shape decides the season, so the walk
    own = json.dumps(climates[climate], sort_keys=True) if climates and climate in climates else ""
    return (int(seed), region, climate, figures["days_per_year"], tuple(figures["season_days"]), figures["opening_day"],
            int(start["index"]), str(start["condition"]), str(start["intensity"]), int(start["start"]),
            int(start["end"]), memory, own)


@bounded_lru_cache(max_entries=256, ttl_seconds=3600.0)
def _walk(key: tuple[Any, ...]) -> list[Point]:
    """The fronts walked so far from the start ``key`` names, for ``point_at`` to walk on; never handed out. A walk
    forgotten is walked again to the same fronts."""
    index, condition, intensity, start, end, memory = key[6:12]
    return [point(index=index, condition=condition, intensity=intensity, start=start, end=end, memory=dict(memory))]


def point_at(start: Mapping[str, Any], minute: int, *, seed: int, region: str, climate: str,
             calendar: Mapping[str, Any] | None, climates: Climates = None) -> Point:
    """The front running at ``minute`` on the timeline through ``start`` (an anchor or a checkpoint at or before it).
    Pure: the same start and minute always give the same front. A minute before ``start`` is ``BeforeAnchor``."""
    minute = int(minute)
    if minute < int(start["start"]):
        raise BeforeAnchor(f"minute {minute} is before {region}'s point at {start['start']}")
    walked = _walk(_key(start, seed, region, climate, calendar, climates))
    while int(walked[-1]["end"]) <= minute:
        walked.append(following(walked[-1], seed=seed, region=region, climate=climate, calendar=calendar,
                                climates=climates))
    low, high = 0, len(walked) - 1  # the front whose span holds the minute
    while low < high:
        middle = (low + high + 1) // 2
        if int(walked[middle]["start"]) <= minute:
            low = middle
        else:
            high = middle - 1
    found = walked[low]
    return point(**{name: found[name] for name in POINT_KEYS})


def memory_at(current: Mapping[str, Any], minute: int) -> dict[str, int]:
    """The memory at ``minute`` inside ``current``: its start's, moved on by the front's minutes so far."""
    elapsed = max(0, min(int(minute), int(current["end"])) - int(current["start"]))
    return advance_environment_memory(dict(current["memory"]), condition=str(current["condition"]),
                                      elapsed_minutes=elapsed)


def fronts_between(start: Mapping[str, Any], first: int, last: int, *, seed: int, region: str, climate: str,
                   calendar: Mapping[str, Any] | None, climates: Climates = None) -> list[Point]:
    """Every front that runs during ``first`` to ``last`` (a journey's span, a forecast's look ahead)."""
    found = [point_at(start, first, seed=seed, region=region, climate=climate, calendar=calendar, climates=climates)]
    while int(found[-1]["end"]) <= int(last):
        found.append(point_at(start, int(found[-1]["end"]), seed=seed, region=region, climate=climate,
                              calendar=calendar, climates=climates))
    return found


def clear_walks() -> None:
    """Forget the memo (tests measuring a cold walk)."""
    _walk.cache_clear()


__all__ = ["BeforeAnchor", "POINT_KEYS", "Point", "anchored", "clear_walks", "draw", "following", "fronts_between",
           "memory_at", "point", "point_at"]
