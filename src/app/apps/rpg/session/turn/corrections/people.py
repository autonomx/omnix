"""Corrections of lines said to somebody, or about them."""
from __future__ import annotations

import re
from dataclasses import replace

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.kinship import HERO, close_kin, current_partner, family_of, minors
from app.apps.rpg.rules.dialogue.matters import kept_named
from app.apps.rpg.rules.family.acts import carer_sought as sought, child_asked_about
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.rules.politics import corporate
from app.apps.rpg.rules.politics.acts import (
    office_asked_for as asks_for,
    petition_meant as meant_by,
    sway_meant,
)
from app.apps.rpg.rules.politics.told import asked_of_rule, asked_of_shares, offices_read, petition_elsewhere, polity_named, topic_of, vote_asked
from app.apps.rpg.rules.undertakings.moves import listen_choice
from app.apps.rpg.session.turn import intent_asked as asked, intent_quests as quests
from app.apps.rpg.session.turn.intent_decide import CLOSE, answered, beside_already as _beside_already
from app.apps.rpg.session.turn.intent_help import help_asked as _help_asked
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled, told, where_they_are
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.naming import given_to_away, named_here, named_in, place_named, put_to_here, words_of
from app.apps.rpg.foundation.state.party_book import active_members

# Close kin spoken to by the tie: as a line opens ("Mother, ..."), or as whom it is said to ("I ask my mother ...").
_KIN = r"(?:mother|mum|mom|mama|ma|father|dad|papa|pa|sister|brother|son|daughter|husband|wife)\b"
_KIN_CALLED = re.compile(rf"^\W*(?:my dear |dear )?{_KIN}\s*[,!:.]|\b(?:ask|tell|beg|greet|thank|call|to|with) my {_KIN}(?!'s|\u2019s)",
                         re.I)
_LISTENS = re.compile(r"\b(?:listen(?:ing)?|overhear|eavesdrop(?:ping)?)\b", re.I)
# An evening asked for, not a companion for the road: what is done together, and no way it leads to.
_TOGETHER = re.compile(r"\b(?:walk|stroll|danc|drink|supper|dinner|picnic|watch(?:ing)? the)\w*\b.*\bwith me\b"
                       r"|\bwith me\b.*\b(?:walk|stroll|dance|drink|supper|dinner|picnic)\b", re.I)
_SOMETIME = re.compile(r"\b(?:some ?time|some (?:evening|night|day)|one (?:evening|night|day)|this evening|tonight|"
                       r"one of these (?:days|nights|evenings)|after (?:your|their|his|her) (?:shift|work))\b"
                       r"|\b(?:a|for|the|this) (?:stroll|dance|picnic)\b", re.I)
_ON_THE_WAY = re.compile(r"\b(?:walk\w*|stroll\w*|with me)(?: with me)?(?: \w+)? (?:to|into|as far as)\b|\b(?:join|travel|hire)\b", re.I)
# A word in another spot, not a companion for the road: "walk with me into the inn, and we'll talk there".
_A_WORD = re.compile(r"\b(?:we(?:'|\u2019)ll|we (?:can|could|will)|let(?:'|\u2019)?s|let us|to|and) (?:\w+ )?(?:talk|speak)\b"
                     r"|\ba (?:quiet |private )?word\b", re.I)
_LIVES_WITH = re.compile(r"\b(?:liv(?:e|ing) (?:with|at|under|in) (?:me|us|my|our)|mov(?:e|ing) in(?:to)?(?: with)?)\b", re.I)
_KEEPS_HOUSE = re.compile(r"\b(?:keep|keeping|mind|look(?:ing)? after|watch over|see to|tak(?:e|ing) care of)\b[^.?!]*"
                          r"\b(?:our|my|the) (?:house|home)\b", re.I)
_GOES_WITH = re.compile(r"\b(?:i(?:(?:'|\u2019)(?:ll|d like to|m)| will| can| could| want to| am)?|let me|may i|can i|could i|shall i) "
                        r"(?:come|coming|go|going|walk|ride|sail|travel|tag)(?: along| aboard| down| up| there| back)? with you\b", re.I)
_A_QUEST = re.compile(r"\b(?:quests?|jobs?|tasks?|bount(?:y|ies)(?! on (?:me|my|us)\b))\b", re.I)
_LEFT_TO_DO = re.compile(r"\bwhat(?: do i (?:still |now )?(?:need|have) to| must i| am i (?:meant|supposed) to| have i (?:got |left )?to|(?:'|\u2019)?s"
                          r" left (?:for me )?to| is left (?:for me )?to|(?: i|(?:'|\u2019)?)s on my mind to) do\b(?P<of>.*)", re.I)
