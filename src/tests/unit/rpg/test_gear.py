"""Gear and items, phase 1 (docs/rpg/design/gear-and-items.md): kinds, numbers from the level's band, instances made
from definitions, their ids and merges, uniques, the pure projection, both hands, selling by value and the upgrade."""
from __future__ import annotations

import gzip
import json
from copy import deepcopy
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.budgets import derived as derived_budget
from app.apps.rpg.rules.interactions import gear
from app.apps.rpg.rules.interactions.equipment_runtime import BARE_HANDS, project_equipment_stats
from app.apps.rpg.rules.interactions.gear_items import derived, make
from app.apps.rpg.rules.interactions.items import equip_item
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURES = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5"


def _band(level: int, slot: str):
    return derived_budget(level).items[slot or "tool"]


@pytest.mark.parametrize(("name", "type_word", "kind"), [
    ("Longbow of the Boreal Wind", "weapon", "bow"),
    ("Shadow Leather Armor +2", "armor", "light_armour"),
    ("Plate Armor", "armor", "heavy_armour"),
    ("Half-plate", "armor", "medium_armour"),  # one token: never "plate"
    ("Cloak of the Owl", "clothing", "cloak"),
    ("Band of Keen Senses", "ring", "ring"),
    ("Focus Crystal", "tool", "focus"),
    ("Sword of the Hammer Lords", "weapon", "blade"),  # the head comes before "of"
    ("Hammer Sword", "weapon", "blade"),  # of two as long, the last
    ("Throwing Knife", "weapon", "thrown"),  # the longest phrase wins
    ("Hand Axe", "weapon", "blade"),
    ("Iron Dagger", "weapon", "knife"),
    ("Trickster's Elbow", "weapon", "blade"),  # whole tokens: "elbow" is no bow; nothing matched: the plain kind
    ("Rope", "goods", "curio"),  # a made seller's plain goods have no word step (Q-29)
    ("Bright Blade", "quest", "quest"),
    ("Lantern Bread", "food", "food"),
    ("Healing Draught", "", "potion"),  # a loose row: its name says what it is
])
def test_an_items_kind_is_found_from_its_type_and_the_words_of_its_name(name: str, type_word: str, kind: str) -> None:
    assert gear.classify(name, type_word=type_word).kind == kind


def test_a_worlds_words_come_first_and_an_authored_kind_wins() -> None:
    assert gear.classify("Coil Needler", type_word="weapon", world_words={"needler": "rifle"}).kind == "rifle"
    assert gear.classify("Oak Staff", type_word="tool", world_words={"staff": ["focus", "blunt"]}).kind == "focus"
    assert gear.classify("Oak Staff", type_word="weapon", world_words={"staff": ["focus", "blunt"]}).kind == "blunt"
    assert gear.classify("Strange Thing", type_word="aether device", world_types={"aether device": "tool"}).kind == "curio"
    assert gear.classify("Plain Sword", type_word="weapon", authored_kind="polearm").kind == "polearm"


@pytest.mark.parametrize(("level", "knife", "blade", "heavy", "legendary", "armour"), [
    (1, (1, 3), (1, 3), (1, 3), (2, 4), (1, 1, 1)),
    (3, (2, 6), (2, 6), (2, 6), (3, 8), (1, 2, 2)),
    (6, (3, 9), (4, 9), (3, 9), (4, 11), (1, 3, 4)),
    (10, (5, 14), (6, 14), (5, 14), (7, 18), (2, 4, 6)),
])
def test_numbers_come_from_the_levels_band_at_the_items_place(level, knife, blade, heavy, legendary, armour) -> None:
    """Section 4's table: the level sets the scale, rarity the place; a weapon's kind is in what a
    blow of it costs, not in its numbers (action-points.md, 3)."""
    def damage(kind: str, rarity: str = "common") -> tuple[int, int]:
        stats = gear.numbers(kind, level, gear.position(rarity), _band)
        return stats["damage_min"], stats["damage_max"]

    assert (damage("knife"), damage("blade"), damage("heavy"), damage("blade", "legendary")) == (
        knife, blade, heavy, legendary)
    assert tuple(gear.numbers(kind, level, 0.5, _band)["armor"]
                 for kind in ("light_armour", "medium_armour", "heavy_armour")) == armour


