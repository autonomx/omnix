"""A line that answers the question the game has open (after-hollowmere-plan.md, 1a).

``in_words`` looks before the intent call: the name of one of the choices, "the first", "yes", "both", "never mind".
What fits two choices is never guessed between: the model is told the question, and says whether the line answers it
(``as_the_model_read``). Either way the choice is played as its card, so the rule looks at the campaign as it is now, and
a yes given turns after the question holds only while the rule still says what it said then (``still_so``)."""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ActsDropped, ActsLeft, QuestionClosed, StateChange
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.session.turn.asked import Act, Answer, Asked, button, noted, Refused
from app.apps.rpg.session.turn.naming import words_of
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.unplayed import not_read
from app.apps.rpg.session.turn.waiting import (
    acts_waiting, agrees, AGREED, content, open_question, same_act, the_line_again,
)

SHORT = 6  # an answer by name is a few words; a longer line is read whole
_NTH = {"first": 0, "1": 0, "former": 0, "second": 1, "2": 1, "third": 2, "3": 2, "fourth": 3, "4": 3, "fifth": 4, "5": 4,
        "last": -1, "latter": -1}
_ORDINAL = re.compile(r"(?:(?:i|i ll|we|we ll) (?:mean|meant|take|choose|pick|want) )?(?:the |option |number |choice )?"
                      rf"({'|'.join(_NTH)})(?: one| choice| option)?(?: please)?")
_AYE = r"(?:yes|yeah|yep|aye|sure|ok|okay|fine|all right|alright|very well|of course|certainly)"
_YES = re.compile(rf"{_AYE}(?: please)?|(?:{_AYE} )?(?:i m sure|i am sure|(?:i |i ll |i will |we |we ll )?(?:go ahead|go on|"
                  r"do (?:it|so|that))(?: anyway| all the same| with it| then)?(?: and (?:do|make|cross|go)(?: it| them| that| on)?)?)"
                  r"(?: please)?")
_NEVER_MIND = re.compile(r"(?:oh |no |actually )*(?:never ?mind(?: (?:that|it|then))?|forget (?:it|that|about it|about that)|"
                         r"no matter|let it be|it doesn t matter|don t bother)(?: then)?")
_NO = re.compile(r"(?:no(?: thanks| thank you)?|not now|leave it|drop it|neither(?: one| of them)?|none(?: of them)?|nope)")
_BOTH = re.compile(r"(?:(?:i|i ll|we|we ll) (?:take|want|buy|have) )?both(?: of (?:them|those))?(?: please)?")
_BOTH_DONE = frozenset({"buy", "sell", "take", "drop", "give", "talk", "use_item", "practice"})  # one after the other

Play = Callable[[Asked], Answer]


def in_words(asked: Asked, play: Play) -> Answer | None:
    """The turn of a line that plainly answers the open question, or lets go of what waits; ``None`` for any other, which
    the model reads. ``play`` plays a choice as its card (``card_act.card``)."""
    question, words = open_question(asked.session), words_of(asked.text)
    if asked.text.rstrip(" \"'\u201d").endswith("?") or not words:
        return None
    fresh = bool(question) and int(question.get("turn") or 0) == asked.turn - 1  # later, a yes or a no may be to anyone
    if (question or acts_waiting(asked.session)) and _NEVER_MIND.fullmatch(words) or fresh and _NO.fullmatch(words):
        return let_be(asked.session, "question" if question else "acts")
    choices = [_d(row) for row in _l(question.get("choices"))]
    if not choices:
        return None
    if _BOTH.fullmatch(words):
        first, rest = choices[0], choices[1:]
        if len(rest) != 1 or not all(_s(_d(row.get("action")).get("family")) in _BOTH_DONE and not agrees(row) for row in choices):
            return None
        left = [{"said": _s(rest[0].get("command")) or _s(rest[0].get("label")), "action": _d(rest[0].get("action"))}]
        return _played(asked, first, play, left=left)
    chosen = _chosen(question, choices, words, fresh=fresh)
    return _played(asked, chosen, play) if chosen is not None else None


def _chosen(question: Mapping[str, Any], choices: list[dict[str, Any]], words: str, *, fresh: bool) -> dict[str, Any] | None:
    """The one choice the words fit; none when they fit two, or none."""
    if _YES.fullmatch(words):  # only while the question is the last thing said: later, a yes may be to anyone
        said_yes = [row for row in choices if agrees(row)]
        return said_yes[0] if fresh and len(said_yes) == 1 else None
    fits: list[dict[str, Any]] = []
    said = content(words)
    if said and len(said) <= SHORT:
        again = the_line_again(question, words)
        fits = [row for row in choices if not (again and agrees(row)) and said <= content(
            f"{_s(row.get('label'))} {_s(row.get('command'))}")]
    if nth := _ORDINAL.fullmatch(words):
        at = _NTH[nth.group(1)]
        if at < len(choices) and choices[at] not in fits and not (nth.group(1) in {"former", "latter"} and len(choices) != 2):
            fits.append(choices[at])
    return fits[0] if len(fits) == 1 else None


