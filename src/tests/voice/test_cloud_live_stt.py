"""The cloud profile's live transcription socket speaks the page's segmented protocol (cloud plan 5.3)."""
from __future__ import annotations

import base64
import json

import numpy as np
from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient

from app.platform.voice import cloud_live_stt
from app.providers.live_stt_contracts import CAP_BINARY_AUDIO_FRAMES


def _app(transcribe, **options) -> TestClient:
    app = FastAPI()

    @app.websocket("/ws")
    async def socket(websocket: WebSocket) -> None:
        await cloud_live_stt.serve(websocket, transcribe=transcribe, **options)

    return TestClient(app, base_url="http://localhost")


def _pcm(samples: int) -> bytes:
    return (np.arange(samples) % 200 - 100).astype("<i2").tobytes()


def _audio(segment: str, sequence: int, start: int, pcm: bytes, *, capture_start: int = 0) -> str:
    return json.dumps({"type": "audio", "protocol": "segmented-v1", "sessionId": "s", "captureEpoch": "e1",
                       "segmentId": segment, "sequence": sequence, "captureStartSample": capture_start,
                       "primaryStartSample": capture_start, "sampleStart": start, "sampleEnd": start + len(pcm) // 2,
                       "sampleRate": 16000, "data": base64.b64encode(pcm).decode()})


def _finalize(segment: str, sequence: int, end: int, request: str) -> str:
    return json.dumps({"type": "finalize", "protocol": "segmented-v1", "sessionId": "s", "captureEpoch": "e1",
                       "segmentId": segment, "sequence": sequence, "finalizeRequestId": request,
                       "captureStartSample": 0, "primaryStartSample": 0, "endSample": end})


def _until(ws, kind: str) -> dict:
    while True:
        message = json.loads(ws.receive_text())
        if message["type"] == kind:
            return message


def test_a_finalized_segment_comes_back_as_its_words() -> None:
    heard: list[tuple[bytes, str]] = []

    async def transcribe(pcm: bytes, language: str) -> str:
        heard.append((pcm, language))
        return "hello jenks"

    client = _app(transcribe, repair=lambda text: text.replace("jenks", "Jinx"), language="en")
    first, second = _pcm(320), _pcm(320)
    with client.websocket_connect("/ws") as ws:
        ready = json.loads(ws.receive_text())
        assert ready["type"] == "ready" and ready["protocol"] == "segmented-v1"
        assert ready["provider"] == "openrouter-stt" and ready["sampleRate"] == 16000
        assert CAP_BINARY_AUDIO_FRAMES in ready["capabilities"] and "result_replay" not in ready["capabilities"]
        ws.send_text(json.dumps({"type": "hello", "sessionId": "s", "captureEpoch": "e1", "sampleRate": 16000}))
        assert _until(ws, "session_ready") == {"type": "session_ready", "sessionId": "s", "provider": "openrouter-stt",
                                               "results": []}
        ws.send_text(_audio("seg-1", 1, 0, first))
        assert _until(ws, "audio_buffered")["acceptedThroughSample"] == 320
        ws.send_text(_audio("seg-1", 1, 0, first))  # sent again after a reconnect: taken once
        assert _until(ws, "audio_buffered")["acceptedThroughSample"] == 320
        ws.send_text(_audio("seg-1", 1, 320, second))
        assert _until(ws, "audio_buffered")["acceptedThroughSample"] == 640
        ws.send_text(_finalize("seg-1", 1, 640, "fin-1"))
        assert _until(ws, "finalize_queued")["segmentId"] == "seg-1"
        result = _until(ws, "result_available")

    assert heard == [(first + second, "en")]
    assert result["text"] == "hello Jinx"
    assert (result["segmentId"], result["sequence"], result["finalizeRequestId"]) == ("seg-1", 1, "fin-1")
    assert (result["captureEpoch"], result["startSample"], result["endSample"]) == ("e1", 0, 640)
    assert result["acceptedThroughSample"] == 640 and result["resultId"]


