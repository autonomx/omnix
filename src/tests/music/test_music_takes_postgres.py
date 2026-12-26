"""Takes from asking to keeping, on PostgreSQL with the fake engine."""
from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.assets import default_asset_store
from app.platform.music import audio, files, service, takes
from app.platform.music.contracts import SAMPLE_RATE, MusicRequest, RunStatus, samples
from app.platform.music.fake_engine import tones
from app.platform.music.inputs import ContinueSong, CreateSong, RedoPart, TrimSong
from app.runtime.ffmpeg import ffmpeg_binary

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]
LYRICS = "[Verse 1]\nRain on the harbour\nLights in the bay\n[Chorus]\nCarry me over\nCarry me home"


def ask(studio: Any, key: str = "form-0001", **more: Any) -> MusicRequest:
    return takes.submit(*studio.where, CreateSong(form_key=key, style="folk, warm", lyrics=LYRICS, language="en",
                                                 length_seconds=40, **more))


def kept(studio: Any) -> Any:
    request = ask(studio)
    studio.work_all()
    return takes.keep(*studio.where, request.id, 1)


def sound(asset_url: str | None) -> Any:
    assert asset_url
    return audio.read(files.local_file(asset_url.split("/api/assets/")[1].split("/")[0].replace("%3A", ":")))


def test_a_form_sent_twice_makes_two_takes_once(studio: Any) -> None:
    first, again = ask(studio), ask(studio)
    assert first.id == again.id
    assert [take.queue_place for take in again.takes] == [1, 2]
    assert studio.work_all() == 2
    ready = takes.get_request(*studio.where, first.id)
    assert [take.state for take in ready.takes] == ["ready", "ready"]
    assert ready.takes[0].seed != ready.takes[1].seed
    assert ready.takes[0].length_samples == samples(40)
    assert len(studio.engine.started) == 2


def test_two_more_is_not_four_on_a_double_click(studio: Any) -> None:
    request = ask(studio)
    takes.more_takes(*studio.where, request.id, 2)
    assert len(takes.more_takes(*studio.where, request.id, 2).takes) == 4


def test_the_owner_says_how_many_takes(studio: Any) -> None:
    request = takes.submit(*studio.where, CreateSong(form_key="form-0001", style="folk", lyrics="A line"), count=5)
    assert len(request.takes) == 5
    assert len(takes.more_takes(*studio.where, request.id, 5, 1).takes) == 6
    # Up to the most a request may have, and then no more.
    for shown in (6, 14):
        request = takes.more_takes(*studio.where, request.id, shown, 8)
    assert len(request.takes) == takes.MOST_TAKES
    with pytest.raises(service.MusicConflict):
        takes.more_takes(*studio.where, request.id, takes.MOST_TAKES, 1)


def test_a_take_waits_for_the_engine_without_losing_an_attempt(studio: Any) -> None:
    studio.engine.ready = False
    request = ask(studio)
    for _ in range(5):
        job = studio.work()
        assert job is not None and job.status == "queued"
    waiting = takes.get_request(*studio.where, request.id).takes[0]
    assert (waiting.state, waiting.stage) == ("waiting", "Waiting for the graphics card")
    studio.engine.ready = True
    studio.work_all()
    assert takes.get_request(*studio.where, request.id).takes[0].state == "ready"


def _wait(studio: Any) -> str:
    """A form whose first take found no engine and asked for the graphics card."""
    studio.engine.ready = False
    request = ask(studio)
    studio.work()
    return request.id


