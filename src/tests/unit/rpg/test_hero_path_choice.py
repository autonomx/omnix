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
