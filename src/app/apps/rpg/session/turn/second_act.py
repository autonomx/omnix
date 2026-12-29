"""The second act of a line that has two (improvements-after-vesper-9.md, section 1): a turn does one thing, so what is
left is said ("Not done yet: ...") and offered as one press, never dropped in silence.

The intent call marks it beside its readings (``then``). Code decides what the mark is worth: only one it is sure of is
spoken of, and never one that is the act the turn did. With no such mark nothing is said of a second act, but for two
wares bought in one line, which the model marks as none (``_bought_too``)."""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import MemberNeedsChanged, NeedsChanged, QuestStepCompleted
from app.apps.rpg.narration.presentation.outcome_facts import Suggestion
from app.apps.rpg.rules.economy.property import home_market
from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneEntity, SceneView
from app.apps.rpg.session.turn.intent_asked import ASKING, on_the_way
from app.apps.rpg.session.turn.intent_deals import swap
from app.apps.rpg.session.turn.intent_lists import lists_both
from app.apps.rpg.session.turn.intent_prompt import FAMILIES
from app.apps.rpg.session.turn.intent_rows import _parse, _with_ids, valid_readings
from app.apps.rpg.session.turn.intent_scene import _MY_HOME, _towns_named
from app.apps.rpg.session.turn.planning import PlannedAction, plan_action
from app.apps.rpg.session.turn.player_text import card_action, command_for
from app.apps.rpg.session.turn.scene import scene_of
from app.apps.rpg.session.turn.suggestions import dealt

if TYPE_CHECKING:
    from app.apps.rpg.session.turn.intent_line import ModelReading

logger = logging.getLogger(__name__)

SURE = 0.6  # a mark below this is not spoken of (a correct one of talk is often only 0.7; no false one was under 0.8)
LISTED = 0.5  # enough for the second of two purchases the line names both of: the model shares its sureness out
SAID = 160  # how much of the line's words for it is kept
_AND = re.compile(r",|&|\b(?:and|as well as|along with|together with)\b", re.I)  # what a list's next thing stands after
_COUNTS = frozenset({"a", "an", "the", "some", "another", "one", "two", "three", "four", "five", "six", "also", "then"})
_FOR_ALL = re.compile(r"\b(?:each|all) of us\b|\bfor (?:the \w+ of |both of |all of )?us\b|\bfor every(?:one|body)\b", re.I)
_MINE = frozenset({"my", "our", "her", "his", "their", "its"})
_HAS_IT = re.compile(r"\b(?:eat|drink (?:it|them|up)|finish|devour|have (?:it|them)|tuck in)\b", re.I)  # had where it was bought
_HANDS_IT = re.compile(r"\b(?:hand|give|pass|offer|share|treat)\b", re.I)
# Acts whose rule can be asked, with no model's call and nothing kept, whether they could be done as things stand.
_ASKED_FIRST = frozenset({"attack", "flee", "defend", "rest", "wait", "buy", "sell", "take", "drop", "equip", "unequip",
                          "use_item", "order", "provision", "ability"})


def marked(raw: str) -> dict[str, Any]:
    """The second act as the model marked it, or {}: with a family, sure enough, and done rather than asked about."""
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    try:
        then = _d(_d(json.loads(match.group(0))).get("then")) if match else {}
        sure = float(then.get("confidence") or 0) >= SURE
    except (json.JSONDecodeError, TypeError, ValueError):
        return {}
    return then if sure and _s(then.get("family")) not in {"", "attempt"} else {}


def home_already(raw: str, simulation: Mapping[str, Any], scene: SceneView, text: str) -> str:
    """The model's answer, with a going home made nothing where the hero's own room or house is in the town they stand
    in: "We go home and I sleep until morning" was told that no such place is known, and the night was not slept."""
    from app.apps.rpg.rules.economy.market_trade import market_here

    then, first = marked(raw), next(iter(_parse(raw)[0]), {})
    town = home_market(simulation) if then and _MY_HOME.search(text) and not _towns_named(simulation, text) else ""
    if not town or town != market_here(simulation) or first.get("asks") or _s(first.get("family")) != "move" or _s(first.get("target_id")):
        return raw
    return json.dumps({"readings": [then], "then": {}, "question": ""})


