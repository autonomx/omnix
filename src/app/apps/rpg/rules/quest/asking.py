"""A deep quest asked about in talk (docs/rpg/design/deep-quests.md, sections 2, 5 and 6). Pure.

What somebody knows of a question is one more fact of theirs (``clue_facts``), told on the terms its author gave it,
as every fact is (``rules/dialogue/disposition.py``): once told, ``layer_steps`` finds the clue. A line may also be
about the open question itself (``ask|quest|layer``), the hero's own idea of the answer (``theory|quest|layer``) or
something that never added up (``loose|quest|layer``), which asking about takes up. An idea never settles anything: a
person who knows and would tell it does, one who knows and wouldn't would rather not speak of it, and nobody says
whether it is right. Before its question is open a clue isn't known to be one, and only what a person would say early
is told.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules.quest.deeper import kept_short
from app.apps.rpg.rules.quest.layer_steps import clue_fact

ASK, THEORY, LOOSE = "ask", "theory", "loose"
EARLY = "early"  # what a person says of it before anybody has asked the question: a fact like any other
CLUE_WEIGHT = 3  # how much a clue somebody can be pressed for weighs, when its author doesn't say
ASIDE = "they would rather not speak of it"
WARNED = "somebody came to them about this before the hero did, and they are careful what they say of it"
WARY_TRUST = 20  # how much more trust a clue takes from somebody warned not to tell it


@dataclass(frozen=True)
class Asked:
    """What a line about a deep quest comes to with one person: the facts of theirs it asks for, in order, whether it
    was the hero's own idea, and what taking a loose end up changes and says."""

    facts: tuple[str, ...] = ()
    theory: bool = False
    knows: bool = False  # they know something of what was asked, told or not: whether they put an idea aside
    aside: str = ASIDE  # how they put it aside: their own words for it when they mind, or were warned
    changes: tuple[StateChange, ...] = ()
    lines: tuple[str, ...] = ()
    opening: frozenset[tuple[str, str]] = field(default_factory=frozenset)  # the questions this line opens


def topic_id(kind: str, quest: Mapping[str, Any], layer: Mapping[str, Any]) -> str:
    return "|".join((kind, L.quest_id_of(quest), _s(layer.get("id"))))


def _named(topic: str) -> tuple[str, str, str] | None:
    parts = topic.split("|")
    return (parts[0], parts[1], parts[2]) if len(parts) == 3 and parts[0] in {ASK, THEORY, LOOSE} else None


def early_fact(quest_id: str, layer_id: str, clue_id: str) -> str:
    return clue_fact(quest_id, layer_id, f"{clue_id}|{EARLY}")


def _sources(layer: Mapping[str, Any], npc_id: str) -> Iterator[tuple[dict[str, Any], dict[str, Any]]]:
    """The clues of a layer a person can tell, with how they would share each. What they no longer know, they can't."""
    if _d(_d(layer.get("gone")).get(npc_id)).get("act") == "forgot":
        return
    for clue in L.clues_of(layer):
        for source in () if L.put_away(layer, clue) else map(_d, _l(clue.get("sources"))):
            if _s(source.get("kind")) == "person" and _s(source.get("id")) == npc_id:
                yield clue, source


def _opened_by_clues(layer: Mapping[str, Any], clue: Mapping[str, Any], source: Mapping[str, Any]) -> bool:
    least = _d(source.get("opens")).get("clues")
    known = sum(1 for other in L.clues_of(layer) if L.found(other) and _s(other.get("id")) != _s(clue.get("id")))
    return isinstance(least, int) and least > 0 and known >= least


def _fact(quest: Mapping[str, Any], layer: Mapping[str, Any], clue: Mapping[str, Any],
          source: Mapping[str, Any]) -> dict[str, Any]:
    """One clue as something a person knows: the words they would say it in, and their terms for it."""
    opened = _opened_by_clues(layer, clue, source)
    pressed = _d(source.get("opens")).get("pressed") is True
    topics = [_s(topic) for topic in _l(source.get("topics")) or _l(clue.get("topics")) if _s(topic)]
    return {"fact_id": clue_fact(L.quest_id_of(quest), _s(layer.get("id")), _s(clue.get("id"))),
            "text": _s(source.get("line")) or _s(clue.get("line")),
            "topics": topics or [_s(layer.get("about")) or _s(layer.get("question"))],
            **({"shares": "freely"} if opened else
               {"shares": _s(source.get("shares")) or "freely", "trust_needed": int(source.get("trust_needed") or 0),
                "price": _d(source.get("price")), "pressed": pressed,
                "weight": int(source.get("weight") or (CLUE_WEIGHT if pressed else 1)),
                "concerns": _l(source.get("concerns"))})}


def _warier(fact: dict[str, Any]) -> dict[str, Any]:
    """A clue as somebody warned not to talk tells it (section 2, People push back): it takes trust, more of it, or
    twice the coin. Never nothing at all: a warning puts no answer out of reach."""
    shares = _s(fact.get("shares"))
    if shares == "for_price":
        return {**fact, "price": {coin: 2 * int(amount) for coin, amount in _d(fact.get("price")).items()}}
    if shares == "freely":
        return {**fact, "shares": "when_trusted", "trust_needed": WARY_TRUST}
    if shares == "when_trusted":
        return {**fact, "trust_needed": min(100, int(fact.get("trust_needed") or 0) + WARY_TRUST)}
    return fact


