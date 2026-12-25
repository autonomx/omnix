"""What the hero knows of the condition of the world's buildings (docs/rpg/design/building-and-places.md, 3.5). Pure.

The rules go by what is so (``condition.condition_of``); the map, the player's screen and the check of the narrator's
claims go by this. The hero learns of a building by being there, by word of it, and by paying for the work on it;
``learned`` brings all three up to date in one change, at the end of a turn and at each midnight.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import places_book as B
from app.apps.rpg.foundation.state.changes import PlaceConditionKnown, StateChange, WordHeard, WordMade
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.rules import whose_place
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.place_condition import any_hurt, building_of, condition_of, row_of

TOLD = "place_told"  # a word's field: the place it is about and what became of it


def _rows(simulation: Mapping[str, Any], key: str) -> dict[str, Any]:
    return B.rows(_sections.place_works_of(simulation), key)


def _known_row(simulation: Mapping[str, Any], place_id: str) -> str:
    return _s(_d(_rows(simulation, B.HERO_KNOWS).get(place_id)).get("condition")) or B.SOUND


def known_condition(simulation: Mapping[str, Any], place_id: str) -> str:
    """How the hero last knew a place to be: the worse of its own and its building's; ``sound`` with no row."""
    if not _rows(simulation, B.HERO_KNOWS):
        return B.SOUND
    own, parent = _known_row(simulation, place_id), building_of(simulation, place_id)
    return B.worse(own, _known_row(simulation, parent)) if parent else own


def described(simulation: Mapping[str, Any], place_id: str, description: str) -> str:
    """A place's description as the hero knows the place to be."""
    known = known_condition(simulation, place_id)
    if known == B.SOUND:
        return description
    row = row_of(simulation, place_id)
    return C.described(simulation, place_id, description, row if _s(row.get("condition")) == known
                       else {"condition": known})


def spot_of(simulation: Mapping[str, Any], place_id: str) -> str:
    """What the hero leaves when they leave a place: its settlement, or the building when it lies in none."""
    if not place_id:
        return ""
    settlement = settlement_at(simulation, place_id)
    if settlement:
        return settlement
    building = building_of(simulation, place_id) or place_id
    return building if whose_place.is_building(simulation, building) else ""


def _seen(simulation: Mapping[str, Any], here: str, known: Mapping[str, Any]) -> tuple[dict[str, str], list[str]]:
    """What the hero sees of the buildings where they are: those that aren't sound, and those they knew to be hurt that
    are."""
    hurt = _rows(simulation, B.CONDITIONS)
    if not here or not (hurt or known):
        return {}, []
    settlement = settlement_at(simulation, here)
    at = {here, building_of(simulation, here)}
    in_sight = [place for place in sorted({*hurt, *known})
                if (place in at if not settlement else settlement_at(simulation, place) == settlement)]
    broken = {place: _s(_d(hurt[place]).get("condition")) for place in in_sight if place in hurt}
    return broken, [place for place in in_sight if place in known and place not in hurt]


def learned(before: Mapping[str, Any], after: Mapping[str, Any], changes: Sequence[StateChange],
            hero_at: str | None = None) -> list[StateChange]:
    """What the hero has learned of the world's buildings since ``before``, as at most one change. ``hero_at``: where
    they are, ``""`` while they are on the road; asked of the campaign when not given. In this order: where they left,
    the words they heard, the works they pay for, and what they see where they are."""
    from app.apps.rpg.rules.routines import clock, hero_location

    here = hero_location(after) if hero_at is None else hero_at
    was_at = hero_location(before)
    told = [change for change in changes if isinstance(change, WordHeard)]
    known = {_s(place): _d(row) for place, row in _rows(after, B.HERO_KNOWS).items()}
    if not told and was_at == here and not known and not any_hurt(after):
        return []
    left: dict[str, int] = {}
    if hero_at is None and was_at and was_at != here:
        spot = spot_of(before, was_at)
        if spot and spot != spot_of(after, here):
            left[spot] = clock(before)
    since = {**_rows(after, B.LEFT), **left}
    places: dict[str, dict[str, Any]] = {}
    for minute, place, condition in sorted(_told(after, changes, told)):
        row = places.get(place) or known.get(place) or {}
        last = max(int(row.get("minute") or 0), int(since.get(spot_of(after, place)) or 0))
        if minute > last:
            places[place] = {"condition": condition, "minute": minute}
    now = clock(after)
    for place, condition in _paid_for(after).items():
        row = places.get(place) or known.get(place) or {}
        if condition != (_s(row.get("condition")) or B.SOUND):
            places[place] = {"condition": condition, "minute": now}
    broken, sound = _seen(after, here, {**known, **places})
    for place, condition in broken.items():
        row = places.get(place) or known.get(place) or {}
        if condition != _s(row.get("condition")):
            places[place] = {"condition": condition, "minute": now}
    for place in sound:
        places.pop(place, None)
    places = {place: row for place, row in places.items() if row != known.get(place)}
    seen_sound = tuple(place for place in sound if place in known)
    if not (places or seen_sound or left):
        return []
    return [PlaceConditionKnown(places=places, seen_sound=seen_sound, left=left)]


def _told(simulation: Mapping[str, Any], changes: Sequence[StateChange], heard: Sequence[WordHeard]
          ) -> list[tuple[int, str, str]]:
    """The conditions told in the words the hero heard: when it happened, the place, and what became of it."""
    if not heard:
        return []
    from app.apps.rpg.foundation.state import word_book as S

    made = {_s(change.word.get("id")): change.word for change in changes if isinstance(change, WordMade)}
    out = []
    for word_id in sorted({change.word_id for change in heard}):
        row = S.word(simulation, word_id) or _d(made.get(word_id))
        about = _d(row.get(TOLD))
        place, condition = _s(about.get("place_id")), _s(about.get("condition"))
        if condition in B.STEPS and place in _d(C.world_of(simulation).get("locations")):
            out.append((int(row.get("minute") or 0), place, condition))
    return out


def _paid_for(simulation: Mapping[str, Any]) -> dict[str, str]:
    """The buildings of the works the hero pays for, with how they are: word of those reaches them the same day."""
    from app.apps.rpg.rules.places.works_told import paid_by_hero

    return {place: condition_of(simulation, place) for place in paid_by_hero(simulation)}


def known_unseen(simulation: Mapping[str, Any]) -> list[str]:
    """The places the hero knows whether or not they were ever inside (section 8.4): their own buildings, and those of
    the works they pay for, gave to or worked on."""
    from app.apps.rpg.foundation.state import coin_book
    from app.apps.rpg.rules.economy import market_trade, works as W
    from app.apps.rpg.rules.places.raising import is_heros

    part = _sections.place_works_of(simulation)
    own = [place for place in B.rows(part, B.RAISED) if is_heros(simulation, place)] if part else []
    works = W.rows(market_trade.book_of(simulation)).values() if market_trade.active(simulation) else ()
    return sorted({*own, *(_s(row.get("place_id")) for row in works if _s(row.get("place_id")) and (
        _s(row.get("payer")) == coin_book.HERO or row.get("worked") or _d(row.get("given")).get(coin_book.HERO)))})


__all__ = ["TOLD", "described", "known_condition", "known_unseen", "learned", "spot_of"]
