"""The closed vocabulary of campaign state changes (RQ-1.2, roadmap §4.1).

A resolver decides what happens and says it as ``StateChange`` values; the reducer (``reducer.py``) is the only
code that applies them. Every change is a frozen model with a ``type`` tag, so a turn's changes serialize,
replay, and appear in ``TurnOutcome.applied_changes`` as they are. The changes are written by subject in the
``changes_*.py`` files beside this one, and every reader takes them from here. The vocabulary is closed: a mechanic
that needs a new kind of change adds it to its subject's file and to ``StateChange``, with its reduction, and nowhere
else.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any, get_args

from pydantic import Field, TypeAdapter

from .changes_belief import (
    AnathemaDeclared, AnathemaLifted, BeliefPruned, CreedFounded, CreedLeft, CreedTaken, Forgiven, FuneralAttended,
    FuneralRemembered, PenanceDone, PenanceLapsed, PenanceSet, PilgrimageBegun, PilgrimageEnded, RiteObserved,
    SanctuaryLeft, SanctuaryTaken, SchismRecorded, TabooBroken,
)
from .changes_brokers import (
    BoardLapsed, BoardPosted, BriefLapsed, BriefPending, BriefRefused, BrokerFaded, BrokerKeeperSet,
    BrokerMembershipChanged, BrokerReportRequested, BrokerTestRecorded, GradeChanged, GroupMemberAdded, JobCompleted,
    JobEnded, JobLoud, JobTaken, JobTakenByOthers, JobWithdrawn, JobWordsWritten, OpportunitiesCompacted,
    OpportunityClaimed, OpportunityEnded, OpportunityRegistered, OwedCollected, PromotionOffered, PromotionWithdrawn,
    PushApplied, RenownChanged, RideAdded, RideFuelAdded, RideFuelUsed, RideHireExtended, RideMarked, RideMoved,
    RideNightsNoted, StoryPrepared, SubjectClosed, TripClosed, TripEventResolved, TripMoved, TripOpened, WordsDue,
    WordsRefused, WorkersNamed,
)
from .changes_family import (
    Apprenticed, CareChanged, CarerPaid, CarerRemoved, CarerSet, ChildBorn, ChildExpected, ChildNamed, ClosenessChanged,
    ConflictResolved, ConflictTold, ConversationClosed, ConversationHeard, ConversationJoined, EstateSettled,
    ExpectingHomeChosen, FamilyScene, FeudEnded, FeudMet, FeudSworn, HelpGiven, HeroKinMade, HomeLost, HomeSet, HouseholdOwed,
    KinLearned, KinNewsNamed, KinNewsSent, KinTied, KinUntied, LivesExpected, LivesNamed, LivesSeason, MarriageAsked, MarriageEnded,
    MatchDeclined, MatchMade, MilestoneReached, NewsHeard, PersonBorn, PersonDied, RebandedTold, RelationCaused,
    StallKept, StrainCounted, Wed, WordPassed,
)
from .changes_health import (
    HealthDayKept, HealthNoted, OutbreakBegan, OutbreakEnded, OutbreakExposed, OutbreakPeopled, OutbreakSpread,
    PersonCourseChanged, PersonFellSick, PersonRecovered, TreatmentGiven,
)
from .changes_hero import (
    AbilityEnded, AbilityHeld, AbilityUsed, AttributesWorn, AugmentInstalled, AugmentRemoved, BodyClocked,
    CampaignEnded, CheckResolved, ConditionsChanged, DefeatRecorded, DeviceUsed, EffectEnded, EffectGained,
    EndedBy as EndedBy, ExperienceGained, Foraged, HeroNameHeard, HotbarChanged, HpChanged, ItemAdded, ItemDropped,
    ItemEquipped, ItemPickedUp, ItemRemoved, ItemUnequipped, LevelReached, MaximumsChanged, MealsEaten,
    MealsNoted, NeedsChanged, NeedsSet,
    PerkUsed, PointsRefunded, PointsSpent, PowerFound, PowerLawTold, PurseChanged, ResourcesChanged, RestTaken,
    ServiceUsed, SkillProgressed, SuppliesNoted, TrailChanged, WardOpened, WaterskinChanged, WorkingDone,
)
from .changes_intrigue import (
    CaptiveFreed, CaptiveLed, CaptiveTaken, CaptiveTold, CaptorsGone, GuiseDropped, GuiseLooked, GuiseMade, GuiseTied,
    GuiseWorn, HearingClosed, HearingMoved, HearingSet, HelpAsked, HelpBrought, HelpSpent, HeroFound, HeroHid,
    LieFound, Overheard, TakenFor,
)
from .changes_law import (
    ActCommitted, ActNoticed, AlertClosed, ArrestOpened, BountyPaid, BountyPosted, BountyWithdrawn, BribeTaken,
    CasesCompacted, DecisionDelayed, DecisionSetAside, EscortChanged, FinePaid, FineRaised, FineRemitted, HeldReturned,
    HuntersBribed, HushAsked, HushSettled, IncidentKnown, ItemsHeld, ItemsReturned, Jailed, LockOpened, OffenceIdentified, OffenceSettled,
    OtherActCommitted, OtherActMoved, OtherDoerMoved, PersonDelivered, PocketTried, Released, ReportMade, StandingLost,
    StandingRecovered, StopMade, StrongboxRolled, StrongboxTaken, VisitChanged, WarnedOff, WatchAlerted, WatchArrived,
)
from .changes_crafts import (
    HandsUsed, OrderMarked, PatternLearned, PieceMade, PieceTakenApart, StandWorked, TradeChanged, TradeLeft,
    TradesTold,
)
from .changes_finds import PieceFound, StoryKnown, StoryTold, TextRead, ThingRecognized
from .changes_leisure import ContestBout as ContestBout, ContestEntered, ContestResolved, GamePlayed, StakeReturned
from .changes_lives import (
    AspirationLearned, AspirationMoved, ChangesSeen, CharacterChanged, CharacterKept, CharacterNoted,
    CharacterTheft as CharacterTheft, CompanionSaw, CompanionTally as CompanionTally, ConductDeed as ConductDeed,
    ConductMoved, DoubtActed, DoubtAnswered, DoubtRaised, GoodsHeld, HeroPartChanged, HomeMoved, LessonsAgreed,
    LessonsCounted, LessonsEnded, LifeStoriesKept, LifeStoryTold, MeetingsPlanned, MemberChanged, PeaceMoved, PlanChanged,
    PrivateHeard, RoadWatched, SettlementLeft, SettlementWoke, StepPlanned, StepTaken, TieMoved, TradeLevelMoved,
    TroubleBegan, TroubleEased, TroubleSettled, UndertakingBegan, UndertakingEnded, UndertakingLearned,
    UndertakingSettled, VentureClosed, VentureOpened, WindowOpened, WorkChanged,
)
from .changes_days import DayPassed, DaysStopped
from .changes_animals import AnimalChanged, AnimalJoined, AnimalLeft, BeastHandled
from .changes_unfinished import ActsDropped, ActsLeft, QuestionAsked, QuestionClosed
from .changes_nature import (
    GroundBurnt,
    NatureEventBegan,
    NatureEventChanged,
    NatureEventForgotten,
    NatureEventKnown,
    NatureSignTold,
)
from .changes_party import (
    AffectionChanged, CompanionDied, CompanionEquipped, CompanionFlagged, CompanionGearReturned, CompanionHpChanged,
    CompanionJoined, CompanionKindChanged, CompanionLeft, CompanionLevelled, CompanionOrdered, CompanionPaid,
    CompanionPicked, CompanionReturned, CompanionWageMissed, MemberNeedsChanged, MemberPowerUsed, PairRegardChanged,
    PartyReacted, PersonFinished, RegardChanged, RomanceEnded, RomanceScene, RomanceStageChanged, UltimatumAnswered,
    UltimatumOpened, YieldedSettled,
)
from .changes_places import (
    BuildingClosed, BuildingGiven, BuildingOpened, BuildingRevised, PlaceCleared, PlaceConditionChanged,
    PlaceConditionKnown, PlaceRaised,
)
from .changes_play import (
    AreaDetailed, BeatAdvanced, BoastTried, ChallengerMet, CombatAdvanced, CombatantHpChanged, CombatEnded,
    CombatStarted, DayBegan, DeedCounted, DialogueExchanged, DirectionAnswered, DirectionGiven, DirectionTracked,
    DirectionWithdrawn, EncounterSpotted, EntryMet, FactClaimed, FactLearned, FactSet, GuardSet, InteractionPresented,
    InteractionRecorded, InteractionsReplayed, InventionAdded, ItemImproved, JournalWritten,
    KNOWING_RANK as KNOWING_RANK, KnowledgeShared, LaterFactSet, LaterFactSettled, LieExposed, LifecycleRecorded,
    LocalMapEntered, LocationChanged, MapStateProjected, MemoryNoted, PersonRead,
    PersonWhereabouts as PersonWhereabouts, PhaseEntered, PlaceRead, PreferenceNoted, PresenceChanged,
    QUEST_ENDED as QUEST_ENDED, QUEST_STATUSES as QUEST_STATUSES, QUEST_TAKEN as QUEST_TAKEN, QuestArchived,
    QuestOffered, QuestPlaceReached, QuestProgressed, QuestStatusChanged, QuestStepCompleted, QuestTimeHeld, RevisionRestored,
    RoomCleared, RumourHeard, RumourSpread, SettingsChanged, SiteFound, SmallTalkMark as SmallTalkMark,
    standing_band as standing_band, STANDING_BANDS as STANDING_BANDS, StandingChanged, TimeAdvanced, TurnCounted,
    TurnPlayed, WhereaboutsChanged, WordCaravansRead, WordDropped, WordHeard, WordHushed, WordMade, WordTransmitted,
)
from .changes_quests import (
    SourceAct as SourceAct, Pays as Pays, PushAct as PushAct, ClueFound, ClueLost, EndingShut, KnowledgeForgotten,
    LayerAdded, LayerSettled, LayerWriting, LooseEndCold, LooseEndTaken, MarkSeen, OfferMoved, PushedBack,
    QuestBottomReached, QuestPaid, QuestionAnswered, QuestionHeard, QuestionLetLie, QuestionLost, QuestionOpened,
    SightSeen, SpotAdded, SpotSearched,
)
from .changes_story import (
    ARC_SCOPES as ARC_SCOPES, ARC_SIDE_THREADS as ARC_SIDE_THREADS, ARC_UNRESOLVED as ARC_UNRESOLVED, ArcActLinked,
    ArcCandidateDropped, ArcCandidateKept, ArcCrossed, ArcDormant, ArcEnded, ArcFaded, ArcFormed, ArcGroundChanged,
    ArcJobWanted, ArcMerged, ArcProgressed, ArcRecorded, ArcResumed, ArcRetitled, ArcRevealed, ArcSequelAnswered,
    ArcSequelOffered, ArcStalled, ArcStarted, ArcWoke, ArcWoven, AskClosed, AskGranted, AskMade, AskMet,
    ConversationEnded, EcologyAdvanced, EncounterAdvanced, EncounterEnded, EncounterOpened, FactEffectsAdded, GoalAdded,
    KnowledgeAdded, LeadNoted, LeadUsed, MannerLanded, MANNERS as MANNERS, PersonDeepened, PersonProfiled,
    PopulationFolded, ProfileExtended, QuestAdded, QuestChapterAdded, SecretAdded, SecretRevealed, ThreatAnswered,
    WaysideCardAdded,
)
from .changes_world import (
    AllegianceMoved, AuthorityChanged, BoardMoved, CaravanRobbed, CaravanSpared, ChallengeResolved, ContractSettled,
    ContractTaken, DiplomacyMoved, DuesClosed, DuesOpened, EconomicEventStarted, EconomyAdvanced, HeroPoliticsMoved,
    HolderOpened, HoldingChanged, LawRecorded, LegitimacyMoved, LicenceBought, LoanChanged, MarketGoodsMoved,
    OfficeFilled, OthersPetitioned, PolicyDecided, PolicyVetoed, PoliticalActDone, PolityDissolved, PolityFounded,
    PressuresMoved, RUNTIME_CREEDS_MOST as RUNTIME_CREEDS_MOST, RUNTIME_POLITIES_MOST as RUNTIME_POLITIES_MOST,
    ServiceReserved, SittingAnnounced, StockTaken, TradeRemembered, TreasuryRequested, WarMoved, WorkDone,
    WORLD_TICK_SECTIONS as WORLD_TICK_SECTIONS, WorldTicked,
)

if TYPE_CHECKING:
    # The type checker reads a change as its base class. It tests every isinstance and attribute against each member of
    # a union, and with these 500 it took longer than CI allows; narrowing from the base finds the same mistakes.
    from .change_base import _Change as StateChange
else:
    StateChange = Annotated[
        PurseChanged | ItemAdded | ItemRemoved | ItemDropped | ItemPickedUp | ItemEquipped | ItemUnequipped
        | HpChanged | ExperienceGained | SkillProgressed | LocationChanged | PresenceChanged | TimeAdvanced
        | TurnCounted | TurnPlayed | NeedsChanged | NeedsSet | BodyClocked | AttributesWorn | MaximumsChanged | EffectGained
        | EffectEnded | Foraged | SuppliesNoted | MealsEaten | MealsNoted | WaterskinChanged | QuestStatusChanged | QuestPlaceReached | CompanionJoined | CompanionLeft | CompanionDied
        | CompanionPaid | CompanionWageMissed | CompanionFlagged | CompanionKindChanged | PartyReacted
        | PairRegardChanged | UltimatumOpened | UltimatumAnswered
        | PersonFinished | YieldedSettled | CompanionReturned | MemberNeedsChanged | EncounterSpotted
        | CompanionLevelled | CompanionPicked | MemberPowerUsed | (DeviceUsed | PowerFound | TrailChanged | PowerLawTold | WardOpened | WorkingDone) | CompanionEquipped | CompanionGearReturned
        | CombatStarted | CombatantHpChanged | CombatEnded | WorldTicked | JournalWritten | ServiceReserved
        | StockTaken | TradeRemembered | MemoryNoted | ConditionsChanged | RestTaken | ServiceUsed | CompanionOrdered
        | DialogueExchanged | HeroNameHeard | KnowledgeShared | QuestOffered | CombatAdvanced | CompanionHpChanged | LevelReached
        | DefeatRecorded | CampaignEnded | WhereaboutsChanged | RegardChanged | AffectionChanged | RomanceStageChanged
        | RomanceScene | RomanceEnded | ResourcesChanged | (AbilityUsed | AbilityHeld | AbilityEnded) | HotbarChanged
        | MapStateProjected | InteractionRecorded | InteractionsReplayed | LifecycleRecorded | InteractionPresented | CheckResolved | PointsSpent
        | PerkUsed
        | RevisionRestored | QuestStepCompleted | QuestProgressed | QuestTimeHeld | PressuresMoved | LocalMapEntered
        | EntryMet | FactSet | FactClaimed | LaterFactSet | LaterFactSettled | DeedCounted | FactLearned
        | StandingChanged | PhaseEntered | GuardSet | DirectionTracked
        | PreferenceNoted | BeatAdvanced | RumourSpread | RumourHeard | WordMade | WordTransmitted | WordHushed
        | WordHeard | LieExposed | BoastTried | WordDropped | WordCaravansRead | ChallengerMet | LivesSeason | LivesExpected
        | PersonBorn | LivesNamed | PersonDied | InventionAdded | AreaDetailed | PlaceRead | PersonRead | SiteFound
        | RoomCleared | ItemImproved | QuestArchived | LeadNoted | LeadUsed | QuestAdded | QuestChapterAdded
        | SecretAdded | SecretRevealed | GoalAdded | KnowledgeAdded | FactEffectsAdded | PopulationFolded | PersonDeepened
        | PersonProfiled | ProfileExtended | AskMade | AskMet | AskGranted | AskClosed | MannerLanded | ThreatAnswered
        | ConversationEnded | PointsRefunded | AugmentInstalled | AugmentRemoved | SettingsChanged | DirectionGiven | DirectionWithdrawn
        | DirectionAnswered | WaysideCardAdded | EncounterOpened | EncounterAdvanced | EncounterEnded | EcologyAdvanced
        | ArcStarted | ArcFormed | ArcActLinked | ArcRevealed | ArcRetitled | ArcProgressed | ArcGroundChanged
        | ArcRecorded | ArcJobWanted | ArcWoven | ArcCrossed | ArcMerged | ArcCandidateKept | ArcCandidateDropped
        | ArcStalled | ArcResumed | ArcDormant | ArcWoke | ArcFaded | ArcEnded | ArcSequelOffered | ArcSequelAnswered
        | DayBegan | MarketGoodsMoved | EconomyAdvanced | HolderOpened | TreasuryRequested | DuesOpened | DuesClosed
        | PolityFounded | PolityDissolved | LegitimacyMoved | SittingAnnounced | PolicyDecided | PolicyVetoed
        | OfficeFilled | AllegianceMoved | AuthorityChanged | ChallengeResolved | PoliticalActDone | OthersPetitioned | DiplomacyMoved
        | BoardMoved | WarMoved | HeroPoliticsMoved
        | CaravanSpared | CaravanRobbed | LicenceBought | WorkDone | ContractTaken | ContractSettled
        | EconomicEventStarted | LoanChanged | HoldingChanged | LawRecorded
        | ActCommitted | ActNoticed | ReportMade | DecisionSetAside | DecisionDelayed | IncidentKnown | OffenceIdentified | FinePaid
        | FineRemitted | FineRaised | OffenceSettled | BribeTaken | CasesCompacted | WatchAlerted | WatchArrived | ArrestOpened
        | AlertClosed | StopMade | VisitChanged | WarnedOff | Jailed | Released | ItemsHeld | HeldReturned
        | ItemsReturned | BountyPosted | BountyPaid | BountyWithdrawn | PersonDelivered | EscortChanged | LockOpened
        | PocketTried | HushAsked | HushSettled | HuntersBribed | StandingRecovered | StandingLost | StrongboxRolled
        | StrongboxTaken | RideAdded | RideMoved | RideFuelUsed | RideFuelAdded | RideNightsNoted | RideMarked
        | RideHireExtended | TripOpened | TripMoved | TripEventResolved | TripClosed
        | BrokerMembershipChanged | RenownChanged | PromotionOffered | PromotionWithdrawn | GradeChanged | BrokerTestRecorded
        | BoardPosted | BoardLapsed | OpportunityRegistered | OpportunityClaimed | OpportunitiesCompacted | JobTaken
        | JobTakenByOthers | BrokerReportRequested | JobEnded | JobCompleted | JobWithdrawn | OpportunityEnded | JobLoud
        | OwedCollected | JobWordsWritten | StoryPrepared | WorkersNamed | GroupMemberAdded | BrokerKeeperSet
        | BriefPending | BriefLapsed | BriefRefused | WordsRefused | WordsDue | PushApplied | SubjectClosed | BrokerFaded
        | KinTied | KinUntied | ConflictTold | ConflictResolved | RebandedTold | WordPassed | KinNewsSent | KinLearned
        | KinNewsNamed
        | NewsHeard | FeudSworn | FeudMet | FeudEnded | EstateSettled | Wed | MarriageEnded | MarriageAsked | HomeSet
        | HomeLost | HelpGiven | HouseholdOwed | ChildExpected | ChildBorn | HeroKinMade | FamilyScene | ChildNamed | CarerSet | CarerRemoved | CarerPaid | Apprenticed
        | ExpectingHomeChosen | StrainCounted | StallKept | MatchMade | MatchDeclined | RelationCaused | CareChanged | ClosenessChanged
        | MilestoneReached | ConversationHeard | ConversationJoined | ConversationClosed
        | WorkChanged
        # undertakings' changes, grouped like belief's (undertakings.md, section 14)
        | (TroubleBegan | TroubleSettled | UndertakingBegan | StepPlanned | StepTaken | UndertakingSettled
           | UndertakingEnded | SettlementWoke | CharacterKept | VentureOpened | VentureClosed | PlanChanged
           | MemberChanged | OtherActCommitted | OtherActMoved | OtherDoerMoved | UndertakingLearned | HeroPartChanged
           | DoubtRaised | DoubtAnswered | DoubtActed | WindowOpened | TroubleEased | RoadWatched
           | TieMoved | MeetingsPlanned | PeaceMoved | PrivateHeard)
        | (AspirationMoved | TradeLevelMoved | LessonsAgreed | LessonsCounted | LessonsEnded | AspirationLearned
           | SettlementLeft | ChangesSeen | HomeMoved | GoodsHeld | LifeStoriesKept
           | LifeStoryTold)
        # a deep quest's changes (deep-quests.md, section 8)
        | (QuestionHeard | PushedBack | MarkSeen | OfferMoved)
        | (QuestionOpened | ClueFound | ClueLost | QuestionAnswered | QuestionLost | QuestionLetLie | LooseEndTaken
           | LooseEndCold | LayerAdded | LayerWriting | SpotAdded | LayerSettled | EndingShut | QuestBottomReached
           | QuestPaid | SpotSearched | SightSeen | KnowledgeForgotten)
        # the hero's conduct, and what changes people (conduct-and-character.md, sections 3, 6 and 7)
        | (ConductMoved | CharacterChanged | CharacterNoted | CompanionSaw)
        # belief and culture's changes, grouped: one level deeper in the union, not nineteen (the lint walks it)
        | (CreedTaken | CreedLeft | RiteObserved | PenanceSet | PilgrimageBegun | PilgrimageEnded | PenanceDone
           | PenanceLapsed | Forgiven | SanctuaryTaken | SanctuaryLeft | TabooBroken | BeliefPruned | AnathemaDeclared
           | AnathemaLifted | CreedFounded | SchismRecorded | FuneralAttended | FuneralRemembered)
        # illness, outbreaks and medicine, grouped (disease-and-medicine.md, section 10)
        | (PersonFellSick | PersonCourseChanged | PersonRecovered | HealthNoted | TreatmentGiven | OutbreakBegan
           | OutbreakSpread | OutbreakExposed | OutbreakPeopled | OutbreakEnded | HealthDayKept)
        # stealth and intrigue's, grouped (stealth-and-intrigue.md, section 16)
        | (GuiseMade | GuiseWorn | GuiseDropped | GuiseTied | GuiseLooked | TakenFor | HeroHid | HeroFound | Overheard
           | HearingSet | HearingMoved | HearingClosed | LieFound | CaptiveTaken | CaptiveTold | CaptiveFreed | CaptiveLed
           | CaptorsGone | HelpAsked | HelpBrought | HelpSpent)
        # the world's buildings (building-and-places.md, section 14)
        | (PlaceConditionChanged | PlaceConditionKnown | PlaceRaised | PlaceCleared)
        | (BuildingOpened | BuildingGiven | BuildingRevised | BuildingClosed)
        # the hero's trades, grouped (professions.md, section 10)
        | (TradeChanged | HandsUsed | TradeLeft | PatternLearned | PieceMade | PieceTakenApart | StandWorked | OrderMarked
           | TradesTold)
        # reading and old stories (finds-and-old-stories.md, section 7)
        | (TextRead | PieceFound | StoryKnown | StoryTold | ThingRecognized)
        # the land: creatures on the move, floods and wildfires (living-nature.md, section 6)
        | NatureSignTold | NatureEventBegan | NatureEventKnown | NatureEventChanged | NatureEventForgotten | GroundBurnt
        # the hero's animal (living-nature.md, 5)
        | (BeastHandled | AnimalJoined | AnimalChanged | AnimalLeft)
        # what waits on the player (after-hollowmere-plan.md, section 1)
        | (QuestionAsked | QuestionClosed | ActsLeft | ActsDropped)
        # days let pass in one turn (after-hollowmere-plan.md, section 2)
        | (DayPassed | DaysStopped)
        | (GamePlayed | StakeReturned | ContestEntered | ContestResolved),  # leisure (leisure.md, section 3)
        Field(discriminator="type"),
    ]
STATE_CHANGES: TypeAdapter[list[StateChange]] = TypeAdapter(list[StateChange])
CHANGE_TYPES: tuple[str, ...] = tuple(model.model_fields["type"].default for model in get_args(get_args(StateChange)[0]))


def parse_changes(values: Any) -> list[StateChange]:
    """Changes from their serialized form (``pydantic.ValidationError`` for an unknown type)."""
    return STATE_CHANGES.validate_python(values)
