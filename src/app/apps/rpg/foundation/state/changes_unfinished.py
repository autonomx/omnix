"""What is waiting on the player: a question the game asked, and the acts of one line left to do
(docs/rpg/design/after-hollowmere-plan.md, section 1). One question is open at a time, and at most three acts wait."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from .change_base import _Change

ACTS_KEPT = 3  # how many acts wait at most
WAIT_TURNS = 6  # how many turns a question, or an act once offered, waits for the player


class QuestionChoice(BaseModel):
    """One way to answer: what it is called, what the line would be, and the act it stands for, with its ids."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    label: str = Field(min_length=1)
    command: str = ""
    action: dict[str, Any] = Field(min_length=1)


class ActLeft(BaseModel):
    """An act the player asked for and hasn't had: their words, the turn they typed them, and the act as it was read
    then, empty when it wasn't read (its words are read when its turn comes)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    said: str = Field(min_length=1)
    turn: int = Field(ge=0)
    action: dict[str, Any] = Field(default_factory=dict)


class QuestionAsked(_Change):
    """The game asked the player something and waits. ``told`` is what the rule said of it when it asked (a sum, days, a
    danger): a yes given later holds only while the rule still says the same. A question open before is replaced."""

    type: Literal["question_asked"] = "question_asked"
    question: str = Field(min_length=1)
    line: str = ""  # the line it was asked about
    place_id: str = ""
    turn: int = Field(ge=0)
    reason: str = ""  # which question: the reading's (``unclear:where``, ``two_readings``) or the rule's refusal
    told: tuple[str, ...] = ()
    choices: tuple[QuestionChoice, ...] = ()


class QuestionClosed(_Change):
    """The open question is no more: answered, dropped, or past answering."""

    type: Literal["question_closed"] = "question_closed"
    why: Literal["answered", "dropped", "left", "fight", "gone", "late"]


class ActsLeft(_Change):
    """These acts wait, in the order they will be offered, instead of those that waited. ``offered`` is the turn the
    first of them was last offered: their time runs from then."""

    type: Literal["acts_left"] = "acts_left"
    acts: tuple[ActLeft, ...] = Field(min_length=1, max_length=ACTS_KEPT)
    offered: int = Field(ge=0)


class ActsDropped(_Change):
    """No act waits any more: the last was done, the player let them go, or their time passed."""

    type: Literal["acts_dropped"] = "acts_dropped"
    why: Literal["done", "dropped", "fight", "journey", "late"]


__all__ = ["ACTS_KEPT", "ActLeft", "ActsDropped", "ActsLeft", "QuestionAsked", "QuestionChoice", "QuestionClosed",
           "WAIT_TURNS"]
