"""Where everybody in a fight comes to stand as it gets its squares, and whoever joins it later
(docs/rpg/design/fight-tactics.md, 3)."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat import distance, points
from app.apps.rpg.world.map_grid_contracts import GridPoint
from app.apps.rpg.world.tactical_ground import body_at, cell_of, steps
from app.apps.rpg.world.tactical_walks import TacticalWalks

_NO_WAY = 10 ** 6
_FORWARD = frozenset({"front", "protector"})
_BACK = frozenset({"ranged", "keeps_back"})


@dataclass(frozen=True)
class TacticalEntry(TacticalWalks):
    def enter(self, combat: dict[str, Any], *, role_of: Callable[[str], str] | None = None, leaving: bool = False) -> bool:
        """A square for each one of the fight who has none yet: first those who fight for the hero, about them; then the
        foes that stand beside somebody, beside them; then the other foes, where they can't walk up and strike this
        turn. One that finds none waits. ``leaving``: at the end of a turn, when no foe is on the field and none can be
        given a square, the fight leaves the map for good. Whether it changed."""
        if combat.get("off_grid"):
            return False
        rows = _d(combat.get("participants"))
        new = [actor for actor in distance.in_turn_order(combat) if actor != "player"
               and distance.in_the_fight(_d(rows.get(actor))) and cell_of(_d(rows.get(actor))) is None]
        if not new:
            return False
        foes = [actor for actor in new if distance.is_foe(combat, actor)]
        placed = False
        coming = sum(1 for actor in foes if "player" in map(_s, _l(rows[actor].get("engaged"))))
        for actor in (one for one in new if one not in foes):
            placed = self._put(rows[actor], self._about_the_hero(combat, actor, coming, role_of)) or placed
        for actor in foes:
            engaged = self._beside_whom(combat, rows[actor])
            if engaged:
                placed = self._put(rows[actor], self._beside(combat, actor, engaged)) or placed
        for actor in foes:
            if cell_of(rows[actor]) is None:
                placed = self._put(rows[actor], self._out_of_reach(combat, actor)) or placed
        if self.foes(combat):
            combat["on_grid"] = True
        elif leaving:
            distance.leave_the_grid(combat)
            return True
        return placed

    @staticmethod
    def _put(row: dict[str, Any], cell: GridPoint | None) -> bool:
        if cell is not None:
            row["cell"] = [cell[0], cell[1]]
        return cell is not None

    def _free(self, combat: Mapping[str, Any], actor: str, among: Iterable[GridPoint]) -> list[GridPoint]:
        """The squares somebody could stand on, with all of their body."""
        taken, size = self.taken(combat), self.size_of(_d(_d(combat.get("participants")).get(actor)))
        return [cell for cell in among if all(self.open(one) and one not in taken for one in body_at(cell, size))]

    def _beside_whom(self, combat: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
        """Those a foe stood beside while the fight was told in text, who have a square."""
        standing = self.standing(combat)
        return [one for one in map(_s, _l(row.get("engaged"))) if one in standing]

    def _about_the_hero(self, combat: Mapping[str, Any], actor: str, coming: int,
                        role_of: Callable[[str], str] | None) -> GridPoint | None:
        """The nearest free square to the hero, leaving one beside them for each foe that comes at them there (``coming``);
        of two as near, whoever goes in front stands nearer the middle of the place, and whoever keeps back farther."""
        row = _d(_d(combat.get("participants")).get(actor))
        role = role_of(actor) if role_of and _s(row.get("side")) == "party" else (
            "ranged" if distance.ranged_foe(row) else "front")
        toward = self.bare(self.hero)
        free = self._free(combat, actor, toward)
        beside = [cell for cell in free if self.touches(cell, self.hero)]
        if len(beside) <= coming:
            free = [cell for cell in free if cell not in set(beside)]

        def order(cell: GridPoint) -> tuple[int, int, int, int]:
            middle = (2 * cell[0] - self.definition.width + 1) ** 2 + (2 * cell[1] - self.definition.height + 1) ** 2
            return toward.cost(cell), middle if role in _FORWARD else -middle if role in _BACK else 0, cell[1], cell[0]

        return min(free, key=order, default=None)

    def _beside(self, combat: Mapping[str, Any], actor: str, engaged: list[str]) -> GridPoint | None:
        """Beside all of those it stood beside; else beside the hero, if they are one of them; else beside the first; else
        the nearest free square to the first."""
        bodies, size = self.bodies(combat), self.size_of(_d(_d(combat.get("participants")).get(actor)))
        whom = sorted(engaged, key=lambda one: one != "player")
        for those in (whom, whom[:1], engaged[:1], []):
            at = bodies[those[0] if those else engaged[0]][0]
            toward = self.bare(at)
            cells = [cell for cell in self._free(combat, actor, toward)
                     if all(self.beside(body_at(cell, size), bodies[one]) for one in those)]
            if cells:
                return self._nearest(cells, toward.cost, at)
        return None

    def _out_of_reach(self, combat: Mapping[str, Any], actor: str) -> GridPoint | None:
        """Where it can't walk up to anybody and strike this turn, else out of everyone's reach, else within it; always
        with a way to the hero, and the nearest first."""
        row, rows = _d(_d(combat.get("participants")).get(actor)), self.standing(combat)
        reach, size = self.reach_of(combat, actor), self.size_of(row)
        those = [cell for one, cell in rows.items() if not distance.is_foe(combat, one)] or [self.hero]
        ways = [self.bare(cell) for cell in those]
        strikes = points.foes(row) - points.least_blow(row)  # what it can walk and still strike

        def near(cell: GridPoint) -> int:
            return min(found.cost(cell) if cell in found else _NO_WAY for found in ways)

        free = self._free(combat, actor, self.bare(self.hero))
        # Its way to somebody is theirs to it, less its own square, which it needn't pay for.
        away = [cell for cell in free if not any(self.hand_reaches(body_at(cell, size), (one,), reach) for one in those)]
        safe = [cell for cell in away if near(cell) - self.price(cell) - (reach - 1) > strikes]
        return self._nearest(safe or away or free, near, self.hero)

    @staticmethod
    def _nearest(cells: Iterable[GridPoint], cost: Callable[[GridPoint], int], to: GridPoint) -> GridPoint | None:
        return min(cells, key=lambda cell: (cost(cell), steps(to, cell), cell[1], cell[0]), default=None)


__all__ = ["TacticalEntry"]
