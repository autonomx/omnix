"""Doors a coat opens (stealth-and-intrigue.md, section 4, "What dress lets you do"), on the town with Orik's house and
Hilde's smithy of the crime tests."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crime import law as L, trespass
from app.apps.rpg.rules.intrigue import doors, state as S
from app.apps.rpg.rules.intrigue.seen_as import seen_as
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import resolve_turn
from .test_crime_places import HOME, ORIK, SMITHY, SQUARE, _at, _of, _sim

LOOK = "look:dressed:coat"
COUNCIL = "faction:market-road:town-council"


def dressed(place: str = SQUARE, hour: float = 10, *, passes: str = "porter", callers: tuple[str, ...] = ("porter",),
            home: bool = True, knows: tuple[str, ...] = (), wary: tuple[str, ...] = (), hold: str = "strong"
            ) -> dict[str, Any]:
    """The town with the hero in a porter's coat, Orik at home all day (``home``) and his house one porters call at."""
    doc = _at(place, hour)
    world = _sim(doc)["world_model"]
    world["locations"][HOME]["callers"] = list(callers)
    if home:
        row = next(one for one in world["routines"] if one["npc_id"] == ORIK)
        row["schedule"] = [{"from_hour": 0, "to_hour": 6, "location_id": HOME, "activity": "asleep", "state": "asleep"},
                           {"from_hour": 6, "to_hour": 24, "location_id": HOME, "activity": "at home", "state": "awake"}]
    today = L.today(_sim(doc))
    doc, _ = reduce(doc, [
        c.GuiseMade(look=LOOK, kind="dressed", words="a stranger dressed as a porter", passes_for=[passes],
                    items=["coat"], hold=hold, day=today, minute=1),
        c.GuiseWorn(look=LOOK, name="", hold=hold, minute=1),
        *(c.GuiseLooked(npc_id=npc, look=LOOK, seen=B.KNOWS, day=today) for npc in knows),
        *(c.GuiseLooked(npc_id=npc, look=LOOK, seen=B.WARY, day=today) for npc in wary)])
    return doc


def go(doc: dict[str, Any], place: str = HOME, *, key: str = "", **more: Any):
    result = resolve_turn(PlannedAction(mechanic="travel", target_id=place, **more), doc, key)
    return result, reduce(doc, result.changes)[0]


def fooled_all(**more: Any):
    """A turn whose look by Orik takes him in: the roll is seeded by day, so the days are tried."""
    for day in range(60):
        doc = dressed(**more)
        _sim(doc)["environment"]["absolute_minutes"] += day * 1440
        if doors.at_the_door(_sim(doc), HOME, minute=L.now(_sim(doc)) + 2).opened:
            return doc
    raise AssertionError("Orik was never fooled")


@pytest.mark.parametrize("hour,passes,callers,fits,counts", [
    (10, "porter", ("porter",), True, True),
    (20, "porter", ("porter",), True, False),  # a trade calls at a home between eight and six
    (10, "monk", ("porter",), False, False),
    (10, "porter", (), False, False),
])
def test_a_trade_that_calls_there_is_let_in_in_the_places_hours(hour, passes, callers, fits, counts) -> None:
    sim = _sim(dressed(hour=hour, passes=passes, callers=callers))
    assert (doors.fits(sim, HOME), doors.counts(sim, HOME)) == (fits, counts)
    assert not doors.counts(sim, SQUARE)


def test_a_groups_own_dress_opens_its_restricted_door_at_any_hour() -> None:
    doc = dressed(hour=2, passes=COUNCIL, callers=())
    _sim(doc)["world_model"]["locations"][HOME].update(access="restricted", group_id=COUNCIL)
    assert doors.counts(_sim(doc), HOME)
    doc = dressed(hour=2, passes="porter", callers=())
    _sim(doc)["world_model"]["locations"][HOME].update(access="restricted", group_id=COUNCIL)
    assert not doors.counts(_sim(doc), HOME)


def test_all_fooled_the_hero_is_in_on_a_guised_visit_that_is_an_impersonation() -> None:
    went, after = go(fooled_all())
    assert not went.refused and _sim(after)["location_id"] == HOME
    assert trespass.visit(_sim(after))["manner"] == "guised"
    act = _of(went.changes, c.ActCommitted)[0]
    assert act.kind == "impersonation" and act.guise["look"] == LOOK
    assert any("let" in line and "dressed as a porter" in line for line in went.lines)
    assert not _of(went.changes, c.OffenceIdentified) and seen_as(_sim(after), ORIK).fooled


@pytest.mark.parametrize("who", ["knows", "wary"])
def test_one_who_is_not_taken_in_turns_the_hero_away_and_it_is_no_visit(who) -> None:
    went, after = go(dressed(**{who: (ORIK,)}))
    assert _sim(after)["location_id"] == SQUARE and not went.refused  # the walk was made
    assert not _of(went.changes, c.ActCommitted) and not trespass.visit(_sim(after))
    assert not _of(went.changes, c.ExperienceGained) and L.now(_sim(after)) >= L.now(_sim(dressed()))
    assert any("Orik" in line for line in went.lines)


