"""A campaign's code-drawn maps: world, regions, towns and interiors from its world's atlas (docs/rpg/design/maps.md).

Off the turn path: the map routes serve these, and browsing them changes nothing. The turn's own map projection
keeps ``map_world_integration``'s repository, so a campaign's document, its replay and the golden are unaffected.
Maps are built when first asked for and kept per campaign world (graph, atlas, lore and its places' designs) for an
hour. A place with a design (Q-16, ``map_interior_design``) is drawn from it; one being designed from its role's plan,
or a site from its kind's (Q-67, ``map_site_plans``). Every site has its own ground under its region, but a site the
world gives a grid of its own (an authored map with its hazards and objects, or a site's room, EV-10), which keeps
that grid, and a place that is part of a site, which is in it. A site with an authored map is drawn from that map
when it is given (Q-77, ``map_grid_ground``; the map routes give it, the turn never does): its grid stays its own.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.sections import LocationSection
from app.apps.rpg.rules import weather
from app.apps.rpg.rules.places import rooms
from app.apps.rpg.rules.places.plots import held_lots
from app.apps.rpg.rules.unfound import open_places
from app.apps.rpg.world.map_atlas import AtlasLore, AtlasPlace, MapAtlas, atlas_document, stored_atlas, venue_of_part
from app.apps.rpg.world.map_atlas_assembler import (
    INTERIOR_PREFIX,
    WORLD_MAP_ID,
    AtlasNames,
    host_of,
    region_map_definition,
    region_map_id,
    region_point,
    settlement_map_id,
    world_map_definition,
)
from app.apps.rpg.world.map_condition import condition_markers, drawn_ruins, ruin_plan, town_markers
from app.apps.rpg.world.map_contracts import MapDefinition, MapMarker, MapObjectDefinition, MapOverlay, MapRouteOverlay
from app.apps.rpg.world.map_geography import WorldGeography
from app.apps.rpg.world.map_grid_contracts import GridMapDefinition
from app.apps.rpg.world.map_grid_ground import grid_ground_definition
from app.apps.rpg.world.map_interior_assembler import OPEN_AIR_WAY_IN, interior_map_definition
from app.apps.rpg.world.map_site_plans import WAYSIDE, site_plan, wayside_plan
from app.apps.rpg.world.map_wayside import WaysidePlace, wayside_place, wayside_spot
from app.apps.rpg.world.map_people import GridStanding, people_at_home, people_in_room, people_on_ground, who_is_here
from app.apps.rpg.world.map_raised import (
    RAISED_TAG,
    base_graph,
    free_lots,
    listed,
    lot_role as _role_of,
    lots_of,
    told_of,
    with_raised,
)
from app.apps.rpg.world.map_repository import MapDefinitionNotFound, MapDefinitionRepository
from app.apps.rpg.world.map_serialization import with_definition_revision
from app.apps.rpg.world.world_graph import RpgRegionGraph, travel_minutes
from app.apps.rpg.world.map_world_integration import (
    CanonicalWorldMapModel,
    canonical_world_map_model,
    settlement_definition,
    world_graph_source,
)

if TYPE_CHECKING:  # a type only: the design checker loads with the stored designs, not at startup
    from app.apps.rpg.world.map_interior_design import InteriorDesign

_ROUTE_STATUSES = {"open", "blocked", "locked", "unknown"}
_UNDERGROUND = frozenset({"cave", "mine", "dungeon"})  # sites no sky is over, however open their ground


class LazyMapRepository(MapDefinitionRepository):
    """A repository whose maps are built when first asked for, by a resolver that knows every id it can build."""

    def __init__(self, resolver: Callable[[str], MapDefinition | None], map_ids: Callable[[], tuple[str, ...]]) -> None:
        super().__init__(())
        self._resolver = resolver
        self._map_ids = map_ids
        self._lock = threading.Lock()

    def get(self, map_id: str) -> MapDefinition:
        found = self.find(map_id)
        if found is None:
            raise MapDefinitionNotFound(map_id)
        return found

    def find(self, map_id: str) -> MapDefinition | None:
        kept = self._definitions.get(map_id)
        if kept is not None:
            return kept
        built = self._resolver(map_id)
        if built is None:
            return None
        with self._lock:
            return self.register(built)

    def list(self) -> tuple[MapDefinition, ...]:
        for map_id in self._map_ids():
            self.find(map_id)
        return super().list()


_SETTLEMENT_PREFIX = settlement_map_id("")


@dataclass
class DrawnMaps:
    model: CanonicalWorldMapModel
    atlas: MapAtlas
    geography: WorldGeography
    names: AtlasNames
    visited: frozenset[str]
    # The drawn definitions: none depends on the hero, so campaigns' views over one drawing share them.
    repository: LazyMapRepository = field(default=None)  # type: ignore[assignment]
    # Places' own designs (Q-16), the places being designed, and what each place's description says.
    designs: Mapping[str, InteriorDesign] = field(default_factory=dict)
    designing: frozenset[str] = frozenset()
    settled: frozenset[str] = frozenset()  # designed, or out of attempts: never designed again
    place_text: Mapping[str, str] = field(default_factory=dict)
    undoable: frozenset[str] = frozenset()  # the viewer's own redesign of the place may be undone
    can_design: bool = True  # a model is there to design a place: else none is marked as on its way
    own_grids: frozenset[str] = frozenset()  # places the world gives a grid of their own (authored, or EV-10 rooms)
    authored: Mapping[str, GridMapDefinition] = field(default_factory=dict)  # place -> its authored grid (Q-77)
    ruins: frozenset[str] = frozenset()  # drawn as ruins: known to be, or where the hero is
    held: Mapping[str, tuple[int, ...]] = field(default_factory=dict)  # a town's lots that open works hold
    _grounds: frozenset[str] | None = field(default=None, init=False, repr=False)
    _waysides: dict[str, WaysidePlace | None] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.repository is None:
            self.repository = LazyMapRepository(self._build, self._all_ids)

    # --- places --------------------------------------------------------------------------------------------------

    def wayside(self, location_id: str) -> WaysidePlace | None:
        """The spot on a road a journey stopped at (maps.md, "Wayside grounds"), worked out from its id alone (so the
        kept drawing builds its ground for any campaign), or ``None`` for any other place."""
        if location_id not in self._waysides:
            spot = wayside_spot(location_id)
            self._waysides[location_id] = None if spot is None or location_id in self.model.graph.locations else (
                wayside_place(spot, geography=self.geography, roads=self.repository.get(WORLD_MAP_ID).route_geometry,
                              hosts={key: host_of(self.atlas, key) for key in spot.ends},
                              positions=self.geography.positions))
        return self._waysides[location_id]

    def place_of(self, location_id: str) -> AtlasPlace | None:
        """A place as the atlas has it, a wayside's as its spot makes it."""
        place = self.atlas.place(location_id)
        if place is None and (wayside := self.wayside(location_id)) is not None:
            return wayside.place
        return place

    def place_name(self, location_id: str) -> str:
        wayside = self.wayside(location_id)
        return wayside.name(self.names.places) if wayside is not None else self.names.place(location_id)

    def description(self, location_id: str) -> str:
        """What a place's description says (a wayside's: its land and road), for its designer."""
        wayside = self.wayside(location_id)
        return wayside.description(self.names.places) if wayside is not None else self.place_text.get(location_id, "")

    # --- the hierarchy -------------------------------------------------------------------------------------------

    def chain(self, location_id: str) -> tuple[str, ...]:
        """The maps from the world down to the deepest one holding a place: world, region, town, room; a wayside's
        ground under the region of its road's nearer end."""
        node = self.model.graph.locations.get(location_id)
        if node is None:
            wayside = self.wayside(location_id)
            if wayside is not None:
                return WORLD_MAP_ID, region_map_id(wayside.region_id), INTERIOR_PREFIX + location_id
            return (WORLD_MAP_ID,)
        chain = [WORLD_MAP_ID, region_map_id(node.region_id)]
        place = self.atlas.place(location_id)
        if place is not None and place.kind == "building" and place.host:
            chain += [settlement_map_id(place.host), INTERIOR_PREFIX + location_id]
        elif place is not None and place.kind == "town":
            chain.append(settlement_map_id(location_id))
        elif venue := self._venue_of(location_id):  # a room of a site (``site:interior``): the site's ground
            chain.append(INTERIOR_PREFIX + venue)
        elif location_id in self.grounds():  # a site (a venue standing on its own among them): its ground
            chain.append(INTERIOR_PREFIX + location_id)
        return tuple(chain)

    def grounds(self) -> frozenset[str]:
        """The sites that have their own ground under their region (Q-67): every site of the graph, a venue standing
        on its own among them, but one the world gives a grid of its own (it keeps that grid; one whose authored grid
        is given is drawn from it, Q-77) and a place that is part of another site."""
        if self._grounds is None:
            sites = {place.location_id for place in self.atlas.places if place.kind == "site"
                     and place.location_id in self.model.graph.locations}
            # A part of a site is in it, whether or not the site has a ground: a part of a site that keeps its own
            # grid has none of its own either, so its chain ends at its region and its grid stays its own.
            self._grounds = frozenset(site for site in sites if not venue_of_part(site, sites)
                                      and (site not in self.own_grids or site in self.authored))
        return self._grounds

    def site_kind(self, location_id: str) -> str:
        """What a site whose ground is designed is (a port, a ruin; ``landmark`` when its name says nothing), or
        ``""`` for a building, a venue (drawn indoors by its role), a ground drawn from its grid and any other place.
        A wayside is one (``wayside``)."""
        if self.wayside(location_id) is not None:
            return WAYSIDE
        place = self.atlas.place(location_id)
        if place is None or location_id not in self.grounds() or self.ground_grid(location_id):
            return ""
        return place.ground

    def ground_grid(self, location_id: str) -> GridMapDefinition | None:
        """The world's own grid a site's ground is drawn from (Q-77), or ``None`` for any other place. That grid is
        the place's local grid: the drawing is never laid out as one."""
        return self.authored.get(location_id) if location_id in self.grounds() else None

    def _venue_of(self, location_id: str) -> str:
        """The site whose room this is (``{site}:interior`` and under it), or ``""`` (map_atlas.venue_of_part)."""
        return venue_of_part(location_id, self.grounds())

    def refusal(self, map_id: str) -> str | None:
        """Why the hero may not see a map, or ``None`` (owner, 2026-12-05): the world and regions always open (they
        show only what the hero knows); a town once the hero knows it or a place in it (``map_not_known``); a room for
        a place they are in or have been, a town's unnamed buildings once they have been in the town
        (``map_not_visited``)."""
        if map_id.startswith(_SETTLEMENT_PREFIX):
            town = map_id.removeprefix(_SETTLEMENT_PREFIX)
            known = self._known()
            if town in known or any(place.location_id in known for place in self.atlas.buildings_in(town)):
                return None
            return "map_not_known"
        if not map_id.startswith(INTERIOR_PREFIX):
            return None
        key = map_id.removeprefix(INTERIOR_PREFIX)
        place = self.place_of(key)
        opener = key if place is not None and place.kind != "town" else key.rsplit(":", 1)[0]
        been = {*self.visited, self.model.current_location_id} - {""}
        if opener in been or any(self._venue_of(location_id) == opener for location_id in been):
            return None  # the hero is or has been there, or in a room of it
        return "map_not_visited"

    def opens(self, map_id: str) -> bool:
        return self.refusal(map_id) is None

    def _known(self) -> set[str]:
        return set(self.model.discovered_location_ids) | set(self.visited) | ({self.model.current_location_id} - {""})

    def browse_overlay(self, session: Mapping[str, Any], map_id: str,
                       standing: GridStanding | None = None) -> MapOverlay:
        """What the hero sees on a map they are looking at: the places they know, where they are, the roads' states.
        No action is offered here: travel and entering stay turns. ``standing``: where the campaign's grid of this
        room has the hero and a fight's foes (maps.md, "One layout")."""
        definition = self.repository.get(map_id)
        manifest = session.get("manifest") if isinstance(session.get("manifest"), Mapping) else {}
        session_id = str(manifest.get("session_id") or manifest.get("id") or "session")
        here = self.model.current_location_id
        turn = max(0, int(_sections.turn_count_of(session) or 0))
        if not here:
            return MapOverlay(map_id=map_id, session_id=session_id, definition_revision=definition.definition_revision,
                              overlay_revision=turn, session_turn_index=turn, availability="unavailable",
                              unavailable_reason="current_location_unavailable")
        known = self._known()
        visible = tuple(sorted(item.id for item in definition.objects if self._seen(definition, item, known)))
        player = self._player_object(definition, here)
        hero = self._hero_point(definition, here)
        people: tuple[MapMarker, ...] = ()
        about: dict[str, tuple[str, ...]] = {}
        if definition.level == "interior" and player is not None and player.kind == "entrance":
            if self.ground_grid(map_id.removeprefix(INTERIOR_PREFIX)) is not None:
                # A ground drawn from the world's grid: everyone where that grid has them (Q-77).
                room = people_on_ground(definition, _sections.simulation_state_of(session) or {}, standing)
            else:  # the hero is in this room: the people present stand in it, the hero beside the one they talk to
                room = people_in_room(definition, _sections.simulation_state_of(session) or {},
                                      _sections.runtime_state_of(session) or {}, location_id=here, door=player,
                                      standing=standing)
            people, hero = room.markers, room.hero or hero
            about = who_is_here(_sections.simulation_state_of(session) or {}, here)
        elif definition.level == "settlement":  # a town's made people at home, in its houses (population.md)
            people = people_at_home(definition, _sections.simulation_state_of(session) or {},
                                    map_id.removeprefix("settlement:generated:"))
        simulation = _sections.simulation_state_of(session) or {}
        if definition.level == "settlement":  # its shut and private places, whether their locks hold (crime 6), and
            people = (*people, *town_markers(definition, simulation, set(visible), here))  # what isn't sound
        elif definition.level != "interior":
            people = (*people, *condition_markers(definition, simulation, set(visible), here))
        markers = (*((MapMarker(id="marker:player", kind="player", x=hero[0], y=hero[1],
                                object_id=player.id if player is not None else None, label="You"),)
                     if hero is not None else ()), *people)
        routes = {route.id: route for route in self.model.graph.routes}
        overlays = tuple(
            MapRouteOverlay(route_id=geometry.route_id,
                            status=route.status if route.status in _ROUTE_STATUSES else "unknown",  # type: ignore[arg-type]
                            known=route.known, safe=route.safe)
            for geometry in definition.route_geometry if (route := routes.get(geometry.route_id)) is not None)
        return MapOverlay(map_id=map_id, session_id=session_id, definition_revision=definition.definition_revision,
                          overlay_revision=turn, session_turn_index=turn, current_location_id=here,
                          discovered_object_ids=visible, visible_object_ids=visible, routes=overlays, markers=markers,
                          environment=self.environment(definition, simulation), people=about)

    def environment(self, definition: MapDefinition, simulation: Mapping[str, Any]) -> dict[str, str]:
        """The light and the weather a map is drawn under (maps.md, "Night and weather"), as the rules read them: the
        hour's light on every map, but the weather only over where the hero is (their region, their town, the open
        ground they stand on), for they see no other sky. A room has the hour alone, and says it is one."""
        here = self.model.current_location_id
        if not here or not isinstance(weather.environment(simulation).get("skies"), Mapping):
            return {}  # a campaign from before the live weather
        if definition.level == "interior" and (
                self._roofed(definition) or weather.sheltered(simulation, definition.map_id.removeprefix(INTERIOR_PREFIX))):
            return {"light": weather.season_and_daylight(simulation, here)[1], "shelter": "inside"}
        if definition.map_id == WORLD_MAP_ID or definition.map_id not in self.chain(here):
            return {"light": weather.season_and_daylight(simulation, here)[1]}
        now = weather.here(simulation, here)
        if now.sky == "none":  # a controlled sky: a dome, a deck
            return {"light": now.daylight}
        return {"light": now.daylight, "weather": now.sky, "strength": now.strength, "ground": now.ground,
                "visibility": now.visibility, "season": now.season}

    def _roofed(self, definition: MapDefinition) -> bool:
        """Whether no sky is over a place's own map: a building's rooms (gone in at a door), a cave, a mine."""
        place = self.atlas.place(definition.map_id.removeprefix(INTERIOR_PREFIX))
        return (place is not None and place.ground in _UNDERGROUND) or not any(
            item.kind == "entrance" and item.label == OPEN_AIR_WAY_IN for item in definition.objects)

    def _seen(self, definition: MapDefinition, item: MapObjectDefinition, known: set[str]) -> bool:
        if definition.level == "interior":
            return True  # a room the hero may open shows all of itself
        if definition.level == "settlement":  # its streets, lots and gates; its named places once the hero knows them
            return "named" not in item.tags or (item.location_id or "") in known
        if "region" in item.tags:
            region_id = item.id.removeprefix("region:")
            return any(node.region_id == region_id for location_id in known
                       if (node := self.model.graph.locations.get(location_id)) is not None)
        location_id = item.location_id or ""
        return location_id in known or any(place.location_id in known for place in self.atlas.buildings_in(location_id))

    def _player_object(self, definition: MapDefinition, here: str) -> MapObjectDefinition | None:
        place = self.atlas.place(here)
        host = place.host if place is not None and place.kind == "building" else self._venue_of(here)
        for wanted in (here, host):
            found = next((item for item in definition.objects if wanted and item.location_id == wanted
                          and item.kind != "gate"), None)
            if found is not None:
                return found
        node = self.model.graph.locations.get(here)
        if definition.level == "world" and node is not None:
            return next((item for item in definition.objects if item.id == f"region:{node.region_id}"), None)
        return None

    def _wayside_point(self, definition: MapDefinition, here: str) -> tuple[int, int] | None:
        """Where the hero stopped on the road stands on the world map, or on their region's: the spot is no object on
        it (a map's drawing never depends on the hero)."""
        wayside = self.wayside(here)
        if wayside is None:
            return None
        if definition.level == "world":
            return wayside.point
        if definition.map_id == region_map_id(wayside.region_id):
            return region_point(self.geography, wayside.region_id, wayside.point)
        return None

    def _hero_point(self, definition: MapDefinition, here: str) -> tuple[int, int] | None:
        player = self._player_object(definition, here)
        return (player.x, player.y) if player is not None else self._wayside_point(definition, here)

    def hero_points(self, map_ids: Iterable[str]) -> dict[str, tuple[int, int]]:
        """Where the hero stands on each of these maps, their room's own left out (its overlay stands them in it): a
        screen that kept the last ones draws the journey between (maps.md, "A journey")."""
        points = {}
        for map_id in map_ids:
            definition = self.repository.get(map_id)
            if definition.level == "interior":
                continue
            point = self._hero_point(definition, self.model.current_location_id or "")
            if point is not None:
                points[map_id] = point
        return points

    # --- building the maps ---------------------------------------------------------------------------------------

    def _all_ids(self) -> tuple[str, ...]:
        ids = [WORLD_MAP_ID, *(region_map_id(region.id) for region in self.atlas.regions),
               *(INTERIOR_PREFIX + location_id for location_id in self.grounds())]
        for town in self._towns():
            ids.append(settlement_map_id(town))
            ids += [item.child_map_id for item in self.repository.get(settlement_map_id(town)).objects
                    if item.child_map_id]
        return tuple(sorted(set(ids)))

    def _towns(self) -> tuple[str, ...]:
        return tuple(sorted(place.location_id for place in self.atlas.places
                            if place.kind == "town" and place.location_id in self.model.graph.locations))

    def _build(self, map_id: str) -> MapDefinition | None:
        if map_id == WORLD_MAP_ID:
            return world_map_definition(self.geography, self.names)
        for region in self.atlas.regions:
            if map_id == region_map_id(region.id):
                return region_map_definition(self.geography, region.id, self.names, grounds=self.grounds())
        for town in self._towns():
            if map_id == settlement_map_id(town):
                return self._town(town)
        if map_id.startswith(INTERIOR_PREFIX):
            return self._interior(map_id)
        return None

    def _town(self, town_id: str) -> MapDefinition:
        """The settlement assembler's town, with its named buildings on its lots and every building's inside."""
        base = settlement_definition(self.model, self.model.graph.locations[town_id])
        lots = lots_of(base.objects, self.atlas, self.model.graph, town_id, self.held.get(town_id, ()))
        objects = []
        for item in base.objects:
            if item.id in lots.named:
                place_id = lots.named[item.id]
                role = self.atlas.place(place_id).role  # type: ignore[union-attr]
                tags = ("named", role, *[tag for tag in item.tags if tag.startswith("zone:")],
                        *([RAISED_TAG] if item.id in lots.raised else []))
                # The lot keeps its object id: a turn's stored map state names objects by it.
                item = replace(item, location_id=place_id,
                               label=self.names.place(place_id), description=self.names.place(place_id),
                               child_map_id=INTERIOR_PREFIX + place_id, tags=tags)
            elif item.id.startswith("building:"):
                item = replace(item, child_map_id=f"{INTERIOR_PREFIX}{town_id}:{item.id.split(':')[-2]}")
            elif item.kind == "gate" and item.location_id:
                item = replace(item, label=f"Road to {self.names.place(item.location_id)}")
            objects.append(item)
        objects += [listed(town_id, place_id, number, name=self.names.place(place_id),
                           child_map_id=INTERIOR_PREFIX + place_id, role=self.atlas.place(place_id).role)  # type: ignore[union-attr]
                    for number, place_id in enumerate(lots.unplaced)]
        return with_definition_revision(replace(base, objects=tuple(objects), art_style=self.atlas.art_style))

    def free_lots(self, town_id: str, *, homes_last: bool = False) -> list[tuple[int, str]] | None:
        """The lots of a town with nothing on them, each with what it is by, as the hero knows the town; ``None`` for
        a place with no town's map."""
        if town_id not in self._towns():
            return None
        return free_lots(self.repository.get(settlement_map_id(town_id)).objects, self.held.get(town_id, ()), self._known(),
                         homes_last=homes_last)

    def designable(self, map_id: str) -> str:
        """The place a drawn interior is the inside of, when it is one that may be designed from its description (a
        named building or a venue, with a description and no design yet, not being designed); else ``""``."""
        key = map_id.removeprefix(INTERIOR_PREFIX)
        if (not map_id.startswith(INTERIOR_PREFIX) or self._venue_or_building(key) is None or self.ground_grid(key)
                or key in self.ruins):  # a shell is drawn by code, never designed as if it stood
            return ""
        stored = self.design_key(key)
        if not self.can_design or stored in self.designs or stored in self.designing or stored in self.settled:
            return ""
        if not self.description(key).strip():
            return ""
        return key

    def design_key(self, key: str) -> str:
        """The id a place's design is stored under: its own, or for a spot on the first road between its places, the
        id it had before spots named their route when only that is stored (travel-modes.md, section 14: stores
        outside the document are read with this fallback, and new rows are written under the new id)."""
        if key in self.designs or key in self.designing or key in self.settled:
            return key
        spot = wayside_spot(key)
        if spot is None or not spot.route:
            return key
        between = [str(getattr(route, "id", "")) for route in self.model.graph.routes
                   if {str(getattr(route, "from_id", "")), str(getattr(route, "to_id", ""))} == set(spot.ends)]
        if between and between[0] != spot.route:
            return key
        old = spot.pair_id
        return old if old in self.designs or old in self.designing or old in self.settled else key

    def redesignable(self, map_id: str) -> str:
        """The place a drawn interior is the inside of, when a player may ask for it to be designed again (a named
        building or a venue, not being designed now); else ``""``."""
        key = map_id.removeprefix(INTERIOR_PREFIX)
        if (not map_id.startswith(INTERIOR_PREFIX) or self._venue_or_building(key) is None or key in self.designing
                or self.ground_grid(key) or key in self.ruins):
            return ""
        return key

    def _venue_or_building(self, key: str) -> str | None:
        """The parent map of a named building's inside or a site's ground, or ``None`` when the place is neither."""
        if (wayside := self.wayside(key)) is not None:
            return region_map_id(wayside.region_id)
        place = self.atlas.place(key)
        if place is not None and place.kind == "building" and place.host:
            return settlement_map_id(place.host)
        if place is not None and key in self.grounds():
            return region_map_id(self.model.graph.locations[key].region_id)
        return None

    def _interior(self, map_id: str) -> MapDefinition | None:
        key = map_id.removeprefix(INTERIOR_PREFIX)
        parent = self._venue_or_building(key)
        if parent is not None:
            place: AtlasPlace = self.place_of(key)  # type: ignore[assignment]
            name = self.place_name(key)
            grid = self.ground_grid(key)
            if grid is not None:  # a site drawn from the world's own grid (Q-77)
                return grid_ground_definition(grid, map_id=map_id, location_id=key, name=name,
                                              seed=self.model.seed, parent_map_id=parent,
                                              art_style=self.atlas.art_style)
            if key in self.ruins:  # before its design and its role's plan: both are kept for when it is rebuilt
                return interior_map_definition(map_id=map_id, location_id=key, name=name, role=place.role,
                                               seed=self.model.seed, parent_map_id=parent,
                                               art_style=self.atlas.art_style, plan=ruin_plan(place.role))
            site = self.site_kind(key)
            wayside = self.wayside(key)
            design = self.designs.get(self.design_key(key))
            if design is not None:
                plan = design.plan
                if not site and plan.shape == "open":  # a building is walled, whatever its design asks
                    plan = replace(plan, shape="square", edge="")
                if wayside is not None:  # a wayside keeps its road across it, whatever its design lays out
                    plan = replace(plan, shape="open", road="trail" if wayside.trail else "road",
                                   bridge=wayside.setting == "river" and plan.edge == "water")
                return interior_map_definition(map_id=map_id, location_id=key, name=name,
                                               role=place.role, seed=self.model.seed, parent_map_id=parent,
                                               art_style=self.atlas.art_style, plan=plan, drawings=design.drawings,
                                               design="redesigning" if key in self.designing else "designed",
                                               design_undo=key in self.undoable and key not in self.designing)
            plan = (wayside_plan(wayside.setting, trail=wayside.trail) if wayside is not None
                    else site_plan(site, place.setting) if site else None)
            return interior_map_definition(map_id=map_id, location_id=key, name=name, role=place.role,
                                           seed=self.model.seed, parent_map_id=parent, art_style=self.atlas.art_style,
                                           plan=plan,
                                           design="pending" if key in self.designing or self.designable(map_id) else "")
        town_id, _, index = key.rpartition(":")
        if town_id not in self._towns():
            return None
        lot = next((item for item in self.repository.get(settlement_map_id(town_id)).objects
                    if item.child_map_id == map_id), None)
        if lot is None:
            return None
        return interior_map_definition(map_id=map_id, location_id=lot.location_id or f"{town_id}:{index}",
                                       name=lot.label, role=_role_of(lot), seed=self.model.seed,
                                       parent_map_id=settlement_map_id(town_id), art_style=self.atlas.art_style)


