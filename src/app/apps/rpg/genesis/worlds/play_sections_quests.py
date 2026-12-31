"""The play sections' creatures and quests, and what a fact does to the world."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.apps.rpg.rules.combat.afflictions import KINDS as CONDITIONS, STRENGTH_MOST
from app.apps.rpg.rules.combat.distance import PACES, REACHES, SIZES
from app.apps.rpg.rules.combat.habits import HABITS
from app.apps.rpg.rules.action_points import BASE, FOE_LEAST, FOE_MOST, PRICE_LEAST, PRICE_MOST
from app.apps.rpg.rules.combat.tactics import TACTICS
from app.apps.rpg.rules.creature_kinds import Archetype, Kind
from app.apps.rpg.rules.ecology import Group, SiteKind, Terrain
from app.apps.rpg.rules.powers import leavings
from app.apps.rpg.rules.powers.contract import AREA_REACH, OWN_PRICE, REACH_MOST, SOURCES
from app.apps.rpg.rules.powers.harm import HarmKind

from .play_sections_nature import SeasonalGrounds
from .play_sections_people import _is_empty, _Section, FactValue, FactWrite, Price, QuestCondition
from .play_sections_rewards import QuestPromise


class LevelRange(_Section):
    """A creature type's lowest and highest level (enemies.md, 7)."""

    low: int = Field(ge=1, le=30)
    high: int = Field(ge=1, le=30)

    @model_validator(mode="after")
    def _ordered(self) -> "LevelRange":
        if self.high < self.low:
            raise ValueError("creature_levels_high_below_low")
        return self


PowerSource = Literal[SOURCES]  # type: ignore[valid-type]
PowerCondition = Literal[CONDITIONS]  # type: ignore[valid-type]
# How a creature fights on the map (fight-tactics.md, 6 and 9): how it likes to stand and move, whom it goes for, how many
# squares a side its body has, how far it strikes by hand, and how fast it walks.
Moves = Literal[HABITS]  # type: ignore[valid-type]
Tactics = Literal[TACTICS]  # type: ignore[valid-type]
Size = Literal[SIZES]  # type: ignore[valid-type]
Reach = Literal[REACHES]  # type: ignore[valid-type]
Pace = Literal[PACES]  # type: ignore[valid-type]


class CreatureStats(_Section):
    level: int = Field(ge=1, le=30)
    hp: int = Field(ge=1, le=1000)
    defense: int = Field(ge=1, le=40)
    damage_min: int = Field(ge=0, le=200)
    damage_max: int = Field(ge=1, le=200)
    accuracy_bonus: int = Field(default=0, ge=-5, le=20)
    xp_value: int = Field(default=25, ge=0, le=10_000)

    @model_validator(mode="after")
    def _range(self) -> "CreatureStats":
        if self.damage_max < self.damage_min:
            raise ValueError("creature_damage_max_below_min")
        return self


class CreatureAttack(_Section):
    """One of the ways a creature strikes (action-points.md, 6): what one such blow costs of its points, what it
    does, as written, and how often a turn holds it. It uses them in the order its author wrote them."""

    name: str = Field(min_length=1, max_length=80)
    points: int = Field(ge=PRICE_LEAST, le=PRICE_MOST)
    damage_min: int = Field(ge=0, le=200)
    damage_max: int = Field(ge=1, le=200)
    a_turn: int | None = Field(default=None, ge=1, le=7)
    mode: Literal["blow", "shot"] = "blow"
    pushes: int | None = Field(default=None, ge=1, le=leavings.PUSH_MOST)  # the squares it sends back whoever it hits

    @model_validator(mode="after")
    def _range(self) -> "CreatureAttack":
        if self.damage_max < self.damage_min:
            raise ValueError("creature_attack_damage_max_below_min")
        return self


