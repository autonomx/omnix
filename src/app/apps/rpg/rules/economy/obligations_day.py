"""What politics asks of the economy's day (docs/rpg/design/politics.md, section 13): the dues set apart and paid, and
the obligations carried out, each result in the ledger. The part of ``world._Day`` that does it, on the day's own
accounts.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.rules.economy.day_parts import DayPart

# Politics' obligations the economy executes, in the order it runs them (politics.md, section 13).
OBLIGATION_KINDS = ("payroll", "transfer", "purchase", "requisition", "forage")


class Obligations(DayPart):
    """Mixed into the economy's day, which has the accounts, ``pay`` and ``cash``."""

    def escrow(self, market: str, staffed: Mapping[str, tuple[int, int]]) -> None:
        """The sovereign's share of the day's net tax receipts (the tally less the day's wages of the watch and clerks)
        set apart in the settlement's dues escrow, where no later payer reaches it; what the treasury can't cover is
        owed and moved first next time. Nothing where no dues are owed."""
        treasury = _book.treasury_of(market)
        row = self._row(treasury)
        if _book.TAX_TODAY not in row:
            return
        net = max(0, _int(row.get(_book.TAX_TODAY)) - staffed.get(treasury, (0, 0))[1])
        row[_book.TAX_TODAY] = 0
        account = _book.dues_of(market)
        escrow = self._row(account)
        if not escrow and not _book.part_of(self.book, account):
            return
        due = net * _int(_d(row.get(_book.DUES)).get("share_k")) // F.K + _int(row.get(_book.DUES_OWED))
        moved = min(due, self.cash(treasury))
        self.pay(treasury, account, moved)
        escrow[_book.ACCRUED_DUES] = _int(escrow.get(_book.ACCRUED_DUES)) + moved
        if due > moved:
            row[_book.DUES_OWED] = due - moved
        else:
            row.pop(_book.DUES_OWED, None)

    def pay_dues(self, day: int, markets: list[str]) -> None:
        """On the world week's last day, each escrow paid to whoever its dues go to; ``short`` when less is there than
        was set apart (an occupier's requisition took some)."""
        if (day + 1) % F.week(self.model):
            return
        for market in markets:
            account = _book.dues_of(market)
            if not _book.part_of(self.book, account):
                continue
            escrow = self._row(account)
            payee = _s(_d(self._row(_book.treasury_of(market)).get(_book.DUES)).get("to"))
            held, accrued = self.cash(account), _int(escrow.get(_book.ACCRUED_DUES))
            if not payee or not _book.part_of(self.book, payee):
                self.result(day, f"dues:{market}", "dues", "refused", 0)
                continue
            self.pay(account, payee, held)
            escrow[_book.ACCRUED_DUES] = 0
            self.result(day, f"dues:{market}", "dues", "paid" if held >= accrued else "short", held)

    def result(self, day: int, name: str, kind: str, outcome: str, paid: int,
               taken: Mapping[str, int] | None = None) -> None:
        """An obligation's result in the ledger, by ``<day>:<name>`` (politics reads it the same day)."""
        rows = _d(self.book.setdefault(_book.LEDGER, {}).get(_book.OBLIGATIONS))
        rows[f"{day}:{name}"] = {"day": day, "id": name, "kind": kind, "result": outcome, "paid": paid,
                                 **({"taken": dict(sorted(taken.items()))} if taken else {})}
        self.book[_book.LEDGER][_book.OBLIGATIONS] = rows

    def take_goods(self, market: str, goods: Mapping[str, Any]) -> dict[str, int]:
        """Units of each group taken from what the market's sellers hold here, sellers by id (stock lost to the
        market). The units taken, by group."""
        accept = _d(_d(self.places.get(market)).get("accept"))
        taken: dict[str, int] = {}
        for group, units in sorted(goods.items()):
            want = _int(units)
            for definition in (_s(key) for key in _l(accept.get(group))):
                for holder in self.retail.get((market, definition), ()):
                    if want <= 0:
                        break
                    counts = self.counts(holder, market)
                    took = min(want, _int(counts.get(definition)))
                    if took > 0:
                        counts[definition] = _int(counts.get(definition)) - took
                        want -= took
            taken[group] = _int(units) - want
        return taken

    def due(self, day: int) -> list[tuple[str, dict[str, Any]]]:
        """The obligations due on ``day``, in kind order, then by id: a one-off on its day, a standing one on its day
        and every ``every`` days after, until ``until``."""
        rows = []
        for oid, row in sorted(self.obligations.items()):
            row = _d(row)
            start, kind = _int(row.get("day")), _s(row.get("kind"))
            if kind not in OBLIGATION_KINDS or day < start or (row.get("until") is not None and day > _int(row.get("until"))):
                continue
            if day == start or (row.get("standing") and (day - start) % max(1, _int(row.get("every")) or 1) == 0):
                rows.append((OBLIGATION_KINDS.index(kind), oid, row))
        return [(oid, row) for _, oid, row in sorted(rows, key=lambda item: item[:2])]

    def settle(self, day: int) -> None:
        """Politics' obligations due today executed, each result recorded: ``paid``, ``short`` (part paid, with what
        was) or ``refused`` (no such account). Coin only moves between accounts: nothing is made."""
        for oid, row in self.due(day):
            kind, payer, payee = _s(row.get("kind")), _s(row.get("payer")), _s(row.get("payee"))
            amount, market = _int(row.get("amount")), _s(row.get("market"))
            goods = _d(row.get("goods"))
            coin = kind != "forage" and amount > 0
            if (coin and not (_book.part_of(self.book, payer) and _book.part_of(self.book, payee))) or (
                    goods and market not in self.places):
                self.result(day, oid, kind, "refused", 0)
                continue
            paid = min(amount, self.cash(payer)) if coin else 0
            if paid:
                self.pay(payer, payee, paid)
            taken = self.take_goods(market, goods) if goods and kind in ("requisition", "forage") else {}
            whole = (paid == amount or not coin) and all(taken.get(group, 0) >= _int(units) for group, units in goods.items())
            self.result(day, oid, kind, "paid" if whole else "short", paid, taken)


__all__ = ["OBLIGATION_KINDS", "Obligations"]
