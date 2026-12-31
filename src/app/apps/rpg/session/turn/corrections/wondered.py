"""Corrections of lines that ask, turn down or remark, said to nobody: what the hero wonders of somebody or something is
told from what they know, a thing turned down is left alone, and a remark is only said aloud. Each was asked back, or
played as something the line never said (docs/rpg/design/after-hollowmere-plan.md, 1b)."""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.rules.economy.wares import sold_kinds
from app.apps.rpg.rules.intent.reading import Family, IntentCandidate, ReadingSlots
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled, told
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.naming import named_in, put_to_here, words_of

_OF = r"(?P<of>[^,;:.!?]+?)"
_END = r"\s*[?.!]*\s*$"
_WONDERS = tuple(re.compile(rf"^\W*(?:so,?\s+|and\s+|but\s+)?{asks}{_END}", re.I) for asks in (
    rf"who(?:'s|\u2019s| is| are) {_OF}",
    rf"what do (?:people|they|folks?|others|the \w+|you all) (?:say|think|make) (?:about|of) {_OF}",
    rf"what(?:'s|\u2019s| is| are) {_OF} like",
    r"what(?:'s|\u2019s| is| are) (?P<plain>(?:an? |the )?[^,;:.!?]+?)",
    rf"(?:should|can|could|do) (?:i|we) trust {_OF}",
    rf"(?:is|are) {_OF} (?:dangerous|safe|trustworthy|honest|friendly|to be trusted|worth (?:it|visiting|trusting))",
    rf"if (?:i|we) (?:went|go|travelled|walked) to {_OF}, what (?:would|will|might|could) (?:i|we) (?:find|see|meet)(?: there)?",
))
_ONLY_ONE = frozenset({"it", "this", "that", "he", "she", "they", "here", "there", "i", "me", "my name", "you", "going on"})
# What a question of the plain kind ("what is the ...") may be about: an errand's "what is the price" names a ware as well.
_PLAIN_KINDS = frozenset({"person", "place", "group", "creature", "item", "skill"})


def _one_meant(line: Line, name: str, kinds: frozenset[str] | None = None) -> Any:
    """The one thing of the scene ``name`` is a name of, the whole of one first and those here before the rest; what the
    model aimed at, when two could be meant; else ``None``."""
    said = re.sub(r"^(?:an?|the|my) ", "", words_of(name))
    if not said or said in _ONLY_ONE:
        return None

    def whole(entity: Any) -> bool:
        return any(re.sub(r"^(?:an?|the) ", "", words_of(one)) == said for one in entity.names)

    fits = [entity for entity in line.scene.entities
            if (kinds is None or entity.kind in kinds) and entity.kind not in {"ask", "word", "matter", "undertaking"}]
    for among in ([entity for entity in fits if whole(entity)],
                  [entity for entity in fits if named_in(entity, f" {said} ")]):
        for nearest in ([entity for entity in among if entity.here], among):
            if len({entity.entity_id for entity in nearest}) == 1:
                return nearest[0]
        if among:
            aimed = {target for row in line.readings for target in (row.target_id, *row.slots.topics) if target}
            return next((entity for entity in among if entity.entity_id in aimed), None)
    return None


@correction("What do people say about Miri?")
def asked_about(line: Line) -> ModelReading | None:
    """It was read as what others are up to, put to whoever stood there, or asked back: asked of no one, what the hero
    knows of them is told, and an honest word where that is nothing. Put to somebody, by name or because the hero is
    talking with them, it is theirs to answer."""
    if not line.to_no_one or put_to_here(line.scene, line.text):
        return None
    if line.scene.focus_id in line.here and (line.first is None or line.first.family == "talk"):
        return None
    for asks in _WONDERS:
        if (found := asks.match(line.text)) is None:
            continue
        words = found.groupdict()
        about = _one_meant(line, words.get("of") or "") if words.get("of") else _one_meant(line, words.get("plain") or "", _PLAIN_KINDS)
        if about is None:
            continue
        first = line.first
        if first is not None and first.confidence >= TRUSTED and (
                first.reason == "check:recall_lore" or first.family in {"look", "inspect"} and first.target_id == about.entity_id):
            return None  # the hero racks their memory, or looks it over: the engine's own answers already
        if about.kind == "place" and about.entity_id != line.scene.place_id:
            return settled("look", about.entity_id, "place")  # what is known of it, from where the hero stands
        return told("known", (about.entity_id,))
    return None


