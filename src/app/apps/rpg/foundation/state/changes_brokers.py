"""Changes of paid work and of the road: brokers, boards and jobs, and the rides a journey is made on."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .change_base import _Change


# Brokers of paid work (docs/rpg/design/guilds-and-fixers.md, section 15): the ``brokers`` section's changes.


class BrokerMembershipChanged(_Change):
    """The hero joined a broker or is no longer its member (``why``: joined, left, expelled, rejoined). ``grade`` is
    the stored grade a certified broker sets on joining; ``renown`` the record's renown after it; ``until`` the day an
    expulsion ends (none: for good)."""

    type: Literal["broker_membership_changed"] = "broker_membership_changed"
    broker_id: str = Field(min_length=1)
    member: bool
    why: Literal["joined", "left", "expelled", "rejoined"] = "joined"
    grade: str = ""
    renown: int | None = Field(default=None, ge=0)
    day: int = Field(default=0, ge=0)
    until: int | None = None
    for_good: bool = False


class RenownChanged(_Change):
    """The hero's renown at a broker moved (or a worker's, ``npc_id``); clamped to the ladder's span."""

    type: Literal["renown_changed"] = "renown_changed"
    broker_id: str = Field(min_length=1)
    delta: int
    source: str = ""
    npc_id: str = ""
    ceiling: int = Field(default=0, ge=0)  # the ladder's span: renown never passes it
    day: int | None = None  # the day of a job's work, for a reputed ladder's fading (section 5)


class PromotionOffered(_Change):
    type: Literal["promotion_offered"] = "promotion_offered"
    broker_id: str = Field(min_length=1)
    grade: str = Field(min_length=1)
    test: bool = False  # the grade asks a test job first


class PromotionWithdrawn(_Change):
    type: Literal["promotion_withdrawn"] = "promotion_withdrawn"
    broker_id: str = Field(min_length=1)


class GradeChanged(_Change):
    """A certified broker's stored grade moved (``promoted`` one at a time, ``fell`` however far, ``rejoined``)."""

    type: Literal["grade_changed"] = "grade_changed"
    broker_id: str = Field(min_length=1)
    grade: str = Field(min_length=1)
    why: Literal["promoted", "fell", "rejoined"] = "promoted"


class BrokerTestRecorded(_Change):
    """A promotion's test job ended: passed, or failed on a day (retried three days after)."""

    type: Literal["broker_test_recorded"] = "broker_test_recorded"
    broker_id: str = Field(min_length=1)
    grade: str = Field(min_length=1)
    passed: bool
    day: int = Field(default=0, ge=0)


class BoardPosted(_Change):
    """A broker's board on a day: the jobs it lists (each with its opportunity, grade and facts), the locked previews,
    and the opportunities it found that the registry lacked."""

    type: Literal["board_posted"] = "board_posted"
    broker_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    jobs: list[dict[str, Any]] = Field(default_factory=list)
    previews: list[str] = Field(default_factory=list)
    preview_titles: dict[str, str] = Field(default_factory=dict)  # each preview's title as posted (it is unregistered)
    opportunities: list[dict[str, Any]] = Field(default_factory=list)


class BoardLapsed(_Change):
    """Listings gone from a board (their opportunities ``gone`` when no other board or door still has them)."""

    type: Literal["board_lapsed"] = "board_lapsed"
    broker_id: str = Field(min_length=1)
    job_ids: list[str] = Field(default_factory=list)
    day: int = Field(default=0, ge=0)
    gone: list[str] = Field(default_factory=list)  # the opportunities that end with them


class OpportunityRegistered(_Change):
    """An opportunity a trader offers in person (its other door, section 7), with the row it was offered as."""

    type: Literal["opportunity_registered"] = "opportunity_registered"
    opportunity: dict[str, Any] = Field(default_factory=dict)


class OpportunityClaimed(_Change):
    type: Literal["opportunity_claimed"] = "opportunity_claimed"
    opportunity_id: str = Field(min_length=1)
    route: Literal["broker", "trader"] = "broker"
    broker_id: str = ""
    quest_id: str = Field(min_length=1)


class OpportunitiesCompacted(_Change):
    type: Literal["opportunities_compacted"] = "opportunities_compacted"
    ids: list[str] = Field(default_factory=list)
    day: int = Field(default=0, ge=0)


