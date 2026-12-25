"""Corrections of lines on what the hero learns, raises, has taught or takes back (ability-trees.md)."""
from __future__ import annotations

import re
from dataclasses import replace

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.dialogue.plan import SERVICE
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.session.turn.intent_decide import CLOSE
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled, where_they_are
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.intent_scene import _all_growth, _choice_named, _each_named
from app.apps.rpg.session.turn.naming import called

_RAISES = re.compile(r"(?:i(?:'d like to| want to|'ll| will)?\s+)?(?:raise|increase|improve|boost|put|spend|learn)\b", re.IGNORECASE)
_UNLEARNS = re.compile(r"\b(?:respec|retrain|re-?learn|unlearn|(?:take|pull) (?:\w+ ){0,3}apart|start (?:over|again|afresh)|(?:take|get|give) (?:\w+ ){0,5}back)\b", re.I)
_AGREES = re.compile(r"\b(?:do it|go ahead|i(?:'|\u2019)?(?:ll| will) pay|i pay|i agree|agreed|yes|deal|let(?:'|\u2019)?s do it)\b", re.I)
_LEARNS = re.compile(r"\b(?:i|we)(?:'|\u2019)?(?:ll| will)? (?:pay|learn)\b|\bteach me\b", re.I)

Readings = list[IntentCandidate]


def _several_named(line: Line) -> str:
    return _each_named(line.document, [*line.choices, *_all_growth(line.document)], line.text)


def _put_to(line: Line) -> str:
    """The one here that a line of growing is said to: whom the model aimed it at, else who is talked with."""
    if line.first is None or line.first.family != "grow" or line.first.asks:
        return ""
    aimed = _s(line.rows[0].get("target_id")) if line.rows else ""
    return next((who for who in (aimed, line.scene.focus_id or "") if (one := line.scene.entity(who) if who else None)
                 is not None and one.kind == "person" and one.here), "")


def _asked_to_teach(line: Line) -> str:
    """Who here the model aimed a line of growing at that names nothing to grow in; "" otherwise."""
    them = _put_to(line)
    aimed = _s(line.rows[0].get("target_id")) if line.rows else ""
    return them if them and them == aimed and line.first is not None and not line.first.slots.choice else ""


@correction("I raise my constitution")
def growth_raised(line: Line) -> Readings | None:
    """It was read, unsure, as an ability of no name, and ten minutes went on nothing."""
    if line.readings or not _RAISES.match(line.text.strip()) or not _choice_named(line.document, line.choices, line.text):
        return None
    return [IntentCandidate(family="grow", confidence=TRUSTED, reason="model_reading")]


@correction("I learn Black Ice and spend a point on Ping", "grow")
def each_growth_named(line: Line) -> Readings | None:
    """Several named in one line were asked back about ("Do you mean 'learn black ice' or 'spend a point'?"): each in turn."""
    first = line.readings[0]
    several = "" if first.asks else _several_named(line)
    if not several:
        return None
    each = first.slots.quantity if re.search(r"\beach\b", line.text, re.I) else None
    return [replace(first, confidence=max(TRUSTED + CLOSE, first.confidence),
                    slots=first.slots.model_copy(update={"choice": several, "quantity": each}))]


@correction("I learn Forensic Overlay", "grow")
def growth_named(line: Line) -> Readings | None:
    """What the line names is what is meant, however sure the reading was of it: it was read as the Forensics skill,
    unsure, and told as an attempt that came to nothing."""
    first = line.readings[0]
    named = "" if first.asks else (_choice_named(line.document, line.choices, line.text)
                                   or _choice_named(line.document, _all_growth(line.document), line.text))
    if not named:
        return None
    taught = f"learn:{named.partition(':')[2]}"
    if taught in line.choices and first.slots.choice == taught and not re.search(r"\bpoints?\b", line.text, re.I):
        named = taught  # learned of the one here who teaches it, for coin: points are spent on it after
    grown = replace(first, confidence=max(TRUSTED + CLOSE, first.confidence), slots=first.slots.model_copy(update={"choice": named}))
    return [grown, *(row for row in line.readings[1:] if row.family != "grow" or row.slots.choice)]


@correction("Do it, Oren. Retrain me, I'll pay", "grow")
def respec_agreed(line: Line) -> Readings | None:
    """The terms were said over again: what is agreed to is done."""
    first = line.readings[0]
    if first.asks or first.slots.choice or "respec" not in line.choices or not (
            _UNLEARNS.search(line.text) and _AGREES.search(line.text)):
        return None
    return line.first_with(confidence=max(TRUSTED + CLOSE, first.confidence), slots=first.slots.model_copy(update={"choice": "respec"}))


