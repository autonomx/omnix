"""Playthrough: companions and quests (RQ-0.3)."""
from __future__ import annotations

import pytest

from app.apps.rpg.session.turn.world_tick import clock_minute
from tests.rpg.playthrough.campaigns import POSTGRES, copper, in_worlds
from tests.rpg.playthrough.scripted_model import Role

pytestmark = POSTGRES

COMPANION = {"aurelia": ("Liora Fen", "npc:liora-fen", "go to Starfall Village"),
             "starter": ("Mira", "npc:mira", "go outside"),
             "vesper": ("Ines Okoro", "ent:actors:ines-okoro", "go to Tidebreak Docks")}


@pytest.mark.parametrize("world", in_worlds())
def test_companion_joins_and_follows(launch, world) -> None:
    play = launch(world)
    name, npc_id, travel = COMPANION[world]
    clock = clock_minute(play.stored())
    play.turn(f"I ask {name} to join my party as a companion.")
    assert clock_minute(play.stored()) > clock  # the asking turn passes time too (needs rise by its hours)
    if world != "aurelia":  # a stranger asks terms (party.md, 1): paying the first day's wage brings them, hired
        assert play.party() == []
        (ask,) = [row for row in play.stored()["simulation_state"]["npc_asks"].values() if row["npc_id"] == npc_id]
        assert (ask["kind"], ask["status"], ask["ways"]["coin"]) == ("recruit", "open", ask["ways"]["wage"])
        purse = play.purse()
        play.turn(f"I pay {name}.")
        assert play.purse() == purse - ask["ways"]["wage"]
        (member,) = play.player_state()["party_state"]["companions"]
        assert (member["kind"], member["wage"]) == ("hireling", ask["ways"]["wage"])
    assert play.party() == [npc_id]  # Liora is willing, and comes free (her author's profile)
    play.turn(travel)
    assert npc_id in play.present()  # a companion goes where the hero goes
    assert play.party() == [npc_id]


@pytest.mark.parametrize("world", in_worlds("aurelia"))
def test_companion_takes_a_command_and_leaves(launch, world) -> None:
    play = launch(world)
    play.turn("I ask Liora Fen to join my party as a companion.")
    play.turn("Liora, keep watch while I rest.")
    companion = (play.player_state().get("party_state") or {}).get("companions")[0]
    assert companion.get("orders") or companion.get("command") or companion.get("stance") == "watch", companion
    play.turn("I tell Liora Fen to leave the party.")
    assert play.party() == []
    assert play.location() == "location:aurelia:arrival-grove"


def _paid_to_join(play, name: str) -> int:
    """The hero pays ``name`` the wage they asked to join; the wage paid."""
    (ask,) = [row for row in play.stored()["simulation_state"]["npc_asks"].values()
              if row["kind"] == "recruit" and row["status"] == "open"]
    play.turn(f"I pay {name}.")
    return int(ask["ways"]["wage"])


@pytest.mark.parametrize("world", in_worlds("aurelia"))
def test_quest_from_offer_to_reward(launch, world) -> None:
    play = launch(world)
    quests = play.quests()
    # Aurelia's main story runs: the opening's giverless seed waits for its act 1 (main-story.md, Q-118).
    assert "Voices in the Phone" not in quests and "The Hollow Meridian" not in quests
    assert quests["First Night in Aurelia"]["status"] == "active"

    purse = play.purse()
    play.turn("go to Starfall Village")  # Aurelia's first night, step by step: the village, the guild, a companion
    first_night = play.quests()["First Night in Aurelia"]
    assert first_night["status"] == "active" and first_night["progress"]["stage"] == 1
    assert ("First Night in Aurelia, a step is done and behind the hero. Next: Register with Miri Kestrel at the Wayfarers' Guild."
            in play.model.told())

    play.turn("go to Wayfarers' Guild")
    play.turn("I register with the Wayfarers' Guild.")  # joining the guild, its broker's request (guilds-and-fixers.md, 6)
    assert play.quests()["First Night in Aurelia"]["objective"] == "Choose a first companion"
    play.turn("I ask Miri Kestrel to join my party.")  # the registrar asks a wage (party.md, 1)
    assert play.quests()["First Night in Aurelia"]["status"] == "active"
    wage = _paid_to_join(play, "Miri Kestrel")  # she joins on the turn she is paid, and the step sees her
    assert play.quests()["First Night in Aurelia"]["status"] == "completed"
    assert play.purse() == purse + 200 - wage  # 20 silver
    assert play.inventory()["Wayfarer Sigil"] == 1
    told = play.model.told()  # each reward in the kind its author gave it (after-hollowmere-plan.md, 5)
    assert "Quest complete: First Night in Aurelia. You receive 2 gold, Wayfarer Sigil." in told
    assert "Also yours: Liora Fen's trust." in told
    shown = play.public()["player"]["currency"]
    assert copper(shown) == play.purse() and int(shown.get("silver") or 0) < 10  # coin carries into gold

    play.turn("look around")
    assert play.quests()["First Night in Aurelia"]["status"] == "completed"  # and stays completed
    assert play.purse() == purse + 200 - wage


