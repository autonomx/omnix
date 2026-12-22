"""What illness does to a turn itself: where a wait or a journey stops for it, and the last word of the turn on it
(disease-and-medicine.md, section 3)."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import MINUTES_PER_TICK, Resolution
from app.apps.rpg.session.turn.world_tick import clock_minute

DAY_MINUTES = 1440


def stops_at(session: Mapping[str, Any], planned: PlannedAction, resolution: Resolution, grave_from: Any) -> int | None:
    """The first whole tick at or after ``grave_from`` when a wait or a journey still has less than a day's warning
    left after it (disease-and-medicine.md, section 3, Q-747): where the act is to stop. A journey's own end is its
    road's: what is met on arrival takes its time after it."""
    from app.apps.rpg.rules.health.course import WARNED_BEFORE

    if not isinstance(grave_from, int) or planned.mechanic not in {"wait", "travel"} or planned.stop_at is not None:
        return None
    start = clock_minute(session)
    took = resolution.stepped if planned.mechanic == "travel" else resolution.minutes
    if grave_from + DAY_MINUTES - WARNED_BEFORE >= start + took:
        return None
    return start + max(1, -(-(grave_from - start) // MINUTES_PER_TICK)) * MINUTES_PER_TICK


def health_told(document: dict[str, Any]) -> tuple[dict[str, Any], list[StateChange], list[str]]:
    """The turn's last step for the hero's and the companions' health: a grave stage told of, and stored as told."""
    from app.apps.rpg.rules.health.day import tell

    changes, lines = tell(_d(_sections.simulation_state_of(document)))
    if changes:
        document, _ = reduce(document, changes, owned=True)
    return document, changes, lines
