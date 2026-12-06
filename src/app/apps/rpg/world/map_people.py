"""Who stands where in a drawn room (docs/rpg/design/maps.md, "People in a room"): the people present and the hero.

A read-time projection of what the turns left, like ``tactical_spatial.people_on_grid`` for the tactical grid:
nothing here is stored or changes the campaign. Each person present has a spot of their own on the room's open floor,
picked from the room and their id, and from turn to turn moves about it by up to ``DRIFT`` squares, picked from the
turn's tick, so a room lives without anyone crossing it at random. The one the hero is talking to (the dialogue's
focus) stays where they are, and the hero stands beside them, on the side toward the door; away from talk the hero is
at the door they came in by.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.determinism import stable_sub_index
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.world.map_contracts import MapDefinition, MapMarker, MapObjectDefinition
from app.apps.rpg.world.map_interior_assembler import FLOORS

DRIFT = 2  # how many squares a person moves about their spot from turn to turn
CROWD_PER_FIGURE, MAX_FIGURES = 4, 12  # a place's crowd drawn as unnamed figures (population.md, 3)

Cell = tuple[int, int]


@dataclass(frozen=True)
class RoomPeople:
    """The people's markers, and where the hero stands (a map point) when it is not the door."""

    markers: tuple[MapMarker, ...] = ()
    hero: tuple[int, int] | None = None


