"""How far and how fast word goes (news-and-reputation.md, section 4; Q-412, Q-430). Pure.

A **settlement** is the unit ``land.settlement`` names (a town with the buildings it hosts, or one cyber district); a
place in none is its own. The graph is the travel graph's edges (``travel_graph_for_state``: one per route each way it
runs, one-way routes honoured, exact minutes), open when the one road check (``travel_graph.road_open``, every way a
route carries and never the hero's permits) finds it open, its row's ``status`` isn't closed, and neither end is under
siege (``war.blockaded``). ``arrival_days`` answers, for every settlement, the days word takes from an origin: 0 within
it, else the quickest open path's days (at least 1), divided by the world's means of word where it covers both. No open
path, no arrival, unless ``messengers`` (the law's notice, family's news: ``NO_ROUTE_DAYS``). A transmission's arrivals
are worked out once, when it starts, and stored (Q-409).
"""
from __future__ import annotations

import heapq
import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

MINUTES_PER_DAY = 1440
NO_ROUTE_DAYS = 3  # the law's and family's messengers where no open path joins two places (Q-430)
REACH = {1: 0, 2: 2, 3: 5, 4: 10, 5: 30}  # a transmission's weight: how many days of travel it goes (Q-412)
ALL_WAYS = frozenset({"road", "track", "water", "air"})  # every way a route can carry: word takes them all
# The means of word by era (section 12), first values; a world may set its own (``means_of_word`` in its model).
ERA_MEANS: dict[str, dict[str, Any]] = {
    "industrial": {"divisor": 2, "coverage": "all", "bypass": False},  # the telegraph's lines
    "modern": {"divisor": 10, "coverage": "all", "bypass": True},  # a world-wide feed
    "future": {"divisor": 10, "coverage": "all", "bypass": True},
}


def world_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def settlement_of(world: Mapping[str, Any], place: str) -> str:
    """The settlement ``place`` is in ("" for a place in none), as crime and the brokers read it."""
    from app.apps.rpg.rules.crime.law import settlement_of as _settlement

    return _settlement(world, place) if place else ""


def unit(world: Mapping[str, Any], place: str) -> str:
    """A place's settlement, or the place itself when it is in none."""
    return settlement_of(world, place) or place


def settlements(world: Mapping[str, Any]) -> list[str]:
    """Every settlement of the world, by id."""
    return sorted({settlement_of(world, place) for place in _d(world.get("locations"))} - {""})


def places_of(world: Mapping[str, Any], settlement: str) -> list[str]:
    """A settlement's places: those whose settlement it is, and itself."""
    return sorted({place for place in _d(world.get("locations")) if settlement_of(world, place) == settlement}
                  | ({settlement} if settlement in _d(world.get("locations")) else set()))


def means_of_word(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world's means of word: its own (``world_model.means_of_word``, or its words' ``means``, section 12; every
    settlement when it names no coverage), else its era's; {} for none."""
    world = world_of(simulation)
    written = _d(world.get("word_words"))
    if world.get("means_of_word") is not None or written.get("means") is not None:
        own = _d(world.get("means_of_word")) or _d(written.get("means"))
        return {"coverage": "all", "divisor": 1, **own}
    from app.apps.rpg.rules.eras import era_of

    return dict(ERA_MEANS.get(era_of(world), {}))


def _covers(means: Mapping[str, Any], settlement: str) -> bool:
    coverage = means.get("coverage")
    return coverage == "all" or settlement in {_s(item) for item in _l(coverage)}


def _divided(days: int, divisor: int) -> int:
    return max(1, math.ceil(days / max(1, divisor))) if days > 0 else 0


@dataclass(frozen=True)
class _Edge:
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


