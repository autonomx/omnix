"""What waits on the player, read from the campaign: the open question, the acts left of a line, and whether two acts, or
a line and a question, are the same (after-hollowmere-plan.md, section 1). ``unfinished.py`` keeps it at a turn's end,
``answering.py`` matches an answer to it, and the intent call is told of it."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes_unfinished import ActLeft
from app.apps.rpg.foundation.state.left_behind import turns_told
from app.apps.rpg.session.turn.naming import words_of

#: What a card says the player already agreed to: a choice with one of these is a yes to a rule that asked first.
AGREED = ("confirm_supplies", "agreed", "leaving", "catching", "enter", "cross")
# Little words that say nothing of which act or thing is meant.
FILLER = frozenset({"a", "an", "the", "i", "me", "my", "we", "us", "it", "that", "this", "one", "to", "of", "for", "with", "at",
                    "in", "on", "please", "then", "and", "is", "was", "mean", "meant", "some", "s", "ll", "d", "m", "want"})


def open_question(document: Mapping[str, Any]) -> dict[str, Any]:
    """The question the game has open, as it was asked, or {}."""
    return _d(_d(_sections.unfinished_of(_d(_sections.simulation_state_of(document)))).get("question"))


def acts_waiting(document: Mapping[str, Any]) -> list[ActLeft]:
    """The acts of the player's lines that wait, in the order they are offered."""
    held = _d(_sections.unfinished_of(_d(_sections.simulation_state_of(document))))
    return [ActLeft.model_validate(row) for row in _l(held.get("acts"))]


def offered_at(document: Mapping[str, Any]) -> int:
    """The turn the first waiting act was last offered."""
    return _i(_d(_sections.unfinished_of(_d(_sections.simulation_state_of(document)))).get("offered"))


def just_asked(document: Mapping[str, Any]) -> dict[str, Any]:
    """The open question as the intent call is told it: the line it was about, its choices, and what the player has said
    since. "Which power do you want to learn: Ghosthand or Talk to the Moth?" was answered with "Talk to the Moth",
    which was read as a line of its own."""
    question = open_question(document)
    if not question:
        return {}
    since = _sections.turn_count_of(document) - _i(question.get("turn"))
    rows = turns_told(_d(_sections.runtime_state_of(document)))[-since:] if since > 0 else []
    lines = [said[:120] for row in rows if (said := _s(row.get("player_input")))]
    choices = [_s(_d(row).get("label")) for row in _l(question.get("choices"))]
    return {"the_line_before": _s(question.get("line"))[:300], "question": _s(question.get("question"))[:300],
            **({"choices": choices} if choices else {}), **({"said_since": lines} if lines else {})}


def content(text: str) -> frozenset[str]:
    """The words of a line that say which act or thing it means."""
    return frozenset(words_of(text).split()) - FILLER


def same_act(one: Mapping[str, Any], other: Mapping[str, Any]) -> bool:
    """Whether two cards' actions are one act, whatever the player agreed to with either."""
    return bool(one) and all((one.get(key) or None) == (other.get(key) or None) for key in (
        "family", "target_id", "second_target_id", "check")) and _d(one.get("slots")) == _d(other.get("slots"))


def agrees(row: Mapping[str, Any]) -> bool:
    """Whether a choice says yes to what the rule asked."""
    return any(_d(row.get("action")).get(key) for key in AGREED) or _s(row.get("label")).casefold().startswith("yes")


def the_line_again(question: Mapping[str, Any], text: str) -> bool:
    """Whether the line is only the one the question was asked about, once more: that is no yes to it."""
    return content(text) <= content(_s(question.get("line")))


__all__ = ["AGREED", "acts_waiting", "agrees", "content", "just_asked", "offered_at", "open_question", "same_act",
           "the_line_again"]
