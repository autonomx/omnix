"""Changes to the campaign's stories: what the game master writes, encounters, and the story threads."""
from __future__ import annotations

from typing import Any, Literal, get_args

from pydantic import Field

from .change_base import _Change

# -- the game master's stories (docs/rpg/design/dynamic-quests.md) ---------------------------------------------------

LeadKind = Literal["pledge", "reveal", "personal"]  # personal: a member's own story (party.md, 7)
LeadOutcome = Literal["story", "failed", "lapsed"]


class LeadNoted(_Change):
    """A conversation that may become a story (dynamic-quests.md, 1): the hero pledged help on a speaker's topic, or
    heard a hook; or a member at ``friend`` is owed their own story (``personal``, party.md, 7). Kept in the direction
    section until a story job's package uses it, or it lapses."""

    type: Literal["lead_noted"] = "lead_noted"
    lead_id: str = Field(min_length=1, max_length=200)
    npc_id: str = Field(min_length=1)
    topic: str = Field(min_length=1)
    kind: LeadKind = "pledge"
    minute: int = Field(ge=0)


class LeadUsed(_Change):
    """A lead done with: a story made of it (counted against the day's one new story), its job failed, or it lapsed."""

    type: Literal["lead_used"] = "lead_used"
    lead_id: str = Field(min_length=1, max_length=200)
    outcome: LeadOutcome = "story"
    quest_id: str = ""
    day: int | None = Field(default=None, ge=0)  # the day a story made of it counts against


class QuestAdded(_Change):
    """A story quest's full row joins the log (both copies), ``held`` until its giver is with the hero. Private: a
    turn's report names it by id only (dynamic-quests.md, 3 and 4)."""

    type: Literal["quest_added"] = "quest_added"
    quest_id: str = Field(min_length=1)
    quest: dict[str, Any] = Field(default_factory=dict)


class QuestChapterAdded(_Change):
    """A story's next chapter: its stages appended to the row, which runs again from their first (section 5)."""

    type: Literal["quest_chapter_added"] = "quest_chapter_added"
    quest_id: str = Field(min_length=1)
    chapter: int = Field(ge=2, le=4)
    steps: list[dict[str, Any]] = Field(default_factory=list)


class SecretAdded(_Change):
    """A story's hidden truth, kept by one of the world's people as a secret of theirs (section 3)."""

    type: Literal["secret_added"] = "secret_added"
    npc_id: str = Field(min_length=1)
    secret: str = Field(min_length=1, max_length=600)
    quest_id: str = ""


class SecretRevealed(_Change):
    """A story's hidden truth comes out: the keeper's secret becomes something they share freely (section 4)."""

    type: Literal["secret_revealed"] = "secret_revealed"
    npc_id: str = Field(min_length=1)
    secret: str = Field(min_length=1, max_length=600)
    quest_id: str = ""
    fact_id: str = Field(min_length=1)  # the knowledge entry it becomes, shared with the hero


class GoalAdded(_Change):
    """A goal, with its beats, for one of the world's people (a story's opposition, ``hidden``; section 3)."""

    type: Literal["goal_added"] = "goal_added"
    npc_id: str = Field(min_length=1)
    goal: dict[str, Any] = Field(default_factory=dict)


class KnowledgeAdded(_Change):
    """What a person knows, in the knowledge section's four sharing modes (section 3)."""

    type: Literal["knowledge_added"] = "knowledge_added"
    npc_id: str = Field(min_length=1)
    facts: list[dict[str, Any]] = Field(default_factory=list)


class PopulationFolded(_Change):
    """A slice of a town's made people folded into the campaign (docs/rpg/design/population.md, 4): each person's
    rows in the world model's shapes (``npc``, ``routine``, and for a trader ``provider`` and ``offers``), and the
    unit's record (its places, the package's digest, the slice, the crowd with the first slice)."""

    type: Literal["population_folded"] = "population_folded"
    unit_id: str = Field(min_length=1)
    anchor: str = ""
    places: list[str] = Field(default_factory=list)
    digest: str = Field(min_length=1)
    slice: int = Field(ge=0)
    slice_count: int = Field(ge=1)
    people: list[dict[str, Any]] = Field(default_factory=list)
    crowd: dict[str, dict[str, int]] = Field(default_factory=dict)
    skipped: list[str] = Field(default_factory=list)
    minute: int = Field(default=0, ge=0)  # the clock's, when this slice came (disease-and-medicine.md, 7)


