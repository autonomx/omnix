"""``learn``: an arrangement to be taught a trade (docs/rpg/design/undertakings.md, section 5; npc-lives.md, section 4).
Pure.

It answers its leader's ``wants_out`` (a trade of one's own is a way out), and an aspiration's need: a teacher for
``learn_trade`` and what needs a trade first, or, **from the other side**, a pupil for ``pass_it_on``. It must have a
teacher in the settlement ``able`` in a trade the pupil isn't. One talk at the teacher's place (the pupil's, asked
from the other side); then not a roll but who will (``lessons.will_teach``), and a pupil asked agrees when it is what
they want. **Agreed** leaves a ``lessons`` row in an hour both are free (``LessonsAgreed``), the pupil ``learning``
in the trade, and with social life on a ``teaching`` tie; **refused** fails; no hour both keep comes to nothing.
A ``wants_out`` stays open: learning a trade isn't yet leaving one.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import LessonsAgreed, StateChange, TradeLevelMoved
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "learn"
ANSWERS = ("wants_out",)
LAWLESS = False


def weight(character: Any) -> int:
    return character.trait("caution") + character.trait("candour") + 1


def able_in(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    """The trades someone is able in (npc-lives.md, section 4)."""
    from app.apps.rpg.rules.aspirations.trades import able_in as able

    return able(simulation, npc_id)


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """(trade, [teacher]) for each teacher here able in a trade the leader isn't, who would teach them."""
    from app.apps.rpg.rules.aspirations.lessons import has_teacher, will_teach
    from app.apps.rpg.rules.undertakings.people import residents

    if has_teacher(simulation, npc_id):
        return []
    mine = able_in(simulation, npc_id)
    return [(trade, [teacher]) for teacher in residents(simulation).get(settlement) or () if teacher != npc_id
            for trade in sorted(able_in(simulation, teacher) - mine) if will_teach(simulation, teacher, npc_id, trade)]


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    skill, people = trade
    if not people:
        return None
    other = people[0]
    pupil_asked = _s(trouble.get("need")) == "pupil"  # pass_it_on: the teacher asks the pupil
    teacher, pupil = (npc_id, other) if pupil_asked else (other, npc_id)
    steps = T.talks(simulation, [(npc_id, other, T.place_for(simulation, other, settlement))], settlement, day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"trade": skill, "teacher": teacher, "pupil": pupil}, steps=steps)


raised = T.nothing
follows = T.follows


def _agrees(simulation: Mapping[str, Any], aim: Mapping[str, Any], leader: str) -> bool:
    from app.apps.rpg.foundation.state import aspirations_book as B
    from app.apps.rpg.rules.aspirations import trades
    from app.apps.rpg.rules.aspirations.lessons import has_teacher, pupils_of, will_teach
    from app.apps.rpg.rules.aspirations.nature import aspiration_of, paused
    from app.apps.rpg.rules.social import ties

    teacher, pupil, trade = _s(aim.get("teacher")), _s(aim.get("pupil")) or leader, _s(aim.get("trade"))
    if leader == teacher:  # asked from the other side: the pupil says yes when it is what they want
        wanted = aspiration_of(simulation, pupil)
        still_free = (trades.able(simulation, teacher, trade) and len(pupils_of(simulation, teacher)) < B.PUPILS_MOST
                      and ties.warmth(simulation, teacher, pupil) >= 0)  # others may have taken them on meanwhile
        return (still_free and not has_teacher(simulation, pupil) and not paused(simulation, pupil)
                and _s(wanted.get("wants")) == "learn_trade"
                and _s(_d(wanted.get("of")).get("trade")) in ("", trade))
    return will_teach(simulation, teacher, pupil, trade)


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.rules.aspirations import lessons, trades, turns
    from app.apps.rpg.rules.settings import social
    from app.apps.rpg.rules.social import ties

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    aim = _d(undertaking.get("aim"))
    leader = T.leader(undertaking)
    teacher, pupil, trade = _s(aim.get("teacher")), _s(aim.get("pupil")) or leader, _s(aim.get("trade"))
    if not _agrees(simulation, aim, leader):
        return T.ended(undertaking, today, "failed", {"refused": teacher if leader == pupil else pupil})
    uid = _s(undertaking.get("id"))
    lesson = lessons.arrangement(simulation, teacher=teacher, pupil=pupil, trade=trade,
                                 place=T.place_for(simulation, teacher, _s(undertaking.get("settlement"))), day=today,
                                 lesson_id=f"lesson:{uid}", undertaking_id=uid,
                                 to="master" if trades.able(simulation, pupil, trade) else "")
    if lesson is None:  # no hour both can keep: waiting, not failing (section 6)
        return T.ended(undertaking, today, "dropped", {"no_hour": True})
    if not trades.room(simulation, pupil, trade):
        return T.ended(undertaking, today, "dropped", {"no_room": True})  # no room to keep what they learn
    level = [] if trade in trades.levels(simulation, pupil) else [
        TradeLevelMoved(npc_id=pupil, trade=trade, level="learning", why={"teacher": teacher}, day=today)]
    tie = [*ties.kept_word(simulation, pupil, teacher, "teaching", today),
           *turns.master_cools(simulation, pupil, teacher, today)] if social(simulation) else []
    return [LessonsAgreed(lesson=lesson), *level, *tie,
            *T.ended(undertaking, today, "worked", {"agreed": teacher, "trade": trade})]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "able_in", "begun", "follows", "means", "raised", "settled", "weight"]
