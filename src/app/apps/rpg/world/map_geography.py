"""A world's land, from its atlas and seed (docs/rpg/design/maps.md): one field the world map and every region map
sample, so a coast or a river is where it is at every zoom.

Everything is a pure function of the seed and the atlas: integer value noise, region anchors from the atlas's
compass positions, land against sea, terrain by each region's kind, rivers running down to the sea, and every place's
position chosen by its setting. World coordinates span ``WORLD_WIDTH`` by ``WORLD_HEIGHT``.
"""

from __future__ import annotations

import heapq
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from math import hypot

from app.apps.rpg.world.map_atlas import AtlasPlace, MapAtlas
from app.apps.rpg.world.map_raised import beside, is_laid, laid_nodes
from app.apps.rpg.world.world_graph import RpgRegionGraph

Point = tuple[int, int]
WORLD_WIDTH = 16000
WORLD_HEIGHT = 10000
WORLD_CELL = 250
REGION_SPAN = (4800, 3040)  # the world rectangle a region map shows (its map is 2.5 times larger)
_CENTER = (WORLD_WIDTH // 2, WORLD_HEIGHT // 2)
_STEP = {"center": (0, 0), "north": (0, -1), "north-east": (1, -1), "east": (1, 0), "south-east": (1, 1),
         "south": (0, 1), "south-west": (-1, 1), "west": (-1, 0), "north-west": (-1, -1)}
_PLACE_SPACING = 820
_WATER = {"~", "="}
_COLUMNS = WORLD_WIDTH // WORLD_CELL
_ROWS = WORLD_HEIGHT // WORLD_CELL


def mixed_seed(seed: int, *tokens: str) -> int:
    value = (int(seed) ^ 0xCBF29CE484222325) & 0xFFFFFFFFFFFFFFFF
    for token in tokens:
        for byte in token.encode("utf-8"):
            value = ((value ^ byte) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return value


def lattice(seed: int, x: int, y: int) -> int:
    """A hash of a lattice point, 0..1023."""
    value = (seed ^ (x * 0x27D4EB2D) ^ (y * 0x165667B1)) & 0xFFFFFFFF
    value = ((value ^ (value >> 15)) * 0x2C1B3C6D) & 0xFFFFFFFF
    value = ((value ^ (value >> 12)) * 0x297A2D39) & 0xFFFFFFFF
    return (value ^ (value >> 15)) & 0x3FF


def value_noise(seed: int, x: int, y: int, scale: int) -> int:
    """Smooth integer value noise, 0..1023, with features about ``scale`` apart."""
    gx, fx = divmod(int(x), scale)
    gy, fy = divmod(int(y), scale)
    wx, wy = _smooth(fx * 1024 // scale), _smooth(fy * 1024 // scale)
    top = lattice(seed, gx, gy) * (1024 - wx) + lattice(seed, gx + 1, gy) * wx
    bottom = lattice(seed, gx, gy + 1) * (1024 - wx) + lattice(seed, gx + 1, gy + 1) * wx
    return (top * (1024 - wy) + bottom * wy) >> 20


def fractal_noise(seed: int, x: int, y: int, scale: int) -> int:
    """Three octaves of value noise, 0..1023."""
    return (value_noise(seed, x, y, scale) * 4 + value_noise(seed + 1, x, y, max(1, scale // 2)) * 2
            + value_noise(seed + 2, x, y, max(1, scale // 4))) // 7


@dataclass(frozen=True)
class WorldGeography:
    seed: int
    atlas: MapAtlas
    graph: RpgRegionGraph

    @cached_property
    def anchors(self) -> dict[str, Point]:
        """Each region's heart in world coordinates: its compass slot, shared slots spread apart, a little jitter."""
        anchors: dict[str, Point] = {}
        taken: dict[str, int] = {}
        reach_x, reach_y = (4300, 2700) if len(self.atlas.regions) > 1 else (0, 0)
        for region in sorted(self.atlas.regions, key=lambda item: item.id):
            dx, dy = _STEP.get(region.position, (0, 0))
            index = taken.get(region.position, 0)
            taken[region.position] = index + 1
            side = (index + 1) // 2 * (1 if index % 2 else -1)
            spread_x, spread_y = (-dy * 1500 * side, dx * 1100 * side) if (dx or dy) else (1500 * side, 1100 * side)
            jitter = mixed_seed(self.seed, "anchor", region.id)
            x = _CENTER[0] + dx * reach_x + spread_x + (jitter % 601) - 300
            y = _CENTER[1] + dy * reach_y + spread_y + (jitter // 601 % 401) - 200
            anchors[region.id] = (_clamp(x, 1800, WORLD_WIDTH - 1800), _clamp(y, 1500, WORLD_HEIGHT - 1500))
        return anchors

    def landness(self, x: int, y: int) -> int:
        """Above zero on land: near a region's heart, wobbled by noise, pulled back on the sea's side."""
        if not self.anchors:
            return 1
        nearest = min(hypot(x - ax, y - ay) for ax, ay in self.anchors.values())
        radius = 4200 if len(self.anchors) > 1 else 4600
        wobble = (fractal_noise(mixed_seed(self.seed, "land"), x, y, 2600) - 512) * 3
        value = radius - nearest + wobble
        sea = self.atlas.sea
        if sea == "none":
            value += 2600
        elif sea == "around":
            edge = min(x, y, WORLD_WIDTH - x, WORLD_HEIGHT - y)
            value -= max(0, 1500 - edge) * 3
        elif sea in _STEP:
            dx, dy = _STEP[sea]
            length = hypot(dx, dy)
            reach = max((ax - _CENTER[0]) * dx / length + (ay - _CENTER[1]) * dy / length for ax, ay in self.anchors.values())
            along = (x - _CENTER[0]) * dx / length + (y - _CENTER[1]) * dy / length
            value -= max(0.0, along - reach - 900) * 2.2
            value += 900  # the rest of the land reaches the map's other edges
        return int(value)

    def region_at(self, x: int, y: int) -> str:
        if not self.anchors:
            return ""
        def weight(item: tuple[str, Point]) -> tuple[float, str]:
            region_id, (ax, ay) = item
            bend = (value_noise(mixed_seed(self.seed, "border", region_id), x, y, 2200) - 512) * 1.6
            return hypot(x - ax, y - ay) - bend, region_id
        return min(self.anchors.items(), key=weight)[0]

    @cached_property
    def regions_grid(self) -> tuple[tuple[str, ...], ...]:
        """The region of each world cell (``WORLD_CELL``), whether land or sea."""
        return tuple(tuple(self.region_at(*_cell_center(column, row, WORLD_CELL)) for column in range(_COLUMNS))
                     for row in range(_ROWS))

    def cell_of(self, x: int, y: int) -> tuple[int, int]:
        return _clamp(x // WORLD_CELL, 0, _COLUMNS - 1), _clamp(y // WORLD_CELL, 0, _ROWS - 1)

    def code_at(self, x: int, y: int, *, detail: bool = False, region_id: str | None = None) -> str:
        """The terrain code of a world point (``map_contracts.TERRAIN_CODES``); shore is decided on a grid."""
        if self.landness(x, y) <= 0:
            return "~"
        region_id = self.region_at(x, y) if region_id is None else region_id
        terrain = self.atlas.region(region_id).terrain
        broad = fractal_noise(mixed_seed(self.seed, "broad"), x, y, 1800)
        patch = fractal_noise(mixed_seed(self.seed, "patch"), x, y, 900)
        if detail:
            fine = value_noise(mixed_seed(self.seed, "fine"), x, y, 260) - 512
            broad, patch = broad + fine // 5, patch + fine // 4
        anchor = self.anchors.get(region_id, _CENTER)
        core = hypot(x - anchor[0], y - anchor[1]) < 1300 + (broad - 512)
        return _terrain_code(terrain, broad, patch, core)

    @cached_property
    def grid(self) -> tuple[str, ...]:
        """The world at ``WORLD_CELL`` resolution, shore marked."""
        regions = self.regions_grid
        rows = [[self.code_at(*_cell_center(column, row, WORLD_CELL), region_id=regions[row][column])
                 for column in range(_COLUMNS)] for row in range(_ROWS)]
        return _with_shore(rows)

    @cached_property
    def river_distance(self) -> tuple[tuple[int, ...], ...]:
        """World cells from each cell to the nearest river."""
        touched = {self.cell_of(*point) for river in self.rivers for a, b in zip(river, river[1:])
                   for point in (a, ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2))}
        return _distance_from(touched, _COLUMNS, _ROWS)

    @cached_property
    def rivers(self) -> tuple[tuple[Point, ...], ...]:
        """Rivers from high ground down to the sea (or the map's edge), one from each region that has high ground."""
        rows = self.grid
        height, width = len(rows), len(rows[0])
        distance = _sea_distance(rows)
        def elevation(column: int, row: int) -> int:
            code = rows[row][column]
            return distance[row][column] * 10 + {"m": 60, "h": 30, "v": 40}.get(code, 0) + lattice(
                mixed_seed(self.seed, "slope"), column, row) % 9
        rivers: list[tuple[Point, ...]] = []
        used: set[tuple[int, int]] = set()
        for region in sorted(self.atlas.regions, key=lambda item: item.id):
            if region.terrain in {"desert", "urban", "volcanic"}:
                continue
            cells = [(elevation(c, r), c, r) for r in range(1, height - 1) for c in range(1, width - 1)
                     if rows[r][c] not in _WATER and rows[r][c] != "s" and self.regions_grid[r][c] == region.id]
            if len(cells) < 12:
                continue
            cells.sort(reverse=True)
            top = cells[: max(1, len(cells) // 12)]
            _, column, row = top[mixed_seed(self.seed, "source", region.id) % len(top)]
            path = [(column, row)]
            while len(path) < 160:
                c, r = path[-1]
                if rows[r][c] in _WATER or (c, r) in used and len(path) > 1:
                    break
                if c in (0, width - 1) or r in (0, height - 1):
                    break
                options = [(elevation(c + dc, r + dr), c + dc, r + dr) for dc, dr in
                           ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1))]
                best = min(options)
                if best[0] >= elevation(c, r) and rows[best[2]][best[1]] not in _WATER:
                    break
                path.append((best[1], best[2]))
            if len(path) < 6:
                continue
            used.update(path)
            rivers.append(tuple(_cell_center(c, r, WORLD_CELL) for c, r in path))
        return tuple(rivers)

    @cached_property
    def positions(self) -> dict[str, Point]:
        """Every town's and site's world position (a building stands at its town's). What was raised or found in play
        comes last, in the order it came and inside its region's window (building-and-places.md, section 8.4)."""
        placed: dict[str, Point] = dict(self._own_positions)
        for node in laid_nodes(self.graph):
            place = self.atlas.place(node.id)
            if place is not None and place.kind != "building":
                placed[node.id] = self._raised_point(place, node.region_id, placed)
        for place in self.atlas.places:
            if place.kind == "building":
                placed[place.location_id] = placed.get(place.host) or self.anchors.get(
                    self.graph.locations[place.location_id].region_id, _CENTER)
        return placed

    @cached_property
    def _own_positions(self) -> dict[str, Point]:
        """Where the world's own towns and sites stand, whatever was raised or found."""
        placed: dict[str, Point] = {}
        laid = {node.id for node in laid_nodes(self.graph)}
        places = sorted((item for item in self.atlas.places if item.kind != "building" and item.location_id not in laid),
                        key=lambda item: (item.kind != "town", -_size_rank(item.size), item.location_id))
        for place in places:
            node = self.graph.locations.get(place.location_id)
            if node is None:
                continue
            placed[place.location_id] = self._place(place, node.region_id, placed)
        return placed

    def _raised_point(self, place: AtlasPlace, region_id: str, placed: Mapping[str, Point]) -> Point:
        """The nearest free land in the region to the place it was raised beside or leads to (a building's town), inside
        the region's window."""
        left, top = self.region_window(region_id)
        by = beside(self.graph, place.location_id)
        end = self.atlas.place(by)
        at = placed.get(end.host if end is not None and end.host else by) or self.anchors.get(region_id, _CENTER)
        for spacing in (_PLACE_SPACING // 2, _PLACE_SPACING // 4, _PLACE_SPACING // 8):
            near = [(hypot(x - at[0], y - at[1]), x, y)
                    for y in range(top + 250, top + REGION_SPAN[1] - 249, 125)
                    for x in range(left + 250, left + REGION_SPAN[0] - 249, 125)
                    if self._open_land(x, y, region_id)
                    and all(hypot(x - px, y - py) >= spacing for px, py in placed.values())]
            if near:
                return min(near)[1:]
        return at

    def _open_land(self, x: int, y: int, region_id: str) -> bool:
        column, row = self.cell_of(x, y)
        return self.grid[row][column] not in _WATER and self.regions_grid[row][column] == region_id

    def region_window(self, region_id: str) -> tuple[int, int]:
        """The top-left world corner of a region map's window, kept inside the world."""
        ax, ay = self.anchors.get(region_id, _CENTER)
        members = [point for location_id, point in self._window_members()
                   if (node := self.graph.locations.get(location_id)) is not None and node.region_id == region_id]
        if members:
            ax = (ax + sum(x for x, _ in members) // len(members)) // 2
            ay = (ay + sum(y for _, y in members) // len(members)) // 2
        width, height = REGION_SPAN
        return _clamp(ax - width // 2, 0, WORLD_WIDTH - width), _clamp(ay - height // 2, 0, WORLD_HEIGHT - height)

    def _window_members(self) -> list[tuple[str, Point]]:
        """The world's own places with the points they stand at, buildings at their towns: what was raised or found
        moves no region's window."""
        points = [(place.location_id, self._own_positions.get(place.host) or self.anchors.get(
                      self.graph.locations[place.location_id].region_id, _CENTER))
                  for place in self.atlas.places if place.kind == "building"
                  and not is_laid(self.graph.locations[place.location_id])]
        return [*self._own_positions.items(), *points]

    def _place(self, place: AtlasPlace, region_id: str, placed: Mapping[str, Point]) -> Point:
        """The best land in the place's region at least a spacing from the others; in a crowded region the spacing
        shrinks before two places share a point (the region's anchor is the last resort)."""
        for spacing in (_PLACE_SPACING, _PLACE_SPACING // 2, _PLACE_SPACING // 4):
            found = self._place_spaced(place, region_id, placed, spacing)
            if found is not None:
                return found
        return self.anchors.get(region_id, _CENTER)

    def _place_spaced(self, place: AtlasPlace, region_id: str, placed: Mapping[str, Point], spacing: int) -> Point | None:
        anchor = self.anchors.get(region_id, _CENTER)
        width, height = REGION_SPAN
        best: tuple[float, Point] | None = None
        salt = mixed_seed(self.seed, "place", place.location_id)
        for row in range(-height // 2 + 450, height // 2 - 449, 125):
            for column in range(-width // 2 + 450, width // 2 - 449, 125):
                x, y = anchor[0] + column, anchor[1] + row
                if not (300 <= x <= WORLD_WIDTH - 300 and 300 <= y <= WORLD_HEIGHT - 300):
                    continue
                column_index, row_index = self.cell_of(x, y)
                code = self.grid[row_index][column_index]
                if code in _WATER or self.regions_grid[row_index][column_index] != region_id:
                    continue
                if any(hypot(x - px, y - py) < spacing for px, py in placed.values()):
                    continue
                distance = hypot(column, row)
                score = distance * 0.55 if place.kind == "town" else abs(distance - 1300) * 0.45
                score -= self._setting_fit(place.setting, x, y, code)
                if code == "m" and place.setting != "mountain":
                    score += 1400
                score += lattice(salt, column // 125, row // 125) % 260
                if best is None or score < best[0]:
                    best = (score, (x, y))
        return best[1] if best else None

    def _setting_fit(self, setting: str, x: int, y: int, code: str) -> int:
        column, row = self.cell_of(x, y)
        if setting == "coast":
            return 2200 if code == "s" else (1000 if self.sea_distance[row][column] <= 2 else 0)
        if setting in {"river", "lake"}:
            gap = self.river_distance[row][column]
            return 2000 if gap <= 1 else (900 if gap <= 2 else 0)
        wanted = {"hills": "h", "mountain": "m", "forest": "f", "plain": "p", "swamp": "w", "desert": "d"}.get(setting)
        return 1600 if wanted == code else 0

    @cached_property
    def sea_distance(self) -> tuple[tuple[int, ...], ...]:
        return tuple(tuple(row) for row in _sea_distance(self.grid))


def terrain_rows(geography: WorldGeography, origin: Point, span: tuple[int, int], cell: int, *,
                 detail: bool, scale: float = 1.0) -> tuple[str, ...]:
    """The terrain of a world window as rows of codes, ``cell`` map units a cell (a map ``scale`` times the world)."""
    columns, rows_count = -(-int(span[0] * scale) // cell), -(-int(span[1] * scale) // cell)
    rows = []
    for row in range(rows_count):
        line = []
        for column in range(columns):
            x = origin[0] + int((column * cell + cell // 2) / scale)
            y = origin[1] + int((row * cell + cell // 2) / scale)
            line.append(geography.code_at(x, y, detail=detail))
        rows.append(line)
    return _with_shore(rows)


def _with_shore(rows: list[list[str]]) -> tuple[str, ...]:
    """Land next to the sea is shore (but not a mountain)."""
    height, width = len(rows), len(rows[0])
    shore = [(column, row) for row in range(height) for column in range(width)
             if rows[row][column] not in _WATER and rows[row][column] != "m"
             and any(0 <= row + dr < height and 0 <= column + dc < width and rows[row + dr][column + dc] == "~"
                     for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    for column, row in shore:
        rows[row][column] = "s"
    return tuple("".join(line) for line in rows)


def _distance_from(cells: set[tuple[int, int]], width: int, height: int) -> tuple[tuple[int, ...], ...]:
    far = width * height
    distance = [[far] * width for _ in range(height)]
    queue = sorted(cells)
    for column, row in queue:
        distance[row][column] = 0
    head = 0
    while head < len(queue):
        column, row = queue[head]
        head += 1
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nc, nr = column + dc, row + dr
            if 0 <= nc < width and 0 <= nr < height and distance[nr][nc] == far:
                distance[nr][nc] = distance[row][column] + 1
                queue.append((nc, nr))
    return tuple(tuple(line) for line in distance)


def least_cost_path(rows: Sequence[str], start: tuple[int, int], goal: tuple[int, int],
                    extra: Mapping[tuple[int, int], int] | None = None) -> list[tuple[int, int]]:
    """Cells from start to goal across the terrain, cheapest first (roads keep to easy ground); ``extra`` adds cost
    (a river crossing) or takes it away (a road already there)."""
    costs = {"p": 10, "s": 12, "u": 10, "d": 14, "t": 16, "f": 20, "h": 26, "w": 30, "v": 30, "=": 70, "m": 90, "~": 400}
    height, width = len(rows), len(rows[0])
    extra = extra or {}
    frontier = [(0, start)]
    came: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    spent = {start: 0}
    while frontier:
        _, current = heapq.heappop(frontier)
        if current == goal:
            break
        cx, cy = current
        for dx, dy, step in ((1, 0, 10), (-1, 0, 10), (0, 1, 10), (0, -1, 10), (1, 1, 14), (-1, 1, 14), (1, -1, 14), (-1, -1, 14)):
            nx, ny = cx + dx, cy + dy
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            cost = spent[current] + step * max(1, costs.get(rows[ny][nx], 20) + extra.get((nx, ny), 0)) // 10
            if cost < spent.get((nx, ny), 1 << 60):
                spent[(nx, ny)] = cost
                came[(nx, ny)] = current
                heapq.heappush(frontier, (cost + 10 * max(abs(goal[0] - nx), abs(goal[1] - ny)), (nx, ny)))
    if goal not in came:
        return [start, goal]
    path = [goal]
    while (previous := came[path[-1]]) is not None:
        path.append(previous)
    return path[::-1]


def _terrain_code(terrain: str, broad: int, patch: int, core: bool) -> str:
    if terrain == "forest":
        return "p" if broad < 330 else ("h" if patch > 770 else "f")
    if terrain == "mountain":
        return "m" if core or broad > 600 else ("f" if patch < 300 else "h")
    if terrain == "desert":
        return "h" if broad > 730 else "d"
    if terrain == "volcanic":
        return "m" if core and broad > 450 else ("h" if patch > 760 else "v")
    if terrain == "swamp":
        return "=" if broad > 680 else ("f" if patch > 640 else "w")
    if terrain == "tundra":
        return "m" if broad > 680 else "t"
    if terrain == "coast":
        return "f" if broad > 720 else "p"
    if terrain == "urban":
        return "p" if broad > 760 else "u"
    return "f" if broad > 640 else ("h" if patch > 720 else "p")


def _sea_distance(rows: Sequence[str]) -> list[list[int]]:
    """Cells from each cell to the sea (to the map's edge when there is none), breadth first."""
    height, width = len(rows), len(rows[0])
    far = height * width
    distance = [[far] * width for _ in range(height)]
    queue = [(c, r) for r in range(height) for c in range(width) if rows[r][c] == "~"]
    if not queue:
        queue = [(c, r) for r in range(height) for c in range(width) if c in (0, width - 1) or r in (0, height - 1)]
    for c, r in queue:
        distance[r][c] = 0
    head = 0
    while head < len(queue):
        c, r = queue[head]
        head += 1
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nc, nr = c + dc, r + dr
            if 0 <= nc < width and 0 <= nr < height and distance[nr][nc] == far:
                distance[nr][nc] = distance[r][c] + 1
                queue.append((nc, nr))
    return distance


def _cell_center(column: int, row: int, cell: int) -> Point:
    return column * cell + cell // 2, row * cell + cell // 2


def _size_rank(size: str) -> int:
    return {"city": 3, "town": 2, "village": 1}.get(size, 0)


def _smooth(t: int) -> int:
    return t * t * (3 * 1024 - 2 * t) >> 20


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, int(value)))


__all__ = ["REGION_SPAN", "WORLD_CELL", "WORLD_HEIGHT", "WORLD_WIDTH", "WorldGeography", "fractal_noise", "lattice",
           "least_cost_path", "mixed_seed", "terrain_rows", "value_noise"]
