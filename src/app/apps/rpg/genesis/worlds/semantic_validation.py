"""Semantic validation and deterministic scenario map initialization."""
from __future__ import annotations

from collections.abc import Mapping

from app.apps.rpg.foundation.safe_values import safe_dict
from app.apps.rpg.genesis.worlds.find_checks import SHUT, find_notes
from app.apps.rpg.genesis.worlds.hidden_checks import (
    hidden_findings, started_early_findings, starts_hidden, told_early_findings,
)
from app.apps.rpg.genesis.worlds.intrigue_checks import intrigue_findings
from app.apps.rpg.genesis.worlds.lore_sections import lore_location_rows, lore_rows, polity_rows
from app.apps.rpg.genesis.worlds.nature_checks import food_findings, grounds_findings, sold_findings, water_findings
from app.apps.rpg.genesis.worlds.published_opening_state import grounded_world
from app.apps.rpg.genesis.worlds.published_world_setup import published_locations, published_routes
from app.apps.rpg.genesis.worlds.promise_checks import permits_asked
from app.apps.rpg.genesis.worlds.ward_checks import ward_findings
from app.apps.rpg.genesis.worlds.world_play_sections import (
    belief_findings, parse_play_sections, play_section_findings,
)
from app.apps.rpg.rules.family.checks import kin_findings
from app.apps.rpg.rules.lines import findings as line_findings
from app.apps.rpg.rules.places import authored
from app.apps.rpg.rules.politics.polities import checks, from_factions, vassalages_from
from app.apps.rpg.rules.unfound import with_unfound
from app.apps.rpg.rules.whose_place import access
from app.apps.rpg.world.map_grid_contracts import (
    GridActorPlacement,
    GridMapDefinition,
    GridPoint,
)
from app.apps.rpg.world.map_instance_runtime import (
    CampaignMapInstanceSnapshot, MapMovementError, arrival_cell, create_map_instance_snapshot,
)

from .contracts import (
    MapInitializationOperation,
    ScenarioRevisionDocument,
    WorldReleaseDocument,
    WorldRevisionDocument,
    canonical_content_hash,
)
from .release_artifact_refresh import refresh_release_runtime_artifacts
from typing import Any, cast

_PROTAGONIST_IDS = {"protagonist", "actor:protagonist", "player:protagonist"}


class WorldSemanticError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code}:{detail}" if detail else code)


def _declared_ids(definition: GridMapDefinition, *keys: str) -> set[str]:
    result: set[str] = set()
    for key in keys:
        value = definition.metadata.get(key)
        if isinstance(value, Mapping):
            result.update(str(item) for item in value)
        elif isinstance(value, (list, tuple, set)):
            for item in value:
                if isinstance(item, Mapping):
                    identity = item.get("id") or item.get(f"{key.rstrip('s')}_id")
                    if identity:
                        result.add(str(identity))
                elif item:
                    result.add(str(item))
    return result


def _definition_ids(definition: GridMapDefinition) -> dict[str, set[str]]:
    portal_ids = {portal.portal_id for portal in definition.portals}
    return {
        "portal": portal_ids,
        "spawn": {spawn.spawn_point_id for spawn in definition.spawn_points},
        "zone": {zone.zone_id for zone in definition.zones},
        "route": portal_ids
        | _declared_ids(definition, "semantic_route_ids", "route_ids", "routes"),
        "object": _declared_ids(
            definition,
            "semantic_object_ids",
            "object_ids",
            "objects",
        ),
        "hazard": _declared_ids(
            definition,
            "semantic_hazard_ids",
            "hazard_ids",
            "hazards",
        ),
    }


def validate_release_bindings(
    world_revision: WorldRevisionDocument,
    release: WorldReleaseDocument,
    definitions: Mapping[str, GridMapDefinition],
) -> None:
    if release.world_id != world_revision.world_id:
        raise WorldSemanticError("world_release_world_mismatch")
    if release.world_revision != world_revision.revision:
        raise WorldSemanticError("world_release_revision_mismatch")
    if release.world_revision_hash != world_revision.content_hash:
        raise WorldSemanticError("world_release_hash_mismatch")
    for binding in release.map_bindings:
        definition = definitions.get(binding.map_id)
        if definition is None:
            raise WorldSemanticError("world_release_map_definition_missing", binding.map_id)
        if definition.definition_revision != binding.definition_revision:
            raise WorldSemanticError(
                "world_release_map_revision_mismatch",
                binding.map_id,
            )
        if definition.definition_hash != binding.definition_hash:
            raise WorldSemanticError("world_release_map_hash_mismatch", binding.map_id)
        if definition.semantic_interface_hash != binding.semantic_interface_hash:
            raise WorldSemanticError(
                "world_release_semantic_interface_mismatch",
                binding.map_id,
            )
        if definition.world_id != world_revision.world_id:
            raise WorldSemanticError("world_release_map_world_mismatch", binding.map_id)
        if definition.world_revision != world_revision.revision:
            raise WorldSemanticError(
                "world_release_map_world_revision_mismatch",
                binding.map_id,
            )


