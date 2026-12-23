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
  standing, a quest opened or closed, who a person is moved one step).
- ``canon.deed_facts``: the facts the hero's deeds outside a quest leave (delayed-consequences.md, 5; ``rules/deeds.py``):
  each a deed of a closed list, whom it is done to, and its ``sets``.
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
from collections.abc import Iterable
from typing import Annotated, Any, Literal, Mapping, get_args

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, model_validator

from app.apps.rpg.rules.budgets import LevelBudget
from app.apps.rpg.rules.combat.afflictions import KINDS as CONDITIONS, STRENGTH_MOST
from app.apps.rpg.rules.combat.points import BASE, FOE_LEAST, FOE_MOST, PRICE_LEAST, PRICE_MOST
from app.apps.rpg.rules.contracts import ANYONE, CHECK_KINDS
from app.apps.rpg.rules.creature_kinds import Archetype, Kind
from app.apps.rpg.rules.deeds import DeedKind
from app.apps.rpg.rules.ecology import Group, SiteKind, Terrain

from app.apps.rpg.rules.economy.currency import MOST_UNITS, parse_units
from app.apps.rpg.rules.powers.contract import AREA_REACH, OWN_PRICE, REACH_MOST, SOURCES
from app.apps.rpg.rules.powers.harm import HarmKind

from .lore_sections import lore_location_rows, lore_rows

SECTIONS = ("economy", "routines", "knowledge", "pressures", "bestiary", "quests", "fact_effects", "deed_facts",
            "group_members", "budgets")
# The canon's mark that its things name their prices in points (action-points.md, 3), set as a world is begun or
# forged; only publishing reads it. A world without it plays at the kinds' prices.
NAMES_PRICES = "names_prices"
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
    # What the step is (undertakings.md, section 3): a closed marker that ``rules/occupation.work_of`` reads, kept only
    # when written; travel is no kind (it is worked out from the roads), and sleep stays in ``state``
    kind: Literal["work", "home", "leisure", "duty"] | None = Field(default=None, exclude_if=lambda kind: kind is None)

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


LATER_DAYS = 120  # the longest a fact may wait for its day (delayed-consequences.md, Q-866)
_Days = Annotated[int, Field(strict=True, ge=1, le=LATER_DAYS)]
_LATER_FIELDS = ("id", "told_at", "because", "silent", "hint", "unless", "needs_alive")


def _is_empty(value: Any) -> bool:
    return not value


class FactWrite(_Section):
    """A world fact a way, an ending or a beat leaves (EV-1), and the author's line for it ("What has changed").

    With ``after_days`` it waits for its day (delayed-consequences.md, 3): it has an ``id``, says what the hero hears
    (``told``), where (``told_at``: places, or ``hero``) and why (``because``), or is ``silent``; ``hint`` foreshadows
    it, and it is dropped when one of ``unless`` holds that day or ``needs_alive`` is dead."""

    fact: str = Field(min_length=1, max_length=120, pattern=_FACT_ID)
    value: FactValue = True
    told: str = Field(default="", max_length=600)
    # a beat's fact: how far its word carries the fact (news-and-reputation.md, 6 and 12); None: ``near``
    told_to: Literal["here", "near", "far", "distant"] | None = Field(default=None,
                                                                      exclude_if=lambda band: band is None)
    after_days: _Days | tuple[_Days, _Days] | None = Field(default=None, exclude_if=lambda days: days is None)
    id: str = Field(default="", max_length=120, pattern=r"^([a-z0-9][a-z0-9_:.-]*)?$", exclude_if=_is_empty)
    told_at: Literal["hero"] | Annotated[tuple[str, ...], Field(min_length=1, max_length=6)] | None = Field(
        default=None, exclude_if=lambda places: places is None)
    because: str = Field(default="", max_length=300, exclude_if=_is_empty)
    silent: bool = Field(default=False, exclude_if=_is_empty)
    hint: str = Field(default="", max_length=300, exclude_if=_is_empty)
    unless: dict[str, FactValue] = Field(default_factory=dict, exclude_if=_is_empty)
    needs_alive: str = Field(default="", max_length=120, exclude_if=_is_empty)

    @property
    def waits(self) -> tuple[int, int]:
        """The least and the most days it waits; none, for one written at once."""
        if self.after_days is None:
            return 0, 0
        return self.after_days if isinstance(self.after_days, tuple) else (self.after_days, self.after_days)

    @model_validator(mode="after")
    def _one_shape(self) -> "FactWrite":
        if self.after_days is None:
            if any(getattr(self, field) for field in _LATER_FIELDS):
                raise ValueError("only_a_later_fact_has_these_fields")
            return self
        if not self.id:
            raise ValueError("a_later_fact_needs_an_id")
        if self.waits[0] > self.waits[1]:
            raise ValueError("after_days_out_of_order")
        if self.told_to is not None:
            raise ValueError("a_later_fact_has_no_told_to")
        said = (bool(self.told.strip()), self.told_at is not None, bool(self.because.strip()))
        if self.silent and any(said):
            raise ValueError("a_silent_fact_is_not_told")
        if not self.silent and not all(said):
            raise ValueError("a_later_fact_says_told_told_at_and_because")
        if len(self.told) > 400:
            raise ValueError("a_later_fact_line_too_long")
        return self


