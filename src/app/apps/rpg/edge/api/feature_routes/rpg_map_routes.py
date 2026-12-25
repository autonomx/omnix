"""Cache-aware RPG map definition, overlay, and authoritative action routes."""

from __future__ import annotations
from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.edge.api.web_contracts import RpgTurnCharacter
from fastapi import APIRouter

import json
import logging
from typing import Any, cast

from fastapi import HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.world.map_actions import MapActionError, MapActionRequest, apply_map_action, map_action_error_payload
from app.apps.rpg.world.map_living_overlay import project_living_map_markers
from app.apps.rpg.world.map_living_state import merge_living_overlay_payload, project_living_map_state
from app.apps.rpg.world.map_overlay_projection import merge_dynamic_overlay_payload, project_dynamic_map_overlay
from app.apps.rpg.world.map_projection import project_session_map_overlay
from app.apps.rpg.world.map_repository import MapDefinitionNotFound, default_map_repository
from app.apps.rpg.world.map_serialization import canonical_map_json
from app.apps.rpg.world.map_world_integration import MapWorldIntegrationError, map_repository_for_session
from app.apps.rpg.session.service import load_session, save_session

from pydantic import BaseModel as _TypedRequestBaseModel, ConfigDict as _TypedRequestConfigDict, Field as _typed_field
from typing import Literal
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.authorities import occupier_of, sovereign_of

class _TypedRequestModel(_TypedRequestBaseModel):
    model_config = _TypedRequestConfigDict(extra="allow", populate_by_name=True)

class RpgMapActionRequestBody(_TypedRequestModel):
    action: Literal["travel", "inspect", "enter", "talk", "trade"]
    target_object_id: str
    definition_revision: str
    overlay_revision: int = _typed_field(ge=0)
    route_id: str | None = None
    client_action_id: str | None = None
    # The player went on when the journey was asked first (needs.md): the pack will not see it through.
    confirm_supplies: bool = False
    # The means chosen from the travel cards (travel-modes.md, section 11): on foot, the party's own rides (the one
    # the hero operates, optionally), and leaving the rides no one is left to operate; or a line (boarded at its
    # stop here, or a cab called) to the place chosen; checked by the travel rule.
    means: Literal["", "walk", "own", "line"] = ""
    ride_id: str = _typed_field(default="", max_length=120)
    ride_act: Literal["", "leave"] = ""
    line_id: str = _typed_field(default="", max_length=120)
    trip_act: Literal["", "board", "call"] = ""


class RpgMapDefinitionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    map_id: str
    definition_revision: str
    definition: dict[str, Any] | None


class RpgMapOverlayResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    ok: bool
    map_id: str
    definition_revision: str
    overlay_revision: int
    session_turn_index: int
    overlay: dict[str, Any]


class RpgTravelMeansChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    means: Literal["", "walk", "own", "line"] = ""
    ride_id: str = ""
    ride_act: Literal["", "leave"] = ""
    line_id: str = ""
    trip_act: Literal["", "board", "call"] = ""


class RpgTravelMeansResponse(BaseModel):
    """The ways to a place chosen on the map (travel-modes.md, section 11): the play screen's own cards."""

    model_config = ConfigDict(extra="forbid")

    ok: bool
    session_id: str
    location_id: str
    means: list[RpgTravelMeansChoice]


class RpgMapChainResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    session_id: str
    location_id: str
    chain: list[str]
    # The world's own grid the chain's last map is drawn from (a site's ground, Q-77): the local grid that is this
    # map draws it underneath; "" when the last map is drawn from no grid.
    drawn_from_grid: str = ""


class RpgWorldPopulationResponse(BaseModel):
    """A world's made people by town (docs/rpg/design/population.md): what its author sees in World Forge."""

    model_config = ConfigDict(extra="allow")

    ok: bool
    world_id: str
    units: list[dict[str, Any]] = []


class RpgWorldPopulationRegenerateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    unit_id: str = Field(min_length=1, max_length=300)


class RpgWorldMapAtlasResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    ok: bool
    world_id: str
    adopted: dict[str, Any] | None
    proposal: dict[str, Any] | None
    derived: dict[str, Any]


class RpgInteriorRedesignRequestBody(_TypedRequestModel):
    """What the player would like different about the place (optional; at most 300 characters are sent)."""

    instructions: str = _typed_field(default="", max_length=2000)


class RpgInteriorDesignResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    ok: bool
    map_id: str
    location_id: str
    design: str


class RpgWorldInteriorDesignResponse(RpgInteriorDesignResponse):
    world_id: str


class RpgMapActionResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    ok: bool
    session_id: str
    map_id: str
    definition_revision: str
    overlay_revision: int
    session_turn_index: int
    idempotent: bool
    action_result: dict[str, Any]
    session: dict[str, Any]
    game: dict[str, Any]
    overlay: dict[str, Any]
    your_character: RpgTurnCharacter | None = None


_ROUTE_SENTINEL = "_omnix_rpg_map_routes_registered"
MAP_DEFINITION_CACHE_CONTROL = "public, max-age=3600, immutable"
# A drawn map is one campaign's and changes with its world's atlas: revalidated by its ETag (maps.md).
DRAWN_MAP_DEFINITION_CACHE_CONTROL = "private, no-cache"
MAP_OVERLAY_CACHE_CONTROL = "no-store"
_LOGGER = logging.getLogger(__name__)
_ALLOWED_ACTIONS = {"travel", "inspect", "enter", "talk", "trade"}


