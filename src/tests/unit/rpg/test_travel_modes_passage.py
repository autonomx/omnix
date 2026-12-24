"""Travel modes phase 2 (docs/rpg/design/travel-modes.md, sections 3, 10 and 19): lines, departures, fares, trips,
their staleness and refunds, the one event, and a ride taken in one turn."""
from __future__ import annotations

from copy import deepcopy

import pytest

from app.apps.rpg.foundation.state.changes import TripOpened
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import lines, passage, rides

COACH = {"id": "coach", "name": "The Valley coach", "role": "coach", "ways": ["road"], "home": "town",
         "stops": ["town", "mid", "city"], "legs": [["town~mid"], ["mid~city"]], "pace": 500, "capacity": 8,
         "fare": 300, "guards": 500, "meals": False,
         "services": [{"direction": "forward", "departs": 8 * 60}, {"direction": "back", "departs": 9 * 60}]}
BOAT = {"id": "ferry", "name": "The ferry", "role": "boat", "ways": ["water"], "home": "town",
        "stops": ["town", "isle"], "legs": [["town~isle"]], "pace": 1000, "capacity": 10, "fare": 300,
        "ride_fare_k": 500, "ride_space": 8, "guards": 300,
        "services": [{"direction": "forward", "departs": 10 * 60, "every_days": 7, "first_day": 0},
                     {"direction": "back", "departs": 14 * 60, "every_days": 7, "first_day": 0}]}
CAB = {"id": "cab", "name": "The cab", "role": "cab", "ways": ["road"], "pace": 200, "capacity": 4, "fare": 600,
       "range": 2}


def _model(*line_rows: dict) -> dict:
    return {
        "start_location_id": "town",
        "locations": {
            "town": {"name": "Town", "region_id": "r1", "land": {"kind": "town", "size": "town", "settlement": "town"}},
            "mid": {"name": "Mid", "region_id": "r1"},
            "city": {"name": "City", "region_id": "r2"},
            "isle": {"name": "Isle", "region_id": "r1"},
        },
        "routes": [{"from": "town", "to": "mid", "travel_time": "6 hours"},
                   {"from": "mid", "to": "city", "travel_time": "10 hours"},
                   {"from": "town", "to": "isle", "travel_time": "2 hours", "ways": ["water"]}],
        "travel_authored": {"lines": list(line_rows)},
    }


def _world(*line_rows: dict) -> dict:
    model = _model(*line_rows)
    travel = rides.resolved({"genre": "fantasy"}, model)
    travel["lines"] = lines.resolved({"lines": list(line_rows)}, model, meal=10)
    return {**model, "travel": travel}


def _campaign(*line_rows: dict, copper: int = 2000, minute: int = 7 * 60) -> dict:
    purse = {"gold": 0, "silver": 0, "copper": copper}
    return {
        "manifest": {"turn_count": 2}, "state": {"turn_count": 2, "world": {}},
        "runtime_state": {"current_scene": {}},
        "simulation_state": {
            "world_model": _world(*line_rows), "tick": 3, "environment": {"absolute_minutes": minute},
            "survival": {"enabled": False},
            "player_state": {"location_id": "town", "currency": purse,
                             "inventory_state": {"currency": purse, "items": []}, "party_state": {"companions": []}},
        },
    }


# -- lines: bands, legs, validation (sections 3 and 19) --------------------------------------------------------------
def test_a_line_inside_its_bands_with_joined_legs_is_valid() -> None:
    assert lines.out_of_band(COACH, lines.routes_of(_model())) == []
    assert lines.findings({"lines": [COACH, BOAT]}, _model()) == []


def test_validation_refuses_a_figure_outside_its_band_broken_legs_and_a_water_route_with_no_line() -> None:
    routes = lines.routes_of(_model())
    assert any("pace" in why for why in lines.out_of_band({**COACH, "pace": 900}, routes))
    assert any("does not go on" in why for why in lines.out_of_band({**COACH, "legs": [["mid~city"], ["town~mid"]]},
                                                                     routes))
    assert any("allows none" in why for why in lines.out_of_band({**COACH, "stops": ["town", "isle"],
                                                                  "legs": [["town~isle"]]}, routes))
    assert lines.findings({"lines": [COACH]}, _model()) == ["travel_route_without_line:town~isle"]
    assert any("berths" in why for why in lines.out_of_band({**BOAT, "berths": 20, "capacity": 10}, routes))


