"""Who changes today (docs/rpg/design/conduct-and-character.md, section 6: "How rare", Q-849, Q-860). Pure.

``character_day`` runs last in the world's day (``session/turn/world_tick._undertakings_day``). It looks at each event
noted before this turn once: most leave no mark and are done with. What does goes into one list with what waits
already, the patterns of people's own acts, and the companions ready to follow the hero's example, the gravest first,
so that who changes never depends on which part of the code runs first. In each settlement the first whose year is free
changes, and that uses the settlement's quarter; the rest wait, one event each, or are asked again tomorrow (the
hero's example, whose tally stays).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import character_book as B
from app.apps.rpg.foundation.state.changes import CharacterChanged, CharacterNoted, StateChange
from app.apps.rpg.rules.character import now as N
from app.apps.rpg.rules.character import table as T


@dataclass(frozen=True)
class Candidate:
    """Something that could change ``person`` today; ``event_id`` is empty for the hero's example."""

    event: str
    person: str
    day: int
    moves: tuple[N.Move, ...]
    event_id: str = ""
    waits: bool = False
    because: Mapping[str, str] = field(default_factory=dict)

    @property
    def order(self) -> tuple[int, int, str, str]:
        return (-T.GRAVITY.get(self.event, 0), self.day, self.person, self.event_id)


def character_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The day's changes of character, and what becomes of the events held."""
    from app.apps.rpg.rules.character.company import ready
    from app.apps.rpg.rules.settings import people_change

    part = N.part(simulation)
    if people_change(simulation) == "off":  # nothing new; what has changed stays (Q-807)
        return [CharacterNoted(day=day, emptied=True)] if part.get(B.EVENTS) or part.get(B.CRIMES) else []
    found, gone = _looked_at(simulation, day, _d(part.get(B.EVENTS)))
    by_place: dict[str, list[Candidate]] = {}
    for candidate in sorted([*found, *ready(simulation, day)], key=lambda one: one.order):
        by_place.setdefault(N.settlement_of(simulation, candidate.person), []).append(candidate)
    made: list[StateChange] = []
    waits: list[str] = []
    for settlement, candidates in sorted(by_place.items()):
        changed: set[str] = set()  # whose year is used today; everyone's year is their own where there is no settlement
        free = not settlement or N.quarter_free(simulation, settlement, day)
        waiting: set[str] = set()
        for one in candidates:
            if free and one.person not in changed and N.year_free(simulation, one.person, day):
                change = _change(simulation, one, day)
                if change is not None:
                    made.append(change)
                    changed.add(one.person)
                    free = not settlement
                    if one.event_id:
                        gone.append(one.event_id)
                    continue
            if not one.event_id:
                continue
            if one.person in waiting:  # one waits for each person: the gravest, and of two alike the older
                gone.append(one.event_id)
                continue
            waiting.add(one.person)
            if not one.waits:
                waits.append(one.event_id)
    if gone or waits:
        made.append(CharacterNoted(day=day, gone=sorted(gone), waits=sorted(waits)))
    return made


def _looked_at(simulation: Mapping[str, Any], day: int, events: Mapping[str, Any]) -> tuple[list[Candidate], list[str]]:
    """What may still change someone, of the events held, and those done with. In the order of their ids, since a
    campaign's document keeps none of its own."""
    found: list[Candidate] = []
    gone: list[str] = []
    for event_id, raw in sorted(events.items()):
        row = _d(raw)
        event, person = _s(row.get("event")), _s(row.get("person"))
        moves = _moves(simulation, event, person)
        waits = row.get("waits") is True
        if (not moves or day - int(row.get("learned") or 0) >= T.WAITS_DAYS
                or not waits and event != T.OWN_ACTS and not _leaves_a_mark(simulation, event_id, row)):
            gone.append(event_id)
            continue
        because = {key: _s(row.get(key)) for key in ("event", "cause", "of", "tie", "look", "name")
                   if _s(row.get(key))}
        found.append(Candidate(event, person, int(row.get("day") or 0), moves, event_id, waits, because))
    return found, gone


def _moves(simulation: Mapping[str, Any], event: str, person: str) -> tuple[N.Move, ...]:
    """What the event could still change in them as they are now; nothing for whom nothing may change."""
    if not N.may_change(simulation, person):
        return ()
    if event == T.OWN_ACTS:  # for gain, or against the law for someone who is for gain already
        return tuple(N.offered(N.person(simulation, person), T.OWN_MOVES)[:1])
    return tuple(N.offered(N.person(simulation, person), T.MOVES.get(event, ())))


def _seed(simulation: Mapping[str, Any]) -> int:
    return int(_sections.rng_seed_of(simulation) or 0) % 2**64


def _leaves_a_mark(simulation: Mapping[str, Any], event_id: str, row: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.settings import people_change

    one_in = T.NEAR_IN if row.get("tie") in T.NEAR else T.LEAVES_A_MARK_IN
    if people_change(simulation) == "rare":
        one_in *= T.RARE_TIMES
    return rng_for(_seed(simulation), 0, "character:leaves_mark", stable_sub_index(event_id)).randrange(one_in) == 0


def _change(simulation: Mapping[str, Any], one: Candidate, day: int) -> CharacterChanged | None:
    rng = rng_for(_seed(simulation), day, "character:which", stable_sub_index(one.event_id or one.person))
    return N.made(simulation, one.person, rng.choice(one.moves), one.because, day, swayed=one.event == T.EXAMPLE)


__all__ = ["Candidate", "character_day"]
