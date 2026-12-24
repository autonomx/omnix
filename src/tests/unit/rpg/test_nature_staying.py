"""Staying where a flood or a wildfire has come, and what it stops (docs/rpg/design/living-nature.md, 4.4)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.core.wayside_spots import wayside_id
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.nature import course, staying
from app.apps.rpg.session.turn import nature_stop
from app.apps.rpg.session.turn.planning import PlannedAction, ReadingSlots
from app.apps.rpg.session.turn.resolution import Resolution, resolve_turn
from app.apps.rpg.session.turn.suggestions import suggestions
from app.apps.rpg.session.turn.world_tick import world_tick
from tests.unit.rpg.nature_country import DAY, FORD_ROADS, HOUR, NOON, country, flood, with_flood


def _wait(hours: int, **more: Any) -> PlannedAction:
    return PlannedAction(mechanic="wait", slots=ReadingSlots(wait_minutes=hours * HOUR), **more)


def _simulation(document):
    return document["simulation_state"]


def _hurt(changes) -> int:
    return -sum(change.delta for change in changes if change.type == "hp_changed")


def _burning(here: str = "ford", came: int = NOON, **more: Any):
    return with_flood(country(here=here), flood(*FORD_ROADS, kind="wildfire", closes=came, **more))


# -- what the hours cost ---------------------------------------------------------------------------------------------------
def test_each_fourth_hour_in_a_fire_costs_a_blow_however_the_turns_are_cut() -> None:  # scenario 26
    simulation = _simulation(_burning())
    whole, lines = staying.segment(simulation, before=NOON, after=NOON + 8 * HOUR)
    assert _hurt(whole) >= 4 and len(lines) == 1
    assert _hurt(staying.segment(simulation, before=NOON, after=NOON + 4 * HOUR - 1)[0]) == 0
    parts = [staying.segment(simulation, before=at, after=at + 30)[0]
             for at in range(NOON, NOON + 8 * HOUR, 30)]
    assert sum(map(_hurt, parts)) == _hurt(whole)


def test_a_flood_costs_nothing_nor_does_the_road_nor_the_time_the_player_is_away() -> None:
    water = _simulation(with_flood(country(here="ford"), flood(*FORD_ROADS, closes=NOON)))
    assert staying.segment(water, before=NOON, after=NOON + DAY) == ([], [])
    fire = _simulation(_burning())
    assert staying.segment(fire, before=NOON, after=NOON + DAY, away=True) == ([], [])
    assert staying.segment(fire, before=NOON, after=NOON + DAY, road_until=NOON + DAY) == ([], [])
    assert staying.segment(_simulation(_burning("hill")), before=NOON, after=NOON + DAY) == ([], [])


def test_the_fire_never_takes_the_last_of_the_heros_health_and_ends_with_its_height() -> None:
    document = _burning(opens=NOON + 2 * DAY)
    _simulation(document)["player_state"]["hp"] = 3
    assert _hurt(staying.segment(_simulation(document), before=NOON, after=NOON + DAY)[0]) == 2
    assert staying.segment(_simulation(document), before=NOON + 2 * DAY, after=NOON + 3 * DAY) == ([], [])


def test_a_spot_on_a_burning_road_counts_as_a_taken_place() -> None:
    spot = wayside_id("town", "ford", 500, route="town~ford")
    assert _hurt(staying.segment(_simulation(_burning(spot)), before=NOON, after=NOON + 4 * HOUR)[0])
    other = wayside_id("town", "hill", 500, route="town~hill")
    assert not staying.segment(_simulation(_burning(other)), before=NOON, after=NOON + 4 * HOUR)[0]


def test_the_turns_tick_takes_it_and_says_so() -> None:
    changes, _receipt, seen = world_tick(_burning(), minutes=5 * HOUR, turn_key="turn:3")
    assert _hurt(changes) and any("heat and the smoke" in line for line in seen)


# -- what is cut short -----------------------------------------------------------------------------------------------------
def test_a_long_wait_stops_at_the_first_tick_after_the_water_comes() -> None:  # scenario 7
    document = with_flood(country(here="ford"), flood(*FORD_ROADS, closes=NOON + 5 * HOUR + 3))
    waited = resolve_turn(_wait(12), document, "")
    assert waited.minutes == 5 * HOUR + 10
    assert waited.lines[-1] == "You stop waiting: the water has come up about you."
    elsewhere = resolve_turn(_wait(12), with_flood(country(here="hill"), flood(*FORD_ROADS, closes=NOON + 5 * HOUR)), "")
    assert elsewhere.minutes == 12 * HOUR


def test_a_wait_begun_in_the_water_goes_on_and_a_grave_illness_that_comes_first_stops_it_first() -> None:
    there = with_flood(country(here="ford"), flood(*FORD_ROADS, closes=NOON - HOUR))
    assert resolve_turn(_wait(12), there, "").minutes == 12 * HOUR
    later = with_flood(country(here="ford"), flood(*FORD_ROADS, closes=NOON + 9 * HOUR))
    assert resolve_turn(_wait(12, stop_at=NOON + 3 * HOUR), later, "").minutes == 3 * HOUR
    assert resolve_turn(_wait(12, stop_at=NOON + 11 * HOUR), later, "").minutes == 9 * HOUR


def test_an_event_that_begins_inside_the_wait_is_seen_as_one_already_there(monkeypatch) -> None:
    event = flood(*FORD_ROADS, closes=NOON + 8 * HOUR)
    monkeypatch.setattr(course.Ahead, "new", lambda self, minute: [event] if minute >= event["sign_from"] else [])
    assert resolve_turn(_wait(12), country(here="ford"), "").minutes == 8 * HOUR


def test_a_night_begun_before_the_water_gives_its_share(monkeypatch) -> None:  # scenario 8
    monkeypatch.setattr("app.apps.rpg.rules.wayside.camp_due", lambda *_a, **_k: None)
    night = NOON + 10 * HOUR
    document = with_flood(country(here="ford", minute=night), flood(*FORD_ROADS, closes=night + 2 * HOUR))
    slept = resolve_turn(PlannedAction(mechanic="rest", slots=ReadingSlots(rest="camp")), document, "")
    assert slept.minutes == 2 * HOUR and slept.lines[0] == "You wake after 2 hours: the water has come up about you."
    assert not any(change.type == "rest_taken" and change.location_id == "" for change in slept.changes)


@pytest.mark.parametrize(("closes", "attacked"), [(2, False), (6, True)])
def test_the_earlier_of_a_flood_and_an_attack_ends_a_camps_night(monkeypatch, closes, attacked) -> None:
    from app.apps.rpg.rules import wayside

    monkeypatch.setattr(wayside, "camp_due", lambda *_a, **_k: {"id": "band"})
    monkeypatch.setattr(wayside, "open_encounter", lambda *_a, **_k: ([], ["They come."], 0))
    night = NOON + 10 * HOUR
    document = with_flood(country(here="ford", minute=night), flood(*FORD_ROADS, closes=night + closes * HOUR))
    slept = resolve_turn(PlannedAction(mechanic="rest", slots=ReadingSlots(rest="camp")), document, "")
    assert ("They come." in slept.lines) is attacked


def _with_player(document):
    document["state"].setdefault("player", {})
    return document


def test_a_working_breaks_off_and_nothing_it_takes_is_used_up() -> None:
    from app.apps.rpg.session.turn.working import worked
    from tests.unit.rpg.test_power_workings import SALT, _ready, _salt, _working

    assert SALT.quantity == 6
    document = with_flood(_ready(_with_player(country(here="ford"))), flood(*FORD_ROADS, closes=NOON + 90))
    done = worked(document, _working(), "", turn_key="2")
    assert done.minutes == 90 and "the water has come up about you. Nothing it takes is used up." in done.lines[0]
    assert _salt(reduce(document, done.changes)[0]) == 6


def test_a_rest_of_a_while_is_cut_too() -> None:
    document = with_flood(country(here="ford"), flood(*FORD_ROADS, closes=NOON + 20))
    rested = resolve_turn(PlannedAction(mechanic="rest", slots=ReadingSlots(rest="while")), document, "")
    assert rested.minutes == 20


# -- what is refused, and what is asked first --------------------------------------------------------------------------------
def test_nobody_sleeps_or_works_where_they_know_the_water_is_and_nothing_is_refused_for_what_they_dont_know() -> None:
    known = with_flood(country(here="ford"), flood(*FORD_ROADS), places=("ford",))
    planned = PlannedAction(mechanic="rest", slots=ReadingSlots(rest="camp"))
    slept = resolve_turn(planned, known, "")
    assert slept.refused and slept.lines == ["There is high water at the Ford: this is no place to spend hours."]
    assert not resolve_turn(planned, with_flood(country(here="ford"), flood(*FORD_ROADS)), "").refused
    long = Resolution([], ["Six hours at it."], minutes=6 * HOUR)
    craft = PlannedAction(mechanic="craft")
    assert nature_stop.held_off(craft, known, long).refused
    assert nature_stop.held_off(craft, known, Resolution([], [], minutes=HOUR)).refused is False
    assert not nature_stop.held_off(_wait(6), known, long).refused  # a wait there is allowed, and pays


def test_somebody_on_a_closed_road_they_know_cannot_camp_on_it() -> None:  # scenario 18
    spot = wayside_id("town", "ford", 500, route="town~ford")
    document = with_flood(country(here=spot), flood(*FORD_ROADS), "town~ford")
    slept = resolve_turn(PlannedAction(mechanic="rest", slots=ReadingSlots(rest="camp")), document, "")
    assert slept.refused and "this stretch of the road" in slept.lines[0]


def _with_sign(closes: int = NOON + 8 * HOUR):
    event = flood(*FORD_ROADS, closes=closes)
    document = with_flood(country(here="ford"), event)
    row = {"stage": "sign", "minute": NOON}
    return reduce(document, [c.NatureEventKnown(event_id=event["id"], known={
        **row, "how": "saw", "places": {"ford": dict(row)}, "roads": {}})])[0]


def test_an_act_of_more_than_two_hours_where_the_sign_is_says_so_first_and_goes_on_when_confirmed() -> None:
    document, planned = _with_sign(), PlannedAction(mechanic="work")
    long = Resolution([], ["Six hours at it."], minutes=6 * HOUR)
    asked = nature_stop.asked_first(planned, _reading("work"), document, long)
    assert asked.refused and asked.lines == ["The water is rising here, and this takes hours."]
    action = asked.choices[0].action
    assert action["family"] == "work" and action["confirm_supplies"] is True
    sure = planned.model_copy(update={"confirmed": True})
    assert nature_stop.asked_first(sure, _reading("work"), document, long) is long
    short = Resolution([], [], minutes=2 * HOUR)
    assert nature_stop.asked_first(planned, _reading("work"), document, short) is short
    assert nature_stop.asked_first(planned, _reading("work"), country(here="ford"), long) is long


def _reading(family: str):
    from app.apps.rpg.session.turn.scene import IntentCandidate

    return IntentCandidate(family=family, confidence=1.0, reason="x")


def test_the_choice_is_to_leave_or_to_stay() -> None:
    known = with_flood(country(here="ford"), flood(*FORD_ROADS), *FORD_ROADS, places=("ford",))
    labels = [row.label for row in suggestions(known)]
    assert labels[:1] == ["Leave for The Farm"] or labels[0].startswith("Try to get through the water")
    assert "Stay and wait" in labels
    assert "Stay and wait" not in [row.label for row in suggestions(with_flood(country(here="ford"), flood(*FORD_ROADS)))]
