"""A turn in which days pass (docs/rpg/design/after-hollowmere-plan.md, section 2): the days asked for are lived one after
another, each a whole turn's worth of living (``stretch.py``), until they are over or something needs the hero.

A stretch goes to the coming midnight, to what the hero means to be at, to a flood or a fire that comes here, or to the end
of what was asked. The hero sleeps the hours to eight, eats and drinks, pays what they said they would, and is there for
their own; then the world lives the same minutes, and what that led to is worked out from this stretch alone. Everything a
stretch rolls and names is stamped with the minute it began (``rules/stamp.py``). The turn is saved once, by its commit.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Callable, Iterator, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import DayPassed, NeedsChanged, RestTaken, StateChange, TimeAdvanced, TurnCounted
from app.apps.rpg.foundation.state.reads import place_name
from app.apps.rpg.foundation.state.reducer import copy_campaign
from app.apps.rpg.rules import rest, routines, survival
from app.apps.rpg.rules.combat.stakes import setback_turn
from app.apps.rpg.rules.days import payments, staying, stops as S, telling, views
from app.apps.rpg.rules.days.look import Look, Stay, Stretched, bed_at, coming, look
from app.apps.rpg.rules.days.marks import kept
from app.apps.rpg.rules.nature.course import Ahead
from app.apps.rpg.rules.stamp import seed
from app.apps.rpg.session.turn import cut_short
from app.apps.rpg.session.turn.body import stretch as wear
from app.apps.rpg.session.turn.consequences import _knowledge
from app.apps.rpg.session.turn.nature_stop import Cut, cut_to
from app.apps.rpg.session.turn.resolved import MINUTES_PER_TICK, Resolution
from app.apps.rpg.session.turn.seen import first_seen
from app.apps.rpg.session.turn.stretch import Stretch, live, told_and_changed
from app.apps.rpg.session.turn.suggestions import card
from app.apps.rpg.session.turn.turn_world import TurnWorld
from app.apps.rpg.session.turn.world_tick import clock_minute

DAY = 24 * 60
TOO_TIRED = 95  # fatigue a waking day may bring the hero to at most: they never drop where they stand
AN_HOUR = 60

# Told which day it is, the third of seven, while they pass: set by the route, which alone knows who listens.
_TELL: ContextVar[Callable[[int, int], None] | None] = ContextVar("rpg_day_told", default=None)


@contextmanager
def telling_days(tell: Callable[[int, int], None]) -> Iterator[None]:
    """Within, ``tell(day, of)`` is called as each day that passes begins."""
    token = _TELL.set(tell)
    try:
        yield
    finally:
        _TELL.reset(token)


@dataclass
class Passed(Stretch):
    """The days as one turn's living. ``record``: the journal's account; ``choices``: what the page offers."""

    record: list[str] = field(default_factory=list)
    choices: tuple[Any, ...] = ()


@dataclass
class _Acts:
    """What the hero did in one stretch, already part of the campaign, and how long it was."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    rested: bool = False
    came: tuple[S.Stop, ...] = ()


