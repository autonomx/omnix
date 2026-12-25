"""What a growth tree may not write of its perks: a test for each refusal, whose words name the ability or the skill
(docs/rpg/design/perks-and-styles.md, 4.5; scenario 28)."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.rules import perks
from app.apps.rpg.rules.player import perk_check, tree as growth_tree

from .test_ability_trees import _cyber_raw


def _raw() -> dict[str, Any]:
    """The small world's tree with a sword and a doctor's craft in it, so that each kind of skill is there."""
    raw = copy.deepcopy(_cyber_raw())
    check = next(row["ranks"] for row in raw["skills"] if row["skill_id"] == "hardware")
    weapon = next(row["ranks"] for row in raw["skills"] if row["skill_id"] == "pistols")
    raw["skills"] += [
        {"skill_id": "blades", "name": "Blades", "role": "weapon", "words": ["katana", "knife"], "ranks": weapon},
        {"skill_id": "surgery", "name": "Surgery", "role": "check", "checks": ["medicine"], "ranks": check}]
    raw["paths"][0]["skills"].append("blades")
    raw["paths"][1]["skills"].append("surgery")
    return raw


PATH_OF = {"pistols": "gunslinger", "reflexes": "gunslinger", "blades": "gunslinger", "netrunning": "netrunner",
           "hardware": "netrunner", "surgery": "netrunner", "streetwise": "face", "bluff": "face"}


def _perk(keeps: str, skill_id: str, tier: int, ability_id: str = "the_perk", **more: Any) -> dict[str, Any]:
    return {"ability_id": ability_id, "name": ability_id.replace("_", " ").title(), "description": "It works by itself.",
            "path_id": PATH_OF[skill_id], "tier": tier, "level_required": growth_tree.TIER_LEVEL[tier],
            "purpose": "utility", "kind": "passive", "keeps": keeps, "points": 4,
            "requires_skill": {"skill_id": skill_id, "rank": growth_tree.TIER_RANK[tier]}, **more}


def _errors(*abilities: dict[str, Any]) -> list[str]:
    raw = _raw()
    raw["abilities"] += abilities
    return growth_tree.checked_tree(raw, source="world")[1]


@pytest.mark.parametrize(("keeps", "skill_id", "tier", "more"), [
    ("try_again", "streetwise", 2, {}), ("quick_work", "hardware", 2, {}), ("second_chance", "bluff", 3, {}),
    ("second_chance", "bluff", 4, {"stronger": True}), ("answer", "blades", 2, {}), ("step_between", "blades", 3, {}),
    ("first_steps", "pistols", 2, {}), ("fresh_foe", "pistols", 3, {}), ("press_on", "pistols", 4, {"stronger": True}),
    ("keep_hold", "reflexes", 2, {}), ("keep_hold", "pistols", 2, {}), ("try_again", "surgery", 2, {})])
def test_a_perk_written_as_the_list_has_it_is_taken(keeps: str, skill_id: str, tier: int, more: dict[str, Any]) -> None:
    assert _errors(_perk(keeps, skill_id, tier, **more)) == []


ALONE: list[tuple[str, dict[str, Any], str]] = [
    ("a name not in the list", _perk("always_wins", "bluff", 3), "keeps must be one of try_again"),
    ("below its tier", _perk("second_chance", "bluff", 2), "second_chance is of tier 3 or higher"),
    ("a stronger form below tier 4", _perk("second_chance", "bluff", 3, stronger=True),
     "the stronger form of second_chance is of tier 4"),
    ("a stronger form there is none of", _perk("quick_work", "bluff", 4, stronger=True),
     "quick_work has no stronger form"),
    ("the ordinary form at tier 4", _perk("answer", "blades", 4), "written in its stronger form"),
    ("one that isn't passive", _perk("try_again", "bluff", 2, kind="active"), "only a passive ability has keeps"),
    ("stronger alone", _perk("", "bluff", 4, stronger=True), "stronger goes with keeps"),
    ("a cost", _perk("try_again", "bluff", 2, resource_cost={"stamina": 3}), "no cost and no cooldown"),
    ("a cooldown", _perk("try_again", "bluff", 2, cooldown_turns=2), "no cost and no cooldown"),
    ("ops", _perk("try_again", "bluff", 2, effect_ops=[{"dimension": "resources", "op": "resource_delta",
                                                        "target": "target", "resource": "hp", "amount": -5}]),
     "a perk has no effect_ops"),
    ("no skill", _perk("try_again", "bluff", 2, requires_skill={}), "a perk hangs on a skill of its path"),
    ("less than its tier's rank", _perk("second_chance", "bluff", 3, prerequisites=["smooth_talk"],
                                        requires_skill={"skill_id": "bluff", "rank": 2}), "needs rank 3 in its skill"),
    ("a check's on a weapon skill", _perk("try_again", "pistols", 2), "hangs on a skill for checks, and Pistols is none"),
    ("a fight's on a skill for checks", _perk("fresh_foe", "bluff", 3), "hangs on a weapon skill, and Bluff is none"),
    ("a hold's on a skill for checks", _perk("keep_hold", "bluff", 2), "or a defense skill, and Bluff is none"),
    ("an answer with a gun", _perk("answer", "pistols", 2), "strikes by hand, and Pistols has none"),
    ("stepping between with a gun", _perk("step_between", "pistols", 3), "strikes by hand, and Pistols has none"),
    ("one that never acts", _perk("second_chance", "surgery", 3), "would never act on what Surgery covers (medicine)"),
    ("quick work that never acts", _perk("quick_work", "surgery", 2), "would never act on what Surgery covers"),
]


@pytest.mark.parametrize(("ability", "reason"), [case[1:] for case in ALONE], ids=[case[0] for case in ALONE])
def test_a_perk_written_wrong_is_refused_by_name(ability: dict[str, Any], reason: str) -> None:
    said = [error for error in _errors(ability) if reason in error]
    assert said and all(error.startswith("ability the_perk") for error in said), _errors(ability)


def test_one_effect_twice_on_a_skill_is_refused_unless_it_is_a_line_to_the_stronger_form() -> None:
    first = _perk("second_chance", "bluff", 3, "calm")
    stronger = _perk("second_chance", "bluff", 4, "calmer", stronger=True)
    twice = "skill bluff: second_chance twice does nothing more"
    assert any(twice in error for error in _errors(first, _perk("second_chance", "bluff", 3, "also_calm")))
    assert any(twice in error for error in _errors(first, stronger))  # not in one line
    assert _errors(first, {**stronger, "prerequisites": ["calm"]}) == []


def test_the_first_of_the_line_may_stand_further_back() -> None:
    assert _errors(_perk("try_again", "bluff", 2, "again"),
                   _perk("quick_work", "bluff", 3, "quick", prerequisites=["again"]),
                   _perk("try_again", "bluff", 4, "again_better", stronger=True, prerequisites=["quick"])) \
        == []


def test_the_same_effect_on_two_skills_is_two_perks() -> None:
    assert _errors(_perk("try_again", "bluff", 2, "one"), _perk("try_again", "streetwise", 2, "two")) == []


def test_more_than_half_a_path_of_perks_is_refused() -> None:
    raw = _raw()
    raw["abilities"] = [row for row in raw["abilities"] if row["ability_id"] != "everyone_owes_you"]
    raw["abilities"] += [_perk("try_again", "bluff", 2, "one"), _perk("quick_work", "bluff", 2, "two"),
                         _perk("second_chance", "streetwise", 3, "three")]
    assert "path face: 3 of its 5 abilities are perks: at most half, so that the hero has things to do" \
        in growth_tree.checked_tree(raw, source="world")[1]


def test_an_odd_perk_of_a_world_already_played_is_the_story_s_and_keeps_the_tree() -> None:
    raw = _raw()
    raw["abilities"].append(_perk("always_wins", "bluff", 3))
    tree = growth_tree.normalized_tree(raw, source="world")
    odd = growth_tree.abilities(tree)["the_perk"]
    assert growth_tree.playable_errors(tree) == [] and not perk_check.works(tree, odd)


def test_every_effect_has_its_words_and_a_tier() -> None:
    for name, kept in perks.KEEPS.items():
        assert kept.words.endswith(".") and 2 <= kept.tier <= 4, name
        assert not kept.stronger or kept.stronger != kept.words, name


def test_a_world_with_perks_or_styles_or_a_long_path_goes_in_the_next_file_version() -> None:
    def tree(count: int, **more: Any) -> dict[str, Any]:
        rows = [{"ability_id": f"a{index}", "path_id": "warden", "name": "A"} for index in range(count)]
        return {"play": {"progression_tree": {"skills": [{"skill_id": "blades"}], "abilities": [{**rows[0], **more},
                                                                                                *rows[1:]]}}}

    assert bundle_version(tree(8)) == 2
    assert [bundle_version(row) for row in (tree(9), tree(3, keeps="answer"), tree(3, style="duelist"))] == [6, 6, 6]
    held = tree(3)
    held["play"]["progression_tree"]["skills"][0]["styles"] = [{"style_id": "duelist", "name": "Duelist"}]
    assert bundle_version(held) == 6
