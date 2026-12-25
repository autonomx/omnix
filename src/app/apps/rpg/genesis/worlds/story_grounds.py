"""Whether what an old story tells the hero was there to be found (docs/rpg/design/finds-and-old-stories.md, section
10), beside ``story_checks``, which judges the rest of it.

Code can hold two things against the finds: a name, and a tie of somebody's own ("my brother") that the world has
nowhere. What the story says happened, and why, is held against each set of finds by World Forge's own call
(``old_story_reader.ungrounded``) and, for a story somebody wrote by hand, by a person. Pure.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

if TYPE_CHECKING:
    from .story_checks import World

_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_OWN_END = re.compile(r"['’]s?$")
_KIN = ("grandfather|grandmother|grandson|granddaughter|great-aunt|great-uncle|father|mother|brother|sister|husband|wife|"
        "son|daughter|uncle|aunt|cousin|nephew|niece|gran|grandad|dad|mam|mum")
_MY_KIN = re.compile(rf"\bmy\s+(?:(?:own|late|dead|old|poor|little|big|older|elder|younger|eldest|youngest)\s+)*({_KIN})s?\b",
                     re.IGNORECASE)
# What the world's records call the same person, where the line says it more shortly.
_SAME_KIN = {"gran": ("grandmother",), "grandad": ("grandfather",), "dad": ("father", "parent"), "mam": ("mother", "parent"),
             "mum": ("mother", "parent"), "father": ("parent",), "mother": ("parent",), "brother": ("sibling",),
             "sister": ("sibling",), "husband": ("partner", "spouse"), "wife": ("partner", "spouse"), "son": ("child",),
             "daughter": ("child",)}


def words_of(text: str) -> set[str]:
    """The words of ``text``, in small letters, with no 's behind them."""
    return {_OWN_END.sub("", word).lower() for word in _WORD.findall(text)}


def names_in(text: str) -> dict[str, str]:
    """The names ``text`` has, by their small letters: each word with a capital that no sentence begins with, and the
    same word wherever else it stands."""
    found: dict[str, str] = {}
    for match in _WORD.finditer(text):
        word, before = match.group(), text[:match.start()].rstrip(" ")
        if not word[0].isupper() or word == "I" or word[:2] in ("I'", "I’"):
            continue
        if before and before[-1] not in ".!?:\n\"“”‘(…":
            word = _OWN_END.sub("", word)
            found.setdefault(word.lower(), word)
    return found


def shown_by(piece: Mapping[str, Any], world: World, text_of: Callable[[Mapping[str, Any], World], str]) -> set[str]:
    """The words the hero has who holds a piece, whichever of its sources they had it from."""
    held = []
    for source in map(_d, _l(piece.get("sources"))):
        known = _d(world.knowledge.get(_s(source.get("id")))).get(_s(source.get("fact"))) if source.get("kind") == "person" else ""
        text = _s(_d(world.texts.get(text_of(source, world))).get("text"))
        held.append(words_of(" ".join((_s(source.get("line")) or _s(piece.get("line")), text, _s(known)))))
    return words_of(_s(piece.get("log"))) | (set.intersection(*held) if held else set())


def told_problems(story: Mapping[str, Any], pieces: Iterable[Mapping[str, Any]], world: World,
                  text_of: Callable[[Mapping[str, Any], World], str]) -> list[str]:
    """The names ``told`` has that somebody who holds only one set that is enough was never shown."""
    rows = {_s(piece.get("id")): shown_by(piece, world, text_of) for piece in pieces}
    told, truth = _s(story.get("told")), names_in(_s(story.get("truth")))
    written = {_OWN_END.sub("", word) for word in _WORD.findall(told) if word[0].isupper()}
    names = {**{word.lower(): word for word in sorted(written) if word.lower() in truth}, **names_in(told)}
    found = []
    for one in ([_s(name) for name in _l(row)] for row in _l(story.get("enough"))):
        shown = set().union(*(rows.get(name, set()) for name in one))
        unshown = sorted(name for key, name in names.items() if key not in shown and key not in world.names)
        if one and unshown:
            found.append(f"told names {', '.join(unshown)}, which {', '.join(one)} never show: show it in one of them, or "
                         "tell it without the name")
    return found


def tell_problems(story: Mapping[str, Any], pieces: Iterable[Mapping[str, Any]], world: World) -> list[str]:
    """What somebody who is told says of their own that the world has nowhere: a relative, or a name."""
    said = words_of(" ".join([_s(story.get("truth")), _s(story.get("told")), *(_s(piece.get("log")) for piece in pieces)]))
    people = {word for row in world.people.values() for word in words_of(_s(_d(row).get("name")))}
    found = []
    for row in map(_d, _l(story.get("comes_of_it"))):
        npc = _s(row.get("npc"))
        if row.get("kind") != "tell" or npc not in world.people:
            continue
        own = words_of(" ".join((_in_full(world.people[npc]), *map(_s, _d(world.knowledge.get(npc)).values()))))
        spoken = " ".join((_s(row.get("line")), _s(row.get("memory"))))
        for kin in dict.fromkeys(match.lower() for match in _MY_KIN.findall(spoken)):
            if not own & {kin, *_SAME_KIN.get(kin, ())}:
                found.append(f"{npc} speaks of their {kin}, whom the world has nowhere: write it among what they know")
        found += [f"{npc} speaks of {name}, whom neither the story nor the world has" for key, name in names_in(spoken).items()
                  if key not in said | people | own | set(world.names)]
    return found


def _in_full(value: Any) -> str:
    """Every word of a person's row."""
    if isinstance(value, Mapping):
        return " ".join(_in_full(child) for child in value.values())
    if isinstance(value, (list, tuple)):
        return " ".join(map(_in_full, value))
    return value if isinstance(value, str) else ""


__all__ = ["names_in", "shown_by", "tell_problems", "told_problems", "words_of"]
