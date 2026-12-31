"""Playthrough: the question the game asked stays open until it is answered, and the acts of one line wait their turn
(docs/rpg/design/after-hollowmere-plan.md, section 1)."""
from __future__ import annotations

from typing import Any

from tests.rpg.playthrough.campaigns import POSTGRES
from tests.rpg.playthrough.scripted_model import Role
from tests.rpg.playthrough.test_lines_left_over import _bought, _notices, _reading, _suggested
from tests.rpg.playthrough.test_typed_lines import _cards, _clock, _press, _said

pytestmark = POSTGRES
ATE = "I eat the hot stew."


def _waits(play) -> dict[str, Any]:
    return play.simulation().get("unfinished") or {}


def _asks_about_another(play) -> dict[str, Any]:
    """"You have eaten the hot stew already. Another costs ...": a rule's question before it buys."""
    play.turn("I buy a meal from Bran.")
    play.model.reads(ATE, {"readings": [_bought(play)]})
    return play.turn(ATE)


def _looks(play, times: int = 1) -> None:
    for _ in range(times):
        play.turn("I look around.")


def test_a_rules_question_is_answered_three_lines_later_with_no_model_call(launch) -> None:
    play = launch("starter")
    asked = _asks_about_another(play)
    question = _waits(play)["question"]
    assert question["line"] == ATE and question["question"] == _said(asked)
    assert [row["label"] for row in question["choices"]] == ["Buy another hot stew"]
    _looks(play, 3)
    assert _waits(play)["question"] == question  # a line about something else leaves it open
    purse, calls = play.purse(), len(play.model.calls)
    play.turn("another hot stew")
    assert play.purse() < purse and "question" not in _waits(play)
    assert Role.INTENT.value not in play.model.roles(calls)


def test_the_card_of_an_older_question_can_still_be_pressed_and_no_other_old_card(launch) -> None:
    play = launch("starter")
    asked = _asks_about_another(play)
    older = asked["outcome"]["presentation"]["suggestions"][0]
    _looks(play, 2)
    purse = play.purse()
    _press(play, _cards(asked)[0])
    assert play.purse() < purse
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": older["command"], "card": older["action"]})
    assert response.status_code == 409 and "stale_card" in response.text


def test_a_question_goes_when_it_is_dropped(launch) -> None:
    play = launch("starter")
    _asks_about_another(play)
    clock, calls = _clock(play), len(play.model.calls)
    play.turn("never mind")
    assert not _waits(play) and _clock(play) == clock and Role.INTENT.value not in play.model.roles(calls)


def test_a_question_goes_when_it_is_six_turns_old(launch) -> None:
    play = launch("starter")
    _asks_about_another(play)
    _looks(play, 5)
    assert _waits(play)["question"]
    _looks(play)
    assert not _waits(play)


def test_a_question_goes_when_the_hero_leaves(launch) -> None:
    play = launch("starter")
    _asks_about_another(play)
    play.turn("I go to the Market Square.")
    assert not _waits(play)


def test_a_new_question_takes_the_olds_place(launch) -> None:
    play = launch("starter")
    _asks_about_another(play)
    line = "Blue seven, over and under."
    play.model.reads(line, {"readings": []})
    play.turn(line)
    question = _waits(play)["question"]
    assert question["line"] == line and not question.get("choices")


def test_an_unclear_line_said_again_in_clearer_words_two_lines_later_answers_the_question(launch) -> None:
    play = launch("starter")
    line = "I would have one of those with Bran."
    play.model.reads(line, {"readings": []})
    play.turn(line)
    _looks(play)
    again = "I would have a hot stew with Bran."
    play.model.reads(again, {"readings": [_bought(play)], "answers": True})
    play.turn(again)
    assert not _waits(play)
    told = next(call.text for call in reversed(play.model.calls) if call.role is Role.INTENT)
    assert line in told and "I look around." in told  # the question, and what was said since


def _three(play) -> dict[str, Any]:
    line = "I buy a meal from Bran, look around and wait an hour."
    play.model.reads(line, {"readings": [_bought(play)], "then": [
        _reading("look", said="look around"), _reading("wait", said="wait an hour", slots={"wait_minutes": 60})]})
    return play.turn(line)


def test_three_acts_are_done_one_after_another(launch) -> None:
    play = launch("starter")
    first = _three(play)
    assert _notices(first)[-2:] == ['Not done yet: "look around".', 'Not done yet: "wait an hour".']
    assert _suggested(first)["label"] == "Look around"
    second = _press(play, _suggested(first))
    assert _notices(second)[-1] == 'Not done yet: "wait an hour".' and _suggested(second)["label"] == "Wait an hour"
    clock = _clock(play)
    _press(play, _suggested(second))
    assert _clock(play) >= clock + 60 and not _waits(play)


def test_acts_wait_through_another_line_and_go_when_dropped_or_six_turns_old(launch) -> None:
    play = launch("starter")
    first = _three(play)
    line = "I ask Bran how his day was."
    play.model.reads(line, {"readings": [_reading("talk", "npc:bran")]})
    play.turn(line)
    assert [act["said"] for act in _waits(play)["acts"]] == ["look around", "wait an hour"]
    assert _press(play, _suggested(first))  # offered two turns ago, and still good
    assert [act["said"] for act in _waits(play)["acts"]] == ["wait an hour"]
    let_go = play.turn("forget it")
    assert not _waits(play) and '"wait an hour"' in _said(let_go)
    _three(play)
    for _ in range(6):
        last = play.turn(line)
    assert not _waits(play) and any(line.startswith("Let go: ") for line in _notices(last))


