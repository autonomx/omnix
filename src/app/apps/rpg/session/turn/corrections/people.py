"""Corrections of lines said to somebody, or about them."""
from __future__ import annotations

import re
from dataclasses import replace

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.session.turn import intent_asked as asked, intent_quests as quests
from app.apps.rpg.session.turn.intent_decide import CLOSE, answered, beside_already as _beside_already
from app.apps.rpg.session.turn.intent_help import help_asked as _help_asked
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled, told, where_they_are
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.naming import given_to_away, named_here, named_in, put_to_here, words_of
from app.apps.rpg.foundation.state.party_book import active_members

# Close kin spoken to by the tie: as a line opens ("Mother, ..."), or as whom it is said to ("I ask my mother ...").
_KIN = r"(?:mother|mum|mom|mama|ma|father|dad|papa|pa|sister|brother|son|daughter|husband|wife)\b"
_KIN_CALLED = re.compile(rf"^\W*(?:my dear |dear )?{_KIN}\s*[,!:.]|\b(?:ask|tell|beg|greet|thank|call|to|with) my {_KIN}(?!'s|\u2019s)",
                         re.I)
_LISTENS = re.compile(r"\b(?:listen(?:ing)?|overhear|eavesdrop(?:ping)?)\b", re.I)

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
    """What is asked about is a matter of theirs, where the line has its words (``intent_quests.with_matters``)."""
    return [quests.with_matters(row, line.scene.entity(row.target_id or ""), line.text) for row in line.readings]


@correction("Nell, I found the name under the paint")
def job_reported(line: Line) -> Readings:
    """A word to a fixer of a job that only waits to be reported is the report of it (``intent_quests.as_reported``)."""
    return [quests.as_reported(row, line.scene, line.simulation) for row in line.readings]


@correction("I eat with my mother at home", "party")
def home_not_a_partner(line: Line) -> Readings | None:
    """Read as making a home, it was told the hero has none to make: only a partner's home is made the hero's; with
    anyone else it is time spent with them."""
    from app.apps.rpg.foundation.state.kinship import HERO, current_partner

    first = line.readings[0]
    if first.slots.kin != "home" or not first.target_id or current_partner(line.simulation, HERO) == first.target_id:
        return None
    return line.first_with(family="talk", slots=ReadingSlots())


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
    from app.apps.rpg.rules.undertakings.moves import listen_choice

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
    from app.apps.rpg.rules.family.acts import carer_sought as sought

    child = "" if line.foes else sought(line.simulation, line.text)
    return settled("party", child, "person", kin="hire_carer") if child and line.called in ("", child) else None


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
    answer = None if line.foes else asked.asked_of_no_one(line.readings, line.text, sure=TRUSTED, called=line.called)
    return ModelReading(reading=answer) if answer else None


@correction("Would you give me the post?", "politics")
def office_asked_for(line: Line) -> ModelReading | None:
    """It was talk, and the one who would give it said no, and gave it a line later."""
    from app.apps.rpg.rules.politics.acts import office_asked_for as asks_for

    first = line.readings[0]
    if not first.asks or not asks_for(first.target_id, line.text):
        return None
    return ModelReading(reading=replace(first, asks=False, confidence=max(TRUSTED, first.confidence)))


@correction("I petition the council about the food shortages", "politics")
def petition_meant(line: Line) -> ModelReading | None:
    """The petition the line's words are for, whichever of them the reading took."""
    from app.apps.rpg.rules.politics.acts import petition_meant as meant_by

    first = line.readings[0]
    meant = meant_by(first.target_id, line.text)
    if meant == first.target_id:
        return None
    return ModelReading(reading=replace(first, target_id=meant, confidence=max(TRUSTED, first.confidence)))


@correction("Which councils hold power here?")
def who_rules_asked(line: Line) -> ModelReading | None:
    """It told the hero their own standing, and "How could I get an office?" was not understood: who governs and which
    offices are open is for anyone here to say (politics.md, 21). A holder asked by name is asked their price, which the
    rule sets."""
    from app.apps.rpg.rules.politics import corporate
    from app.apps.rpg.rules.politics.told import asked_of_rule, asked_of_shares, polity_named, topic_of

    if line.foes or not asked_of_rule(line.text) or line.called and not (
            asked_of_shares(line.text) and corporate.holds(line.simulation, line.called)):
        return None
    topic = topic_of(line.text)
    polity = polity_named(line.simulation, line.text) if topic == "sittings" else ""
    return told(topic, (polity,) if polity else ())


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
    if len(named) != 2:
        return None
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


__all__ = ["asked_of_no_one", "beside_already", "carer_sought", "companion_health", "fee_asked", "given_to_someone_away",
           "help_asked", "home_not_a_partner", "job_reported", "kin_elsewhere", "kin_not_flirted_with", "kin_spoken_to",
           "listens", "listens_to_plans", "lore_put_to_them", "office_asked_for", "petition_meant", "question_put_to_someone",
           "quest_managed", "quest_not_lore", "said_to_the_hearer", "said_to_them", "said_to_them_by_name", "several_statuses",
           "their_matters", "two_spoken_to", "who_rules_asked"]
