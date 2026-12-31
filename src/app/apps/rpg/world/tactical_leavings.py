"""The squares of what a power leaves behind or pushes (docs/rpg/design/fight-tactics.md, 12): which ones a hazard or a
barrier would take, where a barrier shields somebody without being told, how a foe comes to one it must strike through,
and how far somebody is pushed.

It answers with squares and changes nothing but where a pushed body stands: what is laid, and what comes of it, is the
fight's (``rules/combat/leftovers.py``, ``ground_harm.py``)."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.combat import distance, leftovers
from app.apps.rpg.rules.powers.leavings import ACROSS, DOWN
from app.apps.rpg.world.map_grid_contracts import GridPoint
from app.apps.rpg.world.tactical_ground import AROUND, Way, apart, body_at
from app.apps.rpg.world.tactical_habits import TacticalHabits


@dataclass(frozen=True)
class TacticalLeavings(TacticalHabits):
    # -- a hazard and a barrier ------------------------------------------------------------------------------------------
    def burst(self, middle: GridPoint) -> frozenset[GridPoint]:
        """A square and those around it that can be seen from it."""
        around = ((middle[0] + dx, middle[1] + dy) for dx, dy in AROUND)
        return frozenset({middle, *(cell for cell in around if self.open(cell) and self.sees(middle, cell))})

    def hazard_on(self, middle: GridPoint, wide: bool) -> frozenset[GridPoint]:
        """The squares a hazard takes: one, or it and those around it; only such as can be walked on."""
        return (self.burst(middle) if wide else frozenset({middle})) if self.open(middle) else frozenset()

    def barrier_on(self, combat: Mapping[str, Any], middle: GridPoint, squares: int, turned: str) -> list[GridPoint]:
        """The free squares in a row a barrier takes about its ``middle``, ``across`` or ``down``: one more to the right
        (or below), then one to the left (or above), and so on; where one side is closed the rest goes to the other.
        None when the middle isn't free."""
        taken, step = self.taken(combat), (0, 1) if turned == DOWN else (1, 0)

        def free(cell: GridPoint) -> bool:
            return self.open(cell) and cell not in taken

        if not free(middle):
            return []
        ends, side = {1: middle, -1: middle}, 1
        closed: set[int] = set()
        cells = [middle]
        while len(cells) < squares and len(closed) < 2:
            to = (ends[side][0] + side * step[0], ends[side][1] + side * step[1])
            if side in closed or not free(to):
                closed.add(side)
            else:
                ends[side] = to
                cells.append(to)
            side = -side
        return sorted(cells, key=lambda cell: (cell[1], cell[0]))

    def reached_square(self, combat: Mapping[str, Any], actor: str, cell: GridPoint, squares: int) -> bool:
        """Whether something that goes ``squares`` far gets from where somebody stands to an open square they see."""
        return self.open(cell) and any(apart(one, cell) <= squares and self.sees(one, cell) for one in self.body(combat, actor))

    def shielding(self, combat: Mapping[str, Any], maker: str, ward: str, squares: int, far: int, *, foe: str = ""
                  ) -> tuple[list[GridPoint], str]:
        """Where a barrier that nobody gave a square for shields somebody: about the first free square on the way from
        them to the foe nearest them (or the ``foe`` named), run so that this foe has the longer way to them; as good
        either way, across. Else no squares and why: ``nobody``, ``no_way``, ``no_room`` between them, or ``far``."""
        bodies = self.bodies(combat)
        ward_body, foes = bodies.get(ward, ()), self.foes(combat)
        if not ward_body or foe and foe not in foes:
            return [], "nobody"
        ways = self.ways(ward_body[0])  # over the open ground, whoever stands on it
        ends = {one: cells for one in ([foe] if foe else foes) if (cells := [cell for cell in bodies[one] if cell in ways])}
        if not ends:
            return [], "no_way" if foes else "nobody"
        near = min(ends, key=lambda one: min(ways.cost(cell) for cell in ends[one]))  # of two as near, the first
        path = ways.way(min(ends[near], key=lambda cell: (ways.cost(cell), cell[1], cell[0]))).path
        taken = self.taken(combat)
        middle = next((cell for cell in path if cell not in taken), None)
        if middle is None:
            return [], "no_room"
        if not self.reached_square(combat, maker, middle, far):
            return [], "far"

        def left_to_go(cells: list[GridPoint]) -> float:
            """What the foe's cheapest way to beside the ward costs once the barrier stands; no way is the longest."""
            size = self.size_of(_d(_d(combat.get("participants")).get(near)))
            round_it = self.ways(bodies[near][0], cells, size=size)
            costs = [round_it.cost(cell) for cell in round_it if self.beside(body_at(cell, size), ward_body)
                     and set(body_at(cell, size)).isdisjoint(cells)]
            return min(costs, default=float("inf"))

        across, down = (self.barrier_on(combat, middle, squares, turned) for turned in (ACROSS, DOWN))
        return (down if left_to_go(down) > left_to_go(across) else across), ""

    def shut_out(self, combat: Mapping[str, Any], actor: str) -> bool:
        """Whether nothing but a barrier keeps a foe from everybody of the other side."""
        if not distance.cut_off(combat, actor):
            return False
        bodies = self.bodies(combat)
        body = bodies.get(actor, ())
        return any(self._joined(body, bodies[other], drawn=True) for other in distance.against(combat, actor) if other in bodies)

    def barrier_way(self, combat: Mapping[str, Any], actor: str) -> tuple[Way, str] | None:
        """The cheapest way to where somebody's hand gets to a barrier, and which one; ``None`` when none is to be had."""
        at = self.standing(combat).get(actor)
        if at is None:
            return None
        found, reach = self.ways_of(combat, actor), self.reach_of(combat, actor)
        best = None
        for row in leftovers.barriers(combat):
            cells = leftovers.cells(row)
            gets = [cell for cell in found if any(self._hits(one, to, reach) for one in self.body(combat, actor, cell) for to in cells)]
            way = Way((at,), 0) if at in gets else self._cheapest(found, gets)
            if way is not None and (best is None or way.cost < best[0].cost):
                best = way, _s(row.get("id"))
        return best

    def _hits(self, a: GridPoint, wall: GridPoint, reach: int) -> bool:
        """Whether a hand gets to a square of a barrier, which stands where nobody can."""
        if apart(a, wall) > 1:
            return apart(a, wall) <= reach and self.sees(a, wall)
        return a[0] == wall[0] or a[1] == wall[1] or self.open((a[0], wall[1])) or self.open((wall[0], a[1]))

    # -- pushed ----------------------------------------------------------------------------------------------------------
    def pushed_path(self, combat: Mapping[str, Any], actor: str, source: Iterable[GridPoint], squares: int) -> list[GridPoint]:
        """The squares somebody goes over when pushed straight away from ``source``, theirs first: as far as the ground
        is open to all of their body and nobody stands on it."""
        body = self.body(combat, actor)
        dx, dy = self.side_of(body, tuple(source))
        path = [body[0]]
        if not (dx or dy):
            return path
        shut = self.taken(combat) - set(body)
        size = len({cell[0] for cell in body})
        for _ in range(squares):
            at = path[-1]
            to = (at[0] + dx, at[1] + dy)
            step = next((one for one in self._big_steps(at, size) if one[0] == to), None)
            if step is None or not shut.isdisjoint((*body_at(to, size), *step[3])):
                break
            path.append(to)
        return path

    def puts(self, combat: dict[str, Any], actor: str, cell: GridPoint) -> None:
        """Somebody stands on another square now, by no step of their own. The hero's squares are kept until the fight
        takes them for part of their way (``carried``)."""
        if actor == "player":
            self.kept.setdefault("pushed", [self.hero]).append(cell)
        else:
            combat["participants"][actor]["cell"] = list(cell)

    @property
    def hero(self) -> GridPoint:
        pushed = self.kept.get("pushed")
        return pushed[-1] if pushed else self.snapshot.actor(self.hero_id).cell


__all__ = ["TacticalLeavings"]
