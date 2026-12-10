"""The trade rule (RQ-2.3): buying from and selling to the people who trade where the hero stands."""
from __future__ import annotations

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.economy.trade import coins, stock_left
from tests.support.rpg_reading import bought, sold

OFFERS = {
    "npc:orik": [
        {"offer_id": "npc:orik:night", "service_kind": "lodging", "label": "A night's lodging", "price": {"silver": 5},
         "effects": {"duration": "one_night"}, "stock": 1},
        {"offer_id": "npc:orik:meal", "service_kind": "meal", "label": "A hot meal", "price": {"copper": 8}, "effects": {}},
    ],
    "npc:brindle": [
        {"offer_id": "npc:brindle:healing-potion", "service_kind": "shop_goods", "label": "Healing Potion",
         "price": {"silver": 3}, "stock": 3,
         "effects": {"items_added": [{"item_id": "healing_potion", "name": "Healing Potion", "quantity": 1, "type": "potion"}]}},
    ],
}
PROVIDERS = {
    "npc:orik": {"provider_id": "npc:orik", "provider_name": "Orik Stonewake", "aliases": ["orik", "innkeeper"],
                 "location_id": "loc:village", "service_kinds": ["lodging", "meal"]},
    "npc:brindle": {"provider_id": "npc:brindle", "provider_name": "Brindle Gearwing", "aliases": ["brindle"],
                    "location_id": "loc:village", "service_kinds": ["shop_goods"], "buys": {"price_fraction": 0.5}},
}


