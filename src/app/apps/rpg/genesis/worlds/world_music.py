"""The music a world carries: its author's choice for each moment of the game (docs/rpg/design/music.md, 3 and 4).

A piece is a song from the Music Studio, copied as a small MP3 that is the world's own; the song may change or be
deleted afterwards. The Music Studio makes a new one only when the author presses for it. Pieces are in the world's
metadata, so no campaign holds them and a new one is heard without a turn.
"""
from __future__ import annotations

import hashlib
import logging
import tempfile
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from app.apps.rpg.foundation.persistence.rpg_world_music_repository import PostgresRpgWorldMusicRepository
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.places.music import CUES
from app.persistence.unit_of_work import unit_of_work
from app.platform.music import contracts as studio
from app.security.tenant_context import current_tenant

from .author_stories import WorldNotFound, _write_metadata
from .scenery_authoring import world_art_style
from .music_checks import (
    LONGEST_SECONDS, MOST_BYTES, MOST_OF_A_CUE, MOST_PIECES, MUSIC_KEY, MUSIC_MIME, limits_problem, pieces_of, total_bytes,
)

_LOGGER = logging.getLogger(__name__)
NEW_PIECE_SECONDS = 90
_TAKES = 2
_CALM = "no vocals, no drums in front, loops well, background music for a game"
# What a new piece is described with until its author changes it, by the world's art style.
_WORDS: dict[str, dict[str, str]] = {
    "village": {
        "title": f"wide orchestral main theme, noble horn melody, warm strings, hopeful, {_CALM}",
        "town": f"light medieval folk, lute, wooden flute, hand drum, a busy market morning, cheerful, {_CALM}",
        "inn": f"cosy tavern folk, fiddle, lute, soft accordion, firelight, relaxed, {_CALM}",
        "song": "old tavern song, one lute, warm and simple, slow waltz, instrumental, background music for a game",
        "wilds": f"calm travelling music, solo flute over soft strings, open fields, wonder, {_CALM}",
        "harsh": f"bleak ambient, low strings, cold wind, lonely duduk, slow, tense, {_CALM}",
        "deep": f"dark cave ambient, deep drones, distant echoes, sparse low bells, uneasy, {_CALM}",
        "night": f"quiet night music, soft harp, distant choir, slow, gentle and a little sad, {_CALM}",
        "fight": "fast orchestral battle music, pounding war drums, driving low strings, brass stabs, no vocals, urgent",
        "boss": "epic boss battle, huge drums, dark choir without words, heavy brass, relentless, menacing",
        "fallen": f"slow lament, solo cello, soft strings, grief and rest, very sparse, {_CALM}",
    },
    "cyber": {
        "title": f"wide synthwave main theme, analogue pads, slow arpeggio, neon city at night, hopeful, {_CALM}",
        "town": f"laid-back electronic, dusty beat, warm bass, street market under neon, {_CALM}",
        "inn": f"smoky downtempo lounge, electric piano, soft bass, late bar, relaxed, {_CALM}",
        "song": "slow synth ballad for a bar, electric piano, one lead synth, instrumental, background music for a game",
        "wilds": f"open desert ambient, slow analogue pads, sparse guitar, wide horizon, {_CALM}",
        "harsh": f"cold industrial ambient, distant machines, low drones, toxic wind, tense, {_CALM}",
        "deep": f"dark tunnel ambient, sub bass, dripping echoes, faint radio noise, uneasy, {_CALM}",
        "night": f"slow night-time synth, soft pads, rain on glass, lonely, {_CALM}",
        "fight": "fast industrial drum and bass, distorted bass, sharp synth stabs, no vocals, urgent",
        "boss": "aggressive cyberpunk boss battle, heavy distorted bass, pounding industrial drums, dark choir pads",
        "fallen": f"slow requiem for synth and solo cello, soft pads, grief, very sparse, {_CALM}",
    },
}


class MusicRefused(ValueError):
    """What an author asked for can't be done; the code says why."""


def audio_url(asset_id: str) -> str:
    return f"/api/assets/{quote(asset_id, safe='')}/audio"


def pieces_shown(metadata: Any) -> list[dict[str, Any]]:
    """A world's pieces as a page plays them, in the order of the moments."""
    return [{"id": piece["id"], "cue": piece["cue"], "title": _s(piece.get("title")),
             "seconds": float(piece.get("seconds") or 0), "made_with": _s(piece.get("made_with")),
             "url": audio_url(piece["asset_id"])}
            for piece in sorted(pieces_of(metadata), key=lambda piece: CUES.index(piece["cue"]))]


