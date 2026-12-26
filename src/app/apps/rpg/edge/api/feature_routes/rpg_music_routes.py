"""The game's music (docs/rpg/design/music.md, 3 to 5): what a campaign's page plays, World Forge's *Music*, and the
songs made of the hero's deeds.

The RPG's page never calls the Music Studio's own routes: its library is listed here for the author who picks from it.
Nothing here plays a turn, and only *Make one* and *Have a song made of it* ask the Music Studio for anything.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.genesis.worlds import world_music as music
from app.apps.rpg.session import campaign_songs as ballads
from app.platform.music import contracts as studio

_LOGGER = logging.getLogger(__name__)
_ROUTE_SENTINEL = "_omnix_rpg_music_routes_registered"
_FORM_KEY = r"^[A-Za-z0-9_-]{8,80}$"
Cue = Literal["title", "town", "inn", "song", "wilds", "harsh", "deep", "night", "fight", "boss", "fallen"]
_REFUSED = {
    "cue_full": "This moment has as many pieces as it can hold. Remove one first.",
    "world_full": "This world has as many pieces as it can hold. Remove one first.",
    "too_large": "This world's music would be too large to share. Remove a piece first.",
    "nothing_made": "Nothing is being made for this moment.",
    "no_such_deed": "No song can be made of this.",
    "one_at_a_time": "Another song is being made. Wait for it, or remove it.",
    "songs_full": "This campaign has as many songs as it can hold. Remove one first.",
    "song_gone": "That song was removed.",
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
    """``credits``, here and below: the links that the licences of the songs' engines ask for beside them."""

    ok: bool = True
    pieces: list[RpgMusicPiece]
    credits: list[studio.EngineCredit]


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
    credits: list[studio.EngineCredit]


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


class RpgSong(BaseModel):
    """A song made of a deed. ``state`` is ``writing`` (its words), ``making`` (its sound), ``ready`` or ``failed``."""

    id: str
    deed: str
    line: str
    state: str
    message: str
    title: str
    words: str
    made_with: str
    seconds: float
    url: str
    waits_for: str
    queue_place: int | None


class RpgSongs(BaseModel):
    ok: bool = True
    can_make: bool
    reason: str
    most: int
    songs: list[RpgSong]
    credits: list[studio.EngineCredit]


class RpgSongOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deed: str = Field(min_length=3, max_length=60)
    form_key: str = Field(pattern=_FORM_KEY)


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
        state = _call(lambda: music.world_music_state(world_id))
        made_with = [piece["made_with"] for cue in state["cues"] for piece in cue["pieces"]]
        return {"ok": True, **state, "credits": studio.credits_for(made_with, library=True)}

    @router.get("/api/rpg/title/{campaign_id}/music", response_model=RpgCampaignMusic, tags=["rpg"])
    def rpg_campaign_music(campaign_id: str) -> dict[str, Any]:
        try:
            pieces = music.campaign_music(campaign_id)
        except KeyError as error:
            raise HTTPException(404, {"code": "session_not_found", "message": "There is no such campaign."}) from error
        try:
            songs = ballads.sung(campaign_id)
        except Exception:  # the hero's songs are extra: without them the world still has its music
            _LOGGER.warning("The songs of campaign %s couldn't be read", campaign_id, exc_info=True)
            songs = []
        pieces = [*songs, *pieces]
        return {"ok": True, "pieces": pieces, "credits": studio.credits_for(piece["made_with"] for piece in pieces)}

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

    def songs(campaign_id: str, act: Callable[[], None] | None = None) -> dict[str, Any]:
        try:
            if act is not None:
                _call(act)
            state = _call(lambda: ballads.songs_shown(campaign_id))
            made_with = [song["made_with"] for song in state["songs"]]
            return {"ok": True, **state, "credits": studio.credits_for(made_with, library=True)}
        except KeyError as error:
            raise HTTPException(404, {"code": "session_not_found", "message": "There is no such campaign."}) from error

    @router.get("/api/rpg/sessions/{campaign_id}/songs", response_model=RpgSongs, tags=["rpg-session"])
    def rpg_campaign_songs(campaign_id: str) -> dict[str, Any]:
        """The songs made of the hero's deeds. The one being made goes on when this is asked."""
        return songs(campaign_id)

    @router.post("/api/rpg/sessions/{campaign_id}/songs", response_model=RpgSongs, tags=["rpg-session"])
    def rpg_ask_for_a_song(campaign_id: str, order: RpgSongOrder) -> dict[str, Any]:
        return songs(campaign_id, lambda: ballads.ask(campaign_id, order.deed, order.form_key))

    @router.post("/api/rpg/sessions/{campaign_id}/songs/{song_id}/again", response_model=RpgSongs, tags=["rpg-session"])
    def rpg_try_a_song_again(campaign_id: str, song_id: str) -> dict[str, Any]:
        return songs(campaign_id, lambda: ballads.try_again(campaign_id, song_id))

    @router.post("/api/rpg/sessions/{campaign_id}/songs/{song_id}/now", response_model=RpgSongs, tags=["rpg-session"])
    def rpg_make_a_song_now(campaign_id: str, song_id: str) -> dict[str, Any]:
        return songs(campaign_id, lambda: ballads.make_now(campaign_id, song_id))

    @router.delete("/api/rpg/sessions/{campaign_id}/songs/{song_id}", response_model=RpgSongs, tags=["rpg-session"])
    def rpg_remove_a_song(campaign_id: str, song_id: str) -> dict[str, Any]:
        return songs(campaign_id, lambda: ballads.remove(campaign_id, song_id))

    @router.get("/api/rpg/music/library", response_model=RpgLibrarySongs, tags=["rpg-world"])
    def rpg_music_library(search: str = Query(default="", max_length=200)) -> dict[str, Any]:
        """The Music Studio's songs, for *Choose from your library*; none where it isn't installed."""
        return {"ok": True, "songs": music.library(search)}


__all__ = ["register_rpg_music_routes"]
