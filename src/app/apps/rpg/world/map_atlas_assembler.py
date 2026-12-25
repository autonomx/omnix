"""The world map and the region maps, drawn from a world's atlas and geography (docs/rpg/design/maps.md).

A region map is a window on the world (``WorldGeography.region_window``) shown 2.5 times larger and with finer
terrain, so a coast or river sits where the world map has it. Places keep the object ids the older region map used
(``location:{id}``); roads are the world graph's routes, laid across the land by least cost.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.apps.rpg.world.map_atlas import MapAtlas
from app.apps.rpg.world.map_contracts import (
    MapBounds,
    MapDefinition,
    MapLabelDefinition,
    MapObjectDefinition,
    MapPolygon,
    MapRenderOrder,
    MapRouteGeometry,
    MapTerrain,
)
from app.apps.rpg.world.map_geography import (
    REGION_SPAN,
    WORLD_CELL,
    WORLD_HEIGHT,
    WORLD_WIDTH,
    WorldGeography,
    least_cost_path,
    terrain_rows,
)
from app.apps.rpg.world.map_raised import laid_nodes
from app.apps.rpg.world.map_serialization import with_definition_revision

Point = tuple[int, int]
WORLD_MAP_ID = "world:generated:atlas"
REGION_CELL = 200
_SCALE_NUMERATOR, _SCALE_DENOMINATOR = 5, 2  # a region map is 2.5 times its window of the world
REGION_WIDTH = REGION_SPAN[0] * _SCALE_NUMERATOR // _SCALE_DENOMINATOR
REGION_HEIGHT = REGION_SPAN[1] * _SCALE_NUMERATOR // _SCALE_DENOMINATOR


@dataclass(frozen=True)
class AtlasNames:
    """What the maps call things: region and place names, as the campaign knows them."""

    regions: Mapping[str, str]
    places: Mapping[str, str]

    def region(self, region_id: str) -> str:
        return self.regions.get(region_id) or region_id.split(":")[-1].replace("-", " ").replace("_", " ").title()

    def place(self, location_id: str) -> str:
        return self.places.get(location_id) or location_id.split(":")[-1].replace("-", " ").replace("_", " ").title()


def region_map_id(region_id: str) -> str:
    return f"region:generated:{region_id}"


def settlement_map_id(location_id: str) -> str:
    return f"settlement:generated:{location_id}"


INTERIOR_PREFIX = "interior:generated:"  # + a place (a building, or a site: its own ground, Q-67), or a town's lot


def world_map_definition(geography: WorldGeography, names: AtlasNames) -> MapDefinition:
    atlas = geography.atlas
    bounds = MapBounds(width=WORLD_WIDTH, height=WORLD_HEIGHT)
    objects: list[MapObjectDefinition] = []
    for region in sorted(atlas.regions, key=lambda item: item.id):
        x, y = geography.anchors[region.id]
        objects.append(_object(f"region:{region.id}", x, y, names.region(region.id), (900, 420),
                               child_map_id=region_map_id(region.id), tags=("atlas", "region", region.terrain),
                               description=f"The region of {names.region(region.id)}."))
    for place in atlas.places:
        if place.kind != "town" or place.location_id not in geography.positions:
            continue
        x, y = geography.positions[place.location_id]
        objects.append(_object(f"location:{place.location_id}", x, y, names.place(place.location_id), (260, 200),
                               location_id=place.location_id, child_map_id=settlement_map_id(place.location_id),
                               tags=("atlas", "town", place.size or "town")))
    grid = geography.grid
    roads = _roads(geography, grid, WORLD_CELL, lambda point: point, bounds, {})
    return with_definition_revision(MapDefinition(
        map_id=WORLD_MAP_ID, level="world", bounds=bounds, seed=geography.seed, objects=tuple(objects),
        route_geometry=roads, terrain=MapTerrain(cell=WORLD_CELL, rows=grid, rivers=geography.rivers),
        art_style=atlas.art_style))


def region_map_definition(geography: WorldGeography, region_id: str, names: AtlasNames, *,
                          grounds: frozenset[str]) -> MapDefinition:
    """A region's map; ``grounds``: the sites that have their own ground (Q-67), each opening it."""
    atlas = geography.atlas
    origin = geography.region_window(region_id)
    bounds = MapBounds(width=REGION_WIDTH, height=REGION_HEIGHT)

    def to_map(point: Point) -> Point:
        return ((point[0] - origin[0]) * _SCALE_NUMERATOR // _SCALE_DENOMINATOR,
                (point[1] - origin[1]) * _SCALE_NUMERATOR // _SCALE_DENOMINATOR)

    rows = terrain_rows(geography, origin, REGION_SPAN, REGION_CELL, detail=True,
                        scale=_SCALE_NUMERATOR / _SCALE_DENOMINATOR)
    rivers = tuple(piece for river in geography.rivers for piece in _clipped([to_map(point) for point in river], bounds))
    river_cells = {(x // REGION_CELL, y // REGION_CELL) for river in rivers for x, y in _densified(river, REGION_CELL // 2)}
    objects: list[MapObjectDefinition] = []
    for place in sorted(atlas.places, key=lambda item: item.location_id):
        node = geography.graph.locations.get(place.location_id)
        if place.kind == "building" or node is None or node.region_id != region_id:
            continue
        x, y = _inside(to_map(geography.positions[place.location_id]), bounds, 320)
        town = place.kind == "town"
        inside = INTERIOR_PREFIX + place.location_id if place.location_id in grounds else None  # a site's ground
        objects.append(_object(f"location:{place.location_id}", x, y, names.place(place.location_id),
                               (560, 460) if town else (420, 360), location_id=place.location_id,
                               child_map_id=settlement_map_id(place.location_id) if town else inside,
                               tags=("canonical_world", "atlas", place.kind, place.size or place.site or "landmark",
                                     place.setting)))
    region_places = {item.location_id for item in objects if item.location_id}
    roads = _roads(geography, rows, REGION_CELL, to_map, bounds, {cell: 45 for cell in river_cells},
                   keep=lambda left, right: left in region_places or right in region_places)
    label = MapLabelDefinition(f"label:region:{region_id}", names.region(region_id).upper(), REGION_WIDTH // 2, 420,
                               priority=100)
    return with_definition_revision(MapDefinition(
        map_id=region_map_id(region_id), level="region", bounds=bounds, seed=geography.seed, objects=tuple(objects),
        route_geometry=roads, labels=(label,), parent_map_id=WORLD_MAP_ID,
        terrain=MapTerrain(cell=REGION_CELL, rows=rows, rivers=rivers), art_style=atlas.art_style))


def region_point(geography: WorldGeography, region_id: str, point: Point) -> Point:
    """Where a world point lies on a region's map (as ``region_map_definition`` places what it draws)."""
    origin = geography.region_window(region_id)
    return ((point[0] - origin[0]) * _SCALE_NUMERATOR // _SCALE_DENOMINATOR,
            (point[1] - origin[1]) * _SCALE_NUMERATOR // _SCALE_DENOMINATOR)


def host_of(atlas: MapAtlas, location_id: str) -> str:
    """A place's end of a road: a building's is its town."""
    return _host_of(atlas, location_id)


def place_point(atlas: MapAtlas, geography: WorldGeography, location_id: str) -> Point | None:
    """Where a place stands in the world: a building at its town."""
    place = atlas.place(location_id)
    if place is not None and place.kind == "building":
        return geography.positions.get(place.host)
    return geography.positions.get(location_id)


def _roads(geography: WorldGeography, rows: Sequence[str], cell: int, to_map, bounds: MapBounds,
           extra: dict[tuple[int, int], int], keep=lambda left, right: True) -> tuple[MapRouteGeometry, ...]:
    """The graph's routes as roads over the terrain: a building's routes start at its town, a route within one
    town is none, a road leaving the map runs to its edge toward where it goes, and later roads follow earlier ones."""
    atlas = geography.atlas
    endpoints = {location_id: _host_of(atlas, location_id) for location_id in geography.graph.locations}
    columns, height = len(rows[0]), len(rows)
    used = dict(extra)
    roads = []
    seen: set[tuple[str, str]] = set()
    # What was raised or found comes last, in the order it came, and bends none of the roads before it.
    came = {node.id: number for number, node in enumerate(laid_nodes(geography.graph), 1)}
    for route in sorted(geography.graph.routes,
                        key=lambda item: (max(came.get(item.from_id, 0), came.get(item.to_id, 0)), item.id)):
        left, right = endpoints.get(route.from_id, route.from_id), endpoints.get(route.to_id, route.to_id)
        pair = (min(left, right), max(left, right))
        if left == right or pair in seen or not keep(left, right):
            continue
        start_world, end_world = geography.positions.get(left), geography.positions.get(right)
        if start_world is None or end_world is None:
            continue
        seen.add(pair)
        start, end = _inside(to_map(start_world), bounds, 1), _inside(to_map(end_world), bounds, 1)
        start_cell = (min(columns - 1, start[0] // cell), min(height - 1, start[1] // cell))
        end_cell = (min(columns - 1, end[0] // cell), min(height - 1, end[1] // cell))
        path = least_cost_path(rows, start_cell, end_cell, used)
        for step in path:
            if step not in extra:
                used[step] = -8  # the next road finds this one cheaper and joins it
        points = [start, *(_center(step, cell) for step in path[1:-1]), end]
        points = _simplified(points)
        if len(points) < 2 or points[0] == points[-1]:
            continue
        roads.append(MapRouteGeometry(route_id=route.id, points=tuple(points),
                                      style="trail" if "trail" in route.tags else "road"))
    return tuple(roads)


def _host_of(atlas: MapAtlas, location_id: str) -> str:
    place = atlas.place(location_id)
    return place.host if place is not None and place.kind == "building" and place.host else location_id


def _object(object_id: str, x: int, y: int, label: str, size: tuple[int, int], *, location_id: str | None = None,
            child_map_id: str | None = None, tags: tuple[str, ...] = (), description: str = "") -> MapObjectDefinition:
    half, height = size[0] // 2, size[1]
    polygon = MapPolygon(points=((-half, -height), (half, -height), (half, 60), (-half, 60)))
    return MapObjectDefinition(id=object_id, kind="landmark", x=x, y=y, location_id=location_id,
                               child_map_id=child_map_id, label=label, description=description or label,
                               footprint=polygon, hitbox=polygon,
                               render_order=MapRenderOrder(layer="structures", sort_y=y), tags=tags)


def _clipped(points: Sequence[Point], bounds: MapBounds) -> list[tuple[Point, ...]]:
    """A polyline cut to the map: the pieces inside it, each ending on the edge where it leaves."""
    pieces: list[tuple[Point, ...]] = []
    current: list[Point] = []
    for a, b in zip(points, points[1:]):
        segment = _clip_segment(a, b, bounds)
        if segment is None:
            if len(current) >= 2:
                pieces.append(tuple(current))
            current = []
            continue
        start, end = segment
        if not current or current[-1] != start:
            if len(current) >= 2:
                pieces.append(tuple(current))
            current = [start]
        current.append(end)
        if end != b:
            pieces.append(tuple(current))
            current = []
    if len(current) >= 2:
        pieces.append(tuple(current))
    return [piece for piece in pieces if len(set(piece)) >= 2]


def _clip_segment(a: Point, b: Point, bounds: MapBounds) -> tuple[Point, Point] | None:
    """Liang-Barsky: the part of a segment inside the bounds, or None."""
    x0, y0 = a
    dx, dy = b[0] - a[0], b[1] - a[1]
    low, high = 0.0, 1.0
    for p, q in ((-dx, x0 - bounds.x), (dx, bounds.x + bounds.width - x0), (-dy, y0 - bounds.y),
                 (dy, bounds.y + bounds.height - y0)):
        if p == 0:
            if q < 0:
                return None
            continue
        t = q / p
        if p < 0:
            low = max(low, t)
        else:
            high = min(high, t)
        if low > high:
            return None
    return ((round(x0 + low * dx), round(y0 + low * dy)), (round(x0 + high * dx), round(y0 + high * dy)))


def _densified(points: Sequence[Point], step: int) -> list[Point]:
    dense: list[Point] = []
    for a, b in zip(points, points[1:]):
        count = max(1, int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) // step))
        dense.extend((a[0] + (b[0] - a[0]) * index // count, a[1] + (b[1] - a[1]) * index // count)
                     for index in range(count))
    dense.append(points[-1])
    return dense


def _simplified(points: list[Point]) -> list[Point]:
    """Drop points on a straight line between their neighbours."""
    kept = [points[0]]
    for index in range(1, len(points) - 1):
        a, b, c = kept[-1], points[index], points[index + 1]
        if (b[0] - a[0]) * (c[1] - b[1]) != (b[1] - a[1]) * (c[0] - b[0]):
            kept.append(b)
    kept.append(points[-1])
    return kept


def _inside(point: Point, bounds: MapBounds, margin: int) -> Point:
    return (max(bounds.x + margin, min(bounds.x + bounds.width - margin, point[0])),
            max(bounds.y + margin, min(bounds.y + bounds.height - margin, point[1])))


def _center(cell_index: tuple[int, int], cell: int) -> Point:
    return cell_index[0] * cell + cell // 2, cell_index[1] * cell + cell // 2


__all__ = ["REGION_CELL", "REGION_HEIGHT", "REGION_WIDTH", "WORLD_MAP_ID", "AtlasNames", "host_of", "place_point",
           "region_map_definition", "region_point", "region_map_id", "settlement_map_id", "world_map_definition"]
