"""An answer to the open question matched by code (docs/rpg/design/after-hollowmere-plan.md, 1a): one choice's name, a
number, a yes, both, or nothing it can be sure of."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.session.turn.answering import in_a_cards_words, in_words
from app.apps.rpg.session.turn.asked import Answer, Asked, Offered

ELDER = {"label": "Talk to Tollen the elder", "command": "I talk to Tollen the elder.",
         "action": {"family": "talk", "target_id": "npc:elder"}}
YOUNGER = {"label": "Talk to Tollen the younger", "command": "I talk to Tollen the younger.",
           "action": {"family": "talk", "target_id": "npc:younger"}}
SWORD = {"label": "Buy the long sword", "command": "I buy the long sword.", "action": {"family": "buy", "target_id": "offer:long"}}
SHORT_SWORD = {"label": "Buy the short sword", "command": "I buy the short sword.",
               "action": {"family": "buy", "target_id": "offer:short"}}
GO = {"label": "Go on to the pass anyway", "command": "go to the pass anyway",
      "action": {"family": "move", "target_id": "location:pass", "confirm_supplies": True}}


def _played(text: str, *choices: dict[str, Any], line: str = "I talk to Tollen.", asked_at: int = 4) -> list[dict[str, Any]] | None:
    """The cards the line plays, at turn 5; ``None`` when code can't tell and the model reads it."""
    session = {"state": {"turn_count": 4}, "simulation_state": {"unfinished": {"question": {
        "question": "Which?", "line": line, "turn": asked_at, "choices": list(choices), "place_id": "location:inn"}}}}
    played: list[dict[str, Any]] = []

    def play(asked: Asked) -> Answer:
        played.append(dict(asked.action["card"]))
        return Offered({})

    done = in_words(Asked(session, {}, text), play)
    return played if done is not None else None


@pytest.mark.parametrize("said", ["the elder", "The elder, please", "I mean the elder", "the first", "the former", "1",
                                  "I meant the first one"])
def test_a_choices_name_or_number_is_that_choice(said: str) -> None:
    assert _played(said, ELDER, YOUNGER) == [ELDER["action"]]


@pytest.mark.parametrize("said", ["Tollen", "talk to Tollen", "the third", "the elder or the younger?", "who is the elder?",
                                  "I ask Bran about the elder", "yes", "the oldest", ""])
def test_words_that_fit_two_choices_or_none_are_left_to_the_model(said: str) -> None:
    assert _played(said, ELDER, YOUNGER) is None


@pytest.mark.parametrize(("said", "played"), [
    ("I talk to Tollen the elder.", ELDER), ("talk to tollen the elder", ELDER), ("Buy the long sword!", SWORD),
    ("I talk to Tollen the elder about his sword.", None), ("I don't buy the long sword", None), ("the elder", None), ("", None)])
def test_a_line_no_model_read_plays_only_as_the_card_it_says(said: str, played: dict[str, Any] | None) -> None:
    cards: list[dict[str, Any]] = []

    def play(asked: Asked) -> Answer:
        cards.append(dict(asked.action["card"]))
        return Offered({})

    done = in_a_cards_words(Asked({}, {}, said), [ELDER, YOUNGER, SWORD, dict(SWORD)], play)
    assert (cards, done is not None) == (([played["action"]], True) if played else ([], False))


def test_the_last_of_three_is_no_latter() -> None:
    third = {**YOUNGER, "action": {"family": "talk", "target_id": "npc:third"}, "label": "Talk to Tollen the third"}
    assert _played("the last", ELDER, YOUNGER, third) == [third["action"]]
    assert _played("the latter", ELDER, YOUNGER, third) is None


def test_both_is_the_first_with_the_second_left_to_do() -> None:
    assert _played("both", SWORD, SHORT_SWORD, line="I buy a sword.") == [
        {**SWORD["action"], "left": [{"said": SHORT_SWORD["command"], "action": SHORT_SWORD["action"]}]}]
    assert _played("both", GO, SWORD) is None  # a journey and a sword: not one after the other


@pytest.mark.parametrize("said", ["yes", "Yes, go ahead", "I'll do it anyway", "I\u2019m sure", "Yes, I go ahead and make them.",
                                  "all right", "go on then", "sure"])
def test_a_yes_is_one_only_right_after_the_question(said: str) -> None:
    assert _played(said, GO, ELDER, line="go to the pass") == [GO["action"]]
    assert _played(said, GO, ELDER, line="go to the pass", asked_at=2) is None
    assert _played(said, GO, {**SWORD, "action": {**SWORD["action"], "agreed": ["x"]}}) is None  # two ways to go on


def test_a_no_turns_after_the_question_may_be_to_anyone_but_never_mind_is_always_to_it() -> None:
    assert _let_be("no", asked_at=4) and _let_be("never mind", asked_at=4)
    assert not _let_be("no", asked_at=2) and not _let_be("not now", asked_at=2) and _let_be("never mind", asked_at=2)


def _let_be(text: str, *, asked_at: int) -> bool:
    return _played(text, GO, ELDER, line="go to the pass", asked_at=asked_at) == []


@pytest.mark.parametrize("said", ["Yes, but first I eat", "I go ahead to the market", "Yesterday", "go to the pass", "to the pass"])
def test_the_line_said_again_or_more_than_a_yes_is_no_yes(said: str) -> None:
    assert _played(said, GO, ELDER, line="go to the pass") is None


def test_the_reader_is_told_what_the_game_has_just_asked() -> None:
    """The Vesper-9 playthrough: "Talk to the Moth", answering which power to learn, was read as a line of its own."""
    from app.apps.rpg.session.turn.waiting import just_asked

    question = {"turn": 4, "line": "I pay and learn it", "question": "Which power?",
                "choices": [{"label": "Ghosthand"}, {"label": "Talk to the Moth"}]}

    def at(turn: int, *said: str) -> dict:
        return {"state": {"turn_count": turn}, "simulation_state": {"unfinished": {"question": question}},
                "runtime_state": {"recent_interactions": [{"player_input": line} for line in said]}}

    told = {"the_line_before": "I pay and learn it", "question": "Which power?", "choices": ["Ghosthand", "Talk to the Moth"]}
    assert just_asked(at(4, "I pay and learn it")) == told
    assert just_asked(at(5, "I pay and learn it", "how much is it?")) == {**told, "said_since": ["how much is it?"]}
    assert just_asked({}) == {}
