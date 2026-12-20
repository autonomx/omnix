"""Chatter's routes (docs/rpg/design/npc-chatter.md, 10): the browser's clock asks for a conversation with ``POST``,
asks ``/now`` before each line whether it may still be shown, says ``/stop`` when it no longer wants the one being
written, and reads the rest with ``GET``. None of them is a turn,
and none changes the campaign."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException

from app.apps.rpg.edge.api.web_contracts import documented
from app.apps.rpg.edge.api.web_contracts_chatter import (
    RpgChatterNowResponse,
    RpgChatterResponse,
    RpgChatterStopResponse,
    RpgChatterViewResponse,
)

_ROUTE_SENTINEL = "_omnix_rpg_chatter_routes_registered"
_CHATTER = "/api/rpg/sessions/{session_id}/chatter"


def _answer(read: Callable[[str], dict[str, Any]], session_id: str) -> dict[str, Any]:
    from app.apps.rpg.session.chatter import NoSuchCampaign

    try:
        return {"ok": True, **read(session_id)}
    except NoSuchCampaign as exc:
        raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found",
                                                     "session_id": session_id}) from exc


def register_rpg_chatter_routes(router: APIRouter, state) -> None:
    if getattr(state, _ROUTE_SENTINEL, False):
        return
    setattr(state, _ROUTE_SENTINEL, True)

    @router.post(_CHATTER, tags=["rpg-session"], responses=documented(RpgChatterResponse))
    def rpg_chatter(session_id: str) -> dict[str, Any]:
        """One conversation between two people near the hero, or why there is none."""
        from app.apps.rpg.session.chatter import make_conversation

        return _answer(make_conversation, session_id)

    @router.post(f"{_CHATTER}/stop", tags=["rpg-session"], responses=documented(RpgChatterStopResponse))
    def rpg_chatter_stop(session_id: str) -> dict[str, Any]:
        """The browser gave up on the one being written (a call, a voice, the page left): the model stops too."""
        from app.apps.rpg.session.chatter import stop_conversation

        return _answer(stop_conversation, session_id)

    @router.get(f"{_CHATTER}/now", tags=["rpg-session"], responses=documented(RpgChatterNowResponse))
    def rpg_chatter_now(session_id: str) -> dict[str, Any]:
        """Whether a conversation may still be shown: nothing came first, and the revision is the one it was for."""
        from app.apps.rpg.session.chatter import chatter_now

        return _answer(chatter_now, session_id)

    @router.get(_CHATTER, tags=["rpg-session"], responses=documented(RpgChatterViewResponse))
    def rpg_chatter_view(session_id: str) -> dict[str, Any]:
        """The last conversations here, what the last hour used, a guest's ceiling, a pause and the model."""
        from app.apps.rpg.session.chatter import chatter_view

        return _answer(chatter_view, session_id)


__all__ = ["register_rpg_chatter_routes"]
