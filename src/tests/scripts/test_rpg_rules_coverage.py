"""The rules coverage table (docs/rpg/rules-coverage.md) says what the code does: everything the code's own lists name
has one row, a row that claims a rule names a file and a test that exist, and no bundled world sells an effect no rule
keeps (edge-reactions-and-sustain.md, 5.2)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from app.apps.rpg.genesis.forge.runtime_materialization import _SUPPORTED_CONDITIONS
from app.apps.rpg.rules.player import tree
from app.apps.rpg.rules.rolls import EDGES

ROOT = Path(__file__).resolve().parents[3]
TABLE = ROOT / "docs" / "rpg" / "rules-coverage.md"
BUNDLES = ROOT / "resources" / "examples" / "rpg" / "world-bundles"
STATES = {"enforced", "partly", "narrated", "not built"}
NO_TEST_YET = 11  # rows that claim a rule and name no test; it may only fall
# Abilities of the bundled worlds that sell an effect no rule keeps, until step 4a marks such an effect Story only.
SOLD_AND_NOT_KEPT = 29


def _rows() -> dict[str, tuple[str, str, str, str]]:
    rows: dict[str, tuple[str, str, str, str]] = {}
    for line in TABLE.read_text(encoding="utf-8").splitlines():
        match = re.match(r"\| `([^`]+)` \| ([^|]+) \| ([^|]+) \| ([^|]*) \| ([^|]*) \| ([^|]*) \|$", line)
        if match:
            row_id, _, state, where, test, note = (part.strip() for part in match.groups())
            assert row_id not in rows, f"two rows for {row_id}"
            rows[row_id] = (state, where.strip("`"), test.strip("`"), note)
    return rows


def _operation(op: dict) -> str:
    """An effect's row: its operation and the parameter that decides what it does."""
    name = op.get("op") or ""
    parameter = (op.get("check") if name == "modify_next_check" else op.get("clue_tag") if name == "reveal_clue"
                 else f"{op.get('target')}.{op.get('resource')}" if name == "resource_delta" else "")
    return f"op.{name}:{parameter}" if parameter else f"op.{name}"


def _bundled() -> list[dict]:
    return [row for path in sorted(BUNDLES.rglob("progression-tree.json"))
            for row in tree.abilities(json.loads(path.read_text(encoding="utf-8"))).values()]


def _mechanics() -> set[str]:
    from typing import get_args

    from app.apps.rpg.session.turn.planning import PipelineMechanic

    return set(get_args(PipelineMechanic))


def test_everything_the_code_lists_has_one_row() -> None:
    needed = {f"mechanic.{name}" for name in _mechanics()} | {f"check.{name}" for name in tree.CHECK_KINDS}
    needed |= {f"rank.{name}" for name in tree.RANK_EFFECTS} | {f"op.{name}" for name in tree.EFFECT_OPS}
    needed |= {f"condition.{name}" for name in _SUPPORTED_CONDITIONS} | {f"edge.{name}" for name in EDGES}
    needed |= {_operation(op) for row in _bundled() for op in row.get("effect_ops") or ()}
    rows = _rows()
    assert sorted(needed - set(rows)) == []
    closed = ("mechanic.", "check.", "rank.", "condition.", "edge.")  # and nothing the code no longer has
    assert sorted(row_id for row_id in rows if row_id.startswith(closed) and row_id not in needed) == []


def test_a_row_that_claims_a_rule_names_its_file_and_its_test() -> None:
    missing = 0
    for row_id, (state, where, test, note) in _rows().items():
        assert state in STATES, row_id
        if state != "enforced":
            assert note, f"{row_id} is {state}: its note says why"
        if state not in {"enforced", "partly"}:
            continue
        assert (ROOT / "src" / "app" / "apps" / "rpg" / where).is_file(), f"{row_id}: {where}"
        if test == "none yet":
            missing += 1
            continue
        path, _, name = test.partition("::")
        source = ROOT / "src" / "tests" / ("rpg/" + path if path.startswith("playthrough/") else path)
        assert source.is_file() and f"def {name}(" in source.read_text(encoding="utf-8"), f"{row_id}: {test}"
    assert missing <= NO_TEST_YET, "a rule with no test: name one, or write it"
    assert missing == NO_TEST_YET, "fewer rows without a test: lower NO_TEST_YET"


def test_no_bundled_world_sells_an_effect_no_rule_keeps() -> None:
    rows = _rows()
    sold = [row["name"] for row in _bundled() if row.get("effect_ops")
            and all(rows[_operation(op)][0] not in {"enforced", "partly"} for op in row["effect_ops"])]
    assert len(sold) == SOLD_AND_NOT_KEPT, sold


def test_a_tree_may_sell_only_effects_a_rule_reads() -> None:
    """What an author may not write, and a world already installed plays on with."""
    ability = {"ability_id": "a", "effect_ops": [{"op": "modify_next_check", "check": "swagger", "amount": 2}]}
    sour = {"ability_id": "b", "effect_ops": [{"op": "modify_next_check", "check": "enemy_attack", "amount": 2}]}
    passive = {"ability_id": "c", "kind": "passive", "effect_ops": [{"op": "reveal_clue"}]}
    errors = tree.effect_check_errors({"abilities": [ability, sour, passive]})
    assert len(errors) == 3 and "must be one of" in errors[0] and "negative" in errors[1] and "only an active" in errors[2]
    for path in sorted(BUNDLES.rglob("progression-tree.json")):
        assert tree.validate_tree(json.loads(path.read_text(encoding="utf-8"))) == []
    assert tree.counts_on("stealth") == ("sneak", "steal") and tree.counts_on("steal") == ("steal",)
    assert tree.counts_on("enemy_mobility") == (tree.FOE_BLOW,) and tree.counts_on("swagger") == ()
