"""Chatter on the real database (docs/rpg/design/npc-chatter.md, sections 8, 10 and 11): one at a time, never in the
way of a turn, nothing stale kept, and nothing of the campaign changed."""
from __future__ import annotations

import json
import threading
import time
from contextlib import contextmanager

import pytest

from app.persistence.unit_of_work import unit_of_work
from app.runtime.tenant_context import current_tenant
from tests.rpg.playthrough.campaigns import POSTGRES, Playthrough, new_starter_game
from tests.rpg.playthrough.scripted_model import ScriptedRoleModel, scripted_model_installed
from tests.support.waiting import wait_until

pytestmark = POSTGRES
THINGS = ("ladle", "bucket", "hat", "broom", "spoon", "stool", "apron", "basket", "candle", "bootlace")


def _said(number: int) -> str:
    thing = THINGS[number % len(THINGS)]
    return (f"A: Your {thing}'s bent again.\nB: That {thing} was always bent. You straightened it.\n"
            f"A: Then I bent the {thing} back.\nB: Aye.")


class _Talkers(ScriptedRoleModel):
    """The scripted model, which also writes chatter: held, failing or answering on demand."""

    def __init__(self) -> None:
        super().__init__()
        self.chatter_calls = 0
        self.prompts: list[str] = []
        self.says = ""  # in place of its own lines
        self.fails: Exception | None = None
        self.held = threading.Event()
        self.held.set()
        self.asked = threading.Event()
        self.story_held = threading.Event()
        self.story_held.set()
        self.story_asked = threading.Event()

    def chat_completion(self, messages, model=None, stream=False, **kwargs):
        from app.apps.rpg.narration.chatter_lines import SYSTEM
        from app.providers.base import ChatResponse

        if not messages or messages[0].content != SYSTEM.text:
            return super().chat_completion(messages, model=model, stream=stream, **kwargs)
        self.chatter_calls += 1
        lines = self.says or _said(self.chatter_calls - 1)
        self.prompts.append(messages[-1].content)
        if self.fails is not None:
            raise self.fails

        def told():
            self.asked.set()
            assert self.held.wait(20)
            yield ChatResponse(content=lines, model="scripted", finish_reason="stop",
                               usage={"prompt_tokens": 1500, "completion_tokens": 60})
        return told()

    def write_narrative(self, payload):
        self.story_asked.set()
        assert self.story_held.wait(30)
        return super().write_narrative(payload)


@pytest.fixture
def play(monkeypatch):
    from app.apps.rpg.edge.api.feature_routes.rpg_chatter_routes import register_rpg_chatter_routes
    from tests.support.routers import include_router_registrar

    with scripted_model_installed(monkeypatch, _Talkers()) as model:
        campaign = Playthrough(new_starter_game(seed=7))
        campaign.model = model
        include_router_registrar(campaign.client.app, register_rpg_chatter_routes)
        yield campaign
        model.held.set()
        model.story_held.set()


def _path(play: Playthrough) -> str:
    return f"/api/rpg/sessions/{play.session_id}/chatter"


def _chat(play: Playthrough) -> dict:
    answer = play.client.post(_path(play))
    assert answer.status_code == 200, answer.text[:300]
    return answer.json()


def _view(play: Playthrough) -> dict:
    return play.client.get(_path(play)).json()


def _now(play: Playthrough) -> dict:
    return play.client.get(f"{_path(play)}/now").json()


def _sql(statement: str, *values):
    with unit_of_work() as work:
        cursor = work.connection.execute(statement, values)
        rows = cursor.fetchall() if cursor.description else []
        work.commit()
    return rows


def _later(play: Playthrough, seconds: int = 20) -> None:
    """Time passes for the claim, without waiting for it."""
    _sql("UPDATE omnix_rpg_chatter_state SET claimed_at = claimed_at - make_interval(secs => %s) WHERE campaign_id = %s",
         seconds, play.session_id)


