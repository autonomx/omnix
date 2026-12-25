"""Changes in families: ties, marriages, children, homes and estates; and the talk around the hero."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .change_base import _Change

# -- family (docs/rpg/design/family.md) -------------------------------------------------------------------------------

KinEnd = Literal["death", "parted", "annulled"]


class KinTied(_Change):
    """A tie made in play (family.md, section 3): ``{"id", "kind", "a", "b", "since", "source": "made"}`` with its
    ``state``, ``by``, ``as`` or ``half``. Its id comes from its cause (``kin:committed:<person>:<day>``, ...), never
    from a place in a list; the reducer refuses one it has, and a partner tie ``partner_free`` refuses."""

    type: Literal["kin_tied"] = "kin_tied"
    tie: dict[str, Any] = Field(min_length=1)


class KinUntied(_Change):
    """A tie ended (section 3): a world's tie through ``family.tie_changes``, the campaign's own in place."""

    type: Literal["kin_untied"] = "kin_untied"
    tie_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    why: KinEnd


class ConflictTold(_Change):
    """The upgrade's grandfathered double commitments (section 3, Q-407) told to the player, once."""

    type: Literal["conflict_told"] = "conflict_told"
    npc_ids: tuple[str, ...] = Field(min_length=1)


class ConflictResolved(_Change):
    """A grandfathered conflict resolved: one romance ended; the one left, if it remains, gets its ``tie``."""

    type: Literal["conflict_resolved"] = "conflict_resolved"
    npc_id: str = Field(min_length=1)
    tie: dict[str, Any] = Field(default_factory=dict)


class RebandedTold(_Change):
    """The people the upgrade found to be children, and took out of play (section 4), told to the player, once."""

    type: Literal["rebanded_told"] = "rebanded_told"
    npc_ids: tuple[str, ...] = Field(min_length=1)


class WordPassed(_Change):
    """People whose kin's word of the hero has passed to them (family.md, section 5, Q-390), once each."""

    type: Literal["word_passed"] = "word_passed"
    npc_ids: tuple[str, ...] = Field(min_length=1)


class KinNewsSent(_Change):
    """News on its way to kin (section 5, Q-389): each record decided at the event, once, with its fixed due day:
    ``{"id", "about", "event", "day", "place", "to", "home", "tie", "due", "blamed"}``, and ``guise`` (``{"look",
    "name"}``) where they were told of a guise of the hero's, who isn't ``blamed`` then (stealth-and-intrigue.md, 7)."""

    type: Literal["kin_news_sent"] = "kin_news_sent"
    records: list[dict[str, Any]] = Field(min_length=1)


class KinLearned(_Change):
    """News landed on its due day (section 5), or closed ``undelivered`` (the recipient died first); a landing starts
    their grief (``grief``: ``{"since", "until", "angry", "for"}``, with ``at`` for the look they are angry with where
    it isn't the hero) where the news is of a death."""

    type: Literal["kin_learned"] = "kin_learned"
    record_id: str = Field(min_length=1)
    delivered: bool = True
    day: int = Field(ge=0)
    grief: dict[str, Any] = Field(default_factory=dict)


class KinNewsNamed(_Change):
    """News told of a guise turns out to be of the hero (stealth-and-intrigue.md, section 7): the record is ``blamed``.
    Where it had landed (``named``: that day), they are to hear it again, and what is left of their anger is at the
    hero. What it does to them comes beside it."""

    type: Literal["kin_news_named"] = "kin_news_named"
    record_id: str = Field(min_length=1)
    day: int = Field(ge=0)


class NewsHeard(_Change):
    """Landed news written into the recipients' memories (a ``heard`` memory each), the records marked."""

    type: Literal["news_heard"] = "news_heard"
    record_ids: tuple[str, ...] = Field(min_length=1)


class FeudSworn(_Change):
    """An avenger for a death the hero is blamed for (section 5): ``{"id", "avenger", "victim", "since", "until",
    "means"}``, one per death."""

    type: Literal["feud_sworn"] = "feud_sworn"
    harms = True  # no child swears a feud: an avenger meets the hero in a fight
    feud: dict[str, Any] = Field(min_length=1)

    def harmed(self) -> list[str]:
        return [str(self.feud.get("avenger") or "")]


class FeudMet(_Change):
    """An avenger met on the road, once (section 5): they fight, or are talked down."""

    type: Literal["feud_met"] = "feud_met"
    feud_id: str = Field(min_length=1)
    day: int = Field(ge=0)


