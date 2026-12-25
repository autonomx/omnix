"""What the hero knows of floods and wildfires (docs/rpg/design/living-nature.md, 4.4). Pure.

An event's record holds its whole course, and ``known`` in it what the hero saw or heard of it:
``{stage, minute, how, places, roads}``. ``places`` and ``roads`` are ``{id: {stage, minute}}``: the place the sign was
seen at, one under water or burning, one where it is going down; a road that is closed, or open and slow. The map, the
planner, the narrator and the companions' talk read ``believed``, never the truth beside it.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.wayside_spots import route_id_of, route_of, wayside_spot
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, nature_book
from app.apps.rpg.foundation.state.changes import GroundBurnt, NatureEventKnown, StateChange
from app.apps.rpg.rules.nature.course import (
    AFTER, AFTER_DAYS, DAY, HEIGHT, HEIGHT_DAYS, SIGN, events_of, stage, taken_at,
)
from app.apps.rpg.rules.nature.land import FLOOD, WILDFIRE, places, routes
from app.apps.rpg.rules.wording import in_sentence, sentence

OVER = "over"
SAW, HEARD = "saw", "heard"
_ORDER = {"": 0, SIGN: 1, HEIGHT: 2, AFTER: 3, OVER: 4}


@dataclass(frozen=True)
class Belief:
    """What the hero still takes to be so of one event."""

    event_id: str
    kind: str
    region_id: str
    origin: str
    stage: str
    minute: int
    how: str
    places: Mapping[str, str]
    roads: Mapping[str, str]


def known_of(event: Mapping[str, Any]) -> dict[str, Any]:
    known = _d(event.get("known"))
    return {"stage": _s(known.get("stage")), "minute": int(known.get("minute") or 0), "how": _s(known.get("how")) or SAW,
            "places": dict(_d(known.get("places"))), "roads": dict(_d(known.get("roads")))}


def _lasts(kind: str, what: str) -> int:
    """For how many minutes something seen is still taken to be so: the longest its kind can last."""
    return DAY * (AFTER_DAYS[kind] if what == AFTER else HEIGHT_DAYS[kind][1])


def _held(kind: str, rows: Mapping[str, Any], minute: int) -> dict[str, str]:
    return {key: _s(row.get("stage")) for key, raw in sorted(rows.items())
            if (row := _d(raw)) and minute < int(row.get("minute") or 0) + _lasts(kind, _s(row.get("stage")))}


def belief(event: Mapping[str, Any], minute: int) -> Belief | None:
    """What the hero believes of an event at a minute; None for one they know nothing of, or take to be over."""
    known, kind = known_of(event), _s(event.get("kind"))
    if known["stage"] in {"", OVER}:
        return None
    here, roads = _held(kind, known["places"], minute), _held(kind, known["roads"], minute)
    if not here and not roads and minute >= known["minute"] + _lasts(kind, known["stage"]):
        return None
    return Belief(_s(event["id"]), kind, _s(event["region_id"]), _s(event["origin"]), known["stage"], known["minute"],
                  known["how"], here, roads)


def believed(simulation: Mapping[str, Any], minute: int | None = None) -> list[Belief]:
    from app.apps.rpg.rules.weather import now

    at = now(simulation) if minute is None else minute
    return [held for event in events_of(simulation) if (held := belief(event, at)) is not None]


# -- learning ------------------------------------------------------------------------------------------------------------
def learned(event: Mapping[str, Any], what: str, minute: int, *, how: str = SAW, at: Mapping[str, str] | None = None,
            roads: Mapping[str, str] | None = None) -> NatureEventKnown | None:
    """The change that keeps what was learned; None where the hero knew as much today already."""
    known = known_of(event)
    if _ORDER[what] < _ORDER[known["stage"]] and how == HEARD:
        return None  # older news than what they know
    if what == OVER:
        return None if known["stage"] == OVER else NatureEventKnown(
            event_id=event["id"], known={"stage": OVER, "minute": minute, "how": how, "roads": {},
                                         "places": known["places"]})  # which ground burnt is still known
    fresh = known["stage"] != what or known["minute"] // DAY != minute // DAY
    row = {"stage": what if _ORDER[what] >= _ORDER[known["stage"]] else known["stage"], "minute": minute, "how": how}
    for key, news in (("places", at or {}), ("roads", roads or {})):
        held = known[key]
        for one, stands in news.items():
            old = _d(held.get(one))
            if old.get("stage") != stands or int(old.get("minute") or 0) // DAY != minute // DAY:
                held[one], fresh = {"stage": stands, "minute": minute}, True
        row[key] = held
    return NatureEventKnown(event_id=event["id"], known=row) if fresh else None


def _names(simulation: Mapping[str, Any]) -> frozenset[str]:
    from app.apps.rpg.rules.hero_knowledge import known_entries
    from app.apps.rpg.rules.routines import visited

    return frozenset({*visited(simulation), *known_entries(simulation)})


def name_of(simulation: Mapping[str, Any], place: str, *, here: str = "") -> str:
    """A place's name inside a sentence, "" for one the hero has never heard of."""
    if place != here and place not in _names(simulation):
        return ""
    return in_sentence(_s(_d(places(simulation).get(place)).get("name")))


