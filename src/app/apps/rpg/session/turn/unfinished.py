"""What is still waiting on the player when a turn ends: the question the game asked, and the acts of a line this turn
didn't do (docs/rpg/design/after-hollowmere-plan.md, section 1).

``at_the_end`` runs once at the end of every turn of the hero's. It keeps the question the turn asked, or closes the one
that was open; it keeps what the line still asks for, crosses off what was done, and offers the next act by one press. A
question goes before waiting acts: they are offered again when it is closed. An answer is matched in ``answering.py``."""
from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ActsDropped, ActsLeft, QuestionAsked, QuestionClosed, StateChange
from app.apps.rpg.foundation.state.changes_unfinished import ACTS_KEPT, ActLeft, QuestionChoice, WAIT_TURNS
from app.apps.rpg.rules.intent.reading import IntentCandidate
from app.apps.rpg.rules.mechanics import MECHANICS
from app.apps.rpg.session.turn.intent_rows import valid_readings
from app.apps.rpg.session.turn.naming import words_of
from app.apps.rpg.session.turn.planning import plan_action, PlannedAction, StillToDo
from app.apps.rpg.session.turn.player_text import card_action
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.resolved import Resolution
from app.apps.rpg.session.turn.scene import fighters, scene_of
from app.apps.rpg.session.turn.suggestions import dealt, Suggestion
from app.apps.rpg.session.turn.waiting import (
    acts_waiting, agrees, content, offered_at, open_question, same_act,
)

logger = logging.getLogger(__name__)

JOURNEY_MINUTES = 30  # a road this long is a journey; a shorter way is a walk through the town
# Acts a rule can turn down whole: offered after a refusal only when they would be done.
_Closed = Literal["", "answered", "left", "fight", "gone", "late"]  # why a question is no more
_ASKED_FIRST = frozenset({"attack", "flee", "defend", "rest", "wait", "buy", "sell", "take", "drop", "equip", "unequip",
                          "use_item", "order", "provision", "ability"})


@dataclass(frozen=True)
class Ended:
    """What waits after the turn (``changes``), what is said of it beside the story, and what the play screen offers."""

    changes: list[StateChange] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)
    offers: dict[str, Any] = field(default_factory=dict)


def readable(document: Mapping[str, Any], action: Mapping[str, Any]) -> tuple[IntentCandidate, PlannedAction] | None:
    """The act as it can be done now, read against the world as it is: ``None`` when it can't."""
    if not action:
        return None
    simulation = _d(_sections.simulation_state_of(document))
    readings = valid_readings([{**action, "confidence": 1.0}], scene_of(document), fighters=fighters(simulation))
    if not readings:
        return None
    reading = replace(readings[0], reason=readings[0].reason if readings[0].family == "check" else "card")
    planned = plan_action(reading, fighting=_fighting(simulation))
    return (reading, planned) if planned is not None and planned.reason != "busy" else None


def _fighting(simulation: Mapping[str, Any]) -> bool:
    return _d(_sections.combat_state_of(simulation)).get("active") is True


def _here(document: Mapping[str, Any]) -> str:
    return _s(_d(_sections.player_state_of(_d(_sections.simulation_state_of(document)))).get("location_id"))


def at_the_end(before: Mapping[str, Any], document: Mapping[str, Any], *, planned: PlannedAction, reading: IntentCandidate,
               resolution: Resolution, said: str, left: Sequence[StillToDo], offers: Mapping[str, Any]) -> Ended:
    """What waits on the player after the turn. ``before``: the campaign the turn started from; ``document``: as it
    leaves it. ``left``: what the line asks for beyond this turn's act (``second_act.still_left``). ``offers``: what the
    play screen offers after it."""
    turn = _sections.turn_count_of(document)
    if not MECHANICS[planned.mechanic].in_the_world and planned.mechanic != "clarify":
        return _after_the_screen(document, planned, offers)
    done = {**card_action(reading), "place": planned.target_id}
    asked = _asked(document, planned, resolution, offers, said, turn)
    question = open_question(before)
    waiting = _Waiting(before, document, planned, resolution, done, said, turn)
    shut = "" if asked is not None or not question else _closed_by(before, document, question, planned, done,
                                                                   "" if waiting.crossed else said, turn)
    changes: list[StateChange] = [asked] if asked is not None else [QuestionClosed(why=shut)] if shut != "" else []

    waiting.keep(left, answering=shut == "answered", line_turn=int(question.get("turn") or 0))
    told_again = bool(shut) or waiting.crossed or bool(left) or (
        "card" in {planned.reason, reading.reason} and waiting.offered == turn - 1 and planned.mechanic != "clarify")
    changes += waiting.changes(offered_now=told_again and asked is None)
    notices, shown = [f'Let go: "{act.said}".' for act in waiting.gone], dict(offers)
    if waiting.acts and (told_again or asked is not None and left):
        refused = resolution.refused and bool(left)
        word = "Not tried" if refused else "Not done yet"
        notices += [f'{word}: "{act.said}".' for act in waiting.acts]
        open_still = asked is not None or bool(question and not shut)
        offer = None if open_still else _offer(document, waiting.acts[0], refused=resolution.refused)
        if offer is not None:
            shown = _with_offer(shown, offer)
    return Ended(changes, notices, shown)


