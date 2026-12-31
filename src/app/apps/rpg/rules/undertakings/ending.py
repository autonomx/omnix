"""Ending a plan that is already settled (docs/rpg/design/life-stories.md, section 4, *Turning points*). Pure.

A plan is settled in one change and ended in another. Three kinds go on for a while once settled (a burglar's haul is
kept, a wrong is worked off a piece at a time) and end themselves by their own ``follows``. Every other kind has
nothing left to do: ``over`` empties its pot and ends it on the day its settlement's plans are looked at, whoever
stopped it and however.

**Where the pot goes.** For a sum being raised that has been paid (``need_answered``), the pot is part of what was
paid: what came in beyond the sum goes back to the hero, up to what they had put in, and the rest where a sum raised
goes. For anything else, a stall and a plan made for a wish among them, the hero has their whole stake back. The sum is
the trouble's, or the plan's own when the trouble has been forgotten since.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import MarketGoodsMoved, PurseChanged, StateChange, UndertakingEnded
from app.apps.rpg.foundation.state.undertakings_book import stake_of
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.undertakings.kinds import raise_coin, talk

ENDS_ITSELF = ("burgle", "revenge", "sabotage")  # the kinds whose ``follows`` still has something to do


def pot_holds(simulation: Mapping[str, Any], undertaking: Mapping[str, Any]) -> int:
    pot = _s(undertaking.get("pot"))
    return _book.cash_of(market_trade.book_of(simulation), pot) if pot else 0


def given_back(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], have: int) -> int:
    """What of the pot goes back to the hero, now that the plan is over without having done what it was for."""
    stake = min(have, stake_of(undertaking))
    cause = _d(_d(undertaking.get("end")).get("cause"))
    if _s(undertaking.get("kind")) != raise_coin.KIND or not cause.get("need_answered"):
        return stake
    trouble = talk.trouble_of(simulation, undertaking)
    total = int(trouble.get("sum") or _d(undertaking.get("aim")).get("sum") or 0)
    paid = int(trouble["found"]) if "found" in trouble else total  # with nothing noted as found, all of it was given
    return min(stake, max(0, paid + have - total))


def over(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    """A settled plan of a kind that has nothing left to do: its pot emptied, then ended."""
    if not undertaking.get("end") or _s(undertaking.get("kind")) in ENDS_ITSELF:
        return []
    have = pot_holds(simulation, undertaking)
    back = given_back(simulation, undertaking, have)
    pot = _s(undertaking.get("pot"))
    out: list[StateChange] = []
    if back:
        out.append(PurseChanged(delta_copper=back, reason="a stake paid back", counterparty=pot))
    if have > back:
        out.append(MarketGoodsMoved(transfers=[{
            "from": pot, "to": _book.households_of(_s(undertaking.get("settlement"))), "amount": have - back,
            "why": "a plan stopped"}]))
    return [*out, UndertakingEnded(undertaking_id=_s(undertaking.get("id")), day=today)]


__all__ = ["ENDS_ITSELF", "given_back", "over", "pot_holds"]
