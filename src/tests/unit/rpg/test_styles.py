"""Styles: lines of abilities on one skill that end in a mastery, and what a tree may not write of them
(docs/rpg/design/perks-and-styles.md, 5; scenarios 23, 24 and 28)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.rules.player import growth_view, progression, services, styles, tree as growth_tree

from .test_ability_trees import _document
from .test_perk_check import _raw

PATH, SKILL = "face", "bluff"


def step(ability_id: str, tier: int, before: str = "", *, style: str = "patient", keeps: str = "", amount: int = 2,
         check: str = "deceive", **more: Any) -> dict[str, Any]:
    """One ability of a style on the face's skill of bluffing: a perk when it ``keeps``, else one that readies a check."""
    does = {"kind": "passive", "keeps": keeps} if keeps else {
        "kind": "active", "resource_cost": {"stamina": 5}, "cooldown_turns": 2, "effect_ops": [
            {"dimension": "relationships", "op": "modify_next_check", "check": check, "amount": amount, "duration_turns": 1}]}
    return {"ability_id": ability_id, "name": ability_id.replace("_", " ").title(), "description": "A step.",
            "path_id": PATH, "tier": tier, "level_required": growth_tree.TIER_LEVEL[tier], "purpose": "utility",
            "requires_skill": {"skill_id": SKILL, "rank": growth_tree.TIER_RANK[tier]},
            "prerequisites": [before] if before else [], "style": style, **does, **more}


def patient() -> list[dict[str, Any]]:
    return [step("ask_again", 2, keeps="try_again"), step("long_story", 3, "ask_again", amount=3),
            step("never_the_same", 4, "long_story", keeps="try_again", stronger=True, mastery=True)]


def ready() -> list[dict[str, Any]]:
    """A line of four, which opens with an active ability."""
    return [step("quick_word", 1, style="ready"), step("quicker_word", 2, "quick_word", style="ready", amount=3),
            step("always_an_out", 3, "quicker_word", style="ready", keeps="second_chance"),
            step("two_ways_out", 4, "always_an_out", style="ready", keeps="second_chance", stronger=True, mastery=True)]


def written(*abilities: dict[str, Any], named: Any = None) -> dict[str, Any]:
    raw = _raw()
    skill = next(row for row in raw["skills"] if row["skill_id"] == SKILL)
    skill["styles"] = named if named is not None else [
        {"style_id": "patient", "name": "The Long Game", "summary": "Ask, wait, and ask again."},
        {"style_id": "ready", "name": "The Quick Way Out", "summary": "Never leave with nothing."}]
    raw["abilities"] += abilities or [*patient(), *ready()]
    return raw


def errors(raw: dict[str, Any]) -> list[str]:
    return growth_tree.checked_tree(raw, source="world")[1]


def test_a_style_of_three_and_one_of_four_are_taken_and_kept() -> None:
    tree, found = growth_tree.checked_tree(written(), source="world")
    assert found == []
    lines = styles.of_skill(tree, SKILL)
    assert [(line.name, [row["ability_id"] for row in line.steps]) for line in lines] == [
        ("The Long Game", ["ask_again", "long_story", "never_the_same"]),
        ("The Quick Way Out", ["quick_word", "quicker_word", "always_an_out", "two_ways_out"])]
    assert growth_tree.normalized_tree(tree, source="world") == tree
    assert bundle_version(tree) == 6
    assert [ability_id for ability_id, row in growth_tree.abilities(tree).items() if row.get("mastery")] == [
        "never_the_same", "two_ways_out"]


def _with(change: dict[str, dict[str, Any]], *, leave: tuple[str, ...] = (), more: tuple[dict[str, Any], ...] = ()) -> list[str]:
    rows = [{**row, **change.get(row["ability_id"], {})} for row in [*patient(), *ready()] if row["ability_id"] not in leave]
    return errors(written(*rows, *more))


NAMED = [{"style_id": "patient", "name": "The Long Game", "summary": "Ask."},
         {"style_id": "ready", "name": "The Way Out", "summary": "Leave."}]


