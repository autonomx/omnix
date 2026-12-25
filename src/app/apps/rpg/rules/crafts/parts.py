"""A creature's parts as goods (docs/rpg/design/professions.md, section 5.2). Pure.

A pelt, gears, an essence, ichor or sap stands for the goods group ``materials``, by what it is worth: the parts used
come to the whole units their values add up to. The market's own goods go first, then parts from the cheapest up. A
trophy or a curio is never used up so; only a recipe that names it takes one.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.settlements import settlement_of

GROUP = "materials"  # the group of goods a creature's parts count as
LOST_MOST = 20  # in a hundred of what goes in: more lost to rounding is asked about first (6.1)


@dataclass(frozen=True)
class Used:
    """The parts that go into a piece: (pack row, how many of it), what they are worth and what that comes to."""

    rows: tuple[tuple[dict[str, Any], int], ...] = ()
    worth: int = 0
    units: int = 0
    base: int = 0

    @property
    def lost(self) -> int:
        """What is lost to rounding, in a hundred of what goes in."""
        return (self.worth - self.units * self.base) * 100 // self.worth if self.worth else 0


def is_part(simulation: Mapping[str, Any], definition_id: str) -> bool:
    """Whether a definition is what a fallen creature leaves of the kind ``material``."""
    from app.apps.rpg.rules.interactions.gear_items import definition

    row = definition(simulation, definition_id)
    return _s(row.get("origin")) == "drop" and _s(row.get("loot")) == "material"


def carried(simulation: Mapping[str, Any], but: Collection[str] = ()) -> list[tuple[dict[str, Any], int]]:
    """The parts in the pack that aren't of a definition in ``but``, each row with what one is worth, the cheapest
    first; one worth nothing is no good to anybody."""
    from app.apps.rpg.rules.crafts import materials as M
    from app.apps.rpg.rules.interactions.gear_items import value_of

    found = []
    for row in M.pack(simulation):
        of = M.definition_of(row)
        if of not in but and is_part(simulation, of) and (worth := value_of(simulation, row)) > 0:
            found.append((row, worth))
    return sorted(found, key=lambda one: (one[1], M.definition_of(one[0]), M.item_id(one[0])))


def units(simulation: Mapping[str, Any], but: Collection[str] = ()) -> int:
    """How many units of ``materials`` the parts carried come to; none where the world has no such goods."""
    from app.apps.rpg.rules.crafts.materials import count_of
    from app.apps.rpg.rules.crafts.recipes import group_base

    held = carried(simulation, but)
    base = group_base(simulation, GROUP) if held else 0
    return sum(worth * count_of(row) for row, worth in held) // base if base else 0


def used(simulation: Mapping[str, Any], wanted: int, but: Collection[str] = ()) -> Used:
    """The parts that make up ``wanted`` units: from the cheapest up until they are worth it, less those that turn out
    not to be needed for it."""
    from app.apps.rpg.rules.crafts.materials import count_of
    from app.apps.rpg.rules.crafts.recipes import group_base

    held = carried(simulation, but) if wanted > 0 else []
    base = group_base(simulation, GROUP) if held else 0
    if not base:
        return Used()
    goal, total, picked = wanted * base, 0, []
    for row, worth in held:
        some = min(count_of(row), max(0, -(-(goal - total) // worth)))
        if some:
            picked.append([row, some, worth])
            total += some * worth
    for one in picked:
        spare = min(one[1], max(0, total - goal) // one[2])
        one[1], total = one[1] - spare, total - spare * one[2]
    return Used(tuple((row, some) for row, some, _ in picked if some), total, min(wanted, total // base), base)


def wanted_here(simulation: Mapping[str, Any]) -> set[str]:
    """What an upgrade offered in this settlement takes, by definition."""
    from app.apps.rpg.rules.routines import hero_location

    world, place = _d(_sections.world_model_of(simulation)), hero_location(simulation)
    here, found = settlement_of(world, place) or place, set()
    providers = _d(world.get("providers"))
    for who, offers in _d(world.get("offers")).items():
        at = _s(_d(providers.get(who)).get("location_id"))
        if here and at and (settlement_of(world, at) or at) == here:
            found.update(_s(_d(row).get("item_id")) for offer in map(_d, _l(offers)) if _s(offer.get("service_kind")) == "upgrade"
                         for row in _l(_d(offer.get("recipe")).get("materials")))
    return found - {""}


__all__ = ["GROUP", "LOST_MOST", "Used", "carried", "is_part", "units", "used", "wanted_here"]
