"""The closed vocabulary of campaign state changes (RQ-1.2, roadmap §4.1).

A resolver decides what happens and says it as ``StateChange`` values; the reducer (``reducer.py``) is the only
code that applies them. Every change is a frozen model with a ``type`` tag, so a turn's changes serialize,
replay, and appear in ``TurnOutcome.applied_changes`` as they are. The vocabulary is closed: a mechanic that
needs a new kind of change adds it here, with its reduction, and nowhere else.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from app.apps.rpg.foundation.state.witnesses import shown_journal


class _Change(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PurseChanged(_Change):
    """Coin gained (positive) or spent (negative), in the smallest unit, and the other side of it
    (docs/rpg/design/world-economy.md, section 4): an account of the world's economy (a holder, a market's households,
    a treasury), whose cash moves the other way; or a named source (``mint:<source>``) or sink (``sink:<name>``), or
    ``outside``. ``diff`` marks a change read from a document's difference for display, never reduced into the
    ledger. Every rule that makes one names it."""

    type: Literal["purse_changed"] = "purse_changed"
    delta_copper: int
    reason: str = ""
    counterparty: str = ""
    quest_id: str = ""  # the quest it pays, when it pays one (guilds-and-fixers.md, 10): the broker's cut reads it


class ItemAdded(_Change):
    """Stacks into the pack: onto the stack with the same item id, else a new stack. An instance carries its
    definition's id and its snapshot (``gear``, gear-and-items.md section 10); ``made`` when it is made now (a
    purchase, a drop, a reward), not moved, so a unique is recorded as made."""

    type: Literal["item_added"] = "item_added"
    item_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1)
    category: str = ""
    fields: dict[str, Any] = Field(default_factory=dict)
    definition_id: str = ""
    gear: dict[str, Any] = Field(default_factory=dict)
    made: bool = False


class ItemRemoved(_Change):
    """Taken from the pack's stack (used, sold, given); the stack goes when it is empty."""

    type: Literal["item_removed"] = "item_removed"
    item_id: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1)
    to_npc: str = ""  # whom it was given to, when it was (a quest's ``give`` step; dynamic-quests.md, 8)
    definition_id: str = ""  # what it was made from: a quest's give, a favour and a gift read it (the row may be gone)
    # What was given is worth in copper, all of it, read before the stack goes (conduct-and-character.md, 3): 0 for a
    # thing the world has no definition of, and for a stolen one handed to the one it was taken from.
    worth: int = Field(default=0, ge=0)


class ItemDropped(_Change):
    """From the pack to the ground where the hero stands."""

    type: Literal["item_dropped"] = "item_dropped"
    item_id: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1)
    location_id: str = Field(min_length=1)
    owner: str = ""  # ``hero`` on a floor someone owns: the hero's own, never merged with the owner's (crime-and-law.md, 6)


class ItemPickedUp(_Change):
    """From the ground back into the pack, onto its own stack."""

    type: Literal["item_picked_up"] = "item_picked_up"
    item_id: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1)
    location_id: str = Field(min_length=1)
    owner: str = ""  # which of the floor's rows: the hero's own (``hero``) or the place's (crime-and-law.md, 6)
    new_item_id: str = ""  # a thing stolen from the floor takes its own id, ``<id>!<act_id>``, and ``marks``
    marks: dict[str, Any] = Field(default_factory=dict)


class ItemEquipped(_Change):
    type: Literal["item_equipped"] = "item_equipped"
    slot: str = Field(min_length=1)
    item_id: str = Field(min_length=1)


class ItemUnequipped(_Change):
    type: Literal["item_unequipped"] = "item_unequipped"
    slot: str = Field(min_length=1)


class HpChanged(_Change):
    """The hero's health, kept between 0 and its maximum."""

    type: Literal["hp_changed"] = "hp_changed"
    delta: int


class ExperienceGained(_Change):
    type: Literal["experience_gained"] = "experience_gained"
    amount: int = Field(ge=0)


class SkillProgressed(_Change):
    """A skill's practice as the rules computed it (ability-trees.md, Q-44): practice fills toward the next rank, and
    a full bar marks that rank practised (``practiced``); only points buy a rank (``PointsSpent``)."""

    type: Literal["skill_progressed"] = "skill_progressed"
    skill_id: str = Field(min_length=1)
    level: int = Field(ge=0)
    xp: int = Field(ge=0)
    xp_to_next: int = Field(ge=1)
    practiced: int | None = Field(default=None, ge=0, le=5)  # the ranks whose practice is earned


class LocationChanged(_Change):
    type: Literal["location_changed"] = "location_changed"
    location_id: str = Field(min_length=1)
    location_name: str = ""


class PresenceChanged(_Change):
    """Who is present where the hero is."""

    type: Literal["presence_changed"] = "presence_changed"
    location_id: str = Field(min_length=1)
    present_npc_ids: tuple[str, ...] = ()


