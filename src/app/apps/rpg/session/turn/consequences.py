"""What follows from a turn's changes: quests, people, the journal, what is offered and what the story does next."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import JournalWritten, StateChange, TimeAdvanced
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.witnesses import TOLD_GUISE, WITNESSED
from app.apps.rpg.rules.intrigue.reading import Reading
from app.apps.rpg.rules.later import FactPass, causes_learned
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.request import TurnRequest
from app.apps.rpg.session.turn.resolution import MINUTES_PER_TICK, Resolution
from app.apps.rpg.session.turn.world_tick import facts_lead_on
from app.apps.rpg.foundation.state import access as _sections

# Turns in which the hero does nothing in the world: a question back, a rewind, a hotbar slot, points spent, a
# setting changed. What
# a turn leads to (quests, pressures) and the foes on the grid do not follow them.
_NOTHING_DONE_IN_THE_WORLD = frozenset({"clarify", "rewind", "hotbar", "let_go", "grow", "note_preference", "settings",
                                        "story_arc", "life_story"})
# Turns that show the player something and do nothing else: what they show is no part of the hero's account of the day.
_SHOWN_NOT_DONE = frozenset({"look", "status", "grow", "note_preference", "settings", "story_arc", "life_story", "rewind"})


def _to_do(document: Mapping[str, Any]) -> list[str]:
    """What the hero's quests ask next, the newest first: what the day's journal page ends on."""
    quests = _l(_d(_sections.quest_state_of(_sections.simulation_state_of(document))).get("quests"))
    return [f"{_s(quest.get('title'))}: {_s(quest.get('objective')).rstrip('.')}." for quest in map(_d, reversed(quests))
            if quest.get("status") == "active" and _s(quest.get("title")) and _s(quest.get("objective"))][:2]


def _journal(document: dict[str, Any], *, request: TurnRequest, turn_index: int, summary: str,
             story: str = "", witnessed: Mapping[str, Any] | None = None, guise: bool = False) -> JournalWritten:
    from app.apps.rpg.narration.campaign_journal_runtime import advance_campaign_journal_for_turn
    from app.apps.rpg.rules.routines import hero_location

    state = _d(document.get("state"))
    runtime_state = advance_campaign_journal_for_turn(
        runtime_state=_d(_sections.runtime_state_of(document)),
        turn_index=turn_index,
        player_input=request.text,
        # The game's own lines are the day's record (the journal reads a resolved result's summary).
        turn_contract={"player_input": request.text, "turn_index": turn_index, "resolved_result": {"summary": summary}},
        turn_result={"player_action": request.text},
        calendar_snapshot=_d(_d(state.get("world")).get("environment") or state.get("environment_snapshot")),
        player_context={
            "personality_profile": _d(state.get("player_personality_profile")),
            "metadata": _d(state.get("metadata")),
            "character_identity": _d(state.get("character_identity")),
        },
        # Where it happened, without quest notices: what a person here is told just happened (real-people.md, 4).
        # With who was there and who missed something in it (conduct-and-character.md, step 1b).
        happened={"place": hero_location(_d(_sections.simulation_state_of(document))), "text": story,
                  WITNESSED: dict(witnessed or {}), TOLD_GUISE: guise},
        to_do=_to_do(document),
    )
    return JournalWritten(calendar=_d(_sections.campaign_calendar_of(runtime_state)),
                          journal=_d(_sections.player_journal_of(runtime_state)))


def _offered(document: dict[str, Any], planned: PlannedAction | None, asked: tuple[Any, ...] = (), *,
             replies: tuple[str, ...] = (), replying_to: str = "",
             written: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """What the play screen offers after the turn (RQ-7.3): suggestions from the scene, and the answers to the
    game's question when it asked one. ``replies``: what the hero might say next to ``replying_to`` (an id), who
    just answered (rules/dialogue/replies.py). ``written``: what the turn did to the maps, not yet committed."""
    from app.apps.rpg.narration.presentation.outcome_facts import Suggestion
    from app.apps.rpg.session.turn.suggestions import choices, dealt, suggestions

    answers: list[dict[str, Any]] = dealt(document, list(asked))  # a rule's own question (a journey asked first)
    if not answers and planned is not None and planned.mechanic == "clarify":
        answers = (dealt(document, [Suggestion(label=command, command=command, action=dict(action))
                          for command, action in zip(planned.options, planned.option_actions or ({},) * len(planned.options))])
                   if planned.options else dealt(document, choices(document, planned.reason)))
    return {"suggestions": dealt(document, suggestions(document, replies=replies, replying_to=replying_to,
                                                       written=written)),
            "choices": answers}


def _named_to_the_player(session: Mapping[str, Any], planned: PlannedAction, refused: bool) -> tuple[str, str | None]:
    """The mechanic and target the turn's report names: its own, but for an ending of a deep quest tried in words
    before it can be taken. That there is such an ending stays on the server (deep-quests.md, 6): the turn is the
    hero's own try, at whoever they were speaking to."""
    from app.apps.rpg.rules.quest.matters import out_of_reach

    if (planned.mechanic != "settle" or not refused
            or not out_of_reach(_d(_sections.simulation_state_of(session)), planned.target_id or "")):
        return planned.mechanic, planned.target_id
    focus = _s(_d(_d(_sections.runtime_state_of(session)).get("dialogue_focus")).get("target_id"))
    return "act", focus or None


