"""The keys a turn keeps under who was there and who missed something (``rules/noticing.kept``;
docs/rpg/design/conduct-and-character.md, step 1b): in its result, its event and its row in the journal's
``happened``. Who noticed what is not for the player, so what goes to their screen goes through here. So is
``TOLD_GUISE``: the turn was told to a player who knows the hero, before somebody who took them for another
(stealth-and-intrigue.md, 16).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

WITNESSED = "witnessed"
TOLD_GUISE = "told_guise"
_KEPT = (WITNESSED, TOLD_GUISE)
# What a day's entry keeps for the rules and the next account of the day: the screen reads the account itself. A long
# campaign's rows were nine tenths of its page.
_ENTRY_NOTES = frozenset({"happened", "actions", "results", "source_turns"})
_JOURNAL_NOTES = frozenset({"pending_actions", "pending_results"})


def without(row: Any) -> Any:
    """A row as the player's screen gets it."""
    return {key: value for key, value in row.items() if key not in _KEPT} if isinstance(row, Mapping) else row


def shown_journal(journal: Any, opening_day: int = 0) -> Any:
    """The player's journal as their screen gets it: each day's account, without the turns it was written from. With the
    ``opening_day`` of the year the campaign began on, days are counted from it, as the clock beside it counts them."""
    if not isinstance(journal, Mapping):
        return journal
    entries = journal.get("entries")
    if not isinstance(entries, list):
        return dict(journal)
    return {**{key: value for key, value in journal.items() if key not in _JOURNAL_NOTES},
            "entries": [_shown_entry(entry, opening_day) if isinstance(entry, Mapping) else entry for entry in entries]}


def _shown_entry(entry: Mapping[str, Any], opening_day: int) -> dict[str, Any]:
    shown = {key: value for key, value in entry.items() if key not in _ENTRY_NOTES}
    day = shown.get("day")
    if opening_day and isinstance(day, int) and day >= opening_day:
        shown["day_label"] = f"Day {day - opening_day + 1}"
    return shown


__all__ = ["TOLD_GUISE", "WITNESSED", "shown_journal", "without"]
