"""Politics' economic contract (docs/rpg/design/politics.md, section 13; build step 2): polity treasuries, the dues
tally and escrow, obligations executed in the economy's day and their results, and conservation."""
from __future__ import annotations

from copy import deepcopy

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.economy import markets
from app.apps.rpg.rules.economy import world as economy_world
from tests.unit.rpg.test_world_economy import _document, _toy

CROWN = "faction:crown"
CROWN_TREASURY = B.treasury_of(CROWN)
PURSE = 100


def _founded() -> tuple[dict, dict]:
    world, book = markets.founded(_toy(), {}, day=0, purse=PURSE)
    return world["economy"], book


def _with_dues(book: dict, share_k: int = 200) -> dict:
    """The toy town owing dues to the crown's polity treasury, as ``TreasuryRequested`` and ``DuesOpened`` leave it."""
    book = deepcopy(book)
    book["treasuries"][CROWN_TREASURY] = {"cash": 0, B.POLITY: True}
    book["treasuries"]["treasury:town"] |= {B.TAX_TODAY: 0, B.DUES: {"to": CROWN_TREASURY, "share_k": share_k}}
    book["treasuries"][B.dues_of("town")] = {"cash": 0}
    return book


def _economy_doc() -> tuple[dict, str]:
    doc = _document()
    book = doc["simulation_state"]["world_economy"]
    richest = max(sorted(book["treasuries"]), key=lambda key: book["treasuries"][key].get("cash", 0))
    town = richest.removeprefix(B.TREASURY_PREFIX)  # a settlement's treasury with coin in it
    return doc, town


# -- without politics -----------------------------------------------------------------------------------------------
def test_without_politics_the_book_keeps_no_tally_escrow_or_results() -> None:
    model, book = _founded()
    plain = economy_world.advance(model, book, 1, 14)
    assert plain == economy_world.advance(model, book, 1, 14, obligations={})
    assert B.OBLIGATIONS not in plain["ledger"]
    assert all(B.TAX_TODAY not in row for row in plain["treasuries"].values())
    assert not any(key.startswith(B.DUES_PREFIX) for key in plain["treasuries"])


# -- the dues tally and escrow --------------------------------------------------------------------------------------
def test_escrow_takes_the_share_of_net_receipts_and_owes_what_it_cannot_cover() -> None:
    model, book = _founded()
    run = economy_world._Day(model, _with_dues(book))
    treasury = run.book["treasuries"]["treasury:town"]
    treasury[B.TAX_TODAY] = 1000
    run.escrow("town", {"treasury:town": (3, 200)})  # net 800, the crown's fifth 160
    assert run.cash(B.dues_of("town")) == 160 and treasury[B.TAX_TODAY] == 0
    assert run.book["treasuries"][B.dues_of("town")][B.ACCRUED_DUES] == 160
    treasury["cash"], treasury[B.TAX_TODAY] = 50, 1000
    run.escrow("town", {})  # 200 due, 50 there: 150 owed, moved first next time
    assert run.cash(B.dues_of("town")) == 210 and treasury[B.DUES_OWED] == 150
    treasury["cash"] = 1000
    run.escrow("town", {})
    assert run.cash(B.dues_of("town")) == 360 and B.DUES_OWED not in treasury


def test_buy_tallies_the_market_tax_only_where_dues_are_owed() -> None:
    model, book = _founded()
    owed = economy_world._Day(model, _with_dues(book))
    owed.tally("town", 7)
    owed.tally("ham", 7)  # no dues there: no tally opened
    assert owed.book["treasuries"]["treasury:town"][B.TAX_TODAY] == 7
    assert B.TAX_TODAY not in owed.book["treasuries"]["treasury:ham"]


def test_dues_paid_weekly_to_the_payee_and_conserved() -> None:
    model, book = _founded()
    book = _with_dues(book, share_k=1000)
    after = economy_world.advance(model, book, 1, 7)  # the week's last day is day 6 (days 0..6)
    results = after["ledger"][B.OBLIGATIONS]
    assert results["6:dues:town"]["result"] in ("paid", "short") and results["6:dues:town"]["kind"] == "dues"
    paid = results["6:dues:town"]["paid"]
    assert paid > 0
    assert after["treasuries"][CROWN_TREASURY]["cash"] == paid
    assert after["treasuries"][B.dues_of("town")][B.ACCRUED_DUES] >= 0
    assert B.balanced(book, PURSE) and B.balanced(after, PURSE)


