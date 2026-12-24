"""What a thing is made of (docs/rpg/design/professions.md, section 5; world-economy.md, section 14). Pure.

- **The code's shapes** say, by a thing's kind or family, its station, its hours and the groups of goods it takes, in
  what shares. A world's **named recipe** (``world_model["professions"]["recipes"]``) replaces the shape of one
  definition.
- **How much** is the code's to say: the inputs are worth ``RECIPE_INPUT_K`` of what comes out at the hero's level, a
  whole unit of each group at least, so that an output never beats its inputs by more than a quarter. Exact items
  count first, at what the ones given are worth.
- **Shots** come by the bundle: as many bundles as pay for whole units of their good (5.4).
- A **group's base** is the price of a good the world trades, or the plain one of what its grounds bear.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.crafts import trades as T
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.interactions import gear

FORGE, WORKBENCH, TABLE, HEARTH = "forge", "workbench", "table", "hearth"
STATIONS = (FORGE, WORKBENCH, TABLE, HEARTH)
Shape = tuple[str, int, dict[str, int]]  # (station, hours, {group: share of the inputs' worth in thousandths})
SHAPES: dict[str, Shape] = {
    "weapon": (FORGE, 4, {"metal": 700, "timber": 300}),
    "body": (FORGE, 6, {"metal": 600, "cloth": 400}),
    "shield": (FORGE, 3, {"timber": 500, "metal": 500}),
    "helm": (FORGE, 3, {"metal": 1000}),
    "cloak": (WORKBENCH, 3, {"cloth": 1000}),
    "jewel": (FORGE, 4, {"metal": 500, "luxury": 500}),
    "tool": (WORKBENCH, 3, {"metal": 400, "timber": 300, "materials": 300}),
}
_WOODEN: Shape = (WORKBENCH, 4, {"timber": 700, "cloth": 300})
KIND_SHAPES: dict[str, Shape] = {  # what is made otherwise than its family
    "bow": _WOODEN, "crossbow": _WOODEN, "thrown": _WOODEN,
    "light_armour": (WORKBENCH, 6, {"cloth": 1000}),
}
USED_UP_SHAPES: dict[str, Shape] = {
    "potion": (TABLE, 2, {"medicine": 700, "materials": 300}),
    "herb": (TABLE, 1, {"materials": 1000}),
    "remedy": (TABLE, 2, {"medicine": 700, "materials": 300}),  # disease-and-medicine.md, 5
    "bomb": (TABLE, 2, {"materials": 500, "fuel": 500}),
    "food": (HEARTH, 1, {"food": 1000}),
    "drink": (HEARTH, 2, {"drink": 1000}),
}
ROUNDS: Shape = (FORGE, 1, {"metal": 1000})
WOODEN_SHOTS: Shape = (WORKBENCH, 1, {"timber": 1000})
STONES: Shape = (WORKBENCH, 1, {"stone": 1000})
BUNDLES_MOST, BUNDLES_AN_HOUR = 10, 5


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def named(simulation: Mapping[str, Any], definition_id: str) -> dict[str, Any]:
    """The world's own recipe for a definition; {} for none."""
    rows = _l(_d(_world(simulation).get("professions")).get("recipes"))
    return next((_d(row) for row in rows if _s(_d(_d(row).get("makes")).get("item_id")) == definition_id), {})


def is_writing(row: Mapping[str, Any]) -> bool:
    """A thing that teaches or permits: it is written, never copied at a bench (4.2)."""
    return bool(row.get("teaches_powers") or row.get("teaches_patterns") or row.get("permit"))


def shots_shape(simulation: Mapping[str, Any], shots: Any) -> Shape:
    """The shape of a type of shots, by what fires it."""
    if shots.id == "stone":
        return STONES
    return ROUNDS if T.shots_trade(simulation, shots) == T.SMITHING else WOODEN_SHOTS


def shape_of(row: Mapping[str, Any]) -> Shape | None:
    """The code's shape for a resolved definition; None for a thing nobody makes."""
    kind = gear.KINDS.get(_s(_d(row.get("gear")).get("kind")))
    if kind is None:
        return None
    if kind.name == "book" and _s(row.get("kind")) != "book":
        return None  # a curio with the word in its name; only one its author calls a book can be bound
    if kind.family == gear.USED_UP:
        return USED_UP_SHAPES.get(kind.name)
    return KIND_SHAPES.get(kind.name) or SHAPES.get(kind.family)


def group_base(simulation: Mapping[str, Any], group: str) -> int:
    """A group's base price where the world trades it or a ground of it bears it; 0: it can't be had."""
    goods = _d(market_trade.model_of(simulation).get("goods"))
    traded = next((_i(_d(good).get("base")) for _, good in sorted(goods.items())
                   if _s(_d(good).get("group")) == group), 0)
    if traded:
        return max(1, traded)
    from app.apps.rpg.rules.crafts.stands import borne

    return _i(F.BASE.get(group)) if borne(simulation, group) else 0


