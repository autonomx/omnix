"""Playthrough: The Missing Guards (docs/rpg/design/deep-quests.md, section 12, step 4), taken from Captain Aldric in the
Market Road and followed to its last question, over the town, the road and the brush, through the production routes."""
from __future__ import annotations

from tests.rpg.playthrough import test_deep_quest as deep
from tests.rpg.playthrough.campaigns import POSTGRES, Playthrough, new_starter_game

pytestmark = POSTGRES
quiet = deep.quiet
TITLE = "The Missing Guards"
ALDRIC, WENNA, BRAN = "npc:aldric", "npc:wenna", "npc:bran"


def dig(play: Playthrough, spot: str, at: int, clue: str) -> None:
    for _ in range(25):
        deep.card(play, "I search it carefully.", "check", f"spot:market-road:{spot}", check="search")
        if clue in deep.found(play, at):
            return
    raise AssertionError(f"{clue} was not found in {spot}")


def go(play: Playthrough, where: str) -> None:
    """Up the road, past whoever is waiting on it."""
    for _ in range(4):
        play.turn(f"go to {where}")
        play.clear_the_road()
        if play.location().endswith(where.removeprefix("the ").casefold().replace(" ", "-")):
            return
    raise AssertionError(f"the hero never came to {where}")


def test_two_guards_are_looked_for_and_the_reason_is_found(recorded_model_calls, model, quiet) -> None:
    play = Playthrough(new_starter_game(seed=7, starting_location="market_district"))
    play.model, play.world, play.deep_quest = model, "starter", "quest:market-road:missing-guards"
    play.turn("I ask Captain Aldric about the missing guards.")
    assert play.quests()[TITLE]["status"] == "available" and not play.quests()[TITLE]["questions"]
    play.turn("I accept the quest The Missing Guards.")
    assert [row["state"] for row in play.quests()[TITLE]["questions"]] == ["open"]
    quiet(play)

    dig(play, "tack-rail", 0, "saddles")
    go(play, "the Northern Road")
    dig(play, "culvert", 0, "tabards")
    play.turn("I take the caravan guard's tabard.")
    assert "caravan guard's tabard" in play.inventory()
    assert deep.layer(play, 0)["state"] == "answered"
    quiet(play)
    assert deep.matter(play, "settle", "ride", "find-first").status_code != 200, "Wenna isn't here"
    go(play, "the Brushland")
    assert WENNA in play.present()
    assert deep.matter(play, "settle", "ride", "find-first").status_code == 200
    quiet(play)

    assert deep.matter(play, "follow", "ride").status_code == 200
    deep.ask(play, WENNA, "order")
    assert "wenna-tells" in deep.found(play, 1), "she trusts a hero who came by themself"
    quiet(play)
    go(play, "the Northern Road")
    for _ in range(25):
        if "old-stop" not in deep.found(play, 1):
            deep.card(play, "I look at the old stop.", "check", check="notice")
    assert "old-stop" in deep.found(play, 1), "the roped-off stop is there to be seen"
    go(play, "the Old Mill")
    dig(play, "burnt-wagon", 1, "mill-order")
    play.turn("I take the scorched paper.")
    assert "scorched paper" in play.inventory()
    quiet(play)

    go(play, "the Northern Road")
    go(play, "the Market Square")
    for _ in range(24):
        if ALDRIC not in play.present():
            play.turn("I wait an hour.")
        play.clear_the_road()
    deep.ask(play, ALDRIC, "order")
    assert deep.layer(play, 1)["state"] == "answered", "with a clue in hand, the captain says why"
    quiet(play)
    settled = deep.matter(play, "settle", "order", "read-out")
    assert settled.status_code == 200, settled.text[:300]
    row = deep.quest(play)
    assert row["status"] == "completed" and row["bottom"] and [at["state"] for at in row["layers"]] == ["settled"] * 2
    assert "read out in public" in str(play.public()), "the town talks of it"
    quiet(play)
