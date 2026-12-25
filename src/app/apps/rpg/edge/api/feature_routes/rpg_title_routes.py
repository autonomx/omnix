"""The title screen (docs/rpg/design/opening-screen.md, 2.2 and 2.3). No route here plays a turn or calls a model, and
only the quick start makes a campaign.

- ``GET /api/rpg/title``: whether the player is coming back, has only deleted campaigns or is new, with the cards of the
  campaigns last played. ``campaign_id`` names one the browser remembers; its card is answered only if it is active.
- ``GET /api/rpg/title/{campaign_id}/recap``: the end of the campaign's last telling.
- ``GET /api/rpg/title/campaigns``: *All campaigns*, twelve at a time, searched by title, hero and place; the active
  ones or, with ``deleted``, those that can be brought back.
- ``POST /api/rpg/sessions/{session_id}/restore``: a deleted campaign is brought back, as it was last played.
- ``POST /api/rpg/quick-start``: a campaign in the starter world with one of its ready-made heroes. The same
  ``request_id`` always answers with the same campaign.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

_ROUTE_SENTINEL = "_omnix_rpg_title_routes_registered"


class RpgTitleFigure(BaseModel):
    """The hero or a companion: a name and a look (looks.md) the web's parts kit draws."""

    model_config = ConfigDict(extra="forbid")

    name: str
    look: dict[str, Any]


class RpgScene(BaseModel):
    """Four words from closed lists (opening-screen.md, 2.4); the web has a fallback for one it can't draw."""

    model_config = ConfigDict(extra="forbid")

    ground: str
    light: Literal["dawn", "day", "dusk", "night", "lamplight"]
    sky: str
    season: str


class RpgTitleCard(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    title: str
    last_played: str
    turns: int
    level: int
    readable: bool
    style: str
    hero: RpgTitleFigure | None
    companions: list[RpgTitleFigure]
    place_id: str
    place: str
    day: int | None
    part_of_day: str
    scene: RpgScene
    days_left: int | None = None


class RpgReadyHero(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    what: str
    sentence: str
    look: dict[str, Any]


class RpgQuickStartPage(BaseModel):
    """The starter world's name and art style, the scene behind its heroes and the heroes."""

    model_config = ConfigDict(extra="forbid")

    world: str
    style: str
    scene: RpgScene
    heroes: list[RpgReadyHero]


class RpgQuickStartGameplay(BaseModel):
    """The player's saved defaults for pace and danger, as a new game takes them."""

    model_config = ConfigDict(extra="forbid")

    difficulty: Literal["story", "normal", "harsh"] = "normal"
    world_activity: Literal["quiet", "standard", "living_world"] = "standard"
    economy_pressure: Literal["relaxed", "normal", "strict"] = "normal"
    combat_lethality: Literal["safe", "normal", "deadly"] = "normal"
    companions_enabled: bool = True
    permadeath: bool = False


class RpgQuickStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hero_id: str = Field(min_length=1, max_length=200)
    request_id: str = Field(min_length=8, max_length=100)
    gameplay: RpgQuickStartGameplay = Field(default_factory=RpgQuickStartGameplay)
    features: dict[str, bool] = Field(default_factory=dict)


class RpgQuickStartResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    card: RpgTitleCard


class RpgRestoreResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    card: RpgTitleCard


class RpgTitleResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    state: Literal["returning", "only_deleted", "first_visit"]
    quick_start: RpgQuickStartPage
    cards: list[RpgTitleCard]
    remembered: RpgTitleCard | None


class RpgTitleCampaignsResponse(BaseModel):
    """``total``: how many there are, whatever was searched for. ``next``: what ``after`` is for the next page."""

    model_config = ConfigDict(extra="forbid")

    ok: bool
    total: int
    next: str
    cards: list[RpgTitleCard]


class RpgTitleRecapResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    campaign_id: str
    recap: str


_REFUSED: Mapping[str, tuple[int, str]] = {
    "unknown_hero": (404, "There is no such hero."),
    "deleted": (410, "You have deleted this campaign since. Begin again for a new one."),
    "failed": (500, "The story couldn't be started. Nothing was kept of it."),
}


def register_rpg_title_routes(router: APIRouter, state: Any) -> None:
    if getattr(router, _ROUTE_SENTINEL, False):
        return
    setattr(router, _ROUTE_SENTINEL, True)

    @router.get("/api/rpg/title", response_model=RpgTitleResponse, tags=["rpg"])
    def rpg_title(campaign_id: str = Query(default="", max_length=300)) -> dict[str, Any]:
        from app.apps.rpg.session.title.service import title_screen

        return title_screen(campaign_id)

    @router.get("/api/rpg/title/campaigns", response_model=RpgTitleCampaignsResponse, tags=["rpg"])
    def rpg_title_campaigns(deleted: bool = False, search: str = Query(default="", max_length=200),
                            after: str = Query(default="", max_length=400)) -> dict[str, Any]:
        from app.apps.rpg.session.title.service import campaigns

        try:
            return campaigns(deleted=deleted, search=search, after=after)
        except ValueError as error:
            raise HTTPException(status_code=422, detail="There is no such page of campaigns.") from error

    @router.post("/api/rpg/sessions/{session_id}/restore", response_model=RpgRestoreResponse, tags=["rpg-session"])
    def rpg_restore_session(session_id: str) -> dict[str, Any]:
        from app.apps.rpg.session.service import restore_session
        from app.apps.rpg.session.title.service import campaign_card

        if not restore_session(session_id)["ok"]:
            detail = {"code": "session_not_found", "message": "This campaign is gone for good. It was deleted too long ago."}
            raise HTTPException(status_code=404, detail=detail)
        return {"ok": True, "card": campaign_card(session_id)}

    @router.get("/api/rpg/title/{campaign_id}/recap", response_model=RpgTitleRecapResponse, tags=["rpg"])
    def rpg_title_recap(campaign_id: str) -> dict[str, Any]:
        from app.apps.rpg.session.title.service import recap

        try:
            return {"ok": True, "campaign_id": campaign_id, "recap": recap(campaign_id)}
        except KeyError as error:
            raise HTTPException(status_code=404, detail="There is no such campaign.") from error

    @router.post("/api/rpg/quick-start", response_model=RpgQuickStartResponse, tags=["rpg"])
    def rpg_quick_start(request: RpgQuickStartRequest) -> dict[str, Any]:
        from app.apps.rpg.session.persistence.turn_order import TurnInProgress
        from app.apps.rpg.session.title.quick_start import QuickStartRefused, quick_start
        from app.apps.rpg.session.title.service import campaign_card

        try:
            campaign_id = quick_start(request.hero_id, request.request_id, gameplay=request.gameplay.model_dump(),
                                      features=request.features)
        except QuickStartRefused as refused:
            status, words = _REFUSED[refused.reason]
            detail = {"code": f"quick_start_{refused.reason}", "message": words}
            raise HTTPException(status_code=status, detail=detail) from refused
        except TurnInProgress as busy:  # the same request, still being answered
            detail = {"code": "quick_start_running", "message": "The story is still being prepared."}
            raise HTTPException(status_code=503, detail=detail) from busy
        return {"ok": True, "card": campaign_card(campaign_id)}


__all__ = ["register_rpg_title_routes"]
