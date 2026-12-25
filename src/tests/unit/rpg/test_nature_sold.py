"""Animals a world's sellers have, and what its author writes of beasts and food (docs/rpg/design/living-nature.md, 5.1
and 9)."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.genesis.worlds.nature_checks import food_findings, sold_findings, uses_nature
from app.apps.rpg.genesis.worlds.published_bestiary import bestiary_mechanics
from app.apps.rpg.genesis.worlds.published_items import published_items
from app.apps.rpg.genesis.worlds.world_play_sections import parse_play_sections
from app.apps.rpg.rules import ecology
from app.apps.rpg.rules.crime import steal
from app.apps.rpg.rules.economy import trade, wares
from app.apps.rpg.rules.nature import animal_food, animals, sold, winning
from src.tests.unit.rpg.nature_country import country
from src.tests.unit.rpg.test_nature_animals import HORSE, RATIONS, WOLF, _food, _hills, _kept

DOG = {**WOLF, "definition_id": "dog", "name": "Farm Dog", "tame": True, "bred": True, "price_meals": 12, "diet": "both"}
GOLEM = {**WOLF, "definition_id": "golem", "name": "Brass Hound", "kind": "construct", "price_meals": 40, "tame": True}
STATS = {"level": 1, "hp": 9, "defense": 11, "damage_min": 1, "damage_max": 4, "accuracy_bonus": 1, "xp_value": 10}


def _market(*, here: str = "town") -> dict[str, Any]:
    """The town's seller of animals, with what the world has for sale, and the hero with coin beside them."""
    document = _hills(RATIONS, here=here, creatures=(WOLF, HORSE, DOG, GOLEM))
    simulation = document["simulation_state"]
    model = simulation["world_model"]
    model.setdefault("providers", {})["stock"] = {"provider_id": "stock", "provider_name": "The stock seller",
                                                  "location_id": here, "service_kinds": ["shop_goods"], "stands": True}
    model.setdefault("offers", {})["stock"] = sold.offers("stock", sold.for_sale(simulation, 10))
    simulation["player_state"]["currency"] = {"gold": 90, "silver": 0, "copper": 0}
    return document


def test_a_world_sells_the_beasts_it_prices_and_whatever_it_calls_tame() -> None:
    simulation = _hills(creatures=(WOLF, DOG, GOLEM))["simulation_state"]
    assert sold.for_sale(simulation, 20) == {"dog": {"name": "Farm Dog", "price": 240},
                                             "golem": {"name": "Brass Hound", "price": 800}}
    for never in ({"tame": False}, {"kind": "humanoid"}, {"unique": True}, {"kind": "undead", "tame": None}):
        assert not sold.can_be_sold({**DOG, **never}), never


@pytest.mark.parametrize("creature", [DOG, GOLEM])
def test_a_bought_animal_joins_trusting_less_than_one_won(creature: dict[str, Any]) -> None:
    document = _market()
    bought = trade.buy(document["simulation_state"], f"stock:{creature['definition_id']}", "stock")
    assert not bought.refused, bought.lines
    (joined,) = [change for change in bought.changes if isinstance(change, c.AnimalJoined)]
    assert (joined.animal["creature"], joined.animal["trust"]) == (creature["definition_id"], 25)
    assert not any(isinstance(change, c.ItemAdded) for change in bought.changes)
    after = reduce(document, [joined])[0]["simulation_state"]
    assert animals.animal(after)["name"] == creature["name"]
    assert any(creature["name"] in line for line in bought.lines)


def test_a_hero_with_an_animal_is_sold_no_other() -> None:
    document = _kept(_market())
    refused = trade.buy(document["simulation_state"], "stock:dog", "stock")
    assert refused.refused and not refused.changes
    assert "one animal is all you can look after" in refused.lines[0]


def test_an_animal_is_nothing_to_pocket_or_to_pack() -> None:
    simulation = _market()["simulation_state"]
    tried = steal.stall(simulation, "stock:dog", turn_key="t")
    assert tried.refused and not tried.changes and "isn't a thing you can pocket" in " ".join(tried.lines)
    offer = simulation["world_model"]["offers"]["stock"][0]
    assert wares._seen(simulation, offer) == ()


