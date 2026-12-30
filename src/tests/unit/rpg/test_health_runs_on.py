"""What can't be stopped where a grave stage begins (disease-and-medicine.md, sections 3 and 14, Q-747): a line's ride,
a setback and a cell term run through; the player is told once, at the end, with the stage reached by then, and no
death is rolled that they weren't warned of twelve hours before."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.rules.combat.stakes import DEFEAT_HOURS
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.foundation.state.party_book import all_members
from app.apps.rpg.rules.settings import DEFAULTS
from app.apps.rpg.rules.survival import span
from app.apps.rpg.session.turn import PlannedAction
from tests.unit.rpg import test_travel_modes_passage as roads
from tests.unit.rpg.health_worlds import DAY, INFIRMARY, MIRA, campaign, ill, member
from tests.unit.rpg.test_health_gates import NO_NEEDS, NOW, clock, course, sim, told, turn, waiting

MORTAL = {"companion_deaths": "on"}
SHIP = {**roads.BOAT, "id": "ship", "role": "ship", "berths": 4, "meals": True, "fare": 500, "runs_at_night": True,
        "capacity": 20, "guards": 500, "ride_space": 10,
        "services": [{"direction": "forward", "departs": 480}, {"direction": "back", "departs": 540}]}
SAILS = 7 * 60  # when the hero boards, on the first day

# The course after the act, and what is said of it: grave still, over the worst, and well again.
GRAVE = ({}, "You are gravely ill", C.GRAVE)
MENDING = ({"recovers": 900, "ends": 9000}, "You have been gravely ill", C.RECOVERING)
WELL = ({"recovers": 700, "ends": 800}, "You were gravely ill", C.OVER)


def _row(begins: int, now: int, times: dict[str, int], **row: Any) -> dict[str, Any]:
    """A fever turning grave ``begins`` minutes on, certain to kill whoever it may, its later minutes from ``now``."""
    return ill(grave_in=begins, now=now, **{"death_k": 10_000, **{key: now + value for key, value in times.items()}, **row})


def _aboard(*rows: dict[str, Any], members: tuple[dict[str, Any], ...] = (), monkeypatch: pytest.MonkeyPatch) -> Any:
    """The turn of a ride of a day and seventeen hours, from Town to Isle."""
    roads._no_event(monkeypatch)
    plain = roads._model

    def far(*lines: dict) -> dict:
        model = plain(*lines)
        model["routes"][2]["travel_time"] = "40 hours"
        return model

    monkeypatch.setattr(roads, "_model", far)
    document = roads._campaign(SHIP, copper=9000, minute=SAILS)
    simulation = sim(document)
    simulation["campaign_rules"] = {"settings": {**DEFAULTS, **NO_NEEDS, **MORTAL, "sickness": "normal"}}
    simulation["player_state"].update(hp=20, max_hp=20, level=1, conditions=list(rows),
                                      party_state={"companions": list(members), "max_size": 3})
    simulation.update(present_npc_state={"location_id": "town", "present_npc_ids": []}, quest_state={"quests": []})
    document["manifest"].update(id="session:t", session_id="session:t")
    document["runtime_state"]["state_revision"] = 7
    result = turn(document, PlannedAction(mechanic="travel", target_id="isle", means="line", line_id="ship", stop_id="isle",
                                          trip_act="board", confirmed=True))
    assert sim(result["session"])["player_state"]["location_id"] == "isle"
    assert clock(result["session"]) > SAILS + 40 * 60
    return result


def _said(result: Any, begins: str, stage: str) -> None:
    """One warning, at the turn's end, and the course at the stage it says."""
    [line] = told(result)
    assert line.startswith(begins)
    document = result["session"]
    if stage == C.OVER:
        assert course(document) == {} and C.immune(sim(document)["player_state"]["conditions"], "fever", clock(document))
    else:
        assert C.stage(course(document), clock(document)) == stage and course(document)["told"] == clock(document)
    assert told(turn(document, waiting(60))) == []


