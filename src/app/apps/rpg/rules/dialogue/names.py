"""Who knows the hero's name (Q-128, owner 2026-12-08): a person knows it once they have heard it.

They hear it when the hero says it to them or where they stand (the name in the hero's words, or the hero introducing
themself), or when someone present says it. The hero's companions and family know it. A person who has not heard it is never
told it: the line's writer gets the hero without a name, and speaks to them as a stranger.

Pure: it reads the campaign and the words of an exchange, and returns what holds or the change that records it.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import HeroNameHeard

# The hero gives their name without spelling it out: "I introduce myself", "I tell her my name".
_INTRODUCES = re.compile(r"\bintroduc\w*\b|\bmy name\b", re.IGNORECASE)
# A line that goes on to say a name: whose it says is the name given ("my name is Tam"), whoever the hero is.
_NAMED = re.compile(r"\b(?:my name(?:\s+is|['\u2019]s)|call me|(?:i am|i['\u2019]m) called)\s+\w"
                    r"|\bintroduc\w*\s+myself\b(?:\s+to\s[^.!?,]*?|\s+\w+ly)?\s+as\s+"
                    r"(?!(?:i|we|you|he|she|it|they|is|was|a|an|the|if|though|before|usual|well|best)\b)\w", re.IGNORECASE)


def _companions(simulation: Mapping[str, Any]) -> set[str]:
    party = _d(_sections.party_state_of(_d(_sections.player_state_of(simulation))))
    return {_s(_d(row).get("npc_id")) for row in _l(party.get("companions")) if _s(_d(row).get("npc_id"))}


def knows_hero_name(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether ``npc_id`` has heard the hero's name, travels with the hero, or is their family."""
    knowing = _l(_d(_sections.dialogue_of(simulation)).get("knows_hero_name"))
    return (npc_id in {_s(row) for row in knowing} or npc_id in _companions(simulation)
            or npc_id in K.close_kin(simulation, K.HERO))


def names_the_hero(words: str, name: str) -> bool:
    """Whether ``words`` say the hero's ``name``: the whole name, any case, or its first word as written (a first
    name that is also a word, "Will", counts only capitalised)."""
    name = name.strip()
    if not name or not words:
        return False
    if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", words, re.IGNORECASE):
        return True
    first = name.split()[0]
    return first != name and len(first) > 1 and re.search(rf"(?<!\w){re.escape(first)}(?!\w)", words) is not None


def gives_the_name(said: str, name: str) -> bool:
    """Whether the hero's line ``said`` gives their ``name``: says it, or has the hero introduce themself without
    naming anybody else ("my name is Tam" gives Tam's: stealth-and-intrigue.md, 6)."""
    if names_the_hero(said, name):
        return True
    return _INTRODUCES.search(said or "") is not None and _NAMED.search(said) is None


def tells_who_they_are(said: str, name: str) -> bool:
    """Whether the hero says outright that they are ``name`` ("I'm Lonewarrior", "my name is Lonewarrior"): what ends
    a false name, where only naming the hero doesn't ("do you know Lonewarrior?")."""
    return any(re.search(rf"\b(?:i am|i['\u2019]m|call me|name(?:\s+is|['\u2019]s)|myself(?:\s+as)?|called)\s+"
                         rf"{re.escape(form)}(?!\w)", said or "", re.IGNORECASE)
               for form in {name.strip(), name.strip().split()[0]} if form) if name.strip() else False


def hero_as_known(simulation: Mapping[str, Any], speaker_id: str, hero: Mapping[str, str],
                  said: str = "") -> dict[str, str]:
    """The ``hero`` as ``speaker_id`` knows them: without their name unless the speaker has heard it, hears it in the
    line ``said`` now, or knows the hero on sight (``word.reputation.recognizes``: the hero ``known`` or ``famous`` where
    they are; news-and-reputation.md, Q-416). Family are told what the hero is to them (``to_them``: "their child"; a
    playthrough's mother answered her own child as a stranger). Somebody who takes them for another
    (stealth-and-intrigue.md, 3) knows only that other: the name they were given and what they see. The names list is
    never written here."""
    from app.apps.rpg.foundation.state.kin import kin_of
    from app.apps.rpg.rules.intrigue.seen_as import COVERED, seen_as
    from app.apps.rpg.rules.intrigue.state import words
    from app.apps.rpg.rules.word.reputation import recognizes

    seen = seen_as(simulation, speaker_id)
    if seen.fooled:
        looks = words(simulation, seen.look)
        if seen.kind == COVERED:
            looks = f"{looks}, their face hidden" if looks else "somebody whose face is hidden"
        return {**({"name": seen.name} if seen.name else {}), **({"looks_like": looks} if looks else {}),
                **({"pronouns": _s(hero.get("pronouns"))} if _s(hero.get("pronouns")) else {})}
    shown = dict(hero)
    if word := _s(_d(kin_of(simulation, speaker_id).get(K.HERO)).get("word")):
        shown["to_them"] = f"their {word.replace('_', ' ')}"
    name = _s(shown.get("name"))
    says = names_the_hero(said, name) or (gives_the_name(said, name) and not _given_another(simulation, speaker_id))
    if name and not (says or knows_hero_name(simulation, speaker_id) or recognizes(simulation, speaker_id)):
        del shown["name"]
    return {**shown, **_under_it(simulation, speaker_id)}


