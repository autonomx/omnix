"""Chatter's planner (docs/rpg/design/npc-chatter.md, 3 and 4): who talks, roughly what about, and what is never
handed to the writer."""
from __future__ import annotations

import copy
import json

import pytest

from app.apps.rpg.narration import chatter_lines
from app.apps.rpg.rules import chatter
from tests.unit.rpg.test_story_quests import LIORA, _document, _sim

HERE = "location:aurelia:arrival-grove"
ORIK, RHEA, MIRI = "npc:orik-stonewake", "npc:captain-rhea-sunward", "npc:miri-kestrel"


def _scene(*people: str) -> dict:
    simulation = _sim(copy.deepcopy(_document()))
    for npc in people:
        simulation["world_model"]["npcs"][npc]["location_id"] = HERE
        simulation["npc_index"].setdefault(npc, {})["location_id"] = HERE
    return simulation


def _choose(simulation: dict, number: int = 1, **kwargs) -> chatter.Chosen:
    return chatter.choose(simulation, recent=kwargs.pop("recent", ()), number=number, resting=kwargs.pop("resting", {}), **kwargs)


def _prompts(simulation: dict, numbers: int = 80, **kwargs) -> list[str]:
    plans = [_choose(simulation, number, **kwargs).plan for number in range(1, numbers + 1)]
    assert all(plans)
    return [chatter_lines.prompt(plan) for plan in plans]


def _talk(pair: tuple[str, str], *, place: str = HERE, thread: int = 1, about: str = "day:weather", subject: str = "day",
          words: tuple[str, str] = ("Mm.", "Aye.")) -> dict:
    return {"speakers": list(pair), "place_id": place, "subject": subject, "about": about, "thread": thread,
            "lines": [{"speaker": pair[0], "text": words[0]}, {"speaker": pair[1], "text": words[1]}]}


def test_two_people_at_the_heros_place_talk_and_the_choice_repeats() -> None:
    simulation = _scene(LIORA, ORIK)
    before = copy.deepcopy(simulation)
    first, again = _choose(simulation, 7).plan, _choose(simulation, 7).plan
    assert first == again
    assert set(first.speakers) == {LIORA, ORIK}
    assert simulation == before  # it reads and never writes


def test_strangers_are_heard_outdoors_but_not_where_the_author_wants_silence() -> None:
    simulation = _scene(LIORA, ORIK)
    place = simulation["world_model"]["locations"][HERE]
    assert place.get("talk") != "room"  # open ground: talk that matters hears only companions here
    assert _choose(simulation).plan is not None
    place["talk"] = "none"
    assert _choose(simulation).reason == "no_one"


def test_one_person_or_a_fight_makes_no_talk() -> None:
    assert _choose(_scene(LIORA)).reason == "no_one"
    fighting = _scene(LIORA, ORIK)
    fighting["combat_state"] = {"active": True}
    assert _choose(fighting).reason == "no_one"


def test_never_the_one_the_hero_just_spoke_to() -> None:
    simulation = _scene(LIORA, ORIK, RHEA)
    simulation["tick"] = 9
    simulation.setdefault("dialogue", {})["exchanges"] = {LIORA: [{"player": "Hi", "npc": "Hm", "tick": 9}]}
    assert all(LIORA not in _choose(simulation, number).plan.speakers for number in range(1, 20))
    simulation["tick"] = 12  # a talk three turns ago holds nobody back
    assert any(LIORA in _choose(simulation, number).plan.speakers for number in range(1, 20))


def test_in_a_room_of_two_the_one_the_hero_spoke_to_turns_to_the_other() -> None:
    """Found in play (2026-12-20): at the Undertone, once the hero had talked with one of the two there, neither
    said another word until the next turn."""
    simulation = _scene(LIORA, ORIK)
    simulation["tick"] = 9
    simulation.setdefault("dialogue", {})["exchanges"] = {LIORA: [{"player": "Hi", "npc": "Hm", "tick": 9}]}
    assert set(_choose(simulation).plan.speakers) == {LIORA, ORIK}


@pytest.mark.parametrize("change", [
    lambda sim: sim.setdefault("people_memory", {}).update({LIORA: [{"memory_id": "m", "kind": "saw", "event": "attacked"}]}),
    lambda sim: sim["world_model"]["npcs"][LIORA].update({"hidden": True}),
    lambda sim: sim["world_model"]["npcs"][LIORA].update({"dead": True}),
    lambda sim: sim["world_model"]["npcs"][LIORA].update({"age_band": "child", "stage": "infant"}),
])
def test_a_foe_the_hidden_the_dead_and_an_infant_say_nothing(change) -> None:
    simulation = _scene(LIORA, ORIK)
    change(simulation)
    assert _choose(simulation).reason == "no_one"


