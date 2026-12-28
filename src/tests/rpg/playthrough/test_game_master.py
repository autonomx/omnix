"""Playthrough: the game master (evolution roadmap EV-0, part 1). Its panel answers from what the hero knows and
changes nothing; an answer that would tell a secret is withheld; a wish it offers is a card the player confirms; and
its direction, after a scene ends, reaches the campaign only through the proposal record, folded into the next turn."""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES
from tests.rpg.playthrough.scripted_model import Role

pytestmark = POSTGRES


def _ask(play, question: str) -> dict:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/game-master", json={"question": question})
    assert response.status_code == 200, response.text[:300]
    return response.json()["entry"]


def test_a_question_to_the_game_master_changes_nothing_and_is_logged(launch) -> None:
    play = launch("aurelia")
    play.turn("look around")
    revision, facts = play.revision(), play.facts()
    play.model.answer(Role.GAME_MASTER, {"answer": "You stand in Starfall Grove. The village lies along the path.",
                                         "wish": None})
    entry = _ask(play, "Where am I, and what could I do next?")
    assert entry["answer"].startswith("You stand in Starfall Grove") and entry["withheld"] is False
    assert play.revision() == revision and play.facts() == facts  # no turn, no change
    logged = play.client.get(f"/api/rpg/sessions/{play.session_id}/game-master").json()["entries"]
    assert logged[0]["question"] == "Where am I, and what could I do next?"
    calls = [call for call in play.model.calls if call.role is Role.GAME_MASTER]
    assert calls and "secrets" not in calls[-1].text  # its prompt holds what the hero knows, and no secret field


def test_an_answer_that_would_tell_a_secret_is_withheld(launch) -> None:
    play = launch("aurelia")
    secret = play.simulation()["world_model"]["npcs"]["npc:liora-fen"]["secrets"][0]
    play.model.answer(Role.GAME_MASTER, {"answer": f"Here is a truth: {secret}.", "wish": None})
    entry = _ask(play, "What is Liora hiding?")
    assert entry["withheld"] is True and secret not in entry["answer"]


def test_a_wish_offered_is_a_card_the_player_confirms(launch) -> None:
    play = launch("aurelia")
    play.model.answer(Role.GAME_MASTER, {"answer": "Then the road will bite harder.",
                                         "wish": {"kind": "danger", "value": "more"}})
    entry = _ask(play, "I want more danger.")
    assert entry["wish"] == {"kind": "danger", "value": "more"}
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": "Note: more danger.", "preference": entry["wish"]})
    assert response.status_code == 200, response.text[:300]
    assert play.simulation()["direction"]["wishes"] == [{"kind": "danger", "value": "more"}]
    # The panel shows the wishes standing; "as usual" takes one back.
    standing = play.client.get(f"/api/rpg/sessions/{play.session_id}/game-master").json()["wishes"]
    assert standing == {"danger": "more"}
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": "Note: the usual danger.", "preference": {"kind": "danger", "value": "usual"}})
    assert response.status_code == 200, response.text[:300]
    assert play.client.get(f"/api/rpg/sessions/{play.session_id}/game-master").json()["wishes"] == {}


def test_the_game_masters_direction_reaches_the_campaign_only_through_the_next_turn(launch) -> None:
    from app.apps.rpg.narration.game_master.direction_call import direct, trigger

    play = launch("aurelia")
    arrived = play.turn("go to Starfall Village")
    stored = play.stored()
    assert trigger({"turn_pipeline": {"changes": [{"type": "location_changed"}]}}, stored)
    play.model.answer(Role.GAME_MASTER, {"proposals": [
        {"kind": "gm_fact", "payload": {"fact": "festival_tonight", "value": True,
                                        "told": "Lanterns are strung for a festival tonight."},
         "reason": "the village should feel alive"},
        {"kind": "gm_move_person", "payload": {"npc_id": "npc:no-one", "location_id": "x"}, "reason": "?"}]})
    report = direct(play.session_id, stored, "the hero arrived", revision=play.revision())
    assert report["proposed"] == 1 and report["dropped"] == ["gm_move_person: no such npc"]
    assert "festival_tonight" not in play.simulation().get("world_facts", {})  # not yet: a proposal
    play.turn("look around")
    facts = play.simulation()["world_facts"]
    assert facts["festival_tonight"]["source"] == "game_master"
    assert "Lanterns are strung for a festival tonight." in play.public()["what_has_changed"]
    assert arrived  # the arrival's own turn made no direction call: it is a job after the commit


