"""Hired passage's lines (docs/rpg/design/travel-modes.md, sections 3 and 10): known by role, run on ways.

A line has a **role** (``coach``, ``caravan``, ``boat``, ``ship``, ``rail``, ``air``, ``cab``), the **ways** it runs on
and a **service**: ``scheduled`` (stops, legs between them as ordered route ids, departures) or ``on_demand`` (a cab,
called where the hero stands). Its figures stay inside its role's **bands**; its fare is in the world's meals a walking
hour (thousandths), kept in copper-thousandths when resolved so a fare is rounded once, over the whole journey.

**Published times are the world's.** Each departure's calls, when the world does not write them, are computed once,
when the line is resolved into the campaign: each route of a leg takes ``max(1, half_up(route minutes × pace, K))``
(its published edge time), a stop adds ``DWELL`` minutes, and a line that does not run at night travels only within
``DAY_LINE_HOURS``, a leg that would end after its close leaving that stop the next morning. The campaign's time pace
and the weather never move a timetable. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.ways import K, WALKABLE, half_up, minutes_of, one_way, ways_of

ROLES = ("coach", "caravan", "boat", "ship", "rail", "air", "cab")
SERVICES = ("scheduled", "on_demand")
DIRECTIONS = ("forward", "back")
DAY_LINE_HOURS = (6 * 60, 20 * 60)  # a day line travels between these minutes of the day
DAY_WINDOW = DAY_LINE_HOURS[1] - DAY_LINE_HOURS[0]
DWELL = 10  # minutes at each stop on the way
CALLED_MINUTES = 15  # a cab's default time to come
RANGE = (1, 6)  # a cab's reach in route hops
LINE_PREFIX = "line:"  # a line's holder in the book (section 15): inert, it receives fares and pays meals and refunds
LOOK_AHEAD_DAYS = 400  # how far ahead a departure is looked for (a yearly service is the longest the world may write)

# Role bands (section 3), first values: ways; pace (thousandths; a cab's by way); night; capacity; berths; fare a
# walking hour in meals (thousandths; a cab's air fare apart); a ride's fare share (thousandths; None: takes no
# rides); ride space; cargo per person; guards (thousandths); sheltered.
BANDS: dict[str, dict[str, Any]] = {
    "coach": {"ways": ("road",), "pace": (400, 600), "night": False, "capacity": (4, 12), "berths": (0, 0),
              "fare": (150, 500), "ride_fare": None, "ride_space": (0, 0), "cargo": 10, "guards": (300, 700),
              "sheltered": True},
    "caravan": {"ways": ("road", "track"), "pace": (800, 1000), "night": False, "capacity": (4, 30), "berths": (0, 0),
                "fare": (150, 350), "ride_fare": (250, 500), "ride_space": (10, 30), "cargo": 150,
                "guards": (500, 800), "sheltered": False},
    "boat": {"ways": ("water",), "pace": (600, 1200), "night": False, "capacity": (4, 60), "berths": (0, 10),
             "fare": (150, 500), "ride_fare": (250, 750), "ride_space": (4, 16), "cargo": 40, "guards": (300, 600),
             "sheltered": False},
    "ship": {"ways": ("water",), "pace": (600, 1200), "night": True, "capacity": (10, 200), "berths": (4, 100),
             "fare": (350, 850), "ride_fare": (500, 1000), "ride_space": (10, 40), "cargo": 150, "guards": (500, 800),
             "sheltered": True},
    "rail": {"ways": ("rail",), "pace": (100, 300), "night": True, "capacity": (20, 500), "berths": (0, 100),
             "fare": (150, 350), "ride_fare": (250, 500), "ride_space": (0, 20), "cargo": 20, "guards": (800, 950),
             "sheltered": True},
    "air": {"ways": ("air",), "pace": (50, 300), "night": True, "capacity": (4, 200), "berths": (0, 50),
            "fare": (850, 2500), "ride_fare": (500, 1000), "ride_space": (0, 10), "cargo": 10, "guards": (800, 950),
            "sheltered": True},
    "cab": {"ways": ("road", "water", "air"), "pace": {"road": (100, 300), "water": (500, 1000), "air": (50, 200)},
            "night": True, "capacity": (2, 6), "berths": (0, 0), "fare": {"road": (500, 1350), "water": (500, 1350),
                                                                          "air": (1700, 4000)},
            "ride_fare": None, "ride_space": (0, 0), "cargo": 20, "guards": (0, 0), "sheltered": True},
}


def _i(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _band(value: Any, way: str) -> tuple[int, int]:
    return tuple(value[way]) if isinstance(value, Mapping) else tuple(value)  # type: ignore[return-value]


def _route_id(route: Mapping[str, Any]) -> str:
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of

    return route_id_of(route)


def routes_of(world_model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The world's routes by id (``wayside_spots.route_id_of``)."""
    found: dict[str, dict[str, Any]] = {}
    for route in _l(world_model.get("routes")):
        row = _d(route)
        if row:
            found.setdefault(_route_id(row), row)
    return found


