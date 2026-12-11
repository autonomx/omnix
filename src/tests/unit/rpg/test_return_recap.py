"""Q-151: a return after time away into a conversation under way tells the moment it interrupts."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.session.turn.run import _still_waiting


def _campaign(*, last: str = "npc_interpretive_dialogue", present: tuple[str, ...] = ("npc_keeper",),
              activity: str = "mending nets") -> dict[str, Any]:
    step = {"from_hour": 0, "to_hour": 24, "location_id": "loc_hall", **({"activity": activity} if activity else {})}
    return {
        "simulation_state": {
            "player_state": {"location_id": "loc_hall"},
            "present_npc_state": {"location_id": "loc_hall", "present_npc_ids": list(present)},
            "environment": {"absolute_minutes": 600},
            "world_model": {"locations": {"loc_hall": {"name": "The Hall"}},
                            "npcs": {"npc_keeper": {"name": "The Keeper", "location_id": "loc_hall"}},
                            "routines": [{"npc_id": "npc_keeper", "schedule": [step]}]},
        },
        "runtime_state": {"last_interaction": {"action_type": last},
                          "dialogue_focus": {"target_id": "npc_keeper", "target_name": "The Keeper", "tick": 3}},
    }


def test_a_return_into_a_conversation_tells_the_person_still_waiting() -> None:
    campaign = _campaign()
    assert _still_waiting(campaign, campaign) == "The Keeper has gone back to mending nets, still waiting on your answer."
    idle = _campaign(activity="")
    assert _still_waiting(idle, idle) == "The Keeper is still here, waiting on your answer."


def test_no_waiting_line_after_another_turn_or_when_they_left() -> None:
    looked = _campaign(last="observe")
    assert _still_waiting(looked, looked) == ""
    returned = _campaign(last="world_tick")  # the hero came back once already: the earlier recap stands
    assert _still_waiting(returned, returned) == ""
    gone = _campaign(present=())  # their leaving is told by the comings and goings
    assert _still_waiting(_campaign(), gone) == ""