_AT = {
    (FLOOD, SIGN): "the water is rising at {place}", (WILDFIRE, SIGN): "there is smoke over {place}",
    (FLOOD, HEIGHT): "there is high water at {place}", (WILDFIRE, HEIGHT): "the country about {place} is burning",
    (FLOOD, AFTER): "the water is going down at {place}",
    (WILDFIRE, AFTER): "the fire at {place} is out, and the ground still smoulders",
    (FLOOD, OVER): "the water is gone from {place}", (WILDFIRE, OVER): "the burnt ground at {place} is cold",
}
_SOMEWHERE = {
    (FLOOD, SIGN): "the water is rising somewhere in these parts",
    (WILDFIRE, SIGN): "there is smoke over the country, somewhere in these parts",
    (FLOOD, HEIGHT): "there is high water somewhere in these parts",
    (WILDFIRE, HEIGHT): "there is a wildfire somewhere in these parts",
    (FLOOD, AFTER): "the high water in these parts is going down",
    (WILDFIRE, AFTER): "the wildfire in these parts is out",
    (FLOOD, OVER): "the high water in these parts is gone", (WILDFIRE, OVER): "the wildfire in these parts is long out",
}
_BEGAN = {FLOOD: "Meanwhile the water has begun to rise{at}.", WILDFIRE: "Meanwhile there has been smoke over {over}."}


def said(simulation: Mapping[str, Any], kind: str, what: str, place: str, *, here: str = "") -> str:
    """How an event stands at a place, as a clause."""
    name = name_of(simulation, place, here=here)
    return _AT[(kind, what)].format(place=name) if name else _SOMEWHERE[(kind, what)]


_ROAD = {
    (FLOOD, HEIGHT): "{road} is under water", (WILDFIRE, HEIGHT): "a fire has {road}",
    (FLOOD, AFTER): "{road} is open again, and slow with what the water left",
    (WILDFIRE, AFTER): "{road} is open again, and slow through the burnt ground",
    (FLOOD, OVER): "{road} is dry again", (WILDFIRE, OVER): "{road} is clear of the fire",
}


def road_ends(simulation: Mapping[str, Any], route: Mapping[str, Any]) -> list[str]:
    """The ends of a road the hero can put a name to: a place they have been to or heard of, and where the roads lead
    from one they have been to."""
    from app.apps.rpg.rules.routines import visited

    ends, been = [_s(route.get("from")), _s(route.get("to"))], visited(simulation)
    return [end for end, other in zip(ends, reversed(ends)) if other in been or end in _names(simulation)]


def road_said(simulation: Mapping[str, Any], kind: str, what: str, route: Mapping[str, Any], *, here: str = "",
              told: bool = False) -> str:
    """How an event stands on a road, as a clause: named from the end the hero is at, else by the ends they know, or by
    both where somebody who knows the road tells them of it (``told``)."""
    ends = [_s(route.get("from")), _s(route.get("to"))]
    named = ends if told else road_ends(simulation, route)
    if here in ends:
        road = f"the road to {_name(simulation, ends[1] if ends[0] == here else ends[0])}"
    elif len(named) == 2:
        road = f"the road between {_name(simulation, ends[0])} and {_name(simulation, ends[1])}"
    else:
        road = f"the road out of {_name(simulation, named[0])}" if named else "a road in these parts"
    return _ROAD[(kind, what)].format(road=road)


def _name(simulation: Mapping[str, Any], place: str) -> str:
    return in_sentence(_s(_d(places(simulation).get(place)).get("name"))) or "the next place"


