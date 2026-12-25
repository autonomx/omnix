"""The menu "Ask for a game" (docs/rpg/design/leisure.md, section 5): read when it is opened. Whatever can be done from
it is a card the server made for this turn; the browser sends it back unchanged."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

_ROUTE_SENTINEL = "_omnix_rpg_games_routes_registered"


class _Part(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RpgGameStake(_Part):
    """One stake a game can be played for: the command its log keeps and the card."""

    label: str
    command: str
    card: dict[str, Any]


class RpgGameHere(_Part):
    game_id: str
    name: str
    kind: str
    lead: int  # on the hero's die, with its reasons
    lead_why: str
    stakes: list[RpgGameStake]
    cheats: list[RpgGameStake]  # the same for coin, cheating; none where it can't be tried now


class RpgGamePerson(_Part):
    """Somebody here: ``why_not`` they don't sit down now, or ""; the most they can be played for, "" for no coin."""

    npc_id: str
    name: str
    why_not: str
    most: str
    most_why: str
    games: list[RpgGameHere]


class RpgGamesResponse(_Part):
    ok: bool
    people: list[RpgGamePerson]


def register_rpg_games_routes(router: APIRouter, state: object | None = None) -> None:
    if getattr(router, _ROUTE_SENTINEL, False):
        return
    setattr(router, _ROUTE_SENTINEL, True)

    @router.get("/api/rpg/sessions/{session_id}/games", response_model=RpgGamesResponse, tags=["rpg-session"])
    def rpg_games(session_id: str) -> dict[str, Any]:
        from app.apps.rpg.edge.api.payloads.games_view import games_view
        from app.apps.rpg.session.service import load_session

        session = load_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found",
                                                         "session_id": session_id})
        return {"ok": True, **games_view(session)}


__all__ = ["RpgGamesResponse", "register_rpg_games_routes"]
