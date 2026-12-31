"""The trade rule (RQ-2.3): buying from and selling to the people who trade where the hero stands."""
from __future__ import annotations

import json
from types import SimpleNamespace

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.economy.trade import buy, buys_line, coins, offers_of, sell, sellers_here, stock_left, swap
from tests.support.rpg_reading import bought, sold
from app.apps.rpg.foundation.state.party_book import active_members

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
    assert outcome.lines == ["You pay 3 silver to Brindle Gearwing for Healing Potion."]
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
    assert meal.lines[-1] == "You eat it there. It eases your hunger." and _after(campaign, meal)["survival"]["hunger"] == 37  # a plain meal
    room = bought(campaign["simulation_state"], "I rent a room for the night from Orik.")
    [reserved] = _after(campaign, room)["active_services"]
    assert reserved["offer_id"] == "npc:orik:night" and reserved["status"] == "active"
    assert reserved["effects"]["duration"] == "one_night"


def test_what_cannot_be_bought_is_refused_and_an_unnamed_purchase_lists_the_offers() -> None:
    simulation = _campaign(purse=20)["simulation_state"]
    assert bought(simulation, "I buy a Healing Potion from Brindle.").lines == [
        "You cannot afford Healing Potion: it costs 3 silver and you have 2 silver."]
    from app.apps.rpg.rules.economy.trade import _in_line

    assert [_in_line(label) for label in ("A plain meal", "Snack", "Aurelian Coat")] == ["a plain meal", "Snack", "Aurelian Coat"]
    listed = bought(simulation, "I buy supplies from Brindle Gearwing.")
    assert listed.kind == "listed" and listed.changes == []
    assert listed.lines == ["Brindle Gearwing offers: Healing Potion (3 silver). Nothing is sold until you name one."]
    assert bought(_campaign(here="loc:grove")["simulation_state"], "I buy a healing potion.").lines == ["No one here sells that."]
    sold_out = _campaign()
    sold_out["simulation_state"]["trade"] = {"stock": {"npc:orik:night": 0}}
    assert bought(sold_out["simulation_state"], "I rent a room from Orik.").lines == ["A night's lodging is sold out."]
    assert bought({"world_model": {}}, "buy bread") is None  # no economy section: the older path's


def test_what_is_on_sale_here_is_told_seller_by_seller_when_asked_of_no_one() -> None:
    """The playtest: "What food can I buy here?" was told as counters whose shelves could not be made out."""
    from app.apps.rpg.rules.player.requests import status

    simulation = _campaign()["simulation_state"]
    assert status(simulation, ("wares",)).lines == [
        "Orik Stonewake offers: A night's lodging (5 silver), A hot meal (8 copper).",
        "Brindle Gearwing offers: Healing Potion (3 silver)."]
    simulation["trade"] = {"stock": {"npc:orik:night": 0}}
    assert status(simulation, ("wares",)).lines[0] == "Orik Stonewake offers: A hot meal (8 copper)."
    assert status(_campaign(here="loc:grove")["simulation_state"], ("wares",)).lines == [
        "No one here has anything for sale now."]


def test_a_question_naming_goods_on_sale_is_told_what_is_sold(monkeypatch) -> None:
    """The Vesper-9 playthrough: "What can I get to eat here for a few credits?", read by the dishes' ids, was told the
    hero's health and pack."""
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.session.turn import intent
    from app.apps.rpg.session.turn.scene import scene_view

    campaign = _campaign()
    for goods, told in ((["npc:orik:meal"], ("food",)), (["npc:orik:night"], ("beds",)),
                        (["npc:orik:meal", "npc:brindle:healing-potion"], ("wares",)), (["npc:orik:gone"], ())):
        row = {"family": "status", "confidence": 0.9, "asks": True, "slots": {"topics": goods}}
        gateway = SimpleNamespace(generate=lambda *_a, _row=row, **_k: json.dumps({"readings": [_row]}))
        monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda _gateway=gateway: _gateway)
        reading = intent.read_with_model(campaign, scene_view(campaign["simulation_state"]), "What can I get to eat here for a few credits?").reading
        assert reading is not None and (reading.family, reading.slots.status) == ("status", told)