def test_binary_frames_are_read() -> None:
    from app.providers.live_stt_contracts import MAX_BINARY_FRAME_HEADER_BYTES  # noqa: F401 - the format's module

    got: list[bytes] = []

    async def transcribe(pcm: bytes, language: str) -> str:
        got.append(pcm)
        return "ok"

    pcm = _pcm(160)
    header = json.dumps({"segmentId": "seg-1", "sequence": 1, "captureStartSample": 0, "primaryStartSample": 0,
                         "sampleStart": 0, "sampleRate": 16000, "captureEpoch": "e1"}).encode()
    frame = len(header).to_bytes(4, "little") + header + pcm
    with _app(transcribe).websocket_connect("/ws") as ws:
        _until(ws, "ready")
        ws.send_bytes(frame)
        _until(ws, "audio_buffered")
        ws.send_text(_finalize("seg-1", 1, 160, "fin"))
        _until(ws, "result_available")
    assert got == [pcm]


def test_a_failed_transcription_is_a_segment_error_without_the_words() -> None:
    async def transcribe(pcm: bytes, language: str) -> str:
        raise RuntimeError("openrouter_daily_limit")

    with _app(transcribe).websocket_connect("/ws") as ws:
        _until(ws, "ready")
        ws.send_text(_audio("seg-1", 1, 0, _pcm(320)))
        ws.send_text(_finalize("seg-1", 1, 320, "fin"))
        error = _until(ws, "segment_error")
    assert error["segmentId"] == "seg-1" and error["errorCode"] == "openrouter_daily_limit"
    assert error["retryable"] is False


def test_a_segment_with_no_audio_answers_empty() -> None:
    async def transcribe(pcm: bytes, language: str) -> str:
        raise AssertionError("nothing to transcribe")

    with _app(transcribe).websocket_connect("/ws") as ws:
        _until(ws, "ready")
        ws.send_text(_finalize("seg-9", 3, 0, "fin"))
        result = _until(ws, "result_available")
    assert result["text"] == "" and result["sequence"] == 3


