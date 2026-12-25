"""Word of a flood or a wildfire (docs/rpg/design/living-nature.md, 4.3 and 4.4). Pure.

The land's day tells two: that an event is at its height, and that its height is over. Each is made once, from the
record as it stands that midnight, by the people at the place and at the far ends of the roads it closed; from there
it travels as all word does (news-and-reputation.md), round what is closed. A word that reaches the hero teaches them
what it was told with: the stage, the places and the roads as they stood when it was told, not as they are.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.wayside_spots import route_id_of
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import NatureEventKnown, StateChange
from app.apps.rpg.rules.nature import known as K
from app.apps.rpg.rules.nature.course import AFTER, AFTER_DAYS, DAY, HEIGHT, HEIGHT_DAYS, events_of, stage, taken_at
from app.apps.rpg.rules.nature.land import FLOOD, WILDFIRE, places, routes
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.foundation.state import word_book as S
from app.apps.rpg.rules.wording import in_sentence, sentence

ACT = "disaster"  # the word's act (``word/records.BASE_WEIGHT``)
_TOLD = {
    (FLOOD, HEIGHT): "there is high water at {place}", (WILDFIRE, HEIGHT): "the country about {place} is burning",
    (FLOOD, AFTER): "the water is going down at {place}", (WILDFIRE, AFTER): "the fire about {place} is out",
}


def word_id(event_id: str, what: str) -> str:
    return f"nature:{event_id}:{what}"


def _roads(event: Mapping[str, Any], minute: int) -> list[str]:
    return sorted({road for row in taken_at(event, minute) for road in row["roads"]})


def _name(simulation: Mapping[str, Any], place: str) -> str:
    return in_sentence(_s(_d(places(simulation).get(place)).get("name"))) or "the next place"


def _text(simulation: Mapping[str, Any], event: Mapping[str, Any], what: str, minute: int) -> str:
    said = _TOLD[(event["kind"], what)].format(place=_name(simulation, event["origin"]))
    by_id = {route_id_of(route): route for route in routes(simulation)}
    closed = [by_id[road] for road in _roads(event, minute) if road in by_id]
    if not closed:
        return sentence(said) + "."
    if what == AFTER:
        return sentence(said) + (", and the road is open again." if len(closed) == 1 else ", and the roads are open again.")
    ways = [f"between {_name(simulation, _s(route.get('from')))} and {_name(simulation, _s(route.get('to')))}"
            for route in closed]
    if len(ways) == 1:
        return f"{sentence(said)}, and the road {ways[0]} is closed."
    rest = len(ways) - 2
    named = f"{ways[0]} and {ways[1]}" if not rest else f"{ways[0]}, {ways[1]} and {rest} more"
    return f"{sentence(said)}, and the roads {named} are closed."


def _tellers(simulation: Mapping[str, Any], event: Mapping[str, Any], minute: int) -> list[str]:
    """The places it is told at: where it is, first where it began, then the far ends of the roads it closed, where
    people stand who can go on with it."""
    taken = [row["place_id"] for row in taken_at(event, minute)]
    closed = set(_roads(event, minute))
    ends = {_s(route.get(end)) for route in routes(simulation) if route_id_of(route) in closed for end in ("from", "to")}
    return list(dict.fromkeys([event["origin"], *taken, *sorted(ends - set(taken))]))


def daily(simulation: Mapping[str, Any], *, day: int) -> tuple[list[StateChange], list[str]]:
    """The words the land makes at a midnight, one for each event that has come to its height or past it."""
    changes: list[StateChange] = []
    for event in events_of(simulation):
        what = stage(event, day * DAY)
        if what not in {HEIGHT, AFTER}:
            continue
        # nobody is said to hear it where it is told: who stands there sees it (``known.seen``)
        made, _ = R.told(simulation, word_id(event["id"], what), _text(simulation, event, what, day * DAY),
                         _tellers(simulation, event, day * DAY), source="nature", weight=R.BASE_WEIGHT[ACT], act=ACT,
                         subjects=[event["region_id"]], day=day, minute=day * DAY, hero_hears=False, pending=changes)
        changes += made
    return changes, []


def heard(before: Mapping[str, Any], after: Mapping[str, Any], event: Mapping[str, Any], minute: int
          ) -> NatureEventKnown | None:
    """What a word of the event that reached the hero this turn teaches them; None for none, and for one too old to say
    anything of today."""
    for what in (AFTER, HEIGHT):  # the later news first
        key = word_id(event["id"], what)
        if not S.heard(after, key) or S.heard(before, key):
            continue
        told = int(S.word(after, key).get("minute") or 0)
        rows = taken_at(event, told)
        if what == HEIGHT and minute >= told + HEIGHT_DAYS[event["kind"]][1] * DAY:
            return None
        if what == AFTER and minute >= told + AFTER_DAYS[event["kind"]] * DAY:
            return K.learned(event, K.OVER, minute, how=K.HEARD)
        return K.learned(event, what, minute, how=K.HEARD, at={row["place_id"]: what for row in rows},
                         roads=dict.fromkeys(_roads(event, told), what))
    return None


__all__ = ["ACT", "daily", "heard", "word_id"]