class CreatureLeaves(_Section):
    """What a creature's power leaves on the ground of a fight, or the creature it calls to fight beside it
    (fight-tactics.md, 12). A barrier is an author's slip, told by its own code (``creature_findings``)."""

    kind: Literal[leavings.KINDS]  # type: ignore[valid-type]
    turns: int | None = Field(default=None, ge=1, le=leavings.TURNS_MOST)
    squares: Literal["one", "burst"] | int | None = None
    health: int | None = Field(default=None, ge=leavings.HEALTH_LEAST, le=leavings.HEALTH_MOST)
    sight: bool | None = None
    harm: HarmKind | None = None
    damage_min: int | None = Field(default=None, ge=1, le=leavings.HARM_LIMIT)
    damage_max: int | None = Field(default=None, ge=1, le=leavings.HARM_LIMIT)
    creature: str = Field(default="", max_length=160)  # the one that is called, by its id

    @model_validator(mode="after")
    def _by_its_kind(self) -> "CreatureLeaves":
        if (self.kind == leavings.SUMMON) != bool(self.creature):
            raise ValueError("creature_summoning_and_whom_it_calls_go_together")
        if self.kind == leavings.HAZARD:
            if self.harm is None:
                raise ValueError("creature_hazard_names_no_harm")
            if isinstance(self.squares, int):
                raise ValueError("creature_hazard_is_one_square_or_a_burst")
            if (self.damage_min or leavings.HARM_LEAST) > (self.damage_max or leavings.HARM_MOST):
                raise ValueError("creature_hazard_damage_max_below_min")
        return self


class CreaturePower(_Section):
    """One of a creature's powers (powers.md, 7): its source, its price in the creature's points, whom it takes, what it
    does (harm of a kind, a condition, or both; its damage as written is all of it; a push, or what it leaves on the
    ground: fight-tactics.md, 12) and the turns it rests after."""

    name: str = Field(min_length=1, max_length=80)
    power: PowerSource
    points: int = Field(default=OWN_PRICE, ge=PRICE_LEAST, le=PRICE_MOST)
    shape: Literal["one", "burst", "line", "around"] = "one"
    range: int | None = Field(default=None, ge=1, le=REACH_MOST)  # in squares; 6 when left out
    harm: HarmKind | None = None
    damage_min: int | None = Field(default=None, ge=0, le=200)
    damage_max: int | None = Field(default=None, ge=1, le=200)
    condition: PowerCondition | None = None
    strength: int | None = Field(default=None, ge=1, le=STRENGTH_MOST)  # of its condition; by its level when left out
    rest: int = Field(default=0, ge=0, le=6)
    pushes: int | None = Field(default=None, ge=1, le=leavings.PUSH_MOST)
    leaves: CreatureLeaves | None = None

    @model_validator(mode="after")
    def _whole(self) -> "CreaturePower":
        if self.damage_max is None and self.condition is None and self.pushes is None and self.leaves is None:
            raise ValueError("creature_power_does_nothing")
        if (self.damage_max is None) != (self.harm is None):
            raise ValueError("creature_power_damage_and_its_kind_go_together")
        if self.damage_max is not None and self.damage_max < (self.damage_min or 0):
            raise ValueError("creature_power_damage_max_below_min")
        if self.range is not None and self.shape in AREA_REACH:
            raise ValueError("creature_power_shape_has_its_own_reach")
        return self


def _attacks_hold(points: int | None, attacks: tuple[CreatureAttack, ...], powers: tuple[CreaturePower, ...] = ()) -> None:
    """Each of a creature's attacks can be paid for (action-points.md, 6), as each of its powers can."""
    if any(attack.points > (points or BASE) for attack in attacks):
        raise ValueError("creature_attack_dearer_than_its_points")
    if any(power.points > (points or BASE) for power in powers):
        raise ValueError("creature_power_dearer_than_its_points")


class CreatureHarm(_Section):
    """How a creature stands to the kinds of harm a power does, where it isn't as its kind would have it (powers.md, 4),
    each in one way; and whether it is alive, has a mind, or is a machine, where its kind doesn't say so."""

    untouched: tuple[HarmKind, ...] = ()
    resists: tuple[HarmKind, ...] = ()
    usual: tuple[HarmKind, ...] = ()
    weak: tuple[HarmKind, ...] = ()
    weak_effect: Literal["stun", "damage", "morale"] | None = None  # what its weakness does when struck; ``damage``
    alive: bool | None = None
    minded: bool | None = None
    machine: bool | None = None

    @model_validator(mode="after")
    def _one_way(self) -> "CreatureHarm":
        named = [*self.untouched, *self.resists, *self.usual, *self.weak]
        if len(named) != len(set(named)):
            raise ValueError("creature_harm_two_ways")
        return self


