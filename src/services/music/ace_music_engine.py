"""ACE Music v1 Flash inside the engine's process: the only file that knows Flash's own functions and settings.

It runs in Flash's own environment (``flash.lock.txt``), and Flash starts two more processes for its models, which end
with this one. It changes only songs it made itself: what it needs for that, its session, travels in the song's file
(``app.platform.music.carried``). Its encoder, which would let it change other recordings too, has a licence for personal
use alone, and Omnix neither installs nor uses it.
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from app.platform.music import audio
from app.platform.music.carried import NotFlac, carried, carry
from app.platform.music.contracts import BLOCK_SAMPLES, SAMPLE_RATE, EngineRun, RunResult, TeachingRun

from .engine_child import NO_MEMORY, Progress, RunFailed, fresh_folder
from .frame_noise import FRAME, without_frame_noise
from .runs import SCRATCH
from .working_set import children_held_to

logger = logging.getLogger(__name__)

Sound = NDArray[np.float32]

INSTRUMENTAL = "[Instrumental]"
# Flash works in pairs of its 40 ms frames.
PAIR = 2 * FRAME
# What it renders anew on either side of a remade part; that is thrown away here, and so are the filter's own edges.
MARGIN = 16 * FRAME
# RAM for each of its two model processes while they read their weights. Without a limit they took 7.9 GB (measured).
LOAD_RAM_GB = 1.5
# How much of the time each part takes: the plan, the music and then the sound (measured over 20 songs).
_PLANNED, _WRITTEN, _RENDERED = 0.05, 0.85, 0.95
_LEVEL = "omnix_level.json"
# A song's record is about 6 MB in four parts. It may come from someone else's backup, so there is a limit to it.
_MOST_PARTS, _MOST_UNPACKED = 16, 64_000_000
_NOT_ITS_OWN = "ACE Music v1 Flash can only change songs it made itself, as it made them."


def failed(message: str, code: str = "engine_failed") -> RunFailed:
    """The reason in Flash's words stays in the log; the owner reads ours."""
    logger.error("ACE Music v1 Flash: %s", message)
    if NO_MEMORY.search(message):
        return RunFailed("out_of_memory", "There wasn't enough memory for this song. Try a shorter one.")
    if code == "load_failed":
        return RunFailed(code, "ACE Music v1 Flash couldn't be loaded. The music service's log says why.")
    return RunFailed(code, "ACE Music v1 Flash couldn't make this take.")


def words_of(run: EngineRun) -> tuple[str, str]:
    """The style and the lyrics as Flash is given them, for a new song and for a change to it alike."""
    return run.style.strip() or "A song", INSTRUMENTAL if run.instrumental else run.lyrics.strip() or INSTRUMENTAL


def same_words(first: str, second: str) -> bool:
    """Whether two texts differ only in their empty lines and spaces, which Omnix doesn't keep."""
    def lines(text: str) -> list[str]:
        return [" ".join(line.split()) for line in text.splitlines() if line.strip()]

    return lines(first) == lines(second)


def settings(run: EngineRun) -> dict[str, Any]:
    """A new song as Flash's options."""
    style, lyrics = words_of(run)
    return {
        "caption": style, "lyrics": lyrics, "duration": run.length_samples / SAMPLE_RATE, "seed": run.seed,
        "bpm": run.tempo, "keyscale": run.musical_key, "timesignature": run.time_signature, "language": run.language,
        # Straight to the music: no written score first, and the whole song before any of its sound.
        "music": True, "abc": False, "streaming": False, "fixed_window": True, "cfg_scale": 1,
    }


