"""The world economy's accounts as the reducer keeps them (docs/rpg/design/world-economy.md, sections 4 and 23).

Every coin in the world sits in an account: the hero's purse, a holder's cash, a market's households', a treasury's,
a caravan's travel purse.
An ordinary transaction moves coin from one account to another; only the named sources (``mint:<source>``) make it
and only the named sinks (``sink:<name>``) destroy it, and trade beyond the map crosses to and from ``outside``. The
ledger counts each of those, so ``world coin = base + minted - sunk + in - out`` holds exactly at every moment.

Pure helpers over the ``world_economy`` section (``access.world_economy_of``). They never change what they are
given: each returns a new section that shares every record it did not touch.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

HERO = "hero"
OUTSIDE = "outside"
DIFF = "diff"  # a purse change read from a document's difference, for display (``extract.py``): never in the ledger
MINT = "mint:"
SINK = "sink:"
UNACCOUNTED = "unaccounted"  # an account the economy doesn't know: counted, so the equation still holds

# The section's parts (named once, here and in ``access.py``).
LAST_DAY = "last_day"
HOLDERS = "holders"
HOUSEHOLDS = "households"
TREASURIES = "treasuries"
CARAVANS = "caravans"  # a caravan's account is its travel purse (section 10)
CONTRACTS = "contracts"  # a hauling contract's account holds the hero's deposit (section 13)
WORK = "work"  # the hours the hero worked today, by employer (section 13)
COUNTERS = "counters"
LEDGER = "ledger"
LEDGER_TRIPS = "caravans"  # the ledger's count of caravans' fates (rules/economy/caravans.TRIPS)
LOSSES_KEPT_DAYS = 60  # how long an owner remembers a caravan lost (rules/economy/figures.WILL_MEMORY_DAYS)
NOTABLE = "notable"
EVENTS = "events"  # the economic events under way, scheduled and lately ended (section 11)
LICENCES = "licences"  # the markets whose licence the hero holds (section 12)
LOANS = "loans"  # the debts the hero owes or is owed, by loan (section 18): records, not accounts
HOLDINGS = "holdings"  # the hero's rented and owned property and stakes (section 19): records, not accounts
LAW = "law"  # the hero's offences and the bounties on them, by the law's scope (section 15): records, not accounts
BOUNTY_RESERVES = "bounty_reserves"  # a posted bounty's reserve, ``bounty:<id>`` (crime-and-law.md, 0c)
STRONGBOXES = "strongboxes"  # a strongbox's coin, ``strongbox:<place>`` (crime-and-law.md, 0c and 6)
# A broker's reserve, ``reserve:<broker id>`` (guilds-and-fixers.md, 10): its cuts and joining fees, never a faction's
# treasury, so ``factions_spend`` and the markets' days never reach it.
BROKER_RESERVES = "broker_reserves"
WORKS = "works"  # a building work's account, ``work:<settlement>:<n>`` (building-and-places.md, 6.3)
WORK_PREFIX = "work:"
WORKS_OPENED = "works_opened"  # how many works this campaign has opened, so each has a number of its own
GROWTH = "growth"  # a settlement's size in thousandths of the world's, and its season's days so far (building, 10.5)
SURPLUS = "surplus"  # a council's surplus over about thirty days, by settlement (building-and-places.md, 10.2)
POTS = "pots"  # an undertaking's coin, ``pot:<id>`` (undertakings.md, section 6)
POT_PREFIX = "pot:"
RESERVE_PREFIX = "reserve:"
ACCOUNT_PARTS = (HOLDERS, HOUSEHOLDS, TREASURIES, CARAVANS, CONTRACTS, BOUNTY_RESERVES, STRONGBOXES, BROKER_RESERVES,
                 POTS, WORKS)
BOUNTY_PREFIX = "bounty:"
STRONGBOX_PREFIX = "strongbox:"
HOUSEHOLDS_PREFIX = "households:"
TREASURY_PREFIX = "treasury:"
DUES_PREFIX = "dues:"  # a settlement's dues escrow, in ``treasuries`` (politics.md, section 13)
WORLD_START = "mint:world_start"  # a polity's world-start subsidy, minted once at the campaign's start (section 13)

# A treasury's record, where politics asks for them (politics.md, section 13).
POLITY = "polity"  # a polity's treasury: kept from ``factions_spend``
TAX_TODAY = "tax_today"  # the market tax taken since the last escrow, kept only where dues are owed
DUES = "dues"  # where its dues go: ``{"to": account, "share_k": thousandths}``
DUES_OWED = "dues_owed"  # the escrow it couldn't cover, moved first at the next escrow
ACCRUED_DUES = "accrued"  # on an escrow account: what was set apart since its last payment
OBLIGATIONS = "obligations"  # the ledger's results of politics' obligations, by ``<day>:<id>``
MARKET_TAX = "the market tax"  # a transfer's ``why`` when it carries the market tax (market_trade.taxed)

# A holder's record.
CASH = "cash"
COUNTS = "counts"  # {market: {definition: count}}
ACCRUED = "accrued"  # making remainders, in thousandths, by definition
SPOILING = "spoiling"  # spoilage remainders, in thousandths, by definition
KEEPS = "keeps"  # the provisions stall's draw remainders, in thousandths, by group

# The ledger's totals.
BASE, MINTED, SUNK, IN, OUT, MOVED, DAYS = "base", "minted", "sunk", "in", "out", "moved", "days"


class BookRefused(ValueError):
    """A move the book cannot make: an account paying more than it holds, a count below none."""


def _d(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _int(value: Any) -> int:
    return int(value) if isinstance(value, int) and not isinstance(value, bool) else 0


def is_named(account: str) -> bool:
    """A source, a sink or the world beyond the map: no account, a line of the ledger."""
    return account.startswith((MINT, SINK)) or account == OUTSIDE


def part_of(book: Mapping[str, Any], account: str) -> str:
    """Which of the section's parts keeps ``account`` (holders, households, treasuries); "" when none does."""
    for part in ACCOUNT_PARTS:
        if account in _d(book.get(part)):
            return part
    return ""


