"""Where a building can be put, for the turn (docs/rpg/design/building-and-places.md, section 8.1): the free lots of the
town the hero asks in, off its drawn map. The rules draw no maps, so whoever asks them hands these in."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.places import orders, plots


def plots_here(session: Mapping[str, Any]) -> plots.Lots:
    """The free lots where the hero is; None, and no map drawn, where nobody answers for plots or there is no town."""
    simulation = _d(_sections.simulation_state_of(session))
    market, _ = orders.asker(simulation)
    if not market or not plots.lots_matter(simulation, market):
        return None
    from app.apps.rpg.genesis.worlds.campaign_drawn_maps import free_town_lots

    return free_town_lots(session, market)


__all__ = ["plots_here"]
