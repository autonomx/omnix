"""Routes by way, and the one time of an edge (docs/rpg/design/travel-modes.md, sections 3 and 5).

A route is travelled by one or more **ways**: ``road`` and ``track`` (walked, ridden, driven where the means can),
``water``, ``rail`` and ``air`` (taken only by a line). A route that names none is a road (Q-329), so every world
plays as it did. Its ``travel_time`` is its time on foot (night-inclusive), or, for a route with no walkable way, its
time at pace ×1.0 of the line that takes it.

**One formula** gives an edge's minutes, used alike by the search, the cards' estimates, the journey and a line's
legs (section 5):

    edge_minutes = max(1, half_up(route_minutes × pace_setting × weather × means_k, 100 × 100 × K))

``pace_setting`` is the campaign's time pace for own means only (a line ignores it); ``weather`` is the weather lane's
road effect at the minute the means sets out on the edge, under the edge's sky, counting the ground and the going only
where the way lets them (road and track both, water and air the going, rail neither); ``means_k`` is the party's or
the line's pace in thousandths. Rounded once. Pure: it reads the campaign and returns numbers.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

K = 1000  # shares in thousandths
WAYS = ("road", "track", "water", "rail", "air")
WALKABLE = ("road", "track")
LINE_ONLY = ("water", "rail", "air")
_GROUND_WAYS = frozenset({"road", "track"})
_GOING_WAYS = frozenset({"road", "track", "water", "air"})
DEFAULT_ROAD_MINUTES = 30  # a road the world gives no time for
TRACK_K = 1350  # a ride's pace on a track: ×1.35 of its road pace, never slower than walking would make it (section 3)
_TIME = re.compile(r"(\d+)\s*(minute|hour|day)")


def half_up(numerator: int, denominator: int) -> int:
    """``numerator / denominator`` rounded half up (both whole, the denominator positive)."""
    return (2 * int(numerator) + int(denominator)) // (2 * int(denominator))


def ways_of(route: Mapping[str, Any]) -> tuple[str, ...]:
    """The ways a route is travelled by, in the engine's order; a route that names none is a road."""
    named = {_s(way).casefold() for way in _l(_d(route).get("ways"))}
    found = tuple(way for way in WAYS if way in named)
    return found or ("road",)


def walkable(route: Mapping[str, Any]) -> bool:
    return any(way in WALKABLE for way in ways_of(route))


def walking_way(route: Mapping[str, Any]) -> str:
    """The way one walks or rides a route by: its road, else its track; "" when it has neither."""
    return next((way for way in WALKABLE if way in ways_of(route)), "")


def minutes_of(route: Mapping[str, Any]) -> int:
    """A route's own minutes, from the world's ``travel_time`` ("20 minutes", "4 hours", "2 days"), else
    ``DEFAULT_ROAD_MINUTES``."""
    match = _TIME.search(_s(_d(route).get("travel_time")).lower())
    if match:
        return int(match.group(1)) * {"minute": 1, "hour": 60, "day": 1440}[match.group(2)]
    return DEFAULT_ROAD_MINUTES


def one_way(route: Mapping[str, Any]) -> bool:
    """Whether a route runs only from its ``from`` to its ``to`` (a current, a chute); by default both ways."""
    return _d(route).get("one_way") is True


def requires_of(route: Mapping[str, Any]) -> tuple[str, ...]:
    """The permits or other access a route needs to be taken (phase 3); none by default."""
    return tuple(sorted({_s(need) for need in _l(_d(route).get("requires")) if _s(need)}))


def track_pace(pace_k: int) -> int:
    """A ride's pace on a track (section 3): ``min(pace × 1.35, max(pace, 1.0))``, in thousandths. The track's own
    time is already its time on foot, so it takes away a ride's advantage over walking and nothing more."""
    return min(half_up(int(pace_k) * TRACK_K, K), max(int(pace_k), K))


INDOOR_KINDS = frozenset({"building", "interior", "venue", "room"})  # ``survival.BUILDINGS``


