"""Staying where a flood or a wildfire has come (docs/rpg/design/living-nature.md, 4.4). Pure.

The truth decides what the hours cost and when an act is cut short; only what the hero knows refuses them an act or has
it asked about first. A spot on the way counts as a taken place while its road is closed.

The hours at a place at the height of a wildfire are counted from the minute the fire came there, one blow for each
fourth of them, so many short turns cost what one long one does. A flood costs none: one stands above it and waits.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.core.wayside_spots import is_wayside, route_id_of, route_of, wayside_spot
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import HpChanged, StateChange
from app.apps.rpg.rules.nature.course import HEIGHT, HOUR, SIGN, events_of
from app.apps.rpg.rules.nature.known import Belief, believed, name_of
from app.apps.rpg.rules.nature.land import FLOOD, WILDFIRE, routes
from app.apps.rpg.rules.wayside import HAZARD_DAMAGE

EACH = 4 * HOUR  # one blow for each four hours in the fire
OF_HOURS = 2 * HOUR  # an act this long is one of hours: nobody begins it where they know the water or the fire is


def _road(simulation: Mapping[str, Any], place: str) -> str:
    """The road a spot on the way is on; "" for an ordinary place."""
    spot = wayside_spot(place) if is_wayside(place) else None
    return route_id_of(route_of(routes(simulation), spot) or {}) if spot is not None else ""


def _from(simulation: Mapping[str, Any], event: Mapping[str, Any], place: str) -> int | None:
    """The minute an event comes to a place, None for one it never takes."""
    road = _road(simulation, place)
    at = [int(row.get("from") or 0) for row in map(_d, _l(event.get("taken")))
          if (road in _l(row.get("roads")) if road else row.get("place_id") == place)]
    return min(at) if at else None


def comes(simulation: Mapping[str, Any], events: Iterable[Mapping[str, Any]], place: str, start: int, end: int
          ) -> tuple[int, str] | None:
    """The first minute inside (start, end) a flood or a fire comes to a place, with which of them it is; None when none
    does."""
    at = [(taken, _s(event["kind"])) for event in events if (taken := _from(simulation, event, place)) is not None
          and start < taken < min(end, int(event["after_from"]))]
    return min(at) if at else None


def segment(simulation: Mapping[str, Any], *, before: int, after: int, road_until: int = 0, away: bool = False
            ) -> tuple[list[StateChange], list[str]]:
    """What a stretch of the turn's time at a burning place costs: a blow for each fourth hour it crosses, never the last
    of the hero's health. Nothing for the time on the road, nor for the world's time while the player is away."""
    if away or not events_of(simulation):
        return [], []
    from app.apps.rpg.rules.weather import hero_place

    here, start = hero_place(simulation), max(before, road_until)
    hp = int(_d(_sections.player_state_of(simulation)).get("hp") or 0)
    lost = 0
    for event in events_of(simulation):
        came = _from(simulation, event, here) if event["kind"] == WILDFIRE else None
        if came is None:
            continue
        ends = min(after, int(event["after_from"]) - 1)
        for hours in range(max(0, (start - came) // EACH) + 1, (ends - came) // EACH + 1):
            lost += deterministic_roll(f"nature.staying|{int(_sections.rng_seed_of(simulation) or 0) % 2**64}|"
                                       f"{event['id']}|{hours}", *HAZARD_DAMAGE)
    lost = min(lost, max(0, hp - 1))
    if not lost:
        return [], []
    return [HpChanged(delta=-lost)], [f"The heat and the smoke here cost you {lost} health."]


def _of(simulation: Mapping[str, Any], place: str, minute: int, what: str) -> Belief | None:
    road = _road(simulation, place)
    return next((held for held in believed(simulation, minute)
                 if (held.roads.get(road) if road else held.places.get(place)) == what), None)


def known_taken(simulation: Mapping[str, Any], place: str, minute: int) -> Belief | None:
    """The event the hero knows has the place they are at."""
    return _of(simulation, place, minute, HEIGHT)


def known_sign(simulation: Mapping[str, Any], place: str, minute: int) -> Belief | None:
    """The event whose sign the hero saw at the place they are at, and nothing worse since."""
    held = _of(simulation, place, minute, SIGN)
    return held if held is not None and held.stage == SIGN else None


def refusal(simulation: Mapping[str, Any], place: str, minutes: int, minute: int) -> str:
    """Why an act of hours isn't begun at a place the hero knows is under water or burning; "" when it may be."""
    held = known_taken(simulation, place, minute) if minutes >= OF_HOURS else None
    if held is None:
        return ""
    where = name_of(simulation, place, here=place) or "this stretch of the road"
    stands = f"There is high water at {where}" if held.kind == FLOOD else f"The country about {where} is burning"
    return f"{stands}: this is no place to spend hours."


def warning(simulation: Mapping[str, Any], place: str, minutes: int, minute: int) -> str:
    """What is said before an act of more than two hours where the sign is; "" when there is nothing to say."""
    held = known_sign(simulation, place, minute) if minutes > OF_HOURS else None
    if held is None:
        return ""
    return ("The water is rising here, and this takes hours." if held.kind == FLOOD
            else "There is smoke over this place, and this takes hours.")


__all__ = ["EACH", "OF_HOURS", "comes", "known_sign", "known_taken", "refusal", "segment", "warning"]
