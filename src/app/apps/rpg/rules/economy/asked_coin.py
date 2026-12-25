"""Coin paid for what a person asks (real-people.md, 2): the hero pays an open ask, once."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import PurseChanged, StateChange
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.trade import coins, purse

PAY_MINUTES = 2  # handing over the coin a person asked for


@dataclass(frozen=True)
class Payment:
    """Coin paid for what a person asks (real-people.md, 2), or why it was not."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    minutes: int = PAY_MINUTES


def pay_ask(simulation: Mapping[str, Any], ask_id: str) -> Payment:
    """The hero pays the coin an open ask names, as ``PurseChanged`` with the reason ``ask:<ask_id>`` (the ask step
    records it met). Refused, with nothing recorded, when the ask is met, granted, closed or no longer stands, when
    its person isn't present, or when the purse can't cover it."""
    from app.apps.rpg.rules.dialogue import asks

    row = asks.ask(simulation, ask_id)
    name = asks.person_name(simulation, _s(row.get("npc_id"))) or "They"
    if not row:
        return Payment(lines=["No one here asked that of you."], refused=True)
    status = _s(row.get("status"))
    if status == "met" and not asks.why_dead(simulation, row):
        return Payment(lines=[f"{name} already has what they asked of you."], refused=True)
    if status != "open" or asks.why_dead(simulation, row):
        return Payment(lines=[f"{name} asks nothing of you for that now."], refused=True)
    amount = asks.coin_asked(row, simulation)
    if amount <= 0:
        return Payment(lines=[f"{name} wants no coin for that."], refused=True)
    present = set(_l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")))
    if _s(row.get("npc_id")) not in present:
        return Payment(lines=[f"{name} isn't here to pay."], refused=True)
    from app.apps.rpg.rules.intrigue.gate import joins, only_knows

    if joins(simulation, _s(row.get("subject"))) and (stranger := only_knows(simulation, _s(row.get("npc_id")))):
        return Payment(lines=[stranger], refused=True)
    if purse(simulation) < amount:
        return Payment(lines=[f"You don't have {coins(amount, simulation)} for {name}."], refused=True)
    return Payment([PurseChanged(delta_copper=-amount, reason=f"{asks.PAY_REASON}{ask_id}",
                                 counterparty=market_trade.household_of_person(simulation, _s(row.get("npc_id")), "sink:ask"))],
                   [f"You pay {name} {coins(amount, simulation)}."])


__all__ = ["PAY_MINUTES", "Payment", "pay_ask"]
