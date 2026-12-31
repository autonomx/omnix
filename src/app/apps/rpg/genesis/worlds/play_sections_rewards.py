"""What each of a quest's rewards is (docs/rpg/design/after-hollowmere-plan.md, 5): its lore says them in words
("Bran's trust", "a free night's lodging"), and here each has a kind the engine can pay."""
from __future__ import annotations

from typing import Literal, TYPE_CHECKING

from pydantic import Field, model_validator

from app.apps.rpg.rules.quest.promises import DATA, KINDS

from .play_sections_people import _Section, _is_empty

if TYPE_CHECKING:
    PromiseKind = str  # the kinds are named once, in the rules; a type checker can't read them from there
else:
    PromiseKind = Literal[KINDS]
_ID = r"^[a-z0-9][a-z0-9_:.-]*$"


class PromisedThing(_Section):
    """A thing the world doesn't have yet, whole: what it is, and the one use it has. ``use`` is what using it does (an
    item's ``use.effect``), ``permit`` the way it opens to whoever carries it; without either, its type is its use (a
    blade, a coat, a meal)."""

    id: str = Field(min_length=1, max_length=120, pattern=r"^item:[a-z0-9][a-z0-9_:.-]*$")
    name: str = Field(min_length=1, max_length=80)
    type: str = Field(min_length=1, max_length=40)
    effect: str = Field(default="", max_length=300, exclude_if=_is_empty)
    use: str = Field(default="", max_length=60, exclude_if=_is_empty)
    permit: str = Field(default="", max_length=120, exclude_if=_is_empty)


class QuestPromise(_Section):
    """One reward: the lore's ``line`` for it, and what it is. ``step`` and ``way`` (counted from 0) or ``ending``: only
    for whoever took that way. A line may be several rewards; one that is ``story`` is only said."""

    line: str = Field(min_length=1, max_length=200)
    kind: PromiseKind
    step: str = Field(default="", max_length=120, exclude_if=_is_empty)
    way: int | None = Field(default=None, ge=0, le=7, exclude_if=lambda way: way is None)
    ending: str = Field(default="", max_length=120, exclude_if=_is_empty)
    item: str = Field(default="", max_length=120, exclude_if=_is_empty)  # one of the world's things
    thing: PromisedThing | None = Field(default=None, exclude_if=lambda thing: thing is None)  # or a new one
    quantity: int = Field(default=1, ge=1, le=20, exclude_if=lambda quantity: quantity == 1)
    copper: int = Field(default=0, ge=0, le=10_000_000, exclude_if=_is_empty)  # in the smallest of the world's coins
    xp: int = Field(default=0, ge=0, le=100_000, exclude_if=_is_empty)
    group: str = Field(default="", max_length=120, exclude_if=_is_empty)  # whose standing or regard, and by how much
    person: str = Field(default="", max_length=120, exclude_if=_is_empty)
    by: int = Field(default=0, ge=-50, le=50, exclude_if=_is_empty)
    fact: str = Field(default="", max_length=120, pattern=rf"^$|{_ID}", exclude_if=_is_empty)
    entry: str = Field(default="", max_length=120, exclude_if=_is_empty)  # who, what or where is heard of

    @model_validator(mode="after")
    def _whole(self) -> "QuestPromise":
        given = {key for key in ("item", "thing", "copper", "xp", "group", "person", "fact", "entry") if getattr(self, key)}
        if given - set(DATA[self.kind]):
            raise ValueError(f"promise_{self.kind}_says_{sorted(given - set(DATA[self.kind]))[0]}")
        if DATA[self.kind] and len(given) != 1:
            raise ValueError(f"promise_{self.kind}_needs_one_of_{'_or_'.join(DATA[self.kind])}")
        if bool(self.by) != (self.kind == "standing"):
            raise ValueError("promise_standing_says_by_how_much")
        if self.quantity != 1 and self.kind != "item":
            raise ValueError("promise_only_an_item_has_a_quantity")
        if (self.way is None) != (not self.step) or (self.step and self.ending):
            raise ValueError("promise_names_a_step_and_its_way_or_an_ending")
        return self


__all__ = ["PromiseKind", "PromisedThing", "QuestPromise"]
