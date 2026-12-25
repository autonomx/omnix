"""Reductions of the land's own changes: signs of creatures on the move, floods and wildfires."""
from __future__ import annotations

from . import nature_book as _nature_book
from .changes import (
    GroundBurnt,
    NatureEventBegan,
    NatureEventChanged,
    NatureEventForgotten,
    NatureEventKnown,
    NatureSignTold,
    StateChange,
)
from .reduce_table import writes
from .reduce_writer import _Writer, ChangeRejected

_NATURE = ("simulation_state", "nature")


@writes(NatureSignTold, NatureEventBegan, NatureEventKnown, NatureEventChanged, NatureEventForgotten, GroundBurnt)
def _nature(writer: _Writer, change: StateChange) -> None:
    try:
        writer.set(_NATURE, _nature_book.apply(writer.get(_NATURE) or {}, change))
    except _nature_book.NatureRefused as error:
        raise ChangeRejected(str(error)) from error
