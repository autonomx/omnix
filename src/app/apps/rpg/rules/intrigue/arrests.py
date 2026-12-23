"""The arrest of a look (stealth-and-intrigue.md, section 8.1): while the watch has no name for the coat the hero is
stopped in, the arrest reads what the law has against a stranger in it. Paying, going quietly and being beaten take down
the name; breaking away, a bribe and a warning don't. Pure."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import GuiseLooked, StateChange, TakenFor
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R
from app.apps.rpg.rules.intrigue import marks, tie
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.looks import look as look_of, written
from app.apps.rpg.rules.intrigue.seen_as import disguised, fooled


@dataclass(frozen=True)
class Opening:
    """What an arrest opens on: the campaign its fight starts in, the one it reads the record in, what of the same
    resolution those don't hold yet, and what the arrest writes first. ``look``: whom it takes, with no name."""

    base: Mapping[str, Any]
    reads: Mapping[str, Any]
    pending: tuple[StateChange, ...] = ()
    first: list[StateChange] = field(default_factory=list)
    look: str = ""


def opening(simulation: Mapping[str, Any], law_id: str, band: Sequence[str], pending: Sequence[StateChange]) -> Opening:
    """The arrest by ``band``: of the hero, where the law has the look's name or one of the band sees who it is (and
    then the look is tied as it opens), and of the look alone where nobody does."""
    looked = [change for npc in band for change in written(simulation, look_of(simulation, npc))] \
        if S.worn(simulation) else []
    if not band or not tie.unknown_in(simulation, law_id):
        return Opening(simulation, simulation, tuple(pending), [*looked, *_read_out(simulation, looked)] if band else looked)
    worn = S.worn(simulation)
    if any(marks.knows(simulation, npc) for npc in band):
        tied, ties = tie.as_tied(simulation, law_id, worn, how="witness", pending=pending)
        return Opening(tied, tied, tuple(tie.rest(pending)), [*looked, *ties, *_read_out(simulation, looked)])
    base = R.applied(simulation, tie.lawful(pending))
    return Opening(base, tie.reading(base, law_id, worn), tuple(tie.rest(pending)), looked, worn)


def sought_for(simulation: Mapping[str, Any], law_id: str, place_id: str) -> list[dict[str, Any]]:
    """What the watch at ``place_id`` looks for the look worn for: the open cases under it, not yet given up, whose
    notice has come."""
    from app.apps.rpg.rules.crime.tick import sought

    worn = S.worn(simulation)
    if not worn or not tie.unknown_in(simulation, law_id):
        return []
    today = L.today(simulation)
    return [row for row in tie.cases_of(simulation, law_id, worn)
            if sought(simulation, {**row, "guise": {"look": worn}})
            and today >= int(row.get("known_day") or 0) + L.notice_days(simulation, row, place_id)]


def sought_here(simulation: Mapping[str, Any], law_id: str, place_id: str) -> bool:
    return bool(sought_for(simulation, law_id, place_id))


def who_stops(simulation: Mapping[str, Any], law_id: str, place_id: str, guards: Sequence[str], *, wanted: bool
              ) -> list[str]:
    """The guards who stop a hero in a look the law has no name for: all, when one of them knows a hero who is
    ``wanted``, or when it is the look they look for. None when all are taken in by it."""
    if (wanted and any(marks.knows(simulation, npc) for npc in guards)) or sought_here(simulation, law_id, place_id):
        return list(guards)
    return []


def _read_out(simulation: Mapping[str, Any], had: Sequence[StateChange] = ()) -> list[StateChange]:
    """The hero's name read out where they stand: everybody there who took them for somebody else learns it."""
    if not disguised(simulation):
        return []
    from app.apps.rpg.rules.crime.notice import present
    from app.apps.rpg.rules.people_memory import today

    known = {change.npc_id for change in had if isinstance(change, GuiseLooked) and change.seen == B.KNOWS}
    out: list[StateChange] = []
    for npc in sorted(present(simulation).awake):
        if npc in known or not fooled(simulation, npc):
            continue
        out.append(GuiseLooked(npc_id=npc, look=S.look_now(simulation), seen=B.KNOWS, day=today(simulation), told=True))
        if S.taken(simulation, npc):
            out.append(TakenFor(npc_id=npc, gone=True))
    return out


@dataclass(frozen=True)
class Named:
    """An arrest's ending that takes down a name: the campaign once it is written, and what writes it."""

    simulation: Mapping[str, Any]
    changes: list[StateChange]
    hostile: bool = False


def named(simulation: Mapping[str, Any], law_id: str, *, pending: Sequence[StateChange] = (), goods_back: bool = False
          ) -> Named | None:
    """The name put to the look an arrest by ``law_id`` took, before its ending is worked out; ``None`` when it has
    the hero's name already. ``goods_back``: what was stolen in it goes back to its owners with it."""
    from app.apps.rpg.rules.crime.arrest import hostile

    worn = tie.arrest_look(simulation, law_id)
    if not worn:
        return None
    tied, changes = tie.as_tied(simulation, law_id, worn, how="tied", pending=pending)
    if goods_back:
        back = R.settle_property(tied, law_id=law_id)
        tied, changes = R.applied(tied, back), [*changes, *back]
    return Named(tied, [*changes, *_read_out(simulation)], hostile(tied, law_id))


def look_of_fight(combat: Mapping[str, Any]) -> str:
    return _s(combat.get("guise")) if _s(combat.get("law")) else ""


def came_off(simulation: Mapping[str, Any], pending: Sequence[StateChange]) -> list[StateChange]:
    """The look lost in front of the watch that was arresting it: they see who it is."""
    combat = _d(_sections.combat_state_of(simulation))
    law_id, worn = _s(combat.get("law")), look_of_fight(combat)
    if not worn or law_id in tie.tied_to(simulation, worn):
        return []
    return tie.tie(simulation, law_id, worn, how="tied", pending=pending)


def seen_names(simulation: Mapping[str, Any]) -> list[str]:
    """Whom the board and the crier say the watch looks for with no name: the looks sought under the law here."""
    from app.apps.rpg.rules.crime.tick import sought

    law_id = L.law_at(simulation)
    looks = dict.fromkeys(_s(guise.get("look")) for incident, row in sorted(L.cases(simulation, law_id).items())
                          for guise in [R.guise_of(simulation, law_id, incident)] if sought(simulation, {**row, "guise": guise}))
    out = []
    for one in looks:
        words = S.words(simulation, one)
        called = [_s(name) for name in _l(S.guise(simulation, one).get("names")) if _s(name)]
        if words:
            out.append(words + (f", who goes by {' or '.join(called)}" if called else ""))
    return out


__all__ = ["Named", "Opening", "came_off", "look_of_fight", "named", "opening", "seen_names", "sought_here", "who_stops"]
