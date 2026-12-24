"""A chapter in code's plain words (docs/rpg/design/life-stories.md, section 4, *Telling it*): what each happening is
said as, and that nothing the hero hasn't learned is said at all."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.life_stories import bearing, chapters, closing, plain
from app.apps.rpg.rules.life_stories import events as E
from app.apps.rpg.rules.undertakings import giving
from tests.unit.rpg.test_life_stories_record import (  # noqa: F401 - the fixture is used by its name
    OWES, U, WISH, Lives, _begun, _everybody_reached, _fails, _following, _heard, _hears, _trouble, _wishing)
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, ORIK, TOMAS

NAMES = {ELARA: "Liora", TOMAS: "Orik", ORIK: "Seraphine", MIRI: "Miri"}


def _text(lives: Lives, number: int = -1) -> str:
    story = lives.open or {**lives.book[B.OVER][-1], "chapters": [lives.book[B.OVER][-1]["last"]]}
    return plain.chapter_text(lives.sim, story, story["chapters"][number])["text"]


def _event(kind: str, how: str, *, of: str = TOMAS, who=(TOMAS,), hero=None, **more) -> dict:
    return {**E.event(kind, of, how, 4, list(who), [], {}), "hero": hero or {}, **more}


def _lines(event: dict) -> str:
    return " ".join(plain.told_lines(_following().sim, event, TOMAS))


def test_the_first_chapter_says_how_things_stand_and_how_much_is_needed() -> None:
    lives = _following()
    story = lives.open
    made = plain.chapter_text(lives.sim, story, story["chapters"][0])
    assert made["title"] == f"What {plain.named(lives.sim, TOMAS)} Owes"
    assert NAMES[TOMAS] in made["text"] and NAMES[ELARA] in made["text"] and "It would take" in made["text"]


def test_a_failed_plan_the_hero_knows_only_the_reason_for_says_whose_it_was_and_not_what() -> None:
    lives = _following(_begun(), _hears(on=1))
    lives.turn(_fails(on=4), on=4)
    text = _text(lives)
    assert "had something in hand, and you don't know what it was." in text and "raise" not in text and NAMES[TOMAS] in text


def test_somebody_in_a_plan_whom_the_hero_does_not_know_of_is_never_named() -> None:
    plan = _event(E.PLAN, "failed", of=U, who=(MIRI, TOMAS), what="raise_coin", knows=["what", "why"], known_who=[])
    told = chapters.told_of(plan)
    assert told["who"] == [] and _lines(told).startswith("Someone had set about ")


def test_who_did_a_wrong_is_not_said_by_the_trouble_nor_by_its_end() -> None:
    lives = _following(_trouble(of="trouble:1:w", kind="wronged", about=ORIK), _heard("trouble:1:w", kind="wronged"))
    row = {**lives.open["chapters"][0]}
    [wrong] = [one for one in chapters._turns_on({**lives.open, "concern": bearing.concern_of(
        "trouble", "trouble:1:w", {"kind": "wronged", "about": ORIK})}, lives.sim, [])]
    text = plain.chapter_text(lives.sim, lives.open, {**row, "open": [wrong]})["text"]
    assert text.startswith(f"Someone has done {plain.named(lives.sim, TOMAS)} wrong.") and NAMES[ORIK] not in text
    over = chapters.told_of(_event(E.OVER, "answered", who=(TOMAS, ORIK), about=ORIK, what="wronged", named=True))
    assert NAMES[ORIK] not in _lines(over)


def test_the_hero_s_gift_is_said_and_the_debt_is_paid() -> None:
    lives = _following()
    lives.turn(*giving.move(lives.sim, "gift", trouble_id=OWES, target=TOMAS, turn_key="t1", money="40 copper").changes,
               on=4)
    text = _text(lives)
    assert text.startswith("You gave the coin for it, ") and "owed is paid." in text
    assert text.endswith("Nothing of it is left open. Looking back, you helped.")


@pytest.mark.parametrize("how, hero, end, said", [
    ("worked", {"sides": ["for"]}, {}, "With your help, it was done."),
    ("failed", {"sides": ["for"]}, {"out_of_time": True}, "You helped, and it wasn't enough."),
    ("worked", {"sides": ["against"]}, {}, "In spite of what you did, it was done."),
    ("failed", {"sides": ["against"], "caused": "turned"}, {"turned": MIRI}, "Because you turned them from it"),
    ("dropped", {"sides": ["for"]}, {"no_longer_needed": True}, "in the end it wasn't needed."),
    ("stopped", {"sides": [], "caused": "watch"}, {"watch": True}, "Because you told the watch"),
])
def test_the_hero_s_part_in_a_plan_is_said_as_the_record_has_it(how, hero, end, said) -> None:
    assert said in _lines(_event(E.PLAN, how, of=U, hero=hero, end=end, what="raise_coin"))


def test_a_doubt_the_hero_never_saw_them_have_is_only_a_plan_called_off() -> None:
    hero = {"sides": ["for"], "caused": "doubt"}
    unseen = _lines(_event(E.PLAN, "dropped", of=U, hero=hero, end={"doubt": True}, what="raise_coin"))
    assert "trusted" not in unseen
    seen = _lines(_event(E.PLAN, "dropped", of=U, hero={**hero, "saw": True}, end={"doubt": True}, what="raise_coin"))
    assert "no longer trusted you" in seen


@pytest.mark.parametrize("event, said", [
    (_event(E.HOME, "moved", left="nowhere"), "doesn't live here any more."),
    (_event(E.WORK, "hand", to=ELARA), "works for Liora"),
    (_event(E.CELL, "in"), "has been locked up."),
    (_event(E.DEATH, "died", of=ELARA, who=(ELARA,), kin={TOMAS: "sibling"}), "sibling."),
    (_event(E.CHARACTER, "caution", was=2, now=3), "is more careful now."),
    (_event(E.CHARACTER, "mercy", was="", now="against"), "is hard on those who do wrong now."),
    (_event(E.LOAN, "broken", by="hero", sum=30), "has not paid you back."),
    (_event(E.WISH, "given_up", of=WISH, what="", to={}), "one way or the other."),
])
def test_each_kind_of_thing_that_happens_has_words(event, said) -> None:
    assert said in _lines(event)


def test_a_fold_says_each_of_its_parts_and_a_cause_not_told_is_said_to_be_so() -> None:
    parts = [_event(E.CELL, "in"), {**_event(E.CELL, "out"), "untold": True}]
    assert _lines(_event(E.FOLD, "older", parts=parts)).endswith("is out of the cells. " + plain.UNTOLD)


def test_a_wish_the_hero_knows_is_said_and_what_a_debt_is_due() -> None:
    lives = _wishing()
    assert _text(lives, 0).startswith("What ") and plain.named(lives.sim, TOMAS) in _text(lives, 0)
    debt = {"what": "debt", "id": "loan:1", "by": "hero", "sum": 30, "due": 6}
    said = [plain.open_line(lives.sim, debt, TOMAS, day).rsplit(", ", 1)[1] for day in (3, 5, 6, 9)]
    assert said == ["due in 3 days.", "due tomorrow.", "due today.", "and the day for it is past."]


def test_every_end_has_its_words() -> None:
    ends = {chapters.MOVED, chapters.DIED, chapters.HELD, chapters.SETTLED, chapters.FIFTH, chapters.QUIET, chapters.ROOM,
            chapters.UNSAID}
    assert set(plain.END_TITLES) == ends
    lives = _following()
    for end in ends - {chapters.ROOM}:  # a story that only made room gets no last chapter
        told = closing.answers(lives.sim, lives.open, {**lives.open["chapters"][0], "end": end, "now": {}})
        assert set(told) == set(closing.QUESTIONS) and all(told.values()), end


def test_an_end_the_hero_knows_only_the_plan_of_is_not_known() -> None:
    lives = _following(_trouble(MIRI, of="trouble:1:m", kind="short", about=TOMAS), _begun("undertaking:1:1", MIRI,
                       "trouble:1:m"), _hears("undertaking:1:1", 1, "what", "raise_coin"))
    settled = c.TroubleSettled(trouble_id="trouble:1:m", how="answered", day=5, cause={"kind": "plan",
                                                                                      "id": "undertaking:1:1"})
    lives.turn(settled, on=5)
    assert all(not one.get("learned") for one in lives.open["events"] if one["kind"] == E.OVER)


def test_the_hero_s_own_coin_is_theirs_to_know_and_a_gift_is_not_a_stake() -> None:
    gift = _event(E.COIN, "gift:1", cause={"kind": "gift", "id": "gift:1"}, sum=40)
    assert not chapters.told_of(gift).get("untold")
    assert "You gave" in _lines(chapters.told_of(gift)) and "toward what they needed." in _lines(chapters.told_of(gift))
    assert "had in hand." in _lines(chapters.told_of(_event(E.COIN, "pot", of=U, sum=40)))


def test_what_an_earlier_chapter_had_is_still_so_and_what_this_one_says_began_is_not_said_twice() -> None:
    lives = _following()
    trouble = {"what": "trouble", "id": "trouble:2:s", "kind": "short", "who": TOMAS, "about": "", "sum": 40, "road": True}
    first, still, said = (plain.open_line(lives.sim, trouble, TOMAS, 4, **more) for more in ({}, {"still": True}, {"begun": True}))
    assert "is short of coin, because the roads choke trade. It would take" in first
    assert "is still short of coin. It would take" in still and "roads" not in still
    assert said.startswith("It would take")
    began = _event(E.NEW, "short", of="trouble:2:s", what="short")
    row = {**lives.open["chapters"][0], "n": 2, "kind": "news", "told": [began], "open": [trouble]}
    text = plain.chapter_text(lives.sim, lives.open, row)["text"]
    assert text.count("short of coin") == 1 and "It would take" in text


def test_the_roads_are_said_only_once_somebody_has_told_the_hero_of_them(monkeypatch) -> None:
    from app.apps.rpg.rules.life_stories import learning

    trouble = _trouble(of="trouble:1:s", kind="short", about="", **{"from": "road", "place": "nowhere"})
    lives = _following(trouble, _heard("trouble:1:s", kind="short"))

    def row() -> dict:
        return next(one for one in chapters._turns_on({**lives.open, "concern": bearing.concern_of(
            "trouble", "trouble:1:s", {"kind": "short"})}, lives.sim, [])
                    if one["id"] == "trouble:1:s")

    assert row().get("road")
    monkeypatch.setattr(learning, "said_of", lambda simulation, trouble_id: set())
    assert not row().get("road")


def test_the_first_chapter_ends_with_what_they_care_about_in_the_world_s_words(monkeypatch) -> None:
    from app.apps.rpg.rules.aspirations import view

    goals = [{"goal_id": "g:1", "summary": "Keep the forge lit.", "priority": 1},
             {"goal_id": "g:2", "summary": "See the bridge mended.", "priority": 3}]
    monkeypatch.setattr(view, "goals_told", lambda simulation, npc: goals)
    lives = _following()
    assert _text(lives, 0).endswith(": see the bridge mended.")
    assert plain.goal_of(lives.sim, {**lives.open, "goal": "g:1"}) == "Keep the forge lit."
    assert plain.goal_of(lives.sim, {**lives.open, "goal": "g:gone"}) == "See the bridge mended."


def test_a_debt_paid_with_what_the_hero_lent_says_so_and_the_sum_once() -> None:
    lives = Lives(_trouble(total=30), _heard())
    lives.turn(follow=TOMAS)
    lives.document["simulation_state"].setdefault("relationship_state", {})[TOMAS] = {"trust": 80}
    made = giving.move(lives.sim, "lend_for", trouble_id=OWES, target=TOMAS, turn_key="t1", money="30 copper")
    lives.turn(*made.changes, on=4)
    text = _text(lives)
    assert "With what you lent, " in text and text.count("30") <= 1 and "You gave the coin" not in text


def _ended(lives: Lives, about: dict | None = None, **now) -> dict[str, list[str]]:
    last = lives.open["chapters"][-1]
    row = {**last, "n": 2, "about": last["about"] if about is None else about, "end": chapters.QUIET, "now": now}
    return closing.answers(lives.sim, lives.open, row)


def test_another_trouble_of_theirs_in_the_last_chapter_is_said_to_be_another_matter() -> None:
    lives = _following()
    other = {"id": "trouble:9:w", "what": "trouble", "kind": "wants_out", "who": TOMAS}
    told = _ended(lives, home="loc:here", troubles=[other])[closing.WHERE]
    assert told[-1].endswith(", but that is another matter.") and told[-1].count(".") == 1
    began = {"id": OWES, "what": "trouble", "kind": "owes", "who": TOMAS, "about": ELARA}
    told = _ended(lives, about={}, troubles=[began])[closing.WHERE]  # what it is about now isn't what it began with
    assert not any("another matter" in line for line in told)


def test_what_the_road_settled_is_not_called_letting_it_be() -> None:
    lives = _following()
    over = {**_event(E.OVER, "eased", what="short", learned=True, means=bearing.ENDS), "cause": {"kind": "road"}}
    story = {**lives.open, "sides": []}
    assert closing._part(lives.sim, story, {}) == ["You knew of it, and let it be."]
    story["chapters"] = [*story["chapters"], {"n": 2, "told": [over]}]
    assert closing._part(lives.sim, story, {}) == ["You knew of it. It was the road that settled it."]
