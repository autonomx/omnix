"""A building's inside, laid out from its plan (docs/rpg/design/maps.md): walls, rooms, a door and furniture.

The interior is a grid of ``CELL`` map units: outside, walls and floors (wood, tile, carpet, stone, an open yard,
a dance floor, grass). A plan names the building's shape (square, or round with its corners cut) and its rooms (a
front room and up to three back rooms behind an inner wall, each with a doorway) and the furniture in each: against the
back wall, against a side wall, free-standing, or the room's centrepiece in its middle. Each piece is kept only if the
door still reaches it and every room. A role's own plan keeps its fixed size; any other plan's building grows, within
the map, until everything in it fits. A site's ground is laid out the same way in the open (shape ``open``, roadmap §7
Q-67): the ground runs to the map's edges, its areas lie side by side with no walls between, the way in is at the
bottom, and its far side may be water, where a piece may be moored beside the shore (``water``: a boat), or rock may
close it in (``edge``). Pure and seeded.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from app.apps.rpg.world.map_contracts import (
    MapBounds,
    MapDefinition,
    MapLabelDefinition,
    MapObjectDefinition,
    MapPieceDrawing,
    MapPolygon,
    MapRenderOrder,
    MapTerrain,
)
from app.apps.rpg.world.map_geography import lattice, mixed_seed
from app.apps.rpg.world.map_serialization import with_definition_revision

CELL = 200
COLUMNS, ROWS = 24, 16
WIDTH, HEIGHT = COLUMNS * CELL, ROWS * CELL
Cell = tuple[int, int]

# The building's inside size (columns, rows, walls included) and its back rooms (name, floor), by role.
_SHELL = {"house": (14, 9), "healer": (16, 10), "shrine": (14, 12), "smithy": (16, 10), "stable": (18, 10),
          "storehouse": (16, 10), "market": (20, 11), "inn": (20, 12), "hall": (20, 13)}
_FRONT = {"house": ("living", "."), "healer": ("ward", "."), "shrine": ("nave", ","), "smithy": ("workshop", ","),
          "stable": ("stalls", ","), "storehouse": ("store", ","), "market": ("hall", ","), "inn": ("common", "."),
          "hall": ("great", ".")}
_BACK = {"house": (("bedroom", "."), ("kitchen", ",")), "healer": (("surgery", ","), ("stores", ".")),
         "smithy": (("storeroom", "."),), "inn": (("kitchen", ","), ("cellar", ",")),
         "hall": (("office", "."), ("archive", "."))}
# Furniture by room: (kind, label, width, height, where) where is "back" (against the back wall), "side" (against a
# side wall), or "free" (standing in the room with space around it); a kind may repeat.
_FURNITURE: dict[str, tuple[tuple[str, str, int, int, str], ...]] = {
    "common": (("counter", "Bar counter", 4, 1, "back"), ("hearth", "Hearth", 2, 1, "back"),
               ("table", "Table", 2, 2, "free"), ("table", "Table", 2, 2, "free"), ("table", "Table", 2, 2, "free"),
               ("stairs", "Stairs", 2, 2, "side"), ("barrel", "Barrel", 1, 1, "side")),
    "kitchen": (("stove", "Stove", 2, 1, "back"), ("shelf", "Shelf", 2, 1, "side"), ("table", "Worktable", 2, 1, "free")),
    "cellar": (("barrel", "Barrel", 1, 1, "back"), ("barrel", "Barrel", 1, 1, "back"), ("crate", "Crates", 1, 1, "side")),
    "workshop": (("forge", "Forge", 2, 2, "back"), ("anvil", "Anvil", 1, 1, "free"), ("rack", "Weapon rack", 3, 1, "side"),
                 ("barrel", "Quench barrel", 1, 1, "free"), ("bench", "Workbench", 2, 1, "back")),
    "storeroom": (("shelf", "Shelf", 2, 1, "back"), ("crate", "Crates", 1, 1, "side"), ("crate", "Crates", 1, 1, "side")),
    "nave": (("altar", "Altar", 3, 1, "back"), ("pew", "Pew", 4, 1, "free"), ("pew", "Pew", 4, 1, "free"),
             ("pew", "Pew", 4, 1, "free"), ("candles", "Candles", 1, 1, "side"), ("candles", "Candles", 1, 1, "side")),
    "hall": (("stall", "Stall", 3, 2, "free"), ("stall", "Stall", 3, 2, "free"), ("stall", "Stall", 3, 2, "free"),
             ("stall", "Stall", 3, 2, "free"), ("crate", "Crates", 1, 1, "side"), ("crate", "Crates", 1, 1, "side")),
    "store": (("shelf", "Shelves", 4, 1, "back"), ("shelf", "Shelves", 1, 3, "side"), ("crate", "Crates", 2, 2, "free"),
              ("crate", "Crates", 2, 2, "free"), ("barrel", "Barrel", 1, 1, "side")),
    "stalls": (("stall_box", "Stall", 3, 2, "back"), ("stall_box", "Stall", 3, 2, "back"), ("stall_box", "Stall", 3, 2, "back"),
               ("trough", "Trough", 3, 1, "side"), ("hay", "Hay", 2, 1, "free")),
    "ward": (("bed", "Bed", 1, 2, "back"), ("bed", "Bed", 1, 2, "back"), ("bed", "Bed", 1, 2, "back"),
             ("cabinet", "Medicine cabinet", 2, 1, "side"), ("table", "Table", 2, 1, "free")),
    "surgery": (("table", "Treatment table", 2, 1, "free"), ("shelf", "Shelf", 2, 1, "back")),
    "stores": (("shelf", "Shelf", 2, 1, "back"), ("crate", "Crates", 1, 1, "side")),
    "living": (("hearth", "Hearth", 2, 1, "back"), ("table", "Table", 2, 2, "free"), ("chest", "Chest", 1, 1, "side")),
    "bedroom": (("bed", "Bed", 2, 2, "back"), ("chest", "Chest", 1, 1, "side")),
    "great": (("long_table", "Long table", 6, 2, "free"), ("throne", "High seat", 2, 1, "back"),
              ("banner", "Banner", 1, 1, "side"), ("banner", "Banner", 1, 1, "side")),
    "office": (("desk", "Desk", 2, 1, "free"), ("bookcase", "Bookcase", 2, 1, "back")),
    "archive": (("bookcase", "Bookcase", 2, 1, "back"), ("bookcase", "Bookcase", 2, 1, "back"),
                ("bookcase", "Bookcase", 1, 2, "side")),
}
_ROOM_LABELS = {"common": "Common room", "great": "Great hall", "hall": "Market hall", "nave": "Nave",
                "stalls": "Stalls", "store": "Store", "workshop": "Workshop", "ward": "Ward", "living": "Living room"}


PLACEMENTS = frozenset({"back", "side", "free", "center", "water"})
FLOORS = frozenset({".", ",", "k", "r", "y", "n", "g"})  # wood, tile, carpet, stone, yard, dance, grass (map_contracts)
SHAPES = frozenset({"square", "round", "open"})
# A building in ruins (building-and-places.md, 8.4): what stands of its walls, on open ground. No design may ask for it.
RUIN = "ruin"
_OPEN_AIR = frozenset({"open", RUIN})
# An open site's edges: water along its far side, rock all round it, or cliffs along its two sides.
EDGES = frozenset({"", "water", "rock", "cliffs"})
# An open ground's road, by its width in cells: a road two, a trail one; its floor is the yard's, a bridge's wood.
ROADS = {"": 0, "road": 2, "trail": 1}
_ROAD_FLOOR, _BRIDGE_FLOOR = "y", "."
WATER, ROCK = "=", "o"
_WATER_ROWS = 3
# The sizes a plan's building grows through (columns, rows, walls included), all inside the map with a margin.
_GROWTH = ((14, 9), (16, 10), (18, 11), (20, 12), (22, 13), (22, 14))


@dataclass(frozen=True)
class PlannedPiece:
    """A piece of furniture a room asks for: its kind (how it is drawn), label, size in cells and where it goes."""

    kind: str
    label: str
    width: int
    height: int
    where: str

    def __post_init__(self) -> None:
        if not self.kind or not 1 <= self.width <= 6 or not 1 <= self.height <= 6 or self.where not in PLACEMENTS:
            raise ValueError("invalid_planned_piece")


@dataclass(frozen=True)
class RoomPlan:
    name: str
    label: str
    floor: str
    pieces: tuple[PlannedPiece, ...]

    def __post_init__(self) -> None:
        if not self.name or self.floor not in FLOORS:
            raise ValueError("invalid_room_plan")


@dataclass(frozen=True)
class InteriorPlan:
    """The rooms of a building, the front room first; ``size`` is where it starts, and only a fitted plan grows."""

    rooms: tuple[RoomPlan, ...]
    size: tuple[int, int] = (14, 9)
    fitted: bool = True
    shape: str = "square"
    edge: str = ""  # an open site's (``EDGES``); a walled shape has none
    # An open ground's road (``ROADS``): from the way in to the far edge, kept clear; ``bridge``: it crosses the
    # water along the far side (a river) on a bridge, rather than stopping at its bank (maps.md, "Wayside grounds").
    road: str = ""
    bridge: bool = False

    def __post_init__(self) -> None:
        names = [room.name for room in self.rooms]
        if not 1 <= len(self.rooms) <= 4 or len(set(names)) != len(names) or self.shape not in SHAPES | {RUIN}:
            raise ValueError("invalid_interior_plan")
        if self.edge not in EDGES or (self.edge and self.shape != "open"):
            raise ValueError("invalid_interior_edge")
        if self.road not in ROADS or ((self.road or self.bridge) and self.shape != "open"):
            raise ValueError("invalid_interior_road")
        if not (8 <= self.size[0] <= COLUMNS - 2 and 6 <= self.size[1] <= ROWS - 1):
            raise ValueError("invalid_interior_size")


def role_plan(role: str) -> InteriorPlan:
    """A role's own plan: its fixed size, front room and back rooms, each furnished as the tables say."""
    role = role if role in _SHELL else "house"

    def room(name: str, floor: str) -> RoomPlan:
        pieces = tuple(PlannedPiece(kind, label, width, height, where)
                       for kind, label, width, height, where in _FURNITURE.get(name, ()))
        return RoomPlan(name, _ROOM_LABELS.get(name, name.title()), floor, pieces)

    front = room(*_FRONT[role])
    return InteriorPlan((front, *(room(name, floor) for name, floor in _BACK.get(role, ()))), _SHELL[role], fitted=False)


