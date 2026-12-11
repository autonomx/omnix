"""What a world says about how it plays: its economy, its people's routines and knowledge, its pressures, how its
creatures fight and how its quests are done (RQ-2.0).

These are optional sections of a world revision's canon. A world that has them is played as its
author wrote it; one that does not is played from what launch infers from its lore
(``published_world_setup``), and the world model records which ("authored" or "derived") so
launch readiness can say so.

- ``canon.economy.providers``: who sells what, at what price and stock, and what they buy back.
- ``canon.routines``: each named person's day (where they are, hour by hour) and goals, with the beats by which they
  pursue them (EV-4).
- ``canon.knowledge``: what each person knows, and on what terms they share it.
- ``canon.pressures``: the forces the world's clock moves (a threat, a shortage, a feud).
- ``canon.bestiary[*]``: optional fighting numbers, behaviour and loot beside threat and weakness.
- ``canon.quests[*]``: optional steps (what doing it takes, stage by stage, with its branches, and the facts each way
  leaves: ``sets``), who gives it and its deadline, the facts it ``requires`` or ``forbids`` to be offered and those its
  completion ``sets``, beside its title and objective. A quest without steps is done by reaching its places
  (``rules/quest/arrival.py``); one with them, as ``rules/quest/progress.py`` judges them.

- ``canon.fact_effects``: what the world's facts change (evolution roadmap EV-1, ``rules/consequences.py``): each a
  condition on facts and one effect (a price, an offer given free once, a seller closed, a place's line, a group's
  standing, a quest opened or closed).
- ``canon.group_members``: who answers for each group, where the lore does not say.
- ``canon.budgets``: the level budgets (EV-2, ``rules/budgets.py``): a row per level, of what a hero of it should meet,
  carry and earn; a level the world leaves out is played from the derived row.

Older bundles carry none of these and import as before; the sections ride inside canon, so a
bundle that has them needs no new bundle version.

A world of the library is written in the world editor (RQ-4.1): its author's sections are a draft kept with the
world (``play_section_authoring``) that each publication writes into the new revision's canon
(``with_play_sections``). People, places, items, quests and creatures are the world's own as launch reads them
(``lore_sections.lore_rows``: the section where the world wrote one, else the entities of its kinds).
"""
from __future__ import annotations

import re
from typing import Annotated, Any, Literal, Mapping, get_args

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, model_validator

from app.apps.rpg.rules.budgets import LevelBudget
from app.apps.rpg.rules.contracts import ANYONE, CHECK_KINDS
from app.apps.rpg.rules.creature_kinds import Archetype, Kind
from app.apps.rpg.rules.ecology import Group, SiteKind, Terrain

from app.apps.rpg.rules.economy.currency import MOST_UNITS, parse_units
from app.apps.rpg.rules.quest.marks import way_marks

from .lore_sections import lore_rows

SECTIONS = ("economy", "routines", "knowledge", "pressures", "bestiary", "quests", "fact_effects", "group_members",
            "budgets")
ServiceKind = Literal["lodging", "meal", "drink", "shop_goods", "repair", "paid_information", "upgrade"]


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Price(_Section):
    gold: int = Field(default=0, ge=0)
    silver: int = Field(default=0, ge=0)
    copper: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _not_free(self) -> "Price":
        if not (self.gold or self.silver or self.copper):
            raise ValueError("price_must_not_be_zero")
        return self


class CurrencyUnitPlay(_Section):
    """One of the world's coins (world-economy.md, 3): its name and plural, and its worth in internal units."""

    id: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=40)
    plural: str = Field(default="", max_length=40)
    worth: int = Field(ge=1)


class WorldCurrency(_Section):
    """What the world calls its money: one to three coins, the smallest worth 1. Prices stay stored as internal units;
    this only names them."""

    units: tuple[CurrencyUnitPlay, ...] = Field(min_length=1, max_length=MOST_UNITS)

    @model_validator(mode="after")
    def _a_valid_set(self) -> "WorldCurrency":
        if parse_units(self.model_dump(mode="json")) is None:
            raise ValueError("currency_units_invalid")
        return self


class EconomyLaw(_Section):
    """One of the world's laws over trade (world-economy.md, section 12; ``rules/economy/laws.py`` checks it against
    the markets at launch): where it holds (a settlement's ``place`` or a ``region``) and what it names."""

    id: str = Field(default="", max_length=120)
    kind: Literal["market_tax", "customs", "licence", "ban", "embargo", "monopoly"]
    place: str = Field(default="", max_length=200)
    region: str = Field(default="", max_length=200)
    rate: float = Field(default=0, ge=0, le=0.5)
    price: int = Field(default=0, ge=0)
    group: str = Field(default="", max_length=40)
    definition: str = Field(default="", max_length=200)
    faction: str = Field(default="", max_length=200)
    holder: str = Field(default="", max_length=200)

    @model_validator(mode="after")
    def _somewhere(self) -> "EconomyLaw":
        if not (self.place or self.region):
            raise ValueError("law_needs_place_or_region")
        return self


class Material(_Section):
    item_id: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1, le=10)


class UpgradeRecipe(_Section):
    """What an ``upgrade`` takes (evolution roadmap EV-5): the gear it improves (by slot), the materials each tier
    takes, what each tier adds, and the last tier. The level's budgets bound the result (``rules/budgets.py``)."""

    slots: tuple[str, ...] = Field(min_length=1)
    materials: tuple[Material, ...] = ()
    per_tier: dict[str, int] = Field(default_factory=lambda: {"damage_max": 1, "armor": 1})
    max_tier: int = Field(default=3, ge=1, le=5)


class ShopOffer(_Section):
    offer_key: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    service: ServiceKind
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    price: Price
    item_id: str = ""
    stock: int | None = Field(default=None, ge=0)
    restock_per_day: int = Field(default=0, ge=0)
    recipe: UpgradeRecipe | None = None  # an upgrade's

    @model_validator(mode="after")
    def _goods_name_an_item(self) -> "ShopOffer":
        if self.service == "shop_goods" and not self.item_id:
            raise ValueError("shop_goods_offer_needs_item_id")
        if self.service == "upgrade" and self.recipe is None:
            raise ValueError("upgrade_offer_needs_recipe")
        return self


class BuyBack(_Section):
    item_types: tuple[str, ...] = ()
    price_fraction: float = Field(default=0.5, ge=0.0, le=1.0)