def road_line(simulation: Mapping[str, Any], event_id: str, route: Mapping[str, Any], minute: int, *, here: str = "") -> str:
    """Why a road the hero believes closed can't be taken, with how old the news is."""
    held = next((held for held in believed(simulation, minute) if held.event_id == event_id), None)
    if held is None:
        return ""
    road = _d(known_of(next(row for row in events_of(simulation) if row["id"] == event_id))["roads"].get(route_id_of(route)))
    return (sentence(road_said(simulation, held.kind, HEIGHT, route, here=here))
            + _ago(simulation, held, minute, int(road.get("minute") or held.minute)) + ".")


def roads_at(simulation: Mapping[str, Any], here: str) -> dict[str, dict[str, Any]]:
    """The roads one sees the state of from a place: those that end there, or the one the hero stands on."""
    spot = wayside_spot(here)
    if spot is not None:
        route = route_of(routes(simulation), spot)
        return {route_id_of(route): _d(route)} if route else {}
    return {route_id_of(route): route for route in routes(simulation) if here in (route.get("from"), route.get("to"))}


def _roads_seen(simulation: Mapping[str, Any], event: Mapping[str, Any], minute: int, here: str
                ) -> tuple[dict[str, str], list[str]]:
    """How an event stands on the roads of a place, and what of it the hero didn't know."""
    stands = stage(event, minute)
    if stands not in {HEIGHT, AFTER}:
        return {}, []
    near, known = roads_at(simulation, here), known_of(event)["roads"]
    held = {road: stands for row in taken_at(event, minute) for road in row["roads"] if road in near}
    return held, [sentence(road_said(simulation, event["kind"], stands, near[road], here=here)) + "."
                  for road in sorted(held) if _s(_d(known.get(road)).get("stage")) != stands]


def passing(simulation: Mapping[str, Any], here: str, minute: int) -> tuple[list[StateChange], list[str]]:
    """What somebody on their way learns of the roads at a place they come to, and the lines for what is new."""
    changes: list[StateChange] = []
    lines: list[str] = []
    for event in events_of(simulation):
        roads, new = _roads_seen(simulation, event, minute, here)
        change = learned(event, stage(event, minute), minute, roads=roads) if roads else None
        if not roads and not stage(event, minute) and minute >= int(event["ends"]) and set(
                known_of(event)["roads"]) & set(roads_at(simulation, here)):
            change = learned(event, OVER, minute)
        if change is not None:
            changes.append(change)
        lines += new
    return changes, lines


def told_closed(simulation: Mapping[str, Any], event_id: str, road: str, minute: int
                ) -> tuple[list[StateChange], str]:
    """What a driver or a boatman who can't go on says of the road: the change, and the clause for it."""
    event = next((row for row in events_of(simulation) if row["id"] == event_id), None)
    route = next((row for row in routes(simulation) if route_id_of(row) == road), None)
    if event is None or route is None:
        return [], "the road is closed"
    change = learned(event, HEIGHT, minute, how=HEARD, roads={road: HEIGHT})
    return [change] if change is not None else [], road_said(simulation, event["kind"], HEIGHT, route, told=True)


def _began(simulation: Mapping[str, Any], event: Mapping[str, Any], here: str) -> str:
    name = name_of(simulation, event["origin"], here=here)
    return _BEGAN[event["kind"]].format(at=f" at {name}" if name else " somewhere in these parts",
                                        over=name or "the country, somewhere in these parts")


