"""Animals a world's sellers have (docs/rpg/design/living-nature.md, 5.1 and 9): what may be sold, what it costs, and
buying one. Pure.

The seller of riding and pack animals (``economy/markets``) sells them too: one of each kind at a time. A bought animal
joins the hero with less trust than one won with food (Q-1034), and a hero keeps one at a time.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import AnimalJoined, StateChange
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules import ecology
from app.apps.rpg.rules.nature import winning

TYPE = "animal"  # an offer's item of this kind walks off beside the hero, never in the pack


def can_be_sold(definition: Mapping[str, Any]) -> bool:
    """Whether a kind of creature may be anybody's to sell: a beast, or one its author calls tame; no person, and not
    one of a kind."""
    tame = definition.get("tame")
    return (tame is not False and definition.get("kind") != "humanoid" and not ecology.is_unique(definition)
            and (tame is True or winning.told_a_beast(definition)))


def for_sale(simulation: Mapping[str, Any], meal: int) -> dict[str, dict[str, Any]]:
    """The kinds the world's sellers have, by creature: the name and the price in copper, ``meal`` being the world's."""
    return {creature: {"name": _s(row.get("name")) or "Animal", "price": max(1, int(row["price_meals"]) * int(meal))}
            for creature, row in sorted(ecology.definitions(simulation).items())
            if int(row.get("price_meals") or 0) > 0 and can_be_sold(row)}


def offers(holder: str, sold: Mapping[str, Any]) -> list[dict[str, Any]]:
    """An animal seller's offers of them: one of each in stock, another a day later."""
    return [{"offer_id": f"{holder}:{creature}", "offer_key": creature, "provider_id": holder, "label": _s(_d(row).get("name")),
             "service_kind": "shop_goods", "price": Purse.of_copper(int(_d(row).get("price") or 1)).model_dump(),
             "stock": 1, "restock_per_day": 1,
             "effects": {"items_added": [{"item_id": creature, "name": _s(_d(row).get("name")), "quantity": 1, "type": TYPE}]}}
            for creature, row in sorted(sold.items())]


def is_animal(item: Mapping[str, Any]) -> bool:
    return item.get("type") == TYPE


def sells_animal(offer: Mapping[str, Any]) -> bool:
    return any(is_animal(_d(item)) for item in _l(_d(offer.get("effects")).get("items_added")))


def refused(simulation: Mapping[str, Any], offer: Mapping[str, Any]) -> str:
    """Why the hero can't buy an animal now ("" for no reason): they have one."""
    kept = winning.animal_kept(simulation) if sells_animal(offer) else {}
    if not kept:
        return ""
    return f"You have {_s(kept.get('name'))} already, and one animal is all you can look after. Let it go first."


def bought(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> list[StateChange]:
    from app.apps.rpg.rules.nature import animals
    from app.apps.rpg.rules.nature.course import DAY
    from app.apps.rpg.rules.routines import clock

    kind = winning.definition_of(simulation, _s(item.get("item_id")))
    return [animals.first_row(simulation, kind, trust="bought", day=clock(simulation) // DAY)] if kind else []


def told(made: list[StateChange]) -> list[str]:
    """What is said of an animal just bought: where it is."""
    from app.apps.rpg.rules.nature import animals

    rows = [change.animal for change in made if isinstance(change, AnimalJoined)]
    return [f"The {_s(row.get('name'))} " + ("comes with you, not yet sure of you." if row.get("place") == animals.WITH
                                              else "can't come in here, and waits outside.") for row in rows]


__all__ = ["TYPE", "bought", "can_be_sold", "for_sale", "is_animal", "offers", "refused", "sells_animal", "told"]