def register_rpg_map_routes(router: APIRouter, state) -> None:
    if getattr(state, _ROUTE_SENTINEL, False):
        return
    setattr(state, _ROUTE_SENTINEL, True)

    @router.get(
        "/api/rpg/maps/{map_id}",
        response_model=RpgMapDefinitionResponse,
        tags=["rpg-map"],
    )
    def rpg_map_definition(
        map_id: str,
        request: Request,
        known_definition_revision: str | None = Query(default=None),
        session_id: str | None = Query(default=None),
    ) -> Response:
        repository = default_map_repository()
        if session_id:
            session = _load_session_or_404(session_id)
            drawn = _drawn_definition(session, map_id)
            if drawn is not None:
                return _definition_response(drawn, request, known_definition_revision,
                                            cache_control=DRAWN_MAP_DEFINITION_CACHE_CONTROL)
            repository = _session_repository(session)
        try:
            definition = repository.get(map_id)
        except MapDefinitionNotFound as exc:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "map_definition_not_found", "map_id": map_id}) from exc
        return _definition_response(definition, request, known_definition_revision)

    @router.get(
        "/api/rpg/sessions/{session_id}/maps/{map_id}",
        response_model=RpgMapDefinitionResponse,
        tags=["rpg-map"],
    )
    def rpg_session_map_definition(
        session_id: str,
        map_id: str,
        request: Request,
        known_definition_revision: str | None = Query(default=None),
    ) -> Response:
        session = _load_session_or_404(session_id)
        drawn = _drawn_definition(session, map_id)
        if drawn is not None:
            return _definition_response(drawn, request, known_definition_revision,
                                            cache_control=DRAWN_MAP_DEFINITION_CACHE_CONTROL)
        repository = _session_repository(session)
        try:
            definition = repository.get(map_id)
        except MapDefinitionNotFound as exc:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "map_definition_not_found", "map_id": map_id}) from exc
        return _definition_response(definition, request, known_definition_revision)

    @router.get(
        "/api/rpg/sessions/{session_id}/map-chain",
        response_model=RpgMapChainResponse,
        tags=["rpg-map"],
    )
    def rpg_map_chain(session_id: str) -> Response:
        """The maps from the world down to where the hero is (world, region, town, room) that they may open."""
        session = _load_session_or_404(session_id)
        maps = _drawn_maps(session)
        here = maps.model.current_location_id if maps is not None else ""
        chain = [map_id for map_id in maps.chain(here) if maps.opens(map_id)] if maps is not None and here else []
        grid = _ground_grid(maps, chain[-1]) if chain else None
        return JSONResponse({"ok": True, "session_id": session_id, "location_id": here, "chain": chain,
                             "drawn_from_grid": grid.map_id if grid is not None else ""},
                            headers={"Cache-Control": MAP_OVERLAY_CACHE_CONTROL})

    @router.get(
        "/api/rpg/sessions/{session_id}/travel-means/{location_id}",
        response_model=RpgTravelMeansResponse,
        tags=["rpg-map"],
    )
    def rpg_travel_means(session_id: str, location_id: str) -> RpgTravelMeansResponse:
        """How the hero may go to a place picked on the map: on foot, by each own ride, by each line stopping there.
        The map sends the one chosen with its travel action; the travel rule checks it again."""
        from app.apps.rpg.session.turn.suggestions import travel_means

        session = _load_session_or_404(session_id)
        return RpgTravelMeansResponse(ok=True, session_id=session_id, location_id=location_id,
                                      means=[RpgTravelMeansChoice(**row) for row in travel_means(session, location_id)])

    @router.get(
        "/api/rpg/sessions/{session_id}/maps/{map_id}/overlay",
        response_model=RpgMapOverlayResponse,
        tags=["rpg-map"],
    )
    def rpg_map_overlay(session_id: str, map_id: str) -> Response:
        session = _load_session_or_404(session_id)
        drawn = _drawn_overlay(session, map_id)
        definition, overlay = drawn if drawn is not None else _definition_and_overlay(session, map_id)
        overlay_payload = _project_overlay_payload(session, definition, overlay)
        etag = _etag(f"{overlay.definition_revision}:{overlay.overlay_revision}:{overlay.session_turn_index}")
        return JSONResponse({
            "ok": True,
            "map_id": map_id,
            "definition_revision": overlay.definition_revision,
            "overlay_revision": overlay.overlay_revision,
            "session_turn_index": overlay.session_turn_index,
            "overlay": overlay_payload,
        }, headers={"Cache-Control": MAP_OVERLAY_CACHE_CONTROL, "ETag": etag})

    @router.post(
        "/api/rpg/sessions/{session_id}/maps/{map_id}/map-actions",
        response_model=RpgMapActionResponse,
        tags=["rpg-map"],
    )
    def rpg_map_action(session_id: str, map_id: str, request: Request, request_body: RpgMapActionRequestBody) -> Response:
        session = _load_session_or_404(session_id)
        action_request = _map_action_request(request_body.model_dump(exclude_unset=True, by_alias=True))
        drawn = _drawn_maps(session)
        on_drawn_map = drawn is not None and _drawn_definition(session, map_id, drawn) is not None
        if on_drawn_map and action_request.action == "enter":
            # Opening a drawn map's child is browsing; going there is travel to its place, a turn (maps.md).
            raise HTTPException(status_code=409, detail={"ok": False, "error": "map_action_not_available",
                                                         "map_id": map_id})
        repository = drawn.repository if on_drawn_map else _session_repository(session)
        try:
            result = apply_map_action(session, map_id, action_request, repository)
        except MapDefinitionNotFound as exc:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "map_definition_not_found", "map_id": map_id}) from exc
        except MapActionError as exc:
            from app.apps.rpg.edge.api.stale_view import stale_refusal

            raise HTTPException(status_code=exc.status_code,
                                detail=stale_refusal(session_id, map_action_error_payload(exc, map_id))) from exc

        action_result = dict(result.get("action_result") or {})
        # The places the travel rule can take the hero to; on a drawn map, a move anywhere else is refused below.
        world_places = ((session.get("simulation_state") or {}).get("world_model") or {}).get("locations") or {}
        destination = str(action_result.get("current_location_id") or action_result.get("target_location_id") or "")
        said: dict[str, Any] = {}  # what a journey's turn says of the hero's conduct
        if (action_request.action in {"travel", "enter"} and not result.get("idempotent") and destination in world_places):
            # A journey in the campaign's own world is a turn (the travel rule moves the hero; the map follows).
            means = {key: value for key, value in (("means", request_body.means), ("ride_id", request_body.ride_id),
                                                   ("ride_act", request_body.ride_act),
                                                   ("line_id", request_body.line_id),
                                                   ("trip_act", request_body.trip_act)) if value}
            saved, said = _map_travel_turn(session_id, destination, action_request,
                                           confirm_supplies=request_body.confirm_supplies, means=means)
            from app.apps.rpg.foundation.state.access import simulation_state_of
            from app.apps.rpg.rules.routines import hero_location

            # where the journey left the hero: there, a place before a harder road, or taken in after a death
            arrived = hero_location(simulation_state_of(saved) or {}) or destination
            action_result = {**action_result, "current_location_id": arrived, "changed": True}
        elif on_drawn_map and action_result.get("changed") is True and not result.get("idempotent"):
            # Nothing on a drawn map changes a campaign but a turn (owner, 2026-12-05).
            raise HTTPException(status_code=409, detail={"ok": False, "error": "map_action_not_available",
                                                         "map_id": map_id})
        else:
            # Looking (inspect) or a suggestion changes nothing; a fixture map's moves keep their older record.
            result_session = result.get("session")
            saved = (save_session(result_session, compact=False)
                     if isinstance(result_session, dict) and action_result.get("changed") is True else session)
        active_map_id = str(result.get("map_id") or map_id)
        drawn_view = _drawn_overlay(saved, active_map_id)
        definition, overlay = drawn_view if drawn_view is not None else _definition_and_overlay(saved, active_map_id)
        overlay_payload = _project_overlay_payload(saved, definition, overlay)
        return JSONResponse({
            "ok": True,
            "session_id": session_id,
            "map_id": active_map_id,
            "definition_revision": definition.definition_revision,
            "overlay_revision": overlay.overlay_revision,
            "session_turn_index": overlay.session_turn_index,
            "idempotent": bool(result.get("idempotent")),
            "action_result": action_result,
            "session": (viewed := player_session_view(saved)),
            "game": viewed.get("state", {}),  # the projected sheet: a story's quests redacted
            "overlay": overlay_payload,
            **said,
        }, headers={"Cache-Control": MAP_OVERLAY_CACHE_CONTROL})

    @router.post(
        "/api/rpg/sessions/{session_id}/maps/{map_id}/interior-design/redesign",
        response_model=RpgInteriorDesignResponse,
        tags=["rpg-map"],
    )
    def rpg_redesign_interior(session_id: str, map_id: str,
                              request_body: RpgInteriorRedesignRequestBody) -> dict[str, Any]:
        """A building's inside designed again for this campaign only, with the player's note for the designer (Q-16).
        The design shown stands until the new one is ready (the map's definition says ``redesigning``)."""
        session = _load_session_or_404(session_id)
        maps, location_id = _redesignable(session, map_id)
        _redesign(session, maps, location_id, request_body.instructions)
        return {"ok": True, "map_id": map_id, "location_id": location_id, "design": "redesigning"}

    @router.post(
        "/api/rpg/sessions/{session_id}/maps/{map_id}/interior-design/undo",
        response_model=RpgInteriorDesignResponse,
        tags=["rpg-map"],
    )
    def rpg_undo_interior_redesign(session_id: str, map_id: str) -> dict[str, Any]:
        """The design this campaign's last redesign of the place replaced comes back."""
        from app.apps.rpg.foundation.state.sections import MetaSection
        from app.apps.rpg.genesis.worlds.map_interior_authoring import undo_interior_redesign

        session = _load_session_or_404(session_id)
        _, location_id = _redesignable(session, map_id)
        if not undo_interior_redesign(scope=f"campaign:{MetaSection.from_document(session).campaign_id}",
                                      location_id=location_id):
            raise HTTPException(status_code=409, detail={"ok": False, "error": "nothing_to_undo", "map_id": map_id})
        return {"ok": True, "map_id": map_id, "location_id": location_id, "design": "designed"}

    _register_world_atlas_routes(router)
    _register_world_population_routes(router)


