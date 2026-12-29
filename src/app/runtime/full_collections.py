"""When Python makes its full garbage collection: between the pieces of work somebody waits for, not in one of them.

A full pass stops the whole process for as long as it takes, tens of milliseconds in a gateway, and Python makes one
whenever enough new objects have outlived the smaller passes. For an RPG turn that is about every fifth turn, in the middle
of it. ``held()`` marks such work. While one is under way the threshold of the full pass is raised; once none has been for
``quiet_seconds`` and nothing else is busy (``when_busy``: a live call), a pass that has fallen due is made there and the
usual threshold is back.

The pass moves, it never goes away: with no quiet moment, the raised threshold is the limit that makes Python collect in
the middle of the work after all (docs/rpg/design/after-hollowmere-plan.md, section 0b).
"""
from __future__ import annotations

import gc
import logging
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

logger = logging.getLogger(__name__)

# In passes of the middle generation, as Python counts them: each is some 8,000 objects more than there were.
DUE = 15  # what Python itself comes to in a gateway that plays the game
LIMIT = 60
QUIET_SECONDS = 0.5
BUSY_SECONDS = 2.0


class FullCollections:
    """Holds the full pass back while work is under way. One for the process, since the collector is the process's."""

    def __init__(self, *, due: int = DUE, limit: int = LIMIT, quiet_seconds: float = QUIET_SECONDS,
                 busy_seconds: float = BUSY_SECONDS) -> None:
        self._due, self._limit = due, limit
        self.quiet_seconds, self._pause = quiet_seconds, busy_seconds
        self._busy: list[Callable[[], bool]] = []
        self._changed = threading.Condition()
        self._holds = 0
        self._begun = 0
        self._usual: tuple[int, int, int] | None = None  # the thresholds while they are raised
        self._keeper: threading.Thread | None = None

    def when_busy(self, probe: Callable[[], bool]) -> None:
        """Another thing that no pass may interrupt."""
        self._busy.append(probe)

    @contextmanager
    def held(self) -> Iterator[None]:
        with self._changed:
            self._holds += 1
            self._begun += 1
            if self._usual is None:
                self._usual = gc.get_threshold()
                gc.set_threshold(*self._usual[:2], max(self._limit, self._usual[2]))
            if self._keeper is None or not self._keeper.is_alive():
                self._keeper = threading.Thread(target=self._keep, name="full-collections", daemon=True)
                self._keeper.start()
        try:
            yield
        finally:
            with self._changed:
                self._holds -= 1
                self._changed.notify_all()

    def held_now(self) -> bool:
        """Whether the full pass is held back at this moment."""
        with self._changed:
            return self._usual is not None

    def _keep(self) -> None:
        while True:
            with self._changed:
                self._changed.wait_for(lambda: self._usual is not None and not self._holds)
                begun = self._begun
            time.sleep(self.quiet_seconds)
            if self._anything_busy():
                time.sleep(self._pause)
                continue
            with self._changed:
                if self._holds or self._begun != begun:
                    continue
            if gc.get_count()[2] >= self._due:
                gc.collect()
            with self._changed:
                if not self._holds and self._begun == begun and self._usual is not None:
                    gc.set_threshold(*self._usual)
                    self._usual = None

    def _anything_busy(self) -> bool:
        for probe in self._busy:
            try:
                if probe():
                    return True
            except Exception:  # the pass is due either way: a probe that fails holds nothing back
                logger.warning("full_collection_probe_failed", exc_info=True)
        return False


full_collections = FullCollections()

__all__ = ["FullCollections", "full_collections"]
