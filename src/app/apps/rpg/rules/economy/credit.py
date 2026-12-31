"""Credit and debt (docs/rpg/design/world-economy.md, section 18). Pure.

- **Lenders** are the people here whose role lends: a moneylender, a temple's priest, a guild's master. Their coin is
  their own account when they keep one, else their household's (``market_trade.household_of_person``). A lender lends
  up to ``LOAN_SHARE_K`` of that coin and at most ``LOAN_MOST_REWARDS`` quest rewards at the hero's level, one loan at
  a time, never to a hero who left a debt to them unpaid.
- **Terms:** interest per week by the lender's kind (``LENDER_RATES``), less for a hero they trust, more for one they
  distrust (none below ``LEND_TRUST_LEAST``); due in ``LOAN_DAYS``. Interest is added each whole week on what is
  owed, exactly: its thousandths kept as the loan's remainder, whole coins added to what is owed (section 4).
- **The ``lend`` mechanic:** borrow (the amount the line names, else the most offered), repay (the amount, else all
  that is owed, as far as the purse goes), or lend to someone here who needs it and trusts the hero enough (a holder
  short of coin, or a person who trusts the hero), at ``HERO_LEND_RATE_K`` a week, for the days the line names
  (7 to 90, else ``LOAN_DAYS``).
- **Late** (Q-233), told to the hero as each step comes (``credit_turn``, a consequence step): the due day missed
  (regard falls), a first notice at 7 days, a second at 14 naming what will be taken, collectors at 21 (regard falls
  again), seizure at 28: the purse, then trade goods carried (sold to the lender's market at its bid), then holdings,
  never worn gear or quest items. What is left unpaid stays owed, the loan defaulted. Debt never kills (Q-85).
- **A loan the hero made** is repaid from the borrower's account once due, as far as it holds; 28 days late, a
  holder's goods are taken at its market's bid to meet the rest, and what is left is lost.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, coin_book as _book
from app.apps.rpg.foundation.state.changes import (
    ItemAdded, ItemRemoved, LoanChanged, MarketGoodsMoved, PurseChanged, RegardChanged,
)
from app.apps.rpg.rules.budgets import budget
from app.apps.rpg.rules.currency import read, say
from app.apps.rpg.rules.dialogue.asks import coin_asked, payable_asks
from app.apps.rpg.rules.intrigue.esteem import trust_met
from app.apps.rpg.rules.economy import market_trade, property as _property, quotes
from app.apps.rpg.rules import economy_figures as F, routines
from app.apps.rpg.rules.economy.asked_coin import pay_ask
from app.apps.rpg.rules.economy.livelihood import Outcome
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.foundation.state.bond import own_trust as trust_of
from app.apps.rpg.rules.economy.markets import derived_good
from app.apps.rpg.rules.economy.property import day_wage
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.interactions.gear_items import definition_id_of, hero_level, make
from app.apps.rpg.rules.interactions.items import GIFT_REGARD, GIFT_TRUST_CEILING
from app.apps.rpg.rules.intrigue.gate import fooled
from app.apps.rpg.rules.party.upkeep import pay_what_is_owed, wage_owed
from app.apps.rpg.rules.places.bought import repair_cost
from app.apps.rpg.rules.pricing import median_meal
from app.apps.rpg.rules.wording import listed

HERO = _book.HERO
OPEN, REPAID, SEIZED, DEFAULTED = "open", "repaid", "seized", "defaulted"
ACTIONS = ("borrow", "repay", "lend", "give")
# Who lends, and their weekly interest in thousandths.
LENDERS = {
    "moneylender": (re.compile(r"\b(money.?lend|lender|banker|usurer|money.?changer|pawn)", re.I), 40),
    "guild": (re.compile(r"\b(guild|guildmaster|factor|merchant prince)", re.I), 25),
    "temple": (re.compile(r"\b(priest|priestess|temple|abbot|abbess|cleric|almoner|chaplain)", re.I), 15),
}
# The late steps (Q-233): days past due, and the step's name.
LATE_STEPS = ((0, "due"), (7, "first_notice"), (14, "second_notice"), (21, "collectors"), (28, "seizure"))


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_d(_world(simulation).get("npcs")).get(npc_id)).get("name")) or npc_id


def loans(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {key: _d(row) for key, row in _d(market_trade.book_of(simulation).get(_book.LOANS)).items()}


def _trust(simulation: Mapping[str, Any], npc_id: str) -> int:
    return trust_of(simulation, npc_id)


def lender_kind(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The kind of lender a person is, by their role ("" for none)."""
    from app.apps.rpg.rules.occupation import role_of

    role = role_of(simulation, npc_id)  # their work as it is now (undertakings.md, section 3)
    return next((kind for kind, (pattern, _) in LENDERS.items() if pattern.search(role)), "")


