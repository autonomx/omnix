"""Gear properties (docs/rpg/design/gear-and-items.md, section 5): which an item has and where each came from, the
bonus band, stacking in fights and checks, ``reserve`` through the pools, and a weapon's material."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.budgets import bonus_most
from app.apps.rpg.rules.interactions import gear, gear_properties
from app.apps.rpg.rules.interactions.equipment_runtime import project_equipment_stats
from app.apps.rpg.rules.interactions.gear_items import derived, make
from app.apps.rpg.rules.interactions.items import equip_item, unequip_item
from tests.unit.rpg.test_gear import _aurelia


def _props(row: dict, world: dict | None = None) -> dict[str, str]:
    return {prop["name"]: prop["from"] for prop in derived(world or {}, row).get("properties", ())}


def test_the_bonus_band_grows_every_fourth_level() -> None:
    assert [bonus_most(level) for level in (1, 3, 4, 8, 12)] == [1, 1, 2, 3, 4]
    assert [bonus_most(level, "checks") for level in (1, 4, 8)] == [2, 3, 4]


def test_the_longest_phrase_wins_and_a_word_that_named_the_kind_gives_nothing() -> None:
    band = {"id": "item:band", "name": "Band of Keen Senses", "type": "ring", "rarity": "uncommon"}
    assert derived({}, band)["kind"] == "ring" and _props(band) == {"sense": "words"}  # not keen
    wand = _props({"id": "item:wand", "name": "Focus Wand", "type": "tool", "rarity": "rare"})
    assert len(wand) == 1 and "words" not in wand.values()  # "focus" found the kind: picked, not read again
    assert _props({"id": "item:leaf", "name": "Keenleaf Charm", "type": "ring", "rarity": "uncommon"}) != {
        "keen": "words"}


def test_the_rarity_sets_the_count_and_plain_jewellery_does_nothing() -> None:
    assert _props({"id": "item:ring", "name": "Copper Ring", "type": "ring"}) == {}  # common: clothing, jewellery
    assert len(_props({"id": "item:ring2", "name": "Copper Ring", "type": "ring", "rarity": "uncommon"})) == 1  # Q-223
    assert _props({"id": "item:sword", "name": "Old Sword", "type": "weapon", "rarity": "uncommon"}) == {}
    assert len(_props({"id": "item:sword2", "name": "Old Sword", "type": "weapon", "rarity": "rare"})) == 1
    crown = _props({"id": "item:blade", "name": "Swift Blade", "type": "weapon", "rarity": "unique"})
    assert crown == {"unique": "rarity", "swift": "words"}  # a legendary's two, one of them unique
    # A tool no rule reads (a compass) takes no generated property: a unique compass is only unique.
    assert _props({"id": "item:compass", "name": "Keen Compass", "type": "tool", "rarity": "unique"}) == {
        "unique": "rarity"}


def test_a_pick_is_fixed_by_the_definition_and_an_authors_wrong_property_is_dropped() -> None:
    row = {"id": "item:mantle", "name": "Grey Mantle", "type": "clothing", "rarity": "rare"}
    assert _props(row) == _props(dict(row)) and set(_props(row).values()) == {"picked"}
    authored = derived({}, {**row, "id": "item:blade", "name": "Plain Blade", "type": "weapon",
                            "properties": ["quiet", "keen", "glowing"]})
    assert [prop["name"] for prop in authored["properties"]] == ["keen"]
    assert authored["dropped"] == ["quiet", "glowing"]  # a blade is never quiet; "glowing" is no property


@pytest.mark.parametrize("prop", sorted(gear_properties.PROPERTIES))
def test_every_property_is_refused_where_the_table_refuses_it(prop: str) -> None:
    assert not gear_properties.allowed("potion", prop)  # a used-up thing has none
    if prop in {"keen", "swift", "warding", "unique"}:
        assert gear_properties.allowed("blade", prop)
    if prop.startswith("check:") or prop in {"quiet", "sense"}:
        assert not gear_properties.allowed("heavy", prop)


def test_a_world_names_its_own_materials_and_a_weapon_carries_one() -> None:
    world = {"gear_words": {"item_materials": ["aether"]}}
    assert derived(world, {"id": "item:a", "name": "Aether Blade", "type": "weapon"})["material"] == "aether"
    assert derived({}, {"id": "item:s", "name": "Silver Sword", "type": "weapon"})["material"] == "silver"
    assert "material" not in derived(world, {"id": "item:r", "name": "Aether Ring", "type": "ring"})


def test_swift_is_held_by_the_bonus_band_and_grows_into_it() -> None:
    made = gear.snapshot(gear.Made("item:x", "blade", "rare", level=8, properties=("swift",)),
                         lambda level, slot: __import__("app.apps.rpg.rules.budgets", fromlist=["derived"]).derived(
                             level).items[slot])
    assert gear.bonuses_for(made, 1) == {"swift": 1} and gear.bonuses_for(made, 4) == {"swift": 2}


def _wearing(document: dict, row: dict, *, level: int = 1) -> tuple[dict, str]:
    simulation = document["simulation_state"]
    simulation["player_state"]["level"] = level
    simulation["world_model"]["items"].append({**row, "gear": derived(simulation["world_model"], row)})
    added = make(simulation, row["id"], level=level)
    document, _ = reduce(document, [added])
    outcome = equip_item(document["simulation_state"], added.item_id)
    document, _ = reduce(document, outcome.changes)
    return document, added.item_id


def test_a_weapon_with_swift_warding_and_keen_adds_each_to_the_fight() -> None:
    document = _aurelia()
    store = document["simulation_state"]["player_state"]["inventory_state"]
    store["equipment"] = {}
    document, _ = _wearing(document, {"id": "item:edge", "name": "Edge", "type": "weapon", "rarity": "epic",
                                      "properties": ["swift", "warding", "keen"]}, level=8)
    stats = project_equipment_stats(document["simulation_state"])["stats"]
    assert (stats["accuracy_bonus"], stats["initiative_bonus"], stats["defense_bonus"]) == (1, 2, 1)


def test_a_ring_of_reserve_raises_mana_while_worn_and_through_time() -> None:
    from app.apps.rpg.rules import survival

    document = _aurelia()
    document, ring = _wearing(document, {"id": "item:well", "name": "Wellspring Ring", "type": "ring",
                                         "rarity": "uncommon", "properties": ["reserve:mana"]})
    simulation = document["simulation_state"]
    assert survival.factors(survival.body_of(simulation), simulation)["mana"] == 110
    took = equip_item(simulation, ring)  # already on: nothing changes
    assert not [change for change in took.changes if isinstance(change, c.MaximumsChanged)]
    off = unequip_item(simulation, ring)
    assert c.MaximumsChanged(hp=100, stamina=100, mana=100) in off.changes
    passed = survival.elapse(simulation, now=0, minutes=60, activity="rest", turn_key="t")
    assert not [change for change in passed.changes if isinstance(change, c.MaximumsChanged)]  # the reserve stays


def test_equipping_a_reserve_ring_raises_the_most() -> None:
    document = _aurelia()
    simulation = document["simulation_state"]
    row = {"id": "item:well", "name": "Wellspring Ring", "type": "ring", "rarity": "uncommon",
           "properties": ["reserve:mana"]}
    simulation["world_model"]["items"].append({**row, "gear": derived(simulation["world_model"], row)})
    added = make(simulation, "item:well")
    document, _ = reduce(document, [added])
    put_on = equip_item(document["simulation_state"], added.item_id)
    assert c.MaximumsChanged(hp=100, stamina=100, mana=110) in put_on.changes


def test_worn_properties_help_a_check_and_say_so() -> None:
    from app.apps.rpg.rules.checks import check

    document = _aurelia()
    before = check(document["simulation_state"], "sneak", turn_key="t")
    document, _ = _wearing(document, {"id": "item:owl", "name": "Cloak of the Owl", "type": "clothing",
                                      "rarity": "rare"})
    after = check(document["simulation_state"], "sneak", turn_key="t")
    assert after.record["bonus"] == before.record["bonus"] + 2
    assert "with your Cloak of the Owl" in after.lines[0]
