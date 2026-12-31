"""What a turn comes to (``Resolution``), and the three ways every resolver says it: refused, taken so long, or as the rule
said (``rules/outcome.py``)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Mapping, Sequence

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange, TimeAdvanced, TurnCounted
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.rules.wording import one_article

if TYPE_CHECKING:
    from app.apps.rpg.rules.wayside import Acted

MINUTES_PER_TICK = 10  # docs/rpg/design/time.md


@dataclass(frozen=True)
class Resolution:
    changes: list[StateChange]
    lines: list[str]
    minutes: int = 0
    refused: bool = False
    needs: str | None = None  # the survival profile of the turn, or none
    told: bool = True  # told to the narrator; else the lines are the game's own, with no model call
    speech: dict[str, str] | None = None  # a person's spoken line, already written: speaker_id, speaker, line
    # What the hero might say next to them, as the rules offered it (rules/dialogue/replies.py): the Story menu's first.
    replies: tuple[str, ...] = ()
    map_event: dict[str, Any] | None = None  # a grid move: the map's change, committed in the turn's unit of work
    action_result: dict[str, Any] | None = None  # a structured action's own answer (the tactical route's fields)
    # An ordinary action's time, which the campaign's time pace scales (settings.md); a time the action names (a
    # night's sleep, waiting until evening, a lost fight's hours) is not, nor the road's, which travel paces itself.
    paced: bool = False
    # The minutes at the start of the turn's time whose effect on the hero's body the turn said itself (a journey, a
    # wait, a sleep: needs.md); the body step runs only the rest (a fight met on arrival, its hours unconscious).
    stepped: int = 0
    # The cards that answer the game's question, when the turn asked one (a journey asked first: needs.md).
    choices: tuple[Any, ...] = ()
    # Said to the player beside the story, by the game itself: not told to the narrator, nor written in the journal.
    notices: tuple[str, ...] = ()
    # The hero's rolls, as their dice show them (rules/dice.py, dice.md): presentation only, never stored.
    rolls: tuple[dict[str, Any], ...] = ()
    days: Any = None  # the days that are to pass after the act (rules/days/look.Stay), lived by the turn (days.py)

    def __post_init__(self) -> None:
        """A name that has its own article is told with one, whichever rule worded the line."""
        if (lines := [one_article(line) for line in self.lines]) != self.lines:
            object.__setattr__(self, "lines", lines)


def next_turn(document: Mapping[str, Any]) -> TurnCounted:
    """The turn being played: the one after those the campaign has counted."""
    return TurnCounted(turn_count=_sections.turn_count_of(document) + 1)


def timed_changes(document: Mapping[str, Any], changes: list[StateChange], minutes: int) -> list[StateChange]:
    """A turn's changes as the pipeline commits them: the turn counted, then the time it took (in whole ticks,
    rounded up), then the rule's own changes."""
    ticks = -(-minutes // MINUTES_PER_TICK)
    return [next_turn(document), *([TimeAdvanced(ticks=ticks, minutes=minutes)] if minutes else []), *changes]


def refuse(document: Mapping[str, Any], lines: list[str], *, choices: Sequence[Any] = (),
            action_result: dict[str, Any] | None = None) -> Resolution:
    """The turn counted and nothing done: the game says why itself, with the cards that answer it."""
    return Resolution([next_turn(document)], lines, refused=True, told=False, choices=tuple(choices),
                      action_result=action_result)


def done_in(document: Mapping[str, Any], minutes: int, changes: list[StateChange], lines: list[str], **how: Any) -> Resolution:
    """An act that took ``minutes``: the turn counted, its time, and ``changes``."""
    return Resolution(timed_changes(document, changes, minutes), lines, minutes=minutes, **how)


def came_to(document: Mapping[str, Any], outcome: RuleOutcome | Acted, *, choices: Sequence[Any] = (), **how: Any) -> Resolution:
    """The turn a rule's outcome makes: refused, or its changes in the time it took, with its rolls. ``choices`` go with
    either."""
    if outcome.refused:
        return refuse(document, outcome.lines, choices=choices)
    return done_in(document, outcome.minutes, outcome.changes, outcome.lines, rolls=outcome.rolls, choices=tuple(choices), **how)


__all__ = ["MINUTES_PER_TICK", "Resolution", "came_to", "next_turn", "refuse", "timed_changes", "done_in"]
