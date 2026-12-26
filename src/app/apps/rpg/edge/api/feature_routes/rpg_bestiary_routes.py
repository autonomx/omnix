"""The bestiary's designed looks (docs/rpg/design/looks.md, Q-286; enemies.md 13 and 13b, Q-201).

The play screen's Bestiary page reads the creatures met, each with the look its words derive, from the player view.
A creature the game master designed gets a look the design model chose from the parts kit's lists; serving the page
claims one for each such creature met that has none (off the request: ``creature_portrait_authoring.request_portrait``),
and the page asks again while one is pending. A world's own creatures are not designed here. Only the look and its
status are served: never a number or a creature not met.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as sections
from app.apps.rpg.foundation.state.sections import MetaSection
from app.apps.rpg.genesis.worlds.creature_portrait_authoring import portrait_status, stored_look, wants_portrait

_LOGGER = logging.getLogger(__name__)
_ROUTE_SENTINEL = "_omnix_rpg_bestiary_routes_registered"


class RpgBestiaryPortrait(BaseModel):
    """One creature's designed look: ``ready`` with the look (looks.md: names from the art style's lists, which the
    parts kit draws), or ``pending`` while it is designed."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ready", "pending"]
    art_style: str
    look: dict[str, Any] | None = None


class RpgBestiaryPortraitsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    portraits: dict[str, RpgBestiaryPortrait]


def bestiary_portraits(session: Mapping[str, Any], *, request: bool = True) -> dict[str, dict[str, Any]]:
    """The designed looks of the designed creatures the hero has met, by definition id; with ``request``, a design is
    claimed for each that has none and may have one. A design stored as shapes before Q-286 is none."""
    from app.apps.rpg.genesis.worlds.creature_portrait_authoring import campaign_portraits, request_portrait
    from app.apps.rpg.genesis.worlds.map_atlas_source import campaign_map_inputs

    simulation = _d(sections.simulation_state_of(session))
    met = sorted(key for key, row in _d(_d(sections.ecology_of(simulation)).get("bestiary")).items()
                 if int(_d(row).get("met") or 0) > 0)
    creatures = _d(_d(sections.campaign_mechanics_of(simulation)).get("creatures"))
    designed = [key for key in met if _s(_d(creatures.get(key)).get("source")) == "game_master"]
    if not designed:
        return {}
    campaign_id = MetaSection.from_document(session).campaign_id
    rows = campaign_portraits(campaign_id)
    atlas, lore = campaign_map_inputs(session)
    art_style = _s(_d(atlas).get("art_style")) or "village"
    found: dict[str, dict[str, Any]] = {}
    for key in designed:
        row = rows.get(key)
        if request and wants_portrait(row):
            try:
                if request_portrait(campaign_id=campaign_id, definition_id=key, definition=_d(creatures.get(key)),
                                    art_style=art_style, genre=lore.genre if lore is not None else ""):
                    row = {"status": "pending", "waiting": True}
            except Exception:  # noqa: BLE001 - asking for a portrait never fails the page it was asked from
                _LOGGER.warning("rpg_creature_portrait_not_requested creature=%s", key, exc_info=True)
        status = portrait_status(row)
        look = stored_look(row) if status == "ready" else None
        if status == "pending" or look is not None:
            found[key] = {"status": status, "art_style": art_style, "look": look}
    return found


def register_rpg_bestiary_routes(router: APIRouter, state: object | None = None) -> None:
    if getattr(router, _ROUTE_SENTINEL, False):
        return
    setattr(router, _ROUTE_SENTINEL, True)

    @router.get("/api/rpg/sessions/{session_id}/bestiary/portraits", response_model=RpgBestiaryPortraitsResponse,
                tags=["rpg"])
    def rpg_bestiary_portraits(session_id: str) -> dict[str, Any]:
        from app.apps.rpg.session.service import load_session

        session = load_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found",
                                                         "session_id": session_id})
        try:
            portraits = bestiary_portraits(session)
        except Exception:  # noqa: BLE001 - portraits are a nicety: the page shows the creatures without them
            _LOGGER.warning("rpg_bestiary_portraits_unavailable session=%s", session_id, exc_info=True)
            portraits = {}
        return {"ok": True, "portraits": portraits}


__all__ = ["RpgBestiaryPortrait", "RpgBestiaryPortraitsResponse", "bestiary_portraits", "register_rpg_bestiary_routes"]