class ProviderEconomy(_Section):
    provider_id: str = Field(min_length=1)
    location_id: str = ""
    sells: tuple[ShopOffer, ...] = ()
    buys: BuyBack | None = None


SLEEP_WORDS = re.compile(r"\b(sleeps?|sleeping|asleep|in bed|abed|slumber(s|ing)?)\b", re.I)


def sleep_state(activity: str) -> str:
    """A routine step's state (crime-and-law.md, 6), as the world's derivation reads an authored activity: ``asleep``
    for sleep ("sleeps", "asleep", "in bed"), else ``awake``. Read once, at launch and at the upgrade; after that
    only the field is read."""
    return "asleep" if SLEEP_WORDS.search(activity or "") else "awake"


class RoutineStep(_Section):
    from_hour: int = Field(ge=0, le=23)
    to_hour: int = Field(ge=1, le=24)
    location_id: str = Field(min_length=1)
    activity: str = Field(default="", max_length=160)
    state: Literal["awake", "asleep"] = "awake"  # a closed marker (crime-and-law.md, 6); derived when unwritten

    @model_validator(mode="before")
    @classmethod
    def _derived_state(cls, value: Any) -> Any:
        if isinstance(value, Mapping) and not value.get("state"):
            return {**value, "state": sleep_state(str(value.get("activity") or ""))}
        return value

    @model_validator(mode="after")
    def _forward(self) -> "RoutineStep":
        if self.to_hour <= self.from_hour:
            raise ValueError("routine_step_must_end_after_it_starts")
        return self


def _fact_value(raw: Any) -> Any:
    """The world editor writes a fact's value as text: ``true``/``false`` and whole numbers are what they say, so
    a value written ``true`` matches a fact that holds ``True``."""
    if isinstance(raw, str):
        word = raw.strip()
        if word in {"true", "false"}:
            return word == "true"
        if re.fullmatch(r"-?\d+", word):
            return int(word)
    return raw


FactValue = Annotated[bool | int | str, BeforeValidator(_fact_value)]
_FACT_ID = r"^[a-z0-9][a-z0-9_:.-]*$"


class FactWrite(_Section):
    """A world fact a way or an ending leaves (EV-1), and the author's line for it ("What has changed")."""

    fact: str = Field(min_length=1, max_length=120, pattern=_FACT_ID)
    value: FactValue = True
    told: str = Field(default="", max_length=600)


class BeatMove(_Section):
    """Where a beat takes its person: a place they keep to from then on, or, with none, away for good."""

    location: str = ""
    activity: str = Field(default="", max_length=160)


class GoalBeat(_Section):
    """A step toward a goal (evolution roadmap EV-4, ``rules/routines.py``). Beats are reached in order, each with
    ``chance`` a day once its condition holds: the facts of ``when``, a place the hero has been (``visited``), and the
    day of the campaign (``after_day``). It may set facts, move its person (``move``) and send word about
    (``rumour``, told at ``told_at``: by default where its person keeps and the goal's place)."""

    id: str = Field(min_length=1, max_length=120, pattern=_FACT_ID)
    chance: float = Field(default=0.5, ge=0.0, le=1.0)
    when: dict[str, FactValue] = Field(default_factory=dict)
    visited: str = ""
    after_day: int = Field(default=0, ge=0)
    sets: tuple[FactWrite, ...] = Field(default=(), max_length=8)
    move: BeatMove | None = None
    rumour: str = Field(default="", max_length=600)
    told_at: tuple[str, ...] = Field(default=(), max_length=6)


class NpcGoal(_Section):
    goal_id: str = Field(min_length=1)
    summary: str = Field(min_length=1, max_length=300)
    priority: int = Field(default=1, ge=1, le=5)
    topics: tuple[str, ...] = ()
    location_id: str = ""
    beats: tuple[GoalBeat, ...] = Field(default=(), max_length=12)

    @model_validator(mode="after")
    def _beats_named_once(self) -> "NpcGoal":
        if len({beat.id for beat in self.beats}) != len(self.beats):
            raise ValueError("goal_beat_named_twice")
        return self


class NpcRoutine(_Section):
    npc_id: str = Field(min_length=1)
    schedule: tuple[RoutineStep, ...] = ()
    goals: tuple[NpcGoal, ...] = ()


class KnowledgeFact(_Section):
    fact_id: str = Field(min_length=1)
    text: str = Field(min_length=1, max_length=600)
    shares: Literal["freely", "for_price", "when_trusted", "never"] = "freely"
    price: Price | None = None
    trust_needed: int = Field(default=0, ge=0, le=100)
    topics: tuple[str, ...] = ()
    # Shared, it may start a game master's story (docs/rpg/design/dynamic-quests.md, 1): kept only when set.
    hook: bool = Field(default=False, exclude_if=lambda hook: not hook)
    # How much it is worth to the hero (2 to 5: a person may want something for it), and whom it bears on (people,
    # groups or places; real-people.md, 2): kept only when set.
    weight: int | None = Field(default=None, ge=2, le=5, exclude_if=lambda weight: weight is None)
    concerns: tuple[str, ...] = Field(default=(), max_length=3, exclude_if=lambda concerns: not concerns)

    @model_validator(mode="after")
    def _priced(self) -> "KnowledgeFact":
        if self.shares == "for_price" and self.price is None:
            raise ValueError("fact_shared_for_price_needs_price")
        return self


class NpcKnowledge(_Section):
    npc_id: str = Field(min_length=1)
    facts: tuple[KnowledgeFact, ...] = ()


class PressureLever(_Section):
    # What pulls it (rules/pressures.py): each creature of a kind felled, a quest completed, or a fact a decision
    # wrote ("fact:<id>", or "fact:<id>=<value>"; EV-1).
    action: str = Field(min_length=1, max_length=120, pattern=r"^(defeat|quest|fact):\S+$")
    effect: Literal["lower", "raise"]
    amount: float = Field(gt=0, le=100)