class DeedFacts(_Section):
    """What the hero does to someone outside a quest, and the facts it leaves (delayed-consequences.md, 5): the first
    time they do ``deed`` to ``who`` (left out: to anyone), once in a campaign."""

    id: str = Field(min_length=1, max_length=120, pattern=_FACT_ID)
    deed: DeedKind
    who: str = Field(default="", max_length=120)
    sets: tuple[FactWrite, ...] = Field(min_length=1, max_length=8)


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
    # how far its word travels, by weight (news-and-reputation.md, 4 and 12); None: 2
    reach: int | None = Field(default=None, ge=1, le=5, exclude_if=lambda reach: reach is None)

    @model_validator(mode="after")
    def _no_hints(self) -> "GoalBeat":
        if any(row.hint for row in self.sets):
            raise ValueError("a_beats_fact_has_no_hint")  # a beat has no scene to say it in
        return self


class GoalHire(_Section):
    """A goal the person will pay someone to see done (guilds-and-fixers.md, 7, Q-320): ``pay`` in the world's meals,
    ``done_when`` one quest condition (``defeat``, ``hold``, ``fact``, ``reach`` or ``check``), and the ``level`` its
    work is made for (none: read from the condition)."""

    pay: int = Field(ge=1, le=2000)
    done_when: "QuestCondition"
    level: int | None = Field(default=None, ge=1, le=50, exclude_if=lambda level: level is None)

    @model_validator(mode="after")
    def _one_kind(self) -> "GoalHire":
        if self.done_when.kind not in HIRE_KINDS:
            raise ValueError("hire_condition_kind")
        return self


HIRE_KINDS = frozenset({"defeat", "hold", "fact", "reach", "check"})


class NpcGoal(_Section):
    goal_id: str = Field(min_length=1)
    summary: str = Field(min_length=1, max_length=300)
    priority: int = Field(default=1, ge=1, le=5)
    topics: tuple[str, ...] = ()
    location_id: str = ""
    beats: tuple[GoalBeat, ...] = Field(default=(), max_length=12)
    hire: GoalHire | None = Field(default=None, exclude_if=lambda hire: hire is None)  # a hireable goal (Q-320)
    # What the person wants from life, of the closed list (npc-lives.md, section 3), or ``none``; what it is ``of``,
    # typed by its kind; and who may be told (``shares``). Kept only when set.
    aspires: Literal["", "none", "learn_trade", "better_work", "own_place", "pass_it_on", "make_peace"] = Field(
        default="", exclude_if=lambda aspires: not aspires)
    of: dict[str, str] = Field(default_factory=dict, exclude_if=lambda of: not of)
    shares: Literal["", "freely", "when_trusted", "never"] = Field(default="", exclude_if=lambda shares: not shares)

    @model_validator(mode="after")
    def _beats_named_once(self) -> "NpcGoal":
        if len({beat.id for beat in self.beats}) != len(self.beats):
            raise ValueError("goal_beat_named_twice")
        if self.aspires and self.beats:  # two things would be moving it (npc-lives.md, section 3)
            raise ValueError("goal_aspires_and_beats")
        return self


class RoutineJob(_Section):
    """What a person's work is, where it can't be told from the rest (undertakings.md, section 3): ``for``, the person
    or group they work for when that isn't whoever trades from the place (their own id: they work for themselves)."""

    model_config = ConfigDict(extra="forbid", frozen=True, validate_by_name=True, validate_by_alias=True,
                              serialize_by_alias=True)

    for_: str = Field(default="", alias="for", max_length=160)


