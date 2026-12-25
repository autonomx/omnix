"""Step 2 (evolution roadmap EV-9; RQ-3.2): the intent call reads every typed line.

One structured call returns ranked readings, each a family the pipeline runs and
what in the scene it is aimed at, with the typed slots the rules need (how many, how long, how to rest, the topics a
line asks a person about, the quest step it answers, and the rest of ``rules/intent/reading.ReadingSlots``); or, when
the line is unclear, the one question to ask. The planner keeps only what it can carry out: a family it runs, a target
that is really here of a kind that family takes, and each slot checked against the scene and the rules (an unknown
slot is dropped, never guessed). The best reading is planned; when two stay close, the turn asks which was meant; when
none is left, the line is asked about and no time passes (``unplayed.not_read``); an attempt no rule covers is a reading of its
own (``attempt``), and a second act in the line is marked beside them (``second_act.py``). With no model, or none in time,
there is no reading, and only the cards the game offers run (RQ-8.8).

Code looks at the player's words too, but only beside the model's reading: it mends one that misses what the line
plainly says. Each such correction has a name (``intent_corrections.py``), and a line says which of them changed it.
"""
from __future__ import annotations

import json
import logging
import re
import textwrap
from dataclasses import dataclass, field, replace
from typing import Any, Mapping

from pydantic import ValidationError

from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.left_behind import turns_told
from app.apps.rpg.narration.world_data import world_prompt
from app.apps.rpg.rules.ability_use import named_by_itself
from app.apps.rpg.rules.dialogue.plan import BUYS, SERVICE, WORTH
from app.apps.rpg.rules.intent.reading import STATUS_TOPICS, IntentCandidate, ReadingSlots, SceneView
from app.apps.rpg.rules.ride_acts import asks_who_mends
from app.apps.rpg.session.turn.naming import (
    away_named as _away_named, bought_by_name, called as _called, given_to_away,
    named_here as _named_here, named_in as _named_in,
    place_named as _place_named, put_to_away as _put_to_away, put_to_here, words_of as _words,
)
from app.apps.rpg.session.turn.intent_asked import (
    asked_of_no_one, care_asked, companion_health, fee_asked, named_care, no_such_place, on_the_way, own_care,
    remedy_held, said_to_them, slept_rough, standing)
from app.apps.rpg.session.turn.intent_corrections import Corrections, named as with_names
from app.apps.rpg.session.turn.intent_deals import as_named, of_seller, swap, wanted_unsold
from app.apps.rpg.session.turn.intent_help import help_asked
from app.apps.rpg.session.turn.intent_lists import all_at_once, by_price, fed_first, weapon_first
from app.apps.rpg.session.turn.intent_prompt import (
    CHECK_KINDS, FAMILIES, TRUSTED, _CHECK_SAID, _HOLDS, _ORDERS_MEAN, _PLANS_PROMPT, _PROMPT, _SAID_TO,
)
from app.apps.rpg.session.turn.intent_quests import quest_managed, reported, with_matters
from app.apps.rpg.session.turn.intent_scene import (
    PLACES_KEPT as PLACES_KEPT, SCENE_MOST as SCENE_MOST, _LEFT_OUT as _LEFT_OUT, _MY_HOME as _MY_HOME,
    _all_growth, _choice_named, _choices_said as _choices_said, _each_named, _foes, _hero_rows, _in_prompt as
    _in_prompt, _level_choices, _scene_rows, _town_meant, _towns_named, choice_names,
)

logger = logging.getLogger(__name__)
INTENT_TIMEOUT_SECONDS = 10.0
CLOSE = 0.15  # two readings within this of each other: ask which was meant

# Close kin spoken to by the tie: as a line opens ("Mother, ..."), or as whom it is said to ("I ask my mother ...").
_KIN = r"(?:mother|mum|mom|mama|ma|father|dad|papa|pa|sister|brother|son|daughter|husband|wife)\b"
_KIN_CALLED = re.compile(rf"^\W*(?:my dear |dear )?{_KIN}\s*[,!:.]|\b(?:ask|tell|beg|greet|thank|call|to|with) my {_KIN}(?!'s|\u2019s)",
                         re.I)
_ASKS_WHERE = re.compile(r"^\W*(?:(?:and|so|but)\s+)?where(?:'s|\u2019s|\s+(?:is|are|can|could|do|does|did|would|might|has|will))\b", re.I)
# "Where can I sleep here for the night?" asks for a thing to do, never where a person is; to find or meet one does.
_WHERE_TO_DO = re.compile(r"\bwhere\s+(?:can|could|do|does|might|would|should)\s+(?:i|we|one|you|a \w+)\s+(?!(?:find|meet|see|reach|catch|talk|speak)\b)", re.I)
_ASKS_THE_WAY = re.compile(r"\bhow (?:far|long) (?:is|away|to|will|would|does|do)\b|\bhow (?:do|can|would) (?:i|we) (?:get|go) (?:back )?to\b"
                           r"|\b(?:which|what(?:'s|\u2019s| is)(?: the)?) way (?:is|to)\b", re.I)
_SEEKS_A_BED = re.compile(r"\bwhere\s+(?:can|could|might|do|should)\s+(?:i|we)\s+(?:\w+\s+){0,2}?(?:sleep|bed down|(?:spend|stay|stop) (?:for )?the night|(?:get|rent|have) a (?:bed|bunk|cot))\b"
                          r"|\b(?:look|search|hunt)(?:ing)? (?:around |here )?for (?:a|some) (?:bed|bunk|cot|lodgings?|place to (?:sleep|stay))\b", re.I)
_SETS_OUT = re.compile(r"\b(?:go|head|walk|travel|ride|drive|run|return|set (?:out|off)|make my way|take me)\b", re.I)
_LISTENS = re.compile(r"\b(?:listen(?:ing)?|overhear|eavesdrop(?:ping)?)\b", re.I)
_EATS = re.compile(r"^\W*i\s+(?:sit down (?:and|to)\s+)?(?:eat|have (?:a |some |my )?(?:\w+ )?(?:meal|food|bite|breakfast|lunch|dinner|supper))\b"
                   r"(?!.*\b(?:hunt|forage|search|look|find|gather|catch|fish)\b)", re.I | re.S)
_REFILLS = re.compile(r"\b(?:refill|top up)\w*\b|\bfill(?: up)? (?:my|our|the) (?:waterskin|canteen|flask|bottle|skin)s?\b", re.I)
_DRINKS_HERE = re.compile(r"^\W*i\s+(?:drink|have|take)\b[^.!?]*\b(?:my fill|water)\b[^.!?]*\bhere\b|^\W*i\s+drink\s+my\s+fill\W*$", re.I)
_DRINKS = re.compile(r"^\W*i\s+(?:drink|have|take)\s+(?:some |a |my )?(?:sip |drink |swig |gulp )?(?:of )?(?:the )?water\b"
                     r"(?!.*\b(?:here|search|look|find|from)\b)", re.I | re.S)
_FREE_WATER = re.compile(r"\bdrink\b.*\b(?:taps?|fountains?|wells?|streams?|springs?|rivers?|brooks?|pumps?)\b", re.I)
_PAYS_THEM = re.compile(r"^\W*(?:(?:fine|ok(?:ay)?|all right|alright|very well|here)\W+)?(?:i|we)(?:['\u2019]ll| will)?\s+(?:pay|hand over|hand them|give them)\b[^?]*$", re.I)
_OWED = re.compile(r"\b(?:ow(?:e|ed|ing)|debts?|loans?|borrowed|pay back|wages?)\b", re.I)
_RAISES = re.compile(r"(?:i(?:'d like to| want to|'ll| will)?\s+)?(?:raise|increase|improve|boost|put|spend|learn)\b", re.IGNORECASE)
_DEALS = frozenset({"buy", "sell", "broker", "game"})  # what costs or commits: asked about when the reading is unsure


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
    then: IntentCandidate | None = None  # a second act the line has, which this turn doesn't do (second_act.py)
    then_said: str = ""  # and its words
    corrections: tuple[str, ...] = field(default=(), compare=False)  # what made it other than the model read it (intent_corrections.py)


def _broken(raw: str) -> bool:
    """Whether the model's answer is no JSON object at all: cut short, or something else than was asked for. An empty
    one is an answer: nothing in the line was understood."""
    match = re.search(r"\{.*\}", _s(raw), flags=re.DOTALL)
    try:
        return match is None or not isinstance(json.loads(match.group(0)), dict)
    except json.JSONDecodeError:
        return True


