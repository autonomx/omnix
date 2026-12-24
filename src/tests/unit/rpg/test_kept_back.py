"""The watch over what a campaign still keeps back (docs/rpg/design/finds-and-old-stories.md, section 8) finds an
unread text, an unfound piece and an unfound place in what is sent, and lets each through from its own turn."""
from __future__ import annotations

import json

from app.apps.rpg.narration.game_master.direction_call import _palette
from app.apps.rpg.rules.dialogue.quests_told import offerable
from app.apps.rpg.rules.finds import quests_waiting
from app.apps.rpg.rules.quest.progress import fold_quest_offer
from app.apps.rpg.session.turn.scene import scene_view
from tests.rehearsal.rpg.kept_back import found_in, strings
from tests.unit.rpg.finds_world import LETTER_TEXT, SEEN, STORY, TOLD, TRUTH, finds_world

_LOFT = {"name": "The Net Mender's Loft", "description": "Nets hang from every beam up here.", "hidden": True}


def _simulation(**finds) -> dict:
    simulation = finds_world()["simulation_state"]
    simulation["world_model"]["locations"]["location:loft"] = dict(_LOFT)
    if finds:
        simulation["finds"] = finds
    return simulation


def test_an_unread_letter_is_found_whatever_was_escaped_or_cut_off() -> None:
    simulation = _simulation()
    sent = json.dumps({"seen": f"A page:\n{LETTER_TEXT}"}, ensure_ascii=True)
    assert found_in(json.dumps({"content": sent}), simulation) == ["text:letter, unread"]
    assert found_in(LETTER_TEXT[:-4], simulation) == ["text:letter, unread"]
    assert found_in(sent, _simulation(read={"text:letter": {"minute": 5}})) == []


def test_each_line_of_a_story_is_let_through_from_its_own_turn() -> None:
    everything = "\n".join(strings({"a": [SEEN, TOLD], "b": TRUTH, "c": "The boat that was mended"}))
    assert found_in(everything, _simulation()) == [
        f"{STORY}'s name", f"{STORY}'s shoe, unfound", f"{STORY}'s truth", f"{STORY}'s end, unknown"]
    held = {"pieces": {"shoe": 5}}
    assert found_in(everything, _simulation(stories={STORY: held})) == [f"{STORY}'s truth", f"{STORY}'s end, unknown"]
    known = {"pieces": {"shoe": 5, "wall": 6}, "known_at": 6}
    assert found_in(everything, _simulation(stories={STORY: known})) == [f"{STORY}'s truth"]


def test_a_quest_an_old_story_opens_waits_for_its_fact_in_every_list() -> None:
    simulation = _simulation()
    world = simulation["world_model"]
    world["old_stories"][0]["comes_of_it"] = [{"kind": "fact", "fact": "boat_known"}]
    world["quests"] = {
        "quest:ladder": {"id": "quest:ladder", "title": "Where the ladder comes out", "requires": {"boat_known": True}},
        "quest:toll": {"id": "quest:toll", "title": "Who paid the ferryman's toll"},
        "quest:rope": {"id": "quest:rope", "title": "The rope nobody cut"}}
    world["fact_effects"] = [{"when": {"boat_known": True}, "quest": {"opens": "quest:toll"}},
                             {"when": {"boat_known": False}, "quest": {"opens": "quest:rope"}}]
    titles = "\n".join(row["title"] for row in world["quests"].values())
    assert found_in(titles, simulation) == [f"{quest}, which an old story opens" for quest in ("quest:ladder", "quest:toll")]
    assert quests_waiting(simulation) == {"quest:ladder", "quest:toll"}

    def named() -> set[str]:
        return {row.entity_id for row in scene_view(simulation, {}).entities if row.kind == "quest"} & set(world["quests"])
    assert named() == set(_palette(simulation)["quests"]) == {"quest:rope"}

    def offered() -> set[str]:
        return {row["id"] for row in offerable(simulation, world, {"location_id": "location:quay"}, "npc:orik")}

    for row in world["quests"].values():
        row["giver_id"] = "npc:orik"
    assert offered() == {"quest:rope"}  # the second review: the toll has no ``requires``, and he offered it at once
    assert fold_quest_offer({"simulation_state": simulation}, {"quest_id": "quest:toll"}).refused == "its facts close it"
    simulation["quest_state"] = {"quests": [{**world["quests"]["quest:toll"], "quest_id": "quest:toll", "status": "active"}]}
    assert quests_waiting(simulation) == {"quest:ladder"} and "quest:toll" in _palette(simulation)["quests"]
    assert found_in(titles, simulation) == ["quest:ladder, which an old story opens"]
    simulation["quest_state"]["quests"][0]["status"] = "held"  # made, and nobody has offered it
    assert quests_waiting(simulation) == {"quest:ladder", "quest:toll"}
    simulation["quest_state"] = {"quests": []}
    simulation["world_facts"] = {"boat_known": {"value": True}}
    assert offered() == set(world["quests"])
    assert found_in(titles, simulation) == [] and quests_waiting(simulation) == set()
    assert named() == set(_palette(simulation)["quests"]) == set(world["quests"])


def test_a_hidden_place_is_named_only_by_who_knows_it() -> None:
    simulation = _simulation()
    fact = "Emil slept in the net mender's loft that winter."
    simulation["world_model"]["knowledge"] = [{"npc_id": "npc:orik", "facts": [{"fact_id": "loft", "text": fact}]}]
    name = "location:loft's name, unfound"
    assert found_in(fact, simulation) == [name]
    assert found_in(fact, simulation, prompt=True) == []  # sent with the person whose fact it is
    assert found_in(f"{fact} Near: The Net Mender's Loft.", simulation, prompt=True) == [name]
    simulation["dialogue"] = {"known_facts": {"npc:orik": ["loft"]}}
    assert found_in(fact, simulation) == []
    simulation["world_model"]["locations"]["location:loft"]["hidden"] = False
    assert found_in(f"{_LOFT['name']} {_LOFT['description']}", simulation) == []