_PRICE = re.compile(r"\b(?:how much|price|cost|worth it|have left|afford)\b", re.I)


_ANY_FOOD = re.compile(r"\b(?:what|which|any|all)\b[^.!?]*\b(?:food|provisions|rations|(?:to|can i|could i|we) eat)\b", re.I)
_GOES = re.compile(r"[.!?;]\s*(?:i|we) (?:go|do|will|take it|buy it)\b", re.I)  # "Could you take me there? I go.": it is done


@correction("How much for a bowl of stew?")
def asked_of_the_game(line: Line) -> ModelReading | None:
    """A thing on sale, a skill, a quest or something carried, asked about with nobody to ask: it was told that no one
    was being asked. The game knows its price, what it is, and who would buy it; what is only supposed is not done."""
    if not line.asked or not line.to_no_one or line.question or _GOES.search(line.text):
        return None
    for row in sorted(line.asked, key=lambda one: -one.confidence):
        target = line.scene.entity(row.target_id or "")
        if target is None:
            if row.family == "buy" and not row.target_id:
                return told("wares")
            continue
        if target.kind == "offer":  # "What food is sold here that I can carry?" was told the one ware the model picked
            kinds = sold_kinds(line.simulation, (target.entity_id,)) if _ANY_FOOD.search(line.text) else ()
            return told(kinds[0]) if kinds == ("food",) else told("offers", (target.entity_id,))
        if target.kind == "quest":
            return told("quests", (target.entity_id,))
        if target.kind == "person" and not named_in(target, line.said):
            continue  # "what if I punched somebody?": the model's guess at whom is nobody the line speaks of
        if target.kind in _PLAIN_KINDS:
            return told("known", (target.entity_id,))
    return None


@correction("How much is the hot stew?", "status")
def one_price(line: Line) -> ModelReading | None:
    """It was told the prices of everything to eat and drink in the street: the one ware the line names is priced."""
    if not line.to_no_one or not _PRICE.search(line.text) or not {"food", "beds", "wares"} & set(line.readings[0].slots.status):
        return None
    said = {entity.entity_id for entity in line.scene.of("offer", here=True)
            if any(re.search(rf"\b{re.escape(name)}\b", line.said) for one in entity.names if (name := re.sub(r"^(?:an?|the) ", "", words_of(one))))}
    return told("offers", tuple(sorted(said))) if len(said) == 1 else None


_SOLD_HERE = re.compile(r"\bwhat\b(?:(?!\byou\b)[^.;!?,])*\b(?:for sale|on sale|sold|can (?:i|we) buy)\b(?:(?!\byou\b)[^.;!?,])*\bhere\b", re.I)


@correction("What food is for sale here, and what does it cost?", "talk")
def sold_here(line: Line) -> ModelReading | None:
    """It was put to whoever the hero had last spoken with, who sold pickles and wouldn't guess at another's price: what
    is sold in a place, asked of nobody by name, is the game's to list, with its prices."""
    if not line.to_no_one or line.readings[0].slots.step or not _SOLD_HERE.search(line.text):
        return None
    return told("food") if _ANY_FOOD.search(line.text) else told("wares")


_DECLINES = re.compile(
    r"^\W*(?:(?:no|nah|nope)(?:,? (?:thanks|thank you|not now|not today|sorry))?|not (?:now|today|yet|interested|for me)|never ?mind|"
    r"maybe (?:later|another time)|(?:another|some other) time|(?:i|we)(?:'d|\u2019d| would) rather not(?: \w+){0,5}|"
    r"(?:i|we) (?:don['\u2019]?t|do not) want (?:to|any)(?: \w+){0,5}|(?:i|we) (?:decide|choose|chose|decided) not to(?: \w+){0,5}|"
    r"(?:i|we)(?:'ll|\u2019ll| will) pass(?: on (?:it|that|this))?|leave it(?: be)?|(?:i|we) (?:decline|refuse)(?: \w+){0,4})\W*$", re.I)


