"""Who stands where in a drawn room (docs/rpg/design/maps.md, "People in a room" and "One layout"): the people
present, the hero and a fight's foes, on the drawing and on the campaign's grid of it alike.

A read-time projection of what the turns left: nothing here is stored or changes the campaign. One rule places
everyone, over the same squares on both (``map_interior_grid``: floor the door reaches, under no furniture, but the
doorway). Each person present has a spot of their own, picked from the room and their id: where what they do and are
puts them (``map_posts``: the innkeeper at the bar, guests at the tables), else anywhere. From turn to turn they move
about it by up to ``DRIFT`` squares (among the squares of their post), picked from the turn's tick, so a room lives
without anyone crossing it at random; in a fight they hold their spot. The one the hero is talking to (the dialogue's focus) stays where they are, and
outside a fight the hero stands beside them, on the side toward the door. Otherwise the hero is where the grid has
them (the square inside the door on arrival, or where a fight left them); with no grid yet, at the door.

A site's ground drawn from the world's own grid (Q-77) is that grid cell for cell, and its people stand where that
grid's own rule puts them (``tactical_spatial.people_on_grid``), so the drawing shows them there.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.determinism import stable_sub_index
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.population import crowd_here
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.world.map_contracts import MapDefinition, MapMarker, MapObjectDefinition
from app.apps.rpg.world.map_grid_contracts import GridActorPlacement, GridMapDefinition
from app.apps.rpg.world.map_raised import RAISED_TAG, base_role
from app.apps.rpg.world.map_interior_grid import furniture_rows, interior_cells
from app.apps.rpg.world.map_posts import Piece, pieces_of, posts, seats
from app.apps.rpg.world.tactical_spatial import in_the_fight_on_grid

DRIFT = 2  # how many squares a person moves about their spot from turn to turn
CROWD_PER_FIGURE, MAX_FIGURES = 4, 12  # a place's crowd drawn as unnamed figures (population.md, 3)

Cell = tuple[int, int]


@dataclass(frozen=True)
class RoomPeople:
    """The people's markers, and where the hero stands (a map point) when it is not the door."""

    markers: tuple[MapMarker, ...] = ()
    hero: tuple[int, int] | None = None


@dataclass(frozen=True)
class GridStanding:
    """Where the campaign's grid of a room has the hero, a fight's foes (id, name, square) and those who fight for the
    hero (the same), and whether a fight is on there. ``away``: everybody in that fight, who are none of the room's
    people while it lasts."""

    hero: Cell | None = None
    foes: tuple[tuple[str, str, Cell], ...] = ()
    fight: bool = False
    friends: tuple[tuple[str, str, Cell], ...] = ()
    away: frozenset[str] = frozenset()
    people: tuple[tuple[str, Cell], ...] = ()  # on a world's own grid: the people present where it has them (Q-77)


@dataclass(frozen=True)
class RoomPlaces:
    """Everyone's square in a room: the people present (by id), the hero (``None``: nowhere this rule puts them) and
    the crowd's figures."""

    people: tuple[tuple[str, Cell], ...] = ()
    hero: Cell | None = None
    crowd: tuple[Cell, ...] = ()


