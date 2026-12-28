"""Changing a song's singer on the music service (plan, section 16): its own process, beside everybody but a song."""
from __future__ import annotations

import math
import secrets
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.gpu.lock import FileLock, lock_path, music_has_gpu
from app.platform.music import audio
from app.platform.music.contracts import SAMPLE_RATE, EngineUnavailable
from app.platform.music.engine_client import MusicServiceEngine
from app.platform.music.fake_engine import tones
from services.music import singer, singers
from services.music.engine_files import SINGER, singer_options
from services.music.music_server import create_app
from services.music.needs import Free, needs_of
from services.music.runs import RunStore
from services.music.singers import SingerDesk
from tests.music.test_music_service import Child, Wire, new_host, until

__all__ = ["new_host"]
PLENTY = Free(20.0, 20.0, 40.0)


@pytest.fixture
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., SingerDesk]]:
    monkeypatch.setenv("OMNIX_GPU_LOCK_DIR", str(tmp_path / "gpu"))
    monkeypatch.setattr(singers, "EngineProcess", Child)
    Child.made = []
    made: list[SingerDesk] = []

    def build(leave: Callable[[], object] = lambda: None, **values: Any) -> SingerDesk:
        values = {"free": lambda: PLENTY, "missing": lambda: "", "options": dict, **values}
        made.append(SingerDesk(RunStore(tmp_path / "runs"), leave, **values))
        return made[-1]

    yield build
    for each in made:
        each.close()
    assert not music_has_gpu()


def sent(desk: SingerDesk, key: str = "a:1") -> str:
    desk.runs.put_source(key, b"song")
    desk.runs.put_reference(key, b"singer")
    return key


def card_is_free() -> bool:
    """Whether a song could have the card alone."""
    lock = FileLock(lock_path())
    free = lock.acquire(alone=True)
    lock.release()
    return free


def test_one_process_sings_one_song_and_goes(desk: Callable[..., SingerDesk]) -> None:
    here = desk()
    key = sent(here)
    assert here.sing(key, "octave_down")["run"]["state"] == "running"
    child = Child.made[-1]
    assert child.commands[0]["shift"] == "octave_down" and not card_is_free()
    child.say("progress", stage="singing", progress=0.5)
    assert here.runs.status(key).stage == "singing" and here.runs.status(key).progress == 0.5
    assert here.sing(key, "auto")["run"]["state"] == "running" and len(Child.made) == 1, "asked again, it goes on"
    other = here.sing(sent(here, "b:1"), "auto")
    assert (other["ok"], other["code"]) == (False, "busy")
    assert here.report()["waits_for"] == singers.ANOTHER
    child.say("done", result={"engine": {"semitones": -12}})
    status = here.runs.status(key)
    assert status.state == "done" and status.result is not None and status.result.engine["semitones"] == -12
    assert child.ended and card_is_free()
    assert here.sing("b:1", "auto")["ok"], "the next song has its turn"


def test_a_song_that_is_made_goes_first(desk: Callable[..., SingerDesk]) -> None:
    asked: list[int] = []
    here = desk(leave=lambda: asked.append(1))
    key = sent(here)
    lock = FileLock(lock_path())
    assert lock.acquire(alone=True)
    try:
        answer = here.sing(key, "auto")
    finally:
        lock.release()
    assert answer["code"] == "music_has_gpu" and asked == [1] and not Child.made
    assert here.sing(key, "auto")["ok"]


def test_nothing_begins_without_the_model_the_memory_or_the_sounds(desk: Callable[..., SingerDesk]) -> None:
    here = desk(missing=lambda: "Install it in Models.")
    assert here.sing(sent(here), "auto") == {"ok": False, "code": "not_installed", "message": "Install it in Models."}
    assert here.report() == {"installed": False, "missing": "Install it in Models.", "waits_for": ""}
    short = desk(free=lambda: Free(3.0, 20.0, 40.0))
    answer = short.sing(sent(short), "auto")
    assert answer["code"] == "no_memory" and answer["message"].startswith("Changing the singer needs ")
    assert short.report()["waits_for"] == answer["message"] and desk().report()["waits_for"] == ""
    lock = FileLock(lock_path())
    assert lock.acquire(alone=True)
    try:
        assert short.report()["waits_for"] == "", "the song's model leaves when the card is asked for, and frees its memory"
    finally:
        lock.release()
    assert desk().sing("nothing:1", "auto")["code"] == "no_sound"
    assert not Child.made and card_is_free()
    assert needs_of("singer") is not None


