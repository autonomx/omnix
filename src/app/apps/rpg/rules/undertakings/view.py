"""What a turn's report may carry of the world's people's doings (docs/rpg/design/undertakings.md, section 14, "What
leaves the server"). Pure.

The save doesn't go to the browser, and the player's view sends only named parts, so the new section is hidden by
itself. A turn's report is the other way round: it sends every change whole unless a rule trims it. So:

- **every change of this plan is left out**, from the changes and from the changed sections (``HIDDEN``): even a
  bare type would say someone had begun something;
- **the world's time is one piece**: each piece of the scheduler reports its minutes, so a cut at two in the morning
  would show as two and four hours; the report has one ``WorldTicked`` with the turn's total;
- **where people went** is reported only for people coming to or leaving the hero's place;
- **coin moved to or from a pot** is left out, and so is a strongbox filled or emptied because somebody else opened
  it (``StrongboxRolled`` and ``StrongboxTaken`` marked ``others``);
- **a site invented for the hero to find** goes unsaid until they find it (finds-and-old-stories.md, 4.4).

``reported`` is what ``narration/presentation/turn_outcome.py`` sends, before ``quest/story.public_change``.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.safe_values import safe_list as _l
from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, places_book
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    ActNoticed,
    ArcJobWanted,
    AreaDetailed,
    AspirationLearned,
    AspirationMoved,
    BuildingClosed,
    BuildingGiven,
    BuildingOpened,
    BuildingRevised,
    CaptiveFreed,
    CaptiveTaken,
    CaptiveTold,
    CaptorsGone,
    CaravanRobbed,
    ChangesSeen,
    CharacterChanged,
    CharacterKept,
    CharacterNoted,
    ClueLost,
    CombatAdvanced,
    CompanionHpChanged,
    CompanionLevelled,
    CompanionPicked,
    CompanionSaw,
    ConditionsChanged,
    ConductMoved,
    DecisionDelayed,
    DecisionSetAside,
    DeedCounted,
    DoubtActed,
    DoubtAnswered,
    DoubtRaised,
    GoodsHeld,
    GroundBurnt,
    GuiseLooked,
    GuiseTied,
    HeroPartChanged,
    HomeMoved,
    IncidentKnown,
    InventionAdded,
    KinLearned,
    KinNewsNamed,
    KinNewsSent,
    KnowledgeForgotten,
    LaterFactSet,
    LaterFactSettled,
    LayerAdded,
    LayerWriting,
    LessonsAgreed,
    LessonsCounted,
    LessonsEnded,
    LifeStoriesKept,
    LifeStoryTold,
    LooseEndCold,
    MarketGoodsMoved,
    MeetingsPlanned,
    MemberChanged,
    MemberNeedsChanged,
    MemoryNoted,
    NatureEventBegan,
    NatureEventChanged,
    NatureEventForgotten,
    NewsHeard,
    OffenceIdentified,
    OtherActCommitted,
    OtherActMoved,
    OtherDoerMoved,
    OthersPetitioned,
    Overheard,
    PeaceMoved,
    PersonDied,
    PlaceCleared,
    PlaceConditionChanged,
    PlaceConditionKnown,
    PlaceRaised,
    PlanChanged,
    PrivateHeard,
    PushedBack,
    QuestBottomReached,
    QuestTimeHeld,
    QuestionHeard,
    RegardChanged,
    ReportMade,
    RoadWatched,
    SettlementLeft,
    SettlementWoke,
    SightSeen,
    SpotAdded,
    StandingChanged,
    StateChange,
    StepPlanned,
    StepTaken,
    StrongboxRolled,
    StrongboxTaken,
    TakenFor,
    TieMoved,
    TradeLevelMoved,
    TroubleBegan,
    TroubleEased,
    TroubleSettled,
    UndertakingBegan,
    UndertakingEnded,
    UndertakingLearned,
    UndertakingSettled,
    VentureClosed,
    VentureOpened,
    WhereaboutsChanged,
    WindowOpened,
    WordCaravansRead,
    WordDropped,
    WordMade,
    WordTransmitted,
    WorkChanged,
    WorldTicked,
)
from app.apps.rpg.foundation.state.coin_book import POT_PREFIX
from app.apps.rpg.foundation.state.facts_book import known_as_it_is
from app.apps.rpg.foundation.state.party_book import members_away
from app.apps.rpg.foundation.state.word_book import heard, words
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.combat.told import fight_told
from app.apps.rpg.rules.economy import works
from app.apps.rpg.rules.intrigue.captives import missed, unknown_place
from app.apps.rpg.rules.places.works_told import is_heros
from app.apps.rpg.rules.unfound import still_hidden

# Every change this plan adds, and whether the report carries it: ``UndertakingLearned`` and ``HeroPartChanged`` are
# sent, as the hero has them; the rest are not, what members hold against the hero least of all. The payload test
# walks this.
HIDDEN = (TroubleBegan, TroubleSettled, TroubleEased, RoadWatched, UndertakingBegan, StepPlanned, StepTaken, UndertakingSettled,
          UndertakingEnded, SettlementWoke, CharacterKept, VentureOpened, VentureClosed, WorkChanged, PlanChanged,
          MemberChanged, OtherActCommitted, OtherActMoved, OtherDoerMoved, DoubtRaised, DoubtAnswered, DoubtActed,
          WindowOpened, TieMoved, MeetingsPlanned, PeaceMoved,  # social life's too (social-life.md, section 11)
          AspirationMoved, TradeLevelMoved, LessonsAgreed, LessonsCounted, LessonsEnded,
          SettlementLeft, ChangesSeen,  # and npc-lives.md's, but AspirationLearned (section 10)
          LifeStoriesKept, LifeStoryTold,  # what a life story keeps: its card shows it (life-stories.md, section 4)
          CaravanRobbed, OthersPetitioned, HomeMoved, GoodsHeld,  # and the later kinds' (rob; organize, lives-that-change.md)
          LaterFactSet, LaterFactSettled,  # and what waits for its day (delayed-consequences.md, section 3)
          DeedCounted,  # a deed that will lead to something, by its author's name for it (section 5)
          ConductMoved,  # the hero's conduct holds the numbers (conduct-and-character.md, section 4)
          CharacterChanged, CharacterNoted, CompanionSaw,  # and what changes people says why (section 8)
          GuiseLooked, TakenFor, GuiseTied,  # and who was fooled by a look (stealth-and-intrigue.md, section 16)
          # what a noticer means to do and what the law and the kin were told: beside a look, what is missing from
          # them says who was fooled (the same)
          ActNoticed, ReportMade, DecisionSetAside, DecisionDelayed, IncidentKnown, KinNewsSent, KinLearned,
          KinNewsNamed, NewsHeard,
          PlaceConditionChanged,  # and a fire far off, before its news (building-and-places.md, section 14)
          CaptorsGone,  # and that those who held somebody have left (the same, section 15)
          # and a flood or a fire before anyone tells of it, with its whole course, the ground it burnt, and the time
          # of a quest it holds: what the hero knows of one is ``NatureEventKnown`` (living-nature.md, sections 4 and 6)
          NatureEventBegan, NatureEventChanged, NatureEventForgotten, GroundBurnt, QuestTimeHeld)
# What of a fight the hero isn't shown: which look the watch wants, and the one a foe was let go by (the same, 16).
FIGHT_PRIVATE = frozenset({"guise", "settled_look"})
# deep-quests.md, 6; and what the game master is asked for: a growth is asked for once a quest has no more under it
DEEPER = (QuestionHeard, PushedBack, LayerAdded, LayerWriting, SpotAdded, QuestBottomReached, ClueLost, LooseEndCold, SightSeen,
          KnowledgeForgotten, ArcJobWanted)
OPENED_BY_OTHERS = (StrongboxRolled, StrongboxTaken)  # left out when ``others`` says somebody else opened it
BUILDING = (BuildingOpened, BuildingGiven, BuildingRevised, BuildingClosed)  # sent as ``_work_known`` says
SENT: tuple[type, ...] = (UndertakingLearned, HeroPartChanged, AspirationLearned)  # the hero has them (section 14)


def _here(document: Mapping[str, Any] | None) -> str:
    return routines.hero_location(_d(_sections.simulation_state_of(_d(document)))) if document else ""


def _was_at(document: Mapping[str, Any] | None, npc_id: str) -> str:
    simulation = _d(_sections.simulation_state_of(_d(document)))
    return _s(_d(_d(_sections.npc_index_of(simulation)).get(npc_id)).get("location_id"))


def _pot(account: Any) -> bool:
    return _s(account).startswith(POT_PREFIX)


def _of_one_away(change: StateChange, away: frozenset[str]) -> bool:
    """Whether a change says how a companion out of the hero's sight is now, or what they have become."""
    if isinstance(change, ConditionsChanged):
        return change.actor_id in away
    return isinstance(change, (CompanionHpChanged, CompanionLevelled, CompanionPicked, MemberNeedsChanged)) and change.npc_id in away