def _campaign(purse=100, items=(), here="loc:village", quests=()):
    currency = {"gold": purse // 100, "silver": purse // 10 % 10, "copper": purse % 10}
    return {"manifest": {}, "state": {"player": {}}, "simulation_state": {
        "tick": 4,
        "world_model": {"offers": OFFERS, "providers": PROVIDERS},
        "present_npc_state": {"present_npc_ids": ["npc:orik", "npc:brindle"]},
        "player_state": {"location_id": here, "currency": dict(currency),
                         "inventory_state": {"currency": dict(currency), "items": [dict(item) for item in items]}},
        "survival": {"hunger": 50, "thirst": 10, "fatigue": 0},
        "quest_state": {"quests": [dict(quest) for quest in quests]},
    }}


def _after(campaign, outcome):
    document, _ = reduce(campaign, outcome.changes)
    return document["simulation_state"]


def test_buying_pays_takes_the_goods_and_the_stock_and_is_remembered() -> None:
    campaign = _campaign()
    outcome = bought(campaign["simulation_state"], "I buy a Healing Potion from Brindle Gearwing.")
    assert outcome.kind == "bought"
    assert outcome.lines == ["You pay 3 silver to Brindle Gearwing for Healing Potion. The transaction is complete."]
    after = _after(campaign, outcome)
    assert after["player_state"]["currency"] == {"gold": 0, "silver": 7, "copper": 0}
    # An instance of the offer's item, worth what the offer asks (gear-and-items.md sections 3 and 4).
    [potion] = after["player_state"]["inventory_state"]["items"]
    assert potion["definition_id"] == "healing_potion" and potion["item_id"].startswith("healing_potion~")
    assert potion["gear"]["kind"] == "potion" and potion["gear"]["value"] == 30
    assert after["trade"]["stock"]["npc:brindle:healing-potion"] == {"remaining": 2, "day": 0}
    assert after["trade"]["ledger"][-1] == {"provider_id": "npc:brindle", "provider_name": "Brindle Gearwing",
                                           "deal": "bought", "what": "Healing Potion", "copper": 30, "tick": 4}


def test_a_meal_eases_hunger_and_a_room_is_kept_for_the_night() -> None:
    campaign = _campaign()
    meal = bought(campaign["simulation_state"], "I buy a meal from Orik Stonewake.")
    assert meal.lines[-1] == "It eases your hunger." and _after(campaign, meal)["survival"]["hunger"] == 37  # a plain meal
    room = bought(campaign["simulation_state"], "I rent a room for the night from Orik.")
    [reserved] = _after(campaign, room)["active_services"]
    assert reserved["offer_id"] == "npc:orik:night" and reserved["status"] == "active"
    assert reserved["effects"]["duration"] == "one_night"


def test_what_cannot_be_bought_is_refused_and_an_unnamed_purchase_lists_the_offers() -> None:
    simulation = _campaign(purse=20)["simulation_state"]
    assert bought(simulation, "I buy a Healing Potion from Brindle.").lines == [
        "You cannot afford Healing Potion: it costs 3 silver and you have 2 silver."]
    listed = bought(simulation, "I buy supplies from Brindle Gearwing.")
    assert listed.kind == "listed" and listed.changes == []
    assert listed.lines == ["Brindle Gearwing offers: Healing Potion (3 silver). Nothing is sold until you name one."]
    assert bought(_campaign(here="loc:grove")["simulation_state"], "I buy a healing potion.").lines == ["No one here sells that."]
    sold_out = _campaign()
    sold_out["simulation_state"]["trade"] = {"stock": {"npc:orik:night": 0}}
    assert bought(sold_out["simulation_state"], "I rent a room from Orik.").lines == ["A night's lodging is sold out."]
    assert bought({"world_model": {}}, "buy bread") is None  # no economy section: the older path's


def test_what_sold_out_comes_back_with_the_days() -> None:
    campaign = _campaign()
    simulation = campaign["simulation_state"]
    simulation["trade"] = {"stock": {"npc:orik:night": {"remaining": 0, "day": 0}}}
    simulation["environment"] = {"absolute_minutes": 23 * 60}
    assert bought(simulation, "I rent a room from Orik.").lines == ["A night's lodging is sold out."]  # the same day
    simulation["environment"] = {"absolute_minutes": 25 * 60}  # the next: the inn's rooms are free again
    assert bought(simulation, "I rent a room from Orik.").kind == "bought"
    offer = next(row for row in simulation["world_model"]["offers"]["npc:brindle"] if row["offer_id"].endswith("potion"))
    offer["restock_per_day"] = 1  # as the world wrote it: one a day
    simulation["trade"]["stock"]["npc:brindle:healing-potion"] = {"remaining": 0, "day": 0}
    assert stock_left(simulation, offer) == 1
    offer["restock_per_day"] = 0  # never
    assert stock_left(simulation, offer) == 0


def test_selling_pays_half_for_the_shops_own_goods_a_share_of_its_worth_for_others_and_nothing_for_rewards() -> None:
    items = [{"item_id": "healing_potion", "name": "Healing Potion", "qty": 2},
             {"item_id": "iron_dagger", "name": "Iron Dagger", "qty": 1},
             {"item_id": "item:sigil", "name": "Wayfarer Sigil", "qty": 1}]
    campaign = _campaign(purse=0, items=items, quests=[{"id": "q", "rewards": ["item:sigil"]}])
    simulation = campaign["simulation_state"]
    potion = sold(simulation, "I sell my Healing Potion to Brindle Gearwing.")
    assert potion.lines == ["You sell the Healing Potion to Brindle Gearwing for 1 silver, 5 copper."]
    after = _after(campaign, potion)
    assert after["player_state"]["inventory_state"]["items"][0]["qty"] == 1
    # Half of what a knife made at the hero's level is worth (80 copper; gear-and-items.md section 4), not a token.
    assert sold(simulation, "I sell my Iron Dagger to Brindle Gearwing.").lines == [
        "You sell the Iron Dagger to Brindle Gearwing for 4 silver."]
    assert sold(simulation, "I sell my Wayfarer Sigil to Brindle.").lines == [
        "Brindle Gearwing will not buy the Wayfarer Sigil: it was earned, not bought."]
    assert sold(simulation, "I sell my crown.").lines == ["You carry nothing by that name to sell."]


def test_coins_read_as_the_play_screen_shows_them() -> None:
    assert (coins(208), coins(5), coins(0)) == ("2 gold, 8 copper", "5 copper", "nothing")


def test_prices_answer_scarcity_the_roads_trust_and_a_haggle() -> None:
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.economy.trade import price_of

    campaign = _campaign(purse=1000)
    simulation = campaign["simulation_state"]
    brindle, potion = PROVIDERS["npc:brindle"], OFFERS["npc:brindle"][0]
    assert price_of(simulation, brindle, potion) == (30, [])
    simulation["trade"] = {"stock": {"npc:brindle:healing-potion": {"remaining": 0, "day": 0}}}
    potion = {**potion, "stock": 5, "restock_per_day": 1}  # one of five back by the next day: nearly gone
    simulation["environment"] = {"absolute_minutes": 25 * 60}
    assert price_of(simulation, brindle, potion) == (38, ["it is nearly gone"])
    simulation["trade"] = {}
    simulation["world_model"]["locations"] = {"loc:village": {"region_id": "region:march"}}
    simulation["causal_world_runtime"] = {"state": {"cells": {"region:march": {"values": {"trade_access": 30}}}}}
    assert price_of(simulation, brindle, potion) == (36, ["the roads choke trade"])
    simulation["relationship_state"] = {"npc:brindle": {"trust": 60}}
    assert price_of(simulation, brindle, potion)[1] == ["the roads choke trade", "you are trusted"]

    simulation["world_model"]["npcs"] = {"npc:brindle": {"name": "Brindle Gearwing"}}
    simulation["player_state"]["stats"] = {"charisma": 30}  # a sure haggle
    haggle = check(simulation, "haggle", "npc:brindle", turn_key="1")
    assert haggle.band != "failure" and "Brindle Gearwing comes down on the price, for today." in haggle.lines
    haggled, _ = reduce(campaign, haggle.changes)
    after = haggled["simulation_state"]
    assert price_of(after, brindle, potion)[1][-1] == "you haggled"
    paid = bought(after, "I buy a Healing Potion from Brindle Gearwing.")
    assert paid.lines[0].startswith("You pay ") and "(the roads choke trade, you are trusted, you haggled)" in paid.lines[0]
    after["environment"] = {"absolute_minutes": 49 * 60}  # the next day: the haggle is spent
    assert "you haggled" not in price_of(after, brindle, potion)[1]


def test_goods_are_bought_by_the_count_asked_as_far_as_stock_and_purse_go() -> None:
    """The playtest: "I buy two Healing Potions" bought one."""
    def potions(simulation) -> int:
        return sum(int(item.get("qty") or 0) for item in simulation["player_state"]["inventory_state"]["items"]
                   if item.get("name") == "Healing Potion")

    campaign = _campaign(purse=1000)
    outcome = bought(campaign["simulation_state"], "I buy two Healing Potions from Brindle Gearwing.")
    assert outcome.lines == ["You pay 6 silver to Brindle Gearwing for 2 × Healing Potion. The transaction is complete."]
    after = _after(campaign, outcome)
    assert potions(after) == 2 and stock_left(after, OFFERS["npc:brindle"][0]) == 1
    outcome = bought(campaign["simulation_state"], "I buy five Healing Potions from Brindle Gearwing.")
    assert potions(_after(campaign, outcome)) == 3 and outcome.lines[-1] == "That is all there is of Healing Potion."
    poor = _campaign(purse=70)
    outcome = bought(poor["simulation_state"], "I buy 3 Healing Potions from Brindle Gearwing.")
    assert potions(_after(poor, outcome)) == 2 and outcome.lines[-1] == "That is all you can afford of Healing Potion."
    meal = bought(campaign["simulation_state"], "I buy two hot meals from Orik.")  # a meal is one, eaten now
    assert meal.lines[0] == "You pay 8 copper to Orik Stonewake for A hot meal. The transaction is complete."


def test_a_price_or_a_measure_is_no_count() -> None:
    """The review: "for 15 coppers" bought ten potions."""
    from tests.support.rpg_line_reader.line_words import wanted_count

    assert wanted_count("buy a healing potion for 15 coppers", "Healing Potion") == 1
    assert wanted_count("buy a potion, I have 12 silvers", "Healing Potion") == 1
    assert wanted_count("buy a potion and a few torches", "Healing Potion") == 1
    assert wanted_count("buy 50 feet of rope", "Rope") == 1
    assert wanted_count("I buy two Healing Potions", "Healing Potion") == 2
    assert wanted_count("buy a few torches", "Torch") == 3


def test_a_coin_in_an_offers_name_makes_no_price_a_count() -> None:
    from tests.support.rpg_line_reader.line_words import wanted_count

    assert wanted_count("buy the gold ring for 5 gold", "Gold Ring") == 1
    assert wanted_count("buy a copper kettle for 30 copper", "Copper Kettle") == 1
    assert wanted_count("buy two gold rings", "Gold Ring") == 2
    assert wanted_count("buy 3 buses", "Bus") == 3 and wanted_count("buy 3 bushels", "Bus") == 1


def test_the_count_goes_with_the_offers_head_word() -> None:
    from tests.support.rpg_line_reader.line_words import wanted_count

    assert wanted_count("buy a day pass, good for 3 days", "Day Pass") == 1
    assert wanted_count("buy 2 day passes", "Day Pass") == 2


SWORD = {"slot": "main_hand", "stats": {"damage_min": 2, "damage_max": 6, "accuracy_bonus": 1}}
ARMOURY = {
    "npc:rhea": [{"offer_id": "npc:rhea:sword", "service_kind": "shop_goods", "label": "Gatewarden Shortsword",
                  "price": {"silver": 12}, "stock": 2,
                  "effects": {"items_added": [{"item_id": "item:sword", "name": "Gatewarden Shortsword", "quantity": 1,
                                               "type": "weapon", "equipment": SWORD}]}}],
}
RHEA = {"npc:rhea": {"provider_id": "npc:rhea", "provider_name": "Captain Rhea", "aliases": ["rhea"],
                     "location_id": "loc:village", "service_kinds": ["shop_goods"]}}


def _with_armoury(campaign):
    from copy import deepcopy

    world = campaign["simulation_state"]["world_model"]
    world["offers"], world["providers"] = deepcopy({**OFFERS, **ARMOURY}), deepcopy({**PROVIDERS, **RHEA})
    campaign["simulation_state"]["present_npc_state"]["present_npc_ids"].append("npc:rhea")
    return campaign


def test_a_worlds_gear_keeps_how_it_is_worn_and_fights_from_the_shop_to_the_fight() -> None:
    from app.apps.rpg.rules.interactions.equipment_runtime import project_equipment_stats
    from app.apps.rpg.rules.interactions.items import equip_item

    campaign = _with_armoury(_campaign(purse=200))
    purchase = bought(campaign["simulation_state"], "I buy a Gatewarden Shortsword from Rhea.")
    document, _ = reduce(campaign, purchase.changes)
    [sword] = document["simulation_state"]["player_state"]["inventory_state"]["items"]
    # The world's numbers, kept to the hero's level's band (gear-and-items.md section 4): a blade, worn in the main hand.
    assert sword["definition_id"] == "item:sword" and sword["gear"]["kind"] == "blade"
    assert sword["gear"]["slot"] == "main_hand" and sword["gear"]["authored"] == {
        "damage_min": 2, "damage_max": 4, "accuracy_bonus": 1}
    wielded = equip_item(document["simulation_state"], sword["item_id"])  # as the reading names it
    assert wielded.lines == ["You take up the Gatewarden Shortsword."]
    document, _ = reduce(document, wielded.changes)
    stats = project_equipment_stats(document["simulation_state"])["stats"]
    assert (stats["damage_min"], stats["damage_max"], stats["accuracy_bonus"]) == (2, 4, 1)  # nothing added to it


def test_an_unnamed_sale_goes_to_the_one_shop_here_that_deals_in_it() -> None:
    items = [{"item_id": "healing_potion", "name": "Healing Potion", "qty": 1},
             {"item_id": "iron_dagger", "name": "Iron Dagger", "qty": 1}]
    simulation = _with_armoury(_campaign(purse=0, items=items))["simulation_state"]
    assert sold(simulation, "I sell my Healing Potion.").lines == [
        "You sell the Healing Potion to Brindle Gearwing for 1 silver, 5 copper."]
    assert sold(simulation, "I sell my Iron Dagger.").lines == [
        "To whom do you sell the Iron Dagger: Brindle Gearwing or Captain Rhea?"]
    assert sold(simulation, "I sell my Iron Dagger to Rhea.").lines == ["You sell the Iron Dagger to Captain Rhea for 4 silver."]


def test_a_shop_buys_back_only_the_kinds_of_things_it_names() -> None:
    items = [{"item_id": "healing_potion", "name": "Healing Potion", "qty": 1, "category": "potion"},
             {"item_id": "item:shard", "name": "Aether Shard", "qty": 1, "category": "material"}]
    campaign = _with_armoury(_campaign(purse=0, items=items))
    campaign["simulation_state"]["world_model"]["providers"]["npc:rhea"]["buys"] = {"item_types": ["weapon", "armor"]}
    campaign["simulation_state"]["world_model"]["providers"]["npc:brindle"]["buys"] = {"item_types": ["material"]}
    simulation = campaign["simulation_state"]
    assert sold(simulation, "I sell my Healing Potion to Rhea.").lines == ["Captain Rhea does not buy the Healing Potion."]
    # Brindle buys his own goods back, and the materials he names; the captain neither.
    assert sold(simulation, "I sell my Healing Potion.").lines[0].startswith("You sell the Healing Potion to Brindle")
    assert sold(simulation, "I sell my Aether Shard.").lines == ["You sell the Aether Shard to Brindle Gearwing for 2 silver."]


def test_a_buyer_is_named_by_any_word_of_their_name_and_one_who_buys_nothing_refuses() -> None:
    """The review: "sell the shard to Rhea" sold to Brindle, and so did "sell the bread to Orik"."""
    items = [{"item_id": "item:shard", "name": "Aether Shard", "qty": 2, "category": "material"}]
    campaign = _with_armoury(_campaign(purse=0, items=items))
    world = campaign["simulation_state"]["world_model"]
    world["providers"]["npc:rhea"]["provider_name"] = "Captain Rhea Sunward"
    world["providers"]["npc:rhea"]["aliases"] = ["captain"]
    world["npcs"] = {"npc:orik": {"name": "Orik Stonewake"}, "npc:brindle": {"name": "Brindle Gearwing"},
                     "npc:rhea": {"name": "Captain Rhea Sunward"}}
    simulation = campaign["simulation_state"]
    assert sold(simulation, "sell the Aether Shard to Rhea").lines == [
        "You sell the Aether Shard to Captain Rhea Sunward for 2 silver."]
    assert sold(simulation, "sell the Aether Shard to Orik").lines == ["Orik Stonewake does not buy the Aether Shard."]


def test_a_count_reaches_past_a_hyphen_and_an_of() -> None:
    from tests.support.rpg_line_reader.line_words import wanted_count

    assert wanted_count("buy two ward-glass bucklers", "Ward-glass Buckler") == 2
    assert wanted_count("buy two half-plates", "Foundry Half-plate") == 2
    assert wanted_count("buy two potions of healing", "Potion of Healing") == 2
    assert wanted_count("I'd like two potions", "Potion of Healing") == 2
    assert wanted_count("buy two mugs of ale", "Mug of ale") == 2
    assert wanted_count("buy a buckler for 8 silver", "Ward-glass Buckler") == 1


def test_a_companion_spoken_to_is_no_buyer_and_a_names_own_number_no_count() -> None:
    """The tenth review: "Liora, I'll sell the Aether Shard" was refused as Liora's; "buy 50 feet of rope" bought ten."""
    from tests.support.rpg_line_reader.line_words import wanted_count

    items = [{"item_id": "item:shard", "name": "Aether Shard", "qty": 1, "category": "material"}]
    campaign = _campaign(purse=0, items=items)
    simulation = campaign["simulation_state"]
    simulation["world_model"]["npcs"] = {"npc:liora": {"name": "Liora Fen"}, "npc:orik": {"name": "Orik Stonewake"}}
    simulation["present_npc_state"]["present_npc_ids"].append("npc:liora")
    for text in ("Liora, I'll sell the Aether Shard", "sell the Aether Shard, Liora"):
        assert sold(simulation, text).lines[0].startswith("You sell the Aether Shard to Brindle Gearwing"), text
    assert sold(simulation, "Liora, sell the Aether Shard to Orik").lines == ["Orik Stonewake does not buy the Aether Shard."]
    assert wanted_count("buy 50 feet of rope", "50 Feet of Rope") == 1
    assert wanted_count("buy ten days of rations", "Ten Days of Rations") == 1
    assert wanted_count("buy two days of rations", "Ten Days of Rations") == 2


def test_the_buyer_named_first_buys_and_counts_keep_their_plurals() -> None:
    """The eleventh review: "Rhea, I want to sell the Iron Dagger" read "sell the Iron Dagger" as the buyer slot."""
    from tests.support.rpg_line_reader.line_words import wanted_count

    items = [{"item_id": "iron_dagger", "name": "Iron Dagger", "qty": 1, "category": "weapon"}]
    campaign = _with_armoury(_campaign(purse=0, items=items))
    simulation = campaign["simulation_state"]
    simulation["world_model"]["npcs"] = {"npc:rhea": {"name": "Captain Rhea"}, "npc:brindle": {"name": "Brindle Gearwing"}}
    for text in ("Rhea, I want to sell the Iron Dagger", "sell the Iron Dagger, Rhea, to pay for supper"):
        assert sold(simulation, text).lines == ["You sell the Iron Dagger to Captain Rhea for 4 silver."], text
    assert wanted_count("buy two pounds of salt", "Pound of Salt") == 2
    assert wanted_count("buy three potions", "Potion of the Three Moons") == 3
    assert wanted_count("buy 50 feet of rope", "50 Feet of Rope") == 1


def test_a_purpose_after_the_buyer_names_no_buyer_and_some_of_them_is_a_count() -> None:
    """The twelfth review: "sell the Aether Shard to Brindle to pay Liora back" was refused as Liora's; "two of the
    three potions" bought three."""
    from tests.support.rpg_line_reader.line_words import wanted_count

    items = [{"item_id": "item:shard", "name": "Aether Shard", "qty": 1, "category": "material"}]
    campaign = _campaign(purse=0, items=items)
    simulation = campaign["simulation_state"]
    simulation["world_model"]["npcs"] = {"npc:liora": {"name": "Liora Fen"}, "npc:brindle": {"name": "Brindle Gearwing"}}
    simulation["present_npc_state"]["present_npc_ids"].append("npc:liora")
    for text in ("sell the Aether Shard to Brindle to pay Liora back", "sell the Aether Shard to pay Liora back"):
        assert sold(simulation, text).lines[0].startswith("You sell the Aether Shard to Brindle Gearwing"), text
    assert wanted_count("buy two of the three health potions", "Health Potion") == 2


def test_the_thirteenth_reviews_sales_and_counts() -> None:
    """"two of the miners" is no count of torches; a "to" before the selling is where the hero goes, not the buyer."""
    from tests.support.rpg_line_reader.line_words import wanted_count

    assert wanted_count("buy three healing potions for two of the guards", "Healing Potion") == 3
    assert wanted_count("buy a torch for two of the miners", "Torch") == 1
    assert wanted_count("buy two of the three health potions", "Health Potion") == 2
    items = [{"item_id": "item:shard", "name": "Aether Shard", "qty": 1, "category": "material"}]
    simulation = _with_armoury(_campaign(purse=0, items=items))["simulation_state"]
    simulation["world_model"]["npcs"] = {"npc:rhea": {"name": "Captain Rhea"}, "npc:brindle": {"name": "Brindle Gearwing"}}
    assert sold(simulation, "go to Rhea and sell the Aether Shard to Brindle").lines[0].startswith(
        "You sell the Aether Shard to Brindle Gearwing")
