"""Playthrough: a bundled world's main story (docs/rpg/design/main-story.md, 1; Q-99, Q-118). Each world the app
ships carries its author's arc in its metadata; a new campaign checks it against the canon it launches from and begins
its main thread before the first save. The starter town is built from its readable source, Aurelia carries its arc in
its bundle and Vesper-9's force is a group written only as lore, so each takes its own way to the same thread."""
from __future__ import annotations

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES

ARCS = {
    "starter": ("The Lamp Under the Hill", "pressure:market-road:quarry-light", "pressure",
                ["quest:market-road:cellar-rats"], ["ward_fate"]),
    "aurelia": ("The Meridian Tithe", "faction:glass-synod", "group", ["quest:first-night-in-aurelia"], ["gate_fate"]),
    "vesper": ("Whose Yesterday", "ent:groups:helix-meridian", "group", ["ent:quests:clean-signal"], ["memory_title"]),
}


@pytest.mark.parametrize("world", sorted(ARCS))
def test_a_bundled_world_begins_its_author_s_main_story(launch, world: str) -> None:
    from app.apps.rpg.foundation.state.arc_book import main_thread

    title, force, kind, opening, epic = ARCS[world]
    play = launch(world, opening="last-call" if world == "vesper" else "")
    row = main_thread(play.simulation())
    assert row is not None, "the world's main story was left out at launch"
    throughline = row["throughline"]
    assert (throughline["title"], throughline["force"]["id"], throughline["force"]["kind"]) == (title, force, kind)
    assert throughline["force"]["name"]  # the force's own name, from the world
    assert (row["opening"], throughline["epic_facts"]) == (opening, epic)
    hidden = throughline["force"]["hidden_aims"]  # the act writer's, never the play screen's
    assert hidden and hidden[:60] not in str(play.public())


# Each opening that is not the story's own, its own first quest of the main story (Q-144), at its own place.
OWN_WAYS_IN = [
    ("starter", "market_district", "quest:market-road:spilled-load"),
    ("starter", "northern_road", "quest:market-road:broken-milestone"),
    ("starter", "old_quarry", "quest:market-road:dusk-at-the-quarry"),
    ("starter", "glimmerdeep_pass", "quest:market-road:runes-in-the-snow"),
    ("vesper", "borrowed-night", "ent:quests:a-day-for-a-bunk"),
    ("vesper", "black-rain-rising", "ent:quests:a-shift-nobody-worked"),
    ("aurelia", "guild-initiation", "quest:a-page-cut-from-the-registry"),
    ("aurelia", "moonroot-expedition", "quest:the-lost-scholars-notes"),
]


@pytest.mark.parametrize(("world", "opening", "quest_id"), OWN_WAYS_IN)
def test_each_opening_begins_the_main_story_on_its_own_first_quest(model, tmp_path, monkeypatch, world: str,
                                                                    opening: str, quest_id: str) -> None:
    from app.apps.rpg.foundation.state import access
    from app.apps.rpg.foundation.state.arc_book import main_thread
    from tests.rpg.playthrough.campaigns import Playthrough, launch_aurelia, launch_vesper, new_starter_game

    if world == "starter":
        session_id = new_starter_game(seed=7, starting_location=opening)
    elif world == "vesper":
        session_id, _ = launch_vesper(tmp_path, monkeypatch, opening=opening)
    else:
        session_id, _ = launch_aurelia(tmp_path, monkeypatch, opening=opening)
    simulation = Playthrough(session_id).simulation()
    row = main_thread(simulation)
    assert row is not None and row["opening"] == [quest_id]
    logged = {str(quest.get("quest_id") or quest.get("id")): quest for quest in access.quest_state_of(simulation)["quests"]}
    assert quest_id in logged, sorted(logged)
    from app.apps.rpg.rules.routines import hero_location

    quest = access.world_model_of(simulation)["quests"][quest_id]
    assert hero_location(simulation) in quest["locations"]  # it starts where the opening does


def test_the_starter_town_holds_back_its_giverless_seeds_while_act_1_runs(launch) -> None:
    """Q-118: At the Rusty Flagon seeds four quests. Rats in the Cellar is the arc's opening, Bran offers the rumour
    in play, and the two with no giver wait on the main thread until its act 1 ends."""
    from app.apps.rpg.foundation.state import access
    from app.apps.rpg.foundation.state.arc_book import main_thread

    play = launch("starter")
    row = main_thread(play.simulation())
    assert sorted(row["withheld"]) == ["quest:market-road:bandit-trail", "quest:market-road:quarry-lights"]
    logged = {str(quest.get("quest_id") or quest.get("id")) for quest in access.quest_state_of(play.simulation())["quests"]}
    assert "quest:market-road:cellar-rats" in logged
    assert not logged & set(row["withheld"])
