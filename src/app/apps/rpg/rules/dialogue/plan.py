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

from dataclasses import dataclass, field
from collections.abc import Collection
from typing import Any, Mapping, Sequence

from app.apps.rpg.rules import currency as _currency, forecast, wayside, weather
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    AskClosed, AskGranted, DialogueExchanged, KnowledgeShared, PurseChanged, QuestOffered, QuestStatusChanged,
    QuestStepCompleted, SecretRevealed, StateChange,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.aspirations import nature, turns, view
from app.apps.rpg.rules.aspirations.view import known, now_line
from app.apps.rpg.rules.brokers.dealings import board_told, vouching_asked
from app.apps.rpg.rules.character.telling import line as _changed
from app.apps.rpg.rules.consequences import standing_band
from app.apps.rpg.rules.contracts import secrets_held
from app.apps.rpg.rules.dialogue.asks import unresolved_ask
from app.apps.rpg.rules.family.offered import told as help_told
from app.apps.rpg.rules.finds import tell_topics
from app.apps.rpg.rules.belief.telling import faiths_known
from app.apps.rpg.rules.health.asked import care_given, healers_known, named as sickness_named
from app.apps.rpg.rules.intrigue.esteem import standing_met
from app.apps.rpg.rules.intrigue.fame import met
from app.apps.rpg.rules.intrigue.gate import fooled
from app.apps.rpg.rules.intrigue.overhearing import never_told
from app.apps.rpg.rules.intrigue.quests import takes_for_another
from app.apps.rpg.rules.intrigue.reading import whom_of
from app.apps.rpg.rules.intrigue.rows import by_another, same_one
from app.apps.rpg.rules.occupation import role_of
from app.apps.rpg.rules.dialogue import asks as _asks, disposition as _disposition, profiles as _profiles, reach
from app.apps.rpg.rules.dialogue.line_checks import (
    _stem, line_keeps_the_plan, line_names_a_wrong_price, line_names_the_quest, line_names_the_wares, names_an_amount, untold,
    without_untold,
)
from app.apps.rpg.rules.dialogue.matters import about_of, brought_out_by, news_named, words_about
from app.apps.rpg.rules.dialogue.names import hero_as_known, names_the_hero
from app.apps.rpg.rules.economy import credit, early, livelihood
from app.apps.rpg.rules.economy.dealings import dealings_with
from app.apps.rpg.rules.economy.property import week_let_by
from app.apps.rpg.rules.economy.trade import asked_for, buys_line, coins, offers_of, sell, sellers_here, stock_left
from app.apps.rpg.rules.party.join import RECRUIT_SUBJECT
from app.apps.rpg.rules.party.members import travelling
from app.apps.rpg.rules.party.romance import told
from app.apps.rpg.rules.people_memory import recall, subjects as memory_subjects
from app.apps.rpg.rules.places.telling import known_to as _place_as_told
from app.apps.rpg.rules.powers import wards
from app.apps.rpg.rules.powers.learning import offered_writing, told_by, topics as powers_to_find
from app.apps.rpg.rules.powers.trail import found_out
from app.apps.rpg.rules.quest import asking as _asking
from app.apps.rpg.rules.quest.arrival import paid_now
from app.apps.rpg.rules.quest.asking import topics as quest_topics
from app.apps.rpg.rules.quest.marks import open_way, open_ways, referred, way_row
from app.apps.rpg.rules.quest.progress import quest_progress, step_ways
from app.apps.rpg.rules.rest import bed_held_told
from app.apps.rpg.rules.rumours import NEWS, news_here, tell
from app.apps.rpg.rules.secrets import meaning_words as _words, names_a_secret as _names_a_secret, outward, sayable
from app.apps.rpg.rules.undertakings.card import in_hand_told
from app.apps.rpg.rules.word.reputation import heard_here
from app.apps.rpg.rules.wording import in_sentence, stopped
from app.apps.rpg.foundation.state import access as _sections, kinship as _kinship
from app.apps.rpg.rules.dialogue.quests_told import (
    _DEFEAT as _DEFEAT, _GIVES_WORK as _GIVES_WORK, _JUST_TAKEN as _JUST_TAKEN, _as_they_asked as
    _as_they_asked, _by_road as _by_road, _grounds as _grounds, _hero_quests, _names_in_step as _names_in_step,
    _step_places as _step_places, asked_whats_wrong, offerable,
)
from app.apps.rpg.foundation.state.party_book import all_members