def _knowledge(document: dict[str, Any], applied: list[StateChange], *, session: Mapping[str, Any],
               met_any: bool = True) -> tuple[dict[str, Any], list[StateChange]]:
    """What the turn showed the hero, in the record of what they know (``rules/hero_knowledge.py``, EV-1; not on a
    turn in which they did nothing, ``met_any`` false), and what they learned of the world's buildings
    (``rules/places/known.py``), against ``session``, the campaign as the turn found it."""
    from app.apps.rpg.rules.exploration import rooms_cleared
    from app.apps.rpg.rules.hero_knowledge import entries_met
    from app.apps.rpg.rules.places.known import learned

    simulation = _d(_sections.simulation_state_of(document))
    met: list[StateChange] = [*entries_met(simulation, applied),
                              *rooms_cleared(simulation, applied)] if met_any else []  # a site's room beaten or looted (EV-10)
    met += learned(_d(_sections.simulation_state_of(session)), simulation, applied)
    if met:
        document, _ = reduce(document, met)
    return document, met


def turn_consequences(document: dict[str, Any], applied: list[StateChange], *,
                      player: bool = True, seen: dict[str, Any] | None = None, start: int | None = None,
                      before: Mapping[str, Any] | None = None,
                      facts: FactPass | None = None, whom: Reading | None = None) -> tuple[dict[str, Any], list[StateChange], list[str]]:
    """What the turn led to: the quests of steps it moved on (rules/quest/progress.py), the facts its decisions left
    and what they change, and an ending's epilogue (rules/consequences.py, EV-1), the pressures its deeds pushed on,
    and the side quests a high pressure raises (rules/pressures.py); the story threads' acts and sleepers
    (rules/arc/turn.py, main-story.md); what people asked of the hero, met, granted or closed (rules/dialogue/asks.py,
    real-people.md); story recruits who join or leave the party with their quests (rules/party/join.py, party.md);
    what the world's people saw the hero do,
    and the promises a quest of theirs ending settled (rules/people_memory.py, memory.md); last, what the deeds the
    members saw did to their bond (rules/party/deeds.py, party.md, 2), and to affection (rules/party/romance.py,
    party.md, 10); and, last of all, the talk within the hero's earshot (rules/ambient_talk.py, ambient-talk.md), never
    in a world-tick turn (``player`` false). First of all, the wayside
    encounter under way, ended when its fight is over or the hero has gone (rules/wayside.py, encounters.md), so its
    strangers who leave the world are gone before anyone remembers anything; then those who yielded in a fight won and
    were not finished, let go (rules/combat/yielded.py, Q-182); members past a lowered party size left waiting
    (rules/party/waiting.py); then an ask to join that the turn met
    (rules/party/join.py), so the quests see who joined. Next to last, the hero's deeds as word
    (rules/word/deeds.py, news-and-reputation.md, 3), with ``seen``: who was present after the resolution, captured
    before the world's tick moved anyone (none where the hero did nothing, or was away); the talk follows it, so a
    deed's word is about before anyone talks. ``start``: the turn-start clock minute, where the hero's chosen eating
    falls against a fast's day (belief-and-culture.md, 6.2). Right after the members judged the deeds, the hero's own
    conduct (rules/conduct/counting.py, conduct-and-character.md, 3), with ``before``: the campaign as the turn began,
    where who was wanted, who was a danger and what the quests asked for are read. ``facts``: the turn's pass over its
    facts (rules/later.py), whose last run is here, once the hero's own facts are written: what they lead to fires
    once, however many days the turn took. Why a fact the hero learned came about is said last."""
    from app.apps.rpg.rules.arc.turn import arc_turn
    from app.apps.rpg.rules.belief.course import course as belief_course
    from app.apps.rpg.rules.belief.judging import judging as belief_judging
    from app.apps.rpg.rules.belief.taboos import taboos_broken
    from app.apps.rpg.rules.finds import finds_turn
    from app.apps.rpg.rules.character.company import company
    from app.apps.rpg.rules.combat.yielded import let_go
    from app.apps.rpg.rules.conduct.counting import conduct_moved
    from app.apps.rpg.rules.consequences import epilogue, turn_facts
    from app.apps.rpg.rules.crafts.acts import told_first as told_of_trades
    from app.apps.rpg.rules.crime.consequences import crime_consequences
    from app.apps.rpg.rules.dialogue.asks import ask_consequences
    from app.apps.rpg.rules.party.deeds import party_deeds
    from app.apps.rpg.rules.party.join import join_consequences, recruits_met
    from app.apps.rpg.rules.family.outcomes import family_consequences
    from app.apps.rpg.rules.party.romance import romance_consequences
    from app.apps.rpg.rules.party.scouting import moved_on
    from app.apps.rpg.rules.party.stories import personal_stories
    from app.apps.rpg.rules.people_memory import witnessed
    from app.apps.rpg.rules.economy.hauling import offers as haul_offers
    from app.apps.rpg.rules.crafts.orders import turn as order_turn
    from app.apps.rpg.rules.economy.credit import credit_turn
    from app.apps.rpg.rules.economy.crime import law_turn
    from app.apps.rpg.rules.economy.property import property_turn
    from app.apps.rpg.rules.economy.story import shortage_offers
    from app.apps.rpg.rules.politics.resistance import turn as resistance_turn
    from app.apps.rpg.rules.ambient_talk import conversations
    from app.apps.rpg.rules.brokers.outcomes import outcomes as broker_outcomes
    from app.apps.rpg.rules.brokers.visits import visits as broker_visits
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.places.aftermath import aftermath
    from app.apps.rpg.rules.pressures import lever_pulls, pressure_offers, said_once
    from app.apps.rpg.world.causal_runtime import pull_levers
    from app.apps.rpg.rules.quest.arrival import rewarder
    from app.apps.rpg.rules.quest.held import time_held
    from app.apps.rpg.rules.quest.layer_steps import bottoms, judged, layer_turn
    from app.apps.rpg.rules.quest.minding import minding
    from app.apps.rpg.rules.quest.progress import quest_progress
    from app.apps.rpg.rules.quest.story import story_turn
    from app.apps.rpg.rules.quest.writing import asking, opening
    from app.apps.rpg.rules.undertakings.confiding import confided
    from app.apps.rpg.rules.undertakings.moves import told as undertakings_told
    from app.apps.rpg.rules.undertakings.kinds.revenge import warned as undertakings_warned
    from app.apps.rpg.rules.intrigue.as_seen import as_seen, names_heard, read
    from app.apps.rpg.rules.intrigue.guise import ends as guise_ends
    from app.apps.rpg.rules.intrigue.hiding import concealed, ends as hiding_ends
    from app.apps.rpg.rules.intrigue.tie import due as guise_tied
    from app.apps.rpg.rules.intrigue.uncover import asked as asked_to_uncover
    from app.apps.rpg.rules.intrigue.captives_day import captives_turn
    from app.apps.rpg.rules.wayside import settle as settle_wayside
    from app.apps.rpg.rules.word.deeds import deeds as word_deeds

    changes: list[StateChange] = []
    lines: list[str] = []
    revision = int(_sections.state_revision_of(_sections.runtime_state_of(document)) or 0)
    facts = facts or FactPass.after(_d(_sections.simulation_state_of(document)), applied)
    whom = whom or read(_d(_sections.simulation_state_of(document)))
    # nobody comes up to a hero they don't know is there (stealth-and-intrigue.md, 10)
    met = concealed(_d(_sections.simulation_state_of(document))) is None
    for step in (lambda simulation: settle_wayside(simulation, applied),
                 # who is held where the hero is, freed by a fight won there, or safe with them (stealth, 15)
                 lambda simulation: captives_turn(simulation, applied),
                 # those who yielded in the fight won, let go by a turn that did something else (Q-182)
                 lambda simulation: let_go(simulation, applied),
                 # what a scout spotted on the road moves on while the hero waits, or is left behind (party.md, 3)
                 lambda simulation: moved_on(simulation, applied),
                 # an ask to join met by this turn's payment, check or gift: they come before the quests are judged,
                 # so a step that wants a companion sees them (party.md, 1)
                 lambda simulation: recruits_met(simulation, applied, whom),
                 # the time a flood or a fire alone kept the hero from a quest's step, off its clocks before they are
                 # read (living-nature.md, 4.4)
                 lambda simulation: (time_held(simulation, since=routines.clock(before)) if before else [], []),
                 lambda simulation: quest_progress(simulation, applied, rewarder(simulation), whom),
                 # quests with layers (deep-quests.md, 8): what the turn did to them, then every question judged
                 lambda simulation: layer_turn(simulation, applied, whom),
                 lambda simulation: (opening(document), []),  # a layer written in play joins as its question opens
                 judged,
                 lambda simulation: (asking(simulation, revision), []),  # and the one under it is asked for
                 # who minds the hero asking, what they do about it, and the marks of it (deep-quests.md, 2)
                 lambda simulation: minding(simulation, applied, whom),
                 # the game master's stories: offered, lapsed, or ended for want of a chapter (dynamic-quests.md)
                 lambda simulation: story_turn(simulation, [*applied, *changes], whom),
                 # the pieces of old stories that people told, and a story known: before the facts, so the quest one
                 # opens is open this turn (finds-and-old-stories.md, 4.3)
                 lambda simulation: finds_turn(simulation, player=player),
                 lambda simulation: turn_facts(simulation, [*applied, *changes]),
                 # what the facts changed since the last pass lead to (delayed-consequences.md, 3)
                 lambda simulation: facts_lead_on(facts, simulation),
                 # a building that fell or was shut by them: whoever was in it gets out (building-and-places.md, 4.1)
                 lambda simulation: aftermath(simulation, changes, routines.clock(simulation)),
                 lambda simulation: ([], epilogue(simulation, [*applied, *changes])),
                 # the hero's deeds, after the hunts others took from a broker's board (guilds-and-fixers.md, 7)
                 lambda simulation: lever_pulls(simulation, [*applied, *changes],
                                                pull=lambda runtime, pulls, cause: pull_levers(runtime, pulls,
                                                                                               cause=cause)),
                 lambda simulation: pressure_offers(simulation) if met else ([], []),
                 # work against an occupier: done, lost, over, or offered by someone loyal (politics.md, 14)
                 lambda simulation: resistance_turn(simulation, [*applied, *changes], met=met),
                 # hauling contracts: offered, lapsed, or their surety forfeit (world-economy.md, 13)
                 lambda simulation: haul_offers(simulation) if met else ([], []),
                 # a piece ordered of the hero: settled wherever they are, offered where they are seen (professions.md, 9)
                 lambda simulation: order_turn(simulation, offering=bool(met), revision=revision),
                 # goods asked for where a market runs short (world-economy.md, 17)
                 lambda simulation: shortage_offers(simulation) if met else ([], []),
                 # brokers of paid work where the hero is: a first board, a keeper, workers, a promotion taken
                 # (guilds-and-fixers.md, 9)
                 lambda simulation: broker_visits(simulation, [*applied, *changes]) if met else ([], []),
                 # loans' interest, notices and seizures, and the hero's loans repaid (world-economy.md, 18)
                 credit_turn,
                 # rent run out, upkeep paid or owed (world-economy.md, 19)
                 property_turn,
                 # the watch collects smuggling debts and unpaid loans where the hero stands (world-economy.md, 15;
                 # crime-and-law.md, 0b)
                 lambda simulation: law_turn(simulation) if met else ([], []),
                 # a quest with layers that has nothing left in it, after the turn's last change to any quest
                 bottoms,
                 # the story threads: acts moved on or ended, threads woken (main-story.md)
                 lambda simulation: arc_turn(simulation, [*applied, *changes], revision=revision),
                 # what people asked of the hero (real-people.md, 2): met, granted, gone moot or void; after the
                 # last step that can end a quest, so it sees every step done and quest ended this turn
                 lambda simulation: ask_consequences(simulation, [*applied, *changes], revision=revision, whom=whom),
                 # the party (party.md, 1): a story recruit, a story recruit's quest ended
                 lambda simulation: join_consequences(simulation, [*applied, *changes], whom),
                 # a member's own story (party.md, 7): its steps and ending for their bond, or opened at friend
                 lambda simulation: personal_stories(simulation, [*applied, *changes], revision=revision),
                 # a member of someone's plan who trusts the hero, just spoken with, asks them in (undertakings.md,
                 # section 8: being told), after the quests and before crime's (section 14)
                 lambda simulation: undertakings_told(simulation, [*applied, *changes], whom) if met else ([], []),
                 # whoever was just spoken with tells of a trouble of their own, or that it is over (life-stories.md, 4)
                 lambda simulation: confided(simulation, [*applied, *changes], whom) if met else ([], []),
                 # word that someone has been asking about the hero: revenge's sign (section 10)
                 lambda simulation: undertakings_warned(simulation, [*applied, *changes], whom) if met else ([], []),
                 # what people make of the hero's crimes: memories and regard (crime-and-law.md, 7)
                 lambda simulation: crime_consequences(simulation, [*applied, *changes], revision=revision),
                 # a look put to the hero by a law (stealth-and-intrigue.md, 8.2), once every report of the turn is in
                 lambda simulation: guise_tied(simulation),
                 # and what it is to those there who took the hero for that look (the same, 7)
                 lambda simulation: (names_heard(simulation), []),
                 # a taboo broken by a committed act (belief-and-culture.md, 5.1), before anyone is said to see it
                 lambda simulation: taboos_broken(simulation, [*applied, *changes]),
                 lambda simulation: (witnessed(simulation, [*applied, *changes], revision=revision, seen=seen), []),
                 # what the witnesses not of the party make of it, by their creed and culture (belief, 7.2)
                 lambda simulation: belief_judging(simulation, [*applied, *changes]),
                 # a pilgrimage's arrival, a fast kept or broken, sanctuary left or forfeit (belief, 6)
                 lambda simulation: belief_course(simulation, [*applied, *changes], start=start),
                 # the members' bond (party.md, 2): the deeds they saw, judged; warnings, leaving, a hireling's offer
                 lambda simulation: party_deeds(simulation, [*applied, *changes], revision=revision),
                 # what those deeds showed them of how the hero acts (conduct-and-character.md, 7); before the
                 # hero's conduct, which counts the same deeds and then holds them as counted
                 lambda simulation: company(simulation, [*applied, *changes], before=before, player=player),
                 # what the hero's own deeds say of them, seen or not (conduct-and-character.md, 3)
                 lambda simulation: conduct_moved(simulation, [*applied, *changes], before=before, player=player),
                 # affection (party.md, 10): from what the turn did, the deeds' bond moves among it; no bond
                 lambda simulation: romance_consequences(simulation, [*applied, *changes], revision=revision,
                                                                 whom=whom),
                 # family (family.md, 3): the ties that follow from romance's vows and endings, after romance
                 lambda simulation: family_consequences(simulation, [*applied, *changes], revision=revision,
                                                                seen=seen, whom=whom),
                 # the brokers' answers to every quest ended and offence identified this turn, last of all
                 # (guilds-and-fixers.md, 9)
                 lambda simulation: broker_outcomes(simulation, [*applied, *changes]),
                 # the hero's deeds as word, after every step that makes one (news-and-reputation.md, 3)
                 lambda simulation: word_deeds(simulation, [*applied, *changes], seen=seen, revision=revision),
                 # a guard on duty who doesn't take a covered face (the same, 5)
                 lambda simulation: asked_to_uncover(simulation, [*applied, *changes]),
                 # the guise worn ends where the turn took it off the hero (stealth-and-intrigue.md, 4); after every
                 # step that reads whom the hero was taken for
                 lambda simulation: guise_ends(simulation, [*applied, *changes]),
                 # and the hiding place left, or fought from (the same, 10)
                 lambda simulation: (hiding_ends(simulation), []),
                 # the talk within the hero's earshot, after every other step, so a deed done this turn can be
                 # talked of and the turn's banter is a thread (ambient-talk.md, 8)
                 lambda simulation: conversations(simulation, [*applied, *changes], revision=revision,
                                                  player=player),
                 # what a campaign from before the trades is told of them, once (professions.md, 10.1)
                 told_of_trades,
                 lambda simulation: ([], causes_learned(simulation, facts.knew, lines))):
        made, said = step(_d(_sections.simulation_state_of(document)))
        if made:
            # as those they are about saw it (stealth-and-intrigue.md, 7)
            made = as_seen(_d(_sections.simulation_state_of(document)), made, whom)
            document, _ = reduce(document, made, owned=bool(changes))  # after its first change, this function's own copy
            facts.note(made)
        changes += made
        lines += said
    return document, changes, said_once(lines)


