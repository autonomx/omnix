"""The ground a flood or a wildfire can take, and the roads of the country (docs/rpg/design/living-nature.md, 4.1, 4.2).
Pure.

Only **open country** burns or floods: outdoors, nobody's, under a sky, with land of its own that says what it is. An
author has the last word on floods: a place's ``floods`` true (a quay or an underpass, in a settlement too) or false.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.wayside_spots import route_id_of
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

FLOOD, WILDFIRE = "flood", "wildfire"
KINDS = (FLOOD, WILDFIRE)
WET_LAND = frozenset({"water", "coast", "swamp"})
DRY_LAND = frozenset({"forest", "jungle", "hills", "fields"})
_BELOW = frozenset({"cave", "mine", "crypt", "cellar", "sewer"})  # the kinds of site that lie underground
_GROUND_WAYS = frozenset({"road", "track", "rail"})  # what an event can close; water and air stay open


def places(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.world_model_of(simulation)).get("locations"))


def routes(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(route) for route in _l(_d(_sections.world_model_of(simulation)).get("routes"))]


def region_of(simulation: Mapping[str, Any], place: str) -> str:
    return _s(_d(places(simulation).get(place)).get("region_id"))


def underground(simulation: Mapping[str, Any], place: str) -> bool:
    from app.apps.rpg.rules.ecology import site_kind_of, terrain_of

    return terrain_of(simulation, place) == "underground" or site_kind_of(simulation, place) in _BELOW


def roofed(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether a place is indoors, in a site's room, an opening's own inside (``<place>:interior``) or underground."""
    from app.apps.rpg.rules.weather import sheltered

    return ":interior" in place or sheltered(simulation, place) or underground(simulation, place)


def under_sky(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether a place is outdoors and has weather."""
    from app.apps.rpg.rules.weather import controlled_place

    row = _d(places(simulation).get(place))
    return bool(row) and not controlled_place(row) and not roofed(simulation, place)


def settlement(simulation: Mapping[str, Any], place: str) -> str:
    """The settlement a place is in, its own id for one that is a settlement; "" for a place in none."""
    from app.apps.rpg.rules.ecology import _land
    from app.apps.rpg.rules.places.condition import settlement_of

    return settlement_of(simulation, place) or (place if _s(_land(_d(places(simulation).get(place))).get("settlement")) else "")


def _own_land(row: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.ecology import _land

    return bool(_s(row.get("habitat_terrain")) or _s(_land(row).get("setting")) or _s(_land(row).get("terrain")))


def open_country(simulation: Mapping[str, Any], place: str) -> bool:
    from app.apps.rpg.rules.places.condition import is_building

    return (_own_land(_d(places(simulation).get(place))) and not settlement(simulation, place)
            and under_sky(simulation, place) and not is_building(simulation, place))


def flood_ground(simulation: Mapping[str, Any], place: str) -> bool:
    """Open country by water, or any place under the sky its author marked: a quay somebody trades on too."""
    from app.apps.rpg.rules.ecology import terrain_of

    said = _d(places(simulation).get(place)).get("floods")
    if isinstance(said, bool):
        return said and under_sky(simulation, place)
    return terrain_of(simulation, place) in WET_LAND and open_country(simulation, place)


def fire_ground(simulation: Mapping[str, Any], place: str) -> bool:
    from app.apps.rpg.rules.ecology import terrain_of

    return terrain_of(simulation, place) in DRY_LAND and open_country(simulation, place)


def takes(simulation: Mapping[str, Any], kind: str, place: str) -> bool:
    """Whether a place is ground for an event of a kind (what burnt lately is left to ``course``)."""
    return flood_ground(simulation, place) if kind == FLOOD else fire_ground(simulation, place)


def ground(simulation: Mapping[str, Any], kind: str, region: str) -> list[str]:
    """The places of a region an event of a kind can take, by id."""
    return [place for place, row in sorted(places(simulation).items())
            if region and _s(_d(row).get("region_id")) == region and takes(simulation, kind, place)]


def joined(simulation: Mapping[str, Any], place: str) -> list[str]:
    """The places one road from a place, by id."""
    found = set()
    for route in routes(simulation):
        ends = (_s(route.get("from")), _s(route.get("to")))
        if place in ends:
            found.add(ends[1] if ends[0] == place else ends[0])
    return sorted(found - {place, ""})


def regions_about(simulation: Mapping[str, Any], region: str) -> list[str]:
    """A region and those one road from it, by id."""
    found = {region}
    for route in routes(simulation):
        ends = {region_of(simulation, _s(route.get("from"))), region_of(simulation, _s(route.get("to")))}
        if region in ends:
            found |= ends
    return sorted(found - {""})


def by_ground(route: Mapping[str, Any]) -> bool:
    """Whether a route is taken over the ground: by road, track or rail."""
    from app.apps.rpg.rules.ways import ways_of

    return bool(set(ways_of(route)) & _GROUND_WAYS)


def country_road(simulation: Mapping[str, Any], route: Mapping[str, Any]) -> bool:
    """Whether a flood or a fire can close a route (4.2): over the ground, with neither end in a building, a site's room
    or underground, and not a lane between two places of one settlement."""
    ends = (_s(route.get("from")), _s(route.get("to")))
    if not by_ground(route) or not all(end in places(simulation) for end in ends):
        return False
    if any(roofed(simulation, end) for end in ends):
        return False
    homes = {settlement(simulation, end) for end in ends}
    return len(homes) > 1 or homes == {""}


def country_roads(simulation: Mapping[str, Any], place: str) -> list[dict[str, Any]]:
    """The country roads that meet at a place, by id."""
    return sorted((route for route in routes(simulation) if place in (_s(route.get("from")), _s(route.get("to")))
                   and country_road(simulation, route)), key=route_id_of)


__all__ = ["DRY_LAND", "FLOOD", "KINDS", "WET_LAND", "WILDFIRE", "by_ground", "country_road", "country_roads",
           "fire_ground", "flood_ground", "ground", "joined", "open_country", "places", "region_of", "regions_about",
           "routes", "settlement", "takes", "under_sky"]
