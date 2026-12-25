"""Talk around the hero (docs/rpg/design/ambient-talk.md): two people within the hero's earshot talking among
themselves, planned by code and committed in the turn; the model only phrases the lines afterwards. Pure.

**Earshot** is the place's ``talk``: ``room`` (a building, a camp: everyone there), ``party`` (a town's open ground,
other sites: only the hero's companions among themselves) or ``none`` (an author's choice); the place's kind is read
as ``survival.land_of`` reads it (section 3).

**When**: at the end of a player's turn, the last consequence step: the place within earshot, "Talk around you" not
off, the hero not fighting and the turn not one of banter's occasions (``voice.occasion``), no ambient conversation
here within the hour and fewer than three open here, a seeded roll at the setting's chance, and a topic with two
speakers. A world-tick turn makes nothing (no one is there to hear it).

**Who**: two people at the place at the turn's end, awake, not the hero's addressee, not hidden, held or a foe; the
hero never. **What about**: a closed list of kinds, each from committed state, in an order of preference with a
bounded-starvation rule (a kind passed over three times goes first). Each conversation has a lead speaker who says its
``must_say``; every speaker has their own ``may_say``. **Hearing**: a hook's fact is shared and may note a lead
(``rules/quest/leads.note_lead``); news is heard (``rules/rumours.tell``); the rest teach nothing.

Banter (party.md, 8) moves onto the same channel (Q-439): this step turns the turn's committed banter
(``PartyReacted`` with ``with_id``) into a ``pair`` conversation, outside the hour's cap and the starvation count.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    ConversationClosed, ConversationHeard, ConversationJoined, DialogueExchanged, KnowledgeShared, LeadNoted,
    PartyReacted, StateChange,
)
from .ambient_talk_topics import (
    log_row, move_at, named_in, pair_topic, private_topics as private_topics, READERS,
    reputation_topics as reputation_topics, roll_for, Topic, conversation_id, CONVERSATION_MINUTES, deed_words,
    earshot, guarded_topic, KINDS, LEARN_KINDS, listed, names_of, offerable_ids, OPEN_AT_A_PLACE, OPEN_MINUTES,
    open_threads, people_here, PeopleHere, person_of as person_of, pointer_live, records, SAID_DAYS, section,
    small_statement as small_statement, STARVED_AFTER, TELLABLE, tellable, tellable_memories, tone_of as tone_of,
    worries as worries,
)


# -- the plan ------------------------------------------------------------------------------------------------------


def _common(simulation: Mapping[str, Any], speaker: str, topics: Sequence[str]) -> list[str]:
    """Common knowledge a speaker may use (``plan.common_knowledge``): of the place, and of what the topic names."""
    from app.apps.rpg.rules.dialogue.plan import common_knowledge

    world = _d(_sections.world_model_of(simulation))
    found = []
    for row in common_knowledge(world, tuple(dict.fromkeys(topic for topic in topics if topic)), speaker,
                                simulation=simulation):
        what = next((_s(row.get(name)) for name in ("place", "group", "person", "thing") if _s(row.get(name))), "")
        if what and _s(row.get("is")):
            found.append(f"{what}: {_s(row.get('is'))}")
    return found


def _lead_and_other(simulation: Mapping[str, Any], here: PeopleHere, topic: Topic) -> tuple[str, str] | None:
    """The lead speaker and the other (section 3): the holder leads; a local tells news; small talk is led by a
    local before a companion; the other is a local before a companion, by a seeded pick."""
    if topic.kind in {"guarded", "undertaking", "private"}:
        return topic.pair
    if topic.kind == "pair":
        first, second = topic.pair
        split = _s(topic.row.get("split"))
        moves = {npc: move_at(simulation, npc, split) for npc in (first, second)} if split else {}
        if moves and any(moves.values()):
            lead = sorted((first, second), key=lambda npc: (-abs(moves[npc]), npc))[0]
        else:
            lead = min(first, second)
        return lead, second if lead == first else first
    if topic.kind in {"news", "small_talk"}:
        among = here.locals or ([] if topic.kind == "news" else here.companions)
        if not among:
            return None
        lead = sorted(among)[roll_for(simulation, here.minute, f"talk:{here.place}:lead", here.place).randrange(len(among))]
    else:
        lead = topic.holder
    if not lead:
        return None
    others = [npc for npc in here.locals if npc != lead] or [npc for npc in here.companions if npc != lead]
    if not others:
        return None
    other = sorted(others)[roll_for(simulation, here.minute, f"talk:{here.place}:second", here.place).randrange(len(others))]
    return lead, other


def _lists(simulation: Mapping[str, Any], topic: Topic, lead: str, other: str) -> dict[str, list[str]]:
    """Each speaker's ``may_say`` (section 3): grounded in what they hold, besides the place's common knowledge."""
    world = _d(_sections.world_model_of(simulation))
    named: list[str] = []
    if topic.kind == "hook":
        fact = next((_d(fact) for entry in _l(world.get("knowledge")) if _s(_d(entry).get("npc_id")) == lead
                     for fact in _l(_d(entry).get("facts")) if _s(_d(fact).get("fact_id")) == topic.about), {})
        named = [_s(value) for value in [*_l(fact.get("topics")), *_l(fact.get("concerns"))]]
    elif topic.kind == "worry":
        named = sorted(topic.subjects)
    place = topic.row.get("place") or ""
    lists: dict[str, list[str]] = {}
    for speaker in (lead, other):
        own = _common(simulation, speaker, [_s(place), *named])
        if topic.kind == "pair":
            side = _side(simulation, speaker, _s(topic.row.get("split")))
            own = [*own, *([side] if side else [])]
        elif topic.kind == "the_hero" and topic.row.get("reputation") and speaker != lead:
            from app.apps.rpg.rules.word.reputation import person_settlement

            if person_settlement(simulation, speaker) == _s(topic.row.get("settlement")):
                own = [*own, _s(topic.row.get("standing"))]  # they have heard the same talk
        elif topic.kind == "the_hero" and speaker != lead:
            same = next((row for row in tellable_memories(simulation, speaker)
                         if _s(row.get("event")) == _s(topic.row.get("event"))
                         and int(row.get("day") or 0) == int(topic.row.get("day") or 0)), None)
            if same is not None:
                own = [*own, deed_words(same)]
        elif topic.kind == "small_talk":
            own = [*own, topic.must_say]
        lists[speaker] = list(dict.fromkeys(own))
    return lists


def _side(simulation: Mapping[str, Any], npc_id: str, deed: str) -> str:
    """A companion's own side of the deed that split the pair: by the sign of their kept bond move at it."""
    move = move_at(simulation, npc_id, deed) if deed else 0
    if not move:
        return ""
    return f"they {'approved of' if move > 0 else 'objected to'} the {deed.replace('_', ' ')}"