def test_nobody_awake_there_opens_nothing_and_what_the_door_is_is_said() -> None:
    went, after = go(dressed(home=False))  # Orik is out at the square by day
    assert _sim(after)["location_id"] == SQUARE and any(line.startswith("Nobody is there") for line in went.lines)
    assert any("locked" in line for line in went.lines) and not _of(went.changes, c.ActCommitted)


def test_the_players_own_way_in_is_theirs_and_nobody_is_asked_to_be_fooled() -> None:
    went, after = go(dressed(knows=(ORIK,)), entering="open")
    assert _of(went.changes, c.ActCommitted)[0].kind == "trespass" and _sim(after)["location_id"] == HOME


def test_outside_the_hours_the_door_asks_as_for_anybody() -> None:
    went, _ = go(dressed(hour=20))
    assert went.refused and [card.action.get("enter") for card in went.choices] == ["open", "sneak"]


def test_a_longer_way_ends_at_the_last_place_the_hero_may_be_in() -> None:
    went, after = go(dressed(SMITHY, knows=(ORIK,)))
    assert _sim(after)["location_id"] == SQUARE and not went.refused  # through the square to Orik's door


def test_the_map_says_the_coat_in_words_beside_its_refusal() -> None:
    assert "dressed as a porter" in doors.map_line(_sim(dressed(hour=20)), HOME)
    assert doors.map_line(_sim(dressed(callers=())), HOME) == ""


def test_the_worn_look_is_the_one_kept() -> None:
    assert S.worn(_sim(dressed())) == LOOK


def _hall(*lines: dict[str, Any], seen: str = B.KNOWS, minute: int = 7 * 60) -> dict[str, Any]:
    """The passage tests' roads, with the city kept by a house whose coat the hero wears and whose porter looks."""
    from .test_travel_modes_passage import _campaign

    doc = _campaign(*lines, minute=minute, copper=9000)
    world = _sim(doc)["world_model"]
    world["locations"]["city"].update(access="restricted", group_id="house")
    world["npcs"] = {"npc:gate": {"name": "Gate", "group_id": "house", "location_id": "city", "role": "porter"}}
    _sim(doc)["player_state"]["name"] = "Aria"
    return reduce(doc, [
        c.GuiseMade(look=LOOK, kind="dressed", words="a stranger dressed as a servant", passes_for=["house"],
                    items=["coat"], hold="strong", day=1, minute=1),
        c.GuiseWorn(look=LOOK, name="", hold="strong", minute=1),
        c.GuiseLooked(npc_id="npc:gate", look=LOOK, seen=seen, day=1)])[0]


def test_a_cab_turned_away_lets_the_hero_out_where_the_last_road_begins_and_keeps_its_fare() -> None:
    from .test_travel_modes_passage import CAB

    went, after = go(_hall(CAB), "city", means="line", line_id="cab", stop_id="city", trip_act="call")
    assert _sim(after)["location_id"] == "mid" and not went.refused and not _of(went.changes, c.ActCommitted)
    assert _of(went.changes, c.TripClosed)[0].reason == "turned_away" and _of(went.changes, c.PurseChanged)
    assert [change.location_id for change in _of(went.changes, c.LocationChanged)] == ["mid"]
    assert _of(went.changes, c.ExperienceGained)  # a first visit to where they were let out, as by any ride


def test_a_cab_whose_door_lets_the_coat_in_arrives_on_a_guised_visit() -> None:
    from .test_travel_modes_passage import CAB

    went, after = go(_hall(CAB, seen=B.FOOLED), "city", means="line", line_id="cab", stop_id="city", trip_act="call")
    assert _sim(after)["location_id"] == "city" and trespass.visit(_sim(after))["manner"] == "guised"


def test_a_line_with_stops_of_its_own_does_not_count_the_coat_and_asks_first() -> None:
    from .test_travel_modes_passage import COACH

    ride = {"means": "line", "line_id": "coach", "stop_id": "city", "trip_act": "board"}
    hall = _hall(COACH, seen=B.FOOLED)
    assert "locked" in go(hall, "city", **ride)[0].lines[0]  # its lock, first, as on foot
    hall, _ = reduce(hall, [c.LockOpened(target_id="city", until=10 * 1440)])
    went, after = go(hall, "city", **ride)
    assert went.refused and not _of(went.changes, c.LocationChanged) and not _of(went.changes, c.PurseChanged)
    assert [card.action.get("enter") for card in went.choices] == ["open", "sneak"]
    assert all(card.action.get("trip_act") == "board" for card in went.choices)
    boarded, _ = go(hall, "city", entering="open", **ride)
    assert not boarded.refused and _of(boarded.changes, c.TripOpened)