def indoors(world_model: Mapping[str, Any], location_id: str) -> bool:
    """Whether a place is a building or a site's room below its entrance (section 5): rides stay out of it, waiting at
    the door."""
    place = _d(_d(world_model.get("locations")).get(location_id))
    return _s(_d(place.get("land")).get("kind")) in INDOOR_KINDS or bool(_s(place.get("site_id")))


def edge_minutes(simulation: Mapping[str, Any], route: Mapping[str, Any], destination: str, minute: int, *,
                 way: str = "", means_k: int = K, own: bool = True,
                 protects: frozenset[str] = frozenset()) -> tuple[int, Any]:
    """An edge's minutes by the one formula, and the weather's road effect that counted (for the narrator's line):
    ``route`` set out on toward ``destination`` at ``minute``, by ``way`` (the route's walking way when "").
    ``protects`` is the party's footing (section 5); ``own`` False for a line (the time pace not applied)."""
    from app.apps.rpg.rules import weather
    from app.apps.rpg.rules.settings import amount

    way = way or walking_way(route) or ways_of(route)[0]
    base = minutes_of(route)
    pace = amount(simulation, "time_pace") if own else 100
    reading = weather.at(simulation, weather.Under(place=destination,
                                                   region=weather.road_region(simulation, route, destination)), minute)
    effect = weather.road(simulation, reading, protects, ground_counts=way in _GROUND_WAYS,
                          going_counts=way in _GOING_WAYS)
    if base <= 0:
        return 0, effect
    return max(1, half_up(base * pace * effect.amount * int(means_k), 100 * 100 * K)), effect


def walking_minutes_between(world_model: Mapping[str, Any], origin: str, target: str) -> int:
    """The fewest minutes on foot by the world's walkable routes from ``origin`` to ``target`` (either may be a spot on
    a road, its share of the road counted), each route at its own time; -1 when no such way joins them. Ways only:
    seasons, permits and the weather are left out (a ride's recovery is reckoned so: phase 3)."""
    import heapq

    from app.apps.rpg.foundation.core.wayside_spots import route_id_of, wayside_spot

    near: dict[str, list[tuple[int, str]]] = {}
    by_ends: dict[frozenset[str], int] = {}
    by_route: dict[str, int] = {}
    for route in map(_d, _l(world_model.get("routes"))):
        if not walkable(route):
            continue
        ends, minutes = (_s(route.get("from")), _s(route.get("to"))), minutes_of(route)
        near.setdefault(ends[0], []).append((minutes, ends[1]))
        near.setdefault(ends[1], []).append((minutes, ends[0]))
        key = frozenset(ends)
        by_ends[key] = min(by_ends.get(key, minutes), minutes)
        by_route[route_id_of(route)] = minutes

    def starts(place: str) -> list[tuple[int, str]]:
        spot = wayside_spot(place)
        if spot is None:
            return [(0, place)]
        whole = by_route.get(spot.route) or by_ends.get(frozenset(spot.ends), DEFAULT_ROAD_MINUTES)  # its own road
        return [(round(whole * spot.along), spot.ends[0]), (round(whole * (1 - spot.along)), spot.ends[1])]

    if origin == target:
        return 0
    goals = {place: extra for extra, place in starts(target)}
    best = -1
    queue = list(starts(origin))
    heapq.heapify(queue)
    seen: dict[str, int] = {}
    while queue:
        minutes, place = heapq.heappop(queue)
        if place in seen:
            continue
        seen[place] = minutes
        if place in goals:
            total = minutes + goals[place]
            best = total if best < 0 else min(best, total)
        for step, there in near.get(place, ()):
            if there not in seen:
                heapq.heappush(queue, (minutes + step, there))
    return best


__all__ = ["DEFAULT_ROAD_MINUTES", "INDOOR_KINDS", "K", "LINE_ONLY", "TRACK_K", "WALKABLE", "WAYS", "edge_minutes", "half_up", "indoors",
           "minutes_of", "one_way", "requires_of", "track_pace", "walkable", "walking_minutes_between", "walking_way", "ways_of"]
