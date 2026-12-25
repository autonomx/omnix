"""Small talk the hero joined (docs/rpg/design/npc-chatter.md, 6): nothing said in it becomes true. Pure.

Two people talk in passing, one of them invents an uncle, and the hero asks about him. The answer may add that he is
called Tomas and was a carpenter. None of it is the world's, and looking for the words of the first talk would miss
Tomas, so the talk itself is marked: its exchange (``DialogueExchanged.small_talk``) and its interaction. The mark names
the world's entries the answer said by chance (``named``: the porter Tomas, whom the hero has never heard of), the ones
the overheard lines truly were about (``real``: a sister who is in the world) and the ones its plan held (``held``).

This module says what of it a writer is shown (``shown_to``), which of the hero's topics are only the talk's
(``own_topics``), what a marked answer's mark holds (``mark``), which proposed memories may not be kept (``forgets``)
and what a response may link (``links_of``).
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import SmallTalkMark
from app.apps.rpg.foundation.state.left_behind import as_before, turns_told
from app.apps.rpg.rules.dialogue.scene import exchanges_shown
from app.apps.rpg.rules.noticing import may_have
from app.apps.rpg.rules.hero_knowledge import known_entries, world_entries

HERO = "hero"
INTERACTIONS_SHOWN = 2  # the last turns a writer is shown as they were told (``session/scene_telling.SO_FAR``)
_NAME_KEYS, _ALIAS_KEYS = ("name", "title", "display_name"), ("aliases", "callings", "titles", "other_names")
_CAPITAL = re.compile(r"[^\W\d_][\w'’-]*")
_STARTS = re.compile(r"(?:^|[.!?…:;\"“”]\s*|[-–—]\s+)$")  # what stands before a sentence's first word
# A person's title, or a word that is as often no name: alone, it names nobody.
_NO_NAME = frozenset(
    "captain lady lord master mistress sister brother father mother elder king queen prince princess doctor sergeant "
    "commander archon warden uncle aunt the old young saint madam sir will may mark grace hope rose rain".split())
_PLAIN = frozenset("the a an i i'm i've i'd i'll he she it they we you my our his her their this that hero god gods".split())
# A word for a relative, and how the world's kinship calls the tie (``rules/family/kin.PATH_WORDS``).
TIES = {
    "mother": "parent", "father": "parent", "parent": "parent", "mum": "parent", "mom": "parent", "mam": "parent",
    "dad": "parent", "papa": "parent", "brother": "sibling", "sister": "sibling", "sibling": "sibling", "twin": "sibling",
    "son": "child", "daughter": "child", "wife": "partner", "husband": "partner", "spouse": "partner",
    "betrothed": "partner", "uncle": "aunt_or_uncle", "aunt": "aunt_or_uncle", "cousin": "cousin",
    "niece": "niece_or_nephew", "nephew": "niece_or_nephew", "grandmother": "grandparent", "grandfather": "grandparent",
    "grandma": "grandparent", "grandpa": "grandparent", "granny": "grandparent", "gran": "grandparent",
    "grandson": "grandchild", "granddaughter": "grandchild", "stepmother": "step_parent", "stepfather": "step_parent",
    "stepson": "stepchild", "stepdaughter": "stepchild", "wives": "partner",
}
_RELATIVE = re.compile(rf"\b({'|'.join(TIES)})s?\b", re.IGNORECASE)


@dataclass(frozen=True)
class Said:
    who: str  # ``HERO`` or the id of the one who said it
    words: str
    idle: bool  # in small talk


@dataclass(frozen=True)
class SmallTalk:
    """What the writer of a person's line is shown, as far as small talk goes."""

    said: tuple[Said, ...] = ()  # everything said that they are shown, oldest first
    named: frozenset[str] = frozenset()  # the world's entries a marked answer named by chance, still unknown to the hero
    real: frozenset[str] = frozenset()  # the ones the overheard lines truly spoke of
    goes_on: bool = False  # the last exchange with them in this scene was small talk
    joins: bool = False  # this turn joins a conversation overheard

    @property
    def shown(self) -> bool:
        return any(row.idle for row in self.said)


def _mark_of(row: Mapping[str, Any]) -> dict[str, Any] | None:
    found = row.get("small_talk")
    return dict(found) if isinstance(found, Mapping) else None


def _ids(mark: Mapping[str, Any], key: str) -> set[str]:
    return {_s(entry) for entry in _l(mark.get(key)) if _s(entry)}


def exchange_of(simulation: Mapping[str, Any], interaction: Mapping[str, Any]) -> dict[str, Any]:
    """The exchange a marked interaction tells, by who answered and the hero's words; {} when it is no longer kept."""
    npc_id = _s(_d(interaction.get("small_talk")).get("with"))
    said = _s(interaction.get("player_input")).strip()[:500]
    rows = [_d(row) for row in _l(_d(_d(_sections.dialogue_of(simulation)).get("exchanges")).get(npc_id))] if npc_id else []
    return next((row for row in reversed(rows) if _mark_of(row) is not None and _s(row.get("player")).strip() == said), {})


