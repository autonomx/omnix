"""The world economy, phase 7 (docs/rpg/design/world-economy.md, sections 18 and 19): credit and property.

Loans from the people here who lend, interest added each whole week exactly, the late steps told once each and a
debt seized at 28 days; loans the hero makes, repaid when due; rooms and houses rented, places bought with upkeep, a
stall the hero stocks that sells in the day's demand, and stakes in a seller that pay dividends.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules.economy import credit, market_trade, property as holdings, property_words, quotes, wares
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy import world as economy_world
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
CITY = "location:aurelia:valecourt"
DAY = 1440


def _at(location: str = CITY) -> dict:
    doc = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    return reduce(doc, [c.LocationChanged(location_id=location, location_name=location.rsplit(":", 1)[-1])])[0]


def _purse(doc: dict) -> int:
    return copper_in(doc["simulation_state"]["player_state"]["currency"])


def _balanced(doc: dict) -> bool:
    return B.balanced(doc["simulation_state"]["world_economy"], _purse(doc))


def _market(doc: dict) -> str:
    return market_trade.market_here(doc["simulation_state"])


def _with_person(doc: dict, npc_id: str, name: str, role: str, *, trust: int = 0) -> dict:
    """A person here with the hero, of ``role``."""
    simulation = doc["simulation_state"]
    world = simulation["world_model"]
    world["npcs"][npc_id] = {"name": name, "role": role, "location_id": CITY}
    present = simulation.setdefault("present_npc_state", {"location_id": CITY, "present_npc_ids": []})
    present["location_id"] = CITY
    present["present_npc_ids"] = sorted({*present.get("present_npc_ids", []), npc_id})
    if trust:
        simulation.setdefault("relationship_state", {})[npc_id] = {"trust": trust}
    return doc


def _on_day(doc: dict, day: int) -> dict:
    """The clock set to the morning of ``day`` (the economy left where it stands)."""
    environment = doc["simulation_state"].setdefault("environment", {})
    environment["absolute_minutes"] = day * DAY + 9 * 60
    return doc


def _items(doc: dict) -> list[dict]:
    from app.apps.rpg.foundation.state import access

    return list(access.inventory_state_of(doc["simulation_state"]["player_state"]).get("items") or [])


def _today(doc: dict) -> int:
    return market_trade.today(doc["simulation_state"])


def _days_pass(doc: dict, days: int) -> dict:
    """The clock moves on ``days`` and the economy's days run (as a turn's world tick does)."""
    before = doc["simulation_state"].get("environment", {}).get("absolute_minutes") or 0
    _on_day(doc, _today(doc) + days)
    after = doc["simulation_state"]["environment"]["absolute_minutes"]
    moved, _ = economy_world.economy_day(doc["simulation_state"], before=before, after=after)
    return reduce(doc, moved)[0]


def _spend_all(doc: dict) -> dict:
    """The purse given to the city's households (the book still balances)."""
    return reduce(doc, [c.PurseChanged(delta_copper=-_purse(doc), reason="spent",
                                       counterparty=B.households_of(_market(doc)))])[0]


def _given(doc: dict, amount: int) -> dict:
    """Coin from the city's households to the purse."""
    return reduce(doc, [c.PurseChanged(delta_copper=amount, reason="given", counterparty=B.households_of(_market(doc)))])[0]


def _lender(doc: dict, role: str = "moneylender", trust: int = 0) -> dict:
    return _with_person(doc, "npc:lender", "Orsolya", role, trust=trust)


# -- borrowing --------------------------------------------------------------------------------------------------------

def test_a_lender_asked_about_a_loan_knows_their_terms_and_what_is_owed() -> None:
    """The playtest: one whom the game lets lend said "I don't lend money, friend"."""
    from app.apps.rpg.rules.dialogue.plan import build_plan

    doc = _on_day(_lender(_at()), 10)
    simulation = doc["simulation_state"]
    lending = build_plan(simulation, "npc:lender", "Do you lend coin?").context()["coin_lent"]
    assert lending.startswith("they lend coin: to the hero up to ") and "at 4% a week" in lending
    doc, _ = reduce(doc, credit.act(simulation, "borrow", target_id="npc:lender", money="2 copper").changes)
    owed = build_plan(doc["simulation_state"], "npc:lender", "What do I owe you?").context()["coin_lent"]
    assert owed.startswith("the hero owes them 2 copper, due by day ")
    assert credit.dealings_told(_with_person(_at(), "npc:x", "Bram", "carter")["simulation_state"], "npc:x"
                                 ).startswith("they do not lend coin")


def test_a_moneylender_lends_at_their_rate_and_interest_is_added_each_week_exactly() -> None:
    doc = _on_day(_lender(_at()), 10)
    simulation = doc["simulation_state"]
    assert credit.lenders_here(simulation) == ["npc:lender"]
    assert credit.rate_k(simulation, "npc:lender") == 40
    most = credit.most_lent(simulation, "npc:lender")
    assert most > 0
    asked = credit.act(simulation, "borrow", target_id="npc:lender")  # never the most by default
    assert asked.refused and "How much" in asked.lines[0]
    outcome = credit.act(simulation, "borrow", target_id="npc:lender", money=f"{most} copper")
    assert not outcome.refused
    after, _ = reduce(doc, outcome.changes)
    assert _purse(after) == _purse(doc) + most and _balanced(after)
    (key, row), = credit.loans(after["simulation_state"]).items()
    assert row["owed"] == most and row["due"] == 10 + F.LOAN_DAYS and row["state"] == "open"
    owed, remainder, weeks = credit.owed_now(row, 10 + 13)  # a week and six days: one week's interest
    assert weeks == 1 and owed * F.K + remainder == most * (F.K + 40)
    owed2, remainder2, weeks2 = credit.owed_now(row, 10 + 14)
    assert weeks2 == 2 and owed2 * F.K + remainder2 == owed * (F.K + 40) + remainder
    # one loan at a time
    again = credit.act(after["simulation_state"], "borrow", target_id="npc:lender")
    assert again.refused and "already owe" in again.lines[0]


