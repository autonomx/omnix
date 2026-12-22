"""Leaving a settlement under quarantine (disease-and-medicine.md, section 7, Q-499 and Q-533): an offence of its own
(``quarantine``). Pure.

The act is the hero's at the moment they set out, at the place they leave from, and done in the open, as being out
after curfew is: whoever of the law is about notices it. Walking or riding in is no offence, nor is going by a place
under quarantine on the way to another. A place without a law has no one to break it with.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.state.changes import StateChange

KIND = "quarantine"


def broke_out(simulation: Mapping[str, Any], *, turn_key: str) -> list[StateChange]:
    """The hero leaves the quarantined settlement they stand in: the act and what it set going."""
    from app.apps.rpg.rules.crime.acts import seen_by_all
    from app.apps.rpg.rules.crime.steal import react

    act, decisions = seen_by_all(simulation, kind=KIND, victim_id="", turn_key=f"{KIND}:{turn_key}", n=0)
    if not act.law_id:
        return []
    return [act, *react(simulation, act, decisions, victim="").changes]


__all__ = ["KIND", "broke_out"]
