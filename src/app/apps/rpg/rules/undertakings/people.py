"""Who belongs where, and who is never picked (docs/rpg/design/undertakings.md, section 4). Pure.

A settlement is a place's ``land.settlement``; a person, or a place outside any, belongs to the nearest one by road
(``word/reputation.person_settlement``). Someone with no settlement in reach starts nothing.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import (
    access as _sections, arc_book as threads, law_book as _law, politics_book as politics,
)
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.rules import broker_world as brokers, routines
from app.apps.rpg.rules.crime.law import law_of_guard
from app.apps.rpg.rules.crime.wanted import wanted
from app.apps.rpg.rules.health.sick import unwell
from app.apps.rpg.rules.intrigue import captives
from app.apps.rpg.rules.politics.sitting import SEAT_KINDS

if TYPE_CHECKING:
    from app.apps.rpg.rules.word.nearest import Nearest


def residents(simulation: Mapping[str, Any], towns: Nearest | None = None) -> dict[str, list[str]]:
    """Each settlement's living people of the world, by id. ``towns`` is the turn's kept answer; without it, one network
    is still enough for everybody."""
    from app.apps.rpg.rules.word.nearest import Nearest
    from app.apps.rpg.rules.word.reputation import person_settlement

    towns = towns if towns is not None else Nearest()
    found: dict[str, list[str]] = {}
    for npc_id, row in sorted(K.people(simulation).items()):
        if not isinstance(row, Mapping) or row.get("dead") is True:
            continue
        settlement = person_settlement(simulation, _s(npc_id), towns)
        if settlement:
            found.setdefault(settlement, []).append(_s(npc_id))
    return dict(sorted(found.items()))


def never_picked(simulation: Mapping[str, Any], *, lawless: bool) -> set[str]:
    """Whom no undertaking ever has (section 4): minors; companions and the hero's partner or kin; the dead; those in
    the cells or sought; the main story's cast; a broker's keeper; a person in office; the watch; wayside strangers and
    roamers; anyone moved by a world fact, a beat or the game master; anyone a quest under way needs (for a lawless
    kind, one on offer too); and anyone the author marks ``settled``. Two of those groups may still do a short list of
    things (``settled_life``): they stay on this one, which hands out everything at once."""
    from app.apps.rpg.rules.undertakings.settled_life import seated

    return ((otherwise_kept(simulation, lawless=lawless) | seated(simulation) | threads.kept_people(simulation))
            - {"", K.HERO})


def otherwise_kept(simulation: Mapping[str, Any], *, lawless: bool) -> set[str]:
    """The same, for every reason but a seat on a council and a part in a story."""
    from app.apps.rpg.rules.direction import protected
    from app.apps.rpg.rules.party.romance import stage_of

    world = _d(_sections.world_model_of(simulation))
    found = set(protected(simulation, offers=lawless)) | set(routines.with_hero(simulation))  # every minor among them
    for row in brokers.brokers(simulation):
        found |= set(brokers.keepers(row))
    for polity in politics.polities(simulation).values():
        for office in _d(_d(polity).get("offices")).values():
            if _s(_d(office).get("kind")) not in SEAT_KINDS:
                found.add(politics.acting(_d(office)))
    found |= set(K.close_kin(simulation, K.HERO))
    found |= {K.other_end(tie, K.HERO) for tie in K.ties_of(simulation, K.HERO, include_ended=True)}
    law = _d(_sections.law_of(simulation))
    found |= set(_d(law.get(_law.DELIVERED)))
    found |= set(wanted(simulation))
    from app.apps.rpg.rules.crime.others import held_now

    found |= set(captives.rows(simulation)) | {captives.led(simulation)}  # held by others, or walking out with the hero
    found |= set(held_now(simulation, int(routines.clock(simulation)) // routines.MINUTES_PER_DAY))
    found |= set(routines.moved_people(simulation)) | set(routines.beat_moves(simulation))
    for npc_id, row in K.people(simulation).items():
        row = _d(row)
        if (row.get("dead") is True or row.get("settled") is True or row.get("stranger") or row.get("roams")
                or law_of_guard(world, _s(npc_id)) or stage_of(simulation, _s(npc_id)) not in ("", "none")):
            found.add(_s(npc_id))
    return found - {"", K.HERO}


def unasked(simulation: Mapping[str, Any], *, lawless: bool) -> set[str]:
    """Whom nobody begins an undertaking with today: the never picked, and anyone unwell (their illness showing or
    not: disease-and-medicine.md, section 7), who may be asked again once they are over it."""
    today = int(routines.clock(simulation)) // routines.MINUTES_PER_DAY
    return never_picked(simulation, lawless=lawless) | unwell(simulation, today)


__all__ = ["never_picked", "otherwise_kept", "residents", "unasked"]
