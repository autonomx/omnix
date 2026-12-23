"""The play sections' money, providers, routines, knowledge and pressures, and the conditions they share."""
from __future__ import annotations

import re
from typing import Annotated, Any, Literal, Mapping, get_args

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from app.apps.rpg.rules.deeds import DeedKind
from app.apps.rpg.rules.economy.currency import MOST_UNITS, parse_units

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
