"""Where a journey stops on the road (docs/rpg/design/maps.md, "Wayside grounds"; roadmap §7 Q-83, Q-84).

A hero whose journey stops partway stands at a spot on the road between two places, named by ``wayside_id``: the two
places in sorted order and the twentieth of the way from the first. The spot is worked out from its name alone, with
the world's graph and geography: where it lies on the world map's road, the region of the nearer end, the land there
and a river beside it. Its ground is a site's (kind ``wayside``), laid out by its land until it is designed. Pure.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from math import hypot

from app.apps.rpg.world.map_atlas import AtlasPlace
from app.apps.rpg.world.map_contracts import MapRouteGeometry, Point
from app.apps.rpg.world.map_site_plans import WAYSIDE

WAYSIDE_PREFIX = "wayside:"
STEPS = 20  # a spot is a twentieth of its road
_ENDS = "|"
_RIVER_REACH = 1  # world cells: a river this near runs past the spot
_LAND_REACH, _LAND_SHARE = 3, 10  # the land around a spot: cells each way, and how many of the 49 make it that land
# The world grid's terrain codes (map_contracts.TERRAIN_CODES) as a wayside's land (map_site_plans.WAYSIDE_SETTINGS).
_LAND = {"~": "coast", "s": "coast", "p": "plain", "f": "forest", "h": "hills", "m": "mountain", "d": "desert",
         "v": "volcanic", "w": "swamp", "t": "tundra", "u": "urban", "=": "river"}
_LAND_WORDS = {"plain": "open country", "forest": "woods", "hills": "hills", "mountain": "the mountains",
               "desert": "desert", "swamp": "marshland", "tundra": "frozen land", "volcanic": "volcanic land",
               "coast": "the coast", "river": "open country beside a river", "urban": "the edge of a settled place"}


@dataclass(frozen=True)
class WaysideSpot:
    """A spot named by ``wayside_id``: the road's two places in sorted order and the twentieth of the way from the
    first (1 to 19)."""

    location_id: str
    ends: tuple[str, str]
    step: int

    @property
    def along(self) -> float:
        return self.step / STEPS

    @property
    def nearer(self) -> str:
        """The end the spot is nearer to (the first up to halfway)."""
        return self.ends[0] if self.step * 2 <= STEPS else self.ends[1]


@dataclass(frozen=True)
class WaysidePlace:
    """A spot as the world draws it: where it lies (world coordinates), its region, its land and its road's kind."""

    spot: WaysideSpot
    point: Point
    region_id: str
    setting: str  # its land (map_site_plans.WAYSIDE_SETTINGS)
    trail: bool

    @property
    def place(self) -> AtlasPlace:
        return AtlasPlace(location_id=self.spot.location_id, kind="site", site=WAYSIDE, setting=self.setting)

    def name(self, names: dict[str, str] | None = None) -> str:
        first, second = (_name(names, end) for end in self.spot.ends)
        return f"The {'trail' if self.trail else 'road'} between {first} and {second}"

    def description(self, names: dict[str, str] | None = None) -> str:
        """What the place's designer is told of it (no world's words but the two places' names)."""
        first, second = (_name(names, end) for end in self.spot.ends)
        road = "trail" if self.trail else "road"
        share = _share(self.spot.step)
        return (f"A stretch of the {road} between {first} and {second}, {share} of the way from {first}, through "
                f"{_LAND_WORDS.get(self.setting, 'open country')}. A traveller has stopped here on the {road}.")


def wayside_id(from_id: str, to_id: str, along: float) -> str:
    """The spot ``along`` (0 to 1) of the way from ``from_id`` to ``to_id``, to the nearest twentieth, never at either
    end (a stop there is at the place)."""
    first, second = sorted((str(from_id), str(to_id)))
    share = float(along) if first == str(from_id) else 1.0 - float(along)
    step = min(STEPS - 1, max(1, round(share * STEPS)))
    return f"{WAYSIDE_PREFIX}{step:02d}:{first}{_ENDS}{second}"


def wayside_spot(location_id: object) -> WaysideSpot | None:
    """The spot a location id names, or ``None`` for any other place."""
    text = str(location_id or "")
    if not text.startswith(WAYSIDE_PREFIX):
        return None
    step, _, pair = text.removeprefix(WAYSIDE_PREFIX).partition(":")
    first, sep, second = pair.partition(_ENDS)
    if not (step.isdigit() and len(step) == 2 and sep and first and second and first < second):
        return None
    if not 1 <= int(step) < STEPS:
        return None
    return WaysideSpot(location_id=text, ends=(first, second), step=int(step))


def is_wayside(location_id: object) -> bool:
    return wayside_spot(location_id) is not None


def joined(routes: Sequence[object], spot: WaysideSpot) -> bool:
    """A road of the graph runs between the spot's two places (either way)."""
    ends = set(spot.ends)
    return any({str(getattr(route, "from_id", "")), str(getattr(route, "to_id", ""))} == ends for route in routes)


