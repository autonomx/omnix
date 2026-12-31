"""How the rules' lines word what the world names (the playtest: "Orik Stonewake offers A night's lodging")."""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

_ARTICLE = re.compile(r"^(A|An|The|Some)\b")
_TWO_ARTICLES = re.compile(r"\b([Tt]he|[Yy]our|[Mm]y|[Tt]heir|[Hh]is|[Aa]n?) (?:The|An?) (?=[A-Z])")


def listed(names: Sequence[str]) -> str:
    """Names in one breath: "the farms, the kilns and the watch"."""
    return " and ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else "".join(names)


def listed_lines(lines: Sequence[str]) -> str:
    """Written lines in one breath, without the full stops they end in; apart from each other where one has commas of
    its own ("Marrow from the Pit, a share of the reserve; the party is remembered")."""
    bare = [line.strip().rstrip(".") for line in lines]
    return "; ".join(bare) if any("," in line for line in bare) else listed(bare)


def first_sentences(text: str, most: int) -> str:
    """``text`` cut to ``most`` characters at the end of a sentence; after a word where no sentence ends in time."""
    if len(text) <= most:
        return text
    cut = text[:most]
    end = max(cut.rfind(mark) for mark in ".!?")
    return cut[:end + 1] if end > 40 else cut.rsplit(" ", 1)[0] + " ..."


def whole_sentences(text: str) -> str:
    """A text once cut in the middle of a sentence ("reading a name aloud from"), as far as its last whole one."""
    end = max(text.rfind(mark) for mark in ".!?")
    return text if end <= 40 or not text[end + 1:].strip(" \"'\u201d\u2019)") else text[:end + 1]


def the(name: str) -> str:
    """A name after "the", said once: "the Resin Queen" is not told as "the the Resin Queen"."""
    return name if name.casefold().startswith("the ") else f"the {name}"


def one_article(text: str) -> str:
    """A line whose rule put an article before a name that has its own: "You pick up the The Sounding Sheet"."""
    return _TWO_ARTICLES.sub(r"\1 ", text)


def does(name: str, words: str, *, its: bool = True) -> str:
    """What ``name`` does, its verb first, as many or as one: "The Heartbeat Wardens rejects every answer" is told as
    "reject". ``its``: "its" in ``words`` is the one named, and is "their" for many."""
    head = name.split(" of ")[0].rstrip()
    if not name.casefold().startswith("the ") or not head.endswith("s") or head.endswith(("ss", "us", "is")):
        return words
    verb, _, rest = words.partition(" ")
    verb = {"has": "have", "is": "are"}.get(verb) or re.sub(r"(?:(?<=ss)e|(?<=[xo])e|(?<=[sc]h)e)?s$", "", verb)
    rest = re.sub(r"\bits\b", "their", rest) if its else rest
    return f"{verb} {rest}".rstrip()


def none_of(name: str, where: str) -> str:
    """That a creature isn't somewhere: "No Wolf is here"; one named with "the" is one of a kind, and is told as such:
    "The Pulse-Sleeper is not here", never "No The Pulse-Sleeper"; of a kind named as many, one: "No Glass Wasp is"."""
    from app.apps.rpg.rules.ranks import one_named

    return f"{sentence(name)} is not {where}" if name.casefold().startswith("the ") else f"No {one_named(name)} is {where}"


def weakness_told(row: Mapping[str, Any], tried: str = "") -> str:
    """A creature's weakness (a row of its ``vulnerabilities``) in words: the one of its names that was ``tried``, its
    first when what was tried is none of them; all its names when nothing was. A world writes them as labels
    ("fed_marrow"), and all of one creature's stand in one row."""
    names = [str(alias) for alias in row.get("aliases") or () if alias] or [str(row.get("trigger_tag") or "")]
    if tried:
        names = [next((name for name in names if name.casefold() == tried.casefold().strip()), names[0])]
    return listed([name.replace("_", " ") for name in names])


