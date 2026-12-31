"""A day of building work (docs/rpg/design/building-and-places.md, section 6.4): the step of the economy's day right
before the draws, on the day's own accounts. Coin put aside for the works first, then each open work by its number:
materials bought and fetched, hands, wages, what is said of a wait, who has it next, and its account closed.
"""
from __future__ import annotations

from collections.abc import Mapping
from functools import partial
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules.economy import quotes, works as W
from app.apps.rpg.rules.economy.day_parts import DayPart
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.foundation.safe_values import whole as _int

NOTABLE = "work_done"


class Works(DayPart):
    """Mixed into the economy's day, which has the accounts, ``pay``, ``sell`` and the holders by market."""

    def tally_surplus(self) -> None:
        """What each council had over today, into its running sum of about thirty days (10.2): what it can afford."""
        if self.grounds.develop_k <= 0:
            return
        kept = _d(self.book.get(_book.SURPLUS))
        for market in sorted(self.grounds.councils & set(self.places)):
            treasury = _book.treasury_of(market)
            if not self._row(treasury):
                continue
            over = self.treasury_surplus(market) + sum(
                max(0, self.surplus(holder)) for holder in self.by_market.get(market, [])
                if _s(self.profiles[holder].get("owner")) == treasury and not self.profiles[holder].get("shut"))
            had = _int(kept.get(market))
            if had or over > 0:  # a thirtieth goes each day, rounded up, so that what was once over ends
                kept[market] = had - -(-had // W.SURPLUS_DAYS) + max(0, over)
        if kept:
            self.book[_book.SURPLUS] = kept

    def works_day(self, day: int, notable: list[dict[str, Any]]) -> None:
        if not self.book.get(_book.WORKS):
            return
        still = W.open_rows(self.book)
        for market in sorted({_s(row.get("settlement")) for row in still.values()} & set(self.places)):
            treasury = _book.treasury_of(market)
            for holder in self.by_market.get(market, []):  # the council's own stall, before its surplus is counted
                if _s(self.profiles[holder].get("owner")) == treasury:
                    self.draw(holder, market)
        self._put_aside(still, day)
        for key in still:
            self._work(key, day)
            if self._row(key)["state"] != W.OPEN:
                self._ended(key, day)
                row = self._row(key)
                notable.append({"day": day, "kind": NOTABLE, "work": key, "market": _s(row.get("settlement")),
                                "place": _s(row.get("place_id")), "state": row["state"]})
        kept = self.accounts(_book.WORKS)
        for key in W.dropped(self.book, day):
            kept.pop(key)

    # -- coin for the works --------------------------------------------------------------------------------------------
    def _put_aside(self, still: Mapping[str, Mapping[str, Any]], day: int) -> None:
        """Each payer's part of the day's surplus: a holder's for its own damaged place, the council's for repairs
        before public works, the households' within their share of one work. The hero pays by hand."""
        surplus: dict[str, int] = {}
        repairs_took_all: set[str] = set()
        for key in sorted(still, key=lambda key: (still[key].get("kind") == W.RAISE, W.order(key))):
            row = self._row(key)
            payer, market = _s(row.get("payer")), _s(row.get("settlement"))
            if payer == _book.HERO or not self._row(payer):
                continue
            if payer.startswith(_book.HOUSEHOLDS_PREFIX):
                paid = _int(row.get("paid"))
                budget = (self.cash(payer) + paid) * W.HOUSEHOLDS_K // F.K - paid
            else:
                if payer not in surplus:
                    over = self.treasury_surplus(market) if payer == _book.treasury_of(market) else self.surplus(payer)
                    surplus[payer] = max(0, over) * W.SHARE_K // F.K
                budget = surplus[payer]
                if row["kind"] == W.RAISE and payer in repairs_took_all:  # its turn hasn't come: no wait of its own
                    self._later(row)
            amount = min(max(0, budget), W.lacks(row))
            if amount:
                self.pay(payer, key, amount)
                row["paid"] = _int(row.get("paid")) + amount
            if payer in surplus:
                surplus[payer] -= amount
                if amount and row["kind"] != W.RAISE and surplus[payer] <= 0:
                    repairs_took_all.add(payer)

    @staticmethod
    def _later(row: dict[str, Any]) -> None:
        mark = _d(row.get("mark"))
        row["mark"] = {**mark, "day": _int(mark.get("day")) + 1}

    # -- one work's day ------------------------------------------------------------------------------------------------
    def _work(self, key: str, day: int) -> None:
        row = self._row(key)
        market = _s(row.get("settlement"))
        idle = _s(_d(self.grounds.idle.get(day)).get(market)) if market in self.places else W.COIN
        # every part is run: goods that come are worked with the same day
        went_on = not idle and any([self._materials(key, row, market), self._hands(key, row, market)])
        if went_on:
            row.pop("late_since", None)
            row.pop("late_for", None)
        else:
            row.setdefault("late_since", day)
            row["late_for"] = idle or W.COIN
        if idle == W.SIEGE:
            self._later(row)
        self._replace(key, W.marked(row, day))
        row = self._row(key)
        if W.finished(row):
            row["state"] = W.DONE
            return
        then = W.overdue(row, day, self.year_days())
        council = _book.treasury_of(market)
        if then == council and market not in self.grounds.councils:
            then = W.BEE if row["kind"] in W.MENDS else W.ABANDONED
        if then == W.BEE:
            self._replace(key, W.passed_to(row, _book.households_of(market), day, bee=True))
        elif then == W.ABANDONED:
            row["state"] = W.ABANDONED
        elif then:
            self._replace(key, W.passed_to(row, then if self._row(then) else council, day))

    def _replace(self, key: str, row: Mapping[str, Any]) -> None:
        self.accounts(_book.WORKS)[key] = dict(row)

    def _materials(self, key: str, row: dict[str, Any], market: str) -> bool:
        """What is bought and what the settlement's own people fetch. Whether any was, or any came."""
        bee = bool(row.get("bee"))
        brought, fetching = (dict(row.get(name) or {}) for name in ("brought", "fetching"))
        row["brought"], row["fetching"], row["stock"] = brought, fetching, dict(row.get("stock") or {})
        wage_hours = min(W.crew_hours(row), W.hours_left(row), W.allowed(row))
        spendable = 0 if bee else (self.cash(key) - W.CEILING_K * sum(fetching.values()) // F.K
                                   - W.wages_for(row, wage_hours)[0])
        got = 0
        for group in () if bee else W.GROUPS:
            worth, spent = self._bought(key, row, market, group, spendable)
            got += worth
            spendable -= spent
        hours = W.crew_hours(row) + _int(row.get("helped"))
        row["helped"] = 0
        worth = max(1, hours * _int(row.get("wage")) // (W.HOURS * F.K)) - got
        if not bee:
            spendable = self.cash(key) - W.wages_for(row, wage_hours)[0]
            worth = min(worth, ((spendable + 1) * F.K - 1) // W.CEILING_K - sum(fetching.values()))
        begun = False
        needs = _d(_d(row.get("needs")).get("goods"))
        while worth > 0:
            behind = [group for group in W.GROUPS if W.wanted(row, group)]
            if not behind:
                break
            group = min(behind, key=lambda name: ((_int(brought.get(name)) + _int(fetching.get(name))) * F.K * F.K
                                                  // _int(needs[name]), W.GROUPS.index(name)))
            part = min(worth, W.wanted(row, group))
            fetching[group] = _int(fetching.get(group)) + part
            worth -= part
            begun = True
        came = [self._arrived(key, row, market, group, bee) for group in W.GROUPS]
        return bool(got) or begun or any(came)

    def _bought(self, key: str, row: dict[str, Any], market: str, group: str, spendable: int) -> tuple[int, int]:
        """The day's goods of a group from the settlement's sellers, a tenth of its need at most and never above the
        ceiling, their stock over the town's floor only. Their worth at the base price, and the coin paid."""
        need = _int(_d(_d(row.get("needs")).get("goods")).get(group))
        base = {good: price for good, price in _d(_d(row.get("base")).get(group)).items() if (market, good) in self.retail}
        refs = {good: rate for good, rate in self.references(market).items() if good in base} if W.wanted(row, group) else {}
        tenth, worth, spent = -(-need // 10), 0, 0
        while refs and worth < tenth:
            left = W.wanted(row, group)
            free = {good: self.held(market, good) - quotes.target(self.model, market, good) * W.FLOOR_K // F.K
                    for good in refs}
            pick = self.cheapest(market, sorted(good for good in refs if free[good] > 0 and base[good] <= left), refs)
            if pick is None:
                break
            good, seller = pick
            price = base[good]
            most = min(free[good], left // price, -(-(tenth - worth) // price),
                       _int(self.counts(seller, market).get(good)))
            while most > 0 and (spent + self.gross(seller, market, refs[good], most)
                                > min(spendable, W.CEILING_K * (worth + most * price) // F.K)):
                most -= 1
            if most <= 0:
                refs.pop(good)
                continue
            spent += self.sell(key, seller, market, good, most, refs[good])
            worth += most * price
            row["stock"][good] = _int(row["stock"].get(good)) + most
            row["brought"][group] = _int(row["brought"].get(group)) + most * price
        return worth, spent

    def _arrived(self, key: str, row: dict[str, Any], market: str, group: str, bee: bool) -> bool:
        """What was being fetched and is a whole unit by now, or the last piece of its group, paid for as it comes."""
        coming = min(_int(row["fetching"].get(group)), W.missing(row, group))
        row["fetching"][group] = coming  # what somebody gave meanwhile is neither fetched nor paid for
        if not coming:
            return False
        prices = _d(_d(row.get("base")).get(group))
        good = min(sorted(prices), key=lambda name: _int(prices[name]))
        units = coming // max(1, _int(prices[good]))
        worth = coming if coming >= W.missing(row, group) else units * _int(prices[good])
        cost = W.CEILING_K * worth // F.K
        if not worth or not bee and self.cash(key) < cost:
            return False
        if bee:
            row["given"] = W.given(row, _book.households_of(market), worth)["given"]
        else:
            self.pay(key, _book.households_of(market), cost)
        row["fetching"][group] = coming - worth
        row["brought"][group] = _int(row["brought"].get(group)) + worth
        if units:
            row["stock"][good] = _int(row["stock"].get(good)) + units
        return True

    def _hands(self, key: str, row: dict[str, Any], market: str) -> bool:
        """The crew's hours: as many as there are hands, coin, goods at the site and work left, paid as wages are."""
        hours = min(W.crew_hours(row), W.hours_left(row), W.allowed(row))
        households = _book.households_of(market)
        if row.get("bee"):
            if hours:
                row["given"] = W.given(row, households, hours * _int(row.get("wage")) // (W.HOURS * F.K))["given"]
        else:
            hours = min(hours, W.hours_paid_by(row, self.cash(key) - W.CEILING_K * sum(row["fetching"].values()) // F.K))
            wages, rest = W.wages_for(row, hours)
            if hours:
                self.pay(key, households, wages)
                row["rest"] = rest
        row["done"] = _int(row.get("done")) + hours
        return hours > 0

    # -- its end -------------------------------------------------------------------------------------------------------
    def _ended(self, key: str, day: int) -> None:
        """The account closed; the hero's purse isn't in the book, so what goes back to it waits for the places' day."""
        row = self._row(key)
        for good, buyer, units, coin in self.leftovers(key):
            self.pay(buyer, key, coin)
            mine = self.counts(buyer, _s(row.get("settlement")))
            mine[good] = _int(mine.get(good)) + units
        row["closed"] = day
        payer = _s(row.get("payer"))
        back = min(self.cash(key), _int(row.get("paid")))
        self.pay(key, _book.households_of(_s(row.get("settlement"))), self.cash(key) - back)
        if payer != _book.HERO:
            self.pay(key, payer, back)
            self.pay(key, _book.households_of(_s(row.get("settlement"))), self.cash(key))  # a payer who is gone
        held = self.cash(key)
        self._replace(key, {**W.short({**self._row(key), "paid": _int(row.get("paid")) - back}),
                            **({_book.CASH: held} if held else {})})

    def leftovers(self, key: str) -> list[tuple[str, str, int, int]]:
        """What becomes of the goods a work that is given up didn't use: ``(good, holder, units, coin)``, sold to the
        settlement's holders at the bid as far as their surplus goes, the rest theirs for nothing. What nobody here
        deals in is gone."""
        row = self._row(key)
        market = _s(row.get("settlement"))
        if row.get("state") == W.DONE or market not in self.places:
            return []
        out: list[tuple[str, str, int, int]] = []
        refs = self.references(market)
        spare: dict[str, int] = {}
        for good, units in W.left_over(row).items():
            buyers = [holder for holder in self.local_retail(market, good) if not self.profiles[holder].get("shut")]
            for holder in buyers:
                have = spare.setdefault(holder, max(0, self.surplus(holder)))
                most = quotes.most_within(partial(quotes.bid, refs.get(good, 0)), units, have)
                if most:
                    coin = quotes.bid(refs.get(good, 0), most)
                    spare[holder] -= coin
                    units -= most
                    out.append((good, holder, most, coin))
            if units and buyers:
                out.append((good, buyers[0], units, 0))
        return out


__all__ = ["NOTABLE", "Works"]
