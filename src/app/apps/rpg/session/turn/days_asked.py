"""Days asked for (docs/rpg/design/after-hollowmere-plan.md, section 2): whether they can pass, and what is said and asked
before any of them does. The days themselves are lived by ``days.py``.

Everything known to matter is said at once, in one question: the rents and debts that fall due, a promise that runs out,
what the nights cost, a camp that may be come upon, food that won't last. Its cards ask for the same days again, with what
the player says to it.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.state.trial import Trial
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.days import marks, payments, provisions, staying, stops as S, views
from app.apps.rpg.rules.days.asked import AS_FAR_AS_MAY_BE, DAY, MOST_DAYS, asked, counted, days_said
from app.apps.rpg.rules.days.look import Look, Stay, coming, look
from app.apps.rpg.rules.economy.property import home_near
from app.apps.rpg.rules.economy.trade import coins, purse
from app.apps.rpg.rules.nature import staying as nature_staying
from app.apps.rpg.rules.wording import listed, sentence
from app.apps.rpg.session.turn import cut_short
from app.apps.rpg.session.turn.acts.play import Play
from app.apps.rpg.session.turn.nature_stop import stay_or_leave
from app.apps.rpg.session.turn.resolved import Resolution, next_turn, refuse
from app.apps.rpg.session.turn.resting import _bed, _home
from app.apps.rpg.session.turn.suggestions import Suggestion, card
from app.apps.rpg.session.turn.world_tick import clock_minute

PAY, STOP = "pay", "stop"
MOST_BEDS = 2  # rooms let here offered as a press where there is no bed for the night


@dataclass(frozen=True)
class _Nights:
    """What the nights ask: why they can't be slept here (``refusal``), or what they cost in all and what is ``said``
    of them before they are."""

    refusal: Resolution | None = None
    copper: int = 0
    said: tuple[str, ...] = ()


class _Days:
    """The days one line or card asks for."""

    def __init__(self, play: Play) -> None:
        self.play, self.session, self.simulation, self.slots = play, play.session, play.simulation, play.slots
        self.now = clock_minute(play.session)
        self.camp = play.slots.rest == "camp"
        self.awaited = cut_short.awaited(self.simulation, self.now)  # one of each kind
        self.asked = asked(self.simulation, play.slots, self.now, dict(self.awaited))
        self.known = marks.kept(self.simulation)

    def again(self, label: str, *, agreed: bool = True, **slots: Any) -> Suggestion:
        """The same days as a card, with what the player says to the question. ``agreed``: a plain yes means this one."""
        same = {"days": self.slots.days, "days_until": self.slots.days_until, "pass_to": self.slots.pass_to,
                "rest": "camp" if self.camp else "", "dues": self.slots.dues, **slots}
        row = card(label, f"I {label[:1].lower()}{label[1:]}", "wait", **same)
        return row.model_copy(update={"action": {**(row.action or {}), "confirm_supplies": True}}) if agreed else row


def days_pass(play: Play) -> Resolution:
    """Whether the days asked for can pass, or what has to be said first. The turn lives them (``Resolution.days``)."""
    days = _Days(play)
    simulation, now, said = days.simulation, days.now, days.asked
    if said.refusal:
        return refuse(play.session, [said.refusal], choices=_as_far_as_may_be(days))
    here = routines.hero_location(simulation)
    if why := staying.why_not(simulation):
        return refuse(play.session, [why])
    if why := nature_staying.refusal(simulation, here, DAY, now):
        return refuse(play.session, [why], choices=stay_or_leave(play.session))
    nights = _nights(days)
    if nights.refusal is not None:
        return nights.refusal
    affairs = payments.affairs(simulation, said.end // DAY, overdue=True)
    pay = frozenset(row.key for row in affairs) if days.slots.dues == PAY else frozenset()
    stay = Stay(said.end, said.said, days.camp, pay, said.kind)
    found = look(simulation, stay, now, days.awaited, promises=not _let_go(days, affairs))
    if unready := [stop for stop in found.stops if not stop.standing]:  # no bed, no food: nobody lets that go by
        return refuse(play.session, S.reasons(unready))
    if any(stop.began <= now for stop in found.stops if stop.rank in (S.APPOINTMENT, S.MEETING)):
        return _not_begun(days, found)
    if not play.planned.confirmed and days.slots.dues != STOP:
        question = _asked_first(days, nights, [row for row in affairs if marks.is_new(days.known, *row.key, row.gravity)])
        if question is not None:
            return question
    if found.stops:
        return _not_begun(days, found)
    let_go = [f"{sentence(payments.said(simulation, row))}. {sentence(payments.left_alone(row))}." for row in affairs
              if row.key not in pay and not marks.is_new(days.known, *row.key, row.gravity)]
    return Resolution([next_turn(play.session), *found.marks, *_deadlines_let_go(days, affairs)], let_go, days=stay)


def _as_far_as_may_be(days: _Days) -> Sequence[Suggestion]:
    most = days.asked.most
    if not most:
        return ()
    label = f"Let {days_said(most * DAY)} pass"
    return (days.again(label, agreed=False, days=most, days_until="") if most == MOST_DAYS else
            days.again(label, agreed=False, days=None, days_until=AS_FAR_AS_MAY_BE),)


def _not_begun(days: _Days, found: Look) -> Resolution:
    """Something needs the hero before the first day: said, kept as said, and the days as one press all the same."""
    return Resolution([next_turn(days.session), *found.marks], S.reasons(found.stops), refused=True, told=False,
                      choices=(days.again("Let the days pass all the same"),))


def _let_go(days: _Days, affairs: Sequence[payments.Affair]) -> bool:
    """Whether the player lets the promises go that run out inside the days."""
    return days.play.planned.confirmed and not days.slots.dues and not affairs


def _deadlines_let_go(days: _Days, affairs: Sequence[payments.Affair]) -> list[Any]:
    """The promises that run out inside the days, once the player lets them: they don't stop them then."""
    if not _let_go(days, affairs):
        return []
    rows = S.deadlines(days.simulation, days.now, days.asked.end)
    return marks.after(days.simulation, {*days.known, *(row.key for row in rows)}, [(*row.key, row.gravity) for row in rows])


