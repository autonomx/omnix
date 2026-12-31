"""What may be said: the one filter between a world's secrets and anything shown to the player or sent to a model.

A secret is a person's ``secrets`` or a lore entity's ``hidden_truth``. Two tests, for two kinds of text:

- A line a model wrote may paraphrase a secret: it repeats one when it holds it whole, every meaning word of a short
  one, or most of the words of a long one (``names_a_secret``, ``sayable``: the dialogue plan's).
- An author's own text tells a secret in the secret's own words: a sentence does when it repeats a run of five of its
  words in order, or a short one whole (``without_secrets``, ``public_canon``). Sharing a few nouns with a secret is
  no telling (the review: the starter town's quest objective, "find ... the old quarry, and what the sealed crates
  carry", shares them with the innkeeper's secret).

A line of a quest that the hero hasn't come to yet (``QuestLine``) is ordinary talk, unlike a secret: "Key 7 in. No
name on it. It stops." A model's line repeats one when it holds most of the words of a long sentence of it, as with a
secret, or a short sentence word for word. A word or two of a short one is no telling ("key" was refused in every other
quest of that world).

Text is filtered sentence by sentence (a line break ends one too) and keeps its own formatting. A whole campaign canon
is filtered with every secret its things hold, the secrets kept only in their own fields. Pure.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from app.caching.bounded_cache import bounded_lru_cache

_WORD = re.compile(r"[a-z0-9']+")
_STOP = frozenset("a an the and or of to in on at for with about from is are was were be you your me my i we "
                  "what who where when why how do does did can could would will tell ask know heard any some this "
                  "that there here it its she he his her him hers they them their has have had not no".split())
_SENTENCE_BREAK = re.compile(r"((?<=[.!?])\s+|\s*\n\s*)")
# Where a world keeps its secrets: the only fields a filtered canon leaves as written.
SECRET_FIELDS = frozenset({"secrets", "secret", "hidden_truth", "hidden_truths"})
# A row that is a thing of the world (a person, a place, an entity): only such a row's secret fields hold secrets
# (the review: a search index's "secrets" entry, a list of card ids, is no secret).
_THING_KEYS = ("id", "name", "npc_id", "entity_id")
_PLAIN = frozenset({str, int, float, bool, type(None)})  # what holds nothing further
_PERSON_KINDS = frozenset({"actor", "npc", "character", "person"})
LONG = 4  # the words of meaning a sentence has that is known by most of them
RUN = 5  # the words in order an author's sentence repeats of a secret to tell it


# What a person's own description says they keep to themselves: from its clause on, or the whole sentence it ends.
_KEPT = re.compile(r"\b(?:secretly|privately|hides|hiding|(?:has|have) hidden|conceals?|concealing|unknown to)\b", re.I)
_TOLD_NOBODY = re.compile(r"\b(?:tell|told|show|admit)(?:s|ed|n|ing)? (?:it to )?(?:no one|nobody)\b"
                          r"|\bwithout (?:telling|anyone|anybody)\b", re.I)
_CLAUSE_START = re.compile(r"(?:[,;]\s+(?:(?:and|but|while|yet)\s+)?|\s+(?=(?:and|but|while|yet)\s))", re.I)
_LEAST = 4  # the words a sentence keeps to be one


def outward(description: str) -> str:
    """A person's written description as others know them: without what it says they hide. "He counts heads with a
    staff, closes the shaft when crowds swell, and secretly takes bribes" told a hero who only looked at him of the
    bribes, in other words than his secret's, so no filter of his secrets caught it."""
    if not (_KEPT.search(description) or _TOLD_NOBODY.search(description)):
        return description
    out = []
    for sentence in _SENTENCE_BREAK.split(description)[::2]:
        kept = _KEPT.search(sentence)
        if _TOLD_NOBODY.search(sentence):
            continue
        if kept:
            starts = [found.start() for found in _CLAUSE_START.finditer(sentence, 0, kept.start())]
            sentence = sentence[:starts[-1]].rstrip(" ,;") + "." if starts else ""
            if len(sentence.split()) < _LEAST:
                continue
        out.append(sentence)
    return " ".join(out)


