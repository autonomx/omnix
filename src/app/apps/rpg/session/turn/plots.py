"""Where a building can be put, for the turn (docs/rpg/design/building-and-places.md, sections 8.1 and 9.2): the free lots of
the town the hero asks in, off its drawn map. The rules draw no maps, so whoever asks them hands these in."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.places import orders, plots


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


__all__ = ["lots_to_buy", "plots_here"]
