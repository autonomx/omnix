"""A wish from one day to the next (docs/rpg/design/life-stories-next.md, section 3): its steps kept, somebody in
another town asked, lessons the pupil travels to, and a trouble that comes first."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.aspirations import further, nature, travel
from app.apps.rpg.rules.aspirations import kinds as A
from app.apps.rpg.rules.aspirations import lessons as L
from app.apps.rpg.rules.aspirations.wish_steps import settled
from app.apps.rpg.rules.undertakings import bent, waiting
from tests.unit.rpg.test_aspirations_getting_there import BRINDLE, GUILD, ORIK, _ambitious, _character, _lesson, _wish
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_law import _apply, _document, _sim
from app.apps.rpg.foundation.state.aspirations_book import lessons

DAY = 1440
GROVE = "location:aurelia:arrival-grove"
WISH = f"aspiration:{BRINDLE}:1"
FOUND = further.FOUND_DAYS + 1  # the wish began on day 1
SHORT = {"id": "trouble:0:b", "who": BRINDLE, "kind": "short", "about": "", "sum": 5, "cause": {"from": "ordinary"},
         "since": 0}


@pytest.fixture(autouse=True)
def _warm(monkeypatch) -> None:
    """Everybody warm enough to teach a stranger."""
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))


def _two_towns(*wishes, minutes: str = "20 minutes") -> dict:
    """Orik, the only mason, in a town of his own by the road from Brindle's, who wants to learn it."""
    document = _ambitious(copy.deepcopy(_document()))
    simulation = _sim(document)
    world = simulation["world_model"]
    world["locations"][GROVE]["land"] = {**world["locations"][SQUARE]["land"], "settlement": GROVE}
    towns = world["economy"]["settlements"]
    towns[GROVE] = {**copy.deepcopy(towns[SQUARE]), "anchor": GROVE}
    next(row for row in world["routes"] if GROVE in (row["from"], row["to"]))["travel_time"] = minutes
    here = [npc_id for npc_id, row in world["npcs"].items() if row.get("location_id") in (SQUARE, GROVE, GUILD)]
    for npc_id in here:
        place = GROVE if npc_id == ORIK else SQUARE
        world["npcs"][npc_id]["location_id"] = place
        simulation["npc_index"].setdefault(npc_id, {})["location_id"] = place
    return _apply(document, [c.EntryMet(entry_id=BRINDLE, kind="met"),
                             *(wishes or [_wish(BRINDLE, "learn_trade", {"trade": "masonry"})])])


def _days(document: dict, first: int, last: int) -> tuple[dict, list[tuple[int, str, str]]]:
    """The days run one after another, and each step they brought: (day, whose, how)."""
    seen = []
    for day in range(first, last + 1):
        changes = further.steps_day(_sim(document), day)
        seen += [(day, one.npc_id, one.turn) for one in changes if isinstance(one, c.AspirationMoved)]
        document = _apply(document, changes) if changes else document
    return document, seen


# -- looking further ---------------------------------------------------------------------------------------------------

def test_thirty_days_without_anybody_then_the_word_goes_out_and_three_days_later_there_are_lessons() -> None:
    document, seen = _days(_two_towns(), 1, FOUND + 4)
    assert seen == [(FOUND, BRINDLE, "found_nobody"), (FOUND + 1, BRINDLE, "asked"), (FOUND + 4, BRINDLE, "agreed")]
    row = nature.row_of(_sim(document), BRINDLE)
    assert [(one["n"], one["how"]) for one in row["steps"]] == [(1, "found_nobody"), (2, "agreed")]
    assert row["steps"][-1]["with"] == ORIK and not row.get("asking")
    [lesson] = lessons(_sim(document)).values()
    assert (lesson["teacher"], lesson["pupil"], lesson["at"], lesson["way"]) == (ORIK, BRINDLE, GROVE, {"there": 20, "back": 20})
    assert len(lesson["weekdays"]) == 3 and lesson["hour"] in travel.EVENING


