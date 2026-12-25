"""Where everybody in a fight comes to stand as it gets its squares, and whoever joins it later
(docs/rpg/design/fight-tactics.md, 3)."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat import distance, habits
from app.apps.rpg.rules.combat.tactics import leader
from app.apps.rpg.world.map_grid_contracts import GridPoint
from app.apps.rpg.world.tactical_ground import body_at, cell_of
from app.apps.rpg.world.tactical_posts import TacticalPosts

_FORWARD = frozenset({"front", "protector"})
_BACK = frozenset({"ranged", "keeps_back"})


@dataclass(frozen=True)
class TacticalEntry(TacticalPosts):
    def enter(self, combat: dict[str, Any], *, role_of: Callable[[str], str] | None = None, leaving: bool = False,
              struck: str = "") -> bool:
        """A square for each one of the fight who has none yet: first the foes that hold a place, each its own, and
        before them the leader they hold it for; then those who fight for the hero, about them; then the foes that stand
        beside somebody, beside them; then the other foes, where they can't walk up and strike this turn; and last
        whoever was called, near whoever called them (section 12). The one the hero ``struck`` by hand stays beside
        them, whatever its habit. One that finds none waits. ``leaving``: at the end of a turn, when no foe is on the
        field and none can be given a square, the fight leaves the map for good. Whether it changed."""
        if combat.get("off_grid"):
            return False
        rows = _d(combat.get("participants"))
        fighting = [actor for actor in distance.in_turn_order(combat) if actor != "player"
                    and distance.in_the_fight(_d(rows.get(actor)))]
        called = [actor for actor in fighting if _s(rows[actor].get("summoned_by")) and cell_of(rows[actor]) is None]
        fighting = [actor for actor in fighting if actor not in called]
        new = [actor for actor in fighting if cell_of(_d(rows.get(actor))) is None]
        foes = [actor for actor in fighting if distance.is_foe(combat, actor)]
        placed = self._stand_where_they_were(combat, [actor for actor in foes if actor not in new], struck)
        if not new and not called:
            return placed
        foes = [actor for actor in foes if actor in new]
        for actor in new:
            self._stoops_in(combat, rows[actor], actor)
        placed = self._take_their_places(combat, foes, struck) or placed
        coming = sum(1 for actor in foes if cell_of(rows[actor]) is None and "player" in map(_s, _l(rows[actor].get("engaged"))))
        for actor in (one for one in new if one not in foes):
            placed = self._put(rows[actor], self._about_the_hero(combat, actor, coming, role_of)) or placed
            if habits.moves_of(rows[actor]) == "hold" and _s(rows[actor].get("side")) != "party" and cell_of(rows[actor]):
                self._holds(combat, actor)
        for actor in foes:
            engaged = [] if cell_of(rows[actor]) else self._beside_whom(combat, rows[actor])
            if engaged:
                placed = self._put(rows[actor], self._beside(combat, actor, engaged, holds=actor == struck)) or placed
                if habits.moves_of(rows[actor]) == "hold" and cell_of(rows[actor]):
                    self._holds(combat, actor)
        for actor in foes:
            if cell_of(rows[actor]) is None:
                placed = self._put(rows[actor], self._out_of_reach(combat, actor)) or placed
        for actor in called:
            self._stoops_in(combat, rows[actor], actor)
            placed = self._put(rows[actor], self.near_its_maker(combat, rows[actor])) or placed
        if self.foes(combat):
            combat["on_grid"] = True
        elif leaving:
            distance.leave_the_grid(combat)
            return True
        return placed

    def near_its_maker(self, combat: Mapping[str, Any], row: Mapping[str, Any], *, within: int = 0) -> GridPoint | None:
        """The free square a creature somebody called would stand on: the nearest to them by way, however far that is, or
        none while they have no square. ``within``: only one so many squares from them (section 12)."""
        maker, actor = self.bodies(combat).get(_s(row.get("summoned_by"))), _s(row.get("actor_id"))
        if not maker:
            return None
        there = {**combat, "participants": {**_d(combat.get("participants")), actor: row}}
        toward, size = self.bare(maker[0]), self.size_of(row)
        cells = [cell for cell in self._free(there, actor, toward)
                 if not within or self.gap(body_at(cell, size), maker) <= within]
        return self._nearest(cells, toward.cost, maker[0])

    def _stoops_in(self, combat: Mapping[str, Any], row: dict[str, Any], actor: str) -> None:
        """One too big for every place there is comes in stooping, on one square (section 9)."""
        row.pop("stooping", None)
        if distance.size_of(row) > 1 and not self._free(combat, actor, self.bare(self.hero)):
            row["stooping"] = True

    def _stand_where_they_were(self, combat: dict[str, Any], standing: list[str], struck: str) -> bool:
        """People of a drawn room turned foes stand where they stood; one who holds has that for its place."""
        rows = _d(combat.get("participants"))
        holders = [actor for actor in standing if habits.moves_of(rows[actor]) == "hold" and not rows[actor].get("post")]
        for actor in holders:
            if struck and actor != struck and leader(combat, "enemy") == struck:
                rows[actor]["moves"] = "press"
            else:
                self._holds(combat, actor)
        return bool(holders)

    def _take_their_places(self, combat: dict[str, Any], foes: list[str], struck: str) -> bool:
        """The foes that hold, each in its place, and their leader before them (section 6): whoever they stood beside in
        a fight told in text, they fall back to it, and nobody strikes them for that. They have no place to keep once the
        hero has struck at the leader they would keep it for."""
        rows, lead = _d(combat.get("participants")), leader(combat, "enemy")
        holders = [actor for actor in foes if actor not in (struck, lead) and habits.moves_of(rows[actor]) == "hold"]
        if lead == struck and lead:
            for actor in holders:
                rows[actor]["moves"] = "press"
            return False
        placed = False
        if holders and lead in foes:
            own = (self.place_to_hold(combat, lead, "") if habits.moves_of(rows[lead]) == "hold"
                   else self._out_of_reach(combat, lead))
            placed = self._stands(combat, lead, own)
        elif lead in foes and lead != struck and habits.moves_of(rows[lead]) == "hold":
            holders = [lead]
        elif not lead:
            holders = [actor for actor in foes if actor != struck and habits.moves_of(rows[actor]) == "hold"]
        for actor in holders:
            placed = self._stands(combat, actor, self.place_to_hold(combat, actor, lead)) or placed
        return placed

    def _stands(self, combat: dict[str, Any], actor: str, cell: GridPoint | None) -> bool:
        row = _d(_d(combat.get("participants")).get(actor))
        if not self._put(row, cell):
            return False
        left_somebody = bool(_l(row.get("engaged")))
        row["engaged"] = []
        if habits.moves_of(row) == "hold":
            self._holds(combat, actor)
            if left_somebody or habits.sight(combat, self, actor):
                row["took_place"] = True  # the turn says so (``foe_warnings.announced``)
        return True

    def _holds(self, combat: dict[str, Any], actor: str) -> None:
        """The square somebody stands on is the place they keep; what comes of it from here on is watched."""
        row = _d(_d(combat.get("participants")).get(actor))
        row["post"], row["watched"] = list(cell_of(row) or ()), len(_l(combat.get("combat_log")))
        habits.saw(combat, self, actor, "hold")

    @staticmethod
    def _put(row: dict[str, Any], cell: GridPoint | None) -> bool:
        if cell is not None:
            row["cell"] = [cell[0], cell[1]]
        return cell is not None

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

    def _beside(self, combat: Mapping[str, Any], actor: str, engaged: list[str], *, holds: bool = False) -> GridPoint | None:
        """Beside all of those it stood beside; else beside the hero, if they are one of them; else beside the first; else
        the nearest free square to the first. One that ``holds`` takes of those the best to hold (section 6)."""
        holds = holds and habits.moves_of(_d(_d(combat.get("participants")).get(actor))) == "hold"
        bodies, size = self.bodies(combat), self.size_of(_d(_d(combat.get("participants")).get(actor)))
        whom = sorted(engaged, key=lambda one: one != "player")
        for those in (whom, whom[:1], engaged[:1], []):
            at = bodies[those[0] if those else engaged[0]][0]
            toward = self.bare(at)
            cells = [cell for cell in self._free(combat, actor, toward)
                     if all(self.beside(body_at(cell, size), bodies[one]) for one in those)]
            if cells and holds:
                return self.place_to_hold(combat, actor, leader(combat, "enemy"), among=cells)
            if cells:
                return self._nearest(cells, toward.cost, at)
        return None


__all__ = ["TacticalEntry"]
