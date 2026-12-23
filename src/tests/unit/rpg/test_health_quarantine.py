"""A quarantine (disease-and-medicine.md, section 7, Q-499 and Q-533): decided at a sitting, a settlement's gates shut
while its outbreak lasts, and leaving is an offence."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.economy import world as economy_world
from app.apps.rpg.rules.economy.routes import conditions
from app.apps.rpg.rules.politics import issues as I
from app.apps.rpg.rules.politics.day import close
from app.apps.rpg.rules.politics.effective import quarantine_at, quarantined, shut_between
from app.apps.rpg.rules.undertakings.kinds import relocate
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.travel import resolve_travel
from tests.unit.rpg.health_worlds import (
    DACE,
    DAY,
    FENN,
    INFIRMARY,
    INN,
    MIRA,
    MOOR,
    SQUARE,
    after,
    campaign,
    health,
    ill,
    lived,
    member,
    opened,
    outbreak,
)
from tests.unit.rpg.test_politics_day import COUNCIL, _governed, _polity, _town
from tests.unit.rpg.test_travel_modes_passage import CAB, COACH, _campaign, _no_event, _take
from tests.unit.rpg.test_world_economy_roads import _founded, _short_town, _stands

GRAVE = ill(grave_in=0)


def _shut(document: dict[str, Any], settlement: str = "Brack", day: int = 10, **row: Any) -> dict[str, Any]:
    """The document with an outbreak in the settlement and its gates shut on ``day``."""
    opened(document, outbreak(settlement, **row))
    document["simulation_state"].setdefault("politics", {}).setdefault("policies", {})[settlement] = {"quarantine": day}
    return document


def _watched(document: dict[str, Any]) -> dict[str, Any]:
    world = document["simulation_state"]["world_model"]
    world["factions"] = {"watch": {"name": "The Watch"}}
    world["watch"] = [{"location_id": SQUARE, "group_id": "watch", "jail_id": INN, "guards": [DACE]}]
    return document


def _go(target: str, **row: Any) -> PlannedAction:
    return PlannedAction(mechanic="travel", target_id=target, **row)


def _sick_town(severity: int = 3, **settings: Any) -> tuple[dict[str, Any], str, int]:
    document = _governed()
    day = document["runtime_state"]["day_turned"]
    town = _town(document)
    opened(document, outbreak(town, begins=day, severity=severity))
    simulation = document["simulation_state"]
    simulation.setdefault("campaign_rules", {}).setdefault("settings", {}).update({"sickness": "normal", **settings})
    keeper = next(row for row in simulation["world_model"]["watch"] if COUNCIL.endswith(row["group_id"].split(":")[-1]))
    simulation["world_model"]["watch"] = [{**keeper, "location_id": town, "jail_id": town}]  # the council keeps its law
    return document, town, day


# -- the matter and the decree ---------------------------------------------------------------------------------------
@pytest.mark.parametrize(("severity", "signal", "brought"), [(1, 20, False), (2, 40, True), (5, 100, True)])
def test_a_sickness_is_a_matter_from_severity_two(severity: int, signal: int, brought: bool) -> None:
    document, _, day = _sick_town(severity)
    simulation = document["simulation_state"]
    assert I.signals(simulation, COUNCIL, day)["sickness"] == signal
    matter = I.matter(simulation, COUNCIL, day)
    assert (matter.get("proposal") == "quarantine") is brought
    assert I.signals(simulation, COUNCIL, day + 40)["sickness"] == 0  # over


def test_with_sickness_off_no_quarantine_is_raised_and_a_decreed_one_holds_till_its_outbreaks_end() -> None:
    document, town, day = _sick_town(4, sickness="off")
    assert I.signals(document["simulation_state"], COUNCIL, day)["sickness"] == 0
    held = _shut(campaign(sickness="off"))["simulation_state"]
    assert quarantined(held, 29) == {"Brack"} and quarantined(held, 31) == frozenset()


def test_the_decree_shuts_the_town_from_its_day_and_is_not_brought_again() -> None:
    document, town, day = _sick_town(4)
    sitting = _polity(document)["next_sitting"]
    for bloc in _polity(document)["blocs"].values():
        bloc["stances"] = {**(bloc.get("stances") or {}), "sickness": 2}
    document, _ = reduce(document, close(document["simulation_state"], day=sitting - 3)[0])
    assert _polity(document)["matter"]["proposal"] == "quarantine"
    changes, _ = close(document["simulation_state"], day=sitting)
    [decided] = [change for change in changes if isinstance(change, c.PolicyDecided)]
    assert decided.decision["outcome"] == "passed" and decided.policies == {town: {"quarantine": sitting}}
    simulation = reduce(document, changes)[0]["simulation_state"]
    assert quarantined(simulation, sitting) == {town} and quarantine_at(simulation, town, sitting)
    assert I.signals(simulation, COUNCIL, sitting)["sickness"] == 0


def test_a_decree_covers_the_outbreaks_begun_by_its_day_and_ends_with_them() -> None:
    simulation = _shut(campaign(), day=12, begins=10)["simulation_state"]
    assert quarantined(simulation, 12) == {"Brack"}
    assert quarantined(simulation, 40) == frozenset()
    later = opened({"simulation_state": copy.deepcopy(simulation)}, outbreak("Brack", "enteric", begins=35))
    assert quarantined(later["simulation_state"], 40) == frozenset()  # one begun since needs its own decree
    assert shut_between(simulation, SQUARE, FENN, 12) == "Brack" and shut_between(simulation, SQUARE, INN, 12) == ""


# -- the roads --------------------------------------------------------------------------------------------------------
def test_routes_into_a_quarantined_market_are_closed() -> None:
    world, _ = _founded()
    simulation = {"world_model": world, "environment": {"absolute_minutes": 10 * DAY}}
    assert all(row["open"] and "shut" not in row for row in conditions(simulation, world, world["economy"]).values())
    shut = conditions(_shut({"simulation_state": simulation}, "market")["simulation_state"], world, world["economy"])
    assert {key: row["open"] for key, row in shut.items()} == {
        "route:east|far": True, "route:east|market": False, "route:market|west": False}
    assert shut["route:east|market"]["shut"] == ["market"]


def test_a_caravan_waits_at_the_gates_turns_back_and_one_going_home_waits_with_all_it_has() -> None:
    world, book = _founded()
    model, book = world["economy"], _short_town(world, book)
    day = book["last_day"] + 1
    sent = economy_world.advance(model, book, day, day, _stands(model))
    [key] = [key for key, row in sent["caravans"].items() if row["origin"] == "east" and "goods:food" in row["load"]]
    load = sent["caravans"][key]["load"]
    closed = {**_stands(model), "route:east|market": {"danger": 0, "open": False, "shut": ["market"]}}
    waiting = economy_world.advance(model, sent, day + 1, day + 1, closed)
    assert waiting["caravans"][key]["state"] == "waiting"
    turned, at = waiting, day + 1
    while turned["caravans"][key]["state"] == "waiting":
        at += 1
        turned = economy_world.advance(model, turned, at, at, closed)
    assert turned["caravans"][key]["state"] == "returning"
    # its own town is shut before it is home: it waits outside, a day at a time, with its load and its purse
    home = {**_stands(model), "route:east|market": {"danger": 0, "open": False, "shut": ["east"]}}
    held = economy_world.advance(model, turned, at + 1, at + 4, home)
    row = held["caravans"][key]
    assert (row["state"], row["arrives"]) == ("returning", at + 5)
    assert row["load"] == load and row.get("purse") == turned["caravans"][key].get("purse")
    back = economy_world.advance(model, held, at + 5, at + 5, _stands(model))
    assert back["caravans"][key]["state"] != "returning"


def test_a_line_neither_leaves_nor_calls_at_a_quarantined_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_event(monkeypatch)
    document = _campaign(COACH, CAB, minute=DAY + 7 * 60)
    places = document["simulation_state"]["world_model"]["locations"]
    for place in ("mid", "city"):
        places[place]["land"] = {"kind": "town", "size": "town", "settlement": place}
    assert not _take(document, "coach", "city").refused
    for stop in ("town", "city"):
        went = _take(_shut(copy.deepcopy(document), stop, 1, begins=1), "coach", "city")
        assert went.refused and "under quarantine" in went.lines[0]
        assert [change.type for change in went.changes] == ["turn_counted"]  # nothing was paid
    assert not _take(_shut(copy.deepcopy(document), "mid", 1, begins=1), "coach", "city").refused  # it goes by
    shut = _shut(copy.deepcopy(document), "mid", 1, begins=1)
    assert _take(shut, "cab", "mid", trip_act="call").refused


# -- the people ------------------------------------------------------------------------------------------------------
def _commuter(document: dict[str, Any], *hours: tuple[str, int, int]) -> dict[str, Any]:
    document["simulation_state"]["world_model"]["routines"] = [{"npc_id": MIRA, "goals": [], "schedule": [
        {"location_id": place, "activity": "trading", "state": "awake", "from_hour": start, "to_hour": end}
        for place, start, end in hours]}]
    document["simulation_state"]["npc_index"] = {MIRA: {"location_id": hours[0][0], "activity": "trading"}}
    return document


@pytest.mark.parametrize(("home", "away"), [(SQUARE, FENN), (FENN, SQUARE)])
def test_a_day_that_goes_through_the_gates_leaves_them_where_they_are(home: str, away: str) -> None:
    document = _commuter(campaign(at=MOOR), (home, 0, 12), (away, 12, 24))
    noon = 10 * DAY + 13 * 60
    simulation = document["simulation_state"]
    assert routines.whereabouts(simulation, noon, since=noon - 120)[MIRA].location_id == away
    _shut(document)
    assert routines.whereabouts(simulation, noon, since=noon - 120)[MIRA].location_id == home
    inside = _commuter(campaign(at=MOOR), (SQUARE, 0, 12), (INN, 12, 24))
    assert routines.whereabouts(_shut(inside)["simulation_state"], noon, since=noon - 120)[MIRA].location_id == INN


def test_neither_the_game_master_nor_a_beat_takes_someone_through() -> None:
    beat = {"id": "off", "move": {"location": FENN}}
    document = _commuter(campaign(at=MOOR), (SQUARE, 0, 24))
    assert routines._ready(document["simulation_state"], MIRA, beat, 10)
    assert not isinstance(routines.fold_move(document, {"npc_id": MIRA, "location_id": FENN}).changes, type(None))
    _shut(document)
    assert not routines._ready(document["simulation_state"], MIRA, beat, 10)
    refused = routines.fold_move(document, {"npc_id": MIRA, "location_id": FENN})
    assert "quarantine" in str(refused)
    assert routines._ready(document["simulation_state"], MIRA, {"id": "in", "move": {"location": INN}}, 10)


def test_nobody_plans_a_move_through_the_gates(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.foundation.state import coin_book, kinship
    from app.apps.rpg.rules.undertakings import people

    monkeypatch.setattr(people, "residents", lambda _s: {"Brack": [MIRA], "Fenn": [DACE]})
    monkeypatch.setattr(kinship, "close_kin", lambda _s, _p: {DACE: "sibling"})
    monkeypatch.setattr(coin_book, "part_of", lambda _b, _h: {"cash": 1})
    document = campaign()
    assert relocate.destinations(document["simulation_state"], MIRA, "Brack") == ["Fenn"]
    assert relocate.destinations(_shut(copy.deepcopy(document))["simulation_state"], MIRA, "Brack") == []
    assert relocate.destinations(_shut(document, "Fenn")["simulation_state"], MIRA, "Brack") == []


# -- the hero --------------------------------------------------------------------------------------------------------
def _acts(went: Any) -> list[Any]:
    return [change for change in went.changes if change.type == "act_committed"]


def test_going_in_is_told_first_and_is_no_offence() -> None:
    document = _shut(_watched(campaign(at=MOOR)))
    asked = resolve_travel(_go(SQUARE), document)
    assert asked.refused and "you may go in" in asked.lines[0]
    assert [change.type for change in asked.changes] == ["turn_counted"] and asked.choices[0].action["confirm_supplies"]
    went = resolve_travel(_go(SQUARE, confirmed=True), document)
    assert not went.refused and went.destination == SQUARE and not _acts(went)


def test_leaving_is_asked_first_and_is_an_offence_of_its_own() -> None:
    document = _shut(_watched(campaign()))
    asked = resolve_travel(_go(MOOR), document)
    assert asked.refused and "an offence" in asked.lines[0] and not _acts(asked)
    went = resolve_travel(_go(MOOR, confirmed=True), document)
    [act] = _acts(went)
    assert act.kind == "quarantine" and act.place_id == SQUARE and went.changes[0].type == "turn_counted"
    assert "offence" in went.lines[0]
    assert after(document, went.changes)["simulation_state"]["player_state"]["location_id"] == MOOR
    assert not _acts(resolve_travel(_go(INN), document)) and not resolve_travel(_go(INN), document).refused


def test_where_no_law_is_kept_leaving_breaks_none() -> None:
    document = _shut(campaign())
    asked = resolve_travel(_go(MOOR), document)
    assert asked.refused and "offence" not in asked.lines[0]
    went = resolve_travel(_go(MOOR, confirmed=True), document)
    assert not went.refused and not _acts(went)


@pytest.mark.parametrize("who", ["hero", "companion"])
def test_the_journey_a_grave_illness_leaves_is_neither_asked_about_nor_an_offence(who: str) -> None:
    held = {"members": (member(MIRA, GRAVE),)} if who == "companion" else {}
    conditions_ = (GRAVE,) if who == "hero" else ()
    document = _shut(_watched(campaign(*conditions_, at=FENN, **held)), "Fenn")
    document["simulation_state"]["world_model"]["watch"] = [
        {"location_id": FENN, "group_id": "watch", "jail_id": FENN, "guards": [DACE]}]
    went = resolve_travel(_go(INFIRMARY, confirmed=True), document)
    assert not went.refused, went.lines
    assert not _acts(went)


# -- the spread, where section 14 asks more of it --------------------------------------------------------------------
def test_the_game_masters_plague_opens_an_outbreak_and_only_one_a_week() -> None:
    from app.apps.rpg.rules.economy.events import fold_event

    world, book = _founded()
    simulation = {**campaign()["simulation_state"], "world_model": world, "world_economy": book}
    document = {"simulation_state": simulation}
    payload = {"kind": "plague", "place": "market", "told": "A cough goes round the market."}
    folded = fold_event(document, payload)
    [begun] = [change for change in folded.changes if change.type == "outbreak_began"]
    assert begun.outbreak["settlement"] == "market" and begun.outbreak["source"] == "game_master"
    done = reduce(document, folded.changes)[0]
    again = fold_event(done, {**payload, "place": "east"})
    assert "this week" in str(again)


def test_one_long_turn_and_many_short_ones_leave_the_same_health() -> None:
    def start() -> dict[str, Any]:
        document = campaign(ill(now=10 * DAY + 600), members=(member(MIRA, ill("enteric")),))
        return opened(document, outbreak())

    one, many = lived(start(), DAY), lived(start(), DAY, turns=24)
    assert health(one) == health(many)
    for path in ("conditions", "hp"):
        assert (one["simulation_state"]["player_state"].get(path)
                == many["simulation_state"]["player_state"].get(path))
    assert (one["simulation_state"]["player_state"]["party_state"]["companions"]
            == many["simulation_state"]["player_state"]["party_state"]["companions"])
