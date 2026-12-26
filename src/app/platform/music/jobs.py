"""Music's durable jobs: one take made by the engine, a recording read by it, and imports, trims and mixes without it.

A take's job may run many times: it steps back while the engine is away, and finds the same run by its key when it comes
back. Whatever happens in between, a take is made once and stored once.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.jobs.handlers import JobResult, JobRun, PermanentJobError
from app.jobs.models import JobProgress, JobRecord, JobStatus
from app.persistence.database import default_database
from app.persistence.tenant import TenantContext
from app.persistence.tts_music_turns import request_music
from app.runtime.tenant_context import current_tenant

from . import audio, files, recipes, splice, takes
from .contracts import (
    SAMPLE_RATE,
    EngineNotReady,
    EngineUnavailable,
    MusicEngine,
    MusicVersion,
    RunStatus,
    samples,
)
from .engine_client import default_engine
from .engines import selected_engine
from .inputs import AnalyzeSong, CreateSong, EditRequest, MixSong, TrimSong, UploadInput
from .layers import mixed_version
from .repository import Row
from .service import Database, MusicConflict, MusicNotFound, read_version, transaction
from .takes import TakeInput

logger = logging.getLogger(__name__)

POLL_SECONDS = 0.5
_CHECK_SECONDS = 2.0
WAIT_SECONDS = 10.0
LONG_WAIT_SECONDS = 20.0
_LONG_AFTER_SECONDS = 300
MOST_UPLOAD_BYTES = 200_000_000
STAGES = {
    "loading": "Loading the music engine", "planning": "Planning the song", "generating": "Making the music",
    "decoding": "Finishing the sound", "listening": "Listening to the recording", "joining": "Joining the parts",
    "storing": "Saving the take",
}
_WAITING_FOR = {
    "off": "Waiting for the music service",
    "empty": "Waiting for the graphics card",
    "waiting": "Waiting for the graphics card",
    "holding": "Getting the graphics card ready",
    "loading": STAGES["loading"],
    "making": "Waiting for the take before it",
    "leaving": "Waiting for the graphics card",
    "restoring": "Waiting for the graphics card",
}

# Reasons that say no more than that there is no turn yet; the swap controller knows why there is none.
_NO_TURN = (_WAITING_FOR["off"], _WAITING_FOR["empty"])


@dataclass(frozen=True)
class Work:
    """One attempt at a take: its rows and what it takes to change them."""

    run: JobRun[TakeInput]
    database: Database
    context: TenantContext
    request: Row
    take: Row
    parent: MusicVersion | None

    def move(self, **values: Any) -> bool:
        with transaction(self.database) as repository:
            return repository.move_take(self.context, self.take["id"], **values)

    def progress(self, stage: str, share: float) -> None:
        self.run.store.update_progress(self.run.job.id, JobProgress(current=round(share * 100), total=100, message=stage))
        self.move(state="making", stage=stage, progress=share)

    def fail(self, code: str, message: str) -> PermanentJobError:
        self.move(state="failed", stage="", error_code=code, error_message=message)
        return PermanentJobError(code, message)

    def wanted(self) -> bool:
        """Whether anybody still waits for this take."""
        with transaction(self.database) as repository:
            row = repository.take(self.context, self.take["id"])
        if row is None or row["state"] not in ("waiting", "making"):
            return False
        job = self.run.store.get_job(self.run.job.id)
        return job is not None and job.status not in (JobStatus.CANCEL_REQUESTED, JobStatus.CANCELED)

    def cancelled(self) -> JobRecord:
        self.move(state="cancelled", stage="")
        return self.run.store.finalize_cancel(self.run.job.id, "cancelled by the owner") or self.run.job

    def step_back(self, reason: str, recipe: recipes.Recipe) -> JobRecord:
        """Ask for a turn on the graphics card and wait for it, without using up an attempt."""
        asked = request_music(self.run.job.id, recipe.run.length_samples / SAMPLE_RATE)
        if asked.status == "failed":
            raise self.fail("music_too_big", asked.message)
        if asked.message and reason in _NO_TURN:
            reason = asked.message
        self.move(state="waiting", stage=reason, progress=0.0)
        waited = (time.time() - self.take["created_at"].timestamp())
        delay = LONG_WAIT_SECONDS if waited > _LONG_AFTER_SECONDS else WAIT_SECONDS
        return self.run.store.defer_job(self.run.job.id, delay_seconds=delay, reason=reason) or self.run.job


def open_work(run: JobRun[TakeInput]) -> Work | None:
    database, context = default_database(), current_tenant()
    with transaction(database) as repository:
        request = repository.request(context, run.input.request_id)
        take = repository.take(context, run.input.take_id)
        if request is None or take is None:
            return None
        parent = None
        if request["source_version_id"]:
            parent = read_version(repository, context, request["source_version_id"])
    return Work(run, database, context, request, take, parent)


def _finish(work: Work, sound: splice.Audio, folder: Path, draft: recipes.VersionDraft, title: str) -> bool:
    """Store a take's sound and mark it ready; ``False`` when the take was cancelled meanwhile."""
    path = folder / "take.flac"
    audio.write(path, sound)
    peaks = audio.waveform(sound).model_dump(mode="json")
    parent_asset = work.parent.audio_asset_id if work.parent else None
    stored = files.store_file(work.database, work.context, path, title=title, job_id=work.run.job.id,
                              parents=[parent_asset or ""])
    with transaction(work.database) as repository:
        # The request's lock, so that nobody throws the take away between its two halves.
        repository.request(work.context, work.request["id"], lock=True)
        done = repository.move_take(
            work.context, work.take["id"], state="ready", stage="", progress=1.0, audio_asset_id=stored.asset_id,
            audio_bytes=stored.byte_size, length_samples=len(sound), peaks=peaks, result=draft.model_dump(mode="json"),
        )
        if done:
            repository.keep_audio(work.context, stored.asset_id)
    if not done:
        files.remove(work.database, work.context, [stored.asset_id])
    return done


