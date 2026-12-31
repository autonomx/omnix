"""A question put to no one that the world has an answer to: the news, the places the hero knows, sickness about, who heals. The model reads such
a line as a look round, a try at something or what others are up to, and each of those told nothing of what was asked.
Read by ``session/turn/intent.py`` after the model."""
from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reads import hero_location
from app.apps.rpg.rules.health.asked import asked_of_healers, asked_of_sickness
from app.apps.rpg.rules.health.effects import HERO
from app.apps.rpg.rules.health.healers import is_healer
from app.apps.rpg.rules.health.supplies import REMEDY
from app.apps.rpg.rules.health.talk import shows
from app.apps.rpg.rules.health.treat import carried, wanted
from app.apps.rpg.rules.hero_knowledge import asked_of_places
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneView
from app.apps.rpg.rules.rest import room_paid_for
from app.apps.rpg.rules.rumours import asked_of_news
from app.apps.rpg.rules.undertakings.moves import is_asking
from app.apps.rpg.session.turn.naming import called as called_here, put_to_here, spoken_names, words_of
from app.apps.rpg.foundation.state.party_book import active_members


def asked_of_no_one(readings: list[IntentCandidate], text: str, *, sure: float, called: bool = False) -> IntentCandidate | None:
    """The status answer a question asked of no one has, or ``None``. A line the model takes as talk is somebody's to
    answer, and so is an act it plainly names (a patient, a creature to look at). ``called`` is a line that has a name
    of the scene in it: "a healer" is one there, and who heals is still what it asks."""
    first = readings[0] if readings else None
    if first is not None and (first.family == "talk" or first.family == "treat" and first.target_id):
        return None
    topic = "healers" if asked_of_healers(text) else "" if called else "sickness" if asked_of_sickness(text) \
        else "places" if asked_of_places(text) else "news" if asked_of_news(text) else ""
    return IntentCandidate(family="status", confidence=sure, reason="model_reading", asks=True,
                           slots=ReadingSlots(status=(topic,))) if topic else None  # type: ignore[arg-type]


_FEE = re.compile(r"\b(?:charge|cost|price|fee|how much|(?:what|how much) (?:do|would|will) you (?:ask|want|take))\b", re.IGNORECASE)


def fee_asked(simulation: Mapping[str, Any], scene: SceneView, readings: list[IntentCandidate], text: str, *,
              sure: float) -> IntentCandidate | None:
    """What a healer asks for their care, asked of them ("What do you charge to treat a wound?"): a question they
    answer, never the care itself. Of whoever is talked with, if they heal, else the one healer here."""
    first = readings[0] if readings else None
    if first is None or first.family != "treat" or not text.rstrip(" \"\u201d").endswith("?") or not _FEE.search(text):
        return None
    healers = [entity.entity_id for entity in scene.entities if entity.kind == "person" and is_healer(simulation, entity.entity_id)]
    asked = scene.focus_id if scene.focus_id in healers else healers[0] if len(healers) == 1 else ""
    return IntentCandidate(family="talk", target_id=asked, confidence=sure, reason="model_reading", asks=True) if asked else None


_MY_HURT = re.compile(r"\bmy (?:(?:own|left|right|broken|fractured|cracked|twisted|bad|hurt|sore|aching|open|bleeding|infected|"
                      r"festering|septic) ){0,2}(?:legs?|arms?|ribs?|heads?|limbs?|wounds?|cuts?|gash(?:es)?|injur(?:y|ies)|bones?|"
                      r"fever|cough|flu|gut|sores?|illness|sickness|infection|concussion)\b", re.IGNORECASE)


_CARE_FOR_ME = re.compile(r"^\W*(?:i|we)\s+(?:ask|have|let|get|want|pay|beg|tell)\b[^?]*\b(?:me|my)\b[^?]*$|"
                          r"\b(?:can|could|will|would) you\b.*\b(?:me|my)\b", re.IGNORECASE | re.DOTALL)


