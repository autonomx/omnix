"""A power's blow in a fight (docs/rpg/design/powers.md, section 4): what it is rolled with, what it does to the one it
lands on, and what a strong hit leaves. The same for whoever uses it: their own numbers are given (``PowerBlow``), and
the sums are the action points' own (``rules/action_points``)."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_list as _l, safe_str as _s
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.powers import harm
from app.apps.rpg.rules.powers.contract import DAMAGE_PER_BONUS, Power

WEAKNESS = DAMAGE_PER_BONUS  # what a weakness that hurts more adds, before it is doubled against a foe


@dataclass(frozen=True)
class PowerBlow:
    """One power at one target. ``low``, ``high``, ``adds`` and ``terms`` are for one with no weapon in it: the common
    blade's numbers at its user's level, what their attribute and skill add to the roll, and what they add to hit."""

    power: Power
    low: int = 0
    high: int = 0
    adds: int = 0
    terms: list[dict[str, Any]] = field(default_factory=list)
    weakness: int = 0
    aside: bool = False  # caught by an area aimed at another, or at nobody


def damage(blow: PowerBlow, target: Mapping[str, Any], *, rolled: int, price: int, pierce: int = 0,
           material: bool = False) -> int:
    """What it does to ``target``, whose own armour and stance to its kind of harm count."""
    power, foe = blow.power, _s(target.get("side")) == "enemy"
    stance = harm.stance(target, power.harm)
    part = 0 if stance == "untouched" else power.bonus + blow.weakness
    part = points.for_a_foe(part) if foe else part
    armour = max(0, harm.worn_away(target) - pierce)
    if not power.harm:  # a weapon's blow with a bonus of no kind: as any blow (Q-776)
        return points.damage(rolled=rolled, points=price, once=part, armour=armour, resisted=material)
    counts = harm.armour_counts(target, power.harm)
    if power.own:
        return points.power_damage(rolled=rolled, points=price, power=part, armour=armour, counts=counts,
                                   resisted=stance == "resisting", aside=blow.aside)
    return points.carried_damage(rolled=rolled, points=price, power=part, armour=armour, counts=counts,
                                 material=material, kind=stance == "resisting")


def left_by(target: dict[str, Any], kind: str) -> str:
    """The mark a strong hit of this kind leaves on its target, written on it; "" for none. ``jolted``: no reaction, and
    no defence from points held back, until its own next turn. ``corroded``: a point of its armour gone for the fight."""
    if harm.stance(target, kind) == "untouched":
        return ""
    if kind == "shock":
        target["reacted"] = True
        target.pop("unspent", None)
        return "jolted"
    most = harm.CORRODED_MOST_BOSS if target.get("boss") or _l(target.get("phases")) else harm.CORRODED_MOST
    if kind == "corrosion" and harm.worn_away(target) and int(target.get("corroded") or 0) < most:
        target["corroded"] = int(target.get("corroded") or 0) + 1
        return "corroded"
    return ""


__all__ = ["PowerBlow", "WEAKNESS", "damage", "left_by"]
