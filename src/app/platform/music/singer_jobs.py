"""The job that has a song sung in another voice (plan, section 16).

The audio service takes the voices out of the two songs, the music service sings the one in the voice of the other, and
the new voice is put where the old one was. The rest of the song stays as it is.
"""
from __future__ import annotations

from pathlib import Path

from app.gpu.lock import GpuTaken
from app.jobs.gpu_turns import WAITING_FOR_SONG, step_back
from app.jobs.handlers import JobResult, JobRun
from app.jobs.models import JobRecord
from app.platform.voice.contracts import AudioServiceUnavailable, AudioToolRequestError

from . import audio, files, layer_jobs, recipes, takes
from .contracts import EngineNotReady, EngineUnavailable, MusicEngine, MusicVersion, RunStatus
from .engine_client import default_engine
from .inputs import ChangeSinger
from .jobs import Work, finish, open_work, quietly, refs
from .layers import replaced
from .service import MusicConflict
from .splice import Audio, EditError
from .stages import STAGES, WAITING_FOR
from .style_repository import style_transaction
from .takes import TakeInput
from .voices import ChosenSinger

_TAKING_OUT = "Taking the voices out of the songs"
_SINGING_BEGINS = 0.4


def _voice_of(version: MusicVersion, folder: Path) -> Path:
    """The singing of a version, alone: from its layers when it has them."""
    for layer in version.layers:
        if layer.kind == "vocals":
            return files.local_file(layer.audio_asset_id)
    folder.mkdir()
    song, target = files.local_file(version.audio_asset_id), folder / "voice.flac"
    [voice] = layer_jobs.separated(layer_jobs.client_factory(), song, "roformer", ("vocals",), version.length_samples, folder)
    audio.write(target, voice)
    return target


def _sung(work: Work, engine: MusicEngine, request: ChangeSinger, singer: ChosenSinger, key: str,
          folder: Path) -> tuple[RunStatus | None, Path | None]:
    """The run's end, and the old voice if it had to be taken out for it."""
    assert work.parent is not None
    old: Path | None = None
    status = engine.run(key)
    if status.state in ("missing", "ended"):
        standing = engine.health().singer
        if standing.missing:
            raise work.fail("music_singer_not_installed", standing.missing)
        if standing.waits_for:
            raise EngineUnavailable(standing.waits_for)
        work.progress(_TAKING_OUT, 0.05)
        old = _voice_of(work.parent, folder / "song")
        if not work.wanted():
            return None, old
        work.progress(_TAKING_OUT, 0.2)
        voice = _voice_of(singer.version, folder / "singer")
        if not work.wanted():
            return None, old
        status = engine.sing(key, old, voice, shift=request.shift)
    return work.follow(engine, status, _SINGING_BEGINS), old


def _put_in(work: Work, voice: Path, old: Path | None, folder: Path) -> Audio:
    """The song with the new voice where the old one was."""
    assert work.parent is not None
    song = audio.read(files.local_file(work.parent.audio_asset_id))
    before = audio.read(old or _voice_of(work.parent, folder / "again"))
    new = audio.read(voice)
    if not len(song) == len(before) == len(new):
        raise audio.AudioProblem("The new voice isn't as long as the song.")
    return replaced(song, before, new)


def _change(work: Work, engine: MusicEngine, request: ChangeSinger, key: str) -> JobResult | JobRecord:
    person = work.request["asked_by"] or work.context.user_id
    try:
        with style_transaction(work.database) as repository:
            takes.usable(repository, work.context, request, work.parent, person)
            singer = takes.singer_of(repository, work.context, request)
    except (EditError, MusicConflict) as exc:
        quietly(lambda: engine.cancel(key))
        raise work.fail("music_singer_unusable", str(exc)) from exc
    with files.work_folder() as folder:
        status, old = _sung(work, engine, request, singer, key, folder)
        if status is None:
            quietly(lambda: engine.cancel(key))
            return work.cancelled()
        if status.state == "failed":
            quietly(lambda: engine.collected(key))
            raise work.fail(status.code or "music_singer_failed", status.message or "The song couldn't be sung in this voice.")
        if status.state != "done" or status.result is None:
            raise EngineUnavailable(status.message or WAITING_FOR["off"])
        work.progress(STAGES["joining"], 0.96)
        fetched = folder / "sung.flac"
        engine.fetch(key, fetched)
        sound = _put_in(work, fetched, old, folder)
        work.progress(STAGES["storing"], 0.98)
        draft = recipes.sung_by_another(work.source(), {**status.result.engine, **singer.notes(person)})
        finish(work, sound, folder, draft, takes.song_title(work.request, draft), singer.version.audio_asset_id or "")
    quietly(lambda: engine.collected(key))
    return JobResult(output_refs=refs(work))


def change_singer(run: JobRun[TakeInput]) -> JobResult | JobRecord:
    """Sing one version in another voice, beside everybody but a song that is being made. Its owner hears it before it is
    kept: a voice that doesn't suit the song shows only then."""
    key, engine = recipes.take_key(run.input.request_id, run.input.number), default_engine()
    work = open_work(run)
    if work is None or work.take["state"] in ("cancelled", "expired") or not work.wanted():
        if work is not None and work.take["state"] in ("ready", "failed"):
            return JobResult(output_refs=refs(work))
        quietly(lambda: engine.cancel(key))
        return work.cancelled() if work else run.store.finalize_cancel(run.job.id, "the take is gone") or run.job
    request = takes.stored_input(work.request)
    assert isinstance(request, ChangeSinger)
    work.source()
    try:
        return _change(work, engine, request, key)
    except (GpuTaken, AudioServiceUnavailable, EngineUnavailable, EngineNotReady) as exc:
        reason = WAITING_FOR_SONG if isinstance(exc, GpuTaken) else str(exc) or WAITING_FOR["off"]
        waiting = step_back(run.store, run.job, reason)
        if waiting is None:
            raise
        work.move(state="waiting", stage=reason, progress=0.0)
        return waiting
    except (AudioToolRequestError, audio.AudioProblem) as exc:
        raise work.fail("music_singer_failed", str(exc)) from exc
    except FileNotFoundError as exc:
        raise work.fail("music_source_gone", "The sound file of one of the two songs is missing.") from exc


__all__ = ["change_singer"]