def _campaign(play: Playthrough) -> tuple:
    return _sql("SELECT revision, state_hash, updated_at, state_jsonb::text FROM omnix_rpg_campaigns WHERE id = %s",
                play.session_id)[0]


def _attempts(play: Playthrough) -> list[tuple]:
    return _sql("SELECT claim, outcome, called_at IS NOT NULL, lines_jsonb IS NOT NULL, prompt_tokens + completion_tokens,"
                " tokens_estimated FROM omnix_rpg_chatter WHERE campaign_id = %s ORDER BY claim", play.session_id)


def _in_background(call) -> tuple[threading.Thread, list]:
    answers: list = []
    thread = threading.Thread(target=lambda: answers.append(call()))
    thread.start()
    return thread, answers


def test_a_conversation_is_written_kept_and_changes_nothing(play) -> None:
    before = _campaign(play)
    answer = _chat(play)
    talk = answer["conversation"]
    assert answer["reason"] == "" and [line["text"] for line in talk["lines"]][0] == "Your ladle's bent again."
    assert len({row["npc_id"] for row in talk["speakers"]}) == 2
    assert {line["name"] for line in talk["lines"]} == {row["name"] for row in talk["speakers"]}
    for _ in range(6):
        _later(play)
        _chat(play)
    assert _campaign(play) == before
    view = _view(play)
    assert view["recent"][0] == talk and view["hour"]["calls"] == play.model.chatter_calls
    assert view["hour"]["tokens"] == 1560 * play.model.chatter_calls and view["hour"]["estimated"] is False
    assert view["ceiling"] is None and view["pause"] is None  # the install's owner
    assert _now(play) == {"ok": True, "held": False, "revision": talk["revision"]}


def test_what_they_said_is_remembered_and_gone_on_from(play) -> None:
    _chat(play)
    for _ in range(8):
        _later(play)
        _chat(play)
    assert any("LAST_TIME" in text.split("TALK: ", 1)[1] for text in play.model.prompts[1:])


def test_two_tabs_at_once_make_one_call(play) -> None:
    play.model.held.clear()
    first, answers = _in_background(lambda: _chat(play))
    assert play.model.asked.wait(10)
    assert _chat(play)["reason"] == "busy"
    play.model.held.set()
    first.join(15)
    assert answers[0]["conversation"] and play.model.chatter_calls == 1
    assert _chat(play)["reason"] == "too_soon"
    _later(play, 9)
    assert _chat(play)["conversation"]


def test_a_claim_taken_over_cannot_store_its_answer(play) -> None:
    play.model.held.clear()
    slow, answers = _in_background(lambda: _chat(play))
    assert play.model.asked.wait(10)
    _sql("UPDATE omnix_rpg_chatter_state SET claim = claim + 1 WHERE campaign_id = %s", play.session_id)
    play.model.held.set()
    slow.join(15)
    assert answers[0]["conversation"] is None
    assert [row[3] for row in _attempts(play)] == [False]


def test_a_claim_left_by_a_crash_lapses(play) -> None:
    _chat(play)
    _later(play, 10)
    _sql("UPDATE omnix_rpg_chatter_state SET running = TRUE WHERE campaign_id = %s", play.session_id)
    assert _chat(play)["reason"] == "busy"
    _later(play, 10)
    assert _chat(play)["conversation"]


def test_a_turn_stops_a_conversation_and_nothing_of_it_is_kept(play) -> None:
    play.model.held.clear()
    talking, answers = _in_background(lambda: _chat(play))
    assert play.model.asked.wait(10)
    play.turn("I wait a moment.")
    talking.join(5)
    assert answers[0]["conversation"] is None and answers[0]["reason"] in {"stopped", "stale"}
    assert [(row[1] in {"stopped", "stale"}, row[2], row[3]) for row in _attempts(play)] == [(True, True, False)]
    assert _attempts(play)[0][4] > 400 and _attempts(play)[0][5] is True  # a service cut off counts in full, about