def _parse(raw: str) -> tuple[list[dict[str, Any]], str, str]:
    match = re.search(r"\{.*\}", _s(raw), flags=re.DOTALL)
    try:
        payload = json.loads(match.group(0)) if match else {}
    except json.JSONDecodeError:
        return [], "", ""
    payload = _d(payload)
    about = _s(payload.get("question_about"))
    return ([_d(row) for row in _l(payload.get("readings"))][:3], textwrap.shorten(_s(payload.get("question")), 200, placeholder="…"),
            about if about in FAMILIES else "")


def _slots(raw: Mapping[str, Any], *, target: str, scene: SceneView, choices: list[str] | None,
           family: str = "", places: Mapping[str, str] | None = None) -> ReadingSlots:
    """The slots a reading names that the scene and the rules can take; each other one is dropped. ``places``: what the
    words of the line may name to hold (fight-tactics.md, 8); a square, and the way a barrier runs from it, is a card's
    or a click's alone, and dropped from what a model read."""
    from app.apps.rpg.rules.party.orders import ORDERS, POWER
    from app.apps.rpg.session.turn.companion_orders import ELSEWHERE

    kept: dict[str, Any] = {}
    # One value written plain ("status": "skills") is that one: dropped, "what could I learn?" was told the pack.
    raw = {**raw, **{key: [raw[key]] for key in ("status", "topics") if isinstance(raw.get(key), str) and raw[key]}}
    raw = {**raw, **({"status": [topic for topic in _l(raw.get("status")) if topic in STATUS_TOPICS]}
                     if "status" in raw else {})}
    for key, value in raw.items():
        try:
            ReadingSlots(**{key: value})
        except (ValidationError, TypeError):
            continue
        kept[key] = value
    if "with_thing" in kept:
        kept["with"] = kept.pop("with_thing")  # its own name for it, in a slot written down (``ReadingSlots``)
    if kept.get("with") and getattr(scene.entity(kept["with"]), "kind", "") != "item":
        kept.pop("with")
    if kept.get("order") and kept["order"] not in ORDERS and not kept["order"].startswith(POWER):
        kept.pop("order")
    if places is not None:
        for theirs in ("square", "turned"):
            kept.pop(theirs, None)
        if kept.get("place") and kept["place"] not in places:
            kept["place"] = ELSEWHERE
    if not places or kept.get("order") != "stay":
        kept.pop("place", None)
    if kept.get("status"):
        kept["status"] = tuple(topic for topic in kept["status"] if topic in STATUS_TOPICS)
    if kept.get("choice") and choices is not None and kept["choice"] not in choices:
        kept.pop("choice")  # the growth rule refuses what it does not offer
    person = next((entity for entity in scene.entities if entity.entity_id == target and entity.kind == "person"), None)
    asked_of = scene.entity(scene.focus_id) if person is None and scene.focus_id else person
    if kept.get("topics"):
        # Of what the person may be asked (never a secret), or anything the world names that anyone may know of.
        theirs = {topic for topic, _ in (asked_of.topics if asked_of else ())}
        known = {entity.entity_id for entity in scene.entities if entity.kind in {"place", "group", "person", "item", "offer"}
                 or entity.entity_id.startswith("broker:join:")}  # asked to vouch with a broker here
        if family == "check":  # which quest a try is for, where more than one asks for it here (quests.md)
            known |= {entity.entity_id for entity in scene.entities if entity.kind == "quest" and entity.checks}
        kept["topics"] = tuple(topic for topic in dict.fromkeys(kept["topics"]) if topic in theirs | known)
    if kept.get("step") and kept["step"] not in {address for address, _ in (asked_of.steps if asked_of else ())}:
        kept.pop("step")
    foe = scene.entity(target) if target else None
    if kept.get("weakness") and kept["weakness"] not in {tag for tag, _ in (foe.weaknesses if foe else ())}:
        kept.pop("weakness")  # one the target has, by the scene
    return ReadingSlots(**{key: value for key, value in kept.items() if value not in (None, "", ())})


def _with_ids(row: dict[str, Any], scene: SceneView, text: str) -> dict[str, Any]:
    """A reading whose target is a word for something in the scene in place of its id ("warden"), or that put whoever
    an ability was turned on where the ability belongs: read by the one thing it can mean, else left as it is. A
    question put to someone here by name is asked of them, never a look round, and what is said, offered or ordered
    by that name is for them, never for another who shares it or whoever was spoken with last."""
    called, family = _called(scene, text), _s(row.get("family"))
    if called and family == "look" and text.rstrip().endswith("?"):
        return {**row, "family": "talk", "target_id": called}
    if called and family in _SAID_TO and _s(row.get("target_id")) != called:
        # The doubt was whose name it is, which the line says.
        sure = row.get("confidence")
        return {**row, "target_id": called,
                "confidence": max(TRUSTED, sure) if isinstance(sure, (int, float)) else TRUSTED}
    kinds = {entity.entity_id: entity.kind for entity in scene.entities}

    def words(said: str) -> list[str]:
        return re.findall(r"[^\W_]+", said.casefold())

    def meant(said: str) -> str:
        wanted = set(words(said))
        if not said or said in kinds or not wanted:
            return said
        for among in ([entity for entity in scene.entities if entity.here], scene.entities):
            found = {entity.entity_id for entity in among if any(wanted <= set(words(name)) for name in entity.names)}
            if found:
                return found.pop() if len(found) == 1 else said
        return said

    target, second = meant(_s(row.get("target_id"))), meant(_s(row.get("second_target_id")))
    if _s(row.get("family")) == "ability":
        said = f" {' '.join(words(text))} "
        named = {entity.entity_id for entity in scene.entities if entity.kind == "ability"
                 and any(name and f" {' '.join(words(name))} " in said for name in entity.names)}
        if len(named) == 1 and kinds.get(target) != "ability":
            target, second = named.pop(), second or target
            if isinstance(sure := row.get("confidence"), (int, float)) and sure < TRUSTED:
                # The line says the ability by its name: what it is used on may be unsure, what is used is not. ("I
                # use Short Circuit on the collector", read at the hero's mother with no confidence, cost the blow.)
                row = {**row, "confidence": TRUSTED}
    said = _words(text)
    if (_s(row.get("family")) == "buy" and second and re.search(r"\b(?:eat|drink|have|share)\b", said)
            and re.search(r"\bwith (?:my |our )?\w+", said) and " for " not in f" {said} "):
        # Eaten in someone's company ("I eat a hearty meal with Tamsin"): the hero's own, never one bought for them.
        second = "" if kinds.get(second) == "person" and not re.search(r"\b(?:from|buy)\b", said) else second
    if (_s(row.get("family")) == "own" and _s(_d(row.get("slots")).get("holding")) == "rent_room"
            and kinds.get(target) == "offer" and not re.search(r"\b(?:week|weeks|weekly|month|months|monthly)\b", said)):
        # "I rent the attic bunk from Gil" is a bed someone here sells by the night, never a room taken for a week.
        row = {**row, "family": "buy", "slots": {key: value for key, value in _d(row.get("slots")).items() if key != "holding"}}
    return {**row, "target_id": target, "second_target_id": second}


# A reading named by the slot that says what it is ("family": "kin"), and the family that slot belongs to.
_FAMILY_OF_SLOT = {"kin": "party", "romance": "party", "ultimatum": "party", "finance": "lend", "holding": "own", "play": "game"}


def _whole(row: dict[str, Any]) -> dict[str, Any]:
    """A reading that names its slot for its family, or gives a child's name and not that it is named, made whole:
    "I name our child Marrow" read as ``kin`` with the name was refused, and the child stayed without one."""
    beside = {key: value for key, value in row.items() if key in ReadingSlots.model_fields}
    if beside:  # "slots": {}, "fight_move": "keep_striking": a slot named beside the slots and not in them
        row = {**{key: value for key, value in row.items() if key not in beside}, "slots": {**beside, **_d(row.get("slots"))}}
    slots, family = _d(row.get("slots")), _s(row.get("family"))
    if family not in FAMILIES and family in _FAMILY_OF_SLOT:
        row = {**row, "family": _FAMILY_OF_SLOT[family]}
    if _s(slots.get("kin_name")).strip() and not slots.get("kin"):
        row = {**row, "slots": {**slots, "kin": "name"}}
    return row