_CARE_OF_ME = (  # what a healer is asked to do for the hero, by the words that name it
    ("examine", re.compile(r"\bto (?:examine|look at|look over|check(?: on| over)?|see) (?:me|my)\b|\bto (?:look|check) me over\b", re.IGNORECASE)),
    ("dress", re.compile(r"\bto (?:dress|clean|bandage|bind|stitch|sew up) my\b", re.IGNORECASE)),
    ("set", re.compile(r"\bto (?:set|splint) my\b", re.IGNORECASE)))


_LOOKS_AT_THEM = re.compile(  # "examine the doctor", "take a look at the doctor", "look the doctor over"
    r"^\W*(?:i\s+)?(?:(?:examine|inspect|study|observe|look (?:at|over)|check (?:out|over)|(?:take|have) a (?:\w+ )?look at)\s+[^,?]*"
    r"|(?:look|check|size)\s+[^,?]+\s+(?:over|out|up|up and down)\W*)$", re.IGNORECASE)
_ME = re.compile(r"\b(?:me|my|us|our|myself)\b", re.IGNORECASE)


def healer_examined(simulation: Mapping[str, Any], readings: list[IntentCandidate], text: str, healers: Collection[str],
                    *, sure: float) -> list[IntentCandidate]:
    """A healer the hero examines ("examine the doctor") is not asked for anything: read as the healer, the one healed or
    both, they took the hero's coin for it. It is a look at them, or the hero's own care of a healer who is ill."""
    first = readings[0] if readings else None
    if first is None or first.family != "treat" or first.slots.treatment != "examine" or not _LOOKS_AT_THEM.search(text) \
            or _ME.search(text):
        return readings
    named = {who for who in (first.target_id, first.second_target_id) if who}
    if len(named) != 1 or not named <= set(healers):
        return readings
    [healer] = named
    seen = replace(first, target_id=healer, target_kind="person", second_target_id=None)
    if not wanted(simulation, healer):
        seen = replace(seen, family="look", slots=ReadingSlots(), confidence=max(sure, first.confidence))
    return [seen, *readings[1:]]


def care_asked(simulation: Mapping[str, Any], scene: SceneView, readings: list[IntentCandidate], text: str, *,
               sure: float) -> list[IntentCandidate]:
    """A healer here asked to care for the hero ("I ask Brother Static to examine me"): read so, unsure and with the
    healer as the patient, it was a try at which nothing came of it. A companion told to look after the hero is asked too."""
    readings = companion_care(simulation, readings, text, sure=sure)
    first = readings[0] if readings else None
    healers = {entity.entity_id for entity in scene.entities if entity.kind == "person" and entity.here
               and is_healer(simulation, entity.entity_id)}
    if (seen := healer_examined(simulation, readings, text, healers, sure=sure)) is not readings:
        return seen
    if (first is None or first.confidence < sure) and (asked := put_to_here(scene, text)) in healers:
        # Read as looking about the place, with no trust in it, "I ask Brother Static to examine me" told nothing.
        for treatment, words in _CARE_OF_ME:
            if words.search(text):
                return [IntentCandidate(family="treat", second_target_id=asked, confidence=sure, reason="model_reading",
                                        slots=ReadingSlots(treatment=treatment))]  # type: ignore[arg-type]
    if first is None or first.family != "treat" or not first.slots.treatment or not _CARE_FOR_ME.search(text) \
            or not {first.target_id, first.second_target_id} & healers:
        return readings
    healer = first.second_target_id if first.second_target_id in healers else first.target_id
    return [replace(first, target_id=None, target_kind=None, second_target_id=healer, asks=False,
                    confidence=max(sure, first.confidence)), *readings[1:]]


_LOOK_AFTER_ME = re.compile(r"\b(?:look after|take care of|care for|tend(?: to)?|nurse|treat|heal|see to)\s+(?:me\b|my\b)|"
                            r"\b(?:patch|fix) me up\b", re.IGNORECASE)


