"""Who a person takes the hero for (stealth-and-intrigue.md, section 3): ``seen_as``. It stores and rolls nothing; the
looks that change it are ``looks.py``'s. With the part absent it answers after one lookup. Pure."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.rules.intrigue import state as S

SELF, GUISE, COVERED = "self", "guise", "covered"


@dataclass(frozen=True)
class Seen:
    """``kind`` is ``self`` (the hero, known by name or not), ``guise`` (somebody else: this ``look``, by this ``name``
    or none) or ``covered`` (somebody whose face can't be seen)."""

    kind: str = SELF
    look: str = ""
    name: str = ""

    @property
    def fooled(self) -> bool:
        return self.kind != SELF

    @property
    def token(self) -> str:
        """The same for the same somebody: what two people who should agree on whom they met compare."""
        return f"{self.look}|{self.name}" if self.fooled else SELF


THE_HERO = Seen()


def takes_part_with(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether ``npc_id`` is a member of an undertaking the hero takes part in, or left after they had: they know whom
    they took in. Somebody only ``invited``, or shut out, isn't known by it."""
    from app.apps.rpg.foundation.state.undertakings_book import LIVE

    for row in _d(_d(_sections.undertakings_of(simulation)).get(LIVE)).values():
        hero = _d(_d(row).get("hero"))
        part = _s(hero.get("part"))
        was = any(_s(_d(one).get("move")) in ("ask_in", "talk_out", "join", "advise") or _d(one).get("with")
                  for one in _l(hero.get("did")))
        if part == "taking_part" or (part == "left" and was):
            if any(_s(_d(one).get("npc_id")) == npc_id and _d(one).get("in") is not False
                   for one in _l(_d(row).get("members"))):
                return True
    return False


def knows_whom(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Section 3's first step: they travel with the hero or act with them, so no look hides the hero from them."""
    from app.apps.rpg.rules.routines import with_hero

    return npc_id in with_hero(simulation) or takes_part_with(simulation, npc_id)


def coat_known(simulation: Mapping[str, Any], npc_id: str, look: str) -> bool:
    """Whether ``npc_id`` is of a watch whose law has the hero's name for ``look`` (section 8)."""
    tied = _d(S.guise(simulation, look).get("tied"))
    if not tied:
        return False
    from app.apps.rpg.rules.crime.law import law_of_guard

    return law_of_guard(_d(_sections.world_model_of(simulation)), npc_id) in tied


def seen_as(simulation: Mapping[str, Any], npc_id: str) -> Seen:
    """Whom ``npc_id`` takes the hero for as the hero goes now."""
    part = S.part_of(simulation)
    if not part or not npc_id:
        return THE_HERO
    look, row = S.worn(simulation), S.taken(simulation, npc_id)
    if not look and _s(row.get("look")) != B.FACE:
        return THE_HERO
    if knows_whom(simulation, npc_id):
        return THE_HERO
    if not look:
        return Seen(GUISE, B.FACE, _s(row.get("name")))
    if S.looked(simulation, npc_id, look).get("seen") == B.KNOWS or coat_known(simulation, npc_id, look):
        return THE_HERO
    name = _s(row.get("name")) if _s(row.get("look")) == look else ""
    kind = COVERED if S.guise(simulation, look).get("kind") == B.COVERED and not name else GUISE
    return Seen(kind, look, name)


def seen_in(simulation: Mapping[str, Any], npc_id: str, look: str, name: str = "") -> Seen:
    """Whom ``npc_id`` took the hero for in ``look``, by ``name``, whatever is worn now: a quest's giver, of the one
    they gave it to (section 7, "A quest's end"). The hero for a quest given to the hero, or once they have found that
    look out."""
    if not look or knows_whom(simulation, npc_id):
        return THE_HERO
    row = S.looked(simulation, npc_id, look)
    if row.get("seen") == B.KNOWS or _d(row.get("names")).get(name) == B.KNOWS or coat_known(simulation, npc_id, look):
        return THE_HERO
    kind = COVERED if S.guise(simulation, look).get("kind") == B.COVERED and not name else GUISE
    return Seen(kind, look, name)


def fooled(simulation: Mapping[str, Any], npc_id: str) -> bool:
    return seen_as(simulation, npc_id).fooled


def disguised(simulation: Mapping[str, Any]) -> bool:
    """Whether anybody at all may take the hero for somebody else now: a look is worn, or a name was given barefaced."""
    part = S.part_of(simulation)
    return bool(part) and bool(S.worn(simulation) or part.get(B.FACE))
