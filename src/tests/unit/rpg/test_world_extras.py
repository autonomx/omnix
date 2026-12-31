"""A published world's extras made by one press (genesis/worlds/world_extras.py)."""
from __future__ import annotations

from importlib import import_module
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.apps.rpg.edge.api.feature_routes.rpg_world_extras_routes import register_rpg_world_extras_routes
from app.apps.rpg.genesis.worlds import world_extras
from app.apps.rpg.genesis.worlds.progression_authoring import TreeWorldNotFound

WORLD = "world:hollow"
STORY = {"story": {"id": "old:one"}, "texts": {}, "place_finds": []}


QUEST = {"id": "quest:hollow", "name": "The hollow", "rewards": ["the town's thanks"]}
DRAFTED = {"quest_id": "quest:hollow", "promises": [{"line": "the town's thanks", "kind": "story"},
                                                    {"line": "a purse", "kind": "coin", "copper": 100}]}


def _statuses(state: dict) -> dict[str, str]:
    return {row["id"]: row["status"] for row in state["items"]}


class _Library:
    """One world with a quest whose reward has no kind, the makers that change it, and a thread pool that runs what it is given when told to."""

    def __init__(self, monkeypatch, *, metadata=None, canon=None, published=True, run_status="ready", source="hybrid",
                 model=True, archived=False) -> None:
        self.metadata, self.calls, self.jobs = dict(metadata or {}), [], []
        self.document = {"canon": {"quests": [QUEST], **(canon or {})}} if published else {}
        self.world_status, self.source, self.fail = "archived" if archived else "published", source, ""
        library = self

        class _Work:
            world_scenarios = SimpleNamespace(get_world=lambda context, world_id, for_update=False: library.world())
            world_library = SimpleNamespace(
                list_generation_runs=lambda context, **kwargs: [{"status": run_status}] if run_status else [])

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def rollback(self):
                pass

        def inputs(world_id, database):
            if world_id != WORLD:
                raise TreeWorldNotFound()
            return library.world(), library.document

        def maker(name, change):
            def make(world_id, *, database=None):
                library.calls.append((name, _statuses(world_extras.world_extras_state(world_id))))
                if library.fail == name:
                    raise RuntimeError("broken")
                return change()
            return make

        def forged(left, *stories):
            library.metadata[world_extras.FORGED_KEY] = {"left": left, "stories": list(stories)}
            return left

        monkeypatch.setattr(import_module("app.persistence.unit_of_work"), "unit_of_work", lambda database=None: _Work())
        monkeypatch.setattr("app.security.tenant_context.current_tenant", lambda: SimpleNamespace(workspace_id="w1"))
        monkeypatch.setattr(world_extras, "_inputs", inputs)
        monkeypatch.setattr(world_extras, "design_model_available", lambda: model)
        monkeypatch.setattr(world_extras, "_RUNNING", {})
        monkeypatch.setattr(world_extras, "_MAKERS",
                            SimpleNamespace(submit=lambda run, *args: library.jobs.append(lambda: run(*args))))
        monkeypatch.setattr(world_extras, "request_world_scenery", maker("scenery", lambda: True))
        monkeypatch.setattr(world_extras, "prepare_opening_scenarios_for_launch", maker("prepare", dict))
        monkeypatch.setattr(world_extras.map_atlas_authoring, "make_world_atlas", maker(
            "maps", lambda: library.metadata.update({world_extras.ATLAS_KEY: {"places": 1}})))
        monkeypatch.setattr(world_extras.progression_authoring, "make_world_tree", maker(
            "progression", lambda: library.metadata.update({world_extras.TREE_KEY: {"tree_id": "t"}})))
        monkeypatch.setattr(world_extras.main_story_drafting, "make_world_main_story", maker(
            "main_story", lambda: library.metadata.update({world_extras.MAIN_STORY_KEY: {"title": "s"}})))
        old = world_extras.old_story_authoring
        monkeypatch.setattr(old, "mark_old_stories_pending", maker("mark", lambda: forged(2) or True))
        monkeypatch.setattr(old, "make_next_old_story", maker(
            "old_story", lambda: forged(old.old_stories_left(library.world()) - 1, STORY)))

        def rewarded(left, *quests):
            library.metadata[world_extras.REWARDS_KEY] = {"left": left, "quests": list(quests)}
            return left

        rewards = world_extras.reward_authoring
        monkeypatch.setattr(rewards, "mark_rewards_pending", maker("mark_rewards", lambda: rewarded(["quest:hollow"]) or True))
        monkeypatch.setattr(rewards, "make_next_rewards", maker("rewards", lambda: rewarded([], DRAFTED)))

    def world(self) -> dict:
        return {"id": WORLD, "status": self.world_status, "source_mode": self.source, "metadata": dict(self.metadata)}

    def names(self) -> list[str]:
        return [name for name, _ in self.calls]