def _people_changed(session: Mapping[str, Any], document: dict[str, Any], applied: list[StateChange], *, turn_id: str,
                    facts: Mapping[str, Any] | None) -> tuple[dict[str, Any], list[StateChange], list[str]]:
    """Last of the rules in both kinds of turn, over everything in the turn's list of changes (conduct-and-character.md,
    6): what happened to people, noted for the day's rule to look at, and the author's word on whom a fact that came
    to hold has changed, against ``facts``, those the campaign was loaded with. Then the life stories' record, over all
    of it (life-stories.md, 4), with what the player is told of it."""
    from app.apps.rpg.rules.character import author, events
    from app.apps.rpg.rules.life_stories import turns as life_stories

    before = _d(_sections.simulation_state_of(session))
    simulation = _d(_sections.simulation_state_of(document))
    made = [*events.noted(before, simulation, applied, turn_id=turn_id), *author.written(simulation, facts)]
    if made:
        document, _ = reduce(document, made)
    told, lines = life_stories.kept(before, _d(_sections.simulation_state_of(document)), [*applied, *made])
    if told:
        document, _ = reduce(document, told)
    return document, [*made, *told], lines


def _story(lines: list[str]) -> list[str]:
    """What a turn led to, less the quest notices its What changed card shows (storytelling.md, 4)."""
    from app.apps.rpg.rules.quest.progress import QuestNotice

    return [line for line in lines if not isinstance(line, QuestNotice)]


