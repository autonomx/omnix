"""The Missing Guards as it ships in the Market Road (docs/rpg/design/deep-quests.md, sections 9 and 12): two questions, the
second under the first, walked at random and by name."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.quest_layers import loose_state
from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
from app.apps.rpg.genesis.worlds.play_section_checks import layer_findings
from app.apps.rpg.genesis.worlds.published_world_setup import world_quest_row
from app.apps.rpg.rules import checks
from app.apps.rpg.rules.arc import growth
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules import spots
from app.apps.rpg.rules.quest.layer_checks import Known, layer_problems, spot_problems, spots_and_things

from .deep_quest_walk import Walk as QuestWalk, everywhere, one_place
from .deep_quest_world import HERE, of

SOURCE = Path(__file__).resolve().parents[4] / "resources/examples/rpg/world-bundles/the-market-road/world.source.json"
QUEST = "quest:market-road:missing-guards"
ALDRIC, WENNA, TOMAS, BRAN = PEOPLE = ("npc:aldric", "npc:wenna", "npc:tomas", "npc:bran")
RAIL, CULVERT, WAGON = (f"spot:market-road:{name}" for name in ("tack-rail", "culvert", "burnt-wagon"))


def revision(text: str = "") -> dict[str, Any]:
    return json.loads(text or SOURCE.read_text(encoding="utf-8"))["revision"]


def guards_world() -> dict[str, Any]:
    """The quest with every place it names made one, so that a walk is about the quest and not the road."""
    text = SOURCE.read_text(encoding="utf-8")
    for row in revision(text)["topology"]["locations"]:
        text = text.replace(f'"{row["id"]}"', f'"{HERE}"')
    world = revision(text)
    quest = next(row for row in world["canon"]["quests"] if row["id"] == QUEST)
    return one_place(quest, [spot for row in world["topology"]["locations"] for spot in row.get("spots") or []], PEOPLE)


class Walk(QuestWalk):
    QUEST, PEOPLE, SPOTS = QUEST, PEOPLE, (RAIL, CULVERT, WAGON)
    THINGS = ("thing:guards-tabard", "thing:mill-order")
    ANSWERS = {0: [RAIL, CULVERT], 1: [WAGON, (BRAN, "bran-tells")]}

    @classmethod
    def fresh(cls) -> dict[str, Any]:
        return guards_world()


def coming_down(to: int) -> Walk:
    walk = Walk()
    for at in range(to):
        walk.answer(at)
        walk.follow(at)
    return walk


def test_the_quest_can_be_played_as_it_is_written() -> None:
    world = revision()
    places = world["topology"]["locations"]
    held, things = spots_and_things(places)
    known = Known(people=frozenset(row["id"] for row in world["canon"]["characters"]),
                  places=frozenset(row["id"] for row in places), spots=held, things=things)
    assert {RAIL, CULVERT, WAGON} <= set(held)
    assert not [problem for row in places if row.get("spots") for problem in spot_problems(row["id"], row["spots"], known)]
    quest = next(row for row in world["canon"]["quests"] if row["id"] == QUEST)
    assert layer_problems(quest, known) == []
    row = world_quest_row(next(row for row in lore_rows(world["canon"], "quests") if row["id"] == QUEST), "")
    assert row["open"] is True and row["may_use"] == [BRAN]  # as the campaign has it


def test_the_brush_stays_wild_with_a_guard_hiding_in_it() -> None:
    """Whoever lives in a place makes it a settlement, with no beast, hunter or stranger met there."""
    world = revision()
    towns = {"region:market-road:town"}
    regions = {row["id"]: row["region_id"] for row in world["topology"]["locations"]}
    wenna = next(row for row in world["canon"]["characters"] if row["id"] == WENNA)
    assert regions[wenna["location_id"]] not in towns and wenna["roams"] is True


def test_an_open_quest_leaves_its_writer_something_it_may_explain() -> None:
    world = revision()
    places, quest = world["topology"]["locations"], next(row for row in world["canon"]["quests"] if row["id"] == QUEST)
    ids = {"npc_ids": {row["id"] for row in world["canon"]["characters"]}, "location_ids": {row["id"] for row in places}}
    assert layer_findings(world["canon"], places, **ids) == []
    quest["may_use"] = []
    assert ["keeps a secret its writer isn't told" in found for found in layer_findings(world["canon"], places, **ids)] == [True]
    quest["may_use"] = [BRAN, "npc:nobody"]
    assert ["who is nobody" in found for found in layer_findings(world["canon"], places, **ids)] == [True]


@pytest.mark.parametrize("batch", range(4))
def test_whatever_is_done_in_whatever_order_the_table_holds(batch: int) -> None:
    for n in range(20):
        walk = Walk(batch * 1000 + n)
        for _ in range(35):
            walk.anything()


def test_the_walks_reach_every_end() -> None:
    seen = everywhere(Walk, seeds=120, steps=60)
    assert {f"{at}:{state}" for at in range(2) for state in ("settled", "closed", "lost", "answered")} - seen == set()
    assert {"completed", "failed", "abandoned", "bottom cold", "bottom let_lie", "paid full", "EndingShut"} - seen == set()


@pytest.mark.parametrize("gone", [*PEOPLE])
def test_nobodys_death_alone_takes_an_answer(gone: str) -> None:
    walk = Walk()
    walk.dies(gone)
    walk.answer(0)
    walk.follow(0)
    assert walk.states()[1] == "open"


def test_a_false_report_the_captain_sees_through_is_not_tried_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    walk = Walk()
    walk.answer(0)
    monkeypatch.setattr(checks, "band_of", lambda margin, natural: "failure")
    walk.settle(0, "say-dead")
    assert walk.states()[0] == "answered" and "tied that one" in of(walk.said, c.EndingShut)[0].told
    assert walk.settle(0, "say-dead").refused
    walk.settle(0, "tell-aldric")
    assert walk.quest["status"] == "completed" and walk.quest["paid"] == "full"


def test_found_before_anybody_is_told_and_dug_to_what_they_ran_from() -> None:
    walk = Walk()
    walk.answer(0)
    walk.settle(0, "find-first")
    assert any("came by yourself" in row.told for row in of(walk.said, c.LayerSettled))
    assert walk.quest["status"] == "completed" and not walk.quest.get("paid"), "nobody was told, and nobody pays"
    walk.follow(0)
    walk.told(WENNA, 1, "wenna-tells")
    walk.search(WAGON)
    assert spots.thing(walk.simulation, "thing:mill-order")[0], "the paper is there to be taken"
    walk.told(ALDRIC, 1, "aldric-tells")
    walk.settle(1, "tell-him")
    assert walk.quest["bottom"] == "cold", "written layers are off, and this one left something over"
    assert walk.quest["paid"] == "full" and any("get their names" in row.told for row in of(walk.said, c.LayerSettled))


def test_the_order_is_read_out_only_by_somebody_who_can_show_it() -> None:
    walk = coming_down(1)
    walk.told(WENNA, 1, "wenna-tells")
    walk.told(BRAN, 1, "bran-tells")
    assert walk.states()[1] == "answered"
    refused = walk.settle(1, "read-out")
    assert refused.refused and any("Show us" in line for line in refused.lines)
    walk.search(WAGON)
    walk.settle(1, "read-out")
    assert walk.quest["status"] == "completed" and walk.quest["paid"] == "experience"


def test_at_its_bottom_with_something_left_over_an_authors_quest_may_grow_into_a_thread() -> None:
    """Q-833: asked once, at the bottom, and not at the first ending."""
    walk = Walk()
    walk.answer(0)
    walk.settle(0, "tell-aldric")

    def wanted() -> list[c.StateChange]:
        return of(growth.stories_ended(walk.simulation, walk.said, revision=1, now=600), c.ArcJobWanted)
    assert walk.quest["status"] == "completed" and not walk.quest.get("bottom") and not wanted()
    walk.follow(0)
    walk.answer(1)
    walk.settle(1, "tell-him")
    assert loose_state(walk.layer(1)) in {"shown", "cold"} and not L.left_to_follow(walk.simulation, walk.quest)
    assert [(row.job, row.quest_id) for row in wanted()] == [("grow", QUEST)]