def wayside_place(spot: WaysideSpot, *, geography: object, roads: Sequence[MapRouteGeometry],
                  hosts: dict[str, str], positions: dict[str, Point]) -> WaysidePlace | None:
    """Where ``spot`` lies and what land it is in: ``roads`` are the world map's (drawn whole there), ``hosts`` each
    place's end of a road (a building's is its town), ``positions`` the road ends' world points. ``None`` when its two
    places are not on the graph or no road joins them."""
    graph = geography.graph  # type: ignore[attr-defined]
    if any(end not in graph.locations for end in spot.ends) or not joined(graph.routes, spot):
        return None
    if hosts.get(spot.ends[0], spot.ends[0]) == hosts.get(spot.ends[1], spot.ends[1]):
        return None  # a building's way to its own town: no road to stop on
    starts = [positions.get(hosts.get(end, end)) for end in spot.ends]
    if starts[0] is None or starts[1] is None:
        return None
    trail = any("trail" in getattr(route, "tags", ()) for route in graph.routes
                if {route.from_id, route.to_id} == set(spot.ends))
    line = _road_line(spot, roads, graph.routes, hosts, (starts[0], starts[1]))
    point = _point_along(line, spot.along)
    return WaysidePlace(spot=spot, point=point, region_id=graph.locations[spot.nearer].region_id,
                        setting=_land(geography, point), trail=trail)


def _road_line(spot: WaysideSpot, roads: Sequence[MapRouteGeometry], routes: Sequence[object], hosts: dict[str, str],
               starts: tuple[Point, Point]) -> tuple[Point, ...]:
    """The world map's road between the spot's places, from its first; a straight line where none is drawn."""
    wanted = {hosts.get(end, end) for end in spot.ends}
    by_id = {route.id: route for route in routes}  # type: ignore[attr-defined]
    for road in roads:
        route = by_id.get(road.route_id)
        if route is None or {hosts.get(route.from_id, route.from_id), hosts.get(route.to_id, route.to_id)} != wanted:
            continue
        points = tuple(road.points)
        first = starts[0]
        if hypot(points[-1][0] - first[0], points[-1][1] - first[1]) < hypot(points[0][0] - first[0],
                                                                             points[0][1] - first[1]):
            points = tuple(reversed(points))
        return points
    return starts


def _point_along(points: Sequence[Point], share: float) -> Point:
    """The point ``share`` of a line's length from its start."""
    lengths = [hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])]
    left = sum(lengths) * share
    for (a, b), length in zip(zip(points, points[1:]), lengths):
        if left <= length and length:
            t = left / length
            return int(round(a[0] + (b[0] - a[0]) * t)), int(round(a[1] + (b[1] - a[1]) * t))
        left -= length
    return points[-1]


def _land(geography: object, point: Point) -> str:
    """The land a world point lies in (the world grid's codes, the shore marked): a road keeps to easy ground, so the
    land around it says more than the square under it; the commonest other land near it, where enough of it lies
    there, else the square's own. A river within reach makes it a river's side (but not in a desert or on the coast)."""
    column, row = geography.cell_of(*point)  # type: ignore[attr-defined]
    rows = geography.grid  # type: ignore[attr-defined]
    land = _LAND.get(rows[row][column], "plain")
    near: dict[str, int] = {}
    for y in range(max(0, row - _LAND_REACH), min(len(rows), row + _LAND_REACH + 1)):
        for x in range(max(0, column - _LAND_REACH), min(len(rows[y]), column + _LAND_REACH + 1)):
            other = _LAND.get(rows[y][x], "plain")
            if other not in {land, "plain", "river"}:
                near[other] = near.get(other, 0) + 1
    if land in {"plain", "urban"} and near:
        other, count = max(sorted(near.items()), key=lambda item: item[1])
        if count >= _LAND_SHARE:
            land = other
    if land not in {"desert", "coast", "river"} and geography.river_distance[row][column] <= _RIVER_REACH:  # type: ignore[attr-defined]
        return "river"
    return land


def _share(step: int) -> str:
    """A twentieth of the way in words: a quarter, about a third, halfway."""
    for limit, words in ((2, "a short way"), (4, "a fifth"), (6, "a quarter"), (8, "about a third"),
                         (9, "about two fifths"), (11, "about halfway"), (13, "about three fifths"),
                         (15, "about two thirds"), (17, "three quarters"), (19, "most")):
        if step <= limit:
            return words
    return "most"


def _name(names: dict[str, str] | None, location_id: str) -> str:
    return (names or {}).get(location_id) or location_id


__all__ = ["STEPS", "WAYSIDE_PREFIX", "WaysidePlace", "WaysideSpot", "is_wayside", "joined", "wayside_id",
           "wayside_place", "wayside_spot"]