@pytest.mark.parametrize(("times", "begins", "stage"), [GRAVE, MENDING, WELL])
def test_a_ride_is_not_cut_and_the_warning_comes_at_its_end(times: dict, begins: str, stage: str,
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    _said(_aboard(_row(200, SAILS, times), monkeypatch=monkeypatch), begins, stage)


def test_a_companion_is_never_lost_on_a_ride_to_an_illness_nobody_was_warned_of(monkeypatch: pytest.MonkeyPatch) -> None:
    result = _aboard(members=(member(MIRA, _row(200, SAILS, {})),), monkeypatch=monkeypatch)
    grave = course(result["session"], MIRA)
    assert grave["grave"] + DAY < clock(result["session"])  # a day of it went by, with no roll
    assert len(told(result)) == 1 and "Without care this can kill." in told(result)[0]
    assert C.death_rolls(grave) == []  # its last day ends within twelve hours of the warning


@pytest.mark.parametrize(("times", "begins", "stage"), [
    GRAVE, ({"recovers": 400, "ends": 9000}, *MENDING[1:]), ({"recovers": 300, "ends": 400}, *WELL[1:])])
def test_the_hours_of_a_setback_are_lived_through(times: dict, begins: str, stage: str) -> None:
    document = campaign(_row(200, NOW, times), settings={**NO_NEEDS, "thirst": "normal", "going_without": "normal", "auto_meals": "off"},
                        members=(member(MIRA, _row(200, NOW, {})),))
    sim(document)["survival"] = {"enabled": True, "hunger": 0, "thirst": 95, "fatigue": 0}
    dies, _ = span(sim(document), "thirst")
    sim(document)["survival"]["deprived"] = {"hunger": 0, "thirst": dies - 60}
    result = turn(document, waiting(23 * 60))
    after = result["session"]
    # thirst took them an hour in, before the stage began: they wake after it
    assert NOW + DEFEAT_HOURS * 60 <= clock(after) < NOW + 12 * 60
    lines = told(result)
    assert len(lines) == 2 and lines[0].startswith(begins)  # the hero's, and Mira's
    assert [row["npc_id"] for row in all_members(sim(after))] == [MIRA]
    if stage != C.OVER:
        assert C.stage(course(after), clock(after)) == stage


@pytest.mark.parametrize(("times", "begins", "stage"), [GRAVE, MENDING, WELL])
def test_a_cell_term_is_served_through(times: dict, begins: str, stage: str) -> None:
    document = campaign(_row(200, NOW, times), at=INFIRMARY, settings={**NO_NEEDS, **MORTAL},
                        members=(member(MIRA, _row(200, NOW, {}), waiting_at="loc:square"),))
    sim(document)["law"] = {"jail": {"law_id": "law:brack", "until": NOW + 40 * 60, "place_id": INFIRMARY}}
    result = turn(document, PlannedAction(mechanic="law", target_id="law:serve", reason="serve"))
    after = result["session"]
    assert clock(after) == NOW + 40 * 60 and not sim(after)["law"].get("jail")
    lines = told(result)
    assert len(lines) == 2 and lines[0].startswith(begins)
    assert [row["npc_id"] for row in all_members(sim(after))] == [MIRA]  # a day of hers went by unrolled
    if stage != C.OVER:
        assert C.stage(course(after), clock(after)) == stage


def test_after_the_late_warning_the_next_day_is_rolled_in_full() -> None:
    """A term that ends early in the last grave day: that day's roll is made, the first one was not."""
    document = campaign(at=INFIRMARY, settings={**NO_NEEDS, **MORTAL}, members=(
        member(MIRA, _row(0, NOW, {}), waiting_at="loc:square"),))
    sim(document)["law"] = {"jail": {"law_id": "law:brack", "until": NOW + 25 * 60, "place_id": INFIRMARY}}
    served = turn(document, PlannedAction(mechanic="law", target_id="law:serve", reason="serve"))["session"]
    assert [day for _, day, _ in C.death_rolls(course(served, MIRA))] == [2]
    assert all_members(sim(served))
    halfway = turn(served, waiting(12 * 60))["session"]
    assert all_members(sim(halfway))
    assert not all_members(sim(turn(halfway, waiting(12 * 60))["session"]))  # certain, at this fixture's chance