def release_launch_findings(
    world_revision: WorldRevisionDocument,
    release: WorldReleaseDocument,
    world: Mapping[str, Any] | None = None,
) -> tuple[str, ...]:
    bound = {binding.map_id for binding in release.map_bindings}
    opening_drawn = bool(bound) and dict(release.certification.get("starter_bubble") or {}).get(
        "simulation_certified") is True
    findings: list[str] = []
    for requirement in world_revision.blueprint_requirements:
        map_id = str(requirement.get("map_id") or "")
        if not map_id or bool(requirement.get("deferred")):
            continue
        if requirement.get("required_before_launch") is False:
            continue
        if (opening_drawn and map_id not in bound and not requirement.get("starter_role")
                and requirement.get("required_before_launch") is not True):
            # The opening's own maps are drawn and certified (each a requirement with a starter role): any other place
            # is drawn when the hero first goes there, whether or not somebody planned its map.
            continue
        readiness = str(requirement.get("simulation_readiness") or "semantic")
        if readiness in {"stub", "semantic", "failed"} or map_id not in bound:
            findings.append(f"map_not_launch_ready:{map_id}")
    findings.extend(play_section_release_findings(world_revision, world))
    return tuple(sorted(set(findings)))


def play_section_release_findings(world_revision: WorldRevisionDocument,
                                  world: Mapping[str, Any] | None = None) -> tuple[str, ...]:
    """How the world says it plays (economy, routines, knowledge, pressures, bestiary) must be valid and refer to
    people, places and items it has (RQ-2.0); a world without those sections is played from its lore. ``world``: the
    world the revision is of, whose atlas its settlements' grounds are read from."""
    canon = dict(world_revision.canon or {})
    manifest = dict(world_revision.entity_manifest or {})
    locations = published_locations(canon, dict(world_revision.topology or {}), manifest.get("locations") or ())
    regions = {str(row.get("id") or "") for row in lore_rows(canon, "regions")} - {""}
    # Its lines and routes (travel-modes.md, section 19): every line inside its role's bands, its legs joined up on
    # roads the world has; every water, rail and air route used by a line.
    travel = safe_dict(canon.get("travel"))
    routes = published_routes(world_revision, canon, locations)
    lines = tuple(line_findings(travel, {"routes": routes}))
    return play_section_findings(
        canon,
        location_ids={str(row["id"]) for row in locations},
        region_ids=regions,
        locations=locations,
        barred=barred_places(world_revision, world) if canon.get("old_stories") else None,
        permits=permits_asked(routes),
    ) + tuple(hidden_findings(canon, dict(world_revision.topology or {}), locations,
                                    blueprints=world_revision.blueprint_requirements)) + tuple(
                                        told_early_findings(canon, dict(world_revision.topology or {}))) + tuple(
                                            started_early_findings(canon, world_revision.adventure_seeds)) + lines + _politics_findings(canon, {str(row["id"]): str(row.get("region_id") or "") for row in locations},
                                regions) + _kin_findings(canon) + ward_findings(canon, locations) + intrigue_findings(
                                    canon, parse_play_sections(canon)[0], locations, routes) + _place_works_findings(world_revision, world) + tuple(
                                        grounds_findings(world_revision, parse_play_sections(canon)[0], world or {})) + tuple(
                                            water_findings(locations, dict(world_revision.topology or {}).get("routes"))) + tuple(
                                                sold_findings(world_revision, parse_play_sections(canon)[0]) + food_findings(canon))


def barred_places(world_revision: WorldRevisionDocument, world: Mapping[str, Any] | None) -> frozenset[str]:
    """The places nobody may enter uninvited (finds-and-old-stories.md, 4.1), on the ground a launch gives them: what
    of an old story lies there is found only by breaking the law."""
    model = with_unfound(grounded_world(world_revision, world or {}))
    return frozenset(str(place_id) for place_id in model.get("locations") or {} if access(model, str(place_id)) in SHUT)


def _place_works_findings(world_revision: WorldRevisionDocument, world: Mapping[str, Any] | None) -> tuple[str, ...]:
    """Its buildings and works (building-and-places.md, section 12), against the ground a launch gives its places."""
    section = dict(world_revision.canon or {}).get("place_works")
    if not section:
        return ()

    return authored.findings(section, grounded_world(world_revision, world or {}))