SERVICE = "service:"  # with a growth choice: an augment's work or a respec, asked about (rules/player/services)
WORTH = "worth:"  # with a carried thing's id: what they would pay the hero for it (``session/turn/intent``)
WORK, WARES = "work", "wares"  # the topics of asking for work, and of asking what they sell and for how much
BUYS = "buys"  # the topic of asking what they buy ("What can I sell you?")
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
    revealed_texts: tuple[str, ...] = ()  # each of ``revealed_ids``, as its fact is written
    for_a_price: tuple[str, ...] = ()  # "what the old road hides, for 2 silver"
    held_back: int = 0  # facts they will share once they trust the hero more
    secrets: tuple[str, ...] = ()  # never in the line
    quest_offer: dict[str, str] = field(default_factory=dict)
    hero_quests: tuple[dict[str, Any], ...] = ()  # the hero's quests they bear on, and where each goes on
    offered_rows: dict[str, dict[str, Any]] = field(default_factory=dict)  # an offer's row, when the log has none
    common_knowledge: tuple[dict[str, Any], ...] = ()  # what anyone here may know of the places and people asked of
    settled_now: tuple[dict[str, Any], ...] = ()  # the quest steps the hero's words to them do, as they are said
    not_settled: tuple[dict[str, str], ...] = ()  # what is still open between them (``reach.not_settled``)
    hero: dict[str, str] = field(default_factory=dict)  # the hero's name, pronouns (the playtest: "lass"), backstory
    wares: tuple[str, ...] = ()  # "Healing Potion for 3 silver"
    buys: str = ""  # what they buy of the hero, and where, when asked (``BUYS``)
    lending: str = ""  # a debt between them and the hero, or the terms they lend at (rules/economy/credit.dealings_told)
    in_hand: str = ""  # a plan of theirs the hero has found out (rules/undertakings/card.in_hand_told)
    ware_names: tuple[str, ...] = ()  # each named in the line, or the line lists them itself
    others_sell: tuple[str, ...] = ()  # asked what is sold here, what the other sellers here have
    bed_held: str = ""  # a bed of theirs the hero has already and hasn't slept in (rules/rest.bed_held_told)
    service: str = ""  # asked about work on the hero (SERVICE), what they can say of it (rules/player/services.asked_told)
    would_pay: str = ""  # asked what a thing of the hero's is worth to them, what they answer (WORTH)
    board: tuple[str, ...] = ()  # asked for work, what is on the board they keep (rules/brokers/dealings.board_told)
    hands_wanted: tuple[str, ...] = ()  # asked for work, who takes on hands for pay here today (livelihood.hands_wanted)
    vouching: str = ""  # asked to vouch for the hero with a broker, what they can do (rules/brokers/members.vouching)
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
    party: Mapping[str, Any] = field(default_factory=dict)  # travelling with the hero: who else does, and how each stands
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
            **({"travels_with_the_hero": dict(self.party)} if self.party else {}),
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
            "not_settled": [dict(row) for row in self.not_settled],
            "common_knowledge": [dict(known) for known in self.common_knowledge],
            **({"their_board": list(self.board)} if self.board else {}),
            **({"day_labour_here_today": list(self.hands_wanted)} if self.hands_wanted else {}),
            **({"asked_to_vouch": self.vouching} if self.vouching else {}),
            **({"sold_here_by_others": list(self.others_sell)} if self.others_sell else {}),
            **({"asked_what_they_would_pay": self.would_pay} if self.would_pay else {}),
            **({"bed_the_hero_has": self.bed_held} if self.bed_held else {}),
            **({"asked_about_work_on_the_hero": self.service} if self.service else {}),
            "wares": list(self.wares), **({"buys_from_the_hero": self.buys} if self.buys else {}),
            **({"coin_lent": self.lending} if self.lending else {}),
            **({"their_own_plan": self.in_hand} if self.in_hand else {}), "past_trades_with_hero": list(self.dealings),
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
                    + (f" {stopped(objective)}" if objective else ""))
        if self.reveals:
            return self.reveals[0]
        news = next((row for row in self.news if self.speaker_name.casefold() not in row.casefold()), "")
        if news:  # never of themself as of a stranger: "Word is, Iven Vosk takes office", said by Iven Vosk
            return f"Word is, {in_sentence(news)}"
        if self.weather:
            return self.weather
        if self.wares:
            return self.wares_line()
        if self.buys:
            return f"I buy {self.buys.removeprefix('of the hero: ')}."
        if self.for_a_price:
            return f"I could tell you {self.for_a_price[0]}."
        return ""

    def wares_line(self) -> str:
        """The speaker's wares and their prices, as the game has them (the plan's own line, when the model cannot
        be reached); empty when none were asked about."""
        return f"I have {', '.join(self.wares)}." if self.wares else ""

    def fallback_beat(self) -> str:
        return f"{self.speaker_name} considers the question and says nothing useful."


def _trust(simulation: Mapping[str, Any], npc_id: str) -> int:
    """Their trust in whoever they take the hero for (stealth-and-intrigue.md, 7): a member's is their bond, the same
    one number (party.md, 2)."""
    return _disposition.trust_met(simulation, npc_id)


