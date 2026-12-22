"""Whom a power's shape catches (docs/rpg/design/powers.md, section 4): one, a burst, a line, or all around the hero. On
the map the squares decide (``world/tactical_field``); in a fight told in text, who stands beside whom.

Pure: it reads the fight and the ground, and says who takes the whole of it, who half, and what covers each. Companions
have no squares, and nobody outside the fight is in it: neither is ever caught by the hero's.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.rules.combat import distance
from app.apps.rpg.rules.combat.runtime_core import living_enemy_ids, participant
from app.apps.rpg.rules.powers import harm
from app.apps.rpg.rules.powers.contract import Power

MORE = 2  # in a fight told in text, how many besides its target a burst or a line catches
NOBODY = "There is no one there it can touch."


@dataclass(frozen=True)
class Caught:
    """``aimed`` takes the whole of it, and is nobody when no one it can touch stands where it was aimed."""

    aimed: str = ""
    others: tuple[str, ...] = ()
    cover: Mapping[str, int] = field(default_factory=dict)  # what each one's cover adds to its defence
    refused: str = ""
    passed: tuple[str, ...] = ()  # those in it that it can't touch

    @property
    def struck(self) -> tuple[str, ...]:
        return (*((self.aimed,) if self.aimed else ()), *self.others)


def caught(combat: Mapping[str, Any], ground: Any, power: Power, target: str, *, to: tuple[int, int] | None = None,
           opening: bool = False, user: str = "player") -> Caught:
    """Everyone an area aimed at ``target``, or at the square ``to``, catches. ``ground``: the hero's map, or None, as it
    always is for a companion's (``user``), who has no square."""
    if ground is None:
        inside = _in_text(combat, power, target, user)
        return _settled(combat, power, target if target in inside else "", inside, {})
    here = ground.standing(combat)
    middle = to or here.get(target)
    if power.shape == "around":
        cells = ground.about()
    elif middle is None:
        cells = frozenset()
    elif power.shape == "burst":
        cells = ground.burst(middle)
    else:
        cells = ground.line(middle, power.squares)
        if not cells and not opening:
            return Caught(refused="It runs straight or slantwise, and that one stands in no such line from you.")
    inside = [foe for foe in living_enemy_ids(dict(combat)) if here.get(foe) in cells]
    if not inside and opening and target:  # what opens the fight gets there
        inside = [target]
    if power.shape == "burst":  # only the one in the middle has the hero's line of sight between them and it
        target = next((foe for foe in inside if here.get(foe) == middle), target if target in inside else "")
        covered = [target] if target else []
    else:
        covered = inside
    aims = {foe: ground.aim(combat, foe) for foe in covered}
    return _settled(combat, power, target if target in inside else "", inside,
                    {foe: aim.cover for foe, aim in aims.items() if aim is not None})


def _in_text(combat: Mapping[str, Any], power: Power, target: str, user: str) -> list[str]:
    """``around``: everyone beside its user. A burst or a line: its target, and the first two others who stand beside
    the same one of the party, or beside no one when it does too. Never one the map has no square for yet."""
    if power.shape == "around":
        return distance.engaged_with(combat, user)
    beside = dict(distance.parted(combat)).get(target)
    others = [foe for foe in living_enemy_ids(dict(combat)) if foe != target and not distance.waiting(combat, foe) and (
        beside in distance.engaged_with(combat, foe) if beside else not distance.engaged_with(combat, foe))]
    return [target, *others[:MORE]]


def _settled(combat: Mapping[str, Any], power: Power, aimed: str, inside: list[str], cover: Mapping[str, int]) -> Caught:
    touched = [foe for foe in inside if harm.stance(participant(dict(combat), foe), power.harm) != "untouched"]
    if not touched:
        return Caught(refused=NOBODY)
    aimed = aimed if aimed in touched else ""
    return Caught(aimed, tuple(foe for foe in touched if foe != aimed), cover,
                  passed=tuple(foe for foe in inside if foe not in touched))


__all__ = ["Caught", "NOBODY", "caught"]
