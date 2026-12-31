"""What a line asks for after its first act (improvements-after-vesper-9.md, section 1; after-hollowmere-plan.md, 1b): a
turn does one thing, so what is left, two acts at most, is said ("Not done yet: ..."), kept in the campaign and offered
one after another (``unfinished.py``), never dropped in silence.

The intent call marks them beside its readings (``then``). Code decides what a mark is worth: only one it is sure of is
spoken of, and never one that is the act the turn did. With no such mark nothing is said of another act, but for wares
bought in one line, which the model marks as none (``_bought_too``)."""
from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ItemAdded, MemberNeedsChanged, NeedsChanged, QuestStepCompleted
from app.apps.rpg.foundation.state.reads import quest_id_of, quest_rows
from app.apps.rpg.rules.dialogue.asks import ask
from app.apps.rpg.rules.economy.property import home_market
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView
from app.apps.rpg.session.turn.intent_asked import ASKING, on_the_way
from app.apps.rpg.session.turn.intent_deals import swap
from app.apps.rpg.session.turn.intent_line import ActToCome, ModelReading
from app.apps.rpg.session.turn.intent_lists import lists_both
from app.apps.rpg.session.turn.intent_prompt import FAMILIES
from app.apps.rpg.session.turn.intent_rows import _parse, _with_ids, valid_readings
from app.apps.rpg.session.turn.intent_scene import _MY_HOME, _towns_named
from app.apps.rpg.session.turn.planning import LEFT_MOST, PlannedAction, StillToDo
from app.apps.rpg.session.turn.player_text import card_action, command_for
from app.apps.rpg.session.turn.waiting import content

SURE = 0.6  # a mark below this is not spoken of (a correct one of talk is often only 0.7; no false one was under 0.8)
LISTED = 0.5  # enough for the second of two purchases the line names both of: the model shares its sureness out
SAID = 160  # how much of the line's words for it is kept
_AND = re.compile(r",|&|\b(?:and|as well as|along with|together with)\b", re.I)  # what a list's next thing stands after
_COUNTS = frozenset({"a", "an", "the", "some", "another", "one", "two", "three", "four", "five", "six", "also", "then"})
_FOR_ALL = re.compile(r"\b(?:each|all) of us\b|\bfor (?:the \w+ of |both of |all of )?us\b|\bfor every(?:one|body)\b", re.I)
_MINE = frozenset({"my", "our", "her", "his", "their", "its"})
_HAS_IT = re.compile(r"\b(?:eat|drink (?:it|them|up)|finish|devour|have (?:it|them)|tuck in)\b", re.I)  # had where it was bought
_HANDS_IT = re.compile(r"\b(?:hand|give|pass|offer|share|treat)\b", re.I)
_PUTS_IT_ON = re.compile(r"\b(?:put|strap|buckle|pull|slip) (?:it|them) on\b|\b(?:wear|wield|equip|ready|don) (?:it|them)\b|"
                         r"\b(?:take|hold) (?:it|them) in (?:my )?hands?\b", re.I)


def marked(raw: str) -> list[dict[str, Any]]:
    """The acts the model marked after the first, in the line's order: each with a family, sure enough, and done rather
    than asked about."""
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    try:
        then = _d(json.loads(match.group(0))).get("then") if match else None
    except json.JSONDecodeError:
        return []
    rows = map(_d, then if isinstance(then, list) else [then])
    return [_with_its_words(row) for row in rows if _sure(row) and _s(row.get("family")) not in {"", "attempt"}][:LEFT_MOST]


def _with_its_words(row: dict[str, Any]) -> dict[str, Any]:
    """A mark with the line's words where they belong: the model puts them among the slots at times, and "settle the
    count with the clerk" was told as "deal with what is on the road"."""
    said = _s(_d(row.get("slots")).get("said"))
    return {**row, "said": said} if said and not _s(row.get("said")) else row


def _to_come(row: dict[str, Any], scene: SceneView, text: str, places: Mapping[str, str]) -> IntentCandidate | None:
    """A mark as an act the scene can take now; None for one that waits for what isn't here, and for a meeting on the
    road that hasn't come and that the line says nothing to do about."""
    if _s(row.get("family")) == "wayside" and not _s(_d(row.get("slots")).get("wayside")):
        return None
    return next(iter(valid_readings([_with_ids(row, scene, text)], scene, places=places)), None)