def facts_held(world: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    for entry in _l(world.get("knowledge")):
        if _s(_d(entry).get("npc_id")) == npc_id:
            return [_d(fact) for fact in _l(_d(entry).get("facts"))]
    return []


def facts_of(simulation: Mapping[str, Any], npc_id: str, topics: Sequence[str] | None = None,
             opening: frozenset[tuple[str, str]] = frozenset()) -> list[dict[str, Any]]:
    """What a person knows: the world's facts of theirs, and what they can tell of the hero's deep quests
    (``rules/quest/asking.py``). With ``topics``, only what a line about them asks for."""
    found = [*facts_held(_d(_sections.world_model_of(simulation)), npc_id), *_asking.clue_facts(simulation, npc_id, opening)]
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


def _its_matter(quests: Sequence[dict[str, Any]], speaker_id: str, facts: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """The quest of the speaker's own, not offered yet, that ``facts`` they are asked about are the matter of (two
    authored texts compared): asking someone about their trouble brings out what they ask for (the Vesper playthrough:
    Juno Rask told of Lomax and crane four, and never asked for help with it)."""
    about = _stemmed({word for fact in facts for word in words_about(fact)})

    def shared(row: Mapping[str, Any]) -> int:
        texts = [_s(row.get("title")), _s(row.get("objective")), *(_s(_d(step).get("summary")) for step in _l(row.get("steps"))),
                 *(_s(_d(layer).get(key)) for layer in _l(row.get("layers"))[:1] for key in ("question", "about"))]
        return len({_stem(word) for word in _words(" ".join(texts))} & about)

    own = [row for row in quests if _s(row.get("giver_id") or row.get("offered_by")) == speaker_id
           and _s(row.get("tier")) != "finale"]
    best = max(own, key=shared, default=None)
    return best if best is not None and shared(best) >= 2 else None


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

    now = routines.whereabouts(simulation, routines.clock(simulation)) if simulation is not None and any(
        topic in people for topic in topics) else {}
    for topic in topics:
        if topic in places:
            place = _d(places[topic])
            living = [f"{_s(_d(person).get('name'))}, {work(str(npc))}".strip(", ")
                      for npc, person in people.items() if _s(_d(person).get("location_id")) == topic]
            is_now = _s(place.get("description"))
            if simulation is not None:  # with how it stands, as this person knows it (building-and-places.md, 3.1)
                is_now = _place_as_told(simulation, speaker_id, topic, is_now)
            known.append({"place": _s(place.get("name")), "is": is_now,
                          **({"who_is_there": living[:4]} if living else {}),
                          **({"services": kept} if simulation is not None and (
                              kept := reach.services_at(simulation, topic, knower=speaker_id)) else {})})
        elif topic in groups and _s(_d(groups[topic]).get("summary")):  # a faction, a union, a network
            known.append({"group": _s(_d(groups[topic]).get("name")), "is": _s(_d(groups[topic]).get("summary"))})
        elif topic in people and topic != speaker_id:
            person = _d(people[topic])
            found = _s(_d(places.get(_s(person.get("location_id")))).get("name"))
            at = _s(_d(places.get(getattr(now.get(topic), "location_id", ""))).get("name"))
            known.append({"person": _s(person.get("name")), "is": work(topic),
                          **({"found_at": found} if found else {}),
                          **({"now_gone_to": at} if at and at != found else {}),  # an errand of theirs today
                          **(reach.person_told(simulation, topic, speaker_id) if simulation is not None else {})})
        elif topic in things:  # "could I sell my bread somewhere?", "what is the oathblade?" (M2, 2026-10-31)
            thing = things[topic]
            known.append({"thing": _s(thing.get("name")), "is": _s(thing.get("type")),
                          **({"does": _s(thing.get("effect"))} if _s(thing.get("effect")) else {})})
    return tuple(known[:3])


def _charged(simulation: Mapping[str, Any], world: Mapping[str, Any], speaker_id: str, here: str,
             offer: Mapping[str, Any]) -> str:
    """An offer's price as the trade rule would charge it now (the playtest: Brindle said a potion was 3 silver, and
    the roads' fifth made it 3 silver 6 copper at the counter)."""
    provider = _d(_d(world.get("providers")).get(speaker_id)) or {"provider_id": speaker_id, "location_id": here}
    return asked_for(simulation, provider, offer)


def _settled_now(simulation: Mapping[str, Any], speaker_id: str,
                 step: str) -> tuple[tuple[dict[str, Any], ...], tuple[str, ...]]:
    """The quest steps the line to the speaker does, judged by the quest rules as if it were said, with the step its
    reading answers (EV-3; the playtest: told what should become of the engine, the princess asked to be told it at
    the engine); and the secrets of the speaker's that the line brings out (a story's reveal, dynamic-quests.md, 4). A
    quest of the speaker's own says what they had asked before this and what they pay as it ends (the Hollowmere
    playthrough: Odalys paid a gold piece and spoke as if she had been told a rumour)."""
    ended: dict[str, Mapping[str, Any]] = {}  # each quest it ends, with the ways taken: a reward may be for one of them

    def ending(quest: Mapping[str, Any]) -> tuple[list[StateChange], str]:
        ended[_s(quest.get("quest_id") or quest.get("id"))] = quest
        return [], ""

    changes, lines = quest_progress(simulation, [DialogueExchanged(npc_id=speaker_id, step=step)], ending)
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
        # What the way taken brings about, told right after their words: they do it, rather than wonder at it.
        follows = [told for _, told in (step_ways(steps[change.stage - 1]) if did else []) if told and told in lines]
        # Of a step of several ways, the one taken in its own words: the whole step's named all three, and one who was
        # paid to say why the note came said that they weren't convinced (the Hollowmere playthrough).
        did = next((label for at, (_, told) in enumerate(step_ways(steps[change.stage - 1])) if follows and told == follows[0]
                    and (label := _s(way_row(steps[change.stage - 1], at).get("label")))), did) if did else did
        ends = change.quest_id in done and not change.next_objective
        settled.append({"quest": _s(quest.get("title")), "done": did, **({"what_follows": follows[0]} if follows else {}),
                        **({"they_hand_over": handed} if (handed := _handed(simulation, change.quest_id, speaker_id, step)) else {}),
                        **({"quest_complete": True} if ends
                           else {"next": change.next_objective} if change.next_objective else {}),
                        **(_their_own(simulation, ended.get(change.quest_id, quest), steps[:max(0, change.stage - 1)], ends)
                           if _s(quest.get("giver_id") or quest.get("offered_by")) == speaker_id else {})})
    revealed = tuple(change.secret for change in changes if isinstance(change, SecretRevealed) and change.npc_id == speaker_id)
    return tuple(settled), revealed


def _handed(simulation: Mapping[str, Any], quest_id: str, speaker_id: str, step: str) -> list[str]:
    """What the speaker gives the hero with the step the line does, by name (the Hollowmere playthrough: a wake-broker
    said his book stayed at the table on the turn he handed it over)."""
    way = open_way(simulation, step) if step else None
    if way is None or way.quest_id != quest_id or way.person != speaker_id:
        return []
    named = {_s(_d(row).get("id")): _s(_d(row).get("name")) for row in _l(_d(_sections.world_model_of(simulation)).get("items"))}
    return [name for item in way.gives if (name := named.get(item, ""))]


def _their_own(simulation: Mapping[str, Any], quest: Mapping[str, Any], before: Sequence[Mapping[str, Any]],
               ends: bool) -> dict[str, Any]:
    asked = [_s(step.get("summary")) for step in before if _s(step.get("summary"))][-3:]
    pays = paid_now(simulation, quest) if ends else ""
    return {"asked_by_them": True, **({"the_hero_has_done": asked} if asked else {}), **({"they_pay_now": pays} if pays else {})}


def _told_by_the_step(simulation: Mapping[str, Any], speaker_id: str, step: str) -> set[str]:
    """The words of what the quest steps this line does tell the hero, for a fact of the speaker's on the same matter:
    it is told with the step, so no price is put on it (the Vesper playthrough: Pell Sato asked 18 credits for what a
    certified day is worth, and the step told it right after). A gated way is weighed in ``_Terms.way`` instead."""
    way = open_way(simulation, step) if step else None
    settled = _settled_now(simulation, speaker_id, "" if way is not None and way.gated else step)[0]
    return {_stem(word) for word in _words(" ".join(_s(row.get("what_follows")) for row in settled))}


def _brought_out(simulation: Mapping[str, Any], speaker_id: str, step: str) -> tuple[str, ...]:
    """What they kept to themselves that the step this line does got out of them. A gated way is weighed first."""
    way = open_way(simulation, step) if step else None
    if way is not None and way.gated:
        return ()
    done = " ".join(_s(row.get("done")) for row in _settled_now(simulation, speaker_id, step)[0])
    return brought_out_by(simulation, speaker_id, done)


def _right_now(simulation: Mapping[str, Any], speaker_id: str) -> str:
    """How they are at the moment; for a stranger met on the road, in the middle of what, so that one asked "what are
    you fighting over?" can say (encounters.md)."""
    mind = _disposition.state_of_mind(simulation, speaker_id)
    told = _s(wayside.encounter_of(simulation).get("told")) if speaker_id in wayside.strangers_here(simulation) else ""
    return f"in the middle of this: {told}" if told else mind


def offer_key(offer: Mapping[str, Any]) -> str:
    """How a line names one of a speaker's wares as a topic: its offer id, else its label."""
    return _s(offer.get("offer_id")) or _s(offer.get("label"))


def speaker_topics(simulation: Mapping[str, Any], speaker_id: str) -> list[tuple[str, str]]:
    """What a line may ask ``speaker_id`` about, as the reading is told it: (topic id, what it is about). Work, their
    wares, each fact they know and would ever share (``matters.about_of``: never a kept one's text), their goals and the quests they
    may offer. None is secret. Places, groups and people the world names are topics too, by their ids."""
    world = _d(_sections.world_model_of(simulation))
    npc = {**_d(_d(_sections.npc_index_of(simulation)).get(speaker_id)), **_d(_d(world.get("npcs")).get(speaker_id))}
    if not npc:
        return []
    found = [(WORK, "work, a job, a task, help they need"),
             (ASPIRATION, "what they want from life, what they hope for in the long run")]

    if known(simulation, speaker_id):
        found += [(URGE, "urging them on in what they want from life"),
                  (DISSUADE, "talking them out of what they want from life")]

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
    if buys_line(simulation, speaker_id):
        found.append((BUYS, "what they would buy, what the hero can sell them"))
    if not _l(_d(world.get("offers")).get(speaker_id)) and _others_sell(simulation, speaker_id, {WARES}):  # one who sells nothing knows who does
        found.append((WARES, "what is sold here, and who sells it"))

    overheard = never_told(simulation, speaker_id)  # what they would never tell can be put to them once it was heard
    for fact in facts_of(simulation, speaker_id):
        if _s(fact.get("fact_id")) and ((_s(fact.get("shares")) or "freely") != "never" or fact.get("pressed") is True
                                        or _s(fact.get("fact_id")) in overheard):
            found.append((_s(fact.get("fact_id")), about_of(fact)))

    found += quest_topics(simulation)  # the hero's open questions, and what never added up (deep-quests.md, 2)

    found += tell_topics(simulation, speaker_id)  # what the hero can tell them of an old story (finds-and-old-stories.md)
    found += [(_goal_id(goal), _s(goal.get("summary"))) for goal in _goals(simulation, speaker_id, frozenset())
              if _goal_id(goal)]
    found += [(_s(quest.get("quest_id") or quest.get("id")), _s(quest.get("title")))
              for quest in offerable(simulation, world, npc, speaker_id)]

    if unresolved_ask(simulation, speaker_id, RECRUIT_SUBJECT).get("status") == "open":  # a check the card aims at it
        found.append((RECRUIT_SUBJECT, "joining the hero's party, on the terms they asked"))
    return found


def _local_sky(simulation: Mapping[str, Any], speaker_id: str, npc: Mapping[str, Any]) -> str:
    """The region whose weather ``speaker_id`` knows as a local: the hero's, when they live in it and do not travel
    with the hero, and it has a sky; else empty. A stranger met on the road, or one who roams, lives nowhere
    (``routines.is_wild``)."""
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
    region = _local_sky(simulation, speaker_id, npc)
    return forecast.told(simulation, region, weather.now(simulation)) if region else ""


def stance_toward_hero(simulation: Mapping[str, Any], npc_id: str) -> str:
    """How ``npc_id`` takes whoever they take the hero for: "friendly", "neutral" or "wary", from their own trust and
    the standing of the group they answer for (EV-1). Their line's writer is told it; their card shows the hero's own
    (``intrigue/esteem.shown_to_hero``)."""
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

    overheard, untold = never_told(simulation, speaker_id), False  # of theirs, and whether the hero speaks of it now
    known = set(_l(_d(_d(simulation.get("dialogue")).get("known_facts")).get(speaker_id))) - overheard
    reveals, revealed_ids, new_texts, priced, held = [], [], [], [], 0
    landed = _disposition.manner_landed(simulation, speaker_id, manner)  # the line's manner, counted once today
    terms = _Terms(simulation, speaker_id, revision, landing=landed.points if landed else 0)

    # A profile names no secret of the person's or the world's (real-people.md, 1), filtered each time it is told.
    secrets_kept = [*(_s(secret) for secret in _l(npc.get("secrets")) if _s(secret).strip()),
                    *secrets_held(world.get("npcs"))]
    matter = _asking.asked(simulation, speaker_id, asked if not terms.brushed else frozenset())
    terms.told_anyway = _told_by_the_step(simulation, speaker_id, step)
    if terms.told_anyway and (way_now := open_way(simulation, step)) is not None and not way_now.gated:
        terms.telling = f"story:{way_now.quest_id}:"
    terms.brought_out = _brought_out(simulation, speaker_id, step)
    for fact in facts_of(simulation, speaker_id, opening=matter.opening):
        fact_id = _s(fact.get("fact_id"))
        if fact_id in terms.granted_ids:  # given for an ask met, whatever the line is about
            reveals.append(_s(fact.get("text")))
            if fact_id not in known:
                revealed_ids.append(fact_id)
                new_texts.append(_s(fact.get("text")))
            continue
        if fact_id not in asked and fact_id not in terms.brought_out:
            continue
        said = terms.fact(fact)
        if said == "give":
            reveals.append(_s(fact.get("text")))
            if fact_id not in known:
                revealed_ids.append(fact_id)
                new_texts.append(_s(fact.get("text")))
        elif said == "held":
            held += 1
        untold = untold or (said != "give" and fact_id in overheard)
    told, told_ids, aside = _of_the_question(simulation, speaker_id, terms, matter, asked | set(revealed_ids))
    reveals += told
    if held and not reveals and not aside:  # kept back, not unknown: they put it aside, and never deny it
        aside = matter.aside
    new = [(fact_id, said) for fact_id, said in zip(told_ids, told) if fact_id not in known]
    revealed_ids += [fact_id for fact_id, _ in new]
    new_texts += [said for _, said in new]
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
    quest = named[0] if named else asked_whats_wrong(on_offer, speaker_id, text)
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
    if quest is None:
        quest = _its_matter([row for row in on_offer if _s(row.get("quest_id") or row.get("id")) not in in_log], speaker_id,
                            [fact for fact in facts_held(world, speaker_id) if _s(fact.get("fact_id")) in asked])
    if terms.brushed:  # a conversation ended for the day: no new offer (real-people.md, 4)
        quest = None
    if quest is not None:
        quest_id = _s(quest.get("quest_id") or quest.get("id"))
        quest_offer = {"quest_id": quest_id, "title": _s(quest.get("title")), "objective": _s(quest.get("objective"))}
        if quest_id not in in_log:
            new_quests[quest_id] = quest

    hero_quests = _hero_quests(simulation, world, speaker_id)
    common = (*help_told(simulation, speaker_id, text), *care_given(simulation, speaker_id), *healers_known(simulation, text, speaker_id, here),
              *sickness_named(simulation, text, here), *faiths_known(simulation, text, speaker_id, routines.hero_location(simulation)),
              *common_knowledge(world, topics, speaker_id, simulation=simulation))[:4]
    settled, revealed = _settled_now(simulation, speaker_id, carried)
    on_sale: list[dict[str, Any]] = []
    offers = [_d(offer) for offer in _l(_d(world.get("offers")).get(speaker_id))
              if _s(_d(offer).get("label")) and stock_left(simulation, _d(offer)) != 0]
    wanted = [offer for offer in offers if offer_key(offer) in asked]
    if wanted or WARES in asked:  # asked about some of them ("what does a room cost"), those; else all of them
        on_sale = wanted or offers
    if any(_s(offer.get("service_kind")) == "lodging" for offer in on_sale) and (week := week_let_by(simulation, speaker_id)):
        common = ({"they_also_let": week}, *common)[:4]
    # A story's keeper says its truth in their own voice on the line that brings it out (dynamic-quests.md, 4).
    given = {*revealed, *(_s(fact.get("text")) for fact in facts_held(world, speaker_id) if _s(fact.get("fact_id")) in terms.brought_out)}
    secrets = tuple(_s(secret) for secret in _l(npc.get("secrets")) if _s(secret).strip() and _s(secret) not in given)
    reveals.extend(secret for secret in revealed if secret not in reveals)
    # Asked for news, what the hero hasn't heard; asked of one thing going about, that, heard before or not.
    named_news = {row["id"]: row["line"] for row in news_named(simulation, routines.hero_location(simulation), text)
                  if not _names_a_secret(row["line"], secrets)}
    sayable_news = [row for row in news_here(simulation, routines.hero_location(simulation))
                    if (NEWS in asked or _s(row.get("id")) in named_news)
                    and not _names_a_secret(_s(row.get("text")), secrets)]
    fresh = {_s(row.get("id")) for row in sayable_news}
    common = (*({"word_going_about": line} for word_id, line in named_news.items() if word_id not in fresh), *common)[:4]
    heard, news = tell(simulation, sayable_news if not terms.brushed else [], source=speaker_id)
    # What the writer is told leaves out whatever repeats a secret (an author's description or goal may), so the
    # model never sees one and the line can be shown as it is written (Q-12).
    from app.apps.rpg.rules.aspirations.view import text_goals

    goal_texts = dict.fromkeys([*(_s(goal.get("summary")) for goal in goals),
                                *text_goals(simulation, speaker_id, npc.get("goals"))])
    background = sayable(outward(_s(npc.get("description"))), secrets)
    aspiration, aspiration_changes = _aspiration(simulation, speaker_id, asked, terms.brushed)
    aspiration_word, word_changes = _word(simulation, speaker_id, asked, terms.brushed)

    powers, power_changes = told_by(simulation, speaker_id, () if terms.brushed else topics)
    records, record_changes = wards.told_by(simulation, speaker_id, () if terms.brushed else topics)

    return DialoguePlan(
        speaker_id=speaker_id, speaker_name=name, role=role_of(simulation, speaker_id), stance=stance,
        voice=_s(npc.get("speech_style")), personality=tuple(_s(trait) for trait in _l(npc.get("personality"))),
        goals=tuple(goal for goal in goal_texts if goal and not _names_a_secret(goal, secrets)),
        background=background,
        reveals=tuple(reveals), revealed_ids=tuple(revealed_ids),
        revealed_texts=tuple(new_texts), for_a_price=tuple(priced), held_back=held,
        secrets=secrets, quest_offer=quest_offer, offered_rows=new_quests, hero_quests=hero_quests,
        common_knowledge=by_another(simulation, speaker_id, common), settled_now=settled,
        not_settled=reach.not_settled(simulation, speaker_id, [_s(row.get("quest")) for row in settled]),
        hero=hero_as_known(simulation, speaker_id, hero or {}, text),
        unsaid_name=_unsaid_name(simulation, speaker_id, _s(_d(hero).get("name")), text),
        wares=tuple(f"{in_sentence(_s(offer.get('label')))} for {_charged(simulation, world, speaker_id, here, offer)}"
                    + (f" (it teaches {teaches})" if (teaches := offered_writing(simulation, offer)) else "")
                    for offer in on_sale),
        ware_names=tuple(_s(offer.get("label")) for offer in on_sale),
        buys=buys_line(simulation, speaker_id) if BUYS in asked else "", lending=credit.dealings_told(simulation, speaker_id),
        bed_held=bed_held_told(simulation, speaker_id), in_hand=in_hand_told(simulation, speaker_id),
        others_sell=() if terms.brushed else _others_sell(simulation, speaker_id, asked),
        would_pay="" if terms.brushed else _would_pay(simulation, speaker_id, topics),
        board=board_told(simulation, speaker_id) if WORK in asked and not terms.brushed else (),
        hands_wanted=livelihood.hands_wanted(simulation) if WORK in asked and not terms.brushed else (),
        vouching="" if terms.brushed else vouching_asked(simulation, speaker_id, topics),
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
        right_now="" if terms.brushed else "; ".join(filter(None, (
            _right_now(simulation, speaker_id), early.told(simulation, speaker_id) if on_sale or BUYS in asked else ""))),
        party=travelling(simulation, speaker_id),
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


def _would_pay(simulation: Mapping[str, Any], speaker_id: str, topics: Collection[str]) -> str:
    """What the speaker would give for a thing of the hero's, asked and not sold ("what's that old gaff worth to
    you?"): the price the sale itself would pay, or why they won't have it."""
    item_id = next((topic.removeprefix(WORTH) for topic in topics if topic.startswith(WORTH)), "")
    offer = sell(simulation, item_id, speaker_id, 1) if item_id else None
    if offer is None:
        return ""
    paid = sum(change.delta_copper for change in offer.changes
               if isinstance(change, PurseChanged) and change.delta_copper > 0)
    if offer.kind != "sold" or not paid:
        return " ".join(offer.lines)
    store = _d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation))))
    name = next((_s(_d(row).get("name")) for row in _l(store.get("items"))
                 if _s(_d(row).get("item_id") or _d(row).get("id")) == item_id), "it")
    return f"they would give {coins(paid, simulation)} for the hero's {name}, if the hero sells it"