def test_a_question_goes_before_the_acts_that_wait(launch) -> None:
    """The first act asks; two wait behind it, and are offered once it is answered."""
    play = launch("starter")
    play.turn("I buy a meal from Bran.")
    asked = _three_after_stew(play)
    assert [card["label"] for card in _cards(asked)] == ["Buy another hot stew"]
    assert len(_waits(play)["acts"]) == 2 and _waits(play)["question"]
    done = play.turn("another")
    assert "question" not in _waits(play) and _suggested(done)["label"] == "Look around"


def test_an_act_that_waits_done_out_of_its_turn_leaves_the_question_open(launch) -> None:
    play = launch("starter")
    play.turn("I buy a meal from Bran.")
    _three_after_stew(play)
    _looks(play)
    assert _waits(play)["question"] and [act["said"] for act in _waits(play)["acts"]] == ["wait an hour"]


def _three_after_stew(play) -> dict[str, Any]:
    line = "I eat the hot stew, look around and wait an hour."
    play.model.reads(line, {"readings": [_bought(play)], "then": [
        _reading("look", said="look around"), _reading("wait", said="wait an hour", slots={"wait_minutes": 60})]})
    return play.turn(line)


def test_letting_go_of_the_question_offers_the_acts_behind_it(launch) -> None:
    play = launch("starter")
    play.turn("I buy a meal from Bran.")
    _three_after_stew(play)
    dropped = play.turn("never mind")
    assert "question" not in _waits(play) and _suggested(dropped)["label"] == "Look around"


def test_a_journey_drops_what_waited_and_one_that_is_the_first_act_does_not(launch) -> None:
    play = launch("aurelia")
    line = "I look around and wait an hour."
    play.model.reads(line, {"readings": [_reading("look")], "then": _reading("wait", said="wait an hour", slots={"wait_minutes": 60})})
    play.turn(line)
    assert _waits(play)["acts"]
    play.to_the_wild()
    assert not _waits(play)


ANYWAY = "I'm sure, go on to the pass all the same."


def _asks_about_the_road(play) -> dict[str, Any]:
    """"You have too little water with you": a hungry hero with an empty pack asks for a road of hours."""
    from app.apps.rpg.session.service import load_session, save_session

    play.turn("go to Starfall Village")
    session = load_session(play.session_id)
    simulation = session["simulation_state"]
    pack = simulation["player_state"]["inventory_state"]
    pack["items"] = [row for row in pack["items"] if row.get("name") not in {"Lantern Bread", "Waterskin"}]
    simulation["survival"].update(hunger=70, thirst=60)
    save_session(session, compact=False)
    asked = play.turn("go to Skybridge Pass")
    assert _waits(play)["question"]["told"]
    play.model.reads(ANYWAY, {"readings": [_reading("move", "location:aurelia:skybridge-pass")], "answers": True})
    return asked


def test_a_journey_is_agreed_to_three_lines_later(launch) -> None:
    play = launch("aurelia")
    _asks_about_the_road(play)
    _looks(play, 2)
    play.turn(ANYWAY)
    assert play.location() == "location:aurelia:skybridge-pass" and "question" not in _waits(play)


def test_a_late_yes_is_asked_again_when_the_road_has_changed(launch) -> None:
    from app.apps.rpg.session.service import load_session, save_session

    play = launch("aurelia")
    _asks_about_the_road(play)
    _looks(play, 1)
    session = load_session(play.session_id)
    session["simulation_state"]["unfinished"]["question"]["told"] = ["You have too little food with you."]
    session["simulation_state"]["survival"].update(hunger=70, thirst=60)  # they ate and drank in the village meanwhile
    save_session(session, compact=False)
    again = play.turn(ANYWAY)
    assert play.location() == "location:aurelia:starfall-village"
    assert "This has changed since you were asked." in _notices(again)
    assert _waits(play)["question"]["told"] == ["You have too little water with you; you would arrive parched and weakened."]
    play.turn("yes")  # the question as it stands now, just asked
    assert play.location() == "location:aurelia:skybridge-pass"


def test_what_waits_is_shown_after_a_reload_and_let_go_of_from_the_strip(launch) -> None:
    play = launch("starter")
    play.turn("I buy a meal from Bran.")
    _three_after_stew(play)
    line = "I ask Bran how his day was."
    play.model.reads(line, {"readings": [_reading("talk", "npc:bran")]})
    play.turn(line)

    def shown() -> dict[str, Any]:
        return play.client.get(f"/api/rpg/sessions/{play.session_id}").json()["session"].get("unfinished") or {}

    assert shown()["question"]["choices"][0]["label"] == "Buy another hot stew"
    assert [act["said"] for act in shown()["acts"]] == ["look around", "wait an hour"]
    clock = _clock(play)
    for what in ("question", "acts"):
        assert what in shown()
        answer = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": "x", "set_aside": what})
        assert answer.status_code == 200, answer.text
        assert what not in shown()
    assert _clock(play) == clock
    refused = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": "x", "set_aside": "acts"})
    assert refused.status_code == 409 and "nothing_waiting" in refused.text