def _sure(row: Mapping[str, Any]) -> bool:
    try:
        return float(row.get("confidence") or 0) >= SURE
    except (TypeError, ValueError):
        return False


def home_already(raw: str, simulation: Mapping[str, Any], scene: SceneView, text: str) -> str:
    """The model's answer, with a going home made nothing where the hero's own room or house is in the town they stand
    in: "We go home and I sleep until morning" was told that no such place is known, and the night was not slept."""
    from app.apps.rpg.rules.economy.market_trade import market_here

    then, first = marked(raw), next(iter(_parse(raw)[0]), {})
    town = home_market(simulation) if then and _MY_HOME.search(text) and not _towns_named(simulation, text) else ""
    if not town or town != market_here(simulation) or first.get("asks") or _s(first.get("family")) != "move" or _s(first.get("target_id")):
        return raw
    return json.dumps({"readings": then[:1], "then": then[1:], "question": ""})


def _bought_too(raw: str, scene: SceneView, text: str) -> dict[str, Any]:
    """The second purchase of a line that lists two wares ("a hot meal and a drink"), or {}: the meal was served, and
    nothing was said of the drink. The model reads the two as two purchases, or reads only the first. Each is named in
    the line by a word the other's name has not, so one ware that two of the counters sell is no pair."""
    rows = [row for row in _parse(raw)[0][:2] if _s(row.get("family")) == "buy" and not row.get("asks")]
    first = scene.entity(_s(rows[0].get("target_id"))) if rows else None
    if first is None or not lists_both(text):
        return {}
    if len(rows) < 2:
        return _for_as_many(_listed_after(rows[0], [first], scene, text), rows[0], text)
    second = scene.entity(_s(rows[1].get("target_id")))
    sure = [float(row.get("confidence") or 0) for row in rows]
    if second is None or sure[1] < LISTED:  # it shares its sureness out between the two (0.5 each, or 0.6 and 0.5)
        return {}
    names, line = [set(_words(" ".join(ware.names))) for ware in (first, second)], set(_words(text))
    return _for_as_many(rows[1], rows[0], text) if (names[0] - names[1]) & line and (names[1] - names[0]) & line else {}


def _for_as_many(row: dict[str, Any], first: Mapping[str, Any], text: str) -> dict[str, Any]:
    """The second purchase, for as many as the first where the line buys the two for the company ("a hot meal and a drink
    for the three of us"): three were fed, and one drink was offered."""
    many, slots = _d(first.get("slots")).get("quantity"), _d(row.get("slots"))
    if not row or not many or slots.get("quantity") or not _FOR_ALL.search(text):
        return row
    return {**row, "slots": {**slots, "quantity": many}}


def _listed_after(row: Mapping[str, Any], wares: list[SceneEntity], scene: SceneView, text: str) -> dict[str, Any]:
    """The purchase of a ware the line names straight after its "and" or its comma, beside ``wares``, those read already:
    one sold here, the first's own seller's before another's."""
    bought = set(_words(" ".join(name for ware in wares for name in ware.names)))
    seller = wares[0].entity_id.rpartition(":")[0]
    found: list[tuple[bool, int, str]] = []
    for part in _AND.split(text)[1:]:
        said = whole = _words(part)
        while said and (said[0] in _COUNTS or said[0].isdigit()):
            said = said[1:]
        for ware in scene.of("offer", here=True):
            name = [word for word in _words(ware.names[0]) if word not in _COUNTS]
            # by its whole name, or, counted, by the end of it: "a stew and an ale" at a counter that sells small ale
            named = next((name[at:] for at in range(len(name) if said != whole else 1) if said[:len(name) - at] == name[at:]), [])
            if set(named) - bought:
                found.append((ware.entity_id.rpartition(":")[0] == seller, len(named), ware.entity_id))
    if not found:
        return {}
    return {"family": "buy", "target_id": max(found, key=lambda one: one[:2])[2], "confidence": row.get("confidence")}


