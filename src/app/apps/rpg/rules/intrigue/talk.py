"""Speaking to somebody as somebody else (stealth-and-intrigue.md, sections 5 and 6): before a line is answered, whoever
is spoken to looks at who is speaking, and everybody who hears a false name looks at it. Pure."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.intrigue import names as N, state as S
from app.apps.rpg.rules.intrigue.looks import Looked, meet
from app.apps.rpg.rules.intrigue.seen_as import disguised
from app.apps.rpg.foundation.state.party_book import person


@dataclass(frozen=True)
class Approach:
    simulation: Mapping[str, Any]
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: str = ""


def _name_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(person(simulation, npc_id).get("name")) or "They"


def _line(simulation: Mapping[str, Any], found: Looked, name: str) -> str:
    """What the player is told of whoever they speak to and hasn't fooled. The others keep it to themselves."""
    who, look = _name_of(simulation, found.npc_id), S.words(simulation, S.look_now(simulation))
    if found.seen == B.KNOWS:
        if name:
            return f"{who} knows the hero, and that their name isn't {name}{', and says so quietly' if found.quiet else ''}."
        return f"{who} sees that it is the hero{' under ' + look if look else ''}{', and keeps it to themself' if found.quiet else ''}."
    if name:
        return f"{who} doesn't believe that the hero's name is {name}."
    return f"{who} sees that something is wrong with how the hero goes, and is wary."


def approach(simulation: Mapping[str, Any], npc_id: str, said: str, given_name: str, true_name: str) -> Approach:
    """The looks of a talk turn: at the look worn, then at a name given in the line. With nothing worn, no name given
    and none ever given to them it returns at once, as before."""
    from app.apps.rpg.rules.crime.record import applied

    if not npc_id or not (given_name or disguised(simulation) or S.looked(simulation, npc_id, B.FACE)):
        return Approach(simulation)
    _, found, changes = meet(simulation, npc_id, told=True)
    after = applied(simulation, changes) if changes else simulation
    given = N.give(after, npc_id, said, given_name, true_name)
    if given.refused:
        return Approach(simulation, refused=given.refused)
    if given.changes:
        after = applied(after, given.changes)
    named = next((one for one in given.looks if one.npc_id == npc_id), None)
    told: list[str] = []
    if found is not None and found.new and not found.fooled:
        told.append(_line(simulation, found, ""))
    if given.name:
        told.append(f"The hero gives their name as {given.name}.")
        if named is not None and not named.fooled:
            told.append(_line(simulation, named, given.name))
    return Approach(_d(after), [*changes, *given.changes], told)