def _ends(route: Mapping[str, Any]) -> tuple[str, str]:
    return _s(route.get("from") or route.get("from_location_id")), _s(route.get("to") or route.get("to_location_id"))


# -- a line's shape: legs as edges -----------------------------------------------------------------------------------
def leg_edges(line: Mapping[str, Any], routes: Mapping[str, Mapping[str, Any]]
              ) -> tuple[list[list[dict[str, Any]]], list[str]]:
    """Each forward leg's edges (route, from, to), walked from its stop along its ordered route ids, and why the legs
    do not join up ([] when they do): a leg that does not start at its stop or end at the next, a route the world does
    not have, a one-way route run against its way, a route that allows none of the line's ways."""
    stops = [_s(stop) for stop in _l(line.get("stops"))]
    legs = [_l(leg.get("routes")) if isinstance(leg, Mapping) else _l(leg) for leg in _l(line.get("legs"))]
    ways = {_s(way) for way in _l(line.get("ways"))}
    found: list[list[dict[str, Any]]] = []
    wrong: list[str] = []
    if len(stops) < 2 or len(legs) != len(stops) - 1:
        return [], ["its legs do not join its stops (one leg between each pair)"]
    for index, ids in enumerate(legs):
        here, edges = stops[index], []
        for route_id in map(_s, ids):
            route = routes.get(route_id)
            if route is None:
                wrong.append(f"leg {index + 1}: no route {route_id!r}")
                break
            start, end = _ends(route)
            if here == start:
                there = end
            elif here == end and not one_way(route):
                there = start
            else:
                wrong.append(f"leg {index + 1}: route {route_id!r} does not go on from {here!r}"
                             + (" (one way)" if here == end else ""))
                break
            if not set(ways_of(route)) & ways:
                wrong.append(f"leg {index + 1}: route {route_id!r} allows none of its ways")
            edges.append({"route": route_id, "from": here, "to": there, "walking": minutes_of(route)})
            here = there
        else:
            if here != stops[index + 1]:
                wrong.append(f"leg {index + 1} ends at {here!r}, not its stop {stops[index + 1]!r}")
            if not edges:
                wrong.append(f"leg {index + 1} has no route")
        found.append(edges)
    return found, wrong


def _published(edge: Mapping[str, Any], pace_k: int) -> int:
    return max(1, half_up(int(edge.get("walking") or 0) * pace_k, K)) if int(edge.get("walking") or 0) else 1


def _ordered(line: Mapping[str, Any], direction: str) -> tuple[list[str], list[list[dict[str, Any]]]]:
    """A resolved line's stops and legs (each its edges with their published times) in ``direction``."""
    stops = [_s(stop) for stop in _l(line.get("stops"))]
    legs = [[_d(edge) for edge in _l(leg)] for leg in _l(line.get("legs"))]
    if direction == "back":
        stops = stops[::-1]
        legs = [[{**edge, "from": edge["to"], "to": edge["from"]} for edge in leg[::-1]] for leg in legs[::-1]]
    return stops, legs


def computed_calls(line: Mapping[str, Any], direction: str, departs: int) -> list[dict[str, int | str]]:
    """A departure's calls (section 10): for each stop in ``direction``, the published minutes after ``departs`` it
    arrives and leaves. A day line's leg that would end past the day's close leaves that stop at the next morning's
    opening instead (its night stop)."""
    stops, legs = _ordered(line, direction)
    night = line.get("runs_at_night") is True
    calls: list[dict[str, int | str]] = [{"stop": stops[0], "arrive": 0, "leave": 0}]
    at = 0
    for index, leg in enumerate(legs):
        took = sum(int(edge.get("published") or 1) for edge in leg)
        if not night:
            clock = (departs + at) % 1440
            if clock < DAY_LINE_HOURS[0]:
                at += DAY_LINE_HOURS[0] - clock
            elif clock + took > DAY_LINE_HOURS[1]:
                at += 1440 - clock + DAY_LINE_HOURS[0]
            calls[-1]["leave"] = at
        arrive = at + took
        last = index == len(legs) - 1
        calls.append({"stop": stops[index + 1], "arrive": arrive, "leave": arrive if last else arrive + DWELL})
        at = int(calls[-1]["leave"])
    return calls