def _gist(topic: Topic, names: Mapping[str, str], lead: str, other: str) -> str:
    """The one sentence code writes from the plan (section 3), stating the ``must_say``, attributed to the lead."""
    first, second = names.get(lead, lead), names.get(other, other)
    if topic.kind == "guarded":
        return (f"{first} and {second} speak of what they keep between them: {topic.must_say}" if topic.must_say else
                f"{first} and {second} lower their voices, too low for you to hear.")
    if topic.kind in {"hook", "news"}:
        return f"{first} tells {second}: {topic.must_say}"
    if topic.kind == "quest":
        return f"{first} talks of {topic.must_say}"
    if topic.kind == "worry":
        return f"{first} worries aloud: {topic.must_say}"
    if topic.kind == "undertaking" and topic.row.get("hushed"):
        return f"{first} and {second} lower their voices when you look over."
    if topic.kind == "undertaking":
        return f"{first} and {second} talk quietly of something they have in hand: {topic.must_say}."
    if topic.kind == "private":
        return f"{first} tells {second}, keeping it between them: {topic.gist}."
    if topic.kind == "the_hero" and topic.row.get("reputation"):
        return f"{first} tells {second} what people say of the hero: {topic.must_say}"
    if topic.kind == "the_hero":
        return f"{first} tells of the day {topic.must_say.rsplit(', ', 1)[0]}."
    if topic.kind == "pair":
        split = _s(topic.row.get("split"))
        if split:
            return f"{first} and {second} argue over the {split.replace('_', ' ')}."
        return f"{first} and {second} talk among themselves: {topic.must_say}."
    return f"{first} and {second} talk about {topic.gist}: {topic.must_say}."


