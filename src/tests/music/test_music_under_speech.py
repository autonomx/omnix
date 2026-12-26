"""Music around and under speech: real FFmpeg on tones, so where each sound is can be measured."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest
import soundfile as sf

from app.platform.music import audio, under_speech
from app.platform.music.contracts import SAMPLE_RATE, SpeechMusic

SPEECH_RATE = 24_000
SPEECH_HZ, OPENING_HZ, ENDING_HZ, BACKGROUND_HZ = 1_000, 300, 500, 3_000


def _tone(hz: float, seconds: float, rate: int, level: float) -> Any:
    return level * np.sin(2 * np.pi * hz * np.arange(round(seconds * rate)) / rate)


def _song(path: Path, hz: float, seconds: float, level: float = 0.3) -> Path:
    tone = _tone(hz, seconds, SAMPLE_RATE, level)
    sf.write(str(path), np.column_stack([tone, tone]), SAMPLE_RATE, subtype="PCM_24")
    return path


@pytest.fixture
def speech(tmp_path: Path) -> Path:
    """Twenty seconds: somebody speaks, except between 8 s and 14 s."""
    spoken = _tone(SPEECH_HZ, 20, SPEECH_RATE, 0.2)
    spoken[8 * SPEECH_RATE:14 * SPEECH_RATE] = 0
    sf.write(str(tmp_path / "speech.wav"), spoken, SPEECH_RATE, subtype="PCM_16")
    return tmp_path / "speech.wav"


def _strength(values: Any, hz: float, start: float, seconds: float = 1.0) -> float:
    """How strong one tone is in a stretch, in dB."""
    part = values[round(start * SAMPLE_RATE):round((start + seconds) * SAMPLE_RATE), 0]
    wave = np.exp(-2j * np.pi * hz * np.arange(len(part)) / SAMPLE_RATE)
    return float(20 * np.log10(max(1e-6, 2 * abs(np.mean(part * wave)))))


def _read(path: Path) -> Any:
    values, rate = sf.read(str(path), always_2d=True)
    assert (rate, values.shape[1]) == (SAMPLE_RATE, 2)
    return values


def test_background_music_is_lowered_while_somebody_speaks_and_keeps_the_length(speech: Path, tmp_path: Path) -> None:
    song = _song(tmp_path / "song.flac", BACKGROUND_HZ, 5)  # shorter than the speech: it starts again
    mixed = under_speech.mix(speech, {"background": song}, tmp_path / "out.wav")
    assert (mixed.seconds, mixed.speech_starts) == (20, 0)
    values = _read(tmp_path / "out.wav")
    assert len(values) == 20 * SAMPLE_RATE
    spoken, between = _strength(values, BACKGROUND_HZ, 6), _strength(values, BACKGROUND_HZ, 12.5)
    assert between - spoken > 6
    # Under the speech, and there in the last loop too.
    assert _strength(values, SPEECH_HZ, 6) - spoken > 15
    assert _strength(values, BACKGROUND_HZ, 15) == pytest.approx(spoken, abs=2)
    # The voice is as loud as it was, on both sides.
    assert _strength(values, SPEECH_HZ, 6) == pytest.approx(20 * np.log10(0.2), abs=0.3)
    assert np.allclose(values[:, 0], values[:, 1], atol=1e-3)


def test_the_level_and_how_loud_the_song_is(speech: Path, tmp_path: Path) -> None:
    quiet, loud = _song(tmp_path / "q.flac", BACKGROUND_HZ, 25, 0.02), _song(tmp_path / "l.flac", BACKGROUND_HZ, 25, 0.8)

    def background(song: Path, level: Any) -> float:
        under_speech.mix(speech, {"background": song}, tmp_path / "out.wav", level=level)
        return _strength(_read(tmp_path / "out.wav"), BACKGROUND_HZ, 12.5)

    low, medium, high = (background(loud, level) for level in ("low", "medium", "high"))
    assert low < medium - 3 < high - 6
    assert background(quiet, "medium") == pytest.approx(medium, abs=1)


def test_an_opening_and_an_ending_stand_around_the_speech(speech: Path, tmp_path: Path) -> None:
    songs = {"opening": _song(tmp_path / "o.flac", OPENING_HZ, 60), "ending": _song(tmp_path / "e.flac", ENDING_HZ, 60)}
    mixed = under_speech.mix(speech, songs, tmp_path / "out.wav")
    lead, tail = under_speech.OPENING_ALONE_SECONDS, under_speech.ENDING_ALONE_SECONDS
    assert (mixed.speech_starts, mixed.seconds) == (lead, lead + 20 + tail)
    values = _read(tmp_path / "out.wav")
    assert len(values) == mixed.seconds * SAMPLE_RATE
    assert _strength(values, SPEECH_HZ, lead - 1.5) < -60 < -20 < _strength(values, SPEECH_HZ, lead + 0.5)
    assert _strength(values, OPENING_HZ, 2) > -20
    assert _strength(values, OPENING_HZ, lead + 1) < _strength(values, OPENING_HZ, 2) - 6
    assert _strength(values, OPENING_HZ, lead + 8) < -70
    assert _strength(values, ENDING_HZ, lead + 10) < -70
    assert _strength(values, ENDING_HZ, lead + 20 + 3) > -20
    assert np.max(np.abs(values[-200:])) < 0.01


def test_songs_shorter_than_their_place(speech: Path, tmp_path: Path) -> None:
    short = _song(tmp_path / "short.flac", OPENING_HZ, 3)
    mixed = under_speech.mix(speech, {"opening": short, "ending": short, "background": short}, tmp_path / "out.wav")
    assert (mixed.speech_starts, mixed.seconds) == (3, 3 + 20 + 1.5)
    assert len(_read(tmp_path / "out.wav")) == round(mixed.seconds * SAMPLE_RATE)


def test_without_music_only_the_form_changes(speech: Path, tmp_path: Path) -> None:
    under_speech.mix(speech, {}, tmp_path / "out.wav")
    values = _read(tmp_path / "out.wav")
    assert len(values) == 20 * SAMPLE_RATE
    assert _strength(values, SPEECH_HZ, 6) == pytest.approx(20 * np.log10(0.2), abs=0.1)


def test_silence_as_mp3(tmp_path: Path) -> None:
    sf.write(str(tmp_path / "silence.wav"), np.zeros(SPEECH_RATE * 4), SPEECH_RATE, subtype="PCM_16")
    song = _song(tmp_path / "song.flac", BACKGROUND_HZ, 5)
    under_speech.mix(tmp_path / "silence.wav", {"background": song}, tmp_path / "out.mp3", fmt="mp3")
    assert sf.info(str(tmp_path / "out.mp3")).format == "MP3"


def test_it_can_be_stopped(speech: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(under_speech, "_LOOK_SECONDS", 0.001)
    heard: list[float] = []

    def tell(done: float) -> bool:
        heard.append(done)
        return False

    with pytest.raises(under_speech.MixStopped):
        under_speech.mix(speech, {}, tmp_path / "out.wav", tell=tell)
    assert len(heard) == 1 and not list(tmp_path.glob("mix-*"))


def test_what_is_not_a_recording_is_refused(tmp_path: Path) -> None:
    (tmp_path / "speech.wav").write_text("not sound", encoding="utf-8")
    with pytest.raises(audio.AudioProblem):
        under_speech.mix(tmp_path / "speech.wav", {}, tmp_path / "out.wav")


def test_the_versions_named_are_the_ones_used(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from app.platform.music import offers

    asked: dict[str, Any] = {}
    monkeypatch.setattr(offers, "version_sounds", lambda ids: {each: Path(f"{each}.flac") for each in ids})
    monkeypatch.setattr(under_speech, "mix", lambda *args, **options: asked.update(args=args, options=options))
    under_speech.mix_from_library(Path("s.wav"), SpeechMusic(opening="a", background="b", level="low"), tmp_path / "o.wav")
    assert asked["args"][1] == {"opening": Path("a.flac"), "background": Path("b.flac")}
    assert asked["options"] == {"level": "low"}
