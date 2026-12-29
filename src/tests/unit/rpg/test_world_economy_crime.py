"""The world economy, phase 8 (docs/rpg/design/world-economy.md, sections 15, 16 and 22): crime and class.

Contraband and goods the purse can't declare smuggled past a customs post or seized with a fine (Q-232), a bounty at
the second offence, the watch collecting bounties and unpaid debts, fences buying contraband and stolen goods, honest
sellers refusing a known theft; a person's class in the coin they ask; the Trade margins and Law settings.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules.crime import arrest, law as crime_law
from app.apps.rpg.rules.crime import record
from app.apps.rpg.rules.economy import carrying, crime, laws, market_trade, quotes, trade
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
CITY = "location:aurelia:valecourt"
FACTION = "group:crown"


def _in_city() -> dict:
    doc = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    return reduce(doc, [c.LocationChanged(location_id=CITY, location_name="Valecourt")])[0]


def _purse(doc: dict) -> int:
    return copper_in(doc["simulation_state"]["player_state"]["currency"])


def _balanced(doc: dict) -> bool:
    return B.balanced(doc["simulation_state"]["world_economy"], _purse(doc))


def _setting(doc: dict, key: str, value: str) -> dict:
    rules = doc["simulation_state"].setdefault("campaign_rules", {})
    rules.setdefault("settings", {})[key] = value
    return doc


def _with_food(doc: dict, units: int = 5) -> dict:
    bought = trade.buy(doc["simulation_state"], "goods:food", quantity=units)
    assert bought is not None and bought.kind == "bought", bought
    return reduce(doc, bought.changes)[0]


def _away(doc: dict) -> str:
    locations = doc["simulation_state"]["world_model"]["locations"]
    region = locations[CITY]["region_id"]
    return next(key for key, row in sorted(locations.items()) if row.get("region_id") not in ("", None, region))


def _with_customs(doc: dict, *, ban_food: bool = False, rate_k: int = 100) -> dict:
    simulation = doc["simulation_state"]
    locations = simulation["world_model"]["locations"]
    region = locations[_away(doc)]["region_id"]
    profile = simulation["world_model"]["economy"]
    profile["laws"] = [*profile["laws"], {"id": "law:customs:x", "kind": "customs", "place": "", "faction": FACTION,
                                          "region": region, "rate_k": rate_k}]
    if ban_food:
        profile["laws"].append({"id": "law:ban:x", "kind": "ban", "place": "", "region": region, "group": "food"})
    simulation["world_economy"]["treasuries"][laws.treasury_of_faction(FACTION)] = {"cash": 0}
    return doc


def _crossing(doc: dict, *, caught: bool, keys: str = "k") -> tuple[list, list[str]]:
    """The customs crossing with the first turn key whose roll is caught (or not)."""
    for n in range(60):
        changes, lines = laws.hero_customs(doc["simulation_state"], CITY, _away(doc), turn_key=f"{keys}{n}")
        if any(change.type == "offence_identified" for change in changes) == caught:
            return changes, lines
    raise AssertionError("no such roll in 60 keys")


# -- customs and smuggling --------------------------------------------------------------------------------------------

def test_contraband_rides_hidden_and_slips_past_or_is_seized_with_a_fine() -> None:
    doc = _with_customs(_with_food(_in_city()), ban_food=True)
    passed, said = _crossing(doc, caught=False)
    assert not any(change.type == "item_removed" for change in passed) and "slip" in said[-1]
    caught, said = _crossing(doc, caught=True)
    seized = [change for change in caught if change.type == "item_removed"]
    fine = next(change for change in caught if change.type == "purse_changed")
    worth = carrying.worth(doc["simulation_state"])
    assert seized and fine.delta_copper == -F.share(worth, F.FINE_K)
    assert fine.counterparty == laws.treasury_of_faction(FACTION) and "seize" in said[-1]
    after, _ = reduce(doc, caught)
    assert _balanced(after) and carrying.goods_carried(after["simulation_state"]) == []
    # one catch, one offence on the customs faction's record (crime-and-law.md, 0b)
    assert record.count_of(after["simulation_state"], f"faction:{FACTION}", "smuggling") == 1


def test_a_second_catch_owes_the_worth_again_and_the_law_is_paid_it() -> None:
    law = f"faction:{FACTION}"
    doc = _with_customs(_with_food(_in_city()), ban_food=True)
    doc, _ = reduce(doc, _crossing(doc, caught=True)[0])
    doc = _with_food(doc)
    worth = carrying.worth(doc["simulation_state"])
    changes, said = _crossing(doc, caught=True, keys="j")  # another turn's crossing
    assert "owe" in said[-1]
    doc, _ = reduce(doc, changes)
    assert record.count_of(doc["simulation_state"], law, "smuggling") == 2
    owed = crime_law.fine_due(crime_law.open_offences(doc["simulation_state"], law))
    assert owed >= F.share(worth, F.BOUNTY_K) > 0
    assert crime.law_told(doc["simulation_state"])[0].startswith("Wanted by ")
    assert " for smuggling; the fines come to " in crime.law_told(doc["simulation_state"])[0]
    # the watch no longer collects it on its own (phase 2): the hero pays the law, coin then goods (section 9)
    doc["simulation_state"]["world_model"].setdefault("watch", []).append(
        {"location_id": CITY, "group_id": FACTION, "npc_ids": [], "jail_id": CITY})
    assert crime.law_turn(doc["simulation_state"]) == ([], [])
    purse = _purse(doc)
    made, said = arrest.paid(doc["simulation_state"], law)
    doc, _ = reduce(doc, made)
    assert _purse(doc) <= purse and _balanced(doc) and "fines" in said[0]
    left = crime_law.fine_due(crime_law.open_offences(doc["simulation_state"], law))
    assert left < owed
    if not left:
        assert crime.law_told(doc["simulation_state"]) == []


def test_goods_the_purse_cannot_declare_are_smuggled() -> None:
    doc = _with_customs(_with_food(_in_city(), 20), rate_k=500)
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=-_purse(doc), reason="spent",
                                         counterparty=B.households_of(market_trade.market_here(doc["simulation_state"])))])
    changes, said = _crossing(doc, caught=False)
    assert not any(change.type == "purse_changed" for change in changes) and "slip" in said[-1]


def test_the_law_setting_sets_the_posts_watch() -> None:
    doc = _with_customs(_with_food(_in_city()), ban_food=True)
    lax = [laws.hero_customs(_setting(doc, "law", "lax")["simulation_state"], CITY, _away(doc), turn_key=f"k{n}")
           for n in range(40)]
    strict = [laws.hero_customs(_setting(doc, "law", "strict")["simulation_state"], CITY, _away(doc), turn_key=f"k{n}")
              for n in range(40)]
    caught = [sum(any(ch.type == "offence_identified" for ch in changes) for changes, _ in runs) for runs in (lax, strict)]
    assert caught[0] < caught[1]


# -- the watch and debts ----------------------------------------------------------------------------------------------

def test_the_watch_collects_a_debt_left_unpaid_to_a_lender_here() -> None:
    doc = _in_city()
    market = market_trade.market_here(doc["simulation_state"])
    loan = {"lender": B.households_of(market), "lender_id": "", "borrower": B.HERO, "borrower_id": "",
            "principal": 10, "owed": 10, "remainder_k": 0, "rate_k": 40, "start": 0, "due": 28, "weeks": 4,
            "state": "defaulted", "told": "seizure", "market": market}
    doc, _ = reduce(doc, [c.LoanChanged(loan_id="loan:x", record=loan)])
    purse = _purse(doc)
    made, said = crime.law_turn(doc["simulation_state"])
    doc, _ = reduce(doc, made)
    assert _purse(doc) == purse - 10 and _balanced(doc) and "settled" in said[0]
    assert doc["simulation_state"]["world_economy"]["loans"]["loan:x"]["state"] == "repaid"



def test_the_watch_takes_only_the_goods_that_cover_a_debt_sold_to_a_buyer_here() -> None:
    doc = _with_food(_in_city(), 20)
    market = market_trade.market_here(doc["simulation_state"])
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=-_purse(doc), reason="spent", counterparty=B.households_of(market))])
    one = quotes.hero_sells(market_trade.model_of(doc["simulation_state"]), market_trade.book_of(doc["simulation_state"]),
                            market, "goods:food", 1)
    loan = {"lender": B.households_of(market), "lender_id": "", "borrower": B.HERO, "borrower_id": "",
            "principal": one, "owed": one, "remainder_k": 0, "rate_k": 0, "start": 0, "due": 28, "weeks": 4,
            "state": "defaulted", "told": "seizure", "market": market}
    doc, _ = reduce(doc, [c.LoanChanged(loan_id="loan:x", record=loan)])
    households = B.cash_of(market_trade.book_of(doc["simulation_state"]), B.households_of(market))
    carried = carrying.goods_carried(doc["simulation_state"])[0][2]
    made, said = crime.law_turn(doc["simulation_state"])
    doc, _ = reduce(doc, made)
    assert carrying.goods_carried(doc["simulation_state"])[0][2] == carried - 1 and "1 × " in said[0]
    assert B.cash_of(market_trade.book_of(doc["simulation_state"]), B.households_of(market)) == households + one
    assert _balanced(doc)


def test_the_watch_collects_a_debt_with_its_interest_to_today() -> None:
    doc = _in_city()
    market = market_trade.market_here(doc["simulation_state"])
    today = market_trade.today(doc["simulation_state"])
    loan = {"lender": B.households_of(market), "lender_id": "", "borrower": B.HERO, "borrower_id": "",
            "principal": 100, "owed": 100, "remainder_k": 0, "rate_k": 100, "start": today - 3 * F.WEEK, "due": 0,
            "weeks": 1, "state": "defaulted", "told": "seizure", "market": market}
    doc, _ = reduce(doc, [c.LoanChanged(loan_id="loan:x", record=loan)])
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=500, reason="given", counterparty=B.households_of(market))])
    purse = _purse(doc)
    made, _ = crime.law_turn(doc["simulation_state"])
    doc, _ = reduce(doc, made)
    assert _purse(doc) == purse - 121  # two more weeks at 10%: 110, then 121
    row = doc["simulation_state"]["world_economy"]["loans"]["loan:x"]
    assert row["state"] == "repaid" and row["weeks"] == 3


def test_customs_at_two_posts_the_purse_cannot_both_pay_hides_everything() -> None:
    doc = _with_customs(_with_food(_in_city(), 20), rate_k=300)
    simulation = doc["simulation_state"]
    region = simulation["world_model"]["locations"][_away(doc)]["region_id"]
    simulation["world_model"]["economy"]["laws"].append({"id": "law:customs:y", "kind": "customs", "place": "",
                                                         "faction": FACTION, "region": region, "rate_k": 300})
    worth = carrying.worth(simulation)
    market = market_trade.market_here(simulation)
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=F.share(worth, 300) + 1 - _purse(doc), reason="evened",
                                         counterparty=B.households_of(market))])
    changes, said = _crossing(doc, caught=False)
    assert not any(change.type == "purse_changed" for change in changes) and "slip" in said[-1]


# -- fences and stolen goods ------------------------------------------------------------------------------------------

def _with_fence(doc: dict) -> dict:
    simulation = doc["simulation_state"]
    simulation["world_model"]["npcs"]["npc:fence"] = {"name": "Silk", "role": "fence", "location_id": CITY}
    present = simulation.setdefault("present_npc_state", {"location_id": CITY, "present_npc_ids": []})
    present["present_npc_ids"] = sorted({*present.get("present_npc_ids", []), "npc:fence"})
    return doc


def _food_item(doc: dict) -> dict:
    from app.apps.rpg.foundation.state import access

    return next(item for item in access.inventory_state_of(doc["simulation_state"]["player_state"])["items"]
                if "food" in str(item.get("definition_id") or item.get("item_id")))


def test_a_fence_buys_contraband_at_a_low_share_of_its_worth() -> None:
    doc = _with_fence(_with_food(_in_city()))
    profile = doc["simulation_state"]["world_model"]["economy"]
    market = market_trade.market_here(doc["simulation_state"])
    profile["laws"].append({"id": "law:ban:city", "kind": "ban", "place": market, "region": "", "group": "food"})
    item = _food_item(doc)
    assert crime.fences_here(doc["simulation_state"]) == ["npc:fence"]
    sold = trade.sell(doc["simulation_state"], item.get("item_id") or item.get("id"), quantity=5)
    assert sold is not None and sold.kind == "sold" and "Silk" in sold.lines[0]
    paid = next(change for change in sold.changes if change.type == "purse_changed").delta_copper
    assert paid == F.share(5 * quotes.base(market_trade.model_of(doc["simulation_state"]), "goods:food"), F.FENCE_K)
    after, _ = reduce(doc, sold.changes)
    assert _balanced(after)


def test_honest_sellers_refuse_a_known_theft_and_a_fence_takes_it() -> None:
    doc = _with_food(_in_city())
    item = _food_item(doc)
    item["stolen_from"] = CITY
    refused = trade.sell(doc["simulation_state"], item.get("item_id") or item.get("id"), quantity=1)
    assert refused is not None and refused.refused and "theft" in refused.lines[0]
    doc = _with_fence(doc)
    fenced = trade.sell(doc["simulation_state"], item.get("item_id") or item.get("id"), quantity=1)
    assert fenced is not None and fenced.kind == "sold"
    honest = _with_fence(_with_food(_in_city()))
    asked = trade.sell(honest["simulation_state"], _food_item(honest).get("item_id") or _food_item(honest).get("id"),
                       buyer_id="npc:fence", quantity=1)
    assert asked is not None and asked.refused and "honest dealer" in asked.lines[0]


def test_a_fence_who_keeps_a_counter_buys_honest_goods_over_it() -> None:
    """The playtest: Oren Pike's shop buys weapons, and he "wants only what an honest dealer won't buy" for one."""
    doc = _with_fence(_in_city())
    simulation = doc["simulation_state"]
    simulation["world_model"].setdefault("providers", {})["npc:fence"] = {
        "provider_id": "npc:fence", "provider_name": "Silk", "location_id": CITY, "service_kinds": ["shop_goods"],
        "buys": {"item_types": ["weapon"], "price_fraction": 0.5}}
    items = simulation["player_state"]["inventory_state"].setdefault("items", [])
    items.append({"item_id": "item:gaff", "name": "Gaff", "category": "weapon", "qty": 1, "value": 40})
    sold = trade.sell(simulation, "item:gaff", buyer_id="npc:fence")
    assert sold is not None and sold.kind == "sold", sold
    items[-1]["stolen_from"] = CITY
    assert "no questions asked" in trade.sell(simulation, "item:gaff", buyer_id="npc:fence").lines[0]