def _bought_too(raw: str, scene: SceneView, text: str) -> dict[str, Any]:
    """The second purchase of a line that lists two wares ("a hot meal and a drink"), or {}: the meal was served, and
    nothing was said of the drink. The model reads the two as two purchases, or reads only the first. Each is named in
    the line by a word the other's name has not, so one ware that two of the counters sell is no pair."""
    rows = [row for row in _parse(raw)[0][:2] if _s(row.get("family")) == "buy" and not row.get("asks")]
    first = scene.entity(_s(rows[0].get("target_id"))) if rows else None
    if first is None or not lists_both(text):
        return {}
    if len(rows) < 2:
        return _for_as_many(_listed_after(rows[0], first, scene, text), rows[0], text)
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


def _listed_after(row: Mapping[str, Any], first: SceneEntity, scene: SceneView, text: str) -> dict[str, Any]:
    """The purchase of the ware the line names straight after its "and", when the model read only the first of the two:
    one sold here, the first's own seller's before another's."""
    bought = set(_words(" ".join(first.names)))
    seller = first.entity_id.rpartition(":")[0]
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
    """What was decided of a line, with the second act the model marked in it (``then``, and its words). Nothing is
    added when it marked none, or was unsure of it. ``places``: what an order to hold may name (``places_to_hold``);
    ``simulation`` has the world's coin words."""
    row, places = marked(raw), places or {}
    if not row or row.get("family") == "use_item" and _HAS_IT.search(_s(row.get("said"))):
        # "a stew and an ale, and eat and drink them": what is left is the ale, for a counter's food is eaten as it's bought
        row = _bought_too(raw, scene, text) or row or _once_taken(raw, decided, text) or _carried_too(raw, scene, text)
    if not row or decided.unavailable or decided.nothing_to_give:
        return decided
    second = next(iter(valid_readings([_with_ids(row, scene, text)], scene, places=places)), None)
    if second is not None and second.asks and second.family not in ASKING:
        return decided  # asked about, not done
    said = in_its_words(_s(row.get("said")), text)
    if decided.reading is not None and decided.reading.slots.provision == "fill" and _DRINKS_IT.match(said):
        return decided  # "I fill my waterskin and drink": who fills it at the water drinks there
    if second is None:  # not here to do it with yet ("I buy a stew and eat it"): its words, read anew when it is pressed
        return replace(decided, then_said=said) if said and _s(row.get("family")) in FAMILIES else decided
    first = next(iter(valid_readings([_with_ids(one, scene, text) for one in _parse(raw)[0][:1]], scene, places=places)), None)
    if decided.between and any(_same(one, second) for one in decided.between):
        rest = [one for one in decided.between if not _same(one, second)]  # the two acts, and no doubt between them
        decided = replace(decided, between=tuple(rest) if len(rest) > 1 else None, reading=rest[0] if len(rest) == 1 else None)
    both = [replace(one, confidence=1.0) for one in (first, second) if one is not None]
    if (traded := swap(simulation or {}, both, text, scene)) is not None:
        return replace(decided, reading=traded, between=None)  # a thing for a thing is one deal
    if len(both) == 2 and len(walked := on_the_way(both, text, sure=SURE)) == 1 and decided.reading is not None:
        return replace(decided, reading=walked[0])  # the pack is eaten and drunk from on the walk
    if _handed_with_a_word(decided.reading, second, text):
        return replace(decided, reading=second, between=None)
    left = left_of(decided.reading, first, second)
    if left is None:
        return decided
    return replace(decided, then=left, then_said=said if left is second and said else command_for(left, scene))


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
    """The plan of a card that answers a question, with the second act its line had. What a client sends is checked:
    only a reading the scene can take is kept, and only so many words."""
    from app.apps.rpg.session.turn.intent import valid_readings

    then = _d(action.get("then"))
    said = " ".join(_s(then.get("said")).split())[:SAID]
    if not said:
        return planned
    kept = valid_readings([{**_d(then.get("action")), "confidence": 1.0}], scene) if then.get("action") else []
    return planned.model_copy(update={"then": card_action(kept[0]) if kept else {}, "then_said": said})


def with_then(action: Mapping[str, Any], planned: PlannedAction) -> dict[str, Any]:
    """A card's action, carrying the second act of the line it answers for."""
    return {**action, **({"then": {"action": dict(planned.then), "said": planned.then_said}} if planned.then_said else {})}


def _ate(applied: list[Any]) -> bool:
    return any(isinstance(change, NeedsChanged) and (change.food_id or change.thirst < 0) for change in applied)