def campaign_lore(session: Mapping[str, Any], base: AtlasLore | None = None) -> AtlasLore:
    """What the campaign's own document says of its places (names, regions, descriptions, travel times), under what
    the world's lore says (``base``), which wins where both speak."""
    world = _sections.world_model_of(_sections.simulation_state_of(session))
    world = world if isinstance(world, Mapping) else {}
    places = world.get("locations") if isinstance(world.get("locations"), Mapping) else {}
    added = rooms.by_place(_sections.simulation_state_of(session))
    place_text, region_names = {}, {}
    for location_id, row in places.items():
        if isinstance(row, Mapping):
            place_text[str(location_id)] = " ".join(
                (str(row.get("name") or ""), *told_of(row, rooms.called(added.get(str(location_id), ()))), str(row.get("description") or ""))).strip()
            if row.get("region_id") and row.get("region_name"):
                region_names[str(row["region_id"])] = str(row["region_name"])
    routes = world.get("routes") if isinstance(world.get("routes"), (list, tuple)) else ()
    minutes = {str(route.get("id")): parsed for route in routes if isinstance(route, Mapping)
               and (parsed := travel_minutes(route.get("travel_time"))) is not None}
    base = base or AtlasLore()
    return AtlasLore(genre=base.genre, region_names={**region_names, **base.region_names},
                     region_text={**region_names, **base.region_text}, place_text={**place_text, **base.place_text},
                     place_levels=dict(base.place_levels), route_minutes={**minutes, **base.route_minutes},
                     start_location_id=base.start_location_id)


