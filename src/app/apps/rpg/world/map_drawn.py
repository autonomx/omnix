"""A campaign's code-drawn maps: world, regions, towns and interiors from its world's atlas (docs/rpg/design/maps.md).

Off the turn path: the map routes serve these, and browsing them changes nothing. The turn's own map projection
keeps ``map_world_integration``'s repository, so a campaign's document, its replay and the golden are unaffected.
Maps are built when first asked for and kept per campaign world (graph, atlas, lore and its places' designs) for an
hour. A place with a design (Q-16, ``map_interior_design``) is drawn from it; one being designed from its role's plan.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.sections import LocationSection
from app.apps.rpg.world.map_atlas import AtlasLore, AtlasPlace, MapAtlas, atlas_document, stored_atlas, venue_of_part
from app.apps.rpg.world.map_atlas_assembler import (
    INTERIOR_PREFIX,
    WORLD_MAP_ID,
    AtlasNames,
    region_map_definition,
    region_map_id,
    settlement_map_id,
    world_map_definition,
)
from app.apps.rpg.world.map_contracts import MapDefinition, MapMarker, MapObjectDefinition, MapOverlay, MapRouteOverlay
from app.apps.rpg.world.map_geography import WorldGeography
from app.apps.rpg.world.map_interior_assembler import interior_map_definition
from app.apps.rpg.world.map_people import people_at_home, people_in_room
from app.apps.rpg.world.map_repository import MapDefinitionNotFound, MapDefinitionRepository
from app.apps.rpg.world.map_serialization import with_definition_revision
from app.apps.rpg.world.world_graph import RpgRegionGraph
from app.apps.rpg.world.map_world_integration import (
    CanonicalWorldMapModel,
    canonical_world_map_model,
    settlement_definition,
    world_graph_source,
)

if TYPE_CHECKING:  # a type only: the design checker loads with the stored designs, not at startup
    from app.apps.rpg.world.map_interior_design import InteriorDesign

_ROUTE_STATUSES = {"open", "blocked", "locked", "unknown"}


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

    def __post_init__(self) -> None:
        if self.repository is None:
            self.repository = LazyMapRepository(self._build, self._all_ids)

    # --- the hierarchy -------------------------------------------------------------------------------------------

    def chain(self, location_id: str) -> tuple[str, ...]:
        """The maps from the world down to the deepest one holding a place: world, region, town, room."""
        node = self.model.graph.locations.get(location_id)
        if node is None:
            return (WORLD_MAP_ID,)
        chain = [WORLD_MAP_ID, region_map_id(node.region_id)]
        place = self.atlas.place(location_id)
        if place is not None and place.kind == "building" and place.host:
            chain += [settlement_map_id(place.host), INTERIOR_PREFIX + location_id]
        elif place is not None and place.kind == "town":
            chain.append(settlement_map_id(location_id))
        elif place is not None and place.role:  # a venue standing on its own: its inside, under its region
            chain.append(INTERIOR_PREFIX + location_id)
        elif venue := self._venue_of(location_id):  # a room of a venue (``venue:interior``): the venue's inside
            chain.append(INTERIOR_PREFIX + venue)
        return tuple(chain)

    def _venue_of(self, location_id: str) -> str:
        """The venue whose room this is (``{venue}:interior`` and under it), or ``""`` (map_atlas.venue_of_part)."""
        return venue_of_part(location_id, (place.location_id for place in self.atlas.places
                                           if place.kind == "site" and place.role))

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
        place = self.atlas.place(key)
        opener = key if place is not None and place.kind != "town" else key.rsplit(":", 1)[0]
        been = {*self.visited, self.model.current_location_id} - {""}
        if opener in been or any(self._venue_of(location_id) == opener for location_id in been):
            return None  # the hero is or has been there, or in a room of it
        return "map_not_visited"

    def opens(self, map_id: str) -> bool:
        return self.refusal(map_id) is None

    def _known(self) -> set[str]:
        return set(self.model.discovered_location_ids) | set(self.visited) | ({self.model.current_location_id} - {""})

    def browse_overlay(self, session: Mapping[str, Any], map_id: str) -> MapOverlay:
        """What the hero sees on a map they are looking at: the places they know, where they are, the roads' states.
        No action is offered here: travel and entering stay turns."""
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
        hero = (player.x, player.y) if player is not None else None
        people: tuple[MapMarker, ...] = ()
        if definition.level == "interior" and player is not None and player.kind == "entrance":
            # The hero is in this room: the people present stand in it, and the hero beside the one they talk to.
            room = people_in_room(definition, _sections.simulation_state_of(session) or {},
                                  _sections.runtime_state_of(session) or {}, location_id=here, door=player)
            people, hero = room.markers, room.hero or hero
        elif definition.level == "settlement":  # a town's made people at home, in its houses (population.md)
            people = people_at_home(definition, _sections.simulation_state_of(session) or {},
                                    map_id.removeprefix("settlement:generated:"))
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
                          discovered_object_ids=visible, visible_object_ids=visible, routes=overlays, markers=markers)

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

    # --- building the maps ---------------------------------------------------------------------------------------

    def _all_ids(self) -> tuple[str, ...]:
        ids = [WORLD_MAP_ID, *(region_map_id(region.id) for region in self.atlas.regions),
               *(INTERIOR_PREFIX + place.location_id for place in self._venues())]
        for town in self._towns():
            ids.append(settlement_map_id(town))
            ids += [item.child_map_id for item in self.repository.get(settlement_map_id(town)).objects
                    if item.child_map_id]
        return tuple(sorted(set(ids)))

    def _venues(self) -> tuple[AtlasPlace, ...]:
        """The venues standing on their own (no town around them), each with an inside drawn under its region."""
        return tuple(place for place in self.atlas.places if place.kind == "site" and place.role
                     and place.location_id in self.model.graph.locations)

    def _towns(self) -> tuple[str, ...]:
        return tuple(sorted(place.location_id for place in self.atlas.places
                            if place.kind == "town" and place.location_id in self.model.graph.locations))

    def _build(self, map_id: str) -> MapDefinition | None:
        if map_id == WORLD_MAP_ID:
            return world_map_definition(self.geography, self.names)
        for region in self.atlas.regions:
            if map_id == region_map_id(region.id):
                return region_map_definition(self.geography, region.id, self.names)
        for town in self._towns():
            if map_id == settlement_map_id(town):
                return self._town(town)
        if map_id.startswith(INTERIOR_PREFIX):
            return self._interior(map_id)
        return None

    def _town(self, town_id: str) -> MapDefinition:
        """The settlement assembler's town, with the world's own buildings on its lots and every building's inside."""
        base = settlement_definition(self.model, self.model.graph.locations[town_id])
        lots = sorted((item for item in base.objects if item.id.startswith("building:")), key=lambda item: item.id)
        named: dict[str, str] = {}  # lot object id -> place id
        for place in sorted(self.atlas.buildings_in(town_id), key=lambda item: item.location_id):
            free = [item for item in lots if item.id not in named]
            same = [item for item in free if _role_of(item) == place.role]
            if free:
                named[(same or free)[0].id] = place.location_id
        objects = []
        for item in base.objects:
            if item.id in named:
                place_id = named[item.id]
                role = self.atlas.place(place_id).role  # type: ignore[union-attr]
                tags = ("named", role, *[tag for tag in item.tags if tag.startswith("zone:")])
                # The lot keeps its object id: a turn's stored map state names objects by it.
                item = replace(item, location_id=place_id,
                               label=self.names.place(place_id), description=self.names.place(place_id),
                               child_map_id=INTERIOR_PREFIX + place_id, tags=tags)
            elif item.id.startswith("building:"):
                item = replace(item, child_map_id=f"{INTERIOR_PREFIX}{town_id}:{_lot_index(item)}")
            elif item.kind == "gate" and item.location_id:
                item = replace(item, label=f"Road to {self.names.place(item.location_id)}")
            objects.append(item)
        return with_definition_revision(replace(base, objects=tuple(objects), art_style=self.atlas.art_style))

    def designable(self, map_id: str) -> str:
        """The place a drawn interior is the inside of, when it is one that may be designed from its description (a
        named building or a venue, with a description and no design yet, not being designed); else ``""``."""
        key = map_id.removeprefix(INTERIOR_PREFIX)
        if not map_id.startswith(INTERIOR_PREFIX) or self._venue_or_building(key) is None:
            return ""
        if not self.can_design or key in self.designs or key in self.designing or key in self.settled:
            return ""
        if not self.place_text.get(key, "").strip():
            return ""
        return key

    def redesignable(self, map_id: str) -> str:
        """The place a drawn interior is the inside of, when a player may ask for it to be designed again (a named
        building or a venue, not being designed now); else ``""``."""
        key = map_id.removeprefix(INTERIOR_PREFIX)
        if not map_id.startswith(INTERIOR_PREFIX) or self._venue_or_building(key) is None or key in self.designing:
            return ""
        return key

    def _venue_or_building(self, key: str) -> str | None:
        """The parent map of a named building's or a venue's inside, or ``None`` when the place is neither."""
        place = self.atlas.place(key)
        if place is not None and place.kind == "building" and place.host:
            return settlement_map_id(place.host)
        if place is not None and place.kind == "site" and place.role and key in self.model.graph.locations:
            return region_map_id(self.model.graph.locations[key].region_id)
        return None

    def _interior(self, map_id: str) -> MapDefinition | None:
        key = map_id.removeprefix(INTERIOR_PREFIX)
        parent = self._venue_or_building(key)
        if parent is not None:
            role = self.atlas.place(key).role  # type: ignore[union-attr]
            design = self.designs.get(key)
            if design is not None:
                return interior_map_definition(map_id=map_id, location_id=key, name=self.names.place(key), role=role,
                                               seed=self.model.seed, parent_map_id=parent, art_style=self.atlas.art_style,
                                               plan=design.plan, drawings=design.drawings,
                                               design="redesigning" if key in self.designing else "designed",
                                               design_undo=key in self.undoable and key not in self.designing)
            return interior_map_definition(map_id=map_id, location_id=key, name=self.names.place(key), role=role,
                                           seed=self.model.seed, parent_map_id=parent, art_style=self.atlas.art_style,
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
    place_text, region_names = {}, {}
    for location_id, row in places.items():
        if isinstance(row, Mapping):
            place_text[str(location_id)] = " ".join(str(row.get(key) or "") for key in ("name", "description")).strip()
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


def travel_minutes(value: object) -> int | None:
    """A travel time in minutes from words such as "20 minutes", "4 hours" or "2 days"."""
    match = re.match(r"\s*(\d+(?:\.\d+)?)\s*(minute|min|hour|hr|day)", str(value or "").casefold())
    if not match:
        return None
    return int(float(match.group(1)) * {"minute": 1, "min": 1, "hour": 60, "hr": 60, "day": 1440}[match.group(2)])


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
               can_design: bool = True) -> DrawnMaps | None:
    """The campaign's drawn maps from its world graph, its world's stored atlas (``None``: derived) and its lore, with
    its places' designs (``design_key`` names them and what is being designed, for the kept drawing's key;
    ``can_design``: a model is there to design a place not yet designed)."""
    model = canonical_world_map_model(session)
    if model is None:
        return None
    source = world_graph_source(session)
    model = replace(model, graph=housed_graph(model.graph, source.get("locations")))
    lore = campaign_lore(session, lore)
    location = LocationSection.from_document(session)
    visited = frozenset(location.visited_location_ids) | ({model.current_location_id} - {""})
    graph = {name: value for name, value in source.items() if name not in _HERO_KEYS}
    key = hashlib.sha256(json.dumps({"graph": graph, "atlas": atlas, "lore": lore.__dict__, "designs": design_key,
                                     "can_design": can_design},
                                    sort_keys=True, default=str).encode()).hexdigest()
    with _CACHE_LOCK:
        kept = _CACHE.get(key)
    if kept is not None and time.monotonic() - kept[0] < _CACHE_SECONDS:
        drawing = kept[1]
        return DrawnMaps(model=model, atlas=drawing.atlas, geography=drawing.geography, names=drawing.names,
                         visited=visited, repository=drawing.repository, designs=drawing.designs,
                         designing=drawing.designing, settled=drawing.settled, place_text=drawing.place_text,
                         undoable=drawing.undoable, can_design=drawing.can_design)
    atlas_value = stored_atlas(atlas, model.graph, lore)
    names = AtlasNames(regions=dict(lore.region_names),
                       places={location_id: node.name for location_id, node in model.graph.locations.items()})
    maps = DrawnMaps(model=model, atlas=atlas_value, geography=WorldGeography(model.seed, atlas_value, model.graph),
                     names=names, visited=visited, designs=dict(designs or {}), designing=designing,
                     settled=settled, place_text=dict(lore.place_text), undoable=undoable,
                     can_design=can_design)
    with _CACHE_LOCK:
        _CACHE[key] = (time.monotonic(), maps)
        while len(_CACHE) > _CACHE_SIZE:
            _CACHE.pop(next(iter(_CACHE)))
    return maps


