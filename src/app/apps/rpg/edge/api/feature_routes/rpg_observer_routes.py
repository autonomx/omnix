"""Hidden gateway routes for observer knowledge and safe map projections."""
from __future__ import annotations
from fastapi import APIRouter

from typing import Any

from fastapi import Query, Request

from app.apps.rpg.world.map_observer_runtime import ObserverPerceptionPolicy
from app.apps.rpg.world.map_observer_service import (
    load_campaign_observer_projection,
    observe_campaign_map,
)

from pydantic import BaseModel as _TypedRequestBaseModel, ConfigDict as _TypedRequestConfigDict, Field as _typed_field
from app.apps.rpg.edge.api.route_contracts import (
    RpgObserveMapResponse,
    RpgObserverProjectionResponse,
)
from app.apps.rpg.edge.api.web_contracts import documented
from app.apps.rpg.edge.api.route_helpers import raise_domain_or_shape_error as _raise_domain_error
from app.apps.rpg.edge.api.route_helpers import request_object as _body

class _TypedRequestModel(_TypedRequestBaseModel):
    model_config = _TypedRequestConfigDict(extra="allow", populate_by_name=True)

class RpgObserveMapRequestBody(_TypedRequestModel):
    sight_radius: int | None = _typed_field(default=None, ge=1, le=128)
    detection_radius: int | None = _typed_field(default=None, ge=0, le=128)
    remember_terrain: bool | None = None
    expected_knowledge_revision: int | None = _typed_field(default=None, ge=0)
    # One of the hero's powers, to have the grid mark where it may go (fight-tactics.md, 15).
    aiming: str | None = _typed_field(default=None, max_length=200)


_ROUTE_SENTINEL = "_omnix_rpg_observer_routes_registered"


def register_rpg_observer_routes(router: APIRouter, state) -> None:
    if getattr(state, _ROUTE_SENTINEL, False):
        return
    setattr(state, _ROUTE_SENTINEL, True)

    @router.post(
        "/api/rpg/map-instances/{map_instance_id}/observers/{observer_actor_id}/observe",
        responses=documented(RpgObserveMapResponse),
    )
    def rpg_observe_map(
        map_instance_id: str,
        observer_actor_id: str,
        request: Request, request_body: RpgObserveMapRequestBody,
    ) -> dict[str, Any]:
        payload = dict(_body(request_body.model_dump(exclude_unset=True, by_alias=True)))
        expected = payload.pop("expected_knowledge_revision", None)
        aiming = str(payload.pop("aiming", None) or "")
        try:
            policy = ObserverPerceptionPolicy.model_validate(payload)
            return observe_campaign_map(
                map_instance_id,
                observer_actor_id=observer_actor_id,
                policy=policy,
                expected_knowledge_revision=(
                    int(expected) if expected is not None else None
                ),
                aiming=aiming,
            )
        except Exception as exc:
            _raise_domain_error(exc)
            raise

    @router.get(
        "/api/rpg/map-instances/{map_instance_id}/observers/{observer_actor_id}/projection",
        responses=documented(RpgObserverProjectionResponse),
    )
    def rpg_observer_projection(
        map_instance_id: str,
        observer_actor_id: str,
        _known_revision: int | None = Query(default=None, ge=0),
    ) -> dict[str, Any]:
        try:
            return load_campaign_observer_projection(
                map_instance_id,
                observer_actor_id=observer_actor_id,
            )
        except Exception as exc:
            _raise_domain_error(exc)
            raise
