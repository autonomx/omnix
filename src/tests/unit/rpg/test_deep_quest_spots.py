"""Searching a spot, looking closely, noticing, taking what lies there, and settling in typed words
(docs/rpg/design/deep-quests.md, sections 2 and 4)."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules import exploration
from app.apps.rpg.rules.player import requests
from app.apps.rpg.rules.quest import matters, searching
from app.apps.rpg.rules import spots
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import Resolution, resolve_turn
from app.apps.rpg.session.turn.scene import scene_view
from tests.unit.rpg.deep_quest_world import (
    CULPRIT,
    GIVER,
    HERE,
    LOCKER,
    QUEST,
    SHED,
    find,
    killed,
    layer,
    layered_quest,
    of,
    play,
    quest_of,
    world,
)


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _searched(document: dict[str, Any], spot_id: str, band: str = "success") -> tuple[dict[str, Any], list[str]]:
    changes, lines = searching.search_spot(_sim(document), spot_id, band)
    return play(document, *changes)[0], lines


def _do(document: dict[str, Any], mechanic: str, target: str, reason: str = "") -> Resolution:
    done = resolve_turn(PlannedAction(mechanic=mechanic, target_id=target, reason=reason), document, "")  # type: ignore[arg-type]
    assert done is not None
    return done


def _names(document: dict[str, Any], kind: str) -> dict[str, tuple[str, ...]]:
    return {row.entity_id: row.names for row in scene_view(_sim(document)).entities if row.kind == kind}


def test_a_bad_roll_shows_the_plain_sight_and_marks_the_spot() -> None:
    document, lines = _searched(world(), SHED, "failure")
    assert lines == ["Mud has dried on the boards."]
    assert spots.spot_here(_sim(document), SHED)["searched"] is True
    assert not any(clue.get("found") for clue in layer(document, "who")["clues"])


def test_a_good_roll_finds_what_is_hidden_and_the_thing_lies_there() -> None:
    document, lines = _searched(world(), SHED)
    assert "Her boot prints are in the shed." in lines and "A note: midnight, the usual." in lines
    assert "item:a-torn-note" in _names(document, "item")
    assert layer(document, "who")["state"] == "answered"


def test_nothing_found_is_said_in_one_way_whether_something_waits_or_not() -> None:
    document = world()
    waiting = searching.search_spot(_sim(document), LOCKER, "success")[1]  # the second question isn't open yet
    plain = copy.deepcopy(document)
    _sim(plain)["world_model"]["locations"][HERE]["spots"].append({"id": "spot:empty", "name": "a barrel"})
    assert waiting == searching.search_spot(_sim(plain), "spot:empty", "success")[1] == [spots.NOTHING]


def test_a_thing_in_a_spot_is_not_there_until_the_spot_was_searched() -> None:
    document = world()
    _sim(document).setdefault("world_items", {}).setdefault("by_location", {}).setdefault(HERE, []).append(
        {"item_id": "item:rope", "name": "a coil of rope", "qty": 1, "spot": SHED})
    assert "item:rope" not in _names(document, "item")
    assert _do(document, "take", "item:rope").refused
    document = _searched(document, SHED, "failure")[0]
    taken = _do(document, "take", "item:rope")
    assert of(taken.changes, c.ItemPickedUp)


def test_what_lies_in_somebodys_spot_is_theirs_to_take_only_by_theft() -> None:
    document = world()
    _sim(document).setdefault("world_items", {}).setdefault("by_location", {}).setdefault(HERE, []).append(
        {"item_id": "item:ring", "name": "a ring", "qty": 1, "spot": LOCKER})
    document = _searched(document, LOCKER, "failure")[0]
    refused = _do(document, "take", "item:ring")
    assert refused.refused and "yours" in refused.lines[0] and refused.choices[0].action["family"] == "steal"
    stolen = _do(document, "steal", "item:ring")
    assert not stolen.refused


def test_a_close_look_reads_a_clue_with_no_roll() -> None:
    quest = layered_quest()
    quest["layers"][0]["clues"].append(
        {"id": "seal", "line": "The seal is the lender's.", "shows": {"A": "his"},
         "sources": [{"kind": "thing", "id": "clue:cup", "way": "look"}]})
    document = world(quest)
    _sim(document).setdefault("world_items", {}).setdefault("by_location", {}).setdefault(HERE, []).append(
        {"item_id": "item:cup", "name": "a cup", "qty": 1, "clue": "clue:cup", "first_sight": "A cup, sealed."})
    looked = _do(document, "look", "item:cup")
    assert looked.lines[0] == "The seal is the lender's." and not looked.rolls
    assert of(looked.changes, c.ClueFound)
    early = copy.deepcopy(document)
    for row in quest_of(early)["layers"]:
        row["state"] = ""
    assert _do(early, "look", "item:cup").lines == ["A cup, sealed."]


def test_a_look_at_a_spot_is_a_search_of_it_with_its_roll() -> None:
    looked = _do(world(), "look", SHED)
    assert looked.rolls and of(looked.changes, c.SpotSearched)


def test_a_place_with_spots_never_says_there_is_nothing_hidden() -> None:
    document = world()
    for band in ("failure", "success"):
        _, lines = searching.look_around(_sim(document), HERE, band, noticing=False)
        assert lines == [spots.NOTHING] or lines[0].startswith("Lying here")
    assert exploration.explore(document).lines == [spots.NOTHING]  # a search for a hidden place, too


def test_the_scene_lists_the_spots_and_the_matters() -> None:
    document = world()
    assert set(_names(document, "spot")) == {SHED, LOCKER} and not _names(document, "matter")
    document = find(document, "who", "seen", "note")
    listed = _names(document, "matter")
    assert matters.matter_id("settle", QUEST, "who", "tell") in listed
    assert matters.matter_id("follow", QUEST, "who") in listed


def test_settling_in_words_and_what_cannot_be_undone_is_asked_first() -> None:
    document = find(world(), "who", "seen", "note")
    known = " ".join(requests.status(_sim(document), ("quests",)).lines)
    assert "You have the answer to: " in known and "What you can do about it: " in known
    told = _do(document, "settle", matters.matter_id("settle", QUEST, "who", "tell"), "settle")
    assert not told.refused and of(told.changes, c.LayerSettled) and "Brindle closes the book." in told.lines
    simulation = _sim(document)
    burn = matters.matter_id("settle", QUEST, "who", "burn")
    ground = simulation["world_items"]["by_location"][HERE]
    note = next(row for row in ground if row.get("clue") == "clue:note")
    document = play(document, c.ItemPickedUp(item_id=note["item_id"], quantity=1, location_id=HERE))[0]
    asked = _do(document, "settle", burn, "settle")
    assert asked.refused and "? This can't be undone" in asked.lines[0]
    assert asked.choices[0].action["confirm_supplies"] is True
    sure = resolve_turn(PlannedAction(mechanic="settle", target_id=burn, reason="settle", confirmed=True), document, "")
    assert sure is not None and not sure.refused


def test_a_finished_quest_with_a_deeper_answer_says_there_is_more_to_it() -> None:
    document = find(world(), "who", "seen", "note")
    quest_of(document)["status"] = "completed"
    known = requests.status(_sim(document), ("quests",)).lines
    more = known.index("There is more to The Quiet Ledger, finished as it is.")
    assert "You have the answer to: " in " ".join(known[more:])


def test_an_ending_with_nothing_to_show_says_what_is_missing() -> None:
    document = find(world(), "who", "seen", "boots", "owl")
    said = _do(document, "settle", matters.matter_id("settle", QUEST, "who", "judge"), "settle")
    if not said.refused:
        pytest.fail("settled with no proof")
    assert said.lines == ["And what do you have to put in front of an archon?"]


def test_an_ending_with_the_dead_isnt_a_matter_any_more() -> None:
    document = killed(find(world(), "who", "seen", "note"), GIVER)[0]
    assert matters.matter_id("settle", QUEST, "who", "tell") not in _names(document, "matter")
    assert CULPRIT in _names(document, "person")