class WorldPressure(_Section):
    pressure_id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=600)
    region_id: str = Field(min_length=1)
    # The region dimension it bears on (the causal runtime's region dimensions).
    dimension: Literal["political_stability", "trade_access", "resource_access", "population_index"] = "political_stability"
    severity: float = Field(default=40.0, ge=0, le=100)
    trend: Literal["escalating", "contained", "volatile", "stable"] = "escalating"
    escalation_threshold: float = Field(default=75.0, ge=0, le=100)
    resolution_threshold: float = Field(default=15.0, ge=0, le=100)
    levers: tuple[PressureLever, ...] = ()

    @model_validator(mode="after")
    def _thresholds(self) -> "WorldPressure":
        if self.resolution_threshold >= self.escalation_threshold:
            raise ValueError("pressure_resolution_threshold_must_be_below_escalation")
        return self


class LevelRange(_Section):
    """A creature type's lowest and highest level (enemies.md, 7)."""

    low: int = Field(ge=1, le=30)
    high: int = Field(ge=1, le=30)

    @model_validator(mode="after")
    def _ordered(self) -> "LevelRange":
        if self.high < self.low:
            raise ValueError("creature_levels_high_below_low")
        return self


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


class CreaturePhase(_Section):
    """A stage of a boss fight (EV-2): below ``at`` of its health it fights harder, may call an ally, or lays its
    weakness bare; ``told`` is said when it begins."""

    at: float = Field(gt=0, lt=1)
    defense_bonus: int = Field(default=0, ge=-10, le=10)
    damage_bonus: int = Field(default=0, ge=-10, le=20)
    calls_ally: bool = False
    exposes_weakness: bool = False
    told: str = Field(default="", max_length=300)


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


ConditionKind = Literal["reach", "talk", "hold", "defeat", "check", "companion", "give", "fact", "regard"]
_CONDITION_KINDS: tuple[str, ...] = get_args(ConditionKind)


class QuestCondition(_Section):
    """One thing a quest's step asks: ``reach`` a place, ``talk`` to someone (about one of ``about``'s words, when
    given), ``hold`` an item, ``defeat`` ``count`` of a creature, pass a ``check`` (its kind, ``rules/checks.py``,
    against ``target`` when named), have a ``companion`` (someone, or ``anyone``) in the party, ``give`` an item (to
    ``target`` when named), have a world ``fact`` hold ``value``, or be thought of by someone (``regard``) at least
    ``at_least`` (dynamic-quests.md, 8)."""

    kind: ConditionKind
    subject: str = Field(min_length=1, max_length=120)
    about: tuple[str, ...] = ()
    count: int = Field(default=1, ge=1, le=50)
    target: str = ""
    value: FactValue = True  # a ``fact`` condition's value
    at_least: int = Field(default=0, ge=-100, le=100)  # a ``regard`` condition's least regard


Needs = Literal["information", "work", "access", "item"]


class QuestWay(_Section):
    """One way to do a step: all of its conditions, what is told when it is taken (an ending's branch), and the facts
    it leaves. Its marks (real-people.md, 3), kept only when set: what it ``needs`` of the one person it talks to
    (who may want something first), how much (``weight``), whether that person was told to do it (``arranged``) or
    someone sent the hero (``sent_by``), the items it hands over (``gives``) and their ``price``, and whom it bears
    on (``concerns``)."""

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

    def marks(self) -> dict[str, Any]:
        """The marks as the canon keeps them, beside the way's conditions."""
        return {key: value for key, value in self.model_dump(
            mode="json", include={"needs", "weight", "arranged", "sent_by", "gives", "price", "concerns"}).items()}


class QuestStep(_Section):
    """A stage of a quest, done by any one of its ways (more than one: the quest branches there)."""

    id: str = Field(default="", max_length=120)
    summary: str = Field(min_length=1, max_length=600)
    ways: tuple[QuestWay, ...] = Field(min_length=1, max_length=8)


class QuestPlay(_Section):
    """How one of the world's quests is done; its title, objective, places and rewards stay its lore's."""

    id: str = Field(min_length=1)
    giver_id: str = ""
    deadline_hours: float | None = Field(default=None, gt=0, le=24 * 60)
    steps: tuple[QuestStep, ...] = Field(default=(), max_length=30)
    sets: tuple[FactWrite, ...] = Field(default=(), max_length=8)  # what its completion leaves (an ending)
    requires: dict[str, FactValue] = Field(default_factory=dict)  # offered only while these facts hold
    forbids: dict[str, FactValue] = Field(default_factory=dict)  # and never while these do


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


_EFFECTS = ("price", "waive", "closes", "place", "whereabouts", "standing", "quest", "pressure")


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
    told: str = Field(default="", max_length=600)

    @model_validator(mode="after")
    def _one_effect(self) -> "FactEffect":
        if sum(getattr(self, effect) is not None for effect in _EFFECTS) != 1:
            raise ValueError("fact_effect_has_one_effect")
        if (self.standing is not None or self.quest is not None or self.pressure is not None) and not self.when:
            raise ValueError("fact_effect_once_needs_a_condition")
        return self


class GroupMembers(_Section):
    """Who answers for a group in conversation, where the lore does not say (EV-1)."""

    group_id: str = Field(min_length=1)
    members: tuple[str, ...] = Field(min_length=1, max_length=50)


class Watch(_Section):
    """Who keeps the peace at a place or settlement (real-people.md, 4, version 2): the people who answer a call for
    the guard there, and the group whose standing a report costs. Its group makes it a law (crime-and-law.md, 3):
    ``jail_id`` its cells (a place of its settlement), ``strictness`` how sharp its notice and fines, ``corrupt``
    whether its guards take bribes."""

    location_id: str = Field(min_length=1)
    npc_ids: tuple[str, ...] = Field(min_length=1, max_length=8)
    group_id: str = ""
    jail_id: str = ""
    strictness: Literal["lax", "normal", "strict"] = "normal"
    corrupt: bool = False


class EconomyFair(_Section):
    """A fair of the world's (world-economy.md, section 11): where, the day of the year it opens and its days."""

    place: str = Field(min_length=1, max_length=200)
    day_of_year: int = Field(ge=1, le=1000)
    days: int = Field(default=3, ge=1, le=7)


ECONOMY_GROUPS = ("food", "drink", "fuel", "cloth", "metal", "timber", "stone", "tools", "arms", "armour", "medicine",
                  "luxury", "livestock", "materials")