# -- class and settings -----------------------------------------------------------------------------------------------

def test_a_rich_persons_favour_costs_more_coin_than_a_poor_ones() -> None:
    from app.apps.rpg.rules.dialogue.disposition import coin_amount
    from app.apps.rpg.rules.dialogue.profiles import Profile

    doc = _in_city()
    simulation = doc["simulation_state"]
    simulation["world_model"]["npcs"]["npc:x"] = {"name": "X", "location_id": CITY}
    market = market_trade.market_here(simulation)

    class _Subject:
        weight = 2

    asked = {}
    for wealth in ("poor", "common", "rich"):
        simulation["world_model"]["economy"]["settlements"][market]["class"] = wealth
        assert market_trade.class_of_person(simulation, "npc:x") == wealth
        asked[wealth] = coin_amount(simulation, _Subject(), Profile(temperament={"greed": 3}), "npc:x")
    assert asked["poor"] <= asked["common"] < asked["rich"]


def test_trade_margins_set_how_far_prices_swing() -> None:
    doc = _in_city()
    simulation = doc["simulation_state"]
    market = market_trade.market_here(simulation)
    assert "margins" not in market_trade.model_of(simulation)
    scarce = {}
    for value in ("narrow", "normal", "wide"):
        model = market_trade.model_of(_setting(doc, "trade_margins", value)["simulation_state"])
        scarce[value] = quotes.factor(model, market, "goods:food", 0)
    assert scarce == {"narrow": 2000, "normal": F.FACTOR_MAX_K, "wide": 4000}
