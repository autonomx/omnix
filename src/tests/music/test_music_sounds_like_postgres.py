"""Songs that should sound like a recording in the library, on PostgreSQL with the fake engine."""
from __future__ import annotations

import os
from typing import Any

import pytest

from app.assets import default_asset_store
from app.platform.music import engines, files, service, takes
from app.platform.music.contracts import MusicRequest, MusicVersion, samples
from app.platform.music.inputs import AnalyzeSong, CoverSong, CreateSong, RedoPart

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]


def ask(studio: Any, key: str, **more: Any) -> MusicRequest:
    return takes.submit(*studio.where, CreateSong(
        form_key=f"form-{key}", title=key, style="folk", lyrics="[Verse]\nA line", length_seconds=20, **more), count=1)


def made(studio: Any, request: MusicRequest) -> MusicVersion:
    studio.work_all()
    return takes.keep(*studio.where, request.id, 1).detail.versions[0]


@pytest.fixture
def recording(studio: Any) -> MusicVersion:
    return made(studio, ask(studio, "recording"))


def test_a_song_follows_a_recording_and_says_which(studio: Any, recording: MusicVersion) -> None:
    song = made(studio, ask(studio, "song-one", sounds_like=recording.id))
    run = studio.engine.started[-1]
    assert run.sounds_like
    assert studio.engine.references[run.key] == files.local_file(recording.audio_asset_id).read_bytes()
    assert (song.engine["sounds_like"], song.engine["sounds_like_title"]) == (recording.id, "recording")
    asset = default_asset_store().get_asset(song.audio_asset_id)
    assert asset is not None and asset.parent_asset_ids == [recording.audio_asset_id]

    cover = takes.submit(*studio.where, CoverSong(
        form_key="form-cover", operation="cover", source_version_id=song.id, style="rock", instrumental=True,
        sounds_like=recording.id), count=1)
    studio.work_all()
    assert cover.source_version_id == song.id and studio.engine.started[-1].sounds_like
    # A change to the song sounds like the song around it.
    takes.submit(*studio.where, RedoPart(form_key="form-redo", operation="redo", source_version_id=song.id,
                                         start=samples(5), end=samples(12)), count=1)
    studio.work_all()
    assert studio.engine.started[-1].operation == "redo" and not studio.engine.started[-1].sounds_like


def test_without_a_style_the_recording_leads_and_the_song_says_what_was_heard(studio: Any, recording: MusicVersion) -> None:
    where = {"form_key": "form-lead", "sounds_like": recording.id}
    song = made(studio, takes.submit(*studio.where, CreateSong(**where, instrumental=True), count=1))
    assert studio.engine.started[-1].style == "" and song.style == "as the recording"
    takes.submit(*studio.where, CoverSong(form_key="form-lead-2", operation="cover", source_version_id=song.id,
                                          lyrics="One line", singer="male", sounds_like=recording.id), count=1)
    studio.work_all()
    assert studio.engine.started[-1].style == "" and studio.engine.started[-1].singer == "male"
    takes.submit(*studio.where, CoverSong(form_key="form-lead-3", operation="cover", source_version_id=song.id,
                                          lyrics="One line", singer="male", style="slow folk, female voice"), count=1)
    studio.work_all()
    assert studio.engine.started[-1].style == "slow folk, male voice"
    with pytest.raises(ValueError, match="Describe the style"):
        CoverSong(form_key="form-lead-3", operation="cover", source_version_id=song.id, instrumental=True)
    with pytest.raises(ValueError, match="Describe the style"):
        CreateSong(form_key="form-lead-4", instrumental=True)


def test_what_was_heard_in_a_recording_stays_known(studio: Any, recording: MusicVersion, monkeypatch: pytest.MonkeyPatch) -> None:
    def heard() -> str:
        return service.heard_in(*studio.where, recording.id).style

    # Its own style is all that is known until an engine has listened to it.
    assert heard() == "folk"
    made(studio, ask(studio, "leaning", sounds_like=recording.id))
    assert heard() == "folk"
    made(studio, takes.submit(*studio.where, CreateSong(form_key="form-led", sounds_like=recording.id, instrumental=True), count=1))
    assert heard() == "as the recording"
    reading = takes.submit(*studio.where, AnalyzeSong(
        form_key="form-read", operation="analyze", source_version_id=recording.id), count=1)
    studio.work_all()
    assert takes.get_request(*studio.where, reading.id).takes[0].analysis.style == "test tones, slow and plain"
    assert heard() == "test tones, slow and plain"
    takes.dismiss(*studio.where, reading.id)
    assert reading.id not in [request.id for request in takes.list_requests(*studio.where)]
    assert heard() == "test tones, slow and plain"
    with pytest.raises(service.MusicNotFound):
        service.heard_in(*studio.where, "version:none")


def test_a_recording_that_is_gone_is_said_at_once_or_by_the_take(studio: Any, recording: MusicVersion) -> None:
    waiting = ask(studio, "song-two", sounds_like=recording.id)
    service.update_song(*studio.where, recording.song_id, {"binned": True})
    with pytest.raises(service.MusicConflict, match="to sound like is in the trash"):
        ask(studio, "song-three", sounds_like=recording.id)
    service.delete_song(*studio.where, recording.song_id)
    with pytest.raises(service.MusicConflict) as refused:
        ask(studio, "song-four", sounds_like=recording.id)
    assert refused.value.code == "music_reference_gone"
    studio.work_all()
    (take,) = takes.get_request(*studio.where, waiting.id).takes
    assert take.state == "failed" and "isn't there any more" in take.error_message
    assert len(studio.engine.started) == 1


def test_an_engine_without_ears_refuses(studio: Any, recording: MusicVersion, monkeypatch: pytest.MonkeyPatch) -> None:
    deaf = engines.ENGINES["fake"].model_copy(update={"sounds_like": False})
    monkeypatch.setattr(takes, "selected_engine", lambda: deaf)
    with pytest.raises(ValueError, match="can't follow"):
        ask(studio, "song-five", sounds_like=recording.id)
