"""Changing a song's singer: one process at a time, beside everybody on the card but a song that is being made (plan,
section 16).

It has nothing to do with music's own turns: the model that makes songs isn't loaded for it, and when that one has the
card it is asked to leave after its take. The process begins when somebody asked for another singer, and ends with its
song. Whoever changes several songs loads the singer by hand (``want``): then it stays until it is unloaded, or until
the model that makes songs is loaded. Between its songs it holds no lock, as any other model that waits for work.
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
SONG_IS_MADE = "A song is being made. Load the singer when it is done."
ANOTHER = "Waiting for the song before it"
CRASHED = "The singer stopped by itself. This computer may not have enough memory for it."
TOO_LONG = "Changing the singer took far too long and was stopped."
LOAD_TOO_LONG = "Loading the singer took far too long and was stopped."
LOADING = "Waiting for the singer to be loaded"
MUSIC_IS_LOADED = "The music model is loaded, and the two don't stay in memory together. Unload it first. Changing one \
song's singer works without loading anything."
MADE_ROOM = "The singer was unloaded to make room for the music model."
CANT_START = "The singer couldn't be started."
STUCK = "The singer's process doesn't end. It is tried again."
_AGAIN_SECONDS = 5.0


class SingerDesk:
    def __init__(self, runs: RunStore, leave: Callable[[], object], *, engine: str = "singer",
                 free: Callable[[], Free] = free_now, missing: Callable[[], str] = singer_missing,
                 options: Callable[[], dict[str, Any]] = singer_options, longest: float = 1800.0,
                 music_wanted: Callable[[], bool] = lambda: False) -> None:
        """``leave`` asks the engine that makes songs to give the card back after its take; ``music_wanted`` says whether
        somebody has loaded that one."""
        self.runs, self._leave, self._engine, self._free = runs, leave, engine, free
        self._missing, self._options, self._longest, self._music_wanted = missing, options, longest, music_wanted
        self._mutex = threading.RLock()
        self._status: RunStatus | None = None
        self._child: EngineProcess | None = None
        self._card = contextlib.ExitStack()
        self._timer: threading.Timer | None = None
        # A process that was ended and is still there. Its lock is held until it is gone.
        self._stuck: EngineProcess | None = None
        # Whether somebody loaded the singer by hand and it wasn't unloaded since, how far that is, and why it went.
        self.wanted = self.loaded = self._loading = False
        self.note = ""

    def report(self, free: Free | None = None) -> dict[str, Any]:
        """Whether a song could be sung now, so that nobody takes the voices out of two songs for nothing."""
        missing, waits_for = self._missing(), ""
        if self._stuck is not None:
            waits_for = STUCK
        elif self._status is not None:
            waits_for = ANOTHER
        elif self._loading:
            waits_for = LOADING
        # The memory of the model that makes songs comes back: it leaves the card for whoever asks for it.
        elif not missing and not self.loaded and not music_has_gpu():
            waits_for = self._short(free)
        return {"installed": not missing, "missing": missing, "waits_for": waits_for, "wanted": self.wanted,
                "loaded": self.loaded, "note": self.note}

    def _short(self, free: Free | None = None) -> str:
        short = missing_to_load(needs_of(self._engine) or Needs(), 0, free or self._free())
        return short.replace("Music needs", "Changing the singer needs")

    @staticmethod
    def _not_now(code: str, message: str) -> dict[str, Any]:
        return {"ok": False, "code": code, "message": message}

    # Loaded by hand ---------------------------------------------------------------------------------------------

    def want(self, on: bool) -> dict[str, Any]:
        """Somebody loads the singer or unloads it. A song that is being sung is finished either way."""
        with self._mutex:
            if on and not self.wanted:
                if missing := self._missing():
                    return self._not_now("not_installed", missing)
                if self._music_wanted():
                    return self._not_now("music_is_loaded", MUSIC_IS_LOADED)
                self.wanted, self.note = True, ""
                if self._status is None:
                    self._load()
                if not self.wanted:
                    why, self.note = self.note, ""
                    return self._not_now("not_loaded", why)
            elif not on:
                self._unwanted("")
            return {"ok": True, **self.report()}

    def make_room(self) -> None:
        """The model that makes songs was loaded: the singer goes, after its song if it has one."""
        with self._mutex:
            if self.wanted:
                self._unwanted(MADE_ROOM)

    def _unwanted(self, note: str) -> None:
        self.wanted, self.note = False, note
        if self._status is None:
            self._rest(keep=False)

    def _load(self) -> None:
        """Load the singer to stay, into the process that has just sung if there is one. When it can't be, the wish is
        over and ``note`` says why."""
        if self._stuck is not None:
            self._unwanted(STUCK)
            return
        try:
            self._card.enter_context(gpu_together())
            if short := "" if self._child is not None else self._short():
                self._unwanted(short)
                return
            self._loading = True
            self._send({"do": "load", "options": self._options()})
        except GpuTaken:
            self._unwanted(SONG_IS_MADE)
        except Exception:  # whatever it was, the card and the desk have to be free again
            logger.exception("The singer's process can't be started")
            self._unwanted(CANT_START)

    # Songs ------------------------------------------------------------------------------------------------------

    def sing(self, key: str, shift: SingerShift) -> dict[str, Any]:
        """Begin, or say why it can't be now. A run that is going on or is done is only told."""
        answer = self._begin(key, shift)
        if answer.get("code") == "music_has_gpu":
            # Not while this desk is held: the engine that makes songs asks it things too.
            self._leave()
        return answer

    def _begin(self, key: str, shift: SingerShift) -> dict[str, Any]:
        with self._mutex:
            status = self.runs.status(key)
            if status.state in ("running", "done", "failed"):
                return {"ok": True, "run": status.model_dump(mode="json")}
            if self._stuck is not None:
                return self._not_now("busy", STUCK)
            if self._status is not None or self._loading:
                return self._not_now("busy", LOADING if self._loading else ANOTHER)
            if missing := self._missing():
                return self._not_now("not_installed", missing)
            if not self.runs.source(key).is_file() or not self.runs.reference(key).is_file():
                return self._not_now("no_sound", "The recordings didn't arrive.")
            try:
                self._card.enter_context(gpu_together())
            except GpuTaken:
                return self._not_now("music_has_gpu", SONG_GOES_FIRST)
            try:
                if short := "" if self.loaded else self._short():
                    self._card.close()
                    return self._not_now("no_memory", short)
                self._status = self.runs.open(key, "listening")
                self._send({"do": "sing", "options": self._options(), "source": str(self.runs.source(key)),
                            "reference": str(self.runs.reference(key)), "shift": shift,
                            "target": str(self.runs.sound(key))})
            except BaseException:
                self._ended("failed", "singer_failed", CANT_START)
                raise
            assert self._status is not None
            return {"ok": True, "run": self._status.model_dump(mode="json")}

    def _send(self, command: dict[str, Any]) -> None:
        """Give the process its work, and only so much time for it."""
        if self._child is None:
            self._child = EngineProcess(self._engine, self._on_event)
        self._timer = threading.Timer(self._longest, self._overdue, (self._child,))
        self._timer.daemon = True
        self._timer.start()
        self._child.send(command)

    def _on_event(self, child: EngineProcess, event: Event) -> None:
        kind = event.get("event")
        with self._mutex:
            if child is not self._child:
                return
            if self._status is None:
                self._while_no_song(str(kind), str(event.get("message", "")))
            elif kind == "progress":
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

    def _while_no_song(self, kind: str, message: str) -> None:
        if kind == "loaded" and self._loading:
            self._rest(keep=True)
            self.loaded = True
        elif kind == "failed":
            self._unwanted(message)
        elif kind == "exit":
            self._unwanted(CRASHED)

    def _overdue(self, child: EngineProcess) -> None:
        with self._mutex:
            if child is not self._child:
                return
            if self._status is not None:
                self._ended("failed", "took_too_long", TOO_LONG)
            elif self._loading:
                self._unwanted(LOAD_TOO_LONG)

    def cancel(self, key: str) -> None:
        with self._mutex:
            if self._status is not None and self._status.key == key:
                self._ended("ended", "", "Cancelled.")

    def close(self) -> None:
        with self._mutex:
            self._unwanted("")
            if self._status is not None:
                self._ended("ended", "", "The music service was stopped.")
            if self._stuck is not None:
                self._stuck.end()
                self._stuck = None
                self._card.close()

    def _rest(self, *, keep: bool) -> None:
        """The work is over: give the card back, and end the process unless it is to stay."""
        timer, self._timer, self._loading = self._timer, None, False
        if timer is not None:
            timer.cancel()
        if not keep:
            child, self._child, self.loaded = self._child, None, False
            if child is not None:
                self._end(child)
        if self._stuck is None:
            self._card.close()

    def _end(self, child: EngineProcess) -> None:
        """End a process. While it is still there the card isn't free either, so its lock stays, and it is tried again."""
        if child.end():
            self._stuck = None
            return
        logger.error("The singer's process %s didn't end", child.pid)
        self._stuck = child
        again = threading.Timer(_AGAIN_SECONDS, self._try_again, (child,))
        again.daemon = True
        again.start()

    def _try_again(self, child: EngineProcess) -> None:
        with self._mutex:
            if child is self._stuck:
                self._end(child)
                if self._stuck is None:
                    self._card.close()

    def _ended(self, state: str, code: str = "", message: str = "", result: RunResult | None = None) -> None:
        """Give the card back, and only then say how it went. A singer that is wanted stays; after anything but a good
        end it begins again in a new process."""
        status, self._status = self._status, None
        self._rest(keep=self.wanted and state == "done")
        if status is not None:
            self.runs.save(status.model_copy(update={
                "state": state, "stage": "", "code": code, "message": message, "result": result,
                "progress": 1.0 if state == "done" else status.progress}))
        if self.wanted and not self.loaded:
            self._load()


__all__ = ["SingerDesk"]