def reported(changes: Sequence[StateChange], *, before: Mapping[str, Any] | None,
             after: Mapping[str, Any] | None) -> list[StateChange]:
    """The turn's changes as its report may carry them, in order; the world's time once, where the first was."""
    places = {place for place in (_here(before), _here(after)) if place}
    told = _d(_sections.simulation_state_of(_d(after)))
    facts = _d(_sections.world_facts_of(told))
    unheard = {_s(change.word.get("id")) for change in changes if isinstance(change, WordMade)
               and _holds_news(change.word)} | {word_id for document in (before, after) for word_id, word in words(
                   _d(_sections.simulation_state_of(_d(document)))).items() if _holds_news(word)}
    unheard = {word_id for word_id in unheard if not heard(told, word_id)}

    unknown = unknown_place(told) | unknown_place(_d(_sections.simulation_state_of(_d(before))))
    away = members_away(told)
    out: list[StateChange] = []
    ticked: list[WorldTicked] = []
    tick_at = -1
    for change in changes:
        if isinstance(change, (*HIDDEN, *DEEPER)) or (isinstance(change, OPENED_BY_OTHERS) and change.others) or (
                isinstance(change, PrivateHeard) and change.npc_id != "hero") or (  # another's private thing
                isinstance(change, Overheard) and not change.won):  # nor that there was something to hear
            continue
        if _of_one_away(change, away):
            continue
        if isinstance(change, (InventionAdded, AreaDetailed)) and still_hidden(told, change.entry_id):
            continue
        if isinstance(change, PlaceConditionKnown):  # what the hero knows of the buildings, not when they left
            if change.places or change.seen_sound:
                out.append(change.model_copy(update={"left": {}}))
            continue
        if isinstance(change, BUILDING) and not _work_known(change, before, after):
            continue
        if isinstance(change, (PlaceRaised, PlaceCleared)) and not _place_known(change, before, after):
            continue
        if isinstance(change, StandingChanged) and any(
                fact in facts and not known_as_it_is(facts[fact]) for fact in change.source.split(",")):
            out.append(change.model_copy(update={"source": ""}))  # the number moves on the day, the reason waits
            continue
        if isinstance(change, (WordMade, WordTransmitted, WordDropped, WordCaravansRead)):
            kept = _of_words_known(change, unheard)
            if kept is not None:
                out.append(kept)
            continue
        if isinstance(change, ActCommitted):  # who saw it and what they mean to do is theirs
            out.append(change.model_copy(update={"decisions": [], "present": [], "guise": {}}))
            continue
        if isinstance(change, CombatAdvanced):  # nor where anybody stands: the map's answer tells what they see of it
            out.append(change.model_copy(update={"combat_state": {
                key: value for key, value in fight_told(change.combat_state).items() if key not in FIGHT_PRIVATE}}))
            continue
        if isinstance(change, OffenceIdentified):  # "by a witness" would say that somebody there wasn't fooled
            out.append(change.model_copy(update={"how": "witness"}))
            continue
        if isinstance(change, (CaptiveTaken, CaptiveTold)):
            kept = _of_a_captive(change, before, after)
            if kept is not None:
                out.append(kept)
            continue
        if isinstance(change, (PersonDied, CaptiveFreed)) and change.npc_id in unknown:
            out += _of_one_unseen(change, places, before)
            continue
        if isinstance(change, MemoryNoted) and change.guise:  # whom they took the hero for (stealth-and-intrigue.md, 16)
            continue
        if isinstance(change, RegardChanged) and (change.guise or change.held):
            if change.guise:  # said of the look or the name, and never that they know better
                out.append(change.model_copy(update={"held": False, "guise": {
                    key: value for key, value in change.guise.items() if key != "look"}}))
            continue
        if isinstance(change, WorldTicked):
            if tick_at < 0:
                tick_at = len(out)
            ticked.append(change)
            continue
        if isinstance(change, WhereaboutsChanged):
            people = tuple(row for row in change.people if row.npc_id not in unknown and (
                row.location_id in places or _was_at(before, row.npc_id) in places))
            if people:
                out.append(change.model_copy(update={"people": people}))
            continue
        if isinstance(change, MarketGoodsMoved) and any(_pot(row.get("from")) or _pot(row.get("to"))
                                                          for row in change.transfers):
            transfers = [row for row in change.transfers if not (_pot(row.get("from")) or _pot(row.get("to")))]
            if transfers or change.moves or change.keeps:
                out.append(change.model_copy(update={"transfers": transfers}))
            continue
        out.append(change)
    if ticked:
        out.insert(tick_at, _one_tick(ticked))
    return out


