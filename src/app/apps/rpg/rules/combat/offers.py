"""What the hero could do with the points of their turn besides strike and walk, and what each costs
(docs/rpg/design/action-points.md, 3, 4 and 8): the one list the fight's end of a turn, the buttons, the cards and the
refusals ask. Pure reads of a campaign."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat import hero_turn, points
from app.apps.rpg.rules.combat.fighters import blow_price


def ability_prices(document: Mapping[str, Any]) -> dict[str, int]:
    """Each of the hero's abilities ready to use in the fight now, and its price."""
    simulation = _d(_sections.simulation_state_of(document))
    combat, weapon = _d(_sections.combat_state_of(simulation)), blow_price(simulation)
    ready: dict[str, int] = {}
    for row in ability_use.known(document):
        effect = ability_use.in_fight(row)
        if (_s(row.get("kind") or "active") != "active" or ability_use.gives_nothing(document, row) or ability_use.not_ready(document, row)
                or (effect.strikes and hero_turn.times(combat, "striking_ability"))
                or hero_turn.times(combat, f"ability:{_s(row.get('name'))}") >= effect.a_turn):
            continue
        ready[_s(row.get("ability_id"))] = ability_use.price(row, weapon)
    return ready


def item_price(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> int:
    """What using something carried costs: its own price, else four (Q-654)."""
    return points.price(_d(item.get("gear")).get("points", _d(item.get("fields")).get("points")), points.USE_ITEM)


def item_prices(document: Mapping[str, Any]) -> dict[str, int]:
    """Each thing the hero carries that would do something now, and its price."""
    from app.apps.rpg.rules.interactions.items import inventory_items, use_item

    simulation = _d(_sections.simulation_state_of(document))
    return {_s(item.get("item_id")): item_price(simulation, item) for item in inventory_items(simulation)
            if _s(item.get("item_id")) and not use_item(simulation, _s(item["item_id"])).refused}


def in_hand_prices(document: Mapping[str, Any]) -> dict[str, int]:
    """Each weapon or shield the hero carries and hasn't in hand, and what taking it in hand costs."""
    from app.apps.rpg.rules.interactions.equipment_runtime import item_equipment
    from app.apps.rpg.rules.interactions.items import inventory_items, is_worn

    simulation = _d(_sections.simulation_state_of(document))
    return {_s(item.get("item_id")): points.TAKE_IN_HAND for item in inventory_items(simulation)
            if _s(item_equipment(dict(item)).get("slot")) in {"main_hand", "off_hand"} and not is_worn(simulation, item)}


def others(document: Mapping[str, Any]) -> tuple[int, ...]:
    """The prices of everything but a blow and the way to a foe, for whether the hero's turn can go on."""
    return (*ability_prices(document).values(), *item_prices(document).values(), *in_hand_prices(document).values())


def view(document: Mapping[str, Any]) -> dict[str, Any]:
    """Every price the play screen shows in a fight, and the turn's points; {} with no fight on."""
    simulation = _d(_sections.simulation_state_of(document))
    combat = _d(_sections.combat_state_of(simulation))
    if combat.get("active") is not True:
        return {}
    return {**hero_turn.view(combat), "blow": blow_price(simulation), "close_in": points.CLOSE_IN,
            "step_clear": points.STEP_CLEAR, "abilities": ability_prices(document), "items": item_prices(document),
            "in_hand": in_hand_prices(document), "log": len(_l(combat.get("combat_log")))}


__all__ = ["ability_prices", "in_hand_prices", "item_price", "item_prices", "others", "view"]
