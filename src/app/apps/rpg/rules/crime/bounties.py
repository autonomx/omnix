"""Bounties on the hero (docs/rpg/design/crime-and-law.md, section 11). Pure.

- **Posted** by the law's tick while the law has no open record, the first time one of these holds for its open
  identified offences that no earlier bounty covered: one is a killing; what is outstanding on them reaches 40 meals; a
  second one has been open 7 days; a second ``smuggling`` offence was identified. Never while the hero is in the cells,
  and never by a customs-only law.
- **The amount:** twice the fine due, at least 20 meals; a killing's, 100 meals; smuggling's, the goods' worth (at
  least 20 meals). Raised at most once: a killing identified later withdraws the smaller record (``raised``) and posts
  one of 100 meals.
- **The reserve** comes from the treasury of the settlement where the triggering offence was identified, by
  ``payer_for_place``'s rule; a broke council posts what it holds when that is at least 20 meals, else the bounty waits
  a day. With no economy the reward is minted when paid.
- **Closed** at the first detention (``closed_by_detention``: paid when hunters brought the hero in, else withdrawn
  ``detained``), and withdrawn ``cleared`` when the warrant returns to clear.
- **An escape** while a covered offence is open posts a new record at once, sized for every open offence.
- **A private bounty** (family.md, section 5): a person who swore a feud and can pay puts a price on the hero's head
  with no incident, under the record ``private:<avenger>`` (never one of the law's, which are its cases' laws): 40
  meals, or what their purse holds when that is at least 20 meals, from their own account (``person_account``). Hunters
  ride for it from the avenger's region; they bring no cells, so a fight with them is any fight. Withdrawn when the
  feud ends, the reserve going back to the avenger.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    BountyPaid, BountyPosted, BountyWithdrawn, OffenceIdentified, StateChange,
)
from app.apps.rpg.rules.crime import law as L

MIN_MEALS = 20
KILLING_MEALS = 100
OUTSTANDING_MEALS = 40
SECOND_OPEN_DAYS = 7
FINE_TIMES = 2


def _int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def open_record(simulation: Mapping[str, Any], law_id: str) -> dict[str, Any]:
    """The law's open bounty record, or {}."""
    record = L.bounty_record(simulation, law_id)
    return record if record.get("status") == LB.OPEN else {}