class FeudEnded(_Change):
    """A feud over: the avenger dead, paid, forgiving, or a year gone."""

    type: Literal["feud_ended"] = "feud_ended"
    feud_id: str = Field(min_length=1)
    why: Literal["died", "paid", "forgave", "lapsed"]
    day: int = Field(ge=0)


class Wed(_Change):
    """A couple wed (family.md, section 6, Q-379): their ``partner`` tie turned ``wed`` (a world's through
    ``tie_changes``), the partner's kin the hero's in-laws; the reducer's partner check holds."""

    type: Literal["wed"] = "wed"
    tie_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    place: str = ""


class MarriageEnded(_Change):
    """A marriage ended (section 6, Q-404) by the hero, the spouse or both: the tie ended (``parted``), or
    ``separated`` where the world's customs say marriages can't end."""

    type: Literal["marriage_ended"] = "marriage_ended"
    tie_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    by: Literal["hero", "them", "both"]
    separated: bool = False


class MarriageAsked(_Change):
    """A spouse's request to end the marriage (section 6), standing from ``day``; ``withdrawn`` clears it."""

    type: Literal["marriage_asked"] = "marriage_asked"
    npc_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    why: str = ""
    withdrawn: bool = False


class HomeSet(_Change):
    """The hero's home (section 7, Q-397): ``{"place", "kind", "holding_id", "settlement", "since"}``, and who keeps
    it (``keeper``: a spouse at home)."""

    type: Literal["home_set"] = "home_set"
    home: dict[str, Any] = Field(min_length=1)


class HelpGiven(_Change):
    """Food or a bed given to the hero by somebody close to them (improvements-after-vesper-9.md, 3): the day it was
    given, kept under who gave it; a bed's is the day its night began."""

    type: Literal["help_given"] = "help_given"
    npc_id: str = Field(min_length=1)
    what: Literal["meal", "bed"]
    day: int = Field(ge=-1)


class HomeLost(_Change):
    """The home lost (section 7): a house seized or sold, a rent lapsed; the residents go by rule."""

    type: Literal["home_lost"] = "home_lost"
    day: int = Field(ge=0)
    why: str = Field(min_length=1)


class HouseholdOwed(_Change):
    """The household's expenses for a week (section 7): ``paid`` from the hero's purse (its ``PurseChanged`` beside
    it), else ``arrears`` in days added. Never a cause for a carer to leave or a child to be taken in."""

    type: Literal["household_owed"] = "household_owed"
    day: int = Field(ge=0)
    amount: int = Field(ge=0)
    paid: bool = True
    days: int = Field(default=7, ge=1)  # the world's week, the days an unpaid one adds to the arrears


class ChildExpected(_Change):
    """A couple expecting (section 8, Q-386): ``{"id", "parents", "day", "due"}``; nothing ends a term early."""

    type: Literal["child_expected"] = "child_expected"
    expecting: dict[str, Any] = Field(min_length=1)


class ChildBorn(_Change):
    """A child born on the due day (section 8): a new person of the world (``person``, their row with ``born``),
    tied ``by: birth`` to both parents (``ties``), their care begun (``care``)."""

    type: Literal["child_born"] = "child_born"
    expecting_id: str = Field(min_length=1)
    person: dict[str, Any] = Field(min_length=1)
    ties: list[dict[str, Any]] = Field(min_length=1)
    care: dict[str, Any] = Field(default_factory=dict)


class LivesSeason(_Change):
    """The world's people's lives (living-world.md, section 4): each settlement's season cursor moved to the absolute
    season index it was processed for, or given as its baseline (``{settlement: index}``)."""

    type: Literal["lives_season"] = "lives_season"
    settlements: dict[str, int] = Field(default_factory=dict)


class LivesExpected(_Change):
    """A world couple expecting (living-world.md, section 4, Q-454), kept apart from the hero's terms:
    ``{"id", "tie", "parents", "settlement", "since", "due"}`` in ``family.lives.expecting``; nothing ends it."""

    type: Literal["lives_expected"] = "lives_expected"
    expecting: dict[str, Any] = Field(min_length=1)


class PersonBorn(_Change):
    """A world child born on its term's due day (living-world.md, section 4): a new person of the world
    (``person:lives:…``, their row with ``born``, never ``in_play``), tied ``by: birth`` to both parents."""

    type: Literal["person_born"] = "person_born"
    expecting_id: str = Field(min_length=1)
    person: dict[str, Any] = Field(min_length=1)
    ties: list[dict[str, Any]] = Field(min_length=1)


