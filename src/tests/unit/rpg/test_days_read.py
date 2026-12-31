"""What a line that lets days pass is read as (after-hollowmere-plan.md, section 2): the model has no slot for days."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneView
from app.apps.rpg.session.turn.corrections.days import days_said, weeks_rented
from app.apps.rpg.session.turn.intent_line import Line


def _read(text: str, *others: IntentCandidate, family: str = "wait", simulation: dict | None = None, **slots) -> list[IntentCandidate]:
    first = IntentCandidate(family=family, confidence=0.9, slots=ReadingSlots(**slots))
    return days_said.apply(Line({}, simulation or {}, SceneView(()), text, [], [], [], readings=[first, *others]))


@pytest.mark.parametrize(("text", "days"), [
    ("I let three days pass", 3), ("I let a week pass at home", 7), ("We wait here for a couple of days", 2),
    ("I rest for a fortnight", 14), ("I wait a month", 30), ("I stay two more nights", 2), ("I let another day go by", 1),
    ("I rest for 48 hours", 2), ("I wait until the day after tomorrow", 2), ("I let 5 days pass and pay the rent", 5),
    ("I wait 400 days", 366),
])
def test_the_days_a_line_names_are_the_days_asked_for(text: str, days: int) -> None:
    [read] = _read(text, quantity=3)
    assert read.slots.days == days and read.slots.quantity is None and read.slots.days_until == ""


@pytest.mark.parametrize(("text", "what"), [
    ("I wait until the hearing", "hearing"), ("I let the days pass until my trial", "hearing"),
    ("We rest until the archery contest", "contest"), ("I wait until our child is born", "birth"),
    ("I wait till the birth", "birth"), ("I wait until spring", "spring"), ("I let time pass until the start of winter", "winter"),
    ("I wait until the meeting", "meeting"), ("I wait until what I've set going is done", "undertaking"),
])
def test_what_a_line_waits_for_is_what_the_days_go_until(text: str, what: str) -> None:
    [read] = _read(text)
    assert (read.slots.days_until, read.slots.days) == (what, None)


@pytest.mark.parametrize("text", [
    "I rest for a night", "I wait two hours", "I rest until morning", "I rest after two days on the road",
    "It has been a long day. I rest.", "I sleep, for the first time in three days", "I wait half a day", "I sit and wait a while",
    "I rest by the two-day-old fire", "I wait until the rain is over", "I wait where he stood two days ago",
    "I rest; these three days have been hard",
])
def test_a_line_that_only_speaks_of_days_waits_as_it_was_read(text: str) -> None:
    [read] = _read(text, wait_minutes=30)
    assert (read.slots.days, read.slots.days_until, read.slots.wait_minutes) == (None, "", 30)


def test_paying_what_falls_due_goes_with_the_days_and_is_no_act_of_its_own() -> None:
    rent = IntentCandidate(family="own", confidence=0.8, slots=ReadingSlots())
    talk = IntentCandidate(family="talk", target_id="npc:bran", confidence=0.8)
    [read, other] = _read("I let a week pass, pay the rent, and talk to Bran", rent, talk)
    assert (read.slots.days, read.slots.dues, other.family) == (7, "pay", "talk")
    [read, own] = _read("I let a week pass without paying the rent", rent)
    assert (read.slots.days, read.slots.dues, own.family) == (7, "", "own")


def test_the_worlds_own_name_for_a_season_is_the_season() -> None:
    calendar = {"season_names": {"winter": "The Long Dark"}}
    [read] = _read("I wait until the long dark", simulation={"environment": {"calendar": calendar}})
    assert read.slots.days_until == "winter"


@pytest.mark.parametrize(("text", "weeks"), [
    ("I pay Iven for another two weeks of the room", 2), ("I rent the room for a fortnight", 2), ("I rent a room for three nights", 1),
    ("I rent a room", None), ("I rent two rooms", None),
])
def test_the_weeks_a_room_is_taken_for_are_the_ones_said(text: str, weeks: int | None) -> None:
    first = IntentCandidate("own", "npc:iven", 0.8, slots=ReadingSlots(holding="rent_room", quantity=2))
    read = weeks_rented.apply(Line({}, {}, SceneView(()), text, [], [], [], readings=[first]))
    assert read[0].slots.quantity == weeks
