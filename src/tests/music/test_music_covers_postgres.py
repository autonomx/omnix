"""Covers from asking to the library, on PostgreSQL. The image model's part is played by the test."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from app.assets import AssetRecord, AssetType, default_asset_store
from app.jobs.models import JobError, JobStatus
from app.jobs.store import default_job_store
from app.platform.music import covers, files, service, takes
from app.platform.music.inputs import CreateSong
from app.platform.music.repository import discarded_audio

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]


@pytest.fixture(autouse=True)
def not_the_cloud(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(covers, "is_cloud_profile", lambda: False)
    monkeypatch.setattr(covers, "get_image_service_status", lambda _provider: {"loaded": True})


@pytest.fixture
def song(studio: Any) -> str:
    request = takes.submit(*studio.where, CreateSong(form_key="form-0001", title="Harbour rain", style="folk, warm",
                                                     lyrics="Rain on the harbour", length_seconds=30))
    studio.work_all()
    return str(takes.keep(*studio.where, request.id, 1).detail.song.id)


def job_of(studio: Any, song_id: str) -> Any:
    with service.transaction(studio.database) as repository:
        row = repository.song(studio.context, song_id)
    assert row is not None
    return default_job_store().get_job(row["cover_job_id"])


def end(studio: Any, job: Any, status: str, *, asset_id: str = "", code: str = "", message: str = "") -> None:
    """End the image job as its worker would."""
    from psycopg.types.json import Jsonb

    refs = [{"asset_id": asset_id}] if asset_id else []
    error = JobError(code=code, message=message).model_dump(mode="json") if code else None
    with studio.database.transaction() as connection:
        connection.execute("UPDATE omnix_jobs SET status = %s, output_refs = %s, error = %s WHERE id = %s",
                           (status, Jsonb(refs), Jsonb(error) if error else None, job.id))


def painted(tmp_path: Path, name: str, colour: str) -> str:
    path = tmp_path / f"{name}.png"
    Image.new("RGB", (64, 64), colour).save(path)
    default_asset_store().upsert_asset(AssetRecord(
        id=f"image:{name}", module="image-generation", type=AssetType.IMAGE, mime_type="image/png",
        storage_path=str(path), metadata={}, created_at="2026-12-26T00:00:00+00:00"))
    return f"image:{name}"


def cover_id(studio: Any, song_id: str) -> str:
    with service.transaction(studio.database) as repository:
        row = repository.song(studio.context, song_id)
    assert row is not None
    return str(row["cover_asset_id"] or "")


def test_a_cover_is_asked_for_once_and_becomes_the_songs_own(studio: Any, song: str, tmp_path: Path) -> None:
    before = service.get_song(*studio.where, song).song
    first = covers.paint(*studio.where, song).song
    job = job_of(studio, song)
    covers.paint(*studio.where, song, "another idea")
    assert job_of(studio, song).id == job.id and first.cover_state == "making"
    assert (job.module, job.type) == ("image-generation", "image.generate")
    assert "Harbour rain" in job.input_payload["prompt"] and "folk, warm" in job.input_payload["prompt"]
    assert job.input_payload["load_if_needed"] is False
    asset = painted(tmp_path, "one", "purple")
    end(studio, job, "completed", asset_id=asset)
    after = service.list_songs(*studio.where)[0]
    assert after.cover_state == "" and after.cover_url and after.cover_url.endswith("/file")
    # A cover is no change to the song.
    assert (after.revision, after.updated_at) == (before.revision, before.updated_at)
    # The gallery's picture can go; the song has its own.
    default_asset_store().delete_asset(asset)
    assert files.local_file(cover_id(studio, song)).is_file()
    assert service.storage(*studio.where, 8).covers > 0


def test_a_new_cover_takes_the_place_of_the_old_one(studio: Any, song: str, tmp_path: Path) -> None:
    kept = []
    for name, colour in (("one", "red"), ("two", "blue")):
        assert covers.paint(*studio.where, song, name).song.cover_url == (service.picture_url(kept[-1]) if kept else None)
        end(studio, job_of(studio, song), "completed", asset_id=painted(tmp_path, name, colour))
        service.get_song(*studio.where, song)
        kept.append(cover_id(studio, song))
    assert kept[0] != kept[1]
    with pytest.raises(FileNotFoundError):
        files.local_file(kept[0])
    assert covers.remove(*studio.where, song).song.cover_url is None
    with pytest.raises(FileNotFoundError):
        files.local_file(kept[1])


def test_two_readers_leave_one_cover(studio: Any, song: str, tmp_path: Path) -> None:
    covers.paint(*studio.where, song)
    with service.transaction(studio.database) as repository:
        row = repository.song(studio.context, song)
    end(studio, job_of(studio, song), "completed", asset_id=painted(tmp_path, "one", "red"))
    assert covers.settle(*studio.where, [row]) is True
    cover = cover_id(studio, song)
    assert covers.settle(*studio.where, [row]) is False
    assert cover_id(studio, song) == cover and files.local_file(cover).is_file()
    # Nothing in use waits to be removed, and what the retention worker finds in use it leaves alone.
    with studio.database.transaction() as connection:
        connection.execute("INSERT INTO omnix_music_discards (workspace_id, asset_id, created_at) "
                           "VALUES (%s, %s, now() - interval '3 days')", (studio.context.workspace_id, cover))
        assert cover not in [asset for _workspace, asset in discarded_audio(connection, 1, 100)]


def test_a_failure_says_why_and_the_cover_stays(studio: Any, song: str, tmp_path: Path) -> None:
    covers.paint(*studio.where, song)
    end(studio, job_of(studio, song), "completed", asset_id=painted(tmp_path, "one", "red"))
    had = service.get_song(*studio.where, song).song.cover_url
    covers.paint(*studio.where, song)
    end(studio, job_of(studio, song), "failed", code="image_memory_short", message="It needs 9 GB; 4 GB are free.")
    failed = service.get_song(*studio.where, song).song
    assert (failed.cover_state, failed.cover_message) == ("failed", "It needs 9 GB; 4 GB are free.")
    assert failed.cover_url == had
    covers.paint(*studio.where, song)
    end(studio, job_of(studio, song), "failed", code="boom", message="Traceback of something private")
    assert "Traceback" not in service.get_song(*studio.where, song).song.cover_message
    cleared = covers.remove(*studio.where, song, waiting_only=True).song
    assert (cleared.cover_state, cleared.cover_url) == ("", had)


def test_no_cover_loads_the_image_model(studio: Any, song: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(covers, "get_image_service_status", lambda _provider: {"loaded": False})
    with pytest.raises(service.MusicConflict, match="Load it in Image Generation"):
        covers.paint(*studio.where, song)

    def nobody(_provider: str) -> Any:
        raise RuntimeError("image_service_unreachable:refused")

    monkeypatch.setattr(covers, "get_image_service_status", nobody)
    with pytest.raises(service.MusicConflict, match="isn't running"):
        covers.paint(*studio.where, song)
    assert service.get_song(*studio.where, song).song.cover_state == ""
    # Unloaded after the cover was asked for.
    monkeypatch.setattr(covers, "get_image_service_status", lambda _provider: {"loaded": True})
    covers.paint(*studio.where, song)
    end(studio, job_of(studio, song), "failed", code="image_generation_failed",
        message='image_service_http_503:{"detail":"model_unavailable"}')
    assert "Load it in Image Generation" in service.get_song(*studio.where, song).song.cover_message


def test_giving_up_and_deleting_end_the_job(studio: Any, song: str) -> None:
    covers.paint(*studio.where, song)
    job = job_of(studio, song)
    assert covers.remove(*studio.where, song, waiting_only=True).song.cover_state == ""
    ended = default_job_store().get_job(job.id)
    assert ended is not None and ended.status in (JobStatus.CANCELED, JobStatus.CANCEL_REQUESTED)
    covers.paint(*studio.where, song)
    job = job_of(studio, song)
    service.update_song(*studio.where, song, {"binned": True})
    with pytest.raises(service.MusicConflict, match="trash"):
        covers.paint(*studio.where, song)
    service.delete_song(*studio.where, song)
    ended = default_job_store().get_job(job.id)
    assert ended is not None and ended.status in (JobStatus.CANCELED, JobStatus.CANCEL_REQUESTED)


def test_a_cloud_server_paints_nothing(studio: Any, song: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(covers, "is_cloud_profile", lambda: True)
    with pytest.raises(service.MusicConflict):
        covers.paint(*studio.where, song)


def test_the_owners_idea_comes_before_the_title() -> None:
    told = covers.cover_prompt("Harbour rain", "folk", "a lighthouse in fog.")
    assert "a lighthouse in fog" in told and "Harbour rain" not in told and "No text" in told
