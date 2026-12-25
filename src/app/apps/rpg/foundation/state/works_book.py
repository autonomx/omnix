"""The building works' part of the coin book, as the reducer keeps it (building-and-places.md, 6.3): one opened, given
to, revised or closed. Pure, over the ``world_economy`` section; what a work needs is ``rules/economy/works.py``'s."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import coin_book as _book
from .changes_places import BuildingClosed, BuildingGiven, BuildingOpened, BuildingRevised

OPEN = "open"


def _row(book: Mapping[str, Any], work_id: str) -> dict[str, Any]:
    held = book.get(_book.WORKS)
    row = held.get(work_id) if isinstance(held, Mapping) else None
    if not isinstance(row, Mapping) or row.get("state") != OPEN:
        raise _book.BookRefused(f"{work_id} is no open work")
    return dict(row)


def _more(counts: Any, added: Mapping[str, int]) -> dict[str, int]:
    out = dict(counts) if isinstance(counts, Mapping) else {}
    for key, amount in added.items():
        if amount < 0:
            raise _book.BookRefused(f"nothing is taken out of a work: {key} {amount}")
        out[key] = int(out.get(key) or 0) + amount
    return dict(sorted(out.items()))


def _with(book: Mapping[str, Any], work_id: str, row: Mapping[str, Any]) -> dict[str, Any]:
    return _book.with_record(book, _book.WORKS, work_id, row)


def opened(book: Mapping[str, Any], change: BuildingOpened) -> dict[str, Any]:
    number = int(book.get(_book.WORKS_OPENED) or 0) + 1
    if change.work_id != f"{_book.WORK_PREFIX}{change.row.get('settlement')}:{number}":
        raise _book.BookRefused(f"{change.work_id} is not the next work, {number}")
    if change.row.get("state") != OPEN or change.row.get(_book.CASH):
        raise _book.BookRefused("a work begins open and with nothing in its account")
    return {**_with(book, change.work_id, change.row), _book.WORKS_OPENED: number}


def given(book: Mapping[str, Any], change: BuildingGiven) -> dict[str, Any]:
    _row(book, change.work_id)
    if change.coin and change.by != _book.HERO:
        if not _book.part_of(book, change.by):
            raise _book.BookRefused(f"{change.by} has no account")
        book = _book.transfer(book, change.by, change.work_id, change.coin)
    row = _row(book, change.work_id)
    remembered = change.worth
    if change.by == row.get("payer"):
        row["paid"] = int(row.get("paid") or 0) + change.coin
    else:
        remembered += change.coin
    if remembered:
        row["given"] = _more(row.get("given"), {change.by: remembered})
    row["brought"], row["stock"] = _more(row.get("brought"), change.goods), _more(row.get("stock"), change.stock)
    row["done"] = int(row.get("done") or 0) + change.hours
    row["helped"] = int(row.get("helped") or 0) + change.hours
    if change.rest is not None:
        row["rest"] = change.rest
    if change.hours and change.by == _book.HERO:
        row["worked"] = True  # for as long as the row is kept: the hero knows the place (8.4)
    return _with(book, change.work_id, row)


def revised(book: Mapping[str, Any], change: BuildingRevised) -> dict[str, Any]:
    cash = _row(book, change.work_id).get(_book.CASH)
    if change.row.get("state") != OPEN:
        raise _book.BookRefused(f"{change.work_id} is ended by closing it")
    return _with(book, change.work_id, {**change.row, _book.CASH: cash})


def closed(book: Mapping[str, Any], change: BuildingClosed) -> dict[str, Any]:
    row = _row(book, change.work_id)
    if change.row.get("state") == OPEN:
        raise _book.BookRefused(f"{change.work_id} isn't ended by this")
    market, payer = str(row.get("settlement")), str(row.get("payer"))
    for sale in change.sold:
        holder = str(sale.get("holder"))
        book = _book.transfer(book, holder, change.work_id, int(sale.get("coin") or 0))
        book = _book.move_goods(book, holder, market, str(sale.get("good")), int(sale.get("units") or 0))
    cash = _book.cash_of(book, change.work_id)
    if change.back > min(cash, int(row.get("paid") or 0)):
        raise _book.BookRefused(f"{change.work_id} can't give back {change.back}")
    book = _book.transfer(book, change.work_id, _book.households_of(market), cash - change.back)
    if payer != _book.HERO:
        book = _book.transfer(book, change.work_id, payer, change.back)
    return _with(book, change.work_id, {**change.row, _book.CASH: _book.cash_of(book, change.work_id)})


__all__ = ["closed", "given", "opened", "revised"]
