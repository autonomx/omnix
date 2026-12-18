"""Speech through OpenRouter: the workspace's key per call, PCM as it arrives, transcripts timed (cloud plan 5.3)."""
from __future__ import annotations

import base64
import io
import json
import wave

import httpx
import numpy as np
import pytest

from app.providers import openrouter_api, openrouter_speech
from app.providers.catalog import LOCAL_DEVICE, provider_supports
from app.runtime import config as runtime_config
from app.runtime.http_client import PooledHttpClient

ACCOUNT = {"key": "sk-or-workspace", "tts_model": "fish-audio/s3-pro:free", "stt_model": "fish-audio/transcribe-2-pro:free",
           "provider": {"data_collection": "deny"}}


@pytest.fixture(autouse=True)
def _no_waits(monkeypatch):
    waits: list[float] = []
    monkeypatch.setattr(openrouter_api.time, "sleep", waits.append)
    return waits


def _install(monkeypatch, handler, account=ACCOUNT) -> list[httpx.Request]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = PooledHttpClient("test-openrouter-speech", transport=httpx.MockTransport(record))
    monkeypatch.setattr(openrouter_speech, "_http", lambda: client)
    monkeypatch.setattr(openrouter_speech, "_account", lambda: dict(account))
    return seen


def _pcm(seconds: float, rate: int) -> bytes:
    samples = (np.sin(np.linspace(0, 440 * 2 * np.pi * seconds, int(rate * seconds))) * 12000).astype("<i2")
    return samples.tobytes()


def _wav(pcm: bytes, rate: int) -> bytes:
    return openrouter_speech.wav_of(pcm, rate)


# --- TTS -----------------------------------------------------------------------------------------------------------

def test_a_render_asks_for_pcm_with_the_workspaces_key_and_returns_wav(monkeypatch) -> None:
    pcm = _pcm(0.5, 24000)
    seen = _install(monkeypatch, lambda request: httpx.Response(
        200, content=pcm, headers={"content-type": "audio/pcm;rate=24000;channels=1"}))

    result = openrouter_speech.OpenRouterTTSProvider(config={}).generate_audio("Hello there.")

    assert result["success"] is True and result["format"] == "audio/wav" and result["sample_rate"] == 24000
    with wave.open(io.BytesIO(base64.b64decode(result["audio"])), "rb") as audio:
        assert (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) == (24000, 1, 2)
        assert audio.readframes(audio.getnframes()) == pcm
    request = seen[0]
    assert request.url.path == "/api/v1/audio/speech"
    assert request.headers["authorization"] == "Bearer sk-or-workspace"
    body = json.loads(request.content)
    assert body == {"model": "fish-audio/s3-pro:free", "input": "Hello there.", "response_format": "pcm",
                    "provider": {"data_collection": "deny"}}


def test_a_voice_goes_as_its_clip_and_transcript(monkeypatch, tmp_path) -> None:
    from app.providers import voice_references

    clip = tmp_path / "mine.wav"
    clip.write_bytes(_wav(_pcm(0.1, 16000), 16000))
    monkeypatch.setattr(voice_references, "clone_reference", lambda speaker: (str(clip), "my own words"))
    seen = _install(monkeypatch, lambda request: httpx.Response(200, content=b"\x00\x00" * 10,
                                                                headers={"content-type": "audio/pcm;rate=44100"}))

    openrouter_speech.OpenRouterTTSProvider(config={}).generate_audio("Hi.", speaker="voice-cloning:Mine-1a2b")

    references = json.loads(seen[0].content)["input_references"]
    assert references[0]["type"] == "input_audio"
    assert references[0]["input_audio"]["data"].startswith("data:audio/wav;base64,")
    assert references[1] == {"type": "text", "text": "my own words"}


def test_an_unknown_voice_is_refused_not_spoken_in_another(monkeypatch) -> None:
    from app.providers import voice_references

    monkeypatch.setattr(voice_references, "clone_reference", lambda speaker: (None, ""))
    seen = _install(monkeypatch, lambda request: httpx.Response(200, content=b""))

    result = openrouter_speech.OpenRouterTTSProvider(config={}).generate_audio("Hi.", speaker="someone-elses")

    assert result["success"] is False and "voice_not_found" in result["error"]
    assert seen == []