def test_somebody_who_teaches_nobody_is_never_asked_and_one_who_turned_cold_in_between_says_no(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=2))
    assert _days(_two_towns(), 1, 70)[1] == [(FOUND, BRINDLE, "found_nobody")]
    monkeypatch.setattr(bent, "character_of", _character(warmth=4, caution=2))
    document, _ = _days(_two_towns(), 1, FOUND + 1)
    monkeypatch.setattr(bent, "character_of", _character(warmth=2, caution=2))
    after, seen = _days(document, FOUND + 2, FOUND + 4)
    assert seen[0] == (FOUND + 4, BRINDLE, "refused") and not lessons(_sim(after))
    assert ("teacher", ORIK) in A.tried_with(nature.row_of(_sim(after), BRINDLE), FOUND + 5)


def test_an_older_game_counts_a_need_from_the_day_it_was_brought_up_to_date() -> None:
    document = _two_towns()
    _sim(document)["aspirations"][B.FROM] = 50
    assert not _days(document, 60, 79)[1] and _days(document, 80, 80)[1] == [(80, BRINDLE, "found_nobody")]


def test_a_pupil_who_learns_something_else_from_them_is_not_the_one_they_look_for() -> None:
    document = _two_towns(_wish(ORIK, "pass_it_on", {"trade": "masonry"}))
    wish = {"wants": "pass_it_on", "of": {"trade": "masonry"}}
    other = _apply(document, [_lesson(trade="cooking")])
    assert L.pupils_of(_sim(other), ORIK) == [BRINDLE]  # it still takes one of the two places
    assert A.next_need(_sim(other), ORIK, wish) == ("pupil", "learn", "masonry")
    assert A.next_need(_sim(_apply(document, [_lesson()])), ORIK, wish) == ("", "", "")


def test_one_who_wants_to_learn_no_trade_in_particular_takes_the_one_somebody_near_wants_to_pass_on(monkeypatch) -> None:
    """The trade they want to pass on, not another they happen to know; and only from one near enough."""
    monkeypatch.setattr(nature.T, "able_in", lambda _, npc: {"masonry", "shopkeeping"} if npc == ORIK else set())
    monkeypatch.setattr(nature.T, "taught_in", lambda *_: {"cooking": ["npc:cook"]})
    far, near = (_sim(_two_towns(_wish(ORIK, "pass_it_on", {"trade": "masonry"}), minutes=way))
                 for way in ("5 hours", "20 minutes"))
    assert {nature.of_for(near, BRINDLE, "learn_trade", {}, day)["trade"] for day in range(1, 9)} == {"masonry"}
    assert nature.of_for(far, BRINDLE, "learn_trade", {}, 5) == {"trade": "cooking"}


def test_no_asking_begins_while_forty_lessons_are_taken(monkeypatch) -> None:
    document, _ = _days(_two_towns(), 1, FOUND)
    monkeypatch.setattr(further, "lessons", lambda _: {f"lesson:{n}": {} for n in range(B.LESSONS_MOST)})
    assert _days(document, FOUND + 1, FOUND + 5)[1] == []


# -- the way there -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("road", "near"), [("2 hours", True), ("121 minutes", False)])
def test_two_hours_on_foot_each_way_is_the_most(road, near) -> None:
    simulation = _sim(_two_towns(minutes=road))
    assert (travel.fits(simulation, ORIK, BRINDLE, 5) is not None) is near


def test_the_way_there_the_hour_and_the_way_home_fit_into_one_stretch_of_the_pupil_s_free_hours(monkeypatch) -> None:
    from app.apps.rpg.rules import occupation

    simulation = _sim(_two_towns(minutes="2 hours"))
    free = {BRINDLE: range(18, 24), ORIK: range(17, 24)}
    monkeypatch.setattr(occupation, "free_hours", lambda _, npc: list(free[npc]))
    way = travel.fits(simulation, ORIK, BRINDLE, 5)
    assert (way.hour, way.there, way.back) == (20, 120, 120)  # off at 18, home by 23
    free[BRINDLE] = range(19, 23)
    assert travel.fits(simulation, ORIK, BRINDLE, 5) is None


def _travelled(document: dict) -> tuple[dict, dict, int]:
    """(the campaign with their lessons, the lesson, the first day one falls on)."""
    document, _ = _days(document, 1, FOUND + 4)
    [lesson] = lessons(_sim(document)).values()
    return document, lesson, next(day for day in range(FOUND + 5, FOUND + 13) if day % 7 in lesson["weekdays"])