def room_places(room_key: str, free: Sequence[Cell], simulation: Mapping[str, Any], runtime: Mapping[str, Any], *,
                location_id: str, door: Cell | None, hero_at: Cell | None = None, taken: Iterable[Cell] = (),
                fight: bool = False, crowd: bool = True, away: Iterable[str] = (),
                furniture: Sequence[Piece] = ()) -> RoomPlaces:
    """Where everyone stands in the room ``room_key`` (the drawing's map id), on its open squares ``free``: the hero
    at ``hero_at`` (the grid's square) unless, outside a fight, beside the one they talk to; ``taken``: squares a
    fight's foes stand on; ``away``: people who stand as foes there, not among the people;
    ``furniture``: the room's pieces, which people stand at (none: an older grid, whose people stand anywhere)."""
    foes = set(away)
    present = [npc_id for npc_id in _present(simulation, location_id) if npc_id not in foes]
    figures = _crowd_figures(simulation, location_id) if crowd else 0
    if not free or (not present and not figures):
        return RoomPlaces(hero=hero_at)
    focus = _focus(runtime) if not fight else ""
    focus = focus if focus in present else ""
    tick = int(simulation.get("tick") or 0) if isinstance(simulation, Mapping) else 0
    occupied: set[Cell] = set(taken)
    hero = None if focus else hero_at
    if hero is not None:
        occupied.add(hero)
    spots: dict[str, Cell] = {}
    doing = _doing(simulation) if furniture else {}
    at_post = {npc_id: posts(*doing.get(npc_id, ("", "")), furniture, free, door=door) for npc_id in present}
    # The one the hero talks to first, then the hero beside them, so no one else stands where they do; then whoever has
    # a post, so nobody with none takes it.
    for npc_id in sorted(present, key=lambda npc_id: (npc_id != focus, not at_post[npc_id], npc_id)):
        squares = at_post[npc_id] if any(spot not in occupied for spot in at_post[npc_id]) else free
        home = _home(room_key, npc_id, squares, occupied)
        if home is None:
            break
        spot = home if npc_id == focus or fight else _about(room_key, npc_id, tick, home, squares, occupied)
        spots[npc_id] = spot
        occupied.add(spot)
        if npc_id == focus:
            hero = _beside(spot, free, occupied, door) or hero_at
            if hero is not None:
                occupied.add(hero)
    places: list[Cell] = []
    gather = seats(furniture, free) if figures else []
    for index in range(figures):  # the crowd: unnamed, at the tables and before the bar, moving about as people do
        squares = gather if any(spot not in occupied for spot in gather) else free
        home = _home(room_key, f"crowd:{index}", squares, occupied)
        if home is None:
            break
        spot = home if fight else _about(room_key, f"crowd:{index}", tick, home, squares, occupied)
        occupied.add(spot)
        places.append(spot)
    return RoomPlaces(people=tuple(sorted(spots.items())), hero=hero, crowd=tuple(places))


def people_in_room(definition: MapDefinition, simulation: Mapping[str, Any], runtime: Mapping[str, Any], *,
                   location_id: str, door: MapObjectDefinition | None,
                   standing: GridStanding | None = None) -> RoomPeople:
    """Where the people present at ``location_id`` stand in its drawn room, the hero (beside the one they talk to, or
    where the grid has them) and a fight's foes (``standing``: the campaign's grid of the room, when it has one)."""
    terrain = definition.terrain
    cells = interior_cells(definition)
    if cells is None or terrain is None or terrain.cell <= 0:
        return RoomPeople()
    standing = standing or GridStanding()
    cell = terrain.cell
    places = room_places(definition.map_id, cells.open_floor(), simulation, runtime, location_id=location_id,
                         door=cells.door, hero_at=standing.hero,
                         taken=(one[2] for one in (*standing.foes, *standing.friends)), fight=standing.fight,
                         away=(*standing.away, *(one[0] for one in (*standing.foes, *standing.friends))),
                         furniture=pieces_of(furniture_rows(definition)))
    names = _names(simulation)
    markers = tuple(
        MapMarker(id=f"marker:npc:{npc_id}", kind="npc", x=_centre(spot[0], cell), y=_centre(spot[1], cell),
                  label=names.get(npc_id, "")[:80])
        for npc_id, spot in places.people)
    foes = tuple(MapMarker(id=f"marker:foe:{foe_id}", kind="danger", x=_centre(spot[0], cell),
                           y=_centre(spot[1], cell), label=name[:80])
                 for foe_id, name, spot in standing.foes)
    markers = (*markers, *_friends(standing, names, cell))
    figures = tuple(MapMarker(id=f"marker:crowd:{index}", kind="crowd", x=_centre(spot[0], cell),
                              y=_centre(spot[1], cell)) for index, spot in enumerate(places.crowd))
    hero = places.hero
    return RoomPeople(markers=(*markers, *foes, *figures),
                      hero=(_centre(hero[0], cell), _centre(hero[1], cell)) if hero else None)


def _friends(standing: GridStanding, names: Mapping[str, str], cell: int) -> tuple[MapMarker, ...]:
    """Those who fight for the hero, where the fight has them (fight-tactics.md, 3)."""
    return tuple(MapMarker(id=f"marker:npc:{npc_id}", kind="npc", x=_centre(spot[0], cell), y=_centre(spot[1], cell),
                           label=(names.get(npc_id) or name)[:80]) for npc_id, name, spot in standing.friends)