def test_trust_sets_the_terms_and_a_borrower_asks_no_more_than_the_lender_lends() -> None:
    trusted = _on_day(_lender(_at(), "temple priest", trust=F.LEND_TRUSTED), 1)["simulation_state"]
    assert credit.rate_k(trusted, "npc:lender") == 15 - F.LEND_TRUSTED_LESS_K
    wary = _on_day(_lender(_at(), "guild factor", trust=-10), 1)["simulation_state"]
    assert credit.rate_k(wary, "npc:lender") == 25 + F.LEND_DISTRUSTED_MORE_K
    hostile = _on_day(_lender(_at(), trust=F.LEND_TRUST_LEAST - 1), 1)["simulation_state"]
    assert credit.act(hostile, "borrow").refused
    too_much = credit.act(trusted, "borrow", money=f"{credit.most_lent(trusted, 'npc:lender') + 1} copper")
    assert too_much.refused and "at most" in too_much.lines[0]
    assert credit.act(_at()["simulation_state"], "borrow").refused  # no one here lends


def test_coin_given_is_theirs_to_keep_and_pays_what_they_asked_for() -> None:
    """The playtest: "I give my mother 5 credits" was read as a loan she would not take."""
    doc = _on_day(_with_person(_at(), "npc:x", "Bram", "carter"), 5)
    simulation = doc["simulation_state"]
    given = credit.act(simulation, "give", target_id="npc:x", money="20 copper")
    assert not given.refused and given.lines == ["You give Bram 2 silver."]
    after, _ = reduce(doc, given.changes)
    assert _purse(after) == _purse(doc) - 20 and _balanced(after) and not credit.loans(after["simulation_state"])
    assert [change.reason for change in given.changes if isinstance(change, c.RegardChanged)] == ["coin_given"]
    assert credit.act(simulation, "give", target_id="npc:x").refused  # how much?
    assert credit.act(simulation, "give", target_id="npc:x", money="900 gold").refused
    assert credit.act(simulation, "give", target_id="npc:nobody", money="1 copper").refused
    asked, _ = reduce(doc, [c.AskMade(ask_id="ask:1:x", npc_id="npc:x", subject="fact:x", kind="fact",
                                      about="the road", ways={"coin": 20}, made_at=5 * DAY + 600,
                                      expires_at=6 * DAY)])
    paid = credit.act(asked["simulation_state"], "give", target_id="npc:x", money="20 copper")
    assert [change.reason for change in paid.changes] == ["ask:ask:1:x"], paid


def test_a_debt_is_repaid_in_part_then_in_full() -> None:
    doc = _on_day(_lender(_at()), 5)
    doc, _ = reduce(doc, credit.act(doc["simulation_state"], "borrow", money="10 copper").changes)
    paid = credit.act(doc["simulation_state"], "repay", money="4 copper")
    doc, _ = reduce(doc, paid.changes)
    (row,) = credit.loans(doc["simulation_state"]).values()
    assert row["owed"] == 6 and row["state"] == "open" and _balanced(doc)
    doc, _ = reduce(doc, credit.act(doc["simulation_state"], "repay").changes)
    (row,) = credit.loans(doc["simulation_state"]).values()
    assert row["owed"] == 0 and row["state"] == "repaid" and _balanced(doc)
    assert credit.act(doc["simulation_state"], "repay").refused


def test_late_steps_are_told_once_each_and_at_28_days_the_debt_is_seized() -> None:
    doc = _on_day(_lender(_at()), 1)
    doc, _ = reduce(doc, credit.act(doc["simulation_state"], "borrow", money="50 copper").changes)
    doc = _spend_all(doc)
    doc = _given(doc, 3)  # three coppers left in the purse
    due = 1 + F.LOAN_DAYS
    told: list[str] = []
    for day in (due - 1, due, due, due + 7, due + 14, due + 21):
        made, said = credit.credit_turn(_on_day(doc, day)["simulation_state"])
        doc, _ = reduce(doc, made)
        told += said
    assert [line.split(":")[0].split(" ")[0] for line in told] == ["Your", "A", "A", "Collectors"]
    assert any(change.type == "regard_changed" for change in credit.credit_turn(_on_day(doc, due)["simulation_state"])[0]) is False
    made, said = credit.credit_turn(_on_day(doc, due + 28)["simulation_state"])
    doc, _ = reduce(doc, made)
    (row,) = credit.loans(doc["simulation_state"]).values()
    assert _purse(doc) == 0 and row["state"] == "defaulted" and row["owed"] > 0 and _balanced(doc)
    assert "still owed" in said[0]
    # the lender lends no more, but the debt can still be paid
    assert "will not lend" in credit.act(doc["simulation_state"], "borrow").lines[0]
    doc = _given(doc, row["owed"])
    doc, _ = reduce(doc, credit.act(doc["simulation_state"], "repay").changes)
    assert next(iter(credit.loans(doc["simulation_state"]).values()))["state"] == "repaid"


def test_the_hero_lends_to_someone_who_trusts_them_and_is_repaid_when_due() -> None:
    doc = _on_day(_with_person(_at(), "npc:friend", "Bram", "carter", trust=F.LEND_TRUSTED), 3)
    assert credit.act(doc["simulation_state"], "lend", target_id="npc:friend").refused  # how much?
    lent = credit.act(doc["simulation_state"], "lend", target_id="npc:friend", money="20 copper", days=7)
    assert not lent.refused
    doc, _ = reduce(doc, lent.changes)
    assert _balanced(doc)
    stranger = _on_day(_with_person(_at(), "npc:stranger", "Ivo", "carter"), 3)
    assert credit.act(stranger["simulation_state"], "lend", target_id="npc:stranger", money="20 copper").refused
    purse = _purse(doc)
    assert credit.credit_turn(_on_day(doc, 9)["simulation_state"]) == ([], [])  # not yet due
    made, said = credit.credit_turn(_on_day(doc, 10)["simulation_state"])  # a week: one week's interest
    doc, _ = reduce(doc, made)
    (row,) = credit.loans(doc["simulation_state"]).values()
    assert row["state"] == "repaid" and _purse(doc) == purse + 20 + 20 * F.HERO_LEND_RATE_K // F.K
    assert "repays you" in said[0] and _balanced(doc)


# -- renting ----------------------------------------------------------------------------------------------------------

