"""How a story about a wish is told once the wish has steps (docs/rpg/design/life-stories-next.md, sections 2, 3 and 5):
which of them the hero has learned, what each means to it, the hero's hand in it, and what the pictures keep."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.life_stories import bearing, chapters, closing, part, picture, plain
from app.apps.rpg.rules.life_stories import events as E
from tests.unit.rpg.test_life_stories_record import (  # noqa: F401 - the fixture is used by its name
    OWES, WISH, Lives, _everybody_reached, _heard, _trouble, _wishing)
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS


def _step(turn: str, day: int, state: str = "pursued", **step) -> c.AspirationMoved:
    return c.AspirationMoved(npc_id=TOMAS, id=WISH, wants="learn_trade", of={"trade": "smithing"}, state=state, turn=turn,
                             step={"need": "teacher", **step}, day=day)


def _told(day: int, n: int = 1) -> c.AspirationLearned:
    return c.AspirationLearned(npc_id=TOMAS, aspiration_id=WISH, how="step", step=n, day=day)


def _text(lives: Lives) -> str:
    story = lives.open or {**lives.book[B.OVER][-1], "chapters": [lives.book[B.OVER][-1]["last"]]}
    return plain.chapter_text(lives.sim, story, story["chapters"][-1])["text"]


def _answer(lives: Lives) -> str:
    """What the last thing told in the last chapter means to the story."""
    return lives.open["chapters"][-1]["told"][-1]["means"]


def _names(lives: Lives) -> dict[str, str]:
    return {npc: plain.named(lives.sim, npc) for npc in (TOMAS, ELARA, MIRI)}


# -- which of them the hero has learned --------------------------------------------------------------------------------

def test_a_step_nobody_told_the_hero_brings_no_chapter_until_its_person_tells_them() -> None:
    lives = _wishing()
    lives.turn(_step("refused", 5, **{"with": ELARA}), on=5)
    lives.turn(on=9)
    assert len(lives.open["chapters"]) == 1
    lives.turn(_told(10), on=10)
    assert len(lives.open["chapters"]) == 2 and _answer(lives) == bearing.BACK
    names = _names(lives)
    assert f"{names[ELARA]} won't teach {names[TOMAS]}." in _text(lives)


@pytest.mark.parametrize(("turn", "answer"), [("found_nobody", bearing.HELD), ("refused", bearing.BACK),
                                              ("agreed", bearing.NEARER), ("halfway", bearing.NEARER),
                                              ("broken_off", bearing.BACK)])
def test_each_step_means_something_to_the_story(turn, answer) -> None:
    lives = _wishing()
    lives.turn(_step(turn, 5, **({} if turn == "found_nobody" else {"with": ELARA})), _told(5), on=5)
    assert _answer(lives) == answer


def test_what_a_wish_waits_for_is_told_only_to_a_hero_who_knows_of_it() -> None:
    held = _step("held_up", 6, trouble=OWES)
    unheard = _wishing()
    unheard.turn(_trouble(since=5), on=5)
    unheard.turn(held, _told(6), on=6)
    assert len(unheard.open["chapters"]) == 1
    lives = _wishing()
    lives.turn(_trouble(since=5), _heard(on=5), on=5)
    lives.turn(held, _told(6), on=6)
    assert _answer(lives) == bearing.HELD
    assert "waits until something else is settled: they owe money." in _text(lives)


# -- the hero's hand in it ---------------------------------------------------------------------------------------------

def test_what_the_hero_brought_about_is_known_to_them_and_the_chapter_says_so() -> None:
    lives = _wishing()
    lives.turn(_step("agreed", 5, hero="carried", lesson="lesson:1", **{"with": ELARA}), on=5)
    names = _names(lives)
    assert _answer(lives) == bearing.NEARER
    assert f"It was you who asked {names[ELARA]} for {names[TOMAS]}." in _text(lives)
    other = _wishing()
    other.turn(_step("refused", 5, hero="named", why="no_hour", **{"with": ELARA}), _told(5), on=5)
    assert plain.FAR in _text(other) and f"You had named {names[ELARA]} to {names[TOMAS]}." in _text(other)


def test_another_teacher_after_the_first_was_lost_is_a_change_and_the_same_one_again_is_nearer() -> None:
    for second, answer in ((MIRI, bearing.CHANGES), (ELARA, bearing.NEARER)):
        lives = _wishing()
        lives.turn(_step("agreed", 5, **{"with": ELARA}), _told(5), on=5)
        lives.turn(_step("broken_off", 15, **{"with": ELARA}), _told(15, 2), on=15)
        lives.turn(_step("agreed", 25, **{"with": second}), _told(25, 3), on=25)
        assert _answer(lives) == answer, second


# -- the pictures ------------------------------------------------------------------------------------------------------

def test_a_picture_has_the_last_step_the_hero_heard_of_and_not_one_they_havent() -> None:
    lives = _wishing()
    lives.turn(_step("found_nobody", 5), _told(5), on=5)
    lives.turn(_step("refused", 9, **{"with": ELARA}), on=9)
    kept = picture.taken(lives.sim, TOMAS, 9)["wish"]["step"]
    assert (kept["how"], kept["n"]) == ("found_nobody", 1)
    lives.turn(_told(10, 2), on=10)
    kept = picture.taken(lives.sim, TOMAS, 10)["wish"]["step"]
    assert (kept["how"], kept["with"]) == ("refused", ELARA)


def test_the_last_chapter_says_how_far_it_had_got_then_and_how_far_it_is_now() -> None:
    lives = Lives(c.AspirationMoved(npc_id=TOMAS, id=WISH, wants="learn_trade", of={"trade": "smithing"},
                                    because={"author": "goal:1"}, turn="taken", day=1),
                  c.AspirationLearned(npc_id=TOMAS, aspiration_id=WISH, how="told", day=1))
    lives.turn(_step("found_nobody", 2), _told(2), on=2)
    lives.turn(follow=TOMAS)
    story = lives.open
    assert story["opened"]["picture"]["wish"]["step"]["how"] == "found_nobody"
    lives.turn(_step("agreed", 9, **{"with": ELARA}), _told(9, 2), on=9)
    lives.turn(_step("halfway", 20, **{"with": ELARA}), _told(20, 3), on=20)
    row = {**lives.open["chapters"][-1], "end": chapters.QUIET, "now": picture.taken(lives.sim, TOMAS, 60), "day": 60}
    told = closing.answers(lives.sim, lives.open, row)
    names = _names(lives)
    assert "had found nobody to teach them" in " ".join(told[closing.WHERE])
    assert f"halfway through the lessons with {names[ELARA]}" in " ".join(told[closing.OPEN])


# -- how long it stands still ------------------------------------------------------------------------------------------

def test_an_asking_under_way_is_something_being_done_about_it() -> None:
    lives = _wishing()
    assert not bearing.under_way(lives.open, lives.sim)
    lives.turn(_step("asked", 5, about="smithing", due=8, **{"with": ELARA}), on=5)
    assert bearing.under_way(lives.open, lives.sim)
    lives.turn(_step("refused", 8, **{"with": ELARA}), on=8)
    assert not bearing.under_way(lives.open, lives.sim)


def test_a_chapter_keeps_none_of_codes_own_numbers() -> None:
    lives = _wishing()
    lives.turn(_step("agreed", 5, undertaking="undertaking:1:9", **{"with": ELARA}), _told(5), on=5)
    [event] = [one for one in lives.open["chapters"][-1]["told"] if one["kind"] == E.WISH]
    assert not {"n", "plan", "ids", "why"} & set(event)


# -- the hero's own word about it --------------------------------------------------------------------------------------

def _by_word(turn: str, state: str, word: str, day: int) -> c.AspirationMoved:
    return c.AspirationMoved(npc_id=TOMAS, id=WISH, wants="learn_trade", of={"trade": "smithing"}, state=state,
                             turn=turn, cause={"hero": word}, day=day)


def test_a_wish_the_hero_talked_them_out_of_says_whose_doing_it_was_and_is_no_longer_wanted_now() -> None:
    lives = _wishing()
    lives.turn(_by_word("set_aside", "set_aside", "discouraged", 5), on=5)
    name, text = plain.named(lives.sim, TOMAS), _text(lives)
    assert _answer(lives) == bearing.BACK and "It was you who talked them out of it." in text
    assert f"What {name} would still want, one day, is" in text
    assert lives.open["chapters"][-1]["told"][-1]["hero"]["sides"] == [part.AGAINST]


def test_a_wish_the_hero_told_them_to_go_on_with_says_so() -> None:
    lives = _wishing()
    lives.turn(_by_word("set_aside", "set_aside", "discouraged", 5), on=5)
    lives.turn(_by_word("resumed", "pursued", "encouraged", 9), on=9)
    assert "It was you who told them to go on." in _text(lives)
    assert lives.open["chapters"][-1]["told"][-1]["hero"]["sides"] == [part.FOR]


@pytest.mark.parametrize(("need", "words"), [("teacher", "agreed to teach"), ("pupil", "agreed to learn from")])
def test_who_agreed_and_to_what_is_said_either_way_round(need, words) -> None:
    lives = _wishing()
    lives.turn(_step("agreed", 5, **{"with": ELARA, "need": need}), _told(5), on=5)
    names = _names(lives)
    assert f"{names[ELARA]} {words} {names[TOMAS]}." in _text(lives)