def valid_readings(rows: list[dict[str, Any]], scene: SceneView, *, choices: list[str] | None = None,
                   places: Mapping[str, str] | None = None, fighters: frozenset[str] = frozenset()) -> list[IntentCandidate]:
    """The readings the planner can carry out, best first: a family it runs, aimed at a thing really in the scene of a
    kind that family takes, with the slots the rules can take. ``places``: given for a model's reading, what an order
    to hold may name; a card has none. ``fighters``: given for a card, those standing in the fight by their own ids,
    for the scene has a foe by its kind alone, and the grid says which of two (fight-tactics.md, 15)."""
    from app.apps.rpg.session.turn.crafts import aimed as craft_aimed

    kinds = {entity.entity_id: entity.kind for entity in scene.entities}
    here = {entity.entity_id for entity in scene.entities if entity.here}
    kept: list[IntentCandidate] = []
    for row in map(_whole, rows):
        family, target = _s(row.get("family")), _s(row.get("target_id"))
        if family not in FAMILIES and _s(_d(row.get("slots")).get("fight_move")):
            family = "attack"  # a way to spend the turn, named by its slot ("fight_move") and not its family
        if family not in FAMILIES and kinds.get(target) == "offer":
            family = "buy"  # what is on offer, taken by another word ("hire", "rent"): bought as it is offered
        if family not in FAMILIES and family in CHECK_KINDS:
            family, row = "check", {**row, "check": family}  # a try named as if it were a family ("search")
        if family not in FAMILIES:
            continue
        if family == "sell" and not target and row.get("asks") is True:
            # "What can I sell you?" names nothing to sell: the buyer is asked what they buy.
            family, target = "talk", _s(row.get("second_target_id")) or scene.focus_id or ""
            row = {**row, "second_target_id": "", "slots": {"topics": [BUYS]}}
        aimed = target
        if family == "grow" and target in (choices or []):
            target = ""  # a growth choice is no thing of the scene
        kind = kinds.get(target, "") if target else ""
        if family == "quest" and kind == "person" and kinds.get(
                quest := _s(_d(row.get("slots")).get("step")).partition("|")[0]) == "quest":
            # "I take on the job of carrying the load", aimed at who gives it and the job named by its step, was dropped
            # and played as an attempt that came to nothing.
            target, kind = quest, "quest"
            row = {**row, "slots": {key: value for key, value in _d(row.get("slots")).items() if key != "step"}}
        if family == "provision" and kind == "offer" and _d(row.get("slots")).get("quantity"):
            family = "buy"  # so many of a thing on sale ("two hot meals"): bought, never foraged or filled
        if target and FAMILIES[family][1] == {""}:  # a family aimed at nothing ("how do I stand on this quest?"): its
            target, kind = "", ""  # target is dropped, not the reading
        if family == "explore" and kind == "place" and target == scene.place_id:
            target, kind = "", ""  # "I search the place", where the hero stands: the area searched, aimed at nothing
        if family == "explore" and kind == "spot":
            # "I search crane four's control box" was read as the area searched, aimed at the box: neither was done.
            family, row = "check", {**row, "check": _s(row.get("check")) or "search"}
        if family == "move" and kind == "person" and target in here and _s(row.get("check")) != "sneak":
            # "I walk over to Dell Lomax", who is here, was no way to go and came to nothing: going up to someone
            # is speaking to them.
            family, row = "talk", {**row, "slots": {}}
        if family == "craft" and (not target or target in kinds):  # each act has targets of its own; without one, it asks
            target, kind = craft_aimed(_d(row.get("slots")).get("craft"), target, kind)
        if family == "game" and kind != "person":  # "I play dice", aimed at the dice on sale: with whoever is talked with
            target, kind = "", ""
        own_home = family == "party" and not target and _s(_d(row.get("slots")).get("kin")) == "home"
        # The passage the hero holds is gone on with, rejoined or given up aimed at nothing (travel-modes.md, 10; the
        # planner carries it): until the owed intent gate of 2026-12-17 every such typed line was dropped here.
        held_trip = family == "move" and not target and _s(_d(row.get("slots")).get("trip")) in {"go_on", "rejoin",
                                                                                                 "give_up"}
        loading = family == "attack" and _s(_d(row.get("slots")).get("fight_move")) == "reload"
        # A crowd, a congregation or a crew talked round is whoever of it is here to hear: no one person's check.
        check = _s(row.get("check")).strip().casefold().replace(" ", "_") if family == "check" else ""
        check = _CHECK_SAID.get(check, check)
        crowd = kind == "group" and check in {"persuade", "intimidate", "deceive"}
        if family == "check" and kind == "group" and not crowd and check != "recall_lore":
            continue  # a faction is no one to climb or search; what is told of it can be recalled
        if family == "check" and kind == "quest":  # a try aimed at the quest it is for: aimed at nothing, for that quest
            slots = _d(row.get("slots"))
            topics = [_s(topic) for topic in slots.get("topics") or [] if _s(topic)]
            row = {**row, "slots": {**slots, "topics": list(dict.fromkeys([*topics, target]))}}
            target, kind = "", ""
        if loading or crowd:
            target, kind = "", ""
        if (target and target not in kinds or kind not in FAMILIES[family][1]) and not (own_home or held_trip):
            continue  # (a home of the hero's own is the one party reading aimed at no one: family.md, 7)
        reason = "model_reading"
        if family == "check":
            if check not in CHECK_KINDS:
                continue
            reason = f"check:{check}"
        elif family == "move" and _s(row.get("check")) == "sneak":  # going in unseen (crime-and-law.md, 6)
            reason = "check:sneak"
        second = _s(row.get("second_target_id"))
        allowed = ({"person", "creature"} if family in {"ability", "order", "use_item"} else
                   {"item"} if family == "build" else {"person"})  # what is given to a building work is a thing
        # What an ability opens (powers.md, 6), the hero's or a companion's, is a door a road away, or a strongbox: the
        # rule says whether it is in reach.
        opened = (family in {"ability", "order"}) and kinds.get(second) in {"place", "strongbox", "ward"}
        # What a working is for (powers.md, 10): one that seeks, someone or something that need not be here (the rule
        # says whether the hero knows of them); one that mends, a ride of the hero's own.
        working = getattr(scene.entity(target), "working", "") if family == "ability" else ""
        worked = (working == "seek" and kinds.get(second) in {"person", "item"}
                  or working == "mend" and kinds.get(second) == "item" and second in here)
        # A second material put into a piece is heard, so that the rule can say that one goes in (professions.md, 5.3).
        worked = worked or family == "craft" and kind != "person" and kinds.get(second) == "item"
        # A pattern asked of somebody who isn't here is asked of nobody else: the rule says so (the same, 4.1).
        worked = worked or family == "craft" and kinds.get(second) == "person" and _d(row.get("slots")).get("craft") == "pattern"
        worked = worked or second in fighters and family in {"ability", "order", "use_item"}
        if second and not opened and not worked and (kinds.get(second) not in allowed or second not in here):
            second = ""  # a receiver, seller or buyer is someone here; an ability's or an order's, the foe it names
        try:
            confidence = max(0.0, min(1.0, float(row.get("confidence") or 0)))
        except (TypeError, ValueError):
            confidence = 0.0
        asked_for = _d(row.get("slots"))
        if family == "grow" and aimed and aimed in (choices or []) and not asked_for.get("choice"):
            asked_for = {**asked_for, "choice": aimed}  # the choice named as the target ("skill:netcraft")
        slots = _slots(asked_for, target=target, scene=scene,
                       choices=list(choices) if choices is not None else None, family=family, places=places)
        if slots.claim and family == "talk" and kind == "person" and row.get("asks") is not True:
            family, reason = "check", "check:deceive"  # a claim is tested (stealth-and-intrigue.md, 6)
        elif slots.claim and reason != "check:deceive":
            slots = slots.model_copy(update={"claim": "", "claim_name": ""})
        wonders = family == "undertaking" and row.get("wonders") is True
        kept.append(IntentCandidate(family=family, target_id=target or None, target_kind=kind or None,  # type: ignore[arg-type]
                                    confidence=confidence, reason=reason, second_target_id=second or None,
                                    slots=slots, asks=row.get("asks") is True or wonders, wonders=wonders))
    return _one_round(sorted(kept, key=lambda reading: -reading.confidence))


def _one_round(readings: list[IntentCandidate]) -> list[IntentCandidate]:
    """One thing on sale read as bought for each of several people here ("two hot meals, for Ines and Dace") is one
    purchase, of so many: the first of them, by the count, with who they all are (``topics``)."""
    first = readings[0] if readings else None
    if first is None or first.family != "buy" or first.target_kind != "offer" or not first.second_target_id:
        return readings
    same = [row for row in readings if row.family == "buy" and row.target_id == first.target_id and row.second_target_id]
    people = tuple(dict.fromkeys(row.second_target_id for row in same))
    if len(people) < 2:
        return readings
    count = max(len(people), *(row.slots.quantity or 1 for row in same))
    return [replace(first, slots=first.slots.model_copy(update={"quantity": count, "topics": people})),
            *(row for row in readings if row not in same)]


