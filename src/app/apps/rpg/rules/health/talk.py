"""What people may say of sickness (disease-and-medicine.md, section 9; Q-745, Q-750). Pure.

``sickness_for`` is the one real sickness a talk is given, and whose: what anyone there could see and no more.
``healer_note`` is what a healer's day left to be told: that they had no time for the stranger, or not what was needed.
A talk with a child or a youth in it is given neither.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.health_book import PEOPLE, SERVED
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.health.effects import rows_of
from app.apps.rpg.rules.health.kits import DAY

SHOWN = (C.GRAVE, C.SICK)  # the stages anyone can see, the worst first
HEALER_NOTES = {"busy": "the healer sent the stranger away today",
                "out": "the healer hadn't what the stranger needed today"}


@dataclass(frozen=True)
class Sickness:
    """One real sickness: ``whose`` it is ("" for one that is in the town), ``said`` as the talk is told it, and who
    the sick one is to each speaker (``called``: the words of a tie or a trade that mean them)."""

    said: str
    whose: str = ""
    name: str = ""
    called: Mapping[str, frozenset[str]] = field(default_factory=dict)


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def _seen(simulation: Mapping[str, Any], npc_id: str, now: int) -> str:
    """How they are ill, as it shows; "" for well, or not showing. Named only where it is known, or word told of the
    outbreak they have it from."""
    from app.apps.rpg.rules.health.words import illness

    at = [(SHOWN.index(stage), course) for course in C.courses(rows_of(simulation, npc_id))
          if (stage := C.stage(course, now)) in SHOWN]
    if not at:
        return ""
    course = min(at, key=lambda found: (found[0], int(found[1].get("caught") or 0)))[1]
    named = course.get("known") is True or _told_of(simulation, _s(course.get("outbreak")))
    return illness(simulation, {**course, "known": named}, now)


def shows(simulation: Mapping[str, Any], npc_id: str, now: int | None = None) -> str:
    """How someone living is ill, as anyone could see it: symptoms, or the illness's name once that is known."""
    from app.apps.rpg.rules.routines import clock

    if _d(_d(_world(simulation).get("npcs")).get(npc_id)).get("dead") is True:
        return ""
    return _seen(simulation, npc_id, clock(simulation) if now is None else now)


def looks_ill(simulation: Mapping[str, Any], npc_id: str) -> str:
    """How someone is ill to one who looks at them: by the illness's name where that is known, and how it shows."""
    from app.apps.rpg.rules.health import kits
    from app.apps.rpg.rules.routines import clock

    said, now = shows(simulation, npc_id), clock(simulation)
    signs = {kits.symptoms(simulation, _s(course.get("illness"))) for course in C.courses(rows_of(simulation, npc_id))
             if C.stage(course, now) in SHOWN}
    return ", ".join([said, *sorted(sign for sign in signs if sign and sign not in said)]) if said else ""


def hurts(simulation: Mapping[str, Any], npc_id: str) -> str:
    """How someone is hurt, as they feel it: their wounds and injuries by name, and how much a member has left; "" for
    unhurt. Without it one with cracked ribs says they are only bruised."""
    from app.apps.rpg.rules.health.injuries import INJURIES, open_wound
    from app.apps.rpg.rules.health.words import condition
    from app.apps.rpg.rules.party.members import member

    said = []
    for row in rows_of(simulation, npc_id):
        kind = _s(row.get("kind"))
        if open_wound(row):
            said.append("a deep wound, dressed" if row.get("dressed") is True else "a deep wound nobody has dressed yet")
        elif kind in INJURIES:
            said.append(condition(simulation, row, 0).removeprefix("hurt with "))
        elif kind == "battered":
            said.append("battered all over")
    held = _d(member(simulation, npc_id))
    most, left = int(held.get("max_hp") or 0), int(held.get("hp") or 0)
    if most and left * 4 <= most:
        said.append("barely on their feet")
    return ", ".join(said)


def _told_of(simulation: Mapping[str, Any], outbreak_id: str) -> bool:
    from app.apps.rpg.rules.word import state as W

    return bool(outbreak_id) and bool(W.heard(simulation, f"outbreak:{outbreak_id}"))