@pytest.mark.parametrize(("why", "found", "words"), [
    ("one style alone", lambda: errors(written(*patient(), named=NAMED[:1])), "no styles, or 2 or 3"),
    ("four styles", lambda: errors(written(named=[*NAMED, {**NAMED[0], "style_id": "a"}, {**NAMED[0], "style_id": "b"}])),
     "no styles, or 2 or 3"),
    ("an id twice", lambda: errors(written(named=[NAMED[0], NAMED[0]])), "a style_id of its own"),
    ("no name", lambda: errors(written(named=[NAMED[0], {**NAMED[1], "name": ""}])), "has a name and a summary"),
    ("a line of two", lambda: _with({"never_the_same": {"prerequisites": ["ask_again"]}}, leave=("long_story",)),
     "style patient of bluff: 2 abilities have it"),
    ("tiers that don't rise by one", lambda: _with({"ask_again": {"tier": 1, "level_required": 1}}), "of tiers 2, 3, 4"),
    ("a step that builds on another", lambda: _with({"long_story": {"prerequisites": ["smooth_talk"]}}),
     "long_story builds on the one before it"),
    ("a first step that builds on something", lambda: _with({"ask_again": {"prerequisites": ["quick_word"]}}),
     "its first ability, ask_again, builds on none"),
    ("less than its tier's rank", lambda: _with({"long_story": {"requires_skill": {"skill_id": SKILL, "rank": 2}}}),
     "long_story asks for rank 3"),
    ("no perk", lambda: _with({"ask_again": {"kind": "passive", "keeps": "", "hooks": ["patience"]},
                               "never_the_same": {"kind": "active", "keeps": "", "stronger": False,
                                                  "effect_ops": step("x", 4, amount=5)["effect_ops"]}}),
     "style patient of bluff: at least one of its abilities is a perk"),
    ("nothing to do", lambda: _with({"long_story": {"kind": "passive", "effect_ops": [], "resource_cost": {},
                                                    "cooldown_turns": 0, "hooks": ["patience"]}}),
     "style patient of bluff: at least one of its abilities is active"),
    ("a line of four that opens with none to use", lambda: _with({"quick_word": {
        "kind": "passive", "effect_ops": [], "resource_cost": {}, "cooldown_turns": 0, "hooks": ["wit"]}}),
     "opens with an active ability"),
    ("no mastery", lambda: _with({"never_the_same": {"mastery": False}}), "exactly one ability has mastery: true"),
    ("a mastery too early", lambda: _with({"long_story": {"mastery": True}}), "exactly one ability has mastery: true"),
    ("a mastery of no style", lambda: _with({"never_the_same": {"style": ""}}),
     "ability never_the_same: only the last ability of a style has mastery"),
    ("a style the skill hasn't", lambda: _with({"long_story": {"style": "loud"}}), "style loud is not one of the styles"),
    ("a style and no skill", lambda: _with({"long_story": {"requires_skill": {}}}), "it asks for none (requires_skill)"),
    ("masteries alike", lambda: _with({"never_the_same": {"kind": "active", "keeps": "", "stronger": False,
                                                          "effect_ops": step("x", 4)["effect_ops"]},
                                       "two_ways_out": {"kind": "active", "keeps": "", "stronger": False,
                                                        "effect_ops": step("x", 4)["effect_ops"]}}),
     "the masteries of its styles differ"),
])
def test_what_a_style_may_not_be_is_refused_in_words(why: str, found: Any, words: str) -> None:
    assert any(words in error for error in found()), (why, found())


def test_a_path_may_have_fourteen_abilities_and_not_fifteen() -> None:
    raw = written()
    had = sum(1 for row in raw["abilities"] if row["path_id"] == PATH)
    raw["abilities"] += [step(f"more_{number}", 2, style="") for number in range(14 - had)]
    assert errors(raw) == []
    raw["abilities"].append(step("one_too_many", 2, style=""))
    assert f"path {PATH}: 3 to 14 abilities" in errors(raw)


def test_without_its_styles_the_tree_keeps_every_ability_and_passes() -> None:
    raw = written()
    tree = styles.without(growth_tree.normalized_tree(raw, source="world"))
    assert growth_tree.validate_tree(tree) == [] and len(tree["abilities"]) == len(raw["abilities"])
    assert "styles" not in repr(tree) and "mastery" not in repr(tree) and not any("style" in row for row in tree["abilities"])


# -- the hero and their masteries ------------------------------------------------------------------------------------------
def _hero(points: int = 20) -> dict[str, Any]:
    tree = growth_tree.checked_tree(written(), source="world")[0]
    document = _document(tree, path=PATH, level=12, points=points, present=(("vex", "fixer"),), copper=100_000)
    document["simulation_state"]["player_state"]["skills"][SKILL].update(level=4, practiced=4)
    return document


def learn(document: dict[str, Any], ability_id: str) -> tuple[dict[str, Any], progression.Growth]:
    grown = progression.spend(document, f"ability:{ability_id}")
    return reduce(document, grown.changes)[0], grown


def _node(document: dict[str, Any], ability_id: str) -> dict[str, Any]:
    view = growth_view.growth_view(document)
    return next(row for path in view["paths"] for row in path["abilities"] if row["ability_id"] == ability_id)