def test_what_there_is_to_eat_is_told_alone_and_a_street_of_sellers_by_what_they_sell(monkeypatch) -> None:
    """"Is there anywhere to eat here?" in a street of twenty sellers told every ride, crate and round on sale."""
    from app.apps.rpg.rules.economy import trade, wares
    from app.apps.rpg.rules.player.requests import status

    simulation = _campaign()["simulation_state"]
    street = [({"provider_id": f"npc:{index}", "provider_name": name}, [offer]) for index, (name, offer) in enumerate((
        ("Dane", {"offer_id": "o:rope", "label": "Rope", "service_kind": "shop_goods"}),
        ("Ede", {"offer_id": "o:stew", "label": "Stew", "service_kind": "meal"}),
        ("Finn", {"offer_id": "o:cot", "label": "Cot", "service_kind": "lodging"}),
        ("Gro", {"offer_id": "o:tea", "label": "Tea", "service_kind": "drink"}),
        ("Hale", {"offer_id": "o:cup", "label": "Cup", "service_kind": "shop_goods"}),
        ("Ina", {"offer_id": "o:pin", "label": "Pin", "service_kind": "shop_goods"}),
        ("Jory", {"offer_id": "o:hat", "label": "Hat", "service_kind": "shop_goods"})))]
    cost = {"o:rope": 5, "o:stew": 3, "o:cot": 9, "o:tea": 1, "o:cup": 2, "o:pin": 1, "o:hat": 4}
    for module in (trade, wares):
        monkeypatch.setattr(module, "sellers_here", lambda _: [seller for seller, _offers in street])
        monkeypatch.setattr(module, "offers_of", lambda _, seller: next(rows for row, rows in street if row is seller))
        monkeypatch.setattr(module, "stock_left", lambda *_: None)
        monkeypatch.setattr(module, "price_of", lambda _sim, _seller, offer: (cost[offer["offer_id"]], []))
        monkeypatch.setattr(module, "_seen", lambda *_: ())
    food = "Food and drink: Tea (1 copper from Gro), Stew (3 copper from Ede)."
    beds = "Beds for the night: Cot (9 copper from Finn)."
    assert status(simulation, ("food",)).lines == [food] and status(simulation, ("beds",)).lines == [beds]
    assert status(simulation, ("wares",)).lines == [food, beds, "Goods and services: Pin (1 copper from Ina), Cup (2 "
                                                    "copper from Hale), Hat (4 copper from Jory), Rope (5 copper from Dane)."]
    del street[1:4]
    assert status(simulation, ("food",)).lines == ["No one here has food or drink for sale now."]
    # Past midnight on a street of six who let beds by day, "I look for a bed" was told only that no one here had one.
    world = simulation["world_model"]
    here = simulation["player_state"]["location_id"]
    world.setdefault("npcs", {})["npc:nan"] = {"name": "Nan"}
    world.setdefault("offers", {})["npc:nan"] = [{"label": "Bunk", "service_kind": "lodging"}]
    world.setdefault("locations", {})[here] = {}
    world.setdefault("routines", []).append({"npc_id": "npc:nan", "schedule": [{"location_id": here, "from_hour": 7}]})
    assert status(simulation, ("beds",)).lines == ["No one here has a bed for the night. At other hours: Nan (from 07:00)."]


def test_a_seller_asked_for_what_only_another_here_sells_says_who_does() -> None:
    simulation = _campaign()["simulation_state"]
    potion = next(row["offer_id"] for row in simulation["world_model"]["offers"]["npc:brindle"]
                  if row["offer_id"].endswith("potion"))
    asked = buy(simulation, potion, "npc:orik")
    assert asked is not None and asked.refused and asked.changes == []
    assert asked.lines == ["Orik Stonewake doesn't sell Healing Potion. Brindle Gearwing, here too, sells it for 3 silver."]


