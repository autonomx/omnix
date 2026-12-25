"""Seeing and comparing gear (docs/rpg/design/gear-and-items.md, section 9): the item card, every gain and loss against
what is worn, the sheet's totals and their sources, lines that name an item's rarity and what it gives, and the
narrator's gear claims checked by subject (Q-14)."""
from __future__ import annotations

from app.apps.rpg.rules.combat.spoils import spoils as won_spoils
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.narration.narrative_engine.validation import _unsupported_material
from app.apps.rpg.rules.interactions import gear
from app.apps.rpg.rules.interactions.gear_cards import card, compare, named, sheet, told
from app.apps.rpg.rules.interactions.gear_items import derived, make
from app.apps.rpg.rules.interactions.items import equip_item, pack_actions, use_of
from tests.unit.rpg.test_gear import _aurelia, _pack
from tests.unit.rpg.test_gear_properties import _wearing


def _carrying(document: dict, row: dict, *, level: int = 0) -> tuple[dict, dict]:
    simulation = document["simulation_state"]
    simulation["world_model"]["items"].append({**row, "gear": derived(simulation["world_model"], row)})
    added = make(simulation, row["id"], level=level)
    document, _ = reduce(document, [added])
    return document, next(item for item in _pack(document) if item["item_id"] == added.item_id)


def test_a_card_shows_the_numbers_now_and_in_full_with_the_level_they_come_at() -> None:
    document, bow = _carrying(_aurelia(), {"id": "item:bow", "name": "Ash Longbow", "type": "weapon",
                                          "rarity": "epic"}, level=10)
    shown = card(document["simulation_state"], bow)
    assert shown["kind"] == "bow" and shown["rarity"] == "epic"
    assert shown["full_level"] == 10 and shown["full"] != shown["now"]
    assert shown["handling"] == ["two-handed", "ranged"]
    assert shown["now"][0].startswith("damage ") and "range 4" in shown["now"]
    assert shown["price"] == "4 points a shot · 2 shots a turn"


def test_a_card_says_each_property_and_what_it_gives() -> None:
    document, blade = _carrying(_aurelia(), {"id": "item:edge", "name": "Edge", "type": "weapon", "rarity": "epic",
                                            "properties": ["keen", "swift"]}, level=1)
    shown = card(document["simulation_state"], blade)
    assert {row["name"]: row["gives"] for row in shown["properties"]} == {"keen": "accuracy +1", "swift": "initiative +1"}
    assert told(blade["gear"]) == "epic blade; keen: accuracy +1; swift: initiative +1"


def test_comparison_shows_every_gain_and_loss_against_what_is_worn() -> None:
    document, sword = _carrying(_aurelia(), {"id": "item:sword", "name": "Plain Sword", "type": "weapon"}, level=1)
    simulation = document["simulation_state"]
    compared = compare(simulation, sword["gear"], item_id=sword["item_id"])
    assert compared["against"] == "your Iron Dagger"
    assert "4 points a blow (from 2)" in compared["changes"]  # what makes a knife light is its price, not its numbers
    assert compared["text"].endswith("against your Iron Dagger")
    worn = next(item for item in _pack(document) if item["name"] == "Iron Dagger")
    assert compare(simulation, worn["gear"], item_id=worn["item_id"]) == {}  # the piece itself is worn


def test_a_two_handed_weapon_is_weighed_against_the_shield_it_puts_away() -> None:
    document, _ = _wearing(_aurelia(), {"id": "item:shield", "name": "Oak Shield", "type": "shield"})
    document, bow = _carrying(document, {"id": "item:bow", "name": "Ash Bow", "type": "weapon"}, level=1)
    compared = compare(document["simulation_state"], bow["gear"], item_id=bow["item_id"])
    assert compared["against"] == "your Iron Dagger and your Oak Shield"


def test_a_shield_against_a_two_handed_weapon_loses_the_weapon() -> None:
    document = _aurelia()
    document, _ = _wearing(document, {"id": "item:bow", "name": "Ash Bow", "type": "weapon"})
    document, shield = _carrying(document, {"id": "item:shield", "name": "Oak Shield", "type": "shield"}, level=1)
    compared = compare(document["simulation_state"], shield["gear"], item_id=shield["item_id"])
    assert compared["against"] == "your Ash Bow"
    assert any(change.startswith("damage 1-1") for change in compared["changes"])  # bare hands
    assert "-3 range" in compared["changes"]