_THEIR_MIND = re.compile(r"\b(?:for you to|you (?:to )?(?:trust|back|want|mind|support)|do you (?:think|want|mind)|your (?:trust|word|price|mind))\b",
                         re.I)
_WORK = re.compile(r"\b(?:quests?|jobs?|tasks?|bount(?:y|ies)|requests?|errands?|hunts?|contracts?)\b", re.I)
_FOR_THE_ROAD = re.compile(r"\b(?:join|travel|hire|hired|party|road|journey|companions?)\b", re.I)

Readings = list[IntentCandidate]


@correction("I drop The Empty Shift")
def quest_managed(line: Line) -> ModelReading | None:
    """A quest of the log, or the log itself, named and nothing else said but what becomes of it (``intent_quests.quest_managed``)."""
    managed = quests.quest_managed(line.simulation, line.text)
    return ModelReading(reading=managed) if managed else None


@correction("Come with me, friend, we are going to the mill")
def beside_already(line: Line) -> Readings:
    """Asking along someone who already travels with the hero is no act of its own (``intent_decide.beside_already``)."""
    return _beside_already(line.readings, line.simulation)


@correction("Wil, was Lomax up on crane four last night?")
def their_matters(line: Line) -> Readings:
    """What is asked about is a matter of theirs, where the line has its words (``intent_quests.with_matters``); one
    they keep, that its author gave no topics, is found by code alone (``dialogue/matters.kept_named``)."""
    return [quests.with_matters(row, line.scene.entity(row.target_id or ""), line.text,
                                kept=kept_named(line.simulation, row.target_id or "", line.text)) for row in line.readings]


@correction("I talk to Maren about the lives owed at changeover")
def quest_put_to_them(line: Line) -> Readings:
    """A quest named to the person its open step is a talk with is that talk (``intent_quests.on_their_step``)."""
    return [quests.on_their_step(row, line.scene.entity(row.target_id or ""), line.text, line.simulation)
            for row in line.readings]


@correction("I buy the chit from Dunmore")
def bought_of_a_step(line: Line) -> ModelReading | None:
    """A story's thing bought from the one who has it is the step that sells it (``intent_quests.sold_by_step``)."""
    sold = quests.sold_by_step(line.readings, line.scene, line.text, line.simulation)
    return ModelReading(reading=sold) if sold else None


@correction("I turn the cups over before they are poured")
def tried_of_a_step(line: Line) -> ModelReading | None:
    """A deed that a story's open step names is the try, or the talk, that step asks for (``intent_quests.tried_by_step``,
    ``asked_by_step``, ``learnt_by_step``, ``kept_by_step``, ``sneaked_by_step``)."""
    said = (line.readings[0], line.scene, line.text, line.simulation) if line.readings else None
    tried = (quests.tried_by_step(*said) or quests.asked_by_step(*said) or quests.learnt_by_step(*said)
             or quests.kept_by_step(*said) or quests.sneaked_by_step(*said)) if said else None
    return ModelReading(reading=tried) if tried else None


@correction("I decide to shut the Cutters down")
def decided_of_a_step(line: Line) -> ModelReading | None:
    """A course that an open step here has the hero decide on, said as taken (``intent_quests.decided_by_step``)."""
    decided = quests.decided_by_step(line.scene, line.text, line.simulation)
    return ModelReading(reading=decided) if decided else None


@correction("Nell, I found the name under the paint")
def job_reported(line: Line) -> Readings:
    """A word to a fixer of a job that only waits to be reported is the report of it (``intent_quests.as_reported``)."""
    return [quests.as_reported(row, line.scene, line.simulation) for row in line.readings]


@correction("I eat with my mother at home", "party")
def home_not_a_partner(line: Line) -> Readings | None:
    """Read as making a home, it was told the hero has none to make: only a partner's home is made the hero's; with
    anyone else it is time spent with them."""
    first = line.readings[0]
    if first.slots.kin != "home" or not first.target_id or current_partner(line.simulation, HERO) == first.target_id:
        return None
    return line.first_with(family="talk", slots=ReadingSlots())


@correction("Mother, will you come and live with me when I have a house of my own?", "party")
def asked_to_live_with(line: Line) -> Readings | None:
    """The hero's mother named four silver a day for it: a home shared is no place in the party. A partner's is theirs
    to make (``home``); with anybody else it is a thing said to them."""
    first = line.readings[0]
    if (first.target_kind != "person" or first.slots.kin or first.slots.romance or first.slots.parting
            or not _LIVES_WITH.search(line.text) or _FOR_THE_ROAD.search(line.text)
            or current_partner(line.simulation, HERO) == first.target_id):
        return None
    return line.first_with(family="talk", slots=ReadingSlots())


