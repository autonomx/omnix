"""The narrator's claims about the world's people's weddings, births and deaths (living-world.md, section 6; family.md,
section 12): a narration may say only what was committed. Matched by subject (Q-14), for precision over reach, since a
false refusal costs the narrator a revision:

- the sentence makes the named person the one who died, wed or had a child, never merely names them beside such a
  word ("Ada's brother died" claims nothing of Ada);
- the verb ends its clause, or a word of when, where, how or with whom follows it ("Tom died at dawn", "died of a
  fever"; never "died laughing", "dead to the world", "married to the sea", "had a child's fear");
- a hedged sentence claims nothing ("if you go, Mara dies", "Tom nearly died", "would have wed");
- a name matches as written (a person named Hope is not "all hope died"); a single word of a longer name ("Thorin" of
  "Thorin Ironfist") not at a sentence's start unless the whole name is in the text.

What is committed is read from the turn's end: a death, a wedding or a child of any turn, this one included. The
model's other claims stay the ledger's (``narrative_engine/claims.py``)."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K

NAME_LEAST = 3  # shorter names are too often ordinary words
TITLES = frozenset({"The", "Old", "Young", "Little", "Big", "Lady", "Lord", "Sir", "Dame", "Captain", "Master",
                    "Mistress", "Mother", "Father", "Brother", "Sister", "Elder", "Saint", "Widow", "Uncle", "Aunt",
                    "Granny", "Grandmother", "Grandfather", "Goodwife", "Goodman", "Cousin", "Mister", "Madam"})
WORDS = {"dead": "died", "wed": "wed", "parent": "had a child"}
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_HEDGED = re.compile(r"\b(?:if|unless|lest|else|otherwise|would|could|might|may|will|shall|should|must|nearly|"
                     r"almost|never|not|no|perhaps|maybe|rumou?r|rumou?red|say|says|said|whisper|whispers|"
                     r"fear|fears|feared|hope|hopes|wish|wishes|dream|dreams|dreamt|dreamed|whether|ask|asks|"
                     r"asked|wonder|wonders|wondered)\b|n't\b", re.I)
_HEDGED_AFTER = re.compile(r"\b(?:would|could|might|may|will|shall|should|or\s+so)\b", re.I)  # "Tom's death would"
_QUESTION = re.compile(r"\?\s*[\"'”’)]?\s*(?:,|$)|\?[\"'”’]")  # "Tom died?" you ask
_TO_BE = r"(?i:\s+(?:has|had|is|was|have|were))?"
_ENDS = r"(?=\s*(?:[.,;:!?\u2014)\"\u201d]|$))"  # the clause ends
_WHEN_WHERE = (r"(?i:in|at|on\s+(?:the|a|that|this)|last|this|that|yesterday|today|tonight|before|"
               r"after|during|of|from|beside|under|among|by|with|years?|days?|weeks?|months?|ago|since|alone|"
               r"peacefully|quietly)")
_THEN = rf"(?:{_ENDS}|(?=\s+{_WHEN_WHERE}\b))"
_DIED = r"(?i:died|dies|passed\s+away|passes\s+away|is\s+dead|was\s+dead|lies\s+dead|lay\s+dead)"
_WED = r"(?i:wed|weds|wedded|married|marries|was\s+wed|was\s+married|were\s+wed|were\s+married|got\s+married)"
_WED_TO = r"(?=\s+(?i:to)\s+[A-Z])"  # "married to Mara": a person; "married to the sea" is not
_HAD_CHILD = (r"(?i:gave\s+birth|gives\s+birth|had\s+a\s+(?:child|baby|son|daughter)(?!['\u2019]s)|"
              r"bore\s+(?:a|him\s+a|her\s+a|them\s+a)\s+(?:child|son|daughter)(?!['\u2019]s))")
_APOSTROPHE = "['\u2019]"
_CONNECTORS = frozenset({"of", "the", "from", "o'", "de", "van", "von", "da", "di", "du", "le", "la"})


def facts(simulation: Mapping[str, Any]) -> dict[str, dict[str, bool]]:
    """Each named person of the world (not the hero, not a newborn still unnamed), by their name and each word of a
    longer one: whether they are dead, have ever wed, have a child; ``word`` when the key is only ever a word of a
    longer name. Two people of one name or word: either may be the one meant."""
    everyone = K.people(simulation)
    ties = list(K.ties(simulation, include_ended=True).values())
    wed = {_s(tie.get(end)) for tie in ties if tie.get("kind") == "partner"
           and (tie.get("state") in ("wed", "separated") or tie.get("wed") is not None) for end in ("a", "b")}
    parents = {_s(tie.get("a")) for tie in ties if tie.get("kind") == "parent"}
    found: dict[str, dict[str, bool]] = {}
    for person, row in sorted(everyone.items()):
        name = _s(_d(row).get("name")).strip()
        if len(name) < NAME_LEAST or person == K.HERO or _d(row).get("unnamed") is True:
            continue
        mine = {"dead": _d(row).get("dead") is True, "wed": person in wed, "parent": person in parents}
        for key, word in name_words(name):
            held = found.setdefault(key, {"dead": False, "wed": False, "parent": False, "word": True})
            for what, value in mine.items():
                held[what] |= value
            held["word"] &= word
    return found


def name_words(name: str) -> list[tuple[str, bool]]:
    """The full name, and each capitalized word of a longer one before any connector, titles aside ("Thorin
    Ironfist": "Thorin", "Ironfist"; "Ada of Harrowgate": "Ada"; "Hal the Cooper": "Hal")."""
    words = name.split()
    if len(words) < 2:
        return [(name, False)]
    own: list[str] = []
    for word in words:
        if word.lower() in _CONNECTORS:
            break
        own.append(word)
    return [(name, False), *((word, True) for word in own if len(word) >= NAME_LEAST and word[:1].isupper()
                             and word.isalpha() and word not in TITLES)]


def _patterns(name: str) -> dict[str, list[re.Pattern[str]]]:
    who = rf"\b{re.escape(name)}\b(?!{_APOSTROPHE}s)"
    owner = rf"\b{re.escape(name)}{_APOSTROPHE}s"
    pair = rf"{who}\s+(?i:and)\s+[A-Z][\w'\u2019-]*"
    return {
        "dead": [re.compile(rf"{who}{_TO_BE}\s+{_DIED}{_THEN}"),
                 re.compile(rf"(?i:\bthe\s+death\s+of|\bthe\s+late|\bmourn(?:s|ed|ing)?(?:\s+for)?)\s+{who}"),
                 re.compile(rf"{owner}\s+(?i:funeral|burial|death(?!\s+(?:grip|glare|stare|wish|knell|rattle|mask|"
                            rf"blow|toll|sentence|warrant|threat|trap)\b))\b")],
        "wed": [re.compile(rf"(?:{pair}|{who}){_TO_BE}\s+{_WED}(?:{_THEN}|{_WED_TO})"),
                re.compile(rf"(?i:\b(?:wed|weds|married|marries))\s+{who}"),
                re.compile(rf"{owner}\s+(?i:wedding|husband|wife|bride|groom)\b")],
        "parent": [re.compile(rf"(?:{pair}|{who}){_TO_BE}\s+{_HAD_CHILD}(?:{_THEN}|(?=\s+(?i:to)\b))"),
                   re.compile(rf"(?i:\b(?:born\s+to|newborn\s+of))\s+(?:[A-Z][\w'\u2019-]*\s+(?i:and)\s+)?{who}"),
                   re.compile(rf"{owner}\s+(?i:newborn){_THEN}")],
    }


def _counts(match: re.Match[str], sentence: str, *, word: bool, whole: bool) -> bool:
    """The match is a claim: not hedged, and a single word of a longer name not opening the sentence unless the whole
    name is in the text."""
    if _QUESTION.search(sentence) or _HEDGED.search(sentence[:match.start()]):  # a question claims nothing
        return False
    if _HEDGED_AFTER.search(sentence[match.end():]):  # "Tom's death would break Mara", "or so the story goes"
        return False
    return not (word and not whole and not sentence[:match.start()].strip())


def claimed(text: str, known: Mapping[str, Mapping[str, bool]]) -> list[str]:
    """What ``text`` claims that wasn't committed, as ``"<name> <what>"``: a death, a wedding or a child."""
    found: list[str] = []
    sentences = _SENTENCE.split(text)
    for name, held in sorted(known.items(), key=lambda item: (-len(item[0]), item[0])):
        if all(held.get(key) for key in WORDS) or name not in text:
            continue
        word = held.get("word") is True
        whole = word and any(other in text for other, row in known.items()
                             if other != name and row.get("word") is not True and name in other.split())
        for key, patterns in _patterns(name).items():
            if held.get(key):
                continue
            if any(_counts(match, sentence, word=word, whole=whole)
                   for sentence in sentences for pattern in patterns for match in pattern.finditer(sentence)):
                claim = f"{name} {WORDS[key]}"
                if claim not in found:
                    found.append(claim)
    return found


__all__ = ["TITLES", "WORDS", "claimed", "facts", "name_words"]
