"""Music's turns on the graphics card, over real PostgreSQL with fake services (plan, section 7)."""
from __future__ import annotations

import os
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from tests.music.conftest import end_waiting_music
from tests.voice.test_voice_studio_phase1_postgres import (  # noqa: F401 - a fixture
    _reset_swap_tables,
    workspace,
)

pytestmark = pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"),
                                reason="requires disposable PostgreSQL test database")

QWEN = "faster-qwen3-tts"
SMALL, LARGE = "ace-step-1.5-turbo", "ace-step-1.5-xl-turbo"
LOCK = "c:/omnix/gpu.lock"


class Voice:
    """The voice service."""

    def __init__(self) -> None:
        self.parked = self.speaking = self.away = False
        self.lock = LOCK
        self.call_ago: float | None = None
        self.reply_ago: float | None = None
        self.refuses_restore = 0
        self.calls: list[str] = []

    def health(self) -> Any:
        from app.platform.voice.swap_controller import ServiceHealth

        if self.away:
            raise httpx.ConnectError("no voice service")
        return ServiceHealth(loaded_engine="" if self.parked else QWEN, swap_fence=None, lock=self.lock,
                             gpu_gb=0.0 if self.parked else 4.0, parked=self.parked, speaking=self.speaking,
                             call_seconds_ago=self.call_ago, reply_seconds_ago=self.reply_ago)

    def park(self, fence: int, quiet_seconds: float) -> dict[str, Any]:
        if self.speaking or (self.reply_ago is not None and self.reply_ago < quiet_seconds):
            return {"ok": False, "code": "speaking"}
        self.calls.append("park")
        self.parked = True
        return {"ok": True}

    def swap(self, engine: str, fence: int, restore: str) -> dict[str, Any]:
        self.calls.append("swap")
        return {"ok": True}

    def restore(self, engine: str, fence: int) -> dict[str, Any]:
        self.calls.append("restore")
        if self.refuses_restore:
            self.refuses_restore -= 1
            raise RuntimeError("out of memory")
        self.parked = False
        return {"ok": True}


class Music:
    """The music service: ``services.music.host`` without its threads."""

    def __init__(self) -> None:
        self.state, self.turn, self.takes, self.leave_asked = "empty", 0, 0, ""
        self.parked = self.away = False
        self.card_free = True
        self.fits = {"now": True, "beside": False, "parked": True, "never": False, "message": "Music needs 13 GB."}
        self.idle = self.next_try = 0.0
        self.installed = True
        self.engine, self.known = SMALL, (SMALL, LARGE)
        self.calls: list[str] = []
        self.teaching = False
        self.failed_loads, self.message = 0, ""
        self.style_fits: dict[str, Any] = {}
        # Whether somebody loaded the model by hand, how long ago, and what the page says about it.
        self.wanted, self.pressed_ago, self.note = False, 1000.0, ""

    def health(self) -> dict[str, Any] | None:
        return None if self.away else {
            "state": self.state, "teaching": self.teaching, "installed": self.installed, "next_try_seconds": self.next_try,
            "leave_asked": self.leave_asked, "takes": self.takes, "state_seconds": self.idle, "lock": {"path": LOCK},
            "failed_loads": self.failed_loads, "message": self.message, "engine": self.engine,
            "wanted": self.wanted, "wanted_seconds": self.pressed_ago if self.wanted else None, "note": self.note,
            "missing": "" if self.installed else f"{self.engine} isn't installed."}

    def use(self, engine: str) -> dict[str, Any] | None:
        if self.away:
            return None
        if engine not in self.known:
            return {"ok": False, "code": "unknown_engine", **(self.health() or {}), "message": "Restart the service."}
        if engine != self.engine and self.state in ("empty", "waiting", "holding", "ready"):
            self.calls.append(f"use {engine}")
            self.state = "holding" if self.state == "ready" else self.state
            self.engine = engine
        return {"ok": True, **(self.health() or {})}

    def waits(self, note: str) -> None:
        self.note = note

    def unload(self, note: str = "") -> None:
        self.wanted, self.note = False, note
        if self.state != "empty":
            self.state = "restoring" if self.parked else "empty"

    def room(self, seconds: float, *, teaching: bool = False, **_others: Any) -> dict[str, Any] | None:
        return None if self.away else {**self.fits, **(self.style_fits if teaching else {})}

    def take(self, turn: int, *, voice_parked: bool | None = None) -> dict[str, Any] | None:
        if self.away:
            return None
        if self.state in ("leaving", "restoring"):
            return {"ok": False, "code": "leaving", "message": "", **(self.health() or {})}
        if self.state == "empty":
            if not self.wanted:
                return {"ok": False, "code": "not_loaded", "message": "", **(self.health() or {})}
            self.state, self.takes, self.leave_asked, self.parked = "waiting", 0, "", False
            self.failed_loads, self.message = 0, ""
        self.turn = turn
        self.parked = self.parked if voice_parked is None else voice_parked
        return {"ok": True, **(self.health() or {})}

    def load(self, turn: int, seconds: float, *, teaching: bool = False) -> dict[str, Any] | None:
        assert self.state == "holding" and turn == self.turn
        self.calls.append("load to teach" if teaching else "load")
        self.state, self.teaching = "loading", teaching
        return {"ok": True}

    def leave(self, when: str, by: str) -> dict[str, Any] | None:
        if self.away:
            return None
        self.calls.append(f"leave {when} {by}")
        if by == "stop button":
            self.wanted = False
        if when == "after_take" and self.state in ("holding", "loading", "making"):
            self.leave_asked = by
            return {"gone": False}
        if self.state != "empty":
            self.state = "restoring" if self.parked else "empty"
        return {"gone": True}

    def give_back(self, turn: int) -> dict[str, Any] | None:
        if self.away:
            return None
        self.calls.append("give_back")
        self.state, self.parked = "empty", False
        return {"ok": True}

    def crash(self) -> None:
        self.state, self.parked, self.leave_asked = "empty", False, ""


