"""Reductions of the world's economy (docs/rpg/design/world-economy.md)."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state
from . import coin_book as _book
from .changes import (
    MarketGoodsMoved, EconomyAdvanced, TreasuryRequested, DuesOpened, DuesClosed, HolderOpened, CaravanSpared,
    CaravanRobbed, LicenceBought, WorkDone, ContractTaken, ContractSettled, EconomicEventStarted, HoldingChanged,
    LawRecorded, LoanChanged, StockTaken, TradeRemembered,
)

from .reduce_table import writes
from .reduce_writer import _book_moved, _ECONOMY, _Writer, ChangeRejected

TRADE_LEDGER_KEPT = 50


def _goods_moved(book: dict[str, Any], change: MarketGoodsMoved) -> dict[str, Any]:
    for row in change.transfers:
        payee, amount = str(row.get("to") or ""), int(row.get("amount") or 0)
        book = _book.transfer(book, str(row.get("from") or ""), payee, amount)
        tallied = _book.record(book, payee)
        if row.get("why") == _book.MARKET_TAX and _book.TAX_TODAY in tallied:  # counted toward dues (politics.md, 13)
            book = _book.with_record(book, _book.TREASURIES, payee, {
                **tallied, _book.TAX_TODAY: int(tallied.get(_book.TAX_TODAY) or 0) + amount})
    for row in change.moves:
        book = _book.move_goods(book, str(row.get("holder") or ""), str(row.get("market") or ""),
                                str(row.get("definition") or ""), int(row.get("delta") or 0))
    for holder, keeps in change.keeps.items():
        row = _book.record(book, holder)
        if _book.part_of(book, holder) != _book.HOLDERS:
            raise ChangeRejected(f"no holder {holder}")
        book = _book.with_record(book, _book.HOLDERS, holder, {**row, _book.KEEPS: dict(sorted(keeps.items()))})
    return book


def _holder_opened(book: dict[str, Any], change: HolderOpened) -> dict[str, Any]:
    if _book.part_of(book, change.holder_id):
        raise ChangeRejected(f"{change.holder_id} already has an account")
    book = _book.with_record(book, _book.HOLDERS, change.holder_id, {**change.holder, _book.CASH: 0})
    return _book.transfer(book, change.funded_by, change.holder_id, change.amount) if change.amount else book


def _treasury_requested(book: dict[str, Any], change: TreasuryRequested) -> dict[str, Any]:
    account = _book.treasury_of(change.polity_id)
    row = _book.record(book, account)
    if row.get(_book.POLITY):
        raise ChangeRejected(f"{account} is already a polity's treasury")
    if change.amount and change.funded_by != _book.WORLD_START and not _book.part_of(book, change.funded_by):
        raise ChangeRejected("a polity's treasury is funded from an account, or minted only at the world's start")
    book = _book.opened(book, _book.TREASURIES, account)
    book = _book.with_record(book, _book.TREASURIES, account, {**_book.record(book, account), _book.POLITY: True})
    return _book.transfer(book, change.funded_by, account, change.amount) if change.amount else book


def _dues_opened(book: dict[str, Any], change: DuesOpened) -> dict[str, Any]:
    treasury = _book.treasury_of(change.settlement_id)
    if _book.part_of(book, treasury) != _book.TREASURIES:
        raise ChangeRejected(f"{change.settlement_id} keeps no treasury")
    row = _book.record(book, treasury)
    book = _book.with_record(book, _book.TREASURIES, treasury, {
        **row, _book.TAX_TODAY: int(row.get(_book.TAX_TODAY) or 0),
        _book.DUES: {"share_k": change.share_k, "to": change.payee}})
    return _book.opened(book, _book.TREASURIES, _book.dues_of(change.settlement_id))


def _dues_closed(book: dict[str, Any], change: DuesClosed) -> dict[str, Any]:
    treasury, escrow = _book.treasury_of(change.settlement_id), _book.dues_of(change.settlement_id)
    row = _book.record(book, treasury)
    if _book.TAX_TODAY not in row:
        raise ChangeRejected(f"{change.settlement_id} owes no dues")
    book = _book.with_record(book, _book.TREASURIES, treasury, {
        key: value for key, value in row.items() if key not in (_book.TAX_TODAY, _book.DUES, _book.DUES_OWED)})
    if _book.part_of(book, escrow):
        if not _book.part_of(book, change.payee):
            raise ChangeRejected(f"no account {change.payee} to pay the dues to")
        book = _book.transfer(book, escrow, change.payee, _book.cash_of(book, escrow))
        book = _book.closed(book, escrow)
    return book


def _caravan_spared(book: dict[str, Any], change: CaravanSpared) -> dict[str, Any]:
    row = (book.get(_book.CARAVANS) or {}).get(change.caravan_id)
    if not isinstance(row, dict) or row.get("state") not in {"travelling", "waiting", "returning"}:
        raise ChangeRejected(f"{change.caravan_id} is not on the road")
    return _book.with_record(book, _book.CARAVANS, change.caravan_id, {**row, "loss_day": None, "wait_loss": None,
                                                                         "spared": True})


def _caravan_robbed(book: dict[str, Any], change: CaravanRobbed) -> dict[str, Any]:
    """Its purse to the robbers, its load lost, the owner's will to send another on the route down as for a loss."""
    row = (book.get(_book.CARAVANS) or {}).get(change.caravan_id)
    if not isinstance(row, dict) or row.get("state") != "travelling":
        raise ChangeRejected(f"{change.caravan_id} is not on the road")
    if not _book.part_of(book, change.to):
        raise ChangeRejected(f"{change.to} is no account")
    out = _book.transfer(book, change.caravan_id, change.to, int(row.get(_book.CASH) or 0))
    row = dict((out.get(_book.CARAVANS) or {}).get(change.caravan_id) or row)
    out = _book.with_record(out, _book.CARAVANS, change.caravan_id, {
        **row, "state": "lost", "ended": change.day, "loss_day": change.day, "wait_loss": None, "robbed": True})
    counters = copy_state(dict(out.get(_book.COUNTERS) or {}))
    losses = dict(counters.get("losses") or {})
    key = f"{row.get('owner') or ''}|{row.get('route') or ''}"
    losses[key] = [*[int(when) for when in losses.get(key) or () if change.day - int(when) < _book.LOSSES_KEPT_DAYS],
                   change.day]  # the economy forgets old ones, as caravans._lose does
    counters["losses"] = dict(sorted(losses.items()))
    ledger = copy_state(dict(out.get(_book.LEDGER) or {}))
    trips = dict(ledger.get(_book.LEDGER_TRIPS) or {})  # every caravan's fate so far: a robbed one is lost
    trips["caravan_lost"] = int(trips.get("caravan_lost") or 0) + 1
    ledger[_book.LEDGER_TRIPS] = dict(sorted(trips.items()))
    return {**out, _book.COUNTERS: counters, _book.LEDGER: ledger}