def as_the_model_read(asked: Asked, planned: PlannedAction, action: Mapping[str, Any], play: Play) -> Answer | None:
    """The choice the model read the line as, played as its card: the rule isn't made to ask again what the line says yes
    to. ``None`` when the line answers nothing, only says once more what the rule asked about, or is no more than a yes
    some turns after the question, which may be to anyone: what was read is then asked of the rule afresh."""
    question = open_question(asked.session)
    if not planned.answers or planned.mechanic == "clarify" or not question or the_line_again(question, asked.text):
        return None
    if _YES.fullmatch(words_of(asked.text)) and int(question.get("turn") or 0) != asked.turn - 1:
        return None
    fits = [row for row in map(_d, _l(question.get("choices"))) if same_act(_d(row.get("action")), action)]
    if len(fits) != 1:
        return None
    return _played(asked, fits[0], play, left=[act.model_dump(mode="json") for act in planned.left])


def in_a_cards_words(asked: Asked, offered: Iterable[Mapping[str, Any]], play: Play) -> Answer | None:
    """The turn of a line that no model could read, when it says what one of the cards on offer says ("I rest for a
    while", "Rest"): that card's. ``None`` for any other line, or when two different cards say it."""
    said = _bare(asked.text)
    fits = [row for row in map(_d, offered) if said and row.get("action")
            and said in {_bare(_s(row.get("command"))), _bare(_s(row.get("label")))}]
    if not fits or any(not same_act(_d(row.get("action")), _d(fits[0].get("action"))) for row in fits[1:]):
        return None
    done = play(replace(asked, action={"card": _d(fits[0].get("action"))}))
    return None if isinstance(done, Refused) else done


def _bare(text: str) -> str:
    return words_of(text).removeprefix("i ")


def _played(asked: Asked, row: Mapping[str, Any], play: Play, *, left: list[dict[str, Any]] | None = None) -> Answer:
    card = {**_d(row.get("action")), **({"left": left} if left else {})}
    done = play(replace(asked, action={"card": card}))
    if isinstance(done, Act):
        return replace(done, planned=done.planned.model_copy(update={"answers": True}))
    if isinstance(done, Refused):  # who or what it was about is gone: said, with no time taken
        planned = not_read(asked.text, missing=_s(card.get("family")))
        return Act(planned, button(reason=planned.reason), resolve_turn(planned, asked.session, asked.text))
    return done


def kept_choice(session: Mapping[str, Any], shown: Mapping[str, Any]) -> bool:
    """Whether a card is a choice of the open question or an act that waits: good whatever turn it was offered in."""
    rows = [_d(_d(row).get("action")) for row in _l(open_question(session).get("choices"))]
    return any(same_act(row, shown) and all((row.get(key) or None) == (shown.get(key) or None) for key in AGREED)
               for row in rows) or any(same_act(act.action, shown) for act in acts_waiting(session))


def still_so(asked: Asked, shown: Mapping[str, Any], play: Play) -> Answer | None:
    """What a late yes comes to when the rule, asked again, no longer says what it said: the act itself, when nothing
    needs a yes now, or what has changed, asked anew. ``None``: the yes holds (or this is no late yes)."""
    question = open_question(asked.session)
    if not any(shown.get(key) for key in AGREED) or not question or int(question.get("turn") or 0) == asked.turn - 1:
        return None
    if not any(same_act(_d(_d(row).get("action")), shown) for row in _l(question.get("choices"))):
        return None
    again = play(replace(asked, action={"card": {key: value for key, value in shown.items() if key not in AGREED}}))
    if not isinstance(again, Act) or not again.resolution.refused:
        return again
    if list(again.resolution.lines) == _l(question.get("told")):
        return None
    return replace(again, resolution=replace(again.resolution, notices=(
        "This has changed since you were asked.", *again.resolution.notices)))


def let_be(session: Mapping[str, Any], what: str) -> Answer:
    """The player lets go of the open question, or of the acts that wait: no turn and no time. The acts were behind the
    question, so their time runs from now."""
    acts, turn = acts_waiting(session), _sections.turn_count_of(session)
    changes: list[StateChange]
    if what == "question" and open_question(session):
        changes, line = [QuestionClosed(why="dropped"), *([ActsLeft(acts=tuple(acts), offered=turn)] if acts else [])], "Never mind, then."
    elif what == "acts" and acts:
        changes, line = [ActsDropped(why="dropped")], "Let go: " + ", ".join(f'"{act.said}"' for act in acts) + "."
    else:
        return Refused("nothing_waiting", "There is nothing waiting to be let go of.")
    return noted("set_aside", RuleOutcome(changes, [line]), PlannedAction(mechanic="set_aside", ticks=0, reason="set_aside"), what=what)


def set_aside(asked: Asked) -> Answer:
    """The play screen's way to let go of what waits (``structured.py``)."""
    return let_be(asked.session, _s(asked.action.get("what")))


__all__ = ["Play", "as_the_model_read", "in_a_cards_words", "in_words", "kept_choice", "let_be", "set_aside", "still_so"]
