"""Playthrough: typed lines that got the wrong answer, as whole turns with what came before them
(improvements-after-vesper-9.md, 1): a sleep to an hour that can't be kept, a meal already eaten, and blows wanted with
no points left."""
from __future__ import annotations

from typing import Any

from tests.rpg.playthrough.campaigns import POSTGRES
from tests.rpg.playthrough.scripted_model import Role

pytestmark = POSTGRES


def _clock(play) -> int:
    return int(play.simulation()["environment"]["absolute_minutes"])


def _said(body: dict[str, Any]) -> str:
    return body["visible_response"]["plain_text"]


def _cards(body: dict[str, Any]) -> list[dict[str, Any]]:
    return body["outcome"]["presentation"]["choices"]


def _press(play, card: dict[str, Any]) -> dict[str, Any]:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": card["command"], "card": card["action"]})
    assert response.status_code == 200, response.text[:300]
    return response.json()


def _wait_until(play, hour: int) -> None:
    line = f"I let the hours go by until {hour}."
    play.model.reads(line, {"readings": [{"family": "wait", "confidence": 1.0, "slots": {"until_hour": hour}}]})
    for _ in range(8):  # what comes up on the way may cut a wait short
        if _clock(play) // 60 % 24 == hour:
            return
        play.turn(line)
    raise AssertionError(f"it never got to be {hour}:00")


def test_a_sleep_to_an_hour_too_far_off_is_asked_about_and_its_press_sleeps(launch) -> None:
    play = launch("starter")
    play.turn("I rent a room for the night from Bran.")
    _wait_until(play, 9)
    survival, clock = play.survival(), _clock(play)
    line = "I go to bed and sleep till eight."
    play.model.reads(line, {"readings": [{"family": "rest", "confidence": 1.0,
                                          "slots": {"rest": "sleep", "until_hour": 8}}]})
    body = play.turn(line)
    assert "you have not slept yet" in _said(body)
    assert _clock(play) == clock and play.survival() == survival  # nothing passed while it was asked
    assert _cards(body)
    _press(play, _cards(body)[0])
    assert _clock(play) >= clock + 4 * 60 and play.survival()["fatigue"] < survival["fatigue"]


def test_a_meal_already_eaten_is_not_bought_by_the_same_line(launch) -> None:
    play = launch("starter")
    play.turn("I buy a meal from Bran.")
    reading = next(call.answer for call in reversed(play.model.calls) if call.role is Role.INTENT)
    purse, clock = play.purse(), _clock(play)
    play.model.reads("I eat the hot stew.", reading)
    body = play.turn("I eat the hot stew.")
    assert "You have eaten the hot stew already. Another costs" in _said(body)
    assert play.purse() == purse and _clock(play) == clock
    assert [card["label"] for card in _cards(body)] == ["Buy another hot stew"]
    _press(play, _cards(body)[0])
    assert play.purse() < purse


def test_a_second_meal_asked_for_as_one_is_bought(launch) -> None:
    play = launch("starter")
    play.turn("I buy a meal from Bran.")
    purse = play.purse()
    play.turn("I buy a meal from Bran.")
    assert play.purse() < purse


def test_a_meal_eaten_hours_ago_is_bought_again_by_any_line(launch) -> None:
    play = launch("starter")
    play.turn("I buy a meal from Bran.")
    reading = next(call.answer for call in reversed(play.model.calls) if call.role is Role.INTENT)
    play.model.reads("I eat the hot stew.", reading)
    play.model.reads("I pass two hours.", {"readings": [{"family": "wait", "confidence": 1.0,
                                                         "slots": {"wait_minutes": 120}}]})
    play.turn("I pass two hours.")
    purse = play.purse()
    play.turn("I eat the hot stew.")
    assert play.purse() < purse


def test_blows_wanted_with_no_points_left_end_the_turn(launch) -> None:
    """"I keep fighting" used to answer that no points were left, turn after turn."""
    play = launch("aurelia")
    play.to_the_wild()
    play.turn("I attack the Echo Wolf.")
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)  # one point left: a step's, not a blow's
    session["simulation_state"]["combat_state"]["hero_turn"]["points_left"] = 1
    save_session(session, compact=False)
    before = play.combat()
    body = play.turn("I keep striking the Echo Wolf.")
    assert "You have no points left for another blow, so your turn ends." in play.model.told()
    assert "strike at the Echo Wolf" not in _said(body)  # and only that: no blow of the next turn's with it
    after = play.combat()
    assert after["round"] == before["round"] + 1 and after["hero_turn"]["points_left"] == after["hero_turn"]["max_points"]
