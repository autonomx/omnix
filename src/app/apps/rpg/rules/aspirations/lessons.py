"""Learning a trade (docs/rpg/design/npc-lives.md, section 4). Pure.

**Who will teach:** someone ``able`` in it, with fewer than two pupils, never one who feels below 0 towards this
pupil; then what their author wrote (``teaches``: ``anyone``, ``friends`` or ``nobody``), else whoever wants to
``pass_it_on``, feels 1 or more towards the pupil, or has a warmth of 4 or more. Everyone else says no.

**The arrangement** (``LessonsAgreed``): an hour both are free, on three to six days of the week, at the teacher's
place. It holds them as a reservation below an undertaking's step and a service and above a meeting (``held_at``).

**A day of practice** is counted once, at the day's turn-over (``counted``): the lesson's hour with both of them there
for the whole of it, or two hours together at work of that trade; one a day. Thirty days make the pupil ``able`` (the
arrangement ends ``learned``); ninety with none end it ``lapsed``, the days kept. A ``learning`` row nobody practised
for a year goes.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, NamedTuple

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.foundation.state.changes import LessonsCounted, LessonsEnded, StateChange, TradeLevelMoved
from app.apps.rpg.rules.aspirations import trades as T

DAY = 1440
SCHOOLED_K = 800  # of those days, where there is a school
TO_ABLE = 30
TO_MASTER = 60  # more days of practice, with a master, take one already able to master (npc-lives.md, step 5)
LAPSE_DAYS = 90
FORGET_DAYS = 365
WORK_TOGETHER_HOURS = 2
TEACHING, LEARNING = "teaching", "at a lesson"


class Lesson(NamedTuple):
    location_id: str
    activity: str
    lesson_id: str


def _part(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.aspirations_of(simulation))


def lessons(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(key): _d(row) for key, row in sorted(_d(_part(simulation).get(B.LESSONS)).items())}


def _on(row: Mapping[str, Any], day: int) -> bool:
    return day > int(row.get("since") or 0) and day % 7 in {int(one) for one in _l(row.get("weekdays"))}


def held_at(simulation: Mapping[str, Any], minute: int) -> dict[str, Lesson]:
    """Who a lesson holds at ``minute``, and where."""
    from app.apps.rpg.rules.health.sick import laid_up

    found: dict[str, Lesson] = {}
    day, hour = divmod(minute, DAY)
    held = lessons(simulation)
    ill = laid_up(simulation, day) if held else set()  # no lesson for either while one is laid up
    for lesson_id, row in held.items():
        start = int(row.get("hour") or 0) * 60
        if _on(row, day) and start <= hour < start + 60 and not ill & {_s(row.get("teacher")), _s(row.get("pupil"))}:
            found.setdefault(_s(row.get("teacher")), Lesson(_s(row.get("at")), TEACHING, lesson_id))
            found.setdefault(_s(row.get("pupil")), Lesson(_s(row.get("at")), LEARNING, lesson_id))
    return found


def pupils_of(simulation: Mapping[str, Any], teacher: str) -> list[str]:
    return [_s(row.get("pupil")) for row in lessons(simulation).values() if _s(row.get("teacher")) == teacher]


def has_teacher(simulation: Mapping[str, Any], pupil: str) -> bool:
    return any(_s(row.get("pupil")) == pupil for row in lessons(simulation).values())


def will_teach(simulation: Mapping[str, Any], teacher: str, pupil: str, trade: str) -> bool:
    """Whether ``teacher`` is free to and will (section 4); how plainly someone speaks has nothing to do with it."""
    from app.apps.rpg.rules.aspirations.nature import aspiration_of
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.bent import character_of

    if teacher == pupil or not T.able(simulation, teacher, trade) or len(pupils_of(simulation, teacher)) >= B.PUPILS_MOST:
        return False
    if T.able(simulation, pupil, trade) and not T.master(simulation, teacher, trade):
        return False  # one already able learns more only from a master
    if has_teacher(simulation, pupil) or ties.warmth(simulation, teacher, pupil) < 0:
        return False
    written = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(teacher)).get("teaches"))
    if written == "nobody":
        return False
    if written == "anyone":
        return True
    if written == "friends":
        return ties.warmth(simulation, teacher, pupil) >= 1
    return (_s(aspiration_of(simulation, teacher).get("wants")) == "pass_it_on"
            or ties.warmth(simulation, teacher, pupil) >= 1 or character_of(simulation, teacher).trait("warmth") >= 4)


def arrangement(simulation: Mapping[str, Any], *, teacher: str, pupil: str, trade: str, place: str, day: int,
                lesson_id: str, undertaking_id: str = "", to: str = "") -> dict[str, Any] | None:
    """The lesson's row: an evening hour both are free if there is one, else their first common free hour, on three to
    six days of the week by the seed; None when they share no free hour."""
    from app.apps.rpg.rules.aspirations.nature import roll
    from app.apps.rpg.rules.occupation import free_hours
    from app.apps.rpg.rules.places.condition import out_of_use

    common = sorted(set(free_hours(simulation, teacher)) & set(free_hours(simulation, pupil)))
    if not common or not place or out_of_use(simulation, place):
        return None
    hour = next((one for one in common if 17 <= one <= 21), common[0])
    pick = roll(simulation, "lesson_days", f"{teacher}|{pupil}", day)
    weekdays = sorted(pick.sample(range(7), 3 + pick.randrange(4)))
    return {"id": lesson_id, "teacher": teacher, "pupil": pupil, "trade": trade, "at": place, "hour": hour,
            "weekdays": weekdays, "since": day, "undertaking": undertaking_id, **({"to": to} if to else {})}


def _work_of_trade(simulation: Mapping[str, Any], npc_id: str, trade: str) -> Any:
    from app.apps.rpg.rules.occupation import role_of, trades_from, work_of

    work = work_of(simulation, npc_id)
    if work is None or work.guessed or not work.place:
        return None
    world = _d(_sections.world_model_of(simulation))
    if trade in T.of_job(role_of(simulation, npc_id)) or (trade == "shopkeeping" and trades_from(world, npc_id)):
        return work
    return None


def _together_at_work(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[int]:
    """Two minutes in the hours both work the same place at work of the lesson's trade, or []: none at a workplace
    that is shut or ruined (building-and-places.md, 3.2)."""
    from app.apps.rpg.rules.occupation import work_of
    from app.apps.rpg.rules.places.condition import out_of_use

    trade = _s(row.get("trade"))
    theirs, mine = _work_of_trade(simulation, _s(row.get("teacher")), trade), work_of(simulation, _s(row.get("pupil")))
    if theirs is None or mine is None or mine.guessed or mine.place != theirs.place or (
            out_of_use(simulation, theirs.place)):
        return []
    hours = [hour for hour in range(24) if theirs.covers(hour + 0.5) and mine.covers(hour + 0.5)]
    return hours[:WORK_TOGETHER_HOURS] if len(hours) >= WORK_TOGETHER_HOURS else []


def days_to(simulation: Mapping[str, Any], teacher: str, level: str) -> int:
    """The days of practice to a level: a fifth fewer with a teacher of a settlement that has a school
    (building-and-places.md, 10.1)."""
    from app.apps.rpg.rules.places import standing
    from app.apps.rpg.rules.word.reputation import person_settlement

    days = TO_MASTER if level == "master" else TO_ABLE
    schooled = standing.stands(simulation, person_settlement(simulation, teacher), standing.SCHOOL)
    return -(-days * SCHOOLED_K // 1000) if schooled else days


def counted(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The day that ended (``day - 1``): its days of practice, as one change, then who became able, and the
    arrangements that end."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.places.condition import stand_in

    ended_day = day - 1
    rows = lessons(simulation)
    looks: dict[str, list[tuple[int, str]]] = {}
    for lesson_id, row in rows.items():
        if not K.alive(simulation, _s(row.get("teacher"))) or not K.alive(simulation, _s(row.get("pupil"))):
            continue
        if _on(row, ended_day):
            start = ended_day * DAY + int(row.get("hour") or 0) * 60
            at = stand_in(simulation, _s(row.get("at")))  # held elsewhere while its place can't be used
            looks[lesson_id] = [(start + offset, at) for offset in (0, 30, 59)]
        else:
            hours = _together_at_work(simulation, row) if ended_day > int(row.get("since") or 0) else []
            if hours:
                place = _s(_work_of_trade(simulation, _s(row.get("teacher")), _s(row.get("trade"))).place)
                looks[lesson_id] = [(ended_day * DAY + hour * 60 + 30, place) for hour in hours]
    seen: dict[int, dict[str, Any]] = {}
    for minute in sorted({minute for wanted in looks.values() for minute, _ in wanted}):
        seen[minute] = routines.whereabouts(simulation, minute, since=minute)
    practised = [lesson_id for lesson_id, wanted in looks.items()
                 if all(_s(getattr(seen[minute].get(_s(rows[lesson_id].get(who))), "location_id", "")) == place
                        for minute, place in wanted for who in ("teacher", "pupil"))]
    out: list[StateChange] = [LessonsCounted(day=ended_day, lessons=practised)] if practised else []
    for lesson_id, row in rows.items():
        teacher, pupil, trade = _s(row.get("teacher")), _s(row.get("pupil")), _s(row.get("trade"))
        days = int(row.get("days") or 0) + (1 if lesson_id in practised else 0)
        last = ended_day if lesson_id in practised else int(row.get("last") or 0)
        if not K.alive(simulation, teacher) or not K.alive(simulation, pupil):
            out.append(LessonsEnded(lesson_id=lesson_id, why="gone", day=day))
        elif days >= days_to(simulation, teacher, _s(row.get("to"))):
            level = "master" if _s(row.get("to")) == "master" else "able"
            out += [TradeLevelMoved(npc_id=pupil, trade=trade, level=level, why={"teacher": teacher, "days": days},
                                    day=day),
                    LessonsEnded(lesson_id=lesson_id, why="learned", day=day)]
        elif day - last >= LAPSE_DAYS:
            out.append(LessonsEnded(lesson_id=lesson_id, why="lapsed", day=day))
    return out


def forgotten(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """A ``learning`` row with no lesson for a year goes; a dead person's rows go."""
    from app.apps.rpg.foundation.state import kinship as K

    taught = {_s(row.get("pupil")) for row in lessons(simulation).values()}
    out: list[StateChange] = []
    for npc_id, rows in sorted(_d(_part(simulation).get(B.TRADES)).items()):
        for trade, row in sorted(_d(rows).items()):
            if not K.alive(simulation, _s(npc_id)) or (
                    _s(_d(row).get("level")) == "learning" and npc_id not in taught
                    and day - int(_d(row).get("since") or 0) >= FORGET_DAYS):
                out.append(TradeLevelMoved(npc_id=_s(npc_id), trade=_s(trade), level=None, why={"forgotten": True},
                                           day=day))
    return out


__all__ = ["LEARNING", "LAPSE_DAYS", "TEACHING", "TO_ABLE", "TO_MASTER", "Lesson", "arrangement", "counted", "forgotten",
           "has_teacher", "held_at", "lessons", "pupils_of", "will_teach"]