def meaning_words(text: str) -> set[str]:
    """The words that carry meaning, a possessive's "'s" aside ("his daughter's memory" is about the daughter)."""
    words = (re.sub(r"'s?$", "", word) for word in _WORD.findall(text.casefold().replace("’", "'")))
    return {word for word in words if word not in _STOP and len(word) > 2}


def _tokens(text: str) -> list[str]:
    return [re.sub(r"'s?$", "", word) for word in _WORD.findall(text.casefold().replace("’", "'"))]


class QuestLine(str):
    """A line of a quest the hero hasn't come to: kept back as a secret is, but its short sentences are everyday words
    (``_Secrets``). It is a plain string to everything else, and where the kind is lost it is held to as a secret."""

    __slots__ = ()


def _names_somebody(sentence: str) -> bool:
    """Whether a sentence holds a name: a capital past its first word ("2:40" is none)."""
    return any(word[0].isupper() and len(word) > 2 for word in re.findall(r"[^\W_]+", sentence)[1:])


def _joined(sentences: list[str]) -> list[str]:
    """Neighbouring short sentences run together until they say something: four words of meaning."""
    out: list[str] = []
    for start, first in enumerate(sentences):
        if len(meaning_words(first)) >= LONG:
            continue
        text = first
        for after in sentences[start + 1:]:
            text = f"{text} {after}"
            if len(meaning_words(text)) >= LONG:
                out.append(text)
                break
    return out


def _secret_sentences(secrets: Iterable[str]) -> list[str]:
    """Each secret, a sentence at a time: a description may tell one sentence of a longer truth."""
    return [part.strip() for secret in secrets
            for part in _SENTENCE_BREAK.split(str(secret or ""))[::2] if part.strip()]


def _without(text: str, told: Any) -> str:
    """``text`` without the sentences ``told`` says tell a secret, as written otherwise."""
    parts = _SENTENCE_BREAK.split(text)  # sentence, break, sentence, break, ...
    kept, dropped = [], False
    for index in range(0, len(parts), 2):
        if told(parts[index]):
            dropped = True
            continue
        kept.append(parts[index] + (parts[index + 1] if index + 1 < len(parts) else ""))
    return "".join(kept).strip() if dropped else text


