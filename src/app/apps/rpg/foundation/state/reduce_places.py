"""Reductions of the world's buildings: their condition and what the hero knows of it (building-and-places.md, 14)."""
from __future__ import annotations

from . import places_book as _places_book
from .changes import PlaceConditionChanged, PlaceConditionKnown, StateChange
from .reduce_writer import _WORLD, _Writer, ChangeRejected

_PLACE_WORKS = ("simulation_state", "place_works")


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


def apply_places(writer: _Writer, change: StateChange) -> bool:
    """Apply one of these changes; False when it is another subject's."""
    if isinstance(change, (PlaceConditionChanged, PlaceConditionKnown)):
        _places(writer, change)
        return True
    return False
