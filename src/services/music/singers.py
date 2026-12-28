"""Changing a song's singer: one short-lived process at a time, beside everybody on the card but a song that is being made
(plan, section 16).

It has nothing to do with music's own turns: the model that makes songs isn't loaded for it, and when that one has the
card it is asked to leave after its take. The process begins only when somebody asked for another singer, and ends with
its song.
"""
from __future__ import annotations

import contextlib
import logging
import threading
from collections.abc import Callable
from typing import Any

from app.gpu.lock import GpuTaken, gpu_together, music_has_gpu
from app.platform.music.contracts import RunResult, RunStatus, SingerShift

from .engine_files import singer_missing, singer_options
from .engine_process import EngineProcess, Event
from .needs import Free, Needs, free_now, missing_to_load, needs_of
from .runs import RunStore

logger = logging.getLogger(__name__)

SONG_GOES_FIRST = "Waiting for the graphics card"
ANOTHER = "Waiting for the song before it"
CRASHED = "The singer stopped by itself. This computer may not have enough memory for it."
TOO_LONG = "Changing the singer took far too long and was stopped."


class SingerDesk:
    def __init__(self, runs: RunStore, leave: Callable[[], object], *, engine: str = "singer",
                 free: Callable[[], Free] = free_now, missing: Callable[[], str] = singer_missing,
                 options: Callable[[], dict[str, Any]] = singer_options, longest: float = 1800.0) -> None:
        """``leave`` asks the engine that makes songs to give the card back after its take."""
        self.runs, self._leave, self._engine, self._free = runs, leave, engine, free
        self._missing, self._options, self._longest = missing, options, longest
        self._mutex = threading.RLock()
        self._status: RunStatus | None = None
        self._child: EngineProcess | None = None
        self._card = contextlib.ExitStack()
        self._timer: threading.Timer | None = None

    def report(self, free: Free | None = None) -> dict[str, Any]:
        """Whether a song could be sung now, so that nobody takes the voices out of two songs for nothing."""
        missing, waits_for = self._missing(), ""
        if self._status is not None:
            waits_for = ANOTHER
        # The memory of the model that makes songs comes back: it leaves the card for whoever asks for it.
        elif not missing and not music_has_gpu():
            waits_for = self._short(free)
        return {"installed": not missing, "missing": missing, "waits_for": waits_for}

    def _short(self, free: Free | None = None) -> str:
        short = missing_to_load(needs_of(self._engine) or Needs(), 0, free or self._free())
        return short.replace("Music needs", "Changing the singer needs")

    @staticmethod
    def _not_now(code: str, message: str) -> dict[str, Any]:
        return {"ok": False, "code": code, "message": message}

    def sing(self, key: str, shift: SingerShift) -> dict[str, Any]:
        """Begin, or say why it can't be now. A run that is going on or is done is only told."""
        with self._mutex:
            status = self.runs.status(key)
            if status.state in ("running", "done", "failed"):
                return {"ok": True, "run": status.model_dump(mode="json")}
            if self._status is not None:
                return self._not_now("busy", ANOTHER)
            if missing := self._missing():
                return self._not_now("not_installed", missing)
            if not self.runs.source(key).is_file() or not self.runs.reference(key).is_file():
                return self._not_now("no_sound", "The recordings didn't arrive.")
            try:
                self._card.enter_context(gpu_together())
            except GpuTaken:
                self._leave()
                return self._not_now("music_has_gpu", SONG_GOES_FIRST)
            try:
                if short := self._short():
                    self._card.close()
                    return self._not_now("no_memory", short)
                self._begin(key, shift)
            except BaseException:
                self._ended("failed", "singer_failed", "The singer couldn't be started.")
                raise
            assert self._status is not None
            return {"ok": True, "run": self._status.model_dump(mode="json")}

    def _begin(self, key: str, shift: SingerShift) -> None:
        self._status = self.runs.open(key, "listening")
        self._child = EngineProcess(self._engine, self._on_event)
        self._timer = threading.Timer(self._longest, self._overdue, (self._child,))
        self._timer.daemon = True
        self._timer.start()
        self._child.send({"do": "sing", "options": self._options(), "source": str(self.runs.source(key)),
                          "reference": str(self.runs.reference(key)), "shift": shift,
                          "target": str(self.runs.sound(key))})

    def _on_event(self, child: EngineProcess, event: Event) -> None:
        kind = event.get("event")
        with self._mutex:
            if child is not self._child or self._status is None:
                return
            if kind == "progress":
                stage, share = str(event.get("stage", "")), float(event.get("progress", 0.0))
                if stage != self._status.stage or share - self._status.progress >= 0.02:
                    self._status = self.runs.save(self._status.model_copy(update={"stage": stage, "progress": share}))
            elif kind == "done":
                result = RunResult.model_validate(event.get("result") or {})
                self._ended("done", result=result)
            elif kind == "failed":
                self._ended("failed", str(event.get("code", "")), str(event.get("message", "")))
            elif kind == "exit":
                self._ended("failed", "singer_stopped", CRASHED)

    def _overdue(self, child: EngineProcess) -> None:
        with self._mutex:
            if child is self._child:
                self._ended("failed", "took_too_long", TOO_LONG)

    def cancel(self, key: str) -> None:
        with self._mutex:
            if self._status is not None and self._status.key == key:
                self._ended("ended", "", "Cancelled.")

    def close(self) -> None:
        with self._mutex:
            if self._status is not None:
                self._ended("ended", "", "The music service was stopped.")

    def _ended(self, state: str, code: str = "", message: str = "", result: RunResult | None = None) -> None:
        """End the process, give the card back, and only then say how it went."""
        status, self._status = self._status, None
        child, self._child = self._child, None
        timer, self._timer = self._timer, None
        if timer is not None:
            timer.cancel()
        if child is not None and not child.end():
            logger.error("The singer's process %s didn't end", child.pid)
        self._card.close()
        if status is not None:
            self.runs.save(status.model_copy(update={
                "state": state, "stage": "", "code": code, "message": message, "result": result,
                "progress": 1.0 if state == "done" else status.progress}))


__all__ = ["SingerDesk"]
