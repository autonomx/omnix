"""The world's people and places as records with names for what is read of them.

A rule that wants somebody's name, or the region of a place, asks for the person or the place and reads a field; only
this module knows which row and key it is. The rows are the campaign's own: read them, never write to them.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state.reads import world_of


@dataclass(frozen=True, slots=True)
class _Named:
    id: str
    row: dict[str, Any]  # {} for one the world doesn't have

    @property
    def name(self) -> str:
        """The name the world gives; '' for none."""
        return _s(self.row.get("name"))

    def called(self, otherwise: str | None = None) -> str:
        """The name, or ``otherwise`` (the id when nothing is given) for one without a name."""
        return self.name or (self.id if otherwise is None else otherwise)


@dataclass(frozen=True, slots=True)
class Person(_Named):
    """One of the world's people."""

    @property
    def place_id(self) -> str:
        """The id of the place they are at; '' for none."""
        return _s(self.row.get("location_id"))

    @property
    def dead(self) -> bool:
        return self.row.get("dead") is True


@dataclass(frozen=True, slots=True)
class Place(_Named):
    """One of the world's places."""

    @property
    def region_id(self) -> str:
        """The id of the region it lies in; '' for none."""
        return _s(self.row.get("region_id"))


@dataclass(frozen=True, slots=True)
class WorldView:
    """The world as a rule reads it."""

    rows: Mapping[str, Any]

    def person(self, npc_id: str) -> Person:
        return Person(npc_id, _d(_d(self.rows.get("npcs")).get(npc_id)))

    def place(self, place_id: str) -> Place:
        return Place(place_id, _d(_d(self.rows.get("locations")).get(place_id)))

    def people(self) -> Iterator[Person]:
        """Everyone, in the world's own order."""
        return (Person(npc_id, _d(row)) for npc_id, row in _d(self.rows.get("npcs")).items())

    def places(self) -> Iterator[Place]:
        """Every place, in the world's own order."""
        return (Place(place_id, _d(row)) for place_id, row in _d(self.rows.get("locations")).items())


def world_view(simulation: Mapping[str, Any]) -> WorldView:
    """The simulation's world."""
    return WorldView(world_of(simulation))


__all__ = ["Person", "Place", "WorldView", "world_view"]
