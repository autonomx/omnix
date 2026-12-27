"""The music service on the fake engine: turns, loading, runs, and leaving when others need the card (sections 5, 7)."""
from __future__ import annotations

import dataclasses
import secrets
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.gpu.lock import FileLock, lock_path, music_has_gpu, music_is_next
from app.platform.music.contracts import (
    SAMPLE_RATE,
    EngineNotReady,
    EngineRun,
    EngineUnavailable,
)
from app.platform.music.engine_client import MusicServiceEngine
from app.security.service_token import service_headers
from services.music.engine_process import EngineProcess
from services.music.host import Engine, MusicHost, NotReady, Timing
from services.music.music_server import create_app
from services.music.needs import NOTHING, Free, Needs
from services.music.runs import RunStore

FAST = Timing(sign=0.6, retries=(0.4, 0.8), away=0.4, kept=0.5, controller=60.0, load=20.0, make_base=20.0, begin=0.4,
              memory_back=0.2, tick=0.02)


class Child:
    """The engine's process, played by the test: it says what it is told to."""

    made: list[Child] = []

    def __init__(self, _engine: str, on_event: Callable[..., None]) -> None:
        self.on_event, self.commands, self.ended, self.pid = on_event, [], False, 1
        Child.made.append(self)

    def send(self, command: dict[str, Any]) -> None:
        self.commands.append(command)

    def say(self, event: str, **values: Any) -> None:
        self.on_event(self, {"event": event, **values})

    def end(self) -> bool:
        self.ended = True
        return True


def until(check: Callable[[], Any], seconds: float = 15.0) -> None:
    deadline = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < deadline, "it didn't happen"
        time.sleep(0.01)


@pytest.fixture
def new_host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., MusicHost]]:
    monkeypatch.setenv("OMNIX_GPU_LOCK_DIR", str(tmp_path / "gpu"))
    Child.made = []
    hosts: list[MusicHost] = []

    def build(*, loaded: bool = True, **values: Any) -> MusicHost:
        engine = values.pop("engine", Engine("fake", NOTHING))
        values.setdefault("timing", FAST)
        values.setdefault("free", lambda: Free(20.0, 20.0, 40.0))
        hosts.append(MusicHost(engine, RunStore(tmp_path / "runs"), **values))
        if loaded:
            hosts[-1].want(True)
        return hosts[-1]

    yield build
    for host in hosts:
        host.close()
    assert not music_has_gpu()


def song(key: str = "request:1", **values: Any) -> EngineRun:
    return EngineRun.model_validate({
        "key": key, "operation": "create", "seed": 5, "style": "slow folk", "length_samples": SAMPLE_RATE, **values})


def ready(host: MusicHost, turn: int = 1, *, voice_parked: bool | None = None) -> Child:
    assert host.take(turn, voice_parked)["ok"]
    until(lambda: host.state == "holding")
    assert host.load(turn, 1.0)["ok"]
    Child.made[-1].say("loaded", engine={"id": "fake"})
    assert host.state == "ready"
    return Child.made[-1]


