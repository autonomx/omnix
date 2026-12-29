"""The world's people as a campaign's simulation state holds them: its world model's rows (``world_model.npcs``, as
a published world's setup builds them), with what the session's own index adds about each (``npc_index``)."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from app.apps.rpg.foundation.safe_values import mapping_copy as _mapping


def world_people(simulation_state: Mapping[str, Any] | None) -> dict[str, dict[str, Any]]:
    """The world's people by id; the world model's row wins over the index's for what both say."""
    simulation = _mapping(simulation_state)
    people = {str(npc_id): _mapping(row) for npc_id, row in _mapping(_mapping(simulation.get("world_model")).get("npcs")).items()}
    for npc_id, row in _mapping(simulation.get("npc_index")).items():
        people[str(npc_id)] = {**_mapping(row), **people.get(str(npc_id), {})}
    return people


# What a name may open with that is no name: a rank, a calling, a station (the playtest: "Princess Seraphine
# Valecourt" was "Princess" in passing).
TITLES = frozenset({"dr", "doctor", "inspector", "captain", "sergeant", "commander", "general", "lieutenant", "lady",
                    "lord", "sir", "dame", "master", "mistress", "brother", "sister", "father", "mother", "elder",
                    "magister", "princess", "prince", "queen", "king", "archon", "saint", "professor", "mr", "mrs",
                    "ms", "madam", "high", "grand", "archivist", "warden", "abbot", "abbess", "bishop",
                    "deacon", "judge", "magistrate", "major", "colonel", "corporal", "constable", "steward"})


def is_title(word: str) -> bool:
    """Whether a name's first word is no name: a title, or two in one ("Warden-Captain")."""
    return any(part.rstrip(".") in TITLES for part in word.casefold().split("-"))


def called(name: str) -> str:
    """What someone goes by in passing: the first word of their name after any title ("Dr. Selene Kade": Selene;
    "Princess Seraphine Valecourt": Seraphine); a name that is no name, "The challenger", stays whole: called "The",
    every line with the word in it named them."""
    words = [word for word in str(name or "").split() if word]
    while len(words) > 1 and is_title(words[0]):
        words = words[1:]
    if len(words) > 1 and words[0].casefold() in {"the", "a", "an"}:
        return " ".join(words)
    return words[0] if words else ""


__all__ = ["TITLES", "called", "is_title", "world_people"]