@pytest.mark.parametrize("world", in_worlds("aurelia"))
def test_an_npc_offers_a_quest_in_conversation(launch, world) -> None:
    play = launch(world)
    play.turn("go to Starfall Village")
    play.turn("go to Wayfarers' Guild")
    before = {title: quest.get("offered_by") for title, quest in play.quests().items()}
    body = play.turn("I ask Miri Kestrel if she has any work for me.")
    # An offer names who made it; the quest waits, available, for the hero to take it (quests.md).
    after = {title: quest.get("offered_by") for title, quest in play.quests().items()}
    offered = [title for title, offerer in after.items() if offerer and offerer != before.get(title)]
    assert offered, after
    # The outcome card says so, whatever the line (the model may phrase the offer as it likes), and a card takes it.
    facts = [fact["text"] for fact in body["outcome"]["presentation"]["facts"]]
    assert f"Offered: {offered[0]}" in facts, facts


def test_vesper_last_call_opening_eases_a_new_player_in(launch) -> None:
    """Vesper-9's gentle opening: the hero starts at the Undertone beside Brother Static with A Clean Signal under
    way, an errand to the night market and back with no fight in it."""
    play = launch("vesper", opening="last-call")
    assert play.location() == "ent:places:undertone"
    assert "ent:actors:brother-static" in play.present()
    from app.apps.rpg.world.map_observer_service import observe_campaign_map

    seen = observe_campaign_map(play.map_instance()["map_instance_id"], observer_actor_id=f"player:{play.session_id}")
    on_map = [actor["actor_id"] for actor in seen["projection"]["actors"]]
    from app.apps.rpg.session.turn.tactical import map_for_turn
    from app.apps.rpg.world.tactical_spatial import people_on_grid

    # The club is drawn, so its local map is the drawn room's (maps.md "One layout"): the people here stand on it, by
    # the room's rule, and the play screen shows each one whose square the hero sees from the door.
    definition, snapshot = map_for_turn(play.map_instance()["map_instance_id"], campaign_id=play.session_id)
    assert definition.metadata.get("drawn_from") == "interior:generated:ent:places:undertone"
    stored = play.stored()
    standing = {actor.actor_id: actor.cell for actor in people_on_grid(
        definition, snapshot, stored["simulation_state"], stored.get("runtime_state")).actors}
    static = standing.get("ent:actors:brother-static")
    assert static is not None and definition.is_walkable(static), standing
    visible = {tuple(cell) for cell in seen["projection"]["visible_cells"]}
    assert ("ent:actors:brother-static" in on_map) == (static in visible), (on_map, static)
    assert "A Clean Signal" in play.quests(), list(play.quests())
    clean_signal = play.quests()["A Clean Signal"]
    assert clean_signal["status"] == "active" and clean_signal["objective"] == "Show Brother Static the glitching licence"

    play.turn("I ask Brother Static how things are going.")  # small talk is not the errand
    assert play.quests()["A Clean Signal"]["objective"] == "Show Brother Static the glitching licence"
    # He answers as one scene (scene-prose.md, 2): what he does between his words stays, and every quote is his.
    scene = ('Brother Static sets down his rag and tilts the licence under the bar light. "Dead frame," he says, '
             'tapping the glass. "Oren Pike at the night market can burn you a clean one."')
    words = "Dead frame, Oren Pike at the night market can burn you a clean one."
    play.model.answer(Role.DIALOGUE, ("Brother Static", scene))
    answered = play.turn("I ask Brother Static to look at my glitching day licence.")
    play.model.answers.pop(Role.DIALOGUE)  # a conversation under way writes his reply beside the reading too (EV-9)
    shown = answered["visible_response"]
    assert shown["narration"] == scene
    quoted = [(span["speaker_id"], scene[span["start"]:span["end"]]) for span in shown["voices"]["narration"]]
    assert quoted == [("ent:actors:brother-static", '"Dead frame,"'),
                      ("ent:actors:brother-static", '"Oren Pike at the night market can burn you a clean one."')]
    said = [(message["kind"], message["text"], message.get("in_scene")) for message in shown["messages"]]
    assert said[0] == ("npc_dialogue", words, True), said  # his words, shown inside the scene
    assert all(kind == "narration" for kind, _, _ in said[1:]), said  # what it led to is the narrator's, not his
    assert shown["plain_text"].startswith(scene) and f'"{words}"' not in shown["plain_text"]
    # What a reload shows (version 30): the stored row holds the scene, its quotes and his words.
    row = play.stored()["runtime_state"]["recent_interactions"][-1]
    assert row["visible_response"]["narration"] == scene
    assert row["visible_response"]["voices"] == shown["voices"]
    assert row["npc_line"] == words and row["visible_response"]["messages"][0]["in_scene"] is True
    # The step done and the next are the What changed card's, not the story's (storytelling.md, 4).
    assert "Next:" not in shown["plain_text"], shown
    facts = [fact["text"] for fact in answered["outcome"]["presentation"]["facts"]]
    assert any(fact.startswith("A Clean Signal: step done; next, Get a clean licence frame") for fact in facts), facts
    assert play.quests()["A Clean Signal"]["objective"] == ("Get a clean licence frame from Oren Pike at Saint Voltage "
                                                            "Night Market")
    play.turn("go to Saint Voltage Night Market")
    assert play.location() == "ent:places:saint-voltage-market"
    # The frame is Oren's to sell (real-people.md): Brother Static sent the hero, and the price stands.
    play.turn("I ask Oren Pike for a clean licence frame; Brother Static sent me.")
    assert play.quests()["A Clean Signal"]["objective"] == ("Get a clean licence frame from Oren Pike at Saint Voltage "
                                                            "Night Market")
    asks = play.stored()["simulation_state"]["npc_asks"]
    (ask,) = [row for row in asks.values() if row["npc_id"] == "ent:actors:oren-pike"]
    assert (ask["status"], ask["ways"]["coin"]) == ("open", 60)  # 6 silver, the frame's own price
    purse = play.purse()
    play.turn("I pay Oren Pike.")  # his price paid, the frame changes hands with it
    assert play.purse() == purse - 60
    assert play.quests()["A Clean Signal"]["objective"] == "Bring the frame back to Brother Static at the Undertone"
    assert play.stored()["simulation_state"]["npc_asks"][ask["ask_id"]]["status"] == "granted"
    assert play.inventory().get("Clean Licence Frame") == 1, play.inventory()
    play.turn("go to The Undertone")
    assert play.location() == "ent:places:undertone"
    play.turn("I tell Brother Static I have the clean frame from Oren.")
    assert play.quests()["A Clean Signal"]["status"] == "completed"