def pass_days(work: TurnWorld, session: Mapping[str, Any], resolution: Resolution, *, learned: Sequence[StateChange] = (),
              folded: Sequence[StateChange] = (), counted: bool = True) -> Passed:
    """The days of ``resolution`` lived in ``work``, which holds the act's own changes already. What came true in one
    stretch is not new in the next: each compares with the campaign as it found it."""
    stay: Stay = resolution.days
    began = now = clock_minute(session)
    of = max(1, -(-(stay.end - began) // DAY))
    out, page = Passed(), telling.Lived(began, place_name(work.simulation, routines.hero_location(work.simulation)))
    found = Look([], [])
    acted: list[StateChange] = [*folded, *resolution.changes]
    while now < stay.end and not found.stops:
        if (tell := _TELL.get()) is not None:
            tell(telling.day_of(began, now + 1), of)
        first = now == began
        start = session if first else copy_campaign(work.document)
        part = work.part() if first else work.anew(now)
        part.minute = now
        acts = _lived(part, start, stay, now)
        went = live(part, start, Resolution(acts.changes, [], minutes=acts.minutes, stepped=acts.minutes, needs="days_pass"),
                    turn_key=seed(now), ahead=Ahead(start), whom=first_seen(start, acts.changes)[1],
                    learned=learned if first else (), folded=acted if first else (), resting=acts.rested, counted=counted)
        applied = [*(acted if first else ()), *acts.changes, *went.changes]
        known = _knowledge(part, applied, session=start, met_any=True)
        told, notices = told_and_changed(part, start, [*applied, *known], turn_key=seed(now))
        lived = [*acts.changes, *went.changes, *known, *told]
        page.add([*acts.lines, *went.seen], went.quest_lines, went.bodily, lived)
        out.changes += lived
        out.causal = went.causal or out.causal
        out.witnessed = out.witnessed if not first else went.witnessed
        out.notices += [line for line in [*went.notices, *notices, *(went.lived.notices if went.lived else [])]
                        if line not in out.notices]
        out.lived = went.lived
        began_at, now = now, max(clock_minute(work.document), now + MINUTES_PER_TICK)
        # From the minute before: what begins at the very minute the stretch ends is on, not past.
        found = look(work.simulation, stay, now, cut_short.awaited(work.simulation, now - 1),
                     Stretched(_d(_sections.simulation_state_of(start)), lived, began_at, acts.came))
        out.changes += work.fold(found.marks)
    if out.lived is not None:
        out.lived.notices.clear()  # said once each, above
    _told(out, page, found, work.simulation, stay, now)
    return out


def _told(out: Passed, page: telling.Lived, found: Look, simulation: Mapping[str, Any], stay: Stay, now: int) -> None:
    """The page of the days, the journal's fuller one, and the days that are left as one press."""
    awaited = any(stop.kind == stay.kind for stop in found.stops)
    early = found.stops and now <= stay.end - MINUTES_PER_TICK and not awaited
    told = telling.page(simulation, page, found.stops, now=now, early=stay.said if early else "")
    out.seen, out.record = told.told, told.record
    if early and not any(stop.rank in (S.FALL, S.CAMP, S.PLACE) for stop in found.stops):
        left = telling.left(now, stay.end)
        out.choices = (card(f"Let {left} pass", f"I let {left} pass", "wait", pass_to=stay.end,
                            rest="camp" if stay.camp else "", dues="pay" if stay.pay else ""),)


def _lived(part: TurnWorld, start: Mapping[str, Any], stay: Stay, now: int) -> _Acts:
    """The hero's own part of the stretch that begins at ``now``: the night's hours, then the day's."""
    until, _night = coming(now, stay.end)
    until, cut = _known_beforehand(start, now, until)
    acts = _Acts()
    night = staying.slept(now // DAY, now, until)
    bed = bed_at(part.simulation, now, camp=stay.camp)[0] if night else None
    if bed is not None and bed.how == staying.CAMP and _come_upon(part, acts, night, cut, now):
        return acts
    hours = _long_enough(part.simulation, night, until - now, bed)
    if hours and _slept(part, acts, hours, bed, now, whole_night=bool(night)):
        return acts
    if now + hours < until and _awake(part, acts, stay, now, now + hours, until):
        return acts
    acts.minutes = until - now
    acts.changes += part.fold([DayPassed(day=now // DAY, whole=now % DAY == 0 and acts.minutes == DAY), _time(acts.minutes)])
    if cut is not None and cut.minutes == acts.minutes:
        acts.came = (S.waters(cut.why, until),)
    return acts


def _known_beforehand(start: Mapping[str, Any], now: int, until: int) -> tuple[int, Cut | None]:
    """Where the stretch ends for what is known to come: what the hero means to be at, unless it has stopped them already,
    or water or fire."""
    simulation = _d(_sections.simulation_state_of(start))
    known = kept(simulation)
    for kind, at in cut_short.awaited(simulation, now):
        if at < until and (kind, str(at)) not in known:
            until = min(until, now + max(MINUTES_PER_TICK, (at - now) // MINUTES_PER_TICK * MINUTES_PER_TICK))
    cut = cut_to(start, until - now)
    return (now + max(MINUTES_PER_TICK, cut.minutes) if cut is not None else until), cut


def _come_upon(part: TurnWorld, acts: _Acts, night: int, cut: Cut | None, now: int) -> bool:
    """A camp come upon in the night, by the same rule and chance as one that is typed: the fight opens, and nothing more
    of the days is lived."""
    met = cut_short.camp_attacked(part.document, SimpleNamespace(kind="camp", minutes=night), cut, turn_key=seed(now))
    if met is None:
        return False
    acts.changes += part.fold([change for change in met.changes if not isinstance(change, TurnCounted)])
    acts.lines += met.lines
    acts.minutes = met.minutes
    acts.came = (S.Stop(S.CAMP, "camp", str(now), "", began=now),)
    return True


def _long_enough(simulation: Mapping[str, Any], night: int, most: int, bed: staying.Bed | None) -> int:
    """How long the hero sleeps: the night's hours, and on into the day for as long as it takes to be awake to its end."""
    fatigue = int(survival.body_of(simulation).get("fatigue") or 0)
    a_night = rest.night(simulation, kind=bed.rests_as if bed is not None else "camp").changes  # as it is here, in this weather
    eases = -min((change.fatigue for change in a_night if isinstance(change, NeedsChanged)), default=0)
    asleep = night
    while asleep < most:
        left = fatigue - eases * asleep // rest.NIGHT_MINUTES
        if max(0, left) + survival.expected_rise(simulation, "fatigue", most - asleep, "awake") < TOO_TIRED:
            break
        asleep = min(most, asleep + AN_HOUR)
    return asleep


def _slept(part: TurnWorld, acts: _Acts, minutes: int, bed: staying.Bed | None, now: int, *, whole_night: bool) -> bool:
    """The hours slept, as a night asked for would be: what it does to the body, that a rest was taken, and the bed paid for
    or used. Whether the hero died in it."""
    if bed is not None and whole_night:
        if bed.how == staying.LET:  # taken at the door: what is let is had before it is slept in
            taken = staying.bought(views.at(part.simulation, now), bed)
            acts.changes += part.fold([] if taken is None else taken.changes)
            bed = bed_at(part.simulation, now, camp=False)[0] or bed
        acts.changes += part.fold(bed.changes)
    rested = rest.night(part.simulation, kind=bed.rests_as if bed is not None else "camp",
                        share_of_night=max(1, minutes * 100 // rest.NIGHT_MINUTES), minute=now)
    acts.changes += part.fold([*rested.changes, RestTaken(location_id=routines.hero_location(part.simulation))])
    acts.rested = True
    lived = cut_short.live_through(part.document, minutes, "asleep", stop_at="", segment="night", turn_key=seed(now))
    acts.changes += part.fold(lived.changes)
    return _died(part, acts, lived, lived.minutes, now)


def _awake(part: TurnWorld, acts: _Acts, stay: Stay, now: int, wake: int, until: int) -> bool:
    """The waking hours: what was agreed paid, the coming night's room taken, then the hours lived. Whether they died."""
    hours = views.by_day(part.simulation, wake, until)
    today = now // DAY
    for affair in payments.affairs(part.simulation, today + 1, overdue=True):
        if affair.key not in stay.pay:
            continue
        for view in hours:
            if payments.why_not([view], affair):
                continue
            paid = payments.paid(view, affair)
            acts.changes += part.fold(paid.changes)
            acts.lines += paid.lines
            hours = views.by_day(part.simulation, wake, until)
            break
    if staying.slept(today + 1, until, stay.end) and not stay.camp:
        evening = max(wake, min(until - MINUTES_PER_TICK, today * DAY + views.NIGHT))
        bed = staying.tonight(views.at(part.simulation, evening), staying.Place(), camp=False)
        if bed is None or bed.how == staying.CAMP:
            let = staying.what_is_let(part.simulation, hours)
            bed = staying.tonight(views.at(part.simulation, evening), let, camp=False)
            taken = next((sold for view in hours if bed is not None and bed.how == staying.LET
                          and (sold := staying.bought(view, bed)) is not None and not sold.refused), None)
            if taken is not None:
                acts.changes += part.fold(taken.changes)
                hours = views.by_day(part.simulation, wake, until)
    # Eaten and bought as the place is by day; only what it did is kept.
    view = {**part.document, "simulation_state": hours[0]}
    lived = wear(view, minutes=until - wake, activity="awake", now=wake, turn_key=seed(now), segment="day",
                 fed_key=f"{seed(now)}:members:day", passing=True)[1]
    acts.changes += part.fold(lived.changes)
    return _died(part, acts, lived, wake - now + lived.minutes, now)


def _died(part: TurnWorld, acts: _Acts, lived: Any, minutes: int, now: int) -> bool:
    """A death of hunger or thirst: the setback with its own hours, and nothing lived after it (Q-78)."""
    if not lived.died:
        return False
    acts.changes += part.fold([_time(minutes)] if minutes else [])
    fell = setback_turn(part.document, reason=lived.died, now=now + minutes, turn_key=seed(now))
    acts.changes += part.fold([*fell.changes, *([_time(fell.minutes)] if fell.minutes else [])])
    acts.lines += fell.lines
    acts.minutes = minutes + fell.minutes
    return True


def _time(minutes: int) -> TimeAdvanced:
    return TimeAdvanced(ticks=-(-minutes // MINUTES_PER_TICK), minutes=minutes)


__all__ = ["Passed", "pass_days", "telling_days"]
