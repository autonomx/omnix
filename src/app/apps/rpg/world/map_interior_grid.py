"""A drawn interior as the place's local grid (docs/rpg/design/maps.md, "One layout"; roadmap §7 Q-63).

The grid is the drawing, cell for cell: outside, walls and rock block movement and sight, water blocks movement only,
each floor is walkable, a piece of furniture's cells block movement but not sight (so a piece beside a target is
cover), and the hero arrives on the square inside the door (a site's way in, Q-67). Pure: the same drawing always makes
the same grid.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.apps.rpg.world.map_contracts import MapDefinition
from app.apps.rpg.world.map_grid_contracts import (
    GridMapDefinition,
    GridSpawnPoint,
    GridTransform,
    GridZone,
    TerrainRule,
    with_grid_definition_hashes,
)

Cell = tuple[int, int]

DRAWN_PREFIX = "drawn:"
FURNITURE = "f"
ENCLOSED = "p"  # floor the furniture closes off from the door (behind a counter): drawn as floor, stood on by no one
_FLOOR_IDS = {".": "plank", ",": "tile", "k": "carpet", "r": "stone", "y": "yard", "n": "dance", "g": "grass"}
_WATER, _ROCK = "=", "o"  # map_interior_assembler.WATER, ROCK
_PALETTE = (
    TerrainRule(code="x", terrain_id="outside", walkable=False, blocks_sight=True),
    TerrainRule(code="#", terrain_id="wall", walkable=False, blocks_sight=True),
    TerrainRule(code=_WATER, terrain_id="water", walkable=False, blocks_sight=False),
    TerrainRule(code=_ROCK, terrain_id="rock", walkable=False, blocks_sight=True),
    *(TerrainRule(code=code, terrain_id=f"floor_{name}") for code, name in _FLOOR_IDS.items()),
    TerrainRule(code=FURNITURE, terrain_id="furniture", walkable=False, blocks_sight=False),
    TerrainRule(code=ENCLOSED, terrain_id="floor_enclosed", walkable=False, blocks_sight=False),
)


def furniture_rows(definition: MapDefinition) -> list[dict[str, Any]]:
    """The furniture a drawn interior has, as a grid keeps it (``metadata["furniture"]``): each piece's kind, its label
    and its box of cells (left, top, width, height), its foot at the object's point (``map_interior_assembler``)."""
    terrain = definition.terrain
    if terrain is None or terrain.cell <= 0:
        return []
    cell = terrain.cell
    rows: list[dict[str, Any]] = []
    for item in definition.objects:
        if item.kind != "prop" or "furniture" not in item.tags:
            continue
        size = next((tag.removeprefix("cells:") for tag in item.tags if tag.startswith("cells:")), "1x1")
        width, _, height = size.partition("x")
        columns, deep = (int(width), int(height)) if width.isdigit() and height.isdigit() else (1, 1)
        kind = next((tag for tag in item.tags if tag != "furniture" and not tag.startswith("cells:")), "")
        rows.append({"kind": kind, "label": item.label,
                     "box": [(item.x - columns * cell // 2) // cell, item.y // cell - deep, columns, deep]})
    return rows


def furniture_cells(definition: MapDefinition) -> set[Cell]:
    """The cells a drawn interior's furniture stands on."""
    return {(left + dx, top + dy) for left, top, columns, deep in (row["box"] for row in furniture_rows(definition))
            for dx in range(columns) for dy in range(deep)}


def door_cell(definition: MapDefinition) -> Cell | None:
    """The doorway's cell in the front wall (``map_interior_assembler.entrance_object``), or ``None`` without a door."""
    terrain = definition.terrain
    door = next((item for item in definition.objects if item.kind == "entrance"), None)
    if terrain is None or terrain.cell <= 0 or door is None:
        return None
    return door.x // terrain.cell, door.y // terrain.cell


@dataclass(frozen=True)
class InteriorCells:
    """A drawn interior's cells as the grid has them: its rows of codes, its doorway and the square inside it."""

    rows: tuple[str, ...]
    door: Cell
    arrival: Cell

    def open_floor(self) -> list[Cell]:
        """The squares a person may stand on: floor the door reaches, under no furniture, but the doorway; in reading
        order."""
        return [(column, row) for row, line in enumerate(self.rows) for column, code in enumerate(line)
                if code in _FLOOR_IDS and (column, row) != self.door]


def drawn_grid_map_id(campaign_id: str, interior_map_id: str) -> str:
    """The map id of a campaign's grid of a drawn interior: the campaign's own (its design may be the campaign's)."""
    return f"{DRAWN_PREFIX}{campaign_id}:{interior_map_id}"


def interior_grid(definition: MapDefinition, *, map_id: str, location_id: str, world_id: str, world_revision: int,
                  definition_revision: int = 1) -> GridMapDefinition | None:
    """The drawn interior as a grid definition, or ``None`` when it is no drawn interior with a way in. Its hash
    depends on the layout alone (not on whether the drawing's design is pending), so a grid changes only with it. It
    keeps what its furniture is (``furniture``), so people stand at it as the drawing shows them (``map_posts``)."""
    cells = interior_cells(definition)
    terrain = definition.terrain
    if cells is None or terrain is None:
        return None
    rows, door, arrival = cells.rows, cells.door, cells.arrival
    inside = tuple(sorted(((column, row) for row, line in enumerate(rows) for column, code in enumerate(line)
                           if code in _FLOOR_IDS), key=lambda point: (point[1], point[0])))
    return with_grid_definition_hashes(GridMapDefinition(
        map_id=map_id, level="interior", definition_revision=definition_revision, world_id=world_id,
        world_revision=world_revision, width=len(rows[0]), height=len(rows),
        transform=GridTransform(cell_width=terrain.cell, cell_height=terrain.cell),
        terrain_palette=_PALETTE, terrain_rows=rows,
        spawn_points=(GridSpawnPoint(spawn_point_id=f"spawn:{location_id}:arrival", cell=arrival,
                                     tags=("player", "arrival")),),
        zones=(GridZone(zone_id=f"zone:{location_id}:inside", name="Inside", cells=inside),),
        metadata={"location_id": location_id, "drawn_from": definition.map_id, "door": list(door),
                  "campaign_scoped": True, "furniture": furniture_rows(definition)},
    ))


def same_layout(left: GridMapDefinition, right: GridMapDefinition) -> bool:
    """Whether two grids of a drawing lay it out the same (their revisions aside)."""
    renumbered = right.model_copy(update={"definition_revision": left.definition_revision})
    return with_grid_definition_hashes(renumbered).definition_hash == left.definition_hash


def interior_cells(definition: MapDefinition) -> InteriorCells | None:
    """A drawn interior's cells for the grid, or ``None`` when it is no drawn interior with a way in."""
    terrain = definition.terrain
    door = door_cell(definition)
    if definition.level != "interior" or terrain is None or not terrain.rows or door is None:
        return None
    furniture = furniture_cells(definition)
    rows = tuple(
        "".join(FURNITURE if (column, row) in furniture and code in _FLOOR_IDS
                else code if code in _FLOOR_IDS or code in {"x", _WATER, _ROCK} else "#"
                for column, code in enumerate(line))
        for row, line in enumerate(terrain.rows)
    )
    width, height = len(rows[0]), len(rows)
    arrival = (door[0], door[1] - 1)
    if any(len(line) != width for line in rows) or not (0 <= arrival[0] < width and 0 <= arrival[1] < height):
        return None
    if not (0 <= door[1] < height and 0 <= door[0] < width) or rows[arrival[1]][arrival[0]] not in _FLOOR_IDS \
            or rows[door[1]][door[0]] not in _FLOOR_IDS:
        return None
    reached = _reached(rows, door)
    rows = tuple("".join(ENCLOSED if code in _FLOOR_IDS and (column, row) not in reached else code
                         for column, code in enumerate(line)) for row, line in enumerate(rows))
    return InteriorCells(rows=rows, door=door, arrival=arrival)


def _reached(rows: tuple[str, ...], start: Cell) -> set[Cell]:
    """The floor reached from ``start`` side to side (the grid's diagonal steps cut no corners, so it is the same)."""
    seen, queue = {start}, [start]
    while queue:
        column, row = queue.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cell = (column + dx, row + dy)
            if cell not in seen and 0 <= cell[1] < len(rows) and 0 <= cell[0] < len(rows[cell[1]]) \
                    and rows[cell[1]][cell[0]] in _FLOOR_IDS:
                seen.add(cell)
                queue.append(cell)
    return seen


__all__ = ["DRAWN_PREFIX", "ENCLOSED", "FURNITURE", "InteriorCells", "door_cell", "drawn_grid_map_id",
           "furniture_cells", "furniture_rows", "interior_cells", "interior_grid", "same_layout"]
