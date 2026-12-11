"""The world economy, phase 2 (docs/rpg/design/world-economy.md): working markets.

Derivation, the day's loop, conservation, catch-up equality, idempotency, the upgrade, prices' floor, the hero's
trade with the markets and the provisions stall, carrying, made sellers' accounts and every coin flow's counterparty.
"""
from __future__ import annotations

import ast
import gzip
import json
from copy import deepcopy
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.economy import markets, quotes, trade
from app.apps.rpg.rules.economy import world as economy_world
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.upgrades.world_economy import upgrade_world_economy

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
RPG = Path(__file__).resolve().parents[3] / "app" / "apps" / "rpg"
VILLAGE = "location:aurelia:starfall-village"
CITY = "location:aurelia:valecourt"


def _toy() -> dict:
    """Two settlements: a town, and a hamlet with a mine in its region; a smith with a shelf."""
    return {"locations": {
        "town": {"name": "Town", "region_id": "r1", "land": {"kind": "town", "size": "town", "settlement": "town"}},
        "inn": {"name": "Inn", "region_id": "r1", "land": {"kind": "building", "settlement": "town"}},
        "ham": {"name": "Ham", "region_id": "r2", "land": {"kind": "town", "size": "hamlet", "settlement": "ham"}},
        "pit": {"name": "Pit", "region_id": "r2", "land": {"kind": "site", "site": "mine"}}},
        "providers": {"smith": {"provider_id": "smith", "provider_name": "Smith", "location_id": "town",
                                "service_kinds": ["shop_goods"]}},
        "offers": {"smith": [{"offer_id": "smith:sword", "label": "Sword", "price": {"silver": 5}, "stock": 2}]}}


def _founded(purse: int = 100) -> tuple[dict, dict]:
    return markets.founded(_toy(), {}, day=0, purse=purse)


def _document() -> dict:
    return upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))


def _in_village(doc: dict) -> dict:
    return reduce(doc, [c.LocationChanged(location_id=VILLAGE, location_name="Starfall Village")])[0]


def _purse(doc: dict) -> int:
    return copper_in(doc["simulation_state"]["player_state"]["currency"])


def _book(doc: dict) -> dict:
    return doc["simulation_state"]["world_economy"]


# -- derivation -----------------------------------------------------------------------------------------------------

def test_derivation_gives_each_settlement_its_markets_and_holders() -> None:
    world, book = _founded()
    model = world["economy"]
    town, ham = model["settlements"]["town"], model["settlements"]["ham"]
    assert (town["size"], town["class"], town["households"]) == ("town", "common", 300)
    assert (ham["size"], ham["households"]) == ("hamlet", 20)
    assert set(ham["accept"]) == {"food", "drink", "fuel", "metal", "stone"}  # a mine in its region
    assert set(town["accept"]) == {"food", "drink", "fuel", "cloth", "tools", "medicine", "luxury"}
    stall = world["providers"]["holder:town:food"]
    assert stall["stands"] is True and stall["location_id"] == "town"  # at the market place, with no one to be there
    assert world["item_definitions"]["goods:food"]["kind"] == "goods"
    assert world["item_definitions"]["goods:food"]["gear"]["kind"] == "goods"
    assert "animals:town" in world["providers"] and "animals:ham" not in world["providers"]  # none in a hamlet
    assert model["holders"]["smith"]["kind"] == "seller"
    assert model["holders"]["smith"]["working"] == 100  # its shelf: two swords at 5 silver
    assert model["holders"]["stall:town"]["owner"] == "treasury:town"


def test_the_labour_invariant_and_storage_hold_at_every_size_and_class() -> None:
    for wealth in F.CLASSES:
        world = _toy()
        world["economy"] = {"settlements": {"town": {"class": wealth}, "ham": {"class": wealth}}}
        model = markets.derive(world, {})
        for sid, place in model["settlements"].items():
            assert place["class"] == wealth
            needed = sum(row["positions"] for row in model["holders"].values() if row.get("settlement") == sid)
            assert needed <= place["households"] * F.LABOUR_CEILING_K // F.K, (sid, wealth, needed)
            for group, keys in place["accept"].items():
                assert sum(place["targets"][key] for key in keys) * F.STORAGE_TARGETS <= place["capacity"][group]


def test_the_opening_book_balances_with_the_heros_purse_as_its_base() -> None:
    _, book = _founded(purse=123)
    assert book["ledger"]["base"] == 123
    assert B.balanced(book, 123)
    assert book["holders"]["holder:town:food"]["counts"] == {"town": {"goods:food": 2100}}  # at the target


# -- the day ---------------------------------------------------------------------------------------------------------

