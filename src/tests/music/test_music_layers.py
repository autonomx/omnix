"""Mixing a song's layers: arithmetic on the song as it is, never a rebuild from the parts."""
from __future__ import annotations

import numpy as np
import pytest
from pydantic import ValidationError

from app.platform.music.inputs import LayerLevel, MixSong
from app.platform.music.layers import mixed, without
from app.platform.music.splice import CHUNK, FULL, to_audio, to_float

LENGTH = CHUNK + 1000


def _noise(seed: int, level: float) -> np.ndarray:
    return to_audio(np.random.default_rng(seed).uniform(-level, level, (LENGTH, 2)) * FULL)


@pytest.fixture
def song() -> np.ndarray:
    return _noise(1, 0.5)


def test_a_layer_nobody_touched_leaves_the_song_as_it_is(song: np.ndarray) -> None:
    layers = {"vocals": _noise(2, 0.2), "drums": _noise(3, 0.2)}
    levels = [LayerLevel(kind="vocals"), LayerLevel(kind="drums")]
    assert np.array_equal(mixed(song, layers, levels), song)
    # What the separator missed stays in too: only the drums' own sound goes.
    quiet = mixed(song, layers, [LayerLevel(kind="vocals"), LayerLevel(kind="drums", gain=0)])
    assert np.allclose(to_float(quiet), to_float(without(song, layers["drums"])), atol=2)


def test_louder_softer_and_to_one_side(song: np.ndarray) -> None:
    bass = _noise(4, 0.1)
    half = mixed(song, {"bass": bass}, [LayerLevel(kind="bass", gain=0.5)])
    assert np.allclose(to_float(half), to_float(song) - to_float(bass) / 2, atol=2)
    left = to_float(mixed(np.zeros_like(song) + bass, {"bass": bass}, [LayerLevel(kind="bass", pan=-1)]))
    assert np.allclose(left[:, 0], to_float(bass).sum(axis=1), atol=2) and np.allclose(left[:, 1], 0, atol=2)


def test_a_mix_above_full_scale_is_turned_down_as_a_whole() -> None:
    song = to_audio(np.full((LENGTH, 2), 0.8 * FULL))
    song[: LENGTH // 2] //= 2
    loud = to_float(mixed(song, {"other": song}, [LayerLevel(kind="other", gain=2)]))
    assert 0.98 * FULL < loud.max() <= FULL
    # Both halves by the same amount, so that the quiet one stays half as loud.
    assert loud[0, 0] == pytest.approx(loud[-1, 0] / 2, rel=1e-3)


@pytest.mark.parametrize("levels", [
    [{"kind": "vocals"}],
    [{"kind": "vocals", "gain": 0}, {"kind": "vocals", "gain": 1}],
    [{"kind": kind, "gain": 0} for kind in ("vocals", "drums", "bass", "other")],
    [{"kind": "vocals", "gain": 2.5}],
])
def test_a_mix_must_change_something_and_leave_something(levels: list[dict]) -> None:
    with pytest.raises(ValidationError):
        MixSong(form_key="form-mix-1", operation="mix", source_version_id="v", levels=levels)