def _register_world_population_routes(router: APIRouter) -> None:
    """A world's made people (population.md, World Forge's view): see them by town, and regenerate a town's."""
    from app.apps.rpg.genesis.worlds import population_authoring as population

    @router.get("/api/rpg/worlds/{world_id}/population", response_model=RpgWorldPopulationResponse, tags=["rpg-world"])
    def rpg_world_population(world_id: str) -> dict[str, Any]:
        return {"ok": True, "world_id": world_id, "units": population.world_population(world_id)}

    @router.post("/api/rpg/worlds/{world_id}/population/regenerate", response_model=RpgWorldPopulationResponse,
                 tags=["rpg-world"])
    def rpg_regenerate_world_population(world_id: str, request_body: RpgWorldPopulationRegenerateBody) -> dict[str, Any]:
        """Forget a town's people; the next hero to arrive has them made anew. Campaigns that have them keep theirs."""
        if not population.regenerate(world_id, request_body.unit_id):
            raise HTTPException(status_code=409, detail={"ok": False, "error": "population_not_regenerable"})
        return {"ok": True, "world_id": world_id, "units": population.world_population(world_id)}


def _redesignable(session: dict[str, Any], map_id: str) -> tuple[Any, str]:
    """The drawn maps and the place a redesign is for: a building's or a venue's inside the player may open; 404 for
    a map that is not one, 403 for a room they have not been in, 409 while it is being designed."""
    maps = _drawn_maps(session)
    if maps is None or _drawn_definition(session, map_id, maps) is None:
        raise HTTPException(status_code=404, detail={"ok": False, "error": "map_definition_not_found", "map_id": map_id})
    from app.apps.rpg.world.map_atlas_assembler import INTERIOR_PREFIX

    location_id = maps.redesignable(map_id)
    if not location_id:
        error = "design_in_progress" if map_id.removeprefix(INTERIOR_PREFIX) in maps.designing else "not_designable"
        raise HTTPException(status_code=409, detail={"ok": False, "error": error, "map_id": map_id})
    return maps, location_id


