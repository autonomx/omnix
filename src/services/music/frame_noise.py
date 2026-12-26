"""Takes a repeating noise out of a decoder's sound: the same hiss in every 40 ms frame, heard as a metallic sizzle.

ACE Music v1 Flash makes its sound in frames of 1920 samples, and adds nearly the same quiet waveform to each of them,
only louder where the music is louder. What repeats 25 times a second is a buzz and no longer a hiss. It is measured here
from the song itself, taken out, and ordinary noise of the same level and colour is put in its place, so the song keeps
its air. What is left of the frames, the places in each that are always a little louder, is evened out after that.

The repeating part is found as an average over the song's frames: music changes from frame to frame and averages out,
the noise stays. Lone tones that last (a drone is the same in every frame too) stand out of their neighbourhood and are
left alone, and so is everything below 500 Hz.
"""
from __future__ import annotations

from collections.abc import Iterator

import numpy as np
from numpy.typing import NDArray

Sound = NDArray[np.float32]
Spectra = NDArray[np.complex64]
Values = NDArray[np.float32]

FRAME = 1920
_HOP = FRAME // 4
_BINS = FRAME // 2 + 1  # of 25 Hz each
_WINDOW = np.sqrt(np.hanning(FRAME + 1)[:-1]).astype(np.float32)
# How far the phases have turned between hops, so that what repeats with the frame stands still.
_TURN = np.exp(-2j * np.pi * np.outer(np.arange(4), np.arange(_BINS)) * _HOP / FRAME).astype(np.complex64)
_BAND = 16  # bins: the noise's strength is followed in bands of 400 Hz
_BANDS = np.arange(0, _BINS, _BAND)
_BAND_SIZES = np.diff(np.append(_BANDS, _BINS)).astype(np.float32)
_LOWEST = 20  # the first bin that is touched
_SMOOTH = 9  # hops of 10 ms over which the strength is averaged
_HALF_NEAR = 300  # hops: the noise drifts, so a second look takes six seconds at a time, moving by three
_AT_ONCE = 10 * _HALF_NEAR  # hops worked on at once
_SILENT = 1e-4 * float(np.sqrt(FRAME / 4))

_FINE, _FINE_HOP = 128, 32
_FINE_WINDOW = np.sqrt(np.hanning(_FINE + 1)[:-1]).astype(np.float32)
_PLACES = FRAME // _FINE_HOP
_STRUCK = 3  # times as loud as the middle of its frame: a stroke


def _over_bins(bands: Values) -> Values:
    return np.repeat(bands, _BAND, axis=1)[:, :_BINS]