class LivesNamed(_Change):
    """A world newborn's name, proposed off the turn by the population writer and checked by family's
    ``lives.fold_name`` (living-world.md, section 4, Q-458): their world row's ``name``, once."""

    type: Literal["lives_named"] = "lives_named"
    npc_id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=60)


class PersonDied(_Change):
    """A person of the world dead of age (later of illness) off the hero's path (living-world.md, section 4, Q-455,
    Q-456): dead, and nowhere from now on. It carries where and on which day, so family's news is dated from them."""

    type: Literal["person_died"] = "person_died"
    harms = True  # no child dies of age (living-world.md, 4)
    npc_id: str = Field(min_length=1)
    cause: Literal["age", "illness", "captivity"] = "age"
    place: str = ""
    day: int = Field(ge=0)
    name: str = ""


class HeroKinMade(_Change):
    """The hero's own kin from the creation wizard (family.md, section 9, Q-393), one graph checked by code and
    committed at launch: new people of the world (``person:hero_kin:<slot>``), their ties (``kin:hero:…``, each through
    the partner check, in order), the hero's band, and the care of a young child among them."""

    type: Literal["hero_kin_made"] = "hero_kin_made"
    people: list[dict[str, Any]] = Field(default_factory=list)  # none where only the hero's band is chosen
    ties: list[dict[str, Any]] = Field(default_factory=list)
    hero: dict[str, Any] = Field(default_factory=dict)
    care: dict[str, Any] = Field(default_factory=dict)


class FamilyScene(_Change):
    """The turn's family scene (family.md, section 8), for the narrator to write from it alone: ``kind`` (``home`` at a
    home rest, ``wedding``), who is there, the committed milestones it may tell (marked told), and what it is about;
    an empty ``scene`` clears last turn's."""

    type: Literal["family_scene"] = "family_scene"
    scene: dict[str, Any] = Field(default_factory=dict)


class ChildNamed(_Change):
    """A child born in play named by the player (family.md, section 8): their world row's ``name``, once."""

    type: Literal["child_named"] = "child_named"
    npc_id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=60)


class CarerSet(_Change):
    """A paid carer for the home's children (section 8, Q-388): a person of the town who agreed, or an unnamed hand
    (``carer:hand:<settlement>``), paid ``wage`` a week, living in ``settlement``; never a resident."""

    type: Literal["carer_set"] = "carer_set"
    carer_id: str = Field(min_length=1)
    carer: dict[str, Any] = Field(min_length=1)


class CarerRemoved(_Change):
    """A paid carer gone from the set (section 8): let go, quit on their 14th unpaid day, or the home moved away."""

    type: Literal["carer_removed"] = "carer_removed"
    carer_id: str = Field(min_length=1)
    why: Literal["let_go", "unpaid", "moved", "died"]
    day: int = Field(ge=0)


class CarerPaid(_Change):
    """A paid carer's week (section 7): ``paid`` (their arrears cleared), else ``days`` added to their own arrears."""

    type: Literal["carer_paid"] = "carer_paid"
    carer_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    amount: int = Field(ge=0)
    paid: bool = True
    days: int = Field(default=7, ge=1)


class Apprenticed(_Change):
    """A youth apprenticed (section 8): to a business of the hero's or a person of the town who agreed."""

    type: Literal["apprenticed"] = "apprenticed"
    npc_id: str = Field(min_length=1)
    master: str = Field(min_length=1)
    day: int = Field(ge=0)


class ExpectingHomeChosen(_Change):
    """Where a child yet to be born will live, chosen by the hero when the couple part (section 8, Q-400):
    ``hero`` or ``partner``."""

    type: Literal["expecting_home_chosen"] = "expecting_home_chosen"
    expecting_id: str = Field(min_length=1)
    home_with: Literal["hero", "partner"]


class StrainCounted(_Change):
    """A spouse's strain (section 6): the days running their trust has been −20 or below; 0 resets it."""

    type: Literal["strain_counted"] = "strain_counted"
    npc_id: str = Field(min_length=1)
    days: int = Field(ge=0)


class StallKept(_Change):
    """A dead seller's stall kept for their child heir (family.md, section 5): run by ``runner``, the child's guardian
    or the grown close kin they live with, as its seller, its takings the child's; ``runner`` "" closes it, its goods
    kept in the child's name."""

    type: Literal["stall_kept"] = "stall_kept"
    provider_id: str = Field(min_length=1)
    heir: str = Field(min_length=1)
    runner: str = ""
    day: int = Field(ge=0)