@correction("Mother, would you stay behind and keep our house while we're away?", "party", "order")
def keeps_our_home(line: Line) -> Readings | None:
    """It was read as a parting (or a post to stand guard at), and the house had nobody to keep it: a partner or grown
    close family asked to keep the hero's home is asked that."""
    first = line.readings[0]
    if (first.target_kind != "person" or first.slots.kin or first.slots.romance or not _KEEPS_HOUSE.search(line.text)
            or first.target_id not in close_kin(line.simulation, HERO) or not family_of(line.simulation).get("home")):
        return None
    return line.first_with(family="party", second_target_id=None, slots=ReadingSlots(kin="keep_home"))


@correction("I'll come aboard with you", "party")
def goes_with_them(line: Line) -> Readings | None:
    """The hero offers to go along with somebody, who was asked to join the hero and refused: it is a thing said to them."""
    first = line.readings[0]
    if first.target_kind != "person" or first.slots.kin or first.slots.romance or first.slots.parting or not _GOES_WITH.search(line.text):
        return None
    return line.first_with(family="talk", slots=ReadingSlots())


@correction("Jory, would you walk by the river with me some evening?", "party")
def asked_out(line: Line) -> Readings | None:
    """It was read as taking them on, and they named a wage by the day: it is a thing said to them, warmly meant."""
    first = line.readings[0]
    if (first.target_kind == "person" and not first.slots.kin and not first.slots.romance and not first.slots.parting
            and _A_WORD.search(line.text) and not _FOR_THE_ROAD.search(line.text)):
        return line.first_with(family="talk", slots=ReadingSlots())  # "walk with me into the inn, and we'll talk there"
    if (first.target_kind != "person" or first.slots.kin or first.slots.romance or first.slots.parting or _ON_THE_WAY.search(line.text)
            or not _TOGETHER.search(line.text) or not _SOMETIME.search(line.text)):
        return None
    return line.first_with(family="talk", slots=ReadingSlots(manner="flirting"))


@correction("What do I owe and what do I own?")
def several_statuses(line: Line) -> Readings | None:
    """It asks two things of the hero at once: both are told, not the surer one."""
    if len(line.readings) < 2 or any(reading.family != "status" for reading in line.readings):
        return None
    first = line.readings[0]
    topics = tuple(dict.fromkeys(topic for reading in line.readings for topic in reading.slots.status))
    return [replace(first, confidence=max(TRUSTED + CLOSE, first.confidence), slots=first.slots.model_copy(update={"status": topics}))]


@correction("I listen in on what they are saying")
def listens(line: Line) -> Readings | None:
    """It was told what the hero had found out so far: it is a try at hearing."""
    first = line.first
    if first is None or line.asks or first.slots.status != ("doings",) or not _LISTENS.search(line.text):
        return None
    return line.first_with(family="check", reason="check:notice", confidence=max(TRUSTED, first.confidence), slots=ReadingSlots())


@correction("I listen in on what Ilse and Teodor are talking about")
def listens_to_plans(line: Line) -> ModelReading | None:
    """It was a try at noticing nothing in particular, though the two had something under way: it is the same move as
    listening closer from the card (undertakings.md, 8)."""
    first = line.first
    if first is None or first.reason != "check:notice" or not _LISTENS.search(line.text):
        return None
    heard = listen_choice(line.simulation, named_here(line.scene, line.text))
    return ModelReading(reading=replace(first, family="undertaking", target_id=heard, target_kind="",
                                        confidence=max(TRUSTED, first.confidence))) if heard else None


@correction("Mother, it's good to see you. Sit with me a while?")
def kin_not_flirted_with(line: Line) -> Readings | None:
    """It was read as flirting: warmth to the hero's own blood or guardian is never that, however it is worded."""
    from app.apps.rpg.foundation.state.kin import kin_of

    if not any(row.family == "talk" and row.slots.manner == "flirting" for row in line.readings):
        return None
    kin_by = {who: row["path"] for who, row in kin_of(line.simulation, "hero").items()}
    return [replace(row, slots=row.slots.model_copy(update={"manner": ""}))
            if row.slots.manner == "flirting" and kin_by.get(row.target_id or "", ("partner",))[0] != "partner"
            else row for row in line.readings]


@correction("I want to hire someone to look after Marrow")
def carer_sought(line: Line) -> ModelReading | None:
    """It was put to their other parent, who knew of nobody: a hand of the town minds a child for a wage (family.md, 7)."""
    child = "" if line.foes else sought(line.simulation, line.text)
    return settled("party", child, "person", kin="hire_carer") if child and line.called in ("", child) else None