class PersonWhereabouts(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    npc_id: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    activity: str = ""


class WhereaboutsChanged(_Change):
    """Where the world's people went as time passed, and what they are doing there (their routines, RQ-2.7)."""

    type: Literal["whereabouts_changed"] = "whereabouts_changed"
    people: tuple[PersonWhereabouts, ...] = Field(min_length=1)


class TimeAdvanced(_Change):
    """The turn's ticks of the campaign clock, and the in-game minutes they took (the world tick moves the clock)."""

    type: Literal["time_advanced"] = "time_advanced"
    ticks: int = Field(default=1, ge=0)
    minutes: int = Field(default=0, ge=0)


class TurnCounted(_Change):
    type: Literal["turn_counted"] = "turn_counted"
    turn_count: int = Field(ge=0)


class TurnPlayed(_Change):
    """One of the hero's turns is over (action-points.md, 7): what cooldowns, the story's pace and encounters count. In a
    fight a command that leaves the hero's turn open, a step on the grid or one the fight refuses, plays none."""

    type: Literal["turn_played"] = "turn_played"
    played_turns: int = Field(ge=0)


class DayBegan(_Change):
    """The world's day ``day`` begins (politics.md, section 10): the changes after it, up to the next, are that day's.
    It guards the day's turn-over: ``runtime_state.day_turned`` is set to ``day``, refused unless it is the next."""

    type: Literal["day_began"] = "day_began"
    day: int = Field(ge=0)


class NeedsChanged(_Change):
    """Hunger, thirst and fatigue, each kept at zero or above."""

    type: Literal["needs_changed"] = "needs_changed"
    hunger: int = 0
    thirst: int = 0
    fatigue: int = 0
    # How the hero ate (belief-and-culture.md, section 6): ``act`` (an item used), ``counter`` (a meal bought and
    # eaten), ``pack`` (a journey's stop). Left out of the dump when none, so every other change reads as before.
    by: Literal["", "act", "counter", "pack"] = Field(default="", exclude_if=lambda by: not by)
    # The goods group of what was eaten or drunk (section 5.1's ``eat:`` and ``drink:`` taboos), left out when none.
    goods: str = Field(default="", exclude_if=lambda goods: not goods)


class MemberNeedsChanged(_Change):
    """A party member's hunger, thirst and fatigue (party.md, 4): their body, carried along the hero's time, eating
    from the hero's pack and resting with them; each kept from 0 to 100. A member never dies of it (Q-168)."""

    type: Literal["member_needs_changed"] = "member_needs_changed"
    npc_id: str = Field(min_length=1)
    hunger: int = 0
    thirst: int = 0
    fatigue: int = 0


class NeedsSet(_Change):
    """Hunger and thirst brought down to at most these (a setback after starving, needs.md); ``None`` leaves one."""

    type: Literal["needs_set"] = "needs_set"
    hunger_at_most: int | None = Field(default=None, ge=0)
    thirst_at_most: int | None = Field(default=None, ge=0)


class BodyClocked(_Change):
    """The body's clocks (needs.md), as they now stand: minutes each need has gone without past critical, minutes it
    has been eased below warning since, and the minutes the hero has been awake."""

    type: Literal["body_clocked"] = "body_clocked"
    deprived: dict[str, int] = Field(default_factory=dict)
    recovering: dict[str, int] = Field(default_factory=dict)
    awake_minutes: int = Field(default=0, ge=0)


class AttributesWorn(_Change):
    """The attribute points going without has worn away, by the need that wore them, as they now stand (needs.md);
    the hero's own ``stats`` are never touched."""

    type: Literal["attributes_worn"] = "attributes_worn"
    worn: dict[str, dict[str, int]] = Field(default_factory=dict)


class MaximumsChanged(_Change):
    """Each pool's factor in hundredths (needs.md: worn Constitution and effects); the reducer sets each pool's most
    from its ``base_max`` by it and holds the current under it."""

    type: Literal["maximums_changed"] = "maximums_changed"
    hp: int = Field(default=100, ge=1)
    stamina: int = Field(default=100, ge=1)
    mana: int = Field(default=100, ge=1)


class EffectGained(_Change):
    """A timed effect on the hero (well fed, sick; needs.md) until ``expires_at`` on the campaign clock; one of a kind,
    so gaining one again replaces it."""

    type: Literal["effect_gained"] = "effect_gained"
    kind: str = Field(min_length=1)
    expires_at: int = Field(ge=0)
    amount: int = Field(default=0, ge=0, le=50)  # a boost's (gear-and-items.md section 8); 0 for needs.md's effects


class EffectEnded(_Change):
    """A timed effect over: its time ran out, or a better one replaced it."""

    type: Literal["effect_ended"] = "effect_ended"
    kind: str = Field(min_length=1)


class Foraged(_Change):
    """A search of a place for food or water (needs.md), counted for the day it was made, found or not."""

    type: Literal["foraged"] = "foraged"
    location_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    kind: Literal["food", "water", "materials"]  # materials: gathered at a site (world-economy.md, 13)


class WaterskinChanged(_Change):
    """The water the hero carries, as it now stands: draughts, and whether it is clean (needs.md)."""

    type: Literal["waterskin_changed"] = "waterskin_changed"
    draughts: int = Field(ge=0)
    quality: Literal["clean", "foul"] = "clean"


# A quest's statuses (dynamic-quests.md): ``held`` a story quest made but not yet offered, ``inactive`` set aside by
# the player (the world keeps running), ``awaiting_chapter`` a story waiting for its next chapter, ``abandoned`` given
# up after taking it on, ``expired`` an offer that lapsed.
QuestStatus = Literal["held", "available", "active", "inactive", "awaiting_chapter", "completed", "failed",
                      "abandoned", "expired"]
QUEST_STATUSES: tuple[str, ...] = get_args(QuestStatus)
QUEST_TAKEN = frozenset({"active", "inactive", "awaiting_chapter"})  # taken on and not yet ended
QUEST_ENDED = frozenset({"completed", "failed", "abandoned", "expired"})


class QuestStatusChanged(_Change):
    type: Literal["quest_status_changed"] = "quest_status_changed"
    quest_id: str = Field(min_length=1)
    status: QuestStatus
    by_log: bool = False  # the player's own management of the quest log, not an event of the story
    # Why it ended, where the hero answers for it (conduct-and-character.md, 3): its time ran out, or they gave it up.
    cause: Literal["", "time", "given_up"] = ""
    # How the hero went when they took it up before its giver (stealth-and-intrigue.md, 16): ``look`` is ``hero`` for
    # their bare face under their own name, which takes an older look off the row.
    look: dict[str, str] = Field(default_factory=dict)


class QuestArchived(_Change):
    """An ended quest moved out of the quest log, or back (dynamic-quests.md, 7); nothing changes in the world."""

    type: Literal["quest_archived"] = "quest_archived"
    quest_id: str = Field(min_length=1)
    archived: bool = True


class QuestPlaceReached(_Change):
    type: Literal["quest_place_reached"] = "quest_place_reached"
    quest_id: str = Field(min_length=1)
    location_id: str = Field(min_length=1)


class CompanionJoined(_Change):
    """Someone joins the party (party.md, 1): as a ``companion`` or a ``hireling`` at ``wage`` copper a day, for a
    quest (``joined_for``) or for themselves, at the campaign minute ``joined_at``; ``limit``: the party's size, which
    the reducer holds the party to (from the rule that decided the join, the one source)."""

    type: Literal["companion_joined"] = "companion_joined"
    npc_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    role: str = "companion"
    kind: Literal["companion", "hireling"] = "companion"
    wage: int = Field(default=0, ge=0)  # copper a day; a hireling's only
    joined_for: str = ""  # a quest id: a story recruit's (party.md, 1)
    joined_at: int = Field(default=0, ge=0)
    limit: int = Field(default=3, ge=1)
    max_hp: int = Field(default=100, ge=1)  # their health, from their calling and level (party.md, 4), full
    level: int = Field(default=1, ge=1)  # the hero's less one (party.md, 5)


class CompanionLeft(_Change):
    """A member leaves (party.md, 6) for ``reason``, going home to ``home_id`` (their routine's place, or where they
    joined)."""

    type: Literal["companion_left"] = "companion_left"
    npc_id: str = Field(min_length=1)
    reason: Literal["dismissed", "bond", "unpaid", "breaking_deed", "story_done", "their_story", "rival", "heartbreak",
                    "died"] = "dismissed"
    home_id: str = ""


class CompanionPaid(_Change):
    """A hireling's wage for a day, paid at its start (party.md, 1 and 4); the coin is the purse's own change."""

    type: Literal["companion_paid"] = "companion_paid"
    npc_id: str = Field(min_length=1)
    copper: int = Field(ge=0)
    day: int = Field(ge=0)


class CompanionWageMissed(_Change):
    """A hireling's wage the purse could not cover at a day's start: the first is a warning, the second they leave
    over (party.md, 6, ``unpaid``)."""

    type: Literal["companion_wage_missed"] = "companion_wage_missed"
    npc_id: str = Field(min_length=1)
    day: int = Field(ge=0)


class CompanionFlagged(_Change):
    """A member's bond flags (party.md, 2): ``warned_at``, the turn they warned the hero (set; ``unwarned`` clears it,
    back at ease); ``offer_made``, a hireling's offer to stay without pay (made, or withdrawn below friend). A field
    left at None stays as it was."""

    type: Literal["companion_flagged"] = "companion_flagged"
    npc_id: str = Field(min_length=1)
    warned_at: int | None = Field(default=None, ge=1)
    unwarned: bool = False
    offer_made: bool | None = None


class PairRegardChanged(_Change):
    """What two members now make of each other (party.md, 8): their pair's regard, -50 to 50, after a deed they
    judged alike or apart; ``first`` and ``second`` in order."""

    type: Literal["pair_regard_changed"] = "pair_regard_changed"
    first: str = Field(min_length=1)
    second: str = Field(min_length=1)
    regard: int = Field(ge=-50, le=50)
    delta: int = 0
    deed: str = ""  # a deed that moved them apart is kept as the pair's last split, for their banter


class UltimatumOpened(_Change):
    """ "Her or me" (party.md, 8): ``npc_id`` tells the hero to choose between them and ``rival_id``, until the next
    rest."""

    type: Literal["ultimatum_opened"] = "ultimatum_opened"
    npc_id: str = Field(min_length=1)
    rival_id: str = Field(min_length=1)
    deed: str = ""
    opened_at: int = 0


class UltimatumAnswered(_Change):
    """The ultimatum closed: who the hero kept ("" for none: refused, or it lapsed) and who leaves ("" when it closed
    because one of them had already gone). The leaving itself is its own ``CompanionLeft``."""

    type: Literal["ultimatum_answered"] = "ultimatum_answered"
    kept: str = ""
    leaving: str = ""


class PartyReacted(_Change):
    """The turn's one member who speaks (party.md, 2 and 8): a reaction to a deed (who, to what, approving or not), or
    an interjection (``about``: what gives them cause, as the narrator is told it; ``remarked``: the cause's key, kept
    on their row so it is spoken of once); ``npc_id`` empty clears the last turn's. The narration may quote only this
    member of the party this turn."""

    type: Literal["party_reacted"] = "party_reacted"
    npc_id: str = ""
    deed: str = ""
    approves: bool = False
    about: str = ""
    remarked: str = ""
    with_id: str = ""  # banter: the second member talking, with ``npc_id`` (party.md, 8)
    scene: str = ""  # a romance scene between the hero and ``npc_id``, at this stage (party.md, 10)


class PersonFinished(_Change):
    """A person who had yielded, killed by the hero when the player asked for it in words (party.md, 2, Q-182): they
    are dead, and nowhere from now on (``routines.whereabouts``)."""

    type: Literal["person_finished"] = "person_finished"
    npc_id: str = Field(min_length=1)
    name: str = ""


class YieldedSettled(_Change):
    """What became of a person who yielded in the fight just won (Q-182): finished, or let go (the default, when a
    later turn does anything else). Kept on the fight's record, so each is settled once. ``chosen``: let go by the
    player's own card, not by walking on (conduct-and-character.md, 3)."""

    type: Literal["yielded_settled"] = "yielded_settled"
    npc_id: str = Field(min_length=1)
    finished: bool = False
    chosen: bool = False
    look: dict[str, str] = Field(default_factory=dict)  # how the hero went: a guise and the name given in it


class CompanionKindChanged(_Change):
    """A hireling who stays without pay, as a companion (party.md, 2: the offer, accepted)."""

    type: Literal["companion_kind_changed"] = "companion_kind_changed"
    npc_id: str = Field(min_length=1)
    kind: Literal["companion", "hireling"] = "companion"


class CompanionOrdered(_Change):
    """A standing order a companion keeps until given another: keep watch, stay here, follow. ``stay`` with a
    ``waiting_at`` leaves them waiting there from ``since`` (campaign minutes), outside the party's active count
    (party.md, 3). ``guard`` with a ``target`` guards that one of the party (none: the hero); ``strike`` names the
    foe for their next blow, one turn, and keeps their standing order (an empty target clears it). ``power`` does the
    same with one of their powers (powers.md, 8): on their next turn they use it, on the target when one was named (no
    power clears it)."""

    type: Literal["companion_ordered"] = "companion_ordered"
    npc_id: str = Field(min_length=1)
    order: str = Field(min_length=1)
    stance: str = ""
    waiting_at: str = ""
    since: int = Field(default=0, ge=0)
    target: str = ""
    power: str = ""


class MemberPowerUsed(_Change):
    """A member's power used outside a fight (powers.md, 8): theirs again at ``back_at``, in minutes of the campaign.
    ``turned``: it turned on them, in a fight, and until then is gone in one too (9)."""

    type: Literal["member_power_used"] = "member_power_used"
    npc_id: str = Field(min_length=1)
    ability_id: str = Field(min_length=1)
    back_at: int = Field(ge=1)
    turned: bool = False


class CompanionLevelled(_Change):
    """A member's level follows the hero's (party.md, 5): their new ``level`` and most health; what they have of it
    rises by as much as the most did."""

    type: Literal["companion_levelled"] = "companion_levelled"
    npc_id: str = Field(min_length=1)
    level: int = Field(ge=1)
    max_hp: int = Field(ge=1)


class CompanionPicked(_Change):
    """A member's pick on their companion path (party.md, 5) at a path level they have reached: +1 to hit, +2 most
    health (what they have rises with it, unless they are down) or +1 on the checks they help with. Or a power of the
    world's tree (``power:<ability id>``; powers.md, 8), with its row as the tree wrote it in ``power``. ``by`` "them"
    is a pick they made themselves, and from then on they choose their own."""

    type: Literal["companion_picked"] = "companion_picked"
    npc_id: str = Field(min_length=1)
    level: int = Field(ge=1)
    pick: str = Field(pattern=r"^(hit|health|check|power:.+)$")
    by: Literal["player", "them"] = "player"
    power: dict[str, Any] = Field(default_factory=dict)


class CompanionEquipped(_Change):
    """One of a carried thing handed to a member to wear or wield (party.md, 5): it leaves the pack for their
    ``slot``, marked the hero's (``owner``). What the slot held goes back to the pack if it was the hero's, else
    stays with them, put away. Not a gift: no gift memory and no bond."""

    type: Literal["companion_equipped"] = "companion_equipped"
    npc_id: str = Field(min_length=1)
    item_id: str = Field(min_length=1)
    slot: Literal["weapon", "armour", "trinket"]


class CompanionGearReturned(_Change):
    """What a member wears in ``slot`` taken back: the hero's goes back into the pack (party.md, 5)."""

    type: Literal["companion_gear_returned"] = "companion_gear_returned"
    npc_id: str = Field(min_length=1)
    slot: Literal["weapon", "armour", "trinket"]


class EncounterSpotted(_Change):
    """What a member scouting ahead spotted waiting where the hero has come (party.md, 3), before it started: a road
    creature (``foe``) or a wayside card (``card_id``), named ``what``, seen at the campaign minute ``at`` after a road
    of ``minutes``. An empty ``place`` clears it (met, gone around, or moved on)."""

    type: Literal["encounter_spotted"] = "encounter_spotted"
    place: str = ""
    foe: str = ""
    card_id: str = ""
    what: str = ""
    minutes: int = Field(default=0, ge=0)
    at: int = Field(default=0, ge=0)
    came_from: str = ""  # where the journey set out: going back there leaves it behind


class CompanionDied(_Change):
    """A member down when a fight ended, dead of it (party.md, 4, Q-183): the ``mortal_wound`` roll, only where
    companions can die. They leave the party as one who leaves does (what the hero lent comes back to the pack) and
    are dead in the world, nowhere from now on."""

    type: Literal["companion_died"] = "companion_died"
    npc_id: str = Field(min_length=1)
    name: str = ""


class CompanionReturned(_Change):
    """A member who was waiting comes with the hero again (party.md, 3), within the active ``limit`` the rule read."""

    type: Literal["companion_returned"] = "companion_returned"
    npc_id: str = Field(min_length=1)
    limit: int = Field(ge=1)


class SmallTalkMark(BaseModel):
    """That an exchange was small talk the hero joined, nothing in it established (npc-chatter.md, 6): the world's
    entries the answer named by chance, those the overheard lines truly spoke of, and those its plan held."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    named: tuple[str, ...] = ()
    real: tuple[str, ...] = ()
    held: tuple[str, ...] = ()


class DialogueExchanged(_Change):
    """What was said between the hero and someone, kept for the conversation's continuity; they are now the one the
    hero is talking to."""

    type: Literal["dialogue_exchanged"] = "dialogue_exchanged"
    npc_id: str = Field(min_length=1)
    name: str = ""
    player_line: str = ""
    npc_line: str = ""
    step: str = ""  # the quest step the line answers, as the reading proposed and the plan accepted (EV-3)
    manner: str = ""  # how the hero said it, the reading's label when it is one of MANNERS (party.md, 10: a flirt)
    small_talk: SmallTalkMark | None = None
    present: tuple[str, ...] = ()  # who was there and awake to hear it (conduct-and-character.md, step 1b)
    look: dict[str, str] = Field(default_factory=dict)  # how the hero went: a guise and the name given in it

    def reported(self) -> "DialogueExchanged":
        """As the turn's outcome tells it: a mark's entries are people and places the hero has never heard of, and who
        else heard it is no news for the player."""
        return self.model_copy(update={"present": (), **({"small_talk": SmallTalkMark()} if self.small_talk is not None
                                                         else {})})


class ResourcesChanged(_Change):
    """The hero's stamina and mana spent (an ability) or restored (a rest), within their pools."""

    type: Literal["resources_changed"] = "resources_changed"
    stamina: int = 0
    mana: int = 0
    reason: str = ""


class AbilityUsed(_Change):
    """An ability of the hero's used: ready again from ``ready_at_turn`` (its cooldown, in the hero's turns)."""

    type: Literal["ability_used"] = "ability_used"
    ability_id: str = Field(min_length=1)
    name: str = ""
    ready_at_turn: int = Field(ge=0)
    # One whose uses are counted (powers.md, 3): how many are gone, until which minute or in which fight.
    gone: int = Field(default=0, ge=0)
    until: int | str = ""


class DeviceUsed(_Change):
    """One use of a device, a thing with so many a day (powers.md, 3): how many are ``gone`` until ``back_at``. It is the
    hero's, or ``npc_id``'s own."""

    type: Literal["device_used"] = "device_used"
    item_id: str = Field(min_length=1)
    npc_id: str = ""
    name: str = ""
    gone: int = Field(ge=1)
    back_at: int = Field(ge=1)


class PowerFound(_Change):
    """The party found a power that has to be found (powers.md, 9): one finding is enough for all of them, and a respec
    doesn't take it back."""

    type: Literal["power_found"] = "power_found"
    ability_id: str = Field(min_length=1)
    at: int = Field(ge=0)


class TrailChanged(_Change):
    """What an owner has on whoever used a power in their places (powers.md, 9): the uses that still count, each with its
    minute, its place and the act it was, if one. ``learned_at``: they know now who it was, and the uses are cleared."""

    type: Literal["trail_changed"] = "trail_changed"
    user_id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    entries: list[dict[str, Any]] = Field(default_factory=list)
    learned_at: int | None = None


class PowerLawTold(_Change):
    """The hero knows of a law against a source (powers.md, 9), by the place of the watch's row that forbids it."""

    type: Literal["power_law_told"] = "power_law_told"
    place_id: str = Field(min_length=1)
    source: str = Field(min_length=1)
    at: int = Field(ge=0)


class WardOpened(_Change):
    """A place's ward gave way to a power (powers.md, 10): it bars or sees nothing until a minute of the campaign."""

    type: Literal["ward_opened"] = "ward_opened"
    ward_id: str = Field(min_length=1)
    place_id: str = Field(min_length=1)
    until: int = Field(ge=1)


class WorkingDone(_Change):
    """A power worked over hours and paid for (powers.md, 10): on what, and in which band its check fell. ``camp_until``:
    the camp the hero makes at ``place_id`` is warded until that dawn. ``ward_told``: the ward it failed on, whose owner
    knows of that now."""

    type: Literal["working_done"] = "working_done"
    ability_id: str = Field(min_length=1)
    name: str = ""
    working: Literal["ward", "seek", "open", "mend"]
    target_id: str = ""
    band: Literal["strong", "success", "cost", "failure"]
    place_id: str = ""
    at: int = Field(ge=0)
    camp_until: int | None = None
    ward_told: str = ""


# Why a held or readied ability ended (edge-reactions-and-sustain.md, 4.4): each start has exactly one end.
EndedBy = Literal["let_go", "replaced", "stunned", "downed", "heavy_blow", "fight_over", "rested", "ran_out", "spent",
                  "silenced", "shock"]


class AbilityHeld(_Change):
    """An ability of the hero's begun to be held (sustained), or readied for the next check ``on`` names: what it
    ``helps`` (each check kind or kind of blow), from and until which minute of the campaign's clock, and for a
    sustained one the cooldown that begins when it ends."""

    type: Literal["ability_held"] = "ability_held"
    ability_id: str = Field(min_length=1)
    name: str = ""
    on: str = ""  # a readied one's check; empty for the one sustained
    helps: dict[str, int] = Field(min_length=1)
    started_at: int = Field(ge=0)
    ends_at: int = Field(ge=0)
    cooldown: int = Field(default=0, ge=0)
    power: bool = False  # it is a power (powers.md), which silence ends


class AbilityEnded(_Change):
    """A held or readied ability over, and why; a sustained one's cooldown begins."""

    type: Literal["ability_ended"] = "ability_ended"
    ability_id: str = Field(min_length=1)
    name: str = ""
    on: str = ""
    cause: EndedBy
    helped: str = ""  # the check a readied one was spent on
    minutes: int = Field(default=0, ge=0)  # how long it ran
    counted: bool = False  # it ended outside a turn, or after its own was counted: that turn is not waited again


class HotbarChanged(_Change):
    """A hotbar slot set to one of the hero's abilities, or cleared (``ability_id`` empty): the play screen's."""

    type: Literal["hotbar_changed"] = "hotbar_changed"
    slot: str = Field(pattern=r"^([1-9]|10)$")
    ability_id: str = ""


class MapStateProjected(_Change):
    """The world map the play screen shows, projected from where the hero stands (``map_world_integration``): the
    sheet's map state, and its place on the sheet."""

    type: Literal["map_state_projected"] = "map_state_projected"
    map_state: dict[str, Any]
    location_id: str = Field(min_length=1)


class InteractionRecorded(_Change):
    """The turn's interaction on the campaign's timeline (its bookkeeping, roadmap §4.1 step 9): the event appended
    (the timeline keeps the last 50), the sequence and state revision it carries the campaign's, the recent
    interactions the last 12, and the event the last interaction."""

    type: Literal["interaction_recorded"] = "interaction_recorded"
    event: dict[str, Any]


class InteractionsReplayed(_Change):
    """Interactions the campaign's event log holds, merged into its timeline on load (one per interaction id, in
    sequence order, the last 50 kept); the sequence and revision never go back."""

    type: Literal["interactions_replayed"] = "interactions_replayed"
    events: list[dict[str, Any]]


class LifecycleRecorded(_Change):
    """An interaction's lifecycle (resolved, narrated): kept by its id (the last 64), its turn's interaction by the
    turn id, and the interaction's timeline event carrying it."""

    type: Literal["lifecycle_recorded"] = "lifecycle_recorded"
    interaction_id: str = Field(min_length=1)
    turn_id: str = ""
    lifecycle: dict[str, Any]


class InteractionPresented(_Change):
    """How a recent interaction is presented (the narrative engine's canonical projection): ``fields`` set on the
    recent interaction of ``turn_id`` or ``response_id``, else on the latest."""

    type: Literal["interaction_presented"] = "interaction_presented"
    turn_id: str = ""
    response_id: str = ""
    fields: dict[str, Any]


class QuestStepCompleted(_Change):
    """A stage of a quest of steps done (quests.md): the quest now stands at ``stage``, the way it was done (the
    branch, when the stage had more than one), and what it asks next."""

    type: Literal["quest_step_completed"] = "quest_step_completed"
    quest_id: str = Field(min_length=1)
    stage: int = Field(ge=1)
    step_id: str = ""
    branch: int | None = None
    next_objective: str = ""


class QuestProgressed(_Change):
    """A quest's running tallies (the creatures of a "defeat" step felled so far)."""

    type: Literal["quest_progressed"] = "quest_progressed"
    quest_id: str = Field(min_length=1)
    counts: dict[str, int] = Field(default_factory=dict)


class RevisionRestored(_Change):
    """The game as it stood at an earlier revision, restored as a new revision (rewind.md): the sheet, the simulation
    and the game's runtime sections are the earlier document's; the campaign's bookkeeping (its revision, its
    interactions and narrations) goes on, so history is never rewritten."""

    type: Literal["revision_restored"] = "revision_restored"
    source_revision: int = Field(ge=0)
    document: dict[str, Any]


class PointsSpent(_Change):
    """Points spent on the hero's growth (ability-trees.md): a skill's next rank, an ability, or +1 to an attribute.
    The rules decided it may be bought; ``points`` is what it costs, and the pools' gains what it adds (a rank that
    widens a pool, an attribute that counts for the levels already gained)."""

    type: Literal["points_spent"] = "points_spent"
    kind: Literal["skill", "ability", "attribute"]
    points: int = Field(ge=1)
    skill_id: str = ""
    rank: int = Field(default=0, ge=0, le=5)  # the skill's rank bought
    ability_id: str = ""
    attribute: str = ""
    value: int = 0  # the attribute's new score
    max_hp_gain: int = Field(default=0, ge=0)
    max_stamina_gain: int = Field(default=0, ge=0)
    max_mana_gain: int = Field(default=0, ge=0)


class PointsRefunded(_Change):
    """A respec (ability-trees.md): every point spent comes back, the skills fall to the path's free ranks (their
    practice kept), the bought abilities are forgotten and off the hotbar, the attributes back to their scores
    before, and the pools lose what those gave."""

    type: Literal["points_refunded"] = "points_refunded"
    points: int = Field(ge=0)
    skills: dict[str, int] = Field(default_factory=dict)  # each skill's rank after
    abilities: tuple[str, ...] = ()  # forgotten
    attributes: dict[str, int] = Field(default_factory=dict)  # each raised attribute's score after
    max_hp_loss: int = Field(default=0, ge=0)
    max_stamina_loss: int = Field(default=0, ge=0)
    max_mana_loss: int = Field(default=0, ge=0)


class AugmentInstalled(_Change):
    """An augment installed in the hero by a person of the world's installer kind (its item is taken from the pack
    by the item change that goes with it)."""

    type: Literal["augment_installed"] = "augment_installed"
    augment_id: str = Field(min_length=1)
    points: int = Field(default=0, ge=0, le=1)  # what it adds to the hero's turn in a fight (action-points.md, 2)


class AugmentRemoved(_Change):
    """An augment taken out (its item goes back to the pack by the item change that goes with it)."""

    type: Literal["augment_removed"] = "augment_removed"
    augment_id: str = Field(min_length=1)


class CheckResolved(_Change):
    """A check outside a fight (checks.md): the roll against the difficulty, and its band."""

    type: Literal["check_resolved"] = "check_resolved"
    kind: str = Field(min_length=1)
    target_id: str = ""
    location_id: str = ""
    natural: int = Field(ge=1, le=20)
    bonus: int = 0
    total: int = 0
    difficulty: int = 0
    margin: int = 0
    band: Literal["strong", "success", "cost", "failure"]
    skill: str = ""
    minute: int = 0  # on the campaign clock: a haggle holds for its day (economy.md)
    # Aimed at what a person asks (real-people.md, 2): the ask it meets, or, with no ask yet, the subject whose ask
    # the check makes and resolves against on the same turn.
    ask_id: str = ""
    subject: str = ""
    # Rolled twice (edge-reactions-and-sustain.md, 2.1): which edge it had, and the die not kept; unset for one die.
    edge: Literal["", "advantage", "disadvantage"] = ""
    other: int | None = None


class RegardChanged(_Change):
    """How far someone trusts the hero moved (an attack, seen or suffered), from -100 to 100. A member's move for a deed
    they saw names the deed and the leaning that judged it (party.md, 2); the reducer keeps the last moves on the
    relation row, for the party tab to say why."""

    type: Literal["regard_changed"] = "regard_changed"
    npc_id: str = Field(min_length=1)
    name: str = ""
    delta: int
    reason: str = ""
    deed: str = ""
    leaning: str = ""
    # With reason ``attacked``: they were left standing in the hero's last fight, neither beaten nor yielded
    # (conduct-and-character.md, 3), so striking first at them was no attack on someone harmless.
    danger: bool = False
    # Of whom they take the hero for (stealth-and-intrigue.md, 7): the ``look`` and ``name`` whose trust moves in place
    # of the hero's, and the look's ``words``, to say it by. ``held``: they know better, and keep back what it does to
    # their trust in the hero. The turn's report says neither.
    guise: dict[str, str] = Field(default_factory=dict)
    held: bool = False


RomanceStage = Literal["none", "interested", "courting", "together", "committed"]


class AffectionChanged(_Change):
    """How drawn someone is to the hero moved (party.md, 10), 0 to 100, beside their trust and apart from it, for a
    ``reason`` (its source, which the day's caps count): kept on the relation row with the romance's last moves."""

    type: Literal["affection_changed"] = "affection_changed"
    npc_id: str = Field(min_length=1)
    name: str = ""
    delta: int = Field(ge=-100, le=100)
    reason: str = Field(min_length=1, max_length=80)
    day: int = Field(ge=0)


class RomanceStageChanged(_Change):
    """A romance with the hero moved to a stage (party.md, 10), only ever by code."""

    type: Literal["romance_stage_changed"] = "romance_stage_changed"
    npc_id: str = Field(min_length=1)
    name: str = ""
    stage: RomanceStage
    day: int = Field(ge=0)


class RomanceScene(_Change):
    """A romance scene between the hero and ``npc_id`` at camp, for ``stage`` (party.md, 10): had once a stage."""

    type: Literal["romance_scene"] = "romance_scene"
    npc_id: str = Field(min_length=1)
    name: str = ""
    stage: RomanceStage
    day: int = Field(ge=0)


class RomanceEnded(_Change):
    """A romance with the hero ended (party.md, 10, Q-180), by the hero or by them, for a ``reason``: the stage goes
    back to none, and it cannot start again until ``until`` (a day)."""

    type: Literal["romance_ended"] = "romance_ended"
    npc_id: str = Field(min_length=1)
    name: str = ""
    by: Literal["hero", "them"]
    reason: str = Field(min_length=1, max_length=80)
    day: int = Field(ge=0)
    until: int = Field(ge=0)


class HeroNameHeard(_Change):
    """These people have heard the hero's name: said to them or where they could hear it (Q-128). From now on they
    know it, and speak to the hero by it."""

    type: Literal["hero_name_heard"] = "hero_name_heard"
    npc_ids: tuple[str, ...] = Field(min_length=1)


class KnowledgeShared(_Change):
    """Something a person knows, now known to the hero."""

    type: Literal["knowledge_shared"] = "knowledge_shared"
    npc_id: str = Field(min_length=1)
    fact_id: str = Field(min_length=1)
    overheard: bool = False  # heard from hiding: this person never told the hero (stealth-and-intrigue.md, 12)


# A group's standing with the hero, in words: the band's lower bound, highest first (EV-1, question 2).
STANDING_BANDS = ((50, "trusted"), (20, "respected"), (-19, "neutral"), (-49, "wary"), (-100, "hostile"))


def standing_band(value: int) -> str:
    return next(band for floor, band in STANDING_BANDS if value >= floor)


# How the hero knows an entry, weakest first: a stronger kind replaces a weaker one, never the reverse (EV-1).
KNOWING_RANK = {"": 0, "heard_of": 1, "met": 2, "visited": 2}


class EntryMet(_Change):
    """An entry of the world the hero now knows (evolution roadmap EV-1): a person or creature met, a place
    visited, a thing held, a quest or group heard of. A stronger kind replaces a weaker one, never the reverse."""

    type: Literal["entry_met"] = "entry_met"
    entry_id: str = Field(min_length=1)
    kind: Literal["heard_of", "met", "visited"] = "met"
    source: str = ""


class FactSet(_Change):
    """A world fact's value (EV-1, ``rules/consequences.py``): what a decision, an ending or an outcome left
    behind. ``known``: the hero saw it happen."""

    type: Literal["fact_set"] = "fact_set"
    fact_id: str = Field(min_length=1)
    value: str | int | bool
    source: str = ""
    known: bool = True
    told: str = ""  # the author's line for it, which "What has changed" shows while the hero knows it
    because: str = ""  # its cause, for the hero's own journal (delayed-consequences.md, section 3)
    order: int | None = None  # only a landing gives one, its deed's; else the reducer takes the next


class FactClaimed(_Change):
    """A write of the value a fact holds already (delayed-consequences.md, section 3): a newer deed about it, which
    changes nothing in the world. It may teach the hero (``known``), and gives ``told`` and ``because`` to a fact
    that has no line. ``rules/later.py`` makes it."""

    type: Literal["fact_claimed"] = "fact_claimed"
    fact_id: str = Field(min_length=1)
    value: str | int | bool
    source: str = ""
    known: bool = False
    told: str = ""
    because: str = ""
    order: int | None = None


class LaterFactSet(_Change):
    """A fact that comes on a later day (delayed-consequences.md): the row waits in ``later_facts`` until ``due``,
    with the order of the deed that wrote it, which the reducer gives. ``told_at``: ``"hero"``, or the places it is
    told at; nothing for a ``silent`` row. An id is made once in a campaign. The game master's row has none here: the
    reducer names it by its order (section 6)."""

    type: Literal["later_fact_set"] = "later_fact_set"
    row_id: str = ""
    source: str = Field(min_length=1)
    fact_id: str = Field(min_length=1)
    value: str | int | bool
    due: int = Field(ge=0)
    told: str = ""
    because: str = ""
    told_at: Literal["hero"] | list[str] = Field(default_factory=list)
    silent: bool = False
    unless: dict[str, Any] = Field(default_factory=dict)
    needs_alive: str = ""


class LaterFactSettled(_Change):
    """A waiting fact's day came: it ``landed``, only ``claimed`` a value that held, or was ``dropped``, and why."""

    type: Literal["later_fact_settled"] = "later_fact_settled"
    row_id: str = Field(min_length=1)
    outcome: Literal["landed", "claimed", "dropped"]
    reason: str = ""
    day: int = Field(default=0, ge=0)


class DeedCounted(_Change):
    """A deed of the hero's counted for a consequence the world's author hung on it (delayed-consequences.md, 5):
    ``source`` is that entry's address (``deed:<id>``), which counts once in a campaign; ``npc_id`` whom it was done to."""

    type: Literal["deed_counted"] = "deed_counted"
    source: str = Field(min_length=1)
    deed: str = Field(min_length=1)
    npc_id: str = ""


class FactLearned(_Change):
    """The hero comes to know a fact, by seeing it or being told. ``word_id``: the word that told it, which teaches
    what it tells and no more; without one they learn what is so."""

    type: Literal["fact_learned"] = "fact_learned"
    fact_id: str = Field(min_length=1)
    source: str = ""
    word_id: str = ""


class StandingChanged(_Change):
    """A group's standing with the hero moved, from -100 to 100."""

    type: Literal["standing_changed"] = "standing_changed"
    group_id: str = Field(min_length=1)
    delta: int
    source: str = ""


class QuestOffered(_Change):
    """A quest put to the hero by someone; it names who offered it. A quest the log does not have yet (a side quest
    a pressure raised, quests.md) comes with its row."""

    type: Literal["quest_offered"] = "quest_offered"
    quest_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    quest: dict[str, Any] = Field(default_factory=dict)
    # An author's story is paid at the hero's level when it is offered (director-quests.md); not private.
    reward: dict[str, Any] = Field(default_factory=dict)
    look: dict[str, str] = Field(default_factory=dict)  # how the hero went: a guise and the name given in it


class CombatStarted(_Change):
    """A fight begins, with each participant's health."""

    type: Literal["combat_started"] = "combat_started"
    combat_id: str = ""
    participants: dict[str, int] = Field(default_factory=dict)


class CombatantHpChanged(_Change):
    type: Literal["combatant_hp_changed"] = "combatant_hp_changed"
    actor_id: str = Field(min_length=1)
    delta: int


class DirectionTracked(_Change):
    """The game master's bookkeeping (EV-0): the turn of the last meaningful event; and, for one of its own events,
    the day it is counted against (``day``) and the scene a complication was had in. And the story's pace
    (``direction.pace_tracked``): the run of turns in which play stood still, and the last peak's turn and kind; each
    of the three set replaces what is kept, and each left ``None`` keeps it."""

    type: Literal["direction_tracked"] = "direction_tracked"
    last_event_turn: int = Field(ge=0)
    day: int | None = Field(default=None, ge=0)
    complication_scene: str = ""
    idle_run: int | None = Field(default=None, ge=0)
    last_peak_turn: int | None = Field(default=None, ge=0)
    last_peak_kind: Literal["fight", "quest", "story"] | None = None


class PreferenceNoted(_Change):
    """A wish of the player's for the story (EV-0's panel): its kind and value; the latest of a kind stands."""

    type: Literal["preference_noted"] = "preference_noted"
    kind: Literal["pace", "danger", "tone", "focus"]
    value: str = Field(min_length=1, max_length=120)


class DirectionGiven(_Change):
    """A direction the player gave the game master, in their own words (game-master-directions.md): it stands until
    the game master fulfils it or the player withdraws it."""

    type: Literal["direction_given"] = "direction_given"
    direction_id: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=300)
    turn: int = Field(ge=0)


