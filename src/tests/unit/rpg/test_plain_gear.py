"""Plain gear at the tool stalls of a world where nobody sells any (docs/rpg/design/economy.md)."""
from __future__ import annotations

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.economy import trade
from app.apps.rpg.rules.economy.plain_gear import with_plain_gear
from app.apps.rpg.rules.interactions.gear_items import with_gear

STALL = "holder:loc:town:tools"
LAMP = {"id": "item:ebb-lamp", "name": "Ebb Lamp", "type": "tool", "rarity": "common"}
FORK = {"id": "item:fork", "name": "Tuning Blade", "type": "weapon", "rarity": "epic"}


def _world(*sellers: tuple[str, str], items: tuple[dict, ...] = (LAMP, FORK)) -> dict:
    offers: dict = {STALL: [{"offer_id": f"{STALL}:goods:tools", "offer_key": "goods:tools", "label": "Tools"}]}
    for seller, item_id in sellers:
        offers[seller] = [{"offer_id": f"{seller}:it", "label": "It", "service_kind": "shop_goods",
                           "effects": {"items_added": [{"item_id": item_id, "name": "It", "quantity": 1}]}}]
    return with_gear({
        "locations": {"loc:town": {"name": "Town", "kind": "town"}}, "items": [dict(item) for item in items],
        "providers": {STALL: {"provider_id": STALL, "provider_name": "Tool stall", "location_id": "loc:town",
                              "settlement": "loc:town", "stands": True, "service_kinds": ["market"]}},
        "offers": offers})


def _labels(world: dict) -> list[str]:
    return [offer["label"] for offer in world["offers"][STALL]]


def test_a_tool_stall_sells_plain_gear_and_the_worlds_common_things_where_nobody_sells_a_weapon() -> None:
    world = with_plain_gear(_world(("npc:ada", "item:bread")), "dark fantasy")
    assert _labels(world) == ["Tools", "Iron Dagger", "Plain Spear", "Leather Jerkin", "Wooden Shield", "Travel Cloak",
                              "Torch", "Hand Axe", "Rope Coil", "Field Kit", "Ebb Lamp"]  # never the epic blade
    kinds = {key: row["gear"]["kind"] for key, row in world["item_definitions"].items()}
    assert (kinds["kit:plain-spear"], kinds["kit:leather-jerkin"], kinds["kit:wooden-shield"]) == (
        "polearm", "light_armour", "shield")
    assert all(trade.copper(offer["price"]) > 0 for offer in world["offers"][STALL][1:])
    assert with_plain_gear(world, "dark fantasy")["offers"] == world["offers"]  # asked again, nothing twice


def test_a_world_to_come_sells_its_own_plain_things() -> None:
    labels = _labels(with_plain_gear(_world(), "cyberpunk"))
    assert "Utility Knife" in labels and "Padded Jacket" in labels and "Iron Dagger" not in labels


def test_a_world_where_somebody_sells_a_weapon_is_left_as_it_is() -> None:
    world = _world(("npc:smith", "item:fork"))
    assert with_plain_gear(world, "fantasy") == world


def test_what_the_stall_sells_is_bought_as_gear() -> None:
    world = with_plain_gear(_world(), "fantasy")
    campaign = {"simulation_state": {
        "world_model": world, "present_npc_state": {"present_npc_ids": []},
        "player_state": {"location_id": "loc:town", "currency": {"gold": 9},
                         "inventory_state": {"currency": {"gold": 9}, "items": []}}}}
    bought = trade.buy(campaign["simulation_state"], f"{STALL}:kit:leather-jerkin")
    after, _ = reduce(campaign, bought.changes)
    kept = after["simulation_state"]["player_state"]["inventory_state"]["items"]
    assert [(row["name"], row["gear"]["kind"]) for row in kept] == [("Leather Jerkin", "light_armour")]
