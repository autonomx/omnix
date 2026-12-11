"""Depth-scaled spatial route contracts for generation and certification."""
from __future__ import annotations

import re
from typing import Any, Mapping

_COMPONENTS = (
    "travel_time_band",
    "access_mode",
    "route_blocker",
    "failure_condition",
    "capacity_class",
    "information_delay",
)
_TRAVEL_TIME_BANDS = (
    "local_minutes",
    "district_hour",
    "cross_region_hours",
    "overnight",
    "multi_day",
)
_ACCESS_MODES = (
    "foot_route",
    "public_transit",
    "controlled_vehicle",
    "water_crossing",
    "rail_corridor",
    "portal_gate",
)
_ROUTE_BLOCKERS = (
    "checkpoint",
    "weather_window",
    "permit_required",
    "damaged_infrastructure",
    "hostile_patrol",
    "keyed_threshold",
)
_FAILURE_CONDITIONS = (
    "closure",
    "delay",
    "reroute",
    "breakdown",
    "interdiction",
    "misroute",
)
_CAPACITY_CLASSES = (
    "individual",
    "small_group",
    "convoy",
    "public_flow",
    "freight_limited",
)
_INFORMATION_DELAYS = (
    "immediate_local",
    "minutes",
    "hours",
    "next_day",
    "intermittent",
)
_DEPTH_ROUTE_TARGETS = {
    "quick": 3,
    "standard": 5,
    "epic": 8,
}


# The physical way a place's roads are travelled by, and the access they need (travel-modes.md, phase 3; Q-342):
# optional beside the components, so older signatures and the model's profiles stay valid.
_WAYS = ("road", "track", "water", "rail", "air")
_REQUIRED_ACCESS = ("none", "permit")
_ACCESS_WAYS = {
    "foot_route": ("road", "track"),
    "public_transit": _WAYS,
    "controlled_vehicle": ("road",),
    "water_crossing": ("water",),
    "rail_corridor": ("rail",),
    "portal_gate": (),
}


def _category(value: Any) -> str:
    return "_".join(re.findall(r"[a-z0-9]+", str(value or "").casefold()))


def route_way_findings(signature: Mapping[str, Any]) -> tuple[str, ...]:
    """Why a signature's ``way`` and ``required_access`` do not agree with its ``access_mode`` (none when they do,
    or when it names neither)."""
    mode = _category(signature.get("access_mode"))
    way = _category(signature.get("way"))
    access = _category(signature.get("required_access"))
    found: list[str] = []
    if way:
        if way not in _WAYS:
            found.append("travel_route_way_invalid")
        elif mode in _ACCESS_WAYS and way not in _ACCESS_WAYS[mode]:
            found.append(f"travel_route_way_not_{mode}")
    if access:
        if access not in _REQUIRED_ACCESS:
            found.append("travel_route_access_invalid")
        elif access == "permit" and mode != "controlled_vehicle":
            found.append("travel_route_permit_needs_controlled_vehicle")
    if mode == "controlled_vehicle" and (way or access) and access != "permit":
        found.append("travel_route_controlled_vehicle_needs_permit")
    return tuple(found)


def signature_way(signature: Mapping[str, Any]) -> tuple[tuple[str, ...], bool, bool]:
    """What a signature says of its roads, when it agrees with itself: the ways (none when it names none), whether
    a permit is needed, and whether it is public transit. A ``portal_gate`` names nothing (it stays out)."""
    if not isinstance(signature, Mapping) or route_way_findings(signature):
        return (), False, False
    mode = _category(signature.get("access_mode"))
    if mode == "portal_gate":
        return (), False, False
    way = _category(signature.get("way"))
    return ((way,) if way else ()), _category(signature.get("required_access")) == "permit", mode == "public_transit"


def spatial_route_components() -> tuple[str, ...]:
    return _COMPONENTS


def minimum_route_count(place_count: int, depth: str) -> int:
    """Return the connected-graph floor plus a depth-scaled route portfolio floor."""

    count = max(0, int(place_count))
    if count < 2:
        return 0
    maximum = count * (count - 1) // 2
    connected_floor = count - 1
    depth_floor = _DEPTH_ROUTE_TARGETS.get(str(depth).casefold(), 5)
    return min(maximum, max(connected_floor, depth_floor))


def deterministic_spatial_route_signature(index: int) -> dict[str, Any]:
    """Return one stable, bounded travel signature for deterministic generation."""

    return {
        "travel_time_band": _TRAVEL_TIME_BANDS[index % len(_TRAVEL_TIME_BANDS)],
        "access_mode": _ACCESS_MODES[(index * 5 + 1) % len(_ACCESS_MODES)],
        "route_blocker": _ROUTE_BLOCKERS[(index * 5 + 2) % len(_ROUTE_BLOCKERS)],
        "failure_condition": _FAILURE_CONDITIONS[
            (index * 5 + 3) % len(_FAILURE_CONDITIONS)
        ],
        "capacity_class": _CAPACITY_CLASSES[
            (index * 3 + 1) % len(_CAPACITY_CLASSES)
        ],
        "information_delay": _INFORMATION_DELAYS[
            (index * 3 + 2) % len(_INFORMATION_DELAYS)
        ],
        **_deterministic_way(_ACCESS_MODES[(index * 5 + 1) % len(_ACCESS_MODES)], index),
    }


def _deterministic_way(mode: str, index: int) -> dict[str, str]:
    """The way and access the deterministic profile writes from a signature's ``access_mode`` (travel-modes.md,
    phase 3): a foot route a road or a track by its index, public transit and a controlled vehicle a road (the
    vehicle's with a permit), a crossing water, a corridor rail; a portal names no way."""
    if mode == "portal_gate":
        return {"required_access": "none"}
    way = ("road", "track")[index % 2] if mode == "foot_route" else _ACCESS_WAYS[mode][0]
    return {"way": way, "required_access": "permit" if mode == "controlled_vehicle" else "none"}


__all__ = [
    "deterministic_spatial_route_signature",
    "minimum_route_count",
    "route_way_findings",
    "signature_way",
    "spatial_route_components",
]