# Drawings by everything they are drawn from (graph, seed, atlas, lore; not the hero): drawing a world is costly, so a
# move only builds a new view (where the hero is, has been and knows of) over the kept drawing.
_CACHE: dict[str, tuple[float, DrawnMaps]] = {}
_CACHE_LOCK = threading.Lock()
_CACHE_SIZE = 16
_CACHE_SECONDS = 3600.0
_HERO_KEYS = frozenset({"current_location_id", "discovered_location_ids", "visited_location_ids"})


def drawn_maps(session: Mapping[str, Any], *, atlas: Mapping[str, Any] | None = None,
               lore: AtlasLore | None = None, designs: Mapping[str, InteriorDesign] | None = None,
               designing: frozenset[str] = frozenset(), settled: frozenset[str] = frozenset(),
               undoable: frozenset[str] = frozenset(), design_key: str = "",
               can_design: bool = True, authored: Mapping[str, GridMapDefinition] | None = None) -> DrawnMaps | None:
    """The campaign's drawn maps from its world graph, its world's stored atlas (``None``: derived) and its lore, with
    its places' designs (``design_key`` names them and what is being designed, for the kept drawing's key;
    ``can_design``: a model is there to design a place not yet designed; ``authored``: the world's own grids of its
    places with an authored map, by place, a site among them drawn from its grid, Q-77)."""
    model = canonical_world_map_model(session)
    if model is None:
        return None
    source = world_graph_source(session)
    model = replace(model, graph=housed_graph(model.graph, source.get("locations")))
    lore = campaign_lore(session, lore)
    location = LocationSection.from_document(session)
    visited = frozenset(location.visited_location_ids) | ({model.current_location_id} - {""})
    graph = {name: value for name, value in source.items() if name not in _HERO_KEYS}
    places = _sections.world_model_of(_sections.simulation_state_of(session) or {}) or {}
    rows = dict(_place_rows(open_places(places)))  # found places' grids only
    own_grids = _own_grids(rows)
    maps_of = authored_map_ids(rows)
    grids = {location_id: grid for location_id, grid in (authored or {}).items() if location_id in maps_of}
    ruins = drawn_ruins(_sections.simulation_state_of(session) or {}, model.current_location_id)
    held = {town: tuple(lots) for town, lots in held_lots(_sections.simulation_state_of(session) or {}).items()}
    key = hashlib.sha256(json.dumps({"graph": graph, "atlas": atlas, "lore": lore.__dict__, "designs": design_key,
                                     "can_design": can_design, "own_grids": sorted(own_grids),
                                     **({"ruins": sorted(ruins)} if ruins else {}), **({"held": held} if held else {}),
                                     "authored": sorted((place, grid.definition_hash) for place, grid in grids.items())},
                                    sort_keys=True, default=str).encode()).hexdigest()
    with _CACHE_LOCK:
        kept = _CACHE.get(key)
    if kept is not None and time.monotonic() - kept[0] < _CACHE_SECONDS:
        drawing = kept[1]
        return DrawnMaps(model=model, atlas=drawing.atlas, geography=drawing.geography, names=drawing.names,
                         visited=visited, repository=drawing.repository, designs=drawing.designs,
                         designing=drawing.designing, settled=drawing.settled, place_text=drawing.place_text,
                         undoable=drawing.undoable, can_design=drawing.can_design, own_grids=drawing.own_grids,
                         authored=drawing.authored, ruins=drawing.ruins, held=drawing.held)
    atlas_value = with_raised(stored_atlas(atlas, base_graph(model.graph), lore), model.graph, lore, atlas)
    names = AtlasNames(regions=dict(lore.region_names),
                       places={location_id: node.name for location_id, node in model.graph.locations.items()})
    maps = DrawnMaps(model=model, atlas=atlas_value, geography=WorldGeography(model.seed, atlas_value, model.graph),
                     names=names, visited=visited, designs=dict(designs or {}), designing=designing,
                     settled=settled, place_text=dict(lore.place_text), undoable=undoable,
                     can_design=can_design, own_grids=own_grids, authored=grids, ruins=ruins, held=held)
    with _CACHE_LOCK:
        _CACHE[key] = (time.monotonic(), maps)
        while len(_CACHE) > _CACHE_SIZE:
            _CACHE.pop(next(iter(_CACHE)))
    return maps


