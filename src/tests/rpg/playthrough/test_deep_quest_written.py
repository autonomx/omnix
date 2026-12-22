"""Playthrough: the layers of a quest written while it is played (docs/rpg/design/deep-quests.md, 5). A promise of help
becomes a question with more under it; the next layer is asked for when the first clue is found and opens when the hero
follows what doesn't add up. The job that writes it can also fail twice in a day, and three such days end the matter."""
from __future__ import annotations

import json
from typing import Any

import pytest

from app.apps.rpg.foundation.state.quest_layers import writing_under
from app.apps.rpg.narration.game_master.layer_call import write_layer
from app.apps.rpg.narration.game_master.story_call import write_story
from app.apps.rpg.rules.quest.writing import jobs_wanted
from tests.rpg.playthrough.campaigns import POSTGRES, Playthrough
from tests.rpg.playthrough.scripted_model import Role
from tests.rpg.playthrough.test_deep_quest import card
from tests.rpg.playthrough.test_story_quests import GROVE, ORIK, VILLAGE, _pledge

pytestmark = POSTGRES
FINE: dict[str, Any] = {"problems": []}
TITLE = "The Rope Nobody Bought"
ALWAYS = [{"from_hour": 0, "to_hour": 24, "location_id": VILLAGE, "activity": "coiling rope"}]


def person(key: str, name: str) -> dict[str, Any]:
    return {"key": key, "name": name, "description": "A ropemaker with tar on both sleeves.", "role": "ropemaker",
            "location_id": VILLAGE, "schedule": ALWAYS,
            "profile": {"bio": "Learned the trade from an aunt on the south bank. Eats alone, standing up.",
                        "temperament": {"warmth": 3, "caution": 3, "greed": 2, "candour": 4, "temper": 2},
                        "interests": ["knots"], "values": ["a fair length"], "manner": "Measures while she talks.",
                        "wants": "A longer shed.", "shields": []}}


FIRST = {
    "title": TITLE, "premise": "The ferry's rope was cut in the night, and a new one was already coiled on the bank.",
    "stakes": "Nobody will say who left it.", "reward": {"xp": 40, "copper": 60},
    "layer": {
        "question": "Who left a new rope for the ferry?", "about": "the rope left on the bank", "scope": "personal",
        "answer": "Tamsin Reed left the rope, since she had cut the old one before it could part under a load.",
        "parts": {"A": "Tamsin Reed left the rope", "B": "The old rope was cut because it was about to part"},
        "keeper": "tamsin", "rests_on": ["orik-stonewake/role"], "people": [person("tamsin", "Tamsin Reed")],
        "spots": [{"key": "coil", "name": "the coil on the bank", "at": VILLAGE, "difficulty": 6},
                  {"key": "stump", "name": "the old rope's stump", "at": VILLAGE, "difficulty": 6}],
        "new_lines": [],
        "clues": [
            {"key": "tag", "line": "A ropemaker's tag, sewn under the last turn: T.R.", "sources": [{"spot": "coil"}],
             "thing": {"name": "a ropemaker's tag", "description": "Two letters in red thread."}, "proof": True,
             "shows": {"A": "it is her mark"}},
            {"key": "fray", "line": "Below the cut the strands are worn to a finger's width.", "sources": [{"spot": "stump"}],
             "shows": {"B": "it wouldn't have held another crossing"}},
            {"key": "said", "line": "I'd sooner cut it than fish people out. So I cut it.", "topics": ["rope"],
             "sources": [{"who": "tamsin", "shares": "freely"}],
             "shows": {"A": "she did it herself", "B": "she had seen how worn it was"}}],
        "endings": [
            {"key": "thank", "label": "Tell Tamsin the ferry owes her", "needs": {"here": ["tamsin"]},
             "told": "She shrugs and goes on measuring.", "changed": "Tamsin knows that somebody noticed.",
             "effects": [{"regard": {"who": "tamsin", "delta": 15}}]},
            {"key": "bill", "label": "Tell her to ask before she cuts", "needs": {"here": ["tamsin"]},
             "told": "She looks at the river for a while.", "changed": "Tamsin won't do it again.", "serves_giver": False,
             "pays": "none", "effects": [{"regard": {"who": "tamsin", "delta": -20}}]}],
        "let_lie": {"line": "You leave the rope where it hangs."},
        "loose_end": {"line": "The new rope is twice the length the ferry needs.", "about": ["tamsin"], "at": [VILLAGE],
                      "because": "it was made for a second crossing"}}}

