"""Ballads: a song made of a deed of the hero's, when the player asks (docs/rpg/design/music.md, 5; Q-1113 to Q-1115).

The chat model writes the words through the Music Studio's own draft, from what the chronicle's row says; the Music
Studio sings one take; its compact copy is the campaign's. Each step is asked for under the song's own key and the
row moves only from what was read, so asking twice makes one song. Nothing here is a turn, and nothing it makes changes
the campaign.
"""
from __future__ import annotations

import hashlib
import logging
import tempfile
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from app.apps.rpg.foundation.persistence.rpg_campaign_song_repository import MOST
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.world_view import world_view
from app.apps.rpg.genesis.worlds.scenery_authoring import world_art_style
from app.apps.rpg.rules.chronicle import heros_deed
from app.apps.rpg.rules.places.music import SONG
from app.apps.rpg.rules.word.records import day_of
from app.apps.rpg.session.chronicle_view import deed_key, known_rows, season_words
from app.persistence.unit_of_work import unit_of_work
from app.platform.music import contracts as studio
from app.security.tenant_context import current_tenant

logger = logging.getLogger(__name__)
SECONDS = 120
_SOUND = {
    "cyber": "A slow synth ballad for a late bar: one worn voice close to the microphone, electric piano, soft analogue pads.",
}
_TAVERN = "An old tavern ballad: one warm voice, a lute and a fiddle, unhurried, with a chorus a room can join in."
_LOST = "The song was removed in the Music Studio."


class SongRefused(ValueError):
    """What the player asked for can't be done; the code says why."""


def _short(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:24]


def _campaign(campaign_id: str) -> dict[str, Any]:
    with unit_of_work() as work:
        campaign = work.rpg.get_campaign(current_tenant(), campaign_id, read_only=True)
        work.rollback()
    if campaign is None:
        raise KeyError(campaign_id)
    return campaign


def _world(document: Mapping[str, Any]) -> dict[str, Any]:
    world_id = _s(_d(document.get("manifest")).get("world_id"))
    with unit_of_work() as work:
        world = work.world_scenarios.get_world(current_tenant(), world_id) if world_id else None
        work.rollback()
    return dict(world or {})


def _hero(document: Mapping[str, Any]) -> str:
    simulation = _d(_sections.simulation_state_of(document))
    sheet, kept = _d(_d(document.get("state")).get("player")), _d(_sections.player_state_of(simulation))
    return _s(sheet.get("name")) or _s(kept.get("name"))


