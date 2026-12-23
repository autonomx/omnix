"""The ``place_works`` part of a campaign (building-and-places.md, 14): the condition of the world's buildings, what
the hero knows of it, what was put up and taken down since. Pure: a change in, the part it leaves out.

``{"conditions": {place: {condition, cause, by, since, was, line}}, "hero_knows": {place: {condition, minute}},
"left": {settlement or place: minute}, "raised": {place: row}, "cleared": {place: {name, kind, settlement, day}},
"count": the last number given to a place, "queue": [ids of works that wait], "outcomes": {an author's outcome: the
day it came about}}``. A place with no row is ``sound``.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .changes_places import PlaceConditionChanged, PlaceConditionKnown

CONDITIONS, HERO_KNOWS, LEFT = "conditions", "hero_knows", "left"
RAISED, CLEARED, COUNT, QUEUE, OUTCOMES = "raised", "cleared", "count", "queue", "outcomes"
SOUND, DAMAGED, SHUT, RUINED, GONE = "sound", "damaged", "shut", "ruined", "cleared"
STEPS = (SOUND, DAMAGED, SHUT, RUINED)
OUT_OF_USE = frozenset({SHUT, RUINED})


class PlacesRefused(ValueError):
    """A change the part can't take."""


def empty() -> dict[str, Any]:
    return {CONDITIONS: {}, HERO_KNOWS: {}, LEFT: {}, RAISED: {}, CLEARED: {}, COUNT: 0, QUEUE: [], OUTCOMES: {}}


def rows(part: Any, key: str) -> dict[str, Any]:
    """One of the part's maps, {} for a campaign without it."""
    held = part.get(key) if isinstance(part, Mapping) else None
    return held if isinstance(held, dict) else {}


def condition_in(part: Any, place_id: str) -> str:
    """A place's own condition as the part has it: ``cleared`` for one that was taken down."""
    if place_id in rows(part, CLEARED):
        return GONE
    row = rows(part, CONDITIONS).get(place_id)
    return str(row.get("condition") or SOUND) if isinstance(row, Mapping) else SOUND


def worse(one: str, other: str) -> str:
    return max(one, other, key=lambda name: STEPS.index(name) if name in STEPS else len(STEPS))


def stepped(condition: str, steps: int) -> str:
    """``condition`` moved ``steps`` down; a ruin stays one."""
    return STEPS[min(len(STEPS) - 1, STEPS.index(condition) + max(0, steps))]


def apply(part: Mapping[str, Any], change: PlaceConditionChanged | PlaceConditionKnown) -> dict[str, Any]:
    held = {**empty(), **part}
    if isinstance(change, PlaceConditionChanged):
        return _condition(held, change)
    return _known(held, change)


def _condition(held: dict[str, Any], change: PlaceConditionChanged) -> dict[str, Any]:
    now = condition_in(held, change.place_id)
    if now == GONE:
        raise PlacesRefused(f"{change.place_id} was taken down")
    if now == change.condition:
        raise PlacesRefused(f"{change.place_id} is {now} already")
    kept = dict(rows(held, CONDITIONS))
    if change.condition == SOUND:
        kept.pop(change.place_id, None)
    else:
        kept[change.place_id] = {"condition": change.condition, "cause": change.cause, "by": change.by,
                                 "since": change.day, "was": now, "line": change.line}
    came = {**rows(held, OUTCOMES), **({change.outcome: change.day} if change.outcome else {})}
    return {**held, CONDITIONS: kept, OUTCOMES: came}


def _known(held: dict[str, Any], change: PlaceConditionKnown) -> dict[str, Any]:
    known = {place: row for place, row in rows(held, HERO_KNOWS).items() if place not in set(change.seen_sound)}
    for place, row in change.places.items():
        if row.get("condition") not in STEPS or not isinstance(row.get("minute"), int):
            raise PlacesRefused(f"no such condition known of {place}")
        known[place] = {"condition": row["condition"], "minute": row["minute"]}
    return {**held, HERO_KNOWS: known, LEFT: {**rows(held, LEFT), **change.left}}


__all__ = ["CLEARED", "CONDITIONS", "COUNT", "DAMAGED", "GONE", "HERO_KNOWS", "LEFT", "OUTCOMES", "OUT_OF_USE", "PlacesRefused",
           "QUEUE", "RAISED", "RUINED", "SHUT", "SOUND", "STEPS", "apply", "condition_in", "empty", "rows", "stepped",
           "worse"]