def _plan(simulation: Mapping[str, Any], topic: Topic, lead: str, other: str, *, lead_id: str = "") -> dict[str, Any]:
    names = names_of(simulation)
    learns = topic.learns if topic.kind in LEARN_KINDS else []
    return {
        "speakers": [lead, other], "lead_speaker": lead, "names": {npc: names.get(npc, npc) for npc in (lead, other)},
        "kind": topic.kind, "about": topic.about,
        "must_say": {"speaker": lead, "text": topic.must_say, "purpose": "learn" if topic.kind in LEARN_KINDS else "topic"},
        "may_say": _lists(simulation, topic, lead, other), "learns": learns,
        "gist": _gist(topic, names, lead, other), "pointer": topic.pointer, "lead": lead_id,
        "gave": bool(learns or topic.pointer or lead_id or (topic.kind in {"undertaking", "private"} and topic.must_say)),
        **({"hushed": True} if topic.row.get("hushed") else {}),
    }


# -- the step ------------------------------------------------------------------------------------------------------


def _closings(simulation: Mapping[str, Any], here: str, minute: int) -> list[StateChange]:
    """Threads closed by the turn: the hero left their place, or they began three hours ago."""
    found: list[StateChange] = []
    for key, row in sorted(open_threads(simulation).items(), key=lambda item: (int(item[1].get("minute") or 0), item[0])):
        if _s(row.get("place")) != here:
            found.append(ConversationClosed(conversation_id=key, reason="left"))
        elif int(row.get("minute") or 0) + OPEN_MINUTES <= minute:
            found.append(ConversationClosed(conversation_id=key, reason="lapsed"))
    return found


def _still_open(simulation: Mapping[str, Any], here: str, closed: Sequence[StateChange]) -> list[tuple[str, int]]:
    gone = {change.conversation_id for change in closed if isinstance(change, ConversationClosed)}
    return sorted(((key, int(row.get("minute") or 0)) for key, row in open_threads(simulation).items()
                   if _s(row.get("place")) == here and key not in gone), key=lambda item: (item[1], item[0]))


def _banter(simulation: Mapping[str, Any], changes: Sequence[StateChange], here: str, minute: int, *,
            revision: int, closed: Sequence[StateChange]) -> list[StateChange]:
    """The turn's committed banter as a ``pair`` thread (Q-439), under "Companion talk" alone, at any place: it
    pushes the earliest of three open threads out, and counts neither toward the hour nor the starvation rule."""
    talk = next((change for change in changes if isinstance(change, PartyReacted) and change.npc_id and change.with_id
                 and not change.scene), None)
    if talk is None:
        return []
    topic = pair_topic(simulation, talk.npc_id, talk.with_id)
    here_now = PeopleHere(place=here, minute=minute, pool=[talk.npc_id, talk.with_id], present=set(),
                     locals=[], companions=[talk.npc_id, talk.with_id])
    speakers = _lead_and_other(simulation, here_now, topic)
    if speakers is None:
        return []
    made: list[StateChange] = []
    still = _still_open(simulation, here, closed)
    if len(still) >= OPEN_AT_A_PLACE:
        made.append(ConversationClosed(conversation_id=still[0][0], reason="pushed"))
    topic.row = {**topic.row, "place": here}
    made.append(ConversationHeard(conversation_id=conversation_id(revision, here), place_id=here, minute=minute,
                                  plan=_plan(simulation, topic, *speakers), topic_key=topic.key, banter=True))
    return made


