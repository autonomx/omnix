"""What an engine needs before it may load: measured on this machine, never guessed (plan, section 7).

A need is the higher of two peaks, loading and making a song of the asked length. It must fit beside what is in use, with
a margin on the card, in RAM and in Windows' commit.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from app.config.env import env_str
from app.models.host_memory import available_commit_bytes, available_ram_bytes
from app.runtime.gpu_memory import GIB, gpu_memory

logger = logging.getLogger(__name__)

GPU_MARGIN_GB = 2.0
RAM_MARGIN_GB = 2.0
COMMIT_MARGIN_GB = 8.0


@dataclass(frozen=True)
class Free:
    """What is free now, in GB; ``None`` when this machine can't say."""

    gpu: float | None
    ram: float | None
    commit: float | None

    def report(self) -> dict[str, float]:
        values = {"gpu_free": self.gpu, "ram_free": self.ram, "commit_free": self.commit}
        return {name: round(value, 2) for name, value in values.items() if value is not None}


@dataclass(frozen=True)
class Needs:
    """An engine's peaks in GB. ``songs`` lists (seconds, GPU peak of the whole engine while it makes that length)."""

    gpu_load: float = 0.0
    songs: tuple[tuple[int, float], ...] = ()
    ram: float = 0.0
    commit: float = 0.0
    # What one take adds to the loaded engine, in RAM and commit.
    ram_take: float = 0.0
    commit_take: float = 0.0

    def gpu_for(self, seconds: float) -> float:
        """The peak for a song of this length: that of the next longer song that was measured."""
        longer = [peak for length, peak in self.songs if length >= seconds]
        song = min(longer) if longer else max((peak for _length, peak in self.songs), default=0.0)
        return max(self.gpu_load, song)

    @property
    def gpu_limit(self) -> float:
        """What the engine may take at most: the longest song's peak."""
        return max([self.gpu_load, *(peak for _length, peak in self.songs)])


NOTHING = Needs()
# Filled from the trial on this machine (plan, section 10). An engine that isn't here is never loaded.
MEASURED: dict[str, Needs] = {"fake": NOTHING}


def needs_of(engine: str) -> Needs | None:
    """The measured needs; ``OMNIX_MUSIC_NEEDS`` (JSON) holds those of another machine."""
    raw = env_str("OMNIX_MUSIC_NEEDS", "").strip()
    if raw:
        try:
            values = json.loads(raw).get(engine)
            if values is not None:
                songs = tuple((int(length), float(peak)) for length, peak in values.pop("songs", ()))
                return Needs(songs=songs, **{name: float(value) for name, value in values.items()})
        except (ValueError, TypeError, AttributeError):
            logger.warning("OMNIX_MUSIC_NEEDS can't be read and is ignored")
    return MEASURED.get(engine)


def free_now() -> Free:
    card, ram, commit = gpu_memory(), available_ram_bytes(), available_commit_bytes()
    return Free(
        gpu=None if card is None else card.free_gb,
        ram=None if ram is None else ram / GIB,
        commit=None if commit is None else commit / GIB,
    )


def _short(what: str, need: float, margin: float, free: float | None) -> str:
    if not need:
        return ""
    if free is None:
        return f"How much {what} is free can't be read."
    if free >= need + margin:
        return ""
    return f"Music needs {need + margin:.1f} GB of free {what} and {free:.1f} GB is free."


def missing_to_load(needs: Needs, seconds: float, free: Free) -> str:
    """Why the engine can't be loaded for a song of this length; empty when it can."""
    return (_short("graphics memory", needs.gpu_for(seconds), GPU_MARGIN_GB, free.gpu)
            or _short("memory", needs.ram, RAM_MARGIN_GB, free.ram)
            or _short("memory with the page file", needs.commit, COMMIT_MARGIN_GB, free.commit))


def missing_to_make(needs: Needs, seconds: float, free: Free, held_gb: float) -> str:
    """The same before a take, for an engine that is loaded and holds ``held_gb`` of the card."""
    return (_short("graphics memory", max(0.0, needs.gpu_for(seconds) - held_gb), GPU_MARGIN_GB, free.gpu)
            or _short("memory", needs.ram_take, RAM_MARGIN_GB, free.ram)
            or _short("memory with the page file", needs.commit_take, COMMIT_MARGIN_GB, free.commit))
