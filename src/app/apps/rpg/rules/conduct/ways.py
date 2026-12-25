"""What a hero's conduct opens (docs/rpg/design/conduct-and-character.md, section 5). Pure.

An author may mark a way through a quest's step: ``conduct: {"mercy": "merciful"}``, that word or a stronger one on the
same side. The way is then open to a hero of whom that word holds, and to nobody else hears of it: ``open_to`` is what
``rules/quest/progress.hero_ways`` asks. Its cards say why they are there (``reason``), in a field no model reads.
``problems`` is what a world's check refuses of such a way.

``label``: a world may also name one scale of its own, worked out from the four and never stored (Q-794).
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import conduct_book as _book

MARK = "conduct"
# Each word as a mark writes it: its scale and level.
_ASKED: dict[tuple[str, str], int] = {
    (scale, word.casefold()): (index + 1) * side
    for scale, sides in _book.WORDS.items() for side, words in zip((1, -1), sides) for index, word in enumerate(words)}
# The words that don't follow "you are".
_REASONS = {"gives all they have": "you give all you have", "takes whatever they can": "you take whatever you can",
            "betrays anyone": "you would betray anyone"}
_SAID = re.compile(r"\b(" + "|".join(sorted((re.escape(word) for _, word in _ASKED), key=len, reverse=True)) + r")\b",
                   re.IGNORECASE)


def asked(mark: Any) -> tuple[str, int] | None:
    """A mark's scale and level (below 0 on the other side); None for one that isn't a scale and its word."""
    rows = list(_d(mark).items())
    if len(rows) != 1:
        return None
    scale, word = rows[0]
    level = _ASKED.get((_s(scale), _s(word).casefold()))
    return (_s(scale), level) if level else None


def open_to(simulation: Mapping[str, Any], mark: Any) -> bool:
    """Whether a way with this mark is open to the hero as they stand: every way without one; one with it while its
    word, or a stronger on that side, holds. None is with *Your character* Off."""
    if mark is None:
        return True
    return bool(_held(simulation, mark))


def reason(simulation: Mapping[str, Any], mark: Any) -> str:
    """Why a marked way's card is there: "Because you are merciful"; "" for a way without a mark, or closed."""
    found = _held(simulation, mark)
    if not found:
        return ""
    word = _book.word(*found).casefold()
    return f"Because {_REASONS.get(word) or f'you are {word}'}"


def _held(simulation: Mapping[str, Any], mark: Any) -> tuple[str, int] | None:
    """The scale a mark asks of and the hero's word there, when it is as strong as the mark's."""
    from app.apps.rpg.rules.settings import your_character

    wanted = asked(mark)
    if wanted is None or not your_character(simulation):
        return None
    scale, level = wanted
    held = _book.part_of(_sections.conduct_of(simulation))["words"][scale]
    return (scale, held) if held * level > 0 and abs(held) >= abs(level) else None


# -- what a world's check refuses --------------------------------------------------------------------------------

def problems(step: Mapping[str, Any]) -> list[tuple[int, str]]:
    """What is wrong with a step's marked ways, each with the way's number."""
    from app.apps.rpg.rules.quest.marks import way_marks
    from app.apps.rpg.rules.quest.progress import step_ways

    ways = [conditions for conditions, _ in step_ways(step)]
    marks = [way_marks(step, index) for index in range(len(ways))]
    found = _misplaced(step)
    marked = [index for index, row in enumerate(marks) if MARK in row]
    if marked and len(marked) == len(ways):
        found.append((marked[0], "conduct_on_every_way"))
    for index in marked:
        if asked(marks[index][MARK]) is None:
            found.append((index, "conduct_is_no_word_of_its_scale"))
        found += [(index, problem) for problem in _act_problems(ways, marks, index)]
        row = _d(_l(step.get("any_of"))[index]) if _l(step.get("any_of")) else step
        texts = [_s(step.get("summary")), _s(row.get("told")),
                 *(_s(_d(fact).get(key)) for fact in _l(row.get("sets")) for key in ("told", "value"))]
        said = next((match.group(1) for text in texts if (match := _SAID.search(text))), "")
        if said:
            found.append((index, f"conduct_word_in_its_text {said.casefold()}"))
    return found