def housed_graph(graph: RpgRegionGraph, rows: object) -> RpgRegionGraph:
    """Places the world puts in no region (``rows``: the graph's source places; an opening's added rooms and edges)
    stand in the region of the place their road leads from, rather than in a region of their own. A road of a place
    that was found houses only what no other road does. A world with no regions at all is left as it is."""
    if not isinstance(rows, Mapping):
        return graph
    homeless = {str(key) for key, row in rows.items()
                if isinstance(row, Mapping) and not str(row.get("region_id") or row.get("region") or "").strip()}
    if not homeless or homeless >= set(graph.locations):
        return graph
    regions = {key: node.region_id for key, node in graph.locations.items() if key not in homeless}
    for key in sorted(homeless, key=len):  # a part named after its place (``place:interior``) stands where it does
        parent = key.rpartition(":")[0]
        while parent and parent not in regions:
            parent = parent.rpartition(":")[0]
        if parent:
            regions[key] = regions[parent]
    for routes in (sorted(some.routes, key=lambda route: route.id) for some in (base_graph(graph), graph)):
        moved = True
        while moved:  # outward along the roads, in a fixed order: a room, then the edge beyond it
            moved = False
            for route in routes:
                for here, there in ((route.from_id, route.to_id), (route.to_id, route.from_id)):
                    if here in homeless and here not in regions and there in regions:
                        regions[here] = regions[there]
                        moved = True
    return replace(graph, locations={key: replace(node, region_id=regions[key]) if key in homeless and key in regions
                                     else node for key, node in graph.locations.items()})


