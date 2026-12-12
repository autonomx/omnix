"""The curfew (politics.md, section 8): a law's crackdown sets one over its places, and being out of doors there at
night is an offence of its own (``curfew``), once a night. Pure.

The night runs from 22:00 to 05:00 and belongs to the day it began. The act is the hero's at the moment the world is
looked at (a segment's end, section 10), done in the open: whoever of the law is about notices it, as any act seen
by all. Indoors (a building, a site's rooms) is no offence, nor a place without a law.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import law_book as _law_book
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.crime import law as L

NIGHT_FROM, NIGHT_UNTIL = 22 * 60, 5 * 60  # minutes of the day
MINUTES_PER_DAY = 24 * 60


def night_of(minute: int) -> int | None:
    """The day whose night ``minute`` falls in, or None by day."""
    of_day = minute % MINUTES_PER_DAY
    if of_day >= NIGHT_FROM:
        return minute // MINUTES_PER_DAY
    if of_day < NIGHT_UNTIL:
        return minute // MINUTES_PER_DAY - 1
    return None


def out_after_curfew(simulation: Mapping[str, Any], *, minute: int) -> list[StateChange]:
    """The hero out of doors at ``minute`` where a curfew holds: the act and what it set going, once a night."""
    from app.apps.rpg.rules import routines, ways
    from app.apps.rpg.rules.crime.acts import seen_by_all
    from app.apps.rpg.rules.crime.steal import react
    from app.apps.rpg.rules.politics.effective import curfew_at

    night = night_of(minute)
    here = routines.hero_location(simulation)
    if night is None or night < 0 or not here or not curfew_at(simulation, here):
        return []
    if ways.indoors(_d(_sections.world_model_of(simulation)), here):
        return []
    act_id = f"act:curfew:{night}:0"
    if act_id in _d(L.state(simulation).get(_law_book.ACTS)):
        return []
    act, decisions = seen_by_all(simulation, kind="curfew", victim_id="", turn_key=f"curfew:{night}", n=0)
    if not act.law_id:
        return []
    return [act, *react(simulation, act, decisions, victim="").changes]


__all__ = ["NIGHT_FROM", "NIGHT_UNTIL", "night_of", "out_after_curfew"]
