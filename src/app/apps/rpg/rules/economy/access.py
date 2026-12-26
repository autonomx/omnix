"""How well trade reaches a place (docs/rpg/design/economy.md). Pure.

Trade access is a figure of the causal runtime's regions. A place whose own region keeps one goes by it. A town in no
such region, or in one that keeps none, is served by its roads, so it goes by the worst of the regions they lead into.
What shops charge (``trade.price_of``) and whether a keeper runs short because of the road (``life_stories/road.py``)
both read ``trade_into``, so the two never disagree about the same road.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.settlements import settlement_of

CHOKED_TRADE = 40  # under this trade access a region's shops charge more


def _cells(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_d(simulation.get("causal_world_runtime")).get("state")).get("cells"))


def trade_access(simulation: Mapping[str, Any], location_id: str) -> float | None:
    """The causal runtime's trade access of the region a place is in; ``None`` where it keeps none."""
    region = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(location_id)).get("region_id"))
    value = _d(_d(_cells(simulation).get(region)).get("values")).get("trade_access")
    return float(value) if isinstance(value, (int, float)) else None


def _next_to(world: Mapping[str, Any], place: str) -> list[str]:
    """The first place on each road out of the town ``place`` is in."""
    town, out = settlement_of(world, place), set()
    if not town:
        return []
    for row in map(_d, _l(world.get("routes"))):
        ends = (_s(row.get("from")), _s(row.get("to")))
        inside = [settlement_of(world, end) == town for end in ends]
        if inside[0] != inside[1]:
            out.add(ends[1] if inside[0] else ends[0])
    return sorted(out)


def trade_into(simulation: Mapping[str, Any], place: str) -> float | None:
    """How well trade reaches ``place``: its own region's trade access, or where that keeps none, the worst of the
    regions the roads out of its town lead into. ``None`` where nothing says."""
    own = trade_access(simulation, place)
    if own is not None or not _cells(simulation):
        return own
    world = _d(_sections.world_model_of(simulation))
    near = [access for one in _next_to(world, place) if (access := trade_access(simulation, one)) is not None]
    return min(near, default=None)


def choked(simulation: Mapping[str, Any], place: str) -> bool | None:
    """Whether trade into ``place`` is choked; ``None`` where nothing says."""
    access = trade_into(simulation, place)
    return None if access is None else access < CHOKED_TRADE


__all__ = ["CHOKED_TRADE", "choked", "trade_access", "trade_into"]
