"""Playthrough: what becomes of a line, or a part of one, that the turn does not carry out
(improvements-after-vesper-9.md, 1): an unclear one takes no time, an attempt takes its ten minutes, and a second act is
named and offered as one press."""
from __future__ import annotations

from typing import Any

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES
from tests.rpg.playthrough.scripted_model import Role
from tests.rpg.playthrough.test_dice import _offer, _roll
from tests.rpg.playthrough.test_typed_lines import _cards, _clock, _press, _said

pytestmark = POSTGRES


def _reading(family: str, target: str = "", **more: Any) -> dict[str, Any]:
    return {"family": family, "target_id": target, "confidence": 0.95, **more}


def _notices(body: dict[str, Any]) -> list[str]:
    return body["outcome"]["presentation"].get("notices", [])


def _suggested(body: dict[str, Any]) -> dict[str, Any]:
    """What the play screen shows first."""
    shown = body["outcome"]["presentation"]
    return (shown["choices"] or shown["suggestions"])[0]


def _bought(play, line: str = "I buy a meal from Bran.") -> dict[str, Any]:
    """The meal's own reading, as the grammar gives it, without buying it."""
    from app.apps.rpg.session.service import load_session
    from tests.support.rpg_line_reader.reader import read_line

    return read_line(load_session(play.session_id), line)["readings"][0]


@pytest.mark.parametrize(("line", "answer", "says"), [
    ("Who hung the moon up there?", {"readings": []}, "I couldn't tell whom you are asking"),
    ("Blue seven, over and under.", {"readings": []}, "I couldn't tell what you mean to do"),
    ("I walk over to the bar.", '{"readings": [{"family": "mo', "couldn't be read just now, and nothing was done"),
    ("I speak to Aldous Finch.", {"readings": [_reading("talk", "npc:aldous-finch")]}, "no one here by that name"),
    # Measured at intent prompt 62: a question is no act at something that isn't here, and "flee" was read rightly.
    ("Could I sell my dagger somewhere?", {"readings": [_reading("sell", "item:none", asks=True)]}, "I couldn't tell whom you are asking"),
    ("What do people say of the archivist?", {"readings": [_reading("look", "npc:archivist", asks=True)]}, "I couldn't tell whom"),
    ("I sell my crown.", {"readings": [_reading("sell", "item:crown")]}, "You carry nothing like that to sell."),
    ("I run away.", {"readings": [_reading("flee")]}, "there is nothing to flee from"),
    ("I raise my guard.", {"readings": [_reading("defend")]}, "there is nothing to guard against"),
])
def test_a_line_that_is_not_understood_takes_no_time(launch, line: str, answer: Any, says: str) -> None:
    play = launch("starter")
    clock, survival = _clock(play), play.survival()
    play.model.reads(line, answer)
    body = play.turn(line)
    assert says in _said(body)
    assert _clock(play) == clock and play.survival() == survival
    assert not _notices(body)


@pytest.mark.parametrize("line", ["I hum an old song by the hearth.", "I learn to swim in the horse trough."])
def test_an_attempt_no_rule_covers_takes_its_ten_minutes(launch, line: str) -> None:
    play = launch("starter")
    clock = _clock(play)
    play.model.reads(line, {"readings": [_reading("attempt")]})
    play.turn(line)
    assert _clock(play) == clock + 10
    assert "You try it" in play.model.told()


def test_a_card_whose_target_has_gone_takes_no_time(launch) -> None:
    play = launch("starter")
    clock = _clock(play)
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={
        "command": "Talk to Aldous", "card": {"family": "talk", "target_id": "npc:aldous-finch"}})
    assert response.status_code == 409, response.text[:300]
    assert _clock(play) == clock


