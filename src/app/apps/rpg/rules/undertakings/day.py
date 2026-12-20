"""What the world's people are up to, day by day (docs/rpg/design/undertakings.md, sections 4, 11 and 14). Pure.

The scheduler (``session/turn/world_tick.py``) calls these on its working copy, folding each before the next:

- ``wake``, at each piece's end: the settlement the hero is in becomes active, for good. No past is made up for it,
  so its first undertaking can begin the next day at the earliest;
- in the day's turn-over, after the economy's day: ``troubles_day`` (time settles some, ordinary life gives one),
  ``raise_day`` (sums raised), ``settle_day`` (what has everything opens, what failed ends), the stalls' look
  (``rules/economy/ventures.look``) and ``choose_day``;
- in each piece, after the law's tick: ``steps_due``, each step at its own last minute.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import SettlementWoke, StateChange
from app.apps.rpg.rules.undertakings import choose as C
from app.apps.rpg.rules.undertakings import steps as S
from app.apps.rpg.rules.undertakings import troubles as T


def wake(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The hero's settlement, if it isn't active yet."""
    here = C.hero_settlement(simulation)
    if not here or here in C.active(simulation):
        return []
    return [SettlementWoke(settlement=here, day=day)]


def troubles_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The troubles time settles today, then ordinary life's, a settlement at a time."""
    from app.apps.rpg.rules.settings import undertakings as setting
    from app.apps.rpg.rules.undertakings.people import never_picked, residents

    out = T.lapses(simulation, day)
    if setting(simulation) == "off":
        return out
    people = residents(simulation)
    fit = set().union(*people.values()) - never_picked(simulation, lawless=False) if people else set()
    for settlement in C.active(simulation):
        out += T.ordinary(simulation, day, settlement, list(people.get(settlement) or ()), fit=fit)
    return out


def raise_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    out: list[StateChange] = []
    for row in S.live(simulation).values():
        module = C.KINDS.get(_s(row.get("kind")))
        if module is not None and not row.get("end"):
            out += module.raised(simulation, row, day)
    return out


def settle_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    out: list[StateChange] = []
    for row in S.live(simulation).values():
        module = C.KINDS.get(_s(row.get("kind")))
        if module is not None and not row.get("end"):
            out += module.settled(simulation, row, day)
    return out


def choose_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    from app.apps.rpg.rules.undertakings.people import residents

    return C.choose(simulation, day, residents(simulation))


def steps_due(simulation: Mapping[str, Any], *, before: int, after: int) -> list[StateChange]:
    """Each hourly step whose last minute falls in the piece, at that minute."""
    out: list[StateChange] = []
    for undertaking_id, step in S.due(simulation, before, after):
        out += S.take(simulation, undertaking_id, _d(step), since=before)
    return out


__all__ = ["choose_day", "raise_day", "settle_day", "steps_due", "troubles_day", "wake"]
