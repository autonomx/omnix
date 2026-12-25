"""Lessons, agreed (docs/rpg/design/npc-lives.md, section 4; life-stories-next.md, section 3). Pure.

One rule whichever way they were asked for: a plan's talk (``learn``), somebody elsewhere asked (``further``), or the
hero, who carried the asking. ``willing`` is who says yes, ``arranged`` the lessons and what comes with them: the
level begun, the tie, the master who minds, and the step of each wish that wanted them.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.foundation.state.changes import LessonsAgreed, StateChange, TradeLevelMoved
from app.apps.rpg.rules.aspirations import kinds as A
from app.apps.rpg.rules.aspirations import lessons as L
from app.apps.rpg.rules.aspirations import nature as N
from app.apps.rpg.rules.aspirations import trades as T
from app.apps.rpg.rules.aspirations import travel, turns, wish_steps
from app.apps.rpg.foundation.state.aspirations_book import lessons

NO_HOUR, NO_ROOM = "no_hour", "no_room"
TRAVEL_DAYS = 3  # days a week for one who travels to it


def willing(simulation: Mapping[str, Any], teacher: str, pupil: str, trade: str, *, asked: str, known: bool = False,
            never: Collection[str] | None = None) -> bool:
    """Whether the one ``asked`` says yes: a teacher by ``will_teach`` (``known``: the hero's word stands in for
    knowing the pupil), a pupil when it is what they want and the teacher can and isn't cold to them."""
    from app.apps.rpg.rules.social import ties

    if asked == teacher:
        return L.will_teach(simulation, teacher, pupil, trade, known=known, never=never)
    return (T.able(simulation, teacher, trade) and len(L.pupils_of(simulation, teacher)) < B.PUPILS_MOST
            and ties.warmth(simulation, teacher, pupil) >= 0 and L.wants_it(simulation, pupil, trade, never))


def _wanted(simulation: Mapping[str, Any], npc_id: str, trade: str, day: int, *, teaching: bool) -> dict[str, Any]:
    """Their wish when these lessons are the next thing it needs, or {}."""
    wish = N.aspiration_of(simulation, npc_id)
    if _s(wish.get("state")) != "pursued" or N.paused(simulation, npc_id):
        return {}
    if not wish.get("kept"):
        given = _d(wish.get("of"))
        if _s(wish.get("wants")) in ("learn_trade", "pass_it_on"):
            given = {"trade": trade, **given}  # a trade, and none in particular: this one
        of = N.of_for(simulation, npc_id, _s(wish.get("wants")), given, day)
        if not of:
            return {}
        wish = {**wish, "of": of}
    need, _, about = A.next_need(simulation, npc_id, wish)
    return wish if (need, about) == ("pupil" if teaching else "teacher", trade) else {}


def _lesson(simulation: Mapping[str, Any], teacher: str, pupil: str, trade: str, place: str, day: int, lesson_id: str,
            undertaking_id: str) -> dict[str, Any] | None:
    to = "master" if T.able(simulation, pupil, trade) else ""
    homes = {npc: N.settlement_of(simulation, npc) for npc in sorted((teacher, pupil))}
    if homes[teacher] == homes[pupil]:
        lesson = L.arrangement(simulation, teacher=teacher, pupil=pupil, trade=trade, day=day, lesson_id=lesson_id,
                               place=place or travel.lives_at(simulation, teacher), undertaking_id=undertaking_id, to=to)
        return lesson and {**lesson, "homes": homes}
    way = travel.fits(simulation, teacher, pupil, day)
    if way is None:
        return None
    pick = N.roll(simulation, "lesson_days", f"{teacher}|{pupil}", day)
    return {"id": lesson_id, "teacher": teacher, "pupil": pupil, "trade": trade, "at": way.place, "hour": way.hour,
            "weekdays": sorted(pick.sample(range(7), TRAVEL_DAYS)), "since": day, "undertaking": undertaking_id,
            "homes": homes, "way": {"there": way.there, "back": way.back}, **({"to": to} if to else {})}


def arranged(simulation: Mapping[str, Any], *, teacher: str, pupil: str, trade: str, day: int, lesson_id: str,
             place: str = "", undertaking_id: str = "", hero: str = "") -> tuple[str, list[StateChange]]:
    """(why they can't be, the changes) for lessons both agreed to: no hour both can keep, or no room for them."""
    from app.apps.rpg.rules.settings import social
    from app.apps.rpg.rules.social import ties

    lesson = _lesson(simulation, teacher, pupil, trade, place, day, lesson_id, undertaking_id)
    if lesson is None:
        return NO_HOUR, []
    if not T.room(simulation, pupil, trade) or len(lessons(simulation)) >= B.LESSONS_MOST:
        return NO_ROOM, []
    out: list[StateChange] = [LessonsAgreed(lesson={**lesson, **({"hero": hero} if hero else {})})]
    if trade not in T.levels(simulation, pupil):
        out.append(TradeLevelMoved(npc_id=pupil, trade=trade, level="learning", why={"teacher": teacher}, day=day))
    if social(simulation):
        out += [*ties.kept_word(simulation, pupil, teacher, "teaching", day),
                *turns.master_cools(simulation, pupil, teacher, day)]
    steps: list[Any] = []
    for npc_id, other, teaching in ((pupil, teacher, False), (teacher, pupil, True)):
        wish = _wanted(simulation, npc_id, trade, day, teaching=teaching)
        if wish:
            steps += wish_steps.stepped(simulation, npc_id, wish, day, "agreed", {
                "with": other, "need": "pupil" if teaching else "teacher", "about": trade, "lesson": lesson_id,
                "undertaking": undertaking_id, "hero": hero}, pending=steps)
    return "", [*out, *steps]


__all__ = ["NO_HOUR", "NO_ROOM", "arranged", "willing"]
