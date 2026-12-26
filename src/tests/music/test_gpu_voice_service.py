"""The voice engine and a song: parked only when nobody listens, back at once for a call, after the take for others."""
from __future__ import annotations

import secrets
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.runtime.gpu_lock import FileLock, GpuTaken, lock_path, lock_report
from app.security.service_token import service_headers
from services.tts import tts_gpu, tts_server
from services.tts.tts_gpu import SongDidntLeave, VoiceOnCard

NAME = "faster-qwen3-tts"


class Engine:
    started = 0

    def __init__(self) -> None:
        self.stopped = False

    def start(self) -> dict[str, Any]:
        type(self).started += 1
        return {"running": True}

    def stop(self) -> None:
        self.stopped = True

    def get_speakers(self) -> list[dict[str, str]]:
        return [{"id": "ada"}]

    def generate_audio(self, **_kwargs):
        return {"success": True, "audio": np.zeros(240, dtype="float32"), "sample_rate": 24_000}

    def warm_voice(self, *_args, **_kwargs) -> None:
        return None


@pytest.fixture
def song(tmp_path, monkeypatch):
    monkeypatch.setenv("OMNIX_GPU_LOCK_DIR", str(tmp_path))
    monkeypatch.setenv("OMNIX_SERVICE_TOKEN", secrets.token_urlsafe(32))
    lock = FileLock(lock_path())
    yield lock
    lock.release()


@pytest.fixture
def asked(monkeypatch, song):
    """What music was asked, and what it answers."""
    calls: list[str] = []
    answers: dict[str, Any] = {"now": {"kept": True}, "after_take": {"after_take": True}}

    def ask(when, _by, *, timeout=10.0):
        calls.append(when)
        return answers[when]

    monkeypatch.setattr(tts_gpu, "ask_music_to_leave", ask)
    return calls, answers


@pytest.fixture
def clock():
    return [1000.0]


@pytest.fixture
def engine(monkeypatch, asked, clock):
    Engine.started = 0
    first = Engine()
    monkeypatch.setattr(tts_server, "_TTS_PROVIDER", first)
    monkeypatch.setattr(tts_server, "_TTS_PROVIDER_NAME", NAME)
    monkeypatch.setattr(tts_server, "_TTS_PROVIDER_ERROR", "")
    monkeypatch.setattr(tts_server, "_TTS_MODEL_OWNER_GUARD", None)
    monkeypatch.setattr(tts_server, "_claim_tts_model_owner", lambda: None)
    monkeypatch.setattr(tts_server, "_load_provider", lambda _name: Engine())
    monkeypatch.setattr(tts_server, "_IN_FLIGHT_COUNT", 0)
    monkeypatch.setattr(tts_server, "_SWAP", {"fence": None, "engine": "", "restore": "", "interrupted": False})
    monkeypatch.setattr(tts_server, "_ON_CARD", VoiceOnCard(clock=lambda: clock[0], fits=lambda _e: False))
    return first


@pytest.fixture
def client(engine):
    client = TestClient(tts_server.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
                        headers={"X-Omnix-Client": "test", **service_headers()})
    yield client
    client.close()


def park(client, *, quiet: float = 180.0) -> dict[str, Any]:
    response = client.post("/api/tts/engine/park", json={"fence_token": 7, "quiet_seconds": quiet})
    assert response.status_code == 200
    return response.json()


def test_the_engine_is_parked_only_for_a_song_and_only_when_nobody_listens(client, engine, song, clock):
    assert park(client)["code"] == "no_song"
    assert song.acquire(alone=True)
    tts_server._ON_CARD.asked("reply")
    clock[0] += 60
    assert park(client)["code"] == "speaking"
    clock[0] += 121
    tts_server._begin_generation()  # a job's render, which nobody listens to
    assert park(client)["code"] == "speaking"
    tts_server._end_generation()
    assert park(client)["ok"] is True
    assert engine.stopped

    health = client.get("/health").json()
    assert (health["ok"], health["status"], health["model_loaded"], health["turn"]) == (True, "parked", False, 7)
    assert health["lock"] == lock_report()
    assert client.get("/api/tts/speakers").json()["speakers"] == [{"id": "ada"}]


