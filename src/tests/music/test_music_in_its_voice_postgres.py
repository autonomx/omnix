"""Songs that follow a recording and are then sung in its very voice, on PostgreSQL with stand-ins for both models."""
from __future__ import annotations

import os
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from app.gpu.lock import GpuTaken
from app.platform.music import files, layer_jobs, service, singer_jobs, takes
from app.platform.music.contracts import EngineUnavailable, RunStatus
from app.platform.music.inputs import ChangeSinger, CoverSong, CreateSong, RedoPart
from app.platform.music.service import transaction
from app.platform.music.singer_jobs import OTHER_TAKES
from app.platform.music.stages import FOR_ITS_VOICE, GOES_ON
from app.platform.music.voices import MAY_BE_A_PERSON, PERSONS_VOICE, of_a_person

from .test_music_layers_postgres import Separator, separator
from .test_music_singer_postgres import _as_upload, _made, _song, _sound, _take

__all__ = ["separator"]

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]

LYRICS = "[Verse]\nA line"


def _ask(studio: Any, voice: Any, key: str = "both-1", count: int = 1, **more: Any) -> Any:
    return takes.submit(*studio.where, CreateSong(**{
        "form_key": f"form-{key}", "title": key, "style": "folk", "lyrics": LYRICS, "length_seconds": 20,
        "sounds_like": voice.id, "in_its_voice": True, **more}), count=count)


def _takes(studio: Any, request: Any) -> list[Any]:
    return takes.get_request(*studio.where, request.id).takes


def _row(studio: Any, request: Any, number: int = 1) -> dict[str, Any]:
    with transaction(studio.where[0]) as repository:
        [row] = [take for take in repository.takes(studio.where[1], [request.id]) if take["number"] == number]
    return row


def _assets(studio: Any) -> set[str]:
    """The sounds that are kept for the workspace."""
    with studio.database.transaction() as connection:
        rows = connection.execute("SELECT id FROM omnix_assets WHERE workspace_id = %s AND lifecycle_status <> 'deleted'",
                                  (studio.context.workspace_id,)).fetchall()
    return {row[0] for row in rows}


def test_what_can_be_asked_for() -> None:
    with pytest.raises(ValidationError, match="Choose the recording"):
        CreateSong(form_key="form-both", style="folk", lyrics=LYRICS, in_its_voice=True)
    with pytest.raises(ValidationError, match="Nobody sings"):
        CoverSong(form_key="form-both", operation="cover", source_version_id="one", style="folk", instrumental=True,
                  sounds_like="two", in_its_voice=True)


def test_all_takes_are_made_first_and_then_sung(studio: Any, separator: Separator) -> None:
    voice = _song(studio)
    request = _ask(studio, voice, count=2)
    studio.work()
    first, second = _takes(studio, request)
    # It has its music, and isn't offered before its voice is there too.
    assert (first.state, first.stage, first.audio_url) == ("waiting", FOR_ITS_VOICE, None) and second.state == "waiting"
    music = _row(studio, request)["audio_asset_id"]
    made = _sound(music)
    first_job = _row(studio, request)["job_id"]
    studio.work(held=_row(studio, request, 2)["job_id"])
    # The model that makes the music stays on the card until the other take is made.
    assert _takes(studio, request)[0].stage == OTHER_TAKES and not separator.asked and not studio.engine.sung
    studio.work(held=first_job)
    studio.work_all()
    assert [take.state for take in _takes(studio, request)] == ["ready", "ready"]
    assert [run.key for run in studio.engine.started[-2:]] and len(studio.engine.sung) == 2
    # The sound without the new voice is gone.
    assert music not in _assets(studio) and _row(studio, request)["audio_asset_id"] in _assets(studio)
    song = _made(studio, request)
    assert (song.kind, song.engine["id"], song.engine["sounds_like"]) == ("create", "fake", voice.id)
    assert (song.engine["singer"], song.engine["singer_title"]) == (voice.id, "song-one")
    assert np.allclose(_sound(song.audio_asset_id), made * 0.8, atol=4)
    # A song that Omnix made up its singer for can lend its voice on.
    assert not takes.voice_in(*studio.where, song.id).of_a_person