def _chance(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.settings import amount

    return amount(simulation, "ambient_talk")


def _ordered_kinds(available: Sequence[str], passed: Mapping[str, Any]) -> list[str]:
    """The kinds in the order they are tried (Q-435): those passed over ``STARVED_AFTER`` times first, the earliest in
    the order among them; then the order."""
    starved = [kind for kind in KINDS if kind in available and int(passed.get(kind) or 0) >= STARVED_AFTER]
    return [*starved, *(kind for kind in KINDS if kind in available and kind not in starved)]


def _hearing(simulation: Mapping[str, Any], topic: Topic, lead: str, *, revision: int) -> tuple[list[StateChange], str]:
    """What the conversation gives the hero, heard in the turn (section 4), and the lead noted, if any."""
    from app.apps.rpg.rules.quest.leads import note_lead
    from app.apps.rpg.rules.rumours import tell

    if topic.kind == "hook":
        shared = KnowledgeShared(npc_id=lead, fact_id=topic.about)
        noted = note_lead(simulation, lead, [shared], pledge=False, topics=(), revision=revision)
        lead_id = next((change.lead_id for change in noted if isinstance(change, LeadNoted)), "")
        return [shared, *noted], lead_id
    if topic.kind == "news":
        from app.apps.rpg.foundation.state import word_book as S

        word = _d(S.words(simulation).get(_s(topic.row.get("word_id"))))
        if not word:
            return [], ""
        changes, _ = tell(simulation, [{**word, "settlement": _s(topic.row.get("settlement"))}], source="overheard")
        return changes, ""
    if topic.kind == "undertaking":
        return list(topic.row.get("changes") or ()), ""
    if topic.kind == "private":
        from app.apps.rpg.foundation.state import social_book as SB
        from app.apps.rpg.rules.intrigue.hiding import concealed
        from app.apps.rpg.rules.social import telling

        item, day, key = _d(topic.row.get("item")), int(topic.row.get("day") or 0), f"talk:{revision}:{topic.key}"
        listener = next((one for one in topic.pair if one != lead), "")
        # The one told comes to know it too, where they have room for it (Q-737); the hero, overhearing
        told = telling.heard(simulation, lead, listener, item, day, f"{key}:told") if listener else []
        return [*told, *telling.heard(simulation, lead, SB.HERO, item, day, key, overheard=True,
                                      in_full=concealed(simulation) is not None)], ""
    return [], ""


def conversations(simulation: Mapping[str, Any], changes: Sequence[StateChange], *, revision: int,
                  player: bool = True) -> tuple[list[StateChange], list[str]]:
    """The conversation step, last of a turn's consequences (section 8): threads closed, the turn's banter made a
    thread, or an ambient conversation within the hero's earshot, with what it gives the hero. Nothing in a
    world-tick turn. ``simulation`` is as the turn leaves it; it says nothing to the scene."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.consequences import names_a_secret_here
    from app.apps.rpg.rules.party.voice import occasion

    if not player:
        return [], []
    here = routines.hero_location(simulation)
    minute = routines.clock(simulation)
    if not here:
        return [], []
    closed = _closings(simulation, here, minute)
    banter = _banter(simulation, changes, here, minute, revision=revision, closed=closed)
    if banter:
        return [*closed, *banter], []
    if any(isinstance(change, ConversationHeard) for change in changes):
        return closed, []  # the one the hero listened to this turn (stealth-and-intrigue.md, 12)
    hearing = earshot(simulation, here)
    if (hearing == "none" or occasion(changes) or _d(_sections.combat_state_of(simulation)).get("active") is True
            or _chance(simulation) <= 0):
        return closed, []
    talk = section(simulation)
    last = _d(talk.get("last")).get(here)
    if isinstance(last, int) and minute - last < CONVERSATION_MINUTES:
        return closed, []
    if len(_still_open(simulation, here, closed)) >= OPEN_AT_A_PLACE:
        return closed, []
    if roll_for(simulation, minute, f"talk:{here}", here).randrange(100) >= _chance(simulation):
        return closed, []
    if any(isinstance(change, ConversationJoined) for change in changes):
        return closed, []  # the hero is in a conversation this turn: no other begins around them
    addressee = next((change.npc_id for change in reversed(changes) if isinstance(change, DialogueExchanged)), "")
    people = people_here(simulation, here, minute, hearing=hearing, addressee=addressee)
    # Plans are overheard wherever chatter is, out of doors too (undertakings.md, section 8): the room's people.
    room = people if hearing == "room" else people_here(simulation, here, minute, hearing="room", addressee=addressee)
    if len(people.pool) < 2 and len(room.pool) < 2:
        return closed, []
    # A child speaks only in small talk, and no topic is about one (Q-434): the other kinds read the grown alone.
    young = K.minors(simulation)
    grown = replace(people, pool=[npc for npc in people.pool if npc not in young],
                    locals=[npc for npc in people.locals if npc not in young],
                    companions=[npc for npc in people.companions if npc not in young])
    world = _d(_sections.world_model_of(simulation))
    said = _d(_d(talk.get("said")).get(here))
    fresh_since = minute - SAID_DAYS * 24 * 60
    # No topic whose MUST_SAY names a secret here, whatever reader found it: it would be the gist, shown as it is.
    readers = {"small_talk": people, "undertaking": room, "guarded": room}
    topics = {kind: [topic for topic in READERS[kind](simulation, readers.get(kind, grown))
                     if not names_a_secret_here(simulation, topic.must_say)] for kind in KINDS}
    for kind in KINDS:
        for topic in topics[kind]:  # whoever its words name is talked of, whatever ids its reader gave
            topic.subjects = topic.subjects | named_in(world, topic.must_say)
    topics = {kind: [topic for topic in rows if kind == "small_talk" or not topic.subjects & young]
              for kind, rows in topics.items()}
    available = [kind for kind in KINDS if topics[kind]]
    passed = _d(_d(talk.get("passed")).get(here))

    def stale(topic: Topic) -> bool:
        return isinstance(said.get(topic.key), int) and said[topic.key] > fresh_since

    # A topic not spoken of here this week first, of any kind; one that was only when nothing fresh is (Q-435).
    for again in (False, True):
        for kind, topic in ((kind, topic) for kind in _ordered_kinds(available, passed) for topic in topics[kind]
                            if stale(topic) == again):
            speakers = _lead_and_other(simulation, readers.get(kind, grown), topic)
            if speakers is None:
                continue
            lead, other = speakers
            # No one talked about in their hearing without a say (the hero, for ``the_hero``, the one exception). News
            # is told in the third person, so it is told neither to the one it is about nor by them.
            if topic.subjects & (people.present - (set() if kind == "news" else {lead, other})):
                continue
            said_now: list[str] = []
            if kind == "guarded":  # the roll first: only a talk that was won holds what is said in it
                from app.apps.rpg.rules.intrigue.overhearing import hear

                fact = topic.row["fact"]
                got = hear(simulation, fact, turn_key=f"talk:{revision}:{topic.key}", revision=revision)
                topic = guarded_topic(fact, won=got.won)
                heard, lead_id, said_now = got.changes, got.lead_id, got.lines
            else:
                heard, lead_id = _hearing(simulation, topic, lead, revision=revision)
            topic.row = {**topic.row, "place": here}
            counts = {name: (0 if name == kind else int(passed.get(name) or 0) + (1 if name in available else 0))
                      for name in KINDS if name == kind or name in available or name in passed}
            made = ConversationHeard(conversation_id=conversation_id(revision, here), place_id=here, minute=minute,
                                     plan=_plan(simulation, topic, lead, other, lead_id=lead_id), topic_key=topic.key,
                                     passed=counts)
            return [*closed, made, *heard], said_now
    return closed, []


# -- joining in (section 6) -----------------------------------------------------------------------------------------


def guarded_talk(simulation: Mapping[str, Any], fact: Any, heard: Any, *, revision: int) -> list[StateChange]:
    """The conversation the hero listened to from hiding: a thread like any other (``finding.listen``)."""
    from app.apps.rpg.rules import routines

    here, minute = routines.hero_location(simulation), routines.clock(simulation)
    topic = guarded_topic(fact, won=heard.won)
    topic.row["place"] = here
    made = _closings(simulation, here, minute)
    still = _still_open(simulation, here, made)
    if len(still) >= OPEN_AT_A_PLACE:
        made.append(ConversationClosed(conversation_id=still[0][0], reason="pushed"))
    return [*made, ConversationHeard(
        conversation_id=conversation_id(revision, here), place_id=here, minute=minute, topic_key=topic.key,
        plan=_plan(simulation, topic, *topic.pair, lead_id=heard.lead_id),
        passed=dict(_d(_d(section(simulation).get("passed")).get(here))))]


def joinable(simulation: Mapping[str, Any], conversation_id: str, addressee: str, *, listening: bool = False) -> str:
    """Why the hero can't join the conversation now, with ``addressee`` one of its speakers; "" when they can. It is
    checked when the turn runs, not when the button was shown: the thread still open, the hero still at its place,
    both speakers still there, awake and eligible, and no fight on."""
    from app.apps.rpg.rules import routines

    row = open_threads(simulation).get(conversation_id)
    if row is None or _lapsed(simulation, row):
        return "That conversation is over."
    place = _s(row.get("place"))
    if place != routines.hero_location(simulation):
        return "You are no longer where they were talking."
    speakers = [_s(npc) for npc in _l(row.get("speakers"))]
    if addressee not in speakers:
        return "They are not part of that conversation."
    if (row.get("hushed") is True or _s(row.get("kind")) == "guarded") and not listening:  # to listen closer to it is another thing (undertakings.md, 8)
        return "They fall quiet as you come near."
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return "Not in the middle of a fight."
    pool = people_here(simulation, place, routines.clock(simulation), hearing="room", addressee="").pool
    if any(npc not in pool for npc in speakers):
        return "One of them is no longer there to talk to."
    return ""


def _lapsed(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """A thread past its three hours, closed or not yet (time passed in world ticks closes nothing)."""
    from app.apps.rpg.rules.routines import clock

    return int(row.get("minute") or 0) + OPEN_MINUTES <= clock(simulation)


def _own_side(row: Mapping[str, Any], npc_id: str) -> list[str]:
    """What ``npc_id`` may say in their own right in the conversation (section 3): their list, and for the lead, the
    topic's ``must_say``."""
    must = _d(row.get("must_say"))
    own = [_s(text) for text in _l(_d(row.get("may_say")).get(npc_id)) if _s(text)]
    return [_s(must.get("text")), *own] if _s(must.get("speaker")) == npc_id and _s(must.get("text")) else own


def _heard_here(row: Mapping[str, Any], npc_id: str, names: Mapping[str, str],
                lines: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    """What was said in the thread that isn't ``npc_id``'s own, each given as its speaker's (section 6): the lead's
    ``must_say`` from the committed plan, and the stored lines, if any, as context for how the talk went. Never
    knowledge: hearing a fact never makes it theirs to tell."""
    must = _d(row.get("must_say"))
    lead = _s(must.get("speaker"))
    found = ([{"said_by": names.get(lead, lead), "text": _s(must.get("text"))}]
             if lead and lead != npc_id and _s(must.get("text")) else [])
    for line in lines:
        speaker = _s(line.get("speaker"))
        if speaker and speaker != npc_id and _s(line.get("text")):
            found.append({"said_by": names.get(speaker, speaker), "text": _s(line.get("text"))})
    return found


def _where(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    place = _s(row.get("place"))
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place)).get("name")) or place