class WorldPlaySections(_Section):
    currency: WorldCurrency | None = None
    providers: tuple[ProviderEconomy, ...] = ()
    laws: tuple[EconomyLaw, ...] = ()
    seasonal: tuple[str, ...] | None = None  # the groups made by the seasons; None: the genre's default
    fairs: tuple[EconomyFair, ...] | None = None  # None: two a year in each city
    routines: tuple[NpcRoutine, ...] = ()
    knowledge: tuple[NpcKnowledge, ...] = ()
    pressures: tuple[WorldPressure, ...] = ()
    bestiary: tuple[BestiaryPlay, ...] = ()
    quests: tuple[QuestPlay, ...] = ()
    fact_effects: tuple[FactEffect, ...] = ()
    group_members: tuple[GroupMembers, ...] = ()
    budgets: tuple[LevelBudget, ...] = ()
    watch: tuple[Watch, ...] = ()
    travel: dict[str, Any] | None = None  # its era, rides and lines (travel-modes.md, 3), checked by rules/lines.py
    authored: tuple[str, ...] = ()


def _mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _rows(value: Any) -> list[Any]:
    return list(value) if isinstance(value, (list, tuple)) else []


def _error_code(error: ValidationError) -> str:
    errors = error.errors()
    first: Mapping[str, Any] = errors[0] if errors else {}
    location = ".".join(str(part) for part in first.get("loc") or ())
    message = str(first.get("msg") or "invalid").removeprefix("Value error, ")
    return f"{location}:{message}" if location else message


_BESTIARY_PLAY = ("stats", "behaviour", "loot", "resists", "phases", "no_escape", "recovers", "weakness_effect",
                  "terrains", "site_kinds", "regions", "unique", "encounter_weight", "group", "companions", "kind",
                  "archetype", "levels", "family", "rank", "champion_names",
                  "signature", "entrance")
_QUEST_PLAY = ("steps", "giver_id", "deadline_hours", "sets", "requires", "forbids")


def _condition_play(condition: Mapping[str, Any]) -> dict[str, Any]:
    """A condition as the canon keeps it (``{"defeat": id, "count": 3}``) in the editor's shape."""
    kind = next((key for key in _CONDITION_KINDS if condition.get(key)), "")
    about = condition.get("about")
    return {"kind": kind, "subject": str(condition.get(kind) or ""),
            **({"about": [str(word) for word in (about if isinstance(about, (list, tuple)) else [about]) if word]}
               if about else {}),
            **({"count": condition["count"]} if condition.get("count") else {}),
            **({"target": str(condition["target"])} if condition.get("target") else {}),
            **({"value": condition["value"]} if kind == "fact" and "value" in condition else {}),
            **({"at_least": condition["at_least"]} if kind == "regard" and condition.get("at_least") else {})}


def _step_play(step: Mapping[str, Any]) -> dict[str, Any]:
    if _rows(step.get("any_of")):
        ways: list[Any] = [way if isinstance(way, (list, tuple)) or (isinstance(way, Mapping) and "all_of" in way) else [way]
                for way in _rows(step["any_of"])]
    else:
        ways = [_rows(step.get("all_of") or step.get("conditions"))]
    plays = []
    for way in ways:
        told, sets = "", []
        if isinstance(way, Mapping) and "all_of" in way:  # a way with its own telling, and the facts it leaves
            told, sets = str(way.get("told") or ""), _rows(way.get("sets"))
            way = _rows(way.get("all_of"))
        elif len(ways) == 1:
            told, sets = str(step.get("told") or ""), _rows(step.get("sets"))
        marks = (way_marks(step, len(plays)) if isinstance(ways[len(plays)], Mapping) or len(ways) == 1 else {})
        plays.append({"conditions": [_condition_play(_mapping(row)) for row in way], **({"told": told} if told else {}),
                      **({"sets": sets} if sets else {}), **marks})
    return {"id": step.get("id") or "", "summary": step.get("summary"), "ways": plays}


def quest_play_of(row: Mapping[str, Any]) -> dict[str, Any]:
    """A canon quest row's play fields in the editor's shape (``QuestPlay``)."""
    return {"id": row.get("id"),
            **{key: row[key] for key in ("giver_id", "deadline_hours", "sets", "requires", "forbids") if row.get(key)},
            "steps": [_step_play(_mapping(step)) for step in _rows(row.get("steps"))]}


def _condition_canon(condition: QuestCondition) -> dict[str, Any]:
    return {condition.kind: condition.subject, **({"about": list(condition.about)} if condition.about else {}),
            **({"count": condition.count} if condition.kind == "defeat" and condition.count > 1 else {}),
            **({"target": condition.target} if condition.kind in {"check", "give"} and condition.target else {}),
            **({"value": condition.value} if condition.kind == "fact" else {}),
            **({"at_least": condition.at_least} if condition.kind == "regard" else {})}


def quest_canon_fields(play: QuestPlay) -> dict[str, Any]:
    """A quest's play fields as the canon keeps them and ``rules/quest/progress.py`` reads them: a step of one way
    is ``all_of`` its conditions; of several, ``any_of`` them (each a condition, or a list that must all hold)."""
    steps = []
    for step in play.steps:
        ways = [[_condition_canon(condition) for condition in way.conditions] for way in step.ways]
        if len(ways) == 1:
            steps.append({"id": step.id, "summary": step.summary, "all_of": ways[0],
                          **({"told": step.ways[0].told} if step.ways[0].told else {}),
                          **({"sets": _facts(step.ways[0].sets)} if step.ways[0].sets else {}),
                          **step.ways[0].marks()})
            continue
        any_of: list[Any] = [
            {"all_of": way, **({"told": play_way.told} if play_way.told else {}),
             **({"sets": _facts(play_way.sets)} if play_way.sets else {}), **play_way.marks()}
            if play_way.told or play_way.sets or play_way.marks() else way[0] if len(way) == 1 else way
            for way, play_way in zip(ways, step.ways)]
        steps.append({"id": step.id, "summary": step.summary, "any_of": any_of})
    return {**({"steps": steps} if steps else {}), **({"giver_id": play.giver_id} if play.giver_id else {}),
            **({"deadline_hours": play.deadline_hours} if play.deadline_hours is not None else {}),
            **({"sets": _facts(play.sets)} if play.sets else {}),
            **{key: dict(getattr(play, key)) for key in ("requires", "forbids") if getattr(play, key)}}


def _facts(rows: tuple[FactWrite, ...]) -> list[dict[str, Any]]:
    return [row.model_dump(mode="json") for row in rows]


def _quest_plays(row: Mapping[str, Any]) -> bool:
    return any(row.get(key) for key in _QUEST_PLAY)


