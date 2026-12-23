"""The reducer: the one place campaign state changes (RQ-1.2, roadmap §4.1).

``reduce(document, changes)`` applies a turn's changes to a copy of the document and returns it with the JSON
Patch (RFC 6902) of exactly what it wrote. The patch is built from the writes, not by diffing documents, and
``apply_state_delta(document, patch)`` gives the same document (the property test checks it). The reducer
writes the paths the sections own (``sections.SECTION_PATHS``), in today's (v6) layout: the simulation's
stores, and the play screen's projections of them (the sheet's purse and pack, ``state.quests``) until RQ-2
retires the projections.

The reducer decides nothing: a change the document cannot take (removing an item the pack does not hold, a
quest it does not know) raises ``ChangeRejected``; resolvers check before they propose.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from . import coin_book as _book
from . import facts_book as _facts_book
from . import broker_book as _broker_book
from . import law_book as _law_book
from . import family_book as _family_book
from . import belief_book as _belief_book
from . import jobs_book as _jobs_book
from . import aspirations_book as _aspirations_book
from . import social_book as _social_book
from . import undertakings_book as _undertakings_book
from . import kinship as _kinship
from .sections import Purse, copper_in

from .bond import HISTORY_KEPT, tier
from .affection import AFFECTION_MOST, ROMANCE_KEPT, STAGE_WORDS, affection_held, romance_default, romance_held
from .member_path import (
    PICK_HEALTH, PICKS, POWER_PICK, POWERS_MOST, picks_taken, picks_waiting, power_back_at, powers_held,
)
from .changes import (
    AnathemaDeclared, AnathemaLifted, CreedFounded, SchismRecorded,
    BoardLapsed,
    BoardPosted,
    CharacterChanged,
    CharacterNoted,
    CompanionSaw,
    ConductMoved,
    BriefLapsed,
    BriefPending,
    BriefRefused,
    BrokerFaded,
    BrokerKeeperSet,
    BrokerMembershipChanged,
    BrokerReportRequested,
    BrokerTestRecorded,
    GradeChanged,
    GroupMemberAdded,
    JobCompleted,
    JobEnded,
    JobLoud,
    JobTaken,
    JobTakenByOthers,
    JobWithdrawn,
    JobWordsWritten,
    OpportunitiesCompacted,
    OpportunityClaimed,
    OpportunityEnded,
    OpportunityRegistered,
    OwedCollected,
    PromotionOffered,
    PromotionWithdrawn,
    PushApplied,
    RenownChanged,
    StoryPrepared,
    SubjectClosed,
    WordsDue,
    WordsRefused,
    WorkersNamed,
    WorkChanged,
    TroubleBegan,
    TroubleSettled,
    UndertakingBegan,
    StepPlanned,
    StepTaken,
    UndertakingSettled,
    UndertakingEnded,
    SettlementWoke,
    CharacterKept,
    VentureOpened,
    VentureClosed,
    PlanChanged,
    MemberChanged,
    UndertakingLearned,
    HeroPartChanged,
    DoubtRaised,
    DoubtAnswered,
    DoubtActed,
    MeetingsPlanned,
    PrivateHeard,
    AspirationMoved,
    TradeLevelMoved,
    LessonsAgreed,
    LessonsCounted,
    LessonsEnded,
    AspirationLearned,
    ChangesSeen,
    GoodsHeld,
    HomeMoved,
    SettlementLeft,
    TieMoved,
    WindowOpened,
    OtherActCommitted,
    OtherActMoved,
    OtherDoerMoved,
    CombatantHpChanged,
    CombatStarted,
    CombatEnded,
    CompanionFlagged,
    CompanionJoined,
    CompanionKindChanged,
    CompanionDied,
    CompanionLeft,
    CompanionPaid,
    CompanionWageMissed,
    CompanionOrdered,
    PartyReacted,
    PairRegardChanged,
    UltimatumAnswered,
    UltimatumOpened,
    PersonFinished,
    YieldedSettled,
    CompanionReturned,
    ExperienceGained,
    HpChanged,
    ItemAdded,
    ItemDropped,
    ItemEquipped,
    ItemPickedUp,
    ItemRemoved,
    ItemUnequipped,
    LocationChanged,
    AttributesWorn,
    BodyClocked,
    EffectEnded,
    EffectGained,
    Foraged,
    MaximumsChanged,
    CompanionEquipped,
    CompanionGearReturned,
    CompanionLevelled,
    CompanionPicked,
    MemberPowerUsed,
    DeviceUsed,
    PowerFound,
    PowerLawTold,
    WardOpened,
    WorkingDone,
    TrailChanged,
    EncounterSpotted,
    MemberNeedsChanged,
    NeedsChanged,
    NeedsSet,
    WaterskinChanged,
    PresenceChanged,
    PurseChanged,
    QuestPlaceReached,
    QuestProgressed,
    QUEST_ENDED,
    FactEffectsAdded,
    PersonDeepened,
    PersonProfiled,
    ProfileExtended,
    AskMade,
    AskMet,
    AskGranted,
    AskClosed,
    MannerLanded,
    ThreatAnswered,
    ConversationEnded,
    PopulationFolded,
    MarketGoodsMoved,
    EconomyAdvanced,
    TreasuryRequested,
    DayBegan,
    PolityFounded,
    PolityDissolved,
    LegitimacyMoved,
    SittingAnnounced,
    PolicyDecided,
    PolicyVetoed,
    OfficeFilled,
    RelationCaused,
    AllegianceMoved,
    AuthorityChanged,
    ChallengeResolved,
    PoliticalActDone,
    OthersPetitioned,
    DiplomacyMoved,
    BoardMoved,
    WarMoved,
    HeroPoliticsMoved,
    RUNTIME_POLITIES_MOST,
    RUNTIME_CREEDS_MOST,
    DuesOpened,
    DuesClosed,
    HolderOpened,
    CaravanSpared,
    CaravanRobbed,
    LicenceBought,
    WorkDone,
    ContractTaken,
    ContractSettled,
    EconomicEventStarted,
    HoldingChanged,
    LawRecorded,
    ConversationClosed, ConversationHeard, ConversationJoined,
    RideAdded, RideFuelAdded, RideFuelUsed, RideHireExtended, RideMarked, RideMoved, RideNightsNoted, TripClosed,
    TripEventResolved, TripMoved, TripOpened,
    ActCommitted, ActNoticed, AlertClosed, ArrestOpened, BountyPaid, BountyPosted, BountyWithdrawn, BribeTaken,
    CasesCompacted, DecisionDelayed, DecisionSetAside, EscortChanged, FinePaid, FineRaised, FineRemitted, HeldReturned, HuntersBribed, HushAsked,
    HushSettled, IncidentKnown, ItemsHeld, ItemsReturned, Jailed, LockOpened, OffenceIdentified, OffenceSettled,
    PersonDelivered, PocketTried, Released, ReportMade, StandingLost, StandingRecovered, StopMade, StrongboxRolled,
    StrongboxTaken, VisitChanged, WarnedOff, WatchAlerted, WatchArrived,
    LoanChanged,
    WaysideCardAdded,
    EncounterOpened,
    EcologyAdvanced,
    EncounterAdvanced,
    ChildBorn,
    HeroKinMade,
    ChildNamed,
    EncounterEnded,
    EstateSettled,
    ArcActLinked,
    ArcCandidateDropped,
    ArcCandidateKept,
    ArcCrossed,
    ArcDormant,
    ArcEnded,
    ArcFaded,
    ArcFormed,
    ArcGroundChanged,
    ArcJobWanted,
    ArcMerged,
    ArcProgressed,
    ArcRecorded,
    ArcResumed,
    ArcRetitled,
    ArcRevealed,
    ArcSequelAnswered,
    ArcSequelOffered,
    ArcStalled,
    ArcStarted,
    ArcWoke,
    ArcWoven,
    ARC_SCOPES,
    ARC_SIDE_THREADS,
    ARC_UNRESOLVED,
    GoalAdded,
    KnowledgeAdded,
    LeadNoted,
    LeadUsed,
    QuestAdded,
    QuestArchived,
    QuestChapterAdded,
    SecretAdded,
    SecretRevealed,
    QuestStatusChanged,
    QuestStepCompleted,
    SkillProgressed,
    StateChange,
    ConditionsChanged,
    DialogueExchanged,
    BeatAdvanced,
    DirectionTracked,
    AreaDetailed,
    EntryMet,
    ItemImproved,
    InventionAdded,
    RoomCleared,
    PersonRead,
    PlaceRead,
    SiteFound,
    RumourHeard,
    RumourSpread,
    WordMade,
    WordTransmitted,
    WordHushed,
    WordHeard,
    LieExposed,
    BoastTried,
    WordDropped,
    WordCaravansRead,
    PersonBorn,
    LivesNamed,
    PersonDied,
    ChallengerMet,
    GuardSet,
    PreferenceNoted,
    DirectionAnswered,
    DirectionGiven,
    DirectionWithdrawn,
    SettingsChanged,
    KNOWING_RANK,
    PhaseEntered,
    standing_band,
    FactClaimed,
    FactLearned,
    FactSet,
    GuiseDropped,
    HeroFound,
    HeroHid,
    Overheard,
    CaptiveFreed,
    CaptiveLed,
    CaptiveTaken,
    CaptiveTold,
    CaptorsGone,
    HelpAsked,
    HelpBrought,
    HelpSpent,
    HearingClosed,
    HearingMoved,
    HearingSet,
    LieFound,
    GuiseLooked,
    GuiseMade,
    GuiseTied,
    GuiseWorn,
    HeroNameHeard,
    TakenFor,
    KnowledgeShared,
    QuestOffered,
    StandingChanged,
    PressuresMoved,
    CombatAdvanced,
    CompanionHpChanged,
    LevelReached,
    DefeatRecorded,
    CampaignEnded,
    JournalWritten,
    RestTaken,
    ServiceReserved,
    ServiceUsed,
    StockTaken,
    TimeAdvanced,
    TradeRemembered,
    MemoryNoted,
    TurnCounted,
    TurnPlayed,
    AbilityEnded,
    AbilityHeld,
    AbilityUsed,
    CheckResolved,
    HotbarChanged,
    InteractionPresented,
    InteractionRecorded,
    InteractionsReplayed,
    LifecycleRecorded,
    MapStateProjected,
    AugmentInstalled,
    AugmentRemoved,
    PointsRefunded,
    PointsSpent,
    LaterFactSet,
    LaterFactSettled,
    DeedCounted,
    LocalMapEntered,
    RegardChanged,
    AffectionChanged,
    RomanceEnded,
    RomanceScene,
    RomanceStageChanged,
    RevisionRestored,
    ResourcesChanged,
    WhereaboutsChanged,
    WorldTicked,
)

JsonPatch = list[dict[str, Any]]
TRADE_LEDGER_KEPT = 50
NEED_MOST = 100  # a need never rises past this (rules/survival.py SURVIVAL_MAX)
# A member's needs in words on the party card, at survival's warning and critical points (rules/survival.py)
_MEMBER_NEED_WORDS = (("hunger", "hungry", "starving"), ("thirst", "thirsty", "parched"), ("fatigue", "weary", "exhausted"))


def member_need_words(row: dict) -> list[str]:
    """How a member's body stands in words (party.md, 4), never numbers: hungry or starving, thirsty or parched,
    weary or exhausted."""
    needs = row.get("needs") if isinstance(row.get("needs"), dict) else {}
    words = []
    for need, warned, worst in _MEMBER_NEED_WORDS:
        value = int(needs.get(need) or 0)
        words += [worst] if value >= 85 else [warned] if value >= 60 else []
    return words
WATERSKIN_ITEM = "item:waterskin"  # the game's waterskin (rules/survival.py reads these)
WATERSKIN_HOLDS = 5  # draughts a waterskin holds
DIALOGUE_EXCHANGES_KEPT = 8
_PLAYER = ("simulation_state", "player_state")
_STORE = _PLAYER + ("inventory_state",)
# Where gear is worn (the store's slots, which combat reads) and what the play screen's sheet calls each.
SLOT_LABELS = {"main_hand": "Weapon", "off_hand": "Shield", "body": "Armor", "head": "Helmet", "cloak": "Cloak",
               "ring": "Ring", "tool": "Tool"}


CHECKS_KEPT = 20  # the recent checks a retry is judged against (checks.md)
_KNOWN = ("simulation_state", "hero_knowledge", "entries")
_DIRECTION = ("simulation_state", "direction")
_SETTINGS = ("simulation_state", "campaign_rules", "settings")
DAYS_KEPT, SCENES_KEPT, WISHES_KEPT = 7, 20, 8  # the game master's counts kept (EV-0)
# The player's directions kept, the standing ones always, then the latest closed (game-master-directions.md).
DIRECTIONS_KEPT = 12
DIRECTIONS_STANDING_STATUSES = frozenset({"waiting", "taken_up", "could_not"})
LEADS_KEPT = 20  # the leads kept, pending and done (dynamic-quests.md, 1)
_FACTS = ("simulation_state", "world_facts")
_LATER = ("simulation_state", "later_facts")
_GOALS = ("simulation_state", "npc_goal_state")
_RUMOURS = ("simulation_state", "active_rumors")
_LAYER = ("simulation_state", "lore_layer", "entries")
_WORLD = ("simulation_state", "world_model")
RUMOURS_KEPT, WORD_SHOWN = 40, 12  # the rumours a campaign keeps going about, and those heard the sheet shows (EV-4)
_WORD = ("simulation_state", "word")  # word (news-and-reputation.md, section 13)


class ChangeRejected(ValueError):
    """A change the document cannot take."""


def _escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


class _Writer:
    """Reads and writes paths of a document copy, and remembers the outermost path of each write."""

    def __init__(self, document: dict[str, Any]) -> None:
        self.document = document
        self.written: list[tuple[str, ...]] = []

    def get(self, path: tuple[str, ...], default: Any = None) -> Any:
        value: Any = self.document
        for key in path:
            if not isinstance(value, dict) or key not in value:
                return default
            value = value[key]
        return value

    def set(self, path: tuple[str, ...], value: Any) -> None:
        holder = self.document
        for depth, key in enumerate(path[:-1]):
            child = holder.get(key)
            if not isinstance(child, dict):
                # A missing (or non-object) parent is created whole: the write is of the parent.
                built: Any = value
                for inner in reversed(path[depth + 1:]):
                    built = {inner: built}
                holder[key] = built
                self.written.append(path[: depth + 1])
                return
            holder = child
        holder[path[-1]] = value
        self.written.append(path)

    def patch(self) -> JsonPatch:
        """One ``add`` per outermost written path, in first-write order, with its final value."""
        outermost: list[tuple[str, ...]] = []
        for path in self.written:
            if path in outermost or any(path[: len(other)] == other for other in outermost):
                continue
            outermost = [other for other in outermost if other[: len(path)] != path]
            outermost.append(path)
        return [{"op": "add", "path": "".join(f"/{_escape(key)}" for key in path), "value": copy_state(self.get(path))}
                for path in outermost]


def _copper(purse: Any) -> int:
    return copper_in(purse)


def _purse(copper: int) -> dict[str, int]:
    return Purse.of_copper(copper).model_dump()


def _items(writer: _Writer) -> list[dict[str, Any]]:
    items = writer.get(_STORE + ("items",))
    return [dict(item) for item in items] if isinstance(items, list) else []


def _key(item: dict[str, Any]) -> str:
    return str(item.get("item_id") or item.get("id") or item.get("name") or "")


def _quantity(item: dict[str, Any]) -> int:
    return int(item.get("qty", item.get("quantity", 1)) or 0)


def _write_items(writer: _Writer, items: list[dict[str, Any]]) -> None:
    writer.set(_STORE + ("items",), items)
    # The play screen's projection of the store (until RQ-2.4 retires it).
    sheet = writer.get(("state", "player", "inventory"))
    previous = {_key(item): item for item in sheet or () if isinstance(item, dict)}
    projected = []
    for item in items:
        public = {**previous.get(_key(item), {}), **{k: v for k, v in item.items() if k != "qty"}}
        public.setdefault("id", _key(item))
        public["quantity"] = _quantity(item)
        projected.append(public)
    writer.set(("state", "player", "inventory"), projected)


def _counted(item: dict[str, Any], quantity: int) -> dict[str, Any]:
    """The stack with ``quantity``: in ``qty``, and in ``quantity`` too where the stack also keeps the sheet's count."""
    return {**item, "qty": quantity, **({"quantity": quantity} if "quantity" in item else {})}


def _take(items: list[dict[str, Any]], item_id: str, quantity: int, owner: str | None = None) -> dict[str, Any]:
    """``quantity`` of the stack ``item_id`` taken; on a floor, of the row whose ``owner`` it is (crime-and-law.md, 6)."""
    for index, item in enumerate(items):
        if _key(item) == item_id and (owner is None or str(item.get("owner") or "") == owner):
            held = _quantity(item)
            if held < quantity:
                raise ChangeRejected(f"the pack holds {held} of {item_id}, not {quantity}")
            taken = _counted(item, quantity)
            if held == quantity:
                items.pop(index)
            else:
                items[index] = _counted(item, held - quantity)
            return taken
    raise ChangeRejected(f"the pack holds no {item_id}")


def _fingerprint(item: dict[str, Any]) -> str:
    gear = item.get("gear")
    return str(gear.get("fingerprint") or "") if isinstance(gear, dict) else ""


def _put(items: list[dict[str, Any]], stack: dict[str, Any]) -> None:
    """``stack`` onto the stack with its id, else a new one; two different instances never merge (gear-and-items.md
    section 3: a merge of two fingerprints is refused, whoever built the id). A device never stacks: each is a row of its
    own, under an id of its own, and keeps its own count of uses (powers.md, 3)."""
    if stack.get("device_uses") or stack.get("disguise_kit"):
        for _one in range(_quantity(stack)):
            base, taken = _key(stack).split("#")[0], {_key(item) for item in items}
            item_id = next(name for name in (_key(stack), base, *(f"{base}#{number}" for number in range(2, len(items) + 3)))
                           if name not in taken)
            items.append({**_counted(stack, 1), "item_id": item_id, **({"id": item_id} if "id" in stack else {})})
        return
    for index, item in enumerate(items):
        if _key(item) == _key(stack) and str(item.get("owner") or "") == str(stack.get("owner") or ""):
            if _fingerprint(item) != _fingerprint(stack):
                raise ChangeRejected(f"{_key(stack)} is a different thing from the {_key(item)} held there")
            items[index] = _counted(item, _quantity(item) + _quantity(stack))
            return
    items.append(stack)


def _member_row(writer: _Writer, npc_id: str) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    """The party, its rows (copies) and the member's own row among them; refused when they are not in it."""
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    row = next((row for row in companions if row.get("npc_id") == npc_id), None)
    if row is None:
        raise ChangeRejected(f"{npc_id} is not in the party")
    return party, companions, row


def _d_inventory(row: dict[str, Any]) -> dict[str, Any]:
    inventory = row.get("inventory")
    return dict(inventory) if isinstance(inventory, dict) else {}


