"""What each person is called, he, she or they: stated, never guessed from a name (improvements-after-vesper-9.md, 5).
Pure.

``npc["pronouns"]`` is one of ``CHOICES`` or it isn't there. A world's author states them, whoever makes a person in play
states them with the name, and somebody the game itself names (a newborn, a hunter of a band) gets theirs by a seeded
choice. A person with none is called by name by the storyteller: a campaign begun before this has only such people.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

SHE, HE, THEY = "she/her", "he/him", "they/them"
CHOICES = (SHE, HE, THEY)

# The words of a line that say who someone is ("your mother"), the pronouns among them.
FEMININE = frozenset({"she", "her", "hers", "herself", "woman", "mother", "grandmother", "wife", "widow", "sister",
                      "daughter", "aunt"})
MASCULINE = frozenset({"he", "him", "his", "himself", "man", "father", "grandfather", "husband", "widower", "brother",
                       "son", "uncle"})
_WORDS = re.compile(r"[a-z]+")
# Where a person's own line says who they are: one that opens with "She" or "He", or with what they are ("A tall woman",
# "Your mother"). "Lost her son at sea" says nothing of them, a later sentence's "He" may be the son, and "My father ran
# the forge" and "The widow Harn's son" are of somebody else.
_OPENS = re.compile(r"^(she|he)\b", re.IGNORECASE)
_IS = re.compile(r"^(?:an?|the|your)\s+(?:[\w-]+\s+){0,2}?(" + "|".join(sorted(
    (FEMININE | MASCULINE) - {"she", "her", "hers", "herself", "he", "him", "his", "himself"})) + r")\b(?!['\u2019])(?!(?:\s+(?-i:[A-Z])[\w-]*)+['\u2019]s?\b)",
    re.IGNORECASE)


def stated(value: Any) -> str:
    """``value`` as one of ``CHOICES`` ("She", "he / him / his" and the like are read), else ``""``."""
    first = next(iter(_WORDS.findall(_s(value).casefold())), "")
    return {"she": SHE, "her": SHE, "he": HE, "him": HE, "they": THEY, "them": THEY}.get(first, "")


def of(person: Mapping[str, Any]) -> str:
    """What is stated of this person, else ``""``: never read out of their name or their line."""
    return stated(_d(person).get("pronouns"))


def from_line(*texts: Any) -> str:
    """What a person's own line calls them ("He counts every coin twice", "A tall woman"), when it says one thing;
    else ``""``."""
    words = {word.casefold() for text in texts for found in (_OPENS, _IS) for word in found.findall(_s(text).strip())}
    she, he = bool(words & FEMININE), bool(words & MASCULINE)
    return SHE if she and not he else HE if he and not she else ""


def for_made(row: Mapping[str, Any], *texts: Any) -> dict[str, str]:
    """The ``pronouns`` field of a person whose maker names them: as stated, else as their own line calls them, else no
    field."""
    found = of(row) or from_line(*texts)
    return {"pronouns": found} if found else {}


def seeded(key: str) -> str:
    """She or he for somebody the game itself makes and names, the same for the same ``key``."""
    return (SHE, HE)[deterministic_roll(f"pronouns|{key}", 1, 2) - 1]


def told(simulation: Mapping[str, Any], npc_ids: Iterable[str]) -> list[dict[str, str]]:
    """Each of these people for a writer: id, name, and their pronouns where stated. One without them is listed too, so
    the writer knows that nothing says; one the world doesn't know isn't."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    rows = []
    for npc_id in dict.fromkeys(npc_ids):
        person = _d(people.get(npc_id))
        if name := _s(person.get("name")):
            rows.append({"npc_id": npc_id, "name": name, "pronouns": of(person) or NOT_STATED})
    return rows


NOT_STATED = "not stated"

__all__ = ["CHOICES", "FEMININE", "HE", "MASCULINE", "NOT_STATED", "SHE", "THEY", "for_made", "from_line", "of",
           "seeded", "stated", "told"]
