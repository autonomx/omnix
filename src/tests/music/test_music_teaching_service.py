"""Learning a style on the music service, with the fake engine: its own kind of turn, stopping, and wearing it."""
from __future__ import annotations

import json
import os
import secrets
import time
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.platform.music.contracts import SAMPLE_RATE, LearnedSong, TeachingRun
from app.platform.music.engine_client import MusicServiceEngine
from app.platform.music.fake_engine import tones
from app.platform.music.audio import write
from services.music.host import Engine, MusicHost, NotReady
from services.music.music_server import create_app
from services.music.needs import NOTHING, Needs
from services.music.runs import KEEP_SECONDS, RunStore
from services.music.styles import NotAStyle, StyleShelf, pack
from tests.music.test_music_service import Child, Wire, new_host, song, until

__all__ = ["new_host"]
LEARNS = Engine("fake", NOTHING, teaching=NOTHING)


def lesson(key: str = "style:1", songs: int = 2, **values: object) -> TeachingRun:
    learned = LearnedSong(caption="slow folk", lyrics="[Verse]\nA line", length_samples=SAMPLE_RATE)
    return TeachingRun.model_validate({"key": key, "songs": [learned] * songs, "rounds": 3, **values})


def ready_to_teach(host: MusicHost, turn: int = 1, *, voice_parked: bool | None = None) -> None:
    assert host.take(turn, voice_parked)["ok"]
    until(lambda: host.state == "holding")
    assert host.load(turn, 1.0, teaching=True)["teaching"]


def with_songs(host: MusicHost, run: TeachingRun) -> TeachingRun:
    for number in range(1, len(run.songs) + 1):
        host.runs.put_song(run.key, number, b"sound")
    return run


def test_a_turn_for_learning_loads_nothing_and_leaves_the_card_for_the_next_song(
        new_host: Callable[..., MusicHost]) -> None:
    host = new_host(engine=LEARNS, process=Child)
    ready_to_teach(host)
    assert host.state == "ready" and not Child.made, "no engine is loaded for it"
    with pytest.raises(NotReady):
        host.teach(1, lesson())
    assert host.teach(1, with_songs(host, lesson())).state == "running"
    child = Child.made[-1]
    assert child.commands[0]["do"] == "teach" and len(child.commands[0]["songs"]) == 2
    child.say("done", result={"engine": {"id": "fake"}})
    until(lambda: host.state == "holding")
    assert child.ended and host.status("style:1").state == "done" and not host.report()["teaching"]
    assert host.load(1, 1.0)["state"] == "loading", "a song can follow in the same turn"


def test_a_style_whose_process_cant_start_counts_as_a_failed_load(new_host: Callable[..., MusicHost]) -> None:
    def broken(*_: object) -> Child:
        raise OSError("no such program")

    host = new_host(engine=LEARNS, process=broken)
    ready_to_teach(host)
    with pytest.raises(NotReady, match="can't be started"):
        host.teach(1, with_songs(host, lesson()))
    assert host.report()["failed_loads"] == 1 and host.status("style:1").state == "missing"