class Neighbours:
    def __init__(self) -> None:
        self.found: list[Any] = []
        self.rooms = 0

    def look(self) -> list[Any]:
        return self.found

    def make_room(self) -> None:
        self.rooms += 1


class Desk:
    """The controller with its services, and the jobs of this device."""

    def __init__(self, database: Any, store: Any) -> None:
        self.database, self.jobs = database, store
        self.voice, self.music, self.neighbours = Voice(), Music(), Neighbours()
        self.now, self.engine = 1000.0, SMALL
        self.controller = self.another()

    def another(self) -> Any:
        from app.platform.voice.music_turns import MusicTurns
        from app.platform.voice.swap_controller import SwapController

        controller = SwapController(self.voice, selected_engine=lambda: QWEN, vram_needed_gb=lambda _engine: None,
                                    holder_id=f"controller-{id(object())}")
        controller.music = MusicTurns(controller, self.music, self.neighbours, clock=lambda: self.now,
                                      engine=lambda: self.engine)
        return controller

    def tick(self) -> str:
        if self.music.state == "waiting" and self.music.card_free:
            self.music.state = "holding"
        return str(self.controller.tick())

    @property
    def phase(self) -> str:
        from app.persistence import tts_swap

        return str(tts_swap.swap_state().phase)

    def job(self, kind: str = "voice", type_: str = "tts.synthesize", resource: str = "gpu:tts") -> Any:
        from app.jobs.models import CreateJobRequest, ResourceClass

        return self.jobs.create_job(CreateJobRequest(module=kind, type=type_, resource_class=ResourceClass(resource),
                                                     input_payload={"text": "hi"}, max_attempts=3))

    def song(self, seconds: float = 180.0, *, loaded: bool = True) -> str:
        """A song that waits for its turn, and a model that was loaded by hand for it."""
        from app.persistence import tts_music_turns

        self.music.wanted = self.music.wanted or loaded
        job = self.job("music", "music.generate", "gpu:music")
        tts_music_turns.request_music(job.id, seconds)
        return str(job.id)

    def style(self) -> str:
        from app.persistence import tts_music_turns

        self.music.wanted = True
        job = self.job("music", "music.style", "gpu:music")
        tts_music_turns.request_music(job.id, 60, teaching=True)
        return str(job.id)

    def claim(self, resource: str = "gpu:tts") -> Any:
        from app.persistence.unit_of_work import unit_of_work

        with unit_of_work(self.database) as work:
            record = work.jobs.claim_next(self.jobs.context, worker_id="worker:test", resource_classes=[resource],
                                          lease_seconds=60)
            work.commit()
        return record

    def finish(self, claimed: Any) -> None:
        from app.jobs.models import CompleteJobRequest

        self.jobs.complete_job(claimed["id"], CompleteJobRequest(output_refs=[], worker_id="worker:test",
                                                                 lease_token=claimed["lease_token"]))

    def cancel(self, job_id: str) -> None:
        from app.jobs.models import CancelJobRequest

        self.jobs.request_cancel(job_id, CancelJobRequest(reason="not wanted"))

    def says(self, job_id: str) -> Any:
        from app.persistence import tts_music_turns

        return tts_music_turns.music_requests([job_id])[job_id]

    def sql(self, statement: str) -> None:
        with self.database.transaction() as connection:
            connection.execute(statement)

    def to(self, where: str, *, beside: bool = False) -> None:
        """Bring a turn into this state."""
        self.music.fits["beside"] = beside
        if where == "draining":
            self.held_up = self.job()
            assert self.tick() == "music-draining"
            return
        assert self.tick() == "music-waits-for-card" and self.music.state == "waiting"
        if where == "waiting":
            return
        assert self.tick() == "music-loading" and self.voice.parked is not beside
        if where == "loading":
            return
        self.music.state = where
        if where == "making":
            assert self.tick() == "music-making"
        else:
            assert self.tick() == "music-ready"

    def over(self) -> None:
        """Nothing is left of the turn."""
        assert self.phase == "idle" and self.music.state == "empty" and not self.voice.parked


def _reset(database: Any) -> None:
    _reset_swap_tables(database)
    end_waiting_music(database)
    with database.transaction() as connection:
        connection.execute("DELETE FROM omnix_tts_music_requests")
        connection.execute("""UPDATE omnix_tts_swap_state SET music_ended_at = NULL, music_not_before = NULL,
                                     music_stopped_at = NULL, music_must_park = FALSE""")


@pytest.fixture
def desk(workspace: Any) -> Iterator[Desk]:  # noqa: F811
    database, store = workspace
    _reset(database)
    yield Desk(database, store)
    _reset(database)


# --- A whole turn -----------------------------------------------------------------------------------------------


def test_the_voice_is_parked_for_a_song_and_back_after_it(desk: Desk) -> None:
    from app.persistence import tts_music_turns

    assert desk.tick() == "idle"
    song = desk.song()
    desk.to("making")
    assert desk.phase == "music_parked" and tts_music_turns.voice_held_for_music()
    claimed = desk.claim("gpu:music")
    desk.finish(claimed)
    desk.music.state, desk.music.takes = "ready", 1
    assert desk.tick() == "music-ready" and desk.says(song).status == "done"
    desk.music.idle = 7200
    assert desk.tick() == "music-ready", "a model that was loaded stays until it is unloaded"
    desk.music.unload()
    assert desk.tick() == "music-ended"
    desk.over()
    assert desk.tick() == "idle"
    assert desk.voice.calls == ["park", "restore"] and not tts_music_turns.voice_held_for_music()


