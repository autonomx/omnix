"""The voice engine and a song that is being made (Music Studio plan §7).

Every load goes through ``VoiceOnCard.loading``: it takes the GPU lock together with everybody but music, and asks
music to leave when music has it. When a song needs the voice engine's memory, the swap controller parks the engine:
the service unloads it, keeps its place as owner, and remembers here that it is parked. A call then gets the voice
back at once; a reply or a job is refused (423) and music leaves after its take.
"""
from __future__ import annotations

import contextlib
import logging
import threading
import time
from collections.abc import Callable, Iterator
from typing import Any

from app.runtime.gpu_lock import (
    FileLock,
    GpuTaken,
    ask_music_to_leave,
    lock_path,
    lock_report,
    music_has_gpu,
)
from services.helper_models import held_vram_gb

logger = logging.getLogger(__name__)

PARKED_STATUS = 423  # what a refused request is answered with; the middleware makes it ``music_has_gpu``
# Music lets go of the lock a moment after it says that its memory is back.
LOCK_WAIT_SECONDS = 2.0
ASK_SECONDS = 2.0
# Even with "Make it now": a request that was just let through hasn't begun to speak yet.
JUST_ASKED_SECONDS = 10.0
_GB = 1024 ** 3


class VoiceParked(GpuTaken):
    """The voice engine is unloaded for a song; a reply or a job waits for the end of the take."""

    def __init__(self) -> None:
        super().__init__("A song is being made. The voice is back after this song.")


class SongDidntLeave(RuntimeError):
    """Music has the card, didn't answer, and too little memory is free beside it."""


def enough_free(engine: str) -> bool:
    """Whether the memory for ``engine`` is really free now. Unknown is no."""
    from app.models.host_memory import available_commit_bytes
    from app.platform.voice.swap_controller import HOST_MEMORY_GB, vram_estimate
    from app.providers.gpu_report import gpu_memory

    needed, free = vram_estimate(engine), gpu_memory().get("vram_free_bytes")
    if needed is None or free is None or free < needed * _GB:
        return False
    commit = available_commit_bytes()
    return commit is None or commit >= (HOST_MEMORY_GB.get(engine, needed) + 2.0) * _GB


class VoiceOnCard:
    """Whether the engine is parked, and when somebody last wanted it to speak."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic,
                 fits: Callable[[str], bool] = enough_free) -> None:
        self._clock, self._fits = clock, fits
        self._lock = threading.Lock()
        self._asked: dict[str, float] = {}
        self._speaking = 0
        self.turn: int | None = None
        self.speakers: list[Any] = []

    # -- parked -------------------------------------------------------------------------------

    @property
    def parked(self) -> bool:
        return self.turn is not None

    def park(self, turn: int, speakers: list[Any], quiet_seconds: float) -> bool:
        """Parked from here on, unless somebody listens or listened within ``quiet_seconds``."""
        with self._lock:
            quiet = self._quiet_for()
            if quiet is not None and quiet < max(quiet_seconds, JUST_ASKED_SECONDS):
                return False
            self.turn, self.speakers = turn, speakers
            return True

    def back(self) -> None:
        with self._lock:
            self.turn, self.speakers = None, []

    def may_load(self, purpose: str) -> None:
        """Whether a request may bring a parked engine back now; ``VoiceParked`` when it has to wait."""
        if purpose == "call" or not music_has_gpu():
            return
        ask_music_to_leave("after_take", "voice", timeout=ASK_SECONDS)
        raise VoiceParked()

    # -- speech ---------------------------------------------------------------------------------

    def asked(self, purpose: str) -> bool:
        """Somebody wants the voice to speak; True when the engine is parked. A job doesn't count as somebody
        listening. Both at once, so that a request finds the engine or keeps it."""
        with self._lock:
            if purpose in ("call", "reply"):
                self._asked[purpose] = self._clock()
            return self.turn is not None

    def begin(self, purpose: str | None) -> None:
        if purpose in ("call", "reply"):
            with self._lock:
                self._speaking += 1

    def end(self, purpose: str | None) -> None:
        if purpose in ("call", "reply"):
            with self._lock:
                self._speaking = max(0, self._speaking - 1)
                self._asked[purpose] = self._clock()

    def _quiet_for(self) -> float | None:
        """Seconds since the voice last spoke or was asked to; None when it never was, 0 while it speaks."""
        if self._speaking:
            return 0.0
        return self._clock() - max(self._asked.values()) if self._asked else None

    # -- loading --------------------------------------------------------------------------------

    @contextlib.contextmanager
    def loading(self, engine: str) -> Iterator[None]:
        """Load ``engine``: beside everybody but music, or under the lock that music keeps for the voice."""
        lock = FileLock(lock_path())
        try:
            if not lock.acquire(alone=False):
                answer = ask_music_to_leave("now", "voice") or {}
                if answer.get("kept"):
                    logger.info("Loading %s under the lock that music keeps for the voice", engine)
                elif not lock.acquire(alone=False, wait_seconds=LOCK_WAIT_SECONDS) and not self._fits(engine):
                    raise SongDidntLeave(
                        f"a song has the graphics card and didn't let go of it, and there is too little free memory "
                        f"for {engine} beside it; try again in a moment")
            yield
        finally:
            lock.release()

    # -- /health --------------------------------------------------------------------------------

    def report(self) -> dict[str, Any]:
        with self._lock:
            now = self._clock()
            ago = {purpose: round(now - at, 1) for purpose, at in self._asked.items()}
            return {"lock": lock_report(), "gpu_gb": held_vram_gb(), "parked": self.turn is not None,
                    "turn": self.turn, "speaking": self._speaking > 0, "call_seconds_ago": ago.get("call"),
                    "reply_seconds_ago": ago.get("reply")}


__all__ = ["PARKED_STATUS", "SongDidntLeave", "VoiceOnCard", "VoiceParked", "enough_free"]
