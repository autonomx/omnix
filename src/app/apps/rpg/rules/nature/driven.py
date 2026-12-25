"""Creatures a flood or a wildfire drives out, and where they go (docs/rpg/design/living-nature.md, 3.3, 3.4). Pure.

A place an event has taken is empty of the creatures that live there by its land until the event has ended and for
``RETURN_DAYS`` after. Where each goes is worked out with the event's course and kept in its record: ``refuges`` is a
list of ``{creature, place_id, to}``, for each creature and taken place the places, at most ``REFUGES_MOST``, where it
is met meanwhile, at half its usual weight. ``ranges.lives_today`` asks here last.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.nature import land, ranges
from app.apps.rpg.rules.nature.course import DAY, events_of
from app.apps.rpg.rules.nature.land import FLOOD

RETURN_DAYS = 20  # after an event has ended, before its creatures are back
REFUGES_MOST = 2
ROADS_MOST = 2  # how far a refuge may be, in roads
AT_A_REFUGE = ranges.WHOLE // 2  # its weight there, in thousandths
STAYS = frozenset({"undead", "construct", "spirit"})  # no flood or fire drives them out, unless their author has them move


# -- who goes, and where -------------------------------------------------------------------------------------------------
def _by_its_land(simulation: Mapping[str, Any], grounds: ranges.Grounds, place: str) -> bool:
    """Whether a place is of these grounds for the land it is, not for the kind of site it is: a den, a crypt and what
    else is a site's own are never taken."""
    from app.apps.rpg.rules.ecology import site_kind_of

    kind = site_kind_of(simulation, place)
    if kind and (kind in grounds.kinds or (kind == "ruin" and "ruin" in grounds.terrains)):
        return False
    return ranges.lives_on(simulation, grounds, place)


def moved_by(simulation: Mapping[str, Any], definition: Mapping[str, Any], kind: str) -> bool:
    """Whether a kind of event drives a creature out: not one of a kind, nor a region's master, nor what neither
    drowns nor burns, nor in a flood what lives in the water."""
    from app.apps.rpg.rules.creature_kinds import kind_of
    from app.apps.rpg.rules.ecology import is_unique, master_region

    if is_unique(definition) or master_region(simulation, _s(definition.get("definition_id"))):
        return False
    if kind_of(definition) in STAYS and not ranges.entries(simulation, definition):
        return False
    return kind != FLOOD or "water" not in ranges.own(definition).terrains


def roads_away(simulation: Mapping[str, Any], place: str) -> dict[str, int]:
    """The places within ``ROADS_MOST`` roads of a place, over the ground, and how many each is away."""
    roads = [(_s(route.get("from")), _s(route.get("to"))) for route in land.routes(simulation) if land.by_ground(route)]
    found, edge = {place: 0}, {place}
    for step in range(1, ROADS_MOST + 1):
        edge = {end for one, two in roads for end, other in ((one, two), (two, one)) if other in edge} - set(found) - {""}
        found.update(dict.fromkeys(edge, step))
    return {one: step for one, step in found.items() if step}


def _refuge(simulation: Mapping[str, Any], place: str) -> bool:
    from app.apps.rpg.rules.routines import is_wild

    return land.open_country(simulation, place) and is_wild(simulation, place)


def refuges(simulation: Mapping[str, Any], event: Mapping[str, Any], seed: str) -> list[dict[str, Any]]:
    """Where each creature that would have to leave the event's places goes: the nearest wild ground its whole course
    never takes, first that of the creature's own land. A creature is asked for by all its grounds, since a quest may
    want it at its ordinary ones, and its season may turn meanwhile."""
    from app.apps.rpg.rules.ecology import definitions, terrain_of

    taken = {_s(row["place_id"]) for row in _l(event.get("taken"))}
    found = []
    moving = {creature: row for creature, row in sorted(definitions(simulation).items())
              if moved_by(simulation, row, _s(event["kind"]))}
    for place in sorted(taken):
        near = {one: step for one, step in roads_away(simulation, place).items() if one not in taken and _refuge(simulation, one)}
        for creature, definition in moving.items() if near else ():
            grounds = [one for one in dict.fromkeys((ranges.own(definition), *ranges.all_year(simulation, definition)))
                       if _by_its_land(simulation, one, place)]
            if not grounds:
                continue
            lands = frozenset().union(*(one.terrains for one in grounds))
            to = sorted(near, key=lambda one: (terrain_of(simulation, one) not in lands, near[one], deterministic_roll(
                f"{seed}|refuge|{creature}|{place}|{one}", 1, 1 << 30), one))
            found.append({"creature": creature, "place_id": place, "to": to[:REFUGES_MOST]})
    return found


