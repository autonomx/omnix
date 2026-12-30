"""Reductions of days let pass: the ``days`` part (docs/rpg/design/after-hollowmere-plan.md, section 2)."""
from __future__ import annotations

from .changes import DayPassed, DaysStopped
from .reduce_table import writes
from .reduce_writer import _Writer

_DAYS = ("simulation_state", "days")


@writes(DayPassed, DaysStopped)
def _days(writer: _Writer, change: DayPassed | DaysStopped) -> None:
    held = dict(writer.get(_DAYS) or {})
    if isinstance(change, DayPassed):
        held["last"] = change.day
    elif change.stops:
        held["stops"] = [stop.model_dump(mode="json") for stop in change.stops]
    else:
        held.pop("stops", None)
    writer.set(_DAYS, held)