def _misplaced(step: Mapping[str, Any]) -> list[tuple[int, str]]:
    """A mark where no rule reads it, so that the way would be open to everyone: beside a bare condition, on a
    condition, or on a step of several ways."""
    several = _l(step.get("any_of"))
    found = [(0, "conduct_not_on_a_way")] if several and MARK in step else []
    for index, way in enumerate(several or [step]):
        whole = isinstance(way, Mapping) and (way is step or "all_of" in way)
        rows = (_l(way.get("all_of") or way.get("conditions")) if whole else way if isinstance(way, list) else [way])
        if any(MARK in _d(row) for row in rows):
            found.append((index, "conduct_not_on_a_way"))
    return found


def _act_problems(ways: Sequence[Sequence[Mapping[str, Any]]], marks: Sequence[Mapping[str, Any]],
                  index: int) -> list[str]:
    """A marked way goes beside an act that has a card, with someone the hero can go to, and no other way of the step
    may be done by the same act, or the first would be taken whichever card was picked."""
    acts = _acts(ways[index], marks[index])
    if not acts:
        return ["conduct_without_a_talk_or_a_gift_to_someone"]
    along = {_s(row.get("companion")) for row in ways[index]} - {"", "anyone"} | {_s(marks[index].get("joins"))} - {""}
    found = ["conduct_with_a_companion"] if any(act[1] in along for act in acts) else []
    others = [act for other, way in enumerate(ways) if other != index for act in _acts(way, marks[other], all_gifts=True)]
    if any(_same(mine, theirs) for mine in acts for theirs in others):
        found.append("conduct_shares_its_act")
    return found


def _acts(way: Sequence[Mapping[str, Any]], marks: Mapping[str, Any], *,
          all_gifts: bool = False) -> list[tuple[str, str, str, bool]]:
    """The way's talks and gifts: which, with whom, what is given, and whether its line is told apart by the way it
    answers (an ``about`` or a ``needs``)."""
    apart = bool(marks.get("needs"))
    return [("talk", _s(row["talk"]), "", apart or bool(row.get("about"))) if row.get("talk")
            else ("talk", _s(row.get("target")), "", True) if row.get("guise")  # said as somebody else: told apart
            else ("give", _s(row.get("target")), _s(row["give"]), False)
            for row in way if row.get("talk") or (row.get("guise") and row.get("target")) or (row.get("give") and (all_gifts or row.get("target")))]


def _same(mine: tuple[str, str, str, bool], theirs: tuple[str, str, str, bool]) -> bool:
    if mine[0] != theirs[0] or mine[2] != theirs[2]:
        return False
    if mine[0] == "give":  # one that names nobody is met by a gift to anyone
        return mine[1] == theirs[1] or not theirs[1]
    return mine[1] == theirs[1] and not (mine[3] and theirs[3])


# -- a world's own label -----------------------------------------------------------------------------------------

def label(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world's own word for the hero (Q-794), ``{"word", "ends"}``: the four scales, each by how much its author
    counts it. {} for a world without one, and in the middle."""
    written = _d(_d(_sections.world_model_of(simulation)).get("conduct_label"))
    counts = {scale: int(_d(written.get("counts")).get(scale) or 0) for scale in _book.SCALES}
    whole = sum(abs(count) for count in counts.values())
    if not whole:
        return {}
    scales = _book.part_of(_sections.conduct_of(simulation))["scales"]
    total = sum(scales[scale] * count for scale, count in counts.items())
    words = [_s(word) for word in _l(written.get("high" if total > 0 else "low"))]
    level = min(abs(_book.level(int(total / whole), 0)), len(words))
    ends = _l(written.get("ends"))
    return {"word": words[level - 1], "acts": [], "ends": [_s(end) for end in ends]} if level else {}


__all__ = ["MARK", "asked", "label", "open_to", "problems", "reason"]
