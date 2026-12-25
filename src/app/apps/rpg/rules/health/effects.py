"""What an illness or an injury does to a body, read in one place (disease-and-medicine.md, section 3): attributes, a
need's rise, a rest's healing and a roll's penalties, each at the minute it is asked for.

At ``grave`` a penalty doubles, a rate doubles its excess and half healing becomes none; ``recovering`` halves them
toward none. An illness never stops a potion, and changes no stored maximum.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.health_book import PEOPLE
from app.apps.rpg.rules.health.course import GRAVE, RECOVERING, SICK, boundaries, courses, stage
from app.apps.rpg.rules.health.injuries import INJURIES, WALKS_AT, broken_leg, held, next_mending
from app.apps.rpg.rules.illness_kits import KITS
from app.apps.rpg.foundation.state.party_book import member

HERO = "player"
ABED_WALKS_AT = 200


def rows_of(simulation: Mapping[str, Any], actor_id: str = HERO) -> list[dict[str, Any]]:
    """The hero's, a companion's, or one of the world's people's own condition rows."""
    player = _d(_sections.player_state_of(simulation))
    if actor_id == HERO:
        return [_d(row) for row in _l(player.get("conditions")) if _d(row)]

    held = member(simulation, actor_id)
    if held:
        return [_d(row) for row in _l(_d(held).get("conditions")) if _d(row)]
    return [_d(row) for row in _l(_d(_d(_sections.health_of(simulation)).get(PEOPLE)).get(actor_id)) if _d(row)]


def _now(simulation: Mapping[str, Any], now: int | None) -> int:
    from app.apps.rpg.rules.routines import clock

    return clock(simulation) if now is None else now


def penalty(value: int, at: str) -> int:
    """A penalty at a stage (negative in, negative out): doubled at grave, halved toward zero at recovering."""
    if at == GRAVE:
        return value * 2
    if at == RECOVERING:
        return -(abs(value) // 2)
    return value if at == SICK else 0


def rate(percent: int, at: str) -> int:
    """A need's rise in percent at a stage: its excess doubled at grave, halved at recovering."""
    excess = percent - 100
    return 100 + (excess * 2 if at == GRAVE else excess // 2 if at == RECOVERING else excess if at == SICK else 0)


def heals(percent: int, at: str) -> int:
    """A rest's healing in percent at a stage: half is none at grave and whole again at recovering, none half again."""
    if at == GRAVE:
        return 100 if percent >= 100 else 0
    if at == RECOVERING:
        return 100 if percent >= 50 else 50
    return percent if at == SICK else 100


def attribute(simulation: Mapping[str, Any], name: str, now: int | None = None) -> int:
    """What the hero's illnesses add to an attribute (0 or less)."""
    ill = courses(rows_of(simulation))
    if not ill:
        return 0
    at = _now(simulation, now)
    return sum(penalty(int(KITS[row["illness"]].attributes.get(name, 0)), stage(row, at))
               for row in ill if row.get("illness") in KITS)


def need_rate(rows: Iterable[Any], need: str, now: int) -> int:
    """How much faster ``need`` rises at ``now``, in percent (100: as ever), for a body with these rows."""
    rows = list(rows or ())
    percent = 100
    for row in courses(rows):
        if row.get("illness") in KITS:
            percent = percent * rate(int(KITS[row["illness"]].rates.get(need, 100)), stage(row, now)) // 100
    for row in held(rows):
        if now < int(row.get("mends") or 0):
            percent = percent * int(INJURIES[row["kind"]].rates.get(need, 100)) // 100
    return percent


def healing_share(rows: Iterable[Any], now: int) -> int:
    """How much of a rest's healing takes hold at ``now``, in percent, for a body with these rows."""
    return min([100, *(heals(KITS[row["illness"]].healing, stage(row, now)) for row in courses(rows)
                       if row.get("illness") in KITS)])


def cuts(rows: Iterable[Any], start: int, end: int) -> list[int]:
    """The minutes strictly inside ``(start, end)`` at which what these rows do changes."""
    rows = list(rows or ())
    found = {minute for row in courses(rows) for minute in boundaries(row)} | set(next_mending(rows))
    return sorted(minute for minute in found if start < minute < end)


def roll_terms(rows: Iterable[Any], kind: str, now: int) -> list[dict[str, Any]]:
    """What a body's illnesses and injuries take from a roll of ``kind`` (``attack``, or a check's kind)."""
    from app.apps.rpg.rules.rolls import term

    found = []
    for row in rows or ():
        row = _d(row)
        if row.get("illness") in KITS and courses([row]):
            taken = penalty(int(KITS[row["illness"]].rolls.get(kind, 0)), stage(row, now))
            if taken:
                found.append(term("Illness", taken))
        elif taken := int(_d(row.get("penalties")).get(kind) or 0):
            if row.get("kind") not in INJURIES or now < int(row.get("mends") or 0):
                found.append(term(_s(row.get("kind")).replace("_", " ").capitalize(), -taken))
    return found


def abed(simulation: Mapping[str, Any], actor_id: str = HERO, now: int | None = None) -> bool:
    """Whether the hero or a companion is gravely ill (section 8): bed rest, and no more."""
    ill = courses(rows_of(simulation, actor_id))
    return bool(ill) and any(stage(row, _now(simulation, now)) == GRAVE for row in ill)


def walks_at(simulation: Mapping[str, Any], actor_id: str = HERO) -> int:
    """The time the hero or a companion takes on foot, in percent of a walker's: a broken leg half as long again, a
    grave illness twice (section 8: at half pace)."""
    rows = rows_of(simulation, actor_id)
    if not rows:
        return 100
    return ABED_WALKS_AT if abed(simulation, actor_id) else WALKS_AT if broken_leg(rows) else 100


__all__ = ["ABED_WALKS_AT", "HERO", "abed", "attribute", "cuts", "heals", "healing_share", "need_rate", "penalty", "rate",
           "roll_terms", "rows_of", "walks_at"]