def test_a_year_conserves_coin_exactly_and_keeps_staples_supplied() -> None:
    world, book = _founded()
    after = economy_world.advance(world["economy"], book, 1, 360)
    assert B.balanced(after, 100)
    assert all(row["before"] == row["after"] for row in after["ledger"]["days"])
    assert len(after["ledger"]["days"]) == F.LEDGER_DAYS
    assert not any(after["counters"][sid]["shortage"] for sid in after["counters"])
    assert after["last_day"] == 360


def test_n_days_at_once_equal_n_single_days() -> None:
    world, book = _founded()
    model = world["economy"]
    stepped = book
    for day in range(1, 41):
        stepped = economy_world.advance(model, stepped, day, day)
    assert economy_world.advance(model, book, 1, 40) == stepped


def test_a_market_short_of_coin_records_shortage_days_and_says_so() -> None:
    world, book = _founded()
    book = deepcopy(book)
    book["households"]["households:ham"]["cash"] = 0  # the hamlet's households have spent everything
    for holder, row in world["economy"]["holders"].items():
        if row.get("settlement") == "ham":
            book["holders"][holder]["cash"] = 0  # and no one there can pay wages
    after = economy_world.advance(world["economy"], book, 1, 3)
    assert after["counters"]["ham"]["shortage"]["food"] == 3
    assert {"day": 1, "market": "ham", "kind": "shortage", "group": "food"} in after["notable"]
    assert all(row["before"] == row["after"] for row in after["ledger"]["days"])  # the days still move, never make


def test_overflow_loses_stock_over_capacity_and_idles_the_maker() -> None:
    world, book = _founded()
    book = deepcopy(book)
    book["holders"]["maker:ham:goods:fuel"]["counts"] = {"ham": {"goods:fuel": 10_000}}
    after = economy_world.advance(world["economy"], book, 1, 1)
    stored = sum(row.get("counts", {}).get("ham", {}).get("goods:fuel", 0) for row in after["holders"].values())
    assert stored <= world["economy"]["settlements"]["ham"]["capacity"]["fuel"] + 20  # the day's making and selling
    assert after["counters"]["ham"]["over"] == ["fuel"]


def test_the_day_is_one_change_and_a_repeat_is_refused() -> None:
    doc = _document()
    simulation = doc["simulation_state"]
    made, _ = economy_world.economy_day(simulation, before=0, after=3 * 24 * 60 + 5)
    assert [change.type for change in made] == ["economy_advanced"]
    assert (made[0].from_day, made[0].to_day) == (1, 3)
    after, _ = reduce(doc, made)
    assert _book(after)["last_day"] == 3
    with pytest.raises(ChangeRejected):
        reduce(after, made)
    assert economy_world.economy_day(after["simulation_state"], before=0, after=3 * 24 * 60)[0] == []
    assert B.balanced(_book(after), _purse(after))


# -- the upgrade -----------------------------------------------------------------------------------------------------

def test_the_upgrade_is_deterministic_idempotent_and_leaves_the_purse() -> None:
    first, second = _document(), _document()
    assert first["simulation_state"]["world_economy"] == second["simulation_state"]["world_economy"]
    again = upgrade_world_economy(deepcopy(first))
    assert again == first
    assert B.balanced(_book(first), _purse(first))
    assert _book(first)["ledger"]["base"] == _purse(first)


# -- prices ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("held", [0, 1, 5, 50, 140, 300, 2_000])
@pytest.mark.parametrize("discount_k", [0, 500, 810, 1000])
def test_the_heros_lowest_ask_is_never_below_105_of_the_best_bid(held: int, discount_k: int) -> None:
    world, book = _founded()
    model, book = world["economy"], deepcopy(book)
    book["holders"]["holder:ham:food"]["counts"] = {"ham": {"goods:food": held}}
    if held:
        for quantity in (1, 3):
            asked = quotes.hero_buys(model, book, "ham", "goods:food", "holder:ham:food", min(quantity, held), discount_k)
            after = deepcopy(book)
            after["holders"]["holder:ham:food"]["counts"]["ham"]["goods:food"] = held - min(quantity, held)
            bid = quotes.hero_sells(model, after, "ham", "goods:food", min(quantity, held))
            assert asked * F.K >= bid * F.FLOOR_OVER_BID_K - F.K, (held, quantity, asked, bid)



@pytest.mark.parametrize("held", [3, 20, 140, 2_000])
def test_a_bulk_buy_sold_back_one_unit_at_a_time_never_pays(held: int) -> None:
    world, book = _founded()
    model, book = world["economy"], deepcopy(book)
    for quantity in range(1, min(held, 8) + 1):
        book["holders"]["holder:ham:food"]["counts"] = {"ham": {"goods:food": held}}
        asked = quotes.hero_buys(model, book, "ham", "goods:food", "holder:ham:food", quantity, 0)
        sold_back = 0
        for unit in range(quantity):  # each unit sold alone, the supply refilling as it goes
            book["holders"]["holder:ham:food"]["counts"]["ham"]["goods:food"] = held - quantity + unit
            sold_back += quotes.hero_sells(model, book, "ham", "goods:food", 1)
        assert asked > sold_back, (held, quantity, asked, sold_back)