def _unseen(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Someone the world keeps from the hero: neither who nor that there is one."""
    row = _d(_d(_world(simulation).get("npcs")).get(npc_id))
    return not row or any(row.get(kept) is True for kept in ("hidden", "secret"))


def _ill_people(simulation: Mapping[str, Any]) -> list[str]:
    from app.apps.rpg.rules.party.members import all_members

    party = [_s(row.get("npc_id")) for row in all_members(simulation) if _l(row.get("conditions"))]
    return sorted({*_d(_d(_sections.health_of(simulation)).get(PEOPLE)), *party} - {""})


def sickness_for(simulation: Mapping[str, Any], pair: Iterable[str], place: str) -> Sickness | None:
    """The sickness a talk between ``pair`` at ``place`` is given: a speaker's own; one of their household, kin or
    ties'; the settlement's healer's; the outbreak's, once the hero has heard word of it. ``None``: none, or a child or
    a youth is talking."""
    from app.apps.rpg.rules.health import kits, outbreaks
    from app.apps.rpg.rules.health.healers import is_healer
    from app.apps.rpg.rules.routines import clock
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.word.telling import name_of
    from app.apps.rpg.rules.word.travel import settlement_of

    pair = list(pair)
    if any(K.is_minor(simulation, npc) for npc in pair):
        return None
    now, world = clock(simulation), _world(simulation)
    for npc in pair:
        if said := shows(simulation, npc, now):
            return _of(simulation, npc, said, pair)
    settlement = settlement_of(world, place)
    ill = [(npc, said) for npc in _ill_people(simulation)
           if npc not in pair and not _unseen(simulation, npc) and (said := shows(simulation, npc, now))]
    for near in (lambda npc: any(npc in K.close_kin(simulation, one) for one in pair),
                 lambda npc: any(ties.how(simulation, one, npc) for one in pair),
                 lambda npc: bool(settlement) and is_healer(simulation, npc) and settlement in _homes(simulation, npc)):
        for npc, said in ill:
            if near(npc):
                return _of(simulation, npc, said, pair)
    for row in outbreaks.at(simulation, settlement, now // DAY) if settlement else ():
        if _told_of(simulation, _s(row.get("id"))):
            return Sickness(said=f"there is {kits.label(simulation, _s(row.get('kind')))} in "
                                 f"{name_of(simulation, settlement)}")
    return None


def _homes(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    from app.apps.rpg.rules.undertakings.people import residents

    return {settlement for settlement, people in residents(simulation).items() if npc_id in people}


def _of(simulation: Mapping[str, Any], npc_id: str, said: str, pair: list[str]) -> Sickness:
    from app.apps.rpg.rules.occupation import role_of
    from app.apps.rpg.rules.social import ties

    row = _d(_d(_world(simulation).get("npcs")).get(npc_id))
    name = _s(row.get("name")) or npc_id
    trade = {word for word in role_of(simulation, npc_id).casefold().replace("-", " ").split() if len(word) > 2}
    called: dict[str, frozenset[str]] = {}
    for speaker in pair:
        if speaker == npc_id:
            continue
        kin = K.close_kin(simulation, speaker).get(npc_id)
        known = ties.how(simulation, speaker, npc_id)
        called[speaker] = frozenset({*trade, *([kin] if kin else []), *(["neighbour"] if "neighbour" in known else [])})
    return Sickness(said=f"{name} is {said}", whose=npc_id, name=name, called=called)


def healer_note(simulation: Mapping[str, Any], pair: Iterable[str]) -> str:
    """What a healer's day left for a talk with them, or with someone who was there: they were too busy, or had not
    what was needed; never of whom or what. "" for neither, on another day, or with a child or a youth talking."""
    from app.apps.rpg.rules.routines import clock

    pair = set(pair)
    if any(K.is_minor(simulation, npc) for npc in pair):
        return ""
    today = clock(simulation) // DAY
    for healer, row in sorted(_d(_d(_sections.health_of(simulation)).get(SERVED)).items()):
        if int(_d(row).get("day") or 0) != today:
            continue
        for note, said in HEALER_NOTES.items():
            held = _d(_d(row).get(note))
            if held and pair & {healer, *(_s(npc) for npc in _l(held.get("present")))}:
                return said
    return ""


__all__ = ["HEALER_NOTES", "SHOWN", "Sickness", "healer_note", "hurts", "looks_ill", "shows", "sickness_for"]