class NpcRoutine(_Section):
    npc_id: str = Field(min_length=1)
    schedule: tuple[RoutineStep, ...] = ()
    goals: tuple[NpcGoal, ...] = ()
    job: RoutineJob | None = Field(default=None, exclude_if=lambda job: job is None)

    @model_validator(mode="after")
    def _one_aspiration(self) -> "NpcRoutine":
        if sum(1 for goal in self.goals if goal.aspires) > 1:  # at most one goal of a person marked (section 3)
            raise ValueError("routine_marks_two_aspirations")
        return self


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


PowerSource = Literal[SOURCES]
PowerCondition = Literal[CONDITIONS]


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

    @model_validator(mode="after")
    def _range(self) -> "CreatureAttack":
        if self.damage_max < self.damage_min:
            raise ValueError("creature_attack_damage_max_below_min")
        return self


class CreaturePower(_Section):
    """One of a creature's powers (powers.md, 7): its source, its price in the creature's points, whom it takes, what it
    does (harm of a kind, a condition, or both; its damage as written is all of it) and the turns it rests after."""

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

    @model_validator(mode="after")
    def _whole(self) -> "CreaturePower":
        if self.damage_max is None and self.condition is None:
            raise ValueError("creature_power_does_nothing")
        if (self.damage_max is None) != (self.harm is None):
            raise ValueError("creature_power_damage_and_its_kind_go_together")
        if self.damage_max is not None and self.damage_max < (self.damage_min or 0):
            raise ValueError("creature_power_damage_max_below_min")
        if self.range is not None and self.shape in AREA_REACH:
            raise ValueError("creature_power_shape_has_its_own_reach")
        return self


def _attacks_hold(points: int | None, attacks: tuple[CreatureAttack, ...], powers: tuple[CreaturePower, ...] = ()) -> None:
    """A creature's attacks are all blows or all shots, for now, and each can be paid for (action-points.md, 6), as
    each of its powers can."""
    if len({attack.mode for attack in attacks}) > 1:
        raise ValueError("creature_attacks_mix_blows_and_shots")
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

    @model_validator(mode="after")
    def _attacks(self) -> "BestiaryPlay":
        _attacks_hold(self.points, self.attacks, self.powers)
        return self


# ``member``: the hero is a member of a broker, at ``grade`` or above when named (guilds-and-fixers.md, 14).
ConditionKind = Literal["reach", "talk", "hold", "defeat", "check", "companion", "give", "fact", "regard", "member",
                        "guise", "freed"]
_CONDITION_KINDS: tuple[str, ...] = get_args(ConditionKind)


class QuestCondition(_Section):
    """One thing a quest's step asks: ``reach`` a place, ``talk`` to someone (about one of ``about``'s words, when
    given), ``hold`` an item, ``defeat`` ``count`` of a creature, pass a ``check`` (its kind, ``rules/checks.py``,
    against ``target`` when named), have a ``companion`` (someone, or ``anyone``) in the party, ``give`` an item (to
    ``target`` when named), have a world ``fact`` hold ``value``, or be thought of by someone (``regard``) at least
    ``at_least`` (dynamic-quests.md, 8), or talk to ``target`` while they take the hero for one of a group or a trade
    (``guise``: stealth-and-intrigue.md, 7), or someone held be free (``freed``: section 15)."""

    kind: ConditionKind
    subject: str = Field(min_length=1, max_length=120)
    about: tuple[str, ...] = ()
    count: int = Field(default=1, ge=1, le=50)
    target: str = ""
    value: FactValue = True  # a ``fact`` condition's value
    at_least: int = Field(default=0, ge=-100, le=100)  # a ``regard`` condition's least regard
    grade: str = Field(default="", max_length=40, exclude_if=lambda grade: not grade)  # a ``member`` condition's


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


class GroupMembers(_Section):
    """Who answers for a group in conversation, where the lore does not say (EV-1)."""

    group_id: str = Field(min_length=1)
    members: tuple[str, ...] = Field(min_length=1, max_length=50)


class Licence(_Section):
    """What a watch sells leave to use a forbidden power under, and for how much (meals x1000; two meals for none)."""

    name: str = Field(default="", max_length=80)
    price: int | None = Field(default=None, ge=1, le=1_000_000)


