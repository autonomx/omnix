"""World Forge drafts perks and styles (docs/rpg/design/perks-and-styles.md, 9; scenarios 24 and 29): what the model is
told of them, and what becomes of a tree whose styles it can't get right."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from app.apps.rpg.genesis.worlds.progression_authoring import REPAIRS, draft_tree, vocabulary
from app.apps.rpg.rules import perks
from app.apps.rpg.rules.player import styles, tree as growth_tree

from .test_styles import PATH, SKILL, patient, ready, step, written

BUNDLES = Path(__file__).resolve().parents[4] / "resources" / "examples" / "rpg" / "world-bundles"


def _priced(raw: dict[str, Any]) -> dict[str, Any]:
    """The tree as a model must answer it: every ability that harms names its points."""
    for row in raw["abilities"]:
        if any(op.get("op") == "resource_delta" and op.get("amount", 0) < 0 for op in row.get("effect_ops") or []):
            row.setdefault("points", 4)
    return raw


def _draft(raw: dict[str, Any]) -> tuple[dict[str, Any], list[list[dict[str, str]]]]:
    asked: list[list[dict[str, str]]] = []

    def drafter(conversation: list[dict[str, str]]) -> dict[str, Any]:
        asked.append(list(conversation))
        return copy.deepcopy(raw)

    return draft_tree({}, drafter=drafter), asked


def test_the_model_is_told_every_effect_and_the_skills_it_works_on() -> None:
    told = vocabulary()["perks"]
    assert set(told) == set(perks.KEEPS)
    assert told["answer"]["works_on"] == "a weapon skill whose weapons strike by hand"
    assert told["second_chance"]["works_on"] == "a check skill, not one that covers only medicine"
    assert "stronger_at_tier_4" in told["press_on"] and "stronger_at_tier_4" not in told["quick_work"]


def test_a_good_tree_with_styles_and_fourteen_abilities_on_a_path_is_taken_at_once() -> None:
    raw = _priced(written())
    many = sum(1 for row in raw["abilities"] if row["path_id"] == PATH)
    raw["abilities"] += [step(f"another_{index}", 2, style="") for index in range(14 - many)]
    drafted, asked = _draft(raw)
    assert drafted["errors"] == [] and drafted["repairs"] == 0 and len(asked) == 1
    assert len(styles.of_skill(drafted["tree"], SKILL)) == 2


def test_a_tree_that_fails_only_by_its_styles_keeps_everything_else() -> None:
    line = patient()
    line[-1].pop("mastery")  # a line that ends in none
    raw = _priced(written(*line, *ready()))
    drafted, asked = _draft(raw)
    assert len(asked) == 1 + REPAIRS and "mastery: true" in asked[1][-1]["content"]
    assert drafted["errors"] == [] and growth_tree.validate_tree(drafted["tree"]) == []
    left = drafted["tree"]
    assert len(left["abilities"]) == len(raw["abilities"])
    assert not any("styles" in row for row in left["skills"])
    assert not any("style" in row or "mastery" in row for row in left["abilities"])
    assert sum(1 for row in left["abilities"] if row.get("keeps")) == 4  # the perks stay, and their stronger forms


def test_a_tree_wrong_in_something_else_too_keeps_its_findings_and_its_styles() -> None:
    line = patient()
    line[-1].pop("mastery")
    raw = _priced(written(*line, *ready()))
    raw["paths"] = raw["paths"][:2]
    drafted, _ = _draft(raw)
    assert any("3 to 4 paths" in finding for finding in drafted["errors"])
    assert any("mastery: true" in finding for finding in drafted["errors"])


def test_a_tree_with_all_four_pairs_of_the_note_is_taken_and_stands_without_its_styles() -> None:
    raw = json.loads((BUNDLES / "aurelia-echoes-beyond-the-gate" / "progression-tree.json").read_text(encoding="utf-8"))
    drafted, _ = _draft(raw)
    strong = {row["keeps"] for row in drafted["tree"]["abilities"] if row.get("mastery")}
    assert drafted["errors"] == [] and strong == {"answer", "step_between", "try_again", "second_chance"}
    last = next(row for row in raw["abilities"] if row.get("mastery"))
    last.pop("mastery")
    drafted, _ = _draft(raw)
    assert drafted["errors"] == [] and not any("style" in row or "mastery" in row for row in drafted["tree"]["abilities"])
    assert {row["keeps"] for row in drafted["tree"]["abilities"] if row.get("stronger")} == strong