class DirectionWithdrawn(_Change):
    """A standing direction the player took back."""

    type: Literal["direction_withdrawn"] = "direction_withdrawn"
    direction_id: str = Field(min_length=1, max_length=80)


class DirectionAnswered(_Change):
    """What came of a direction when the game master's proposals folded in: ``taken_up`` (it still stands),
    ``done`` (fulfilled: it no longer stands), or ``could_not`` with the reason (it still stands)."""

    type: Literal["direction_answered"] = "direction_answered"
    direction_id: str = Field(min_length=1, max_length=80)
    status: Literal["taken_up", "done", "could_not"]
    turn: int = Field(ge=0)
    reason: str = Field(default="", max_length=300)


class SettingsChanged(_Change):
    """The campaign's settings the player changed (settings.md, ``rules/settings.py``): each one's new value; the
    others stand."""

    type: Literal["settings_changed"] = "settings_changed"
    settings: dict[str, str] = Field(min_length=1)


class BeatAdvanced(_Change):
    """A person takes the next step toward a goal (EV-4, ``rules/routines.py``): the beat reached, and, when it moves
    them, where they keep to now (``location_id`` empty and ``gone``: they have left)."""

    type: Literal["beat_advanced"] = "beat_advanced"
    person_id: str = Field(min_length=1)
    goal_id: str = Field(min_length=1)
    beat: str = Field(min_length=1)
    location_id: str = ""
    activity: str = ""
    gone: bool = False
    source: str = ""
    at_minute: int | None = Field(default=None, ge=0)  # when it happened (the day it was rolled for); else now


class RumourSpread(_Change):
    """Word the people of a place come to know and will tell (EV-4, ``rules/rumours.py``). ``text_id`` names its
    authored line (a beat's rumour); ``text`` holds one no author wrote (the game master's). Before version 51 only:
    word replaced rumours (``WordMade``); kept so older turns' stored changes still read."""

    type: Literal["rumour_spread"] = "rumour_spread"
    rumour_id: str = Field(min_length=1)
    place_id: str = Field(min_length=1)
    text_id: str = ""
    text: str = Field(default="", max_length=600)
    source: str = ""


class RumourHeard(_Change):
    """The hero is told a rumour (EV-4): by someone of its place, or for a price. Before version 51 only: word
    replaced rumours (``WordHeard``); kept so older turns' stored changes still read."""

    type: Literal["rumour_heard"] = "rumour_heard"
    rumour_id: str = Field(min_length=1)
    source: str = ""


class WordMade(_Change):
    """Something that happened and is talked about (news-and-reputation.md, section 3; ``rules/word/records.py``,
    the one maker): ``word`` is the whole record, never changed after (its ``transmissions`` the occasions it was
    told, none for a record). ``held``: an offence's word waiting on crime's answer (section 9); ``due``: releases
    scheduled for later days (section 3)."""

    type: Literal["word_made"] = "word_made"
    word: dict[str, Any]
    held: dict[str, Any] = Field(default_factory=dict)
    due: list[dict[str, Any]] = Field(default_factory=list)


class WordTransmitted(_Change):
    """An occasion on which a word enters circulation at a settlement (section 4): found, identified, carried,
    claimed, boasted, crier, denied, retold, exposed, or a release. ``released`` names the ``held`` or ``due`` entry it
    carries out, then cleared."""

    type: Literal["word_transmitted"] = "word_transmitted"
    word_id: str = Field(min_length=1)
    transmission: dict[str, Any]
    released: Literal["", "held", "due"] = ""


class WordHushed(_Change):
    """An offence's held word struck (section 9): no report is due, so it reaches nowhere and stays a record."""

    type: Literal["word_hushed"] = "word_hushed"
    word_id: str = Field(min_length=1)


class WordHeard(_Change):
    """The hero hears a better telling of a word (section 6): its band, whether it named the actor, where, when and
    how; ``line`` is what they heard, for the journal. ``own_deed``: they learned what it tells by doing it again."""

    type: Literal["word_heard"] = "word_heard"
    word_id: str = Field(min_length=1)
    band: Literal["here", "near", "far", "distant"]
    named: bool = False
    day: int = Field(default=0, ge=0)
    settlement: str = ""
    how: Literal["asked", "paid", "there", "overheard", "messenger", "traveller", "own_deed", "power"] = "asked"
    line: str = Field(default="", max_length=600)


class LieExposed(_Change):
    """A lie (or a denial, ``deny:<word>``) found out in a settlement on its own evidence (section 7)."""

    type: Literal["lie_exposed"] = "lie_exposed"
    lie_id: str = Field(min_length=1)
    settlement: str = Field(min_length=1)
    day: int = Field(default=0, ge=0)
    at_once: bool = False  # a denial that failed as it was told, not one found out later (conduct-and-character.md, 3)


class BoastTried(_Change):
    """A boast tried in a settlement, passed or failed: once per word and settlement (section 9)."""

    type: Literal["boast_tried"] = "boast_tried"
    word_id: str = Field(min_length=1)
    settlement: str = Field(min_length=1)


class ChallengerMet(_Change):
    """A famous hero's challenger met on the road (section 7, Q-418): its day, so another comes at most a season on."""

    type: Literal["challenger_met"] = "challenger_met"
    day: int = Field(default=0, ge=0)


class WordCaravansRead(_Change):
    """Word's reading of the caravans (living-world.md, section 3): the day read through, the cargoes taken at their
    departures (``{caravan: {origin, destination, departed, words}}``) and the cargoes cleared (told, home, lost or
    gone). The brought word it tells is ``WordTransmitted``."""

    type: Literal["word_caravans_read"] = "word_caravans_read"
    through: int = Field(default=0, ge=0)
    taken: dict[str, dict[str, Any]] = Field(default_factory=dict)
    cleared: list[str] = Field(default_factory=list)


class WordDropped(_Change):
    """The world's old word dropped (section 13, Q-425)."""

    type: Literal["word_dropped"] = "word_dropped"
    word_ids: list[str] = Field(default_factory=list)


class InventionAdded(_Change):
    """Something the game master invented, played from now on (evolution roadmap EV-0, part 2; ``rules/inventions.py``):
    a person, place, item, creature or quest, its lore ``row`` in the world model's shape and its ``play`` data, kept
    in the campaign's lore layer with its ``provenance`` (the campaign, the turn, the game master's reason)."""

    type: Literal["invention_added"] = "invention_added"
    entry_id: str = Field(min_length=1)
    family: Literal["person", "place", "item", "creature", "quest"]
    name: str = Field(min_length=1, max_length=120)
    row: dict[str, Any] = Field(default_factory=dict)
    play: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)


class ItemImproved(_Change):
    """A carried piece of gear improved by one tier (evolution roadmap EV-5, the trade rule's ``upgrade``): one is
    taken from the stack ``item_id`` and made again as a new instance (``new_item_id``, its snapshot ``gear``), worn
    where the piece was worn; the rest of the stack stays as it was (gear-and-items.md section 3)."""

    type: Literal["item_improved"] = "item_improved"
    item_id: str = Field(min_length=1)
    tier: int = Field(ge=1, le=5)
    new_item_id: str = Field(min_length=1)
    gear: dict[str, Any] = Field(default_factory=dict)


class AreaDetailed(_Change):
    """An entry of a larger area filled in as the hero approaches it (evolution roadmap EV-10): its id (an invention
    beside it, ``InventionAdded``), its kind, and for a rumour or a piece of lore its line."""

    type: Literal["area_detailed"] = "area_detailed"
    area_id: str = Field(min_length=1)
    entry_id: str = Field(min_length=1)
    kind: Literal["place", "site", "person", "creature", "item", "service", "quest", "rumour", "lore"]
    told: str = Field(default="", max_length=600)


