"""Corrections of lines on eating, drinking, sleeping and care of the body."""
from __future__ import annotations

import re
from dataclasses import replace

from app.apps.rpg.foundation.state.reads import clock
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.rules.rest_hours import ahead
from app.apps.rpg.rules.survival import edible
from app.apps.rpg.session.turn import intent_asked as asked, intent_lists as lists
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.naming import named_in

_EATS = re.compile(r"^\W*i\s+(?:sit down (?:and|to)\s+)?(?:eat|have (?:a |some |my )?(?:\w+ )?(?:meal|food|bite|breakfast|lunch|dinner|supper))\b"
                   r"(?!.*\b(?:hunt|forage|search|look|find|gather|catch|fish)\b)", re.I | re.S)
_A_MEAL = re.compile(r"^[^,.!?]*\b(?:meal|food|bite|breakfast|lunch|dinner|supper)\b", re.I)  # "I eat the letter" is none
_REFILLS = re.compile(r"\b(?:refill|top up)\w*\b|\bfill(?: up)? (?:my|our|the) (?:waterskin|canteen|flask|bottle|skin)s?\b", re.I)
_DRINKS_HERE = re.compile(r"^\W*i\s+(?:drink|have|take)\b[^.!?]*\b(?:my fill|water)\b[^.!?]*\bhere\b|^\W*i\s+drink\s+my\s+fill\W*$", re.I)
_DRINKS = re.compile(r"^\W*i\s+(?:drink|have|take)\s+(?:some |a |my )?(?:sip |drink |swig |gulp )?(?:of )?(?:the )?water\b"
                     r"(?!.*\b(?:here|search|look|find|from)\b)", re.I | re.S)
_FREE_WATER = re.compile(r"\bdrink\b.*\b(?:taps?|fountains?|wells?|streams?|springs?|rivers?|brooks?|pumps?)\b", re.I)
_A_WHILE = re.compile(r"\b(hours?|minutes?)\b", re.I)

Readings = list[IntentCandidate]


@correction("Please dress my wounds, Hild", "treat")
def which_care(line: Line) -> Readings:
    """Care read with no word of which is what the line says, or what they need (``intent_asked.which_care``)."""
    return asked.which_care(line.simulation, line.readings, line.text)


@correction("I splint my broken leg")
def own_care(line: Line) -> Readings:
    """Care of the hero's own body is the hero's (``intent_asked.own_care``)."""
    return asked.own_care(line.scene, line.readings, line.text)


@correction("I take one of the remedies")
def remedy_held(line: Line) -> ModelReading | None:
    """A remedy taken or given is the one the hero carries (``intent_asked.remedy_held``)."""
    dose = None if line.foes else asked.remedy_held(line.simulation, line.scene, line.readings, line.text, sure=TRUSTED)
    return ModelReading(reading=dose) if dose else None


@correction("I ask Brother Static to examine me")
def care_asked(line: Line) -> Readings:
    """A healer asked to care for the hero (``intent_asked.care_asked``)."""
    return asked.care_asked(line.simulation, line.scene, line.readings, line.text, sure=TRUSTED)


@correction("I ask Brother Static to set Rhee's cracked ribs")
def named_care(line: Line) -> Readings:
    """Care the line gives someone here by name goes to them (``intent_asked.named_care``)."""
    return asked.named_care(line.simulation, line.scene, line.readings, line.text, sure=TRUSTED)


@correction("I go to bed on the straw pallet and sleep until seven")
def sleeps_where_paid(line: Line) -> Readings:
    """Lying down in a bed already paid for doesn't buy it again (``intent_asked.sleeps_where_paid``)."""
    return asked.sleeps_where_paid(line.simulation, line.readings, line.text, sure=TRUSTED)


@correction("We sleep rough here until eight")
def slept_rough(line: Line) -> Readings:
    """Sleeping rough is no night in a bed (``intent_asked.slept_rough``)."""
    return asked.slept_rough(line.readings, line.text)


@correction("We go home and sleep for sixteen hours", "rest", "wait")
def hours_said(line: Line) -> Readings:
    """The hours of a rest or a wait read as a plain number were lost, and sixteen hours' sleep took eight."""
    first, unit = line.readings[0], _A_WHILE.search(line.text)
    many = first.slots.quantity
    if not unit or not many or first.slots.wait_minutes or first.slots.until_hour is not None:
        return line.readings
    minutes = min(1440, many * (60 if unit[1].casefold().startswith("hour") else 1))
    return line.first_with(slots=first.slots.model_copy(update={"wait_minutes": minutes, "quantity": None}))


_MORNING = re.compile(r"\b(?:until|till?|to)\s+(?:the\s+|next\s+|tomorrow\s+)*(?:morning|dawn|daybreak|sunrise|first light)\b", re.IGNORECASE)
_HOUR = re.compile(r"\d|\b(?:three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b", re.IGNORECASE)


@correction("I sleep here until morning", "rest")
def until_morning(line: Line) -> Readings:
    """A night begun late that is to last until morning, with no hour named, is a night's sleep: at eleven it was
    refused, six being an hour too near. With half the night gone or more it is still asked about."""
    slots = line.readings[0].slots
    if slots.until_hour is None or slots.rest == "while" or line.is_question or not _MORNING.search(line.text) or _HOUR.search(line.text):
        return line.readings
    late = 240 <= ahead(clock(line.simulation) % 1440, slots.until_hour) < 480
    return line.first_with(slots=slots.model_copy(update={"until_hour": None, "tomorrow": False})) if late else line.readings