def test_a_trader_the_line_does_not_name_is_not_the_one_asked() -> None:
    """The Hollowmere playtest: "I buy six coarse rations from the provisions stall", read as asked of a trader beside
    the stall, was refused: that trader has none."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate
    from app.apps.rpg.session.turn import intent_deals
    from app.apps.rpg.session.turn.scene import scene_view

    simulation = _campaign()["simulation_state"]
    potion = next(row["offer_id"] for row in simulation["world_model"]["offers"]["npc:brindle"]
                  if row["offer_id"].endswith("potion"))
    simulation["world_model"] = {**simulation["world_model"], "npcs": {"npc:orik": {"name": "Orik"}}}
    simulation["present_npc_state"] = {"present_npc_ids": ["npc:orik"]}
    read = IntentCandidate(family="buy", target_id=potion, target_kind="offer", second_target_id="npc:orik", confidence=0.9)
    for line, asked in (("I buy a healing potion from the shelf.", None), ("I buy a healing potion from him.", "npc:orik"),
                        ("I buy a healing potion of Orik.", "npc:orik")):
        assert intent_deals.of_seller(simulation, scene_view(simulation), read, line).second_target_id == asked, line


def test_a_ware_called_by_its_name_is_not_swapped_for_what_the_named_seller_has() -> None:
    """The Hollowmere month: "ten coarse rations from Rafe", a cook, bought a bowl of pottage."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneEntity, SceneView
    from app.apps.rpg.session.turn import intent_deals

    simulation = {"world_model": {"offers": {"npc:rafe": [{"offer_id": "offer:stew", "service_kind": "meal"}],
                                             "stall:1": [{"offer_id": "offer:ration", "service_kind": "meal"}]}}}
    scene = SceneView((SceneEntity("npc:rafe", "person", ("Rafe",), here=True), SceneEntity("offer:stew", "offer", ("Stew",), here=True),
                       SceneEntity("offer:ration", "offer", ("Coarse ration",), here=True)))
    read = IntentCandidate(family="buy", target_id="offer:ration", target_kind="offer", confidence=0.9)
    for line, ware in (("I buy ten coarse rations from Rafe.", "offer:ration"), ("I buy something hot from Rafe.", "offer:stew")):
        meant = intent_deals.of_seller(simulation, scene, read, line)
        assert (meant.target_id, meant.second_target_id) == (ware, "npc:rafe"), line


def test_a_seller_away_from_their_counter_is_said_to_be_and_when_they_are_back() -> None:
    """The cook, at the market until two, was told as a name nobody in the place traded under."""
    simulation = _campaign()["simulation_state"]
    simulation["present_npc_state"] = {"present_npc_ids": ["npc:brindle"]}
    simulation["world_model"] = {**simulation["world_model"], "locations": {"loc:village": {}, "loc:market": {}},
                                 "npcs": {"npc:orik": {"name": "Orik Stonewake"}}, "routines": [
        {"npc_id": "npc:orik", "schedule": [
            {"from_hour": 7, "to_hour": 14, "location_id": "loc:market", "activity": "buying greens"},
            {"from_hour": 14, "to_hour": 24, "location_id": "loc:village", "activity": "cooking", "kind": "work"}]}]}
    away = "Orik Stonewake is not here now: their day here begins at 14:00."
    assert buy(simulation, "npc:orik:meal", "npc:orik").lines == [away]
    assert buy(simulation, "npc:orik:meal").lines == [away]
    assert buy(simulation, "", "npc:nobody").lines == ["No one here by that name sells anything."]
    # Somebody who stands there but keeps no counter is told by name (the Hollowmere playtest).
    simulation["present_npc_state"]["present_npc_ids"].append("npc:cass")
    simulation["world_model"]["npcs"]["npc:cass"] = {"name": "Cass Weir"}
    assert buy(simulation, "", "npc:cass").lines == ["Cass Weir has nothing to sell."]


