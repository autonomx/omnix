"""What the tactical grid is told of a fight, as it goes over the wire (docs/rpg/design/fight-tactics.md, 15). The web's
types are generated from these."""

from __future__ import annotations

from typing import Literal

from typing_extensions import Required, TypedDict

GridCell = tuple[int, int]


class RpgGridPrices(TypedDict):
    blow: int
    square: int
    hard_square: int
    open_ground: int
    step_clear: int
    close_in: int


class RpgGridAmmunition(TypedDict, total=False):
    """What the weapon in hand has left to shoot (ammunition.md, 9); empty for one that uses nothing up."""

    text: str
    ready: int
    low: bool
    uses: str
    reload: int
    can_reload: bool


class RpgGridSquareBody(TypedDict):
    """A square the hero's points walk to: its price, whether they could still strike from it, how many foes would
    strike them as they go, what cover it gives from the foes that shoot (the worst of them), and who of their own side
    they would no longer have beside them."""

    cell: GridCell
    cost: int
    strikes: bool
    blows: int
    cover: Literal["none", "half", "full"]
    leaves_guard: list[str]


class RpgGridPartyMember(TypedDict, total=False):
    """A companion to be ordered about: where they stand, while the hero sees them, and the squares they may be told to
    hold."""

    actor_id: Required[str]
    cell: GridCell
    may_hold: Required[list[GridCell]]


class RpgGridPower(TypedDict):
    """One of the hero's powers to be aimed on the grid now, its price and what it ``wants``: ``somebody``, or a
    ``square``."""

    id: str
    name: str
    price: int
    wants: str


class RpgGridAim(TypedDict):
    """Where the power being aimed may go: whom it reaches."""

    power: str
    reaches: list[str]


class RpgGridGathering(TypedDict):
    """What somebody gathers, and the squares of it that the hero sees."""

    actor_id: str
    name: str
    cells: list[GridCell]


# Where the hero's points come from, in the game's words: ``from`` is a word of Python's own.
_PointsFrom = TypedDict("_PointsFrom", {"from": str}, total=False)


class RpgGridTacticalBody(_PointsFrom, total=False):
    """The hero's turn in the fight on this map; with no fight on, ``combat_active`` and the names of whoever is about."""

    combat_active: Required[bool]
    actor_names: dict[str, str]
    round: int
    current_actor_id: str
    your_turn: bool
    points_left: int
    max_points: int

    first: bool
    end_defence: int
    prices: RpgGridPrices
    reach: int
    shoots: bool
    ammunition: RpgGridAmmunition
    off_grid: bool
    hostile_actor_ids: list[str]
    ally_actor_ids: list[str]
    beside: list[str]
    gathering: list[RpgGridGathering]
    squares: list[RpgGridSquareBody]
    targets: list[str]
    party: list[RpgGridPartyMember]
    powers: list[RpgGridPower]
    aim: RpgGridAim


__all__ = ["RpgGridTacticalBody"]