class SiteFound(_Change):
    """A hidden place found by exploring (EV-10, ``rules/exploration.py``): it joins the roads, and the hero can go."""

    type: Literal["site_found"] = "site_found"
    location_id: str = Field(min_length=1)
    told: str = ""


class RoomCleared(_Change):
    """A room of a site whose encounter is beaten or whose loot is taken (EV-10)."""

    type: Literal["room_cleared"] = "room_cleared"
    site_id: str = Field(min_length=1)
    room_id: str = Field(min_length=1)
    how: Literal["beaten", "looted", "passed"] = "beaten"  # passed: the room's hazard met


class PlaceRead(_Change):
    """What a power read of a place (``rules/powers/finding.py``; powers.md, section 6), for the day: that it was read
    for hidden things, the room whose danger surprises no one now, the creature whose fresh tracks help the next hunt
    here (``followed``: a hunt used them)."""

    type: Literal["place_read"] = "place_read"
    place_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    hidden: bool = False
    danger: str = ""
    tracks: str = ""
    followed: bool = False


class PersonRead(_Change):
    """What a power read of a person, in this talk: what they openly want, a help to the next try with them; ``used``:
    that try was made."""

    type: Literal["person_read"] = "person_read"
    npc_id: str = Field(min_length=1)
    place_id: str = ""
    day: int = Field(default=0, ge=0)
    used: bool = False


class PhaseEntered(_Change):
    """A boss's fight enters its next phase (EV-2): it fights harder, calls an ally, or lays its weakness bare."""

    type: Literal["phase_entered"] = "phase_entered"
    actor_id: str = Field(min_length=1)
    phase: int = Field(ge=1)
    told: str = ""


class GuardSet(_Change):
    """One of the party guards another (EV-2): the blows aimed at the one guarded fall on the guard."""

    type: Literal["guard_set"] = "guard_set"
    guard_id: str = Field(min_length=1)
    guarded_id: str = Field(min_length=1)


class CombatEnded(_Change):
    type: Literal["combat_ended"] = "combat_ended"
    outcome: Literal["victory", "defeat", "fled", "ended"] = "ended"


class CombatAdvanced(_Change):
    """The fight as a turn of it leaves it: who stands at what health, the initiative order and whose turn it is,
    the round, and the log of blows. The combat section is the fight rule's own (``rules/combat/fight.py``)."""

    type: Literal["combat_advanced"] = "combat_advanced"
    combat_state: dict[str, Any] = Field(default_factory=dict)


class CompanionHpChanged(_Change):
    """A companion's health, as a fight leaves it."""

    type: Literal["companion_hp_changed"] = "companion_hp_changed"
    npc_id: str = Field(min_length=1)
    hp: int = Field(ge=0)


class LevelReached(_Change):
    """The hero rose a level (or several): where their progression now stands."""

    type: Literal["level_reached"] = "level_reached"
    level: int = Field(ge=1)
    xp: int = Field(ge=0)
    xp_to_next: int = Field(ge=1)
    unspent_points: int = Field(default=0, ge=0)
    unspent_skill_points: int = Field(default=0, ge=0)
    points_gained: int = Field(default=0, ge=0)  # the growth points the levels give (ability-trees.md)
    max_hp_gain: int = Field(default=0, ge=0)  # the health the levels add
    max_stamina_gain: int = Field(default=0, ge=0)  # the stamina they add, for a hero who has stamina
    max_mana_gain: int = Field(default=0, ge=0)  # the mana they add, for a hero who has mana


class DefeatRecorded(_Change):
    """The hero lost a fight: how many they have lost."""

    type: Literal["defeat_recorded"] = "defeat_recorded"
    defeats: int = Field(ge=1)
    reason: Literal["defeated", "starved", "parched"] = "defeated"  # a lost fight, or going without (needs.md)


class CampaignEnded(_Change):
    """The campaign is over (a hardcore hero fell)."""

    type: Literal["campaign_ended"] = "campaign_ended"
    reason: str = Field(min_length=1)
    defeated_by: tuple[str, ...] = ()


# What the world tick (pipeline step 6) owns: the causal runtime and the subsystems it projects onto, and its
# bookkeeping. The tick replaces these whole until RQ-2.7 says what it changes in typed terms.
WORLD_TICK_SECTIONS = frozenset({
    "causal_world_runtime", "causal_runtime_projection", "economy_state", "merchant_state", "travel_state",
    "faction_reputation", "npc_presence", "world_event_state", "environment",
})
WORLD_TICK_RUNTIME_KEYS = frozenset({
    "causal_applied_turn_keys", "causal_last_applied_turn_key", "causal_last_applied_tick",
    "causal_applied_hour",  # the high-water mark: the last hour of the world's calendar ticked (politics.md, 10)
})


class WorldTicked(_Change):
    """The world moved on: the sections the world tick owns, as it left them."""

    type: Literal["world_ticked"] = "world_ticked"
    simulation: dict[str, Any] = Field(default_factory=dict)
    runtime: dict[str, Any] = Field(default_factory=dict)
    # What the tick did, for a reader: the clock tick, the events it raised, the sections it replaced.
    summary: dict[str, Any] = Field(default_factory=dict)

    def reported(self) -> "WorldTicked":
        """As a turn outcome reports it: the summary, without the sections' contents (the turn's patch has them)."""
        return WorldTicked(summary={**self.summary, "sections": sorted(self.simulation)})

    @model_validator(mode="after")
    def _owned(self) -> "WorldTicked":
        stray = (set(self.simulation) - WORLD_TICK_SECTIONS) | (set(self.runtime) - WORLD_TICK_RUNTIME_KEYS)
        if stray:
            raise ValueError(f"the world tick does not own {sorted(stray)}")
        return self


class PressuresMoved(_Change):
    """What the hero did to the world's pressures (their levers, quests.md): each one's severity before and after, and
    the causal runtime as the pull left it (one replayable event, ``cause``)."""

    type: Literal["pressures_moved"] = "pressures_moved"
    moves: list[dict[str, Any]] = Field(default_factory=list)
    runtime: dict[str, Any] = Field(default_factory=dict)
    cause: str = ""

    def reported(self) -> "PressuresMoved":
        """As a turn outcome reports it: the moves, without the runtime (the turn's patch has it)."""
        return PressuresMoved(moves=self.moves, cause=self.cause)


class ServiceReserved(_Change):
    """A service paid for and kept for later: a room for the night."""

    type: Literal["service_reserved"] = "service_reserved"
    offer_id: str = Field(min_length=1)
    service_kind: str = Field(min_length=1)
    provider_id: str = ""
    provider_name: str = ""
    label: str = ""
    duration: str = ""


class StockTaken(_Change):
    """What an offer has left after a sale, and the campaign day of it (stock grows back from there)."""

    type: Literal["stock_taken"] = "stock_taken"
    offer_id: str = Field(min_length=1)
    remaining: int = Field(ge=0)
    day: int = Field(default=0, ge=0)
    stolen: bool = False  # taken without paying (crime-and-law.md, 6)
    returned: bool = False  # a stolen thing given back to the offer's count (section 4)


class MarketGoodsMoved(_Change):
    """Trade goods moved by the hero's trade (world-economy.md, sections 5 and 9): each ``moves`` row a holder's count
    of a definition in a market (``holder``, ``market``, ``definition``, ``delta``); each ``transfers`` row coin from
    one account (or a named source) to another (or a sink, or ``outside``), in order (``from``, ``to``, ``amount``,
    ``why``); ``keeps`` the provisions stall's remainders in thousandths, by holder and group, as they are left."""

    type: Literal["market_goods_moved"] = "market_goods_moved"
    moves: list[dict[str, Any]] = Field(default_factory=list)
    transfers: list[dict[str, Any]] = Field(default_factory=list)
    keeps: dict[str, dict[str, int]] = Field(default_factory=dict)


class EconomyAdvanced(_Change):
    """The world's economy moved on by the days ``from_day`` to ``to_day`` (world-economy.md, sections 8 and 21): the
    records that changed, whole (holders, households, treasuries; the caravans part whole when any changed), the
    counters, the ledger and the notable moves as they are left. Refused unless ``from_day`` is the day after the last one advanced."""

    type: Literal["economy_advanced"] = "economy_advanced"
    from_day: int = Field(ge=0)
    to_day: int = Field(ge=0)
    holders: dict[str, dict[str, Any]] = Field(default_factory=dict)
    households: dict[str, dict[str, Any]] = Field(default_factory=dict)
    treasuries: dict[str, dict[str, Any]] = Field(default_factory=dict)
    caravans: dict[str, dict[str, Any]] | None = None  # the caravans as they are left, whole, when any changed
    events: dict[str, dict[str, Any]] | None = None  # the economic events as they are left, whole, when any changed
    contracts: dict[str, dict[str, Any]] = Field(default_factory=dict)  # those a day moved: stakes' dividends (19)
    counters: dict[str, Any] = Field(default_factory=dict)
    ledger: dict[str, Any] = Field(default_factory=dict)
    notable: list[dict[str, Any]] = Field(default_factory=list)

    def reported(self) -> "EconomyAdvanced":
        """As a turn outcome reports it: its days and how much moved, not the ledgers (the turn's patch has them)."""
        return EconomyAdvanced(from_day=self.from_day, to_day=self.to_day, counters={"reported": {
            "holders": len(self.holders), "households": len(self.households), "treasuries": len(self.treasuries),
            "contracts": len(self.contracts), "notable": len(self.notable)}})

    @model_validator(mode="after")
    def _ordered(self) -> "EconomyAdvanced":
        if self.to_day < self.from_day:
            raise ValueError("an economy advances forward")
        return self


class HolderOpened(_Change):
    """A made or invented seller's account opened (world-economy.md, section 5): its holder record, and its starting
    cash moved from its market's households (``funded_by``), never made."""

    type: Literal["holder_opened"] = "holder_opened"
    holder_id: str = Field(min_length=1)
    holder: dict[str, Any] = Field(default_factory=dict)
    funded_by: str = ""
    amount: int = Field(default=0, ge=0)


class TreasuryRequested(_Change):
    """A polity's treasury opened by the economy at politics' request (politics.md, section 13): ``treasury:<polity>``,
    marked a polity's so ``factions_spend`` never spends it, funded by ``amount`` from ``funded_by`` (an account, or
    ``mint:world_start`` for an authored polity's subsidy at the campaign's start: the one mint). An authored faction's
    customs treasury already open becomes the polity's, keeping its cash. Refused for a polity's treasury already open."""

    type: Literal["treasury_requested"] = "treasury_requested"
    polity_id: str = Field(min_length=1)
    funded_by: str = ""
    amount: int = Field(default=0, ge=0)


RUNTIME_POLITIES_MOST = 12  # runtime polities a campaign keeps at most (politics.md, section 5; Q-365)
RUNTIME_CREEDS_MOST = 12  # schisms' creeds a campaign ever founds: kept when their polity ends (belief-and-culture.md, 10.3)


class PolityFounded(_Change):
    """A polity made in play (politics.md, section 5): its record kept under ``polity_id``, a runtime one's id stable
    and campaign-local. Refused for an id already kept, or a runtime polity past the campaign's cap."""

    type: Literal["polity_founded"] = "polity_founded"
    polity_id: str = Field(min_length=1)
    polity: dict[str, Any] = Field(default_factory=dict)


class PolityDissolved(_Change):
    """A runtime polity left empty for its days dissolves (politics.md, section 5); an authored one never does."""

    type: Literal["polity_dissolved"] = "polity_dissolved"
    polity_id: str = Field(min_length=1)


class LegitimacyMoved(_Change):
    """A polity's legitimacy after a day (politics.md, section 9), with its ``causes`` record: the day's kinds, its
    one-off cooldowns, its last negative day and its treasury's cash at the week's start."""

    type: Literal["legitimacy_moved"] = "legitimacy_moved"
    polity_id: str = Field(min_length=1)
    legitimacy: int = Field(ge=0, le=100)
    causes: dict[str, Any] = Field(default_factory=dict)


class SittingAnnounced(_Change):
    """A polity's next sitting announced, three days before it (politics.md, section 11): its matter, the proposal
    brought and the alternative, and the day it sits."""

    type: Literal["sitting_announced"] = "sitting_announced"
    polity_id: str = Field(min_length=1)
    matter: dict[str, Any] = Field(default_factory=dict)


class PolicyDecided(_Change):
    """A sitting's decision (politics.md, section 11), in effect from the next day: the policies it sets at each scope
    (a value of None ends one, restoring the derived baseline), the obligations it requests, the decision with its
    public vote kept 60 days, the polity's legitimacy after it and its next sitting."""

    type: Literal["policy_decided"] = "policy_decided"
    polity_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    decision: dict[str, Any] = Field(default_factory=dict)
    policies: dict[str, dict[str, Any]] = Field(default_factory=dict)
    obligations: dict[str, dict[str, Any]] = Field(default_factory=dict)
    legitimacy: int = Field(ge=0, le=100)
    next_sitting: int = Field(ge=0)


class PolicyVetoed(_Change):
    """The ruler vetoed what the council passed (politics.md, section 11): the proposal returns at the next sitting,
    where it can't be vetoed again."""

    type: Literal["policy_vetoed"] = "policy_vetoed"
    polity_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    proposal: str = Field(min_length=1)
    votes: dict[str, str] = Field(default_factory=dict)
    next_sitting: int = Field(ge=0)


class OfficeFilled(_Change):
    """Succession fills a vacant office (politics.md, section 12): its holder and how they came to it; an empty
    holder is a regency, the seats governing without the office. The hero's backing for it is spent. A minor heir
    holds it under a ``regent`` who acts for them until they are grown (family.md, section 10); "" for none, which
    also ends a regent's term (``how`` ``came_of_age`` or ``regent``, the holder unchanged). ``how``
    ``heir_waits`` is a regency over a living child left with no regent: its ``last_holder`` stays the line's."""

    type: Literal["office_filled"] = "office_filled"
    polity_id: str = Field(min_length=1)
    office_id: str = Field(min_length=1)
    holder: str = ""
    how: str = Field(min_length=1)
    day: int = Field(ge=0)
    regent: str = ""


class AllegianceMoved(_Change):
    """A settlement's allegiance to its sovereign after a week (politics.md, section 12), −100 to 100, with the day it
    fell below −50 (None above it)."""

    type: Literal["allegiance_moved"] = "allegiance_moved"
    settlement_id: str = Field(min_length=1)
    value: int = Field(ge=-100, le=100)
    low_since: int | None = None


class AuthorityChanged(_Change):
    """Who holds an authority over a scope changes (politics.md, section 4): each kind named is set in the scope's
    overlay row, a None removing it (the authored ground's answer returns)."""

    type: Literal["authority_changed"] = "authority_changed"
    scope: str = Field(min_length=1)
    authority: dict[str, str | None] = Field(default_factory=dict)


class ChallengeResolved(_Change):
    """A challenge to a polity's government settled (politics.md, section 12): on success the offices it names are
    vacated (their holders kept as ``last_holder``), or given to ``installed``; the polity's legitimacy after it and
    the influence its blocs keep. Kept among the decisions."""

    type: Literal["challenge_resolved"] = "challenge_resolved"
    polity_id: str = Field(min_length=1)
    challenge: str = Field(min_length=1)
    success: bool
    day: int = Field(ge=0)
    by: str = ""  # the bloc or person behind it
    vacated: list[str] = Field(default_factory=list)
    installed: dict[str, str] = Field(default_factory=dict)  # office id -> new holder
    legitimacy: int = Field(ge=0, le=100)
    blocs: dict[str, int] = Field(default_factory=dict)  # bloc id -> influence after


class PoliticalActDone(_Change):
    """The hero works on a polity (politics.md, sections 18 and 19): a petition put to its next sitting, a vote swayed
    by a favour or a bribe until a day, a candidate backed for a vacant or coming office (the hero standing is the
    hero backed); and, holding its rule, the court's decision on the matter (``decide``: the issue and the proposal,
    "" to reject it) or a standing order for an issue (``order``)."""

    type: Literal["political_act_done"] = "political_act_done"
    polity_id: str = Field(min_length=1)
    act: Literal["petition", "favour", "bribe", "back", "decide", "order"]
    subject: str = Field(min_length=1)  # the issue, the person swayed or the office backed
    value: str = ""  # the proposal sought, the leaning or the candidate
    amount: int = 0
    day: int = Field(ge=0)
    until: int = Field(default=0, ge=0)


class OthersPetitioned(_Change):
    """People of one settlement who share a grievance press it on their polity together (lives-that-change.md,
    section 4, Q-729): it weighs on that issue at the next sitting, half a hero's petition a person. Never sent."""

    type: Literal["others_petitioned"] = "others_petitioned"
    polity_id: str = Field(min_length=1)
    issue: str = Field(min_length=1)
    who: list[str] = Field(min_length=3, max_length=12)
    day: int = Field(ge=0)


