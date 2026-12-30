"""What the hero must pay soon (docs/rpg/design/after-hollowmere-plan.md, 3, rule 7).

A meal bought without being asked for never makes one of these payments unaffordable. Each is reckoned by the rule that
charges it, never by an estimate beside it; a new kind of payment gets its own ``..._due`` there and joins ``DUES``.
What may yet be earned isn't counted: nobody can say when. Pure: it reads the campaign.
"""
from __future__ import annotations

from typing import Any, Mapping, Protocol

from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.carrying import keep_due
from app.apps.rpg.rules.economy.credit import debts_due
from app.apps.rpg.rules.economy.property import holdings_due
from app.apps.rpg.rules.family.home import family_due
from app.apps.rpg.rules.party.upkeep import wages_due

SOON_DAYS = 7


class Due(Protocol):
    def __call__(self, simulation: Mapping[str, Any], *, today: int, until: int) -> int: ...


# Every payment the hero must make, by the word a line calls it, the ones they'd think of first before the others.
DUES: tuple[tuple[str, Due], ...] = (
    ("your hirelings' wages", wages_due), ("the household's week", family_due), ("your debts", debts_due),
    ("your rent and upkeep", holdings_due), ("the keep of your animals and rides", keep_due))


def looked_to(simulation: Mapping[str, Any]) -> tuple[int, int]:
    """Today, and the last day looked to: the end of the world's week, or seven days on, whichever is later. So each
    payment made weekly falls at least once within them."""
    today, week = market_trade.today(simulation), max(1, market_trade.week(simulation))
    return today, max(today + SOON_DAYS, (today // week + 1) * week)


def dues(simulation: Mapping[str, Any]) -> list[tuple[str, int]]:
    """What must be paid soon, each by its word, in copper; only those that ask for something."""
    today, until = looked_to(simulation)
    asked = [(word, due(simulation, today=today, until=until)) for word, due in DUES]
    return [(word, copper) for word, copper in asked if copper > 0]


__all__ = ["DUES", "SOON_DAYS", "dues", "looked_to"]