def test_the_stream_yields_whole_samples_as_they_arrive(monkeypatch) -> None:
    pcm = _pcm(0.2, 44100)

    def handler(request: httpx.Request) -> httpx.Response:
        # Odd-sized pieces: a sample split across two must be joined, not dropped.
        pieces = [pcm[i:i + 1001] for i in range(0, len(pcm), 1001)]
        return httpx.Response(200, content=iter(pieces), headers={"content-type": "audio/pcm;rate=44100;channels=1"})

    _install(monkeypatch, handler)
    chunks = list(openrouter_speech.OpenRouterTTSProvider(config={}).generate_audio_stream("Hi."))

    assert all(rate == 44100 for _samples, rate, _timing in chunks)
    assert "first_audio_ms" in chunks[0][2]
    joined = np.concatenate([samples for samples, _rate, _timing in chunks])
    assert np.allclose(joined, np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0)


def test_a_minute_limit_is_waited_out(monkeypatch, _no_waits) -> None:
    answers = iter([
        httpx.Response(429, json={"error": {"message": "Rate limit exceeded: free-models-per-min."}},
                       headers={"retry-after": "1"}),
        httpx.Response(200, content=b"\x01\x00" * 4, headers={"content-type": "audio/pcm;rate=44100"}),
    ])
    _install(monkeypatch, lambda request: next(answers))

    assert openrouter_speech.OpenRouterTTSProvider(config={}).generate_audio("Hi.")["success"] is True
    assert _no_waits == [1.0]


def test_a_data_policy_refusal_says_what_to_do(monkeypatch) -> None:
    _install(monkeypatch, lambda request: httpx.Response(
        404, json={"error": {"message": "No endpoints found matching your data policy"}}))

    result = openrouter_speech.OpenRouterTTSProvider(config={}).generate_audio("Hi.")

    assert result["success"] is False and result["code"] == "openrouter_data_collection_required"


def test_a_workspace_without_a_key_is_told_to_add_one(monkeypatch) -> None:
    from app.settings import access

    monkeypatch.setattr(access, "load_settings", lambda: {"openrouter": {}})
    monkeypatch.setattr(access, "load_secrets", lambda: {"api_keys": {}})
    with pytest.raises(openrouter_speech.SpeechNotConfigured):
        openrouter_speech._account()


def test_the_account_is_read_per_call_from_the_workspace(monkeypatch) -> None:
    from app.settings import access

    monkeypatch.setattr(access, "load_settings", lambda: {"openrouter": {"data_collection": "allow", "tts_model": "x/y"}})
    monkeypatch.setattr(access, "load_secrets", lambda: {"api_keys": {"openrouter": " sk-or-a "}})
    account = openrouter_speech._account()
    assert account["key"] == "sk-or-a" and account["tts_model"] == "x/y"
    assert account["stt_model"] == "fish-audio/transcribe-2-pro:free"
    assert account["provider"] == {"data_collection": "allow"}


# --- STT -----------------------------------------------------------------------------------------------------------

def test_markers_are_stripped() -> None:
    assert openrouter_speech.clean_transcript("<|speaker:0|> Hello [emphasis] there.  ") == "Hello there."


def test_a_timed_transcript_has_words_and_no_markers(monkeypatch, tmp_path) -> None:
    seen = _install(monkeypatch, lambda request: httpx.Response(200, json={
        "text": "<|speaker:0|>Hello there. [laughs] Again.",
        "words": [{"word": "<|speaker:0|>Hello", "start": 0.1, "end": 0.4}, {"word": "there.", "start": 0.45, "end": 0.8},
                  {"word": "[laughs]", "start": 0.9, "end": 1.0}, {"word": "Again.", "start": 2.0, "end": 2.4}],
    }))
    source = tmp_path / "speech.wav"
    source.write_bytes(_wav(_pcm(3.0, 16000), 16000))

    result = openrouter_speech.OpenRouterSTTProvider(config={}).transcribe_timed(str(source), language="en",
                                                                                   diarize=False)

    assert result["success"] is True
    document = result["document"]
    assert document["text"] == "Hello there. Again."
    assert [segment["text"] for segment in document["segments"]] == ["Hello there.", "Again."]
    assert document["segments"][0]["words"][0] == {"start": 0.1, "end": 0.4, "word": "Hello"}
    body = json.loads(seen[0].content)
    assert body["response_format"] == "verbose_json" and body["timestamp_granularities"] == ["word"]
    assert body["input_audio"]["format"] == "wav" and body["language"] == "en"
    from app.platform.voice.transcripts import TranscriptDocument

    TranscriptDocument.model_validate(document)


