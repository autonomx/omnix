"""A quest's time stands still while a flood or a fire alone keeps the hero from it (docs/rpg/design/living-nature.md,
section 4.4, scenario 9)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.quest.held import held_line, time_held
from app.apps.rpg.rules.quest.progress import _failed
from app.apps.rpg.rules.quest.story import public_row
from app.apps.rpg.rules.undertakings.view import reported
from src.tests.unit.rpg.nature_country import DAY, FORD_ROADS, HILL_ROADS, HOUR, NOON, country, flood, with_flood

TAKEN = NOON - 10 * HOUR
FARM = {"all_of": [{"reach": "farm"}]}


def _quest(*ways: dict[str, Any], **more: Any) -> dict[str, Any]:
    step = {"summary": "Come to the farm", "any_of": list(ways) or [FARM]}
    return {"quest_id": "q", "title": "The Farm", "status": "active", "accepted_at_minute": TAKEN, "deadline_hours": 48,
            "progress": {"stage": 0, "counts": {}}, "steps": [step], **more}


def _with(document: dict[str, Any], quest: dict[str, Any], *people: tuple[str, str]) -> dict[str, Any]:
    simulation = document["simulation_state"]
    simulation["quest_state"] = {"quests": [quest]}
    for name, place in people:
        simulation["world_model"]["npcs"][name] = {"name": name.title(), "location_id": place}
        if name == "ann":  # whose day takes her to the farm before dawn
            simulation["world_model"].setdefault("routines", []).append({"npc_id": name, "schedule": [
                {"from_hour": 3, "to_hour": 4, "location_id": "farm", "activity": "fetching the milk"}]})
    return document


def _behind(quest: dict[str, Any], *people: tuple[str, str], roads: tuple[str, ...] = ("ford~farm",),
            known: bool = False, closes: int = NOON, opens: int = NOON + 30 * HOUR,
            now: int = NOON + 30 * HOUR) -> dict[str, Any]:
    """The hero in the town, the water over ``roads`` between two minutes."""
    event = flood(*roads, closes=closes, opens=opens)
    return with_flood(_with(country(minute=now), quest, *people), event, *(roads if known else ()), minute=NOON)


def _held(document: dict[str, Any], since: int = NOON) -> tuple[int, int]:
    changes = time_held(document["simulation_state"], since=since)
    return (changes[0].minutes, changes[0].chapter_minutes) if changes else (0, 0)


def test_two_days_behind_the_water_for_thirty_hours_fail_thirty_hours_later():
    document = _behind(_quest())
    kept, _ = reduce(document, time_held(document["simulation_state"], since=NOON))
    quest = kept["simulation_state"]["quest_state"]["quests"][0]
    assert quest["held_minutes"] == 30 * HOUR
    due = TAKEN + 48 * HOUR
    assert _failed(quest, due, {}) == ("", False)
    assert _failed(quest, due + 30 * HOUR - 1, {}) == ("", False)
    assert _failed(quest, due + 30 * HOUR, {})[1]


def test_only_the_hours_of_the_closed_road_count():
    document = _behind(_quest(), closes=NOON + 2 * HOUR, opens=NOON + 5 * HOUR, now=NOON + 9 * HOUR)
    assert _held(document) == (3 * HOUR, 3 * HOUR)
    late = _quest(accepted_at_minute=NOON + 3 * HOUR)
    assert _held(_behind(late, closes=NOON + 2 * HOUR, opens=NOON + 5 * HOUR, now=NOON + 9 * HOUR)) == (2 * HOUR, 2 * HOUR)


@pytest.mark.parametrize(("quest", "people", "roads", "held"), [
    pytest.param(_quest({"all_of": [{"reach": "city"}]}), (), FORD_ROADS, False, id="another-road-leads-there"),
    pytest.param(_quest({"all_of": [{"reach": "city"}]}), (), (*FORD_ROADS, *HILL_ROADS), True, id="no-road-left"),
    pytest.param(_quest(FARM, {"all_of": [{"reach": "hill"}]}), (), ("ford~farm",), False, id="another-way-is-open"),
    pytest.param(_quest({"all_of": [{"talk": "ann"}, {"reach": "farm"}]}), (("ann", "town"),), ("ford~farm",), True,
                 id="word-here-and-a-place-there"),
    pytest.param(_quest({"all_of": [{"talk": "cat"}, {"reach": "farm"}]}), (("cat", "town"),), ("ford~farm",), False,
                 id="a-word-with-one-who-never-goes-there"),
    pytest.param(_quest({"all_of": [{"talk": "ann"}]}), (("ann", "town"),), ("ford~farm",), False, id="a-person-here"),
    pytest.param(_quest({"all_of": [{"talk": "bee"}]}), (("bee", "farm"),), ("ford~farm",), True, id="a-person-there"),
    pytest.param(_quest({"all_of": [{"reach": "nowhere"}]}), (), ("ford~farm",), False, id="no-road-ever-led-there"),
    pytest.param(_quest(status="available"), (), ("ford~farm",), False, id="not-taken-up"),
    pytest.param(_quest(deadline_hours=0), (), ("ford~farm",), False, id="no-deadline"),
])
def test_what_holds_a_quest(quest, people, roads, held):
    assert bool(_held(_behind(quest, *people, roads=roads))[0]) is held


def test_nothing_is_held_without_a_flood():
    assert _held(_with(country(minute=NOON + DAY), _quest())) == (0, 0)


def test_a_storys_step_is_held_by_its_own_chapter():
    quest = _quest(story=True, deadline_hours=0, chapter_started_at_minute=NOON + 10 * HOUR)
    quest["steps"][0]["deadline_hours"] = 12
    document = _behind(quest)
    assert _held(document) == (30 * HOUR, 20 * HOUR)
    kept, _ = reduce(document, time_held(document["simulation_state"], since=NOON))
    row = kept["simulation_state"]["quest_state"]["quests"][0]
    assert _failed(row, NOON + 41 * HOUR, {}) == ("", False)
    assert _failed(row, NOON + 42 * HOUR, {})[1]


def test_the_journal_says_so_once_the_hero_knows_and_keeps_the_sum_to_itself():
    unknown = _behind(_quest(held_minutes=60, chapter_held_minutes=60), now=NOON + HOUR)
    simulation = unknown["simulation_state"]
    row = public_row(simulation["quest_state"]["quests"][0], simulation)
    assert not {"held_minutes", "chapter_held_minutes", "held_by"} & set(row)
    known = _behind(_quest(), now=NOON + HOUR, known=True)["simulation_state"]
    line = public_row(known["quest_state"]["quests"][0], known)["held_by"]
    assert line == held_line(known, known["quest_state"]["quests"][0])
    assert line.startswith("Its time doesn't run while there is high water") and "ord" in line
    over = _behind(_quest(), known=True, now=NOON + 31 * HOUR)["simulation_state"]
    assert held_line(over, over["quest_state"]["quests"][0]) == ""


def test_a_turns_report_leaves_out_what_the_hero_has_not_heard():
    event = flood("ford~farm")
    applied = [c.NatureEventBegan(event=event), c.NatureEventForgotten(event_id=event["id"]),
               c.GroundBurnt(day=70, places=["hill"]), c.QuestTimeHeld(quest_id="q", minutes=5)]
    document = _behind(_quest())
    assert reported(applied, before=document, after=document) == []
