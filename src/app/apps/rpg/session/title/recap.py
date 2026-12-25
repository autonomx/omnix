""""When last we left": the end of the last telling the play screen would show (opening-screen.md, 2.2).

Read at each asking and never stored: choosing another take changes the words without changing the campaign's revision.
Only the campaign's own recent interactions are read, so a turn that was undone, whose tellings are kept, isn't told.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.narration.lore_links import strip_marks
from app.apps.rpg.session.scene_telling import shown_text
from app.apps.rpg.session.turn.narration_timing import with_narrations

RECAP_CHARS = 280
_ENDS = re.compile(r"(?<=[.!?…])[\"'”’)\]]*\s+")
_EMPHASIS = re.compile(r"(?<!\w)([*_]{1,3})(?=\S)(.+?)(?<=\S)\1(?!\w)", re.DOTALL)


def recap_of(document: Mapping[str, Any]) -> str:
    """The last telling's end in at most ``RECAP_CHARS`` letters. Before the first turn, the words its opening scene
    is set with, which the play screen shows over an empty story; "" when there are none either."""
    runtime = _d(_sections.runtime_state_of(with_narrations(document)))
    rows = [row for row in _l(runtime.get("recent_interactions")) if isinstance(row, Mapping)]
    for row in reversed(rows):
        text = plain_text(shown_text(_d(row.get("visible_response"))))
        if text:
            return last_sentences(text)
    return "" if rows else last_sentences(plain_text(_s(_d(runtime.get("current_scene")).get("summary"))))


def plain_text(text: str) -> str:
    """``text`` on one line, without its marks for style, links and voice."""
    return " ".join(_EMPHASIS.sub(lambda match: match.group(2), strip_marks(text)).split())


def last_sentences(text: str, limit: int = RECAP_CHARS) -> str:
    """Whole sentences from the end, as many as fit; one longer than the limit is cut at a word, with "…"."""
    if len(text) <= limit:
        return text
    starts = [0, *(match.end() for match in _ENDS.finditer(text))]
    fits = next((start for start in starts if start < len(text) and len(text) - start <= limit), None)
    if fits is not None:
        return text[fits:]
    return text[starts[-1]:][:limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


__all__ = ["RECAP_CHARS", "last_sentences", "plain_text", "recap_of"]
