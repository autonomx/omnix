"""The world economy's day (docs/rpg/design/world-economy.md, sections 6 to 8 and 21): ``economy_day``, run by the
world tick (``session/turn/world_tick.py``) for each campaign day it crosses, after people's beats.

Every market advances every day, in a fixed order: markets by settlement id, holders by holder id, definitions by
definition id, all bytewise and sorted explicitly. Within a step the reference prices are the ones read at its start.
The day's steps (no calendar yet):

1. caravans' losses, then arrivals (``caravans.settle``): a caravan lost today never arrives; one arriving sells its
   load to the destination's merchants and keeps the rest in its owner's stock there, part of the market's supply;
2. spoilage and storage: perishable stock spoils by its daily share (exact, by remainder), and a group stored over
   its capacity loses the excess, each holder in proportion; its makers make none of it the next day;
3. staffing and making: every employer staffs the positions it can pay from the labour pool (shared out when they
   are more than the pool) and reserves their wages; each maker makes its output by its staff, by remainder, taking
   any inputs from its stock or buying them, and makes nothing when it lacks one;
4. wholesale: makers sell to the retail holders of their goods, each up to its share of the target, with its cash;
5. payroll: every employer pays its staff's wages from the reserve to the households;
6. demand: households buy each group's demand at the lowest effective ask first, up to their cash; a group less than
   90% met is a shortage day. Every retail sale here pays the market's tax on top, which the seller passes to the
   treasury (section 12);
7. caravans' departures (``caravans.depart``), after local demand, so a caravan takes only what is left over;
8. settlements: every holder's cash above its working capital goes to its owner, and every treasury's above its
   reserve to repairs (paid to its households, or a faction's to its markets' households);
9. counters and notable moves.

Before all of it, the calendar (section 11, ``rules/economy/events.py``): the events that begin today (the season's
harvests, pressures' events, unrest from a long shortage) are kept, a fire burns its stock, and a fair opens with
goods from outside; every step then reads the season and the events under way (makers' output, households' wants,
the market tax).

A treasury is an employer like a holder (its watch and clerks, ``guards`` on the place): staffed in step 3 and paid
in step 5.

The day makes no coin: every step moves it between accounts, and the only coin it destroys is a lost caravan's travel
purse, sunk by name; each day's row in the ledger checks it. Given the same inputs (the book, and the routes'
conditions read once at the turn's start), n days at once equal n single days: nothing here reads the turn or the
clock, and a caravan's losses are scheduled at its departure.
"""
from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import EconomyAdvanced, StateChange
from app.apps.rpg.rules.economy import caravans, figures as F, quotes
from app.apps.rpg.rules.economy import events as _events
from app.apps.rpg.rules.economy import laws as _laws
from app.apps.rpg.rules.economy import routes as _routes
from app.apps.rpg.rules.economy.markets import MAKER, RETAIL
from app.apps.rpg.rules.politics import state as _politics

MINUTES_PER_DAY = 24 * 60


# Politics' obligations the economy executes, in the order it runs them (politics.md, section 13).
OBLIGATION_KINDS = ("payroll", "transfer", "purchase", "requisition", "forage")


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