class PersonDeepened(_Change):
    """A light person made full (population.md, 6): their light mark cleared, their goals, secret and knowledge
    added beside it."""

    type: Literal["person_deepened"] = "person_deepened"
    npc_id: str = Field(min_length=1)


class PersonProfiled(_Change):
    """Who a person is, come into the campaign once (real-people.md, 1): their bio, temperament, interests, values,
    whom they shield, manner and what they want, from the world's store. A second is refused."""

    type: Literal["person_profiled"] = "person_profiled"
    npc_id: str = Field(min_length=1)
    profile: dict[str, Any] = Field(default_factory=dict)
    provenance: Literal["authored", "generated"] = "generated"


class ProfileExtended(_Change):
    """Fields a person's profile was written without (their leanings), from the world's store, once (party.md, State:
    ``profile_extension``). Kept beside the profile in the campaign; an author's values always win."""

    type: Literal["profile_extended"] = "profile_extended"
    npc_id: str = Field(min_length=1)
    fields: dict[str, Any] = Field(default_factory=dict)


AskReason = Literal["lapsed", "void", "moot", "not_needed"]


class AskMade(_Change):
    """What a person wants before they tell or do something that costs them (real-people.md, 2): its terms, fixed
    when it is made (``ways``: ``coin`` in copper, ``checks`` by kind with their difficulty, version 2's ``buy`` and
    ``favour``)."""

    type: Literal["ask_made"] = "ask_made"
    ask_id: str = Field(min_length=1, max_length=200)
    npc_id: str = Field(min_length=1)
    subject: str = Field(min_length=1, max_length=300)  # a fact id, or a way's address "quest|step|way"
    # recruit: joining the party (party.md, 1); introduce: vouching for the hero at a broker (guilds-and-fixers.md, 6)
    kind: Literal["fact", "way", "recruit", "introduce"]
    about: str = Field(default="", max_length=300)  # what it is about, in words, never a withheld fact's text
    ways: dict[str, Any] = Field(default_factory=dict)
    made_at: int = Field(default=0, ge=0)
    expires_at: int | None = None  # campaign minutes; a way's ask lasts while its way is open


class AskMet(_Change):
    """An ask met: paid, or a check aimed at it won (real-people.md, 2). The person grants it on the hero's next
    line to them."""

    type: Literal["ask_met"] = "ask_met"
    ask_id: str = Field(min_length=1, max_length=200)
    way: str = Field(min_length=1, max_length=40)  # coin, persuade, intimidate, deceive, buy, favour
    met_at: int = Field(default=0, ge=0)
    look: dict[str, str] = Field(default_factory=dict)  # how the hero went: a guise and the name given in it


class AskGranted(_Change):
    """A met ask granted: the fact told, or the way's step done (real-people.md, 2)."""

    type: Literal["ask_granted"] = "ask_granted"
    ask_id: str = Field(min_length=1, max_length=200)


class AskClosed(_Change):
    """An ask done with ungranted: lapsed (a fact's, at the day's end), void (the person gone from the world), moot
    (its way no longer open) or not needed (they now give) (real-people.md, 2)."""

    type: Literal["ask_closed"] = "ask_closed"
    ask_id: str = Field(min_length=1, max_length=200)
    reason: AskReason


Manner = Literal["polite", "rude", "flattering", "flirting", "joking", "honest", "blunt", "generous", "pushy",
                 "threatening", "plain"]
MANNERS: tuple[str, ...] = get_args(Manner)


class MannerLanded(_Change):
    """How the hero's manner landed with a person today (real-people.md, 4, version 2): counted once per approach a
    day, the day's total capped."""

    type: Literal["manner_landed"] = "manner_landed"
    npc_id: str = Field(min_length=1)
    manner: Manner
    points: int = Field(ge=-3, le=3)
    day: int = Field(ge=0)


