"""What a line's readings come to: the one to plan, two to ask between, or a question put to someone here (EV-9)."""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneView
from app.apps.rpg.session.turn.intent_line import ModelReading
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.intent_rows import _slots

CLOSE = 0.15  # two readings within this of each other: ask which was meant


def answered(asked: list[IntentCandidate], scene: SceneView, *, choices: list[str] | None = None,
             called: str = "") -> IntentCandidate | None:
    """A line that asks or supposes, none of whose readings may be done ("what if I attacked the guide?", "who is the
    Archon?"): a question to whoever here can answer it, the one it names (``called``: by name, as it is said), the
    one being talked with, or the only person here. Its readings together say how sure the reading is that it asks, and
    one aimed at somebody here is sure enough of whom ("what if I punched the union leader?"); their targets and topics
    are what it asks about."""
    here = [entity.entity_id for entity in scene.of("person", here=True)]
    named = [reading.target_id for reading in asked if reading.target_id in here]
    answerer = next(iter(named), "") or called or (scene.focus_id if scene.focus_id in here else "") or (
        here[0] if len(here) == 1 else "")
    confidence = min(1.0, sum(reading.confidence for reading in asked))
    if not answerer or confidence < TRUSTED and answerer not in named:
        return None
    about = [topic for reading in asked for topic in (*reading.slots.topics, reading.target_id or "")
             if topic and topic != answerer]
    return IntentCandidate(family="talk", target_id=answerer, target_kind="person", confidence=max(TRUSTED, confidence),
                           reason="model_reading", asks=True,
                           slots=_slots({"topics": about} if about else {}, target=answerer, scene=scene,
                                        choices=choices))


def beside_already(readings: list[IntentCandidate], simulation: Mapping[str, Any]) -> list[IntentCandidate]:
    """The readings without the asking along of someone who already travels with the hero, when the line does more:
    "Mira, with me, we are going to the mill" is the journey, as surely as the line was read as anything. Calling back
    one who waits elsewhere, a hireling's offer taken up, and a word on their bond (parting, romance, kin, a choice
    between two) are things to do."""
    from app.apps.rpg.rules.party.join import member

    def idle(reading: IntentCandidate) -> bool:
        row = member(simulation, reading.target_id or "") if reading.family == "party" else None
        slots = reading.slots
        return (row is not None and not _s(row.get("waiting_at")) and row.get("offer_made") is not True
                and not reading.asks and not (slots.parting or slots.romance or slots.kin or slots.ultimatum))

    kept = [reading for reading in readings if not idle(reading)]
    if not kept or len(kept) == len(readings):
        return readings
    sure = max(reading.confidence for reading in readings)
    return [replace(kept[0], confidence=sure), *kept[1:]]


def decide(readings: list[IntentCandidate]) -> ModelReading:
    """The reading to plan; two close, different readings to ask between; or nothing (the line is asked about)."""
    trusted = [reading for reading in readings if reading.confidence >= TRUSTED]
    if not trusted:
        # Two of one family that together are sure: which of the two is all that is unsure ("a point in Hacking",
        # with Netcraft and Intrusion to choose from), so that is asked.
        pair = [reading for reading in readings if not readings[0].asks and reading.family == readings[0].family][:2]
        if len(pair) == 2 and pair[0].confidence + pair[1].confidence >= TRUSTED + CLOSE and (
                pair[0].target_id, pair[0].slots.choice) != (pair[1].target_id, pair[1].slots.choice):
            return ModelReading(between=(pair[0], pair[1]))
        return ModelReading()
    first = trusted[0]
    second = next((reading for reading in trusted[1:]
                   if (reading.family, reading.target_id, reading.slots.choice)
                   != (first.family, first.target_id, first.slots.choice)), None)
    if second is not None and {first.family, second.family} == {"equip", "unequip"}:
        # "I put the bow away and take up the pistol" is one act: what is taken up takes the other's place.
        return ModelReading(reading=first if first.family == "equip" else second)
    if second is not None and {first.family, second.family} == {"buy", "rest"} and not first.asks and not second.asks:
        # "I rent a bed from Ysolde and sleep until seven" is no choice of the two: the bed is taken before it is slept in.
        return ModelReading(reading=first if first.family == "buy" else second)
    if second is not None and {first.family, second.family} == {"give", "party"} and not first.asks:
        # "Juno, here is the chit. Come with me" is no choice of the two: what is held out first is what may win them.
        gift, along = (first, second) if first.family == "give" else (second, first)
        if gift.second_target_id == along.target_id:
            return ModelReading(reading=gift)
    if second is not None and "attempt" in {first.family, second.family}:
        return ModelReading(reading=first)  # an attempt is what is left when nothing else is meant: the surer of the two
    if second is not None and first.confidence - second.confidence < CLOSE:
        return ModelReading(between=(first, second))
    return ModelReading(reading=first)


__all__ = ["CLOSE", "answered", "beside_already", "decide"]
