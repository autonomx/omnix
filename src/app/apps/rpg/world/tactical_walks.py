"""Where everybody but the hero walks in a fight on the map (docs/rpg/design/fight-tactics.md, 4): worked out as their
own turn comes, from the squares as they are then, toward the one they go for, with the points they have left.

It answers with the walk and changes nothing: the fight carries it out (``rules/combat/walking.py``)."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.rules.combat import points
from app.apps.rpg.world.map_grid_contracts import GridPoint
from app.apps.rpg.world.tactical_ground import Body, TacticalGround, Ways, body_at, steps


@dataclass(frozen=True)
class Walk:
    """A walk of this turn. ``arrives``: it ends where the mover's hand gets to the one they go for. ``strikes``: with
    the points for a blow left; else it was a run, or as far as they came, and takes all they had."""

    cell: GridPoint
    path: tuple[GridPoint, ...]
    cost: int
    arrives: bool
    strikes: bool


@dataclass(frozen=True)
class TacticalWalks(TacticalGround):
    def bare(self, start: GridPoint) -> Ways:
        """The ways from a square over the ground, whoever stands on it: a crowd is not a wall."""
        known = self.kept.setdefault("bare", {})
        if start not in known:
            known[start] = self.ways(start)
        return known[start]

    def within_hand(self, combat: Mapping[str, Any], actor: str, body: Body) -> Callable[[GridPoint], bool]:
        """Whether somebody's hand would get to a body from a square."""
        reach, size = self.reach_of(combat, actor), self.size_of(_d(_d(combat.get("participants")).get(actor)))
        return lambda cell: self.hand_reaches(body_at(cell, size), body, reach)

    def in_sight(self, combat: Mapping[str, Any], actor: str, other: str) -> Callable[[GridPoint], bool]:
        """Whether somebody would see another from a square."""
        return lambda cell: self.shot(combat, actor, other, at=cell) is not None

    def nearest(self, combat: Mapping[str, Any], actor: str, others: Sequence[str]) -> str:
        """Of ``others``, whom somebody's hand gets to for the fewest points: past those who stand about, or with no way
        past them, over the ground as if they weren't there. Of two as near, the one who comes first."""
        standing = self.standing(combat)
        at = standing.get(actor)
        those = [other for other in others if other in standing]
        if at is None or not those:
            return next(iter(others), "")
        hands = {other: self.within_hand(combat, actor, self.body(combat, other)) for other in those}
        near = next((other for other in those if hands[other](at)), "")
        if near:
            return near
        found, bare = self.ways_of(combat, actor), self.bare(at)

        def cost(other: str) -> tuple[int, int]:
            here = min((found.cost(cell) for cell in found if hands[other](cell)), default=None)
            if here is not None:
                return 0, here
            there = standing[other]
            return (1, bare.cost(there)) if there in bare else (2, steps(at, there))

        return min(those, key=cost)

    def walk(self, combat: Mapping[str, Any], actor: str, target: str, left: int, *, used: bool = False,
             least: int = 0, shoots: bool = False) -> Walk | None:
        """Somebody's walk toward the one they go for with ``left`` points: to the nearest square whence their hand gets
        to them, or for one who ``shoots`` whence they see them (section 10), striking if the way leaves ``least``, the
        fewest points they do anything with; else a run toward it. ``used``: a power of theirs came first, and they go
        only as far as what is left pays for. ``None`` when they are there already, or have nowhere to go."""
        row, standing = _d(_d(combat.get("participants")).get(actor)), self.standing(combat)
        at, there = standing.get(actor), standing.get(target)
        if at is None or there is None:
            return None
        gets = self.in_sight(combat, actor, target) if shoots else self.within_hand(combat, actor, self.body(combat, target))
        if gets(at):
            return None
        owed, early = bool(row.get("owed_a_turn")), bool(row.get("struck_early"))
        # A way that makes up for a lost turn is free.
        far = points.comes_after(points.foes(row)) if owed else left if used else points.run(left)
        found = self.ways_of(combat, actor)

        def order(cell: GridPoint) -> tuple[int, int, int, int]:
            return found.cost(cell), steps(at, cell), cell[1], cell[0]

        best = min((cell for cell in found if cell != at and gets(cell)), key=order, default=None)
        if best is not None:
            way = found.way(best)
            if owed and way.cost <= far:
                return Walk(best, way.path, 0, True, not early)
            if not owed and not early and way.cost + least <= left:
                return Walk(best, way.path, way.cost, True, True)
            way = found.as_far(way, far)  # a run: the whole turn
        else:  # those who stand about leave no way: as near as they can come
            toward = self.bare(there)
            near = [cell for cell in found if found.cost(cell) <= far and cell in toward and at in toward
                    and toward.cost(cell) < toward.cost(at)]
            if not near:
                return None
            way = found.way(min(near, key=lambda cell: (toward.cost(cell), *order(cell))))
        cell = way.path[-1]
        return Walk(cell, way.path, left, gets(cell), False) if cell != at else None


__all__ = ["TacticalWalks", "Walk"]