def test_another_process_s_turn_stops_it_within_a_moment(play) -> None:
    from app.apps.rpg.session.persistence.turn_order import campaign_turn

    play.model.held.clear()
    talking, answers = _in_background(lambda: _chat(play))
    assert play.model.asked.wait(10)
    with campaign_turn(play.session_id):  # the lock alone, as from elsewhere: nothing here tells chatter
        started = time.monotonic()
        talking.join(5)
        assert time.monotonic() - started < 1.5 and answers[0]["conversation"] is None
        assert _chat(play)["reason"] == "held" and _now(play)["held"] is True
    assert _now(play)["held"] is False


def test_it_waits_while_the_story_is_written_after_the_turn(play) -> None:
    play.model.story_held.clear()
    headers = {"x-omnix-rpg-submission-id": "told-after", "x-omnix-rpg-turn-stream": "1"}
    turn = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": "I look around the room."},
                            headers=headers)
    assert turn.status_code == 200 and turn.json()["narration"]["status"] == "pending"
    assert _now(play)["held"] is True and _chat(play)["reason"] == "held"
    play.model.story_held.set()
    wait_until(lambda: _now(play)["held"], lambda held: not held, timeout=10, interval=0.05)
    assert _chat(play)["conversation"]


def test_it_waits_for_a_question_to_the_game_master(play, monkeypatch) -> None:
    from app.apps.rpg.narration.game_master import panel

    asked, go_on = threading.Event(), threading.Event()

    def ask(document, question):
        asked.set()
        assert go_on.wait(20)
        return {"answer": "Aye.", "withheld": False, "wish": ""}

    monkeypatch.setattr(panel, "ask", ask)
    question, answers = _in_background(lambda: play.client.post(
        f"/api/rpg/sessions/{play.session_id}/game-master", json={"question": "Who is Bran?"}))
    assert asked.wait(10)
    assert _chat(play)["reason"] == "held"
    go_on.set()
    question.join(10)
    assert answers[0].status_code == 200 and _chat(play)["conversation"]


def test_it_waits_for_another_take_of_the_story(play) -> None:
    from app.apps.rpg.session.narration_takes import ask_for_take

    headers = {"x-omnix-rpg-submission-id": "told-first", "x-omnix-rpg-turn-stream": "1"}
    turn = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": "I look around the room."},
                            headers=headers).json()

    def until_free() -> None:
        wait_until(lambda: _now(play)["held"], lambda held: not held, timeout=10, interval=0.05)

    until_free()
    play.model.story_held.clear()
    ask_for_take(play.session_id, turn["interaction_id"])
    assert _now(play)["held"] is True and _chat(play)["reason"] == "held"
    play.model.story_held.set()
    until_free()
    assert _chat(play)["conversation"]


def test_the_browser_gives_up_on_one_and_the_model_stops(play) -> None:
    play.model.held.clear()
    talking, answers = _in_background(lambda: _chat(play))
    assert play.model.asked.wait(10)
    assert play.client.post(f"{_path(play)}/stop").json() == {"ok": True}
    talking.join(5)
    assert answers[0]["reason"] == "stopped" and _view(play)["recent"] == [] and _view(play)["pause"] is None


def test_a_campaign_it_cannot_be_planned_from_is_a_silence_and_not_asked_again_at_once(play, monkeypatch) -> None:
    from app.apps.rpg.session import chatter

    monkeypatch.setattr(chatter, "choose", lambda *args, **kwargs: (_ for _ in ()).throw(KeyError("odd")))
    answer = _chat(play)
    assert answer["reason"] == "failed" and answer["retry_after_seconds"] == 600 and play.model.chatter_calls == 0
    # the database away for a moment is asked again soon
    monkeypatch.setattr(chatter, "_begin", lambda *args: (_ for _ in ()).throw(ConnectionError("gone")))
    answer = _chat(play)
    assert answer["reason"] == "failed" and answer["retry_after_seconds"] == 30 and play.model.chatter_calls == 0


