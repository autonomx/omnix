"""Whole turns through illness and care (disease-and-medicine.md, section 14): a wait or a journey a grave illness
begins inside, one companion from falling ill to well again, an older campaign brought up to date, and the cells."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.foundation.state.changes import CompanionLeft
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.health import supplies
from app.apps.rpg.rules.health.effects import rows_of
from app.apps.rpg.rules.health.treat import DOSE, EXAMINE, NURSE, fee, treat
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.foundation.state.party_book import active_members, waiting_members
from app.apps.rpg.session.campaign_state import CURRENT_SCHEMA_VERSION
from app.apps.rpg.session.turn import PlannedAction, TurnRequest, run_planned_turn
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.suggestions import suggestions
from app.apps.rpg.session.upgrades.health import upgrade_health
from tests.unit.rpg.health_worlds import (
    DAY,
    FENN,
    INFIRMARY,
    MIRA,
    SQUARE,
    WEN,
    after,
    campaign,
    health,
    ill,
    member,
    opened,
    outbreak,
)

NOW = 10 * DAY + 600
NO_NEEDS = {"hunger": "off", "thirst": "off", "fatigue": "off", "going_without": "off"}
STALL = "holder:brack:medicine"


def sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def clock(document: dict[str, Any]) -> int:
    return sim(document)["environment"]["absolute_minutes"]


def turn(document: dict[str, Any], planned: PlannedAction) -> dict[str, Any]:
    """One whole turn, as the play stage runs it."""
    def resolved(plan: PlannedAction) -> Any:
        return resolve_turn(plan, document, "x")

    return run_planned_turn(document, request=TurnRequest(kind="player_text", session_id="s:health", text="x"),
                            planned=planned, reading=IntentCandidate(family="wait"), resolution=resolved(planned),
                            resolve=resolved)


def waiting(minutes: int) -> PlannedAction:
    return PlannedAction(mechanic="wait", slots=ReadingSlots(wait_minutes=minutes))


TILL_MORNING = PlannedAction(mechanic="wait", slots=ReadingSlots(until_hour=9, tomorrow=True))  # 23 hours from ``NOW``


def told(result: dict[str, Any]) -> list[str]:
    """The warnings the turn gave."""
    notices = result["turn_pipeline"]["presentation"].get("notices", [])
    return [line for line in notices if "gravely ill" in line]


def course(document: dict[str, Any], actor: str = "player") -> dict[str, Any]:
    rows = C.courses(rows_of(sim(document), actor) if actor != "player" else rows_of(sim(document)))
    return rows[0] if rows else {}


# -- a grave stage that begins inside a wait or a journey --------------------------------------------------------------
def test_a_wait_a_grave_stage_begins_inside_stops_where_it_begins_and_says_so_once() -> None:
    begins = NOW + 200
    result = turn(campaign(ill(grave_in=200), settings=NO_NEEDS), TILL_MORNING)
    document = result["session"]
    assert begins <= clock(document) < begins + 10  # the first whole tick at or after it
    assert course(document)["told"] == clock(document) and len(told(result)) == 1
    again = turn(document, waiting(60))
    assert told(again) == [] and clock(again["session"]) == clock(document) + 60


def test_a_wait_that_ends_in_time_to_warn_is_not_cut() -> None:
    result = turn(campaign(ill(grave_in=200)), waiting(5 * 60))
    assert clock(result["session"]) == NOW + 300 and len(told(result)) == 1


def test_the_same_wait_whole_or_in_many_turns_leaves_the_same_illness() -> None:
    """Q-747: one long wait, stopped and gone on with, against the same time in short ones."""
    start = campaign(ill(grave_in=200, death_k=1), members=(member(MIRA, ill("enteric", grave_in=900)),),
                     settings=NO_NEEDS)
    end = NOW + 23 * 60
    one, many = deepcopy(start), deepcopy(start)
    warned: dict[str, list[str]] = {"one": [], "many": []}
    for _ in range(12):
        if clock(one) >= end:
            break
        result = turn(one, TILL_MORNING)
        one, warned["one"] = result["session"], [*warned["one"], *told(result)]
    while clock(many) < end:
        result = turn(many, waiting(60))
        many, warned["many"] = result["session"], [*warned["many"], *told(result)]
    assert clock(one) == clock(many) == end
    for actor in ("player", MIRA):
        first, second = course(one, actor), course(many, actor)
        assert {k: v for k, v in first.items() if k != "told"} == {k: v for k, v in second.items() if k != "told"}
        assert first["told"] - first["grave"] <= 12 * 60 and second["told"] - second["grave"] <= 12 * 60
    assert len(warned["one"]) == len(warned["many"]) == 2


def test_a_journey_a_companions_grave_stage_begins_inside_stops_on_the_road() -> None:
    document = campaign(members=(member(MIRA, ill(grave_in=60, now=NOW)),))
    result = turn(document, PlannedAction(mechanic="travel", target_id=FENN, confirmed=True))
    stopped = result["session"]
    grave = course(stopped, MIRA)["grave"]
    if sim(stopped)["player_state"]["location_id"] == FENN:  # arrived within the warning's time: it is told there
        assert clock(stopped) < grave + DAY - C.WARNED_BEFORE
    assert len(told(result)) == 1 and course(stopped, MIRA)["told"] - grave <= 12 * 60


@pytest.mark.parametrize(("action", "exposed"), [({"ticks": 6}, True), ({"elapsed_seconds": 60}, False)])
def test_time_asked_for_in_a_sick_town_is_a_day_in_it_and_time_away_is_not(action: dict[str, int], exposed: bool) -> None:
    from app.apps.rpg.session.turn.run import run_world_tick_turn

    document = opened(campaign(settings=NO_NEEDS), outbreak(ill=3))
    result = run_world_tick_turn(document, request=TurnRequest(kind="world_tick", session_id="s:health", action=action))
    [row] = health(result["session"])["outbreaks"].values()
    assert ("player" in row["exposed"]) is exposed
    assert (clock(result["session"]) > NOW) is exposed  # away, it stops short of the day's exposure


# -- one companion, from end to end ------------------------------------------------------------------------------------
def sold(document: dict[str, Any]) -> dict[str, Any]:
    world = sim(document)["world_model"]
    world["items"].extend(supplies.supply_definitions(world).values())
    world["providers"][STALL] = {"settlement": "Brack", "location_id": SQUARE, "service_kinds": ["shop_goods"]}
    world["offers"] = {STALL: supplies.supply_offers(world, STALL)}
    return document


def test_one_companion_from_waiting_to_well() -> None:
    """Fever caught, shown, looked over and dosed by the town's healer, passed, and immune to it after."""
    caught = {**ill(), "caught": NOW, "shows": NOW + 300, "recovers": NOW + 4 * DAY, "ends": NOW + 6 * DAY}
    document = sold(campaign(at=INFIRMARY, members=(member(MIRA, caught),)))
    sim(document)["present_npc_state"]["present_npc_ids"] = [WEN, MIRA]
    assert not [row for row in suggestions(document) if "mira" in row.label.casefold()]
    result = turn(document, waiting(6 * 60))
    document = result["session"]
    assert C.stage(course(document, MIRA), clock(document)) == C.SICK
    purse = sim(document)["player_state"]["currency"]
    price = fee(sim(document), WEN, DOSE)
    seen = turn(document, PlannedAction(mechanic="treat", target_id=MIRA, second_target_id=WEN, reason=DOSE,
                                        slots=ReadingSlots(treatment=DOSE)))
    dosed = seen["session"]
    assert seen["resolved_result"]["outcome"] == "success", seen["resolved_result"]["summary"]
    assert course(dosed, MIRA)["recovers"] < caught["recovers"] and course(dosed, MIRA)["known"] is True
    assert worth(purse) - worth(sim(dosed)["player_state"]["currency"]) == price
    row = course(dosed, MIRA)
    for _ in range(12):
        if clock(dosed) >= row["ends"]:
            break
        dosed = turn(dosed, waiting(24 * 60))["session"]
    assert course(dosed, MIRA) == {} or C.stage(course(dosed, MIRA), clock(dosed)) == C.OVER
    assert C.immune(rows_of(sim(dosed), MIRA), "fever", clock(dosed))