def test_a_second_act_is_named_and_offered_as_one_press(launch) -> None:
    play = launch("starter")
    line = "I buy a meal from Bran and wait an hour."
    play.model.reads(line, {"readings": [_bought(play)], "then": _reading(
        "wait", said="wait an hour", slots={"wait_minutes": 60})})
    purse = play.purse()
    body = play.turn(line)
    assert play.purse() < purse
    assert _notices(body)[-1] == 'Not done yet: "wait an hour".'
    offer = _suggested(body)
    assert offer["label"] == "Wait an hour"
    clock = _clock(play)
    calls = len(play.model.calls)
    pressed = _press(play, offer)
    assert _clock(play) >= clock + 60
    assert Role.INTENT.value not in play.model.roles(calls)  # a press is not read again
    assert not any("Not done yet" in line for line in _notices(pressed))


def test_a_meal_bought_and_eaten_is_one_act(launch) -> None:
    play = launch("starter")
    meal, line = _bought(play), "I buy a meal from Bran and eat it."
    play.model.reads(line, {"readings": [meal], "then": _reading("use_item", "offer:none", said="eat it")})
    assert not _notices(play.turn(line))


def test_after_a_refusal_the_second_act_is_offered_only_when_it_can_be_done(launch) -> None:
    from app.apps.rpg.session.service import load_session, save_session

    play = launch("starter")
    meal = _bought(play)
    session = load_session(play.session_id)
    hero = session["simulation_state"]["player_state"]
    for holder in (hero, hero.get("inventory_state"), session.get("player")):  # every copy of the purse
        if isinstance(holder, dict) and "currency" in holder:
            holder["currency"] = {"copper": 1}
    save_session(session, compact=False)
    line = "I buy a meal from Bran and wait an hour."
    play.model.reads(line, {"readings": [meal], "then": _reading("wait", said="wait an hour", slots={"wait_minutes": 60})})
    body = play.turn(line)
    assert _notices(body)[-1] == 'Not tried: "wait an hour".'
    assert any(row["label"] == "Wait an hour" for row in (
        body["outcome"]["presentation"]["choices"] or body["outcome"]["presentation"]["suggestions"]))
    again = "I buy a meal from Bran and buy another."
    play.model.reads(again, {"readings": [meal], "then": {**meal, "said": "buy another", "slots": {"quantity": 2}}})
    refused = play.turn(again)
    shown = refused["outcome"]["presentation"]
    assert not any(row["label"] == "Buy another" for row in [*shown["choices"], *shown["suggestions"]])


def test_a_second_act_is_carried_through_the_question_about_the_first(launch) -> None:
    """A sleep that can't be kept is asked about; the answer pressed, what the line said after it is still offered."""
    play = launch("starter")
    play.turn("I buy a meal from Bran.")
    line = "I eat the hot stew and wait an hour."
    play.model.reads(line, {"readings": [_bought(play)], "then": _reading(
        "wait", said="wait an hour", slots={"wait_minutes": 60})})
    asked = play.turn(line)
    assert [card["label"] for card in _cards(asked)][0] == "Buy another hot stew"
    done = _press(play, _cards(asked)[0])
    assert _notices(done)[-1] == 'Not done yet: "wait an hour".'
    assert _suggested(done)["label"] == "Wait an hour"


def test_a_second_act_is_carried_through_a_roll(launch) -> None:
    play = launch("starter")
    line = "I persuade Bran to lower his prices and wait an hour."
    play.model.reads(line, {"readings": [_reading("check", "npc:bran", check="persuade")], "then": _reading(
        "wait", said="wait an hour", slots={"wait_minutes": 60})})
    offer = _offer(play, line)
    response = _roll(play, offer, line)
    assert response.status_code == 200, response.text[:500]
    done = response.json()
    assert done["outcome"]["presentation"]["rolls"]
    assert _notices(done)[-1] == 'Not done yet: "wait an hour".'
    assert _suggested(done)["label"] == "Wait an hour"


def test_a_line_with_no_mark_says_nothing_of_a_second_act(launch) -> None:
    play = launch("starter")
    line = "I buy a meal from Bran, sit down and eat it."
    play.model.reads(line, {"readings": [_bought(play)], "then": {}})
    assert not _notices(play.turn(line))