def people_in_room(definition: MapDefinition, simulation: Mapping[str, Any], runtime: Mapping[str, Any], *,
                   location_id: str, door: MapObjectDefinition | None) -> RoomPeople:
    """Where the people present at ``location_id`` stand in its drawn room, and the hero beside the one they talk to."""
    terrain = definition.terrain
    if definition.level != "interior" or terrain is None or not terrain.rows or terrain.cell <= 0:
        return RoomPeople()
    present = _present(simulation, location_id)
    if not present and not _crowd_figures(simulation, location_id):
        return RoomPeople()
    cell = terrain.cell
    door_cell = (door.x // cell, door.y // cell) if door is not None else None
    free = _open_floor(definition, door_cell)
    if not free:
        return RoomPeople()
    names = _names(simulation)
    focus = _focus(runtime)
    tick = int(simulation.get("tick") or 0) if isinstance(simulation, Mapping) else 0
    taken: set[Cell] = set()
    spots: dict[str, Cell] = {}
    # The one the hero talks to first, then the hero beside them, so no one else stands where they do.
    order = sorted(present, key=lambda npc_id: (npc_id != focus, npc_id))
    hero: Cell | None = None
    for npc_id in order:
        home = _home(definition.map_id, npc_id, free, taken)
        if home is None:
            break
        spot = home if npc_id == focus else _about(definition.map_id, npc_id, tick, home, free, taken)
        spots[npc_id] = spot
        taken.add(spot)
        if npc_id == focus:
            hero = _beside(spot, free, taken, door_cell)
            if hero is not None:
                taken.add(hero)
    markers = tuple(
        MapMarker(id=f"marker:npc:{npc_id}", kind="npc", x=_centre(spot[0], cell), y=_centre(spot[1], cell),
                  label=names.get(npc_id, "")[:80])
        for npc_id, spot in sorted(spots.items()))
    figures: list[MapMarker] = []
    for index in range(_crowd_figures(simulation, location_id)):  # the crowd: unnamed, moving about as people do
        home = _home(definition.map_id, f"crowd:{index}", free, taken)
        if home is None:
            break
        spot = _about(definition.map_id, f"crowd:{index}", tick, home, free, taken)
        taken.add(spot)
        figures.append(MapMarker(id=f"marker:crowd:{index}", kind="crowd", x=_centre(spot[0], cell),
                                 y=_centre(spot[1], cell)))
    return RoomPeople(markers=(*markers, *figures),
                      hero=(_centre(hero[0], cell), _centre(hero[1], cell)) if hero else None)


HOME_SPREAD = 60  # how far apart, in map units, the people at home in one house are drawn
MAX_AT_HOME = 60


def people_at_home(definition: MapDefinition, simulation: Mapping[str, Any], town_id: str) -> tuple[MapMarker, ...]:
    """A town's made people at home now, each drawn at a house of the town picked from the campaign's seed and
    their id (population.md, 3: home is abstract, so the world's people fit every campaign's own lots)."""
    from app.apps.rpg.rules.population import population_of
    from app.apps.rpg.rules.routines import clock, whereabouts

    houses = sorted((item for item in definition.objects if item.kind == "building"
                     and (item.tags[1] if len(item.tags) > 1 else "house") == "house"), key=lambda item: item.id)
    people = [npc for row in population_of(simulation).values() if town_id in (row.get("places") or ())
              for npc in row.get("people") or ()]
    if not houses or not people:
        return ()
    found = whereabouts(simulation, clock(simulation))
    names = _names(simulation)
    seed = _sections.rng_seed_of(simulation)
    markers: list[MapMarker] = []
    for npc_id in sorted(str(npc) for npc in people):
        if npc_id not in found or found[npc_id].location_id:
            continue  # out and about: in the place their day has them
        house = houses[stable_sub_index(f"{seed}:{npc_id}") % len(houses)]
        offset = stable_sub_index(f"{seed}:{npc_id}:spot") % 9
        markers.append(MapMarker(id=f"marker:npc:{npc_id}", kind="npc", object_id=house.id,
                                 x=house.x + (offset % 3 - 1) * HOME_SPREAD, y=house.y + (offset // 3 - 1) * HOME_SPREAD,
                                 label=f"{names.get(npc_id, '')[:70]} (at home)"))
        if len(markers) >= MAX_AT_HOME:
            break
    return tuple(markers)


def _crowd_figures(simulation: Mapping[str, Any], location_id: str) -> int:
    """How many unnamed figures stand for the place's crowd now: one for every few people, at most ``MAX_FIGURES``."""
    from app.apps.rpg.rules.population import crowd_here

    from app.apps.rpg.rules.routines import clock

    minute = clock(simulation) if isinstance(simulation, Mapping) else 0
    return min(MAX_FIGURES, crowd_here(simulation, location_id, (minute % 1440) // 60) // CROWD_PER_FIGURE)


def _present(simulation: Mapping[str, Any], location_id: str) -> list[str]:
    """Who is here now, as the "Here" list names them (``routines.present_now``): the presence recorded for this place."""
    presence = _sections.present_npc_state_of(simulation)
    if not isinstance(presence, Mapping):
        return []
    where = str(presence.get("location_id") or "")
    if where and where != location_id:
        return []
    ids = presence.get("present_npc_ids")
    return list(dict.fromkeys(str(npc_id) for npc_id in ids or () if str(npc_id).strip())) if isinstance(ids, (list, tuple)) else []


def _names(simulation: Mapping[str, Any]) -> dict[str, str]:
    world = _sections.world_model_of(simulation)
    index = _sections.npc_index_of(simulation)
    people = {**(index if isinstance(index, Mapping) else {}),
              **(world.get("npcs") if isinstance(world, Mapping) and isinstance(world.get("npcs"), Mapping) else {})}
    return {str(npc_id): str(row.get("name") or "").strip() for npc_id, row in people.items()
            if isinstance(row, Mapping) and str(row.get("name") or "").strip()}


def _focus(runtime: Mapping[str, Any]) -> str:
    focus = runtime.get("dialogue_focus") if isinstance(runtime, Mapping) else None
    return str(focus.get("target_id") or "") if isinstance(focus, Mapping) else ""


def _open_floor(definition: MapDefinition, door_cell: Cell | None) -> list[Cell]:
    """The room's floor squares no furniture stands on, but the doorway, in reading order."""
    terrain = definition.terrain
    assert terrain is not None
    cell = terrain.cell
    blocked: set[Cell] = {door_cell} if door_cell is not None else set()
    for item in definition.objects:
        if item.kind != "prop" or "furniture" not in item.tags:
            continue
        size = next((tag.removeprefix("cells:") for tag in item.tags if tag.startswith("cells:")), "1x1")
        width, _, height = size.partition("x")
        columns, rows = (int(width), int(height)) if width.isdigit() and height.isdigit() else (1, 1)
        left, top = (item.x - columns * cell // 2) // cell, item.y // cell - rows
        blocked.update((left + dx, top + dy) for dx in range(columns) for dy in range(rows))
    return [(x, y) for y, row in enumerate(terrain.rows) for x, code in enumerate(row)
            if code in FLOORS and (x, y) not in blocked]


def _home(map_id: str, npc_id: str, free: list[Cell], taken: set[Cell]) -> Cell | None:
    start = stable_sub_index({"room": map_id, "person": npc_id}) % len(free)
    return next((spot for spot in (*free[start:], *free[:start]) if spot not in taken), None)


def _about(map_id: str, npc_id: str, tick: int, home: Cell, free: list[Cell], taken: set[Cell]) -> Cell:
    near = [spot for spot in free if spot not in taken
            and max(abs(spot[0] - home[0]), abs(spot[1] - home[1])) <= DRIFT]
    if not near:
        return home
    return near[stable_sub_index({"room": map_id, "person": npc_id, "tick": tick}) % len(near)]


def _beside(spot: Cell, free: list[Cell], taken: set[Cell], door_cell: Cell | None) -> Cell | None:
    """An open square next to ``spot``, the one nearest the door (the hero came that way)."""
    open_squares = set(free) - taken
    around = [(spot[0] + dx, spot[1] + dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy]
    choices = [square for square in around if square in open_squares]
    if not choices:
        return None
    if door_cell is None:
        return choices[0]
    return min(choices, key=lambda square: ((square[0] - door_cell[0]) ** 2 + (square[1] - door_cell[1]) ** 2, square))


def _centre(index: int, cell: int) -> int:
    return index * cell + cell // 2


__all__ = ["DRIFT", "RoomPeople", "people_at_home", "people_in_room"]