def worth(purse: dict[str, Any]) -> int:
    return int(purse.get("gold") or 0) * 100 + int(purse.get("silver") or 0) * 10 + int(purse.get("copper") or 0)


@pytest.mark.parametrize("row", [ill(caught=NOW, shows=NOW + 300), ill(), ill(recovers=NOW - 60, ends=NOW + 2 * DAY)])
def test_one_who_leaves_ill_takes_the_illness_with_them(row: dict[str, Any]) -> None:
    document = campaign(members=(member(MIRA, row),))
    left = after(document, [CompanionLeft(npc_id=MIRA, reason="dismissed", home_id=SQUARE)])
    assert not active_members(sim(left)) and not waiting_members(sim(left))
    assert course(left, MIRA)["ends"] == row["ends"] and C.courses(health(left)["people"][MIRA])


# -- the cells ---------------------------------------------------------------------------------------------------------
def test_in_the_cells_the_hero_has_only_their_own_hands() -> None:
    document = sold(campaign(ill(), at=INFIRMARY))
    sim(document)["present_npc_state"]["present_npc_ids"] = [WEN]
    sim(document)["law"] = {"jail": {"law_id": "law:brack", "until": NOW + DAY, "place_id": INFIRMARY}}
    assert treat(sim(document), DOSE, healer=WEN, turn_key="1").refused
    for treatment in (EXAMINE, NURSE):
        assert not treat(sim(document), treatment, turn_key="1").refused


