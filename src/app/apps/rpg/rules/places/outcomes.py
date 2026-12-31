"""What an author's outcomes do to buildings (docs/rpg/design/building-and-places.md, section 12): when the facts one
waits for come to hold, its place takes the condition written, once unless the author says otherwise. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, places_book as B
from app.apps.rpg.foundation.state.changes import PlaceConditionChanged
from app.apps.rpg.rules.consequences import holds
from app.apps.rpg.rules.places.authored import outcome_key, section_of


def places_come(simulation: Mapping[str, Any], before: Mapping[str, Mapping[str, Any]],
                after: Mapping[str, Mapping[str, Any]]) -> list[PlaceConditionChanged]:
    """The outcomes whose facts came to hold since ``before``, each place's in the order they are written."""
    outcomes = _l(section_of(simulation).get("place_outcomes"))
    if not outcomes:
        return []
    from app.apps.rpg.rules.routines import clock

    part, day = _sections.place_works_of(simulation), clock(simulation) // 1440
    came = B.rows(part, B.OUTCOMES)
    stands: dict[str, Any] = {}
    changes = []
    for row in map(_d, outcomes):
        when, place, condition, key = _d(row.get("when")), _s(row.get("place")), _s(row.get("condition")), outcome_key(row)
        if not when or holds(when, before) or not holds(when, after) or row.get("once") is not False and key in came:
            continue
        now = stands.get(place) or B.condition_in(part, place)
        if now in {condition, B.GONE}:
            continue
        stands[place] = condition
        changes.append(PlaceConditionChanged(place_id=place, condition=condition, cause="author", day=day,  # type: ignore[arg-type]
                                             line=_s(row.get("line")) if condition != B.SOUND else "", outcome=key))
    return changes


__all__ = ["places_come"]