def housed_graph(graph: RpgRegionGraph, rows: object) -> RpgRegionGraph:
    """Places the world puts in no region (``rows``: the graph's source places; an opening's added rooms and edges)
    stand in the region of the place their road leads from, rather than in a region of their own. A world with no
    regions at all is left as it is."""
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
    routes = sorted(graph.routes, key=lambda route: route.id)
    found = True
    while found:  # outward along the roads, in a fixed order: a room, then the edge beyond it
        found = False
        for route in routes:
            for here, there in ((route.from_id, route.to_id), (route.to_id, route.from_id)):
                if here in homeless and here not in regions and there in regions:
                    regions[here] = regions[there]
                    found = True
    return replace(graph, locations={key: replace(node, region_id=regions[key]) if key in homeless and key in regions
                                     else node for key, node in graph.locations.items()})


def forget_drawn_maps() -> None:
    """Drop every kept drawing (tests, and a change to how maps are drawn)."""
    with _CACHE_LOCK:
        _CACHE.clear()


def _role_of(item: MapObjectDefinition) -> str:
    return item.tags[1] if len(item.tags) > 1 else "house"


def _lot_index(item: MapObjectDefinition) -> str:
    return item.id.split(":")[-2]


__all__ = ["INTERIOR_PREFIX", "DrawnMaps", "LazyMapRepository", "atlas_document", "campaign_lore", "drawn_maps",
           "forget_drawn_maps", "travel_minutes"]
