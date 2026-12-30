"""What has stopped the days already (docs/rpg/design/after-hollowmere-plan.md, section 2).

A standing thing, such as an illness or a debt that won't be paid, stops the days once and is then kept, so that asking
for the days again lets them pass. It stops them anew only when it has grown worse, and is let go once a look no longer
finds it. Pure.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s, whole as _int
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import DaysStopped, StateChange
from app.apps.rpg.foundation.state.changes_days import DayStop


def kept(simulation: Mapping[str, Any]) -> dict[tuple[str, str], int]:
    """What has stopped the days, by kind and id, with how grave it was."""
    rows = map(_d, _l(_d(_sections.days_of(simulation)).get("stops")))
    return {(_s(row.get("kind")), _s(row.get("id"))): _int(row.get("gravity"), 0) for row in rows}


def is_new(marks: Mapping[tuple[str, str], int], kind: str, ident: str, gravity: int = 0) -> bool:
    """Whether a thing hasn't stopped the days yet, or is graver than when it did."""
    before = marks.get((kind, ident))
    return before is None or gravity > before


def after(simulation: Mapping[str, Any], found: Iterable[tuple[str, str]],
          stopped: Iterable[tuple[str, str, int]]) -> list[StateChange]:
    """What is kept once a look ``found`` these standing things and the days ``stopped`` for some of them: those kept
    before that were found again, and the ones that stopped them now. Nothing when that is what is kept already."""
    marks, there = kept(simulation), set(found)
    now = {key: gravity for key, gravity in marks.items() if key in there}
    for kind, ident, gravity in stopped:
        now[kind, ident] = max(gravity, now.get((kind, ident), 0))
    if now == marks:
        return []
    return [DaysStopped(stops=tuple(DayStop(kind=kind, id=ident, gravity=gravity)
                                    for (kind, ident), gravity in sorted(now.items())))]


__all__ = ["after", "is_new", "kept"]
