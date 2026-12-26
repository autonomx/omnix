"""The graphics card's lock (roadmap section 7): alone for music, together for everybody else, gone with its program."""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.gpu import lock as gpu_lock
from app.gpu.lock import (
    FileLock,
    GpuTaken,
    gpu_together,
    lock_path,
    music_has_gpu,
    music_is_next,
    sign_path,
)


@pytest.fixture(autouse=True)
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("OMNIX_GPU_LOCK_DIR", str(tmp_path / "gpu"))
    return tmp_path / "gpu"


def test_the_others_work_side_by_side_and_music_waits_for_all_of_them() -> None:
    music = FileLock(lock_path())
    with gpu_together(), gpu_together():
        assert not music.acquire(alone=True)
        assert not music_has_gpu()
    assert music.acquire(alone=True)
    assert music_has_gpu()
    with pytest.raises(GpuTaken), gpu_together():
        raise AssertionError("music has the card")
    music.release()
    music.release()
    with gpu_together():
        pass


def test_the_sign_and_the_lock_are_two_things() -> None:
    assert not music_is_next() and not music_has_gpu()
    sign = FileLock(sign_path())
    assert sign.acquire(alone=True)
    assert music_is_next() and not music_has_gpu()
    with gpu_together():
        pass  # a service that is already at work looks only at the lock
    sign.release()
    assert not music_is_next()


def test_a_lock_ends_with_the_program_that_held_it(folder: Path) -> None:
    holder = subprocess.Popen(
        [sys.executable, "-c", (
            "from app.gpu.lock import FileLock, lock_path\n"
            "assert FileLock.acquire(lock := FileLock(lock_path()), alone=True)\n"
            "print('held', flush=True)\ninput()\n")],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=Path(gpu_lock.__file__).parents[2],
        env={**os.environ, "OMNIX_GPU_LOCK_DIR": str(folder)})
    try:
        assert holder.stdout is not None and holder.stdout.readline().strip() == "held"
        assert music_has_gpu()
    finally:
        holder.kill()
        holder.wait()
    assert FileLock(lock_path()).acquire(alone=True, wait_seconds=2)


def test_without_a_music_service_nobody_is_asked_to_leave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OMNIX_MUSIC_URL", raising=False)
    assert gpu_lock.ask_music_to_leave("now", "test") is None
    monkeypatch.setenv("OMNIX_MUSIC_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("OMNIX_MUSIC_ENABLED", "0")
    assert gpu_lock.music_url() == ""
    monkeypatch.setenv("OMNIX_MUSIC_ENABLED", "1")
    assert gpu_lock.ask_music_to_leave("now", "test", timeout=0.5) is None


def test_asking_music_to_leave_needs_nothing_but_the_standard_library(monkeypatch: pytest.MonkeyPatch) -> None:
    """The audio tools' environment has no ``httpx``: every separation failed there while music was loaded."""
    asked: list[tuple[str, str, dict[str, str]]] = []

    class Music(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            asked.append((self.path, self.headers["X-Omnix-Service-Token"], body))
            moved = body["by"] == "moved"
            self.send_response(307 if moved else 200)
            if moved:
                self.send_header("Location", "/elsewhere")
            answer = b'{"ok": true, "gone": true}'
            self.send_header("Content-Length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)

        def log_message(self, format: str, *args: object) -> None:
            pass

    token = secrets.token_urlsafe(48)
    monkeypatch.setenv("OMNIX_SERVICE_TOKEN", token)
    monkeypatch.setenv("OMNIX_MUSIC_ENABLED", "1")
    monkeypatch.setitem(sys.modules, "httpx", None)
    with ThreadingHTTPServer(("127.0.0.1", 0), Music) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        monkeypatch.setenv("OMNIX_MUSIC_URL", f"http://127.0.0.1:{server.server_port}")
        assert gpu_lock.ask_music_to_leave("now", "voice", timeout=5) == {"ok": True, "gone": True}
        # The token follows no redirect.
        assert gpu_lock.ask_music_to_leave("now", "moved", timeout=5) is None
        server.shutdown()
    assert asked == [("/leave", token, {"when": "now", "by": "voice"}), ("/leave", token, {"when": "now", "by": "moved"})]
