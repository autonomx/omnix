from __future__ import annotations
from tests.support.routers import include_router_registrar

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.apps.rpg.edge.api.feature_routes.rpg_world_authoring_routes import register_rpg_world_authoring_routes


def test_authoring_manifest_and_projection_routes_are_in_openapi(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.apps.rpg.edge.api.feature_routes.rpg_world_authoring_routes.read_authoring_manifest",
        lambda world_id: {
            "ok": True,
            "world": {"id": world_id, "title": "Aurelia"},
            "sections": [{"id": "overview", "label": "Overview"}],
            "generation": {},
        },
    )
    monkeypatch.setattr(
        "app.apps.rpg.edge.api.feature_routes.rpg_world_authoring_routes.read_authoring_section",
        lambda world_id, section_id: {
            "ok": True,
            "world_id": world_id,
            "section_id": section_id,
            "page_kind": "document",
            "title": "Overview",
            "body": [],
            "related_entities": [],
        },
    )
    app = FastAPI()
    include_router_registrar(app, register_rpg_world_authoring_routes)
    client = TestClient(app)

    manifest = client.get("/api/rpg/worlds/world:aurelia/authoring-manifest")
    section = client.get(
        "/api/rpg/worlds/world:aurelia/authoring-sections/overview"
    )

    assert manifest.status_code == 200
    assert manifest.json()["sections"][0]["id"] == "overview"
    assert section.status_code == 200
    assert section.json()["section_id"] == "overview"
    assert "/api/rpg/worlds/{world_id}/authoring-manifest" in app.openapi()[
        "paths"
    ]