# -- where it stands now -------------------------------------------------------------------------------------------------
def _emptied(event: Mapping[str, Any], minute: int, known: bool) -> frozenset[str]:
    """The places an event keeps empty at a minute; ``known``: of those, the ones the hero has seen or heard are taken."""
    if minute >= int(event["ends"]) + RETURN_DAYS * DAY:
        return frozenset()
    places = {_s(_d(row).get("place_id")) for row in _l(event.get("taken")) if int(_d(row).get("from") or 0) <= minute}
    if known:
        from app.apps.rpg.rules.nature.known import known_of

        places &= {place for place, row in known_of(event)["places"].items() if _s(_d(row).get("stage")) != "sign"}
    return frozenset(places)


def _events(simulation: Mapping[str, Any], known: bool) -> Iterator[tuple[Mapping[str, Any], frozenset[str]]]:
    events = events_of(simulation)
    if not events:
        return
    from app.apps.rpg.rules.weather import now

    minute = now(simulation)
    for event in events:
        if places := _emptied(event, minute, known):
            yield event, places


def _open_to(creature: str, place: str, held: Sequence[tuple[Mapping[str, Any], frozenset[str]]]) -> Iterator[tuple[str, str]]:
    """(the place left, a refuge) for each refuge a creature has now, one that another event took since left out."""
    gone = frozenset().union(*(places for _event, places in held))
    for event, places in held:
        for row in map(_d, _l(event.get("refuges"))):
            if row.get("creature") == creature and row.get("place_id") in places and place in ("", row.get("place_id")):
                yield from ((_s(row["place_id"]), _s(to)) for to in _l(row.get("to")) if to not in gone)


def driven_by(simulation: Mapping[str, Any], definition: Mapping[str, Any], place: str, *,
              known: bool = False) -> Mapping[str, Any] | None:
    """The event that keeps a creature from a place of its grounds, None when none does. One a quest still wants stays
    where it has nowhere to go (3.4)."""
    held = list(_events(simulation, known))
    event = next((event for event, places in held if place in places
                  and moved_by(simulation, definition, _s(event["kind"]))), None)
    if event is None or not any(_by_its_land(simulation, one, place) for one in
                                (*ranges.today(simulation, definition), ranges.own(definition))):
        return None
    from app.apps.rpg.rules.combat.meetings import still_wanted

    creature = _s(definition.get("definition_id"))
    if still_wanted(simulation, creature) and next(_open_to(creature, place, held), None) is None:
        return None
    return event


def takes_refuge(simulation: Mapping[str, Any], definition: Mapping[str, Any], place: str, *, known: bool = False) -> bool:
    """Whether a creature that lives elsewhere is at a place because a flood or a fire has driven it there."""
    held = list(_events(simulation, known))
    if not held:
        return False
    creature = _s(definition.get("definition_id"))
    return any(to == place and ranges.at_home(simulation, definition, left) for left, to in _open_to(creature, "", held))


def shares(simulation: Mapping[str, Any], rows: Mapping[str, Mapping[str, Any]], weights: Mapping[str, int],
           place: str) -> dict[str, int]:
    """The weights, in thousandths, of the creatures a place may give, with those driven there: each half its usual, and
    all together no more than those that live there, if any do. One that a quest wants isn't scaled down for the others."""
    from app.apps.rpg.rules.combat.meetings import still_wanted

    driven = {key for key in weights if not ranges.at_home(simulation, rows[key], place)
              and takes_refuge(simulation, rows[key], place)}
    if not driven:
        return dict(weights)
    found = {key: weight * AT_A_REFUGE // ranges.WHOLE if key in driven else weight for key, weight in weights.items()}
    residents = sum(weight for key, weight in found.items() if key not in driven)
    kept = {key for key in driven if still_wanted(simulation, key)}
    others = sum(found[key] for key in driven - kept)
    room = max(0, residents - sum(found[key] for key in kept))
    if residents and others > room:
        found.update({key: found[key] * room // others for key in driven - kept})
    return found


__all__ = ["AT_A_REFUGE", "REFUGES_MOST", "RETURN_DAYS", "ROADS_MOST", "STAYS", "driven_by", "moved_by", "refuges",
           "roads_away", "shares", "takes_refuge"]