def refs(work: Work, **more: Any) -> tuple[dict[str, Any], ...]:
    return ({"type": "music_take", "module": "music", "request_id": work.request["id"], "take_id": work.take["id"],
             "number": work.take["number"], **more},)


# -- takes the engine makes -----------------------------------------------------------------------


def _quietly(action: Callable[[], None]) -> None:
    """Tell the engine something it can live without; its files go by themselves after a day."""
    try:
        action()
    except (EngineUnavailable, EngineNotReady):
        logger.info("the music service couldn't be told", exc_info=True)


def _source_file(work: Work, recipe: recipes.Recipe, folder: Path) -> Path | None:
    if work.parent is None:
        return None
    parent = files.local_file(work.parent.audio_asset_id)
    if recipe.plan is None:
        return parent
    canvas = folder / "source.flac"
    audio.write(canvas, splice.canvas_audio(audio.read(parent), recipe.plan))
    return canvas


def _begin(work: Work, engine: MusicEngine, recipe: recipes.Recipe) -> RunStatus | str:
    """The take's run, or what it has to wait for."""
    status = engine.run(recipe.run.key)
    if status.state not in ("missing", "ended"):
        return status
    health = engine.health()
    if health.state != "ready":
        return health.message or _WAITING_FOR.get(health.state, _WAITING_FOR["empty"])
    with files.work_folder() as folder:
        return engine.start(recipe.run, _source_file(work, recipe, folder), turn=health.turn)


