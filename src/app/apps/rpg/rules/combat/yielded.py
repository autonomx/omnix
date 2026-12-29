"""People who yielded in a fight the hero won, and what becomes of them (docs/rpg/design/party.md, 2; Q-182). Pure.

A person beaten yields, alive (combat.md). After the fight, the hero may **finish** one, but only when the player asks
for it in words: an attack named at them once the fight is over (``fight`` hands it here). Letting them go is the
default: the first later turn that does anything but talk lets every one still unsettled go (``let_go``, a consequence
step, before witnessing). A card lets one of them go by choice (``spare``; conduct-and-character.md, 3), and the others
wait. A new fight writes over the last one's record, so ``fight`` settles who is left before it opens (``left_over``).
Each is settled once (``YieldedSettled``, on the fight's record).

Finishing is an attack on a yielded person. The person dies (``PersonFinished``; nowhere from then on), the people
present and awake see it and think less of the hero, as they do an attack, and remember it (``people_memory.witnessed``);
members judge it as the ``finished`` deed (against ``mercy`` and ``law``), and letting go as ``spared`` (for
``mercy``, ``rules/party/deeds.py``). Where a watch is on duty, it comes, as for a threat gone wrong
(``rules/crime/watch.called_watch``).
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.reads import people_of
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    CombatAdvanced,
    CombatEnded,
    DialogueExchanged,
    LocationChanged,
    PersonFinished,
    PresenceChanged,
    RegardChanged,
    StateChange,
    YieldedSettled,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.crime import notice
from app.apps.rpg.rules.crime.acts import killing
from app.apps.rpg.rules.crime.law import law_at
from app.apps.rpg.rules.crime.wanted import lawful_target
from app.apps.rpg.rules.noticing import deciders

FINISH_MINUTES = SPARE_MINUTES = 1
WON = "enemy_side_defeated"


def yielded(simulation: Mapping[str, Any]) -> list[str]:
    """The people who yielded in the fight the hero last won, not yet finished or let go, in the fight's order."""
    combat = _d(_sections.combat_state_of(simulation))
    if combat.get("active") is True or _s(combat.get("ended_reason")) != WON:
        return []
    settled = _d(combat.get("settled"))
    people = people_of(simulation)
    found = []
    for row in map(_d, _d(combat.get("participants")).values()):
        npc_id = _s(row.get("npc_id"))
        if (_s(row.get("side")) == "enemy" and _s(row.get("kind")) == "person"
                and (int(row.get("hp") or 0) <= 0 or _s(row.get("status")) == "yielded")  # beaten, or surrendered
                and npc_id and npc_id not in settled and npc_id in people
                and _d(people.get(npc_id)).get("dead") is not True):
            found.append(npc_id)
    return found


def left_standing(simulation: Mapping[str, Any]) -> list[str]:
    """The people the hero's last fight left standing, neither beaten nor yielded: a danger, unless the hero had
    attacked or threatened them first (conduct-and-character.md, 3)."""
    combat = _d(_sections.combat_state_of(simulation))
    if combat.get("active") is True or not combat.get("ended_reason"):
        return []
    settled = _d(combat.get("settled"))
    return [_s(row.get("npc_id")) for row in map(_d, _d(combat.get("participants")).values())
            if _s(row.get("side")) == "enemy" and _s(row.get("kind")) == "person" and row.get("npc_id")
            and int(row.get("hp") or 0) > 0 and _s(row.get("status")) != "yielded"
            and _s(row.get("npc_id")) not in settled]


def finish(simulation: Mapping[str, Any], npc_id: str, *, turn_key: str) -> tuple[list[StateChange], list[str], int]:
    """The hero finishes ``npc_id``, who yielded and is here (``yielded`` and present): the changes, the lines, and
    the minutes it takes (more when the watch comes)."""
    from app.apps.rpg.rules.crime.watch import called_watch

    people = people_of(simulation)
    name = _s(_d(people.get(npc_id)).get("name")) or "them"
    at, present = routines.present_now(simulation)
    party = set(routines.companions(simulation))
    crime = killing(simulation, npc_id, turn_key=turn_key)  # where a law holds (crime-and-law.md, 5)
    # Whoever slept through it saw nothing; where it is a crime, it woke them (``noticing.onlookers``).
    woken = deciders(crime[0]) if crime and isinstance(crime[0], ActCommitted) else set()
    asleep = set(notice.present(simulation).sleepers) - woken
    changes: list[StateChange] = [
        YieldedSettled(npc_id=npc_id, finished=True),
        PersonFinished(npc_id=npc_id, name=name),
        PresenceChanged(location_id=at, present_npc_ids=tuple(other for other in present if other != npc_id)),
        # Seen as an attack is (combat.md): whoever is awake thinks less of the hero; members judge it as a deed.
        *(RegardChanged(npc_id=other, name=_s(_d(people.get(other)).get("name")) or other, delta=_witness_regard(),
                        reason="saw_an_attack")
          for other in present if other != npc_id and other not in party and other not in asleep and other in people),
    ]
    lines = [f"You finish {name}, who had yielded."]
    changes += crime

    if lawful_target(simulation, npc_id, _law_here(simulation)):  # wanted dead or alive here: the watch won't come
        return changes, lines, FINISH_MINUTES
    watched = called_watch(simulation, npc_id, turn_key=turn_key, source="finished", pending=tuple(changes))
    if watched is None:
        return changes, lines, FINISH_MINUTES
    more, said, minutes = watched
    return [*changes, *more], [*lines, *said], FINISH_MINUTES + minutes