def test_a_turn_for_the_other_kind_of_work_is_loaded_anew(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(engine=LEARNS, process=Child)
    ready_to_teach(host)
    with pytest.raises(NotReady):
        host.start(1, song())
    assert host.state == "holding"
    assert host.load(1, 1.0)["ok"]
    Child.made[-1].say("loaded")
    with pytest.raises(NotReady):
        host.teach(1, with_songs(host, lesson()))
    until(lambda: host.state == "holding")
    assert Child.made[-1].ended


@pytest.mark.parametrize("when", ["after_take", "now"])
def test_learning_leaves_at_once_for_whoever_asks(new_host: Callable[..., MusicHost], when: str) -> None:
    host = new_host(engine=LEARNS, process=Child)
    ready_to_teach(host, voice_parked=True)
    host.teach(1, with_songs(host, lesson()))
    left = host.leave(when, "voice")  # type: ignore[arg-type]
    assert left["gone"] and host.state == "restoring" and Child.made[-1].ended
    assert host.status("style:1").state == "ended", "it goes on another time"


def test_learning_has_its_own_need_of_memory(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(engine=Engine("fake", NOTHING, teaching=Needs(gpu_load=99.0)), process=Child)
    assert host.take(1)["ok"]
    until(lambda: host.state == "holding")
    refused = host.load(1, 1.0, teaching=True)
    assert not refused["ok"] and refused["code"] == "memory"
    assert "Learning a style" in host.room(1.0, teaching=True)["message"] or not host.room(1.0, teaching=True)["now"]
    unmeasured = new_host(engine=Engine("fake", NOTHING), process=Child)
    assert not unmeasured.room(1.0, teaching=True)["parked"]


def test_a_style_is_learnt_goes_on_after_a_stop_and_is_worn(
        new_host: Callable[..., MusicHost], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OMNIX_SERVICE_TOKEN", secrets.token_urlsafe(32))
    host = new_host(engine=Engine("fake", NOTHING, {"make_seconds": 3}, teaching=NOTHING))
    client = TestClient(create_app(host), base_url="http://127.0.0.1")
    engine = MusicServiceEngine("http://127.0.0.1", Wire(client))
    sound = tmp_path / "song.flac"
    write(sound, tones(SAMPLE_RATE, 1))
    ready_to_teach(host)
    run = lesson(rounds=30)
    assert engine.teach(run, [sound, sound], turn=1).state == "running"
    until(lambda: engine.run(run.key).progress > 0.2, 60)
    host.leave("now", "call")
    assert engine.run(run.key).state == "ended"
    host._not_before = 0.0
    ready_to_teach(host, 2)
    engine.teach(run, [sound, sound], turn=2)
    until(lambda: engine.run(run.key).state == "done", 60)
    result = engine.run(run.key).result
    assert result is not None and int(str(result.engine["went_on_after"])) > 3
    style = tmp_path / "style.zip"
    engine.fetch_style(run.key, style)
    engine.collected(run.key)
    assert not host.runs.learning(run.key).exists()

    host.engine.options["make_seconds"] = 0
    until(lambda: host.state == "holding")
    host.load(2, 1.0)
    until(lambda: host.state == "ready", 60)
    wears = song("request:2", trained_style="style-1")
    with pytest.raises(NotReady):
        host.start(2, wears)
    assert not engine.has_style("style-1")
    engine.send_style("style-1", style)
    assert engine.has_style("style-1")
    engine.start(wears, None, turn=2)
    until(lambda: engine.run("request:2").state == "done")
    worn = engine.run("request:2").result
    assert worn is not None and worn.engine["wore"] == 30
    engine.forget_style("style-1")
    assert not engine.has_style("style-1")


def test_only_a_styles_two_files_are_taken(tmp_path: Path) -> None:
    shelf = StyleShelf(tmp_path / "styles")
    odd = tmp_path / "odd.zip"
    with zipfile.ZipFile(odd, "w") as archive:
        archive.writestr("adapter_config.json", "{}")
        archive.writestr("../adapter_model.safetensors", b"x")
    for style in (odd, Path(__file__)):
        with pytest.raises(NotAStyle):
            shelf.put("mine", style)
    with pytest.raises(NotAStyle):
        shelf.has("../mine")
    assert not list(shelf.folder.iterdir())
    made = tmp_path / "made"
    made.mkdir()
    (made / "adapter_config.json").write_text(json.dumps({}))
    (made / "adapter_model.safetensors").write_bytes(b"x")
    pack(made, tmp_path / "style.zip")
    shelf.put("mine", tmp_path / "style.zip")
    assert shelf.has("mine") and [path.name for path in shelf.folder.iterdir()] == ["mine"]
    month = time.time() + 31 * 24 * 3600
    assert shelf.sweep(month) == 1 and not shelf.has("mine")


def test_what_was_learnt_is_kept_longer_than_a_take(tmp_path: Path) -> None:
    runs = RunStore(tmp_path / "runs")
    runs.put_song("style:1", 1, b"x")
    runs.put_source("take:1", b"x")
    assert runs.sweep(time.time() + 2 * KEEP_SECONDS) == 1 and runs.songs("style:1").is_dir()
    assert runs.sweep(time.time() + 8 * KEEP_SECONDS) == 1 and not os.listdir(runs.folder)