def _kin_spoken_to(simulation: Mapping[str, Any], readings: list[IntentCandidate], text: str) -> str:
    """The hero's close kin a line is said to by their tie ("Mother, ...", "I ask my mother ..."): the one its best
    reading, talk, is aimed at or is about; "" when the line speaks to nobody so."""
    from app.apps.rpg.rules.family.kin import kin_of

    first = readings[0] if readings else None
    if first is None or first.family != "talk" or not _KIN_CALLED.search(text):
        return ""
    kin = kin_of(simulation, "hero")
    return next((who for who in (first.target_id or "", *first.slots.topics) if _d(kin.get(who)).get("close")), "")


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


_UNLEARNS = re.compile(r"\b(?:respec|retrain|re-?learn|unlearn|(?:take|pull) (?:\w+ ){0,3}apart|start (?:over|again|afresh)|(?:take|get|give) (?:\w+ ){0,5}back)\b", re.I)
_AGREES = re.compile(r"\b(?:do it|go ahead|i(?:'|\u2019)?(?:ll| will) pay|i pay|i agree|agreed|yes|deal|let(?:'|\u2019)?s do it)\b", re.I)
_LEARNS = re.compile(r"\b(?:i|we)(?:'|\u2019)?(?:ll| will)? (?:pay|learn)\b|\bteach me\b", re.I)
def _toll_asked(simulation: Mapping[str, Any]) -> bool:
    """Whether those who bar the way now ask coin to let the hero pass."""
    combat = _d(_sections.combat_state_of(simulation))
    return bool(combat.get("active")) and int(combat.get("toll") or 0) > 0


def _wholly_spoken(text: str) -> bool:
    """Whether the line is only words said aloud: one pair of quotation marks around all of it."""
    line = text.strip()
    return len(line) > 2 and line[0] in "\"\u201c" and line[-1] in "\"\u201d" and not re.search("[\"\u201c\u201d]", line[1:-1])


def _just_asked(document: Mapping[str, Any]) -> dict[str, str]:
    """The question the game ended the last turn with, and the line it was about: "Which power do you want to learn:
    Ghosthand or Talk to the Moth?" was answered with "Talk to the Moth", which was read as a line of its own."""
    last = _d((turns_told(_d(_sections.runtime_state_of(document))) or [{}])[-1])
    question = _s(last.get("narration"))
    if last.get("action_type") != "clarification" or not question.endswith("?"):
        return {}
    return {"the_line_before": _s(last.get("player_input"))[:300], "question": question[:300]}


@model_call("intent")
def read_with_model(document: Mapping[str, Any], scene: SceneView, text: str) -> ModelReading:
    """The intent call's reading of ``text`` in ``scene``, with the second act the line has, if it marked one; no
    reading without a model, or past its time."""
    from app.apps.rpg.session.turn.companion_orders import places_to_hold
    from app.apps.rpg.session.turn.second_act import with_second

    answers: list[str] = []
    fix = Corrections()
    first = _read(document, scene, text, answers, fix)
    decided = with_second(first, "".join(answers), scene, text, places_to_hold(document), _d(_sections.simulation_state_of(document)))
    fix((decided.reading, decided.between), "second_act", was=(first.reading, first.between))
    return with_names(decided, fix, document, scene, "".join(answers))