def _after_the_screen(document: Mapping[str, Any], planned: PlannedAction, offers: Mapping[str, Any]) -> Ended:
    """What the player does with the play screen (a hotbar slot, a setting) changes nothing that waits. Once a question is
    let go of, the acts behind it are offered again."""
    acts = acts_waiting(document) if planned.mechanic == "set_aside" else []
    if not acts:
        return Ended(offers=dict(offers))
    offer = _offer(document, acts[0], refused=False)
    return Ended(notices=[f'Not done yet: "{act.said}".' for act in acts],
                 offers=_with_offer(dict(offers), offer) if offer else dict(offers))


def _asked(document: Mapping[str, Any], planned: PlannedAction, resolution: Resolution, offers: Mapping[str, Any],
           said: str, turn: int) -> QuestionAsked | None:
    """The question this turn asked: the game's own about the line, or a rule's before it acts."""
    rows = [_d(row) for row in _l(offers.get("choices"))]
    if planned.mechanic == "clarify":
        question = planned.question.strip()
        if not question.endswith("?"):
            return None
        told: list[str] = []
        if planned.reason == "unclear" and not planned.options:  # its cards are whoever stands here, and no answer to it
            rows = []
    elif resolution.refused and rows and (any("?" in line for line in resolution.lines) or any(
            agrees(row) or _d(row.get("action")).get("family") != "move" for row in rows)):  # "go to where one is" asks nothing
        question, told = " ".join(resolution.lines).strip(), list(resolution.lines)
    else:
        return None
    if not question:
        return None
    return QuestionAsked(question=question, line=said, place_id=_here(document), turn=turn,
                         reason=planned.reason or planned.mechanic, told=tuple(told), choices=tuple(
        QuestionChoice(label=_s(row.get("label")) or _s(row.get("command")), command=_s(row.get("command")),
                       action={key: value for key, value in _d(row.get("action")).items() if key != "offered_turn"})
        for row in rows if (row.get("label") or row.get("command")) and _can_be_kept(document, _d(row.get("action")))))


def _can_be_kept(document: Mapping[str, Any], action: Mapping[str, Any]) -> bool:
    """A choice is kept as a plan or not at all: a mechanic of the game, aimed at something that is there."""
    return action.get("family") == "spare" or readable(document, action) is not None


def _closed_by(before: Mapping[str, Any], document: Mapping[str, Any], question: Mapping[str, Any], planned: PlannedAction,
               done: Mapping[str, Any], said: str, turn: int) -> _Closed:
    """Why the open question is no more, or ""."""
    if planned.mechanic != "clarify" and (planned.answers or answers(question, done, said)):
        return "answered"
    if _here(document) != _s(question.get("place_id")):
        return "left"
    now = _d(_sections.simulation_state_of(document))
    if _fighting(now) and not _fighting(_d(_sections.simulation_state_of(before))):
        return "fight"
    if turn - int(question.get("turn") or 0) >= WAIT_TURNS:
        return "late"
    choices = [_d(row) for row in _l(question.get("choices"))]
    if choices and not any(_can_be_kept(document, _d(row.get("action"))) for row in choices):
        return "gone"
    return ""


def answers(question: Mapping[str, Any], done: Mapping[str, Any], said: str) -> bool:
    """Whether what the turn did is one of the question's choices, or, of a question with none, the line it was asked
    about said again in clearer words."""
    choices = [_d(row) for row in _l(question.get("choices"))]
    if choices:
        return any(same_act({**_d(row.get("action")), "slots": {}}, {**done, "slots": {}}) for row in choices)
    first, again = content(_s(question.get("line"))), content(said)
    return bool(first and again) and 2 * len(first & again) >= min(len(first), len(again))