ThreatReaction = Literal["attack", "guard", "ended"]


class ThreatAnswered(_Change):
    """A threat that went wrong, and how the person answered it (real-people.md, 4, Q-137)."""

    type: Literal["threat_answered"] = "threat_answered"
    harms = True
    npc_id: str = Field(min_length=1)
    reaction: ThreatReaction
    day: int = Field(ge=0)


class ConversationEnded(_Change):
    """A person who won't hear another word from the hero until ``until`` (a campaign minute: the next day's start)."""

    type: Literal["conversation_ended"] = "conversation_ended"
    npc_id: str = Field(min_length=1)
    until: int = Field(ge=0)


class FactEffectsAdded(_Change):
    """A story's endings' fact effects, added to the world model's ``fact_effects`` (section 5)."""

    type: Literal["fact_effects_added"] = "fact_effects_added"
    quest_id: str = Field(min_length=1)
    effects: list[dict[str, Any]] = Field(default_factory=list)


class WaysideCardAdded(_Change):
    """An encounter the game master cast for a region's roads (encounters.md, Q-86 to Q-90), checked by code, added to
    the region's deck; arriving somewhere wild there may draw it. The deck's cards that can no longer be met (``dropped``:
    a stranger a town has since given the same name) leave it."""

    type: Literal["wayside_card_added"] = "wayside_card_added"
    region_id: str = Field(min_length=1)
    card: dict[str, Any] = Field(default_factory=dict)
    dropped: tuple[str, ...] = ()


class EncounterOpened(_Change):
    """A wayside encounter begins where the hero stands: the card drawn (taken from its region's deck), and its
    strangers joining the world's people for as long as it lasts (``people``: each a person's row, and a seller's
    ``provider`` and ``offers``), present with the hero."""

    type: Literal["encounter_opened"] = "encounter_opened"
    encounter: dict[str, Any] = Field(default_factory=dict)
    people: list[dict[str, Any]] = Field(default_factory=list)


class EncounterAdvanced(_Change):
    """A wayside encounter as the turn leaves it (who the hero helped, the fight it led to)."""

    type: Literal["encounter_advanced"] = "encounter_advanced"
    encounter: dict[str, Any] = Field(default_factory=dict)


class EcologyAdvanced(_Change):
    """The record of the world's creatures (enemies.md, 8, 10 and 13b): the last champion met (``last_champion``: its
    definition, name and encounter), a champion's name now used (``name_used``, of ``definition_id``), a region made
    calm by its master's fall (``calm``: ``region``, ``until``, ``master``), and what the hero saw of each kind
    (``bestiary``: definition id -> a note of ``met`` (a count), ``rank``, ``region``, ``terrain``, ``beaten`` (a
    count), ``drops`` (names), ``learned`` (its weakness), ``habit`` (how it fights) and ``resisted`` (materials), each
    added to what is kept)."""

    type: Literal["ecology_advanced"] = "ecology_advanced"
    last_champion: dict[str, Any] = Field(default_factory=dict)
    definition_id: str = ""
    name_used: str = ""
    calm: dict[str, Any] = Field(default_factory=dict)
    bestiary: dict[str, dict[str, Any]] = Field(default_factory=dict)


class EncounterEnded(_Change):
    """A wayside encounter over (Q-86): its strangers ``gone`` leave the world with what the campaign kept of them; those
    ``kept`` (something notable passed between them and the hero) stay on as people of the world, met again where
    they were met."""

    type: Literal["encounter_ended"] = "encounter_ended"
    encounter_id: str = Field(min_length=1)
    outcome: str = ""
    kept: list[str] = Field(default_factory=list)
    gone: list[str] = Field(default_factory=list)


# -- story threads: a campaign's main story and the threads beside it (docs/rpg/design/main-story.md) ------------