def test_a_dealer_who_is_elsewhere_is_said_to_be_and_no_time_passes() -> None:
    """The Vesper-9 playthrough: a swap asked of a dealer two places away took ten minutes, told as his stall
    turning the hero down with the dealer behind the counter."""
    from app.apps.rpg.foundation.state.changes import TimeAdvanced
    from app.apps.rpg.session.turn.trade import ABSENT, resolve_trade

    document = _campaign(here="loc:grove", purse=50)
    simulation = document["simulation_state"]
    simulation["present_npc_state"] = {"present_npc_ids": []}
    world = simulation["world_model"]
    world["npcs"] = {"npc:brindle": {"name": "Brindle Gearwing"}}
    world["locations"] = {"loc:grove": {"name": "The Grove"}, "loc:village": {"name": "The Village"}}
    offer = world["offers"]["npc:brindle"][0]["offer_id"]
    asked = buy(simulation, offer, "npc:brindle")
    assert (asked.lines, asked.kind) == (["Brindle Gearwing is not here."], ABSENT)
    simulation["hero_knowledge"] = {"entries": {"npc:brindle": {"kind": "met"}, "loc:village": {"kind": "visited"}}}
    for party in ("npc:brindle", ""):
        dealt = resolve_trade(document, offer, party)
        assert dealt is not None and dealt.lines == ["Brindle Gearwing is not here: they trade at the Village."]
        assert dealt.minutes == 0 and not any(isinstance(change, TimeAdvanced) for change in dealt.changes)


def test_a_dealer_asleep_is_told_as_woken() -> None:
    """The Vesper-9 playthrough: a dealer "asleep behind the shutter" at midnight traded as if at the counter."""
    from app.apps.rpg.session.turn.trade import resolve_trade

    document = _campaign()
    world = document["simulation_state"]["world_model"]
    world["npcs"] = {"npc:brindle": {"name": "Brindle Gearwing"}}
    world["locations"] = {"loc:village": {"name": "The Village"}}
    world["routines"] = [{"npc_id": "npc:brindle", "schedule": [
        {"location_id": "loc:village", "from_hour": 8, "to_hour": 22, "activity": "at the counter"},
        {"location_id": "loc:village", "from_hour": 22, "to_hour": 8, "activity": "asleep", "state": "asleep"}]}]
    offer = world["offers"]["npc:brindle"][0]["offer_id"]
    woken = "Brindle Gearwing was asleep, and wakes to deal with you."
    for hour, told in ((12, False), (23, True)):
        document["simulation_state"]["environment"] = {"absolute_minutes": hour * 60}
        assert (resolve_trade(document, offer, "npc:brindle").lines[0] == woken) is told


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


HIDES = {"item_id": "item:hide", "definition_id": "item:hide", "name": "grey hide", "category": "material", "qty": 4,
         "gear": {"kind": "material", "definition_id": "item:hide"}}


def test_a_stack_is_sold_by_the_count_asked_and_no_more_than_is_carried() -> None:
    """Four hides asked for sold one, and not a word of the other three."""
    campaign = _campaign(items=[HIDES])
    one = sell(campaign["simulation_state"], "item:hide", "npc:brindle")
    each = next(change.delta_copper for change in one.changes if hasattr(change, "delta_copper"))
    assert one.lines[0].startswith("You sell the grey hide to Brindle Gearwing")
    for asked, sold_now in ((3, 3), (4, 4), (9, 4)):
        outcome = sell(campaign["simulation_state"], "item:hide", "npc:brindle", asked)
        assert outcome.lines[0].startswith(f"You sell {sold_now} × grey hide to Brindle Gearwing"), asked
        assert next(change.delta_copper for change in outcome.changes if hasattr(change, "delta_copper")) == each * sold_now
        left = [item for item in _after(campaign, outcome)["player_state"]["inventory_state"]["items"]]
        assert sum(int(item["qty"]) for item in left) == 4 - sold_now