def test_escrow_is_out_of_reach_of_the_towns_later_payers() -> None:
    model, book = _founded()
    book = _with_dues(book)
    book["treasuries"]["treasury:town"]["cash"] -= 500
    book["treasuries"][B.dues_of("town")]["cash"] = 500  # set apart earlier in the week
    after = economy_world.advance(model, book, 1, 3)  # no dues day: draws, staff and escorts run, the escrow stays
    assert after["treasuries"][B.dues_of("town")]["cash"] >= 500


# -- obligations ----------------------------------------------------------------------------------------------------
def test_obligations_executed_in_kind_order_with_paid_short_and_refused_results() -> None:
    model, book = _founded()
    book = _with_dues(book)
    book["treasuries"][CROWN_TREASURY]["cash"] = 100
    obligations = {
        "ob:a-gift": {"kind": "transfer", "payer": CROWN_TREASURY, "payee": "households:town", "amount": 80, "day": 1},
        "ob:b-pay": {"kind": "payroll", "payer": CROWN_TREASURY, "payee": "households:town", "amount": 30, "day": 1},
        "ob:c-nobody": {"kind": "transfer", "payer": CROWN_TREASURY, "payee": "treasury:gone", "amount": 5, "day": 1},
        "ob:d-later": {"kind": "transfer", "payer": CROWN_TREASURY, "payee": "households:town", "amount": 1, "day": 9}}
    after = economy_world.advance(model, book, 1, 1, obligations=obligations)
    results = after["ledger"][B.OBLIGATIONS]
    assert results["1:ob:b-pay"] == {"day": 1, "id": "ob:b-pay", "kind": "payroll", "result": "paid", "paid": 30}
    assert results["1:ob:a-gift"]["result"] == "short" and results["1:ob:a-gift"]["paid"] == 70  # payroll first
    assert results["1:ob:c-nobody"]["result"] == "refused"
    assert "1:ob:d-later" not in results
    assert after["treasuries"][CROWN_TREASURY]["cash"] == 0


def test_standing_obligations_recur_and_results_outlive_nothing_past_the_ledger() -> None:
    model, book = _founded()
    book = _with_dues(book)
    book["treasuries"][CROWN_TREASURY]["cash"] = 100
    obligations = {"ob:wage": {"kind": "payroll", "payer": CROWN_TREASURY, "payee": "households:town", "amount": 2,
                               "day": 1, "standing": True, "every": 3, "until": 7}}
    after = economy_world.advance(model, book, 1, 10, obligations=obligations)
    assert sorted(row["day"] for row in after["ledger"][B.OBLIGATIONS].values() if row["id"] == "ob:wage") == [1, 4, 7]


def test_requisition_and_forage_take_stock_from_the_market() -> None:
    model, book = _founded()
    run = economy_world._Day(model, book)
    held = run.held("town", "goods:food")
    assert held > 3
    run.obligations = {"ob:forage": {"kind": "forage", "market": "town", "goods": {"food": 3}, "day": 1}}
    run.settle(1)
    assert run.held("town", "goods:food") == held - 3
    assert run.book["ledger"][B.OBLIGATIONS]["1:ob:forage"]["taken"] == {"food": 3}
    run.obligations = {"ob:req": {"kind": "requisition", "payer": "treasury:town", "payee": "treasury:ham",
                                  "amount": 10 ** 9, "market": "town", "goods": {"food": 10 ** 6}, "day": 2}}
    run.settle(2)
    assert run.book["ledger"][B.OBLIGATIONS]["2:ob:req"]["result"] == "short"
    assert run.held("town", "goods:food") == 0 and run.cash("treasury:town") == 0