class HeroPoliticsMoved(_Change):
    """The hero's own political record (politics.md, sections 16 and 19), set whole: the ungoverned place their band
    holds and since when (founding), their part in the day's battle (its place, side and the power their fights
    added, in thousandths), and the siege acts of the day (a place scouted, a gate opened)."""

    type: Literal["hero_politics_moved"] = "hero_politics_moved"
    hero: dict[str, Any] = Field(default_factory=dict)


class DiplomacyMoved(_Change):
    """Between polities (politics.md, section 15): relations by ``a|b``, vassalage contracts by ``liege>vassal`` and
    offers by id, each row set or, as None, removed; and the obligations an accepted offer or a decision requests
    (tribute, an appeasement, a sale's price). ``polity_id`` names the polity whose day it is."""

    type: Literal["diplomacy_moved"] = "diplomacy_moved"
    polity_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    relations: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    vassalages: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    offers: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    obligations: dict[str, dict[str, Any]] = Field(default_factory=dict)


class BoardMoved(_Change):
    """A corporation's shares and control (politics.md, section 17): the holders' shares after a purchase with the
    controller they make ("" for none), or the week's dividend as obligations to its holders (``shares`` None: they
    stay). Refused for a polity that keeps no shares, or shares that don't add up to what it had."""

    type: Literal["board_moved"] = "board_moved"
    polity_id: str = Field(min_length=1)
    shares: dict[str, int] | None = None
    controller: str = ""
    obligations: dict[str, dict[str, Any]] = Field(default_factory=dict)


class WarMoved(_Change):
    """A day of war (politics.md, sections 14 to 16): wars, forces, sieges and captives by id, the watch rows an
    occupier puts in place and relations, each row set or, as None, removed; and the obligations it requests (upkeep,
    ransom, indemnity). ``polity_id`` names the polity acting, or the first at war."""

    type: Literal["war_moved"] = "war_moved"
    polity_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    wars: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    forces: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    sieges: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    captives: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    watch_overlay: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    relations: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    obligations: dict[str, dict[str, Any]] = Field(default_factory=dict)
    obligations_ended: list[str] = Field(default_factory=list)  # a disbanded force's upkeep, by obligation id


class DuesOpened(_Change):
    """A settlement comes to owe dues, or its terms change (politics.md, section 13): its treasury keeps the day's
    market tax (``tax_today``) and its escrow ``dues:<settlement>`` is opened; ``share_k`` of the net receipts are set
    apart each day and paid weekly to ``payee``."""

    type: Literal["dues_opened"] = "dues_opened"
    settlement_id: str = Field(min_length=1)
    payee: str = Field(min_length=1)
    share_k: int = Field(default=200, ge=0, le=1000)


class DuesClosed(_Change):
    """A settlement no longer owes dues (politics.md, section 13): its tally and terms removed, and what its escrow
    holds paid at once to ``payee`` (whoever is sovereign that day) before the escrow closes."""

    type: Literal["dues_closed"] = "dues_closed"
    settlement_id: str = Field(min_length=1)
    payee: str = Field(min_length=1)


class CaravanSpared(_Change):
    """A caravan the hero saved on the road (world-economy.md, section 10): the loss scheduled for it no longer falls.
    Refused for a caravan no longer under way."""

    type: Literal["caravan_spared"] = "caravan_spared"
    caravan_id: str = Field(min_length=1)


class CaravanRobbed(_Change):
    """People of the world set upon a caravan on the road (undertakings.md, ``rob``, Q-718): its purse goes to ``to``
    (the robbers' household or pot), its load is lost as in a loss, and its owner is warier of the route. Refused for
    a caravan no longer travelling, or an account the book doesn't keep. Never sent."""

    type: Literal["caravan_robbed"] = "caravan_robbed"
    caravan_id: str = Field(min_length=1)
    to: str = Field(min_length=1)
    day: int = Field(ge=0)


class EconomicEventStarted(_Change):
    """An economic event the game master proposed, checked by code (world-economy.md, sections 11 and 17): kept in
    the book's ``events`` (``kind``, ``scope``, ``place``, ``start``, ``end``, ``source``), run by the economy's day
    from its start. Refused when its id is kept already."""

    type: Literal["economic_event_started"] = "economic_event_started"
    event_id: str = Field(min_length=1)
    event: dict[str, Any]


class LicenceBought(_Change):
    """The hero bought a market's licence (world-economy.md, section 12): trading its goods there no longer asks for
    one. The fee is the ``PurseChanged`` beside it, paid to the market's treasury."""

    type: Literal["licence_bought"] = "licence_bought"
    settlement_id: str = Field(min_length=1)


class WorkDone(_Change):
    """Hours of paid work for an employer (world-economy.md, section 13), counted for the day; the wage is the
    ``PurseChanged`` beside it, paid from the employer's account."""

    type: Literal["work_done"] = "work_done"
    employer_id: str = Field(min_length=1)
    hours: int = Field(ge=1, le=24)
    day: int = Field(ge=0)


class ContractTaken(_Change):
    """A hauling contract taken (section 13): its account opened to hold the hero's deposit (the ``PurseChanged``
    after it), its terms kept with it (``record``: owner, buyer, markets, definition, units, deposit, fee, quest)."""

    type: Literal["contract_taken"] = "contract_taken"
    contract_id: str = Field(min_length=1)
    record: dict[str, Any] = Field(default_factory=dict)


class ContractSettled(_Change):
    """A hauling contract ended: ``delivered`` (its deposit back to the hero, the ``PurseChanged`` beside it) or
    ``forfeit`` (its deposit to the goods' owner). Refused for one already ended."""

    type: Literal["contract_settled"] = "contract_settled"
    contract_id: str = Field(min_length=1)
    outcome: Literal["delivered", "forfeit"]


class LoanChanged(_Change):
    """A loan opened, repaid in part or whole, its interest added, a notice told, or ended (world-economy.md, section
    18): its record whole (lender, borrower, what is owed, the interest's remainder, rate, due day, state, the late
    steps told). The coin that moves with it is the ``PurseChanged`` beside it. Refused for a loan already ended."""

    type: Literal["loan_changed"] = "loan_changed"
    loan_id: str = Field(min_length=1)
    record: dict[str, Any] = Field(default_factory=dict)


class HoldingChanged(_Change):
    """A holding the hero rents, owns or holds a stake in (world-economy.md, section 19), its record whole: rented,
    bought, paid for, stocked, sold, given up or seized. ``profile``: a business's holder profile set with it (what it
    deals in, its margin). Refused for a holding already ended."""

    type: Literal["holding_changed"] = "holding_changed"
    holding_id: str = Field(min_length=1)
    record: dict[str, Any] = Field(default_factory=dict)
    profile: dict[str, Any] | None = None


class LawRecorded(_Change):
    """The hero's standing with a law (world-economy.md, section 15), by its scope (``faction:<id>``), its record
    whole: the offences counted and the bounties posted, as they now stand."""

    type: Literal["law_recorded"] = "law_recorded"
    scope: str = Field(min_length=1)
    record: dict[str, Any] = Field(default_factory=dict)


class TradeRemembered(_Change):
    """A trade in the campaign's ledger, which the trader's later dialogue can recall."""

    type: Literal["trade_remembered"] = "trade_remembered"
    provider_id: str = Field(min_length=1)
    provider_name: str = ""
    deal: Literal["bought", "sold"]
    what: str = ""
    copper: int = Field(default=0, ge=0)
    look: dict[str, str] = Field(default_factory=dict)  # how the hero went: a guise and the name given in it


MemoryKind = Literal["confided", "promised", "lied", "asked", "did", "saw", "heard"]  # heard: kin's news (family.md, 5)
MemoryStatus = Literal["", "open", "kept", "broken"]


class MemoryNoted(_Change):
    """Something one of the world's people remembers of the hero (docs/rpg/design/memory.md): it replaces the memory
    they keep of the same kind, subject and event, and their list is then cut to ``keep`` (the campaign's memories
    per person, as the rule read it), least important first and, between equals, oldest first."""

    type: Literal["memory_noted"] = "memory_noted"
    npc_id: str = Field(min_length=1)
    memory_id: str = Field(min_length=1, max_length=200)
    day: int = Field(default=0, ge=0)
    kind: MemoryKind
    subject: str = Field(min_length=1, max_length=200)  # a topic id of theirs, or "hero"
    event: str = ""  # what they saw (``saw`` only): its own memory beside others of the same subject
    text: str = Field(min_length=1, max_length=160)
    importance: int = Field(default=2, ge=1, le=5)
    status: MemoryStatus = ""  # a promise's: open, kept or broken
    keep: int = Field(default=50, ge=1)
    # A fight won that crime charged as the hero's assault (ambient-talk.md, 3): never told in company. Kept on the row
    # only when set, so no stored memory is reshaped.
    assault: bool = False
    # Of a guise, not of the hero (stealth-and-intrigue.md, 7): its look and the name they were given; ``knew``: they
    # knew who it was, and keep it to themself. Never sent, and kept on the row only when set.
    guise: dict[str, str] = Field(default_factory=dict)
    knew: bool = False


class ConditionsChanged(_Change):
    """An actor's lingering conditions (battered, wounded), as the rule left them: the hero or a companion."""

    type: Literal["conditions_changed"] = "conditions_changed"
    actor_id: str = Field(min_length=1)
    conditions: tuple[dict[str, Any], ...] = ()


class RestTaken(_Change):
    """A full rest: where the hero last rested, and so where a beaten hero wakes."""

    type: Literal["rest_taken"] = "rest_taken"
    location_id: str = Field(min_length=1)


class ServiceUsed(_Change):
    """A service paid for and kept, used now: the room slept in."""

    type: Literal["service_used"] = "service_used"
    offer_id: str = Field(min_length=1)


class LocalMapEntered(_Change):
    """The local map the hero now stands on (its instance, "" where the place has none): the play screen's grid."""

    type: Literal["local_map_entered"] = "local_map_entered"
    map_instance_id: str = ""


class JournalWritten(_Change):
    """The turn in the player's journal and on the campaign calendar, as the journal keeper left them."""

    type: Literal["journal_written"] = "journal_written"
    calendar: dict[str, Any] = Field(default_factory=dict)
    journal: dict[str, Any] = Field(default_factory=dict)

    def reported(self) -> "JournalWritten":
        """As the turn's outcome tells it: without who was there and who noticed what (``shown_journal``)."""
        return self.model_copy(update={"journal": shown_journal(self.journal)})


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
    count), ``drops`` (names), ``learned`` (its weakness) and ``resisted`` (materials), each added to what is kept)."""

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


# -- crime and law (docs/rpg/design/crime-and-law.md): the ``law`` section's changes ------------------------------------


class ActCommitted(_Change):
    """What the hero did that wrongs someone, as it happened (section 4): its kind, place, victim, what was taken and
    its value, who was present and which companions, each noticer's decision (``{npc_id, decision, due}``, made once
    from the state before the act, section 7), the action check's band and ``outcome`` (``done`` or ``failed``), the
    law it fell under ("" for none) and when. The record is the hero's whoever of the party did it; ``doer`` says which
    companion it was, "" for the hero (powers.md, 8)."""

    type: Literal["act_committed"] = "act_committed"
    act_id: str = Field(min_length=1)
    law_id: str = ""
    kind: str = Field(min_length=1)
    place_id: str = ""
    victim_id: str = ""
    taken: list[dict[str, Any]] = Field(default_factory=list)
    value: int = Field(default=0, ge=0)
    present: list[str] = Field(default_factory=list)
    companions: list[str] = Field(default_factory=list)
    decisions: list[dict[str, Any]] = Field(default_factory=list)
    band: str = ""
    outcome: Literal["done", "failed"] = "done"
    day: int = Field(default=0, ge=0)
    minute: int = Field(default=0, ge=0)
    doer: str = ""
    # The look it was done in (stealth-and-intrigue.md, section 8): ``{"look", "name"}``; a decision of somebody who saw
    # through it has ``"saw": "hero"``. Empty for a bare face, a false name on it included.
    guise: dict[str, str] = Field(default_factory=dict)


class ActNoticed(_Change):
    """Someone who came on an act later (a trespasser found, section 6) noticed it and decided, once."""

    type: Literal["act_noticed"] = "act_noticed"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    decision: str = Field(min_length=1)
    due: int = Field(default=0, ge=0)
    saw: str = ""  # "hero": they saw through the look the act was done in


class ReportMade(_Change):
    """A noticer's stored decision to report, carried out (section 7); never decided again."""

    type: Literal["report_made"] = "report_made"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)


class DecisionSetAside(_Change):
    """A noticer's stored decision that will not be carried out: the victim's own, settled by a return or their ask
    met (section 4), or a hush paid."""

    type: Literal["decision_set_aside"] = "decision_set_aside"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    why: str = ""


class DecisionDelayed(_Change):
    """A report somebody means to make, put off (stealth-and-intrigue.md, section 6): once for each act they saw."""

    type: Literal["decision_delayed"] = "decision_delayed"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    minutes: int = Field(default=1440, ge=1)


class IncidentKnown(_Change):
    """The law's case (section 4): something it knows happened under it, reported or discovered."""

    type: Literal["incident_known"] = "incident_known"
    incident_id: str = Field(min_length=1)
    law_id: str = Field(min_length=1)
    act_id: str = ""
    how: Literal["reported", "discovered"] = "reported"
    kind: str = Field(min_length=1)
    place_id: str = ""
    victim_id: str = ""
    value: int = Field(default=0, ge=0)
    day: int = Field(default=0, ge=0)
    # The law's notice (news-and-reputation.md, section 4): {settlement or place of the law: days}, relative to each
    # reader's base day, worked out once here by ``word.travel.arrival_days(..., messengers=True)``.
    notice: dict[str, int] = Field(default_factory=dict)
    # The look it is known under (stealth-and-intrigue.md, section 8). On a case known without one, it is added.
    guise: dict[str, str] = Field(default_factory=dict)


class OffenceIdentified(_Change):
    """An incident the law can put to the hero (section 8): its fine assessed once (and what was paid at once), its
    severity and the standing it costs, charged by ``record.identify`` as a ``StandingChanged`` beside it."""

    type: Literal["offence_identified"] = "offence_identified"
    law_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    # ``tied``: the look it is known under is the hero's; ``named``: by a ward, a trail or a siege's gate, no person
    how: Literal["witness", "recognized", "confessed", "caught", "tied", "named"] = "witness"
    assessed: int = Field(default=0, ge=0)
    base: int = Field(default=0, ge=0)
    paid: int = Field(default=0, ge=0)
    severity: int = Field(default=1, ge=1, le=5)
    day: int = Field(default=0, ge=0)
    sacred: bool = False  # the act's own offence aggravated under sacred law (belief-and-culture.md, 9)


class FinePaid(_Change):
    """Part or all of what is outstanding on an offence, paid (its coin moves as a ``PurseChanged``)."""

    type: Literal["fine_paid"] = "fine_paid"
    law_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    coins: int = Field(ge=1)


class FineRemitted(_Change):
    """An offence's fine lessened: its value part taken off by restitution (section 4), or, ``warning``, half of what
    was outstanding when the watch was talked down (section 9)."""

    type: Literal["fine_remitted"] = "fine_remitted"
    law_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    coins: int = Field(ge=0)
    item_ids: list[str] = Field(default_factory=list)
    why: Literal["returned", "warning", "court"] = "returned"  # ``court``: a lesser finding's half (Q-951)


class FineRaised(_Change):
    """An offence's fine raised by a court the hero asked for in vain (stealth-and-intrigue.md, section 13)."""

    type: Literal["fine_raised"] = "fine_raised"
    law_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    coins: int = Field(ge=0)


class OffenceSettled(_Change):
    """Offences closed: ``paid``, ``served``, ``pardoned``, ``dropped`` (a bribe), ``returned``, ``cold`` or
    ``acquitted`` (a court found nothing, stealth-and-intrigue.md, section 13)."""

    type: Literal["offence_settled"] = "offence_settled"
    law_id: str = Field(min_length=1)
    incident_ids: list[str] = Field(min_length=1)
    how: Literal["paid", "served", "pardoned", "dropped", "returned", "cold", "acquitted"]


class BribeTaken(_Change):
    type: Literal["bribe_taken"] = "bribe_taken"
    law_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    coins: int = Field(default=0, ge=0)


class CasesCompacted(_Change):
    """The weekly compaction (section 8): acts dropped, cases summarized, summaries folded into counts, and the day's
    bookkeeping pruned."""

    type: Literal["cases_compacted"] = "cases_compacted"
    law_id: str = ""
    act_ids: list[str] = Field(default_factory=list)
    incident_ids: list[str] = Field(default_factory=list)
    summaries: list[dict[str, Any]] = Field(default_factory=list)
    folded: dict[str, int] = Field(default_factory=dict)
    day: int = Field(default=0, ge=0)


