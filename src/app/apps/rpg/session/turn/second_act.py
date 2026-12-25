"""The second act of a line that has two (improvements-after-vesper-9.md, section 1): a turn does one thing, so what is
left is said ("Not done yet: ...") and offered as one press, never dropped in silence.

The intent call marks it beside its readings (``then``). Code decides what the mark is worth: only one it is sure of is
spoken of, and never one that is the act the turn did. With no such mark nothing is said of a second act."""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import NeedsChanged
from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneView
from app.apps.rpg.session.turn.planning import PlannedAction, plan_action

if TYPE_CHECKING:
    from app.apps.rpg.session.turn.intent_line import ModelReading

logger = logging.getLogger(__name__)

SURE = 0.6  # a mark below this is not spoken of (a correct one of talk is often only 0.7; no false one was under 0.8)
SAID = 160  # how much of the line's words for it is kept
_EATS_IT = re.compile(r"\b(?:eat|finish|devour|have it|tuck in)\b", re.I)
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
    from app.apps.rpg.session.turn.intent_prompt import FAMILIES
    from app.apps.rpg.session.turn.intent_rows import _parse, _with_ids, valid_readings
    from app.apps.rpg.session.turn.intent_asked import ASKING, on_the_way
    from app.apps.rpg.session.turn.intent_deals import swap
    from app.apps.rpg.session.turn.player_text import command_for

    row, places = marked(raw), places or {}
    if not row or decided.unavailable or decided.nothing_to_give:
        return decided
    second = next(iter(valid_readings([_with_ids(row, scene, text)], scene, places=places)), None)
    if second is not None and second.asks and second.family not in ASKING:
        return decided  # asked about, not done
    said = in_its_words(_s(row.get("said")), text)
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
    left = left_of(decided.reading, first, second)
    if left is None:
        return decided
    return replace(decided, then=left, then_said=said if left is second and said else command_for(left, scene))


def _same(one: IntentCandidate | None, other: IntentCandidate | None) -> bool:
    return one is not None and other is not None and (
        one.family, one.target_id or "", one.second_target_id or "", one.reason, one.slots) == (
        other.family, other.target_id or "", other.second_target_id or "", other.reason, other.slots)


def left_of(decided: IntentCandidate | None, first: IntentCandidate | None, second: IntentCandidate | None,
            ) -> IntentCandidate | None:
    """What of the two is left when ``decided`` is the act the turn does; ``None`` when it did the two as one."""
    if second is None or _same(decided, first) and _same(first, second):
        return None
    if decided is None:
        return second
    if decided.slots.swap or second.target_id and second.target_id in {item for item, _ in decided.slots.also}:
        return None  # a thing given for another, or taken up along with it: both are done
    if _same(decided, second) or first is not None and decided.family == second.family != first.family:
        return first  # the turn does the one said last: "I take the bed" is what is left of it
    return second


def carried(planned: PlannedAction, action: Mapping[str, Any], scene: SceneView) -> PlannedAction:
    """The plan of a card that answers a question, with the second act its line had. What a client sends is checked:
    only a reading the scene can take is kept, and only so many words."""
    from app.apps.rpg.session.turn.intent import valid_readings
    from app.apps.rpg.session.turn.player_text import card_action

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
    return any(isinstance(change, NeedsChanged) and change.food_id for change in applied)


def said_of_it(document: Mapping[str, Any], planned: PlannedAction, *, refused: bool, applied: list[Any],
               presentation: dict[str, Any], resolve: Callable[[PlannedAction, Mapping[str, Any], str], Any],
               ) -> tuple[list[str], dict[str, Any]]:
    """The line that says what of the player's words is not done, and what the turn offers with it first."""
    said = planned.then_said
    if not said:
        return [], presentation
    if not refused and planned.mechanic == "trade" and _EATS_IT.search(said) and _ate(applied):
        return [], presentation  # "I buy the stew and eat it": what a counter serves is eaten there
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
    from app.apps.rpg.narration.presentation.outcome_facts import Suggestion
    from app.apps.rpg.session.turn.intent import valid_readings
    from app.apps.rpg.session.turn.scene import scene_of
    from app.apps.rpg.session.turn.suggestions import dealt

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


__all__ = ["SURE", "carried", "in_its_words", "left_of", "marked", "said_of_it", "with_second", "with_then"]