def _others_sell(simulation: Mapping[str, Any], speaker_id: str, asked: Collection[str]) -> tuple[str, ...]:
    """What the others selling here have, by seller ("the Provisions stall: Plain meal, Fresh water"): the Vesper 9
    playthrough's Brother Static said there was nothing to eat in the room, beside its food stall. Asked for one ware
    by name, only who has it."""
    rows = []
    for seller in sellers_here(simulation):
        offers = [offer for offer in offers_of(simulation, seller)
                  if _s(offer.get("label")) and stock_left(simulation, offer) != 0
                  and (WARES in asked or offer_key(offer) in asked)]
        if _s(seller.get("provider_id")) != speaker_id and _s(seller.get("provider_name")) and offers:
            # The ware asked for by name comes first, and its seller: at a wide market it was cut off the end.
            offers.sort(key=lambda offer: offer_key(offer) not in asked)
            rows.append((offer_key(offers[0]) not in asked, f"{_s(seller.get('provider_name'))}: "
                         + ", ".join(_s(offer.get("label")) for offer in offers[:12])))
    return tuple(told for _, told in sorted(rows, key=lambda row: row[0])[:4])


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

    return turns.word(simulation, speaker_id, turns.ENCOURAGE if URGE in asked else turns.DISCOURAGE,
                      _kinship.today(simulation))


