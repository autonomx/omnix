"""Music for a finished podcast: an opening, an ending and background music from the library (``podcast.music``).

The episode as it was rendered stays as it is; the one with music is a new recording beside it, so taking the music
away again, or choosing other songs, starts from the voices alone.
"""
from __future__ import annotations

import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.jobs.handlers import JobResult, JobRun, PermanentJobError
from app.jobs.models import JobProgress, JobRecord
from app.platform.music.contracts import SpeechMusic

MUSIC_JOB = "podcast.music"
FINAL_RENDER_JOB = "tts.multi_speaker_synthesize"
TIMEOUT_SECONDS = 3_600
_NO_EPISODE = "The episode this was for is gone. Render it again first."


class PodcastSpeaker(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str = Field(default="", max_length=200)


class PodcastMusicInput(BaseModel):
    """Which finished render to lay music around, and what its episode is called in the library."""

    model_config = ConfigDict(extra="allow")

    render_job_id: str = Field(min_length=1, max_length=200)
    title: str = Field(default="", max_length=300)
    format: str = Field(default="", max_length=80)
    script_speakers: list[PodcastSpeaker] = Field(default_factory=list, max_length=50)
    music: SpeechMusic

    @model_validator(mode="after")
    def _some_music(self) -> PodcastMusicInput:
        if not self.music.versions():
            raise ValueError("Choose at least one song.")
        return self


def _episode(store: Any, render_job_id: str) -> tuple[Any, dict[str, Any]]:
    """The render's recording, and what the render said about it."""
    from app.assets import default_asset_store

    render = store.get_job(render_job_id)
    if render is None or render.module != "podcast" or render.type != FINAL_RENDER_JOB:
        raise PermanentJobError("podcast_music_no_episode", _NO_EPISODE)
    said = next((ref for ref in render.output_refs if ref.get("audio_url") and ref.get("asset_id")), None)
    asset = default_asset_store().get_asset(said["asset_id"]) if said else None
    if said is None or asset is None:
        raise PermanentJobError("podcast_music_no_episode", _NO_EPISODE)
    return asset, said


def _shifted(timeline: Any, seconds: float) -> list[dict[str, Any]]:
    return [{**entry, "start": round(entry["start"] + seconds, 3), "end": round(entry["end"] + seconds, 3)}
            for entry in timeline or [] if isinstance(entry, dict) and "start" in entry and "end" in entry]


def run_podcast_music(run: JobRun[PodcastMusicInput]) -> JobResult | JobRecord:
    from app.assets import AssetRecord, AssetType, default_asset_store
    from app.assets.content import materialize_asset
    from app.jobs.inline_execution import require_execution_authority
    from app.platform.music import contracts as studio

    if not studio.music_is_enabled():
        raise PermanentJobError("podcast_music_unavailable", "The Music Studio isn't switched on here.")
    asset, said = _episode(run.store, run.input.render_job_id)

    def tell(done: float) -> bool:
        run.store.update_progress(run.job.id, JobProgress(current=round(done * 100), total=100,
                                                          message="Laying the music under the voices"))
        return not run.cancelled()

    with tempfile.TemporaryDirectory(prefix="omnix-podcast-") as folder:
        target = Path(folder) / "episode.mp3"
        try:
            mixed = studio.mix_under_speech(materialize_asset(asset), run.input.music, target, fmt="mp3", tell=tell)
        except studio.MixStopped:
            return run.store.finalize_cancel(run.job.id, "stopped by the owner") or run.job
        except (studio.MusicConflict, studio.AudioProblem) as exc:
            raise PermanentJobError("podcast_music_failed", str(exc)) from exc
        except FileNotFoundError as exc:
            raise PermanentJobError("podcast_music_no_episode", _NO_EPISODE) from exc
        require_execution_authority(run.store, run.job.id)
        title = run.input.title or "Podcast"
        timeline = _shifted(said.get("timeline"), mixed.speech_starts)
        kept = default_asset_store().upsert_asset(AssetRecord(
            id=f"audio:podcast-music-{run.job.id}", module="podcast", type=AssetType.AUDIO, mime_type="audio/mpeg",
            storage_path=str(target), source_job_id=run.job.id, parent_asset_ids=[asset.id],
            created_at=datetime.now(timezone.utc).isoformat(),
            metadata={"title": title, "duration": mixed.seconds, "music": run.input.music.model_dump()},
            compat={"contract": "podcast_music_v1"},
        ))
    return JobResult(output_refs=({
        "type": "audio", "asset_id": kept.id, "title": title, "mime_type": "audio/mpeg",
        "audio_url": f"/api/assets/{quote(kept.id, safe='')}/audio", "duration": round(mixed.seconds, 3),
        "timeline": timeline,
    },))


__all__ = ["MUSIC_JOB", "TIMEOUT_SECONDS", "PodcastMusicInput", "run_podcast_music"]