def test_one_waits_for_no_music_when_the_model_was_put_away(studio: Any, separator: Separator) -> None:
    request = _ask(studio, _song(studio), count=2)
    studio.work()
    studio.engine.unload()
    studio.work(held=_row(studio, request, 2)["job_id"])
    assert [take.state for take in _takes(studio, request)] == ["ready", "waiting"]


def test_a_cover_is_sung_in_the_voice_too(studio: Any, separator: Separator) -> None:
    voice, source = _song(studio), _song(studio, "song-two")
    request = takes.submit(*studio.where, CoverSong(
        form_key="form-cover", operation="cover", source_version_id=source.id, style="rock", lyrics=LYRICS,
        sounds_like=voice.id, in_its_voice=True), count=1)
    studio.work_all()
    song = _made(studio, request)
    assert (song.kind, song.parent_version_id, song.engine["singer"]) == ("cover", source.id, voice.id)


def test_a_persons_voice_needs_their_agreement(studio: Any, separator: Separator) -> None:
    voice = _song(studio)
    _as_upload(studio, voice.id)
    with pytest.raises(service.MusicConflict) as refused:
        _ask(studio, voice)
    assert refused.value.code == "music_voice_not_confirmed" and not studio.engine.sung
    request = _ask(studio, voice, voice_confirmed=True)
    studio.work_all()
    song = _made(studio, request)
    assert song.engine[PERSONS_VOICE]["confirmed_by"] == studio.where[1].user_id
    assert takes.voice_in(*studio.where, song.id).of_a_person


def _separation_fails(studio: Any, separator: Separator) -> None:
    from app.platform.voice.contracts import AudioToolRequestError

    separator.trouble = AudioToolRequestError("The voice couldn't be taken out.")


def _no_singer(studio: Any, separator: Separator) -> None:
    studio.engine.no_singer = "Install the singer in Models."


def _the_run_fails(studio: Any, separator: Separator) -> None:
    studio.engine.fail_with = ("singer_too_short", "There is too little singing.")


@pytest.mark.parametrize(("happens", "said"), [
    (_separation_fails, "The voice couldn't be taken out."), (_no_singer, "Install the singer in Models."),
    (_the_run_fails, "There is too little singing."),
])
def test_a_take_whose_voice_cannot_be_changed_stays_as_it_was_made(studio: Any, separator: Separator, happens: Any,
                                                                   said: str) -> None:
    request = _ask(studio, _song(studio))
    studio.work()
    music = _row(studio, request)["audio_asset_id"]
    happens(studio, separator)
    studio.work_all()
    take = _take(studio, request)
    assert (take.state, take.voice_not_changed, take.error_message) == ("ready", said, "") and take.audio_url
    song = _made(studio, request)
    assert song.audio_asset_id == music and "singer" not in song.engine


def test_a_voice_that_is_gone_leaves_the_take_as_made(studio: Any, separator: Separator) -> None:
    voice = _song(studio)
    request, other = _ask(studio, voice), _ask(studio, voice, "both-2")
    studio.work()
    studio.work(held=_row(studio, request)["job_id"])
    files.local_file(voice.audio_asset_id).unlink()
    studio.work(held=_row(studio, other)["job_id"])
    assert "is missing" in _take(studio, request).voice_not_changed
    service.update_song(*studio.where, voice.song_id, {"binned": True})
    studio.work_all()
    take = _take(studio, other)
    assert take.state == "ready" and "trash" in take.voice_not_changed


def test_a_take_whose_own_music_is_gone_has_failed(studio: Any, separator: Separator) -> None:
    request = _ask(studio, _song(studio))
    studio.work()
    files.local_file(_row(studio, request)["audio_asset_id"]).unlink()
    studio.work_all()
    assert (_take(studio, request).state, _take(studio, request).error_code) == ("failed", "music_source_gone")


