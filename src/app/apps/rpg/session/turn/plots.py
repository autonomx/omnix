"""Where a building can be put, for the turn (docs/rpg/design/building-and-places.md, sections 8.1 and 9.2): the free lots of
the town the hero asks in, off its drawn map. The rules draw no maps, so whoever asks them hands these in."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, coin_book
from app.apps.rpg.foundation.state.changes import BuildingOpened, BuildingRevised, StateChange
from app.apps.rpg.rules.economy import market_trade, works
from app.apps.rpg.rules.places import orders, plots
from app.apps.rpg.rules.places.authored import BRIDGE


def plots_here(session: Mapping[str, Any]) -> plots.Lots:
    """The free lots where the hero is; None, and no map drawn, where nobody answers for plots or there is no town."""
    market, _ = orders.asker(_d(_sections.simulation_state_of(session)))
    return _lots(session, market)


def lots_to_buy(session: Mapping[str, Any]) -> plots.Lots:
    """The free lots a building bought here can turn out to stand on: the houses of the town's people last."""
    simulation = _d(_sections.simulation_state_of(session))
    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    return _lots(session, market, homes_last=True)


def _lots(session: Mapping[str, Any], market: str, *, homes_last: bool = False) -> plots.Lots:
    if not market or not plots.lots_matter(_d(_sections.simulation_state_of(session)), market):
        return None
    from app.apps.rpg.genesis.worlds.campaign_drawn_maps import free_town_lots

    return free_town_lots(session, market, homes_last=homes_last)


def public_lots(session: Mapping[str, Any], changes: Sequence[StateChange]) -> list[StateChange]:
    """A lot for each public work ``changes`` opened, asked on the campaign they are in (section 10.1): the lowest that
    is free, and only where more are free than the hero has plots left, so that a council never builds on their last.
    A bridge has none, and a work without one is no place."""
    simulation = _d(_sections.simulation_state_of(session))
    opened = [change.work_id for change in changes if isinstance(change, BuildingOpened)
              and change.row.get("kind") == works.RAISE and change.row.get("lot") is None]
    if not opened:
        return []
    rows = works.open_rows(market_trade.book_of(simulation))
    made: list[StateChange] = []
    for work_id in opened:
        row = _d(rows.get(work_id))
        settlement = _s(row.get("settlement"))
        if not row or _d(row.get("plan")).get("building") == BRIDGE:
            continue
        lots = sorted(_lots(session, settlement) or ())
        if len(lots) > plots.left(simulation, settlement):
            made.append(BuildingRevised(work_id=work_id, row={
                **{key: value for key, value in row.items() if key != coin_book.CASH}, "lot": lots[0][0]}))
    return made


__all__ = ["lots_to_buy", "plots_here", "public_lots"]
