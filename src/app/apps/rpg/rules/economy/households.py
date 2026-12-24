"""What of a settlement's economy goes by its number of households (docs/rpg/design/building-and-places.md, 10.5).

``figures`` is the one place it is worked out: ``markets.derive`` asks it at launch for the households the world wrote,
and ``growth.with_growth`` again for the households a settlement has since come to. Everything else of a settlement, what
its market takes, a household's day, its wage, who deals in what and at what margin, is given to it as ``Local``. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.rules.economy import figures as F


@dataclass(frozen=True)
class Dealer:
    """A retail holder: the goods it deals in, its margin, and what it keeps in cash beside for its own shelf."""

    deals: tuple[str, ...]
    margin_k: int
    shelf: int = 0


@dataclass(frozen=True)
class Local:
    """A settlement but for its number of households. ``use``: a household's day of each group it buys, in thousandths
    of a unit; ``accept``: each group's goods; ``goods``: each good's ``group`` and ``base``."""

    size: str
    wage_k: int
    taxed: bool
    accept: Mapping[str, list[str]]
    use: Mapping[str, int]
    goods: Mapping[str, Mapping[str, Any]]
    retail: Mapping[str, Dealer] = field(default_factory=dict)


@dataclass(frozen=True)
class Figures:
    """The settlement's own figures, its retail holders' by id and its makers' by the good they make."""

    place: dict[str, Any]
    retail: dict[str, dict[str, Any]]
    makers: dict[str, dict[str, Any]]


def split(amount: int, keys: list[str]) -> dict[str, int]:
    """``amount`` shared equally over ``keys``, the units left by rounding down one at a time in key order."""
    if not keys:
        return {}
    each, left = divmod(amount, len(keys))
    return {key: each + (1 if index < left else 0) for index, key in enumerate(sorted(keys))}


def figures(local: Local, households: int, output_k: Mapping[str, int]) -> Figures:
    """What a settlement of ``households`` wants, stocks and employs; ``output_k``: what is made there a day of each
    good, in thousandths of a unit."""
    goods, wage_k = local.goods, local.wage_k
    demand = {group: households * use for group, use in local.use.items()}
    share_k: dict[str, int] = {}  # each definition's share of local daily demand, in thousandths of a unit
    for group, keys in local.accept.items():
        share_k.update(split(demand.get(group, 0), list(keys)))
    targets = {key: max(1, F.BUFFER_DAYS * (share_k.get(key) or output_k.get(key, 0)) // F.K)
               for keys in local.accept.values() for key in keys}
    capacity = {group: max(F.STORAGE_FLOOR[local.size], F.STORAGE_TARGETS * sum(targets[key] for key in keys))
                for group, keys in local.accept.items()}
    shares: dict[str, dict[str, int]] = {holder: {} for holder in local.retail}
    for key, target in targets.items():
        dealing = [holder for holder, dealer in local.retail.items() if key in dealer.deals]
        for holder, part in split(target, dealing).items():
            shares[holder][key] = part
    retail: dict[str, dict[str, Any]] = {}
    for holder, dealer in local.retail.items():
        spread = sum(share_k.get(key, 0) * shares[holder].get(key, 0) // max(1, targets[key])
                     * goods[key]["base"] * (F.K + dealer.margin_k - F.WHOLESALE_K) // F.K for key in dealer.deals)
        retail[holder] = {"share": dict(sorted(shares[holder].items())),
                          "positions": spread * F.WAGE_SHARE_K // (F.K * wage_k)}
    makers: dict[str, dict[str, Any]] = {}
    for key, out in sorted(output_k.items()):
        added = min(out, share_k.get(key, 0)) * goods[key]["base"] * F.WHOLESALE_K // F.K
        makers[key] = {"output_k": out, "positions": added * F.WAGE_SHARE_K // (F.K * wage_k)}
    _within_pool(retail, makers, {key for key in makers if goods[key]["group"] in F.STAPLES}, households)
    for holder, row in retail.items():
        stock_worth = sum(part * goods[key]["base"] * F.WHOLESALE_K for key, part in row["share"].items())
        row["working"] = _wages(row, wage_k) + F.half_up(stock_worth, F.K) + local.retail[holder].shelf
    for row in makers.values():
        row["working"] = _wages(row, wage_k)
    # The treasury's watch and clerks, where it levies a tax (section 12): paid from what it raises.
    guards = households * F.GUARDS_K // F.K if local.taxed else 0
    bill = (sum(row["positions"] for row in [*retail.values(), *makers.values()]) + guards) * wage_k
    return Figures({"households": households, "guards": guards,
                    "start_cash": F.half_up(F.HOUSEHOLD_START_DAYS * bill, F.K), "demand_k": dict(sorted(demand.items())),
                    "shares_k": dict(sorted(share_k.items())), "targets": dict(sorted(targets.items())),
                    "capacity": dict(sorted(capacity.items()))}, retail, makers)


def _wages(row: Mapping[str, Any], wage_k: int) -> int:
    return F.half_up(F.WORKING_DAYS * row["positions"] * wage_k, F.K)


def _within_pool(retail: dict[str, dict[str, Any]], makers: dict[str, dict[str, Any]], staples: set[str],
                 households: int) -> None:
    """The labour invariant (section 6): the positions a market's derived holders need are at most 0.8 of its pool.
    Over it, every holder but the staple makers gives up positions in proportion (and a maker its output with them),
    rounded down; the staples' floor wins over the ceiling."""
    ceiling = households * F.LABOUR_CEILING_K // F.K
    kept = sum(row["positions"] for key, row in makers.items() if key in staples)
    giving = [*retail.values(), *(row for key, row in makers.items() if key not in staples)]
    others = sum(row["positions"] for row in giving)
    if kept + others <= ceiling or not others:
        return
    room = max(0, ceiling - kept)
    for row in giving:
        before = row["positions"]
        row["positions"] = before * room // others
        if "output_k" in row and before:
            row["output_k"] = row["output_k"] * row["positions"] // before


__all__ = ["Dealer", "Figures", "Local", "figures", "split"]
