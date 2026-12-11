"""People who yielded in a fight the hero won, and what becomes of them (docs/rpg/design/party.md, 2; Q-182). Pure.

A person beaten yields, alive (combat.md). After the fight, the hero may **finish** one, but only when the player asks
for it in words: an attack named at them once the fight is over (``fight`` hands it here). Letting them go is the
default: the first later turn that does anything else lets every one still unsettled go (``let_go``, a consequence
step, before witnessing). Each is settled once (``YieldedSettled``, on the fight's record).

Finishing is an attack on a yielded person. The person dies (``PersonFinished``; nowhere from then on), the people
present see it and think less of the hero, as they do an attack, and remember it (``people_memory.witnessed``);
members judge it as the ``finished`` deed (against ``mercy`` and ``law``), and letting go as ``spared`` (for
``mercy``, ``rules/party/deeds.py``). Where a watch is on duty, it comes, as for a threat gone wrong
(``rules/dialogue/threats.called_watch``).
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    CombatAdvanced,
    CombatEnded,
    PersonFinished,
    PresenceChanged,
    RegardChanged,
    StateChange,
    YieldedSettled,
)
from app.apps.rpg.rules import routines

FINISH_MINUTES = 1
WON = "enemy_side_defeated"


def yielded(simulation: Mapping[str, Any]) -> list[str]:
    """The people who yielded in the fight the hero last won, not yet finished or let go, in the fight's order."""
    combat = _d(_sections.combat_state_of(simulation))
    if combat.get("active") is True or _s(combat.get("ended_reason")) != WON:
        return []
    settled = _d(combat.get("settled"))
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    found = []
    for row in map(_d, _d(combat.get("participants")).values()):
        npc_id = _s(row.get("npc_id"))
        if (_s(row.get("side")) == "enemy" and _s(row.get("kind")) == "person"
                and (int(row.get("hp") or 0) <= 0 or _s(row.get("status")) == "yielded")  # beaten, or surrendered
                and npc_id and npc_id not in settled and npc_id in people
                and _d(people.get(npc_id)).get("dead") is not True):
            found.append(npc_id)
    return found


def finish(simulation: Mapping[str, Any], npc_id: str, *, turn_key: str) -> tuple[list[StateChange], list[str], int]:
    """The hero finishes ``npc_id``, who yielded and is here (``yielded`` and present): the changes, the lines, and
    the minutes it takes (more when the watch comes)."""
    from app.apps.rpg.rules.dialogue.threats import called_watch

    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    name = _s(_d(people.get(npc_id)).get("name")) or "them"
    at, present = routines.present_now(simulation)
    party = set(routines.companions(simulation))
    changes: list[StateChange] = [
        YieldedSettled(npc_id=npc_id, finished=True),
        PersonFinished(npc_id=npc_id, name=name),
        PresenceChanged(location_id=at, present_npc_ids=tuple(other for other in present if other != npc_id)),
        # Seen as an attack is (combat.md): bystanders think less of the hero; members judge it as a deed instead.
        *(RegardChanged(npc_id=other, name=_s(_d(people.get(other)).get("name")) or other, delta=_witness_regard(),
                        reason="saw_an_attack")
          for other in present if other != npc_id and other not in party and other in people),
    ]
    lines = [f"You finish {name}, who had yielded."]
    from app.apps.rpg.rules.crime.acts import killing

    changes += killing(simulation, npc_id, turn_key=turn_key)  # the crime, where a law holds (crime-and-law.md, 5)
    from app.apps.rpg.rules.crime.wanted import lawful_target

    if lawful_target(simulation, npc_id, _law_here(simulation)):  # wanted dead or alive here: the watch won't come
        return changes, lines, FINISH_MINUTES
    watched = called_watch(simulation, npc_id, turn_key=turn_key, source="finished", pending=tuple(changes))
    if watched is None:
        return changes, lines, FINISH_MINUTES
    more, said, minutes = watched
    return [*changes, *more], [*lines, *said], FINISH_MINUTES + minutes


def _law_here(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.crime.law import law_at

    return law_at(simulation)


def _witness_regard() -> int:
    from app.apps.rpg.rules.combat.fight import WITNESS_REGARD

    return WITNESS_REGARD


def let_go(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """Everyone still unsettled who yielded is let go by a turn that did something else (a consequence step): not
    the turn the fight ended (the hero has not yet had a word), and not one that finished someone."""
    if any(isinstance(change, (CombatEnded, YieldedSettled)) or (
            isinstance(change, CombatAdvanced) and _d(change.combat_state).get("active") is False)
           for change in applied):
        return [], []
    waiting = yielded(simulation)
    if not waiting:
        return [], []
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    names = [_s(_d(people.get(npc_id)).get("name")) or "them" for npc_id in waiting]
    told = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return [YieldedSettled(npc_id=npc_id) for npc_id in waiting], [f"You let {told} go."]


__all__ = ["FINISH_MINUTES", "finish", "let_go", "yielded"]