@correction("Tamsin, teach me Ghosthand", "grow")
def growth_asked_of_them(line: Line) -> Readings | None:
    """The one it is asked of does it, and names the price."""
    first, them = line.readings[0], _put_to(line)
    return line.first_with(second_target_id=them) if them and first.slots.choice and not first.second_target_id else None


@correction("I pay Tamsin Rho and learn it", "grow")
def lesson_here(line: Line) -> ModelReading | None:
    """No power was named: said to her, she counted sixty credits nobody had paid."""
    from app.apps.rpg.rules.powers.learning import taught

    teacher = _asked_to_teach(line)
    if not teacher or not _LEARNS.search(line.text):
        return None
    theirs = taught(_d(_d(_d(_sections.world_model_of(line.simulation)).get("npcs")).get(teacher)))
    lessons = [replace(line.readings[0], confidence=TRUSTED + CLOSE, slots=ReadingSlots(choice=choice)) for choice in line.choices
               if choice.startswith("learn:") and choice.partition(":")[2] in theirs]
    if len(lessons) == 1:
        return ModelReading(reading=lessons[0])
    return ModelReading(between=tuple(lessons[:3])) if lessons else None


@correction("Oren, I want you to take my skills apart so I can learn them again", "grow")
def teacher_asked(line: Line) -> Readings | None:
    """It named no choice, and was told as an attempt that came to nothing: what is asked of someone here is theirs to
    answer, with what they charge."""
    teacher = _asked_to_teach(line)
    if not teacher:
        return None
    return line.first_with(family="talk", target_id=teacher, target_kind="person", asks=True,
                           slots=ReadingSlots(topics=(SERVICE + "respec",) if _UNLEARNS.search(line.text) else ()))


def _learning_asked(line: Line) -> bool:
    first = line.first
    return (line.asks and first is not None and first.family == "grow" and not first.slots.choice
            and first.target_id not in line.here)


@correction("What can you teach me, Static?", "grow")
def learning_from_someone_away(line: Line) -> ModelReading | None:
    """Asked by name of someone elsewhere, it is no question about the hero."""
    away = called(line.scene, line.text, here=False) if _learning_asked(line) and not line.called else ""
    return where_they_are(away) if away else None


@correction("What could I learn now?", "grow")
def what_can_be_learned(line: Line) -> ModelReading | None:
    """It asks where the hero stands, of no one: a guide beside them answered it as talk."""
    if not _learning_asked(line):
        return None
    first = line.readings[0]
    return settled("status", confidence=first.confidence, reason=first.reason, asks=True, status=("skills", "progress"))


@correction("Could I take back what I have learned?")
def service_asked(line: Line) -> ModelReading | None:
    """Asked of the one who does it, it was answered that nobody does: they are told what they charge and how long it
    takes (rules/player/services, rules/powers/learning)."""
    from app.apps.rpg.rules.powers.learning import TOPIC

    first = line.first
    if first is None or not line.asks:
        return None
    choice = first.slots.choice
    kind = choice.partition(":")[0]
    if kind not in {"install", "remove", "respec", "learn"}:
        return None
    people = [entity.entity_id for entity in line.scene.of("person", here=True)]
    hearer = next((who for who in (first.target_id, line.called, line.scene.focus_id, people[0] if len(people) == 1 else "")
                   if who and who in people), "")
    if not hearer:
        return None
    return settled("talk", hearer, "person", confidence=max(TRUSTED, first.confidence), asks=True,
                   topics=(TOPIC + choice.removeprefix("learn:") if kind == "learn" else SERVICE + choice,))


@correction("I learn Forensic Overlay, with no point left")
def growth_by_its_name(line: Line) -> ModelReading | None:
    """It was asked back as something unknown: what the hero's tree has by that name is the growth meant, and the rule
    says what it still needs."""
    named = _choice_named(line.document, _all_growth(line.document), line.text) if line.about == "grow" else ""
    return settled("grow", choice=named) if named else None


__all__ = ["each_growth_named", "growth_asked_of_them", "growth_by_its_name", "growth_named", "growth_raised",
           "learning_from_someone_away", "lesson_here", "respec_agreed", "service_asked", "teacher_asked", "what_can_be_learned"]