def campaign_music(campaign_id: str, *, database: Any | None = None) -> list[dict[str, Any]]:
    """The pieces of the world a campaign is in; ``KeyError`` for a campaign that isn't this workspace's."""
    with unit_of_work(database) as work:
        metadata = PostgresRpgWorldMusicRepository(work.connection).of_campaign(current_tenant(), campaign_id)
        work.rollback()
    if metadata is None:
        raise KeyError(campaign_id)
    return pieces_shown(metadata)


def _world(world_id: str, database: Any | None) -> dict[str, Any]:
    with unit_of_work(database) as work:
        world = work.world_scenarios.get_world(current_tenant(), world_id)
        work.rollback()
    if world is None:
        raise WorldNotFound(world_id)
    return dict(world)


def _words(world: Mapping[str, Any]) -> dict[str, str]:
    return _WORDS.get(world_art_style(world)) or _WORDS["village"]


def _asked(metadata: Any) -> dict[str, str]:
    rows = _d(_d(_d(metadata).get(MUSIC_KEY)).get("asked"))
    return {cue: _s(rows[cue]) for cue in CUES if _s(rows.get(cue))}


def _takes(request_id: str) -> list[dict[str, Any]] | None:
    try:
        request = studio.read_request(request_id)
    except studio.MusicNotFound:
        return None  # put away in the Music Studio itself
    return [{"number": take.number, "state": take.state, "stage": take.stage, "message": take.error_message,
             "waits_for": take.waits_for, "queue_place": take.queue_place, "url": take.audio_url or ""}
            for take in request.takes]


