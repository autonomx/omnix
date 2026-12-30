"""What a telling is measured by, beyond one eval: whose pronouns it got wrong, and where it repeats itself
(improvements-after-vesper-9.md, 5). Deterministic, and counted, never gating."""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

_SENTENCE = re.compile(r"[^.!?\n]+")
_QUOTED = re.compile(r"[\"\u201c][^\"\u201d]*[\"\u201d]")
_CAPITAL = re.compile(r"[^\W\d_][\w'\u2019-]*")
_SHE = frozenset({"she", "her", "hers", "herself"})
_HE = frozenset({"he", "him", "his", "himself"})
_TITLES = frozenset({"the", "old", "captain", "doctor", "sister", "brother", "father", "mother", "lady", "lord", "master",
                     "sergeant", "warden", "elder", "of", "and"})


def name_words(people: Iterable[Mapping[str, Any]]) -> dict[str, set[str]]:
    """Each word that names somebody, with who it can name: "Mira" and "Kestrel" for Mira Kestrel, no title."""
    found: dict[str, set[str]] = {}
    for person in people:
        for word in _CAPITAL.findall(str(person.get("name") or "")):
            if word[:1].isupper() and len(word) > 2 and word.casefold() not in _TITLES:
                found.setdefault(word, set()).add(str(person["npc_id"]))
    return found


def people_named(text: str, people: Iterable[Mapping[str, Any]]) -> list[str]:
    """Which of ``people`` a telling names, speech and all, by any word of a name that is theirs alone."""
    names = name_words(people)
    said = {word.removesuffix("'s").removesuffix("\u2019s") for word in _CAPITAL.findall(text)}
    return sorted({next(iter(ids)) for word, ids in names.items() if len(ids) == 1 and word in said})


def wrong_pronouns(text: str, people: Iterable[Mapping[str, Any]]) -> list[str]:
    """The sentences that call somebody by pronouns that are not theirs. Only a sentence that names exactly one of
    ``people`` (``pronouns.told`` rows of everybody in the world) and holds a word for he or for she, none of them that
    person's: "Mira wipes his hands". Speech is left out: it speaks of others. One with none stated is wrong with either.
    A sentence that names one person and speaks of another unnamed is counted too, so what is found is read by hand."""
    rows = {str(person["npc_id"]): person for person in people}
    names = name_words(rows.values())
    found = []
    for sentence in _SENTENCE.findall(_QUOTED.sub(" ", text)):
        words = _CAPITAL.findall(sentence)
        named = [names[word.removesuffix("'s").removesuffix("\u2019s")] for word in words
                 if word.removesuffix("'s").removesuffix("\u2019s") in names]
        sure = {next(iter(ids)) for ids in named if len(ids) == 1}
        if len(sure) != 1 or any(not ids & sure for ids in named):
            continue
        lower = {word.casefold() for word in words}
        used = {said for said, own in (("she/her", _SHE), ("he/him", _HE)) if lower & own}
        if used and rows[next(iter(sure))].get("pronouns") not in used:
            found.append(" ".join(sentence.split()))
    return found


__all__ = ["name_words", "people_named", "wrong_pronouns"]
