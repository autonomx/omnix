"""The journal is the hero's own account of the day: the game's lines in the first person (RQ-7.1)."""
from __future__ import annotations

from app.apps.rpg.narration.campaign_journal_runtime import _first_person, advance_campaign_journal_for_turn


def test_the_games_lines_become_the_heros_own() -> None:
    assert _first_person("You break away; a parting blow follows you. You escape; the fight yields you nothing.") == (
        "I break away; a parting blow follows me. I escape; the fight yields me nothing.")
    assert _first_person("Your wound closes. You are rested.") == "My wound closes. I am rested."
    assert _first_person("You spend 2 points: you learn Triage, if you can, with what you carry.") == (
        "I spend 2 points: I learn Triage, if I can, with what I carry.")
    assert _first_person("You sleep in the room you paid for, and the wolf that knows you stays with you.") == (
        "I sleep in the room I paid for, and the wolf that knows me stays with me.")
    assert _first_person("The fight begins: you against the wolf.") == "The fight begins: me against the wolf."


def test_a_days_entry_tells_what_happened_not_what_was_typed() -> None:
    runtime: dict = {}
    for turn, (typed, told) in enumerate((
        ("go to Starfall Village", "You travel to Starfall Village; the road takes 20 minutes."),
        ("attack the echo wolf", "You hit the Echo Wolf for 3 (7 of 10 left). The Echo Wolf hits you for 2 (98 of 100 left)."),
    ), start=1):
        runtime = advance_campaign_journal_for_turn(
            runtime_state=runtime, turn_index=turn, player_input=typed,
            turn_contract={"player_input": typed, "resolved_result": {"summary": told}})
    entry = runtime["player_journal"]["entries"][-1]
    assert entry["text"] == ("I travel to Starfall Village; the road takes 20 minutes. I hit the Echo Wolf for 3 "
                             "(7 of 10 left). The Echo Wolf hits me for 2 (98 of 100 left).")
    assert "go to" not in entry["text"]


def test_what_happened_as_the_turn_began_is_noted_beside_the_turns_own_entry() -> None:
    """Q-1130: an aside holds no words of the player's, and leaves the turn its own entry."""
    runtime: dict = {}
    for typed, told, aside in (("", "A stranger demands coin.", True),
                               ("I look around the inn.", "You look around the inn.", False),
                               ("I look around the inn.", "You look around the inn.", False)):
        runtime = advance_campaign_journal_for_turn(
            runtime_state=runtime, turn_index=1, player_input=typed, aside=aside,
            happened={"place": "loc:inn", "text": told},
            turn_contract={"player_input": typed, "resolved_result": {"summary": told}})
    entry = runtime["player_journal"]["entries"][-1]
    assert entry["actions"] == ["I look around the inn."] and entry["source_turns"] == [1]  # the turn's own, once
    assert [row["text"] for row in entry["happened"]] == ["A stranger demands coin.", "You look around the inn."]


def _day(*told: str, to_do: tuple[str, ...] = ()) -> str:
    runtime: dict = {}
    for turn, summary in enumerate(told, start=1):
        runtime = advance_campaign_journal_for_turn(
            runtime_state=runtime, turn_index=turn, player_input="x", to_do=to_do,
            turn_contract={"player_input": "x", "resolved_result": {"summary": summary}})
    return runtime["player_journal"]["entries"][-1]["text"]


def test_the_days_entry_leaves_out_who_was_there_to_see_and_what_a_seller_lists() -> None:
    assert _day("You notice: Dall (warden), Kerrow (broker). You take the slip.",
                "Vosk offers: A drink (1 silver), A bed (6 silver). Nothing is sold until you name one. You speak with Vosk.",
                "They say who takes on hands: Hands are wanted today for the weavers.") == "I take the slip. I speak with Vosk."


def test_the_days_entry_leaves_out_dice_listings_and_the_price_of_points() -> None:
    """What the play screen tells the player is not all the hero's to write: a day read back as prices, practice and
    dice ("d20 1 + 2 = 3 against 11") with nobody's account in it."""
    text = _day(
        "Oren answers (neutral). They sell Pocket Revolver for 90 credits.",
        "You pay 90 credits to Oren for Pocket Revolver. The transaction is complete.",
        "You try to steal (Bundle of rounds): d20 1 + 2 = 3 against 11, a failure. Oren saw it. Your Stealth practice "
        "grows (15/50). Mara arrives. Here: Mara (asleep), Oren.",
        "Oren answers (friendly).")
    assert text == ("I speak with Oren. I pay 90 credits to Oren for Pocket Revolver. I try to steal (Bundle of rounds), "
                    "and fail. Oren saw it.")


def test_a_fight_over_is_told_by_how_it_ended_and_a_trouble_by_its_last_news() -> None:
    text = _day(
        "The Drone bars your way: fight, break away, slip past, or talk it down. Word comes of The Strike: it grows worse.",
        "You use Double Tap. Your shot hits the Drone for 3 (7 of 10 left). The Drone misses you.",
        "Your shot hits the Drone for 7, and the Drone falls. The fight is over. You gain 25 experience.",
        "You wait a while; time passes. Word comes of The Strike: it is held in check.")
    assert text == ("The Drone bars my way. My shot hits the Drone for 7, and the Drone falls. The fight is over. "
                    "I wait a while; time passes. Word comes of The Strike: it is held in check.")


def test_the_page_ends_on_what_the_heros_quests_ask_next_and_an_idle_day_is_empty() -> None:
    assert _day("You are rested.", to_do=("Scrubbers: Defeat 2 drones.",)).endswith(
        "I must remember this: Scrubbers: Defeat 2 drones.")
    assert _day("") == ""  # what was typed is no account of a day
