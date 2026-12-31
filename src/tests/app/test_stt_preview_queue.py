"""Previews are decoded beside the live socket's receive loop, so they never hold up the caller's final words."""

from __future__ import annotations

import json
import threading
import uuid
from array import array

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.providers.nemotron_eou_live_websocket import install_nemotron_eou_websocket

QUIET = array("h", [20, -20] * 160).tobytes()
LOUD = array("h", [3000, -3000] * 160).tobytes()
WAIT_SECONDS = 5.0


class _Manager:
    """A recogniser whose previews take until the test lets them go."""

    feed_chunk_samples = 10**9  # never streams

    def __init__(self) -> None:
        self.started: list[int] = []
        self.preview_started = threading.Semaphore(0)
        self.preview_may_finish = threading.Semaphore(0)
        self.fails = False
        self.full_decodes = 0
        self.released: list[str] = []
        self.segment_released = threading.Event()

    def preview(self, pcm: bytes) -> tuple[str, dict]:
        self.started.append(len(pcm))
        self.preview_started.release()
        assert self.preview_may_finish.acquire(timeout=WAIT_SECONDS)
        if self.fails:
            raise RuntimeError("decoder busy")
        return f"preview of {len(pcm)}", {"preview_decode_ms": 1.0}

    def finalize(self, _segment_id: str, _pcm: bytes) -> tuple[str, dict]:
        self.full_decodes += 1
        return "full decode", {}

    def finalize_from_preview(self, _segment_id: str, text: str, _decode_ms: float) -> tuple[str, dict]:
        return text, {}

    def release(self, segment_id: str) -> None:
        self.released.append(segment_id)
        self.segment_released.set()


class _Call:
    def __init__(self, socket, manager: _Manager) -> None:
        self.socket, self.manager = socket, manager
        self.session = f"s-{uuid.uuid4().hex}"
        self.samples = 0
        socket.receive_json()  # ready
        socket.send_json({"type": "hello", "sessionId": self.session})
        assert socket.receive_json()["type"] == "session_ready"

    def audio(self, pcm: bytes) -> None:
        header = json.dumps({"segmentId": "seg", "sequence": 1, "sampleStart": self.samples, "captureStartSample": 0,
                             "primaryStartSample": 0, "sampleRate": 16_000, "sessionId": self.session}).encode()
        self.socket.send_bytes(len(header).to_bytes(4, "little") + header + pcm)
        self.samples += len(pcm) // 2
        assert self.socket.receive_json()["type"] == "audio_buffered"

    def ask(self, kind: str, **more: str) -> None:
        self.socket.send_json({"type": kind, "segmentId": "seg", "sequence": 1, "sessionId": self.session, **more})

    def preview(self, request_id: str) -> None:
        self.ask("preview", previewRequestId=request_id)

    def final(self) -> dict:
        self.ask("final")
        assert self.socket.receive_json()["type"] == "finalize_queued"
        self.manager.preview_may_finish.release()
        result = self.socket.receive_json()
        assert result["type"] == "result_available"
        return result


@pytest.fixture
def manager() -> _Manager:
    return _Manager()


@pytest.fixture
def call(manager: _Manager):
    app = FastAPI()
    install_nemotron_eou_websocket(app, manager)
    with TestClient(app).websocket_connect("/ws/transcribe") as socket:
        yield _Call(socket, manager)


def _start_preview(call: _Call) -> None:
    call.audio(LOUD)
    call.preview("p-1")
    assert call.manager.preview_started.acquire(timeout=WAIT_SECONDS)


def test_audio_is_taken_while_a_preview_is_decoded_and_the_final_skips_the_queued_ones(call, manager) -> None:
    _start_preview(call)
    call.audio(QUIET)  # acknowledged although the preview has not finished
    for request_id in ("p-2", "p-3", "p-4"):
        call.preview(request_id)

    result = call.final()

    assert manager.started == [len(LOUD)]
    assert result["text"] == f"preview of {len(LOUD)}"  # only quiet came after it: its words stand
    assert manager.full_decodes == 0
    assert result["providerMetrics"]["authoritative_preview_reused"] == 1.0


def test_speech_that_came_during_the_preview_is_decoded_in_full(call, manager) -> None:
    _start_preview(call)
    call.audio(LOUD)
    call.audio(QUIET)

    result = call.final()

    assert result["text"] == "full decode"
    assert manager.full_decodes == 1


def test_only_the_newest_waiting_preview_is_decoded_and_with_all_the_audio(call, manager) -> None:
    _start_preview(call)
    call.audio(LOUD)
    call.preview("p-2")
    call.preview("p-3")
    call.audio(QUIET)
    manager.preview_may_finish.release()
    first = call.socket.receive_json()
    assert (first["type"], first["previewRequestId"], first["snapshotEndSample"]) == ("preview_result", "p-1", 320)
    manager.preview_may_finish.release()
    second = call.socket.receive_json()
    assert (second["type"], second["previewRequestId"], second["snapshotEndSample"]) == ("preview_result", "p-3", 960)
    assert manager.started == [len(LOUD), len(LOUD) * 2 + len(QUIET)]


def test_a_preview_that_fails_leaves_the_final_to_the_full_decode(call, manager) -> None:
    manager.fails = True
    _start_preview(call)
    assert call.final()["text"] == "full decode"


def test_hanging_up_during_a_preview_lets_the_segment_go(manager) -> None:
    app = FastAPI()
    install_nemotron_eou_websocket(app, manager)
    with TestClient(app).websocket_connect("/ws/transcribe") as socket:
        _start_preview(_Call(socket, manager))
        manager.preview_may_finish.release()
    assert manager.segment_released.wait(WAIT_SECONDS)
    assert manager.released == ["seg"]
