"""A way of a step marked with the kind of hero it is for (conduct-and-character.md): what a mark asks, whether it is
open to the hero as they stand, and why its card is there. ``rules/conduct/ways.py`` checks a world's marks.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, conduct_book as _book
from app.apps.rpg.rules.settings import your_character

MARK = "conduct"
# Each word as a mark writes it: its scale and level.
ASKED: dict[tuple[str, str], int] = {
    (scale, word.casefold()): (index + 1) * side
    for scale, sides in _book.WORDS.items() for side, words in zip((1, -1), sides) for index, word in enumerate(words)}
# The words that don't follow "you are".
_REASONS = {"gives all they have": "you give all you have", "takes whatever they can": "you take whatever you can",
            "betrays anyone": "you would betray anyone"}


def asked(mark: Any) -> tuple[str, int] | None:
    """A mark's scale and level (below 0 on the other side); None for one that isn't a scale and its word."""
    rows = list(_d(mark).items())
    if len(rows) != 1:
        return None
    scale, word = rows[0]
    level = ASKED.get((_s(scale), _s(word).casefold()))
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
    wanted = asked(mark)
    if wanted is None or not your_character(simulation):
        return None
    scale, level = wanted
    held = _book.part_of(_sections.conduct_of(simulation))["words"][scale]
    return (scale, held) if held * level > 0 and abs(held) >= abs(level) else None


__all__ = ["ASKED", "MARK", "asked", "open_to", "reason"]
