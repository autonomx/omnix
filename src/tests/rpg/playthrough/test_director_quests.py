"""Playthrough: director quests (docs/rpg/design/director-quests.md).

A player writes their own quest in Aurelia: the writer's job makes a two-chapter draft of their brief, they see it
whole, write it again with a note and undo that, accept it, and the next turn takes it up, as its giver is with the
hero. Walking and talking, they play its first chapter; at its end the stored second chapter folds, and its last
stage ends the story by what they chose. An author's story, saved on the world's Stories page, reaches a campaign
created after it: held until its giver is with the hero, then offered at the hero's level.
"""
from __future__ import annotations

import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.rpg.playthrough.campaigns import AURELIA, POSTGRES, Playthrough, _import_and_adopt, _launch_scenario
from tests.rpg.playthrough.scripted_model import Role
from tests.unit.rpg.test_director_writing import WALK_BRIEF, WALK_SIZE, walk_answers

pytestmark = POSTGRES
LIORA, ORIK = "npc:liora-fen", "npc:orik-stonewake"
TRUTH = "Orik sold the ferry ledger to the river guild for passage south"


def _client() -> TestClient:
    from app.apps.rpg.edge.api.feature_routes.rpg_director_routes import register_rpg_director_routes
    from tests.support.routers import include_router_registrar

    app = FastAPI()
    include_router_registrar(app, register_rpg_director_routes)
    return TestClient(app, base_url="http://127.0.0.1", headers={"X-Omnix-Client": "test"})


def _write(model, draft_id: str) -> None:
    """The writer's job, run here: the scripted model answers the story's two calls."""
    from app.apps.rpg.session import director_drafts
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    with unit_of_work() as work:
        row = work.rpg_director_drafts.get(current_tenant(), draft_id)
        work.rollback()
    assert row is not None and row["status"] == "writing", row
    model.queue(Role.GAME_MASTER, *(json.loads(answer) for answer in walk_answers()))
    written = director_drafts.write(draft_id, row["claim"])
    assert written["ready"] and written["stored"], written


def _talk(play: Playthrough, npc_id: str, line: str) -> None:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={
        "command": line, "card": {"family": "talk", "target_id": npc_id, "slots": {}}})
    assert response.status_code == 200, response.text[:300]


def _quest(play: Playthrough) -> dict:
    return next(row for row in play.simulation()["quest_state"]["quests"] if row.get("director"))


def test_a_player_writes_their_own_quest_accepts_it_and_plays_it_across_a_chapter_to_an_ending(launch) -> None:
    play = launch("aurelia")
    client, base = _client(), f"/api/rpg/sessions/{play.session_id}/director"
    response = client.post(f"{base}/drafts", json={"brief": WALK_BRIEF, "options": {"size": WALK_SIZE,
                                                                                     "giver": LIORA}})
    assert response.status_code == 200, response.text[:300]
    draft_id = response.json()["draft_id"]
    assert client.post(f"{base}/drafts", json={"brief": WALK_BRIEF}).json()["detail"]["error"] \
        == "director_draft_in_progress"
    _write(play.model, draft_id)
    drafts = client.get(base).json()["drafts"]
    assert [(row["draft_id"], row["status"]) for row in drafts] == [(draft_id, "ready")]
    assert drafts[0]["story"]["truth"] == TRUTH and drafts[0]["giver"] == "Liora Fen"
    assert [row["where"] for row in drafts[0]["story"]["placed"]] == ["premise", "ending: The ferry runs"]
    assert [row["who"] for row in drafts[0]["story"]["opposition"]] == ["Orik Stonewake"]  # a world's person by name

    # Written again with a note, then undone: the first draft is back.
    assert client.post(f"{base}/drafts/{draft_id}/regenerate", json={"note": "Make Orik kinder."}).json()["status"] \
        == "writing"
    _write(play.model, draft_id)
    assert client.post(f"{base}/drafts/{draft_id}/undo").json()["status"] == "undone"
    assert client.get(base).json()["drafts"][0]["note"] == ""

    assert client.post(f"{base}/drafts/{draft_id}/accept").json()["status"] == "waiting"
    assert client.get(base).json()["drafts"][0]["status"] == "waiting"
    play.turn("wait for an hour")
    quest = _quest(play)
    assert quest["status"] == "active" and quest["chapter"] == 1 and quest["draft_id"] == draft_id
    assert TRUTH in play.simulation()["world_model"]["npcs"][ORIK]["secrets"]
    shown = client.get(base).json()
    assert shown["drafts"][0]["status"] == "accepted" and shown["stories"][quest["quest_id"]]["truth"] == TRUTH
    public = play.quests()["The Silent Ferry"]
    assert "truth" not in public and "stored_chapters" not in public and TRUTH not in json.dumps(play.public())

    play.turn("go to Starfall Village")  # chapter 1: walked to the village,
    _talk(play, ORIK, "What happened to the ferry?")  # heard Orik,
    assert _quest(play)["progress"]["stage"] == 2
    play.turn("go to Arrival Grove")  # and took the news back: the second chapter folds
    quest = _quest(play)
    assert quest["chapter"] == 2 and quest["status"] == "active" and not quest["stored_chapters"]
    assert quest["progress"]["stage"] == 3
    whole = client.get(base).json()["stories"][quest["quest_id"]]
    assert [len(chapter) for chapter in whole["chapters"]] == [3, 3]
    assert [step["id"] for step in quest["steps"]][-3:] == ["c2s1", "c2s2", "c2s3"]
    _talk(play, LIORA, "Here is the whole story.")
    play.turn("go to Starfall Village")
    _talk(play, ORIK, "The ferry must run.")
    quest = _quest(play)
    assert quest["status"] == "completed", (quest["status"], quest["progress"])
    from app.apps.rpg.rules.quest.story import ending_fact

    ended = play.simulation()["world_facts"][ending_fact(quest["quest_id"])]["value"]
    assert ended == (quest["endings"][0].get("key") or "e1")  # "The ferry runs": Orik was told it must