def people_on_ground(definition: MapDefinition, simulation: Mapping[str, Any],
                     standing: GridStanding | None) -> RoomPeople:
    """Everyone on a site's ground drawn from the world's own grid, where that grid has them (``standing``; Q-77):
    the drawing is the grid square for square. With no standing (the grid not read), the hero is at the way in."""
    terrain = definition.terrain
    if terrain is None or terrain.cell <= 0 or standing is None:
        return RoomPeople()
    cell = terrain.cell
    names = _names(simulation)
    foes = {one[0] for one in (*standing.foes, *standing.friends)} | standing.away
    markers = tuple(
        MapMarker(id=f"marker:npc:{npc_id}", kind="npc", x=_centre(spot[0], cell), y=_centre(spot[1], cell),
                  label=names.get(npc_id, "")[:80])
        for npc_id, spot in standing.people if npc_id not in foes) + _friends(standing, names, cell)
    shown = tuple(MapMarker(id=f"marker:foe:{foe_id}", kind="danger", x=_centre(spot[0], cell),
                            y=_centre(spot[1], cell), label=name[:80])
                  for foe_id, name, spot in standing.foes)
    hero = standing.hero
    return RoomPeople(markers=(*markers, *shown),
                      hero=(_centre(hero[0], cell), _centre(hero[1], cell)) if hero else None)


def people_on_drawn_grid(definition: GridMapDefinition, snapshot: Any, simulation: Mapping[str, Any],
                         runtime: Mapping[str, Any] | None = None, *, hero_id: str,
                         fight: bool | None = None) -> Any:
    """The campaign's grid of a drawn room as everyone stands on it: the people present placed by the room's rule,
    and outside a fight the hero beside the one they talk to (``snapshot``: the map with its actors and the fight's
    foes; the hero is ``hero_id``; ``fight``: read as in a fight or not, else as the campaign is)."""
    door = definition.metadata.get("door")
    door_cell = (int(door[0]), int(door[1])) if isinstance(door, (list, tuple)) and len(door) == 2 else None
    free = [(x, y) for y in range(definition.height) for x in range(definition.width)
            if definition.is_walkable((x, y)) and (x, y) != door_cell]
    hero = next((actor for actor in snapshot.actors if actor.actor_id == hero_id), None)
    if fight is None:
        combat = _sections.combat_state_of(simulation)
        fight = isinstance(combat, Mapping) and combat.get("active") is True
    on_map = {actor.actor_id for actor in snapshot.actors}

    away = on_map | in_the_fight_on_grid(simulation)  # whoever fights stands where the fight has them, or nowhere
    places = room_places(str(definition.metadata.get("drawn_from") or definition.map_id), free, simulation,
                         runtime or {}, location_id=hero_location(simulation), door=door_cell,
                         hero_at=hero.cell if hero is not None else None,
                         taken=(actor.cell for actor in snapshot.actors if actor.actor_id != hero_id),
                         fight=fight, crowd=False, away=away,
                         furniture=pieces_of(definition.metadata.get("furniture") or ()))
    actors = [actor.model_copy(update={"cell": places.hero}) if actor.actor_id == hero_id and places.hero
              and not fight else actor for actor in snapshot.actors]
    actors += [GridActorPlacement(actor_id=npc_id, cell=spot) for npc_id, spot in places.people if npc_id not in on_map]
    return snapshot.model_copy(update={"actors": tuple(actors)})


HOME_SPREAD = 60  # how far apart, in map units, the people at home in one house are drawn
MAX_AT_HOME = 60