class _Waiting:
    """The acts that wait, as this turn leaves them."""

    def __init__(self, before: Mapping[str, Any], document: Mapping[str, Any], planned: PlannedAction,
                 resolution: Resolution, done: Mapping[str, Any], said: str, turn: int) -> None:
        self.before, self.planned, self.resolution, self.turn = acts_waiting(before), planned, resolution, turn
        self.offered = offered_at(before)
        self.acts, self.why = list(self.before), "done"
        self.gone: list[ActLeft] = []
        self.crossed = False
        did = not resolution.refused and planned.mechanic != "clarify"
        fight = _fighting(_d(_sections.simulation_state_of(document)))
        self.fight = fight and not _fighting(_d(_sections.simulation_state_of(before)))
        mine = next((act for act in self.acts if did and _is_it(act, done, said)), None)
        if mine is not None:
            self.acts.remove(mine)
            self.crossed = True
        self.journey = did and mine is None and planned.mechanic in {"travel", "ride"} and (
            _here(document) != _here(before) and max(resolution.minutes, resolution.stepped) >= JOURNEY_MINUTES)

    def keep(self, left: Sequence[StillToDo], *, answering: bool, line_turn: int) -> None:
        """What the line leaves to do, before what waited already; and what is let go of."""
        if self.journey:  # one that answers the question about the acts' own line is that line's first act
            stay = [act for act in self.acts if answering and act.turn == line_turn]
            self._let_go([act for act in self.acts if act not in stay], "journey")
        elif self.acts and self.turn - self.offered >= WAIT_TURNS:
            self._let_go(self.acts, "late")
        new = [ActLeft(said=act.said, turn=self.turn, action=dict(act.action)) for act in left]
        older = [act for act in self.acts if not any(_same_words(act, one) for one in new)]
        self.acts = [*new, *older]
        if self.fight:
            self._let_go(self.acts, "fight")
        self._let_go(self.acts[ACTS_KEPT:], "late")

    def _let_go(self, acts: Sequence[ActLeft], why: str) -> None:
        if acts:
            self.gone += acts
            self.acts, self.why = [act for act in self.acts if act not in acts], why

    def changes(self, *, offered_now: bool) -> list[StateChange]:
        if not self.acts:
            why: Any = self.why
            return [ActsDropped(why=why)] if self.before else []
        offered = self.turn if offered_now or not self.before else self.offered
        if self.acts == self.before and offered == self.offered:
            return []
        return [ActsLeft(acts=tuple(self.acts), offered=offered)]


def _same_words(one: ActLeft, other: ActLeft) -> bool:
    return words_of(one.said) == words_of(other.said) or bool(one.action) and one.action == other.action


def _is_it(act: ActLeft, done: Mapping[str, Any], said: str) -> bool:
    """Whether what the turn did is an act that waited: its words, or the act itself in others."""
    if content(act.said) and content(act.said) == content(said):
        return True
    if not act.action:
        return bool(content(act.said)) and content(act.said) <= content(said)
    if act.action.get("family") != done.get("family"):
        return False
    target = act.action.get("target_id") or ""
    return not target or target in {done.get("target_id"), done.get("place")}


def _offer(document: Mapping[str, Any], act: ActLeft, *, refused: bool) -> dict[str, Any] | None:
    """The next act as one press, read against the world as it is now. After a refusal it is offered only where it can
    be done without the act that was refused. Its words are sent when it isn't read, to be read then."""
    said, action = act.said, dict(act.action)
    label = said[:1].upper() + said[1:]
    now, fighting = readable(document, action), _fighting(_d(_sections.simulation_state_of(document)))
    if now is None:
        # In a fight an act that isn't the fight's own waits for its end; after a refusal it may hang on what failed.
        return None if refused or fighting else dealt(document, [Suggestion(label=label, command=said)])[0]
    if refused and action.get("family") in _ASKED_FIRST:
        try:
            alone = resolve_turn(now[1], dict(document), said)
        except Exception:
            logger.warning("rpg_act_left_not_offered", exc_info=True)
            return None
        if alone is None or alone.refused:
            return None
    return dealt(document, [Suggestion(label=label, command=said, action=action)])[0]


def _with_offer(shown: dict[str, Any], offer: dict[str, Any]) -> dict[str, Any]:
    if shown.get("choices"):
        return {**shown, "choices": [*shown["choices"], offer]}
    others = [row for row in _l(shown.get("suggestions")) if not offer["action"] or _d(row).get("action") != offer["action"]]
    return {**shown, "suggestions": [offer, *others]}


def waiting_view(session: Mapping[str, Any]) -> dict[str, Any]:
    """What waits, for the strip above the box: the question with its choices, and the acts in their order, each as a
    card that is good now. An act that can't be read as it was is sent in its words."""
    question, acts = open_question(session), acts_waiting(session)
    shown: dict[str, Any] = {}
    if question:
        shown["question"] = {
            "question": _s(question.get("question")), "line": _s(question.get("line")),
            "choices": dealt(session, [Suggestion(label=_s(row.get("label")), command=_s(row.get("command")),
                                                  action=dict(_d(row.get("action"))))
                                       for row in map(_d, _l(question.get("choices")))])}
    if acts:
        shown["acts"] = [{"said": act.said, "card": _card_now(session, act)} for act in acts]
    return shown


def _card_now(session: Mapping[str, Any], act: ActLeft) -> dict[str, Any]:
    now = readable(session, act.action)
    return dealt(session, [Suggestion(label=act.said[:1].upper() + act.said[1:], command=act.said,
                                      action=dict(act.action) if now is not None else {})])[0]


__all__ = ["Ended", "at_the_end", "readable", "waiting_view"]
