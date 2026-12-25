"""A world's growth tree in World Forge (docs/rpg/design/ability-trees.md, phase 2): read it, have the model redraft
it from the lore, adopt the draft, or discard it.

A draft is a proposal: ``rules.player.tree.checked_tree`` decides whether it is valid, and only a valid draft can be
adopted. An adopted tree reaches the campaigns made after it; a campaign keeps the tree it was made with.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

_ROUTE_SENTINEL = "_omnix_rpg_progression_tree_routes_registered"


class RpgWorldProgressionTreeResponse(BaseModel):
    """The world's adopted tree, the draft waiting for its author (with what the checker still finds wrong), and the
    generic tree a world without its own plays, with what each kind of perk does (its plain form and its stronger one)."""

    model_config = ConfigDict(extra="allow")

    ok: bool
    world_id: str
    adopted: dict[str, Any] | None
    proposal: dict[str, Any] | None
    generic: dict[str, Any]
    perks: dict[str, dict[str, str]]


def _call(call: Any) -> dict[str, Any]:
    from app.apps.rpg.genesis.worlds.progression_authoring import TreeProposalUnavailable, TreeWorldNotFound

    try:
        return call()
    except TreeWorldNotFound as exc:
        raise HTTPException(status_code=404, detail={"ok": False, "error": "world_not_found"}) from exc
    except TreeProposalUnavailable as exc:
        raise HTTPException(status_code=503, detail={"ok": False, "error": "progression_tree_model_unavailable",
                                                     "reason": str(exc)}) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail={"ok": False, "error": str(exc) or "progression_tree_unavailable"}) \
            from exc


def register_rpg_progression_tree_routes(router: APIRouter, state: object | None = None) -> None:
    if getattr(router, _ROUTE_SENTINEL, False):
        return
    setattr(router, _ROUTE_SENTINEL, True)
    from app.apps.rpg.genesis.worlds import progression_authoring as authoring

    @router.get("/api/rpg/worlds/{world_id}/progression-tree", response_model=RpgWorldProgressionTreeResponse,
                tags=["rpg-world"])
    def rpg_world_progression_tree(world_id: str) -> dict[str, Any]:
        return _call(lambda: authoring.world_tree_state(world_id))

    @router.post("/api/rpg/worlds/{world_id}/progression-tree/proposal",
                 response_model=RpgWorldProgressionTreeResponse, tags=["rpg-world"])
    def rpg_propose_world_progression_tree(world_id: str) -> dict[str, Any]:
        """Asks the World Forge's model to draft the tree from the world's lore (checked, with up to two repairs);
        the draft waits for the author."""
        return _call(lambda: authoring.propose_world_tree(world_id))

    @router.post("/api/rpg/worlds/{world_id}/progression-tree/adopt", response_model=RpgWorldProgressionTreeResponse,
                 tags=["rpg-world"])
    def rpg_adopt_world_progression_tree(world_id: str) -> dict[str, Any]:
        return _call(lambda: authoring.adopt_world_tree(world_id))

    @router.post("/api/rpg/worlds/{world_id}/progression-tree/discard",
                 response_model=RpgWorldProgressionTreeResponse, tags=["rpg-world"])
    def rpg_discard_world_progression_tree(world_id: str) -> dict[str, Any]:
        return _call(lambda: authoring.discard_world_tree_proposal(world_id))


__all__ = ["RpgWorldProgressionTreeResponse", "register_rpg_progression_tree_routes"]
