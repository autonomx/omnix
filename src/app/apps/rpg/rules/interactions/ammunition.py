"""Ammunition (docs/rpg/design/ammunition.md, sections 2 and 3): its types, which of them a weapon takes, and the shots
the hero carries. Pure.

A **type** is one kind of shot (arrows, pistol rounds). The engine has one for each kind of weapon that shoots; a world
may write its own (``gear_words.ammunition``), and a weapon's definition may name its type, or ``none``. ``taken_by`` is
the one answer to what a weapon takes: the fight, the offers, the card and the shop all ask it.

Shots are an item of the pack (kind ``ammunition``), counted over every stack of their type; a stolen stack keeps its
marks and is used last. They are sold by the bundle, and a shot is worth its share of one: whatever values shots values
the whole count (``worth``) and rounds down once.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ItemRemoved
from app.apps.rpg.rules.interactions import gear, gear_items

KIND = "ammunition"
NONE = "none"  # what a weapon's definition says when it needs nothing
PREFIX = "ammo:"  # the definition of a type's shots: ``ammo:<type>``
SHOOTING = ("bow", "crossbow", "pistol", "rifle")  # the kinds that take ammunition (a thrown weapon is its own)
HOLDS = {"pistol": 6, "rifle": 4}  # how many shots a weapon is loaded with (Q-641), unless its definition says
HOLDS_MOST = 40
ONE_BY_ONE = "stone"  # a sling, though a pistol by kind, is not loaded
BUNDLE_LEAST, BUNDLE_MOST = 1, 99


@dataclass(frozen=True)
class Ammunition:
    """One type of shot."""

    id: str
    one: str
    many: str
    bundle: int = 20
    price: int = 0  # a bundle's, in copper; 0: one of the world's own meals
    recoverable: bool = True  # whether spent ones can be picked up again
    words: tuple[str, ...] = ()  # the words of a weapon's name that take it
    kinds: tuple[str, ...] = ()  # the kinds of weapon that take it

    def said(self, count: int) -> str:
        return f"{count} {self.one if count == 1 else self.many}"

    @property
    def bundle_words(self) -> str:
        return f"Bundle of {self.said(self.bundle)}"


ENGINE: dict[str, Ammunition] = {row.id: row for row in (
    Ammunition("stone", "sling stone", "sling stones", words=("sling", "slingshot")),
    Ammunition("arrow", "arrow", "arrows", kinds=("bow",)),
    Ammunition("bolt", "bolt", "bolts", kinds=("crossbow",)),
    # a light weapon shoots up to four times a turn: its rounds come by forty
    Ammunition("light_round", "pistol round", "pistol rounds", bundle=40, recoverable=False, kinds=("pistol",)),
    Ammunition("heavy_round", "rifle round", "rifle rounds", recoverable=False, kinds=("rifle",)),
)}


def _world(holder: Mapping[str, Any]) -> dict[str, Any]:
    world = _sections.world_model_of(holder)
    return _d(world) if isinstance(world, Mapping) else _d(holder)


def problem(row: Any) -> str:
    """What is wrong with a type a world writes; "" for nothing."""
    row = _d(row)
    type_id = _s(row.get("id")).casefold()
    if not type_id or type_id == NONE:
        return "it has no id"
    if not (_s(row.get("name")) and _s(row.get("plural"))) and type_id not in ENGINE:
        return "it needs a name for one and for many"
    for key, low, high in (("bundle", BUNDLE_LEAST, BUNDLE_MOST), ("price", 1, 1_000_000)):
        value = row.get(key)
        if value is not None and not (isinstance(value, int) and not isinstance(value, bool) and low <= value <= high):
            return f"its {key} is a whole number from {low} to {high}"
    if any(kind not in SHOOTING for kind in map(_s, _l(row.get("kinds")))):
        return f"its kinds are of {', '.join(SHOOTING)}"
    return ""


def _own(world: Mapping[str, Any]) -> dict[str, Ammunition]:
    """The types the world writes, their ids read without their capitals as whatever names one is; one with an engine
    type's id changes only what it says of it."""
    out: dict[str, Ammunition] = {}
    for row in map(_d, _l(_d(world.get("gear_words")).get("ammunition"))):
        if problem(row):
            continue
        type_id = _s(row.get("id")).casefold()
        base = ENGINE.get(type_id) or Ammunition(type_id, "", "")
        out[type_id] = Ammunition(
            id=type_id, one=_s(row.get("name")) or base.one, many=_s(row.get("plural")) or base.many,
            bundle=int(row.get("bundle") or base.bundle), price=int(row.get("price") or 0),
            recoverable=row["recoverable"] if isinstance(row.get("recoverable"), bool) else base.recoverable,
            words=tuple(word for word in map(_s, _l(row.get("words"))) if word) or base.words,
            kinds=tuple(map(_s, _l(row.get("kinds")))) or base.kinds)
    return out