def test_make_it_now_still_leaves_a_request_that_was_just_let_through(client, song, clock):
    assert song.acquire(alone=True)
    tts_server._ensure_provider("", purpose="call")
    assert park(client, quiet=0)["code"] == "speaking"
    clock[0] += 11
    assert park(client, quiet=0)["ok"] is True


@pytest.mark.parametrize("purpose", ["reply", "job"])
def test_a_reply_and_a_job_wait_for_the_take(client, song, asked, purpose):
    assert song.acquire(alone=True)
    park(client)
    for path, body in (("generate_audio", {"text": "Hello"}), ("live-call/stream", {"text": "Hello"}),
                       ("generation_parameters", {})):
        response = client.post(f"/api/tts/{path}", json={**body, "purpose": purpose, "provider": NAME})
        assert response.status_code == 423, path
        assert "music_has_gpu" in response.text
    assert asked[0] == ["after_take"] * 3
    assert Engine.started == 0

    song.release()  # music has gone, and nobody restored the voice: the next request does
    assert client.post("/api/tts/generation_parameters", json={"purpose": purpose}).status_code != 423
    assert Engine.started == 1
    assert not tts_server._ON_CARD.parked


def test_a_call_gets_its_voice_back_under_the_lock_that_music_keeps(client, song, asked):
    assert song.acquire(alone=True)
    park(client)
    response = client.post("/api/tts/live-call/warm-voice", json={"speaker": "ada", "purpose": "reply"})
    assert response.json() == {"status": "parked"}
    client.post("/api/tts/live-call/warm-voice", json={"speaker": "ada"})  # not said: a call
    assert asked[0] == ["after_take", "now"]
    assert Engine.started == 1
    assert client.get("/health").json()["parked"] is False


def test_a_load_that_music_doesnt_make_room_for_is_refused_and_tried_again(client, song, asked, monkeypatch):
    monkeypatch.setattr(tts_gpu, "LOCK_WAIT_SECONDS", 0.05)
    assert song.acquire(alone=True)
    park(client)
    asked[1]["now"] = None
    body = {"fence_token": 7, "provider": NAME}
    assert client.post("/api/tts/engine/restore", json=body).status_code == 503
    assert tts_server._ON_CARD.parked
    assert "SongDidntLeave" in tts_server._TTS_PROVIDER_ERROR
    with pytest.raises(SongDidntLeave), tts_server._ON_CARD.loading(NAME):
        pass
    asked[1]["now"] = {"kept": True}
    assert client.post("/api/tts/engine/restore", json=body).status_code == 200
    assert not tts_server._ON_CARD.parked


def test_a_load_holds_the_lock_beside_everybody_but_music(song):
    with VoiceOnCard().loading(NAME):
        assert not song.acquire(alone=True)
    assert song.acquire(alone=True)


def test_the_gateway_says_what_the_speech_is_for_and_hears_of_the_song(monkeypatch, song):
    from app.providers.qwen_http_gateway import QwenHttpGatewayProvider
    from app.providers.speech_purpose import speech_purpose
    from app.providers.tts_priority import generation_class

    sent: list[str] = []

    class Http:
        def post(self, _url, *, json, **_kwargs):
            sent.append(json["purpose"])
            return type("Response", (), {"status_code": 423, "headers": {}})()

    provider = QwenHttpGatewayProvider("http://127.0.0.1:1")
    monkeypatch.setattr(provider, "http", Http())
    with pytest.raises(GpuTaken):
        provider.generate_audio("Hello")
    with generation_class("offline"), pytest.raises(GpuTaken):
        provider.resolve_generation_parameters({})
    with speech_purpose("reply"), pytest.raises(GpuTaken):
        provider.generate_audio("Hello")
    assert sent == ["call", "job", "reply"]