ArcSource = Literal["author", "premise", "sequel", "grown", "pledge", "director"]
ARC_SCOPES = ("personal", "local", "regional", "national", "ancient", "epic")  # the scope ladder (Q-104), in order
ARC_SIDE_THREADS = 2  # unresolved threads beside the main one (Q-111)
ARC_UNRESOLVED = frozenset({"forming", "running", "stalled", "dormant"})  # the statuses that hold a slot (Q-111)
ArcPart = Literal["link", "title", "premise", "question", "force"]
ArcJob = Literal["act", "move", "start", "sequel", "grow"]


class ArcStarted(_Change):
    """A story thread begins (section 1, 7): its whole first row (source, main, throughline, scope), ``forming`` for a
    premise's main thread until its first call folds, else ``running``."""

    type: Literal["arc_started"] = "arc_started"
    thread_id: str = Field(min_length=1, max_length=120)
    source: ArcSource
    thread: dict[str, Any] = Field(default_factory=dict)


class ArcFormed(_Change):
    """A premise's main thread receives its throughline from the first call (``gm_arc_start``), and runs."""

    type: Literal["arc_formed"] = "arc_formed"
    thread_id: str = Field(min_length=1, max_length=120)
    throughline: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class ArcActLinked(_Change):
    """A thread's act folded in: its quest, its number and scope; the established scope rises to it at most."""

    type: Literal["arc_act_linked"] = "arc_act_linked"
    thread_id: str = Field(min_length=1, max_length=120)
    quest_id: str = Field(min_length=1)
    act: int = Field(ge=1, le=20)
    scope: str = Field(min_length=1, max_length=20)
    notes: list[str] = Field(default_factory=list)  # the act's loose ends, private to the thread's writer
    finale: bool = False
    replaces: bool = False  # a replacement for an act closed by another story (Q-120)
    title: str = Field(default="", max_length=120)
    cast: list[str] = Field(default_factory=list)  # everyone the act's package names by id (section 2a)
    places: list[str] = Field(default_factory=list)


class ArcRevealed(_Change):
    """A part of a thread's throughline the hero now knows (Q-105): its way's told line said it."""

    type: Literal["arc_revealed"] = "arc_revealed"
    thread_id: str = Field(min_length=1, max_length=120)
    part: ArcPart
    link: str = Field(default="", max_length=300)  # the link's working premise, when the part is the link
    title: str = Field(default="", max_length=120)  # the card's working title, the revealing act's (Q-116)


class ArcRetitled(_Change):
    """The card takes the throughline's title (Q-116); the working title stays in its history."""

    type: Literal["arc_retitled"] = "arc_retitled"
    thread_id: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=120)


class ArcProgressed(_Change):
    """A stage of a thread's current act completed: the clock reads when (section 4)."""

    type: Literal["arc_progressed"] = "arc_progressed"
    thread_id: str = Field(min_length=1, max_length=120)
    minute: int = Field(ge=0)


class ArcGroundChanged(_Change):
    """A thread's force gained or lost ground (section 4): the thresholds it fired for the first time, and the minute
    it stood at its cap from (none: no longer at it)."""

    type: Literal["arc_ground_changed"] = "arc_ground_changed"
    thread_id: str = Field(min_length=1, max_length=120)
    delta: int = Field(ge=-10, le=10)
    clock: bool = False  # gained by the clock: the next interval counts from ``minute``
    reason: str = Field(default="", max_length=80)
    fired: list[int] = Field(default_factory=list)
    at_cap_since: int | None = None
    minute: int = Field(default=0, ge=0)


class ArcRecorded(_Change):
    """An entry of a thread's record: an act's ending, a force move, a woven story's ending, an interruption, a
    recurring person's line (section 2)."""

    type: Literal["arc_recorded"] = "arc_recorded"
    thread_id: str = Field(min_length=1, max_length=120)
    entry: dict[str, Any] = Field(default_factory=dict)


class ArcJobWanted(_Change):
    """The game master is asked for a thread's next piece (an act, a force move, a premise's start, a sequel, a
    growth), bound to the revision of the turn that asked: a proposal from another timeline is refused (section 3).
    A growth's ``thread_id`` is the id the grown thread would take; it waits in the section's ``growing``."""

    type: Literal["arc_job_wanted"] = "arc_job_wanted"
    thread_id: str = Field(min_length=1, max_length=120)
    job: ArcJob
    act: int = Field(default=0, ge=0, le=20)
    revision: int = Field(ge=0)
    minute: int = Field(ge=0)
    quest_id: str = ""  # a growth's finished story