# -- validation (section 19, world validation) ----------------------------------------------------------------------
def out_of_band(line: Mapping[str, Any], routes: Mapping[str, Mapping[str, Any]], *, meal: int = 0) -> list[str]:
    """Why an authored line cannot run (figures in thousandths, as the world writes them): [] when it can."""
    role = _s(line.get("role"))
    if role not in ROLES:
        return [f"role {role!r} is not one of {', '.join(ROLES)}"]
    band = BANDS[role]
    wrong: list[str] = []
    ways = [_s(way) for way in _l(line.get("ways"))] or list(band["ways"][:1])
    if not set(ways) <= set(band["ways"]):
        wrong.append(f"ways outside {', '.join(band['ways'])}")
    if role == "cab" and len(ways) != 1:
        wrong.append("a cab takes one way")
    way = ways[0] if ways else band["ways"][0]
    service = _s(line.get("service")) or ("on_demand" if role == "cab" else "scheduled")
    if (service == "on_demand") != (role == "cab"):
        wrong.append("only a cab is on demand, and a cab is always")
    for key, value in (("pace", _i(line.get("pace"))), ("capacity", _i(line.get("capacity"))),
                       ("berths", _i(line.get("berths"))), ("fare", _i(line.get("fare"))),
                       ("guards", _i(line.get("guards"))), ("ride_space", _i(line.get("ride_space")))):
        low, high = _band(band[key], way)
        if not low <= value <= high:
            wrong.append(f"{key} {value} outside {low} to {high}")
    if line.get("ride_fare_k") is not None:
        if band["ride_fare"] is None:
            wrong.append(f"a {role} takes no rides")
        elif not band["ride_fare"][0] <= _i(line.get("ride_fare_k")) <= band["ride_fare"][1]:
            wrong.append(f"ride_fare_k outside {band['ride_fare'][0]} to {band['ride_fare'][1]}")
    if _i(line.get("berths")) > _i(line.get("capacity")):
        wrong.append("more berths than places")
    if bool(line.get("runs_at_night")) and not band["night"]:
        wrong.append(f"a {role} does not run at night")
    if service == "on_demand":
        if not RANGE[0] <= _i(line.get("range"), 1) <= RANGE[1]:
            wrong.append(f"range outside {RANGE[0]} to {RANGE[1]}")
        return wrong
    legs, broken = leg_edges({**line, "ways": ways}, routes)
    wrong += broken
    if broken:
        return wrong
    pace_k = _i(line.get("pace"))
    night = bool(line.get("runs_at_night"))
    for index, leg in enumerate(legs):
        took = sum(_published(edge, pace_k) for edge in leg)
        if not night and took > DAY_WINDOW:
            wrong.append(f"leg {index + 1} takes longer than a day line's day ({took} minutes)")
    from math import gcd

    seen: list[tuple[str, int, int, int]] = []
    for service_row in map(_d, _l(line.get("services"))):
        direction = _s(service_row.get("direction")) or "forward"
        departs = _i(service_row.get("departs"))
        every = max(1, _i(service_row.get("every_days"), 1))
        if direction not in DIRECTIONS or not 0 <= departs < 1440:
            wrong.append("a departure's direction or minute is wrong")
            continue
        if not night and not DAY_LINE_HOURS[0] <= departs <= DAY_LINE_HOURS[1]:
            wrong.append(f"a day line's departure at minute {departs} is outside its day")
        first = _i(service_row.get("first_day"))
        # two services giving one instance: the same direction and minute on a day both run
        if any(other[:2] == (direction, departs) and (first - other[3]) % gcd(every, other[2]) == 0
               for other in seen):
            wrong.append(f"two departures {direction} at minute {departs} on one day")
        seen.append((direction, departs, every, first))
    if not _l(line.get("services")):
        wrong.append("a scheduled line with no departures")
    if line.get("meals") is True and meal > 0:  # meals for its longest journey cost no more than its fare for one
        hours = sum(int(edge["walking"]) for leg in legs for edge in leg)
        moving = sum(_published(edge, pace_k) for leg in legs for edge in leg)
        meals = meals_on(moving)
        fare = half_up(_i(line.get("fare")) * meal * hours, 60 * K)
        if meals * meal > fare:
            wrong.append("its meals cost more than its fare")
    return wrong


