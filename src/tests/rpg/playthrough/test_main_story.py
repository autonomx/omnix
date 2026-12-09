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
    from app.apps.rpg.rules.arc.threads import main_thread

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


def test_the_starter_town_holds_back_its_giverless_seeds_while_act_1_runs(launch) -> None:
    """Q-118: At the Rusty Flagon seeds four quests. Rats in the Cellar is the arc's opening, Bran offers the rumour
    in play, and the two with no giver wait on the main thread until its act 1 ends."""
    from app.apps.rpg.foundation.state import access
    from app.apps.rpg.rules.arc.threads import main_thread

    play = launch("starter")
    row = main_thread(play.simulation())
    assert sorted(row["withheld"]) == ["quest:market-road:bandit-trail", "quest:market-road:quarry-lights"]
    logged = {str(quest.get("quest_id") or quest.get("id")) for quest in access.quest_state_of(play.simulation())["quests"]}
    assert "quest:market-road:cellar-rats" in logged
    assert not logged & set(row["withheld"])
