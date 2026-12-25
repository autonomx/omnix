"""The routes between markets, and how they stand today (docs/rpg/design/world-economy.md, section 10).

A **route** joins two markets along the world's roads (``world_model.routes``): the shortest way from one
settlement's places to another's that passes through no third settlement. It is derived with the economy's profile
(``markets.derive``) and keeps its days of travel (a started day for each day's road, one at least), the regions it
crosses and the world's roads it runs on.

**How it stands** is read from the world at the start of a turn and held for every day the turn advances
(section 21): its danger, the highest severity among the creature pressures of the regions it crosses (0-100); whether
it is open (a road on it marked blocked or locked by the world or its story, one under a flood or a fire that day
(living-nature.md, 4.3), or a creature pressure at ``BLOCKED_AT`` or more, closes it); and how many journeys an owner may start on it in a week, from its origin
region's ``trade_access``. Pure.
"""
from __future__ import annotations

import heapq
import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.economy import figures as F

ROUTE_PREFIX = "route:"
MINUTES_PER_DAY = 24 * 60
BLOCKED_AT = 90  # a creature pressure this severe holds the road: no caravan sets out on it
CLOSED = {"blocked", "locked"}  # a world road's own status that closes it


def route_id(one: str, other: str) -> str:
    """A route's id: its two markets, in bytewise order (a route runs both ways)."""
    first, second = sorted((one, other))
    return f"{ROUTE_PREFIX}{first}|{second}"


def _minutes(travel_time: Any) -> int:
    match = re.search(r"(\d+)\s*(minute|hour|day)", _s(travel_time).lower())
    if not match:
        return 60
    return max(1, int(match.group(1)) * {"minute": 1, "hour": 60, "day": MINUTES_PER_DAY}[match.group(2)])


def _settlement_at(locations: Mapping[str, Any], location_id: str) -> str:
    place = _d(locations.get(location_id))
    land = _d(place.get("land"))
    return _s(land.get("settlement"))