def test_one_press_makes_all_of_them_in_order_and_refreshes_the_openings(monkeypatch) -> None:
    library = _Library(monkeypatch)
    assert _statuses(world_extras.world_extras_state(WORLD)) == dict.fromkeys(world_extras.EXTRAS, "missing")
    started = world_extras.start_world_extras(WORLD)
    assert started["running"] and _statuses(started) == dict.fromkeys(world_extras.EXTRAS, "queued")
    world_extras.start_world_extras(WORLD)  # a second press while they are being made
    [job] = library.jobs
    job()
    assert library.names() == ["maps", "scenery", "progression", "main_story", "mark", "old_story", "old_story",
                               "mark_rewards", "rewards", "prepare"]
    assert library.calls[2][1] == {"maps": "made", "progression": "making", "main_story": "queued", "old_stories": "queued",
                                   "rewards": "queued"}
    finished = world_extras.world_extras_state(WORLD)
    assert not finished["running"] and _statuses(finished) == dict.fromkeys(world_extras.EXTRAS, "made")
    world_extras.start_world_extras(WORLD)
    assert len(library.jobs) == 1  # nothing is missing: nothing is asked for


def test_only_what_is_missing_or_failed_is_made(monkeypatch) -> None:
    library = _Library(monkeypatch, canon={"old_stories": [{"id": "the author's"}], "quests": []}, metadata={
        world_extras.ATLAS_KEY: {"places": 1},
        world_extras.progression_authoring.PROPOSAL_KEY: {"tree": {"tree_id": "draft"}, "findings": ["x"]},
        world_extras.main_story_drafting.PROPOSAL_KEY: {"made": False, "error": "provider_unavailable:x"}})
    state = world_extras.start_world_extras(WORLD)
    assert _statuses(state) == {"maps": "made", "progression": "waiting", "main_story": "queued", "old_stories": "made",
                                "rewards": "made"}
    library.jobs[0]()
    assert library.names() == ["main_story", "prepare"]


@pytest.mark.parametrize(("state", "expected"), [
    ({"left": 1, "stories": [STORY]}, ("missing", "")),  # stopped half-way: a press goes on
    ({"left": 0, "stories": [], "error": "no_world_forge_model:x"}, ("failed", "model_unavailable")),
    ({"left": 0, "stories": [], "refused": [{"why": "x"}]}, ("failed", "not_made")),
    ({"left": 0, "stories": [STORY], "error": "ValueError"}, ("made", "")),
])
def test_where_the_old_stories_stand(state, expected) -> None:
    world = {"metadata": {world_extras.FORGED_KEY: state}}
    assert world_extras.extras_of(world, {})["old_stories"] == expected


@pytest.mark.parametrize(("state", "expected"), [
    ({}, ("missing", "")),
    ({"left": ["quest:hollow"], "quests": []}, ("missing", "")),
    ({"left": [], "quests": [], "error": "no_world_forge_model:x"}, ("failed", "model_unavailable")),
    ({"left": [], "quests": [], "refused": [{"quest_id": "quest:hollow", "why": "x"}]}, ("failed", "not_made")),
    ({"left": [], "quests": [DRAFTED]}, ("made", "")),
])
def test_where_the_rewards_stand(state, expected) -> None:
    world = {"metadata": {world_extras.REWARDS_KEY: state}}
    assert world_extras.extras_of(world, {"canon": {"quests": [QUEST]}})["rewards"] == expected


def test_an_author_with_quests_of_their_own_is_told_on_their_page_alone() -> None:
    """What is drafted here never goes into the author's quests, so nothing is offered that would come to nothing."""
    world = {"metadata": {world_extras.PLAY_SECTIONS_KEY: {"document": {"quests": [{"id": "quest:hollow"}]}}}}
    assert "rewards" not in world_extras.extras_of(world, {"canon": {"quests": [QUEST]}})


def test_a_maker_that_breaks_leaves_the_world_free_to_be_asked_again(monkeypatch, caplog) -> None:
    library = _Library(monkeypatch)
    library.fail = "progression"
    world_extras.start_world_extras(WORLD)
    library.jobs[0]()
    assert "rpg_world_extras_stopped" in caplog.text
    state = world_extras.start_world_extras(WORLD)
    assert _statuses(state)["maps"] == "made" and _statuses(state)["progression"] == "queued" and len(library.jobs) == 2


@pytest.mark.parametrize(("run_status", "source", "prepared"), [
    ("review", "hybrid", False), ("", "hybrid", False), ("", "imported", True), ("ready", "hybrid", True)])
def test_the_openings_are_refreshed_only_where_that_starts_no_generation(monkeypatch, run_status, source, prepared) -> None:
    library = _Library(monkeypatch, run_status=run_status, source=source)
    world_extras.start_world_extras(WORLD)
    library.jobs[0]()
    assert ("prepare" in library.names()) is prepared


def test_the_routes_say_why_they_cannot_start(monkeypatch) -> None:
    app = FastAPI()
    register_rpg_world_extras_routes(app.router)
    client = TestClient(app)
    path = f"/api/rpg/worlds/{WORLD}/extras"

    library = _Library(monkeypatch, published=False)
    assert client.get(path).json()["published"] is False
    refused = client.post(path)
    assert (refused.status_code, refused.json()["detail"]["error"]) == (409, "world_not_published")
    _Library(monkeypatch, model=False)
    assert (client.post(path).status_code, client.post(path).json()["detail"]["error"]) == (503, "no_model")
    archived = _Library(monkeypatch, archived=True)
    assert client.post(path).status_code == 409
    assert client.get("/api/rpg/worlds/world:other/extras").status_code == 404
    assert library.jobs == archived.jobs == []
    library = _Library(monkeypatch)
    assert client.post(path).json()["running"] is True and len(library.jobs) == 1