def _redesign(session: dict[str, Any], maps: Any, location_id: str, instructions: str) -> None:
    from app.apps.rpg.foundation.state.sections import MetaSection
    from app.apps.rpg.genesis.worlds.map_atlas_source import campaign_map_inputs
    from app.apps.rpg.genesis.worlds.map_interior_authoring import RedesignRefused, request_interior_redesign

    designs = _interior_designs(session)
    if designs is None:
        raise HTTPException(status_code=503, detail={"ok": False, "error": "designs_unavailable"})
    _, lore = campaign_map_inputs(session)
    try:
        request_interior_redesign(
            scope=f"campaign:{MetaSection.from_document(session).campaign_id}", location_id=location_id,
            name=maps.place_name(location_id), description=maps.description(location_id),
            art_style=maps.atlas.art_style, genre=lore.genre if lore is not None else "", library=designs.library,
            current=designs.designs.get(location_id), change=instructions, site=maps.site_kind(location_id),
            rooms=_added_rooms(session, location_id))
    except RedesignRefused as exc:
        status = 503 if str(exc) == "no_design_model" else 409
        raise HTTPException(status_code=status, detail={"ok": False, "error": str(exc)}) from exc


def _register_world_atlas_routes(router: APIRouter) -> None:
    """A world's map atlas from its lore (docs/rpg/design/maps.md, phase 3): read, propose, adopt, discard, preview."""
    from app.apps.rpg.genesis.worlds import map_atlas_authoring as atlas

    @router.get("/api/rpg/worlds/{world_id}/map-atlas", response_model=RpgWorldMapAtlasResponse, tags=["rpg-world"])
    def rpg_world_map_atlas(world_id: str) -> dict[str, Any]:
        return _atlas_call(lambda: atlas.world_atlas_state(world_id))

    @router.post("/api/rpg/worlds/{world_id}/map-atlas/proposal", response_model=RpgWorldMapAtlasResponse,
                 tags=["rpg-world"])
    def rpg_propose_world_map_atlas(world_id: str) -> dict[str, Any]:
        """Asks the World Forge's model for the world's atlas; what survives the check waits for the author."""
        return _atlas_call(lambda: atlas.propose_world_atlas(world_id))

    @router.post("/api/rpg/worlds/{world_id}/map-atlas/adopt", response_model=RpgWorldMapAtlasResponse,
                 tags=["rpg-world"])
    def rpg_adopt_world_map_atlas(world_id: str) -> dict[str, Any]:
        from app.apps.rpg.genesis.worlds.scenery_authoring import request_world_scenery

        adopted = _atlas_call(lambda: atlas.adopt_world_atlas(world_id))
        request_world_scenery(world_id)  # with its maps, once; off this request
        return adopted

    @router.post("/api/rpg/worlds/{world_id}/map-atlas/discard", response_model=RpgWorldMapAtlasResponse,
                 tags=["rpg-world"])
    def rpg_discard_world_map_atlas(world_id: str) -> dict[str, Any]:
        return _atlas_call(lambda: atlas.discard_world_atlas_proposal(world_id))

    @router.get("/api/rpg/worlds/{world_id}/map-atlas/maps/{map_id}", response_model=RpgMapDefinitionResponse,
                tags=["rpg-world"])
    def rpg_world_map_atlas_preview(world_id: str, map_id: str,
                                    which: Literal["proposal", "adopted"] = Query(default="proposal")) -> dict[str, Any]:
        definition = _atlas_call(lambda: atlas.world_atlas_preview(world_id, map_id, which=which))
        if definition is None:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "map_definition_not_found", "map_id": map_id})
        return {"ok": True, "map_id": definition.map_id, "definition_revision": definition.definition_revision,
                "definition": _payload(definition)}

    @router.post("/api/rpg/worlds/{world_id}/map-atlas/maps/{map_id}/interior-design/redesign",
                 response_model=RpgWorldInteriorDesignResponse, tags=["rpg-world"])
    def rpg_redesign_world_interior(world_id: str, map_id: str, request_body: RpgInteriorRedesignRequestBody,
                                    which: Literal["proposal", "adopted"] = Query(default="proposal")) -> dict[str, Any]:
        """The world's author has a building's inside designed again, with a note for the designer (Q-16): every
        campaign of the world that has not redesigned the place itself draws the new design once it is ready."""
        return {**_world_design_call(world_id, map_id, lambda: atlas.redesign_world_interior(
            world_id, map_id, which=which, instructions=request_body.instructions)), "design": "redesigning"}

    @router.post("/api/rpg/worlds/{world_id}/map-atlas/maps/{map_id}/interior-design/undo",
                 response_model=RpgWorldInteriorDesignResponse, tags=["rpg-world"])
    def rpg_undo_world_interior_redesign(world_id: str, map_id: str,
                                         which: Literal["proposal", "adopted"] = Query(default="proposal")) -> dict[str, Any]:
        """The design the author's last redesign of a world's place replaced comes back."""
        return {**_world_design_call(world_id, map_id, lambda: atlas.undo_world_interior_redesign(
            world_id, map_id, which=which)), "design": "designed"}


