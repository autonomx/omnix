"""Carrying trade goods (docs/rpg/design/world-economy.md, section 20; Q-229).

Trade goods have bulk; everything else the hero carries stays without limit (Q-216). The hero carries 10 bulk by
hand, and more with a pack animal (40) or a cart (150), bought or hired from a village's, a town's or a city's animal
seller (``animals:<settlement>``). Both slow a journey by a share and cost upkeep each day, paid to the market's food
holder where the hero spends the night in a settlement, else to the sink as upkeep on the road. A hired one goes back
when its day is over.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import ItemRemoved, PurseChanged, StateChange
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.economy.markets import CARRIERS, HIRED, HOLDER_PREFIX, economy_of
HIRED_UNTIL = "hired_until"  # the campaign day a hired carrier is kept through
UPKEEP_ON_THE_ROAD = f"{_book.SINK}upkeep_on_the_road"


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _items(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    player = _d(_sections.player_state_of(simulation))
    return [_d(row) for row in _l(_d(_sections.inventory_state_of(player)).get("items"))]


def _definition(row: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    return definition_id_of(row)


def carrier_of(row: Mapping[str, Any]) -> dict[str, Any]:
    """The carrier figures of a pack row (a pack animal, a cart, hired or owned); {} for anything else."""
    definition = _definition(row).removesuffix(HIRED)
    found = CARRIERS.get(definition)
    return dict(found[1]) if found else {}


def is_hired(row: Mapping[str, Any]) -> bool:
    return _definition(row).endswith(HIRED)


def bulk_of(simulation: Mapping[str, Any], definition: str) -> int:
    """A trade good's bulk per unit: the world's figure, else its group's; 0 for what is not a trade good."""
    good = _d(_d(economy_of(_d(_sections.world_model_of(simulation))).get("goods")).get(definition))
    if good:
        return _int(good.get("bulk"))
    from app.apps.rpg.rules.interactions.gear_items import definition as definition_row

    row = definition_row(simulation, definition)
    if _s(_d(row.get("gear")).get("kind")) != "goods":
        return 0
    group = _s(row.get("goods_group"))
    return _int(row.get("bulk")) if isinstance(row.get("bulk"), int) else F.BULK.get(group, 1)


def load(simulation: Mapping[str, Any]) -> int:
    """The bulk of the trade goods the hero carries."""
    return sum(bulk_of(simulation, _definition(row)) * max(1, _int(row.get("qty") or row.get("quantity")))
               for row in _items(simulation) if _s(_d(row.get("gear")).get("kind")) == "goods")


def goods_carried(simulation: Mapping[str, Any]) -> list[tuple[str, str, int, int]]:
    """The trade goods the hero carries, as (item id, definition, count, worth at base): not quest items."""
    goods = _d(economy_of(_d(_sections.world_model_of(simulation))).get("goods"))
    out = []
    for row in _items(simulation):
        definition = _definition(row)
        if definition in goods and not row.get("quest_item"):
            count = max(1, _int(row.get("qty") or row.get("quantity")))
            out.append((_s(row.get("item_id") or row.get("id")), definition, count,
                        _int(_d(goods[definition]).get("base")) * count))
    return out


def worth(simulation: Mapping[str, Any]) -> int:
    """What the trade goods the hero carries are worth at their base prices (a loaded hero is a target, section 20)."""
    goods = _d(economy_of(_d(_sections.world_model_of(simulation))).get("goods"))
    return sum(_int(_d(goods.get(_definition(row))).get("base")) * max(1, _int(row.get("qty") or row.get("quantity")))
               for row in _items(simulation) if _s(_d(row.get("gear")).get("kind")) == "goods")


def capacity(simulation: Mapping[str, Any], day: int) -> int:
    """How much bulk the hero can carry: by hand, and with each carrier held (a hired one through its last day)."""
    total = F.HAND_BULK
    for row in _items(simulation):
        figures = carrier_of(row)
        if figures and (not is_hired(row) or _int(row.get(HIRED_UNTIL)) >= day):
            total += figures["carries"] * max(1, _int(row.get("qty") or row.get("quantity")))
    return total


def room(simulation: Mapping[str, Any], day: int) -> int:
    return max(0, capacity(simulation, day) - load(simulation))


def pace_k(simulation: Mapping[str, Any]) -> int:
    """The party's walking pace in thousandths with what slows it: the slowest carrier held (×1 with none)."""
    return F.K + max((carrier_of(row).get("slows_k", 0) for row in _items(simulation)), default=0)


def slowed(simulation: Mapping[str, Any], minutes: int) -> int:
    """A journey's minutes with what slows it: the slowest carrier held."""
    share = pace_k(simulation) - F.K
    return minutes if not share or minutes <= 0 else F.half_up(minutes * (F.K + share), F.K)


def daily(simulation: Mapping[str, Any], *, from_day: int, to_day: int) -> tuple[list[StateChange], list[str]]:
    """Each day's upkeep of the carriers the hero owns, for the days ``from_day`` to ``to_day``, and the hired ones
    gone back once their day is over. Upkeep goes to the food holder of the settlement the hero is in when the world
    tick begins, else to the sink; what the purse can't pay is let go (the animals graze)."""
    changes: list[StateChange] = []
    lines: list[str] = []
    days = to_day - from_day + 1
    if days <= 0:
        return changes, lines
    due = 0
    for row in _items(simulation):
        figures = carrier_of(row)
        if not figures:
            continue
        if is_hired(row):
            if _int(row.get(HIRED_UNTIL)) < to_day:
                changes.append(ItemRemoved(item_id=_s(row.get("item_id")), quantity=max(1, _int(row.get("qty"))),
                                           definition_id=_definition(row)))
                lines.append(f"The hired {_s(row.get('name')).casefold() or 'carrier'} goes back to its owner.")
            continue
        due += figures["upkeep"] * max(1, _int(row.get("qty") or row.get("quantity"))) * days
    from app.apps.rpg.rules.economy.trade import purse

    paid = min(due, purse(simulation))
    if paid:
        changes.insert(0, PurseChanged(delta_copper=-paid, reason="upkeep of your animals", counterparty=_payee(simulation)))
    return changes, lines


def _payee(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.survival import land_of

    world = _d(_sections.world_model_of(simulation))
    location = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    settlement = _s(land_of(_d(_d(world.get("locations")).get(location))).get("settlement"))
    holder = f"{HOLDER_PREFIX}{settlement}:food"
    book = _d(_sections.world_economy_of(simulation))
    return holder if settlement and _book.part_of(book, holder) else UPKEEP_ON_THE_ROAD


__all__ = ["goods_carried", "HIRED", "HIRED_UNTIL", "UPKEEP_ON_THE_ROAD", "bulk_of", "capacity", "carrier_of", "daily", "is_hired",
           "load", "room", "slowed", "worth"]