def in_sentence(label: str) -> str:
    """A label as it reads inside a sentence: an article the world capitalized for a list ("A night's lodging") is
    lowered; a name ("Healing Potion") is kept as written."""
    return _ARTICLE.sub(lambda match: match.group(1).lower(), label.strip(), count=1)


def sentence(text: str) -> str:
    """A line as a sentence: its first letter a capital (a government named "the Civic Continuity Authority" opened
    its news in lower case)."""
    return text[:1].upper() + text[1:]


def stopped(text: str) -> str:
    """The world's own words closed with a full stop where their author left none ("Win the seal.", never "seal..")."""
    return text if text.rstrip().endswith((".", "!", "?", "…")) else f"{text}."


# "the hero" where it is the one doing: a sentence's or a clause's first words; its verb is put to "you".
_HERO_DOES = re.compile(r"(^|[.!?;:]\s+|[,\"]\s*|\b(?:whether|if|when|that|and|but|or|before|after|as|while|until|once|what|"
                        r"where|which|who|how|why|because|unless|than|time)\s+)(the hero)\s+(\w+)", re.IGNORECASE)
_HERO = re.compile(r"(^|[.!?]\s+)?\bthe hero('s)?(?!\w)", re.IGNORECASE)
_VERBS = {"is": "are", "was": "were", "has": "have", "does": "do", "goes": "go", "isn't": "aren't", "wasn't": "weren't"}
_KEPT = frozenset({"always", "perhaps", "sometimes", "this", "thus", "besides", "nonetheless", "nevertheless", "afterwards"})


# How someone's health shows to the eye: the least share left for each, best first.
_STANDS = ((1.0, "unhurt"), (0.7, "marked"), (0.4, "plainly hurt"), (0.2, "badly hurt"), (0.0, "close to falling"))


def health_words(hp: int, max_hp: int) -> str:
    """Health in words, never a number: "badly hurt"; "" for someone whose health isn't kept."""
    left = hp / max_hp if max_hp > 0 else None
    return "" if left is None else next((words for least, words in _STANDS if left >= least), _STANDS[-1][1])


def _yours(verb: str) -> str:
    low = verb.lower()
    if low in _VERBS:
        return _VERBS[low]
    if low in _KEPT or not low.endswith("s") or low.endswith("ss"):
        return verb
    if low.endswith("ies") and len(low) > 4:
        return verb[:-3] + "y"
    return verb[:-2] if low.endswith(("sses", "shes", "ches", "xes", "zes", "oes")) else verb[:-1]


def to_the_player(text: str) -> str:
    """A line a story wrote of "the hero", as the player reads it ("asks whether the hero is sure" is read "whether you
    are sure")."""
    def does(match: re.Match[str]) -> str:
        before, _, verb = match.groups()
        opens = not before or before.rstrip()[-1:] in {".", "!", "?"}
        return f"{before}{'You' if opens else 'you'} {_yours(verb)}"

    def other(match: re.Match[str]) -> str:
        opens, own = match.group(1), "r" if match.group(2) else ""
        return f"{opens or ''}{'You' if opens is not None else 'you'}{own}"

    return _HERO.sub(other, _HERO_DOES.sub(does, text))


def seen_doing(name: str, activity: str) -> str:
    """What someone is doing as it reads after their name: a story writes it as a whole sentence as often as a phrase
    ("Oren Pike (Oren Pike is waiting with an envelope, asking for the hero.)"), and of the hero, whom the player is."""
    phrase = re.sub(rf"^{re.escape(name)}\s+", "", activity.strip()) if name else activity.strip()
    phrase = re.sub(r"^is\s+", "", phrase)  # or as one with its subject left out: "is held at the cage"
    return to_the_player(phrase.rstrip("."))


__all__ = ["health_words", "in_sentence", "none_of", "seen_doing", "sentence", "stopped", "to_the_player", "weakness_told"]
