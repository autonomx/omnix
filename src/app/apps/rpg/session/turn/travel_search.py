"""The quickest way: a search for the soonest arrival (docs/rpg/design/travel-modes.md, section 5; Q-332).

The search minimises the **projected arrival minute**, the elapsed time a card shows, camps included, not the minutes
on the move alone. Its state at a place is a **label**: the minutes since setting out and the hero's awake minutes on
reaching it. An edge from a label is timed by the one formula (``rules/ways.edge_minutes``) at the label's minute,
marched (``travel.marching_minutes``), and stepped by the walk's own stop-and-camp rule (a camp of ``NIGHT_MINUTES``
once awake ``CAMP_AFTER`` with more than ``LAST_PUSH`` of the edge left; meals add no time). A place keeps every label
no other beats on both minute and awake minutes, so the search is exact for that rule. Ties on the arrival go to fewer
awake minutes, then fewer edges, then the route ids in order, compared as a sequence.

What it leaves out: the body's own state (a spent body that camps early), supplies and fuel; those are checked by
the rules that ask first. Within a turn, edge times are memoised (``Memo``): the cards estimate every means and a
journey re-plans at each place. Pure: it reads the campaign and returns a way.
"""
from __future__ import annotations

import heapq
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.world.travel_graph import WALKING, TravelEdge, road_open

MOST_LABELS = 20000  # a guard: no world's map needs nearly this many


@dataclass
class Memo:
    """Edge times within one turn: (route id, destination, minute, way, means, footing, whose word) → (minutes, effect)."""
    times: dict[tuple[Any, ...], tuple[int, Any]] = field(default_factory=dict)


@dataclass(frozen=True)
class Means:
    """What the search moves: the ways every member can take, the pace on each way in thousandths (``pace_on``), and
    the party's footing (section 5). Walking alone by default."""
    ways: frozenset[str] = WALKING
    pace_on: Callable[[str], int] = staticmethod(lambda way: 1000)  # type: ignore[assignment]
    protects: frozenset[str] = frozenset()
    own: bool = True
    doors: frozenset[str] = frozenset()  # places rides stay out of: an edge to or from one is walked (section 5)
    on_foot: "Means | None" = None  # the party on foot, its rides waiting at the door

    def at(self, edge: TravelEdge) -> "Means":
        """The means on ``edge``: on foot into or out of a building or a site's room."""
        if self.doors and self.on_foot is not None and (edge.from_location in self.doors
                                                         or edge.to_location in self.doors):
            return self.on_foot
        return self


@dataclass(frozen=True)
class Found:
    """The soonest way: its edges in order (the first is the next road), the projected minutes to arrive, the awake
    minutes on arrival, and the edges' minutes (each by the one formula)."""
    edges: tuple[TravelEdge, ...]
    arrival: int
    awake: int
    minutes: tuple[int, ...]


