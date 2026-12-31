"""Changing a song's singer on the music service (plan, section 16): its own process, beside everybody but a song."""
from __future__ import annotations

import math
import secrets
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.gpu.lock import FileLock, lock_path, music_has_gpu
from app.platform.music import audio
from app.platform.music.contracts import SAMPLE_RATE, EngineRefused, EngineUnavailable
from app.platform.music.engine_client import MusicServiceEngine
from app.platform.music.fake_engine import tones
from app.platform.music.layers import replaced
from app.platform.music.splice import to_float
from services.music import runs, singer, singer_model, singers
from services.music.engine_files import SINGER, singer_options
from services.music.music_server import create_app
from services.music.needs import Free, needs_of
from services.music.runs import RunStore
from services.music.singers import SingerDesk
from tests.music.test_music_service import Child, Wire, new_host, until
from tests.support.waiting import wait_until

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
    told = here.report()
    assert (told["installed"], told["missing"], told["waits_for"]) == (False, "Install it in Models.", "")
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


def test_the_card_stays_taken_while_the_process_is_still_there(desk: Callable[..., SingerDesk],
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(singers, "_AGAIN_SECONDS", 0.05)
    here, gone = desk(), [False]
    here.sing(sent(here), "auto")
    child = Child.made[-1]
    monkeypatch.setattr(child, "end", lambda: gone[0])
    child.say("done", result={"engine": {}})
    assert here.runs.status("a:1").state == "done" and not card_is_free()
    assert here.report()["waits_for"] == singers.STUCK == here.sing(sent(here, "b:1"), "auto")["message"]
    assert here.want(True)["message"] == singers.STUCK and len(Child.made) == 1
    gone[0] = True
    until(card_is_free)
    assert here.report()["waits_for"] == "" and here.sing("b:1", "auto")["ok"]


def test_the_song_engine_is_asked_to_leave_when_the_desk_is_free(desk: Callable[..., SingerDesk]) -> None:
    told: list[dict[str, Any]] = []

    def leave() -> None:
        # The other engine's side, which asks the desk something while it answers.
        other = threading.Thread(target=lambda: told.append(here.report()))
        other.start()
        other.join(timeout=5.0)

    here = desk(leave=leave)
    lock = FileLock(lock_path())
    assert lock.acquire(alone=True)
    try:
        assert here.sing(sent(here), "auto")["code"] == "music_has_gpu"
        assert len(told) == 1
    finally:
        lock.release()


def test_a_run_whose_record_cannot_be_written_has_ended_all_the_same(desk: Callable[..., SingerDesk],
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    here = desk()
    here.sing(sent(here), "auto")

    def full(*_: Any) -> None:
        raise OSError("no space left")

    with monkeypatch.context() as patched:
        patched.setattr(runs.os, "replace", full)
        Child.made[-1].say("done", result={"engine": {}})
        assert here.runs.status("a:1").state == "done" and card_is_free()
    here.sing(sent(here, "b:1"), "auto")
    here.cancel("b:1")
    assert here.runs.status("b:1").state == "ended" and RunStore(here.runs.folder).status("a:1").state == "ended"


def test_a_singer_that_was_loaded_stays_for_the_songs_that_follow(desk: Callable[..., SingerDesk]) -> None:
    here = desk()
    assert here.want(True)["ok"] and not card_is_free()
    child = Child.made[-1]
    assert [each["do"] for each in child.commands] == ["load"]
    assert here.sing(sent(here), "auto")["message"] == singers.LOADING == here.report()["waits_for"]
    child.say("loaded")
    told = here.report(Free(0.0, 0.0, 0.0))
    assert (told["wanted"], told["loaded"], told["waits_for"]) == (True, True, ""), "it has its memory already"
    assert card_is_free(), "between songs it holds no lock"
    for key in ("a:1", "b:1"):
        assert here.sing(sent(here, key), "auto")["ok"] and not card_is_free()
        child.say("done", result={"engine": {}})
        assert here.runs.status(key).state == "done" and card_is_free()
    assert len(Child.made) == 1 and not child.ended
    here.sing(sent(here, "c:1"), "auto")
    assert here.want(False)["ok"] and not child.ended, "the song it sings is finished"
    child.say("done", result={"engine": {}})
    assert here.runs.status("c:1").state == "done" and child.ended and not here.report()["loaded"]


def test_loading_while_a_song_is_sung_keeps_that_process(desk: Callable[..., SingerDesk]) -> None:
    here = desk()
    here.sing(sent(here), "auto")
    assert here.want(True)["ok"] and not here.loaded
    child = Child.made[-1]
    child.say("done", result={"engine": {}})
    assert [each["do"] for each in child.commands] == ["sing", "load"]
    child.say("loaded")
    assert here.loaded and len(Child.made) == 1 and card_is_free()
    here.sing(sent(here, "b:1"), "auto")
    here.cancel("b:1")
    assert child.ended and Child.made[-1].commands[0]["do"] == "load", "a stopped song ends it, so it is loaded again"
    Child.made[-1].say("failed", code="engine_failed", message="It broke.")
    told = here.report()
    assert (told["wanted"], told["note"]) == (False, "It broke.") and Child.made[-1].ended and card_is_free()
    assert len(Child.made) == 2, "it isn't tried again and again"


def test_the_singer_and_the_music_model_dont_stay_together(desk: Callable[..., SingerDesk]) -> None:
    music: list[bool] = [True]
    here = desk(music_wanted=lambda: music[0])
    assert here.want(True)["message"] == singers.MUSIC_IS_LOADED and not Child.made and not here.wanted
    assert here.sing(sent(here), "auto")["ok"], "one song needs nobody to unload anything"
    Child.made[-1].say("done", result={"engine": {}})
    music[0] = False
    here.want(True)
    Child.made[-1].say("loaded")
    here.make_room()
    assert Child.made[-1].ended and here.report()["note"] == singers.MADE_ROOM and card_is_free()
    here.want(True)
    here.make_room()
    assert Child.made[-1].ended and card_is_free(), "also while it is being loaded"


def test_loading_the_singer_says_why_it_cant_be(desk: Callable[..., SingerDesk]) -> None:
    assert desk(missing=lambda: "Install it.").want(True)["message"] == "Install it."
    short = desk(free=lambda: Free(3.0, 20.0, 40.0))
    assert short.want(True)["message"].startswith("Changing the singer needs ") and not short.wanted
    slow = desk(longest=0.05)
    slow.want(True)
    until(lambda: not slow.wanted)
    assert slow.report()["note"] == singers.LOAD_TOO_LONG and card_is_free()


def test_a_load_that_is_refused_leaves_nothing_waiting(desk: Callable[..., SingerDesk]) -> None:
    here = desk()
    song = FileLock(lock_path())
    assert song.acquire(alone=True)
    try:
        assert here.want(True)["message"] == singers.SONG_IS_MADE and not here.wanted
    finally:
        song.release()

    def broken() -> dict[str, Any]:
        raise ValueError("a settings file that can't be read")

    other = desk(options=broken)
    assert other.want(True)["message"] == singers.CANT_START
    assert not other.wanted and not other.report()["waits_for"] and card_is_free()


def test_over_the_wire_with_a_process_of_its_own(new_host: Callable[..., Any], tmp_path: Path,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    host = new_host(loaded=False)
    refused: list[str] = []
    desk = SingerDesk(host.runs, lambda: None, engine="fake", missing=lambda: refused[0] if refused else "", options=dict,
                      music_wanted=lambda: host.wanted)
    monkeypatch.setenv("OMNIX_SERVICE_TOKEN", secrets.token_urlsafe(32))
    with TestClient(create_app(host, desk), base_url="http://127.0.0.1") as service:
        engine = MusicServiceEngine("http://127.0.0.1", Wire(service))
        song, other = tmp_path / "song.flac", tmp_path / "singer.flac"
        audio.write(song, tones(SAMPLE_RATE, 5))
        audio.write(other, tones(SAMPLE_RATE, 6))
        status = engine.sing("a:1", song, other, shift="auto")
        if status.state == "running":
            status = wait_until(lambda: engine.run("a:1"), lambda now: now.state != "running",
                                timeout=30, interval=0.05)
        assert status.state == "done" and status.result is not None, status.message
        assert status.result.engine["heard"] == other.stat().st_size
        engine.fetch("a:1", tmp_path / "new.flac")
        assert len(audio.read(tmp_path / "new.flac")) == SAMPLE_RATE
        engine.collected("a:1")
        assert not host.runs.source("a:1").exists()
        assert engine.health().singer.installed
        assert engine.load_singer().singer.wanted
        until(lambda: engine.health().singer.loaded)
        assert desk.wanted
        assert engine.load("fake").wanted and not engine.health().singer.wanted, "the music model has the room"
        with pytest.raises(EngineRefused, match="Unload it first"):
            engine.load_singer()
        engine.unload()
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


def test_a_voice_louder_than_a_file_holds_is_turned_down_and_says_so() -> None:
    sound = np.array([[0.5, -1.6], [0.1, 0.8]])
    fits, gain = singer.within(sound)
    assert gain == 1.6 and np.allclose(fits * gain, sound) and np.abs(fits).max() == 1.0
    song, quiet = tones(48_000, 1), tones(48_000, 2, level=0.1)
    louder = to_float(replaced(song, quiet, quiet, 2.0)) - to_float(song)
    assert np.allclose(louder, to_float(quiet), atol=2), "the song gets it back as loud as it was"
    assert singer.within(sound / 2) == (pytest.approx(sound / 2), 1.0)


@pytest.mark.parametrize("seconds", [0.1, 59.98, 60, 61, 150.3])
def test_the_pitch_of_a_long_song_is_read_in_pieces(seconds: float) -> None:
    rate, asked = 16_000, []

    def read(sound: Any) -> Any:
        """A hundred values a second, one for the middle of each: here the sample it stands at."""
        asked.append(len(sound))
        return np.pad(sound, (0, 1), mode="edge")[::160]

    heard = np.arange(int(rate * seconds), dtype=np.float64)
    found = singer_model.in_pieces(read, heard)
    whole = np.pad(heard, (0, 1), mode="edge")[::160][::2]
    assert np.array_equal(found, whole)
    assert max(asked) <= 64 * rate


def test_the_catalog_has_every_part() -> None:
    options = singer_options()
    assert set(options["versions"]) == set(SINGER) and all(len(each) == 40 for each in options["versions"].values())
    assert options["weights"].endswith("model-svc.pt") and options["pitch"].endswith("rmvpe.pt")