def test_speakers_are_not_labelled(monkeypatch, tmp_path) -> None:
    _install(monkeypatch, lambda request: httpx.Response(200, json={}))
    result = openrouter_speech.OpenRouterSTTProvider(config={}).transcribe_timed("x.wav", diarize=True)
    assert result == {"success": False, "code": "unsupported", "error": "OpenRouter transcription does not label speakers"}


def test_long_audio_goes_in_pieces_and_times_add_up(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(openrouter_speech, "STT_PIECE_SECONDS", 2.0)
    durations: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        audio = base64.b64decode(json.loads(request.content)["input_audio"]["data"])
        with wave.open(io.BytesIO(audio), "rb") as piece:
            durations.append(piece.getnframes() / piece.getframerate())
        return httpx.Response(200, json={"text": "word.", "words": [{"word": "word.", "start": 0.5, "end": 0.7}]})

    _install(monkeypatch, handler)
    result = openrouter_speech.OpenRouterSTTProvider(config={}).transcribe_raw(_wav(_pcm(5.0, 16000), 16000))

    assert result["success"] is True
    assert len(durations) >= 3 and all(1.5 <= length <= 2.0 for length in durations[:-1])
    assert abs(sum(durations) - 5.0) < 1e-6
    starts = [segment["start"] for segment in result["segments"]]
    assert starts[0] == 0.5 and starts == sorted(starts) and len(set(starts)) == len(durations)
    assert starts[1] == pytest.approx(durations[0] + 0.5, abs=1e-3)


def test_raw_pcm_is_wrapped_at_its_rate(monkeypatch) -> None:
    rates: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        audio = base64.b64decode(json.loads(request.content)["input_audio"]["data"])
        with wave.open(io.BytesIO(audio), "rb") as piece:
            rates.append(piece.getframerate())
        return httpx.Response(200, json={"text": "", "words": []})

    _install(monkeypatch, handler)
    result = openrouter_speech.OpenRouterSTTProvider(config={}).transcribe_raw(_pcm(0.5, 8000), sample_rate=8000)

    assert rates == [8000]
    assert result["success"] is False and result["error"] == "No speech detected in audio"


# --- Where the engines are offered ---------------------------------------------------------------------------------

@pytest.fixture
def cloud_profile(monkeypatch):
    monkeypatch.setattr(runtime_config, "_process_config", None)
    monkeypatch.setenv("OMNIX_PROFILE", "cloud")


def test_hosted_speech_needs_no_local_device() -> None:
    assert not provider_supports("openrouter-tts", LOCAL_DEVICE, "tts")
    assert not provider_supports("openrouter-stt", LOCAL_DEVICE, "stt")


def test_the_cloud_lists_and_builds_only_openrouter_speech(cloud_profile, monkeypatch) -> None:
    from app.providers import service
    from app.providers.audio_registry import get_audio_registry

    assert {row["name"] for row in get_audio_registry().list_tts_providers()} == {"openrouter-tts"}
    assert {row["name"] for row in get_audio_registry().list_stt_providers()} == {"openrouter-stt"}
    monkeypatch.setattr(service, "load_settings", lambda: {"audio_provider_tts": "openrouter-tts"})
    for name in ("faster-qwen3-tts", "fish-s2-pro"):
        with pytest.raises(RuntimeError, match="tts_engine_not_offered"):
            service.get_tts_provider(name)
        with pytest.raises(RuntimeError, match="tts_engine_not_offered"):
            service.pinned_tts_provider(name)
    with pytest.raises(RuntimeError, match="stt_engine_not_offered"):
        service.get_stt_provider("parakeet")


def test_the_cloud_offers_no_local_engine_to_select(cloud_profile) -> None:
    from app.platform.voice import tts_engines

    assert tts_engines.local_engine_ids() == ()
    with pytest.raises(ValueError):
        tts_engines.select_tts_engine("faster-qwen3-tts")