def test_the_sheet_adds_up_as_the_fight_and_the_checks_do() -> None:
    from app.apps.rpg.rules import rolls
    from app.apps.rpg.rules.checks import _gear_help
    from app.apps.rpg.rules.combat.opening import start as _start

    document, _ = _wearing(_aurelia(), {"id": "item:owl", "name": "Cloak of the Owl", "type": "clothing",
                                        "rarity": "rare"})
    document, _ = _wearing(document, {"id": "item:mail", "name": "Iron Hauberk", "type": "armor"}, level=4)
    simulation = document["simulation_state"]
    shown = sheet(simulation)
    fights = {row["label"]: row for row in shown["fights"]}
    hero = _start(simulation, {"actor_id": "foe", "side": "enemy", "name": "Foe", "hp": 5, "definition_id": "x"},
                  turn_key="t")["participants"]["player"]
    assert int(fights["armour"]["total"]) == hero["armor"] and int(fights["defence"]["total"]) == hero["defense"]
    assert int(fights["initiative"]["total"]) == hero["initiative_bonus"]
    made_of = fights["points a turn"]
    assert int(made_of["total"]) == sum(int(source["amount"]) for source in made_of["from"]) >= 8
    assert made_of["next"].endswith("at dexterity 12")
    checks = {row["label"]: row for row in shown["checks"]}
    armour = rolls.total(rolls.stealth_terms(rolls.hero_stats(simulation)))
    assert armour < 0 and int(checks["sneak checks"]["total"]) == _gear_help(simulation, "sneak")[0] + armour
    assert {source["name"] for source in checks["sneak checks"]["from"]} == {"Cloak of the Owl", "armour"}
    assert {"name": "Iron Hauberk", "amount": f"+{hero['armor']}"} in fights["armour"]["from"]


def test_a_running_boost_shows_on_the_sheet() -> None:
    document, _ = reduce(_aurelia(), [c.EffectGained(kind="boost:notice", expires_at=10**9, amount=3)])
    checks = {row["label"]: row for row in sheet(document["simulation_state"])["checks"]}
    assert checks["notice checks"]["total"] == "+3"
    assert checks["notice checks"]["from"] == [{"name": "a running boost", "amount": "+3"}]


def test_lines_name_rarity_when_uncommon_or_better() -> None:
    common = gear.snapshot(gear.Made("item:k", "knife"), _band())
    rare = gear.snapshot(gear.Made("item:k", "knife", "rare", properties=("quiet",)), _band())
    assert named("Knife", common) == "Knife"
    assert named("Knife", rare) == "Knife (rare knife; quiet: sneak checks +2)"
    potion = gear.snapshot(gear.Made("item:p", "potion", "uncommon", use="restore:mana"), _band())
    assert told(potion) == "uncommon potion; restores 50% of your mana"


def test_a_loot_line_names_the_drops_rarity() -> None:
    from app.apps.rpg.rules.combat import spoils as fight  # spoils reads the definition (enemies.md, 11)

    document = _aurelia()
    simulation = document["simulation_state"]
    row = {"id": "item:fang", "name": "Fang Blade", "type": "weapon", "rarity": "rare", "properties": ["keen"]}
    simulation["world_model"]["items"].append({**row, "gear": derived(simulation["world_model"], row)})
    definition = {"definition_id": "wolf", "loot": [{"item_id": "item:fang", "chance": 1.0}]}
    original = fight.campaign_creature_definition
    fight.campaign_creature_definition = lambda simulation, definition_id: definition
    try:
        combat = {"encounter_id": "e", "participants": {"wolf": {"actor_id": "wolf", "side": "enemy", "kind": "beast",
                                                                 "hp": 0, "name": "the wolf", "level": 2,
                                                                 "definition_id": "wolf"}}}
        _, lines = won_spoils(simulation, combat)[:2]
    finally:
        fight.campaign_creature_definition = original
    assert any(line.startswith("You take Fang Blade (rare blade; keen: accuracy +1") for line in lines)