def test_an_item_is_grown_into_by_its_progression_table() -> None:
    snap = gear.snapshot(gear.Made("item:bow", "bow", "epic", level=10), _band)
    damage = {wearer: (gear.row_for(snap, wearer)["damage_min"], gear.row_for(snap, wearer)["damage_max"])
              for wearer in (1, 2, 3, 4, 6, 8, 10, 14)}
    assert damage == {1: (1, 4), 2: (2, 5), 3: (2, 7), 4: (2, 8), 6: (3, 11), 8: (4, 14), 10: (5, 17), 14: (5, 17)}
    assert snap["level"] == 10 and snap["handling"] == ["two_handed", "ranged"]


def test_an_authored_ceiling_is_kept_to_the_band_and_never_raised() -> None:
    snap = gear.snapshot(gear.Made("item:oath", "blade", "legendary", level=15,
                                   authored={"damage_min": 5, "damage_max": 10, "accuracy_bonus": 3}), _band)
    assert gear.row_for(snap, 15) == {"damage_min": 5, "damage_max": 10, "accuracy_bonus": 3, "range": 1}
    clamped, told = gear.clamp_authored("blade", 1, {"damage_min": 2, "damage_max": 9, "accuracy_bonus": 4}, _band)
    assert clamped == {"damage_min": 2, "damage_max": 4, "accuracy_bonus": 1} and len(told) == 2


def test_heavy_armour_is_made_no_lower_than_its_first_level() -> None:
    snap = gear.snapshot(gear.Made("item:plate", "heavy_armour", level=1), _band)
    assert snap["level"] == 4 and gear.row_for(snap, 1)["stealth_penalty"] == 2


def test_ids_come_from_the_snapshot_and_differ_only_where_the_snapshots_do() -> None:
    blade = gear.snapshot(gear.Made("item:sword", "blade", level=3), _band)
    again = gear.snapshot(gear.Made("item:sword", "blade", level=3), _band)
    higher = gear.snapshot(gear.Made("item:sword", "blade", level=4), _band)
    assert gear.instance_id(blade) == gear.instance_id(again) == f"item:sword@3~{blade['fingerprint']}"
    assert gear.instance_id(higher) != gear.instance_id(blade)
    potion = gear.snapshot(gear.Made("item:potion", "potion", paid=30), _band)
    assert gear.instance_id(potion) == f"item:potion~{potion['fingerprint']}" and "level" not in potion
    relic = gear.snapshot(gear.Made("item:relic", "quest", "legendary"), _band)
    assert gear.instance_id(relic) == "item:relic" and relic == {"definition_id": "item:relic", "kind": "quest"}
    skin = gear.snapshot(gear.Made("item:waterskin", "drink", refillable=True), _band)
    assert gear.instance_id(skin) == "item:waterskin"


def _aurelia() -> dict:
    return upcast_campaign_document(json.loads(gzip.decompress((FIXTURES / "aurelia.json.gz").read_bytes())))


def _pack(document: dict) -> list[dict]:
    return document["simulation_state"]["player_state"]["inventory_state"]["items"]


def test_two_different_instances_never_merge_and_a_unique_is_made_once() -> None:
    document = _aurelia()
    added = c.ItemAdded(item_id="item:x", name="X", definition_id="item:x", gear={"kind": "blade", "fingerprint": "a"})
    document, _ = reduce(document, [added])
    with pytest.raises(ChangeRejected):
        reduce(document, [added.model_copy(update={"gear": {"kind": "blade", "fingerprint": "b"}})])
    unique = c.ItemAdded(item_id="item:crown", name="Crown", definition_id="item:crown", made=True,
                         gear={"kind": "ring", "unique": True, "fingerprint": "u"})
    document, _ = reduce(document, [unique])
    assert "item:crown" in document["simulation_state"]["player_state"]["inventory_state"]["uniques_made"]
    with pytest.raises(ChangeRejected):
        reduce(document, [unique])  # made again, even after the first is gone
    moved = unique.model_copy(update={"made": False})  # moved, not made: picking up, a member's hand-back
    reduce(document, [moved])