class _Day:
    """One run of days over a working copy of the book (mutated in place; the caller's book is never touched)."""

    def __init__(self, model: Mapping[str, Any], book: Mapping[str, Any],
                 conditions: Mapping[str, Any] | None = None, *, pressures: list[dict[str, Any]] | None = None,
                 activity_k: int = 100, obligations: Mapping[str, Any] | None = None,
                 festivals: Mapping[int, Any] | None = None, outbreaks: list[dict[str, Any]] | None = None) -> None:
        self.model = model
        self.outbreaks = list(outbreaks or ())  # the settlements' illnesses (disease-and-medicine.md, section 7)
        # The markets keeping a festival, by day (belief-and-culture.md, 8): a fair's demand term, once a market.
        self.festivals = {int(day): set(markets) for day, markets in _d(festivals).items()}
        self.obligations = _d(obligations)  # what politics asked of the economy (politics.md, section 13)
        self.conditions = _d(conditions)
        self.pressures = list(pressures or ())  # as they stood at the turn's start (section 11)
        self.activity_k = activity_k  # the Economy activity setting, in hundredths (section 22)
        self.effects: dict[str, _events.Effects] = {}
        self.season = ""
        self.book = deepcopy(dict(book))
        self.places = _d(model.get("settlements"))
        self.goods = _d(model.get("goods"))
        self.profiles: dict[str, dict[str, Any]] = {
            holder: quotes.profile(model, self.book, holder) for holder in self._accounts(_book.HOLDERS)}
        self.retail: dict[tuple[str, str], list[str]] = {}
        self.by_market: dict[str, list[str]] = {}
        for holder in sorted(self.profiles):
            row = self.profiles[holder]
            sid = _s(row.get("settlement"))
            if sid:
                self.by_market.setdefault(sid, []).append(holder)
            if _s(row.get("kind")) == RETAIL:
                for definition in _l(row.get("deals")):
                    self.retail.setdefault((sid, _s(definition)), []).append(holder)
        # Stock a holder keeps away from home (a caravan's unsold load): part of that market's supply.
        self.abroad: dict[str, list[str]] = {}
        for holder in sorted(self.profiles):
            home = _s(self.profiles[holder].get("settlement"))
            for market, held in sorted(_d(self.accounts(_book.HOLDERS)[holder].get(_book.COUNTS)).items()):
                for definition, count in sorted(_d(held).items()):
                    if market != home and _int(count) > 0:
                        self.keep_abroad(holder, market, definition)
        # Stakes in a holder (section 19): open stake contracts, by the holder they are in.
        self.stakes: dict[str, list[str]] = {}
        for contract, row in sorted(self._accounts(_book.CONTRACTS).items()):
            row = _d(row)
            if _s(row.get("kind")) == "stake" and _s(row.get("state")) == "open" and _s(row.get("owner")):
                self.stakes.setdefault(_s(row.get("owner")), []).append(contract)
        # What a holder owes the hero (section 18): kept in its working coin, so its owner's draws never take it.
        self.owes: dict[str, int] = {}
        for row in _d(self.book.get(_book.LOANS)).values():
            row = _d(row)
            if _s(row.get("state")) == "open" and _s(row.get("lender")) == _book.HERO:
                borrower = _s(row.get("borrower"))
                self.owes[borrower] = self.owes.get(borrower, 0) + _int(row.get("owed"))
        self.sunk_today = 0
        self.out_today = 0

    def keep_abroad(self, holder: str, market: str, definition: str) -> None:
        """``holder`` keeps ``definition`` in ``market``, away from home: it sells there like the market's own. At home
        it already sells (or, not dealing in it, doesn't): it is not abroad there."""
        if _s(_d(self.profiles.get(holder)).get("settlement")) == market:
            return
        if holder not in self.abroad.setdefault(market, []):
            self.abroad[market] = sorted([*self.abroad[market], holder])
        sellers = self.retail.setdefault((market, definition), [])
        if holder not in sellers:
            self.retail[(market, definition)] = sorted([*sellers, holder])

    def local_retail(self, market: str, definition: str) -> list[str]:
        """The market's own retail holders of ``definition`` (not those selling a load here from away)."""
        return [holder for holder in self.retail.get((market, definition), ())
                if _s(self.profiles[holder].get("settlement")) == market]

    # -- the book ---------------------------------------------------------------------------------------------------
    def accounts(self, part: str) -> dict[str, dict[str, Any]]:
        return self._accounts(part)

    def _accounts(self, part: str) -> dict[str, dict[str, Any]]:
        rows = self.book.get(part)
        if not isinstance(rows, dict):
            rows = self.book[part] = {}
        return rows

    def _parts(self) -> tuple[str, ...]:
        """The book's account parts; a broker's reserves only once one is opened (guilds-and-fixers.md, 10)."""
        return tuple(part for part in _book.ACCOUNT_PARTS if part != _book.BROKER_RESERVES or part in self.book)

    def _row(self, account: str) -> dict[str, Any]:
        for part in self._parts():
            rows = self._accounts(part)
            if account in rows:
                if not isinstance(rows[account], dict):
                    rows[account] = {}
                return rows[account]
        return {}

    def cash(self, account: str) -> int:
        return _int(self._row(account).get(_book.CASH))

    def pay(self, payer: str, payee: str, amount: int) -> None:
        """Coin from one account to another, both inside the map: the day moves, never makes."""
        if amount <= 0 or payer == payee:
            return
        payer_row, payee_row = self._row(payer), self._row(payee)
        if not payee_row and _book.part_of(self.book, payee) == "":
            return  # no such account: nothing is paid (an owner the book doesn't keep)
        have = _int(payer_row.get(_book.CASH))
        if have < amount:
            raise _book.BookRefused(f"{payer} cannot pay {amount}: it holds {have}")
        payer_row[_book.CASH] = have - amount
        payee_row[_book.CASH] = _int(payee_row.get(_book.CASH)) + amount
        ledger = self.book.setdefault(_book.LEDGER, {})
        moved = ledger.setdefault(_book.MOVED, {})
        key = f"{_book.part_of(self.book, payer)}>{_book.part_of(self.book, payee)}"
        moved[key] = _int(moved.get(key)) + amount

    def sink(self, payer: str, amount: int, name: str) -> None:
        """Coin destroyed by name (a lost caravan's purse): the only coin the day takes out of the world."""
        if amount <= 0:
            return
        row = self._row(payer)
        have = _int(row.get(_book.CASH))
        if have < amount:
            raise _book.BookRefused(f"{payer} cannot pay {amount}: it holds {have}")
        row[_book.CASH] = have - amount
        ledger = self.book.setdefault(_book.LEDGER, {})
        sunk = _d(ledger.get(_book.SUNK))
        key = name.removeprefix(_book.SINK)
        sunk[key] = _int(sunk.get(key)) + amount
        ledger[_book.SUNK] = dict(sorted(sunk.items()))
        moved = ledger.setdefault(_book.MOVED, {})
        line = f"{_book.part_of(self.book, payer)}>sink"
        moved[line] = _int(moved.get(line)) + amount
        self.sunk_today += amount

    def counts(self, holder: str, market: str) -> dict[str, int]:
        row = self._row(holder)
        counts = row.setdefault(_book.COUNTS, {})
        return counts.setdefault(market, {})

    def remainders(self, account: str, key: str) -> dict[str, int]:
        return self._row(account).setdefault(key, {})

    def held(self, market: str, definition: str) -> int:
        return sum(_int(self.counts(holder, market).get(definition)) for holder in self.retail.get((market, definition), ()))

    def reference(self, market: str, definition: str, supply: int) -> int:
        return quotes.reference(self.model, market, definition, supply)

    # -- trades within a step ---------------------------------------------------------------------------------------
    def references(self, market: str) -> dict[str, int]:
        """The step's references: each accepted definition's, read once at the step's start (section 8)."""
        place = _d(self.places.get(market))
        return {definition: self.reference(market, definition, self.held(market, definition))
                for definitions in _d(place.get("accept")).values() for definition in _l(definitions)}

    def cheapest(self, market: str, definitions: list[str], refs: Mapping[str, int], exclude: str = ""
                 ) -> tuple[str, str] | None:
        best: tuple[int, int, str, str] | None = None
        for index, definition in enumerate(definitions):
            for holder in self.retail.get((market, definition), ()):
                if holder == exclude or _int(self.counts(holder, market).get(definition)) <= 0:
                    continue
                rate = self.margin(holder)
                key = (refs[definition] * (F.K + rate), index, holder, definition)  # the tax is the same for all
                if best is None or key[:3] < best[:3]:
                    best = key
        return (best[3], best[2]) if best else None

    def margin(self, holder: str) -> int:
        value = self.profiles.get(holder, {}).get("margin_k")
        return value if isinstance(value, int) and not isinstance(value, bool) else F.MARGIN_K

    def buy(self, buyer: str, market: str, definitions: list[str], units: int, refs: Mapping[str, int], *,
            keep: bool, budget: int | None = None) -> int:
        """``buyer`` buys up to ``units`` from the cheapest asks here, up to its cash (or ``budget``); what it buys it
        keeps (a maker's input) or uses (households). The units bought."""
        bought = 0
        spendable = self.cash(buyer) if budget is None else min(budget, self.cash(buyer))
        tax_k = _int(_d(self.places.get(market)).get("tax_k")) + self.effects.get(market, _events.Effects()).tax_add_k
        while bought < units:
            pick = self.cheapest(market, definitions, refs, exclude=buyer)
            if pick is None:
                break
            definition, seller = pick
            reference_k, rate = refs[definition], self.margin(seller)
            stock = _int(self.counts(seller, market).get(definition))
            most = min(units - bought, stock,
                       spendable * F.K * F.K * F.K // max(1, reference_k * (F.K + rate) * (F.K + tax_k)) + 1)
            while most > 0 and self._gross(quotes.ask(reference_k, rate, most), tax_k) > spendable:
                most -= 1
            if most <= 0:
                break
            price = quotes.ask(reference_k, rate, most)
            tax = _laws.tax_on(price, tax_k)
            self.pay(buyer, seller, price + tax)  # the buyer pays the gross; the seller passes the tax on
            self.pay(seller, _book.treasury_of(market), tax)
            self.tally(market, tax)
            spendable -= price + tax
            self.counts(seller, market)[definition] = stock - most
            if _s(self.profiles.get(seller, {}).get("business")):  # a business tells its owner what it sold (Q-234)
                sold = self._row(seller).setdefault("sold", {})
                sold[definition] = _int(sold.get(definition)) + most
            if keep:
                mine = self.counts(buyer, market)
                mine[definition] = _int(mine.get(definition)) + most
            bought += most
        return bought

    def tally(self, market: str, tax: int) -> None:
        """The market tax counted toward dues, only where the treasury keeps the tally (politics.md, section 13)."""
        row = self._row(_book.treasury_of(market))
        if _book.TAX_TODAY in row:
            row[_book.TAX_TODAY] = _int(row.get(_book.TAX_TODAY)) + tax

    @staticmethod
    def _gross(price: int, tax_k: int) -> int:
        return price + _laws.tax_on(price, tax_k)

    def reserve(self, market: str) -> int:
        """What a market's treasury keeps: its watch's wages for some days (section 12)."""
        place = _d(self.places.get(market))
        return F.half_up(F.TREASURY_RESERVE_DAYS * _int(place.get("guards")) * _int(place.get("wage_k")), F.K)

    # -- the steps --------------------------------------------------------------------------------------------------
    def spoil_and_store(self, market: str) -> list[str]:
        """Spoilage, then storage over capacity (section 7). The groups that overflowed."""
        holders = [*self.by_market.get(market, []), *self.abroad.get(market, [])]
        for holder in holders:
            counts = self.counts(holder, market)
            spoiling = self.remainders(holder, _book.SPOILING)
            for definition in sorted(counts):
                rate = _int(_d(self.goods.get(definition)).get("spoils_k"))
                if not rate or counts[definition] <= 0:
                    continue
                accrued = _int(spoiling.get(definition)) + counts[definition] * rate
                counts[definition] -= min(counts[definition], accrued // F.K)
                spoiling[definition] = accrued % F.K
        over: list[str] = []
        place = _d(self.places.get(market))
        for group, cap in sorted(_d(place.get("capacity")).items()):
            members = [key for key in sorted(self.goods) if _s(_d(self.goods[key]).get("group")) == group]
            stored = {holder: sum(_int(self.counts(holder, market).get(key)) for key in members) for holder in holders}
            total = sum(stored.values())
            if total <= _int(cap):
                continue
            over.append(group)
            excess = total - _int(cap)
            loss = {holder: excess * stored[holder] // total for holder in holders}
            left = excess - sum(loss.values())
            for holder in holders:
                if left <= 0:
                    break
                if stored[holder] > loss[holder]:
                    loss[holder] += 1
                    left -= 1
            for holder in holders:
                self._lose(holder, market, members, loss[holder])
        return over

    def _lose(self, holder: str, market: str, members: list[str], amount: int) -> None:
        counts = self.counts(holder, market)
        order = sorted(members, key=lambda key: (_int(_d(self.goods.get(key)).get("spoils_k")) == 0, key))
        for key in order:
            if amount <= 0:
                return
            taken = min(amount, _int(counts.get(key)))
            if taken:
                counts[key] -= taken
                amount -= taken

    def staff(self, market: str) -> dict[str, tuple[int, int]]:
        """Each employer's staffed positions and the wages reserved for them (section 6)."""
        place = _d(self.places.get(market))
        wage = max(1, _int(place.get("wage_k")))
        funded: dict[str, int] = {}
        employers = [(holder, _int(self.profiles[holder].get("positions"))) for holder in self.by_market.get(market, [])]
        employers.append((_book.treasury_of(market), _int(place.get("guards"))))  # its watch and clerks
        for holder, wanted in employers:
            if wanted <= 0:
                continue
            cash = self.cash(holder)
            most = min(wanted, cash * F.K // wage + 1)
            while most > 0 and F.half_up(most * wage, F.K) > cash:
                most -= 1
            if most > 0:
                funded[holder] = most
        pool = _int(place.get("households"))
        total = sum(funded.values())
        staffed = dict(funded)
        if total > pool:
            staffed = {holder: count * pool // total for holder, count in funded.items()}
            left = pool - sum(staffed.values())
            for holder in sorted(funded):
                if left <= 0:
                    break
                if staffed[holder] < funded[holder]:
                    staffed[holder] += 1
                    left -= 1
        return {holder: (count, F.half_up(count * wage, F.K)) for holder, count in staffed.items() if count > 0}

    def make(self, market: str, staffed: Mapping[str, tuple[int, int]], over: list[str]) -> None:
        refs = self.references(market)
        reserved = {holder: wages for holder, (_, wages) in staffed.items()}
        for holder in self.by_market.get(market, []):
            row = self.profiles[holder]
            if _s(row.get("kind")) != MAKER:
                continue
            definition = _s(row.get("makes"))
            group = _s(_d(self.goods.get(definition)).get("group"))
            if not definition or group in over:
                continue
            output, needed = _int(row.get("output_k")), _int(row.get("positions"))
            if needed:
                made = output * staffed.get(holder, (0, 0))[0] // needed
            else:  # minded by its owners: it makes what it can sell
                share = _int(_d(_d(_d(self.places.get(market)).get("shares_k")).get(definition)))
                gap = sum(max(0, _int(_d(self.profiles[retail].get("share")).get(definition))
                              - _int(self.counts(retail, market).get(definition)))
                          for retail in self.local_retail(market, definition))
                made = min(output, share or gap * F.K)
            made = made * self.output_k(market, group) // F.K  # the season and the events (section 11)
            accrued = self.remainders(holder, _book.ACCRUED)
            total = _int(accrued.get(definition)) + made
            units = total // F.K
            inputs = {key: _int(value) for key, value in _d(row.get("inputs")).items() if _int(value) > 0}
            if units and inputs and not self._inputs(holder, market, inputs, units, refs, reserved.get(holder, 0)):
                continue  # missing an input: nothing made today, nothing accrued
            accrued[definition] = total % F.K
            if units:
                mine = self.counts(holder, market)
                mine[definition] = _int(mine.get(definition)) + units

    def _inputs(self, holder: str, market: str, inputs: Mapping[str, int], units: int, refs: Mapping[str, int],
                reserve: int) -> bool:
        mine = self.counts(holder, market)
        for key in sorted(inputs):
            lack = inputs[key] * units - _int(mine.get(key))
            if lack > 0 and key in refs:
                self.buy(holder, market, [key], lack, refs, keep=True, budget=max(0, self.cash(holder) - reserve))
            if _int(mine.get(key)) < inputs[key] * units:
                return False
        for key in sorted(inputs):
            mine[key] -= inputs[key] * units
        return True

    def wholesale(self, market: str, reserved: Mapping[str, int]) -> None:
        refs = self.references(market)
        for holder in self.by_market.get(market, []):
            row = self.profiles[holder]
            if _s(row.get("kind")) != MAKER or row.get("sells") is True:
                continue
            definition = _s(row.get("makes"))
            mine = self.counts(holder, market)
            for retail in self.local_retail(market, definition):
                have = _int(mine.get(definition))
                if have <= 0 or definition not in refs:
                    break
                theirs = self.counts(retail, market)
                room = _int(_d(self.profiles[retail].get("share")).get(definition)) - _int(theirs.get(definition))
                cash = max(0, self.cash(retail) - reserved.get(retail, 0))
                most = min(have, room, cash * F.K * F.K // max(1, refs[definition] * F.WHOLESALE_K) + 1)
                while most > 0 and quotes.bid(refs[definition], most) > cash:
                    most -= 1
                if most <= 0:
                    continue
                self.pay(retail, holder, quotes.bid(refs[definition], most))
                mine[definition] = have - most
                theirs[definition] = _int(theirs.get(definition)) + most

    def payroll(self, market: str, staffed: Mapping[str, tuple[int, int]]) -> None:
        for holder in sorted(staffed):
            self.pay(holder, _book.households_of(market), staffed[holder][1])

    def stocked(self, market: str) -> set[str]:
        """The businesses here with stock as the day opens: they keep a hand that day."""
        return {holder for holder in self.by_market.get(market, []) if _s(self.profiles[holder].get("business"))
                and any(_int(count) > 0 for count in self.counts(holder, market).values())}

    def business_costs(self, market: str, stocked: set[str]) -> None:
        """A business's hand (on a day it opened with stock) and upkeep, from the day's takings: after the demand step,
        so a stall drawn every day still pays them. What its coin can't cover is carried (``wage_owed``,
        ``upkeep_owed`` on its record) and paid first from later takings (section 19)."""
        for holder in self.by_market.get(market, []):
            row = self.profiles[holder]
            if not (_s(row.get("business")) or _s(row.get("venture"))) or row.get("closed"):
                continue  # a hero's business, or a person's stall, which pays its pitch (undertakings.md, 5)
            record = self._row(holder)
            treasury = _book.treasury_of(market)
            payees = (("wage_owed", _book.households_of(market), _int(row.get("wage")) if holder in stocked else 0),
                      ("upkeep_owed", treasury if self._row(treasury) else _book.households_of(market),
                       _int(row.get("upkeep_day"))))
            for field, payee, today in payees:
                due = _int(record.get(field)) + today
                paid = min(self.cash(holder), due)
                self.pay(holder, payee, paid)
                if due - paid > 0:
                    record[field] = due - paid
                else:
                    record.pop(field, None)

    def demand(self, market: str) -> dict[str, tuple[int, int]]:
        """Households buy what they use (section 7): each group's units wanted and bought."""
        place = _d(self.places.get(market))
        account = _book.households_of(market)
        if not self._row(account):
            return {}
        refs = self.references(market)
        accrued = self.remainders(account, _book.ACCRUED)
        out: dict[str, tuple[int, int]] = {}
        received = set(_l(place.get("received")))
        # What comes by caravan, households buy more of when their cash is above where it started and less when
        # below (within half and double): the trade between markets balances itself.
        means_k = max(F.RECEIVED_LEAST_K, min(F.RECEIVED_MOST_K, self.cash(account) * F.K
                                              // max(1, _int(place.get("start_cash")))))
        effects = self.effects.get(market, _events.Effects())
        for group, per_day in sorted(_d(place.get("demand_k")).items()):
            if group in received:
                per_day = _int(per_day) * means_k // F.K
            per_day = _int(per_day) * effects.demand(group) // F.K  # a plague, a boom, a levy (section 11)
            total = _int(accrued.get(group)) + _int(per_day)
            units = total // F.K
            accrued[group] = total % F.K
            if not units:
                continue
            definitions = [_s(key) for key in _l(_d(place.get("accept")).get(group))]
            out[group] = (units, self.buy(account, market, definitions, units, refs, keep=False))
        return out

    def worth(self, holder: str, market: str, refs: Mapping[str, int]) -> int:
        """A holder's cash and its stock here at the market's reference price."""
        return self.cash(holder) + sum(_int(count) * refs.get(definition, 0) // F.K
                                       for definition, count in sorted(self.counts(holder, market).items()))

    def dividends(self, holder: str, market: str, refs: Mapping[str, int], kept: int, held_for: int = 0) -> None:
        """The stakes in ``holder`` paid their share of its worth above the best it stood at (a high-water mark), from
        its cash over what it keeps (section 19). A stake's first day sets its mark. Its worth here is net of
        ``held_for`` (what it owes the hero and its stakes' capital), so coin lent to it or staked in it is no gain."""
        worth = self.worth(holder, market, refs) - held_for
        for contract in self.stakes.get(holder, []):
            row = self._row(contract)
            if "mark" not in row:
                row["mark"] = worth
                continue
            gain = worth - _int(row.get("mark"))
            if gain > 0:
                self.pay(holder, contract, min(gain * _int(row.get("share_m")) // (F.K * F.K),
                                               max(0, self.cash(holder) - kept)))
        worth = self.worth(holder, market, refs) - held_for
        for contract in self.stakes.get(holder, []):
            row = self._row(contract)
            row["mark"] = max(_int(row.get("mark")), worth)

    def draws(self, market: str) -> None:
        """Every holder's cash above its working capital (with its stakes' capital and what it owes the hero) to its
        owner, after the stakes' dividends (sections 6, 18 and 19)."""
        refs = self.references(market) if any(self.stakes.get(holder) for holder in self.by_market.get(market, [])) else {}
        for holder in self.by_market.get(market, []):
            row = self.profiles[holder]
            if row.get("shut"):
                continue  # its place can't be used: its coin waits with its stock (building-and-places.md, 3.3)
            owner = _s(row.get("owner"))
            stakes = self.stakes.get(holder, [])
            held_for = sum(_int(self._row(contract).get("capital")) for contract in stakes) + self.owes.get(holder, 0)
            kept = _int(row.get("working")) + held_for
            if stakes:
                self.dividends(holder, market, refs, kept, held_for)
            excess = self.cash(holder) - kept
            if owner and excess > 0 and _book.part_of(self.book, owner):
                self.pay(holder, owner, excess)
                for contract in stakes:  # what the owner drew is not a loss the stakes must make good
                    contract_row = self._row(contract)
                    contract_row["mark"] = _int(contract_row.get("mark")) - excess
        treasury = _book.treasury_of(market)
        repairs = self.cash(treasury) - self.reserve(market)
        if repairs > 0:  # what it raised over its reserve it spends on repairs: wages to its households
            self.pay(treasury, _book.households_of(market), repairs)

    def factions_spend(self) -> None:
        """A faction's treasury (customs) spends all it holds on its markets: paid to their households by their size,
        the remainder to the first; one with no market keeps it."""
        for treasury in _laws.faction_treasuries(self.model):
            if self._row(treasury).get(_book.POLITY):
                continue  # a polity's treasury keeps what it holds for its obligations (politics.md, section 13)
            faction = treasury.removeprefix(_laws.FACTION_TREASURY)
            markets = [sid for sid in sorted(self.places) if _s(_d(self.places[sid]).get("faction")) == faction]
            cash = self.cash(treasury)
            if not markets or cash <= 0:
                continue
            sizes = {sid: max(1, _int(_d(self.places[sid]).get("households"))) for sid in markets}
            total = sum(sizes.values())
            parts = {sid: cash * sizes[sid] // total for sid in markets}
            parts[markets[0]] += cash - sum(parts.values())
            for sid in markets:
                self.pay(treasury, _book.households_of(sid), parts[sid])

    # -- what politics asks of the economy (politics.md, section 13) -------------------------------------------------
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

    def count(self, market: str, day: int, met: Mapping[str, tuple[int, int]], over: list[str],
              notable: list[dict[str, Any]]) -> None:
        counters = self.book.setdefault(_book.COUNTERS, {})
        here = counters.setdefault(market, {})
        shortage = here.setdefault("shortage", {})
        for group in sorted(set(met) | set(shortage)):
            units, bought = met.get(group, (0, 0))
            short = units > 0 and bought * F.K < units * F.SHORTAGE_MET_K
            days = _int(shortage.get(group))
            if short:
                shortage[group] = days + 1
                if days == 0:
                    notable.append({"day": day, "market": market, "kind": "shortage", "group": group})
            elif days:
                shortage.pop(group, None)
                notable.append({"day": day, "market": market, "kind": "supplied", "group": group})
        here["shortage"] = dict(sorted(shortage.items()))
        here["over"] = sorted(over)
        counters[market] = here

    # -- the calendar (section 11) -----------------------------------------------------------------------------------
    def output_k(self, market: str, group: str) -> int:
        """A group's making today, in thousandths: its season's (a seasonal group) times the events'."""
        seasonal = F.SEASONAL_K.get(self.season, F.K) if group in _l(self.model.get("seasonal")) else F.K
        return seasonal * self.effects.get(market, _events.Effects()).output(group) // F.K

    def calendar(self, day: int, notable: list[dict[str, Any]]) -> None:
        """The season, the events that begin and end today, a fire's losses and the day's effects."""
        from app.apps.rpg.foundation.core.seasons import season_on

        self.season = season_on(day, self.model)  # the world's own year (weather-and-seasons.md, 2.7)
        kept = _d(self.book.get(_book.EVENTS))
        shortages = {market: _d(_d(row).get("shortage")) for market, row in _d(self.book.get(_book.COUNTERS)).items()}
        begun = _events.scheduled(self.model, kept, day, pressures=self.pressures, activity_k=self.activity_k,
                                  shortages=shortages)
        events = _events.outbreak_events(self.model, {**kept, **begun}, self.outbreaks, day)
        for key, row in sorted(events.items()):
            if _int(row.get("start")) == day:
                notable.append({"day": day, "kind": "event_started", "event": key, "what": _s(row.get("kind")),
                                "place": _s(row.get("place"))})
                self._burn(row)
            elif _int(row.get("end")) == day - 1:
                notable.append({"day": day, "kind": "event_ended", "event": key, "what": _s(row.get("kind")),
                                "place": _s(row.get("place"))})
        self.book[_book.EVENTS] = _events.kept(events, day)
        self.effects = {market: _events.effects(self.model, events, market, day) for market in sorted(self.places)}
        for market in sorted(self.festivals.get(day, ())):
            if market in self.effects:
                _events.festival(self.effects[market])

    def _burn(self, row: Mapping[str, Any]) -> None:
        """A fire's first day: its share of every holder's stock in the markets it takes in is lost."""
        lost_k = _events.KINDS.get(_s(row.get("kind")), _events.Kind((), 0)).lost_k
        if not lost_k:
            return
        for market in sorted(self.places):
            if not _events.covers(self.model, row, market):
                continue
            for holder in [*self.by_market.get(market, []), *self.abroad.get(market, [])]:
                held = self.counts(holder, market)
                for definition in sorted(held):
                    held[definition] = _int(held[definition]) - _int(held[definition]) * lost_k // F.K

    def fair(self, day: int, notable: list[dict[str, Any]]) -> None:
        """A fair opening today brings goods not made in its region from outside (section 11): its retail holders
        buy each up to its share, at the wholesale share, within their cash; the coin leaves the world."""
        from app.apps.rpg.foundation.core.seasons import calendar_figures, day_of_year_for

        figures = calendar_figures(self.model)
        of_year = day_of_year_for(day, days_per_year=figures["days_per_year"], opening_day=figures["opening_day"])[1]
        for fair in _l(self.model.get("fairs")):
            market = _s(_d(fair).get("place"))
            if market not in self.places or _int(_d(fair).get("day_of_year")) != of_year:
                continue
            region = _s(_d(self.places[market]).get("region"))
            near = {_s(_d(self.goods.get(_s(self.profiles[holder].get("makes")))).get("group"))
                    for sid, place in sorted(self.places.items()) if _s(_d(place).get("region")) == region
                    for holder in self.by_market.get(sid, []) if _s(self.profiles[holder].get("kind")) == MAKER}
            refs = self.references(market)
            brought = 0
            for group, keys in sorted(_d(_d(self.places[market]).get("accept")).items()):
                if group in near:
                    continue
                for definition in sorted(_s(key) for key in _l(keys)):
                    for holder in self.local_retail(market, definition):
                        room = (_int(_d(self.profiles[holder].get("share")).get(definition))
                                - _int(self.counts(holder, market).get(definition)))
                        if room <= 0 or definition not in refs:
                            continue
                        units = room
                        while units > 0 and quotes.bid(refs[definition], units) > self.cash(holder):
                            units -= 1
                        if units <= 0:
                            continue
                        self.out(holder, quotes.bid(refs[definition], units))
                        mine = self.counts(holder, market)
                        mine[definition] = _int(mine.get(definition)) + units
                        brought += units
            notable.append({"day": day, "kind": "fair", "market": market, "brought": brought})

    def out(self, payer: str, amount: int) -> None:
        """Coin paid beyond the map (a fair's goods from outside): counted as gone out, so the equation holds."""
        if amount <= 0:
            return
        row = self._row(payer)
        have = _int(row.get(_book.CASH))
        if have < amount:
            raise _book.BookRefused(f"{payer} cannot pay {amount}: it holds {have}")
        row[_book.CASH] = have - amount
        ledger = self.book.setdefault(_book.LEDGER, {})
        ledger[_book.OUT] = _int(ledger.get(_book.OUT)) + amount
        moved = ledger.setdefault(_book.MOVED, {})
        line = f"{_book.part_of(self.book, payer)}>outside"
        moved[line] = _int(moved.get(line)) + amount
        self.out_today += amount

    def coin(self) -> int:
        return sum(_int(_d(row).get(_book.CASH)) for part in self._parts() for row in self._accounts(part).values())

    def day(self, day: int) -> None:
        before = self.coin()
        self.sunk_today = self.out_today = 0
        markets = sorted(self.places)
        counters = _d(self.book.get(_book.COUNTERS))
        notable: list[dict[str, Any]] = []
        self.calendar(day, notable)
        caravans.settle(self, day, notable)
        self.fair(day, notable)
        yesterday_over = {market: [_s(group) for group in _l(_d(counters.get(market)).get("over"))] for market in markets}
        over = {market: self.spoil_and_store(market) for market in markets}
        staffed = {market: self.staff(market) for market in markets}
        for market in markets:
            self.make(market, staffed[market], yesterday_over[market])
        for market in markets:
            self.wholesale(market, {holder: wages for holder, (_, wages) in staffed[market].items()})
        for market in markets:
            self.payroll(market, staffed[market])
        stocked = {market: self.stocked(market) for market in markets}
        met = {market: self.demand(market) for market in markets}
        for market in markets:
            self.business_costs(market, stocked[market])
        for market in markets:  # politics' point in the day (politics.md, section 13): dues, then obligations
            self.escrow(market, staffed[market])
        self.pay_dues(day, markets)
        self.settle(day)
        caravans.depart(self, day, notable)
        for market in markets:
            self.draws(market)
        self.factions_spend()
        for market in markets:
            self.count(market, day, met[market], over[market], notable)
        after = self.coin()
        ledger = self.book.setdefault(_book.LEDGER, {})
        rows = [row for row in _l(ledger.get(_book.DAYS)) if _int(_d(row).get("day")) > day - F.LEDGER_DAYS]
        rows.append({"day": day, "before": before, "after": after, "minted": 0, "sunk": self.sunk_today, "in": 0,
                     "out": self.out_today, "shortages": sum(1 for market in markets for units, bought in met[market].values()
                                                if units and bought * F.K < units * F.SHORTAGE_MET_K)})
        ledger[_book.DAYS] = rows
        if _book.OBLIGATIONS in ledger:  # results kept as long as the days are
            ledger[_book.OBLIGATIONS] = {key: row for key, row in sorted(_d(ledger[_book.OBLIGATIONS]).items())
                                         if _int(_d(row).get("day")) > day - F.LEDGER_DAYS}
        trips = _d(ledger.get(caravans.TRIPS))  # every caravan's fate so far, and departures by route
        for row in notable:
            kind = _s(row.get("kind"))
            if kind.startswith("caravan_"):
                trips[kind] = _int(trips.get(kind)) + 1
                if kind == "caravan_departed":
                    by_route = _d(trips.get("routes"))
                    by_route[_s(row.get("route"))] = _int(by_route.get(_s(row.get("route")))) + 1
                    trips["routes"] = dict(sorted(by_route.items()))
        if trips:
            ledger[caravans.TRIPS] = dict(sorted(trips.items()))
        tally = _d(ledger.get(_events.TALLY))  # the events begun so far, by kind, and the fairs held
        for row in notable:
            kind = _s(row.get("kind"))
            if kind in ("event_started", "fair"):
                key = f"event:{_s(row.get('what'))}" if kind == "event_started" else "fair"
                tally[key] = _int(tally.get(key)) + 1
        if tally:
            ledger[_events.TALLY] = dict(sorted(tally.items()))
        kept = [row for row in _l(self.book.get(_book.NOTABLE)) if _int(_d(row).get("day")) > day - F.NOTABLE_DAYS]
        # Caravans that set out and arrive are counted (above); the story keeps the ones lost or turned back.
        self.book[_book.NOTABLE] = kept + [row for row in notable if _s(row.get("kind")) not in caravans.ROUTINE]
        self.book[_book.LAST_DAY] = day


def advance(model: Mapping[str, Any], book: Mapping[str, Any], from_day: int, to_day: int,
            conditions: Mapping[str, Any] | None = None, *, pressures: list[dict[str, Any]] | None = None,
            activity_k: int = 100, obligations: Mapping[str, Any] | None = None,
            festivals: Mapping[int, Any] | None = None, outbreaks: list[dict[str, Any]] | None = None
            ) -> dict[str, Any]:
    """The book after the days ``from_day`` to ``to_day``, one at a time, the routes standing as ``conditions`` say
    and the pressures as ``pressures`` (section 11) throughout, the Economy activity at ``activity_k`` hundredths,
    the markets in ``festivals`` (by day) holding a fair (pure: ``book`` is not changed)."""
    run = _Day(model, book, conditions, pressures=pressures, activity_k=activity_k, obligations=obligations,
               festivals=festivals, outbreaks=outbreaks)
    for day in range(from_day, to_day + 1):
        run.day(day)
    return run.book


def _changed(before: Mapping[str, Any], after: Mapping[str, Any], part: str) -> dict[str, dict[str, Any]]:
    old, new = _d(before.get(part)), _d(after.get(part))
    return {key: row for key, row in sorted(new.items()) if old.get(key) != row}


def _festivals(simulation: Mapping[str, Any], model: Mapping[str, Any], first: int, last: int) -> dict[int, list[str]]:
    """The markets keeping a festival on each day from ``first`` to ``last`` (belief-and-culture.md, 8)."""
    from app.apps.rpg.rules.belief.days import festival_markets

    markets = sorted(_d(model.get("settlements")))
    found = {day: festival_markets(simulation, markets, day) for day in range(first, last + 1)} if markets else {}
    return {day: rows for day, rows in found.items() if rows}


def economy_day(simulation: Mapping[str, Any], *, before: int, after: int) -> tuple[list[StateChange], list[str]]:
    """The economy's days from the day after its last one up to the clock's (``after``), as one change; nothing for a
    campaign without an economy or a day already run (idempotent: the reducer refuses a day out of turn)."""
    book = _d(_sections.world_economy_of(simulation))

    from app.apps.rpg.rules.economy.market_trade import model_of

    model = model_of(simulation)  # the profile with today's laws over it (politics.md, section 8)
    last = book.get(_book.LAST_DAY)
    today = after // MINUTES_PER_DAY
    if not book or not model or not isinstance(last, int) or today <= last:
        return [], []
    world_model = _d(_sections.world_model_of(simulation))
    from app.apps.rpg.rules.health.outbreaks import open_ones
    from app.apps.rpg.rules.settings import amount

    moved = advance(model, book, last + 1, today, _routes.conditions(simulation, world_model, model),
                    pressures=[row for row in _events.pressures_of(simulation)
                               if row["kind"] != "plague" or amount(simulation, "sickness") <= 0],  # health raises it
                    outbreaks=[{**row, "market": row.get("settlement")} for row in open_ones(simulation).values()],
                    activity_k=amount(simulation, "economy_activity"),
                    obligations=_politics.part(simulation, _politics.OBLIGATIONS),
                    festivals=_festivals(simulation, model, last + 1, today))
    convoys = _d(moved.get(_book.CARAVANS))
    kept = _d(moved.get(_book.EVENTS))
    return [EconomyAdvanced(from_day=last + 1, to_day=today, holders=_changed(book, moved, _book.HOLDERS),
                            households=_changed(book, moved, _book.HOUSEHOLDS),
                            treasuries=_changed(book, moved, _book.TREASURIES),
                            caravans=convoys if convoys != _d(book.get(_book.CARAVANS)) else None,
                            events=kept if kept != _d(book.get(_book.EVENTS)) else None,
                            contracts=_changed(book, moved, _book.CONTRACTS),
                            counters=_d(moved.get(_book.COUNTERS)), ledger=_d(moved.get(_book.LEDGER)),
                            notable=[_d(row) for row in _l(moved.get(_book.NOTABLE))])], []


__all__ = ["advance", "economy_day"]