def test_beside_the_voice_nothing_is_parked_and_voice_jobs_go_on(desk: Desk) -> None:
    from app.persistence import tts_music_turns

    desk.song()
    chapter = desk.job("audiobook", "audiobook.chapter", "gpu:tts:offline")
    desk.to("making", beside=True)
    assert desk.phase == "music_beside"
    assert not tts_music_turns.voice_held_for_music() and not tts_music_turns.chapters_held_for_music()
    assert desk.tick() == "music-making" and not desk.music.leave_asked and chapter.id
    desk.music.state, desk.music.takes, desk.music.idle = "ready", 1, 50
    assert desk.tick() == "music-ended", "its job doesn't come for its take"
    desk.over()
    assert desk.voice.calls == []


# --- The model is loaded by hand ------------------------------------------------------------------------------------


def test_songs_wait_until_the_model_is_loaded(desk: Desk) -> None:
    song = desk.song(loaded=False)
    for _ in range(3):
        assert desk.tick() == "music-waits:not_loaded"
    says = desk.says(song)
    assert (says.status, says.reason) == ("pending", "not_loaded") and "Load it in the Music Studio" in says.message
    assert desk.music.state == "empty" and desk.voice.calls == [] and desk.phase == "idle"
    desk.music.wanted = True
    assert desk.tick() == "music-waits-for-card"


@pytest.mark.parametrize("beside", [False, True])
def test_a_model_is_loaded_without_a_song_and_stays(desk: Desk, beside: bool) -> None:
    assert desk.tick() == "idle"
    desk.music.wanted = True
    desk.to("ready", beside=beside)
    desk.music.idle = 7200
    assert desk.tick() == "music-ready" and desk.music.calls == ["load"]
    desk.song()
    desk.music.idle = 0
    assert desk.tick() == "music-ready", "the song finds it loaded"
    desk.music.unload()
    assert desk.tick() == "music-ended"
    desk.over()


def test_loading_by_hand_skips_the_quiet_minutes_but_not_what_is_said_after_it(desk: Desk) -> None:
    desk.voice.reply_ago, desk.music.wanted, desk.music.pressed_ago = 20.0, True, 5.0
    assert desk.tick() == "music-waits-for-card"
    desk.voice.reply_ago, desk.music.pressed_ago = 1.0, 6.0
    assert desk.tick() == "music-closed:quiet" and desk.voice.calls == []
    assert desk.tick() == "music-waits:quiet" and "three minutes" in desk.music.note


@pytest.mark.parametrize("beside", [False, True])
def test_a_model_that_had_to_go_for_a_call_isnt_loaded_again_for_nobody(desk: Desk, beside: bool) -> None:
    desk.music.wanted = True
    desk.to("ready", beside=beside)
    desk.voice.call_ago = 1.0
    assert desk.tick() == "music-ended"
    desk.over()
    assert not desk.music.wanted and desk.music.note == "A call began, so the music model was unloaded."
    desk.voice.call_ago = None
    assert desk.tick() == "idle"


def test_a_model_that_had_to_go_for_the_voice_isnt_loaded_again_for_nobody(desk: Desk) -> None:
    desk.music.wanted = True
    desk.to("ready")
    desk.job()
    assert desk.tick() == "music-ended"
    desk.over()
    assert not desk.music.wanted and "graphics card" in desk.music.note


def test_a_model_that_had_to_go_is_loaded_again_for_a_song_that_waits(desk: Desk) -> None:
    song = desk.song()
    desk.to("making")
    desk.voice.call_ago = 1.0
    assert desk.tick() == "music-ended"
    desk.over()
    assert desk.music.wanted and desk.tick() == "music-waits:call"
    desk.voice.call_ago = None
    assert desk.tick() == "music-waits-for-card" and desk.says(song).status == "pending"


def test_a_model_loaded_during_a_call_waits_for_its_end_and_says_so(desk: Desk) -> None:
    desk.music.wanted, desk.voice.call_ago = True, 1.0
    assert desk.tick() == "music-waits:call" and desk.music.note == "Waiting for the call to end."
    desk.voice.call_ago = None
    assert desk.tick() == "music-waits-for-card"


def test_a_model_that_doesnt_fit_says_so_and_has_to_be_loaded_again(desk: Desk) -> None:
    desk.music.wanted = True
    desk.music.fits.update(now=False, parked=False)
    assert desk.tick() == "music-waits-for-memory"
    assert not desk.music.wanted and desk.music.note == "Music needs 13 GB." and desk.voice.calls == []
    assert desk.tick() == "idle"
    desk.music.fits.update(now=True, parked=True)
    desk.music.wanted = True
    assert desk.tick() == "music-waits-for-card", "a second press is tried at once"


def test_a_model_that_fails_to_load_without_a_song_is_given_up(desk: Desk) -> None:
    desk.music.wanted = True
    desk.to("loading")
    desk.music.state, desk.music.failed_loads, desk.music.message = "holding", 1, "A file of the engine is damaged."
    assert desk.tick() == "music-ended"
    desk.over()
    assert not desk.music.wanted and desk.music.note == "A file of the engine is damaged." and desk.tick() == "idle"


def test_unloading_before_the_voice_is_parked_leaves_it_where_it_is(desk: Desk) -> None:
    song = desk.song()
    desk.to("waiting")
    desk.music.unload()
    assert desk.tick() == "music-closed:no_song"
    desk.over()
    assert desk.voice.calls == [] and desk.tick() == "music-waits:not_loaded" and desk.says(song).status == "pending"