@dataclass(frozen=True)
class InteriorRoom:
    name: str
    label: str
    floor: str
    cells: frozenset[Cell]
    back_row: int
    side_columns: tuple[int, int]


def interior_map_definition(*, map_id: str, location_id: str, name: str, role: str, seed: int,
                            parent_map_id: str | None, art_style: str, plan: InteriorPlan | None = None,
                            drawings: tuple[MapPieceDrawing, ...] = (), design: str = "",
                            design_undo: bool = False) -> MapDefinition:
    """The inside of a building: its rooms on a grid, a door in its front wall and its furniture. Without a plan of
    its own, the building is its role's. ``drawings`` are the drawings of a design's own furniture (only those placed
    are kept); ``design`` says whether the plan is a design, or one is on its way."""
    plan = plan or role_plan(role)
    salt = mixed_seed(seed, "interior", map_id)
    sizes = [plan.size]
    if plan.fitted and plan.shape != "open":  # an open site's ground is the whole map
        sizes += [size for size in _GROWTH if size[0] >= plan.size[0] and size[1] >= plan.size[1] and size != plan.size]
    best: _Layout | None = None
    for size in sizes:
        layout = _lay_out(plan, size, salt)
        if best is None or layout.score > best.score:
            best = layout
        if layout.complete:
            break
    assert best is not None
    grid, rooms, door, pieces = best.grid, best.rooms, best.door, best.pieces
    objects = [entrance_object(location_id, name, door, open_air=plan.shape in _OPEN_AIR)]
    for index, (kind, label, column, row, width, height) in enumerate(pieces):
        objects.append(piece_object(map_id, index, kind, label, column, row, width, height))
    labels = tuple(
        MapLabelDefinition(f"label:{map_id}:{room.name}", room.label, *_room_label_point(room), priority=40)
        for room in rooms
    )
    used = {kind for kind, *_ in pieces}
    drawn = tuple(sorted((drawing for drawing in drawings if drawing.kind in used), key=lambda item: item.kind))
    return with_definition_revision(MapDefinition(
        map_id=map_id, level="interior", bounds=MapBounds(width=WIDTH, height=HEIGHT), seed=seed,
        objects=tuple(objects), labels=labels, parent_map_id=parent_map_id,
        terrain=MapTerrain(cell=CELL, rows=tuple("".join(line) for line in grid)), art_style=art_style,
        pieces=drawn, design=design, design_undo=design_undo))