def place_works_release_notes(world_revision: WorldRevisionDocument, world: Mapping[str, Any]) -> tuple[str, ...]:
    """What a release reports of its buildings and works without refusing (building-and-places.md, section 12)."""
    return authored.notes(dict(world_revision.canon or {}).get("place_works"), grounded_world(world_revision, world))


def find_release_notes(world_revision: WorldRevisionDocument, world: Mapping[str, Any]) -> tuple[str, ...]:
    """What a release reports of the rooms somebody left, without refusing (finds-and-old-stories.md, section 10)."""
    if not any(row.get("left_by") for row in lore_location_rows(world_revision.canon, world_revision.topology or {})):
        return ()
    return tuple(find_notes(grounded_world(world_revision, world)))


def belief_release_notes(world_revision: WorldRevisionDocument) -> tuple[str, ...]:
    """What a release reports about its creeds without refusing (belief-and-culture.md, section 13): a creed with no
    observance place among the world's places."""
    canon = dict(world_revision.canon or {})
    manifest = dict(world_revision.entity_manifest or {})
    locations = published_locations(canon, dict(world_revision.topology or {}), manifest.get("locations") or ())
    return tuple(belief_findings(canon, location_ids={str(row["id"]) for row in locations}, notes=True))


def _kin_findings(canon: Mapping[str, Any]) -> tuple[str, ...]:
    """Its people's kin (family.md, section 3): tie records with ids, to people it has, one partner each, parents
    older than their children, no one their own ancestor."""
    return tuple(kin_findings(lore_rows(canon, "characters")))


def _politics_findings(canon: Mapping[str, Any], locations: Mapping[str, str], regions: set[str]) -> tuple[str, ...]:
    """Its polities (politics.md, section 23): kits and forms, blocs and shares summing to 100, ground that exists, no
    two sovereigns over one scope or one inside another's region but liege and vassal, offices held by its people, no
    vassalage cycle."""
    rows = polity_rows(canon)
    polities = from_factions(rows)
    if not polities:
        return ()
    people = {str(row.get("id") or "") for row in lore_rows(canon, "characters")} - {""}
    return tuple(f"politics:{line}" for line in checks(polities, vassalages_from(rows), places=set(locations) | regions,
                                                        people=people, regions=locations))


def certify_world_release(
    world_revision: WorldRevisionDocument,
    release: WorldReleaseDocument,
    definitions: Mapping[str, GridMapDefinition],
    world: Mapping[str, Any] | None = None,
) -> WorldReleaseDocument:
    release = refresh_release_runtime_artifacts(world_revision, release)
    validate_release_bindings(world_revision, release, definitions)
    findings = release_launch_findings(world_revision, release, world)
    certification = dict(release.certification)
    existing = [str(item) for item in certification.get("missing_requirements") or ()]
    missing = sorted(set((*existing, *findings)))
    certification.update(
        {
            "semantic_validation": {
                "passed": True,
                "map_binding_count": len(release.map_bindings),
            },
            "missing_requirements": missing,
            "launch_ready": bool(certification.get("launch_ready")) and not missing,
        }
    )
    payload = release.model_dump(mode="json")
    payload["certification"] = certification
    payload["release_hash"] = ""
    payload["release_hash"] = canonical_content_hash(payload)
    return WorldReleaseDocument.model_validate(payload)


def resolve_starting_definition(
    scenario: ScenarioRevisionDocument,
    definitions: Mapping[str, GridMapDefinition],
) -> GridMapDefinition:
    matches = [
        definition
        for definition in definitions.values()
        if str(definition.metadata.get("location_id") or "")
        == scenario.starting_location_id
        or definition.map_id == scenario.starting_location_id
    ]
    if not matches:
        raise WorldSemanticError(
            "scenario_starting_map_missing",
            scenario.starting_location_id,
        )
    if len(matches) != 1:
        raise WorldSemanticError(
            "scenario_starting_map_ambiguous",
            scenario.starting_location_id,
        )
    return matches[0]


def _operation_cell(
    definition: GridMapDefinition,
    operation: MapInitializationOperation,
) -> GridPoint:
    spawn_id = str(operation.payload.get("spawn_point_id") or "")
    if spawn_id:
        for spawn in definition.spawn_points:
            if spawn.spawn_point_id == spawn_id:
                return spawn.cell
        raise WorldSemanticError("scenario_spawn_point_missing", spawn_id)
    raw_cell = operation.payload.get("cell")
    if not isinstance(raw_cell, (list, tuple)) or len(raw_cell) != 2:
        raise WorldSemanticError(
            "scenario_actor_placement_target_missing",
            operation.operation_id,
        )
    cell = (int(raw_cell[0]), int(raw_cell[1]))
    definition.require_inside(cell)
    if not definition.is_walkable(cell):
        raise WorldSemanticError("scenario_actor_placement_blocked", operation.operation_id)
    return cell


