"""Corrections of lines on what the hero learns, raises, has taught or takes back (ability-trees.md)."""
from __future__ import annotations

import re
from dataclasses import replace

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reads import person_name
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.dialogue.plan import SERVICE
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.rules.player.services import provider_here
from app.apps.rpg.rules.powers.learning import TOPIC, taught
from app.apps.rpg.session.turn.intent_decide import CLOSE
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled, where_they_are
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.intent_scene import _all_growth, _choice_named, _each_named
from app.apps.rpg.session.turn.naming import called, named_in, words_of

_RAISES = re.compile(r"(?:i(?:'d like to| want to|'ll| will)?\s+)?(?:raise|increase|improve|boost|put|spend|learn)\b", re.IGNORECASE)
_UNLEARNS = re.compile(r"\b(?:respec|retrain|re-?learn|unlearn|forget|(?:take|pull) (?:\w+ ){0,3}apart|start (?:over|again|afresh)|(?:take|get|give) (?:\w+ ){0,5}back)\b", re.I)
# One power the hero has, to be rid of: "I give up Dull Pulse for good".
_GIVES_UP = re.compile(r"\b(?:giv(?:e|ing) up|forget|unlearn|be rid of|get rid of)\b", re.I)
_AGREES = re.compile(r"\b(?:do it|go ahead|i(?:'|\u2019)?(?:ll| will) pay|i pay|i agree|agreed|yes|deal|let(?:'|\u2019)?s do it)\b", re.I)
_LEARNS = re.compile(r"\b(?:i|we)(?:'|\u2019)?(?:ll| will)? (?:pay|learn)\b|\bteach me\b", re.I)
# Learning asked of nobody: what comes next for the hero, or what their points buy.
_WHATS_NEXT = re.compile(r"\bwhat (?:else |more )?(?:can|could|should|do) i (?:learn|spend|buy|raise|improve)\b.*\b(?:next|points?)\b", re.I)
# Asked of nothing at all, and no gear is meant: "What can I improve now?" was read as making something.
_WHAT_TO_RAISE = re.compile(r"\W*(?:what|which) (?:else |more |new )?(?:(?:powers?|skills?|abilit(?:y|ies)|perks?) )?(?:can|could|should) i "
                            r"(?:improve|raise|learn)(?: (?:in|at|about myself))?(?: now)?(?:,? and (?:from whom|who from|where))?\W*", re.I)

# A companion left to choose what they learn: "I let Edda choose her own growth".
_LETS = re.compile(r"\blet (?P<who>\w+)\b.{0,20}? (?:choose|decide|pick)\b(?! (?:a|the) (?:lock|fight))", re.I)
_TELLS_TO = re.compile(r"\b(?:tell|ask|have) (?P<who>\w+)\b.{0,20}? (?:choose|decide|pick)\b.*\b(?:grow|growth|learn|get better at)\b", re.I)

# An hour given to a power, and not the power used: "I practise my dull pulse for an hour" was told it needs a foe.
_PRACTISES = re.compile(r"^\W*(?:(?:i|we|let me)(?:(?:'|\u2019)(?:ll|d like to)| will| want to| go on| keep)? )?"
                        r"(?:practi[sc]\w*|train\w*|drill\w*|rehears\w*)\b(?! (?:on|against)\b)", re.I)
# A power used, where the question asked back doesn't say what it is about.
_USES = re.compile(r"\W*(?:(?:i|we)(?:(?:'|\u2019)ll| will| try to)? )?(?:use|cast|fire|send|throw|turn|aim|loose|strike|hit)\b", re.I)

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


@correction("I let Edda choose her own growth")
def growth_left_to_them(line: Line) -> ModelReading | None:
    """Asked back whose points were meant, with "Let Edda choose" on offer: the companion named has a pick waiting."""
    said = _LETS.search(line.text) or _TELLS_TO.search(line.text)
    if said is None or line.asks or line.about not in {"", "grow", "party", "attempt"}:
        return None
    theirs = [choice for choice in line.choices if choice.startswith("member:") and choice.endswith(":let")
              and said["who"].casefold() in words_of(person_name(line.simulation, choice[len("member:"):-len(":let")])).split()]
    return settled("grow", choice=theirs[0]) if len(theirs) == 1 else None