def test_goods_named_in_the_plural_are_the_whole_stack(monkeypatch) -> None:
    from app.apps.rpg.rules.intent.reading import SceneEntity, SceneView
    from app.apps.rpg.session.turn import intent
    from tests.unit.rpg.test_turn_intent import _gateway

    scene = SceneView(entities=(SceneEntity("item:hide", "item", ("grey hide",), here=True),))
    document = _campaign(items=[HIDES])

    def count(line: str, slots: str = "{}") -> int | None:
        _gateway(monkeypatch, f'{{"readings": [{{"family": "sell", "target_id": "item:hide", "confidence": 0.9, "slots": {slots}}}]}}')
        return intent.read_with_model(document, scene, line).reading.slots.quantity

    assert count("I sell the burrower hides") == count("I sell all of the grey hide") == count("I sell all four grey hides") == 4
    assert (count("I sell two of the grey hides"), count("I sell three grey hides"), count("I sell 9 grey hides")) == (2, 3, 4)
    assert count("I sell the grey hides for two silver") == 4  # the price is no count
    assert count("I take 2 silver for the hides") == count("I sell for 3 silver my grey hides") == 4
    for line, gone in (("I sell all my hides but one", 3), ("I sell all but two of the grey hides", 2), ("I sell all the hides except two", 2),
                       ("I sell the grey hides, all three", 3), ("I sell two or three hides", 3), ("I sell all but keep three hides", 1),
                       ("I sell the grey hides, keeping two", 2), ("I sell all but one", 3), ("I sell the grey hides, all 2 silver each", 4),
                       ("I sell all the hides, but 2 silver is my lowest price", 4), ("I sell all my hides but keep one lamp", 4), ("I sell three hides and keep one", 3),
                       ("I sell a hide and keep all the others", None), ("I sell half of all my hides", None),
                       ("I sell the hides, but not all of them", None), ("I sell some of the hides", None)):
        assert count(line) == gone, line
    assert count("I sell the hide, that's all") in (None, 1)
    assert count("I sell two of the hides", '{"quantity": 2}') == 2
    assert count("I sell one of the hides") is None and count("I sell the grey hide") is None


def test_what_is_carried_says_what_is_in_hand() -> None:
    """The Hollowmere month: "What weapon am I holding?" listed two weapons and not which was held."""
    from app.apps.rpg.rules.player.requests import status

    items = [{"item_id": "dagger", "name": "Iron Dagger", "quantity": 1}, {"item_id": "pick", "name": "Pick", "quantity": 1}]
    held = {"player_state": {"inventory_state": {"items": items, "equipment": {"main_hand": "pick"}}}}
    assert status(held, ("inventory",)).lines[0].startswith("You carry Iron Dagger, Pick, with the Pick in hand; your purse holds")