@dataclass(frozen=True)
class _Layout:
    grid: list[list[str]]
    rooms: list[InteriorRoom]
    door: Cell
    pieces: list[tuple[str, str, int, int, int, int]]  # kind, label, column, row, width, height
    centres: tuple[int, int]  # centrepieces placed, asked for
    placed: tuple[int, int]  # pieces placed, asked for

    @property
    def complete(self) -> bool:
        return self.placed[0] == self.placed[1]

    @property
    def score(self) -> tuple[int, int]:
        return self.centres[0], self.placed[0]


def _lay_out(plan: InteriorPlan, size: tuple[int, int], salt: int) -> _Layout:
    """The plan in a building of ``size``: its shell, then each room's centrepieces and the rest in the plan's order."""
    grid, rooms, door = (_open_shell(plan, salt) if plan.shape == "open" else _ruin_shell(plan, size, salt)
                         if plan.shape == RUIN else _shell(plan, size, salt))
    blocked: set[Cell] = {(column, row) for row, line in enumerate(grid) for column, code in enumerate(line)
                          if code in _CLOSED}
    inside_door = (door[0], door[1] - 1)
    clear = _road_cells(plan, door) | {inside_door}  # walked on, never built on
    pieces: list[tuple[str, str, int, int, int, int]] = []
    afloat: set[Cell] = set()  # the water pieces are moored in
    centres = [0, 0]
    for room, room_plan in zip(rooms, plan.rooms):
        order = sorted(enumerate(room_plan.pieces), key=lambda item: item[1].where != "center")
        for index, piece in order:
            centres[1] += piece.where == "center"
            if piece.where == "water":
                spot = _mooring(grid, room, piece.width, piece.height, afloat | clear, salt, index)
            else:
                spot = _spot(room, piece.where, piece.width, piece.height, blocked | clear, salt, index)
            if spot is None:
                continue
            cells = {(spot[0] + dx, spot[1] + dy) for dx in range(piece.width) for dy in range(piece.height)}
            placed = (piece.kind, piece.label, *spot, piece.width, piece.height)
            if not _all_reachable(grid, blocked | cells, inside_door, rooms, pieces + [placed]):
                continue
            blocked |= cells
            afloat |= cells if piece.where == "water" else set()
            pieces.append(placed)
            centres[0] += piece.where == "center"
    asked = sum(len(room.pieces) for room in plan.rooms)
    return _Layout(grid, rooms, door, pieces, (centres[0], centres[1]), (len(pieces), asked))


