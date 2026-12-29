"""What every section of the campaign document is built from (``sections.py``): its paths, reading one, and the records
more than one section holds (a purse, a stack in the pack, a skill)."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.foundation.safe_values import safe_int as _int

Path = tuple[str, ...]


def read_path(document: Mapping[str, Any], path: Path) -> Any:
    """The value at ``path`` in the document, or None."""
    value: Any = document
    for key in path:
        if not isinstance(value, Mapping):
            return None
        value = value.get(key)
    return value


def split(mapping: Mapping[str, Any], typed: set[str]) -> dict[str, Any]:
    return {str(key): value for key, value in mapping.items() if key not in typed}


class Typed(BaseModel):
    """A typed record whose untyped keys are kept, not dropped."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    extensions: dict[str, Any] = Field(default_factory=dict)


# The internal encoding of every stored amount (world-economy.md, section 3): one integer, kept as gold, silver and
# copper at 100/10/1 whatever a world calls its money. Never shown; rules/currency.py says it in the world's
# words. The one table of it: rules read it from here.
COIN_WORTH = {"gold": 100, "silver": 10, "copper": 1}


def copper_in(value: Any) -> int:
    """The total of a stored amount (a purse, a price, a reward's coins), in internal units; 0 for anything else."""
    if not isinstance(value, Mapping):
        return 0
    return sum(_int(value.get(coin)) * worth for coin, worth in COIN_WORTH.items())


class Purse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    gold: int = 0
    silver: int = 0
    copper: int = 0

    @property
    def total_copper(self) -> int:
        return self.gold * 100 + self.silver * 10 + self.copper

    @classmethod
    def of_copper(cls, total: int) -> Purse:
        """``total`` copper as coins, 10 copper a silver and 10 silver a gold: 150 is 1 gold, 5 silver."""
        total = max(0, int(total))
        return cls(gold=total // 100, silver=total // 10 % 10, copper=total % 10)

    @classmethod
    def read(cls, value: Any) -> Purse | None:
        if not isinstance(value, Mapping):
            return None
        return cls(gold=_int(value.get("gold")), silver=_int(value.get("silver")), copper=_int(value.get("copper")))


class InventoryStack(Typed):
    item_id: str = ""
    name: str = ""
    quantity: int = 1
    category: str = ""
    definition_id: str = ""  # what it was made from (gear-and-items.md section 3)
    gear: dict[str, Any] = Field(default_factory=dict)  # its snapshot: what play reads (section 10)

    @classmethod
    def read(cls, item: Mapping[str, Any]) -> InventoryStack:
        quantity = item.get("quantity", item.get("qty", 1))
        return cls(
            item_id=str(item.get("item_id") or item.get("id") or ""),
            name=str(item.get("name") or ""),
            quantity=_int(quantity, 1),
            category=str(item.get("category") or item.get("type") or ""),
            definition_id=str(item.get("definition_id") or ""),
            gear=dict(item["gear"]) if isinstance(item.get("gear"), Mapping) else {},
            extensions=split(item, {"item_id", "id", "name", "quantity", "qty", "category", "type", "definition_id",
                                     "gear"}),
        )


class SkillProgress(Typed):
    level: int = 0
    xp: int = 0
    xp_to_next: int = 25


class Section(Typed):
    """A section of the campaign document: the paths it owns, and their typed reading."""

    PATHS: ClassVar[tuple[Path, ...]] = ()

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> Section:  # pragma: no cover - each section reads
        raise NotImplementedError


__all__ = ["COIN_WORTH", "InventoryStack", "Path", "Purse", "Section", "SkillProgress", "Typed", "copper_in", "read_path",
           "split"]