def test_an_authors_story_saved_in_world_forge_reaches_a_campaign_created_after_it(model, tmp_path,
                                                                                   monkeypatch) -> None:
    world_id = _import_and_adopt(AURELIA, tmp_path, monkeypatch, name="aurelia-author")
    client, base = _client(), f"/api/rpg/worlds/{world_id}/stories"
    page = client.get(base).json()
    assert page["published"] and page["stories"] == [] and any(row["id"] == LIORA for row in page["people"])
    response = client.post(f"{base}/drafts", json={"brief": WALK_BRIEF, "options": {"size": WALK_SIZE,
                                                                                     "giver": LIORA}})
    assert response.status_code == 200, response.text[:300]
    draft_id = response.json()["draft_id"]
    _write(model, draft_id)
    edit = {"path": ["endings", 2, "told"], "text": "The ferry stays tied up another season."}
    assert client.post(f"{base}/drafts/{draft_id}/edit", json={"edits": [edit]}).json()["status"] == "ready"
    refused = client.post(f"{base}/drafts/{draft_id}/edit", json={"edits": [{"path": ["keeper"], "text": "x"}]})
    assert refused.status_code == 409 and refused.json()["detail"]["error"] == "director_edit_not_text"
    assert client.post(f"{base}/drafts/{draft_id}/save").json()["status"] == "saved"
    page = client.get(base).json()
    assert [(row["key"], row["title"], row["problem"]) for row in page["stories"]] == [
        (draft_id, "The Silent Ferry", "")]
    assert page["drafts"] == []

    session_id = _launch_scenario(world_id, "gateborn", {"name": "Wren", "pronouns": "they/them"})
    play = Playthrough(session_id)
    play.model = model
    quest = _quest(play)
    assert quest["director"] == "author" and quest["quest_id"].endswith(f":story-{draft_id}")
    assert quest["endings"][-1]["told"] == "The ferry stays tied up another season."
    play.turn("wait for an hour")  # Liora is with the hero: offered, paid at the hero's level now
    quest = _quest(play)
    assert quest["status"] == "available" and quest["reward"]["xp"] > 0


def test_a_campaigns_drafts_are_its_own_and_go_with_it(launch) -> None:
    """A draft is its campaign's alone; RQ-8.10: deleting a campaign (the retention sweep does) takes its director's
    drafts, the player's text, too."""
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    play = launch("aurelia")
    response = _client().post(f"/api/rpg/sessions/{play.session_id}/director/drafts", json={"brief": WALK_BRIEF})
    assert response.status_code == 200, response.text[:300]
    draft_id = response.json()["draft_id"]
    other = launch("aurelia")  # another campaign cannot reach it, by its id or otherwise
    for path in (f"drafts/{draft_id}/accept", f"drafts/{draft_id}/regenerate", f"drafts/{draft_id}/undo"):
        refused = _client().post(f"/api/rpg/sessions/{other.session_id}/director/{path}", json={})
        assert refused.json()["detail"]["error"] == "director_draft_not_found", (path, refused.text[:200])
    assert all(row["draft_id"] != draft_id
               for row in _client().get(f"/api/rpg/sessions/{other.session_id}/director").json()["drafts"])
    with unit_of_work() as work:
        work.connection.execute("DELETE FROM omnix_rpg_campaigns WHERE id = %s", (play.session_id,))
        work.commit()
    with unit_of_work() as work:
        assert work.rpg_director_drafts.get(current_tenant(), draft_id) is None
        work.rollback()
