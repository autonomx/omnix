"""The wizard's World Forge campaign plays from a world of the library (genesis/forge/wizard_world.py)."""
from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest

from app.apps.rpg.genesis.forge.contract import CampaignGenesisContract
from app.apps.rpg.genesis.forge.wizard_world import APPROVED_BY, advance_wizard_world, wizard_world_id

CAMPAIGN = "rpg_wizard_1"


class _Library:
    """The library as the steps find it, and what they ask of it."""

    def __init__(self, *, world=None, review=None, runs=(), results=(), prepared=()) -> None:
        self.world, self.review, self.runs, self.results, self.prepared = world, review, list(runs), list(results), list(prepared)
        self.left = 0  # old stories still to be written after a step that writes one
        self.calls: list[tuple[str, dict]] = []

    def install(self, monkeypatch) -> None:
        library = self

        class _Work:
            world_scenarios = SimpleNamespace(get_world=lambda context, world_id: library.world)
            world_library = SimpleNamespace(list_generation_runs=lambda context, **kwargs: library.runs)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def rollback(self):
                pass

        def record(name, result=None):
            def call(*args, **kwargs):
                library.calls.append((name, {"args": args, **kwargs}))
                return result() if callable(result) else result
            return call

        monkeypatch.setattr(importlib.import_module("app.persistence.unit_of_work"), "unit_of_work",
                            lambda database=None: _Work())
        monkeypatch.setattr("app.security.tenant_context.current_tenant", lambda: object())
        worlds = "app.apps.rpg.genesis.worlds"
        monkeypatch.setattr(f"{worlds}.postgres_service.create_world_project", record("create"))
        monkeypatch.setattr(f"{worlds}.profile_authoring.read_world_profile_review",
                            lambda world_id, database=None: {"review": library.review})
        monkeypatch.setattr(f"{worlds}.profile_authoring.approve_world_profile_review", record("approve"))
        monkeypatch.setattr(f"{worlds}.library_service.start_world_library_generation", record("generate"))
        monkeypatch.setattr(f"{worlds}.library_service.read_world_generation",
                            lambda run_id, database=None, reconcile=True: {"run": library.runs[0],
                                                                           "topic_results": library.results})
        monkeypatch.setattr(f"{worlds}.library_service.publish_world_library_generation", record("publish"))
        monkeypatch.setattr(f"{worlds}.generation_acceptance.accept_world_generation_candidates", record("accept"))
        monkeypatch.setattr(f"{worlds}.generation_retry.retry_failed_world_generation", record("retry"))
        monkeypatch.setattr(f"{worlds}.launch_repair_service.prepare_opening_scenarios_for_launch",
                            record("prepare", lambda: {"prepared": library.prepared}))
        monkeypatch.setattr(f"{worlds}.map_atlas_authoring.make_world_atlas", record("maps", False))
        monkeypatch.setattr(f"{worlds}.map_atlas_authoring.mark_world_atlas_pending", record("mark", True))
        monkeypatch.setattr(f"{worlds}.scenery_authoring.request_world_scenery", record("scenery", True))
        monkeypatch.setattr(f"{worlds}.progression_authoring.make_world_tree", record("tree", False))
        monkeypatch.setattr(f"{worlds}.progression_authoring.mark_world_tree_pending", record("mark_tree", True))
        monkeypatch.setattr(f"{worlds}.main_story_drafting.make_world_main_story", record("story", False))
        monkeypatch.setattr(f"{worlds}.main_story_drafting.mark_world_story_pending", record("mark_story", True))
        monkeypatch.setattr(f"{worlds}.old_story_authoring.make_next_old_story", record("old_story", lambda: library.left))
        monkeypatch.setattr(f"{worlds}.old_story_authoring.mark_old_stories_pending", record("mark_old_stories", True))
        monkeypatch.setattr(f"{worlds}.reward_authoring.make_next_rewards", record("rewards", lambda: library.left))
        monkeypatch.setattr(f"{worlds}.reward_authoring.mark_rewards_pending", record("mark_rewards", True))


def _contract() -> CampaignGenesisContract:
    return CampaignGenesisContract.model_validate({
        "campaign_template": "classic_fantasy", "genre": "frontier fantasy", "tone": "grim",
        "identity": {"name": "Wren"}, "world_options": {"starting_location": "old_mill", "seed": 9},
        "world_forge": {"enabled": True, "depth": "quick"}})