def _edits_as_a_section(row: Mapping[str, Any]) -> bool:
    """Whether a canon quest's play fields read as the section (else the editor cannot show them)."""
    try:
        QuestPlay.model_validate(quest_play_of(row))
    except ValidationError:
        return False
    return True


def _plays(row: Mapping[str, Any]) -> bool:
    """A bestiary row that says how its creature fights (numbers, behaviour or loot), beside its lore."""
    return any(row.get(key) for key in _BESTIARY_PLAY)


def parse_play_sections(canon: Mapping[str, Any]) -> tuple[WorldPlaySections, tuple[str, ...]]:
    """The world's play sections and what is wrong with them (``play_section_invalid:...``); absent ones are empty."""

    canon = _mapping(canon)
    findings: list[str] = []
    parsed: dict[str, Any] = {}
    authored: list[str] = []

    def parse(section: str, model: type[BaseModel], rows: list[Any]) -> tuple[Any, ...]:
        result = []
        for index, row in enumerate(rows):
            try:
                result.append(model.model_validate(row))
            except ValidationError as error:
                findings.append(f"play_section_invalid:{section}[{index}]:{_error_code(error)}")
        return tuple(result)

    currency = _mapping(canon.get("economy")).get("currency")
    if isinstance(currency, Mapping) and "units" in currency:  # the lore's words about money are no section
        try:
            parsed["currency"] = WorldCurrency.model_validate(currency)
            authored.append("currency")
        except ValidationError as error:
            findings.append(f"play_section_invalid:economy.currency:{_error_code(error)}")
    providers = _rows(_mapping(canon.get("economy")).get("providers"))
    if providers:
        parsed["providers"] = parse("economy.providers", ProviderEconomy, providers)
        authored.append("economy")
    laws = _rows(_mapping(canon.get("economy")).get("laws"))
    if laws:
        parsed["laws"] = parse("economy.laws", EconomyLaw, laws)
    seasonal = _mapping(canon.get("economy")).get("seasonal")
    if isinstance(seasonal, list):  # world-economy.md, 11: [] is a world without seasons
        unknown = [str(group) for group in seasonal if str(group) not in ECONOMY_GROUPS]
        findings += [f"play_section_invalid:economy.seasonal:{group[:40]}" for group in unknown]
        parsed["seasonal"] = tuple(str(group) for group in seasonal if str(group) in ECONOMY_GROUPS)
    fairs = _mapping(canon.get("economy")).get("fairs")
    if isinstance(fairs, list):
        parsed["fairs"] = parse("economy.fairs", EconomyFair, _rows(fairs))
    for section, model in (("routines", NpcRoutine), ("knowledge", NpcKnowledge), ("pressures", WorldPressure)):
        rows = _rows(canon.get(section))
        if rows:
            parsed[section] = parse(section, model, rows)
            authored.append(section)
    bestiary = [row for row in _rows(canon.get("bestiary")) if isinstance(row, Mapping)]
    parsed["bestiary"] = parse("bestiary", BestiaryPlay, bestiary)
    if any(_plays(row) for row in bestiary):
        authored.append("bestiary")
    quests = [quest_play_of(row) for row in _rows(canon.get("quests")) if isinstance(row, Mapping) and _quest_plays(row)]
    if quests:
        parsed["quests"] = parse("quests", QuestPlay, quests)
        authored.append("quests")
    for section, section_model in (("fact_effects", FactEffect), ("group_members", GroupMembers), ("budgets", LevelBudget),
                                   ("watch", Watch)):
        rows = _rows(canon.get(section))
        if rows:
            parsed[section] = parse(section, section_model, rows)
            authored.append(section)
    travel = canon.get("travel")
    if isinstance(travel, Mapping) and travel:
        parsed["travel"] = dict(travel)
        authored.append("travel")
    return WorldPlaySections(**parsed, authored=tuple(authored)), tuple(findings)


def _ids(canon: Mapping[str, Any], section: str) -> set[str]:
    return {str(row.get("id") or "") for row in lore_rows(canon, section)} - {""}


def _gear_findings(canon: Mapping[str, Any], sections: WorldPlaySections) -> list[str]:
    """An item's authored property its kind may not carry, and a unique one a shop offers (gear-and-items.md
    section 5): either keeps the world from publishing."""
    from app.apps.rpg.rules.interactions.gear_items import derived

    world = {"gear_words": _mapping(canon.get("gear_words"))}
    found: list[str] = []
    unique: set[str] = set()
    for item in lore_rows(canon, "items"):
        item_id = str(_mapping(item).get("id") or "").strip()
        if not item_id:
            continue
        gear = derived(world, _mapping(item))
        found += [f"item_property_refused:{item_id}:{prop}" for prop in gear.get("dropped") or ()]
        if gear.get("unique"):
            unique.add(item_id)
    for provider in sections.providers:
        found += [f"play_section_unique_offered:economy:{offer.item_id}" for offer in provider.sells
                  if offer.item_id in unique]
    return found


