"""Songs that should sound like a recording in the library, on PostgreSQL with the fake engine."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import psycopg
import pytest

from app.assets import default_asset_store
from app.platform.music import engines, files, heard, service, takes
from app.platform.music.contracts import MusicRequest, MusicVersion, samples
from app.platform.music.inputs import AnalyzeSong, CoverSong, CreateSong, RedoPart
from tests.support.database import admin_database_url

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
    assert studio.engine.started[-1].style == "Male lead vocal. as the recording" and studio.engine.started[-1].singer == "male"
    takes.submit(*studio.where, CoverSong(form_key="form-lead-3", operation="cover", source_version_id=song.id,
                                          lyrics="One line", singer="male", style="slow folk, female voice"), count=1)
    studio.work_all()
    assert studio.engine.started[-1].style == "slow folk, male voice"
    with pytest.raises(ValueError, match="Describe the style"):
        CoverSong(form_key="form-lead-3", operation="cover", source_version_id=song.id, instrumental=True)
    with pytest.raises(ValueError, match="Describe the style"):
        CreateSong(form_key="form-lead-4", instrumental=True)


def test_a_recording_is_heard_once_and_every_song_follows_that(studio: Any, recording: MusicVersion) -> None:
    def known() -> tuple[str, bool, bool]:
        found = heard.heard_in(*studio.where, recording.id)
        return found.style, found.saved, found.edited

    def led(key: str) -> Any:
        made(studio, takes.submit(*studio.where, CreateSong(form_key=f"form-{key}", sounds_like=recording.id,
                                                            instrumental=True), count=1))
        return studio.engine.started[-1]

    # Its own style is all that is known until an engine has listened to it.
    assert known() == ("folk", False, False)
    made(studio, ask(studio, "leaning", sounds_like=recording.id))
    assert known() == ("folk", False, False)
    assert led("led-1").style == ""
    assert known() == ("as the recording", True, False)
    # The next one is made from what is kept, and still from the recording.
    run = led("led-2")
    assert (run.style, run.tempo, run.musical_key, run.sounds_like) == ("as the recording", 90.0, "D minor", True)
    # The owner's words come first, and stay when a reading of the song hears something else.
    assert heard.describe(*studio.where, recording.id, " slow lute,\n male voice ").style == "slow lute, male voice"
    assert known() == ("slow lute, male voice", True, True)
    assert led("led-3").style == "slow lute, male voice"

    def read(key: str, **more: Any) -> str:
        request = takes.submit(*studio.where, AnalyzeSong(form_key=f"form-{key}", operation="analyze",
                                                          source_version_id=recording.id, **more), count=1)
        studio.work_all()
        assert takes.get_request(*studio.where, request.id).takes[0].analysis.style == "test tones, slow and plain"
        return request.id

    read("read-1")
    assert known() == ("slow lute, male voice", True, True)
    reading = read("read-2", describe_anew=True)
    assert known() == ("test tones, slow and plain", True, False)
    takes.dismiss(*studio.where, reading)
    assert reading not in [request.id for request in takes.list_requests(*studio.where)]
    assert known() == ("test tones, slow and plain", True, False)
    # Forgotten, the next song listens anew.
    assert heard.describe(*studio.where, recording.id, " ").saved is False
    assert led("led-4").style == ""
    with pytest.raises(service.MusicNotFound):
        heard.heard_in(*studio.where, "version:none")


def test_what_was_heard_before_is_carried_over(studio: Any, recording: MusicVersion) -> None:
    from app.persistence.tenant_scope import system_scope

    other = made(studio, ask(studio, "other"))
    for key, version in (("one", recording), ("two", other)):
        takes.submit(*studio.where, CreateSong(form_key=f"form-{key}", sounds_like=version.id, instrumental=True), count=1)
    takes.submit(*studio.where, AnalyzeSong(form_key="form-read", operation="analyze", source_version_id=other.id), count=1)
    studio.work_all()
    path = Path(service.__file__).parent / "migrations" / "0252_music_heard_recordings.sql"
    with system_scope("identity.provision"), studio.database.transaction() as connection:
        connection.execute("UPDATE omnix_music_versions SET heard = '{}' WHERE workspace_id = %s",
                           (studio.context.workspace_id,))
    with psycopg.connect(admin_database_url()) as connection:  # a migration runs as the tables' owner
        connection.execute(path.read_text(encoding="utf-8"))
    assert heard.heard_in(*studio.where, recording.id).style == "as the recording"
    kept = heard.heard_in(*studio.where, other.id)
    assert (kept.style, kept.saved, kept.edited) == ("test tones, slow and plain", True, False)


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