class Watch(_Section):
    """Who keeps the peace at a place or settlement (real-people.md, 4, version 2): the people who answer a call for
    the guard there, and the group whose standing a report costs. Its group makes it a law (crime-and-law.md, 3):
    ``jail_id`` its cells (a place of its settlement), ``strictness`` how sharp its notice and fines, ``corrupt``
    whether its guards take bribes, ``court_id`` where it hears a case and who judges there (stealth-and-intrigue.md, 13:
    ``judge_id``, or an office of its government), ``court_name`` what the court is called. ``forbids``: the sources of power its law bars (powers.md, 9), and ``licence`` the
    leave it sells for them, or "none" where nobody may."""

    location_id: str = Field(min_length=1)
    npc_ids: tuple[str, ...] = Field(min_length=1, max_length=8)
    group_id: str = ""
    jail_id: str = ""
    strictness: Literal["lax", "normal", "strict"] = "normal"
    corrupt: bool = False
    forbids: tuple[Literal[*SOURCES], ...] = Field(default=(), max_length=4)
    licence: Licence | Literal["none"] | None = None
    court_id: str = ""
    judge_id: str = ""
    judge_office: str = ""
    court_name: str = Field(default="", max_length=80)


# Brokers of paid work (docs/rpg/design/guilds-and-fixers.md, sections 4 and 5): a world's guild, fixer, sheriff's office.
BROKER_WORD_KEYS = ("broker", "keeper", "job", "jobs", "board", "grade", "renown", "join", "member", "report")
BROKER_SOURCES = ("authored", "pressure", "master", "shortage", "haul", "wanted", "person", "story")
BROKER_PERKS = ("discount", "access", "intel")


class BrokerGrade(_Section):
    """One grade of a broker's ladder: its id and the world's label, the renown it starts at, the hero level its work
    is made for, and (certified only) whether promotion to it asks a test job."""

    id: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=80)
    renown: int = Field(ge=0, le=100000)
    level: int = Field(ge=1, le=50)
    test: bool = False


class BrokerLadder(_Section):
    """``certified``: the grade is stored, and promotions are offered and taken; ``reputed``: the grade is read from
    renown. 3 to 10 grades, lowest first, floors from 0 and levels strictly rising; ``story_from``, the grade story
    jobs begin at ("" none)."""

    kind: Literal["certified", "reputed"] = "certified"
    grades: tuple[BrokerGrade, ...] = Field(min_length=3, max_length=10)
    story_from: str = ""

    @model_validator(mode="after")
    def _rising(self) -> "BrokerLadder":
        if len({grade.id for grade in self.grades}) != len(self.grades):
            raise ValueError("broker_grade_named_twice")
        if self.grades[0].renown != 0:
            raise ValueError("broker_first_floor_not_zero")
        if any(lower.renown >= upper.renown or lower.level >= upper.level
               for lower, upper in zip(self.grades, self.grades[1:])):
            raise ValueError("broker_grades_not_rising")
        if self.kind == "reputed" and any(grade.test for grade in self.grades):
            raise ValueError("broker_test_on_reputed_ladder")
        if self.story_from and self.story_from not in {grade.id for grade in self.grades}:
            raise ValueError("broker_unknown_story_grade")
        return self


class BrokerJoining(_Section):
    """What joining asks, every one listed required (section 6): a ``fee`` in meals, a ``test`` job, an
    ``introduction`` by a member who trusts the hero, ``standing`` neutral or better with the group, a ``level``."""

    fee: int = Field(default=0, ge=0, le=1000)
    test: bool = False
    introduction: bool = False
    standing: bool = False
    level: int = Field(default=0, ge=0, le=50)


class BrokerPerk(_Section):
    """A perk at a grade and above (section 12): a shop's ``discount`` (``percent``, at most 20), ``access`` to the
    broker's restricted places, or ``intel`` in a job's notice."""

    kind: Literal["discount", "access", "intel"]
    grade: str = Field(min_length=1, max_length=40)
    shop_id: str = ""
    percent: int = Field(default=10, ge=1, le=20)
    location_ids: tuple[str, ...] = Field(default=(), max_length=6)


class BrokerJob(_Section):
    """An authored job template (section 7): its grade, its conditions (a step each, then the report unless
    ``report`` is false), its pay in meals (0: the pay formula) and payer (a treasury, or a person who holds an
    account; none: the mint), the days a listing lasts, and whether it is quiet or a promotion's test."""

    id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=120)
    notice: str = Field(default="", max_length=600)
    grade: str = Field(min_length=1, max_length=40)
    conditions: tuple[QuestCondition, ...] = Field(min_length=1, max_length=4)
    report: bool = True
    pay: int = Field(default=0, ge=0, le=5000)
    payer: str = ""
    lapse_days: int = Field(default=7, ge=1, le=60)
    deadline_hours: int | None = Field(default=None, ge=1, le=24 * 60)
    quiet: bool = False
    test: bool = False


