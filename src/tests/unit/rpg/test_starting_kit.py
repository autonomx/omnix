"""An opening gives its hero a proper weapon (improvements-after-vesper-9.md, section 2): it is made at the level the
opening names, so that it grows with the hero, and it is in the hand."""
from __future__ import annotations

from types import SimpleNamespace

from app.apps.rpg.genesis.worlds.gear_kit import in_hand, starting_pack, with_definitions
from app.apps.rpg.genesis.worlds.launch_repair_service import opening_starting_kit
from app.apps.rpg.genesis.worlds.published_world_setup import opening_kit

_KNOWN = {"item:sword", "item:bread"}


def test_an_entrys_kit_is_read_and_what_the_world_lacks_is_left_out() -> None:
    kit = opening_starting_kit({"starting_kit": {
        "equipment": [{"slot": "Weapon", "id": "item:sword", "level": 3}, {"slot": "Cloak", "id": "kit:travel-cloak"},
                      {"slot": "Helmet", "id": "item:crown"}, "a hat"],
        "inventory": [{"id": "item:bread", "quantity": 2}, {"id": "item:bread", "quantity": "many"}, {"id": "item:none"}],
        "currency": {"silver": 5, "gold": -3, "shells": 9}}}, _KNOWN)
    assert kit == {
        "equipment": [{"slot": "Weapon", "id": "item:sword", "level": 3}, {"slot": "Cloak", "id": "kit:travel-cloak"}],
        "inventory": [{"id": "item:bread", "quantity": 2}, {"id": "item:bread", "quantity": 1}],
        "currency": {"gold": 0, "silver": 5}}


def test_an_entry_with_no_kit_changes_nothing() -> None:
    for opening in ({}, {"starting_kit": None}, {"starting_kit": ["Role tool"]}, {"starting_resources": ["Role tool"]},
                    {"starting_kit": {"equipment": "a sword", "inventory": None, "currency": []}}):
        assert opening_starting_kit(opening, _KNOWN) == {}


def _world() -> dict:
    return {"items": [{"id": "item:sword", "name": "Guard's Sword", "type": "weapon", "rarity": "common"},
                      {"id": "item:pike", "name": "Old Spear", "type": "weapon", "rarity": "common"}]}


def _rows(pack: list[dict], name: str) -> list[dict]:
    return next(row for row in pack if row["name"] == name)["gear"]["table"]


def test_a_weapon_made_at_a_level_grows_with_the_hero() -> None:
    canon = SimpleNamespace(canon=_world())
    opening = SimpleNamespace(starting_resources={"equipment": [{"slot": "Weapon", "id": "item:sword", "level": 3},
                                                                {"slot": "Cloak", "id": "kit:travel-cloak"}]})
    kit = opening_kit(canon, opening, equipment=[{"slot": "Weapon", "name": "Iron Dagger"}],
                      inventory=[{"id": "iron_dagger", "name": "Iron Dagger"}])
    assert kit["equipment"] == [{"slot": "Weapon", "name": "Guard's Sword"}, {"slot": "Cloak", "name": "Travel Cloak"}]
    _, pack = starting_pack(_world(), kit["inventory"])
    _, plain = starting_pack(_world(), [{"id": "item:sword", "name": "Guard's Sword"}])
    assert [row["name"] for row in pack] == ["Guard's Sword", "Travel Cloak"]
    # One row of figures for each level it was made for; at the first level it is no better than any other.
    assert len(_rows(pack, "Guard's Sword")) == 3 and len(_rows(plain, "Guard's Sword")) == 1
    assert _rows(pack, "Guard's Sword")[0] == _rows(plain, "Guard's Sword")[0]


def test_a_worlds_own_water_skin_is_the_games_waterskin() -> None:
    """The starter town's hero set out with a "Water Skin" that never filled beside the "Waterskin" that does."""
    world = with_definitions({"items": [{"id": "item:water-skin", "name": "Water Skin", "type": "drink"}]})
    _, pack = starting_pack(world, [{"id": "item:water-skin"}, {"id": "item:waterskin", "name": "Waterskin"}])
    assert [(row["id"], row["name"], row["quantity"]) for row in pack] == [("item:waterskin", "Waterskin", 2)]


def test_the_first_weapon_picked_is_in_the_hand() -> None:
    _, pack = starting_pack(_world(), [{"id": "item:sword"}, {"id": "item:pike"}, {"id": "kit:torch"}])
    worn = [{"slot": "Weapon", "name": "Guard's Sword"}, {"slot": "Cloak", "name": "Travel Cloak"}]
    assert in_hand(worn, ["kit:torch", "item:pike", "item:sword"], pack) == [
        {"slot": "Weapon", "name": "Old Spear"}, {"slot": "Cloak", "name": "Travel Cloak"}]
    assert in_hand(worn, ["kit:torch"], pack) == worn and in_hand(worn, [], pack) == worn