def _seen_one(before: Mapping[str, Any], after: Mapping[str, Any], event: Mapping[str, Any]) -> tuple[Any, str]:
    from app.apps.rpg.rules.weather import hero_place, now, region_of

    minute, here = now(after), hero_place(after)
    stands, known, kind = stage(event, minute), known_of(event), event["kind"]
    roads, told = _roads_seen(after, event, minute, here)
    if stands in {HEIGHT, AFTER} and here in {row["place_id"] for row in taken_at(event, minute)}:
        new = _s(_d(known["places"].get(here)).get("stage")) != stands
        # a place under water or burning says enough of its roads
        return (learned(event, stands, minute, at={here: stands}, roads=roads),
                said(after, kind, stands, here, here=here) if new else "")
    if roads:
        return learned(event, stands, minute, roads=roads), " ".join(told)
    if stands == "" and minute >= int(event["ends"]) and known["stage"] not in {"", OVER}:
        if here in {row["place_id"] for row in event["taken"]}:
            return learned(event, OVER, minute), said(after, kind, OVER, here, here=here)
        near = roads_at(after, here)
        gone = next((road for road in sorted(known["roads"]) if road in near), "")
        if gone:
            return learned(event, OVER, minute), road_said(after, kind, OVER, near[gone], here=here)
    # the sign is over the whole region, for whoever is in it then: now, or on the way through the turn's hours
    region = event["region_id"]
    if region_of(after, here) != region or known["stage"] not in {"", SIGN}:
        return None, ""
    new = not known["stage"]
    if stands == SIGN:
        return (learned(event, SIGN, minute, at={event["origin"]: SIGN}),
                said(after, kind, SIGN, event["origin"], here=here) if new else "")
    then = int(event["high_from"]) - 1
    if new and stands and region_of(before, hero_place(before)) == region and now(before) <= then:
        return learned(event, SIGN, then, at={event["origin"]: SIGN}), _began(after, event, here)
    return None, ""


def seen(before: Mapping[str, Any], after: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """What the hero sees of the events about them at the end of a turn, and the line for what is new of it."""
    from app.apps.rpg.rules.nature.news import heard
    from app.apps.rpg.rules.weather import hero_place, now

    changes: list[StateChange] = []
    lines: list[str] = []
    for event in events_of(after):
        told = heard(before, after, event, now(after))  # a word that came this turn, first: what they see of it is newer
        if told is not None:
            changes.append(told)
            event = {**event, "known": told.known}
        change, line = _seen_one(before, after, event)
        if change is not None:
            changes.append(change)
        if line:
            lines.append(line if line.endswith(".") else sentence(line) + ".")
    return [*changes, *_burnt_seen(after, hero_place(after))], lines


# -- burnt ground: known for as long as it is burnt, which is longer than the fire is on record --------------------------
def burnt_known(simulation: Mapping[str, Any], here: str) -> dict[str, int]:
    """The burnt places the hero knows to be burnt, and the day each one's fire ended: where they stand, those of a fire
    they saw or heard of, and what they have known since. Smoke seen over a place says only that something may burn."""
    part = _d(_sections.nature_of(simulation))
    kept = _d(part.get(nature_book.BURNT_KNOWN))
    told = {(place, int(event["ends"]) // DAY) for event in events_of(simulation) if event["kind"] == WILDFIRE
            for place, held in known_of(event)["places"].items() if _d(held).get("stage") != SIGN}
    return {place: day for place, day in sorted(_d(part.get(nature_book.BURNT)).items())
            if place == here or kept.get(place) == day or (place, day) in told}


def _burnt_seen(simulation: Mapping[str, Any], here: str) -> list[StateChange]:
    kept = _d(_d(_sections.nature_of(simulation)).get(nature_book.BURNT_KNOWN))
    return [GroundBurnt(day=day, places=(place,), known=True) for place, day in burnt_known(simulation, here).items()
            if kept.get(place) != day]


# -- telling -------------------------------------------------------------------------------------------------------------
def _ago(simulation: Mapping[str, Any], held: Belief, minute: int, since: int | None = None) -> str:
    days = minute // DAY - (held.minute if since is None else since) // DAY
    if days <= 0:
        return "" if held.how == SAW else ", as you heard"
    count = {1: "yesterday", 2: "two days ago", 3: "three days ago", 4: "four days ago", 5: "five days ago"}
    return f", as you {held.how} {count.get(days, f'{days} days ago')}"


def about(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero knows of the events in the region they are in, a sentence each, with the age of what they know."""
    from app.apps.rpg.rules.weather import hero_place, now, region_of

    here, minute = hero_place(simulation), now(simulation)
    region = region_of(simulation, here)
    lines = []
    for held in believed(simulation, minute):
        if held.region_id != region:
            continue
        place = here if here in held.places else next(
            (one for one, stands in held.places.items() if stands == held.stage), held.origin)
        what = held.places.get(place, held.stage)
        lines.append(f"{sentence(said(simulation, held.kind, what, place, here=here))}{_ago(simulation, held, minute)}.")
    return lines


__all__ = ["Belief", "HEARD", "OVER", "SAW", "about", "belief", "believed", "burnt_known", "known_of", "learned", "name_of",
           "passing", "road_ends", "road_line", "road_said", "roads_at", "said", "seen", "told_closed"]