def test_the_projection_reads_snapshots_purely_and_adds_nothing_to_a_weapon() -> None:
    document = _aurelia()
    simulation = document["simulation_state"]
    for slot in list(simulation["player_state"]["inventory_state"]["equipment"]):
        simulation["player_state"]["inventory_state"]["equipment"].pop(slot)
    before = deepcopy(simulation)
    assert {key: project_equipment_stats(simulation)["stats"][key] for key in BARE_HANDS} == BARE_HANDS
    simulation["player_state"]["level"] = 6
    sword = make(simulation, "kit:iron-dagger", level=6)
    document, _ = reduce(document, [sword, c.ItemEquipped(slot="main_hand", item_id=sword.item_id)])
    simulation = document["simulation_state"]
    stats = project_equipment_stats(simulation)["stats"]
    assert (stats["damage_min"], stats["damage_max"]) == (3, 9)  # a level 6 knife, nothing added
    snapshot = deepcopy(simulation)
    project_equipment_stats(simulation)
    assert simulation == snapshot and before != simulation  # reading writes nothing


def test_a_two_handed_weapon_and_a_shield_take_each_others_place() -> None:
    document = _aurelia()
    simulation = document["simulation_state"]
    for row in ({"id": "item:greataxe", "name": "Greataxe", "type": "weapon"},
                {"id": "item:buckler", "name": "Buckler", "type": "shield"}):
        simulation["world_model"]["items"].append({**row, "gear": derived(simulation["world_model"], row)})
    axe, shield = make(simulation, "item:greataxe"), make(simulation, "item:buckler")
    document, _ = reduce(document, [axe, shield, c.ItemEquipped(slot="off_hand", item_id=shield.item_id)])
    taken = equip_item(document["simulation_state"], axe.item_id)
    assert taken.lines == ["You sling your Buckler to take up the Greataxe."]
    document, _ = reduce(document, taken.changes)
    worn = document["simulation_state"]["player_state"]["inventory_state"]["equipment"]
    assert worn["main_hand"] == axe.item_id and "off_hand" not in worn
    back = equip_item(document["simulation_state"], shield.item_id)
    assert back.lines == ["You put away the Greataxe to take up the Buckler."]


def test_selling_pays_no_more_than_a_share_of_the_cheapest_offer_for_it() -> None:
    from tests.unit.rpg.test_trade_rule import _campaign, _with_armoury

    from app.apps.rpg.rules.economy.trade import sell

    campaign = _with_armoury(_campaign(purse=0))
    simulation = campaign["simulation_state"]
    dear = make(simulation, "healing_potion", paid=500, fallback={"name": "Healing Potion", "type": "potion"})
    campaign, _ = reduce(campaign, [dear])
    # Rhea sells no potion: she pays a share of what it is worth (500 copper), but never more than that share of
    # the cheapest any seller of the world asks for it (Brindle's 3 silver), so no trade loop pays.
    sale = sell(campaign["simulation_state"], dear.item_id, "npc:rhea")
    assert sale.lines == ["You sell the Healing Potion to Captain Rhea for 1 silver, 5 copper."]
    assert sale.changes[0] == c.ItemRemoved(item_id=dear.item_id, quantity=1, definition_id="healing_potion")


