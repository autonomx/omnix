"""What a line says of the hero's quests that the model's reading missed (session/turn/intent_quests.py)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView
from app.apps.rpg.session.turn.intent_lists import by_price, weapon_first
from app.apps.rpg.session.turn.intent_quests import as_reported, quest_managed, with_matters

LOG = {"quest_state": {"quests": [{"quest_id": "q:shift", "title": "The Empty Shift", "status": "active"},
                                  {"quest_id": "q:done", "title": "Old Debts", "status": "completed"}]}}


@pytest.mark.parametrize(("line", "action"), [
    ("I drop The Empty Shift.", "abandon"), ("I give up on The Empty Shift", "abandon"),
    ("I abandon the quest The Empty Shift.", "abandon"), ("I set The Empty Shift aside.", "inactive"),
    ("Set aside the empty shift", "inactive"), ("I put The Empty Shift aside for now", "inactive"),
    ("I take The Empty Shift back up", "active"), ("I pick up The Empty Shift again", "active"),
    ("I resume The Empty Shift", "active"), ("I ask Juno about The Empty Shift", ""),
    ("I drop my knife by The Empty Shift board", ""), ("I drop Old Debts", "")])
def test_a_quest_of_the_log_is_managed_by_its_title(line: str, action: str) -> None:
    found = quest_managed(LOG, line)
    assert (found.slots.quest_action if found else "") == action
    assert found is None or (found.family, found.target_id) == ("quest", "q:shift")


@pytest.mark.parametrize("line", ["I check my journal", "Open the quest log.", "I look at my quests", "Show me my journal"])
def test_the_log_is_opened_by_its_name(line: str) -> None:
    found = quest_managed(LOG, line)
    assert found is not None and (found.family, found.slots.status) == ("status", ("quests",))
    carried = {**LOG, "player_state": {"inventory_state": {"items": [{"item_id": "i:j", "name": "Orik's Journal"}]}}}
    assert (quest_managed(carried, line) is None) == ("journal" in line)  # one they carry is the one they mean


@pytest.mark.parametrize(("line", "told"), [
    ("What do I have to do for The Empty Shift?", True), ("Where do I go for The Empty Shift?", True),
    ("What's next in The Empty Shift?", True), ("What does The Empty Shift need me to do?", True),
    ("Juno, what do you know of The Empty Shift?", False), ("What do you think about The Empty Shift?", False)])
def test_what_a_quest_of_the_log_asks_is_told_from_the_log(line: str, told: bool) -> None:
    assert (quest_managed(LOG, line) is not None) == told


def test_a_word_to_the_fixer_of_a_job_that_is_done_reports_it() -> None:
    log = {"quest_state": {"quests": [{"quest_id": "broker:job:1", "opportunity_id": "job:1", "giver_id": "npc:nell",
                                       "title": "The Name", "status": "active"}]}}
    scene = SceneView((SceneEntity("npc:nell", "person", ("Nell",), here=True),
                       SceneEntity("broker:report:book|job:1", "broker", ("Report on The Name",), here=True)))
    told = IntentCandidate(family="talk", target_id="npc:nell", slots=ReadingSlots(topics=("broker:job:1",)))
    found = as_reported(told, scene, log)
    assert (found.family, found.target_id) == ("broker", "broker:report:book|job:1")
    for other in (replace(told, asks=True), replace(told, target_id="npc:static"), replace(told, slots=ReadingSlots())):
        assert as_reported(other, scene, log) is other
    assert as_reported(told, SceneView(scene.entities[:1]), log) is told  # the work itself isn't done


def test_the_cheapest_of_what_is_sold_is_bought_unasked() -> None:
    sold = {"world_model": {"offers": {"npc:cook": [{"offer_id": "o:bowl", "price": {"copper": 4}},
                                                    {"offer_id": "o:twists", "price": {"copper": 2}}]}}}
    both = [IntentCandidate(family="buy", target_id=offer, target_kind="offer", confidence=0.35) for offer in ("o:bowl", "o:twists")]
    assert [row.target_id for row in by_price(both, "I buy the cheapest and eat it", sold)] == ["o:twists"]
    assert [row.target_id for row in by_price(both, "The most expensive one, please", sold)] == ["o:bowl"]
    assert by_price(both, "I buy something hot", sold) is both and by_price(both, "I buy the cheapest", {}) is both


def test_a_blow_with_a_weapon_in_the_pack_takes_it_in_hand() -> None:
    pack = {"items": [{"item_id": "i:pole", "name": "Hook-Pole", "category": "weapon"},
                      {"item_id": "i:knife", "name": "Utility Knife", "category": "weapon"}], "equipment": {"main_hand": "i:knife"}}
    simulation = {"player_state": {"inventory_state": pack}}
    blow = [IntentCandidate(family="attack", target_id="npc:hesk", target_kind="person", confidence=0.9)]
    [drawn] = weapon_first(blow, "I attack Hesk with my hook-pole", simulation)
    assert (drawn.family, drawn.target_id) == ("equip", "i:pole")
    for line in ("I attack Hesk", "I attack Hesk with my utility knife", "I attack Hesk with my fists"):
        assert weapon_first(blow, line, simulation) is blow


def test_a_matter_named_in_the_line_is_what_they_are_asked() -> None:
    wil = SceneEntity("npc:wil", "person", ("Wil",), here=True, topics=(
        ("work", "work, a job, a task"), ("told:1", "Lomax, last night, the picket, crane four"), ("quiet", "quiet day, money")))
    asked = IntentCandidate(family="talk", target_id="npc:wil", asks=True, slots=ReadingSlots(topics=("place:lanterns",)))
    line = "Wil, was Lomax up on crane four last night?"
    assert with_matters(asked, wil, line).slots.topics == ("told:1", "place:lanterns")
    assert with_matters(asked, wil, "Wil, how is Lomax?") is asked  # one word of it is no matter named
    named = IntentCandidate(family="talk", target_id="npc:wil", slots=ReadingSlots(topics=("quiet",)))
    assert with_matters(named, wil, line) is named  # what the model named of theirs stands