def test_vesper_contracts_are_played_by_steps(launch) -> None:
    """Vesper-9's contracts were lore alone: Oren Pike offered Contract Zero with no objective to name ("what the
    thing actually asks of you isn't something I've got to lay out yet") and it would have completed by walking to
    its two places. Each has steps now, so the offer says what it asks and talking terms moves it on."""
    play = launch("vesper", opening="last-call")
    play.turn("go to Saint Voltage Night Market")
    assert play.location() == "ent:places:saint-voltage-market"
    play.turn("I ask Oren Pike about Contract Zero.")
    offered = play.quests()["Contract Zero"]
    assert offered["offered_by"] == "ent:actors:oren-pike", offered
    assert offered["objective"].startswith("Hear Oren Pike's terms: erase the dead identity"), offered
    play.turn("I accept the quest Contract Zero.")
    assert play.quests()["Contract Zero"]["status"] == "active"
    play.turn("I ask Oren Pike about his terms for Contract Zero.")
    assert play.quests()["Contract Zero"]["objective"] == ("Get into the automated legal office sealed beneath "
                                                           "Black Rain Station")


def test_the_quest_log_sets_aside_takes_up_and_abandons_by_card(launch) -> None:
    """The quest log's actions are cards (dynamic-quests.md, 7): setting a quest aside keeps it running off the
    screen, taking it up again brings it back, and giving it up ends it where its giver notices (Q-19, Q-20)."""
    play = launch("vesper", opening="last-call")
    quest = play.quests()["A Clean Signal"]
    quest_id = str(quest.get("quest_id") or quest.get("id"))
    giver = str(quest.get("giver_id") or quest.get("offered_by") or "")

    def log(action: str) -> dict:
        response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={
            "command": f"{action} A Clean Signal",
            "card": {"family": "quest", "target_id": quest_id, "slots": {"quest_action": action}}})
        assert response.status_code == 200, response.text[:300]
        return response.json()

    log("inactive")
    assert play.quests()["A Clean Signal"]["status"] == "inactive"
    log("active")
    assert play.quests()["A Clean Signal"]["status"] == "active"
    before = (play.simulation().get("relationship_state") or {}).get(giver) or {}
    log("abandon")
    assert play.quests()["A Clean Signal"]["status"] == "abandoned"
    if giver in ((play.simulation().get("world_model") or {}).get("npcs") or {}):
        after = (play.simulation().get("relationship_state") or {}).get(giver) or {}
        assert after != before, (before, after)  # the giver noticed
    log("archive")
    assert play.quests()["A Clean Signal"].get("archived") is True