def test_a_one_way_route_cannot_be_run_against_its_way() -> None:
    model = _model()
    model["routes"][0]["one_way"] = True
    model["routes"][0]["from"], model["routes"][0]["to"] = "mid", "town"
    model["routes"][0]["id"] = "down"
    assert any("one way" in why for why in lines.out_of_band({**COACH, "legs": [["down"], ["mid~city"]]},
                                                             lines.routes_of(model)))


def test_two_services_giving_one_instance_are_refused() -> None:
    twice = {**COACH, "services": [{"direction": "forward", "departs": 480},
                                   {"direction": "forward", "departs": 480, "every_days": 7, "first_day": 3}]}
    assert any("two departures" in why for why in lines.out_of_band(twice, lines.routes_of(_model())))
    apart = {**COACH, "services": [{"direction": "forward", "departs": 480, "every_days": 2, "first_day": 0},
                                   {"direction": "forward", "departs": 480, "every_days": 2, "first_day": 1}]}
    assert lines.out_of_band(apart, lines.routes_of(_model())) == []


def test_a_day_line_too_long_for_its_day_and_meals_dearer_than_the_fare_are_refused() -> None:
    routes = lines.routes_of({**_model(), "routes": [{"from": "town", "to": "mid", "travel_time": "40 hours"},
                                                     {"from": "mid", "to": "city", "travel_time": "1 hours"}]})
    assert any("longer than a day line's day" in why for why in lines.out_of_band(COACH, routes))
    short = {**COACH, "stops": ["town", "mid"], "legs": [["town~mid"]], "meals": True, "fare": 150}
    assert any("meals cost more" in why  # 0.15 x 10 x 6 hours = 9 copper; one meal of 10
               for why in lines.out_of_band(short, lines.routes_of(_model()), meal=10))
    assert not any("meals" in why for why in lines.out_of_band({**short, "fare": 300}, lines.routes_of(_model()),
                                                               meal=10))


# -- published times (section 10) -----------------------------------------------------------------------------------
def test_computed_calls_lay_a_day_line_over_its_night_stop_and_ignore_the_time_pace() -> None:
    line = lines.resolved({"lines": [COACH]}, _model(), meal=10)[0]
    calls = line["services"][0]["calls"]
    # 6 hours at x0.5 = 180 minutes; 10 hours at x0.5 = 300 minutes: from 8:00, Mid at 11:00, City at 16:10
    assert [(call["stop"], call["arrive"], call["leave"]) for call in calls] == [
        ("town", 0, 0), ("mid", 180, 190), ("city", 490, 490)]
    late = lines.computed_calls(line, "forward", 15 * 60)  # 15:00 + 180 = 18:00, then 300 more would pass 20:00
    assert late[1]["arrive"] == 180 and late[1]["leave"] == 1440 - 18 * 60 + 6 * 60 + 180  # the next morning at 6:00
    assert late[2]["arrive"] == late[1]["leave"] + 300
    back = line["services"][1]["calls"]
    assert [call["stop"] for call in back] == ["city", "mid", "town"]


def test_the_next_departure_daily_weekly_and_across_midnight() -> None:
    line = lines.resolved({"lines": [COACH]}, _model(), meal=10)[0]
    first = lines.next_departure(line, "forward", "town", "city", 7 * 60)
    assert (first.day, first.leaves, first.arrives) == (0, 480, 480 + 490)
    assert lines.next_departure(line, "forward", "town", "city", 481).day == 1  # just missed: tomorrow's
    at_mid = lines.next_departure(line, "forward", "mid", "city", 0)
    assert at_mid.leaves == 480 + 190
    ferry = lines.resolved({"lines": [BOAT]}, _model(), meal=10)[0]
    weekly = lines.next_departure(ferry, "forward", "town", "isle", 2 * 1440)
    assert weekly.day == 7 and weekly.leaves == 7 * 1440 + 600