def _step(library, monkeypatch, launch=None):
    library.install(monkeypatch)
    return advance_wizard_world(_contract(), campaign_id=CAMPAIGN, launch=launch or (lambda opening: {"opened": opening}))


def test_the_steps_from_nothing_to_a_world_generating(monkeypatch) -> None:
    library = _Library()
    step = _step(library, monkeypatch)
    assert (step.stage, step.waiting, step.world_id) == ("world", True, wizard_world_id(CAMPAIGN))
    [(name, call)] = library.calls
    request = call["args"][0]
    assert name == "create" and request.world_id == "world:campaign:rpg_wizard_1" and request.title == "Wren's world"
    assert (request.genre, request.tone, request.seed) == ("frontier fantasy", "grim", 9)

    profiling = _Library(world={"id": "w"}, review={"status": "generating", "profile": {}})
    assert _step(profiling, monkeypatch).stage == "profile" and profiling.calls == []  # waits on the profile job

    reviewing = _Library(world={"id": "w"}, review={"status": "review_required", "profile": {"x": 1},
                                                    "profile_revision": 2})
    step = _step(reviewing, monkeypatch)
    [(name, call)] = reviewing.calls
    assert (step.stage, step.waiting, name) == ("profile", False, "approve")
    assert call["expected_profile_revision"] == 2 and call["approved_by"] == APPROVED_BY  # the player's approval

    approved = _Library(world={"id": "w"}, review={"status": "approved"})
    step = _step(approved, monkeypatch)
    [(name, call)] = approved.calls
    assert (step.stage, step.waiting, name, call["depth"]) == ("generating", True, "generate", "quick")


def test_generation_awaited_then_accepted_published_and_launched_from_the_named_opening(monkeypatch) -> None:
    running = _Library(world={"id": "w"}, review={"status": "approved"}, runs=[{"run_id": "r", "status": "running"}])
    assert _step(running, monkeypatch).waiting

    review = _Library(world={"id": "w"}, review={"status": "approved"}, runs=[{"run_id": "r", "status": "review"}],
                      results=[{"topic_id": "places", "status": "accepted"}, {"topic_id": "actors", "status": "ready"}])
    step = _step(review, monkeypatch)
    assert step.stage == "publishing" and [name for name, _ in review.calls] == ["accept", "publish"]
    assert review.calls[0][1]["topic_ids"] == ["actors"]  # only what was not yet accepted

    openings = [{"scenario_id": "scenario:gate", "title": "At the Gate",
                 "result": {"scenario_revision": {"document": {"starting_location_id": "location:gate"}}}},
                {"scenario_id": "scenario:mill", "title": "Dawn at the Old Mill",
                 "result": {"scenario_revision": {"document": {"starting_location_id": "location:old-mill"}}}}]
    published = _Library(world={"id": "w"}, review={"status": "approved"}, runs=[{"run_id": "r", "status": "ready"}],
                         prepared=openings)
    step = _step(published, monkeypatch)
    # Its atlas from its lore: marked first, so the progress says "maps" while the model reads ...
    assert (step.stage, [name for name, _ in published.calls]) == ("maps", ["mark"])
    tried = {"progression_tree_proposal": {"tree": None, "error": "no_model"},  # its tree and story: below
             "main_story_proposal": {"made": False, "error": "no_model"}, "forged_old_stories": {"left": 0},
             "forged_rewards": {"left": []}}
    marked = _Library(world={"id": "w", "metadata": {"map_atlas_proposal": {"atlas": None, "pending": True}, **tried}},
                      review={"status": "approved"}, runs=[{"run_id": "r", "status": "ready"}], prepared=openings)
    step = _step(marked, monkeypatch)
    # ... then made, its scenery asked for beside it, and on to the launch in the same step (a failed atlas is never retried in a loop).
    assert step.launched and [name for name, _ in marked.calls] == ["maps", "scenery", "prepare"]

    ready = _Library(world={"id": "w", "metadata": {"map_atlas_proposal": {"error": "no_model"}, **tried}},
                     review={"status": "approved"}, runs=[{"run_id": "r", "status": "ready"}], prepared=openings)
    step = _step(ready, monkeypatch)
    assert "maps" not in [name for name, _ in ready.calls]  # a failed atlas is not tried again
    assert step.launched and step.detail["launch"]["opened"]["scenario_id"] == "scenario:mill"  # the wizard's place

    unmarked = _Library(world={"id": "w"}, review={"status": "approved"}, runs=[{"run_id": "r", "status": "ready"}],
                        prepared=openings)
    unmarked.install(monkeypatch)
    monkeypatch.setattr("app.apps.rpg.genesis.worlds.map_atlas_authoring.mark_world_atlas_pending",
                        lambda world_id, database=None: False)
    monkeypatch.setattr("app.apps.rpg.genesis.worlds.progression_authoring.mark_world_tree_pending",
                        lambda world_id, database=None: False)
    monkeypatch.setattr("app.apps.rpg.genesis.worlds.main_story_drafting.mark_world_story_pending",
                        lambda world_id, database=None: False)
    monkeypatch.setattr("app.apps.rpg.genesis.worlds.old_story_authoring.mark_old_stories_pending",
                        lambda world_id, database=None: False)
    monkeypatch.setattr("app.apps.rpg.genesis.worlds.reward_authoring.mark_rewards_pending",
                        lambda world_id, database=None: False)
    step = advance_wizard_world(_contract(), campaign_id=CAMPAIGN, launch=lambda opening: {"opened": opening})
    # A mark that cannot be written never holds up the launch: the world goes on with its derived maps.
    assert step.launched and [name for name, _ in unmarked.calls] == ["prepare"]