def world_music_state(world_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """What the author sees: the pieces, what is being made for each moment, and whether more can be made here."""
    world = _world(world_id, database)
    metadata, enabled = _d(world.get("metadata")), studio.music_is_enabled()
    pieces, words = pieces_shown(metadata), _words(world)
    asked = {cue: takes for cue, request_id in _asked(metadata).items()
             if enabled and (takes := _takes(request_id)) is not None}
    reason = studio.why_no_songs()
    return {"can_choose": enabled, "can_make": not reason, "reason": reason,
            "bytes": total_bytes(pieces_of(metadata)),
            "limits": {"of_a_cue": MOST_OF_A_CUE, "pieces": MOST_PIECES, "seconds": LONGEST_SECONDS, "bytes": MOST_BYTES},
            "cues": [{"cue": cue, "words": words[cue], "pieces": [piece for piece in pieces if piece["cue"] == cue],
                      "making": asked.get(cue, [])} for cue in CUES]}


def library(search: str) -> list[dict[str, Any]]:
    """The Music Studio's songs to choose from; ``too_long`` for a piece."""
    songs = studio.library_songs(search) if studio.music_is_enabled() else []
    return [{"title": song.title, "version_id": song.current_version_id, "url": song.audio_url or "",
             "seconds": round(studio.seconds(song.length_samples), 1),
             "too_long": studio.seconds(song.length_samples) > LONGEST_SECONDS} for song in songs]


def _change(world_id: str, change: Callable[[dict[str, Any]], dict[str, Any]], database: Any | None) -> None:
    """Rewrite the world's ``music`` under its lock."""
    def rewrite(metadata: dict[str, Any]) -> dict[str, Any]:
        music = change(_d(metadata.get(MUSIC_KEY)))
        rest = {key: value for key, value in metadata.items() if key != MUSIC_KEY}
        return {**rest, MUSIC_KEY: music} if music.get("pieces") or music.get("asked") else rest
    _write_metadata(world_id, rewrite, database=database)


def _short(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:24]


def _put(pieces: list[dict[str, Any]], piece: dict[str, Any]) -> list[dict[str, Any]]:
    put = [row for row in pieces if row["id"] != piece["id"]] + [piece]
    if problem := limits_problem(put):
        raise MusicRefused(problem)
    return put


def add_piece(world_id: str, cue: str, version_id: str, *, database: Any | None = None) -> None:
    """Copy a version of the library's for a moment of the game. The same one again changes nothing."""
    from app.assets import AssetRecord, AssetType, default_asset_store

    pieces = pieces_of(_d(_world(world_id, database).get("metadata")))
    piece = {"id": f"piece:{_short(cue, version_id)}", "cue": cue, "title": "", "asset_id": "", "seconds": 0.0, "bytes": 0,
             "made_with": ""}
    if any(row["id"] == piece["id"] for row in pieces):
        return
    _put(pieces, piece)  # refused before the sound is read
    asset_id = f"rpg-music:{_short(world_id, version_id)}"
    with tempfile.TemporaryDirectory(prefix="omnix-rpg-music-") as folder:
        target = Path(folder) / "piece.mp3"
        copy = studio.compact_copy(version_id, target, longest_seconds=LONGEST_SECONDS)
        default_asset_store().upsert_asset(AssetRecord(
            id=asset_id, module="rpg", type=AssetType.MUSIC, mime_type=MUSIC_MIME, storage_path=str(target),
            created_at=datetime.now(timezone.utc).isoformat(), metadata={"title": copy.title, "world_id": world_id}))
    piece.update(title=copy.title[:200], asset_id=asset_id, seconds=min(copy.seconds, float(LONGEST_SECONDS)),
                 bytes=copy.byte_size, made_with=copy.made_with[:300])
    try:
        _change(world_id, lambda music: {**music, "pieces": _put(pieces_of({MUSIC_KEY: music}), piece)}, database)
    except Exception:
        _forget_sound(asset_id, database)
        raise


def use_take(world_id: str, cue: str, number: int, *, database: Any | None = None) -> None:
    """Use one of the takes made for a moment: it stays in the library, in the world's project."""
    request_id = _asked(_d(_world(world_id, database).get("metadata"))).get(cue)
    if not request_id:
        raise MusicRefused("nothing_made")
    add_piece(world_id, cue, studio.keep_take(request_id, number), database=database)


def remove_piece(world_id: str, piece_id: str, *, database: Any | None = None) -> None:
    gone: list[str] = []

    def without(music: dict[str, Any]) -> dict[str, Any]:
        pieces = pieces_of({MUSIC_KEY: music})
        gone[:] = [piece["asset_id"] for piece in pieces if piece["id"] == piece_id]
        return {**music, "pieces": [piece for piece in pieces if piece["id"] != piece_id]}

    _change(world_id, without, database)
    for asset_id in gone:
        _forget_sound(asset_id, database)


def _forget_sound(asset_id: str, database: Any | None) -> None:
    """Delete a copy that no world plays any more. One that can't be deleted is only a file too many."""
    from app.assets import default_asset_store

    try:
        with unit_of_work(database) as work:
            used = PostgresRpgWorldMusicRepository(work.connection).is_used(current_tenant(), asset_id)
            work.rollback()
        if not used:
            default_asset_store().delete_asset(asset_id)
    except (OSError, RuntimeError, KeyError):
        _LOGGER.warning("A world's music %s couldn't be deleted", asset_id, exc_info=True)


def make_piece(world_id: str, cue: str, words: str, form_key: str, *, database: Any | None = None) -> None:
    """Have the Music Studio make two takes for a moment. What was asked for before is put away with its takes."""
    if reason := studio.why_no_songs():
        raise MusicRefused(f"cannot_make:{reason}")
    title = _s(_world(world_id, database).get("title")) or "RPG world"
    request = studio.ask_for_song({
        "form_key": form_key, "title": f"{title[:150]}: {cue}", "project_id": studio.project_named(title), "style": words,
        "instrumental": True, "length_seconds": NEW_PIECE_SECONDS}, count=_TAKES)
    before: list[str] = []

    def ask(music: dict[str, Any]) -> dict[str, Any]:
        asked = _asked({MUSIC_KEY: music})
        before[:] = [asked[cue]] if asked.get(cue) not in (None, request.id) else []
        return {**music, "asked": {**asked, cue: request.id}}

    try:
        _change(world_id, ask, database)
    except Exception:
        _put_away(request.id)
        raise
    for request_id in before:
        _put_away(request_id)


def make_now(world_id: str, cue: str, *, database: Any | None = None) -> None:
    if request_id := _asked(_d(_world(world_id, database).get("metadata"))).get(cue):
        studio.make_request_now(request_id)


def put_away(world_id: str, cue: str, *, database: Any | None = None) -> None:
    """Done with the takes of a moment: what isn't made is cancelled, and what wasn't used is thrown away."""
    gone: list[str] = []

    def without(music: dict[str, Any]) -> dict[str, Any]:
        asked = _asked({MUSIC_KEY: music})
        gone[:] = [asked.pop(cue)] if cue in asked else []
        rest = {key: value for key, value in music.items() if key != "asked"}
        return {**rest, "asked": asked} if asked else rest

    _change(world_id, without, database)
    for request_id in gone:
        _put_away(request_id)


def _put_away(request_id: str) -> None:
    try:
        studio.put_request_away(request_id)
    except studio.MusicNotFound:
        _LOGGER.info("Music request %s was already put away", request_id)


__all__ = ["MusicRefused", "WorldNotFound", "add_piece", "audio_url", "campaign_music", "library", "make_now", "make_piece",
           "pieces_shown", "put_away", "remove_piece", "use_take", "world_music_state"]