def test_wrong_rate_gaps_and_oversized_segments_are_refused() -> None:
    async def transcribe(pcm: bytes, language: str) -> str:
        return ""

    with _app(transcribe).websocket_connect("/ws") as ws:
        _until(ws, "ready")
        wrong = json.loads(_audio("seg-1", 1, 0, _pcm(10)))
        ws.send_text(json.dumps({**wrong, "sampleRate": 48000}))
        assert _until(ws, "segment_error")["errorCode"] == "sample_rate_mismatch"
        ws.send_text(_audio("seg-2", 2, 0, _pcm(10)))
        _until(ws, "audio_buffered")
        ws.send_text(_audio("seg-2", 2, 50, _pcm(10)))
        gap = _until(ws, "segment_error")
        assert gap["errorCode"] == "audio_frame_gap" and gap["retryable"] is True
        big = _pcm(cloud_live_stt.MAX_SEGMENT_BYTES // 2 + 2)
        ws.send_text(_audio("seg-3", 3, 0, big))
        assert _until(ws, "segment_error")["errorCode"] == "segment_audio_limit"


def test_the_calls_names_reach_the_control_hook() -> None:
    seen: list[str] = []

    async def control(data: dict) -> None:
        seen.append(data["type"])

    async def transcribe(pcm: bytes, language: str) -> str:
        return ""

    with _app(transcribe, on_control=control).websocket_connect("/ws") as ws:
        _until(ws, "ready")
        ws.send_text(json.dumps({"type": "hello", "sessionId": "s", "chatSessionId": "c", "contextPhrases": ["Jinx"]}))
        _until(ws, "session_ready")
        ws.send_text(json.dumps({"type": "context_phrases", "sessionId": "s", "chatSessionId": "c",
                                 "contextPhrases": []}))
        ws.send_text(json.dumps({"type": "speaker_profile", "embedding": [0.1]}))
        ws.send_text(_finalize("seg-1", 1, 0, "fin"))
        _until(ws, "result_available")
    assert seen == ["hello", "context_phrases"]


def test_the_authority_probe_keeps_the_pages_own_turn_ends() -> None:
    answer = cloud_live_stt.authority()
    assert answer["ok"] is True and answer["eligible"] is False


def test_the_cloud_routes_serve_speech_here_not_through_a_service(monkeypatch) -> None:
    import io
    import wave

    from fastapi import APIRouter

    from app.platform.voice import stt_proxy_routes
    from app.providers import openrouter_speech
    from app.runtime import config as runtime_config

    monkeypatch.setattr(runtime_config, "_process_config", None)
    monkeypatch.setenv("OMNIX_PROFILE", "cloud")
    monkeypatch.setattr(stt_proxy_routes, "_call_roster", lambda: None)
    served: list[dict] = []

    async def fake_serve(socket, **options):
        served.append(options)
        await socket.accept()
        await socket.send_text(json.dumps({"type": "ready"}))
        await socket.close()

    monkeypatch.setattr(cloud_live_stt, "serve", fake_serve)
    transcribed: list[tuple[int, str]] = []

    def transcribe_raw(self, audio, sample_rate=16000, language=None, **kwargs):
        transcribed.append((sample_rate, language))
        return {"success": True, "text": "hello", "segments": [], "duration": 0.1}

    monkeypatch.setattr(openrouter_speech.OpenRouterSTTProvider, "transcribe_raw", transcribe_raw)

    app = FastAPI()
    router = APIRouter()
    stt_proxy_routes.register_stt_proxy_routes(router, app.state)
    app.include_router(router)
    client = TestClient(app, base_url="http://localhost")

    with client.websocket_connect("/api/stt/ws/transcribe?language=en") as ws:
        assert json.loads(ws.receive_text()) == {"type": "ready"}
    assert served and served[0]["language"] == "en"

    assert client.get("/api/stt/authorityz").json()["eligible"] is False
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(16000)
        target.writeframes(_pcm(1600))
    response = client.post("/api/stt/transcribe?language=en", files={"file": ("a.wav", buffer.getvalue(), "audio/wav")})
    assert response.status_code == 200 and response.json()["text"] == "hello"
    assert transcribed == [(16000, "en")]


def test_a_slow_transcription_queues_finalizes_and_the_call_keeps_hearing() -> None:
    """More finalized turns than transcriptions at once wait their turn; none is refused, and later turns are still
    taken (review r1: queue-full segments were kept and the socket stopped hearing)."""
    import asyncio

    gate = asyncio.Event()
    running = 0
    most = 0

    async def transcribe(pcm: bytes, language: str) -> str:
        nonlocal running, most
        running += 1
        most = max(most, running)
        await gate.wait()
        running -= 1
        return f"{len(pcm)}"

    async def release_after_queueing(data: dict) -> None:
        if data.get("type") == "context_phrases":
            gate.set()

    client = _app(transcribe, on_control=release_after_queueing)
    turns = cloud_live_stt.MAX_OPEN_SEGMENTS
    with client.websocket_connect("/ws") as ws:
        _until(ws, "ready")
        for index in range(turns):
            ws.send_text(_audio(f"seg-{index}", index, 0, _pcm(320)))
            _until(ws, "audio_buffered")
            ws.send_text(_finalize(f"seg-{index}", index, 320, f"fin-{index}"))
            assert "queuedSegments" in _until(ws, "finalize_queued")
        ws.send_text(json.dumps({"type": "context_phrases", "phrases": []}))
        results = [_until(ws, "result_available") for _ in range(turns)]
        # Every segment was let go: a new turn is heard.
        ws.send_text(_audio("seg-next", turns, 0, _pcm(160)))
        assert _until(ws, "audio_buffered")["segmentId"] == "seg-next"
        ws.send_text(_finalize("seg-next", turns, 160, "fin-next"))
        assert _until(ws, "result_available")["text"] == "320"

    assert sorted(result["segmentId"] for result in results) == sorted(f"seg-{index}" for index in range(turns))
    assert most <= cloud_live_stt.MAX_INFLIGHT


def test_a_failed_frame_lets_its_segment_go_and_a_bad_field_is_refused() -> None:
    async def transcribe(pcm: bytes, language: str) -> str:
        return "ok"

    client = _app(transcribe)
    with client.websocket_connect("/ws") as ws:
        _until(ws, "ready")
        for index in range(cloud_live_stt.MAX_OPEN_SEGMENTS + 2):
            ws.send_text(_audio(f"gap-{index}", index, 0, _pcm(320)))
            _until(ws, "audio_buffered")
            ws.send_text(_audio(f"gap-{index}", index, 9_999, _pcm(320)))  # a gap: the segment fails
            assert _until(ws, "segment_error")["errorCode"] == "audio_frame_gap"
        ws.send_text(json.dumps({"type": "finalize", "segmentId": "x", "sequence": "not a number"}))
        assert _until(ws, "error")["errorCode"] == "malformed_message"
        ws.send_text(_audio("after", 99, 0, _pcm(320)))
        assert _until(ws, "audio_buffered")["segmentId"] == "after"
