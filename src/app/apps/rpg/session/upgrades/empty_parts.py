"""The document versions that only made room for something new: a part of the simulation, empty until play writes it.

One row a version: the part it added, what the part is, and what an older campaign is read to have. Nothing is said to
have happened before the upgrade, and nothing about the past is made up. Where a feature came with a setting, an
upgraded campaign reads the setting's default until its player changes it.

A version that does more than this (a value carried over, a stall stocked) is a module of its own beside this one.
"""
from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from typing import Any, NamedTuple

from app.apps.rpg.foundation.state import access as _sections


class EmptyPart(NamedTuple):
    version: int
    section: str  # the simulation's section
    part: str  # a part within that section, or "" for the section itself
    empty: dict[str, Any]


ROWS: tuple[EmptyPart, ...] = (
    # docs/rpg/design/ambient-talk.md, section 14. No conversation is made for the past and no fact is learned; "Talk
    # around you" reads Off, so the campaign plays as before until the player turns it on (section 10).
    EmptyPart(52, "ambient_talk", "",
              {"open": {}, "heard": [], "recent": [], "said": {}, "passed": {}, "last": {}}),
    # docs/rpg/design/family.md, section 6: a spouse talked out of ending the marriage ({person: {"day", "why"}}), so a
    # request their house's war made isn't asked again while the same war goes on. One already talked round may be asked
    # once more.
    EmptyPart(54, "family", "talked_round", {}),
    # docs/rpg/design/living-world.md, section 11: the people's own lives, their season cursors and the world's terms.
    # No word, tie, person or age changes. World lives reads Off; a new game starts it On.
    EmptyPart(55, "family", "lives", {}),
    # docs/rpg/design/belief-and-culture.md, section 15. The hero holds no creed, keeps no rites and holds no
    # sanctuary; no bloc is marked ``devout`` (absent is not devout); what the world's people believe is derived, never
    # stored. A campaign keeps the world it began with, so one begun before its world had creeds plays on without them.
    # Customs and faith reads Light; a new game starts at Usual.
    EmptyPart(56, "belief", "", {}),
    # docs/rpg/design/social-life.md, section 11. Nobody's ties have moved, no meeting is planned, nothing private was
    # heard.
    EmptyPart(65, "social", "", {}),
    # docs/rpg/design/npc-lives.md, section 10. Nobody's aspiration was acted on or told, no trade learned, no lesson
    # agreed.
    EmptyPart(66, "aspirations", "", {}),
    # docs/rpg/design/lives-that-change.md, section 3; undertakings.md, Q-720. Nobody has moved, and nobody holds goods
    # of their own.
    EmptyPart(67, "homes", "", {}),
    # docs/rpg/design/delayed-consequences.md, section 7. Nothing waits, and the world's facts keep their rows: one with
    # no number counts as the oldest.
    EmptyPart(69, "later_facts", "", {}),
    # docs/rpg/design/building-and-places.md, section 14. Every building is sound; nothing was built or taken down.
    EmptyPart(74, "place_works", "", {}),
    # docs/rpg/design/leisure.md, section 6. No game, wager or contest was played; the hero has dice by default.
    EmptyPart(79, "leisure", "", {}),
    # What waits on the player: an open question, acts left to do (docs/rpg/design/after-hollowmere-plan.md, section 1).
    EmptyPart(83, "unfinished", "", {}),
    # Meals had unasked (section 3 there): a campaign begun before the options is told of the first one bought.
    EmptyPart(84, "survival", "meals", {"untold": True}),
    # Days let pass in one turn: the last of them, and what has already stopped them (the same plan, section 2).
    EmptyPart(85, "days", "", {}),
)


def _upcaster(row: EmptyPart) -> Callable[[dict[str, Any]], dict[str, Any]]:
    def upgrade(document: dict[str, Any]) -> dict[str, Any]:
        """Idempotent: a part that is there is left alone. A part of a section the document hasn't got waits for that
        section (version 51 makes ``family``)."""
        simulation = _sections.simulation_state_of(document)
        holder = simulation.get(row.section) if row.part and isinstance(simulation, dict) else simulation
        key = row.part or row.section
        if isinstance(holder, dict) and not isinstance(holder.get(key), dict):
            holder[key] = deepcopy(row.empty)
        return document

    return upgrade


EMPTY_PARTS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {row.version: _upcaster(row) for row in ROWS}

__all__ = ["EMPTY_PARTS", "EmptyPart", "ROWS"]