def test_the_worlds_main_story_is_marked_then_made_before_the_launch(monkeypatch) -> None:
    done = {"map_atlas_proposal": {"error": "no_model"}, "progression_tree_proposal": {"error": "no_model"},
            "forged_old_stories": {"left": 0}, "forged_rewards": {"left": []}}
    openings = [{"scenario_id": "scenario:mill", "title": "Dawn at the Old Mill",
                 "result": {"scenario_revision": {"document": {"starting_location_id": "location:old-mill"}}}}]
    unmade = _Library(world={"id": "w", "metadata": done}, review={"status": "approved"},
                      runs=[{"run_id": "r", "status": "ready"}], prepared=openings)
    step = _step(unmade, monkeypatch)
    assert (step.stage, [name for name, _ in unmade.calls]) == ("story", ["mark_story"])  # the progress says "story"
    marked = _Library(world={"id": "w", "metadata": {**done, "main_story_proposal": {"pending": True}}},
                      review={"status": "approved"}, runs=[{"run_id": "r", "status": "ready"}], prepared=openings)
    step = _step(marked, monkeypatch)
    assert step.launched and [name for name, _ in marked.calls] == ["story", "prepare"]  # made, then on to the launch
    told = _Library(world={"id": "w", "metadata": {**done, "main_story_proposal": {"made": False, "refused": "x"}}},
                    review={"status": "approved"}, runs=[{"run_id": "r", "status": "ready"}], prepared=openings)
    step = _step(told, monkeypatch)
    assert step.launched and [name for name, _ in told.calls] == ["prepare"]  # one that could not be made is not retried


@pytest.mark.parametrize(("key", "mark", "make", "stage", "left"), [
    ("forged_old_stories", "mark_old_stories", "old_story", "old_stories", (0, 1, 2)),
    ("forged_rewards", "mark_rewards", "rewards", "rewards", ([], ["q:2"], ["q:1", "q:2"])),
])
def test_old_stories_and_rewards_are_marked_then_written_one_a_step(monkeypatch, key, mark, make, stage, left) -> None:
    none, one, two = left
    done = {"forged_old_stories": {"left": 0}, "forged_rewards": {"left": []},
            "map_atlas_proposal": {"error": "no_model"}, "progression_tree_proposal": {"error": "no_model"},
            "main_story_proposal": {"made": False, "error": "no_model"}}
    del done[key]
    openings = [{"scenario_id": "scenario:mill", "title": "Dawn at the Old Mill",
                 "result": {"scenario_revision": {"document": {"starting_location_id": "location:old-mill"}}}}]

    def stepped(left, **metadata) -> tuple:
        library = _Library(world={"id": "w", "metadata": {**done, **metadata}}, review={"status": "approved"},
                           runs=[{"run_id": "r", "status": "ready"}], prepared=openings)
        library.left = left
        step = _step(library, monkeypatch)
        return step.stage, step.waiting, [name for name, _ in library.calls]

    assert stepped(none) == (stage, False, [mark])
    assert stepped(one, **{key: {"left": two}}) == (stage, False, [make])  # one more to write
    assert stepped(none, **{key: {"left": one}}) == ("launched", False, [make, "prepare"])
    assert stepped(none, **{key: {"left": none, "error": "no_model"}}) == ("launched", False, ["prepare"])