def shown_to(simulation: Mapping[str, Any], runtime: Mapping[str, Any], speaker_id: str, *,
             overheard: Mapping[str, Any] | None = None, turns: int = INTERACTIONS_SHOWN, also_id: str = "") -> SmallTalk:
    """What ``speaker_id``'s writer is shown of small talk. ``overheard``: the conversation this turn joins, its shown
    ``lines`` alone. ``turns``: how many of the last interactions are shown as they were told. ``also_id``: whose
    added line the same call writes. By the scene's own rule: what they were there for (``dialogue/scene.py``)."""
    from app.apps.rpg.rules.intrigue.rows import same_one

    here, earlier = exchanges_shown(simulation, speaker_id, also_id)
    listeners = [person for person in (speaker_id, also_id) if person]
    rows = [(row["npc_id"], row) for row in [*earlier, *here]]
    held = {id(row["row"]) for _, row in rows}
    for interaction in turns_told(runtime)[-turns:]:  # someone no longer here, in the last turns told
        row = exchange_of(simulation, _d(interaction))
        if row and id(row) not in held and may_have(_d(interaction), listeners) and all(
                same_one(simulation, person, row) for person in listeners):
            rows.append((_s(_d(_d(interaction).get("small_talk")).get("with")), {"row": row}))
    said: list[Said] = []
    named: set[str] = set()
    real: set[str] = set()
    for npc_id, shown in rows:
        row = shown["row"]
        mark = _mark_of(row)
        said += [Said(HERO, _s(row.get("player")), mark is not None), Said(npc_id, _s(row.get("npc")), mark is not None)]
        if mark is not None:
            named |= _ids(mark, "named")
            real |= _ids(mark, "real")
    lines = [_d(line) for line in _l(_d(overheard).get("lines"))]
    said += [Said(_s(line.get("npc_id")), _s(line.get("text")), True) for line in lines]
    real |= mentioned(simulation, " ".join(_s(line.get("text")) for line in lines))  # a line names none by chance (5.3)
    last = next((shown["row"] for npc_id, shown in reversed(rows[: len(earlier) + len(here)])
                 if npc_id == speaker_id and shown in here), None)
    return SmallTalk(said=tuple(said), named=frozenset(named - set(known_entries(simulation))), real=frozenset(real),
                     goes_on=last is not None and _mark_of(last) is not None, joins=bool(lines))


# -- names ----------------------------------------------------------------------------------------------------------


def _bare(word: str) -> str:
    return re.sub(r"['’]s?$", "", word)


def _names(row: Mapping[str, Any]) -> list[str]:
    """An entry's names as a writer may say them, with a capital: whole, and a person's own names in it."""
    names = [_s(row.get(key)) for key in _NAME_KEYS] + [_s(name) for key in _ALIAS_KEYS for name in _l(row.get(key))]
    if row.get("family") == "person":
        names += [word for word in _s(row.get("name")).split() if len(word) >= 3 and word.casefold() not in _NO_NAME]
    return [name.strip() for name in dict.fromkeys(names) if len(name.strip()) >= 3 and name.strip()[:1].isupper()]


def mentioned(simulation: Mapping[str, Any], text: str) -> set[str]:
    """The world's entries ``text`` names, with a capital as a link would have it ("the mill" names nothing); all of
    them when two share the name."""
    said = {_bare(word) for word in _CAPITAL.findall(text) if word[:1].isupper()}
    if not said:
        return set()
    found = set()
    for entry_id, row in world_entries(simulation).items():
        for name in _names(row):
            first = _CAPITAL.search(name)
            if first and _bare(first.group(0)) in said and re.search(rf"(?<![\w']){re.escape(name)}(?![\w])", text):
                found.add(entry_id)
                break
    return found


