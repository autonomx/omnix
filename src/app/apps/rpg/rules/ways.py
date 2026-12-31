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

import heapq
import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from dataclasses import dataclass
from app.apps.rpg.foundation.core.wayside_spots import route_id_of, wayside_spot
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import weather
from app.apps.rpg.rules.nature import roads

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
                 way: str = "", means_k: int = K, own: bool = True, protects: frozenset[str] = frozenset(),
                 events: str = "truth", crossing: bool = False) -> tuple[int, Any]:
    """An edge's minutes by the one formula, and the weather's road effect that counted (for the narrator's line):
    ``route`` set out on toward ``destination`` at ``minute``, by ``way`` (the route's walking way when "").
    ``protects`` is the party's footing (section 5); ``own`` False for a line (the time pace not applied). A road a
    flood or a fire has left slow takes twice its time, as does ``crossing`` one that is closed (living-nature.md, 4.3
    and 4.4); ``events`` as in ``road_open``."""
    from app.apps.rpg.rules.economy.standing import eased, eased_roads
    from app.apps.rpg.rules.settings import amount

    way = way or walking_way(route) or ways_of(route)[0]
    mended = way in WALKABLE and route_id_of(route) in eased_roads(simulation, minute // (24 * 60))
    base = eased(minutes_of(route)) if mended and minutes_of(route) > 0 else minutes_of(route)
    pace = amount(simulation, "time_pace") if own else 100
    reading = weather.at(simulation, weather.Under(place=destination,
                                                   region=weather.road_region(simulation, route, destination)), minute)
    effect = weather.road(simulation, reading, protects, ground_counts=way in _GROUND_WAYS,
                          going_counts=way in _GOING_WAYS, eased=mended)
    if base <= 0:
        return 0, effect
    if crossing or _slow(simulation, route_id_of(route), way, minute, events):
        base *= 2
    return max(1, half_up(base * pace * effect.amount * int(means_k), 100 * 100 * K)), effect


def _slow(simulation: Mapping[str, Any], route_id: str, way: str, minute: int, events: str) -> bool:
    return way in roads.GROUND_WAYS and route_id in roads.slow(simulation, minute, events=events)


def walking_minutes_between(world_model: Mapping[str, Any], origin: str, target: str) -> int:
    """The fewest minutes on foot by the world's walkable routes from ``origin`` to ``target`` (either may be a spot on
    a road, its share of the road counted), each route at its own time; -1 when no such way joins them. Ways only:
    seasons, permits and the weather are left out (a ride's recovery is reckoned so: phase 3)."""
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



def _environment(state: Mapping[str, Any]) -> Mapping[str, Any]:
    environment = _sections.environment_of(state) if isinstance(state, Mapping) else None
    return environment if isinstance(environment, Mapping) else {}


def _calendar(state: Mapping[str, Any]) -> dict[str, Any]:
    calendar = _environment(state).get("calendar")
    return dict(calendar) if isinstance(calendar, Mapping) else {}


def _minute(state: Mapping[str, Any], minute: int | None) -> int:
    if minute is not None:
        return int(minute)
    clock = _environment(state).get("absolute_minutes")
    return clock if isinstance(clock, int) and not isinstance(clock, bool) else 0



# -- the one road check (weather-and-seasons.md, 2.9; travel-modes.md, section 5) --------------------------------


def state_flags(state: Mapping[str, Any]) -> set[str]:
    """The world's flags a route's ``required_flags`` and ``blocked_by_flags`` read."""
    flags: set[str] = set()
    raw_flags = state.get("flags")
    if isinstance(raw_flags, Mapping):
        flags.update(str(k) for k, v in raw_flags.items() if v)
    elif isinstance(raw_flags, list):
        flags.update(str(v) for v in raw_flags)

    world_flags = state.get("world_flags")
    if isinstance(world_flags, Mapping):
        flags.update(str(k) for k, v in world_flags.items() if v)
    elif isinstance(world_flags, list):
        flags.update(str(v) for v in world_flags)

    return flags


BARRED = "barred"
CLOSED_BY = "closed_by:"  # by a flood or a wildfire, before its event's id (living-nature.md, 4.3)
WARDED = "warded:"  # by a ward the hero can't pass, before its id
NO_WAY = "no_way"  # the means cannot take any of the route's ways (travel-modes.md, section 5)
REQUIRES = "requires:"  # the route needs a permit or access the hero does not hold (section 3, phase 3)
WALKING = frozenset({"road", "track"})


def road_open(edge: Any, state: Mapping[str, Any], minute: int | None = None, *, seasons: bool = True,
              ways: frozenset[str] = WALKING, access: bool = True, events: str = "truth") -> str:
    """The one road check (weather-and-seasons.md, 2.9; travel-modes.md, section 5): "" when ``edge`` is open at
    ``minute`` (the clock's when None) to a means that takes ``ways`` (walking's by default), else why: ``barred`` by
    the world's flags, ``no_way`` when the means takes none of the route's ways, ``requires:<what>`` when the route
    needs access the hero does not hold, ``warded:<id>`` where a ward keeps them out, ``closed_by:<event>`` while a flood
    or a wildfire has it, or ``closed:<season>`` in a season the road names in ``closed_in``
    (``seasons`` False leaves seasons and events out, to find the way a closure blocks; ``access`` False leaves out what
    the hero holds, to find the permit a road needs). ``events`` says whose word is taken for a flood or a fire: the
    ``truth`` for whoever sets out on the road at that minute, what the hero has ``known`` for a planner or a teller,
    "" to leave them out. Weather never closes a road; the
    setting does not change this. Nothing else decides whether an edge can be taken."""
    flags = state_flags(state)
    if any(flag not in flags for flag in edge.required_flags) or any(flag in flags for flag in edge.blocked_by_flags):
        return BARRED
    if not set(edge.ways) & set(ways):
        return NO_WAY
    if edge.requires and access:
        held = flags | held_access(state)
        missing = next((need for need in edge.requires if need not in held), "")
        if missing:
            return REQUIRES + missing
    if access:
        from app.apps.rpg.rules.powers.wards import bar  # a ward across the way in (powers.md, section 10)

        ward = bar(state, edge.to_location, edge.from_location, minute)
        if ward is not None:
            return WARDED + ward.ward_id
    if seasons and events:
        by = _event_on(edge, state, ways, minute, events)
        if by:
            return CLOSED_BY + by
    if seasons and edge.closed_in:
        from app.apps.rpg.foundation.core.seasons import season_on

        season = season_on(_minute(state, minute) // 1440, _calendar(state))
        if season in edge.closed_in:
            return f"closed:{season}"
    return ""


def _event_on(edge: Any, state: Mapping[str, Any], ways: frozenset[str], minute: int | None, events: str) -> str:
    """The flood or wildfire that has a road, where every way the means could take it by is over the ground."""
    if not (set(edge.ways) & set(ways)) <= roads.GROUND_WAYS or not edge.route_id:
        return ""
    return roads.closed(state, _minute(state, minute), events=events).get(edge.route_id, "")


def by_the_clock(state: Mapping[str, Any], minute: int | None = None) -> tuple[frozenset[str], str]:
    """What ``road_open`` reads that changes with the clock and no write: the roads a flood or a wildfire has at
    ``minute``, and the season then."""
    from app.apps.rpg.foundation.core.seasons import season_on

    now = _minute(state, minute)
    return frozenset(roads.closed(state, now)), season_on(now // 1440, _calendar(state))


LICENCE_PREFIX = "forbidden_power:"  # leave to use a power the law forbids (rules/crime/forbidden.py): it opens no road


def held_access(state: Mapping[str, Any]) -> set[str]:
    """The permits and other access the hero holds (travel-modes.md, phase 3): each carried item's ``permit``."""
    player = _sections.player_state_of(state) if isinstance(state, Mapping) else None
    inventory = _sections.inventory_state_of(player) if isinstance(player, Mapping) else None
    items = inventory.get("items") if isinstance(inventory, Mapping) else None
    held = {str(row.get("permit")) for row in items or () if isinstance(row, Mapping) and row.get("permit")}
    return {permit for permit in held if not permit.startswith(LICENCE_PREFIX)}


@dataclass(frozen=True)
class Edge:
    """A route one way, as the travel graph builds it (``world/travel_graph.travel_graph_for_state``): what the one road
    check reads, its route's id and its exact minutes."""

    from_location: str
    to_location: str
    route_id: str
    minutes: int
    ways: tuple[str, ...]
    requires: tuple[str, ...]
    required_flags: tuple[str, ...]
    blocked_by_flags: tuple[str, ...]
    closed_in: tuple[str, ...]


def route_edges(world: Mapping[str, Any]) -> list[Edge]:
    """Every route of the world as edges, one each way it runs (a one-way route one way only), parallel routes kept
    apart, with the route's id, minutes, ways and permits."""
    locations = _d(world.get("locations"))
    out = []
    for route in _l(world.get("routes")):
        route = _d(route)
        origin, target = _s(route.get("from")), _s(route.get("to"))
        if origin not in locations or target not in locations or origin == target:
            continue
        common: dict[str, Any] = {
            "route_id": route_id_of(route), "minutes": minutes_of(route), "ways": tuple(ways_of(route)),
            "requires": tuple(requires_of(route)),
            "required_flags": tuple(_s(flag) for flag in _l(route.get("required_flags")) if _s(flag)),
            "blocked_by_flags": tuple(_s(flag) for flag in _l(route.get("blocked_by_flags")) if _s(flag)),
            "closed_in": tuple(_s(season) for season in _l(route.get("closed_in")) if _s(season))}
        for start, end in ((origin, target),) if one_way(route) else ((origin, target), (target, origin)):
            out.append(Edge(from_location=start, to_location=end, **common))
    return out


__all__ = ["BARRED", "CLOSED_BY", "DEFAULT_ROAD_MINUTES", "INDOOR_KINDS", "K", "LINE_ONLY", "NO_WAY",
           "REQUIRES", "TRACK_K", "WALKABLE", "WALKING", "WARDED", "WAYS", "Edge", "by_the_clock", "edge_minutes",
           "half_up", "held_access", "indoors", "minutes_of", "one_way", "requires_of", "road_open", "route_edges",
           "state_flags", "track_pace", "walkable", "walking_minutes_between", "walking_way", "ways_of"]
