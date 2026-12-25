"""Where a place lies: its ground, the settlement it is in and the region that holds it.

One definition for every rule that asks it. It reads the world and nothing else, so any rule may import it at its top.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.reads import hero_location, place_row, world_of

LAND = "land"  # a world model place's ground (``world/map_atlas.place_fields``): kind, site, size, setting, ...


def land_of(place: Mapping[str, Any]) -> dict[str, Any]:
    """A world model place's ground: kind, site, size, setting, terrain, settlement (absent ones "")."""
    return _d(place.get(LAND))


def settlement_of(world: Mapping[str, Any], place_id: str) -> str:
    """The settlement a place is in; "" for a place in none (a site, a road) and for no place."""
    return _s(land_of(place_row(world, place_id)).get("settlement"))


def settlement_at(simulation: Mapping[str, Any], place_id: str) -> str:
    """``settlement_of`` in a campaign's world."""
    return settlement_of(world_of(simulation), place_id)


def region_at(simulation: Mapping[str, Any], place_id: str) -> str:
    """``region_holding`` in a campaign's world; "" for no place."""
    return region_holding(world_of(simulation), place_id) if place_id else ""


def region_holding(world: Mapping[str, Any], place: str) -> str:
    """A place's region: its own ``region_id``, else its settlement's; a region's id is its own."""
    row = place_row(world, place)
    if row:
        return _s(row.get("region_id")) or _s(place_row(world, settlement_of(world, place)).get("region_id"))
    regions = {_s(_d(item).get("region_id")) for item in _d(world.get("locations")).values()}
    return place if place in regions else ""


def settlement_here(simulation: Mapping[str, Any]) -> str:
    """The settlement the hero's place belongs to, '' on the road or in the wilds."""
    return settlement_of(world_of(simulation), hero_location(simulation))


__all__ = ["LAND", "land_of", "region_at", "region_holding", "settlement_at", "settlement_here",
           "settlement_of"]