def record(book: Mapping[str, Any], account: str) -> dict[str, Any]:
    part = part_of(book, account)
    return _d(_d(book.get(part)).get(account)) if part else {}


def cash_of(book: Mapping[str, Any], account: str) -> int:
    return _int(record(book, account).get(CASH))


def households_of(settlement: str) -> str:
    return f"{HOUSEHOLDS_PREFIX}{settlement}"


def treasury_of(settlement: str) -> str:
    return f"{TREASURY_PREFIX}{settlement}"


def dues_of(settlement: str) -> str:
    return f"{DUES_PREFIX}{settlement}"


def opened(book: Mapping[str, Any], part: str, account: str) -> dict[str, Any]:
    """``book`` with ``account`` opened in ``part`` with no cash, so coin can move into it (crime-and-law.md, 0c);
    as it was when the account is already open."""
    if part_of(book, account):
        return dict(book)
    return with_record(book, part, account, {CASH: 0})


def closed(book: Mapping[str, Any], account: str) -> dict[str, Any]:
    """``book`` with an emptied account removed; refused while it holds cash."""
    part = part_of(book, account)
    if not part:
        return dict(book)
    if cash_of(book, account):
        raise BookRefused(f"{account} still holds {cash_of(book, account)}")
    out = dict(book)
    out[part] = {key: row for key, row in _d(book.get(part)).items() if key != account}
    return out


def with_record(book: Mapping[str, Any], part: str, account: str, row: Mapping[str, Any]) -> dict[str, Any]:
    out = dict(book)
    out[part] = {**_d(book.get(part)), account: dict(row)}
    return out


def _count(ledger: dict[str, Any], key: str, name: str, amount: int) -> None:
    if name:
        totals = _d(ledger.get(key))
        totals[name] = _int(totals.get(name)) + amount
        ledger[key] = dict(sorted(totals.items()))
    else:
        ledger[key] = _int(ledger.get(key)) + amount


def _kind(book: Mapping[str, Any], account: str) -> str:
    if account == HERO:
        return HERO
    return part_of(book, account) or (account.split(":", 1)[0] if is_named(account) else UNACCOUNTED)