def test_a_music_service_that_was_started_again_has_nothing_to_load(desk: Desk) -> None:
    song = desk.song()
    desk.to("making")
    desk.music.crash()
    desk.music.wanted = False
    assert desk.tick() == "music-ended"
    desk.over()
    assert desk.tick() == "music-waits:not_loaded" and desk.says(song).status == "pending"


def test_a_music_service_that_is_off_is_rarely_asked_while_no_song_waits(desk: Desk) -> None:
    asked: list[int] = []
    health, desk.music.away = desk.music.health, True
    desk.music.health = lambda: asked.append(1) or health()  # type: ignore[method-assign,func-returns-value]
    assert [desk.tick(), desk.tick()] == ["idle", "idle"] and len(asked) == 1
    desk.now += 16
    assert desk.tick() == "idle" and len(asked) == 2


def test_another_engine_takes_the_place_of_a_loaded_one_without_a_song(desk: Desk) -> None:
    desk.music.wanted = True
    desk.to("ready")
    desk.engine = LARGE
    assert desk.tick() == "music-other-engine" and desk.music.engine == LARGE
    assert desk.tick() == "music-loading" and desk.voice.calls == ["park"]


# --- Learning a style ---------------------------------------------------------------------------------------------


def test_a_style_is_learnt_when_no_song_waits_and_a_song_goes_first(desk: Desk) -> None:
    from app.persistence import tts_music_turns

    style = desk.style()
    assert [one.teaching for one in tts_music_turns.pending_music_requests()] == [True]
    desk.to("making")
    assert "load to teach" in desk.music.calls and not tts_music_turns.song_waits_behind(style)
    # A song that nobody has begun yet is enough: the style's job sees it and steps aside, and the card is kept.
    song = desk.job("music", "music.generate", "gpu:music").id
    assert tts_music_turns.song_waits_behind(style)
    tts_music_turns.request_music(song, 180)
    assert [one.job_id for one in tts_music_turns.pending_music_requests()] == [song, style]
    desk.music.state, desk.music.calls = "holding", []
    assert desk.tick() == "music-loading" and desk.music.calls == ["load"]
    # After the song the style is next.
    desk.cancel(song)
    desk.music.state, desk.music.calls = "holding", []
    assert desk.says(song).status == "pending"
    assert desk.tick() == "music-loading" and desk.music.calls == ["load to teach"]
    assert desk.says(song).status == "done" and not desk.voice.calls.count("restore")


def test_a_style_doesnt_step_aside_for_a_song_that_doesnt_fit(desk: Desk) -> None:
    from app.persistence import tts_music_turns

    song, style = desk.song(), desk.style()
    desk.music.fits = {"now": False, "beside": False, "parked": False, "never": False, "message": "Too little."}
    desk.music.style_fits = {"now": True, "parked": True}
    assert desk.tick() == "music-waits-for-card"
    assert desk.tick() == "music-loading" and desk.music.calls == ["load to teach"]
    assert not tts_music_turns.song_waits_behind(style) and desk.says(song).status == "pending"
    desk.job("music", "music.generate", "gpu:music")
    assert tts_music_turns.song_waits_behind(style)


# --- What each side sees, state by state --------------------------------------------------------------------------


@pytest.mark.parametrize("by", ["lease", "voice service"])
@pytest.mark.parametrize(("where", "beside"), [
    ("draining", False), ("waiting", False), ("waiting", True), ("loading", False), ("loading", True),
    ("making", False), ("making", True), ("ready", False), ("ready", True)])
def test_a_call_ends_the_turn_in_every_state(desk: Desk, where: str, beside: bool, by: str) -> None:
    from app.persistence import tts_swap

    song = desk.song()
    desk.to(where, beside=beside)
    parked = desk.voice.parked
    if by == "lease":
        tts_swap.acquire_live_session("live_call", "call", ttl_seconds=30)
    else:
        desk.voice.call_ago = 1.0
    desk.tick()
    desk.over()
    assert desk.voice.calls == (["park", "restore"] if parked else [])
    # The song goes on waiting, and says for what.
    assert desk.tick() == "music-waits:call" and desk.says(song).message == "Waiting for the call to end."


def test_a_call_before_a_turn_keeps_music_away(desk: Desk) -> None:
    from app.persistence import tts_swap

    desk.song()
    session = tts_swap.acquire_live_session("live_call", "call", ttl_seconds=30)
    assert desk.tick() == "music-waits:call" and desk.music.state == "empty"
    tts_swap.release_live_session(session)
    assert desk.tick() == "music-waits-for-card"


@pytest.mark.parametrize("where", ["draining", "waiting"])
def test_speech_before_the_voice_is_parked_leaves_it_where_it_is(desk: Desk, where: str) -> None:
    song = desk.song()
    desk.to(where)
    desk.voice.reply_ago = 0.5
    assert desk.tick() == "music-closed:quiet"
    desk.over()
    assert desk.voice.calls == [] and desk.tick() == "music-waits:quiet" and desk.says(song).reason == "quiet"
    desk.voice.reply_ago = 181.0
    if where == "draining":
        desk.cancel(desk.held_up.id)
    assert desk.tick() == "music-waits-for-card"


def test_speech_beside_a_song_changes_nothing(desk: Desk) -> None:
    desk.song()
    desk.voice.reply_ago = 1.0
    desk.to("waiting", beside=True)
    assert desk.tick() == "music-loading" and not desk.voice.parked