def test_another_workspace_reads_stops_and_joins_nothing(play) -> None:
    from dataclasses import replace

    from app.apps.rpg.session import chatter
    from app.runtime import tenant_context

    number = _chat(play)["conversation"]["id"]
    assert chatter.kept_conversation(play.session_id, number)
    elsewhere = tenant_context._CURRENT_TENANT.set(replace(current_tenant(), workspace_id="workspace:elsewhere"))
    try:
        assert chatter.kept_conversation(play.session_id, number) == {}
        for ask in (chatter.chatter_view, chatter.chatter_now, chatter.stop_conversation, chatter.make_conversation):
            with pytest.raises(chatter.NoSuchCampaign):
                ask(play.session_id)
    finally:
        tenant_context._CURRENT_TENANT.reset(elsewhere)


def test_a_guest_asking_in_two_campaigns_at_once_is_counted_once_each(play, monkeypatch) -> None:
    """The second claim waits for the first to be counted."""
    with unit_of_work() as first:
        before = first.rpg_chatter.calls_by_user(current_tenant(), lock=True)

        def second() -> int:
            with unit_of_work() as work:
                return work.rpg_chatter.calls_by_user(current_tenant(), lock=True)

        counting, counted = _in_background(second)
        counting.join(0.3)
        assert counting.is_alive() and counted == []
        assert first.rpg_chatter.claim(current_tenant(), play.session_id, after=0, pairs={}, revision=1, plan={}) == 1
        first.commit()
    counting.join(10)
    assert counted == [before + 1]


def test_several_hold_it_and_the_last_lets_go(play) -> None:
    from app.apps.rpg.session.chatter_hold import keep_chatter_away

    first, second = keep_chatter_away(play.session_id), keep_chatter_away(play.session_id)
    first()
    assert _now(play)["held"] is True
    second()
    assert _now(play)["held"] is False


def test_a_turn_goes_ahead_when_the_lock_or_the_stopping_fails(play, monkeypatch) -> None:
    from app.apps.rpg.session import chatter_hold
    from app.apps.rpg.session.persistence import turn_order

    borrow = turn_order._borrow
    monkeypatch.setattr(turn_order, "_borrow", lambda database, seconds: (_ for _ in ()).throw(OSError("no connection"))
                        if seconds == turn_order.CHATTER_WAITS_SECONDS else borrow(database, seconds))

    @contextmanager
    def unstoppable(session_id):
        class Token:
            def cancel(self):
                raise RuntimeError("cannot stop")
        chatter_hold._WRITING[session_id] = {Token()}
        yield
        chatter_hold._WRITING.pop(session_id, None)

    with unstoppable(play.session_id):
        headers = {"x-omnix-rpg-submission-id": "no-lock", "x-omnix-rpg-turn-stream": "1"}
        turn = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": "I look around the room."},
                                headers=headers)
    assert turn.status_code == 200 and turn.json()["ok"] is True


def test_an_undo_clears_what_was_said_and_keeps_what_was_spent(play) -> None:
    play.turn("I wait a moment.")
    _chat(play)
    assert _view(play)["recent"]
    undone = play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={})
    assert undone.status_code == 200
    view = _view(play)
    assert view["recent"] == [] and view["hour"]["calls"] == 1
    assert [row[1] for row in _attempts(play)] == ["undone"]