def _world_design_call(world_id: str, map_id: str, call: Any) -> dict[str, Any]:
    """An author's redesign or undo of a world's place: a map the preview does not draw is 404; no model (or no
    store) to ask 503; one being designed, one that is not a building's inside, or nothing to undo 409."""
    from app.apps.rpg.genesis.worlds.map_atlas_authoring import InteriorNotInWorld
    from app.apps.rpg.genesis.worlds.map_interior_authoring import RedesignRefused

    def run() -> str:
        try:
            return call()
        except InteriorNotInWorld as exc:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "map_definition_not_found",
                                                         "map_id": map_id}) from exc
        except RedesignRefused as exc:
            status = 503 if str(exc) in {"no_design_model", "designs_unavailable"} else 409
            raise HTTPException(status_code=status, detail={"ok": False, "error": str(exc), "map_id": map_id}) from exc

    location_id = _atlas_call(run)
    return {"ok": True, "map_id": map_id, "location_id": location_id, "world_id": world_id}


def _atlas_call(call: Any) -> Any:
    from app.apps.rpg.genesis.worlds.map_atlas_authoring import AtlasProposalUnavailable, AtlasWorldNotFound

    try:
        return call()
    except AtlasWorldNotFound as exc:  # only this: an internal KeyError is a server error, not a missing world
        raise HTTPException(status_code=404, detail={"ok": False, "error": "world_not_found"}) from exc
    except AtlasProposalUnavailable as exc:
        raise HTTPException(status_code=503, detail={"ok": False, "error": "map_atlas_model_unavailable",
                                                     "reason": str(exc)}) from exc
    except (ValueError, MapWorldIntegrationError) as exc:
        raise HTTPException(status_code=409, detail={"ok": False, "error": str(exc) or "map_atlas_unavailable"}) from exc


