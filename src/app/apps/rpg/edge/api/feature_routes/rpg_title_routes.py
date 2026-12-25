"""The title screen (docs/rpg/design/opening-screen.md, 2.2 to 2.6). No route here plays a turn, and only the quick
start makes a campaign.

- ``GET /api/rpg/title``: whether the player is coming back, has only deleted campaigns or is new, with the cards of the
  campaigns last played. ``campaign_id`` names one the browser remembers; its card is answered only if it is active.
- ``GET /api/rpg/title/{campaign_id}/recap``: the end of the campaign's last telling.
- ``GET /api/rpg/title/campaigns``: *All campaigns*, twelve at a time, searched by title, hero and place; the active
  ones or, with ``deleted``, those that can be brought back.
- ``POST /api/rpg/sessions/{session_id}/restore``: a deleted campaign is brought back, as it was last played.
- ``POST /api/rpg/quick-start``: a campaign in the starter world with one of its ready-made heroes. The same
  ``request_id`` always answers with the same campaign. ``world_id`` and ``scenario_id`` name another opening.
- ``GET /api/rpg/title/worlds`` and ``GET /api/rpg/title/worlds/{world_id}/openings``: what *New campaign* asks. Looking
  installs nothing; ``POST /api/rpg/title/worlds/{world_id}/ready`` installs the starter world for a hero of one's own,
  and names the opening's scenario in this workspace.
- ``GET /api/rpg/title/{campaign_id}/scenery``: the pieces the place behind the story is drawn with (2.4).
- ``GET`` and ``POST /api/rpg/worlds/{world_id}/scenery``: what World Forge shows of a world's choice, and *Choose again*,
  the only route here that has a model asked (off the request).
- ``GET``, ``POST`` and ``DELETE /api/rpg/title/{campaign_id}/picture``: the painting of one of a campaign's scenes, named
  by its key. Only ``POST``, the player's press, makes a job (2.6); nothing here asks the image service.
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
    """``picture``: the asset of the scene's painting, "" while it is only drawn. ``can_paint``: whether one can be asked
    for. ``painting``: one waits or is being painted. ``scenery``: the pieces its world has chosen, by part; none for the
    ground's own drawing."""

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
    scenery: dict[str, str] = Field(default_factory=dict)
    days_left: int | None = None
    picture: str = ""
    can_paint: bool = False
    painting: bool = False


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
    scenery: dict[str, str]
    heroes: list[RpgReadyHero]


class RpgWorldChoice(BaseModel):
    """A world to begin in. ``state``: ``adopt`` for one made in another Omnix and not yet adopted, ``prepare`` for one
    without a published opening. ``picture``: the asset of its painted cover, "" when its cover is drawn."""

    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    line: str
    genre: str
    style: str
    state: Literal["ready", "adopt", "prepare"]
    scene: RpgScene
    scenery: dict[str, str]
    picture: str


class RpgOpeningChoice(BaseModel):
    """``under_way``: a story already begun, with its hero, party and journal."""

    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    description: str
    place: str
    level: int
    recommended: bool
    under_way: bool
    heroes: list[RpgReadyHero]


class RpgWorldChoicesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    worlds: list[RpgWorldChoice]


class RpgOpeningChoicesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    world: RpgWorldChoice
    openings: list[RpgOpeningChoice]


class RpgOpeningReadyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_id: str = Field(min_length=1, max_length=300)


class RpgOpeningReadyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    scenario_id: str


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
    world_id: str = Field(default="", max_length=300)
    scenario_id: str = Field(default="", max_length=300)
    gameplay: RpgQuickStartGameplay = Field(default_factory=RpgQuickStartGameplay)
    features: dict[str, bool] = Field(default_factory=dict)
    seed: int | None = Field(default=None, ge=0, le=(2**64) - 1)
    main_story_premise: str = Field(default="", max_length=1000)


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


class RpgScenePicture(BaseModel):
    """The painting of the scene ``key`` names: where it stands, the picture shown meanwhile and why the last failed."""

    model_config = ConfigDict(extra="forbid")

    ok: bool
    key: str
    state: Literal["none", "queued", "painting", "ready", "failed"]
    picture: str
    can_paint: bool
    reason: str


