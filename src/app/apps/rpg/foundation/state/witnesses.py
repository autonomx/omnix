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


def without(row: Any) -> Any:
    """A row as the player's screen gets it."""
    return {key: value for key, value in row.items() if key not in _KEPT} if isinstance(row, Mapping) else row


def shown_journal(journal: Any) -> Any:
    """The player's journal as their screen gets it."""
    if not isinstance(journal, Mapping):
        return journal
    entries = journal.get("entries")
    if not isinstance(entries, list):
        return dict(journal)
    return {**journal, "entries": [
        {**entry, "happened": [without(row) for row in entry["happened"]]}
        if isinstance(entry, Mapping) and isinstance(entry.get("happened"), list) else entry for entry in entries]}


__all__ = ["TOLD_GUISE", "WITNESSED", "shown_journal", "without"]
