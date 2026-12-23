"""The turn's one reading of whom each person took the hero for (stealth-and-intrigue.md, section 7): made once, of the
campaign as the action left it and before the world's tick moves anyone, and handed to every step that follows. Only
somebody who shows the hero that they know them (``as_seen.shown``) is changed in it. Pure."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.seen_as import coat_known, disguised, knows_whom, seen_as


@dataclass(frozen=True)
class Taken:
    """Whom somebody shows that they take the hero for: the hero (no ``look``), or a guise. ``knew``: they have seen
    through it and haven't shown it, which nobody is told."""

    look: str = ""
    name: str = ""
    knew: bool = False

    @property
    def openly(self) -> bool:
        return not self.look

    @property
    def guise(self) -> dict[str, str]:
        return {"look": self.look, "name": self.name} if self.look else {}


THE_HERO = Taken()


def heard(simulation: Mapping[str, Any], npc_id: str, look: str) -> str:
    """The last of a look's names that ``npc_id`` was given, believed or not."""
    row = S.taken(simulation, npc_id)
    if _s(row.get("look")) == look and _s(row.get("name")):
        return _s(row.get("name"))
    given = _d(S.looked(simulation, npc_id, look).get("names"))
    names = S.names_of(simulation, look, S.here(simulation) if look == B.FACE else "")
    last = next((name for name in reversed(names) if name in given), "")
    if last or look != B.FACE:
        return last
    return max(given, key=lambda name: (len(name), name), default="")  # kept by them alone: nobody believed it, or not here


def in_look(simulation: Mapping[str, Any], npc_id: str, look: str, name: str = "") -> Taken:
    """Whom ``npc_id`` shows that they took the hero for in ``look``, by ``name``, whatever is worn now: a quest's giver,
    of whoever they gave it to (section 7, "A quest's end")."""
    if look in ("", B.HERO) or knows_whom(simulation, npc_id) or coat_known(simulation, npc_id, look):
        return THE_HERO
    row = S.looked(simulation, npc_id, look)
    if row.get("seen") == B.KNOWS or _d(row.get("names")).get(name) == B.KNOWS:
        return THE_HERO if row.get("told") or look == B.FACE else Taken(look, name, knew=True)
    return Taken(look, name)


def whom_of(simulation: Mapping[str, Any], npc_id: str) -> Taken:
    """Whom ``npc_id`` shows that they take the hero for, as the hero goes now."""
    if not npc_id or not disguised(simulation) or knows_whom(simulation, npc_id):
        return THE_HERO
    look = S.worn(simulation)
    if not look:
        whom = seen_as(simulation, npc_id)
        return Taken(whom.look, whom.name) if whom.fooled else THE_HERO
    if coat_known(simulation, npc_id, look):
        return THE_HERO
    row = S.looked(simulation, npc_id, look)
    if row.get("seen") == B.KNOWS:
        return THE_HERO if row.get("told") else Taken(look, heard(simulation, npc_id, look), knew=True)
    return Taken(look, seen_as(simulation, npc_id).name)


@dataclass
class Reading:
    """Whom each person took the hero for as the action left them, and who was ``present`` then."""

    disguised: bool = False
    present: frozenset[str] = frozenset()
    whom: dict[str, Taken] = field(default_factory=dict)

    def of(self, simulation: Mapping[str, Any], npc_id: str) -> Taken:
        """Somebody who wasn't there is asked now: nothing about them has changed since."""
        if not self.disguised:
            return THE_HERO
        if npc_id not in self.whom:
            self.whom[npc_id] = whom_of(simulation, npc_id)
        return self.whom[npc_id]


def read(simulation: Mapping[str, Any]) -> Reading:
    """The reading, taken at once: the campaign is changed in place after it."""
    from app.apps.rpg.rules.crime.notice import present

    if not S.part_of(simulation):
        return Reading()
    here = present(simulation)
    there = frozenset([*here.awake, *here.sleepers])
    if not disguised(simulation):
        return Reading(present=there)
    part = S.part_of(simulation)
    who = {*there, *_d(part.get("taken")), *_d(_d(part.get("looks")).get(S.look_now(simulation)))}
    return Reading(True, there, {npc: whom_of(simulation, npc) for npc in sorted(who) if npc})


def went(simulation: Mapping[str, Any], npc_id: str) -> dict[str, str]:
    """How the hero went to ``npc_id``, kept on what a speaker is later told of (section 16): the look worn, or ``face``
    where they were given a false name, and that name; {} for a bare face under the hero's own. It says nothing of what
    they made of it, so the browser may have it."""
    if not disguised(simulation) or not npc_id:
        return {}
    look = S.worn(simulation)
    name = heard(simulation, npc_id, look or B.FACE)
    if look:
        return {"look": look, "name": name}
    return {"look": B.FACE, "name": name} if name else {}


__all__ = ["Reading", "THE_HERO", "Taken", "heard", "in_look", "read", "went", "whom_of"]
