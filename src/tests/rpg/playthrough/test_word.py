"""Playthrough: word (docs/rpg/design/news-and-reputation.md, section 16). A fight won in the wild is a word of the
hero's; where only the party saw it, a record never told; where someone outside the party saw it, released at the
nearest settlement on the day its witnesses would get there, when that settlement is within its weight's reach, and
otherwise a record only (Q-410: a lone witness lowers the weight to 1, which reaches no other settlement)."""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES


def test_a_fight_won_in_the_wild_is_the_heros_word_released_when_its_witnesses_reach_a_town(launch) -> None:
    play = launch("starter")
    play.to_the_wild()  # creatures and bandits are met where no one lives (encounters.md)
    for _ in range(8):  # one that flees is no fight won, and bare hands may lose to the strongest of them
        play.whole_turn("I attack the Bandit.")
        play.fight_on()
        if play.combat().get("ended_reason") == "enemy_side_defeated":
            break
        play.to_the_wild()
    word = play.simulation()["word"]
    fights = [row for word_id, row in word["words"].items() if word_id.startswith("fight:")]
    assert fights, sorted(word["words"])
    fight = fights[0]
    assert fight["actor"] == "hero" and fight["subjects"] and fight["act"] == "defeated"
    due = word.get("due", {}).get(fight["id"])
    if not fight["witnesses"] or not due:
        # A record: proof that it happened, told nowhere (only the party saw it, or no settlement within its reach).
        assert fight["transmissions"] == [] and not due
        for _ in range(3):
            play.turn("wait until tomorrow morning")
        assert play.simulation()["word"]["words"][fight["id"]]["transmissions"] == []  # and it stays one
        return
    for _ in range(3):  # the witnesses reach the nearest town
        play.turn("wait until tomorrow morning")
    fight = play.simulation()["word"]["words"][fight["id"]]
    assert fight["transmissions"] and fight["transmissions"][0]["kind"] == "release"
    assert fight["id"] not in play.simulation()["word"].get("due", {})
