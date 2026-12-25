"""A witness's price for keeping quiet (docs/rpg/design/crime-and-law.md, section 7, row 7). Pure.

A greedy onlooker asks a fifth of the fine (``HushAsked``), by the end of the day. The hero pays it as any ask is paid
(the ``pay`` family, aimed at ``hush:<act>|<npc>``, which the scene lists among what people here ask): the coin goes
to the witness's account (section 0c) and the hush is settled ``paid`` (``HushSettled``), so the law's tick sets
their report aside. Unpaid by the end of the day, the tick reports it.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import HushSettled, PurseChanged
from app.apps.rpg.foundation.state.reads import people_of
from app.apps.rpg.foundation.state.world_view import world_view
from app.apps.rpg.rules.crime import law as L

HUSH_PREFIX = "hush:"


def hush_id(act_id: str, npc_id: str) -> str:
    return f"{HUSH_PREFIX}{act_id}|{npc_id}"


def open_hushes(simulation: Mapping[str, Any], npc_id: str = "") -> list[dict[str, Any]]:
    """The hushes still open and in time, oldest first (of ``npc_id`` when given)."""
    day = L.today(simulation)
    rows = [_d(row) for row in _d(L.state(simulation).get(LB.HUSHED)).values()]
    return sorted((row for row in rows if row.get("status") == LB.OPEN and int(row.get("due_day") or 0) >= day
                   and (not npc_id or row.get("npc_id") == npc_id)),
                  key=lambda row: (_s(row.get("act_id")), _s(row.get("npc_id"))))


def hush_name(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[str, ...]:
    """How a line may name a hush: the witness's silence."""
    from app.apps.rpg.rules.economy.trade import coins

    people = people_of(simulation)
    name = _s(_d(people.get(_s(row.get("npc_id")))).get("name")) or "the witness"
    return (f"{name}'s silence ({coins(int(row.get('coins') or 0), simulation)})", f"{name}'s price",
            f"keep {name} quiet")


def pay_hush(simulation: Mapping[str, Any], target_id: str) -> Any:
    """The hush paid: its coin to the witness, and settled. Refused when it isn't open, they aren't here, or the
    purse can't cover it."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.asked_coin import Payment
    from app.apps.rpg.rules.economy.trade import coins, purse

    key = target_id.removeprefix(HUSH_PREFIX)
    row = next((row for row in open_hushes(simulation) if f"{row.get('act_id')}|{row.get('npc_id')}" == key), None)
    if row is None:
        return Payment(lines=["No one here wants paying for their silence."], refused=True)
    npc = _s(row.get("npc_id"))
    name = world_view(simulation).person(npc).called("They")
    if npc not in routines.present_now(simulation)[1]:
        return Payment(lines=[f"{name} isn't here to pay."], refused=True)
    price = int(row.get("coins") or 0)
    if purse(simulation) < price:
        return Payment(lines=[f"You don't have {coins(price, simulation)} for {name}."], refused=True)
    account = (market_trade.household_of_person(simulation, npc, "sink:law") if market_trade.active(simulation)
               else "sink:law")
    return Payment([PurseChanged(delta_copper=-price, reason="hush money", counterparty=account),
                    HushSettled(act_id=_s(row.get("act_id")), npc_id=npc, paid=True)],
                   [f"You press {coins(price, simulation)} into {name}'s hand. They saw nothing."])


__all__ = ["HUSH_PREFIX", "hush_id", "hush_name", "open_hushes", "pay_hush"]
