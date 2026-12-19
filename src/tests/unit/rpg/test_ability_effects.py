"""Each effect an ability can carry, used twice on the same seeds, with it and without it (docs/rpg/rules-coverage.md;
edge-reactions-and-sustain.md, 5.2): the number its row names moves, and a row that is not built moves none."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat.fight import fight
from tests.unit.rpg.test_fight import _document


def _ability(*ops: dict[str, Any]) -> dict[str, Any]:
    return {"ability_id": "a:one", "name": "One", "effect_ops": list(ops)}


def _used(*ops: dict[str, Any], rat_weakness: bool = False) -> dict[str, Any]:
    """What one use did: in a fight with a troll that has not been hurt, and out of one."""
    document = _document(hp=30)
    simulation = document["simulation_state"]
    if rat_weakness:
        simulation["campaign_mechanics"]["creatures"]["creature:troll"] = {
            **simulation["campaign_mechanics"]["creatures"]["creature:troll"],
            "vulnerabilities": [{"trigger_tag": "fire", "condition": "stunned"}]}
    started = fight(simulation, action="attack", target_ref="troll", turn_key="0")
    assert started is not None
    document, _ = reduce(document, started.changes)
    effect = ability_use.in_fight(_ability(*ops))
    turn = fight(document["simulation_state"], action="ability", target_ref="troll", turn_key="1", ability=effect,
                 ability_name="One")
    assert turn is not None
    foe = turn.report["combat_state"]["participants"]["enemy:troll:1"] if "enemy:troll:1" in turn.report[
        "combat_state"]["participants"] else next(row for key, row in turn.report["combat_state"]["participants"].items()
                                                  if row["side"] == "enemy")
    attack = next((die for die in turn.report["rolls"] if die["label"].startswith("Attack")), {})
    quiet = _document(hp=30)
    out = ability_use.out_of_fight(quiet, _ability(*ops))
    restored = {change.reason: change for change in out.changes if change.type == "resources_changed"}
    return {
        "struck": bool(attack), "to_hit": attack.get("bonus"), "harder": effect.damage_bonus,
        "healed": turn.report.get("healed", 0), "hindered": int((foe.get("hindered") or {}).get("accuracy") or 0),
        "told": any("weakness is" in line for line in turn.lines),
        "stamina": sum(change.stamina for change in restored.values()),
    }


BLOW = {"op": "resource_delta", "target": "target", "resource": "hp", "amount": -10}


@pytest.mark.parametrize(("without", "effect", "moved"), [
    ((), BLOW, {"struck": True, "harder": 3}),
    ((), {"op": "resource_delta", "target": "self", "resource": "hp", "amount": 12}, {"healed": 12}),
    ((), {"op": "resource_delta", "target": "self", "resource": "stamina", "amount": 12}, {"stamina": 12}),
    ((), {"op": "modify_next_check", "check": "enemy_attack", "amount": -2, "duration_turns": 3}, {"hindered": 2}),
    ((BLOW,), {"op": "modify_next_check", "check": "melee_attack", "amount": 2}, {"to_hit": 2}),
    ((BLOW,), {"op": "modify_next_check", "check": "attack", "amount": 2}, {"to_hit": 2}),
    ((), {"op": "reveal_clue", "clue_tag": "weakness"}, {"told": True}),
])
def test_each_effect_moves_the_number_its_row_says(without, effect, moved) -> None:
    before, after = _used(*without, rat_weakness=True), _used(*without, effect, rat_weakness=True)
    changed = {key: (before[key], after[key]) for key in after if before[key] != after[key]}
    assert set(moved) <= set(changed), changed
    for key, amount in moved.items():
        if isinstance(amount, bool):
            assert after[key] is amount
        else:
            assert (after[key] or 0) - (before[key] or 0) == amount
    assert set(changed) <= {*moved, "to_hit"}  # a blow has a bonus where there was none


@pytest.mark.parametrize("effect", [
    {"op": "reveal_clue", "clue_tag": "hidden_route"}, {"op": "modify_relationship", "amount": 3},
    {"op": "unlock_scene_affordance"}, {"op": "apply_status", "status": "stunned"}, {"op": "create_hazard"},
])
def test_an_effect_no_rule_keeps_moves_no_number(effect) -> None:
    assert _used(effect) == _used()