def test_a_waiting_take_says_what_the_voice_waits_for_and_can_be_made_now(studio: Any) -> None:
    from app.persistence import tts_music_turns

    request_id = _wait(studio)
    take = takes.get_request(*studio.where, request_id).takes[0]
    asked = tts_music_turns.music_requests([take.job_id])[take.job_id]
    assert asked.status == "pending" and asked.seconds == 40
    tts_music_turns.say_music_waits("making", "Waiting for the take before it")
    before_its_job_looks = takes.get_request(*studio.where, request_id).takes[0]
    assert (before_its_job_looks.waits_for, before_its_job_looks.stage) == ("making", "Waiting for the take before it")
    tts_music_turns.say_music_waits("quiet", "Waits until nobody has spoken for 3 minutes")
    studio.work()
    first, second = takes.get_request(*studio.where, request_id).takes
    assert (first.waits_for, first.stage) == ("quiet", "Waits until nobody has spoken for 3 minutes")
    assert asked.make_now_seconds is None
    takes.make_now(*studio.where, request_id)
    after = tts_music_turns.music_requests([first.job_id, second.job_id])
    assert after and all(row.make_now_seconds is not None for row in after.values())


def test_a_song_too_big_for_the_card_fails_and_says_so(studio: Any) -> None:
    from app.persistence import tts_music_turns

    request_id = _wait(studio)
    take = takes.get_request(*studio.where, request_id).takes[0]
    tts_music_turns.fail_music_request(take.job_id, "A song of this length needs 30 GB.")
    studio.work()
    failed = takes.get_request(*studio.where, request_id).takes[0]
    assert (failed.state, failed.error_code, failed.error_message) == (
        "failed", "music_cannot_be_made", "A song of this length needs 30 GB.")


def test_a_lost_worker_finds_the_finished_run(studio: Any) -> None:
    request = ask(studio)
    stopping = threading.Event()
    stopping.set()
    studio.engine.hold.clear()
    studio.work(cancellation=stopping)
    key = f"{request.id}:1"
    assert studio.engine.run(key).state == "running"
    studio.engine.hold.set()
    run = studio.engine.started[0]
    from app.platform.music.fake_engine import make

    studio.engine.runs[key] = RunStatus(key=key, state="done", result=make(run, None, studio.engine._path(key)))
    studio.work_all()
    assert [take.state for take in takes.get_request(*studio.where, request.id).takes] == ["ready", "ready"]
    assert [each.key for each in studio.engine.started].count(key) == 1


def test_cancelling_a_running_take_ends_the_run(studio: Any) -> None:
    request = ask(studio)
    studio.engine.hold.clear()
    worker = threading.Thread(target=_in_context, args=(studio,))
    worker.start()
    key = f"{request.id}:1"
    for _ in range(500):
        if studio.engine.run(key).state == "running":
            break
        threading.Event().wait(0.02)
    after = takes.drop_take(*studio.where, request.id, 1)
    worker.join(20)
    assert not worker.is_alive()
    assert after.takes[0].state == "cancelled"
    assert studio.engine.run(key).state == "ended"
    assert takes.get_request(*studio.where, request.id).takes[1].state == "waiting"


def _in_context(studio: Any) -> None:
    from app.runtime.tenant_context import pop_tenant, push_tenant

    token = push_tenant(studio.context)
    try:
        studio.work()
    finally:
        pop_tenant(token)


def test_a_failed_run_says_why(studio: Any) -> None:
    studio.engine.fail_with = ("music_out_of_memory", "The song didn't fit on the graphics card.")
    request = ask(studio)
    assert studio.work_all() == 2
    take = takes.get_request(*studio.where, request.id).takes[0]
    assert (take.state, take.error_code) == ("failed", "music_out_of_memory")


def test_keeping_makes_a_song_once(studio: Any) -> None:
    request = ask(studio, title="Harbour")
    studio.work_all()
    first = takes.keep(*studio.where, request.id, 1)
    again = takes.keep(*studio.where, request.id, 1)
    second = takes.keep(*studio.where, request.id, 2)
    assert (first.created, again.created, second.created) == (True, False, True)
    assert again.version_id == first.version_id
    assert second.detail.song.title == "Harbour"
    assert len(second.detail.versions) == 2 and second.detail.song.current_version_id == first.version_id
    assert [line.text for line in first.detail.versions[0].lyrics][:2] == ["Rain on the harbour", "Lights in the bay"]


