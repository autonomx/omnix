"""Whom and what a typed line names: the people it calls or is said to, here or elsewhere, and the places. Only names are
matched, against the scene; what the line means is the intent call's to read (``intent``)."""
from __future__ import annotations

import re
from typing import Any

from app.apps.rpg.foundation.state.people import is_title
from app.apps.rpg.rules.intent.reading import SceneView

_PUT_TO = re.compile(r"^\W*(?:i|we)\s+(?:ask|tell|greet|thank|beg|(?:say|talk|speak|call(?: out)?)(?: \w+)? (?:to|with))\s+(.+)", re.I | re.S)
_HANDS = r"(?:give|hand|offer|pass|bring|return)"


def words_of(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def spoken_names(entity: Any) -> tuple[str, ...]:
    """What a line may call someone by: the scene's names for them and, of a full name with its title ("Dr. Selene
    Kade"), the name without it, the title with either name, and the surname. "Nadi Vale, what do you know of the
    pumps?", with Inspector Nadi Vale across the city, was answered by whoever stood there."""
    names = list(entity.names)
    full = names[0].split() if names and entity.kind == "person" else []
    titled = 0
    while titled < len(full) - 1 and is_title(full[titled]):
        titled += 1
    title, rest = " ".join(full[:titled]), full[titled:]
    if len(rest) > 1:
        ranks = [title, *(part for part in full[0].split("-") if titled == 1 and "-" in full[0])]
        names += [" ".join(rest), rest[-1], *(f"{rank} {name}" for rank in ranks if rank for name in (rest[0], rest[-1]))]
    return tuple({name.casefold(): name for name in names}.values())


def named_in(entity: Any, said: str) -> bool:
    """Whether the line ``said`` (its words, spaced) names ``entity``: by a name of theirs, or a person or a
    group by a part of it ("the Red Knives" for the Red Knives Union, whose lore no line could recall)."""
    names = [words_of(name) for name in entity.names]
    parts = [part for part in names[0].split() if len(part) > 3] if names and entity.kind in {"person", "group"} else []
    return any(name and f" {name} " in said for name in (*names, *parts))


def called(scene: SceneView, text: str, *, here: bool = True) -> str:
    """The one person here (or, with ``here`` false, elsewhere) a line opens or closes by calling ("Tamsin Calder, what
    do you make of it?"), by the longest name that fits; "" when no one is, or the name could be two people's."""
    said = " ".join(text.casefold().split()).strip("\"\u201c\u201d")
    best: dict[int, set[str]] = {}
    for entity in scene.entities:
        for name in spoken_names(entity) if entity.kind == "person" and bool(entity.here) is here else ():
            call = " ".join(name.casefold().split())
            if call and (said.startswith(f"{call},") or said.rstrip(" ?!.").endswith(f", {call}")):
                best.setdefault(len(call), set()).add(entity.entity_id)
    found = best[max(best)] if best else set()
    return found.pop() if len(found) == 1 else ""


def _away_at(scene: SceneView, after: str) -> str:
    """The one person elsewhere whom ``after`` (words) opens by naming, by the longest name that fits; "" for someone
    here, two people's name, or a thing of theirs ("Bran's story")."""
    after = f"{after} "
    found: dict[int, dict[str, bool]] = {}
    for entity in scene.of("person"):
        for name in spoken_names(entity):
            call = words_of(name)
            if call and after.startswith(f"{call} ") and not after.startswith(f"{call} s "):
                found.setdefault(len(call), {})[entity.entity_id] = bool(entity.here)
    best = found[max(found)] if found else {}
    return next(iter(best)) if len(best) == 1 and not any(best.values()) else ""


def put_to_away(scene: SceneView, text: str) -> str:
    """The one person elsewhere a line is said to ("I ask Zada Nwosu what Ysolt wanted"; "Nadi Vale, what's the
    news?"), "" when it is to no one or to someone here. One it only asks about is not the one it is said to."""
    said = _PUT_TO.match(text)
    if said is not None:
        return _away_at(scene, words_of(said[1]))
    return "" if called(scene, text) else called(scene, text, here=False)


def put_to_here(scene: SceneView, text: str) -> str:
    """The one person here a line is said to ("I ask Brother Static what he makes of the crowd"), by the longest name
    that fits; "" when it is said to no one, to someone elsewhere, or the name could be two people's."""
    said = _PUT_TO.match(text)
    after, best = f"{words_of(said[1])} " if said is not None else "", dict[int, set[str]]()
    for entity in scene.of("person", here=True) if after else ():
        for name in spoken_names(entity):
            call = words_of(name)
            if call and after.startswith(f"{call} ") and not after.startswith(f"{call} s "):
                best.setdefault(len(call), set()).add(entity.entity_id)
    found = best[max(best)] if best else set()
    return next(iter(found)) if len(found) == 1 and not put_to_away(scene, text) else ""


def given_to_away(scene: SceneView, text: str) -> str:
    """The one person elsewhere something is handed to ("I give my cloak to Dr. Kade", "I hand Kade the cloak"); ""
    when it is to someone here, or to no one named."""
    said = words_of(text)
    for start in re.finditer(rf"\b{_HANDS}\b (?=\w)|\bto (?=\w)", said):
        if away := _away_at(scene, said[start.end():]):
            return away
    return ""


def named_here(scene: SceneView, text: str) -> list[str]:
    """The people here a line names in full, in the scene's order."""
    said = f" {words_of(text)} "
    return [entity.entity_id for entity in scene.of("person", here=True)
            if any(words_of(name) and f" {words_of(name)} " in said for name in entity.names)]


_BUYS = re.compile(r"^\W*(?:i|we)(?: will|'ll|'d like to| each)? (?:buy|order|purchase|eat|drink|have|get|take)\b", re.I)
_COUNTS = {word: count for count, word in enumerate("one two three four five six seven eight nine ten".split(), 1)}


def bought_by_name(scene: SceneView, text: str) -> tuple[str, int | None]:
    """The one thing on sale here that a line of buying or eating names by its own name, and how many of it ("I buy
    three plain meals from the Provisions stall"); ``("", None)`` when it names none, or two sellers' alike."""
    said = words_of(text)
    if not _BUYS.match(text) or text.rstrip(" \"\u201d").endswith("?"):
        return "", None
    found: dict[int, dict[str, int | None]] = {}
    for offer in scene.of("offer", here=True):
        name = re.sub(r"^(?:an?|the) ", "", words_of(offer.names[0]) if offer.names else "")
        named = re.search(rf"(?:\b(\w+) )?\b{re.escape(name)}(?:e?s)?\b", said) if name else None
        if named is not None:
            before = named[1] or ""
            found.setdefault(len(name), {})[offer.entity_id] = int(before) if before.isdecimal() else _COUNTS.get(before)
    best = found[max(found)] if found else {}
    return next(iter(best.items())) if len(best) == 1 else ("", None)


_HIRES = re.compile(r"^\W*(?:i|we)(?: will|'ll|'d like to| want to)? (?:hire|rent|lease|borrow)\b", re.I)
_DAYS = re.compile(r"\b(\w+) days?\b", re.I)


def hired_by_name(scene: SceneView, offer_id: str, text: str) -> tuple[str, int]:
    """The hire a line means by a ride on offer, and for how many days ("I hire a cargo drone for four days" bought
    four drones outright): the same seller's hire where the ride itself was read; ``("", 1)`` when nothing is hired."""
    seller, _, ware = offer_id.rpartition(":")
    hire = offer_id if ware.startswith("hire_") else f"{seller}:hire_{ware}" if _HIRES.match(text) else ""
    offer = scene.entity(hire) if hire else None
    if offer is None or offer.kind != "offer":
        return "", 1
    said = _DAYS.search(text)
    word = said[1].casefold() if said else ""
    return hire, max(1, min(30, int(word) if word.isdecimal() else _COUNTS.get(word, 1)))


def place_named(scene: SceneView, text: str, near: bool = False) -> str:
    """The one place elsewhere the line names in full, by the longest name that fits; "" when none is, or two are. ``near``
    takes the places next to this one too (a scene's ``here``), which the reading names by itself."""
    said = f" {words_of(text)} "
    named: dict[int, set[str]] = {}
    for entity in scene.entities:
        for name in entity.names if entity.kind == "place" and entity.entity_id != scene.place_id and (near or not entity.here) else ():
            call = words_of(name)
            if call and f" {call} " in said:
                named.setdefault(len(call), set()).add(entity.entity_id)
    found = named[max(named)] if named else set()
    return found.pop() if len(found) == 1 else ""


_FULL_NAME = re.compile(r"[A-Z][\w-]+(?: [A-Z][\w-]+)+")


def _someone_else(entity: Any, text: str) -> bool:
    """Whether every name in the line that shares a word with this person's is somebody else's: "Harrow Vell", of the
    gang that had just gone, was told that Gil Harrow is at home."""
    own = {word for name in entity.names for word in words_of(name).split()}
    rest, others = text, 0
    for found in _FULL_NAME.finditer(text):
        words = [word for word in found.group(0).split() if not is_title(word)]
        if not text[:found.start()].strip():
            words = [word for at, word in enumerate(words) if at or set(words_of(word).split()) <= own]  # a line's first word
        shares = [set(words_of(word).split()) <= own for word in words]
        if any(shares) and not all(shares):
            rest, others = rest.replace(found.group(0), " "), others + 1
    return others > 0 and not named_in(entity, f" {words_of(rest)} ")


def away_named(scene: SceneView, text: str) -> str:
    """The one person elsewhere the line names ("I go to Inspector Vale."), when it names no one here; "" otherwise."""
    said = f" {words_of(text)} "
    named = [entity for entity in scene.entities if entity.kind == "person" and named_in(entity, said)
             and not _someone_else(entity, text)]
    return named[0].entity_id if len({entity.entity_id for entity in named}) == 1 and not named[0].here else ""


__all__ = ["away_named", "bought_by_name", "called", "given_to_away", "hired_by_name", "named_here", "named_in", "place_named", "put_to_away", "put_to_here",
           "spoken_names", "words_of"]