def joining(simulation: Mapping[str, Any], conversation_id: str, addressee: str, *,
            lines: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """What the addressee's line writer is told of the conversation the hero joins (section 6), in two parts kept
    apart: ``their_own`` (what they may say in their own right) and ``heard_here`` (the other's, as theirs); and, for
    the other speaker's one added line, the same two parts for them. Empty when it can't be joined."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.dialogue.scene import part_of_day

    row = open_threads(simulation).get(conversation_id)
    if row is None:
        return {}
    names = names_of(simulation)
    other = next((_s(npc) for npc in _l(row.get("speakers")) if _s(npc) != addressee), "")
    return {
        "conversation_id": conversation_id, "about": _s(row.get("about")), "kind": _s(row.get("kind")),
        "with": names.get(other, other), "talking_of": _s(row.get("gist")),
        "their_own": _own_side(row, addressee), "heard_here": _heard_here(row, addressee, names, lines),
        "also": ({"speaker_id": other, "speaker": names.get(other, other), "their_own": _own_side(row, other),
                  "heard_here": _heard_here(row, other, names, lines), "where": _where(simulation, row),
                  "when": part_of_day(routines.clock(simulation))} if other else {}),
    }


# -- what the rail and the journal show (sections 4 and 5): read, never stored ----------------------------------------


def marks(simulation: Mapping[str, Any], record: Mapping[str, Any]) -> dict[str, Any]:
    """A conversation's marks as they stand now, re-read from their owners (section 4): ``work`` while its pointer's
    quest is still offerable by its owner and not yet offered; ``lead`` and its status (pending, made a story,
    lapsed) when a lead was noted."""
    from app.apps.rpg.rules.quest.story import leads

    pointer, lead_id = _s(record.get("pointer")), _s(record.get("lead"))
    owner = _s(log_row(simulation, pointer).get("giver_id")) or _s(record.get("lead_speaker"))
    work = bool(pointer) and any(pointer_live(simulation, npc, pointer)
                                 for npc in dict.fromkeys([owner, *map(_s, _l(record.get("speakers")))]) if npc)
    lead = _s(_d(leads(simulation).get(lead_id)).get("status")) if lead_id else ""
    return {"work": work, "lead": lead}


def view(simulation: Mapping[str, Any], record: Mapping[str, Any]) -> dict[str, Any]:
    """A conversation as the rail and the journal show it: who, where, when, the gist and its marks; never its lists
    (what each speaker may say), which only the writer and joining read."""
    names = names_of(simulation)
    world = _d(_sections.world_model_of(simulation))
    place = _s(record.get("place"))
    speakers = [_s(npc) for npc in _l(record.get("speakers"))]
    return {"id": _s(record.get("id")), "place": place,
            "place_name": _s(_d(_d(world.get("locations")).get(place)).get("name")) or place,
            "minute": int(record.get("minute") or 0), "kind": _s(record.get("kind")),
            "speakers": [{"id": npc, "name": names.get(npc, npc)} for npc in speakers],
            "lead_speaker": _s(record.get("lead_speaker")), "gist": _s(record.get("gist")),
            "learns": bool(_l(record.get("learns"))), **marks(simulation, record),
            **({"listen": True} if _s(record.get("kind")) == "undertaking" else {}),  # undertakings.md, 8
            **({"hushed": True} if record.get("hushed") is True else {})}


def threads_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The open threads at the hero's place, earliest first (section 5)."""
    from app.apps.rpg.foundation.state.reducer import talk_record
    from app.apps.rpg.rules.routines import hero_location

    here = hero_location(simulation)
    rows = sorted(((key, row) for key, row in open_threads(simulation).items()
                   if _s(row.get("place")) == here and not _lapsed(simulation, row)),
                  key=lambda item: (int(item[1].get("minute") or 0), item[0]))
    return [view(simulation, talk_record(key, row)) for key, row in rows]


def overheard(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The journal's *Overheard*: the conversations that gave the hero something, then the last that gave nothing,
    newest first (section 4)."""
    talk = section(simulation)
    gave = [view(simulation, _d(row)) for row in reversed(_l(talk.get("heard"))) if _d(row)]
    other = [view(simulation, _d(row)) for row in reversed(_l(talk.get("recent"))) if _d(row)]
    return [*({**row, "gave": True} for row in gave), *({**row, "gave": False} for row in other)]


def shown(simulation: Mapping[str, Any]) -> bool:
    """Whether the strip shows: while either "Talk around you" or "Companion talk" is on (section 7)."""
    from app.apps.rpg.rules.settings import settings

    chosen = settings(simulation)
    return chosen.get("ambient_talk", "off") != "off" or chosen.get("banter", "off") != "off"


__all__ = ["CONVERSATION_MINUTES", "KINDS", "LEARN_KINDS", "OPEN_AT_A_PLACE", "OPEN_MINUTES", "STARVED_AFTER",
           "TELLABLE", "conversation_id", "conversations", "earshot", "listed", "offerable_ids", "open_threads",
           "joinable", "joining", "marks", "overheard", "pointer_live", "records", "section", "shown", "tellable", "threads_here", "view"]