def test_a_redo_changes_only_its_part(studio: Any) -> None:
    song = kept(studio)
    before = sound(song.detail.versions[0].audio_url)
    start, end = samples(12), samples(22)
    request = takes.submit(*studio.where, RedoPart(form_key="form-redo", operation="redo",
                                                  source_version_id=song.version_id, start=start, end=end))
    studio.work_all()
    done = takes.keep(*studio.where, request.id, 2)
    assert done.became_current
    version = next(each for each in done.detail.versions if each.id == done.version_id)
    after = sound(version.audio_url)
    assert version.parent_version_id == song.version_id and len(after) == len(before)
    take = takes.get_request(*studio.where, request.id).takes[1]
    assert take.replaced_start is not None and take.replaced_end is not None
    assert np.array_equal(after[:take.replaced_start], before[:take.replaced_start])
    assert np.array_equal(after[take.replaced_end:], before[take.replaced_end:])
    assert not np.array_equal(after[start:end], before[start:end])


def test_a_continued_song_is_longer(studio: Any) -> None:
    song = kept(studio)
    request = takes.submit(*studio.where, ContinueSong(form_key="form-more", operation="continue",
                                                      source_version_id=song.version_id, join=samples(38),
                                                      add=samples(20), lyrics="Another line", ending=True))
    studio.work_all()
    take = takes.get_request(*studio.where, request.id).takes[0]
    assert (take.state, take.length_samples) == ("ready", samples(58))


def test_a_trim_is_kept_at_once(studio: Any) -> None:
    song = kept(studio)
    started = len(studio.engine.started)
    request = takes.submit(*studio.where, TrimSong(form_key="form-trim", operation="trim",
                                                  source_version_id=song.version_id, start=samples(5), end=samples(30),
                                                  fade_out=samples(2)))
    studio.work_all()
    assert len(studio.engine.started) == started
    detail = service.get_song(*studio.where, song.detail.song.id)
    version = next(each for each in detail.versions if each.kind == "trim")
    assert version.length_samples == samples(25) and detail.song.current_version_id == version.id
    assert takes.get_request(*studio.where, request.id).takes[0].version_id == version.id


def _upload(studio: Any, tmp_path: Path, name: str = "mine.flac", content: bytes | None = None) -> MusicRequest:
    try:
        ffmpeg_binary()
    except RuntimeError as exc:
        pytest.skip(str(exc))
    spool = files.music_folder("uploads", f"up-{name}")
    spool.parent.mkdir(parents=True, exist_ok=True)
    if content is None:
        audio.write(spool, tones(SAMPLE_RATE * 12, 3))
    else:
        spool.write_bytes(content)
    return takes.upload(*studio.where, form_key="form-upload", title="Mine", file_name=name, spool=spool,
                        sha256="0" * 64, project_id=None)


def test_an_upload_becomes_a_song_with_its_rights(studio: Any, tmp_path: Path) -> None:
    request = _upload(studio, tmp_path)
    studio.work_all()
    take = takes.get_request(*studio.where, request.id).takes[0]
    assert take.state == "ready" and take.version_id, take.error_message
    version = service.get_version(*studio.where, take.version_id)
    assert version.kind == "upload" and version.rights is not None
    assert not list(files.music_folder("uploads").iterdir())


def test_an_upload_that_is_no_sound_fails_and_leaves_nothing(studio: Any, tmp_path: Path) -> None:
    request = _upload(studio, tmp_path, "mine.mp3", b"not a recording")
    studio.work_all()
    take = takes.get_request(*studio.where, request.id).takes[0]
    assert take.state == "failed"
    assert not list(files.music_folder("uploads").iterdir())
    assert service.list_songs(*studio.where) == []


def test_deleting_a_song_frees_its_sound(studio: Any) -> None:
    song = kept(studio)
    asset = song.detail.versions[0].audio_asset_id
    song_id = song.detail.song.id
    with pytest.raises(service.MusicConflict):
        service.delete_song(*studio.where, song_id)
    service.update_song(*studio.where, song_id, {"binned": True})
    assert service.list_songs(*studio.where) == []
    freed = service.delete_song(*studio.where, song_id)
    assert freed.freed_bytes > 0
    with pytest.raises(FileNotFoundError):
        files.local_file(asset)
    with pytest.raises(service.MusicNotFound):
        service.get_song(*studio.where, song_id)