def _member_gear(row: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """A member's things (copies) and what they wear, slot to item id (party.md, 5)."""
    inventory = _d_inventory(row)
    held = [dict(item) for item in inventory.get("items") or () if isinstance(item, dict)]
    worn = {str(slot): str(item_id) for slot, item_id in (inventory.get("equipment") or {}).items() if item_id} \
        if isinstance(inventory.get("equipment"), dict) else {}
    return held, worn


def _unowned(item: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in item.items() if key != "owner"}


def _register_unique(writer: _Writer, gear: dict[str, Any], definition_id: str) -> None:
    """A unique made: recorded in ``uniques_made``; a second one is refused (gear-and-items.md section 5)."""
    if gear.get("unique") is not True:
        return
    made = [str(value) for value in writer.get(_STORE + ("uniques_made",)) or ()]
    if definition_id in made:
        raise ChangeRejected(f"{definition_id} is unique and was made already")
    writer.set(_STORE + ("uniques_made",), [*made, definition_id])


def _ground(writer: _Writer, location_id: str) -> list[dict[str, Any]]:
    stacks = writer.get(("simulation_state", "world_items", "by_location", location_id))
    return [dict(item) for item in stacks] if isinstance(stacks, list) else []


def _quest_rows(writer: _Writer, quest_id: str) -> tuple[list[dict[str, Any]], int]:
    quests = writer.get(("simulation_state", "quest_state", "quests"))
    rows = [dict(row) for row in quests] if isinstance(quests, list) else []
    for index, row in enumerate(rows):
        if quest_id in (row.get("quest_id"), row.get("id")):
            return rows, index
    raise ChangeRejected(f"no quest {quest_id}")


def _lead_revision(lead_id: str) -> int:
    """The revision a lead's id holds (``lead:<revision>:<person>``), 0 when it holds none."""
    parts = str(lead_id).split(":")
    return int(parts[1]) if len(parts) > 2 and parts[1].isdigit() else 0


def _add_knowledge(writer: _Writer, npc_id: str, facts: list[dict[str, Any]]) -> None:
    """Facts added to what ``npc_id`` knows (the world model's ``knowledge``), a fact id once."""
    known = [dict(row) for row in writer.get(_WORLD + ("knowledge",)) or () if isinstance(row, dict)]
    entry = next((row for row in known if row.get("npc_id") == npc_id), None)
    if entry is None:
        entry = {"npc_id": npc_id, "facts": []}
        known.append(entry)
    held = [dict(fact) for fact in entry.get("facts") or () if isinstance(fact, dict)]
    ids = {str(fact.get("fact_id") or "") for fact in held}
    entry["facts"] = [*held, *(fact for fact in facts if str(fact.get("fact_id") or "") not in ids)]
    writer.set(_WORLD + ("knowledge",), known)


def _write_quests(writer: _Writer, rows: list[dict[str, Any]]) -> None:
    writer.set(("simulation_state", "quest_state", "quests"), rows)
    writer.set(("state", "quests"), copy_state(rows))  # the play screen's projection


def _move_hero(writer: _Writer, change: LocationChanged) -> None:
    """Where the hero is, in every copy turn code and the play screen read (RQ-2.1: travel owns them all)."""
    location_id = change.location_id
    previous = str(writer.get(_PLAYER + ("location_id",)) or "")
    for path in (_PLAYER + ("location_id",), _PLAYER + ("current_location_id",), ("simulation_state", "location_id"),
                 ("simulation_state", "current_location_id"), ("simulation_state", "current_location")):
        writer.set(path, location_id)
    if previous and previous != location_id:
        writer.set(("simulation_state", "previous_location"), previous)
        visited = [str(place) for place in writer.get(("simulation_state", "visited_locations")) or ()]
        writer.set(("simulation_state", "visited_locations"),
                   [*visited, *(place for place in (previous, location_id) if place not in visited)])
    travel = writer.get(("simulation_state", "travel_state"))
    if isinstance(travel, dict):
        writer.set(("simulation_state", "travel_state"), {**travel, "current_location_id": location_id})
    party = writer.get(_PLAYER + ("party_state",))
    if isinstance(party, dict) and party.get("companions"):  # the party travels with the hero
        writer.set(_PLAYER + ("party_state",), {**party, "companions": [
            {**companion, "location_id": location_id} if isinstance(companion, dict) else companion
            for companion in party["companions"]]})
    place = _world_place(writer, location_id)
    if place:
        exits = raw_exits if isinstance(raw_exits := place.get("exits"), dict) else {}
        writer.set(("simulation_state", "location_state"), {"current_location_id": location_id,
                                                             "current_location": copy_state(place),
                                                             "available_exits": dict(exits)})
    elif _world_places(writer):  # a spot no place of the world names (a stop on a road): the last place's is gone
        writer.set(("simulation_state", "location_state"), {"current_location_id": location_id,
                                                             "current_location": {}, "available_exits": {}})
    if not change.location_name:
        return
    name = change.location_name
    old_name = str(writer.get(("state", "current_location_name")) or writer.get(("state", "location")) or "")
    writer.set(("simulation_state", "current_location_name"), name)
    writer.set(("simulation_state", "location_name"), name)
    writer.set(("state", "current_location_id"), location_id)
    for key in ("current_location_name", "current_location", "location"):
        writer.set(("state", key), name)
    title = str(writer.get(("state", "title")) or "")
    if old_name and old_name != name and title.endswith(old_name):
        writer.set(("state", "title"), title[: len(title) - len(old_name)] + name)
    world = writer.get(("state", "world"))
    if isinstance(world, dict):
        world = {**world, "current_location_id": location_id, "current_location_name": name}
        region = str(place.get("region_id") or "")
        if region and isinstance(world.get("environment"), dict):
            world["environment"] = {**world["environment"], "region_id": region,
                                    "region_name": str(place.get("region_name") or "")}
            world["region"] = str(place.get("region_name") or world.get("region") or "")
        writer.set(("state", "world"), world)
    context = writer.get(("state", "scene", "environment_context"))
    if isinstance(context, dict):
        writer.set(("state", "scene", "environment_context"), {
            **context, "location_id": location_id, "location_label": name,
            "region_id": str(place.get("region_id") or context.get("region_id") or "")})


_ECONOMY = ("simulation_state", "world_economy")


def _book_moved(writer: _Writer, step) -> None:
    """The world economy's section after ``step`` (``coin_book``); nothing in a campaign that keeps none."""
    book = writer.get(_ECONOMY)
    if not isinstance(book, dict):
        return
    try:
        writer.set(_ECONOMY, step(book))
    except _book.BookRefused as error:
        raise ChangeRejected(str(error)) from error


def _goods_moved(book: dict[str, Any], change: MarketGoodsMoved) -> dict[str, Any]:
    for row in change.transfers:
        payee, amount = str(row.get("to") or ""), int(row.get("amount") or 0)
        book = _book.transfer(book, str(row.get("from") or ""), payee, amount)
        tallied = _book.record(book, payee)
        if row.get("why") == _book.MARKET_TAX and _book.TAX_TODAY in tallied:  # counted toward dues (politics.md, 13)
            book = _book.with_record(book, _book.TREASURIES, payee, {
                **tallied, _book.TAX_TODAY: int(tallied.get(_book.TAX_TODAY) or 0) + amount})
    for row in change.moves:
        book = _book.move_goods(book, str(row.get("holder") or ""), str(row.get("market") or ""),
                                str(row.get("definition") or ""), int(row.get("delta") or 0))
    for holder, keeps in change.keeps.items():
        row = _book.record(book, holder)
        if _book.part_of(book, holder) != _book.HOLDERS:
            raise ChangeRejected(f"no holder {holder}")
        book = _book.with_record(book, _book.HOLDERS, holder, {**row, _book.KEEPS: dict(sorted(keeps.items()))})
    return book


def _holder_opened(book: dict[str, Any], change: HolderOpened) -> dict[str, Any]:
    if _book.part_of(book, change.holder_id):
        raise ChangeRejected(f"{change.holder_id} already has an account")
    book = _book.with_record(book, _book.HOLDERS, change.holder_id, {**change.holder, _book.CASH: 0})
    return _book.transfer(book, change.funded_by, change.holder_id, change.amount) if change.amount else book


def _treasury_requested(book: dict[str, Any], change: TreasuryRequested) -> dict[str, Any]:
    account = _book.treasury_of(change.polity_id)
    row = _book.record(book, account)
    if row.get(_book.POLITY):
        raise ChangeRejected(f"{account} is already a polity's treasury")
    if change.amount and change.funded_by != _book.WORLD_START and not _book.part_of(book, change.funded_by):
        raise ChangeRejected("a polity's treasury is funded from an account, or minted only at the world's start")
    book = _book.opened(book, _book.TREASURIES, account)
    book = _book.with_record(book, _book.TREASURIES, account, {**_book.record(book, account), _book.POLITY: True})
    return _book.transfer(book, change.funded_by, account, change.amount) if change.amount else book


def _dues_opened(book: dict[str, Any], change: DuesOpened) -> dict[str, Any]:
    treasury = _book.treasury_of(change.settlement_id)
    if _book.part_of(book, treasury) != _book.TREASURIES:
        raise ChangeRejected(f"{change.settlement_id} keeps no treasury")
    row = _book.record(book, treasury)
    book = _book.with_record(book, _book.TREASURIES, treasury, {
        **row, _book.TAX_TODAY: int(row.get(_book.TAX_TODAY) or 0),
        _book.DUES: {"share_k": change.share_k, "to": change.payee}})
    return _book.opened(book, _book.TREASURIES, _book.dues_of(change.settlement_id))


def _dues_closed(book: dict[str, Any], change: DuesClosed) -> dict[str, Any]:
    treasury, escrow = _book.treasury_of(change.settlement_id), _book.dues_of(change.settlement_id)
    row = _book.record(book, treasury)
    if _book.TAX_TODAY not in row:
        raise ChangeRejected(f"{change.settlement_id} owes no dues")
    book = _book.with_record(book, _book.TREASURIES, treasury, {
        key: value for key, value in row.items() if key not in (_book.TAX_TODAY, _book.DUES, _book.DUES_OWED)})
    if _book.part_of(book, escrow):
        if not _book.part_of(book, change.payee):
            raise ChangeRejected(f"no account {change.payee} to pay the dues to")
        book = _book.transfer(book, escrow, change.payee, _book.cash_of(book, escrow))
        book = _book.closed(book, escrow)
    return book


_POLITICS = ("simulation_state", "politics")


def _polity(writer: _Writer, change: PolityFounded | PolityDissolved) -> None:
    held = dict(writer.get(_POLITICS) or {})
    polities = dict(held.get("polities") or {})
    if isinstance(change, PolityFounded):
        if change.polity_id in polities:
            raise ChangeRejected(f"{change.polity_id} is already a polity")
        runtime = [row for row in polities.values()
                   if isinstance(row, dict) and (row.get("origin") or {}).get("kind") == "runtime"]
        if (change.polity.get("origin") or {}).get("kind") == "runtime" and len(runtime) >= RUNTIME_POLITIES_MOST:
            raise ChangeRejected("the campaign keeps as many runtime polities as it may")
        polities[change.polity_id] = copy_state(change.polity)
    else:
        row = polities.get(change.polity_id)
        if not isinstance(row, dict) or (row.get("origin") or {}).get("kind") != "runtime":
            raise ChangeRejected(f"{change.polity_id} is no runtime polity")
        polities.pop(change.polity_id)
    writer.set(_POLITICS, {**held, "polities": dict(sorted(polities.items()))})


DECISIONS_KEPT_DAYS = 60


def _political_day(writer: _Writer, change: LegitimacyMoved | SittingAnnounced | PolicyDecided | PolicyVetoed) -> None:
    """A polity's day (politics.md, sections 9 and 11): its legitimacy, its announced matter, a decision (its
    policies, obligations and record) or a veto. Refused for a polity the campaign doesn't keep."""
    held = dict(writer.get(_POLITICS) or {})
    polities = dict(held.get("polities") or {})
    row = polities.get(change.polity_id)
    if not isinstance(row, dict):
        raise ChangeRejected(f"{change.polity_id} is no polity")
    row = copy_state(row)
    if isinstance(change, LegitimacyMoved):
        row.update(legitimacy=change.legitimacy, causes=copy_state(change.causes))
    elif isinstance(change, SittingAnnounced):
        row["matter"] = copy_state(change.matter)
        row.pop("petition", None)  # read into the matter; one made after it waits for the next announcement
        row.pop("people_petition", None)
    else:
        decisions = {key: value for key, value in dict(held.get("decisions") or {}).items()
                     if isinstance(value, dict) and change.day - int(value.get("day") or 0) < DECISIONS_KEPT_DAYS}
        record = ({**copy_state(change.decision), "day": change.day, "polity": change.polity_id}
                  if isinstance(change, PolicyDecided) else
                  {"day": change.day, "polity": change.polity_id, "vetoed": change.proposal, "votes": dict(change.votes)})
        held["decisions"] = dict(sorted({**decisions, f"{change.day}:{change.polity_id}": record}.items()))
        row["next_sitting"] = change.next_sitting
        if "matter" not in row:  # nothing announced: the sitting found its own matter, a petition's pressure in it
            row.pop("petition", None)
            row.pop("people_petition", None)
        row.pop("swayed", None)  # the hero's swayed votes and court decision last one sitting
        row.pop("court", None)
        if isinstance(change, PolicyVetoed):
            row["vetoed"] = change.proposal
        else:
            row.pop("matter", None)
            row.pop("vetoed", None)
            row["legitimacy"] = change.legitimacy
            policies = {scope: dict(value) for scope, value in dict(held.get("policies") or {}).items()
                        if isinstance(value, dict)}
            for scope, values in sorted(change.policies.items()):
                here = policies.get(scope, {})
                for policy, value in sorted(values.items()):
                    if value is None:
                        here.pop(policy, None)
                    else:
                        here[policy] = copy_state(value)
                if here:
                    policies[scope] = dict(sorted(here.items()))
                else:
                    policies.pop(scope, None)
            held["policies"] = dict(sorted(policies.items()))
            if change.obligations:
                obligations = dict(held.get("obligations") or {})
                if set(obligations) & set(change.obligations):
                    raise ChangeRejected("an obligation is requested once")
                held["obligations"] = dict(sorted({**obligations, **copy_state(change.obligations)}.items()))
    polities[change.polity_id] = row
    writer.set(_POLITICS, {**held, "polities": polities})


def _office_filled(row: dict[str, Any], change: OfficeFilled) -> None:
    offices = dict(row.get("offices") or {})
    office = offices.get(change.office_id)
    if not isinstance(office, dict):
        raise ChangeRejected(f"{change.polity_id} has no office {change.office_id}")
    office = copy_state(office)
    if office.get("holder") and office.get("holder") != change.holder and change.how != "heir_waits":
        office["last_holder"] = office["holder"]  # a child waiting for a regent keeps the line's predecessor
    if change.regent:
        if not change.holder or change.regent == change.holder:
            raise ChangeRejected(f"{change.office_id}'s regent must act for another holder")
        office["regent"] = change.regent
    else:
        office.pop("regent", None)
    if change.how in ("came_of_age", "regent") and office.get("holder") == change.holder:
        offices[change.office_id] = dict(sorted(office.items()))  # the regent's term alone: the holder keeps it
        row["offices"] = offices
        return
    office.update(holder=change.holder, how=change.how, since=change.day)
    office.pop("vacant", None)
    if change.holder:
        office.pop("regency", None)
    else:
        office["regency"] = True
    offices[change.office_id] = dict(sorted(office.items()))
    row["offices"] = offices
    backed = dict(row.get("backed") or {})
    if backed.pop(change.office_id, None) is not None:
        if backed:
            row["backed"] = backed
        else:
            row.pop("backed", None)


def _challenge_resolved(held: dict[str, Any], row: dict[str, Any], change: ChallengeResolved) -> None:
    offices = dict(row.get("offices") or {})
    for office_id in [*change.vacated, *change.installed]:
        if not isinstance(offices.get(office_id), dict):
            raise ChangeRejected(f"{change.polity_id} has no office {office_id}")
    for office_id in change.vacated:
        office = copy_state(offices[office_id])
        office.update(last_holder=office.get("holder") or office.get("last_holder") or "", holder="", vacant=True)
        offices[office_id] = dict(sorted(office.items()))
    for office_id, holder in sorted(change.installed.items()):
        office = copy_state(offices[office_id])
        office.update(last_holder=office.get("holder") or "", holder=holder, how=change.challenge, since=change.day)
        office.pop("vacant", None)
        office.pop("regency", None)
        offices[office_id] = dict(sorted(office.items()))
    blocs = dict(row.get("blocs") or {})
    for bloc_id, influence in sorted(change.blocs.items()):
        if isinstance(blocs.get(bloc_id), dict):
            blocs[bloc_id] = {**blocs[bloc_id], "influence": max(0, min(100, influence))}
    row.update(offices=offices, blocs=blocs, legitimacy=change.legitimacy)
    decisions = {key: value for key, value in dict(held.get("decisions") or {}).items()
                 if isinstance(value, dict) and change.day - int(value.get("day") or 0) < DECISIONS_KEPT_DAYS}
    decisions[f"{change.day}:{change.polity_id}:{change.challenge}"] = {
        "day": change.day, "polity": change.polity_id, "challenge": change.challenge, "success": change.success,
        "by": change.by}
    held["decisions"] = dict(sorted(decisions.items()))


def _political_act(row: dict[str, Any], change: PoliticalActDone | OthersPetitioned) -> None:
    if isinstance(change, OthersPetitioned):  # people's own petition (lives-that-change.md, section 4)
        row["people_petition"] = {"issue": change.issue, "who": sorted(set(change.who)), "day": change.day}
    elif change.act == "petition":
        row["petition"] = {"issue": change.subject, "proposal": change.value, "day": change.day}
    elif change.act == "decide":  # the court's decision, for the next sitting
        row["court"] = {"issue": change.subject, "proposal": change.value, "day": change.day}
    elif change.act == "order":
        row["orders"] = dict(sorted({**dict(row.get("orders") or {}), change.subject: change.value}.items()))
    elif change.act == "back":
        row["backed"] = dict(sorted({**dict(row.get("backed") or {}),
                                     change.subject: {"candidate": change.value, "day": change.day}}.items()))
    else:
        swayed = {key: value for key, value in dict(row.get("swayed") or {}).items()
                  if isinstance(value, dict) and int(value.get("until") or 0) >= change.day}
        swayed[change.subject] = {"by": change.act, "toward": change.value, "amount": change.amount,
                                  "until": change.until}
        row["swayed"] = dict(sorted(swayed.items()))


def _politics_moved(writer: _Writer,
                    change: OfficeFilled | AllegianceMoved | AuthorityChanged | ChallengeResolved | PoliticalActDone
                    | OthersPetitioned) -> None:
    """Offices, allegiance, authority, challenges and the hero's acts (politics.md, sections 4, 12 and 18). A change
    naming a polity the campaign doesn't keep is refused."""
    held = dict(writer.get(_POLITICS) or {})
    if isinstance(change, AllegianceMoved):
        table = dict(held.get("allegiance") or {})
        table[change.settlement_id] = {"value": change.value, "low_since": change.low_since}
        held["allegiance"] = dict(sorted(table.items()))
    elif isinstance(change, AuthorityChanged):
        table = dict(held.get("authority") or {})
        here = {**dict(table.get(change.scope) or {}), **change.authority}
        here = {kind: value for kind, value in sorted(here.items()) if value is not None}
        if here:
            table[change.scope] = here
        else:
            table.pop(change.scope, None)
        held["authority"] = dict(sorted(table.items()))
    else:
        polities = dict(held.get("polities") or {})
        row = polities.get(change.polity_id)
        if not isinstance(row, dict):
            raise ChangeRejected(f"{change.polity_id} is no polity")
        row = copy_state(row)
        if isinstance(change, OfficeFilled):
            _office_filled(row, change)
        elif isinstance(change, ChallengeResolved):
            _challenge_resolved(held, row, change)
        else:
            _political_act(row, change)
        polities[change.polity_id] = dict(sorted(row.items()))
        held["polities"] = polities
    writer.set(_POLITICS, held)


_RELATION_RANK = {"peace": 0, "embargo": 1, "rival": 2, "ally": 3, "war": 4}


def _relation_read(standing: dict[str, Any] | None, causes: dict[str, Any]) -> dict[str, Any] | None:
    """A relation row from politics' own standing and its other causes (family.md, section 6, Q-431): the state the
    strongest of them, ``war`` over ``ally`` over ``rival`` over ``embargo`` over ``peace``; None for no relation."""
    if not causes:
        return dict(standing) if standing else None
    base = dict(standing or {"state": "peace"})
    states = [str(base.get("state") or "peace"), *(str(dict(cause).get("state") or "peace") for cause in causes.values())]
    best = max(states, key=lambda state: _RELATION_RANK.get(state, 0))
    return dict(sorted({**base, "state": best, "standing": base, "causes": dict(sorted(causes.items()))}.items()))


def _relations_patched(held: dict[str, Any], patch: dict[str, Any]) -> None:
    """Politics' own relation rows set, a None removing its standing; a row's other causes are kept (Q-431)."""
    if not patch:
        return
    table = dict(held.get("relations") or {})
    for key, row in sorted(patch.items()):
        current = dict(table.get(key) or {})
        causes = dict(current.get("causes") or {})
        standing = None
        if row is not None:
            standing = {name: value for name, value in copy_state(row).items() if name not in ("standing", "causes")}
            if "standing" in row and row.get("state") == current.get("state"):  # a read row written back
                standing["state"] = dict(row.get("standing") or {}).get("state") or standing.get("state")
        out = _relation_read(standing, causes)
        if out is None:
            table.pop(key, None)
        else:
            table[key] = out
    held["relations"] = dict(sorted(table.items()))


def _relation_caused(writer: _Writer, change: RelationCaused) -> None:
    held = dict(writer.get(_POLITICS) or {})
    polities = dict(held.get("polities") or {})
    ends = change.key.split("|")
    if len(ends) != 2 or ends != sorted(ends) or not all(end in polities for end in ends):
        raise ChangeRejected(f"{change.key} is no pair of polities")
    if change.cause is not None and change.cause.get("state") not in _RELATION_RANK:
        raise ChangeRejected(f"{change.cause.get('state')} is no relation")
    table = dict(held.get("relations") or {})
    current = dict(table.get(change.key) or {})
    causes = dict(current.get("causes") or {})
    standing = dict(current.get("standing") or {}) if causes else (current or None)
    if change.cause is None:
        causes.pop(change.cause_id, None)
    else:
        causes[change.cause_id] = copy_state(change.cause)
    if standing == {"state": "peace"}:
        standing = None
    out = _relation_read(standing, causes)
    if out is None:
        table.pop(change.key, None)
    else:
        table[change.key] = out
    held["relations"] = dict(sorted(table.items()))
    writer.set(_POLITICS, held)


def _diplomacy_moved(writer: _Writer, change: DiplomacyMoved) -> None:
    """Relations, vassalages and offers patched, a None removing a row, and the obligations requested (section 15).
    A polity the campaign doesn't keep, or an obligation already requested, is refused."""
    held = dict(writer.get(_POLITICS) or {})
    if not isinstance(dict(held.get("polities") or {}).get(change.polity_id), dict):
        raise ChangeRejected(f"{change.polity_id} is no polity")
    _relations_patched(held, change.relations)
    for part, patch in (("vassalages", change.vassalages), ("offers", change.offers)):
        if not patch:
            continue
        table = dict(held.get(part) or {})
        for key, row in sorted(patch.items()):
            if row is None:
                table.pop(key, None)
            else:
                table[key] = copy_state(row)
        held[part] = dict(sorted(table.items()))
    if change.obligations:
        obligations = dict(held.get("obligations") or {})
        if set(obligations) & set(change.obligations):
            raise ChangeRejected("an obligation is requested once")
        held["obligations"] = dict(sorted({**obligations, **copy_state(change.obligations)}.items()))
    writer.set(_POLITICS, held)


def _patched(held: dict[str, Any], part: str, patch: dict[str, Any]) -> None:
    if not patch:
        return
    table = dict(held.get(part) or {})
    for key, row in sorted(patch.items()):
        if row is None:
            table.pop(key, None)
        else:
            table[key] = copy_state(row)
    held[part] = dict(sorted(table.items()))


def _war_moved(writer: _Writer, change: WarMoved) -> None:
    """A day of war (sections 14 to 16): its parts patched, a None removing a row, and its obligations requested.
    A force of a polity the campaign doesn't keep, or an obligation already requested, is refused."""
    held = dict(writer.get(_POLITICS) or {})
    polities = dict(held.get("polities") or {})
    if change.polity_id not in polities:
        raise ChangeRejected(f"{change.polity_id} is no polity")
    for row in change.forces.values():
        if row is not None and row.get("polity") not in polities:
            raise ChangeRejected(f"{row.get('polity')} is no polity to raise a force")
    for part, patch in (("wars", change.wars), ("forces", change.forces), ("sieges", change.sieges),
                        ("captives", change.captives), ("watch_overlay", change.watch_overlay)):
        _patched(held, part, patch)
    _relations_patched(held, change.relations)
    if change.obligations:
        obligations = dict(held.get("obligations") or {})
        if set(obligations) & set(change.obligations):
            raise ChangeRejected("an obligation is requested once")
        held["obligations"] = dict(sorted({**obligations, **copy_state(change.obligations)}.items()))
    if change.obligations_ended:
        held["obligations"] = {key: row for key, row in dict(held.get("obligations") or {}).items()
                               if key not in set(change.obligations_ended)}
    writer.set(_POLITICS, held)


def _board_moved(writer: _Writer, change: BoardMoved) -> None:
    held = dict(writer.get(_POLITICS) or {})
    polities = dict(held.get("polities") or {})
    row = polities.get(change.polity_id)
    if not isinstance(row, dict) or not isinstance(row.get("shares"), dict):
        raise ChangeRejected(f"{change.polity_id} keeps no shares")
    if change.shares is not None:
        if any(value < 0 for value in change.shares.values()) or sum(change.shares.values()) != sum(
                int(value) for value in row["shares"].values()):
            raise ChangeRejected("a corporation's shares are moved, never made")
        row = {**copy_state(row), "shares": {key: value for key, value in sorted(change.shares.items()) if value}}
        if change.controller:
            row["controller"] = change.controller
        else:
            row.pop("controller", None)
        polities[change.polity_id] = dict(sorted(row.items()))
        held["polities"] = polities
    if change.obligations:
        obligations = dict(held.get("obligations") or {})
        if set(obligations) & set(change.obligations):
            raise ChangeRejected("an obligation is requested once")
        held["obligations"] = dict(sorted({**obligations, **copy_state(change.obligations)}.items()))
    writer.set(_POLITICS, held)


def _caravan_spared(book: dict[str, Any], change: CaravanSpared) -> dict[str, Any]:
    row = (book.get(_book.CARAVANS) or {}).get(change.caravan_id)
    if not isinstance(row, dict) or row.get("state") not in {"travelling", "waiting", "returning"}:
        raise ChangeRejected(f"{change.caravan_id} is not on the road")
    return _book.with_record(book, _book.CARAVANS, change.caravan_id, {**row, "loss_day": None, "wait_loss": None,
                                                                         "spared": True})


def _caravan_robbed(book: dict[str, Any], change: CaravanRobbed) -> dict[str, Any]:
    """Its purse to the robbers, its load lost, the owner's will to send another on the route down as for a loss."""
    row = (book.get(_book.CARAVANS) or {}).get(change.caravan_id)
    if not isinstance(row, dict) or row.get("state") != "travelling":
        raise ChangeRejected(f"{change.caravan_id} is not on the road")
    if not _book.part_of(book, change.to):
        raise ChangeRejected(f"{change.to} is no account")
    out = _book.transfer(book, change.caravan_id, change.to, int(row.get(_book.CASH) or 0))
    row = dict((out.get(_book.CARAVANS) or {}).get(change.caravan_id) or row)
    out = _book.with_record(out, _book.CARAVANS, change.caravan_id, {
        **row, "state": "lost", "ended": change.day, "loss_day": change.day, "wait_loss": None, "robbed": True})
    counters = copy_state(dict(out.get(_book.COUNTERS) or {}))
    losses = dict(counters.get("losses") or {})
    key = f"{row.get('owner') or ''}|{row.get('route') or ''}"
    losses[key] = [*[int(when) for when in losses.get(key) or () if change.day - int(when) < _book.LOSSES_KEPT_DAYS],
                   change.day]  # the economy forgets old ones, as caravans._lose does
    counters["losses"] = dict(sorted(losses.items()))
    ledger = copy_state(dict(out.get(_book.LEDGER) or {}))
    trips = dict(ledger.get(_book.LEDGER_TRIPS) or {})  # every caravan's fate so far: a robbed one is lost
    trips["caravan_lost"] = int(trips.get("caravan_lost") or 0) + 1
    ledger[_book.LEDGER_TRIPS] = dict(sorted(trips.items()))
    return {**out, _book.COUNTERS: counters, _book.LEDGER: ledger}


def _event_started(book: dict[str, Any], change: EconomicEventStarted) -> dict[str, Any]:
    events = dict(book.get(_book.EVENTS) or {})
    if change.event_id in events:
        raise ChangeRejected(f"{change.event_id} is already kept")
    events[change.event_id] = copy_state(change.event)
    return {**book, _book.EVENTS: dict(sorted(events.items()))}


def _licence_bought(book: dict[str, Any], change: LicenceBought) -> dict[str, Any]:
    held = [str(sid) for sid in book.get(_book.LICENCES) or () if isinstance(sid, str)]
    if change.settlement_id in held:
        raise ChangeRejected(f"the hero already holds {change.settlement_id}'s licence")
    return {**book, _book.LICENCES: sorted([*held, change.settlement_id])}


def _work_done(book: dict[str, Any], change: WorkDone) -> dict[str, Any]:
    record = book.get(_book.WORK) if isinstance(book.get(_book.WORK), dict) else {}
    hours = dict(record.get("hours") or {}) if record.get("day") == change.day else {}
    hours[change.employer_id] = int(hours.get(change.employer_id) or 0) + change.hours
    return {**book, _book.WORK: {"day": change.day, "hours": dict(sorted(hours.items()))}}


def _contract_taken(book: dict[str, Any], change: ContractTaken) -> dict[str, Any]:
    if _book.part_of(book, change.contract_id):
        raise ChangeRejected(f"{change.contract_id} is already taken")
    return _book.with_record(book, _book.CONTRACTS, change.contract_id,
                             {**change.record, _book.CASH: 0, "state": "open"})


def _contract_settled(book: dict[str, Any], change: ContractSettled) -> dict[str, Any]:
    row = (book.get(_book.CONTRACTS) or {}).get(change.contract_id)
    if not isinstance(row, dict) or row.get("state") != "open":
        raise ChangeRejected(f"{change.contract_id} is not an open contract")
    if change.outcome == "forfeit":  # the deposit to the goods' owner
        book = _book.transfer(book, change.contract_id, str(row.get("owner") or ""), int(row.get(_book.CASH) or 0))
        row = (book.get(_book.CONTRACTS) or {}).get(change.contract_id)
    return _book.with_record(book, _book.CONTRACTS, change.contract_id, {**row, "state": change.outcome})


_ENDED = {"repaid", "seized", "ended", "sold"}


def _loan_changed(book: dict[str, Any], change: LoanChanged) -> dict[str, Any]:
    loans = dict(book.get(_book.LOANS) or {})
    if str((loans.get(change.loan_id) or {}).get("state") or "") in _ENDED:
        raise ChangeRejected(f"{change.loan_id} has ended")
    loans[change.loan_id] = copy_state(change.record)
    return {**book, _book.LOANS: dict(sorted(loans.items()))}


def _holding_changed(book: dict[str, Any], change: HoldingChanged) -> dict[str, Any]:
    holdings = dict(book.get(_book.HOLDINGS) or {})
    if str((holdings.get(change.holding_id) or {}).get("state") or "") in _ENDED:
        raise ChangeRejected(f"{change.holding_id} has ended")
    holdings[change.holding_id] = copy_state(change.record)
    out = {**book, _book.HOLDINGS: dict(sorted(holdings.items()))}
    if change.profile is not None:  # a business's holder (its deals and margin)
        business = str(change.record.get("business") or "")
        row = (book.get(_book.HOLDERS) or {}).get(business)
        if not isinstance(row, dict):
            raise ChangeRejected(f"{business or 'the holding'} keeps no business")
        out = _book.with_record(out, _book.HOLDERS, business, {**row, "profile": copy_state(change.profile)})
    return out


def _law_recorded(book: dict[str, Any], change: LawRecorded) -> dict[str, Any]:
    law = dict(book.get(_book.LAW) or {})
    law[change.scope] = copy_state(change.record)
    return {**book, _book.LAW: dict(sorted(law.items()))}


def _economy_advanced(writer: _Writer, change: EconomyAdvanced) -> None:
    book = writer.get(_ECONOMY)
    if not isinstance(book, dict):
        raise ChangeRejected("this campaign keeps no world economy")
    last = book.get(_book.LAST_DAY)
    if not isinstance(last, int) or change.from_day != last + 1:
        raise ChangeRejected(f"the economy stands at day {last}: day {change.from_day} is not the next")
    out = dict(book)
    for part, rows in ((_book.HOLDERS, change.holders), (_book.HOUSEHOLDS, change.households),
                       (_book.TREASURIES, change.treasuries), (_book.CONTRACTS, change.contracts)):
        if rows:
            out[part] = {**(book.get(part) if isinstance(book.get(part), dict) else {}), **copy_state(rows)}
    if change.caravans is not None:
        out[_book.CARAVANS] = copy_state(change.caravans)
    if change.events is not None:
        out[_book.EVENTS] = copy_state(change.events)
    out[_book.COUNTERS] = copy_state(change.counters)
    out[_book.LEDGER] = copy_state(change.ledger)
    out[_book.NOTABLE] = copy_state(change.notable)
    out[_book.LAST_DAY] = change.to_day
    writer.set(_ECONOMY, out)


def _world_places(writer: _Writer) -> dict[str, Any]:
    places = writer.get(("simulation_state", "world_model", "locations"))
    return places if isinstance(places, dict) else {}


def _world_place(writer: _Writer, location_id: str) -> dict[str, Any]:
    place = _world_places(writer).get(location_id)
    return dict(place) if isinstance(place, dict) else {}


# Every change type that acts against a person, and where the people are named in it (family.md, section 4, Q-387).
HARMS = ("combat_advanced", "combat_started", "combatant_hp_changed", "person_finished", "person_delivered",
         "threat_answered", "pocket_tried", "war_moved",
         # and what no child is drawn into: the party and its wounds and deaths, and romance (section 4)
         "companion_joined", "companion_hp_changed", "companion_died", "romance_stage_changed", "romance_scene",
         "feud_sworn",  # no child swears a feud: an avenger meets the hero in a fight
         "escort_changed",  # and no child is walked to the law as a wanted person (crime-and-law.md, 14)
         "captive_taken",  # nor carried off in play (stealth-and-intrigue.md, 15)
         "person_died",  # nor dies of age (living-world.md, 4)
         # nothing of the world's people's crimes has a child as doer or victim (undertakings.md, section 7), and no
         # child is in anyone's undertaking (section 4)
         "other_act_committed", "other_doer_moved", "member_changed")
_NAMED_BY_ID = ("person_finished", "person_delivered", "threat_answered", "pocket_tried", "companion_joined",
                "companion_hp_changed", "companion_died", "romance_stage_changed", "romance_scene", "escort_changed",
                "captive_taken", "person_died", "other_doer_moved", "member_changed")


def harmed(change: StateChange) -> list[str]:
    """The people a ``HARMS`` change acts against, nested values included: a fight's person rows, the cells, a
    threat, a pocket, war's captives."""
    if isinstance(change, CombatAdvanced):
        participants = change.combat_state.get("participants") if isinstance(change.combat_state, dict) else None
        return sorted({str(row.get("npc_id")) for row in (participants or {}).values()
                       if isinstance(row, dict) and row.get("npc_id") and row.get("kind") in ("person", None)})
    if isinstance(change, CombatStarted):
        return sorted(str(actor) for actor in change.participants)
    if isinstance(change, CombatantHpChanged):
        return [change.actor_id]
    if change.type in _NAMED_BY_ID:
        return [str(getattr(change, "npc_id", "") or "")]
    if change.type == "feud_sworn":
        return [str(getattr(change, "feud", {}).get("avenger") or "")]
    if change.type == "other_act_committed":
        act = getattr(change, "act", {}) or {}
        doers = act.get("doers") or ()
        return sorted({*(str(npc) for npc in doers), *([str(act["victim"])] if act.get("victim") else [])})
    if isinstance(change, WarMoved):
        return sorted(str(person) for person, row in change.captives.items() if row is not None)
    return []


def _refuse_harm(writer: _Writer, change: StateChange) -> None:
    """No change acts against a child or a youth, whatever path reached the reducer (family.md, 4, Q-387)."""
    if change.type not in HARMS:
        return
    simulation = writer.get(("simulation_state",)) or {}
    minors = [person for person in harmed(change) if _kinship.is_minor(simulation, person)]
    if minors:
        raise ChangeRejected(f"no rule harms a child: {', '.join(minors)}")


def _family(writer: _Writer, change: StateChange) -> None:
    """A family change (family.md, 13): the ``family`` section's, opened when first written."""
    try:
        writer.set(_FAMILY, _family_book.apply(writer.get(_FAMILY) or {}, writer.get(("simulation_state",)) or {},
                                               change))
    except _family_book.FamilyRefused as error:
        raise ChangeRejected(str(error)) from error


_FAMILY = ("simulation_state", "family")


def _estate(writer: _Writer, change: EstateSettled) -> None:
    """A dead person's estate executed by the economy (family.md, 5, Q-401): their account's coin to the heir's
    account (opened for them where they hold none, in the dead's part; always for a child heir, whose kept stall pays
    into it), or to the settlement's treasury; then the estate recorded by family."""
    dead, payee = change.npc_id, change.heir or change.treasury

    def settled(book: dict[str, Any]) -> dict[str, Any]:
        if change.held and change.heir and not _book.part_of(book, change.heir):  # a child's, for what is kept for them
            book = _book.opened(book, _book.part_of(book, dead) or _book.HOLDERS, change.heir)
        if not payee or not change.amount:
            return book
        if _book.cash_of(book, dead) < change.amount:
            raise _book.BookRefused(f"{dead}'s estate holds less than {change.amount}")
        if change.heir and not _book.part_of(book, change.heir):
            book = _book.opened(book, _book.part_of(book, dead) or _book.HOLDERS, change.heir)
        return _book.transfer(book, dead, payee, change.amount)

    _book_moved(writer, settled)
    _family(writer, change)


def _refuse_minor_actor(writer: _Writer, change: StateChange) -> None:
    """No minor is the actor of a creed taken, a rite, a penance, a pilgrimage or sanctuary (belief-and-culture.md,
    section 12, Q-482)."""
    if change.type in _belief_book.ACTED:
        actor = str(getattr(change, "actor", "") or "")
        if actor and _kinship.is_minor(writer.get(("simulation_state",)) or {}, actor):
            raise ChangeRejected(f"no rite binds a child: {actor}")


_BELIEF = ("simulation_state", "belief")
_JOBS = ("simulation_state", "jobs")


def _work(writer: _Writer, change: WorkChanged) -> None:
    """A change of someone's work (undertakings.md, section 3): their row of ``jobs``, one a person of the world."""
    if not isinstance(writer.get(_WORLD + ("npcs", change.npc_id)), dict):
        raise ChangeRejected(f"{change.npc_id} is no person of this world")
    try:
        writer.set(_JOBS, _jobs_book.apply(writer.get(_JOBS) or {}, change))
    except _jobs_book.JobsRefused as error:
        raise ChangeRejected(str(error)) from error


_UNDERTAKINGS = ("simulation_state", "undertakings")
_UNDERTAKING_CHANGES = (TroubleBegan, TroubleSettled, UndertakingBegan, StepPlanned, StepTaken, UndertakingSettled,
                        UndertakingEnded, SettlementWoke, CharacterKept, PlanChanged, MemberChanged,
                        UndertakingLearned, HeroPartChanged, DoubtRaised, DoubtAnswered, DoubtActed,
                        WindowOpened)


def _undertakings(writer: _Writer, change: StateChange) -> None:
    """What the world's people are up to (undertakings.md, section 14): the ``undertakings`` part's, opened when first
    written, with a pot's coin moved in the coin book beside it (section 6)."""
    before = writer.get(_UNDERTAKINGS) or {}
    try:
        after = _undertakings_book.apply(before, change)
    except _undertakings_book.UndertakingsRefused as error:
        raise ChangeRejected(str(error)) from error
    if isinstance(change, CharacterKept):
        people = writer.get(_WORLD + ("npcs",)) or {}
        if any(npc_id not in people for npc_id in change.npc_ids):
            raise ChangeRejected("only the world's people have a character kept")
    if isinstance(change, UndertakingBegan) and _s(change.undertaking.get("pot")):
        pot = _undertakings_book.pot_of(_s(change.undertaking.get("id")))
        if _s(change.undertaking.get("pot")) != pot:
            raise ChangeRejected(f"an undertaking's pot is {pot}")
        if not isinstance(writer.get(_ECONOMY), dict):
            raise ChangeRejected("an undertaking that handles coin needs a world whose economy is on")
        _book_moved(writer, lambda book: _book.opened(book, _book.POTS, pot))
    elif isinstance(change, StepTaken) and change.coins:
        pot = _s(_d(_d(before.get(_undertakings_book.LIVE)).get(change.undertaking_id)).get("pot"))
        if not pot or not change.from_account:
            raise ChangeRejected("coin moves only into an undertaking's own pot, from an account")
        _book_moved(writer, lambda book: _book.transfer(book, change.from_account, pot, change.coins))
    elif isinstance(change, UndertakingEnded):
        pot = _s(_d(_d(before.get(_undertakings_book.LIVE)).get(change.undertaking_id)).get("pot"))
        if pot:  # refused while it holds coin: coin sent to an account the book doesn't know would be destroyed
            _book_moved(writer, lambda book: _book.closed(book, pot))
    writer.set(_UNDERTAKINGS, after)


_SOCIAL = ("simulation_state", "social")


def _social(writer: _Writer, change: StateChange) -> None:
    """The world's people with each other (social-life.md, section 11): the ``social`` part's, opened when first
    written; a tie only between two of the world's people."""
    people = writer.get(_WORLD + ("npcs",)) or {}
    if isinstance(change, TieMoved) and (change.npc_id not in people or change.other_id not in people):
        raise ChangeRejected("a tie is between two of the world's people")
    if isinstance(change, MeetingsPlanned) and not _social_book.people_in(change.meetings) <= set(people):
        raise ChangeRejected("only the world's people meet")
    if isinstance(change, PrivateHeard) and change.npc_id != _social_book.HERO and change.npc_id not in people:
        raise ChangeRejected("only the world's people and the hero hear things")
    try:
        writer.set(_SOCIAL, _social_book.apply(writer.get(_SOCIAL) or {}, change))
    except _social_book.SocialRefused as error:
        raise ChangeRejected(str(error)) from error


_ASPIRATIONS = ("simulation_state", "aspirations")
_ASPIRATION_CHANGES = (AspirationMoved, TradeLevelMoved, LessonsAgreed, LessonsCounted, LessonsEnded, AspirationLearned,
                       SettlementLeft, ChangesSeen)


def _aspirations(writer: _Writer, change: StateChange) -> None:
    """What the world's people want from life (npc-lives.md, section 10): the ``aspirations`` part's, opened when
    first written; only the world's people want, learn and teach."""
    people = writer.get(_WORLD + ("npcs",)) or {}
    named = [getattr(change, "npc_id", "")] + ([_s(change.lesson.get("teacher")), _s(change.lesson.get("pupil"))]
                                              if isinstance(change, LessonsAgreed) else [])
    named += [_s(_d(row).get("npc_id")) for row in change.seen] if isinstance(change, ChangesSeen) else []
    if any(npc and npc not in people for npc in named):
        raise ChangeRejected("only the world's people want, learn and teach")
    try:
        writer.set(_ASPIRATIONS, _aspirations_book.apply(writer.get(_ASPIRATIONS) or {}, change))
    except _aspirations_book.AspirationsRefused as error:
        raise ChangeRejected(str(error)) from error


_HOMES = ("simulation_state", "homes")


def _homes(writer: _Writer, change: HomeMoved | GoodsHeld) -> None:
    """Where the world's people live now and what goods they hold (lives-that-change.md, section 3; Q-720): the
    ``homes`` part's, opened when first written; only the world's people move and hold."""
    from app.apps.rpg.foundation.state import homes_book as _homes_book

    if change.npc_id not in (writer.get(_WORLD + ("npcs",)) or {}):
        raise ChangeRejected("only the world's people move and hold goods")
    try:
        writer.set(_HOMES, _homes_book.apply(writer.get(_HOMES) or {}, change))
    except _homes_book.HomesRefused as error:
        raise ChangeRejected(str(error)) from error


_CONDUCT = ("simulation_state", "conduct")


def _conduct(writer: _Writer, change: ConductMoved) -> None:
    """What the hero's deeds did to their conduct (conduct-and-character.md, section 3): the ``conduct`` part's, by
    its own arithmetic."""
    from app.apps.rpg.foundation.state import conduct_book as _conduct_book

    try:
        writer.set(_CONDUCT, _conduct_book.apply(writer.get(_CONDUCT) or {}, change))
    except _conduct_book.ConductRefused as error:
        raise ChangeRejected(str(error)) from error


_INTRIGUE = ("simulation_state", "intrigue")


def _intrigue(writer: _Writer, change: StateChange) -> None:
    """What the hero hides (stealth-and-intrigue.md, section 16): the ``intrigue`` part's, by its own arithmetic."""
    from app.apps.rpg.foundation.state import intrigue_book as _intrigue_book

    try:
        writer.set(_INTRIGUE, _intrigue_book.apply(writer.get(_INTRIGUE) or {}, change))
    except _intrigue_book.IntrigueRefused as error:
        raise ChangeRejected(str(error)) from error
    if change.type == "guise_tied":  # an arrest by that law under way is the hero's own now (section 8.1)
        combat = _d(writer.get(("simulation_state", "combat_state")))
        if combat.get("guise") and combat.get("guise") == change.look and combat.get("law") == change.to:
            writer.set(("simulation_state", "combat_state"), {key: value for key, value in combat.items() if key != "guise"})
    elif isinstance(change, (CaptiveTaken, CaptiveTold, CaptiveFreed, CaptorsGone)):
        _captives(writer, change)


def _captives(writer: _Writer, change: CaptiveTaken | CaptiveTold | CaptiveFreed | CaptorsGone) -> None:
    """Somebody held or free, in the party and the world (stealth-and-intrigue.md, section 15): a member held has a
    place and isn't with the hero, one freed comes back while there is room, those taken off are present no longer, and
    the road's captors leave the world when they go."""
    if isinstance(change, CaptorsGone):
        _leave_world(writer, change.gone)
        return
    if isinstance(change, CaptiveTaken):
        person = writer.get(_WORLD + ("npcs", change.npc_id))
        if not isinstance(person, dict) or person.get("dead") is True:
            raise ChangeRejected(f"{change.npc_id} is no living person of the world")
        presence = _d(writer.get(("simulation_state", "present_npc_state")))
        gone = {change.npc_id, *((change.by, *change.others) if change.others is not None else ())}
        present = [npc for npc in presence.get("present_npc_ids") or ()]
        if presence.get("location_id") != change.place_id and gone & set(present):
            writer.set(("simulation_state", "present_npc_state"),
                       {**presence, "present_npc_ids": [npc for npc in present if npc not in gone]})
            writer.set(("runtime_state", "current_scene", "present_npc_ids"), [npc for npc in present if npc not in gone])
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    row = next((row for row in companions if row.get("npc_id") == change.npc_id), None)
    if row is None:
        return
    if isinstance(change, CaptiveTaken):
        row.update(waiting_at=change.place_id, waiting_since=change.since)
    elif isinstance(change, CaptiveFreed):
        for key in ("waiting_at", "waiting_since"):
            row.pop(key, None)
        room = sum(1 for other in companions if other is not row and not other.get("waiting_at")) < change.limit
        row.update({"orders": "follow", "stance": "follow"} if change.rejoin and room else
                   {"orders": "stay here", "stance": "stay", "waiting_at": change.place_id, "waiting_since": change.since})
    if not isinstance(change, CaptiveTold):
        writer.set(_PLAYER + ("party_state",), {**party, "companions": companions})
    _show_party(writer)


def _went(row: dict[str, Any], look: Mapping[str, str]) -> None:
    """How the hero went to a quest's giver, on its row: ``hero`` is their bare face under their own name, and leaves
    none (stealth-and-intrigue.md, section 16)."""
    if look.get("look") == "hero":
        row.pop("look", None)
    elif look:
        row["look"] = dict(look)


def _regard_of_a_guise(writer: _Writer, change: RegardChanged) -> None:
    """A person's opinion of whom they take the hero for, or what they keep back of the hero (section 7)."""
    from app.apps.rpg.foundation.state import intrigue_book as _intrigue_book

    day = int(_d(writer.get(("simulation_state", "environment"))).get("absolute_minutes") or 0) // (24 * 60)
    end = change.reason.split(":", 1)[0] in ("completed", "failed", "abandoned", "withdrawn")
    try:
        part, _ = _intrigue_book.regarded(writer.get(_INTRIGUE) or {}, change.npc_id, change.delta,
                                          look=str(change.guise.get("look") or ""), day=day, held=change.held,
                                          name=str(change.guise.get("name") or ""), end=end)
    except _intrigue_book.IntrigueRefused as error:
        raise ChangeRejected(str(error)) from error
    writer.set(_INTRIGUE, part)


def _held_is_out(writer: _Writer, npc_id: str) -> None:
    part = _d(writer.get(_INTRIGUE))
    held = {who: number for who, number in _d(part.get("held")).items() if who != npc_id}
    if len(held) != len(_d(part.get("held"))):
        part = {key: value for key, value in part.items() if key != "held"}
        writer.set(_INTRIGUE, {**part, "held": held} if held else part)


_CHARACTERS = ("simulation_state", "characters")


def _characters(writer: _Writer, change: CharacterChanged | CharacterNoted | CompanionSaw) -> None:
    """What events have made of people (conduct-and-character.md, section 6): the ``characters`` part's, by its own
    book."""
    from app.apps.rpg.foundation.state import character_book as _character_book

    try:
        writer.set(_CHARACTERS, _character_book.apply(writer.get(_CHARACTERS) or {}, change))
    except _character_book.CharacterRefused as error:
        raise ChangeRejected(str(error)) from error


def _venture(writer: _Writer, change: VentureOpened | VentureClosed) -> None:
    """A person's stall (undertakings.md, section 5): its holder in the coin book, its provider and offers at the
    market; on its last close all three go, its last coin to its owner."""
    holder = change.holder_id
    if not isinstance(writer.get(_ECONOMY), dict):
        raise ChangeRejected("a stall needs a world whose economy is on")
    if isinstance(change, VentureOpened):
        live = _d(_d(writer.get(_UNDERTAKINGS) or {}).get(_undertakings_book.LIVE)).get(change.undertaking_id)
        if not isinstance(live, dict) or _s(live.get("kind")) != "venture":
            raise ChangeRejected(f"no venture {change.undertaking_id} under way")
        if writer.get(_WORLD + ("providers", holder)) is not None:
            raise ChangeRejected(f"{holder} already sells")
        pot = _s(live.get("pot"))

        def opened(book: dict[str, Any]) -> dict[str, Any]:
            if _book.part_of(book, holder):
                raise ChangeRejected(f"{holder} already has an account")
            book = _book.with_record(book, _book.HOLDERS, holder, {"profile": dict(change.profile), _book.CASH: 0})
            return _book.transfer(book, pot, holder, change.amount) if change.amount else book

        _book_moved(writer, opened)
        writer.set(_WORLD + ("providers", holder), dict(change.provider))
        writer.set(_WORLD + ("offers", holder), [dict(row) for row in change.offers])
        return
    if not change.final:
        def closing(book: dict[str, Any]) -> dict[str, Any]:
            row = _book.record(book, holder)
            if not row.get("profile"):
                raise ChangeRejected(f"{holder} is no person's stall")
            return _book.with_record(book, _book.HOLDERS, holder, {**row, "profile": dict(change.profile)})

        _book_moved(writer, closing)
        return

    def gone(book: dict[str, Any]) -> dict[str, Any]:
        row = _book.record(book, holder)
        owner = _s(_d(row.get("profile")).get("owner"))
        if any(int(count or 0) > 0 for held in _d(row.get(_book.COUNTS)).values() for count in _d(held).values()):
            raise ChangeRejected(f"{holder} still has stock to sell off")
        cash = _book.cash_of(book, holder)
        book = _book.transfer(book, holder, owner, cash) if cash and owner else book
        return _book.closed(book, holder)

    _book_moved(writer, gone)
    for key in ("providers", "offers"):
        rows = writer.get(_WORLD + (key,))
        if isinstance(rows, dict) and holder in rows:
            writer.set(_WORLD + (key,), {name: row for name, row in rows.items() if name != holder})


def _belief(writer: _Writer, change: StateChange) -> None:
    """A belief change (belief-and-culture.md, section 15): the ``belief`` section's, opened when first written."""
    try:
        writer.set(_BELIEF, _belief_book.apply(writer.get(_BELIEF) or {}, change))
    except _belief_book.BeliefRefused as error:
        raise ChangeRejected(str(error)) from error


def _belief_politics(writer: _Writer, change: StateChange) -> None:
    """Politics' state for belief (belief-and-culture.md, sections 10.2 and 10.3): ``anathemas`` in force, one a
    (polity, subject); ``runtime_creeds`` and ``schisms``, a schism's creed and record."""
    held = dict(writer.get(_POLITICS) or {})
    if isinstance(change, AnathemaDeclared):
        rows = dict(held.get("anathemas") or {})
        key = f"{change.polity_id}|{change.subject}"
        if key in rows:
            raise ChangeRejected(f"{change.subject} is anathema to {change.polity_id} already")
        if not isinstance(dict(held.get("polities") or {}).get(change.polity_id), dict):
            raise ChangeRejected(f"no polity {change.polity_id}")
        rows[key] = {"polity": change.polity_id, "subject": change.subject, "creed": change.creed, "since": change.day,
                     "word": change.word_id}
        held["anathemas"] = dict(sorted(rows.items()))
    elif isinstance(change, AnathemaLifted):
        rows = dict(held.get("anathemas") or {})
        if rows.pop(f"{change.polity_id}|{change.subject}", None) is None:
            raise ChangeRejected(f"{change.subject} is not anathema to {change.polity_id}")
        held["anathemas"] = rows
    elif isinstance(change, CreedFounded):
        creed_id = str(change.creed.get("id") or "")
        founded = dict(held.get("runtime_creeds") or {})
        if not creed_id or creed_id in founded:
            raise ChangeRejected(f"{creed_id or '?'} is no new creed")
        if len(founded) >= RUNTIME_CREEDS_MOST:
            raise ChangeRejected(f"a campaign founds {RUNTIME_CREEDS_MOST} creeds at most")
        founded[creed_id] = copy_state(dict(change.creed))
        held["runtime_creeds"] = founded
    else:
        records = dict(held.get("schisms") or {})
        record_id = str(change.record.get("id") or "")
        if not record_id or record_id in records:
            raise ChangeRejected(f"{record_id or '?'} is no new schism")
        records[record_id] = copy_state(dict(change.record))
        held["schisms"] = records
    writer.set(_POLITICS, held)


def _apply(writer: _Writer, change: StateChange) -> None:  # noqa: C901 - one branch per change type
    _refuse_harm(writer, change)
    _refuse_minor_actor(writer, change)
    if isinstance(change, PurseChanged):
        total = _copper(writer.get(_PLAYER + ("currency",)) or writer.get(_STORE + ("currency",))) + change.delta_copper
        if total < 0:
            raise ChangeRejected(f"the purse cannot pay {-change.delta_copper} copper")
        for path in (_PLAYER + ("currency",), _STORE + ("currency",), ("state", "player", "currency")):
            writer.set(path, _purse(total))
        if change.counterparty.startswith(_book.RESERVE_PREFIX):  # a broker's reserve, opened when first paid into
            _book_moved(writer, lambda book: _book.transfer(_book.opened(book, _book.BROKER_RESERVES, change.counterparty),
                                                            change.counterparty, _book.HERO, change.delta_copper))
        elif change.counterparty and change.counterparty != _book.DIFF:
            _book_moved(writer, lambda book: _book.transfer(book, change.counterparty, _book.HERO, change.delta_copper))
    elif isinstance(change, ItemAdded):
        items = _items(writer)
        _put(items, {**change.fields, "item_id": change.item_id, "name": change.name, "qty": change.quantity,
                     "category": change.category,
                     **({"definition_id": change.definition_id} if change.definition_id else {}),
                     **({"gear": dict(change.gear)} if change.gear else {})})
        if change.made and change.gear:
            _register_unique(writer, dict(change.gear), change.definition_id or change.item_id)
        _write_items(writer, items)
    elif isinstance(change, ItemRemoved):
        items = _items(writer)
        _take(items, change.item_id, change.quantity)
        _write_items(writer, items)
        _water_held(writer, change.item_id, items)
    elif isinstance(change, ItemDropped):
        items = _items(writer)
        taken = _take(items, change.item_id, change.quantity)
        ground = _ground(writer, change.location_id)
        _put(ground, {**taken, "owner": change.owner} if change.owner else taken)
        _write_items(writer, items)
        writer.set(("simulation_state", "world_items", "by_location", change.location_id), ground)
        _water_held(writer, change.item_id, items)
    elif isinstance(change, ItemPickedUp):
        ground = _ground(writer, change.location_id)
        taken = _take(ground, change.item_id, change.quantity, change.owner if change.owner or any(
            str(row.get("owner") or "") for row in ground if _key(row) == change.item_id) else None)
        taken = {key: value for key, value in taken.items() if key != "owner"}
        if change.new_item_id:  # stolen from an owned floor: its own id and marks, never merged (crime-and-law.md, 6)
            taken = {**taken, **change.marks, "item_id": change.new_item_id,
                     **({"id": change.new_item_id} if "id" in taken else {})}
        items = _items(writer)
        _put(items, taken)
        _write_items(writer, items)
        writer.set(("simulation_state", "world_items", "by_location", change.location_id), ground)
    elif isinstance(change, ItemEquipped):
        item = next((item for item in _items(writer) if _key(item) == change.item_id), None)
        if item is None:
            raise ChangeRejected(f"the pack holds no {change.item_id} to equip")
        equipment = dict(writer.get(_STORE + ("equipment",)) or {})
        equipment[change.slot] = change.item_id
        writer.set(_STORE + ("equipment",), equipment)
        _show_worn(writer, change.slot, str(item.get("name") or change.item_id))
    elif isinstance(change, ItemUnequipped):
        equipment = dict(writer.get(_STORE + ("equipment",)) or {})
        equipment.pop(change.slot, None)
        writer.set(_STORE + ("equipment",), equipment)
        _show_worn(writer, change.slot, "")
    elif isinstance(change, HpChanged):
        hp = dict(writer.get(_PLAYER + ("resources", "hp")) or {"current": 0, "max": 0})
        maximum = int(hp.get("max") or 0)
        hp["current"] = max(0, min(maximum, int(hp.get("current") or 0) + change.delta))
        writer.set(_PLAYER + ("resources", "hp"), hp)
        writer.set(_PLAYER + ("hp",), hp["current"])
        writer.set(("state", "player", "resources", "hp"), dict(hp))
    elif isinstance(change, ExperienceGained):
        xp = int(writer.get(_PLAYER + ("xp",)) or 0) + change.amount
        writer.set(_PLAYER + ("xp",), xp)
        _show_progression(writer, xp=xp)
    elif isinstance(change, LevelReached):
        for key in ("level", "xp", "xp_to_next", "unspent_points", "unspent_skill_points"):
            writer.set(_PLAYER + (key,), getattr(change, key))
        _grow_pools(writer, change.max_hp_gain, change.max_stamina_gain, change.max_mana_gain)
        if isinstance(writer.get(("state", "player")), dict):  # the play screen's sheet shows the points waiting
            writer.set(("state", "player", "unspent_points"), change.unspent_points)
        _show_progression(writer, xp=change.xp, xp_to_next=change.xp_to_next, level=change.level)
    elif isinstance(change, PointsSpent):
        _spend_points(writer, change)
    elif isinstance(change, PointsRefunded):
        _refund_points(writer, change)
    elif isinstance(change, (AugmentInstalled, AugmentRemoved)):
        _fit_augment(writer, change)
    elif isinstance(change, RevisionRestored):
        _restore(writer, change)
    elif isinstance(change, SkillProgressed):
        skill = dict(writer.get(_PLAYER + ("skills", change.skill_id)) or {})
        skill.update(level=change.level, xp=change.xp, xp_to_next=change.xp_to_next)
        if change.practiced is not None:  # the ranks whose practice is earned (ability-trees.md)
            skill["practiced"] = change.practiced
        writer.set(_PLAYER + ("skills", change.skill_id), skill)
        if isinstance(writer.get(("state", "player")), dict):  # the play screen's sheet shows it
            writer.set(("state", "player", "skills", change.skill_id), dict(skill))
    elif isinstance(change, LocationChanged):
        _move_hero(writer, change)
    elif isinstance(change, LocalMapEntered):
        writer.set(("state", "current_map_instance_id"), change.map_instance_id)
    elif isinstance(change, PresenceChanged):
        writer.set(("simulation_state", "present_npc_state"),
                   {**dict(writer.get(("simulation_state", "present_npc_state")) or {}),
                    "location_id": change.location_id, "present_npc_ids": list(change.present_npc_ids)})
        writer.set(("runtime_state", "current_scene", "present_npc_ids"), list(change.present_npc_ids))
        place = _world_place(writer, change.location_id)
        if place:  # the scene the narrator and the scene readers build on is the place the hero is in
            people = writer.get(("simulation_state", "world_model", "npcs"))
            people = people if isinstance(people, dict) else {}
            here = [{"id": npc_id, "name": str((people.get(npc_id) or {}).get("name") or npc_id),
                     "role": str((people.get(npc_id) or {}).get("role") or "")} for npc_id in change.present_npc_ids]
            writer.set(("simulation_state", "present_npcs"), here)
            scene = writer.get(("runtime_state", "current_scene"))
            name = str(place.get("name") or change.location_id)
            writer.set(("runtime_state", "current_scene"), {
                **(scene if isinstance(scene, dict) else {}), "scene_id": f"scene:{change.location_id}",
                "location_id": change.location_id, "location_name": name, "title": name,
                "summary": str(place.get("description") or name), "present_npc_ids": list(change.present_npc_ids),
                "actors": [person["name"] for person in here]})
    elif isinstance(change, ResourcesChanged):
        for name, delta in (("stamina", change.stamina), ("mana", change.mana)):
            if not delta:
                continue
            pool = writer.get(_PLAYER + ("resources", name)) or writer.get(("state", "player", "resources", name))
            pool = dict(pool) if isinstance(pool, dict) else {"current": 0, "max": 0}
            pool["current"] = max(0, min(int(pool.get("max") or 0), int(pool.get("current") or 0) + delta))
            writer.set(_PLAYER + ("resources", name), pool)
            if isinstance(writer.get(("state", "player")), dict):  # the play screen's sheet shows it
                writer.set(("state", "player", "resources", name), dict(pool))
    elif isinstance(change, MapStateProjected):
        writer.set(("state", "map_state"), copy_state(change.map_state))
        writer.set(("state", "current_location_id"), change.location_id)
        if isinstance(writer.get(("state", "player")), dict):
            writer.set(("state", "player", "location_id"), change.location_id)
    elif isinstance(change, InteractionRecorded):
        _record_interaction(writer, change.event)
    elif isinstance(change, InteractionsReplayed):
        _replay_interactions(writer, change.events)
    elif isinstance(change, LifecycleRecorded):
        _record_lifecycle(writer, change)
    elif isinstance(change, InteractionPresented):
        _present_interaction(writer, change)
    elif isinstance(change, HotbarChanged):
        # The hotbar is the sheet's (``state.hotbar``), mirrored in the ability state the play screen also reads.
        hotbar = {str(slot): str(ability) for slot, ability in dict(writer.get(("state", "hotbar")) or {}).items()}
        if change.ability_id:
            hotbar[change.slot] = change.ability_id
        else:
            hotbar.pop(change.slot, None)
        writer.set(("state", "hotbar"), hotbar)
        writer.set(("state", "ability_state", "hotbar"), dict(hotbar))
    elif isinstance(change, AbilityUsed):
        ready = dict(writer.get(("state", "ability_state", "ready_at")) or {})
        ready[change.ability_id] = change.ready_at_turn
        writer.set(("state", "ability_state", "ready_at"), ready)
        if change.gone:
            uses = dict(writer.get(("state", "ability_state", "uses")) or {})
            until = {"back_at": change.until} if isinstance(change.until, int) else {"fight": change.until}
            writer.set(("state", "ability_state", "uses"), {**uses, change.ability_id: {"gone": change.gone, **until}})
        _show_cooldowns(writer)
    elif isinstance(change, DeviceUsed):
        count = {"gone": change.gone, "back_at": change.back_at}

        def spent_one(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
            row = next((row for row in rows if _key(row) == change.item_id), {})
            if change.gone > int(row.get("device_uses") or row.get("disguise_kit") or 0):
                raise ChangeRejected(f"{change.item_id} has no use of it left")
            return [{**row, "device": count} if _key(row) == change.item_id else row for row in rows]

        if change.npc_id:
            party, companions, theirs = _member_row(writer, change.npc_id)
            theirs["inventory"] = {**_d_inventory(theirs), "items": spent_one(_member_gear(theirs)[0])}
            writer.set(_PLAYER + ("party_state",), {**party, "companions": companions})
            _show_party(writer)
        else:
            _write_items(writer, spent_one(_items(writer)))
    elif isinstance(change, (PowerFound, TrailChanged, PowerLawTold, WardOpened, WorkingDone)):
        _of_powers(writer, change)
    elif isinstance(change, AbilityHeld):
        kept = writer.get(_PLAYER + ("held_abilities",))
        kept = dict(kept) if isinstance(kept, dict) else {}
        row = {"ability_id": change.ability_id, "name": change.name, "helps": dict(change.helps),
               "started_at": change.started_at, "ends_at": change.ends_at, **({"power": True} if change.power else {})}
        if change.on:
            readied = dict(kept.get("readied") or {})
            if change.on in readied:
                raise ChangeRejected(f"an ability already waits for {change.on}: it ends before another is readied")
            kept["readied"] = {**readied, change.on: row}
        else:
            if kept.get("sustained"):
                raise ChangeRejected("the hero holds one ability at a time: the one held ends first")
            kept["sustained"] = {**row, "cooldown": change.cooldown}
        writer.set(_PLAYER + ("held_abilities",), kept)
    elif isinstance(change, AbilityEnded):
        kept = writer.get(_PLAYER + ("held_abilities",))
        kept = dict(kept) if isinstance(kept, dict) else {}
        readied = dict(kept.get("readied") or {})
        row = dict((readied.pop(change.on, None) if change.on else kept.get("sustained")) or {})
        if row.get("ability_id") != change.ability_id:
            raise ChangeRejected(f"{change.ability_id} is not held: it cannot end")
        writer.set(_PLAYER + ("held_abilities",), {**kept, "readied": readied} if change.on else {**kept, "sustained": {}})
        if not change.on:  # its cooldown begins as it ends, from the turn being played
            played = writer.get(("state", "played_turns"))
            turn = int((writer.get(("state", "turn_count")) if played is None else played) or 0) + (not change.counted)
            ready = dict(writer.get(("state", "ability_state", "ready_at")) or {})
            ready[change.ability_id] = turn + int(row.get("cooldown") or 0) + 1
            writer.set(("state", "ability_state", "ready_at"), ready)
            _show_cooldowns(writer)
    elif isinstance(change, CheckResolved):
        checks = writer.get(("simulation_state", "checks"))
        checks = dict(checks) if isinstance(checks, dict) else {}
        # An aimed check's ask and subject are kept only when set (real-people.md, 2): a plain check's record is as it was.
        record = {**change.model_dump(mode="json", exclude={"type", *(key for key in ("ask_id", "subject", "edge", "other")
                                                                      if not getattr(change, key))}),
                  "tick": int(writer.get(("simulation_state", "tick")) or 0)}
        history = [row for row in checks.get("history") or () if isinstance(row, dict)]
        writer.set(("simulation_state", "checks"), {"last": record, "history": [*history, record][-CHECKS_KEPT:]})
    elif isinstance(change, RegardChanged) and (change.guise or change.held):
        _regard_of_a_guise(writer, change)
    elif isinstance(change, RegardChanged):
        kept = writer.get(("simulation_state", "relationship_state", change.npc_id))
        # a row first written gets the romance's defaults, as the romance upgrade gives an older one (party.md, 10)
        kept = dict(kept) if isinstance(kept, dict) else {"affection": 0, "romance": romance_default()}
        trust = max(-100, min(100, int(kept.get("trust") or kept.get("score") or 0) + change.delta))
        # The last moves, newest last, for the party tab to say why (party.md, 2): the relation row's own.
        moved = {"delta": change.delta, "reason": change.reason, "deed": change.deed, "leaning": change.leaning,
                 "tick": int(writer.get(("simulation_state", "tick")) or 0)}
        history = [row for row in kept.get("history") or () if isinstance(row, dict)]
        writer.set(("simulation_state", "relationship_state", change.npc_id),
                   {**kept, "trust": trust, "history": [*history, moved][-HISTORY_KEPT:]})
        member = any(isinstance(row, dict) and row.get("npc_id") == change.npc_id
                     for row in writer.get(_PLAYER + ("party_state", "companions")) or ())
        _show_regard(writer, change.name or change.npc_id, trust, member=member)
        if member:
            _show_party(writer)  # a member's tier, as the card words it
        if change.reason == "seen_through":  # it was kept back, and is out now (stealth-and-intrigue.md, 7)
            _held_is_out(writer, change.npc_id)
    elif isinstance(change, (AffectionChanged, RomanceStageChanged, RomanceScene, RomanceEnded)):
        _romance(writer, change)
    elif isinstance(change, WhereaboutsChanged):
        for person in change.people:  # the npcs section's index: where each is, doing what
            kept = writer.get(("simulation_state", "npc_index", person.npc_id))
            writer.set(("simulation_state", "npc_index", person.npc_id), {
                **(kept if isinstance(kept, dict) else {"npc_id": person.npc_id}),
                "location_id": person.location_id, "activity": person.activity})
    elif isinstance(change, TimeAdvanced):
        writer.set(("simulation_state", "tick"), int(writer.get(("simulation_state", "tick")) or 0) + change.ticks)
    elif isinstance(change, DayBegan):
        mark = writer.get(("runtime_state", "day_turned"))
        if isinstance(mark, int) and not isinstance(mark, bool) and change.day != mark + 1:
            raise ChangeRejected(f"the world's day stands at {mark}: day {change.day} is not the next")
        writer.set(("runtime_state", "day_turned"), change.day)
    elif isinstance(change, TurnCounted):
        for counter in (("manifest", "turn_count"), ("manifest", "current_turn"), ("state", "turn_count"),
                        ("state", "current_turn")):
            writer.set(counter, change.turn_count)
    elif isinstance(change, TurnPlayed):
        writer.set(("state", "played_turns"), change.played_turns)
        if writer.get(("state", "ability_state", "ready_at")):
            _show_cooldowns(writer)  # each turn played brings the hero's abilities nearer to ready
    elif isinstance(change, WorldTicked):
        for key, value in change.simulation.items():
            writer.set(("simulation_state", key), value)
        for key, value in change.runtime.items():
            writer.set(("runtime_state", key), value)
        environment = change.simulation.get("environment")
        if isinstance(environment, dict) and isinstance(writer.get(("state", "world")), dict):
            # The one clock is the simulation's environment; the play screen reads its copy and label.
            minutes = max(0, int(environment.get("absolute_minutes") or 0))
            writer.set(("state", "world", "environment"), environment)
            writer.set(("state", "world", "time"),
                       f"Day {minutes // 1440 + 1} • {minutes % 1440 // 60:02d}:{minutes % 60:02d}")
            if any(isinstance(row, dict) and row.get("power_uses")
                   for row in writer.get(_PLAYER + ("party_state", "companions")) or ()):
                _show_party(writer)  # a power used up is theirs again at dawn (powers.md, 8)
    elif isinstance(change, ServiceReserved):
        reserved = [dict(service) for service in writer.get(("simulation_state", "active_services")) or ()
                    if isinstance(service, dict)]
        reserved.append({"service_id": change.offer_id, "offer_id": change.offer_id, "service_kind": change.service_kind,
                         "provider_id": change.provider_id, "provider_name": change.provider_name,
                         "label": change.label, "duration": change.duration, "status": "active",
                         "started_tick": int(writer.get(("simulation_state", "tick")) or 0),
                         "effects": {"duration": change.duration, f"{change.service_kind}_reserved": True}})
        writer.set(("simulation_state", "active_services"), reserved)
    elif isinstance(change, ConditionsChanged):
        conditions = [dict(condition) for condition in change.conditions]
        if change.actor_id == "player":
            writer.set(_PLAYER + ("conditions",), conditions)
        else:
            party = dict(writer.get(_PLAYER + ("party_state",)) or {})
            companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
            if not any(row.get("npc_id") == change.actor_id for row in companions):
                raise ChangeRejected(f"{change.actor_id} is not in the party")
            party["companions"] = [{**row, "conditions": conditions} if row.get("npc_id") == change.actor_id else row
                                   for row in companions]
            writer.set(_PLAYER + ("party_state",), party)
    elif isinstance(change, RestTaken):
        writer.set(_PLAYER + ("rest_point",), change.location_id)
    elif isinstance(change, ServiceUsed):
        services = [dict(row) for row in writer.get(("simulation_state", "active_services")) or () if isinstance(row, dict)]
        index = next((i for i, row in enumerate(services)
                      if row.get("offer_id") == change.offer_id and row.get("status") == "active"), None)
        if index is None:
            raise ChangeRejected(f"no {change.offer_id} is kept to use")
        services[index] = {**services[index], "status": "consumed",
                           "consumed_tick": int(writer.get(("simulation_state", "tick")) or 0)}
        writer.set(("simulation_state", "active_services"), services)
    elif isinstance(change, StockTaken):
        writer.set(("simulation_state", "trade", "stock", change.offer_id), {"remaining": change.remaining,
                                                                            "day": change.day})
    elif isinstance(change, MarketGoodsMoved):
        _book_moved(writer, lambda book: _goods_moved(book, change))
    elif isinstance(change, EconomyAdvanced):
        _economy_advanced(writer, change)
    elif isinstance(change, HolderOpened):
        _book_moved(writer, lambda book: _holder_opened(book, change))
    elif isinstance(change, (LegitimacyMoved, SittingAnnounced, PolicyDecided, PolicyVetoed)):
        _political_day(writer, change)
    elif isinstance(change, (PolityFounded, PolityDissolved)):
        _polity(writer, change)
    elif isinstance(change, (OfficeFilled, AllegianceMoved, AuthorityChanged, ChallengeResolved, PoliticalActDone,
                             OthersPetitioned)):
        _politics_moved(writer, change)
    elif isinstance(change, DiplomacyMoved):
        _diplomacy_moved(writer, change)
    elif isinstance(change, RelationCaused):
        _relation_caused(writer, change)
    elif isinstance(change, BoardMoved):
        _board_moved(writer, change)
    elif isinstance(change, WarMoved):
        _war_moved(writer, change)
    elif isinstance(change, HeroPoliticsMoved):
        held = dict(writer.get(_POLITICS) or {})
        writer.set(_POLITICS, {**held, "hero": copy_state(change.hero)})
    elif isinstance(change, TreasuryRequested):
        _book_moved(writer, lambda book: _treasury_requested(book, change))
    elif isinstance(change, DuesOpened):
        _book_moved(writer, lambda book: _dues_opened(book, change))
    elif isinstance(change, DuesClosed):
        _book_moved(writer, lambda book: _dues_closed(book, change))
    elif isinstance(change, CaravanSpared):
        _book_moved(writer, lambda book: _caravan_spared(book, change))
    elif isinstance(change, CaravanRobbed):
        _book_moved(writer, lambda book: _caravan_robbed(book, change))
    elif isinstance(change, LicenceBought):
        _book_moved(writer, lambda book: _licence_bought(book, change))
    elif isinstance(change, WorkDone):
        _book_moved(writer, lambda book: _work_done(book, change))
    elif isinstance(change, ContractTaken):
        _book_moved(writer, lambda book: _contract_taken(book, change))
    elif isinstance(change, ContractSettled):
        _book_moved(writer, lambda book: _contract_settled(book, change))
    elif isinstance(change, EconomicEventStarted):
        _book_moved(writer, lambda book: _event_started(book, change))
    elif isinstance(change, LoanChanged):
        _book_moved(writer, lambda book: _loan_changed(book, change))
    elif isinstance(change, HoldingChanged):
        _book_moved(writer, lambda book: _holding_changed(book, change))
    elif isinstance(change, LawRecorded):
        _book_moved(writer, lambda book: _law_recorded(book, change))
    elif isinstance(change, TradeRemembered):
        ledger = [dict(row) for row in writer.get(("simulation_state", "trade", "ledger")) or () if isinstance(row, dict)]
        ledger.append({"provider_id": change.provider_id, "provider_name": change.provider_name, "deal": change.deal,
                       "what": change.what, "copper": change.copper,
                       "tick": int(writer.get(("simulation_state", "tick")) or 0),
                       **({"look": dict(change.look)} if change.look else {})})
        writer.set(("simulation_state", "trade", "ledger"), ledger[-TRADE_LEDGER_KEPT:])
    elif isinstance(change, MemoryNoted):
        _note_memory(writer, change)
    elif isinstance(change, JournalWritten):
        writer.set(("runtime_state", "campaign_calendar"), change.calendar)
        writer.set(("runtime_state", "player_journal"), change.journal)
    elif isinstance(change, NeedsChanged):
        survival = dict(writer.get(("simulation_state", "survival")) or {})
        for need in ("hunger", "thirst", "fatigue"):
            survival[need] = max(0, min(NEED_MOST, int(survival.get(need) or 0) + getattr(change, need)))
        writer.set(("simulation_state", "survival"), survival)
    elif isinstance(change, CompanionLevelled):
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
        if not any(row.get("npc_id") == change.npc_id for row in companions):
            raise ChangeRejected(f"{change.npc_id} is not in the party")

        def grown(row: dict) -> dict:
            rise = change.max_hp - int(row.get("max_hp") or change.max_hp)
            return {**row, "level": change.level, "max_hp": change.max_hp,
                    "hp": max(0, min(change.max_hp, int(row.get("hp") or 0) + max(0, rise)))}

        party["companions"] = [grown(row) if row.get("npc_id") == change.npc_id else row for row in companions]
        writer.set(_PLAYER + ("party_state",), party)
        _show_party(writer)
    elif isinstance(change, CompanionEquipped):
        party, companions, row = _member_row(writer, change.npc_id)
        held, worn = _member_gear(row)
        if any(_key(item) == change.item_id for item in held):
            raise ChangeRejected(f"{change.npc_id} already holds {change.item_id}")
        pack = _items(writer)
        taken = _take(pack, change.item_id, 1)
        before = worn.pop(change.slot, None)
        old = next((item for item in held if _key(item) == before), None) if before else None
        if old is not None and old.get("owner") == "hero":  # the hero's goes back; their own stays, put away
            held.remove(old)
            _put(pack, _unowned(old))
        held.append({**taken, "owner": "hero"})
        worn[change.slot] = change.item_id
        row["inventory"] = {**_d_inventory(row), "items": held, "equipment": worn}
        if not any(_key(item) == change.item_id for item in pack):  # the hero no longer wears what left the pack
            hero_worn = dict(writer.get(_STORE + ("equipment",)) or {})
            for slot in [slot for slot, item_id in hero_worn.items() if item_id == change.item_id]:
                hero_worn.pop(slot)
                _show_worn(writer, slot, "")
            writer.set(_STORE + ("equipment",), hero_worn)
        _write_items(writer, pack)
        party["companions"] = companions
        writer.set(_PLAYER + ("party_state",), party)
        _show_party(writer)
    elif isinstance(change, CompanionGearReturned):
        party, companions, row = _member_row(writer, change.npc_id)
        held, worn = _member_gear(row)
        item_id = worn.pop(change.slot, None)
        if not item_id:
            raise ChangeRejected(f"{change.npc_id} wears nothing as {change.slot}")
        item = next((item for item in held if _key(item) == item_id), None)
        if item is not None and item.get("owner") == "hero":
            held.remove(item)
            pack = _items(writer)
            _put(pack, _unowned(item))
            _write_items(writer, pack)
        row["inventory"] = {**_d_inventory(row), "items": held, "equipment": worn}
        party["companions"] = companions
        writer.set(_PLAYER + ("party_state",), party)
        _show_party(writer)
    elif isinstance(change, CompanionPicked):
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
        row = next((row for row in companions if row.get("npc_id") == change.npc_id), None)
        if row is None:
            raise ChangeRejected(f"{change.npc_id} is not in the party")
        if change.level not in picks_waiting(row):
            raise ChangeRejected(f"{change.npc_id} has no pick waiting at level {change.level}")
        row["picks"] = [*picks_taken(row), {"level": change.level, "pick": change.pick}]
        if change.pick.startswith(POWER_PICK):  # a power of the world's tree (powers.md, 8), kept as it is written there
            held = powers_held(row)
            if len(held) >= POWERS_MOST or any(power["ability_id"] == change.power.get("ability_id") for power in held):
                raise ChangeRejected(f"{change.npc_id} cannot learn {change.pick}")
            if change.pick != f"{POWER_PICK}{change.power.get('ability_id')}":
                raise ChangeRejected(f"{change.pick} comes without its own row")
            row["powers"] = [*held, dict(change.power)]
        if change.pick == "health":
            row["max_hp"] = int(row.get("max_hp") or 1) + PICK_HEALTH
            if int(row.get("hp") or 0) > 0:  # one down comes round as the fight says, not by learning
                row["hp"] = int(row["hp"]) + PICK_HEALTH
        if change.by == "them":
            row["choose_own"] = True
        party["companions"] = companions
        writer.set(_PLAYER + ("party_state",), party)
        _show_party(writer)
    elif isinstance(change, EncounterSpotted):
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        if change.place:
            party["spotted"] = {"place": change.place, "foe": change.foe, "card_id": change.card_id,
                                "what": change.what, "minutes": change.minutes, "at": change.at,
                                "came_from": change.came_from}
        else:
            party.pop("spotted", None)
        writer.set(_PLAYER + ("party_state",), party)
    elif isinstance(change, MemberNeedsChanged):
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
        if not any(row.get("npc_id") == change.npc_id for row in companions):
            raise ChangeRejected(f"{change.npc_id} is not in the party")

        def fed(row: dict) -> dict:
            needs = row.get("needs") if isinstance(row.get("needs"), dict) else {}
            return {**row, "needs": {need: max(0, min(NEED_MOST, int(needs.get(need) or 0) + getattr(change, need)))
                                     for need in ("hunger", "thirst", "fatigue")}}

        party["companions"] = [fed(row) if row.get("npc_id") == change.npc_id else row for row in companions]
        writer.set(_PLAYER + ("party_state",), party)
        _show_party(writer)
    elif isinstance(change, NeedsSet):
        survival = dict(writer.get(("simulation_state", "survival")) or {})
        for need, most in (("hunger", change.hunger_at_most), ("thirst", change.thirst_at_most)):
            if most is not None:
                survival[need] = min(int(survival.get(need) or 0), most)
        writer.set(("simulation_state", "survival"), survival)
    elif isinstance(change, (BodyClocked, AttributesWorn, EffectGained, EffectEnded, Foraged, WaterskinChanged)):
        _body(writer, change)
    elif isinstance(change, MaximumsChanged):
        _set_factors(writer, {"hp": change.hp, "stamina": change.stamina, "mana": change.mana})
    elif isinstance(change, QuestStatusChanged):
        rows, index = _quest_rows(writer, change.quest_id)
        before = rows[index].get("status")
        rows[index] = {**rows[index], "status": change.status}
        environment = writer.get(("simulation_state", "environment"))
        minutes = int((environment.get("absolute_minutes") if isinstance(environment, dict) else None) or 0)
        if change.status == "active" and rows[index].get("accepted_at_minute") is None:
            # When it was taken up, on the campaign clock: a quest's deadline runs from here (quests.md).
            rows[index]["accepted_at_minute"] = minutes
        elif change.status == "available" and rows[index].get("offered_at_minute") is None:
            rows[index]["offered_at_minute"] = minutes  # a held story quest offered: its offer lapses a day from here
        elif change.status in QUEST_ENDED:
            rows[index]["ended_at_minute"] = minutes  # when it ended: the next of a pressure's waits a day from here
        elif change.status == "awaiting_chapter":
            rows[index]["awaiting_since_minute"] = minutes  # a story's next chapter is waited for a day from here
            # A set-aside story may reach a chapter's end too (Q-19): its next chapter comes back set aside.
            rows[index]["resumes_as"] = "inactive" if before == "inactive" else "active"
        _went(rows[index], change.look)
        _write_quests(writer, rows)
    elif isinstance(change, QuestAdded):
        quests = writer.get(("simulation_state", "quest_state", "quests"))
        rows = [dict(row) for row in quests] if isinstance(quests, list) else []
        if any(change.quest_id in (row.get("quest_id"), row.get("id")) for row in rows):
            raise ChangeRejected(f"{change.quest_id} is already in the log")
        _write_quests(writer, [*rows, {**change.quest, "quest_id": change.quest_id, "status": "held"}])
    elif isinstance(change, QuestChapterAdded):
        rows, index = _quest_rows(writer, change.quest_id)
        row = rows[index]
        if int(row.get("chapter") or 1) + 1 != change.chapter:
            raise ChangeRejected(f"{change.quest_id} is not waiting for chapter {change.chapter}")
        environment = writer.get(("simulation_state", "environment"))
        minutes = int((environment.get("absolute_minutes") if isinstance(environment, dict) else None) or 0)
        steps = [*(dict(step) for step in row.get("steps") or ()), *(dict(step) for step in change.steps)]
        resumes = "inactive" if row.get("resumes_as") == "inactive" else "active"
        if row.get("stored_chapters"):  # a director's quest: the chapter folded leaves those still to come
            row = {**row, "stored_chapters": list(row["stored_chapters"])[1:]}
        rows[index] = {**{key: value for key, value in row.items() if key not in {"awaiting_since_minute", "resumes_as"}},
                       "steps": steps, "chapter": change.chapter, "chapter_started_at_minute": minutes,
                       "status": resumes if row.get("status") == "awaiting_chapter" else row.get("status"),
                       **({"objective": str(change.steps[0].get("summary") or "")} if change.steps else {})}
        _write_quests(writer, rows)
    elif isinstance(change, (LeadNoted, LeadUsed)):
        held = dict(writer.get(_DIRECTION) or {})
        leads = {str(key): dict(value) for key, value in dict(held.get("leads") or {}).items() if isinstance(value, dict)}
        if isinstance(change, LeadNoted):
            leads[change.lead_id] = {"npc_id": change.npc_id, "topic": change.topic, "kind": change.kind,
                                     "minute": change.minute, "status": "pending"}
        else:
            if leads.get(change.lead_id, {}).get("status") != "pending":
                raise ChangeRejected(f"no pending lead {change.lead_id}")
            leads[change.lead_id] = {**leads[change.lead_id], "status": change.outcome,
                                     **({"quest_id": change.quest_id} if change.quest_id else {})}
            if change.outcome == "story" and change.day is not None:  # one new story a day (dynamic-quests.md, 6)
                stories = {str(day): int(count) for day, count in dict(held.get("stories") or {}).items()
                           if int(day) > change.day - DAYS_KEPT}
                stories[str(change.day)] = stories.get(str(change.day), 0) + 1
                held["stories"] = stories
        # The newest kept, by the revision a lead's id holds (a stored document's keys are in JSONB order, not age).
        held["leads"] = dict(sorted(leads.items(), key=lambda item: _lead_revision(item[0]))[-LEADS_KEPT:])
        writer.set(_DIRECTION, held)
    elif isinstance(change, (SecretAdded, SecretRevealed)):
        person = writer.get(_WORLD + ("npcs", change.npc_id))
        if not isinstance(person, dict):
            raise ChangeRejected(f"no person {change.npc_id}")
        secrets = [str(row) for row in person.get("secrets") or () if row]
        if isinstance(change, SecretAdded):
            writer.set(_WORLD + ("npcs", change.npc_id), {**person, "secrets": [*secrets, change.secret]})
        else:
            if change.secret not in secrets:
                raise ChangeRejected(f"{change.npc_id} keeps no such secret")
            writer.set(_WORLD + ("npcs", change.npc_id),
                       {**person, "secrets": [secret for secret in secrets if secret != change.secret]})
            layered = writer.get(_LAYER + (change.npc_id,))
            if isinstance(layered, dict) and isinstance(layered.get("row"), dict):  # a story's own keeper
                row = layered["row"]
                writer.set(_LAYER + (change.npc_id,), {**layered, "row": {**row, "secrets": [
                    str(secret) for secret in row.get("secrets") or () if secret and secret != change.secret]}})
            _add_knowledge(writer, change.npc_id, [{"fact_id": change.fact_id, "text": change.secret,
                                                     "shares": "freely", "topics": [change.quest_id]}])
    elif isinstance(change, GoalAdded):
        if not isinstance(writer.get(_WORLD + ("npcs", change.npc_id)), dict):
            raise ChangeRejected(f"no person {change.npc_id}")
        routines = [dict(row) for row in writer.get(_WORLD + ("routines",)) or () if isinstance(row, dict)]
        mine = next((row for row in routines if row.get("npc_id") == change.npc_id), None)
        if mine is None:
            routines.append({"npc_id": change.npc_id, "schedule": [], "goals": [dict(change.goal)]})
        else:
            mine["goals"] = [*(dict(goal) for goal in mine.get("goals") or () if isinstance(goal, dict)), dict(change.goal)]
        writer.set(_WORLD + ("routines",), routines)
    elif isinstance(change, KnowledgeAdded):
        if not isinstance(writer.get(_WORLD + ("npcs", change.npc_id)), dict):
            raise ChangeRejected(f"no person {change.npc_id}")
        _add_knowledge(writer, change.npc_id, [dict(fact) for fact in change.facts])
    elif isinstance(change, PopulationFolded):
        _fold_population(writer, change)
    elif isinstance(change, WaysideCardAdded):
        _add_wayside_card(writer, change)
    elif isinstance(change, EncounterOpened):
        _open_encounter(writer, change)
    elif isinstance(change, EncounterAdvanced):
        held = writer.get(_WAYSIDE + ("encounter",))
        if not isinstance(held, dict) or held.get("encounter_id") != change.encounter.get("encounter_id"):
            raise ChangeRejected("no such wayside encounter under way")
        writer.set(_WAYSIDE + ("encounter",), dict(change.encounter))
    elif isinstance(change, EncounterEnded):
        _end_encounter(writer, change)
    elif isinstance(change, EcologyAdvanced):
        _advance_ecology(writer, change)
    elif isinstance(change, _ARC_CHANGES):
        _arc(writer, change)
    elif isinstance(change, _LAW_CHANGES):
        _law(writer, change)
    elif isinstance(change, _WORD_CHANGES):
        _word(writer, change)
    elif isinstance(change, _TRAVEL_CHANGES):
        _travel(writer, change)
    elif isinstance(change, _TALK_CHANGES):
        _ambient_talk(writer, change)
    elif isinstance(change, _BROKER_CHANGES):
        _brokers(writer, change)
    elif isinstance(change, EstateSettled):
        _estate(writer, change)
    elif isinstance(change, ChildBorn):  # a new person of the world, then family's record (family.md, 8)
        child = str(change.person.get("id") or "")
        if not child.startswith("person:born:") or isinstance(writer.get(_WORLD + ("npcs", child)), dict):
            raise ChangeRejected(f"{child or '?'} is no new person")
        writer.set(_WORLD + ("npcs", child), copy_state(dict(change.person)))
        _family(writer, change)
    elif isinstance(change, PersonBorn):  # a world child, a new person of the world (living-world.md, 4)
        child = str(change.person.get("id") or "")
        if not child.startswith("person:lives:") or isinstance(writer.get(_WORLD + ("npcs", child)), dict):
            raise ChangeRejected(f"{child or '?'} is no new person")
        writer.set(_WORLD + ("npcs", child), copy_state(dict(change.person)))
        _family(writer, change)
    elif isinstance(change, LivesNamed):  # a world newborn named (living-world.md, 4, Q-458)
        row = writer.get(_WORLD + ("npcs", change.npc_id))
        if not change.npc_id.startswith("person:lives:") or not isinstance(row, dict) or row.get("unnamed") is not True:
            raise ChangeRejected(f"{change.npc_id} is no world newborn waiting for a name")
        writer.set(_WORLD + ("npcs", change.npc_id), {**{key: value for key, value in row.items() if key != "unnamed"},
                                                      "name": change.name})
    elif isinstance(change, ChildNamed):  # a child born in play named by the player (family.md, 8)
        row = writer.get(_WORLD + ("npcs", change.npc_id))
        if not isinstance(row, dict) or row.get("unnamed") is not True:
            raise ChangeRejected(f"{change.npc_id} is no child waiting for a name")
        writer.set(_WORLD + ("npcs", change.npc_id), {**{key: value for key, value in row.items() if key != "unnamed"},
                                                      "name": change.name})
    elif isinstance(change, HeroKinMade):  # the hero's own kin, new people of the world (family.md, 9)
        for person in change.people:
            made = str(person.get("id") or "")
            if not made.startswith("person:hero_kin:") or isinstance(writer.get(_WORLD + ("npcs", made)), dict):
                raise ChangeRejected(f"{made or '?'} is no new person")
            writer.set(_WORLD + ("npcs", made), copy_state(dict(person)))
        _family(writer, change)
    elif isinstance(change, _family_book.FAMILY_CHANGES):
        _family(writer, change)
    elif isinstance(change, _belief_book.BELIEF_CHANGES):
        _belief(writer, change)
    elif isinstance(change, WorkChanged):
        _work(writer, change)
    elif isinstance(change, _UNDERTAKING_CHANGES):
        _undertakings(writer, change)
    elif isinstance(change, (TieMoved, MeetingsPlanned, PrivateHeard)):
        _social(writer, change)
    elif isinstance(change, _ASPIRATION_CHANGES):
        _aspirations(writer, change)
    elif isinstance(change, (HomeMoved, GoodsHeld)):
        _homes(writer, change)
    elif isinstance(change, ConductMoved):
        _conduct(writer, change)
    elif isinstance(change, (GuiseMade, GuiseWorn, GuiseDropped, GuiseTied, GuiseLooked, TakenFor, HeroHid, HeroFound,
                             Overheard, HearingSet, HearingMoved, HearingClosed, LieFound, CaptiveTaken, CaptiveTold,
                             CaptiveFreed, CaptiveLed, CaptorsGone, HelpAsked, HelpBrought, HelpSpent)):
        _intrigue(writer, change)
    elif isinstance(change, (CharacterChanged, CharacterNoted, CompanionSaw)):
        _characters(writer, change)
    elif isinstance(change, (VentureOpened, VentureClosed)):
        _venture(writer, change)
    elif isinstance(change, (AnathemaDeclared, AnathemaLifted, CreedFounded, SchismRecorded)):
        _belief_politics(writer, change)
    elif isinstance(change, (GroupMemberAdded, BrokerKeeperSet)):
        _group_member(writer, change)
    elif isinstance(change, PersonDeepened):
        person = writer.get(_WORLD + ("npcs", change.npc_id))
        if not isinstance(person, dict) or person.get("light") is not True:
            raise ChangeRejected(f"{change.npc_id} is no light person")
        writer.set(_WORLD + ("npcs", change.npc_id), {key: value for key, value in person.items() if key != "light"})
    elif isinstance(change, (PersonProfiled, ProfileExtended, AskMade, AskMet, AskGranted, AskClosed)):
        _people_terms(writer, change)
    elif isinstance(change, (MannerLanded, ThreatAnswered, ConversationEnded)):
        _people_mood(writer, change)
    elif isinstance(change, FactEffectsAdded):
        effects = [dict(row) for row in writer.get(_WORLD + ("fact_effects",)) or () if isinstance(row, dict)]
        writer.set(_WORLD + ("fact_effects",), [*effects, *(dict(row) for row in change.effects)])
    elif isinstance(change, QuestArchived):
        rows, index = _quest_rows(writer, change.quest_id)
        rows[index] = {**rows[index], "archived": change.archived}
        _write_quests(writer, rows)
    elif isinstance(change, QuestStepCompleted):
        rows, index = _quest_rows(writer, change.quest_id)
        progress = dict(rows[index].get("progress") or {})
        branches = list(progress.get("branches") or [])
        if change.branch is not None:
            branches.append({"stage": change.stage - 1, "branch": change.branch})
        rows[index] = {**rows[index], "progress": {**progress, "stage": change.stage, "branches": branches},
                       **({"objective": change.next_objective} if change.next_objective else {})}
        _write_quests(writer, rows)
    elif isinstance(change, QuestProgressed):
        rows, index = _quest_rows(writer, change.quest_id)
        rows[index] = {**rows[index], "progress": {**dict(rows[index].get("progress") or {}),
                                                   "counts": dict(change.counts)}}
        _write_quests(writer, rows)
    elif isinstance(change, QuestPlaceReached):
        rows, index = _quest_rows(writer, change.quest_id)
        visited = list(rows[index].get("visited_locations") or [])
        if change.location_id not in visited:
            visited.append(change.location_id)
        rows[index] = {**rows[index], "visited_locations": visited}
        _write_quests(writer, rows)
    elif isinstance(change, CompanionJoined):
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        companions = [dict(row) for row in party.get("companions") or ()]
        if any(row.get("npc_id") == change.npc_id for row in companions):
            raise ChangeRejected(f"{change.npc_id} is already in the party")
        from app.apps.rpg.foundation.state.captives_book import held as held_now

        if change.npc_id in held_now(writer.get(_INTRIGUE)):
            raise ChangeRejected(f"{change.npc_id} is held")
        if sum(1 for row in companions if not row.get("waiting_at")) >= change.limit:  # active only (party.md, 3)
            raise ChangeRejected("the party is full")
        companions.append({"npc_id": change.npc_id, "name": change.name, "role": change.role, "hp": change.max_hp,
                           "max_hp": change.max_hp, "level": change.level, "status": "active", "follow_mode": "following_player",
                           "kind": change.kind, "wage": change.wage if change.kind == "hireling" else 0,
                           "joined_for": change.joined_for, "joined_at": change.joined_at,
                           "warned_at": 0, "offer_made": False})
        writer.set(_PLAYER + ("party_state",), {**party, "companions": companions})
        _show_party(writer)
    elif isinstance(change, CompanionDied):
        person = writer.get(_WORLD + ("npcs", change.npc_id))
        if not isinstance(person, dict) or person.get("dead") is True:
            raise ChangeRejected(f"{change.npc_id} is no living person of the world")
        _leave_party(writer, change.npc_id)
        writer.set(_WORLD + ("npcs", change.npc_id), {**person, "dead": True})
        _show_dead(writer, str(person.get("name") or change.name))
    elif isinstance(change, CompanionLeft):
        _leave_party(writer, change.npc_id)
    elif isinstance(change, (CompanionPaid, CompanionWageMissed)):
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
        if not any(row.get("npc_id") == change.npc_id for row in companions):
            raise ChangeRejected(f"{change.npc_id} is not in the party")
        paid = isinstance(change, CompanionPaid)
        party["companions"] = [{**row, "paid_day": change.day if paid else row.get("paid_day", 0),
                                "unpaid_days": 0 if paid else int(row.get("unpaid_days") or 0) + 1}
                               if row.get("npc_id") == change.npc_id else row for row in companions]
        writer.set(_PLAYER + ("party_state",), party)
    elif isinstance(change, (CompanionFlagged, CompanionKindChanged)):
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
        if not any(row.get("npc_id") == change.npc_id for row in companions):
            raise ChangeRejected(f"{change.npc_id} is not in the party")
        if isinstance(change, CompanionKindChanged):
            flags: dict[str, Any] = {"kind": change.kind, "offer_made": False,
                                     **({"wage": 0} if change.kind == "companion" else {})}
        else:
            flags = {**({"warned_at": change.warned_at} if change.warned_at is not None else {}),
                     **({"warned_at": 0} if change.unwarned else {}),
                     **({"offer_made": change.offer_made} if change.offer_made is not None else {})}
        party["companions"] = [{**row, **flags} if row.get("npc_id") == change.npc_id else row for row in companions]
        writer.set(_PLAYER + ("party_state",), party)
        _show_party(writer)
    elif isinstance(change, PairRegardChanged):  # two members' regard for each other (party.md, 8)
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        if change.first >= change.second:
            raise ChangeRejected("a pair is named in order")
        party["pair_regard"] = {**dict(party.get("pair_regard") or {}), f"{change.first}|{change.second}": change.regard}
        if change.delta < 0 and change.deed:  # the last deed that split them, for their banter
            party["pair_split"] = {**dict(party.get("pair_split") or {}), f"{change.first}|{change.second}": change.deed}
        writer.set(_PLAYER + ("party_state",), party)
    elif isinstance(change, UltimatumOpened):  # "Her or me" (party.md, 8)
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        if party.get("ultimatum"):
            raise ChangeRejected("an ultimatum is already open")
        party["ultimatum"] = {"npc_id": change.npc_id, "rival_id": change.rival_id, "deed": change.deed,
                              "opened_at": change.opened_at}
        writer.set(_PLAYER + ("party_state",), party)
    elif isinstance(change, UltimatumAnswered):
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        if not party.pop("ultimatum", None):
            raise ChangeRejected("no ultimatum is open")
        writer.set(_PLAYER + ("party_state",), party)
    elif isinstance(change, PartyReacted):  # the turn's one reaction, or none (party.md, 2 and 8)
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        party.pop("reaction", None)
        if change.npc_id and change.scene:  # a romance scene with the hero (party.md, 10)
            party["reaction"] = {"npc_id": change.npc_id, "scene": change.scene, "about": change.about}
        elif change.npc_id and change.with_id:  # two members talking among themselves (party.md, 8)
            party["reaction"] = {"npc_id": change.npc_id, "with_id": change.with_id, "about": change.about}
        elif change.npc_id and change.about:  # an interjection (party.md, 8)
            party["reaction"] = {"npc_id": change.npc_id, "about": change.about}
        elif change.npc_id:
            party["reaction"] = {"npc_id": change.npc_id, "deed": change.deed, "approves": change.approves}
        if change.npc_id and change.remarked:  # its cause, spoken of once: the last 20 kept
            party["companions"] = [
                {**row, "remarked": [*[key for key in row.get("remarked") or () if key != change.remarked],
                                     change.remarked][-20:]}
                if isinstance(row, dict) and row.get("npc_id") == change.npc_id else row
                for row in party.get("companions") or ()]
        writer.set(_PLAYER + ("party_state",), party)
    elif isinstance(change, PersonFinished):  # a person who yielded, killed (party.md, 2, Q-182)
        person = writer.get(_WORLD + ("npcs", change.npc_id))
        if not isinstance(person, dict) or person.get("dead") is True:
            raise ChangeRejected(f"{change.npc_id} is no living person of the world")
        writer.set(_WORLD + ("npcs", change.npc_id), {**person, "dead": True})
        _show_dead(writer, str(person.get("name") or change.name))
    elif isinstance(change, PersonDied):  # dead of age off the hero's path (living-world.md, 4, Q-455)
        person = writer.get(_WORLD + ("npcs", change.npc_id))
        if not isinstance(person, dict) or person.get("dead") is True:
            raise ChangeRejected(f"{change.npc_id} is no living person of the world")
        writer.set(_WORLD + ("npcs", change.npc_id), {**person, "dead": True})
        _show_dead(writer, str(person.get("name") or change.name))
    elif isinstance(change, YieldedSettled):  # finished or let go, once (Q-182)
        combat = dict(writer.get(("simulation_state", "combat_state")) or {})
        settled = dict(combat.get("settled") or {})
        if change.npc_id in settled:
            raise ChangeRejected(f"{change.npc_id} was already finished or let go")
        settled[change.npc_id] = "finished" if change.finished else "spared"
        looks = {**_d(combat.get("settled_look")), **({change.npc_id: dict(change.look)} if change.look else {})}
        writer.set(("simulation_state", "combat_state"),
                   {**combat, "settled": settled, **({"settled_look": looks} if looks else {})})
    elif isinstance(change, CompanionOrdered):
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
        if not any(row.get("npc_id") == change.npc_id for row in companions):
            raise ChangeRejected(f"{change.npc_id} is not in the party")
        waits = ({"waiting_at": change.waiting_at, "waiting_since": change.since}
                 if change.stance == "stay" and change.waiting_at else {})  # left waiting there (party.md, 3)

        def ordered(row: dict) -> dict:
            if change.stance == "strike":  # one turn's target; the standing order stays (party.md, 3)
                kept = {key: value for key, value in row.items() if key != "strike_at"}
                return {**kept, "strike_at": change.target} if change.target else kept
            if change.stance == "power":  # one turn's power, as one turn's target (powers.md, 8)
                kept = {key: value for key, value in row.items() if key != "power_order"}
                return {**kept, "power_order": {"power": change.power, "target": change.target}} if change.power else kept
            kept = {key: value for key, value in row.items() if key != "guards"}
            guards = {"guards": change.target} if change.stance == "guard" and change.target else {}
            return {**kept, "orders": change.order, "stance": change.stance or row.get("stance", ""), **waits, **guards}

        party["companions"] = [ordered(row) if row.get("npc_id") == change.npc_id else row for row in companions]
        writer.set(_PLAYER + ("party_state",), party)
        if waits:
            _show_party(writer)
    elif isinstance(change, MemberPowerUsed):  # the day's use, outside a fight (powers.md, 8)
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
        row = next((row for row in companions if row.get("npc_id") == change.npc_id), None)
        if row is None or not any(power["ability_id"] == change.ability_id for power in powers_held(row)):
            raise ChangeRejected(f"{change.npc_id} has no power {change.ability_id}")
        row["power_uses"] = {**(row.get("power_uses") or {}), change.ability_id: {"back_at": change.back_at,
                                                                                   **({"turned": True} if change.turned else {})}}
        party["companions"] = companions
        writer.set(_PLAYER + ("party_state",), party)
        _show_party(writer)
    elif isinstance(change, CompanionReturned):  # a waiting member comes with the hero again (party.md, 3)
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
        row = next((row for row in companions if row.get("npc_id") == change.npc_id), None)
        if row is None or not row.get("waiting_at"):
            raise ChangeRejected(f"{change.npc_id} is not waiting")
        if sum(1 for other in companions if not other.get("waiting_at")) >= change.limit:
            raise ChangeRejected("the party is full")
        party["companions"] = [{**{key: value for key, value in other.items() if key not in {"waiting_at", "waiting_since"}},
                                "orders": "follow", "stance": "follow"} if other is row else other
                               for other in companions]
        writer.set(_PLAYER + ("party_state",), party)
        _show_party(writer)
    elif isinstance(change, DialogueExchanged):
        exchanges = [dict(row) for row in writer.get(("simulation_state", "dialogue", "exchanges", change.npc_id)) or ()
                     if isinstance(row, dict)]
        exchanges.append({"player": change.player_line, "npc": change.npc_line,
                          "tick": int(writer.get(("simulation_state", "tick")) or 0),
                          **({"present": list(change.present)} if change.present else {}),
                          **({"look": dict(change.look)} if change.look else {}),
                          **({"small_talk": change.small_talk.model_dump(mode="json")} if change.small_talk else {})})
        writer.set(("simulation_state", "dialogue", "exchanges", change.npc_id), exchanges[-DIALOGUE_EXCHANGES_KEPT:])
        read = writer.get(("simulation_state", "dialogue", "read"))
        if isinstance(read, dict) and read and read.get("npc_id") != change.npc_id:  # that talk is over (powers.md, 6)
            writer.set(("simulation_state", "dialogue", "read"), {})
        writer.set(("runtime_state", "dialogue_focus"), {"target_id": change.npc_id, "target_name": change.name,
                                                         "tick": int(writer.get(("simulation_state", "tick")) or 0)})
    elif isinstance(change, HeroNameHeard):
        # Kept for good, unlike the exchanges: a person who has heard the hero's name does not forget it (Q-128).
        knowing = [str(npc_id) for npc_id in writer.get(("simulation_state", "dialogue", "knows_hero_name")) or ()]
        writer.set(("simulation_state", "dialogue", "knows_hero_name"),
                   [*knowing, *(npc_id for npc_id in dict.fromkeys(change.npc_ids) if npc_id not in knowing)])
    elif isinstance(change, KnowledgeShared):
        known = [str(fact) for fact in writer.get(("simulation_state", "dialogue", "known_facts", change.npc_id)) or ()]
        kept = dict(writer.get(("simulation_state", "dialogue", "overheard")) or {})
        heard = [str(fact) for fact in kept.pop(change.npc_id, None) or ()]
        if change.fact_id not in known:
            writer.set(("simulation_state", "dialogue", "known_facts", change.npc_id), [*known, change.fact_id])
            if change.overheard:  # theirs, and never told: they would ask where it came from
                writer.set(("simulation_state", "dialogue", "overheard"),
                           {**kept, change.npc_id: [*heard, change.fact_id]})
        elif not change.overheard and change.fact_id in heard:  # now they have told it themselves
            left = [fact for fact in heard if fact != change.fact_id]
            writer.set(("simulation_state", "dialogue", "overheard"), {**kept, **({change.npc_id: left} if left else {})})
    elif isinstance(change, EntryMet):
        held = writer.get(_KNOWN + (change.entry_id,))
        if not isinstance(held, dict) or KNOWING_RANK.get(str(held.get("kind") or ""), 0) < KNOWING_RANK[change.kind]:
            writer.set(_KNOWN + (change.entry_id,), {"kind": change.kind,
                                                      "tick": int(writer.get(("simulation_state", "tick")) or 0)})
    elif isinstance(change, (FactSet, FactClaimed, FactLearned, LaterFactSet, LaterFactSettled, DeedCounted)):
        _fact(writer, change)
    elif isinstance(change, BeatAdvanced):
        held = dict(writer.get(_GOALS + (change.person_id, change.goal_id)) or {})
        beats = [str(beat) for beat in held.get("beats") or ()]
        if change.beat in beats:
            raise ChangeRejected(f"{change.person_id} has already reached {change.beat}")
        held["beats"] = [*beats, change.beat]
        at = change.at_minute if change.at_minute is not None else int(
            writer.get(("simulation_state", "environment", "absolute_minutes")) or 0)
        held.update(day=at // 1440, at=at)
        if change.location_id or change.gone:
            held.update(location_id=change.location_id, activity=change.activity, gone=change.gone)
        writer.set(_GOALS + (change.person_id, change.goal_id), held)
    elif isinstance(change, InventionAdded):
        if writer.get(_LAYER + (change.entry_id,)) is not None:
            raise ChangeRejected(f"{change.entry_id} is already in the lore layer")
        writer.set(_LAYER + (change.entry_id,), {"family": change.family, "name": change.name, "row": change.row,
                                                 "play": change.play, "provenance": change.provenance})
        _play_invention(writer, change)
    elif isinstance(change, ItemImproved):
        items = _items(writer)
        stack = next((row for row in items if _key(row) == change.item_id), None)
        if stack is None or not isinstance(stack.get("gear"), dict) or not change.gear:
            raise ChangeRejected(f"no gear {change.item_id} is carried")
        taken = _take(items, change.item_id, 1)
        _put(items, {**{key: value for key, value in taken.items() if key not in {"tier", "equipment"}},
                     "item_id": change.new_item_id, "qty": 1, **({"quantity": 1} if "quantity" in taken else {}),
                     "gear": dict(change.gear)})
        _write_items(writer, items)
        equipment = dict(writer.get(_STORE + ("equipment",)) or {})
        for slot, worn in list(equipment.items()):
            if worn == change.item_id:  # the piece worn is the one improved
                equipment[slot] = change.new_item_id
        writer.set(_STORE + ("equipment",), equipment)
    elif isinstance(change, AreaDetailed):
        held = dict(writer.get(("simulation_state", "area_detail", change.area_id)) or {})
        entries = [dict(row) for row in held.get("entries") or () if isinstance(row, dict)]
        if any(row.get("entry_id") == change.entry_id for row in entries):
            raise ChangeRejected(f"{change.entry_id} is already part of {change.area_id}")
        held["entries"] = [*entries, {"entry_id": change.entry_id, "kind": change.kind}]
        if change.kind == "lore" and change.told:
            held["lore"] = [*(str(line) for line in held.get("lore") or ()), change.told]
        writer.set(("simulation_state", "area_detail", change.area_id), held)
    elif isinstance(change, SiteFound):
        place = writer.get(_WORLD + ("locations", change.location_id))
        if not isinstance(place, dict) or place.get("hidden") is not True:
            raise ChangeRejected(f"{change.location_id} is no hidden place")
        writer.set(_WORLD + ("locations", change.location_id), {**place, "hidden": False})
        layer = writer.get(_LAYER + (change.location_id,))
        _join_roads(writer, change.location_id, str(place.get("name") or ""),
                    (layer or {}).get("play", {}).get("roads") if isinstance(layer, dict) else ())
        found = [str(row) for row in writer.get(("simulation_state", "exploration", "found")) or ()]
        writer.set(("simulation_state", "exploration", "found"), [*found, change.location_id])
    elif isinstance(change, RoomCleared):
        writer.set(("simulation_state", "exploration", "cleared", change.site_id, change.room_id), change.how)
    elif isinstance(change, PlaceRead):
        # Rows of other days say nothing any more (powers.md, 6): the day's turn clears them, here as the next is kept.
        rows = {str(key): dict(row) for key, row in dict(writer.get(("simulation_state", "exploration", "read")) or {}).items()
                if isinstance(row, dict) and row.get("day") == change.day}
        read = rows.pop(change.place_id, {"day": change.day})
        if change.hidden:
            read["hidden"] = True
        if change.danger:
            read["dangers"] = [*(row for row in read.get("dangers") or () if row != change.danger), change.danger]
        if change.tracks:
            read["tracks"] = change.tracks
        if change.followed:
            read.pop("tracks", None)
        writer.set(("simulation_state", "exploration", "read"), {**rows, change.place_id: read})
    elif isinstance(change, PersonRead):
        writer.set(("simulation_state", "dialogue", "read"), {} if change.used else {
            "npc_id": change.npc_id, "place_id": change.place_id, "day": change.day})
    elif isinstance(change, RumourSpread):
        rumours = [dict(row) for row in writer.get(_RUMOURS) or () if isinstance(row, dict) and row.get("rumour_id")]
        if any(row["rumour_id"] == change.rumour_id for row in rumours):
            raise ChangeRejected(f"the rumour {change.rumour_id} is already about")
        rumours.append({"rumour_id": change.rumour_id, "place_id": change.place_id, "text_id": change.text_id,
                        "text": change.text, "source": change.source, "heard": False,
                        "day": int(writer.get(("simulation_state", "environment", "absolute_minutes")) or 0) // 1440})
        writer.set(_RUMOURS, rumours[-RUMOURS_KEPT:])
    elif isinstance(change, RumourHeard):
        rumours = [dict(row) for row in writer.get(_RUMOURS) or () if isinstance(row, dict) and row.get("rumour_id")]
        if not any(row["rumour_id"] == change.rumour_id for row in rumours):
            raise ChangeRejected(f"no rumour {change.rumour_id} is about")
        writer.set(_RUMOURS, [{**row, "heard": True} if row["rumour_id"] == change.rumour_id else row
                              for row in rumours])
        if isinstance(writer.get(("state",)), dict):
            heard = dict.fromkeys(str(row.get("text") or "") for row in writer.get(_RUMOURS)
                                  if row.get("heard") and row.get("text"))  # a rumour told at two places is one
            writer.set(("state", "word_heard"), list(heard)[-WORD_SHOWN:])
    elif isinstance(change, StandingChanged):
        standing = int(writer.get(("simulation_state", "group_standing", change.group_id)) or 0)
        writer.set(("simulation_state", "group_standing", change.group_id),
                   max(-100, min(100, standing + change.delta)))
        _show_standing(writer)
    elif isinstance(change, QuestOffered):
        quests = writer.get(("simulation_state", "quest_state", "quests"))
        offered_before = isinstance(quests, list) and any(
            isinstance(row, dict) and change.quest_id in (row.get("quest_id"), row.get("id")) for row in quests)
        if not offered_before and change.quest:  # a new quest: its row joins the log
            _write_quests(writer, [*(dict(row) for row in quests or ()), {**change.quest, "quest_id": change.quest_id}])
        rows, index = _quest_rows(writer, change.quest_id)
        rows[index] = {**rows[index], "offered_by": change.npc_id, **({"reward": dict(change.reward)} if change.reward else {})}
        _went(rows[index], change.look or {"look": "hero"})  # a new offer is of how the hero goes now
        _write_quests(writer, rows)
    elif isinstance(change, PressuresMoved):
        if change.runtime:
            writer.set(("simulation_state", "causal_world_runtime"), change.runtime)
    elif isinstance(change, CombatStarted):
        combat = writer.get(("simulation_state", "combat_state"))
        if isinstance(combat, dict) and combat.get("active"):
            raise ChangeRejected("a fight is already on")
        writer.set(("simulation_state", "combat_state"), {
            "active": True, "combat_id": change.combat_id, "round": 1, "current_actor_id": "player",
            "participants": {actor: {"hp": hp, "max_hp": hp} for actor, hp in sorted(change.participants.items())},
        })
    elif isinstance(change, CombatantHpChanged):
        participant = writer.get(("simulation_state", "combat_state", "participants", change.actor_id))
        if not isinstance(participant, dict):
            raise ChangeRejected(f"{change.actor_id} is not in the fight")
        maximum = int(participant.get("max_hp") or participant.get("hp") or 0)
        left = max(0, min(maximum, int(participant.get("hp") or 0) + change.delta))
        writer.set(("simulation_state", "combat_state", "participants", change.actor_id), {**participant, "hp": left})
    elif isinstance(change, CombatEnded):
        combat = writer.get(("simulation_state", "combat_state"))
        if not isinstance(combat, dict) or not combat.get("active"):
            raise ChangeRejected("there is no fight to end")
        writer.set(("simulation_state", "combat_state"), {**combat, "active": False, "outcome": change.outcome})
    elif isinstance(change, CombatAdvanced):
        writer.set(("simulation_state", "combat_state"), copy_state(change.combat_state))
    elif isinstance(change, DirectionTracked):
        held = dict(writer.get(_DIRECTION) or {})
        held["last_event_turn"] = max(int(held.get("last_event_turn") or 0), change.last_event_turn)
        if change.day is not None:
            events = {str(day): int(count) for day, count in dict(held.get("events") or {}).items()
                      if int(day) > change.day - DAYS_KEPT}
            events[str(change.day)] = events.get(str(change.day), 0) + 1
            held["events"] = events
        if change.complication_scene:
            scenes = dict(held.get("complications") or {})
            scenes[change.complication_scene] = int(scenes.get(change.complication_scene) or 0) + 1
            held["complications"] = dict(list(scenes.items())[-SCENES_KEPT:])
        for key in ("idle_run", "last_peak_turn", "last_peak_kind"):
            if (value := getattr(change, key)) is not None:
                held[key] = value
        writer.set(_DIRECTION, held)
    elif isinstance(change, PreferenceNoted):
        held = dict(writer.get(_DIRECTION) or {})
        kept = [row for row in held.get("wishes") or () if isinstance(row, dict) and row.get("kind") != change.kind]
        writer.set(_DIRECTION, {**held, "wishes": [*kept, {"kind": change.kind, "value": change.value}][-WISHES_KEPT:]})
    elif isinstance(change, DirectionGiven):
        held = dict(writer.get(_DIRECTION) or {})
        rows = [dict(row) for row in held.get("directions") or () if isinstance(row, dict)]
        if any(row.get("id") == change.direction_id for row in rows):
            raise ChangeRejected(f"direction {change.direction_id} is already given")
        rows.append({"id": change.direction_id, "text": change.text, "given_turn": change.turn, "status": "waiting"})
        closed = [row for row in rows if row.get("status") not in DIRECTIONS_STANDING_STATUSES]
        dropped = {id(row) for row in closed[:max(0, len(rows) - DIRECTIONS_KEPT)]}
        writer.set(_DIRECTION, {**held, "directions": [row for row in rows if id(row) not in dropped]})
    elif isinstance(change, (DirectionWithdrawn, DirectionAnswered)):
        held = dict(writer.get(_DIRECTION) or {})
        rows = [dict(row) for row in held.get("directions") or () if isinstance(row, dict)]
        row = next((row for row in rows if row.get("id") == change.direction_id), None)
        if row is None or row.get("status") not in DIRECTIONS_STANDING_STATUSES:
            raise ChangeRejected(f"direction {change.direction_id} does not stand")
        if isinstance(change, DirectionWithdrawn):
            row["status"] = "withdrawn"
        else:
            row["status"] = change.status
            row["reason"] = change.reason
            if change.status != "could_not":
                row["taken_turn"] = change.turn
        writer.set(_DIRECTION, {**held, "directions": rows})
    elif isinstance(change, SettingsChanged):  # the player's settings (settings.md): the ones named, the rest stand
        writer.set(_SETTINGS, {**dict(writer.get(_SETTINGS) or {}), **change.settings})
    elif isinstance(change, (PhaseEntered, GuardSet)):
        actor = change.actor_id if isinstance(change, PhaseEntered) else change.guard_id
        row = writer.get(("simulation_state", "combat_state", "participants", actor))
        if not isinstance(row, dict):
            raise ChangeRejected(f"{actor} is not in the fight")
        update = ({"phase": change.phase} if isinstance(change, PhaseEntered) else {"guards": change.guarded_id})
        if any(row.get(key) != value for key, value in update.items()):
            writer.set(("simulation_state", "combat_state", "participants", actor), {**row, **update})
    elif isinstance(change, CompanionHpChanged):
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
        if not any(row.get("npc_id") == change.npc_id for row in companions):
            raise ChangeRejected(f"{change.npc_id} is not in the party")
        party["companions"] = [{**row, "hp": min(change.hp, int(row.get("max_hp") or change.hp))}
                               if row.get("npc_id") == change.npc_id else row for row in companions]
        writer.set(_PLAYER + ("party_state",), party)
        _show_party(writer)
    elif isinstance(change, DefeatRecorded):
        writer.set(_PLAYER + ("defeats",), change.defeats)
        writer.set(_PLAYER + ("last_defeat",), change.reason)
    elif isinstance(change, CampaignEnded):
        writer.set(("simulation_state", "campaign_end"), {
            "ended": True, "reason": change.reason, "defeated_by": list(change.defeated_by),
            "tick": int(writer.get(("simulation_state", "tick")) or 0)})
    else:  # pragma: no cover - the vocabulary is closed
        raise ChangeRejected(f"unknown change {change!r}")


def _note_memory(writer: _Writer, change: MemoryNoted) -> None:
    """One memory of the hero (memory.md): it replaces the one of the same kind, subject and event, joins the list as
    its newest, and the list is cut to ``keep``, least important first and, between equals, oldest first (so a new
    memory less important than all those kept is not kept). Only a person who gains a memory has their list cut."""
    path = ("simulation_state", "people_memory", change.npc_id)
    key = (change.kind, change.subject, change.event, str(change.guise.get("look") or ""))
    rows = [dict(row) for row in writer.get(path) or () if isinstance(row, dict)
            and (row.get("kind"), row.get("subject"), row.get("event", ""), str(_d(row.get("guise")).get("look") or "")) != key]
    rows.append({"memory_id": change.memory_id, "day": change.day, "kind": change.kind, "subject": change.subject,
                 "event": change.event, "text": change.text, "importance": change.importance, "status": change.status,
                 **({"assault": True} if change.assault else {}),
                 **({"guise": dict(change.guise)} if change.guise else {}), **({"knew": True} if change.knew else {})})
    if len(rows) > change.keep:
        ranked = sorted(range(len(rows)), key=lambda index: (-int(rows[index].get("importance") or 0), -index))
        kept = set(ranked[: change.keep])
        rows = [row for index, row in enumerate(rows) if index in kept]
    writer.set(path, rows)


def _restore(writer: _Writer, change: RevisionRestored) -> None:
    """The earlier document's game, put back: the sheet and the simulation whole, the runtime sections a section
    owns, and the turn count; the rest of the runtime (bookkeeping, narrations) is the campaign's as it is now."""
    from app.apps.rpg.foundation.state.sections import SECTION_PATHS

    earlier = change.document
    for key in ("state", "simulation_state"):
        if isinstance(earlier.get(key), dict):
            writer.set((key,), copy_state(earlier[key]))
    # The game's runtime sections; the interactions section is the campaign's bookkeeping, which goes on.
    game_runtime = {path[1] for name, paths in SECTION_PATHS.items() if name != "interactions"
                    for path in paths if path[0] == "runtime_state"}
    runtime = dict(writer.get(("runtime_state",)) or {})
    before = raw_runtime_state if isinstance(raw_runtime_state := earlier.get("runtime_state"), dict) else {}
    for key in game_runtime:
        runtime.pop(key, None)
        if key in before:
            runtime[key] = copy_state(before[key])
    writer.set(("runtime_state",), runtime)
    manifest = raw_manifest if isinstance(raw_manifest := earlier.get("manifest"), dict) else {}
    for key in ("turn_count", "current_turn"):
        if key in manifest:
            writer.set(("manifest", key), manifest[key])


def _grow_pools(writer: _Writer, hp: int, stamina: int, mana: int) -> None:
    """The hero's pools grown (progression.md): each one's most and current rise by as much, so growing heals."""
    sheet = isinstance(writer.get(("state", "player")), dict)
    for name, gain in (("hp", hp), ("stamina", stamina), ("mana", mana)):
        if not gain:
            continue
        pool = writer.get(_PLAYER + ("resources", name)) or (writer.get(("state", "player", "resources", name))
                                                             if sheet else None)
        pool = dict(pool) if isinstance(pool, dict) else {"current": 0, "max": 0}
        before = int(pool.get("max") or 0)
        _sized(pool, base=_base(pool) + gain)
        pool["current"] = min(pool["max"], int(pool.get("current") or 0) + max(gain, pool["max"] - before))
        _write_pool(writer, name, pool, sheet)


def _growth(writer: _Writer) -> dict[str, Any]:
    growth = dict(writer.get(_PLAYER + ("growth",)) or {})
    growth["bought"] = {key: (dict(value) if isinstance(value, dict) else list(value))
                        for key, value in dict(growth.get("bought") or {}).items()}
    for key, empty in (("skills", {}), ("abilities", []), ("attributes", {})):
        growth["bought"].setdefault(key, empty)
    growth["augments"] = [str(item) for item in growth.get("augments") or ()]
    return growth


def _set_player(writer: _Writer, key: str, value: Any) -> None:
    """A field of the hero, in the simulation and on the play screen's sheet."""
    writer.set(_PLAYER + (key,), value)
    if isinstance(writer.get(("state", "player")), dict):
        writer.set(("state", "player", key), copy_state(value) if isinstance(value, dict) else value)


def _set_skill(writer: _Writer, skill_id: str, **fields: Any) -> None:
    skill = dict(writer.get(_PLAYER + ("skills", skill_id)) or {})
    skill.update(fields)
    writer.set(_PLAYER + ("skills", skill_id), skill)
    if isinstance(writer.get(("state", "player")), dict):
        writer.set(("state", "player", "skills", skill_id), dict(skill))


def _spend_points(writer: _Writer, change: PointsSpent) -> None:
    """Points spent (ability-trees.md): the rules decided what may be bought; the reducer keeps the points honest."""
    points = int(writer.get(_PLAYER + ("unspent_points",)) or 0)
    if points < change.points:
        raise ChangeRejected("not enough points")
    _set_player(writer, "unspent_points", points - change.points)
    growth = _growth(writer)
    bought = growth["bought"]
    if change.kind == "skill":
        practiced = int(dict(writer.get(_PLAYER + ("skills", change.skill_id)) or {}).get("practiced") or 0)
        _set_skill(writer, change.skill_id, level=change.rank, practiced=max(practiced, change.rank),
                   **({"xp": 0, "xp_to_next": 50 * (change.rank + 1)} if practiced <= change.rank else {}))
        bought["skills"][change.skill_id] = int(bought["skills"].get(change.skill_id) or 0) + 1
    elif change.kind == "ability":
        unlocked = [str(item) for item in writer.get(("state", "ability_state", "unlocked")) or ()]
        writer.set(("state", "ability_state", "unlocked"), [*unlocked, change.ability_id])
        ranks = dict(writer.get(("state", "ability_state", "ranks")) or {})
        writer.set(("state", "ability_state", "ranks"), {**ranks, change.ability_id: 1})
        bought["abilities"] = [*bought["abilities"], change.ability_id]
    else:
        writer.set(_PLAYER + ("stats", change.attribute), change.value)
        if isinstance(writer.get(("state", "player")), dict):
            writer.set(("state", "player", "stats", change.attribute), change.value)
        bought["attributes"][change.attribute] = int(bought["attributes"].get(change.attribute) or 0) + 1
    _set_player(writer, "growth", growth)
    _grow_pools(writer, change.max_hp_gain, change.max_stamina_gain, change.max_mana_gain)


def _refund_points(writer: _Writer, change: PointsRefunded) -> None:
    """A respec: the points back, and what they bought undone (practice kept)."""
    _set_player(writer, "unspent_points", int(writer.get(_PLAYER + ("unspent_points",)) or 0) + change.points)
    for skill_id, rank in change.skills.items():
        _set_skill(writer, skill_id, level=rank)
    gone = set(change.abilities)
    unlocked = [str(item) for item in writer.get(("state", "ability_state", "unlocked")) or () if str(item) not in gone]
    writer.set(("state", "ability_state", "unlocked"), unlocked)
    writer.set(("state", "ability_state", "ranks"), {key: value for key, value in dict(
        writer.get(("state", "ability_state", "ranks")) or {}).items() if key not in gone})
    hotbar = {str(slot): str(ability) for slot, ability in dict(writer.get(("state", "hotbar")) or {}).items()
              if str(ability) not in gone}
    writer.set(("state", "hotbar"), hotbar)
    writer.set(("state", "ability_state", "hotbar"), dict(hotbar))
    for attribute, value in change.attributes.items():
        writer.set(_PLAYER + ("stats", attribute), value)
        if isinstance(writer.get(("state", "player")), dict):
            writer.set(("state", "player", "stats", attribute), value)
    growth = _growth(writer)
    growth["bought"] = {"skills": {}, "abilities": [], "attributes": {}}
    _set_player(writer, "growth", growth)
    _shrink_pools(writer, change.max_hp_loss, change.max_stamina_loss, change.max_mana_loss)


def _fit_augment(writer: _Writer, change: AugmentInstalled | AugmentRemoved) -> None:
    growth = _growth(writer)
    fitted = [item for item in growth["augments"] if item != change.augment_id]
    growth["augments"] = [*fitted, change.augment_id] if isinstance(change, AugmentInstalled) else fitted
    giving = {key: value for key, value in dict(growth.pop("augment_points", None) or {}).items() if key != change.augment_id}
    if isinstance(change, AugmentInstalled) and change.points:
        giving[change.augment_id] = change.points
    if giving:
        growth["augment_points"] = giving
    _set_player(writer, "growth", growth)


def _shrink_pools(writer: _Writer, hp: int, stamina: int, mana: int) -> None:
    """The hero's pools made smaller (a respec): each one's most falls, and its current is held under it."""
    sheet = isinstance(writer.get(("state", "player")), dict)
    for name, loss in (("hp", hp), ("stamina", stamina), ("mana", mana)):
        if not loss:
            continue
        pool = writer.get(_PLAYER + ("resources", name)) or (writer.get(("state", "player", "resources", name))
                                                             if sheet else None)
        pool = dict(pool) if isinstance(pool, dict) else {"current": 0, "max": 0}
        _sized(pool, base=max(1, _base(pool) - loss))
        pool["current"] = min(int(pool.get("current") or 0), pool["max"])
        _write_pool(writer, name, pool, sheet)


def _base(pool: dict[str, Any]) -> int:
    """A pool's most before what presses on it (needs.md): its ``base_max``, or, for one kept before that, its most."""
    return int(pool["base_max"]) if isinstance(pool.get("base_max"), int) else int(pool.get("max") or 0)


def _sized(pool: dict[str, Any], *, base: int | None = None, factor: int | None = None) -> None:
    """A pool's most from its base and its factor (hundredths): ``max(1, round(base x factor / 100))``; a pool with
    nothing pressing on it (factor 100) keeps no factor, so older documents stay as they were."""
    base = _base(pool) if base is None else base
    factor = int(pool.get("factor") or 100) if factor is None else factor
    pool["max"] = base if factor == 100 else max(1, (base * factor + 50) // 100)
    if factor == 100 and "factor" not in pool and "base_max" not in pool:
        return
    pool["base_max"], pool["factor"] = base, factor


def _write_pool(writer: _Writer, name: str, pool: dict[str, Any], sheet: bool) -> None:
    writer.set(_PLAYER + ("resources", name), pool)
    if name == "hp":
        writer.set(_PLAYER + ("hp",), pool["current"])
        writer.set(_PLAYER + ("max_hp",), pool["max"])
    if sheet:  # the play screen's sheet shows it
        writer.set(("state", "player", "resources", name), dict(pool))


def _set_factors(writer: _Writer, factors: dict[str, int]) -> None:
    """Each pool's factor set (``MaximumsChanged``): its most follows, and its current is held under it."""
    sheet = isinstance(writer.get(("state", "player")), dict)
    for name, factor in factors.items():
        pool = writer.get(_PLAYER + ("resources", name)) or (writer.get(("state", "player", "resources", name))
                                                             if sheet else None)
        if not isinstance(pool, dict):
            continue
        pool = dict(pool)
        if int(pool.get("factor") or 100) == factor and ("base_max" in pool or factor == 100):
            continue
        base = _base(pool)
        pool["base_max"], pool["factor"] = base, factor
        _sized(pool)
        pool["current"] = min(int(pool.get("current") or 0), pool["max"])
        _write_pool(writer, name, pool, sheet)


def _body(writer: _Writer, change: Any) -> None:
    """The body's own records in the survival section (needs.md)."""
    survival = dict(writer.get(("simulation_state", "survival")) or {})
    if isinstance(change, BodyClocked):
        survival.update(deprived=dict(change.deprived), recovering=dict(change.recovering),
                        awake_minutes=change.awake_minutes)
    elif isinstance(change, AttributesWorn):
        survival["worn"] = {need: dict(points) for need, points in change.worn.items() if points}
    elif isinstance(change, EffectGained):
        kept = [dict(row) for row in survival.get("effects") or () if isinstance(row, dict) and row.get("kind") != change.kind]
        survival["effects"] = [*kept, {"kind": change.kind, "expires_at": change.expires_at,
                                       **({"amount": change.amount} if change.amount else {})}]
    elif isinstance(change, EffectEnded):
        survival["effects"] = [dict(row) for row in survival.get("effects") or ()
                               if isinstance(row, dict) and row.get("kind") != change.kind]
    elif isinstance(change, Foraged):
        searched = {place: dict(row) for place, row in dict(survival.get("foraged") or {}).items()
                    if isinstance(row, dict) and row.get("day") == change.day}  # older days' searches go
        row = searched.get(change.location_id, {"day": change.day, "food": 0, "water": 0})  # materials: section 13
        row[change.kind] = int(row.get(change.kind) or 0) + 1
        searched[change.location_id] = row
        survival["foraged"] = searched
    elif isinstance(change, WaterskinChanged):
        survival["waterskin"] = {"draughts": change.draughts, "quality": change.quality}
    writer.set(("simulation_state", "survival"), survival)


def _water_held(writer: _Writer, item_id: str, items: list[dict[str, Any]]) -> None:
    """A waterskin given up takes its water with it (needs.md): what is carried is held to what the skins left hold."""
    if item_id != WATERSKIN_ITEM:
        return
    survival = writer.get(("simulation_state", "survival"))
    skin = survival.get("waterskin") if isinstance(survival, dict) else None
    if not isinstance(skin, dict):
        return
    room = WATERSKIN_HOLDS * sum(_quantity(item) for item in items if _key(item) == WATERSKIN_ITEM)
    if int(skin.get("draughts") or 0) > room:
        writer.set(("simulation_state", "survival", "waterskin"), {**skin, "draughts": room})


def _play_invention(writer: _Writer, change: InventionAdded) -> None:
    """An invention joins the effective world model, which the rules read, as an authored entry of its family would
    (EV-0, part 2): only adding, under its own new id."""
    play, entry_id = change.play, change.entry_id
    if change.family == "person":
        writer.set(_WORLD + ("npcs", entry_id), dict(change.row))
        if play.get("schedule"):
            routines = [dict(row) for row in writer.get(_WORLD + ("routines",)) or () if isinstance(row, dict)]
            writer.set(_WORLD + ("routines",), [*routines, {"npc_id": entry_id, "schedule": list(play["schedule"]),
                                                            "goals": []}])
        if play.get("knowledge"):
            known = [dict(row) for row in writer.get(_WORLD + ("knowledge",)) or () if isinstance(row, dict)]
            writer.set(_WORLD + ("knowledge",), [*known, {"npc_id": entry_id, "facts": list(play["knowledge"])}])
    elif change.family == "place":
        writer.set(_WORLD + ("locations", entry_id), dict(change.row))
        if change.row.get("hidden") is not True:  # a hidden place joins the roads when it is found (EV-10)
            _join_roads(writer, entry_id, change.name, play.get("roads") or ())
        master = play.get("master") if isinstance(play.get("master"), dict) else {}
        if master.get("region") and master.get("creature"):  # a region's master's lair (enemies.md, 10)
            region = dict(writer.get(_WORLD + ("region_play", str(master["region"]))) or {})
            writer.set(_WORLD + ("region_play", str(master["region"])),
                       {**region, "master": {"creature": str(master["creature"]), "lair": entry_id}})
        for room in (play.get("site") or {}).get("rooms") or ():  # a site's rooms, each a place, one way to the next
            writer.set(_WORLD + ("locations", str(room["id"])), {
                "name": str(room.get("name") or ""), "description": str(room.get("description") or ""),
                "region_id": str(change.row.get("region_id") or ""), "deferred": True, "site_id": entry_id,
                "exits": {}, **({"map_id": str(room["map"]["map_id"])} if isinstance(room.get("map"), dict) else {}),
                # a room is its site's ground (enemies.md, 1)
                **({"land": dict(change.row["land"])} if isinstance(change.row.get("land"), dict) else {})})
            _join_roads(writer, str(room["id"]), str(room.get("name") or ""),
                        [{"to": str(room.get("from") or entry_id), "travel_time": "5 minutes"}])
            loot = str(room.get("loot_item_id") or "")
            item = next((dict(row) for row in writer.get(_WORLD + ("items",)) or ()
                         if isinstance(row, dict) and row.get("id") == loot), None)
            instance = room.get("loot") if isinstance(room.get("loot"), dict) else None
            unique = item is not None and isinstance(item.get("gear"), dict) and item["gear"].get("unique") is True
            # The site's reward, where its last room is: the instance the rule made; a bare row only for an older
            # rule's room, never for a unique (made once, gear-and-items.md section 5).
            if instance or item is not None and not unique:
                ground = _ground(writer, str(room["id"]))
                _put(ground, dict(instance) if instance else {
                    "item_id": loot, "name": str(item.get("name") or loot), "quantity": 1,
                    "category": str(item.get("type") or "")})
                if instance and isinstance(instance.get("gear"), dict):
                    _register_unique(writer, instance["gear"], str(instance.get("definition_id") or loot))
                writer.set(("simulation_state", "world_items", "by_location", str(room["id"])), ground)
    elif change.family == "item":
        items = [dict(row) for row in writer.get(_WORLD + ("items",)) or () if isinstance(row, dict)]
        writer.set(_WORLD + ("items",), [*items, dict(change.row)])
        stack = dict(play["instance"]) if isinstance(play.get("instance"), dict) else {
            "item_id": entry_id, "name": change.name, "quantity": 1, "category": str(change.row.get("type") or ""),
            **({"description": change.row["effect"]} if change.row.get("effect") else {})}
        if play.get("location_id"):
            ground = _ground(writer, str(play["location_id"]))
            _put(ground, stack)
            if isinstance(stack.get("gear"), dict):
                _register_unique(writer, stack["gear"], entry_id)
            writer.set(("simulation_state", "world_items", "by_location", str(play["location_id"])), ground)
        if play.get("offer"):
            seller = str(play["offer"].get("provider_id") or "")
            offers = [dict(row) for row in writer.get(_WORLD + ("offers", seller)) or () if isinstance(row, dict)]
            writer.set(_WORLD + ("offers", seller), [*offers, dict(play["offer"])])
        for offer in play.get("stall_offers") or ():  # its shots, at every stall (ammunition.md, 5)
            seller = str(offer.get("provider_id") or "")
            offers = [dict(row) for row in writer.get(_WORLD + ("offers", seller)) or () if isinstance(row, dict)]
            if offers and offer.get("offer_key") not in {row.get("offer_key") for row in offers}:
                writer.set(_WORLD + ("offers", seller), [*offers, dict(offer)])
    elif change.family == "creature":
        writer.set(("simulation_state", "campaign_mechanics", "creatures", entry_id), dict(play.get("combat") or {}))
        if isinstance(play.get("item_definitions"), dict) and play["item_definitions"]:  # its drops (enemies.md, 11)
            held = dict(writer.get(_WORLD + ("item_definitions",)) or {})
            writer.set(_WORLD + ("item_definitions",), {**held, **play["item_definitions"]})
    else:
        writer.set(_WORLD + ("quests", entry_id), dict(change.row))


def _kin_kept(writer: _Writer, npc_id: str, rows: list[Any]) -> list[dict[str, Any]]:
    """A folded person's ``kin`` rows less any partner tie the one-partner invariant refuses, read against the world
    as folded so far (family.md, section 3): population's breach is dropped, as its package check drops one."""
    simulation = writer.get(("simulation_state",)) or {}
    kept: list[dict[str, Any]] = []
    partnered = False
    for row in rows:
        row = dict(row) if isinstance(row, dict) else {}
        tie = _kinship.tie_from_view(npc_id, row, source="population")
        if tie is None:
            continue
        if tie["kind"] == "partner" and tie["state"] in _kinship.CURRENT:
            other = _kinship.other_end(tie, npc_id)
            if partnered or _kinship.partner_free(simulation, npc_id, tie["state"], other=other) or (
                    other in _kinship.people(simulation)
                    and _kinship.partner_free(simulation, other, tie["state"], other=npc_id)):
                continue
            partnered = True
        kept.append(row)
    return kept


def _fold_population(writer: _Writer, change: PopulationFolded) -> None:
    """A slice of a town's made people joins the world model (population.md, 4): each person, their day, and for a
    trader their stall and offers, with the kinds of trade added to the place's services; the unit's record notes
    the slice (a second fold of it is refused) and, with the first slice, the crowd."""
    record = dict(writer.get(("simulation_state", "population", change.unit_id)) or {})
    slices = dict(record.get("slices") or {})
    if str(change.slice) in slices:
        raise ChangeRejected(f"slice {change.slice} of {change.unit_id} is folded in already")
    if record and record.get("digest") != change.digest:
        raise ChangeRejected(f"{change.unit_id} was peopled from another package")
    routines = [dict(row) for row in writer.get(_WORLD + ("routines",)) or () if isinstance(row, dict)]
    added: list[str] = []
    for made in change.people:
        npc = dict(made.get("npc") or {})
        npc_id = str(npc.get("id") or "")
        if not npc_id or writer.get(_WORLD + ("npcs", npc_id)) is not None:
            raise ChangeRejected(f"{npc_id or 'a made person'} is already one of the world's people")
        if npc.get("kin"):  # a tie that would give someone a second partner is dropped, never the person (family.md, 3)
            npc["kin"] = _kin_kept(writer, npc_id, list(npc.get("kin") or ()))
        writer.set(_WORLD + ("npcs", npc_id), npc)
        routines.append(dict(made.get("routine") or {"npc_id": npc_id, "schedule": [], "goals": []}))
        added.append(npc_id)
        provider = made.get("provider")
        if isinstance(provider, dict):
            writer.set(_WORLD + ("providers", npc_id), dict(provider))
            writer.set(_WORLD + ("offers", npc_id), [dict(row) for row in made.get("offers") or () if isinstance(row, dict)])
            if isinstance(made.get("item_definitions"), dict) and made["item_definitions"]:  # their goods' definitions
                held = dict(writer.get(_WORLD + ("item_definitions",)) or {})
                writer.set(_WORLD + ("item_definitions",), {**held, **made["item_definitions"]})
            place = str(provider.get("location_id") or "")
            services = [str(kind) for kind in writer.get(_WORLD + ("locations", place, "services")) or ()]
            wanted = [str(kind) for kind in provider.get("service_kinds") or () if str(kind) not in services]
            if wanted and isinstance(writer.get(_WORLD + ("locations", place)), dict):
                writer.set(_WORLD + ("locations", place, "services"), [*services, *wanted])
    writer.set(_WORLD + ("routines",), routines)
    slices[str(change.slice)] = len(added)
    record.update(anchor=change.anchor, places=list(change.places), digest=change.digest, slices=slices,
                  slice_count=change.slice_count, people=[*(str(npc) for npc in record.get("people") or ()), *added])
    if change.slice == 0:
        record["crowd"] = {place: dict(counts) for place, counts in change.crowd.items()}
    writer.set(("simulation_state", "population", change.unit_id), record)


_WAYSIDE = ("simulation_state", "wayside")
_ECOLOGY = ("simulation_state", "ecology")


def _advance_ecology(writer: Any, change: EcologyAdvanced) -> None:
    """The last champion met, and a champion's name used, never twice for one creature (enemies.md, 8)."""
    if change.last_champion:
        writer.set(_ECOLOGY + ("last_champion",), dict(change.last_champion))
    if change.name_used and change.definition_id:
        used = writer.get(_ECOLOGY + ("names_used", change.definition_id))
        used = [str(name) for name in used] if isinstance(used, list) else []
        if change.name_used not in used:
            writer.set(_ECOLOGY + ("names_used", change.definition_id), [*used, change.name_used])
    region = str(change.calm.get("region") or "")
    if region:
        writer.set(_ECOLOGY + ("calm", region), dict(change.calm))
    for definition_id, note in sorted(change.bestiary.items()):
        held = writer.get(_ECOLOGY + ("bestiary", definition_id))
        writer.set(_ECOLOGY + ("bestiary", definition_id), _noted(held if isinstance(held, dict) else {}, note))


def _noted(entry: dict[str, Any], note: dict[str, Any]) -> dict[str, Any]:
    """A bestiary entry with a note added (enemies.md, 13b): counts summed, places, ranks, drops and resistances
    gathered once each, a learned weakness kept."""
    out = {"met": int(entry.get("met") or 0) + int(note.get("met") or 0),
           "beaten": int(entry.get("beaten") or 0) + int(note.get("beaten") or 0)}
    for key, single in (("ranks", "rank"), ("regions", "region"), ("terrains", "terrain"), ("drops", "drops"),
                        ("resisted", "resisted")):
        kept = [str(value) for value in entry.get(key) or () if str(value)]
        added = note.get(single)
        for value in (added if isinstance(added, list) else [added] if added else []):
            if str(value) and str(value) not in kept:
                kept.append(str(value))
        out[key] = kept
    out["learned"] = str(note.get("learned") or entry.get("learned") or "")
    return out
WAYSIDE_MET_KEPT = 20  # the last encounters ended, kept for the record


def _add_wayside_card(writer: _Writer, change: WaysideCardAdded) -> None:
    """A card the game master cast, at the end of its region's deck, the cards it names as dropped gone from it; a
    card already dealt or drawn is refused."""
    card_id = str(change.card.get("card_id") or "")
    deck = [dict(row) for row in writer.get(_WAYSIDE + ("deck", change.region_id)) or () if isinstance(row, dict)]
    met = writer.get(_WAYSIDE + ("met",)) or ()
    held = writer.get(_WAYSIDE + ("encounter",))
    if not card_id or any(row.get("card_id") == card_id for row in deck) or any(
            isinstance(row, dict) and row.get("card_id") == card_id for row in met) or (
            isinstance(held, dict) and held.get("card_id") == card_id):
        raise ChangeRejected(f"the wayside card {card_id or '?'} is dealt already")
    deck = [row for row in deck if row.get("card_id") not in change.dropped]
    writer.set(_WAYSIDE + ("deck", change.region_id), [*deck, dict(change.card)])


def _open_encounter(writer: _Writer, change: EncounterOpened) -> None:
    """The encounter under way, its card taken from its region's deck, and its strangers among the world's people
    (a seller with their stall and wares)."""
    encounter = dict(change.encounter)
    held = writer.get(_WAYSIDE + ("encounter",))
    if isinstance(held, dict) and held:
        raise ChangeRejected("a wayside encounter is under way already")
    region, card_id = str(encounter.get("region_id") or ""), str(encounter.get("card_id") or "")
    if encounter.get("kind") != "bounty_hunters":  # hunters are the law's, drawn from no deck (crime-and-law.md, 11)
        deck = [dict(row) for row in writer.get(_WAYSIDE + ("deck", region)) or () if isinstance(row, dict)]
        if not any(row.get("card_id") == card_id for row in deck):
            raise ChangeRejected(f"the wayside card {card_id or '?'} is not in {region or '?'}'s deck")
        writer.set(_WAYSIDE + ("deck", region), [row for row in deck if row.get("card_id") != card_id])
        writer.set(_WAYSIDE + ("drawn", region), int(writer.get(_WAYSIDE + ("drawn", region)) or 0) + 1)
    for made in change.people:
        npc = dict(made.get("npc") or {})
        npc_id = str(npc.get("id") or "")
        if not npc_id or writer.get(_WORLD + ("npcs", npc_id)) is not None:
            raise ChangeRejected(f"{npc_id or 'a stranger'} is already one of the world's people")
        writer.set(_WORLD + ("npcs", npc_id), npc)
        if isinstance(made.get("provider"), dict):
            writer.set(_WORLD + ("providers", npc_id), dict(made["provider"]))
            writer.set(_WORLD + ("offers", npc_id), [dict(row) for row in made.get("offers") or () if isinstance(row, dict)])
            if isinstance(made.get("item_definitions"), dict) and made["item_definitions"]:  # their goods' definitions
                held = dict(writer.get(_WORLD + ("item_definitions",)) or {})
                writer.set(_WORLD + ("item_definitions",), {**held, **made["item_definitions"]})
    writer.set(_WAYSIDE + ("encounter",), encounter)


_PROFILES = ("simulation_state", "npc_profiles")
_ASKS = ("simulation_state", "npc_asks")
_MANNER = ("simulation_state", "npc_manner")
_THREATS = ("simulation_state", "npc_threats")
_UNRESOLVED = frozenset({"open", "met"})


def _people_terms(writer: _Writer, change: Any) -> None:
    """A person's profile, come once; and the life of what they ask of the hero (real-people.md, 1 and 2): made,
    met, granted or closed, each from the state the last left it in."""
    if isinstance(change, PersonProfiled):
        if isinstance(writer.get(_PROFILES + (change.npc_id,)), dict):
            raise ChangeRejected(f"{change.npc_id} already has a profile")
        writer.set(_PROFILES + (change.npc_id,), {**dict(change.profile), "provenance": change.provenance})
        return
    if isinstance(change, ProfileExtended):  # beside the profile: the author's profile stays the world's own
        held = writer.get(_PROFILES + (change.npc_id,))
        held = dict(held) if isinstance(held, dict) else {}
        if set(change.fields) & set(held):
            raise ChangeRejected(f"{change.npc_id}'s profile has {sorted(set(change.fields) & set(held))} already")
        writer.set(_PROFILES + (change.npc_id,), {**held, **dict(change.fields)})
        return
    if isinstance(change, AskMade):
        if isinstance(writer.get(_ASKS + (change.ask_id,)), dict):
            raise ChangeRejected(f"ask {change.ask_id} already made")
        held = writer.get(_ASKS)
        if any(isinstance(row, dict) and row.get("npc_id") == change.npc_id and row.get("subject") == change.subject
               and row.get("status") in _UNRESOLVED for row in (held.values() if isinstance(held, dict) else ())):
            raise ChangeRejected(f"{change.npc_id} already asks about {change.subject}")
        writer.set(_ASKS + (change.ask_id,), {"ask_id": change.ask_id, "npc_id": change.npc_id,
                                              "subject": change.subject, "kind": change.kind, "about": change.about,
                                              "ways": dict(change.ways), "made_at": change.made_at,
                                              "expires_at": change.expires_at, "status": "open"})
        return
    row = writer.get(_ASKS + (change.ask_id,))
    if not isinstance(row, dict):
        raise ChangeRejected(f"no ask {change.ask_id}")
    status = row.get("status")
    if isinstance(change, AskMet):
        if status != "open":
            raise ChangeRejected(f"ask {change.ask_id} is {status}, not open")
        writer.set(_ASKS + (change.ask_id,), {**row, "status": "met", "met_at": change.met_at, "met_by": change.way,
                                               **({"look": dict(change.look)} if change.look else {})})
    elif isinstance(change, AskGranted):
        if status != "met":
            raise ChangeRejected(f"ask {change.ask_id} is {status}, not met")
        writer.set(_ASKS + (change.ask_id,), {**row, "status": "granted"})
    else:
        if status not in _UNRESOLVED:
            raise ChangeRejected(f"ask {change.ask_id} is already {status}")
        writer.set(_ASKS + (change.ask_id,), {**row, "status": "closed", "reason": change.reason})


def _people_mood(writer: _Writer, change: Any) -> None:
    """How the hero's manner landed today, and threats answered (real-people.md, 4, version 2)."""
    if isinstance(change, ConversationEnded):  # what a power read of them goes with the talk (powers.md, 6)
        read = writer.get(("simulation_state", "dialogue", "read"))
        if isinstance(read, dict) and read.get("npc_id") == change.npc_id:
            writer.set(("simulation_state", "dialogue", "read"), {})
    if isinstance(change, MannerLanded):
        held = writer.get(_MANNER + (change.npc_id,))
        held = dict(held) if isinstance(held, dict) and held.get("day") == change.day else {"day": change.day,
                                                                                            "points": 0, "counted": []}
        counted = [str(manner) for manner in held.get("counted") or ()]
        if change.manner in counted:
            raise ChangeRejected(f"{change.manner} already counted with {change.npc_id} today")
        points = max(-3, min(3, int(held.get("points") or 0) + change.points))
        writer.set(_MANNER + (change.npc_id,), {"day": change.day, "points": points,
                                                "counted": [*counted, change.manner]})
        return
    held = writer.get(_THREATS + (change.npc_id,))
    held = dict(held) if isinstance(held, dict) else {}
    if isinstance(change, ThreatAnswered):
        answered = [dict(row) for row in held.get("answered") or () if isinstance(row, dict)]
        held["answered"] = [*answered, {"reaction": change.reaction, "day": change.day}][-10:]
    else:
        held["ended_until"] = change.until
    writer.set(_THREATS + (change.npc_id,), held)


def _end_encounter(writer: _Writer, change: EncounterEnded) -> None:
    """The encounter over: its strangers gone leave the world, and what the campaign kept of them (their regard,
    memories, place in the index and the sheet's relationships); those kept stay, people who roam where they were
    met."""
    held = writer.get(_WAYSIDE + ("encounter",))
    if not isinstance(held, dict) or held.get("encounter_id") != change.encounter_id:
        raise ChangeRejected(f"the wayside encounter {change.encounter_id} is not under way")
    _leave_world(writer, change.gone, change.kept)
    met = [dict(row) for row in writer.get(_WAYSIDE + ("met",)) or () if isinstance(row, dict)]
    met.append({"encounter_id": change.encounter_id, "card_id": str(held.get("card_id") or ""),
                "kind": str(held.get("kind") or ""), "outcome": change.outcome, "kept": list(change.kept)})
    writer.set(_WAYSIDE + ("met",), met[-WAYSIDE_MET_KEPT:])
    writer.set(_WAYSIDE + ("encounter",), {})


def _leave_world(writer: _Writer, gone: Sequence[str], kept: Sequence[str] = ()) -> None:
    """People met on the road gone from the world, with what the campaign kept of them; those ``kept`` roam."""
    people = writer.get(_WORLD + ("npcs",))
    people = dict(people) if isinstance(people, dict) else {}
    names = []
    for npc_id in gone:
        names.append(str((people.pop(npc_id, None) or {}).get("name") or ""))
    for npc_id in kept:
        if isinstance(people.get(npc_id), dict):
            people[npc_id] = {**{key: value for key, value in people[npc_id].items() if key != "stranger"},
                              "roams": True}
    writer.set(_WORLD + ("npcs",), people)
    for key in ("providers", "offers"):
        rows = writer.get(_WORLD + (key,))
        if isinstance(rows, dict) and any(npc_id in rows for npc_id in gone):
            writer.set(_WORLD + (key,), {npc_id: row for npc_id, row in rows.items() if npc_id not in gone})
    for key in ("relationship_state", "people_memory", "npc_index"):
        rows = writer.get(("simulation_state", key))
        if isinstance(rows, dict) and any(npc_id in rows for npc_id in gone):
            writer.set(("simulation_state", key), {npc_id: row for npc_id, row in rows.items() if npc_id not in gone})
    sheet = writer.get(("state", "relationships"))
    if isinstance(sheet, list) and any(isinstance(row, dict) and row.get("name") in names for row in sheet):
        writer.set(("state", "relationships"), [row for row in sheet
                                                if not (isinstance(row, dict) and _name_gone(row, names))])


def _name_gone(row: dict[str, Any], names: list[str]) -> bool:
    return bool(row.get("name")) and row.get("name") in names


def _join_roads(writer: _Writer, place_id: str, name: str, roads: Any) -> None:
    """A place's roads, both ways: a route to each place it names, and an exit there back to it."""
    routes = [dict(row) for row in writer.get(_WORLD + ("routes",)) or () if isinstance(row, dict)]
    for road in roads or ():
        other = str(road.get("to") or "")
        routes.append({"id": f"route:{place_id}:{other}", "from": place_id, "to": other,
                       "travel_time": str(road.get("travel_time") or "30 minutes")})
        exits = dict(writer.get(_WORLD + ("locations", other, "exits")) or {})
        writer.set(_WORLD + ("locations", other, "exits"), {**exits, name.casefold(): place_id})
        own = dict(writer.get(_WORLD + ("locations", place_id, "exits")) or {})
        other_name = str(writer.get(_WORLD + ("locations", other, "name")) or other)
        writer.set(_WORLD + ("locations", place_id, "exits"), {**own, other_name.casefold(): other})
    writer.set(_WORLD + ("routes",), routes)


def _fact(writer: _Writer, change: FactSet | FactClaimed | FactLearned | LaterFactSet | LaterFactSettled | DeedCounted) -> None:
    """A world fact written, claimed or learned, and a later one waiting or settled (delayed-consequences.md): every
    write takes the campaign's next number, but a landing, which brings its deed's own."""
    try:
        if isinstance(change, (LaterFactSet, LaterFactSettled, DeedCounted)):
            writer.set(_LATER, _facts_book.apply(writer.get(_LATER) or {}, change))
            return
        held = writer.get(_FACTS + (change.fact_id,))
        if isinstance(change, FactLearned):
            word = writer.get(_WORD + ("words", change.word_id)) if change.word_id else None
            row = _facts_book.learned(held, change, word)
        else:
            order = change.order
            if order is None:
                order = _facts_book.next_order(writer.get(_LATER))
                writer.set(_LATER + (_facts_book.ORDER,), order)
            row = _facts_book.written(held, change, order=order, tick=int(writer.get(("simulation_state", "tick")) or 0))
    except _facts_book.FactsRefused as error:
        raise ChangeRejected(str(error)) from error
    if row != held:
        writer.set(_FACTS + (change.fact_id,), row)
        _show_what_has_changed(writer)


def _show_what_has_changed(writer: _Writer) -> None:
    """The sheet's "What has changed" (EV-1): the line of each fact the hero knows, as they know it, and its cause."""
    writer.set(("state", "what_has_changed"), _facts_book.journal_lines(writer.get(_FACTS)))


def _show_standing(writer: _Writer) -> None:
    """The sheet's standing with each group (EV-1): its name, the value, and the band the player reads."""
    groups = writer.get(("simulation_state", "world_model", "groups")) or {}
    writer.set(("state", "group_standing"), [
        {"group_id": group, "name": str((groups.get(group) or {}).get("name") or group) if isinstance(groups, dict) else group,
         "standing": int(value), "band": standing_band(int(value))}
        for group, value in sorted((writer.get(("simulation_state", "group_standing")) or {}).items())])


def _show_cooldowns(writer: _Writer) -> None:
    """The play screen's cooldowns: the hero's turns left before each ability is ready again."""
    played = writer.get(("state", "played_turns"))
    turn = int((writer.get(("state", "turn_count")) if played is None else played) or 0)
    ready = writer.get(("state", "ability_state", "ready_at")) or {}
    writer.set(("state", "ability_state", "cooldowns"),
               {str(ability_id): int(at) - turn - 1 for ability_id, at in ready.items() if int(at) - turn - 1 > 0})


def _show_party(writer: _Writer) -> None:
    """The play screen's party: each companion's name, role and health, as the simulation holds them (a companion who
    joined in play was in the simulation's party only, and the party panel stayed empty)."""
    if not isinstance(writer.get(("state",)), dict):
        return
    companions = [row for row in writer.get(_PLAYER + ("party_state", "companions")) or () if isinstance(row, dict)]
    relations = writer.get(("simulation_state", "relationship_state"))
    relations = relations if isinstance(relations, dict) else {}

    def trust(npc_id: str) -> int:
        row = relations.get(npc_id)
        return int((row.get("trust") or row.get("score") or 0) if isinstance(row, dict) else 0)

    places = writer.get(_WORLD + ("locations",))
    places = places if isinstance(places, dict) else {}

    def place(location_id: str) -> str:
        row = places.get(location_id)
        return str((row.get("name") if isinstance(row, dict) else "") or location_id)

    from app.apps.rpg.foundation.state import captives_book as _captives_book

    captives = _captives_book.held(writer.get(_INTRIGUE))

    def away(row: dict[str, Any]) -> dict[str, Any]:
        """Where a member who isn't with the hero is: waiting, or held, and that only as far as the hero knows."""
        if not row.get("waiting_at"):
            return {}
        held = captives.get(str(row.get("npc_id") or ""))
        if held is None:
            return {"waiting": place(str(row["waiting_at"]))}
        where = place(str(held.get("place_id") or "")) if held.get("known") else str(held.get("told_as") or "")
        return {"held": True, **({"held_at": where} if where else {})}

    now = int(writer.get(("simulation_state", "environment", "absolute_minutes")) or 0)
    # A member's bond in words, never the number (party.md, 2, Q-164), a hireling's offer to stay unpaid, and where
    # one told to wait is waiting (party.md, 3).
    writer.set(("state", "party"), [
        {"npc_id": str(row.get("npc_id") or ""), "name": str(row.get("name") or row.get("npc_id") or ""),
         "class": str(row.get("role") or "companion"), "role": str(row.get("role") or "companion"),
         "hp": row.get("hp"), "max_hp": row.get("max_hp"), "kind": str(row.get("kind") or "companion"),
         **({"level": int(row["level"])} if row.get("level") else {}),
         "wage": int(row.get("wage") or 0), "bond": tier(trust(str(row.get("npc_id") or ""))),
         "offer": row.get("offer_made") is True,
         **away(row),
         **({"body": words} if (words := member_need_words(row)) else {}),
         **({"path": taken} if (taken := [pick["pick"] for pick in picks_taken(row) if pick["pick"] in PICKS]) else {}),
         **({"powers": [_power_shown(row, power, now) for power in held]} if (held := powers_held(row)) else {}),
         **({"learn": len(waiting)} if (waiting := picks_waiting(row)) else {}),
         **({"choose_own": True} if row.get("choose_own") is True else {}),
         **({"gear": gear} if (gear := _gear_shown(row)) else {}),
         **({"romance": words} if (words := _romance_shown(writer, relations, str(row.get("npc_id") or ""))) else {})}
        for row in companions])


def _power_shown(row: dict[str, Any], power: dict[str, Any], now: int) -> dict[str, Any]:
    """A member's power on their card (powers.md, 8): what it is in the world's words, and whether today's use of it
    outside a fight is gone."""
    return {"ability_id": str(power["ability_id"]), "name": str(power.get("name") or power["ability_id"]),
            "description": str(power.get("description") or ""), "told": dict(power.get("told") or {}),
            **({"used_today": True} if power_back_at(row, str(power["ability_id"])) > now else {})}


def _romance_shown(writer: _Writer, relations: dict[str, Any], npc_id: str) -> str:
    """A member's romance with the hero, for their card (party.md, 10): its stage in words, and from ``interested``
    on, whether they'd want to be the only one (the author's or the profile's ``exclusive``; no value is yes), so the
    hero knows before courting. Nothing at no stage."""
    stage = romance_held(relations.get(npc_id)).get("stage")
    if stage not in STAGE_WORDS or writer.get(("simulation_state", "campaign_rules", "settings", "romance")) == "off":
        return ""
    authored = writer.get(_WORLD + ("npcs", npc_id, "profile"))
    held = writer.get(("simulation_state", "npc_profiles", npc_id))
    exclusive = next((row.get("exclusive") for row in (authored, held)
                      if isinstance(row, dict) and isinstance(row.get("exclusive"), bool)), True)
    return f"{STAGE_WORDS[stage]}. " + ("They'd want to be the only one." if exclusive
                                       else "They don't ask to be the only one.")


def _gear_shown(row: dict[str, Any]) -> list[dict[str, Any]]:
    """What a member wears, for their card: the slot, the name, and whether it is the hero's (party.md, 5)."""
    held, worn = _member_gear(row)
    names = {_key(item): item for item in held}
    return [{"slot": slot, "name": str(names.get(item_id, {}).get("name") or item_id),
             "lent": names.get(item_id, {}).get("owner") == "hero"} for slot, item_id in sorted(worn.items())]


def _show_regard(writer: _Writer, name: str, trust: int, *, member: bool = False) -> None:
    """The play screen's relationships list: the person's standing with the hero, as the sheet words it; a member's
    by their bond's tier, with the number hidden (party.md, 2)."""
    rows = writer.get(("state", "relationships"))
    if not isinstance(writer.get(("state",)), dict):
        return
    rows = [dict(row) for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    stance = "Friendly" if trust >= 50 else "Hostile" if trust <= -50 else "Wary" if trust < 0 else "Neutral"
    entry = ({"name": name, "stance": tier(trust).capitalize(), "member": True} if member
             else {"name": name, "stance": stance, "score": trust})
    rows = [entry if row.get("name") == name else row for row in rows]
    writer.set(("state", "relationships"), rows if entry in rows else [*rows, entry])


def _leave_party(writer: _Writer, npc_id: str) -> None:
    """A member gone from the party (``CompanionLeft``, ``CompanionDied``): what the hero lent goes back into the pack,
    their own goes with them (party.md, 5), and their standing is shown as anyone's, with its number."""
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    gone = next((dict(row) for row in party.get("companions") or () if row.get("npc_id") == npc_id), {})
    lent = [item for item in _member_gear(gone)[0] if item.get("owner") == "hero"] if gone else []
    if lent:
        pack = _items(writer)
        for item in lent:
            _put(pack, _unowned(item))
        _write_items(writer, pack)
    companions = [dict(row) for row in party.get("companions") or () if row.get("npc_id") != npc_id]
    writer.set(_PLAYER + ("party_state",), {**party, "companions": companions})
    _show_party(writer)
    kept = writer.get(("simulation_state", "relationship_state", npc_id))
    if gone and isinstance(kept, dict):
        _show_regard(writer, str(gone.get("name") or npc_id), int(kept.get("trust") or kept.get("score") or 0))


def _romance(writer: _Writer, change: Any) -> None:
    """Affection and a romance with the hero, on the person's relation row beside their trust (party.md, 10): a row
    first written here gets the defaults, as the romance upgrade gives an older one."""
    path = ("simulation_state", "relationship_state", change.npc_id)
    kept = writer.get(path)
    kept = dict(kept) if isinstance(kept, dict) else {"trust": 0, "history": []}
    affection = affection_held(kept)
    romance = romance_held(kept)
    if isinstance(change, AffectionChanged):
        affection = max(0, min(AFFECTION_MOST, affection + change.delta))
        today = romance.get("today") if isinstance(romance.get("today"), dict) else {}
        if today.get("day") != change.day:
            today = {"day": change.day, "gained": 0, "sources": []}
        romance["today"] = {"day": change.day, "gained": int(today.get("gained") or 0) + max(0, change.delta),
                            "sources": list(dict.fromkeys([*(today.get("sources") or ()), change.reason]))}
        moved = {"delta": change.delta, "reason": change.reason, "day": change.day}
    elif isinstance(change, RomanceStageChanged):
        romance.update(stage=change.stage, since=change.day)
        moved = {"stage": change.stage, "day": change.day}
    elif isinstance(change, RomanceScene):  # the stage's scene is had: none is pending until the next stage
        romance["scene"] = change.stage
        moved = {"scene": change.stage, "day": change.day}
    else:
        romance.update(stage="none", since=change.day, until=change.until, scene="none")  # a new one has its own
        moved = {"ended": change.by, "reason": change.reason, "day": change.day}
    romance["history"] = [*romance["history"], moved][-ROMANCE_KEPT:]
    writer.set(path, {**kept, "affection": affection, "romance": romance})
    if any(isinstance(row, dict) and row.get("npc_id") == change.npc_id
           for row in writer.get(_PLAYER + ("party_state", "companions")) or ()):
        _show_party(writer)  # a member's card says where a romance stands (party.md, 10)


def _show_dead(writer: _Writer, name: str) -> None:
    """The relationships list: a person the hero killed is shown dead, without a standing (Q-182)."""
    rows = writer.get(("state", "relationships"))
    if not isinstance(rows, list) or not any(isinstance(row, dict) and row.get("name") == name for row in rows):
        return
    writer.set(("state", "relationships"), [{"name": name, "stance": "Dead", "dead": True}
                                            if isinstance(row, dict) and row.get("name") == name else row
                                            for row in rows])


def _show_worn(writer: _Writer, slot: str, name: str) -> None:
    """The sheet's list of worn gear, as the store has it (``name`` empty: the slot is bare)."""
    sheet = writer.get(("state", "player"))
    if not isinstance(sheet, dict):
        return
    label = SLOT_LABELS.get(slot, slot.replace("_", " ").title())
    worn = [dict(row) for row in sheet.get("equipment") or () if isinstance(row, dict)
            and str(row.get("slot") or "").casefold() != label.casefold()]
    writer.set(("state", "player", "equipment"), [*worn, {"slot": label, "name": name}] if name else worn)


def _unequip_gone(writer: _Writer) -> None:
    """Gear no longer carried is no longer worn."""
    equipment = writer.get(_STORE + ("equipment",))
    if not isinstance(equipment, dict) or not equipment:
        return
    carried = {_key(item) for item in _items(writer) if _quantity(item) > 0}
    for slot, item_id in list(equipment.items()):
        if str(item_id) not in carried:
            equipment = {key: value for key, value in equipment.items() if key != slot}
            writer.set(_STORE + ("equipment",), equipment)
            _show_worn(writer, slot, "")


def _show_progression(writer: _Writer, *, xp: int, xp_to_next: int | None = None, level: int | None = None) -> None:
    """The play screen's sheet shows the hero's experience and level as the simulation keeps them."""
    sheet = writer.get(("state", "player"))
    if not isinstance(sheet, dict):
        return
    meter = raw_xp if isinstance(raw_xp := sheet.get("xp"), dict) else {}
    writer.set(("state", "player", "xp"), {**meter, "current": xp,
                                           "max": xp_to_next or int(meter.get("max") or 0) or 100})
    if level is not None:
        writer.set(("state", "player", "level"), level)


_RUNTIME = ("runtime_state",)
TIMELINE_KEPT, RECENT_INTERACTIONS_KEPT, LIFECYCLES_KEPT = 50, 12, 64


def _kept_last(mapping: dict[str, Any], count: int) -> dict[str, Any]:
    return dict(list(mapping.items())[-count:])


def _show_timeline(writer: _Writer, timeline: dict[str, Any], events: list[dict[str, Any]]) -> None:
    """The timeline written with its events, and the recent and last interactions it shows."""
    timeline["events"] = events
    writer.set(_RUNTIME + ("interaction_timeline",), timeline)
    writer.set(_RUNTIME + ("recent_interactions",), copy_state(events[-RECENT_INTERACTIONS_KEPT:]))
    if events:
        writer.set(_RUNTIME + ("last_interaction",), copy_state(events[-1]))


def _record_interaction(writer: _Writer, event: dict[str, Any]) -> None:
    timeline = dict(writer.get(_RUNTIME + ("interaction_timeline",)) or {})
    events = [copy_state(row) for row in timeline.get("events") or () if isinstance(row, dict)]
    events = [*events, copy_state(event)][-TIMELINE_KEPT:]
    timeline.update(format_version=event.get("format_version") or timeline.get("format_version"),
                    last_sequence=event.get("sequence"), state_revision=event.get("state_revision"))
    writer.set(_RUNTIME + ("interaction_seq",), event.get("sequence"))
    writer.set(_RUNTIME + ("state_revision",), event.get("state_revision"))
    _show_timeline(writer, timeline, events)


def _replay_interactions(writer: _Writer, replayed: list[dict[str, Any]]) -> None:
    timeline = dict(writer.get(_RUNTIME + ("interaction_timeline",)) or {})
    by_id = {str(row.get("interaction_id") or f"sequence:{row.get('sequence')}"): dict(row)
             for row in timeline.get("events") or () if isinstance(row, dict)}
    for row in replayed:
        by_id[str(row.get("interaction_id") or f"sequence:{row.get('sequence')}")] = dict(row)
    events = sorted(by_id.values(), key=lambda row: int(row.get("sequence") or 0))[-TIMELINE_KEPT:]
    last = events[-1] if events else {}
    sequence = int(last.get("sequence") or timeline.get("last_sequence") or 0)
    revision = int(last.get("state_revision") or timeline.get("state_revision") or 0)
    timeline.update(format_version="rpg_interaction_timeline_v1", last_sequence=sequence, state_revision=revision)
    writer.set(_RUNTIME + ("interaction_seq",), max(int(writer.get(_RUNTIME + ("interaction_seq",)) or 0), sequence))
    writer.set(_RUNTIME + ("state_revision",), max(int(writer.get(_RUNTIME + ("state_revision",)) or 0), revision))
    _show_timeline(writer, timeline, events)


def _record_lifecycle(writer: _Writer, change: LifecycleRecorded) -> None:
    lifecycles = dict(writer.get(_RUNTIME + ("interaction_lifecycles",)) or {})
    lifecycles[change.interaction_id] = copy_state(change.lifecycle)
    writer.set(_RUNTIME + ("interaction_lifecycles",), _kept_last(lifecycles, LIFECYCLES_KEPT))
    if change.turn_id:
        by_turn = dict(writer.get(_RUNTIME + ("interaction_id_by_turn",)) or {})
        by_turn[change.turn_id] = change.interaction_id
        writer.set(_RUNTIME + ("interaction_id_by_turn",), _kept_last(by_turn, LIFECYCLES_KEPT))
    timeline = dict(writer.get(_RUNTIME + ("interaction_timeline",)) or {})
    events = []
    for value in raw_events if isinstance(raw_events := timeline.get("events"), list) else ():
        event = dict(value) if isinstance(value, dict) else {}
        if str(event.get("interaction_id") or "") == change.interaction_id:
            event["lifecycle"] = copy_state(change.lifecycle)
            enrichment = change.lifecycle.get("narration_enrichment")
            if isinstance(enrichment, dict) and enrichment:
                event["narration_enrichment"] = dict(enrichment)
        events.append(event)
    _show_timeline(writer, timeline, events)


def _present_interaction(writer: _Writer, change: InteractionPresented) -> None:
    interactions = writer.get(_RUNTIME + ("recent_interactions",))
    if not isinstance(interactions, list) or not interactions:
        raise ChangeRejected("no recent interaction to present")
    rows = [dict(row) if isinstance(row, dict) else row for row in interactions]
    index = next((at for at in range(len(rows) - 1, -1, -1) if isinstance(rows[at], dict) and (
        (change.turn_id and str(rows[at].get("turn_id") or "") == change.turn_id)
        or (change.response_id and str(rows[at].get("narrative_response_id") or "") == change.response_id))),
        len(rows) - 1)
    if not isinstance(rows[index], dict):
        raise ChangeRejected("the recent interaction is no record")
    rows[index] = {**rows[index], **copy_state(change.fields)}
    writer.set(_RUNTIME + ("recent_interactions",), rows)


# -- talk around the hero (docs/rpg/design/ambient-talk.md, section 8) ---------------------------------------------

_TALK = ("simulation_state", "ambient_talk")
_TALK_CHANGES = (ConversationHeard, ConversationJoined, ConversationClosed)
HEARD_KEPT = 300  # the conversations that gave the hero something, kept for the journal's Overheard
RECENT_KEPT = 20  # the closed conversations that gave the hero nothing, kept for it too
SAID_MINUTES = 7 * 24 * 60  # how long a place remembers what was spoken of there
# A conversation's record once it leaves ``open``: what the journal re-reads from (its lists only the writer and
# joining need, while it is open).
RECORD_FIELDS = ("place", "minute", "speakers", "lead_speaker", "kind", "about", "learns", "gist", "pointer", "lead",
                 "hushed")


def _talk_section(writer: _Writer) -> dict[str, Any]:
    held = writer.get(_TALK)
    return dict(held) if isinstance(held, dict) else {}


def talk_record(conversation_id: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """A conversation's record, as ``heard`` and ``recent`` keep it."""
    return {"id": conversation_id, **{key: copy_state(row[key]) for key in RECORD_FIELDS if key in row}}


def _ambient_talk(writer: _Writer, change: StateChange) -> None:
    talk = _talk_section(writer)
    opened = {key: dict(row) for key, row in dict(talk.get("open") or {}).items() if isinstance(row, dict)}
    if isinstance(change, ConversationHeard):
        if change.conversation_id in opened:
            raise ChangeRejected(f"{change.conversation_id} is open already")
        row = {"place": change.place_id, "minute": change.minute, **copy_state(change.plan)}
        opened[change.conversation_id] = row
        said = {place: {key: minute for key, minute in dict(kept).items()
                        if isinstance(minute, int) and minute > change.minute - SAID_MINUTES}
                for place, kept in dict(talk.get("said") or {}).items() if isinstance(kept, dict)}
        if change.topic_key:
            said[change.place_id] = {**said.get(change.place_id, {}), change.topic_key: change.minute}
        talk["said"] = {place: kept for place, kept in said.items() if kept}
        if not change.banter:
            talk["last"] = {**dict(talk.get("last") or {}), change.place_id: change.minute}
            talk["passed"] = {**dict(talk.get("passed") or {}), change.place_id: dict(change.passed)}
        if row.get("gave") is True:
            heard = [dict(item) for item in talk.get("heard") or () if isinstance(item, dict)]
            talk["heard"] = [*heard, talk_record(change.conversation_id, row)][-HEARD_KEPT:]
    else:
        row = opened.pop(change.conversation_id, None)
        if row is None:
            raise ChangeRejected(f"no open conversation {change.conversation_id}")
        if row.get("gave") is not True:
            recent = [dict(item) for item in talk.get("recent") or () if isinstance(item, dict)]
            talk["recent"] = [*recent, talk_record(change.conversation_id, row)][-RECENT_KEPT:]
    talk["open"] = opened
    writer.set(_TALK, talk)


# -- powers (docs/rpg/design/powers.md, section 12) ------------------------------------------------------------------

_POWERS = ("simulation_state", "powers")


def _of_powers(writer: _Writer, change: PowerFound | TrailChanged | PowerLawTold | WardOpened | WorkingDone) -> None:
    """The powers the party found, the trails left with a place's owner, the laws against a source the hero knows, the
    wards that gave way, and the camps warded."""
    held = writer.get(_POWERS)
    powers = dict(held) if isinstance(held, dict) else {}

    def rows(key: str, of: str) -> dict[str, Any]:
        return dict(dict(powers.get(key) or {}).get(of) or {})

    if isinstance(change, PowerFound):
        powers["found"] = {change.ability_id: change.at, **dict(powers.get("found") or {})}
    elif isinstance(change, PowerLawTold):
        powers["told"] = {**dict(powers.get("told") or {}),
                          change.place_id: {change.source: change.at, **rows("told", change.place_id)}}
    elif isinstance(change, WardOpened):
        powers["wards"] = {**dict(powers.get("wards") or {}),
                           change.ward_id: {**rows("wards", change.ward_id), "until": change.until}}
    elif isinstance(change, WorkingDone):
        if change.camp_until is not None and change.place_id:  # one a night, and those of nights gone by are forgotten
            powers["camps"] = {**{place: until for place, until in dict(powers.get("camps") or {}).items() if until > change.at},
                               change.place_id: change.camp_until}
        if change.ward_told:
            powers["wards"] = {**dict(powers.get("wards") or {}),
                               change.ward_told: {**rows("wards", change.ward_told), "told": change.at}}
        if powers == held or not powers:
            return  # what it did is the other changes' to write
    else:
        trails = {**rows("trails", change.user_id), change.owner_id: copy_state(change.entries)}
        powers["trails"] = {**dict(powers.get("trails") or {}),
                            change.user_id: {owner: entries for owner, entries in trails.items() if entries}}
        if change.learned_at is not None:
            powers["known"] = {**dict(powers.get("known") or {}),
                               change.owner_id: {**rows("known", change.owner_id), change.user_id: change.learned_at}}
    writer.set(_POWERS, powers)


# -- travel modes (docs/rpg/design/travel-modes.md, sections 9, 10 and 12) -------------------------------------------

_PASSAGE = ("simulation_state", "passage")
_TRAVEL_CHANGES = (RideAdded, RideMoved, RideFuelUsed, RideFuelAdded, RideNightsNoted, RideMarked, RideHireExtended,
                   TripOpened, TripMoved, TripEventResolved, TripClosed)
_TRIPS_KEPT = 5  # the last trips closed, for the narrator and the play screen


def _passage_section(writer: _Writer) -> dict[str, Any]:
    held = writer.get(_PASSAGE)
    return dict(held) if isinstance(held, dict) else {}


def _ride_update(writer: _Writer, item_id: str, step) -> None:
    items = _items(writer)
    for index, item in enumerate(items):
        if _key(item) == item_id:
            items[index] = step(dict(item))
            _write_items(writer, items)
            return
    raise ChangeRejected(f"the hero has no ride {item_id}")


def _travel(writer: _Writer, change: StateChange) -> None:  # noqa: C901 - one branch per change type
    if isinstance(change, RideAdded):
        items = _items(writer)
        if any(_key(item) == change.item_id for item in items):
            raise ChangeRejected(f"{change.item_id} is already a ride of the hero's")
        items.append({**change.fields, "item_id": change.item_id, "name": change.name, "qty": 1,
                      "category": change.category, "definition_id": change.definition_id,
                      **({"gear": dict(change.gear)} if change.gear else {})})
        _write_items(writer, items)
        passage = _passage_section(writer)
        passage["next_ride_number"] = max(int(passage.get("next_ride_number") or 1), change.number + 1)
        writer.set(_PASSAGE, passage)
    elif isinstance(change, RideMoved):
        def moved(row: dict[str, Any]) -> dict[str, Any]:
            row["place"] = change.place
            if change.place == "with_party":
                row.pop("place_id", None)
            else:
                row["place_id"] = change.place_id
            return row
        _ride_update(writer, change.item_id, moved)
    elif isinstance(change, RideFuelUsed):
        _ride_update(writer, change.item_id, lambda row: {**row, "fuel_units": change.fuel_units,
                                                          "fuel_minutes_used": change.fuel_minutes_used})
    elif isinstance(change, RideFuelAdded):
        _ride_update(writer, change.item_id, lambda row: {**row, "fuel_units": int(row.get("fuel_units") or 0)
                                                          + change.units})
    elif isinstance(change, RideNightsNoted):
        _ride_update(writer, change.item_id, lambda row: {**row, "nights": {
            **dict(row.get("nights") or {}), **change.nights}})
    elif isinstance(change, RideMarked):
        def marked(row: dict[str, Any]) -> dict[str, Any]:
            row.update(copy_state(change.marks))
            if change.cleared:
                row["nights"] = {day: where for day, where in dict(row.get("nights") or {}).items()
                                 if day not in set(change.cleared)}
            return row
        _ride_update(writer, change.item_id, marked)
    elif isinstance(change, RideHireExtended):
        _ride_update(writer, change.item_id, lambda row: {**row, "hired_until": change.hired_until})
    elif isinstance(change, TripOpened):
        passage = _passage_section(writer)
        if dict(passage.get("trip") or {}):
            raise ChangeRejected("a trip is already open")
        passage["trip"] = copy_state(change.trip)
        writer.set(_PASSAGE, passage)
    elif isinstance(change, (TripMoved, TripEventResolved, TripClosed)):
        passage = _passage_section(writer)
        trip = dict(passage.get("trip") or {})
        if str(trip.get("trip_id") or "") != change.trip_id:
            raise ChangeRejected(f"no open trip {change.trip_id}")
        if isinstance(change, TripMoved):
            passage["trip"] = {**trip, **copy_state(change.fields)}
        elif isinstance(change, TripEventResolved):
            passage["trip"] = {**trip, "event": {**dict(trip.get("event") or {}), "resolved_at": change.resolved_at}}
        else:
            closed = [dict(row) for row in passage.get("closed") or () if isinstance(row, dict)]
            passage["closed"] = [*closed, {"trip_id": change.trip_id, "reason": change.reason,
                                           "line_id": str(trip.get("line_id") or "")}][-_TRIPS_KEPT:]
            passage["trip"] = {}
        writer.set(_PASSAGE, passage)


# -- crime and law (docs/rpg/design/crime-and-law.md) ----------------------------------------------------------------

_LAW = ("simulation_state", "law")
_LAW_ONLY = (ActCommitted, ActNoticed, ReportMade, DecisionSetAside, DecisionDelayed, IncidentKnown, OffenceIdentified, FinePaid,
             FineRemitted, FineRaised, OffenceSettled, BribeTaken, CasesCompacted, WatchAlerted, WatchArrived, ArrestOpened,
             AlertClosed, StopMade, VisitChanged, WarnedOff, Released, EscortChanged, PersonDelivered, LockOpened,
             PocketTried, HushAsked, HushSettled, HuntersBribed, StandingLost, StandingRecovered, StrongboxTaken,
             OtherActCommitted, OtherActMoved, OtherDoerMoved)
_LAW_CHANGES = (*_LAW_ONLY, Jailed, ItemsHeld, HeldReturned, ItemsReturned, BountyPosted, BountyPaid, BountyWithdrawn,
                StrongboxRolled)


_BROKERS = ("simulation_state", "brokers")
_BROKER_CHANGES = (BrokerMembershipChanged, RenownChanged, PromotionOffered, PromotionWithdrawn, GradeChanged,
                   BrokerTestRecorded, BoardPosted, BoardLapsed, OpportunityRegistered, OpportunityClaimed,
                   OpportunitiesCompacted, JobTaken, JobTakenByOthers, BrokerReportRequested, JobEnded, JobCompleted,
                   JobWithdrawn, OpportunityEnded, JobLoud, OwedCollected, JobWordsWritten, StoryPrepared, WorkersNamed,
                   BriefPending, BriefLapsed, BriefRefused, WordsRefused, WordsDue, PushApplied, SubjectClosed,
                   BrokerFaded)


def _brokers(writer: _Writer, change: StateChange) -> None:
    """A broker change (guilds-and-fixers.md, 15): the ``brokers`` section's, opened when first written."""
    held = writer.get(_BROKERS)
    try:
        writer.set(_BROKERS, _broker_book.apply(dict(held) if isinstance(held, dict) else {}, change))
    except _broker_book.BrokersRefused as error:
        raise ChangeRejected(str(error)) from error


def _mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def _group_member(writer: _Writer, change: StateChange) -> None:
    """A person joins a group in the world model (a broker's worker or keeper), and the group row when it is new; a
    default broker's keeper is set on its row (guilds-and-fixers.md, 11 and 15)."""
    world = writer.get(_WORLD)
    if not isinstance(world, dict):
        raise ChangeRejected("the campaign has no world model")
    if change.npc_id not in _mapping(world.get("npcs")):
        raise ChangeRejected(f"no person {change.npc_id}")
    groups = _mapping(world.get("groups"))
    group = _mapping(getattr(change, "group", None))
    if change.group_id not in groups and group:
        writer.set(_WORLD + ("groups",), {**groups, change.group_id: group})
    rows = [dict(row) for row in world.get("group_members") or () if isinstance(row, dict)]
    for row in rows:  # one group per person (``consequences.group_members``): out of any other row first
        if row.get("group_id") != change.group_id and change.npc_id in (row.get("members") or ()):
            row["members"] = [npc for npc in row.get("members") or () if npc != change.npc_id]
    row = next((row for row in rows if row.get("group_id") == change.group_id), None)
    if row is None:
        rows.append({"group_id": change.group_id, "members": [change.npc_id]})
    elif change.npc_id not in (row.get("members") or ()):
        row["members"] = [*(row.get("members") or ()), change.npc_id]
    writer.set(_WORLD + ("group_members",), rows)
    if isinstance(change, BrokerKeeperSet):
        brokers = [dict(row) for row in world.get("brokers") or () if isinstance(row, dict)]
        broker = next((row for row in brokers if row.get("id") == change.broker_id), None)
        if broker is None:
            raise ChangeRejected(f"no broker {change.broker_id}")
        broker.update({"keeper_ids": [change.npc_id], "group_id": change.group_id})
        writer.set(_WORLD + ("brokers",), brokers)


def _law_section(writer: _Writer) -> dict[str, Any]:
    held = writer.get(_LAW)
    return dict(held) if isinstance(held, dict) else {}


_WORD_CHANGES = (WordMade, WordTransmitted, WordHushed, WordHeard, LieExposed, BoastTried, WordDropped,
                 ChallengerMet, WordCaravansRead)


def _word_part(writer: _Writer, key: str) -> dict[str, Any]:
    held = writer.get(_WORD + (key,))
    return dict(held) if isinstance(held, dict) else {}


def _word(writer: _Writer, change: StateChange) -> None:  # noqa: C901 - one branch per change type
    """A word change (news-and-reputation.md, section 13): the ``word`` section's, and for a hearing the sheet's
    word heard besides."""
    words = _word_part(writer, "words")
    if isinstance(change, WordMade):
        word_id = str(change.word.get("id") or "")
        if not word_id or word_id in words:
            raise ChangeRejected(f"the word {word_id or '(none)'} is already made")
        writer.set(_WORD + ("words", word_id), {
            "transmissions": [], **_facts_book.carried(change.word, writer.get(_FACTS))})
        if change.held:
            writer.set(_WORD + ("held", word_id), dict(change.held))
        if change.due:
            writer.set(_WORD + ("due", word_id), [dict(row) for row in change.due])
    elif isinstance(change, WordTransmitted):
        word = words.get(change.word_id)
        if not isinstance(word, dict):
            raise ChangeRejected(f"no word {change.word_id}")
        sent = [*[dict(row) for row in word.get("transmissions") or () if isinstance(row, dict)], dict(change.transmission)]
        writer.set(_WORD + ("words", change.word_id, "transmissions"), sent)
        if change.released == "held":
            writer.set(_WORD + ("held",), {key: row for key, row in _word_part(writer, "held").items()
                                           if key != change.word_id})
        elif change.released == "due":
            origin, day = change.transmission.get("origin"), change.transmission.get("day")
            due = _word_part(writer, "due")
            left = [row for row in due.get(change.word_id) or () if isinstance(row, dict)
                    and (row.get("settlement") != origin or row.get("day") != day)]
            writer.set(_WORD + ("due",), {key: (left if key == change.word_id else rows) for key, rows in due.items()
                                          if key != change.word_id or left})
    elif isinstance(change, WordHushed):
        held = _word_part(writer, "held")
        if change.word_id not in held:
            raise ChangeRejected(f"the word {change.word_id} is not held")
        writer.set(_WORD + ("held",), {key: row for key, row in held.items() if key != change.word_id})
    elif isinstance(change, WordHeard):
        if change.word_id not in words:
            raise ChangeRejected(f"no word {change.word_id}")
        writer.set(_WORD + ("heard", change.word_id), {"band": change.band, "named": change.named, "day": change.day,
                                                       "settlement": change.settlement, "how": change.how})
        if change.line and isinstance(writer.get(("state",)), dict):
            shown = [str(line) for line in writer.get(("state", "word_heard")) or () if str(line) != change.line]
            writer.set(("state", "word_heard"), [*shown, change.line][-WORD_SHOWN:])
    elif isinstance(change, LieExposed):
        exposed = _word_part(writer, "exposed")
        held = dict(exposed.get(change.lie_id) or {})
        if change.settlement in held and int(held[change.settlement]) <= change.day:
            raise ChangeRejected(f"{change.lie_id} is exposed at {change.settlement} already")
        writer.set(_WORD + ("exposed", change.lie_id), {**held, change.settlement: change.day})
    elif isinstance(change, BoastTried):
        tried = [str(place) for place in _word_part(writer, "tried").get(change.word_id) or ()]
        if change.settlement in tried:
            raise ChangeRejected(f"a boast of {change.word_id} was tried at {change.settlement} already")
        writer.set(_WORD + ("tried", change.word_id), [*tried, change.settlement])
    elif isinstance(change, ChallengerMet):
        met = [day for day in writer.get(_WORD + ("challenged",)) or () if isinstance(day, int)]
        writer.set(_WORD + ("challenged",), [*met, change.day][-4:])
    elif isinstance(change, WordCaravansRead):
        cargo = {key: row for key, row in _word_part(writer, "cargo").items() if key not in set(change.cleared)}
        cargo.update({key: dict(row) for key, row in change.taken.items()})
        writer.set(_WORD + ("brought_through",), change.through)
        writer.set(_WORD + ("cargo",), {key: cargo[key] for key in sorted(cargo)})
    elif isinstance(change, WordDropped):
        gone = set(change.word_ids)
        for key in ("words", "heard", "held", "due", "tried"):
            part = _word_part(writer, key)
            if gone & set(part):
                writer.set(_WORD + (key,), {word_id: row for word_id, row in part.items() if word_id not in gone})


def _law_set(writer: _Writer, step) -> None:
    try:
        writer.set(_LAW, step(_law_section(writer)))
    except _law_book.LawRefused as error:
        raise ChangeRejected(str(error)) from error


def _law(writer: _Writer, change: StateChange) -> None:  # noqa: C901 - one branch per change type
    """A crime and law change: the ``law`` section's, and for some the pack, the floor or the book besides."""
    if isinstance(change, _LAW_ONLY):
        _law_set(writer, lambda section: _law_book.apply(section, change))
        return
    if isinstance(change, Jailed):
        if _law_section(writer).get(_law_book.JAIL):
            raise ChangeRejected("the hero is already in the cells")
        _law_set(writer, lambda section: {**section, _law_book.JAIL: change.model_dump(
            exclude={"type", *(name for name in ("awaiting", "heard") if not getattr(change, name))})})
    elif isinstance(change, ItemsHeld):  # into the evidence chest: whole stacks, unequipped
        items = _items(writer)
        held = [dict(row) for row in _law_section(writer).get(_law_book.HELD) or () if isinstance(row, dict)]
        for item_id in change.item_ids:
            stack = next((item for item in items if _key(item) == item_id), None)
            if stack is None:
                raise ChangeRejected(f"the pack holds no {item_id}")
            taken = _take(items, item_id, _quantity(stack))
            held.append({**taken, _law_book.HELD_BY: change.law_id} if change.law_id else taken)
        _write_items(writer, items)
        _unequip_gone(writer)
        _law_set(writer, lambda section: {**section, _law_book.HELD: held})
    elif isinstance(change, HeldReturned):  # that law's stacks back to the pack; another law's stay in the chest
        items = _items(writer)
        kept = []
        for stack in _law_section(writer).get(_law_book.HELD) or ():
            if not isinstance(stack, dict):
                continue
            if change.law_id and str(stack.get(_law_book.HELD_BY) or "") not in {"", change.law_id}:
                kept.append(dict(stack))
            else:
                _put(items, _unheld(stack))
        _write_items(writer, items)
        _law_set(writer, lambda section: {**section, _law_book.HELD: kept})
    elif isinstance(change, ItemsReturned):
        _items_returned(writer, change)
    elif isinstance(change, BountyPosted):
        _law_set(writer, lambda section: _law_book.bounty_posted(section, change))
        account = _book.BOUNTY_PREFIX + change.bounty_id.removeprefix(_book.BOUNTY_PREFIX)
        _book_moved(writer, lambda book: _book.transfer(_book.opened(book, _book.BOUNTY_RESERVES, account),
                                                        change.from_account or "mint:bounty", account, change.amount))
    elif isinstance(change, (BountyPaid, BountyWithdrawn)):
        record = dict((_law_section(writer).get(_law_book.BOUNTIES) or {}).get(change.law_id) or {})
        _law_set(writer, lambda section: _law_book.bounty_closed(
            section, change.law_id, change.bounty_id, "paid" if isinstance(change, BountyPaid) else "withdrawn"))
        account = _book.BOUNTY_PREFIX + change.bounty_id.removeprefix(_book.BOUNTY_PREFIX)
        source = str(record.get("from") or "")
        payee = ("sink:bounty_hunters" if isinstance(change, BountyPaid)
                 else "sink:bounty_withdrawn" if not source or source.startswith(_book.MINT) else source)

        def closed(book: dict[str, Any]) -> dict[str, Any]:
            book = _book.transfer(book, account, payee, _book.cash_of(book, account)) if _book.part_of(book, account) else book
            return _book.closed(book, account)

        _book_moved(writer, closed)
    elif isinstance(change, StrongboxRolled):
        _law_set(writer, lambda section: _law_book.apply(section, change))
        account = _book.STRONGBOX_PREFIX + change.place_id
        if change.coins and change.owner_account:
            _book_moved(writer, lambda book: _book.transfer(_book.opened(book, _book.STRONGBOXES, account),
                                                            change.owner_account, account, change.coins))


_STACK_KEYS = frozenset({"item_id", "id", "name", "qty", "quantity", "category", "definition_id", "gear"})
_MARKS = frozenset({"stolen_from", "stolen_owner", "act_id", "owner"})


def _as_added(stack: dict[str, Any]) -> dict[str, Any]:
    """A pack's stack as a strongbox keeps its things (an ``ItemAdded``'s fields), its marks and stolen id gone."""
    return {"item_id": str(stack.get("item_id") or stack.get("id") or "").split("!", 1)[0],
            "name": str(stack.get("name") or stack.get("item_id") or "thing"), "quantity": max(1, _quantity(stack)),
            **({"category": stack["category"]} if stack.get("category") else {}),
            **({"definition_id": stack["definition_id"]} if stack.get("definition_id") else {}),
            **({"gear": dict(stack["gear"])} if isinstance(stack.get("gear"), dict) and stack["gear"] else {}),
            "fields": {key: value for key, value in stack.items() if key not in _STACK_KEYS | _MARKS}}


def _unheld(stack: dict[str, Any]) -> dict[str, Any]:
    """A stack out of the evidence chest, without the mark of the law that held it."""
    return {key: value for key, value in stack.items() if key != _law_book.HELD_BY}


def _items_returned(writer: _Writer, change: ItemsReturned) -> None:
    """Stolen things given back (crime-and-law.md, section 4): out of the pack (or the evidence chest), each to its
    source. An offer's stock goes back by the ``StockTaken`` beside this change; a pocket's coin by a purse change."""
    if change.from_held:
        held = [dict(row) for row in _law_section(writer).get(_law_book.HELD) or () if isinstance(row, dict)]
        taken = [_unheld(_take(held, item_id, change.quantity)) for item_id in change.item_ids]
        _law_set(writer, lambda section: {**section, _law_book.HELD: held})
    else:
        items = _items(writer)
        taken = [_take(items, item_id, change.quantity) for item_id in change.item_ids]
        _write_items(writer, items)
        _unequip_gone(writer)
    if change.act_id:  # the act keeps how many of each thing are back (what makes it whole, section 4)
        def counted(section: dict[str, Any]) -> dict[str, Any]:
            acts = dict(section.get(_law_book.ACTS) or {})
            act = dict(acts.get(change.act_id) or {})
            if not act:
                return section
            back = {str(key): int(value or 0) for key, value in dict(act.get("returned") or {}).items()}
            for item_id, stack in zip(change.item_ids, taken):
                back[item_id] = back.get(item_id, 0) + _quantity(stack)
            acts[change.act_id] = {**act, "returned": dict(sorted(back.items()))}
            return {**section, _law_book.ACTS: acts}

        _law_set(writer, counted)
    if change.to == "stall" and change.target and change.market and change.definition_id:
        count = sum(_quantity(stack) for stack in taken)
        _book_moved(writer, lambda book: _book.move_goods(book, change.target, change.market, change.definition_id,
                                                          count))
    elif change.to == "floor" and change.place_id:
        ground = _ground(writer, change.place_id)
        for stack in taken:
            original = str(stack.get("item_id") or "").split("!", 1)[0]
            clean = {key: value for key, value in stack.items()
                     if key not in {"stolen_from", "stolen_owner", "act_id", "owner"}}
            _put(ground, {**clean, "item_id": original, **({"id": original} if "id" in clean else {})})
        writer.set(("simulation_state", "world_items", "by_location", change.place_id), ground)
    elif change.to == "strongbox" and change.target:
        def put_back(section: dict[str, Any]) -> dict[str, Any]:
            hauls = dict(section.get(_law_book.HAULS) or {})
            haul = dict(hauls.get(change.target) or {})
            act = dict(dict(section.get(_law_book.ACTS) or {}).get(change.act_id) or {})
            rows: dict[str, tuple[int, int]] = {}  # an item id's count and worth, over every row the act keeps of it
            for row in act.get("taken") or ():
                if isinstance(row, dict):
                    count, worth = rows.get(str(row.get("item_id") or ""), (0, 0))
                    rows[str(row.get("item_id") or "")] = (count + max(1, int(row.get("quantity") or 1)),
                                                           worth + int(row.get("value") or 0))

            def kept(stack: dict[str, Any]) -> dict[str, Any]:  # its worth kept, and kept past the week's roll
                count, worth = rows.get(str(stack.get("item_id") or stack.get("id") or ""), (1, 0))
                return {**_as_added(stack), "value": worth * min(_quantity(stack), count) // max(1, count),
                        "returned": True}

            haul["items"] = [*(dict(row) for row in haul.get("items") or ()), *map(kept, taken)]
            hauls[change.target] = haul
            return {**section, _law_book.HAULS: dict(sorted(hauls.items()))}

        _law_set(writer, put_back)


def reduce(document: dict[str, Any], changes: list[StateChange], *,
           owned: bool = False) -> tuple[dict[str, Any], JsonPatch]:
    """The document with ``changes`` applied, and the patch of the writes. It is a copy, ``document`` unchanged;
    a caller that owns ``document`` (a copy made for the turn, the commit's own) passes ``owned`` and it is changed
    in place, saving the copy (RQ-6.4)."""
    writer = _Writer(document if owned else copy_state(document))  # a deep copy, about 2.5x faster than deepcopy
    for change in changes:
        _apply(writer, change)
        if isinstance(change, (ItemRemoved, ItemDropped)):
            _unequip_gone(writer)
    return writer.document, writer.patch()


# -- story threads (docs/rpg/design/main-story.md) ----------------------------------------------------------------

_ARC = ("simulation_state", "arc")
ARC_CANDIDATES_KEPT, ARC_RECORD_KEPT = 3, 200  # the newest growths waiting for a slot (section 7); a thread's record
ARC_GROUND_MOST = 10
_ARC_CHANGES = (ArcStarted, ArcFormed, ArcActLinked, ArcRevealed, ArcRetitled, ArcProgressed, ArcGroundChanged,
                ArcRecorded, ArcJobWanted, ArcWoven, ArcCrossed, ArcMerged, ArcCandidateKept, ArcCandidateDropped,
                ArcStalled, ArcResumed, ArcDormant, ArcWoke, ArcFaded, ArcEnded, ArcSequelOffered, ArcSequelAnswered)
_ARC_UNRESOLVED = ARC_UNRESOLVED


def _arc_threads(writer: _Writer) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    held = dict(writer.get(_ARC) or {})
    return held, [dict(row) for row in held.get("threads") or () if isinstance(row, dict)]


def _arc_thread(rows: list[dict[str, Any]], thread_id: str) -> dict[str, Any]:
    row = next((row for row in rows if row.get("id") == thread_id), None)
    if row is None:
        raise ChangeRejected(f"no story thread {thread_id}")
    return row


def _arc_note(row: dict[str, Any], entry: dict[str, Any]) -> None:
    row["record"] = [*(dict(item) for item in row.get("record") or () if isinstance(item, dict)), entry][-ARC_RECORD_KEPT:]


def _arc_done(row: dict[str, Any], *jobs: str) -> None:
    """The jobs a thread no longer waits for."""
    wanted = {str(key): value for key, value in dict(row.get("wanted") or {}).items() if key not in jobs}
    if wanted:
        row["wanted"] = wanted
    else:
        row.pop("wanted", None)


def _arc(writer: _Writer, change: StateChange) -> None:  # noqa: C901 - one branch per change type
    """A story thread's change: the ``arc`` section is these changes' alone (main-story.md, State section)."""
    held, rows = _arc_threads(writer)
    if isinstance(change, (ArcCandidateKept, ArcCandidateDropped)):
        candidates = [dict(row) for row in held.get("candidates") or () if isinstance(row, dict)]
        if isinstance(change, ArcCandidateKept):
            quest_id = str(change.candidate.get("quest_id") or "")
            candidates = [*(row for row in candidates if row.get("quest_id") != quest_id), dict(change.candidate)]
        else:
            quest_id = change.quest_id
            candidates = [row for row in candidates if row.get("quest_id") != quest_id]
        # A growth answered (kept, or dropped) no longer waits.
        growing = {str(key): dict(value) for key, value in dict(held.get("growing") or {}).items()
                   if isinstance(value, dict) and value.get("quest_id") != quest_id}
        writer.set(_ARC, {**held, "threads": rows, "candidates": candidates[-ARC_CANDIDATES_KEPT:],
                          **({"growing": growing} if "growing" in held else {})})
        return
    if isinstance(change, ArcJobWanted) and change.job == "grow":  # a growth: the thread it would be does not exist yet
        growing = {str(key): dict(value) for key, value in dict(held.get("growing") or {}).items()}
        growing[change.thread_id] = {"job": "grow", "revision": change.revision, "since_minute": change.minute,
                                     "quest_id": change.quest_id}
        writer.set(_ARC, {**held, "threads": rows, "growing": growing})
        return
    if isinstance(change, ArcStarted):
        if any(row.get("id") == change.thread_id for row in rows):
            raise ChangeRejected(f"story thread {change.thread_id} is already begun")
        main = change.thread.get("main") is True
        if main and any(row.get("main") is True and row.get("status") in _ARC_UNRESOLVED for row in rows):
            raise ChangeRejected("a campaign has one main story at a time")
        if not main and sum(1 for row in rows if row.get("main") is not True
                            and row.get("status") in _ARC_UNRESOLVED) >= ARC_SIDE_THREADS:
            raise ChangeRejected(f"at most {ARC_SIDE_THREADS} story threads beside the main one (Q-111)")
        status = "forming" if change.thread.get("status") == "forming" else "running"
        rows.append({**dict(change.thread), "id": change.thread_id, "source": change.source, "main": main,
                     "status": status, "ground": 0, "moves_fired": [], "revealed": [], "record": [], "acts": [],
                     "notes": [str(note) for note in change.thread.get("notes") or ()][:3]})
        growing = {str(key): value for key, value in dict(held.get("growing") or {}).items() if key != change.thread_id}
        writer.set(_ARC, {**held, "threads": rows, "candidates": list(held.get("candidates") or []),
                          **({"growing": growing} if "growing" in held else {})})
        return
    if isinstance(change, ArcCrossed):
        for thread_id in change.thread_ids:
            _arc_note(_arc_thread(rows, thread_id), {"kind": "crossing", "threads": list(change.thread_ids),
                                                     "through": change.through, "quest_id": change.quest_id,
                                                     "changes": list(change.changes)})
        writer.set(_ARC, {**held, "threads": rows})
        return
    if isinstance(change, ArcMerged):
        merged, into = _arc_thread(rows, change.from_thread), _arc_thread(rows, change.into)
        merged.update(status="merged", merged_into=change.into)
        for key in ("wanted", "act", "failed_days", "stalled_since", "refused"):  # as an ended thread drops them
            merged.pop(key, None)
        _arc_note(into, {"kind": "merge", "from": change.from_thread, "quest_id": change.quest_id})
        writer.set(_ARC, {**held, "threads": rows})
        return
    row = _arc_thread(rows, change.thread_id)  # type: ignore[attr-defined]
    if isinstance(change, ArcFormed):
        if row.get("status") != "forming":
            raise ChangeRejected(f"story thread {change.thread_id} is not forming")
        row.update(status="running", throughline=dict(change.throughline),
                   notes=[str(note) for note in change.notes][:3])
    elif isinstance(change, ArcActLinked):
        if change.scope not in ARC_SCOPES:
            raise ChangeRejected(f"no scope {change.scope}")
        established = str(row.get("scope") or "")
        rank = ARC_SCOPES.index(established) if established in ARC_SCOPES else -1
        row["scope"] = change.scope if ARC_SCOPES.index(change.scope) > rank else established
        acts = [dict(item) for item in row.get("acts") or () if isinstance(item, dict)]
        acts = [item for item in acts if not (change.replaces and int(item.get("act") or 0) == change.act)]
        row["acts"] = [*acts, {"quest_id": change.quest_id, "act": change.act, "scope": change.scope,
                               "title": change.title, "cast": list(change.cast), "places": list(change.places),
                               **({"finale": True} if change.finale else {})}]
        row["act"] = {"quest_id": change.quest_id, "number": change.act, "last_progress_minute": None}
        row["notes"] = [str(note) for note in change.notes][:3]
        row.pop("refused", None)
        _arc_done(row, "act", "start", "sequel")
    elif isinstance(change, ArcRevealed):
        row["revealed"] = list(dict.fromkeys([*(str(part) for part in row.get("revealed") or ()), change.part]))
        if change.part == "link":
            row["link"] = change.link
            if change.title and not row.get("title"):
                row["title"] = change.title
    elif isinstance(change, ArcRetitled):
        if row.get("title") and row.get("title") != change.title:
            row["title_history"] = [*(str(title) for title in row.get("title_history") or ()), str(row["title"])]
        row["title"] = change.title
    elif isinstance(change, ArcProgressed):
        act = dict(row.get("act") or {})
        if act:
            row["act"] = {**act, "last_progress_minute": change.minute}
        row.pop("clock_minute", None)
    elif isinstance(change, ArcGroundChanged):
        row["ground"] = max(0, min(ARC_GROUND_MOST, int(row.get("ground") or 0) + change.delta))
        row["moves_fired"] = sorted({*(int(mark) for mark in row.get("moves_fired") or ()), *change.fired})
        if change.clock:
            row["clock_minute"] = change.minute
        if change.at_cap_since is None:
            row.pop("at_cap_since", None)
        else:
            row["at_cap_since"] = change.at_cap_since
    elif isinstance(change, ArcRecorded):
        entry = dict(change.entry)
        _arc_note(row, entry)
        act = dict(row.get("act") or {})
        if entry.get("kind") in {"act", "interruption"} and act.get("quest_id") == entry.get("quest_id"):
            row.pop("act", None)  # the act is over: the thread points at no ended act
        if entry.get("kind") == "move":
            _arc_done(row, "move")
    elif isinstance(change, ArcJobWanted):
        wanted = {str(key): dict(value) for key, value in dict(row.get("wanted") or {}).items() if isinstance(value, dict)}
        wanted[change.job] = {"act": change.act, "revision": change.revision, "since_minute": change.minute,
                              **({"quest_id": change.quest_id} if change.quest_id else {})}
        row["wanted"] = wanted
    elif isinstance(change, ArcWoven):
        row["woven"] = list(dict.fromkeys([*(str(item) for item in row.get("woven") or ()), change.quest_id]))
    elif isinstance(change, ArcStalled):
        row.update(status="stalled", failed_days=change.failed_days)
        row.setdefault("stalled_since", change.minute)
        if change.refused:  # why the last try was refused, until an act is written
            row["refused"] = change.refused
        else:
            row.pop("refused", None)
    elif isinstance(change, ArcResumed):
        if row.get("status") == "stalled":
            row["status"] = "running" if row.get("throughline") else "forming"
        row.pop("let_go_offered", None)
        row.pop("failed_days", None)
        row.pop("stalled_since", None)
        row.pop("refused", None)
    elif isinstance(change, ArcDormant):
        row.update(status="dormant", dormant_until=dict(change.until), dormant_since=change.minute)
        row.pop("at_cap_since", None)  # dormancy stops the neglect count (section 7)
    elif isinstance(change, ArcWoke):
        if row.get("status") != "dormant":
            raise ChangeRejected(f"story thread {change.thread_id} is not asleep")
        row["status"] = "running"
        row.pop("dormant_until", None)
        row.pop("dormant_since", None)
    elif isinstance(change, (ArcFaded, ArcEnded)):
        if row.get("status") not in _ARC_UNRESOLVED:
            raise ChangeRejected(f"story thread {change.thread_id} has ended already")
        if isinstance(change, ArcFaded):
            row.update(status="faded", faded=change.reason)
        else:
            row.update(status=change.outcome, ending=change.ending)
        for key in ("act", "failed_days", "stalled_since", "refused", "dormant_until", "dormant_since"):
            row.pop(key, None)
        # A move still pending ends with its story; the loss (asked after its ``ArcEnded``) and a sequel may still come.
        _arc_done(row, "act", "start", "grow", "move")
    elif isinstance(change, ArcSequelOffered):
        if row.get("main") is not True or row.get("status") not in {"resolved", "lost"}:
            raise ChangeRejected("a sequel follows an ended main story")
        row["sequel"] = {"offered": change.offer, "throughline": dict(change.sequel), "answered": None}
        _arc_done(row, "sequel")
    elif isinstance(change, ArcSequelAnswered):
        sequel = dict(row.get("sequel") or {})
        if not sequel.get("offered") or sequel.get("answered"):
            raise ChangeRejected("no sequel waits for an answer")
        row["sequel"] = {**sequel, "answered": change.answer}
    writer.set(_ARC, {**held, "threads": rows})