def test_a_polity_treasury_is_never_spent_by_factions_spend() -> None:
    model, book = _founded()
    model = deepcopy(model)
    model["laws"] = [*model.get("laws", []), {"kind": "customs", "faction": CROWN, "region": "r1", "rate_k": 50}]
    model["settlements"]["town"]["faction"] = CROWN
    for polity, spent in ((True, False), (False, True)):
        start = deepcopy(book)
        start["treasuries"][CROWN_TREASURY] = {"cash": 90, **({B.POLITY: True} if polity else {})}
        run = economy_world._Day(model, start)
        run.factions_spend()
        assert (run.cash(CROWN_TREASURY) == 0) is spent


# -- the reducer's side ---------------------------------------------------------------------------------------------
def test_treasury_requested_opens_from_a_named_source_and_mints_only_at_the_world_start() -> None:
    doc, town = _economy_doc()
    opened, _ = reduce(doc, [c.TreasuryRequested(polity_id=CROWN, funded_by=B.WORLD_START, amount=40)])
    book = opened["simulation_state"]["world_economy"]
    assert book["treasuries"][CROWN_TREASURY] == {"cash": 40, B.POLITY: True}
    assert book["ledger"]["minted"]["world_start"] == 40
    with pytest.raises(ChangeRejected):
        reduce(opened, [c.TreasuryRequested(polity_id=CROWN)])  # already the polity's
    with pytest.raises(ChangeRejected):
        reduce(doc, [c.TreasuryRequested(polity_id=CROWN, funded_by="mint:quest_reward", amount=1)])
    funded, _ = reduce(doc, [c.TreasuryRequested(polity_id=CROWN, funded_by=B.treasury_of(town), amount=1)])
    assert funded["simulation_state"]["world_economy"]["treasuries"][CROWN_TREASURY]["cash"] == 1


def test_dues_opened_and_closed_with_the_hero_tax_tallied_and_escrow_paid_out() -> None:
    doc, town = _economy_doc()
    treasury, escrow = B.treasury_of(town), B.dues_of(town)
    holder = next(key for key in sorted(doc["simulation_state"]["world_economy"]["holders"]) if key.startswith("holder:"))
    doc, _ = reduce(doc, [c.TreasuryRequested(polity_id=CROWN),
                          c.DuesOpened(settlement_id=town, payee=CROWN_TREASURY, share_k=250)])
    book = doc["simulation_state"]["world_economy"]
    assert book["treasuries"][treasury][B.TAX_TODAY] == 0 and book["treasuries"][escrow] == {"cash": 0}
    doc["simulation_state"]["world_economy"]["holders"][holder]["cash"] = 50
    taxed, _ = reduce(doc, [c.MarketGoodsMoved(transfers=[{"from": holder, "to": treasury, "amount": 6,
                                                            "why": B.MARKET_TAX}])])
    assert taxed["simulation_state"]["world_economy"]["treasuries"][treasury][B.TAX_TODAY] == 6
    taxed["simulation_state"]["world_economy"]["treasuries"][escrow]["cash"] = 9
    taxed["simulation_state"]["world_economy"]["treasuries"][treasury]["cash"] -= 9
    closed, _ = reduce(taxed, [c.DuesClosed(settlement_id=town, payee=CROWN_TREASURY)])
    after = closed["simulation_state"]["world_economy"]["treasuries"]
    assert escrow not in after and B.TAX_TODAY not in after[treasury] and B.DUES not in after[treasury]
    assert after[CROWN_TREASURY]["cash"] == 9
    with pytest.raises(ChangeRejected):
        reduce(closed, [c.DuesClosed(settlement_id=town, payee=CROWN_TREASURY)])


def test_conservation_holds_across_dues_and_obligations() -> None:
    model, book = _founded()
    book = _with_dues(book, share_k=500)
    book["treasuries"][CROWN_TREASURY]["cash"] = 0
    obligations = {"ob:pay": {"kind": "payroll", "payer": CROWN_TREASURY, "payee": "households:town", "amount": 3,
                              "day": 1, "standing": True},
                   "ob:take": {"kind": "requisition", "payer": B.dues_of("town"), "payee": CROWN_TREASURY,
                               "amount": 5, "day": 10}}
    assert B.balanced(book, PURSE)
    after = economy_world.advance(model, book, 1, 30, obligations=obligations)
    assert B.balanced(after, PURSE)
    assert all(row["minted"] == 0 for row in after["ledger"]["days"])
