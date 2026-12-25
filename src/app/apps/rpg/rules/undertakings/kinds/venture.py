"""``venture``: a stall of one's own (docs/rpg/design/undertakings.md, sections 5 and 16). Pure.

It answers ``wants_out`` and ``short``. It must have a trade the market takes and its sum. There is no roll: it opens
when everything is there, and then lives by the market's own days (``rules/economy/ventures.py``).

Its steps: ``find_place``, an hour at the market; ``raise_sum``, a day at a time for up to ``RAISE_DAYS``, from the
settlement's households at most a hundredth of their cash a day and nothing while they hold less than half of what
they started with; ``get_tool``, an hour at the market for the stall's goods. A sum not raised in time leaves it still
short: it fails, its pot goes back to the households, and the trouble stays open.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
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

KIND = "venture"
ANSWERS = ("wants_out", "short")
LAWLESS = False


def weight(character: Any) -> int:
    """How much it draws someone: greed and the want of caution, three more for a leaning to gain or daring."""
    extra = 3 if character.leaning in (("gain", "for"), ("daring", "for")) else 0
    return character.trait("greed") + (6 - character.trait("caution")) + extra


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """Whether it can be done here at all: an economy, someone who doesn't sell yet, a trade the market takes."""
    from app.apps.rpg.rules.economy import market_trade, ventures
    from app.apps.rpg.rules.occupation import handed_from

    if not market_trade.active(simulation) or ventures.sells(simulation, npc_id) or handed_from(simulation, npc_id):
        return []  # who was handed a counter keeps it (relocate)
    return ventures.trades(simulation, settlement)


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    """Its record, with its steps planned; None when no hour can be found for them in the week."""
    from app.apps.rpg.rules import meeting_places as M
    from app.apps.rpg.rules.economy import ventures
    from app.apps.rpg.rules.undertakings.kinds.talk import why_of
    from app.apps.rpg.rules.undertakings.steps import plan

    place = M.anchor_of(simulation, settlement)
    if not place:
        return None
    first = plan(simulation, npc_id, place, day + 1, settlement)
    if first is None:
        return None
    second = plan(simulation, npc_id, place, first["from"] // 1440 + 1, settlement)
    if second is None:
        return None
    group, keys = trade
    steps = [
        {"step": "s1", "does": "find_place", "who": npc_id, "at": place, **first},
        {"step": "s2", "does": "raise_sum", "who": npc_id, "at": "", "from": (day + 1) * 1440,
         "to": (day + 1 + F.RAISE_DAYS) * 1440, "state": "under_way", "needs": {"sum": ventures.sum_for(simulation,
                                                                                                         settlement)}},
        {"step": "s3", "does": "get_tool", "who": npc_id, "at": place, **second},
    ]
    return {"id": undertaking_id, "kind": KIND, "settlement": settlement,
            "members": [{"npc_id": npc_id, "role": "leader", "since": day}],
            "aim": {"trade": group, "deals": sorted(keys), "market": settlement, "place": place,
                    "sum": ventures.sum_for(simulation, settlement)},
            "why": why_of(trouble), "steps": steps, "stage": "getting_ready", "since": day,
            "pot": pot_of(undertaking_id)}


def _step(undertaking: Mapping[str, Any], name: str) -> dict[str, Any]:
    return next((_d(row) for row in _l(undertaking.get("steps")) if _s(_d(row).get("step")) == name), {})


def _start_cash(simulation: Mapping[str, Any], settlement: str) -> int:
    from app.apps.rpg.rules.economy import market_trade

    place = _d(_d(market_trade.model_of(simulation).get("settlements")).get(settlement))
    return int(place.get("start_cash") or 0)


def saved(simulation: Mapping[str, Any], settlement: str, wanted: int) -> int:
    """What a pot may draw from its settlement's households today (section 6): at most a hundredth of their cash, and
    nothing while they hold less than half of what they started with."""
    from app.apps.rpg.rules.economy import market_trade

    households = _book.households_of(settlement)
    cash = _book.cash_of(market_trade.book_of(simulation), households)
    if cash * F.SAVING_FLOOR_PARTS < _start_cash(simulation, settlement):
        return 0
    return max(0, min(wanted, cash // F.SAVING_SHARE))


def raised(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    """The sum raised a day at a time: done once the pot holds it, failed when the days are up and it doesn't."""
    from app.apps.rpg.rules.economy import market_trade

    undertaking_id = _s(undertaking.get("id"))
    settlement = _s(undertaking.get("settlement"))
    raising = _step(undertaking, "s2")
    if _s(raising.get("state")) != "under_way" or int(raising.get("from") or 0) > today * 1440:
        return []
    pot = _s(undertaking.get("pot"))
    have = _book.cash_of(market_trade.book_of(simulation), pot) if pot else 0
    wanted = int(_d(undertaking.get("aim")).get("sum") or 0)
    coins = saved(simulation, settlement, wanted - have)
    minute = today * 1440
    source = _book.households_of(settlement) if coins else ""
    if have + coins >= wanted:
        return [StepTaken(undertaking_id=undertaking_id, step_id="s2", state="done", minute=minute, coins=coins,
                          from_account=source, gave={"finding": "sum", "value": have + coins})]
    if minute >= int(raising.get("to") or 0):
        return [StepTaken(undertaking_id=undertaking_id, step_id="s2", state="failed", minute=minute, coins=coins,
                          from_account=source, gave={"finding": "sum", "value": have + coins})]
    if coins:
        return [StepTaken(undertaking_id=undertaking_id, step_id="s2", state="under_way", minute=minute, coins=coins,
                          from_account=source)]
    return []


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    """Everything there, it opens, and what it was for is answered; a step failed or spoiled, it ends without one."""
    from app.apps.rpg.rules.economy import market_trade, ventures
    from app.apps.rpg.rules.undertakings.kinds.talk import trouble_of
    from app.apps.rpg.rules.undertakings.steps import SETTLED

    undertaking_id = _s(undertaking.get("id"))
    settlement = _s(undertaking.get("settlement"))
    pot = _s(undertaking.get("pot"))
    have = _book.cash_of(market_trade.book_of(simulation), pot) if pot else 0
    states = {_s(_d(row).get("step")): _s(_d(row).get("state")) for row in _l(undertaking.get("steps"))}
    failed = next((name for name, state in sorted(states.items()) if state == "failed"), "")
    if failed:
        return ended(undertaking, today, "failed", {"step": failed}, have, settlement)
    if not all(state in SETTLED for state in states.values()):
        return []
    spoiled = [name for name, state in sorted(states.items()) if state == "spoiled"]
    if spoiled:  # the hero's doing, seen by nobody: there is nothing left to do and it can't open
        return ended(undertaking, today, "failed", {"spoiled": spoiled}, have, settlement)
    trade = _s(_d(undertaking.get("aim")).get("trade"))
    if trade in ventures.taken(simulation, settlement, exclude=undertaking_id):
        return ended(undertaking, today, "dropped", {"trade": trade}, have, settlement)
    trouble = trouble_of(simulation, undertaking)
    answered = ([TroubleSettled(trouble_id=_s(trouble.get("id")), how="answered", day=today)]
                if trouble.get("state") == "open" else [])
    return [*ventures.opened(simulation, undertaking, today), *answered,
            UndertakingSettled(undertaking_id=undertaking_id, result="worked", cause={"step": "s3"}, day=today),
            UndertakingEnded(undertaking_id=undertaking_id, day=today)]


def stake_of(undertaking: Mapping[str, Any]) -> int:
    """What the hero put toward its sum (``moves.help``): theirs again if it ends without a stall, or when the stall
    is taken down (section 6)."""
    return sum(int(_d(one).get("coins") or 0) for one in _l(_d(undertaking.get("hero")).get("did"))
               if _s(_d(one).get("move")) == "help")


def ended(undertaking: Mapping[str, Any], today: int, result: str, cause: Mapping[str, Any], have: int,
          settlement: str) -> list[StateChange]:
    """It ends without a stall: the hero's stake goes back to them, what else its pot raised to the households,
    then it is over."""
    undertaking_id = _s(undertaking.get("id"))
    out: list[StateChange] = [UndertakingSettled(undertaking_id=undertaking_id, result=result, cause=dict(cause),
                                                 day=today)]
    stake = min(have, stake_of(undertaking))
    if stake:
        out.append(PurseChanged(delta_copper=stake, reason="a stake paid back", counterparty=_s(undertaking.get("pot"))))
        have -= stake
    if have:
        out.append(MarketGoodsMoved(transfers=[{"from": _s(undertaking.get("pot")),
                                                "to": _book.households_of(settlement), "amount": have,
                                                "why": "a venture given up"}]))
    out.append(UndertakingEnded(undertaking_id=undertaking_id, day=today))
    return out


__all__ = ["ANSWERS", "KIND", "LAWLESS", "begun", "ended", "stake_of", "means", "raised", "saved", "settled", "weight"]