_MINDS_A_CHILD = re.compile(r"\b(?:look(?:ing)? after|mind|watch(?: over)?|care for|tak(?:e|ing) care of|sit with|raise|keep)\b"
                            r"[^.?!]*\b(?:child(?:ren)?|bab(?:y|ies)|bairns?|infant|little ones?|grandchild(?:ren)?)\b", re.I)


@correction("Mother, will you look after the child when it comes?", "order")
def asked_to_mind_a_child(line: Line) -> ModelReading | None:
    """It was read as an order to stand guard over the hero, and a companion asked about the baby took up their post: who
    will mind a child is talked over with them, unless the child is here to be guarded."""
    first = line.readings[0] if line.readings else None
    if first is None or first.family != "order" or first.slots.order != "guard" or not first.target_id or line.foes or not _MINDS_A_CHILD.search(line.text) \
            or first.second_target_id in minors(line.simulation):
        return None
    return settled("talk", first.target_id, "person", asks=True)


@correction("Mother, could you spare me something to eat?")
def help_asked(line: Line) -> ModelReading | None:
    """Food or a bed asked of somebody close (``intent_help.help_asked``)."""
    help_ = None if line.foes else _help_asked(line.simulation, line.scene, line.text, sure=TRUSTED, readings=line.readings)
    return ModelReading(reading=help_) if help_ else None


@correction("What do you charge to treat a wound?")
def fee_asked(line: Line) -> ModelReading | None:
    """What a healer asks for their care (``intent_asked.fee_asked``)."""
    fee = asked.fee_asked(line.simulation, line.scene, line.readings, line.text, sure=TRUSTED)
    return ModelReading(reading=fee) if fee else None


@correction("How is Rhee's health?")
def companion_health(line: Line) -> ModelReading | None:
    """How a companion is, asked of no one (``intent_asked.companion_health``)."""
    health = None if line.foes else asked.companion_health(line.simulation, line.scene, line.readings, line.text, sure=TRUSTED)
    return ModelReading(reading=health) if health else None


@correction("What heals an infection?")
def asked_of_no_one(line: Line) -> ModelReading | None:
    """A question the hero's standing answers, asked of no one (``intent_asked.asked_of_no_one``)."""
    answer = None if line.foes else asked.asked_of_no_one(line.readings, line.text, sure=TRUSTED, called=bool(line.called))
    return ModelReading(reading=answer) if answer else None


_ASKS_SOMEBODY = re.compile(r"\s*i ask (?:who|what|when|where|why|how|which|if|whether)\b", re.I)
_HEROS_OWN = frozenset({"inventory", "progress", "quests", "skills", "standing", "doings"})


@correction("How much do I owe for this, Captain Dall?", "status")
def asked_by_name(line: Line) -> ModelReading | None:
    """A question put by name to somebody here was read as the hero looking over what they have, and answered with the
    list of their pack: whoever is called is the one who answers."""
    first = line.readings[0]
    if line.foes or not first.asks or not _HEROS_OWN.intersection(first.slots.status):
        return None
    if line.called:
        return settled("talk", line.called, "person", asks=True)
    people = [entity.entity_id for entity in line.scene.entities if entity.here and entity.kind == "person"]
    if not people or first.slots.status != ("doings",) or not _ASKS_SOMEBODY.match(line.text):
        return None
    # "I ask who is looking for an escort" was told what the hero had overheard: nothing. Asked of several, whoever
    # speaks up answers.
    asked_them = line.scene.focus_id or (people[0] if len(people) == 1 else "")
    return settled("talk", asked_them, "person", asks=True) if asked_them else settled("talk", asks=True)


@correction("Would you give me the post?", "politics")
def office_asked_for(line: Line) -> ModelReading | None:
    """It was talk, and the one who would give it said no, and gave it a line later."""
    first = line.readings[0]
    if not first.asks or not asks_for(first.target_id or "", line.text):
        return None
    return ModelReading(reading=replace(first, asks=False, confidence=max(TRUSTED, first.confidence)))


@correction("I petition the Marrow Guild to pay bounties on the creatures, where none of its officers is")
def petitioned_elsewhere(line: Line) -> ModelReading | None:
    """A petition is put to somebody who holds an office, face to face. With none of them here it was no act on offer,
    and the line was "I couldn't tell what you mean to do": who holds the offices, and where they are."""
    if line.foes or line.is_question or not (polity := petition_elsewhere(line.simulation, line.text)):
        return None
    return told("petition", (polity,))