def types_of(holder: Mapping[str, Any]) -> dict[str, Ammunition]:
    """Every type of ammunition in the campaign's world, by id."""
    return {**ENGINE, **_own(_world(holder))}


def definition_id(type_id: str) -> str:
    return f"{PREFIX}{type_id}"


def definitions(holder: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The engine's definition of each type's shots, by id."""
    return {definition_id(row.id): {"name": row.many[:1].upper() + row.many[1:], "type": KIND, "kind": KIND,
                                    "ammunition": row.id, "origin": KIND} for row in types_of(holder).values()}


# -- what a weapon takes ---------------------------------------------------------------------------------------------------
def _named_by(words: list[str], phrases: tuple[str, ...]) -> bool:
    for phrase in phrases:
        wanted = gear.tokens(phrase)
        if wanted and any(words[at:at + len(wanted)] == wanted for at in range(len(words) - len(wanted) + 1)):
            return True
    return False


def resolve(holder: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """The type the weapon of a resolved definition takes, "" for one that takes none (section 2): its own word, the
    world's type for its name, the world's for its kind, then the engine's the same way."""
    kind = _s(_d(row.get("gear")).get("kind"))
    if kind not in SHOOTING:
        return ""
    world = _world(holder)
    known, authored = types_of(world), _s(row.get("ammunition")).casefold()
    if authored == NONE:
        return ""
    if authored in known:
        return authored
    words = gear.tokens(_s(row.get("name")))
    for types in (_own(world), ENGINE):
        found = next((t.id for t in types.values() if _named_by(words, t.words)), "") or next(
            (t.id for t in types.values() if kind in t.kinds), "")
        if found:
            return found
    return ""


def _definition(holder: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    return gear_items.definition(holder, gear_items.definition_id_of(item), fallback={
        "name": _s(item.get("name")), "type": _s(item.get("category") or item.get("type")),
        **({"equipment": _d(item.get("equipment"))} if _d(item.get("equipment")) else {})})


def taken_by(holder: Mapping[str, Any], item: Mapping[str, Any]) -> Ammunition | None:
    """What a carried weapon shoots; None for one that takes no ammunition, and for what isn't one."""
    if not item or _s(_d(item.get("gear")).get("kind")) not in {"", *SHOOTING}:
        return None
    return types_of(holder).get(resolve(holder, _definition(holder, item)))


def holds(holder: Mapping[str, Any], item: Mapping[str, Any]) -> int:
    """How many shots a weapon is loaded with: what its definition says, else its kind's; 0 for one that isn't loaded."""
    row = _definition(holder, item)
    authored = row.get("holds")
    if isinstance(authored, int) and not isinstance(authored, bool):
        return max(0, min(HOLDS_MOST, authored))
    return 0 if resolve(holder, row) == ONE_BY_ONE else HOLDS.get(_s(_d(row.get("gear")).get("kind")), 0)


def reload_of(holder: Mapping[str, Any], item: Mapping[str, Any]) -> Any:
    """What its definition says reloading costs; None for nothing said."""
    return _definition(holder, item).get("reload")


def loading_problems(row: Mapping[str, Any]) -> list[str]:
    """Which of ``holds`` and ``reload`` a weapon's definition writes out of their bounds."""
    from app.apps.rpg.rules.combat.points import PRICE_LEAST, PRICE_MOST

    bounds = {"holds": (0, HOLDS_MOST), "reload": (PRICE_LEAST, PRICE_MOST)}
    return [key for key, (low, high) in bounds.items() if row.get(key) is not None
            and not (isinstance(row[key], int) and not isinstance(row[key], bool) and low <= row[key] <= high)]


def is_shooting(holder: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    """A weapon of a kind that shoots, whatever it takes."""
    kind = _s(_d(item.get("gear")).get("kind")) or _s(_d(_definition(holder, item).get("gear")).get("kind"))
    return kind in SHOOTING


# -- the shots themselves --------------------------------------------------------------------------------------------------
def named_type(holder: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """The type an item's definition is of: the one it names, else the one its name does ("Broadhead Arrows"); ""
    for none, and the item is a curio."""
    known, authored = types_of(holder), _s(row.get("ammunition")).casefold()
    if authored in known:
        return authored
    words = gear.tokens(_s(row.get("name")))
    return next((t.id for t in (*_own(_world(holder)).values(), *ENGINE.values())
                 if _named_by(words, (t.one, t.many))), "")


def type_of(holder: Mapping[str, Any], item: Mapping[str, Any]) -> Ammunition | None:
    """The type of a stack of shots; None for anything else."""
    snap = _d(item.get("gear"))
    if _s(snap.get("kind")) != KIND:
        return None
    return types_of(holder).get(_s(snap.get("ammunition")))


def quantity(row: Mapping[str, Any]) -> int:
    return max(0, int(row.get("qty", row.get("quantity", 1)) or 0))


def _stolen(row: Mapping[str, Any]) -> bool:
    return bool(_s(row.get("act_id")) or _s(row.get("stolen_from")))


def stacks(holder: Mapping[str, Any], type_id: str) -> list[dict[str, Any]]:
    """The hero's stacks of a type, in the order they are used: stolen ones last."""
    store = _d(_sections.inventory_state_of(_d(_sections.player_state_of(holder))))
    rows = [_d(row) for row in _l(store.get("items"))]
    return sorted((row for row in rows if quantity(row) and (found := type_of(holder, row)) and found.id == type_id),
                  key=_stolen)


def count(holder: Mapping[str, Any], type_id: str) -> int:
    """How many shots of a type the hero carries."""
    return sum(quantity(row) for row in stacks(holder, type_id))


def used(holder: Mapping[str, Any], type_id: str, shots: int = 1) -> list[ItemRemoved]:
    """The shots leaving the pack, from as many stacks as they take."""
    out: list[ItemRemoved] = []
    for row in stacks(holder, type_id):
        taken = min(shots, quantity(row))
        if taken <= 0:
            break
        out.append(ItemRemoved(item_id=_s(row.get("item_id") or row.get("id")), quantity=taken,
                               definition_id=gear_items.definition_id_of(row)))
        shots -= taken
    return out


# -- what they are worth ---------------------------------------------------------------------------------------------------
def bundle_price(holder: Mapping[str, Any], kind: Ammunition) -> int:
    """A bundle's price in copper, before anything moves it: the world's own, else one of its meals."""
    from app.apps.rpg.rules.economy.pricing import median_meal

    return kind.price or median_meal(_world(holder))


def worth(holder: Mapping[str, Any], kind: Ammunition, shots: int) -> int:
    """What so many shots are worth: their share of a bundle's price, rounded down once."""
    return bundle_price(holder, kind) * max(0, shots) // kind.bundle


def worth_of(holder: Mapping[str, Any], item: Mapping[str, Any], units: int) -> int:
    """What ``units`` of any carried thing are worth, in copper: shots by their share of a bundle, the rest each."""
    kind = type_of(holder, item)
    return worth(holder, kind, units) if kind is not None else gear_items.value_of(holder, item) * units


def cheapest_bundle(holder: Mapping[str, Any], kind: Ammunition) -> int | None:
    """The lowest price of a bundle's worth of a type in any offer of the campaign's world; None when none sells it."""
    prices = []
    for rows in _d(_world(holder).get("offers")).values():
        for offer in map(_d, rows if isinstance(rows, list) else ()):
            for added in map(_d, _l(_d(offer.get("effects")).get("items_added"))):
                if offered_type(holder, added) == kind.id:
                    each = max(1, int(added.get("quantity") or 1))
                    prices.append(gear_items.copper_of(offer.get("price")) * kind.bundle // each)
    return min(prices) if prices else None


def offered_type(holder: Mapping[str, Any], added: Mapping[str, Any]) -> str:
    """The type of shots an offer's item is, "" for anything else."""
    item_id = _s(added.get("item_id"))
    if item_id.startswith(PREFIX):
        return item_id.removeprefix(PREFIX) if item_id.removeprefix(PREFIX) in types_of(holder) else ""
    if _s(added.get("type")) and _s(added.get("type")).casefold() != KIND:
        return ""
    row = gear_items.definition(holder, item_id)
    return _s(_d(row.get("gear")).get("ammunition")) if _s(_d(row.get("gear")).get("kind")) == KIND else ""


__all__ = ["Ammunition", "ENGINE", "KIND", "NONE", "PREFIX", "SHOOTING", "bundle_price", "cheapest_bundle", "count",
           "definition_id", "definitions", "holds", "is_shooting", "loading_problems", "named_type", "offered_type", "problem", "quantity",
           "reload_of", "resolve", "stacks", "taken_by", "type_of", "types_of", "used", "worth", "worth_of"]
