"""Reductions of the hero's animal, and of the beast they are winning (living-nature.md, section 6)."""
from __future__ import annotations

from . import animal_book as _book
from .changes import AnimalChanged, AnimalJoined, AnimalLeft, BeastHandled, StateChange
from .reduce_writer import _PLAYER, _Writer, ChangeRejected

_ANIMAL, _HANDLING = (*_PLAYER, _book.ANIMAL), (*_PLAYER, _book.HANDLING)


def apply_animals(writer: _Writer, change: StateChange) -> bool:
    """Apply one of these changes; False when it is another subject's."""
    if not isinstance(change, (BeastHandled, AnimalJoined, AnimalChanged, AnimalLeft)):
        return False
    try:
        if isinstance(change, BeastHandled):
            writer.set(_HANDLING, _book.handled(writer.get(_HANDLING), change))
        elif isinstance(change, AnimalJoined):
            writer.set(_ANIMAL, _book.joined(writer.get(_ANIMAL), change))
            writer.set(_HANDLING, {})  # what the days were for
        elif isinstance(change, AnimalChanged):
            writer.set(_ANIMAL, _book.changed(writer.get(_ANIMAL), change))
        else:
            _book.left(writer.get(_ANIMAL), change)
            writer.set(_ANIMAL, {})
    except _book.AnimalRefused as error:
        raise ChangeRejected(str(error)) from error
    return True