def test_a_line_serves_both_stops_in_a_direction_it_runs() -> None:
    line = lines.resolved({"lines": [COACH]}, _model(), meal=10)[0]
    assert lines.serves(line, "town", "city") == "forward" and lines.serves(line, "city", "mid") == "back"
    assert lines.serves(line, "town", "isle") == ""
    one_way = lines.resolved({"lines": [{**COACH, "services": [COACH["services"][0]]}]}, _model(), meal=10)[0]
    assert lines.serves(one_way, "city", "town") == ""


def test_the_fare_is_reckoned_once_and_rounded_once() -> None:
    line = lines.resolved({"lines": [BOAT]}, _model(), meal=10)[0]  # 0.3 meals a walking hour, a meal 10 copper
    assert lines.fare(line, 120, 1) == 6  # 0.3 x 10 x 2 hours
    assert lines.fare(line, 120, 3) == 18
    assert lines.fare(line, 120, 1, ride_size=3) == 15  # 6 x (1 + 0.5 x 3)
    assert lines.fare(line, 10, 1) == 1  # 0.5 copper, half up, at least 1
    assert lines.fare(line, 1, 1) == 1


# -- trips: staleness and refunds (section 10) ----------------------------------------------------------------------
def _trip(**fields: object) -> dict:
    return {"trip_id": "t1", "line_id": "coach", "instance": {"direction": "forward", "day": 0, "departs": 480},
            "from": "town", "to": "city", "at": {"stop": "town"}, "status": "overnight", "delay_minutes": 0,
            "next_departure": 600, "heads": ["hero"], "rides": [], "berths": [], "event": {"kind": ""},
            "paid": 100, "meals_paid": 20, "fare_minutes": 960, "fare_minutes_travelled": 360, **fields}


def _open(document: dict, trip: dict) -> dict:
    return reduce(document, [TripOpened(trip=trip)])[0]


def test_an_overnight_trip_is_missed_once_its_departure_has_gone() -> None:
    document = _open(_campaign(COACH), _trip())
    simulation = document["simulation_state"]
    assert passage.stale(simulation, 600) == "" and passage.stale(simulation, 601) == "missed"
    changes, said = passage.closed(simulation, "missed")
    assert [change.type for change in changes] == ["trip_closed"] and "left without you" in said[0]


def test_an_interrupted_trip_lapses_thirty_minutes_after_its_event_ended() -> None:
    trip = _trip(status="interrupted", at={"place": "town"}, event={"kind": "holdup"})
    simulation = _open(_campaign(COACH), trip)["simulation_state"]
    assert passage.stale(simulation, 10_000) == ""  # the hold-up not over (a fight may run long)
    trip["event"]["resolved_at"] = 900
    simulation = _open(_campaign(COACH), trip)["simulation_state"]
    assert passage.stale(simulation, 930) == "" and passage.stale(simulation, 931) == "lapsed"


def test_a_held_trip_refunds_the_unused_share_of_what_the_line_kept_when_given_up_or_left() -> None:
    trip = _trip(status="held")
    assert passage.refund(trip) == 50  # (100 - 20) x (960 - 360) / 960
    simulation = _open(_campaign(COACH), trip)["simulation_state"]
    changes, _ = passage.closed(simulation, "given_up")
    assert changes[1].delta_copper == 50 and changes[1].counterparty == "line:coach"
    gone = deepcopy(simulation)
    gone["player_state"]["location_id"] = "mid"
    assert passage.stale(gone, 0) == "left"
    assert passage.closed(gone, "left")[0][1].delta_copper == 50
    assert len(passage.closed(_open(_campaign(COACH), _trip())["simulation_state"], "missed")[0]) == 1  # no refund


def test_the_refund_is_never_capped_and_never_below_nothing() -> None:
    assert passage.refund(_trip(paid=10_000, meals_paid=0, fare_minutes_travelled=0)) == 10_000
    assert passage.refund(_trip(fare_minutes_travelled=960)) == 0
    assert passage.refund(_trip(meals_paid=500)) == 0


# -- the one event (section 10) -------------------------------------------------------------------------------------
def _decided(document: dict, trip_id: str, line: dict, destination: str = "city") -> dict:
    simulation = document["simulation_state"]
    resolved = lines.line_of(simulation, line["id"])
    _, legs = lines.journey(resolved, "forward", "town", destination)
    return passage.decided(simulation, resolved, legs, destination, trip_id)


