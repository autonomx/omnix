"""Coin for someone's trouble, with or without a plan (docs/rpg/design/life-stories.md, section 4, Q-993 and Q-1009).
Pure.

Two moves on a trouble the hero knows of, made to the one whose it is: **a gift** of a sum the player names, which
stays with them and leaves nothing to repay, and **a loan for it**, by the rules of any loan (``rules/economy/credit``),
which carries the trouble's id. Either is noted as found (``need.covered``), and covering what is still needed ends the
trouble and the plan that was answering it. No sum named, no coin given: the answer says how much would cover it.
Nobody takes either from whoever they take the hero for (stealth-and-intrigue.md, section 7).
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import LoanChanged, PurseChanged, StateChange
from app.apps.rpg.rules.undertakings import need
from app.apps.rpg.rules.undertakings.troubles import troubles

GIFT = "gift"
LEND_FOR = "lend_for"
MOVES = (GIFT, LEND_FOR)

_LOAN = (r"\b(?:lend|lending|loan|loaning|(?:pay|paid|paying|give|giving) (?:it |this |that |them )?(?:all )?(?:me )?back|"
         r"repay|repaying|repaid)\b")
_LENDS = re.compile(_LOAN, re.IGNORECASE)
_NO_LOAN = re.compile(r"\b(?:not|never|no need|without|don't|needn't|won't|forget|instead of)\b[^.!?;]{0,25}?" + _LOAN,
                      re.IGNORECASE)


def meant(choice: str, text: str) -> str:
    """The choice a typed line means: a line that speaks of lending is never a gift, which leaves nothing to repay.
    One who wouldn't borrow of the hero then says so, and no coin moves. A line that denies it ("no need to pay me
    back") is left as it was read."""
    lent = choice.startswith(f"um|{GIFT}|") and _LENDS.search(text) and not _NO_LOAN.search(text.replace("\u2019", "'"))
    return choice.replace(f"|{GIFT}|", f"|{LEND_FOR}|", 1) if lent else choice


def _here(simulation: Mapping[str, Any]) -> set[str]:
    from app.apps.rpg.rules import ambient_talk, routines

    return set(ambient_talk.people_here(simulation, routines.hero_location(simulation), routines.clock(simulation),
                                        hearing="room", addressee="").pool)


def _open(simulation: Mapping[str, Any], trouble_id: str, here: set[str]) -> dict[str, Any]:
    """The trouble, when it is one the hero could give coin for now; {} otherwise."""
    trouble = _d(troubles(simulation).get(trouble_id))
    if (trouble.get("state") != "open" or _s(trouble.get("kind")) not in need.COIN
            or _s(trouble.get("about")) == "hero" or _s(trouble.get("who")) not in here
            or need.still_needed(simulation, trouble) <= 0):
        return {}
    return trouble


