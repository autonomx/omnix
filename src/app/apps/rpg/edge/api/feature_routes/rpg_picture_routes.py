"""Drawn or painted pictures (docs/rpg/design/looks.md, "Painted mode"; Q-284, Q-287 to Q-291).

- ``PUT /api/rpg/worlds/{world_id}/pictures``: the world's choice, drawn (the default) or painted.
- ``GET /api/rpg/worlds/{world_id}/campaign-images``: the World Forge's "Met in your campaigns", each target of what
  the world's campaigns' heroes have met, with how many wait to be painted.
- ``POST /api/rpg/worlds/{world_id}/campaign-images/generate``: paint those asked for, or every one waiting. Painting
  is the world's image jobs; it never runs from a turn.
- ``GET /api/rpg/worlds/{world_id}/map-paint``: the world's painted maps (docs/rpg/design/maps.md, "Painted maps";
  Q-300 to Q-303): a surface per kind of ground, a backdrop per world and region map, and the images ready.
- ``POST /api/rpg/worlds/{world_id}/map-paint/generate``: paint those asked for, or every surface waiting; a backdrop
  goes with its guide, the drawn map the browser uploaded as an image reference.
- ``GET /api/rpg/sessions/{session_id}/images``: what play shows instead of a drawing, by thing, in a painted world.
- ``GET /api/rpg/sessions/{session_id}/hero-picture``: the picture the player chose for their hero (looks.md, "A
  picture of the player's own"; Q-1127). ``POST .../drawing`` draws them anew, ``POST .../painting`` has them painted,
  and ``PUT`` shows a picture that was uploaded, the picture there is, or the drawing. None of them is a turn.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.genesis.worlds.campaign_images import (
    generate_campaign_images, read_campaign_image_targets, session_images, set_picture_mode,
)
from app.apps.rpg.genesis.worlds.map_paint import generate_map_paint, read_map_paint
from app.apps.rpg.session import hero_picture

_LOGGER = logging.getLogger(__name__)
_ROUTE_SENTINEL = "_omnix_rpg_picture_routes_registered"


class RpgPictureModeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["drawn", "painted"]


class RpgPictureModeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    world_id: str
    mode: Literal["drawn", "painted"]


class RpgCampaignImageTarget(BaseModel):
    """One thing a campaign's hero met, as a target to paint: ``entity_id`` is its key (``creature:{id}``,
    ``person:{id}``, ``item:{kind}:{material}``); the metadata names it and its campaign."""

    model_config = ConfigDict(extra="ignore")

    target_id: str
    campaign_id: str
    target_type: str
    entity_id: str
    role: str
    status: str
    review_state: str
    suggested_prompt: str
    active_asset_id: str | None = None
    latest_job_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    error: dict[str, Any] = Field(default_factory=dict)


class RpgCampaignRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str


class RpgCampaignImagesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    world_id: str
    mode: Literal["drawn", "painted"]
    waiting: int
    campaigns: list[RpgCampaignRef]
    targets: list[RpgCampaignImageTarget]


class RpgCampaignImagesGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_ids: list[str] = Field(default_factory=list)
    provider_id: str = ""


class RpgCampaignImageJob(BaseModel):
    model_config = ConfigDict(extra="ignore")

    job_id: str
    target_id: str
    status: str


class RpgCampaignImagesGenerateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    world_id: str
    jobs: list[RpgCampaignImageJob]


class RpgSessionImagesResponse(BaseModel):
    """In a painted world, each ready image's asset by thing (``creature:{id}``, ``person:{id}``,
    ``item:{kind}:{material}``) and the map paint (``surface:{style}:{name}``, ``backdrop:{map_id}:{terrain_key}``);
    in a drawn one, none."""

    model_config = ConfigDict(extra="forbid")

    ok: bool
    mode: Literal["drawn", "painted"]
    images: dict[str, str]


class RpgMapPaintTarget(BaseModel):
    """A surface (``target_type`` ``surface``, ``entity_id`` its key ``surface:{style}:{name}``) or a backdrop
    (``backdrop``, ``entity_id`` its map); the metadata names it, its key and the size it is painted at."""

    model_config = ConfigDict(extra="ignore")

    target_id: str
    target_type: Literal["surface", "backdrop"]
    entity_id: str
    role: str
    status: str
    review_state: str
    suggested_prompt: str
    active_asset_id: str | None = None
    latest_job_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    error: dict[str, Any] = Field(default_factory=dict)


class RpgMapPaintResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    world_id: str
    mode: Literal["drawn", "painted"]
    art_style: str
    waiting: int
    targets: list[RpgMapPaintTarget]
    images: dict[str, str]


class RpgMapPaintGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_ids: list[str] = Field(default_factory=list)
    # A backdrop's guide: the image reference asset of its drawn map, by target id.
    guides: dict[str, str] = Field(default_factory=dict)
    provider_id: str = ""


class RpgHeroPictureResponse(BaseModel):
    """``shown``: the player's choice, "" while they have made none. ``picture``: the picture there is (an asset), shown
    or not. ``face``: what another drawing changes of the hero's look. ``state``: where a painting stands, and
    ``reason`` why it failed. Without ``can_change`` the campaign has no world to keep a picture beside."""

    model_config = ConfigDict(extra="forbid")

    ok: bool
    state: Literal["none", "queued", "painting", "ready", "failed"]
    shown: Literal["", "drawing", "picture"]
    picture: str
    face: dict[str, str]
    can_change: bool
    can_paint: bool
    reason: str


class RpgHeroDrawingRequest(BaseModel):
    """``first``: the drawing the hero came with, in place of another one."""

    model_config = ConfigDict(extra="forbid")

    first: bool = False


class RpgHeroPictureRequest(BaseModel):
    """What to show, "" for what the world shows. ``asset_id``: a picture of the player's own, uploaded as an image
    reference."""

    model_config = ConfigDict(extra="forbid")

    show: Literal["", "drawing", "picture"]
    asset_id: str = Field(default="", max_length=300)


_HERO_REFUSED = {
    "no_world": "This campaign has no world to keep a picture in.",
    "no_hero": "This campaign has no hero yet.",
    "cannot_paint": "Your hero can't be painted here.",
    "no_picture": "There is no picture of your hero yet.",
    "not_a_picture": "That picture can't be used. Upload it again.",
}


def _hero_picture(call: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        return {"ok": True, **call()}
    except hero_picture.HeroPictureRefused as refused:
        raise HTTPException(status_code=409, detail={"code": refused.reason,
                                                     "message": _HERO_REFUSED[refused.reason]}) from refused


def _campaign(session_id: str) -> Mapping[str, Any]:
    from app.apps.rpg.session.service import load_session

    session = load_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found",
                                                     "session_id": session_id})
    return session


def _domain_error(exc: Exception) -> HTTPException:
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail={"ok": False, "error": str(exc).strip("'")})
    if isinstance(exc, ValueError):
        return HTTPException(status_code=409, detail={"ok": False, "error": str(exc)})
    raise exc


def register_rpg_picture_routes(router: APIRouter, state: object | None = None) -> None:
    if getattr(router, _ROUTE_SENTINEL, False):
        return
    setattr(router, _ROUTE_SENTINEL, True)

    @router.put("/api/rpg/worlds/{world_id}/pictures", response_model=RpgPictureModeResponse, tags=["rpg-world"])
    def rpg_world_pictures(world_id: str, request_body: RpgPictureModeRequest) -> dict[str, Any]:
        try:
            return set_picture_mode(world_id, request_body.mode)
        except (KeyError, ValueError) as exc:
            raise _domain_error(exc) from exc

    @router.get("/api/rpg/worlds/{world_id}/campaign-images", response_model=RpgCampaignImagesResponse,
                tags=["rpg-world"])
    def rpg_world_campaign_images(world_id: str) -> dict[str, Any]:
        from app.apps.rpg.session.service import load_session

        try:
            return read_campaign_image_targets(world_id, documents=load_session)
        except (KeyError, ValueError) as exc:
            raise _domain_error(exc) from exc

    @router.post("/api/rpg/worlds/{world_id}/campaign-images/generate",
                 response_model=RpgCampaignImagesGenerateResponse, tags=["rpg-world"])
    def rpg_world_campaign_images_generate(world_id: str,
                                           request_body: RpgCampaignImagesGenerateRequest) -> dict[str, Any]:
        from app.apps.rpg.session.service import load_session

        try:
            return generate_campaign_images(world_id, documents=load_session,
                                            target_ids=[value for value in request_body.target_ids if value.strip()],
                                            provider_id=request_body.provider_id)
        except (KeyError, ValueError) as exc:
            raise _domain_error(exc) from exc

    @router.get("/api/rpg/worlds/{world_id}/map-paint", response_model=RpgMapPaintResponse, tags=["rpg-world"])
    def rpg_world_map_paint(world_id: str) -> dict[str, Any]:
        try:
            return read_map_paint(world_id)
        except (KeyError, ValueError) as exc:
            raise _domain_error(exc) from exc

    @router.post("/api/rpg/worlds/{world_id}/map-paint/generate", response_model=RpgCampaignImagesGenerateResponse,
                 tags=["rpg-world"])
    def rpg_world_map_paint_generate(world_id: str, request_body: RpgMapPaintGenerateRequest) -> dict[str, Any]:
        try:
            return generate_map_paint(world_id, target_ids=[value for value in request_body.target_ids if value.strip()],
                                      guides=request_body.guides, provider_id=request_body.provider_id)
        except (KeyError, ValueError) as exc:
            raise _domain_error(exc) from exc

    @router.get("/api/rpg/sessions/{session_id}/images", response_model=RpgSessionImagesResponse, tags=["rpg"])
    def rpg_session_images(session_id: str) -> dict[str, Any]:
        session = _campaign(session_id)
        try:
            shown = session_images(session)
        except Exception:  # noqa: BLE001 - pictures are a nicety: play shows the drawings without them
            _LOGGER.warning("rpg_session_images_unavailable session=%s", session_id, exc_info=True)
            shown = {"mode": "drawn", "images": {}}
        return {"ok": True, **shown}

    @router.get("/api/rpg/sessions/{session_id}/hero-picture", response_model=RpgHeroPictureResponse, tags=["rpg"])
    def rpg_hero_picture(session_id: str) -> dict[str, Any]:
        return _hero_picture(lambda: hero_picture.hero_picture(session_id))

    @router.put("/api/rpg/sessions/{session_id}/hero-picture", response_model=RpgHeroPictureResponse, tags=["rpg"])
    def rpg_show_hero_picture(session_id: str, request_body: RpgHeroPictureRequest) -> dict[str, Any]:
        if request_body.show == "picture" and request_body.asset_id:
            return _hero_picture(lambda: hero_picture.use_uploaded(session_id, request_body.asset_id))
        return _hero_picture(lambda: hero_picture.show(session_id, request_body.show))

    @router.post("/api/rpg/sessions/{session_id}/hero-picture/drawing", response_model=RpgHeroPictureResponse,
                 tags=["rpg"])
    def rpg_draw_hero(session_id: str, request_body: RpgHeroDrawingRequest) -> dict[str, Any]:
        campaign = _campaign(session_id)
        return _hero_picture(lambda: hero_picture.another_drawing(campaign, first=request_body.first))

    @router.post("/api/rpg/sessions/{session_id}/hero-picture/painting", response_model=RpgHeroPictureResponse,
                 tags=["rpg"])
    def rpg_paint_hero(session_id: str) -> dict[str, Any]:
        campaign = _campaign(session_id)
        return _hero_picture(lambda: hero_picture.paint(campaign))


__all__ = ["register_rpg_picture_routes"]