def _deck(document: dict, region: str, *kinds: str) -> dict:
    document = deepcopy(document)
    cards = [{"card_id": f"{region}:{kind}", "kind": kind, "title": kind, "told": f"A {kind}.",
              "strangers": [{"name": "Someone", "calling": "rover", "line": "Someone on the road."}]}
             for kind in kinds]
    document["simulation_state"]["wayside"] = {"deck": {region: cards}}
    return document


def test_no_hostile_card_means_no_hold_up_and_a_sea_voyage_never_has_one() -> None:
    document = _campaign(COACH, BOAT)
    assert {_decided(document, f"t{n}", COACH)["kind"] for n in range(60)} <= {"", "traveller"}
    stocked = _deck(document, "r1", "hostile")
    assert {_decided(stocked, f"t{n}", BOAT, "isle")["kind"] for n in range(60)} <= {"", "traveller"}


def test_the_kind_rolls_three_outcomes_and_a_hold_up_only_on_an_eligible_edge() -> None:
    document = _deck(_deck(_campaign(COACH), "r1", "hostile"), "r2", "traveller")
    document["simulation_state"]["wayside"]["deck"]["r1"] = [
        {"card_id": "r1:hostile", "kind": "hostile", "title": "Bandits", "told": "Bandits.",
         "strangers": [{"name": "Bandit", "calling": "bandit", "line": "A bandit."}]}]
    document["simulation_state"]["wayside"]["deck"]["r2"] = [
        {"card_id": "r2:traveller", "kind": "traveller", "title": "A pilgrim", "told": "A pilgrim.",
         "strangers": [{"name": "Pilgrim", "calling": "pilgrim", "line": "A pilgrim."}]}]
    seen = [_decided(document, f"trip{n}", COACH) for n in range(400)]
    kinds = {row["kind"] for row in seen}
    assert kinds == {"", "holdup", "traveller"}
    for row in seen:
        if row["kind"] == "holdup":
            assert row["region"] == "r1" and row["leg"] == 0 and 0 < row["share"] < 1000
    assert _decided(document, "same", COACH) == _decided(document, "same", COACH)  # seeded: never a second chance


def test_chances_past_one_are_scaled_to_sum_to_one(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules import wayside

    monkeypatch.setitem(wayside.BASE_CHANCE, "hostile", 90)
    monkeypatch.setitem(wayside.BASE_CHANCE, "traveller", 90)
    document = _deck(_campaign(COACH), "r1", "hostile", "traveller")
    document["simulation_state"]["wayside"]["deck"]["r2"] = document["simulation_state"]["wayside"]["deck"]["r1"]
    assert {_decided(document, f"t{n}", COACH)["kind"] for n in range(80)} == {"holdup", "traveller"}


# -- a ride taken in one turn (section 10) --------------------------------------------------------------------------
from app.apps.rpg.foundation.state.changes import RideAdded  # noqa: E402
from app.apps.rpg.rules import wayside  # noqa: E402
from app.apps.rpg.rules.environment.calendar import derive_calendar_state  # noqa: E402
from app.apps.rpg.session.turn.planning import PlannedAction  # noqa: E402
from app.apps.rpg.session.turn.travel import resolve_travel  # noqa: E402


def _take(document: dict, line_id: str, stop: str, **fields: object) -> object:
    return resolve_travel(PlannedAction(mechanic="travel", target_id=stop, means="line", line_id=line_id, stop_id=stop,
                                        trip_act=fields.pop("trip_act", "board"), **fields), document)


def _after(document: dict, went: object) -> dict:
    """The document after the turn: its changes, and the clock moved on as the world tick does."""
    done = reduce(document, went.changes)[0]
    done["simulation_state"]["environment"]["absolute_minutes"] += went.minutes
    return done


def _purse(document: dict) -> int:
    from app.apps.rpg.rules.economy.trade import purse

    return purse(document["simulation_state"])


def _here(document: dict) -> str:
    return document["simulation_state"]["player_state"]["location_id"]


def _no_event(monkeypatch: pytest.MonkeyPatch, event: dict | None = None) -> None:
    monkeypatch.setattr(passage, "decided", lambda *args, **kwargs: dict(event or {"kind": ""}))


def test_take_a_coach_wait_pay_ride_and_arrive_in_one_turn(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch)
    document = _campaign(COACH)
    went = _take(document, "coach", "city")
    assert not went.refused, went.lines
    assert went.minutes == 60 + 490 and went.destination == "city"  # the hour's wait, then 8:00 to 16:10
    assert any("passes Mid" in line for line in went.lines)
    done = _after(document, went)
    assert _here(done) == "city" and _purse(document) - _purse(done) == 48  # 0.3 x 10 x 16 walking hours
    assert passage.trip_of(done["simulation_state"]) == {}
    assert done["simulation_state"]["passage"]["closed"][-1]["reason"] == "arrived"


def test_a_long_wait_is_asked_first_and_a_weekly_service_days_off_is_refused_with_the_date(
        monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch)
    asked = _take(_campaign(COACH, minute=0), "coach", "city")
    assert asked.refused and asked.choices and asked.choices[0].action["confirm_supplies"] is True
    assert not _take(_campaign(COACH, minute=0), "coach", "city", confirmed=True).refused
    far = _take(_campaign(BOAT, minute=2 * 1440), "ferry", "isle")
    assert far.refused and "leaves in 5 days" in far.lines[0]


def test_a_party_too_big_goods_that_will_not_fit_and_a_short_purse_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch)
    crowd = _campaign({**COACH, "capacity": 4})
    crowd["simulation_state"]["player_state"]["party_state"]["companions"] = [
        {"npc_id": f"npc:{n}", "name": f"Member {n}"} for n in range(4)]
    assert "your party is 5" in _take(crowd, "coach", "city").lines[0]
    from app.apps.rpg.rules.economy import carrying

    monkeypatch.setattr(carrying, "load", lambda simulation: 11)  # a coach takes 10 bulk a person
    assert "takes 10" in _take(_campaign(COACH), "coach", "city").lines[0]
    monkeypatch.undo()
    _no_event(monkeypatch)
    poor = _take(_campaign(COACH, copper=10), "coach", "city")
    assert poor.refused and "The fare to City is" in poor.lines[0]


