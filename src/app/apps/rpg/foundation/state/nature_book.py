"""The ``nature`` part of the simulation (docs/rpg/design/living-nature.md, section 6): written by its changes alone.

- ``told``: the last day each region's sign of creatures on the move was shown, ``{region: day}``;
- ``events``: the floods and wildfires, ``{id: record}``: each one's whole course, worked out as it began
  (``rules/nature/course.py``), in ``known`` what the hero knows of it, and in ``situations`` what it has brought
  them to do about it (``rules/nature/situations.py``);
- ``burnt``: ``{place: day}``, the day the wildfire that burnt it ended;
- ``burnt_known``: the same for the places the hero knows to be burnt. A mark of another day is another fire's.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

TOLD, EVENTS, BURNT, BURNT_KNOWN = "told", "events", "burnt", "burnt_known"
_TIMES = ("sign_from", "high_from", "after_from", "ends")
_STAGES = frozenset({"sign", "height", "after", "over"})


class NatureRefused(ValueError):
    """A change the part can't take."""


def _days(raw: Any) -> dict[str, int]:
    return {_s(key): int(day) for key, day in _d(raw).items() if isinstance(day, int)}


def part_of(raw: Any) -> dict[str, Any]:
    raw = _d(raw)
    return {**raw, TOLD: _days(raw.get(TOLD)), EVENTS: {_s(key): dict(_d(row)) for key, row in _d(raw.get(EVENTS)).items()},
            BURNT: _days(raw.get(BURNT))}


def _event(part: Mapping[str, Any], event_id: str) -> dict[str, Any]:
    row = part[EVENTS].get(event_id)
    if row is None:
        raise NatureRefused(f"no such event: {event_id}")
    return row


def _whole(event: Mapping[str, Any]) -> dict[str, Any]:
    """A record as it is kept, its times in order and its first place taken as its height begins."""
    row = dict(event)
    times: list[Any] = [row.get(key) for key in _TIMES]
    if not all(isinstance(at, int) for at in times) or times != sorted(times):
        raise NatureRefused("an event's times are minutes, one after another")
    if not all(_s(row.get(key)) for key in ("id", "kind", "region_id", "origin", "source")):
        raise NatureRefused("an event has a kind, a region, a place where it begins and a source")
    taken = [_d(one) for one in _l(row.get("taken"))]
    if not taken or taken[0].get("place_id") != row["origin"] or taken[0].get("from") != row["high_from"]:
        raise NatureRefused("an event takes the place it begins at first, as its height begins")
    return row


def apply(raw: Any, change: Any) -> dict[str, Any]:
    """The part after a change; ``NatureRefused`` for one it can't take."""
    part = part_of(raw)
    kind = change.type
    if kind == "nature_sign_told":
        if part[TOLD].get(change.region_id, -1) >= change.day:
            raise NatureRefused("that region's sign was shown that day already")
        part[TOLD][change.region_id] = change.day
    elif kind == "nature_event_began":
        row = _whole(change.event)
        if row["id"] in part[EVENTS]:
            raise NatureRefused(f"that event is on record already: {row['id']}")
        part[EVENTS][row["id"]] = row
    elif kind == "nature_event_known":
        known = dict(change.known)
        if known.get("stage") not in _STAGES or not isinstance(known.get("minute"), int):
            raise NatureRefused("what is known of an event has its stage and its minute")
        _event(part, change.event_id)["known"] = known
    elif kind == "nature_event_changed":
        held, row = _event(part, change.event_id), _whole(change.event)
        if any(row[key] != held.get(key) for key in ("id", "kind", "source", "region_id", "origin", "day", "high_from")):
            raise NatureRefused("an event stays the one it is")
        part[EVENTS][change.event_id] = {**row, "known": _d(held.get("known"))}
    elif kind == "nature_event_forgotten":
        _event(part, change.event_id)
        part[EVENTS].pop(change.event_id)
    elif kind == "ground_burnt":
        if change.known and any(part[BURNT].get(place) != change.day for place in change.places):
            raise NatureRefused("no fire burnt that ground on that day")
        part[BURNT] = {place: day for place, day in part[BURNT].items() if day >= change.forget_before}
        part[BURNT].update(dict.fromkeys(change.places, change.day))
        known = _days(part.get(BURNT_KNOWN)) | (dict.fromkeys(change.places, change.day) if change.known else {})
        part[BURNT_KNOWN] = {place: day for place, day in known.items() if part[BURNT].get(place) == day}
    else:
        raise NatureRefused(f"no such change: {kind}")
    return part


def told_on(part: Mapping[str, Any], region_id: str) -> int | None:
    """The last day a region's sign was shown."""
    day = _d(part.get(TOLD)).get(region_id)
    return day if isinstance(day, int) else None


__all__ = ["BURNT", "BURNT_KNOWN", "EVENTS", "NatureRefused", "TOLD", "apply", "part_of", "told_on"]