class JobTaken(_Change):
    type: Literal["job_taken"] = "job_taken"
    broker_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    opportunity_id: str = Field(min_length=1)
    quest_id: str = Field(min_length=1)
    hero_grade: str = ""
    grade: str = ""
    source: str = ""
    minute: int = Field(default=0, ge=0)
    test: bool = False
    open: bool = False  # taken by a non-member as an open job (Q-319)
    quiet: bool = False


class JobTakenByOthers(_Change):
    type: Literal["job_taken_by_others"] = "job_taken_by_others"
    broker_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    opportunity_id: str = ""
    pressure_id: str = ""
    push: int = Field(default=0, ge=0)  # a hunt's push on its pressure, applied by ``lever_pulls``
    day: int = Field(default=0, ge=0)


class BrokerReportRequested(_Change):
    """The hero reported a job done (section 8): read by the quest's ``report`` condition on the turn it is made."""

    type: Literal["broker_report_requested"] = "broker_report_requested"
    broker_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)


class JobEnded(_Change):
    type: Literal["job_ended"] = "job_ended"
    broker_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    outcome: Literal["completed", "failed", "expired", "abandoned", "withdrawn"]
    ended_at_minute: int = Field(default=0, ge=0)


class JobCompleted(_Change):
    type: Literal["job_completed"] = "job_completed"
    broker_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    paid: int = Field(default=0, ge=0)
    owed: int = Field(default=0, ge=0)
    cut: int = Field(default=0, ge=0)


class JobWithdrawn(_Change):
    type: Literal["job_withdrawn"] = "job_withdrawn"
    broker_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    why: Literal["fell", "expelled"] = "fell"


class OpportunityEnded(_Change):
    type: Literal["opportunity_ended"] = "opportunity_ended"
    opportunity_id: str = Field(min_length=1)
    state: Literal["done", "gone"]
    minute: int = Field(default=0, ge=0)


class JobLoud(_Change):
    type: Literal["job_loud"] = "job_loud"
    broker_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)


class OwedCollected(_Change):
    type: Literal["owed_collected"] = "owed_collected"
    broker_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    amount: int = Field(ge=0)


class JobWordsWritten(_Change):
    type: Literal["job_words_written"] = "job_words_written"
    broker_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    title: str = Field(min_length=1, max_length=120)
    notice: str = Field(default="", max_length=600)


class StoryPrepared(_Change):
    """A story job's checked draft package, kept on its opportunity until a claim folds it (section 7)."""

    type: Literal["story_prepared"] = "story_prepared"
    opportunity_id: str = Field(min_length=1)
    broker_id: str = Field(min_length=1)
    brief_id: str = ""
    grade: str = ""
    level: int = Field(default=1, ge=1)
    draft: dict[str, Any] = Field(default_factory=dict)
    day: int = Field(default=0, ge=0)


class WorkersNamed(_Change):
    type: Literal["workers_named"] = "workers_named"
    broker_id: str = Field(min_length=1)
    workers: dict[str, dict[str, Any]] = Field(default_factory=dict)  # npc id -> renown, floor_from, floor_until
    settlement_id: str = ""


class GroupMemberAdded(_Change):
    """A person joins a group in the world model (a broker's worker or its keeper), and the group row when it is
    new (``group``: its name and summary)."""

    type: Literal["group_member_added"] = "group_member_added"
    group_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    group: dict[str, Any] = Field(default_factory=dict)


class BrokerKeeperSet(_Change):
    """A default broker's keeper, given once its settlement is peopled (section 15)."""

    type: Literal["broker_keeper_set"] = "broker_keeper_set"
    broker_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    group_id: str = Field(min_length=1)


class BriefPending(_Change):
    type: Literal["brief_pending"] = "brief_pending"
    broker_id: str = Field(min_length=1)
    brief_id: str = Field(min_length=1)
    subject: str = ""
    grade: str = ""
    level: int = Field(default=1, ge=1)
    size: Literal["standard", "long"] = "standard"
    day: int = Field(default=0, ge=0)


class BriefLapsed(_Change):
    type: Literal["brief_lapsed"] = "brief_lapsed"
    broker_id: str = Field(min_length=1)
    brief_id: str = Field(min_length=1)


class BriefRefused(_Change):
    type: Literal["brief_refused"] = "brief_refused"
    broker_id: str = Field(min_length=1)
    brief_id: str = Field(min_length=1)
    reason: str = Field(default="", max_length=600)


class WordsRefused(_Change):
    type: Literal["words_refused"] = "words_refused"
    broker_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    reason: str = Field(default="", max_length=600)
    day: int = Field(default=0, ge=0)