def test_the_pair_heard_least_here_goes_first() -> None:
    simulation = _scene(LIORA, ORIK, RHEA)
    recent = [_talk((LIORA, ORIK), thread=3), _talk((LIORA, RHEA), thread=3)]
    assert {frozenset(_choose(simulation, number, recent=recent).plan.speakers) for number in range(1, 25)} == {
        frozenset((ORIK, RHEA))}


def test_two_who_have_talked_three_times_running_rest_for_five() -> None:
    simulation = _scene(LIORA, ORIK)
    key = chatter.pair_key(LIORA, ORIK)
    run: dict = {}
    resting: dict = {}
    for _ in range(3):
        run, resting = chatter.after_talking(run, resting, key)
    assert resting == {key: 5} and run == {}
    heard = []
    for number in range(1, 8):
        chosen = _choose(simulation, number, resting=resting)
        resting = chosen.resting
        heard.append(chosen.reason)
    assert heard == ["resting"] * 5 + ["", ""]


def test_a_resting_pairs_count_runs_down_with_nobody_else_there() -> None:
    key = chatter.pair_key(LIORA, ORIK)
    chosen = _choose(_scene(LIORA), resting={key: 2})
    assert chosen.reason == "no_one" and chosen.resting == {key: 1}


def test_another_pair_between_breaks_the_run() -> None:
    run, resting = chatter.after_talking({"pair": "a|b", "count": 2}, {}, "a|c")
    assert run == {"pair": "a|c", "count": 1} and resting == {}


def test_they_go_on_about_half_the_time_and_three_exchanges_at_most() -> None:
    simulation = _scene(LIORA, ORIK)
    first = [_talk((LIORA, ORIK), words=("You're favouring that knee.", "I'm leaning."))]
    plans = [_choose(simulation, number, recent=first).plan for number in range(1, 101)]
    going_on = [plan for plan in plans if plan.thread == 2]
    assert 30 <= len(going_on) <= 70
    assert going_on[0].about == "day:weather" and going_on[0].last_time[0][0]["said"] == "You're favouring that knee."
    third = [_talk((LIORA, ORIK)), _talk((LIORA, ORIK), thread=2), _talk((LIORA, ORIK), thread=3)]
    assert all(_choose(simulation, number, recent=third).plan.thread == 1 for number in range(1, 40))


def test_a_deed_is_talked_of_only_when_both_saw_it() -> None:
    simulation = _scene(LIORA, ORIK)
    row = {"memory_id": "m:1", "kind": "saw", "event": "won_a_fight", "subject": "hero", "day": 1,
           "text": "I saw the hero win a fight against three bandits on the mill road."}
    simulation.setdefault("people_memory", {})[LIORA] = [row]
    assert not any("bandits" in text for text in _prompts(simulation))
    simulation["people_memory"][ORIK] = [{**row, "memory_id": "m:2"}]
    told = [text for text in _prompts(simulation) if "bandits" in text]
    assert told and not any("the hero won" in text for text in told)  # nobody in the world says "the hero"


def test_those_who_travel_with_the_hero_know_what_to_call_them() -> None:
    simulation = _scene(LIORA, ORIK)
    simulation.setdefault("player_state", {})["name"] = "Wren Ashlock"
    simulation["dialogue"] = {"knows_hero_name": [ORIK]}
    assert chatter.hero_called(simulation, (LIORA, ORIK))[0].startswith("the stranger")
    simulation["player_state"].setdefault("party_state", {})["companions"] = [{"npc_id": LIORA}]
    assert chatter.hero_called(simulation, (LIORA, ORIK))[0].startswith("Wren Ashlock")


def test_a_theft_or_a_threat_remembered_is_never_handed_over() -> None:
    simulation = _scene(LIORA, ORIK)
    rows = [{"memory_id": f"m:{event}", "kind": "saw", "event": event, "subject": "hero", "day": 1, "text": f"ZORBLAX {event}"}
            for event in ("saw_a_threat", "forced_a_lock", "saw_killing", "saw_deed")]
    simulation["people_memory"] = {LIORA: rows, ORIK: rows}
    assert not any("ZORBLAX" in text for text in _prompts(simulation))