def _work_known(change: BuildingOpened | BuildingGiven | BuildingRevised | BuildingClosed,
                before: Mapping[str, Any] | None, after: Mapping[str, Any] | None) -> bool:
    """Whether the report tells of a building work: the hero's own, or one in the settlement they are in
    (building-and-places.md, section 14)."""
    from app.apps.rpg.rules.economy.market_trade import book_of, market_here

    told = [_d(_sections.simulation_state_of(_d(document))) for document in (after, before) if document]
    row = next((found for simulation in told if (found := works.rows(book_of(simulation)).get(change.work_id))), {})
    return is_heros(row) or bool(row) and any(market_here(simulation) == _s(row.get("settlement")) for simulation in told)


def _place_known(change: PlaceRaised | PlaceCleared, before: Mapping[str, Any] | None,
                 after: Mapping[str, Any] | None) -> bool:
    """Whether the report tells that a building went up or came down: the hero's own, or in the settlement they are in."""
    from app.apps.rpg.rules.economy.market_trade import market_here
    from app.apps.rpg.rules.economy.property import holdings

    told = [_d(_sections.simulation_state_of(_d(document))) for document in (before, after) if document]
    if isinstance(change, PlaceRaised):
        mine, settlement = change.row.get("owner_id") == "player", _s(_d(change.row.get("land")).get("settlement"))
    else:
        parts = [_d(_sections.place_works_of(simulation)) for simulation in told]
        cleared = (places_book.rows(part, places_book.CLEARED).get(change.place_id) for part in parts)
        gone = _d(next(filter(None, cleared), None))
        mine = any(row.get("place_id") == change.place_id for simulation in told for row in holdings(simulation).values())
        settlement = _s(gone.get("settlement"))
    return mine or bool(settlement) and any(market_here(simulation) == settlement for simulation in told)


