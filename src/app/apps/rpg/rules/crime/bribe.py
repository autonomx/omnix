"""A bribe to the watch at an arrest (docs/rpg/design/crime-and-law.md, section 9). Pure.

- **Offered** when the row is corrupt, or a guard of the band has greed 4 or more.
- **Which guard:** the one with the highest greed, ties to the lower id.
- **Which offence:** the most recently identified open one of severity 2 or less.
- **The price:** half what is outstanding on it, to the guard's account (section 0c).
- **The roll:** ``law:bribe:<turn>:<npc>``, d20 + 2 x (greed - candour), +4 on a corrupt row, against 11.
- **Taken:** ``BribeTaken``; that offence is ``dropped``. The others keep the arrest going.
- **Refused:** a ``bribery`` offence, identified at once, -10 regard, and the arrest goes on.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.core.d20 import roll_d20
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import ActCommitted, BribeTaken, PurseChanged, RegardChanged, StateChange
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R

GREEDY = 4
AGAINST = 11
CORRUPT_BONUS = 4
REFUSED_REGARD = -10
BRIBABLE_SEVERITY = 2


@dataclass(frozen=True)
class Bribe:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    taken: bool = False
    incident_id: str = ""


def _trait(simulation: Mapping[str, Any], npc_id: str, name: str) -> int:
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    return profile_of(simulation, npc_id).trait(name)


def guard_to_bribe(simulation: Mapping[str, Any], law_id: str, guard_ids: list[str]) -> str:
    """The guard a bribe goes to: the greediest (ties to the lower id), when the row is corrupt or they are greedy."""
    corrupt = L.corrupt(L.world_of(simulation), law_id)
    ranked = sorted((-_trait(simulation, npc, "greed"), npc) for npc in guard_ids if npc)
    for greed, npc in ranked:
        if corrupt or -greed >= GREEDY:
            return npc
    return ""


def offence_to_drop(simulation: Mapping[str, Any], law_id: str) -> dict[str, Any]:
    """The most recently identified open offence of severity 2 or less, with something outstanding."""
    rows = [row for row in L.open_offences(simulation, law_id)
            if int(row.get("severity") or R.SEVERITY.get(_s(row.get("kind")), 1)) <= BRIBABLE_SEVERITY
            and LB.fine_outstanding(row) > 0]
    return rows[-1] if rows else {}


def price(offence: Mapping[str, Any]) -> int:
    """What a bribe to drop ``offence`` costs: half what is outstanding on it."""
    return max(1, LB.fine_outstanding(offence) // 2)


def bribe(simulation: Mapping[str, Any], law_id: str, guard_ids: list[str], *, turn_key: str) -> Bribe:
    """The hero's bribe at an arrest by ``guard_ids``."""
    from app.apps.rpg.rules.economy.trade import coins, purse

    guard = guard_to_bribe(simulation, law_id, guard_ids)
    if not guard:
        return Bribe(lines=["None of them looks like they would take coin."], refused=True)
    row = offence_to_drop(simulation, law_id)
    if not row:
        return Bribe(lines=["There is nothing they could let go for coin."], refused=True)
    cost = price(row)
    if purse(simulation) < cost:
        return Bribe(lines=[f"A bribe would take {coins(cost, simulation)}, more than you carry."], refused=True)
    name = _name(simulation, guard)
    incident_id = _s(row.get("incident_id"))
    if would_take(simulation, guard, corrupt=L.corrupt(L.world_of(simulation), law_id), turn_key=turn_key):
        return Bribe([pocketed(simulation, guard, cost),
                      BribeTaken(law_id=law_id, incident_id=incident_id, npc_id=guard, coins=cost)],
                     [f"{name} pockets {coins(cost, simulation)} and forgets one of the charges."], taken=True,
                     incident_id=incident_id)
    changes, incident_id = turned_down(simulation, law_id, guard, turn_key=turn_key)
    return Bribe(changes, [f"{name} refuses the coin, and adds bribery to the charges."], incident_id=incident_id)


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_d(L.world_of(simulation).get("npcs")).get(npc_id)).get("name")) or npc_id


def would_take(simulation: Mapping[str, Any], npc_id: str, *, corrupt: bool, turn_key: str) -> bool:
    """The roll of anybody of the law's offered coin: a guard, a judge, a turnkey."""
    return (roll_d20(f"law:bribe:{turn_key}:{npc_id}").natural
            + 2 * (_trait(simulation, npc_id, "greed") - _trait(simulation, npc_id, "candour"))
            + (CORRUPT_BONUS if corrupt else 0)) >= AGAINST


def pocketed(simulation: Mapping[str, Any], npc_id: str, cost: int) -> PurseChanged:
    from app.apps.rpg.rules.economy import market_trade

    account = (market_trade.household_of_person(simulation, npc_id, "sink:bribes")
               if market_trade.active(simulation) else "sink:bribes")
    return PurseChanged(delta_copper=-cost, reason="bribe", counterparty=account)


def turned_down(simulation: Mapping[str, Any], law_id: str, npc_id: str, *, turn_key: str
                ) -> tuple[list[StateChange], str]:
    """The coin refused: a ``bribery`` offence, identified at once, and what they think of the hero for it."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.intrigue.marks import before

    act = ActCommitted(act_id=f"act:{turn_key}:bribery", law_id=law_id, kind="bribery",
                       place_id=routines.hero_location(simulation), victim_id=npc_id,
                       companions=routines.with_hero(simulation), outcome="done", day=L.today(simulation),
                       minute=L.now(simulation))
    act = before(simulation, act, npc_id)
    return [act, *R.reported(simulation, act.model_dump(), how="caught"),
            RegardChanged(npc_id=npc_id, name=_name(simulation, npc_id), delta=REFUSED_REGARD,
                          reason="crime:bribe_refused")], R.incident_of(act.act_id)


__all__ = ["AGAINST", "Bribe", "GREEDY", "bribe", "guard_to_bribe", "offence_to_drop", "pocketed", "price",
           "turned_down", "would_take"]