def validate_scenario_against_release(
    scenario: ScenarioRevisionDocument,
    release: WorldReleaseDocument,
    definitions: Mapping[str, GridMapDefinition],
    world_revision: WorldRevisionDocument,
) -> GridMapDefinition:
    if starts_hidden(world_revision.topology, world_revision.canon, scenario.starting_location_id):
        raise WorldSemanticError("scenario_starts_in_a_hidden_place", scenario.starting_location_id)
    if scenario.world_id != release.world_id:
        raise WorldSemanticError("scenario_world_mismatch")
    if scenario.world_revision != release.world_revision:
        raise WorldSemanticError("scenario_world_revision_mismatch")
    if scenario.world_revision_hash != release.world_revision_hash:
        raise WorldSemanticError("scenario_world_hash_mismatch")
    if scenario.compatible_release not in {None, release.release}:
        raise WorldSemanticError("scenario_release_incompatible")
    for operation in scenario.map_initialization:
        definition = definitions.get(operation.map_id)
        if definition is None:
            raise WorldSemanticError(
                "scenario_initialization_map_missing",
                operation.map_id,
            )
        ids = _definition_ids(definition)
        if operation.type == "place_actor":
            _operation_cell(definition, operation)
        elif operation.type == "set_route_state" and operation.target_id not in ids["route"]:
            raise WorldSemanticError("scenario_route_missing", operation.target_id)
        elif operation.type == "set_object_state" and operation.target_id not in ids["object"]:
            raise WorldSemanticError("scenario_object_missing", operation.target_id)
        elif operation.type == "set_hazard_state" and operation.target_id not in ids["hazard"]:
            raise WorldSemanticError("scenario_hazard_missing", operation.target_id)
    return resolve_starting_definition(scenario, definitions)


def _default_spawn(definition: GridMapDefinition) -> GridPoint:
    try:
        return arrival_cell(definition)
    except MapMovementError as exc:
        raise WorldSemanticError("scenario_player_spawn_missing", definition.map_id) from exc


def initialize_starting_map_snapshot(
    *,
    map_instance_id: str,
    campaign_id: str,
    protagonist_actor_id: str,
    scenario: ScenarioRevisionDocument,
    definition: GridMapDefinition,
) -> CampaignMapInstanceSnapshot:
    operations = tuple(
        operation
        for operation in scenario.map_initialization
        if operation.map_id == definition.map_id
    )
    protagonist_placed = any(
        operation.type == "place_actor" and operation.target_id in _PROTAGONIST_IDS
        for operation in operations
    )
    initial_actors = (
        ()
        if protagonist_placed
        else (
            GridActorPlacement(
                actor_id=protagonist_actor_id,
                cell=_default_spawn(definition),
            ),
        )
    )
    snapshot = create_map_instance_snapshot(
        map_instance_id=map_instance_id,
        campaign_id=campaign_id,
        location_id=scenario.starting_location_id,
        definition=definition,
        actors=initial_actors,
    )
    actors = list(snapshot.actors)
    object_states = dict(snapshot.object_states)
    route_states = dict(snapshot.route_states)
    hazard_states = dict(snapshot.hazard_states)
    applied: list[str] = []
    for operation in operations:
        if operation.type == "place_actor":
            actor_id = (
                protagonist_actor_id
                if operation.target_id in _PROTAGONIST_IDS
                else operation.target_id
            )
            if any(actor.actor_id == actor_id for actor in actors):
                raise WorldSemanticError("scenario_actor_placed_twice", actor_id)
            actors.append(
                GridActorPlacement(
                    actor_id=actor_id,
                    cell=_operation_cell(definition, operation),
                    facing=cast(Any, str(operation.payload.get("facing") or "south")),
                    hidden=bool(operation.payload.get("hidden", False)),
                )
            )
        elif operation.type == "set_object_state":
            object_states[operation.target_id] = dict(operation.payload)
        elif operation.type == "set_route_state":
            route_states[operation.target_id] = dict(operation.payload)
        elif operation.type == "set_hazard_state":
            hazard_states[operation.target_id] = dict(operation.payload)
        applied.append(operation.operation_id)
    payload = snapshot.model_dump(mode="json")
    payload.update(
        {
            "actors": [actor.model_dump(mode="json") for actor in actors],
            "object_states": object_states,
            "route_states": route_states,
            "hazard_states": hazard_states,
            "initialization_operation_ids": applied,
        }
    )
    return CampaignMapInstanceSnapshot.model_validate(payload)