def meals_on(minutes: int) -> int:
    """The meals a line serves over ``minutes`` aboard: one as it sets out and one for each eight hours after, three
    a day."""
    return 1 + minutes // MEAL_EVERY if minutes > 0 else 0


MEAL_EVERY = 8 * 60


def findings(travel: Mapping[str, Any], world_model: Mapping[str, Any]) -> list[str]:
    """World validation of a world's authored lines (section 19): each line inside its role's bands and its legs
    joined up; every ``water``, ``rail`` and ``air`` route used by a line."""
    from app.apps.rpg.rules.economy.pricing import median_meal

    routes = routes_of(world_model)
    meal = median_meal(world_model)
    found: list[str] = []
    used: set[str] = set()
    for line in map(_d, _l(travel.get("lines"))):
        line_id = _s(line.get("id")) or "?"
        found += [f"travel_line:{line_id}:{why}" for why in out_of_band(line, routes, meal=meal)]
        for leg in _l(line.get("legs")):
            used |= {_s(route) for route in (_l(leg.get("routes")) if isinstance(leg, Mapping) else _l(leg))}
        if _s(line.get("role")) == "cab":
            used |= {route_id for route_id, route in routes.items() if set(ways_of(route)) & set(_l(line.get("ways")))}
    for route_id, route in routes.items():
        if not set(ways_of(route)) & set(WALKABLE) and route_id not in used:
            found.append(f"travel_route_without_line:{route_id}")
    return found


# -- resolution into the campaign (section 3, end) ------------------------------------------------------------------
def resolved(travel: Mapping[str, Any], world_model: Mapping[str, Any], meal: int) -> list[dict[str, Any]]:
    """The world's lines resolved into the campaign: each one that can run, its fare in copper-thousandths a walking
    hour at the world's ``meal``, its legs as edges with their published times, its departures' calls computed
    (or the world's own). A line outside its bands is left out. Deterministic."""
    routes = routes_of(world_model)
    rows: list[dict[str, Any]] = []
    for line in map(_d, _l(travel.get("lines"))):
        if not _s(line.get("id")) or out_of_band(line, routes):
            continue
        role = _s(line["role"])
        band = BANDS[role]
        ways = [_s(way) for way in _l(line.get("ways"))] or list(band["ways"][:1])
        pace_k = _i(line.get("pace"))
        row: dict[str, Any] = {
            "id": _s(line["id"]), "name": _s(line.get("name")) or _s(line["id"]),
            "description": _s(line.get("description")), "role": role, "ways": ways,
            "service": "on_demand" if role == "cab" else "scheduled", "home": _s(line.get("home")),
            "pace": pace_k, "runs_at_night": bool(line.get("runs_at_night")) and band["night"],
            "capacity": _i(line.get("capacity")), "berths": _i(line.get("berths")),
            "fare": _i(line.get("fare")) * max(1, int(meal)),  # copper-thousandths a walking hour, per person
            "ride_fare_k": _i(line.get("ride_fare_k")) if line.get("ride_fare_k") is not None else -1,
            "ride_space": _i(line.get("ride_space")), "cargo": band["cargo"], "guards": _i(line.get("guards")),
            "meals": line.get("meals") is True,
            "sheltered": bool(band["sheltered"]) and not (role == "cab" and ways == ["water"]),
        }
        if role == "cab":
            row.update({"range": _i(line.get("range"), 1),
                        "called_minutes": _i(line.get("called_minutes"), CALLED_MINUTES) or CALLED_MINUTES})
            rows.append(row)
            continue
        legs, _ = leg_edges({**line, "ways": ways}, routes)
        row["stops"] = [_s(stop) for stop in _l(line.get("stops"))]
        row["legs"] = [[{**edge, "published": _published(edge, pace_k)} for edge in leg] for leg in legs]
        services = []
        for service_row in map(_d, _l(line.get("services"))):
            direction = _s(service_row.get("direction")) or "forward"
            departs = _i(service_row.get("departs"))
            calls = [_d(call) for call in _l(service_row.get("calls"))] or computed_calls(row, direction, departs)
            services.append({"direction": direction, "departs": departs,
                             "every_days": max(1, _i(service_row.get("every_days"), 1)),
                             "first_day": _i(service_row.get("first_day")), "calls": calls})
        row["services"] = services
        rows.append(row)
    return rows


