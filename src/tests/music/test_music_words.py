"""The lines of a song from a transcript, and asking only a speech recognition that is running."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.platform.music.contracts import SAMPLE_RATE
from app.platform.music.words_jobs import sung_lines
from app.platform.voice import transcription
from app.platform.voice.contracts import TranscriptDocument
from app.providers import service as providers

LENGTH = 60 * SAMPLE_RATE


def read(*segments: dict[str, Any]) -> list[str]:
    document = TranscriptDocument.model_validate({"language": "en", "segments": [
        {"id": at, "speaker": "", **segment} for at, segment in enumerate(segments)]})
    return [line.text for line in sung_lines(document, "w", LENGTH)]


def sung(text: str, *, gaps: dict[int, float] | None = None) -> dict[str, Any]:
    words, at = [], 0.0
    for number, word in enumerate(text.split()):
        at += (gaps or {}).get(number, 0.0)
        words.append({"word": word, "start": at, "end": at + 0.3})
        at += 0.3
    return {"start": 0.0, "end": at, "text": text, "words": words}


def test_a_line_ends_where_the_singer_breathes() -> None:
    assert read(sung("one two three four five six", gaps={3: 0.4})) == ["one two three", "four five six"]
    assert read(sung("one two three four five six", gaps={1: 0.4, 4: 2.0})) == ["one two three four", "five six"]
    assert read(sung("oh yes, and then we go, my friend. Again")) == ["oh yes, and then we go,", "my friend.", "Again"]
    assert [len(line.split()) for line in read(sung("la " * 30))] == [12, 12, 6]
    assert read({"start": 0.0, "end": 2.0, "text": " [no]  word times "}, sung("next")) == ["no word times", "next"]


def test_times_stay_inside_the_song_and_a_long_text_is_cut() -> None:
    document = TranscriptDocument.model_validate({"language": "en", "segments": [
        {"id": 0, "speaker": "", "start": 59.0, "end": 70.0, "text": "at the end"}, {"id": 1, "speaker": "", "start": 70.0, "end": 71.0, "text": "after"}]})
    lines = sung_lines(document, "w", LENGTH)
    assert [(line.id, line.end_sample, line.time_source) for line in lines] == [("w-1", LENGTH, "suggested"), ("w-2", None, "")]
    assert sum(len(line) + 1 for line in read(sung("lalala " * 3_000))) <= 8_000


class Provider:
    def __init__(self, healthy: bool = True) -> None:
        self.healthy, self.started = healthy, 0

    def health_check(self) -> bool:
        return self.healthy

    def start(self) -> None:
        self.started += 1


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> Provider:
    made = Provider()
    monkeypatch.setattr(providers, "load_settings", lambda: {"audio_provider_stt": "parakeet"})
    monkeypatch.setattr(providers, "_stt_provider_instance", None)
    monkeypatch.setattr(providers, "get_audio_registry",
                        lambda: SimpleNamespace(create_stt_provider=lambda _name, config: made))
    return made


def test_a_provider_that_does_not_answer_is_not_started(provider: Provider) -> None:
    assert providers.running_stt_provider() is provider and transcription.speech_recognition_running()
    provider.healthy = False
    assert providers.running_stt_provider() is None and not transcription.speech_recognition_running()
    with pytest.raises(transcription.SpeechRecognitionOff):
        transcription.transcribe_if_running(b"sound", "voice.flac")
    assert provider.started == 0


def test_a_provider_that_goes_away_in_the_middle_is_said(provider: Provider, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: Any, **asked: Any) -> None:
        assert asked["provider"] is provider and asked["diarize"] is False
        raise OSError("lost")

    monkeypatch.setattr(transcription, "transcribe_timed_audio", fail)
    with pytest.raises(OSError):
        transcription.transcribe_if_running(b"sound", "voice.flac")
    monkeypatch.setattr(transcription, "speech_recognition_running", lambda: True)
    answers = iter([True, False])
    monkeypatch.setattr(provider, "health_check", lambda: next(answers))
    with pytest.raises(transcription.SpeechRecognitionOff):
        transcription.transcribe_if_running(b"sound", "voice.flac")
