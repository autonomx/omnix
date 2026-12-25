"""Reductions of the hero's leisure (leisure.md, section 3): the ``leisure`` part's, by its own arithmetic."""
from __future__ import annotations

from . import leisure_book as _leisure_book
from .changes import ContestEntered, ContestResolved, GamePlayed, StakeReturned, StateChange
from .reduce_table import writes
from .reduce_writer import _LEISURE, _Writer, ChangeRejected

LEISURE_CHANGES = (GamePlayed, StakeReturned, ContestEntered, ContestResolved)


@writes(*LEISURE_CHANGES)
def _leisure(writer: _Writer, change: StateChange) -> None:
    try:
        writer.set(_LEISURE, _leisure_book.apply(writer.get(_LEISURE) or {}, change))
    except _leisure_book.LeisureRefused as error:
        raise ChangeRejected(str(error)) from error