def test_the_upgrade_keeps_every_piece_at_least_as_strong_and_worn_where_it_was() -> None:
    v5 = json.loads(gzip.decompress((FIXTURES / "starter.json.gz").read_bytes()))
    store = v5["simulation_state"]["player_state"]["inventory_state"]
    store["equipment"] = {"main_hand": "iron_dagger", "cloak": "travel_cloak"}
    store["items"].append({"item_id": "item:old-sword", "name": "Old Sword", "qty": 1, "category": "weapon",
                           "equipment": {"slot": "main_hand", "stats": {"damage_min": 3, "damage_max": 9}}})
    v31 = upcast_campaign_document(deepcopy(v5))
    pack = {row["definition_id"]: row for row in _pack(v31)}
    dagger = pack["kit:iron-dagger"]
    numbers = gear.row_for(dagger["gear"], 1)
    assert (numbers["damage_min"], numbers["damage_max"]) == (1, 5)  # as it fought: 1-4, and the old default's +1
    worn = v31["simulation_state"]["player_state"]["inventory_state"]["equipment"]
    assert worn == {"main_hand": dagger["item_id"], "cloak": pack["kit:travel-cloak"]["item_id"]}
    old = pack["legacy:item-old-sword"]  # a legacy row with numbers of its own: one row of them, no weaker
    assert len(old["gear"]["table"]) == 1 and gear.row_for(old["gear"], 1)["damage_max"] >= 10
    assert all(row["item_id"] == gear.instance_id(row["gear"]) for row in _pack(v31))
    assert "item:waterskin" in {row["item_id"] for row in _pack(v31)}
    assert "equipment_stats" not in v31["simulation_state"]["player_state"]["inventory_state"]
    again = upcast_campaign_document(deepcopy(v31))
    assert _pack(again) == _pack(v31)  # a load never reshapes it again


def test_a_thing_lying_in_a_spot_keeps_its_own_key_and_words() -> None:
    """The definition it is made from has neither: an old story's piece is known by the key, and read by the words
    (finds-and-old-stories.md, 3.1 and 4.1)."""
    from app.apps.rpg.session.upgrades.gear import upgrade_gear

    lying = {"item_id": "item:ledger", "name": "a damp ledger", "qty": 1, "clue": "thing:ledger", "reads": "text:ledger"}
    document = {"simulation_state": {
        "world_model": {"items": [{"id": "item:ledger", "name": "Cobbler's Ledger", "type": "misc"}]},
        "player_state": {"inventory_state": {"items": [], "equipment": {}}},
        "world_items": {"by_location": {"place:loft": [lying]}}}}
    row, = upgrade_gear(document)["simulation_state"]["world_items"]["by_location"]["place:loft"]
    assert (row["name"], row["clue"], row["reads"]) == ("Cobbler's Ledger", "thing:ledger", "text:ledger")


def test_a_new_heros_kit_passes_the_upgrade_unchanged_and_a_unique_stays_one() -> None:
    from app.apps.rpg.genesis.worlds.gear_kit import starting_pack, with_definitions
    from app.apps.rpg.session.upgrades.gear import upgrade_gear

    # A new campaign runs every upgrade: the kit it was launched with is already made, at level 1, with no floor.
    world, pack = starting_pack(with_definitions({"items": []}), [{"id": "iron_dagger", "name": "Iron Dagger",
                                                                   "type": "weapon", "quantity": 1}])
    stored = [{**{key: value for key, value in row.items() if key not in {"id", "quantity", "type"}},
               "qty": row["quantity"]} for row in pack]
    document = {"simulation_state": {"world_model": world, "player_state": {"inventory_state": {
        "items": deepcopy(stored), "equipment": {"main_hand": stored[0]["item_id"]}}}}}
    upgraded = upgrade_gear(document)
    dagger = _pack(upgraded)[0]
    assert dagger == stored[0] and "floor" not in dagger["gear"]
    assert (gear.row_for(dagger["gear"], 1)["damage_min"], gear.row_for(dagger["gear"], 1)["damage_max"]) == (1, 3)
    # An old campaign's world model dropped its items' rarity; the pack's row kept it, so the unique stays one.
    old = {"simulation_state": {"world_model": {"items": [{"id": "item:compass", "name": "Gate Compass",
                                                           "type": "quest tool"}]},
                                "player_state": {"inventory_state": {"items": [
                                    {"item_id": "item:compass", "name": "Gate Compass", "qty": 1, "rarity": "unique",
                                     "category": "quest tool"}], "equipment": {}}}}}
    upgraded = upgrade_gear(old)
    assert _pack(upgraded)[0]["gear"].get("unique") is True
    assert upgraded["simulation_state"]["player_state"]["inventory_state"]["uniques_made"] == ["item:compass"]
