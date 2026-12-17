"""The narrator's claims about the world's people's weddings, births and deaths (living-world.md, section 6; family.md,
section 12): a narration may say only what was committed. Matched by subject (Q-14): the sentence must make the named
person the one who died, wed or had a child, never merely name them beside such a word ("Ada's brother died" claims
nothing of Ada). What is committed is read from the turn's end: a death, a wedding or a child of any turn, this one
included."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K

NAME_LEAST = 3  # shorter names are too often ordinary words
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_HAS = r"(?:\s+(?:has|had|is|was|have|were))?"
_DIED = r"(?:died|dies|passed away|is dead|was dead|lies dead|lay dead|was buried|lies buried)"
_WED = r"(?:wed|wedded|married|was wed|was married|were wed|were married|got married|took a (?:husband|wife))"
_HAD_CHILD = r"(?:gave birth|had a (?:child|baby|son|daughter)|bore (?:a|him a|her a|them a) (?:child|son|daughter))"


def facts(simulation: Mapping[str, Any]) -> dict[str, dict[str, bool]]:
    """Each named person of the world (not the hero): whether they are dead, have ever wed, have a child."""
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
        held = found.setdefault(name, {"dead": False, "wed": False, "parent": False})
        held["dead"] |= _d(row).get("dead") is True  # two people of one name: either may be the one meant
        held["wed"] |= person in wed
        held["parent"] |= person in parents
    return found


def _patterns(name: str) -> dict[str, list[re.Pattern[str]]]:
    who = rf"\b{re.escape(name)}\b(?!['’]s)"
    owner = rf"\b{re.escape(name)}['’]s"
    pair = rf"{who}\s+and\s+[\w'’-]+"
    return {
        "dead": [re.compile(rf"{who}{_HAS}\s+{_DIED}\b", re.I),
                 re.compile(rf"(?:\bthe death of|\bthe late|\bmourn(?:s|ed|ing)?(?: for)?)\s+{who}", re.I),
                 re.compile(rf"{owner}\s+(?:death|funeral|grave|burial)\b", re.I)],
        "wed": [re.compile(rf"(?:{pair}|{who}){_HAS}\s+{_WED}\b", re.I),
                re.compile(rf"\b(?:wed|married|marries)\s+{who}", re.I),
                re.compile(rf"{owner}\s+(?:wedding|husband|wife|bride|groom)\b", re.I)],
        "parent": [re.compile(rf"(?:{pair}|{who}){_HAS}\s+{_HAD_CHILD}\b", re.I),
                   re.compile(rf"\b(?:born to|a child of|the child of|newborn of)\s+(?:[\w'’-]+\s+and\s+)?{who}",
                              re.I),
                   re.compile(rf"{owner}\s+(?:newborn|baby|infant)\b", re.I)],
    }


def claimed(text: str, known: Mapping[str, Mapping[str, bool]]) -> list[str]:
    """What ``text`` claims that wasn't committed, as ``"<name> <what>"``: a death, a wedding or a child."""
    words = {"dead": "died", "wed": "wed", "parent": "had a child"}
    found: list[str] = []
    for name, held in sorted(known.items(), key=lambda item: (-len(item[0]), item[0])):
        if all(held.get(key) for key in words) or name.lower() not in text.lower():
            continue
        for key, patterns in _patterns(name).items():
            if held.get(key):
                continue
            if any(pattern.search(sentence) for sentence in _SENTENCE.split(text) for pattern in patterns):
                claim = f"{name} {words[key]}"
                if claim not in found:
                    found.append(claim)
    return found


__all__ = ["claimed", "facts"]