def test_a_reply_during_a_take_brings_the_voice_back_after_it(desk: Desk) -> None:
    desk.song()
    desk.to("making")
    desk.music.leave("after_take", "reply")  # what the voice service does
    assert desk.tick() == "music-making" and desk.voice.parked
    desk.music.state = "restoring"  # the take is made; music left by itself and keeps the lock
    assert desk.tick() == "music-ended"
    desk.over()


def test_a_reply_while_music_is_idle_brings_the_voice_back_at_once(desk: Desk) -> None:
    desk.song()
    desk.to("ready")
    desk.music.leave("now", "reply")
    assert desk.tick() == "music-ended"
    desk.over()


def test_a_picture_gets_the_card_between_two_takes(desk: Desk) -> None:
    song = desk.song()
    desk.to("making")
    desk.music.leave("after_take", "image")
    desk.music.state = "restoring"
    assert desk.tick() == "music-ended"
    desk.over()
    desk.music.next_try = 25.0
    desk.job("image", "image.generate", "gpu:image")
    assert desk.claim("gpu:image")
    assert desk.tick() == "music-waits:busy"
    assert desk.says(song).message == "Pictures are using the graphics card."


# --- Closing a turn before anything was moved ------------------------------------------------------------------------


@pytest.mark.parametrize("where", ["draining", "waiting"])
def test_a_cancelled_song_closes_the_turn_once_the_model_isnt_wanted(desk: Desk, where: str) -> None:
    song = desk.song()
    desk.to(where)
    desk.cancel(song)
    desk.music.unload()
    assert desk.tick() == "music-closed:no_song"
    desk.over()


@pytest.mark.parametrize("where", ["draining", "waiting"])
def test_a_job_for_another_voice_engine_closes_the_turn(desk: Desk, where: str) -> None:
    from app.persistence import tts_swap

    desk.song()
    desk.to(where)
    design = desk.job()
    tts_swap.request_swap("fish-s2-pro", design.id)
    assert desk.tick() == "music-closed:voice_engine"
    desk.over()


def test_music_that_took_its_sign_down_closes_the_turn(desk: Desk) -> None:
    desk.song()
    desk.music.card_free = False
    desk.to("waiting")
    assert desk.tick() == "music-waits-for-card"
    desk.music.state, desk.music.next_try = "empty", 60.0
    take, desk.music.take = desk.music.take, lambda *_a, **_k: {  # type: ignore[method-assign]
        "ok": False, "code": "away", "message": "Other work is using the graphics card.", "state": "empty"}
    assert desk.tick() == "music-closed:music_away" and desk.phase == "idle"
    desk.music.take = take  # type: ignore[method-assign]
    assert desk.tick() == "music-waits:busy" and desk.voice.calls == []


def test_a_voice_job_at_work_just_before_parking_closes_the_turn(desk: Desk) -> None:
    desk.song()
    desk.to("waiting")
    desk.job()
    running = desk.claim()
    assert desk.tick() == "music-looks-again"  # it may only be on its way back to the queue
    assert desk.tick() == "music-closed:voice_job"
    desk.over()
    assert desk.voice.calls == [] and running


def test_a_voice_job_that_is_only_put_back_closes_nothing(desk: Desk) -> None:
    desk.song()
    desk.to("waiting")
    desk.job()
    running = desk.claim()
    assert desk.tick() == "music-looks-again"
    desk.jobs.defer_job(running["id"], delay_seconds=10, worker_id="worker:test", lease_token=running["lease_token"])
    assert desk.tick() == "music-loading"


# --- Voice jobs and songs ----------------------------------------------------------------------------------------


def test_voice_jobs_finish_before_the_voice_is_parked_and_no_chapter_begins(desk: Desk) -> None:
    from app.persistence import tts_music_turns

    song = desk.song()
    chapter = desk.job("audiobook", "audiobook.chapter", "gpu:tts:offline")
    running = desk.claim("gpu:tts:offline")
    assert running["id"] == chapter.id
    desk.job("audiobook", "audiobook.chapter", "gpu:tts:offline")  # the next chapter
    preview = desk.job("audiobook", "audiobook.preview", "gpu:tts:preview")
    assert desk.tick() == "music-draining" and desk.says(song).reason == "voice_jobs"
    assert tts_music_turns.chapters_held_for_music() and not tts_music_turns.voice_held_for_music()
    made = desk.claim("gpu:tts:preview")  # a preview is made at once
    assert made["id"] == preview.id
    desk.finish(made)
    assert desk.tick() == "music-draining"
    desk.finish(running)
    assert desk.tick() == "music-waits-for-card" and tts_music_turns.voice_held_for_music()


def test_songs_and_chapters_take_turns(desk: Desk) -> None:
    first, second = desk.song(), desk.song()
    desk.to("making")
    assert desk.says(second).reason == "making"
    chapter = desk.job("audiobook", "audiobook.chapter", "gpu:tts:offline")
    desk.sql("UPDATE omnix_jobs SET created_at = clock_timestamp() - INTERVAL '1 hour' WHERE id = '" + chapter.id + "'")
    assert desk.tick() == "music-making" and desk.music.leave_asked == "voice"
    desk.finish(desk.claim("gpu:music"))
    desk.music.state = "restoring"
    assert desk.tick() == "music-ended"
    desk.over()
    waiting = next(song for song in (first, second) if desk.says(song).status == "pending")
    assert desk.tick() == "music-waits:voice_jobs" and desk.says(waiting).reason == "voice_jobs"
    running = desk.claim("gpu:tts:offline")
    assert running["id"] == chapter.id
    assert desk.tick() == "music-draining"  # it has had its go: the next song follows this chapter
    desk.finish(running)
    assert desk.tick() == "music-waits-for-card"


