"""Singing a song's vocal again in another singer's voice: what the engine's child does (plan, section 16).

It gets two vocals without their music, the song's and one of the singer's, and writes the new vocal: 48 kHz, two equal
channels, as long as the song's and about as loud. The model sings up to 12 kHz; above that the song's own breath and
consonants stay, which carry no voice of their own. Putting it over the music again is the caller's.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from app.platform.music.contracts import SAMPLE_RATE, SingerShift

from .engine_child import RunFailed
from .singer_model import FRAME, RATE, SingerModel

_VALUES_A_SECOND = RATE // FRAME
SAMPLE_SECONDS = 25
NAME = "soulx-singer-svc"
# With less singing than this the model has too little to go by.
LEAST_SUNG_SECONDS = 5.0
_AIR_FROM, _AIR_FULL = 11_000.0, 12_000.0
SHIFTS: dict[str, int] = {"same": 0, "octave_down": -12, "octave_up": 12}


def sung_seconds(pitch: Any) -> float:
    return float(np.count_nonzero(pitch)) / _VALUES_A_SECOND


def middle(pitch: Any) -> float:
    """The middle of what is sung, in Hz."""
    return float(np.median(pitch[pitch > 0]))


def best_stretch(pitch: Any, seconds: int = SAMPLE_SECONDS) -> tuple[int, int]:
    """The part with the most singing, as positions in ``pitch``."""
    width = seconds * _VALUES_A_SECOND
    if len(pitch) <= width:
        return 0, len(pitch)
    counted = np.concatenate(([0], np.cumsum(pitch > 0)))
    start = int(np.argmax(counted[width:] - counted[:-width]))
    return start, start + width


def octave_for(song: float, singer: float) -> int:
    """The move in semitones that brings the song nearest to where the singer sings. Only whole octaves still fit
    the music."""
    apart = 12 * math.log2(singer / song)
    return min((0, -12, 12), key=lambda move: abs(apart - move))


def _read(path: Path) -> Any:
    import soundfile as sf
    import torch

    values, rate = sf.read(str(path), dtype="float32", always_2d=True)
    return _at(torch.from_numpy(values.T.copy()), rate, SAMPLE_RATE)


def _at(sound: Any, rate: int, wanted: int) -> Any:
    import torchaudio

    return sound if rate == wanted else torchaudio.functional.resample(sound, rate, wanted)


def _level(sound: Any) -> float:
    return float(sound.pow(2).mean().sqrt())


def finished(new: Any, old: Any) -> Any:
    """The model's mono vocal in the place of ``old`` (two channels at 48 kHz)."""
    import torch

    length = old.shape[1]
    voice = _at(torch.from_numpy(new), RATE, SAMPLE_RATE)[:length]
    voice = torch.nn.functional.pad(voice, (0, length - len(voice)))
    # As loud as what it replaces, compared where both have sound.
    heard = _at(_at(old.mean(0), SAMPLE_RATE, RATE), RATE, SAMPLE_RATE)
    voice = voice * (_level(heard) / max(_level(voice), 1e-9))
    hertz = torch.fft.rfftfreq(length, 1 / SAMPLE_RATE)
    share = ((hertz - _AIR_FROM) / (_AIR_FULL - _AIR_FROM)).clamp(0, 1)
    air = torch.fft.irfft(torch.fft.rfft(old) * share, n=length)
    return voice.repeat(2, 1) + air


def within(sound: Any) -> tuple[Any, float]:
    """A sound that fits in a file, and by how much it has to be made louder again to be as it was. A new voice as loud
    as the old one can have higher peaks; over the music they are the whole song's to keep in bounds, not cut off here."""
    peak = float(np.abs(sound).max(initial=0.0))
    return (sound / peak, peak) if peak > 1.0 else (sound, 1.0)


class Singer:
    """The child's engine: for one song, or for as many as follow once it was loaded."""

    def __init__(self) -> None:
        self._model: SingerModel | None = None

    def _singer(self, options: dict[str, Any]) -> SingerModel:
        if self._model is None:
            self._model = SingerModel(*(Path(options[name]) for name in ("code", "weights", "pitch", "whisper")))
        return self._model

    def load(self, options: dict[str, Any]) -> dict[str, Any]:
        self._singer(options).stay()
        return {"singer_model": NAME, "versions": options.get("versions", {})}

    def sing(self, options: dict[str, Any], song: Path, singer: Path, shift: SingerShift, target: Path,
             progress: Callable[[str, float], None]) -> dict[str, Any]:
        import soundfile as sf

        progress("listening", 0.0)
        model = self._singer(options)
        old = _read(song)
        vocal, sample = (_at(sound.mean(0), SAMPLE_RATE, RATE).numpy() for sound in (old, _read(singer)))
        vocal_pitch, sample_pitch = model.pitches(vocal, sample)
        if sung_seconds(vocal_pitch) < 1.0:
            raise RunFailed("nothing_sung", "Omnix hears nobody sing in this song.")
        begin, end = best_stretch(sample_pitch)
        sample, sample_pitch = sample[begin * FRAME:end * FRAME], sample_pitch[begin:end]
        if sung_seconds(sample_pitch) < LEAST_SUNG_SECONDS:
            raise RunFailed("singer_too_short", "There is too little singing in the singer's song. Choose one where "
                                                "they sing for longer.")
        semitones = octave_for(middle(vocal_pitch), middle(sample_pitch)) if shift == "auto" else SHIFTS[shift]
        # The sample was cut at whole values, and the model wants one value more than whole frames.
        sample_pitch = np.pad(sample_pitch, (0, max(0, len(sample) // FRAME + 1 - len(sample_pitch))))
        new = model.sing(vocal, vocal_pitch, sample, sample_pitch, semitones=semitones,
                         progress=lambda share: progress("singing", share))
        out, gain = within(finished(new, old).numpy())
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".part")
        sf.write(str(part), out.T, SAMPLE_RATE, format="FLAC", subtype="PCM_24")
        part.replace(target)
        return {"singer_model": NAME, "versions": options.get("versions", {}), "semitones": semitones,
                "song_hz": round(middle(vocal_pitch)), "singer_hz": round(middle(sample_pitch)),
                "sample_from": round(begin / _VALUES_A_SECOND, 1), "gain": gain}


__all__ = ["LEAST_SUNG_SECONDS", "SAMPLE_SECONDS", "Singer", "best_stretch", "finished", "middle", "octave_for",
           "sung_seconds", "within"]
