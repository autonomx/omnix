from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.apps.audiobook.take_check import TRAILING_LIMIT_SECONDS, run_on, speech_tail_seconds
from app.platform.voice.transcripts import TranscriptDocument


def _document(*segments: dict) -> TranscriptDocument:
    return TranscriptDocument.model_validate({"segments": list(segments)}).normalized()


def _transcribed(monkeypatch, document):
    calls = []

    def transcribe(audio, filename, *, language="", timeout=60.0):
        calls.append((audio, language))
        return document

    monkeypatch.setattr("app.platform.voice.transcription.running_service_timed_transcript", transcribe)
    monkeypatch.setattr("app.apps.audiobook.take_check._unavailable_until", 0.0)
    return calls


def test_the_tail_is_the_audio_after_the_last_transcribed_word(monkeypatch):
    # The Volume 23 take: speech ends at 7.04 s of a 12.08 s take.
    calls = _transcribed(monkeypatch, _document(
        {"start": 0.2, "end": 3.1, "speaker": "S1", "text": "Perugius stopped moving.",
         "words": [{"start": 0.2, "end": 0.9, "word": "Perugius"}, {"start": 2.5, "end": 3.1, "word": "moving."}]},
        {"start": 3.5, "end": 7.04, "speaker": "S1", "text": "I continued regardless.",
         "words": [{"start": 6.1, "end": 7.04, "word": "regardless."}]},
    ))
    assert speech_tail_seconds(b"take", 12.08, "en") == pytest.approx(5.04)
    assert calls == [(b"take", "en")]


def test_a_take_with_no_words_is_left_unchecked(monkeypatch):
    # Laughter ("Fwaha!") transcribes to nothing; it must not read as a run-on take.
    calls = _transcribed(monkeypatch, _document())
    assert speech_tail_seconds(b"take", 3.0, "en") is None
    assert speech_tail_seconds(b"take", 3.0, "en") is None
    assert len(calls) == 2


def test_after_the_service_gives_no_answer_takes_go_unchecked_without_waiting_on_it(monkeypatch):
    from app.apps.audiobook import take_check

    calls = _transcribed(monkeypatch, None)
    clock = iter([100.0, 100.0, 200.0, 401.0, 401.0])
    monkeypatch.setattr(take_check.time, "monotonic", lambda: next(clock))
    assert speech_tail_seconds(b"take", 3.0, "en") is None
    assert speech_tail_seconds(b"take", 3.0, "en") is None  # 100 s later: still backing off
    assert len(calls) == 1
    assert speech_tail_seconds(b"take", 3.0, "en") is None  # 301 s later: asked again
    assert len(calls) == 2


def test_only_more_than_the_limit_counts_as_running_on():
    assert TRAILING_LIMIT_SECONDS == 2.0
    assert not run_on(None) and not run_on(0.64) and not run_on(2.0)
    assert run_on(2.2)


def test_the_running_service_is_asked_directly_and_its_failures_are_no_answer(monkeypatch):
    from app.platform.voice import transcription

    posts = []
    replies = iter([
        SimpleNamespace(status_code=200, json=lambda: {"segments": [
            {"start": 0.0, "end": 1.0, "speaker": "S1", "text": "hi", "words": [{"start": 0.1, "end": 0.6, "word": "hi"}]}]}),
        SimpleNamespace(status_code=200, json=lambda: {"ok": False, "code": "model_unavailable"}),
        SimpleNamespace(status_code=503, json=lambda: {}),
        OSError("connection refused"),
    ])

    def post(url, **kwargs):
        posts.append((url, kwargs["data"], kwargs["retry"]))
        reply = next(replies)
        if isinstance(reply, Exception):
            raise reply
        return reply

    endpoint = SimpleNamespace(url="http://127.0.0.1:5201/transcribe")
    monkeypatch.setattr("app.runtime.config.get_runtime_config", lambda: SimpleNamespace(stt=endpoint))
    monkeypatch.setattr("app.runtime.http_client.shared_http_client", lambda _name: SimpleNamespace(post=post))
    monkeypatch.setattr("app.security.service_token.service_headers", lambda: {})
    monkeypatch.setattr(transcription, "speech_wav_16k", lambda audio, filename: b"16k:" + audio)

    document = transcription.running_service_timed_transcript(b"take", "take.wav", language="en")
    assert [word.end for segment in document.segments for word in segment.words] == [0.6]
    assert transcription.running_service_timed_transcript(b"take", "take.wav") is None
    assert transcription.running_service_timed_transcript(b"take", "take.wav") is None
    assert transcription.running_service_timed_transcript(b"take", "take.wav") is None
    assert posts[0] == ("http://127.0.0.1:5201/transcribe/timed",
                        {"language": "en", "diarize": "false", "speakers": "0", "may_skip": "true"}, False)
    monkeypatch.setattr("app.runtime.config.get_runtime_config", lambda: SimpleNamespace(stt=None))
    assert transcription.running_service_timed_transcript(b"take", "take.wav") is None
    assert len(posts) == 4
