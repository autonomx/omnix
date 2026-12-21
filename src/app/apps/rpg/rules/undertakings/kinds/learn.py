"""``learn``: asking someone able in a trade to teach it (docs/rpg/design/undertakings.md, section 5). Pure.

It answers its leader's ``wants_out``: a way out is a trade of one's own. It must have a teacher in the settlement
``able`` in a trade the leader isn't, at 0 or warmer toward them. Who is able is ``able_in`` (whoever trades from a
place is able in ``shopkeeping``, npc-lives.md section 4); npc-lives' skills widen it. One talk at the teacher's place,
then both characters: **agreed**, an arrangement kept as a ``teaching`` tie (its days of practice and the skill are
npc-lives.md's), or **refused**. Either way the ``wants_out`` stays open: learning a trade isn't yet leaving one.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "learn"
ANSWERS = ("wants_out",)
LAWLESS = False
AGREES = 50  # in a hundred, for even characters


def weight(character: Any) -> int:
    return character.trait("caution") + character.trait("candour") + 1


def able_in(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    """The trades someone is able in, as far as this build knows."""
    from app.apps.rpg.rules.occupation import jobs_of, trades_from

    world = _d(_sections.world_model_of(simulation))
    stall = _s(_d(jobs_of(simulation).get(npc_id)).get("what")) == "stall"
    return {"shopkeeping"} if trades_from(world, npc_id) or stall else set()


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """(trade, [teacher]) for each teacher here able in a trade the leader isn't, who doesn't dislike them."""
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.people import residents

    mine = able_in(simulation, npc_id)
    found = []
    for teacher in residents(simulation).get(settlement) or ():
        if teacher == npc_id or ties.warmth(simulation, teacher, npc_id) < 0:
            continue
        found += [(trade, [teacher]) for trade in sorted(able_in(simulation, teacher) - mine)]
    return found


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    skill, teachers = trade
    if not teachers:
        return None
    teacher = teachers[0]
    steps = T.talks(simulation, [(npc_id, teacher, T.place_for(simulation, teacher, settlement))], settlement, day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"trade": skill, "teacher": teacher}, steps=steps)


raised = T.nothing
follows = T.follows


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.rules.social import ties

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    aim = _d(undertaking.get("aim"))
    pupil, teacher = T.leader(undertaking), _s(aim.get("teacher"))
    theirs, mine = T.character(simulation, teacher), T.character(simulation, pupil)
    chance = AGREES + 6 * (theirs.trait("warmth") - 3) - 4 * (theirs.trait("greed") - 3) + 4 * (
        mine.trait("candour") - 3) + 5 * ties.warmth(simulation, teacher, pupil)
    if T.roll(simulation, "learn", _s(undertaking.get("id")), today) >= chance:
        return T.ended(undertaking, today, "failed", {"refused": teacher})
    return [*ties.kept_word(simulation, pupil, teacher, "teaching", today),
            *T.ended(undertaking, today, "worked", {"agreed": teacher, "trade": _s(aim.get("trade"))})]


__all__ = ["AGREES", "ANSWERS", "KIND", "LAWLESS", "able_in", "begun", "follows", "means", "raised", "settled",
           "weight"]