def _event_started(book: dict[str, Any], change: EconomicEventStarted) -> dict[str, Any]:
    events = dict(book.get(_book.EVENTS) or {})
    if change.event_id in events:
        raise ChangeRejected(f"{change.event_id} is already kept")
    events[change.event_id] = copy_state(change.event)
    return {**book, _book.EVENTS: dict(sorted(events.items()))}


def _licence_bought(book: dict[str, Any], change: LicenceBought) -> dict[str, Any]:
    held = [str(sid) for sid in book.get(_book.LICENCES) or () if isinstance(sid, str)]
    if change.settlement_id in held:
        raise ChangeRejected(f"the hero already holds {change.settlement_id}'s licence")
    return {**book, _book.LICENCES: sorted([*held, change.settlement_id])}


def _work_done(book: dict[str, Any], change: WorkDone) -> dict[str, Any]:
    record = book.get(_book.WORK) if isinstance(book.get(_book.WORK), dict) else {}
    hours = dict(record.get("hours") or {}) if record.get("day") == change.day else {}
    hours[change.employer_id] = int(hours.get(change.employer_id) or 0) + change.hours
    return {**book, _book.WORK: {"day": change.day, "hours": dict(sorted(hours.items()))}}


def _contract_taken(book: dict[str, Any], change: ContractTaken) -> dict[str, Any]:
    if _book.part_of(book, change.contract_id):
        raise ChangeRejected(f"{change.contract_id} is already taken")
    return _book.with_record(book, _book.CONTRACTS, change.contract_id,
                             {**change.record, _book.CASH: 0, "state": "open"})