def _smooth(values: Values) -> Values:
    edges = ((_SMOOTH // 2 + 1, _SMOOTH // 2), (0, 0))
    total = np.cumsum(np.pad(values, edges, mode="edge"), axis=0, dtype=np.float64)
    return np.asarray((total[_SMOOTH:] - total[:-_SMOOTH]) / _SMOOTH, dtype=np.float32)


def _hops(sound: Sound, first: int, last: int) -> Spectra:
    pieces = np.lib.stride_tricks.sliding_window_view(sound[first * _HOP:(last - 1) * _HOP + FRAME], FRAME)[::_HOP]
    return np.asarray(np.fft.rfft(pieces * _WINDOW, axis=1), dtype=np.complex64)


class _Average:
    """What frames have in common, from sums that are added up piece by piece."""

    def __init__(self) -> None:
        self.total = np.zeros(_BINS, dtype=np.complex128)
        self.power = np.zeros(_BINS)
        self.count = np.zeros(_BINS)

    def add(self, spectra: Spectra) -> None:
        even, heard, _level = _whitened(spectra)
        self.total += even.sum(axis=0)
        self.power += (np.abs(even) ** 2).sum(axis=0)
        self.count += heard.sum(axis=0)

    def __add__(self, other: _Average) -> _Average:
        both = _Average()
        both.total, both.power = self.total + other.total, self.power + other.power
        both.count = self.count + other.count
        return both

    def repeating(self) -> Spectra:
        """The part that repeats, where it is more than chance leaves over and no lone tone."""
        count = max(1.0, float(self.count.max()))
        mean = self.total / count
        size = np.abs(mean)
        chance = 4 * self.power / count ** 2
        mean = mean * np.maximum(0, 1 - chance / np.maximum(size ** 2, 1e-12))
        near = np.lib.stride_tricks.sliding_window_view(np.pad(size, 4, mode="edge"), 9)
        mean *= np.minimum(1, 2.5 * np.median(near, axis=1) / np.maximum(size, 1e-9))
        mean[:_LOWEST] = 0
        return np.asarray(mean, dtype=np.complex64)


def _whitened(spectra: Spectra) -> tuple[Spectra, NDArray[np.bool_], Values]:
    """Every band at the same level and no bin far above it, so that loud moments don't decide the average; where there
    is any sound; and the levels taken out."""
    power = np.add.reduceat(np.abs(spectra) ** 2, _BANDS, axis=1) / _BAND_SIZES
    level = _over_bins(np.asarray(np.sqrt(power + 1e-12), dtype=np.float32))
    even = spectra / level
    heard = level > _SILENT
    even *= np.minimum(1, 2 / np.maximum(np.abs(even), 1e-9)) * heard
    return even, heard, level


def _taken_out(spectra: Spectra, repeating: Spectra) -> tuple[Spectra, Values]:
    """The spectra without the repeating part, and how much of it there was."""
    even, _heard, level = _whitened(spectra)
    power = np.asarray(np.add.reduceat(np.abs(repeating) ** 2, _BANDS, axis=1), dtype=np.float32)
    match = np.asarray(np.add.reduceat(np.real(even * np.conj(repeating)), _BANDS, axis=1), dtype=np.float32)
    strength = np.clip(_smooth(match) / np.maximum(_smooth(power), 1e-9), 0, 2.5)
    # A weak pattern says little about a single moment: there its strength over the whole song counts.
    trust = power / (power + 0.5 / (_SMOOTH / 4))
    amount = _over_bins((1 - trust) + strength * trust) * level
    # The level of the new noise is that of its neighbourhood: one of its own for every bin would smear it in time.
    near = np.lib.stride_tricks.sliding_window_view(
        np.pad(np.abs(repeating) ** 2, ((0, 0), (_BAND // 2, _BAND // 2))), _BAND + 1, axis=1).mean(axis=2)
    return spectra - amount * repeating, np.asarray(amount * np.sqrt(near), dtype=np.float32)


class _Channel:
    def __init__(self, sound: Sound) -> None:
        self.length = len(sound)
        self.sound = np.pad(sound, (FRAME, FRAME + (-len(sound)) % FRAME))
        self.hops = (len(self.sound) - FRAME) // _HOP + 1

    def _pieces(self) -> Iterator[tuple[int, int, int, int, Spectra]]:
        """Each piece as (first hop, last hop, the same with its neighbours, their spectra standing still)."""
        for first in range(0, self.hops, _AT_ONCE):
            last = min(first + _AT_ONCE, self.hops)
            low, high = max(0, first - _SMOOTH), min(self.hops, last + _SMOOTH)
            yield first, last, low, high, _hops(self.sound, low, high) * _TURN[np.arange(low, high) % 4]

    def cleaned(self, noise: np.random.Generator) -> Sound:
        whole = _Average()
        for first, last, low, _high, spectra in self._pieces():
            whole.add(spectra[first - low:last - low])
        always = whole.repeating()[None]

        parts = [_Average() for _ in range((self.hops - 1) // _HALF_NEAR + 1)]
        for first, last, low, _high, spectra in self._pieces():
            left, _amount = _taken_out(spectra, always)
            for start in range(first, last, _HALF_NEAR):
                parts[start // _HALF_NEAR].add(left[start - low:min(start + _HALF_NEAR, last) - low])
        near = np.stack([(one + two).repeating() for one, two in zip(parts, parts[1:], strict=False)]
                        or [parts[0].repeating()])

        hiss = noise.standard_normal(len(self.sound), dtype=np.float32) / np.float32(np.sqrt(FRAME / 2))
        out = np.zeros(len(self.sound), dtype=np.float32)
        for first, last, low, high, spectra in self._pieces():
            left, amount = _taken_out(spectra, always)
            place = np.clip(np.arange(low, high) / _HALF_NEAR - 1, 0, len(near) - 1)
            before = np.floor(place).astype(int)
            share = (place - before)[:, None].astype(np.float32)
            here = near[before] * (1 - share) + near[np.minimum(before + 1, len(near) - 1)] * share
            left, more = _taken_out(left, here)
            left = left * np.conj(_TURN[np.arange(low, high) % 4])
            left += np.sqrt(amount ** 2 + more ** 2) * _hops(hiss, low, high)
            sound = np.fft.irfft(left[first - low:last - low], FRAME, axis=1).astype(np.float32) * _WINDOW / 2
            _add_hops(out, sound, first * _HOP, _HOP)
        return out[FRAME:FRAME + self.length]


def _add_hops(out: NDArray[np.float32], pieces: Values, start: int, hop: int) -> None:
    """Overlapping pieces, each ``hop`` after the last and four hops long, added up from ``start`` on."""
    for quarter in range(4):
        row = pieces[:, quarter * hop:(quarter + 1) * hop].reshape(-1)
        out[start + quarter * hop:start + quarter * hop + len(row)] += row


def _evened(sound: Sound) -> Sound:
    """Without the loudness that each band still has at the same place of every frame."""
    padded = np.pad(sound, ((_FINE // 2, _FINE // 2 + (-len(sound)) % FRAME + FRAME), (0, 0)))
    hops = (len(padded) - _FINE) // _FINE_HOP // _PLACES * _PLACES
    at_once = 100 * _PLACES

    def spectra(channel: int, first: int) -> Spectra:
        last = min(first + at_once, hops)
        piece = padded[first * _FINE_HOP:(last - 1) * _FINE_HOP + _FINE, channel]
        windows = np.lib.stride_tricks.sliding_window_view(piece, _FINE)[::_FINE_HOP]
        return np.asarray(np.fft.rfft(windows * _FINE_WINDOW, axis=1), dtype=np.complex64)

    total, count = np.zeros((_PLACES, _FINE // 2 + 1)), np.zeros(_FINE // 2 + 1)
    for first in range(0, hops, at_once):
        power = (np.abs(spectra(0, first)) ** 2 + np.abs(spectra(1, first)) ** 2).reshape(-1, _PLACES, _FINE // 2 + 1)
        mean = power.mean(axis=1, keepdims=True)
        heard = mean > 1e-7
        even = power / np.maximum(mean, 1e-12)
        # A frame in which something strikes says nothing about the noise, and a beat can keep time with the frames: its
        # strokes would be taken for the noise and made softer. This takes the noise to be less uneven than a stroke; the
        # model's is far below that (1.75 dB at most over the trial's songs).
        across = (even * heard)[:, :, 3:].mean(axis=2)
        heard &= (across.max(axis=1) < _STRUCK * np.median(across, axis=1))[:, None, None]
        total += (np.minimum(even, 8) * heard).sum(axis=0)
        count += heard.sum(axis=(0, 1))
    shape = total / np.maximum(count, 1)
    shape = np.where(count > 100, shape / np.maximum(shape.mean(axis=0), 1e-9), 1)
    gain = (np.clip(shape, 0.4, 2.5) ** -0.5).astype(np.float32)
    gain[:, :3] = 1
    out = np.zeros_like(padded)
    for channel in (0, 1):
        for first in range(0, hops, at_once):
            values = spectra(channel, first)
            values *= gain[np.arange(first, first + len(values)) % _PLACES]
            pieces = np.fft.irfft(values, _FINE, axis=1).astype(np.float32) * _FINE_WINDOW / 2
            _add_hops(out[:, channel], pieces, first * _FINE_HOP, _FINE_HOP)
    return out[_FINE // 2:_FINE // 2 + len(sound)]


def without_frame_noise(sound: Sound) -> Sound:
    """The sound (samples, two channels) without the noise that repeats with its frames; always the same for the same
    sound. Peaks may move a little, also over 1."""
    if len(sound) < 2 * FRAME:
        return sound
    noise = np.random.default_rng(1)
    middle = _Channel((sound[:, 0] + sound[:, 1]) / 2).cleaned(noise)
    side = _Channel((sound[:, 0] - sound[:, 1]) / 2).cleaned(noise)
    return _evened(_evened(np.stack([middle + side, middle - side], axis=1)))