def _follow(work: Work, engine: MusicEngine, status: RunStatus) -> RunStatus | None:
    """Wait for the run; ``None`` when the take isn't wanted any more."""
    told: tuple[str, int] | None = None
    checked = time.monotonic()
    while status.state == "running":
        now = (status.stage, round(status.progress * 50))
        if now != told:
            told = now
            work.progress(STAGES.get(status.stage, STAGES["generating"]), min(0.95, status.progress))
        time.sleep(POLL_SECONDS)
        if work.run.cancelled() or time.monotonic() - checked > _CHECK_SECONDS:
            checked = time.monotonic()
            if not work.wanted():
                return None
            if work.run.cancelled():
                # The lease is lost or the worker is stopping: the run goes on, and the next attempt finds it.
                return RunStatus(key=status.key, state="ended")
        status = engine.run(status.key)
    return status


def _store_made(work: Work, engine: MusicEngine, request: CreateSong | EditRequest, recipe: recipes.Recipe,
                status: RunStatus) -> JobResult:
    if status.result is None:
        raise work.fail("music_no_result", "The music engine finished without a result.")
    if isinstance(request, AnalyzeSong):
        heard = status.result.model_dump(include={"lyrics", "language", "tempo", "musical_key", "time_signature"})
        work.move(state="ready", stage="", progress=1.0, result=heard)
        return JobResult(output_refs=refs(work))
    work.progress(STAGES["joining"], 0.96)
    with files.work_folder() as folder:
        fetched = folder / "made.flac"
        engine.fetch(status.key, fetched)
        made = audio.read(fetched)
        if recipe.plan is not None:
            assert work.parent is not None
            parent = audio.read(files.local_file(work.parent.audio_asset_id))
            sound = splice.apply(parent, made, recipe.plan)
            if not splice.unchanged(parent, sound, recipe.plan.kept):
                raise work.fail("music_join_changed", "The join would have changed the rest of the song.")
        else:
            sound = splice.fit(made, recipe.run.length_samples)
        draft = recipes.draft(request, work.parent, recipe, status.result, length=len(sound),
                              request_id=work.request["id"])
        work.progress(STAGES["storing"], 0.98)
        _finish(work, sound, folder, draft, takes.song_title(work.request, draft))
    return JobResult(output_refs=refs(work))


def make_take(run: JobRun[TakeInput]) -> JobResult | JobRecord:
    """Make one take, or read one recording, on the music engine."""
    key = recipes.take_key(run.input.request_id, run.input.number)
    engine = default_engine()
    work = open_work(run)
    if work is None or work.take["state"] in ("cancelled", "expired") or not work.wanted():
        if work is not None and work.take["state"] in ("ready", "failed"):
            return JobResult(output_refs=refs(work))
        _quietly(lambda: engine.cancel(key))
        return work.cancelled() if work else run.store.finalize_cancel(run.job.id, "the take is gone") or run.job
    request = takes.stored_input(work.request)
    assert not isinstance(request, UploadInput)
    if work.request["source_version_id"] and (work.parent is None or work.parent.audio_asset_id is None):
        raise work.fail("music_source_gone", "The version this was made from has been deleted.")
    try:
        recipe = recipes.recipe(request, work.parent, selected_engine(), request_id=work.request["id"],
                                number=work.take["number"], seed=work.take["seed"])
    except splice.EditError as exc:
        raise work.fail("music_take_unusable", str(exc)) from exc
    try:
        started = _begin(work, engine, recipe)
        if isinstance(started, str):
            return work.step_back(started, recipe)
        status = _follow(work, engine, started)
        if status is None:
            _quietly(lambda: engine.cancel(key))
            return work.cancelled()
        if status.state == "failed":
            _quietly(lambda: engine.collected(key))
            raise work.fail(status.code or "music_engine_failed",
                            status.message or "The music engine couldn't make this take.")
        if status.state != "done":
            return work.step_back(status.message or _WAITING_FOR["empty"], recipe)
        result = _store_made(work, engine, request, recipe, status)
    except EngineNotReady:
        return work.step_back(_WAITING_FOR["empty"], recipe)
    except EngineUnavailable as exc:
        return work.step_back(str(exc) or _WAITING_FOR["off"], recipe)
    except (splice.EditError, splice.EngineCameUpShort, audio.AudioProblem) as exc:
        raise work.fail("music_take_unusable", str(exc)) from exc
    except FileNotFoundError as exc:
        raise work.fail("music_source_gone", "The song's sound file is missing.") from exc
    _quietly(lambda: engine.collected(key))
    return result