@correction("I petition the council about the food shortages", "politics")
def petition_meant(line: Line) -> ModelReading | None:
    """The petition the line's words are for, whichever of them the reading took."""
    first = line.readings[0]
    target = first.target_id or ""
    meant = meant_by(target, line.text)
    if meant == target:
        return None
    return ModelReading(reading=replace(first, target_id=meant, confidence=max(TRUSTED, first.confidence)))


@correction("I vote for paying the bounty, with no bounty before the council", "politics")
def vote_not_before_it(line: Line) -> ModelReading | None:
    """The nearest vote on offer was a guess, and the line was "I couldn't tell what you mean to do": the hero is told
    what their council has before it."""
    first = line.readings[0]
    if first.asks or first.confidence >= TRUSTED or not (asked_back := vote_asked(line.simulation, _s(first.target_id), line.text)):
        return None
    return ModelReading(question=asked_back, question_about="politics")


@correction("I offer Captain Dall a bribe for his vote", "lend", "pay", "check", "talk")
def vote_bought(line: Line) -> ModelReading | None:
    """A bribe to someone with a vote was read as a gift: the coin was theirs and nothing came of it. Whether it can be
    had, and for how much, is the rule's to say. A question about it is still asked."""
    first = line.readings[0]
    if line.foes or line.is_question or first.asks or not (
            sway := sway_meant(line.simulation, first.target_id or "", line.text)):
        return None
    return settled("politics", sway, "politics")


@correction("Which councils hold power here?")
def who_rules_asked(line: Line) -> ModelReading | None:
    """It told the hero their own standing, and "How could I get an office?" was not understood: who governs and which
    offices are open is for anyone here to say (politics.md, 21). A holder asked by name is asked their price, which the
    rule sets. What somebody here would have of the hero is theirs to say: "What would it take for you to trust me with
    more than a seat on the Bench?" was answered with the offices."""
    text = offices_read(line.simulation, line.text)
    first = line.readings[0] if line.readings else None
    if first and first.family == "talk" and first.target_id in line.here and _THEIR_MIND.search(line.text):
        return None
    if line.foes or not asked_of_rule(text) or line.called and not (
            asked_of_shares(line.text) and corporate.holds(line.simulation, line.called)):
        return None
    topic = topic_of(text)
    polity = polity_named(line.simulation, line.text) if topic == "sittings" else ""
    return told(topic, (polity,) if polity else ())


_CHILD_SOUGHT = re.compile(
    r"\b(?:orphan(?:ed|s)?|child(?:ren)?|kid|foundling)\b[^.?!]*\b(?:needs?|without|no|lacks?|wants?)\b[^.?!]*\b(?:family|home|parents?)\b"
    r"|\b(?:are|is) there\b[^.?!]*\b(?:orphans?|orphaned|foundlings?)\b"
    r"|\b(?:who|which|whom?|any(?:one|body)?|child(?:ren)?)\b[^.?!]*\b(?:can|could|may|might|to) (?:i |we )?(?:adopt|foster)\b", re.I)


@correction("Is there an orphan child here who needs a family?")
def child_sought(line: Line) -> ModelReading | None:
    """It was answered with a list of everyone in sight: whom the hero could take in is told from the ties. Asked of
    somebody by name, it is theirs to answer; a child who is named is asked for by the kin reading."""
    first = line.readings[0] if line.readings else None
    if (line.foes or line.called or not line.text.rstrip().endswith("?") or not _CHILD_SOUGHT.search(line.text)
            or first and first.slots.kin and first.target_id):
        return None
    return told("children")


_COMPANY = re.compile(
    r"\bwho(?:m|se|'s|\u2019s)?\b(?![^.?!]*\bhere with me\b)[^.?!]*\b(?:with me|travel(?:s|ling|ing)? with (?:me|us)"
    r"|in (?:my|our) (?:party|company|crew|band)|(?:my|our) companions?)\s*(?:now|right now|today|at the moment)?\s*(?:[?,.]|and\b)"
    r"|\b(?:who(?:m)?|how many(?: \w+)?|how many mouths)\b[^.?!]*\b(?:do|must|should|have) (?:i|we)\b[^.?!]*\bfeed\b", re.I)


@correction("Who is with me, and who do I have to feed?", "status", "look", "talk", "party")
def company_asked(line: Line) -> ModelReading | None:
    """It was answered with what people say of the hero: who travels with them, and what there is to eat."""
    return told("company") if line.to_no_one and line.is_question and _COMPANY.search(line.text) else None


