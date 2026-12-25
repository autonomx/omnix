"""Where everybody but the hero walks in a fight on the map (docs/rpg/design/fight-tactics.md, 4): worked out as their
own turn comes, from the squares as they are then, toward the one they go for, with the points they have left.

It answers with the walk and changes nothing: the fight carries it out (``rules/combat/walking.py``)."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.rules.combat import distance, leftovers
from app.apps.rpg.rules import action_points as points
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
    stoops: int | None = None  # from which square of the path on they go stooping (section 9)


@dataclass(frozen=True)
class TacticalWalks(TacticalGround):
    def bare(self, start: GridPoint) -> Ways:
        """The ways from a square over the ground, whoever stands on it: a crowd is not a wall."""
        known = self.kept.setdefault("bare", {})
        if start not in known:
            known[start] = self.ways(start)
        return known[start]

    def within_hand(self, combat: Mapping[str, Any], actor: str, body: Body, *, stoops: bool = False
                    ) -> Callable[[GridPoint], bool]:
        """Whether somebody's hand would get to a body from a square, or from there stooping."""
        reach = self.reach_of(combat, actor)
        size = 1 if stoops else self.size_of(_d(_d(combat.get("participants")).get(actor)))
        return lambda cell: self.hand_reaches(body_at(cell, size), body, reach)

    def in_sight(self, combat: Mapping[str, Any], actor: str, other: str, *, stoops: bool = False
                 ) -> Callable[[GridPoint], bool]:
        """Whether somebody would see another from a square, or from there stooping."""
        return lambda cell: self.shot(combat, actor, other, at=cell, stoops=stoops) is not None

    def going(self, combat: Mapping[str, Any], actor: str, target: str, *, shoots: bool = False
              ) -> tuple[Ways, Callable[[GridPoint], bool], bool]:
        """Somebody's ways, whether they get at another from a square of them, and whether they stoop on those ways: a
        big one does where no way of its whole body gets it there and one of a single square does (section 9)."""
        body, size = self.body(combat, target), self._now(combat, actor)
        gets = self.in_sight(combat, actor, target) if shoots else self.within_hand(combat, actor, body)
        found = self.ways_of(combat, actor)
        if not any(gets(cell) for cell in found) and leftovers.burning(combat) and not self._party(combat, actor):
            through = self.ways_of(combat, actor, into=True)  # no other square serves (section 12); a companion waits
            found = through if any(gets(cell) for cell in through) else found
        if size > 1 and not any(gets(cell) for cell in found):
            stooped = self.stooping_ways(combat, actor, found)
            so = (self.in_sight(combat, actor, target, stoops=True) if shoots
                  else self.within_hand(combat, actor, body, stoops=True))
            if any(so(cell) for cell in stooped):
                return stooped, so, True
        return found, gets, False

    @staticmethod
    def _party(combat: Mapping[str, Any], actor: str) -> bool:
        return _d(_d(combat.get("participants")).get(actor)).get("side") == "party"

    def _now(self, combat: Mapping[str, Any], actor: str) -> int:
        return self.size_of(_d(_d(combat.get("participants")).get(actor)))

    def upright(self, combat: Mapping[str, Any], actor: str, toward: str) -> GridPoint | None:
        """Where one that stoops stands up as its turn begins (section 9): of the ways its body can lie over its square,
        all of it on open and free ground, the one nearest the one it goes for; ``None`` where there is no room."""
        row, at = _d(_d(combat.get("participants")).get(actor)), self.standing(combat).get(actor)
        if at is None or not row.get("stooping"):
            return None
        size = distance.size_of(row)
        taken = self.taken(combat) - {at}
        theirs = self.body(combat, toward) or (self.hero,)
        lies = [cell for dy in range(size) for dx in range(size) for cell in [(at[0] - dx, at[1] - dy)]
                if all(self.open(one) and one not in taken for one in body_at(cell, size))]
        return min(lies, key=lambda cell: (self.gap(body_at(cell, size), theirs), cell[1], cell[0]), default=None)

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
        stooped = self.stooping_ways(combat, actor, found) if self._now(combat, actor) > 1 else None

        def cost(other: str) -> tuple[int, int]:
            here = min((found.cost(cell) for cell in found if hands[other](cell)), default=None)
            if here is None and stooped is not None:
                so = self.within_hand(combat, actor, self.body(combat, other), stoops=True)
                here = min((stooped.cost(cell) for cell in stooped if so(cell)), default=None)
            if here is not None:
                return 0, here
            there = standing[other]
            return (1, bare.cost(there)) if there in bare else (2, steps(at, there))

        return min(those, key=cost)

    def facing(self, combat: Mapping[str, Any], actor: str, target: str) -> set[tuple[int, int]]:
        """The sides of a target across from those of somebody's own side who have a hand on it and are able to strike
        (section 7); none of a swarm, which has no back."""
        if distance.no_back(_d(_d(combat.get("participants")).get(target))):
            return set()
        body, foe = self.body(combat, target), distance.is_foe(combat, actor)
        sides = {self.side_of(self.body(combat, one), body) for one in self.standing(combat)
                 if one != actor and distance.is_foe(combat, one) == foe
                 and distance.gets_to(combat, one, target) and distance.can_strike(combat, one)}
        return {(-x, -y) for x, y in sides if (x, y) != (0, 0)}

    def _far_side(self, combat: Mapping[str, Any], actor: str, target: str) -> Callable[[GridPoint], int]:
        """How one who surrounds likes a square whence it strikes: across from another of its side first, then one that
        leaves the square across from it free for the next, then any other (section 6)."""
        facing, body = self.facing(combat, actor, target), self.body(combat, target)
        size, taken = self.size_of(_d(_d(combat.get("participants")).get(actor))), self.taken(combat)
        left, top = min(cell[0] for cell in body), min(cell[1] for cell in body)
        right, bottom = max(cell[0] for cell in body), max(cell[1] for cell in body)

        def order(cell: GridPoint) -> int:
            mine = body_at(cell, size)
            if self.side_of(mine, body) in facing:
                return 0
            across = body_at((left + right - cell[0] - size + 1, top + bottom - cell[1] - size + 1), size)
            return 1 if all(self.open(one) and one not in taken for one in across) else 2

        return order

    def walk(self, combat: Mapping[str, Any], actor: str, target: str, left: int, *, used: bool = False,
             least: int = 0, shoots: bool = False, far_side: bool = False) -> Walk | None:
        """Somebody's walk toward the one they go for with ``left`` points: to the nearest square whence their hand gets
        to them, or for one who ``shoots`` whence they see them (section 10), striking if the way leaves ``least``, the
        fewest points they do anything with; else a run toward it. ``used``: a power of theirs came first, and they go
        only as far as what is left pays for. ``far_side``: of the squares whence they strike this turn, one across from
        another of their side. ``None`` when they are there already, or have nowhere to go."""
        row, standing = _d(_d(combat.get("participants")).get(actor)), self.standing(combat)
        at, there = standing.get(actor), standing.get(target)
        if at is None or there is None:
            return None
        if (self.in_sight(combat, actor, target) if shoots else self.within_hand(combat, actor, self.body(combat, target)))(at):
            return None
        owed, early = bool(row.get("owed_a_turn")), bool(row.get("struck_early"))
        # A way that makes up for a lost turn is free.
        far = points.comes_after(points.foes(row)) if owed else left if used else points.run(left)
        found, gets, stooping = self.going(combat, actor, target, shoots=shoots)

        def order(cell: GridPoint) -> tuple[int, int, int, int]:
            return found.cost(cell), steps(at, cell), cell[1], cell[0]

        cells = [cell for cell in found if (stooping or cell != at) and gets(cell)]
        best = min(cells, key=order, default=None)
        if far_side and best is not None and not owed and not early:
            within, prefers = [cell for cell in cells if found.cost(cell) + least <= left], self._far_side(combat, actor, target)
            best = min(within, key=lambda cell: (prefers(cell), *order(cell)), default=best)
        if best is not None:
            way = found.way(best)
            if owed and way.cost <= far:
                return Walk(best, way.path, 0, True, not early, way.stoops)
            if not owed and not early and way.cost + least <= left:
                return Walk(best, way.path, way.cost, True, True, way.stoops)
            way = found.as_far(way, far)  # a run: the whole turn
        else:  # those who stand about leave no way: as near as they can come
            toward = self.bare(there)
            near = [cell for cell in found if found.cost(cell) <= far and cell in toward and at in toward
                    and toward.cost(cell) < toward.cost(at)]
            if not near:
                return None
            way = found.way(min(near, key=lambda cell: (toward.cost(cell), *order(cell))))
        cell = way.path[-1]
        arrives = gets(cell) and (way.stoops is not None or not stooping)
        return Walk(cell, way.path, left, arrives, False, way.stoops) if cell != at or way.stoops is not None else None


__all__ = ["TacticalWalks", "Walk"]
