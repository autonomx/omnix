"""The ``nature`` part of the simulation (docs/rpg/design/living-nature.md, section 6): written by its changes alone.

``told``: the last day each region's sign of creatures on the move was shown, ``{region: day}``.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s

TOLD = "told"


class NatureRefused(ValueError):
    """A change the part can't take."""


def _days(raw: Any) -> dict[str, int]:
    return {_s(key): int(day) for key, day in _d(raw).items() if isinstance(day, int)}


def part_of(raw: Any) -> dict[str, Any]:
    raw = _d(raw)
    return {**raw, TOLD: _days(raw.get(TOLD))}


def apply(raw: Any, change: Any) -> dict[str, Any]:
    """The part after a change; ``NatureRefused`` for one it can't take."""
    part = part_of(raw)
    kind = change.type
    if kind == "nature_sign_told":
        if part[TOLD].get(change.region_id, -1) >= change.day:
            raise NatureRefused("that region's sign was shown that day already")
        part[TOLD][change.region_id] = change.day
    else:
        raise NatureRefused(f"no such change: {kind}")
    return part


def told_on(part: Mapping[str, Any], region_id: str) -> int | None:
    """The last day a region's sign was shown."""
    day = _d(part.get(TOLD)).get(region_id)
    return day if isinstance(day, int) else None


__all__ = ["NatureRefused", "TOLD", "apply", "part_of", "told_on"]