def transfer(book: Mapping[str, Any], payer: str, payee: str, amount: int) -> dict[str, Any]:
    """``book`` with ``amount`` moved from ``payer`` to ``payee``: an account's cash, the hero (whose purse its caller
    moves), or a named source, sink or the outside, counted in the ledger. An account the book doesn't know is counted
    as unaccounted, made or destroyed. Raises ``BookRefused`` when an account would pay more than it holds."""
    if amount < 0:
        payer, payee, amount = payee, payer, -amount
    if amount == 0 or payer == payee:
        return dict(book)
    out = dict(book)
    ledger = _d(out.get(LEDGER))
    for account, sign in ((payer, -1), (payee, 1)):
        if account == HERO:
            continue
        part = part_of(out, account)
        if part:
            row = _d(_d(out.get(part)).get(account))
            cash = _int(row.get(CASH)) + sign * amount
            if cash < 0:
                raise BookRefused(f"{account} cannot pay {amount}: it holds {_int(row.get(CASH))}")
            out = with_record(out, part, account, {**row, CASH: cash})
        elif account == OUTSIDE:
            _count(ledger, OUT if sign > 0 else IN, "", amount)
        elif sign < 0:
            _count(ledger, MINTED, account.removeprefix(MINT) if account.startswith(MINT) else UNACCOUNTED, amount)
        else:
            _count(ledger, SUNK, account.removeprefix(SINK) if account.startswith(SINK) else UNACCOUNTED, amount)
    _count(ledger, MOVED, f"{_kind(book, payer)}>{_kind(book, payee)}", amount)
    out[LEDGER] = ledger
    return out


def move_goods(book: Mapping[str, Any], holder: str, market: str, definition: str, delta: int) -> dict[str, Any]:
    """``book`` with ``holder``'s count of ``definition`` in ``market`` moved by ``delta`` (never below none)."""
    part = part_of(book, holder)
    if part != HOLDERS:
        raise BookRefused(f"{holder} holds no goods")
    row = _d(_d(book.get(HOLDERS)).get(holder))
    counts = {key: _d(value) for key, value in _d(row.get(COUNTS)).items()}
    here = counts.get(market, {})
    left = _int(here.get(definition)) + delta
    if left < 0:
        raise BookRefused(f"{holder} has only {_int(here.get(definition))} of {definition}")
    counts[market] = dict(sorted({**here, definition: left}.items()))
    return with_record(book, HOLDERS, holder, {**row, COUNTS: dict(sorted(counts.items()))})


def world_coin(book: Mapping[str, Any], purse: int) -> int:
    """Every coin inside the map: the hero's purse and every account's cash."""
    return purse + sum(_int(_d(row).get(CASH)) for part in ACCOUNT_PARTS for row in _d(book.get(part)).values())


def expected_coin(book: Mapping[str, Any]) -> int:
    """What the ledger says the world holds: its base, plus what was made and came in, less what was destroyed and
    went out."""
    ledger = _d(book.get(LEDGER))
    return (_int(ledger.get(BASE)) + sum(_int(value) for value in _d(ledger.get(MINTED)).values())
            - sum(_int(value) for value in _d(ledger.get(SUNK)).values()) + _int(ledger.get(IN)) - _int(ledger.get(OUT)))


def balanced(book: Mapping[str, Any], purse: int) -> bool:
    """The conservation equation (section 4), exactly."""
    return world_coin(book, purse) == expected_coin(book)


__all__ = ["ACCOUNT_PARTS", "ACCRUED", "BASE", "BOUNTY_PREFIX", "BOUNTY_RESERVES", "BROKER_RESERVES", "RESERVE_PREFIX", "STRONGBOXES", "STRONGBOX_PREFIX", "CARAVANS", "CASH", "CONTRACTS", "COUNTERS", "COUNTS", "DAYS", "DIFF", "DUES", "DUES_OWED", "DUES_PREFIX", "ACCRUED_DUES", "MARKET_TAX", "OBLIGATIONS", "POLITY",
           "TAX_TODAY", "WORLD_START", "dues_of",
           "EVENTS", "GROWTH", "HERO", "POTS", "POT_PREFIX", "HOLDERS", "HOLDINGS", "HOUSEHOLDS", "HOUSEHOLDS_PREFIX", "IN", "KEEPS", "LAST_DAY", "LAW",
           "LEDGER", "LEDGER_TRIPS", "LICENCES", "LOSSES_KEPT_DAYS", "LOANS", "MINT", "MINTED", "MOVED", "NOTABLE", "OUT", "OUTSIDE", "SINK", "SPOILING",
           "SUNK", "SURPLUS", "TREASURIES", "TREASURY_PREFIX", "UNACCOUNTED", "WORK", "WORKS", "WORKS_OPENED", "WORK_PREFIX", "BookRefused", "balanced", "cash_of", "closed", "opened",
           "expected_coin", "households_of", "is_named", "move_goods", "part_of", "record", "transfer", "treasury_of",
           "with_record", "world_coin"]