def _units(cost: int, shares: Mapping[str, int], bases: Mapping[str, int]) -> dict[str, int]:
    """Whole units of each group for inputs worth ``cost`` thousandths of a coin, one of each at least."""
    return {group: max(1, -(-cost * share // (F.K * F.K * bases[group]))) for group, share in sorted(shares.items())}


def _bundles(simulation: Mapping[str, Any], shots: Any, base: int, asked: int) -> tuple[int, int]:
    """(how many bundles one making is, their worth): the number asked if its whole units cost no more than it is
    worth, else the next that does, up to ten or down; (0, 0) when none pays for a unit."""
    from app.apps.rpg.rules.interactions import ammunition

    def worth(count: int) -> int:
        return ammunition.worth(simulation, shots, shots.bundle * count)

    def pays(count: int) -> bool:
        return _units(worth(count) * F.RECIPE_INPUT_K, {"": F.K}, {"": base})[""] * base <= worth(count)

    least = max(1, min(asked or 1, BUNDLES_MOST))
    found = next((count for count in (*range(least, BUNDLES_MOST + 1), *range(least - 1, 0, -1)) if pays(count)), 0)
    return found, worth(found) if found else 0


def item_worth(simulation: Mapping[str, Any], definition_id: str) -> int:
    """What one of an exact input is worth: the carried ones' own value (the cheapest), else as it would be made now."""
    from app.apps.rpg.rules.interactions.gear_items import value_of
    from app.apps.rpg.rules.crafts.materials import carried_of

    held = carried_of(simulation, definition_id)
    return min((value_of(simulation, row) for row in held), default=0) or value_of(simulation, {"item_id": definition_id})


def items_worth(simulation: Mapping[str, Any], items: Mapping[str, int]) -> int:
    """What the exact inputs that would go are worth, piece by piece (5.1)."""
    from app.apps.rpg.rules.interactions.gear_items import value_of
    from app.apps.rpg.rules.crafts.materials import carried_of, count_of

    total = 0
    for definition_id, wanted in items.items():
        for row in carried_of(simulation, definition_id):
            taken = min(wanted, count_of(row))
            total, wanted = total + taken * value_of(simulation, row), wanted - taken
        total += wanted * value_of(simulation, {"item_id": definition_id}) if wanted > 0 else 0
    return total


def ingredients(simulation: Mapping[str, Any], definition_id: str) -> dict[str, Any]:
    """What a definition is made from without the sizes: its ``groups`` and exact ``items``, its trade, its rarity and
    what it asks of the hero; {} for a thing nobody makes. The question ``knowing.attainable`` asks of many things."""
    from app.apps.rpg.rules.interactions import ammunition
    from app.apps.rpg.rules.interactions.gear_items import definition

    row = definition(simulation, definition_id)
    derived, own = _d(row.get("gear")), named(simulation, definition_id)
    if not row or derived.get("unique") is True or is_writing(row):
        return {}
    shots = shots_of(simulation, row) if _s(derived.get("kind")) == ammunition.KIND else None
    if shots and not own and not T.fired_by(simulation, shots.id):
        return {}
    shape = shots_shape(simulation, shots) if shots else shape_of(row)
    if not (own or shape):
        return {}
    level, asks = _asks(own, _s(derived.get("rarity")) or "common")
    return {"groups": sorted({_s(_d(one).get("group")) for one in _l(own.get("goods"))} if own else (shape or ("", 0, {}))[2]),
            "items": sorted(exact_items(own)), "trade": _s(own.get("trade")) or T.trade_of(simulation, definition_id, row),
            "rarity": _s(derived.get("rarity")) or "common", "level": level, "pattern": asks,
            "name": _s(row.get("name")) or definition_id}


def shots_of(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> Any:
    """The type of shots a resolved definition is; None for none the world has."""
    from app.apps.rpg.rules.interactions import ammunition

    return ammunition.types_of(simulation).get(_s(row.get("ammunition")).casefold()
                                               or ammunition.named_type(simulation, row))


def exact_items(own: Mapping[str, Any]) -> dict[str, int]:
    """The exact things a named recipe takes, by definition, with their number."""
    return {_s(_d(one).get("item_id")): max(1, _i(_d(one).get("quantity"), 1)) for one in _l(own.get("items"))
            if _s(_d(one).get("item_id"))}


def work_units(simulation: Mapping[str, Any], made: Mapping[str, Any], added: int) -> dict[str, int]:
    """The units of a recipe's groups that work adding ``added`` to its piece takes: 80% of it, at least one of each.
    A named recipe of exact items alone takes what the piece's own shape does; {} when nothing says what."""
    shape = shape_of(_d(made.get("row")))
    shares = _d(made.get("shares")) or (shape[2] if shape else {})
    bases = {group: group_base(simulation, group) for group in shares}
    return {} if not all(bases.values()) else _units(max(0, added) * F.RECIPE_INPUT_K, shares, bases)


def _asks(own: Mapping[str, Any], rarity: str) -> tuple[str, bool]:
    """(the level of the trade a thing asks, whether it asks a pattern): its rarity's, or its named recipe's own."""
    level = _s(own.get("level")) if own.get("level") in T.LEVELS else T.NEEDS.get(rarity, "")
    return level, rarity != "common" and own.get("known") is not True


def recipe(simulation: Mapping[str, Any], definition_id: str, *, number: int = 0) -> dict[str, Any]:
    """The recipe for ``definition_id`` at the hero's level: its row, trade, rarity, station, hours, what comes out
    (``count`` of it, ``bundles`` for shots) and its worth, the units of each group, the exact items, and what it asks
    of the hero (``level``, ``pattern``); {"refused": why} when it can't be made."""
    from app.apps.rpg.rules.interactions import ammunition
    from app.apps.rpg.rules.interactions.gear_items import cheapest_offer, definition, hero_level, instance_row

    row = definition(simulation, definition_id)
    if not row:
        return {"refused": "You know of no such thing to make."}
    name, derived, own = _s(row.get("name")) or definition_id, _d(row.get("gear")), named(simulation, definition_id)
    kind = _s(derived.get("kind"))
    shots = shots_of(simulation, row) if kind == ammunition.KIND else None
    shape = shots_shape(simulation, shots) if shots else shape_of(row)
    if own and not shape:
        shape = (_s(own.get("station")) or WORKBENCH, _i(own.get("hours")) or 3, {})
    if derived.get("unique") is True or shape is None or is_writing(row):
        return {"refused": f"{name} is not something you can make."}
    if shots and not own and not T.fired_by(simulation, shots.id):
        return {"refused": f"{name} would be of no use: nothing in this world fires them."}
    station, hours, shares = shape
    if own:
        station, hours = _s(own.get("station")) or station, _i(own.get("hours")) or hours
        shares = {_s(_d(one).get("group")): _i(_d(one).get("share")) for one in _l(own.get("goods"))}
    items = exact_items(own)
    bases = {group: group_base(simulation, group) for group in sorted(shares)}
    missing = sorted(group for group, base in bases.items() if not base)
    if missing:
        return {"refused": f"{name} is made from {' and '.join(missing)}, which no market here deals in and no ground "
                           "you could work bears.", "missing": missing}
    out = max(1, _i(_d(own.get("makes")).get("quantity"), 1))
    bundles = 0
    if shots:
        if own:
            bundles, worth = out, ammunition.worth(simulation, shots, shots.bundle * out)
        else:
            bundles, worth = _bundles(simulation, shots, bases[next(iter(shares))], number)
            if not bundles:
                return {"refused": f"{name} sell for so little that no number of bundles you could make at once would "
                                   "pay for what they are made of."}
            hours = 1 if bundles <= BUNDLES_AN_HOUR else 2
        out = shots.bundle * bundles
    else:
        # What a shop asks for it, where that is more: a shop buys at a share of its own price, not of the value.
        worth = out * max(_i(_d(instance_row(simulation, row, level=hero_level(simulation)).get("gear")).get("value")),
                          cheapest_offer(simulation, definition_id) or 0)
    rest = max(0, worth * F.RECIPE_INPUT_K - items_worth(simulation, items) * F.K) if items else worth * F.RECIPE_INPUT_K
    rarity = _s(derived.get("rarity")) or "common"
    level, asks = _asks(own, rarity)
    return {"row": row, "id": definition_id, "name": name, "family": gear.kind_of(kind).family, "kind": kind,
            "trade": _s(own.get("trade")) or T.trade_of(simulation, definition_id, row), "rarity": rarity,
            "station": station, "hours": hours, "worth": worth, "units": _units(rest, shares, bases), "bases": bases,
            "shares": shares,
            "items": items, "count": out, "bundles": bundles, "number": bundles or 1, "level": level,
            "pattern": asks, "note": _s(own.get("note")), "own": bool(own),
            "shots": bool(shots)}


def makeable(simulation: Mapping[str, Any]) -> list[str]:
    """Every definition of the world that somebody could make, in the order of their ids: a trade, a shape, no unique."""
    world = _world(simulation)
    own = {_s(_d(row).get("id")) for row in _l(world.get("items"))} | {_s(key) for key in _d(world.get("item_definitions"))}
    return [one for one in sorted(own - {""}) if is_makeable(simulation, one)]


def is_makeable(simulation: Mapping[str, Any], definition_id: str) -> bool:
    from app.apps.rpg.rules.interactions import ammunition
    from app.apps.rpg.rules.interactions.gear_items import definition

    row = definition(simulation, definition_id)
    if not row or _d(row.get("gear")).get("unique") is True or is_writing(row):
        return False
    if _s(_d(row.get("gear")).get("kind")) == ammunition.KIND:
        return bool(T.trade_of(simulation, definition_id, row))
    return bool(named(simulation, definition_id) or shape_of(row))


__all__ = ["BUNDLES_MOST", "FORGE", "HEARTH", "KIND_SHAPES", "SHAPES", "STATIONS", "TABLE", "USED_UP_SHAPES",
           "WORKBENCH", "exact_items", "group_base", "ingredients", "is_makeable", "is_writing", "item_worth", "items_worth", "makeable", "named",
           "recipe", "shape_of", "shots_of", "shots_shape"]