def test_a_guest_has_a_ceiling_of_their_own_and_keeps_their_turns(play, monkeypatch) -> None:
    from app.apps.rpg.session import chatter, turn_budget

    monkeypatch.setenv("OMNIX_RPG_TURNS_PER_HOUR", "600")
    monkeypatch.setattr(turn_budget, "is_install_owner", lambda context: False)
    def turns() -> int:
        with unit_of_work() as work:
            return work.rpg.recent_turns_by_owner(current_tenant(), window_seconds=3600)[0]

    played = turns()
    with unit_of_work() as work:  # the ceiling counts the caller's calls in every campaign of theirs
        most = work.rpg_chatter.calls_by_user(current_tenant()) + 2
    monkeypatch.setenv(chatter.CEILING_ENV, str(most))
    for _ in range(2):
        assert _chat(play)["conversation"]
        _later(play)
    assert _chat(play) == {"ok": True, "conversation": None, "reason": "ceiling", "limit": most}
    assert _view(play)["ceiling"] == {"limit": most, "used": most}
    assert turns() == played  # none was spent
    play.turn("I wait a moment.")
    assert play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={}).status_code == 200
    assert _chat(play)["reason"] == "ceiling"  # an undo doesn't refill it


def test_failures_wait_longer_each_time_and_a_success_ends_it(play) -> None:
    play.model.fails = RuntimeError("You've hit your usage limit")
    assert _chat(play)["reason"] == "failed"
    _later(play)
    waiting = _chat(play)
    assert waiting["reason"] == "failed" and 15 <= waiting["retry_after_seconds"] <= 20 and waiting["why"] == "limit"
    assert play.model.chatter_calls == 1 and _view(play)["pause"]["why"] == "limit"

    def over() -> None:
        _sql("UPDATE omnix_rpg_chatter_state SET failed_at = failed_at - interval '20 minutes' WHERE campaign_id = %s",
             play.session_id)
        _later(play)

    over()
    _chat(play)
    assert 35 <= _view(play)["pause"]["seconds"] <= 40
    over()
    play.model.fails = None
    assert _chat(play)["conversation"] and _view(play)["pause"] is None
    play.model.fails = RuntimeError("no answer")
    _later(play)
    _chat(play)
    assert _view(play)["pause"]["seconds"] <= 20 and _view(play)["pause"]["why"] == "unanswered"


def test_a_refused_one_is_a_silence_and_no_failure(play) -> None:
    play.model.says = "A: They arrested the cooper's lad yesterday.\nB: Did they."
    answer = _chat(play)
    assert answer == {"ok": True, "conversation": None, "reason": "refused"} and play.model.chatter_calls == 1
    assert _view(play)["recent"] == [] and _view(play)["pause"] is None


def test_a_model_that_cannot_be_stopped_is_never_asked(play, monkeypatch) -> None:
    from app.apps.rpg.session import chatter

    monkeypatch.setattr(chatter, "can_be_stopped", lambda provider: False)
    assert _chat(play)["reason"] == "cannot_stop" and _view(play)["model"]["cannot_stop"] is True
    assert play.model.chatter_calls == 0


def test_only_the_last_forty_with_lines_are_kept(play) -> None:
    _chat(play)
    row = _sql("SELECT workspace_id, claim FROM omnix_rpg_chatter WHERE campaign_id = %s", play.session_id)[0]
    _sql("INSERT INTO omnix_rpg_chatter (workspace_id, campaign_id, claim, revision, outcome, lines_jsonb, created_at)"
         " SELECT %s, %s, number, 1, 'written', %s::jsonb, now() - interval '3 hours' FROM generate_series(100, 150) AS number",
         row[0], play.session_id, json.dumps([]))
    _sql("UPDATE omnix_rpg_chatter_state SET claim = 150 WHERE campaign_id = %s", play.session_id)
    _later(play)
    assert _chat(play)["conversation"]
    kept = [claim for claim, *_ in _attempts(play)]
    assert len([claim for claim in kept if 100 <= claim <= 150]) == 39 and kept[-1] == 151


def test_a_campaign_that_is_not_there_is_not_found(play) -> None:
    for answer in (play.client.post("/api/rpg/sessions/nobody/chatter"), play.client.get("/api/rpg/sessions/nobody/chatter"),
                   play.client.get("/api/rpg/sessions/nobody/chatter/now"), play.client.post("/api/rpg/sessions/nobody/chatter/stop")):
        assert answer.status_code == 404
