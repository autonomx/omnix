"""The look for a reason to stop, before the first day and at the end of each stretch (docs/rpg/design/after-hollowmere-plan.md,
section 2, "When it stops").

Before any time passes only what the coming day itself needs is looked for: a bed, food and drink, and a rent or a debt that
costs something as the next day begins. Afterwards everything in the plan's table is. What has stopped the days once
doesn't again, unless it is graver. Pure.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.foundation.state.trial import Trial
from app.apps.rpg.rules.days import marks, payments, provisions, staying, stops as S, views
from app.apps.rpg.rules.economy.trade import purse

DAY = 24 * 60
EVER = 10 ** 9


@dataclass(frozen=True)
class Stay:
    """What was agreed for the days: until which minute, how that was said, whether the nights are slept rough, and
    the rents and debts to be paid as they fall due. ``kind``: what is waited for."""

    end: int
    said: str = ""
    camp: bool = False
    pay: frozenset[tuple[str, str]] = frozenset()
    kind: str = ""


@dataclass(frozen=True)
class Stretched:
    """What a stretch of the days did, for the look after it: the campaign as it found it, its changes, when it began,
    and what ended it before its time (water, a camp come upon)."""

    before: Mapping[str, Any]
    changes: Sequence[StateChange]
    began: int
    came: tuple[S.Stop, ...] = ()


@dataclass(frozen=True)
class Look:
    stops: list[S.Stop]
    marks: list[StateChange]  # what is kept of it


def look(simulation: Mapping[str, Any], stay: Stay, now: int, awaited: Iterable[tuple[str, int]],
         after: Stretched | None = None, *, promises: bool = False) -> Look:
    """Why the days stop at ``now``, or don't begin when no stretch was lived yet. ``awaited``: what the hero believes is
    on, by kind with its minute. ``promises``: one that runs out before the first midnight, the first time the days could
    stop, keeps them from beginning."""
    known = marks.kept(simulation)
    kinds = list(awaited)
    found = S.awaited(kinds, now + 9)  # the clock counts in tens, and a stretch ends on the last before it
    if after is not None:
        if fallen := [*S.fell(after.changes), *(stop for stop in after.came if stop.rank == S.CAMP)]:
            return Look(S.in_order([*fallen, *S.happened(after.before, simulation, after.changes, after.began)]), [])
        found += [*after.came, *S.happened(after.before, simulation, after.changes, after.began), *S.ill(simulation, now),
                  *S.deadlines(simulation, now)]
    elif promises:
        found += S.deadlines(simulation, now, coming(now, stay.end)[0])
    found += _payments(simulation, stay, now, everything=after is not None)
    if now < stay.end:
        found += _day_ahead(simulation, stay, now)
    new = [stop for stop in found if not stop.standing or marks.is_new(known, *stop.key, stop.gravity)]
    there = [*(stop.key for stop in found if stop.standing), *((kind, str(at)) for kind, at in kinds),
             *(stop.key for stop in S.deadlines(simulation, now, EVER))]  # a promise let go long before it runs out
    if after is None:  # what wasn't looked for is not gone
        there += known
    return Look(S.in_order(new), marks.after(simulation, there, [(*stop.key, stop.gravity) for stop in new if stop.standing]))


def coming(now: int, end: int) -> tuple[int, int]:
    """The part of the days that begins at ``now``: until when it goes at most, and how much of the night it holds."""
    until = min(end, (now // DAY + 1) * DAY)
    return until, staying.slept(now // DAY, now, until)


def bed_at(simulation: Mapping[str, Any], minute: int, *, camp: bool) -> tuple[staying.Bed | None, staying.Place]:
    """The bed for the night at ``minute``. What is let here is asked only where there is no other."""
    view = views.at(simulation, minute)
    bed = staying.tonight(view, staying.Place(), camp=camp)
    if bed is not None and bed.how != staying.CAMP or camp:
        return bed, staying.Place()
    let = staying.what_is_let(simulation, [view])
    return staying.tonight(view, let, camp=camp), let


def evening_bed(simulation: Mapping[str, Any], stay: Stay, now: int) -> staying.Bed | None:
    """The bed let here that is taken by day for the night after the one the stretch from ``now`` begins in; None when that
    night isn't slept in one."""
    today, (wake, until) = now // DAY, _awake(now, stay.end)
    if stay.camp or not staying.slept(today + 1, until, stay.end):
        return None
    night = views.at(simulation, max(wake, min(until - views.A_MOMENT, today * DAY + views.NIGHT)))
    bed = staying.tonight(night, staying.Place(), camp=False)
    if bed is None or bed.how == staying.CAMP:
        bed = staying.tonight(night, staying.what_is_let(simulation, views.by_day(simulation, wake, until)), camp=False)
    return bed if bed is not None and bed.how == staying.LET else None


def _payments(simulation: Mapping[str, Any], stay: Stay, now: int, *, everything: bool) -> list[S.Stop]:
    """The rents and debts with a consequence as the next day begins, but those that are to be paid and can be today."""
    today = now // DAY
    rows = [row for row in payments.affairs(simulation, today + 1) if row.day <= today + 1]
    found, spent, day = [], 0, None
    for row in rows:
        why = ""
        if row.key in stay.pay and now < stay.end:
            day = day if day is not None else views.by_day(simulation, *_awake(now, stay.end))
            why = payments.why_not(day, row, spent=spent)
            if not why:
                spent += row.copper
                continue
        found.append(S.unpaid(simulation, row, why))
    return [*found, *(S.unmet(simulation, rows) if everything else [])]


def _awake(now: int, end: int) -> tuple[int, int]:
    until, night = coming(now, end)
    return now + night, until


def _day_ahead(simulation: Mapping[str, Any], stay: Stay, now: int) -> list[S.Stop]:
    """A place to stay, a bed for the night there, and food and drink until the day ends."""
    if why := staying.why_not(simulation):
        return [S.no_place(why)]
    until, night = coming(now, stay.end)
    price, slept = 0, simulation
    if night:
        bed, let = bed_at(simulation, now, camp=stay.camp)
        if bed is None:
            return [S.no_place(staying.nowhere(simulation, let))]
        price = bed.price
        slept = Trial(simulation).fold(list(bed.changes))  # its room is used
    hours = [part for part in (provisions.Hours(now, night, "asleep"), provisions.Hours(now + night, until - now - night, "awake"))
             if part.minutes > 0]
    noon = views.by_day(simulation, now + night, until)[0]
    owed = sum(row.copper for row in payments.affairs(simulation, now // DAY + 1, overdue=True) if row.key in stay.pay)
    evening = evening_bed(slept, stay, now)  # taken before the day's meals; one there is no coin for isn't taken
    if evening is not None and owed + price + evening.price <= purse(simulation):
        price += evening.price
    return S.hungry(provisions.wanting(noon, hours, spoken_for=price))  # which leaves ``owed`` alone as it does every due


__all__ = ["Look", "Stay", "Stretched", "bed_at", "coming", "evening_bed", "look"]
