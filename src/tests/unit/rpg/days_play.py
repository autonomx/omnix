"""Days let pass in a test: the line read as such, resolved and lived as a turn is (after-hollowmere-plan.md, section 2)."""
from __future__ import annotations

from typing import Any
from unittest import mock

from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.session.turn import TurnRequest, local_map, plan_action, run_planned_turn, tactical
from app.apps.rpg.session.turn.resolution import resolve_turn

from tests.unit.rpg.test_needs_over_time import RATION, SKINS, _campaign

DAY = 24 * 60
TOWN, WOOD, DUNES = "loc:ash", "loc:wood", "loc:dunes"
MIRA = "npc:mira"


def stay(*, days_food: int = 60, **given: Any) -> dict[str, Any]:
    """A campaign to let days pass in: a town somebody lives in, food for ``days_food`` days, and eight in the morning."""
    items = given.pop("items", (*(({**RATION, "qty": days_food},) if days_food else ()), SKINS))
    document = _campaign(items=items, **given)
    document["simulation_state"]["world_model"]["npcs"][MIRA] = {"name": "Mira", "role": "carter", "location_id": TOWN}
    document["simulation_state"]["environment"]["absolute_minutes"] = 8 * 60
    return document


def asked(document: dict[str, Any], *, agreed: bool = False, **slots: Any) -> Any:
    """What the game answers before any time passes: (the plan, the reading, the resolution)."""
    reading = IntentCandidate(family="wait", confidence=1.0, reason="model_reading", slots=ReadingSlots(**slots))
    planned = plan_action(reading)
    assert planned.mechanic == "days_pass"
    if agreed:
        planned = planned.model_copy(update={"confirmed": True})
    return planned, reading, resolve_turn(planned, document, "I let the days pass")


def let_pass(document: dict[str, Any], *, agreed: bool = False, **slots: Any) -> dict[str, Any]:
    """The turn's result for days let pass in ``document``."""
    planned, reading, resolution = asked(document, agreed=agreed, **slots)
    with mock.patch.object(tactical, "map_for_turn", side_effect=KeyError), \
            mock.patch.object(local_map, "_drawn_arrival", return_value=("", None, None)), \
            mock.patch.object(local_map, "_new_instance", return_value=None):  # the maps are read from the database
        return run_planned_turn(
            document, request=TurnRequest(kind="player_text", session_id="s:days", text="I let the days pass"),
            planned=planned, reading=reading, resolution=resolution)


def minute(document: dict[str, Any]) -> int:
    return int(document["simulation_state"]["environment"]["absolute_minutes"])


def types(result: dict[str, Any]) -> list[str]:
    return [change["type"] for change in result["turn_pipeline"]["changes"]]


def labels(resolution: Any) -> list[str]:
    return [card.label for card in resolution.choices]