def _no_audio_service(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.voice.contracts import AudioServiceClient

    monkeypatch.setattr(layer_jobs, "client_factory", AudioServiceClient)
    monkeypatch.setattr(layer_jobs, "audio_service_url", lambda: "")
    monkeypatch.setattr("app.platform.voice.audio_service.audio_service_url", lambda: "")


def test_without_an_audio_service_nobody_waits_for_it(studio: Any, separator: Separator,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import routes

    voice, song = _song(studio), _song(studio, "song")
    monkeypatch.setattr(routes, "default_engine", lambda: studio.engine)
    assert routes.engine().health.singer.installed
    _no_audio_service(monkeypatch)
    standing = routes.engine().health.singer
    assert (standing.installed, standing.missing) == (False, layer_jobs.NOT_SET_UP)
    both = _ask(studio, voice)
    other = takes.submit(*studio.where, ChangeSinger(
        form_key="form-sing-1", operation="singer", source_version_id=song.id, singer_version_id=voice.id))
    studio.work_all()
    take = _take(studio, both)
    assert (take.state, take.voice_not_changed) == ("ready", layer_jobs.NOT_SET_UP) and take.audio_url
    failed = _take(studio, other)
    assert (failed.state, failed.error_message) == ("failed", layer_jobs.NOT_SET_UP)


def test_a_take_that_waits_for_its_voice_can_stay_as_it_was_made(studio: Any, separator: Separator) -> None:
    from app.platform.voice.contracts import AudioServiceUnavailable

    request = _ask(studio, _song(studio))
    with pytest.raises(service.MusicConflict, match="isn't made yet"):
        takes.leave_as_made(*studio.where, request.id, 1)
    assert not _take(studio, request).music_made
    studio.work()
    music = _row(studio, request)["audio_asset_id"]
    separator.trouble = AudioServiceUnavailable("The audio service is not answering")
    studio.work()
    waits = _take(studio, request)
    assert (waits.state, waits.music_made, waits.audio_url) == ("waiting", True, None)
    for _ in range(2):  # a double click loses nothing
        [take] = takes.leave_as_made(*studio.where, request.id, 1).takes
        assert (take.state, take.music_made, take.voice_not_changed) == ("ready", False, takes.VOICE_STOPPED)
    separator.trouble = None
    studio.work_all()
    assert not studio.engine.sung and _made(studio, request).audio_asset_id == music


@pytest.mark.parametrize("ends", ["leave", "drop", "dismiss"])
def test_a_run_that_no_job_follows_is_stopped_with_its_take(studio: Any, separator: Separator,
                                                            monkeypatch: pytest.MonkeyPatch, ends: str) -> None:
    request = _ask(studio, _song(studio))
    studio.work()
    studio.engine.hold.clear()

    def lost(*_: Any, **__: Any) -> Any:
        raise EngineUnavailable("The music service is not answering")

    monkeypatch.setattr(singer_jobs.Work, "follow", lost)
    studio.work()
    key = f"{request.id}:1:voice"
    assert studio.engine.runs[key].state == "running" and _take(studio, request).state == "waiting"
    {"leave": lambda: takes.leave_as_made(*studio.where, request.id, 1),
     "drop": lambda: takes.drop_take(*studio.where, request.id, 1),
     "dismiss": lambda: takes.dismiss(*studio.where, request.id)}[ends]()
    assert studio.engine.runs[key].state == "ended"


def test_a_run_left_by_a_worker_that_stopped_is_ended_by_the_next_attempt(studio: Any, separator: Separator,
                                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    request = _ask(studio, _song(studio))
    studio.work()
    key = f"{request.id}:1:voice"
    monkeypatch.setattr(takes, "cancel_jobs", lambda _: None)
    monkeypatch.setattr(takes, "_stop_singing", lambda _: None)
    takes.leave_as_made(*studio.where, request.id, 1)
    studio.engine.runs[key] = RunStatus(key=key, state="running")
    studio.work_all()
    assert studio.engine.runs[key].state == "ended" and _take(studio, request).state == "ready"


def test_a_take_left_as_made_while_the_voices_are_taken_out(studio: Any, separator: Separator) -> None:
    request = _ask(studio, _song(studio))
    studio.work()
    music = _row(studio, request)["audio_asset_id"]
    separator.before = lambda: takes.leave_as_made(*studio.where, request.id, 1)
    studio.work_all()
    assert _take(studio, request).state == "ready" and not studio.engine.sung
    assert _made(studio, request).audio_asset_id == music


@pytest.mark.parametrize("given_up", ["drop", "dismiss"])
def test_given_up_before_its_voice_nothing_is_left(studio: Any, separator: Separator, given_up: str) -> None:
    voice = _song(studio)
    before = _assets(studio)
    request = _ask(studio, voice)
    studio.work()
    assert _assets(studio) - before
    if given_up == "drop":
        takes.drop_take(*studio.where, request.id, 1)
    else:
        takes.dismiss(*studio.where, request.id)
    studio.work_all()
    assert _assets(studio) == before and not studio.engine.sung


def test_given_up_while_the_voices_are_taken_out(studio: Any, separator: Separator) -> None:
    voice = _song(studio)
    before = _assets(studio)
    request = _ask(studio, voice)
    studio.work()
    separator.before = lambda: takes.drop_take(*studio.where, request.id, 1)
    studio.work_all()
    assert _assets(studio) == before and not studio.engine.sung and len(separator.asked) == 1


@pytest.mark.parametrize("ends", ["cancelled", "failed"])
def test_when_its_job_has_ended_the_take_is_as_made(studio: Any, separator: Separator, ends: str) -> None:
    request = _ask(studio, _song(studio))
    studio.work()
    job = _row(studio, request)["job_id"]
    if ends == "cancelled":
        takes.cancel_jobs([job])
    else:
        with studio.database.transaction() as connection:
            connection.execute("UPDATE omnix_jobs SET status = 'failed' WHERE id = %s", (job,))
    take = _take(studio, request)
    said = takes.VOICE_STOPPED if ends == "cancelled" else takes.VOICE_LOST
    assert (take.state, take.voice_not_changed) == ("ready", said) and take.audio_url


def test_a_worker_that_stopped_before_the_voice_was_asked_for(studio: Any, separator: Separator,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    request = _ask(studio, _song(studio))
    made_by = _row(studio, request)["job_id"]
    start = takes.start_singing

    class Killed(BaseException):
        pass

    def killed(*_: Any) -> None:
        raise Killed

    monkeypatch.setattr(takes, "start_singing", killed)
    with pytest.raises(Killed):
        studio.work()
    monkeypatch.setattr(takes, "start_singing", start)
    row = _row(studio, request)
    assert row["audio_asset_id"] and row["job_id"] == made_by
    runs = len(studio.engine.started)
    with studio.database.transaction() as connection:
        connection.execute("UPDATE omnix_jobs SET status = 'queued', lease_owner = NULL, lease_expires_at = NULL "
                           "WHERE id = %s", (made_by,))
    studio.work_all()
    assert _take(studio, request).state == "ready" and len(studio.engine.started) == runs
    assert len(studio.engine.sung) == 1 and "singer" in _made(studio, request).engine


def test_it_waits_and_says_for_what(studio: Any, separator: Separator) -> None:
    request = _ask(studio, _song(studio))
    studio.work()
    separator.trouble = GpuTaken()
    studio.work()
    assert _take(studio, request).state == "waiting"
    separator.trouble = None
    studio.engine.hold.clear()
    ends = studio.engine.sing

    def lost(*args: Any, **kwargs: Any) -> Any:
        status = ends(*args, **kwargs)
        studio.engine.cancel(args[0])
        studio.engine.runs[args[0]] = studio.engine.runs[args[0]].model_copy(update={"message": ""})
        return status

    studio.engine.sing = lost
    studio.work()
    assert (_take(studio, request).state, _take(studio, request).stage) == ("waiting", GOES_ON)
    studio.engine.sing = ends
    studio.engine.hold.set()
    studio.work_all()
    assert _take(studio, request).state == "ready"


def test_the_card_is_held_from_the_first_voice_to_the_start(studio: Any, separator: Separator,
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    from contextlib import contextmanager

    seen: list[str] = []

    @contextmanager
    def held(by: str) -> Any:
        seen.append(f"{by} begins")
        yield
        seen.append(f"{by} ends")

    monkeypatch.setattr(singer_jobs, "gpu_job", held)
    separator.before = lambda: seen.append("voices")
    sing = studio.engine.sing
    monkeypatch.setattr(studio.engine, "sing", lambda *args, **more: (seen.append("sing"), sing(*args, **more))[1])
    song, singer = _song(studio), _song(studio, "song-two")
    request = takes.submit(*studio.where, ChangeSinger(form_key="form-sing", operation="singer",
                                                       source_version_id=song.id, singer_version_id=singer.id))
    studio.work_all()
    assert _take(studio, request).state == "ready"
    assert seen == ["singer begins", "voices", "voices", "sing", "singer ends"]


def test_a_run_that_cannot_be_used_is_thrown_away(studio: Any, separator: Separator,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import audio

    request = _ask(studio, _song(studio))
    studio.work()
    collected: list[str] = []
    monkeypatch.setattr(studio.engine, "collected", collected.append)

    def another_length(*_: Any) -> Any:
        raise audio.AudioProblem("The new voice isn't as long as the song.")

    monkeypatch.setattr(singer_jobs, "replaced", another_length)
    studio.work_all()
    assert "isn't as long" in _take(studio, request).voice_not_changed
    assert collected == [studio.engine.sung[0][0]]


def test_what_followed_a_persons_recording_counts_as_their_voice() -> None:
    person, nobody = ("create", {MAY_BE_A_PERSON: True}), ("cover", {MAY_BE_A_PERSON: False, "sounds_like": "one"})
    assert of_a_person([("trim", {}), person]) and not of_a_person([nobody])
    # Songs from before the mark can't say it.
    assert of_a_person([("create", {"sounds_like": "one"})]) and of_a_person([("cover", {"trained_style": "one"})])
    assert not of_a_person([("singer", {}), person]) and not of_a_person([("create", {"singer": "one", MAY_BE_A_PERSON: True})])


def test_a_voice_cannot_be_borrowed_through_a_song_that_followed_it(studio: Any, separator: Separator) -> None:
    theirs, plain, song = _song(studio), _song(studio, "song-two"), _song(studio, "song-three")
    _as_upload(studio, theirs.id)

    def follows(recording: Any, key: str) -> Any:
        request = _ask(studio, recording, key, in_its_voice=False)
        studio.work_all()
        return _made(studio, request)

    close, free = follows(theirs, "follows-1"), follows(plain, "follows-2")
    assert takes.voice_in(*studio.where, close.id).of_a_person and not takes.voice_in(*studio.where, free.id).of_a_person
    further = follows(close, "follows-3")
    redo = takes.submit(*studio.where, RedoPart(form_key="form-redo", operation="redo", source_version_id=close.id,
                                                start=48000 * 5, end=48000 * 12), count=1)
    studio.work_all()
    for borrowed in (close, further, _made(studio, redo)):
        with pytest.raises(service.MusicConflict) as refused:
            takes.submit(*studio.where, ChangeSinger(form_key="form-borrow", operation="singer",
                                                     source_version_id=song.id, singer_version_id=borrowed.id))
        assert refused.value.code == "music_voice_not_confirmed"
