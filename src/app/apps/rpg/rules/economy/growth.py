"""How a settlement grows and shrinks (docs/rpg/design/building-and-places.md, section 10.5).

A settlement's households drift by a fiftieth a season at most, between 0.7 and 1.3 of what the world wrote. The book
keeps ``growth.<settlement>``: ``{k, met, paid, days}``, its size in thousandths of the world's and, of the season under
way, the days counted, those its staples were met and those its wages were paid. The economy's day counts them
(``Growth``, a part of ``world._Day``) and judges at the end of a season's last day; ``with_growth`` lays the size over
the economy's model, always from what ``derive`` worked out and never from yesterday's, so roundings don't add up. Who
comes brings coin from beyond the map and who leaves takes some there, both counted in the ledger. A
settlement's ``size``, what its market takes, its prices and its people stay as they are. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.seasons import calendar_figures, day_of_year_for, season_on
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules.economy import events as _events
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy.households import Dealer, Local, figures
from app.apps.rpg.rules.economy.markets import MAKER, RETAIL
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.rules.economy.day_parts import DayPart

LEAST_K, MOST_K = 700, 1300  # of the households the world wrote
STEP_K = 20  # a season's, at the normal pace of the Settlements develop setting
WELL_K = 900  # of the season's days with the staples met, and with the wages paid, to grow
SHORT_K = 500  # fewer days than this with the staples met, and people leave
PAID_K = 900  # of a settlement's places of work staffed: a day its wages were paid
GRAVE_K = 800  # what is made during a plague that makes people leave, at most (a grave outbreak's, or a pressure's)


# -- over the economy's model --------------------------------------------------------------------------------------


def sizes(book: Mapping[str, Any]) -> dict[str, int]:
    """The settlements that are no longer the size the world wrote, each in thousandths of it."""
    found = {sid: _int(_d(row).get("k"), F.K) for sid, row in sorted(_d(book.get(_book.GROWTH)).items())}
    return {sid: max(LEAST_K, min(MOST_K, k)) for sid, k in found.items() if k != F.K}


def with_growth(book: Mapping[str, Any], model: Mapping[str, Any]) -> Mapping[str, Any]:
    """The economy's model as ``derive`` made it, with each settlement at the size it has come to; the same object where
    none has changed."""
    settlements = _d(model.get("settlements"))
    grown = {sid: k for sid, k in sizes(book).items() if sid in settlements}
    if not grown:
        return model
    local: dict[str, dict[str, dict[str, Any]]] = {sid: {} for sid in grown}
    for holder, row in sorted(_d(model.get("holders")).items()):
        if _s(_d(row).get("settlement")) in local and _s(_d(row).get("kind")) in (RETAIL, MAKER):
            local[_s(row["settlement"])][holder] = row
    places, holders = {}, {}
    for sid, k in grown.items():
        places[sid], changed = _resized(_d(settlements[sid]), local[sid], _d(model.get("goods")), k)
        holders.update(changed)
    return {**model, "settlements": {**settlements, **places}, "holders": {**_d(model.get("holders")), **holders}}


def _resized(place: dict[str, Any], holders: Mapping[str, dict[str, Any]], goods: Mapping[str, Any], k: int
             ) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """A settlement and its holders at ``k`` thousandths of its households."""
    base = max(1, _int(place.get("households"), 1))
    now = max(1, F.half_up(base * k, F.K))
    retail = {holder: Dealer(tuple(map(_s, _l(row.get("deals")))), _int(row.get("margin_k"), F.MARGIN_K))
              for holder, row in holders.items() if _s(row.get("kind")) == RETAIL}
    makers = {holder: _s(row.get("makes")) for holder, row in holders.items() if _s(row.get("kind")) == MAKER}
    accept = {group: list(keys) for group, keys in sorted(_d(place.get("accept")).items())}
    local = Local(_s(place.get("size")), max(1, _int(place.get("wage_k"), 1)), _int(place.get("tax_k")) > 0, accept,
                  {group: _int(amount) // base for group, amount in _d(place.get("demand_k")).items()}, goods, retail)
    made = {good: _int(holders[holder].get("output_k")) for holder, good in makers.items()}
    # What is dug or felled goes by the settlement's size, and what is grown or made by its households.
    more = {good: F.half_up(out * now, base) if _s(_d(goods.get(good)).get("group")) in (*F.STAPLES, *F.TOWN_WARES)
            else out for good, out in made.items()}
    was, new = figures(local, base, made), figures(local, now, more)

    def moved(row: dict[str, Any], old: Mapping[str, Any], to: Mapping[str, Any]) -> dict[str, Any]:
        out = {**row, **{name: _moved(row.get(name), old[name], to[name], now, base) for name in to if name in row}}
        if "working" in out:  # what it keeps beside for a shelf of its own (``Dealer.shelf``) isn't the town's
            out["working"] = max(0, _int(row["working"]) + to["working"] - old["working"])
        return out

    return moved(place, was.place, new.place), {
        **{holder: moved(holders[holder], was.retail[holder], new.retail[holder]) for holder in retail},
        **{holder: moved(holders[holder], was.makers[good], new.makers[good]) for holder, good in makers.items()}}


def _moved(kept: Any, was: Any, now: Any, households: int, base: int) -> Any:
    """A figure at the new size: what is worked out for it where the kept one is what is worked out for the old; else
    (a figure cut to the labour there was, or written by an older rule) the kept one in proportion."""
    if isinstance(now, Mapping):
        return {key: _moved(value, _d(was).get(key), now[key], households, base) if key in now else value
                for key, value in _d(kept).items()}
    if kept == was:
        return now
    return kept if now == was else F.half_up(_int(kept) * households, base)


# -- the economy's day ----------------------------------------------------------------------------------------------


def season_ends(day: int, model: Mapping[str, Any]) -> bool:
    """Whether ``day`` is a season's last; the year's, in a world with one season."""
    if season_on(day + 1, model) != season_on(day, model):
        return True
    calendar = calendar_figures(model)
    year = {"days_per_year": calendar["days_per_year"], "opening_day": calendar["opening_day"]}
    return day_of_year_for(day + 1, **year)[0] != day_of_year_for(day, **year)[0]


def season_begins(day: int, model: Mapping[str, Any]) -> int:
    """The first day of the season ``day`` is in; never before day 0."""
    while day > 0 and not season_ends(day - 1, model):
        day -= 1
    return max(0, day)


def spans(first: int, last: int, model: Mapping[str, Any], *, daily: bool, growing: bool) -> list[tuple[int, int]]:
    """The days ``first`` to ``last`` in the runs one model holds for: a day each while a public work is under way, else
    up to the end of each season, when settlements may change."""
    out: list[tuple[int, int]] = []
    start = first
    for day in range(first, last + 1):
        if day == last or daily or (growing and season_ends(day, model)):
            out.append((start, day))
            start = day + 1
    return out


class Growth(DayPart):
    """Mixed into the economy's day, which has the accounts, the profiles and the holders by market."""

    def grow(self, day: int, staffed: Mapping[str, Mapping[str, tuple[int, int]]],
             met: Mapping[str, Mapping[str, tuple[int, int]]]) -> None:
        """Count the day of each settlement and, at the end of a season, judge how it went."""
        if self.grounds.develop_k <= 0:
            return
        kept = _d(self.book.get(_book.GROWTH))
        ends = season_ends(day, self.model)
        length = day - season_begins(day, self.model) + 1 if ends else 0
        for market in sorted(self.places):
            if not self._row(_book.households_of(market)):
                continue
            had = _d(kept.get(market))
            k, days = _int(had.get("k"), F.K), _int(had.get("days")) + 1
            fed = _int(had.get("met")) + self._fed(met.get(market) or {})
            paid = _int(had.get("paid")) + self._paid(market, staffed.get(market) or {})
            if ends:
                if 2 * days >= length:  # a campaign that began late in the season is judged by its next
                    was, k = k, self._judged(market, k, fed * F.K // days, paid * F.K // days, day)
                    self._carried(market, was, k)
                fed = paid = days = 0
            kept[market] = {"k": k, "met": fed, "paid": paid, "days": days}
        if kept:
            self.book[_book.GROWTH] = kept

    def _fed(self, met: Mapping[str, tuple[int, int]]) -> bool:
        return all(bought * F.K >= units * F.SHORTAGE_MET_K for group, (units, bought) in met.items()
                   if group in F.STAPLES)

    def _paid(self, market: str, staffed: Mapping[str, tuple[int, int]]) -> bool:
        place = _d(self.places.get(market))
        wanted = _int(place.get("guards")) + sum(max(0, _int(self.profiles[holder].get("positions")))
                                                 for holder in self.by_market.get(market, []))
        hands = sum(count for count, _ in staffed.values())
        return hands * F.K >= min(wanted, _int(place.get("households"))) * PAID_K

    def _judged(self, market: str, k: int, fed_k: int, paid_k: int, day: int) -> int:
        step = STEP_K * self.grounds.develop_k // 100
        if market in self.grounds.losing or fed_k < SHORT_K or self._plagued(market, day):
            return max(LEAST_K, k - step)
        if fed_k >= WELL_K and paid_k >= WELL_K and market not in self.grounds.full:
            return min(MOST_K, k + step)
        return k

    def _carried(self, market: str, was: int, now: int) -> None:
        """Whoever comes brings what as many had when the world began, in their purses and in the trades they own; who
        leaves takes an equal part of what the people there hold. Without it a town that grew would spend the same coin
        thinner, until one bad harvest left it unable to buy its own bread."""
        people = _book.households_of(market)
        if now < was:
            self.out(people, _int(self._row(people).get(_book.CASH)) * (was - now) // was)
        elif now > was:
            begun = _int(_d(self.places.get(market)).get("start_cash")) + sum(
                _int(self.profiles[holder].get("working")) for holder in self.by_market.get(market, [])
                if self.profiles[holder].get("kind") in (RETAIL, MAKER))
            self.into(people, begun * (now - was) // was)

    def _plagued(self, market: str, day: int) -> bool:
        """Whether a grave plague is there, or was in the season's last weeks (as long as the book keeps an event)."""
        since = season_begins(day, self.model)
        return any(_s(row.get("kind")) == "plague" and _int(row.get("start")) <= day and _int(row.get("end")) >= since
                   and _int(_d(_d(row.get("figures")).get("output")).get(_events.ALL), GRAVE_K) <= GRAVE_K
                   and _events.covers(self.model, row, market)
                   for row in map(_d, _d(self.book.get(_book.EVENTS)).values()))


__all__ = ["Growth", "LEAST_K", "MOST_K", "PAID_K", "SHORT_K", "STEP_K", "WELL_K", "season_begins", "season_ends",
           "sizes", "spans", "with_growth"]