def offers(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The coin the hero could give or lend now: each trouble they know of whose person is here, with what is still
    needed for it. A loan only where one would be taken."""
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.trade import coins, purse
    from app.apps.rpg.rules.intrigue.gate import only_knows

    if not market_trade.active(simulation) or purse(simulation) <= 0:
        return []
    known = need.known(simulation)
    here = _here(simulation) if known else set()
    out = []
    for trouble_id in sorted(known):
        trouble = _open(simulation, trouble_id, here)
        if not trouble or only_knows(simulation, _s(trouble.get("who"))):
            continue
        who, needed = _s(trouble.get("who")), need.still_needed(simulation, trouble)
        name, toward = _name(simulation, who), _toward(simulation, trouble)
        cover = f"{coins(needed, simulation)} would cover it."
        out.append({"move": GIFT, "trouble": trouble_id, "target": who, "needed": needed,
                    "label": f"Give {name} coin toward {toward}", "cost": cover})
        if not _loan(simulation, who, 1, None, trouble_id).refused:
            out.append({"move": LEND_FOR, "trouble": trouble_id, "target": who, "needed": needed,
                        "label": f"Lend {name} coin for {toward}", "cost": cover})
    return out


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    from app.apps.rpg.rules.undertakings.finding import person_name

    return person_name(simulation, npc_id)


def _toward(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> str:
    return "the debt they owe" if _s(trouble.get("kind")) == "owes" else "what they are short of"


def _loan(simulation: Mapping[str, Any], who: str, amount: int, days: int | None, trouble_id: str) -> Any:
    from app.apps.rpg.rules.economy import credit

    return credit.lent(simulation, who, amount, days, trouble=trouble_id)


def _sum(simulation: Mapping[str, Any], money: str, needed: int) -> int:
    """The coin the line names, "all of it" being what is still needed; 0 when it names none."""
    from app.apps.rpg.rules.economy import credit

    return needed if credit.whole_sum(money) else credit.sum_named(simulation, money)


def move(simulation: Mapping[str, Any], name: str, *, trouble_id: str, target: str = "", money: str = "",
         days: int | None = None, turn_key: str = "") -> Any:
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.trade import coins, purse
    from app.apps.rpg.rules.intrigue.gate import only_knows
    from app.apps.rpg.rules.undertakings.moves import Moved, _at, _no

    if name not in MOVES or not market_trade.active(simulation):
        return _no("That cannot be done now.")
    if trouble_id not in need.known(simulation):
        return _no("You know of no such trouble.")
    trouble = _open(simulation, trouble_id, _here(simulation))
    who = _s(trouble.get("who"))
    if not trouble or target and target != who:
        return _no("The one it is for isn't here, or nothing is needed any more.")
    if stranger := only_knows(simulation, who):
        return _no(stranger)
    needed, person = need.still_needed(simulation, trouble), _name(simulation, who)
    amount = _sum(simulation, money, needed)
    if amount <= 0:
        return _no(f"How much? {coins(needed, simulation)} would cover what {person} still needs.")
    lending, day = name == LEND_FOR, market_trade.today(simulation)
    if lending:
        made = _loan(simulation, who, amount, days, trouble_id)
        if made.refused:
            return _no(" ".join(made.lines))
        first, lines = list(made.changes), list(made.lines)
        cause_id = next(_s(change.loan_id) for change in first if isinstance(change, LoanChanged))
    else:
        amount = min(amount, needed)
        if amount > purse(simulation):
            return _no(f"You don't have {coins(amount, simulation)} to give.")
        # the whole of a debt goes to whoever is owed; part of it, or a sum short, stays with the one it is for
        to = _s(trouble.get("about")) if _s(trouble.get("kind")) == "owes" and amount >= needed else who
        first = [PurseChanged(delta_copper=-amount, reason="a gift toward a need",
                              counterparty=market_trade.household_of_person(simulation, to, "") or "outside")]
        lines = [f"You give {person} {coins(amount, simulation)}."]
        cause_id = f"{GIFT}:{trouble_id}:{turn_key or day}"
    eased, over = need.covered(simulation, trouble, amount, by="hero", kind="loan" if lending else GIFT,
                               cause_id=cause_id, day=day)
    lines.append(f"It is all {person} needed." if over else
                 f"{coins(needed - amount, simulation)} is still needed.")
    return Moved([*first, *eased, *_done(simulation, trouble, name, who, amount, turn_key, _at), *over], lines)


def _done(simulation: Mapping[str, Any], trouble: Mapping[str, Any], name: str, who: str, amount: int, turn_key: str,
          at_of: Any) -> list[StateChange]:
    """What they did, kept with the plan that answers it when they know of one."""
    plan = need.answering(simulation, trouble)
    at = at_of(simulation, _s(plan.get("id")), turn_key) if plan else None
    return [at.hero(name, with_=who, coins=amount)] if at is not None else []


__all__ = ["GIFT", "LEND_FOR", "MOVES", "meant", "move", "offers"]