def test_nothing_the_hero_has_not_learned_is_in_the_material() -> None:
    simulation = _scene(LIORA, ORIK)
    world = simulation["world_model"]
    world["npcs"][LIORA]["secrets"] = ["Liora buried the quarzen ledger beneath the mill"]
    world["npcs"][LIORA]["description"] = ("A guide of the marsh. Liora buried the quarzen ledger beneath the mill. "
                                           "The ferry stopped running last spring.")
    world["knowledge"][0]["facts"].append({"fact_id": "deep", "text": "The gate hums at the velvane hour.", "trust_needed": 5})
    simulation["word"] = {**simulation.get("word", {}), "words": {"w:1": {
        "id": "w:1", "day": 0, "text": "The toll on the drovane bridge has doubled.", "act": "told", "transmissions": []}}}
    prompts = _prompts(simulation, 120)
    for planted in ("quarzen", "velvane", "drovane", "ferry stopped"):
        assert not any(planted in text for text in prompts), planted
    assert any("guide of the marsh" in text for text in prompts)


def test_a_fact_someone_has_told_the_hero_is_old_news() -> None:
    simulation = _scene(LIORA, ORIK)
    simulation.setdefault("dialogue", {})["known_facts"] = {LIORA: ["ferry"]}
    assert any("ferry stopped running" in text for text in _prompts(simulation))


def test_while_someone_has_work_to_offer_their_worries_and_wants_stay_out(monkeypatch) -> None:
    simulation = _scene(LIORA, ORIK)
    assert any("Find her brother" in text for text in _prompts(simulation, 120))
    monkeypatch.setattr(chatter.talk, "offerable_ids", lambda _simulation, npc: ["quest:x"] if npc == LIORA else [])
    assert not any("Find her brother" in text for text in _prompts(simulation, 120))


def test_what_the_hero_wields_is_seen_and_the_pack_is_not() -> None:
    simulation = _scene(LIORA, ORIK)
    player = simulation["player_state"]
    player["inventory_state"] = {"items": [{"item_id": "w", "name": "Zarnblade"}, {"item_id": "s", "name": "Oxshield"},
                                           {"item_id": "p", "name": "Hidden Pearl"}],
                                 "equipment": {"main_hand": "w", "off_hand": "s"}}
    from app.apps.rpg.rules.interactions.items import inventory_items, is_worn

    if not any(is_worn(simulation, item) for item in inventory_items(simulation)):
        pytest.fail(f"the fixture's worn gear isn't read: {json.dumps(player)[:300]}")
    plan = _choose(simulation, subject="the_hero").plan
    assert "Zarnblade" in plan.material[0] and "Oxshield" in plan.material[0]
    assert "Pearl" not in chatter_lines.prompt(plan)


def test_with_a_child_there_only_everyday_things_and_a_cut_down_adult() -> None:
    simulation = _scene(LIORA, ORIK)
    world = simulation["world_model"]
    world["npcs"][ORIK] |= {"age_band": "child", "stage": "young_child"}
    world["npcs"][LIORA]["profile"] = {"bio": "Guide of the marsh.", "wants": "revenge on the drovane clan", "manner": "Dry.",
                                       "values": ["vendetta"], "interests": ["knives"], "temperament": {"temper": 5}}
    rows = [{"memory_id": "m", "kind": "saw", "event": "won_a_fight", "subject": "hero", "day": 1,
             "text": "I saw the hero win a fight against three bandits."}]
    simulation["people_memory"] = {LIORA: rows, ORIK: rows}
    recent = [_talk((LIORA, RHEA), words=("I'd gut him for the vendetta.", "Hush."))]
    for text in _prompts(simulation, 60, recent=recent):
        for planted in ("revenge", "vendetta", "knives", "bandits", "stranger nearby", "Guide of the marsh"):
            assert planted not in text.split("TALK: ", 1)[1], planted
        assert '"A_CHILD_IS_THERE":true' in text and "Dry." in text
    subjects = {_choose(simulation, number).plan.subject for number in range(1, 60)}
    assert subjects <= {"everyday", "each_other", "day"}


def test_a_relative_the_world_hides_is_neither_named_nor_hinted_at() -> None:
    simulation = _scene(ORIK, RHEA)
    people = simulation["world_model"]["npcs"]
    people[MIRI]["location_id"] = "location:aurelia:starfall-village"
    people[ORIK]["kin"] = [{"id": "kin:orik-miri", "tie": "sibling", "with": MIRI}]

    def told() -> chatter.ChatterPlan:
        return next(plan for number in range(1, 40) if ORIK in (plan := _choose(simulation, number).plan).speakers)

    assert "sibling" in told().family[ORIK] and "Miri" in chatter_lines.prompt(told())
    people[MIRI]["hidden"] = True
    assert told().family[ORIK] == frozenset() and "Miri" not in chatter_lines.prompt(told())


