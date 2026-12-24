"""Session-scoped map definitions sourced from the authoritative RPG world graph."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from math import ceil, sqrt
from typing import Any, cast

from app.apps.rpg.world.map_contracts import (
    MapBackground,
    MapBounds,
    MapDefinition,
    MapLabelDefinition,
    MapObjectDefinition,
    MapPolygon,
    MapRenderOrder,
    MapRouteGeometry,
    MapSprite,
)
from app.apps.rpg.rules.places.known import known_unseen
from app.apps.rpg.rules.unfound import open_places
from app.apps.rpg.world.map_raised import base_graph, found_at, found_row, is_laid, raised_anchors, raised_at, source_row
from app.apps.rpg.world.map_repository import MapDefinitionRepository, default_map_repository
from app.apps.rpg.world.map_serialization import with_definition_revision
from app.apps.rpg.world.map_settlement_assembler import assemble_settlement_map
from app.apps.rpg.world.world_graph import RpgLocationNode, RpgRegionGraph, RpgRoute
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import MapStateProjected

WORLD_GRAPH_SCHEMA_VERSION = 1
_REGION_WIDTH = 12000
_REGION_HEIGHT = 7600
_SETTLEMENT_TAGS = {"settlement", "town", "village", "city", "hamlet", "outpost"}


class MapWorldIntegrationError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code}:{detail}" if detail else code)


@dataclass(frozen=True)
class CanonicalWorldMapModel:
    seed: int
    graph: RpgRegionGraph
    current_location_id: str
    discovered_location_ids: tuple[str, ...]
    map_bindings: Mapping[str, str]


def world_graph_source(session: Mapping[str, Any]) -> dict[str, Any]:
    """The campaign's world graph: the one a generated campaign keeps (``state.world_graph``), else its world
    model's places and roads, where the hero stands and where they have been (a published world's)."""
    state = _mapping(session.get("state"))
    kept = _mapping(state.get("world_graph"))
    if kept:
        return dict(kept)
    simulation = _mapping(_sections.simulation_state_of(session))
    world = _mapping(_sections.world_model_of(simulation))
    places = open_places(world)  # one nobody has found is on no map, nor are its rooms and the roads to them
    unfound = _mapping(world.get("locations")).keys() - places.keys()
    if not places:
        return {}
    here = _first_text(_mapping(_sections.player_state_of(simulation)).get("location_id"), simulation.get("location_id"))
    from app.apps.rpg.world.map_wayside import wayside_spot

    routes = [route for route in _sequence(world.get("routes")) if _mapping(route).get("id") and unfound.isdisjoint(
        str(_mapping(route).get(end) or "") for end in ("from_id", "from", "to_id", "to"))]
    spot = wayside_spot(here)
    on_a_road = spot is not None and any(  # the graph's roads only: one with no id is none of the map's
        {str(_mapping(route).get("from_id") or _mapping(route).get("from") or ""),
         str(_mapping(route).get("to_id") or _mapping(route).get("to") or "")} == set(spot.ends) for route in routes)
    order = [str(place) for place in _sequence(_mapping(_sections.exploration_of(simulation)).get("found"))  # as they came
             if str(place) in places]
    layer = _mapping(_mapping(_sections.lore_layer_of(simulation)).get("entries"))
    found = {place: found_row(index, _mapping(places[place]), _sequence(_mapping(_mapping(layer.get(place)).get("play"))
                                                                        .get("roads"))) for index, place in enumerate(order)}
    return {
        "schema_version": WORLD_GRAPH_SCHEMA_VERSION,
        "seed": _int(simulation.get("seed"), fallback=0),
        "locations": {key: {"name": _mapping(row).get("name"), "region_id": _mapping(row).get("region_id"),
                            "services": list(_string_sequence(_mapping(row).get("services"))),
                            **source_row(_mapping(row)), **found.get(key, {})}
                      for key, row in places.items()},
        "routes": routes,
        # a stop partway along a road (map_wayside) is the hero's place too: the map model checks its road
        "current_location_id": here if here in places or on_a_road else "",
        # Where the hero has been, and where the roads from here lead (known, as the place's exits are in play), and
        # the hero's own buildings and those they paid for, seen or not (building-and-places.md, section 8.4); and what
        # they found, wherever they are.
        "discovered_location_ids": [place for place in (*_string_sequence(simulation.get("visited_locations")),
                                                        *_mapping(_mapping(places.get(here)).get("exits")).values(),
                                                        *known_unseen(simulation), *order)
                                    if place in places],
        "source": "world_model",
    }


def region_graph_from_topology(topology: Mapping[str, Any]) -> RpgRegionGraph:
    """A world revision's places and roads (its ``topology``) as a region graph, for drawing its maps off any
    campaign (docs/rpg/design/maps.md)."""
    locations = _locations(topology.get("locations"))
    return RpgRegionGraph(locations={item.id: item for item in locations}, routes=_routes(topology.get("routes")))


def canonical_world_map_model(session: Mapping[str, Any]) -> CanonicalWorldMapModel | None:
    state = _mapping(session.get("state"))
    raw = world_graph_source(session)
    if not raw:
        return None
    version = _int(raw.get("schema_version"), fallback=-1)
    if version != WORLD_GRAPH_SCHEMA_VERSION:
        raise MapWorldIntegrationError("unsupported_world_graph_schema", str(version))

    locations = _locations(raw.get("locations"))
    routes = _routes(raw.get("routes"))
    graph = RpgRegionGraph(locations={item.id: item for item in locations}, routes=routes)
    current_location_id = _first_text(raw.get("current_location_id")) if raw.get("source") == "world_model" else _first_text(
        raw.get("current_location_id"),
        state.get("current_location_id"),
        _mapping(state.get("player")).get("location_id"),
    )
    if current_location_id and current_location_id not in graph.locations and not _on_a_road(graph, current_location_id):
        raise MapWorldIntegrationError("current_location_not_in_world_graph", current_location_id)
    discovered = {
        item
        for item in _string_sequence(raw.get("discovered_location_ids"))
        if item in graph.locations
    }
    if current_location_id in graph.locations:  # a stop on a road is no place to know (maps.md, "Wayside grounds")
        discovered.add(current_location_id)
    bindings = {
        str(key): str(value)
        for key, value in _mapping(raw.get("map_bindings")).items()
        if str(key) in graph.locations and str(value).strip()
    }
    return CanonicalWorldMapModel(
        seed=_int(raw.get("seed"), fallback=0),
        graph=graph,
        current_location_id=current_location_id,
        discovered_location_ids=tuple(sorted(discovered)),
        map_bindings=bindings,
    )


# A campaign's map definitions follow from its world graph alone (places, roads, bindings, seed), and building them
# hashes every definition: each campaign load asked for them twice (RQ-6.4). Repositories are read-only once built.
_REPOSITORIES: dict[str, tuple[float, MapDefinitionRepository]] = {}  # (when built, the repository)
_REPOSITORY_LOCK = threading.Lock()
_MAX_REPOSITORIES = 64
_REPOSITORY_TTL_SECONDS = 3600.0


def clear_map_repositories() -> None:
    """Forget the campaigns' built map repositories (each is rebuilt from its world graph when next asked for)."""
    with _REPOSITORY_LOCK:
        _REPOSITORIES.clear()