def _carried_too(raw: str, scene: SceneView, text: str) -> dict[str, Any]:
    """The next of the hero's things a line lists for one act ("I put my copy-book and the gears away in my room"),
    when the model read only the first: {} for an act that takes one thing, or a line that names no other."""
    row = next(iter(_parse(raw)[0]), {})
    first = scene.entity(_s(row.get("target_id")))
    if first is None or first.kind != "item" or row.get("asks") or not (
            _s(row.get("family")) in {"drop", "sell", "give"} or _s(_d(row.get("slots")).get("holding")) in {"store", "fetch"}):
        return {}
    already = set(_words(" ".join(first.names)))
    for part in _AND.split(text)[1:]:
        said = _words(part)
        while said and (said[0] in _COUNTS | _MINE or said[0].isdigit()):
            said = said[1:]
        for thing in scene.of("item"):
            name = _words(thing.names[0])
            run = next((at for at, word in enumerate(said) if word not in name), len(said))  # "tally-seal gears"
            if thing.entity_id != first.entity_id and run and name and said[run - 1] == name[-1] and set(said[:run]) - already:
                slots = {key: value for key, value in _d(row.get("slots")).items() if key not in {"quantity", "money"}}
                return {**row, "target_id": thing.entity_id, "slots": slots}
    return {}


_DRINKS_IT = re.compile(r"(?:i |we )?(?:have a |take a )?(?:long )?drink(?: my fill| deeply| (?:some |the )?water| (?:some )?(?:of|from) (?:it|the (?:water)?skin))?$", re.IGNORECASE)
_WITH_IT = re.compile(r"\b(?:and|then)\s+((?:(?!\b(?:and|then)\b).)*\b(?:it|them)\b.*)$", re.IGNORECASE)  # "... and put it on"


def _once_taken(raw: str, decided: ModelReading, text: str) -> dict[str, Any]:
    """What the line does with a thing it had to pick up first (``intent_lists.taken_first``), in its words, or {}."""
    first = next(iter(_parse(raw)[0]), {})
    if decided.reading is None or decided.reading.family != "take" or _s(first.get("family")) in {"", "take", "steal"} or (
            _s(first.get("target_id")) != decided.reading.target_id):
        return {}
    said = _WITH_IT.search(text)
    return {**first, "said": said[1] if said else ""}


_THEN_SLEEPS = re.compile(r"\b(?:and|then)\s+((?:(?!\b(?:and|then)\b).)*\b(?:sleep|go to bed|bed down|turn in|lie down|rest)\b.*)$", re.IGNORECASE)


def _slept_too(raw: str, text: str) -> dict[str, Any]:
    """The sleep a line goes on to from the bed it buys, or {}: "I take a night's lodging and sleep until I am rested"
    was read as one or the other, the bed was paid for, and nothing was said of the sleep."""
    rows, said = _parse(raw)[0][:2], _THEN_SLEEPS.search(text)
    if said is None or [_s(row.get("family")) for row in rows] != ["buy", "rest"] or any(row.get("asks") for row in rows):
        return {}
    return {**rows[1], "said": said[1]}


def _hired_with_it(decided: ModelReading, second: IntentCandidate, simulation: Mapping[str, Any]) -> bool:
    """Whether the act is somebody's wage paid and the next their coming along: who is hired comes."""
    act = decided.reading
    if act is None or (act.family, act.target_kind, second.family) != ("pay", "ask", "party") or second.slots != ReadingSlots():
        return False
    wage = ask(simulation, act.target_id or "")
    return wage.get("kind") == "recruit" and wage.get("npc_id") == second.target_id