def test_someone_without_a_profile_keeps_one_habit_of_speech_and_the_authors_words_come_first() -> None:
    simulation = _scene(LIORA, ORIK)
    for npc in (LIORA, ORIK):
        for key in ("personality", "speech_style", "profile"):
            simulation["world_model"]["npcs"][npc].pop(key, None)
    manners = {_choose(simulation, number).plan.people[LIORA]["manner"] for number in range(1, 10)}
    assert len(manners) == 1 and manners <= set(chatter.HABITS)
    simulation["world_model"]["npcs"][LIORA]["speech_style"] = "Clipped, like orders."
    assert _choose(simulation).plan.people[LIORA]["manner"] == "Clipped, like orders."


def test_a_prompt_cut_to_size_keeps_its_rules_and_its_subject() -> None:
    simulation = _scene(LIORA, ORIK)
    simulation["world_model"]["npcs"][LIORA]["profile"] = {
        "bio": "Bio words. " * 60, "manner": "Speaks in half-jokes.", "wants": "to be left in peace",
        "interests": ["river songs " * 4] * 3, "values": ["plain dealing " * 4] * 3, "temperament": {"temper": 4}}
    recent = [_talk((LIORA, ORIK), thread=turn, words=("old words " * 14, "older words " * 14)) for turn in (1, 2)]
    plan = next(plan for plan in (_choose(simulation, number, recent=recent * 4).plan for number in range(1, 60))
                if plan.thread == 3)
    text = chatter_lines.prompt(plan)
    assert len(text) <= chatter_lines.PROMPT_MOST
    assert "Speaks in half-jokes." in text and "LAST_TIME" in text.split("TALK: ", 1)[1]
    assert all(piece in text for piece in plan.material)
    assert "no death" in text and "A_CHILD_IS_THERE" in text


@pytest.mark.parametrize(("provider", "stops"), [
    ("lmstudio", True), ("claude_cli", True), ("llamacpp", False), ("cerebras", True),
    ("https://api.example.com/v1", True), ("http://localhost:8080", False), ("http://127.0.0.1:8080", False),
    ("http://192.168.1.20:8000/v1", False), ("http://10.0.0.5", False), ("http://nas:8000", False),
    ("http://box.local:8000", False), ("http://[::1]:8000", False),
])
def test_only_a_model_that_frees_the_machine_when_stopped_is_used(provider: str, stops: bool) -> None:
    from types import SimpleNamespace

    from app.apps.rpg.session.chatter import can_be_stopped

    url = provider if "://" in provider else None
    asked = SimpleNamespace(provider_name="openai_compatible" if url else provider, config=SimpleNamespace(base_url=url))
    assert can_be_stopped(asked) is stops


def test_after_failures_it_waits_twice_as_long_each_time_up_to_ten_minutes() -> None:
    from app.apps.rpg.foundation.persistence.rpg_chatter_repository import wait_after

    assert [wait_after(count) for count in (0, 1, 2, 3, 4, 5, 6, 60)] == [0, 20, 40, 80, 160, 320, 600, 600]


def test_nobody_talks_of_a_hero_who_is_hidden_from_them() -> None:
    from app.apps.rpg.rules.crime.law import now

    simulation = _scene(LIORA, ORIK)
    assert any("is nearby, out of their talk" in text for text in _prompts(simulation))
    simulation["intrigue"] = {"hidden": {"place_id": HERE, "band": "success", "minute": now(simulation)}}
    assert not any("is nearby, out of their talk" in text for text in _prompts(simulation))


def test_a_quests_clue_is_kept_out_of_small_talk_and_its_everyday_words_are_not() -> None:
    from app.apps.rpg.rules.secrets import names_a_secret
    from tests.unit.rpg.deep_quest_world import layered_quest

    simulation, quest = _scene(LIORA, ORIK), layered_quest()
    quest["layers"][0]["clues"][0]["line"] = "Key 7 in. No name on it. The lantern oil went down the harbour steps."
    simulation["quest_state"]["quests"].append(quest)
    simulation["world_model"]["npcs"][LIORA]["description"] = (
        "She keeps every key she finds. The lantern oil went down the harbour steps at dawn.")
    prompts = _prompts(simulation, 120)
    assert any("She keeps every key she finds" in text for text in prompts)
    assert not any("lantern oil" in text for text in prompts)
    held = chatter.withheld(simulation)
    assert not names_a_secret("Mind the key, it sticks.", held) and names_a_secret("Key 7 in, the log says.", held)
