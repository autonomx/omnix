"""Playthrough: the player rolls the hero's dice (docs/rpg/design/dice.md, Q-123 to Q-127). With Click to roll on, a
turn whose action rolls is offered first and costs nothing; Roll plays it, and the numbers rolled are the numbers the
rule rolled."""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES
ROLL_FIRST = {"x-omnix-rpg-roll-first": "1"}
PERSUADE = "I try to persuade Liora Fen to show me the way through the gate."


def _offer(play, command: str) -> dict:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": command},
                                headers=ROLL_FIRST)
    assert response.status_code == 200, response.text[:500]
    body = response.json()
    assert body["turn_taken"] is False, body
    return body["roll_offer"]


def _roll(play, offer: dict, command: str):
    return play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": command,
                                                                               "card": offer["card"]},
                            headers=ROLL_FIRST)


def test_a_check_is_offered_free_then_rolled_to_the_same_numbers(launch) -> None:
    play = launch("aurelia")
    turns, revision = play.turn_count(), play.revision()
    offer = _offer(play, PERSUADE)
    assert (offer["label"], offer["low"], offer["high"], offer["against"], offer["against_label"]) == (
        "Persuade · Liora Fen", 1, 20, 13, "Difficulty")
    assert "natural" not in offer and "total" not in offer and "result" not in offer  # the roll is not known yet
    assert offer["card"]["rolled"] is True and offer["card"]["offered_turn"] == turns
    assert (play.turn_count(), play.revision()) == (turns, revision)  # nothing was taken or saved
    assert "last" not in (play.simulation().get("checks") or {})
    assert _offer(play, PERSUADE) == offer  # asked again, the same offer

    rolled = _roll(play, offer, PERSUADE)
    assert rolled.status_code == 200, rolled.text[:500]
    (shown,) = rolled.json()["outcome"]["presentation"]["rolls"]
    last = play.simulation()["checks"]["last"]
    assert (shown["natural"], shown["bonus"], shown["total"], shown["against"], shown["result"]) == (
        last["natural"], last["bonus"], last["total"], last["difficulty"], last["band"])
    assert shown["bonus"] == offer["bonus"] and play.turn_count() == turns + 1

    stale = _roll(play, offer, PERSUADE)  # the offer was for the turn before
    assert stale.status_code == 409 and "stale_card" in stale.text, stale.text[:300]
    assert play.turn_count() == turns + 1


def test_without_click_to_roll_the_turn_rolls_and_shows_its_dice(launch) -> None:
    play = launch("aurelia")
    persuaded = play.turn(PERSUADE)
    (shown,) = persuaded["outcome"]["presentation"]["rolls"]
    assert shown["label"] == "Persuade · Liora Fen" and shown["natural"] == play.simulation()["checks"]["last"]["natural"]
    talked = play.turn("I ask Liora Fen how she is today.")
    assert talked["outcome"]["presentation"]["rolls"] == []  # talk rolls no dice
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": "I ask Liora Fen about the gate."}, headers=ROLL_FIRST)
    assert response.status_code == 200 and response.json().get("turn_taken") is not False  # nothing to offer


def test_a_fights_attack_and_breaking_away_are_offered_then_rolled(launch) -> None:
    play = launch("aurelia")
    play.to_the_wild()
    turns = play.turn_count()
    offer = _offer(play, "I attack the Echo Wolf.")
    assert offer["label"] == "Attack · Echo Wolf" and offer["against_label"] == "Defense"
    assert not play.combat().get("active") and play.turn_count() == turns
    rolled = _roll(play, offer, "I attack the Echo Wolf.")
    assert rolled.status_code == 200, rolled.text[:500]
    labels = [row["label"] for row in rolled.json()["outcome"]["presentation"]["rolls"]]
    assert labels[:2] == ["Initiative", "Attack · Echo Wolf"] and set(labels[2:]) <= {"Damage"}
    if not play.combat().get("active"):
        return  # one blow ended it
    play.turn("I end my turn.")  # breaking away takes a whole one (action-points.md, 3)
    if not play.combat().get("active"):
        return  # the wolf ran
    flee = _offer(play, "I flee from the Echo Wolf.")
    assert flee["label"] == "Break away" and flee["against_label"] == "Needed"
    fled = _roll(play, flee, "I flee from the Echo Wolf.")
    assert fled.status_code == 200, fled.text[:500]
    assert [row["label"] for row in fled.json()["outcome"]["presentation"]["rolls"]] == ["Break away"]