def companion_care(simulation: Mapping[str, Any], readings: list[IntentCandidate], text: str, *, sure: float
                   ) -> list[IntentCandidate]:
    """A companion asked to look after the hero, who is ill or hurt ("Ines, look after me"): care that is asked of them.
    Read as an order to stand guard, one who is no healer stood guard and the sick hero was told nothing of it."""
    from app.apps.rpg.rules.health.talk import hurts

    first = readings[0] if readings else None
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return readings  # in a fight it is their guard that is asked for
    if first is None or first.family != "order" or first.slots.order != "guard" or not first.target_id \
            or first.second_target_id not in {None, "", HERO} or not _LOOK_AFTER_ME.search(text):
        return readings
    ill, hurt = shows(simulation, HERO), hurts(simulation, HERO)
    if not ill and not hurt:
        return readings
    return [replace(first, family="treat", target_id=None, target_kind=None, second_target_id=first.target_id, asks=False,
                    confidence=max(sure, first.confidence), slots=ReadingSlots(treatment="nurse" if ill else "dress")),
            *readings[1:]]


_CARE_SAID = (  # which care a line asks for, by its verb
    ("set", re.compile(r"\b(?:set|splint)(?:s|ting|ing)?\b.*\b(?:bones?|legs?|arms?|ribs?|wrists?|limbs?|ankles?)\b", re.IGNORECASE)),
    ("dose", re.compile(r"\bremed(?:y|ies)\b|\bmedicines?\b|\bdose\b", re.IGNORECASE)),
    ("dress", re.compile(r"\b(?:dress|clean|bandag|bind|bound|stitch|sew|patch)\w*\b|\bwounds?\b|\bcuts?\b|\bgash(?:es)?\b", re.IGNORECASE)),
    ("examine", re.compile(r"\bexamin\w*\b|\blook\w* (?:at|over)\b|\bcheck\w*\b", re.IGNORECASE)),
    ("nurse", re.compile(r"\bnurs\w*\b|\blook\w* after\b|\b(?:tend|sit) (?:to|with)\b", re.IGNORECASE)))


def which_care(simulation: Mapping[str, Any], readings: list[IntentCandidate], text: str) -> list[IntentCandidate]:
    """Care the model read without saying which ("Please dress my wounds, Hild. Here are your nine copper") is the one
    the line's verb names, else the first that would do its patient good; it was asked back, though the line had said."""
    def care(row: IntentCandidate) -> str:
        said = next((treatment for treatment, words in _CARE_SAID if words.search(text)), "")
        return said or next(iter(wanted(simulation, row.target_id or HERO)), "")

    return [replace(row, slots=row.slots.model_copy(update={"treatment": care(row)}))
            if row.family == "treat" and not row.slots.treatment and care(row) else row for row in readings]


def own_care(scene: SceneView, readings: list[IntentCandidate], text: str) -> list[IntentCandidate]:
    """Care of the hero's own body is the hero's, whoever the model aimed it at ("I splint my broken leg" was aimed at
    their mother, across the city); one the line names is the healer asked for it."""
    said = f" {' '.join(re.findall(r'[a-z0-9]+', text.lower()))} "

    def named(target: str) -> bool:
        entity = scene.entity(target)
        return entity is not None and any(f" {word} " in said for name in entity.names
                                          for word in re.findall(r"[a-z0-9]+", name.lower()) if len(word) > 2)

    if not _MY_HURT.search(text):
        return readings
    return [replace(row, target_id=None, target_kind=None,
                    second_target_id=row.second_target_id or (row.target_id if named(row.target_id) else None))
            if row.family == "treat" and row.target_id else row for row in readings]


_TO_A_NAME = re.compile(r"\b(?:[Gg]o|[Hh]ead|[Ww]alk|[Tt]ravel|[Rr]ide|[Dd]rive|[Rr]un|[Rr]eturn|[Ss]et (?:out|off))\b(?:\s+[a-z]+){0,3}?\s+"
                        r"(?:to|into|towards?|for)\s+(?:the\s+)?([A-Z][\w'\u2019-]*(?:\s+(?:of\s+(?:the\s+)?)?[A-Z][\w'\u2019-]*)*)")