def test_a_turn_takes_the_card_alone_and_gives_it_back(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    child = ready(host)
    assert music_has_gpu() and not music_is_next()
    status = host.start(1, song())
    assert status.state == "running" and host.state == "making"
    child.say("progress", stage="generating", progress=0.5)
    assert host.status("request:1").progress == 0.5
    child.say("done", result={"length_samples": SAMPLE_RATE})
    assert host.status("request:1").state == "done" and host.state == "ready"
    assert host.start(1, song()).state == "done", "the same key is never made twice"
    assert host.give_back(1)["state"] == "empty"
    assert child.ended and not music_has_gpu()


def test_no_turn_begins_before_somebody_loads_the_model(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(loaded=False, process=Child)
    refused = host.take(1)
    assert not refused["ok"] and refused["code"] == "not_loaded" and "Load it in the Music Studio" in refused["message"]
    report = host.report()
    assert (host.state, report["wanted"], report["wanted_seconds"], report["note"]) == ("empty", False, None, "")
    assert host.waits("Waiting for the call to end.")["note"] == "", "nobody waits for it"
    assert host.want(True)["wanted"] and not Child.made and host.state == "empty"
    assert host.waits("Waiting for the call to end.")["note"] == "Waiting for the call to end."
    ready(host)
    assert host.report()["note"] == "" and host.report()["wanted_seconds"] >= 0


def test_unloading_gives_the_memory_back_and_nothing_loads_it_again(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    child = ready(host)
    host.start(1, song())
    assert host.want(False)["state"] == "empty"
    assert child.ended and not music_has_gpu()
    stopped = host.status("request:1")
    assert stopped.state != "running" and "unloaded" in stopped.message
    assert host.take(2)["code"] == "not_loaded"
    host.want(True)
    assert host.take(2)["ok"], "a second press isn't kept waiting"


def test_unloading_keeps_the_card_for_a_parked_voice(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    ready(host, voice_parked=True)
    assert host.want(False, "A call began.")["state"] == "restoring" and music_has_gpu()
    assert host.report()["note"] == "A call began."
    assert host.give_back(1)["state"] == "empty"


def test_the_stop_button_also_unloads_the_model(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    ready(host)
    assert host.leave("now", "stop button")["gone"]
    report = host.report()
    assert not report["wanted"] and "was unloaded" in report["note"]


def test_a_model_that_isnt_installed_cant_be_loaded(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(loaded=False, engine=Engine("fake", NOTHING, missing="It isn't installed."), process=Child)
    refused = host.want(True)
    assert not refused["ok"] and refused["code"] == "not_installed" and not host.wanted


def test_music_waits_for_the_others_then_tries_later(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    other = FileLock(lock_path())
    assert other.acquire(alone=False)
    assert host.take(1)["state"] == "waiting"
    until(music_is_next)
    until(lambda: host.state == "empty")
    assert not music_is_next() and host.report()["next_try_seconds"] > 0
    refused = host.take(2)
    assert not refused["ok"] and refused["code"] == "away"
    other.release()
    until(lambda: host.take(2)["ok"])
    until(lambda: host.state == "holding")


def test_it_steps_in_as_soon_as_the_others_are_done(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    other = FileLock(lock_path())
    assert other.acquire(alone=False)
    host.take(1)
    until(music_is_next)
    other.release()
    until(lambda: host.state == "holding")
    assert not music_is_next()


def test_the_takes_of_a_turn_are_counted_so_that_it_ends_after_eight(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    child = ready(host)
    for number in (1, 2):
        host.start(1, song(f"request:{number}"))
        child.say("done", result={"length_samples": SAMPLE_RATE})
    host.start(1, song("request:1"))
    assert host.report()["takes"] == 2, "asking for a made take again makes none"
    host.give_back(1)
    ready(host, 2)
    assert host.report()["takes"] == 0


def test_room_says_what_would_have_to_go_and_moves_nothing(
        new_host: Callable[..., MusicHost], monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    from services.music import host as host_module

    monkeypatch.setattr(host_module, "gpu_memory", lambda: SimpleNamespace(total_gb=24.0, free_gb=8.0))
    needs = Needs(gpu_load=6.0, songs=((60, 10.0), (240, 16.0), (480, 30.0)), ram=1.0, commit=1.0, beside=("qwen",))
    free = {"gpu": 8.0}
    host = new_host(engine=Engine("fake", needs), process=Child, free=lambda: Free(free["gpu"], 20.0, 40.0))

    def fits(seconds: float, **others: Any) -> tuple[bool, bool, bool, bool]:
        answer = host.room(seconds, **others)
        return answer["now"], answer["beside"], answer["parked"], answer["never"]

    assert fits(60, voice="qwen", voice_gpu=5.0) == (False, False, True, False)
    assert fits(60, voice="qwen", voice_gpu=5.0, idle_gpu=4.0) == (False, True, True, False)
    assert fits(60, voice="other", voice_gpu=5.0, idle_gpu=4.0) == (False, False, True, False), "not a measured pair"
    assert fits(240, voice="qwen", voice_gpu=5.0) == (False, False, False, False)
    assert fits(480, voice="qwen", voice_gpu=5.0)[3] and "this card" in host.room(480)["message"]
    free["gpu"] = 20.0
    assert fits(60, voice="qwen") == (True, True, True, False)
    assert host.state == "empty" and not Child.made
    assert new_host(engine=Engine("fake", None), process=Child).room(60)["message"]


def test_a_newer_turn_wins_and_an_older_controller_is_refused(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    ready(host, 4)
    assert host.take(5)["ok"] and host.state == "ready"
    assert host.take(4)["code"] == "old_turn" and host.give_back(4)["code"] == "old_turn"
    assert host.load(4, 1.0)["code"] == "no_turn"
    with pytest.raises(NotReady):
        host.start(4, song())


def test_a_restored_database_may_count_its_turns_from_lower_down(
        new_host: Callable[..., MusicHost], monkeypatch: pytest.MonkeyPatch) -> None:
    host = new_host(process=Child)
    ready(host, 89)
    host.give_back(89)
    assert host.state == "empty" and host.take(5)["code"] == "old_turn"
    monkeypatch.setattr(host, "_seen", host._seen - host.timing.controller - 1)
    assert host.take(5)["ok"] and host.turn == 5


@pytest.mark.parametrize(("engine", "code"), [
    (Engine("ace-step-1.5-turbo", None), "unmeasured"),
    (Engine("ace-step-1.5-turbo", Needs(gpu_load=19.0)), "memory"),
])
def test_nothing_is_loaded_without_known_and_free_memory(
        new_host: Callable[..., MusicHost], engine: Engine, code: str) -> None:
    host = new_host(engine=engine, process=Child)
    host.take(1)
    until(lambda: host.state == "holding")
    assert host.load(1, 60.0)["code"] == code
    assert not Child.made and host.state == "holding"


def test_an_engine_that_is_not_installed_never_takes_the_card(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(engine=Engine("ace-step-1.5-turbo", NOTHING, missing="Install it in Models."), process=Child)
    assert host.take(1)["code"] == "not_installed" and host.state == "empty"


def test_another_engine_is_used_when_nothing_is_being_made(new_host: Callable[..., MusicHost]) -> None:
    engines = {name: Engine(name, NOTHING) for name in ("fake", "large")}
    host = new_host(engine=engines["fake"], engines=engines.get, process=Child)
    assert host.use("large")["engine"] == "large" and host.use("fake")["engine"] == "fake"
    unknown = host.use("one-nobody-knows")
    assert not unknown["ok"] and unknown["code"] == "unknown_engine" and unknown["engine"] == "fake"
    child = ready(host)
    with pytest.raises(NotReady):
        host.start(1, song(), engine="large")
    host.start(1, song(), engine="fake")
    assert host.use("large")["engine"] == "fake" and not child.ended, "the take is finished first"
    child.say("done", result={"length_samples": SAMPLE_RATE})
    changed = host.use("large")
    assert changed["engine"] == "large" and changed["state"] == "holding" and changed["turn"] == 1
    assert child.ended and music_has_gpu(), "the card is kept for the engine that comes"
    assert host.load(1, 1.0)["ok"] and Child.made[-1] is not child


def test_an_engine_that_was_installed_meanwhile_is_seen(new_host: Callable[..., MusicHost]) -> None:
    found = {"large": Engine("large", NOTHING, missing="Install it in Models.")}
    host = new_host(engine=found["large"], engines=found.get, process=Child)
    assert host.use("large")["missing"] == "Install it in Models."
    found["large"] = Engine("large", NOTHING)
    assert host.use("large")["installed"]


def test_the_engines_to_choose_from_say_what_they_need(new_host: Callable[..., MusicHost]) -> None:
    engines = {"small": Engine("small", Needs(gpu_load=8.0, songs=((60, 9.0), (240, 12.7)))),
               "unmeasured": Engine("unmeasured", None), "gone": Engine("gone", None, missing="Install it in Models.")}
    host = new_host(engine=engines["small"], engines=engines.get, process=Child)
    small, unmeasured, gone = host.known(("small", "unmeasured", "gone", "unknown"))
    assert small["needs_gpu_gb"] == 14.7 and not small["missing"] and small["gpu_free_gb"] == 20.0
    assert "measured" in unmeasured["missing"] and gone["missing"] == "Install it in Models."


def test_music_leaves_when_the_memory_is_gone_before_a_take(new_host: Callable[..., MusicHost]) -> None:
    free = [Free(20.0, 20.0, 40.0)]
    host = new_host(engine=Engine("x", Needs(ram_take=1.0)), process=Child, free=lambda: free[0])
    child = ready(host)
    free[0] = Free(20.0, 2.5, 40.0)
    with pytest.raises(NotReady, match="free memory"):
        host.start(1, song())
    until(lambda: host.state == "empty")
    assert child.ended and host.status("request:1").state == "missing"


def test_leaving_now_stops_the_take_and_stays_away_for_a_moment(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    child = ready(host)
    host.start(1, song())
    answer = host.leave("now", "call")
    assert answer["gone"] and answer["state"] == "empty" and child.ended and not music_has_gpu()
    ended = host.status("request:1")
    assert ended.state == "ended" and "call" in ended.message
    assert host.take(2)["code"] == "away"
    until(lambda: host.take(2)["ok"])


def test_leaving_after_the_take_lets_it_finish_and_starts_no_other(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    child = ready(host)
    host.start(1, song())
    answer = host.leave("after_take", "image")
    assert answer["after_take"] and not answer["gone"] and not child.ended
    child.say("done", result={"length_samples": SAMPLE_RATE})
    until(lambda: host.state == "empty")
    assert child.ended and host.status("request:1").state == "done"


class Slow(Child):
    """An engine's process that ends when the test lets it."""

    lets = True

    def end(self) -> bool:
        time.sleep(0.3)
        self.ended = Slow.lets
        return self.ended


def test_who_asks_while_a_cancelled_take_ends_gets_the_card(new_host: Callable[..., MusicHost]) -> None:
    for when in ("now", "after_take"):
        host = new_host(process=Slow, timing=dataclasses.replace(FAST, begin=60.0, away=60.0))
        ready(host)
        host.start(1, song())
        threading.Thread(target=host.cancel, args=("request:1",)).start()
        until(lambda host=host: host.state == "leaving")
        answer = host.leave(when, "voice")
        assert answer["gone"] is (when == "now") and answer["after_take"] is (when == "after_take")
        until(lambda host=host: host.state == "empty")
        assert not music_has_gpu()


def test_the_card_is_kept_until_the_engines_process_is_really_gone(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Slow)
    Slow.lets = False
    try:
        ready(host)
        answer = host.leave("now", "call")
        assert answer["gone"] is False and answer["reason"] == "stuck" and music_has_gpu()
    finally:
        Slow.lets = True
    until(lambda: host.state == "empty")
    assert not music_has_gpu()


def test_an_engine_that_fails_to_load_is_counted_until_one_is_ready(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(engine=Engine("fake", NOTHING, {"fail_load": True}))
    host.take(1, True)
    until(lambda: host.state == "holding")
    host.load(1, 1.0)
    until(lambda: host.state == "holding", 60)
    report = host.report()
    assert (report["failed_loads"], report["message"]) == (1, "The test engine was told not to load.")
    host.engine.options = {}
    host.load(1, 1.0)
    until(lambda: host.state == "ready", 60)
    assert host.report()["failed_loads"] == 0


def test_an_engine_that_cant_even_start_counts_as_a_failed_load(new_host: Callable[..., MusicHost]) -> None:
    def broken(*_: Any) -> Child:
        raise OSError("no such program")

    host = new_host(process=broken)
    host.take(1)
    until(lambda: host.state == "holding")
    assert host.load(1, 1.0)["code"] == "load_failed" and host.report()["failed_loads"] == 1


def test_a_style_with_an_impossible_name_is_a_bad_request(
        new_host: Callable[..., MusicHost], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OMNIX_SERVICE_TOKEN", secrets.token_urlsafe(32))
    client = TestClient(create_app(new_host(process=Child)), headers=service_headers(), base_url="http://127.0.0.1")
    path = "/styles/not%20a%20style"
    assert [client.request(way, path).status_code for way in ("GET", "PUT", "DELETE")] == [400, 400, 400]


def test_a_long_command_doesnt_wait_for_the_engine_to_read_it() -> None:
    process = EngineProcess("fake", lambda *_: None)
    try:
        process.send({"do": "load", "options": {"load_seconds": 30}})
        began = time.monotonic()
        process.send({"do": "make", "words": "la " * 200_000})
        assert time.monotonic() - began < 2.0
    finally:
        assert process.end()


def test_a_turn_that_never_starts_its_take_leaves_when_asked(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    host.take(1)
    until(lambda: host.state == "holding")
    assert not host.leave("after_take", "image")["gone"]
    until(lambda: host.state == "empty")


def test_the_lock_is_kept_for_a_parked_voice(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    ready(host, voice_parked=True)
    answer = host.leave("now", "call")
    assert answer["gone"] and answer["kept"] and host.state == "restoring" and music_has_gpu()
    assert host.take(2)["code"] == "leaving"
    assert host.give_back(1)["state"] == "empty" and not music_has_gpu()


def test_a_voice_that_never_comes_back_frees_the_card_in_the_end(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child)
    ready(host, voice_parked=True)
    host.leave("now", "call")
    until(lambda: host.state == "empty")
    assert host.reason == "voice_missing"


def test_a_controller_that_went_silent_ends_the_turn(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child, timing=Timing(controller=0.3, tick=0.02, memory_back=0.1))
    child = ready(host)
    until(lambda: host.state == "empty")
    assert child.ended


def test_a_take_that_takes_far_too_long_fails_and_the_card_is_kept(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(process=Child, timing=Timing(make_base=0.2, make_per_second=0.0, tick=0.02, memory_back=0.1))
    child = ready(host)
    host.start(1, song())
    until(lambda: host.state == "holding")
    assert child.ended and host.status("request:1").code == "took_too_long"


# With the real process ------------------------------------------------------------------------------------------


def test_the_real_process_makes_a_take_and_nothing_of_it_stays(new_host: Callable[..., MusicHost]) -> None:
    host = new_host()
    host.take(1)
    until(lambda: host.state == "holding")
    host.load(1, 1.0)
    until(lambda: host.state == "ready", 60)
    host.start(1, song())
    until(lambda: host.state == "ready", 60)
    assert host.status("request:1").state == "done" and host.runs.sound("request:1").stat().st_size > 1000
    host.start(1, song("request:2", style="[test:memory]"))
    until(lambda: host.status("request:2").state == "failed")
    assert host.status("request:2").code == "out_of_memory"
    until(lambda: host.state == "holding")
    host.load(1, 1.0)
    until(lambda: host.state == "ready", 60)
    host.start(1, song("request:3", style="[test:crash]"))
    until(lambda: host.status("request:3").state == "failed")
    assert host.status("request:3").code == "engine_stopped"
    assert host.leave("now", "voice")["gone"]


def test_a_cancelled_take_ends_its_process_and_keeps_the_turn(new_host: Callable[..., MusicHost]) -> None:
    host = new_host(engine=Engine("fake", NOTHING, {"make_seconds": 60}))
    host.take(1)
    until(lambda: host.state == "holding")
    host.load(1, 1.0)
    until(lambda: host.state == "ready", 60)
    host.start(1, song())
    host.cancel("request:1")
    assert host.status("request:1").state == "ended" and host.state == "holding"


class Wire:
    """The app's shared HTTP client, spoken to the service in this process."""

    def __init__(self, client: TestClient) -> None:
        self.client = client

    def request(self, method: str, url: str, *, retry: bool, timeout: float, **options: Any) -> Any:
        return self.client.request(method, url, **options)

    def stream(self, method: str, url: str, *, retry: bool, timeout: float, **options: Any) -> Any:
        return self.client.stream(method, url, **options)


def test_the_workers_engine_speaks_to_the_service(
        new_host: Callable[..., MusicHost], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OMNIX_SERVICE_TOKEN", secrets.token_urlsafe(32))
    host = new_host(loaded=False)
    client = TestClient(create_app(host), base_url="http://127.0.0.1")
    engine = MusicServiceEngine("http://127.0.0.1", Wire(client))
    without = {"X-Omnix-Client": "gateway"}
    assert [one.id for one in engine.engines()] == ["fake"]
    assert client.post("/turn", json={"turn": 1, "take": True}, headers=without).status_code == 401
    health = client.get("/health").json()
    assert health["lock"]["path"] and health["state"] == "empty" and health["memory"]["ram_free"] >= 0
    with pytest.raises(EngineNotReady):
        engine.start(song(), None, turn=1)

    def post(path: str, **body: Any) -> dict[str, Any]:
        return client.post(path, json=body, headers=service_headers()).json()

    assert post("/turn", turn=1, take=True)["code"] == "not_loaded"
    assert engine.load("fake").wanted
    assert post("/turn", turn=1, take=True)["ok"]
    until(lambda: engine.health().state == "holding")
    assert post("/load", turn=1, seconds=2)["ok"]
    until(lambda: engine.health().state == "ready", 60)
    engine.start(song("0193:1"), None, turn=1)
    until(lambda: engine.run("0193:1").state == "done")
    made = tmp_path / "made.flac"
    engine.fetch("0193:1", made)
    engine.start(song("0194:1", operation="redo", working_end=SAMPLE_RATE // 2), made, turn=1)
    until(lambda: engine.run("0194:1").state == "done")
    engine.fetch("0194:1", tmp_path / "again.flac")
    engine.start(song("0195:1", operation="analyze", length_samples=0), made, turn=1)
    until(lambda: engine.run("0195:1").state == "done")
    heard = engine.run("0195:1").result
    assert heard is not None and heard.tempo == 120.0
    like = song("0196:1", sounds_like=True)
    with pytest.raises(EngineNotReady):
        engine.start(like, None, turn=1)
    engine.start(like, None, made, turn=1)
    until(lambda: engine.run("0196:1").state == "done")
    followed = engine.run("0196:1").result
    assert followed is not None and followed.engine["heard"] == made.stat().st_size
    engine.collected("0196:1")
    assert not host.runs.reference("0196:1").exists()
    engine.collected("0193:1")
    with pytest.raises(EngineUnavailable):
        engine.fetch("0193:1", made)
    engine.cancel("0194:1")
    assert engine.run("0194:1").state == "done"
    left = post("/leave", when="now", by="call")
    assert left["ok"] and left["gone"] and engine.health().state == "empty"
    assert not engine.unload().wanted
