"""What Music does for other modules: whether songs can be made here, asking for one, and a finished song's sound as a
small file. They import it through ``contracts`` (ADR-0016); nothing here loads a model or uses the graphics card.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from . import audio, files, service, takes
from .contracts import (
    SAMPLE_RATE,
    EngineNotReady,
    EngineUnavailable,
    MusicRequest,
    MusicSong,
)
from .inputs import CreateSong

COMPACT_MIME = "audio/mpeg"
COMPACT_KILOBITS = 160
NOT_INSTALLED = "Music isn't installed here."


class CompactCopy(BaseModel):
    """A song's sound as an MP3, for another module to keep as its own. ``version_id`` is what it was copied from."""

    version_id: str
    title: str
    seconds: float
    byte_size: int
    made_with: str = ""
    lyrics: str = ""


def _where() -> tuple[Any, Any]:
    from app.persistence.database import default_database
    from app.runtime.tenant_context import current_tenant

    return default_database(), current_tenant()


def is_enabled() -> bool:
    from app.runtime.config import get_runtime_config
    from app.runtime.feature_catalog import enabled_feature_ids

    return "music" in enabled_feature_ids(get_runtime_config())


def why_no_songs() -> str:
    """Why no song can be made here now, for the page to say; empty when one can."""
    from .engine_client import default_engine

    if not is_enabled():
        return NOT_INSTALLED
    try:
        health = default_engine().health()
    except (EngineUnavailable, EngineNotReady) as exc:
        return str(exc)
    return (health.message or "The music engine is off.") if health.state == "off" else ""


def library_songs(search: str = "", limit: int = 50) -> list[MusicSong]:
    """The library's songs that can be heard, the last changed first."""
    songs = service.list_songs(*_where(), search=search.strip(), limit=limit)
    return [song for song in songs if song.current_version_id and song.audio_url]


def project_named(name: str) -> str:
    """The id of the project with this name, made when there is none."""
    where, wanted = _where(), name.strip()[:120]
    found = next((row.id for row in service.list_projects(*where) if row.name.casefold() == wanted.casefold()), "")
    return found or service.create_project(*where, wanted).id


def ask_for_song(song: Mapping[str, Any], *, count: int = takes.TAKES_AT_FIRST) -> MusicRequest:
    """Queue a new song, described as ``inputs.CreateSong`` has it; ``count`` takes at first. The same ``form_key`` is
    the same request."""
    return takes.submit(*_where(), CreateSong.model_validate(dict(song)), count=count)


def read_request(request_id: str) -> MusicRequest:
    return takes.get_request(*_where(), request_id)


def make_request_now(request_id: str) -> MusicRequest:
    return takes.make_now(*_where(), request_id)


def put_request_away(request_id: str) -> None:
    takes.dismiss(*_where(), request_id)


def keep_take(request_id: str, number: int) -> str:
    """The version a take became; keeping it again answers the same one."""
    return takes.keep(*_where(), request_id, number).version_id


def compact_copy(version_id: str, target: Path, *, longest_seconds: float = 0.0) -> CompactCopy:
    """Write a version's sound to ``target`` as an MP3 at the loudness streaming services use. A song longer than
    ``longest_seconds`` is refused before anything is read."""
    from .exports import made_with

    database, context = _where()
    with service.transaction(database) as repository:
        version = repository.version(context, version_id)
        song = repository.song(context, version["song_id"]) if version else None
        versions = repository.versions(context, version["song_id"]) if version else []
    if version is None or song is None or not version["audio_asset_id"]:
        raise service.MusicNotFound(version_id)
    seconds = version["length_samples"] / SAMPLE_RATE
    if longest_seconds and seconds > longest_seconds + 0.5:
        raise service.MusicConflict("music_song_too_long",
                                    f"This song is {seconds / 60:.1f} minutes long; the most here is "
                                    f"{longest_seconds / 60:g} minutes.")
    credit = made_with(version, versions)
    audio.encode(audio.read(files.local_file(version["audio_asset_id"])), target, "mp3", loudness="streaming",
                 comment=credit, kilobits=COMPACT_KILOBITS)
    return CompactCopy(version_id=version_id, title=song["title"], seconds=round(seconds, 2),
                       byte_size=target.stat().st_size, made_with=credit,
                       lyrics="\n".join(line["text"] for line in version["lyrics"] or []))


def version_sounds(version_ids: Sequence[str]) -> dict[str, Path]:
    """The versions' own sound files. One that is gone is a ``MusicConflict`` for the owner to read."""
    database, context = _where()
    found: dict[str, Path] = {}
    with service.transaction(database) as repository:
        rows = {version_id: repository.version(context, version_id) for version_id in version_ids}
    for version_id, row in rows.items():
        try:
            found[version_id] = files.local_file(row["audio_asset_id"] if row else None)
        except FileNotFoundError as exc:
            raise service.MusicConflict("music_song_gone", "A song chosen here is no longer in the music library. "
                                                           "Choose another.") from exc
    return found


__all__ = ["COMPACT_MIME", "CompactCopy", "ask_for_song", "compact_copy", "is_enabled", "keep_take", "library_songs",
           "make_request_now", "project_named", "put_request_away", "read_request", "version_sounds", "why_no_songs"]
