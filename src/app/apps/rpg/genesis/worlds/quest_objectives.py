"""A lore quest's steps, from its own objective words (docs/rpg/design/world-forge.md, 4g).

World Forge writes what a quest asks as sentences ("Win Vosk's confession by showing him the vigil record"). A quest
whose author wrote no steps used to be done by standing in its places, so an escort was finished on reaching the town
it starts from. Launch makes each sentence a step the rules can judge, its words kept as the step's words:

- it names people: speaking with one of them about it (``about``, judged by meaning);
- it names a place: a try there at what it asks (``check``, whichever kind the hero's way of it takes). Looking about
  does it; hiding, climbing, talking a crowd round or remembering does only when it was tried for this quest;
- it goes from one place to another ("Escort the cart from Ribfall to Lamplit Rest"): being where it sets out first;
- it asks what the hero chooses ("Decide whether to burn it") and names nobody: telling the giver;
- it names neither: a try at one of the quest's places, or, for the last sentence, telling the giver.

A quest whose last sentence isn't said to its giver ends by telling them what came of it. A sentence that tells
somebody's secret is left out. Such a quest that says it is paid in money and never how much ("Guild scrip for the
escort") pays a sum by its steps. A quest with no objective words, or nobody and nowhere to do them, keeps its places
(``rules/quest/arrival.py``). Pure and deterministic: the same lore gives the same steps.
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import clean_text, mapping_copy as _mapping
from app.apps.rpg.rules import currency
from app.apps.rpg.rules.quest.promises import unsaid
from app.apps.rpg.rules.secrets import names_a_secret, secrets_held

from .lore_sections import listed_texts, lore_entities, lore_location_rows, lore_rows

MOST_STEPS = 6
MOST_WAYS = 8  # a step's ways (play_sections_quests.QuestStep)
MOST_PEOPLE = 3  # the people one step may be done with
_SUMMARY = 300
# How a thing is done at a place: any of these answers the step. Which one a line is, its reading says.
_TRIES = ("search", "notice", "recall_lore", "persuade")
_LOOKING = frozenset({"search", "notice"})  # what is there to be found is found by whoever looks, whatever for
# And what the sentence itself asks for, first.
_ASKED = {"climb": re.compile(r"\b(?:climb|dive|diving|descend|scale|ascend)\b", re.IGNORECASE),
          "sneak": re.compile(r"\b(?:slip|sneak|steal|shadow|unseen|avoid|smuggle|infiltrate|break in)\b", re.IGNORECASE)}
_FROM = re.compile(r"\bfrom\s+(?:the\s+)?$", re.IGNORECASE)  # what stands before the place a way sets out from
_CHOICE = re.compile(r"\s*(?:choose|decide)\b", re.IGNORECASE)  # what the hero is to say (rules/quest/progress.py)
STEP_COPPER = 50  # the coin a step is worth, as it is 50 experience (progression.md)
_MONEY = re.compile(r"(?<!no )(?<!without )\b(?:coins?|scrip|purse|wages?|payment|cash|money|fee|credits|in (?:silver|gold|copper))\b",
                    re.IGNORECASE)
_ARTICLE = re.compile(r"^(?:the|an?)\s+", re.IGNORECASE)
# Words of a person's name that don't name them alone: a title, a calling, a joining word.
_NOT_A_NAME = frozenset("the of and a an de la von van sir lady lord brother sister father mother captain warden doctor dr "
                        "archivist saint elder master mistress old young unspoken keeper".split())


def objective_texts(entity: Mapping[str, Any]) -> list[str]:
    """What a lore quest asks, in order: its objectives' ``steps``, else its primary (one sentence or several)."""
    objectives = entity.get("objectives")
    if isinstance(objectives, Mapping):
        return listed_texts(objectives.get("steps")) or listed_texts(objectives.get("primary"))
    return listed_texts(objectives) or listed_texts(entity.get("objective"))


def _named_at(text: str, name: str) -> int:
    """Where ``text`` names it, as whole words (-1 when it doesn't)."""
    found = re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.IGNORECASE) if name else None
    return found.start() if found else -1


class WorldNames:
    """The world's people and places by the words that name them."""

    def __init__(self, canon: Mapping[str, Any], topology: Mapping[str, Any]) -> None:
        self.people = {clean_text(row.get("id")): clean_text(row.get("name")) for row in lore_rows(canon, "characters")
                       if clean_text(row.get("id")) and clean_text(row.get("name"))}
        self.titles = {clean_text(row.get("id")): clean_text(row.get("name"))
                       for row in lore_location_rows(canon, topology) if clean_text(row.get("id"))}
        self.places = {place: _ARTICLE.sub("", name) for place, name in self.titles.items()}
        # A part of a name shared by two people (a family's) names neither.
        parts = [(part, npc) for npc, name in self.people.items() for part in self._parts(name)]
        self.alone = {part: npc for part, npc in parts if sum(other == part for other, _ in parts) == 1}

    @staticmethod
    def _parts(name: str) -> set[str]:
        return {word for word in re.findall(r"[^\W\d_][\w'’-]*", name)
                if word[0].isupper() and len(word) > 2 and word.casefold() not in _NOT_A_NAME}

    def people_in(self, text: str) -> list[str]:
        """Whom it names, by a whole name or a part only theirs, in the order it names them. A part is matched as a
        name is written, with its capital ("Vosk's confession"; not "a dull fork" for a Fork)."""
        found: dict[str, int] = {}
        for npc, name in self.people.items():
            at = _named_at(text, name)
            if at >= 0:
                found[npc] = at
        for part, npc in self.alone.items():
            match = re.search(rf"(?<!\w){re.escape(part)}(?![\w-])", text)
            if match and npc not in found:
                found[npc] = match.start()
        return sorted(found, key=lambda npc: found[npc])[:MOST_PEOPLE]

    def place_in(self, text: str) -> str:
        """The place it ends at: the last it names, the longer name first where two overlap."""
        named = [(at, len(name), place) for place, name in self.places.items() if (at := _named_at(text, name)) >= 0]
        return max(named)[2] if named else ""

    def start_in(self, text: str) -> str:
        """The place it sets out from, when it goes on to another ("from Ribfall Market to Lamplit Rest"), or ""."""
        end = self.place_in(text)
        return next((place for place, name in self.places.items() if place != end
                     and (at := _named_at(text, name)) >= 0 and _FROM.search(text[:at])), "")


