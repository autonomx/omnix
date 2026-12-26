"""A finished podcast gets music from the library as a new recording; the render it came from stays as it was."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import soundfile as sf

from app.assets import AssetRecord, AssetType, default_asset_store
from app.assets.content import materialize_asset
from app.composition.worker_runtime.durable_feature_worker import _LeaseBoundJobStore
from app.jobs.handlers import registry_from_features
from app.jobs.models import ClaimJobRequest, CompleteJobRequest, CreateJobRequest, JobRecord, ResourceClass
from app.jobs.store import default_job_store
from app.platform.music import contracts as music
from app.platform.music import offers
from app.platform.music.feature import FEATURE as MUSIC

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]
SECONDS = 20


@pytest.fixture
def song(studio: Any, monkeypatch: pytest.MonkeyPatch) -> str:
    from app.apps.story.feature import FEATURE as STORY

    monkeypatch.setattr(offers, "is_enabled", lambda: True)
    studio.registry = registry_from_features((MUSIC, STORY))
    asked = music.ask_for_song({"form_key": "podcast-0001", "title": "Morning Show", "style": "bright jazz trio",
                                "instrumental": True, "length_seconds": 40}, count=1)
    studio.work_all()
    return music.keep_take(asked.id, 1)


@pytest.fixture
def render(studio: Any, song: str, tmp_path: Path) -> JobRecord:
    """A finished final render, as the voice job leaves one."""
    rate = 24_000
    voice = 0.1 * np.sin(2 * np.pi * 220 * np.arange(SECONDS * rate) / rate)
    sf.write(tmp_path / "episode.wav", voice, rate, subtype="PCM_16")
    asset = default_asset_store().upsert_asset(AssetRecord(
        id="audio:voice-studio-episode-1", module="voice", type=AssetType.AUDIO, mime_type="audio/wav",
        storage_path=str(tmp_path / "episode.wav"), created_at=datetime.now(timezone.utc).isoformat()))
    store = default_job_store()
    job = store.create_job(CreateJobRequest(module="podcast", type="tts.multi_speaker_synthesize",
                                            resource_class=ResourceClass.CPU,
                                            input_payload={"title": "Tides"}))
    held = store.claim_next(ClaimJobRequest(worker_id="worker:voice", lease_seconds=60,
                                            resource_classes=[ResourceClass.CPU])).job
    assert held is not None and held.id == job.id
    bound = _LeaseBoundJobStore(store, held)
    bound.mark_running(job.id)
    done = bound.complete_job(job.id, CompleteJobRequest(output_refs=[{
        "type": "audio", "asset_id": asset.id, "audio_url": "/api/assets/x/audio", "duration": SECONDS,
        "timeline": [{"segment": 0, "start": 1.0, "end": 4.0, "pause_before": 0.0}],
    }]))
    assert done is not None
    return done


def _add(render_id: str, **chosen: str) -> JobRecord:
    return default_job_store().create_job(CreateJobRequest(
        module="podcast", type="podcast.music", resource_class=ResourceClass.CPU,
        input_payload={"render_job_id": render_id, "title": "Tides", "music": chosen},
    ))


def test_an_episode_with_music_is_a_new_recording_and_its_lines_are_still_found(
        studio: Any, song: str, render: JobRecord) -> None:
    asked = _add(render.id, opening=song, ending=song, background=song, level="low")
    job = studio.work()
    assert (job.id, job.status.value) == (asked.id, "completed"), job.error
    [made] = job.output_refs
    assert made["mime_type"] == "audio/mpeg"
    assert made["asset_id"] != "audio:voice-studio-episode-1"
    assert made["timeline"] == [{"segment": 0, "start": 7.0, "end": 10.0, "pause_before": 0.0}]
    assert made["duration"] == pytest.approx(SECONDS + 6 + 12)
    kept = default_asset_store().get_asset(made["asset_id"])
    assert sf.info(str(materialize_asset(kept))).duration == pytest.approx(made["duration"], abs=0.1)
    assert sf.info(str(materialize_asset(default_asset_store().get_asset("audio:voice-studio-episode-1")))).duration == SECONDS


@pytest.mark.parametrize("gone", ["song", "episode"])
def test_what_is_gone_is_said_and_not_tried_again(studio: Any, song: str, render: JobRecord, gone: str) -> None:
    _add("job-none" if gone == "episode" else render.id, background="music:version:none" if gone == "song" else song)
    job = studio.work()
    assert job.status.value == "failed"
    assert not job.error.retryable
    assert ("music library" if gone == "song" else "episode this was for is gone") in job.error.message


def test_no_song_at_all_is_refused_before_a_job_is_made(studio: Any) -> None:
    from app.apps.story.podcast_music import PodcastMusicInput

    with pytest.raises(ValueError, match="at least one song"):
        PodcastMusicInput.model_validate({"render_job_id": "job-1", "music": {}})