def _paced(session: Mapping[str, Any], resolution: Resolution) -> Resolution:
    """An ordinary action's time at the campaign's time pace (settings.md): its minutes, and the ticks of the clock
    it is counted in; a time the action names is as long as it says (``Resolution.paced``)."""
    from dataclasses import replace

    from app.apps.rpg.rules.contracts import paced_minutes

    if not resolution.paced or not resolution.minutes:
        return resolution
    minutes = paced_minutes(_d(_sections.simulation_state_of(session)), resolution.minutes)
    if minutes == resolution.minutes:
        return resolution
    timed = TimeAdvanced(ticks=-(-minutes // MINUTES_PER_TICK), minutes=minutes)
    return replace(resolution, minutes=minutes,
                   changes=[timed if isinstance(change, TimeAdvanced) else change for change in resolution.changes])


def turn_still_open(before: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    """Whether a fight was on and the hero's turn in it goes on (action-points.md, 7): the same fight, in the same
    round, is still the hero's. A step on the grid, a blow with points left after it, or a command the fight refuses, ends
    no turn; nor does the blow that opens the fight, when the hero can do more."""
    from app.apps.rpg.rules.combat import hero_turn

    was, now = (_d(_sections.combat_state_of(_d(_sections.simulation_state_of(doc)))) for doc in (before, after))
    if now.get("active") is not True:
        return False
    if was.get("active") is not True or _s(was.get("encounter_id")) != _s(now.get("encounter_id")):
        return hero_turn.acted(now)
    return int(was.get("round") or 1) == int(now.get("round") or 1)
