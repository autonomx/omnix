"""World Forge's words for word (news-and-reputation.md, section 12): a world that wrote none of its own words for
its fame levels, its traits and its crier is drafted its era's, which its author then keeps or rewrites. Plain era
words only, no world's names (AL021); the means of word stay the era's default (section 4), so none is drafted.
"""

from __future__ import annotations

from typing import Any

from app.apps.rpg.rules.eras import DEFAULT_ERA

ERA_WORDS: dict[str, dict[str, Any]] = {
    "pre_industrial": {
        "crier": "the town crier",
        "levels": {"heard_of": "spoken of", "known": "well known", "famous": "renowned"},
        "traits": {"brave": "bold", "deadly": "dangerous with a blade", "oathbreaker": "forsworn",
                   "outlaw": "a wanted outlaw", "trustworthy": "true to their word"},
    },
    "industrial": {
        "crier": "the newsboy",
        "levels": {"heard_of": "talked about", "known": "in the papers", "famous": "famous"},
        "traits": {"deadly": "a dangerous sort", "outlaw": "wanted by the law", "oathbreaker": "a welsher"},
    },
    "modern": {
        "crier": "the local news",
        "levels": {"heard_of": "mentioned around", "known": "well known", "famous": "famous"},
        "traits": {"deadly": "dangerous", "outlaw": "wanted", "oathbreaker": "unreliable"},
    },
    "future": {
        "crier": "the newsfeed",
        "levels": {"heard_of": "pinged", "known": "tagged", "famous": "viral"},
        "traits": {"deadly": "lethal", "outlaw": "flagged", "oathbreaker": "a contract breaker"},
    },
    "post_collapse": {
        "crier": "the road caller",
        "levels": {"heard_of": "heard of", "known": "known on the roads", "famous": "a legend"},
        "traits": {"deadly": "a killer", "outlaw": "a raider", "generous": "a sharer", "oathbreaker": "a turncoat"},
    },
}


def era_words(era: str) -> dict[str, Any]:
    """The era's words for word, as a play-section draft writes them (a copy)."""
    words = ERA_WORDS.get(era) or ERA_WORDS[DEFAULT_ERA]
    return {"crier": words["crier"], "levels": dict(words["levels"]), "traits": dict(words["traits"])}


__all__ = ["ERA_WORDS", "era_words"]
