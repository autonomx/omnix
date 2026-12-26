"""The game's music (docs/rpg/design/music.md, 3 and 4): what a campaign's page plays, and World Forge's *Music*.

The RPG's page never calls the Music Studio's own routes: its library is listed here for the author who picks from it.
Nothing here plays a turn, and only *Make one* asks the Music Studio for anything.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.genesis.worlds import world_music as music
from app.platform.music import contracts as studio

_ROUTE_SENTINEL = "_omnix_rpg_music_routes_registered"
_FORM_KEY = r"^[A-Za-z0-9_-]{8,80}$"
Cue = Literal["title", "town", "inn", "song", "wilds", "harsh", "deep", "night", "fight", "boss", "fallen"]
_REFUSED = {
    "cue_full": "This moment has as many pieces as it can hold. Remove one first.",
    "world_full": "This world has as many pieces as it can hold. Remove one first.",
    "too_large": "This world's music would be too large to share. Remove a piece first.",
    "nothing_made": "Nothing is being made for this moment.",
}


class RpgMusicPiece(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    cue: str
    title: str
    seconds: float
    made_with: str
    url: str


class RpgCampaignMusic(BaseModel):
    ok: bool = True
    pieces: list[RpgMusicPiece]


class RpgMusicTake(BaseModel):
    """A take the Music Studio is making; ``waits_for`` is ``quiet`` while *Make it now* would skip the wait."""

    number: int
    state: str
    stage: str
    message: str
    waits_for: str
    queue_place: int | None
    url: str


class RpgMusicCue(BaseModel):
    cue: str
    words: str
    pieces: list[RpgMusicPiece]
    making: list[RpgMusicTake]


class RpgMusicLimits(BaseModel):
    of_a_cue: int
    pieces: int
    seconds: int
    bytes: int


class RpgWorldMusic(BaseModel):
    """``can_choose``: the Music Studio is installed; ``can_make``: it can make songs here now, else ``reason``."""

    ok: bool = True
    can_choose: bool
    can_make: bool
    reason: str
    bytes: int
    limits: RpgMusicLimits
    cues: list[RpgMusicCue]


class RpgMusicChoice(BaseModel):
    """A version from the library, or the number of a take that was made for the moment."""

    model_config = ConfigDict(extra="forbid")

    cue: Cue
    version_id: str = Field(default="", max_length=120)
    take: int = Field(default=0, ge=0, le=99)


class RpgMusicOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cue: Cue
    words: str = Field(min_length=3, max_length=2_000)
    form_key: str = Field(pattern=_FORM_KEY)


class RpgLibrarySong(BaseModel):
    title: str
    version_id: str
    seconds: float
    too_long: bool
    url: str


class RpgLibrarySongs(BaseModel):
    ok: bool = True
    songs: list[RpgLibrarySong]


def _refusal(code: str) -> HTTPException:
    code, _, reason = code.partition(":")
    if code == "world_archived":
        return HTTPException(409, {"code": code, "message": "This world is archived. Restore it to change its music."})
    return HTTPException(409, {"code": code, "message": reason or _REFUSED.get(code, "This can't be done now.")})


def _call(call: Callable[[], Any]) -> Any:
    """Run it, and say in words why it can't be done."""
    try:
        return call()
    except music.WorldNotFound as error:
        raise HTTPException(404, {"code": "world_not_found", "message": "There is no such world."}) from error
    except studio.MusicNotFound as error:
        raise HTTPException(404, {"code": "music_not_found", "message": "That song isn't in the library any more."}) from error
    except studio.MusicConflict as error:
        raise HTTPException(409, {"code": error.code, "message": str(error)}) from error
    except FileNotFoundError as error:
        raise HTTPException(409, {"code": "music_sound_missing", "message": "That song's sound is missing."}) from error
    except ValueError as error:
        raise _refusal(str(error)) from error


def register_rpg_music_routes(router: APIRouter, state: Any) -> None:
    if getattr(router, _ROUTE_SENTINEL, False):
        return
    setattr(router, _ROUTE_SENTINEL, True)

    def shown(world_id: str) -> dict[str, Any]:
        return {"ok": True, **_call(lambda: music.world_music_state(world_id))}

    @router.get("/api/rpg/title/{campaign_id}/music", response_model=RpgCampaignMusic, tags=["rpg"])
    def rpg_campaign_music(campaign_id: str) -> dict[str, Any]:
        try:
            return {"ok": True, "pieces": music.campaign_music(campaign_id)}
        except KeyError as error:
            raise HTTPException(404, {"code": "session_not_found", "message": "There is no such campaign."}) from error

    @router.get("/api/rpg/worlds/{world_id}/music", response_model=RpgWorldMusic, tags=["rpg-world"])
    def rpg_world_music(world_id: str) -> dict[str, Any]:
        return shown(world_id)

    @router.post("/api/rpg/worlds/{world_id}/music/pieces", response_model=RpgWorldMusic, tags=["rpg-world"])
    def rpg_add_world_music(world_id: str, choice: RpgMusicChoice) -> dict[str, Any]:
        if bool(choice.version_id) == bool(choice.take):
            raise HTTPException(422, {"code": "one_song", "message": "Choose one song."})
        if choice.version_id:
            _call(lambda: music.add_piece(world_id, choice.cue, choice.version_id))
        else:
            _call(lambda: music.use_take(world_id, choice.cue, choice.take))
        return shown(world_id)

    @router.delete("/api/rpg/worlds/{world_id}/music/pieces/{piece_id}", response_model=RpgWorldMusic, tags=["rpg-world"])
    def rpg_remove_world_music(world_id: str, piece_id: str) -> dict[str, Any]:
        _call(lambda: music.remove_piece(world_id, piece_id))
        return shown(world_id)

    @router.post("/api/rpg/worlds/{world_id}/music/make", response_model=RpgWorldMusic, tags=["rpg-world"])
    def rpg_make_world_music(world_id: str, order: RpgMusicOrder) -> dict[str, Any]:
        _call(lambda: music.make_piece(world_id, order.cue, order.words, order.form_key))
        return shown(world_id)

    @router.post("/api/rpg/worlds/{world_id}/music/make/{cue}/now", response_model=RpgWorldMusic, tags=["rpg-world"])
    def rpg_make_world_music_now(world_id: str, cue: Cue) -> dict[str, Any]:
        _call(lambda: music.make_now(world_id, cue))
        return shown(world_id)

    @router.delete("/api/rpg/worlds/{world_id}/music/make/{cue}", response_model=RpgWorldMusic, tags=["rpg-world"])
    def rpg_put_world_music_away(world_id: str, cue: Cue) -> dict[str, Any]:
        _call(lambda: music.put_away(world_id, cue))
        return shown(world_id)

    @router.get("/api/rpg/music/library", response_model=RpgLibrarySongs, tags=["rpg-world"])
    def rpg_music_library(search: str = Query(default="", max_length=200)) -> dict[str, Any]:
        """The Music Studio's songs, for *Choose from your library*; none where it isn't installed."""
        return {"ok": True, "songs": music.library(search)}


__all__ = ["register_rpg_music_routes"]