def _with_an_inn(doc: dict) -> dict:
    simulation = doc["simulation_state"]
    simulation["world_model"]["providers"]["npc:innkeeper"] = {
        "provider_id": "npc:innkeeper", "provider_name": "The Lantern", "location_id": CITY, "service_kinds": ["lodging"]}
    return doc


def test_a_room_rented_is_slept_in_and_keeps_things_until_its_rent_runs_out() -> None:
    from app.apps.rpg.rules.economy.trade import purse
    from app.apps.rpg.rules.rest import rest

    doc = _on_day(_with_an_inn(_at()), 2)
    doc = _given(doc, holdings.price_of(doc["simulation_state"], "room", _market(doc), rent=True))
    outcome = holdings.act(doc["simulation_state"], "rent_room")
    assert not outcome.refused
    doc, _ = reduce(doc, outcome.changes)
    assert _balanced(doc) and holdings.home_here(doc["simulation_state"]).startswith("your room in")
    week, until = -outcome.changes[0].delta_copper, outcome.changes[1].record["paid_to"]
    for coin, weeks, said in ((week * 3, 2, "another 2 weeks"), (week * 2 + 1, 4, "as many weeks as you can afford")):
        paid = holdings.act(_given(doc, coin - purse(doc["simulation_state"]))["simulation_state"], "rent_room", quantity=weeks)
        assert paid.changes[0].delta_copper == -2 * week and paid.changes[1].record["paid_to"] == until + 2 * F.WEEK
        assert said in paid.lines[0]
    world = doc["simulation_state"]["world_model"]  # the lodger the player names is the one paid
    world["providers"]["npc:aa"] = {"provider_name": "Aa", "location_id": CITY, "service_kinds": ["lodging"]}
    world["offers"] = {**world.get("offers", {}), "npc:innkeeper": [{"offer_id": "bed:lantern"}]}
    assert holdings._lodging_here(doc["simulation_state"])[0] == "npc:aa"
    assert holdings._lodging_here(doc["simulation_state"], "bed:lantern")[0] == "npc:innkeeper"
    slept = rest(doc["simulation_state"], "sleep")
    assert not slept.refused and slept.kind == "room" and "your room in" in slept.lines[0]
    assert not any(change.type == "service_used" for change in slept.changes)
    item = _items(doc)[0]
    kept = holdings.act(doc["simulation_state"], "store", target_id=item.get("item_id") or item.get("id"))
    assert not kept.refused
    doc, _ = reduce(doc, kept.changes)
    fetched = holdings.act(doc["simulation_state"], "fetch")
    assert not fetched.refused and fetched.changes[0].type == "item_picked_up"
    made, said = holdings.property_turn(_on_day(doc, 2 + F.WEEK)["simulation_state"])
    assert made and "run out" in said[0]
    row = _items(doc)[0]
    held = reduce(doc, holdings.act(doc["simulation_state"], "store", target_id=row.get("item_id") or row.get("id")).changes)[0]
    left, said = holdings.property_turn(_on_day(held, 2 + F.WEEK)["simulation_state"])
    assert said[0].endswith(" still there for you to fetch.") and row["name"] in said[0], said
    after = reduce(held, left)[0]["simulation_state"]
    assert "ran out on day" in holdings.holdings_told(after)[0] and row["name"] in holdings.holdings_told(after)[0]
    doc, _ = reduce(doc, made)
    assert holdings.home_here(doc["simulation_state"]) == ""


# -- buying, upkeep, business -----------------------------------------------------------------------------------------

def test_a_house_bought_owes_weekly_upkeep_and_four_weeks_unpaid_the_council_takes_it() -> None:
    doc = _on_day(_at(), 1)
    price = holdings.price_of(doc["simulation_state"], "house", _market(doc))
    doc = _given(doc, price)
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "buy_house").changes)
    assert _purse(doc) < price and _balanced(doc)
    (key, row), = holdings.holdings(doc["simulation_state"]).items()
    upkeep = row["upkeep"]
    doc = _spend_all(doc)
    doc = _given(doc, upkeep)  # one week's upkeep in hand
    made, said = holdings.property_turn(_on_day(doc, 1 + F.WEEK)["simulation_state"])
    doc, _ = reduce(doc, made)
    assert _purse(doc) == 0 and not said
    made, said = holdings.property_turn(_on_day(doc, 1 + 3 * F.WEEK)["simulation_state"])
    doc, _ = reduce(doc, made)
    assert "owe" in said[0] and holdings.holdings(doc["simulation_state"])[key]["arrears"] == 2 * upkeep
    made, said = holdings.property_turn(_on_day(doc, 1 + 5 * F.WEEK)["simulation_state"])
    doc, _ = reduce(doc, made)
    assert "council takes" in said[0] and holdings.holdings(doc["simulation_state"])[key]["state"] == "seized"
    assert _balanced(doc)


def _goods_carried(doc: dict, definition: str, units: int) -> dict:
    from app.apps.rpg.rules.interactions.gear_items import make

    added = make(doc["simulation_state"], definition, quantity=units, fallback={"name": definition, "type": "goods"})
    return reduce(doc, [added])[0]


def _a_good_sold_here(doc: dict) -> str:
    model = market_trade.model_of(doc["simulation_state"])
    place = model["settlements"][_market(doc)]
    groups = sorted(group for group, per_day in place.get("demand_k", {}).items() if per_day)
    return sorted(place["accept"][groups[0]])[0]