def _present(simulation: Mapping[str, Any]) -> list[str]:
    now = routines.clock(simulation)
    return sorted(set(routines.present_at(simulation, routines.hero_location(simulation), now))
                  - set(routines.companions(simulation)))


def lenders_here(simulation: Mapping[str, Any]) -> list[str]:
    return [npc for npc in _present(simulation) if lender_kind(simulation, npc)]


def rate_k(simulation: Mapping[str, Any], npc_id: str) -> int:
    """A lender's weekly interest for the hero, by their kind and how far they trust the hero."""
    base = LENDERS[lender_kind(simulation, npc_id)][1]
    trust = _trust(simulation, npc_id)
    return base - F.LEND_TRUSTED_LESS_K if trust >= F.LEND_TRUSTED else base + F.LEND_DISTRUSTED_MORE_K if trust < 0 else base


def most_lent(simulation: Mapping[str, Any], npc_id: str) -> int:
    """The most a lender here lends the hero: a share of their coin, and at most a few quest rewards."""
    account = market_trade.household_of_person(simulation, npc_id, "")
    cash = _book.cash_of(market_trade.book_of(simulation), account) if account else 0
    cap = budget(simulation, hero_level(simulation)).quest_reward.copper.high * F.LOAN_MOST_REWARDS
    return max(0, min(F.share(cash, F.LOAN_SHARE_K), cap))


