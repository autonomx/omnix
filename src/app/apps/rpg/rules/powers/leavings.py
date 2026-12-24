"""What a power leaves in a fight (docs/rpg/design/fight-tactics.md, 12): a barrier nobody walks through, a hazard that
harms whoever stands in it, or a creature that fights for its user. What its author writes under ``leaves`` is read,
checked and told here and nowhere else, for a hero's power and a creature's alike. What becomes of it in the fight is
``rules/combat/leftovers.py``'s, and of the creature ``rules/combat/summoning.py``'s.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s

BARRIER, HAZARD, SUMMON = "barrier", "hazard", "summon"
KINDS = (BARRIER, HAZARD, SUMMON)
ONE, BURST = "one", "burst"  # how much ground a hazard covers
TURNS, TURNS_MOST = 3, 5
LONG, LONG_MOST = 2, 3  # the squares of a barrier
HEALTH, HEALTH_LEAST, HEALTH_MOST = 10, 5, 40
HARM_LEAST, HARM_MOST, HARM_LIMIT = 1, 4, 8
PUSH_MOST = 3
ACROSS, DOWN = "across", "down"  # which way a barrier runs on the grid
FIELDS = {BARRIER: {"kind", "turns", "squares", "health", "sight"},
          HAZARD: {"kind", "turns", "squares", "harm", "damage_min", "damage_max"},
          SUMMON: {"kind", "creature"}}


@dataclass(frozen=True)
class Leaves:
    """What one power leaves, each number its author left unsaid filled in."""

    kind: str
    turns: int = TURNS
    squares: int = LONG  # of a barrier, at the most
    health: int = HEALTH
    sight: bool = True  # whether a barrier is seen through
    wide: bool = False  # a hazard of three squares by three
    harm: str = ""
    least: int = HARM_LEAST
    most: int = HARM_MOST
    creature: str = ""  # which of the world's creatures it calls

    @property
    def summons(self) -> bool:
        return self.kind == SUMMON

    @property
    def barrier(self) -> bool:
        return self.kind == BARRIER

    @property
    def hazard(self) -> bool:
        return self.kind == HAZARD


def _number(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _within(value: Any, least: int, most: int, without: int) -> int:
    number = _number(value)
    return without if number is None else max(least, min(most, number))


def leaves_of(row: Mapping[str, Any]) -> Leaves | None:
    """What an ability's row, or a creature's power's, says it leaves; ``None`` for one that leaves nothing."""
    written = _d(row.get("leaves"))
    kind = _s(written.get("kind"))
    if kind not in KINDS:
        return None
    least = _within(written.get("damage_min"), 1, HARM_LIMIT, HARM_LEAST)
    return Leaves(kind, _within(written.get("turns"), 1, TURNS_MOST, TURNS), _within(written.get("squares"), 1, LONG_MOST, LONG),
                  _within(written.get("health"), HEALTH_LEAST, HEALTH_MOST, HEALTH), written.get("sight") is not False,
                  _s(written.get("squares")) == BURST, _s(written.get("harm")), least,
                  max(least, _within(written.get("damage_max"), 1, HARM_LIMIT, HARM_MOST)), _s(written.get("creature")))


def pushes_of(row: Mapping[str, Any]) -> int:
    """How many squares a blow with this sends back whoever it hits; 0 for one that pushes nobody."""
    return max(0, min(PUSH_MOST, _number(row.get("pushes")) or 0))


def errors(row: Mapping[str, Any], where: str, harms: Collection[str]) -> list[str]:
    """What is wrong with a row's own ``leaves`` and ``pushes``, in words a writer can repair."""
    found = push_errors(row, where)
    written = row.get("leaves")
    if written in (None, "", {}):
        return found
    leaves = _d(written)
    kind = _s(leaves.get("kind"))
    if kind not in KINDS:
        return [*found, f"{where}: leaves names what it puts on the ground: its kind is one of {', '.join(KINDS)}"]
    if strange := set(leaves) - FIELDS[kind]:
        found.append(f"{where}: a {kind} it leaves has no {', '.join(sorted(map(str, strange)))}: only {', '.join(sorted(FIELDS[kind]))}")

    if kind == SUMMON:  # whether the world has it is asked where the world is known (``genesis/worlds/power_checks.py``)
        return found if _s(leaves.get("creature")) else [
            *found, f"{where}: a summoning names the creature that comes (creature in leaves), one of the world's own by its id"]

    def asked(name: str, least: int, most: int) -> None:
        if leaves.get(name) is not None and not least <= (_number(leaves[name]) or 0) <= most:
            found.append(f"{where}: {name} of what it leaves is from {least} to {most}")

    asked("turns", 1, TURNS_MOST)
    if kind == BARRIER:
        asked("squares", 1, LONG_MOST)
        asked("health", HEALTH_LEAST, HEALTH_MOST)
        if leaves.get("sight") not in (None, True, False):
            found.append(f"{where}: sight of a barrier is true or false: whether one sees through it")
        return found
    if leaves.get("squares") not in (None, ONE, BURST):
        found.append(f"{where}: squares of a hazard is {ONE}, or {BURST} for a square and the eight around it")
    if _s(leaves.get("harm")) not in harms:
        found.append(f"{where}: a hazard names its kind of harm (harm in leaves), one the world uses ({', '.join(harms) or 'it names none'})")
    asked("damage_min", 1, HARM_LIMIT)
    asked("damage_max", 1, HARM_LIMIT)
    if (_number(leaves.get("damage_min")) or HARM_LEAST) > (_number(leaves.get("damage_max")) or HARM_MOST):
        found.append(f"{where}: damage_min of a hazard is no more than its damage_max")
    return found


def push_errors(row: Mapping[str, Any], where: str) -> list[str]:
    pushed = row.get("pushes")
    return [] if pushed is None or 1 <= (_number(pushed) or 0) <= PUSH_MOST else [f"{where}: pushes is from 1 to {PUSH_MOST} squares"]


def told(leaves: Leaves | None, harm_name: str = "", creature: str = "") -> str:
    """What a card says a power puts down; "" for one that leaves nothing. ``creature``: the name of the one it calls."""
    if leaves is None:
        return ""
    if leaves.summons:
        return f"Calls {f'a creature, {creature},' if creature else 'a creature'} to fight beside its user, one at a time"
    turns = f"{leaves.turns} round{'s' if leaves.turns != 1 else ''}"
    if leaves.barrier:
        squares = "one square" if leaves.squares == 1 else f"up to {leaves.squares} squares in a row"
        return (f"Shuts {squares} for {turns}, until {leaves.health} damage breaks it. "
                f"{'It can be seen through' if leaves.sight else 'Nobody sees through it'}")
    ground = "a square and the eight around it" if leaves.wide else "one square"
    dealt = str(leaves.least) if leaves.least == leaves.most else f"{leaves.least} to {leaves.most}"
    return f"Lies on {ground} for {turns}: {dealt} {harm_name or leaves.harm} to whoever enters it or begins their turn there"


def pushed_told(pushes: int) -> str:
    return f"Pushes whoever it hits back {pushes} square{'s' if pushes != 1 else ''}" if pushes else ""


__all__ = ["ACROSS", "BARRIER", "BURST", "DOWN", "FIELDS", "HAZARD", "KINDS", "Leaves", "ONE", "PUSH_MOST", "SUMMON", "errors", "leaves_of",
           "push_errors", "pushed_told", "pushes_of", "told"]