def _fed_who(document: Mapping[str, Any], said: str, applied: list[Any]) -> bool:
    """Whether the companion the words name had what was bought at the counter."""
    people = _d(_d(_sections.world_model_of(_d(_sections.simulation_state_of(document)))).get("npcs"))
    fed = {change.npc_id for change in applied if isinstance(change, MemberNeedsChanged) and min(change.hunger, change.thirst) < 0}
    words = {*_words(said)}
    return any(len(word) > 2 and word in words for who in fed for word in _words(_s(_d(people.get(who)).get("name"))))


def _asked_with_it(planned: PlannedAction, applied: list[Any]) -> bool:
    """Whether what is left is said to the one the act was done with, and that act did a quest's step: what they made
    of it is told with the step."""
    return _s(planned.then.get("family")) in {"talk", "check"} and _s(planned.then.get("target_id")) in {
        planned.target_id, planned.second_target_id} and any(isinstance(change, QuestStepCompleted) for change in applied)


def said_of_it(document: Mapping[str, Any], planned: PlannedAction, *, refused: bool, applied: list[Any],
               presentation: dict[str, Any], resolve: Callable[[PlannedAction, Mapping[str, Any], str], Any],
               ) -> tuple[list[str], dict[str, Any]]:
    """The line that says what of the player's words is not done, and what the turn offers with it first."""
    said = planned.then_said
    if not said:
        return [], presentation
    if not refused and planned.mechanic == "trade" and _HAS_IT.search(said) and _ate(applied):
        return [], presentation  # "I buy the stew and eat it": what a counter serves is eaten there
    if not refused and planned.mechanic == "trade" and _HANDS_IT.search(said) and _fed_who(document, said, applied):
        return [], presentation  # "I buy two bowls, and hand the other to Ysolde": she has eaten it
    if not refused and planned.mechanic in {"give", "talk"} and _asked_with_it(planned, applied):
        return [], presentation  # "I give Oriel the book and ask her to call the cart back": the step says she did
    asked = planned.mechanic == "clarify"
    lines = [f'{"Not tried" if refused else "Not done yet"}: "{said}".']
    choices = [{**row, "action": with_then(row["action"], planned)} if row.get("action") else row
               for row in presentation.get("choices") or []]
    if asked:
        return lines, {**presentation, "choices": choices}
    offer = _offer(document, planned, refused=refused, resolve=resolve)
    if offer is None:
        return lines, {**presentation, "choices": choices}
    if choices:  # the answers to a question of the first act's are what the play screen shows: it stands after them
        return lines, {**presentation, "choices": [*choices, offer]}
    return lines, {**presentation, "suggestions": [offer, *(
        row for row in presentation.get("suggestions") or [] if row.get("action") != offer.get("action"))]}


def _offer(document: Mapping[str, Any], planned: PlannedAction, *, refused: bool,
           resolve: Callable[[PlannedAction, Mapping[str, Any], str], Any]) -> dict[str, Any] | None:
    """The second act as one press where the hero now stands. After a first act that was refused, only what can be done
    alone. One whose target isn't in the scene the first act led to is offered as its own words, read anew."""
    from app.apps.rpg.session.turn.intent import valid_readings

    said = planned.then_said
    label = said[:1].upper() + said[1:]
    readings = valid_readings([{**planned.then, "confidence": 1.0}], scene_of(document)) if planned.then else []
    fighting = _d(_sections.combat_state_of(_d(_sections.simulation_state_of(document)))).get("active") is True
    plan = plan_action(replace(readings[0], reason=readings[0].reason if readings[0].family == "check" else "card"),
                       fighting=fighting) if readings else None
    if plan is not None and plan.reason == "busy":
        return None  # not while the fight goes on
    if plan is None:
        return None if refused or fighting else dealt(document, [Suggestion(label=label, command=said)])[0]
    if refused and planned.then.get("family") in _ASKED_FIRST:
        try:
            alone = resolve(plan, document, said)
        except Exception:  # an offer is never worth the turn
            logger.warning("rpg_second_act_not_offered", exc_info=True)
            return None
        if alone is None or alone.refused:
            return None
    return dealt(document, [Suggestion(label=label, command=said, action=dict(planned.then))])[0]


__all__ = ["SURE", "carried", "home_already", "in_its_words", "left_of", "marked", "said_of_it", "with_second", "with_then"]
