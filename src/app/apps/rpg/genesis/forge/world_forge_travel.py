"""How a forged world's roads are travelled (docs/rpg/design/travel-modes.md, phase 3; Q-342).

A forged place's ``travel_route_signature`` may name the ``way`` its roads are travelled by and the
``required_access`` they need. At publication its routes are written into the topology with those ways and, for a
permit, ``requires: ["permit:<region>"]``; every route no one can walk, and every ``public_transit`` one, gets a line
in the canon's ``travel.lines`` (the era's role for its way, both ends its stops, a daily service each way, its
figures at the middle of its role's bands); the world's ``travel.era`` is the era its genre names. A route whose line
would not pass validation stays a road, so what is published and what is played agree.

Pure: it reads the canon and the topology and returns them with the world's travel written in.
"""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

from .world_forge_spatial_routes import signature_way

JOINED = "route:joined:"  # a road made at a campaign's start to a place left unreached: never the world's own
DEPARTS = {"forward": 8 * 60, "back": 13 * 60}
ROLE_BY_WAY = {"water": ("boat", "ship"), "rail": ("rail",), "air": ("air",), "road": ("coach",), "track": ("caravan",)}


def _middle(band: Any, way: str) -> int:
    from app.apps.rpg.rules.lines import band_for

    low, high = band_for(band, way)
    return (int(low) + int(high)) // 2


def _signature(canon: Mapping[str, Any], place: str) -> dict[str, Any]:
    return _d(_d(_d(canon.get("entities")).get(place)).get("travel_route_signature"))


def _region(locations: list[dict[str, Any]], place: str) -> str:
    return _s(next((row for row in locations if _s(row.get("id")) == place), {}).get("region_id"))


def _name(locations: list[dict[str, Any]], place: str) -> str:
    return _s(next((row for row in locations if _s(row.get("id")) == place), {}).get("name")) or place


def _line(route: Mapping[str, Any], role: str, locations: list[dict[str, Any]]) -> dict[str, Any]:
    from app.apps.rpg.rules.lines import BANDS

    band = BANDS[role]
    way = _s(_l(route.get("ways"))[0]) if _l(route.get("ways")) else "road"
    route_id, origin, target = _s(route.get("id")), _s(route.get("from")), _s(route.get("to"))
    line = {"id": f"forge-line:{route_id.removeprefix('route:')}",
            "name": f"The {role} between {_name(locations, origin)} and {_name(locations, target)}",
            "role": role, "ways": [way], "home": origin, "stops": [origin, target], "legs": [[route_id]],
            "pace": _middle(band["pace"], way), "capacity": _middle(band["capacity"], way),
            "fare": _middle(band["fare"], way), "guards": _middle(band["guards"], way), "meals": False,
            "services": [{"direction": direction, "departs": minute} for direction, minute in DEPARTS.items()]}
    if _middle(band["berths"], way):
        line["berths"] = min(_middle(band["berths"], way), line["capacity"])
    if band["ride_fare"] is not None:
        line["ride_fare_k"] = _middle(band["ride_fare"], way)
        line["ride_space"] = _middle(band["ride_space"], way)
    return line


def forged_travel(canon: Mapping[str, Any], topology: Mapping[str, Any], world: Mapping[str, Any]
                  ) -> tuple[dict[str, Any], dict[str, Any]]:
    """The canon and topology with the world's travel written in: routes with their ways and permits, lines where
    no one can walk or the signature names public transit, and the era. A world whose places name no way or access
    is returned as it was."""
    from app.apps.rpg.genesis.worlds.published_finds import without_hidden
    from app.apps.rpg.genesis.worlds.published_world_setup import published_locations, published_routes
    from app.apps.rpg.rules.eras import era_of
    from app.apps.rpg.rules.lines import BANDS, out_of_band, routes_of
    from app.apps.rpg.rules.rides import KITS
    from app.apps.rpg.rules.ways import WALKABLE

    locations = without_hidden(published_locations(canon, dict(topology), ()))
    base = [dict(route) for route in published_routes(SimpleNamespace(topology=topology), canon, locations)
            if not _s(route.get("id")).startswith(JOINED)]
    signed: list[tuple[dict[str, Any], bool]] = []
    changed = False
    for route in base:
        ends = [_signature(canon, _s(route.get("to"))), _signature(canon, _s(route.get("from")))]
        named = next(((ways, permit, transit) for ways, permit, transit in map(signature_way, ends)
                      if ways or permit or transit), ((), False, False))
        ways, permit, transit = named
        row = dict(route)
        if ways and "ways" not in row:
            row["ways"] = list(ways)
        if permit and "requires" not in row:
            region = _region(locations, _s(route.get("to"))) or "world"
            row["requires"] = [f"permit:{region}"]
        changed = changed or row != route
        signed.append((row, transit))
    era = era_of({**dict(world), "travel": _d(canon.get("travel"))})
    roles = KITS[era]["line_roles"]
    routes = [row for row, _ in signed]
    lines: list[dict[str, Any]] = []
    for index, (row, transit) in enumerate(signed):
        walkable = not row.get("ways") or bool(set(row["ways"]) & set(WALKABLE))
        if walkable and not transit:
            continue
        way = _s(_l(row.get("ways"))[0]) if row.get("ways") else "road"
        made = None
        for role in [*ROLE_BY_WAY.get(way, ()), *roles]:
            if role not in roles or role == "cab" or way not in BANDS[role]["ways"]:
                continue
            line = _line(row, role, locations)
            if not out_of_band(line, routes_of({"routes": routes})):
                made = line
                break
        if made is not None:
            lines.append(made)
            changed = True
        elif not walkable:  # no line can serve it: it stays a road
            routes[index] = {key: value for key, value in row.items() if key != "ways"}
    if not changed:
        return dict(canon), dict(topology)
    travel = {**_d(canon.get("travel")), "era": era}
    if lines:
        travel["lines"] = [*_l(travel.get("lines")), *lines]
    return {**dict(canon), "travel": travel}, {**dict(topology), "routes": routes}


__all__ = ["forged_travel"]
