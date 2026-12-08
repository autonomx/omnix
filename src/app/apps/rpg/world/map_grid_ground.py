"""A site's ground drawn from the grid its world gives it (docs/rpg/design/maps.md, "Sites' own maps"; roadmap §7 Q-77).

The world's own map stays the place's local grid, with its hazards, objects and people: the drawing is that grid cell
for cell, in the sites' art. Each terrain is drawn by what its rule says it is, and its name where the rule leaves
it open: one no one crosses but all see across is water or a drop (a chasm, open air) as the world names it, else
rock; one that also hides what is beyond is rock (or a wall, when the world calls it one); one that hides but may be
walked through is woods (a tree on open ground) when named so; and open ground looks as the world names it (paving,
a road, a deck, or grass). The grid's named areas are its labels (none a secret) and its arrival square is the way in. Pure: the
same grid always makes the same drawing.
"""

from __future__ import annotations

from dataclasses import replace

from app.apps.rpg.world.map_contracts import MapBounds, MapDefinition, MapLabelDefinition, MapTerrain
from app.apps.rpg.world.map_grid_contracts import GridMapDefinition, TerrainRule
from app.apps.rpg.world.map_instance_runtime import MapMovementError, arrival_cell
from app.apps.rpg.world.map_interior_assembler import CELL, ROCK, WATER, entrance_object, piece_object
from app.apps.rpg.world.map_serialization import with_definition_revision

Cell = tuple[int, int]

_GRASS, _DIRT, _STONE, _WOOD = "g", "y", "r", "."  # map_interior_assembler.FLOORS
_WALL = "#"
DROP = "_"  # map_contracts.TERRAIN_CODES
_WOODS = "woods"
# How open ground looks, by the world's name for it (the first part of the name found, in this order); grass when it
# says none of these. Stone before a road, so a stone path is paved.
_GROUND_LOOKS: tuple[tuple[str, str], ...] = (
    ("stone", _STONE), ("paved", _STONE), ("cobble", _STONE), ("floor", _STONE), ("tile", _STONE), ("plaza", _STONE),
    ("street", _STONE), ("bridge", _WOOD), ("deck", _WOOD), ("plank", _WOOD), ("pier", _WOOD), ("dock", _WOOD),
    ("wood", _WOOD), ("road", _DIRT), ("path", _DIRT), ("trail", _DIRT), ("track", _DIRT), ("dirt", _DIRT),
    ("sand", _DIRT), ("mud", _DIRT),
)
# What no one crosses but all see across is water, or a drop, when the world's name for it says so; else rock (a
# fence, a railing or lava is impassable, but no chasm). What may be walked but hides what is beyond is woods when its
# name says so (else open ground: fog, smoke or tall grass is no tree).
_WATER_NAMES = ("water", "river", "lake", "sea", "ocean", "pond", "pool", "stream", "brook", "creek", "canal",
                "marsh", "swamp", "bay", "harbo", "lagoon", "shallows", "spring")
_DROP_NAMES = ("chasm", "void", "air", "sky", "abyss", "pit", "gap", "crack", "rift", "drop", "ravine", "gorge",
               "precipice", "fall")
_WOODS_NAMES = ("forest", "tree", "wood", "grove", "jungle", "thicket", "brush", "bush", "hedge", "orchard", "copse",
                "canopy", "undergrowth")


def ground_code(rule: TerrainRule | None) -> str:
    """The drawing's code for a grid terrain (``_WOODS`` for woods, drawn as grass with a tree)."""
    if rule is None:
        return ROCK
    name = rule.terrain_id.casefold()
    if not rule.walkable:
        if rule.blocks_sight:
            return _WALL if "wall" in name else ROCK
        if any(part in name for part in _WATER_NAMES):
            return WATER
        return DROP if any(part in name for part in _DROP_NAMES) else ROCK
    if rule.blocks_sight:
        return _WOODS if any(part in name for part in _WOODS_NAMES) else _GRASS
    return next((look for part, look in _GROUND_LOOKS if part in name), _GRASS)


def arrival_square(grid: GridMapDefinition) -> Cell | None:
    """Where a newcomer stands on the grid, by the turn's own rule (``map_instance_runtime.arrival_cell``), so the way in
    is drawn where the hero arrives; a grid with no spawn point, its first open square in reading order."""
    try:
        cell = arrival_cell(grid)
        return (int(cell[0]), int(cell[1]))
    except MapMovementError:
        return next(((x, y) for y in range(grid.height) for x in range(grid.width) if grid.is_walkable((x, y))), None)


def grid_ground_definition(grid: GridMapDefinition, *, map_id: str, location_id: str, name: str, seed: int,
                           parent_map_id: str | None, art_style: str) -> MapDefinition | None:
    """The site's ground drawn from its grid: same width and height, a cell for each of the grid's squares; ``None``
    for a grid with no square to arrive on."""
    arrival = arrival_square(grid)
    if arrival is None or grid.width <= 0 or grid.height <= 0:
        return None
    rules = {rule.code: rule for rule in grid.terrain_palette}
    rows: list[str] = []
    woods: list[Cell] = []
    for y, line in enumerate(grid.terrain_rows):
        codes = []
        for x, code in enumerate(line):
            drawn = ground_code(rules.get(code))
            if drawn == _WOODS:
                woods.append((x, y))
                drawn = _GRASS
            codes.append(drawn)
        rows.append("".join(codes))
    # The way in stands on the arrival square (the entrance's foot is its cell's bottom edge), and keeps it clear: an
    # arrival, never a door in a wall, though the world's walls may stand beside it.
    way_in = entrance_object(location_id, name, arrival, open_air=True)
    objects = [replace(way_in, tags=("entry", "arrival"))]
    objects += [piece_object(map_id, index, "tree", "Tree", x, y, 1, 1)
                for index, (x, y) in enumerate(cell for cell in woods if cell != arrival)]
    labels = tuple(
        MapLabelDefinition(f"label:{map_id}:{zone.zone_id}", zone.name[:80], *_label_point(zone.cells), priority=40)
        for zone in grid.zones if zone.name.strip() and zone.cells and not zone.secret)
    return with_definition_revision(MapDefinition(
        map_id=map_id, level="interior", bounds=MapBounds(width=grid.width * CELL, height=grid.height * CELL),
        seed=seed, objects=tuple(objects), labels=labels, parent_map_id=parent_map_id,
        terrain=MapTerrain(cell=CELL, rows=tuple(rows)), art_style=art_style))


def _label_point(cells: tuple[Cell, ...] | list[Cell]) -> tuple[int, int]:
    columns = [int(cell[0]) for cell in cells]
    rows = [int(cell[1]) for cell in cells]
    return (min(columns) + max(columns) + 1) * CELL // 2, min(rows) * CELL + CELL // 2


__all__ = ["DROP", "arrival_square", "grid_ground_definition", "ground_code"]