def no_such_place(scene: SceneView, text: str) -> str:
    """What is asked back of a walk to a name nothing the hero knows of has ("We walk to Lantern Market", of a city
    with a Lantern Street): read as going somewhere else, with no trust in it, ten minutes passed and the prose told
    of a walk the hero never took. Empty when the line names no place, or one the hero knows."""
    found = _TO_A_NAME.search(text)
    if found is None or text.rstrip(" \"\u201d").endswith("?"):
        return ""

    def words(name: str) -> set[str]:
        return {word for word in re.findall(r"[^\W_]+", name.casefold()) if len(word) > 2 and word != "the"}

    name, wanted = found.group(1), words(found.group(1))
    if not wanted or any(wanted <= words(known) for entity in scene.entities for known in entity.names):
        return ""
    close = sorted({entity.names[0] for entity in scene.entities if entity.kind == "place" and entity.names
                    and wanted & words(entity.names[0])})[:3]
    return f"You know of no place called {name}. " + (
        f"Do you mean {' or '.join(close)}?" if close else "Where do you mean to go?")


def _said(entity: Any, text: str, *, by_name: bool = False) -> bool:
    """Whether a line says someone; ``by_name``, by their own name and not what they are ("I nurse Rhee" names no nurse)."""
    words = f" {' '.join(re.findall(r'[a-z0-9]+', text.lower()))} "
    return any(f" {word} " in words for name in (entity.names[:1] if by_name else entity.names) for word in re.findall(r"[a-z0-9]+", name.lower())
               if len(word) > 2 and word not in {"the", "brother", "sister", "doctor"})


def _said_here(scene: SceneView, text: str, *, by_name: bool = False) -> list[Any]:
    """The people here a line says; one said by their whole name is not the other of the family ("Jun Vail", beside Ari)."""
    people = [entity for entity in scene.entities if entity.kind == "person" and entity.here and _said(entity, text, by_name=by_name)]
    whole = [entity for entity in people if entity.names and " " in entity.names[0].strip() and re.search(
        rf"\b{re.escape(entity.names[0])}\b", text, re.IGNORECASE)]
    if not whole:
        return people
    shared = {word for entity in whole for word in re.findall(r"[a-z0-9]+", entity.names[0].lower())}
    return whole + [entity for entity in people if entity not in whole and any(
        re.search(rf"\b{word}\b", text, re.IGNORECASE) for name in (entity.names[:1] if by_name else entity.names)
        for word in re.findall(r"[a-z0-9]+", name.lower()) if len(word) > 2 and word not in shared | {"the", "brother", "sister", "doctor"})]


def named_care(simulation: Mapping[str, Any], scene: SceneView, readings: list[IntentCandidate], text: str, *,
               sure: float) -> list[IntentCandidate]:
    """Care the line gives someone here by name goes to them ("I ask Brother Static to set Rhee's cracked ribs"): aimed,
    with no trust in it, at the hero's mother across the city, it was a try that nothing came of. The healer is the one
    the reading or the line names."""
    first = readings[0] if readings else None
    if first is None or first.family != "treat" or not first.slots.treatment or text.rstrip(" \"\u201d").endswith("?"):
        return readings
    if first.second_target_id is None and (away := [
            entity.entity_id for entity in scene.entities if entity.kind == "person" and not entity.here
            and entity.entity_id != first.target_id and is_healer(simulation, entity.entity_id) and _said(entity, text, by_name=True)]):
        # "I ask Brother Static for a remedy", a district away from him, was told "you have no remedy to give": the
        # rule says that he is not here, and where he is.
        return [replace(first, second_target_id=away[0], asks=False, confidence=max(sure, first.confidence)), *readings[1:]]
    if _MY_HURT.search(text):
        return readings
    people = _said_here(scene, text)
    healers = [entity.entity_id for entity in people if is_healer(simulation, entity.entity_id)]
    hurt = [entity.entity_id for entity in people if entity.entity_id not in {*healers, first.second_target_id}]
    if len(hurt) != 1 or first.target_id == hurt[0] and first.confidence >= sure:
        return readings
    by = first.second_target_id if first.second_target_id in healers else healers[0] if len(healers) == 1 else None
    return [replace(first, target_id=hurt[0], target_kind="person", second_target_id=by, asks=False,
                    confidence=max(sure, first.confidence)), *readings[1:]]


_DOSES = re.compile(r"^\W*(?:i|we)\s+(?:take|drink|swallow|use|give|hand|administer)\b.*\bremed(?:y|ies)\b(?!.*\b(?:from|off)\b)[^?]*$", re.IGNORECASE | re.DOTALL)