def _contract_settled(book: dict[str, Any], change: ContractSettled) -> dict[str, Any]:
    row = (book.get(_book.CONTRACTS) or {}).get(change.contract_id)
    if not isinstance(row, dict) or row.get("state") != "open":
        raise ChangeRejected(f"{change.contract_id} is not an open contract")
    if change.outcome == "forfeit":  # the deposit to the goods' owner
        book = _book.transfer(book, change.contract_id, str(row.get("owner") or ""), int(row.get(_book.CASH) or 0))
        row = (book.get(_book.CONTRACTS) or {}).get(change.contract_id)
    return _book.with_record(book, _book.CONTRACTS, change.contract_id, {**row, "state": change.outcome})


_ENDED = {"repaid", "seized", "ended", "sold"}


def _loan_changed(book: dict[str, Any], change: LoanChanged) -> dict[str, Any]:
    loans = dict(book.get(_book.LOANS) or {})
    if str((loans.get(change.loan_id) or {}).get("state") or "") in _ENDED:
        raise ChangeRejected(f"{change.loan_id} has ended")
    loans[change.loan_id] = copy_state(change.record)
    return {**book, _book.LOANS: dict(sorted(loans.items()))}


def _holding_changed(book: dict[str, Any], change: HoldingChanged) -> dict[str, Any]:
    holdings = dict(book.get(_book.HOLDINGS) or {})
    if str((holdings.get(change.holding_id) or {}).get("state") or "") in _ENDED:
        raise ChangeRejected(f"{change.holding_id} has ended")
    holdings[change.holding_id] = copy_state(change.record)
    out = {**book, _book.HOLDINGS: dict(sorted(holdings.items()))}
    if change.profile is not None:  # a business's holder (its deals and margin)
        business = str(change.record.get("business") or "")
        row = (book.get(_book.HOLDERS) or {}).get(business)
        if not isinstance(row, dict):
            raise ChangeRejected(f"{business or 'the holding'} keeps no business")
        out = _book.with_record(out, _book.HOLDERS, business, {**row, "profile": copy_state(change.profile)})
    return out


def _owned_place(writer: _Writer, change: HoldingChanged) -> None:
    """The place a holding stands on says whose it is: the hero's while they hold it, nobody's after
    (building-and-places.md, 8.3)."""
    place = str(change.record.get("place_id") or "")
    path = ("simulation_state", "world_model", "locations", place)
    if place and isinstance(writer.get(path), dict):
        owner = "player" if change.record.get("state") == "held" else ""
        if str(writer.get((*path, "owner_id")) or "") != owner:
            writer.set((*path, "owner_id"), owner)


def _law_recorded(book: dict[str, Any], change: LawRecorded) -> dict[str, Any]:
    law = dict(book.get(_book.LAW) or {})
    law[change.scope] = copy_state(change.record)
    return {**book, _book.LAW: dict(sorted(law.items()))}


@writes(EconomyAdvanced)
def _economy_advanced(writer: _Writer, change: EconomyAdvanced) -> None:
    book = writer.get(_ECONOMY)
    if not isinstance(book, dict):
        raise ChangeRejected("this campaign keeps no world economy")
    last = book.get(_book.LAST_DAY)
    if not isinstance(last, int) or change.from_day != last + 1:
        raise ChangeRejected(f"the economy stands at day {last}: day {change.from_day} is not the next")
    out = dict(book)
    for part, rows in ((_book.HOLDERS, change.holders), (_book.HOUSEHOLDS, change.households),
                       (_book.TREASURIES, change.treasuries), (_book.CONTRACTS, change.contracts),
                       (_book.WORKS, change.works), (_book.SURPLUS, change.surplus),
                       (_book.GROWTH, change.growth)):
        if rows:
            out[part] = {**(book.get(part) if isinstance(book.get(part), dict) else {}), **copy_state(rows)}
    if change.works_dropped:
        out[_book.WORKS] = {key: row for key, row in out[_book.WORKS].items() if key not in change.works_dropped}
    if change.caravans is not None:
        out[_book.CARAVANS] = copy_state(change.caravans)
    if change.events is not None:
        out[_book.EVENTS] = copy_state(change.events)
    out[_book.COUNTERS] = copy_state(change.counters)
    out[_book.LEDGER] = copy_state(change.ledger)
    out[_book.NOTABLE] = copy_state(change.notable)
    out[_book.LAST_DAY] = change.to_day
    writer.set(_ECONOMY, out)


