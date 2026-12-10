"""Prices of market goods (docs/rpg/design/world-economy.md, section 9), in integers.

The reference price of a definition in a market is its base price times the supply factor, read from the market's
retail sum (``held``): ``clamp(isqrt(target / held), 0.6, 3.0)``, kept in thousandths, so the reference is in
thousandths of the smallest unit. An ask adds the holder's margin and is rounded once; a bid is the wholesale share.
The hero trades at the margin: each unit bought is priced with that unit already gone, each unit sold with it already
added, so buying and selling straight back always loses the spread; and after every discount the hero's ask is never
below 1.05 times the best bid here for the same unit.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules.economy import figures as F

RETAILERS = ("retail",)  # holders whose counts make a market's supply, with caravan owners' unsold loads (``sellers``)


def profile(model: Mapping[str, Any], book: Mapping[str, Any], holder: str) -> dict[str, Any]:
    """A holder's profile: the world model's, else the one its record keeps (a made seller, opened later)."""
    return _d(_d(model.get("holders")).get(holder)) or _d(_book.record(book, holder).get("profile"))


def count_of(book: Mapping[str, Any], holder: str, market: str, definition: str) -> int:
    value = _d(_d(_book.record(book, holder).get(_book.COUNTS)).get(market)).get(definition)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def retail_holders(model: Mapping[str, Any], market: str, definition: str) -> list[str]:
    """The retail holders of a market dealing in ``definition``, by id (bytewise)."""
    return sorted(holder for holder, row in _d(model.get("holders")).items()
                  if _s(_d(row).get("kind")) in RETAILERS and _s(_d(row).get("settlement")) == market
                  and definition in (_d(row).get("deals") or ()))


def sellers(model: Mapping[str, Any], book: Mapping[str, Any], market: str, definition: str) -> list[str]:
    """Who sells ``definition`` here: the market's retail holders (a business the hero owns here among them, its
    profile in the book), and any holder from elsewhere keeping stock of it here (a caravan's unsold load, section 5),
    by id."""
    own = retail_holders(model, market, definition)
    others = []
    for holder in _d(book.get(_book.HOLDERS)):
        row = profile(model, book, holder)
        if holder in own or _s(row.get("kind")) not in RETAILERS:
            continue
        if (definition in (row.get("deals") or ()) if _s(row.get("settlement")) == market
                else count_of(book, holder, market, definition) > 0):
            others.append(holder)
    return sorted([*own, *others])


def held(model: Mapping[str, Any], book: Mapping[str, Any], market: str, definition: str) -> int:
    """The market's supply of ``definition``: its sellers' counts."""
    return sum(count_of(book, holder, market, definition) for holder in sellers(model, book, market, definition))


def target(model: Mapping[str, Any], market: str, definition: str) -> int:
    return max(1, int(_d(_d(_d(model.get("settlements")).get(market)).get("targets")).get(definition) or 1))


def base(model: Mapping[str, Any], definition: str) -> int:
    return max(1, int(_d(_d(model.get("goods")).get(definition)).get("base") or 1))


def factor(model: Mapping[str, Any], market: str, definition: str, supply: int) -> int:
    """The supply factor, in thousandths, at ``supply`` units held, within the Trade margins setting's bounds."""
    bounds = model.get("margins")
    least, most = (bounds[0], bounds[1]) if isinstance(bounds, (list, tuple)) and len(bounds) == 2 else (
        F.FACTOR_MIN_K, F.FACTOR_MAX_K)
    return F.factor_k(target(model, market, definition), supply, least, most)


def reference(model: Mapping[str, Any], market: str, definition: str, supply: int) -> int:
    """The reference price of one unit at ``supply`` held, in thousandths of the smallest unit."""
    return base(model, definition) * factor(model, market, definition, supply)


def margin(model: Mapping[str, Any], book: Mapping[str, Any], holder: str) -> int:
    value = profile(model, book, holder).get("margin_k")
    return value if isinstance(value, int) and not isinstance(value, bool) else F.MARGIN_K


def ask(reference_k: int, margin_k: int, quantity: int) -> int:
    """What ``quantity`` units cost at one reference price (a holder's effective ask, pre-tax = gross in phase 2)."""
    return F.half_up(reference_k * (F.K + margin_k) * quantity, F.K * F.K)


def bid(reference_k: int, quantity: int) -> int:
    """What a holder pays for ``quantity`` units at one reference price: the wholesale share."""
    return F.half_up(reference_k * F.WHOLESALE_K * quantity, F.K * F.K)


def hero_buys(model: Mapping[str, Any], book: Mapping[str, Any], market: str, definition: str, holder: str,
              quantity: int, discount_k: int = F.K) -> int:
    """What the hero pays ``holder`` for ``quantity`` units, unit by unit at the margin, after ``discount_k`` (trust,
    a haggle, the Prices setting, a consequence: thousandths of the price), floored at 1.05 times the bid for each
    unit as it would be sold back alone (rounded as a sale is), so no bulk buy sold back unit by unit pays."""
    supply = held(model, book, market, definition)
    rate = margin(model, book, holder)
    asked = floor = 0
    for unit in range(1, quantity + 1):
        asked += reference(model, market, definition, supply - unit) * (F.K + rate)
        sold_back = bid(reference(model, market, definition, supply - unit + 1), 1)
        floor += -(-sold_back * F.FLOOR_OVER_BID_K // F.K)
    priced = F.half_up(asked * max(0, discount_k), F.K * F.K * F.K)
    return max(priced, floor)


def hero_sells(model: Mapping[str, Any], book: Mapping[str, Any], market: str, definition: str, quantity: int,
               already: int = 0) -> int:
    """What a holder here pays the hero for ``quantity`` units, unit by unit at the margin (the bid); ``already``,
    units of it the same turn sold here before (the book not yet showing them), or less than none for units the book
    counts in the supply that are the ones being sold (a stall's own stock)."""
    supply = max(0, held(model, book, market, definition) + already)
    paid = sum(reference(model, market, definition, supply + unit) * F.WHOLESALE_K for unit in range(1, quantity + 1))
    return F.half_up(paid, F.K * F.K)


def most_within(cost: Callable[[int], int], upper: int, budget: int) -> int:
    """The most units, at most ``upper``, whose ``cost`` (rising with the units) is within ``budget``: by halving, so
    a long load is priced a few times, not once for each unit it drops."""
    low, high = 0, max(0, upper)
    while low < high:
        middle = (low + high + 1) // 2
        if cost(middle) <= budget:
            low = middle
        else:
            high = middle - 1
    return low


def fewest_covering(cost: Callable[[int], int], upper: int, owed: int) -> int:
    """The fewest units, at most ``upper``, whose ``cost`` (rising with the units) covers ``owed``; ``upper`` when none
    does."""
    return min(max(0, upper), most_within(cost, upper, owed - 1) + 1)


def best_bid(model: Mapping[str, Any], book: Mapping[str, Any], market: str, definition: str) -> int:
    """The best price any holder here would pay the hero for one unit, within its cash."""
    one = hero_sells(model, book, market, definition, 1)
    return one if any(_book.cash_of(book, holder) >= one for holder in retail_holders(model, market, definition)) else 0


def cheapest(model: Mapping[str, Any], book: Mapping[str, Any], market: str, definitions: list[str] | tuple[str, ...],
             *, supply: Mapping[str, int] | None = None, exclude: str = "") -> tuple[str, str, int] | None:
    """The lowest effective ask for one unit among ``definitions`` here, from holders with stock: (definition, holder,
    reference in thousandths); equal asks by the definitions' order, then by holder id. ``supply`` holds the step's
    references (section 8); ``exclude`` a holder that is buying."""
    best: tuple[int, int, str, str, int] | None = None
    for index, definition in enumerate(definitions):
        at = (supply or {}).get(definition)
        reference_k = reference(model, market, definition, held(model, book, market, definition) if at is None else at)
        for holder in sellers(model, book, market, definition):
            if holder == exclude or count_of(book, holder, market, definition) <= 0:
                continue
            key = (ask(reference_k, margin(model, book, holder), F.K), index, holder, definition, reference_k)
            if best is None or key[:3] < best[:3]:
                best = key
    return (best[3], best[2], best[4]) if best else None


__all__ = ["RETAILERS", "ask", "base", "best_bid", "bid", "cheapest", "count_of", "factor", "held", "hero_buys",
           "fewest_covering", "hero_sells", "margin", "most_within", "profile", "reference", "retail_holders", "sellers", "target"]
