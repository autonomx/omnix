"""Which corrections made a line read otherwise than the model read it, by name.

``session/turn/intent.py`` mends the model's readings in many small steps, each added for one line that went wrong.
Each step gives its name here when it changes something, so that the log and the evals say which of them still do any
work: one that no longer changes a reading can go, once the line it was added for reads right without it (Q-1102).

The names are a record for the owner, never a reason: no rule reads them, and ``IntentCandidate.reason`` is unchanged.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import replace
from typing import TYPE_CHECKING, Any, TypeVar

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneView

if TYPE_CHECKING:
    from app.apps.rpg.session.turn.intent_line import ModelReading

logger = logging.getLogger(__name__)
_T = TypeVar("_T")
_NOT_GIVEN: Any = object()


def _filled(value: Any) -> Any:
    """``value`` as it is compared: in a row of the model's, a key left out and one left empty are the same."""
    if isinstance(value, list):
        return [_filled(row) for row in value]
    return {key: kept for key, kept in value.items() if kept} if isinstance(value, dict) else value


class Corrections:
    """The corrections made to one line, in the order they were made."""

    def __init__(self) -> None:
        self.names: list[str] = []

    def __call__(self, value: _T, name: str, *, was: Any = _NOT_GIVEN) -> _T:
        """``value``, as the correction ``name`` left it. ``was``: what it had been, for a step that may leave a
        reading as it is; it is named only when it did not."""
        if (was is _NOT_GIVEN or _filled(was) != _filled(value)) and name not in self.names:
            self.names.append(name)
        return value


def _act(row: IntentCandidate | None) -> tuple[Any, ...] | None:
    """What a reading does, however sure it is."""
    return None if row is None else (
        row.family, row.target_id or "", row.second_target_id or "", row.reason, row.asks, row.wonders, row.slots)


def _comes_to(decided: ModelReading) -> tuple[Any, ...]:
    """What the turn makes of ``decided``: the act, the acts asked between, or the question."""
    return (_act(decided.reading), tuple(map(_act, decided.between or ())), decided.nothing_to_give,
            decided.question if decided.reading is None and not decided.between else "")


def as_the_model_read(document: Mapping[str, Any], scene: SceneView, raw: str) -> ModelReading:
    """The model's answer ``raw`` decided on with no correction made."""
    from app.apps.rpg.session.turn import intent
    from app.apps.rpg.session.turn.companion_orders import places_to_hold

    rows, question, about = intent._parse(raw)
    choices = intent._level_choices(_d(_sections.simulation_state_of(document)), document)
    decided = intent.decide(intent.valid_readings(rows, scene, choices=choices, places=places_to_hold(document)))
    if decided.reading is None and decided.between is None:
        return replace(decided, question=question, question_about=about)
    return decided


def named(decided: ModelReading, fix: Corrections, document: Mapping[str, Any], scene: SceneView, raw: str) -> ModelReading:
    """``decided`` with the names of the corrections that made it so; none when it comes to what the model read."""
    if not fix.names:
        return decided
    read = as_the_model_read(document, scene, raw)
    if _comes_to(read) == _comes_to(decided):
        return decided
    logger.info("rpg_intent_corrected by=%s read=%s decided=%s", ",".join(fix.names), _family(read), _family(decided))
    return replace(decided, corrections=tuple(fix.names))


def _family(decided: ModelReading) -> str:
    """The family of what was decided, for the log: never the player's words."""
    if decided.reading is not None:
        return decided.reading.family
    if decided.between:
        return "/".join(row.family for row in decided.between)
    return "question" if decided.question else "none"


__all__ = ["Corrections", "as_the_model_read", "named"]
