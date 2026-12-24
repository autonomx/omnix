"""Whose deed a town tells of (stealth-and-intrigue.md, section 9): a word's ``guise`` is the look and the name its
witnesses knew the hero by, and it is the hero's own in a settlement only once the two are tied there. Until then
somebody else has done it, who may be known in the town by the same rule as the hero. Nothing here is stored. Pure."""
from __future__ import annotations

from collections import Counter
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.seen_as import GUISE, Seen, THE_HERO, disguised, seen_as


def guise_of(row: Mapping[str, Any]) -> dict[str, Any]:
    return _d(row.get("guise"))


def _claimed(row: Mapping[str, Any], settlement: str) -> int | None:
    days = [_d(_d(item).get("reach")).get(settlement) for item in _l(row.get("transmissions"))
            if _s(_d(item).get("kind")) == "claimed"]
    return min((day for day in days if isinstance(day, int)), default=None)


def tied_on(simulation: Mapping[str, Any], look: str, settlement: str) -> int | None:
    """The day the hero's name was put to ``look`` in ``settlement``: said there, or written down by the law over it."""
    tied = _d(S.guise(simulation, look).get("tied"))
    if not tied:
        return None
    from app.apps.rpg.rules.crime.law import law_of_row, row_for

    law = law_of_row(row_for(_d(_sections.world_model_of(simulation)), settlement))
    return min((int(tied[key]) for key in {settlement, law} if key and key in tied), default=None)


def hers_since(simulation: Mapping[str, Any], row: Mapping[str, Any], settlement: str, day: int) -> int | None:
    """The day from which ``row`` counts as the hero's in ``settlement``, by ``day``: 0 for a deed done as the hero;
    None while it is somebody else's there. Asked of no settlement, it is the hero's: they know what they did."""
    guise = guise_of(row)
    look = _s(guise.get("look"))
    if not look or not settlement:
        return 0
    if row.get("act") == "rescued":  # good done as somebody else is never moved to the hero (Q-912)
        return None
    days = [when for when in (_claimed(row, settlement), tied_on(simulation, look, settlement)) if when is not None]
    if look == B.FACE and _s(guise.get("name")) not in S.names_of(simulation, B.FACE, settlement):
        days.append(int(row.get("day") or 0))  # nobody there takes the hero's face for that name any more
    since = min(days, default=None)
    return since if since is not None and since <= day else None


def of(whom: Seen, row: Mapping[str, Any]) -> bool:
    """Whether ``row`` tells of ``whom``, a guise, by the look and the name they know it by."""
    guise = guise_of(row)
    return bool(guise) and _s(guise.get("look")) == whom.look and _s(guise.get("name")) == whom.name


def met(simulation: Mapping[str, Any], npc_id: str) -> Seen | None:
    """The guise ``npc_id`` takes the hero for, when they do: whose fame they go by."""
    whom = seen_as(simulation, npc_id) if npc_id and disguised(simulation) else THE_HERO
    return whom if whom.fooled else None


def goes_as(simulation: Mapping[str, Any], settlement: str) -> dict[str, str]:
    """The guise the hero speaks as before a whole town: the look worn, by the name last given in it; {} as themself,
    or in a look that town has the hero's name for."""
    look = S.worn(simulation)
    if not look or tied_on(simulation, look, settlement) is not None:
        return {}
    names = S.names_of(simulation, look)
    return {"look": look, "name": names[-1] if names else ""}


def as_seen_doing(simulation: Mapping[str, Any], witnesses: Sequence[str], *, by: Mapping[str, Seen] | None = None
                  ) -> dict[str, str]:
    """The guise a deed done now goes round under: the look worn, by the name most of its witnesses knew (the lower on
    a tie); with a bare face, the one they all take the hero for. {} for the hero's own. ``by``: whom somebody who was
    not there, a quest's giver, took the hero for."""
    if not witnesses or not (disguised(simulation) or by):
        return {}
    seens = [(by or {}).get(npc) or seen_as(simulation, npc) for npc in witnesses]
    worn = S.worn(simulation) if any(npc not in (by or {}) for npc in witnesses) else ""
    look = worn or (seens[0].look if all(seen.fooled for seen in seens) else "")
    if not look:
        return {}
    names = Counter(seen.name for seen in seens if seen.look == look and seen.name)
    name = min(names, key=lambda one: (-names[one], one)) if names else ""
    return {"look": look, "name": name}


def known_openly(simulation: Mapping[str, Any], look: str, witnesses: Sequence[str]) -> bool:
    """Whether one of ``witnesses`` knows the hero under ``look`` and says so."""
    from app.apps.rpg.rules.intrigue.looks import quiet

    return any(row.get("seen") == B.KNOWS and (row.get("told") is True or not quiet(simulation, npc))
               for npc in witnesses for row in [S.looked(simulation, npc, look)])


def seen_from(guise: Mapping[str, Any]) -> Seen | None:
    """The somebody a stored ``guise`` is, for a reading that asks for one."""
    return Seen(GUISE, _s(guise.get("look")), _s(guise.get("name"))) if guise.get("look") else None


def called(simulation: Mapping[str, Any], row: Mapping[str, Any], *, named: bool) -> str:
    """What a town that takes ``row`` for somebody else's calls its doer: the name, or what they looked like."""
    guise = guise_of(row)
    name = _s(guise.get("name"))
    return name if named and name else _s(row.get("described")) or S.words(simulation, _s(guise.get("look"))) or "someone"


def put_to_the_hero(simulation: Mapping[str, Any], look: str, settlement: str, *, how: str) -> list[StateChange]:
    """The look tied to the hero in ``settlement``, once; a bare face has no look to tie."""
    from app.apps.rpg.rules.intrigue.tie import known_in

    return known_in(simulation, look, settlement, how=how) if look and look != B.FACE else []


__all__ = ["as_seen_doing", "called", "goes_as", "guise_of", "hers_since", "known_openly", "met", "of", "put_to_the_hero",
           "seen_from", "tied_on"]