class CreaturePhase(_Section):
    """A stage of a boss fight (EV-2): below ``at`` of its health it fights harder, may call an ally, or lays its
    weakness bare; ``told`` is said when it begins. It may fight another way from then on (fight-tactics.md, 6); what it
    doesn't name stays."""

    at: float = Field(gt=0, lt=1)
    defense_bonus: int = Field(default=0, ge=-10, le=10)
    damage_bonus: int = Field(default=0, ge=-10, le=20)
    calls_ally: bool = False
    exposes_weakness: bool = False
    told: str = Field(default="", max_length=300)
    moves: Moves | None = None
    tactics: Tactics | None = None
    pace: Pace | None = None


class LootDrop(_Section):
    item_id: str = Field(min_length=1)
    chance: float = Field(gt=0, le=1)
    quantity: int = Field(default=1, ge=1, le=99)


class BestiaryPlay(BaseModel):
    """The play fields of a bestiary row; its lore fields (name, threat, traits, weakness) stay free-form."""

    model_config = ConfigDict(extra="allow", frozen=True)

    id: str = Field(min_length=1)
    stats: CreatureStats | None = None
    behaviour: Literal["fights", "flees_when_hurt", "calls_allies", "guards", "ambushes"] = "fights"
    loot: tuple[LootDrop, ...] = ()
    resists: tuple[str, ...] = ()  # what blunts its hurt: a weapon's material ("plain steel"; EV-2)
    harm: CreatureHarm | None = None  # how it stands to each kind of harm, and what it is (powers.md, 4)
    phases: tuple[CreaturePhase, ...] = Field(default=(), max_length=4)
    no_escape: bool = False  # a fight with it cannot be broken away from (a finale's)
    recovers: float | None = Field(default=None, ge=0, le=1)  # the share of its lost health it regains when left
    weakness_effect: Literal["stun", "damage", "morale"] | None = None  # what using its weakness does
    # Where it lives (enemies.md, 2): the habitat terrains and site kinds (closed lists), the regions it keeps to,
    # and whether it is one of a kind (never drawn at random, never a pack's).
    terrains: tuple[Terrain, ...] = ()
    site_kinds: tuple[SiteKind, ...] = ()
    regions: tuple[str, ...] = ()
    unique: bool = False
    # How common it is where it lives, its habit of company, and who joins it (enemies.md, 3 and 12).
    encounter_weight: Literal[1, 3, 6, 10] | None = None
    group: Group | None = None
    companions: tuple[str, ...] = ()
    # What it is, how it fights, and the levels it is met at (enemies.md, 6 and 7): derived when left out.
    kind: Kind | None = None
    archetype: Archetype | None = None
    levels: LevelRange | None = None
    # Its family, the rank it stands for in it, and its champions' names (enemies.md, 8).
    family: str = Field(default="", max_length=80)
    rank: Literal["young", "normal", "elder", "alpha"] | None = None
    champion_names: tuple[str, ...] = Field(default=(), max_length=12)
    # A boss's own: its signature item (one of the world's items) and what it says as its fight starts (section 10).
    signature: str = Field(default="", max_length=120)
    entrance: str = Field(default="", max_length=300)
    # How many action points it has (8 when left out), and the attacks it names, in the order it uses them; one that
    # names none strikes once a turn (action-points.md, 6).
    points: int | None = Field(default=None, ge=FOE_LEAST, le=FOE_MOST)
    attacks: tuple[CreatureAttack, ...] = Field(default=(), max_length=6)
    # Its powers, in the order it uses them (powers.md, 7), or the source of the world's it has one of.
    powers: tuple[CreaturePower, ...] = Field(default=(), max_length=4)
    power_user: PowerSource | None = None
    # The type of shots it carries and may leave a few of (ammunition.md, 6); one that shoots by its nature has none.
    ammunition: str = Field(default="", max_length=80)
    # The kind of illness its bite may give (disease-and-medicine.md, 13); "none" where its lore says one and it has none.
    carries: Literal["bite", "none"] | None = None
    # How it fights on the map (fight-tactics.md, 6 and 9): by its archetype and its size when left out.
    moves: Moves | None = None
    tactics: Tactics | None = None
    size: Size | None = None
    reach: Reach | None = None
    pace: Pace | None = None
    # Where it goes in some seasons, or the creature whose grounds it follows (living-nature.md, 3.1).
    grounds: tuple[SeasonalGrounds, ...] = Field(default=(), max_length=6)
    follows: str = Field(default="", max_length=120)
    tame: bool | None = None  # whether it can be won with food, whatever its kind (living-nature.md, 5 and 9)
    diet: Literal["meat", "plants", "both"] | None = None  # what it eats, and whether it eats as a large one does
    large: bool = False
    price_meals: int | None = Field(default=None, ge=1, le=500)  # sellers of animals have it, at so many meals
    bred: bool = False  # kept and sold only: never met in the wild

    @model_validator(mode="after")
    def _attacks(self) -> "BestiaryPlay":
        _attacks_hold(self.points, self.attacks, self.powers)
        return self