def test_a_failure_a_crash_and_a_cancel_all_give_the_card_back(desk: Callable[..., SingerDesk]) -> None:
    here = desk()
    for key, end, state, code in (
            ("a:1", lambda: Child.made[-1].say("failed", code="singer_too_short", message="Too little."), "failed",
             "singer_too_short"),
            ("b:1", lambda: Child.made[-1].say("exit", code=1), "failed", "singer_stopped"),
            ("c:1", lambda: here.cancel("c:1"), "ended", "")):
        assert here.sing(sent(here, key), "auto")["ok"]
        end()
        status = here.runs.status(key)
        assert (status.state, status.code) == (state, code)
        assert Child.made[-1].ended and card_is_free()
    assert here.sing("c:1", "auto")["run"]["state"] == "running", "what was stopped can begin again"


def test_one_that_never_ends_is_stopped(desk: Callable[..., SingerDesk]) -> None:
    here = desk(longest=0.05)
    key = sent(here)
    here.sing(key, "auto")
    until(lambda: here.runs.status(key).state == "failed")
    assert here.runs.status(key).code == "took_too_long" and card_is_free()


def test_over_the_wire_with_a_process_of_its_own(new_host: Callable[..., Any], tmp_path: Path,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    host = new_host(loaded=False)
    refused: list[str] = []
    desk = SingerDesk(host.runs, lambda: None, engine="fake", missing=lambda: refused[0] if refused else "", options=dict)
    monkeypatch.setenv("OMNIX_SERVICE_TOKEN", secrets.token_urlsafe(32))
    with TestClient(create_app(host, desk), base_url="http://127.0.0.1") as service:
        engine = MusicServiceEngine("http://127.0.0.1", Wire(service))
        song, other = tmp_path / "song.flac", tmp_path / "singer.flac"
        audio.write(song, tones(SAMPLE_RATE, 5))
        audio.write(other, tones(SAMPLE_RATE, 6))
        status = engine.sing("a:1", song, other, shift="auto")
        deadline = time.monotonic() + 30
        while status.state == "running" and time.monotonic() < deadline:
            time.sleep(0.05)
            status = engine.run("a:1")
        assert status.state == "done" and status.result is not None, status.message
        assert status.result.engine["heard"] == other.stat().st_size
        engine.fetch("a:1", tmp_path / "new.flac")
        assert len(audio.read(tmp_path / "new.flac")) == SAMPLE_RATE
        engine.collected("a:1")
        assert not host.runs.source("a:1").exists()
        assert engine.health().singer.installed
        refused.append("Not here.")
        with pytest.raises(EngineUnavailable, match="Not here"):
            engine.sing("b:1", song, other, shift="auto")


def test_the_best_part_and_the_octave() -> None:
    pitch = np.zeros(100 * 50, np.float32)
    pitch[10 * 50:20 * 50], pitch[50 * 50:72 * 50] = 200.0, 220.0
    begin, end = singer.best_stretch(pitch)
    assert end - begin == 25 * 50 and singer.sung_seconds(pitch[begin:end]) == 22.0
    assert singer.best_stretch(pitch[:500]) == (0, 500)
    assert singer.middle(pitch) == 220.0
    assert [singer.octave_for(330, hz) for hz in (330, 260, 165, 700)] == [0, 0, -12, 12]


def test_the_new_vocal_takes_the_place_of_the_old_one() -> None:
    torch = pytest.importorskip("torch")
    pytest.importorskip("torchaudio")
    time_48 = torch.arange(SAMPLE_RATE * 2) / SAMPLE_RATE
    old = (0.4 * torch.sin(2 * math.pi * 300 * time_48) + 0.1 * torch.sin(2 * math.pi * 15_000 * time_48)).repeat(2, 1)
    new = 0.05 * np.sin(2 * np.pi * 150 * np.arange(singer.RATE * 2 - 700) / singer.RATE).astype(np.float32)
    out = singer.finished(new, old)
    assert out.shape == old.shape
    share = torch.fft.rfft(out[0]).abs() * 2 / out.shape[1]
    assert share[300] == pytest.approx(0.4, abs=0.02), "as loud as what it replaces (150 Hz over two seconds)"
    assert share[600] < 0.01, "the old voice is gone"
    assert share[30_000] == pytest.approx(0.1, abs=0.01), "its breath stays"


def test_the_catalog_has_every_part() -> None:
    options = singer_options()
    assert set(options["versions"]) == set(SINGER) and all(len(each) == 40 for each in options["versions"].values())
    assert options["weights"].endswith("model-svc.pt") and options["pitch"].endswith("rmvpe.pt")
