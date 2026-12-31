"""Lines that ask, turn something down or only remark, said to nobody, and whom a name fits
(docs/rpg/design/after-hollowmere-plan.md, 1b): told from what the game knows, let be, or said aloud; never an act."""
from __future__ import annotations

import json
from typing import Any

import pytest

from app.apps.rpg.rules.intent.reading import SceneEntity, SceneView
from app.apps.rpg.session.turn.acts.known_of import facts_recalled, known_of, nothing_done
from tests.unit.rpg.test_turn_intent import _gateway

SCENE = SceneView((
    SceneEntity("npc:bran", "person", ("Bran", "innkeeper"), here=True), SceneEntity("npc:mira", "person", ("Mira",)),
    SceneEntity("loc:mill", "place", ("Old Mill",)), SceneEntity("loc:inn", "place", ("Rusty Flagon",), here=True),
    SceneEntity("item:rations", "item", ("Trail Rations",), here=True), SceneEntity("item:cloak", "item", ("Travel Cloak",), here=True),
    SceneEntity("offer:stew", "offer", ("Hot stew",), here=True), SceneEntity("offer:ale", "offer", ("Mug of ale",), here=True),
    SceneEntity("skill:archery", "skill", ("Archery",), here=True)), place_id="loc:inn")


def _row(family: str, target: str = "", confidence: float = 0.4, **more: Any) -> dict[str, Any]:
    return {"family": family, "target_id": target, "confidence": confidence, **more}


def _read(monkeypatch, text: str, *rows: dict[str, Any], question: str = "", scene: SceneView = SCENE,
          document: dict[str, Any] | None = None) -> Any:
    from app.apps.rpg.session.turn import intent

    _gateway(monkeypatch, *[json.dumps({"readings": list(rows), "question": question})] * 2)
    return intent.read_with_model(document or {}, scene, text)


@pytest.mark.parametrize(("line", "rows", "told"), [
    ("What do people say about Mira?", [_row("clarify")], ("known", "npc:mira")),
    ("Who is Bran?", [_row("clarify")], ("known", "npc:bran")),
    ("How much is the hot stew?", [_row("status", slots={"status": ["food"]})], ("offers", "offer:stew")),
])
def test_what_is_only_wondered_about_is_told_and_not_done(monkeypatch, line: str, rows: list[dict[str, Any]],
                                                          told: tuple[str, str]) -> None:
    reading = _read(monkeypatch, line, *rows).reading
    assert reading is not None and reading.family == "status", line
    assert (reading.slots.status[0], reading.slots.topics[0]) == told


def test_a_question_about_any_food_on_sale_tells_all_of_it_and_not_the_one_ware_the_model_picked(monkeypatch) -> None:
    from tests.unit.rpg.test_trade_rule import _campaign

    shop = SceneView((SceneEntity("npc:orik:meal", "offer", ("Bowl of stew",), here=True),), place_id="loc:inn")
    row = _row("buy", "npc:orik:meal", 0.0, asks=True)
    for line, told in (("What food is sold here that I can carry with me?", ("food",)), ("How much is a bowl of stew?", ("offers",))):
        reading = _read(monkeypatch, line, row, scene=shop, document=_campaign()).reading
        assert reading is not None and reading.slots.status == told, line


def test_what_a_place_sells_is_listed_and_not_put_to_whoever_was_last_spoken_with(monkeypatch) -> None:
    """The Hollowmere month: asked what food was for sale and its cost, the pickle seller wouldn't guess at a price."""
    row = _row("talk", "npc:bran", 0.9, asks=True, slots={"topics": ["wares"]})
    for line, told in (("What food is for sale here, and what does it cost?", ("status", ("food",))),
                       ("What is sold here?", ("status", ("wares",))),
                       ("Bran, what food is for sale here?", ("talk", ())), ("What do you have for sale here?", ("talk", ()))):
        reading = _read(monkeypatch, line, row).reading
        assert reading is not None and (reading.family, reading.slots.status) == told, line