_WEATHER = re.compile(r"^\W*(?:(?:and|so)\s+)?(?:how (?:cold|warm|hot|wet|windy)(?: is it|'s it|\u2019s it)\b"
                      r"|(?:what(?:'s|\u2019s| is)|how(?:'s|\u2019s| is)) the (?:weather|temperature)\b"
                      r"(?! (?:going to|gonna|like(?:ly)? to|tomorrow|tonight|like tomorrow|like tonight))"
                      r"|what (?:weather|temperature) is it\b|why is it so (?:cold|warm|hot|wet)\b)", re.I)


@correction("How cold is it here, and why?")
def weather_now(line: Line) -> ModelReading | None:
    """It was asked back whom the hero meant to ask: how cold it is, anyone can feel, and what it will do ("will it snow
    tonight?") the hero reads in the sky."""
    if line.to_no_one and _WEATHER.search(line.text):
        return told("weather")
    first = line.first
    if line.to_no_one and line.is_question and first is not None and first.family == "explore" and first.slots.forecast:
        return settled("explore", forecast=True)
    return None


@correction("No thanks")
def declined(line: Line) -> ModelReading | None:
    """It was asked whom the hero was turning down, and "not now" waited half an hour: turned down, a thing is left
    alone. Whoever the hero talks with hears it; with nobody, nothing is done and no time passes."""
    if line.foes or line.called or not _DECLINES.match(line.text):
        return None
    first = line.first
    if first is not None and first.confidence >= TRUSTED and (
            first.family not in {"talk", "decline", "status", "wait", "clarify"} or first.family == "talk" and first.target_id):
        return None
    hearer = line.scene.focus_id if line.scene.focus_id in line.here else ""
    return settled("decline", hearer, "person") if hearer else settled("decline", status=("declined",))


_REMARKS = re.compile(
    r"^\W*(?:(?:this|that|it|the [\w' -]+?|these|those|everything|nothing)(?:'s|\u2019s)?\s+(?:is|was|are|were|looks?|sounds?|seems?|feels?|smells?|"
    r"would|could|might|must|runs?|\w+s)\b.*|what an? [\w ,'-]+|(?:how )?(?:interesting|curious|strange|odd|beautiful|fascinating|lovely|wonderful|"
    r"impressive|marvell?ous|incredible|charming|terrible|awful|good|nice|great|hmm+|huh|wow|ah|oh))[\s.!\u2026]*$", re.I)


@correction("The current runs fast.")
def remark(line: Line) -> ModelReading | None:
    """It was asked what the hero means to do with the current: a remark is only said. Whoever the hero talks with, or
    the one person here, hears it."""
    if line.is_question or line.foes or line.called or not _REMARKS.match(line.text):
        return None
    people = [entity.entity_id for entity in line.scene.of("person", here=True)]
    hearer = line.scene.focus_id if line.scene.focus_id in line.here else people[0] if len(people) == 1 else ""
    return settled("talk", hearer, "person") if hearer else settled("talk", status=("remarked",))


@correction("What a great view.", "look")
def exclaimed(line: Line) -> ModelReading | list[Any] | None:
    """It looked round the room, for a "what a ..." that asks for no look."""
    return remark.apply(line) if re.match(r"^\W*what an? ", line.text, re.I) and not line.readings[0].target_id else None


_LOOKS_ROUND = re.compile(r"^\W*(?:what(?:'s|\u2019s| is) (?:(?:going on|happening) )?(?:around )?here|where (?:am i|are we)(?: now)?|"
                          r"what (?:can|do) (?:i|we) see(?: here)?)\W*$", re.I)


@correction("What's here?")
def looked_round(line: Line) -> ModelReading | None:
    """It was told where wishes of the story go, and "where am I?" the hero's level."""
    return settled("look") if _LOOKS_ROUND.match(line.text) and not line.called else None


