"""The path a new hero is offered is the path they start on (ability-trees.md): the world's own tree's paths, or the
generic tree's in a world without one; any other refuses the launch."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.apps.rpg.genesis.worlds.published_launch import _hero_path
from app.apps.rpg.rules.player.growth import TREE_KEY, choose_path, generic_tree, path_choices, world_tree

BUNDLES = Path(__file__).parents[4] / "resources/examples/rpg/world-bundles"
TREES = sorted(BUNDLES.glob("*/progression-tree.json"))


def _world(file: Path) -> dict:
    stored = json.loads(file.read_text(encoding="utf-8"))
    return {"metadata": {TREE_KEY: stored.get("tree", stored)}}


@pytest.mark.parametrize("file", TREES, ids=lambda file: file.parent.name)
def test_every_path_of_a_bundled_world_is_offered_and_taken(file: Path) -> None:
    world = _world(file)
    tree = world_tree(world)
    assert tree is not None
    offered = path_choices(tree)
    assert len(offered) >= 3
    for row in offered:
        assert row["name"] and row["summary"] and row["skills"]
        assert _hero_path({"path": row["id"]}, world) == row["id"]
        assert choose_path(tree, row["id"], "combat")["path_id"] == row["id"]


def test_a_world_without_a_tree_offers_the_generic_paths_and_refuses_another() -> None:
    assert [row["id"] for row in path_choices(generic_tree())] == ["fighter", "scout", "talker", "scholar"]
    assert _hero_path({"path": "scholar"}, {"metadata": {}}) == "scholar"
    assert _hero_path({"path": "Scholar"}, {}) == "Scholar"  # by name too, as the seat reads it
    assert _hero_path({}, {}) == _hero_path(None, {}) == ""
    with pytest.raises(ValueError, match="hero_path_refused:mage"):
        _hero_path({"path": "mage"}, {})
    with pytest.raises(ValueError, match="hero_path_refused:scholar"):
        _hero_path({"path": "scholar"}, _world(TREES[0]))


def test_a_ready_made_hero_still_begins_in_a_world_whose_tree_lost_their_path(monkeypatch) -> None:
    from types import SimpleNamespace

    from app.apps.rpg.genesis.worlds import postgres_service, published_launch
    from app.apps.rpg.genesis.worlds.builtin_worlds import launch_option

    assert _hero_path({"path": "scholar"}, {}, ready_made=True) == "scholar"
    assert _hero_path({"path": "mage"}, {}, ready_made=True) == ""  # the path their capability names
    opening = SimpleNamespace(protagonist_options=({"id": "protagonist:a", "name": "A", "path": "mage"},))
    monkeypatch.setattr(postgres_service, "load_published_resources", lambda **_: (None, None, opening))
    monkeypatch.setattr(published_launch, "launch_published_scenario", lambda **launch: launch)
    begun = launch_option({"world_id": "world:a", "world_revision": 1, "compatible_release": 1,
                           "scenario_id": "scenario:a", "revision": 1}, "", sessions=None, database=None)
    assert begun["ready_made"] is True and begun["new_game"]["path"] == "mage"
