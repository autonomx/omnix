"""Music's turn on the graphics card: the lock, the engine's process and the one run it makes.

The states follow the plan's section 7: ``empty``, ``waiting`` for the lock, ``holding`` it, ``loading``, ``ready``,
``making``, ``leaving``, and ``restoring`` while the lock is kept for a voice engine that was parked. The voice module's
swap controller opens and closes turns; anybody who needs the card may ask music to leave.

No turn begins until somebody has loaded the model by hand (``want``). That is only remembered here, so a service that
was started again has nothing to load.
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.gpu.lock import FileLock, LeaveWhen, lock_path, lock_report, sign_path
from app.gpu.memory import gpu_memory
from app.platform.music.contracts import SAMPLE_RATE, EngineRun, RunResult, RunStatus, TeachingRun

from .engine_process import EngineProcess, Event
from .needs import (
    GPU_MARGIN_GB,
    Free,
    Needs,
    free_now,
    missing_to_load,
    missing_to_make,
    room,
)
from .runs import RunStore
from .styles import StyleShelf

logger = logging.getLogger(__name__)

ENDED_FOR = {
    "call": "Stopped for a call. The take is made again after it.",
    "voice": "Stopped because the voice engine was needed. The take is made again.",
    "stop button": "The song was stopped. Its take is made when the model is loaded again.",
    "unload": "The music model was unloaded. The take is made when it is loaded again.",
}
# The song that is meant when somebody asks what an engine needs.
USUAL_SECONDS = 180.0
TOO_LONG = "The music engine took far longer than this should need, so it was stopped."
UNMEASURED = "What this engine needs hasn't been measured on this computer."
CRASHED = "The music engine stopped by itself. This computer may not have enough memory for the song."
STUCK = "The music engine's process doesn't end. The graphics card is kept until it does."
UNKNOWN = "The music service doesn't know this engine. Restart it."
NOT_LOADED = "The music model isn't loaded. Load it in the Music Studio."
STOPPED = "The song was stopped, so the music model was unloaded."


@dataclass(frozen=True)
class Timing:
    """Seconds. Tests make them short."""

    sign: float = 120.0
    retries: tuple[float, ...] = (60.0, 120.0, 240.0, 480.0, 600.0)
    away: float = 30.0
    kept: float = 300.0
    controller: float = 120.0
    load: float = 600.0
    # How long a take may run: a start, and a share of the song's own length.
    make_base: float = 600.0
    make_per_second: float = 5.0
    # Learning a style may take as long as ten times what was measured for one song in one round.
    teach_per_song: float = 10.0
    # An asked-for leave gives a turn that is still getting ready this long to begin its one take.
    begin: float = 60.0
    memory_back: float = 5.0
    # How long somebody who asks music to leave waits for a leave that is already going on.
    gone: float = 20.0
    tick: float = 0.25


class NotReady(RuntimeError):
    """No run can start now; the job goes back to waiting."""


@dataclass
class Engine:
    """An engine this service can run, and how its process is told to load it."""

    name: str
    needs: Needs | None
    options: dict[str, Any] = field(default_factory=dict)
    # Empty when everything it needs is on disk.
    missing: str = ""
    # What learning a style needs; ``None`` where that wasn't measured.
    teaching: Needs | None = None
    # The Python its process runs in; empty for the service's own.
    python: str = ""


class MusicHost:
    """``engines`` builds an engine by name, or answers ``None`` for one this service doesn't know. Without it the host
    has the one it was given."""

    def __init__(self, engine: Engine, runs: RunStore, *, engines: Callable[[str], Engine | None] | None = None,
                 timing: Timing | None = None,
                 free: Callable[[], Free] = free_now,
                 process: Callable[..., EngineProcess] = EngineProcess) -> None:
        self.engine, self.runs, self.timing = engine, runs, timing or Timing()
        self._engines = engines or (lambda name: self.engine if name == self.engine.name else None)
        self.styles = StyleShelf(runs.folder.parent / "styles")
        self._free, self._process = free, process
        self._changed = threading.Condition(threading.RLock())
        self._gpu: FileLock | None = None
        self._child: EngineProcess | None = None
        self._run: EngineRun | TeachingRun | None = None
        # This turn is for learning a style: no engine is loaded, the learning starts its own process.
        self.teaching = False
        self._status: RunStatus | None = None
        self._closed = False
        self.state = "empty"
        self.turn = 0
        self.voice_parked = False
        self.reason = self.message = ""
        self.leave_after = ""
        # Whether somebody loaded the model by hand and it hasn't been unloaded since, and when.
        self.wanted = False
        self._wanted_at = 0.0
        # Why a wanted model isn't loaded yet, or why one was unloaded.
        self.note = ""
        # Takes that were made, or begun and stopped, in this turn.
        self.takes = 0
        # Loads that failed since an engine was last ready in this turn. The controller ends the turn for one.
        self.failed_loads = 0
        # An engine that didn't end when it was told to, and what follows once it has.
        self._stuck: tuple[EngineProcess, Callable[[], None]] | None = None
        self._generation = 0
        self._tries = 0
        self._not_before = 0.0
        self._since = self._leave_since = self._made = self._seen = time.monotonic()
        self._kept_until = 0.0
        self._before: Free | None = None
        self._held_gb = 0.0
        self._swept = time.monotonic()
        threading.Thread(target=self._watch, name="music-host", daemon=True).start()

    # Turns ------------------------------------------------------------------------------------------------------

    def _to(self, state: str, reason: str = "", message: str = "") -> None:
        self.state, self.reason, self.message = state, reason, message
        if state in ("loading", "ready"):
            self.note = ""
        if state not in ("ready", "making"):
            self.teaching = False
        self._since = time.monotonic()
        self._changed.notify_all()

    def want(self, on: bool, note: str = "") -> dict[str, Any]:
        """Somebody loads the model or unloads it. Loading waits for the controller's turn; unloading answers when the
        memory is back. ``note`` is why it is unloaded, when nobody asked for that."""
        with self._changed:
            if on and self.engine.missing:
                return self._refused("not_installed", self.engine.missing)
            self.wanted, self.note = on, note
            if on:
                # They want it now, whoever music last made room for.
                self._wanted_at, self._not_before = time.monotonic(), 0.0
        if not on:
            self._leave("unload")
        return {"ok": True, **self.report()}

    def waits(self, note: str) -> dict[str, Any]:
        """The controller says why the wanted model isn't loaded yet."""
        with self._changed:
            if self.wanted:
                self.note = note
            return {"ok": True, **self.report()}

    def take(self, turn: int, voice_parked: bool | None = None) -> dict[str, Any]:
        """Open a turn, or say that its controller is still there. Answers at once; ``/health`` tells the rest."""
        with self._changed:
            now = time.monotonic()
            # Numbers only go back with the database, as when a backup is restored. Once nothing is held and the newer
            # turn's controller is long silent, the lower number is the one that counts.
            if turn < self.turn and not (self.state == "empty" and now - self._seen > self.timing.controller):
                return self._refused("old_turn", "Waiting for the graphics card")
            if self.state in ("leaving", "restoring"):
                return self._refused("leaving", "Music is just leaving.")
            if self.state == "empty":
                if self.engine.missing:
                    return self._refused("not_installed", self.engine.missing)
                if not self.wanted:
                    return self._refused("not_loaded", NOT_LOADED)
                if now < self._not_before:
                    return self._refused("away", self.message or "Music lets the others go first.")
                self.leave_after, self.voice_parked, self.takes, self.failed_loads = "", False, 0, 0
                self._generation += 1
                self._to("waiting")
                threading.Thread(target=self._wait_for_gpu, args=(self._generation,), name="music-lock",
                                 daemon=True).start()
            self.turn, self._seen = turn, now
            if voice_parked is not None:
                self.voice_parked = voice_parked
            return {"ok": True, **self.report()}

    def _refused(self, code: str, message: str) -> dict[str, Any]:
        return {**self.report(), "ok": False, "code": code, "message": message}

    def _wait_for_gpu(self, generation: int) -> None:
        deadline = time.monotonic() + self.timing.sign
        sign, gpu, got = FileLock(sign_path()), FileLock(lock_path()), False
        try:
            sign.acquire(alone=True, wait_seconds=2.0)
            while not got and time.monotonic() < deadline and generation == self._generation:
                got = gpu.acquire(alone=True, wait_seconds=0.2)
        except OSError:
            logger.exception("The GPU lock can't be taken")
        with self._changed:
            sign.release()
            if generation != self._generation or self.state != "waiting":
                gpu.release()
                return
            if got:
                self._gpu, self._tries = gpu, 0
                self._to("holding")
                return
            wait = self.timing.retries[min(self._tries, len(self.timing.retries) - 1)]
            self._tries += 1
            self._not_before = time.monotonic() + wait
            self._to("empty", "busy", "Other work is using the graphics card.")

    def give_back(self, turn: int) -> dict[str, Any]:
        """The controller closes the turn: the voice is back, or music wasn't needed after all."""
        with self._changed:
            if turn < self.turn:
                return self._refused("old_turn", "Waiting for the graphics card")
        self._leave("controller")
        with self._changed:
            if self.state == "restoring":
                self._release()
            return {"ok": True, **self.report()}

    def _release(self, reason: str = "", message: str = "") -> None:
        if self._gpu is not None:
            self._gpu.release()
            self._gpu = None
        self.voice_parked, self.leave_after = False, ""
        self._to("empty", reason, message)

    # Leaving ----------------------------------------------------------------------------------------------------

    def leave(self, when: LeaveWhen, by: str) -> dict[str, Any]:
        with self._changed:
            if by == "stop button":
                self.wanted, self.note = False, STOPPED
            # Learning goes on another time from its last saved round, so nobody waits for its end.
            if when == "after_take" and self.state in ("holding", "loading", "making") and not self.teaching:
                if not self.leave_after:
                    self.leave_after, self._leave_since = by, time.monotonic()
                return {"gone": False, "after_take": True, **self.report()}
            if when == "after_take" and self.state == "leaving":
                # The take has just ended. Should the card stay music's, it goes as soon as the engine is gone.
                if not self.leave_after:
                    self.leave_after, self._leave_since = by, float("-inf")
                return {"gone": False, "after_take": True, **self.report()}
        gone = self._leave(by)
        with self._changed:
            return {"gone": gone, "after_take": False, "kept": self.state == "restoring", **self.report()}

    def _leave(self, by: str) -> bool:
        """End the engine and give the card back, or keep the lock for a parked voice. Answers when it is done."""
        with self._changed:
            # Not every leave gives the card back: after a cancelled take only the engine goes.
            if not self._changed.wait_for(lambda: self.state != "leaving", timeout=self.timing.gone):
                return False
            if self.state in ("empty", "restoring"):
                return True
            if by not in ("controller", "unload"):
                self._not_before = max(self._not_before, time.monotonic() + self.timing.away)
            if self.state == "waiting":
                self._generation += 1
                self._to("empty", "asked", "Music lets the others go first.")
                return True
            child = self._stop_run("ended", "", ENDED_FOR.get(by, ENDED_FOR["voice"]))
            self._to("leaving")
        return self._end_then(child, lambda: self._left(by))

    def _left(self, by: str) -> None:
        if self.voice_parked:
            self._kept_until = time.monotonic() + self.timing.kept
            self.leave_after = ""
            self._to("restoring")
        else:
            self._release("asked" if by != "controller" else "")

    def _stop_run(self, state: str, code: str, message: str) -> EngineProcess | None:
        """Close the run that is being made, if any, and hand over the child to end."""
        child, self._child = self._child, None
        if self._status is not None:
            self.runs.save(self._status.model_copy(update={"state": state, "code": code, "message": message}))
            self._run = self._status = None
            self._made = time.monotonic()
            self.takes += 1
        return child

    def _end_then(self, child: EngineProcess | None, then: Callable[[], None]) -> bool:
        """End the engine, then ``then``. While its process is still there the card is too, and the watch tries again."""
        gone = self._end(child)
        with self._changed:
            if self.state != "leaving":
                return gone
            if gone or child is None:
                then()
            else:
                self._stuck = (child, then)
                self.reason, self.message = "stuck", STUCK
            return gone

    def _end(self, child: EngineProcess | None) -> bool:
        if child is None:
            return True
        gone = child.end()
        if not gone:
            logger.error("The music engine's process %s didn't end", child.pid)
        before, self._before = self._before, None
        deadline = time.monotonic() + self.timing.memory_back
        while gone and before is not None and before.gpu is not None and time.monotonic() < deadline:
            free = self._free()
            if free.gpu is None or free.gpu >= before.gpu - 0.5:
                break
            time.sleep(0.1)
        return gone

    # The engine -------------------------------------------------------------------------------------------------

    def use(self, name: str) -> dict[str, Any]:
        """The engine that is wanted from now on. One that is loaded for nothing at the moment goes and the card stays;
        one that is loading or making a song finishes first. Answers when it is done."""
        with self._changed:
            if name == self.engine.name and not self.engine.missing:
                return {"ok": True, **self.report()}
            wanted = self._engines(name)
            if wanted is None:
                return self._refused("unknown_engine", UNKNOWN)
            loaded = self.state == "ready"
            child: EngineProcess | None = None
            if loaded:
                child, self._child = self._child, None
                self._to("leaving")
            elif self.state not in ("empty", "waiting", "holding"):
                return {"ok": True, **self.report()}
        if loaded:
            self._drop_engine(child)
        with self._changed:
            if self.state in ("empty", "waiting", "holding"):
                self.engine = wanted
            return {"ok": True, **self.report()}

    def known(self, names: Iterable[str]) -> list[dict[str, Any]]:
        """These engines, for somebody who chooses one: whether each is installed, and what a song needs with it."""
        card, free = gpu_memory(), self._free()
        found = []
        for name in names:
            engine = self._engines(name)
            if engine is None:
                continue
            gpu = 0.0 if engine.needs is None else engine.needs.gpu_for(USUAL_SECONDS)
            found.append({
                "id": name, "missing": engine.missing or ("" if engine.needs is not None else UNMEASURED),
                "needs_gpu_gb": round(gpu + GPU_MARGIN_GB, 1) if gpu else 0.0,
                "gpu_total_gb": None if card is None else round(card.total_gb, 1),
                "gpu_free_gb": None if free.gpu is None else round(free.gpu, 1)})
        return found

    def room(self, seconds: float, *, teaching: bool = False, **others: Any) -> dict[str, Any]:
        """Whether a song of this length would fit, and what would have to go for it (``needs.room``)."""
        needs = self.engine.teaching if teaching else self.engine.needs
        if needs is None:
            return {"now": False, "beside": False, "parked": False, "never": False, "message": UNMEASURED}
        card = gpu_memory()
        if teaching:
            others["what"] = "Learning a style"
        return room(needs, seconds, self._free(), total_gpu=None if card is None else card.total_gb, **others)

    def load(self, turn: int, seconds: float, *, teaching: bool = False) -> dict[str, Any]:
        """Load the engine for a take; for learning a style, only look whether the memory is there."""
        with self._changed:
            if turn != self.turn or self.state not in ("holding", "loading", "ready", "making"):
                return self._refused("no_turn", "Music doesn't have the graphics card.")
            if self.state != "holding":
                return {"ok": True, **self.report()}
            if self.leave_after and self._made > self._leave_since:
                return self._refused("leaving", "Music is just leaving.")
            needs = self.engine.teaching if teaching else self.engine.needs
            if needs is None:
                return self._refused("unmeasured", UNMEASURED)
            free = self._free()
            missing = missing_to_load(needs, seconds, free)
            if missing:
                self.reason, self.message = "memory", missing
                return self._refused("memory", missing)
            self._before = free
            if teaching:
                self.teaching = True
                self._to("ready")
                return {"ok": True, **self.report()}
            if not self._begin_process():
                return self._refused("load_failed", self.message)
            assert self._child is not None
            self._child.send({"do": "load", "options": self._options(needs)})
            self._to("loading")
            return {"ok": True, **self.report()}

    def _begin_process(self) -> bool:
        """The engine's process; one that can't be started counts as an engine that can't be loaded."""
        try:
            own = {"python": self.engine.python} if self.engine.python else {}
            self._child = self._process(self.engine.name, self._on_event, **own)
        except OSError as exc:
            logger.exception("The music engine's process can't be started")
            self.failed_loads += 1
            self.reason, self.message = "load_failed", f"The music engine can't be started ({type(exc).__name__})."
            return False
        return True

    def _options(self, needs: Needs) -> dict[str, Any]:
        return {**self.engine.options, **({"gpu_limit_gb": needs.gpu_limit} if needs.gpu_limit else {})}

    def _other_kind(self) -> NotReady:
        """The turn was opened for the other kind of work: the card stays, and the controller loads what is next."""
        child, self._child = self._child, None
        if child is None:
            self._to("holding")
            return NotReady("this turn is for other work")
        self._to("leaving")
        threading.Thread(target=self._drop_engine, args=(child,), name="music-other-kind", daemon=True).start()
        return NotReady("this turn is for other work")

    def _is_other(self, engine: str) -> bool:
        """A run that was prepared for another engine than the one that is here. The controller changes the engine."""
        return bool(engine) and engine != self.engine.name

    def teach(self, turn: int, run: TeachingRun, *, engine: str = "") -> RunStatus:
        """Learn a style, or say how far the run with this key is."""
        with self._changed:
            known = self.status(run.key)
            if known.state not in ("missing", "ended"):
                return known
            if self.state != "ready" or turn != self.turn or self.engine.teaching is None:
                raise NotReady("no turn is open")
            if self._is_other(engine):
                raise NotReady("another engine is here")
            if not self.teaching:
                raise self._other_kind()
            songs = [self.runs.songs(run.key) / f"{number:04d}.flac" for number in range(1, len(run.songs) + 1)]
            if not all(song.is_file() for song in songs):
                raise NotReady("the recordings haven't arrived")
            begun = self.runs.begin(run)
            if not self._begin_process():
                self.runs.save(begun.model_copy(update={"state": "ended", "message": self.message}))
                raise NotReady(self.message)
            assert self._child is not None
            self._status, self._run = begun, run
            self._child.send({
                "do": "teach", "options": self._options(self.engine.teaching), "run": run.model_dump(mode="json"),
                "songs": [str(song) for song in songs], "work": str(self.runs.learning(run.key)),
                "target": str(self.runs.style(run.key))})
            self._to("making")
            return self._status

    def start(self, turn: int, run: EngineRun, *, engine: str = "") -> RunStatus:
        """Start a run, or return the one that has this key already."""
        with self._changed:
            known = self.status(run.key)
            if known.state not in ("missing", "ended"):
                return known
            if self.state != "ready" or turn != self.turn or self.engine.needs is None:
                raise NotReady("no engine is loaded in this turn")
            if self._is_other(engine):
                raise NotReady("another engine is here")
            if self.teaching:
                raise self._other_kind()
            if self._child is None:
                raise NotReady("no engine is loaded in this turn")
            if run.trained_style and not self.styles.has(run.trained_style):
                raise NotReady("the style hasn't arrived")
            if run.sounds_like and not self.runs.reference(run.key).is_file():
                raise NotReady("the recording to sound like hasn't arrived")
            seconds = run.length_samples / SAMPLE_RATE
            missing = missing_to_make(self.engine.needs, seconds, self._free(), self._held_gb)
            if missing:
                self.reason, self.message = "memory", missing
                self.leave_after, self._leave_since = "memory", float("-inf")
                raise NotReady(missing)
            source = self.runs.source(run.key)
            self._status = self.runs.begin(run)
            self._run = run
            self._child.send({
                "do": "make", "run": run.model_dump(mode="json"), "target": str(self.runs.sound(run.key)),
                "source": str(source) if source.exists() else None,
                "reference": str(self.runs.reference(run.key)) if run.sounds_like else None,
                "style": str(self.styles.worn(run.trained_style)) if run.trained_style else None})
            self._to("making")
            return self._status

    def status(self, key: str) -> RunStatus:
        with self._changed:
            if self._status is not None and self._status.key == key:
                return self._status
            return self.runs.status(key)

    def cancel(self, key: str) -> None:
        """Stop a run. The engine can't stop by itself, so its process ends; the turn stays."""
        with self._changed:
            if self._status is None or self._status.key != key:
                return
            child = self._stop_run("ended", "", "Cancelled.")
            self._to("leaving")
        self._drop_engine(child)

    def _drop_engine(self, child: EngineProcess | None, reason: str = "", message: str = "") -> None:
        """End the engine but keep the card: it can be loaded again for the next take."""
        self._end_then(child, lambda: self._to("holding", reason, message))

    def _on_event(self, child: EngineProcess, event: Event) -> None:
        kind = event.get("event")
        with self._changed:
            if child is not self._child:
                return
            if kind == "progress" and self._status is not None:
                self._status = self._status.model_copy(update={
                    "stage": str(event.get("stage", "")), "progress": float(event.get("progress", 0.0))})
                return
            if kind == "loaded" and self.state == "loading":
                free = self._free()
                if self._before is not None and self._before.gpu is not None and free.gpu is not None:
                    self._held_gb = max(0.0, self._before.gpu - free.gpu)
                self.failed_loads = 0
                self._to("ready")
                return
            if kind == "done" and self._status is not None:
                self.runs.save(self._status.model_copy(update={
                    "state": "done", "stage": "", "progress": 1.0,
                    "result": RunResult.model_validate(event.get("result") or {})}))
                self._run = self._status = None
                self._made = time.monotonic()
                self.takes += 1
                if not self.teaching:
                    self._to("ready")
                    return
                # What learnt a style can't make takes: the next one gets an engine.
                ended, self._child = self._child, None
                code = message = ""
            elif kind in ("failed", "exit"):
                code = str(event.get("code", "")) if kind == "failed" else "engine_stopped"
                message = str(event.get("message", "")) if kind == "failed" else CRASHED
                self.failed_loads += self.state == "loading"
                ended = self._stop_run("failed", code, message)
            else:
                return
            self._to("leaving", code, message)
        # Whatever went wrong, the next take gets a fresh engine.
        self._drop_engine(ended, code, message)

    # Watching ---------------------------------------------------------------------------------------------------

    def _watch(self) -> None:
        while not self._closed:
            time.sleep(self.timing.tick)
            try:
                self._look()
            except Exception:
                logger.exception("Music's watch failed")

    def _longest(self, run: EngineRun | TeachingRun) -> float:
        if isinstance(run, TeachingRun):
            return self.timing.make_base + self.timing.teach_per_song * run.rounds * len(run.songs)
        return self.timing.make_base + self.timing.make_per_second * run.length_samples / SAMPLE_RATE

    def _look(self) -> None:
        now = time.monotonic()
        leave = ""
        child: EngineProcess | None = None
        overdue = ("", "")
        with self._changed:
            stuck, self._stuck = self._stuck, None
        if stuck is not None:
            self._end_then(*stuck)
            return
        with self._changed:
            waited = now - self._since
            alone = now - self._seen > self.timing.controller
            if self.state == "restoring" and now > self._kept_until:
                logger.warning("The voice engine didn't come back in time; the GPU lock is released")
                self._release("voice_missing")
            elif self.state == "making" and self._run is not None and waited > self._longest(self._run):
                overdue = ("took_too_long", TOO_LONG)
            elif self.state == "loading" and waited > self.timing.load:
                overdue = ("load_failed", "The music engine didn't finish loading.")
            elif (self.state in ("waiting", "holding", "ready") or self.teaching) and alone:
                leave = "controller"
            elif self.state == "making" and alone and not self.leave_after:
                self.leave_after, self._leave_since = "controller", now
            elif self.leave_after and self.state in ("holding", "ready") and (
                    # A take was made since it was asked, or none began.
                    self._made > self._leave_since
                    or now - max(self._since, self._leave_since) > self.timing.begin):
                leave = self.leave_after
            if overdue[0]:
                self.failed_loads += self.state == "loading"
                child = self._stop_run("failed", *overdue)
                self._to("leaving", *overdue)
        if overdue[0]:
            self._drop_engine(child, *overdue)
        if leave:
            self._leave(leave)
        if now - self._swept > 3600:
            self._swept = now
            self.runs.sweep()
            self.styles.sweep()

    # What is going on -------------------------------------------------------------------------------------------

    def report(self) -> dict[str, Any]:
        with self._changed:
            now = time.monotonic()
            needs = self.engine.needs
            return {
                "state": self.state, "engine": self.engine.name, "turn": self.turn, "reason": self.reason,
                "message": self.message, "run_key": self._status.key if self._status else "",
                "installed": not self.engine.missing, "missing": self.engine.missing, "measured": needs is not None,
                "needs": {} if needs is None else {
                    "gpu": needs.gpu_limit, "ram": needs.ram, "commit": needs.commit,
                    "songs": [list(song) for song in needs.songs], "gpu_load": needs.gpu_load},
                "voice_parked": self.voice_parked, "leave_asked": self.leave_after,
                "wanted": self.wanted, "wanted_seconds": round(now - self._wanted_at, 1) if self.wanted else None,
                "note": self.note, "takes": self.takes, "teaching": self.teaching, "failed_loads": self.failed_loads,
                "next_try_seconds": round(max(0.0, self._not_before - now), 1),
                "state_seconds": round(now - self._since, 1), "lock": lock_report(),
            }

    def close(self) -> None:
        """The service stops: end the engine, let go of the card."""
        self._closed = True
        with self._changed:
            self._generation += 1
            child = self._stop_run("ended", "", "The music service was stopped.")
            if self._stuck is not None:
                (child, _then), self._stuck = self._stuck, None
            self._to("leaving")
        self._end(child)
        with self._changed:
            self._release()


def runs_folder(root: Path) -> Path:
    return root / "music" / "runs"
