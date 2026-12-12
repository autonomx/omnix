"""A spot on the road between two places, as its id names it (docs/rpg/design/maps.md, "Wayside grounds"; Q-83).

A hero whose journey stops partway stands at ``wayside:<step>:<first>|<second>#<route>``: the road's two places in
sorted order, the twentieth of the way from the first, and the route it is on (travel-modes.md, section 5: two routes
between the same places are two roads, and a spot on one is not on the other). An id without ``#<route>`` is the
older form, before version 49: it names the first route between its places, and the version's upgrade gives it its
route (``route_qualified``). The id's grammar lives here so that the rules (a spot's sky, weather-and-seasons.md 2.3)
and the world's map (``world/map_wayside.py``) read it the same way. Pure.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

WAYSIDE_PREFIX = "wayside:"
STEPS = 20  # a spot is a twentieth of its road
_ENDS = "|"
_ROUTE = "#"


@dataclass(frozen=True)
class WaysideSpot:
    """A spot named by ``wayside_id``: the road's two places in sorted order, the twentieth of the way from the
    first (1 to 19), and its route's id ("" in an id of the older form)."""

    location_id: str
    ends: tuple[str, str]
    step: int
    route: str = ""

    @property
    def along(self) -> float:
        return self.step / STEPS

    @property
    def nearer(self) -> str:
        """The end the spot is nearer to (the first up to halfway)."""
        return self.ends[0] if self.step * 2 <= STEPS else self.ends[1]

    @property
    def pair_id(self) -> str:
        """The spot's id in the older form, without its route: what stores outside the document kept it under
        before version 49 (travel-modes.md, section 14)."""
        return f"{WAYSIDE_PREFIX}{self.step:02d}:{self.ends[0]}{_ENDS}{self.ends[1]}"


def wayside_id(from_id: str, to_id: str, along: float, route: str = "") -> str:
    """The spot ``along`` (0 to 1) of the way from ``from_id`` to ``to_id`` on ``route``, to the nearest twentieth,
    never at either end (a stop there is at the place)."""
    first, second = sorted((str(from_id), str(to_id)))
    share = float(along) if first == str(from_id) else 1.0 - float(along)
    step = min(STEPS - 1, max(1, round(share * STEPS)))
    tail = f"{_ROUTE}{route}" if route else ""
    return f"{WAYSIDE_PREFIX}{step:02d}:{first}{_ENDS}{second}{tail}"


def wayside_spot(location_id: object) -> WaysideSpot | None:
    """The spot a location id names, or ``None`` for any other place."""
    text = str(location_id or "")
    if not text.startswith(WAYSIDE_PREFIX):
        return None
    step, _, rest = text.removeprefix(WAYSIDE_PREFIX).partition(":")
    pair, has_route, route = rest.partition(_ROUTE)
    first, sep, second = pair.partition(_ENDS)
    if not (step.isdigit() and len(step) == 2 and sep and first and second and first < second):
        return None
    if not 1 <= int(step) < STEPS or (has_route and not route):
        return None
    return WaysideSpot(location_id=text, ends=(first, second), step=int(step), route=route)


def is_wayside(location_id: object) -> bool:
    return wayside_spot(location_id) is not None


def route_id_of(route: Mapping[str, Any]) -> str:
    """A route's id: its own, else one made of its two places (a world that names none: ``<from>~<to>``)."""
    own = str(route.get("id") or "")
    return own or f"{route.get('from') or ''}~{route.get('to') or ''}"


def route_of(routes: Iterable[Any], spot: WaysideSpot) -> dict[str, Any]:
    """The route a spot is on: the one its id names, else (an id of the older form) the first route between its
    places; {} when there is none."""
    rows = [dict(row) for row in routes if isinstance(row, Mapping)]
    if spot.route:
        return next((row for row in rows if route_id_of(row) == spot.route), {})
    ends = set(spot.ends)
    return next((row for row in rows if {str(row.get("from") or ""), str(row.get("to") or "")} == ends), {})


def route_qualified(location_id: object, routes: Iterable[Any]) -> str:
    """A place id with a spot of the older form given its route (the first between its places, which is what it
    meant: travel-modes.md, section 14); any other id as it is."""
    text = str(location_id or "")
    spot = wayside_spot(text)
    if spot is None or spot.route:
        return text
    route = route_of(routes, spot)
    return f"{text}{_ROUTE}{route_id_of(route)}" if route else text