NEXT = {
    "question": "What was the rest of the rope for?", "about": "the length of the rope", "scope": "local",
    "answer": "Joss Fallow ordered it for a second crossing upstream, where no toll is asked.",
    "parts": {"A": "Joss Fallow ordered the long rope", "B": "It is for a second crossing with no toll"}, "keeper": "joss",
    "rests_on": ["w1-tag"], "people": [person("joss", "Joss Fallow")],
    "spots": [{"key": "posts", "name": "two new posts in the reeds", "at": GROVE, "difficulty": 6}], "new_lines": [],
    "clues": [
        {"key": "order", "line": "Fallow paid for the whole length and told me to say nothing.", "topics": ["length", "order"],
         "sources": [{"who": "TAMSIN", "shares": "freely"}], "shows": {"A": "he is the one who ordered it"}},
        {"key": "reeds", "line": "Two posts in the reeds, and a board: NO TOLL.", "sources": [{"spot": "posts"}],
         "thing": {"name": "a painted board", "description": "Two words on it."}, "proof": True,
         "shows": {"B": "it is a crossing, and nobody pays"}},
        {"key": "owns", "line": "People were turned back for want of two coppers. So I made another way over.",
         "topics": ["crossing"], "sources": [{"who": "joss", "shares": "freely"}],
         "shows": {"A": "he says that it is his", "B": "he says what it is for"}}],
    "endings": [
        {"key": "keep", "label": "Say nothing about the second crossing", "needs": {"here": ["joss"]},
         "told": "He nods at the river.", "changed": "The crossing stays.",
         "effects": [{"regard": {"who": "joss", "delta": 20}}]},
        {"key": "pull", "label": "Make him take the posts out", "needs": {"here": ["joss"]},
         "told": "He pulls them himself, slowly.", "changed": "There is one way over again.", "serves_giver": False,
         "pays": "none", "effects": [{"regard": {"who": "joss", "delta": -20}}]}],
    "let_lie": {"line": "You leave the reeds alone."},
    "loose_end": {"line": "The posts were cut from ferry timber.", "about": ["joss"], "at": [GROVE],
                  "because": "somebody on the ferry sold it to him"}}


def quest(play: Playthrough) -> dict[str, Any]:
    return next(row for row in play.simulation()["quest_state"]["quests"] if row.get("title") == TITLE)


def named(play: Playthrough, name: str) -> str:
    return next(key for key, row in play.simulation()["world_model"]["npcs"].items() if row["name"] == name)


def search(play: Playthrough, at: int, clue: str) -> None:
    rows = quest(play)["layers"][at]["clues"]
    row = next(row for row in rows if row["id"].endswith(clue) or row.get("key") == clue)
    spot = next(source["id"] for source in row["sources"] if source["kind"] == "spot")
    for _ in range(25):
        card(play, "I search it carefully.", "check", spot, check="search")
        if any(kept["id"] == row["id"] and "found" in kept for kept in quest(play)["layers"][at]["clues"]):
            return
    raise AssertionError(f"{clue} was not found")


def matter(play: Playthrough, move: str, at: int, ending: str = "") -> Any:
    row = quest(play)
    named_ = "|".join(part for part in (move, row["quest_id"], row["layers"][at]["id"], ending) if part)
    return play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                            json={"command": "Settle it.", "matter": {"matter_id": named_}})


