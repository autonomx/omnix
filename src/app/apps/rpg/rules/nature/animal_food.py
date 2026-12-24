"""What an animal eats, out of the hero's pack or off the land (docs/rpg/design/living-nature.md, 5.3). Pure.

Food says what it is made of only where its world does (``food_of``): anything else is a bit of both and fits every
animal. A day's food is counted as the hero's is, and food is used up whole.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import ItemRemoved, StateChange

BOTH, MEAT, PLANTS = "both", "meat", "plants"
DIETS = (MEAT, PLANTS, BOTH)
LARGE_KCAL = 2500  # a ration: a day's food for a large one, and half of it for any other
SMALL_KCAL = LARGE_KCAL // 2


def diet_of(definition: Mapping[str, Any]) -> str:
    diet = _s(definition.get("diet"))
    return diet if diet in DIETS else BOTH


def is_large(definition: Mapping[str, Any]) -> bool:
    return definition.get("large") is True


def day_kcal(definition: Mapping[str, Any]) -> int:
    return LARGE_KCAL if is_large(definition) else SMALL_KCAL


def fits(diet: str, food_of: str) -> bool:
    return BOTH in (diet, food_of) or food_of == diet


@dataclass(frozen=True)
class Whole:
    """One whole item of food in the pack."""

    item_id: str
    name: str
    kcal: int


def in_pack(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> list[Whole]:
    """Every whole item of the pack this kind of animal eats, of what the hero could eat on a journey, the plainest
    first: never a quest's, never spoiled."""
    from app.apps.rpg.rules.survival import _edible, _world_item

    found = []
    for item, fed in _edible(simulation, "hunger"):
        food_of = _s(item.get("food_of") or _world_item(simulation, item).get("food_of")) or BOTH
        if fits(diet_of(definition), food_of):
            one = Whole(_s(item.get("item_id") or item.get("id")), _s(item.get("name")) or "food", int(fed["kcal"]))
            found += [one] * max(1, int(item.get("quantity") or item.get("qty") or 1))
    return found


def meal(pack: Sequence[Whole], kcal: int) -> list[Whole]:
    """What is taken of a pack for ``kcal``: the smallest single item that is enough, else the largest first until it is
    enough; nothing at all where everything together isn't."""
    enough = [one for one in pack if one.kcal >= kcal]
    if enough:
        return [min(enough, key=lambda one: one.kcal)]
    taken: list[Whole] = []
    for one in sorted(pack, key=lambda one: -one.kcal):
        taken.append(one)
        if sum(row.kcal for row in taken) >= kcal:
            return taken
    return []


def without(pack: Sequence[Whole], taken: Sequence[Whole]) -> list[Whole]:
    left = list(pack)
    for one in taken:
        left.remove(one)
    return left


def used(taken: Sequence[Whole]) -> list[StateChange]:
    amounts: dict[str, int] = {}
    for one in taken:
        amounts[one.item_id] = amounts.get(one.item_id, 0) + 1
    return [ItemRemoved(item_id=item_id, quantity=amount) for item_id, amount in amounts.items()]


def named(taken: Sequence[Whole]) -> str:
    """What was eaten, by name: "the Trail Ration", "2 of the Dried Fish and the Apple"."""
    from app.apps.rpg.rules.wording import listed

    return listed([f"{amount} of the {name}" if amount > 1 else f"the {name}" for name, amount in _amounts(taken)])


def in_short(taken: Sequence[Whole]) -> str:
    """The same as a card's label has room for: "Trail Ration", "2 Dried Fish, Apple"."""
    return ", ".join(f"{amount} {name}" if amount > 1 else name for name, amount in _amounts(taken))


def _amounts(taken: Sequence[Whole]) -> list[tuple[str, int]]:
    amounts: dict[str, int] = {}
    for one in taken:
        amounts[one.name] = amounts.get(one.name, 0) + 1
    return list(amounts.items())


def finds_its_own(simulation: Mapping[str, Any], animal: Mapping[str, Any], definition: Mapping[str, Any], place: str,
                  minute: int, *, on_road: bool = False) -> bool:
    """Whether the land about ``place`` fed it for a day (Q-1064): outdoors and out of any settlement, on ground neither
    burnt lately nor taken by an event. A plant eater wants ground that can be foraged, a meat eater a creature it
    could take. On the road the day was spent outdoors, whatever place it led to."""
    from app.apps.rpg.rules import survival
    from app.apps.rpg.rules.nature import burnt, land
    from app.apps.rpg.rules.nature.course import events_of, taken_at

    if not on_road and (land.settlement(simulation, place) or not land.under_sky(simulation, place)):
        return False
    if burnt.growth(simulation, place, minute) == "poorer" or any(
            row.get("place_id") == place for event in events_of(simulation) for row in taken_at(event, minute)):
        return False
    diet = diet_of(definition)
    if diet != MEAT and (on_road or survival.forage_table(_d(land.places(simulation).get(place)))[2] not in ("", "bought")):
        return True
    return diet != PLANTS and _prey(simulation, animal, definition, place, on_road=on_road)


def _prey(simulation: Mapping[str, Any], animal: Mapping[str, Any], definition: Mapping[str, Any], place: str, *,
          on_road: bool) -> bool:
    from app.apps.rpg.rules import ecology
    from app.apps.rpg.rules.creature_kinds import kind_of, levels_of
    from app.apps.rpg.rules.nature import land, ranges

    region = land.region_of(simulation, place)
    return any(kind_of(row) in {"beast", "vermin"} and key != _s(animal.get("creature")) and not ecology.is_unique(row)
               and levels_of(row)[0] <= int(animal.get("level") or 1)
               and (ecology.lives_in_region(simulation, row, region) if on_road
                    else ranges.lives_today(simulation, row, place))
               for key, row in sorted(ecology.definitions(simulation).items()))


__all__ = ["BOTH", "DIETS", "LARGE_KCAL", "MEAT", "PLANTS", "SMALL_KCAL", "Whole", "day_kcal", "diet_of", "finds_its_own",
           "fits", "in_pack", "in_short", "is_large", "meal", "named", "used", "without"]