def open_records(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Every law's open record, by law."""
    return {law_id: record for law_id in sorted(_d(L.state(simulation).get(LB.BOUNTIES)))
            for record in [open_record(simulation, law_id)] if record}


def _kind(row: Mapping[str, Any]) -> str:
    return _s(row.get("kind"))


def _identified_day(row: Mapping[str, Any]) -> int:
    return _int(_d(row.get("identified")).get("day"))


def uncovered(simulation: Mapping[str, Any], law_id: str) -> list[dict[str, Any]]:
    """The law's open identified offences no bounty has covered, oldest first."""
    return [row for row in L.open_offences(simulation, law_id) if not _s(row.get("bounty"))]


def trigger(simulation: Mapping[str, Any], rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The uncovered offence that calls for a bounty, or {}: a killing; the one that brings what is outstanding to 40
    meals; a second one open 7 days; a second smuggling."""
    killing = next((row for row in rows if _kind(row) == "killing"), None)
    if killing:
        return dict(killing)
    meal = L.meal(simulation)
    total = 0
    for row in rows:
        total += LB.fine_outstanding(row)
        if total >= OUTSTANDING_MEALS * meal:
            return dict(row)
    if len(rows) >= 2 and L.today(simulation) - _identified_day(rows[1]) >= SECOND_OPEN_DAYS:
        return dict(rows[1])
    smuggling = [row for row in rows if _kind(row) == "smuggling"]
    if len(smuggling) >= 2:
        return dict(smuggling[1])
    return {}


def amount_for(simulation: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], *, smuggling: bool = False,
               extra_due: int = 0) -> int:
    """What a bounty for ``rows`` comes to (with ``extra_due`` owed on an offence not yet recorded)."""
    meal = L.meal(simulation)
    least = MIN_MEALS * meal
    if any(_kind(row) == "killing" for row in rows):
        return KILLING_MEALS * meal
    if smuggling:
        return max(least, sum(_int(row.get("value")) for row in rows if _kind(row) == "smuggling"))
    return max(least, FINE_TIMES * (L.fine_due(list(rows)) + extra_due))


def _reserve(simulation: Mapping[str, Any], place_id: str, amount: int) -> tuple[str, int] | None:
    """(the account the reserve comes from, what it reserves); None when a broke council must wait. "" is the world's
    mint (no economy, or a council that raises no tax)."""
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.livelihood import payer_for_place

    account, holds = payer_for_place(simulation, place_id, amount)
    if holds:
        return account, amount
    cash = _book.cash_of(market_trade.book_of(simulation), account)
    return (account, cash) if cash >= MIN_MEALS * L.meal(simulation) else None


def bounty_id(simulation: Mapping[str, Any], law_id: str) -> str:
    """``bounty:<law>:<day>:<n>``, n counting the law's postings that day."""
    day = L.today(simulation)
    seen = _int(_d(L.state(simulation).get(LB.SEQ)).get(f"{law_id}:{day}"))
    return f"bounty:{law_id}:{day}:{seen + 1}"


def _posted(simulation: Mapping[str, Any], law_id: str, amount: int, place_id: str, incident_ids: Sequence[str]
            ) -> list[StateChange]:
    reserved = _reserve(simulation, place_id, amount)
    if reserved is None:
        return []
    account, amount = reserved
    return [BountyPosted(law_id=law_id, bounty_id=bounty_id(simulation, law_id), amount=amount, from_account=account,
                         day=L.today(simulation), incident_ids=list(incident_ids))]


def _ids(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    return [_s(row.get("incident_id")) for row in rows if _s(row.get("incident_id"))]


def _may_post(simulation: Mapping[str, Any], law_id: str) -> bool:
    from app.apps.rpg.rules.crime.cells import held

    world = L.world_of(simulation)
    return (law_id in L.watch_laws(world) and not L.customs_only(simulation, L.group_of(law_id))
            and not held(simulation) and L.legal_status(simulation, law_id).warrant != "bailed")


def _group_name(simulation: Mapping[str, Any], law_id: str) -> str:
    group = L.group_of(law_id)
    row = _d(_d(L.world_of(simulation).get("factions")).get(group))
    return _s(row.get("name")) or "the law"


def _told(simulation: Mapping[str, Any], law_id: str, amount: int, *, raised: bool = False) -> str:
    from app.apps.rpg.rules.economy.trade import coins

    if raised:
        return f"Word goes round that {_group_name(simulation, law_id)} has raised the price on your head to " \
               f"{coins(amount, simulation)}."
    return f"Word goes round that {_group_name(simulation, law_id)} has put a price of {coins(amount, simulation)} " \
           "on your head."


def postings(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """The tick's bounty step for every law the hero has a record under: a record withdrawn when the warrant is clear,
    raised for a later killing, or posted when an uncovered offence calls for one."""
    changes: list[StateChange] = []
    lines: list[str] = []
    for law_id in L.laws_known(simulation):
        record = open_record(simulation, law_id)
        offences = L.open_offences(simulation, law_id)
        if record and not offences:
            changes.append(BountyWithdrawn(law_id=law_id, bounty_id=_s(record.get("bounty_id")), how="cleared"))
            continue
        if not _may_post(simulation, law_id):
            continue
        rows = uncovered(simulation, law_id)
        if record:
            killing = next((row for row in rows if _kind(row) == "killing"), None)
            amount = KILLING_MEALS * L.meal(simulation)
            if killing and _int(record.get("amount")) < amount:
                posted = _posted(simulation, law_id, amount, _s(killing.get("place_id")), _ids(offences))
                if posted:
                    changes += [BountyWithdrawn(law_id=law_id, bounty_id=_s(record.get("bounty_id")), how="raised"),
                                *posted]
                    lines.append(_told(simulation, law_id, posted[0].amount, raised=True))  # type: ignore[attr-defined]
            continue
        found = trigger(simulation, rows)
        if not found:
            continue
        amount = amount_for(simulation, rows, smuggling=_kind(found) == "smuggling")
        posted = _posted(simulation, law_id, amount, _s(found.get("place_id")), _ids(offences))
        if posted:
            changes += posted
            lines.append(_told(simulation, law_id, posted[0].amount))  # type: ignore[attr-defined]
    return changes, lines


def closed_by_detention(simulation: Mapping[str, Any], law_id: str, *, hunters: bool) -> list[StateChange]:
    """The open record closed as the cells take the hero: paid when hunters brought them in, else withdrawn
    ``detained``. [] when none is open."""
    record = open_record(simulation, law_id)
    if not record:
        return []
    if hunters:
        return [BountyPaid(law_id=law_id, bounty_id=_s(record.get("bounty_id")))]
    return [BountyWithdrawn(law_id=law_id, bounty_id=_s(record.get("bounty_id")), how="detained")]


def after_escape(simulation: Mapping[str, Any], law_id: str, pending: Sequence[StateChange], *, place_id: str
                 ) -> tuple[list[StateChange], list[str]]:
    """An escape while an offence a bounty covered is still open: a new record at once, sized for every open offence
    with the escape (``pending`` identifies it)."""
    offences = L.open_offences(simulation, law_id)
    if open_record(simulation, law_id) or not any(_s(row.get("bounty")) for row in offences):
        return [], []
    if law_id not in L.watch_laws(L.world_of(simulation)):
        return [], []
    escaped = [change for change in pending if isinstance(change, OffenceIdentified) and change.law_id == law_id]
    extra = sum(max(0, change.assessed - change.paid) for change in escaped)
    amount = amount_for(simulation, offences, extra_due=extra)
    posted = _posted(simulation, law_id, amount, place_id, [*_ids(offences), *(c.incident_id for c in escaped)])
    return posted, [_told(simulation, law_id, posted[0].amount)] if posted else []  # type: ignore[attr-defined]


PRIVATE = "private:"
PRIVATE_MEALS = 40


def private_law(avenger: str) -> str:
    return PRIVATE + avenger


def is_private(law_id: str) -> bool:
    return law_id.startswith(PRIVATE)


def private_posted(simulation: Mapping[str, Any], avenger: str) -> list[StateChange]:
    """The avenger's price on the hero's head, or [] when they can't pay 20 meals or one is already open."""
    from app.apps.rpg.rules.brokers.opportunities import person_account

    law_id = private_law(avenger)
    if open_record(simulation, law_id):
        return []
    account, cash = person_account(simulation, avenger)
    meal = L.meal(simulation)
    if not account or cash < MIN_MEALS * meal:
        return []
    return [BountyPosted(law_id=law_id, bounty_id=bounty_id(simulation, law_id),
                         amount=min(PRIVATE_MEALS * meal, cash), from_account=account, day=L.today(simulation))]


def private_withdrawn(simulation: Mapping[str, Any], avenger: str) -> list[StateChange]:
    """The avenger's open price withdrawn (the feud over), its reserve back to them; [] when none is open."""
    law_id = private_law(avenger)
    record = open_record(simulation, law_id)
    return [BountyWithdrawn(law_id=law_id, bounty_id=_s(record.get("bounty_id")), how="cleared")] if record else []


__all__ = ["FINE_TIMES", "KILLING_MEALS", "MIN_MEALS", "OUTSTANDING_MEALS", "PRIVATE", "PRIVATE_MEALS",
           "SECOND_OPEN_DAYS", "after_escape", "amount_for", "bounty_id", "closed_by_detention", "is_private",
           "open_record", "open_records", "postings", "private_law", "private_posted", "private_withdrawn", "trigger",
           "uncovered"]
