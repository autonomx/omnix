"""What a generated world is refused publication for, put right in the background: one press, how far it is, and what
was changed or left (``genesis/worlds/generation_publication_fixes``)."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.apps.rpg.genesis.worlds.generation_publication_fixes import (
    FixesRefused,
    publication_fixes_state,
    start_publication_fixes,
)

_ROUTE_SENTINEL = "_omnix_rpg_world_fix_routes_registered"


class RpgWorldFixChange(BaseModel):
    """One field of an entry, before and after (the words around what changed, for a long text)."""

    topic_id: str
    entity_id: str
    name: str
    label: str
    before: str
    after: str


class RpgWorldFixResult(BaseModel):
    """``partly``: some problems stay. ``problems`` are the checks' own rows, with the entry each names."""

    status: Literal["fixed", "partly", "stuck", "failed"]
    reason: Literal["", "model_unavailable", "world_changed", "not_fixed"] = ""
    changes: list[RpgWorldFixChange] = Field(default_factory=list)
    problems: list[dict[str, Any]] = Field(default_factory=list)
    finished_at: str = ""


class RpgWorldFixesResponse(BaseModel):
    ok: bool
    run_id: str
    running: bool
    step: Literal["", "checking", "fixing", "confirming", "saving"] = ""
    found: int = 0
    left: int = 0
    result: RpgWorldFixResult | None = None


def _call(call: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        return call()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail={"ok": False, "error": "world_generation_not_found"}) from exc
    except FixesRefused as exc:
        raise HTTPException(status_code=503 if str(exc) == "no_model" else 409,
                            detail={"ok": False, "error": str(exc)}) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail={"ok": False, "error": str(exc) or "world_fixes_unavailable"}) from exc


def register_rpg_world_fix_routes(router: APIRouter, state: object | None = None) -> None:
    if getattr(router, _ROUTE_SENTINEL, False):
        return
    setattr(router, _ROUTE_SENTINEL, True)

    @router.get("/api/rpg/world-generation/{run_id}/fixes", response_model=RpgWorldFixesResponse, tags=["rpg-world"])
    def rpg_world_fixes(run_id: str) -> dict[str, Any]:
        return _call(lambda: publication_fixes_state(run_id))

    @router.post("/api/rpg/world-generation/{run_id}/fixes", response_model=RpgWorldFixesResponse, tags=["rpg-world"])
    def rpg_fix_world(run_id: str) -> dict[str, Any]:
        """Starts putting the world right, and answers at once; the state says how far it is."""
        return _call(lambda: start_publication_fixes(run_id))


__all__ = ["RpgWorldFixChange", "RpgWorldFixResult", "RpgWorldFixesResponse", "register_rpg_world_fix_routes"]
