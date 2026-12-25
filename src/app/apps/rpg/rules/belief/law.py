"""The sacred and the law (belief-and-culture.md, sections 9 and 10.1): readings crime, encounters and the rite
mechanic take. Belief keeps no crime ledger; it says where a creed's law holds and where sanctuary does.

**Sacred law** holds at an observance place where its law authority (politics' ``law`` authority) is a polity whose
``creed`` is the place's creed and whose kit is ``theocratic`` or ``sect``, or where a decided ``sacred_law`` policy
there names the creed. There theft from the place, violence in it and killing in it (where its creed holds the
taboo) are the act's own offence marked ``sacred`` (``sacred_act``): severity +1 (at most 5), the fine × 3 ÷ 2.

**Sanctuary** is honoured where sacred law holds or the law authority's polity block says ``honours_sanctuary``, at
a place of a creed with ``sanctuary``. ``sanctuary_held`` is true while the hero's row holds, the hero is at that
place and ``minute`` is before its ``until``: crime's arrest and every attacker wait outside.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s

from app.apps.rpg.foundation.state import belief_record as S
from . import world as W
from app.apps.rpg.foundation.state.law_book import BOUNTY_HUNTERS as HUNTERS
from app.apps.rpg.foundation.state.authorities import law_authority_of, nearest_policy as _nearest

KILL, VIOLENCE, THEFT = W.SACRED_PLACE_TABOOS
SACRED_KINDS = {"theft": THEFT, "pickpocket": THEFT, "cheat": THEFT, "assault": VIOLENCE, "killing": KILL}
SACRED_KITS = ("theocratic", "sect")
SANCTUARY_DAYS = 7
COOLDOWN_DAYS = 30
MINUTES_PER_DAY = 1440


def _polity_at(simulation: Mapping[str, Any], place: str) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import politics_book as P

    polity_id = law_authority_of(simulation, place) if P.has_politics(simulation) else ""
    return P.polity(simulation, polity_id) if polity_id else {}


def sacred_law(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether a creed's law holds at ``place`` (section 9): an observance place under a polity of its creed with a
    theocratic or sect kit, or a decided ``sacred_law`` policy there naming the creed."""
    creed_id = W.creed_at(simulation, place) if place else ""
    if not creed_id:
        return False
    polity = _polity_at(simulation, place)
    if _s(polity.get("creed")) == creed_id and _s(polity.get("kit")) in SACRED_KITS:
        return True

    return _s(_nearest(simulation, place, "sacred_law")) == creed_id


def sacred_act(simulation: Mapping[str, Any], kind: str, place: str) -> bool:
    """Whether an act of ``kind`` at ``place`` is a sacred offence: theft, violence or killing at an observance place
    whose creed holds that taboo, under sacred law (Q-475). Never under the Light setting (section 16)."""
    if not W.judging_on(simulation):
        return False
    taboo = SACRED_KINDS.get(kind)
    creed_id = W.creed_at(simulation, place) if taboo and place else ""
    if not creed_id or taboo not in [_s(item) for item in W.creed(simulation, creed_id).get("taboos") or ()]:
        return False
    return sacred_law(simulation, place)


def honours_sanctuary(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether ``place`` gives sanctuary at all: an observance place of a creed with ``sanctuary`` whose law authority
    honours it (sacred law, or its polity block's ``honours_sanctuary``)."""
    creed_id = W.creed_at(simulation, place) if place else ""
    if not creed_id or W.creed(simulation, creed_id).get("sanctuary") is not True:
        return False
    return sacred_law(simulation, place) or _polity_at(simulation, place).get("honours_sanctuary") is True


def sanctuary_held(simulation: Mapping[str, Any], place: str, minute: int) -> bool:
    """Whether the hero is in sanctuary at ``place`` at ``minute`` (the minute the law or an attacker acts)."""
    from app.apps.rpg.rules.routines import hero_location

    row = S.sanctuary(simulation)
    until = row.get("until")
    return (bool(row) and bool(place) and _s(row.get("place")) == place and hero_location(simulation) == place
            and isinstance(until, int) and int(minute) < until)


def _hostile_here(simulation: Mapping[str, Any], place: str) -> bool:
    """An open hostile encounter at ``place`` (bandits, bounty hunters, an enemy party; never traders or onlookers)."""
    from app.apps.rpg.rules.wayside import encounter_of

    row = encounter_of(simulation)
    return (bool(row) and _s(row.get("place")) == place
            and (_s(row.get("kind")) in ("hostile", HUNTERS) or _s(row.get("shape")) == "hostile"))


def sanctuary_refused(simulation: Mapping[str, Any], place: str, minute: int) -> str:
    """Why the hero cannot take sanctuary at ``place`` now ("" when they can, section 10.1)."""
    from app.apps.rpg.foundation.safe_values import safe_dict as _d
    from app.apps.rpg.foundation.state import access as _sections

    if not honours_sanctuary(simulation, place):
        return "This place gives no sanctuary."
    if S.sanctuary(simulation):
        return "You are in sanctuary already."
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return "Not in the middle of a fight."
    if _hostile_here(simulation, place):
        return "Not with enemies upon you here."
    until = S.cooldowns(simulation).get(place)
    if isinstance(until, int) and int(minute) < until:
        return "This place will not give you sanctuary again so soon."
    creed_id = W.creed_at(simulation, place)
    if _profaned_here(simulation, creed_id, place):
        return "You profaned this place, and are not forgiven."
    return ""


def _profaned_here(simulation: Mapping[str, Any], creed_id: str, place: str) -> bool:
    """An unforgiven ``profaned`` word of the hero's against ``creed_id`` made at ``place``."""
    from app.apps.rpg.foundation.state import word_book as WS

    through = S.forgiven_through(simulation, creed_id)
    for row in WS.words(simulation).values():
        belief = row.get("belief") if isinstance(row, Mapping) else None
        if (not isinstance(belief, Mapping) or _s(row.get("act")) != "profaned" or _s(row.get("actor")) != WS.HERO
                or _s(row.get("place")) != place):
            continue
        if not any(_s(item.get("kind")) == "creed" and _s(item.get("id")) == creed_id  # a culture may share the id
                   for item in belief.get("violations") or () if isinstance(item, Mapping)):
            continue
        if through is None or int(row.get("minute") or 0) > through:
            return True
    return False


__all__ = ["COOLDOWN_DAYS", "SACRED_KINDS", "SACRED_KITS", "SANCTUARY_DAYS", "honours_sanctuary", "sacred_act",
           "sacred_law", "sanctuary_held", "sanctuary_refused"]