def _holds_news(word: Mapping[str, Any]) -> bool:
    """Whether a word gives away what the hero hasn't heard: a fact, or what became of a building."""
    return bool(word.get("facts") or word.get("place_told"))


def _of_a_captive(change: CaptiveTaken | CaptiveTold, before: Mapping[str, Any] | None,
                  after: Mapping[str, Any] | None) -> StateChange | None:
    """Somebody taken or heard of, without the place while the hero doesn't know it; and not at all one who isn't of
    the party and wasn't there to be seen taken (stealth-and-intrigue.md, section 16)."""
    if isinstance(change, CaptiveTold):
        return change if change.known else change.model_copy(update={"place_id": ""})

    simulation = _d(_sections.simulation_state_of(_d(before)))
    if change.npc_id not in {*routines.companions(simulation), *routines.present_now(simulation)[1],
                             *routines.companions(_d(_sections.simulation_state_of(_d(after))))}:
        return None
    return change if change.known else change.model_copy(update={"place_id": ""})


def _of_one_unseen(change: PersonDied | CaptiveFreed, places: set[str], before: Mapping[str, Any] | None
                   ) -> list[StateChange]:
    """Somebody held out of the hero's knowledge who died or got away: nothing of one the hero doesn't know to be held,
    and never where it was, but for what happened where the hero is."""
    key = "place" if isinstance(change, PersonDied) else "place_id"
    if getattr(change, key) in places:
        return [change]
    known = missed(_d(_sections.simulation_state_of(_d(before))), change.npc_id)
    return [change.model_copy(update={key: ""})] if known else []