_WHO_MINDS = re.compile(r"\bwho(?:m|ever)?\b[^.?!]*\b(?:look(?:s|ing|ed)? after|mind(?:s|ing)?|watch(?:es|ing)?(?: over)?|car(?:es?|ing) for"
                        r"|tak(?:es?|ing) care of|sit(?:s|ting)? with)\b"
                        r"|\b(?:is|was|has|will|did)\b[^.?!]*\b(?:looked after|minded|cared for|taken care of)\b", re.I)


@correction("Who will look after Tamsin while I am away?")
def who_minds_a_child(line: Line) -> ModelReading | None:
    """It was put to the infant herself, who hummed: who minds the hero's child is told from who keeps their home."""
    child = child_asked_about(line.simulation, line.text) if line.is_question and not line.foes and _WHO_MINDS.search(line.text) else ""
    return told("children", (child,)) if child and line.called in ("", child) else None


_TENDER = re.compile(r"^\W*(?:then )?i (?:\w+ly )?(?:hold|cradle|rock|cuddle|hug|kiss|soothe|comfort|feed|bathe|wash|dress|swaddle|tickle|lift"
                     r"|pick up|play with|sing (?:\w+ ){0,3}?(?:to|for)|sit with|take|carry|tuck)\b", re.I)


_BRINGS_ALONG = re.compile(r"\b(?:with (?:me|us)|along|away)\b", re.I)


@correction("I hold our child, and look at Ysolde and at them for a long while", "look", "party", "attempt", "game")
def tender_with_a_child(line: Line) -> ModelReading | None:
    """It asked back which of the two was looked at, and "I pick up Tamsin" was refused as asking a child to travel with
    the party, and a song for her came to nothing: time given to one's own child, here, is a moment with them. A child taken along stays that ask."""
    child = "" if (line.foes or line.is_question or not _TENDER.search(line.text) or _BRINGS_ALONG.search(line.text)
                   or place_named(line.scene, line.text, near=True)) else child_asked_about(line.simulation, line.text)
    return settled("talk", child, "person") if child and child in line.here else None


def _kin_spoken_to(line: Line) -> str:
    """The hero's close kin a line is said to by their tie ("Mother, ...", "I ask my mother ..."): the one its best
    reading, talk, is aimed at or is about; "" when the line speaks to nobody so."""
    from app.apps.rpg.foundation.state.kin import kin_of

    if not _KIN_CALLED.search(line.text):
        return ""
    kin, first = kin_of(line.simulation, "hero"), line.readings[0]
    return next((who for who in (first.target_id or "", *first.slots.topics) if _d(kin.get(who)).get("close")), "")


@correction("I ask my mother about the mill, with her across the city", "talk")
def kin_elsewhere(line: Line) -> ModelReading | None:
    """With nobody near it came to nothing: it is told where they are."""
    kin = _kin_spoken_to(line)
    return where_they_are(kin) if kin and kin not in line.here else None


@correction("Mother, what do you remember of my father?", "talk")
def kin_spoken_to(line: Line) -> Readings | None:
    """It was put to the last one spoken with ("I'm not your mother"): it is said to them."""
    kin = _kin_spoken_to(line)
    return line.first_with(target_id=kin, target_kind="person") if kin else None


@correction("Remind me what First Night in Aurelia is about")
def quest_not_lore(line: Line) -> ModelReading | None:
    """Of a quest in the log, it was rolled as lore and practised."""
    if line.first is None or line.first.reason != "check:recall_lore" or line.foes:
        return None
    named = any(quest.here and named_in(quest, line.said) for quest in line.scene.of("quest"))
    return told("quests") if named else None


@correction("How do I stand with the bounty on the Revenants?", "status")
def quest_not_standing(line: Line) -> ModelReading | None:
    """It told what people say of the hero, and nothing of how many are still to be beaten."""
    first = line.readings[0]
    return told("quests") if first.slots.status == ("standing",) and _A_QUEST.search(line.text) else None


@correction("What is The Name Read at the Gate about?", "status")
def quest_asked_about(line: Line) -> ModelReading | None:
    """The log's titles were told again, and nothing of the one asked about: it is told alone."""
    first = line.readings[0]
    if first.slots.status != ("quests",) or first.slots.topics:
        return None
    named = tuple(quest.entity_id for quest in line.scene.of("quest") if quest.here and named_in(quest, line.said))
    return told("quests", named) if named else None


_WHAT_THEY_HAVE = re.compile(r"^\W*(?:(?:and|so)\s+)?(?:what|which|do(?:es)?|has|have|is|are|any)\b", re.I)