def test_prices_follow_supply_within_the_curves_bounds() -> None:
    world, _ = _founded()
    model = world["economy"]
    target = model["settlements"]["ham"]["targets"]["goods:food"]
    assert quotes.factor(model, "ham", "goods:food", target) == F.K
    assert quotes.factor(model, "ham", "goods:food", 0) == F.FACTOR_MAX_K
    assert quotes.factor(model, "ham", "goods:food", target * 100) == F.FACTOR_MIN_K


# -- the hero's trade ------------------------------------------------------------------------------------------------

def test_buying_grain_takes_the_stalls_stock_and_pays_its_account() -> None:
    doc = _in_village(_document())
    simulation = doc["simulation_state"]
    holder = f"holder:{VILLAGE}:food"
    before = quotes.count_of(_book(doc), holder, VILLAGE, "goods:food")
    outcome = trade.buy(simulation, "goods:food", quantity=4)
    assert outcome is not None and outcome.kind == "bought", outcome
    purse = next(change for change in outcome.changes if change.type == "purse_changed")
    assert purse.counterparty == holder
    after, _ = reduce(doc, outcome.changes)
    assert quotes.count_of(_book(after), holder, VILLAGE, "goods:food") == before - 4
    assert B.cash_of(_book(after), holder) == B.cash_of(_book(doc), holder) - purse.delta_copper
    assert B.balanced(_book(after), _purse(after))
    sold = trade.sell(after["simulation_state"], "goods:food", quantity=4)
    assert sold is not None and sold.kind == "sold", sold
    back = next(change for change in sold.changes if change.type == "purse_changed")
    assert back.delta_copper < -purse.delta_copper  # buying and selling straight back loses the spread
    final, _ = reduce(after, sold.changes)
    assert B.balanced(_book(final), _purse(final))


def test_a_markets_stalls_stand_at_its_market_place_not_in_an_inn() -> None:
    """The production golden's turn: "buy a drink" in the starter town's tavern bought a cask of the market's."""
    doc = _document()
    inn = "location:test:inn"
    doc["simulation_state"]["world_model"]["locations"][inn] = {
        "name": "Inn", "region_id": doc["simulation_state"]["world_model"]["locations"][CITY].get("region_id"),
        "land": {"kind": "building", "settlement": CITY}}
    in_inn = reduce(doc, [c.LocationChanged(location_id=inn, location_name="Inn")])[0]
    assert not [row for row in trade.sellers_here(in_inn["simulation_state"])
                if row["provider_id"].startswith(("holder:", "animals:"))]
    at_market = reduce(doc, [c.LocationChanged(location_id=CITY, location_name="Valecourt")])[0]
    assert f"holder:{CITY}:food" in {row["provider_id"] for row in trade.sellers_here(at_market["simulation_state"])}


def test_carrying_limits_trade_goods_by_hand() -> None:
    doc = _in_village(_document())
    doc["simulation_state"]["player_state"]["currency"] = {"gold": 50}
    outcome = trade.buy(doc["simulation_state"], "goods:food", quantity=30)
    assert outcome is not None and outcome.kind == "bought"
    added = next(change for change in outcome.changes if change.type == "item_added")
    assert added.quantity == F.HAND_BULK
    after, _ = reduce(doc, outcome.changes)
    again = trade.buy(after["simulation_state"], "goods:food", quantity=1)
    assert again is not None and again.refused and "carry no more" in again.lines[0]


def test_the_provisions_stall_draws_what_it_sells_from_its_market() -> None:
    doc = _in_village(_document())
    simulation = doc["simulation_state"]
    stall = f"stall:{VILLAGE}"
    outcome = trade.buy(simulation, f"{stall}:ration", quantity=1)
    assert outcome is not None and outcome.kind == "bought", outcome
    drawn = next(change for change in outcome.changes if change.type == "market_goods_moved")
    assert drawn.moves == [{"holder": f"holder:{VILLAGE}:food", "market": VILLAGE, "definition": "goods:food",
                            "delta": -2}]
    after, _ = reduce(doc, outcome.changes)
    assert B.balanced(_book(after), _purse(after))


