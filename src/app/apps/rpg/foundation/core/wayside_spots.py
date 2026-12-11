"""A spot on the road between two places, as its id names it (docs/rpg/design/maps.md, "Wayside grounds"; Q-83).

A hero whose journey stops partway stands at ``wayside:<step>:<first>|<second>``: the road's two places in sorted
order and the twentieth of the way from the first. The id's grammar lives here so that the rules (a spot's sky,
weather-and-seasons.md 2.3) and the world's map (``world/map_wayside.py``) read it the same way. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass

WAYSIDE_PREFIX = "wayside:"
STEPS = 20  # a spot is a twentieth of its road
_ENDS = "|"


@dataclass(frozen=True)
class WaysideSpot:
    """A spot named by ``wayside_id``: the road's two places in sorted order and the twentieth of the way from the
    first (1 to 19)."""

    location_id: str
    ends: tuple[str, str]
    step: int

    @property
    def along(self) -> float:
        return self.step / STEPS

    @property
    def nearer(self) -> str:
        """The end the spot is nearer to (the first up to halfway)."""
        return self.ends[0] if self.step * 2 <= STEPS else self.ends[1]


def wayside_id(from_id: str, to_id: str, along: float) -> str:
    """The spot ``along`` (0 to 1) of the way from ``from_id`` to ``to_id``, to the nearest twentieth, never at either
    end (a stop there is at the place)."""
    first, second = sorted((str(from_id), str(to_id)))
    share = float(along) if first == str(from_id) else 1.0 - float(along)
    step = min(STEPS - 1, max(1, round(share * STEPS)))
    return f"{WAYSIDE_PREFIX}{step:02d}:{first}{_ENDS}{second}"


def wayside_spot(location_id: object) -> WaysideSpot | None:
    """The spot a location id names, or ``None`` for any other place."""
    text = str(location_id or "")
    if not text.startswith(WAYSIDE_PREFIX):
        return None
    step, _, pair = text.removeprefix(WAYSIDE_PREFIX).partition(":")
    first, sep, second = pair.partition(_ENDS)
    if not (step.isdigit() and len(step) == 2 and sep and first and second and first < second):
        return None
    if not 1 <= int(step) < STEPS:
        return None
    return WaysideSpot(location_id=text, ends=(first, second), step=int(step))


def is_wayside(location_id: object) -> bool:
    return wayside_spot(location_id) is not None