def test_the_pupil_is_on_the_road_then_there_then_on_the_road_and_the_teacher_only_for_the_hour() -> None:
    document, lesson, day = _travelled(_two_towns(minutes="50 minutes"))
    simulation, start = _sim(document), day * DAY + lesson["hour"] * 60
    held = {off: L.held_at(simulation, start + off) for off in (-51, -20, 30, 90, 111)}
    assert not held[-51] and not held[111]
    assert set(held[-20]) == {BRINDLE} == set(held[90]) and held[-20][BRINDLE].location_id == ""
    assert set(held[30]) == {BRINDLE, ORIK} and held[30][ORIK].location_id == GROVE


def test_a_lesson_is_not_held_and_not_counted_while_the_road_is_shut_or_one_of_them_is_locked_up(monkeypatch) -> None:
    from app.apps.rpg.rules.crime import others

    document, lesson, day = _travelled(_two_towns())
    after = (day + 1) * DAY
    counts = lambda: [one for one in L.counted(_sim(document), after // DAY) if isinstance(one, c.LessonsCounted)]  # noqa: E731
    assert counts()
    with monkeypatch.context() as patched:
        patched.setattr(others, "held_now", lambda *_: {ORIK: {}})
        assert not counts() and not L.held_at(_sim(document), day * DAY + lesson["hour"] * 60)
    monkeypatch.setattr(travel, "way_between", lambda *_a, **_k: None)
    assert not counts()


def test_lessons_that_lapse_are_a_step_and_that_teacher_was_tried() -> None:
    document, lesson, _ = _travelled(_two_towns())
    late = next(day for day in range(FOUND + 5 + L.LAPSE_DAYS, 999) if (day - 1) % 7 not in lesson["weekdays"])
    changes = [one for one in L.counted(_sim(document), late) if not isinstance(one, c.LessonsCounted)]
    after = _apply(document, changes)
    row = nature.row_of(_sim(after), BRINDLE)
    assert [one["how"] for one in row["steps"]][-1] in ("broken_off", "set_aside", "given_up")
    assert "broken_off" in [one["how"] for one in row["steps"]] and ("teacher", ORIK) in A.tried_with(row, late)
    assert lesson["id"] not in lessons(_sim(after))


@pytest.mark.parametrize(("who", "to"), [(ORIK, SQUARE), (ORIK, "elsewhere"), (BRINDLE, "elsewhere")])
def test_lessons_break_off_when_the_teacher_moves_home_or_the_pupil_leaves_for_a_third_town(who, to) -> None:
    document, lesson, day = _travelled(_two_towns())
    start = day * DAY + lesson["hour"] * 60
    assert L.held_at(_sim(document), start + 30) and lesson["homes"] == {ORIK: GROVE, BRINDLE: SQUARE}
    moved = _apply(document, [c.HomeMoved(npc_id=who, settlement=to, from_settlement=lesson["homes"][who], day=day)])
    assert not L.held_at(_sim(moved), start + 30) and not L.held_at(_sim(moved), start - 10)
    changes = L.counted(_sim(moved), day + 1)
    assert not [one for one in changes if isinstance(one, c.LessonsCounted)]
    step = next(one for one in changes if isinstance(one, c.AspirationMoved))
    assert (step.turn, step.step["with"], step.step["why"]) == ("broken_off", ORIK, "gone")
    assert not lessons(_sim(_apply(moved, changes)))


def test_a_pupil_who_comes_to_live_in_the_teachers_town_goes_on_and_has_no_road_to_them() -> None:
    document, lesson, day = _travelled(_two_towns(minutes="50 minutes"))
    start = day * DAY + lesson["hour"] * 60
    moved = _apply(document, [c.HomeMoved(npc_id=BRINDLE, settlement=GROVE, from_settlement=SQUARE, day=day)])
    assert not L.held_at(_sim(moved), start - 20) and not L.held_at(_sim(moved), start + 90)
    assert set(L.held_at(_sim(moved), start + 30)) == {BRINDLE, ORIK}
    assert [one for one in L.counted(_sim(moved), day + 1) if isinstance(one, c.LessonsCounted)]


def test_a_teacher_who_is_only_away_with_the_hero_has_not_moved() -> None:
    document, lesson, day = _travelled(_two_towns())
    _sim(document)["world_model"]["npcs"][ORIK]["location_id"] = SQUARE
    assert lesson["id"] in lessons(_sim(_apply(document, L.counted(_sim(document), day + 1))))


# -- an asking that nobody goes on with ----------------------------------------------------------------------------------

def test_the_asking_of_one_who_died_or_put_the_wish_aside_holds_nobody(monkeypatch) -> None:
    from app.apps.rpg.foundation.state import kinship as K

    document, _ = _days(_two_towns(), 1, FOUND + 1)
    assert further.asked_now(_sim(document)) == {BRINDLE, ORIK}
    row = nature.row_of(_sim(document), BRINDLE)
    aside = _apply(document, [c.AspirationMoved(npc_id=BRINDLE, id=row["id"], wants=row["wants"], of=row["of"],
                                                state="set_aside", day=FOUND + 2)])
    assert further.asked_now(_sim(aside)) == set() and "asking" not in nature.row_of(_sim(aside), BRINDLE)
    real = K.alive
    monkeypatch.setattr(K, "alive", lambda simulation, npc: npc != BRINDLE and real(simulation, npc))
    assert further.asked_now(_sim(document)) == set()


def test_the_asking_of_one_who_goes_with_the_hero_is_given_up_after_a_while(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import people

    document, _ = _days(_two_towns(), 1, FOUND + 1)
    due, real = nature.row_of(_sim(document), BRINDLE)["asking"]["due"], people.never_picked
    monkeypatch.setattr(people, "never_picked", lambda simulation, **kw: {*real(simulation, **kw), BRINDLE})
    held, seen = _days(document, FOUND + 2, due + further.FOUND_DAYS - 1)
    assert not seen and further.asked_now(_sim(held)) == {BRINDLE, ORIK}
    free, _ = _days(held, due + further.FOUND_DAYS, due + further.FOUND_DAYS)
    row = nature.row_of(_sim(free), BRINDLE)
    assert further.asked_now(_sim(free)) == set() and "asking" not in row and row["state"] == "pursued"


# -- a trouble comes first ---------------------------------------------------------------------------------------------

def test_a_trouble_they_could_answer_holds_the_asking_up_and_is_said_once(monkeypatch) -> None:
    document, _ = _days(_two_towns(), 1, FOUND)
    document = _apply(document, [c.TroubleBegan(trouble=SHORT)])
    assert waiting.waits(_sim(document), BRINDLE, FOUND + 1) == SHORT["id"]
    held, seen = _days(document, FOUND + 1, FOUND + 9)
    assert seen == [(FOUND + 1, BRINDLE, "held_up")]
    assert nature.row_of(_sim(held), BRINDLE)["steps"][-1]["trouble"] == SHORT["id"]
    over = _apply(held, [c.TroubleSettled(trouble_id=SHORT["id"], how="paid", day=FOUND + 9, cause={})])
    assert _days(over, FOUND + 10, FOUND + 13)[1] == [(FOUND + 10, BRINDLE, "asked"), (FOUND + 13, BRINDLE, "agreed")]


def test_the_answer_waits_for_it_too() -> None:
    document, _ = _days(_two_towns(), 1, FOUND + 1)
    held, seen = _days(_apply(document, [c.TroubleBegan(trouble=SHORT)]), FOUND + 2, FOUND + 9)
    assert seen == [(FOUND + 4, BRINDLE, "held_up")] and nature.row_of(_sim(held), BRINDLE)["asking"]["with"] == ORIK


# -- the book ----------------------------------------------------------------------------------------------------------

def test_only_so_many_steps_are_kept_and_their_numbers_go_on() -> None:
    document = _two_towns()
    for n in range(B.STEPS_MOST + 3):
        wish = settled(_sim(document), BRINDLE, 10 + n)
        document = _apply(document, further.stepped(_sim(document), BRINDLE, wish, 10 + n, "refused",
                                                    {"with": f"npc:{n}", "need": "teacher", "about": "masonry"}))
    kept = [one["n"] for one in nature.row_of(_sim(document), BRINDLE)["steps"]]
    assert kept == list(range(4, B.STEPS_MOST + 4))