def test_an_empty_market_imports_for_the_stall_and_its_guarantee_covers_the_loss() -> None:
    doc = _in_village(_document())
    book = _book(doc)
    book["holders"][f"holder:{VILLAGE}:food"]["counts"] = {VILLAGE: {"goods:food": 0}}
    outcome = trade.buy(doc["simulation_state"], f"stall:{VILLAGE}:hearty_meal", quantity=1)
    assert outcome is not None and outcome.kind == "bought"
    drawn = next(change for change in outcome.changes if change.type == "market_goods_moved")
    assert any(row["to"] == "outside" for row in drawn.transfers)
    after, _ = reduce(doc, outcome.changes)
    assert B.balanced(_book(after), _purse(after))
    assert _book(after)["holders"][f"stall:{VILLAGE}"]["keeps"]["food"] == 500  # 2 bought, 1.5 drawn


def test_a_seller_buys_only_with_the_coin_it_holds() -> None:
    doc = _in_village(_document())
    world = doc["simulation_state"]["world_model"]
    shop = next(pid for pid, row in world["providers"].items()
                if "shop_goods" in row.get("service_kinds", []) and not pid.startswith(("animals:", "holder:"))
                and row.get("location_id") == VILLAGE)
    _book(doc)["holders"][shop]["cash"] = 0
    item = doc["simulation_state"]["player_state"]["inventory_state"]["items"][0]
    outcome = trade.sell(doc["simulation_state"], item["item_id"], shop)
    assert outcome is not None and outcome.refused


# -- accounts --------------------------------------------------------------------------------------------------------

def test_a_made_seller_is_funded_from_its_households() -> None:
    world, book = _founded()
    provider = {"provider_id": "pop:12345678:ana-abcdef", "provider_name": "Ana", "location_id": "town",
                "service_kinds": ["shop_goods"]}
    world = {**world, "providers": {**world["providers"], provider["provider_id"]: provider},
             "offers": {**world["offers"], provider["provider_id"]: [{"offer_id": "o", "price": {"silver": 2},
                                                                      "stock": 3}]}}
    opened = markets.open_seller(world, book, provider["provider_id"], provider)
    households = B.cash_of(book, "households:town")
    assert B.cash_of(opened, provider["provider_id"]) == min(60, households * F.SELLER_FUNDING_K // F.K)
    assert B.balanced(opened, 100)


def test_a_story_quests_reward_comes_from_its_givers_household_at_most_5_percent() -> None:
    from app.apps.rpg.rules.economy.market_trade import reward_paid

    doc = _in_village(_document())
    simulation = doc["simulation_state"]
    households = B.cash_of(_book(doc), f"households:{VILLAGE}")
    paid = reward_paid(simulation, {"story": True, "giver_id": "npc:nobody"}, 10_000)
    assert paid[0] == (f"households:{VILLAGE}", households * F.REWARD_HOUSEHOLD_K // F.K)
    assert paid[1] == ("mint:quest_reward", 10_000 - paid[0][1])
    assert reward_paid(simulation, {"giver_id": "npc:nobody"}, 50) == [("mint:quest_reward", 50)]  # authored


def test_every_purse_change_a_rule_makes_names_its_counterparty() -> None:
    missing = []
    for path in RPG.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "PurseChanged"
                    and not any(keyword.arg == "counterparty" for keyword in node.keywords)):
                missing.append(f"{path.relative_to(RPG)}:{node.lineno}")
    assert missing == []


def test_the_reducer_refuses_an_account_paying_more_than_it_holds() -> None:
    doc = _in_village(_document())
    holder = f"holder:{VILLAGE}:food"
    cash = B.cash_of(_book(doc), holder)
    with pytest.raises(ChangeRejected):
        reduce(doc, [c.PurseChanged(delta_copper=cash + 1, counterparty=holder)])
    unknown, _ = reduce(doc, [c.PurseChanged(delta_copper=3, counterparty="nobody")])
    assert _book(unknown)["ledger"]["minted"]["unaccounted"] == 3  # still counted, so the equation holds
    assert B.balanced(_book(unknown), _purse(unknown))


# -- the economy simulation (section 26) ----------------------------------------------------------------------------

def test_the_economy_simulation_keeps_every_band_on_the_fixtures_and_scenarios() -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("rpg_economy_sim", RPG.parents[3] / "scripts" / "rpg_economy_sim.py")
    sim = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(sim)
    reports = {report["name"]: report for report in sim.run_all(days=60)}
    assert {name: report["broken"] for name, report in reports.items() if report["broken"]} == {}
    assert reports["no production, little stock"]["shortage_days"] > 0  # each scenario shows its situation
    assert reports["makers without inputs"]["shortage_days"] > 0
    assert reports["fixture aurelia"]["ms_per_day"] < 20  # section 21's budget for a world of Aurelia's size
    assert reports["crime"]["paid"] > 0  # the law's coin, through arrests paid (crime-and-law.md, section 0c)
