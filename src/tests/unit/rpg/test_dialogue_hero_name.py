"""Who knows the hero's name (Q-128): a person knows it once they have heard it; until then they are not told it."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state.changes import HeroNameHeard
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.dialogue.names import (gives_the_name, hears_hero_name, hero_as_known, knows_hero_name,
                                               names_the_hero, unnamed)
from app.apps.rpg.session.campaign_state import _to_v28_hero_name
from tests.support.rpg_reading import planned

PELL, COLETTE, MARA = "npc:pell", "npc:colette", "npc:mara"
HERO = {"name": "Lonewarrior", "pronouns": "they/them"}


def _simulation(*, knowing: list[str] | None = None, companions: list[str] | None = None) -> dict[str, Any]:
    return {
        "present_npc_state": {"present_npc_ids": [PELL, COLETTE]},
        "dialogue": {"knows_hero_name": list(knowing or [])},
        "player_state": {"party_state": {"companions": [{"npc_id": npc_id} for npc_id in companions or []]}},
        "world_model": {"npcs": {
            PELL: {"name": "Pell Sato", "role": "kiosk keeper", "location_id": "loc:platform"},
            COLETTE: {"name": "Colette Moreau", "role": "night kiosk", "location_id": "loc:platform"},
        }},
    }


def test_a_stranger_is_not_told_the_heros_name() -> None:
    plan = planned(_simulation(), PELL, "I walk up to Pell.", hero=HERO)
    assert plan is not None
    assert "name" not in plan.hero and plan.hero["pronouns"] == "they/them"
    assert "name" not in plan.context()["hero"]


def test_one_who_has_heard_it_or_travels_with_the_hero_is_told_it() -> None:
    assert planned(_simulation(knowing=[PELL]), PELL, "Evening.", hero=HERO).hero["name"] == "Lonewarrior"
    companion = _simulation(companions=[PELL])
    assert knows_hero_name(companion, PELL)
    assert planned(companion, PELL, "Evening.", hero=HERO).hero["name"] == "Lonewarrior"


def test_the_heros_family_know_who_they_are() -> None:
    # The playtest: the hero's mother answered "I miss home" as she would a stranger's word.
    simulation = _simulation()
    simulation["family"] = {"ties": {
        "kin:hero:1:parent": {"id": "kin:hero:1:parent", "kind": "parent", "a": PELL, "b": "hero", "by": "birth"}}}
    hero = planned(simulation, PELL, "I miss home.", hero=HERO).hero
    assert (hero["name"], hero["to_them"]) == ("Lonewarrior", "their child")
    assert "to_them" not in planned(simulation, COLETTE, "I miss home.", hero=HERO).hero


def test_the_hero_giving_their_name_now_lets_the_speaker_answer_by_it() -> None:
    assert planned(_simulation(), PELL, '"I\'m Lonewarrior."', hero=HERO).hero["name"] == "Lonewarrior"
    assert planned(_simulation(), PELL, "I introduce myself to Pell.", hero=HERO).hero["name"] == "Lonewarrior"
    assert hero_as_known(_simulation(), PELL, HERO, "Two ration bars.") == {"pronouns": "they/them"}


def test_what_counts_as_saying_the_name() -> None:
    assert names_the_hero("hi, i'm lonewarrior", "Lonewarrior")  # the whole name, any case
    assert not names_the_hero("the lone warrior walks in", "Lonewarrior")
    assert names_the_hero("Call me Aria.", "Aria Vell")  # a first name, as written
    assert names_the_hero("They call me aria vell", "Aria Vell")
    assert not names_the_hero("I will pay.", "Will Ash")  # a first name that is also a word, only capitalised
    assert gives_the_name("I tell her my name.", "Lonewarrior")
    assert not gives_the_name("What is your name?", "Lonewarrior")


def test_everyone_present_hears_the_name_and_keeps_it() -> None:
    heard = hears_hero_name(_simulation(), PELL, "Lonewarrior", '"Lonewarrior, at your service."', "Welcome.")
    assert heard == HeroNameHeard(npc_ids=(PELL, COLETTE))
    # The speaker saying it, knowing it, lets the others here hear it.
    assert hears_hero_name(_simulation(knowing=[PELL]), PELL, "Lonewarrior", "Two bars.",
                           '"Here you go, Lonewarrior."') == HeroNameHeard(npc_ids=(COLETTE,))
    assert hears_hero_name(_simulation(), PELL, "Lonewarrior", "Two bars.", '"Here you go."') is None
    assert hears_hero_name(_simulation(knowing=[PELL, COLETTE]), PELL, "Lonewarrior", "I'm Lonewarrior.", "") is None

    document = {"simulation_state": {"dialogue": {"knows_hero_name": [MARA]}}}
    after, _ = reduce(document, [HeroNameHeard(npc_ids=(PELL, MARA, PELL))])
    assert after["simulation_state"]["dialogue"]["knows_hero_name"] == [MARA, PELL]


def test_a_speaker_who_has_not_heard_it_is_told_the_scene_without_it() -> None:
    scene = {"just_happened": ["Lonewarrior bought a stim patch."], "this_scene": [{"hero_said": "hi", "answer": "x"}]}
    assert unnamed(scene, "Lonewarrior") == {"just_happened": ["the hero bought a stim patch."],
                                              "this_scene": [{"hero_said": "hi", "answer": "x"}]}


def test_an_older_campaign_keeps_everyone_the_hero_talked_with_knowing_the_name() -> None:
    document = {"simulation_state": {
        "dialogue": {"exchanges": {PELL: [{"player": "hi", "npc": "evening"}], COLETTE: []}},
        "people_memory": {MARA: [{"memory_id": "m1", "text": "The hero promised to come back."}]},
    }}
    upgraded = _to_v28_hero_name(document)
    assert upgraded["simulation_state"]["dialogue"]["knows_hero_name"] == [MARA, PELL]
    assert _to_v28_hero_name(upgraded)["simulation_state"]["dialogue"]["knows_hero_name"] == [MARA, PELL]
    assert _to_v28_hero_name({"simulation_state": {}})["simulation_state"]["dialogue"] == {"knows_hero_name": []}
