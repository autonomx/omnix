"""Asking first (docs/rpg/design/professions.md, section 6.1). Pure.

An act of a trade is refused once with everything there is to ask about it, at no cost, and one card that is the same
act with the list of what was asked (``agreed``). The rule works everything out again and asks only for what isn't in
the list, so an answer about one thing is never taken for another.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.rules.economy.livelihood import Outcome

THE_CARD = "Nothing is spent yet: choose the card below to go on."


class Questions:
    """What an act asks: the keys the hero agreed to already, and what is left to ask."""

    def __init__(self, agreed: Iterable[str]) -> None:
        self.agreed = tuple(dict.fromkeys(agreed))
        self.open: list[tuple[str, str]] = []

    def ask(self, key: str, text: str) -> None:
        if key not in self.agreed and key not in {asked for asked, _ in self.open}:
            self.open.append((key, text))

    def put(self, label: str, command: str, act: Mapping[str, Any]) -> Outcome | None:
        """The refusal that asks; None when there is nothing left to ask. ``act``: ``craft``, ``target``, ``second``,
        ``trade``, ``quantity``, ``with`` as the reading that would be played has them (``family``: craft)."""
        if not self.open:
            return None
        keys = [*self.agreed, *(key for key, _ in self.open)]
        return Outcome(lines=[*(text for _, text in self.open), THE_CARD], refused=True,
                       asks=({"label": label, "command": command, "family": "craft", **act, "agreed": keys},))


__all__ = ["Questions", "THE_CARD"]
