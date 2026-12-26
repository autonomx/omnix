"""Music files: a 24-bit round trip, waveforms, untrusted uploads and exports."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import soundfile as sf

from app.platform.music import audio
from app.platform.music.contracts import SAMPLE_RATE, EngineNotReady, EngineRun
from app.platform.music.fake_engine import FakeEngine, tones
from app.platform.voice.contracts import integrated_loudness
from app.runtime.ffmpeg import ffmpeg_binary


@pytest.fixture
def ffmpeg() -> None:
    try:
        ffmpeg_binary()
    except RuntimeError as exc:
        pytest.skip(str(exc))


def test_a_song_is_stored_and_read_back_bit_for_bit(tmp_path: Path) -> None:
    song = tones(SAMPLE_RATE + 5, 4, level=0.9)
    audio.write(tmp_path / "song.flac", song)
    assert np.array_equal(audio.read(tmp_path / "song.flac"), song)
    assert sf.info(str(tmp_path / "song.flac")).subtype == "PCM_24"


def test_an_engines_float_output_is_rounded_to_24_bits(tmp_path: Path) -> None:
    sf.write(str(tmp_path / "out.wav"), np.array([[0.5, -0.5], [1.5, -1.5]]), SAMPLE_RATE, subtype="FLOAT")
    assert (audio.read(tmp_path / "out.wav") >> 8).tolist() == [[2 ** 22, -(2 ** 22)], [2 ** 23 - 1, -(2 ** 23)]]


def test_another_rate_is_refused(tmp_path: Path) -> None:
    sf.write(str(tmp_path / "out.wav"), np.zeros((10, 2)), 44_100)
    with pytest.raises(audio.AudioProblem):
        audio.read(tmp_path / "out.wav")


def test_the_waveform_finds_the_sound_and_the_final_fade() -> None:
    song = np.concatenate([np.zeros((SAMPLE_RATE, 2), np.int32), tones(8 * SAMPLE_RATE, 1), tones(4 * SAMPLE_RATE, 1)])
    fade = np.linspace(1, 0, 4 * SAMPLE_RATE)[:, None]
    song[-4 * SAMPLE_RATE:] = (song[-4 * SAMPLE_RATE:] * fade).astype(np.int32) & ~0xFF
    drawn = audio.waveform(song)

    assert len(drawn.low) == len(drawn.high) == 13 * drawn.per_second
    assert drawn.high[0] == 0 and 20 <= drawn.high[40] <= 27
    assert abs(drawn.sound_starts - SAMPLE_RATE) <= SAMPLE_RATE // 50
    assert 9 * SAMPLE_RATE <= drawn.fade_starts <= 11.2 * SAMPLE_RATE
    assert audio.waveform(np.zeros((0, 2), np.int32)).low == []


@pytest.mark.usefixtures("ffmpeg")
def test_an_upload_is_decoded_once_to_the_stored_format(tmp_path: Path) -> None:
    sf.write(str(tmp_path / "in.wav"), np.zeros(44_100), 44_100)
    audio.decode(tmp_path / "in.wav", tmp_path / "out.flac", longest_seconds=10)
    assert len(audio.read(tmp_path / "out.flac")) == SAMPLE_RATE


@pytest.mark.usefixtures("ffmpeg")
@pytest.mark.parametrize("content", [
    b"not music", b"#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\nsecret.wav\n#EXT-X-ENDLIST\n",
    b"ffconcat version 1.0\nfile 'secret.wav'\n",
])
def test_a_file_that_is_not_music_or_points_at_others_is_refused(tmp_path: Path, content: bytes) -> None:
    sf.write(str(tmp_path / "secret.wav"), np.zeros(48_000), 48_000)
    (tmp_path / "in.mp3").write_bytes(content)
    with pytest.raises(audio.AudioProblem):
        audio.decode(tmp_path / "in.mp3", tmp_path / "out.flac", longest_seconds=10)
    assert not (tmp_path / "out.flac").exists()


@pytest.mark.parametrize("fmt", ["wav", "flac", "mp3"])
def test_exports_carry_the_tag_and_the_loudness(tmp_path: Path, fmt: str) -> None:
    target = tmp_path / f"song{audio.EXPORT_FORMATS[fmt]['extension']}"
    audio.encode(tones(6 * SAMPLE_RATE, 2, level=0.05), target, fmt, loudness="podcast", comment="Made with AI (test)")
    with sf.SoundFile(str(target)) as song:
        assert song.comment == "Made with AI (test)"
        assert integrated_loudness(song.read(), song.samplerate) == pytest.approx(-16, abs=0.6)


def test_stereo_loudness_counts_both_sides() -> None:
    mono = np.sin(np.arange(3 * SAMPLE_RATE) * 2 * np.pi * 1000 / SAMPLE_RATE) * 0.1
    both = integrated_loudness(np.stack([mono, mono], axis=1), SAMPLE_RATE)
    assert both - integrated_loudness(mono, SAMPLE_RATE) == pytest.approx(3.01, abs=0.01)


def test_the_fake_engine_makes_a_take_once_and_refuses_an_old_turn(tmp_path: Path) -> None:
    engine = FakeEngine(tmp_path)
    run = EngineRun(key="r:1", operation="create", seed=1, lyrics="[Verse]\nOne\nTwo", length_samples=SAMPLE_RATE + 7)
    with pytest.raises(EngineNotReady):
        engine.start(run, None, turn=9)
    done = engine.start(run, None, turn=1)
    assert engine.start(run, None, turn=9) == done
    assert len(engine.started) == 1
    assert done.result is not None and done.result.length_samples == SAMPLE_RATE
    assert [time.index for time in done.result.line_times] == [0, 1]


def test_a_file_that_takes_too_long_to_read_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def slow(command: list[str], **options: Any) -> Any:
        Path(command[-1]).write_bytes(b"half")
        raise subprocess.TimeoutExpired(command, options["timeout"])

    monkeypatch.setattr("app.runtime.ffmpeg.ffmpeg_binary", lambda _what: "ffmpeg")
    monkeypatch.setattr(audio.subprocess, "run", slow)
    with pytest.raises(audio.AudioProblem, match="too long"):
        audio.decode(tmp_path / "in.mp3", tmp_path / "out.flac", longest_seconds=10)
    assert not (tmp_path / "out.flac").exists()


def test_a_long_mp3_is_written_in_pieces(tmp_path: Path) -> None:
    long = tones(SAMPLE_RATE * 240, 1)
    audio.encode(long, tmp_path / "long.mp3", "mp3")
    with sf.SoundFile(str(tmp_path / "long.mp3")) as sound:
        assert abs(sound.frames - len(long)) < SAMPLE_RATE // 5