@correction("I practise my dull pulse for an hour", "ability")
def power_practised(line: Line) -> ModelReading | None:
    """A power is learnt better by its skill: with nobody it is used on, the hour goes to that skill's practice."""
    first = line.readings[0]
    if line.foes or first.second_target_id or not _PRACTISES.search(line.text):
        return None
    skill = _s(_d(ability_use.find(line.document, first.target_id or "")).get("skill"))
    return settled("practice", f"skill:{skill}", "skill") if skill and line.scene.entity(f"skill:{skill}") else None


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


@correction("I give up Dull Pulse for good")
def power_given_up(line: Line) -> ModelReading | None:
    """It was told they already know it, or asked back: no power is unlearnt by itself, so the one here who retrains the
    hero says what they give back and for how much. With none here the rule says who does it."""
    if line.foes or line.about not in {"", "grow", "ability"} or (line.first is not None and line.first.family not in {"grow", "ability"}):
        return None
    if not _GIVES_UP.search(line.text) or not any(
            named_in(line.scene.entity(_s(row.get("ability_id"))), f" {words_of(line.text)} ") for row in ability_use.known(line.document)
            if line.scene.entity(_s(row.get("ability_id"))) is not None):
        return None
    kinds = _l(_d(_d(_d(line.document.get("state")).get("ability_tree")).get("respec")).get("service"))
    who = provider_here(line.simulation, kinds, asked=line.called)[0]
    return settled("talk", who, "person", asks=True, topics=(SERVICE + "respec",)) if who else settled("grow", choice="respec")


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


@correction("What could I learn now?", "grow", "talk", "craft")
def what_can_be_learned(line: Line) -> ModelReading | None:
    """It asks where the hero stands, of no one: a guide beside them answered it as talk."""
    asked = line.asks and not line.called and (_WHATS_NEXT.search(line.text) or _WHAT_TO_RAISE.fullmatch(line.text))
    if not _learning_asked(line) and not asked:
        return None
    first = line.readings[0]
    return settled("status", confidence=first.confidence, reason=first.reason, asks=True, status=("skills", "progress"))


@correction("Could I take back what I have learned?")
def service_asked(line: Line) -> ModelReading | None:
    """Asked of the one who does it, it was answered that nobody does: they are told what they charge and how long it
    takes (rules/player/services, rules/powers/learning). "Dall, could you retrain me?", read as the deed, was answered
    by the rule with another's price."""
    first = line.first
    if first is None or not (line.asks or line.is_question):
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
    says what it still needs. Points put in skills this world doesn't have are answered with what points buy here: it
    asked back "as skills, abilities or attributes?", with the people standing by to choose from."""
    if line.about != "grow":
        return None
    if named := _choice_named(line.document, _all_growth(line.document), line.text):
        return settled("grow", choice=named)
    points = _RAISES.match(line.text.strip()) and re.search(r"\bpoints?\b", line.text, re.I)
    return settled("status", asks=True, status=("skills", "progress")) if points else None


@correction("I use Dull Pulse on it")
def power_with_no_foe(line: Line) -> ModelReading | None:
    """With its fight over and nothing here to strike, it was asked back which creature is meant, out of every kind the
    world has: the one power the line names is used, and the rule says it needs a foe."""
    if line.foes or line.about not in {"", "ability"} or not (line.about or _USES.match(line.text)):
        return None
    said = f" {words_of(line.text)} "
    if any(named_in(one, said) for kind in ("person", "creature") for one in line.scene.of(kind, here=True)):
        return None
    named = [one.entity_id for one in line.scene.of("ability") if named_in(one, said)]
    power = ability_use.find(line.document, named[0]) if len(named) == 1 else None
    effect = ability_use.in_fight(power) if power is not None else None
    return settled("ability", named[0], "ability") if effect is not None and (effect.strikes or effect.aimed) else None


__all__ = ["each_growth_named", "growth_asked_of_them", "growth_by_its_name", "growth_left_to_them", "growth_named", "growth_raised",
           "learning_from_someone_away", "lesson_here", "power_given_up", "power_practised", "power_with_no_foe", "respec_agreed", "service_asked", "teacher_asked", "what_can_be_learned"]