def test_dismissing_a_request_removes_its_takes(studio: Any) -> None:
    request = ask(studio)
    studio.work_all()
    with studio.database.transaction() as connection:
        assets = [row[0] for row in connection.execute(
            "SELECT audio_asset_id FROM omnix_music_takes WHERE request_id = %s", (request.id,)).fetchall()]
    takes.dismiss(*studio.where, request.id)
    assert takes.list_requests(*studio.where) == []
    for asset in assets:
        found = default_asset_store().get_asset(asset)
        assert found is None


def test_a_deleted_version_in_the_middle_stays_in_the_tree(studio: Any) -> None:
    song = kept(studio)
    request = takes.submit(*studio.where, RedoPart(form_key="form-redo", operation="redo",
                                                  source_version_id=song.version_id, start=samples(12), end=samples(22)))
    studio.work_all()
    child = takes.keep(*studio.where, request.id, 1)
    detail = service.delete_version(*studio.where, song.version_id)
    gone = next(each for each in detail.versions if each.id == song.version_id)
    assert gone.deleted and gone.audio_url is None
    assert detail.song.current_version_id == child.version_id


def _rights(studio: Any) -> int:
    with studio.database.transaction() as connection:
        return int(connection.execute("SELECT count(*) FROM omnix_music_rights WHERE workspace_id = %s",
                                      (studio.context.workspace_id,)).fetchone()[0])


def test_a_take_kept_after_its_source_was_deleted_keeps_where_it_came_from(studio: Any, tmp_path: Path) -> None:
    sent = _upload(studio, tmp_path)
    studio.work_all()
    upload = takes.get_request(*studio.where, sent.id).takes[0].version_id
    assert upload
    redo = takes.submit(*studio.where, RedoPart(form_key="form-redo", operation="redo", source_version_id=upload,
                                               start=samples(1), end=samples(11), lyrics="Home"))
    studio.work_all()
    other = takes.submit(*studio.where, TrimSong(form_key="form-trim", operation="trim", source_version_id=upload,
                                                start=0, end=samples(11)))
    studio.work_all()
    trimmed = takes.get_request(*studio.where, other.id).takes[0].version_id
    assert trimmed
    song_id = service.get_version(*studio.where, trimmed).song_id
    assert service.get_song(*studio.where, song_id).song.current_version_id == trimmed
    service.delete_version(*studio.where, upload)
    made = takes.keep(*studio.where, redo.id, 1)
    version = service.get_version(*studio.where, made.version_id)
    assert version.parent_version_id == upload and version.rights is not None
    takes.keep(*studio.where, redo.id, 2)


def test_a_deleted_source_goes_with_the_last_take_made_from_it(studio: Any) -> None:
    song = kept(studio)
    trim = {"operation": "trim", "source_version_id": song.version_id, "start": 0}
    first = takes.submit(*studio.where, TrimSong(form_key="form-trim-1", end=samples(30), **trim))
    studio.work_all()
    now = takes.get_request(*studio.where, first.id).takes[0].version_id
    assert now
    redo = takes.submit(*studio.where, RedoPart(form_key="form-redo", operation="redo", source_version_id=now,
                                               start=samples(12), end=samples(22)))
    studio.work_all()
    second = takes.submit(*studio.where, TrimSong(form_key="form-trim-2", end=samples(20), **trim))
    studio.work_all()
    last = takes.get_request(*studio.where, second.id).takes[0].version_id
    song_id = service.get_version(*studio.where, now).song_id
    service.update_song(*studio.where, song_id, {"current_version_id": last})
    service.delete_version(*studio.where, now)
    ids = [version.id for version in service.get_song(*studio.where, song_id).versions]
    assert now in ids
    takes.drop_take(*studio.where, redo.id, 1)
    takes.dismiss(*studio.where, redo.id)
    assert now not in [version.id for version in service.get_song(*studio.where, song_id).versions]