class Broker(_Section):
    """A world's broker of paid work (section 4): its group, keepers and workers, where its board is, the settlements
    it serves, how jobs reach the hero (``board``, ``keeper`` or ``message``), its ladder, what joining asks, its cut,
    open jobs, rivals, perks, the world's words for it, the sources it lists and its authored jobs."""

    id: str = Field(pattern=r"^broker:[a-z0-9][a-z0-9:_.-]*$", max_length=120)
    name: str = Field(min_length=1, max_length=120)
    group_id: str = Field(min_length=1, max_length=120)
    keeper_ids: tuple[str, ...] = Field(min_length=1, max_length=4)
    worker_ids: tuple[str, ...] = Field(default=(), max_length=8)
    location_ids: tuple[str, ...] = Field(default=(), max_length=4)
    serves: tuple[str, ...] = Field(default=(), max_length=12)
    channel: Literal["board", "keeper", "message"] = "board"
    ladder: BrokerLadder
    joining: BrokerJoining = BrokerJoining()
    cut: int = Field(default=10, ge=0, le=30)
    open_jobs: bool = True
    rivals: tuple[str, ...] = Field(default=(), max_length=6)
    perks: tuple[BrokerPerk, ...] = Field(default=(), max_length=8)
    words: dict[str, str] = Field(default_factory=dict)
    sources: dict[str, int] = Field(default_factory=dict)
    jobs: tuple[BrokerJob, ...] = Field(default=(), max_length=24)

    @model_validator(mode="after")
    def _consistent(self) -> "Broker":
        grades = {grade.id for grade in self.ladder.grades}
        if self.channel != "message" and not self.location_ids:
            raise ValueError("broker_board_without_place")
        if any(perk.grade not in grades for perk in self.perks) or any(job.grade not in grades for job in self.jobs):
            raise ValueError("broker_unknown_grade")
        if len({job.id for job in self.jobs}) != len(self.jobs):
            raise ValueError("broker_job_named_twice")
        if any(job.test and self.ladder.kind != "certified" for job in self.jobs):
            raise ValueError("broker_test_on_reputed_ladder")
        if any(key not in BROKER_WORD_KEYS and not (key.startswith("source:") and key[7:] in BROKER_SOURCES)
               or not (0 < len(value) <= 80) for key, value in self.words.items()):
            raise ValueError("broker_unknown_word")
        if any(key not in BROKER_SOURCES or not 0 <= weight <= 10 for key, weight in self.sources.items()):
            raise ValueError("broker_unknown_source")
        if self.id in self.rivals:
            raise ValueError("broker_own_rival")
        return self


class EconomyFair(_Section):
    """A fair of the world's (world-economy.md, section 11): where, the day of the year it opens and its days."""

    place: str = Field(min_length=1, max_length=200)
    day_of_year: int = Field(ge=1, le=1000)
    days: int = Field(default=3, ge=1, le=7)


ECONOMY_GROUPS = ("food", "drink", "fuel", "cloth", "metal", "timber", "stone", "tools", "arms", "armour", "medicine",
                  "luxury", "livestock", "materials")


class WordMeans(_Section):
    """A world's means of word (news-and-reputation.md, section 12): its name, its divisor on days, and its coverage:
    every settlement (``all``) or the named ones, and whether it joins covered settlements no open route joins."""

    name: str = Field(default="", max_length=80)
    divisor: int = Field(default=1, ge=1, le=30)
    coverage: Literal["all"] | tuple[str, ...] = "all"
    bypass: bool = False


class WordWords(_Section):
    """A world's words for word (news-and-reputation.md, section 12), in its author's words: what its people call each
    fame level and each trait, what its crier is called, and its means of word (none: its era's)."""

    levels: dict[str, str] = Field(default_factory=dict)
    traits: dict[str, str] = Field(default_factory=dict)
    crier: str = Field(default="", max_length=80)
    means: WordMeans | None = Field(default=None, exclude_if=lambda means: means is None)

    @model_validator(mode="after")
    def _known_words(self) -> "WordWords":
        from app.apps.rpg.rules.word.reputation import LEVELS, TRAIT_LIST

        if set(self.levels) - {name for _, name in LEVELS if name != "unknown"}:
            raise ValueError("word_level_unknown")
        if set(self.traits) - set(TRAIT_LIST):
            raise ValueError("word_trait_unknown")
        if any(not word.strip() or len(word) > 60 for word in (*self.levels.values(), *self.traits.values())):
            raise ValueError("word_words_length")
        return self

    def written(self) -> bool:
        return bool(self.levels or self.traits or self.crier.strip() or self.means is not None)


