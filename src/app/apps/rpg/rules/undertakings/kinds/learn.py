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
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.aspirations.arranged import arranged, willing
from app.apps.rpg.rules.aspirations.lessons import has_teacher, will_teach
from app.apps.rpg.rules.aspirations.trades import able_in as able
from app.apps.rpg.rules.undertakings.kinds import talk as T

if TYPE_CHECKING:
    from app.apps.rpg.rules.word.nearest import Nearest

KIND = "learn"
ANSWERS = ("wants_out",)
LAWLESS = False


def weight(character: Any) -> int:
    return character.trait("caution") + character.trait("candour") + 1


def able_in(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    """The trades someone is able in (npc-lives.md, section 4)."""
    return able(simulation, npc_id)


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str, towns: Nearest | None = None
          ) -> list[tuple[str, list[str]]]:
    """(trade, [teacher]) for each teacher here able in a trade the leader isn't, who would teach them."""
    from app.apps.rpg.rules.undertakings.people import never_picked, residents
    from app.apps.rpg.rules.word.nearest import Nearest

    if has_teacher(simulation, npc_id):
        return []
    mine, towns = able_in(simulation, npc_id), towns if towns is not None else Nearest()
    could = [(trade, teacher) for teacher in residents(simulation, towns).get(settlement) or () if teacher != npc_id
             for trade in sorted(able_in(simulation, teacher) - mine)]
    never = never_picked(simulation, lawless=False) if could else set()  # read once for all of them
    return [(trade, [teacher]) for trade, teacher in could
            if will_teach(simulation, teacher, npc_id, trade, never=never, towns=towns)]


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


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    aim = _d(undertaking.get("aim"))
    leader = T.leader(undertaking)
    teacher, pupil, trade = _s(aim.get("teacher")), _s(aim.get("pupil")) or leader, _s(aim.get("trade"))
    asked = teacher if leader == pupil else pupil
    if not willing(simulation, teacher, pupil, trade, asked=asked):  # others may have been taken on meanwhile
        return T.ended(undertaking, today, "failed", {"refused": asked})
    uid = _s(undertaking.get("id"))
    why, changes = arranged(simulation, teacher=teacher, pupil=pupil, trade=trade, day=today, lesson_id=f"lesson:{uid}",
                            place=T.place_for(simulation, teacher, _s(undertaking.get("settlement"))), undertaking_id=uid)
    if why:  # no hour both can keep, or no room to keep what they learn: waiting, not failing (section 6)
        return T.ended(undertaking, today, "dropped", {why: True})
    return [*changes, *T.ended(undertaking, today, "worked", {"agreed": teacher, "trade": trade})]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "able_in", "begun", "follows", "means", "raised", "settled", "weight"]