def test_a_day_line_stops_for_the_night_and_goes_on_next_morning_or_is_missed(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch)
    late = {**COACH, "services": [{"direction": "forward", "departs": 15 * 60}]}
    document = _campaign(late, minute=15 * 60)
    went = _take(document, "coach", "city")
    assert not went.refused and went.destination == "mid" and went.minutes == 180
    night = _after(document, went)
    trip = passage.trip_of(night["simulation_state"])
    assert trip["status"] == "overnight" and trip["next_departure"] == 1440 + 6 * 60
    assert _here(night) == "mid"
    on = _take(night, "coach", "city", trip_act="go_on")
    assert not on.refused and on.destination == "city"
    assert on.minutes == (1440 + 360 - 18 * 60) + 300  # slept to 6:00, then the last leg
    missed = deepcopy(night)
    missed["simulation_state"]["environment"]["absolute_minutes"] = 1440 + 6 * 60 + 1
    refused = _take(missed, "coach", "city", trip_act="go_on")
    assert refused.refused and "left at 6:00" in refused.lines[0]
    assert passage.trip_of(reduce(missed, refused.changes)[0]["simulation_state"]) == {}


def test_a_seasonal_closure_holds_the_trip_at_the_stop_before_it_and_giving_up_refunds(
        monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch)
    document = _campaign(COACH)
    season = derive_calendar_state(8 * 60 + 190, {})["season_id"]
    document["simulation_state"]["world_model"]["routes"][1]["closed_in"] = [season]
    went = _take(document, "coach", "city")
    assert not went.refused and went.destination == "mid"
    held = _after(document, went)
    trip = passage.trip_of(held["simulation_state"])
    assert trip["status"] == "held" and trip["fare_minutes_travelled"] == 360
    back = _take(held, "coach", "city", trip_act="give_up")
    assert not back.refused
    refund = next(change for change in back.changes if change.type == "purse_changed")
    assert refund.delta_copper == 30 and refund.counterparty == "line:coach"  # 48 x (960 - 360) / 960


def _bandits(document: dict) -> dict:
    document = deepcopy(document)
    document["simulation_state"]["wayside"] = {"deck": {"r1": [
        {"card_id": "r1:bandits", "kind": "hostile", "title": "Bandits", "told": "Bandits block the road.",
         "strangers": [{"name": "Rook", "calling": "bandit", "line": "A bandit."}]}]}}
    return document