def remedy_held(simulation: Mapping[str, Any], scene: SceneView, readings: list[IntentCandidate], text: str, *,
                sure: float) -> IntentCandidate | None:
    """A remedy taken or given to the sick, of the one kind the hero carries ("I take one of the remedies", "I give Jun
    Vail the other"): the hero was asked which was meant, among the seven of the stall they had just bought it from,
    then read as stealing one of those; and the one given changed hands and was never taken."""
    if readings and readings[0].family not in {"steal", "take", "give", "use_item"}:
        return None
    if not _DOSES.search(text) or len({item.get("name") for item in carried(simulation, REMEDY)}) != 1:
        return None
    given = [entity.entity_id for entity in _said_here(scene, text, by_name=True)]
    if len(given) > 1 or not given and re.search(r"\b(?:give|hand|administer)\b", text, re.IGNORECASE):
        return None
    if given and not shows(simulation, given[0]):
        return None  # a gift to someone well
    return IntentCandidate(family="treat", target_id=given[0] if given else None, target_kind="person" if given else None,
                           confidence=sure, reason="model_reading", slots=ReadingSlots(treatment="dose"))


_EATS_OR_DRINKS = re.compile(r"\b(?:eat|drink|sip|swallow)\b", re.IGNORECASE)
_LOOKS_FOR = re.compile(r"\b(?:find|look|search|forage|fill|gather|fetch|buy)\b", re.IGNORECASE)


_ROUGH = re.compile(r"\b(?:sleep|camp|bed down|kip|spend the night|pass the night)\b.*\b(?:rough|in the open|under the stars|on the "
                    r"(?:floor|ground|street))\b", re.IGNORECASE)
_SLEEPS = re.compile(r"\b(?:sleep|bed down|turn in|(?:for|through) the night|(?:un)?till? (?:morning|dawn|daybreak|sunrise))\b", re.IGNORECASE)


def slept_rough(readings: list[IntentCandidate], text: str) -> list[IntentCandidate]:
    """"We sleep rough here until eight", read as a night in a bed, was told which beds are let here, and that one can
    also sleep rough. And "I lie down and sleep until morning", read as a rest of no kind, was an hour's rest and not a
    word of why."""
    first = readings[0] if readings else None
    if first is None or first.family != "rest" or first.asks or first.slots.rest == "camp":
        return readings
    how = "camp" if _ROUGH.search(text) else "sleep" if first.slots.rest is None and _SLEEPS.search(text) else None
    if how is None:
        return readings
    return [replace(first, slots=first.slots.model_copy(update={"rest": how})), *readings[1:]]


_GOES_TO_BED = re.compile(r"\b(?:sleep|go(?:es)? to bed|bed down|turn in|lie down|settle (?:in|down))\b", re.IGNORECASE)
_PAYS = re.compile(r"\b(?:buy|pay|rent|hire|another|second|extra)\b", re.IGNORECASE)


def sleeps_where_paid(simulation: Mapping[str, Any], readings: list[IntentCandidate], text: str, *,
                      sure: float) -> list[IntentCandidate]:
    """"I go to bed on the straw pallet and sleep until seven", with that pallet paid for an hour before, bought it
    again and slept in neither: with a bed held here, lying down in one is no purchase."""
    here = hero_location(simulation)
    beds = {_s(_d(offer).get("offer_id")) for offers in _d(_d(_sections.world_model_of(simulation)).get("offers")).values()
            for offer in _l(offers) if _d(offer).get("service_kind") == "lodging"}
    if not any(row.family == "buy" and row.target_id in beds for row in readings) or not _GOES_TO_BED.search(text) \
            or _PAYS.search(text) or not room_paid_for(simulation, here):
        return readings
    said = next((row.slots for row in readings if row.family == "rest"), ReadingSlots())
    return [IntentCandidate(family="rest", confidence=max(sure, *(row.confidence for row in readings)), reason="model_reading",
                            slots=said.model_copy(update={"rest": "sleep"}))]