def test_a_stall_stocked_by_the_hero_sells_in_the_days_demand_and_its_takings_are_drawn() -> None:
    doc = _on_day(_at(), 1)
    doc = _given(doc, holdings.price_of(doc["simulation_state"], "stall", _market(doc)))
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "buy_stall").changes)
    (key, row), = holdings.holdings(doc["simulation_state"]).items()
    business = row["business"]
    assert quotes.profile(market_trade.model_of(doc["simulation_state"]), market_trade.book_of(doc["simulation_state"]),
                          business)["owner"] == B.HERO
    good = _a_good_sold_here(doc)
    doc = _goods_carried(doc, good, 40)
    item = next(item for item in _items(doc) if good in (item.get("definition_id"), item.get("item_id")))
    stocked = holdings.act(doc["simulation_state"], "stock", target_id=item.get("item_id") or item.get("id"),
                           everything=True)
    assert not stocked.refused
    doc, _ = reduce(doc, stocked.changes)
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "margin", quantity=0).changes)
    doc = _days_pass(doc, 5)
    book = market_trade.book_of(doc["simulation_state"])
    assert _balanced(doc)
    sold = holdings.sold_since(doc["simulation_state"], holdings.holdings(doc["simulation_state"])[key])
    assert sold.get(good, 0) > 0, "the stall sold nothing in five days of demand"
    takings = B.cash_of(book, business)
    purse = _purse(doc)
    drawn = holdings.act(doc["simulation_state"], "draw")
    assert "sold" in drawn.lines[0]
    doc, _ = reduce(doc, drawn.changes)
    assert _purse(doc) == purse + takings and _balanced(doc)
    assert holdings.sold_since(doc["simulation_state"], holdings.holdings(doc["simulation_state"])[key]) == {}
    # sold back: the households pay its price's share, the stock goes to a seller here, the stall stops
    sold_back = holdings.act(doc["simulation_state"], "sell", target_id="stall")
    doc, _ = reduce(doc, sold_back.changes)
    profile = quotes.profile(market_trade.model_of(doc["simulation_state"]), market_trade.book_of(doc["simulation_state"]),
                             business)
    assert profile["closed"] and profile["wage"] == 0 and _balanced(doc)


def test_a_stake_in_a_seller_pays_dividends_and_is_cashed_for_at_most_what_was_put_in() -> None:
    doc = _on_day(_at(), 1)
    book = market_trade.book_of(doc["simulation_state"])
    model = market_trade.model_of(doc["simulation_state"])
    seller = next(holder for holder in sorted(book[B.HOLDERS])
                  if quotes.profile(model, book, holder).get("settlement") == _market(doc)
                  and quotes.profile(model, book, holder).get("kind") == "retail")
    doc = _given(doc, 200)
    staked = holdings.act(doc["simulation_state"], "stake", target_id=seller, money="200 copper")
    assert not staked.refused, staked.lines
    doc, _ = reduce(doc, staked.changes)
    assert _balanced(doc)
    doc = _days_pass(doc, 20)
    assert _balanced(doc)
    (key, row), = holdings.holdings(doc["simulation_state"]).items()
    dividends, principal = holdings.stake_value(doc["simulation_state"], row)
    assert principal <= 200 and dividends >= 0
    purse = _purse(doc)
    cashed = holdings.act(doc["simulation_state"], "cash_stake")
    doc, _ = reduce(doc, cashed.changes)
    assert _purse(doc) - purse <= dividends + principal and _balanced(doc)
    assert holdings.holdings(doc["simulation_state"])[key]["state"] == "sold"
    assert market_trade.book_of(doc["simulation_state"])[B.CONTRACTS][row["contract"]]["state"] == "delivered"



# -- review fixes -----------------------------------------------------------------------------------------------------

def test_a_stake_in_a_stall_nobody_by_name_keeps_is_read_from_the_line() -> None:
    simulation = _at()["simulation_state"]
    world = simulation["world_model"]
    here = simulation["player_state"]["location_id"]
    world.setdefault("providers", {})["holder:here:tools"] = {"provider_name": "Tool stall", "location_id": here, "stands": True}
    said = property_words.stake_said(simulation, "I put 200 copper into the Tool stall's trade, for a stake in it.")
    assert said == ("stake", "holder:here:tools", "200 copper")
    assert property_words.stake_said(simulation, "I cash in my stake in the Tool stall.")[:2] == ("cash_stake", "holder:here:tools")
    for text in ("How is my stake in the Tool stall doing?", "I put the hammer into the Tool stall.", "I invest in Mara."):
        assert property_words.stake_said(simulation, text) == ("", "", ""), text
    assert property_words.asked_of_mine("How is my stake in the Tool stall doing?")


def test_the_hero_lends_a_person_at_most_some_days_of_wage() -> None:
    doc = _on_day(_with_person(_at(), "npc:friend", "Bram", "carter", trust=F.LEND_TRUSTED), 3)
    simulation = doc["simulation_state"]
    most = holdings.day_wage(simulation, _market(doc)) * F.LEND_PERSON_DAYS
    doc = _given(doc, most * 2)
    too_much = credit.act(doc["simulation_state"], "lend", target_id="npc:friend", money=f"{most + 1} copper")
    assert too_much.refused and "at most" in too_much.lines[0]
    assert not credit.act(doc["simulation_state"], "lend", target_id="npc:friend", money=f"{most} copper").refused


def test_a_place_sold_and_bought_again_the_same_day_is_a_new_holding() -> None:
    doc = _on_day(_at(), 1)
    price = holdings.price_of(doc["simulation_state"], "house", _market(doc))
    doc = _given(doc, 2 * price)
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "buy_house").changes)
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "sell", target_id="house").changes)
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "buy_house").changes)
    rows = holdings.holdings(doc["simulation_state"])
    assert sorted(row["state"] for row in rows.values()) == ["held", "sold"] and _balanced(doc)


def test_things_left_in_a_room_are_fetched_after_its_rent_runs_out() -> None:
    doc = _on_day(_with_an_inn(_at()), 2)
    doc = _given(doc, holdings.price_of(doc["simulation_state"], "room", _market(doc), rent=True))
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "rent_room").changes)
    item = _items(doc)[0]
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "store", target_id=item.get("item_id") or item.get("id"))
                    .changes)
    made, _ = holdings.property_turn(_on_day(doc, 2 + F.WEEK)["simulation_state"])
    doc, _ = reduce(doc, made)
    assert holdings.keeps_here(doc["simulation_state"]) == ""
    fetched = holdings.act(doc["simulation_state"], "fetch")
    assert not fetched.refused and fetched.changes[0].type == "item_picked_up"
    assert holdings.act(doc["simulation_state"], "store", target_id=item.get("item_id") or item.get("id")).refused


