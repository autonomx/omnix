"""Reductions of the world's buildings: their condition, what the hero knows of it, the works on them, and the places
put up and taken down in play (building-and-places.md, 14)."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from . import coin_book as _coin_book, places_book as _places_book, works_book as _works_book
from .changes import (
    BuildingClosed,
    BuildingGiven,
    BuildingOpened,
    BuildingRevised,
    PlaceCleared,
    PlaceConditionChanged,
    PlaceConditionKnown,
    PlaceRaised,
)
from .reduce_world import _join_roads
from .reduce_table import writes
from .reduce_writer import _WORLD, _Writer, ChangeRejected, _book_moved

_PLACE_WORKS = ("simulation_state", "place_works")
ROAD = "5 minutes"  # a raised place's road to the place beside it
_WORKS: dict[type, Callable[[Any, Any], Any]] = {
    BuildingOpened: _works_book.opened, BuildingGiven: _works_book.given, BuildingRevised: _works_book.revised,
    BuildingClosed: _works_book.closed}


@writes(PlaceConditionChanged, PlaceConditionKnown)
def _places(writer: _Writer, change: PlaceConditionChanged | PlaceConditionKnown) -> None:
    held = writer.get(_WORLD + ("locations",)) or {}
    if isinstance(change, PlaceConditionChanged) and change.place_id not in held:
        cleared = _places_book.rows(writer.get(_PLACE_WORKS), _places_book.CLEARED)
        if change.place_id not in cleared:
            raise ChangeRejected(f"{change.place_id} is no place of the world")
    try:
        writer.set(_PLACE_WORKS, _places_book.apply(writer.get(_PLACE_WORKS) or {}, change))
    except _places_book.PlacesRefused as error:
        raise ChangeRejected(str(error)) from error


@writes(PlaceRaised)
def _raised(writer: _Writer, change: PlaceRaised) -> None:
    """The place's row in the world, its roads both ways to the place beside it, and its number."""
    held = writer.get(_WORLD + ("locations",)) or {}
    if change.place_id in held:
        raise ChangeRejected(f"{change.place_id} is a place of the world already")
    if change.beside not in held:
        raise ChangeRejected(f"{change.beside} is no place of the world")
    try:
        writer.set(_PLACE_WORKS, _places_book.raised(writer.get(_PLACE_WORKS) or {}, change))
    except _places_book.PlacesRefused as error:
        raise ChangeRejected(str(error)) from error
    writer.set(_WORLD + ("locations", change.place_id), change.row)
    _join_roads(writer, change.place_id, str(change.row.get("name") or change.place_id),
                [{"to": change.beside, "travel_time": ROAD}])


def _still_held(writer: _Writer, place_id: str) -> bool:
    book = writer.get(("simulation_state", "world_economy"))
    held = book.get(_coin_book.HOLDINGS) if isinstance(book, dict) else None
    return any(isinstance(row, dict) and row.get("place_id") == place_id and row.get("state") == "held"
               for row in (held or {}).values())


@writes(PlaceCleared)
def _cleared(writer: _Writer, change: PlaceCleared) -> None:
    """The place, its routes and the exits that still lead to it go. A place that a holding names stays."""
    locations: dict[str, Any] = dict(writer.get(_WORLD + ("locations",)) or {})
    row = locations.pop(change.place_id, None)
    if row is None or _still_held(writer, change.place_id):
        raise ChangeRejected(f"{change.place_id} can't be taken down")
    if str(writer.get(("simulation_state", "location_id")) or "") == change.place_id:
        raise ChangeRejected("the hero is still inside")
    kind = str((row.get("land") or {}).get("kind") or "building")
    try:
        writer.set(_PLACE_WORKS, _places_book.taken_down(writer.get(_PLACE_WORKS) or {}, change,
                                                         str(row.get("name") or ""), kind))
    except _places_book.PlacesRefused as error:
        raise ChangeRejected(str(error)) from error
    for place, other in list(locations.items()):
        exits = other.get("exits") if isinstance(other, dict) else None
        if isinstance(exits, dict) and change.place_id in exits.values():
            left = {name: to for name, to in exits.items() if to != change.place_id}
            locations[place] = {**other, "exits": left}
    writer.set(_WORLD + ("locations",), locations)
    routes = writer.get(_WORLD + ("routes",)) or ()
    writer.set(_WORLD + ("routes",), [route for route in routes if not isinstance(route, dict)
                                      or change.place_id not in (route.get("from"), route.get("to"))])


@writes(BuildingOpened, BuildingGiven, BuildingRevised, BuildingClosed)
def _building(writer: _Writer, change: BuildingOpened | BuildingGiven | BuildingRevised | BuildingClosed) -> None:
    _book_moved(writer, lambda book: _WORKS[type(change)](book, change))
