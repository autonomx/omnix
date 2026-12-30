"""Changes to the hero's party: who joins, leaves, is ordered or paid, and how they feel about it."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .change_base import _Change


class MemberNeedsChanged(_Change):
    """A party member's hunger, thirst and fatigue (party.md, 4): their body, carried along the hero's time, eating
    from the hero's pack and resting with them; each kept from 0 to 100. A member never dies of it (Q-168)."""

    type: Literal["member_needs_changed"] = "member_needs_changed"
    npc_id: str = Field(min_length=1)
    hunger: int = 0
    thirst: int = 0
    fatigue: int = 0
    # ``pack``: had from need, unasked (rules/meals/feed.py), so no answer to a line that asks to feed them.
    by: Literal["", "pack"] = Field(default="", exclude_if=lambda by: not by)


class CompanionJoined(_Change):
    """Someone joins the party (party.md, 1): as a ``companion`` or a ``hireling`` at ``wage`` copper a day, for a
    quest (``joined_for``) or for themselves, at the campaign minute ``joined_at``; ``limit``: the party's size, which
    the reducer holds the party to (from the rule that decided the join, the one source)."""

    type: Literal["companion_joined"] = "companion_joined"
    harms = True  # no child is drawn into the party, or into its wounds and deaths (family.md, 4)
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
    harms = True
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
    power clears it); given in the ``round`` of the fight ``encounter``, one that mends is kept on the map until used
    (fight-tactics.md, 8). ``flank`` with a ``target`` goes round that foe of the fight ``encounter``. ``hold`` has them hold the square ``cell`` in the fight ``encounter``, and keeps their
    standing order too (no ``cell`` lets go of it); any other standing order takes the square away."""

    type: Literal["companion_ordered"] = "companion_ordered"
    npc_id: str = Field(min_length=1)
    order: str = Field(min_length=1)
    stance: str = ""
    waiting_at: str = ""
    since: int = Field(default=0, ge=0)
    target: str = ""
    power: str = ""
    cell: tuple[int, int] | None = None
    encounter: str = ""
    round: int = Field(default=0, ge=0)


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
    health (what they have rises with it, unless they are down), harder blows (three at most) or +1 on the checks they
    help with. Or a power of the
    world's tree (``power:<ability id>``; powers.md, 8), with its row as the tree wrote it in ``power``. ``by`` "them"
    is a pick they made themselves, and from then on they choose their own."""

    type: Literal["companion_picked"] = "companion_picked"
    npc_id: str = Field(min_length=1)
    level: int = Field(ge=1)
    pick: str = Field(pattern=r"^(hit|health|harder|check|power:.+)$")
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


class CompanionDied(_Change):
    """A member down when a fight ended, dead of it (party.md, 4, Q-183): the ``mortal_wound`` roll, only where
    companions can die. They leave the party as one who leaves does (what the hero lent comes back to the pack) and
    are dead in the world, nowhere from now on."""

    type: Literal["companion_died"] = "companion_died"
    harms = True
    npc_id: str = Field(min_length=1)
    name: str = ""


class CompanionReturned(_Change):
    """A member who was waiting comes with the hero again (party.md, 3), within the active ``limit`` the rule read."""

    type: Literal["companion_returned"] = "companion_returned"
    npc_id: str = Field(min_length=1)
    limit: int = Field(ge=1)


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
    harms = True  # no child is drawn into romance (family.md, 4)
    npc_id: str = Field(min_length=1)
    name: str = ""
    stage: RomanceStage
    day: int = Field(ge=0)


class RomanceScene(_Change):
    """A romance scene between the hero and ``npc_id`` at camp, for ``stage`` (party.md, 10): had once a stage."""

    type: Literal["romance_scene"] = "romance_scene"
    harms = True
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


class CompanionHpChanged(_Change):
    """A companion's health, as a fight leaves it."""

    type: Literal["companion_hp_changed"] = "companion_hp_changed"
    harms = True
    npc_id: str = Field(min_length=1)
    hp: int = Field(ge=0)
