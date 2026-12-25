"""What a rule says an act came to, in the one shape the turn reads (``session/turn/resolved.py``).

A rule reads the campaign and returns one of these; a mechanic whose act says more adds its own fields to a subclass. An act
refused changes nothing and takes no time: its lines say why.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.state.changes import StateChange


@dataclass(frozen=True)
class RuleOutcome:
    """The changes an act makes, what the player is told, and how long it took."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()  # the act's rolls, as their dice show them (rules/dice.py, dice.md)
    record: dict[str, Any] = field(default_factory=dict)  # the roll or the deal, for the outcome card


@dataclass(frozen=True)
class SeenOutcome(RuleOutcome):
    """An act someone may have seen, with what they do about it, which the turn opens on the state the act leaves."""

    arrest: dict[str, Any] = field(default_factory=dict)  # by these guards, of this law: {"law_id", "npc_ids"}
    attacker: str = ""  # who starts a fight over it


__all__ = ["RuleOutcome", "SeenOutcome"]