def play_section_findings(
    canon: Mapping[str, Any],
    *,
    location_ids: set[str],
    region_ids: set[str],
) -> tuple[str, ...]:
    """Release findings: invalid sections, and authored references to people, places or items the world lacks."""

    sections, findings = parse_play_sections(canon)
    canon = _mapping(canon)
    npc_ids = _ids(canon, "characters")
    item_ids = _ids(canon, "items")
    unknown: list[str] = []

    def place(section: str, location_id: str) -> None:
        if location_id and location_id not in location_ids:
            unknown.append(f"play_section_unknown_place:{section}:{location_id}")

    for provider in sections.providers:
        if provider.provider_id not in npc_ids:
            unknown.append(f"play_section_unknown_person:economy:{provider.provider_id}")
        place("economy", provider.location_id)
        for offer in provider.sells:
            if offer.item_id and offer.item_id not in item_ids:
                unknown.append(f"play_section_unknown_item:economy:{offer.item_id}")
    for routine in sections.routines:
        if routine.npc_id not in npc_ids:
            unknown.append(f"play_section_unknown_person:routines:{routine.npc_id}")
        for step in routine.schedule:
            place("routines", step.location_id)
        for goal in routine.goals:
            place("routines", goal.location_id)
            for beat in goal.beats:
                place("routines", beat.visited)
                place("routines", beat.move.location if beat.move is not None else "")
                for told_at in beat.told_at:
                    place("routines", told_at)
    for knowledge in sections.knowledge:
        if knowledge.npc_id not in npc_ids:
            unknown.append(f"play_section_unknown_person:knowledge:{knowledge.npc_id}")
    creature_ids = _ids(canon, "bestiary")
    quest_ids = _ids(canon, "quests")
    for pressure in sections.pressures:
        if pressure.region_id not in region_ids and pressure.region_id not in location_ids:
            unknown.append(f"play_section_unknown_place:pressures:{pressure.region_id}")
        for lever in pressure.levers:
            kind, _, subject = lever.action.partition(":")
            if kind != "fact" and subject not in (creature_ids if kind == "defeat" else quest_ids):
                unknown.append(f"play_section_unknown_lever:pressures:{lever.action}")
    for creature in sections.bestiary:
        for drop in creature.loot:
            if drop.item_id not in item_ids:
                unknown.append(f"play_section_unknown_item:bestiary:{drop.item_id}")
    unknown += _gear_findings(canon, sections)
    known = {"reach": (location_ids, "place"), "talk": (npc_ids, "person"), "hold": (item_ids, "item"),
             "defeat": (creature_ids, "creature"), "companion": (npc_ids | {ANYONE}, "person"),
             "check": (set(CHECK_KINDS), "check"), "give": (item_ids, "item"), "regard": (npc_ids, "person")}
    group_ids = _ids(canon, "groups") | {str(_mapping(row).get("id") or "") for row in _rows(canon.get("factions"))}
    for effect in sections.fact_effects:
        seller = next((getattr(effect, kind).provider for kind in ("price", "waive", "closes")
                       if getattr(effect, kind) is not None and getattr(effect, kind).provider), "")
        if seller and seller not in npc_ids:
            unknown.append(f"play_section_unknown_person:fact_effects:{seller}")
        if effect.price is not None and effect.price.region and effect.price.region not in region_ids:
            unknown.append(f"play_section_unknown_place:fact_effects:{effect.price.region}")
        if effect.place is not None:
            place("fact_effects", effect.place.location)
        if effect.whereabouts is not None:
            place("fact_effects", effect.whereabouts.location)
            if effect.whereabouts.npc not in npc_ids:
                unknown.append(f"play_section_unknown_person:fact_effects:{effect.whereabouts.npc}")
        if effect.standing is not None and effect.standing.group not in group_ids:
            unknown.append(f"play_section_unknown_group:fact_effects:{effect.standing.group}")
        if effect.pressure is not None and effect.pressure.id not in {pressure.pressure_id for pressure in sections.pressures}:
            unknown.append(f"play_section_unknown_pressure:fact_effects:{effect.pressure.id}")
        if effect.quest is not None and (effect.quest.opens or effect.quest.closes) not in quest_ids:
            unknown.append(f"play_section_unknown_quest:fact_effects:{effect.quest.opens or effect.quest.closes}")
    for members in sections.group_members:
        if members.group_id not in group_ids:
            unknown.append(f"play_section_unknown_group:group_members:{members.group_id}")
        unknown += [f"play_section_unknown_person:group_members:{npc}" for npc in members.members if npc not in npc_ids]
    for watch in sections.watch:
        place("watch", watch.location_id)
        if watch.jail_id:
            place("watch", watch.jail_id)
        unknown += [f"play_section_unknown_person:watch:{npc}" for npc in watch.npc_ids if npc not in npc_ids]
        if watch.group_id and watch.group_id not in group_ids:
            unknown.append(f"play_section_unknown_group:watch:{watch.group_id}")
    unknown += _people_findings(canon, sections, npc_ids=npc_ids, item_ids=item_ids, group_ids=group_ids,
                                location_ids=location_ids)
    for quest in sections.quests:
        if quest.id not in quest_ids:
            unknown.append(f"play_section_unknown_quest:quests:{quest.id}")
        if quest.giver_id and quest.giver_id not in npc_ids:
            unknown.append(f"play_section_unknown_person:quests:{quest.giver_id}")
        for quest_step in quest.steps:
            for condition in (condition for way in quest_step.ways for condition in way.conditions):
                ids, what = known.get(condition.kind, (None, ""))
                if ids is not None and condition.subject not in ids:
                    unknown.append(f"play_section_unknown_{what}:quests:{condition.subject}")
                if condition.target and condition.target not in npc_ids | location_ids | item_ids | creature_ids:
                    unknown.append(f"play_section_unknown_target:quests:{condition.target}")
                if condition.kind == "give" and condition.target and condition.target not in npc_ids:
                    unknown.append(f"play_section_unknown_person:quests:{condition.target}")
                if condition.kind == "fact" and not re.match(_FACT_ID, condition.subject):
                    unknown.append(f"play_section_bad_fact:quests:{condition.subject}")
    return tuple(sorted(set((*findings, *unknown))))


def _s_id(row: Any) -> str:
    return str(_mapping(row).get("id") or "").strip()