@correction("What quests does Ysolde have for me?")
def work_they_have(line: Line) -> ModelReading | None:
    """It was asked back whom the hero meant, of a line that named her: what work somebody here has is theirs to say."""
    if not line.is_question or not line.to_no_one or not _WHAT_THEY_HAVE.match(line.text) or not _WORK.search(line.text):
        return None
    them = named_here(line.scene, line.text)
    return settled("talk", them[0], "person", asks=True, topics=("work",)) if len(them) == 1 else None


@correction("What do I need to do for the lamp-thieves request?", "talk")
def quest_not_asked_of_them(line: Line) -> ModelReading | None:
    """With nobody called, it was put to whoever stood there, who knew nothing of the work: it is in the hero's log."""
    asked_of = _LEFT_TO_DO.search(line.text)
    if asked_of is None or line.called or put_to_here(line.scene, line.text):
        return None
    of = asked_of["of"].strip(" ?.!").casefold()
    named = any(quest.here and named_in(quest, line.said) for quest in line.scene.of("quest"))
    return told("quests") if of in {"", "now", "next"} or _WORK.search(of) or named else None


@correction("I give my cloak to Dr. Kade", "give")
def given_to_someone_away(line: Line) -> Readings | None:
    """With her across the city, it was handed to the one person there: it is theirs to be given only where they are,
    and the rule says they are not here."""
    to = "" if line.readings[0].second_target_id else given_to_away(line.scene, line.text)
    return line.first_with(second_target_id=to) if to else None


@correction("Juno, who are you?")
def said_to_them(line: Line) -> Readings:
    """A line that names somebody here is said to them (``intent_asked.said_to_them``)."""
    return asked.said_to_them(line.readings, line.scene, line.text, sure=TRUSTED)


@correction("I ask Tamsin and Ines what they think")
def two_spoken_to(line: Line) -> ModelReading | None:
    """Two people spoken to in one line is no doubt about which: it is put to the one named first, and the other hears it."""
    between = line.decided.between
    if not between or not all(row.family == "talk" and row.target_id in line.here for row in between):
        return None
    named = [(entity, row) for row in between if (entity := line.scene.entity(row.target_id or "")) and named_in(entity, line.said)]
    if len(named) != 2:  # "Mother and Corin": one of them called by the tie
        from app.apps.rpg.foundation.state.kin import kin_of

        kin = kin_of(line.simulation, "hero") if named else {}
        return next((ModelReading(reading=row) for row in between if (tie := _s(_d(kin.get(row.target_id or "")).get("word")))
                     and re.search(rf"\b{re.escape(tie)}\b", line.text, re.IGNORECASE)), None)
    first = min(named, key=lambda pair: min(line.said.find(f" {word} ") for name in pair[0].names
                                            for word in (words_of(name), *words_of(name).split()) if f" {word} " in line.said))
    return ModelReading(reading=first[1])


@correction("What if I attacked the guide?")
def question_put_to_someone(line: Line) -> ModelReading | None:
    """What a line asks or supposes is put to whoever here can answer it (``intent_decide.answered``)."""
    answer = answered(list(line.asked), line.scene, choices=line.choices,
                      called=line.called or put_to_here(line.scene, line.text)) if line.asked else None
    return ModelReading(reading=answer) if answer is not None else None


@correction("Pell, what is a certified day worth?")
def said_to_them_by_name(line: Line) -> ModelReading | None:
    """It was read, unsure, as the hero's own standing and played as an attempt that came to nothing: what is said to
    someone here by name is said to them."""
    them = line.called or put_to_here(line.scene, line.text)
    return settled("talk", them, "person", asks=bool(re.search(r"^\W*(?:i|we) ask\b|\?[\W]*$", line.text, re.I))) if them else None


@correction("I ask Maren to take me downriver with the tether-crews", "talk")
def said_to_who_is_named(line: Line) -> Readings:
    """The ferryman of the next camp was taken for the one spoken to, and the line refused because he wasn't there,
    though it named the ferrywoman who was. A line said by name to somebody here is said to them, unless it also names
    the one elsewhere it was read as said to."""
    them = put_to_here(line.scene, line.text)
    elsewhere = {entity.entity_id for entity in line.scene.of("person", here=False) if not named_in(entity, line.said)}
    return [replace(row, target_id=them) if them and row.family == "talk" and row.target_id in elsewhere else row
            for row in line.readings]


_SPEAKS_TO_THEM = re.compile(r"^\W*(?:(?:i|we)\s+(?:\w+ly\s+|then\s+|also\s+)?)?(?:ask|tell|answer|reply to|say to|thank|remind|"
                             r"warn|assure|promise)\s+(?:her|him|them)\b", re.I)