def test_a_voice_job_that_never_starts_holds_a_song_up_for_two_minutes_only(desk: Desk) -> None:
    desk.song()
    chapter = desk.job("audiobook", "audiobook.chapter", "gpu:tts:offline")
    desk.sql("UPDATE omnix_jobs SET created_at = clock_timestamp() - INTERVAL '1 hour' WHERE id = '" + chapter.id + "'")
    desk.sql("UPDATE omnix_tts_swap_state SET music_ended_at = clock_timestamp() - INTERVAL '10 seconds'")
    assert desk.tick() == "music-waits:voice_jobs"
    desk.sql("UPDATE omnix_tts_swap_state SET music_ended_at = clock_timestamp() - INTERVAL '121 seconds'")
    assert desk.tick() == "music-waits-for-card"


def test_a_request_for_another_voice_engine_goes_before_a_song(desk: Desk) -> None:
    from app.persistence import tts_swap

    desk.song()
    tts_swap.request_swap("fish-s2-pro", desk.job().id)
    assert desk.tick() == "swapped:fish-s2-pro" and desk.music.state == "empty"


@pytest.mark.parametrize("beside", [False, True])
def test_a_job_for_another_voice_engine_gets_the_card_after_the_take(desk: Desk, beside: bool) -> None:
    from app.persistence import tts_swap

    desk.song()
    desk.to("making", beside=beside)
    tts_swap.request_swap("fish-s2-pro", desk.job().id)
    assert desk.tick() == "music-making" and desk.music.leave_asked == "voice"
    desk.music.state, desk.music.takes = "ready", 1
    assert desk.tick() == "music-ended"
    assert desk.tick() == "swapped:fish-s2-pro"


# --- Make it now -----------------------------------------------------------------------------------------------


def test_make_it_now_skips_the_quiet_minutes_but_not_what_is_said_after_it(desk: Desk) -> None:
    from app.persistence import tts_music_turns

    first, second = desk.song(), desk.song(seconds=60)
    desk.voice.reply_ago = 20.0
    assert desk.tick() == "music-waits:quiet"
    assert tts_music_turns.make_music_now([second]) == 1
    assert [song.job_id for song in tts_music_turns.pending_music_requests()] == [second, first]
    assert desk.tick() == "music-waits-for-card"
    desk.voice.reply_ago = 0.0
    desk.sql("UPDATE omnix_tts_music_requests SET make_now_at = make_now_at - INTERVAL '5 seconds'"
             " WHERE make_now_at IS NOT NULL")
    assert desk.tick() == "music-closed:quiet" and desk.voice.calls == []


def test_make_it_now_counts_when_it_was_pressed_before_the_job_asked_for_its_turn(desk: Desk) -> None:
    from app.persistence import tts_music_turns

    song = desk.song()
    desk.sql("DELETE FROM omnix_tts_music_requests")
    desk.voice.reply_ago = 20.0
    assert tts_music_turns.make_music_now([song]) == 1
    desk.music.wanted = False
    assert tts_music_turns.pending_music_requests() == [] and desk.tick() == "idle"
    desk.music.wanted = True
    assert tts_music_turns.request_music(song, 60).make_now_seconds is not None
    assert desk.tick() == "music-waits-for-card"


def test_a_stop_also_takes_back_a_press_whose_job_hasnt_asked_yet(desk: Desk) -> None:
    from app.persistence import tts_music_turns

    song = desk.song()
    desk.sql("DELETE FROM omnix_tts_music_requests")
    tts_music_turns.make_music_now([song])
    tts_music_turns.song_was_stopped()
    assert tts_music_turns.request_music(song, 60).make_now_seconds is None


# --- When something goes wrong -------------------------------------------------------------------------------------


def test_too_little_memory_never_moves_the_voice(desk: Desk) -> None:
    song = desk.song()
    desk.music.fits.update(now=False, parked=False)
    for _ in range(3):
        assert desk.tick() == "music-waits-for-memory"
        desk.now += 31
    assert desk.says(song).message == "Music needs 13 GB." and desk.phase == "idle"
    assert desk.voice.calls == [] and desk.neighbours.rooms == 0
    # Meanwhile chapters run, and nobody is put back.
    from app.persistence import tts_music_turns

    assert not tts_music_turns.chapters_held_for_music()
    desk.music.fits.update(now=True, parked=True)
    assert desk.tick() == "music-waits-for-card"


def test_a_song_that_can_never_fit_fails_and_the_next_one_is_made(desk: Desk) -> None:
    long, short = desk.song(480), desk.song(60)
    room = desk.music.room
    desk.music.room = lambda seconds, **others: {  # type: ignore[method-assign]
        **(room(seconds) or {}), "never": seconds > 100, "message": "This card has 8.0 GB."}
    assert desk.tick() == "music-waits-for-card"
    assert (desk.says(long).status, desk.says(long).message) == ("failed", "This card has 8.0 GB.")
    assert desk.says(short).status == "pending"


def test_memory_that_ran_short_after_parking_brings_the_voice_back_and_waits(desk: Desk) -> None:
    song = desk.song()
    desk.to("waiting")
    desk.music.fits["now"] = False
    assert desk.tick() == "music-makes-room" and desk.neighbours.rooms == 1 and desk.voice.parked
    desk.now += 10
    assert desk.tick() == "music-waits-for-memory"
    desk.now += 25
    assert desk.tick() == "music-ended"
    desk.over()
    assert desk.says(song).reason == "memory" and desk.tick() == "music-later"
    desk.sql("UPDATE omnix_tts_swap_state SET music_not_before = clock_timestamp()")
    desk.music.fits["now"] = True
    assert desk.tick() == "music-waits-for-card"


