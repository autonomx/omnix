"""The intent report's parts of what was missed, its several-act lines and its prepared scenes, and the second-act gate's
two sets of 2026-12-29 (after-hollowmere-plan.md, 1b); no database, no model."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import rpg_intent_eval as intent  # noqa: E402
import rpg_intent_misses as misses  # noqa: E402
import rpg_second_act_gate as gate  # noqa: E402


def _record(*, stateful: bool = False, family: bool = True, target: bool | None = True, asked: bool = False,
            **ran: Any) -> dict[str, Any]:
    return {"prediction": {"stateful": stateful}, "correct": {"family": family, "target": target}, "asked": asked,
            "ran": [{"mechanic": "buy", "lines": [], "left": [], **ran}]}


def test_a_missed_line_is_misread_or_rightly_refused_and_never_neither() -> None:
    item = {"id": "a", "stateful": True, "input": "buy a rope", "tags": []}
    assert misses.fate({**item, "stateful": False}, _record()) == ""
    assert misses.fate(item, _record(stateful=True, family=False)) == "changed"
    assert misses.fate(item, _record(lines=["You can't afford it."])) == "refused"
    assert misses.fate(item, _record()) == "misread"  # a rule that says nothing told the player nothing
    assert misses.fate(item, _record(family=False, lines=["Sold."])) == "misread"
    assert misses.fate(item, _record(target=False, lines=["Sold."])) == "misread"
    assert misses.fate(item, _record(mechanic="clarify", lines=["Which?"])) == "asked"
    assert misses.fate(item, _record(asked=True, lines=["Go on?"])) == "asked"


def test_a_question_counts_as_misread_and_the_shares_are_of_the_lines_that_should_change_the_game() -> None:
    items = [{"id": str(at), "stateful": at < 4, "input": "x", "tags": []} for at in range(6)]
    records = dict(zip("012345", [_record(stateful=True), _record(asked=True), _record(lines=["No."], refused=True), _record(),
                                  _record(), _record()]))
    found = misses.parted(items, records)
    assert (found["misread_rate"]["successes"], found["misread_rate"]["n"]) == (2, 4)
    assert found["read_and_refused_rate"]["successes"] == 1 and found["missed_by_a_question"] == 1
    assert misses.refusals(items, records) == {"2": {"input": "x", "refused": "buy: No."}}
    records["3"]["ran"] = [{"mechanic": "buy"}]  # a record of before: what the rule told was not kept
    assert misses.parted(items, records) == {}


def test_a_line_of_several_acts_is_counted_in_acts_and_in_its_order() -> None:
    line = {"id": "a", "stateful": True, "input": "I buy a rope, eat a ration and then go to the mill.", "tags": ["multi_step"]}
    assert misses.later_acts(line["input"]) == ["eat a ration", "go to the mill"]

    def count(*left: str) -> tuple[int, int]:
        found = misses.several_acts([line], {"a": _record(stateful=True, left=list(left))})
        return found["acts"]["successes"], found["whole_lines"]

    assert count("eat a ration", "go to the mill") == (3, 1)
    assert count("eat a ration") == (2, 0)
    assert count("go to the mill") == (1, 0)  # the one before it was dropped
    assert misses.several_acts([{**line, "tags": []}], {}) == {}


def test_one_carried_thing_is_known_by_its_kind_and_a_skill_by_what_it_counts_as() -> None:
    catalog = intent.Catalog({"entities": {
        "item:torch": {"kind": "item", "names": ["torch"], "alias_ids": []},
        "skill:persuasion": {"kind": "skill", "names": ["persuasion"], "counts_as": ["skill:negotiation"]},
        "skill:intimidation": {"kind": "skill", "names": ["intimidation"], "counts_as": ["skill:negotiation"]},
        "skill:stealth": {"kind": "skill", "names": ["stealth"]}}, "scenes": {}})
    assert catalog.resolve("item:torch@1~9f8df1032b83") == "item:torch"
    read = catalog.resolve("skill:negotiation")
    assert catalog.same_target(read, "skill:persuasion") and catalog.same_target(read, "skill:intimidation")
    assert not catalog.same_target(read, "skill:stealth")


def test_the_scenes_heros_are_tired_and_a_place_has_its_old_name_too() -> None:
    session = {"simulation_state": {"survival": {"hunger": 3}, "world_model": {"locations": {"loc:road": {"name": "North Road"}}}}}
    intent.set_up_world(session, {"fatigue": 45, "also_called": {"loc:road": ["the Old Road"]}})
    assert session["simulation_state"]["survival"] == {"hunger": 3, "fatigue": 45}
    assert session["simulation_state"]["world_model"]["locations"]["loc:road"]["aliases"] == ["the Old Road"]
    with pytest.raises(SystemExit):
        intent.set_up_world(session, {"also_called": {"loc:mill": ["the mill"]}})


def test_an_answer_of_the_engines_own_is_counted_beside_the_kind_and_never_an_act() -> None:
    ask = {"action_family": "ask"}
    assert intent.answered_right(ask, _record(family=False, mechanic="status"))
    assert not intent.answered_right(ask, _record(family=False, target=False, mechanic="look"))
    assert not intent.answered_right(ask, _record(family=False, stateful=True, mechanic="check", reason="recall_lore"))
    assert not intent.answered_right({"action_family": "buy"}, _record(family=False, mechanic="status"))


@pytest.mark.parametrize("name", sorted(gate.FROZEN))
def test_the_second_act_sets_are_frozen(name: str) -> None:
    raw = (ROOT / f"resources/benchmarks/rpg/second_act_set/{name}.jsonl").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest() == gate.FROZEN[name]
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    assert len({row["id"] for row in rows}) == len(rows)
    if name == "answers":
        assert all(row["answers"] is None or 0 <= row["answers"] < len(row["asked"]["choices"]) for row in rows)
        assert sum(row["answers"] is None for row in rows) >= 10  # lines that only look like an answer
        assert any(row["asked"]["turns_ago"] > 1 and row["answers"] is not None for row in rows)


def test_three_acts_are_found_in_the_lines_order() -> None:
    item = {"acts": ["buy", "eat", "mill"]}
    eat, mill = {"said": "eat it"}, {"said": "go", "action": {"target_id": "loc:mill"}}
    assert gate.acts_found(item, {"mechanic": "trade", "left": [eat, mill]}) == 3
    assert gate.acts_found(item, {"mechanic": "trade", "left": [mill, eat]}) == 1
    assert gate.acts_found(item, {"mechanic": "clarify", "left": []}) == 0
