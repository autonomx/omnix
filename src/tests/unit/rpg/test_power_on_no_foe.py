"""A power that harms, used on somebody who is no foe (docs/rpg/improvements-after-hollowmere.md): asked about before it opens a fight."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.session.turn.acts.powers import use_ability
from app.apps.rpg.session.turn.planning import PlannedAction
from tests.unit.rpg.test_gear import _aurelia

SONG = {"ability_id": "song", "name": "Rib-Song", "kind": "active", "purpose": "damage", "harm": "spirit", "cooldown_turns": 0,
        "effect_ops": [{"op": "resource_delta", "target": "target", "resource": "hp", "amount": -14}]}
WHO = "npc:maren"


def _campaign() -> dict[str, Any]:
    document = _aurelia()
    document["state"].update(ability_tree={"abilities": [SONG]}, ability_state={"unlocked": ["song"]})
    simulation = document["simulation_state"]
    simulation["world_model"].setdefault("npcs", {})[WHO] = {"npc_id": WHO, "name": "Maren Tidewake"}
    simulation["present_npc_state"] = {"present_npc_ids": [WHO]}
    return document


def _used(document: dict[str, Any], text: str, **more: Any) -> Any:
    planned = PlannedAction(mechanic="ability", target_id="song", second_target_id=WHO, ticks=0, **more)
    return use_ability(planned, document, document["simulation_state"], text)


def test_a_power_that_harms_is_asked_about_before_it_is_used_on_somebody_who_is_no_foe() -> None:
    """"I use Rib-Song to steady Maren" struck a quest's giver and opened a fight with her."""
    document = _campaign()
    asked = _used(document, "I use Rib-Song to steady Maren.")
    assert asked.refused and asked.lines == [
        "Rib-Song does its target harm: used on Maren Tidewake, it would start a fight."]
    [go_on] = asked.choices
    assert go_on.label == "Use it anyway" and go_on.action["catching"] == [WHO]
    sent = _used(document, go_on.command, catching=(WHO,))
    assert not sent.refused and any("The fight begins" in line for line in sent.lines), sent.lines


def test_a_line_that_says_harm_is_meant_is_not_asked_about() -> None:
    struck = _used(_campaign(), "I attack Maren with Rib-Song.")
    assert not struck.refused, struck.lines