def owed_now(row: Mapping[str, Any], today: int, week: int = F.WEEK) -> tuple[int, int, int]:
    """A loan's (owed, remainder in thousandths, weeks counted) with its interest added for each whole week from its
    start to ``today``: exact, the thousandths carried."""
    owed, remainder, weeks = _int(row.get("owed")), _int(row.get("remainder_k")), _int(row.get("weeks"))
    due_weeks = max(0, (today - _int(row.get("start"))) // max(1, week))
    while weeks < due_weeks and owed > 0:
        remainder += owed * _int(row.get("rate_k"))
        owed += remainder // F.K
        remainder %= F.K
        weeks += 1
    return owed, remainder, max(weeks, due_weeks)


# the whole debt said in words ("everything I owe him", "the full amount"): no number and no part of it named; anything
# else not read as coin ("20", "half of what I owe", "the interest") is asked again
_PART = re.compile(r"\b(?:half|part|some|little|bit|third|quarter|most|portion|few|fraction|share)\b", re.I)
_NUMBER = re.compile(r"\d|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|twenty|thirty|forty|"
                     r"fifty|sixty|seventy|eighty|ninety|hundred|thousand|dozen|score)\b", re.I)
_WHOLE = re.compile(r"\b(?:all|every\w*|full|fully|whole|entire\w*|owe|owed|debts?|lot|rest)\b", re.I)


def money_of(simulation: Mapping[str, Any], text: str) -> int:
    """The coin a line's words name, in copper (0: none)."""
    amounts = read(_world(simulation), text) if text else []
    return sum(amounts) if amounts else 0


def whole_sum(text: str) -> bool:
    """Whether a line means the whole of what is owed or needed, in words: no number and no part of it named."""
    return bool(_WHOLE.search(text)) and not _PART.search(text) and not _NUMBER.search(text)


def lent(simulation: Mapping[str, Any], target_id: str, amount: int, days: int | None, *, trouble: str) -> Outcome:
    """A loan of the hero's made for a trouble of the borrower's: by the rules of any loan, with the trouble's id on
    it (``rules/undertakings/giving.py``, which says what it covers)."""
    return _lend(simulation, target_id, amount, days, trouble=trouble)


def _loan_id(simulation: Mapping[str, Any], lender: str, borrower: str, day: int) -> str:
    """A new loan's id: ``loan:<lender>:<borrower>:<day>``, with a serial when one that day is taken."""
    taken = loans(simulation)
    key, serial = f"loan:{lender}:{borrower}:{day}", 1
    while key in taken:
        serial += 1
        key = f"loan:{lender}:{borrower}:{day}:{serial}"
    return key


def _open_with(simulation: Mapping[str, Any], person: str, *, hero_borrows: bool) -> tuple[str, dict[str, Any]]:
    for key, row in sorted(loans(simulation).items()):
        if _s(row.get("state")) != OPEN:
            continue
        if hero_borrows and _s(row.get("borrower")) == HERO and _s(row.get("lender_id")) == person:
            return key, row
        if not hero_borrows and _s(row.get("lender")) == HERO and _s(row.get("borrower_id")) == person:
            return key, row
    return "", {}


def act(simulation: Mapping[str, Any], action: str, *, target_id: str = "", money: str = "", days: int | None = None
        ) -> Outcome:
    """The ``lend`` mechanic: borrow, repay or lend, or give coin away."""
    if not market_trade.active(simulation) and action != "give":
        return Outcome(lines=["Nobody lends or borrows coin here."], refused=True)
    amount = money_of(simulation, money)
    whole = action == "repay" and whole_sum(money)  # "everything I owe him": the whole debt
    if money.strip() and amount <= 0 and not whole:  # an amount named but not read: never move what was not asked

        return Outcome(lines=[f"How much? Name it in coin, as in \"{say(_world(simulation), 25)}\"."], refused=True)
    if action == "repay":
        return _repay(simulation, target_id, amount)
    if action == "lend":
        return _lend(simulation, target_id, amount, days)
    if action == "give":
        return _give(simulation, target_id, amount)
    return _borrow(simulation, target_id, amount)


def owes(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the hero still owes ``npc_id`` borrowed coin, or a wage they missed."""
    return wage_owed(simulation, npc_id) > 0 or any(_s(row.get("borrower")) == HERO and _s(row.get("lender_id")) == npc_id
               and _s(row.get("state")) in (OPEN, DEFAULTED) for row in loans(simulation).values())


def dealings_told(simulation: Mapping[str, Any], npc_id: str) -> str:
    """What ``npc_id`` knows of coin between them and the hero: a debt open either way, else the terms they lend at
    (``_borrow``'s own), else that they lend nobody any, and who here does."""
    if not market_trade.active(simulation):
        return ""

    if stranger := fooled(simulation, npc_id):  # a debt of the hero's is nothing to whoever they take them for
        if lender_kind(simulation, npc_id):
            return "they lend coin, but only to somebody they know"
    today, week = market_trade.today(simulation), market_trade.week(simulation)
    for row in () if stranger else loans(simulation).values():
        ends = (_s(row.get("borrower")), _s(row.get("lender_id")), _s(row.get("borrower_id")))
        if _s(row.get("state")) not in (OPEN, DEFAULTED) or not (ends[:2] == (HERO, npc_id) or ends[2] == npc_id):
            continue
        owed, due = coins(owed_now(row, today, week)[0], simulation), _int(row.get("due")) + 1
        when = "overdue" if today >= due else f"due by day {due}"
        return (f"the hero owes them {owed}, {when}; they lend no more until it is paid" if ends[0] == HERO else
                f"they owe the hero {owed}, {when}")
    if not lender_kind(simulation, npc_id):
        others = [_name(simulation, other) for other in lenders_here(simulation)]
        return "they do not lend coin, to the hero or anyone" + (
            f"; here {listed(others)} {'do' if len(others) > 1 else 'does'}" if others else "")
    if _trust(simulation, npc_id) < F.LEND_TRUST_LEAST:
        return "they lend coin, but do not trust the hero enough to lend them any"
    most = most_lent(simulation, npc_id)
    if most <= 0:
        return "they lend coin, but have none to spare just now"
    return (f"they lend coin: to the hero up to {coins(most, simulation)}, at {rate_k(simulation, npc_id) / 10:g}% a "
            f"week, to be repaid within {F.LOAN_DAYS} days")


def _borrow(simulation: Mapping[str, Any], target_id: str, amount: int) -> Outcome:
    here = lenders_here(simulation)
    if not target_id and len(here) > 1:
        return Outcome(lines=[f"Borrow from whom: {', '.join(_name(simulation, npc) for npc in here)}?"], refused=True)
    lender = target_id if target_id in here else (here[0] if here and not target_id else "")
    if not lender:
        who = _name(simulation, target_id) if target_id else ""
        return Outcome(lines=[f"{who} does not lend coin." if who else "No one here lends coin."], refused=True)
    from app.apps.rpg.rules.intrigue.gate import only_knows

    if stranger := only_knows(simulation, lender):
        return Outcome(lines=[stranger], refused=True)
    name = _name(simulation, lender)
    if any(_s(row.get("lender_id")) == lender and _s(row.get("borrower")) == HERO and _s(row.get("state")) == DEFAULTED
           for row in loans(simulation).values()):
        return Outcome(lines=[f"{name} will not lend to you again: your last debt to them is still unpaid."],
                       refused=True)
    if _open_with(simulation, lender, hero_borrows=True)[0]:
        return Outcome(lines=[f"You already owe {name}; they lend no more until it is paid."], refused=True)
    if _trust(simulation, lender) < F.LEND_TRUST_LEAST:
        return Outcome(lines=[f"{name} does not trust you enough to lend you anything."], refused=True)
    most = most_lent(simulation, lender)
    if most <= 0:
        return Outcome(lines=[f"{name} has no coin to lend just now."], refused=True)
    if amount > most:
        return Outcome(lines=[f"{name} lends at most {coins(most, simulation)} to you."], refused=True)
    if amount <= 0:  # never the most by default: the hero names what they borrow
        return Outcome(lines=[f"How much would you borrow? {name} lends you up to {coins(most, simulation)}."],
                       refused=True)
    day, rate = market_trade.today(simulation), rate_k(simulation, lender)
    account = market_trade.household_of_person(simulation, lender, "")
    loan_id = _loan_id(simulation, lender, HERO, day)
    record = {"lender": account, "lender_id": lender, "borrower": HERO, "borrower_id": "", "principal": amount,
              "owed": amount, "remainder_k": 0, "rate_k": rate, "start": day, "due": day + F.LOAN_DAYS, "weeks": 0,
              "state": OPEN, "told": "", "market": market_trade.market_here(simulation), "kind": lender_kind(simulation, lender)}
    return Outcome([LoanChanged(loan_id=loan_id, record=record),
                    PurseChanged(delta_copper=amount, reason=f"borrowed from {name}", counterparty=account)],
                   [f"{name} lends you {coins(amount, simulation)} at {rate / 10:g}% a week, to be repaid within "
                    f"{F.LOAN_DAYS} days (by day {day + F.LOAN_DAYS + 1})."])


def _repay(simulation: Mapping[str, Any], target_id: str, amount: int) -> Outcome:
    owing = [(key, row) for key, row in sorted(loans(simulation).items())
             if _s(row.get("borrower")) == HERO and _s(row.get("state")) in (OPEN, DEFAULTED)
             and (not target_id or _s(row.get("lender_id")) == target_id)]
    if not owing:
        unpaid = sorted(who for who in ([target_id] if target_id else _present(simulation)) if wage_owed(simulation, who))
        if len(unpaid) == 1:
            changes, lines = pay_what_is_owed(simulation, unpaid[0])
            return Outcome(changes, lines, refused=not changes)
        return Outcome(lines=["You owe no one here." if target_id else "You owe no one."], refused=True)
    lenders = sorted({_s(row.get("lender_id")) or _s(row.get("lender")) for _, row in owing})
    if not target_id and len(lenders) > 1:
        # the one here, when one is; with none here, the debt due soonest (the line says whom it was)
        here = [(key, row) for key, row in owing if _s(row.get("lender_id")) in set(_present(simulation))]
        if len({_s(row.get("lender_id")) for _, row in here}) > 1:
            return Outcome(lines=[f"Repay whom: {', '.join(_name(simulation, who) for who in lenders)}?"],
                           refused=True)
        owing = here or sorted(owing, key=lambda item: (_int(item[1].get("due")), item[0]))
    return _paid_back(simulation, *owing[0], amount)


def repaid_in_full(simulation: Mapping[str, Any], loan_id: str) -> Outcome:
    """One loan paid back whole, as the hero pays it, or refused: with less than all of it in the purse nothing is paid."""
    from app.apps.rpg.rules.economy.trade import purse

    row = loans(simulation).get(loan_id) or {}
    owed = owed_now(row, market_trade.today(simulation), market_trade.week(simulation))[0]
    if (have := purse(simulation)) < owed:
        return Outcome(lines=[f"You owe {_name(simulation, _s(row.get('lender_id')))} {coins(owed, simulation)} and have "
                              f"{coins(have, simulation)}."], refused=True)
    return _paid_back(simulation, loan_id, row, owed)


def _paid_back(simulation: Mapping[str, Any], key: str, row: Mapping[str, Any], amount: int) -> Outcome:
    from app.apps.rpg.rules.economy.trade import purse
    from app.apps.rpg.rules.intrigue.gate import only_knows

    stranger = only_knows(simulation, _s(row.get("lender_id")))
    if stranger and _s(row.get("lender_id")) in _present(simulation):  # one who is elsewhere is paid through their books
        return Outcome(lines=[stranger], refused=True)
    today = market_trade.today(simulation)
    owed, remainder, weeks = owed_now(row, today, market_trade.week(simulation))
    have = purse(simulation)
    pay = min(amount or owed, owed, have)
    if pay <= 0:
        return Outcome(lines=["You have nothing to repay with."], refused=True)
    left = owed - pay
    name = _name(simulation, _s(row.get("lender_id")))
    record = {**row, "owed": left, "remainder_k": remainder if left else 0, "weeks": weeks,
              "state": REPAID if left <= 0 else _s(row.get("state"))}
    return Outcome([PurseChanged(delta_copper=-pay, reason=f"repaid {name}", counterparty=_s(row.get("lender"))),
                    LoanChanged(loan_id=key, record=record)],
                   [f"You repay {name} {coins(pay, simulation)}"
                    + (f"; {coins(left, simulation)} is still owed." if left else "; the debt is paid.")])


def _lend(simulation: Mapping[str, Any], target_id: str, amount: int, days: int | None, *, trouble: str = ""
          ) -> Outcome:
    from app.apps.rpg.rules.economy.trade import purse

    if not target_id or target_id not in _present(simulation):
        return Outcome(lines=["Lend to whom? Name someone here."], refused=True)
    from app.apps.rpg.rules.intrigue.gate import only_knows

    if stranger := only_knows(simulation, target_id):
        return Outcome(lines=[stranger], refused=True)
    name = _name(simulation, target_id)
    if amount <= 0:
        return Outcome(lines=[f"How much would you lend {name}?"], refused=True)
    if amount > purse(simulation):
        return Outcome(lines=[f"You don't have {coins(amount, simulation)} to lend."], refused=True)
    if _open_with(simulation, target_id, hero_borrows=False)[0]:
        return Outcome(lines=[f"{name} already owes you; they won't take more until it is paid."], refused=True)
    account = market_trade.household_of_person(simulation, target_id, "")
    book = market_trade.book_of(simulation)
    holder = _book.part_of(book, account) == _book.HOLDERS
    trust = _trust(simulation, target_id)
    working = _int(quotes.profile(market_trade.model_of(simulation), book, account).get("working"))
    short = holder and _book.cash_of(book, account) < working  # short of its own working coin, not of the loan
    if not account or trust < 0 or not (short or trust >= F.LEND_TRUSTED):
        return Outcome(lines=[f"{name} thanks you but will not borrow from you."], refused=True)

    market = market_trade.market_here(simulation)
    most = day_wage(simulation, market) * (F.LEND_HOLDER_DAYS if holder else F.LEND_PERSON_DAYS)
    owing = sum(_int(row.get("owed")) for row in loans(simulation).values()
                if _s(row.get("lender")) == HERO and _s(row.get("borrower")) == account and _s(row.get("state")) == OPEN)
    most = min(most, max(0, most * F.LEND_ACCOUNT_TIMES - owing))
    if amount > most:
        return Outcome(lines=[f"{name} would not take on a debt of {coins(amount, simulation)}"
                              + (f"; at most {coins(most, simulation)}." if most else " just now.")], refused=True)
    term = max(F.HERO_LEND_DAYS_LEAST, min(F.HERO_LEND_DAYS_MOST, days or F.LOAN_DAYS))
    day = market_trade.today(simulation)
    record = {"lender": HERO, "lender_id": "", "borrower": account, "borrower_id": target_id, "principal": amount,
              "owed": amount, "remainder_k": 0, "rate_k": F.HERO_LEND_RATE_K, "start": day, "due": day + term,
              "weeks": 0, "state": OPEN, "told": "", "market": market_trade.market_here(simulation),
              **({"trouble": trouble} if trouble else {})}
    return Outcome([PurseChanged(delta_copper=-amount, reason=f"lent to {name}", counterparty=account),
                    LoanChanged(loan_id=_loan_id(simulation, HERO, target_id, day), record=record)],
                   [f"{name} takes {coins(amount, simulation)} from you at {F.HERO_LEND_RATE_K / 10:g}% a week, to "
                    f"repay within {term} days."])


def _give(simulation: Mapping[str, Any], target_id: str, amount: int) -> Outcome:
    """Coin given to someone here, to keep. Worth a meal or more, it warms them as a small gift does, up to the same
    ceiling (``rules/interactions/items``). The Vesper 9 playthrough's "I give my mother 5 credits" was a loan she would
    not take."""
    from app.apps.rpg.rules.economy.trade import purse

    if not target_id or target_id not in {*_present(simulation), *routines.companions(simulation)}:
        return Outcome(lines=["Give it to whom? Name someone here."], refused=True)
    name = _name(simulation, target_id)
    if amount <= 0:
        return Outcome(lines=[f"How much would you give {name}?"], refused=True)
    if amount > purse(simulation):
        return Outcome(lines=[f"You don't have {coins(amount, simulation)} to give."], refused=True)
    asked = next((row for row in payable_asks(simulation, target_id) if coin_asked(row, simulation) == amount), {})
    if asked:  # just what they asked for: it pays the ask
        paid = pay_ask(simulation, _s(asked.get("ask_id")))
        return Outcome(paid.changes, paid.lines, refused=paid.refused)
    to = market_trade.household_of_person(simulation, target_id, "sink:gift")
    changes: list[Any] = [PurseChanged(delta_copper=-amount, reason=f"given to {name}", counterparty=to)]
    warmed = min(GIFT_REGARD, max(0, GIFT_TRUST_CEILING - trust_met(simulation, target_id)))
    if warmed and amount >= median_meal(_world(simulation)):
        changes.append(RegardChanged(npc_id=target_id, name=name, delta=warmed, reason="coin_given"))
    return Outcome(changes, [f"You give {name} {coins(amount, simulation)}."])


# -- the turn's consequences ------------------------------------------------------------------------------------------
def _step(late: int) -> str:
    return next((name for days, name in reversed(LATE_STEPS) if late >= days), "") if late >= 0 else ""


def next_step(row: Mapping[str, Any]) -> tuple[int, int] | None:
    """The next thing an unpaid loan brings (its place in ``LATE_STEPS``) and the day it does; None after the last."""
    index = _order(_s(row.get("told"))) + 1
    return (index, _int(row.get("due")) + LATE_STEPS[index][0]) if index < len(LATE_STEPS) else None


def _order(name: str) -> int:
    return next((index for index, (_, step) in enumerate(LATE_STEPS) if step == name), -1)


def _goods_carried(simulation: Mapping[str, Any]) -> list[tuple[str, str, int]]:
    """The trade goods the hero carries (item id, definition, count): what a seizure may take after coin."""
    model = market_trade.model_of(simulation)
    goods = _d(model.get("goods"))
    out = []
    for item in _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items")):
        item = _d(item)
        definition = definition_id_of(item)
        if definition in goods and not item.get("quest_item"):
            out.append((_s(item.get("item_id") or item.get("id")), definition,
                        max(1, _int(item.get("qty") or item.get("quantity")))))
    return out


def sell_to_market(simulation: Mapping[str, Any], market: str, definition: str, units: int, payee: str,
                   holder_from: str = "", spent: dict[str, int] | None = None,
                   sold: dict[str, int] | None = None) -> tuple[int, int, Any]:
    """``units`` of a good sold at ``market``'s bid to its richest retail holder, paid to ``payee``: (units sold, coin,
    the change moving them); none when no holder there can pay. ``spent`` and ``sold`` carry what the turn's earlier
    sales took from each buyer and how many of each good they sold, so later ones read the market as it will be."""
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    buyers = [holder for holder in quotes.retail_holders(model, market, definition) if holder != holder_from]
    if not buyers:
        return 0, 0, None
    spent = {} if spent is None else spent  # what earlier sales of the same turn took from each buyer
    sold = {} if sold is None else sold
    before = sold.get(definition, 0)
    buyer = max(buyers, key=lambda holder: (_book.cash_of(book, holder) - spent.get(holder, 0), holder))
    cash = _book.cash_of(book, buyer) - spent.get(buyer, 0)
    units = quotes.most_within(lambda n: quotes.hero_sells(model, book, market, definition, n, before), units, cash)
    if units <= 0:
        return 0, 0, None
    worth = quotes.hero_sells(model, book, market, definition, units, before)
    spent[buyer] = spent.get(buyer, 0) + worth
    sold[definition] = before + units
    moves = [{"holder": buyer, "market": market, "definition": definition, "delta": units}]
    if holder_from:
        moves.append({"holder": holder_from, "market": market, "definition": definition, "delta": -units})
    return units, worth, MarketGoodsMoved(moves=moves, transfers=[{"from": buyer, "to": payee, "amount": worth,
                                                                   "why": "goods taken for a debt"}] if worth else [])


def _seize(simulation: Mapping[str, Any], key: str, row: dict[str, Any], owed: int) -> tuple[list[Any], list[str]]:
    """The hero's coin, then trade goods, then holdings, taken for a debt 28 days late; what is left stays owed."""
    from app.apps.rpg.rules.economy.trade import purse

    lender, name = _s(row.get("lender")), _name(simulation, _s(row.get("lender_id")))
    market = _s(row.get("market")) or market_trade.market_here(simulation)
    changes: list[Any] = []
    taken: list[str] = []
    coin = min(purse(simulation), owed)
    if coin:
        changes.append(PurseChanged(delta_copper=-coin, reason=f"seized for a debt to {name}", counterparty=lender))
        owed -= coin
        taken.append(coins(coin, simulation))
    spent: dict[str, int] = {}
    sold: dict[str, int] = {}
    for item_id, definition, count in _goods_carried(simulation):
        if owed <= 0 or not market:
            break
        model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
        needed = quotes.fewest_covering(
            lambda n: quotes.hero_sells(model, book, market, definition, n, sold.get(definition, 0)), count, owed)
        units, worth, moved = sell_to_market(simulation, market, definition, needed, lender, spent=spent, sold=sold)
        if moved is None:
            continue
        changes += [ItemRemoved(item_id=item_id, quantity=units, definition_id=definition), moved]
        owed = max(0, owed - worth)
        taken.append(f"{units} × goods")
    for holding_id, holding in sorted(_property.holdings(simulation).items()):
        if owed <= 0:
            break
        if (_s(holding.get("state")) != _property.HELD or _s(holding.get("tenure")) != _property.OWN
                or _s(holding.get("kind")) == _property.STAKE):  # a stake is coin in another's trade: not taken
            continue
        value = F.share(_int(holding.get("price")), F.SELL_BACK_K) - repair_cost(simulation, _s(holding.get("place_id")))
        if value <= 0:  # a ruin nobody would have for a debt
            continue
        changes += _property.ended(simulation, holding_id, holding, _property.SEIZED, owner=lender, spent=spent)
        owed = max(0, owed - value)
        taken.append(_property.title(simulation, holding))
    changes.append(LoanChanged(loan_id=key, record={**row, "owed": owed, "state": SEIZED if owed <= 0 else DEFAULTED,
                                      "told": "seizure"}))
    if _s(row.get("lender_id")):
        changes.append(RegardChanged(npc_id=_s(row.get("lender_id")), name=name, delta=-F.LATE_REGARD_SEIZED,
                                     reason="a debt seized"))
    said = (f"{name}'s collectors take what you owe: {', '.join(taken) or 'nothing they can find'}."
            + (f" {coins(owed, simulation)} is still owed, and {name} will not forget it." if owed else ""))
    return changes, [said]


def _accrued(simulation: Mapping[str, Any], key: str, weeks: int) -> bool:
    """Whether a week's interest was added since the stored record (so the record must be written again)."""
    return weeks != _int(_d(loans(simulation).get(key)).get("weeks"))


def _hero_owes(simulation: Mapping[str, Any], key: str, row: dict[str, Any], today: int
               ) -> tuple[list[Any], list[str]]:
    owed, remainder, weeks = owed_now(row, today, market_trade.week(simulation))
    row = {**row, "owed": owed, "remainder_k": remainder, "weeks": weeks}
    step = _step(today - _int(row.get("due")))
    if _order(step) <= _order(_s(row.get("told"))):
        return ([LoanChanged(loan_id=key, record=row)] if _accrued(simulation, key, weeks) else []), []
    lender_id, name = _s(row.get("lender_id")), _name(simulation, _s(row.get("lender_id")))
    if step == "seizure":
        return _seize(simulation, key, row, owed)
    row["told"] = step
    changes: list[Any] = [LoanChanged(loan_id=key, record=row)]
    debt = coins(owed, simulation)
    if step == "due":
        line = f"Your debt to {name} ({debt}) fell due and is unpaid; interest runs on."
        if lender_id:
            changes.append(RegardChanged(npc_id=lender_id, name=name, delta=-F.LATE_REGARD, reason="a debt unpaid"))
    elif step == "first_notice":
        line = f"A notice from {name}: you owe {debt}, a week past due."
    elif step == "second_notice":
        line = (f"A second notice from {name}: {debt}, two weeks past due. Unpaid in two more weeks, they will take "
                f"your coin, the trade goods you carry and what property you hold.")
    else:
        line = f"Collectors for {name} are asking after you: {debt} is three weeks past due."
        if lender_id:
            changes.append(RegardChanged(npc_id=lender_id, name=name, delta=-F.LATE_REGARD, reason="collectors sent"))
    return changes, [line]


def _owed_to_hero(simulation: Mapping[str, Any], key: str, row: dict[str, Any], today: int
                  ) -> tuple[list[Any], list[str]]:
    owed, remainder, weeks = owed_now(row, today, market_trade.week(simulation))
    row = {**row, "owed": owed, "remainder_k": remainder, "weeks": weeks}
    if today < _int(row.get("due")):
        return ([LoanChanged(loan_id=key, record=row)] if _accrued(simulation, key, weeks) else []), []
    book = market_trade.book_of(simulation)
    borrower, name = _s(row.get("borrower")), _name(simulation, _s(row.get("borrower_id")))
    pay = min(owed, _book.cash_of(book, borrower))
    changes: list[Any] = []
    if pay > 0:
        changes.append(PurseChanged(delta_copper=pay, reason=f"repaid by {name}", counterparty=borrower))
        owed -= pay
    if owed <= 0:
        return [*changes, LoanChanged(loan_id=key, record={**row, "owed": 0, "remainder_k": 0, "state": REPAID})], [
            f"{name} repays you {coins(pay, simulation)}; the loan is settled."]
    step = _step(today - _int(row.get("due")))
    told = _order(step) > _order(_s(row.get("told")))
    if step != "seizure":
        row = {**row, "owed": owed, "told": step if told else _s(row.get("told"))}
        said = ([f"{name} pays you {coins(pay, simulation)} and still owes {coins(owed, simulation)}."] if pay else
                [f"{name} has not repaid the {coins(owed, simulation)} they owe you."] if told else [])
        moved = changes or told or _accrued(simulation, key, weeks)
        return ([*changes, LoanChanged(loan_id=key, record=row)] if moved else []), said
    # 28 days late: a holder's goods are taken for the rest, at its market's bid; what is left is lost.
    market = _s(row.get("market"))
    got: list[str] = []
    profile = quotes.profile(market_trade.model_of(simulation), book, borrower)
    home = _s(profile.get("settlement")) or market
    for definition, count in sorted(_d(_d(_book.record(book, borrower).get(_book.COUNTS)).get(home)).items()):
        if owed <= 0:
            break
        units = min(_int(count), max(1, owed // max(1, quotes.hero_sells(market_trade.model_of(simulation), book, home,
                                                                          definition, 1))))
        if units <= 0:
            continue
        worth = quotes.hero_sells(market_trade.model_of(simulation), book, home, definition, units)
        changes.append(MarketGoodsMoved(moves=[{"holder": borrower, "market": home, "definition": definition,
                                                "delta": -units}]))
        added = make(simulation, definition, quantity=units,
                     fallback={**derived_good(_s(_d(_d(market_trade.model_of(simulation).get("goods")).get(definition))
                                                 .get("group"))), "type": "goods"})
        if isinstance(added, ItemAdded):
            changes.append(added)
        owed = max(0, owed - worth)
        got.append(f"{units} × {definition}")
    changes.append(LoanChanged(loan_id=key, record={**row, "owed": owed, "state": SEIZED if owed <= 0 else DEFAULTED,
                                      "told": "seizure"}))
    seizure = (f"{name} could not repay you; you take {', '.join(got)} for the debt" if got else
               f"{name} could not repay you, and has nothing you can take")
    return changes, [seizure + (f"; {coins(owed, simulation)} is lost." if owed else ".")]


def debts_due(simulation: Mapping[str, Any], *, today: int, until: int) -> int:
    """What the hero owes on loans due or overdue by ``until``, in copper, with the interest to the day each falls
    due."""
    if not market_trade.active(simulation):
        return 0
    week = market_trade.week(simulation)
    return sum(owed_now(row, max(today, _int(row.get("due"))), week)[0] for row in loans(simulation).values()
               if _s(row.get("state")) == OPEN and _s(row.get("borrower")) == HERO and _int(row.get("due")) <= until)


def credit_turn(simulation: Mapping[str, Any]) -> tuple[list[Any], list[str]]:
    """Loans' interest added, late steps told, seizures made, and loans the hero made repaid (the turn's
    consequences)."""
    if not market_trade.active(simulation):
        return [], []
    today = market_trade.today(simulation)
    changes: list[Any] = []
    lines: list[str] = []
    moved = False
    now = routines.clock(simulation)
    # the loan that moved coin or goods longest ago goes first, so one paying a little each turn starves no other
    for key, row in sorted(loans(simulation).items(), key=lambda pair: (_int(pair[1].get("moved_at")), pair[0])):
        if _s(row.get("state")) != OPEN:
            continue
        made, said = (_hero_owes(simulation, key, row, today) if _s(row.get("borrower")) == HERO
                      else _owed_to_hero(simulation, key, row, today))
        moving = any(not isinstance(change, (LoanChanged, RegardChanged)) for change in made)
        if moving and moved:  # each loan reads the turn's start: a second that moves coin or goods waits a turn
            continue
        if moving:
            moved = True
            mine = [isinstance(change, LoanChanged) and change.loan_id == key for change in made]
            made = [LoanChanged(loan_id=key, record={**change.record, "moved_at": now}) if own else change
                    for change, own in zip(made, mine)]
            if not any(mine):
                made.append(LoanChanged(loan_id=key, record={**row, "moved_at": now}))
        changes += made
        lines += said
    return changes, lines


def debts_told(simulation: Mapping[str, Any]) -> list[str]:
    """The hero's debts and loans, as the status card tells them."""
    today = market_trade.today(simulation)
    out = []
    for row in loans(simulation).values():
        if _s(row.get("state")) not in (OPEN, DEFAULTED):
            continue
        owed = owed_now(row, today, market_trade.week(simulation))[0]
        if _s(row.get("borrower")) == HERO:
            out.append(f"You owe {_name(simulation, _s(row.get('lender_id')))} {coins(owed, simulation)}, due day "
                       f"{_int(row.get('due')) + 1}.")
        else:
            out.append(f"{_name(simulation, _s(row.get('borrower_id')))} owes you {coins(owed, simulation)}, due day "
                       f"{_int(row.get('due')) + 1}.")
    return out


__all__ = ["ACTIONS", "DEFAULTED", "LATE_STEPS", "LENDERS", "OPEN", "REPAID", "SEIZED", "act", "credit_turn", "dealings_told",
           "debts_due", "debts_told", "lender_kind", "lenders_here", "loans", "most_lent", "next_step", "owed_now", "owes",
           "rate_k", "repaid_in_full"]