@pytest.mark.parametrize("beside", [False, True])
def test_a_stopped_song_doesnt_take_the_voice_away_again_at_once(desk: Desk, beside: bool) -> None:
    from app.persistence import tts_music_turns

    song = desk.song()
    tts_music_turns.make_music_now([song])
    desk.to("making", beside=beside)
    tts_music_turns.song_was_stopped()
    desk.music.leave("now", "stop button")
    assert desk.tick() == "music-ended"
    desk.over()
    assert desk.tick() == "music-waits:not_loaded" and desk.says(song).make_now_seconds is None
    desk.music.wanted, desk.music.pressed_ago = True, 600.0
    assert desk.tick() == "music-waits:quiet"
    tts_music_turns.make_music_now([song])
    assert desk.tick() == "music-waits-for-card", "pressed after it was stopped"


def test_a_stopped_song_begins_again_once_the_model_is_loaded(desk: Desk) -> None:
    from app.persistence import tts_music_turns

    desk.song()
    desk.to("making")
    tts_music_turns.song_was_stopped()
    desk.music.leave("now", "stop button")
    assert desk.tick() == "music-ended"
    desk.over()
    desk.sql("UPDATE omnix_tts_swap_state SET music_stopped_at = clock_timestamp() - INTERVAL '181 seconds'")
    assert desk.tick() == "music-waits:not_loaded", "nothing loads the model by itself"
    desk.music.wanted = True
    assert desk.tick() == "music-waits-for-card"


def test_a_song_that_didnt_fit_beside_the_voice_after_all_parks_it_next_time(desk: Desk) -> None:
    desk.song()
    desk.to("waiting", beside=True)
    desk.music.fits["now"] = False
    assert desk.tick() == "music-makes-room"
    desk.now += 31
    assert desk.tick() == "music-closed:must_park" and desk.voice.calls == []
    desk.music.fits["now"] = True
    assert desk.tick() == "music-waits-for-card" and desk.phase == "music_parking"


@pytest.mark.parametrize("where", ["loading", "making", "ready"])
def test_after_a_crash_of_the_music_service_the_voice_is_back(desk: Desk, where: str) -> None:
    desk.song()
    desk.to(where)
    desk.music.crash()
    desk.music.away = True
    assert desk.tick() == "music-ended"
    desk.over()
    assert desk.tick() == "music-waits:off"


def test_a_picture_that_came_in_first_gives_way_to_the_voice(desk: Desk) -> None:
    desk.song()
    desk.to("making")
    desk.music.crash()
    desk.voice.refuses_restore = 1
    assert desk.tick() == "music-ended" and desk.neighbours.rooms == 1
    desk.over()


def test_the_voice_is_tried_again_until_it_is_back(desk: Desk) -> None:
    from app.persistence import tts_swap

    desk.song()
    desk.to("ready")
    waits = desk.job()
    tts_swap.request_swap("fish-s2-pro", waits.id)
    desk.music.takes, desk.voice.refuses_restore = 1, 4
    assert desk.tick() == "music-restore-waiting"
    assert "could not be loaded again" in (tts_swap.swap_request_failure(waits.id) or "")
    assert desk.tick() == "music-restore-waiting" and desk.voice.calls.count("restore") == 2
    desk.now += 31
    assert desk.tick() == "music-restore-waiting"
    desk.now += 31
    assert desk.tick() == "music-ended"
    desk.over()


def test_a_cancelled_take_is_followed_by_the_next_song(desk: Desk) -> None:
    song = desk.song()
    desk.song()
    desk.to("making")
    desk.cancel(song)
    desk.music.state, desk.music.takes = "holding", 1  # its engine is gone, the card is still music's
    assert desk.tick() == "music-loading" and desk.phase == "music_parked"


def test_after_a_cancelled_take_the_voice_goes_before_the_next_song(desk: Desk) -> None:
    song = desk.song()
    desk.song()
    desk.to("making")
    desk.cancel(song)
    desk.job()
    desk.music.state, desk.music.takes = "holding", 1
    assert desk.tick() == "music-ended"
    desk.over()


@pytest.mark.parametrize("beside", [False, True])
@pytest.mark.parametrize("state", ["leaving", "holding"])
def test_an_engine_that_cant_be_loaded_gives_the_voice_back_and_fails_its_song_the_second_time(
        desk: Desk, state: str, beside: bool) -> None:
    song = desk.song()
    for times in (1, 2):
        desk.to("loading", beside=beside)
        # ``leaving`` is what a tick sees while the engine that failed is still ending.
        desk.music.state, desk.music.failed_loads, desk.music.message = state, 1, "A file of the engine is damaged."
        assert desk.tick() in ("music-ended", "music-leaving")
        desk.over()
        says = desk.says(song)
        assert (says.status, says.message) == ("failed" if times == 2 else "pending", "A file of the engine is damaged.")
        assert desk.tick() == ("music-later" if times == 1 else "idle")
        desk.sql("UPDATE omnix_tts_swap_state SET music_not_before = clock_timestamp()")


def test_an_engine_that_cant_even_start_fails_its_own_song_and_no_other(desk: Desk) -> None:
    def refused(turn: int, seconds: float, *, teaching: bool = False) -> dict[str, Any]:
        desk.music.failed_loads, desk.music.message = desk.music.failed_loads + 1, "The engine can't be started."
        return {"ok": False, "code": "load_failed", "message": desk.music.message}

    desk.music.load = refused  # type: ignore[method-assign]
    first = desk.song()
    second = desk.song()
    for failed in ((), (first,), (first,), (first, second)):
        desk.to("waiting")
        assert [desk.tick(), desk.tick()] == ["music-makes-room", "music-ended"]
        desk.over()
        assert tuple(song for song in (first, second) if desk.says(song).status == "failed") == failed
        desk.sql("UPDATE omnix_tts_swap_state SET music_not_before = clock_timestamp()")