def clue_facts(simulation: Mapping[str, Any], npc_id: str,
               opening: frozenset[tuple[str, str]] = frozenset()) -> list[dict[str, Any]]:
    """What ``npc_id`` knows of the hero's deep quests: each clue of a question asked (``opening``: those this very
    line asks for the first time), and of one not asked yet only what they would say early."""
    from app.apps.rpg.rules.quest.minding import wary

    found: list[dict[str, Any]] = []
    warned = wary(simulation, npc_id)
    for quest in L.quests(simulation):
        if not L.layered(quest):
            continue
        quest_id = L.quest_id_of(quest)
        for layer in L.layers_of(quest):
            state = _s(layer.get("state"))
            if state == L.CLOSED:
                continue
            for clue, source in _sources(layer, npc_id):
                if state or (quest_id, _s(layer.get("id"))) in opening:
                    fact = _fact(quest, layer, clue, source)
                    found.append(_warier(fact) if (quest_id, _s(layer.get("id"))) in warned else fact)
                elif _s(source.get("early")):
                    found.append({"fact_id": early_fact(quest_id, _s(layer.get("id")), _s(clue.get("id"))),
                                  "text": _s(source.get("early")), "shares": "freely",
                                  "topics": _l(source.get("topics")) or _l(clue.get("topics"))})
    return found


def topics(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """What a line to anybody may be about, of the hero's deep quests: never an answer."""
    found: list[tuple[str, str]] = []
    for quest in L.layered_quests(simulation):
        if _s(quest.get("status")) not in {*L.RUNNING, "completed"}:
            continue
        for layer in L.layers_of(quest):
            if _s(layer.get("state")) in {L.OPEN, L.LOST}:
                question = _s(layer.get("question"))
                found += [(topic_id(ASK, quest, layer), f"asking what they know of: {question}"),
                          (topic_id(THEORY, quest, layer), f"the hero saying what they think is the answer to: {question}")]
        if not kept_short(simulation):
            found += [(topic_id(LOOSE, quest, layer), f"asking about: {_s(_d(layer.get('loose_end')).get('line'))}")
                      for layer in L.loose_ends(quest)]
    return found


def asked(simulation: Mapping[str, Any], npc_id: str, about: frozenset[str]) -> Asked:
    """What a line's topics ask of ``npc_id`` about the hero's deep quests."""
    from app.apps.rpg.rules.quest.minding import aside, heard, wary
    from app.apps.rpg.rules.quest.settling import take_up

    layers: set[tuple[str, str]] = set()
    opening: set[tuple[str, str]] = set()
    changes: list[StateChange] = []
    lines: list[str] = []
    theory = False
    for topic in sorted(about):
        kind, quest_id, layer_id = _named(topic) or ("", "", "")
        quest = L.quest_named(simulation, quest_id)
        layer = L.layer_named(quest, layer_id)
        if not layer:
            continue
        if kind != LOOSE:
            if _s(layer.get("state")) in {L.OPEN, L.LOST}:
                theory = theory or kind == THEORY
                if (quest_id, layer_id) not in layers:
                    changes += heard(simulation, quest, layer, npc_id)
                layers.add((quest_id, layer_id))
            continue
        taken = take_up(simulation, quest_id, layer_id)
        lines += taken.lines
        if not taken.refused and taken.changes:
            changes += taken.changes
            below = L.later_layer(quest, layer)
            if below:
                layers.add((quest_id, _s(below.get("id"))))
                opening.add((quest_id, _s(below.get("id"))))
    if not layers and not lines:
        return Asked()
    known = [(quest_id, layer_id, clue, source) for quest_id, layer_id in sorted(layers)
             for clue, source in _sources(L.layer_named(L.quest_named(simulation, quest_id), layer_id), npc_id)
             if not L.found(clue)]
    own = next(filter(None, (aside(L.layer_named(L.quest_named(simulation, quest_id), layer_id), npc_id)
                             for quest_id, layer_id in sorted(layers))), "")
    warned = WARNED if known and layers & wary(simulation, npc_id) else ""
    return Asked(facts=tuple(clue_fact(quest_id, layer_id, _s(clue.get("id"))) for quest_id, layer_id, clue, _ in known),
                 theory=theory, knows=bool(known or own), changes=tuple(changes), lines=tuple(lines),
                 opening=frozenset(opening), aside=own or warned or ASIDE)


def open_question(quest: Mapping[str, Any]) -> str:
    """The question a deep quest is on: the deepest one standing, else the deepest it ever asked."""
    layers = [layer for layer in L.layers_of(quest) if _s(layer.get("state"))]
    standing = [layer for layer in layers if _s(layer.get("state")) in {L.OPEN, L.LOST}]
    return _s((standing or layers or L.layers_of(quest)[:1] or [{}])[-1].get("question"))


__all__ = ["ASIDE", "ASK", "Asked", "EARLY", "LOOSE", "THEORY", "asked", "clue_facts", "open_question", "topic_id",
           "topics"]
