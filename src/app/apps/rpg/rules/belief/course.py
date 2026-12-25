"""What happens without an act (belief-and-culture.md, sections 6, 6.2 and 10.1): a consequence rule run between
people's memory's ``witnessed`` and judging, reading the turn's whole changes (the act's, the lived minutes' and the
tick's, ``DayBegan`` among them); and the fast's reading survival consults.

- A pilgrimage ends on arrival: the turn whose committed location is its destination, on or before its deadline
  (``RiteObserved`` and ``PilgrimageEnded``; a penance's with ``PenanceDone`` and ``Forgiven``; the rite's effect).
- A fast is settled both ways: the hero's chosen eating (survival's ``by`` mark ``act`` or ``counter``, at the turn's
  start minute) inside the fast's day breaks it; a ``DayBegan`` for the midnight that ends the day, with no chosen
  eating inside it, completes it. Pack meals never break it (survival gives none inside the day).
- Sanctuary ends when the hero leaves its place, or forfeit by the hero's violence there.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    ActCommitted, DayBegan, Forgiven, NeedsChanged, PenanceDone, PenanceLapsed, PilgrimageEnded, RiteObserved,
    SanctuaryLeft, StateChange,
)

from app.apps.rpg.foundation.state import belief_record as S
from . import world as W

MINUTES_PER_DAY = 1440
CHOSEN = frozenset({"act", "counter"})  # how the hero ate by their own choice (survival's ``by`` mark)
VIOLENT = frozenset({"assault", "killing"})


def fast_day(simulation: Mapping[str, Any]) -> int | None:
    """The day a fast set as a penance is kept (from the midnight after its setting to the one after), else None."""
    penance = S.penance(simulation)
    day = penance.get("fast_day")
    return day if _s(penance.get("kind")) == "fast" and isinstance(day, int) and not isinstance(day, bool) else None


def fasting(simulation: Mapping[str, Any], now: int) -> bool:
    """Whether the minute ``now`` falls inside the fast's day: survival skips the hero's hunger there (section 6.2)."""
    day = fast_day(simulation)
    return day is not None and now // MINUTES_PER_DAY == day


def done_penance(penance: Mapping[str, Any], day: int) -> list[StateChange]:
    """A penance done: ``PenanceDone``, then ``Forgiven`` through the confession's minute."""
    creed_id = _s(penance.get("creed"))
    through = penance.get("through")
    through = through if isinstance(through, int) and not isinstance(through, bool) and through >= 0 else 0
    return [PenanceDone(creed=creed_id, day=day), Forgiven(creed=creed_id, through=through)]


def rite_effect(simulation: Mapping[str, Any], creed_id: str, *, now: int) -> list[StateChange]:
    """The rite's effect (Q-473): +1 to the creed's ``rite_effect`` check kind for a day, survival's own family."""
    from app.apps.rpg.rules.survival import kept_rite_gained

    return kept_rite_gained(simulation, _s(W.creed(simulation, creed_id).get("rite_effect")), now=now)


def _arrival(simulation: Mapping[str, Any], day: int, now: int) -> tuple[list[StateChange], list[str]]:
    from app.apps.rpg.rules.routines import hero_location

    pilgrimage = S.pilgrimage(simulation)
    deadline = pilgrimage.get("deadline")
    if (not pilgrimage or hero_location(simulation) != _s(pilgrimage.get("destination"))
            or (isinstance(deadline, int) and day > deadline)):
        return [], []
    creed_id = _s(pilgrimage.get("creed"))
    held = S.hero_creed(simulation) == creed_id
    made: list[StateChange] = []
    if held:
        made.append(RiteObserved(creed=creed_id, rite="pilgrimage", day=day, place=_s(pilgrimage.get("destination")),
                                 held=True))
    made.append(PilgrimageEnded(creed=creed_id, how="arrived", day=day))
    penance = S.penance(simulation)
    if (pilgrimage.get("penance") is True and _s(penance.get("kind")) == "pilgrimage"
            and _s(penance.get("creed")) == creed_id):
        made += done_penance(penance, day)
    if held:
        made += rite_effect(simulation, creed_id, now=now)
    name = _s(W.creed(simulation, creed_id).get("name")) or creed_id
    return made, [f"Your pilgrimage of {name} is complete."]


def _fast(simulation: Mapping[str, Any], changes: Sequence[StateChange], start: int) -> tuple[list[StateChange], list[str]]:
    penance = S.penance(simulation)
    day = fast_day(simulation)
    if day is None:
        return [], []
    creed_id = _s(penance.get("creed"))
    ate = any(isinstance(change, NeedsChanged) and change.by in CHOSEN and change.hunger < 0 for change in changes)
    if ate and start // MINUTES_PER_DAY == day:
        return [PenanceLapsed(creed=creed_id, why="broken", day=day)], ["You have broken your fast."]
    if any(isinstance(change, DayBegan) and change.day == day + 1 for change in changes):
        return done_penance(penance, day + 1), ["Your fast is kept."]
    return [], []


def _sanctuary(simulation: Mapping[str, Any], changes: Sequence[StateChange], now: int) -> tuple[list[StateChange], list[str]]:
    from app.apps.rpg.rules.routines import hero_location

    place = _s(S.sanctuary(simulation).get("place"))
    if not place:
        return [], []
    if any(isinstance(change, ActCommitted) and change.kind in VIOLENT and change.outcome == "done"
           and (change.place_id or place) == place for change in changes):
        return [SanctuaryLeft(place=place, why="forfeit", minute=now)], ["You have forfeited sanctuary by violence."]
    if hero_location(simulation) != place:
        return [SanctuaryLeft(place=place, why="left", minute=now)], ["You have left sanctuary."]
    return [], []


def course(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
           start: int | None = None) -> tuple[list[StateChange], list[str]]:
    """What the turn ended of the hero's pilgrimage, fast and sanctuary (``simulation`` as the turn leaves it;
    ``start``: the turn's start minute, where the hero's chosen eating falls)."""
    from app.apps.rpg.rules.routines import clock

    section = S.section(simulation)
    if not any(section.get(key) for key in ("pilgrimage", "penance", "sanctuary")):
        return [], []
    now = clock(simulation)
    day = K.today(simulation)
    made: list[StateChange] = []
    lines: list[str] = []
    for step in (_sanctuary(simulation, changes, now), _fast(simulation, changes, now if start is None else start),
                 _arrival(simulation, day, now)):
        made += step[0]
        lines += step[1]
    return made, lines


__all__ = ["course", "done_penance", "fast_day", "fasting", "rite_effect"]