def _given_another(simulation: Mapping[str, Any], speaker_id: str) -> bool:
    """Whether they were given another name for the hero as the hero goes now, believed or not: with a bare face any
    they still keep, though nobody here goes by it."""
    from app.apps.rpg.rules.intrigue.reading import heard
    from app.apps.rpg.rules.intrigue.state import look_now, looked, worn

    return bool(heard(simulation, speaker_id, look_now(simulation))
                or not worn(simulation) and looked(simulation, speaker_id, look_now(simulation)).get("names"))


def _under_it(simulation: Mapping[str, Any], speaker_id: str) -> dict[str, str]:
    """For somebody who knows the hero under a look or a false name: how the hero goes, and whether they let it show
    (stealth-and-intrigue.md, 18)."""
    from app.apps.rpg.rules.intrigue.reading import heard, whom_of
    from app.apps.rpg.rules.intrigue.seen_as import disguised
    from app.apps.rpg.rules.intrigue.state import look_now, words

    if not disguised(simulation):
        return {}
    look = look_now(simulation)
    parts = [words(simulation, look), f"calling themself {name}" if (name := heard(simulation, speaker_id, look)) else ""]
    goes = ", ".join(part for part in parts if part)
    if not goes:
        return {}
    quiet = whom_of(simulation, speaker_id).knew
    return {"goes_as": goes, **({"they_keep_quiet": "they know who this is and keep it to themself: they let nothing "
                                                     "of it show and don't say the hero's name"} if quiet else {})}


def unnamed(value: Any, name: str) -> Any:
    """``value`` (a scene's lines, as the writer is told them) with the hero's ``name`` put as "the hero": what a
    speaker who has not heard it is told of what went on around them."""
    if isinstance(value, str):
        return re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", "the hero", value, flags=re.IGNORECASE) if name else value
    if isinstance(value, Mapping):
        return {key: unnamed(item, name) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [unnamed(item, name) for item in value]
    return value


def hears_hero_name(simulation: Mapping[str, Any], speaker_id: str, name: str, said: str,
                    answer: str, given: str = "") -> HeroNameHeard | None:
    """Who hears the hero's ``name`` in an exchange with ``speaker_id`` (the hero's line ``said``, their ``answer``):
    the speaker and everyone present, when either line gives it; ``None`` when no one new does. ``given`` is the name
    the line was read to give: where it is another, only the hero's own name said outright counts. An introduction without a name tells
    nothing to somebody who was given another."""
    from app.apps.rpg.rules.intrigue.seen_as import disguised, fooled

    another = bool(given.strip()) and given.strip().casefold() in said.casefold() and not names_the_hero(given, name)
    outright = names_the_hero(said, name) or names_the_hero(answer, name)
    if not name.strip() or not (outright or not another and gives_the_name(said, name)):
        return None
    present = _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids"))
    hearers = dict.fromkeys([speaker_id, *(_s(npc_id) for npc_id in present if _s(npc_id))])
    new = tuple(npc_id for npc_id in hearers if npc_id and not knows_hero_name(simulation, npc_id))
    if not outright:
        new = tuple(npc_id for npc_id in new if not _given_another(simulation, npc_id))
    if disguised(simulation):  # whoever takes the hero for somebody else hears of a Lonewarrior, not that this is one
        new = tuple(npc_id for npc_id in new if not fooled(simulation, npc_id))
    return HeroNameHeard(npc_ids=new) if new else None


__all__ = ["gives_the_name", "hears_hero_name", "hero_as_known", "knows_hero_name", "names_the_hero", "tells_who_they_are",
           "unnamed"]