def test_used_up_things_offer_use_only_when_it_works() -> None:
    document, mana = _carrying(_aurelia(), {"id": "item:mana", "name": "Mana Potion", "type": "potion"})
    document, bomb = _carrying(document, {"id": "item:bomb", "name": "Smoke Bomb", "type": "bomb"})
    document, leaf = _carrying(document, {"id": "item:leaf", "name": "Keenleaf", "type": "herb",
                                          "description": "A bitter leaf that sharpens the senses."})
    simulation = document["simulation_state"]
    assert "use" in pack_actions(simulation, mana) and "use" in pack_actions(simulation, leaf)
    assert "use" not in pack_actions(simulation, bomb)  # thrown things wait for combat's step D
    assert card(simulation, mana, use=use_of(simulation, mana))["use"] == "restores 40% of your mana"


def test_equipping_tells_the_narrator_what_a_piece_gives() -> None:
    document, cloak = _carrying(_aurelia(), {"id": "item:owl", "name": "Cloak of the Owl", "type": "clothing",
                                            "rarity": "rare"})
    outcome = equip_item(document["simulation_state"], cloak["item_id"])
    assert outcome.lines == ["You put on the Cloak of the Owl (rare cloak; quiet: sneak checks +2)."]


def test_a_rarity_claim_is_checked_by_subject() -> None:
    worn_common = ("common knife; iron",)  # what the hero wears, given the check every turn
    assert _unsupported_material("Your legendary knife gleams.", "you strike.", gear_facts=worn_common) == [
        "legendary knife"]
    assert _unsupported_material("Your legendary knife's edge gleams.", "you strike.", gear_facts=worn_common) == [
        "legendary knife"]
    # What is worn answers for the hero's own: another's knife, or a deed done with one, is not a claim about it.
    assert _unsupported_material("A keen knife glints on the butcher's block.", "you look.", gear_facts=worn_common) == []
    assert _unsupported_material("You land a swift dagger strike.", "you strike.", gear_facts=worn_common) == []
    # A piece the turn's lines speak of answers for any phrase of its kind.
    assert _unsupported_material("The legendary knife is yours.", "you take iron knife (common knife).") == [
        "legendary knife"]
    told_rare = "you take iron knife (rare knife; quiet: sneak checks +2) from the wolf."
    assert _unsupported_material("Your rare knife, quiet in your hand.", told_rare) == []
    assert _unsupported_material("A quiet knife, rare and fine.", told_rare) == []
    assert _unsupported_material("Your keen knife.", told_rare) == ["keen knife"]  # a property it lacks
    # Another's gear, when nothing the hero has or gained is of that kind, is the world's colour; "rare sight" and
    # "quiet, dagger drawn" claim nothing of a piece.
    assert _unsupported_material("The captain wears a rare sword.", "you strike.", gear_facts=worn_common) == []
    assert _unsupported_material("A rare sight: your sword gleams.", "the sword (common blade).") == []
    assert _unsupported_material("You stay quiet, dagger drawn.", "you strike.", gear_facts=worn_common) == []


def test_true_claims_about_what_the_hero_wears_pass_on_any_turn() -> None:
    worn = ("legendary blade; unique; keen: accuracy +2", "rare cloak; quiet: sneak checks +3")
    said = "You raise your legendary blade. Wrapped in your quiet cloak, you slip by."
    assert _unsupported_material(said, "you strike the wolf with your ashen oathblade.", gear_facts=worn) == []
    assert _unsupported_material("Your swift blade flashes.", "you strike.", gear_facts=worn) == ["swift blade"]


def test_the_check_is_given_the_facts_of_what_is_worn() -> None:
    from app.apps.rpg.rules.interactions.gear_cards import worn_facts

    assert worn_facts(_aurelia()["simulation_state"]) == ["common cloak", "common knife; iron"]


def test_the_player_view_carries_cards_and_the_sheet() -> None:
    from app.apps.rpg.edge.api.payloads.player_view import player_session_view

    view = player_session_view(_aurelia())
    dagger = next(item for item in view["state"]["player"]["inventory"] if item.get("name") == "Iron Dagger")
    assert dagger["card"]["kind"] == "knife" and dagger["card"]["now"][0].startswith("damage")
    assert [row["label"] for row in view["gear_sheet"]["fights"]] == [
        "damage", "accuracy", "defence", "initiative", "armour", "points a turn"]


def _band():
    from app.apps.rpg.rules.budgets import derived as budgets

    return lambda level, slot: budgets(level).items[slot]
