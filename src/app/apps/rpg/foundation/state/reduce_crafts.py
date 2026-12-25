"""Reductions of the hero's trades (professions.md, section 10): the ``crafts`` part's, by its own arithmetic."""
from __future__ import annotations

from . import crafts_book as _crafts_book
from .changes import (
    HandsUsed, OrderMarked, PatternLearned, PieceMade, PieceTakenApart, StandWorked, StateChange, TradeChanged,
    TradeLeft, TradesTold,
)
from .reduce_table import writes
from .reduce_writer import _CRAFTS, _Writer, ChangeRejected

CRAFT_CHANGES = (TradeChanged, HandsUsed, TradeLeft, PatternLearned, PieceMade, PieceTakenApart, StandWorked,
                 OrderMarked, TradesTold)


@writes(*CRAFT_CHANGES)
def _crafts(writer: _Writer, change: StateChange) -> None:
    try:
        writer.set(_CRAFTS, _crafts_book.apply(writer.get(_CRAFTS) or {}, change))
    except _crafts_book.CraftsRefused as error:
        raise ChangeRejected(str(error)) from error