def test_topics_held_back_by_a_review_are_made_again_once_it_is_accepted(monkeypatch) -> None:
    results = [{"topic_id": "pressures", "status": "needs_review"}, {"topic_id": "quests", "status": "blocked"},
               {"topic_id": "opening_scenarios", "status": "blocked"}, {"topic_id": "places", "status": "accepted"}]
    review = _Library(world={"id": "w"}, review={"status": "approved"}, runs=[{"run_id": "r", "status": "review"}],
                      results=results)
    step = _step(review, monkeypatch)
    # Accepting can't take a topic that has no candidate: the reviewed ones are accepted, the held-back made again.
    assert (step.stage, step.waiting) == ("generating", True)
    assert [name for name, _ in review.calls] == ["accept", "retry"]
    assert review.calls[0][1]["topic_ids"] == ["pressures"]
    assert review.calls[1][1]["selected_topic_ids"] == ["opening_scenarios", "quests"]

    retried = {"scope": {"retry_of_run_id": "r", "selected_topic_ids": ["opening_scenarios", "quests"]}}
    again = _Library(world={"id": "w"}, review={"status": "approved"},
                     runs=[{"run_id": "r2", "status": "review", "context": retried}],
                     results=[{"topic_id": "quests", "status": "blocked"}, {"topic_id": "places", "status": "accepted"}])
    with pytest.raises(ValueError, match="wizard_world_generation_blocked:r2:quests"):
        _step(again, monkeypatch)  # a retry that is blocked again, with nothing new to accept, is not repeated
    assert again.calls == []


def test_a_failed_generation_is_an_error_not_a_campaign_without_a_world(monkeypatch) -> None:
    failed = _Library(world={"id": "w"}, review={"status": "approved"}, runs=[{"run_id": "r", "status": "failed"}])
    with pytest.raises(ValueError, match="wizard_world_generation_failed"):
        _step(failed, monkeypatch)


def test_the_worlds_growth_tree_is_drafted_after_its_maps_and_never_retried(monkeypatch) -> None:
    """ability-trees.md, Q-41: World Forge drafts the world's tree from its lore, marked first so the progress says
    "progression", then drafted and adopted, and on to the launch; a world whose tree failed launches on the generic
    tree and is not asked again."""
    openings = [{"scenario_id": "scenario:mill", "title": "Dawn at the Old Mill",
                 "result": {"scenario_revision": {"document": {"starting_location_id": "location:old-mill"}}}}]
    mapped = {"map_atlas": {"places": []}, "forged_old_stories": {"left": 0}, "forged_rewards": {"left": []},
              "main_story_proposal": {"made": False, "error": "no_model"}}
    unasked = _Library(world={"id": "w", "metadata": dict(mapped)}, review={"status": "approved"},
                       runs=[{"run_id": "r", "status": "ready"}], prepared=openings)
    step = _step(unasked, monkeypatch)
    assert (step.stage, step.percent, [name for name, _ in unasked.calls]) == ("progression", 88, ["mark_tree"])
    pending = _Library(world={"id": "w", "metadata": {**mapped, "progression_tree_proposal": {"tree": None,
                                                                                               "pending": True}}},
                       review={"status": "approved"}, runs=[{"run_id": "r", "status": "ready"}], prepared=openings)
    step = _step(pending, monkeypatch)
    assert step.launched and [name for name, _ in pending.calls] == ["tree", "prepare"]
    failed = _Library(world={"id": "w", "metadata": {**mapped, "progression_tree_proposal": {"error": "no_model"}}},
                      review={"status": "approved"}, runs=[{"run_id": "r", "status": "ready"}], prepared=openings)
    step = _step(failed, monkeypatch)
    assert step.launched and [name for name, _ in failed.calls] == ["prepare"]