def _word_dump(words: WordWords) -> dict[str, Any]:
    """The words as kept: only what the author wrote."""
    return words.model_dump(mode="json", exclude_none=True, exclude_defaults=True)


class ConductLabel(_Section):
    """A world's own single scale for what the hero's deeds say of them (conduct-and-character.md, 5; Q-794): its two
    ends, the low one first, up to three words on each side, the mildest first, and how much each of the four scales
    counts in it (below 0: the other way). Worked out from the four each time, never stored."""

    ends: tuple[Annotated[str, Field(min_length=1, max_length=40)], Annotated[str, Field(min_length=1, max_length=40)]]
    low: tuple[Annotated[str, Field(min_length=1, max_length=60)], ...] = Field(min_length=1, max_length=3)
    high: tuple[Annotated[str, Field(min_length=1, max_length=60)], ...] = Field(min_length=1, max_length=3)
    counts: dict[Literal["mercy", "honesty", "generosity", "loyalty"], Annotated[int, Field(ge=-10, le=10)]]

    @model_validator(mode="after")
    def _counts_something(self) -> "ConductLabel":
        if not any(self.counts.values()):
            raise ValueError("conduct_label_counts_nothing")
        return self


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
    deed_facts: tuple[DeedFacts, ...] = ()
    group_members: tuple[GroupMembers, ...] = ()
    budgets: tuple[LevelBudget, ...] = ()
    watch: tuple[Watch, ...] = ()
    brokers: tuple[Broker, ...] = ()  # brokers of paid work (guilds-and-fixers.md, 4)
    travel: dict[str, Any] | None = None  # its era, rides and lines (travel-modes.md, 3), checked by rules/lines.py
    word: WordWords | None = None  # its words for word (news-and-reputation.md, 12)
    conduct: ConductLabel | None = None  # its own scale for the hero's conduct (conduct-and-character.md, 5)
    belief: dict[str, Any] | None = None  # its creeds and cultures (belief-and-culture.md, 13), checked by rules/belief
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


_BESTIARY_PLAY = ("stats", "behaviour", "loot", "resists", "harm", "phases", "no_escape", "recovers", "weakness_effect",
                  "terrains", "site_kinds", "regions", "unique", "encounter_weight", "group", "companions", "kind",
                  "archetype", "levels", "family", "rank", "champion_names",
                  "signature", "entrance", "points", "attacks", "powers", "power_user", "ammunition")
_QUEST_PLAY = ("steps", "giver_id", "deadline_hours", "sets", "requires", "forbids")


def _quest_plays(row: Mapping[str, Any]) -> bool:
    return any(row.get(key) for key in _QUEST_PLAY)


def _edits_as_a_section(row: Mapping[str, Any]) -> bool:
    """Whether a canon quest's play fields read as the section (else the editor cannot show them)."""
    from .quest_play_fields import quest_play_of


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
    from .quest_play_fields import quest_play_of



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
    for section, section_model in (("fact_effects", FactEffect), ("deed_facts", DeedFacts),
                                   ("group_members", GroupMembers), ("budgets", LevelBudget),
                                   ("watch", Watch), ("brokers", Broker)):
        rows = _rows(canon.get(section))
        if rows:
            parsed[section] = parse(section, section_model, rows)
            authored.append(section)
    travel = canon.get("travel")
    if isinstance(travel, Mapping) and travel:
        parsed["travel"] = dict(travel)
        authored.append("travel")
    word = canon.get("word")
    if isinstance(word, Mapping) and word:
        try:
            parsed["word"] = WordWords.model_validate(dict(word))
            authored.append("word")
        except ValidationError as error:
            findings.append(f"play_section_invalid:word:{_error_code(error)}")
    conduct = canon.get("conduct")
    if isinstance(conduct, Mapping) and conduct:
        try:
            parsed["conduct"] = ConductLabel.model_validate(dict(conduct))
            authored.append("conduct")
        except ValidationError as error:
            findings.append(f"play_section_invalid:conduct:{_error_code(error)}")
    belief = canon.get("belief")
    if isinstance(belief, Mapping) and belief:  # creeds and cultures (belief-and-culture.md, sections 3, 5.2, 13)
        parsed["belief"] = dict(belief)  # checked against the world's places by ``play_section_findings``
        authored.append("belief")
    return WorldPlaySections(**parsed, authored=tuple(authored)), tuple(findings)


