"""What the gear lane's first review found (docs/rpg/design/gear-and-items.md): drops of one kind from several
creatures stack, a made unique is never a site's reward again, a worn piece sold or a reserve worn through the upgrade
moves the pools, and a legacy row keeps what it said of itself."""
from __future__ import annotations

import gzip
import json
from copy import deepcopy

from app.apps.rpg.rules.combat.spoils import spoils as won_spoils
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.interactions.gear_items import derived
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from tests.unit.rpg.test_gear import FIXTURES, _aurelia, _pack
from tests.unit.rpg.test_gear_properties import _wearing


def test_three_wolves_each_drop_their_pelt() -> None:
    from app.apps.rpg.rules.combat import spoils as fight  # spoils reads the definition (enemies.md, 11)

    simulation = _aurelia()["simulation_state"]
    row = {"id": "item:pelt", "name": "Wolf Pelt", "type": "material"}
    simulation["world_model"]["items"].append({**row, "gear": derived(simulation["world_model"], row)})
    definition = {"definition_id": "wolf", "loot": [{"item_id": "item:pelt", "chance": 1.0}]}
    original = fight.campaign_creature_definition
    fight.campaign_creature_definition = lambda simulation, definition_id: definition
    try:
        combat = {"encounter_id": "e", "participants": {
            f"wolf-{index}": {"actor_id": f"wolf-{index}", "side": "enemy", "kind": "beast", "hp": 0,
                              "name": f"wolf {index}", "level": 1, "definition_id": "wolf"} for index in range(3)}}
        changes, lines = won_spoils(simulation, combat)[:2]
    finally:
        fight.campaign_creature_definition = original
    assert len([change for change in changes if isinstance(change, c.ItemAdded)]) == 3
    assert len([line for line in lines if line.startswith("You take Wolf Pelt")]) == 3


def test_a_plain_unique_drops_once_in_a_fight() -> None:
    from app.apps.rpg.rules.combat import spoils as fight  # spoils reads the definition (enemies.md, 11)

    simulation = _aurelia()["simulation_state"]
    row = {"id": "item:fang", "name": "Alpha Fang", "type": "trophy", "rarity": "unique"}
    simulation["world_model"]["items"].append({**row, "gear": derived(simulation["world_model"], row)})
    definition = {"definition_id": "wolf", "loot": [{"item_id": "item:fang", "chance": 1.0}]}
    original = fight.campaign_creature_definition
    fight.campaign_creature_definition = lambda simulation, definition_id: definition
    try:
        combat = {"encounter_id": "e", "participants": {
            f"wolf-{index}": {"actor_id": f"wolf-{index}", "side": "enemy", "kind": "beast", "hp": 0,
                              "name": f"wolf {index}", "level": 1, "definition_id": "wolf"} for index in range(2)}}
        changes, _ = won_spoils(simulation, combat)[:2]
    finally:
        fight.campaign_creature_definition = original
    assert len([change for change in changes if isinstance(change, c.ItemAdded)]) == 1


def _fang(campaign: dict) -> None:
    world = campaign["simulation_state"]["world_model"]
    row = {"id": "item:fang", "name": "Alpha Fang", "type": "trophy", "rarity": "unique"}
    world["items"].append({**row, "gear": derived(world, row)})


def _wolf_fight(simulation: dict, encounter: str, *, quantity: int = 1) -> list:
    from app.apps.rpg.rules.combat import spoils as fight  # spoils reads the definition (enemies.md, 11)

    definition = {"definition_id": "wolf", "loot": [{"item_id": "item:fang", "chance": 1.0, "quantity": quantity}]}
    original = fight.campaign_creature_definition
    fight.campaign_creature_definition = lambda simulation, definition_id: definition
    try:
        combat = {"encounter_id": encounter, "participants": {"wolf": {
            "actor_id": "wolf", "side": "enemy", "kind": "beast", "hp": 0, "name": "wolf", "level": 1,
            "definition_id": "wolf"}}}
        return won_spoils(simulation, combat)[:2][0]
    finally:
        fight.campaign_creature_definition = original


def test_a_plain_unique_is_recorded_made_and_never_drops_again() -> None:
    """Round 3: a plain unique's snapshot said nothing of it, so it was never recorded and dropped in every fight."""
    campaign = _aurelia()
    _fang(campaign)
    first = _wolf_fight(campaign["simulation_state"], "e1", quantity=2)
    added = [change for change in first if isinstance(change, c.ItemAdded)]
    assert len(added) == 1 and added[0].quantity == 1 and added[0].gear.get("unique") is True
    campaign, _ = reduce(campaign, first)
    assert "item:fang" in campaign["simulation_state"]["player_state"]["inventory_state"]["uniques_made"]
    assert not [change for change in _wolf_fight(campaign["simulation_state"], "e2")
                if isinstance(change, c.ItemAdded)]


