"""The day's part for floods and wildfires (docs/rpg/design/living-nature.md, 4.2, 4.3), first in the turn-over. Pure.

It rolls nothing: what begins was rolled from the campaign as the turn found it (``course.Ahead``). It keeps the records
whose day has come, marks the ground a fire has burnt, and drops the records whose region is quiet no longer.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections, nature_book
from app.apps.rpg.foundation.state.changes import GroundBurnt, NatureEventBegan, NatureEventForgotten, StateChange
from app.apps.rpg.rules.nature.course import DAY, QUIET_DAYS, Ahead, events_of
from app.apps.rpg.rules.nature.land import WILDFIRE

POORER_DAYS, RICHER_DAYS = 60, 90  # what foraging finds on burnt ground, after the day the fire ended


def _burnt(simulation: Mapping[str, Any], event: Mapping[str, Any], day: int) -> GroundBurnt | None:
    """The marks a wildfire that has ended still owes its places."""
    marks = _d(_d(_sections.nature_of(simulation)).get(nature_book.BURNT))
    ended = int(event["ends"]) // DAY
    places = tuple(dict.fromkeys(str(row["place_id"]) for row in event["taken"] if int(marks.get(row["place_id"], -1)) < ended))
    return GroundBurnt(day=ended, places=places, forget_before=max(0, day - POORER_DAYS - RICHER_DAYS)) if places else None


def daily(simulation: Mapping[str, Any], *, day: int, ahead: Ahead) -> tuple[list[StateChange], list[str]]:
    """The changes a day brings to the land. What the hero sees of them is told where they are (``known``)."""
    changes: list[StateChange] = []
    kept = events_of(simulation)
    ids = {event["id"] for event in kept}
    changes += [NatureEventBegan(event=event) for event in ahead.new(day * DAY) if event["id"] not in ids]
    for event in kept:
        if event["kind"] == WILDFIRE and int(event["ends"]) <= day * DAY and (mark := _burnt(simulation, event, day)):
            changes.append(mark)
        if day * DAY >= int(event["ends"]) + QUIET_DAYS * DAY:
            changes.append(NatureEventForgotten(event_id=event["id"]))
    return changes, []


__all__ = ["POORER_DAYS", "RICHER_DAYS", "daily"]
