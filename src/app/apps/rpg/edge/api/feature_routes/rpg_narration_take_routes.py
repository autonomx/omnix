"""Another take of the latest turn's narration (takes-inspector-pacing-settings.md, part 1).

A take is asked for with ``POST`` and followed on its own stream, the turn's having ended; ``GET`` lists the turn's
tellings for the chooser, and ``PUT`` picks the one the turn shows. ``turn_id`` is the turn's interaction id.
"""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.edge.api.web_contracts import documented
from app.apps.rpg.edge.api.web_contracts_narration_takes import RpgNarrationTakeAskedResponse, RpgNarrationTakesResponse

_ROUTE_SENTINEL = "_omnix_rpg_narration_take_routes_registered"
_TAKES = "/api/rpg/sessions/{session_id}/turns/{turn_id}/takes"


class RpgNarrationTakeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    style: Literal["brief", "vivid", "immersive"] | None = None  # the turn's own when left out


class RpgNarrationChoiceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    take: int = Field(ge=1, le=5)


def _refused(session_id: str, refused: Any) -> HTTPException:
    return HTTPException(status_code=409, detail={"ok": False, "error": f"rpg_take_{refused.code}",
                                                  "session_id": session_id, "message": str(refused)})


def register_rpg_narration_take_routes(router: APIRouter, state) -> None:
    if getattr(state, _ROUTE_SENTINEL, False):
        return
    setattr(state, _ROUTE_SENTINEL, True)

    @router.get(_TAKES, tags=["rpg-session"], responses=documented(RpgNarrationTakesResponse))
    def rpg_narration_takes(session_id: str, turn_id: str) -> dict[str, Any]:
        from app.apps.rpg.session.narration_takes import takes_of

        return {"ok": True, "session_id": session_id, **takes_of(session_id, turn_id)}

    @router.post(_TAKES, tags=["rpg-session"], responses=documented(RpgNarrationTakeAskedResponse))
    def rpg_ask_for_narration_take(session_id: str, turn_id: str,
                                   request_body: RpgNarrationTakeBody) -> dict[str, Any]:
        """Tell the turn again in other words: the number reserved, and the stream its words come on."""
        from app.apps.rpg.session.narration_takes import TakeRefused, ask_for_take
        from app.apps.rpg.session.turn_budget import TurnBudgetExceeded

        try:
            asked = ask_for_take(session_id, turn_id, style=request_body.style or "")
        except TakeRefused as exc:
            raise _refused(session_id, exc) from exc
        except TurnBudgetExceeded as exc:
            raise HTTPException(status_code=429, headers={"Retry-After": str(exc.retry_after_seconds)}, detail={
                "ok": False, "error": "rpg_turn_budget_exceeded", "session_id": session_id, "message": str(exc),
                "limit": exc.limit, "retry_after_seconds": exc.retry_after_seconds}) from exc
        return {"ok": True, "session_id": session_id, **asked}

    @router.put(f"{_TAKES}/choice", tags=["rpg-session"], responses=documented(RpgNarrationTakesResponse))
    def rpg_choose_narration_take(session_id: str, turn_id: str,
                                  request_body: RpgNarrationChoiceBody) -> dict[str, Any]:
        """The telling the turn shows from now on, on the play screen and in the story so far; fixed by the next turn."""
        from app.apps.rpg.session.narration_takes import TakeRefused, choose_take

        try:
            return {"ok": True, "session_id": session_id, **choose_take(session_id, turn_id, request_body.take)}
        except TakeRefused as exc:
            raise _refused(session_id, exc) from exc


__all__ = ["register_rpg_narration_take_routes"]
