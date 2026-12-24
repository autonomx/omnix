"""Whom a power's shape catches (docs/rpg/design/powers.md, section 4): one, a burst, a line, or all around the hero. On
the map the squares decide (``world/tactical_field``), and an area catches whoever of the fight stands in them, its
user's own side too (fight-tactics.md, 11); in a fight told in text, who stands beside whom, and only foes.

Pure: it reads the fight and the ground, and says who takes the whole of it, who half, and what covers each. Nobody
outside the fight is ever caught.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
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
    ours: tuple[str, ...] = ()  # of ``others``, those of its user's own side
    middle: tuple[int, int] | None = None  # a burst's, on the map: what it pushes goes away from there

    @property
    def struck(self) -> tuple[str, ...]:
        return (*((self.aimed,) if self.aimed else ()), *self.others)


def caught(combat: Mapping[str, Any], ground: Any, power: Power, target: str, *, to: tuple[int, int] | None = None,
           opening: bool = False, user: str = "player") -> Caught:
    """Everyone an area of the hero's or of a companion's (``user``) catches, aimed at ``target`` or, a burst, at the
    square ``to``. ``ground``: the hero's map, or None in a fight told in text. Their own side take half at the most, for
    it is never aimed at them."""
    if ground is None:
        inside = _in_text(combat, power, target, user)
        return _settled(combat, power, target if target in inside else "", inside, {})
    bodies = ground.bodies(combat)
    cells, middle = ground.area_of(combat, user, power.shape, power.squares, target=target, to=to)
    if power.shape == "line" and target in bodies and not cells and not opening:
        return Caught(refused="It runs straight or slantwise, and that one stands in no such line from you.")
    inside = [foe for foe in living_enemy_ids(dict(combat)) if not cells.isdisjoint(bodies.get(foe, ()))]
    ours = [one for one in distance.for_the_hero(combat) if one != user and not cells.isdisjoint(bodies.get(one, ()))]
    if not inside and opening and target:  # what opens the fight gets there
        inside = [target]
    if power.shape == "burst":  # only the one in the middle has its user's line of sight between them and it
        target = next((foe for foe in inside if middle in bodies.get(foe, ())), target if target in inside else "")
        covered = [target] if target else []
    else:
        covered = [*inside, *ours]
    cover = {one: ground.shot(combat, user, one) or 0 for one in covered if one in bodies}
    return _settled(combat, power, target if target in inside else "", inside, cover, ours, middle=middle)


def _in_text(combat: Mapping[str, Any], power: Power, target: str, user: str) -> list[str]:
    """``around``: everyone beside its user. A burst or a line: its target, and the first two others who stand beside
    the same one of the party, or beside no one when it does too. Never one the map has no square for yet."""
    if power.shape == "around":
        return distance.engaged_with(combat, user)
    beside = dict(distance.parted(combat)).get(target)
    others = [foe for foe in living_enemy_ids(dict(combat)) if foe != target and not distance.waiting(combat, foe) and (
        beside in distance.engaged_with(combat, foe) if beside else not distance.engaged_with(combat, foe))]
    return [target, *others[:MORE]]


def _settled(combat: Mapping[str, Any], power: Power, aimed: str, inside: list[str], cover: Mapping[str, int],
             ours: Iterable[str] = (), *, middle: tuple[int, int] | None = None) -> Caught:
    def touches(one: str) -> bool:
        return harm.stance(participant(dict(combat), one), power.harm) != "untouched"

    touched, own = list(filter(touches, inside)), tuple(filter(touches, ours))
    if not touched:
        return Caught(refused=NOBODY)
    aimed = aimed if aimed in touched else ""
    return Caught(aimed, (*(foe for foe in touched if foe != aimed), *own), cover,
                  passed=tuple(foe for foe in inside if foe not in touched), ours=own, middle=middle)


__all__ = ["Caught", "NOBODY", "caught"]