def pairs(start: int, end: int, length: int) -> tuple[int, int]:
    """The part to remake in Flash's steps, at least as wide as asked. Something has to stand before it."""
    return max(PAIR, start // PAIR * PAIR), min(length, -(-end // PAIR) * PAIR)


def as_samples(sound: Sound) -> NDArray[np.int32]:
    """Flash's sound as Omnix's 24-bit samples, in whole blocks."""
    values = np.asarray(sound[:len(sound) // BLOCK_SAMPLES * BLOCK_SAMPLES], dtype=np.float64)
    whole = np.clip(np.rint(values * 2 ** 23), -(2 ** 23), 2 ** 23 - 1).astype(np.int32)
    return np.asarray(whole << 8, dtype=np.int32)


def level_for(sound: Sound) -> float:
    """What to multiply the sound by so that nothing is cut off: Flash's loudest moments go over full scale."""
    peak = float(np.abs(sound).max(initial=0))
    if not len(sound) or not math.isfinite(peak):
        raise failed("the sound is empty or holds values that aren't numbers")
    return min(1.0, 0.999 / peak) if peak else 1.0


def notes_of(state: Path, level: float) -> bytes:
    """Flash's own record of the song, with the level the song was stored at."""
    with zipfile.ZipFile(state, "a") as record:
        record.writestr(_LEVEL, json.dumps(level))
    return state.read_bytes()


def put_back(source: Path, folder: Path, saved_metadata: Any, *, whole: bool) -> float:
    """Lay the song out as Flash had left it: its record, and the sound as it stands now. Gives the song's level.

    ``whole`` asks for all of the song; a song that is continued needs its sound only up to there."""
    try:
        notes = carried(source)
    except NotFlac:
        notes = b""
    if not notes:
        raise RunFailed("not_its_own", _NOT_ITS_OWN)
    folder.mkdir(parents=True)
    state = folder / "state.npz"
    state.write_bytes(notes)
    try:
        with zipfile.ZipFile(state) as record:
            parts = record.infolist()
            if len(parts) > _MOST_PARTS or sum(part.file_size for part in parts) > _MOST_UNPACKED:
                raise ValueError(f"{len(parts)} parts, too much to unpack")
            level = float(json.loads(record.read(_LEVEL)))
        length = int(saved_metadata(state)["committed"])
    except (KeyError, ValueError, TypeError, OSError, zipfile.BadZipFile) as exc:
        raise failed(f"the song's record can't be read: {type(exc).__name__}: {exc}") from exc
    heard = audio.read(source)
    if not 0 < level <= 1 or length <= 0 or (whole and abs(len(heard) - length) > PAIR):
        raise failed(f"the record is for {length} samples at level {level}, the song has {len(heard)}")
    sound = np.zeros((length, 2), dtype="<f4")
    known = min(length, len(heard))
    sound[:known] = heard[:known] / (2.0 ** 31 * level)
    sound.tofile(folder / "audio.f32")
    (folder / "events.jsonl").touch()
    return level


class AceMusicEngine:
    def __init__(self, name: str) -> None:
        self.name = name

    def load(self, options: dict[str, Any]) -> dict[str, Any]:
        os.environ.update({
            "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONUTF8": "1",
            # Its processes need its code; without its compiling step the first song doesn't wait for minutes.
            "PYTHONPATH": options["code"], "ACEMUSIC_COMPILE": "0",
        })
        sys.path.insert(0, options["code"])
        try:
            self._load(options)
        except RunFailed:
            raise
        except Exception as exc:
            raise failed(f"{type(exc).__name__}: {exc}", "load_failed") from exc
        self.identity = {"id": self.name, "weights": options.get("versions", {})}
        return self.identity

    def _load(self, options: dict[str, Any]) -> None:
        from acemusic.audio_output import committed_pcm
        from acemusic.backend import add_model_arguments, worker_commands
        from acemusic.engine import Executor
        from acemusic.options import validate_options
        from acemusic.pipeline import Pipeline
        from acemusic.session import Session

        self.session, self.options, self.executor, self.sound_of = Session, validate_options, Executor, committed_pcm
        arguments = argparse.ArgumentParser()
        add_model_arguments(arguments)
        chosen = arguments.parse_args(
            ["--models", options["models"], "--backend", "pytorch", "--lm-backend", "transformers"])
        logs = fresh_folder()
        with children_held_to(LOAD_RAM_GB):
            self.pipeline = Pipeline(worker_commands(chosen), logs, quiet=False)
            for worker in self.pipeline.workers.values():
                worker.wait_ready()

    def teach(self, options: dict[str, Any], run: TeachingRun, songs: list[Path], work: Path, target: Path,
              progress: Progress) -> dict[str, Any]:
        raise RunFailed("not_supported", "ACE Music v1 Flash can't learn a style.")

    def make(self, run: EngineRun, source: Path | None, target: Path, progress: Progress,
             style: Path | None = None, reference: Path | None = None) -> RunResult:
        if run.operation not in ("create", "redo", "continue") or style is not None or reference is not None:
            raise RunFailed("not_supported", "ACE Music v1 Flash can't do this.")
        if run.operation != "create" and source is None:
            raise RunFailed("no_source", "The song to change is missing.")
        try:
            with tempfile.TemporaryDirectory(dir=target.parent, prefix=SCRATCH, ignore_cleanup_errors=True) as folder:
                return self._make(run, source, target, Path(folder), progress)
        except RunFailed:
            raise
        except Exception as exc:
            raise failed(f"{type(exc).__name__}: {exc}") from exc

    def _make(self, run: EngineRun, source: Path | None, target: Path, folder: Path, progress: Progress) -> RunResult:
        progress("planning", 0.0)
        level, start, end = None, 0, 0
        if source is None or run.operation == "create":
            session = self.session(folder, self.options(settings(run)), "new")
        else:
            session, level, start, end = self._changed(run, source, folder)
        self._follow(session, progress)
        self.pipeline.run(session)
        if session.status != "complete":
            said = [str(event.get("message")) for event in session.events if event["event"] == "error"]
            raise failed("; ".join(said) or f"the song ended as {session.status}")
        progress("decoding", _RENDERED)
        # A copy: what is read from the file would keep it open.
        sound = np.array(self.sound_of(session.pcm), dtype=np.float32)
        if level is None:
            sound = without_frame_noise(sound)
            level = level_for(sound)
            sound *= level
        else:
            sound = self._part(sound, level, start, len(sound) if run.operation == "continue" else end)
        samples = as_samples(sound)
        audio.write(target, samples)
        carry(target, notes_of(session.directory / "state.npz", level))
        progress("decoding", 1.0)
        return self._result(run, session.state or {}, len(samples))

    @staticmethod
    def _part(sound: Sound, level: float, start: int, end: int) -> Sound:
        """A changed song at the song's own level: only the new part is cleaned and kept under full scale."""
        sound *= level
        low, high = max(0, start - MARGIN), min(len(sound), end + MARGIN)
        part = without_frame_noise(sound[low:high])
        sound[low:high] = part * level_for(part)
        return sound

    def _changed(self, run: EngineRun, source: Path, folder: Path) -> tuple[Any, float, int, int]:
        """The session that makes the change, the song's level, and the part that will be new."""
        redo = run.operation == "redo"
        level = put_back(source, folder / "old", self.session.saved_metadata, whole=redo)
        old = self.session.restore(folder, "old")
        old.new_branch = lambda root, options: self.session(root, options, "new")
        before = old.options["lyrics"]
        style, lyrics = words_of(run)
        if same_words(before, lyrics):
            lyrics = before
        self.executor.describe_again(old, style, lyrics)
        length = old.timeline.committed
        if redo:
            start, end = pairs(run.working_start, run.working_end, length)
            following = self.executor.next_line(None, before, old.options["lyrics"])
            return old.replace(folder, run.seed, start / SAMPLE_RATE, end / SAMPLE_RATE, None, following), level, start, end
        start = min(length, run.working_start) // PAIR * PAIR
        # A moment later than the frame itself, which Flash finds by rounding down.
        made = old.fork(folder, run.seed, min(length, start + FRAME // 2) / SAMPLE_RATE,
                        overrides={"duration": run.length_samples / SAMPLE_RATE})
        return made, level, start, 0

    @staticmethod
    def _follow(session: Any, progress: Progress) -> None:
        say = session.emit

        def emit(event: str, **fields: Any) -> None:
            say(event, **fields)
            if event == "generation_progress":
                share = min(1.0, fields["current"] / fields["total"]) if fields.get("total") else 0.0
                if fields["stage"] == "dit":
                    progress("decoding", _WRITTEN + (_RENDERED - _WRITTEN) * share)
                else:
                    progress("generating", _PLANNED + (_WRITTEN - _PLANNED) * share)

        session.emit = emit

    def _result(self, run: EngineRun, state: dict[str, Any], length: int) -> RunResult:
        plan = state.get("metadata") or {}
        try:
            tempo = float(plan.get("bpm") or 0) or None
        except (TypeError, ValueError):
            tempo = None

        def planned(name: str) -> str:
            text = str(plan.get(name) or "").strip()
            return "" if text.lower() in ("n/a", "none", "unknown") else text

        return RunResult(
            length_samples=length, style_used=run.style, lyrics=run.lyrics,
            language=run.language or ("" if run.instrumental else planned("language")), tempo=run.tempo or tempo,
            musical_key=run.musical_key or planned("keyscale"),
            time_signature=run.time_signature or planned("timesignature"), engine=dict(self.identity),
        )
