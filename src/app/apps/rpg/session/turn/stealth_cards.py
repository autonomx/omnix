"""The cards of what a hero can do unseen or as somebody else (stealth-and-intrigue.md, section 18, "To click"). A card
says what can be done now; none tells whether a guise would be believed. Pure."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, Mapping

from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.moves import choices

if TYPE_CHECKING:
    from app.apps.rpg.session.turn.suggestions import Suggestion

MOST = 4  # of the looks one could put on


def _said(words: str) -> str:
    return f"I {words}.".replace(" your ", " my ")


def asked_cards(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """The answer to a guard who has told a hooded stranger to show their face: before anything else."""
    from app.apps.rpg.rules.intrigue.guise import OFF
    from app.apps.rpg.rules.intrigue.uncover import waiting
    from app.apps.rpg.session.turn.suggestions import card

    if not waiting(simulation):
        return []
    return [card("Show your face", "I show my face.", "stealth", OFF)]


def stealth_cards(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """The look to take off, and those the pack holds."""
    from app.apps.rpg.rules.intrigue.guise import OFF
    from app.apps.rpg.rules.intrigue.uncover import waiting
    from app.apps.rpg.session.turn.suggestions import card

    offered = choices(simulation)
    cards = [card("Take off the guise", "I take off the guise.", "stealth", OFF, group="more")
             ] if S.worn(simulation) and not waiting(simulation) else []
    looks = [(choice, words) for choice, words in offered if choice != OFF][:MOST]
    return cards + [card(words[:1].upper() + words[1:], _said(words), "stealth", choice, group="more")
                    for choice, words in looks]


__all__ = ["MOST", "asked_cards", "stealth_cards"]
