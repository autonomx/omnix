"""The place somebody holds in a fight on the map (docs/rpg/design/fight-tactics.md, 3 and 6): between their leader and
the hero, in a doorway where there is one."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.rules.combat import distance
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.tactics import tactics_of
from app.apps.rpg.world.map_grid_contracts import GridPoint
from app.apps.rpg.world.tactical_ground import apart, body_at, steps
from app.apps.rpg.world.tactical_walks import TacticalWalks

_NO_WAY = 10 ** 6
DOORWAY_NEAR = 2  # how far from where it would stand one without a leader looks for a doorway


@dataclass(frozen=True)
class TacticalPosts(TacticalWalks):
    def _free(self, combat: Mapping[str, Any], actor: str, among: Iterable[GridPoint]) -> list[GridPoint]:
        """The squares somebody could stand on, with all of their body."""
        taken, size = self.taken(combat), self.size_of(_d(_d(combat.get("participants")).get(actor)))
        return [cell for cell in among if all(self.open(one) and one not in taken for one in body_at(cell, size))]

    @staticmethod
    def _nearest(cells: Iterable[GridPoint], cost: Callable[[GridPoint], int], to: GridPoint) -> GridPoint | None:
        return min(cells, key=lambda cell: (cost(cell), steps(to, cell), cell[1], cell[0]), default=None)

    def _out_of_reach(self, combat: Mapping[str, Any], actor: str) -> GridPoint | None:
        """Where it can't walk up to anybody and strike this turn, else out of everyone's reach, else within it; always
        with a way to the hero, and the nearest first."""
        row, rows = _d(_d(combat.get("participants")).get(actor)), self.standing(combat)
        reach, size = self.reach_of(combat, actor), self.size_of(row)
        those = [cell for one, cell in rows.items() if not distance.is_foe(combat, one)] or [self.hero]
        ways = [self.bare(cell) for cell in those]
        # What it can walk and still strike, by the squares alone: a quick one twice as far (section 9).
        strikes = distance.at_pace(distance.pace_of(row), points.foes(row) - points.least_blow(row))

        def near(cell: GridPoint) -> int:
            """From the nearest of the squares its body would cover: that much nearer it is."""
            return min(found.cost(one) if one in found else _NO_WAY for found in ways for one in body_at(cell, size))

        free = self._free(combat, actor, self.bare(self.hero))
        # Its way to somebody is theirs to it, less its own square, which it needn't pay for.
        away = [cell for cell in free if not any(self.hand_reaches(body_at(cell, size), (one,), reach) for one in those)]
        safe = [cell for cell in away if near(cell) - self.price(cell) - (reach - 1) > strikes]
        return self._nearest(safe or away or free, near, self.hero)

    def narrow(self, cell: GridPoint) -> bool:
        """A doorway or a passage: walls on two opposite sides."""
        x, y = cell
        return not (self.open((x - 1, y)) or self.open((x + 1, y))) or not (self.open((x, y - 1)) or self.open((x, y + 1)))

    def place_to_hold(self, combat: Mapping[str, Any], actor: str, leader: str, *,
                      among: Iterable[GridPoint] | None = None) -> GridPoint | None:
        """The place of one that holds. With a leader who has a square, on the cheapest way from there to the hero, or
        beside the leader for one that protects them; of those a doorway first, and the one nearest the leader. With
        nobody to hold it for, a doorway close to where it would stand anyway. Never beside the hero, but for ``among``:
        the squares it has to choose from."""
        size = self.size_of(_d(_d(combat.get("participants")).get(actor)))
        lead = self.standing(combat).get(leader) if leader and leader != actor else None
        free = list(among) if among is not None else [
            cell for cell in self._free(combat, actor, self.bare(self.hero)) if not self.beside(body_at(cell, size), (self.hero,))]
        if lead is None:
            if among is not None:
                return min(free, key=lambda cell: (not self.narrow(cell), steps(self.hero, cell), cell[1], cell[0]), default=None)
            own = self._out_of_reach(combat, actor)
            if own is None:
                return None
            there = self.bare(own)
            doors = [cell for cell in free if apart(own, cell) <= DOORWAY_NEAR and cell in there and self.narrow(cell)]
            return self._nearest(doors, there.cost, own) or own
        there, body = self.bare(lead), self.body(combat, leader)
        way = set(there.way(self.hero).path) if self.hero in there else set()
        beside = tactics_of(_d(_d(combat.get("participants")).get(actor))) == "protect"

        def order(cell: GridPoint) -> tuple[bool, bool, int, int, int]:
            first = self.beside(body_at(cell, size), body) if beside else cell in way
            return not first, not self.narrow(cell), there.cost(cell) if cell in there else _NO_WAY, cell[1], cell[0]

        return min(free, key=order, default=None)


__all__ = ["DOORWAY_NEAR", "TacticalPosts"]
