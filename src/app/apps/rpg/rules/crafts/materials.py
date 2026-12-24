"""What the hero has to make things of (docs/rpg/design/professions.md, section 5.2). Pure.

The market's goods in the pack, by the group they belong to; exact items a named recipe asks for; and how they leave
the pack for a piece, or come back out of one that is taken apart.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.crafts import parts
from app.apps.rpg.rules.economy import market_trade


def pack(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's pack rows, in its order."""
    return [_d(row) for row in _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))]


def item_id(row: Mapping[str, Any]) -> str:
    return _s(row.get("item_id") or row.get("id"))


def count_of(row: Mapping[str, Any]) -> int:
    return max(1, _i(row.get("qty") or row.get("quantity")))


def definition_of(row: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    return definition_id_of(row)


def _to_spare(simulation: Mapping[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    """A pack row as far as it can go into a piece: not what the hero has on (of alike ones in one row the one in use is
    left out), nor what is hired; {} for none of it."""
    from app.apps.rpg.rules.economy.carrying import is_hired
    from app.apps.rpg.rules.interactions.items import is_worn

    if is_hired(row):
        return {}
    if not is_worn(simulation, row):
        return row
    return {**row, "qty": count_of(row) - 1} if count_of(row) > 1 else {}


def carried_of(simulation: Mapping[str, Any], definition_id: str) -> list[dict[str, Any]]:
    """The carried rows of one definition that can go into a piece, the cheapest first."""
    from app.apps.rpg.rules.interactions.gear_items import value_of

    rows = [spare for row in pack(simulation) if definition_of(row) == definition_id
            and (spare := _to_spare(simulation, row))]
    return sorted(rows, key=lambda row: value_of(simulation, row)) if len(rows) > 1 else rows


def has_on(simulation: Mapping[str, Any], definition_id: str) -> bool:
    """Whether the hero wears or wields a thing of this definition."""
    from app.apps.rpg.rules.interactions.items import is_worn

    return any(definition_of(row) == definition_id and is_worn(simulation, row) for row in pack(simulation))


def has_on_told(name: str) -> str:
    return f"The {name} you have on isn't counted: put it away first."


def group_of(simulation: Mapping[str, Any], definition_id: str) -> str:
    """The group of goods a definition is of, traded in the world or not; "" for what is no trade good."""
    from app.apps.rpg.rules.economy.carrying import good_of

    return _s(good_of(simulation, definition_id).get("group"))


def good_for(simulation: Mapping[str, Any], group: str) -> tuple[str, str]:
    """(definition id, name) of a group's good in this world: of those its author wrote the cheapest, traded or not,
    else the plain one (8.1)."""
    from app.apps.rpg.rules.economy.markets import GOODS_NAMES, GOODS_PREFIX, authored_goods, good_name

    world = _d(_sections.world_model_of(simulation))
    written = [(good["base"], key) for key, good in authored_goods(world).items() if good["group"] == group]
    if written:
        key = min(written)[1]
        return key, good_name(world, market_trade.model_of(simulation), key)
    return GOODS_PREFIX + group, GOODS_NAMES.get(group, group)


def carried_goods(simulation: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """The hero's trade goods by group: their pack rows, in pack order."""
    out: dict[str, list[dict[str, Any]]] = {}
    for row in pack(simulation):
        group = group_of(simulation, definition_of(row))
        if group and (spare := _to_spare(simulation, row)):
            out.setdefault(group, []).append(spare)
    return out


def _exact(simulation: Mapping[str, Any], items: Mapping[str, int]) -> list[tuple[dict[str, Any], int]]:
    """The rows the exact inputs come out of, the cheapest first, with how many of each."""
    going = []
    for one, count in sorted(items.items()):
        for row in carried_of(simulation, one):
            some = min(count, count_of(row))
            if some > 0:
                going.append((row, some))
                count -= some
    return going


def _goods_besides(simulation: Mapping[str, Any], items: Mapping[str, int]) -> dict[str, list[tuple[dict[str, Any], int]]]:
    """The trade goods by group that are left when the exact inputs are out: a unit goes into a piece once."""
    out = {item_id(row): some for row, some in _exact(simulation, items)}
    return {group: [(row, count_of(row) - out.get(item_id(row), 0)) for row in rows]
            for group, rows in carried_goods(simulation).items()}


def have(simulation: Mapping[str, Any], units: Mapping[str, int], items: Mapping[str, int]) -> dict[str, int]:
    """How many of each input the hero carries: groups by their name, creatures' parts among the ``materials`` (5.2),
    exact items by their definition."""
    goods = _goods_besides(simulation, items)
    found = {group: sum(count for _, count in goods.get(group, ())) for group in units}
    if parts.GROUP in found:
        found[parts.GROUP] += parts.units(simulation, items)
    return {**found, **{one: sum(count_of(row) for row in carried_of(simulation, one)) for one in items}}


def parts_used(simulation: Mapping[str, Any], units: Mapping[str, int], items: Mapping[str, int]) -> parts.Used:
    """The creatures' parts that go into a piece, where the market's own goods don't reach."""
    goods = sum(count for _, count in _goods_besides(simulation, items).get(parts.GROUP, ()))
    return parts.used(simulation, max(0, units.get(parts.GROUP, 0) - goods), items)


def input_name(simulation: Mapping[str, Any], key: str, items: Mapping[str, int]) -> str:
    from app.apps.rpg.rules.interactions.gear_items import definition

    return (_s(definition(simulation, key).get("name")) or key) if key in items else good_for(simulation, key)[1]


def taken(simulation: Mapping[str, Any], units: Mapping[str, int], items: Mapping[str, int]) -> list[Any]:
    """The inputs leaving the pack: each group's goods in the pack's order, then the creatures' parts that make up the
    rest, each exact item the cheapest first."""
    from app.apps.rpg.foundation.state.changes import ItemRemoved

    goods, going = _goods_besides(simulation, items), []
    for group, count in sorted(units.items()):
        for row, there in goods.get(group, ()):
            some = min(count, there)
            if some > 0:
                going.append((row, some))
                count -= some
    going += [*_exact(simulation, items), *parts_used(simulation, units, items).rows]
    return [ItemRemoved(item_id=item_id(row), quantity=some, definition_id=definition_of(row)) for row, some in going]


def good_row(simulation: Mapping[str, Any], group: str, count: int) -> Any:
    """``count`` units of a group's good put into the pack (gathered, or got back out of a piece)."""
    from app.apps.rpg.rules.interactions.gear_items import make

    return make(simulation, good_for(simulation, group)[0], quantity=count)


__all__ = ["carried_goods", "carried_of", "count_of", "definition_of", "good_for", "good_row", "group_of", "has_on", "has_on_told", "have",
           "input_name", "item_id", "pack", "parts_used", "taken"]
