"""How the rules' lines word what the world names (the playtest: "Orik Stonewake offers A night's lodging")."""
from __future__ import annotations

import re
from collections.abc import Sequence

_ARTICLE = re.compile(r"^(A|An|The|Some)\b")


def listed(names: Sequence[str]) -> str:
    """Names in one breath: "the farms, the kilns and the watch"."""
    return " and ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else "".join(names)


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


def in_sentence(label: str) -> str:
    """A label as it reads inside a sentence: an article the world capitalized for a list ("A night's lodging") is
    lowered; a name ("Healing Potion") is kept as written."""
    return _ARTICLE.sub(lambda match: match.group(1).lower(), label.strip(), count=1)


def sentence(text: str) -> str:
    """A line as a sentence: its first letter a capital (a government named "the Civic Continuity Authority" opened
    its news in lower case)."""
    return text[:1].upper() + text[1:]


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
    phrase = re.sub(rf"^{re.escape(name)}\s+(?:is\s+)?", "", activity.strip()) if name else activity.strip()
    return to_the_player(phrase.rstrip("."))


__all__ = ["health_words", "in_sentence", "seen_doing", "sentence", "to_the_player"]
