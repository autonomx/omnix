"""A meal the line asks for and isn't served, before anything is bought: one served at a counter and wanted for the
road, and one the hero has eaten already (improvements-after-vesper-9.md, 1)."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.economy.eaten_again import eaten_already
from app.apps.rpg.rules.economy.trade import eaten_here
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolved import refuse, Resolution
from app.apps.rpg.session.turn.suggestions import card


def not_served(session: Mapping[str, Any], planned: PlannedAction, slots: ReadingSlots, text: str) -> Resolution | None:
    """Why the purchase isn't made, or ``None``. What takes no time is only asked about."""
    simulation = _d(_sections.simulation_state_of(session))
    if planned.reason == "sell":
        return None
    if said := eaten_here(simulation, planned.target_id, text):
        return refuse(session, [said])
    if slots.topics or (slots.quantity or 1) > 1 or slots.swap:  # for somebody else, several, or for something given
        return None
    said, meal = eaten_already(simulation, planned.target_id, planned.second_target_id, text)
    if not said:
        return None
    again = card(f"Buy another {meal}", f"I buy another {meal}.", "buy", planned.target_id,
                 second_target_id=planned.second_target_id)
    return refuse(session, [said], choices=(again,))


__all__ = ["not_served"]