class WatchAlerted(_Change):
    """A call raised an alert (section 9): who comes, and when they arrive."""

    type: Literal["watch_alerted"] = "watch_alerted"
    alert_id: str = Field(min_length=1)
    law_id: str = Field(min_length=1)
    place_id: str = Field(min_length=1)
    incident_id: str = ""
    npc_ids: list[str] = Field(default_factory=list)
    arrives_at: int = Field(default=0, ge=0)


class WatchArrived(_Change):
    """An alert's guards came to the place with the hero there: a pending arrest, coalesced per place (section 9)."""

    type: Literal["watch_arrived"] = "watch_arrived"
    alert_id: str = ""
    law_id: str = Field(min_length=1)
    place_id: str = Field(min_length=1)
    npc_ids: list[str] = Field(default_factory=list)
    incident_ids: list[str] = Field(default_factory=list)
    since: int = Field(default=0, ge=0)


class ArrestOpened(_Change):
    type: Literal["arrest_opened"] = "arrest_opened"
    place_id: str = Field(min_length=1)


class AlertClosed(_Change):
    """An alert or a pending arrest that came to nothing: the hero gone, or the guards' day turned."""

    type: Literal["alert_closed"] = "alert_closed"
    alert_id: str = ""
    place_id: str = ""


class StopMade(_Change):
    """A wanted hero stopped by the watch at a place, once a day there (section 9)."""

    type: Literal["stop_made"] = "stop_made"
    place_id: str = Field(min_length=1)
    day: int = Field(default=0, ge=0)


class VisitChanged(_Change):
    """The hero's visit where they may not be (section 6), or ``None`` when it ends."""

    type: Literal["visit_changed"] = "visit_changed"
    visit: dict[str, Any] | None = None
    ended: dict[str, Any] = Field(default_factory=dict)  # the visit that ended, for what its leaving leaves behind


class WarnedOff(_Change):
    type: Literal["warned_off"] = "warned_off"
    place_id: str = Field(min_length=1)
    day: int = Field(default=0, ge=0)


class Jailed(_Change):
    """The hero taken to the cells (section 10): moved there, until the minute their time is served."""

    type: Literal["jailed"] = "jailed"
    law_id: str = Field(min_length=1)
    place_id: str = Field(min_length=1)
    until: int = Field(ge=0)
    went_quietly: bool = False
    escorted_to: str = ""
    hours: int = Field(default=0, ge=0)
    tried_day: int = Field(default=-1, ge=-1)  # the day of the last escape try (one a day)
    awaiting: bool = False  # until their hearing, not a sentence (stealth-and-intrigue.md, section 13)
    heard: list[str] = Field(default_factory=list)  # a hearing's sentence: the offences it is for, and no others


class Released(_Change):
    type: Literal["released"] = "released"
    law_id: str = Field(min_length=1)
    served: bool = True


class ItemsHeld(_Change):
    """The hero's things kept in the evidence chest (section 10): taken from the pack into ``law.held``, each stack
    marked as ``law_id``'s (its ``held_by``)."""

    type: Literal["items_held"] = "items_held"
    item_ids: list[str] = Field(default_factory=list)
    law_id: str = ""


class HeldReturned(_Change):
    """``law_id``'s things in the evidence chest given back (every law's, when empty): on release, or once that law
    has nothing more against the hero. Another law's stay keeps its own."""

    type: Literal["held_returned"] = "held_returned"
    law_id: str = ""


class ItemsReturned(_Change):
    """Stolen things given back to their owner (section 4), each to its source: ``to`` is ``stall`` (a holder's
    count), ``offer`` (an offer's stock), ``floor``, ``strongbox`` or ``pocket``; ``by`` is ``hero`` (the hero's own
    giving) or ``law`` (restitution at an arrest or the cells)."""

    type: Literal["items_returned"] = "items_returned"
    owner_id: str = ""
    act_id: str = Field(min_length=1)
    item_ids: list[str] = Field(default_factory=list)
    quantity: int = Field(default=1, ge=1)
    to: Literal["stall", "offer", "floor", "strongbox", "pocket"] = "stall"
    by: Literal["hero", "law"] = "hero"
    place_id: str = ""
    target: str = ""  # the holder, the offer, or the strongbox's place
    market: str = ""
    definition_id: str = ""
    from_held: bool = False


class BountyPosted(_Change):
    """The law's reward for whoever brings the hero in (section 11), its reserve moved into ``bounty:<id>``."""

    type: Literal["bounty_posted"] = "bounty_posted"
    law_id: str = Field(min_length=1)
    bounty_id: str = Field(min_length=1)
    amount: int = Field(ge=1)
    from_account: str = ""
    day: int = Field(default=0, ge=0)
    incident_ids: list[str] = Field(default_factory=list)


class BountyPaid(_Change):
    type: Literal["bounty_paid"] = "bounty_paid"
    law_id: str = Field(min_length=1)
    bounty_id: str = Field(min_length=1)


class BountyWithdrawn(_Change):
    type: Literal["bounty_withdrawn"] = "bounty_withdrawn"
    law_id: str = Field(min_length=1)
    bounty_id: str = Field(min_length=1)
    how: Literal["cleared", "detained", "raised"] = "cleared"


class PersonDelivered(_Change):
    """A wanted person taken in alive to a post of the law, held in its cells at ``place_id`` from then on; or, where
    the law wanted them dead or alive, their finishing claimed there (``alive`` false). Section 14."""

    type: Literal["person_delivered"] = "person_delivered"
    npc_id: str = Field(min_length=1)
    law_id: str = Field(min_length=1)
    place_id: str = ""
    alive: bool = True
    # Someone sought for another person's act (undertakings.md, section 7): held until the day the rule worked out,
    # all their acts answered for and their reward paid; ``law.delivered`` is neither read nor written, so they can be
    # brought in again for a later crime. Without an act, held for good as before.
    act_id: str = ""
    until: int = Field(default=0, ge=0)
    hearing: int = Field(default=0, ge=0)  # the day a court hears them, where the law has one


class EscortChanged(_Change):
    """A yielded wanted person following the hero to the law (``law.escort``), or no one."""

    type: Literal["escort_changed"] = "escort_changed"
    npc_id: str = ""
    law_id: str = ""


class LockOpened(_Change):
    type: Literal["lock_opened"] = "lock_opened"
    target_id: str = Field(min_length=1)
    until: int = Field(ge=0)


class PocketTried(_Change):
    type: Literal["pocket_tried"] = "pocket_tried"
    npc_id: str = Field(min_length=1)
    day: int = Field(default=0, ge=0)


class HushAsked(_Change):
    """A greedy onlooker's price for keeping quiet (section 7): a fifth of the fine, by the end of ``due_day``."""

    type: Literal["hush_asked"] = "hush_asked"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    coins: int = Field(ge=1)
    due_day: int = Field(default=0, ge=0)


class HushSettled(_Change):
    type: Literal["hush_settled"] = "hush_settled"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    paid: bool = True


class HuntersBribed(_Change):
    type: Literal["hunters_bribed"] = "hunters_bribed"
    law_id: str = Field(min_length=1)
    until: int = Field(ge=0)


class StandingRecovered(_Change):
    """A week's recovery of the standing the crimes took (section 8)."""

    type: Literal["standing_recovered"] = "standing_recovered"
    group_id: str = Field(min_length=1)
    delta: int = Field(ge=1)


class StandingLost(_Change):
    """What ``identify``'s ``StandingChanged`` actually took after the reducer's clamp (section 8)."""

    type: Literal["standing_lost"] = "standing_lost"
    group_id: str = Field(min_length=1)
    delta: int = Field(ge=0)


class StrongboxRolled(_Change):
    """A strongbox filled for the week (section 6): its things, and its coin moved from the owner's account into
    ``strongbox:<place>``."""

    type: Literal["strongbox_rolled"] = "strongbox_rolled"
    place_id: str = Field(min_length=1)
    week: int = Field(default=0, ge=0)
    items: list[dict[str, Any]] = Field(default_factory=list)
    coins: int = Field(default=0, ge=0)
    owner_account: str = ""
    others: bool = False  # filled because another person opened it: left out of a turn's report


class StrongboxTaken(_Change):
    """What was taken from a strongbox, by the hero or another: its things by index, and its coin; for a market
    chest emptied of coin, the day it may be filled again (undertakings.md, section 6). ``others``: another person
    opened it, so a turn's report leaves it out (section 14)."""

    type: Literal["strongbox_taken"] = "strongbox_taken"
    place_id: str = Field(min_length=1)
    item_indexes: list[int] = Field(default_factory=list)
    coins: int = Field(default=0, ge=0)
    empty_until: int = Field(default=0, ge=0)
    others: bool = False


class OtherActCommitted(_Change):
    """Another person's act (undertakings.md, section 7), into the law section's ``others``: the act (its id, law,
    place, the account robbed, the coin taken, the minute), who noticed and what each decided, its doers. Never the
    hero's record: the hero's count of the past is theirs alone. The coin moves into the undertaking's pot beside it
    (``MarketGoodsMoved``)."""

    type: Literal["other_act_committed"] = "other_act_committed"
    act: dict[str, Any] = Field(default_factory=dict)


class OtherActMoved(_Change):
    """Another person's case moves (section 7): its ``state`` (``reported``, ``settled``, ``closed``), ``evidence``
    found, noticers whose decision is carried out (``done``), a piece a corrupt watch ``lost``, the day it was looked
    at."""

    type: Literal["other_act_moved"] = "other_act_moved"
    act_id: str = Field(min_length=1)
    state: Literal["", "reported", "settled", "closed"] = ""
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    done: dict[str, str] = Field(default_factory=dict)
    lost: bool = False
    day: int = Field(default=0, ge=0)


class OtherDoerMoved(_Change):
    """One doer of another person's act (section 7): ``charged``, ``held`` (where, until a day), ``sought`` (where
    they hide, the reward in meals, since when), ``dropped``, ``served``, ``acquitted``, ``dead``. Where the law has a
    court (stealth-and-intrigue.md, 13): the day of their ``hearing``, what the hero ``spoke`` there, what it
    ``found``."""

    type: Literal["other_doer_moved"] = "other_doer_moved"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    state: Literal["free", "charged", "held", "sought", "dropped", "served", "acquitted", "dead"]
    place_id: str = ""
    until: int = Field(default=0, ge=0)
    hearing: int = Field(default=0, ge=0)
    spoke: Literal["", "for", "against", "nothing"] = ""
    found: Literal["", "acquitted", "lesser", "proved"] = ""
    reward: int = Field(default=0, ge=0)
    day: int = Field(default=0, ge=0)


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
    feud: dict[str, Any] = Field(min_length=1)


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


# -- belief and culture (docs/rpg/design/belief-and-culture.md, section 15) -------------------------------------------
# Every act of faith's actor is the hero: the reducer refuses any of these whose actor is a minor (section 12).


class CreedTaken(_Change):
    """The hero takes a creed (section 6.1): by ``initiation`` before an officiant, or chosen in the wizard."""

    type: Literal["creed_taken"] = "creed_taken"
    creed: str = Field(min_length=1)
    day: int
    actor: str = "hero"


class CreedLeft(_Change):
    """The hero renounces their creed (section 6.1): its last service and pilgrimage days are cleared, and a
    pilgrimage under way ends with it."""

    type: Literal["creed_left"] = "creed_left"
    creed: str = Field(min_length=1)
    day: int
    actor: str = "hero"


class RiteObserved(_Change):
    """A rite kept (section 6.1): an ``offering`` (its coin moves by the economy's own change), a ``service``, or a
    completed ``pilgrimage``; ``held``: whether the creed was the hero's own then (a service and a pilgrimage count
    toward its standing only so)."""

    type: Literal["rite_observed"] = "rite_observed"
    creed: str = Field(min_length=1)
    rite: Literal["offering", "service", "pilgrimage"]
    day: int
    place: str = ""
    held: bool = False
    actor: str = "hero"


class PenanceSet(_Change):
    """A penance the hero accepted at confession (section 6.2): ``{"creed", "kind", "through", "set", "deadline",
    ...}`` with its requirements (the gift's sum and place, the fast's day, the pilgrimage's destination)."""

    type: Literal["penance_set"] = "penance_set"
    penance: dict[str, Any] = Field(min_length=1)
    actor: str = "hero"


class PilgrimageBegun(_Change):
    """A pilgrimage under way (section 6.1), one at a time, with its deadline (90 days; a penance's own, 30 from its
    setting)."""

    type: Literal["pilgrimage_begun"] = "pilgrimage_begun"
    creed: str = Field(min_length=1)
    destination: str = Field(min_length=1)
    day: int
    deadline: int
    penance: bool = False
    actor: str = "hero"


class PilgrimageEnded(_Change):
    """A pilgrimage ended: arrived (``course.py``), renounced, or lapsed at its deadline."""

    type: Literal["pilgrimage_ended"] = "pilgrimage_ended"
    creed: str = Field(min_length=1)
    how: Literal["arrived", "renounced", "lapsed"]
    day: int


class PenanceDone(_Change):
    type: Literal["penance_done"] = "penance_done"
    creed: str = Field(min_length=1)
    day: int


class PenanceLapsed(_Change):
    """A penance broken (a fast eaten through) or expired (30 days passed)."""

    type: Literal["penance_lapsed"] = "penance_lapsed"
    creed: str = Field(min_length=1)
    why: Literal["broken", "expired"]
    day: int


class Forgiven(_Change):
    """The creed's forgiveness point moved to ``through`` (a confession's tick): every ``profaned`` record of the
    hero's against it made at or before it is forgiven by that creed's standing (section 6.2)."""

    type: Literal["forgiven"] = "forgiven"
    creed: str = Field(min_length=1)
    through: int = Field(ge=0)


class SanctuaryTaken(_Change):
    """Sanctuary taken at an observance place (section 10.1): minutes, ``until`` seven days on."""

    type: Literal["sanctuary_taken"] = "sanctuary_taken"
    place: str = Field(min_length=1)
    minute: int = Field(ge=0)
    until: int = Field(ge=0)
    actor: str = "hero"


class SanctuaryLeft(_Change):
    """Sanctuary ended where the hero stands (section 10.1): ``left`` the place, ``expired`` at its term, ``forfeit``
    by violence there; every ending starts the place's 30-day cooldown from ``minute``."""

    type: Literal["sanctuary_left"] = "sanctuary_left"
    place: str = Field(min_length=1)
    why: Literal["left", "expired", "forfeit"]
    minute: int = Field(ge=0)


class TabooBroken(_Change):
    """One act's taboos broken (section 5.1): one change an act, keyed by what it was done to (``act``), with its
    ``holders``, each ``{"kind": "creed" or "culture", "id", "taboos": [...]}``; ``everyday``: the entries the day's
    ``broken_today`` keeps (``"<kind>:<id>|<taboo>"``)."""

    type: Literal["taboo_broken"] = "taboo_broken"
    actor: str = "hero"
    act: str = Field(min_length=1, max_length=200)
    place: str = ""
    day: int
    holders: list[dict[str, Any]] = Field(min_length=1)
    everyday: list[str] = Field(default_factory=list)
    sacred: bool = False  # at a sacred place (a killing or theft there doubles a gift penance, section 6.2)


class BeliefPruned(_Change):
    """Belief's daily pruning (section 15): the hero's past creeds kept (those a grown child's coming of age needs),
    the sanctuary cooldowns run out, the days of ``broken_today`` dropped."""

    type: Literal["belief_pruned"] = "belief_pruned"
    past_kept: list[dict[str, Any]] | None = None
    cooldowns_ended: list[str] = Field(default_factory=list)
    days_dropped: list[str] = Field(default_factory=list)


class AnathemaDeclared(_Change):
    """A polity's sitting declares a ruler of another polity, or the hero, anathema (section 10.2): one a (polity,
    subject), kept in politics' ``anathemas`` while in force."""

    type: Literal["anathema_declared"] = "anathema_declared"
    polity_id: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    creed: str = Field(min_length=1)
    day: int
    word_id: str = ""


class AnathemaLifted(_Change):
    """An anathema ended everywhere at once (section 10.2): by a sitting (told as a pardon), or removed when its
    subject died or a ruler subject left office (no word)."""

    type: Literal["anathema_lifted"] = "anathema_lifted"
    polity_id: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    why: Literal["sitting", "death", "office"]
    day: int


class CreedFounded(_Change):
    """A runtime creed a schism founded (section 10.3), built by code from its parent: politics' state."""

    type: Literal["creed_founded"] = "creed_founded"
    creed: dict[str, Any] = Field(min_length=1)


class SchismRecorded(_Change):
    """A schism's record (section 10.3): ``{"id", "parent_creed", "new_creed", "seceding_settlements", "share",
    "seed", "day"}``, read by the resolver's schism stage."""

    type: Literal["schism_recorded"] = "schism_recorded"
    record: dict[str, Any] = Field(min_length=1)


class FuneralAttended(_Change):
    """The hero attended a death's funeral (section 11, family's act), there on its day: each recipient of the death's
    kin news remembers it once their news has reached them."""

    type: Literal["funeral_attended"] = "funeral_attended"
    death: str = Field(min_length=1)
    day: int
    place: str = ""
    recipients: list[str] = Field(default_factory=list)