def people_at_home(definition: MapDefinition, simulation: Mapping[str, Any], town_id: str) -> tuple[MapMarker, ...]:
    """A town's made people at home now, each drawn at a house of the town picked from the campaign's seed and
    their id (population.md, 3: home is abstract, so the world's people fit every campaign's own lots)."""
    from app.apps.rpg.rules.population import population_of
    from app.apps.rpg.rules.routines import clock, whereabouts

    # The town's houses as they are with nothing raised in play: a house built or bought moves nobody else's home.
    houses = sorted((item for item in definition.objects if item.kind == "building" and base_role(item) == "house"),
                    key=lambda item: item.id)
    others = [item for item in houses if RAISED_TAG not in item.tags] or sorted(
        (item for item in definition.objects if item.kind == "building" and "named" not in item.tags),
        key=lambda item: item.id)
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
        if RAISED_TAG in house.tags:  # somebody else's now: the next house by its number, else any unnamed building
            if not others:
                continue
            house = next((item for item in others if item.id > house.id), others[0])
        offset = stable_sub_index(f"{seed}:{npc_id}:spot") % 9
        markers.append(MapMarker(id=f"marker:npc:{npc_id}", kind="npc", object_id=house.id,
                                 x=house.x + (offset % 3 - 1) * HOME_SPREAD, y=house.y + (offset // 3 - 1) * HOME_SPREAD,
                                 label=f"{names.get(npc_id, '')[:70]} (at home)"))
        if len(markers) >= MAX_AT_HOME:
            break
    return tuple(markers)


def _crowd_figures(simulation: Mapping[str, Any], location_id: str) -> int:
    """How many unnamed figures stand for the place's crowd now: one for every few people, at most ``MAX_FIGURES``."""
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


def who_is_here(simulation: Mapping[str, Any], location_id: str) -> dict[str, tuple[str, ...]]:
    """Who is at the hero's place now and who is dead, by id: so a map knows who came and who went (by the door) from
    who only moved out of sight, and that the dead walk nowhere (maps.md, "Coming and going")."""
    world = _sections.world_model_of(simulation)
    people = world.get("npcs") if isinstance(world, Mapping) else None
    dead = {str(npc_id) for npc_id, row in (people if isinstance(people, Mapping) else {}).items()
            if isinstance(row, Mapping) and row.get("dead") is True}
    return {"here": tuple(npc_id for npc_id in _present(simulation, location_id) if npc_id not in dead),
            "dead": tuple(sorted(dead))}


def _names(simulation: Mapping[str, Any]) -> dict[str, str]:
    world = _sections.world_model_of(simulation)
    index = _sections.npc_index_of(simulation)
    people = {**(index if isinstance(index, Mapping) else {}),
              **(world.get("npcs") if isinstance(world, Mapping) and isinstance(world.get("npcs"), Mapping) else {})}
    return {str(npc_id): str(row.get("name") or "").strip() for npc_id, row in people.items()
            if isinstance(row, Mapping) and str(row.get("name") or "").strip()}


def _doing(simulation: Mapping[str, Any]) -> dict[str, tuple[str, str]]:
    """What each person is doing now, as the "Here" list tells it, and what they are: (activity, role)."""
    index = _sections.npc_index_of(simulation)
    index = index if isinstance(index, Mapping) else {}
    world = _sections.world_model_of(simulation)
    people = world.get("npcs") if isinstance(world, Mapping) and isinstance(world.get("npcs"), Mapping) else {}
    found = {}
    for npc_id in (*index, *(npc_id for npc_id in people if npc_id not in index)):
        now, person = (row if isinstance(row, Mapping) else {} for row in (index.get(npc_id), people.get(npc_id)))
        role = person.get("role") or person.get("occupation") or now.get("role") or ""
        found[str(npc_id)] = (str(now.get("activity") or ""), str(role))
    return found


def _focus(runtime: Mapping[str, Any]) -> str:
    focus = runtime.get("dialogue_focus") if isinstance(runtime, Mapping) else None
    return str(focus.get("target_id") or "") if isinstance(focus, Mapping) else ""


def _home(map_id: str, npc_id: str, free: Sequence[Cell], taken: set[Cell]) -> Cell | None:
    start = stable_sub_index({"room": map_id, "person": npc_id}) % len(free)
    return next((spot for spot in (*free[start:], *free[:start]) if spot not in taken), None)


def _about(map_id: str, npc_id: str, tick: int, home: Cell, free: Sequence[Cell], taken: set[Cell]) -> Cell:
    near = [spot for spot in free if spot not in taken
            and max(abs(spot[0] - home[0]), abs(spot[1] - home[1])) <= DRIFT]
    if not near:
        return home
    return near[stable_sub_index({"room": map_id, "person": npc_id, "tick": tick}) % len(near)]


def _beside(spot: Cell, free: Sequence[Cell], taken: set[Cell], door_cell: Cell | None) -> Cell | None:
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


__all__ = ["DRIFT", "GridStanding", "RoomPeople", "RoomPlaces", "people_at_home", "people_in_room",
           "people_on_drawn_grid", "people_on_ground", "room_places"]