# -- reading the campaign's lines -----------------------------------------------------------------------------------
def lines_of(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The campaign's resolved lines (``world_model.travel.lines``)."""
    world = _d(_sections.world_model_of(simulation))
    return [_d(line) for line in _l(_d(world.get("travel")).get("lines")) if _s(_d(line).get("id"))]


def line_of(simulation: Mapping[str, Any], line_id: str) -> dict[str, Any]:
    return next((line for line in lines_of(simulation) if line["id"] == line_id), {})


def holder_of(line: Mapping[str, Any]) -> str:
    return f"{LINE_PREFIX}{_s(line.get('id'))}"


def serves(line: Mapping[str, Any], origin: str, destination: str) -> str:
    """The direction ``line`` takes from ``origin`` to ``destination`` ("" when it does not serve both that way, or
    has no departure that way)."""
    stops = [_s(stop) for stop in _l(line.get("stops"))]
    if origin not in stops or destination not in stops or origin == destination:
        return ""
    direction = "forward" if stops.index(origin) < stops.index(destination) else "back"
    if not any(_s(_d(row).get("direction")) == direction for row in _l(line.get("services"))):
        return ""
    return direction


def journey(line: Mapping[str, Any], direction: str, origin: str, destination: str
            ) -> tuple[list[str], list[list[dict[str, Any]]]]:
    """The stops from ``origin`` to ``destination`` in ``direction`` and the legs between them (edges with their
    published times)."""
    stops, legs = _ordered(line, direction)
    first, last = stops.index(origin), stops.index(destination)
    return stops[first:last + 1], legs[first:last]


@dataclass(frozen=True)
class Departure:
    """One service instance (line, direction, day, minute) and when it leaves and reaches two of its stops."""
    direction: str
    day: int
    departs: int
    leaves: int  # absolute minute it leaves the boarding stop (published)
    arrives: int  # absolute minute it reaches the destination stop (published)
    calls: tuple[Mapping[str, Any], ...]

    @property
    def start(self) -> int:
        return self.day * 1440 + self.departs


def instance_key(line_id: str, departure: Departure) -> str:
    return f"{line_id}|{departure.direction}|{departure.day}|{departure.departs}"


def _call(calls: list[Mapping[str, Any]] | tuple[Mapping[str, Any], ...], stop: str) -> Mapping[str, Any]:
    return next((call for call in calls if _s(call.get("stop")) == stop), {})


def next_departure(line: Mapping[str, Any], direction: str, origin: str, destination: str, now: int
                   ) -> Departure | None:
    """The first service instance that leaves ``origin`` for ``destination`` in ``direction`` at or after ``now``."""
    best: Departure | None = None
    for row in map(_d, _l(line.get("services"))):
        if _s(row.get("direction")) != direction:
            continue
        calls = [_d(call) for call in _l(row.get("calls"))]
        leave, arrive = _call(calls, origin), _call(calls, destination)
        if not leave or not arrive:
            continue
        every, first, departs = max(1, _i(row.get("every_days"), 1)), _i(row.get("first_day")), _i(row.get("departs"))
        offset = _i(leave.get("leave"))
        day = (now - departs - offset) // 1440
        for _ in range(LOOK_AHEAD_DAYS + 1):
            if (day - first) % every == 0 and day * 1440 + departs + offset >= now:
                found = Departure(direction, day, departs, day * 1440 + departs + offset,
                                  day * 1440 + departs + _i(arrive.get("arrive")), tuple(calls))
                if best is None or (found.leaves, found.departs) < (best.leaves, best.departs):
                    best = found
                break
            day += 1
    return best


def fare(line: Mapping[str, Any], walking_minutes: int, heads: int, ride_size: int = 0) -> int:
    """The fare in copper (section 10, step 3), reckoned once over the whole journey and rounded once, half up, at
    least 1: ``fare × (walking minutes ÷ 60) × (heads + ride share × total size of rides aboard)``."""
    share = max(0, _i(line.get("ride_fare_k"))) * max(0, ride_size)
    return max(1, half_up(_i(line.get("fare")) * max(0, walking_minutes) * (max(1, heads) * K + share), 60 * K * K))


def walking_minutes(legs: list[list[Mapping[str, Any]]]) -> int:
    """A journey's walking minutes: its edges' unpaced route minutes (an unwalkable leg's at ×1.0)."""
    return sum(int(edge.get("walking") or 0) for leg in legs for edge in leg)


__all__ = ["BANDS", "CALLED_MINUTES", "DAY_LINE_HOURS", "DIRECTIONS", "DWELL", "Departure", "LINE_PREFIX", "RANGE",
           "ROLES", "SERVICES", "computed_calls", "fare", "findings", "holder_of", "instance_key", "journey",
           "leg_edges", "line_of", "lines_of", "meals_on", "next_departure", "out_of_band", "resolved", "routes_of",
           "serves", "walking_minutes"]
