"""Changes of the hero's leisure (docs/rpg/design/leisure.md, section 3): sittings, stakes given back, and contests."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .change_base import _Change

GameResult = Literal["won", "lost", "tie", "void"]
CheatBand = Literal["", "strong", "success", "cost", "failure"]


class GamePlayed(_Change):
    """A sitting with somebody ended (section 2). ``day`` is the day it began, ``minute`` when it ended; ``market`` is
    "" where there is none, and ``stake`` 0 for a game for nothing. ``rolls`` are the rounds, the hero's throw first;
    ``void`` is a sitting broken off because the opponent caught the hero cheating. ``brought`` is what the opponent
    came with to lose that day, settled by the day's first sitting, ``None`` for one who doesn't play for coin;
    ``goodwill`` the regard they gave for the evening.
    ``barred`` are those who noticed a cheat, who play no more before ``barred_until``."""

    type: Literal["game_played"] = "game_played"
    game: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=120)
    who: str = Field(min_length=1, max_length=200)
    market: str = Field(default="", max_length=200)
    day: int = Field(ge=0)
    minute: int = Field(ge=0)
    stake: int = Field(default=0, ge=0, le=1_000_000)
    lead: int = Field(default=0, ge=-3, le=3)
    rolls: list[tuple[int, int]] = Field(default_factory=list, max_length=3)
    result: GameResult
    cheat: CheatBand = ""
    brought: int | None = Field(default=None, ge=0, le=1_000_000)
    goodwill: int = Field(default=0, ge=0, le=2)
    barred: list[str] = Field(default_factory=list)
    barred_until: int = Field(default=0, ge=0)


class StakeReturned(_Change):
    """The hero gave back the stake they had just won (section 2.7)."""

    type: Literal["stake_returned"] = "stake_returned"
    who: str = Field(min_length=1, max_length=200)
    amount: int = Field(ge=1, le=1_000_000)
    goodwill: int = Field(default=0, ge=0, le=2)


class ContestEntered(_Change):
    """The hero entered a festival's contest and paid its fee (section 2.6)."""

    type: Literal["contest_entered"] = "contest_entered"
    contest_id: str = Field(min_length=1, max_length=260)
    settlement: str = Field(min_length=1, max_length=200)
    market: str = Field(default="", max_length=200)
    day: int = Field(ge=0)
    festival: str = Field(default="", max_length=160)
    game: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=120)
    fee: int = Field(default=0, ge=0, le=1_000_000)


class ContestBout(BaseModel):
    """One bout of a contest: who met in which round, each throw (thrown again on a tie), and who went on."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    round: int = Field(ge=1, le=3)
    first: str = Field(min_length=1, max_length=200)
    second: str = Field(min_length=1, max_length=200)
    lead: int = Field(default=0, ge=-3, le=3)  # on the first one's throws
    rolls: list[tuple[int, int]] = Field(min_length=1, max_length=40)
    winner: str = Field(min_length=1, max_length=200)


class ContestResolved(_Change):
    """A contest was decided, or called off for want of people (section 2.6). ``paid`` is the coin the hero had of it:
    a prize, or the fee back. ``short`` when the settlement's households no longer had the whole of the prize."""

    type: Literal["contest_resolved"] = "contest_resolved"
    contest_id: str = Field(min_length=1, max_length=260)
    settlement: str = Field(min_length=1, max_length=200)
    market: str = Field(default="", max_length=200)
    day: int = Field(ge=0)
    festival: str = Field(default="", max_length=160)
    game: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=120)
    minute: int = Field(ge=0)
    entrants: list[str] = Field(default_factory=list, max_length=8)
    bouts: list[ContestBout] = Field(default_factory=list, max_length=7)
    winner: str = Field(default="", max_length=200)
    second: str = Field(default="", max_length=200)
    first_prize: int = Field(default=0, ge=0, le=1_000_000)
    second_prize: int = Field(default=0, ge=0, le=1_000_000)
    paid: int = Field(default=0, ge=0, le=1_000_000)
    short: bool = False
    thing: str = Field(default="", max_length=200)  # the author's prize, when the hero won it
    cancelled: bool = False


__all__ = ["CheatBand", "ContestBout", "ContestEntered", "ContestResolved", "GamePlayed", "GameResult", "StakeReturned"]
