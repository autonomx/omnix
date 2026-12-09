"""Playthrough: a game master's story (docs/rpg/design/dynamic-quests.md). The hero promises Orik help with what he
is after; the turn notes a lead, the story job writes a package for it, the next turn folds it in, and as Orik is
with the hero it is offered at once. The play screen sees its title, premise and first stage's ways, never its
hidden truth; the stored campaign keeps all of it. A person the world's own story needs (a companion, a quest's
giver) gives no lead."""
from __future__ import annotations

import json

from tests.rpg.playthrough.campaigns import POSTGRES
from tests.rpg.playthrough.scripted_model import Role

pytestmark = POSTGRES
LIORA, ORIK, RHEA = "npc:liora-fen", "npc:orik-stonewake", "npc:captain-rhea-sunward"
VILLAGE, GROVE = "location:aurelia:starfall-village", "location:aurelia:arrival-grove"
TRUTH = "Rhea sold the ferry ledger to the river guild for passage south"
PACKAGE = {
    "title": "The Ferryman's Debt", "premise": "The ferry has not run since spring, and Orik wants to know why.",
    "stakes": "The village is cut off from the south bank.", "truth": TRUTH, "keeper": RHEA, "reveal_stage": 1,
    "people": [{"key": "broker", "name": "Tamsin Reed", "description": "A broker who buys debts cheaply.",
                "location_id": VILLAGE, "role": "broker",
                "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": VILLAGE, "activity": "counting coins"}],
                # Who she is (real-people.md, 1): the story's writer is told to give each new person a profile.
                "profile": {"bio": "Grew up on the south bank and lost her father's boat to a debt.",
                            "temperament": {"warmth": 2, "caution": 4, "greed": 5, "candour": 2, "temper": 3},
                            "manner": "counts while she talks"}}],
    "items": [{"key": "ledger", "name": "Salt-Stained Ledger", "description": "A water-marked book of accounts.",
               "type": "trinket", "location_id": GROVE}],
    "stages": [
        {"summary": "Find the ledger", "ways": [
            {"label": "Search the grove", "conditions": [{"kind": "hold", "subject": "ledger"}]},
            {"label": "Ask around the village", "conditions": [{"kind": "talk", "subject": "broker"}]}]},
        {"summary": "Ask the captain about it", "ways": [{"label": "Press the captain", "conditions": [
            {"kind": "talk", "subject": RHEA}], "told": TRUTH}]},
        {"summary": "Settle the debt", "ways": [{"label": "Give the ledger to Orik", "conditions": [
            {"kind": "give", "subject": "ledger", "target": ORIK}], "sets": [{"fact": "returned"}]}]}],
    "opposition": [{"npc": "broker", "summary": "Keep the debt buried",
                    "beats": [{"chance": 0.5, "rumour": "Someone asks after a water-marked book."}]}],
    "endings": [{"title": "The ferry runs", "when": {"returned": True}, "told": "The ferry runs again by dusk."},
                {"title": "The debt stands", "told": "The ferry stays tied up."}],
    "reward": {"xp": 40, "copper": 60}}


def _pledge(play, npc_id: str) -> str:
    from app.apps.rpg.rules.dialogue.plan import speaker_topics

    goal = next(topic for topic, _ in speaker_topics(play.simulation(), npc_id) if topic.startswith("goal:"))
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={
        "command": "I'll help you with that.",
        "card": {"family": "talk", "target_id": npc_id, "slots": {"topics": [goal], "pledge": True}}})
    assert response.status_code == 200, response.text[:300]
    return goal


def test_a_promise_of_help_becomes_a_story_offered_by_the_one_who_needs_it(launch) -> None:
    from app.apps.rpg.narration.game_master.story_call import write_story

    play = launch("aurelia")
    assert LIORA in play.present()
    _pledge(play, LIORA)  # the hero's companion: the world's own story needs her
    assert play.simulation()["direction"]["leads"] == {}
    play.turn("go to Starfall Village")
    assert ORIK in play.present()
    goal = _pledge(play, ORIK)
    leads = play.simulation()["direction"]["leads"]
    assert [(row["npc_id"], row["topic"], row["kind"], row["status"]) for row in leads.values()] == [
        (ORIK, goal, "pledge", "pending")]
    lead_id = next(iter(leads))

    play.model.answer(Role.GAME_MASTER, PACKAGE)
    assert write_story(play.session_id, play.stored(), lead_id)["proposed"] == 1
    play.turn("wait for an hour")
    stored = next(row for row in play.simulation()["quest_state"]["quests"] if row.get("title") == "The Ferryman's Debt")
    assert stored["status"] == "available" and stored["truth"] == TRUTH and stored["story"] is True
    assert play.simulation()["direction"]["leads"][lead_id]["status"] == "story"
    assert TRUTH in play.simulation()["world_model"]["npcs"][RHEA]["secrets"]

    shown = play.quests()["The Ferryman's Debt"]
    assert shown["status"] == "available" and shown["steps"] == [
        {"summary": "Find the ledger", "ways": ["Search the grove", "Ask around the village"]}]
    session = play.client.get(f"/api/rpg/sessions/{play.session_id}").json()
    assert TRUTH not in json.dumps(session) and "Keep the debt buried" not in json.dumps(session)