def test_the_steps_of_both_styles_may_be_learned_and_one_mastery() -> None:
    """Scenario 23: the second mastery of a skill is closed, and says so."""
    document = _hero()
    assert _node(document, "never_the_same")["way"] == {
        "steps": ["Ask Again", "Long Story", "Never The Same"], "ranks": [], "level": 9, "points": 7}
    for ability_id in ("ask_again", "long_story", "never_the_same", "quicker_word", "always_an_out"):
        if ability_id == "quicker_word":
            document = learn(document, "quick_word")[0]
        document, grown = learn(document, ability_id)
        assert not grown.refused, (ability_id, grown.lines)
    left = document["simulation_state"]["player_state"]["unspent_points"]
    after, grown = learn(document, "two_ways_out")
    assert grown.refused and grown.detail["needs"] == ["closed"] and grown.changes == []
    assert grown.lines == ["Two Ways Out is closed to you. You are a master of The Long Game. Retraining would open this."]
    assert after["simulation_state"]["player_state"]["unspent_points"] == left
    assert "ability:two_ways_out" not in progression.growth_choices(document)
    node = _node(document, "two_ways_out")
    assert (node["state"], node["way"], node["mastery"]) == ("closed", None, True)
    assert node["needs"] == [{"need": "closed", "words": "You are a master of The Long Game. Retraining would open this."}]
    assert _node(document, "never_the_same")["state"] == "owned"


def test_retraining_opens_the_other_mastery_again() -> None:
    """Scenario 24: with the points given back, nothing is closed."""
    document = _hero()
    for ability_id in ("ask_again", "long_story", "never_the_same"):
        document = learn(document, ability_id)[0]
    assert _node(document, "two_ways_out")["state"] == "closed"
    document = reduce(document, services.respec(document).changes)[0]
    node = _node(document, "two_ways_out")
    assert (node["state"], "closed" in {row["need"] for row in node["needs"]}) == ("locked", False)
    document["simulation_state"]["player_state"]["skills"][SKILL].update(level=4, practiced=4)
    for ability_id in ("quick_word", "quicker_word", "always_an_out", "two_ways_out"):
        document, grown = learn(document, ability_id) if ability_id not in document["state"]["ability_state"]["unlocked"] \
            else (document, None)
        assert grown is None or not grown.refused, grown.lines
    assert _node(document, "never_the_same")["state"] == "closed"


def test_capstones_that_are_no_masteries_may_both_be_bought() -> None:
    """The shipped trees' tier-4 abilities stay ordinary ones, as many as the points pay for."""
    raw = written()
    raw["abilities"] += [step("one_top", 4, style=""), step("another_top", 4, style="", amount=4)]
    tree, found = growth_tree.checked_tree(raw, source="world")
    assert found == []
    document = _document(tree, path=PATH, level=12, points=20)
    document["simulation_state"]["player_state"]["skills"][SKILL].update(level=4, practiced=4)
    for ability_id in ("one_top", "another_top"):
        document, grown = learn(document, ability_id)
        assert not grown.refused, grown.lines


def test_the_way_counts_the_ranks_still_to_buy() -> None:
    document = _hero()
    document["simulation_state"]["player_state"]["skills"][SKILL].update(level=1, practiced=1)
    way = _node(document, "never_the_same")["way"]
    assert way["points"] == 10 and way["ranks"] == [{"skill_id": SKILL, "name": "Bluff", "rank": 4, "more": 3, "practice": 450}]
    view = growth_view.growth_view(document)
    skill = next(row for path in view["paths"] for row in path["skills"] if row["skill_id"] == SKILL)
    assert [row["name"] for row in skill["styles"]] == ["The Long Game", "The Quick Way Out"]


def test_the_way_to_a_rank_beyond_the_next_tells_the_level_and_the_practice_too() -> None:
    document = _hero()
    document["simulation_state"]["player_state"]["skills"][SKILL].update(level=1, practiced=2, xp=30)
    view = growth_view.growth_view(document)
    skill = next(row for path in view["paths"] for row in path["skills"] if row["skill_id"] == SKILL)
    ways = {row["rank"]: row["way"] for row in skill["ranks"]}
    assert ways[1] is None and ways[2] is None  # had, and the next, whose own needs say it all
    assert (ways[5]["level"], ways[5]["points"]) == (4, 4)
    assert ways[5]["ranks"] == [{"skill_id": SKILL, "name": "Bluff", "rank": 5, "more": 4, "practice": 150 + 200 + 250 - 30}]
    assert ways[3]["ranks"][0]["practice"] == 150 - 30 and ways[3]["level"] == 2