def _people_findings(canon: Mapping[str, Any], sections: WorldPlaySections, *, npc_ids: set[str], item_ids: set[str],
                     group_ids: set[str], location_ids: set[str]) -> list[str]:
    """What is wrong with the real people's marks (real-people.md, 1 and 3): a way's marks by the rule a package's
    fold also uses (``rules/quest/marks.marks_problem``); a quest's item that is also someone's ware; a fact's or way's
    ``concerns`` naming nothing of the world; and an authored profile that cannot stand."""
    from app.apps.rpg.rules.dialogue.profiles import checked_profile
    from app.apps.rpg.rules.quest.marks import marks_problem, people_named

    found: list[str] = []
    wares = {offer.item_id for provider in sections.providers for offer in provider.sells if offer.item_id}
    concerned = npc_ids | group_ids | location_ids
    for quest in _rows(_mapping(canon).get("quests")):
        quest = _mapping(quest)
        earlier: set[str] = set()  # who an earlier step's ways name: whom ``sent_by`` may name
        for step_index, step in enumerate(_rows(quest.get("steps"))):
            step = _mapping(step)
            ways = _rows(step.get("any_of")) or [step.get("all_of") or step.get("conditions")]
            named: set[str] = set()
            for index, way in enumerate(ways):
                conditions = [_mapping(row) for row in _rows(_mapping(way).get("all_of") if isinstance(way, Mapping)
                                                             and "all_of" in way else way if isinstance(way, list)
                                                             else [way])]
                problem = marks_problem(step, index if _rows(step.get("any_of")) else 0, conditions, people=npc_ids,
                                        items=item_ids, earlier=set(earlier))
                named |= people_named(conditions)
                if problem:
                    found.append(f"play_section_bad_marks:quests:{quest.get('id')}:{step_index}:{index}:{problem}")
                marks = way_marks(step, index if _rows(step.get("any_of")) else 0)
                found += [f"play_section_quest_item_sold:quests:{item}" for item in _rows(marks.get("gives"))
                          if marks.get("needs") == "item" and item in wares]
                found += [f"play_section_unknown_concern:quests:{row}" for row in _rows(marks.get("concerns"))
                          if row not in concerned]
            earlier |= named
    for knowledge in sections.knowledge:
        for fact in knowledge.facts:
            found += [f"play_section_unknown_concern:knowledge:{row}" for row in fact.concerns if row not in concerned]
    world = {"npcs": dict.fromkeys(npc_ids, {}), "groups": dict.fromkeys(group_ids, {}),
             "locations": dict.fromkeys(location_ids, {}), "items": [{"id": item} for item in item_ids]}
    characters = lore_rows(canon, "characters")
    # A profile names no secret of the world's, anyone's (as the fold checks a written one), not only its own person's.
    world_secrets = [secret for character in characters for secret in _rows(character.get("secrets"))
                     if isinstance(secret, str)]
    quest_ids = {_s_id(row) for row in _rows(_mapping(canon).get("quests"))} - {""}
    for character in characters:
        recruitable, own = str(character.get("recruitable") or "").strip(), str(character.get("personal_story") or "").strip()
        if recruitable and recruitable not in ("never", "story"):  # party.md, 1
            found.append(f"play_section_bad_recruitable:characters:{character.get('id')}:{recruitable}")
        if own and own not in quest_ids:  # party.md, 7: one of the world's quests
            found.append(f"play_section_unknown_quest:characters:{character.get('id')}:{own}")
        wanted_by = character.get("wanted_by")
        if wanted_by is not None and not _wanted_by_ok(wanted_by, sections):  # crime-and-law.md, 14
            found.append(f"play_section_bad_wanted_by:characters:{character.get('id')}")
        if character.get("profile") is None:
            continue
        _, reason = checked_profile(_mapping(character.get("profile")), world, world_secrets)
        if reason:
            found.append(f"play_section_bad_profile:characters:{character.get('id')}:{reason}")
    laws = {f"faction:{row.group_id}" for row in sections.watch if row.group_id}
    for quest in _rows(_mapping(canon).get("quests")):  # a pardon quest names a law with a watch (crime-and-law.md, 11)
        pardon = _mapping(quest).get("pardon")
        if pardon is not None and pardon not in laws:
            found.append(f"play_section_bad_pardon:quests:{_s_id(quest)}")
    return found


def _wanted_by_ok(value: Any, sections: WorldPlaySections) -> bool:
    """A person's ``wanted_by``: a law with a watch row (``faction:<group>``), a reward of 1 to 500 meals, and
    whether only alive will do."""
    if not isinstance(value, Mapping):
        return False
    laws = {f"faction:{row.group_id}" for row in sections.watch if row.group_id}
    reward = value.get("reward_meals")
    return (value.get("law_id") in laws and isinstance(reward, int) and not isinstance(reward, bool)
            and 1 <= reward <= 500 and isinstance(value.get("alive_only", True), bool))


def authorship(sections: WorldPlaySections) -> dict[str, str]:
    """Each section's source for launch readiness: ``authored`` by the world, or ``derived`` from its lore."""
    return {section: ("authored" if section in sections.authored else "derived") for section in SECTIONS}


class EconomyDraft(_Section):
    currency: WorldCurrency | None = None
    providers: tuple[ProviderEconomy, ...] = ()


class CreaturePlay(_Section):
    """How one of the world's creatures fights; a field left out is taken from its lore."""

    id: str = Field(min_length=1)
    stats: CreatureStats | None = None
    behaviour: Literal["fights", "flees_when_hurt", "calls_allies", "guards", "ambushes"] | None = None
    resists: tuple[str, ...] = ()  # what blunts its hurt: a weapon's material ("plain steel"; EV-2)
    phases: tuple[CreaturePhase, ...] = Field(default=(), max_length=4)
    no_escape: bool = False  # a fight with it cannot be broken away from (a finale's)
    recovers: float | None = Field(default=None, ge=0, le=1)  # the share of its lost health it regains when left
    weakness_effect: Literal["stun", "damage", "morale"] | None = None  # what using its weakness does
    loot: tuple[LootDrop, ...] = ()
    terrains: tuple[Terrain, ...] = ()  # where it lives (enemies.md, 2)
    site_kinds: tuple[SiteKind, ...] = ()
    regions: tuple[str, ...] = ()
    unique: bool = False
    encounter_weight: Literal[1, 3, 6, 10] | None = None  # how common, its company (enemies.md, 3 and 12)
    group: Group | None = None
    companions: tuple[str, ...] = ()
    kind: Kind | None = None  # what it is, how it fights, its levels (enemies.md, 6 and 7)
    archetype: Archetype | None = None
    levels: LevelRange | None = None
    family: str = Field(default="", max_length=80)  # its family, its rank in it, its champions' names (8)
    rank: Literal["young", "normal", "elder", "alpha"] | None = None
    champion_names: tuple[str, ...] = Field(default=(), max_length=12)
    signature: str = Field(default="", max_length=120)  # a boss's signature item and entrance line (section 10)
    entrance: str = Field(default="", max_length=300)


class PlaySectionsDraft(_Section):
    """What a world's author wrote of how it plays, as the world editor keeps it. Once saved it is the whole of
    it: a section left empty is played from the world's lore."""

    economy: EconomyDraft = EconomyDraft()
    routines: tuple[NpcRoutine, ...] = ()
    knowledge: tuple[NpcKnowledge, ...] = ()
    pressures: tuple[WorldPressure, ...] = ()
    bestiary: tuple[CreaturePlay, ...] = ()
    # None: a draft saved before quests were a section, which leaves the canon's quests as they are.
    quests: tuple[QuestPlay, ...] | None = None
    fact_effects: tuple[FactEffect, ...] = ()
    group_members: tuple[GroupMembers, ...] = ()
    budgets: tuple[LevelBudget, ...] = ()
    watch: tuple[Watch, ...] = ()  # who keeps the peace, and under which law (crime-and-law.md, section 3)
    # Its era, rides and lines (travel-modes.md, sections 3 and 4); None leaves the canon's as they are.
    travel: dict[str, Any] | None = None


