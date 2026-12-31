"""The party's day (party.md, 4): a day tick, run once for each campaign day the world tick crosses.

Hirelings are paid their wage at each day's start, from the purse, in the order they joined; a day they join on is
paid already (by the ask's first wage) or given. A wage the purse can't cover is missed: the first is a warning, and
at the second missed day in a row they leave, ``unpaid``, and go home; each missed day costs bond (-3). A member told
to wait (party.md, 3) rests at each day's start (health back), and from the eighth day of waiting loses bond, -1 a
day. One who chooses for themselves what to learn takes at a day's start whatever still waits (5). Pure: it reads the campaign and returns changes and the lines to tell.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    CompanionHpChanged,
    CompanionLeft,
    CompanionPaid,
    CompanionWageMissed,
    MemberNeedsChanged,
    PurseChanged,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules import routines, survival
from app.apps.rpg.rules.economy.market_trade import household_of_person
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.health.effects import abed, healing_share
from app.apps.rpg.rules.party.members import WAITING_BOND_AFTER
from app.apps.rpg.rules.party.paths import catching_up
from app.apps.rpg.foundation.state.party_book import (active_members, all_members, held_members, is_away, members_away,
                                                            waiting_members)
from app.apps.rpg.rules.places.rooms import guests

WAGE_REASON = "wage:"  # a wage's purse change: "wage:<npc id>"
UNPAID_LEAVES_AT = 2  # missed days in a row
UNPAID_BOND = -3  # each day a hireling's wage goes unpaid (party.md, 2)
WAITING_BOND = -1  # each day a member is left waiting, from the eighth (party.md, 2)
LEFT_WAITING = "left_waiting"  # that bond move's reason
WANT_BOND = -1  # each day a member with the hero starts with a need at its worst (party.md, 2 and 4)


def wage_owed(simulation: Mapping[str, Any], npc_id: str) -> int:
    """The coin a hireling in the party has been left without: the wage of each day missed since they were last paid."""
    row = next((row for row in all_members(simulation) if _s(row.get("npc_id")) == npc_id), {})
    return int(row.get("wage") or 0) * int(row.get("unpaid_days") or 0) if row.get("kind") == "hireling" else 0


def pay_what_is_owed(simulation: Mapping[str, Any], npc_id: str) -> tuple[list[StateChange], list[str]]:
    """The hero makes good a missed wage. The warning says they won't go another day without it, and "here are the
    twelve credits I owe you" was answered that nothing is owed: the bond lost stays lost, the warning is answered."""
    from app.apps.rpg.rules.economy.trade import purse

    owed = wage_owed(simulation, npc_id)
    name = next((_s(row.get("name")) for row in all_members(simulation) if _s(row.get("npc_id")) == npc_id), "") or npc_id
    if purse(simulation) < owed:
        return [], [f"You owe {name} a wage of {coins(owed, simulation)}, and haven't that much."]
    return ([PurseChanged(delta_copper=-owed, reason=f"{WAGE_REASON}{npc_id}",
                          counterparty=household_of_person(simulation, npc_id, "sink:wages")),
             CompanionPaid(npc_id=npc_id, copper=owed, day=routines.clock(simulation) // routines.MINUTES_PER_DAY)],
            [f"You pay {name} the {coins(owed, simulation)} of wage you owed; they will go on with you."])


def wages_due(simulation: Mapping[str, Any], *, today: int, until: int) -> int:
    """What ``party_upkeep`` will take for the days after ``today`` to ``until``, in copper, the party as it is."""
    held = held_members(simulation)
    return sum(int(row.get("wage") or 0) * max(0, until - max(today, int(row.get("joined_at") or 0) // routines.MINUTES_PER_DAY))
               for row in all_members(simulation)
               if row.get("kind") == "hireling" and int(row.get("wage") or 0) > 0 and _s(row.get("npc_id")) not in held)


def party_upkeep(simulation: Mapping[str, Any], *, before: int, after: int) -> tuple[list[StateChange], list[str]]:
    """Wages for each day from the one after ``before`` to the one ``after`` is in (campaign minutes)."""
    from app.apps.rpg.rules.economy.trade import purse
    from app.apps.rpg.rules.party.join import home

    changes: list[StateChange] = []
    lines: list[str] = []
    money = purse(simulation)
    gone: set[str] = set()
    held = held_members(simulation)  # no wage and no missed day for one who is held (stealth-and-intrigue.md, 15)
    missed = {_s(row.get("npc_id")): int(row.get("unpaid_days") or 0) for row in all_members(simulation)}
    at_home = guests(simulation)  # each in a guest room of the hero's: waiting there is no hardship
    first, last = before // routines.MINUTES_PER_DAY + 1, after // routines.MINUTES_PER_DAY
    for day in range(first, last + 1):
        for row in all_members(simulation):
            npc_id, pay = _s(row.get("npc_id")), int(row.get("wage") or 0)
            name = _s(row.get("name")) or npc_id
            if (row.get("kind") != "hireling" or pay <= 0 or npc_id in gone or npc_id in held
                    or int(row.get("joined_at") or 0) // routines.MINUTES_PER_DAY >= day):
                continue
            if money >= pay:
                money -= pay
                missed[npc_id] = 0
                # the wage goes to the hireling's own account or household (world-economy.md, 4)
                payee = household_of_person(simulation, npc_id, "sink:wages")
                changes += [PurseChanged(delta_copper=-pay, reason=f"{WAGE_REASON}{npc_id}", counterparty=payee),
                            CompanionPaid(npc_id=npc_id, copper=pay, day=day)]
                lines.append(f"You pay {name} {coins(pay, simulation)}, their day's wage for travelling with you.")
                continue
            missed[npc_id] += 1
            changes += [CompanionWageMissed(npc_id=npc_id, day=day),
                        RegardChanged(npc_id=npc_id, name=name, delta=UNPAID_BOND, reason="unpaid")]
            if missed[npc_id] >= UNPAID_LEAVES_AT:
                changes.append(CompanionLeft(npc_id=npc_id, reason="unpaid", home_id=home(simulation, npc_id)))
                lines.append(f"{name} leaves your party: their wage has gone unpaid.")
                gone.add(npc_id)
            else:
                lines.append(f"{name} warns you: their wage of {coins(pay, simulation)} is unpaid, and they won't go another "
                             "day without it."
                             + (" They are gravely ill, and would be left to look after themselves."
                                if abed(simulation, npc_id) and not is_away(simulation, row) else ""))
        for row in active_members(simulation):  # going without, with the hero (party.md, 4)
            npc_id = _s(row.get("npc_id"))
            if npc_id not in gone and survival.at_worst(row) and survival.member_bodies(simulation):
                changes.append(RegardChanged(npc_id=npc_id, name=_s(row.get("name")) or npc_id, delta=WANT_BOND,
                                             reason="going_without"))
        for row in waiting_members(simulation):
            npc_id = _s(row.get("npc_id"))
            if npc_id in gone or npc_id in at_home:
                continue
            waited = day - int(row.get("waiting_since") or 0) // routines.MINUTES_PER_DAY
            if waited > WAITING_BOND_AFTER:
                changes.append(RegardChanged(npc_id=npc_id, name=_s(row.get("name")) or npc_id, delta=WAITING_BOND,
                                             reason=LEFT_WAITING))
    if last >= first:  # a waiting member rests where they are: health back by the day's start
        for row in waiting_members(simulation):  # what an illness allows of it (disease-and-medicine.md, 3)
            hp, most = int(row.get("hp") or 0), int(row.get("max_hp") or 0)
            healed = hp + (most - hp) * healing_share(row.get("conditions") or (), routines.clock(simulation)) // 100
            if _s(row.get("npc_id")) not in gone and hp < healed:
                changes.append(CompanionHpChanged(npc_id=_s(row.get("npc_id")), hp=healed))
        for row in waiting_members(simulation):  # and fed and rested where they wait: nothing from the pack
            needs: dict[str, Any] = {
                need: -int(value or 0) for need, value in dict(row.get("needs") or {}).items()
                if need in ("hunger", "thirst", "fatigue") and int(value or 0) > 0}
            if needs and _s(row.get("npc_id")) not in gone:
                changes.append(MemberNeedsChanged(npc_id=_s(row.get("npc_id")), **needs))
        away = members_away(simulation)
        for row in all_members(simulation):
            if _s(row.get("npc_id")) not in gone:
                picked, said = catching_up(simulation, row)
                changes += picked
                lines += [] if _s(row.get("npc_id")) in away else said  # their card says it when they are together again
    return changes, lines


__all__ = ["LEFT_WAITING", "UNPAID_BOND", "UNPAID_LEAVES_AT", "WAGE_REASON", "WAITING_BOND", "party_upkeep", "pay_what_is_owed", "wage_owed",
           "wages_due"]