def derive(world_model: Mapping[str, Any], markets: Mapping[str, Mapping[str, Any]], *,
           eased: frozenset[str] = frozenset()) -> dict[str, dict[str, Any]]:
    """Every route between two of ``markets`` (settlement id -> its profile, with its region), by id. ``eased``: the
    roads a bridge made faster (``places/standing``)."""
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of

    locations = _d(world_model.get("locations"))
    edges: dict[str, list[tuple[int, str, str]]] = {}
    for row in _l(world_model.get("routes")):
        row = _d(row)
        one, other = _s(row.get("from")), _s(row.get("to"))
        if one not in locations or other not in locations or one == other:
            continue
        minutes, road = _minutes(row.get("travel_time")), route_id_of(row)
        if eased and road in eased:
            from app.apps.rpg.rules.places.standing import eased as shorter

            minutes = shorter(minutes)
        edges.setdefault(one, []).append((minutes, other, road))
        edges.setdefault(other, []).append((minutes, one, road))
    belongs = {location_id: _settlement_at(locations, location_id) for location_id in locations}
    out: dict[str, dict[str, Any]] = {}
    for origin in sorted(markets):
        starts = sorted(location_id for location_id, settlement in belongs.items() if settlement == origin)
        # Dijkstra from the settlement's places, never through a third settlement; ties by place id, bytewise.
        queue: list[tuple[int, str, tuple[str, ...], tuple[str, ...]]] = [(0, start, (start,), ()) for start in starts]
        heapq.heapify(queue)
        best: dict[str, int] = {}
        while queue:
            minutes, here, path, roads = heapq.heappop(queue)
            if here in best:
                continue
            best[here] = minutes
            reached = belongs.get(here, "")
            if reached and reached != origin:
                if reached in markets and origin < reached:
                    key = route_id(origin, reached)
                    if key not in out:
                        regions = sorted({_s(_d(locations.get(step)).get("region_id")) for step in path} - {""})
                        out[key] = {"a": origin, "b": reached, "days": max(1, -(-minutes // MINUTES_PER_DAY)),
                                    "regions": regions, "roads": sorted(set(roads) - {""})}
                continue  # a settlement is a route's end, never its way
            for cost, nxt, road in sorted(edges.get(here, ())):
                if nxt not in best:
                    heapq.heappush(queue, (minutes + cost, nxt, (*path, nxt), (*roads, road)))
    return dict(sorted(out.items()))


def neighbours(routes: Mapping[str, Any], market: str) -> list[str]:
    """The markets one route away from ``market``, in bytewise order."""
    found = set()
    for row in routes.values():
        row = _d(row)
        if _s(row.get("a")) == market:
            found.add(_s(row.get("b")))
        elif _s(row.get("b")) == market:
            found.add(_s(row.get("a")))
    return sorted(found)


def other_end(route: Mapping[str, Any], market: str) -> str:
    return _s(route.get("b")) if _s(route.get("a")) == market else _s(route.get("a"))


def _severity(cell: Mapping[str, Any]) -> int:
    value = _d(cell.get("values")).get("pressure_severity")
    return max(0, min(100, int(value))) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _creature_pressures(simulation: Mapping[str, Any], world_model: Mapping[str, Any]) -> dict[str, int]:
    """Each region's highest creature pressure (one whose levers name creatures to defeat), 0-100."""
    runtime = _d(simulation.get("causal_world_runtime"))
    cells = _d(_d(runtime.get("state")).get("cells"))
    authored = {_s(_d(row).get("pressure_id")): _s(_d(row).get("region_id")) for row in _l(world_model.get("pressures"))}
    out: dict[str, int] = {}
    for pressure in _l(_d(runtime.get("pressure_plan")).get("pressures")):
        pressure = _d(pressure)
        pressure_id = _s(pressure.get("pressure_id"))
        if not any(_s(_d(lever).get("action")).startswith("defeat:") for lever in _l(pressure.get("levers"))):
            continue
        region = authored.get(pressure_id) or _s(_d(pressure.get("next_tick_delta")).get("target_id"))
        if region:
            out[region] = max(out.get(region, 0), _severity(_d(cells.get(pressure_id))))
    return out


def region_measure(simulation: Mapping[str, Any], region: str, name: str) -> int:
    """A region's causal measure (0-100), 50 where the runtime keeps none."""
    cell = _d(_d(_d(_d(simulation.get("causal_world_runtime")).get("state")).get("cells")).get(region))
    value = _d(cell.get("values")).get(name)
    return max(0, min(100, int(value))) if isinstance(value, (int, float)) and not isinstance(value, bool) \
        else F.NORMAL_MEASURE


def _under_water_or_fire(simulation: Mapping[str, Any], world_model: Mapping[str, Any], day: int | None, events: str
                         ) -> set[str]:
    """The roads no goods go by on ``day`` (now without one) for a flood or a fire. One that is also a boat's way isn't
    among them: a route's roads don't say by which way its goods go, and these can go by water."""
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of
    from app.apps.rpg.rules.nature import roads
    from app.apps.rpg.rules.routines import clock
    from app.apps.rpg.rules.ways import ways_of

    shut = set(roads.closed(simulation, clock(simulation), events=events) if day is None
               else roads.closed_on(simulation, day))
    return shut and {route_id_of(row) for row in map(_d, _l(world_model.get("routes")))
                     if route_id_of(row) in shut and set(ways_of(row)) <= roads.GROUND_WAYS}


def conditions(simulation: Mapping[str, Any], world_model: Mapping[str, Any], model: Mapping[str, Any], *,
               day: int | None = None, events: str = "truth") -> dict[str, dict[str, Any]]:
    """How each route stands today: ``{route id: {"danger", "open", "journeys"}}``, read once a turn (section 21).
    ``day``: the day it is asked for (the clock's minute without one); ``events``: whether floods and fires close it by
    the truth or by what the hero knows (``nature/roads``)."""
    routes = _d(model.get("routes"))
    if not routes:
        return {}
    danger_of = _creature_pressures(simulation, world_model)
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of

    closed_roads = {route_id_of(_d(row)) for row in _l(world_model.get("routes"))
                    if _s(_d(row).get("status")).casefold() in CLOSED}
    closed_roads |= _under_water_or_fire(simulation, world_model, day, events)
    places = _d(model.get("settlements"))
    from app.apps.rpg.rules.politics.effective import quarantined
    from app.apps.rpg.rules.politics.war import blockaded

    besieged = blockaded(simulation)  # a siege closes every route into the place (politics.md, 16)
    shut = quarantined(simulation)  # and so does a quarantine (disease-and-medicine.md, 7)
    out: dict[str, dict[str, Any]] = {}
    for key, row in sorted(routes.items()):
        row = _d(row)
        danger = max((danger_of.get(_s(region), 0) for region in _l(row.get("regions"))), default=0)
        is_open = danger < BLOCKED_AT and not (set(_l(row.get("roads"))) & closed_roads) and not (
            {_s(row.get("a")), _s(row.get("b"))} & (besieged | shut))
        gates = sorted({_s(row.get("a")), _s(row.get("b"))} & shut)
        journeys = {}
        for end in (_s(row.get("a")), _s(row.get("b"))):
            access = region_measure(simulation, _s(_d(places.get(end)).get("region")), "trade_access")
            journeys[end] = max(1, access * F.JOURNEYS_AT_NORMAL // F.NORMAL_MEASURE)
        out[key] = {"danger": danger, "open": is_open, "journeys": journeys, **({"shut": gates} if gates else {})}
    return out


__all__ = ["BLOCKED_AT", "ROUTE_PREFIX", "conditions", "derive", "neighbours", "other_end", "route_id"]
