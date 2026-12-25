"""A campaign's drawn maps with its places' designs (docs/rpg/design/maps.md), for the map routes and the turn.

The map routes draw them to show; the turn reads the room the hero is in to lay its grid out the same way ("One
layout", roadmap §7 Q-63). Both draw through here, so they share one kept drawing. The map routes also give the
world's own grids of its places with an authored map, so a site among them is drawn from its grid (Q-77); the turn
never reads them, and a place's own grid is never laid out again from its drawing.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Mapping
from typing import Any

_LOGGER = logging.getLogger(__name__)

# The world's own grids by (workspace, campaign, places' map ids): a release's grids change only with a new release and
# a campaign's revision with its first visit, so they are kept a few minutes rather than read on every map request.
_GRIDS: dict[tuple[str, str, tuple[tuple[str, str], ...]], tuple[float, dict[str, Any]]] = {}
_GRIDS_LOCK = threading.Lock()
_GRIDS_SECONDS = 300.0
_GRIDS_SIZE = 16


def campaign_drawn_maps(session: Mapping[str, Any], *, ask_model: bool = True, with_authored: bool = False) -> Any:
    """The campaign's code-drawn maps from its world's atlas and lore and its places' designs; ``None`` when it has no
    world graph. A world that cannot be read is drawn from the campaign's own graph, and designs that cannot be read
    leave the roles' plans. Raises ``MapWorldIntegrationError`` for a campaign whose graph cannot be drawn.
    ``ask_model``: look whether a model is there to design places (resolving its route may reach the network); the
    turn never does, as the layout is the same either way. ``with_authored``: read the world's own grids of its places
    with an authored map, to draw a site among them from its grid (the map routes; Q-77)."""
    from app.apps.rpg.foundation.state.sections import MetaSection
    from app.apps.rpg.genesis.worlds.map_atlas_source import campaign_map_inputs
    from app.apps.rpg.genesis.worlds.map_interior_authoring import can_design_places, campaign_interior_designs
    from app.apps.rpg.world.map_drawn import drawn_maps

    try:
        atlas, lore = campaign_map_inputs(session)
    except Exception:  # noqa: BLE001 - a world's lore is a nicety for the drawing, never a reason to fail it
        _LOGGER.warning("rpg_map_atlas_unavailable", exc_info=True)
        atlas, lore = None, None
    try:
        designs = campaign_interior_designs(session, MetaSection.from_document(session).campaign_id)
    except Exception:  # noqa: BLE001 - designs are a nicety for the drawing, never a reason to fail it
        _LOGGER.warning("rpg_interior_designs_unavailable", exc_info=True)
        designs = None
    return drawn_maps(session, atlas=atlas, lore=lore, designs=designs.designs if designs else None,
                      designing=designs.pending if designs else frozenset(),
                      settled=designs.settled if designs else frozenset(),
                      undoable=designs.undoable if designs else frozenset(),
                      design_key=designs.digest if designs else "",
                      can_design=designs is not None and ask_model and can_design_places(),
                      authored=authored_grids(session) if with_authored else None)


def authored_grids(session: Mapping[str, Any]) -> dict[str, Any]:
    """The world's own grids of the campaign's places with an authored map (``map_id`` on the world's place, not a
    site's room), by place, each at the revision the campaign stands on (its map instance's), else the newest; a grid
    that cannot be read is left out (its site keeps its region's map). Kept a few minutes, per campaign."""
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.foundation.state.sections import MetaSection
    from app.apps.rpg.rules.unfound import open_places
    from app.apps.rpg.world.map_drawn import authored_map_ids
    from app.apps.rpg.world.map_grid_contracts import GridMapDefinition

    world = sections.world_model_of(sections.simulation_state_of(session) or {}) or {}
    wanted = tuple(sorted(authored_map_ids(open_places(world) if isinstance(world, Mapping) else None).items()))
    if not wanted:
        return {}
    campaign_id = MetaSection.from_document(session).campaign_id
    try:
        from app.persistence.unit_of_work import unit_of_work
        from app.runtime.tenant_context import current_tenant

        context = current_tenant()
        cache_key = (str(context.workspace_id), campaign_id, wanted)
        with _GRIDS_LOCK:
            kept = _GRIDS.get(cache_key)
        if kept is not None and time.monotonic() - kept[0] < _GRIDS_SECONDS:
            return dict(kept[1])
        found: dict[str, Any] = {}
        with unit_of_work() as work:
            standing = {row["map_id"]: row["definition_revision"]
                        for row in (work.map_instances.list_instances(context, campaign_id) if campaign_id else ())}
            for location_id, map_id in wanted:
                revision = standing.get(map_id)
                stored = (work.map_instances.get_definition(context, map_id, revision) if revision is not None
                          else work.map_instances.latest_definition(context, map_id))
                if stored is not None:
                    found[location_id] = GridMapDefinition.model_validate(stored["document"])
            work.rollback()
    except Exception:  # noqa: BLE001 - a grid that cannot be read leaves its site drawn as before, never a broken map
        _LOGGER.warning("rpg_authored_grids_unavailable", exc_info=True)
        return {}
    with _GRIDS_LOCK:
        _GRIDS[cache_key] = (time.monotonic(), found)
        while len(_GRIDS) > _GRIDS_SIZE:
            _GRIDS.pop(next(iter(_GRIDS)))
    return dict(found)


def drawn_room(session: Mapping[str, Any], location_id: str) -> Any:
    """The drawn room ``location_id`` is in (a named building's, a venue's, or a venue's room's inside, as it is
    drawn now), or ``None`` where the place's drawn map is no room or the maps cannot be drawn. For the turn: no
    model is asked about (``ask_model=False``)."""
    from app.apps.rpg.world.map_atlas_assembler import INTERIOR_PREFIX

    try:
        maps = campaign_drawn_maps(session, ask_model=False)
        if maps is None or not location_id:
            return None
        deepest = maps.chain(location_id)[-1]
        if not deepest.startswith(INTERIOR_PREFIX) or maps.ground_grid(deepest.removeprefix(INTERIOR_PREFIX)):
            return None  # no room, or a ground drawn from the world's own grid (Q-77), which stays the place's grid
        room = maps.repository.find(deepest)
    except Exception:  # noqa: BLE001 - a place that cannot be drawn keeps the grid it had
        _LOGGER.warning("rpg_drawn_room_failed location=%s", location_id, exc_info=True)
        return None
    return room if room is not None and room.level == "interior" else None


def free_town_lots(session: Mapping[str, Any], town_id: str, *, homes_last: bool = False) -> list[tuple[int, str]] | None:
    """The lots of a town's drawn map with nothing on them, each with what it is by (building-and-places.md, section
    8.1), or ``None`` where there is no such map or it can't be drawn. For the turn: no model is asked about."""
    try:
        maps = campaign_drawn_maps(session, ask_model=False)
        return maps.free_lots(town_id, homes_last=homes_last) if maps is not None else None
    except Exception:  # noqa: BLE001 - a town that can't be drawn has numbered plots
        _LOGGER.warning("rpg_free_lots_failed location=%s", town_id, exc_info=True)
        return None


def drawn_grid(campaign_id: str, session: Mapping[str, Any], location_id: str) -> Any:
    """The local grid of the drawn room ``location_id`` is in, as its drawing stands (revision 1; the turn numbers a
    later layout), or ``None`` where the place's drawn map is no room (maps.md "One layout", Q-63)."""
    from app.apps.rpg.world.map_atlas_assembler import INTERIOR_PREFIX
    from app.apps.rpg.world.map_grid_contracts import with_grid_definition_hashes
    from app.apps.rpg.world.map_interior_grid import drawn_grid_map_id, interior_grid

    manifest = session.get("manifest")
    manifest = manifest if isinstance(manifest, Mapping) else {}
    world_id, world_revision = str(manifest.get("world_id") or ""), int(manifest.get("world_revision") or 0)
    if not campaign_id or not location_id or not world_id or world_revision < 1:
        return None
    room = drawn_room(session, location_id)
    if room is None:
        return None
    return with_grid_definition_hashes(interior_grid(
        room, map_id=drawn_grid_map_id(campaign_id, room.map_id), location_id=room.map_id.removeprefix(INTERIOR_PREFIX),
        world_id=world_id, world_revision=world_revision))


def drawn_opening(campaign_id: str, session: Mapping[str, Any], location_id: str) -> tuple[Any, Any] | None:
    """The local map of a campaign that opens in a drawn room (``published_launch``): the room's grid and its first
    instance, the hero at the arrival square inside the door; ``None`` where the opening place is drawn as no room,
    and the launch keeps the place's own grid."""
    from app.apps.rpg.world.map_grid_contracts import GridActorPlacement
    from app.apps.rpg.world.map_instance_runtime import MapMovementError, arrival_cell, create_map_instance_snapshot
    from app.apps.rpg.world.tactical_spatial import hero_on_map

    try:
        grid = drawn_grid(campaign_id, session, location_id)
        if grid is None:
            return None
        snapshot = create_map_instance_snapshot(
            map_instance_id=f"{campaign_id}:map:{grid.map_id}:{grid.definition_revision}", campaign_id=campaign_id,
            location_id=location_id, definition=grid,
            actors=(GridActorPlacement(actor_id=hero_on_map(campaign_id), cell=arrival_cell(grid)),))
    except (MapMovementError, ValueError):  # a room that cannot be laid out opens on the place's own grid
        _LOGGER.warning("rpg_drawn_opening_failed campaign=%s location=%s", campaign_id, location_id, exc_info=True)
        return None
    return grid, snapshot


__all__ = ["authored_grids", "campaign_drawn_maps", "drawn_grid", "drawn_opening", "drawn_room"]