def test_a_sellers_worth_counts_its_stock_at_the_reference_price() -> None:
    doc = _on_day(_at(), 1)
    simulation = doc["simulation_state"]
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    seller = next(holder for holder in sorted(book[B.HOLDERS])
                  if quotes.profile(model, book, holder).get("settlement") == _market(doc)
                  and quotes.profile(model, book, holder).get("kind") == "retail")
    counts = book[B.HOLDERS][seller].get("counts", {}).get(_market(doc), {})
    accepted = {good for goods in model["settlements"][_market(doc)]["accept"].values() for good in goods}
    stock = sum(count * quotes.reference(model, _market(doc), good, quotes.held(model, book, _market(doc), good)) // F.K
                for good, count in sorted(counts.items()) if count > 0 and good in accepted)
    assert holdings.worth_of(simulation, seller) == B.cash_of(book, seller) + stock


def test_a_stall_sold_gives_back_the_stock_no_one_here_can_pay_for() -> None:
    doc = _on_day(_at(), 1)
    doc = _given(doc, holdings.price_of(doc["simulation_state"], "stall", _market(doc)))
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "buy_stall").changes)
    good = _a_good_sold_here(doc)
    doc = _goods_carried(doc, good, 30)
    item = next(item for item in _items(doc) if good in (item.get("definition_id"), item.get("item_id")))
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "stock", target_id=item.get("item_id") or item.get("id"),
                                      everything=True).changes)
    model = market_trade.model_of(doc["simulation_state"])
    book = doc["simulation_state"]["world_economy"]
    for holder in quotes.retail_holders(model, _market(doc), good):  # every buyer here penniless (a test's shortcut)
        book[B.HOLDERS][holder]["cash"] = 0
    sold = holdings.act(doc["simulation_state"], "sell", target_id="stall")
    assert not any(change.type == "purse_changed" and change.reason == "a stall's stock sold" for change in sold.changes)
    back = [change for change in sold.changes if change.type == "item_added"]
    assert back and sum(change.quantity for change in back) == 30
    assert back[0].category == "goods" and back[0].name != good  # a trade good by its name, not its key



def test_cashing_a_stake_named_elsewhere_cashes_that_one_or_none() -> None:
    doc = _on_day(_at(), 1)
    book = market_trade.book_of(doc["simulation_state"])
    model = market_trade.model_of(doc["simulation_state"])
    seller = next(holder for holder in sorted(book[B.HOLDERS])
                  if quotes.profile(model, book, holder).get("settlement") == _market(doc)
                  and quotes.profile(model, book, holder).get("kind") == "retail")
    doc = _given(doc, 200)
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "stake", target_id=seller, money="200 copper").changes)
    refused = holdings.act(doc["simulation_state"], "cash_stake", target_id="npc:nobody")
    assert refused.refused and "no stake in that seller" in refused.lines[0]
    cashed = holdings.act(doc["simulation_state"], "cash_stake", target_id=seller)
    assert not cashed.refused


def test_the_loan_that_moved_longest_ago_goes_first() -> None:
    doc = _on_day(_at(), 40)
    market = _market(doc)
    simulation = doc["simulation_state"]
    holder = next(h for h in sorted(simulation["world_economy"][B.HOLDERS])
                  if B.cash_of(simulation["world_economy"], h) > 50)
    lent = {"lender": B.HERO, "lender_id": "", "borrower_id": "", "principal": 10_000, "owed": 10_000,
            "remainder_k": 0, "rate_k": 0, "start": 1, "due": 30, "weeks": 0, "state": "open", "told": "",
            "market": market}
    doc, _ = reduce(doc, [c.LoanChanged(loan_id="loan:a", record={**lent, "borrower": B.households_of(market)}),
                          c.LoanChanged(loan_id="loan:b", record={**lent, "borrower": holder})])
    made, _ = credit.credit_turn(doc["simulation_state"])
    assert {ch.counterparty for ch in made if ch.type == "purse_changed"} == {B.households_of(market)}
    doc, _ = reduce(doc, made)
    assert credit.loans(doc["simulation_state"])["loan:a"]["moved_at"] > 0
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=-min(_purse(doc), 5), reason="spent",
                                         counterparty=B.households_of(market))])  # the households have coin again
    made, _ = credit.credit_turn(doc["simulation_state"])
    assert {ch.counterparty for ch in made if ch.type == "purse_changed"} == {holder}


def _stocked_stall(doc: dict) -> tuple[dict, str, str]:
    doc = _given(doc, holdings.price_of(doc["simulation_state"], "stall", _market(doc)))
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "buy_stall").changes)
    (key, row), = holdings.holdings(doc["simulation_state"]).items()
    good = _a_good_sold_here(doc)
    doc = _goods_carried(doc, good, 40)
    item = next(item for item in _items(doc) if good in (item.get("definition_id"), item.get("item_id")))
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "stock", target_id=item.get("item_id") or item.get("id"),
                                      everything=True).changes)
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "margin", quantity=0).changes)
    return doc, row["business"], good


def test_a_stall_drawn_every_day_still_pays_its_hand_and_upkeep(monkeypatch) -> None:
    doc, business, _ = _stocked_stall(_on_day(_at(), 1))
    paid: list[tuple[str, str, int]] = []
    original = economy_world._Day.pay

    def pay(self, payer: str, payee: str, amount: int) -> None:
        paid.append((payer, payee, amount))
        original(self, payer, payee, amount)

    monkeypatch.setattr(economy_world._Day, "pay", pay)
    payees = (B.treasury_of(_market(doc)), B.households_of(_market(doc)))
    drawn = holdings.act(doc["simulation_state"], "draw")
    if not drawn.refused:
        doc, _ = reduce(doc, drawn.changes)
    assert B.cash_of(market_trade.book_of(doc["simulation_state"]), business) == 0  # the day opens with no coin
    doc = _days_pass(doc, 1)
    assert sum(amount for payer, payee, amount in paid if payer == business and payee in payees) > 0  # from takings
    # sold out and drawn, its upkeep is carried, then settled from the takings when it is sold
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "draw").changes)
    doc = _days_pass(doc, 2)
    record = market_trade.book_of(doc["simulation_state"])[B.HOLDERS][business]
    assert record.get("upkeep_owed", 0) > 0
    assert _balanced(doc)


