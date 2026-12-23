"""Whether the watch here takes what the hero owes, with a look worn (stealth-and-intrigue.md, section 7): it collects
from the hero, so it has to know whom it stops. Bare-faced it does as before, whatever name was given. Pure."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue import tie as T
from app.apps.rpg.rules.intrigue.looks import look, written


def collects(simulation: Mapping[str, Any]) -> tuple[bool, list[StateChange]]:
    """Whether the hero is known to those who collect here, and the looks this took. The guards on duty now look for
    it: the tick may have changed the watch since the turn's own looks."""
    if not S.worn(simulation):
        return True, []
    from app.apps.rpg.rules.crime.law import law_at
    from app.apps.rpg.rules.crime.reach import here_now
    from app.apps.rpg.rules.routines import hero_location, present_now

    law_id = law_at(simulation, hero_location(simulation))
    if not law_id:
        return False, []
    if law_id in T.tied_to(simulation, S.worn(simulation)):
        return True, []
    about = set(present_now(simulation)[1])
    known, looks = False, []
    for guard in here_now(simulation, law_id):
        if guard not in about:
            continue
        found = look(simulation, guard)
        looks += written(simulation, found, told=found.seen == B.KNOWS and not found.quiet)
        known = known or (found.seen == B.KNOWS and not found.quiet)
    return known, looks


def named(simulation: Mapping[str, Any], looks: list[StateChange]) -> list[StateChange]:
    """What taking the name down does to a look worn: it is that law's from now on, with its cases."""
    from app.apps.rpg.rules.crime.law import law_at
    from app.apps.rpg.rules.crime.record import applied
    from app.apps.rpg.rules.routines import hero_location

    if not S.worn(simulation):
        return []
    law_id = law_at(simulation, hero_location(simulation))
    return T.names_worn(applied(simulation, looks) if looks else simulation, law_id, how="tied") if law_id else []


__all__ = ["collects", "named"]
