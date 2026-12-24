"""Changes in the hero's trades: practice, hours, patterns, pieces made and taken apart, grounds worked and orders."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from .change_base import _Change

CraftTrade = Literal["smithing", "carpentry", "weaving", "fine_work", "healing", "cooking", "masonry"]
CraftLevel = Literal["learning", "able", "master"]


class TradeChanged(_Change):
    """How far the hero is in one trade (professions.md, section 3): begun, practised, a lesson taken, a level reached.
    ``day_points`` are the trade's points of ``day``; ``repeat_day`` is the last day a repeat gave its point.
    ``master_met`` and ``masterpiece`` are named once each, on the turn that brought them. ``reached`` is a level come
    to on this turn and ``teacher`` who gave its lesson: for what is told and remembered of it, never stored."""

    type: Literal["trade_changed"] = "trade_changed"
    trade: CraftTrade
    level: CraftLevel
    practice: int = Field(ge=0, le=100_000)
    day: int = Field(ge=0)
    day_points: int = Field(default=0, ge=0, le=100)
    repeat_day: int | None = Field(default=None, ge=0)
    lesson_day: int | None = Field(default=None, ge=0)
    master_met: str = Field(default="", max_length=200)
    masterpiece: str = Field(default="", max_length=200)
    reached: Literal["", "able", "master"] = ""
    teacher: str = Field(default="", max_length=200)


class HandsUsed(_Change):
    """Minutes of the hero's own hands' work, counted whole on the ``day`` it was begun (section 3.5)."""

    type: Literal["hands_used"] = "hands_used"
    day: int = Field(ge=0)
    minutes: int = Field(ge=1, le=24 * 60)


class TradeLeft(_Change):
    """The hero gave a trade up (section 3.2). ``definitions``: the world's things of that trade, whose pieces count
    from the first again."""

    type: Literal["trade_left"] = "trade_left"
    trade: CraftTrade
    definitions: list[str] = Field(default_factory=list)


class PatternLearned(_Change):
    """The hero knows how one thing is made (section 4): ``source`` is who or what taught it, ``quest`` what the favour
    was for."""

    type: Literal["pattern_learned"] = "pattern_learned"
    definition_id: str = Field(min_length=1, max_length=200)
    how: Literal["taught", "favour", "written", "apart", "before"]
    source: str = Field(default="", max_length=200)
    quest: str = Field(default="", max_length=200)
    at: int = Field(default=0, ge=0)


class PieceMade(_Change):
    """The hero made one thing; ``counted`` when it gave practice (section 3.3)."""

    type: Literal["piece_made"] = "piece_made"
    definition_id: str = Field(min_length=1, max_length=200)
    counted: bool = False


class PieceTakenApart(_Change):
    """The hero took one thing apart (section 4.3)."""

    type: Literal["piece_taken_apart"] = "piece_taken_apart"
    definition_id: str = Field(min_length=1, max_length=200)


class StandWorked(_Change):
    """A ground gave goods (section 8): what is ``left`` of one good there, in sixtieths of a unit, since ``day``.
    ``found``: a find that is there once, taken along or laid down; ``full``: other goods there whose stands are full
    again, whose rows go."""

    type: Literal["stand_worked"] = "stand_worked"
    place_id: str = Field(min_length=1, max_length=200)
    good: str = Field(min_length=1, max_length=80)
    left: int = Field(ge=0, le=1_000_000)
    day: int = Field(ge=0)
    found: str = Field(default="", max_length=400)
    full: list[str] = Field(default_factory=list, max_length=20)


class OrderMarked(_Change):
    """A shopkeeper of a settlement offered the hero an order, or one that was taken was ``broken`` (section 9)."""

    type: Literal["order_marked"] = "order_marked"
    settlement: str = Field(min_length=1, max_length=200)
    day: int = Field(ge=0)
    broken: bool = False


class TradesTold(_Change):
    """The first turn of a campaign from before the trades said what has changed (section 10.1)."""

    type: Literal["trades_told"] = "trades_told"


__all__ = ["CraftLevel", "CraftTrade", "HandsUsed", "OrderMarked", "PatternLearned", "PieceMade", "PieceTakenApart",
           "StandWorked", "TradeChanged", "TradeLeft", "TradesTold"]
