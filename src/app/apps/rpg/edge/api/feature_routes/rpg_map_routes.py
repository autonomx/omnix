"""Cache-aware RPG map definition, overlay, and authoritative action routes."""

from __future__ import annotations
from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from fastapi import APIRouter

import json
from typing import Any, cast

from fastapi import HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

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

class _TypedRequestModel(_TypedRequestBaseModel):
    model_config = _TypedRequestConfigDict(extra="allow", populate_by_name=True)

class RpgMapActionRequestBody(_TypedRequestModel):
    action: Literal["travel", "inspect", "enter", "talk", "trade"]
    target_object_id: str
    definition_revision: str
    overlay_revision: int = _typed_field(ge=0)
    route_id: str | None = None
    client_action_id: str | None = None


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


_ROUTE_SENTINEL = "_omnix_rpg_map_routes_registered"
MAP_DEFINITION_CACHE_CONTROL = "public, max-age=3600, immutable"
MAP_OVERLAY_CACHE_CONTROL = "no-store"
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
            repository = _session_repository(_load_session_or_404(session_id))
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
        repository = _session_repository(session)
        try:
            definition = repository.get(map_id)
        except MapDefinitionNotFound as exc:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "map_definition_not_found", "map_id": map_id}) from exc
        return _definition_response(definition, request, known_definition_revision)

    @router.get(
        "/api/rpg/sessions/{session_id}/maps/{map_id}/overlay",
        response_model=RpgMapOverlayResponse,
        tags=["rpg-map"],
    )
    def rpg_map_overlay(session_id: str, map_id: str) -> Response:
        session = _load_session_or_404(session_id)
        definition, overlay = _definition_and_overlay(session, map_id)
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
        repository = _session_repository(session)
        try:
            result = apply_map_action(session, map_id, action_request, repository)
        except MapDefinitionNotFound as exc:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "map_definition_not_found", "map_id": map_id}) from exc
        except MapActionError as exc:
            from app.apps.rpg.edge.api.stale_view import stale_refusal

            raise HTTPException(status_code=exc.status_code,
                                detail=stale_refusal(session_id, map_action_error_payload(exc, map_id))) from exc

        action_result = dict(result.get("action_result") or {})
        world_places = ((session.get("simulation_state") or {}).get("world_model") or {}).get("locations") or {}
        destination = str(action_result.get("current_location_id") or action_result.get("target_location_id") or "")
        if (action_request.action in {"travel", "enter"} and not result.get("idempotent") and destination in world_places):
            # A journey in the campaign's own world is a turn (the travel rule moves the hero; the map follows).
            saved = _map_travel_turn(session_id, destination, action_request)
            action_result = {**action_result, "current_location_id": destination, "changed": True}
        else:
            # Looking (inspect) or a suggestion changes nothing; a fixture map's moves keep their older record.
            result_session = result.get("session")
            saved = (save_session(result_session, compact=False)
                     if isinstance(result_session, dict) and action_result.get("changed") is True else session)
        active_map_id = str(result.get("map_id") or map_id)
        definition, overlay = _definition_and_overlay(saved, active_map_id)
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
        }, headers={"Cache-Control": MAP_OVERLAY_CACHE_CONTROL})


def _map_travel_turn(session_id: str, destination: str, action_request: Any) -> dict[str, Any]:
    """The journey as a structured-action turn; the campaign as it stands after it."""
    import uuid

    from app.apps.rpg.edge.api.turn_pipeline import submit_rpg_turn

    payload = submit_rpg_turn(
        session_id=session_id, command=f"I travel to {destination} by the map.",
        submission_id=f"map:{getattr(action_request, 'client_action_id', None) or uuid.uuid4().hex}", source="world_map",
        action={"turn_kind": "structured_action", "type": "map_travel", "location_id": destination})
    if payload.get("ok") is False:
        detail = {key: value for key, value in payload.items() if key != "status_code"}
        raise HTTPException(status_code=int(payload.get("status_code") or 409), detail=detail)
    return load_session(session_id)


def _project_overlay_payload(session: dict[str, Any], definition: Any, overlay: Any) -> dict[str, Any]:
    dynamic = project_dynamic_map_overlay(session, definition)
    payload = merge_dynamic_overlay_payload(_payload(overlay), dynamic)
    markers = project_living_map_markers(session, definition)
    living = project_living_map_state(session, definition)
    return merge_living_overlay_payload(payload, markers.markers, living)


def _definition_response(definition: Any, request: Request, known_revision: str | None) -> Response:
    etag = _etag(definition.definition_revision)
    headers = {"Cache-Control": MAP_DEFINITION_CACHE_CONTROL, "ETag": etag}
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