def _direct_turn(play, direction: dict) -> dict:
    # The words in the command too, as an older client sent them: the route keeps its own line, so they never
    # reach the journal or a later prompt.
    words = direction.get("text") or direction.get("withdraw") or ""
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": f"Direction: {words}", "direction": direction})
    assert response.status_code == 200, response.text[:300]
    return response.json()


def _directions(play) -> list[dict]:
    return play.client.get(f"/api/rpg/sessions/{play.session_id}/game-master").json()["directions"]


def test_a_direction_the_player_gives_the_game_master_is_answered_through_the_next_turn(launch) -> None:
    """game-master-directions.md: a direction is a turn with no time; the game master, asked because of it, answers it
    only through a checked proposal; the next turn folds both in, and the direction is done. The narrator never reads
    the player's words, and rewind takes the direction back."""
    from app.apps.rpg.narration.game_master.direction_call import DIRECTED, direct, trigger

    play = launch("aurelia")
    clock = play.simulation().get("world_clock")
    given = _direct_turn(play, {"text": "Make the next scene a chase through the market."})
    assert play.simulation().get("world_clock") == clock  # no time passes
    first = _directions(play)[0]["id"]
    assert first.startswith("direction:1:")  # numbered, and marked with its words
    assert _directions(play) == [{"id": first, "text": "Make the next scene a chase through the market.",
                                  "given_turn": 1, "status": "waiting"}]
    assert given["ok"] is not False
    assert trigger({"turn_pipeline": {"changes": [{"type": "direction_given"}]}}, play.stored()) == DIRECTED
    play.model.answer(Role.GAME_MASTER, {"proposals": [
        {"kind": "gm_complication", "payload": {"told": "A cutpurse bolts past, your purse in hand."},
         "reason": "the player asked for a chase", "answers": first, "fulfils": True}]})
    since = len(play.model.calls)
    report = direct(play.session_id, play.stored(), DIRECTED, revision=play.revision())
    assert report["proposed"] == 2  # the complication, and what came of the direction
    assert "Make the next scene a chase" in play.model.calls[since].text  # as DIRECTIONS, data in its prompt
    play.turn("look around")
    assert _directions(play)[0]["status"] == "done"
    assert "A cutpurse bolts past, your purse in hand." in play.public()["what_has_changed"]
    narrated = [call.text for call in play.model.calls if call.role is Role.NARRATION]
    assert narrated and not any("chase through the market" in text for text in narrated)


def test_a_direction_the_game_master_cannot_answer_stands_and_can_be_withdrawn(launch) -> None:
    from app.apps.rpg.narration.game_master.direction_call import DIRECTED, direct

    play = launch("aurelia")
    _direct_turn(play, {"text": "Bring back the smuggler from the docks."})
    first = _directions(play)[0]["id"]
    play.model.answer(Role.GAME_MASTER, {"proposals": [], "directions": [
        {"direction": first, "could_not": "No smuggler is known to the hero yet."}]})
    direct(play.session_id, play.stored(), DIRECTED, revision=play.revision())
    play.turn("look around")
    standing = _directions(play)[0]
    assert (standing["status"], standing["reason"]) == ("could_not", "No smuggler is known to the hero yet.")
    for text in ("Two.", "Three.", "Four, and as long as I like: " + "a wish, " * 60):  # no limit (Q-1129)
        _direct_turn(play, {"text": text})
    assert len(_directions(play)) == 4
    _direct_turn(play, {"withdraw": first})
    refused = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                               json={"command": "Withdraw that direction.", "direction": {"withdraw": first}})
    assert refused.status_code == 409 and "no longer stands" in refused.text
    assert [row["status"] for row in _directions(play)][-1] == "withdrawn"  # newest first: the oldest is last


def test_rewind_takes_a_direction_back(launch) -> None:
    play = launch("aurelia")
    _direct_turn(play, {"text": "A storm should come."})
    undone = play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={})
    assert undone.status_code == 200, undone.text[:300]
    assert _directions(play) == []
