"""Version 49 (docs/rpg/design/travel-modes.md, section 14): travel modes.

What a running campaign is given once:

- **Spots on a road name their route.** Every place id stored anywhere in the document that is a spot of the older
  form (``wayside:<step>:<a>|<b>``) becomes the same spot on the first route between its places, which is what it
  meant (``foundation/core/wayside_spots.route_qualified``): the hero's place, people's, visited places, presence,
  what the hero knows, encounters, as string values and as keys alike. Stores outside the document are not changed:
  they are read with a fallback to the old id (``world/map_drawn.design_key``).
- **Rides, eras and lines** (phases 1b to 2): see ``upgrade_rides``.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.core.wayside_spots import WAYSIDE_PREFIX, route_qualified, wayside_spot
from app.apps.rpg.foundation.state import access as _sections


def upgrade_travel_modes(document: dict[str, Any]) -> dict[str, Any]:
    """The document as version 49 keeps it."""
    simulation = _sections.simulation_state_of(document)
    model = _sections.world_model_of(simulation) if isinstance(simulation, dict) else None
    routes = model.get("routes") if isinstance(model, dict) else None
    routes = routes if isinstance(routes, list) else []
    qualified = _qualify(document, routes)
    document.clear()
    document.update(qualified)
    from app.apps.rpg.session.upgrades.travel_rides import upgrade_rides

    return upgrade_rides(document)


def _qualify(value: Any, routes: list[Any]) -> Any:
    """``value`` with every older spot id given its route, keys kept in their places."""
    if isinstance(value, str):
        return route_qualified(value, routes) if value.startswith(WAYSIDE_PREFIX) and wayside_spot(value) else value
    if isinstance(value, list):
        return [_qualify(item, routes) for item in value]
    if isinstance(value, dict):
        return {(_qualify(key, routes) if isinstance(key, str) else key): _qualify(item, routes)
                for key, item in value.items()}
    return value


__all__ = ["upgrade_travel_modes"]
