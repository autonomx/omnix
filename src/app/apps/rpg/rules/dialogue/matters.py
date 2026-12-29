"""What a fact of a person's is about, when its author gave it no topics (the Hollowmere playthrough).

A line asks for a fact by its topics. A world drafted by World Forge names none, so every fact of its people was offered
to the line's reading as "news", and none could be asked for: the warden who had watched the short cart through his gate
said he knew nothing of it. A fact told freely is no secret, so it is offered by what it says. One that is kept is never
shown to a model: code finds it, by its own words in the line (``kept_named``). Pure.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.dialogue.line_checks import _stem
from app.apps.rpg.rules.rumours import told_here
from app.apps.rpg.rules.secrets import meaning_words

KEPT = "something they keep to themselves"
_LONG = 160  # the characters of a fact's own words the reading is shown
_NAMED = 2  # the words of a kept fact a line has when it is about it
_MOST = 2
# What a quest step says it gets out of somebody: what they had kept to themselves.
_BROUGHT_OUT = re.compile(r"\b(?:testimon(?:y|ies)|confess\w*|admi(?:t|ts|ssion)|secrets?|truth|own (?:account|story|words))\b",
                          re.IGNORECASE)


def topics_of(fact: Mapping[str, Any]) -> list[str]:
    return [_s(topic) for topic in _l(fact.get("topics")) if _s(topic)]


def told_freely(fact: Mapping[str, Any]) -> bool:
    return (_s(fact.get("shares")) or "freely") == "freely" and fact.get("pressed") is not True


def about_of(fact: Mapping[str, Any]) -> str:
    """What the reading is told a fact is about: its topics; else its own words where it is told freely."""
    if topics := topics_of(fact):
        return ", ".join(topics)
    if not told_freely(fact):
        return KEPT
    text = " ".join(_s(fact.get("text")).split())
    return text if len(text) <= _LONG else f"{text[:_LONG].rsplit(' ', 1)[0]}..."


def words_about(fact: Mapping[str, Any]) -> set[str]:
    """The words a fact is about: its topics', else its own where it is told freely."""
    return meaning_words(" ".join(topics_of(fact)) or (_s(fact.get("text")) if told_freely(fact) else ""))


def kept_named(simulation: Mapping[str, Any], npc_id: str, text: str) -> tuple[str, ...]:
    """The facts ``npc_id`` keeps, with no topics, that a line said to them is about: two of a fact's own words are in
    it, names aside (the place they both stand in, and whoever is spoken to, are in every line)."""
    world = _d(_sections.world_model_of(simulation))
    names = {word for kind in ("npcs", "locations") for row in _d(world.get(kind)).values()
             for word in meaning_words(_s(_d(row).get("name")))}
    said = {_stem(word) for word in meaning_words(text) - names}
    held = next((_l(_d(row).get("facts")) for row in _l(world.get("knowledge")) if _s(_d(row).get("npc_id")) == npc_id), [])
    found = []
    for fact in map(_d, held):
        if topics_of(fact) or told_freely(fact) or _s(fact.get("shares")) == "never":
            continue
        shared = len({_stem(word) for word in meaning_words(_s(fact.get("text"))) - names} & said)
        if shared >= _NAMED:
            found.append((-shared, _s(fact.get("fact_id"))))
    return tuple(fact_id for _, fact_id in sorted(found)[:_MOST])


def brought_out_by(simulation: Mapping[str, Any], npc_id: str, done: str) -> tuple[str, ...]:
    """The facts ``npc_id`` keeps that a quest step got out of them, by the step's own words (the Hollowmere playthrough:
    "Read Brother Hesk's testimony of the marrow that healed him" was done, and he said that he would not write of it).
    Their own name aside, two of a fact's words are in it."""
    if not _BROUGHT_OUT.search(done):
        return ()
    world = _d(_sections.world_model_of(simulation))
    name = meaning_words(_s(_d(_d(world.get("npcs")).get(npc_id)).get("name")))
    said = {_stem(word) for word in meaning_words(done) - name}
    held = next((_l(_d(row).get("facts")) for row in _l(world.get("knowledge")) if _s(_d(row).get("npc_id")) == npc_id), [])
    return tuple(_s(fact.get("fact_id")) for fact in map(_d, held) if not told_freely(fact)
                 and len({_stem(word) for word in meaning_words(_s(fact.get("text"))) - name} & said) >= _NAMED)


def news_named(simulation: Mapping[str, Any], place: str, text: str) -> tuple[dict[str, str], ...]:
    """The word going about ``place`` that a line is about, as people there say it, whether or not the hero has heard it
    (the Hollowmere playthrough: a market trader asked about the price posted in her own market that night said she knew
    of none). Two of its own words are in the line, names aside. ``tell`` makes it heard where it is new."""
    world = _d(_sections.world_model_of(simulation))
    names = {word for kind in ("npcs", "locations") for row in _d(world.get(kind)).values()
             for word in meaning_words(_s(_d(row).get("name")))}
    said = {_stem(word) for word in meaning_words(text) - names}
    if len(said) < _NAMED:
        return ()
    found = []
    for row in told_here(simulation, place):
        shared = len({_stem(word) for word in meaning_words(row["line"]) - names} & said)
        if shared >= _NAMED:
            found.append((-shared, row["id"], row["line"]))
    return tuple({"id": word_id, "line": line} for _, word_id, line in sorted(found)[:_MOST])


__all__ = ["KEPT", "about_of", "brought_out_by", "kept_named", "news_named", "told_freely", "topics_of", "words_about"]
