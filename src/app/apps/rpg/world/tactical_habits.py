"""Where a habit takes somebody in a fight on the map (docs/rpg/design/fight-tactics.md, 6): away from the one beside
them, behind cover, and to whom they reach from the place they hold; and whether somebody gets at another in time.

It answers with ways and changes nothing: the turn is ``rules/combat/habit_turns.py``'s, a companion's
``rules/combat/members.py``'s."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.rules.combat import distance
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.world.map_grid_contracts import GridPoint
from app.apps.rpg.world.tactical_ground import Way, Ways, body_at, steps
from app.apps.rpg.world.tactical_members import TacticalMembers

LOOKED_AT = 40  # of the squares in reach, how many are asked what is seen from them, and what covers them there


@dataclass(frozen=True)
class InTime:
    """Whether somebody strikes another ``now``, this turn, or by their ``next`` one, and how many free blows the way
    there draws."""

    now: bool
    next: bool
    blows: int


@dataclass(frozen=True)
class TacticalHabits(TacticalMembers):
    def _others(self, combat: Mapping[str, Any], actor: str) -> dict[str, tuple[GridPoint, ...]]:
        foe = distance.is_foe(combat, actor)
        return {one: body for one, body in self.bodies(combat).items() if distance.is_foe(combat, one) != foe}

    def _size(self, combat: Mapping[str, Any], actor: str) -> int:
        return self.size_of(_d(_d(combat.get("participants")).get(actor)))

    def steps_away(self, combat: Mapping[str, Any], actor: str, target: str, most: int) -> Way | None:
        """Somebody's way, for ``most`` points, to a square with none of the other side beside it and their target in
        sight: the one farthest from the nearest of them, then the best covered from their target, then the cheapest."""
        found, others, size = self.ways_of(combat, actor, most=most), self._others(combat, actor), self._size(combat, actor)
        if target not in others:
            return None

        def off(cell: GridPoint) -> int:
            return min(self.gap(body_at(cell, size), body) for body in others.values())

        clear = [cell for cell in found if cell != found.start
                 and not any(self.beside(body_at(cell, size), body) for body in others.values())]
        return self._covered(combat, actor, target, found, clear, off)

    def to_cover(self, combat: Mapping[str, Any], actor: str, target: str, most: int) -> Way | None:
        """Somebody's way, for ``most`` points, to where they see their target and something covers them from it: the best
        covered, then the cheapest. ``None`` when they are covered where they stand, or nowhere they get to is."""
        at, others = self.standing(combat).get(actor), self._others(combat, actor)
        if at is None or target not in others or self.cover_of(others[target], self.body(combat, actor)):
            return None
        found, size = self.ways_of(combat, actor, most=most, unstruck=True), self._size(combat, actor)
        cells = [cell for cell in found if cell != at
                 and not any(self.beside(body_at(cell, size), body) for body in others.values())]
        return self._covered(combat, actor, target, found, cells, lambda cell: 0, covered=True)

    def _covered(self, combat: Mapping[str, Any], actor: str, target: str, found: Ways, cells: Iterable[GridPoint],
                 off: Callable[[GridPoint], int], *, covered: bool = False) -> Way | None:
        looked = sorted(cells, key=lambda cell: (-off(cell), found.cost(cell), cell[1], cell[0]))[:LOOKED_AT]
        size, theirs = self._size(combat, actor), self.body(combat, target)
        behind = {cell: self.cover_of(theirs, body_at(cell, size)) for cell in looked
                  if self.shot(combat, actor, target, at=cell) is not None}
        return self._cheapest(found, (cell for cell, cover in behind.items() if cover or not covered),
                              lambda cell: -100 * off(cell) - behind[cell])

    def from_its_place(self, combat: Mapping[str, Any], actor: str, post: GridPoint, most: int) -> dict[str, Way]:
        """Whom somebody's hand gets to from the place they hold, or from a square one step from it, for ``most``
        points; each with the cheapest way there, one of a single square when they stand there."""
        at, size = self.standing(combat).get(actor), self._size(combat, actor)
        if at is None:
            return {}
        found, reach = self.ways_of(combat, actor, most=max(0, most)), self.reach_of(combat, actor)
        cells = [cell for cell in found if cell == at or cell == post or self.touches(cell, post)]
        out: dict[str, Way] = {}
        for one, body in self._others(combat, actor).items():
            way = self._cheapest(found, (cell for cell in cells if self.hand_reaches(body_at(cell, size), body, reach)))
            if way is not None:
                out[one] = way
        return out

    def to_far_side(self, combat: Mapping[str, Any], actor: str, target: str, most: int) -> Way | None:
        """The cheapest way, for ``most`` points and out of nobody's reach, from where somebody has a hand on another to
        a square whence they have it too, across from one of their own side; ``None`` for one who stands so already."""
        facing, body = self.facing(combat, actor, target), self.body(combat, target)
        if not facing or self.side_of(self.body(combat, actor), body) in facing:
            return None
        found, size = self.ways_of(combat, actor, most=max(0, most), unstruck=True), self._size(combat, actor)
        gets = self.within_hand(combat, actor, body)
        return self._cheapest(found, (cell for cell in found if cell != found.start and gets(cell)
                                      and self.side_of(body_at(cell, size), body) in facing))

    def in_time(self, combat: Mapping[str, Any], actor: str, target: str, *, shoots: bool = False) -> InTime:
        """How soon somebody strikes another, by the way they would walk, and whom it takes them out of reach of."""
        row, at = _d(_d(combat.get("participants")).get(actor)), self.standing(combat).get(actor)
        if at is None or target not in self.standing(combat):
            return InTime(False, False, 0)
        if (self.in_sight(combat, actor, target) if shoots else self.within_hand(combat, actor, self.body(combat, target)))(at):
            return InTime(True, True, 0)
        left = points.foes(row)
        within = left - points.least_blow(row)
        found, gets, _ = self.going(combat, actor, target, shoots=shoots)
        best = min((cell for cell in found if gets(cell)), default=None,
                   key=lambda cell: (found.cost(cell), steps(at, cell), cell[1], cell[0]))
        if best is None:
            return InTime(False, False, 0)
        way = found.way(best)
        free = {one for left_by in self.leaves(combat, way.path, walker=actor, stoops=way.stoops) for one in left_by
                if distance.can_react(combat, one)}
        return InTime(way.cost <= within, way.cost <= points.run(left) + within, len(free))


__all__ = ["InTime", "LOOKED_AT", "TacticalHabits"]