def _of_words_known(change: WordMade | WordTransmitted | WordDropped | WordCaravansRead, unheard: set[str]
                    ) -> StateChange | None:
    """A change of the world's word without the words of a fact the hero hasn't heard: such a word is its fact's line,
    and its id names the deed that waited (delayed-consequences.md, section 3). None when nothing is left of it."""
    if isinstance(change, WordMade):
        if _s(change.word.get("id")) in unheard:
            return None
        # whom its witnesses took the hero for is theirs to know (stealth-and-intrigue.md, 16)
        return change if "guise" not in change.word else change.model_copy(
            update={"word": {key: value for key, value in change.word.items() if key != "guise"}})
    if isinstance(change, WordTransmitted):
        return None if change.word_id in unheard else change
    if isinstance(change, WordDropped):
        ids = [word_id for word_id in change.word_ids if word_id not in unheard]
        return change if ids == change.word_ids else change.model_copy(update={"word_ids": ids}) if ids else None
    taken = {caravan: {**load, "words": [row for row in _l(load.get("words")) if _s(_d(row).get("word")) not in unheard]}
             for caravan, load in change.taken.items()}
    return change.model_copy(update={"taken": taken})


def _one_tick(ticked: Sequence[WorldTicked]) -> WorldTicked:
    """The world's time as one piece: the sections as the last left them, the turn's minutes and events together."""
    simulation: dict[str, Any] = {}
    runtime: dict[str, Any] = {}
    minutes = 0
    events: list[Any] = []
    summary: dict[str, Any] = {}
    clock = [change for change in ticked if "environment" in change.simulation]  # a piece's clock, once a piece
    for change in ticked:
        simulation.update(change.simulation)
        runtime.update(change.runtime)
        if change in clock or not clock:
            minutes += int(_d(change.summary).get("minutes") or 0)
        events += list(_d(change.summary).get("event_ids") or ())
        summary.update({key: value for key, value in _d(change.summary).items() if key not in ("minutes", "event_ids")})
    summary["minutes"] = minutes
    if events:
        summary["event_ids"] = events
    return WorldTicked(simulation=simulation, runtime=runtime, summary=summary)


__all__ = ["DEEPER", "FIGHT_PRIVATE", "HIDDEN", "OPENED_BY_OTHERS", "SENT", "reported"]
