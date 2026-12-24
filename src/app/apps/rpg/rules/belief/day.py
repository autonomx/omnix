"""Belief's tick (belief-and-culture.md, sections 6, 6.2, 10.1 and 15): run inside the world tick's segment loop,
after the law's step, and at each midnight beside politics' close (``session/turn/world_tick.py``).

``segment`` ends what time alone ends: a sanctuary whose ``until`` is at or before the segment's end, a penance whose
30 days have run (with its pilgrimage, one transition), a pilgrimage past its deadline. A deadline is a day: it
passes when a segment ends after that day is over, so arriving on the last day counts. ``prune`` keeps the belief
section bounded: the hero's creed history to the entries some child's coming of age reads, the sanctuary cooldowns
run out, ``broken_today`` to today and yesterday.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    BeliefPruned, PenanceLapsed, PilgrimageEnded, SanctuaryLeft, StateChange,
)

from . import state as S

MINUTES_PER_DAY = 1440


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def segment(simulation: Mapping[str, Any], *, before: int, after: int) -> tuple[list[StateChange], list[str]]:
    """What the segment from ``before`` to ``after`` ends by time alone, and the lines the hero is told: among them,
    a new day's name where the hero stands, when a creed or a festival keeps it (section 8; the narrator is told)."""
    made: list[StateChange] = []
    lines: list[str] = []
    if after // MINUTES_PER_DAY > before // MINUTES_PER_DAY:
        from app.apps.rpg.rules.routines import hero_location

        from .days import day_named

        kept = day_named(simulation, hero_location(simulation), after // MINUTES_PER_DAY)
        if kept:
            from app.apps.rpg.rules.contests import morning

            lines.append(f"Today is {' and '.join(kept)} here.{morning(simulation, after // MINUTES_PER_DAY)}")
    held = S.sanctuary(simulation)
    until = _int(held.get("until"))
    if held and until is not None and until <= after:
        made.append(SanctuaryLeft(place=_s(held.get("place")), why="expired", minute=until))
        lines.append("Your days of sanctuary are over.")
    day_over = after // MINUTES_PER_DAY  # the days before this one are over once the segment ends after them
    penance, pilgrimage = S.penance(simulation), S.pilgrimage(simulation)
    ends_pilgrimage = False
    deadline = _int(penance.get("deadline"))
    if penance and deadline is not None and day_over > deadline:
        made.append(PenanceLapsed(creed=_s(penance.get("creed")), why="expired", day=deadline))
        lines.append("The penance you accepted has lapsed undone.")
        ends_pilgrimage = bool(pilgrimage) and pilgrimage.get("penance") is True
    deadline = _int(pilgrimage.get("deadline"))
    if pilgrimage and (ends_pilgrimage or (deadline is not None and day_over > deadline)):
        made.append(PilgrimageEnded(creed=_s(pilgrimage.get("creed")), how="lapsed",
                                    day=deadline if deadline is not None else day_over))
        lines.append("Your pilgrimage has lapsed.")
    return made, lines


def _coming_of_age_days(simulation: Mapping[str, Any]) -> list[float]:
    """The coming-of-age days the hero's creed history must still answer for: each child of the hero, living or
    dead, who comes of age (``NEVER`` for a grown child made at creation: the wizard-dated first entry answers for it,
    section 15). A child who never comes of age needs no entry."""
    from .creeds import coming_of_age

    days: list[float] = []
    for tie in K.ties_of(simulation, K.HERO, include_ended=True):
        tie = _d(tie)
        if _s(tie.get("kind")) == "parent" and _s(tie.get("a")) == K.HERO and _s(tie.get("b")):
            day = coming_of_age(simulation, _s(tie.get("b")))
            if day is not None:
                days.append(day)
    return days


def prune(simulation: Mapping[str, Any], *, day: int) -> list[StateChange]:
    """The midnight's pruning as one change (none when nothing is to go), on the morning of ``day``."""
    past = S.history(simulation)
    wanted = _coming_of_age_days(simulation)
    kept = [row for row in past if any(S.covers(row, when) for when in wanted)]
    now = day * MINUTES_PER_DAY
    ended = sorted(place for place, until in S.cooldowns(simulation).items() if until <= now)
    dropped = sorted(key for key in _d(S.section(simulation).get("broken_today"))
                     if not key.lstrip("-").isdigit() or int(key) < day - 1)
    if kept == past and not ended and not dropped:
        return []
    return [BeliefPruned(past_kept=kept if kept != past else None, cooldowns_ended=ended, days_dropped=dropped)]


__all__ = ["prune", "segment"]