def _asked_text(document: Mapping[str, Any], world: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """What the words are written from: only what the row says, which the player can read."""
    simulation = _d(_sections.simulation_state_of(document))
    hero = _hero(document)[:80]
    place = world_view(simulation).place(_s(row.get("settlement"))).called("") if _s(row.get("settlement")) else ""
    told = [
        _SOUND.get(world_art_style(world), _TAVERN),
        "It is sung in an inn about something a traveller did, by people who only heard of it.",
        f"What happened: {_s(row.get('text'))}",
        f"Why: {_s(row.get('cause'))}" if _s(row.get("cause")) else "",
        f"\"The hero\" is called {hero}; sing the name." if hero else "",
        f"Where: {place[:120]}" if place else "",
        f"When: {season_words(simulation, int(row.get('day') or 0))}",
        "Tell only what is said here. Don't make up other names, deeds or endings. Two verses, a chorus sung twice, and a "
        "short last verse.",
    ]
    return "\n".join(line for line in told if line)[:4000]


def _move(campaign_id: str, song: Mapping[str, Any], **changes: Any) -> bool:
    with unit_of_work() as work:
        moved = work.rpg_campaign_songs.move(current_tenant(), campaign_id, song, **changes)
        work.commit()
    return moved


def _fail(campaign_id: str, song: Mapping[str, Any], message: str) -> None:
    _move(campaign_id, song, state="failed", message=(message or "It couldn't be made.")[:500])


def _form_key(campaign_id: str, song: Mapping[str, Any]) -> str:
    return f"ballad-{_short(campaign_id, song['id'])}-{song['attempt']}"


def _write(campaign_id: str, song: Mapping[str, Any]) -> None:
    """The words: ask for them, or take them and ask for the sound. A song made again keeps the words it had."""
    if song["song_jsonb"]:
        _sing(campaign_id, song, song["song_jsonb"])
        return
    if not song["draft_id"]:
        draft = studio.start_song_draft(studio.DraftInput(form_key=_form_key(campaign_id, song), description=song["asked_text"]))
        _move(campaign_id, song, draft_id=draft.id)
        return
    draft = studio.read_song_draft(song["draft_id"])
    if draft.state == "ready" and draft.draft is not None:
        words = draft.draft
        order = {"title": words.title or "The Ballad", "style": words.style, "lyrics": words.lyrics, "tempo": words.tempo,
                 "musical_key": words.musical_key, "time_signature": words.time_signature}
        _sing(campaign_id, song, order)
    elif draft.state in ("failed", "cancelled"):
        _fail(campaign_id, song, draft.message or "The words couldn't be written.")


def _sing(campaign_id: str, song: Mapping[str, Any], order: Mapping[str, Any]) -> None:
    """Ask for the sound, for the player who asked for the song: anybody's look at the page moves it on."""
    world = _s(_world(_campaign(campaign_id)["state"]).get("title")) or "RPG"
    request = studio.ask_for_song({**order, "form_key": _form_key(campaign_id, song), "length_seconds": SECONDS,
                                   "project_id": studio.project_named(world)}, count=1, asked_by=song["asked_by"])
    _move(campaign_id, song, state="making", request_id=request.id, song_jsonb=dict(order),
          title=_s(order.get("title"))[:200], words=_s(order.get("lyrics")))


def _take(song: Mapping[str, Any]) -> Any:
    return studio.read_request(song["request_id"]).takes[0]


def _collect(campaign_id: str, song: Mapping[str, Any]) -> None:
    from app.assets import AssetRecord, AssetType, default_asset_store

    take = _take(song)
    if take.state in ("failed", "cancelled", "expired"):
        _fail(campaign_id, song, take.error_message or _LOST)
        return
    if take.state != "ready":
        return
    version_id = studio.keep_take(song["request_id"], take.number)
    asset_id = f"rpg-song:{_short(campaign_id, version_id)}"
    with tempfile.TemporaryDirectory(prefix="omnix-rpg-song-") as folder:
        target = Path(folder) / "song.mp3"
        copy = studio.compact_copy(version_id, target)
        default_asset_store().upsert_asset(AssetRecord(
            id=asset_id, module="rpg", type=AssetType.MUSIC, mime_type=studio.COMPACT_MIME, storage_path=str(target),
            created_at=datetime.fromtimestamp(target.stat().st_mtime, timezone.utc).isoformat(), metadata={"title": song["title"], "campaign_id": campaign_id}))
    _move(campaign_id, song, state="ready", asset_id=asset_id, seconds=copy.seconds, made_with=copy.made_with[:300],
          message="")


def _advance(campaign_id: str) -> list[dict[str, Any]]:
    """The campaign's songs, after the one being made has gone on as far as it can."""
    def read() -> list[dict[str, Any]]:
        with unit_of_work() as work:
            songs = work.rpg_campaign_songs.all(current_tenant(), campaign_id)
            work.rollback()
        return songs

    songs = read()
    song = next((row for row in songs if row["state"] in ("writing", "making")), None)
    if song is None or not studio.music_is_enabled():
        return songs
    try:
        (_write if song["state"] == "writing" else _collect)(campaign_id, song)
    except studio.MusicNotFound:
        _fail(campaign_id, song, _LOST)
    except studio.MusicConflict as error:
        _fail(campaign_id, song, str(error))
    except FileNotFoundError:
        _fail(campaign_id, song, "The song's sound is missing.")
    except ValueError:  # the model's words can't be sung as they are, such as too many of them
        logger.warning("rpg_campaign_song_not_made campaign=%s", campaign_id, exc_info=True)
        _fail(campaign_id, song, "The song couldn't be made from its words.")
    except (OSError, RuntimeError):  # such as a sound that can't be copied; the player can ask for it again
        logger.warning("rpg_campaign_song_not_made campaign=%s", campaign_id, exc_info=True)
        _fail(campaign_id, song, "The song couldn't be finished.")
    return read()


def _url(asset_id: str) -> str:
    return f"/api/assets/{quote(asset_id, safe='')}/audio" if asset_id else ""


def _shown(song: Mapping[str, Any]) -> dict[str, Any]:
    waits_for, place = "", None
    if song["state"] == "making" and studio.music_is_enabled():
        try:
            take = _take(song)
            waits_for, place = take.waits_for, take.queue_place
        except studio.MusicNotFound:
            logger.info("The request of song %s is gone", song["id"])
    return {**{key: song[key] for key in ("id", "deed", "line", "state", "message", "title", "words", "made_with")},
            "seconds": float(song["seconds"]), "url": _url(song["asset_id"]), "waits_for": waits_for, "queue_place": place}


def songs_shown(campaign_id: str) -> dict[str, Any]:
    """The journal's songs, and whether one can be made here now, else why not."""
    _campaign(campaign_id)
    songs, reason = _advance(campaign_id), studio.why_no_songs()
    return {"can_make": not reason, "reason": reason, "most": MOST, "songs": [_shown(song) for song in songs]}


def ask(campaign_id: str, deed: str, form_key: str) -> None:
    """Have a song made of a deed the hero knows and did."""
    if reason := studio.why_no_songs():
        raise SongRefused(f"cannot_make:{reason}")
    document = _campaign(campaign_id)["state"]
    simulation = _d(_sections.simulation_state_of(document))
    row = next((row for row in known_rows(campaign_id, document)[1] if deed_key(row) == deed), None)
    if row is not None and not heros_deed(simulation, row):
        row = None
    if row is None:
        raise SongRefused("no_such_deed")
    song = {"id": f"song:{_short(form_key)}", "deed": deed, "revision": int(row["revision"]), "line": _s(row["text"])[:400],
            "asked_day": max(0, day_of(simulation)), "asked_by": current_tenant().user_id,
            "asked_text": _asked_text(document, _world(document), row)}
    with unit_of_work() as work:
        repository, context = work.rpg_campaign_songs, current_tenant()
        if repository.add(context, campaign_id, song):
            work.commit()
            return
        there = repository.all(context, campaign_id)
        work.rollback()
    if any(row["deed"] == deed for row in there):
        return  # pressed twice
    raise SongRefused("songs_full" if len(there) >= MOST else "one_at_a_time")


def _song(campaign_id: str, song_id: str) -> dict[str, Any]:
    with unit_of_work() as work:
        song = work.rpg_campaign_songs.one(current_tenant(), campaign_id, song_id)
        work.rollback()
    if song is None:
        raise SongRefused("song_gone")
    return song


def try_again(campaign_id: str, song_id: str) -> None:
    """Make a failed song again: only its sound, when its words were written."""
    song = _song(campaign_id, song_id)
    if song["state"] != "failed":
        return
    if reason := studio.why_no_songs():
        raise SongRefused(f"cannot_make:{reason}")
    with unit_of_work() as work:
        if work.rpg_campaign_songs.is_one_made(current_tenant(), campaign_id):
            work.rollback()
            raise SongRefused("one_at_a_time")
        work.rollback()
    _put_away(song)
    _move(campaign_id, song, state="writing", attempt=song["attempt"] + 1, draft_id="", request_id="", message="",
          asked_by=current_tenant().user_id)


def make_now(campaign_id: str, song_id: str) -> None:
    song = _song(campaign_id, song_id)
    if song["state"] == "making":
        studio.make_request_now(song["request_id"])


def remove(campaign_id: str, song_id: str) -> None:
    """Take a song out of the campaign. One that was sung stays in the Music Studio's library."""
    from app.assets import default_asset_store

    song = _song(campaign_id, song_id)
    with unit_of_work() as work:
        work.rpg_campaign_songs.remove(current_tenant(), campaign_id, song_id)
        work.commit()
    if song["state"] != "ready":
        _put_away(song)
    if song["asset_id"]:
        try:
            default_asset_store().delete_asset(song["asset_id"])
        except (OSError, RuntimeError, KeyError):  # only a file too many
            logger.warning("The sound of song %s couldn't be deleted", song_id, exc_info=True)


def _put_away(song: Mapping[str, Any]) -> None:
    try:
        if song["request_id"]:
            studio.put_request_away(song["request_id"])
        elif song["draft_id"] and song["state"] == "writing":
            studio.cancel_song_draft(song["draft_id"])
    except studio.MusicNotFound:
        logger.info("Song %s was already put away", song["id"])


def sung(campaign_id: str) -> list[dict[str, Any]]:
    """The songs an inn sings in the evening: those asked for on an earlier day, of deeds that still happened."""
    if not any(song["state"] == "ready" for song in _advance(campaign_id)):
        return []
    campaign = _campaign(campaign_id)
    with unit_of_work() as work:
        songs = work.rpg_campaign_songs.sung(
            current_tenant(), campaign_id, revision=campaign["revision"],
            day=day_of(_d(_sections.simulation_state_of(campaign["state"]))))
        work.rollback()
    return [{"id": song["id"], "cue": SONG, "title": song["title"], "seconds": float(song["seconds"]),
             "made_with": song["made_with"], "url": _url(song["asset_id"])} for song in songs]


__all__ = ["MOST", "SongRefused", "ask", "make_now", "remove", "songs_shown", "sung", "try_again"]