def route_edges(world: Mapping[str, Any]) -> list[_Edge]:
    """Every route of the world as edges, one each way it runs (a one-way route one way only), parallel routes kept
    apart, with the route's id, minutes, ways and permits."""
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of
    from app.apps.rpg.rules.ways import minutes_of, one_way, requires_of, ways_of

    locations = _d(world.get("locations"))
    out = []
    for route in _l(world.get("routes")):
        route = _d(route)
        origin, target = _s(route.get("from")), _s(route.get("to"))
        if origin not in locations or target not in locations or origin == target:
            continue
        common = {"route_id": route_id_of(route), "minutes": minutes_of(route), "ways": tuple(ways_of(route)),
                  "requires": tuple(requires_of(route)),
                  "required_flags": tuple(_s(flag) for flag in _l(route.get("required_flags")) if _s(flag)),
                  "blocked_by_flags": tuple(_s(flag) for flag in _l(route.get("blocked_by_flags")) if _s(flag)),
                  "closed_in": tuple(_s(season) for season in _l(route.get("closed_in")) if _s(season))}
        for start, end in ((origin, target),) if one_way(route) else ((origin, target), (target, origin)):
            out.append(_Edge(from_location=start, to_location=end, **common))
    return out


def _edges(simulation: Mapping[str, Any], minute: int | None, *, ways: frozenset[str] = ALL_WAYS,
           seasons: bool = True) -> dict[str, list[tuple[int, str]]]:
    from app.apps.rpg.rules.economy.routes import CLOSED
    from app.apps.rpg.rules.places.standing import eased, eased_roads
    from app.apps.rpg.rules.ways import road_open

    world = world_of(simulation)
    status = {}
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of

    for row in _l(world.get("routes")):
        status[route_id_of(_d(row))] = _s(_d(row).get("status")).casefold()
    besieged, mended = _besieged(simulation), eased_roads(simulation, None if minute is None else minute // (24 * 60))
    out: dict[str, list[tuple[int, str]]] = {}
    for edge in route_edges(world):
        if status.get(edge.route_id, "") in CLOSED:
            continue
        if {edge.from_location, edge.to_location, unit(world, edge.from_location),
                unit(world, edge.to_location)} & besieged:
            continue
        if road_open(edge, simulation, minute, ways=ways, seasons=seasons, access=False):
            continue
        minutes = max(1, edge.minutes)
        out.setdefault(edge.from_location, []).append((eased(minutes) if edge.route_id in mended else minutes,
                                                       edge.to_location))
    return out


def _besieged(simulation: Mapping[str, Any]) -> set[str]:
    try:
        from app.apps.rpg.rules.politics.war import blockaded

        return blockaded(simulation)
    except Exception:  # noqa: BLE001 - a campaign without politics has no sieges
        return set()


def _minutes_from(simulation: Mapping[str, Any], sources: set[str], minute: int | None, *,
                  ways: frozenset[str] = ALL_WAYS, seasons: bool = True) -> dict[str, int]:
    edges = _edges(simulation, minute, ways=ways, seasons=seasons)
    best: dict[str, int] = {}
    queue = [(0, place) for place in sorted(sources)]
    heapq.heapify(queue)
    while queue:
        minutes, here = heapq.heappop(queue)
        if here in best:
            continue
        best[here] = minutes
        for cost, nxt in sorted(edges.get(here, ())):
            if nxt not in best:
                heapq.heappush(queue, (minutes + cost, nxt))
    return best


def on_foot(simulation: Mapping[str, Any], sources: set[str], minute: int | None, *, seasons: bool = True
            ) -> dict[str, int]:
    """The minutes to every place somebody can walk to from ``sources`` by the roads open at ``minute``."""
    from app.apps.rpg.rules.ways import WALKING

    return _minutes_from(simulation, sources, minute, ways=WALKING, seasons=seasons)


def arrival_days(simulation: Mapping[str, Any], origin: str, minute: int | None = None, *,
                 messengers: bool = False) -> dict[str, int]:
    """For every settlement word reaches from ``origin`` (a place, or a settlement starting from all its places), the
    days it takes: 0 within the origin's settlement, else the quickest open path's (at least 1), then the means of
    word's divisor where it covers both (and 1 day where it bypasses routes and no path joins them). With
    ``messengers``, ``NO_ROUTE_DAYS`` to a settlement no open path joins."""
    if not origin:
        return {}  # a word held where no settlement was reachable: no place to start from
    world = world_of(simulation)
    home = unit(world, origin)
    sources = set(places_of(world, home)) | {origin}
    reached = _minutes_from(simulation, sources, minute)
    best: dict[str, int] = {}
    for place, minutes in reached.items():
        target = settlement_of(world, place)
        if target and (target not in best or minutes < best[target]):
            best[target] = minutes
    days = {target: (0 if target == home else max(1, math.ceil(minutes / MINUTES_PER_DAY)))
            for target, minutes in best.items()}
    if home in settlements(world):
        days[home] = 0
    means = means_of_word(simulation)
    if means and _covers(means, home):
        divisor = int(means.get("divisor") or 1)
        for target in list(days):
            if target != home and _covers(means, target):
                days[target] = _divided(days[target], divisor)
        if means.get("bypass") is True:
            for target in settlements(world):
                if target not in days and _covers(means, target):
                    days[target] = 1
    if messengers:
        for target in settlements(world):
            days.setdefault(target, NO_ROUTE_DAYS)
    return {target: days[target] for target in sorted(days)}


def days_to(simulation: Mapping[str, Any], origin: str, place: str, minute: int | None = None, *,
            messengers: bool = True) -> int:
    """The days word takes from ``origin`` to ``place`` (a settlement, or a place in none): 0 within one settlement;
    a settlement's from ``arrival_days``; a place in none by the quickest open path to that place itself (at least 1).
    Where no open path joins them, ``NO_ROUTE_DAYS`` with ``messengers``, else -1."""
    world = world_of(simulation)
    target, home = unit(world, place), unit(world, origin)
    if target == home:
        return 0
    if target in settlements(world):
        days = arrival_days(simulation, origin, minute, messengers=messengers)
        return days.get(target, NO_ROUTE_DAYS if messengers else -1)
    reached = _minutes_from(simulation, set(places_of(world, home)) | {origin}, minute)
    if place not in reached:
        return NO_ROUTE_DAYS if messengers else -1
    days = max(1, math.ceil(reached[place] / MINUTES_PER_DAY))
    means = means_of_word(simulation)  # as arrival_days divides, so both directions agree
    if means and _covers(means, home) and _covers(means, target):
        days = _divided(days, int(means.get("divisor") or 1))
    return days


def nearest_settlement(simulation: Mapping[str, Any], place: str, minute: int | None = None) -> tuple[str, int]:
    """The settlement nearest ``place`` by open path, and its days (0 when the place is in one); ("", 0) for none."""
    world = world_of(simulation)
    own = settlement_of(world, place)
    if own:
        return own, 0
    days = arrival_days(simulation, place, minute)
    if not days:
        return "", 0
    target = min(days, key=lambda key: (days[key], key))
    return target, max(1, days[target])


def reach_of(weight: int) -> int:
    return REACH[max(1, min(5, int(weight)))]


def transmission(simulation: Mapping[str, Any], *, kind: str, origin: str, day: int, weight: int, named: bool,
                 start_band: str, teller: str = "world", minute: int | None = None, crier: bool = False,
                 only: Mapping[str, int] | None = None) -> dict[str, Any]:
    """One occasion of telling (section 4), its arrivals worked out now and stored: each settlement within its weight's
    reach, on ``day`` plus the days (a crier's halved, its bands read from the days before the halving). ``only``
    limits it to where a word already arrived by then (a denial: never anywhere new)."""
    weight = max(1, min(5, int(weight)))
    limit = reach_of(weight)
    reach: dict[str, int] = {}
    distance: dict[str, int] = {}
    for target, days in arrival_days(simulation, origin, minute).items():
        if days > limit:
            continue
        arrive = day + (_divided(days, 2) if crier else days)
        if only is not None and (target not in only or only[target] > arrive):
            continue
        reach[target] = arrive
        distance[target] = days
    return {"kind": kind, "origin": origin, "day": day, "weight": weight, "named": bool(named),
            "start_band": start_band, "teller": teller, "reach": reach, "days": distance}


__all__ = ["ALL_WAYS", "ERA_MEANS", "MINUTES_PER_DAY", "NO_ROUTE_DAYS", "REACH", "arrival_days", "means_of_word",
           "nearest_settlement", "on_foot", "places_of", "reach_of", "route_edges", "settlement_of", "settlements", "transmission", "unit",
           "world_of"]
