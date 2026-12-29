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
    strike them as they go, what cover it gives from the foes that shoot (the worst of them), who of their own side
    they would no longer have beside them, and the most ``harm`` that what lies on the way would do them."""

    cell: GridCell
    cost: int
    strikes: bool
    blows: int
    cover: Literal["none", "half", "full"]
    leaves_guard: list[str]
    harm: int


class RpgGridPartyMember(TypedDict, total=False):
    """A companion to be ordered about: where they stand, while the hero sees them, and the squares they may be told to
    hold."""

    actor_id: Required[str]
    cell: GridCell
    may_hold: Required[list[GridCell]]


class RpgGridPower(TypedDict):
    """One of the hero's powers to be aimed on the grid now, its price and what it ``wants``: ``somebody``, a
    ``square``, or a square and a ``way`` to run."""

    id: str
    name: str
    price: int
    wants: Literal["somebody", "square", "way"]


class RpgGridAimSquare(TypedDict):
    """A square the power being aimed may be put on: the squares it would take, of those the hero sees, whom it would
    catch in words, and who of the hero's own side is among them. A barrier has each twice: ``turned`` says which way it
    runs, and is empty for anything else."""

    cell: GridCell
    turned: Literal["", "across", "down"]
    covers: list[GridCell]
    catches: str
    party: list[str]


class RpgGridAim(TypedDict):
    """Where the power being aimed may go: whom it reaches, or the squares it may be put on. An area aimed at a foe has
    both: the squares are the foe's own."""

    power: str
    reaches: list[str]
    squares: list[RpgGridAimSquare]


class RpgGridLocked(TypedDict):
    """What somebody gathers, and the squares of it that the hero sees: whoever stands in them when it comes is struck."""

    actor_id: str
    name: str
    cells: list[GridCell]


class RpgGridGround(TypedDict):
    """What a power left lying there, of the squares the hero sees: a barrier's health as a word ("" for a hazard), and
    the rounds it has left."""

    id: str
    kind: Literal["barrier", "hazard"]
    name: str
    cells: list[GridCell]
    health: str
    rounds: int


class RpgGridWalk(TypedDict):
    """The squares somebody walked, first to last, as far as the hero saw them. ``n`` grows with every walk of the
    fight, so a walk already drawn is not drawn again."""

    n: int
    actor_id: str
    path: list[GridCell]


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
    called: dict[str, str]
    locked: list[RpgGridLocked]
    ground: list[RpgGridGround]
    walks: list[RpgGridWalk]
    squares: list[RpgGridSquareBody]
    targets: list[str]
    party: list[RpgGridPartyMember]
    powers: list[RpgGridPower]
    aim: RpgGridAim


__all__ = ["RpgGridTacticalBody"]
