"""The game master's facts that wait (docs/rpg/design/delayed-consequences.md, section 6): what it may leave for a later
day, of which cause, and which of those due lands. Pure. The model proposes; these rules decide, when it is proposed
and again on its day, since the world moves on in between.

A cause is never the model's own words: it names a fact the hero knows as it is, or a quest that is over, and the line
shown is that fact's or quest's own.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, facts_book
from app.apps.rpg.foundation.state.changes import LaterFactSet
from app.apps.rpg.rules.consequences import authored_outcome, names_a_secret_here
from app.apps.rpg.rules.later import HERO, rows_waiting, today

LEAST_DAYS, MOST_DAYS = 2, 14
WAITING_AT_ONCE = 3  # Q-873
LATE_DAYS = 3  # one still waiting this many days after its day is dropped
_OVER = {"completed": "You finished", "failed": "You failed at"}


def waiting(simulation: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """The game master's own rows, the lowest order first."""
    return [(identity, row) for identity, row in reversed(rows_waiting(simulation))
            if row.get("source") == facts_book.GAME_MASTER]


def is_later(payload: Mapping[str, Any]) -> bool:
    return payload.get("after_days") is not None


# -- causes ------------------------------------------------------------------------------------------------------


def quest_line(quest: Mapping[str, Any]) -> str:
    """A quest that is over, in a line of its own that reads after "You know why:": how it ended for the hero, and its
    title ("" for one that is not over)."""
    title, status = _s(quest.get("title")).strip(), _s(quest.get("status"))
    return f"{_OVER[status]} \"{title}\"." if title and status in _OVER else ""


def cause(simulation: Mapping[str, Any], cause_id: Any) -> str:
    """The line of what ``cause_id`` names, when the hero may be told of it: a fact they know as it is, or a quest that
    is over; "" for anything else."""
    named = _s(cause_id)
    row = _d(_d(_sections.world_facts_of(simulation)).get(named))
    if row:
        return _s(row.get("told")) if facts_book.known_as_it_is(row) else ""
    quests = map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
    return next((quest_line(quest) for quest in quests
                 if named and named == _s(quest.get("quest_id") or quest.get("id"))), "")


# -- proposing ---------------------------------------------------------------------------------------------------


def told_before(simulation: Mapping[str, Any], fact_id: str, told: str) -> str:
    """Why a proposal is one already made ("" for a new one): its fact is there or waits, its line is a waiting one's
    or one the game master has told, or either was dropped lately."""
    facts = {_s(fact): _d(row) for fact, row in _d(_sections.world_facts_of(simulation)).items()}
    rows = [row for _, row in rows_waiting(simulation)]
    lately = facts_book.dropped_lately(_sections.later_facts_of(simulation), today(simulation))
    fact, line = facts_book.words_alike(fact_id), facts_book.words_alike(told)
    names = [*facts, *(_s(row.get("fact")) for row in (*rows, *lately))]
    if fact and fact in map(facts_book.words_alike, names):
        return f"{fact_id} is there, waits for its day or was dropped lately"
    lines = [_s(row.get("told")) for row in (*rows, *lately,
                                             *(row for row in facts.values() if row.get("source") == facts_book.GAME_MASTER))]
    if line and line in map(facts_book.words_alike, lines):
        return "its line was told already, waits for its day or was dropped lately"
    return ""


def wrong(simulation: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
    """Why a fact may not be left for a later day ("" when it may), beside what holds for every fact proposed."""
    days, place = payload.get("after_days"), payload.get("told_at")
    if not isinstance(days, int) or isinstance(days, bool) or not LEAST_DAYS <= days <= MOST_DAYS:
        return f"a later fact comes after {LEAST_DAYS} to {MOST_DAYS} days"
    if not _s(payload.get("told")).strip():
        return "a later fact needs its line"
    if place != HERO and not (isinstance(place, list) and len(place) == 1 and isinstance(place[0], str)
                              and place[0] in _d(_d(_sections.world_model_of(simulation)).get("locations"))):
        return "a later fact is told to the hero, or at one place there is"
    if not cause(simulation, payload.get("because_of")):
        return "its cause is no fact the hero knows as it is, and no quest that is over, with a line of its own"
    if len(waiting(simulation)) >= WAITING_AT_ONCE:
        return f"{WAITING_AT_ONCE} of the game master's facts wait already"
    return ""


def left_for_its_day(simulation: Mapping[str, Any], payload: Mapping[str, Any]) -> LaterFactSet:
    """The row of a proposal :func:`wrong` finds nothing against. The reducer names it."""
    return LaterFactSet(source=facts_book.GAME_MASTER, fact_id=_s(payload.get("fact")), value=payload.get("value", True),
                        due=today(simulation) + int(payload["after_days"]), told=_s(payload.get("told")),
                        because=cause(simulation, payload.get("because_of")), told_at=payload["told_at"])


# -- landing -----------------------------------------------------------------------------------------------------


def due(look: Callable[[], Mapping[str, Any]], day: int) -> Iterator[tuple[str, dict[str, Any], str]]:
    """The game master's rows ``day`` settles, the lowest order first: each with why it is dropped, or "" for the one
    that lands. One lands a day and the others wait; each is asked of the world as those before left it."""
    landed = False
    for identity, row in waiting(look()):
        late = day - int(row.get("due") or 0)
        if late < 0:
            continue
        reason = "too late" if late >= LATE_DAYS else "" if landed else _no_longer(look(), row)
        if reason or not landed:
            landed = landed or not reason
            yield identity, row, reason


def _no_longer(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """Why a row whose day has come is not to be, as the world is by now ("" when it is)."""
    fact_id = _s(row.get("fact"))
    if fact_id in _d(_sections.world_facts_of(simulation)):
        return "contradiction"
    if authored_outcome(simulation, fact_id):
        return "an author's outcome"
    return "a secret in its line" if names_a_secret_here(simulation, _s(row.get("told"))) else ""


__all__ = ["LATE_DAYS", "LEAST_DAYS", "MOST_DAYS", "WAITING_AT_ONCE", "cause", "due", "is_later", "left_for_its_day",
           "quest_line", "told_before", "waiting", "wrong"]
