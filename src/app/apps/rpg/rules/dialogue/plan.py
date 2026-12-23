"""The dialogue plan (RQ-2.2; docs/rpg/design/dialogue.md): what the person spoken to may say this turn.

A pure rule. It reads the speaker from the world model, how they stand with the hero, the world's knowledge, the
quests on offer and the speaker's wares, and decides what they reveal, offer and keep back. The model phrases the
line from the plan; when it cannot, ``fallback_line`` says what the plan holds.

What the line asks about is the reading's (evolution roadmap EV-9): its topics, chosen from those the person may be
asked of (``speaker_topics``: what they know and share, work, their wares, their goals, their quests, and any place,
group or person the world names), and the quest step it answers (EV-3). No word of the line is matched here.

Asked for news (``rules/rumours.NEWS``), someone tells the word going about where they are that the hero has not
heard (EV-4): it is heard, and what its beat set is known.

Asked about the weather (``WEATHER``), a local of the hero's region tells what it will do, without a roll: the words
a good reading of the sky gives (``rules/forecast.told``; weather-and-seasons.md, 2.8, Q-275). Someone who travels
with the hero, or lives in another region, has no such word, and a region with no sky has none to give.

What the speaker remembers of the hero reaches the line (``rules/people_memory.recall``, memory.md), with what a
memory of this line may be about, for the writer's ``REMEMBERS:`` line.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from app.apps.rpg.rules.economy import currency as _currency
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    DialogueExchanged,
    KnowledgeShared,
    QuestOffered,
    QuestStatusChanged,
    QuestStepCompleted,
    StateChange,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.consequences import quest_open, standing_band
from app.apps.rpg.rules.occupation import role_of
from app.apps.rpg.rules.dialogue import asks as _asks, disposition as _disposition, profiles as _profiles
from app.apps.rpg.rules.dialogue.names import hero_as_known, names_the_hero
from app.apps.rpg.rules.economy.dealings import dealings_with
from app.apps.rpg.rules.economy.trade import coins, price_of, stock_left
from app.apps.rpg.rules.people_memory import recall, subjects as memory_subjects
from app.apps.rpg.rules.places.telling import known_to as _place_as_told
from app.apps.rpg.rules.quest import asking as _asking
from app.apps.rpg.rules.quest.layers import layered as _layered
from app.apps.rpg.rules.rumours import NEWS, news_here, tell
from app.apps.rpg.rules.secrets import meaning_words as _words, names_a_secret as _names_a_secret, sayable
from app.apps.rpg.rules.wording import in_sentence
from app.apps.rpg.foundation.state import access as _sections

# Someone whose work is handing out work (a guild's registrar, a quartermaster, a bounty clerk): they offer a quest
# no one else gave, wherever it is (the playtest: the Wayfarers' Guild's registrar had no contract to offer).
_GIVES_WORK = re.compile(r"\b(guild|registrar|registry|contracts?|bount(y|ies)|quest|notice|clerk|quartermaster|"
                         r"broker|mercenar(y|ies)|wayfarer)\b")
_DEFEAT = re.compile(r"\b(defeat|slay|kill|hunt|drive off|destroy)\b")
WORK, WARES = "work", "wares"  # the topics of asking for work, and of asking what they sell and for how much
WEATHER = "weather"  # the topic of asking a local what the weather will do
ASPIRATION = "aspiration"  # what someone wants from life (npc-lives.md, section 8)
URGE, DISSUADE = "urge_aspiration", "dissuade_aspiration"  # the hero's word on what they want (npc-lives.md, 8)
FRIENDLY_TRUST = 50


@dataclass(frozen=True)
class DialoguePlan:
    speaker_id: str
    speaker_name: str
    role: str = ""
    stance: str = "neutral"  # friendly, neutral, wary
    voice: str = ""
    personality: tuple[str, ...] = ()
    goals: tuple[str, ...] = ()
    background: str = ""
    reveals: tuple[str, ...] = ()  # fact texts shared this turn
    revealed_ids: tuple[str, ...] = ()
    for_a_price: tuple[str, ...] = ()  # "what the old road hides, for 2 silver"
    held_back: int = 0  # facts they will share once they trust the hero more
    secrets: tuple[str, ...] = ()  # never in the line
    quest_offer: dict[str, str] = field(default_factory=dict)
    hero_quests: tuple[dict[str, Any], ...] = ()  # the hero's quests they bear on, and where each goes on
    offered_rows: dict[str, dict[str, Any]] = field(default_factory=dict)  # an offer's row, when the log has none
    common_knowledge: tuple[dict[str, Any], ...] = ()  # what anyone here may know of the places and people asked of
    settled_now: tuple[dict[str, Any], ...] = ()  # the quest steps the hero's words to them do, as they are said
    hero: dict[str, str] = field(default_factory=dict)  # the hero's name, pronouns (the playtest: "lass"), backstory
    wares: tuple[str, ...] = ()  # "Healing Potion for 3 silver"
    ware_names: tuple[str, ...] = ()  # each named in the line, or the line lists them itself
    sells: tuple[str, ...] = ()  # all they have in stock, asked about or not: theirs to offer (rules/dialogue/offers.py)
    # The hero's true name, while the speaker takes them for somebody else (stealth-and-intrigue.md, 18): never told to
    # the writer, and a line that says it can't stand. "" when they know the hero, or the hero has just named them.
    unsaid_name: str = ""
    dealings: tuple[str, ...] = ()  # the hero's last trades with them, oldest first (rules/economy/dealings.py)
    remembers: tuple[str, ...] = ()  # what they remember of the hero, each with its day (rules/people_memory.recall)
    memory_subjects: dict[str, str] = field(default_factory=dict)  # what a memory of this line may be about
    player_said: str = ""
    step: str = ""  # the quest step the line answers, accepted (EV-3): the exchange carries it to the quest rule
    news: tuple[str, ...] = ()  # the word going about that they tell (EV-4)
    heard: tuple[StateChange, ...] = ()  # and what telling it changes: the rumours heard, their facts known
    weather: str = ""  # what a local, asked, says the weather will do (rules/forecast.told)
    # Who they are (real-people.md, 1): their bio, temperament in words, interests, values, manner and want.
    person: dict[str, Any] = field(default_factory=dict)
    changed: str = ""  # what has become of them since that was written (conduct-and-character.md, 6), in words
    asking: tuple[dict[str, str], ...] = ()  # what they want first, by subject, with the rules' terms (section 2)
    refusing: tuple[str, ...] = ()  # what they won't tell, by what it is about: trust would change it
    untold: bool = False  # the hero speaks of something they never told anybody: overheard, and they don't know it
    withheld: tuple[str, ...] = ()  # the text of what they keep back: never in the prompt, matched like a secret
    granted: tuple[str, ...] = ()  # what they now give for an ask met, by what it is about
    ask_changes: tuple[StateChange, ...] = ()  # asks made, granted or closed on this line
    brushed: bool = False  # a conversation ended for the day (section 4, version 2): a brush-off
    landed: tuple[StateChange, ...] = ()  # how the hero's manner landed with them on this line (version 2)
    came_across: str = ""  # that, in words, for the writer: "flattering, and it pleased them"
    right_now: str = ""  # how they are right now: busy, at ease or worried (version 2)
    sent_by: tuple[str, ...] = ()  # who sent the hero to them (a way's sent_by that holds): they expect the hero
    romance: str = ""  # where a romance with the hero stands, in words (party.md, 10): never a number
    # what the speaker's place has heard of the hero (news-and-reputation.md, 7): level, traits, hearsay; never a number
    heard_of_hero: dict[str, Any] = field(default_factory=dict)
    coins: tuple[Any, ...] = ()  # the world's money (world-economy.md, 3), read in the line; none: gold, silver, copper
    # A conversation the hero joins (ambient-talk.md, 6): what was being said, as far as the speaker knows it, and
    # the other speaker's two parts for their one added line (``rules/ambient_talk.joining``).
    joining: dict[str, Any] = field(default_factory=dict)
    # Asked what they want from life (npc-lives.md, section 8): code's answer in words, or that they keep it to
    # themselves, or are content; and what telling it changes. ``now`` is code's line of what they do now (section 7).
    aspiration: str = ""
    aspiration_word: str = ""
    aspiration_changes: tuple[StateChange, ...] = ()
    powers_asked_about: tuple[dict[str, Any], ...] = ()  # what they know of where each can be found (powers.md, 9)
    records_asked_about: tuple[dict[str, Any], ...] = ()  # what they tell of a record a ward holds (powers.md, 10)
    power_changes: tuple[StateChange, ...] = ()
    powers_in_their_places: str = ""  # that a trail led back to the hero, for an owner who has followed it (powers.md, 9)
    now: str = ""
    # A deep quest asked about (deep-quests.md, section 2): how they take the question or the hero's idea when nothing
    # comes of it, what taking a loose end up changes, and what the log says of it.
    on_the_question: str = ""
    question_changes: tuple[StateChange, ...] = ()
    question_lines: tuple[str, ...] = ()

    def context(self) -> dict[str, Any]:
        """The plan as the line's writer is told it. The speaker's secrets are not in it: the model cannot say what it
        never sees, so the line can be shown as it is written (roadmap §7 Q-12); ``line_keeps_the_plan`` still checks
        the written line against them."""
        return {key: value for key, value in {
            "speaker": self.speaker_name, "who_they_are": dict(self.person),
            **({"what_has_become_of_them": self.changed} if self.changed else {}), "stance": self.stance,
            "voice": self.voice, "role": self.role,
            "hero": dict(self.hero),
            "brushes_the_hero_off": self.brushed,
            **({"right_now": self.right_now} if self.right_now else {}),
            **({"how_the_hero_came_across": self.came_across} if self.came_across else {}),
            **({"expects_the_hero_sent_by": list(self.sent_by)} if self.sent_by else {}),
            **({"between_them_and_the_hero": self.romance} if self.romance else {}),
            **({"has_heard_of_the_hero": dict(self.heard_of_hero)} if self.heard_of_hero else {}),
            "wants_first": [dict(row) for row in self.asking], "will_not_tell": list(self.refusing),
            **({"hero_speaks_of_what_they_never_told": True} if self.untold else {}),
            "gives_for_what_was_met": list(self.granted),
            "personality": list(self.personality), "goals": list(self.goals), "background": self.background,
            **({"now": self.now} if self.now else {}),
            **({"on_what_the_hero_asks": self.on_the_question} if self.on_the_question else {}),
            **({"asked_what_they_want_from_life": self.aspiration} if self.aspiration else {}),
            **({"powers_asked_about": list(self.powers_asked_about)} if self.powers_asked_about else {}),
            **({"records_asked_about": list(self.records_asked_about)} if self.records_asked_about else {}),
            **({"knows_of_the_heros_powers": self.powers_in_their_places} if self.powers_in_their_places else {}),
            **({"how_they_take_your_word_on_what_they_want": self.aspiration_word} if self.aspiration_word else {}),
            "may_reveal": list(self.reveals), "news_to_tell": list(self.news), "weather_ahead": self.weather,
            "keeps_back_until_trusted": self.held_back, "offers_quest": self.quest_offer,
            "heros_quests": [dict(quest) for quest in self.hero_quests],
            "what_these_words_do": [dict(step) for step in self.settled_now],
            "common_knowledge": [dict(known) for known in self.common_knowledge],
            "wares": list(self.wares), "past_trades_with_hero": list(self.dealings),
            "remembers_of_hero": list(self.remembers), "memory_subjects": dict(self.memory_subjects),
            "joining_talk": {key: self.joining[key] for key in ("with", "talking_of", "their_own", "heard_here")
                             if self.joining.get(key)},
            "also_may_add": {key: value for key, value in dict(self.joining.get("also") or {}).items()
                             if key != "speaker_id" and value},
        }.items() if value}

    def fallback_line(self) -> str:
        """A true line from the plan alone, for when the model cannot write one."""
        if self.quest_offer:
            objective = self.quest_offer.get("objective")
            return (f"There is something you could do: {self.quest_offer.get('title')}."
                    + (f" {objective}." if objective else ""))
        if self.reveals:
            return self.reveals[0]
        if self.news:
            return f"Word is, {in_sentence(self.news[0])}"
        if self.weather:
            return self.weather
        if self.wares:
            return self.wares_line()
        if self.for_a_price:
            return f"I could tell you {self.for_a_price[0]}."
        return ""

    def wares_line(self) -> str:
        """The speaker's wares and their prices, as the game has them (the plan's own line, when the model cannot
        be reached); empty when none were asked about."""
        return f"I have {', '.join(self.wares)}." if self.wares else ""

    def fallback_beat(self) -> str:
        return f"{self.speaker_name} considers the question and says nothing useful."




def _stem(word: str) -> str:
    """``rooms`` and ``room`` are one word to a buyer."""
    return word[:-1] if word.endswith("s") and len(word) > 3 else word


def _trust(simulation: Mapping[str, Any], npc_id: str) -> int:
    """Their trust in whoever they take the hero for (stealth-and-intrigue.md, 7): a member's is their bond, the same
    one number (party.md, 2)."""
    return _disposition.trust_met(simulation, npc_id)


def _facts(world: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    for entry in _l(world.get("knowledge")):
        if _s(_d(entry).get("npc_id")) == npc_id:
            return [_d(fact) for fact in _l(_d(entry).get("facts"))]
    return []


def facts_of(simulation: Mapping[str, Any], npc_id: str, topics: Sequence[str] | None = None,
             opening: frozenset[tuple[str, str]] = frozenset()) -> list[dict[str, Any]]:
    """What a person knows: the world's facts of theirs, and what they can tell of the hero's deep quests
    (``rules/quest/asking.py``). With ``topics``, only what a line about them asks for."""
    found = [*_facts(_d(_sections.world_model_of(simulation)), npc_id), *_asking.clue_facts(simulation, npc_id, opening)]
    if topics is None:
        return found
    about = {*topics, *_asking.asked(simulation, npc_id, frozenset(topics)).facts}
    return [fact for fact in found if _s(fact.get("fact_id")) in about]


def _price_text(price: Mapping[str, Any]) -> str:
    return ", ".join(f"{int(price.get(coin) or 0)} {coin}" for coin in ("gold", "silver", "copper")
                     if int(price.get(coin) or 0)) or "a price"


def _goal_id(goal: Mapping[str, Any]) -> str:
    return f"goal:{_s(goal.get('goal_id'))}" if _s(goal.get("goal_id")) else ""


def _goals(simulation: Mapping[str, Any], npc_id: str, topics: frozenset[str]) -> list[dict[str, Any]]:
    """What the speaker is after (the world's routines author it, routines.md): the goals the line asks about first,
    then the most pressing. A story's opposition does not say what it is after, nor anyone a marked aspiration the
    hero hasn't learned of (``aspirations.view.goals_told``)."""
    from app.apps.rpg.rules.aspirations.view import goals_told

    goals = [goal for goal in goals_told(simulation, npc_id) if _s(goal.get("summary"))]
    return sorted(goals, key=lambda goal: (_goal_id(goal) not in topics, -int(goal.get("priority") or 1)))


def _stemmed(words: set[str]) -> set[str]:
    return words | {_stem(word) for word in words}


def _goal_topics(goal: Mapping[str, Any]) -> set[str]:
    """What a goal is about, by its author's topics (its summary's words where it names none): what a quest answering
    it shares with it (two authored texts compared; no line of the player's)."""
    topics = {_s(topic).casefold() for topic in _l(goal.get("topics")) if _s(topic)}
    return _stemmed(topics) if topics else _goal_words(goal)


def _goal_words(goal: Mapping[str, Any]) -> set[str]:
    return _stemmed({_s(topic).casefold() for topic in _l(goal.get("topics"))} | _words(_s(goal.get("summary"))))


def common_knowledge(world: Mapping[str, Any], topics: tuple[str, ...], speaker_id: str, *,
                     simulation: Mapping[str, Any] | None = None) -> tuple[dict[str, Any], ...]:
    """What anyone here may know of the places, groups, people and things the line asks about: a place's own
    description and who lives there; a person's calling and where they are found (the playtest: Liora, asked about the
    Moonroot Ruins, knew "not much beyond the name"); a thing's kind and what it does. Never a secret: only what the
    world states openly."""
    places, people, groups = _d(world.get("locations")), _d(world.get("npcs")), _d(world.get("groups"))
    things = {_s(_d(row).get("id")): _d(row) for row in _l(world.get("items")) if _s(_d(row).get("id"))}
    known: list[dict[str, Any]] = []

    def work(npc_id: str) -> str:  # what their work is now, a new job's included (undertakings.md, section 3)
        return role_of(simulation, npc_id) if simulation is not None else _s(_d(people.get(npc_id)).get("role"))

    for topic in topics:
        if topic in places:
            place = _d(places[topic])
            living = [f"{_s(_d(person).get('name'))}, {work(str(npc))}".strip(", ")
                      for npc, person in people.items() if _s(_d(person).get("location_id")) == topic]
            is_now = _s(place.get("description"))
            if simulation is not None:  # with how it stands, as this person knows it (building-and-places.md, 3.1)
                is_now = _place_as_told(simulation, speaker_id, topic, is_now)
            known.append({"place": _s(place.get("name")), "is": is_now,
                          **({"who_is_there": living[:4]} if living else {})})
        elif topic in groups and _s(_d(groups[topic]).get("summary")):  # a faction, a union, a network
            known.append({"group": _s(_d(groups[topic]).get("name")), "is": _s(_d(groups[topic]).get("summary"))})
        elif topic in people and topic != speaker_id:
            person = _d(people[topic])
            found = _s(_d(places.get(_s(person.get("location_id")))).get("name"))
            known.append({"person": _s(person.get("name")), "is": work(topic),
                          **({"found_at": found} if found else {})})
        elif topic in things:  # "could I sell my bread somewhere?", "what is the oathblade?" (M2, 2026-10-31)
            thing = things[topic]
            known.append({"thing": _s(thing.get("name")), "is": _s(thing.get("type")),
                          **({"does": _s(thing.get("effect"))} if _s(thing.get("effect")) else {})})
    return tuple(known[:3])


def _by_road(world: Mapping[str, Any], start: str) -> list[str]:
    """The world's places, nearest first by its roads from ``start`` (then those no road reaches)."""
    neighbours: dict[str, list[str]] = {}
    for route in _l(world.get("routes")):
        origin, target = _s(_d(route).get("from")), _s(_d(route).get("to"))
        neighbours.setdefault(origin, []).append(target)
        neighbours.setdefault(target, []).append(origin)
    order, queue = [start], [start]
    while queue:
        for place in neighbours.get(queue.pop(0), ()):
            if place not in order:
                order.append(place)
                queue.append(place)
    return [*order[1:], *(place for place in _d(world.get("locations")) if place not in order)]


def _charged(simulation: Mapping[str, Any], world: Mapping[str, Any], speaker_id: str, here: str,
             offer: Mapping[str, Any]) -> str:
    """An offer's price as the trade rule would charge it now (the playtest: Brindle said a potion was 3 silver, and
    the roads' fifth made it 3 silver 6 copper at the counter)."""
    provider = _d(_d(world.get("providers")).get(speaker_id)) or {"provider_id": speaker_id, "location_id": here}
    return coins(price_of(simulation, provider, offer)[0], simulation)


def _step_places(simulation: Mapping[str, Any], world: Mapping[str, Any], quest: Mapping[str, Any]) -> list[str]:
    """Where a quest of steps goes on now: the places its stage's ways send the hero to (a place to reach, where the
    one to talk to is at this hour, the quest's own places for a creature), "here" for the hero's own place (the
    playtest: a quest's unvisited places said "come to Valecourt" to a hero standing in it)."""
    from app.apps.rpg.rules.quest.progress import ANYONE, hero_ways

    steps = [_d(step) for step in _l(quest.get("steps"))]
    stage = int(_d(quest.get("progress")).get("stage") or 0)
    if stage >= len(steps):
        return []
    from app.apps.rpg.rules.intrigue.captives import unknown_place

    places, people, hero = _d(world.get("locations")), _d(world.get("npcs")), routines.hero_location(simulation)
    unknown = unknown_place(simulation)  # carried off: a step about them has no place (stealth-and-intrigue.md, 15)
    found: list[str] = []
    now = routines.whereabouts(simulation, routines.clock(simulation))
    for _, way, _told in hero_ways(simulation, steps[stage]):
        for condition in way:
            if unknown & {_s(condition.get(key)) for key in ("talk", "companion", "target", "freed")}:
                continue
            if condition.get("reach"):
                found.append(_s(condition["reach"]))
            elif condition.get("talk"):
                where = now.get(_s(condition["talk"]))
                found.append(where.location_id if where else _s(_d(people.get(_s(condition["talk"]))).get("location_id")))
            elif condition.get("defeat"):
                found.extend(_s(place) for place in _l(quest.get("locations")))
            elif condition.get("companion") and _s(condition["companion"]) != ANYONE:
                found.append(_s(_d(people.get(_s(condition["companion"]))).get("location_id")))
            elif condition.get("freed"):  # the hero knows where they are held
                where = now.get(_s(condition["freed"]))
                found.append(where.location_id if where else "")
            elif (condition.get("give") or condition.get("guise")) and condition.get("target"):  # where to find them
                where = now.get(_s(condition["target"]))
                found.append(where.location_id if where else _s(_d(people.get(_s(condition["target"]))).get("location_id")))
    return list(dict.fromkeys("here" if place == hero else _s(_d(places.get(place)).get("name")) or place
                              for place in found if place))


def _settled_now(simulation: Mapping[str, Any], speaker_id: str,
                 step: str) -> tuple[tuple[dict[str, Any], ...], tuple[str, ...]]:
    """The quest steps the line to the speaker does, judged by the quest rules as if it were said, with the step its
    reading answers (EV-3; the playtest: told what should become of the engine, the princess asked to be told it at
    the engine); and the secrets of the speaker's that the line brings out (a story's reveal, dynamic-quests.md, 4)."""
    from app.apps.rpg.foundation.state.changes import SecretRevealed
    from app.apps.rpg.rules.quest.progress import quest_progress

    changes, _ = quest_progress(simulation, [DialogueExchanged(npc_id=speaker_id, step=step)], lambda quest: ([], ""))
    quests = {_s(_d(row).get("quest_id") or _d(row).get("id")): _d(row)
              for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    done = {change.quest_id for change in changes if isinstance(change, QuestStatusChanged) and change.status == "completed"}
    settled = []
    for change in changes:
        if not isinstance(change, QuestStepCompleted):
            continue
        quest = quests.get(change.quest_id, {})
        steps = [_d(step) for step in _l(quest.get("steps"))]
        did = _s(steps[change.stage - 1].get("summary")) if 0 < change.stage <= len(steps) else ""
        settled.append({"quest": _s(quest.get("title")), "done": did,
                        **({"quest_complete": True} if change.quest_id in done and not change.next_objective
                           else {"next": change.next_objective} if change.next_objective else {})})
    revealed = tuple(change.secret for change in changes if isinstance(change, SecretRevealed) and change.npc_id == speaker_id)
    return tuple(settled), revealed


def _hero_quests(simulation: Mapping[str, Any], world: Mapping[str, Any], speaker_id: str) -> tuple[dict[str, Any], ...]:
    """The hero's quests the speaker is part of (one they gave, one whose step now names them, or any, for someone
    travelling with the hero), each with where the game says it goes on: the places it has not
    reached yet. A line then points there rather than inventing an errand the game does not have (the playtest: asked
    how to mend the phone, Brindle wanted "aether-coil wire"; the quest goes on at the Moonroot Ruins)."""
    from app.apps.rpg.rules.intrigue.rows import same_one

    companions = {_s(_d(row).get("npc_id")) for row in
                  _l(_d(_sections.party_state_of(_d(_sections.player_state_of(simulation)))).get("companions"))}
    places = _d(world.get("locations"))
    found: list[dict[str, Any]] = []
    for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests")):
        quest = _d(quest)
        if quest.get("status") not in {"active", "inactive", "completed"}:
            continue
        if _layered(quest):  # its open question, and never where an answer is (deep-quests.md, 6)
            if speaker_id in companions or _s(quest.get("giver_id") or quest.get("offered_by")) == speaker_id:
                found.append({"title": _s(quest.get("title")), **(
                    {"done": True} if quest.get("status") == "completed" else {"trying_to_find_out": _asking.open_question(quest)})})
            continue
        locations = [_s(place) for place in _l(quest.get("locations"))]
        # Only a quest they are part of: theirs, one whose step now names them, or any for a companion (real-people.md,
        # 4: an inspector who never met the hero knew their errand).
        if not (speaker_id in companions or _s(quest.get("giver_id") or quest.get("offered_by")) == speaker_id
                or _names_in_step(simulation, quest, speaker_id)) or not same_one(simulation, speaker_id, quest):
            continue
        if quest.get("status") == "completed":  # done: a line does not send the hero back to it
            found.append({"title": _s(quest.get("title")), "done": True})
            continue
        visited = {_s(place) for place in _l(quest.get("visited_locations"))}
        ahead = (_step_places(simulation, world, quest) if _l(quest.get("steps"))
                 else [_s(_d(places.get(place)).get("name")) or place for place in locations if place not in visited])
        if not ahead and _DEFEAT.search(_s(quest.get("objective")).casefold()):
            # A creature to defeat, at no place of its own: where the world's creatures are met (encounters.md).
            ahead = [_s(_d(places.get(place_id)).get("name")) or place_id
                     for place_id in _by_road(world, routines.hero_location(simulation))
                     if routines.is_wild(simulation, place_id)][:2]
        found.append({"title": _s(quest.get("title")), "objective": _s(quest.get("objective")),
                      **({"goes_on_at": ahead} if ahead else {})})
    return tuple(found[:3])


def _names_in_step(simulation: Mapping[str, Any], quest: Mapping[str, Any], speaker_id: str) -> bool:
    """Whether a way of the quest's current step, open to the hero, names ``speaker_id`` (whom to talk to, give to, have along)."""
    from app.apps.rpg.rules.quest.progress import hero_ways

    steps = [_d(step) for step in _l(quest.get("steps"))]
    stage = int(_d(quest.get("progress")).get("stage") or 0)
    if stage >= len(steps):
        return False
    return any(speaker_id in {_s(value) for key, value in condition.items() if key in {"talk", "give", "target",
                                                                                       "companion", "regard", "freed"}}
               for _, way, _told in hero_ways(simulation, steps[stage]) for condition in way)


def offerable(simulation: Mapping[str, Any], world: Mapping[str, Any], npc: Mapping[str, Any],
               speaker_id: str) -> list[dict[str, Any]]:
    """The quests the speaker may offer: theirs, or one no one gives at their place or, from someone whose work is
    handing out work, anywhere; the log's on offer and the world's not in it yet; never one the world's facts close."""
    here = _s(npc.get("location_id"))
    hands_out_work = bool(_GIVES_WORK.search(role_of(simulation, speaker_id).casefold()))
    logged = [_d(quest) for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]
    in_log = {_s(quest.get("quest_id") or quest.get("id")) for quest in logged}
    from app.apps.rpg.rules.party.stories import reserved

    owned = reserved(simulation)  # someone's own story: theirs to ask, at friend (party.md, 7)
    unlogged = [{**_d(row), "status": "available"} for quest_id, row in _d(world.get("quests")).items()
                if quest_id not in in_log and quest_id not in owned]
    found = []
    for quest in [*logged, *unlogged]:
        if not quest_open(simulation, quest):  # its facts close it to the hero (rules/consequences.py)
            continue
        places = [_s(place) for place in _l(quest.get("locations"))]
        giver = _s(quest.get("giver_id") or quest.get("offered_by"))
        if quest.get("status") == "available" and (giver == speaker_id or (not giver and (here in places
                                                                                          or hands_out_work))):
            found.append(quest)
    return found


def offer_key(offer: Mapping[str, Any]) -> str:
    """How a line names one of a speaker's wares as a topic: its offer id, else its label."""
    return _s(offer.get("offer_id")) or _s(offer.get("label"))


def speaker_topics(simulation: Mapping[str, Any], speaker_id: str) -> list[tuple[str, str]]:
    """What a line may ask ``speaker_id`` about, as the reading is told it: (topic id, what it is about). Work, their
    wares, each fact they know and would ever share (by its topics, never its text), their goals and the quests they
    may offer. None is secret. Places, groups and people the world names are topics too, by their ids."""
    world = _d(_sections.world_model_of(simulation))
    npc = {**_d(_d(_sections.npc_index_of(simulation)).get(speaker_id)), **_d(_d(world.get("npcs")).get(speaker_id))}
    if not npc:
        return []
    found = [(WORK, "work, a job, a task, help they need"),
             (ASPIRATION, "what they want from life, what they hope for in the long run")]
    from app.apps.rpg.rules.aspirations.view import known

    if known(simulation, speaker_id):
        found += [(URGE, "urging them on in what they want from life"),
                  (DISSUADE, "talking them out of what they want from life")]
    from app.apps.rpg.rules.powers import wards
    from app.apps.rpg.rules.powers.learning import topics as powers_to_find

    found += powers_to_find(simulation, speaker_id)
    found += wards.topics(simulation, speaker_id)
    if news_here(simulation, routines.hero_location(simulation)):
        found.append((NEWS, "news, rumours, what is going about"))
    if _local_sky(simulation, speaker_id, npc):
        found.append((WEATHER, "the weather, what the sky will do"))
    if _l(_d(world.get("offers")).get(speaker_id)):
        found.append((WARES, "what they sell, and its prices"))
        found += [(offer_key(_d(offer)), f"the price of {_s(_d(offer).get('label'))}")
                  for offer in _l(_d(world.get("offers")).get(speaker_id)) if offer_key(_d(offer))]
    from app.apps.rpg.rules.intrigue.overhearing import never_told

    overheard = never_told(simulation, speaker_id)  # what they would never tell can be put to them once it was heard
    for fact in facts_of(simulation, speaker_id):
        if _s(fact.get("fact_id")) and ((_s(fact.get("shares")) or "freely") != "never" or fact.get("pressed") is True
                                        or _s(fact.get("fact_id")) in overheard):
            found.append((_s(fact.get("fact_id")), ", ".join(_s(topic) for topic in _l(fact.get("topics"))) or "news"))
    from app.apps.rpg.rules.quest.asking import topics as quest_topics

    found += quest_topics(simulation)  # the hero's open questions, and what never added up (deep-quests.md, 2)
    found += [(_goal_id(goal), _s(goal.get("summary"))) for goal in _goals(simulation, speaker_id, frozenset())
              if _goal_id(goal)]
    found += [(_s(quest.get("quest_id") or quest.get("id")), _s(quest.get("title")))
              for quest in offerable(simulation, world, npc, speaker_id)]
    from app.apps.rpg.rules.dialogue.asks import unresolved_ask
    from app.apps.rpg.rules.party.join import RECRUIT_SUBJECT

    if unresolved_ask(simulation, speaker_id, RECRUIT_SUBJECT).get("status") == "open":  # a check the card aims at it
        found.append((RECRUIT_SUBJECT, "joining the hero's party, on the terms they asked"))
    return found


def _local_sky(simulation: Mapping[str, Any], speaker_id: str, npc: Mapping[str, Any]) -> str:
    """The region whose weather ``speaker_id`` knows as a local: the hero's, when they live in it and do not travel
    with the hero, and it has a sky; else empty. A stranger met on the road, or one who roams, lives nowhere
    (``routines.is_wild``)."""
    from app.apps.rpg.rules import weather
    from app.apps.rpg.rules.party.members import all_members

    home = _s(npc.get("location_id"))
    if not home or npc.get("stranger") or npc.get("roams") is True:
        return ""
    if speaker_id in {_s(row.get("npc_id")) for row in all_members(simulation)}:
        return ""
    region = weather.region_of(simulation, weather.hero_place(simulation))
    if weather.region_of(simulation, home) != region or weather.climate_of(simulation, region) == weather.CONTROLLED:
        return ""
    return region


def _weather_ahead(simulation: Mapping[str, Any], speaker_id: str, npc: Mapping[str, Any]) -> str:
    """What a local says the weather will do: a good reading's words, with no roll (Q-275)."""
    from app.apps.rpg.rules import forecast, weather

    region = _local_sky(simulation, speaker_id, npc)
    return forecast.told(simulation, region, weather.now(simulation)) if region else ""


def stance_toward_hero(simulation: Mapping[str, Any], npc_id: str) -> str:
    """How ``npc_id`` takes whoever they take the hero for: "friendly", "neutral" or "wary", from their own trust and
    the standing of the group they answer for (EV-1). Their line's writer is told it; their card shows the hero's own
    (``intrigue/esteem.shown_to_hero``)."""
    from app.apps.rpg.rules.intrigue.esteem import standing_met

    return stance_of(_trust(simulation, npc_id), standing_met(simulation, npc_id))


def stance_of(trust: int, group: tuple[str, int] | None) -> str:
    """The stance of ``trust`` and of the group they answer for with its standing (EV-1)."""
    stance = "friendly" if trust >= FRIENDLY_TRUST else "wary" if trust < 0 else "neutral"
    if group is not None and standing_band(group[1]) in {"wary", "hostile"} and stance != "wary":
        return "wary"
    if group is not None and standing_band(group[1]) in {"respected", "trusted"} and stance == "neutral":
        return "friendly"
    return stance


def build_plan(simulation: Mapping[str, Any], speaker_id: str, text: str, *, topics: tuple[str, ...] = (),
               step: str = "", hero: Mapping[str, str] | None = None, revision: int = 0,
               manner: str = "") -> DialoguePlan | None:
    """The plan for ``speaker_id``'s answer to the line ``text`` (the writer answers it; it is read here only for the
    hero's name, Q-128), to the ``hero`` (their name, kept only when the speaker knows or now hears it, and pronouns): what it asks about is its reading's ``topics``, and ``step`` the quest
    step it answers (EV-3); ``None`` when the world does not know them: a person has a name, and an id is not one."""
    world = _d(_sections.world_model_of(simulation))
    npc = {**_d(_d(_sections.npc_index_of(simulation)).get(speaker_id)), **_d(_d(world.get("npcs")).get(speaker_id))}
    name = _s(npc.get("name"))
    if not name:
        return None
    asked = frozenset(topics)
    stance = stance_toward_hero(simulation, speaker_id)
    from app.apps.rpg.rules.intrigue.overhearing import never_told

    overheard, untold = never_told(simulation, speaker_id), False  # of theirs, and whether the hero speaks of it now
    known = set(_l(_d(_d(simulation.get("dialogue")).get("known_facts")).get(speaker_id))) - overheard
    reveals, revealed_ids, priced, held = [], [], [], 0
    landed = _disposition.manner_landed(simulation, speaker_id, manner)  # the line's manner, counted once today
    terms = _Terms(simulation, speaker_id, revision, landing=landed.points if landed else 0)
    from app.apps.rpg.rules.contracts import secrets_held

    # A profile names no secret of the person's or the world's (real-people.md, 1), filtered each time it is told.
    secrets_kept = [*(_s(secret) for secret in _l(npc.get("secrets")) if _s(secret).strip()),
                    *secrets_held(world.get("npcs"))]
    matter = _asking.asked(simulation, speaker_id, asked if not terms.brushed else frozenset())
    for fact in facts_of(simulation, speaker_id, opening=matter.opening):
        fact_id = _s(fact.get("fact_id"))
        if fact_id in terms.granted_ids:  # given for an ask met, whatever the line is about
            reveals.append(_s(fact.get("text")))
            if fact_id not in known:
                revealed_ids.append(fact_id)
            continue
        if fact_id not in asked:
            continue
        said = terms.fact(fact)
        if said == "give":
            reveals.append(_s(fact.get("text")))
            if fact_id not in known:
                revealed_ids.append(fact_id)
        elif said == "held":
            held += 1
        untold = untold or (said != "give" and fact_id in overheard)
    told, told_ids, aside = _of_the_question(simulation, speaker_id, terms, matter, asked | set(revealed_ids))
    reveals += told
    revealed_ids += [fact_id for fact_id in told_ids if fact_id not in known]
    priced = [f"{row['about']} for {row['terms']}" for row in terms.asking]
    goals = _goals(simulation, speaker_id, asked)
    carried = terms.way(step)
    quest_offer: dict[str, str] = {}
    new_quests: dict[str, dict[str, Any]] = {}  # an offered quest the log does not have yet, with its row
    here = _s(npc.get("location_id"))
    on_offer = offerable(simulation, world, npc, speaker_id)
    in_log = {_s(_d(quest).get("quest_id") or _d(quest).get("id"))
              for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    named = [quest for quest in on_offer if _s(quest.get("quest_id") or quest.get("id")) in asked]
    asked_goals = [goal for goal in goals if _goal_id(goal) in asked]
    quest = named[0] if named else None
    if quest is None and (WORK in asked or asked_goals):
        # Asked for work, or about what they are after: their own quest first, then one answering the goal they are
        # most after (routines.md); a finale is offered only when asked about by name (a newcomer was offered the
        # Hollow Meridian for work in general).
        pressing = _goal_topics(asked_goals[0] if asked_goals else goals[0]) if goals else set()
        pool = [row for row in on_offer if _s(row.get("tier")) != "finale"]

        def fit(row: Mapping[str, Any]) -> tuple[int, int]:
            steps = " ".join(_s(_d(step).get("summary")) for step in _l(row.get("steps")))
            words = _stemmed(_words(f"{_s(row.get('title'))} {_s(row.get('objective'))} {steps}"))
            return (_s(row.get("giver_id") or row.get("offered_by")) == speaker_id, len(words & pressing))

        if pool and (WORK in asked or any(fit(row)[1] for row in pool)):
            quest = max(pool, key=fit)
    if terms.brushed:  # a conversation ended for the day: no new offer (real-people.md, 4)
        quest = None
    if quest is not None:
        quest_id = _s(quest.get("quest_id") or quest.get("id"))
        quest_offer = {"quest_id": quest_id, "title": _s(quest.get("title")), "objective": _s(quest.get("objective"))}
        if quest_id not in in_log:
            new_quests[quest_id] = quest
    hero_quests = _hero_quests(simulation, world, speaker_id)
    common = common_knowledge(world, topics, speaker_id, simulation=simulation)
    settled, revealed = _settled_now(simulation, speaker_id, carried)
    on_sale: list[dict[str, Any]] = []
    offers = [_d(offer) for offer in _l(_d(world.get("offers")).get(speaker_id))
              if _s(_d(offer).get("label")) and stock_left(simulation, _d(offer)) != 0]
    wanted = [offer for offer in offers if offer_key(offer) in asked]
    if wanted or WARES in asked:  # asked about some of them ("what does a room cost"), those; else all of them
        on_sale = wanted or offers
    # A story's keeper says its truth in their own voice on the line that brings it out (dynamic-quests.md, 4).
    secrets = tuple(_s(secret) for secret in _l(npc.get("secrets")) if _s(secret).strip() and _s(secret) not in revealed)
    reveals.extend(secret for secret in revealed if secret not in reveals)
    sayable_news = [row for row in news_here(simulation, routines.hero_location(simulation))
                    if not _names_a_secret(_s(row.get("text")), secrets)] if NEWS in asked else []
    heard, news = tell(simulation, sayable_news if not terms.brushed else [], source=speaker_id)
    # What the writer is told leaves out whatever repeats a secret (an author's description or goal may), so the
    # model never sees one and the line can be shown as it is written (Q-12).
    from app.apps.rpg.rules.aspirations.view import text_goals

    goal_texts = dict.fromkeys([*(_s(goal.get("summary")) for goal in goals),
                                *text_goals(simulation, speaker_id, npc.get("goals"))])
    background = sayable(_s(npc.get("description")), secrets)
    aspiration, aspiration_changes = _aspiration(simulation, speaker_id, asked, terms.brushed)
    aspiration_word, word_changes = _word(simulation, speaker_id, asked, terms.brushed)
    from app.apps.rpg.foundation.state import kinship as _kinship
    from app.apps.rpg.rules.aspirations.view import now_line
    from app.apps.rpg.rules.character.telling import line as _changed
    from app.apps.rpg.rules.intrigue.gate import fooled
    from app.apps.rpg.rules.intrigue.rows import by_another
    from app.apps.rpg.rules.powers import wards
    from app.apps.rpg.rules.powers.learning import told_by
    from app.apps.rpg.rules.powers.trail import found_out

    powers, power_changes = told_by(simulation, speaker_id, () if terms.brushed else topics)
    records, record_changes = wards.told_by(simulation, speaker_id, () if terms.brushed else topics)

    return DialoguePlan(
        speaker_id=speaker_id, speaker_name=name, role=role_of(simulation, speaker_id), stance=stance,
        voice=_s(npc.get("speech_style")), personality=tuple(_s(trait) for trait in _l(npc.get("personality"))),
        goals=tuple(goal for goal in goal_texts if goal and not _names_a_secret(goal, secrets)),
        background=background,
        reveals=tuple(reveals), revealed_ids=tuple(revealed_ids), for_a_price=tuple(priced), held_back=held,
        secrets=secrets, quest_offer=quest_offer, offered_rows=new_quests, hero_quests=hero_quests,
        common_knowledge=by_another(simulation, speaker_id, common), settled_now=settled, hero=hero_as_known(simulation, speaker_id, hero or {}, text),
        unsaid_name=_unsaid_name(simulation, speaker_id, _s(_d(hero).get("name")), text),
        wares=tuple(f"{in_sentence(_s(offer.get('label')))} for {_charged(simulation, world, speaker_id, here, offer)}"
                    for offer in on_sale),
        ware_names=tuple(_s(offer.get("label")) for offer in on_sale),
        sells=tuple(_s(offer.get("label")) for offer in offers), dealings=dealings_with(simulation, speaker_id, met=True),
        remembers=recall(simulation, speaker_id, topics),
        memory_subjects=memory_subjects(simulation, speaker_id, topics, secrets),
        player_said=text, step=carried if settled else "",
        news=by_another(simulation, speaker_id, tuple(news)), heard=tuple(heard),
        weather=_weather_ahead(simulation, speaker_id, npc) if WEATHER in asked and not terms.brushed else "",
        person=_profiles.told(simulation, speaker_id, secrets_kept),
        changed=by_another(simulation, speaker_id, _changed(simulation, speaker_id, secrets_kept)), asking=tuple(terms.asking),
        refusing=tuple(terms.refusing), withheld=tuple(terms.withheld), untold=untold, granted=tuple(terms.granted),
        ask_changes=tuple(terms.changes), brushed=terms.brushed,
        landed=(landed,) if landed else (),
        came_across=f"{landed.manner}, and it {'pleased' if landed.points > 0 else 'put off'} them" if landed else "",
        right_now="" if terms.brushed else _disposition.state_of_mind(simulation, speaker_id),
        sent_by=_senders(simulation, speaker_id),
        romance=_romance_told(simulation, speaker_id),
        heard_of_hero=_heard_of_hero(simulation, speaker_id),
        coins=_currency.units(_sections.world_model_of(simulation)),
        aspiration=aspiration, aspiration_word=aspiration_word,
        on_the_question=aside, question_changes=matter.changes, question_lines=matter.lines,
        aspiration_changes=(*aspiration_changes, *word_changes),
        powers_asked_about=tuple(powers), records_asked_about=tuple(records),
        power_changes=(*power_changes, *record_changes),
        powers_in_their_places="" if fooled(simulation, speaker_id) else found_out(simulation, speaker_id),
        now=now_line(simulation, speaker_id, _kinship.today(simulation)),
    )


def _of_the_question(simulation: Mapping[str, Any], speaker_id: str, terms: "_Terms", matter: "_asking.Asked",
                     done: set[str] | frozenset[str]) -> tuple[list[str], list[str], str]:
    """The hero's question asked of a person, or their own idea of its answer (deep-quests.md, 2): the first thing of
    theirs they would tell; asked and not told, the first they want something for; and how they take it when nothing
    of it comes out: an idea is never said to be right or wrong, and what they keep back is never named."""
    facts = {_s(fact.get("fact_id")): fact for fact in facts_of(simulation, speaker_id, opening=matter.opening)}
    mine = [facts[fact_id] for fact_id in matter.facts if fact_id in facts]
    if set(matter.facts) & set(done):  # the line already asks for one of them by what it is about
        return [], [], ""
    decided = [(fact, _disposition.decide(simulation, speaker_id, _disposition.fact_subject(simulation, speaker_id, fact),
                                          landing=terms.landing)) for fact in mine]
    first = next((fact for fact, decision in decided if decision.answer in {"give", "grant"}), None)
    if first is None and not matter.theory:
        first = next((fact for fact, decision in decided if decision.answer == "ask"), None)
    if first is not None and terms.fact(first) == "give":
        return [_s(first.get("text"))], [_s(first.get("fact_id"))], ""
    terms.withheld.extend(_s(fact.get("text")) for fact in mine)
    if matter.knows and first is None:
        return [], [], matter.aside
    if matter.theory and not matter.knows:
        return [], [], "the hero tells them what they think happened; they don't know whether it is so"
    return [], [], ""


def _aspiration(simulation: Mapping[str, Any], speaker_id: str, asked: frozenset[str], brushed: bool
                ) -> tuple[str, list[StateChange]]:
    """Asked what they want from life: code decides whether they say, and what (npc-lives.md, section 8)."""
    if ASPIRATION not in asked or brushed:
        return "", []
    from app.apps.rpg.foundation.state import kinship as _kinship
    from app.apps.rpg.rules.aspirations import nature, view

    said, changes = view.told_changes(simulation, speaker_id, _kinship.today(simulation))
    if said:
        return said, changes
    wish = nature.aspiration_of(simulation, speaker_id)
    if wish and wish.get("state") not in ("reached", "given_up", "unfulfilled") and not view.tells(
            simulation, speaker_id, wish):
        return "they would rather keep that to themselves for now", []
    return "nothing in particular: they are content with their life as it is", []


def _word(simulation: Mapping[str, Any], speaker_id: str, asked: frozenset[str], brushed: bool
          ) -> tuple[str, list[StateChange]]:
    """The hero urges them on in what they want, or talks them out of it: code decides how they take it."""
    if brushed or not ({URGE, DISSUADE} & asked) or {URGE, DISSUADE} <= asked:
        return "", []
    from app.apps.rpg.foundation.state import kinship as _kinship
    from app.apps.rpg.rules.aspirations import turns

    return turns.word(simulation, speaker_id, turns.ENCOURAGE if URGE in asked else turns.DISCOURAGE,
                      _kinship.today(simulation))


def _heard_of_hero(simulation: Mapping[str, Any], speaker_id: str) -> dict[str, Any]:
    """What the speaker's place has heard of the hero (news-and-reputation.md, 6 and 7), as hearsay."""
    from app.apps.rpg.rules.intrigue.fame import met
    from app.apps.rpg.rules.word.reputation import heard_here

    return heard_here(simulation, speaker_id, whose=met(simulation, speaker_id))


def _romance_told(simulation: Mapping[str, Any], speaker_id: str) -> str:
    from app.apps.rpg.rules.intrigue.gate import fooled
    from app.apps.rpg.rules.party.romance import told

    return "" if fooled(simulation, speaker_id) else told(simulation, speaker_id)


def _senders(simulation: Mapping[str, Any], speaker_id: str) -> tuple[str, ...]:
    """Who sent the hero to the speaker: the sender of each of their open ways whose ``sent_by`` holds (Q-143). They
    expect the hero and don't ask who they are; the ask and the price stand."""
    from app.apps.rpg.rules.intrigue.gate import fooled
    from app.apps.rpg.rules.quest.marks import open_ways, referred

    if fooled(simulation, speaker_id):
        return ()  # they expect the hero, not whoever they take the hero for
    names = [_asks.person_name(simulation, _s(way.marks.get("sent_by"))) for way in open_ways(simulation)
             if way.person == speaker_id and referred(way)]
    return tuple(dict.fromkeys(name for name in names if name))


class _Terms:
    """What a line's subjects cost the person (real-people.md, 2): each weighed fact and gated way settled by the order
    of a decision, the asks it makes, keeps, grants or closes, and the step the line carries."""

    def __init__(self, simulation: Mapping[str, Any], speaker_id: str, revision: int, *, landing: int = 0) -> None:
        from app.apps.rpg.foundation.state.changes import AskClosed, AskGranted

        self.simulation, self.speaker_id, self.revision = simulation, speaker_id, revision
        self.landing = landing  # the line's manner, counted in willingness on this line
        self.brushed = _disposition.conversation_ended(simulation, speaker_id)
        # Lapsed asks with them close as they are next read (the dialogue mechanic's), before anything is made.
        self.changes: list[StateChange] = [change for change in _asks.stale_for(simulation, speaker_id)
                                           if change.reason == "lapsed"]
        self.closed = {change.ask_id for change in self.changes}
        self.asking: list[dict[str, str]] = []
        self.refusing: list[str] = []
        self.withheld: list[str] = []
        self.granted: list[str] = []
        # Every met fact of theirs is granted on this line, oldest first (step 1 of the order).
        self.granted_ids: list[str] = []
        for row in self._owed():
            if row.get("kind") == "fact":
                self.granted_ids.append(_s(row.get("subject")))
                self.granted.append(_s(row.get("about")))
                self.changes.append(AskGranted(ask_id=_s(row.get("ask_id"))))
        self._closed_change = AskClosed

    def _owed(self) -> list[Mapping[str, Any]]:
        """The met asks they owe the one they take the hero for."""
        from app.apps.rpg.rules.intrigue.rows import same_one

        return [row for row in _asks.asks_to_grant(self.simulation, self.speaker_id)
                if same_one(self.simulation, self.speaker_id, row)]

    def _ask(self, subject: Any, decision: Any) -> None:
        held = dict(decision.ask)
        if held:
            self.asking.append({"about": subject.about, "terms": _asks.describe(held, self.simulation)})
            return
        made = _asks.made(self.simulation, self.speaker_id, subject, decision.terms, revision=self.revision)
        self.changes.extend(change for change in made if getattr(change, "ask_id", "") not in self.closed)
        self.asking.append({"about": subject.about, "terms": _asks.describe({"ways": decision.terms}, self.simulation)})

    def fact(self, fact: Mapping[str, Any]) -> str:
        """How the person answers a fact the line asks about: "give", "ask", "held" (until trusted), or "" (kept)."""
        subject = _disposition.fact_subject(self.simulation, self.speaker_id, fact)
        decision = _disposition.decide(self.simulation, self.speaker_id, subject, landing=self.landing)
        if decision.close_not_needed:
            self.changes.append(self._closed_change(ask_id=decision.close_not_needed, reason="not_needed"))
        if decision.answer in {"give", "grant"}:
            return "give"
        if decision.reason == "not_trusted_yet":
            return "held"
        if decision.answer == "ask":
            self._ask(subject, decision)
        elif decision.answer == "refuse" and decision.reason == "unwilling":
            self.refusing.append(subject.about)
        self.withheld.append(subject.text)
        return ""

    def way(self, step: str) -> str:
        """The step the line carries (section 2): the one the reading names, when the plan accepts it (ungated, they
        give, arranged, or met); else the longest-met way of theirs that would settle now; else none."""
        from app.apps.rpg.rules.intrigue.quests import takes_for_another
        from app.apps.rpg.rules.quest.marks import open_way

        if step and takes_for_another(self.simulation, self.speaker_id):
            way = open_way(self.simulation, step)
            if way is not None and _s(way.marks.get("joins")) == self.speaker_id:  # they don't come with a stranger
                self.refusing.append(_disposition.way_subject(self.simulation, way).about)
                step = ""
        if step:
            way = open_way(self.simulation, step)
            if way is None or not way.gated or way.person != self.speaker_id:
                if not _settled_now(self.simulation, self.speaker_id, step)[0]:
                    step = ""
                else:
                    return step
            else:
                subject = _disposition.way_subject(self.simulation, way)
                decision = _disposition.decide(self.simulation, self.speaker_id, subject, landing=self.landing)
                if decision.close_not_needed:
                    self.changes.append(self._closed_change(ask_id=decision.close_not_needed, reason="not_needed"))
                if decision.answer in {"give", "grant"} and _settled_now(self.simulation, self.speaker_id, step)[0]:
                    return step
                if decision.answer == "ask":
                    self._ask(subject, decision)
        for row in self._owed():
            if row.get("kind") == "way" and _settled_now(self.simulation, self.speaker_id, _s(row.get("subject")))[0]:
                return _s(row.get("subject"))
        return ""


def plan_changes(plan: DialoguePlan) -> list[StateChange]:
    """What the plan makes real before the commit: how the hero's manner landed, asks closed, made or granted
    (real-people.md, 2 and 4), what is now known, and what is offered."""
    changes: list[StateChange] = [*plan.landed, *plan.ask_changes]
    changes.extend(KnowledgeShared(npc_id=plan.speaker_id, fact_id=fact_id) for fact_id in plan.revealed_ids)
    changes.extend(plan.heard)
    changes.extend(plan.aspiration_changes)
    changes.extend(plan.question_changes)
    changes.extend(plan.power_changes)
    if plan.quest_offer.get("quest_id"):
        quest_id = plan.quest_offer["quest_id"]
        changes.append(QuestOffered(quest_id=quest_id, npc_id=plan.speaker_id,
                                    quest=dict(plan.offered_rows.get(quest_id) or {})))
    return changes






def _unsaid_name(simulation: Mapping[str, Any], speaker_id: str, name: str, text: str) -> str:
    from app.apps.rpg.rules.intrigue.seen_as import fooled
    from app.apps.rpg.rules.intrigue.reading import whom_of

    unsaid = fooled(simulation, speaker_id) or whom_of(simulation, speaker_id).knew  # who knows and lets nobody see it
    return name if name and unsaid and not names_the_hero(text, name) else ""


def line_keeps_the_plan(plan: DialoguePlan, line: str) -> bool:
    """The written line may be shown: it is not empty, and repeats none of the speaker's secrets and nothing they
    keep back (a weighed fact not given: real-people.md, 4)."""
    return bool(line.strip()) and not _names_a_secret(line, [*plan.secrets, *plan.withheld])


# A refusal to come down ("not one copper less", but not "why not ten silver?"): never a demand that only starts with
# "no" ("no nine silver, no talk"), though "not one copper, no matter how you ask" is still a refusal.
_NEGATED = re.compile(r"(?<!why )\b(?:not|nor|no|never)(?:\s+(?:a|one|single|even|so much as))*\s*$", re.IGNORECASE)
_DEMAND = re.compile(r"^(?:\s+coins?)?\s*[,;]?\s*(?:and\s+)?no\b(?!\s+(?:matter|more|less|doubt|way|chance|one))",
                     re.IGNORECASE)
def _runs(text: str, coins: tuple[Any, ...] = ()) -> list[tuple[int, int, int]]:
    """Each amount the text names in the world's coins, with where it starts and ends, in internal units: coins named
    one after another are one amount ("1 silver, 8 copper" is 18, never 8 on its own)."""
    return _currency.runs_in(tuple(coins) or _currency.MEDIEVAL, text)


def names_an_amount(text: str, coins: tuple[Any, ...] = ()) -> bool:
    """Whether the text names a coin amount ("two silver", "a copper"), not the metal ("a silver ring")."""
    return bool(_runs(text, coins))


def _amounts(texts: Sequence[str], coins: tuple[Any, ...] = ()) -> set[int]:
    """Every coin amount the texts name, in internal units, each whole ("1 gold, 2 silver" is 120)."""
    return {copper for text in texts for _, _, copper in _runs(text, coins)}


def line_names_a_wrong_price(plan: DialoguePlan, line: str, *, also: Sequence[str] = ()) -> bool:
    """Whether the line names a coin amount it may not, where a price is at stake (real-people.md, 4: "it names no
    coin amount but the ask's"; "no conditions of their own"): with something asked of the hero, wares, a priced
    fact, something refused or a brush-off. An amount in digits or words, with its coin, in copper ("12 silver" is "1
    gold, 2 silver"), stands when the plan gives it (all the writer was told). One only heard (the hero's line, or
    ``also``: the scene it is said in, an earlier answer included) stands beside a price the plan sets, so a line may
    turn the hero's offer down but neither take it nor repeat a price it once made up instead; and, where the plan
    sets no price (a refusal, a brush-off), it stands alone: "keep your ten silver". A refusal to come down ("not one
    copper less") names no price. A line that gives what an ask met bought, and prices nothing else, names no amount
    but one the plan gives: what was asked is paid, so the price heard before is not asked again."""
    granting = bool(plan.granted) and not (plan.asking or plan.wares or plan.for_a_price)
    if not (granting or plan.asking or plan.wares or plan.for_a_price or plan.refusing or plan.brushed):
        return False
    priced = _amounts([*(row.get("terms", "") for row in plan.asking), *plan.wares, *plan.for_a_price], plan.coins)
    given = priced | _amounts([*plan.dealings, *plan.reveals, *plan.news, *plan.remembers,
                               json.dumps(plan.context(), ensure_ascii=False, default=str)], plan.coins)
    heard = set() if granting else _amounts([plan.player_said, *also], plan.coins)
    named = {copper for start, end, copper in _runs(line, plan.coins)
             if not _NEGATED.search(line[:start]) or _DEMAND.match(line[end:])}
    if named - given - heard:
        return True
    return bool(priced) and bool(named - given) and not named & priced


def line_names_the_wares(plan: DialoguePlan, line: str) -> bool:
    """The line names each ware asked about, by a word of its name. A line that leaves one out is asked for again;
    if the second leaves it out too, the line is still shown (the wares card lists the game's prices)."""
    said = {_stem(word) for word in _words(line)}
    return all(said & {_stem(word) for word in _words(name)} for name in plan.ware_names)


__all__ = ["ASPIRATION", "DISSUADE", "URGE", "WARES", "WEATHER", "WORK", "DialoguePlan", "build_plan", "facts_of", "line_keeps_the_plan", "line_names_a_wrong_price",
           "line_names_the_wares", "common_knowledge", "names_an_amount", "offer_key", "offerable",
           "plan_changes", "speaker_topics", "stance_toward_hero"]