def routes_by_id(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of

    found: dict[str, dict[str, Any]] = {}
    for route in _l(_d(_sections.world_model_of(simulation)).get("routes")):
        row = _d(route)
        if row:
            found.setdefault(route_id_of(row), row)
    return found


def project(march: int, awake: int, *, camps: bool) -> tuple[int, int]:
    """(elapsed minutes, awake minutes after) for ``march`` minutes of road from ``awake``, by the walk's rule
    (``travel.walk``): stops of at most four hours, a camp of a night once awake sixteen hours with more than four
    hours of road left. ``camps`` False (needs off): the road is only its time."""
    from app.apps.rpg.rules.rest import NIGHT_MINUTES
    from app.apps.rpg.session.turn.travel import CAMP_AFTER, LAST_PUSH, STOP

    if not camps:
        return march, awake + march
    elapsed, left = 0, march
    while left > 0:
        if awake >= CAMP_AFTER and left > LAST_PUSH:
            elapsed += NIGHT_MINUTES
            awake = 0
            continue
        step = min(STOP, left, *([max(60, CAMP_AFTER - awake)] if left > LAST_PUSH else []))
        elapsed += step
        awake += step
        left -= step
    return elapsed, awake


def edge_time(simulation: Mapping[str, Any], edge: TravelEdge, minute: int, means: Means, memo: Memo,
              routes: Mapping[str, Mapping[str, Any]], events: str = "known") -> tuple[int, Any]:
    """An edge's minutes by the one formula for ``means`` at ``minute``, memoised. A plan reckons with the roads the
    hero knows to be slow (``events``, living-nature.md 4.3)."""
    from app.apps.rpg.rules.ways import WALKABLE, edge_minutes

    means = means.at(edge)
    way = next((way for way in (*WALKABLE, *edge.ways) if way in edge.ways and way in means.ways), edge.ways[0])
    pace = means.pace_on(way)  # the means' pace on that way (a track's already in it, ``ways.track_pace``)
    key = (edge.route_id, edge.to_location, minute, way, pace, means.protects, means.own, events)
    if key not in memo.times:
        route = routes.get(edge.route_id) or {"travel_time": f"{edge.minutes} minutes"}
        memo.times[key] = edge_minutes(simulation, route, edge.to_location, minute, way=way, means_k=pace,
                                       own=means.own, protects=means.protects, events=events)
    return memo.times[key]


def soonest(graph: Any, simulation: Mapping[str, Any], starts: list[tuple[TravelEdge | None, str, int]],
            target: str, *, minute: int, awake: int, means: Means, memo: Memo | None = None,
            camps: bool = True, seasons: bool = True, events: str = "known",
            shut: Collection[str] | None = None) -> Found | None:
    """The soonest way to ``target`` from ``starts`` ((the edge a spot is on or None, the place it reaches, the
    share of that edge's march still to go in thousandths; a place is (None, place, 0))), setting out at ``minute``
    with ``awake`` minutes awake; ``None`` when no way is open.
    A flood or a wildfire closes only the roads the hero knows it closes (``events``; the truth for a driver who does);
    ``shut`` names them instead, for somebody who asks of the whole way once, as they set out.
    The road a spot stands on can be left by either end whatever has it (living-nature.md, 4.4)."""
    from app.apps.rpg.session.turn.travel import marching_minutes

    memo = memo if memo is not None else Memo()
    routes = routes_by_id(simulation)
    heap: list[tuple[Any, ...]] = []
    kept: dict[str, list[tuple[Any, ...]]] = {}
    counter = 0

    def beats(one: tuple[Any, ...], other: tuple[Any, ...]) -> bool:
        """Whether label ``one`` makes ``other`` useless: no later and no more awake, and at equal minute and
        awake minutes, first by the tie order (fewer edges, then the route ids)."""
        if one[:2] == other[:2]:
            return one <= other
        return one[0] <= other[0] and one[1] <= other[1]

    def offer(place: str, at: int, woke: int, edges: tuple[TravelEdge, ...], times: tuple[int, ...]) -> None:
        nonlocal counter
        label = (at, woke, len(edges), tuple(edge.route_id for edge in edges))
        labels = kept.setdefault(place, [])
        if any(beats(old, label) for old in labels):
            return
        labels[:] = [old for old in labels if not beats(label, old)] + [label]
        counter += 1
        heapq.heappush(heap, (*label, counter, place, edges, times))

    for edge, place, left_k in starts:
        if edge is None:
            offer(place, 0, awake, (), ())
            continue
        if road_open(edge, simulation, minute, seasons=seasons, ways=means.at(edge).ways, events=""):
            continue
        minutes, _ = edge_time(simulation, edge, minute, means, memo, routes, events)
        march = max(1, (marching_minutes(minutes) * left_k + 500) // 1000)
        took, woke = project(march, awake, camps=camps)
        offer(place, took, woke, (edge,), (minutes,))
    popped = 0
    while heap and popped < MOST_LABELS:
        at, woke, count, ids, _n, place, edges, times = heapq.heappop(heap)
        popped += 1
        if (at, woke, count, ids) not in kept.get(place, ()):
            continue  # beaten since it was offered
        if place == target:
            return Found(edges, at, woke, times)
        behind = {seen.from_location for seen in edges} | {place}
        for edge in graph.outgoing(place):
            if edge.to_location in behind or edge.route_id in (shut or ()):
                continue
            if road_open(edge, simulation, minute + at, seasons=seasons, ways=means.at(edge).ways,
                         events=events if shut is None else ""):
                continue
            minutes, _ = edge_time(simulation, edge, minute + at, means, memo, routes, events)
            took, after = project(marching_minutes(minutes), woke, camps=camps)
            offer(edge.to_location, at + took, after, (*edges, edge), (*times, minutes))
    return None


__all__ = ["Found", "Means", "Memo", "MOST_LABELS", "edge_time", "project", "routes_by_id", "soonest"]
