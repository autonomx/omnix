"""What a power opens in one act, outside a fight (docs/rpg/design/powers.md, sections 6 and 10): a lock in reach, where it
opens locks, or a ward of a source it names, each if its tier is enough. The hero's (``ability_use``) and a companion's
(``party/powers``) open by the same rules: ``choose`` first, then ``use``. Pure."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.powers import contract, wards


@dataclass(frozen=True)
class Opening:
    """What it is to open: a lock by its id, or a ward."""

    lock: str = ""
    ward: wards.Ward | None = None

    def __bool__(self) -> bool:
        return bool(self.lock) or self.ward is not None

    @property
    def place(self) -> str:
        """The place it does its work in."""
        from app.apps.rpg.rules.crime import places

        return self.ward.place_id if self.ward is not None else places.strongbox_place(self.lock) or self.lock


@dataclass(frozen=True)
class Opened:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    arrest: Mapping[str, Any] = field(default_factory=dict)
    attacker: str = ""


def opens(power: contract.Power | None) -> bool:
    return power is not None and not power.working and bool(power.opens)


def _lock(simulation: Mapping[str, Any], target: str, power: contract.Power) -> tuple[Opening, str]:
    from app.apps.rpg.rules.crime import locks, places

    if target and locks.lock_of(simulation, target) and not places.locked(simulation, target):
        return Opening(), "It isn't locked."
    near = locks.locks_in_reach(simulation)
    if target and target not in near:
        return Opening(), "There is no lock like that here to open."
    if not target and len(near) != 1:
        return Opening(), ("Which lock do you mean? " + ", ".join(locks.lock_name(simulation, lock) for lock in near) + "."
                           if near else "There is no lock here to open.")
    lock = target or near[0]
    return (Opening(), f"This is beyond {power.name}.") if locks.too_hard(simulation, lock, power) else (Opening(lock=lock), "")


def _ward(simulation: Mapping[str, Any], target: str, power: contract.Power) -> tuple[Opening, str]:
    ward, why = wards.one_for(simulation, target, power)
    if ward is None:
        return Opening(), why
    return (Opening(ward=ward), "") if power.can_open(ward.strength) else (Opening(), f"This is beyond {power.name}.")


def choose(simulation: Mapping[str, Any], target: str, power: contract.Power) -> tuple[Opening, str]:
    """What a power opens here: the lock or the ward named, else the only one in reach, a lock before a ward; or why
    nothing."""
    refused = ""
    if contract.LOCKS in power.opens:
        found, refused = _lock(simulation, target, power)
        if found:
            return found, ""
    if power.unwards:
        found, why = _ward(simulation, target, power)
        if found or not refused or wards.near(simulation, target):
            return found, why
    return Opening(), refused


def use(simulation: Mapping[str, Any], opening: Opening, power: contract.Power, *, turn_key: str, doer: str = "") -> Opened:
    """It opened: the ``break_in`` that is, with whoever noticed. ``doer``: the companion whose power it was."""
    from app.apps.rpg.rules.crime.locks import pick

    if opening.ward is None:
        picked = pick(simulation, opening.lock, turn_key=turn_key, by_power=power.name, doer=doer)
        return Opened(picked.changes, picked.lines, picked.arrest, picked.attacker)
    changes, told = wards.given_way(simulation, opening.ward, power.name)
    act = wards.act_against(simulation, opening.ward, power, band="success", changes=changes, lines=[told], turn_key=turn_key, doer=doer)
    return Opened(act.changes, act.lines, act.arrest, act.attacker)


__all__ = ["Opened", "Opening", "choose", "opens", "use"]