class WordsDue(_Change):
    """Listings still waiting for their words: the attempt moves to ``day`` (section 7)."""

    type: Literal["words_due"] = "words_due"
    broker_id: str = Field(min_length=1)
    job_ids: list[str] = Field(default_factory=list)
    day: int = Field(default=0, ge=0)


class PushApplied(_Change):
    type: Literal["push_applied"] = "push_applied"
    opportunity_id: str = Field(min_length=1)


class SubjectClosed(_Change):
    type: Literal["subject_closed"] = "subject_closed"
    subject: str = Field(min_length=1)
    day: int = Field(default=0, ge=0)


class BrokerFaded(_Change):
    """A reputed broker's idle week: renown faded, never below the grade's floor by fading (Q-317)."""

    type: Literal["broker_faded"] = "broker_faded"
    broker_id: str = Field(min_length=1)
    renown: int = Field(ge=0)
    day: int = Field(default=0, ge=0)



# -- travel modes (docs/rpg/design/travel-modes.md, sections 9, 10 and 12) -------------------------------------------

class RideAdded(_Change):
    """A ride the hero now has, as a pack row of its own (one row per ride, section 9): ``carry:<ride>:<number>``,
    ``number`` from the campaign's counter (``passage.next_ride_number``), which only rises."""

    type: Literal["ride_added"] = "ride_added"
    item_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    definition_id: str = Field(min_length=1)
    number: int = Field(ge=1)
    category: str = "mount"
    fields: dict[str, Any] = Field(default_factory=dict)
    gear: dict[str, Any] = Field(default_factory=dict)


class RideMoved(_Change):
    """Where a ride is now: ``with_party``, or ``parked`` / ``waiting`` at ``place_id`` (section 9)."""

    type: Literal["ride_moved"] = "ride_moved"
    item_id: str = Field(min_length=1)
    place: Literal["with_party", "parked", "waiting"] = "with_party"
    place_id: str = ""


class RideFuelUsed(_Change):
    """A powered ride's tank after the minutes it ran (section 8): its whole units left and the minutes run on the
    one in use."""

    type: Literal["ride_fuel_used"] = "ride_fuel_used"
    item_id: str = Field(min_length=1)
    fuel_units: int = Field(ge=0)
    fuel_minutes_used: int = Field(ge=0)


class RideFuelAdded(_Change):
    """Tank fuel put into a ride (bought into the tank, or poured from cans: section 8)."""

    type: Literal["ride_fuel_added"] = "ride_fuel_added"
    item_id: str = Field(min_length=1)
    units: int = Field(ge=1)


class RideNightsNoted(_Change):
    """Where a ride spent each night of a turn (section 9's night ledger): campaign day → settlement, or ``road``."""

    type: Literal["ride_nights_noted"] = "ride_nights_noted"
    item_id: str = Field(min_length=1)
    nights: dict[str, str] = Field(default_factory=dict)


class RideMarked(_Change):
    """A ride's marks set by its day (section 9): ``unfed_days``, ``storage_owed`` (settlement → copper), and the
    night ledger's charged days cleared (``cleared``)."""

    type: Literal["ride_marked"] = "ride_marked"
    item_id: str = Field(min_length=1)
    marks: dict[str, Any] = Field(default_factory=dict)
    cleared: list[str] = Field(default_factory=list)


class RideHireExtended(_Change):
    """A hired ride kept longer: its last campaign day (section 9)."""

    type: Literal["ride_hire_extended"] = "ride_hire_extended"
    item_id: str = Field(min_length=1)
    hired_until: int = Field(ge=0)


class TripOpened(_Change):
    """The hero's place on a line (section 10), kept in the ``passage`` section while it is open (at most one)."""

    type: Literal["trip_opened"] = "trip_opened"
    trip: dict[str, Any] = Field(default_factory=dict)


class TripMoved(_Change):
    """The open trip's fields changed as it goes on: where it is, its status, its delay, its next departure."""

    type: Literal["trip_moved"] = "trip_moved"
    trip_id: str = Field(min_length=1)
    fields: dict[str, Any] = Field(default_factory=dict)


class TripEventResolved(_Change):
    """The trip's event over (section 10): written by the wayside when it ends a hold-up's encounter."""

    type: Literal["trip_event_resolved"] = "trip_event_resolved"
    trip_id: str = Field(min_length=1)
    resolved_at: int = Field(ge=0)


class TripClosed(_Change):
    """The trip closed (reached, lapsed, given up, lost): the ticket gone."""

    type: Literal["trip_closed"] = "trip_closed"
    trip_id: str = Field(min_length=1)
    reason: str = ""