class FuneralRemembered(_Change):
    """A recipient of a death's kin news remembered the hero at its funeral (section 11), once."""

    type: Literal["funeral_remembered"] = "funeral_remembered"
    death: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)


class WorkChanged(_Change):
    """Someone's work changes (undertakings.md, section 3): a stall opens or closes, someone is taken on or let go.
    ``row`` is their row of ``jobs`` from now on (``foundation/state/jobs_book.py``); ``None`` takes it away, when they
    are back at the work the world wrote and parted badly with nobody."""

    type: Literal["work_changed"] = "work_changed"
    npc_id: str = Field(min_length=1)
    row: dict[str, Any] | None = None


# -- undertakings: what the world's people are up to (undertakings.md, section 14) --------------------------------------
# Every one of these is the server's: a turn's report leaves them out (``quest/story.public_change``).


class TroubleBegan(_Change):
    """Someone has a trouble (undertakings.md, section 4): its whole record, ``foundation/state/undertakings_book``."""

    type: Literal["trouble_began"] = "trouble_began"
    trouble: dict[str, Any] = Field(default_factory=dict)


class TroubleSettled(_Change):
    """A trouble is over, and how: ``paid``, ``answered``, ``forgiven`` or ``lapsed`` (section 4)."""

    type: Literal["trouble_settled"] = "trouble_settled"
    trouble_id: str = Field(min_length=1)
    how: Literal["paid", "answered", "forgiven", "lapsed"]
    day: int = Field(ge=0)


class UndertakingBegan(_Change):
    """Someone begins an undertaking (section 3): its whole record. Opens its pot when it names one (section 6)."""

    type: Literal["undertaking_began"] = "undertaking_began"
    undertaking: dict[str, Any] = Field(default_factory=dict)


class StepPlanned(_Change):
    """A step of an undertaking is planned, or planned once more (section 3): the whole step, by its ``step`` id."""

    type: Literal["step_planned"] = "step_planned"
    undertaking_id: str = Field(min_length=1)
    step: dict[str, Any] = Field(default_factory=dict)


class StepTaken(_Change):
    """What became of a step at its minute (section 3): its state, what it gave, who noticed. ``coins`` move into the
    undertaking's pot from ``from_account`` with it (a sum raised, section 6)."""

    type: Literal["step_taken"] = "step_taken"
    undertaking_id: str = Field(min_length=1)
    step_id: str = Field(min_length=1)
    state: Literal["under_way", "done", "failed", "missed", "spoiled"]
    minute: int = Field(ge=0)
    gave: dict[str, Any] = Field(default_factory=dict)
    seen_by: tuple[str, ...] = ()
    coins: int = Field(default=0, ge=0)
    from_account: str = ""
    hero_saw: bool = False  # the hero was where it was done, then (a sign, section 8)
    by_hero: bool = False  # the hero did it, in its person's place (section 9: help, spoil)


class UndertakingSettled(_Change):
    """How it came out (section 3): ``worked``, ``partly``, ``failed``, ``stopped`` or ``dropped``, with its cause; the
    stage of what follows begins."""

    type: Literal["undertaking_settled"] = "undertaking_settled"
    undertaking_id: str = Field(min_length=1)
    result: Literal["worked", "partly", "failed", "stopped", "dropped"]
    cause: dict[str, Any] = Field(default_factory=dict)
    day: int = Field(ge=0)


class UndertakingEnded(_Change):
    """It is over (section 14): refused while its pot holds coin; the pot is closed, its members rest, the place keeps
    the day its kind last ended, and a trouble it did not settle has the kind in ``tried``."""

    type: Literal["undertaking_ended"] = "undertaking_ended"
    undertaking_id: str = Field(min_length=1)
    day: int = Field(ge=0)


class UndertakingLearned(_Change):
    """One fact the hero learned of an undertaking (undertakings.md, section 8): who, what, where, when, why or how,
    its value as code wrote it, how it was learned and from whom. Sent in the turn's report: the hero has it."""

    type: Literal["undertaking_learned"] = "undertaking_learned"
    undertaking_id: str = Field(min_length=1)
    fact: Literal["who", "what", "where", "when", "why", "how"]
    value: str = Field(min_length=1)
    how: Literal["overheard", "listened", "seen", "told", "word"]
    source: str = ""
    day: int = Field(default=0, ge=0)


HeroPart = Literal["none", "invited", "taking_part", "excluded", "left"]
DoubtWhat = Literal["listened", "asked", "refused", "seen_with_law", "warned", "spoiled", "left", "robbed_first",
                    "turning", "absent"]


class HeroPartChanged(_Change):
    """The hero's part in an undertaking (undertakings.md, section 10), the one place it is kept: ``none``,
    ``invited``, ``taking_part``, ``excluded`` or ``left``, and ``by`` whom (who asked them in, or turned them away).
    ``did`` is one thing the hero did in it (section 9: ``{"move", ...}``), kept with it, for what follows to read:
    a step helped, a warning, what the law was told. Sent in the turn's report: the hero has it."""

    type: Literal["hero_part_changed"] = "hero_part_changed"
    undertaking_id: str = Field(min_length=1)
    part: HeroPart
    by: str = ""
    did: dict[str, Any] = Field(default_factory=dict)
    day: int = Field(default=0, ge=0)


class DoubtRaised(_Change):
    """What a member holds against the hero (section 10): what it is, the committed ``event`` it points to, who saw
    it, ``source`` when another member told them of it ("" when it was their own eyes), its weight. Never sent."""

    type: Literal["doubt_raised"] = "doubt_raised"
    undertaking_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    what: DoubtWhat
    event: str = Field(min_length=1)
    source: str = ""
    seen_by: tuple[str, ...] = ()
    weight: int = Field(ge=1, le=3)
    day: int = Field(default=0, ge=0)


class DoubtAnswered(_Change):
    """A doubt struck out (section 10): by the hero's ``account``, a friend's ``word`` or a ``proof``. Never sent."""

    type: Literal["doubt_answered"] = "doubt_answered"
    undertaking_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    event: str = Field(min_length=1)
    how: Literal["account", "word", "proof"]
    day: int = Field(default=0, ge=0)


class DoubtActed(_Change):
    """A member acts on what they hold (section 10), one step further a day at most and each step after the one
    before it, so the rule of warning holds: they ``asked`` about the hero (the sign), gave a ``false_day``, ``excluded``
    them, or ``called_off`` the whole of it. Never sent."""

    type: Literal["doubt_acted"] = "doubt_acted"
    undertaking_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    level: int = Field(ge=1, le=4)
    act: Literal["asked", "false_day", "excluded", "called_off"]
    day: int = Field(default=0, ge=0)


class WindowOpened(_Change):
    """Its window has begun with the hero in it (section 11): taking part (``part``) or lying in wait (``in_wait``),
    at the place at its start. It stays open to its end, and the hero's turns there are played while it is: the act's
    minute is the turn that does it, or the end. Never sent."""

    type: Literal["window_opened"] = "window_opened"
    undertaking_id: str = Field(min_length=1)
    how: Literal["part", "in_wait"]
    minute: int = Field(ge=0)


class TieMoved(_Change):
    """How one person feels toward another, or a way they know each other, moved (social-life.md, section 3): the
    two's row, written only when something moved it. ``warmth`` is ``npc_id``'s new warmth toward ``other_id``, and
    ``start`` where it began (kept the first time, for fading back and for dropping the row); ``kept`` adds a kept word
    and ``unkept`` lets one go; ``replaces`` names the row dropped to make room. Never sent."""

    type: Literal["tie_moved"] = "tie_moved"
    npc_id: str = Field(min_length=1)
    other_id: str = Field(min_length=1)
    warmth: int | None = Field(default=None, ge=-3, le=3)
    start: int = Field(default=0, ge=-3, le=3)
    kept: str = ""
    unkept: str = ""
    why: str = ""
    day: int = Field(ge=0)
    replaces: str = ""


class MeetingsPlanned(_Change):
    """The day's meetings (social-life.md, section 4): each ``{"id", "reason", "who", "at", "from", "to", "seen",
    "visited"}``; they replace the day before's, whose people are kept so nobody meets two days running. ``away``:
    one person each keeping out of someone's way, ``{"id", "who", "at", "from", "to", "seen"}``. Never sent."""

    type: Literal["meetings_planned"] = "meetings_planned"
    day: int = Field(ge=0)
    meetings: list[dict[str, Any]] = Field(default_factory=list)
    away: list[dict[str, Any]] = Field(default_factory=list)


class PrivateHeard(_Change):
    """A private thing someone now knows, or no longer keeps (social-life.md, section 6): ``heard`` is the row
    ``{"id", "about", "what", "subject", "from", "first", "sure", "day", "knows"}`` (``sure`` one of ``saw``, ``told``,
    ``they_say``), and ``dropped`` the ids that go (forgotten, or making room). ``npc_id`` may be ``hero``. Never sent but
    the hero's own."""

    type: Literal["private_heard"] = "private_heard"
    npc_id: str = Field(min_length=1)
    heard: dict[str, Any] = Field(default_factory=dict)
    dropped: list[str] = Field(default_factory=list)
    day: int = Field(ge=0)


class AspirationMoved(_Change):
    """Someone's aspiration taken up, acted on, changed, set aside, taken up again, reached, given up or left
    unfulfilled; a way that failed (``tried``) or the days of better work done (``worked``) (npc-lives.md, sections 2
    and 6). ``id`` is the aspiration's: a new one takes the row and the old goes into its past. ``settlement`` marks a
    turn in that settlement's life (section 5); ``replaces`` names a dead person's row dropped for room; ``keep_past``
    is 6 for someone the hero has met, else 1. Never sent."""

    type: Literal["aspiration_moved"] = "aspiration_moved"
    npc_id: str = Field(min_length=1)
    id: str = Field(min_length=1)
    wants: str = Field(min_length=1)
    of: dict[str, Any] = Field(default_factory=dict)
    because: dict[str, Any] = Field(default_factory=dict)
    state: str = "pursued"
    turn: str = "taken"
    until: int | None = None
    tried: dict[str, Any] | None = None
    worked: int | None = Field(default=None, ge=0)
    cause: dict[str, Any] = Field(default_factory=dict)
    settlement: str = ""
    replaces: str = ""
    keep_past: int = Field(default=6, ge=1, le=6)
    day: int = Field(ge=0)


class TradeLevelMoved(_Change):
    """What someone can do at a trade changed (npc-lives.md, section 4): ``level`` one of learning, able, master, or
    None when the row goes (death, or a year unpractised while learning); ``why`` how (a teacher's id, the days).
    Never sent."""

    type: Literal["trade_level_moved"] = "trade_level_moved"
    npc_id: str = Field(min_length=1)
    trade: str = Field(min_length=1)
    level: str | None = None
    why: dict[str, Any] = Field(default_factory=dict)
    day: int = Field(ge=0)


class LessonsAgreed(_Change):
    """A teacher and a pupil agreed (npc-lives.md, section 4): ``lesson`` is ``{"id", "teacher", "pupil", "trade",
    "at", "hour", "weekdays", "since", "undertaking"}``. Never sent."""

    type: Literal["lessons_agreed"] = "lessons_agreed"
    lesson: dict[str, Any] = Field(default_factory=dict)


class LessonsCounted(_Change):
    """A day of practice for each lesson named, counted once at the day's turn-over (npc-lives.md, section 4). Never
    sent."""

    type: Literal["lessons_counted"] = "lessons_counted"
    day: int = Field(ge=0)
    lessons: list[str] = Field(default_factory=list)


class LessonsEnded(_Change):
    """An arrangement to teach ends (npc-lives.md, section 4): ``why`` learned, lapsed, gone (one of them dead or
    away). Never sent."""

    type: Literal["lessons_ended"] = "lessons_ended"
    lesson_id: str = Field(min_length=1)
    why: str = ""
    day: int = Field(ge=0)


class AspirationLearned(_Change):
    """The hero learned what someone wants from life (npc-lives.md, section 8): ``how`` told (by them) or heard (from
    ``source``). The only one of the aspirations' changes a turn's report carries."""

    type: Literal["aspiration_learned"] = "aspiration_learned"
    npc_id: str = Field(min_length=1)
    aspiration_id: str = Field(min_length=1)
    how: str = "told"
    source: str = ""
    day: int = Field(ge=0)


class SettlementLeft(_Change):
    """The hero's place stopped belonging to a settlement (npc-lives.md, section 8): the day and the world's minute,
    to tell what changed there when they come back. Never sent."""

    type: Literal["settlement_left"] = "settlement_left"
    settlement: str = Field(min_length=1)
    day: int = Field(ge=0)
    minute: int = Field(ge=0)
    tick: int = Field(default=0, ge=0)  # meetings are kept by the world's tick (hero_knowledge)


class ChangesSeen(_Change):
    """What the hero saw had changed among people they had met, coming back to a settlement after 14 days or more
    (npc-lives.md, section 8): up to three ``{"npc_id", "what", "since"}``, only what can be seen. Never sent."""

    type: Literal["changes_seen"] = "changes_seen"
    settlement: str = Field(min_length=1)
    seen: list[dict[str, Any]] = Field(default_factory=list)
    day: int = Field(ge=0)


class HomeMoved(_Change):
    """Someone of the world moves to another settlement (lives-that-change.md, section 3): their home there from
    ``day``, read before the world's rows by whoever asks where they live. Never sent."""

    type: Literal["home_moved"] = "home_moved"
    npc_id: str = Field(min_length=1)
    settlement: str = Field(min_length=1)
    from_settlement: str = Field(min_length=1)
    day: int = Field(ge=0)


class GoodsHeld(_Change):
    """Goods of one group a person holds of their own, ``delta`` units more or fewer (undertakings.md, Q-720): a haul
    taken, a load sold to a fence. Never sent."""

    type: Literal["goods_held"] = "goods_held"
    npc_id: str = Field(min_length=1)
    group: str = Field(min_length=1)
    delta: int
    why: str = ""
    day: int = Field(ge=0)


class PlanChanged(_Change):
    """An undertaking's plan changes (section 14): its ``window`` (where and when it is done, and who must be there),
    and whose idea it was (``by``: a member, the rules, or the hero, whose idea the window then keeps as ``idea``). A
    window put off counts in ``put_off``. ``aim`` replaces the aim when set: a target warned (``warned``)."""

    type: Literal["plan_changed"] = "plan_changed"
    undertaking_id: str = Field(min_length=1)
    window: dict[str, Any] = Field(default_factory=dict)
    by: str = ""
    aim: dict[str, Any] = Field(default_factory=dict)


class MemberChanged(_Change):
    """Someone joins an undertaking, or is no longer in it (section 3): ``npc_id``, their ``role``, and ``in``."""

    type: Literal["member_changed"] = "member_changed"
    undertaking_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    role: Literal["leader", "partner", "hand"] = "partner"
    joined: bool = True
    day: int = Field(ge=0)


class SettlementWoke(_Change):
    """A settlement has its days from now on (section 4): the hero has come to it."""

    type: Literal["settlement_woke"] = "settlement_woke"
    settlement: str = Field(min_length=1)
    day: int = Field(ge=0)


class CharacterKept(_Change):
    """Their bent has decided something that happened, so it is who they are from now on (section 4): into ``bents``."""

    type: Literal["character_kept"] = "character_kept"
    npc_ids: tuple[str, ...] = Field(min_length=1)


class VentureOpened(_Change):
    """A person's stall opens (section 5): its holder with the pot's coin as its cash, the provider and its offers at the
    market. ``WorkChanged`` comes with it for the keeper's hours."""

    type: Literal["venture_opened"] = "venture_opened"
    undertaking_id: str = Field(min_length=1)
    holder_id: str = Field(min_length=1)
    profile: dict[str, Any] = Field(default_factory=dict)
    provider: dict[str, Any] = Field(default_factory=dict)
    offers: list[dict[str, Any]] = Field(default_factory=list)
    amount: int = Field(default=0, ge=0)


class VentureClosed(_Change):
    """A person's stall closes (section 5). First its share and pitch stop, and it sells off what it has (``profile``);
    once its stock is gone, ``final`` removes the provider, its offers and the account, its last coin to its owner."""

    type: Literal["venture_closed"] = "venture_closed"
    holder_id: str = Field(min_length=1)
    final: bool = False
    profile: dict[str, Any] = Field(default_factory=dict)


class ConductDeed(BaseModel):
    """One deed of the hero's as conduct counts it (conduct-and-character.md, section 3): the table's row (``kind``),
    whom and where, and the theft behind it."""

    model_config = ConfigDict(extra="forbid")
    kind: str = Field(min_length=1)
    target: str = ""  # a person: whom it was done to, or who was promised
    place: str = ""
    act_id: str = ""  # a theft's own id: what giving it back undoes
    share: int = Field(default=0, ge=0, le=1000)  # of a theft given back: thousandths of all it took