def test_what_is_only_supposed_is_told_with_nobody_to_ask(monkeypatch) -> None:
    alone = SceneView(tuple(entity for entity in SCENE.entities if entity.kind != "person"), place_id="loc:inn")
    row = _row("drop", "item:rations", 0.9, asks=True)
    reading = _read(monkeypatch, "What would happen if I dropped my trail rations?", row, scene=alone).reading
    assert reading is not None and (reading.family, reading.slots.status, reading.slots.topics) == ("status", ("known",), ("item:rations",))


@pytest.mark.parametrize(("line", "topic"), [("No thanks", "declined"), ("Not now.", "declined"), ("What a great view.", "remarked"),
                                             ("The current runs fast.", "remarked")])
def test_a_thing_turned_down_or_a_remark_does_nothing(monkeypatch, line: str, topic: str) -> None:
    nobody = SceneView(tuple(entity for entity in SCENE.entities if entity.kind != "person"), place_id="loc:inn")
    reading = _read(monkeypatch, line, _row("clarify"), question="What do you mean?", scene=nobody).reading
    assert reading is not None and reading.slots.status == (topic,)
    assert nothing_done({}, reading.slots.status)


@pytest.mark.parametrize(("line", "rows", "family", "target"), [
    ("Check the travel cloak for damage", [_row("attack", "npc:bran")], "look", "item:cloak"),
    ("I put my travel cloak away", [_row("equip", "item:cloak")], "unequip", "item:cloak"),
    ("I take off my travel cloak and sell it to Bran", [_row("sell", "item:cloak", 0.9, second_target_id="npc:bran")], "sell", "item:cloak"),
    ("I catch my breath", [_row("act")], "rest", None),
    ("keep watch", [_row("order", "npc:bran")], "wait", None),
    ("What's here?", [_row("status")], "look", None),
])
def test_the_verb_a_line_begins_with_says_what_is_done(monkeypatch, line: str, rows: list[dict[str, Any]], family: str,
                                                       target: str | None) -> None:
    reading = _read(monkeypatch, line, *rows).reading
    assert reading is not None and (reading.family, reading.target_id or None) == (family, target), line


GUARDS = (SceneEntity("npc:gate", "person", ("Aldo", "guard"), here=True), SceneEntity("npc:far", "person", ("Berta", "guard")))


def test_the_one_here_is_meant_before_the_one_in_the_next_town(monkeypatch) -> None:
    reading = _read(monkeypatch, "I greet the guard", _row("talk", "npc:far", 0.9), scene=SceneView(GUARDS)).reading
    assert reading is not None and reading.target_id == "npc:gate"


def test_two_here_are_asked_between_until_one_was_just_named(monkeypatch) -> None:
    both = SceneView((GUARDS[0], SceneEntity("npc:far", "person", ("Berta", "guard"), here=True)))
    asked = _read(monkeypatch, "I greet the guard", _row("talk", "npc:gate", 0.9), scene=both)
    assert asked.reading is None and [row.target_id for row in asked.between] == ["npc:gate", "npc:far"]
    named = {"runtime_state": {"recent_interactions": [{"player_input": "I wave to Berta", "sequence": 1}]}}
    told = _read(monkeypatch, "I greet the guard", _row("talk", "npc:gate", 0.9), scene=both, document=named).reading
    assert told is not None and told.target_id == "npc:far"
    speaking = SceneView(both.entities, focus_id="npc:far")
    focus = _read(monkeypatch, "I greet the guard", _row("talk", "npc:gate", 0.9), scene=speaking).reading
    assert focus is not None and focus.target_id == "npc:far"


def test_a_guard_whoever_it_is_and_a_full_name_are_not_asked_about(monkeypatch) -> None:
    both = SceneView((GUARDS[0], SceneEntity("npc:far", "person", ("Berta", "guard"), here=True)))
    for line in ("I greet one of the guard", "I greet a guard", "I greet Aldo"):
        reading = _read(monkeypatch, line, _row("talk", "npc:gate", 0.9), scene=both).reading
        assert reading is not None and reading.target_id == "npc:gate", line