def test_a_thing_given_for_a_thing_on_offer_is_one_deal_and_a_deal_that_falls_short_changes_nothing() -> None:
    """The Vesper-9 playthrough: "I trade my rain cloak to Pell for a stim patch" was asked back as a sale or a purchase."""
    cloak = {"item_id": "cloak", "name": "Fine Cloak", "quantity": 1, "gear": {"kind": "clothing", "value": 40}}
    campaign = _campaign(purse=10, items=[cloak])  # half of 40, and 10 in hand: the potion's 30
    done = swap(campaign["simulation_state"], "cloak", "npc:brindle:healing-potion", "npc:brindle")
    assert done.kind == "bought" and done.lines == [
        "You sell the Fine Cloak to Brindle Gearwing for 2 silver.",
        "You pay 3 silver to Brindle Gearwing for Healing Potion."]
    player = _after(campaign, done)["player_state"]
    assert [item["name"] for item in player["inventory_state"]["items"]] == ["Healing Potion"]
    assert player["currency"] == {"gold": 0, "silver": 0, "copper": 0}
    short = swap(_campaign(purse=5, items=[cloak])["simulation_state"], "cloak", "npc:brindle:healing-potion", "npc:brindle")
    assert short.refused and not short.changes and short.lines == [
        "You cannot afford Healing Potion: it costs 3 silver and you have 2 silver, 5 copper.",
        "What you offer would bring 2 silver, counted in what you have. Nothing changes hands."]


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
    assert outcome.lines == ["You pay 6 silver to Brindle Gearwing for 2 × Healing Potion."]
    after = _after(campaign, outcome)
    assert potions(after) == 2 and stock_left(after, OFFERS["npc:brindle"][0]) == 1
    outcome = bought(campaign["simulation_state"], "I buy five Healing Potions from Brindle Gearwing.")
    assert potions(_after(campaign, outcome)) == 3 and outcome.lines[-1] == "That is all there is of Healing Potion."
    poor = _campaign(purse=70)
    outcome = bought(poor["simulation_state"], "I buy 3 Healing Potions from Brindle Gearwing.")
    assert potions(_after(poor, outcome)) == 2 and outcome.lines[-1] == "That is all you can afford of Healing Potion."
    meal = bought(campaign["simulation_state"], "I buy two hot meals from Orik.")  # a meal is one, eaten now
    assert meal.lines[0] == "You pay 8 copper to Orik Stonewake for a hot meal."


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
    assert sold(simulation, "I sell my Healing Potion to Rhea.").lines == ["Captain Rhea does not buy the Healing Potion; Brindle Gearwing does."]
    simulation["world_model"]["providers"]["npc:rhea"]["buys"] = {"item_types": ["potion"]}
    simulation["world_model"]["providers"]["npc:rhea"]["location_id"] = "loc:tower"
    simulation["world_model"].setdefault("locations", {})["loc:tower"] = {"name": "The Watchtower"}
    assert buys_line(simulation, "npc:rhea") == "of the hero: potion, for 50% of its price, only at The Watchtower"
    simulation["present_npc_state"] = {**simulation.get("present_npc_state", {}), "present_npc_ids": ["npc:rhea", "npc:brindle"]}
    simulation["world_model"].setdefault("npcs", {})["npc:rhea"] = {"name": "Captain Rhea"}
    away = sell(simulation, "healing_potion", "npc:rhea", 1)
    assert away.refused and away.lines == ["Captain Rhea trades at the Watchtower, not here."]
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
    assert sold(simulation, "sell the Aether Shard to Orik").lines == ["Orik Stonewake does not buy the Aether Shard; Brindle Gearwing does."]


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
    assert sold(simulation, "Liora, sell the Aether Shard to Orik").lines == ["Orik Stonewake does not buy the Aether Shard; Brindle Gearwing does."]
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


def _with_company(purse=100, **hungers):
    campaign = _campaign(purse=purse)
    campaign["simulation_state"]["player_state"]["party_state"] = {"companions": [
        {"npc_id": f"npc:{name}", "name": name.title(), "status": "active", "needs": {"hunger": hunger, "thirst": 0, "fatigue": 0}}
        for name, hunger in hungers.items()]}
    return campaign


def test_meals_bought_for_so_many_feed_the_companions_too_whoever_is_hungriest_first() -> None:
    campaign = _with_company(dace=20, ines=60)
    both = buy(campaign["simulation_state"], "npc:orik:meal", quantity=3)
    assert both.lines[0].startswith("You pay 2 silver, 4 copper to Orik Stonewake for 3 × ")
    assert "Ines and Dace eat one with you." in both.lines
    after = _after(campaign, both)
    assert after["survival"]["hunger"] < 50
    hunger = {row["npc_id"]: row["needs"]["hunger"] for row in active_members(after)}
    assert hunger["npc:dace"] < 20 and hunger["npc:ines"] < 60
    two = buy(campaign["simulation_state"], "npc:orik:meal", quantity=2)
    assert "Ines eats one with you." in two.lines  # the hungrier of the two
    alone = buy(campaign["simulation_state"], "npc:orik:meal")
    assert not any("with you" in line for line in alone.lines)


