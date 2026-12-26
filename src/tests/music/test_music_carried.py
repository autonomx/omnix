"""An engine's notes travel inside the song's file and change nothing that is heard."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.platform.music import audio
from app.platform.music.carried import MOST_BYTES, NotFlac, carried, carry
from app.platform.music.fake_engine import tones


@pytest.fixture
def song(tmp_path: Path) -> Path:
    path = tmp_path / "song.flac"
    audio.write(path, tones(48_000, 3))
    return path


def test_the_notes_come_back_and_the_sound_is_the_same(song: Path) -> None:
    before = audio.read(song)
    notes = bytes(range(256)) * 9000
    assert carried(song) == b""
    carry(song, notes)
    assert carried(song) == notes
    assert np.array_equal(audio.read(song), before)
    assert [path.name for path in song.parent.iterdir()] == ["song.flac"]


def test_a_file_with_a_single_block_keeps_its_end_marked(tmp_path: Path) -> None:
    path = tmp_path / "bare.flac"
    path.write_bytes(b"fLaC" + bytes([0x80, 0, 0, 34]) + bytes(34) + b"frames")
    carry(path, b"notes")
    whole = path.read_bytes()
    assert whole[4] == 0 and whole[42] == 0x82 and whole.endswith(b"OMNXnotesframes")
    assert carried(path) == b"notes"


def test_no_notes_leave_the_file_alone(song: Path) -> None:
    before = song.read_bytes()
    carry(song, b"")
    assert song.read_bytes() == before


def test_what_does_not_fit_or_is_no_flac_is_refused(song: Path, tmp_path: Path) -> None:
    before = song.read_bytes()
    with pytest.raises(ValueError, match="don't fit"):
        carry(song, bytes(MOST_BYTES + 1))
    assert song.read_bytes() == before
    other = tmp_path / "other.wav"
    other.write_bytes(b"RIFF" + bytes(40))
    with pytest.raises(NotFlac):
        carried(other)
    cut = tmp_path / "cut.flac"
    cut.write_bytes(b"fLaC\x00")
    with pytest.raises(NotFlac):
        carried(cut)
