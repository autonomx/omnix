"""The rents and debts that fall due while days pass (docs/rpg/design/after-hollowmere-plan.md, section 2, Q-1154).

They are named before any time passes, and the hero says whether they are to be paid as they fall due. What is to be paid
is paid on the day before it would cost anything, as the hero pays it by hand: a rent in the town it is for, a debt whole
or not at all. For what is not to be paid, or can't be, the days stop once while it can still be seen to. Pure.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_str as _s, whole as _int
from app.apps.rpg.foundation.state.kinship import HERO
from app.apps.rpg.foundation.state.reads import person_name
from app.apps.rpg.rules.economy import credit, market_trade, property as holdings
from app.apps.rpg.rules.economy.livelihood import Outcome
from app.apps.rpg.rules.economy.trade import coins, purse

RENT, DEBT = "rent", "debt"
# What leaving a debt alone brings next, by its place in ``credit.LATE_STEPS``.
_THEN = ("interest runs on and they think less of you for it", "you get a notice", "you get a second notice",
         "they send collectors", "they take your coin, your trade goods and what property you hold")


@dataclass(frozen=True)
class Affair:
    """A rent or a debt: what ``copper`` it asks, and the ``day`` its next consequence comes if it isn't paid.
    ``gravity``: how far along a debt is, so that each step on is a new reason to stop."""

    kind: str
    id: str
    name: str
    copper: int
    day: int
    gravity: int = 0
    overdue: bool = False

    @property
    def key(self) -> tuple[str, str]:
        return self.kind, self.id


def affairs(simulation: Mapping[str, Any], until: int, *, overdue: bool = False) -> list[Affair]:
    """What has its next consequence by the day ``until``, soonest first; with ``overdue``, a debt that is late already
    too, whenever its next notice comes."""
    if not market_trade.active(simulation):
        return []
    today, week = market_trade.today(simulation), market_trade.week(simulation)
    rows = [Affair(RENT, key, holdings.title(simulation, row), holdings.rent_of(simulation, row), _int(row.get("paid_to")))
            for key, row in holdings.holdings(simulation).items()
            if _s(row.get("state")) == holdings.HELD and _s(row.get("tenure")) == holdings.RENT]
    for key, row in credit.loans(simulation).items():
        step = credit.next_step(row)
        if step and _s(row.get("state")) == credit.OPEN and _s(row.get("borrower")) == HERO:
            rows.append(Affair(DEBT, key, person_name(simulation, _s(row.get("lender_id"))) or "the town",
                               credit.owed_now(row, today, week)[0], step[1], step[0], overdue=bool(_s(row.get("told")))))
    return sorted((row for row in rows if row.day <= until or (overdue and row.overdue)),
                  key=lambda row: (row.day, row.kind, row.id))


def paid(simulation: Mapping[str, Any], affair: Affair) -> Outcome:
    """The hero paying it, as things stand in ``simulation``; refused with why where they can't."""
    return (holdings.rent_again if affair.kind == RENT else credit.repaid_in_full)(simulation, affair.id)


def why_not(views: Iterable[Mapping[str, Any]], affair: Affair, *, spent: int = 0) -> str:
    """Why it can't be paid at any of these hours of a day ("" when it can at one), with ``spent`` coin meant for others
    before it."""
    why = ""
    for view in views:
        tried = paid(view, affair)
        if tried.refused:
            why = why or " ".join(tried.lines)
        elif purse(view) - spent < affair.copper:
            why = why or f"There isn't coin for that as well: you have {coins(purse(view), view)}."
        else:
            return ""
    return why or "It can't be paid from here."


def said(simulation: Mapping[str, Any], affair: Affair) -> str:
    """The affair with what it asks: "the rent on your house in Dunmere (12 silver), paid until the end of day 6"."""
    copper = coins(affair.copper, simulation)
    if affair.kind == RENT:
        return f"the rent on {affair.name} ({copper}), paid until the end of day {affair.day}"
    if affair.overdue:
        return f"your debt to {affair.name} ({copper}), overdue"
    return f"your debt to {affair.name} ({copper}), due on day {affair.day + 1}"


def left_alone(affair: Affair) -> str:
    """What happens if it isn't paid: said when the days stop for it, and again as they go on."""
    if affair.kind == RENT:
        return f"unpaid, you give up {affair.name} as day {affair.day + 1} begins"
    return f"unpaid, on day {affair.day + 1} {_THEN[min(affair.gravity, len(_THEN) - 1)]}"


__all__ = ["DEBT", "RENT", "Affair", "affairs", "left_alone", "paid", "said", "why_not"]