def _nights(days: _Days) -> _Nights:
    """The nights of the days: whether there is a bed for them, what they cost together, and what is said of them."""
    simulation, now, end = days.simulation, days.now, days.asked.end
    count = staying.nights(now, end)
    if not count:
        return _Nights()
    today = now // DAY
    tonight = staying.slept(today, now, end) > 0  # it is night already
    first = today if tonight else today + 1
    night = views.at(simulation, now if tonight else max(now, today * DAY + views.NIGHT))
    hours = [night] if tonight else views.by_day(simulation, now, min(end, first * DAY))
    bed, let = staying.tonight(night, staying.Place(), camp=days.camp), staying.Place()
    if bed is None or bed.how != staying.HOME and not days.camp:
        let = staying.what_is_let(simulation, hours)
        bed = bed if bed is not None and bed.how != staying.CAMP else staying.tonight(night, let, camp=False)
    if bed is None:
        return _Nights(refuse(days.session, [staying.nowhere(simulation, let)], choices=_somewhere(days, let)))
    if bed.how == staying.CAMP:
        return _Nights(said=("A camp out here may be come upon in the night.",) if routines.is_wild(simulation) else ())
    had = _paid_already(night, count)
    if bed.how == staying.HOME or bed.how == staying.GIVEN or count <= had:
        return _Nights()
    if not let.beds:
        return _Nights(said=("Your bed here is for one night only.",))
    room, more, coin = let.beds[0], count - had, purse(simulation)
    covered = coin // room.price
    a_night = coins(room.price, simulation)
    if covered < more:
        left = (first + had + covered) * DAY
        return _Nights(refuse(
            days.session, [f"A night here is {a_night} and you have {coins(coin, simulation)}: enough for {counted(covered + had)} "
                           f"of the {counted(count)} nights."],
            choices=(days.again(f"Stay for {counted(covered + had)} night{'s' if covered + had > 1 else ''}", agreed=False,
                                days=None, days_until="", pass_to=left), *_somewhere(days, staying.Place(home=let.home)))))
    return _Nights(copper=more * room.price, said=(
        f"{sentence(room.said)} is {a_night} a night today: about {coins(more * room.price, simulation)} for "
        f"{counted(more)} night{'s' if more > 1 else ''}.",))