class MatchMade(_Change):
    """A match (family.md, section 6, Q-382; politics' ``marriage`` move): a ``partner`` tie made ``wed`` at once,
    through the reducer's partner check, with no romance stage; ``polity_id`` the house that gave the spouse."""

    type: Literal["match_made"] = "match_made"
    tie: dict[str, Any]
    polity_id: str = Field(min_length=1)
    day: int = Field(ge=0)


class MatchDeclined(_Change):
    """The hero declined a polity's match (family.md, section 6): no other offer from it for a while."""

    type: Literal["match_declined"] = "match_declined"
    polity_id: str = Field(min_length=1)
    day: int = Field(ge=0)


class RelationCaused(_Change):
    """A cause of a relation between two polities (family.md, section 6, Q-431): a marriage's (the match's tie id)
    or a feud's (``feud:<id>``), set or, as None, removed. The relation's state is read from its causes and
    politics' own standing, ``war`` over ``ally`` over ``rival`` over ``embargo`` over ``peace``."""

    type: Literal["relation_caused"] = "relation_caused"
    key: str = Field(min_length=3)  # ``a|b``, sorted
    cause_id: str = Field(min_length=1)
    cause: dict[str, Any] | None = None  # {state, kind, since}


class CareChanged(_Change):
    """A child's care (section 8, Q-388): ``cared``, ``grace`` (from ``since``) or ``taken_in`` (``by``), with the
    carers counted."""

    type: Literal["care_changed"] = "care_changed"
    npc_id: str = Field(min_length=1)
    care: dict[str, Any] = Field(min_length=1)
    born: dict[str, Any] = Field(default_factory=dict)  # an approximate child's clock start when taken in (Q-403)


class ClosenessChanged(_Change):
    """A child's closeness with a parent or guardian (section 8), 0 to 100, for a ``reason``, once a day a source."""

    type: Literal["closeness_changed"] = "closeness_changed"
    npc_id: str = Field(min_length=1)
    with_id: str = Field(min_length=1)
    delta: int
    reason: str = Field(min_length=1)
    day: int = Field(ge=0)


class MilestoneReached(_Change):
    """A child's milestone, committed by code on its seeded day, then told (section 8)."""

    type: Literal["milestone_reached"] = "milestone_reached"
    npc_id: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    day: int = Field(ge=0)


class EstateSettled(_Change):
    """A dead person's estate to its heir (section 5, Q-401): family names the heir (``estate_heirs_of``), the economy
    executes it, the dead's account's coin moved to the heir's (opened for them where they hold none), held for a
    child until they are adult. ``heir`` "" leaves it to the settlement's treasury (``treasury``)."""

    type: Literal["estate_settled"] = "estate_settled"
    npc_id: str = Field(min_length=1)
    heir: str = ""
    treasury: str = ""
    amount: int = Field(default=0, ge=0)
    day: int = Field(ge=0)
    held: bool = False


# -- talk around the hero (docs/rpg/design/ambient-talk.md, section 8) ---------------------------------------------


class ConversationHeard(_Change):
    """A conversation within the hero's earshot (ambient-talk.md, 3), planned by code: ``plan`` holds its speakers,
    lead, kind, ``about``, each speaker's ``must_say`` and ``may_say``, what the hero ``learns``, its ``gist``, its
    ``pointer`` and ``lead``, and whether it ``gave`` the hero anything. It opens at ``place_id``; ``topic_key`` is
    what it was about, for the place's week of topics. An ambient one counts toward the hour (``last``) and carries
    the place's starvation counts (``passed``); banter's (``banter``) does neither."""

    type: Literal["conversation_heard"] = "conversation_heard"
    conversation_id: str = Field(min_length=1, max_length=200)
    place_id: str = Field(min_length=1)
    minute: int = Field(ge=0)
    plan: dict[str, Any] = Field(default_factory=dict)
    topic_key: str = ""
    passed: dict[str, int] = Field(default_factory=dict)
    banter: bool = False


class ConversationJoined(_Change):
    """The hero joined a conversation (ambient-talk.md, 6): it closes into the talk. ``also_by``: the other speaker
    whose added line passed its check, or none; a companion's is the turn's one member speaker (party.md, 8)."""

    type: Literal["conversation_joined"] = "conversation_joined"
    conversation_id: str = Field(min_length=1, max_length=200)
    also_by: str = ""


class ConversationClosed(_Change):
    """A conversation closed (ambient-talk.md, 5): the hero left its place (``left``), it lapsed after three hours
    (``lapsed``), or banter pushed it out of a place's three (``pushed``)."""

    type: Literal["conversation_closed"] = "conversation_closed"
    conversation_id: str = Field(min_length=1, max_length=200)
    reason: Literal["left", "lapsed", "pushed"] = "lapsed"
