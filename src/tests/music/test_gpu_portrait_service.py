"""The live portrait and a song: a load, a render and a new stream wait, and a call's stream keeps songs away."""
from __future__ import annotations

import hashlib
import secrets
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.runtime.gpu_lock import FileLock, lock_path
from app.security.service_token import service_headers
from services.portrait import portrait_server

IMAGE = b"image"


class Runtime:
    resample = staticmethod(lambda pcm, *_: pcm)

    def prepare(self, key, _payload):
        self.key = key
        return SimpleNamespace(key=key)

    def portrait(self, key):
        return SimpleNamespace(key=key)

    def rendered_idle_level(self, _portrait):
        return None

    def idle_frames(self, _portrait, _level):
        return [b"f"]

    blink_frames = idle_frames


@pytest.fixture
def song(tmp_path, monkeypatch):
    monkeypatch.setenv("OMNIX_GPU_LOCK_DIR", str(tmp_path))
    monkeypatch.setenv("OMNIX_SERVICE_TOKEN", secrets.token_urlsafe(32))
    lock = FileLock(lock_path())
    yield lock
    lock.release()


@pytest.fixture
def client(song):
    loads: list[str] = []

    def load(engine):
        loads.append(engine)
        return Runtime()

    app = portrait_server.create_app(load=load, installed=lambda _e: (True, ""), resources=lambda _e: (True, ""),
                                     preload=False)
    app.state.loads = loads
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
                    headers={"X-Omnix-Client": "test", **service_headers()}) as client:
        yield client


def prepare(client):
    return client.post("/portrait/prepare", data={"tenant": "t", "image_sha256": hashlib.sha256(IMAGE).hexdigest()},
                       files={"file": ("p.png", IMAGE)}).json()


def ready(client):
    prepare(client)
    for _ in range(200):
        if client.get("/health").json()["status"] == "ready":
            return
        time.sleep(0.01)
    raise AssertionError("not loaded")


def test_nothing_loads_while_a_song_has_the_card_and_it_loads_after(client, song) -> None:
    assert song.acquire(alone=True)
    assert prepare(client)["code"] == "music_has_gpu"
    assert client.app.state.loads == []
    health = client.get("/health").json()
    assert health["status"] == "song" and health["lock"]["path"] and health["gpu_gb"] == 0.0
    song.release()
    ready(client)
    assert prepare(client)["ok"] is True


def test_a_loaded_portrait_renders_nothing_under_a_song(client, song) -> None:
    ready(client)
    assert song.acquire(alone=True)
    assert prepare(client)["code"] == "music_has_gpu"
    assert client.post("/portrait/idle", data={"latent_key": "k"}).json()["code"] == "music_has_gpu"
    preview = client.post("/portrait/preview", data={"latent_key": "k", "sample_rate": 16000},
                          files={"file": ("a.pcm", b"\0\0" * 160)}).json()
    assert preview["code"] == "music_has_gpu"
    with client.websocket_connect("/portrait/stream", headers={"Host": "127.0.0.1"}) as stream:
        stream.send_json({"type": "open", "call_key": "c", "principal": "p", "session": "s", "latent_key": "k"})
        assert stream.receive_json()["code"] == "music_has_gpu"
