"""Chatter (docs/rpg/design/npc-chatter.md): who at the hero's place talks among themselves in real time, and roughly
what about. Pure: it reads the campaign and what was lately said, and returns a plan or none. It makes no
``StateChange`` and is no turn step: **chatter never changes the campaign**, so the plan holds no claim the hero would
learn.

**Who** (section 3): two of the people talk that matters already allows (``ambient_talk.people_here``), indoors or
out, never the one the hero spoke to in their last turn. The pair heard least here goes first; two who have talked
three times running rest for the next five times a conversation would have been due.

**What about** (section 4): one subject as a nudge, with its material. Nothing the hero hasn't learned is ever in it
(``withheld``): no unheard news, no untold fact, no work on offer nor the worries of someone who has some, no secret.
With a child or a youth among the two, the whole conversation keeps to everyday things, and both profiles are cut down.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import combinations
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K, pronouns
from app.apps.rpg.rules import ambient_talk as talk
from app.apps.rpg.rules.nature import claims as land_claims
from app.apps.rpg.rules.places.condition import described
from app.apps.rpg.rules.wording import first_sentences

SUBJECTS = ("just_happened", "each_other", "own_life", "work", "the_hero", "old_news", "day", "everyday")
_WEIGHTS = {"just_happened": 5, "each_other": 4, "own_life": 4, "work": 3, "the_hero": 2, "old_news": 2, "day": 1}
EVERYDAY = ("play", "food", "animals", "chores", "family", "the day")  # with a child or a youth among the two
TALKED_OUT = 3  # a pair heard this many times running rests
RESTS_FOR = 5  # the next times a conversation would have been due, that the pair sits out
EXCHANGES_ON_ONE = 3  # exchanges on one subject before the two let it rest
GOING_ON_CHANCE = 50  # how often the last pair to talk picks up where they left off, of a hundred
JUST_HAPPENED_DAYS = 2  # a deed both saw this lately is still talked of as news
LATELY_SAID = 6  # a speaker's own last lines, shown so they keep their voice and don't repeat themselves
LATELY_ABOUT = 8  # conversations back within which the two don't start on the same subject again
WHO_MOST = 320  # of a person's description, when they have no bio
BOND = 3  # how much likelier a pair with something between them is, among pairs heard equally little

# How someone without a profile and without an authored way of speaking talks: it says how, never who they are. Picked
# by the campaign's seed and their id, worked out each time and never stored (section 5.1).
HABITS = (
    "answers questions with questions", "speaks in short, blunt sentences", "starts with a sigh or a grunt",
    "leaves sentences unfinished", "has a dry way of understating things", "corrects their own wording mid-sentence",
    "repeats the last word said to them before answering", "talks a little too much, and knows it",
    "agrees first and disagrees after", "makes small jokes nobody asked for", "speaks slowly, picking each word",
    "grumbles, mostly without meaning it", "changes the subject when it suits them", "is teasing, but kindly",
)
# What one of them wants from the moment, so that two conversations on one subject don't run alike. The seed picks it.
MOMENTS = (
    "one of them is bored and pokes at the other", "one wants to be left alone and the other doesn't notice",
    "one is fishing for a compliment", "they are mildly disagreeing about something that doesn't matter",
    "one is trying to get out of a chore", "one has noticed something small about the other",
    "one is telling a story the other has heard before", "they are sharing something to eat or drink",
    "one is pleased with themselves over something small", "one asks for a small favour",
    "one is half listening", "they are gossiping about nobody in particular", "one gives advice nobody asked for",
    "they are passing time and finding each other funny", "one is putting off going somewhere",
    "one says something kind, and it lands awkwardly", "they are complaining together, and enjoying it",
    "one is curious and asks a question out of nowhere",
)
OPENINGS = ("a question", "an order", "the end of a story", "a complaint", "a compliment",
            "an answer to something we didn't hear", "a thought said aloud", "a joke", "a small grievance",
            "an admission", "a guess", "a thank-you", "an excuse")
_YOUNG_MOMENTS = (
    "one is bored and wants to play", "one is trying to get out of a chore", "one asks questions, one after another",
    "they are sharing something to eat", "one is showing off something small", "one is telling a silly story",
)
_TRADE_STOP = frozenset("the of and a an in at for to with town village city local old young chief head master senior "
                        "junior first second retired former keeper member guild".split())
_WORD = re.compile(r"[a-z]+")


@dataclass(frozen=True)
class ChatterPlan:
    """Two people and a nudge. ``people`` is what the writer is told of each, filtered; ``withheld`` what no line may
    tell (the check's), and ``family`` the close family each has, by the word of the tie."""

    place_id: str
    minute: int
    speakers: tuple[str, str]
    names: dict[str, str]
    subject: str
    about: str
    material: tuple[str, ...]
    thread: int = 1  # this many exchanges on the subject, this one included
    minor: bool = False
    place: str = ""
    place_is: str = ""
    hour: str = ""
    voice: dict[str, Any] = field(default_factory=dict)
    people: dict[str, dict[str, Any]] = field(default_factory=dict)
    last_time: tuple[tuple[dict[str, str], ...], ...] = ()  # the two's exchanges on the subject, oldest first
    old_news: tuple[str, ...] = ()
    moment: str = ""
    opens_with: str = ""
    hero_names: tuple[str, ...] = ()
    family: dict[str, frozenset[str]] = field(default_factory=dict)
    secrets: tuple[str, ...] = ()
    withheld: tuple[str, ...] = ()
    coins: tuple[Any, ...] = ()
    # Code's words when the two really have something going (undertakings.md, section 8): shown beside their lines,
    # never told the writer, and saying nothing of what.
    cue: str = ""
    # The one real sickness the talk is given, if any (rules/health/talk.py), and what a healer's day left to be told.
    sickness: Any = None
    today: str = ""
    # What the hero knows of a flood or a wildfire here, a sentence each, and which kinds may be spoken of at all
    # (living-nature.md, 4.5).
    land: tuple[str, ...] = ()
    land_known: Mapping[str, bool] = field(default_factory=dict)


@dataclass(frozen=True)
class Chosen:
    """What the planner decided: a plan, or the reason for none (``no_one``, ``resting``), and who rests after it."""

    plan: ChatterPlan | None
    reason: str
    resting: dict[str, int]


def pair_key(first: str, second: str) -> str:
    return "|".join(sorted((first, second)))


def rested(resting: Mapping[str, Any]) -> dict[str, int]:
    """Who still rests after one more time a conversation was due."""
    counts = {_s(key): int(value) - 1 for key, value in resting.items()
              if isinstance(value, int) and not isinstance(value, bool)}
    return {key: left for key, left in counts.items() if key and left > 0}


def after_talking(run: Mapping[str, Any], resting: Mapping[str, int], pair: str) -> tuple[dict[str, Any], dict[str, int]]:
    """The run and the rests once ``pair`` was heard: the third time running they rest, and the count starts again."""
    count = int(run.get("count") or 0) + 1 if _s(run.get("pair")) == pair else 1
    if count >= TALKED_OUT:
        return {}, {**resting, pair: RESTS_FOR}
    return {"pair": pair, "count": count}, dict(resting)


# -- what must not be told ------------------------------------------------------------------------------------------


def _untold_facts(simulation: Mapping[str, Any]) -> list[str]:
    """Every fact a person holds that no one has told the hero (a hook, one held back for trust, one for a price)."""
    known = _told_facts(simulation)
    return [_s(_d(fact).get("text")) for entry in _l(_d(_sections.world_model_of(simulation)).get("knowledge"))
            for fact in _l(_d(entry).get("facts")) if _s(_d(fact).get("fact_id")) not in known]


def _told_facts(simulation: Mapping[str, Any]) -> set[str]:
    return {_s(fact) for facts in _d(_d(_sections.dialogue_of(simulation)).get("known_facts")).values()
            for fact in _l(facts)}


def _unheard(simulation: Mapping[str, Any]) -> list[str]:
    """The words going about the hero hasn't heard, in their source's own line."""
    from app.apps.rpg.rules.word import state as W

    return [_s(row.get("text")) for word_id, row in W.words(simulation).items()
            if _s(row.get("text")) and not W.heard(simulation, word_id)]


def _clues_unfound(simulation: Mapping[str, Any]) -> list[str]:
    """What nobody has told or shown the hero of a deep quest: its clues, its answers and its loose ends."""
    from app.apps.rpg.rules.quest.layers import withheld_lines

    return withheld_lines(simulation)


def _finds_kept(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero hasn't read, and the old stories they haven't found out (finds-and-old-stories.md, 8)."""
    from app.apps.rpg.rules.finds import withheld as kept

    return kept(simulation)


def _work_untaken(simulation: Mapping[str, Any]) -> list[str]:
    """Quests the hero doesn't have: their titles and objectives."""
    log = {_s(_d(row).get("quest_id") or _d(row).get("id")): _s(_d(row).get("status"))
           for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    quests = _d(_d(_sections.world_model_of(simulation)).get("quests"))
    return [_s(_d(row).get(key)) for quest_id, row in quests.items()
            if log.get(quest_id, "available") in {"", "available", "offered", "hidden", "locked"}
            for key in ("title", "objective") if _s(_d(row).get(key))]


def withheld(simulation: Mapping[str, Any]) -> tuple[str, ...]:
    """What the game would have given the hero, and hasn't: never handed to a writer and refused in a line."""
    return tuple(dict.fromkeys(text for text in (*_untold_facts(simulation), *_unheard(simulation),
                                                 *_work_untaken(simulation), *_clues_unfound(simulation),
                                                 *_finds_kept(simulation)) if text))


# -- what a person is -------------------------------------------------------------------------------------------------


def habit(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The one habit of speech of someone nobody has written a manner for: always the same one."""
    rng = rng_for(_seed(simulation), 0, "chatter:habit", stable_sub_index(npc_id))
    return HABITS[rng.randrange(len(HABITS))]


def _seed(simulation: Mapping[str, Any]) -> int:
    return int(_sections.rng_seed_of(simulation) or 0) % 2**64


def _age(simulation: Mapping[str, Any], npc_id: str) -> str:
    years = K.age_years(simulation, npc_id) if K.years_may_be_said(simulation, npc_id) else None
    return str(years) if isinstance(years, int) and years >= 0 else K.band_of(simulation, npc_id)


_KIN_LINE = {"partner": "their partner", "parent": "their parent", "child": "their child", "sibling": "their sibling"}


def _kin(simulation: Mapping[str, Any], npc_id: str) -> dict[str, str]:
    """Their close family, without anyone the world keeps from the hero: neither who nor that there is one."""
    from app.apps.rpg.rules.hero_knowledge import world_entries

    entries = world_entries(simulation)
    return {other: word for other, word in K.close_kin(simulation, npc_id).items()
            if not any(_d(entries.get(other)).get(kept) is True for kept in ("hidden", "secret"))}


def to_each_other(simulation: Mapping[str, Any], person: str, other: str, clean: Any, *, minor: bool) -> str:
    """What ``other`` is to ``person`` when the campaign says: family, a fellow companion and how they get on, how
    the two plainly know each other and their manner with each other (social life's ties), or the author's own line;
    nothing otherwise."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.party.pairs import regard

    parts = []
    tie = K.close_kin(simulation, person).get(other)
    if tie:
        parts.append(_KIN_LINE[tie])
    members = set(routines.companions(simulation))
    if person in members and other in members:
        parts.append(f"they travel together, and {talk.tone_of(regard(simulation, person, other))}")
    else:  # as anyone in the room could see it, never why (social-life.md, section 8)
        from app.apps.rpg.rules.social import ties

        parts += [part for part in (ties.seen_how(simulation, person, other) if not tie else "",
                                    ties.manner(simulation, person, other)) if part]
    written = _s(_d(talk.person_of(simulation, person).get("relationships")).get(other))
    if written and not (minor and not tie):
        parts.append(clean(written))
    return "; ".join(part for part in parts if part)


def _person_told(simulation: Mapping[str, Any], npc_id: str, other: str, *, names: Mapping[str, str], clean: Any,
                 secrets: Iterable[str], minor: bool) -> dict[str, Any]:
    """What the writer is told of one speaker (section 5.1), with everything withheld taken out. With a child or a
    youth in the talk: who they are to each other and how they speak, and nothing they carry about with them."""
    from app.apps.rpg.rules.character.telling import line as changed_since
    from app.apps.rpg.rules.dialogue.disposition import mood
    from app.apps.rpg.rules.dialogue.profiles import told

    person = talk.person_of(simulation, npc_id)
    profile = told(simulation, npc_id, list(secrets))
    traits = [_s(trait) for trait in _l(person.get("personality")) if _s(trait)]
    family = [f"{names[kin]} ({word})" for kin, word in _kin(simulation, npc_id).items() if kin != other and names.get(kin)]
    found: dict[str, Any] = {
        "name": names.get(npc_id, npc_id), "pronouns": pronouns.of(person),
        "role": clean(_role_of(simulation, npc_id)), "age": _age(simulation, npc_id),
        "manner": clean(_s(profile.get("manner")) or _s(person.get("speech_style")))
        or ("" if traits and not profile else f"{habit(simulation, npc_id)}" if not profile.get("manner") else ""),
        "temperament": _s(profile.get("temperament")) or ", ".join(clean(trait) for trait in traits[:4]),
        "the_other_is": to_each_other(simulation, npc_id, other, clean, minor=minor), "family": family,
    }
    if not minor:
        has_work = bool(talk.offerable_ids(simulation, npc_id))  # an author's quest isn't tied to its goal (section 4)
        found |= {
            "who": clean(_s(profile.get("bio")) or first_sentences(_s(person.get("description")), WHO_MOST)),
            "likes": [clean(_s(row)) for row in _l(profile.get("interests"))],
            "values": [clean(_s(row)) for row in _l(profile.get("values"))],
            "wants": "" if has_work else clean(_s(profile.get("wants"))),
            "now": mood(simulation, npc_id),  # never that they are ill: a talk is given its one sickness itself
            "what_has_become_of_them": clean(changed_since(simulation, npc_id, list(secrets))),
        }
    return {key: value for key, value in found.items() if value}


def how_they_speak(simulation: Mapping[str, Any], npc_id: str, other: str, secrets: Iterable[str]) -> dict[str, Any]:
    """How a speaker of the talk that matters sounds (ambient-talk.md; Q-675): their manner or one habit of speech, their
    temperament, what the other is to them, and how they are just now. The same person sounds the same in both kinds."""
    from app.apps.rpg.rules.secrets import sayable

    held = [*secrets, *withheld(simulation)]
    told = _person_told(simulation, npc_id, other, names=talk.names_of(simulation), clean=lambda text: sayable(text, held),
                        secrets=held, minor=any(K.is_minor(simulation, npc) for npc in (npc_id, other)))
    return {key: told[key] for key in ("manner", "temperament", "what_has_become_of_them", "the_other_is", "now")
            if told.get(key)}


def _role_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    """What their work is now (undertakings.md, section 3): a new job's name, else the world's role."""
    from app.apps.rpg.rules.occupation import role_of

    return role_of(simulation, npc_id)


def _trade(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    return {word for word in _WORD.findall(_role_of(simulation, npc_id).casefold())
            if len(word) > 3 and word not in _TRADE_STOP}


def _something_between(simulation: Mapping[str, Any], first: str, second: str, members: set[str]) -> bool:
    if {first, second} <= members or K.close_kin(simulation, first).get(second):
        return True
    written = any(_s(_d(talk.person_of(simulation, one).get("relationships")).get(two))
                  for one, two in ((first, second), (second, first)))
    return written or bool(_trade(simulation, first) & _trade(simulation, second))


# -- subjects ---------------------------------------------------------------------------------------------------------


def _both_saw(simulation: Mapping[str, Any], first: str, second: str) -> list[tuple[str, str]]:
    """The hero's deeds both hold as a witnessed memory and would tell in company, lately: (reference, words)."""
    from app.apps.rpg.rules.people_memory import today

    now = today(simulation)
    theirs = {(int(row.get("day") or 0), talk.deed_words(row)) for row in talk.tellable_memories(simulation, second)}
    found = []
    for row in talk.tellable_memories(simulation, first):
        day, deed = int(row.get("day") or 0), talk.deed_words(row)
        if (day, deed) in theirs and now - day <= JUST_HAPPENED_DAYS:
            when = "today" if day >= now else "yesterday" if now - day == 1 else f"{now - day} days ago"
            found.append((f"deed:{day}:{deed}", f"{deed}, {when}; both of them saw it"))
    return list(dict.fromkeys(reversed(found)))


def _own_life(simulation: Mapping[str, Any], here: talk.PeopleHere, npc_id: str, name: str, told: Mapping[str, Any],
              clean: Any) -> list[tuple[str, str]]:
    found = [(f"likes:{npc_id}:{row}", f"{name} likes {row}") for row in _l(told.get("likes"))]
    found += [(f"values:{npc_id}:{row}", f"{name} holds to {row}") for row in _l(told.get("values"))]
    if _s(told.get("wants")):
        found.append((f"wants:{npc_id}", f"{name} wants: {_s(told.get('wants'))}"))
    if not talk.offerable_ids(simulation, npc_id):
        found += [(f"worry:{npc_id}:{topic.about}", f"on {name}'s mind: {clean(topic.must_say)}")
                  for topic in talk.worries(simulation, replace(here, pool=[npc_id])) if clean(topic.must_say)
                  and not topic.about.startswith("ill:")]  # the one sickness of a talk is given apart
    return found


def _hero_material(simulation: Mapping[str, Any], pair: tuple[str, str], names: Mapping[str, str], hero: str,
                   clean: Any) -> list[tuple[str, str]]:
    """How each takes the hero, and what the hero wears or wields: never the pack, nor a thing known to be stolen."""
    from app.apps.rpg.rules.crime.goods import owner_of
    from app.apps.rpg.rules.dialogue.plan import stance_toward_hero
    from app.apps.rpg.rules.interactions.items import inventory_items, is_worn

    worn = [clean(_s(item.get("name"))) for item in inventory_items(simulation)
            if is_worn(simulation, item) and not owner_of(item)]
    feels = [f"{names[npc]} is {stance_toward_hero(simulation, npc)} toward them" for npc in pair]
    looks = [f"they wear or carry in hand: {', '.join(name for name in worn if name)}"] if any(worn) else []
    return [("the_hero", "; ".join([f"{hero} is nearby, out of their talk", *feels, *looks]))]


def _old_news(simulation: Mapping[str, Any], pair: tuple[str, str], clean: Any) -> list[tuple[str, str]]:
    """What the hero already knows: a fact one of the two holds that someone told them, and word marked as heard. The
    hero's own deeds aren't among them, nor a fact not freely shared."""
    from app.apps.rpg.rules.word import state as W
    from app.apps.rpg.rules.word import telling as Tl
    from app.apps.rpg.rules.word.records import day_of

    told = _told_facts(simulation)
    found = [(f"fact:{_s(_d(fact).get('fact_id'))}", _s(_d(fact).get("text")))
             for entry in _l(_d(_sections.world_model_of(simulation)).get("knowledge"))
             if _s(_d(entry).get("npc_id")) in pair for fact in _l(_d(entry).get("facts"))
             if _s(_d(fact).get("fact_id")) in told and (_s(_d(fact).get("shares")) or "freely") == "freely"]
    day = day_of(simulation)
    for word_id, row in W.words(simulation).items():
        heard = W.heard(simulation, word_id)
        if heard and not W.about_hero(row) and _s(row.get("act")) not in {"outbreak", "brought_sickness", "disaster"}:
            found.append((f"word:{word_id}", Tl.line(simulation, row, heard, settlement=_s(heard.get("settlement")),
                                                     day=day)))
    return [(about, clean(text)) for about, text in found if clean(text)]


def _of_the_day(simulation: Mapping[str, Any], place: str, minute: int) -> list[tuple[str, str]]:
    found = []
    for subject in ("weather", "season", "day", "creatures"):
        try:
            said = talk.small_statement(simulation, subject, place, minute)
        except Exception:  # noqa: BLE001 - a world without a calendar or a sky has nothing to say of it
            said = ""
        if said:
            found.append((f"day:{subject}", said))
    return found


def _everyday(simulation: Mapping[str, Any], pair: tuple[str, str], between: Sequence[str], place: str,
              minute: int) -> dict[str, list[tuple[str, str]]]:
    """With a child or a youth among the two: play, food, animals, chores, family and the day, nothing else."""
    return {"everyday": [(f"everyday:{nudge}", nudge) for nudge in EVERYDAY[:4]],
            "each_other": [("each_other", line) for line in between], "day": _of_the_day(simulation, place, minute)}


# -- choosing ---------------------------------------------------------------------------------------------------------


def hearing(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether people are overheard here at all: anywhere but where the author wrote ``talk: none`` (Q-668)."""
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place))
    return _s(row.get("talk")) != "none"


def spoken_to(simulation: Mapping[str, Any]) -> str:
    """Who the hero talked with in their last turn, or no one: a talk three turns ago holds nobody back."""
    tick = int(simulation.get("tick") or 0)
    latest = [(int(_d(row).get("tick") or 0), _s(npc_id))
              for npc_id, rows in _d(_d(_sections.dialogue_of(simulation)).get("exchanges")).items()
              for row in _l(rows)[-1:]]
    last = max(latest, default=(-9, ""))
    return last[1] if tick - last[0] <= 1 else ""


def _pairs(here: talk.PeopleHere) -> list[tuple[str, str]]:
    return [(first, second) for first, second in combinations(sorted(here.pool), 2)]


def choose(simulation: Mapping[str, Any], *, recent: Sequence[Mapping[str, Any]], number: int,
           resting: Mapping[str, Any], pair: tuple[str, str] | None = None, subject: str = "") -> Chosen:
    """The next conversation here. ``recent``: the campaign's kept conversations, oldest first, each with
    ``speakers``, ``place_id``, ``subject``, ``about``, ``thread``, ``minor`` and ``lines``. ``number`` seeds it, so a
    test can repeat it. ``pair`` and ``subject`` fix the choice (the evaluation's)."""
    from app.apps.rpg.rules import routines

    place, minute = routines.hero_location(simulation), routines.clock(simulation)
    still = {_s(key) for key, left in resting.items() if int(left or 0) > 0}
    left = rested(resting)
    if not place or not hearing(simulation, place) or _d(_sections.combat_state_of(simulation)).get("active") is True:
        return Chosen(None, "no_one", left)
    partner = spoken_to(simulation)
    here = talk.people_here(simulation, place, minute, hearing="room", addressee=partner)
    pairs = _pairs(here)
    if partner and not pairs:  # a room of two: the hero has fallen quiet, so the one they spoke to turns to the other
        here = talk.people_here(simulation, place, minute, hearing="room", addressee="")
        pairs = _pairs(here)
    if pair:
        pairs = [tuple(sorted(pair))] if set(pair) <= set(here.pool) else []
    if not pairs:
        return Chosen(None, "no_one", left)
    free = [item for item in pairs if pair_key(*item) not in still]
    if not free:
        return Chosen(None, "resting", left)
    rng = rng_for(_seed(simulation), max(0, int(number)), "chatter:choice", stable_sub_index(place))
    kept = [_d(row) for row in recent]
    at_place = [row for row in kept if _s(row.get("place_id")) == place]
    last = at_place[-1] if at_place else {}
    last_pair = tuple(sorted(_s(npc) for npc in _l(last.get("speakers"))))
    if (last_pair in free and int(last.get("thread") or 1) < EXCHANGES_ON_ONE and not subject
            and rng.randrange(100) < GOING_ON_CHANCE):
        made = _made(simulation, here, last_pair, kept, rng, going_on=last)
        if made is not None:
            return Chosen(made, "", left)
    chosen = _least_heard(simulation, free, at_place, here, rng)
    return Chosen(_made(simulation, here, chosen, kept, rng, subject=subject), "", left)


def _least_heard(simulation: Mapping[str, Any], free: Sequence[tuple[str, str]], at_place: Sequence[Mapping[str, Any]],
                 here: talk.PeopleHere, rng: Any) -> tuple[str, str]:
    counts: dict[str, int] = {}
    for row in at_place:
        key = pair_key(*(_s(npc) for npc in (_l(row.get("speakers")) + ["", ""])[:2]))
        counts[key] = counts.get(key, 0) + 1
    least = min(counts.get(pair_key(*item), 0) for item in free)
    among = [item for item in free if counts.get(pair_key(*item), 0) == least]
    if len(among) > 60:  # a crowd: the seed picks a handful before their ties are looked up
        among = sorted(rng.sample(among, 60))
    members = set(here.companions)
    weights = [BOND if _something_between(simulation, *item, members) else 1 for item in among]
    return rng.choices(among, weights=weights)[0]


def _made(simulation: Mapping[str, Any], here: talk.PeopleHere, two: tuple[str, str], kept: Sequence[Mapping[str, Any]],
          rng: Any, *, going_on: Mapping[str, Any] | None = None, subject: str = "") -> ChatterPlan:
    from app.apps.rpg.rules.contracts import secrets_held
    from app.apps.rpg.rules.dialogue.scene import part_of_day
    from app.apps.rpg.rules.economy import currency
    from app.apps.rpg.rules.health import talk as sick_talk
    from app.apps.rpg.rules.intrigue.hiding import concealed
    from app.apps.rpg.rules.secrets import sayable

    world = _d(_sections.world_model_of(simulation))
    names = talk.names_of(simulation)
    secrets = tuple(dict.fromkeys(secret for secret in secrets_held(world.get("npcs")) if secret))
    held = withheld(simulation)
    filter_out = [*secrets, *held]

    def clean(text: str) -> str:
        return sayable(text, filter_out)

    minor = any(K.is_minor(simulation, npc) for npc in two)
    pair = two if rng.randrange(2) else (two[1], two[0])  # who is A: either
    if going_on is not None:  # as they were last time, so nobody's words change hands
        pair = (_s(_l(going_on.get("speakers"))[0]), _s(_l(going_on.get("speakers"))[1]))
    hero, hero_names = _hero_called(simulation, pair)
    people = {npc: _person_told(simulation, npc, other, names=names, clean=clean, secrets=filter_out, minor=minor)
              for npc, other in (pair, pair[::-1])}
    between = [f"{names[npc]} of {names[other]}: {people[npc]['the_other_is']}"
               for npc, other in (pair, pair[::-1]) if people[npc].get("the_other_is")]
    old = [] if minor else _old_news(simulation, pair, clean)
    if minor:
        choices = _everyday(simulation, pair, between, here.place, here.minute)
    else:
        place_row = _d(_d(world.get("locations")).get(here.place))
        trade = [f"{names[npc]}: {people[npc]['role']}" for npc in pair if people[npc].get("role")]
        choices = {
            "just_happened": _both_saw(simulation, *pair),
            "each_other": [("each_other", "; ".join(between))] if between else [],
            "own_life": [row for npc in pair for row in _own_life(simulation, here, npc, names[npc], people[npc], clean)],
            "work": [(f"work:{npc}", "; ".join([*trade, f"they are at {_s(place_row.get('name'))}"]))
                     for npc in pair if people[npc].get("role")],
            "the_hero": _hero_material(simulation, pair, names, hero, clean) if concealed(simulation) is None else [],
            "old_news": old, "day": _of_the_day(simulation, here.place, here.minute),
        }
    key = pair_key(*pair)
    theirs = [row for row in kept if pair_key(*(_s(npc) for npc in (_l(row.get("speakers")) + ["", ""])[:2])) == key]
    thread, before = 1, ()
    if going_on is not None:
        kind, about = _s(going_on.get("subject")), _s(going_on.get("about"))
        thread = int(going_on.get("thread") or 1) + 1
        words = [text for ref, text in choices.get(kind, ()) if ref == about]
        before = tuple(_lines(row, names) for row in theirs[-(thread - 1):] if _s(row.get("about")) == about)
    else:
        kind, about, words = _pick(choices, theirs, kept, pair, rng, subject)
    material = tuple(dict.fromkeys(words))
    for npc in pair:
        lately = _own_lines(kept if not minor else theirs, npc, skip=len(before) and before[-1])
        if lately:
            people[npc]["said_lately"] = lately
    place_row = _d(_d(world.get("locations")).get(here.place))
    return ChatterPlan(
        place_id=here.place, minute=here.minute, speakers=pair, names={npc: names[npc] for npc in pair}, subject=kind,
        about=about, material=material, thread=thread, minor=minor, place=_s(place_row.get("name")) or here.place,
        place_is="" if minor else clean(first_sentences(
            described(simulation, here.place, _s(place_row.get("description"))), 200)),
        hour=part_of_day(here.minute),
        voice={key: clean(_s(world.get(key))) for key in ("genre", "tone") if _s(world.get(key))},
        people=people, last_time=before, old_news=tuple(text for _, text in old[-2:]) if kind != "old_news" else (),
        moment=rng.choice(_YOUNG_MOMENTS if minor else MOMENTS),
        opens_with=rng.choice(OPENINGS), hero_names=hero_names,
        family={npc: frozenset(_kin(simulation, npc).values()) for npc in pair}, secrets=secrets,
        withheld=held, coins=tuple(currency.units(world)), cue="" if minor else _cue(simulation, pair),
        sickness=sick_talk.sickness_for(simulation, pair, here.place), today=sick_talk.healer_note(simulation, pair),
        land=() if minor else tuple(clean(line) for line in land_claims.telling(simulation)),
        land_known=land_claims.facts(simulation))


def _cue(simulation: Mapping[str, Any], pair: tuple[str, str]) -> str:
    from app.apps.rpg.rules.undertakings.finding import cue

    return cue(simulation, pair)


def _hero_called(simulation: Mapping[str, Any], pair: tuple[str, str]) -> tuple[str, tuple[str, ...]]:
    """What the two call the hero between themselves (their name only when both have heard it), and every name theirs."""
    from app.apps.rpg.rules.intrigue.seen_as import seen_as

    player = _d(_sections.player_state_of(simulation))
    name = _s(player.get("name"))
    knowing = {_s(npc) for npc in _l(_d(_sections.dialogue_of(simulation)).get("knows_hero_name"))}
    called = name if name and set(pair) <= knowing else "the stranger"
    taken = {seen_as(simulation, npc) for npc in pair}
    if any(seen.fooled for seen in taken):  # by the name both were given, or none (stealth-and-intrigue.md, 3)
        given = {seen.name for seen in taken}
        called = given.pop() if len(given) == 1 and "" not in given else "the stranger"
    said_of = _s(player.get("pronouns"))
    called = f"{called} ({said_of})" if said_of else called
    return called, tuple(dict.fromkeys(part for part in (name, *name.split()) if len(part) > 2))


def _pick(choices: Mapping[str, Sequence[tuple[str, str]]], theirs: Sequence[Mapping[str, Any]],
          kept: Sequence[Mapping[str, Any]], pair: tuple[str, str], rng: Any, subject: str) -> tuple[str, str, list[str]]:
    """One subject by weight, not one either of them was lately on, unless nothing else is left; then one of its
    things."""
    lately = {(_s(row.get("subject")), _s(row.get("about"))) for row in kept[-LATELY_ABOUT:]
              if set(pair) & {_s(npc) for npc in _l(row.get("speakers"))}}
    for fresh in (True, False):
        left = {kind: [row for row in rows if not fresh or (kind, row[0]) not in lately]
                for kind, rows in choices.items() if not subject or kind == subject}
        left = {kind: rows for kind, rows in left.items() if rows}
        if left:
            kinds = sorted(left, key=SUBJECTS.index)
            kind = rng.choices(kinds, weights=[_WEIGHTS.get(name, 3) for name in kinds])[0]
            about, words = left[kind][rng.randrange(len(left[kind]))]
            return kind, about, [words]
    return (subject or "each_other"), "", []  # nothing to nudge with: the two just talk


def _lines(row: Mapping[str, Any], names: Mapping[str, str]) -> tuple[dict[str, str], ...]:
    return tuple({"who": names.get(_s(_d(line).get("speaker")), "someone"), "said": _s(_d(line).get("text"))}
                 for line in _l(row.get("lines")))


def _own_lines(rows: Sequence[Mapping[str, Any]], npc_id: str, *, skip: Any) -> list[str]:
    """Someone's own last lines, whoever they were speaking with; what the last exchange already shows is left out.
    With a child there, only what was said between these two (``rows``), since other talk may be no child's."""
    shown = {_s(line.get("said")) for line in skip} if skip else set()
    said = [_s(_d(line).get("text")) for row in rows for line in _l(row.get("lines"))
            if _s(_d(line).get("speaker")) == npc_id]
    return [text for text in said if text and text not in shown][-LATELY_SAID:]


__all__ = ["ChatterPlan", "Chosen", "HABITS", "RESTS_FOR", "SUBJECTS", "TALKED_OUT", "after_talking", "choose", "habit",
           "hearing", "pair_key", "rested", "spoken_to", "withheld"]
