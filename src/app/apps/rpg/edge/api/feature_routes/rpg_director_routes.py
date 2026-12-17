"""Director quests (docs/rpg/design/director-quests.md): a player writes their own quest in a campaign, an author
writes a world's own stories in World Forge.

A draft is written by a job (``session/jobs/director_job.py``); these routes start, show, regenerate, undo and
discard drafts. A player's accepted draft becomes a ``director_quest`` proposal the next turn folds; an author's is
saved into the world (``genesis/worlds/author_stories.py``) and reaches campaigns created after it (Q-35).
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

_ROUTE_SENTINEL = "_omnix_rpg_director_routes_registered"
_NOT_FOUND = frozenset({"campaign_not_found", "world_not_found", "director_draft_not_found"})


class RpgDirectorDraftBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    brief: str = Field(min_length=1, max_length=4000)
    options: dict[str, Any] = Field(default_factory=dict)


class RpgDirectorRegenerateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = Field(default="", max_length=300)
    options: dict[str, Any] | None = None


class RpgDirectorEditBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    edits: list[dict[str, Any]] = Field(min_length=1, max_length=200)


class RpgDirectorDraftResponse(BaseModel):
    """A draft's id and where it stands after a request."""

    model_config = ConfigDict(extra="allow")

    ok: bool
    draft_id: str
    status: str


class RpgDirectorCampaignResponse(BaseModel):
    """A campaign's drafts as the player sees them, the open director quests' whole stories, and the sizes."""

    model_config = ConfigDict(extra="allow")

    ok: bool
    session_id: str
    drafts: list[dict[str, Any]] = []
    stories: dict[str, Any] = {}
    sizes: dict[str, Any] = {}


class RpgWorldMainStoryBody(BaseModel):
    """An author's main story (main-story.md): checked against the world's latest revision when saved."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    premise: str = Field(min_length=1, max_length=600)
    question: str = Field(min_length=1, max_length=300)
    force: dict[str, Any]
    opening: list[str] = Field(default_factory=list, max_length=10)
    epic_facts: list[str] = Field(default_factory=list, max_length=10)
    tone: str = Field(default="", max_length=200)


class RpgWorldMainStoryResponse(BaseModel):
    """World Forge's main story: as saved, whether it still fits the latest revision, and what the form may name."""

    model_config = ConfigDict(extra="allow")

    ok: bool
    world_id: str
    published: bool = False
    main_story: dict[str, Any] | None = None
    problem: str = ""
    choices: dict[str, Any] = {}
    # A story World Forge drafted from the lore for the author to accept or edit (Q-98): unsaved; why none fits.
    proposal: dict[str, Any] | None = None
    refused: str = ""


class RpgHeroFamilyProposalRequest(BaseModel):
    """The player's own words about their hero, read for kin (family.md, section 9)."""

    words: str = Field(default="", max_length=4000)


class RpgHeroFamilyProposalResponse(BaseModel):
    """A family the model proposed and code could make whole, for the wizard to show; None with why."""

    ok: bool
    family: dict[str, Any] | None = None
    refused: str = ""


class RpgDirectorWorldResponse(BaseModel):
    """World Forge's Stories page: saved stories (with whether each still fits), drafts, secrets, people, sizes."""

    model_config = ConfigDict(extra="allow")

    ok: bool
    world_id: str
    published: bool = False
    stories: list[dict[str, Any]] = []
    drafts: list[dict[str, Any]] = []
    secrets: list[dict[str, Any]] = []
    people: list[dict[str, Any]] = []
    sizes: dict[str, Any] = {}


def _refused(exc: Exception) -> HTTPException:
    """A ``DraftError``'s text is ``error`` or ``error:detail``: 404 for something missing, 409 otherwise."""
    error, _, detail = str(exc).partition(":")
    body: dict[str, Any] = {"ok": False, "error": error}
    if detail:
        body["detail"] = detail
    return HTTPException(status_code=404 if error in _NOT_FOUND else 409, detail=body)