def test_a_hold_up_stops_the_coach_and_the_guards_leave_when_it_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch, {"kind": "holdup", "leg": 0, "edge": 0, "share": 500, "region": "r1"})
    document = _bandits(_campaign(COACH))
    went = _take(document, "coach", "city")
    assert not went.refused and went.destination.startswith("wayside:")
    stopped = _after(document, went)
    trip = passage.trip_of(stopped["simulation_state"])
    assert trip["status"] == "interrupted" and trip["at"]["share"] == 500
    encounter = wayside.encounter_of(stopped["simulation_state"])
    assert encounter["shape"] == "holdup" and len(encounter["guards"]) == 2  # half_up(0.5 x 4)
    assert passage.stale(stopped["simulation_state"], 10_000) == ""  # not over yet
    aside = wayside.act(stopped["simulation_state"], "stand_aside", turn_key="9")
    resolved = next(change for change in aside.changes if change.type == "trip_event_resolved")
    ended = next(change for change in aside.changes if change.type == "encounter_ended")
    assert set(encounter["guards"]) <= set(ended.gone)
    after = reduce(stopped, aside.changes)[0]
    assert passage.stale(after["simulation_state"], resolved.resolved_at + 30) == ""
    assert passage.stale(after["simulation_state"], resolved.resolved_at + 31) == "lapsed"
    on = _take(after, "coach", "city", trip_act="rejoin")
    assert not on.refused and on.destination == "city"
    assert not any(change.type == "encounter_opened" for change in on.changes)  # never a second event


def test_rejoining_before_choosing_stands_aside_first(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch, {"kind": "holdup", "leg": 0, "edge": 0, "share": 500, "region": "r1"})
    document = _bandits(_campaign(COACH))
    stopped = _after(document, _take(document, "coach", "city"))
    on = _take(stopped, "coach", "city", trip_act="rejoin")
    assert not on.refused
    types = [change.type for change in on.changes]
    assert "encounter_ended" in types and "trip_event_resolved" in types and on.destination == "city"


def test_paying_the_toll_and_helping_the_guards(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch, {"kind": "holdup", "leg": 0, "edge": 0, "share": 500, "region": "r1"})
    document = _bandits(_campaign(COACH))
    stopped = _after(document, _take(document, "coach", "city"))
    paid = wayside.act(stopped["simulation_state"], "pay", turn_key="9")
    assert not paid.refused and paid.changes[0].delta_copper < 0
    helped = wayside.act(stopped["simulation_state"], "help", turn_key="9")
    assert not helped.refused and helped.fought
    assert not any(change.type == "trip_event_resolved" for change in helped.changes)  # the fight's end says when


def test_a_fellow_passenger_gets_off_with_the_hero(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch, {"kind": "traveller", "region": "r2"})
    document = deepcopy(_campaign(COACH))
    document["simulation_state"]["wayside"] = {"deck": {"r2": [
        {"card_id": "r2:pilgrim", "kind": "traveller", "title": "A pilgrim", "told": "A pilgrim gets off with you.",
         "strangers": [{"name": "Ada Venn", "calling": "pilgrim", "line": "A pilgrim."}]}]}}
    went = _take(document, "coach", "city")
    done = _after(document, went)
    encounter = wayside.encounter_of(done["simulation_state"])
    assert encounter["place"] == "city" and encounter["kind"] == "traveller"


def test_a_cab_comes_where_it_is_called_and_goes_within_its_range() -> None:
    from app.apps.rpg.session.turn.passage_ride import line_choices

    document = _campaign(CAB, minute=10 * 60)
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="mid", means="line", line_id="cab",
                                        stop_id="mid", trip_act="call"), document)
    assert not went.refused and went.destination == "mid"
    assert went.minutes == 15 + 72  # it comes in 15 minutes; 6 hours at x0.2
    done = _after(document, went)
    assert _purse(document) - _purse(done) == 36 and passage.trip_of(done["simulation_state"]) == {}
    short = deepcopy(document)
    short["simulation_state"]["world_model"]["travel"]["lines"][0]["range"] = 1
    too_far = resolve_travel(PlannedAction(mechanic="travel", target_id="city", means="line", line_id="cab",
                                           stop_id="city", trip_act="call"), short)
    assert too_far.refused and too_far.lines == ["City is further than The cab goes; on the way there it goes as far as Mid."]
    assert [card.action["stop_id"] for card in line_choices(short, ("mid", "city"))] == ["mid"]  # no card it refuses