@pytest.fixture
def begun(launch) -> Playthrough:
    """Orik's trouble told as a question, taken on, and its first clue found."""
    play = launch("aurelia")
    chosen = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={
        "command": "Settings: Deeper questions On.", "settings": {"written_layers": "on"}})
    assert chosen.status_code == 200, chosen.text[:300]
    play.turn("go to Starfall Village")
    _pledge(play, ORIK)
    lead = next(iter(play.simulation()["direction"]["leads"]))
    play.model.queue(Role.GAME_MASTER, FIRST, FINE)
    report = write_story(play.session_id, play.stored(), lead)
    assert report["proposed"] == 1, report
    play.turn("wait for an hour")

    row = quest(play)
    assert row["status"] == "available" and [layer["question"] for layer in row["layers"]] == [FIRST["layer"]["question"]]
    assert "Tamsin Reed left the rope" not in str(play.public())
    card(play, "I'll look into it.", "quest", row["quest_id"], slots={"quest_action": "accept"})
    assert quest(play)["status"] == "active" and not jobs_wanted(play.simulation()), "nothing is asked for before a clue"
    search(play, 0, "tag")
    assert [want[:2] for want in jobs_wanted(play.simulation())] == [(row["quest_id"], row["layers"][0]["id"])]
    return play


def test_the_next_layer_is_written_ahead_and_opens_when_the_hero_follows_it(begun) -> None:
    play, model = begun, begun.model
    model.queue(Role.GAME_MASTER, json.loads(json.dumps(NEXT).replace("TAMSIN", named(play, "Tamsin Reed"))), FINE)
    report = write_layer(play.session_id, play.stored(), quest(play)["quest_id"], play.revision())
    assert report["proposed"] == 1 and not report["dropped"], report
    play.turn("wait for an hour")
    assert not jobs_wanted(play.simulation()) and len(quest(play)["layers"]) == 1
    assert "Joss Fallow" not in str(play.simulation()["world_model"]), "it isn't in the world before it is asked"
    assert "Joss Fallow" not in str(play.public())

    search(play, 0, "fray")
    assert quest(play)["layers"][0]["state"] == "answered"
    assert matter(play, "settle", 0, quest(play)["layers"][0]["endings"][0]["id"]).status_code == 200
    assert quest(play)["status"] == "completed" and "Joss Fallow" not in str(play.public())
    assert matter(play, "follow", 0).status_code == 200
    layers = quest(play)["layers"]
    assert len(layers) == 2 and layers[1]["question"] == NEXT["question"] and quest(play)["status"] == "active"

    joss = named(play, "Joss Fallow")
    play.turn("wait for an hour")
    assert joss in play.present(), "somebody brought by a layer is met like anyone else"
    card(play, "What do you know about the crossing?", "talk", joss, slots={
        "topics": [f"ask|{quest(play)['quest_id']}|{layers[1]['id']}"]})
    assert quest(play)["layers"][1]["state"] == "answered"
    assert matter(play, "settle", 1, quest(play)["layers"][1]["endings"][0]["id"]).status_code == 200
    assert quest(play)["status"] == "completed"
    assert [layer["state"] for layer in quest(play)["layers"]] == ["settled"] * 2


def test_a_layer_that_cant_be_written_is_tried_on_three_days_and_then_let_go(begun) -> None:
    play, model = begun, begun.model
    quest_id, under = quest(play)["quest_id"], quest(play)["layers"][0]["id"]
    broken = {**NEXT, "question": ""}
    for day in range(1, 4):
        assert jobs_wanted(play.simulation()), f"asked for on day {day}"
        model.queue(Role.GAME_MASTER, broken, "not json")
        report = write_layer(play.session_id, play.stored(), quest_id, play.revision())
        assert len(report["dropped"]) == 3, "three tries a day"
        play.turn("wait for an hour")
        assert not jobs_wanted(play.simulation()), "and no more that day"
        assert len(writing_under(quest(play), under)["days"]) == day
        play.turn("wait for 12 hours")
        play.turn("wait for 12 hours")
    assert not jobs_wanted(play.simulation()), "after three such days nobody asks again"

    play.turn("go to Starfall Village")  # where the hero slept was the grove
    search(play, 0, "fray")
    assert quest(play)["layers"][0]["state"] == "answered", "and the question in hand is none the worse"
    assert matter(play, "settle", 0, quest(play)["layers"][0]["endings"][0]["id"]).status_code == 200
    shown = play.quests()[TITLE]
    assert shown["status"] == "completed" and "not json" not in str(play.public()) and len(shown["questions"]) == 1