def _words(said: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", said.casefold())


def in_its_words(said: str, text: str) -> str:
    """The line's own words for the second act; "" when they aren't the line's, or are all of it."""
    said = " ".join(said.split()).strip(" .,;!?\"'")
    theirs, line = _words(said), _words(text)
    if not theirs or len(theirs) >= len(line) or len(said) > SAID:
        return ""
    return said if f" {' '.join(theirs)} " in f" {' '.join(line)} " else ""


def with_second(decided: ModelReading, raw: str, scene: SceneView, text: str,
                places: Mapping[str, str] | None = None, simulation: Mapping[str, Any] | None = None) -> ModelReading:
    """What was decided of a line, with the acts the model marked after its first (``left``, two at most). Nothing is
    added when it marked none, or was unsure of them. ``places``: what an order to hold may name (``places_to_hold``);
    ``simulation`` has the world's coin words."""
    marks, places = marked(raw), places or {}
    decided = _with_next(decided, marks[0] if marks else {}, raw, scene, text, places, simulation or {})
    for row in marks[1:]:
        decided = _with_another(decided, row, scene, text, places)
    return _with_a_third_ware(decided, scene, text)


def _with_another(decided: ModelReading, row: dict[str, Any], scene: SceneView, text: str, places: Mapping[str, str]) -> ModelReading:
    """A mark after the first: kept where it is an act of its own, by its words where it isn't here to be done yet."""
    if decided.unavailable or decided.nothing_to_give or len(decided.left) >= LEFT_MOST:
        return decided
    reading = _to_come(row, scene, text, places)
    said = in_its_words(_s(row.get("said")), text)
    before = [decided.reading, *(act.reading for act in decided.left)]
    if reading is None:
        if not said or _s(row.get("family")) not in FAMILIES or any(act.said == said for act in decided.left):
            return decided
    elif reading.asks and reading.family not in ASKING or any(_same(one, reading) for one in before) or (
            reading.family == "talk" and any(one is not None and (one.family, one.target_id) == ("talk", reading.target_id) for one in before)
            and not reading.slots.romance):
        return decided
    return replace(decided, left=(*decided.left, ActToCome(said or (command_for(reading, scene) if reading is not None else ""), reading)))


def _with_a_third_ware(decided: ModelReading, scene: SceneView, text: str) -> ModelReading:
    """The third of three wares bought in one line ("a stew, an ale and a loaf"), when two were read."""
    acts = [decided.reading, *(act.reading for act in decided.left)]
    if len(acts) != 2 or any(act is None or act.family != "buy" for act in acts):
        return decided
    wares = [ware for act in acts if act is not None and (ware := scene.entity(act.target_id or "")) is not None]
    row = _listed_after({"confidence": 1.0}, wares, scene, text) if len(wares) == 2 and lists_both(text) else {}
    third = next(iter(valid_readings([row], scene)), None) if row else None
    return decided if third is None else replace(decided, left=(*decided.left, ActToCome(command_for(third, scene), third)))


def _with_next(decided: ModelReading, row: dict[str, Any], raw: str, scene: SceneView, text: str,
               places: Mapping[str, str], simulation: Mapping[str, Any]) -> ModelReading:
    """What was decided, with the act that comes after it, or with the two made one where they are one deed."""
    if not row or row.get("family") == "use_item" and _HAS_IT.search(_s(row.get("said"))):
        # "a stew and an ale, and eat and drink them": what is left is the ale, for a counter's food is eaten as it's bought
        row = _bought_too(raw, scene, text) or row or _once_taken(raw, decided, text) or _carried_too(raw, scene, text) \
            or _slept_too(raw, text)
    if not row or decided.unavailable or decided.nothing_to_give:
        return decided
    second = _to_come(row, scene, text, places)
    if second is not None and second.asks and second.family not in ASKING:
        return decided  # asked about, not done
    if second is not None and _hired_with_it(decided, second, simulation):
        return decided
    said = in_its_words(_s(row.get("said")), text)
    if decided.reading is not None and decided.reading.slots.provision == "fill" and _DRINKS_IT.match(said):
        return decided  # "I fill my waterskin and drink": who fills it at the water drinks there
    if second is None:  # not here to do it with yet ("I buy a stew and eat it"): its words, read anew when it is pressed
        return replace(decided, left=(ActToCome(said),)) if said and _s(row.get("family")) in FAMILIES else decided
    first = next(iter(valid_readings([_with_ids(one, scene, text) for one in _parse(raw)[0][:1]], scene, places=places)), None)
    if decided.between and any(_same(one, second) for one in decided.between):
        rest = [one for one in decided.between if not _same(one, second)]  # the two acts, and no doubt between them
        decided = replace(decided, between=tuple(rest) if len(rest) > 1 else None, reading=rest[0] if len(rest) == 1 else None)
    both = [replace(one, confidence=1.0) for one in (first, second) if one is not None]
    if (traded := swap(simulation, both, text, scene)) is not None:
        return replace(decided, reading=traded, between=None)  # a thing for a thing is one deal
    if len(both) == 2 and len(walked := on_the_way(both, text, sure=SURE)) == 1 and decided.reading is not None:
        return replace(decided, reading=walked[0])  # the pack is eaten and drunk from on the walk
    if _handed_with_a_word(decided.reading, second, text):
        return replace(decided, reading=second, between=None)
    left = left_of(decided.reading, first, second)
    if left is None:
        return decided
    return replace(decided, left=(ActToCome(said if left is second and said else command_for(left, scene), left),))


def _handed_with_a_word(said: IntentCandidate | None, handed: IntentCandidate, text: str) -> bool:
    """Whether the talk is only what is said while a thing or coin is handed to that same person: the giving is the act.
    "I apologise to Kerrow and give him six copper back" was answered as a talk, with the coins told as pocketed and
    still in the hero's purse. A talk that asks, or that a rule takes up, stays the turn's."""
    if said is None or said.family != "talk" or said.asks or handed.asks or "?" in text or not said.target_id:
        return False
    talk = said.slots
    if talk.topics or talk.step or talk.pledge or talk.given_name or talk.romance:
        return False
    return (handed.second_target_id if handed.family == "give" else handed.target_id) == said.target_id and (
        handed.family == "give" or handed.family == "lend" and handed.slots.finance in {"give", "lend", "repay"})


def _same(one: IntentCandidate | None, other: IntentCandidate | None) -> bool:
    return one is not None and other is not None and (
        one.family, one.target_id or "", one.second_target_id or "", one.reason, one.slots) == (
        other.family, other.target_id or "", other.second_target_id or "", other.reason, other.slots)


def left_of(decided: IntentCandidate | None, first: IntentCandidate | None, second: IntentCandidate | None,
            ) -> IntentCandidate | None:
    """What of the two is left when ``decided`` is the act the turn does; ``None`` when it did the two as one."""
    if second is None or _same(decided, first) and _same(first, second):
        return None
    if first is not None and first.family == second.family == "talk" and first.target_id == second.target_id and not (
            first.slots.romance or second.slots.romance):
        return None  # "I hug her and ask what she needs": the one reply answers all that is said to them
    if decided is None:
        return second
    if decided.slots.step and (second.family, second.target_id) == ("talk", decided.target_id) and first is not None and first.family == "attempt":
        return None  # "I sign the slate and ask Hesk about the boy": a story's way in its own words, done as a whole
    water = {"fill", "forage_water"}
    if decided.slots.provision in water and second.family == "provision" and second.slots.provision in water:
        return None  # "I fill my waterskin and drink": who fills it at the water drinks there, and who finds water fills it
    if decided.slots.swap or second.target_id and second.target_id in {item for item, _ in decided.slots.also}:
        return None  # a thing given for another, or taken up along with it: both are done
    if _same(decided, second) or first is not None and decided.family == second.family != first.family:
        return first  # the turn does the one said last: "I take the bed" is what is left of it
    return second


def carried(planned: PlannedAction, action: Mapping[str, Any], scene: SceneView) -> PlannedAction:
    """The plan of a card the player rolls for, with the other acts its line had (no turn was taken when it was offered,
    so the campaign doesn't have them yet). What a client sends is checked: only a reading the scene can take is kept,
    and only so many words."""
    kept = []
    for row in _l(action.get("left"))[:LEFT_MOST]:
        said, act = " ".join(_s(_d(row).get("said")).split())[:SAID], _d(_d(row).get("action"))
        reading = next(iter(valid_readings([{**act, "confidence": 1.0}], scene)), None) if act else None
        if said:
            kept.append(StillToDo(said=said, action=card_action(reading) if reading is not None else {}))
    return planned.model_copy(update={"left": tuple(kept)}) if kept else planned


def with_left(action: Mapping[str, Any], planned: PlannedAction) -> dict[str, Any]:
    """A card's action, carrying the other acts of the line it rolls for."""
    return {**action, **({"left": [act.model_dump(mode="json") for act in planned.left]} if planned.left else {})}


def _ate(applied: Sequence[Any]) -> bool:
    """Whether what the line did was eating or drinking; what was had unasked, from need, is no answer to it."""
    return any(isinstance(change, NeedsChanged) and (change.food_id or (change.thirst < 0 and change.by != "pack"))
               for change in applied)


def _fed_who(document: Mapping[str, Any], said: str, applied: Sequence[Any]) -> bool:
    """Whether the companion the words name had what was bought at the counter."""
    people = _d(_d(_sections.world_model_of(_d(_sections.simulation_state_of(document)))).get("npcs"))
    fed = {change.npc_id for change in applied if isinstance(change, MemberNeedsChanged) and change.by != "pack"
           and min(change.hunger, change.thirst) < 0}
    words = {*_words(said)}
    return any(len(word) > 2 and word in words for who in fed for word in _words(_s(_d(people.get(who)).get("name"))))


def _put_on(act: StillToDo, applied: Sequence[Any]) -> StillToDo:
    """"... and take it in hand", of what the turn put in the pack: which thing it is, known only once it was bought."""
    if act.action or not _PUTS_IT_ON.search(act.said):
        return act
    got = {change.item_id for change in applied if isinstance(change, ItemAdded) and change.gear}
    if len(got) != 1:
        return act
    return act.model_copy(update={"action": card_action(IntentCandidate(
        family="equip", target_id=got.pop(), target_kind="item", confidence=1.0, reason="card", slots=ReadingSlots()))})


def _asked_with_it(planned: PlannedAction, act: StillToDo, applied: Sequence[Any]) -> bool:
    """Whether what is left is said to the one the act was done with, and that act did a quest's step: what they made
    of it is told with the step."""
    return _s(act.action.get("family")) in {"talk", "check"} and _s(act.action.get("target_id")) in {
        planned.target_id, planned.second_target_id} and any(isinstance(change, QuestStepCompleted) for change in applied)


def _done_with_a_step(document: Mapping[str, Any], act: StillToDo, applied: Sequence[Any]) -> bool:
    """Whether what is left is the very way a quest's step was just done by: "I go to the raft and read the seal-book",
    of a step that coming to the raft does and tells."""
    said, quests = content(act.said), {
        quest_id_of(row): row for row in quest_rows(_d(_sections.simulation_state_of(document)))}
    for change in applied if len(said) > 1 else ():
        if isinstance(change, QuestStepCompleted):
            steps = _l(_d(quests.get(change.quest_id)).get("steps"))
            step = _d(steps[change.stage - 1]) if change.stage <= len(steps) else {}
            ways = _l(step.get("any_of"))
            way = _d(ways[change.branch]) if change.branch is not None and change.branch < len(ways) else step
            if said <= content(_s(way.get("label"))):
                return True
    return False


def still_left(document: Mapping[str, Any], planned: PlannedAction, *, refused: bool, applied: Sequence[Any],
               ) -> tuple[StillToDo, ...]:
    """What the line asks for that its first act didn't do on the way."""
    left = planned.left if refused else tuple(_put_on(act, applied) for act in planned.left)
    return tuple(act for act in left if refused or not (
        _done_with_a_step(document, act, applied)
        # "I buy the stew and eat it": what a counter serves is eaten there; "... and hand the other to Ysolde": she had it
        or planned.mechanic == "trade" and (_HAS_IT.search(act.said) and _ate(applied)
                                         or _HANDS_IT.search(act.said) and _fed_who(document, act.said, applied))
        # "I give Oriel the book and ask her to call the cart back": the step says she did
        or planned.mechanic in {"give", "talk"} and _asked_with_it(planned, act, applied)))


__all__ = ["SURE", "carried", "home_already", "in_its_words", "left_of", "marked", "still_left", "with_left", "with_second"]
