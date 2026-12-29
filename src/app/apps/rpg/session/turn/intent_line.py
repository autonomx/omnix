"""One typed line as the intent call read it, and how a correction of that reading is written and run.

A correction mends one kind of line that the model misreads. It looks at the line (``Line``) and returns what the
line's readings are instead, or the ``ModelReading`` that settles it, or ``None`` when it has nothing to say. The
corrections stand beside each other by subject in ``corrections/``, and ``corrections/order.py`` lists them in the order
they are run: a new one is a function there and its place in that list. The model's own reading is never lost: each
correction that changes something leaves its name (``intent_corrections.py``).
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from typing import Any

from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneView
from app.apps.rpg.session.turn.intent_corrections import Corrections
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.naming import called, words_of


@dataclass(frozen=True)
class ActToCome:
    """An act the line asks for after its first: its words, and what they are read as (none: not here to do it with yet)."""

    said: str
    reading: IntentCandidate | None = None


@dataclass(frozen=True)
class ModelReading:
    """What the intent call made of the line: the reading to plan, the two or three to ask between (or the one to
    ask about, when it is a deal and unsure), or the question to ask."""

    reading: IntentCandidate | None = None
    between: tuple[IntentCandidate, ...] | None = None
    question: str = ""
    question_about: str = ""  # the family the question is about (whom to attack, where to go), for its answers
    nothing_to_give: bool = False  # a thing given that the hero does not carry ("I share a meal from my pack")
    unavailable: bool = False  # no model, or none in time: only the cards run (RQ-8.8)
    broken: bool = False  # the model answered, and its answer couldn't be read
    missing: str = ""  # the family of a reading whose target isn't in the scene: what isn't there is named; "ask": a question
    left: tuple[ActToCome, ...] = ()  # what else the line asks for, which this turn doesn't do (second_act.py), in order
    answers: bool = False  # the line answers the question the game has open (unfinished.py)
    corrections: tuple[str, ...] = field(default=(), compare=False)  # what made it other than the model read it (intent_corrections.py)

    @property
    def then(self) -> IntentCandidate | None:
        """The act that comes after this turn's, when it is read."""
        return self.left[0].reading if self.left else None

    @property
    def then_said(self) -> str:
        return self.left[0].said if self.left else ""

    @property
    def undecided(self) -> bool:
        return self.reading is None and self.between is None


@dataclass
class Line:
    """A typed line, the scene it was typed in, and what it is read as so far."""

    document: Mapping[str, Any]
    simulation: Mapping[str, Any]
    scene: SceneView
    text: str
    choices: list[str]  # the growth choices the hero has now
    foes: list[str]  # by name, those still standing in the fight that is on
    rows: list[dict[str, Any]]  # the model's answer, as it wrote it
    question: str = ""  # what the model would ask back, and the family it is about
    about: str = ""
    readings: list[IntentCandidate] = field(default_factory=list)  # best first
    asks: bool = False  # the line only asks: its best reading did, before what is asked was looked at
    asked: tuple[IntentCandidate, ...] = ()  # what it asked about
    decided: ModelReading = field(default_factory=ModelReading)

    @cached_property
    def called(self) -> str:
        """Who here the line calls by name, or ""."""
        return called(self.scene, self.text)

    @cached_property
    def here(self) -> frozenset[str]:
        return frozenset(entity.entity_id for entity in self.scene.entities if entity.here)

    @cached_property
    def said(self) -> str:
        """The line's words with a space on either side, for a name to be looked for in."""
        return f" {words_of(self.text)} "

    @property
    def first(self) -> IntentCandidate | None:
        return self.readings[0] if self.readings else None

    @property
    def to_no_one(self) -> bool:
        """Said to nobody by name, and out of a fight: what the hero wonders aloud is the game's to answer."""
        return not self.called and not self.foes

    @property
    def is_question(self) -> bool:
        return self.text.rstrip().endswith("?")

    def first_with(self, **changes: Any) -> list[IntentCandidate]:
        """The readings, with ``changes`` made to the best of them."""
        return [replace(self.readings[0], **changes), *self.readings[1:]]


Changed = ModelReading | list[Any] | None


@dataclass(frozen=True)
class Correction:
    """``apply`` returns what settles the line, the readings it has instead, or ``None``: nothing to correct."""

    name: str
    example: str  # a line it was written for
    apply: Callable[[Line], Changed]
    families: frozenset[str] = frozenset()  # run only when the best reading is of one of these; empty: always


def correction(example: str, *families: str) -> Callable[[Callable[[Line], Changed]], Correction]:
    """A function as the ``Correction`` of its name."""
    def made(apply: Callable[[Line], Changed]) -> Correction:
        return Correction(apply.__name__, example, apply, frozenset(families))
    return made


def corrected(line: Line, corrections: Sequence[Correction | tuple[Correction, ...]], fix: Corrections, *,
              on: str = "readings") -> ModelReading | None:
    """Run ``corrections`` on ``line`` in order. What settles the line ends them and is returned; what else they change
    is left in the line (``on``: its readings, or the model's rows before there are any). Of several given as one, only
    the first that has anything to say is run."""
    for entry in corrections:
        for one in entry if isinstance(entry, tuple) else (entry,):
            if one.families and (line.first is None or line.first.family not in one.families):
                continue
            changed = one.apply(line)
            if changed is None:
                continue
            if isinstance(changed, ModelReading):
                return fix(changed, one.name)
            setattr(line, on, fix(changed, one.name, was=getattr(line, on)))
            break
    return None


def settled(family: str, target_id: str | None = None, target_kind: str | None = None, *, confidence: float = TRUSTED,
            reason: str = "model_reading", asks: bool = False, **slots: Any) -> ModelReading:
    """The line read as this and nothing else."""
    return ModelReading(reading=IntentCandidate(
        family=family, target_id=target_id, target_kind=target_kind, confidence=confidence, reason=reason, asks=asks,  # type: ignore[arg-type]
        slots=ReadingSlots(**slots)))


def told(topic: str, topics: tuple[str, ...] = ()) -> ModelReading:
    """The line answered from what the game knows: one topic of the hero's standing, and what of it was asked."""
    return settled("status", asks=True, status=(topic,), topics=topics)


def where_they_are(person: str) -> ModelReading:
    """The line answered with where somebody who isn't here is at this hour."""
    return settled("look", person, "person")


__all__ = ["ActToCome", "Correction", "Line", "ModelReading", "corrected", "correction", "settled", "told", "where_they_are"]