# -- an older campaign -------------------------------------------------------------------------------------------------
def old() -> dict[str, Any]:
    document = campaign({"kind": "wounded", "id": "w1", "rests_left": 2}, {"kind": "sick", "rests_left": 1},
                        members=(member(MIRA, {"kind": "wounded", "id": "w2", "rests_left": 1}),))
    simulation = sim(document)
    simulation.pop("health", None)
    world = simulation["world_model"]
    world["economy"] = {"events": [{"id": "e1", "kind": "plague", "region": "Brack", "from_day": 9, "to_day": 20}]}
    world["offers"] = {STALL: [{"offer_id": "o:herbs", "offer_key": "herbs", "label": "Herbs", "stock": 3}],
                       "holder:brack:food": [{"offer_id": "o:bread", "offer_key": "bread", "label": "Bread"}]}
    world["population"] = {"Brack": {"named": 12, "day": 8}}
    return document


def test_an_older_campaign_gains_the_supplies_once_and_nobody_falls_ill() -> None:
    before = old()
    document = upgrade_health(deepcopy(before))
    simulation, was = sim(document), sim(before)
    assert simulation["health"] == {}
    assert simulation["player_state"] == was["player_state"]
    assert simulation["world_model"]["economy"] == was["world_model"]["economy"]
    offers = simulation["world_model"]["offers"]
    keys = [row["offer_key"] for row in offers[STALL]]
    assert keys[0] == "herbs" and len(keys) == len(set(keys)) == 1 + len(supplies.supply_definitions({}))
    assert offers["holder:brack:food"] == was["world_model"]["offers"]["holder:brack:food"]
    assert upgrade_health(deepcopy(document)) == document  # run again, nothing more
    assert CURRENT_SCHEMA_VERSION >= 70


def test_an_older_wound_and_sickness_go_on_as_they_were() -> None:
    document = upgrade_health(old())
    result = turn(document, waiting(60))
    kinds = [row["kind"] for row in sim(result["session"])["player_state"]["conditions"]]
    assert kinds == ["wounded", "sick"] and told(result) == []