# -- uploads, trims and mixes ---------------------------------------------------------------------


def _imported(work: Work, request: UploadInput, folder: Path) -> tuple[splice.Audio, recipes.VersionDraft]:
    spool = files.music_folder("uploads", Path(request.spool).name)
    if not spool.is_file():
        raise audio.AudioProblem("The uploaded file is gone. Upload it again.")
    longest = selected_engine().longest_seconds
    decoded = folder / "decoded.flac"
    audio.decode(spool, decoded, longest_seconds=longest)
    sound = audio.read(decoded)
    if len(sound) > samples(longest):
        raise audio.AudioProblem(f"The recording is longer than {longest // 60}:{longest % 60:02d}, the longest song "
                                 "Omnix can work with on this computer.")
    if len(sound) < samples(1):
        raise audio.AudioProblem("The recording is shorter than a second.")
    return sound, recipes.VersionDraft(kind="upload", length_samples=len(sound), replaced_end=len(sound))


def _trimmed(work: Work, request: TrimSong) -> tuple[splice.Audio, recipes.VersionDraft]:
    assert work.parent is not None
    parent = audio.read(files.local_file(work.parent.audio_asset_id))
    sound, kept = splice.trim(parent, request.start, request.end, request.fade_in, request.fade_out)
    if not splice.unchanged(parent, sound, (kept,)):
        raise audio.AudioProblem("The trim would have changed the rest of the song.")
    return sound, recipes.trimmed(request, work.parent)


def _forget_upload(work: Work, request: UploadInput, *, failed: bool) -> None:
    files.music_folder("uploads", Path(request.spool).name).unlink(missing_ok=True)
    if failed:
        with transaction(work.database) as repository:
            repository.delete_unused_rights(work.context, [request.rights_id])


def import_take(run: JobRun[TakeInput]) -> JobResult | JobRecord:
    """Store an upload, a trimmed version or a mix. They are kept at once: there is nothing to choose between."""
    work = open_work(run)
    if work is None:
        return run.store.finalize_cancel(run.job.id, "the take is gone") or run.job
    request = takes.stored_input(work.request)
    assert isinstance(request, (UploadInput, TrimSong, MixSong))
    if work.take["state"] in ("cancelled", "expired", "failed"):
        return work.cancelled()
    try:
        if work.take["state"] != "ready":
            work.progress(STAGES["storing"], 0.2)
            with files.work_folder() as folder:
                if isinstance(request, UploadInput):
                    sound, draft = _imported(work, request, folder)
                elif isinstance(request, TrimSong):
                    sound, draft = _trimmed(work, request)
                else:
                    assert work.parent is not None
                    sound, draft = mixed_version(request, work.parent)
                if not _finish(work, sound, folder, draft, takes.song_title(work.request, draft)):
                    return work.cancelled()
        kept = takes.keep(work.database, work.context, work.request["id"], work.take["number"])
    except (audio.AudioProblem, splice.EditError, FileNotFoundError) as exc:
        if isinstance(request, UploadInput):
            _forget_upload(work, request, failed=True)
        message = "The song's sound file is missing." if isinstance(exc, FileNotFoundError) else str(exc)
        raise work.fail("music_import_failed", message) from exc
    except (MusicConflict, MusicNotFound) as exc:
        # The song went to the bin meanwhile. The take stays, and can be kept once the song is out of it.
        logger.info("music take %s wasn't kept: %s", work.take["id"], exc)
        return JobResult(output_refs=refs(work))
    if isinstance(request, UploadInput):
        _forget_upload(work, request, failed=False)
    return JobResult(output_refs=refs(work, version_id=kept.version_id))


__all__ = ["Work", "import_take", "make_take", "open_work", "refs"]