def test_rides_board_within_ride_space_and_the_rest_wait_at_the_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch)
    document = _campaign(BOAT, minute=9 * 60)
    figures = rides.definition_of(document["simulation_state"], "riding_horse")
    made = [RideAdded(item_id=f"carry:riding_horse:{n}", name=figures["name"], definition_id="carry:riding_horse",
                      number=n, fields={"ride": "riding_horse", "place": "with_party"}) for n in (1, 2, 3)]
    document = reduce(document, made)[0]
    went = _take(document, "ferry", "isle")
    assert not went.refused, went.lines
    moved = [change for change in went.changes if change.type == "ride_moved"]
    assert [change.item_id for change in moved] == ["carry:riding_horse:3"]  # 3 + 3 fit in 8; the third waits
    assert moved[0].place == "parked" and moved[0].place_id == "town"
    assert any("stays at Town" in line for line in went.lines)


def test_reading_the_line_words_boards_the_named_line_and_passage_is_never_bought_unasked(
        monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.intent.reading import ReadingSlots

    _no_event(monkeypatch)
    document = _campaign(COACH)
    walked = resolve_travel(PlannedAction(mechanic="travel", target_id="mid", confirmed=True), document)
    assert not any(change.type == "trip_opened" for change in walked.changes)
    took = resolve_travel(PlannedAction(mechanic="travel", target_id="city", confirmed=True,
                                        slots=ReadingSlots(by="the coach")), document)
    assert any(change.type == "trip_opened" for change in took.changes)
    nowhere = resolve_travel(PlannedAction(mechanic="travel", target_id="isle", slots=ReadingSlots(by="the coach")),
                             document)
    assert nowhere.refused and "does not go" in nowhere.lines[0]


def test_going_on_to_a_place_with_no_passage_held_is_the_road_there() -> None:
    """"I keep on to the station", read as going on with a passage: with none held, the hero walks on."""
    document = _campaign()
    on = resolve_travel(PlannedAction(mechanic="travel", target_id="mid", means="line", trip_act="go_on",
                                      confirmed=True), document)
    assert not on.refused and _here(_after(document, on)) == "mid"
    nothing = resolve_travel(PlannedAction(mechanic="travel", target_id="", means="line", trip_act="go_on"), document)
    assert nothing.refused and nothing.lines == ["You have no passage to go on with."]


def test_the_tick_closes_a_stale_trip_and_cards_offer_the_lines() -> None:
    from app.apps.rpg.session.turn.passage_ride import line_choices, trip_choices

    document = _open(_campaign(COACH), _trip(at={"stop": "town"}))
    assert passage.lapse(document["simulation_state"], after=601)[0][0].type == "trip_closed"
    assert [card.action["trip_act"] for card in trip_choices(document)] == ["go_on"]
    cards = line_choices(_campaign(COACH))
    assert [card.action["stop_id"] for card in cards] == ["mid", "city"]
    assert cards[0].label.startswith("Take The Valley coach to Mid (leaves 8:00")


# -- the map, the upgrade and world validation (sections 11, 14 and 19) ---------------------------------------------
def test_a_cab_named_with_no_act_is_called_and_a_scheduled_line_boarded(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch)
    called = resolve_travel(PlannedAction(mechanic="travel", target_id="mid", means="line", line_id="cab",
                                          stop_id="mid"), _campaign(CAB, minute=10 * 60))
    assert not called.refused and called.minutes == 15 + 72
    boarded = resolve_travel(PlannedAction(mechanic="travel", target_id="mid", means="line", line_id="coach",
                                           stop_id="mid", confirmed=True), _campaign(COACH))
    assert any(change.type == "trip_opened" for change in boarded.changes)


def test_the_map_offers_the_cards_ways_to_a_place_and_draws_the_scheduled_lines() -> None:
    from app.apps.rpg.edge.api.feature_routes.rpg_map_routes import _map_lines
    from app.apps.rpg.session.turn.suggestions import travel_means

    document = _campaign(COACH, CAB)
    to_city = travel_means(document, "city")
    assert {"means": "line", "line_id": "coach", "trip_act": "board"}.items() <= to_city[0].items()
    assert to_city[0]["label"].startswith("Take The Valley coach to City")
    assert [row.get("trip_act") for row in to_city] == ["board", "call"]  # the coach stops there; a cab goes anywhere
    assert [row["line_id"] for row in travel_means(document, "mid")] == ["coach", "cab"]
    assert _map_lines(document) == [{"id": "coach", "name": "The Valley coach", "role": "coach", "way": "road",
                                     "stops": ["town", "mid", "city"]}]  # a cab is not drawn


def test_the_upgrade_gives_a_campaign_the_shipped_lines_its_world_has_the_places_and_roads_for(
        monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.economy import markets
    from app.apps.rpg.session.upgrades import travel_rides

    elsewhere = {**COACH, "id": "elsewhere", "stops": ["town", "nowhere"], "legs": [["town~nowhere"]]}
    monkeypatch.setattr(travel_rides, "_bundle_lines", lambda: [COACH, BOAT, elsewhere])
    world = _model()
    assert [line["id"] for line in travel_rides.lines_for(world)] == ["coach", "ferry"]
    book = markets.open_lines(_world(COACH), {})
    held = book["holders"][lines.holder_of(COACH)]
    # ten fares of its longest journey for one: 16 walking hours at 0.3 meals of 10 copper is 48 copper a fare
    assert held["cash"] == 10 * lines.fare(_world(COACH)["travel"]["lines"][0], 16 * 60, 1) == 480
    assert markets.open_lines(_world(COACH), book) == book  # opened once


def _released(revision: dict, travel: dict | None = None) -> list[str]:
    from types import SimpleNamespace

    from app.apps.rpg.genesis.worlds.published_world_setup import published_locations, published_routes

    canon = {**revision["canon"], **({"travel": travel} if travel is not None else {})}
    locations = published_locations(canon, revision["topology"], revision["entity_manifest"].get("locations") or ())
    routes = published_routes(SimpleNamespace(topology=revision["topology"]), canon, locations)
    return lines.findings(canon.get("travel") or {}, {"routes": routes})


def test_the_shipped_bundles_lines_pass_world_validation() -> None:
    import importlib.util
    import json
    from pathlib import Path

    from app.apps.rpg.genesis.worlds.world_bundle import parse_world_bundle_archive
    from app.apps.rpg.genesis.worlds.world_source import build_bundle, with_progression_tree

    root = Path(__file__).resolve().parents[4] / "resources" / "examples" / "rpg" / "world-bundles"
    starter = root / "the-market-road"
    source = json.loads((starter / "world.source.json").read_text(encoding="utf-8"))
    built = parse_world_bundle_archive(build_bundle(with_progression_tree(source, starter / "progression-tree.json")))
    revision = built.payload.world_revisions[-1]["document"]
    assert [line["id"] for line in revision["canon"]["travel"]["lines"]] == ["frost-haven-coach"]
    assert _released(revision) == []
    # Aurelia's lines as its source bundle publishes them (author_play_sections.py wrote them into its canon).
    spec = importlib.util.spec_from_file_location("aurelia_materialize", root / "aurelia-echoes-beyond-the-gate" /
                                                  "materialize.py")
    assert spec is not None and spec.loader is not None
    materialize = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(materialize)
    source_bundle = materialize._source_bundle(root / "aurelia-echoes-beyond-the-gate")
    revision = parse_world_bundle_archive(source_bundle).payload.world_revisions[-1]["document"]
    assert [line["id"] for line in revision["canon"]["travel"]["lines"]] == ["ember-road-caravan"]
    assert _released(revision) == []
    # Vesper-9's cab: no legs, only its bands.
    vesper = json.loads((root / "vesper-9-city-of-borrowed-minds" / "play-sections.json").read_text(encoding="utf-8"))
    assert [lines.out_of_band(line, {}, meal=10) for line in vesper["travel"]["lines"]] == [[]]
    # And a line on a road the world does not have is refused.
    broken = {"lines": [{**revision["canon"]["travel"]["lines"][0], "legs": [["route:none"], ["route:aurelia:pass-ruins"]]}]}
    assert _released(revision, broken)