def belief_findings(canon: Mapping[str, Any], *, location_ids: Iterable[str] = (),
                    region_ids: Iterable[str] = (), notes: bool = False) -> list[str]:
    """What is wrong with a world's ``belief`` block, read against its own calendar, its places (its lore's, and
    ``location_ids``: a world's topology's) and its regions. ``notes``: what a release reports without refusing
    instead (a creed with no observance place, section 13)."""
    from app.apps.rpg.rules.belief.world import checked, release_findings
    from app.apps.rpg.rules.environment.calendar import CalendarError, world_calendar

    try:
        calendar = world_calendar(_mapping(canon).get("calendar"))
    except CalendarError:
        calendar = {}
    locations = {str(row.get("id") or ""): row for row in lore_location_rows(canon, {}) if row.get("id")}
    locations.update({str(place): {} for place in location_ids if str(place) and str(place) not in locations})
    regions = ({str(row.get("id") or "") for row in lore_rows(canon, "regions")} | {str(item) for item in region_ids}) - {""}
    cleaned, refused = checked(_mapping(canon).get("belief"), calendar=calendar, locations=locations, regions=regions)
    return release_findings(cleaned) if notes else refused


def _ids(canon: Mapping[str, Any], section: str) -> set[str]:
    return {str(row.get("id") or "") for row in lore_rows(canon, section)} - {""}


def group_ids_of(canon: Mapping[str, Any]) -> set[str]:
    """The groups a world has: its lore's groups and its ``factions`` rows."""
    return (_ids(canon, "groups") | {str(_mapping(row).get("id") or "") for row in _rows(canon.get("factions"))}) - {""}


def play_section_findings(
    canon: Mapping[str, Any],
    *,
    location_ids: set[str],
    region_ids: set[str],
) -> tuple[str, ...]:
    """Release findings: invalid sections, and authored references to people, places or items the world lacks."""
    from .play_section_checks import broker_findings, creature_findings, gear_findings, people_findings
    from .play_section_later import later_findings

    sections, findings = parse_play_sections(canon)
    canon = _mapping(canon)
    npc_ids = _ids(canon, "characters")
    item_ids = _ids(canon, "items")
    from app.apps.rpg.rules.interactions import ammunition

    wares = item_ids | set(ammunition.definitions({"gear_words": _mapping(canon.get("gear_words"))}))  # and shots, by type
    unknown: list[str] = []

    def place(section: str, location_id: str) -> None:
        if location_id and location_id not in location_ids:
            unknown.append(f"play_section_unknown_place:{section}:{location_id}")

    for provider in sections.providers:
        if provider.provider_id not in npc_ids:
            unknown.append(f"play_section_unknown_person:economy:{provider.provider_id}")
        place("economy", provider.location_id)
        for offer in provider.sells:
            if offer.item_id and offer.item_id not in wares:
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
    unknown += gear_findings(canon, sections)
    unknown += creature_findings(canon, sections)
    known = {"reach": (location_ids, "place"), "talk": (npc_ids, "person"), "hold": (item_ids, "item"),
             "defeat": (creature_ids, "creature"), "companion": (npc_ids | {ANYONE}, "person"),
             "check": (set(CHECK_KINDS), "check"), "give": (item_ids, "item"), "regard": (npc_ids, "person"), "freed": (npc_ids, "person"),
             "member": ({broker.id for broker in sections.brokers}, "broker")}
    group_ids = group_ids_of(canon)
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
        if effect.character is not None and effect.character.npc not in npc_ids:
            unknown.append(f"play_section_unknown_person:fact_effects:{effect.character.npc}")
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
        for named in filter(None, (watch.jail_id, watch.court_id)):
            place("watch", named)
        unknown += [f"play_section_unknown_person:watch:{npc}" for npc in watch.npc_ids if npc not in npc_ids]
        if watch.group_id and watch.group_id not in group_ids:
            unknown.append(f"play_section_unknown_group:watch:{watch.group_id}")
    unknown += people_findings(canon, sections, npc_ids=npc_ids, item_ids=item_ids, group_ids=group_ids,
                                location_ids=location_ids)
    unknown += broker_findings(sections, known=known, npc_ids=npc_ids, group_ids=group_ids, place=place)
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
    unknown += later_findings(canon, sections, npc_ids=npc_ids, location_ids=location_ids)
    # creeds and cultures (belief-and-culture.md, sections 3, 5.2, 13)
    unknown += [f"play_section_invalid:belief:{finding.removeprefix('belief_invalid:')}"
                for finding in belief_findings(canon, location_ids=location_ids, region_ids=region_ids)]
    return tuple(sorted(set((*findings, *unknown))))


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
    harm: CreatureHarm | None = None  # how it stands to each kind of harm, and what it is (powers.md, 4)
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
    points: int | None = Field(default=None, ge=FOE_LEAST, le=FOE_MOST)  # its points and attacks (action-points.md, 6)
    attacks: tuple[CreatureAttack, ...] = Field(default=(), max_length=6)
    powers: tuple[CreaturePower, ...] = Field(default=(), max_length=4)  # its powers, or the source it has one of
    power_user: PowerSource | None = None
    ammunition: str = Field(default="", max_length=80)  # the shots it may leave (ammunition.md, 6)

    @model_validator(mode="after")
    def _attacks(self) -> "CreaturePlay":
        _attacks_hold(self.points, self.attacks, self.powers)
        return self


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
    # None: a draft saved before deeds were a section, which leaves the canon's as they are.
    deed_facts: tuple[DeedFacts, ...] | None = None
    # None: a draft saved before brokers were a section, which leaves the canon's brokers as they are.
    brokers: tuple[Broker, ...] | None = None
    # Its era, rides and lines (travel-modes.md, sections 3 and 4); None leaves the canon's as they are.
    travel: dict[str, Any] | None = None
    # Its words for word (news-and-reputation.md, 12); None leaves the canon's as they are, empty removes them.
    word: WordWords | None = None
    # Its own scale for the hero's conduct (conduct-and-character.md, 5); None leaves the canon's.
    conduct: ConductLabel | None = None
    # Its creeds, cultures and places' shares (belief-and-culture.md, 13); None leaves the canon's, empty removes them.
    belief: dict[str, Any] | None = None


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
        **({"deed_facts": [_dump(row) for row in sections.deed_facts]} if sections.deed_facts else {}),
        "group_members": [_dump(row) for row in sections.group_members],
        "budgets": [_dump(row) for row in sections.budgets],
        "watch": [_dump(row) for row in sections.watch],
        "brokers": [_dump(row) for row in sections.brokers],
        **({"travel": dict(sections.travel)} if sections.travel else {}),
        **({"word": _word_dump(sections.word)} if sections.word else {}),
        **({"conduct": _dump(sections.conduct)} if sections.conduct else {}),
        **({"belief": dict(sections.belief)} if sections.belief else {}),
    }