def _repository_key(session: Mapping[str, Any]) -> str:
    raw = world_graph_source(session)
    inputs = {key: raw.get(key) for key in ("schema_version", "seed", "locations", "routes", "map_bindings")}
    text = json.dumps({"inputs": inputs}, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def map_repository_for_session(session: Mapping[str, Any]) -> MapDefinitionRepository:
    model = canonical_world_map_model(session)
    if model is None:
        return default_map_repository()

    key = _repository_key(session)
    with _REPOSITORY_LOCK:
        kept = _REPOSITORIES.get(key)
    if kept is not None and time.monotonic() - kept[0] < _REPOSITORY_TTL_SECONDS:
        return kept[1]
    repository = _build_repository(model)
    with _REPOSITORY_LOCK:
        _REPOSITORIES[key] = (time.monotonic(), repository)
        while len(_REPOSITORIES) > _MAX_REPOSITORIES:
            _REPOSITORIES.pop(next(iter(_REPOSITORIES)))
    return repository


def _build_repository(model: CanonicalWorldMapModel) -> MapDefinitionRepository:
    """The campaign's maps: its world's own, region and settlement maps drawn from its graph where it has none."""
    definitions: list[MapDefinition] = []
    existing_ids: set[str] = set()
    region_ids = sorted({node.region_id for node in model.graph.locations.values()})
    for region_id in region_ids:
        map_id = _region_map_id(region_id)
        if map_id not in existing_ids:
            definitions.append(_region_definition(model, region_id))
            existing_ids.add(map_id)

    for node in sorted(model.graph.locations.values(), key=lambda item: item.id):
        bound = model.map_bindings.get(node.id)
        if bound or not _is_settlement(node):
            continue
        map_id = _settlement_map_id(node.id)
        if map_id in existing_ids:
            continue
        definitions.append(settlement_definition(model, node))
        existing_ids.add(map_id)
    return MapDefinitionRepository(definitions)


def settlement_definition(model: CanonicalWorldMapModel, node: RpgLocationNode) -> MapDefinition:
    """A settlement's generated map: the assembler's streets and buildings, its centre, routes by the graph's ids."""
    model = replace(model, graph=base_graph(model.graph))  # its lots and gates are the same whatever was raised or found
    assembly = assemble_settlement_map(model.seed, model.graph, node.id, map_id=_settlement_map_id(node.id))
    return _canonical_settlement_definition(model, node, assembly.definition)


def resolve_map_id_for_location(
    session: Mapping[str, Any],
    location_id: str,
    repository: MapDefinitionRepository | None = None,
) -> str | None:
    model = canonical_world_map_model(session)
    if model is None or location_id not in model.graph.locations:
        return None
    repository = repository or map_repository_for_session(session)
    bound = model.map_bindings.get(location_id)
    if bound and repository.find(bound):
        return bound
    node = model.graph.locations[location_id]
    settlement_id = _settlement_map_id(location_id)
    if _is_settlement(node) and repository.find(settlement_id):
        return settlement_id
    region_id = _region_map_id(node.region_id)
    return region_id if repository.find(region_id) else None


def canonical_route_id_for_locations(
    session: Mapping[str, Any],
    from_location_id: str,
    to_location_id: str,
) -> str | None:
    model = canonical_world_map_model(session)
    if model is None:
        return None
    routes = model.graph.routes_between(from_location_id, to_location_id)
    return routes[0].id if routes else None


def projected_map_state(session: Mapping[str, Any]) -> MapStateProjected | None:
    """The world map the play screen shows, from where the hero stands in the campaign's world graph: the map of
    their place, what is discovered and visible on it, and the roads' states; ``None`` when the campaign has no world
    map or the projection it keeps is already this one. The turn (``session/turn/run.py``) and a campaign's creation
    apply it as a change, so the reducer is its one writer."""
    model = canonical_world_map_model(session)
    if model is None or not model.current_location_id:
        return None
    repository = map_repository_for_session(session)
    map_id = resolve_map_id_for_location(session, model.current_location_id, repository)
    if not map_id:
        return None

    state = _mapping(session.get("state"))
    current = _mapping(state.get("map_state"))
    definition = repository.get(map_id)
    discovered_locations = set(model.discovered_location_ids)
    visible_object_ids = {
        item.id
        for item in definition.objects
        if item.location_id in discovered_locations
        or map_id.startswith("settlement:generated:")
        or item.location_id == model.current_location_id
    }
    route_states = {
        route.id: {
            "status": route.status,
            "known": route.known,
            "safe": route.safe,
            "direction": route.direction,
        }
        for route in model.graph.routes
    }
    map_state = {
        **current,
        "schema_version": 1,
        "current_map_id": map_id,
        "current_location_id": model.current_location_id,
        "overlay_revision": max(0, _int(current.get("overlay_revision"), fallback=0)),
        "discovered_object_ids": sorted(visible_object_ids),
        "visible_object_ids": sorted(visible_object_ids),
        "route_states": route_states,
        "object_states": raw_object_states if isinstance(raw_object_states := current.get("object_states"), dict) else {},
        "map_history": _append_unique(_string_sequence(current.get("map_history")), map_id),
        "source": "canonical_world_graph",
    }
    player = _mapping(state.get("player"))
    if (map_state == current and state.get("current_location_id") == model.current_location_id
            and (not player or player.get("location_id") == model.current_location_id)):
        return None
    return MapStateProjected(map_state=map_state, location_id=model.current_location_id)


def _canonical_settlement_definition(
    model: CanonicalWorldMapModel,
    node: RpgLocationNode,
    definition: MapDefinition,
) -> MapDefinition:
    center_polygon = MapPolygon(points=((-260, -180), (260, -180), (260, 80), (-260, 80)))
    center = MapObjectDefinition(
        id=f"landmark:{node.id}:center",
        kind="landmark",
        x=definition.bounds.width // 2,
        y=definition.bounds.height // 2,
        location_id=node.id,
        label=node.name,
        description=f"The central district of {node.name}.",
        sprite=MapSprite(asset_id="asset:rpg-map:landmark-01", width=520, height=430),
        footprint=center_polygon,
        hitbox=center_polygon,
        render_order=MapRenderOrder(layer="structures", sort_y=definition.bounds.height // 2),
        tags=("canonical_world", "settlement_center"),
    )
    objects = []
    for item in definition.objects:
        route = model.graph.routes_between(node.id, item.location_id or "")
        tags = item.tags
        if route:
            tags = (*tags, f"route_id:{route[0].id}")
        objects.append(replace(item, tags=tags))

    route_geometry = []
    prefix = f"route:{node.id}:exit:"
    for geometry in definition.route_geometry:
        route_id = geometry.route_id
        if route_id.startswith(prefix):
            target_id = route_id.removeprefix(prefix)
            routes = model.graph.routes_between(node.id, target_id)
            if routes:
                route_id = routes[0].id
        route_geometry.append(replace(geometry, route_id=route_id))
    return with_definition_revision(
        replace(
            definition,
            parent_map_id=_region_map_id(node.region_id),
            objects=(center, *objects),
            route_geometry=tuple(route_geometry),
        )
    )


def _region_definition(model: CanonicalWorldMapModel, region_id: str) -> MapDefinition:
    nodes = tuple(
        sorted(
            (node for node in model.graph.locations.values() if node.region_id == region_id),
            key=lambda item: item.id,
        )
    )
    bounds = MapBounds(width=_REGION_WIDTH, height=_REGION_HEIGHT)
    anchors = _region_anchors([node for node in nodes if not is_laid(node)])
    anchors |= raised_anchors(model.graph, region_id, anchors, _REGION_WIDTH, _REGION_HEIGHT)
    objects = tuple(_region_object(node, anchors[node.id]) for node in nodes)
    routes = []
    for route in sorted(model.graph.routes, key=lambda item: item.id):
        if route.from_id not in anchors or route.to_id not in anchors or anchors[route.from_id] == anchors[route.to_id]:
            continue
        routes.append(
            MapRouteGeometry(
                route_id=route.id,
                points=(anchors[route.from_id], anchors[route.to_id]),
                style="trail" if "trail" in route.tags else "road",
            )
        )
    label = region_id.replace("_", " ").replace("-", " ").upper()
    return with_definition_revision(
        MapDefinition(
            map_id=_region_map_id(region_id),
            level="region",
            seed=model.seed,
            bounds=bounds,
            background=MapBackground(
                asset_id="asset:rpg-map:northern-pass-base",
                destination_bounds=bounds,
            ),
            objects=objects,
            route_geometry=tuple(routes),
            labels=(MapLabelDefinition(f"label:region:{region_id}", label, 6000, 560, priority=100),),
        )
    )


def _region_object(node: RpgLocationNode, anchor: tuple[int, int]) -> MapObjectDefinition:
    x, y = anchor
    settlement = _is_settlement(node)
    width = 680 if settlement else 520
    height = 560 if settlement else 430
    half = width // 2
    polygon = MapPolygon(points=((-half, -height // 2), (half, -height // 2), (half, 70), (-half, 70)))
    return MapObjectDefinition(
        id=f"location:{node.id}",
        kind="landmark",
        x=x,
        y=y,
        location_id=node.id,
        child_map_id=_settlement_map_id(node.id) if settlement else None,
        label=node.name,
        description=f"A known location in {node.region_id}.",
        sprite=MapSprite(
            asset_id="asset:rpg-map:settlement-marker-01" if settlement else "asset:rpg-map:landmark-01",
            width=width,
            height=height,
        ),
        footprint=polygon,
        hitbox=polygon,
        render_order=MapRenderOrder(layer="structures", sort_y=y),
        tags=("canonical_world", *node.tags),
    )


def _region_anchors(nodes: Sequence[RpgLocationNode]) -> dict[str, tuple[int, int]]:
    if not nodes:
        return {}
    columns = max(1, ceil(sqrt(len(nodes))))
    rows = max(1, ceil(len(nodes) / columns))
    x_step = 9000 // max(1, columns - 1) if columns > 1 else 0
    y_step = 5000 // max(1, rows - 1) if rows > 1 else 0
    anchors = {}
    for index, node in enumerate(nodes):
        column = index % columns
        row = index // columns
        x = 1500 + (column * x_step if columns > 1 else 4500)
        y = 1500 + (row * y_step if rows > 1 else 2500)
        anchors[node.id] = (x, y)
    return anchors


def _locations(value: object) -> tuple[RpgLocationNode, ...]:
    rows = []
    if isinstance(value, Mapping):
        source = ({"id": key, **_mapping(item)} for key, item in value.items())
    else:
        source = cast(Any, (_mapping(item) for item in _sequence(value)))
    for raw in source:
        location_id = _first_text(raw.get("id"), raw.get("location_id"))
        if not location_id:
            raise MapWorldIntegrationError("world_location_missing_id")
        rows.append(
            RpgLocationNode(
                id=location_id,
                name=_first_text(raw.get("name"), location_id),
                region_id=_first_text(raw.get("region_id"), raw.get("region"), "world"),
                status="expanded" if _first_text(raw.get("status"), "expanded") == "expanded" else "stub",
                tags=_string_sequence(raw.get("tags")),
                services=_string_sequence(raw.get("services")),
                danger=max(0, _int(raw.get("danger"), fallback=0)),
                built=raised_at(location_id, raw.get("built")),
                found=found_at(raw.get("found")),
            )
        )
    if len({item.id for item in rows}) != len(rows):
        raise MapWorldIntegrationError("duplicate_world_location_id")
    return tuple(sorted(rows, key=lambda item: item.id))


def _routes(value: object) -> tuple[RpgRoute, ...]:
    rows = []
    for raw_value in _sequence(value):
        raw = _mapping(raw_value)
        route_id = _first_text(raw.get("id"), raw.get("route_id"))
        if not route_id:
            raise MapWorldIntegrationError("world_route_missing_id")
        try:
            rows.append(
                RpgRoute(
                    from_id=_first_text(raw.get("from_id"), raw.get("from")),
                    to_id=_first_text(raw.get("to_id"), raw.get("to")),
                    status=_first_text(raw.get("status"), "open"),  # type: ignore[arg-type]
                    safe=bool(raw.get("safe", True)),
                    known=bool(raw.get("known", True)),
                    tags=_string_sequence(raw.get("tags")),
                    id=route_id,
                    direction=_first_text(raw.get("direction"), "both"),  # type: ignore[arg-type]
                )
            )
        except ValueError as exc:
            raise MapWorldIntegrationError("invalid_world_route", route_id) from exc
    if len({item.id for item in rows}) != len(rows):
        raise MapWorldIntegrationError("duplicate_world_route_id")
    return tuple(sorted(rows, key=lambda item: item.id))


def _is_settlement(node: RpgLocationNode) -> bool:
    return bool(node.services) or bool(_SETTLEMENT_TAGS.intersection(node.tags))


def _region_map_id(region_id: str) -> str:
    return f"region:generated:{region_id}"


def _settlement_map_id(location_id: str) -> str:
    return f"settlement:generated:{location_id}"


def _append_unique(values: Sequence[str], value: str) -> list[str]:
    return [*dict.fromkeys((*values, value))][-16:]


def _mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _sequence(value: object) -> tuple[object, ...]:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return tuple(value)
    return ()


def _string_sequence(value: object) -> tuple[str, ...]:
    return tuple(sorted({str(item).strip() for item in _sequence(value) if str(item).strip()}))


def _on_a_road(graph: RpgRegionGraph, location_id: str) -> bool:
    """A stop partway along a road of the graph (``map_wayside.wayside_id``): both its places on the graph, a road
    between them."""
    from app.apps.rpg.world.map_wayside import joined, wayside_spot

    spot = wayside_spot(location_id)
    return spot is not None and all(end in graph.locations for end in spot.ends) and joined(graph.routes, spot)


def _first_text(*values: object) -> str:
    return next((str(value).strip() for value in values if value is not None and str(value).strip()), "")


def _int(value: Any, *, fallback: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback
