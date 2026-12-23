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

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    ConversationClosed,
    ConversationHeard,
    ConversationJoined,
    DialogueExchanged,
    KnowledgeShared,
    LeadNoted,
    PartyReacted,
    QUEST_ENDED,
    StateChange,
)

KINDS = ("guarded", "undertaking", "hook", "news", "quest", "worry", "the_hero", "pair", "private", "small_talk")  # Q-435
LEARN_KINDS = frozenset({"guarded", "hook", "news"})  # the kinds whose ``must_say`` the hero learns
TELLABLE = ("won_a_fight", "quest_done", "gift")  # witnessed memories a person tells in company (section 3)
EARSHOTS = ("room", "party", "none")
CONVERSATION_MINUTES = 60  # no ambient conversation begins at a place within the hour of the last
OPEN_AT_A_PLACE = 3  # open threads at one place, at most
STARVED_AFTER = 3  # a kind passed over this often (with a topic each time) goes first
SAID_DAYS = 7  # a topic spoken of at a place within this many days comes after a fresh one
OPEN_MINUTES = 3 * 60  # a thread lapses this long after it began
_SITE_ROOMS = frozenset({"camp"})  # a site whose kind is one earshot
_BUILDINGS = frozenset({"building", "interior", "venue", "room"})  # read as buildings, as ``survival`` reads them
_SMALL_SUBJECTS = ("weather", "season", "trade", "day")


# -- reading the campaign ------------------------------------------------------------------------------------------


def section(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.ambient_talk_of(simulation))


def open_threads(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The open conversations, by id."""
    return {key: _d(row) for key, row in _d(section(simulation).get("open")).items() if _d(row)}


def records(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every conversation the document still lists: the open ones (as records) and those in ``heard`` and
    ``recent``; a conversation is displayable only while it is here (section 8, the valid timeline)."""
    from app.apps.rpg.foundation.state.reducer import talk_record

    talk = section(simulation)
    return [*(talk_record(key, row) for key, row in open_threads(simulation).items()),
            *(_d(row) for row in _l(talk.get("heard")) if _d(row)),
            *(_d(row) for row in _l(talk.get("recent")) if _d(row))]


def listed(simulation: Mapping[str, Any], conversation_id: str) -> bool:
    """Whether the document lists the conversation (open, heard or recent)."""
    return conversation_id in open_threads(simulation) or any(
        _s(row.get("id")) == conversation_id for row in (_d(item) for name in ("heard", "recent")
                                                         for item in _l(section(simulation).get(name))))


def earshot(simulation: Mapping[str, Any], place_id: str) -> str:
    """A place's earshot (section 3): its author's ``talk``, else by its kind. A venue of a city's district (a club, a
    clinic) is a building with no town to stand in, which the atlas keeps as a site with a settlement: the district
    (``population_unit.unit_at``). Only venues are such sites."""
    from app.apps.rpg.rules.survival import land_of

    place = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place_id))
    authored = _s(place.get("talk"))
    if authored in EARSHOTS:
        return authored
    land = land_of(place)
    kind = _s(land.get("kind"))
    if kind in _BUILDINGS or (kind == "site" and (_s(land.get("site")) in _SITE_ROOMS or _s(land.get("settlement")))):
        return "room"
    return "party"


def names_of(simulation: Mapping[str, Any]) -> dict[str, str]:
    world = _d(_sections.world_model_of(simulation))
    people = {**_d(_sections.npc_index_of(simulation)), **_d(world.get("npcs"))}
    return {npc_id: _s(_d(row).get("name")) for npc_id, row in people.items() if _s(_d(row).get("name"))}


def person_of(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    world = _d(_sections.world_model_of(simulation))
    return {**_d(_d(_sections.npc_index_of(simulation)).get(npc_id)), **_d(_d(world.get("npcs")).get(npc_id))}


def _foe(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Someone attacked by whoever they take the hero for now: they do not chat in the hero's hearing (section 3)."""
    from app.apps.rpg.rules.people_memory import memories_met

    return any(_s(_d(row).get("event")) == "attacked" for row in memories_met(simulation, npc_id))


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _seed(simulation: Mapping[str, Any]) -> int:
    return int(_sections.rng_seed_of(simulation) or 0) % 2**64


def _roll(simulation: Mapping[str, Any], minute: int, purpose: str, place: str):
    return rng_for(_seed(simulation), max(0, int(minute)), purpose, stable_sub_index(place))


@dataclass
class PeopleHere:
    """Who can be overheard at the hero's place at the turn's end."""

    place: str
    minute: int
    pool: list[str]  # the eligible speakers, by id
    present: set[str]  # everyone at the place (eligible or not), the hero's companions included
    locals: list[str]  # the eligible who are not companions
    companions: list[str]  # the eligible companions


def people_here(simulation: Mapping[str, Any], place: str, minute: int, *, hearing: str, addressee: str) -> PeopleHere:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.notice import asleep
    from app.apps.rpg.rules.hero_knowledge import world_entries

    from app.apps.rpg.foundation.state import law_book as _law
    from app.apps.rpg.rules.intrigue.hiding import concealed

    unseen = concealed(simulation) is not None  # they don't know the hero hears
    world = _d(_sections.world_model_of(simulation))
    found = routines.whereabouts(simulation, minute, hero_at=place)
    party = routines.with_hero(simulation)
    escorted = _s(_d(_d(_sections.law_of(simulation)).get(_law.ESCORT)).get("npc_id"))  # taken in: held, if walking
    present = {npc_id for npc_id, where in found.items() if where.location_id == place} | set(party)
    names = names_of(simulation)
    entries = world_entries(simulation)
    candidates = sorted(party) if hearing == "party" else sorted(present)
    pool = []
    for npc_id in candidates:
        entry = _d(entries.get(npc_id))
        where = found.get(npc_id)
        if (npc_id == addressee or npc_id == escorted or not names.get(npc_id) or entry.get("hidden") is True or entry.get("secret") is True
                or person_of(simulation, npc_id).get("dead") is True or (where is not None and where.activity == "held")
                or asleep(world, npc_id, minute) or (not unseen and _foe(simulation, npc_id))
                or K.stage_of(simulation, npc_id) == "infant"):  # a babe in arms makes no talk
            continue
        pool.append(npc_id)
    members = set(routines.companions(simulation))
    return PeopleHere(place=place, minute=minute, pool=pool, present=present,
                 locals=[npc for npc in pool if npc not in members], companions=[npc for npc in pool if npc in members])


# -- topics --------------------------------------------------------------------------------------------------------


@dataclass
class _Topic:
    kind: str
    key: str  # what it is about, for the place's week (``said``)
    about: str  # its stable reference (section 8)
    holder: str = ""  # who owns it, when one person does
    must_say: str = ""
    gist: str = ""  # the gist's words after the lead's name: "tells X that ..."
    subjects: frozenset[str] = frozenset()  # people it is about (none present but its speakers)
    pointer: str = ""
    learns: list[dict[str, Any]] = field(default_factory=list)
    row: dict[str, Any] = field(default_factory=dict)  # what the hearing reads (a rumour's row)
    pair: tuple[str, str] = ()


def _known_facts(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    return {_s(fact) for fact in _l(_d(_d(_sections.dialogue_of(simulation)).get("known_facts")).get(npc_id))}


def _people_named(world: Mapping[str, Any], values: Sequence[Any]) -> frozenset[str]:
    people = _d(world.get("npcs"))
    return frozenset(_s(value) for value in values if _s(value) in people)


def _hooks(simulation: Mapping[str, Any], here: PeopleHere) -> list[_Topic]:
    from app.apps.rpg.rules.consequences import names_a_secret_here

    world = _d(_sections.world_model_of(simulation))
    found = []
    for npc_id in here.pool:
        known = _known_facts(simulation, npc_id)
        for entry in _l(world.get("knowledge")):
            if _s(_d(entry).get("npc_id")) != npc_id:
                continue
            for fact in map(_d, _l(_d(entry).get("facts"))):
                fact_id, text = _s(fact.get("fact_id")), _s(fact.get("text"))
                if (fact.get("hook") is not True or not fact_id or not text or fact_id in known
                        or (_s(fact.get("shares")) or "freely") != "freely" or _int(fact.get("trust_needed"))
                        or names_a_secret_here(simulation, text)):
                    continue
                found.append(_Topic(kind="hook", key=f"fact:{fact_id}", about=fact_id, holder=npc_id, must_say=text,
                                    subjects=_people_named(world, [*_l(fact.get("topics")), *_l(fact.get("concerns"))]),
                                    learns=[{"kind": "fact", "id": fact_id, "npc_id": npc_id, "text": text}]))
    return sorted(found, key=lambda topic: topic.about)


def _news(simulation: Mapping[str, Any], here: PeopleHere) -> list[_Topic]:
    from app.apps.rpg.rules.rumours import news_here
    from app.apps.rpg.rules.word import records as R

    if not here.locals:
        return []  # word has a settlement, not a teller: a local of the place tells it
    day = R.day_of(simulation)
    topics = []
    for row in news_here(simulation, here.place):  # the word reached here, told better than the hero has heard it
        word_id = _s(row.get("id"))
        _, said = R.hear(simulation, row, settlement=_s(row.get("settlement")), day=day, how="overheard")
        if word_id and said:  # must_say is the place's telling (news-and-reputation.md, 6), never the truth
            # the topic keeps the word's id and settlement only: the conversation sets its own place on its row, and
            # the word itself (where it happened) is read back by id when it is heard (_hearing)
            # no one talked about in their hearing without a say (section 3): the word's people are its subjects
            named = _people_named(_d(_sections.world_model_of(simulation)),
                                  [_s(row.get("actor")), *_l(row.get("subjects"))])
            topics.append(_Topic(kind="news", key=f"word:{word_id}", about=word_id, must_say=said, subjects=named,
                                 row={"word_id": word_id, "settlement": _s(row.get("settlement"))},
                                 learns=[{"kind": "word", "id": word_id, "text": said}]))
    return topics


def _log_row(simulation: Mapping[str, Any], quest_id: str) -> dict[str, Any]:
    return next((_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
                 if _s(_d(row).get("quest_id") or _d(row).get("id")) == quest_id), {})


def offerable_ids(simulation: Mapping[str, Any], npc_id: str) -> list[str]:
    """The quests ``npc_id`` would offer the hero if asked and has not offered yet (section 4): ``plan.offerable`` less
    those whose log row names who offered them (offering leaves ``status`` alone)."""
    from app.apps.rpg.rules.dialogue.plan import offerable

    world = _d(_sections.world_model_of(simulation))
    found = []
    for quest in offerable(simulation, world, person_of(simulation, npc_id), npc_id):
        quest_id = _s(quest.get("quest_id") or quest.get("id"))
        if quest_id and not _s(_log_row(simulation, quest_id).get("offered_by")):
            found.append(quest_id)
    return found


def pointer_live(simulation: Mapping[str, Any], npc_id: str, quest_id: str) -> bool:
    """Whether a conversation's pointer still points at work (section 4): re-read whenever it is shown or joined."""
    return bool(quest_id) and quest_id in offerable_ids(simulation, npc_id)


def _quests(simulation: Mapping[str, Any], here: PeopleHere) -> list[_Topic]:
    from app.apps.rpg.rules.dialogue.plan import names_an_amount, offerable
    from app.apps.rpg.rules.economy import currency

    world = _d(_sections.world_model_of(simulation))
    coins = currency.units(world)
    found: dict[str, _Topic] = {}
    for npc_id in here.pool:
        live = set(offerable_ids(simulation, npc_id))
        for quest in offerable(simulation, world, person_of(simulation, npc_id), npc_id):
            quest_id = _s(quest.get("quest_id") or quest.get("id"))
            giver = _s(quest.get("giver_id") or quest.get("offered_by"))
            title, objective = _s(quest.get("title")), _s(quest.get("objective"))
            if (quest_id not in live or quest_id in found or (giver and giver != npc_id) or not title
                    or _s(quest.get("tier")) == "finale" or names_an_amount(f"{title} {objective}", coins)):
                continue
            said = f"{title}: {objective}" if objective else title
            found[quest_id] = _Topic(kind="quest", key=f"quest:{quest_id}", about=quest_id, holder=npc_id,
                                     must_say=said, pointer=quest_id)
    return sorted(found.values(), key=lambda topic: topic.about)


def _worry_pointer(simulation: Mapping[str, Any], npc_id: str, goal_id: str) -> str:
    """A quest recorded as answering the goal (section 3): its log row's ``lead_topic`` is the goal's topic key, not
    ended, not offered yet, offerable by the worried one. Never by likeness of text."""
    live = offerable_ids(simulation, npc_id)
    for row in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        quest_id = _s(row.get("quest_id") or row.get("id"))
        if (_s(row.get("lead_topic")) == f"goal:{goal_id}" and _s(row.get("status")) not in QUEST_ENDED
                and quest_id in live):
            return quest_id
    return ""


def worries(simulation: Mapping[str, Any], here: PeopleHere) -> list[_Topic]:
    from app.apps.rpg.rules.party.members import member
    from app.apps.rpg.rules.survival import NEED_CRITICAL_AT, NEEDS

    world = _d(_sections.world_model_of(simulation))
    found = []
    for npc_id in here.pool:
        from app.apps.rpg.rules.aspirations.view import goals_told

        goals = [goal for goal in goals_told(simulation, npc_id) if _s(goal.get("summary")) and _s(goal.get("goal_id"))]
        for goal in sorted(goals, key=lambda row: (-int(row.get("priority") or 1), _s(row.get("goal_id")))):
            goal_id = _s(goal.get("goal_id"))
            found.append(_Topic(kind="worry", key=f"goal:{goal_id}", about=f"goal:{goal_id}", holder=npc_id,
                                must_say=_s(goal.get("summary")), subjects=_people_named(world, _l(goal.get("topics"))),
                                pointer=_worry_pointer(simulation, npc_id, goal_id)))
        needs = _d(_d(member(simulation, npc_id)).get("needs"))
        for need in NEEDS:
            if int(needs.get(need) or 0) >= NEED_CRITICAL_AT:
                said = {"hunger": "they have had nothing to eat", "thirst": "they are parched",
                        "fatigue": "they are worn out"}.get(need, f"their {need} is at its worst")
                found.append(_Topic(kind="worry", key=f"need:{npc_id}:{need}", about=f"need:{need}", holder=npc_id,
                                    must_say=said))
    return found


def deed_words(row: Mapping[str, Any]) -> str:
    """A tellable memory's deed in code's phrase for its kind (section 3), from the memory's own record; one of a guise
    is told of the name or the look it was done in (stealth-and-intrigue.md, 7)."""
    text = _s(row.get("text")).rstrip(".")
    event = _s(row.get("event"))
    if row.get("guise"):
        return _deed_of_a_guise(text, event)
    if event == "won_a_fight" and " against " in text:
        return f"the hero won a fight against {text.split(' against ', 1)[1]}"
    if event == "quest_done" and text.startswith("The hero did "):
        return f"the hero did {text.removeprefix('The hero did ').removesuffix(' for me')} for them"
    if event == "gift" and text.startswith("The hero gave me "):
        return f"the hero gave them {text.removeprefix('The hero gave me ')}"
    return {"won_a_fight": "the hero won a fight", "quest_done": "the hero did what they asked",
            "gift": "the hero gave them a gift"}.get(event, "")


def _deed_of_a_guise(text: str, event: str) -> str:
    verb, put = {"won_a_fight": (" won a fight", "{who} won a fight{rest}"), "quest_done": (" did ", "{who} did {rest} for them"),
                 "gift": (" gave me ", "{who} gave them {rest}")}.get(event, ("", ""))
    who, found, rest = text.partition(verb) if verb else ("", "", "")
    if not found or not who:
        return ""
    if re.match(r"(?:An?|The|Somebody|Someone)\b", who):
        who = who[:1].lower() + who[1:]
    return put.format(who=who, rest=rest.removesuffix(" for me") if event == "quest_done" else rest)


def tellable(row: Mapping[str, Any]) -> bool:
    """A witnessed memory a person would tell in company: a fight won (never an assault crime charged), a quest done,
    a gift; never what was said to them, a crime's, or a threat, a death or a romance."""
    return (_s(row.get("kind")) == "saw" and _s(row.get("event")) in TELLABLE and row.get("assault") is not True
            and bool(deed_words(row)))


def tellable_memories(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """Those they would tell in company; never one of a guise they had seen through (stealth-and-intrigue.md, 7)."""
    return [_d(row) for row in _l(_d(_sections.people_memory_of(simulation)).get(npc_id))
            if tellable(_d(row)) and _d(row).get("knew") is not True]


def _days_ago(simulation: Mapping[str, Any], day: int) -> str:
    from app.apps.rpg.rules.people_memory import today

    ago = today(simulation) - int(day)
    return "today" if ago <= 0 else "yesterday" if ago == 1 else f"{ago} days ago"


def _named_in(world: Mapping[str, Any], text: str) -> frozenset[str]:
    """The world's people whose names ``text`` says (a fight's memory names the beaten by name alone)."""
    return frozenset(npc_id for npc_id, row in _d(world.get("npcs")).items()
                     if (name := _s(_d(row).get("name"))) and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text))


def _the_hero(simulation: Mapping[str, Any], here: PeopleHere) -> list[_Topic]:
    world = _d(_sections.world_model_of(simulation))
    found = []
    for npc_id in here.pool:
        for row in tellable_memories(simulation, npc_id):
            deed = deed_words(row)
            # The one beaten is never talked of in their hearing, as any other subject (section 3).
            # Keyed by the deed, not the witness's memory: a fight seen by many is talked of once a week here.
            found.append(_Topic(kind="the_hero", key=f"deed:{_s(row.get('event'))}:{int(row.get('day') or 0)}:{deed}",
                                about=_s(row.get("memory_id")), holder=npc_id, subjects=_named_in(world, deed),
                                must_say=f"{deed}, {_days_ago(simulation, int(row.get('day') or 0))}", row=row))
    found.sort(key=lambda topic: (-int(topic.row.get("day") or 0), topic.about))
    return [*found, *_reputation(simulation, here)]


def _reputation(simulation: Mapping[str, Any], here: PeopleHere) -> list[_Topic]:
    """What is said of the hero where a local of the place lives (news-and-reputation.md, 7): one topic a settlement
    that has heard of them, held by its first local, hearsay in its telling (``heard_here``); after the speakers' own
    memories. Its key moves with the reading, so a changed reputation is talked of again. Whoever its words are about
    is its subjects: never talked of in their hearing (section 3), named in the hearsay or not."""
    from app.apps.rpg.rules.intrigue.fame import met
    from app.apps.rpg.rules.word import state as W
    from app.apps.rpg.rules.word.records import day_of
    from app.apps.rpg.rules.word.reputation import heard_here, person_settlement, reputation

    world = _d(_sections.world_model_of(simulation))
    done: set[str] = set()
    out: list[_Topic] = []
    for npc_id in sorted(here.locals):
        settlement = person_settlement(simulation, npc_id)
        if not settlement or settlement in done:
            continue
        whose = met(simulation, npc_id)  # somebody who takes the hero for another talks of that other (stealth, 9)
        read = heard_here(simulation, npc_id, whose=whose)
        if not read:
            continue
        done.add(settlement)
        known = ", ".join(_s(trait) for trait in _l(read.get("known_for")))
        standing = f"the stranger is {_s(read.get('level'))}" + (f", known as {known}" if known else "")
        hearsay = [_s(line) for line in _l(read.get("hearsay")) if _s(line)]
        must_say = hearsay[0] if hearsay else standing
        told = reputation(simulation, settlement, day_of(simulation), whose)["words"][:2]
        about = {_s(person) for item in told for person in _l(_d(W.word(simulation, item["word_id"])).get("subjects"))}
        traits = ",".join(sorted(_s(trait) for trait in _l(read.get("known_for"))))  # its set: a reorder is no news
        out.append(_Topic(kind="the_hero", key=f"reputation:{settlement}:{_s(read.get('level'))}:{traits}",
                          about=f"reputation:{settlement}", holder=npc_id,
                          subjects=frozenset(about - {""}) | _named_in(world, must_say), must_say=must_say,
                          row={"reputation": True, "settlement": settlement, "standing": standing}))
    return out


def _split(simulation: Mapping[str, Any], pair_key: str) -> str:
    party = _d(_sections.party_state_of(_d(_sections.player_state_of(simulation))))
    return _s(_d(party.get("pair_split")).get(pair_key))


def _move_at(simulation: Mapping[str, Any], npc_id: str, deed: str) -> int:
    """A companion's own kept bond move at ``deed`` (their relation row's last moves), 0 when none is kept."""
    from app.apps.rpg.rules.party.members import relation

    moves = [int(_d(row).get("delta") or 0) for row in _l(relation(simulation, npc_id).get("history"))
             if _s(_d(row).get("deed")) == deed and int(_d(row).get("delta") or 0)]
    return moves[-1] if moves else 0


def _pair_topic(simulation: Mapping[str, Any], first: str, second: str) -> _Topic:
    from app.apps.rpg.rules.party.pairs import key, regard

    pair_key = key(first, second)
    split = _split(simulation, pair_key)
    held = regard(simulation, first, second)
    said = (f"the {split.replace('_', ' ')} still sits between them" if split and held < 0
            else tone_of(held))
    return _Topic(kind="pair", key=f"pair:{pair_key}:{split if held < 0 else ''}", about=f"{pair_key}|{split}",
                  must_say=said, pair=(first, second), row={"split": split if held < 0 else "", "regard": held})


def tone_of(held: int) -> str:
    from app.apps.rpg.rules.party.pairs import SNIPING
    from app.apps.rpg.rules.party.voice import WARM

    return ("they snipe at each other" if held < SNIPING else "they are easy together" if held > WARM
            else "they talk as travellers do")


def _pairs(simulation: Mapping[str, Any], here: PeopleHere) -> list[_Topic]:
    from app.apps.rpg.rules.party.pairs import key, regard

    members = sorted(here.companions)
    pairs = [(first, second) for index, first in enumerate(members) for second in members[index + 1:]]
    pairs.sort(key=lambda pair: (-abs(regard(simulation, *pair)), key(*pair)))
    return [_pair_topic(simulation, *pair) for pair in pairs[:1]]


def small_statement(simulation: Mapping[str, Any], subject: str, place: str, minute: int) -> str:
    from app.apps.rpg.rules import weather
    from app.apps.rpg.rules.dialogue.scene import part_of_day
    from app.apps.rpg.rules.environment.calendar import season_label

    if subject == "weather":
        reading = weather.here(simulation, place, minute)
        sky = reading.sky.replace("_", " ")
        return f"the sky is {sky}, and it is {reading.warmth}" if sky else ""
    if subject == "season":
        season, _ = weather.season_and_daylight(simulation, place, minute)
        label = season_label(season, _d(weather.environment(simulation).get("calendar"))) if season else ""
        return f"it is {label.lower()}" if label else ""
    if subject == "trade":
        row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place))
        role = _s(row.get("role")) or _s(row.get("type"))
        return f"the {role.replace('_', ' ')} is doing its trade" if role else ""
    from app.apps.rpg.rules.belief.days import day_named

    kept = day_named(simulation, place, minute // 1440)  # a creed's day or a festival (belief-and-culture.md, 8)
    return f"it is {part_of_day(minute)}" + (f", and it is {' and '.join(kept)}" if kept else "")


def _small_talk(simulation: Mapping[str, Any], here: PeopleHere) -> list[_Topic]:
    names = {"weather": "the weather", "season": "the season", "trade": "the place's trade", "day": "the day"}
    found = []
    for subject in _SMALL_SUBJECTS:
        try:
            said = small_statement(simulation, subject, here.place, here.minute)
        except Exception:  # noqa: BLE001 - a world without a calendar or a sky has nothing to say of it
            said = ""
        if said:
            found.append(_Topic(kind="small_talk", key=f"small:{subject}", about=subject, must_say=said,
                                gist=names[subject]))
    return found


def _undertakings(simulation: Mapping[str, Any], here: PeopleHere) -> list[_Topic]:
    """Two of a plan's people talking of it where the hero can hear (undertakings.md, section 8): its one fact, or,
    for lawless talk not said in front of strangers, only the two of them lowering their voices."""
    from app.apps.rpg.rules.undertakings.finding import said, talk_topics

    out = []
    for talk in talk_topics(simulation, here.place, here.minute, here.pool):
        out.append(_Topic(kind="undertaking", key=f"undertaking:{talk.lead}:{talk.other}:{talk.fact or 'hushed'}",
                          about=talk.undertaking_id, holder=talk.lead, pair=(talk.lead, talk.other),
                          must_say="" if talk.hushed else said(simulation, talk.fact, talk.value, now=here.minute),
                          row={"changes": list(talk.learns), "hushed": talk.hushed}))
    return out


PRIVATE_MOST = 3  # private things put forward at a place a turn, one a pair


def _private(simulation: Mapping[str, Any], here: PeopleHere) -> list[_Topic]:
    """One local telling another a private thing (social-life.md, sections 6 and 8; step 4): what the lead would tell
    the other (``telling.worth``, every rule of who tells whom and what is never told), of nobody else in earshot
    (a speaker's own trouble may be told by them), said as code writes it (``telling.statement``), and not what the
    hero has heard already. The hero learns it overheard, one step weaker (``_hearing``)."""
    from app.apps.rpg.foundation.state import social_book as SB
    from app.apps.rpg.rules.settings import social
    from app.apps.rpg.rules.social import telling
    from app.apps.rpg.rules.undertakings.troubles import troubles

    if not social(simulation):
        return []
    names = names_of(simulation)
    day = here.minute // 1440
    have = {(_s(row.get("about")), _s(row.get("what"))) for row in telling.heard_by(simulation, SB.HERO)}
    record = troubles(simulation)
    out = []
    people = sorted(here.locals)
    for lead in people:
        for other in people:
            if other == lead:
                continue
            for item in telling.worth(simulation, lead, other, day):
                said = telling.statement(item, names)
                about = (_s(item.get("about")), _s(item.get("what")))
                if not said or about in have:
                    continue
                parties = telling.involved(record, item) - {lead, other}
                if parties & here.present:
                    continue  # never of someone in their hearing (section 3)
                if not telling.room_for_hero(simulation, f"heard:{about[0]}:{about[1]}"):
                    continue  # said only where the hero comes to know it (section 8)
                have.add(about)  # one pair a thing
                out.append(_Topic(kind="private", key=f"private:{about[0]}:{about[1]}", about=about[0], holder=lead,
                                  pair=(lead, other), must_say=telling.statement(item, names, by=lead), gist=said,
                                  subjects=frozenset(parties),
                                  row={"item": dict(item), "day": day}))
                break
            if len(out) >= PRIVATE_MOST:
                return out
    return out


def _guarded(simulation: Mapping[str, Any], here: PeopleHere) -> list[_Topic]:
    """What two here keep between them, with nobody near they know of: the hero is hidden (stealth-and-intrigue.md, 12).
    It holds nothing of the fact until the roll is won (``_hearing``)."""
    from app.apps.rpg.rules.intrigue.hiding import concealed
    from app.apps.rpg.rules.intrigue.overhearing import shared

    if concealed(simulation) is None:
        return []
    return [guarded_topic(fact) for fact in shared(simulation, here.locals, present=frozenset(here.present))]


def guarded_topic(fact: Any, *, won: bool = False) -> _Topic:
    """The talk of a guarded fact (``overhearing.Shared``): what is said is in it only once ``won``."""
    return _Topic(kind="guarded", key=f"guarded:{'|'.join(fact.pair)}", about=fact.fact_id if won else "",
                  holder=fact.lead, pair=fact.pair, subjects=fact.subjects, must_say=fact.text if won else "",
                  learns=[{"kind": "fact", "id": fact.fact_id, "npc_id": fact.lead, "text": fact.text}] if won else [],
                  row={"fact": fact} if won else {"fact": fact, "hushed": True})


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


_READERS = {"guarded": _guarded, "undertaking": _undertakings, "private": _private, "hook": _hooks, "news": _news, "quest": _quests, "worry": worries, "the_hero": _the_hero,
            "pair": _pairs, "small_talk": _small_talk}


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


def _lead_and_other(simulation: Mapping[str, Any], here: PeopleHere, topic: _Topic) -> tuple[str, str] | None:
    """The lead speaker and the other (section 3): the holder leads; a local tells news; small talk is led by a
    local before a companion; the other is a local before a companion, by a seeded pick."""
    if topic.kind in {"guarded", "undertaking", "private"}:
        return topic.pair
    if topic.kind == "pair":
        first, second = topic.pair
        split = _s(topic.row.get("split"))
        moves = {npc: _move_at(simulation, npc, split) for npc in (first, second)} if split else {}
        if moves and any(moves.values()):
            lead = sorted((first, second), key=lambda npc: (-abs(moves[npc]), npc))[0]
        else:
            lead = min(first, second)
        return lead, second if lead == first else first
    if topic.kind in {"news", "small_talk"}:
        among = here.locals or ([] if topic.kind == "news" else here.companions)
        if not among:
            return None
        lead = sorted(among)[_roll(simulation, here.minute, f"talk:{here.place}:lead", here.place).randrange(len(among))]
    else:
        lead = topic.holder
    if not lead:
        return None
    others = [npc for npc in here.locals if npc != lead] or [npc for npc in here.companions if npc != lead]
    if not others:
        return None
    other = sorted(others)[_roll(simulation, here.minute, f"talk:{here.place}:second", here.place).randrange(len(others))]
    return lead, other


def _lists(simulation: Mapping[str, Any], topic: _Topic, lead: str, other: str) -> dict[str, list[str]]:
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
    move = _move_at(simulation, npc_id, deed) if deed else 0
    if not move:
        return ""
    return f"they {'approved of' if move > 0 else 'objected to'} the {deed.replace('_', ' ')}"


def _gist(topic: _Topic, names: Mapping[str, str], lead: str, other: str) -> str:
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


def _plan(simulation: Mapping[str, Any], topic: _Topic, lead: str, other: str, *, lead_id: str = "") -> dict[str, Any]:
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


def conversation_id(revision: int, place: str) -> str:
    """A conversation's id holds the turn's revision: revisions only grow, so it is unique, and one written for an
    undone turn names a revision the new timeline does not have (section 3)."""
    return f"talk:{int(revision)}:{place}"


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
    topic = _pair_topic(simulation, talk.npc_id, talk.with_id)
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


def _hearing(simulation: Mapping[str, Any], topic: _Topic, lead: str, *, revision: int) -> tuple[list[StateChange], str]:
    """What the conversation gives the hero, heard in the turn (section 4), and the lead noted, if any."""
    from app.apps.rpg.rules.quest.leads import note_lead
    from app.apps.rpg.rules.rumours import tell

    if topic.kind == "hook":
        shared = KnowledgeShared(npc_id=lead, fact_id=topic.about)
        noted = note_lead(simulation, lead, [shared], pledge=False, topics=(), revision=revision)
        lead_id = next((change.lead_id for change in noted if isinstance(change, LeadNoted)), "")
        return [shared, *noted], lead_id
    if topic.kind == "news":
        from app.apps.rpg.rules.word import state as S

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
    if _roll(simulation, minute, f"talk:{here}", here).randrange(100) >= _chance(simulation):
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
    topics = {kind: [topic for topic in _READERS[kind](simulation, readers.get(kind, grown))
                     if not names_a_secret_here(simulation, topic.must_say)] for kind in KINDS}
    for kind in KINDS:
        for topic in topics[kind]:  # whoever its words name is talked of, whatever ids its reader gave
            topic.subjects = topic.subjects | _named_in(world, topic.must_say)
    topics = {kind: [topic for topic in rows if kind == "small_talk" or not topic.subjects & young]
              for kind, rows in topics.items()}
    available = [kind for kind in KINDS if topics[kind]]
    passed = _d(_d(talk.get("passed")).get(here))

    def stale(topic: _Topic) -> bool:
        return isinstance(said.get(topic.key), int) and said[topic.key] > fresh_since

    # A topic not spoken of here this week first, of any kind; one that was only when nothing fresh is (Q-435).
    for again in (False, True):
        for kind, topic in ((kind, topic) for kind in _ordered_kinds(available, passed) for topic in topics[kind]
                            if stale(topic) == again):
            speakers = _lead_and_other(simulation, readers.get(kind, grown), topic)
            if speakers is None:
                continue
            lead, other = speakers
            # No one talked about in their hearing without a say (the hero, for ``the_hero``, the one exception).
            if topic.subjects & (people.present - {lead, other}):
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
    owner = _s(_log_row(simulation, pointer).get("giver_id")) or _s(record.get("lead_speaker"))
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
