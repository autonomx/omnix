"""A covered face before a guard on duty (stealth-and-intrigue.md, section 5): it is not accepted there. They ask the
hero to uncover, and ask it too of a coat they are wary of. Taking it off is the ``stealth`` mechanic's; whoever is
still hidden under it on a later turn before them has it drawn off, and the guard sees who it is. Pure."""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import GuiseDropped, GuiseLooked, GuiseMade, StateChange
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.looks import Looked, written

ASKS = "\"Take that off your face. I'll see who I'm talking to.\""


def covered(simulation: Mapping[str, Any]) -> bool:
    return S.guise(simulation, S.worn(simulation)).get("kind") == B.COVERED


def asked(simulation: Mapping[str, Any], applied: Iterable[StateChange]) -> tuple[list[StateChange], list[str]]:
    """The turn's step: the guards on duty where the hero stands now, who can see them."""
    from app.apps.rpg.rules.crime.law import law_at, today, world_of
    from app.apps.rpg.rules.crime.notice import named
    from app.apps.rpg.rules.crime.reach import here_now
    from app.apps.rpg.rules.routines import present_now

    worn, part = S.worn(simulation), S.part_of(simulation)
    if not worn or _d(part.get("hidden")).get("place_id") or _d(_sections.combat_state_of(simulation)).get("active") is True:
        return [], []
    law_id = law_at(simulation)
    here = present_now(simulation)[1]
    guards = [npc for npc in here_now(simulation, law_id) if npc in here] if law_id else []
    now = {change.npc_id for change in applied if isinstance(change, GuiseLooked) and change.look == worn}
    put_on = any(isinstance(change, GuiseMade) and change.look == worn for change in applied)
    row = {npc: S.looked(simulation, npc, worn) for npc in guards}
    if any(row[npc].get("seen") == B.KNOWS for npc in guards):
        return [], []
    world, day = world_of(simulation), today(simulation)
    wary = [npc for npc in guards if row[npc].get("seen") == B.WARY]
    before = [npc for npc in wary if npc not in now and not put_on and int(row[npc].get("day") or 0) == day]
    if before:
        one = before[0]
        seen = [change for npc in guards for change in written(simulation, Looked(npc, B.KNOWS, new=True), told=True)]
        return ([*seen, GuiseDropped(look=worn, reason="uncovered")],
                [f"{named(world, [one])} has asked once. They pull it off you, and see who you are."
                 if covered(simulation) else
                 f"{named(world, [one])} has asked once. They wipe your face with a sleeve, and see who you are."])
    if covered(simulation) and guards and not wary:
        one = guards[0]
        return ([GuiseLooked(npc_id=one, look=worn, seen=B.WARY, day=day)],
                [f"{named(world, [one])} stops you: {ASKS}"])
    fresh = [npc for npc in wary if npc in now] or [npc for npc in wary if int(row[npc].get("day") or 0) != day]
    if fresh:
        again = [] if fresh[0] in now else [GuiseLooked(npc_id=fresh[0], look=worn, seen=B.WARY, day=day)]
        return again, [f"{named(world, [fresh[0]])} isn't satisfied: \"Let me see your face.\""]
    return [], []


def waiting(simulation: Mapping[str, Any]) -> bool:
    """Whether a guard here has asked the hero today to show their face, and still waits for it."""
    from app.apps.rpg.rules.crime.law import law_at, today
    from app.apps.rpg.rules.crime.reach import here_now
    from app.apps.rpg.rules.routines import present_now

    worn, law_id = S.worn(simulation), law_at(simulation)
    if not worn or not law_id or _d(S.part_of(simulation).get("hidden")).get("place_id"):
        return False
    here, day = present_now(simulation)[1], today(simulation)
    rows = [S.looked(simulation, npc, worn) for npc in here_now(simulation, law_id) if npc in here]
    return any(row.get("seen") == B.WARY and int(row.get("day") or 0) == day for row in rows)


def words(simulation: Mapping[str, Any]) -> str:
    """What somebody says who finds a covered face where it has no business."""
    return "\"Show your face, and get out.\"" if covered(simulation) else "\"You've no business in here. Out.\""


__all__ = ["asked", "covered", "waiting", "words"]