def own_topics(talk: SmallTalk, topics: Iterable[str]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(the topics that are the world's, those that are only the small talk's): the hero asks about an uncle who
    happens to be called what a porter they have never heard of is."""
    asked = tuple(topics)
    return tuple(topic for topic in asked if topic not in talk.named), tuple(topic for topic in asked if topic in talk.named)


def mark(simulation: Mapping[str, Any], talk: SmallTalk, *, answer: str, told: str, taken: Iterable[str]) -> SmallTalkMark:
    """What a marked exchange keeps: ``answer`` as it was written from what its plan ``told``; ``taken``, the topics
    that were only the talk's."""
    names, held = mentioned(simulation, answer), mentioned(simulation, told)
    chance = names - held - talk.real - set(known_entries(simulation))
    return SmallTalkMark(named=tuple(sorted(chance | set(taken))), real=tuple(sorted(talk.real)),
                         held=tuple(sorted(names & held)))


# -- memory ---------------------------------------------------------------------------------------------------------


def _first(talk: Iterable[Said], word: str, *, name: bool) -> Said | None:
    """Who said ``word`` first. A ``name`` has its capital, but in the hero's words, which a player types as they like."""
    whole = rf"(?<!\w){re.escape(word)}(?:['’]?s)?(?!\w)"
    return next((row for row in talk
                 if re.search(whole, row.words, re.IGNORECASE if row.who == HERO or not name else 0)), None)


def _names_said(text: str, everything: str) -> set[str]:
    """The names ``text`` says: words with a capital, a sentence's first one only when it has one elsewhere too."""
    found = set()
    for match in _CAPITAL.finditer(text):
        word = _bare(match.group(0))
        if not word[:1].isupper() or word.casefold() in _PLAIN or word.casefold() in _NO_NAME:
            continue
        if not _STARTS.search(text[: match.start()]) or _inside(everything, word):
            found.add(word)
    return found


def _inside(text: str, word: str) -> bool:
    return any(not _STARTS.search(text[: match.start()])
               for match in re.finditer(rf"(?<!\w){re.escape(word)}(?:['’]s?)?(?!\w)", text))


def _knows_the_relative(simulation: Mapping[str, Any], people: Iterable[str], tie: str) -> bool:
    """Whether the hero already knows who that is: someone they know is that to one of ``people``."""
    from app.apps.rpg.foundation.state.kin import kin_of

    known = known_entries(simulation)
    return any(person in known and _s(row.get("word")) == tie
               for npc_id in dict.fromkeys(people) if npc_id and npc_id != HERO
               for person, row in kin_of(simulation, npc_id).items())


def forgets(simulation: Mapping[str, Any], talk: SmallTalk, *, idle: bool, speaker_id: str, said: str, answer: str,
            told: str, hero_name: str = "") -> Callable[[str, str], bool] | None:
    """Whether a proposed memory (its kind, its words) is of small talk and isn't kept; ``None`` when the writer was
    shown none. ``idle``: this exchange is small talk itself, the hero's ``said`` and the ``answer`` written from what
    the plan ``told``. What the hero confides there of their own is kept."""
    if not idle and not talk.shown:
        return None
    everything = (*talk.said, Said(HERO, said, idle), Said(speaker_id, answer, idle))
    whole = "\n".join(row.words for row in everything)
    heros = " ".join(row.words for row in everything if row.who == HERO)
    entries = world_entries(simulation)
    known = {_bare(word) for entry_id in known_entries(simulation) for name in _names(_d(entries.get(entry_id)))
             for word in name.split()} | set(hero_name.split())

    def made_up(word: str, *, name: bool) -> bool:
        first = _first(everything, word, name=name)
        if first is None:  # said by nobody: the writer's own, unless the plan holds it
            return idle and not re.search(rf"(?<!\w){re.escape(word)}", told, re.IGNORECASE)
        return first.idle and first.who != HERO

    def dropped(kind: str, text: str) -> bool:
        if idle and kind == "asked":
            return True
        if any(name not in known and made_up(name, name=True) for name in _names_said(text, f"{whole}\n{text}")):
            return True
        for match in _RELATIVE.finditer(text):
            word = match.group(1).casefold()
            own = rf"\b(?:my|our|mine)\b(?:\s+[\w-]+){{0,2}}\s+{word}"  # the hero's own sister, not the speaker's
            theirs = re.search(rf"\b(?:their|his|her|hero's|hero’s)\s+(?:[\w-]+\s+)?{word}", text, re.IGNORECASE)
            if re.search(own, heros, re.IGNORECASE) or (theirs and _first(everything, word, name=False) is None):
                continue
            if made_up(word, name=False) and not _knows_the_relative(simulation, [row.who for row in everything], TIES[word]):
                return True
        return False

    return dropped


# -- links ----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class LinksOf:
    only: frozenset[str] | None = None  # the entries a response may link; None: any
    never: frozenset[str] = frozenset()  # and those it may not
    hears: bool = True  # whether the hero has heard of what it names


def links_of(document: Mapping[str, Any], revision: int) -> LinksOf:
    """What the turn of ``revision`` may link (``document`` as it left it): a marked one only what its plan held, with
    nothing heard of by it; any other, not the names that are only the small talk's its writer was shown."""
    simulation, runtime = _d(_sections.simulation_state_of(document)), _d(_sections.runtime_state_of(document))
    rows = [_d(row) for row in _l(runtime.get("recent_interactions"))]
    at = next((index for index in reversed(range(len(rows))) if int(rows[index].get("state_revision") or 0) == revision), None)
    if at is None:
        return LinksOf()
    row = rows[at]
    if row.get("small_talk"):
        return LinksOf(only=frozenset(_ids(_d(exchange_of(simulation, row).get("small_talk")), "held")), hears=False)
    return LinksOf(never=shown_to(simulation, as_before(runtime, int(row.get("sequence") or 0)), _s(row.get("speaker_id"))).named)


__all__ = ["LinksOf", "Said", "SmallTalk", "exchange_of", "forgets", "links_of", "mark", "mentioned", "own_topics",
           "shown_to"]