def _paid_already(night: Mapping[str, Any], count: int) -> int:
    """How many of ``count`` nights cost nothing more, from the one ``night`` is a view of: a room may be paid for several."""
    had, trial = 0, Trial(night)
    while had < count:
        bed = staying.tonight(night, staying.Place(), camp=False)
        if bed is None or not bed.changes:
            break
        night, had = trial.fold(list(bed.changes)), had + 1
    return had


def _somewhere(days: _Days, let: staying.Place) -> tuple[Suggestion, ...]:
    """Where the night can be slept after all: the hero's own house near by, a room let here, or roughly."""
    home = home_near(days.simulation)[0] if let.home else ""
    return (*((_home(days.simulation, home),) if home else ()), *(_bed(*row) for row in let.offers[:MOST_BEDS]),
            days.again("Sleep rough and let them pass", agreed=False, rest="camp"))


def _asked_first(days: _Days, nights: _Nights, affairs: Sequence[payments.Affair]) -> Resolution | None:
    """The one question before the days, or None where nothing of them has to be said."""
    simulation, now, end, paid = days.simulation, days.now, days.asked.end, days.slots.dues == PAY
    due, unmet, payable = _payments_said(days, affairs, nights.copper)
    runs_out = [stop for stop in S.deadlines(simulation, now, end) if marks.is_new(days.known, *stop.key, stop.gravity)]
    later = [stop for stop in runs_out if stop.began > coming(now, end)[0]]  # there is a day before these to stop at
    here, whole = routines.hero_location(simulation), -(-(end - now) // DAY)
    fed, short = provisions.coin_lasts(simulation, whole, spoken_for=nights.copper)
    told = [*([] if paid else due), *unmet, *(stop.line for stop in runs_out), *nights.said,
            *filter(None, (S.choice_open(simulation), nature_staying.warning(simulation, here, end - now, now))),
            *S.runs_short(provisions.runs_out(simulation, whole)), *S.coin_short(fed, short, nights=nights.copper > 0)]
    if not told:
        return None
    asks = f"Do you let {_passing(days)} pass?"
    if affairs and payable and not paid:
        asks = f"Do you pay {'it' if len(payable) == 1 else 'them'} as {'it falls' if len(payable) == 1 else 'they fall'} " \
               f"due, and let {_passing(days)} pass?"
        cards = [days.again("Pay as it falls due" if len(payable) == 1 else "Pay them as they fall due", dues=PAY),
                 days.again("Stop the day before", agreed=False, dues=STOP)]
    elif paid:
        cards = [days.again("Let the days pass until then" if later and len(later) == len(runs_out) else "Let the days pass", dues=PAY)]
    elif affairs:  # none of it can be paid: the days stop for it, whatever is answered
        asks = "Do you let the days pass until the day before?"
        cards = [days.again("Stop the day before", dues=STOP)]
    elif runs_out:
        cards = [days.again("Let the days pass"),
                 *([days.again("Stop the day before", agreed=False, dues=STOP)] if later else [])]
    else:
        cards = [days.again("Let the days pass")]
    return refuse(days.session, [*told, asks], choices=cards)


def _passing(days: _Days) -> str:
    """The days as the question names them: "until your hearing" is the time until it."""
    said = days.asked.said
    return f"the days {said}" if said.startswith("until") else said


def _payments_said(days: _Days, affairs: Sequence[payments.Affair], spoken_for: int
                   ) -> tuple[list[str], list[str], list[payments.Affair]]:
    """The payments the days bring: those that can be made, as they are said; each that can't as things stand, with why;
    and the first again."""
    simulation, now = days.simulation, days.now
    if not affairs:
        return [], [], []
    midnight = (now // DAY + 1) * DAY
    hours = [*views.by_day(simulation, now, midnight), *views.by_day(simulation, midnight, midnight + DAY)]
    payable, lines, spent = [], [], spoken_for
    for row in affairs:
        if why := payments.why_not(hours, row, spent=spent):
            lines.append(f"{sentence(payments.said(simulation, row))}. {sentence(why.rstrip('.'))}. "
                         f"{sentence(payments.left_alone(row))}.")
        else:
            payable.append(row)
            spent += row.copper
    due = [f"In that time you owe {listed([payments.said(simulation, row) for row in payable])}."] if payable else []
    return due, lines, payable


__all__ = ["days_pass"]