def test_a_meal_bought_for_a_companion_is_theirs_and_one_who_has_eaten_lets_the_hungry_eat() -> None:
    campaign = _with_company(dace=20, ines=60)
    theirs = buy(campaign["simulation_state"], "npc:orik:meal", "npc:dace")
    assert "Dace eats it." in theirs.lines and not any("eases your" in line for line in theirs.lines)
    after = _after(campaign, theirs)
    assert after["survival"]["hunger"] == 50
    assert [row["needs"]["hunger"] for row in active_members(after)] == [7, 60]
    campaign["simulation_state"]["survival"]["hunger"] = 5
    both = buy(campaign["simulation_state"], "npc:orik:meal", quantity=2)
    assert "Ines and Dace eat one each." in both.lines
    assert _after(campaign, both)["survival"]["hunger"] == 5
    # "One for Dace and one for me": the hero eats, though Ines is hungrier; two companions named are the two who eat.
    mine = buy(campaign["simulation_state"], "npc:orik:meal", "npc:dace", quantity=2)
    assert "Dace eats one with you." in mine.lines and _after(campaign, mine)["survival"]["hunger"] < 5
    named = buy(campaign["simulation_state"], "npc:orik:meal", "npc:dace", quantity=2, eaters=("npc:dace", "npc:ines"))
    assert "Dace and Ines eat one each." in named.lines


def test_a_room_bought_for_the_hero_and_a_companion_is_had_of_who_lets_it() -> None:
    campaign = _with_company(dace=20)
    room = buy(campaign["simulation_state"], "npc:orik:night", "npc:dace")
    assert not room.refused and "to Orik Stonewake for" in room.lines[0]


def test_more_meals_than_mouths_are_not_served_and_the_line_says_so() -> None:
    outcome = buy(_campaign()["simulation_state"], "npc:orik:meal", quantity=3)
    assert outcome.lines[0].startswith("You pay 8 copper to Orik Stonewake for")
    assert outcome.lines[-1] == ("A meal here is one for you and one for each who travels with you, so 1 is served and paid for, not 3.")


def test_a_counter_meal_is_not_sold_for_the_road() -> None:
    from app.apps.rpg.rules.economy.trade import eaten_here

    simulation = _campaign()["simulation_state"]
    for line in ("I buy a stew for the road.", "I buy a stew to take with me.", "I get a meal for later.",
                 "I buy stew and bread enough for five days.", "I buy a stew for the next 3 days.", "I buy stew for the week."):
        assert "is served to be eaten here, not to carry off." in eaten_here(simulation, "npc:orik:meal", line), line
    for line in ("I buy a stew.", "I buy a stew for three silver, days before the feast."):
        assert eaten_here(simulation, "npc:orik:meal", line) == "", line
    assert eaten_here(simulation, "npc:orik:nothing", "I buy it for the road.") == ""


def test_more_goods_than_are_sold_at_once_are_not_cut_without_a_word() -> None:
    # The Hollowmere playtest: thirty rations asked for, ten paid for and carried off, and nothing said of the rest.
    from app.apps.rpg.rules.economy.staples import with_stalls

    campaign = _campaign()
    simulation = campaign["simulation_state"]
    simulation["world_model"] = with_stalls({**simulation["world_model"], "locations": {
        "loc:village": {"name": "Village", "land": {"settlement": "loc:village"}}}})
    simulation["player_state"]["inventory_state"]["currency"] = {"gold": 50, "silver": 0, "copper": 0}
    simulation["player_state"]["currency"] = {"gold": 50, "silver": 0, "copper": 0}
    seller = next(row for row in sellers_here(simulation) if row["provider_id"].startswith("stall:"))
    ration = next(offer for offer in offers_of(simulation, seller) if "ration" in offer["label"].lower())
    outcome = buy(simulation, ration["offer_id"], quantity=30)
    assert outcome.lines[-1] == "No more than 10 are sold at one time: that is 10 of the 30 you asked for."
    assert not any("No more than" in line for line in buy(simulation, ration["offer_id"], quantity=10).lines)
