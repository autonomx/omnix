"""The title screen (docs/rpg/design/opening-screen.md, 2.2). Neither route plays a turn, calls a model or changes a
campaign.

- ``GET /api/rpg/title``: whether the player is coming back, has only deleted campaigns or is new, with the cards of the
  campaigns last played. ``campaign_id`` names one the browser remembers; its card is answered only if it is active.
- ``GET /api/rpg/title/{campaign_id}/recap``: the end of the campaign's last telling.
"""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict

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


class RpgTitleResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    state: Literal["returning", "only_deleted", "first_visit"]
    cards: list[RpgTitleCard]
    remembered: RpgTitleCard | None


class RpgTitleRecapResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    campaign_id: str
    recap: str


def register_rpg_title_routes(router: APIRouter, state: Any) -> None:
    if getattr(router, _ROUTE_SENTINEL, False):
        return
    setattr(router, _ROUTE_SENTINEL, True)

    @router.get("/api/rpg/title", response_model=RpgTitleResponse, tags=["rpg"])
    def rpg_title(campaign_id: str = Query(default="", max_length=300)) -> dict[str, Any]:
        from app.apps.rpg.session.title.service import title_screen

        return title_screen(campaign_id)

    @router.get("/api/rpg/title/{campaign_id}/recap", response_model=RpgTitleRecapResponse, tags=["rpg"])
    def rpg_title_recap(campaign_id: str) -> dict[str, Any]:
        from app.apps.rpg.session.title.service import recap

        try:
            return {"ok": True, "campaign_id": campaign_id, "recap": recap(campaign_id)}
        except KeyError as error:
            raise HTTPException(status_code=404, detail="There is no such campaign.") from error


__all__ = ["register_rpg_title_routes"]