@correction("I drink my fill of the water here.", "provision")
def eats_or_drinks(line: Line) -> Readings:
    """Provisions read with no word of which are what the line says: it asked "do you look for food, look for water, fill
    your waterskin or boil its water?" of a hero already drinking."""
    first = line.readings[0]
    if first.slots.provision or line.is_question:
        return line.readings
    which = "eat" if _EATS.search(line.text) else (
        "fill" if _DRINKS_HERE.search(line.text) or _DRINKS.search(line.text) or _REFILLS.search(line.text) else "")
    return line.first_with(slots=first.slots.model_copy(update={"provision": which})) if which else line.readings


@correction("We drink some water and set off for The Undertone")
def on_the_way(line: Line) -> Readings:
    """What is eaten or drunk on setting off is no choice of the two (``intent_asked.on_the_way``)."""
    return asked.on_the_way(line.readings, line.text, sure=TRUSTED)


@correction("I eat a meal and drink some water")
def fed_first(line: Line) -> Readings:
    """Two acts, not a choice of one: the first is done (``intent_lists.fed_first``)."""
    return lists.fed_first(line.readings, line.text)


@correction("I eat a meal")
def eats_not_gathers(line: Line) -> ModelReading | None:
    """With no stall open yet and an empty pack, it was told what is dug at a mine; "I eat supper with my mother", with
    nothing to eat, was minutes spent at an empty table."""
    reading = line.decided.reading
    if reading is None or not _EATS.search(line.text) or not (
            (reading.family == "attempt" and _A_MEAL.search(line.text)) or reading.slots.provision in {"gather", "forage_food"}):
        return None
    if reading.family == "attempt":
        return settled("provision", confidence=max(reading.confidence, TRUSTED), provision="eat")
    return ModelReading(reading=replace(reading, slots=reading.slots.model_copy(update={"provision": "eat"})))


_ANY_FOOD = re.compile(r"\b(?:something|anything|food|(?:a|my|some|the)? ?(?:meal|bite|breakfast|lunch|dinner|supper|provisions|rations?))\b"
                       r"|\beat(?:s|ing)?(?: now| here| up| well| again)*\s*(?:[.,!]|$|with\b|and\b|before\b|from\b|out\b)", re.I)


def _food_meant(line: Line) -> str:
    """The food in the pack a line of eating means: the one it names, or the only one there is where it names none
    ("I eat an apple" isn't the ration). "" for either of two."""
    carried = {str(item.get("item_id") or item.get("id") or "") for item, _ in edible(line.simulation, "hunger")}
    foods = [entity for entity in line.scene.of("item") if entity.entity_id in carried]
    meant = [entity for entity in foods if named_in(entity, line.said)] or (foods if _ANY_FOOD.search(line.said) else [])
    return meant[0].entity_id if len({entity.names[:1] for entity in meant}) == 1 else ""


@correction("I eat a coarse ration")
def eats_what_is_carried(line: Line) -> ModelReading | None:
    """Read as eating and no more, with one food in the pack, it was "You carry food. Say which you eat", and one food."""
    reading = line.decided.reading
    food = _food_meant(line) if reading is not None and reading.slots.provision == "eat" and not reading.asks else ""
    return settled("use_item", food, "item", confidence=max(reading.confidence, TRUSTED)) if food and reading else None


@correction("I drink some water with Tamsin")
def drinks_from_the_skin(line: Line) -> ModelReading | None:
    """Thirsty and with a full skin, the hero was told only that the skin is full already."""
    reading, skin = line.decided.reading, line.scene.entity("item:waterskin")
    if reading is None or skin is None or reading.slots.provision not in {"fill", "forage_water"} or not _DRINKS.search(line.text):
        return None
    return ModelReading(reading=replace(reading, family="use_item", target_id=skin.entity_id, target_kind=skin.kind,
                                        slots=ReadingSlots()))


@correction("I buy a waterskin refill")
def refill_not_bought(line: Line) -> ModelReading | None:
    """It bought a second waterskin, for the price of ten meals."""
    reading = line.decided.reading
    fills = [row for row in line.readings if row.slots.provision == "fill"]
    if reading is None or reading.family != "buy" or not _REFILLS.search(line.text) or not any(
            row.family == "provision" for row in fills):
        return None
    return ModelReading(reading=fills[0])


@correction("I drink my fill of water here.")
def eats_or_drinks_here(line: Line) -> ModelReading | None:
    """Read as no clear thing, it was an attempt the narrator told as drinking while the thirst stayed: whether there is
    water here to drink, the rule says. And so with "I eat something from my pack", which held no food, and was told as a
    meal that steadied the stomach."""
    eats = not line.readings and not line.question and _EATS.search(line.text)
    if not eats and not _DRINKS_HERE.search(line.text):
        return None
    if eats and (food := _food_meant(line)):
        return settled("use_item", food, "item")
    return settled("provision", provision="eat" if eats else "fill")


@correction("I drink from the public tap")
def free_water(line: Line) -> ModelReading | None:
    """It was asked back, no tap being listed: whether there is free water, the rule says."""
    if line.about != "provision" or line.is_question or not _FREE_WATER.search(line.text):
        return None
    return settled("provision", provision="forage_water")


__all__ = ["care_asked", "drinks_from_the_skin", "eats_not_gathers", "eats_or_drinks", "eats_or_drinks_here", "fed_first", "free_water",
           "hours_said", "named_care", "on_the_way", "own_care", "refill_not_bought", "remedy_held", "sleeps_where_paid", "slept_rough",
           "until_morning", "which_care"]
