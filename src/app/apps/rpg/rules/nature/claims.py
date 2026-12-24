"""What the narrator is told of floods and wildfires, and its claims checked (living-nature.md, section 7; Q-14). Pure.

``telling`` is what the hero knows of the events where they are, sentence by sentence: never the record, which holds the
whole course. ``claimed`` refuses prose that has a flood or a wildfire the hero knows nothing of. It is made for precision
over reach, as ``rules/family/claims.py`` is: a flood of light, a burning hearth and a man who fears a flood are none.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.rules.family.claims import _SENTENCE, _counts
from app.apps.rpg.rules.nature.known import about, believed
from app.apps.rpg.rules.nature.land import FLOOD, WILDFIRE, places

_WATER = r"(?:river|stream|creek|brook|canal|tide|sea|lake|water|waters|harbou?r)"
_LOW = r"(?:road|track|path|lane|street|streets|field|fields|meadow|meadows|ford|bridge|quay|quays|docks?|valley|lowlands?|underpass)"
_WILDS = r"(?:forest|woods?|woodland|hills?|hillside|moor|heath|scrub|grassland|jungle|countryside|fields)"
_CLAIMS = {
    FLOOD: (re.compile(rf"\b{_WATER} (?:has |had |have )?(?:burst|broken|breached|overflowed|overrun) (?:its|their|the) banks\b", re.I),
            re.compile(rf"\b{_LOW} (?:is|are|lies|lie|was|were|has been|have been) (?:flooded|under ?water|awash)\b", re.I),
            re.compile(r"\bflood ?waters?\b|\bthe flood\b(?! of\b)", re.I)),
    WILDFIRE: (re.compile(r"\b(?:wild|forest|bush|brush) ?fires?\b", re.I),
               re.compile(rf"\b{_WILDS} (?:is|are|was|were) (?:burning|on fire|ablaze|aflame|in flames)\b", re.I)),
}
_SPOKEN = {FLOOD: re.compile(r"\bflood|\bunder ?water|\bhigh water|\bwater is (?:rising|going down)", re.I),
           WILDFIRE: re.compile(r"\bwild ?fire|\bforest fire|\bburn(?:s|t|ing|ed)?\b|\bablaze|\bsmoke over\b", re.I)}
WORDS = {FLOOD: "a flood", WILDFIRE: "a wildfire"}


def telling(simulation: Mapping[str, Any]) -> list[str]:
    return about(simulation)


def facts(simulation: Mapping[str, Any]) -> dict[str, bool]:
    """Which kinds the hero knows of, wherever they are, and those the world's own words have at this place for good: a
    drowned quarter's streets are under water every day."""
    from app.apps.rpg.rules.weather import hero_place

    row = _d(places(simulation).get(hero_place(simulation)))
    written = " ".join(value for value in (*row.values(), *_d(row.get("properties")).values()) if isinstance(value, str))
    known = {held.kind for held in believed(simulation)}
    return {kind: kind in known or bool(_SPOKEN[kind].search(written)) for kind in _CLAIMS}


def claimed(text: str, known: Mapping[str, Any], evidence_text: str = "") -> list[str]:
    """What ``text`` claims that neither the hero's knowledge nor the turn's evidence has: "a flood", "a wildfire"."""
    found = []
    for kind, patterns in _CLAIMS.items():
        if known.get(kind) or _SPOKEN[kind].search(evidence_text):
            continue
        if any(_counts(match, part, word=False, whole=True) for part in _SENTENCE.split(text)
               for pattern in patterns for match in pattern.finditer(part)):
            found.append(WORDS[kind])
    return found


def speaks_of(text: str) -> set[str]:
    """The kinds a card's words have at all, in whatever way they have them: made for reach, since a card refused is
    only cast again. A fire in a hearth or on a mast is none."""
    return {kind for kind, patterns in _CLAIMS.items() if any(pattern.search(text) for pattern in patterns)
            or kind == FLOOD and _SPOKEN[FLOOD].search(text)}


def in_the_words(kind: str, text: str) -> bool:
    """Whether the world's own words have the thing for good: a drowned quarter, a burning waste."""
    return bool(_SPOKEN[kind].search(text))


__all__ = ["WORDS", "claimed", "facts", "in_the_words", "speaks_of", "telling"]