def _law_here(simulation: Mapping[str, Any]) -> str:
    return law_at(simulation)


def _witness_regard() -> int:
    from app.apps.rpg.rules.combat.fight import WITNESS_REGARD

    return WITNESS_REGARD


def spare(simulation: Mapping[str, Any], npc_id: str) -> tuple[list[StateChange], list[str], int] | None:
    """The hero lets ``npc_id`` go, by choice, and only them: the changes, the lines and the minutes; ``None`` when
    they haven't yielded, or aren't here."""
    if npc_id not in yielded(simulation) or npc_id not in routines.present_now(simulation)[1]:
        return None
    return [YieldedSettled(npc_id=npc_id, chosen=True)], [_let_go_line(simulation, [npc_id])], SPARE_MINUTES


def spare_all(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str], int] | None:
    """Everyone here who yielded let go at once, by choice; ``None`` when no one waits."""
    here = routines.present_now(simulation)[1]
    waiting = [npc_id for npc_id in yielded(simulation) if npc_id in here]
    if not waiting:
        return None
    return ([YieldedSettled(npc_id=npc_id, chosen=True) for npc_id in waiting], [_let_go_line(simulation, waiting)],
            SPARE_MINUTES)


def spared_in_words(simulation: Mapping[str, Any], text: str) -> str | None:
    """Whom a line lets go of those who yielded ("I let Marit go", "I spare them"): an id, "" for all of them, or
    ``None`` when the line is about something else. Their card's own words, typed, are read the same."""
    waiting = yielded(simulation)
    said = _SPARES.fullmatch(text.strip()) if waiting else None
    if said is None:
        return None
    whom = (said["let"] or said["spare"]).casefold().strip()
    if whom in _ALL_OF_THEM:
        return "" if len(waiting) > 1 else waiting[0]
    people = people_of(simulation)
    called = {npc_id: _s(_d(people.get(npc_id)).get("name")).casefold() for npc_id in waiting}
    return next((npc_id for npc_id, name in called.items() if whom == name or whom in name.split()), None)


_ALL_OF_THEM = frozenset({"them", "him", "her", "both", "both of them", "them both", "them all", "all of them",
                          "everyone", "the others", "the rest"})
_SPARES = re.compile(r"(?:(?:i|we)(?:'ll)?\s+)?(?:will\s+)?(?:let\s+(?P<let>[^,.;!?]+?)\s+(?:go|live|leave|walk(?:\s+away)?|be)(?:\s+free)?"
                     r"|(?:spare|release|free)\s+(?P<spare>[^,.;!?]+?)"
                     r"(?:,?\s+and\s+let\s+(?:him|her|them)\s+(?:go|live|leave|walk(?:\s+away)?))?)\s*[.!]*", re.IGNORECASE)


def left_over(simulation: Mapping[str, Any], *, but: Sequence[str] = ()) -> tuple[list[StateChange], list[str]]:
    """Whoever yielded and is still unsettled as another fight opens: walked on from. ``but``: settled already by the
    same answer, or the one the new fight is about."""
    waiting = [npc_id for npc_id in yielded(simulation) if npc_id not in but]
    return ([YieldedSettled(npc_id=npc_id) for npc_id in waiting],
            [_let_go_line(simulation, waiting)] if waiting else [])


def settled_in(changes: Sequence[StateChange]) -> list[str]:
    """Whom ``changes`` settle already."""
    return [change.npc_id for change in changes if isinstance(change, YieldedSettled)]


def _let_go_line(simulation: Mapping[str, Any], npc_ids: Sequence[str]) -> str:
    people = people_of(simulation)
    names = [_s(_d(people.get(npc_id)).get("name")) or "them" for npc_id in npc_ids]
    told = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return f"You let {told} go."


def let_go(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """Everyone still unsettled who yielded is let go by a turn that did something else (a consequence step): not
    the turn the fight ended (the hero has not yet had a word), not one that finished someone, and not one of words
    alone: asking them something, or asking somebody what to do with them, leaves them waiting while the hero stays."""
    if any(isinstance(change, (CombatEnded, YieldedSettled)) or (
            isinstance(change, CombatAdvanced) and _d(change.combat_state).get("active") is False)
           for change in applied):
        return [], []
    if (any(isinstance(change, DialogueExchanged) for change in applied)
            and not any(isinstance(change, LocationChanged) for change in applied)):
        return [], []
    return left_over(simulation)


__all__ = ["FINISH_MINUTES", "SPARE_MINUTES", "finish", "left_over", "left_standing", "let_go", "settled_in", "spare", "spare_all",
           "spared_in_words",
           "yielded"]