def test_the_heros_prices_count_their_stalls_stock_as_the_worlds_do() -> None:
    doc = _on_day(_at(), 1)
    good = _a_good_sold_here(doc)
    simulation = doc["simulation_state"]
    before = quotes.held(market_trade.model_of(simulation), market_trade.book_of(simulation), _market(doc), good)
    doc, business, good = _stocked_stall(doc)
    simulation = doc["simulation_state"]
    assert business in quotes.sellers(market_trade.model_of(simulation), market_trade.book_of(simulation),
                                      _market(doc), good)
    assert quotes.held(market_trade.model_of(simulation), market_trade.book_of(simulation), _market(doc), good) \
        == before + 40


def test_a_sellers_worth_leaves_out_what_it_owes_the_hero() -> None:
    doc = _on_day(_at(), 1)
    simulation = doc["simulation_state"]
    book, model = market_trade.book_of(simulation), market_trade.model_of(simulation)
    seller = next(holder for holder in sorted(book[B.HOLDERS])
                  if quotes.profile(model, book, holder).get("settlement") == _market(doc)
                  and quotes.profile(model, book, holder).get("kind") == "retail")
    worth = holdings.worth_of(simulation, seller)
    loan = {"lender": B.HERO, "lender_id": "", "borrower": seller, "borrower_id": "", "principal": 100, "owed": 100,
            "remainder_k": 0, "rate_k": 25, "start": 1, "due": 29, "weeks": 0, "state": "open", "told": "",
            "market": _market(doc)}
    doc, _ = reduce(doc, [c.LoanChanged(loan_id="loan:x", record=loan)])
    assert holdings.worth_of(doc["simulation_state"], seller) == worth - 100

def test_an_amount_not_read_asks_and_two_lenders_ask_whom() -> None:
    doc = _on_day(_lender(_at()), 2)
    unread = credit.act(doc["simulation_state"], "borrow", target_id="npc:lender", money="some coins")
    assert unread.refused and "How much" in unread.lines[0] and not unread.changes
    # never more than was asked: part of a debt is not the whole of it
    for whole in ("in full", "everything I owe him", "the full amount", "all I owe", "my debt", "the rest"):
        assert not credit.act(doc["simulation_state"], "repay", money=whole).lines[0].startswith("How much"), whole
    for unread in ("half of what I owe", "part of the debt", "20", "twenty", "20 coins", "the interest",
                   "this week's payment"):
        assert credit.act(doc["simulation_state"], "repay", money=unread).lines[0].startswith("How much"), unread
    loan = {"lender_id": "", "borrower": B.HERO, "borrower_id": "", "principal": 10, "owed": 10, "remainder_k": 0,
            "rate_k": 0, "start": 1, "due": 29, "weeks": 0, "state": "open", "told": "", "market": _market(doc)}
    households = B.households_of(_market(doc))
    doc = _given(doc, 50)
    doc, _ = reduce(doc, [c.LoanChanged(loan_id="loan:a", record={**loan, "lender": households, "lender_id": "npc:lender"}),
                          c.LoanChanged(loan_id="loan:b", record={**loan, "lender": households, "lender_id": "npc:other"})])
    here = credit.act(doc["simulation_state"], "repay", money="in full")  # the lender here, the whole debt
    assert not here.refused and {ch.loan_id for ch in here.changes if ch.type == "loan_changed"} == {"loan:a"}
    assert next(ch for ch in here.changes if ch.type == "loan_changed").record["state"] == "repaid"
    half = credit.act(doc["simulation_state"], "repay", target_id="npc:lender", money="half of what I owe")
    assert half.refused and "How much" in half.lines[0]
    doc = _with_person(doc, "npc:other", "Bertil", "moneylender")
    asked = credit.act(doc["simulation_state"], "repay")  # both here: whom?
    assert asked.refused and asked.lines[0].startswith("Repay whom")
    assert not credit.act(doc["simulation_state"], "repay", target_id="npc:lender").refused
    doc["simulation_state"]["present_npc_state"]["present_npc_ids"] = []  # neither here: the debt due soonest
    for npc in ("npc:lender", "npc:other"):
        doc["simulation_state"]["world_model"]["npcs"][npc]["location_id"] = "location:aurelia:elsewhere"
    assert credit.lenders_here(doc["simulation_state"]) == []
    doc, _ = reduce(doc, [c.LoanChanged(loan_id="loan:b", record={**loan, "lender": households, "lender_id": "npc:other",
                                                                  "due": 20})])
    away = credit.act(doc["simulation_state"], "repay")
    assert not away.refused and {ch.loan_id for ch in away.changes if ch.type == "loan_changed"} == {"loan:b"}


def test_selling_with_a_house_and_a_stall_asks_which_and_sell_stall_sells_the_stall() -> None:
    doc = _on_day(_at(), 1)
    simulation = doc["simulation_state"]
    doc = _given(doc, holdings.price_of(simulation, "house", _market(doc))
                 + holdings.price_of(simulation, "stall", _market(doc)))
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "buy_house").changes)
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "buy_stall").changes)
    asked = holdings.act(doc["simulation_state"], "sell")
    assert asked.refused and asked.lines[0].startswith("Which") and not asked.changes
    assert holdings.act(doc["simulation_state"], "sell", target_id="workshop").refused  # none held: not another
    sold = holdings.act(doc["simulation_state"], "sell_stall", target_id="npc:lender")  # "sell my stall to Orsolya"
    assert not sold.refused
    doc, _ = reduce(doc, sold.changes)
    states = {row["kind"]: row["state"] for row in holdings.holdings(doc["simulation_state"]).values()}
    assert states == {"house": "held", "stall": "sold"} and _balanced(doc)


def _owing_stall(doc: dict, wage: int, upkeep: int) -> tuple[dict, str, str]:
    """A stall bought here whose hand and upkeep are owed (a test's shortcut: set on its book record)."""
    doc = _given(doc, holdings.price_of(doc["simulation_state"], "stall", _market(doc)))
    doc, _ = reduce(doc, holdings.act(doc["simulation_state"], "buy_stall").changes)
    (key, row), = holdings.holdings(doc["simulation_state"]).items()
    record = doc["simulation_state"]["world_economy"][B.HOLDERS][row["business"]]
    record["wage_owed"], record["upkeep_owed"] = wage, upkeep
    return doc, key, row["business"]