class ArcWoven(_Change):
    """A story quest tied into a thread (section 5)."""

    type: Literal["arc_woven"] = "arc_woven"
    thread_id: str = Field(min_length=1, max_length=120)
    quest_id: str = Field(min_length=1)


class ArcCrossed(_Change):
    """Two threads met causally (Q-114): what they share, the act that made the connection, and what changed."""

    type: Literal["arc_crossed"] = "arc_crossed"
    thread_ids: list[str] = Field(min_length=2, max_length=2)
    through: str = Field(default="", max_length=200)
    quest_id: str = Field(min_length=1)
    changes: list[str] = Field(default_factory=list)


class ArcMerged(_Change):
    """A thread became part of another (Q-114): both records are kept."""

    type: Literal["arc_merged"] = "arc_merged"
    from_thread: str = Field(min_length=1, max_length=120)
    into: str = Field(min_length=1, max_length=120)
    quest_id: str = ""


class ArcCandidateKept(_Change):
    """A growth that found no slot, kept for when one frees (section 7)."""

    type: Literal["arc_candidate_kept"] = "arc_candidate_kept"
    candidate: dict[str, Any] = Field(default_factory=dict)


class ArcCandidateDropped(_Change):
    type: Literal["arc_candidate_dropped"] = "arc_candidate_dropped"
    quest_id: str = Field(min_length=1)


class ArcStalled(_Change):
    """A thread whose writing job failed (section 3): its clock stands; ``failed_days`` counts the retries.
    ``refused`` is why the checks refused what the writer wrote, its last three tries' reasons (a try whose call
    failed adds none): the next try is told them, as a failed line is asked again with its reason. A turn's report
    carries a stall without them (``public_arc_change``)."""

    type: Literal["arc_stalled"] = "arc_stalled"
    thread_id: str = Field(min_length=1, max_length=120)
    failed_days: int = Field(ge=1)
    minute: int = Field(ge=0)
    refused: str = Field(default="", max_length=1200)


class ArcResumed(_Change):
    type: Literal["arc_resumed"] = "arc_resumed"
    thread_id: str = Field(min_length=1, max_length=120)


class ArcDormant(_Change):
    """A thread asleep until its condition holds (Q-115)."""

    type: Literal["arc_dormant"] = "arc_dormant"
    thread_id: str = Field(min_length=1, max_length=120)
    until: dict[str, Any] = Field(default_factory=dict)
    minute: int = Field(ge=0)


class ArcWoke(_Change):
    type: Literal["arc_woke"] = "arc_woke"
    thread_id: str = Field(min_length=1, max_length=120)


class ArcFaded(_Change):
    """A thread let go, neglected or asleep past its time (Q-115)."""

    type: Literal["arc_faded"] = "arc_faded"
    thread_id: str = Field(min_length=1, max_length=120)
    reason: Literal["let_go", "neglected", "dormant_expired"]


class ArcEnded(_Change):
    """A thread ended by its finale (``resolved``) or its force's win (``lost``, the main thread's alone)."""

    type: Literal["arc_ended"] = "arc_ended"
    thread_id: str = Field(min_length=1, max_length=120)
    outcome: Literal["resolved", "lost"]
    ending: str = Field(default="", max_length=600)


class ArcSequelOffered(_Change):
    """A sequel to an ended main thread (section 6): its hidden throughline and the one line offered."""

    type: Literal["arc_sequel_offered"] = "arc_sequel_offered"
    thread_id: str = Field(min_length=1, max_length=120)
    offer: str = Field(min_length=1, max_length=300)
    sequel: dict[str, Any] = Field(default_factory=dict)


class ArcSequelAnswered(_Change):
    type: Literal["arc_sequel_answered"] = "arc_sequel_answered"
    thread_id: str = Field(min_length=1, max_length=120)
    answer: Literal["begin", "decline"]