def with_play_sections(canon: Mapping[str, Any], draft: PlaySectionsDraft) -> dict[str, Any]:
    """``canon`` with the author's sections in place of its own: a section the draft leaves empty is removed (played
    from the lore), and each creature keeps its lore with the draft's numbers, behaviour and loot beside it."""
    from .play_section_checks import kept_broker_members
    from .quest_play_fields import quest_canon_fields

    canon = dict(canon)
    kept_members = kept_broker_members(canon, draft)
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
    if draft.deed_facts is not None:  # what the hero's deeds leave (delayed-consequences.md, section 5)
        if draft.deed_facts:
            canon["deed_facts"] = [_dump(row) for row in draft.deed_facts]
        else:
            canon.pop("deed_facts", None)
    if draft.brokers is not None:  # a draft from before brokers leaves the canon's alone (guilds-and-fixers.md, 16)
        if draft.brokers:
            canon["brokers"] = [_dump(row) for row in draft.brokers]
        else:
            canon.pop("brokers", None)
    elif kept_members:  # ... and the memberships its brokers' people hold there
        canon["group_members"] = [*_rows(canon.get("group_members")), *kept_members]
    if draft.travel is not None:  # the world's rides and lines (travel-modes.md, section 3)
        if draft.travel:
            canon["travel"] = dict(draft.travel)
        else:
            canon.pop("travel", None)
    if draft.word is not None:  # the world's words for word (news-and-reputation.md, section 12)
        if draft.word.written():
            canon["word"] = _word_dump(draft.word)
        else:
            canon.pop("word", None)
    if draft.conduct is not None:
        canon["conduct"] = _dump(draft.conduct)
    if draft.belief is not None:  # the world's creeds and cultures (belief-and-culture.md, section 13)
        if draft.belief:
            canon["belief"] = dict(draft.belief)
        else:
            canon.pop("belief", None)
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
    "NAMES_PRICES",
    "SECTIONS",
    "group_ids_of",
    "BestiaryPlay",
    "CreatureAttack",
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
    "unknown_creatures",
    "with_play_sections",
]