def test_the_owner_covers_what_a_stall_owes_and_four_weeks_uncovered_the_council_takes_it() -> None:
    doc, key, business = _owing_stall(_on_day(_at(), 1), 3, 4)
    doc = _given(_spend_all(doc), 5)
    made, said = holdings.property_turn(doc["simulation_state"])
    covered = [change for change in made if change.type == "purse_changed"]
    assert [(change.delta_copper, change.counterparty) for change in covered] == [(-5, business)]
    assert "for its hand and upkeep" in said[0] and not any(change.type == "holding_changed" for change in made)
    doc, _ = reduce(doc, made)
    assert _balanced(doc)
    upkeep_day = quotes.profile(market_trade.model_of(doc["simulation_state"]),
                                market_trade.book_of(doc["simulation_state"]), business)["upkeep_day"]
    threshold = F.ARREARS_WEEKS * F.WEEK * max(1, upkeep_day)
    # a hand's wage owed, however much, loses nothing: only upkeep four weeks unpaid does
    doc, key, business = _owing_stall(_on_day(_at(), 1), 10 * threshold, threshold - 1)
    made, said = holdings.property_turn(_spend_all(doc)["simulation_state"])
    assert not any(change.type == "holding_changed" for change in made)
    doc, key, business = _owing_stall(_on_day(_at(), 1), 2, threshold + 1)
    doc = _given(_spend_all(doc), 3)
    doc = reduce(doc, [c.PurseChanged(delta_copper=-3, reason="spent", counterparty=business)])[0]  # 3 in its till
    made, said = holdings.property_turn(doc["simulation_state"])
    assert not any(change.type == "purse_changed" for change in made)  # nothing put into a stall being taken
    transfers = [t for change in made if change.type == "market_goods_moved" for t in change.transfers]
    assert [(t["to"], t["amount"]) for t in transfers] == [(B.households_of(_market(doc)), 2),
                                                          (B.treasury_of(_market(doc)), 1)]
    doc, _ = reduce(doc, made)
    assert "council takes" in said[-1] and holdings.holdings(doc["simulation_state"])[key]["state"] == "seized"
    profile = quotes.profile(market_trade.model_of(doc["simulation_state"]), market_trade.book_of(doc["simulation_state"]),
                             business)
    assert profile["owner"] == B.treasury_of(_market(doc)) and profile["closed"] and _balanced(doc)


def test_a_stall_sold_settles_what_it_owes_from_its_takings_then_the_purse() -> None:
    doc, key, business = _owing_stall(_on_day(_at(), 1), 6, 9)
    book = doc["simulation_state"]["world_economy"]
    doc = reduce(doc, [c.PurseChanged(delta_copper=-10, reason="spent", counterparty=business)])[0]  # 10 in takings
    sold = holdings.act(doc["simulation_state"], "sell_stall")
    transfers = [t for change in sold.changes if change.type == "market_goods_moved" for t in change.transfers]
    assert [(t["to"], t["amount"]) for t in transfers] == [(B.households_of(_market(doc)), 6),
                                                          (B.treasury_of(_market(doc)), 4)]
    from_purse = [change for change in sold.changes if change.type == "purse_changed" and "owed" in change.reason]
    assert [change.delta_copper for change in from_purse] == [-5] and "you pay the" in sold.lines[0]
    doc, _ = reduce(doc, sold.changes)
    assert _balanced(doc) and book is not None


def test_a_stall_sold_prices_its_stock_as_if_it_were_not_already_in_the_market() -> None:
    import copy

    doc, business, good = _stocked_stall(_on_day(_at(), 1))
    simulation = doc["simulation_state"]
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    without = copy.deepcopy(book)
    without[B.HOLDERS][business][B.COUNTS][_market(doc)][good] = 0
    sold = holdings.act(simulation, "sell_stall")
    taken = [t for change in sold.changes if change.type == "market_goods_moved" for t in change.moves
             if t["holder"] != business and t["definition"] == good]
    paid = [change.delta_copper for change in sold.changes
            if change.type == "purse_changed" and change.reason == "a stall's stock sold"]
    assert taken and paid == [quotes.hero_sells(model, without, _market(doc), good, taken[0]["delta"])]


