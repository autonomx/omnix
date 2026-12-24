"""What an era calls the trades (docs/rpg/design/professions.md, section 11): the words World Forge gives a world that
wrote none of its own, which its author then keeps or rewrites. A trade that is left out keeps its plain word
(``trades.WORDS``). Plain words of the era only, no world's names (AL021).
"""
from __future__ import annotations

from app.apps.rpg.rules.crafts import trades as T

ERA_WORDS: dict[str, dict[str, str]] = {
    "pre_industrial": {},  # the plain words are its own
    "industrial": {T.SMITHING: "metalwork", T.FINE_WORK: "instrument making", T.HEALING: "dispensing"},
    "modern": {T.SMITHING: "metalworking", T.CARPENTRY: "woodworking", T.WEAVING: "tailoring",
               T.FINE_WORK: "precision work", T.HEALING: "pharmacy", T.MASONRY: "building"},
    "future": {T.SMITHING: "fabrication", T.CARPENTRY: "frame building", T.WEAVING: "textile work",
               T.FINE_WORK: "microwork", T.HEALING: "medtech", T.MASONRY: "construction"},
    "post_collapse": {T.SMITHING: "scrap smithing", T.WEAVING: "stitching", T.FINE_WORK: "tinkering",
                      T.HEALING: "field medicine", T.MASONRY: "building"},
}


def era_words(era: str) -> dict[str, str]:
    """The era's words for the trades (a copy); {} where the plain ones serve."""
    return dict(ERA_WORDS.get(era) or {})


__all__ = ["ERA_WORDS", "era_words"]