def _read(document: Mapping[str, Any], scene: SceneView, text: str, answers: list[str], fix: Corrections) -> ModelReading:
    """The reading decided on; the model's answer itself is left in ``answers``, and the name of each correction made
    to it in ``fix``: a correction added here is named there."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.rules.party.members import active_members
    from app.apps.rpg.rules.party.orders import ORDERS
    from app.apps.rpg.rules.wayside import strangers_here, under_way
    from app.apps.rpg.session.turn.companion_orders import places_to_hold

    gateway = build_app_llm_gateway()
    if gateway is None:
        return ModelReading(unavailable=True)
    simulation = _d(_sections.simulation_state_of(document))
    choices = _level_choices(simulation, document)
    held, places = _hero_rows(simulation), places_to_hold(document)
    template = _PROMPT
    if any(entity.kind == "undertaking" for entity in scene.entities):
        from app.apps.rpg.rules.undertakings.card import in_hand

        template = _PLANS_PROMPT
        held.update({"plans": plans} if (plans := in_hand(simulation)) else {})
    foes = _foes(simulation)
    context = {"FAMILIES": {family: meaning for family, (meaning, _) in FAMILIES.items()},
               "SCENE": _scene_rows(scene, text, fighting=bool(foes)),
               "STATUS_TOPICS": list(STATUS_TOPICS), "ORDERS": {**ORDERS, **_ORDERS_MEAN, **(_HOLDS if places else {})},
               **({"PLACES": places} if places else {}),
               **({"LEVEL_CHOICES": choices} if choices else {}),
               **({"CHOICE_NAMES": called} if (called := choice_names(document, choices)) else {}), **({"HERO": held} if held else {}),
               **({"fighting": foes} if foes else {}),
               **({"UNDER_WAY": " ".join(met)} if (met := under_way(simulation)) else {}),
               **({"talking_with": scene.focus_id} if scene.focus_id else {}),
               **({"JUST_ASKED": before} if (before := _just_asked(document)) else {}),
               "location": _s(_d(_sections.player_state_of(simulation)).get("location_id"))}
    prompt = world_prompt(template, context, names={"v0": "player_input"}, v0=text[:500])
    options = {"temperature": 0.0, "max_tokens": 500, "chat_template_kwargs": {"enable_thinking": False}}
    raw: Any = None
    for again in (True, False):
        try:
            raw = gateway.generate(prompt, timeout_s=INTENT_TIMEOUT_SECONDS, provider_options=options)
            break
        except Exception as error:
            logger.warning("rpg_turn_intent_failed", exc_info=True)
            # One slow call isn't a storyteller gone: asked once more ("I pay them the 6 credits" came to nothing).
            if not again or "timeout" not in type(error).__name__.lower():
                return ModelReading(unavailable=True)
    answers.append(_s(raw))
    rows, question, about = _parse(_s(raw))
    used = {entity.entity_id for entity in scene.entities if entity.kind == "ability"
            and any(_words(name) == _words(text).removeprefix("i ") for name in entity.names)}
    if len(used) == 1 and rows and _s(rows[0].get("family")) == "talk":
        # "I talk to the Moth", an ability of the hero's own, was said to the archivist standing by.
        rows = fix([{"family": "ability", "target_id": used.pop(), "confidence": TRUSTED + CLOSE}], "ability_not_talk", was=rows)
    if rows and _s(rows[0].get("family")) == "ability" and (own := named_by_itself(document, text)):  # a perk: no act
        return fix(ModelReading(reading=IntentCandidate(family="ability", target_id=own, target_kind="ability",
                                                        confidence=TRUSTED + CLOSE, reason="model_reading")), "perk_by_name")
    readings = valid_readings(fix([_with_ids(row, scene, text) if _s(row.get("target_id")) not in (choices or []) else row
                                   for row in rows], "words_to_ids", was=rows), scene, choices=choices, places=places)
    if managed := quest_managed(simulation, text):
        return fix(ModelReading(reading=managed), "quest_managed")
    readings = fix(own_care(scene, readings, text), "own_care", was=readings)
    readings = fix(beside_already(readings, simulation), "beside_already", was=readings)
    readings = fix([with_matters(row, scene.entity(row.target_id or ""), text) for row in readings], "their_matters", was=readings)
    readings = fix([reported(row, scene, simulation) for row in readings], "job_reported", was=readings)
    if not readings and _RAISES.match(text.strip()) and _choice_named(document, choices, text):
        # "I raise my constitution" was read, unsure, as an ability of no name, and ten minutes went on nothing.
        readings = fix([IntentCandidate(family="grow", confidence=TRUSTED, reason="model_reading")], "growth_raised")
    if not readings and _PAYS_THEM.match(text) and not _named_here(scene, text) and _toll_asked(simulation):
        # "I pay their 6 credits", said to the band that asks them, was asked back: whom did the hero mean, and for what?
        readings = fix([IntentCandidate(family="wayside", confidence=TRUSTED + CLOSE, reason="model_reading",
                                        slots=ReadingSlots(wayside="pay"))], "toll_paid")
    if readings and readings[0].family == "grow" and not readings[0].asks and (
            several := _each_named(document, [*choices, *_all_growth(document)], text)):
        # Several named in one line were asked back about ("Do you mean 'learn black ice' or 'spend a point'?"): each in turn.
        each = readings[0].slots.quantity if re.search(r"\beach\b", text, re.I) else None
        readings = fix([replace(readings[0], confidence=max(TRUSTED + CLOSE, readings[0].confidence),
                                slots=readings[0].slots.model_copy(update={"choice": several, "quantity": each}))], "each_growth_named", was=readings)
    elif readings and readings[0].family == "grow" and not readings[0].asks and (
            named := _choice_named(document, choices, text) or _choice_named(document, _all_growth(document), text)):
        taught = f"learn:{named.partition(':')[2]}"
        if taught in choices and readings[0].slots.choice == taught and not re.search(r"\bpoints?\b", text, re.I):
            named = taught  # learned of the one here who teaches it, for coin: points are spent on it after
        # What the line names is what is meant, however sure the reading was of it: "learn Forensic Overlay" was read
        # as the Forensics skill, unsure, and told as an attempt that came to nothing.
        readings[0] = fix(replace(readings[0], confidence=max(TRUSTED + CLOSE, readings[0].confidence),
                                  slots=readings[0].slots.model_copy(update={"choice": named})), "growth_named", was=readings[0])
        readings = readings[:1] + [row for row in readings[1:] if row.family != "grow" or row.slots.choice]
    if readings and readings[0].family == "grow" and not (readings[0].asks or readings[0].slots.choice) and (
            "respec" in (choices or [])) and _UNLEARNS.search(text) and _AGREES.search(text):
        # "Do it, Oren. Retrain me, I'll pay" had the terms said over again: what is agreed to is done.
        readings[0] = fix(replace(readings[0], confidence=max(TRUSTED + CLOSE, readings[0].confidence),
                                  slots=readings[0].slots.model_copy(update={"choice": "respec"})), "respec_agreed", was=readings[0])
    growing = bool(readings) and readings[0].family == "grow" and not readings[0].asks
    asked = next((who for who in (_s(rows[0].get("target_id")), scene.focus_id or "") if (one := scene.entity(who) if who else None)
                  is not None and one.kind == "person" and one.here), "") if growing else ""
    if growing and asked and readings[0].slots.choice and not readings[0].second_target_id:
        # The one it is asked of does it, and names the price.
        readings[0] = fix(replace(readings[0], second_target_id=asked), "growth_asked_of_them")
    teacher = _s(rows[0].get("target_id")) if growing and not readings[0].slots.choice else ""
    if teacher and teacher == asked and _LEARNS.search(text):
        # "I pay Tamsin Rho and learn it" named no power: said to her, she counted sixty credits nobody had paid.
        from app.apps.rpg.rules.powers.learning import taught

        theirs = taught(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(teacher)))
        lessons = [replace(readings[0], confidence=TRUSTED + CLOSE, slots=ReadingSlots(choice=choice)) for choice in choices or []
                   if choice.startswith("learn:") and choice.partition(":")[2] in theirs]
        if len(lessons) == 1:
            return fix(ModelReading(reading=lessons[0]), "lesson_here")
        if lessons:
            return fix(ModelReading(between=tuple(lessons[:3])), "lesson_here")
    if teacher and teacher == asked:
        # "Oren, I want you to take my skills apart so I can learn them again" named no choice, and was told as an
        # attempt that came to nothing: what is asked of someone here is theirs to answer, with what they charge.
        readings[0] = fix(replace(readings[0], family="talk", target_id=teacher, target_kind="person", asks=True, slots=ReadingSlots(
                topics=(SERVICE + "respec",) if _UNLEARNS.search(text) else ())), "teacher_asked")
    if readings and readings[0].family == "party" and readings[0].slots.kin == "home" and (whom := readings[0].target_id):
        from app.apps.rpg.foundation.state.kinship import HERO, current_partner

        if current_partner(simulation, HERO) != whom:
            # "I eat with my mother at home", read as making a home, was told the hero has none to make: only a
            # partner's home is made the hero's; with anyone else it is time spent with them.
            readings[0] = fix(replace(readings[0], family="talk", slots=ReadingSlots()), "home_not_a_partner")
    if rows and _s(rows[0].get("family")) == "pay" and not rows[0].get("asks") and not (
            readings and readings[0].confidence >= TRUSTED):
        # "I pay Static the three credits I still owe them" was read, unsure, as someone else's ask, and told as an
        # attempt that came to nothing: coin for one person here whom the hero owes repays them.
        said = f" {_words(text)} "
        from app.apps.rpg.rules.economy.credit import owes

        owed = [entity.entity_id for entity in scene.of("person", here=True) if _OWED.search(text)
                and _named_in(entity, said) and owes(simulation, entity.entity_id)]
        if len(owed) == 1:
            money = _s(_d(rows[0].get("slots")).get("money"))
            readings = fix([IntentCandidate(family="lend", target_id=owed[0], target_kind="person", confidence=TRUSTED,
                                            reason="model_reading", slots=ReadingSlots(finance="repay", money=money[:60]))], "debt_repaid")
    if readings and readings[0].family == "status" and not readings[0].slots.status:
        # "What can I get to eat here for a few credits?" was read as a question about four dishes by their ids, and
        # told the hero's health and pack: goods on sale here, asked about, are told as what is sold.
        from app.apps.rpg.rules.economy.trade import sold_kinds

        if kinds := sold_kinds(simulation, (_s(topic) for topic in _l(_d(rows[0].get("slots")).get("topics")))):
            readings[0] = fix(replace(readings[0], slots=readings[0].slots.model_copy(update={"status": kinds})), "goods_on_sale")
    if readings and readings[0].family == "work":
        # "I work four hours for the medicine makers" was worked for the brewers: the reading has no word for whom.
        from app.apps.rpg.rules.economy.livelihood import workplace_said

        if group := workplace_said(text):
            readings[0] = fix(replace(readings[0], slots=readings[0].slots.model_copy(update={"choice": f"workplace:{group}"})), "workplace_said", was=readings[0])
    if readings or question:
        attach_outcome("accepted")
    else:
        attach_outcome("refused" if rows else "malformed", "no reading the scene holds" if rows else "no reading")
    # Asked or supposed, not done: an answer, the hero's standing, or a look at something here; a question about a
    # place elsewhere ("what is the pass like?") is no look at it, and no deed is done.
    # Asked of someone not here, the line is a question to someone who is (``answered``).
    here = {entity.entity_id for entity in scene.entities if entity.here}
    if len(readings) > 1 and all(reading.family == "status" for reading in readings):
        # "What do I owe and what do I own?" asks two things of the hero at once: both are told, not the surer one.
        topics = tuple(dict.fromkeys(topic for reading in readings for topic in reading.slots.status))
        readings = fix([replace(readings[0], confidence=max(TRUSTED + CLOSE, readings[0].confidence),
                                slots=readings[0].slots.model_copy(update={"status": topics}))], "several_statuses")
    # The line asks when its best reading does: a lower one that would do the deed is not done either.
    line_asks = bool(readings) and readings[0].asks
    if line_asks and (first := readings[0]).family == "grow" and not first.slots.choice and first.target_id not in here:
        # "What could I learn now?" asks where the hero stands, of no one: a guide beside them answered it as talk.
        # Asked by name of someone elsewhere ("What can you teach me, Static?"), it is no question about the hero.
        if away := _called(scene, text, here=False) if not _called(scene, text) else "":
            return fix(ModelReading(reading=IntentCandidate(family="look", target_id=away, target_kind="person",
                                                            confidence=TRUSTED, reason="model_reading")), "learning_from_someone_away")
        return fix(ModelReading(reading=IntentCandidate(family="status", confidence=first.confidence, reason=first.reason,
                                                        asks=True, slots=ReadingSlots(status=("skills", "progress")))), "what_can_be_learned")
    if line_asks and (kind := readings[0].slots.choice.partition(":")[0]) in {"install", "remove", "respec", "learn"}:
        # "Could I take back what I have learned?", asked of the one who does it, was answered that nobody does: they
        # are told what they charge and how long it takes (rules/player/services, rules/powers/learning).
        from app.apps.rpg.rules.powers.learning import TOPIC

        choice, named = readings[0].slots.choice, readings[0].target_id or ""
        people = [entity.entity_id for entity in scene.of("person", here=True)]
        hearer = next((who for who in (named, _called(scene, text), scene.focus_id, people[0] if len(people) == 1 else "")
                       if who and who in people), "")
        if hearer:
            return fix(ModelReading(reading=IntentCandidate(
                    family="talk", target_id=hearer, target_kind="person", confidence=max(TRUSTED, readings[0].confidence),
                    reason="model_reading", asks=True,
                    slots=ReadingSlots(topics=(TOPIC + choice.removeprefix("learn:") if kind == "learn" else SERVICE + choice,)))), "service_asked")
    if line_asks and readings[0].family == "ride" and not _called(scene, text):
        # "How do I get my bike back?", of a bike left across the city, was played as a search of the pack: the status
        # says where each ride stands.
        return fix(ModelReading(reading=IntentCandidate(family="status", confidence=readings[0].confidence,
                                                        reason=readings[0].reason, asks=True,
                                                        slots=ReadingSlots(status=("inventory",)))), "ride_asked")
    if line_asks and readings[0].family == "work" and not _called(scene, text):
        # "What work could I do here for pay?" was played as an attempt that came to nothing: the rule says who takes
        # on hands here today, for how long and at what wage; asking works no hours.
        return fix(ModelReading(reading=IntentCandidate(family="work", confidence=max(TRUSTED, readings[0].confidence),
                                                        reason="work_asked", asks=True)), "work_asked")
    if line_asks and readings[0].family == "craft" and not _called(scene, text):
        # "What can I make here?" is the rule's to answer, with the goods each takes; a refused craft makes nothing.
        return fix(ModelReading(reading=IntentCandidate(family="craft", confidence=readings[0].confidence,
                                                        reason=readings[0].reason, asks=True)), "craft_asked")
    if readings and not line_asks and readings[0].slots.status == ("doings",) and _LISTENS.search(text):
        # "I listen in on what they are saying" was told what the hero had found out so far: it is a try at hearing.
        readings[0] = fix(replace(readings[0], family="check", reason="check:notice", confidence=max(TRUSTED, readings[0].confidence),
                                  slots=ReadingSlots()), "listens")
    if readings and readings[0].reason == "check:notice" and _LISTENS.search(text):
        # "I listen in on what Ilse and Teodor are talking about" was a try at noticing nothing in particular, though
        # the two had something under way: it is the same move as listening closer from the card (undertakings.md, 8).
        from app.apps.rpg.rules.undertakings.moves import listen_choice

        if heard := listen_choice(simulation, _named_here(scene, text)):
            return fix(ModelReading(reading=replace(readings[0], family="undertaking", target_id=heard, target_kind="",
                                                    confidence=max(TRUSTED, readings[0].confidence))), "listens_to_plans")
    if any(row.family == "talk" and row.slots.manner == "flirting" for row in readings):
        # "Mother, it's good to see you. Sit with me a while?" was read as flirting: warmth to the hero's own blood or
        # guardian is never that, however it is worded.
        from app.apps.rpg.rules.family.kin import kin_of

        kin_by = {who: row["path"] for who, row in kin_of(simulation, "hero").items()}
        readings = fix([replace(row, slots=row.slots.model_copy(update={"manner": ""}))
                        if row.slots.manner == "flirting" and kin_by.get(row.target_id or "", ("partner",))[0] != "partner"
                        else row for row in readings], "kin_not_flirted_with", was=readings)
    asked_here = bool(readings) and readings[0].family == "talk" and (  # "Where does Thorin live?", to one beside them
        (them := scene.entity(readings[0].target_id or "")) is not None and them.kind == "person" and them.here)
    if (_ASKS_WHERE.search(text) and not _WHERE_TO_DO.search(text) and not asked_here and not _called(scene, text) and (sought := scene.entity(
            _away_named(scene, text) or (readings[0].target_id if readings else "") or "")) is not None
            and sought.kind == "person" and not sought.here):
        # "Where can I find Sabine Roux?" and "where is my mother now?" were an attempt that came to nothing and a try
        # at recalling lore: where someone the hero knows of is at this hour is told, as when they set out for them. What
        # is asked of someone here is theirs to answer: they may mean another of that name (npc-chatter.md, 6).
        return fix(ModelReading(reading=IntentCandidate(family="look", target_id=sought.entity_id, target_kind="person",
                                                        confidence=TRUSTED, reason="model_reading")), "where_someone_is")
    if ((_ASKS_WHERE.search(text) and not _WHERE_TO_DO.search(text) or _ASKS_THE_WAY.search(text)) and not _called(scene, text)
            and readings and readings[0].family in {"look", "move", "check"}
            and (sought := scene.entity(readings[0].target_id or "")) is not None
            and sought.kind == "place" and sought.entity_id != scene.place_id):
        # "Where is the certificate booth?", of a place a quest had named, was an attempt that came to nothing: how far
        # it is and which way is told, and no time passes.
        return fix(ModelReading(reading=IntentCandidate(family="look", target_id=sought.entity_id, target_kind="place",
                                                        confidence=TRUSTED, reason="asks_the_way")), "the_way_asked")
    if readings and not foes and not _called(scene, text) and asks_who_mends(simulation, text):
        # "Who around here could mend my broken e-bike?" looked round the room and told who was in it.
        return fix(ModelReading(reading=IntentCandidate(family="look", confidence=TRUSTED, reason="asks_who_mends")), "who_mends")
    if _SEEKS_A_BED.search(text) and not _called(scene, text) and not foes:
        # Said to no one by name: "where can I sleep around here?" was a try with what was at hand, and "I look for a
        # bed" had a barkeep who lets none list her drinks. It is told who here lets one, or who does by day.
        return fix(ModelReading(reading=IntentCandidate(family="status", confidence=TRUSTED, reason="model_reading", asks=True,
                                                        slots=ReadingSlots(status=("beds",)))), "bed_sought")
    from app.apps.rpg.rules.economy.property_words import asked_of, asked_of_mine, deal_said, stake_said

    if not _called(scene, text) and not foes and (deal := deal_said(text)):
        # "I buy a house here on Lantern Street" came back unsure, with a holding there is none of, and was only told.
        return fix(ModelReading(reading=IntentCandidate(family="own", confidence=TRUSTED, reason="model_reading",
                                                        slots=ReadingSlots(holding=deal))), "deal_said")
    staked, seller, coin = stake_said(simulation, text) if not _called(scene, text) and not foes else ("", "", "")
    if staked:
        return fix(ModelReading(reading=IntentCandidate(family="own", target_id=seller, confidence=TRUSTED, reason="model_reading",
                                                        slots=ReadingSlots(holding=staked, money=coin))), "stake_said")
    if not _called(scene, text) and not foes and asked_of_mine(text):  # it told their whole pack and their standing
        return fix(ModelReading(reading=IntentCandidate(family="status", confidence=TRUSTED, reason="model_reading", asks=True,
                                                        slots=ReadingSlots(status=("holdings",)))), "holdings_asked")
    from app.apps.rpg.rules.family.acts import carer_sought

    if not foes and (child := carer_sought(simulation, text)) and _called(scene, text) in ("", child):
        # "I want to hire someone to look after Marrow" was put to their other parent, who knew of nobody: a hand of the
        # town minds a child for a wage (family.md, 7).
        return fix(ModelReading(reading=IntentCandidate(family="party", target_id=child, target_kind="person",
                                                        confidence=TRUSTED, reason="model_reading",
                                                        slots=ReadingSlots(kin="hire_carer"))), "carer_sought")
    if not _called(scene, text) and not foes and asked_of(text):
        # "How much would a workshop cost me here?" was put to a barkeep who sells none, and "what property could I buy"
        # listed the shops' wares: what a place of the hero's own costs is the settlement's to say.
        return fix(ModelReading(reading=IntentCandidate(family="status", confidence=TRUSTED, reason="model_reading", asks=True,
                                                        slots=ReadingSlots(status=("property",)))), "property_asked")
    from app.apps.rpg.rules.economy.story import asked_of_caravans, asked_of_trade, goods_priced
    from app.apps.rpg.rules.economy.trade import where_sold
    from app.apps.rpg.rules.economy.wares import stall_asked

    if not _called(scene, text) and not foes and (sold := where_sold(simulation, text) or stall_asked(simulation, text)):
        # "Where can I hire a cargo drone?" was put to a barkeep who didn't know, though a dealer on the street hires one.
        return fix(ModelReading(reading=IntentCandidate(family="status", confidence=TRUSTED, reason="model_reading", asks=True,
                                                        slots=ReadingSlots(status=("offers",), topics=sold))), "where_sold")
    if not _called(scene, text) and not foes and (goods := goods_priced(simulation, text)):
        # "What does cloth sell for here?" listed a provisions stall's meals, and not a word of cloth.
        return fix(ModelReading(reading=IntentCandidate(family="status", confidence=TRUSTED, reason="model_reading", asks=True,
                                                        slots=ReadingSlots(status=("goods",), topics=goods))), "goods_priced")
    if not _called(scene, text) and not foes and asked_of_trade(text):
        # "What goods here could I sell for a profit in another district?" too: what any trader here could say is told.
        return fix(ModelReading(reading=IntentCandidate(family="status", confidence=TRUSTED, reason="model_reading", asks=True,
                                                        slots=ReadingSlots(status=("caravans" if asked_of_caravans(text) else "trade",)))), "trade_asked")
    if not foes and (told := help_asked(simulation, scene, text, sure=TRUSTED, readings=readings)):
        return fix(ModelReading(reading=told), "help_asked")
    if told := fee_asked(simulation, scene, readings, text, sure=TRUSTED):
        return fix(ModelReading(reading=told), "fee_asked")
    if not foes and (told := companion_health(simulation, scene, readings, text, sure=TRUSTED)):
        return fix(ModelReading(reading=told), "companion_health")
    if not foes and (dose := remedy_held(simulation, scene, readings, text, sure=TRUSTED)):
        return fix(ModelReading(reading=dose), "remedy_held")
    readings = fix(care_asked(simulation, scene, readings, text, sure=TRUSTED), "care_asked", was=readings)
    readings = fix(named_care(simulation, scene, readings, text, sure=TRUSTED), "named_care", was=readings)
    if not foes and (told := asked_of_no_one(readings, text, sure=TRUSTED, called=_called(scene, text))):
        return fix(ModelReading(reading=told), "asked_of_no_one")
    from app.apps.rpg.rules.politics.acts import office_asked_for, petition_meant
    from app.apps.rpg.rules.politics import corporate
    from app.apps.rpg.rules.politics.told import asked_of_rule, asked_of_shares, polity_named, topic_of

    if readings and readings[0].family == "politics" and readings[0].asks and office_asked_for(readings[0].target_id, text):
        # "Would you give me the post?" was talk, and the one who would give it said no, and gave it a line later.
        return fix(ModelReading(reading=replace(readings[0], asks=False, confidence=max(TRUSTED, readings[0].confidence))), "office_asked_for")
    if readings and readings[0].family == "politics" and (meant := petition_meant(readings[0].target_id, text)) != readings[0].target_id:
        return fix(ModelReading(reading=replace(readings[0], target_id=meant, confidence=max(TRUSTED, readings[0].confidence))), "petition_meant")

    hearer = _called(scene, text)  # a holder asked by name is asked their price, which the rule sets
    if not foes and asked_of_rule(text) and (not hearer or asked_of_shares(text) and corporate.holds(simulation, hearer)):
        # "Which councils hold power here?" told the hero their own standing, and "How could I get an office?" was not
        # understood: who governs and which offices are open is for anyone here to say (politics.md, 21).
        return fix(ModelReading(reading=IntentCandidate(family="status", confidence=TRUSTED, reason="model_reading", asks=True,
                                                        slots=ReadingSlots(
                                                            status=(topic := topic_of(text),),
                                                            topics=tuple(filter(None, [polity_named(simulation, text)]))
                                                            if topic == "sittings" else ()))), "who_rules_asked")
    if readings and readings[0].family == "move" and (town := _town_meant(simulation, scene, text)):
        # "I walk back to my room at the Sump Levels" went half an hour the other way, to a slip next door: a district
        # is no place of the scene, and the reading took one that was.
        return fix(ModelReading(reading=replace(readings[0], target_id=town, target_kind="place",
                                                confidence=max(TRUSTED, readings[0].confidence))), "town_on_the_move")
    if kin := _kin_spoken_to(simulation, readings, text):
        # "Mother, what do you remember of my father?" was put to the last one spoken with ("I'm not your mother"),
        # and with nobody near came to nothing: it is said to them, or, when they are elsewhere, it is told where.
        if kin not in here:
            return fix(ModelReading(reading=IntentCandidate(family="look", target_id=kin, target_kind="person",
                                                            confidence=TRUSTED, reason="model_reading")), "kin_elsewhere")
        readings = fix([replace(readings[0], target_id=kin, target_kind="person"), *readings[1:]], "kin_spoken_to", was=readings)
    said = f" {_words(text)} "
    if readings and readings[0].reason == "check:recall_lore" and not foes and any(
            quest.here and _named_in(quest, said) for quest in scene.of("quest")):
        # "Remind me what First Night in Aurelia is about", of a quest in the log, was rolled as lore and practised.
        return fix(ModelReading(reading=IntentCandidate(family="status", confidence=TRUSTED, reason="model_reading", asks=True,
                                                        slots=ReadingSlots(status=("quests",)))), "quest_not_lore")
    if readings and readings[0].family == "give" and not readings[0].second_target_id and (to := given_to_away(scene, text)):
        # "I give my cloak to Dr. Kade", with her across the city, handed it to the one person there: it is theirs to
        # be given only where they are, and the rule says they are not here.
        readings[0] = fix(replace(readings[0], second_target_id=to), "given_to_someone_away")
    if (to := _put_to_away(scene, text)) and (not readings or readings[0].family in {"talk", "status", "look", "check"}):
        # "I ask Zada Nwosu what Ysolt wanted from her", with Zada gone home, was an attempt that came to nothing, told
        # as if she stood there: said to someone elsewhere, it is told where they are.
        return fix(ModelReading(reading=IntentCandidate(family="look", target_id=to, target_kind="person",
                                                        confidence=TRUSTED, reason="model_reading")), "put_to_someone_away")
    asked = [reading for reading in readings if reading.asks or line_asks]
    if line_asks and readings[0].family == "sell" and readings[0].target_id:
        # "What's that old gaff worth to you?" was answered with the seller's own wares: they say what they would pay.
        named = readings[0].second_target_id or ""
        hearer = next((who for who in (named, _called(scene, text), scene.focus_id) if who and who in here), "")
        if hearer:
            return fix(ModelReading(reading=IntentCandidate(
                    family="talk", target_id=hearer, target_kind="person", confidence=max(TRUSTED, readings[0].confidence),
                    reason="model_reading", asks=True, slots=ReadingSlots(topics=(WORTH + readings[0].target_id,)))), "worth_asked")
    if readings:
        theirs = fix(of_seller(simulation, scene, readings[0], text), "of_seller", was=readings[0])
        readings = [theirs if theirs is not readings[0] else fix(as_named(scene, theirs, text), "ware_by_name", was=theirs), *readings[1:]]
    if offered := wanted_unsold(simulation, readings, text, here):
        return fix(ModelReading(reading=offered), "wanted_unsold")
    readings = standing(fix(said_to_them(readings, scene, text, sure=TRUSTED), "said_to_them", was=readings), here, line_asks=line_asks)
    if exchange := swap(simulation, readings, text, scene):
        decided = fix(ModelReading(reading=exchange), "swap")
    else:
        kept = fix(slept_rough(readings, text), "slept_rough", was=readings)
        kept = fix(on_the_way(kept, text, sure=TRUSTED), "on_the_way", was=kept)
        kept = fix(weapon_first(kept, text, simulation), "weapon_first", was=kept)
        kept = fix(by_price(kept, text, simulation), "by_price", was=kept)
        kept = fix(fed_first(kept, text), "fed_first", was=kept)
        decided = decide(fix(all_at_once(kept, text, sure=TRUSTED), "all_at_once", was=kept))
    if decided.between and all(row.family == "talk" and row.target_id in here for row in decided.between):
        # Two people spoken to in one line ("I ask Tamsin and Ines what they think") is no doubt about which: it is
        # put to the one named first, and the other hears it.
        said = f" {_words(text)} "
        called = [(entity, row) for row in decided.between if (entity := scene.entity(row.target_id or "")) and _named_in(entity, said)]
        if len(called) == 2:
            first = min(called, key=lambda pair: min(said.find(f" {word} ") for name in pair[0].names
                                                     for word in (_words(name), *_words(name).split()) if f" {word} " in said))
            decided = fix(ModelReading(reading=first[1]), "two_spoken_to")
    if decided.reading is not None and decided.reading.slots.provision in {"gather", "forage_food"} and _EATS.search(text):
        # "I eat a meal", with no stall open yet and an empty pack, was told what is dug at a mine.
        return fix(ModelReading(reading=replace(decided.reading, slots=decided.reading.slots.model_copy(update={"provision": "eat"}))), "eats_not_gathers")
    if (decided.reading is not None and decided.reading.slots.provision in {"fill", "forage_water"} and _DRINKS.search(text)
            and (skin := scene.entity("item:waterskin")) is not None):
        # "I drink some water with Tamsin", thirsty and with a full skin, was told only that the skin is full already.
        return fix(ModelReading(reading=replace(decided.reading, family="use_item", target_id=skin.entity_id, target_kind=skin.kind,
                                                slots=ReadingSlots())), "drinks_from_the_skin")
    if (decided.reading is not None and decided.reading.family == "buy" and _REFILLS.search(text)
            and any(row.family == "provision" and row.slots.provision == "fill" for row in readings)):
        # "I buy a waterskin refill" bought a second waterskin, for the price of ten meals.
        return fix(ModelReading(reading=next(row for row in readings if row.slots.provision == "fill")), "refill_not_bought")
    eats = not readings and not question and _EATS.search(text)
    if decided.reading is None and decided.between is None and (eats or _DRINKS_HERE.search(text)):
        # "I drink my fill of water here.", read as no clear thing, was an attempt the narrator told as drinking while
        # the thirst stayed: whether there is water here to drink, the rule says. And so with "I eat something from my
        # pack", which held no food, and was told as a meal that steadied the stomach.
        return fix(ModelReading(reading=IntentCandidate(family="provision", confidence=TRUSTED, reason="model_reading",
                                                        slots=ReadingSlots(provision="eat" if eats else "fill"))), "eats_or_drinks_here")
    if decided.reading is None and decided.between is None:
        # "What can I sell you, Oren?", with Oren across the city, was played as an attempt that came to nothing: called
        # by name, someone elsewhere is not here, and no one else is asked in their place.
        called_here = _called(scene, text) or put_to_here(scene, text)
        if away := _called(scene, text, here=False) if asked and not called_here else "":
            return fix(ModelReading(reading=IntentCandidate(family="look", target_id=away, target_kind="person",
                                                            confidence=TRUSTED, reason="model_reading")), "called_someone_away")
        answer = answered(asked, scene, choices=choices, called=called_here) if asked else None
        if answer is not None:
            return fix(ModelReading(reading=answer), "question_put_to_someone")
        if called_here:
            # "Pell, what is a certified day worth?" was read, unsure, as the hero's own standing and played as an
            # attempt that came to nothing: what is said to someone here by name is said to them.
            return fix(ModelReading(reading=IntentCandidate(family="talk", target_id=called_here, target_kind="person",
                                                            confidence=TRUSTED, reason="model_reading",
                                                            asks=bool(re.search(r"^\W*(?:i|we) ask\b|\?[\W]*$", text, re.I)))), "said_to_them_by_name")
        deal = next((row for row in readings[:1] if row.family in _DEALS and row.target_id and not row.asks), None)
        if deal is not None and scene.entity(deal.target_id or "") is not None and not text.rstrip().endswith("?"):
            # "I eat a bowl of noodles at Ren's", read as that very purchase but unsure, was told as ten minutes in
            # which nothing happened: a deal known by name is asked about before coin changes hands.
            return fix(ModelReading(between=(deal,)), "unsure_deal")
        if not foes and readings and readings[0].family == "move" and (nowhere := no_such_place(scene, text)):
            return fix(ModelReading(question=nowhere, question_about="move"), "no_such_place")
    if decided.reading is None and decided.between is None and question:
        # "I buy three plain meals from the Provisions stall" was asked back whose meals, among those of five sellers.
        ware, count = bought_by_name(scene, text) if about in {"", "buy", "provision"} else ("", None)
        if ware:
            return fix(ModelReading(reading=IntentCandidate(
                    family="buy", target_id=ware, target_kind="offer", confidence=TRUSTED, reason="model_reading",
                    slots=ReadingSlots(quantity=count if count and count < 100 else None))), "bought_by_name")
        # "I go back to the Undertone, by the quickest way" was asked where in the Undertone: the line said where.
        # "I drink from the public tap" was asked back, no tap being listed: whether there is free water, the rule says.
        if about == "provision" and _FREE_WATER.search(text) and not text.rstrip().endswith("?"):
            return fix(ModelReading(reading=IntentCandidate(family="provision", confidence=TRUSTED, reason="model_reading",
                                                            slots=ReadingSlots(provision="forage_water"))), "free_water")
        if about == "move" and not text.rstrip().endswith("?") and (place := _place_named(scene, text)):
            return fix(ModelReading(reading=IntentCandidate(family="move", target_id=place, target_kind="place",
                                                            confidence=TRUSTED, reason="model_reading")), "place_by_name")
        # "I go to Inspector Vale" was asked where to find them, which the game knows: looking for someone who isn't
        # here says where they are at this hour (``resolution._not_here``).
        if (about == "move" or not about and _SETS_OUT.search(text)) and (town := _town_meant(simulation, scene, text)):
            return fix(ModelReading(reading=IntentCandidate(family="move", target_id=town, target_kind="place",
                                                            confidence=TRUSTED, reason="model_reading")), "town_by_name")
        if about in {"", "move", "talk", "look"} and not text.rstrip().endswith("?") and (away := _away_named(scene, text)):
            return fix(ModelReading(reading=IntentCandidate(family="look", target_id=away, target_kind="person",
                                                            confidence=TRUSTED, reason="model_reading")), "away_by_name")
        # "I learn Forensic Overlay" with no point left was asked back as something unknown: what the hero's tree has by
        # that name is the growth meant, and the rule says what it still needs.
        if about == "grow" and (named := _choice_named(document, _all_growth(document), text)):
            return fix(ModelReading(reading=IntentCandidate(family="grow", confidence=TRUSTED, reason="model_reading",
                                                            slots=ReadingSlots(choice=named))), "growth_by_its_name")
        # "What will you do with it now?" was asked back which "it": a question read as nothing at all, put while the
        # hero talks with someone, is put to them.
        # And so is a line wholly in quotation marks, or to a companion beside the hero when they talk with no one:
        # "They'd given up.", said over a body, was asked back whom the hero was speaking to.
        spoken = _wholly_spoken(text)
        hearer = scene.focus_id if scene.focus_id in here else next(
            (_s(row.get("npc_id")) for row in active_members(simulation) if spoken and _s(row.get("npc_id")) in here), "")
        if not rows and hearer and (spoken or text.rstrip().endswith("?")):
            return fix(ModelReading(reading=IntentCandidate(family="talk", target_id=hearer, target_kind="person",
                                                            confidence=TRUSTED, reason="model_reading")), "said_to_the_hearer")
        from app.apps.rpg.rules.economy.market_trade import market_here, market_name

        if about == "move" and (town := market_here(simulation)) and _towns_named(simulation, text) == [town]:
            # "I go on to the Forge Quarter", said on its docks, was "a place I can't reach from here".
            place = scene.entity(scene.place_id)
            question = fix(f"You are in {market_name(simulation, town)} now" + (f", at {place.names[0]}" if place and place.names else "")
                            + ". Where in it do you mean to go?", "already_in_town")
        return ModelReading(question=question, question_about=about)
    if rows and not readings and all(row.reason == "check:recall_lore" for row in asked) and text.rstrip().endswith("?") and (
            hearer := next((npc for npc in strangers_here(simulation) if npc in here), "")
            or (scene.focus_id if scene.focus_id in here else "")):
        # "What are the two crews fighting over?" was read as lore to recall, which holds nothing of it, and told as a
        # question that went unanswered: it is put to one of those it is about, or whoever the hero talks with.
        return fix(ModelReading(reading=IntentCandidate(family="talk", target_id=hearer, target_kind="person",
                                                        confidence=TRUSTED, reason="model_reading", asks=True)), "lore_put_to_them")
    if not readings and any(_s(row.get("family")) == "give" and not _s(row.get("target_id")) for row in rows[:1]):
        return ModelReading(nothing_to_give=True)  # told as a free action, food no one had was laid out and offered
    if decided.reading is None and decided.between is None:
        missing = _s(rows[0].get("family")) if rows and not readings else ""
        if asked or rows and rows[0].get("asks") is True:  # "could I sell my dagger somewhere?" was told none is carried
            return replace(decided, broken=_broken(_s(raw)), missing="ask")
        return replace(decided, broken=_broken(_s(raw)), missing=missing if missing in FAMILIES else "")
    return decided


__all__ = ["CLOSE", "FAMILIES", "TRUSTED", "ModelReading", "answered", "beside_already", "decide", "read_with_model", "valid_readings"]