class RpgPlaceScenery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    scenery: dict[str, str]


class RpgWorldScenery(BaseModel):
    """The pieces a world's scenes are drawn with, by ground and for special places. ``failed``: the last try did; what
    was chosen before it, if anything, is still in use."""

    model_config = ConfigDict(extra="forbid")

    ok: bool
    state: Literal["none", "choosing", "ready", "failed"]
    failed: bool
    grounds: dict[str, dict[str, str]]
    places: dict[str, dict[str, str]]


class RpgScenePictureRequest(BaseModel):
    """``guide_asset_id``: the scene's drawing, uploaded as an image reference; ``key``: the scene it was drawn from."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=400)
    guide_asset_id: str = Field(min_length=1, max_length=300)


_NOT_PAINTED: Mapping[str, str] = {
    "scene_changed": "The story has moved on since this scene was drawn.",
    "cannot_paint": "This campaign's scenes can't be painted here.",
}
_REFUSED: Mapping[str, tuple[int, str]] = {
    "unknown_hero": (404, "There is no such hero."),
    "unknown_opening": (404, "This opening isn't there any more."),
    "not_adopted": (409, "This world was made in another Omnix. Look through it and adopt it first."),
    "deleted": (410, "You have deleted this campaign since. Begin again for a new one."),
    "failed": (500, "The story couldn't be started. Nothing was kept of it."),
}


_NOT_CHOSEN: Mapping[str, tuple[int, str]] = {
    "no_model": (503, "No model is set up for World Forge."),
    "being_chosen": (409, "The scenery is being chosen already."),
}


def _scenery_call(call: Any) -> dict[str, Any]:
    from app.apps.rpg.genesis.worlds.map_atlas_authoring import AtlasWorldNotFound
    from app.apps.rpg.genesis.worlds.scenery_authoring import SceneryRefused

    try:
        return {"ok": True, **call()}
    except AtlasWorldNotFound as error:
        raise HTTPException(status_code=404, detail="There is no such world.") from error
    except SceneryRefused as refused:
        status, words = _NOT_CHOSEN[str(refused)]
        raise HTTPException(status_code=status, detail=words) from refused
    except ValueError as error:  # archived, or never published
        raise HTTPException(status_code=409, detail="This world has nothing to choose scenery for yet.") from error


def _not_painted(refused: Any) -> HTTPException:
    return HTTPException(status_code=409, detail={"code": refused.reason, "message": _NOT_PAINTED[refused.reason]})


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

    @router.get("/api/rpg/title/worlds", response_model=RpgWorldChoicesResponse, tags=["rpg"])
    def rpg_title_worlds() -> dict[str, Any]:
        from app.apps.rpg.genesis.worlds.new_campaign_choices import world_choices

        return {"ok": True, "worlds": world_choices()}

    @router.get("/api/rpg/title/worlds/{world_id}/openings", response_model=RpgOpeningChoicesResponse, tags=["rpg"])
    def rpg_title_openings(world_id: str) -> dict[str, Any]:
        from app.apps.rpg.genesis.worlds.new_campaign_choices import OpeningNotFound, opening_choices

        try:
            return {"ok": True, **opening_choices(world_id)}
        except OpeningNotFound as error:
            raise HTTPException(status_code=404, detail="There is no such world.") from error

    @router.post("/api/rpg/title/worlds/{world_id}/ready", response_model=RpgOpeningReadyResponse, tags=["rpg"])
    def rpg_title_opening_ready(world_id: str, request: RpgOpeningReadyRequest) -> dict[str, Any]:
        from app.apps.rpg.genesis.worlds.new_campaign_choices import OpeningNotFound, ready_opening

        try:
            return {"ok": True, "scenario_id": ready_opening(world_id, request.scenario_id)}
        except OpeningNotFound as error:
            raise HTTPException(status_code=404, detail=_REFUSED["unknown_opening"][1]) from error
        except ValueError as error:
            raise HTTPException(status_code=409, detail=_REFUSED["not_adopted"][1]) from error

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

    @router.get("/api/rpg/title/{campaign_id}/scenery", response_model=RpgPlaceScenery, tags=["rpg"])
    def rpg_place_scenery(campaign_id: str, ground: str = Query(min_length=1, max_length=40),
                          place_id: str = Query(default="", max_length=300)) -> dict[str, Any]:
        from app.apps.rpg.genesis.worlds.world_scenery import place_scenery

        return {"ok": True, "scenery": place_scenery(campaign_id, ground, place_id)}

    @router.get("/api/rpg/worlds/{world_id}/scenery", response_model=RpgWorldScenery, tags=["rpg-world"])
    def rpg_world_scenery(world_id: str) -> dict[str, Any]:
        from app.apps.rpg.genesis.worlds.scenery_authoring import world_scenery_state

        return _scenery_call(lambda: world_scenery_state(world_id))

    @router.post("/api/rpg/worlds/{world_id}/scenery", response_model=RpgWorldScenery, tags=["rpg-world"])
    def rpg_choose_world_scenery(world_id: str) -> dict[str, Any]:
        from app.apps.rpg.genesis.worlds.scenery_authoring import choose_world_scenery_again

        return _scenery_call(lambda: choose_world_scenery_again(world_id))

    @router.get("/api/rpg/title/{campaign_id}/picture", response_model=RpgScenePicture, tags=["rpg"])
    def rpg_scene_picture(campaign_id: str, key: str = Query(min_length=1, max_length=400)) -> dict[str, Any]:
        from app.apps.rpg.session.title.pictures import picture

        return {"ok": True, **picture(campaign_id, key)}

    @router.post("/api/rpg/title/{campaign_id}/picture", response_model=RpgScenePicture, tags=["rpg"])
    def rpg_paint_scene(campaign_id: str, request: RpgScenePictureRequest) -> dict[str, Any]:
        from app.apps.rpg.session.title.pictures import PaintingRefused, paint

        try:
            return {"ok": True, **paint(campaign_id, request.key, request.guide_asset_id)}
        except KeyError as error:
            raise HTTPException(status_code=404, detail="There is no such campaign.") from error
        except PaintingRefused as refused:
            raise _not_painted(refused) from refused

    @router.delete("/api/rpg/title/{campaign_id}/picture", response_model=RpgScenePicture, tags=["rpg"])
    def rpg_remove_scene_picture(campaign_id: str, key: str = Query(min_length=1, max_length=400),
                                 waiting_only: bool = False) -> dict[str, Any]:
        from app.apps.rpg.session.title.pictures import PaintingRefused, remove

        try:
            return {"ok": True, **remove(campaign_id, key, waiting_only=waiting_only)}
        except PaintingRefused as refused:
            raise _not_painted(refused) from refused

    @router.post("/api/rpg/quick-start", response_model=RpgQuickStartResponse, tags=["rpg"])
    def rpg_quick_start(request: RpgQuickStartRequest) -> dict[str, Any]:
        from app.apps.rpg.session.persistence.turn_order import TurnInProgress
        from app.apps.rpg.session.title.quick_start import QuickStartRefused, quick_start
        from app.apps.rpg.session.title.service import campaign_card

        choices = {key: value for key, value in (
            ("seed", request.seed), ("main_story_premise", request.main_story_premise.strip())) if value not in (None, "")}
        try:
            campaign_id = quick_start(request.hero_id, request.request_id, world_id=request.world_id,
                                      scenario_id=request.scenario_id, gameplay=request.gameplay.model_dump(),
                                      features=request.features, choices=choices)
        except QuickStartRefused as refused:
            status, words = _REFUSED[refused.reason]
            detail = {"code": f"quick_start_{refused.reason}", "message": words}
            raise HTTPException(status_code=status, detail=detail) from refused
        except TurnInProgress as busy:  # the same request, still being answered
            detail = {"code": "quick_start_running", "message": "The story is still being prepared."}
            raise HTTPException(status_code=503, detail=detail) from busy
        return {"ok": True, "card": campaign_card(campaign_id)}


__all__ = ["register_rpg_title_routes"]
