"""The steps of a wish (docs/rpg/design/life-stories-next.md, section 3). Pure.

Each is a turn of it (``AspirationMoved``) kept on the wish with its day: found nobody, refused, agreed, halfway,
broken off, held up. A step is no new direction: one of a wish its person began the campaign with writes the wish down
as begun on the first day, and they still count as never having turned (``kinds.person_due``).
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import LessonsEnded, StateChange
from app.apps.rpg.foundation.state.trial import Trial
from app.apps.rpg.rules.aspirations import kinds as A
from app.apps.rpg.rules.aspirations import nature as N

if TYPE_CHECKING:
    from app.apps.rpg.rules.word.nearest import Nearest


def settled(simulation: Mapping[str, Any], npc_id: str, day: int, never: Collection[str] | None = None,
            towns: Nearest | None = None) -> dict[str, Any]:
    """What someone wants, what it is of settled as of today; {} for nothing, or nothing for it to be of."""
    wish = N.aspiration_of(simulation, npc_id, never, towns)
    if not wish or wish.get("kept"):
        return wish
    of = N.of_for(simulation, npc_id, _s(wish.get("wants")), wish.get("of"), day, never, towns)
    return {**wish, "of": of} if of else {}


def stepped(simulation: Mapping[str, Any], npc_id: str, wish: Mapping[str, Any], day: int, turn: str,
            step: Mapping[str, Any], *, pending: Sequence[Any] = (), **fields: Any) -> list[StateChange]:
    """A step of someone's wish; [] when it isn't written down yet and there is no room for it."""
    from app.apps.rpg.rules.aspirations.day import moved

    if wish.get("kept") is False:
        room = A.room(simulation, npc_id, pending)
        if room is None:
            return []
        fields = {"since": 0, "replaces": room, **fields}
    return [moved(simulation, npc_id, wish, day, turn=turn, step={key: value for key, value in step.items() if value},
                  **fields)]


def refused(simulation: Mapping[str, Any], npc_id: str, wish: Mapping[str, Any], day: int, step: Mapping[str, Any],
            undertaking: Mapping[str, Any] | None = None) -> list[StateChange]:
    """Somebody said no: a way that was tried, and what that turns them to (``turns.failed``)."""
    from app.apps.rpg.rules.aspirations.turns import failed

    tried = {"need": _s(step.get("need")), "with": _s(step.get("with")), "cause": "refused", "day": day,
             "undertaking": _s(step.get("undertaking"))}
    first = stepped(simulation, npc_id, wish, day, "refused", step, tried=tried)
    return [*first, *failed(simulation, npc_id, wish, tried, day, undertaking)] if first else []


def serves(wish: Mapping[str, Any], trade: str, *, teaching: bool) -> bool:
    """Whether lessons in this trade are what the wish is about, for the one who teaches or the one who learns."""
    wants, of = _s(wish.get("wants")), _d(wish.get("of"))
    if teaching:
        return wants == "pass_it_on" and _s(of.get("trade")) == trade
    if wants == "own_place":
        return trade == "shopkeeping"
    return (wants in ("learn_trade", "mastery") or wants == "better_work" and _s(of.get("way")) == "trade"
            ) and _s(of.get("trade")) == trade


def _served(simulation: Mapping[str, Any], lesson_id: str, lesson: Mapping[str, Any]
            ) -> list[tuple[str, str, str, dict[str, Any]]]:
    """(who, the other, what was needed, their wish) for each side these lessons are a step of a wish for."""
    out = []
    teacher, pupil, trade = (_s(lesson.get(key)) for key in ("teacher", "pupil", "trade"))
    for npc_id, other, teaching in ((pupil, teacher, False), (teacher, pupil, True)):
        row = N.row_of(simulation, npc_id)
        if (_s(row.get("state")) != "pursued" or not serves(row, trade, teaching=teaching)
                or not K.alive(simulation, npc_id) or N.paused(simulation, npc_id)):
            continue
        agreed = [_d(one) for one in _l(row.get("steps")) if _s(_d(one).get("how")) == "agreed" and _d(one).get("lesson")]
        if agreed and _s(agreed[-1].get("lesson")) != lesson_id:
            continue  # their wish hangs on other lessons
        out.append((npc_id, other, "pupil" if teaching else "teacher", row))
    return out


def halfway(simulation: Mapping[str, Any], lesson_id: str, lesson: Mapping[str, Any], day: int) -> list[StateChange]:
    out: list[StateChange] = []
    for npc_id, other, need, row in _served(simulation, lesson_id, lesson):
        out += stepped(simulation, npc_id, row, day, "halfway",
                       {"with": other, "need": need, "about": _s(lesson.get("trade")), "lesson": lesson_id})
    return out


def broken_off(simulation: Mapping[str, Any], lesson_id: str, lesson: Mapping[str, Any], why: str, day: int
               ) -> list[StateChange]:
    """Lessons that end without being learned: that teacher or pupil was tried."""
    from app.apps.rpg.rules.aspirations.turns import failed

    ended = LessonsEnded(lesson_id=lesson_id, why=why, day=day)
    served = _served(simulation, lesson_id, lesson)
    if not served:
        return [ended]
    out: list[StateChange] = [ended]
    now = Trial(simulation).fold([ended])  # the world without these lessons
    for npc_id, other, need, row in served:
        tried = {"need": need, "with": other, "cause": "broken_off", "day": day}
        out += stepped(now, npc_id, row, day, "broken_off", {
            "with": other, "need": need, "about": _s(lesson.get("trade")), "lesson": lesson_id, "why": why}, tried=tried)
        out += failed(now, npc_id, row, tried, day)
    return out


def last_step(wish: Mapping[str, Any], *hows: str) -> dict[str, Any]:
    """The last step of a wish among these, or {}."""
    return next((_d(one) for one in reversed(_l(wish.get("steps"))) if _s(_d(one).get("how")) in hows), {})


__all__ = ["broken_off", "halfway", "last_step", "refused", "serves", "settled", "stepped"]
