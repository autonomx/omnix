"""How the hero finds out (docs/rpg/design/undertakings.md, section 8). Pure.

**The facts** of an undertaking are six: ``who`` (each member), ``what`` (its kind), ``where`` (its place), ``when``
(its window), ``why`` (the trouble it answers) and ``how`` (the step it is at). Each is learned apart, as code wrote it,
and kept in ``undertakings.known`` with how and from whom (``UndertakingLearned``). Nothing else of an undertaking ever
leaves the server.

**Overheard** (``talk_topics``, a topic kind of ``rules/ambient_talk``): two of its people at the hero's place, awake,
both members, or the two of a meeting under way, talk of one fact the hero doesn't have, in an order that suits the
kind: a lawful plan says what it is first, a lawless one when and where. Lawless talk is never said in front of the
hero unless both speakers are careless (caution 1 or less) or the place is one of theirs to sleep in: instead the hero
sees them lower their voices (``hushed``) and learns only who.

**Listening closer** (``listen``): a turn, from a hushed or open thread or from chatter's cue. The hero's ``notice``
check, against 13 and 2 more if the one speaking is careful: a success, one more fact; a failure is noticed, and they
stop.

**Signs** (``signs``): a step the hero was there for (``StepTaken.hero_saw``). The same person seen at the same place
for it on another day within three days gives who and where; two who are neither kin, household nor workmates seen
meeting give who of both.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import undertakings_book as book
from app.apps.rpg.foundation.state.changes import ConversationClosed, DoubtRaised, StateChange, UndertakingLearned

DAY = 1440
FACTS = ("who", "what", "where", "when", "why", "how")
LAWFUL_ORDER = ("what", "how", "where", "when", "why")
LAWLESS_ORDER = ("when", "where", "how", "what", "why")
CARELESS = 1  # caution at most this: lawless talk said in front of strangers
LISTEN_DIFFICULTY = 13
CAREFUL_SPEAKER = 2  # more, against a speaker of caution 4 or more
SIGN_DAYS = 3  # seen at the same place for its steps within this many days
CUE = "They lower their voices when you look over."
FROM_HIDING = 2  # less, from hiding (stealth-and-intrigue.md, 12)
CUE_UNSEEN = "They keep their voices down, and don't know you are there."
WHAT = {"burgle": "a break-in", "venture": "a stall of their own", "revenge": "a grudge against you",
        "raise_coin": "raising a sum", "employment": "looking for work", "collect": "asking for what they're owed",
        "learn": "finding someone to teach them", "help": "helping someone in need",
        "make_peace": "making up a quarrel", "search": "looking for someone missing",
        "investigate": "finding out who wronged them", "sabotage": "spoiling someone's goods",
        "blackmail": "asking coin for keeping quiet", "courtship": "courting",
        "organize": "getting others to press a grievance", "rob": "setting upon a caravan",
        "relocate": "moving away", "fence": "selling goods with no questions asked",
        "smuggle": "carrying goods past the customs"}
WHY = {"owes": "owing money", "short": "being short of coin", "wronged": "a wrong done to them",
       "missing": "someone missing", "quarrel": "a quarrel", "wants_out": "wanting out of their work"}
HOW = {"recruit": "finding someone to help", "look_over": "watching the place", "get_tool": "getting a tool",
       "get_paper": "getting a paper", "raise_sum": "raising the money", "find_place": "finding a place",
       "ask_about": "asking about", "bring_thing": "bringing something"}
FROM = {"overheard": "overheard", "listened": "listened in", "seen": "seen", "told": "told", "word": "word about"}


# -- the facts --------------------------------------------------------------------------------------------------------

def live(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    from app.apps.rpg.rules.undertakings.steps import live as rows

    return rows(simulation)


def members(row: Mapping[str, Any]) -> list[str]:
    return [_s(_d(member).get("npc_id")) for member in _l(row.get("members")) if _d(member).get("in") is not False]


def lawless(row: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.undertakings.choose import KINDS

    return bool(getattr(KINDS.get(_s(row.get("kind"))), "LAWLESS", False))


def facts_of(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, list[str]]:
    """Every fact there is to learn of one undertaking, by fact: its values as code writes them."""
    from app.apps.rpg.rules import meeting_places as M

    aim, window = _d(row.get("aim")), _d(row.get("window"))
    trouble = _d(_d(_d(_sections.undertakings_of(simulation)).get(book.TROUBLES)).get(_s(_d(row.get("why")).get("trouble"))))
    open_step = next((_d(step) for step in _l(row.get("steps")) if _s(_d(step).get("state")) == "planned"), {})
    place = _s(window.get("at")) or _s(aim.get("place")) or M.anchor_of(simulation, _s(row.get("settlement")))
    found = {"who": members(row), "what": [_s(row.get("kind"))], "where": [place] if place else [],
             "when": [str(int(window.get("from") or 0))] if window else [],
             "why": [_s(_d(trouble).get("kind"))] if _d(trouble).get("kind") else [],
             "how": [_s(open_step.get("does"))] if open_step.get("does") else []}
    return {fact: [value for value in values if value] for fact, values in found.items()}


def known(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """What the hero knows, by undertaking (``undertakings.known``)."""
    part = _d(_sections.undertakings_of(simulation))
    return {_s(key): _d(row) for key, row in _d(part.get(book.KNOWN)).items()}


def known_facts(simulation: Mapping[str, Any], undertaking_id: str) -> list[dict[str, Any]]:
    return [_d(fact) for fact in _l(known(simulation).get(undertaking_id, {}).get("facts"))]


def _has(simulation: Mapping[str, Any], undertaking_id: str, fact: str, value: str = "") -> bool:
    return any(_s(row.get("fact")) == fact and (not value or _s(row.get("value")) == value)
               for row in known_facts(simulation, undertaking_id))


def next_fact(simulation: Mapping[str, Any], undertaking_id: str, row: Mapping[str, Any]) -> tuple[str, str]:
    """The first fact of the kind's order the hero doesn't have: (fact, value), or ("", "")."""
    there = facts_of(simulation, row)
    for fact in LAWLESS_ORDER if lawless(row) else LAWFUL_ORDER:
        for value in there.get(fact, []):
            if not _has(simulation, undertaking_id, fact):
                return fact, value
    return "", ""


def learned(undertaking_id: str, fact: str, value: str, how: str, *, source: str = "", day: int = 0
            ) -> UndertakingLearned:
    return UndertakingLearned(undertaking_id=undertaking_id, fact=fact, value=value, how=how, source=source, day=day)


def _who(simulation: Mapping[str, Any], undertaking_id: str, people: Iterable[str], how: str, source: str, day: int
         ) -> list[StateChange]:
    return [learned(undertaking_id, "who", npc, how, source=source, day=day) for npc in people
            if npc and not _has(simulation, undertaking_id, "who", npc)]


# -- words ------------------------------------------------------------------------------------------------------------

def person_name(simulation: Mapping[str, Any], npc_id: str) -> str:
    from app.apps.rpg.rules.ambient_talk import names_of

    return names_of(simulation).get(npc_id, "someone")


def _place(simulation: Mapping[str, Any], place_id: str) -> str:
    world = _d(_sections.world_model_of(simulation))
    return _s(_d(_d(world.get("locations")).get(place_id)).get("name")) or "a place nearby"


def when_words(minute: int, now: int) -> str:
    """A window's minute as said on the day ``now`` falls in: tonight, tomorrow night, in three days' time at night."""
    from app.apps.rpg.rules.dialogue.scene import part_of_day

    days = minute // DAY - now // DAY
    part = part_of_day(minute)
    late = part in ("deep night", "late night")
    if minute < now:
        return "already past"
    if days <= 0:
        return "tonight" if late else f"today, in the {part}"
    if days == 1 and minute % DAY < 5 * 60:
        return "tonight, late"
    if days == 1:
        return "tomorrow night" if late else f"tomorrow, in the {part}"
    return f"in {days} days, at night" if late else f"in {days} days, in the {part}"


def words(simulation: Mapping[str, Any], fact: str, value: str, *, now: int) -> str:
    """A fact in plain words, as code writes it."""
    if fact == "who":
        return person_name(simulation, value)
    if fact == "what":
        return WHAT.get(value, "something of their own")
    if fact == "where":
        return _place(simulation, value)
    if fact == "when":
        return when_words(int(value or 0), now)
    if fact == "why":
        return WHY.get(value, "a trouble of theirs")
    return HOW.get(value, "getting ready")


def said(simulation: Mapping[str, Any], fact: str, value: str, *, now: int) -> str:
    """What the one speaking says of it (the talk's ``must_say``): one fact, nothing of what it is for."""
    text = words(simulation, fact, value, now=now)
    return {"what": f"what we have in hand: {text}", "where": f"the place: {text}", "when": f"the time: {text}",
            "why": f"the reason: {text}", "how": f"what comes next: {text}"}.get(fact, text)


# -- overheard --------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Talk:
    """Two of an undertaking's people the hero can overhear, and what of it they speak of."""

    undertaking_id: str
    lead: str
    other: str
    fact: str = ""
    value: str = ""
    hushed: bool = False
    learns: tuple[StateChange, ...] = field(default_factory=tuple)


def _careless(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules.undertakings.bent import character_of

    return character_of(simulation, npc_id).trait("caution") <= CARELESS


def _their_own(simulation: Mapping[str, Any], place: str, people: Sequence[str]) -> bool:
    """A place one of them sleeps in."""
    from app.apps.rpg.rules import routines

    return any(_s(_d(step).get("location_id")) == place and _s(_d(step).get("state")) == "asleep"
               for npc in people for step in routines.days_of(simulation).get(npc) or ())


def _speakers(row: Mapping[str, Any], pool: set[str], minute: int) -> tuple[str, str] | None:
    """Two of its people there: the leader first, then a partner; or the two of its meeting under way."""
    inside = [npc for npc in members(row) if npc in pool]
    if len(inside) >= 2:
        return inside[0], inside[1]
    for step in map(_d, _l(row.get("steps"))):
        if (_s(step.get("does")) == "recruit" and int(step.get("from") or 0) <= minute < int(step.get("to") or 0)
                and {_s(step.get("who")), _s(step.get("with"))} <= pool):
            return _s(step.get("who")), _s(step.get("with"))
    return None


def talk_topics(simulation: Mapping[str, Any], place: str, minute: int, pool: Sequence[str]) -> list[Talk]:
    """What of the world's undertakings the hero could overhear at ``place`` now, by id."""
    from app.apps.rpg.rules.intrigue.hiding import concealed

    day, out = minute // DAY, []
    here = set(pool)
    unseen = concealed(simulation) is not None  # they don't know anybody hears (stealth-and-intrigue.md, 12)
    for undertaking_id, row in sorted(live(simulation).items()):
        if row.get("end"):
            continue
        pair = _speakers(row, here, minute)
        if pair is None:
            continue
        lead, other = pair
        people = [npc for npc in pair if npc in members(row)]
        if lawless(row) and not unseen and not (all(_careless(simulation, npc) for npc in pair) or _their_own(simulation, place, pair)):
            out.append(Talk(undertaking_id, lead, other, hushed=True,
                            learns=tuple(_who(simulation, undertaking_id, people, "seen", "", day))))
            continue
        fact, value = next_fact(simulation, undertaking_id, row)
        if not fact:
            continue
        found = [*_who(simulation, undertaking_id, people, "overheard", lead, day),
                 learned(undertaking_id, fact, value, "overheard", source=lead, day=day)]
        out.append(Talk(undertaking_id, lead, other, fact=fact, value=value, learns=tuple(found)))
    return out


# -- listening closer -------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Listened:
    changes: list[StateChange]
    lines: list[str]
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()


def _refused(line: str) -> Listened:
    return Listened([], [line], refused=True)


def pair_here(simulation: Mapping[str, Any], speakers: Sequence[str]) -> tuple[str, dict[str, Any]] | None:
    """The live undertaking the two share, both at the hero's place."""
    from app.apps.rpg.rules import ambient_talk, routines

    here = routines.hero_location(simulation)
    pool = set(ambient_talk.people_here(simulation, here, routines.clock(simulation), hearing="room",
                                        addressee="").pool)
    if not set(speakers) <= pool:
        return None
    for undertaking_id, row in sorted(live(simulation).items()):
        if not row.get("end") and _speakers(row, set(speakers), routines.clock(simulation)) is not None:
            return undertaking_id, row
    return None


def listen(simulation: Mapping[str, Any], *, conversation_id: str = "", speakers: Sequence[str] = (),
           turn_key: str = "", revision: int = 0, turn: int = 0) -> Listened:
    """The hero listens closer to two people's talk: a thread's, or the two chatter showed lowering their voices. From
    hiding it is easier, the two may have something else to speak of (``intrigue/overhearing``), and to fail is to
    lose the hiding place (stealth-and-intrigue.md, section 12)."""
    from app.apps.rpg.rules import ambient_talk, routines
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.intrigue import hiding, overhearing
    from app.apps.rpg.rules.undertakings.bent import character_of

    thread = ambient_talk.open_threads(simulation).get(conversation_id) if conversation_id else None
    if conversation_id:
        if thread is None or _s(thread.get("kind")) != "undertaking":
            return _refused("There is nothing there to listen to.")
        why = ambient_talk.joinable(simulation, conversation_id, _s(thread.get("lead_speaker")), listening=True)
        if why:
            return _refused(why)
        speakers = [_s(npc) for npc in _l(thread.get("speakers"))]
    if len(speakers) != 2:
        return _refused("There is nothing there to listen to.")
    found = pair_here(simulation, speakers)
    undertaking_id, row = found or ("", {})
    fact, value = next_fact(simulation, undertaking_id, row) if found else ("", "")
    if not fact:
        kept = None if thread is not None else overhearing.between(simulation, speakers)
        if kept is None:
            return _refused("You have heard all you will of it." if found else
                            "They are not talking of anything you could catch.")
        heard = overhearing.hear(simulation, kept, turn_key=turn_key or f"listen:{kept.lead}", revision=revision)
        talk = ambient_talk.guarded_talk(simulation, kept, heard, revision=revision) if heard.won else []
        return Listened([*talk, *heard.changes], heard.lines, rolls=heard.rolls)
    unseen = hiding.concealed(simulation) is not None
    lead = next((npc for npc in speakers if npc in members(row)), speakers[0])
    level = LISTEN_DIFFICULTY + (CAREFUL_SPEAKER if character_of(simulation, lead).trait("caution") >= 4 else 0) - (
        FROM_HIDING if unseen else 0)
    tried = check(simulation, "notice", lead, turn_key=turn_key or f"listen:{undertaking_id}", difficulty=level,
                  second_chance=True)
    day = routines.clock(simulation) // DAY
    if tried.band in ("strong", "success", "cost"):
        got = [*_who(simulation, undertaking_id, [npc for npc in speakers if npc in members(row)], "listened", lead,
                     day), learned(undertaking_id, fact, value, "listened", source=lead, day=day)]
        return Listened([*tried.changes, *got], [*tried.lines, "You catch a little more of it."], rolls=tried.rolls)
    from app.apps.rpg.rules.undertakings.doubts import raised

    given: list[StateChange] = []
    told, saw = ["They notice you listening, and stop."], list(speakers)
    if unseen:
        given, told, saw = hiding.given_away(simulation, turn_key=turn_key or f"listen:{undertaking_id}", turn=turn)
        given = [change for change in given if not (isinstance(change, DoubtRaised)
                                                   and change.undertaking_id == undertaking_id)]  # its own is below
    if not set(saw) & set(speakers):  # they heard something, or somebody else came upon the hero: the talk goes on
        return Listened([*tried.changes, *given], [*tried.lines, *told], rolls=tried.rolls)
    stop = [ConversationClosed(conversation_id=conversation_id)] if thread is not None else []
    seers = [npc for npc in speakers if npc in members(row) and npc in saw]  # a reason they could have (section 10)
    doubt = raised(row, lead if lead in seers else seers[0], "listened",
                   f"listen:{turn_key or routines.clock(simulation)}", day, seen_by=seers) if seers else []
    return Listened([*tried.changes, *stop, *given, *doubt], [*tried.lines, *told], rolls=tried.rolls)


def cue(simulation: Mapping[str, Any], speakers: Sequence[str]) -> str:
    """Chatter's cue for two near the hero who really have something going between them (section 8): code's words,
    which say nothing of what; "" otherwise."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.intrigue.hiding import concealed
    from app.apps.rpg.rules.intrigue.overhearing import between

    minute = routines.clock(simulation)
    unseen = concealed(simulation) is not None
    for row in live(simulation).values():
        if not row.get("end") and _speakers(row, set(speakers), minute) is not None:
            return CUE_UNSEEN if unseen else CUE
    return CUE_UNSEEN if unseen and between(simulation, speakers) is not None else ""


# -- signs ------------------------------------------------------------------------------------------------------------

def signs(simulation: Mapping[str, Any], undertaking_id: str, step: Mapping[str, Any], minute: int
          ) -> list[StateChange]:
    """What the hero makes of a step they were there for, given those they were there for before."""
    from app.apps.rpg.rules.acquaintance import close

    row = live(simulation).get(undertaking_id) or {}
    who, place, day = _s(step.get("who")), _s(step.get("at")), minute // DAY
    with_ = _s(step.get("with"))
    if with_ and not close(simulation, who, with_):
        return _who(simulation, undertaking_id, [who, with_], "seen", "", day)
    before = [_d(old) for old in _l(row.get("steps")) if _d(old).get("hero_saw") is True
              and _s(_d(old).get("who")) == who and _s(_d(old).get("at")) == place
              and 0 < day - int(_d(old).get("taken") or 0) // DAY <= SIGN_DAYS]
    if not before:
        return []
    out = _who(simulation, undertaking_id, [who], "seen", "", day)
    if not _has(simulation, undertaking_id, "where", place):
        out.append(learned(undertaking_id, "where", place, "seen", day=day))
    return out


def noticed(simulation: Mapping[str, Any], changes: Iterable[StateChange]) -> list[str]:
    """What the turn tells of the signs among ``changes``: whom the hero saw, and nothing of what it is about."""
    seen: dict[str, dict[str, list[str]]] = {}
    for change in changes:
        if isinstance(change, UndertakingLearned) and change.how == "seen":
            seen.setdefault(change.undertaking_id, {}).setdefault(change.fact, []).append(change.value)
    lines = []
    for facts in seen.values():
        who = " and ".join(person_name(simulation, npc) for npc in facts.get("who", ()))
        if len(facts.get("who", ())) > 1:
            lines.append(f"You notice {who} talking something over, low, between themselves.")
        elif who and facts.get("where"):
            lines.append(f"You notice {who} at {_place(simulation, facts['where'][0])} again.")
        elif who:
            lines.append(f"You notice {who}, busy with something of their own.")
    return lines


__all__ = ["CUE", "FACTS", "FROM", "Listened", "Talk", "cue", "facts_of", "known", "known_facts", "lawless", "learned",
           "listen", "members", "next_fact", "noticed", "pair_here", "person_name", "said", "signs", "talk_topics", "when_words", "words"]
