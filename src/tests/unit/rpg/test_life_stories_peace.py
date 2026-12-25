"""The hero between two people at odds, in a followed life (docs/rpg/design/life-stories-next.md, sections 4 and 5):
what each of the moves does to the story, how a chapter says it, and what the last chapter and the card make of it."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.life_stories import brief, card, chapters, closing, part, picture, plain
from app.apps.rpg.foundation.state import causes_book as causes
from app.apps.rpg.rules.life_stories import events as E
from app.apps.rpg.rules.undertakings import peace
from tests.unit.rpg.test_life_stories_record import (  # noqa: F401 - the fixture is used by its name
    U, Lives, _begun, _everybody_reached, _fails, _heard, _hears, _said_over, _trouble)
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS

QUARREL = "trouble:1:q"
PAIR = peace.pair_id(ELARA, TOMAS)
MADE = {"kind": causes.PEACE, "id": PAIR}


def _moved(turn: str, one: str = TOMAS, other: str = ELARA, on: int = 2, **row) -> c.PeaceMoved:
    return c.PeaceMoved(npc_id=one, other_id=other, turn=turn, over=[QUARREL], row=row, day=on)


def _try(on: int = 2, to: str = ELARA) -> dict:
    other = TOMAS if to == ELARA else ELARA
    return {"try": {"for": other, "to": to, "over": [QUARREL], "from": on, "until": on + 7}}


def _odds(*more, follow: bool = True) -> Lives:
    """Tomas has fallen out with Elara, the hero has heard of it and follows him."""
    lives = Lives(_trouble(of=QUARREL, kind="quarrel"), _heard(QUARREL, kind="quarrel"), *more)
    if follow:
        lives.turn(follow=TOMAS)
    return lives


def _settles(cause: dict, on: int = 4) -> c.TroubleSettled:
    return c.TroubleSettled(trouble_id=QUARREL, how="forgiven", day=on, cause=cause)


def _story(lives: Lives) -> dict:
    return lives.open or {**lives.book[B.OVER][-1], "chapters": [lives.book[B.OVER][-1]["last"]]}


def _text(lives: Lives, number: int = -1) -> str:
    story = _story(lives)
    return plain.chapter_text(lives.sim, story, story["chapters"][number])["text"]


def _names(lives: Lives) -> tuple[str, str]:
    return plain.named(lives.sim, TOMAS), plain.named(lives.sim, ELARA)


# -- what each does to the story ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("turn, means", [("ready", "nearer"), ("refused", "back"), ("lapsed", "back"),
                                         ("missed", "back"), ("worse", "back"), ("broken", "back")])
def test_what_came_of_the_hero_s_trying_is_a_chapter_that_says_so(turn, means) -> None:
    lives = _odds()
    lives.turn(_moved(turn, on=4, **(_try(4) if turn == "ready" else {})), on=4)
    assert lives.told[-1] == [(E.PEACE, turn)]
    assert lives.open["chapters"][-1]["told"][0]["means"] == means
    tomas, elara = _names(lives)
    assert plain.said(plain.BETWEEN[turn].format(name=tomas, other=elara)) in _text(lives)


@pytest.mark.parametrize("turn", ["named", "goes_on", "over", "sided", "came_out", "forgotten"])
def test_what_changes_nothing_yet_is_no_chapter(turn) -> None:
    lives = _odds()
    lives.turn(_moved(turn, on=4), on=4)
    assert len(lives.open["chapters"]) == 1


def test_peace_made_by_the_hero_ends_it_as_their_doing() -> None:
    lives = _odds()
    lives.turn(_settles(MADE), _moved("mended", on=4), on=4)
    text = _text(lives)
    assert text.startswith(plain.TOGETHER) and text.count("together") == 1
    over = lives.book[B.OVER][-1]
    assert part.sided(over) == [part.FOR] and "You knew of it, and let it be." not in text


def _both_ways() -> Lives:
    """The quarrel is open on both sides, and the hero knows of both."""
    return _odds(_trouble(ELARA, of="trouble:1:r", kind="quarrel", about=TOMAS), _heard("trouble:1:r", ELARA, "quarrel"))


def test_a_quarrel_that_is_open_on_both_sides_is_told_once() -> None:
    lives = _both_ways()
    tomas, elara = _names(lives)
    row = lives.open["chapters"][0]
    assert len(row["open"]) == 2 and _text(lives).count("have fallen out") == 1
    [line] = brief.brief_of(lives.sim, lives.open, row).data["OPEN"].values()
    assert line.startswith(f"{tomas} and {elara} have fallen out.")
    other = c.TroubleSettled(trouble_id="trouble:1:r", how="forgiven", day=4, cause=MADE)
    lives.turn(_settles(MADE), other, _moved("mended", on=4), on=4)
    assert _text(lives).count("have made it up") == 1 and elara + " and " + tomas not in _text(lives)


def test_a_quarrel_that_ends_by_itself_says_how_once_the_hero_knows_and_is_not_their_doing() -> None:
    lives = _odds()
    lives.turn(_settles({"kind": causes.MEETING, "id": "m"}), _said_over(QUARREL, on=4), on=4)
    text = _text(lives)
    assert "They settled it between themselves." in text and plain.TOGETHER not in text


def test_a_friend_s_peace_names_the_friend_only_once_one_of_the_two_has_said_so() -> None:
    plan = _begun(of=QUARREL, kind="make_peace")
    plan.undertaking["aim"] = {**plan.undertaking.get("aim", {}), "between": MIRI}
    ended = _settles({"kind": causes.PLAN, "id": U})
    lives = _odds(plan)
    lives.turn(ended, _fails(how="worked", on=4), _hears(on=4, value=QUARREL), on=4)
    miri = plain.named(lives.sim, MIRI)
    assert miri not in _text(lives)
    told = _odds(plan)
    told.turn(ended, _fails(how="worked", on=4), _said_over(QUARREL, on=4), on=4)
    assert f"{miri} made the peace between them." in _text(told)


# -- the hero's part ---------------------------------------------------------------------------------------------------

def test_making_peace_opens_a_story_and_a_side_taken_opens_none() -> None:
    lives = _odds(follow=False)
    assert not lives.turn(_moved("sided"), on=2)[B.OPEN]
    opened = lives.turn(_moved("ready", **_try()), on=2)[B.OPEN]
    assert opened["npc_id"] == TOMAS and part.sided(opened) == [part.FOR]


def test_a_side_taken_is_no_help_and_no_harm_but_is_not_letting_it_be() -> None:
    lives = _odds()
    tomas, elara = _names(lives)
    lives.turn(_moved("sided", ELARA, TOMAS), on=2)
    story = {**lives.open, "chapters": lives.open["chapters"]}
    assert part.sided(story) == []
    said = closing._part(lives.sim, story, {"did": story["did"]})
    assert said == [f"You took {elara}'s side against {tomas}."]


def test_words_passed_on_are_told_as_having_worked_against_them() -> None:
    lives = _odds()
    tomas, elara = _names(lives)
    lives.turn(_moved("passed", on=4), on=4)
    assert part.sided(lives.open) == [part.AGAINST]
    assert f"You told {elara} what {tomas} had said of them." in closing._part(lives.sim, lives.open, {})


# -- how the two stand -------------------------------------------------------------------------------------------------

def _pictured(lives: Lives) -> list[dict]:
    return picture.taken(lives.sim, TOMAS, lives.day).get("between")


def test_the_picture_keeps_how_the_two_stood_as_far_as_the_hero_knew() -> None:
    lives = _odds()
    assert lives.open["opened"]["picture"]["between"] == [{"with": ELARA, "how": picture.FALLEN_OUT}]
    lives.turn(_moved("ready", **_try()), on=2)
    assert _pictured(lives) == [{"with": ELARA, "how": picture.READY, "to": ELARA}]
    unheard = Lives(_trouble(of=QUARREL, kind="quarrel"))
    assert not _pictured(unheard)


def test_the_last_chapter_says_who_is_ready_and_says_nothing_twice() -> None:
    lives = _odds()
    lives.turn(_moved("ready", **_try()), on=2)
    tomas, elara = _names(lives)
    row = {**lives.open["chapters"][-1], "about": lives.open["chapters"][0]["about"],
           "now": picture.taken(lives.sim, TOMAS, 2)}
    told = closing.answers(lives.sim, lives.open, row)
    assert f"{elara} is ready to talk with {tomas}." in told[closing.CHANGED]
    assert not any("you don't know" in line and "between" in line for line in told[closing.CHANGED])


# -- the card ----------------------------------------------------------------------------------------------------------

def test_the_card_names_who_would_know_only_among_those_the_hero_has_met(monkeypatch) -> None:
    from app.apps.rpg.rules.aspirations import kinds

    met = {TOMAS}
    monkeypatch.setattr(kinds, "met", lambda _, npc: npc in met)
    lives = _odds()
    note = card.WOULD_KNOW.format(name=plain.named(lives.sim, TOMAS))
    event = {**E.event(E.WORK, TOMAS, "none", 4, [TOMAS], [], {"kind": causes.PLAN, "id": U}), "learned": {"day": 4},
             "means": "changes"}
    story = chapters.chapter(lives.open, lives.sim, [event], 4, chapters.NEWS)
    assert note in card._open(lives.sim, story)["notes"]
    assert note not in card._open(lives.sim, chapters.chapter(story, lives.sim, [], 8, chapters.NEWS))["notes"]
    known = chapters.chapter(lives.open, lives.sim, [{**event, "cause_known": True}], 4, chapters.NEWS)
    assert "untold" not in known
    met.clear()
    assert note not in card._open(lives.sim, story)["notes"]
