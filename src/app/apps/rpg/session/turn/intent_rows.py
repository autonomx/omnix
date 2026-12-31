"""The rows of the model's answer to the intent call, made the readings the planner can carry out (EV-9).

Each row is a proposal: kept only for a family the pipeline runs, aimed at something really in the scene of a kind that
family takes, with the slots the scene and the rules can take; an unknown slot is dropped, never guessed.
"""
from __future__ import annotations

import json
import re
import textwrap
from dataclasses import replace
from typing import Any, Mapping, get_args

from pydantic import ValidationError

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.dialogue.plan import BUYS
from app.apps.rpg.rules.intent.reading import STATUS_TOPICS, IntentCandidate, ReadingSlots, SceneView
from app.apps.rpg.rules.party.orders import POWER
from app.apps.rpg.session.turn.companion_orders import ELSEWHERE
from app.apps.rpg.session.turn.crafts import aimed as craft_aimed
from app.apps.rpg.session.turn.intent_prompt import CHECK_KINDS, FAMILIES, TRUSTED, _CHECK_SAID, _SAID_TO
from app.apps.rpg.session.turn.naming import called as _called, words_of as _words
from app.apps.rpg.foundation.state.party_book import ORDERS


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
        their_topics = {topic for topic, _ in (asked_of.topics if asked_of else ())}
        known = {entity.entity_id for entity in scene.entities if entity.kind in {"place", "group", "person", "item", "offer"}
                 or entity.entity_id.startswith("broker:join:")}  # asked to vouch with a broker here
        if family == "check":  # which quest a try is for, where more than one asks for it here (quests.md)
            known |= {entity.entity_id for entity in scene.entities if entity.kind == "quest" and entity.checks}
        kept["topics"] = tuple(topic for topic in dict.fromkeys(kept["topics"]) if topic in their_topics | known)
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
    row = _whole(row)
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
# And one named by what that slot says ("family": "rent_room"): the slot it is a value of. Only words that can mean
# nothing else: "ask", "keep" or "talk_round" for a family is any talk at all, not a courting.
_SLOT_OF_VALUE = {value: slot for slot in ("kin", "finance", "holding")
                  for value in get_args(ReadingSlots.model_fields[slot].annotation)
                  if ("_" in value and value != "talk_round") or value in {"wed", "adopt", "foster", "borrow", "repay"}}


def _whole(row: dict[str, Any]) -> dict[str, Any]:
    """A reading that names its slot for its family, or gives a child's name and not that it is named, made whole:
    "I name our child Marrow" read as ``kin`` with the name was refused, and the child stayed without one."""
    beside = {key: value for key, value in row.items() if key in ReadingSlots.model_fields}
    if beside:  # "slots": {}, "fight_move": "keep_striking": a slot named beside the slots and not in them
        row = {**{key: value for key, value in row.items() if key not in beside}, "slots": {**beside, **_d(row.get("slots"))}}
    slots, family = _d(row.get("slots")), _s(row.get("family"))
    if family not in FAMILIES and family in _SLOT_OF_VALUE:
        # "I rent a room for the week", read as the family ``rent_room``, was told the line made no sense.
        slot = _SLOT_OF_VALUE[family]
        slots = {**slots, slot: slots.get(slot) or family}
        row = {**row, "family": _FAMILY_OF_SLOT[slot], "slots": slots}
    elif family not in FAMILIES and family in _FAMILY_OF_SLOT:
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
        if family in {"explore", "own"} and kind == "place" and (target == scene.place_id or family == "own" and target in here):
            target, kind = "", ""  # "I search the place", where the hero stands: the area searched, aimed at nothing;
            # and a room rented or a house bought there
        if family == "explore" and kind == "spot":
            # "I search crane four's control box" was read as the area searched, aimed at the box: neither was done.
            family, row = "check", {**row, "check": _s(row.get("check")) or "search"}
        if family == "explore" and kind == "item" and not _d(row.get("slots")).get("hunt"):
            # "I look for the sealed cart in the yard", for a quest's thing that isn't here, was asked back as if it
            # said nothing: it is searched for here, and the quest whose step it is hears of it by the line's words.
            family, row = "check", {**row, "check": _s(row.get("check")) or "search"}
            target, kind = (target, kind) if target in here else ("", "")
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
        said = _slots(asked_for, target=target, scene=scene,
                      choices=list(choices) if choices is not None else None, family=family, places=places)
        if said.claim and family == "talk" and kind == "person" and row.get("asks") is not True:
            family, reason = "check", "check:deceive"  # a claim is tested (stealth-and-intrigue.md, 6)
        elif said.claim and reason != "check:deceive":
            said = said.model_copy(update={"claim": "", "claim_name": ""})
        wonders = family == "undertaking" and row.get("wonders") is True
        kept.append(IntentCandidate(family=family, target_id=target or None, target_kind=kind or None,  # type: ignore[arg-type]
                                    confidence=confidence, reason=reason, second_target_id=second or None,
                                    slots=said, asks=row.get("asks") is True or wonders, wonders=wonders))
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


__all__ = ["valid_readings"]
