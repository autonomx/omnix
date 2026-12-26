"""What an engine's licence keeps from teaching is known again: in a song that follows it, and in its file uploaded anew."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.platform.music import audio, engines, service, styles, takes, teaching
from app.platform.music.carried import carry
from app.platform.music.contracts import SAMPLE_RATE, MusicVersion
from app.platform.music.engines import FLASH_ENGINE
from app.platform.music.fake_engine import tones
from app.platform.music.inputs import CoverSong

from .test_music_api_postgres import client  # noqa: F401 - the fixture
from .test_music_styles_postgres import asked_for, song

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]


def refused_as_teacher(studio: Any, version: MusicVersion, others: list[MusicVersion]) -> str:
    with pytest.raises(service.MusicConflict) as refused:
        styles.learn(*studio.where, asked_for([version, *others]))
    assert refused.value.code == "music_style_not_allowed"
    return str(refused.value)


def test_what_sounds_like_such_a_song_teaches_nobody_either(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    with monkeypatch.context() as closed:
        closed.setitem(engines.ENGINES, "fake", engines.ENGINES["fake"].model_copy(update={"outputs_may_teach": False}))
        theirs = song(studio, 0)
        following = song(studio, 1, sounds_like=theirs.id)
    assert following.engine["not_for_teaching"] == "fake"
    others = [song(studio, number) for number in (2, 3)]
    assert all("not_for_teaching" not in each.engine for each in others)
    # The mark counts by itself, also after a chain of songs and when the first of them is gone.
    service.update_song(*studio.where, theirs.song_id, {"binned": True})
    service.delete_song(*studio.where, theirs.song_id)
    second = song(studio, 4, sounds_like=following.id)
    cover = takes.submit(*studio.where, CoverSong(form_key="form-cover", operation="cover", source_version_id=second.id,
                                                  style="rock", instrumental=True), count=1)
    studio.work_all()
    covered = next(each for each in takes.keep(*studio.where, cover.id, 1).detail.versions if each.kind == "cover")
    for version in (following, second, covered):
        assert "Test tones" in refused_as_teacher(studio, version, others)
    assert styles.learn(*studio.where, asked_for([song(studio, 5), *others])).state == "waiting"


def uploaded(client: TestClient, studio: Any, path: Path) -> MusicVersion:  # noqa: F811
    asked = client.post("/api/music/uploads", content=path.read_bytes(), params={
        "form_key": f"form-upload-{path.stem}", "file_name": path.name, "rights_confirmed": True})
    assert asked.status_code == 202, asked.text
    studio.work_all()
    found = next(each for each in client.get("/api/music/songs").json()["items"] if each["title"] == path.stem)
    return service.get_song(*studio.where, found["id"]).versions[0]


def test_an_engines_song_is_known_when_its_file_comes_back(client: TestClient, studio: Any, tmp_path: Path) -> None:  # noqa: F811
    sound = tones(SAMPLE_RATE * 25, 3)
    said = f"Made with AI. ACE Music. {teaching.note(FLASH_ENGINE)}"
    plain, kept = tmp_path / "plain.flac", tmp_path / "kept.flac"
    audio.write(plain, sound)
    audio.write(kept, sound)
    carry(kept, b"what it remembers")
    assert teaching.forbidding_in_file(plain) == ""
    others = []
    for name in ("one", "two"):
        path = tmp_path / f"{name}.flac"
        audio.write(path, sound)
        others.append(uploaded(client, studio, path))
        assert others[-1].engine == {}
    known = [kept]
    for kind in ("flac", "wav", "mp3"):
        path = tmp_path / f"export-{kind}.{kind}"
        audio.encode(sound, path, kind, comment=said)
        known.append(path)
    for path in known:
        assert teaching.forbidding_in_file(path) == FLASH_ENGINE, path.name
        version = uploaded(client, studio, path)
        assert version.engine == {"not_for_teaching": FLASH_ENGINE}
        assert "ACE Music v1 Flash" in refused_as_teacher(studio, version, others)
    assert FLASH_ENGINE in _used(studio)


def _used(studio: Any) -> list[str]:
    with service.transaction(studio.database) as repository:
        return list(repository.engines_used(studio.context))


def test_a_long_recording_can_be_uploaded_whatever_the_engine_makes(monkeypatch: pytest.MonkeyPatch) -> None:
    longest = engines.ENGINES[engines.DEFAULT_ENGINE].longest_seconds
    monkeypatch.setenv("OMNIX_MUSIC_ENGINE", FLASH_ENGINE)
    assert engines.selected_engine().longest_seconds < longest
    assert engines.longest_upload_seconds(engines.selected_engine()) == longest