def draft_findings(document: Any) -> tuple[PlaySectionsDraft | None, tuple[str, ...]]:
    """The draft, or what is wrong with it (``play_section_invalid:<where>:<why>``, one per error)."""
    try:
        return PlaySectionsDraft.model_validate(document), ()
    except ValidationError as error:
        findings = []
        for detail in error.errors():
            location = ".".join(str(part) for part in detail.get("loc") or ())
            message = str(detail.get("msg") or "invalid").removeprefix("Value error, ")
            findings.append(f"play_section_invalid:{location}:{message}")
        return None, tuple(findings)


def _dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json", exclude_none=True)


def play_sections_document(canon: Mapping[str, Any]) -> dict[str, Any]:
    """The sections a revision's canon carries, as the editor's draft (the rows that are valid)."""
    sections, _findings = parse_play_sections(canon)
    plays = []
    for row in _rows(_mapping(canon).get("bestiary")):
        if isinstance(row, Mapping) and _plays(row):
            candidate = {key: row[key] for key in ("id", *_BESTIARY_PLAY) if row.get(key)}
            try:
                plays.append(_dump(CreaturePlay.model_validate(candidate)))
            except ValidationError:
                continue
    return {
        "economy": {**({"currency": _dump(sections.currency)} if sections.currency else {}),
                    "providers": [_dump(row) for row in sections.providers]},
        "routines": [_dump(row) for row in sections.routines],
        "knowledge": [_dump(row) for row in sections.knowledge],
        "pressures": [_dump(row) for row in sections.pressures],
        "bestiary": plays,
        "quests": [_dump(row) for row in sections.quests],
        "fact_effects": [_dump(row) for row in sections.fact_effects],
        "group_members": [_dump(row) for row in sections.group_members],
        "budgets": [_dump(row) for row in sections.budgets],
        "watch": [_dump(row) for row in sections.watch],
        **({"travel": dict(sections.travel)} if sections.travel else {}),
    }


def with_play_sections(canon: Mapping[str, Any], draft: PlaySectionsDraft) -> dict[str, Any]:
    """``canon`` with the author's sections in place of its own: a section the draft leaves empty is removed (played
    from the lore), and each creature keeps its lore with the draft's numbers, behaviour and loot beside it."""
    canon = dict(canon)
    economy = {key: value for key, value in _mapping(canon.get("economy")).items()
               if key != "providers" and not (key == "currency" and isinstance(value, Mapping) and "units" in value)}
    if draft.economy.currency is not None:
        economy["currency"] = _dump(draft.economy.currency)
    if draft.economy.providers:
        economy["providers"] = [_dump(row) for row in draft.economy.providers]
    if economy:
        canon["economy"] = economy
    else:
        canon.pop("economy", None)
    for section in ("routines", "knowledge", "pressures", "fact_effects", "group_members", "budgets", "watch"):
        rows = getattr(draft, section)
        if rows:
            canon[section] = [_dump(row) for row in rows]
        else:
            canon.pop(section, None)
    if draft.travel is not None:  # the world's rides and lines (travel-modes.md, section 3)
        if draft.travel:
            canon["travel"] = dict(draft.travel)
        else:
            canon.pop("travel", None)
    plays = {row.id: row for row in draft.bestiary}
    if plays or "bestiary" in canon:
        creatures = []
        for row in lore_rows(canon, "bestiary"):
            lore = {key: value for key, value in row.items() if key not in _BESTIARY_PLAY}
            play = plays.pop(str(row.get("id") or ""), None)
            creatures.append({**lore, **({key: value for key, value in _dump(play).items() if key != "id"}
                                         if play is not None else {})})
        canon["bestiary"] = creatures  # a creature the world lacks is left out (unknown_creatures names it)
    quests = {row.id: row for row in draft.quests or ()}
    if draft.quests is not None and (quests or any(_quest_plays(row) for row in lore_rows(canon, "quests"))):
        rows = []
        for row in lore_rows(canon, "quests"):
            quest_play = quests.pop(str(row.get("id") or ""), None)
            if quest_play is None and _quest_plays(row) and not _edits_as_a_section(row):
                rows.append(row)  # steps the editor cannot show (findings name them) are kept, never dropped
                continue
            lore = {key: value for key, value in row.items() if key not in _QUEST_PLAY}
            rows.append({**lore, **(quest_canon_fields(quest_play) if quest_play is not None else {})})
        canon["quests"] = rows  # a quest the world lacks is left out (unknown_creatures names it)
    return canon


def unknown_creatures(canon: Mapping[str, Any], draft: PlaySectionsDraft) -> tuple[str, ...]:
    """The draft's creatures and quests ``canon`` does not have (``play_section_unknown_creature:bestiary:<id>``,
    ``play_section_unknown_quest:quests:<id>``): ``with_play_sections`` has nowhere to put them."""
    creatures, quests = _ids(canon, "bestiary"), _ids(canon, "quests")
    return tuple(sorted([*(f"play_section_unknown_creature:bestiary:{row.id}" for row in draft.bestiary
                           if row.id not in creatures),
                         *(f"play_section_unknown_quest:quests:{row.id}" for row in draft.quests or ()
                           if row.id not in quests)]))


__all__ = [
    "SECTIONS",
    "BestiaryPlay",
    "CreaturePlay",
    "CreatureStats",
    "EconomyDraft",
    "EconomyLaw",
    "KnowledgeFact",
    "NpcGoal",
    "NpcKnowledge",
    "NpcRoutine",
    "PlaySectionsDraft",
    "ProviderEconomy",
    "QuestCondition",
    "QuestPlay",
    "QuestStep",
    "QuestWay",
    "RoutineStep",
    "ShopOffer",
    "WorldPlaySections",
    "WorldPressure",
    "authorship",
    "draft_findings",
    "parse_play_sections",
    "play_section_findings",
    "play_sections_document",
    "quest_canon_fields",
    "quest_play_of",
    "unknown_creatures",
    "with_play_sections",
]