def test_a_week_in_a_room_stands_between_its_keepers_nights_and_a_houses_month() -> None:
    """The Hollowmere playtest: an innkeeper who asked 5 silver a night let a room for a week at 2 silver, 7 copper; once
    that was mended, for as much as a house for a month (Q-1139)."""
    doc = _with_an_inn(_at())
    simulation, market = doc["simulation_state"], _market(doc)
    by_wage = holdings.price_of(simulation, "room", market, rent=True)
    assert holdings.room_rent(simulation, market, "npc:innkeeper") == by_wage
    wage, house = holdings.day_wage(simulation, market), holdings.price_of(simulation, "house", market, rent=True)
    inn = {"provider_id": "npc:innkeeper", **simulation["world_model"]["providers"]["npc:innkeeper"]}

    def week(night: int) -> tuple[int, int]:
        offer = {"offer_id": "bed:lantern", "label": "A night's lodging", "service_kind": "lodging", "price": {"copper": night}}
        simulation["world_model"]["offers"] = {**simulation["world_model"].get("offers", {}), "npc:innkeeper": [offer]}
        return holdings.room_rent(simulation, market, "npc:innkeeper"), wares.price_of(simulation, inn, offer)[0]

    rent, night = week(wage + wage // 4)  # three nights, while they are no more than a quarter of a house's month
    assert rent == F.ROOM_NIGHTS * night > by_wage
    rent, night = week(3 * wage)  # then that quarter: a week never overtakes the house
    assert night < rent == house // F.HOUSE_ROOMS < F.ROOM_NIGHTS * night
    rent, night = week(10 * wage)  # and where one night alone costs more, that night
    assert rent == night > house // F.HOUSE_ROOMS
    assert holdings.week_let_by(simulation, "npc:innkeeper").startswith("a room for ")
    assert holdings.week_let_by(simulation, "npc:nobody") == ""


def test_a_districts_market_is_named_for_the_district_and_a_towns_for_the_town(monkeypatch) -> None:
    """The playtest: a room rented at the Undertone was "your room in the Old Cistern"."""
    from app.apps.rpg.rules.economy import property as holdings
    from app.apps.rpg.rules.economy.market_trade import market_name

    simulation = {"world_model": {"economy": {"settlements": {
        "region:sump": {"anchor": "loc:cistern"}, "loc:town": {"anchor": "loc:town"}}},
        "locations": {"loc:cistern": {"name": "the Old Cistern", "region_id": "region:sump", "region_name": "The Sump"},
                      "loc:town": {"name": "Valecourt", "region_id": "region:vale", "region_name": "The Vale"}}}}
    assert market_name(simulation, "region:sump") == "the Sump"
    assert market_name(simulation, "loc:town") == "Valecourt"
    # Told at a sentence's start, the name keeps its capitals ("Your room in the sump levels").
    monkeypatch.setattr(holdings, "holdings", lambda _sim: {"h:1": {
        "state": holdings.HELD, "kind": holdings.ROOM, "tenure": holdings.RENT, "settlement": "loc:town", "paid_to": 7}})
    assert holdings.holdings_told(simulation) == ["Your room in Valecourt, rented until day 8."]


# -- the pipeline -----------------------------------------------------------------------------------------------------

def test_lend_and_own_readings_plan_their_mechanics_or_ask_which() -> None:
    from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
    from app.apps.rpg.session.turn import TurnRequest, plan_action, run_planned_turn
    from app.apps.rpg.session.turn.resolution import resolve_turn

    assert plan_action(IntentCandidate(family="lend", confidence=1.0)).mechanic == "clarify"
    assert plan_action(IntentCandidate(family="own", confidence=1.0)).mechanic == "clarify"
    # Aimed at nothing (the playtest: "I'd like to buy a stall here." was a server error).
    for family, slots in (("own", ReadingSlots(holding="buy_stall")), ("lend", ReadingSlots(finance="borrow"))):
        planned = plan_action(IntentCandidate(family=family, confidence=1.0, slots=slots))
        assert planned.mechanic == family and planned.target_id == ""
    for family in ("steal", "law", "politics", "word", "rite", "undertaking", "broker", "give", "order", "ability", "party"):
        plan_action(IntentCandidate(family=family, confidence=1.0))  # asks, or plans; never fails
    doc = _on_day(_lender(_at()), 2)
    reading = IntentCandidate(family="lend", confidence=1.0, target_id="npc:lender",
                              slots=ReadingSlots(finance="borrow", money="10 copper"))
    planned = plan_action(reading)
    assert planned.mechanic == "lend"
    resolved = resolve_turn(planned, doc, "I borrow ten copper from Orsolya")
    assert resolved is not None and not resolved.refused
    result = run_planned_turn(doc, request=TurnRequest(kind="player_text", session_id="s:lend", text="I borrow"),
                              planned=planned, reading=reading, resolution=resolved)
    after = result["session"]
    assert _purse(after) == _purse(doc) + 10 and _balanced(after)
    assert any("owe" in line for line in credit.debts_told(after["simulation_state"]))


def test_lending_to_someone_elsewhere_says_where_they_are() -> None:
    """"I lend Nell 5 credits", with Nell across the city, was asked "Lend to whom? Name someone here."."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
    from app.apps.rpg.session.turn import plan_action
    from app.apps.rpg.session.turn.resolution import resolve_turn

    doc = _with_person(_at(), "npc:friend", "Bram", "carter", trust=F.LEND_TRUSTED)
    doc["simulation_state"]["present_npc_state"] = {"present_npc_ids": []}
    planned = plan_action(IntentCandidate(family="lend", confidence=1.0, target_id="npc:friend",
                                          slots=ReadingSlots(finance="lend", money="20 copper")))
    resolved = resolve_turn(planned, doc, "I lend Bram 20 copper")
    assert resolved.refused and resolved.lines[0].startswith("Bram is not here")


def test_what_a_place_would_cost_is_told_and_what_one_owned_costs():
    from app.apps.rpg.rules.player.requests import status

    doc = _at()
    simulation, market = doc["simulation_state"], _market(doc)
    said = " ".join(holdings.for_sale_here(simulation))
    for kind in ("a stall", "a house", "a workshop"):
        assert kind in said
    assert "you own one" not in said
    doc = reduce(doc, [c.PurseChanged(delta_copper=60_000, reason="test", counterparty=B.households_of(market))])[0]
    doc = reduce(doc, holdings.act(doc["simulation_state"], "buy_stall").changes)[0]
    simulation = doc["simulation_state"]
    assert "a stall to stock" in (said := " ".join(holdings.for_sale_here(simulation))) and "you own one" in said
    told = " ".join(holdings.holdings_told(simulation))
    assert "upkeep" in told and "stocked with nothing" in told and "in its till" in told
    key, row = next((key, row) for key, row in holdings.holdings(simulation).items() if row["kind"] == "stall")
    goods = next(iter(simulation["world_model"]["economy"]["goods"]))
    simulation["world_economy"]["holders"][row["business"]]["counts"] = {market: {goods: 4}}
    assert "stocked with 4 " in " ".join(holdings.holdings_told(simulation)), key
    assert any("To buy in" in line for line in status(simulation, ("property",)).lines)


def test_only_a_question_of_a_place_s_price_is_one():
    for text in ("What property could I buy here?", "How much would a workshop or a house cost me here?",
                 "Is there a stall for sale?", "What does it cost to rent a house here?"):
        assert property_words.asked_of(text), text
    for text in ("I buy a stall here.", "Whose house is that?", "How much is the stim patch?", "I sell my house."):
        assert not property_words.asked_of(text), text
    for text, deal in (("I buy a house here on Lantern Street.", "buy_house"), ("I want to buy a stall.", "buy_stall"),
                       ("I sell my workshop.", "sell_workshop"), ("I rent a house for a month.", "rent_house"),
                       ("I buy a house plant.", ""), ("I rent a stall here.", ""), ("Can I buy a house?", ""),
                       ("I sell my cloth at the stall.", "")):
        assert property_words.deal_said(text) == deal, text
    assert property_words.asked_of_mine("How is my stall doing?") and property_words.asked_of_mine("What has our stall sold?")
    assert property_words.asked_of_mine("How long is my room rented for, and what is stored there?")
    assert not property_words.asked_of_mine("How is my mother?") and not property_words.asked_of_mine("I stock my stall.")
