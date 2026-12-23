"""``raise_coin``: raising a sum one owes or is short of (docs/rpg/design/undertakings.md, section 5). Pure.

It answers its leader's own ``owes`` and ``short``, the sum the trouble names, and needs an economy to draw from. One
step, ``raise_sum``, a day at a time for up to ``RAISE_DAYS``, by venture's rule (``venture.saved``): from the
settlement's households at most a hundredth of their cash a day, nothing while they hold less than half of what they
started with; the hero may put coin toward it, as toward a venture. **Raised**: the trouble is settled (paid) and the
pot goes to the households, whom a debt between townsfolk is owed to in the economy (section 6). **Not in time**: the
trouble stays open, the hero's stake goes back to them and the rest to the households.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import (
    MarketGoodsMoved,
    PurseChanged,
    StateChange,
    StepTaken,
    TroubleSettled,
    UndertakingEnded,
    UndertakingSettled,
)
from app.apps.rpg.foundation.state.undertakings_book import pot_of
from app.apps.rpg.rules.undertakings import figures as F
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "raise_coin"
ANSWERS = ("owes", "short")
LAWLESS = False


def weight(character: Any) -> int:
    return character.trait("caution") + (6 - character.trait("greed")) + 1


def _wanted(trouble: Mapping[str, Any]) -> int:
    """What is to be raised: the sum, less what has been found for it since (``need.unfound``)."""
    from app.apps.rpg.rules.life_stories import switch
    from app.apps.rpg.rules.undertakings.need import unfound

    return unfound(trouble) if switch.on() else int(trouble.get("sum") or 0)


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    return int(trouble.get("sum") or 0) > 0


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    from app.apps.rpg.rules.economy import market_trade

    return [("work", [])] if market_trade.active(simulation) else []


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    total = _wanted(trouble)
    if total <= 0:
        return None
    steps = [{"step": "s1", "does": "raise_sum", "who": npc_id, "at": "", "from": (day + 1) * T.DAY,
              "to": (day + 1 + F.RAISE_DAYS) * T.DAY, "state": "under_way", "needs": {"sum": total}}]
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"sum": total, "for": _s(trouble.get("kind"))}, steps=steps,
                    pot=pot_of(undertaking_id))


def _have(simulation: Mapping[str, Any], undertaking: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.economy import market_trade

    pot = _s(undertaking.get("pot"))
    return _book.cash_of(market_trade.book_of(simulation), pot) if pot else 0


def raised(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    """Venture's day of raising, on its one step."""
    from app.apps.rpg.rules.undertakings.kinds.venture import saved

    step = _d(next(iter(undertaking.get("steps") or ()), {}))
    if _s(step.get("state")) != "under_way" or int(step.get("from") or 0) > today * T.DAY:
        return []
    uid, settlement = _s(undertaking.get("id")), _s(undertaking.get("settlement"))
    trouble = T.trouble_of(simulation, undertaking)
    have, wanted = _have(simulation, undertaking), int(_d(undertaking.get("aim")).get("sum") or 0)
    if trouble:  # coin given or lent for it since the plan began is found, and needs no raising
        wanted = min(wanted, _wanted(trouble))
    coins = saved(simulation, settlement, wanted - have)
    minute = today * T.DAY
    source = _book.households_of(settlement) if coins else ""
    if have + coins >= wanted:
        return [StepTaken(undertaking_id=uid, step_id="s1", state="done", minute=minute, coins=coins,
                          from_account=source, gave={"finding": "sum", "value": have + coins})]
    if minute >= int(step.get("to") or 0):
        return [StepTaken(undertaking_id=uid, step_id="s1", state="failed", minute=minute, coins=coins,
                          from_account=source, gave={"finding": "sum", "value": have + coins})]
    if coins:
        return [StepTaken(undertaking_id=uid, step_id="s1", state="under_way", minute=minute, coins=coins,
                          from_account=source)]
    return []


follows = T.follows


def _paid_out(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], have: int, *, back: bool
              ) -> list[StateChange]:
    """The pot emptied: the hero's stake back to them when it failed (``back``), the rest to the households."""
    from app.apps.rpg.rules.undertakings.kinds.venture import stake_of

    pot, settlement = _s(undertaking.get("pot")), _s(undertaking.get("settlement"))
    out: list[StateChange] = []
    stake = min(have, stake_of(undertaking)) if back else 0
    if stake:
        out.append(PurseChanged(delta_copper=stake, reason="a stake paid back", counterparty=pot))
        have -= stake
    if have:
        out.append(MarketGoodsMoved(transfers=[{"from": pot, "to": _book.households_of(settlement), "amount": have,
                                                "why": "a sum raised and paid" if not back else "a sum not raised"}]))
    return out


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    uid = _s(undertaking.get("id"))
    have = _have(simulation, undertaking)
    if T.failed(undertaking):
        return [UndertakingSettled(undertaking_id=uid, result="failed", cause={"step": "s1"}, day=today),
                *_paid_out(simulation, undertaking, have, back=True), UndertakingEnded(undertaking_id=uid, day=today)]
    if not T.done(undertaking):
        return []
    trouble = T.trouble_of(simulation, undertaking)
    settle = ([TroubleSettled(trouble_id=_s(trouble.get("id")), how="paid", day=today)]
              if trouble.get("state") == "open" else [])
    return [*settle, UndertakingSettled(undertaking_id=uid, result="worked", cause={"raised": have}, day=today),
            *_paid_out(simulation, undertaking, have, back=False), UndertakingEnded(undertaking_id=uid, day=today)]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "begun", "follows", "means", "raised", "settled", "takes", "weight"]
