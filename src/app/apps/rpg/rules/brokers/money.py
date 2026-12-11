"""Money through a broker: the cut, what a broke payer owes, the reserve (guilds-and-fixers.md, section 10).

The invariant: what the client's account pays = what the hero keeps + the broker's cut. Who pays is the source's own
rule; the broker never pays a reward. The cut is taken from what was paid, read from the turn's ``PurseChanged`` for
the job's quest, never from the advertised amount, and written as the hero paying the broker's reserve.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import PurseChanged, StateChange

MOST_CUT = 30  # whole percent: the cut, and an open job's doubled cut, never above it (section 16)
UNCUT_SOURCES = frozenset({"wanted"})  # the crime rules pay these as today, and the broker takes nothing


def cut_percent(row: Mapping[str, Any], job: Mapping[str, Any]) -> int:
    """The broker's cut on a job in whole percent: doubled for an open job, at most 30; none on a wanted person, a
    test or a job taken at a trader's door."""
    if job.get("test") is True or _s(job.get("source")) in UNCUT_SOURCES or _s(job.get("route")) == "trader":
        return 0
    percent = int(row.get("cut") if isinstance(row.get("cut"), int) else 10)
    if job.get("open") is True:
        percent *= 2
    return max(0, min(MOST_CUT, percent))


def cut_of(simulation: Mapping[str, Any], row: Mapping[str, Any], job: Mapping[str, Any], paid: int) -> int:
    """``paid * cut // 100``: the cut on what was paid."""
    del simulation
    return max(0, int(paid)) * cut_percent(row, job) // 100


def paid_for(changes: Iterable[Any], quest_id: str) -> int:
    """What the job's quest was paid this turn: the positive ``PurseChanged`` naming it, less a deposit returned (a
    counterparty in the book's ``CONTRACTS`` part)."""
    from app.apps.rpg.foundation.state.coin_book import CONTRACTS

    total = 0
    for change in changes:
        if getattr(change, "type", "") != "purse_changed" or _s(getattr(change, "quest_id", "")) != quest_id:
            continue
        delta = int(getattr(change, "delta_copper", 0) or 0)
        counterparty = _s(getattr(change, "counterparty", ""))
        if delta <= 0 or counterparty.startswith(f"{CONTRACTS}:") or counterparty.startswith("contract:"):
            continue
        total += delta
    return total


def advertised(quest: Mapping[str, Any]) -> int:
    """The copper a quest row promises (its ``reward``), for what a payer still owes."""
    return int(_d(_d(quest.get("reward")).get("currency")).get("copper") or 0)


def owed_after(quest: Mapping[str, Any], paid: int) -> int:
    """What a payer still owes on a job with a ``payer`` (pressure, master, person, authored with a payer)."""
    if not _s(quest.get("payer")):
        return 0
    return max(0, advertised(quest) - int(paid))


def cut_change(simulation: Mapping[str, Any], row: Mapping[str, Any], job: Mapping[str, Any], cut: int
               ) -> list[StateChange]:
    """The hero paying the broker's reserve its cut, naming the job's quest."""
    from app.apps.rpg.rules.brokers.members import reserve_account
    from app.apps.rpg.rules.brokers.world import name

    if cut <= 0:
        return []
    return [PurseChanged(delta_copper=-cut, reason=f"{name(row)}'s cut",
                         counterparty=reserve_account(simulation, _s(row.get("id"))), quest_id=_s(job.get("quest_id")))]


__all__ = ["MOST_CUT", "advertised", "cut_change", "cut_of", "cut_percent", "owed_after", "paid_for"]
