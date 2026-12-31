"""The play section ``professions`` (docs/rpg/design/professions.md, section 11): a world's own recipes, its special
materials, what its places give, what is to be found there, and its words for the trades."""
from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field, model_validator

from app.apps.rpg.rules.crafts.recipes import STATIONS
from app.apps.rpg.rules.crafts.stands import BEARS, GOODS
from app.apps.rpg.rules.crafts.trades import LEVELS, MASONRY, TRADES
from app.apps.rpg.rules.interactions.gear import KINDS

from .play_sections_groups import ECONOMY_GROUPS
from .play_sections_people import _Section

Id = Annotated[str, Field(min_length=1, max_length=200)]
Trade = Literal[*TRADES]  # type: ignore[valid-type]
MAKING_TRADES = tuple(one for one in TRADES if one != MASONRY)  # masonry makes nothing to carry (3.4)
GEAR_KINDS = tuple(kind.name for kind in KINDS.values() if kind.slot)  # what a special material can go on
GROUNDS = tuple(sorted(BEARS))
SHARES = 1000  # what a recipe's shares add up to


class Makes(_Section):
    """What a recipe makes, and how many: one, up to 20 of a used-up thing, up to 10 bundles of shots."""

    item_id: Id
    quantity: int = Field(default=1, ge=1, le=20)


class RecipeGood(_Section):
    """A group of goods, and its share of what the goods are worth, in thousandths."""

    group: Literal[*ECONOMY_GROUPS]  # type: ignore[valid-type]
    share: int = Field(ge=1, le=SHARES)


class RecipeItem(_Section):
    item_id: Id
    quantity: int = Field(default=1, ge=1, le=20)


class MakingRecipe(_Section):
    """A world's own way to make a thing (5.1), in place of the code's: ``known`` true, nobody has to learn it. What is
    left out is the code's to say; how much of each good it takes always is."""

    makes: Makes
    trade: Literal[*MAKING_TRADES] | None = None  # type: ignore[valid-type]
    level: Literal[*LEVELS] | None = None  # type: ignore[valid-type]  # "" for a thing anybody can make
    station: Literal[*STATIONS] | None = None  # type: ignore[valid-type]
    hours: int | None = Field(default=None, ge=1, le=10)
    goods: tuple[RecipeGood, ...] = Field(default=(), max_length=4)
    items: tuple[RecipeItem, ...] = Field(default=(), max_length=3)
    known: bool = False
    note: str = Field(default="", max_length=240)

    @model_validator(mode="after")
    def _adds_up(self) -> "MakingRecipe":
        if not (self.goods or self.items):
            raise ValueError("recipe_takes_nothing")
        if self.goods and sum(good.share for good in self.goods) != SHARES:
            raise ValueError("recipe_shares_not_1000")
        if len({good.group for good in self.goods}) != len(self.goods):
            raise ValueError("recipe_good_named_twice")
        if len({item.item_id for item in self.items}) != len(self.items):
            raise ValueError("recipe_item_named_twice")
        return self


class SpecialMaterial(_Section):
    """A thing that stands in for a group of goods and leaves its mark on the piece (5.3): it is worth ``units`` of
    ``group``, and ``gives`` a weapon's ``material:<word>`` or a property, on the kinds named."""

    item_id: Id
    group: Literal[*ECONOMY_GROUPS]  # type: ignore[valid-type]
    units: int = Field(default=1, ge=1, le=20)
    gives: str = Field(min_length=1, max_length=60)
    on: tuple[Literal[*GEAR_KINDS], ...] = Field(min_length=1, max_length=len(GEAR_KINDS))  # type: ignore[valid-type]


class PlaceGood(_Section):
    good: Literal[*GOODS]  # type: ignore[valid-type]
    rich: Literal["poor", "fair", "rich"] = "fair"


class PlaceYield(_Section):
    """What a place's ground gives, in place of the table's goods (8.1); one with no goods bears nothing."""

    place: Id
    goods: tuple[PlaceGood, ...] = Field(default=(), max_length=len(GOODS))

    @model_validator(mode="after")
    def _once_each(self) -> "PlaceYield":
        if len({row.good for row in self.goods}) != len(self.goods):
            raise ValueError("yield_good_named_twice")
        return self


class FoundThing(_Section):
    item_id: Id
    weight: int = Field(default=1, ge=1, le=100)
    once: bool = False


class Finds(_Section):
    """What a hero may come upon while they gather (8.4), at one place or on one kind of ground."""

    place: str = Field(default="", max_length=200)
    ground: Literal["", *GROUNDS] = ""  # type: ignore[valid-type]
    things: tuple[FoundThing, ...] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def _one_where(self) -> "Finds":
        if bool(self.place) == bool(self.ground):
            raise ValueError("finds_name_a_place_or_a_ground")
        return self


class Professions(_Section):
    trade_words: dict[Trade, Annotated[str, Field(min_length=1, max_length=40)]] = Field(default_factory=dict)
    recipes: tuple[MakingRecipe, ...] = Field(default=(), max_length=200)
    materials: tuple[SpecialMaterial, ...] = Field(default=(), max_length=60)
    yields: tuple[PlaceYield, ...] = Field(default=(), max_length=400)
    finds: tuple[Finds, ...] = Field(default=(), max_length=200)

    def written(self) -> bool:
        return bool(self.trade_words or self.recipes or self.materials or self.yields or self.finds)

    def kept(self) -> dict[str, Any]:
        """The section as the canon and the world model keep it: only what the author wrote."""
        return {key: value for key, value in self.model_dump(mode="json", exclude_none=True).items() if value}


__all__ = ["Finds", "FoundThing", "GEAR_KINDS", "GROUNDS", "MAKING_TRADES", "Makes", "PlaceGood", "PlaceYield", "Professions", "MakingRecipe",
           "RecipeGood", "RecipeItem", "SHARES", "SpecialMaterial"]