Needs = Literal["information", "work", "access", "item"]


class QuestWay(_Section):
    """One way to do a step: all of its conditions, what is told when it is taken (an ending's branch), and the facts
    it leaves. Its marks (real-people.md, 3), kept only when set: what it ``needs`` of the one person it talks to
    (who may want something first), how much (``weight``), whether that person was told to do it (``arranged``) or
    someone sent the hero (``sent_by``), the items it hands over (``gives``) and their ``price``, and whom it bears
    on (``concerns``), and which word of the hero's conduct opens it (``conduct``: conduct-and-character.md, 5)."""

    conditions: tuple[QuestCondition, ...] = Field(min_length=1, max_length=8)
    told: str = Field(default="", max_length=600)
    sets: tuple[FactWrite, ...] = Field(default=(), max_length=8)
    needs: Needs | None = Field(default=None, exclude_if=lambda needs: needs is None)
    weight: int | None = Field(default=None, ge=2, le=5, exclude_if=lambda weight: weight is None)
    arranged: bool = Field(default=False, exclude_if=lambda arranged: not arranged)
    sent_by: str = Field(default="", max_length=120, exclude_if=lambda sent_by: not sent_by)
    gives: tuple[str, ...] = Field(default=(), max_length=3, exclude_if=lambda gives: not gives)
    price: Price | None = Field(default=None, exclude_if=lambda price: price is None)
    concerns: tuple[str, ...] = Field(default=(), max_length=3, exclude_if=lambda concerns: not concerns)
    conduct: dict[str, str] = Field(default_factory=dict, max_length=1, exclude_if=lambda conduct: not conduct)

    def marks(self) -> dict[str, Any]:
        """The marks as the canon keeps them, beside the way's conditions."""
        return {key: value for key, value in self.model_dump(
            mode="json", include={"needs", "weight", "arranged", "sent_by", "gives", "price", "concerns", "conduct"}).items()}


class QuestStep(_Section):
    """A stage of a quest, done by any one of its ways (more than one: the quest branches there)."""

    id: str = Field(default="", max_length=120)
    summary: str = Field(min_length=1, max_length=600)
    ways: tuple[QuestWay, ...] = Field(min_length=1, max_length=8)


class QuestPlay(_Section):
    """How one of the world's quests is done; its title, objective, places and rewards stay its lore's. ``promises``:
    what each of those rewards is (after-hollowmere-plan.md, 5); a quest without them pays what their words name."""

    id: str = Field(min_length=1)
    giver_id: str = ""
    deadline_hours: float | None = Field(default=None, gt=0, le=24 * 60)
    steps: tuple[QuestStep, ...] = Field(default=(), max_length=30)
    sets: tuple[FactWrite, ...] = Field(default=(), max_length=8)  # what its completion leaves (an ending)
    requires: dict[str, FactValue] = Field(default_factory=dict)  # offered only while these facts hold
    forbids: dict[str, FactValue] = Field(default_factory=dict)  # and never while these do
    promises: tuple[QuestPromise, ...] = Field(default=(), max_length=20, exclude_if=_is_empty)


class PriceEffect(_Section):
    provider: str = ""
    region: str = ""
    percent: int = Field(ge=-100, le=500)
    why: str = Field(default="", max_length=120)

    @model_validator(mode="after")
    def _names_one(self) -> "PriceEffect":
        if bool(self.provider) == bool(self.region):
            raise ValueError("price_effect_names_a_provider_or_a_region")
        return self


