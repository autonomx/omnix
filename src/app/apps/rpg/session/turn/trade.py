"""Trade on the pipeline (RQ-2.3): the economy's trade rule (``rules/economy/trade.py``) says what buying or selling
does; this adapts its outcome to the turn (counted, ten minutes, its lines for the narrator)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state.changes import StateChange, TimeAdvanced, TradeRemembered, TurnCounted
from app.apps.rpg.rules.economy.trade import ABSENT, TradeOutcome, buy, sell, swap
from app.apps.rpg.foundation.state import access as _sections

MINUTES_PER_TICK = 10


@dataclass(frozen=True)
class TradeResolution:
    changes: list[StateChange]
    lines: list[str]
    refused: bool = False
    minutes: int = MINUTES_PER_TICK
    kind: str = ""


def resolve_trade(document: Mapping[str, Any], target_id: str, party_id: str = "", *, selling: bool = False,
                  quantity: int | None = None, bundles: bool = False,
                  eaters: tuple[str, ...] = (), given: str = "",
                  given_quantity: int | None = None) -> TradeResolution | None:
    """The trade the reading names (the offer or thing, and the seller or buyer, by id), or ``None`` in a world
    without an economy section (the older path's). ``given``: a thing carried that pays for the offer, a swap."""
    simulation = _d(_sections.simulation_state_of(document))
    outcome = (swap(simulation, given, target_id, party_id, given_quantity, quantity) if given and not selling else
               sell(simulation, target_id, party_id, quantity, bundles=bundles) if selling else
               buy(simulation, target_id, party_id, quantity, bundles=bundles, eaters=eaters))
    if outcome is None:
        return None
    counted = TurnCounted(turn_count=_sections.turn_count_of(document) + 1)
    if outcome.kind == ABSENT:
        return TradeResolution([counted], outcome.lines, refused=True, kind=outcome.kind, minutes=0)
    minutes = max(MINUTES_PER_TICK, outcome.minutes)
    lines = [*_woken(simulation, party_id, outcome), *outcome.lines]
    return TradeResolution([counted, TimeAdvanced(ticks=max(1, -(-minutes // MINUTES_PER_TICK)), minutes=minutes),
                            *outcome.changes],
                           lines, refused=outcome.refused, kind=outcome.kind, minutes=minutes)


def _woken(simulation: Mapping[str, Any], party_id: str, outcome: TradeOutcome) -> list[str]:
    """Said first of a seller or a buyer who was asleep: at midnight a dealer asleep behind a shutter was told as
    serving at the counter."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.notice import asleep

    dealt = next((change.provider_id for change in outcome.changes if isinstance(change, TradeRemembered)), "")
    who, world = dealt or party_id, _d(_sections.world_model_of(simulation))
    npc = _d(_d(world.get("npcs")).get(who))
    if not npc or npc.get("dead") or not asleep(world, who, routines.clock(simulation)):
        return []
    return [f"{npc.get('name') or 'The one you deal with'} was asleep, and wakes to deal with you."]


__all__ = ["ABSENT", "TradeResolution", "resolve_trade"]