def test_a_take_whose_source_is_gone_says_so(studio: Any) -> None:
    song = kept(studio)
    redo = takes.submit(*studio.where, RedoPart(form_key="form-redo", operation="redo", source_version_id=song.version_id,
                                               start=samples(12), end=samples(22)))
    with studio.database.transaction() as connection:
        connection.execute("UPDATE omnix_music_requests SET source_version_id = 'music-version:gone' WHERE id = %s", (redo.id,))
    studio.work_all()
    take = takes.get_request(*studio.where, redo.id).takes[0]
    assert (take.state, take.error_code) == ("failed", "music_source_gone")


def test_a_trim_whose_source_is_gone_says_so_too(studio: Any) -> None:
    trim = takes.submit(*studio.where, TrimSong(form_key="form-trim", operation="trim", start=0, end=samples(30),
                                               source_version_id=kept(studio).version_id))
    with studio.database.transaction() as connection:
        connection.execute("UPDATE omnix_music_requests SET source_version_id = 'music-version:gone' WHERE id = %s", (trim.id,))
    studio.work_all()
    take = takes.get_request(*studio.where, trim.id).takes[0]
    assert (take.state, take.error_code) == ("failed", "music_source_gone")


def test_an_unexpected_error_keeps_its_own_words_for_the_log(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import jobs

    def broken(*_: Any) -> Any:
        raise RuntimeError("psycopg: relation 17 at C:/secret")

    monkeypatch.setattr(jobs, "_recipe", broken)
    request = ask(studio)
    studio.work_all()
    take = takes.get_request(*studio.where, request.id).takes[0]
    assert (take.state, take.error_message) == ("failed", takes.UNEXPECTED)


def test_the_same_upload_form_again_leaves_one_request_and_one_confirmation(studio: Any, tmp_path: Path) -> None:
    first = _upload(studio, tmp_path)
    again = _upload(studio, tmp_path, "again.flac")
    assert again.id == first.id and _rights(studio) == 1
    assert [each.name for each in files.music_folder("uploads").iterdir()] == ["up-mine.flac"]


def test_sound_in_use_is_never_removed_as_discarded(studio: Any) -> None:
    from app.persistence.tenant_scope import system_scope

    version = service.get_version(*studio.where, kept(studio).version_id)
    with system_scope("retention"), studio.database.transaction() as connection:
        connection.execute(
            "INSERT INTO omnix_music_discards (asset_id, workspace_id, created_at) "
            "VALUES (%s, %s, clock_timestamp() - INTERVAL '3 days')", (version.audio_asset_id, studio.context.workspace_id))
        files.remove_discarded(connection, 1, 1000)
    assert files.local_file(version.audio_asset_id).is_file()


def test_old_takes_expire_and_their_sound_goes(studio: Any) -> None:
    from app.persistence.tenant_scope import system_scope
    from app.platform.music.repository import expire_unkept_takes

    request = ask(studio)
    studio.work_all()
    takes.keep(*studio.where, request.id, 1)
    with studio.database.transaction() as connection:
        connection.execute("UPDATE omnix_music_takes SET finished_at = finished_at - INTERVAL '40 days' "
                           "WHERE request_id = %s", (request.id,))
    with system_scope("retention"), studio.database.transaction() as connection:
        expire_unkept_takes(connection, 30, 100)
        connection.execute("UPDATE omnix_music_discards SET created_at = created_at - INTERVAL '2 days' "
                           "WHERE workspace_id = %s", (studio.context.workspace_id,))
        assert files.remove_discarded(connection, 1, 100) >= 1
    states = [take.state for take in takes.get_request(*studio.where, request.id).takes]
    assert states == ["ready", "expired"]
    detail = service.list_songs(*studio.where)
    version = service.get_song(*studio.where, detail[0].id).versions[0]
    assert len(sound(version.audio_url)) == samples(40)
