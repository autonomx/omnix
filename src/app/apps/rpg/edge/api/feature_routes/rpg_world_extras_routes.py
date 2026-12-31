"""A published world's extras on the World Forge page: where each stands, and one press that makes what is missing
(its maps, growth tree, main story and old stories), in the background."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.apps.rpg.genesis.worlds.progression_authoring import TreeWorldNotFound
from app.apps.rpg.genesis.worlds.world_extras import ExtrasRefused, start_world_extras, world_extras_state

_ROUTE_SENTINEL = "_omnix_rpg_world_extras_routes_registered"


class RpgWorldExtra(BaseModel):
    """``waiting``: a draft its author has yet to adopt. ``reason``: why it wasn't made, for a failed one."""

    id: Literal["maps", "progression", "main_story", "old_stories", "rewards"]
    label: str
    status: Literal["missing", "queued", "making", "made", "failed", "waiting"]
    reason: Literal["", "model_unavailable", "not_made"] = ""


class RpgWorldExtrasResponse(BaseModel):
    ok: bool
    world_id: str
    published: bool
    running: bool
    items: list[RpgWorldExtra]


def _call(call: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        return call()
    except (KeyError, TreeWorldNotFound) as exc:
        raise HTTPException(status_code=404, detail={"ok": False, "error": "world_not_found"}) from exc
    except ExtrasRefused as exc:
        raise HTTPException(status_code=503 if str(exc) == "no_model" else 409,
                            detail={"ok": False, "error": str(exc)}) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail={"ok": False, "error": str(exc) or "world_extras_unavailable"}) from exc


def register_rpg_world_extras_routes(router: APIRouter, state: object | None = None) -> None:
    if getattr(router, _ROUTE_SENTINEL, False):
        return
    setattr(router, _ROUTE_SENTINEL, True)

    @router.get("/api/rpg/worlds/{world_id}/extras", response_model=RpgWorldExtrasResponse, tags=["rpg-world"])
    def rpg_world_extras(world_id: str) -> dict[str, Any]:
        return _call(lambda: world_extras_state(world_id))

    @router.post("/api/rpg/worlds/{world_id}/extras", response_model=RpgWorldExtrasResponse, tags=["rpg-world"])
    def rpg_make_world_extras(world_id: str) -> dict[str, Any]:
        """Starts making what the world hasn't got, and answers at once; the state says how far it is."""
        return _call(lambda: start_world_extras(world_id))


__all__ = ["RpgWorldExtra", "RpgWorldExtrasResponse", "register_rpg_world_extras_routes"]
