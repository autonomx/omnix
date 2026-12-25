"""The roads a flood or a wildfire closes, and those it leaves slow (docs/rpg/design/living-nature.md, 4.3). Pure.

Two readings of the same question. **By truth**: what the events' records say of a minute, asked by whoever sets out on
a road then (the hero, a line, a cab, a rider with word). **As known**: only what the hero believes, asked by every
planner and teller, so that a plan never speaks of a flood nobody has told them about.

Only ways over the ground are closed: a road that is also a boat's way stays open to the boat.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.rules.nature.course import AFTER, DAY, HEIGHT, events_of, stage, taken_at
from app.apps.rpg.rules.nature.known import believed

GROUND_WAYS = frozenset({"road", "track", "rail"})
SLOW = 2  # a road open again is walked at twice its time until the event has ended
TRUTH, KNOWN, LEFT_OUT = "truth", "known", ""


def _by_truth(simulation: Mapping[str, Any], minute: int, what: str) -> dict[str, str]:
    return {road: event["id"] for event in events_of(simulation) if stage(event, minute) == what
            for row in taken_at(event, minute) for road in row["roads"]}


def _as_known(simulation: Mapping[str, Any], minute: int, what: str) -> dict[str, str]:
    return {road: held.event_id for held in believed(simulation, minute)
            for road, held_as in held.roads.items() if held_as == what}


def closed(simulation: Mapping[str, Any], minute: int, *, events: str = TRUTH) -> dict[str, str]:
    """Each road closed at a minute, with the event that closes it."""
    if events == LEFT_OUT or not events_of(simulation):
        return {}
    return (_by_truth if events == TRUTH else _as_known)(simulation, minute, HEIGHT)


def closed_on(simulation: Mapping[str, Any], day: int) -> set[str]:
    """The roads closed in some hour of a day, by the truth: what a day's trade goes by."""
    start = day * DAY
    return {road for event in events_of(simulation) if start < event["after_from"]
            for row in event["taken"] if row["from"] < start + DAY for road in row["roads"]}


def slow(simulation: Mapping[str, Any], minute: int, *, events: str = TRUTH) -> dict[str, str]:
    """Each road open again and still slow at a minute, with the event it is slow from."""
    if events == LEFT_OUT or not events_of(simulation):
        return {}
    still = (_by_truth if events == TRUTH else _as_known)(simulation, minute, AFTER)
    shut = closed(simulation, minute, events=events)
    return {road: event_id for road, event_id in still.items() if road not in shut}


__all__ = ["GROUND_WAYS", "KNOWN", "LEFT_OUT", "SLOW", "TRUTH", "closed", "closed_on", "slow"]
