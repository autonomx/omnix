"""What Music does for other modules, asked for the way they ask: through its contract."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from app.platform.music import contracts as music
from app.platform.music import engines, offers

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]
SONG = {"form_key": "offers-0001", "title": "The Lantern Road", "style": "slow tavern ballad", "instrumental": True,
        "length_seconds": 40}


def test_a_song_is_asked_for_kept_and_copied_as_a_small_file(studio: Any, tmp_path: Path) -> None:
    project = music.project_named("Hollow Coast")
    assert music.project_named("hollow coast") == project
    asked = music.ask_for_song({**SONG, "project_id": project}, count=1)
    assert [take.number for take in asked.takes] == [1]
    assert music.library_songs() == []
    studio.work_all()
    assert music.read_request(asked.id).takes[0].state == "ready"
    version = music.keep_take(asked.id, 1)
    assert music.keep_take(asked.id, 1) == version
    [song] = music.library_songs("lantern")
    assert (song.title, song.project_id, song.current_version_id) == ("The Lantern Road", project, version)
    assert music.library_songs("no such song") == []

    copy = music.compact_copy(version, tmp_path / "song.mp3", longest_seconds=40)
    assert (copy.version_id, copy.title, copy.seconds) == (version, "The Lantern Road", 40.0)
    assert copy.byte_size == (tmp_path / "song.mp3").stat().st_size
    assert copy.byte_size == pytest.approx(40 * music_bytes_a_second(), rel=0.05)
    assert copy.made_with


def music_bytes_a_second() -> float:
    return offers.COMPACT_KILOBITS * 1000 / 8


def test_a_song_that_is_too_long_or_gone_is_refused(studio: Any, tmp_path: Path) -> None:
    asked = music.ask_for_song(SONG, count=1)
    studio.work_all()
    version = music.keep_take(asked.id, 1)
    with pytest.raises(music.MusicConflict) as refused:
        music.compact_copy(version, tmp_path / "song.mp3", longest_seconds=30)
    assert "0.7 minutes" in str(refused.value)
    assert not (tmp_path / "song.mp3").exists()
    with pytest.raises(music.MusicNotFound):
        music.compact_copy("music:version:none", tmp_path / "song.mp3")


def test_why_no_song_can_be_made(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(offers, "is_enabled", lambda: False)
    assert music.why_no_songs() == offers.NOT_INSTALLED
    monkeypatch.setattr(offers, "is_enabled", lambda: True)
    assert music.why_no_songs() == ""
    monkeypatch.setitem(engines.ENGINES, "fake", engines.ENGINES["fake"].model_copy(update={"owner_only": True}))
    assert (music.why_no_songs(), "Only the owner" in music.why_no_songs("user:guest")) == ("", True)


def test_copies_say_whose_link_belongs_beside_them(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Also when the song they were made from is gone, and when another engine was chosen since."""
    plain = engines.ENGINES["fake"]
    monkeypatch.setitem(engines.ENGINES, "fake",
                        plain.model_copy(update={"credit": "Makers", "credit_url": "https://makers.example"}))

    def links(*made_with: str, library: bool = False) -> list[str]:
        return [credit.url for credit in music.credits_for(made_with, library=library)]

    assert links("Made with AI. Makers") == ["https://makers.example"]
    assert links("Made with AI. Music engine: Another", "") == links() == []
    monkeypatch.setattr(offers, "is_enabled", lambda: True)
    assert links(library=True) == ["https://makers.example"], "where songs are made with it"
    monkeypatch.setattr(offers, "selected_engine", lambda: plain)
    assert links(library=True) == []
    asked = music.ask_for_song(SONG, count=1)
    studio.work_all()
    assert links(library=True) == ["https://makers.example"], "a take can be heard before it is kept"
    music.keep_take(asked.id, 1)
    assert links(library=True) == ["https://makers.example"]
