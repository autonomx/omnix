"""The ``place_works`` part of a campaign (building-and-places.md, 14): the condition of the world's buildings, what
the hero knows of it, what was put up and taken down since. Pure: a change in, the part it leaves out.

``{"conditions": {place: {condition, cause, by, since, was, line}}, "hero_knows": {place: {condition, minute}},
"left": {settlement or place: minute}, "raised": {place: {settlement, lot, work, day}}, "cleared": {place: {name, kind,
settlement, day}}, "count": the last number given to a place, "outcomes": {an author's outcome: the day it came
about}}``. A place with no row is ``sound``.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .changes_places import PlaceCleared, PlaceConditionChanged, PlaceConditionKnown, PlaceRaised

CONDITIONS, HERO_KNOWS, LEFT = "conditions", "hero_knows", "left"
RAISED, CLEARED, COUNT, OUTCOMES = "raised", "cleared", "count", "outcomes"
SOUND, DAMAGED, SHUT, RUINED, GONE = "sound", "damaged", "shut", "ruined", "cleared"
STEPS = (SOUND, DAMAGED, SHUT, RUINED)
OUT_OF_USE = frozenset({SHUT, RUINED})
BUILT_PREFIX = "built:"  # the id of every place raised in play: ``built:<settlement>:<n>``


def number_of(place_id: str) -> int:
    """The counter's number in a raised place's id, 0 for any other."""
    last = place_id.rsplit(":", 1)[-1]
    return int(last) if place_id.startswith(BUILT_PREFIX) and last.isdigit() else 0


def next_id(part: Any, settlement: str, ahead: int = 0) -> str:
    """The id of the next place raised in ``settlement``, ``ahead`` others being raised before it."""
    count = part.get(COUNT) if isinstance(part, Mapping) else 0
    return f"{BUILT_PREFIX}{settlement}:{(count if isinstance(count, int) else 0) + 1 + ahead}"


class PlacesRefused(ValueError):
    """A change the part can't take."""


def empty() -> dict[str, Any]:
    return {CONDITIONS: {}, HERO_KNOWS: {}, LEFT: {}, RAISED: {}, CLEARED: {}, COUNT: 0, OUTCOMES: {}}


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


def raised(part: Mapping[str, Any], change: PlaceRaised) -> dict[str, Any]:
    """The part with one more place: its id carries the counter's next number, and it was never given before."""
    held = {**empty(), **part}
    settlement = str((change.row.get("land") or {}).get("settlement") or "")
    if not settlement or change.place_id != next_id(held, settlement):
        raise PlacesRefused(f"{change.place_id} is not the next place of {settlement or 'nowhere'}")
    built = change.row.get("built") or {}
    row = {"settlement": settlement, "lot": change.lot, "work": change.work_id, "day": int(built.get("day") or 0)}
    return {**held, COUNT: number_of(change.place_id), RAISED: {**rows(held, RAISED), change.place_id: row}}


def taken_down(part: Mapping[str, Any], change: PlaceCleared, name: str, kind: str) -> dict[str, Any]:
    """The part without a raised place: what is kept is that it stood, so its id is never given again."""
    held = {**empty(), **part}
    row = rows(held, RAISED).get(change.place_id)
    if not isinstance(row, Mapping):
        raise PlacesRefused(f"{change.place_id} was not raised in play")
    out = {key: {place: kept for place, kept in rows(held, key).items() if place != change.place_id}
           for key in (CONDITIONS, HERO_KNOWS, LEFT, RAISED)}
    gone = {"name": name, "kind": kind, "settlement": str(row.get("settlement") or ""), "day": change.day}
    return {**held, **out, CLEARED: {**rows(held, CLEARED), change.place_id: gone}}


__all__ = ["BUILT_PREFIX", "CLEARED", "CONDITIONS", "COUNT", "DAMAGED", "GONE", "HERO_KNOWS", "LEFT", "OUTCOMES",
           "OUT_OF_USE", "PlacesRefused", "RAISED", "RUINED", "SHUT", "SOUND", "STEPS", "apply", "condition_in", "empty",
           "next_id", "number_of", "raised", "rows", "stepped", "taken_down", "worse"]