def _place_rows(rows: object) -> list[tuple[str, Mapping[str, Any]]]:
    if isinstance(rows, Mapping):
        keyed = [(str(key), row) for key, row in rows.items()]
    elif isinstance(rows, (list, tuple)):
        keyed = [(str(row.get("location_id") or ""), row) for row in rows if isinstance(row, Mapping)]
    else:
        return []
    return [(key, row) for key, row in keyed if key and isinstance(row, Mapping)]


def _own_grids(rows: object) -> frozenset[str]:
    """The places the world gives a grid of their own, from its world model's places: an authored map (``map_id``,
    with the hazards and objects the world put on it) or a site's room (EV-10, with its site's id)."""
    return frozenset(key for key, row in _place_rows(rows) if str(row.get("map_id") or "").strip() or row.get("site_id"))


def authored_map_ids(rows: object) -> dict[str, str]:
    """The places with an authored map, by place: its map id (a world's own place row's ``map_id``). A site's room
    (EV-10) names a map too, but the exploration rule lays it out: it is no authored map (Q-77)."""
    return {key: str(row.get("map_id")).strip() for key, row in _place_rows(rows)
            if str(row.get("map_id") or "").strip() and not row.get("site_id")}


def forget_drawn_maps() -> None:
    """Drop every kept drawing (tests, and a change to how maps are drawn)."""
    with _CACHE_LOCK:
        _CACHE.clear()



__all__ = ["INTERIOR_PREFIX", "DrawnMaps", "LazyMapRepository", "atlas_document", "authored_map_ids", "campaign_lore", "drawn_maps",
           "forget_drawn_maps", "travel_minutes"]
