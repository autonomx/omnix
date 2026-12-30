"""What a release says, without refusing it, of what a world's own words and prices would have told at the table
(docs/rpg/design/after-hollowmere-plan.md, section 7). Pure.

``speech_notes``: a quest's text in which somebody who does not speak is made to say something. "He says the flask will be
poured at dusk" was told of a man whose speech is "entirely wordless", who writes on a slate. ``night_notes``: a bed whose
one night costs more than a day's wage where it stands, so that a week there costs a single night.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
import re
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.settlements import land_of
from app.apps.rpg.rules.economy import market_trade, wares
from app.apps.rpg.rules.economy.property import day_wage

from .lore_sections import lore_rows

_WORDLESS = re.compile(
    r"\b(?:wordless|mute|voiceless|speechless|(?:has|with) no (?:voice|speech)|says nothing aloud"
    r"|(?:does not|doesn['\u2019]t|cannot|can['\u2019]t|never) (?:speaks?|talks?)(?=\s*(?:[.,;:]|aloud|at all|$)))",
    re.IGNORECASE)
_SAYS = re.compile(r"\b(?:says|said|speaks|spoke|whispers|mutters|murmurs|shouts|calls out|replies aloud|asks aloud)\b"
                   r"(?!\s+(?:nothing|no\s+word|not\s+a\s+word|it\s+with))", re.IGNORECASE)
# How somebody without a voice says a thing after all.
_ANOTHER_WAY = re.compile(r"\b(?:slate|signs?|signed|writes?|wrote|written|gestures?|bells?|tolls?|nods?)\b", re.IGNORECASE)
_SENTENCE = re.compile(r"[^.!?\n]+")
_QUOTED = re.compile(r"[\"\u201c][^\"\u201d]*[\"\u201d]")
_WORD = re.compile(r"[^\W\d_]+")
_PRONOUNS = frozenset({"he", "she", "they"})
_TITLES = frozenset({"the", "old", "of", "and", "brother", "sister", "father", "mother", "captain", "lady", "lord",
                     "master", "elder", "warden", "doctor", "sergeant"})


def _told(row: Any) -> Iterator[str]:
    """Every ``told`` text of a quest, its steps' ways, its layers and its endings, however deep."""
    if isinstance(row, Mapping):
        if isinstance(row.get("told"), str):
            yield row["told"]
        for value in row.values():
            yield from _told(value)
    elif isinstance(row, (list, tuple)):
        for value in row:
            yield from _told(value)


def _names(people: list[dict[str, Any]]) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for person in people:
        for word in _WORD.findall(_s(person.get("name"))):
            if len(word) > 2 and word.casefold() not in _TITLES:
                found.setdefault(word, set()).add(_s(person.get("id")))
    return found


def speakers_in(text: str, names: Mapping[str, set[str]]) -> set[str]:
    """Who a text has say something, where that is plain: the one person named before the word for it in its sentence,
    or, by a pronoun, the first one named in the last sentence that names anybody."""
    found: set[str] = set()
    topic: set[str] = set()
    for sentence in _SENTENCE.findall(_QUOTED.sub(" ", text)):
        words = list(_WORD.finditer(sentence))
        named = [(word.start(), names[word.group()]) for word in words if word.group() in names]
        says = _SAYS.search(sentence)
        if says and not _ANOTHER_WAY.search(sentence):
            before = [ids for start, ids in named if start < says.start()]
            by_pronoun = any(word.start() < says.start() and word.group().casefold() in _PRONOUNS for word in words)
            subject = set.union(*before) if before else topic if by_pronoun else set()
            found |= subject if len(subject) == 1 else set()
        topic = named[0][1] if named else topic
    return found


def speech_notes(canon: Mapping[str, Any]) -> list[str]:
    """``play_section_wordless_speaks:quests:<quest>:<person>`` for each quest that has somebody who does not speak say
    something."""
    people = lore_rows(canon, "characters")
    silent = {_s(person.get("id")) for person in people if _WORDLESS.search(_s(person.get("speech_style")))}
    if not silent:
        return []
    names = _names(people)
    return list(dict.fromkeys(
        f"play_section_wordless_speaks:quests:{_s(quest.get('id'))}:{who}"
        for quest in lore_rows(canon, "quests") for text in _told(quest)
        for who in sorted(speakers_in(text, names) & silent)))


def night_notes(simulation: Mapping[str, Any]) -> list[str]:
    """``play_section_night_above_a_days_wage:economy:<provider>`` for each bed of a world as it begins whose one night
    costs more than a day's wage at its market."""
    if not market_trade.active(simulation):
        return []
    world, notes = _d(simulation.get("world_model")), []
    for provider_id, row in sorted(_d(world.get("providers")).items()):
        beds = [_d(offer) for offer in _l(_d(world.get("offers")).get(provider_id))
                if _s(_d(offer).get("service_kind")) == "lodging"]
        stands_at = _d(_d(world.get("locations")).get(_s(_d(row).get("location_id"))))
        market = _s(land_of(stands_at).get("settlement")) if beds else ""
        if market and min(wares.price_of(simulation, {"provider_id": provider_id, **_d(row)}, offer)[0]
                          for offer in beds) > day_wage(simulation, market):
            notes.append(f"play_section_night_above_a_days_wage:economy:{provider_id}")
    return notes


__all__ = ["night_notes", "speakers_in", "speech_notes"]