def on_the_way(readings: list[IntentCandidate], text: str, *, sure: float) -> list[IntentCandidate]:
    """"We drink some water and set off for The Undertone" is no choice of the two: the walk eats and drinks from the
    pack on the way as it is needed, so it is the walk that is taken."""
    kept = [row for row in readings if row.confidence >= sure]
    if {row.family for row in kept} != {"move", "provision"} or any(row.asks for row in kept) \
            or not _EATS_OR_DRINKS.search(text) or _LOOKS_FOR.search(text):
        return readings
    return [row for row in readings if row.family != "provision"]


_HOW_THEY_ARE = re.compile(r"^\W*how(?:'s|\u2019s| is| are| bad(?:ly)?)\b.*\b(?:health|wounds?|hurt|injur\w+|ribs?|holding up|doing|ill|sick|"
                           r"feeling|fever)\b|\b(?:check|look) (?:on|over|at) .*\b(?:health|wounds?|injur\w+|condition)\b", re.IGNORECASE)


def companion_health(simulation: Mapping[str, Any], scene: SceneView, readings: list[IntentCandidate], text: str, *,
                     sure: float) -> IntentCandidate | None:
    """How a companion is, asked of no one ("How is Rhee's health?"): the look at them it was read as told a black vest
    and a bruised cast, and not one of the hurts the hero knows of; read as the hero's standing, with no trust in it,
    ten minutes went by in which nothing happened."""
    first = readings[0] if readings else None
    ours = {row.get("npc_id") for row in active_members(simulation)}
    if first is None or first.family not in {"look", "check", "status"} or not _HOW_THEY_ARE.search(text):
        return None
    if first.target_id not in ours and not any(entity.entity_id in ours and _said(entity, text) for entity in scene.entities):
        return None
    return IntentCandidate(family="status", confidence=sure, reason="model_reading", asks=True,
                           slots=ReadingSlots(status=("health",)))


ASKING = frozenset({"talk", "status", "look"})  # what a line that asks or supposes may still do


def standing(readings: list[IntentCandidate], here: Collection[str], *, line_asks: bool) -> list[IntentCandidate]:
    """What is left of the readings once a line that only asks has done no deed. Asking somebody to be let in on what
    they are up to, or about it, is done by asking (and is no talk besides), not by wondering about it; a board is read
    by asking for it ("what's on the board?")."""
    asking = bool(readings) and not readings[0].wonders and is_asking(readings[0].target_id or "")

    def stands(reading: IntentCandidate) -> bool:
        target = reading.target_id or ""
        if asking and (reading.family == "talk" or is_asking(target)):
            return reading.family != "talk" and not reading.wonders
        return not (reading.asks or line_asks) or target.startswith("broker:board:") or reading.family in ASKING and (
            reading.family == "status" or not target or target in here)

    return [reading for reading in readings if stands(reading)]


def said_to_them(readings: list[IntentCandidate], scene: SceneView, text: str, *, sure: float) -> list[IntentCandidate]:
    """The readings of a line that names somebody here, whom it is said to. "Juno, who are you?" was read as a wish put
    to the storyteller, and told where such wishes go: a question that calls somebody by name is theirs. "Talk to Juno",
    read as just that but unsure, was a line the game couldn't make out: the one reading there is, of talking to
    somebody the line itself names, is what it means."""
    first = readings[0] if readings else None
    if first is None:
        return readings
    if first.family == "status" and "storyteller" in first.slots.status and text.rstrip(" \"\u201d").endswith("?") and (
            hearer := called_here(scene, text)):
        return [IntentCandidate(family="talk", target_id=hearer, target_kind="person", asks=True,
                                confidence=max(sure, first.confidence), reason="model_reading")]
    if first.family == "talk" and len(readings) == 1 and first.confidence < sure:
        said = f" {words_of(text)} "
        spoken = scene.entity(first.target_id or "")
        if spoken is not None and spoken.here and any(
                (name := words_of(row)) and f" {name} " in said for row in spoken_names(spoken)):
            return [replace(first, confidence=sure)]
    return readings


__all__ = ["asked_of_no_one", "care_asked", "companion_health", "fee_asked", "named_care", "no_such_place",
           "on_the_way", "own_care", "remedy_held", "said_to_them", "slept_rough", "standing", "which_care"]