class WaiveEffect(_Section):
    provider: str = Field(min_length=1)
    offer: str = Field(min_length=1, max_length=80)
    why: str = Field(default="", max_length=120)
    # Free each time for this many days after its condition came to hold (main-story.md); none: free once.
    days: int | None = Field(default=None, ge=1, le=90)


class ClosesEffect(_Section):
    provider: str = Field(min_length=1)


class PlaceEffect(_Section):
    location: str = Field(min_length=1)
    line: str = Field(min_length=1, max_length=400)


class WhereaboutsEffect(_Section):
    npc: str = Field(min_length=1)
    location: str = ""  # none: gone
    activity: str = Field(default="", max_length=200)
    # There only in these hours, and nowhere to be found in the others; both or neither, and they may pass midnight.
    from_hour: int | None = Field(default=None, ge=0, le=23)
    to_hour: int | None = Field(default=None, ge=1, le=24)

    @model_validator(mode="after")
    def _both_hours(self) -> WhereaboutsEffect:
        if (self.from_hour is None) != (self.to_hour is None):
            raise ValueError("from_hour and to_hour go together")
        return self


class PressureEffect(_Section):
    """A pressure moved once, when the effect's condition comes to hold (main-story.md, ``rules/pressures.py``)."""

    id: str = Field(min_length=1)
    delta: int = Field(ge=-25, le=25)


class StandingEffect(_Section):
    group: str = Field(min_length=1)
    delta: int = Field(ge=-100, le=100)


class QuestEffect(_Section):
    opens: str = ""
    closes: str = ""

    @model_validator(mode="after")
    def _names_one(self) -> "QuestEffect":
        if bool(self.opens) == bool(self.closes):
            raise ValueError("quest_effect_opens_or_closes_one_quest")
        return self


class CharacterEffect(_Section):
    """Who someone is moved one step (conduct-and-character.md, 6): a trait up or down by one, or a leaning towards
    ``for`` or ``against``, once each time the condition comes to hold."""

    npc: str = Field(min_length=1)
    trait: Literal["", "warmth", "caution", "greed", "candour", "temper"] = ""
    delta: Literal[-1, 0, 1] = 0
    leaning: Literal["", "mercy", "honesty", "law", "freedom", "gain", "loyalty", "daring", "caution"] = ""
    stance: Literal["", "for", "against"] = ""

    @model_validator(mode="after")
    def _one_step(self) -> "CharacterEffect":
        if bool(self.trait) == bool(self.leaning):
            raise ValueError("character_effect_moves_one_trait_or_one_leaning")
        if bool(self.trait) != bool(self.delta) or bool(self.leaning) != bool(self.stance):
            raise ValueError("character_effect_is_one_step")
        return self


class CaptiveEffect(_Section):
    """Somebody taken and held, once the condition comes to hold (stealth-and-intrigue.md, 15): at a place, by a group or
    by people of none, for a price or for one by their level. Whoever a law holds is kept by the law."""

    npc: str = Field(min_length=1)
    at: str = Field(min_length=1)
    by: str = ""
    ransom: int = Field(default=0, ge=0)


_EFFECTS = ("price", "waive", "closes", "place", "whereabouts", "standing", "quest", "pressure", "character", "captive")


class FactEffect(_Section):
    """What the world's facts change (EV-1): while ``when`` holds (every fact at its value; empty, always), one effect,
    read by the rule that owns it (``rules/consequences.py``); ``told`` is said when it comes to hold."""

    when: dict[str, FactValue] = Field(default_factory=dict)
    price: PriceEffect | None = None
    waive: WaiveEffect | None = None
    closes: ClosesEffect | None = None
    place: PlaceEffect | None = None
    whereabouts: WhereaboutsEffect | None = None
    standing: StandingEffect | None = None
    quest: QuestEffect | None = None
    pressure: PressureEffect | None = None
    character: CharacterEffect | None = None
    captive: CaptiveEffect | None = None
    told: str = Field(default="", max_length=600)

    @model_validator(mode="after")
    def _one_effect(self) -> "FactEffect":
        if sum(getattr(self, effect) is not None for effect in _EFFECTS) != 1:
            raise ValueError("fact_effect_has_one_effect")
        if (self.standing or self.quest or self.pressure or self.character or self.captive) and not self.when:
            raise ValueError("fact_effect_once_needs_a_condition")
        return self
