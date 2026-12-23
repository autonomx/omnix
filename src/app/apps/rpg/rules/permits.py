"""Permits for restricted roads (docs/rpg/design/travel-modes.md, phase 3; Q-338).

A route's ``requires`` names an access the hero must hold to take it. The world may author each in
``travel.permits`` (``id``, ``name``, ``description``, ``price`` in meals x1000, ``sold_in``: a settlement); one it
does not author is a "Travel permit" at two meals, sold in the settlement nearest the routes that need it among those
the hero can reach from the start without a permit (an authored ``sold_in`` beyond every gate is moved there too), so
no permit is sold only behind the road it opens; only a world with no settlement reachable from its start without one
falls back to the nearest settlement, wherever it is. A permit is an item with a ``permit`` field (``world/travel_graph.held_access``), sold by the settlement's permit
office, kept and never used up. A line's passengers need none: the line holds its own.

Pure: it reads the world model and returns the resolved permits.
"""
from __future__ import annotations

from collections import deque
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

K = 1000
PRICE_K = 2 * K  # an unauthored permit's price: two meals
NAME = "Travel permit"
PRICE_BAND = (0, 50 * K)  # an authored permit's price, in meals x1000


def _settlement(world_model: Mapping[str, Any], place: str) -> str:
    location = _d(_d(world_model.get("locations")).get(place))
    return _s(_d(location.get("land")).get("settlement"))


def _neighbours(world_model: Mapping[str, Any], *, open_only: bool) -> dict[str, set[str]]:
    """Each place's neighbours by road; ``open_only``: only the roads open at the start, each the way it runs (no
    permit, no story flag it waits for)."""
    from app.apps.rpg.rules.lines import routes_of
    from app.apps.rpg.rules.ways import one_way, requires_of

    near: dict[str, set[str]] = {}
    for route in routes_of(world_model).values():
        if open_only and (requires_of(route) or _l(route.get("required_flags"))):
            continue
        origin, target = _s(route.get("from")), _s(route.get("to"))
        near.setdefault(origin, set()).add(target)
        if not (open_only and one_way(route)):
            near.setdefault(target, set()).add(origin)
    return near


def open_from_start(world_model: Mapping[str, Any]) -> set[str]:
    """The places the hero can reach from the world's start without any permit: every place when the start is
    not named."""
    start = _s(world_model.get("start_location_id"))
    if not start:
        return set(_d(world_model.get("locations")))
    near = _neighbours(world_model, open_only=True)
    seen, queue = {start}, deque([start])
    while queue:
        for there in near.get(queue.popleft(), ()):
            if there not in seen:
                seen.add(there)
                queue.append(there)
    return seen


def nearest_settlement(world_model: Mapping[str, Any], starts: list[str], reachable: set[str]) -> str:
    """The settlement nearest ``starts`` by roads (fewest roads, then id), the place's own when it is one, among
    the places reachable from the start without a permit; any settlement when none of them is."""
    near = _neighbours(world_model, open_only=False)
    for allowed in (reachable, None):
        seen = set(starts)
        queue = deque(sorted(starts))
        while queue:
            level = sorted(queue)
            queue.clear()
            found = sorted({_settlement(world_model, place) for place in level
                            if allowed is None or place in allowed} - {""})
            if found:
                return found[0]
            for place in level:
                for there in sorted(near.get(place, ())):
                    if there not in seen:
                        seen.add(there)
                        queue.append(there)
    return ""


def needed(world_model: Mapping[str, Any]) -> dict[str, list[str]]:
    """Each access the world's routes require, with the places at the ends of the routes that need it."""
    from app.apps.rpg.rules.lines import routes_of
    from app.apps.rpg.rules.ways import requires_of

    found: dict[str, list[str]] = {}
    for route in routes_of(world_model).values():
        for need in requires_of(route):
            ends = found.setdefault(need, [])
            ends += [place for place in (_s(route.get("from")), _s(route.get("to"))) if place and place not in ends]
    return dict(sorted(found.items()))


def resolved(authored: Mapping[str, Any], world_model: Mapping[str, Any], meal: int) -> list[dict[str, Any]]:
    """The world's permits, one for each access its routes require: the world's own (inside its price band, sold in
    one of its settlements), else a "Travel permit" at two meals sold in the nearest settlement to the roads that
    need it. Its price in whole copper at the world's meal."""
    from app.apps.rpg.rules.rides import half_up

    own = {_s(_d(row).get("id")): _d(row) for row in _l(authored.get("permits")) if _s(_d(row).get("id"))}
    rows = []
    reachable = open_from_start(world_model)
    for need, ends in needed(world_model).items():
        row = own.get(need, {})
        price_k = row.get("price")
        if not isinstance(price_k, int) or isinstance(price_k, bool) or not PRICE_BAND[0] <= price_k <= PRICE_BAND[1]:
            price_k = PRICE_K
        sold_in = _s(row.get("sold_in"))
        if not sold_in or not any(_settlement(world_model, place) == sold_in for place in reachable):
            sold_in = nearest_settlement(world_model, ends, reachable)
        rows.append({"id": need, "name": _s(row.get("name")) or NAME,
                     "description": _s(row.get("description")) or "Leave to travel a road the law keeps.",
                     "price": max(1, half_up(price_k * max(1, meal), K)), "sold_in": sold_in})
    return rows


def permits_of(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The campaign's resolved permits (``world_model.travel.permits``)."""
    world = _d(_sections.world_model_of(simulation))
    return [_d(row) for row in _l(_d(world.get("travel")).get("permits")) if _s(_d(row).get("id"))]


def permit_of(simulation: Mapping[str, Any], permit_id: str) -> dict[str, Any]:
    return next((row for row in permits_of(simulation) if row["id"] == permit_id), {})


__all__ = ["K", "NAME", "PRICE_K", "nearest_settlement", "needed", "open_from_start", "permit_of", "permits_of", "resolved"]