class ConductMoved(_Change):
    """What this turn's deeds did to the hero's conduct (conduct-and-character.md, section 3): the deeds in the order
    they were committed, worked out by the part's own arithmetic; ``attacked`` who is now remembered as someone the
    hero struck or threatened first, and ``settled`` who no longer is. With the setting off only the last two are
    sent. Never sent to a player, a companion or a model."""

    type: Literal["conduct_moved"] = "conduct_moved"
    day: int = Field(default=0, ge=0)
    deeds: list[ConductDeed] = Field(default_factory=list)
    attacked: list[str] = Field(default_factory=list)
    settled: list[str] = Field(default_factory=list)


class GuiseMade(_Change):
    """The hero covered who they are (stealth-and-intrigue.md, section 4), and wears it from this minute: the look by
    ``look`` (the same clothes and kit are the same look), its words, whom its dress passes for, the items it rests on
    and how well it holds. ``forget``: older looks that nothing refers to any more, which go."""

    type: Literal["guise_made"] = "guise_made"
    look: str = Field(min_length=1, max_length=200)
    kind: Literal["covered", "dressed", "made_up", "dressed_and_made_up"]
    words: str = Field(min_length=1, max_length=160)
    passes_for: list[str] = Field(default_factory=list)
    items: list[str] = Field(default_factory=list)
    hold: Literal["strong", "success", "cost"]
    day: int = Field(default=0, ge=0)
    minute: int = Field(default=0, ge=0)
    forget: list[str] = Field(default_factory=list)


class GuiseWorn(_Change):
    """The look worn goes by another name (``name``), holds less well after a fight (``hold``), or is put on again as it
    was, from this minute."""

    type: Literal["guise_worn"] = "guise_worn"
    look: str = Field(min_length=1, max_length=200)
    name: str = Field(default="", max_length=40)
    hold: Literal["", "strong", "success", "cost"] = ""
    minute: int = Field(default=0, ge=0)


class GuiseDropped(_Change):
    """The hero shows their own face again: taken off, slept off, lost in a fight, its item gone, or taken from them."""

    type: Literal["guise_dropped"] = "guise_dropped"
    look: str = Field(min_length=1, max_length=200)
    reason: Literal["taken_off", "slept", "fight", "item_gone", "uncovered", "custody"] = "taken_off"


class HeroHid(_Change):
    """The hero is out of sight at a public place, as well as the check went (section 10). Where they may not be, the
    visit says so instead (``VisitChanged``)."""

    type: Literal["hero_hid"] = "hero_hid"
    place_id: str = Field(min_length=1, max_length=200)
    band: Literal["strong", "success", "cost"]
    minute: int = Field(default=0, ge=0)


class HeroFound(_Change):
    """The hero is hidden no longer: seen by those named in ``by``, come out by themself, or gone from there."""

    type: Literal["hero_found"] = "hero_found"
    place_id: str = Field(min_length=1, max_length=200)
    by: list[str] = Field(default_factory=list, max_length=40)
    reason: Literal["seen", "heard", "came_out", "struck", "left"] = "came_out"
    day: int = Field(default=0, ge=0)


class Overheard(_Change):
    """The hero listened from hiding to two people speaking of what they keep between them (section 12): the ``pair``
    ("a|b", by id) is marked for the ``day``, won or lost. No pair: a new day, those of days before forgotten. Sent to
    the player's screen only when ``won``."""

    type: Literal["overheard"] = "overheard"
    pair: str = ""
    place_id: str = ""
    day: int = Field(default=0, ge=0)
    won: bool = False


class HearingSet(_Change):
    """A hearing set by one law for the hero's offences it holds open (section 13): at the court's place, on ``day`` at
    ``minute`` (campaign time). ``asked``: the hero asked for it, rather than pay or serve."""

    type: Literal["hearing_set"] = "hearing_set"
    law_id: str = Field(min_length=1, max_length=200)
    place_id: str = Field(min_length=1, max_length=200)
    judge_id: str = Field(min_length=1, max_length=200)
    incident_ids: list[str] = Field(default_factory=list, max_length=200)
    day: int = Field(default=0, ge=0)
    minute: int = Field(default=0, ge=0)
    asked: bool = False


class HearingMoved(_Change):
    """One thing done about a hearing (section 13): bail paid (``coins``, after ``waited`` minutes in the cells), put
    off to another ``minute``, a failed escape counted, opened (``who`` judges it, of ``incident_ids``, with the
    counting ``witnesses`` by offence), or one of the hero's moves at it, with what it added to or took from each
    offence's ``points``."""

    type: Literal["hearing_moved"] = "hearing_moved"
    move: Literal["bail", "put_off", "tried", "opened", "plead", "speak", "call", "question", "pay"]
    who: str = Field(default="", max_length=200)
    band: str = Field(default="", max_length=20)
    lie: bool = False  # a ``deceive`` that was believed: perjury, if it comes out
    incident_ids: list[str] = Field(default_factory=list, max_length=200)
    points: dict[str, int] = Field(default_factory=dict)
    witnesses: dict[str, list[str]] = Field(default_factory=dict)
    coins: int = Field(default=0, ge=0)
    waited: int = Field(default=0, ge=0)
    day: int = Field(default=0, ge=0)
    minute: int = Field(default=0, ge=0)


class HearingClosed(_Change):
    """The hearing over (section 13): ``found`` for or against, ``dropped`` (no court, or the hero got away), or
    ``missed`` by a hero on bail. ``lied``: the offences a lie believed there was told about."""

    type: Literal["hearing_closed"] = "hearing_closed"
    law_id: str = Field(min_length=1, max_length=200)
    how: Literal["found", "dropped", "missed"] = "found"
    findings: dict[str, Literal["acquitted", "lesser", "proved"]] = Field(default_factory=dict)
    lied: list[str] = Field(default_factory=list, max_length=200)
    day: int = Field(default=0, ge=0)


class LieFound(_Change):
    """What the hero swore about an offence at a hearing is shown to be a lie (section 13): forgotten here, once the
    law has its ``perjury``."""

    type: Literal["lie_found"] = "lie_found"
    incident_id: str = Field(min_length=1, max_length=200)


class CaptiveTaken(_Change):
    """Somebody is held (stealth-and-intrigue.md, section 15), or held elsewhere from now on. ``by``: a group, a law
    for a helper it holds ``until`` then (minutes), or the first of the road's captors, whose fellows are ``others``
    (none for anybody but captors of the road); ``ransom`` in coins; ``known``: the hero knows where. A companion held
    isn't a waiting one."""

    type: Literal["captive_taken"] = "captive_taken"
    npc_id: str = Field(min_length=1, max_length=200)
    place_id: str = Field(default="", max_length=200)
    by: str = Field(default="", max_length=200)
    others: list[str] | None = Field(default=None, max_length=2)
    since: int = Field(default=0, ge=0)
    why: Literal["authored", "fled", "fact", "accomplice"] = "fled"
    ransom: int = Field(default=0, ge=0)
    until: int = Field(default=0, ge=0)
    known: bool = False
    told_as: str = Field(default="", max_length=200)


class CaptiveTold(_Change):
    """The hero hears where somebody is held: the place itself (``known``), or as much as a power names of it."""

    type: Literal["captive_told"] = "captive_told"
    npc_id: str = Field(min_length=1, max_length=200)
    place_id: str = Field(default="", max_length=200)
    told_as: str = Field(default="", max_length=200)
    known: bool = False


class CaptiveFreed(_Change):
    """Somebody is held no longer. A companion is with the party again when they ``rejoin`` and it has room, else they
    wait at ``place_id``; the row alone changes for anybody else."""

    type: Literal["captive_freed"] = "captive_freed"
    npc_id: str = Field(min_length=1, max_length=200)
    how: Literal["paid", "spoken", "disguise", "secret", "force", "away", "served", "dead"]
    place_id: str = Field(default="", max_length=200)
    rejoin: bool = False
    limit: int = Field(default=0, ge=0)
    since: int = Field(default=0, ge=0)


class CaptiveLed(_Change):
    """Somebody freed walks with the hero until they are safe from those who held them (``by``, at ``place_id``);
    with nobody named, no one does any longer."""

    type: Literal["captive_led"] = "captive_led"
    npc_id: str = Field(default="", max_length=200)
    by: str = Field(default="", max_length=200)
    place_id: str = Field(default="", max_length=200)


class CaptorsGone(_Change):
    """The road's captors have gone, the living out of the world (``gone``), and the row of whom they held with them."""

    type: Literal["captors_gone"] = "captors_gone"
    npc_id: str = Field(min_length=1, max_length=200)
    gone: list[str] = Field(default_factory=list, max_length=3)


class HelpAsked(_Change):
    """Somebody outside was asked for help with the cells (section 14), once a day whatever the answer."""

    type: Literal["help_asked"] = "help_asked"
    npc_id: str = Field(min_length=1, max_length=200)
    answer: bool = False
    day: int = Field(ge=0)


class HelpBrought(_Change):
    type: Literal["help_brought"] = "help_brought"
    npc_id: str = Field(min_length=1, max_length=200)
    brings: Literal["key", "distraction", "coat"]
    day: int = Field(ge=0)


class HelpSpent(_Change):
    """The help is used by a try, or gone without one."""

    type: Literal["help_spent"] = "help_spent"
    used: bool = False


class GuiseTied(_Change):
    """A law or a settlement (``to``) knows the look for the hero's (section 8). Never sent to the player's screen."""

    type: Literal["guise_tied"] = "guise_tied"
    look: str = Field(min_length=1, max_length=200)
    to: str = Field(min_length=1, max_length=200)
    how: str = ""
    day: int = Field(default=0, ge=0)


class GuiseLooked(_Change):
    """Someone tested the look, or a ``name`` given in it (``look`` is ``face`` for a bare face), and what they made of
    it (section 5): ``fooled`` for the day, ``knows`` and ``wary`` for good. ``told``: the hero was shown it. Never sent
    to the player's screen: what was made of it is told by the turn, when it is said."""

    type: Literal["guise_looked"] = "guise_looked"
    npc_id: str = Field(min_length=1)
    look: str = Field(min_length=1, max_length=200)
    seen: Literal["fooled", "knows", "wary"]
    name: str = Field(default="", max_length=40)
    day: int = Field(default=0, ge=0)
    told: bool = False
    owned: bool = False  # the hero told them who it was themself, which costs less


class TakenFor(_Change):
    """Whom someone takes the hero for from now on: this look, by this name, told in this settlement. ``gone``: they no
    longer do. Never sent to the player's screen: it says who was fooled."""

    type: Literal["taken_for"] = "taken_for"
    npc_id: str = Field(min_length=1)
    look: str = Field(default="", max_length=200)
    name: str = Field(default="", max_length=40)
    day: int = Field(default=0, ge=0)
    settlement: str = ""
    gone: bool = False


class CharacterChanged(_Change):
    """Someone is a little other than they were (conduct-and-character.md, section 6): one ``trait`` moved by one
    (``was`` and ``now`` numbers), or one ``leaning`` by one step (``for``, ``against`` or none). ``because``: the
    event, of whom, its cause, and what the dead were to them. ``uses``: it used up their year and the settlement's
    quarter (every cause but an author's). ``spoken``: the hero had spoken with them by then; ``bent``: laid over a
    bent, for want of a profile; ``swayed``: by the hero's example, once for good. Never sent as it stands."""

    type: Literal["character_changed"] = "character_changed"
    npc_id: str = Field(min_length=1)
    trait: str = ""
    leaning: str = ""
    was: int | str = ""
    now: int | str = ""
    because: dict[str, str] = Field(default_factory=dict)
    day: int = Field(default=0, ge=0)
    settlement: str = ""
    year: int = 0
    quarter: int = Field(default=0, ge=0, le=3)
    uses: bool = True
    spoken: bool = False
    bent: bool = False
    swayed: bool = False


class CharacterTheft(BaseModel):
    """One of someone's own thefts, as ``characters.crimes`` keeps it: whose, which act ("" for all), its day."""

    model_config = ConfigDict(extra="forbid")
    npc_id: str = Field(min_length=1)
    act_id: str = ""
    day: int = Field(default=0, ge=0)


class CharacterNoted(_Change):
    """What happened to people, noted, looked at, left to wait or done with (conduct-and-character.md, section 6):
    ``events`` the new ones whole, ``gone`` and ``waits`` by id; thefts begun, ``struck`` off, ``counted`` as
    unanswered, and the counts ``spent`` in a pattern (section 7); ``noticed`` whom the hero has now spoken with since
    their change; ``emptied`` when the setting is off. Never sent."""

    type: Literal["character_noted"] = "character_noted"
    day: int = Field(default=0, ge=0)
    events: list[dict[str, Any]] = Field(default_factory=list)
    gone: list[str] = Field(default_factory=list)
    waits: list[str] = Field(default_factory=list)
    thefts: list[CharacterTheft] = Field(default_factory=list)
    struck: list[CharacterTheft] = Field(default_factory=list)
    counted: list[CharacterTheft] = Field(default_factory=list)
    spent: list[str] = Field(default_factory=list)
    noticed: list[str] = Field(default_factory=list)
    emptied: bool = False


class CompanionTally(BaseModel):
    """How many of the turn's deeds a companion saw go each way on one scale."""

    model_config = ConfigDict(extra="forbid")
    npc_id: str = Field(min_length=1)
    scale: str = Field(min_length=1)
    good: int = Field(default=0, ge=0)
    bad: int = Field(default=0, ge=0)


class CompanionSaw(_Change):
    """What the turn's deeds of the hero's showed the companions who saw them (conduct-and-character.md, section 7),
    and ``left``: whose tally goes, companions no more. Never sent."""

    type: Literal["companion_saw"] = "companion_saw"
    tallies: list[CompanionTally] = Field(default_factory=list)
    left: list[str] = Field(default_factory=list)


StateChange = Annotated[
    PurseChanged | ItemAdded | ItemRemoved | ItemDropped | ItemPickedUp | ItemEquipped | ItemUnequipped
    | HpChanged | ExperienceGained | SkillProgressed | LocationChanged | PresenceChanged | TimeAdvanced
    | TurnCounted | TurnPlayed | NeedsChanged | NeedsSet | BodyClocked | AttributesWorn | MaximumsChanged | EffectGained
    | EffectEnded | Foraged | WaterskinChanged | QuestStatusChanged | QuestPlaceReached | CompanionJoined | CompanionLeft | CompanionDied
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
    | RevisionRestored | QuestStepCompleted | QuestProgressed | PressuresMoved | LocalMapEntered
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
    | HomeLost | HouseholdOwed | ChildExpected | ChildBorn | HeroKinMade | FamilyScene | ChildNamed | CarerSet | CarerRemoved | CarerPaid | Apprenticed
    | ExpectingHomeChosen | StrainCounted | StallKept | MatchMade | MatchDeclined | RelationCaused | CareChanged | ClosenessChanged
    | MilestoneReached | ConversationHeard | ConversationJoined | ConversationClosed
    | WorkChanged
    # undertakings' changes, grouped like belief's (undertakings.md, section 14)
    | (TroubleBegan | TroubleSettled | UndertakingBegan | StepPlanned | StepTaken | UndertakingSettled
       | UndertakingEnded | SettlementWoke | CharacterKept | VentureOpened | VentureClosed | PlanChanged
       | MemberChanged | OtherActCommitted | OtherActMoved | OtherDoerMoved | UndertakingLearned | HeroPartChanged
       | DoubtRaised | DoubtAnswered | DoubtActed | WindowOpened
       | TieMoved | MeetingsPlanned | PrivateHeard)
    | (AspirationMoved | TradeLevelMoved | LessonsAgreed | LessonsCounted | LessonsEnded | AspirationLearned
       | SettlementLeft | ChangesSeen | HomeMoved | GoodsHeld)
    # the hero's conduct, and what changes people (conduct-and-character.md, sections 3, 6 and 7)
    | (ConductMoved | CharacterChanged | CharacterNoted | CompanionSaw)
    # belief and culture's changes, grouped: one level deeper in the union, not nineteen (the lint walks it)
    | (CreedTaken | CreedLeft | RiteObserved | PenanceSet | PilgrimageBegun | PilgrimageEnded | PenanceDone
       | PenanceLapsed | Forgiven | SanctuaryTaken | SanctuaryLeft | TabooBroken | BeliefPruned | AnathemaDeclared
       | AnathemaLifted | CreedFounded | SchismRecorded | FuneralAttended | FuneralRemembered)
    | (GuiseMade | GuiseWorn | GuiseDropped | GuiseTied | GuiseLooked | TakenFor | HeroHid | HeroFound | Overheard
       | HearingSet | HearingMoved | HearingClosed | LieFound | CaptiveTaken | CaptiveTold | CaptiveFreed | CaptiveLed
       | CaptorsGone | HelpAsked | HelpBrought | HelpSpent),
    Field(discriminator="type"),
]
STATE_CHANGES: TypeAdapter[list[StateChange]] = TypeAdapter(list[StateChange])
CHANGE_TYPES: tuple[str, ...] = tuple(model.model_fields["type"].default for model in get_args(get_args(StateChange)[0]))


def parse_changes(values: Any) -> list[StateChange]:
    """Changes from their serialized form (``pydantic.ValidationError`` for an unknown type)."""
    return STATE_CHANGES.validate_python(values)
