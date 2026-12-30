"""Changes to the hero: purse, pack, body, powers, points and checks. ``changes.py`` holds the whole vocabulary."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .change_base import _Change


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
    # How it left the hero, when a rule says so: a thing a quest's clue is in is out of reach with it, and what was
    # done with it is told (deep-quests.md, section 8). The reducer reads the clue from the row it takes.
    act: Literal["", "gave", "sold", "used", "destroyed", "taken"] = ""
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
    a full bar marks that rank practised (``practiced``) and starts the next, up to two beyond the rank bought
    (perks-and-styles.md, 3.2); only points buy a rank (``PointsSpent``)."""

    type: Literal["skill_progressed"] = "skill_progressed"
    skill_id: str = Field(min_length=1)
    level: int = Field(ge=0)
    xp: int = Field(ge=0)
    xp_to_next: int = Field(ge=1)
    practiced: int | None = Field(default=None, ge=0, le=5)  # the ranks whose practice is earned


class NeedsChanged(_Change):
    """Hunger, thirst and fatigue, each kept at zero or above."""

    type: Literal["needs_changed"] = "needs_changed"
    hunger: int = 0
    thirst: int = 0
    fatigue: int = 0
    # How the hero ate (belief-and-culture.md, section 6): ``act`` (an item used), ``counter`` (a meal bought and
    # eaten), ``pack`` (from need, unasked: rules/meals/feed.py, which marks a drink so too). Left out of the dump when
    # none, so every other change reads as before.
    by: Literal["", "act", "counter", "pack"] = Field(default="", exclude_if=lambda by: not by)
    # The goods group of what was eaten or drunk (section 5.1's ``eat:`` and ``drink:`` taboos), left out when none.
    goods: str = Field(default="", exclude_if=lambda goods: not goods)
    # What was eaten, by its id and its name: kept with the minute, so that the same meal isn't bought twice by one
    # line typed twice (improvements-after-vesper-9.md, 1). Left out when the hero ate nothing with a name.
    food_id: str = Field(default="", exclude_if=lambda food_id: not food_id)
    food: str = Field(default="", exclude_if=lambda food: not food)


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


class SuppliesNoted(_Change):
    """The party was told how its food or its drink stands (party.md, 4): ``low``, ``gone``, or filled up past that
    again, when the next word of it may come."""

    type: Literal["supplies_noted"] = "supplies_noted"
    need: Literal["hunger", "thirst"]
    level: Literal["", "low", "gone"] = ""


class MealsEaten(_Change):
    """Meals and drinks had without being asked for (after-hollowmere-plan.md, 3): what they cost, and the good dishes
    eaten for want of a plain one, kept until the day's one line is told."""

    type: Literal["meals_eaten"] = "meals_eaten"
    day: int = Field(ge=0)
    copper: int = Field(default=0, ge=0)
    dishes: tuple[str, ...] = ()


class MealsNoted(_Change):
    """What was said of those meals: the first ever bought (``first``), all that is left is stolen or forbidden
    (``left``), the coin left is owed (``owed``), nothing is left (``none``); with ``told`` false, that it may be said
    again. ``day``: a day's meals told, their coin and dishes here for the receipt."""

    type: Literal["meals_noted"] = "meals_noted"
    what: Literal["first", "left", "owed", "none", "day"]
    told: bool = True
    copper: int = Field(default=0, ge=0)
    dishes: tuple[str, ...] = ()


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
    # The ability bought is a perk a rule keeps (perks-and-styles.md, 4.1): what the rules read of it afterwards.
    perk: dict[str, Any] | None = None


class PerkUsed(_Change):
    """A second chance taken (perks-and-styles.md, 4.2): one more on ``day``, counted from the campaign's start."""

    type: Literal["perk_used"] = "perk_used"
    day: int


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
    # What a talk check was about, by name (``tries_book.py``): used only to tell whether a later try is the same one
    # (perks-and-styles.md, 3.3). Empty where the line named nothing the code can tell apart.
    about: str = ""
    # What a medicine check did, and to which wound, limb or illness (disease-and-medicine.md, 5): tried again, it is
    # the same attempt only on the same thing. Unset for every other check.
    treatment: str = ""
    # Rolled twice (edge-reactions-and-sustain.md, 2.1): which edge it had, and the die not kept; unset for one die.
    edge: Literal["", "advantage", "disadvantage"] = ""
    other: int | None = None
    # Only when a perk acted (perks-and-styles.md, 4.2): the result before it did, and each perk with what it did.
    # ``band`` is always the final result, the one every other rule reads.
    first_band: Literal["", "strong", "success", "cost", "failure"] = ""
    perks: tuple[dict[str, str], ...] = ()


class HeroNameHeard(_Change):
    """These people have heard the hero's name: said to them or where they could hear it (Q-128). From now on they
    know it, and speak to the hero by it."""

    type: Literal["hero_name_heard"] = "hero_name_heard"
    npc_ids: tuple[str, ...] = Field(min_length=1)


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
