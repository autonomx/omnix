"""Roads a flood or a wildfire closes (docs/rpg/design/living-nature.md, 4.3 and 4.4; scenarios 4 to 7, 18, 25): walked by
the truth, planned by what the hero knows."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.core.wayside_spots import wayside_id
from app.apps.rpg.rules import checks, lines, rides
from app.apps.rpg.rules.nature import course
from app.apps.rpg.rules.ways import edge_minutes, road_open
from app.apps.rpg.session.turn import travel
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.travel import resolve_travel, way_told
from app.apps.rpg.session.turn.travel_means import TravelResolution
from app.apps.rpg.world.travel_graph import closed_line, travel_graph_for_state
from tests.unit.rpg.nature_country import DAY, FORD_ROADS, HILL_ROADS, HOUR, NOON, country, flood, known_roads, with_flood

ALL = (*FORD_ROADS, *HILL_ROADS)


def _go(document, target="city", **more):
    return resolve_travel(PlannedAction(mechanic="travel", target_id=target, **more), document)


def _edge(document, start, end):
    return next(edge for edge in travel_graph_for_state(document["simulation_state"]).outgoing(start)
                if edge.to_location == end)


def _passed(went):
    return [change.location_id for change in went.changes if change.type == "location_changed"]


# -- one answer, two readings ---------------------------------------------------------------------------------------------
def test_a_road_is_closed_by_truth_for_who_walks_it_and_as_known_for_who_plans() -> None:
    event = flood("town~ford")
    sim = with_flood(country(), event)["simulation_state"]
    edge = _edge({"simulation_state": sim}, "town", "ford")
    assert road_open(edge, sim) == f"closed_by:{event['id']}"
    assert road_open(edge, sim, events="known") == "" == road_open(edge, sim, events="")
    assert road_open(edge, sim, event["high_from"] - 1) == "" == road_open(edge, sim, event["after_from"])
    told = with_flood(country(), event, "town~ford")["simulation_state"]
    assert road_open(edge, told, events="known") == f"closed_by:{event['id']}"


def test_a_boats_way_stays_open_and_a_road_that_is_also_one_is_closed_to_the_walker_only() -> None:
    document = country()
    document["simulation_state"]["world_model"]["routes"][0]["ways"] = ["road", "water"]
    document = with_flood(document, flood("town~ford"))
    edge, sim = _edge(document, "town", "ford"), document["simulation_state"]
    assert road_open(edge, sim).startswith("closed_by:")
    assert road_open(edge, sim, ways=frozenset({"water"})) == ""


def test_what_the_water_left_doubles_the_road_for_the_walker_and_for_the_planner_who_knows() -> None:
    document, route = country(), country()["simulation_state"]["world_model"]["routes"][0]
    event = flood("town~ford", closes=NOON - 3 * DAY, opens=NOON - HOUR)
    sim = with_flood(document, event)["simulation_state"]
    walked, planned = (edge_minutes(sim, route, "ford", NOON, events=whose)[0] for whose in ("truth", "known"))
    assert (walked, planned) == (120, 60)  # scenario 25
    went = _go({**document, "simulation_state": sim}, "ford")
    assert went.minutes == 120 and "slow going" in " ".join(went.lines)


# -- the hero's own way ---------------------------------------------------------------------------------------------------
def test_a_known_flood_on_one_of_two_roads_sends_the_hero_by_the_other() -> None:
    went = _go(with_flood(country(), flood(*FORD_ROADS), "town~ford", "ford~city"))
    assert _passed(went) == ["hill", "city"] and went.minutes == 240


def test_one_road_the_hero_knows_to_be_closed_is_told_with_how_old_the_news_is() -> None:
    document = with_flood(country(), flood("ford~farm"), "ford~farm", minute=NOON - 2 * DAY)
    went = _go(document, "farm")
    assert went.refused and "The road between the Ford and the Farm is under water, as you saw two days ago." in went.lines[0]


def test_a_flood_nobody_told_of_is_planned_through_and_met_where_it_is_seen() -> None:
    document = with_flood(country(here="hill"), flood("ford~farm"))
    said = way_told(document, "farm")
    assert "under water" not in str(said)
    went = _go(document, "farm")
    assert _passed(went)[-1] == "ford" and not went.refused
    assert "is under water" in went.lines[0] and known_roads(went.changes) == {"ford~farm": "height"}


def test_a_flood_met_on_the_way_is_gone_round_where_there_is_a_way() -> None:
    document = country()
    document["simulation_state"]["world_model"]["routes"].append(
        {"id": "ford~hill", "from": "ford", "to": "hill", "travel_time": "1 hours"})
    went = _go(with_flood(document, flood("ford~city")))
    assert _passed(went) == ["ford", "hill", "city"]
    assert any(line.startswith("At the Ford, the road to City is under water") for line in went.lines)


def test_what_is_seen_from_the_start_changes_the_way_at_once() -> None:
    went = _go(with_flood(country(), flood(*FORD_ROADS)))
    assert _passed(went) == ["hill", "city"] and known_roads(went.changes) == {"town~ford": "height"}


def test_a_road_entered_before_it_closed_is_finished_and_one_that_closes_first_stops_the_journey_at_a_place() -> None:
    entered = _go(with_flood(country(), flood("town~ford", closes=NOON + 30)), "ford")
    assert _passed(entered) == ["ford"]
    stopped = _go(with_flood(country(), flood("ford~farm", closes=NOON + 30)), "farm")
    assert _passed(stopped) == ["ford"] and stopped.minutes == 60


def test_a_flood_that_begins_on_the_journeys_own_days_stops_it_the_same(monkeypatch) -> None:
    event = flood("ford~farm", closes=NOON + 30)
    monkeypatch.setattr(course.Ahead, "new", lambda self, minute: [event])
    went = _go(country(), "farm")
    assert _passed(went) == ["ford"] and known_roads(went.changes) == {"ford~farm": "height"}


# -- shut in --------------------------------------------------------------------------------------------------------------
def test_with_every_road_closed_the_hero_may_get_through_at_twice_the_time_and_a_check(monkeypatch) -> None:
    document = with_flood(country(), flood(*ALL))
    refused = _go(document)
    crossings = {choice.action["cross"]: choice for choice in refused.choices}
    assert refused.refused and set(crossings) == {"town~ford", "town~hill"}
    for band, hurt in (("success", False), ("failure", True)):
        monkeypatch.setattr(checks, "check", lambda *_a, band=band, **_k: checks.CheckOutcome([], [], 0, band=band, record={}, rolls=[]))
        went = _go(document, "ford", cross="town~ford")
        assert _passed(went) == ["ford"] and went.minutes == 120
        assert any(change.type == "hp_changed" for change in went.changes) is hurt


def _checked(monkeypatch, band="success"):
    """The checks made, counted, each with one roll to its name."""
    made = []

    def check(*_a, **_k):
        made.append(band)
        return checks.CheckOutcome([], [], 0, band=band, record={}, rolls=({"purpose": "crossing"},))

    monkeypatch.setattr(checks, "check", check)
    return made


@pytest.mark.parametrize(("how", "tells"), [("stopped", "for as far as you come"), ("ill", "for as far as you come"),
                                            ("halted", "for as far as you come"), ("", "step by step")])
def test_a_crossing_pays_its_check_once_as_the_hero_sets_out_on_it(monkeypatch, how, tells) -> None:
    made = _checked(monkeypatch)
    document = with_flood(country(), flood(*ALL))
    walked = TravelResolution([], [], minutes=60, destination="ford", rolls=({"purpose": "on the way"},), **({how: True} if how else {}))
    went = travel._got_through(document, walked, "closed_by:flood|vale|68")
    assert made == ["success"] and tells in " ".join(went.lines)
    assert [roll["purpose"] for roll in went.rolls] == ["on the way", "crossing"]


def test_a_crossing_nobody_can_set_out_on_has_no_check(monkeypatch) -> None:
    made = _checked(monkeypatch)
    monkeypatch.setattr(travel, "_leg", lambda document, counted, *_a, **_k: TravelResolution([counted], [], stopped=True))
    went = _go(with_flood(country(), flood(*ALL)), "ford", cross="town~ford")
    assert not made and went.refused and "You can go no further as you are" in went.lines[0]


def test_nobody_gets_through_a_closed_road_while_another_leads_out() -> None:
    went = _go(with_flood(country(), flood("town~ford"), "town~ford"), "ford", cross="town~ford")
    assert went.refused or _passed(went)[0] == "hill"


def test_a_crossing_of_a_road_open_again_is_an_ordinary_walk() -> None:
    event = flood(*ALL, closes=NOON - 2 * DAY, opens=NOON - HOUR, ends=NOON)
    went = _go(with_flood(country(), event, *ALL, minute=NOON - DAY), "ford", cross="town~ford")
    assert _passed(went) == ["ford"] and went.minutes == 60 and not went.rolls


@pytest.mark.parametrize("end", ["town", "ford"])
def test_somebody_on_the_road_the_water_took_can_go_to_either_end(end) -> None:  # scenario 18
    spot = wayside_id("town", "ford", 0.5)
    went = _go(with_flood(country(here=spot), flood("town~ford"), "town~ford"), end)
    assert not went.refused and _passed(went)[-1] == end


# -- lines and cabs -------------------------------------------------------------------------------------------------------
COACH = {"id": "coach", "name": "The coach", "role": "coach", "ways": ["road"], "home": "town", "stops": ["town", "city"],
         "legs": [list(FORD_ROADS)], "pace": 500, "capacity": 8, "fare": 300, "guards": 500, "meals": False,
         "services": [{"direction": "forward", "departs": 13 * HOUR}]}
CAB = {"id": "cab", "name": "The cab", "role": "cab", "ways": ["road"], "pace": 200, "capacity": 4, "fare": 600, "range": 2}


def _served(*rows):
    document = country()
    model = document["simulation_state"]["world_model"]
    model["travel"] = {**rides.resolved({"genre": "fantasy"}, model),
                       "lines": lines.resolved({"lines": list(rows)}, model, meal=10)}
    return document


def _take(document, line, act, target="city"):
    return resolve_travel(PlannedAction(mechanic="travel", target_id=target, means="line", line_id=line, stop_id=target,
                                        trip_act=act, confirmed=True), document)


@pytest.mark.parametrize(("closes", "arrives"), [(NOON, False), (NOON + 2 * HOUR, True)])
def test_a_coach_waits_for_a_closed_road_and_says_why_but_not_for_one_that_closes_behind_it(closes, arrives) -> None:
    went = _take(with_flood(_served(COACH), flood("ford~city", closes=closes)), "coach", "board")
    told = " ".join(went.lines)
    assert (went.destination == "city") is arrives and ("under water" in told) is not arrives
    assert known_roads(went.changes) == ({} if arrives else {"ford~city": "height"})


def test_a_cab_goes_round_or_does_not_set_out_and_takes_no_fare() -> None:
    round_it = _take(with_flood(_served(CAB), flood("ford~city")), "cab", "call")
    assert round_it.destination == "city" and round_it.minutes > 45
    shut = _take(with_flood(_served(CAB), flood("ford~city", "hill~city")), "cab", "call")
    assert shut.refused and "under water" in shut.lines[0]
    assert {change.type for change in shut.changes} == {"turn_counted", "nature_event_known"}


def test_a_seasons_closure_keeps_its_own_line() -> None:
    document = country()
    document["simulation_state"]["world_model"]["routes"][4]["closed_in"] = ["spring"]
    document = with_flood(document, flood("ford~farm"))
    assert closed_line(_edge(document, "ford", "farm"), document["simulation_state"], "The Farm", NOON)
