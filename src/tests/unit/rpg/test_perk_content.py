"""The perks and styles written for the three bundled worlds and the generic tree (docs/rpg/design/perks-and-styles.md,
9 and 13): each path has one that works, each skill has an ability, and nothing written for a style is only told."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.rules import held_abilities
from app.apps.rpg.rules.player import growth, perk_check, styles, tree as growth_tree

BUNDLES = Path(__file__).resolve().parents[4] / "resources" / "examples" / "rpg" / "world-bundles"
STYLED = {"aurelia-echoes-beyond-the-gate": {"blades", "persuasion"}, "the-market-road": {"deception", "investigation"},
          "vesper-9-city-of-borrowed-minds": {"close_quarters", "streetwise"}, "generic": set()}


def _tree(world: str) -> dict[str, Any]:
    if world == "generic":
        return growth.generic_tree()
    raw = json.loads((BUNDLES / world / "progression-tree.json").read_text(encoding="utf-8"))
    tree, errors = growth_tree.checked_tree(raw, source="world")
    assert errors == []
    return tree


@pytest.mark.parametrize("world", STYLED)
def test_each_path_has_a_perk_that_works_and_each_skill_an_ability(world: str) -> None:
    tree = _tree(world)
    rows = list(growth_tree.abilities(tree).values())
    working = {row["path_id"] for row in rows if perk_check.works(tree, row)}
    assert working == {path["path_id"] for path in growth_tree.paths(tree)}
    asked = {(row.get("requires_skill") or {}).get("skill_id") for row in rows}
    assert set(growth_tree.skills(tree)) - asked == set()


@pytest.mark.parametrize("world", STYLED)
def test_the_styles_stand_where_the_owner_chose_them(world: str) -> None:
    tree = _tree(world)
    assert {skill_id for skill_id in growth_tree.skills(tree) if styles.of_skill(tree, skill_id)} == STYLED[world]


@pytest.mark.parametrize("world", [world for world, skills in STYLED.items() if skills])
def test_every_step_of_a_style_does_something_through_its_skill(world: str) -> None:
    tree = _tree(world)
    for skill_id in STYLED[world]:
        skill = growth_tree.skills(tree)[skill_id]
        helps = set(skill.get("checks") or []) or {"melee_attack", "ranged_attack", "enemy_attack"}
        for row in growth_tree.abilities(tree).values():
            if (row.get("requires_skill") or {}).get("skill_id") != skill_id or not row.get("style"):
                continue
            if row.get("keeps"):
                assert perk_check.works(tree, row), row["ability_id"]
                continue
            used = held_abilities.uses(row)
            assert used.counts and used.story == (), row["ability_id"]
            assert set(used.readied) | set(used.sustained) <= helps, row["ability_id"]
