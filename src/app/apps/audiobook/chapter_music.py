"""Songs of the music library in the background of a book's chapters (Music Studio, phase 4).

A song is kept by its version, for the whole book or for one chapter, and is laid under the voices when the book is
exported: the chapters themselves never change. The music starts and ends with its chapter, so the chapter marks stay
where they were.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.persistence.database import PostgresDatabase
from app.persistence.tenant import TenantContext
from app.persistence.unit_of_work import unit_of_work
from app.platform.music import contracts as studio

from .project_repository import PostgresAudiobookProjectRepository

SETTING = "music"
_NOT_HERE = "The Music Studio isn't switched on here. Take the music out of the book, or switch it on."


class ChapterSong(BaseModel):
    """A song's version in the background, and how loud it is there."""

    model_config = ConfigDict(extra="forbid")

    version_id: str = Field(min_length=1, max_length=120)
    title: str = Field(default="", max_length=300)
    level: studio.SpeechMusicLevel = "medium"


class BookMusic(BaseModel):
    """What plays under the book: ``everywhere``, and what single chapters have instead (``None``: silence)."""

    model_config = ConfigDict(extra="forbid")

    everywhere: ChapterSong | None = None
    chapters: dict[str, ChapterSong | None] = Field(default_factory=dict, max_length=2_000)

    def under(self, chapter_id: str) -> ChapterSong | None:
        return self.chapters.get(chapter_id, self.everywhere)


class ExportStopped(RuntimeError):
    """The owner cancelled the export while its music was being laid."""


def music_of(settings: dict[str, Any] | None) -> BookMusic:
    return BookMusic.model_validate((settings or {}).get(SETTING) or {})


def save_music(database: PostgresDatabase, context: TenantContext, project_id: str, music: BookMusic) -> BookMusic:
    """Keep the book's songs. A chapter the book no longer has is left out."""
    with unit_of_work(database) as work:
        projects = PostgresAudiobookProjectRepository(work.connection)
        known = projects.chapter_ids(context, project_id)
        if known is None:
            raise KeyError(project_id)
        kept = music.model_copy(update={"chapters": {
            chapter_id: song for chapter_id, song in music.chapters.items() if chapter_id in known}})
        projects.save_music(context, project_id, kept.model_dump(mode="json"))
        work.commit()
    return kept


def check_songs(chapters: Sequence[dict[str, Any]]) -> None:
    """Say before the export begins which chapter's song is gone."""
    checked: set[str] = set()
    for chapter in chapters:
        song = chapter.get("music")
        if song is None or song["version_id"] in checked:
            continue
        if not studio.music_is_enabled():
            raise ValueError(_NOT_HERE)
        try:
            studio.version_sounds([song["version_id"]])
        except studio.MusicConflict as exc:
            raise ValueError(_gone(chapter)) from exc
        checked.add(song["version_id"])


def _gone(chapter: dict[str, Any]) -> str:
    name = f'"{chapter["music"]["title"]}"' if chapter["music"].get("title") else "The song"
    return (f'{name}, chosen for the chapter "{chapter["title"]}", is no longer in the music library. '
            "Choose another song for it.")


def lay_music(chapters: Sequence[dict[str, Any]], folder: Path, *, wanted: Callable[[int, float], bool]) -> None:
    """Rewrite the staged chapters (``chapter-000000.wav`` and on) with their songs under them.

    They become 48 kHz stereo, those without a song too, since a book is written from chapters of one form. Without any
    song nothing is touched. ``wanted`` hears the chapter and how far it is, and answers whether to go on.
    """
    if not any(chapter.get("music") for chapter in chapters):
        return
    if not studio.music_is_enabled():
        raise ValueError(_NOT_HERE)
    for index, chapter in enumerate(chapters):
        spoken = folder / f"chapter-{index:06d}.wav"
        scored = folder / f"scored-{index:06d}.wav"
        song = chapter.get("music")
        music = studio.SpeechMusic(background=song["version_id"], level=song["level"]) if song else studio.SpeechMusic()
        try:
            studio.mix_under_speech(spoken, music, scored, tell=lambda done, at=index: wanted(at, done))
        except studio.MixStopped as exc:
            raise ExportStopped from exc
        except studio.MusicConflict as exc:
            raise ValueError(_gone(chapter)) from exc
        except studio.AudioProblem as exc:
            raise ValueError(f'The music for the chapter "{chapter["title"]}" could not be added: {exc}') from exc
        scored.replace(spoken)


__all__ = ["BookMusic", "ChapterSong", "ExportStopped", "SETTING", "check_songs", "lay_music", "music_of", "save_music"]
