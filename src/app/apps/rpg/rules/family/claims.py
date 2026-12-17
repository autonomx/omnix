"""The narrator's claims about the world's people's weddings, births and deaths (living-world.md, section 6; family.md,
section 12): a narration may say only what was committed. Matched by subject (Q-14): the sentence must make the named
person the one who died, wed or had a child, never merely name them beside such a word ("Ada's brother died" claims
nothing of Ada). What is committed is read from the turn's end: a death, a wedding or a child of any turn, this one
included. A name matches as written (a person named Hope is not "all hope died"), the words around it in any case;
figures of speech stay out ("dead tired", "died away", "buried in work", "a grave look", "if you go, she dies")."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K

NAME_LEAST = 3  # shorter names are too often ordinary words
TITLES = frozenset({"The", "Old", "Young", "Little", "Big", "Lady", "Lord", "Sir", "Dame", "Captain", "Master",
                    "Mistress", "Mother", "Father", "Brother", "Sister", "Elder", "Saint"})
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_TO_BE = r"(?i:\s+(?:has|had|is|was|have|were))?"
_NOT_FIGURATIVE = (r"(?!\s+(?:tired|set|serious|certain|sure|still|silent|quiet|on|wrong|right|drunk|asleep|centre|"
                   r"center|ahead|last|even|of)\b)")
_DIED = rf"(?i:(?:died|passed away)(?!\s+(?:away|down|out|off)\b)|(?:is|was|lies|lay)\s+dead{_NOT_FIGURATIVE})"
_WED = r"(?i:wed|wedded|married|was wed|was married|were wed|were married|got married|took a (?:husband|wife))"
_HAD_CHILD = (r"(?i:gave birth|had a (?:child|baby|son|daughter)|"
              r"bore (?:a|him a|her a|them a) (?:child|son|daughter))")
_APOSTROPHE = "['\u2019]"


def facts(simulation: Mapping[str, Any]) -> dict[str, dict[str, bool]]:
    """Each named person of the world (not the hero), by their name and each word of a longer one: whether they are
    dead, have ever wed, have a child. Two people of one name or word: either may be the one meant."""
    everyone = K.people(simulation)
    ties = list(K.ties(simulation, include_ended=True).values())
    wed = {_s(tie.get(end)) for tie in ties if tie.get("kind") == "partner"
           and (tie.get("state") in ("wed", "separated") or tie.get("wed") is not None) for end in ("a", "b")}
    parents = {_s(tie.get("a")) for tie in ties if tie.get("kind") == "parent"}
    found: dict[str, dict[str, bool]] = {}
    for person, row in sorted(everyone.items()):
        name = _s(_d(row).get("name")).strip()
        if len(name) < NAME_LEAST or person == K.HERO:
            continue
        mine = {"dead": _d(row).get("dead") is True, "wed": person in wed, "parent": person in parents}
        for key in _keys(name):
            held = found.setdefault(key, {"dead": False, "wed": False, "parent": False})
            for what, value in mine.items():
                held[what] |= value
    return found


def _keys(name: str) -> list[str]:
    """The full name, and each capitalized word of a longer one that is no title ("Thorin Ironfist": "Thorin",
    "Ironfist"), so "Thorin died" is checked too."""
    words = name.split()
    if len(words) < 2:
        return [name]
    return [name, *(word for word in words if len(word) >= NAME_LEAST and word[:1].isupper() and word.isalpha()
                    and word not in TITLES)]


def _patterns(name: str) -> dict[str, list[re.Pattern[str]]]:
    who = rf"\b{re.escape(name)}\b(?!{_APOSTROPHE}s)"
    owner = rf"\b{re.escape(name)}{_APOSTROPHE}s"
    pair = rf"{who}\s+(?i:and)\s+[\w'\u2019-]+"
    return {
        "dead": [re.compile(rf"{who}{_TO_BE}\s+{_DIED}"),
                 re.compile(rf"(?i:\bthe death of|\bthe late|\bmourn(?:s|ed|ing)?(?: for)?)\s+{who}"),
                 re.compile(rf"{owner}\s+(?i:death|funeral|burial)\b")],
        "wed": [re.compile(rf"(?:{pair}|{who}){_TO_BE}\s+{_WED}\b"),
                re.compile(rf"(?i:\b(?:wed|married|marries))\s+{who}"),
                re.compile(rf"{owner}\s+(?i:wedding|husband|wife|bride|groom)\b")],
        "parent": [re.compile(rf"(?:{pair}|{who}){_TO_BE}\s+{_HAD_CHILD}\b"),
                   re.compile(rf"(?i:\b(?:born to|a child of|the child of|newborn of))\s+"
                              rf"(?:[\w'\u2019-]+\s+(?i:and)\s+)?{who}"),
                   re.compile(rf"{owner}\s+(?i:newborn|baby|infant)\b")],
    }


def claimed(text: str, known: Mapping[str, Mapping[str, bool]]) -> list[str]:
    """What ``text`` claims that wasn't committed, as ``"<name> <what>"``: a death, a wedding or a child."""
    words = {"dead": "died", "wed": "wed", "parent": "had a child"}
    found: list[str] = []
    sentences = _SENTENCE.split(text)
    for name, held in sorted(known.items(), key=lambda item: (-len(item[0]), item[0])):
        if all(held.get(key) for key in words) or name not in text:
            continue
        for key, patterns in _patterns(name).items():
            if held.get(key):
                continue
            if any(pattern.search(sentence) for sentence in sentences for pattern in patterns):
                claim = f"{name} {words[key]}"
                if claim not in found:
                    found.append(claim)
    return found


__all__ = ["TITLES", "claimed", "facts"]