@correction("I ask her what she pays for it")
def unsure_of_what_is_said(line: Line) -> ModelReading | None:
    """It was asked back whom the hero meant, a moment after they had spoken with her: the model knew who, and doubted
    only what was asked. What is said to "her" or "them" is said to whom the hero talks with."""
    first = line.first
    if (first is None or first.family != "talk" or not first.target_id or first.target_id != line.scene.focus_id
            or first.target_id not in line.here or not _SPEAKS_TO_THEM.search(line.text)):
        return None
    return ModelReading(reading=replace(first, confidence=max(TRUSTED + CLOSE, first.confidence)))


def _wholly_spoken(text: str) -> bool:
    """Whether the line is only words said aloud: one pair of quotation marks around all of it."""
    line = text.strip()
    return len(line) > 2 and line[0] in "\"\u201c" and line[-1] in "\"\u201d" and not re.search("[\"\u201c\u201d]", line[1:-1])


@correction("What will you do with it now?")
def said_to_the_hearer(line: Line) -> ModelReading | None:
    """It was asked back which "it": a question read as nothing at all, put while the hero talks with someone, is put to
    them. And so is a line wholly in quotation marks, or to a companion beside the hero when they talk with no one:
    "They'd given up.", said over a body, was asked back whom the hero was speaking to."""
    spoken = _wholly_spoken(line.text)
    if line.rows or not (spoken or line.is_question):
        return None
    hearer = line.scene.focus_id if line.scene.focus_id in line.here else next(
        (_s(row.get("npc_id")) for row in active_members(line.simulation) if spoken and _s(row.get("npc_id")) in line.here), "")
    return settled("talk", hearer, "person") if hearer else None


@correction("What are the two crews fighting over?")
def lore_put_to_them(line: Line) -> ModelReading | None:
    """It was read as lore to recall, which holds nothing of it, and told as a question that went unanswered: it is put
    to one of those it is about, or whoever the hero talks with."""
    from app.apps.rpg.rules.wayside import strangers_here

    if not line.rows or line.readings or not line.is_question or any(row.reason != "check:recall_lore" for row in line.asked):
        return None
    hearer = next((npc for npc in strangers_here(line.simulation) if npc in line.here), "") or (
        line.scene.focus_id if line.scene.focus_id in line.here else "")
    return settled("talk", hearer, "person", asks=True) if hearer else None


_OF_THEIR_CASE = re.compile(r"\b(?:bail|(?:my|a) (?:hearing|trial|sentence|day in court))\b", re.I)
_OF_THEIR_STAY = re.compile(
    r"\b(?:get|let|be) (?:me |us )?(?:out|free|released)\b|\bhow (?:long|much longer|many (?:hours|days))\b[^.;?]*\b(?:here|in|left|serve|held|cells?|jail)\b"
    r"|\b(?:my|the) (?:choices|options)\b|\bwhat (?:can|do|should) (?:i|we) do (?:now|next|here)\b|\bwhat happens (?:now|next|to me)\b", re.I)


@correction("Can I post bail?")
def their_own_case(line: Line) -> ModelReading | None:
    """Asked from the cells it was put to a captain, who said nothing, and "What are my choices now?" told the quests:
    how long the hero is held, their hearing and their bail are told."""
    from app.apps.rpg.rules.crime import cells, court

    held = bool(cells.held(line.simulation))
    if not line.is_question or not line.to_no_one or not (held or court.hearing(line.simulation)):
        return None
    if not (_OF_THEIR_CASE.search(line.text) or held and _OF_THEIR_STAY.search(line.text)):
        return None
    return told("stay")


__all__ = ["their_own_case", "tender_with_a_child", "tried_of_a_step", "decided_of_a_step", "who_minds_a_child", "keeps_our_home", "vote_not_before_it", "asked_to_mind_a_child", "asked_by_name", "asked_of_no_one", "asked_out", "asked_to_live_with", "unsure_of_what_is_said", "beside_already", "goes_with_them", "bought_of_a_step", "carer_sought", "child_sought", "companion_health", "fee_asked",
           "given_to_someone_away",
           "help_asked", "home_not_a_partner", "job_reported", "kin_elsewhere", "kin_not_flirted_with", "kin_spoken_to",
           "listens", "listens_to_plans", "lore_put_to_them", "office_asked_for", "petition_meant", "petitioned_elsewhere", "question_put_to_someone", "vote_bought", "work_they_have",
           "quest_asked_about", "quest_managed", "quest_not_lore", "quest_not_standing", "quest_put_to_them",
           "said_to_the_hearer", "said_to_them", "said_to_who_is_named", "said_to_them_by_name", "several_statuses",
           "their_matters", "two_spoken_to", "who_rules_asked"]
