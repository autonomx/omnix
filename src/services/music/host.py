"""Music's turn on the graphics card: the lock, the engine's process and the one run it makes.

The states follow the plan's section 7: ``empty``, ``waiting`` for the lock, ``holding`` it, ``loading``, ``ready``,
``making``, ``leaving``, and ``restoring`` while the lock is kept for a voice engine that was parked. The voice module's
swap controller opens and closes turns; anybody who needs the card may ask music to leave.
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.gpu.lock import FileLock, LeaveWhen, lock_path, lock_report, sign_path
from app.gpu.memory import gpu_memory
from app.platform.music.contracts import SAMPLE_RATE, EngineRun, RunResult, RunStatus

from .engine_process import EngineProcess, Event
from .needs import Free, Needs, free_now, missing_to_load, missing_to_make, room
from .runs import RunStore

logger = logging.getLogger(__name__)

ENDED_FOR = {
    "call": "Stopped for a call. The take is made again after it.",
    "voice": "Stopped because the voice engine was needed. The take is made again.",
    "stop button": "The song was stopped. Its take is made again later.",
}
TOO_LONG = "The music engine took far longer than this song should need, so it was stopped."
UNMEASURED = "What this engine needs hasn't been measured on this computer."
CRASHED = "The music engine stopped by itself. This computer may not have enough memory for the song."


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
    # An asked-for leave gives a turn that is still getting ready this long to begin its one take.
    begin: float = 60.0
    memory_back: float = 5.0
    tick: float = 0.25


class NotReady(RuntimeError):
    """No run can start now; the job goes back to waiting."""


@dataclass
class Engine:
    """The engine this service runs, and how its process is told to load it."""

    name: str
    needs: Needs | None
    options: dict[str, Any] = field(default_factory=dict)
    # Empty when everything it needs is on disk.
    missing: str = ""


class MusicHost:
    def __init__(self, engine: Engine, runs: RunStore, *, timing: Timing | None = None,
                 free: Callable[[], Free] = free_now,
                 process: Callable[..., EngineProcess] = EngineProcess) -> None:
        self.engine, self.runs, self.timing = engine, runs, timing or Timing()
        self._free, self._process = free, process
        self._changed = threading.Condition(threading.RLock())
        self._gpu: FileLock | None = None
        self._child: EngineProcess | None = None
        self._run: EngineRun | None = None
        self._status: RunStatus | None = None
        self._closed = False
        self.state = "empty"
        self.turn = 0
        self.voice_parked = False
        self.reason = self.message = ""
        self.leave_after = ""
        # Takes that were made, or begun and stopped, in this turn.
        self.takes = 0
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
        self._since = time.monotonic()
        self._changed.notify_all()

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
                if now < self._not_before:
                    return self._refused("away", self.message or "Music lets the others go first.")
                self.leave_after, self.voice_parked, self.takes = "", False, 0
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
            if when == "after_take" and self.state in ("holding", "loading", "making"):
                if not self.leave_after:
                    self.leave_after, self._leave_since = by, time.monotonic()
                return {"gone": False, "after_take": True, **self.report()}
        gone = self._leave(by)
        with self._changed:
            return {"gone": gone, "after_take": False, "kept": self.state == "restoring", **self.report()}

    def _leave(self, by: str) -> bool:
        """End the engine and give the card back, or keep the lock for a parked voice. Answers when it is done."""
        with self._changed:
            if self.state == "leaving":
                self._changed.wait_for(lambda: self.state != "leaving", timeout=30.0)
                return self.state != "leaving"
            if self.state in ("empty", "restoring"):
                return True
            if by != "controller":
                self._not_before = max(self._not_before, time.monotonic() + self.timing.away)
            if self.state == "waiting":
                self._generation += 1
                self._to("empty", "asked", "Music lets the others go first.")
                return True
            child = self._stop_run("ended", "", ENDED_FOR.get(by, ENDED_FOR["voice"]))
            self._to("leaving")
        gone = self._end(child)
        with self._changed:
            if self.voice_parked:
                self._kept_until = time.monotonic() + self.timing.kept
                self.leave_after = ""
                self._to("restoring")
            else:
                self._release("asked" if by != "controller" else "")
            return gone

    def _stop_run(self, state: str, code: str, message: str) -> EngineProcess | None:
        """Close the run that is being made, if any, and hand over the child to end."""
        child, self._child = self._child, None
        if self._status is not None:
            self.runs.save(self._status.model_copy(update={"state": state, "code": code, "message": message}))
            self._run = self._status = None
            self._made = time.monotonic()
            self.takes += 1
        return child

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

    def room(self, seconds: float, **others: Any) -> dict[str, Any]:
        """Whether a song of this length would fit, and what would have to go for it (``needs.room``)."""
        if self.engine.needs is None:
            return {"now": False, "beside": False, "parked": False, "never": False, "message": UNMEASURED}
        card = gpu_memory()
        return room(self.engine.needs, seconds, self._free(), total_gpu=None if card is None else card.total_gb,
                    **others)

    def load(self, turn: int, seconds: float) -> dict[str, Any]:
        with self._changed:
            if turn != self.turn or self.state not in ("holding", "loading", "ready", "making"):
                return self._refused("no_turn", "Music doesn't have the graphics card.")
            if self.state != "holding":
                return {"ok": True, **self.report()}
            if self.engine.needs is None:
                return self._refused("unmeasured", UNMEASURED)
            free = self._free()
            missing = missing_to_load(self.engine.needs, seconds, free)
            if missing:
                self.reason, self.message = "memory", missing
                return self._refused("memory", missing)
            self._before = free
            options = dict(self.engine.options)
            if self.engine.needs.gpu_limit:
                options["gpu_limit_gb"] = self.engine.needs.gpu_limit
            self._child = self._process(self.engine.name, self._on_event)
            self._child.send({"do": "load", "options": options})
            self._to("loading")
            return {"ok": True, **self.report()}

    def start(self, turn: int, run: EngineRun) -> RunStatus:
        """Start a run, or return the one that has this key already."""
        with self._changed:
            known = self.status(run.key)
            if known.state not in ("missing", "ended"):
                return known
            if self.state != "ready" or turn != self.turn or self._child is None or self.engine.needs is None:
                raise NotReady("no engine is loaded in this turn")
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
                "source": str(source) if source.exists() else None})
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
        self._end(child)
        with self._changed:
            if self.state == "leaving":
                self._to("holding", reason, message)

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
                self._to("ready")
                return
            if kind == "done" and self._status is not None:
                self.runs.save(self._status.model_copy(update={
                    "state": "done", "stage": "", "progress": 1.0,
                    "result": RunResult.model_validate(event.get("result") or {})}))
                self._run = self._status = None
                self._made = time.monotonic()
                self.takes += 1
                self._to("ready")
                return
            if kind not in ("failed", "exit"):
                return
            code = str(event.get("code", "")) if kind == "failed" else "engine_stopped"
            message = str(event.get("message", "")) if kind == "failed" else CRASHED
            ended = self._stop_run("failed", code, message)
            self._to("leaving")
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

    def _look(self) -> None:
        now = time.monotonic()
        leave = ""
        child: EngineProcess | None = None
        overdue = ("", "")
        with self._changed:
            waited = now - self._since
            alone = now - self._seen > self.timing.controller
            if self.state == "restoring" and now > self._kept_until:
                logger.warning("The voice engine didn't come back in time; the GPU lock is released")
                self._release("voice_missing")
            elif self.state == "making" and self._run is not None and waited > (
                    self.timing.make_base + self.timing.make_per_second * self._run.length_samples / SAMPLE_RATE):
                overdue = ("took_too_long", TOO_LONG)
            elif self.state == "loading" and waited > self.timing.load:
                overdue = ("load_failed", "The music engine didn't finish loading.")
            elif self.state in ("waiting", "holding", "ready") and alone:
                leave = "controller"
            elif self.state == "making" and alone and not self.leave_after:
                self.leave_after, self._leave_since = "controller", now
            elif self.leave_after and self.state in ("holding", "ready") and (
                    # A take was made since it was asked, or none began.
                    self._made > self._leave_since
                    or now - max(self._since, self._leave_since) > self.timing.begin):
                leave = self.leave_after
            if overdue[0]:
                child = self._stop_run("failed", *overdue)
                self._to("leaving")
        if overdue[0]:
            self._drop_engine(child, *overdue)
        if leave:
            self._leave(leave)
        if now - self._swept > 3600:
            self._swept = now
            self.runs.sweep()

    # What is going on -------------------------------------------------------------------------------------------

    def report(self) -> dict[str, Any]:
        with self._changed:
            now = time.monotonic()
            needs = self.engine.needs
            return {
                "state": self.state, "engine": self.engine.name, "turn": self.turn, "reason": self.reason,
                "message": self.message, "run_key": self._status.key if self._status else "",
                "installed": not self.engine.missing, "measured": needs is not None,
                "needs": {} if needs is None else {
                    "gpu": needs.gpu_limit, "ram": needs.ram, "commit": needs.commit,
                    "songs": [list(song) for song in needs.songs], "gpu_load": needs.gpu_load},
                "voice_parked": self.voice_parked, "leave_asked": self.leave_after,
                "takes": self.takes,
                "next_try_seconds": round(max(0.0, self._not_before - now), 1),
                "state_seconds": round(now - self._since, 1), "lock": lock_report(),
            }

    def close(self) -> None:
        """The service stops: end the engine, let go of the card."""
        self._closed = True
        with self._changed:
            self._generation += 1
            child = self._stop_run("ended", "", "The music service was stopped.")
            self._to("leaving")
        self._end(child)
        with self._changed:
            self._release()


def runs_folder(root: Path) -> Path:
    return root / "music" / "runs"