def register_rpg_director_routes(router: APIRouter, state) -> None:
    if getattr(state, _ROUTE_SENTINEL, False):
        return
    setattr(state, _ROUTE_SENTINEL, True)
    from app.apps.rpg.session import director_drafts as drafts

    def done(result: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, **result}

    # -- a campaign's (the player's own quests) ------------------------------------------------------------------

    @router.get("/api/rpg/sessions/{session_id}/director", response_model=RpgDirectorCampaignResponse,
                tags=["rpg-session"])
    def rpg_director_drafts(session_id: str) -> dict[str, Any]:
        try:
            return {"ok": True, "session_id": session_id, **drafts.campaign_drafts(session_id)}
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    @router.post("/api/rpg/sessions/{session_id}/director/drafts", response_model=RpgDirectorDraftResponse,
                 tags=["rpg-session"])
    def rpg_director_new_draft(session_id: str, request_body: RpgDirectorDraftBody) -> dict[str, Any]:
        try:
            return done(drafts.start_campaign_draft(session_id, request_body.brief, request_body.options))
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    @router.post("/api/rpg/sessions/{session_id}/director/drafts/{draft_id}/accept",
                 response_model=RpgDirectorDraftResponse, tags=["rpg-session"])
    def rpg_director_accept(session_id: str, draft_id: str) -> dict[str, Any]:
        try:
            return done(drafts.accept_campaign_draft(session_id, draft_id))
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    @router.post("/api/rpg/sessions/{session_id}/director/drafts/{draft_id}/regenerate",
                 response_model=RpgDirectorDraftResponse, tags=["rpg-session"])
    def rpg_director_regenerate(session_id: str, draft_id: str,
                                request_body: RpgDirectorRegenerateBody) -> dict[str, Any]:
        try:
            return done(drafts.regenerate("campaign", session_id, draft_id, request_body.note, request_body.options))
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    @router.post("/api/rpg/sessions/{session_id}/director/drafts/{draft_id}/undo",
                 response_model=RpgDirectorDraftResponse, tags=["rpg-session"])
    def rpg_director_undo(session_id: str, draft_id: str) -> dict[str, Any]:
        try:
            return done(drafts.undo("campaign", session_id, draft_id))
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    @router.delete("/api/rpg/sessions/{session_id}/director/drafts/{draft_id}",
                   response_model=RpgDirectorDraftResponse, tags=["rpg-session"])
    def rpg_director_discard(session_id: str, draft_id: str) -> dict[str, Any]:
        try:
            return done(drafts.discard("campaign", session_id, draft_id))
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    # -- a world's (an author's stories) -------------------------------------------------------------------------

    @router.get("/api/rpg/worlds/{world_id}/stories", response_model=RpgDirectorWorldResponse, tags=["rpg-world"])
    def rpg_world_stories(world_id: str) -> dict[str, Any]:
        try:
            return {"ok": True, **drafts.world_page(world_id)}
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    @router.post("/api/rpg/worlds/{world_id}/stories/drafts", response_model=RpgDirectorDraftResponse,
                 tags=["rpg-world"])
    def rpg_world_new_story(world_id: str, request_body: RpgDirectorDraftBody) -> dict[str, Any]:
        try:
            return done(drafts.start_world_draft(world_id, request_body.brief, request_body.options))
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    @router.post("/api/rpg/worlds/{world_id}/stories/drafts/{draft_id}/edit", response_model=RpgDirectorDraftResponse,
                 tags=["rpg-world"])
    def rpg_world_edit_story(world_id: str, draft_id: str, request_body: RpgDirectorEditBody) -> dict[str, Any]:
        try:
            return done(drafts.edit_world_draft(world_id, draft_id, request_body.edits))
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    @router.post("/api/rpg/worlds/{world_id}/stories/drafts/{draft_id}/save", response_model=RpgDirectorDraftResponse,
                 tags=["rpg-world"])
    def rpg_world_save_story(world_id: str, draft_id: str) -> dict[str, Any]:
        try:
            return done(drafts.save_world_draft(world_id, draft_id))
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    @router.post("/api/rpg/worlds/{world_id}/stories/drafts/{draft_id}/regenerate",
                 response_model=RpgDirectorDraftResponse, tags=["rpg-world"])
    def rpg_world_regenerate_story(world_id: str, draft_id: str,
                                   request_body: RpgDirectorRegenerateBody) -> dict[str, Any]:
        try:
            return done(drafts.regenerate("world", world_id, draft_id, request_body.note, request_body.options))
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    @router.post("/api/rpg/worlds/{world_id}/stories/drafts/{draft_id}/undo", response_model=RpgDirectorDraftResponse,
                 tags=["rpg-world"])
    def rpg_world_undo_story(world_id: str, draft_id: str) -> dict[str, Any]:
        try:
            return done(drafts.undo("world", world_id, draft_id))
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    @router.delete("/api/rpg/worlds/{world_id}/stories/drafts/{draft_id}", response_model=RpgDirectorDraftResponse,
                   tags=["rpg-world"])
    def rpg_world_discard_story(world_id: str, draft_id: str) -> dict[str, Any]:
        try:
            return done(drafts.discard("world", world_id, draft_id))
        except drafts.DraftError as exc:
            raise _refused(exc) from exc

    # -- a world's main story (main-story.md, Q-91, Q-99) ----------------------------------------------------------

    @router.get("/api/rpg/worlds/{world_id}/main-story", response_model=RpgWorldMainStoryResponse, tags=["rpg-world"])
    def rpg_world_main_story(world_id: str) -> dict[str, Any]:
        from app.apps.rpg.genesis.worlds.author_main_story import WorldNotFound, main_story_page

        try:
            return {"ok": True, **main_story_page(world_id)}
        except WorldNotFound as exc:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "world_not_found"}) from exc

    @router.put("/api/rpg/worlds/{world_id}/main-story", response_model=RpgWorldMainStoryResponse, tags=["rpg-world"])
    def rpg_world_save_main_story(world_id: str, request_body: RpgWorldMainStoryBody) -> dict[str, Any]:
        from app.apps.rpg.genesis.worlds.author_main_story import WorldNotFound, main_story_page, save_main_story

        try:
            save_main_story(world_id, request_body.model_dump())
            return {"ok": True, **main_story_page(world_id)}
        except WorldNotFound as exc:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "world_not_found"}) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail={"ok": False, "error": str(exc)}) from exc

    @router.post("/api/rpg/worlds/{world_id}/main-story/proposal", response_model=RpgWorldMainStoryResponse,
                 tags=["rpg-world"])
    def rpg_world_propose_main_story(world_id: str) -> dict[str, Any]:
        from app.apps.rpg.genesis.worlds.author_main_story import WorldNotFound, main_story_page
        from app.apps.rpg.genesis.worlds.main_story_drafting import MainStoryUnavailable, propose_world_main_story

        try:
            page = main_story_page(world_id)
            if not page["published"]:
                raise HTTPException(status_code=409, detail={"ok": False, "error": "world_not_published"})
            drafted = propose_world_main_story(world_id)
            return {"ok": True, **page, "proposal": drafted["story"], "refused": drafted["refused"]}
        except WorldNotFound as exc:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "world_not_found"}) from exc
        except MainStoryUnavailable as exc:
            raise HTTPException(status_code=503, detail={"ok": False, "error": str(exc)}) from exc

    @router.post("/api/rpg/worlds/{world_id}/hero-family/proposal", response_model=RpgHeroFamilyProposalResponse,
                 tags=["rpg-world"])
    def rpg_world_propose_hero_family(world_id: str, request: RpgHeroFamilyProposalRequest) -> dict[str, Any]:
        """The wizard's family step proposed from the hero's background (family.md, section 9): a proposal the
        player accepts or edits; the launch checks it again."""
        from app.apps.rpg.genesis.worlds.hero_family_proposal import HeroFamilyUnavailable, propose_hero_family
        from app.apps.rpg.genesis.worlds.progression_authoring import TreeWorldNotFound, _inputs

        try:
            world, _document = _inputs(world_id, None)
            return {"ok": True, **propose_hero_family(world, request.words)}
        except TreeWorldNotFound as exc:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "world_not_found"}) from exc
        except HeroFamilyUnavailable as exc:
            raise HTTPException(status_code=503, detail={"ok": False, "error": str(exc)}) from exc

    @router.delete("/api/rpg/worlds/{world_id}/main-story", response_model=RpgWorldMainStoryResponse,
                   tags=["rpg-world"])
    def rpg_world_remove_main_story(world_id: str) -> dict[str, Any]:
        from app.apps.rpg.genesis.worlds.author_main_story import WorldNotFound, main_story_page, remove_main_story

        try:
            remove_main_story(world_id)
            return {"ok": True, **main_story_page(world_id)}
        except WorldNotFound as exc:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "world_not_found"}) from exc

    @router.delete("/api/rpg/worlds/{world_id}/stories/{story_key}", response_model=RpgDirectorDraftResponse,
                   tags=["rpg-world"])
    def rpg_world_remove_story(world_id: str, story_key: str) -> dict[str, Any]:
        try:
            removed = drafts.remove_world_story(world_id, story_key)
        except drafts.DraftError as exc:
            raise _refused(exc) from exc
        if not removed:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "director_story_not_found"})
        return {"ok": True, "draft_id": story_key, "status": "removed"}


__all__ = ["register_rpg_director_routes"]
