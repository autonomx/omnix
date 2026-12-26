"""Songs under a book's chapters: which chapter gets which, and what is written before the book is put together."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.apps.audiobook import chapter_music
from app.apps.audiobook.chapter_music import BookMusic, ExportStopped, check_songs, lay_music, music_of
from app.platform.music import contracts, offers, under_speech

SONG = {"version_id": "version:1", "title": "Calm", "level": "low"}


@pytest.fixture
def mixed(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    calls: list[tuple[str, str]] = []

    def mix(speech: Path, music: Any, target: Path, *, tell: Any) -> None:
        if not tell(0.5):
            raise contracts.MixStopped
        calls.append((speech.name, music.background))
        target.write_bytes(b"scored " + speech.read_bytes())

    monkeypatch.setattr(offers, "is_enabled", lambda: True)
    monkeypatch.setattr(under_speech, "mix_from_library", mix)
    return calls


def _staged(folder: Path) -> list[Path]:
    paths = [folder / f"chapter-{index:06d}.wav" for index in range(2)]
    for path in paths:
        path.write_bytes(path.stem.encode())
    return paths


def test_a_chapter_has_its_own_song_the_books_or_silence() -> None:
    music = BookMusic.model_validate({"everywhere": SONG, "chapters": {"b": {**SONG, "version_id": "version:2"}, "c": None}})
    assert [getattr(music.under(chapter), "version_id", None) for chapter in "abc"] == ["version:1", "version:2", None]
    assert music_of({"performance": {}}) == BookMusic() == music_of(None)


def test_every_chapter_is_rewritten_when_one_has_a_song(tmp_path: Path, mixed: list[tuple[str, str]]) -> None:
    paths = _staged(tmp_path)
    lay_music([{"title": "One", "music": SONG}, {"title": "Two"}], tmp_path, wanted=lambda _index, _done: True)
    assert mixed == [("chapter-000000.wav", "version:1"), ("chapter-000001.wav", "")]
    assert [path.read_bytes()[:6] for path in paths] == [b"scored"] * 2


def test_a_book_without_songs_is_left_alone(tmp_path: Path, mixed: list[tuple[str, str]]) -> None:
    paths = _staged(tmp_path)
    lay_music([{"title": "One"}, {"title": "Two"}], tmp_path, wanted=lambda _index, _done: True)
    assert not mixed and paths[0].read_bytes() == b"chapter-000000"


def test_a_cancelled_export_stops_between_and_within_chapters(tmp_path: Path, mixed: list[tuple[str, str]]) -> None:
    _staged(tmp_path)
    with pytest.raises(ExportStopped):
        lay_music([{"title": "One", "music": SONG}, {"title": "Two"}], tmp_path, wanted=lambda index, _done: index == 0)
    assert mixed == [("chapter-000000.wav", "version:1")]


def test_a_book_with_songs_needs_the_music_studio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(offers, "is_enabled", lambda: False)
    chapters = [{"title": "One", "music": SONG}]
    with pytest.raises(ValueError, match="isn't switched on"):
        check_songs(chapters)
    with pytest.raises(ValueError, match="isn't switched on"):
        lay_music(chapters, tmp_path, wanted=lambda _index, _done: True)
    check_songs([{"title": "One"}])
    assert chapter_music.SETTING == "music"