def test_world_metadata_patch_requires_concurrency_token(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_update(world_id: str, **kwargs):
        captured.update({"world_id": world_id, **kwargs})
        return {
            "ok": True,
            "world": {
                "id": world_id,
                "title": kwargs["changes"]["title"],
                "draft_revision": kwargs["expected_draft_revision"],
            },
        }

    monkeypatch.setattr(
        "app.apps.rpg.edge.api.feature_routes.rpg_world_authoring_routes.update_world_metadata",
        fake_update,
    )
    app = FastAPI()
    include_router_registrar(app, register_rpg_world_authoring_routes)
    client = TestClient(app)

    missing = client.patch(
        "/api/rpg/worlds/world:aurelia",
        json={"title": "Aurelia II"},
    )
    updated = client.patch(
        "/api/rpg/worlds/world:aurelia",
        json={"expected_draft_revision": 4, "title": "Aurelia II"},
    )

    assert missing.status_code == 422
    assert updated.status_code == 200
    assert captured == {
        "world_id": "world:aurelia",
        "expected_draft_revision": 4,
        "changes": {"title": "Aurelia II"},
    }


def test_topic_patch_requires_revision_hash_and_preserves_lock(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_update(world_id: str, topic_id: str, **kwargs):
        captured.update({"world_id": world_id, "topic_id": topic_id, **kwargs})
        return {
            "ok": True,
            "topic": {"topic_id": topic_id, "content_hash": "sha256:new"},
            "stale_topic_ids": ["locations"],
        }

    monkeypatch.setattr(
        "app.apps.rpg.edge.api.feature_routes.rpg_world_authoring_routes.update_world_topic",
        fake_update,
    )
    app = FastAPI()
    include_router_registrar(app, register_rpg_world_authoring_routes)
    client = TestClient(app)

    missing = client.patch(
        "/api/rpg/worlds/world:aurelia/topics/factions",
        json={"content": {"entities": []}},
    )
    updated = client.patch(
        "/api/rpg/worlds/world:aurelia/topics/factions",
        json={
            "expected_draft_revision": 4,
            "expected_content_hash": "sha256:old",
            "content": {"entities": []},
            "generation_lock": True,
            "approved": True,
        },
    )

    assert missing.status_code == 422
    assert updated.status_code == 200
    assert captured == {
        "world_id": "world:aurelia",
        "topic_id": "factions",
        "expected_draft_revision": 4,
        "expected_content_hash": "sha256:old",
        "content": {"entities": []},
        "generation_lock": True,
        "approved": True,
    }


def test_topic_history_restore_uses_dual_concurrency_tokens(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_restore(world_id: str, topic_id: str, **kwargs):
        captured.update({"world_id": world_id, "topic_id": topic_id, **kwargs})
        return {
            "ok": True,
            "topic": {"topic_id": topic_id, "content_hash": "sha256:restored"},
            "stale_topic_ids": [],
        }

    monkeypatch.setattr(
        "app.apps.rpg.edge.api.feature_routes.rpg_world_authoring_routes.restore_world_topic",
        fake_restore,
    )
    app = FastAPI()
    include_router_registrar(app, register_rpg_world_authoring_routes)
    client = TestClient(app)

    response = client.post(
        "/api/rpg/worlds/world:aurelia/topics/history/restore",
        json={
            "expected_draft_revision": 5,
            "expected_content_hash": "sha256:current",
            "history_sequence": 12,
        },
    )

    assert response.status_code == 200
    assert captured == {
        "world_id": "world:aurelia",
        "topic_id": "history",
        "history_sequence": 12,
        "expected_draft_revision": 5,
        "expected_content_hash": "sha256:current",
    }


def test_play_sections_save_names_each_error_and_a_newer_save(monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds.play_section_authoring import PlaySectionsInvalidError

    def fake_save(world_id: str, *, expected_content_hash: str, document):
        if expected_content_hash == "stale":
            raise ValueError("world_play_sections_conflict:expected=stale:current=fresh")
        if document.get("routines"):
            raise PlaySectionsInvalidError(("play_section_invalid:routines.0.npc_id:String should have at least 1 character",))
        return {"ok": True, "world_id": world_id, "content_hash": "fresh"}

    monkeypatch.setattr(
        "app.apps.rpg.edge.api.feature_routes.rpg_world_authoring_routes.save_play_sections",
        fake_save,
    )
    app = FastAPI()
    include_router_registrar(app, register_rpg_world_authoring_routes)
    client = TestClient(app)
    url = "/api/rpg/worlds/world:aurelia/play-sections"

    saved = client.put(url, json={"expected_content_hash": "fresh", "document": {}})
    stale = client.put(url, json={"expected_content_hash": "stale", "document": {}})
    invalid = client.put(url, json={"expected_content_hash": "fresh", "document": {"routines": [{"npc_id": ""}]}})
    missing = client.put(url, json={"document": {}})

    assert saved.status_code == 200 and saved.json()["content_hash"] == "fresh"
    assert stale.status_code == 409 and stale.json()["detail"]["error"].startswith("world_play_sections_conflict")
    assert invalid.status_code == 422
    assert invalid.json()["detail"]["findings"] == [
        "play_section_invalid:routines.0.npc_id:String should have at least 1 character"]
    assert missing.status_code == 422  # a save names the draft it replaces
    paths = app.openapi()["paths"]
    assert {"/api/rpg/worlds/{world_id}/play-sections", "/api/rpg/worlds/{world_id}/play-sections/publish",
            "/api/rpg/worlds/{world_id}/play-sections/draft-from-lore"} <= set(paths)


def test_a_quests_rewards_are_offered_and_no_model_is_said(monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds.reward_prompts import RewardsUnavailable

    drafted = {"quest_id": "q", "promises": [{"line": "Bran's trust", "kind": "standing", "person": "npc:bran", "by": 5}],
               "sets": [], "fact_effects": []}

    def propose(world_id: str, quest_id: str):
        if world_id == "world:mute":
            raise RewardsUnavailable("no_world_forge_model:none")
        if quest_id != "q":
            raise KeyError(f"quest_not_found:{quest_id}")
        return {"ok": True, "world_id": world_id, "quest_id": quest_id, "proposal": drafted, "refused": ""}

    monkeypatch.setattr("app.apps.rpg.genesis.worlds.reward_authoring.propose_rewards", propose)
    app = FastAPI()
    include_router_registrar(app, register_rpg_world_authoring_routes)
    client = TestClient(app)
    offered = client.post("/api/rpg/worlds/world:aurelia/rewards/proposal", json={"quest_id": "q"})
    assert (offered.status_code, offered.json()["proposal"]) == (200, drafted)
    mute = client.post("/api/rpg/worlds/world:mute/rewards/proposal", json={"quest_id": "q"})
    assert (mute.status_code, mute.json()["detail"]["error"]) == (503, "rewards_unavailable:no_world_forge_model:none")
    assert client.post("/api/rpg/worlds/world:aurelia/rewards/proposal", json={"quest_id": "gone"}).status_code == 404
    assert client.post("/api/rpg/worlds/world:aurelia/rewards/proposal", json={}).status_code == 422


def test_an_old_story_is_offered_and_no_model_is_said(monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds.old_story_prompts import OldStoryUnavailable

    answers = {"world:aurelia": {"ok": True, "world_id": "world:aurelia", "proposal": None, "refused": "no reader followed it"},
               "world:mute": OldStoryUnavailable("no_world_forge_model:none"), "world:gone": KeyError("world_not_found:world:gone"),
               "world:new": ValueError("world_play_sections_need_a_published_revision:world:new")}

    def propose(world_id: str):
        answer = answers[world_id]
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr("app.apps.rpg.genesis.worlds.old_story_authoring.propose_old_story", propose)
    app = FastAPI()
    include_router_registrar(app, register_rpg_world_authoring_routes)
    client = TestClient(app)
    offered = client.post("/api/rpg/worlds/world:aurelia/old-stories/proposal")
    assert (offered.status_code, offered.json()) == (200, answers["world:aurelia"])
    mute = client.post("/api/rpg/worlds/world:mute/old-stories/proposal")
    assert (mute.status_code, mute.json()["detail"]["error"]) == (503, "old_story_unavailable:no_world_forge_model:none")
    assert client.post("/api/rpg/worlds/world:gone/old-stories/proposal").status_code == 404
    unpublished = client.post("/api/rpg/worlds/world:new/old-stories/proposal")
    assert 400 <= unpublished.status_code < 500 and "need_a_published_revision" in unpublished.text