def _heard_of_hero(simulation: Mapping[str, Any], speaker_id: str) -> dict[str, Any]:
    """What the speaker's place has heard of the hero (news-and-reputation.md, 6 and 7), as hearsay."""
    return heard_here(simulation, speaker_id, whose=met(simulation, speaker_id))


def _romance_told(simulation: Mapping[str, Any], speaker_id: str) -> str:
    return "" if fooled(simulation, speaker_id) else told(simulation, speaker_id)


def _senders(simulation: Mapping[str, Any], speaker_id: str) -> tuple[str, ...]:
    """Who sent the hero to the speaker: the sender of each of their open ways whose ``sent_by`` holds (Q-143). They
    expect the hero and don't ask who they are; the ask and the price stand."""
    if fooled(simulation, speaker_id):
        return ()  # they expect the hero, not whoever they take the hero for
    names = [_asks.person_name(simulation, _s(way.marks.get("sent_by"))) for way in open_ways(simulation)
             if way.person == speaker_id and referred(way)]
    return tuple(dict.fromkeys(name for name in names if name))


class _Terms:
    """What a line's subjects cost the person (real-people.md, 2): each weighed fact and gated way settled by the order
    of a decision, the asks it makes, keeps, grants or closes, and the step the line carries."""

    def __init__(self, simulation: Mapping[str, Any], speaker_id: str, revision: int, *, landing: int = 0) -> None:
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
        self.told_anyway: set[str] = set()  # the words of what a quest step done by this line tells the hero
        self.brought_out: tuple[str, ...] = ()  # the facts they kept that the step got out of them
        self.telling = ""  # how the facts of that step's own story are named: the step tells of it, so none has a price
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
        return [row for row in _asks.asks_to_grant(self.simulation, self.speaker_id)
                if same_one(self.simulation, self.speaker_id, row)]

    def _ask(self, subject: Any, decision: Any) -> None:
        held = dict(decision.ask)
        if held:
            self.asking.append({"about": subject.about, "terms": _asks.describe(held, self.simulation)})
            return
        made = _asks.made(self.simulation, self.speaker_id, subject, decision.terms, revision=self.revision)
        self.changes.extend(change for change in made if getattr(change, "ask_id", "") not in self.closed)
        row = {"ways": decision.terms, "npc_id": self.speaker_id, "kind": subject.kind}
        self.asking.append({"about": subject.about, "terms": _asks.describe(row, self.simulation)})

    def fact(self, fact: Mapping[str, Any]) -> str:
        """How the person answers a fact the line asks about: "give", "ask", "held" (until trusted), or "" (kept)."""
        if len({_stem(word) for topic in _l(fact.get("topics")) for word in _words(_s(topic))} & self.told_anyway) >= 2:
            return "give"
        if _s(fact.get("fact_id")) in self.brought_out:
            return "give"
        subject = _disposition.fact_subject(self.simulation, self.speaker_id, fact)
        decision = _disposition.decide(self.simulation, self.speaker_id, subject, landing=self.landing)
        if decision.close_not_needed:
            self.changes.append(self._closed_change(ask_id=decision.close_not_needed, reason="not_needed"))
        if decision.answer in {"give", "grant"} or (
                decision.answer == "ask" and self.telling and _s(fact.get("fact_id")).startswith(self.telling)):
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
                    if decision.answer == "grant":
                        self.granted.append(subject.about)
                    return step
                if decision.answer == "ask":
                    self._ask(subject, decision)
        for row in self._owed():
            if row.get("kind") == "way" and _settled_now(self.simulation, self.speaker_id, _s(row.get("subject")))[0]:
                self.granted.append(_s(row.get("about")))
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

    unsaid = fooled(simulation, speaker_id) or whom_of(simulation, speaker_id).knew  # who knows and lets nobody see it
    return name if name and unsaid and not names_the_hero(text, name) else ""


__all__ = ["ASPIRATION", "BUYS", "DISSUADE", "SERVICE", "URGE", "WARES", "WEATHER", "WORK", "WORTH", "DialoguePlan", "build_plan", "facts_of", "line_keeps_the_plan", "line_names_a_wrong_price",
           "line_names_the_quest", "line_names_the_wares", "common_knowledge", "names_an_amount", "offer_key", "offerable",
           "plan_changes", "speaker_topics", "stance_toward_hero", "untold", "without_untold"]
