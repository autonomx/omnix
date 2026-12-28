"""What an engine needs before it may load: measured on this machine, never guessed (plan, section 7).

A need is the higher of two peaks, loading and making a song of the asked length. It must fit beside what is in use, with
a margin on the card, in RAM and in Windows' commit.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from app.config.env import env_str
from app.gpu.memory import GIB, gpu_memory
from app.models.host_memory import available_ram_bytes, commit_with_growth_bytes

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
    # The most the engine may take of the card, as it was measured. A tighter limit made long songs fail. ACE-Step is
    # held to it; Flash's own processes have no such setting, so for Flash it is only what is shown as its need.
    limit: float = 0.0
    # Voice engines beside which this one was measured to work. With any other, the voice has to be parked.
    beside: tuple[str, ...] = ()

    def gpu_for(self, seconds: float) -> float:
        """The peak for a song of this length: that of the next longer song that was measured."""
        longer = [peak for length, peak in self.songs if length >= seconds]
        song = min(longer) if longer else max((peak for _length, peak in self.songs), default=0.0)
        return max(self.gpu_load, song)

    @property
    def gpu_limit(self) -> float:
        """What the engine may take at most: the limit it was measured with, or else the longest song's peak."""
        return self.limit or max([self.gpu_load, *(peak for _length, peak in self.songs)])


NOTHING = Needs()
# From the trial on this machine, 2026-12-25 (plan, section 10): an RTX card with 24 GB, songs of 3, 5 and 8 minutes, all
# edits and reading a recording. An engine that isn't here is never loaded. Neither fits beside a voice engine.
MEASURED: dict[str, Needs] = {
    "fake": NOTHING,
    "ace-step-1.5-xl-turbo": Needs(
        gpu_load=15.0, songs=((180, 15.3), (300, 15.7), (480, 15.7)), limit=16.4,
        ram=3.1, commit=25.0, ram_take=1.0, commit_take=6.5),
    "ace-step-1.5-turbo": Needs(
        gpu_load=9.8, songs=((480, 12.7),), limit=14.0, ram=2.6, commit=18.0, ram_take=1.9, commit_take=7.0),
    # 2026-12-26, its three processes together: 22 songs of 1.5 to 5 minutes and 14 changes to them. Loading took more
    # RAM from Windows than its processes showed, so ``ram`` is what was gone.
    "ace-music-v1-flash": Needs(
        gpu_load=9.4, songs=((300, 12.7),), limit=14.0, ram=5.0, commit=21.0, ram_take=1.5, commit_take=2.5),
    # Changing the singer, in a process of its own beside a voice engine, 2026-12-28: what was gone from Windows and from
    # the card while songs of 2.5, 3 and 8 minutes were sung through the service, for one song and by a singer that was
    # kept. The length makes no difference: the pitch is read in pieces and the voice is sung phrase by phrase.
    "singer": Needs(gpu_load=3.3, ram=6.3, commit=10.0),
}

# Learning a style, in a process of its own: 4 songs of up to 4 minutes, 2026-12-26 (plan, section 15).
MEASURED_TEACHING: dict[str, Needs] = {
    "fake": NOTHING,
    "ace-step-1.5-xl-turbo": Needs(gpu_load=12.1, limit=14.0, ram=6.0, commit=28.4),
    "ace-step-1.5-turbo": Needs(gpu_load=6.1, limit=8.0, ram=4.0, commit=18.3),
}


def needs_of(engine: str, *, teaching: bool = False) -> Needs | None:
    """The measured needs; ``OMNIX_MUSIC_NEEDS`` (JSON) holds those of another machine, for teaching under
    ``<engine>/teaching``."""
    raw = env_str("OMNIX_MUSIC_NEEDS", "").strip()
    if raw:
        try:
            values = json.loads(raw).get(f"{engine}/teaching" if teaching else engine)
            if values is not None:
                songs = tuple((int(length), float(peak)) for length, peak in values.pop("songs", ()))
                beside = tuple(str(voice) for voice in values.pop("beside", ()))
                return Needs(songs=songs, beside=beside, **{name: float(value) for name, value in values.items()})
        except (ValueError, TypeError, AttributeError):
            logger.warning("OMNIX_MUSIC_NEEDS can't be read and is ignored")
    return (MEASURED_TEACHING if teaching else MEASURED).get(engine)


def free_now() -> Free:
    card, ram, commit = gpu_memory(), available_ram_bytes(), commit_with_growth_bytes()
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


def room(needs: Needs, seconds: float, free: Free, *, voice: str = "", voice_gpu: float = 0.0,
         voice_commit: float = 0.0, idle_gpu: float = 0.0, total_gpu: float | None = None,
         what: str = "A song of this length") -> dict[str, Any]:
    """What would have to go for a song of this length: for the swap controller, which moves nothing in vain.

    ``now``: it fits. ``beside``: it fits beside the voice engine, a pair that was measured, once the idle image and
    portrait models are gone. ``parked``: it fits once the voice engine is gone too. ``never``: not on this card.
    """
    def after(gpu: float, commit: float = 0.0) -> str:
        return missing_to_load(needs, seconds, Free(None if free.gpu is None else free.gpu + gpu, free.ram,
                                                    None if free.commit is None else free.commit + commit))

    short = after(idle_gpu + voice_gpu, voice_commit)
    need = needs.gpu_for(seconds) + GPU_MARGIN_GB
    never = bool(needs.gpu_for(seconds)) and total_gpu is not None and need > total_gpu
    return {"now": not after(0.0), "beside": voice in needs.beside and not after(idle_gpu), "parked": not short,
            "never": never, "message": f"{what} needs {need:.1f} GB of graphics memory and this card "
                                       f"has {total_gpu:.1f} GB." if never else short}


def missing_to_make(needs: Needs, seconds: float, free: Free, held_gb: float) -> str:
    """The same before a take, for an engine that is loaded and holds ``held_gb`` of the card."""
    return (_short("graphics memory", max(0.0, needs.gpu_for(seconds) - held_gb), GPU_MARGIN_GB, free.gpu)
            or _short("memory", needs.ram_take, RAM_MARGIN_GB, free.ram)
            or _short("memory with the page file", needs.commit_take, COMMIT_MARGIN_GB, free.commit))
