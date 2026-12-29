"""What a turn leads to, as an ordered list of steps (``STEPS``), each one rule's.

A step reads the campaign as the steps before it left it and returns its changes and what is said of them;
``consequences.led_to`` runs them in this order and writes each one's changes before the next reads. The order is the
list's. ``after`` names the steps a step has to follow, where that is why it stands where it does, and a test holds the
list to it (``test_consequence_steps.py``). ``met``: only when somebody could come up to the hero, not while they hide.
``saw``: how the step knows whom the people in it took the hero for (stealth-and-intrigue.md, section 7).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence

from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.ambient_talk import conversations
from app.apps.rpg.rules.arc.turn import arc_turn
from app.apps.rpg.rules.belief.course import course as belief_course
from app.apps.rpg.rules.belief.judging import judging as belief_judging
from app.apps.rpg.rules.belief.taboos import taboos_broken
from app.apps.rpg.rules.brokers.outcomes import outcomes as broker_outcomes
from app.apps.rpg.rules.brokers.visits import visits as broker_visits
from app.apps.rpg.rules.character.company import company
from app.apps.rpg.rules.combat.yielded import let_go
from app.apps.rpg.rules.conduct.counting import conduct_moved
from app.apps.rpg.rules.consequences import epilogue, turn_facts
from app.apps.rpg.rules.crafts.acts import told_first as told_of_trades
from app.apps.rpg.rules.crafts.orders import turn as order_turn
from app.apps.rpg.rules.crime.consequences import crime_consequences
from app.apps.rpg.rules.dialogue.asks import ask_consequences
from app.apps.rpg.rules.economy.credit import credit_turn
from app.apps.rpg.rules.economy.crime import law_turn
from app.apps.rpg.rules.economy.hauling import offers as haul_offers
from app.apps.rpg.rules.economy.property import property_turn
from app.apps.rpg.rules.economy.story import shortage_offers
from app.apps.rpg.rules.family.outcomes import family_consequences
from app.apps.rpg.rules.finds import finds_turn
from app.apps.rpg.rules.intrigue.as_seen import names_heard
from app.apps.rpg.rules.intrigue.captives_day import captives_turn
from app.apps.rpg.rules.intrigue.guise import ends as guise_ends
from app.apps.rpg.rules.intrigue.hiding import ends as hiding_ends
from app.apps.rpg.rules.intrigue.reading import Reading
from app.apps.rpg.rules.intrigue.tie import due as guise_tied
from app.apps.rpg.rules.intrigue.uncover import asked as asked_to_uncover
from app.apps.rpg.rules.later import causes_learned
from app.apps.rpg.rules.party.deeds import party_deeds
from app.apps.rpg.rules.party.join import join_consequences, recruits_met
from app.apps.rpg.rules.party.romance import romance_consequences
from app.apps.rpg.rules.party.scouting import moved_on
from app.apps.rpg.rules.party.stories import personal_stories
from app.apps.rpg.rules.people_memory import witnessed
from app.apps.rpg.rules.places.aftermath import aftermath
from app.apps.rpg.rules.politics.resistance import turn as resistance_turn
from app.apps.rpg.rules.pressures import lever_pulls, pressure_offers
from app.apps.rpg.rules.quest.arrival import rewarder
from app.apps.rpg.rules.quest.held import time_held
from app.apps.rpg.rules.quest.layer_steps import bottoms, judged, layer_turn
from app.apps.rpg.rules.quest.minding import minding
from app.apps.rpg.rules.quest.progress import quest_progress
from app.apps.rpg.rules.quest.story import story_turn
from app.apps.rpg.rules.quest.writing import asking, opening
from app.apps.rpg.rules.undertakings.confiding import confided
from app.apps.rpg.rules.undertakings.kinds.revenge import warned as undertakings_warned
from app.apps.rpg.rules.undertakings.moves import told as undertakings_told
from app.apps.rpg.rules.wayside import settle as settle_wayside
from app.apps.rpg.rules.word.deeds import deeds as word_deeds
from app.apps.rpg.session.turn.turn_world import TurnWorld, facts_lead_on
from app.apps.rpg.world.causal_runtime import pull_levers

Made = tuple[list[StateChange], Sequence[str]]


@dataclass(frozen=True)
class TurnSoFar:
    """What a step reads. ``applied``: the turn's changes before any of these steps. ``player``: false in a turn in which
    the hero did nothing. ``seen``: who was present after the resolution, before the world's tick moved anyone.
    ``start``: the clock minute the turn began at. ``before``: the campaign as the turn began. ``whom``: whom each
    person took the hero for. ``met``: whether anybody could come up to the hero, whom nobody does while they hide
    (stealth-and-intrigue.md, 10). ``told``: what the turn already told the hero as the world went on."""

    work: TurnWorld
    applied: Sequence[StateChange]
    player: bool
    seen: dict[str, Any] | None
    start: int | None
    before: Mapping[str, Any] | None
    whom: Reading
    met: bool
    revision: int
    told: Sequence[str] = ()

    @property
    def now(self) -> dict[str, Any]:
        """The campaign as the steps so far have left it."""
        return self.work.simulation

    @property
    def all(self) -> list[StateChange]:
        """The turn's changes, the steps' so far among them."""
        return [*self.applied, *self.work.changes]


# How a step knows whom a person took the hero for: it is handed the turn's reading (``whom``); what it writes is marked
# as they saw it (``as_seen``); it asks for itself; or it needs no answer (the hero's own, or those who know them).
HANDED, MARKED, ASKS, NO_ONE = "handed", "marked", "asks", "no_one"


@dataclass(frozen=True)
class Step:
    """One step of what a turn led to. ``saw`` and ``after`` are declarations: tests read them and hold the table to
    them (its order, and who took the hero for whom); nothing enforces them while a turn is played."""

    name: str
    saw: str
    run: Callable[[TurnSoFar], Made]
    after: tuple[str, ...] = ()
    met: bool = False


STEPS: tuple[Step, ...] = (
    # the wayside encounter under way, ended when its fight is over or the hero has gone, so its strangers who leave the
    # world are gone before anyone remembers anything (encounters.md)
    Step("wayside", MARKED, lambda t: settle_wayside(t.now, t.applied)),
    # who is held where the hero is, freed by a fight won there, or safe with them (stealth, 15)
    Step("captives", MARKED, lambda t: captives_turn(t.now, t.applied)),
    # those who yielded in the fight won, let go by a turn that did something else (Q-182)
    Step("yielded", MARKED, lambda t: let_go(t.now, t.applied)),
    # what a scout spotted on the road moves on while the hero waits, or is left behind (party.md, 3)
    Step("scouted", NO_ONE, lambda t: moved_on(t.now, t.applied)),
    # an ask to join met by this turn's payment, check or gift: they come before the quests are judged, so a step that
    # wants a companion sees them (party.md, 1)
    Step("recruits", HANDED, lambda t: recruits_met(t.now, t.applied, t.whom)),
    # the time a flood or a fire alone kept the hero from a quest's step, off its clocks before they are read
    # (living-nature.md, 4.4)
    Step("time_held", NO_ONE, lambda t: (time_held(t.now, since=routines.clock(t.before)) if t.before else [], [])),
    Step("quests", HANDED, lambda t: quest_progress(t.now, t.applied, rewarder(t.now), t.whom),
         after=("recruits", "time_held")),
    # quests with layers (deep-quests.md, 8): what the turn did to them, then every question judged
    Step("layers", NO_ONE, lambda t: layer_turn(t.now, t.applied, t.whom), after=("quests",)),
    # a layer written in play joins as its question opens
    Step("layer_opens", NO_ONE, lambda t: (opening(t.work.document), []), after=("layers",)),
    Step("layers_judged", NO_ONE, lambda t: judged(t.now), after=("layer_opens",)),
    # and the one under it is asked for
    Step("layer_asked", NO_ONE, lambda t: (asking(t.now, t.revision), []), after=("layers_judged",)),
    # who minds the hero asking, what they do about it, and the marks of it (deep-quests.md, 2)
    Step("minding", HANDED, lambda t: minding(t.now, t.applied, t.whom)),
    # the game master's stories: offered, lapsed, or ended for want of a chapter (dynamic-quests.md)
    Step("stories", HANDED, lambda t: story_turn(t.now, t.all, t.whom), after=("quests",)),
    # the pieces of old stories that people told, and a story known: before the facts, so the quest one opens is open
    # this turn (finds-and-old-stories.md, 4.3)
    Step("finds", NO_ONE, lambda t: finds_turn(t.now, player=t.player)),
    # the facts the hero's decisions left (EV-1)
    Step("facts", NO_ONE, lambda t: turn_facts(t.now, t.all), after=("quests", "finds")),
    # what the facts changed since the last pass lead to (delayed-consequences.md, 3): the turn's last pass, once the
    # hero's own facts are written, so each fires once however many days the turn took
    Step("facts_lead_on", NO_ONE, lambda t: facts_lead_on(t.work.facts, t.now), after=("facts",)),
    # a building that fell or was shut by them: whoever was in it gets out (building-and-places.md, 4.1)
    Step("aftermath", NO_ONE, lambda t: aftermath(t.now, t.work.changes, routines.clock(t.now)),
         after=("facts_lead_on",)),
    Step("epilogue", NO_ONE, lambda t: ([], epilogue(t.now, t.all)), after=("facts",)),
    # the pressures the hero's deeds pushed on, after the hunts others took from a broker's board
    # (guilds-and-fixers.md, 7)
    Step("levers", MARKED, lambda t: lever_pulls(
        t.now, t.all, pull=lambda runtime, pulls, cause: pull_levers(runtime, pulls, cause=cause))),
    # the side quests a high pressure raises
    Step("pressure_offers", ASKS, lambda t: pressure_offers(t.now), after=("levers",), met=True),
    # work against an occupier: done, lost, over, or offered by someone loyal (politics.md, 14)
    Step("resistance", ASKS, lambda t: resistance_turn(t.now, t.all, met=t.met)),
    # hauling contracts: offered, lapsed, or their surety forfeit (world-economy.md, 13)
    Step("hauling", ASKS, lambda t: haul_offers(t.now), met=True),
    # a piece ordered of the hero: settled wherever they are, offered where they are seen (professions.md, 9)
    Step("orders", ASKS, lambda t: order_turn(t.now, offering=t.met, revision=t.revision)),
    # goods asked for where a market runs short (world-economy.md, 17)
    Step("shortages", ASKS, lambda t: shortage_offers(t.now), met=True),
    # brokers of paid work where the hero is: a first board, a keeper, workers, a promotion taken
    # (guilds-and-fixers.md, 9)
    Step("broker_visits", ASKS, lambda t: broker_visits(t.now, t.all), met=True),
    # loans' interest, notices and seizures, and the hero's loans repaid (world-economy.md, 18)
    Step("credit", NO_ONE, lambda t: credit_turn(t.now)),
    # rent run out, upkeep paid or owed (world-economy.md, 19)
    Step("property", NO_ONE, lambda t: property_turn(t.now)),
    # the watch collects smuggling debts and unpaid loans where the hero stands (world-economy.md, 15;
    # crime-and-law.md, 0b)
    Step("law", ASKS, lambda t: law_turn(t.now), after=("credit",), met=True),
    # a quest with layers that has nothing left in it, after the turn's last change to any quest
    Step("layer_bottoms", NO_ONE, lambda t: bottoms(t.now),
         after=("quests", "layers_judged", "stories", "facts_lead_on", "resistance", "hauling", "orders")),
    # the story threads: acts moved on or ended, threads woken (main-story.md)
    Step("arc", MARKED, lambda t: arc_turn(t.now, t.all, revision=t.revision), after=("facts_lead_on", "layer_bottoms")),
    # what people asked of the hero (real-people.md, 2): met, granted, gone moot or void; after the last step that can
    # end a quest, so it sees every step done and quest ended this turn
    Step("asks", HANDED, lambda t: ask_consequences(t.now, t.all, revision=t.revision, whom=t.whom),
         after=("layer_bottoms", "arc")),
    # the party (party.md, 1): a story recruit, a story recruit's quest ended
    Step("joining", HANDED, lambda t: join_consequences(t.now, t.all, t.whom), after=("layer_bottoms",)),
    # a member's own story (party.md, 7): its steps and ending for their bond, or opened at friend
    Step("personal_stories", MARKED, lambda t: personal_stories(t.now, t.all, revision=t.revision), after=("joining",)),
    # a member of someone's plan who trusts the hero, just spoken with, asks them in (undertakings.md, section 8: being
    # told), after the quests and before crime's (section 14)
    Step("undertakings_told", HANDED, lambda t: undertakings_told(t.now, t.all, t.whom), after=("quests",), met=True),
    # whoever was just spoken with tells of a trouble of their own, or that it is over (life-stories.md, 4)
    Step("confided", HANDED, lambda t: confided(t.now, t.all, t.whom), met=True),
    # word that someone has been asking about the hero: revenge's sign (section 10)
    Step("undertakings_warned", HANDED, lambda t: undertakings_warned(t.now, t.all, t.whom), met=True),
    # what people make of the hero's crimes: memories and regard (crime-and-law.md, 7)
    Step("crime", MARKED, lambda t: crime_consequences(t.now, t.all, revision=t.revision),
         after=("law", "undertakings_told")),
    # a look put to the hero by a law (stealth-and-intrigue.md, 8.2), once every report of the turn is in
    Step("guise_tied", ASKS, lambda t: guise_tied(t.now), after=("crime",)),
    # and what it is to those there who took the hero for that look (the same, 7)
    Step("names_heard", MARKED, lambda t: (names_heard(t.now), []), after=("guise_tied",)),
    # a taboo broken by a committed act (belief-and-culture.md, 5.1), before anyone is said to see it
    Step("taboos", MARKED, lambda t: taboos_broken(t.now, t.all), after=("crime",)),
    # what the world's people saw the hero do, and the promises a quest of theirs ending settled (memory.md)
    Step("witnessed", MARKED, lambda t: (witnessed(t.now, t.all, revision=t.revision, seen=t.seen), []),
         after=("wayside", "taboos", "asks")),
    # what the witnesses not of the party make of it, by their creed and culture (belief, 7.2)
    Step("belief_judging", MARKED, lambda t: belief_judging(t.now, t.all), after=("witnessed",)),
    # a pilgrimage's arrival, a fast kept or broken, sanctuary left or forfeit (belief, 6); ``start`` is where the hero's
    # chosen eating falls against a fast's day (6.2)
    Step("belief_course", NO_ONE, lambda t: belief_course(t.now, t.all, start=t.start)),
    # the members' bond (party.md, 2): the deeds they saw, judged; warnings, leaving, a hireling's offer
    Step("party_deeds", NO_ONE, lambda t: party_deeds(t.now, t.all, revision=t.revision),
         after=("witnessed", "belief_judging")),
    # what those deeds showed them of how the hero acts (conduct-and-character.md, 7)
    Step("company", NO_ONE, lambda t: company(t.now, t.all, before=t.before, player=t.player), after=("party_deeds",)),
    # what the hero's own deeds say of them, seen or not (conduct-and-character.md, 3); after the company's, for it counts
    # the same deeds and then holds them as counted
    Step("conduct", NO_ONE, lambda t: conduct_moved(t.now, t.all, before=t.before, player=t.player), after=("company",)),
    # affection (party.md, 10): from what the turn did, the deeds' bond moves among it; no bond
    Step("romance", HANDED, lambda t: romance_consequences(t.now, t.all, revision=t.revision, whom=t.whom),
         after=("party_deeds",)),
    # family (family.md, 3): the ties that follow from romance's vows and endings
    Step("family", HANDED, lambda t: family_consequences(t.now, t.all, revision=t.revision, seen=t.seen, whom=t.whom),
         after=("romance",)),
    # the brokers' answers to every quest ended and offence identified this turn (guilds-and-fixers.md, 9)
    Step("broker_outcomes", ASKS, lambda t: broker_outcomes(t.now, t.all), after=("layer_bottoms", "crime")),
    # the hero's deeds as word, after every step that makes one (news-and-reputation.md, 3)
    Step("word", ASKS, lambda t: word_deeds(t.now, t.all, seen=t.seen, revision=t.revision),
         after=("crime", "witnessed", "belief_course", "family", "broker_outcomes")),
    # a guard on duty who doesn't take a covered face (stealth-and-intrigue.md, 5)
    Step("uncover", ASKS, lambda t: asked_to_uncover(t.now, t.all)),
    # the guise worn ends where the turn took it off the hero (the same, 4); after every step that reads whom the hero was
    # taken for
    Step("guise_ends", ASKS, lambda t: guise_ends(t.now, t.all), after=("word", "uncover")),
    # and the hiding place left, or fought from (the same, 10)
    Step("hiding_ends", ASKS, lambda t: (hiding_ends(t.now), []), after=("word", "uncover")),
    # the talk within the hero's earshot, after every other step that writes what is talked of, so a deed done this turn
    # can be and the turn's banter is a thread (ambient-talk.md, 8); never in a world-tick turn
    Step("conversations", ASKS, lambda t: conversations(t.now, t.all, revision=t.revision, player=t.player),
         after=("word",)),
    # what a campaign from before the trades is told of them, once (professions.md, 10.1)
    Step("trades_told", NO_ONE, lambda t: told_of_trades(t.now)),
    # why a fact the hero learned came about, said last
    Step("causes", NO_ONE, lambda t: ([], causes_learned(t.now, t.work.facts.knew, [*t.told, *t.work.lines])),
         after=("facts_lead_on", "conversations", "trades_told")),
)


__all__ = ["ASKS", "HANDED", "MARKED", "NO_ONE", "STEPS", "Step", "TurnSoFar"]
