"""The hero's recent checks (docs/rpg/design/checks.md; perks-and-styles.md, 3.3): the list the campaign keeps of them,
which of them are recent, and what the talk of one was ``about``. Pure helpers, which the reducer and the rules share.

``CheckResolved.about`` is used for one test alone: whether a try is the same as an earlier one. It names one thing a
person could be asked: a fact of theirs, a step of a quest, joining the hero, or what a claim claims. Two names show two
requests only when they are of the same sort; a try that names nothing may be about anything, on either side."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

WINDOW_TICKS = 12  # the same try again, here, within two hours (a tick is 10 minutes)
KEPT = 20  # never fewer than this many of the last checks, whatever their hour
MOST = 60  # and never more: a list this long, all of it recent, counts every try as a repeat

JOIN = "join"
FACT, STEP, CLAIM = "fact:", "step:", "claim:"
_RECRUIT = "recruit"  # an ask's subject for joining the hero (``rules/party/join.RECRUIT_SUBJECT``)


def recent(row: Mapping[str, Any], tick: int) -> bool:
    """Whether a check was made within the last two hours."""
    return tick - int(row.get("tick") or 0) <= WINDOW_TICKS


def kept(history: Iterable[Any], record: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The list with ``record`` on its end: every check of the last two hours, never fewer than the last ``KEPT``, and
    never more than ``MOST``."""
    rows = [*(row for row in history if isinstance(row, dict)), dict(record)]
    tick = int(record.get("tick") or 0)
    first = next((index for index, row in enumerate(rows) if recent(row, tick)), len(rows))
    return rows[min(first, max(0, len(rows) - KEPT)):][-MOST:]


def crowded(history: Iterable[Any], tick: int) -> bool:
    """Whether the list is full of recent checks, so that one of the last two hours may have been dropped."""
    rows = [row for row in history if isinstance(row, dict)]
    return len(rows) >= MOST and all(recent(row, tick) for row in rows)


def about(subject: str) -> str:
    """What an ask's ``subject`` is, for ``CheckResolved.about``: joining, a quest's step (its address), or a fact."""
    if not subject:
        return ""
    return JOIN if subject == _RECRUIT else f"{STEP if '|' in subject else FACT}{subject}"


def claimed(kind: str, what: str, *, asks: bool = False) -> str:
    """What a claim is about: its kind and what it claims; ``asks``: that is a step or a fact somebody is asked for."""
    return f"{CLAIM}{kind}:{about(what) if asks else what}"


def _sort(name: str) -> str:
    if name.startswith(CLAIM):
        return CLAIM + name.removeprefix(CLAIM).partition(":")[0]
    return next((sort for sort in (FACT, STEP) if name.startswith(sort)), name)


def same_matter(earlier: str, new: str) -> bool:
    """Whether two tries at one person may be about the same thing."""
    if not earlier or not new or earlier == new:
        return True
    if JOIN in (earlier, new):
        return False
    sort = _sort(new)
    if _sort(earlier) != sort:  # one request, read once as a step and once as a fact, or a lie after a claim
        return True
    if not sort.startswith(CLAIM):
        return False
    old_what, new_what = earlier.removeprefix(f"{sort}:"), new.removeprefix(f"{sort}:")
    asked = all(what.startswith((FACT, STEP)) for what in (old_what, new_what))
    return asked and same_matter(old_what, new_what)


__all__ = ["CLAIM", "FACT", "JOIN", "KEPT", "MOST", "STEP", "WINDOW_TICKS", "about", "claimed", "crowded", "kept",
           "recent", "same_matter"]
