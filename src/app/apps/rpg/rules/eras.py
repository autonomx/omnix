"""World types as eras (docs/rpg/design/travel-modes.md, section 4; Q-333).

The era is a closed list: ``pre_industrial``, ``industrial``, ``modern``, ``future``, ``post_collapse``. A world's
era is decided at launch, first that applies: its explicit ``travel.era``; its explicit setting or time period
through a closed table of period words; its ``genre`` through the one genre table below; else ``pre_industrial``
(the engine's default genre being fantasy).

**One genre classifier.** The genre words live in one table, keyed by era. ``genre_kind`` (the markets' seasons and
the starting kit read it) is derived from it and gives what it always gave: "fantasy" for the fantasy words,
"future" for today's future words (``cyber``, ``sci``, ``future``, ``space``, ``tech``, ``punk``, so every "-punk"
genre but steam reads as ``future`` at the genre step), and nothing for steam or the rest. A world that is otherwise
declares its era or its period, which come first. Pure.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_mapping

ERAS = ("pre_industrial", "industrial", "modern", "future", "post_collapse")
DEFAULT_ERA = "pre_industrial"

# (word, era, the kind ``genre_kind`` gives, its rank for ``genre_kind``: the old classifier's order, steam first,
# then the fantasy words, then the future words; 0 for words it never knew). The era is the first row whose word is
# in the genre, in this order.
GENRE_TABLE: tuple[tuple[str, str, str, int], ...] = (
    ("steam", "industrial", "", 1),
    ("gaslight", "industrial", "", 0),
    ("weird west", "industrial", "", 0),
    ("western", "industrial", "", 0),
    ("post-apocalyptic", "post_collapse", "", 0),
    ("postapocalyptic", "post_collapse", "", 0),
    ("post_apocalyptic", "post_collapse", "", 0),
    ("apocalypse", "post_collapse", "", 0),
    ("wasteland", "post_collapse", "", 0),
    ("collapse", "post_collapse", "", 0),
    ("fantasy", "pre_industrial", "fantasy", 2),
    ("isekai", "pre_industrial", "fantasy", 2),
    ("myth", "pre_industrial", "fantasy", 2),
    ("medieval", "pre_industrial", "fantasy", 2),
    ("sword", "pre_industrial", "fantasy", 2),
    ("sorcery", "pre_industrial", "fantasy", 2),
    ("cyber", "future", "future", 3),
    ("sci", "future", "future", 3),
    ("future", "future", "future", 3),
    ("space", "future", "future", 3),
    ("tech", "future", "future", 3),
    ("punk", "future", "future", 3),
    ("thriller", "modern", "", 0),
    ("mystery", "modern", "", 0),
    ("noir", "modern", "", 0),
    ("contemporary", "modern", "", 0),
    ("modern", "modern", "", 0),
    ("survival", "post_collapse", "", 0),
    ("historical", "pre_industrial", "", 0),
    ("intrigue", "pre_industrial", "", 0),
    ("grimdark", "pre_industrial", "", 0),
)

# The closed table of period words (step 2): a period's words, else a year in it.
PERIOD_WORDS: tuple[tuple[str, str], ...] = (
    ("after the fall", "post_collapse"), ("after the collapse", "post_collapse"), ("post-collapse", "post_collapse"),
    ("post-apocalyptic", "post_collapse"), ("near future", "future"), ("far future", "future"),
    ("present day", "modern"), ("modern day", "modern"), ("contemporary", "modern"),
    ("victorian", "industrial"), ("edwardian", "industrial"), ("industrial", "industrial"),
    ("medieval", "pre_industrial"), ("ancient", "pre_industrial"), ("renaissance", "pre_industrial"),
    ("bronze age", "pre_industrial"), ("iron age", "pre_industrial"),
)
_YEAR = re.compile(r"\b(1[0-9]{3}|2[0-9]{3})s?\b")


def genre_kind(genre: str) -> str:
    """The kind of world ``genre`` names ("fantasy" for "fantasy_isekai", "future" for "cyberpunk"); "" for none:
    the first word of the old classifier's order found in it."""
    lowered = str(genre or "").casefold()
    ranked = sorted((row for row in GENRE_TABLE if row[3]), key=lambda row: row[3])
    return next((kind for word, _era, kind, _rank in ranked if word in lowered), "")


def era_of_genre(genre: str) -> str:
    """The era a genre names (step 3), or "" when none of the table's words is in it."""
    lowered = str(genre or "").casefold()
    return next((era for word, era, _kind, _rank in GENRE_TABLE if word in lowered), "")


def era_of_period(period: str) -> str:
    """The era a setting or time period names (step 2), or "": its words, else a year in it (before 1800
    pre-industrial, to 1914 industrial, to 2039 modern, later the future)."""
    lowered = str(period or "").casefold()
    found = next((era for word, era in PERIOD_WORDS if word in lowered), "")
    if found:
        return found
    year = _YEAR.search(lowered)
    if not year:
        return ""
    value = int(year.group(1))
    return ("pre_industrial" if value < 1800 else "industrial" if value <= 1914 else "modern" if value < 2040
            else "future")


def era_of(world: Mapping[str, Any]) -> str:
    """A world's era (section 4), first that applies: its explicit ``travel.era``, its period, its genre, else
    ``pre_industrial``."""
    travel = safe_mapping(world.get("travel"))
    explicit = str(travel.get("era") or "").strip()
    if explicit in ERAS:
        return explicit
    for key in ("period", "time_period", "setting_period", "setting"):
        found = era_of_period(str(world.get(key) or ""))
        if found:
            return found
    return era_of_genre(str(world.get("genre") or "")) or DEFAULT_ERA


__all__ = ["DEFAULT_ERA", "ERAS", "GENRE_TABLE", "PERIOD_WORDS", "era_of", "era_of_genre", "era_of_period",
           "genre_kind"]