class _Secrets:
    """Secrets indexed by their words, so a sentence is checked against hundreds of them at once (a model's line)."""

    def __init__(self, secrets: Iterable[str]) -> None:
        secrets = list(secrets)
        lines = [secret for secret in secrets if isinstance(secret, QuestLine)]
        strict = dict.fromkeys(_secret_sentences(secret for secret in secrets if not isinstance(secret, QuestLine)))
        self._rows = [(secret.casefold(), meaning_words(secret)) for secret in strict]
        self._short: dict[int, tuple[str, bool]] = {}  # a quest line's short sentence: as words in order, and if it names
        for line in dict.fromkeys(lines):
            sentences = _secret_sentences([line])
            for sentence in [*sentences, *_joined(sentences)]:
                words, tokens = meaning_words(sentence), _tokens(sentence)
                if sentence in strict or not words or (len(words) < LONG and len(tokens) < 3):
                    continue
                if len(words) < LONG:
                    self._short[len(self._rows)] = (f" {' '.join(tokens)} ", len(words) > 1 and _names_somebody(sentence))
                self._rows.append((sentence.casefold(), words))
        self._by_word: dict[str, list[int]] = {}
        for index, (_, words) in enumerate(self._rows):
            for word in words:
                self._by_word.setdefault(word, []).append(index)
        self._wordless = [index for index, (_, words) in enumerate(self._rows) if not words]

    def __bool__(self) -> bool:
        return bool(self._rows)

    def told_by(self, sentence: str) -> bool:
        """Whether ``sentence`` repeats a secret: whole; every word of a short one ("the shrine word is Heronglass"
        in "keep the shrine word Heronglass"); or most of the words of one with four or more. A short sentence of a
        quest's line is repeated word for word, or in one sentence with every word of it when it names somebody ("He was
        Juno's son." in "the boy was Juno's son")."""
        lowered, said = sentence.casefold(), meaning_words(sentence)
        shared = Counter(index for word in said for index in self._by_word.get(word, ()))
        for index in [*shared, *self._wordless]:
            secret, words = self._rows[index]
            overlap = shared.get(index, 0)
            if index in self._short:
                if overlap == len(words) and self._short_told(index, sentence):
                    return True
                continue
            if secret in lowered or (words and len(words) < 4 and overlap == len(words)) or (
                    len(words) >= 4 and overlap >= max(4, len(words) * 2 // 3)):
                return True
        return False

    def _short_told(self, index: int, text: str) -> bool:
        phrase, names = self._short[index]
        return phrase in f" {' '.join(_tokens(text))} " or names and any(
            self._rows[index][1] <= meaning_words(sentence) for sentence in _SENTENCE_BREAK.split(text)[::2])

    def sayable(self, text: str) -> str:
        return _without(text, self.told_by) if self._rows and text else text


class _Told:
    """Secrets as the runs of their own words, to find an author's sentence that tells one (strict)."""

    def __init__(self, secrets: Iterable[str]) -> None:
        self._runs: set[tuple[str, ...]] = set()
        self._short: list[str] = []
        for secret in dict.fromkeys(_secret_sentences(secrets)):
            tokens = _tokens(secret)
            if len(tokens) < RUN:
                if tokens:
                    self._short.append(" ".join(tokens))
                continue
            for start in range(len(tokens) - RUN + 1):
                run = tuple(tokens[start:start + RUN])
                if sum(word not in _STOP and len(word) > 2 for word in run) >= 2:  # not "at the end of the"
                    self._runs.add(run)

    def __bool__(self) -> bool:
        return bool(self._runs or self._short)

    def told_by(self, sentence: str) -> bool:
        tokens = _tokens(sentence)
        if any(tuple(tokens[start:start + RUN]) in self._runs for start in range(len(tokens) - RUN + 1)):
            return True
        joined = f" {' '.join(tokens)} "
        return any(f" {short} " in joined for short in self._short)

    def without(self, text: str) -> str:
        if not text or " " not in text or not self.told_by(text):  # most text tells nothing: one pass, unchanged
            return text
        return _without(text, self.told_by)


@bounded_lru_cache(max_entries=8, ttl_seconds=600.0)
def _indexed(secrets: tuple[tuple[bool, str], ...]) -> _Secrets:
    """The index of some secrets, kept for the next line held against the same ones: a page or a turn checks hundreds.
    Each comes with whether it is a quest's line, which its text alone doesn't tell (equal strings are one key)."""
    return _Secrets(QuestLine(secret) if quest_line else secret for quest_line, secret in secrets)


def _held(secrets: Iterable[str]) -> _Secrets:
    return _indexed(tuple((isinstance(secret, QuestLine), str(secret or "")) for secret in secrets))


def names_a_secret(text: str, secrets: Iterable[str]) -> bool:
    return _held(secrets).told_by(text)


def meaning_overlap(point: str, text: str) -> float:
    """The share of ``point``'s meaning words that ``text`` holds (0 to 1; 1 for a point with none): how a
    director's point is found where a story placed it (director-quests.md, Binding)."""
    words = meaning_words(point)
    return len(words & meaning_words(text)) / len(words) if words else 1.0


def sayable(text: str, secrets: Iterable[str]) -> str:
    """The sentences of ``text`` that repeat none of ``secrets``, paraphrased or not: what of a description may go
    into a speaker's own line."""
    return _held(secrets).sayable(text)


def without_secrets(text: str, secrets: Iterable[str]) -> str:
    """The sentences of an author's ``text`` that tell none of ``secrets`` in their own words."""
    return _Told(secrets).without(text)


def secrets_held(value: Any) -> list[str]:
    """Every secret a canon holds, wherever one of its things (an entity, a character, a place) keeps one."""
    found: list[str] = []
    _gather_secrets(value, found)
    return found


def _gather_secrets(value: Any, found: list[str]) -> None:
    """The walk of ``secrets_held``. A canon has several hundred thousand values, most of them text or a number: those
    are passed over by their type, without a call of their own (the world editor opened in ten seconds)."""
    if isinstance(value, Mapping):
        # A thing names itself in text ("name": "Mara Vey"); a search index's "name" is a list of card ids.
        for key, item in value.items():
            if key in SECRET_FIELDS:
                if any(isinstance(value.get(one), str) for one in _THING_KEYS):
                    found += [item] if isinstance(item, str) else [str(row) for row in item or () if row]
            elif type(item) not in _PLAIN:
                _gather_secrets(item, found)
    elif isinstance(value, (list, tuple)):
        for item in value:
            if type(item) not in _PLAIN:
                _gather_secrets(item, found)


def public_canon(canon: Mapping[str, Any], more: Iterable[str] = ()) -> dict[str, Any]:
    """``canon`` with every sentence that tells one of its secrets taken out of everything else: descriptions, facts,
    pages, cards (the review: a world written as lore keeps each entity's hidden truth in its description, and the
    lore panel and the narrator's evidence showed it). The secrets stay in their own fields, for the rules that keep
    them. ``more``: secrets of the same world written outside the canon (a place's own row in the topology)."""
    told = _Told([*secrets_held(canon), *more])
    shown = {text: outward(text) for row in _d_values(canon.get("entities")) if row.get("kind") in _PERSON_KINDS
             for key in ("description", "short_summary") if isinstance(text := row.get(key), str) and outward(text) != text}
    if shown:  # a page, a card and a link carry the same words
        canon = _reworded(canon, shown)
    return _cleaned(canon, told, keep_fields=True) if told else dict(canon)


def _d_values(value: Any) -> list[Mapping[str, Any]]:
    return [row for row in value.values() if isinstance(row, Mapping)] if isinstance(value, Mapping) else []


def _reworded(value: Any, shown: Mapping[str, str]) -> Any:
    if isinstance(value, str):
        for text, outside in shown.items():
            if text in value:
                value = value.replace(text, outside)
        return value
    if isinstance(value, Mapping):
        return {name: item if str(name) in SECRET_FIELDS else _reworded(item, shown) for name, item in value.items()}
    return [_reworded(item, shown) for item in value] if isinstance(value, list) else value


def for_the_model(value: Any, secrets: Iterable[str]) -> Any:
    """``value`` as a model may read it: no secret field at all, and no sentence telling one of ``secrets`` (the
    twelfth review: scene lore sent a place's whole entity, its hidden truth with it)."""
    return _cleaned(value, _Told(secrets), keep_fields=False)


def _cleaned(value: Any, told: _Told, *, keep_fields: bool) -> Any:
    if isinstance(value, str):
        return told.without(value) if told else value
    if isinstance(value, Mapping):
        return {name: (item if str(name) in SECRET_FIELDS else _cleaned(item, told, keep_fields=keep_fields))
                for name, item in value.items() if keep_fields or str(name) not in SECRET_FIELDS}
    if isinstance(value, list):
        return [_cleaned(item, told, keep_fields=keep_fields) for item in value]
    return value


__all__ = ["QuestLine", "SECRET_FIELDS", "for_the_model", "meaning_overlap", "meaning_words", "names_a_secret", "outward",
           "public_canon", "sayable",
           "secrets_held", "without_secrets"]