def _back_depth(plan: InteriorPlan, height: int) -> int:
    """The back rooms' depth in rows: a role's by the building's height; a fitted plan's by what they hold."""
    if not plan.fitted:
        return max(3, (height - 2) * 2 // 5)
    need = 3
    for room in plan.rooms[1:]:
        for piece in room.pieces:
            need = max(need, piece.height + (2 if piece.where in {"free", "center"} else 1))
    return min(need, height - 6)  # the front room keeps three rows at least (inner wall and outer walls aside)


def _shell(plan: InteriorPlan, size: tuple[int, int], salt: int) -> tuple[list[list[str]], list[InteriorRoom], Cell]:
    """Outer walls, the front room and the back rooms with their doorways, and the front door."""
    width, height = size
    left, top = (COLUMNS - width) // 2, ROWS - 1 - height
    right, bottom = left + width - 1, top + height - 1
    grid = [["x"] * COLUMNS for _ in range(ROWS)]
    front, backs = plan.rooms[0], plan.rooms[1:]
    for row in range(top, bottom + 1):
        for column in range(left, right + 1):
            edge = row in (top, bottom) or column in (left, right)
            grid[row][column] = "#" if edge else front.floor
    rooms: list[InteriorRoom] = []
    front_top = top + 1
    if backs:
        split = top + _back_depth(plan, height) + 1  # the inner wall's row
        front_top = split + 1
        for column in range(left + 1, right):
            grid[split][column] = "#"
        spans = _spans(left + 1, right - 1, len(backs))
        for index, (back, (start, end)) in enumerate(zip(backs, spans)):
            cells = set()
            for row in range(top + 1, split):
                for column in range(start, end + 1):
                    grid[row][column] = back.floor
                    cells.add((column, row))
            if index < len(spans) - 1:  # a wall between back rooms, with a doorway
                for row in range(top + 1, split):
                    grid[row][end + 1] = "#"
                grid[top + 1 + (split - top - 2) // 2][end + 1] = back.floor
            gap = start + 1 + lattice(salt, index, 7) % max(1, end - start - 1)
            grid[split][gap] = back.floor
            rooms.append(InteriorRoom(back.name, back.label, back.floor, frozenset(cells), top + 1, (start, end)))
    front_cells = frozenset((column, row) for row in range(front_top, bottom) for column in range(left + 1, right))
    rooms.insert(0, InteriorRoom(front.name, front.label, front.floor, front_cells, front_top, (left + 1, right - 1)))
    door_column = (left + right) // 2 + (lattice(salt, 3, 3) % 3) - 1
    grid[bottom][door_column] = front.floor
    if plan.shape == "round":
        _round_corners(grid, (left, top, right, bottom), 2 if min(width, height) < 11 else 3)
        rooms = [replace(room, cells=frozenset(cell for cell in room.cells if grid[cell[1]][cell[0]] not in _CLOSED))
                 for room in rooms]
    return grid, rooms, (door_column, bottom)


def _open_shell(plan: InteriorPlan, salt: int) -> tuple[list[list[str]], list[InteriorRoom], Cell]:
    """A site's ground in the open: the whole map, its far side water or rock round it as its edge says, the front area
    nearest the way in (the bottom edge) and the back areas beyond it side by side, with no walls between."""
    front, backs = plan.rooms[0], plan.rooms[1:]
    grid = [[front.floor] * COLUMNS for _ in range(ROWS)]
    door = ((COLUMNS - 1) // 2 + (lattice(salt, 3, 3) % 3) - 1, ROWS - 1)
    rocky = plan.edge in {"rock", "cliffs"}
    left, right = (1, COLUMNS - 2) if rocky else (0, COLUMNS - 1)
    top = _WATER_ROWS if plan.edge == "water" else 1 if plan.edge == "rock" else 0
    bottom = ROWS - 2 if plan.edge == "rock" else ROWS - 1
    if plan.edge == "water":
        for row in range(_WATER_ROWS):
            grid[row] = [WATER] * COLUMNS
    if rocky:
        _rock_edge(grid, plan.edge, door, salt)
    rooms: list[InteriorRoom] = []
    front_top = top
    if backs:
        split = top + _back_depth(plan, bottom - top + 2)  # as a building of this height, its walls included
        front_top = split
        for index, (back, (start, end)) in enumerate(zip(backs, _spans(left, right, len(backs)))):
            # No wall between two areas: the column a wall would take goes to the area on its left.
            end = end + 1 if index < len(backs) - 1 else end
            cells = {(column, row) for row in range(top, split) for column in range(start, end + 1)
                     if grid[row][column] != ROCK}
            for column, row in cells:
                grid[row][column] = back.floor
            rooms.append(InteriorRoom(back.name, back.label, back.floor, frozenset(cells), top, (start, end)))
    front_cells = frozenset((column, row) for row in range(front_top, bottom) for column in range(left, right + 1)
                            if grid[row][column] != ROCK)
    rooms.insert(0, InteriorRoom(front.name, front.label, front.floor, front_cells, front_top, (left, right)))
    for column, row in _road_cells(plan, door):  # through rock in its way; over the water only on a bridge
        grid[row][column] = _BRIDGE_FLOOR if grid[row][column] == WATER else _ROAD_FLOOR
    return grid, rooms, door


def _ruin_shell(plan: InteriorPlan, size: tuple[int, int], salt: int) -> tuple[list[list[str]], list[InteriorRoom], Cell]:
    """What stands of a building's outer walls on open ground, with gaps all along them: its corners always stand and
    the way in is where its door was. The map's way in is at its bottom edge, below that."""
    grid, rooms, (door_column, bottom) = _shell(plan, size, salt)
    walls = [(column, row) for row, line in enumerate(grid) for column, code in enumerate(line) if code == "#"]
    left, right = min(column for column, _ in walls), max(column for column, _ in walls)
    top = min(row for _, row in walls)
    corners = {(column, row) for column in (left, left + 1, right - 1, right) for row in (top, bottom)}
    for row in range(ROWS):
        for column in range(COLUMNS):
            if grid[row][column] == "x":
                grid[row][column] = "y"
    for column, row in walls:
        if (column, row) not in corners and lattice(salt, column * 31 + row, 19) % 5 < 2:
            grid[row][column] = "r"
    return grid, rooms, (door_column, ROWS - 1)


def _road_cells(plan: InteriorPlan, door: Cell) -> set[Cell]:
    """An open ground's road: from the way in straight to the far edge, as wide as its kind, stopping at the water
    along the far side unless it crosses it on a bridge; none without one."""
    width = ROADS[plan.road]
    if not width:
        return set()
    start = max(0, min(COLUMNS - width, door[0] - (width - 1) // 2))
    top = _WATER_ROWS if plan.edge == "water" and not plan.bridge else 0
    return {(column, row) for column in range(start, start + width) for row in range(top, ROWS)}


def _rock_edge(grid: list[list[str]], edge: str, door: Cell, salt: int) -> None:
    """Rock round the ground (``rock``) or along its two sides (``cliffs``), a cell deep, with seeded outcrops a cell
    further in and its corners filled; the way in, and the cell inside it, stay open."""
    rows = range(ROWS) if edge == "cliffs" else range(1, ROWS - 1)
    edge_cells = {(column, row) for row in range(ROWS) for column in (0, COLUMNS - 1)}
    if edge == "rock":
        edge_cells |= {(column, row) for column in range(COLUMNS) for row in (0, ROWS - 1)}
        edge_cells |= {(1, 1), (COLUMNS - 2, 1), (1, ROWS - 2), (COLUMNS - 2, ROWS - 2)}
    outcrops = {(column, row) for row in rows for column in (1, COLUMNS - 2) if lattice(salt, column * 31 + row, 11) % 3 == 0}
    if edge == "rock":
        outcrops |= {(column, row) for column in range(2, COLUMNS - 2) for row in (1, ROWS - 2)
                     if lattice(salt, column * 17 + row, 13) % 4 == 0}
    keep = {door, (door[0], door[1] - 1), (door[0], door[1] - 2)}
    for column, row in (edge_cells | outcrops) - keep:
        grid[row][column] = ROCK


def _round_corners(grid: list[list[str]], box: tuple[int, int, int, int], cut: int) -> None:
    """Cut each corner of the building on a diagonal ``cut`` cells deep, walling whatever is left beside the cut."""
    left, top, right, bottom = box
    corners = ((left, top, 1, 1), (right, top, -1, 1), (left, bottom, 1, -1), (right, bottom, -1, -1))
    for column, row, step_x, step_y in corners:
        cells = [(column + dx * step_x, row + dy * step_y) for dx in range(cut + 2) for dy in range(cut + 2)]
        outside = {(x, y) for x, y in cells if abs(x - column) + abs(y - row) < cut}
        for x, y in outside:
            grid[y][x] = "x"
        for x, y in cells:
            if (x, y) in outside or grid[y][x] in _CLOSED:
                continue
            if any((x + dx, y + dy) in outside for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                grid[y][x] = "#"


def _spans(start: int, end: int, count: int) -> list[tuple[int, int]]:
    """``count`` column ranges across [start, end], one wall column between each."""
    total = end - start + 1 - (count - 1)
    spans, column = [], start
    for index in range(count):
        width = total // count + (1 if index < total % count else 0)
        spans.append((column, column + width - 1))
        column += width + 1
    return spans


def _spot(room: InteriorRoom, where: str, width: int, height: int, blocked: set[Cell], salt: int,
          index: int) -> Cell | None:
    """The first free place for a piece in its room, by where it goes, tried from a seeded start."""
    left, right = room.side_columns
    rows = sorted({row for _, row in room.cells})
    candidates: list[Cell] = []
    if where == "back":
        candidates = [(column, room.back_row) for column in range(left, right - width + 2)]
    elif where == "side":
        for row in rows:
            candidates += [(left, row), (right - width + 1, row)]
    elif where == "center":  # nearest the room's middle first: no seeded start
        middle_x, middle_y = (left + right + 1) / 2, (rows[0] + rows[-1] + 1) / 2
        spots = [(column, row) for row in rows for column in range(left, right - width + 2)]
        candidates = sorted(spots, key=lambda spot: ((spot[0] + width / 2 - middle_x) ** 2
                                                     + (spot[1] + height / 2 - middle_y) ** 2, spot[1], spot[0]))
    else:
        candidates = [(column, row) for row in rows[1:-1] for column in range(left + 1, right - width + 1)]
    if not candidates:
        return None
    offset = 0 if where == "center" else lattice(salt, index, len(candidates)) % len(candidates)
    for spot in candidates[offset:] + candidates[:offset]:
        cells = {(spot[0] + dx, spot[1] + dy) for dx in range(width) for dy in range(height)}
        if not cells <= room.cells or cells & blocked:
            continue
        if where in {"free", "center"} and any((x + dx, y + dy) in blocked for x, y in cells for dx, dy in
                                   ((1, 0), (-1, 0), (0, 1), (0, -1)) if (x + dx, y + dy) not in cells):
            continue  # a free-standing piece keeps a cell of space around it
        return spot
    return None


def _mooring(grid: Sequence[Sequence[str]], room: InteriorRoom, width: int, height: int, afloat: set[Cell], salt: int,
             index: int) -> Cell | None:
    """Where a piece lies in the water along a room's far edge (a boat at a quay), from a seeded start; ``None``
    where the room has no water beyond it or no free stretch of it."""
    left, right = room.side_columns
    row = room.back_row - height
    if row < 0:
        return None
    candidates = [(column, row) for column in range(left, right - width + 2)]
    if not candidates:
        return None
    offset = lattice(salt, index, len(candidates)) % len(candidates)
    for column, top in candidates[offset:] + candidates[:offset]:
        cells = {(column + dx, top + dy) for dx in range(width) for dy in range(height)}
        if (all(grid[y][x] == WATER for x, y in cells) and not cells & afloat
                and any((x, room.back_row) in room.cells for x in range(column, column + width))):
            return column, top
    return None


def _all_reachable(grid: Sequence[Sequence[str]], blocked: set[Cell], start: Cell, rooms: Sequence[InteriorRoom],
                   pieces: Sequence[tuple[str, str, int, int, int, int]]) -> bool:
    """From inside the door, every room is reached and every piece has a free cell beside it."""
    seen, queue = {start}, [start]
    while queue:
        column, row = queue.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cell = (column + dx, row + dy)
            if cell in seen or cell in blocked or not (0 <= cell[0] < COLUMNS and 0 <= cell[1] < ROWS):
                continue
            if grid[cell[1]][cell[0]] in _CLOSED:
                continue
            seen.add(cell)
            queue.append(cell)
    if any(not (room.cells & seen) for room in rooms):
        return False
    for _, _, column, row, width, height in pieces:
        beside = {(column + dx, row + height) for dx in range(width)} | {(column + dx, row - 1) for dx in range(width)}
        beside |= {(column - 1, row + dy) for dy in range(height)} | {(column + width, row + dy) for dy in range(height)}
        if not beside & seen:
            return False
    return True


OPEN_AIR_WAY_IN = "Way in"  # the entrance of a ground with no walls round it; a door otherwise


def entrance_object(location_id: str, name: str, door: Cell, *, open_air: bool = False) -> MapObjectDefinition:
    x, y = door[0] * CELL + CELL // 2, (door[1] + 1) * CELL - 10
    polygon = MapPolygon(points=((-CELL // 2, -CELL), (CELL // 2, -CELL), (CELL // 2, 0), (-CELL // 2, 0)))
    return MapObjectDefinition(id=f"entrance:{location_id}", kind="entrance", x=x, y=y, location_id=location_id,
                               label=OPEN_AIR_WAY_IN if open_air else "Door", description=f"The way in and out of {name}.",
                               footprint=polygon,
                               hitbox=polygon, render_order=MapRenderOrder(layer="structures", sort_y=y),
                               tags=("entry", "door"))


def piece_object(map_id: str, index: int, kind: str, label: str, column: int, row: int, width: int,
               height: int) -> MapObjectDefinition:
    x, y = column * CELL + width * CELL // 2, (row + height) * CELL
    half = width * CELL // 2
    polygon = MapPolygon(points=((-half, -height * CELL), (half, -height * CELL), (half, 0), (-half, 0)))
    return MapObjectDefinition(id=f"furniture:{map_id}:{index:02d}:{kind}", kind="prop", x=x, y=y, label=label,
                               description=label, footprint=polygon, hitbox=polygon,
                               render_order=MapRenderOrder(layer="ground_props", sort_y=y),
                               tags=("furniture", kind, f"cells:{width}x{height}"))


def _room_label_point(room: InteriorRoom) -> tuple[int, int]:
    columns = [column for column, _ in room.cells]
    rows = [row for _, row in room.cells]
    return (min(columns) + max(columns) + 1) * CELL // 2, min(rows) * CELL + CELL // 2


# What no one walks through: outside, walls, water and rock.
_CLOSED = frozenset({"#", "x", WATER, ROCK})

__all__ = ["CELL", "EDGES", "FLOORS", "HEIGHT", "PLACEMENTS", "ROCK", "OPEN_AIR_WAY_IN", "RUIN", "SHAPES", "WATER", "WIDTH", "InteriorPlan", "PlannedPiece", "RoomPlan",
           "entrance_object", "piece_object",
           "interior_map_definition", "role_plan"]