def test_one_bred_to_be_sold_is_met_nowhere() -> None:
    simulation = _hills(creatures=(WOLF, DOG))["simulation_state"]
    dog = ecology.definitions(simulation)["dog"]
    places = simulation["world_model"]["locations"]
    assert not any(ecology.lives_at(simulation, dog, place, anytime=always) for place in places for always in (True, False))
    assert any(ecology.lives_at(simulation, {**dog, "bred": False}, place) for place in places)
    assert ecology.whereabouts(simulation, dog) == "It is bred and sold, and none of its kind runs wild."


# -- what an author writes (section 9) ------------------------------------------------------------------------------------
def _canon(*rows: dict[str, Any], items: tuple[dict[str, Any], ...] = ()) -> dict[str, Any]:
    return {"regions": [{"id": "region:vale", "name": "Vale"}], "items": list(items),
            "bestiary": [{"name": row["id"].split(":")[1].title(), "threat": "low", "traits": [], "stats": STATS, **row}
                         for row in rows]}


def _creatures(canon: dict[str, Any]) -> dict[str, Any]:
    return bestiary_mechanics(SimpleNamespace(canon=canon, revision=1))["creatures"]


def test_what_an_author_says_of_a_beast_reaches_the_campaign() -> None:
    told = _creatures(_canon({"id": "creature:dog", "tame": True, "diet": "meat", "large": True, "price_meals": 12,
                              "bred": True}, {"id": "creature:wolf"}, {"id": "creature:whisperer"}))
    dog = told["creature:dog"]
    assert (dog["tame"], dog["diet"], dog["large"], dog["price_meals"], dog["bred"]) == (True, "meat", True, 12, True)
    assert not {"tame", "diet", "large", "price_meals", "bred"} & set(told["creature:wolf"])
    assert winning.told_a_beast(told["creature:wolf"])  # its name says so
    assert not winning.told_a_beast(told["creature:whisperer"])  # nothing does: a beast by default can't be won


def _faults(canon: dict[str, Any]) -> list[str]:
    return [*sold_findings(SimpleNamespace(canon=canon, revision=1), parse_play_sections(canon)[0]), *food_findings(canon)]


@pytest.mark.parametrize("row, faults", [
    ({"id": "creature:wolf", "price_meals": 5}, 0),
    ({"id": "creature:wolf", "price_meals": 5, "tame": False}, 1),
    ({"id": "creature:whisperer", "price_meals": 5}, 1),
    ({"id": "creature:whisperer", "price_meals": 5, "tame": True}, 0),
    ({"id": "creature:wolf", "bred": True}, 1),  # bred, and nobody sells it
])
def test_an_author_is_told_of_an_animal_nobody_can_sell(row: dict[str, Any], faults: int) -> None:
    assert len(_faults(_canon(row))) == faults


def test_what_food_is_made_of_goes_from_a_bundle_to_the_pack_and_the_animal() -> None:
    ham = {"id": "item:ham", "name": "Smoked Ham", "type": "food", "kcal": 1500, "food_of": "meat"}
    canon = _canon(items=(ham,))
    assert not _faults(canon) and uses_nature({"revision": {"canon": canon}})
    assert _faults(_canon(items=({**ham, "food_of": "stone"},))) == ["item_food_of_unknown:items:item:ham"]
    (kept,) = published_items(canon)
    assert kept["food_of"] == "meat"
    document = country(here="town")
    (added,) = trade.bought_items(document["simulation_state"], {**kept, "item_id": "item:ham", "quantity": 1},
                                  label="Smoked Ham", count=2, offer_copper=10)
    pack = reduce(document, [added])[0]["simulation_state"]
    (row,) = [item for item in pack["player_state"]["inventory_state"]["items"] if item.get("definition_id") == "item:ham"]
    assert row["food_of"] == "meat"
    pack["player_state"]["inventory_state"]["items"].append(_food("Barley", 1500, 4, food_of="plants"))
    assert [one.item_id for one in animal_food.in_pack(pack, WOLF)] == [row["item_id"]] * 2
