"""Hidden gateway routes for campaign-owned geometry patch events."""
from __future__ import annotations
from fastapi import APIRouter

from typing import Any

from fastapi import Request

from app.apps.rpg.world.map_geometry_patch import ApplyGeometryPatchCommand
from app.apps.rpg.world.map_geometry_patch_service import apply_campaign_geometry_patch
from app.apps.rpg.edge.api.route_contracts import (
    RpgGeometryPatchResponse,
)
from app.apps.rpg.edge.api.web_contracts import documented
from app.apps.rpg.edge.api.route_helpers import raise_domain_or_shape_error as _raise_domain_error
from app.apps.rpg.edge.api.route_helpers import request_object as _body

RpgApplyGeometryPatchRequestBody = ApplyGeometryPatchCommand


_ROUTE_SENTINEL = "_omnix_rpg_geometry_patch_routes_registered"


def register_rpg_geometry_patch_routes(router: APIRouter, state) -> None:
    if getattr(state, _ROUTE_SENTINEL, False):
        return
    setattr(state, _ROUTE_SENTINEL, True)

    @router.post(
        "/api/rpg/map-instances/{map_instance_id}/geometry-patches",
        responses=documented(RpgGeometryPatchResponse),
    )
    def rpg_apply_geometry_patch(
        map_instance_id: str,
        request: Request, request_body: RpgApplyGeometryPatchRequestBody,
    ) -> dict[str, Any]:
        try:
            command = ApplyGeometryPatchCommand.model_validate(
                _body(request_body.model_dump(exclude_unset=True, by_alias=True))
            )
            event, snapshot = apply_campaign_geometry_patch(
                map_instance_id,
                command,
            )
            return {
                "ok": True,
                "event": event.model_dump(mode="json"),
                "snapshot": snapshot.model_dump(mode="json"),
            }
        except Exception as exc:
            _raise_domain_error(exc)
            raise