@correction("Where is the wilderness?", "look")
def the_way_there(line: Line) -> ModelReading | None:
    """With no place read in it, it looked round the market: the one place it names is told the way to."""
    asks = re.match(rf"^\W*(?:and\s+|so\s+)?where(?:'s|\u2019s| is| are) {_OF}{_END}", line.text, re.I)
    if asks is None or line.called:
        return None
    place = _one_meant(line, asks["of"], frozenset({"place"}))
    if place is None or place.entity_id == line.scene.place_id:
        return None
    return settled("look", place.entity_id, "place", reason="asks_the_way")


_CATCHES_BREATH = re.compile(r"^\W*(?:(?:i|we)\s+(?:stop to\s+|pause to\s+)?)?(?:catch (?:my|our) breath|take a (?:short |quick )?(?:breather|break|rest)|"
                             r"rest (?:for )?a (?:while|bit|moment|little)|have a (?:short |quick )?rest)\W*$", re.I)


@correction("I catch my breath")
def short_rest(line: Line) -> ModelReading | None:
    """It was a try that nothing came of, and "rest for a while" was read as hiding."""
    if line.foes or line.called or not _CATCHES_BREATH.match(line.text):
        return None
    return None if line.first is not None and line.first.family == "rest" and line.first.confidence >= TRUSTED \
        else settled("rest", rest="while")


_TAKES_OFF = re.compile(r"^\W*(?:i\s+)?(?:unequip|unwield|take off|remove|put away|put (?:my|the) [\w ]+? away|sheathe|holster|stow)\b", re.I)
_PARTS_WITH = re.compile(r"\b(?:sell|give|hand|drop|trade|leave)\b", re.I)  # "I take off my cloak and sell it": the sale is meant
_LOOKS_CLOSELY = re.compile(r"^\W*(?:i\s+)?(?:examine|inspect|study|describe|look (?:closely )?at|check|look over)\b", re.I)


_KEEPS_WATCH = re.compile(r"^\W*(?:i\s+)?(?:keep|stand|take the) (?:watch|guard|lookout)\W*$", re.I)


@correction("keep watch", "order")
def keeps_watch(line: Line) -> ModelReading | None:
    """It was an order to somebody who doesn't travel with the hero: with no one along to order, the hero does it."""
    return settled("wait") if _KEEPS_WATCH.match(line.text) and not active_members(line.simulation) else None


def _by_one_of_them(entity: Any, said: str) -> bool:
    """Whether the line names one of a thing carried by the many: "my ration" of the Trail Rations."""
    last = words_of(entity.names[0]).split()[-1:] if entity.names else []
    return bool(last) and last[0].endswith("s") and len(last[0]) > 4 and f" {last[0][:-1]} " in said


@correction("Check the travel cloak for damage")
def its_own_thing(line: Line) -> list[IntentCandidate] | ModelReading | None:
    """Something carried, named by a line that says to look at it or put it away, was attacked, put on or crafted: the
    verb the line begins with says which it is."""
    looks = _LOOKS_CLOSELY.match(line.text)
    if line.foes or line.is_question or not looks and not _TAKES_OFF.match(line.text):
        return None
    family: Family = "look" if looks else "unequip"
    if line.first is not None and line.first.family in {family, "inspect"} and line.first.confidence >= TRUSTED:
        return None
    if looks and line.first is not None and line.first.family in {"check", "treat", "read"}:
        return None  # a try at finding something out, or somebody cared for
    if not looks and line.first is not None and line.first.family in {"sell", "give", "drop"} and _PARTS_WITH.search(line.text):
        return None
    items = [entity for entity in line.scene.of("item") if named_in(entity, line.said) or _by_one_of_them(entity, line.said)]
    held = [entity for entity in items if entity.here] or items
    if len({entity.entity_id for entity in held}) != 1:
        return None
    if line.first is not None and line.first.target_id == held[0].entity_id:
        rest = [row for row in line.readings[1:] if row.family == family]
        return [replace(line.first, family=family, confidence=TRUSTED, slots=ReadingSlots()), *rest]
    return settled(family, held[0].entity_id, "item")


__all__ = ["asked_about", "asked_of_the_game", "declined", "exclaimed", "its_own_thing", "keeps_watch", "looked_round", "one_price", "remark", "short_rest",
           "sold_here", "the_way_there", "weather_now"]
