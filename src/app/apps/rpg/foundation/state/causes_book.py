"""What brought a change in somebody's life (docs/rpg/design/life-stories.md, section 4, *Turning points*). Pure.

A trouble settled, a new home and new work can say what brought them: a plan, a loan, a gift, a meeting, the road or
the hero's making peace, by its ``kind`` and ``id``. The rule that asked for the change says so here, in one place for
each way they come about. One that already names its cause keeps it, and a trouble that only lapsed has none. **A
change with no cause stands by itself:** it can be told, and nobody has the credit or the blame.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict
from app.apps.rpg.foundation.state.changes import (
    HomeMoved,
    StateChange,
    TroubleSettled,
    WorkChanged,
)

PLAN, LOAN, GIFT, MEETING, ROAD, PEACE = "plan", "loan", "gift", "meeting", "road", "peace"
TROUBLE = "trouble"  # an earlier trouble that ended (``undertakings/leaves``), when no plan ended it


def stamped(changes: Iterable[StateChange], kind: str, cause_id: str) -> list[StateChange]:
    """``changes`` with ``kind`` and ``cause_id`` on those that can say why and don't yet."""
    if not cause_id:
        return list(changes)
    return [change.model_copy(update={"cause": {"kind": kind, "id": cause_id}})
            if isinstance(change, (TroubleSettled, HomeMoved, WorkChanged)) and not change.cause
            and getattr(change, "how", "") != "lapsed" else change for change in changes]


def brought(trouble: Mapping[str, Any]) -> bool:
    """Whether the road is what is behind a trouble."""
    return safe_dict(trouble.get("cause")).get("from") == ROAD


__all__ = ["GIFT", "LOAN", "MEETING", "PEACE", "PLAN", "ROAD", "TROUBLE", "brought", "stamped"]