def test_a_unique_named_twice_in_one_turn_is_made_once() -> None:
    from app.apps.rpg.rules.interactions.gear_items import made_once, make
    from app.apps.rpg.rules.quest.arrival import quest_rewards

    campaign = _aurelia()
    _fang(campaign)
    simulation = campaign["simulation_state"]
    paid, said = quest_rewards(simulation, {"title": "Hunt", "rewards": ["item:fang", "item:fang"]})
    assert len([change for change in paid if isinstance(change, c.ItemAdded)]) == 1
    assert said.count("Alpha Fang") == 1
    twice = [*paid, make(simulation, "item:fang")]  # a second quest ending in the same step
    once = made_once(twice)
    assert len([change for change in once if isinstance(change, c.ItemAdded)]) == 1
    reduce(campaign, once)  # not refused


def test_two_quests_ending_together_give_their_one_unique_once() -> None:
    """Round 4: two place quests ending on one arrival, or two stepped quests in one step, each naming one unique,
    made it twice and the reducer refused the turn; the second gives nothing of it and says nothing of it."""
    from app.apps.rpg.rules.quest.arrival import arrival_changes, rewarder

    campaign = _aurelia()
    _fang(campaign)
    simulation = campaign["simulation_state"]
    quests = [{"quest_id": f"q{index}", "title": f"Hunt {index}", "status": "active", "locations": ["loc:den"],
               "visited_locations": [], "rewards": ["item:fang"]} for index in (1, 2)]
    simulation["quest_state"]["quests"] = quests
    changes, lines = arrival_changes(simulation, "loc:den")
    assert len([change for change in changes if isinstance(change, c.ItemAdded)]) == 1
    assert sum("Alpha Fang" in line for line in lines) == 1
    reduce(campaign, changes)  # not refused

    reward = rewarder(simulation)
    first, second = reward(quests[0]), reward(quests[1])
    assert "Alpha Fang" in first[1] and "Alpha Fang" not in second[1]
    assert not [change for change in second[0] if isinstance(change, c.ItemAdded)]


def test_a_unique_made_already_is_no_sites_reward() -> None:
    from app.apps.rpg.rules.exploration import build_site

    simulation = _aurelia()["simulation_state"]
    row = {"id": "item:crown", "name": "Crown of Ash", "type": "ring", "rarity": "unique"}
    simulation["world_model"]["items"].append({**row, "gear": derived(simulation["world_model"], row)})
    rooms = build_site(simulation, "site:x", [], reward_item_id="item:crown")
    assert rooms[-1]["loot"]["definition_id"] == "item:crown" and rooms[-1]["loot_item_id"] == "item:crown"
    simulation["player_state"]["inventory_state"]["uniques_made"] = ["item:crown"]
    rooms = build_site(simulation, "site:x", [], reward_item_id="item:crown")
    assert "loot" not in rooms[-1] and "loot_item_id" not in rooms[-1]


def test_selling_a_worn_ring_of_reserve_lowers_mana() -> None:
    from app.apps.rpg.rules.economy.trade import sell
    from app.apps.rpg.rules.interactions.gear_items import make
    from app.apps.rpg.rules.interactions.items import equip_item
    from tests.unit.rpg.test_trade_rule import _campaign, _with_armoury

    campaign = _with_armoury(_campaign(purse=0))
    simulation = campaign["simulation_state"]
    row = {"id": "item:well", "name": "Wellspring Ring", "type": "ring", "rarity": "uncommon",
           "properties": ["reserve:mana"]}
    simulation["world_model"].setdefault("items", []).append({**row, "gear": derived(simulation["world_model"], row)})
    added = make(simulation, "item:well")
    campaign, _ = reduce(campaign, [added])
    campaign, _ = reduce(campaign, equip_item(campaign["simulation_state"], added.item_id).changes)
    sold = sell(campaign["simulation_state"], added.item_id, "npc:rhea")
    assert c.MaximumsChanged(hp=100, stamina=100, mana=100) in sold.changes


def test_a_reserve_worn_with_no_factor_set_is_set_by_the_next_hour() -> None:
    from app.apps.rpg.rules import survival

    document, _ = _wearing(_aurelia(), {"id": "item:well", "name": "Wellspring Ring", "type": "ring",
                                        "rarity": "uncommon", "properties": ["reserve:mana"]})
    document, _ = reduce(document, [c.MaximumsChanged(hp=100, stamina=100, mana=100)])  # as an upgrade leaves it
    simulation = document["simulation_state"]
    passed = survival.elapse(simulation, now=0, minutes=60, activity="rest", turn_key="t")
    assert c.MaximumsChanged(hp=100, stamina=100, mana=110) in passed.changes
    document, _ = reduce(document, passed.changes)
    again = survival.elapse(document["simulation_state"], now=60, minutes=60, activity="rest", turn_key="t2")
    assert not [change for change in again.changes if isinstance(change, c.MaximumsChanged)]  # set once


def test_a_legacy_potion_keeps_what_it_said_it_does() -> None:
    v5 = json.loads(gzip.decompress((FIXTURES / "starter.json.gz").read_bytes()))
    v5["simulation_state"]["player_state"]["inventory_state"]["items"].append(
        {"item_id": "item:blue-draught", "name": "Blue Draught", "qty": 1, "category": "potion",
         "description": "Restores mana to the weary.", "rarity": "rare"})
    upgraded = upcast_campaign_document(deepcopy(v5))
    potion = next(row for row in _pack(upgraded) if row["name"] == "Blue Draught")
    assert potion["gear"]["use"]["effect"] == "restore:mana" and potion["gear"]["rarity"] == "rare"
