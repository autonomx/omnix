"""The noise that repeats with a decoder's frames goes, and the music stays."""
from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from services.music.frame_noise import FRAME, without_frame_noise

RATE = 48_000
Sound = np.ndarray[Any, np.dtype[np.float32]]


def _music(seconds: float, seed: int = 1) -> Sound:
    """Notes that change every half second over a soft hiss, a little different on each side."""
    rng = np.random.default_rng(seed)
    length = int(seconds * RATE)
    pitch = np.repeat(rng.uniform(200, 3000, length // (RATE // 2) + 1), RATE // 2)[:length]
    tone = np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * 0.2
    return np.asarray(tone[:, None] * [1.0, 0.8] + rng.normal(0, 0.004, (length, 2)), dtype=np.float32)


def _with_noise(music: Sound, level: float = 0.02) -> Sound:
    """The same hiss in every frame, mostly in the middle, louder and softer with the seconds."""
    rng = np.random.default_rng(9)
    hiss = rng.normal(0, level, (FRAME, 1)) + rng.normal(0, level / 4, (FRAME, 1)) * [1.0, -1.0]
    times = len(music) // FRAME + 1
    loud = 1 + 0.5 * np.sin(np.arange(len(music)) / RATE)[:, None]
    return np.asarray(music + np.tile(hiss, (times, 1))[:len(music)] * loud, dtype=np.float32)


def _repeats(sound: Sound) -> float:
    """Of the power from 5 to 15 kHz, above the notes, what the mean of all frames holds, against what chance leaves there, in dB."""
    frames = sound[:len(sound) // FRAME * FRAME, 0].reshape(-1, FRAME)
    spectra = np.fft.rfft(frames, axis=1)[:, 200:600]
    return float(10 * np.log10((np.abs(spectra.mean(0)) ** 2).sum() / (np.abs(spectra) ** 2).mean(0).sum() * len(frames)))


@pytest.mark.parametrize("seconds", [4.0, 35.5])
def test_what_repeats_goes_and_the_level_of_the_hiss_stays(seconds: float) -> None:
    music = _music(seconds)
    noisy = _with_noise(music)
    clean = without_frame_noise(noisy)

    assert clean.shape == noisy.shape and clean.dtype == np.float32
    assert _repeats(noisy) > 15
    assert _repeats(clean) < _repeats(noisy) - 10
    before, after = ((np.abs(np.fft.rfft(sound[:, 0]))[int(5000 * seconds):int(15000 * seconds)] ** 2).sum()
                     for sound in (noisy, clean))
    assert after / before == pytest.approx(1, abs=0.2)


def test_music_without_such_a_noise_is_left_as_it_was() -> None:
    music = _music(10)
    change = without_frame_noise(music) - music
    assert np.sqrt((change ** 2).mean()) < 0.05 * np.sqrt((music ** 2).mean())


def test_a_drone_that_is_the_same_in_every_frame_too_stays() -> None:
    # 1000 Hz is a multiple of 25 Hz: this tone repeats with the frames exactly.
    drone = np.sin(2 * np.pi * 1000 * np.arange(10 * RATE) / RATE).astype(np.float32) * 0.2
    music = _music(10) * 0.2 + drone[:, None]
    clean = without_frame_noise(_with_noise(music, 0.005))
    before, after = (np.abs(np.fft.rfft(sound[:, 0]))[10_000] for sound in (music, clean))
    assert after / before == pytest.approx(1, abs=0.1)


def test_a_beat_in_time_with_the_frames_keeps_its_strokes() -> None:
    """At 125 beats a minute every quarter of a beat is three frames long, so a stroke always falls on the same place."""
    rng = np.random.default_rng(3)
    drums = rng.normal(0, 0.004, (30 * RATE, 2))
    fading = np.exp(-np.arange(4800) / 600)[:, None]
    strokes = np.arange(700, len(drums) - 4800, 3 * FRAME)
    for number, start in enumerate(strokes):
        drums[start:start + 4800] += rng.normal(0, 0.25 if number % 4 == 0 else 0.1, (4800, 1)) * fading
    before = drums.astype(np.float32)

    def attack(sound: Sound) -> float:
        first, rest = (np.mean([(sound[start + low:start + high] ** 2).mean() for start in strokes])
                       for low, high in ((0, 96), (200, 1200)))
        return float(10 * np.log10(first / rest))

    assert attack(before) > 7
    assert attack(without_frame_noise(before)) == pytest.approx(attack(before), abs=0.3)


def test_silence_stays_silent_and_very_short_sounds_are_not_touched() -> None:
    assert not np.abs(without_frame_noise(np.zeros((RATE, 2), dtype=np.float32))).max() > 1e-5
    short = _music(0.05)
    assert without_frame_noise(short) is short


def test_the_same_sound_gives_the_same_result() -> None:
    noisy = _with_noise(_music(5))
    assert np.array_equal(without_frame_noise(noisy), without_frame_noise(noisy))