# The world's economy (docs/rpg/design/world-economy.md).
@writes(StockTaken)
def _stock_taken(writer: _Writer, change: StockTaken) -> None:
    writer.set(("simulation_state", "trade", "stock", change.offer_id), {"remaining": change.remaining,
                                                                        "day": change.day})


@writes(MarketGoodsMoved)
def _market_goods_moved(writer: _Writer, change: MarketGoodsMoved) -> None:
    _book_moved(writer, lambda book: _goods_moved(book, change))


@writes(HolderOpened)
def _holder_opened_kept(writer: _Writer, change: HolderOpened) -> None:
    _book_moved(writer, lambda book: _holder_opened(book, change))


@writes(TreasuryRequested)
def _treasury_requested_kept(writer: _Writer, change: TreasuryRequested) -> None:
    _book_moved(writer, lambda book: _treasury_requested(book, change))


@writes(DuesOpened)
def _dues_opened_kept(writer: _Writer, change: DuesOpened) -> None:
    _book_moved(writer, lambda book: _dues_opened(book, change))


@writes(DuesClosed)
def _dues_closed_kept(writer: _Writer, change: DuesClosed) -> None:
    _book_moved(writer, lambda book: _dues_closed(book, change))


@writes(CaravanSpared)
def _caravan_spared_kept(writer: _Writer, change: CaravanSpared) -> None:
    _book_moved(writer, lambda book: _caravan_spared(book, change))


@writes(CaravanRobbed)
def _caravan_robbed_kept(writer: _Writer, change: CaravanRobbed) -> None:
    _book_moved(writer, lambda book: _caravan_robbed(book, change))


@writes(LicenceBought)
def _licence_bought_kept(writer: _Writer, change: LicenceBought) -> None:
    _book_moved(writer, lambda book: _licence_bought(book, change))


@writes(WorkDone)
def _work_done_kept(writer: _Writer, change: WorkDone) -> None:
    _book_moved(writer, lambda book: _work_done(book, change))


@writes(ContractTaken)
def _contract_taken_kept(writer: _Writer, change: ContractTaken) -> None:
    _book_moved(writer, lambda book: _contract_taken(book, change))


@writes(ContractSettled)
def _contract_settled_kept(writer: _Writer, change: ContractSettled) -> None:
    _book_moved(writer, lambda book: _contract_settled(book, change))


@writes(EconomicEventStarted)
def _economic_event_started(writer: _Writer, change: EconomicEventStarted) -> None:
    _book_moved(writer, lambda book: _event_started(book, change))


@writes(LoanChanged)
def _loan_changed_kept(writer: _Writer, change: LoanChanged) -> None:
    _book_moved(writer, lambda book: _loan_changed(book, change))


@writes(HoldingChanged)
def _holding_changed_kept(writer: _Writer, change: HoldingChanged) -> None:
    _book_moved(writer, lambda book: _holding_changed(book, change))
    _owned_place(writer, change)


@writes(LawRecorded)
def _law_recorded_kept(writer: _Writer, change: LawRecorded) -> None:
    _book_moved(writer, lambda book: _law_recorded(book, change))


@writes(TradeRemembered)
def _trade_remembered(writer: _Writer, change: TradeRemembered) -> None:
    ledger = [dict(row) for row in writer.get(("simulation_state", "trade", "ledger")) or () if isinstance(row, dict)]
    ledger.append({"provider_id": change.provider_id, "provider_name": change.provider_name, "deal": change.deal,
                   "what": change.what, "copper": change.copper,
                   "tick": int(writer.get(("simulation_state", "tick")) or 0),
                   **({"look": dict(change.look)} if change.look else {})})
    writer.set(("simulation_state", "trade", "ledger"), ledger[-TRADE_LEDGER_KEPT:])