def _talk(person: str, text: str) -> dict[str, Any]:
    return {"all_of": [{"talk": person, "about": [text]}]}


def _tries(text: str, places: list[str]) -> list[dict[str, Any]]:
    kinds = [*(kind for kind, words in _ASKED.items() if words.search(text)), *_TRIES][:len(_TRIES) + 1]
    if len(places) > 1:
        kinds, places = kinds[:len(_TRIES)], places[:MOST_WAYS // len(_TRIES)]
    return [{"all_of": [{"reach": place}, {"check": kind, **({} if kind in _LOOKING else {"about": [text]})}]}
            for place in places for kind in kinds]


def objective_steps(texts: Iterable[str], giver: str, places: list[str], names: WorldNames) -> list[dict[str, Any]]:
    """The steps those sentences make, as a quest's row keeps them ([] when none of them can be done anywhere)."""
    asked = [text[:_SUMMARY] for text in texts][:MOST_STEPS]
    steps: list[dict[str, Any]] = []
    told, there = False, ""  # whether the last is said to the giver; the place last named, where the next goes on
    for index, text in enumerate(asked):
        people, place, last = names.people_in(text), names.place_in(text), index == len(asked) - 1
        told = last and giver in people
        there = place or there
        choice = bool(_CHOICE.match(text))
        if choice and giver and not people:  # said to somebody, never done by looking about
            people, place, told = [giver], "", last
        if place and not last and not choice:  # "the clause Perrin has found", said by Perrin: fetched there, not talked of with him
            people = [person for person in people if person != giver]
        start = names.start_in(text) if place else ""
        if start:
            steps.append({"id": f"step-{len(steps) + 1}", "summary": f"Go to {names.titles[start]}, where it starts.",
                          "all_of": [{"reach": start}]})
        ways = [_talk(person, text) for person in people] + _tries(text, [place] if place else [])
        if not ways and last and giver and steps:
            ways, told = [_talk(giver, text)], True
        ways = ways or _tries(text, [*([there] if there else []), *(other for other in places if other != there)])
        if ways:
            steps.append({"id": f"step-{len(steps) + 1}", "summary": text,
                          **({"any_of": ways} if len(ways) > 1 else ways[0])})
    if steps and giver and not told:
        what = f"Tell {names.people[giver]} what came of it."
        steps.append({"id": f"step-{len(steps) + 1}", "summary": what, **_talk(giver, what)})
    return steps


def coin_line(canon: Mapping[str, Any], rewards: Iterable[str], steps: int) -> str:
    """The sum of a quest whose lore says it is paid in money and never how much ("Guild scrip for the escort"), in
    the world's own ("1 silver"): ``STEP_COPPER`` a step ("" where it says a sum, or speaks of no money)."""
    coins, told = currency.units(canon), [clean_text(line) for line in rewards]
    if any(currency.runs_in(coins, line) for line in told) or not any(_MONEY.search(line) for line in told):
        return ""
    return currency.say(canon, STEP_COPPER * max(1, steps))


def quests_as_played(canon: Mapping[str, Any], topology: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """The world's quests as launch plays them: a lore quest nobody wrote steps for has those its objectives make."""
    rows = lore_rows(canon, "quests")
    entities = {clean_text(entity.get("id")): entity for entity in lore_entities(canon)
                if clean_text(entity.get("kind")) == "quest"}
    if all(row.get("steps") or row.get("layers") or clean_text(row.get("id")) not in entities for row in rows):
        return rows
    names, secrets, played = WorldNames(canon, _mapping(topology)), list(secrets_held(canon)), []
    for row in rows:
        entity = entities.get(clean_text(row.get("id")))
        steps: list[dict[str, Any]] = []
        if entity is not None and not row.get("steps") and not row.get("layers"):
            giver = clean_text(row.get("giver_id"))
            steps = objective_steps([text for text in objective_texts(entity) if not names_a_secret(text, secrets)],
                                    giver if giver in names.people else "",
                                    [place for place in map(clean_text, row.get("locations") or ()) if place in names.places],
                                    names)
        if not steps:
            played.append(row)
            continue
        rewards = [clean_text(line) for line in row.get("rewards") or ()]
        paid = any(_mapping(promise).get("copper") for promise in row.get("promises") or ())
        coin = "" if paid else coin_line(canon, unsaid(row), len(steps))
        played.append({**row, "steps": steps, **({"rewards": [*rewards, coin]} if coin else {})})
    return played


__all__ = ["WorldNames", "coin_line", "objective_steps", "objective_texts", "quests_as_played"]