def _map_travel_turn(session_id: str, destination: str, action_request: Any, *,
                     confirm_supplies: bool = False,
                     means: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """The journey as a structured-action turn; the campaign as it stands after it, and what the turn says of the
    hero's conduct (``character_of_turn``). A journey the pack will not see through is refused first (409
    ``travel_supplies_confirm``, with what to buy here), unless ``confirm_supplies``."""
    import uuid

    from app.apps.rpg.edge.api.turn_pipeline import character_of_turn, submit_rpg_turn

    payload = submit_rpg_turn(
        session_id=session_id, command=f"I travel to {destination} by the map.",
        submission_id=f"map:{getattr(action_request, 'client_action_id', None) or uuid.uuid4().hex}", source="world_map",
        action={"turn_kind": "structured_action", "type": "map_travel", "location_id": destination,
                **({"confirm_supplies": True} if confirm_supplies else {}), **dict(means or {})})
    if payload.get("ok") is False:
        detail = {key: value for key, value in payload.items() if key != "status_code"}
        raise HTTPException(status_code=int(payload.get("status_code") or 409), detail=detail)
    return load_session(session_id), character_of_turn(payload)


def _project_overlay_payload(session: dict[str, Any], definition: Any, overlay: Any) -> dict[str, Any]:
    dynamic = project_dynamic_map_overlay(session, definition)
    payload = merge_dynamic_overlay_payload(_payload(overlay), dynamic)
    markers = project_living_map_markers(session, definition)
    living = project_living_map_state(session, definition)
    politics = _map_politics(session)
    nature = _map_nature(session)
    return {**merge_living_overlay_payload(payload, markers.markers, living), "lines": _map_lines(session),
            **({"politics": politics} if politics else {}), **({"nature": nature} if nature else {})}


def _map_nature(session: dict[str, Any]) -> dict[str, Any]:
    """The floods, wildfires, closed roads and burnt ground the hero knows of (living-nature.md, section 8)."""
    from app.apps.rpg.foundation.state.access import simulation_state_of
    from app.apps.rpg.world.nature_map import on_the_map

    return on_the_map(simulation_state_of(session) or {})


def _map_politics(session: dict[str, Any]) -> dict[str, Any]:
    """Who governs each place (politics.md, section 21): its sovereign and colour, occupied places in the occupier's,
    the fronts (the places under siege), embargoes, and the forces the hero knows of (where they
    stand, or of a polity they rule). {} in a world without politics."""
    from app.apps.rpg.foundation.state.access import simulation_state_of, world_model_of
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.politics import government
    from app.apps.rpg.foundation.state import politics_book as S
    from app.apps.rpg.rules.politics import war
    from app.apps.rpg.rules.unfound import open_places

    simulation = simulation_state_of(session) or {}
    if not S.has_politics(simulation):
        return {}
    world = world_model_of(simulation) or {}
    polities = S.polities(simulation)
    colour = {pid: index for index, pid in enumerate(sorted(polities))}
    name = {pid: str(row.get("name") or pid) for pid, row in polities.items()}
    places = open_places(world)
    scopes = sorted({*places, *(str(row.get("region_id") or "") for row in places.values())} - {""})
    sovereigns, occupied = {}, {}
    for scope in scopes:
        pid, by = sovereign_of(simulation, scope), occupier_of(simulation, scope)
        if pid in colour:
            sovereigns[scope] = {"polity": name[pid], "colour": colour[pid]}
        if by in colour:
            occupied[scope] = {"by": name[by], "colour": colour[by]}
    forces = war.forces(simulation)
    fronts = sorted({str(row.get("place") or "") for row in S.part(simulation, S.SIEGES).values()} - {""})
    location = routines.hero_location(simulation)
    here = settlement_of(world, location) or location
    ruled = {pid for pid, _ in government.rules(simulation)}
    known = [{"place": str(row.get("at") or ""), "side": name.get(str(row.get("polity")), ""),
              "colour": colour.get(str(row.get("polity")), 0), "strength": int(row.get("strength") or 0)}
             for _, row in sorted(forces.items())
             if row.get("at") and (row.get("polity") in ruled or row.get("at") == here)]
    embargoes = sorted(" and ".join(sorted(name.get(pid, pid) for pid in str(key).split("|")))
                       for key, row in S.part(simulation, S.RELATIONS).items()
                       if isinstance(row, dict) and row.get("state") == "embargo")
    return {"sovereigns": sovereigns, **({"occupied": occupied} if occupied else {}),
            **({"fronts": fronts} if fronts else {}), **({"forces": known} if known else {}),
            **({"embargoes": embargoes} if embargoes else {})}


def _map_lines(session: dict[str, Any]) -> list[dict[str, Any]]:
    """The world's scheduled lines, to draw between their stops on the world and region maps (travel-modes.md,
    section 11): water and air dashed, rail as rail. A cab goes anywhere and is not drawn."""
    from app.apps.rpg.foundation.state.access import simulation_state_of
    from app.apps.rpg.rules.lines import lines_of

    drawn = []
    for line in lines_of(simulation_state_of(session) or {}):
        if line.get("service") == "on_demand":
            continue
        ways = [str(way) for way in line.get("ways") or ()]
        drawn.append({"id": str(line.get("id") or ""), "name": str(line.get("name") or ""),
                      "role": str(line.get("role") or ""), "way": ways[0] if ways else "road",
                      "stops": [str(stop) for stop in line.get("stops") or ()]})
    return drawn


def _definition_response(definition: Any, request: Request, known_revision: str | None,
                         cache_control: str = MAP_DEFINITION_CACHE_CONTROL) -> Response:
    etag = _etag(definition.definition_revision)
    headers = {"Cache-Control": cache_control, "ETag": etag}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return JSONResponse({
        "ok": True,
        "map_id": definition.map_id,
        "definition_revision": definition.definition_revision,
        "definition": _payload(definition) if known_revision != definition.definition_revision else None,
    }, headers=headers)


def _load_session_or_404(session_id: str) -> dict[str, Any]:
    session = load_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found", "session_id": session_id})
    return session


def _session_repository(session: dict[str, Any]) -> Any:
    try:
        return map_repository_for_session(session)
    except MapWorldIntegrationError as exc:
        raise HTTPException(
            status_code=409,
            detail={"ok": False, "error": exc.code, "reason": exc.detail or exc.code},
        ) from exc


def _definition_and_overlay(session: dict[str, Any], map_id: str) -> tuple[Any, Any]:
    repository = _session_repository(session)
    try:
        definition = repository.get(map_id)
        overlay = project_session_map_overlay(session, map_id, repository)
        return definition, overlay
    except MapDefinitionNotFound as exc:
        raise HTTPException(status_code=404, detail={"ok": False, "error": "map_definition_not_found", "map_id": map_id}) from exc


def _drawn_maps(session: dict[str, Any]) -> Any:
    """The campaign's code-drawn maps (docs/rpg/design/maps.md), from its world's atlas and lore, a site with an
    authored map drawn from it (Q-77); ``None`` when it has no world graph. A world that cannot be read is drawn from
    the campaign's own graph."""
    from app.apps.rpg.genesis.worlds.campaign_drawn_maps import campaign_drawn_maps

    try:
        return campaign_drawn_maps(session, with_authored=True)
    except MapWorldIntegrationError as exc:
        raise HTTPException(status_code=409, detail={"ok": False, "error": exc.code, "reason": exc.detail or exc.code}) from exc
    except Exception:  # noqa: BLE001 - a drawing that fails leaves the campaign its older maps, never a broken map
        _LOGGER.warning("rpg_drawn_maps_failed", exc_info=True)
        return None


_BUILD = object()  # no drawn maps given: build them


def _drawn_definition(session: dict[str, Any], map_id: str, maps: Any = _BUILD) -> Any:
    """A drawn map's definition, refused when it is a room the hero has not been in; ``None`` when not a drawn map.
    ``maps``: the request's drawn maps when it has them already (one drawing per request, so its definition and its
    overlay never come from two drawings)."""
    maps = _drawn_maps(session) if maps is _BUILD else maps
    try:
        definition = maps.repository.find(map_id) if maps is not None else None
    except Exception:  # noqa: BLE001 - as _drawn_maps: the campaign's older map serves instead
        _LOGGER.warning("rpg_drawn_map_failed map=%s", map_id, exc_info=True)
        return None
    if definition is None:
        return None
    refused = maps.refusal(map_id)
    if refused is not None:  # a town the hero does not know, a room they have not been in
        raise HTTPException(status_code=403, detail={"ok": False, "error": refused, "map_id": map_id})
    _design_when_first_drawn(session, maps, map_id)
    return definition


def _interior_designs(session: dict[str, Any]) -> Any:
    """The designs of the campaign's places (Q-16); ``None`` when they cannot be read (the roles' plans draw)."""
    from app.apps.rpg.foundation.state.sections import MetaSection
    from app.apps.rpg.genesis.worlds.map_interior_authoring import campaign_interior_designs

    try:
        return campaign_interior_designs(session, MetaSection.from_document(session).campaign_id)
    except Exception:  # noqa: BLE001 - designs are a nicety for the drawing, never a reason to fail it
        _LOGGER.warning("rpg_interior_designs_unavailable", exc_info=True)
        return None


def _design_when_first_drawn(session: dict[str, Any], maps: Any, map_id: str) -> None:
    """A place's inside drawn for the first time without a design is designed from its description, off the request
    (Q-16); the role's plan stands in until it is ready."""
    location_id = maps.designable(map_id)
    if not location_id:
        _design_added_rooms(session, maps, map_id)
        return
    from app.apps.rpg.foundation.state.sections import MetaSection, WorldSection
    from app.apps.rpg.genesis.worlds.map_atlas_source import campaign_map_inputs
    from app.apps.rpg.genesis.worlds.map_interior_authoring import request_interior_design

    try:
        designs = _interior_designs(session)
        if designs is None or location_id in designs.settled:
            return
        _, lore = campaign_map_inputs(session)
        world_places = frozenset(lore.place_text) if lore is not None else frozenset()
        scope = designs.scope_of(location_id, world_places)
        request_interior_design(
            campaign_id=MetaSection.from_document(session).campaign_id,
            world_id=WorldSection.from_document(session).world_id, scope=scope, location_id=location_id,
            name=maps.place_name(location_id), description=maps.description(location_id),
            art_style=maps.atlas.art_style, genre=lore.genre if lore is not None else "", library=designs.library,
            site=maps.site_kind(location_id), rooms=_added_rooms(session, location_id))
    except Exception:  # noqa: BLE001 - asking for a design never fails the map it was asked from
        _LOGGER.warning("rpg_interior_design_not_requested map=%s", map_id, exc_info=True)


def _added_rooms(session: dict[str, Any], location_id: str) -> list[str]:
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.rules.places import rooms

    return rooms.by_place(sections.simulation_state_of(session)).get(location_id, [])


def _design_added_rooms(session: dict[str, Any], maps: Any, map_id: str) -> None:
    """A building of the hero's that had a room added since its inside was designed is designed once more, with it
    (building-and-places.md, 9.1). Until that is ready, or where nothing can be asked, the design it has stands."""
    from app.apps.rpg.rules.places.rooms import called

    location_id = maps.redesignable(map_id)
    added = _added_rooms(session, location_id) if location_id else []
    if not added:
        return
    try:
        designs = _interior_designs(session)
        if designs is None or location_id not in designs.designs or set(added) <= designs.rooms.get(location_id, frozenset()):
            return
        new = [room for room in added if room not in designs.rooms.get(location_id, frozenset())]
        _redesign(session, maps, location_id, f"Built onto it since: {called(new)}. Keep the rest as it is.")
    except Exception:  # noqa: BLE001 - as above: also HTTPException, for no model or a design on its way
        _LOGGER.info("rpg_added_rooms_not_designed map=%s", map_id)


def _drawn_overlay(session: dict[str, Any], map_id: str) -> tuple[Any, Any] | None:
    """A drawn map with what the hero sees on it: the turn's own overlay where this is their active map and it
    finds them on it, else the browse overlay (the places they know, where they are; nothing to do)."""
    maps = _drawn_maps(session)
    definition = _drawn_definition(session, map_id, maps)
    if definition is None:
        return None
    overlay = project_session_map_overlay(session, map_id, maps.repository)
    if overlay.availability != "ready":
        overlay = maps.browse_overlay(session, map_id, _grid_standing(session, map_id, _ground_grid(maps, map_id)))
    return definition, overlay


def _ground_grid(maps: Any, map_id: str) -> Any:
    """The world's own grid a drawn map is a site's ground drawn from (Q-77), or ``None``."""
    from app.apps.rpg.world.map_atlas_assembler import INTERIOR_PREFIX

    return maps.ground_grid(map_id.removeprefix(INTERIOR_PREFIX)) if map_id.startswith(INTERIOR_PREFIX) else None


def _grid_standing(session: dict[str, Any], map_id: str, ground: Any = None) -> Any:
    """Where the campaign's grid of the drawn room ``map_id`` has the hero and a fight's foes, when the hero stands
    on it (maps.md, "One layout"); for a site drawn from the world's own grid (``ground``, Q-77), that grid, with its
    people where it has them. ``None`` otherwise."""
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.foundation.state.sections import MetaSection
    from app.apps.rpg.session.turn.tactical import map_for_turn
    from app.apps.rpg.world.map_interior_grid import drawn_grid_map_id
    from app.apps.rpg.world.map_people import GridStanding
    from app.apps.rpg.world.tactical_spatial import (
        fighters_on_grid,
        hero_on_map,
        in_the_fight_on_grid,
        people_on_grid,
    )

    campaign_id = MetaSection.from_document(session).campaign_id
    current = str(dict(session.get("state") or {}).get("current_map_instance_id") or "")
    grid_id = ground.map_id if ground is not None else drawn_grid_map_id(campaign_id, map_id)
    if not campaign_id or not current.startswith(f"{campaign_id}:map:{grid_id}:"):
        return None
    try:
        definition, snapshot = map_for_turn(current, campaign_id=campaign_id)
    except Exception:  # noqa: BLE001 - the room is drawn as without its grid
        _LOGGER.warning("rpg_drawn_grid_unreadable instance=%s", current, exc_info=True)
        return None
    simulation = sections.simulation_state_of(session) or {}
    combat = sections.combat_state_of(simulation)
    combat = combat if isinstance(combat, dict) else {}
    participants = combat.get("participants") if isinstance(combat.get("participants"), dict) else {}
    hero_id = hero_on_map(campaign_id)
    seen = fighters_on_grid(snapshot, combat)
    hero = next((actor.cell for actor in seen.actors if actor.actor_id == hero_id), None)
    rows = {actor.actor_id: dict(participants.get(actor.actor_id) or {}) for actor in seen.actors
            if actor.actor_id in participants}
    foes = tuple((actor.actor_id, str(rows[actor.actor_id].get("name") or "Foe"), actor.cell)
                 for actor in seen.actors if rows.get(actor.actor_id, {}).get("side") == "enemy")
    friends = tuple((actor.actor_id, str(rows[actor.actor_id].get("name") or "Friend"), actor.cell)
                    for actor in seen.actors if rows.get(actor.actor_id, {}).get("side") not in {None, "enemy"})
    people: tuple[tuple[str, tuple[int, int]], ...] = ()
    if ground is not None:  # the grid's own rule places the people present (as the play screen's grid shows them)
        placed = people_on_grid(definition, seen, simulation, sections.runtime_state_of(session) or {})
        people = tuple((actor.actor_id, actor.cell) for actor in placed.actors
                       if actor.actor_id != hero_id and actor.actor_id not in participants)
    return GridStanding(hero=hero, foes=foes, fight=combat.get("active") is True, friends=friends,
                        away=frozenset(in_the_fight_on_grid(simulation)), people=people)


def _map_action_request(raw: object) -> MapActionRequest:
    payload = raw if isinstance(raw, dict) else {}
    action = str(payload.get("action") or "").strip().lower()
    target_object_id = str(payload.get("target_object_id") or "").strip()
    definition_revision = str(payload.get("definition_revision") or "").strip()
    try:
        overlay_revision = int(cast(Any, payload.get("overlay_revision")))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail={"ok": False, "error": "invalid_overlay_revision"}) from exc
    if action not in _ALLOWED_ACTIONS:
        raise HTTPException(status_code=422, detail={"ok": False, "error": "invalid_map_action"})
    if not target_object_id or not definition_revision or overlay_revision < 0:
        raise HTTPException(status_code=422, detail={"ok": False, "error": "invalid_map_action_request"})
    return MapActionRequest(
        action=action,  # type: ignore[arg-type]
        target_object_id=target_object_id,
        definition_revision=definition_revision,
        overlay_revision=overlay_revision,
        route_id=str(payload.get("route_id") or "").strip() or None,
        client_action_id=str(payload.get("client_action_id") or "").strip() or None,
    )


def _payload(value: object) -> Any:
    return json.loads(canonical_map_json(value))


def _etag(value: str) -> str:
    return f'"{value}"'