def test_a_style_whose_process_never_starts_fails_the_second_time(desk: Desk) -> None:
    style = desk.style()
    for says in ("pending", "failed"):
        desk.to("ready")
        desk.music.failed_loads, desk.music.message = 1, "The engine can't be started."
        assert desk.tick() == "music-ended"
        desk.over()
        assert desk.says(style).status == says
        desk.sql("UPDATE omnix_tts_swap_state SET music_not_before = clock_timestamp()")


def test_a_cancelled_take_without_another_song_leaves_the_model_loaded(desk: Desk) -> None:
    song = desk.song()
    desk.to("making")
    desk.cancel(song)
    desk.music.state, desk.music.takes = "holding", 1
    assert desk.tick() == "music-loading"
    desk.music.unload()
    assert desk.tick() == "music-ended"
    desk.over()


def test_a_song_whose_job_was_deleted_starts_no_other(desk: Desk) -> None:
    song = desk.song()
    desk.to("making")
    desk.sql(f"DELETE FROM omnix_jobs WHERE id = '{song}'")
    desk.music.state, desk.music.takes = "holding", 1
    assert desk.tick() == "music-loading"
    desk.music.unload()
    assert desk.tick() == "music-ended"
    desk.over()
    assert desk.says(song).status == "done"


@pytest.mark.parametrize("where", ["draining", "waiting", "loading", "making", "ready"])
def test_a_dead_controller_holds_nobody_and_the_next_one_cleans_up(desk: Desk, where: str) -> None:
    from app.persistence import tts_music_turns

    desk.song()
    desk.to(where)
    dead, desk.controller = desk.controller, desk.another()
    assert desk.tick() == "held-elsewhere"
    desk.sql("UPDATE omnix_tts_swap_state SET lease_expires_at = clock_timestamp() - INTERVAL '1 second'")
    assert not tts_music_turns.voice_held_for_music() and not tts_music_turns.chapters_held_for_music()
    if where == "making":
        assert desk.tick() == "music-finishes-its-take" and desk.voice.parked
        desk.music.state = "ready"
    assert desk.tick() == "music-ended"
    desk.over()
    # The dead one wakes up: its number is old, and it leaves the turn of the other alone.
    assert dead.tick() in ("music-later", "music-waits-for-card", "music-draining", "music-waits:voice_jobs")


@pytest.mark.parametrize("name", ["voice", "image"])
def test_a_service_with_another_lock_or_none_keeps_music_away(desk: Desk, name: str) -> None:
    from app.platform.voice.music_turns import Neighbour

    song = desk.song()
    if name == "voice":
        desk.voice.lock = ""
    else:
        desk.neighbours.found = [Neighbour("image", "d:/other/gpu.lock", 0.0)]
    assert desk.tick() == "music-waits:other_lock" and desk.music.state == "empty"
    assert f"Restart the {name} service" in desk.says(song).message


def test_a_song_needs_no_voice_service(desk: Desk) -> None:
    desk.song()
    desk.voice.away = True
    assert desk.tick() == "music-waits-for-card"
    assert desk.tick() == "music-loading"
    desk.music.state = "making"
    assert desk.tick() == "music-making" and desk.voice.calls == []


def test_an_engine_left_from_a_forgotten_turn_is_ended(desk: Desk) -> None:
    desk.song()
    desk.music.state = "ready"
    assert desk.tick() == "music-cleared" and desk.music.state == "empty"
    assert desk.tick() == "music-waits-for-card"


def test_an_engine_that_isnt_installed_says_so(desk: Desk) -> None:
    song = desk.song()
    desk.music.installed = False
    assert desk.tick() == "music-waits:not_installed" and desk.says(song).reason == "not_installed"
    assert desk.says(song).message == f"{SMALL} isn't installed."
    desk.music.installed, desk.engine = True, "one-of-a-newer-omnix"
    assert desk.tick() == "music-waits:not_installed" and desk.says(song).message == "Restart the service."


# --- Another engine is chosen -------------------------------------------------------------------------------------


def test_another_engine_takes_over_between_two_songs_and_the_card_stays(desk: Desk) -> None:
    desk.song()
    desk.to("making")
    desk.engine = LARGE
    assert desk.tick() == "music-making" and desk.music.engine == SMALL, "the take is finished first"
    desk.finish(desk.claim("gpu:music"))
    desk.song()
    desk.music.state, desk.music.takes = "ready", 1
    assert desk.tick() == "music-other-engine"
    assert desk.music.engine == LARGE and desk.voice.parked
    assert desk.tick() == "music-loading" and desk.music.calls == ["load", f"use {LARGE}", "load"]
    assert desk.voice.calls == ["park"]


def test_a_turn_begins_with_the_engine_that_was_chosen_last(desk: Desk) -> None:
    desk.song()
    desk.engine = LARGE
    desk.to("waiting")
    assert desk.music.engine == LARGE
    desk.engine = SMALL
    desk.tick()
    assert desk.music.engine == SMALL and desk.music.calls[-1] == "load"


def test_without_a_music_service_the_controller_is_as_before(desk: Desk, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.voice.music_turns import music_turns

    monkeypatch.delenv("OMNIX_MUSIC_URL", raising=False)
    assert music_turns(SimpleNamespace()) is None  # type: ignore[arg-type]
    desk.song()
    desk.controller.music = None
    assert desk.tick() == "idle"