def test_day_work_asked_about_is_no_board_of_jobs(monkeypatch) -> None:
    """The Hollowmere month: "What day work is there for me here?" told only where the guild's board hangs."""
    read = _read(monkeypatch, "What day work is there for me here?", _row("broker", None, 0.8))
    assert (read.reading.family, read.reading.asks) == ("work", True)
    read = _read(monkeypatch, "I ask who takes on hands for pay here today", _row("talk", "npc:bran", 0.4), _row("talk", "npc:mira", 0.4),
                 question="Who do you want to ask?")
    assert (read.reading.family, read.reading.asks) == ("work", True)
    read = _read(monkeypatch, "What else does the board have for me?", _row("broker", None, 0.8)).reading
    assert (read.family, read.slots.status) == ("status", ("boards",))


def test_what_the_hero_doesnt_know_is_said_with_whom_to_ask() -> None:
    document = {"simulation_state": {
        "world_model": {"npcs": {"npc:bran": {"name": "Bran"}, "npc:mira": {"name": "Mira"}}},
        "present_npc_state": {"present_npc_ids": ["npc:bran"]},
        "player_state": {"skills": {"archery": {"name": "Archery", "level": 2, "xp": 0}}}}}
    assert known_of(document, "npc:mira")[0].endswith("You could ask Bran.")
    assert known_of(document, "skill:archery")[0].startswith("Archery, rank 2")
    assert known_of(document, "skill:magic") == ["You have no skill called magic."]


@pytest.mark.parametrize("line, now", [
    ("How cold is it here, and why?", True), ("What's the weather like?", True), ("Why is it so cold?", True),
    ("What is the weather going to do?", False), ("Bran, how cold is it?", False)])
def test_how_cold_it_is_is_told_and_not_asked_back(monkeypatch, line: str, now: bool) -> None:
    read = _read(monkeypatch, line, _row("explore", "", 0.6, asks=True, slots={"forecast": True}), _row("check", "", 0.4, check="recall_lore"))
    assert (read.reading is not None and read.reading.slots.status == ("weather",)) is now, read
    if not now and not line.startswith("Bran"):  # what it will do, the hero reads in the sky
        assert read.reading is not None and read.reading.slots.forecast, read


def test_what_the_journal_has_already_is_recalled_without_a_roll() -> None:
    """The Hollowmere month: a quest taught that the beat quickens, and a failed roll said "Your mind comes back empty"."""
    beat = "The heartbeat quickens each dawn."
    simulation = {"world_facts": {"fact:beat": {"value": True, "known": True, "told": beat, "order": 1, "value_order": 1},
                                  "fact:hid": {"value": True, "known": False, "told": "The mill burned.", "order": 2, "value_order": 2}}}
    assert facts_recalled(simulation, "What do I know about the quickening beat?") == [f"You know: {beat}"]
    assert facts_recalled(simulation, "I try to remember the heartbeats") == [f"You know: {beat}"]
    for other in ("What do I know about the mill?", "I recall old battles fought at dawn", "I think hard", "What do I know of it?"):
        assert facts_recalled(simulation, other) == [], other


def test_the_way_asked_of_somebody_here_is_theirs_to_tell_and_nobody_sets_out(monkeypatch) -> None:
    """The narration gate of 2026-12-31: "Orik Stonewake, how do I get to Valecourt?" walked the hero there for hours."""
    for line in ("Bran, how do I get to the Old Mill?", "Which way is the Old Mill, Bran?", "I ask Bran how to get to the Old Mill",
                 "I ask Bran how I can get to the Old Mill"):
        reading = _read(monkeypatch, line, _row("move", "loc:mill", 0.9)).reading
        assert reading is not None and (reading.family, reading.target_id, reading.asks) == ("talk", "npc:bran", True), line
    for line in ("Bran, I walk to the Old Mill", "How do I get to the Old Mill?"):  # they set out; it is asked of nobody
        reading = _read(monkeypatch, line, _row("move", "loc:mill", 0.9)).reading
        assert reading is not None and reading.target_id == "loc:mill", line
