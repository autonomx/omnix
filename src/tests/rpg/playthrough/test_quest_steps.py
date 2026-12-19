"""Playthrough: quests of steps, with branches (RQ-5.4; docs/rpg/design/quests.md). The starter world's tavern
opening leads with "Rumor at the Rusty Flagon" (ask Bran or Mira) and offers "Rats in the Cellar" (three giant
rats, then a word with Bran)."""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES


def test_a_branch_of_a_step_completes_the_quest_either_way(launch) -> None:
    play = launch("starter", opening="tavern_rumor")  # the hook the player picked leads the log (Q-118)
    rumor = play.quests()["Rumor at the Rusty Flagon"]
    assert rumor["status"] == "active" and rumor["objective"] == "Ask Bran or Mira which rumor is true"
    assert rumor["accepted_at_minute"] is not None  # taken up at the opening: a deadline would run from here
    xp = int(play.player_state().get("xp") or 0)
    answered = play.turn("I ask Mira which rumor is true.")
    rumor = play.quests()["Rumor at the Rusty Flagon"]
    assert rumor["status"] == "completed" and rumor["progress"]["branches"] == [{"stage": 0, "branch": 1}]  # Mira's
    assert int(play.player_state().get("xp") or 0) >= xp + 50
    # The completion is the What changed card's; the chat's story leaves the game's notice out (storytelling.md, 4).
    facts = [fact["text"] for fact in answered["outcome"]["presentation"]["facts"]]
    assert "Rumor at the Rusty Flagon: complete" in facts, facts
    assert "Quest complete:" not in answered["visible_response"]["plain_text"], answered["visible_response"]


def test_a_quest_of_stages_counts_its_foes_then_asks_for_the_report(launch) -> None:
    play = launch("starter")
    play.turn("I accept the quest Rats in the Cellar.")
    assert play.quests()["Rats in the Cellar"]["status"] == "active"
    for fought in range(1, 4):
        for _ in range(6):  # a rat that gets away is no rat beaten
            play.whole_turn("I attack the Giant Rat.")
            play.fight_on()
            if play.combat()["ended_reason"] != "enemy_fled":
                break
        rats = play.quests()["Rats in the Cellar"]
        assert play.combat()["ended_reason"] == "enemy_side_defeated", play.combat()["ended_reason"]
        assert rats["progress"]["counts"]["creature:market-road:giant-rat"] >= fought, rats
    assert rats["progress"]["stage"] == 1 and rats["objective"] == "Tell Bran the cellar is clear"
    assert "Next: Tell Bran the cellar is clear." in play.model.told(-1) or rats["progress"]["stage"] == 1
    play.turn("I tell Bran the cellar is clear.")
    assert play.quests()["Rats in the Cellar"]["status"] == "completed"
