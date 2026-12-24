"""Where the companions walk in a fight on the map (docs/rpg/design/fight-tactics.md, 7 and 8): beside whom they guard,
to the far side of a foe, to where their mending reaches, to a square they were told to hold, or out of the foes' way.

It answers with ways and changes nothing: whose way it is, and when they go it, is ``rules/combat/members.py``'s."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.rules.combat import foe_powers, leftovers
from app.apps.rpg.rules.combat.runtime_core import living_party_ids
from app.apps.rpg.world.map_effective_geometry import effective_terrain_rule
from app.apps.rpg.world.map_grid_contracts import GridPoint
from app.apps.rpg.world.tactical_entry import TacticalEntry
from app.apps.rpg.world.tactical_ground import Way, Ways, apart, body_at, steps


@dataclass(frozen=True)
class TacticalMembers(TacticalEntry):
    known: frozenset[GridPoint] | None = None  # the squares the hero has seen; none told: those they see from here

    def _at(self, combat: Mapping[str, Any], actor: str) -> GridPoint | None:
        return self.standing(combat).get(actor)

    def _cheapest(self, found: Ways, cells: Iterable[GridPoint],
                  first: Callable[[GridPoint], int] | None = None) -> Way | None:
        """The way to the cheapest of the squares, those ``first`` puts first before the others."""
        best = min(cells, key=lambda cell: (first(cell) if first else 0, found.cost(cell), steps(found.start, cell),
                                            cell[1], cell[0]), default=None)
        return found.way(best) if best is not None else None

    # -- beside somebody, and round a foe ------------------------------------------------------------------------------
    def to_side(self, combat: Mapping[str, Any], actor: str, ward: str, *, most: int | None = None,
                before: bool = False, unstruck: bool = False) -> Way | None:
        """Somebody's cheapest way to a square beside one of their own (``before``: on the side of the foe nearest that
        one, where they can choose); ``None`` when they stand there already or none is to be had for ``most``."""
        at, there = self._at(combat, actor), self._at(combat, ward)
        if at is None or there is None:
            return None
        body, size = self.body(combat, ward), self.size_of(_d(_d(combat.get("participants")).get(actor)))
        if self.beside(body_at(at, size), body):
            return None
        foes = list(self.foes(combat).values())
        near = min(foes, key=lambda foe: apart(there, foe), default=None) if before else None
        found = self.ways_of(combat, actor, most=most, unstruck=unstruck)
        cells = [cell for cell in found if self.beside(body_at(cell, size), body)]
        return self._cheapest(found, cells, (lambda cell: apart(cell, near)) if near is not None else None)

    def round(self, combat: Mapping[str, Any], actor: str, target: str, most: int, *, unstruck: bool = True) -> Way | None:
        """Somebody's cheapest way, for ``most`` points, to a square from which their hand gets to a foe while one of
        their own side stands opposite them, able to strike and with a hand on it too (section 7); a way of one square
        when they stand so already, ``None`` when there is no such square."""
        at, body = self._at(combat, actor), self.body(combat, target)
        if at is None or not body:
            return None
        facing = self.facing(combat, actor, target)
        if not facing:
            return None
        gets = self.within_hand(combat, actor, body)

        def there(cell: GridPoint) -> bool:
            return self.side_of(self.body(combat, actor, cell), body) in facing and gets(cell)

        if there(at):
            return Way((at,), 0)
        found = self.ways_of(combat, actor, most=most, unstruck=unstruck)
        return self._cheapest(found, (cell for cell in found if there(cell)))

    def to_strike(self, combat: Mapping[str, Any], actor: str, target: str, *, most: int | None = None) -> Way | None:
        """Somebody's cheapest way to where their hand gets to a foe without leaving anyone's reach; a way of one square
        when they stand there."""
        at, body = self._at(combat, actor), self.body(combat, target)
        if at is None or not body:
            return None
        gets = self.within_hand(combat, actor, body)
        if gets(at):
            return Way((at,), 0)
        found = self.ways_of(combat, actor, most=most, unstruck=True)
        return self._cheapest(found, (cell for cell in found if gets(cell)))

    def to_strike_beside(self, combat: Mapping[str, Any], actor: str, ward: str, foes: Iterable[str],
                         most: int) -> Way | None:
        """Somebody's cheapest way, for ``most`` points and out of nobody's reach, to a square beside one of their own
        from which their hand gets to a foe."""
        body, size = self.body(combat, ward), self.size_of(_d(_d(combat.get("participants")).get(actor)))
        hands = [self.within_hand(combat, actor, self.body(combat, foe)) for foe in foes if self.body(combat, foe)]
        found = self.ways_of(combat, actor, most=most, unstruck=True)
        return self._cheapest(found, (cell for cell in found if self.beside(body_at(cell, size), body)
                                      and any(gets(cell) for gets in hands)))

    def part(self, combat: Mapping[str, Any], actor: str, way: Way, most: int) -> tuple[tuple[GridPoint, ...], int]:
        """As much of a way as ``most`` pays for, ending on nobody's square, and what that much costs; nor where
        something burns, but at the end of a way that leads there."""
        taken = {cell for other, body in self.bodies(combat).items() if other != actor for cell in body} | {
            self.hero, *foe_powers.locked(combat, actor), *(leftovers.burning(combat) - {way.path[-1]})}
        spent, end = [0], 0
        for number, cell in enumerate(way.path[1:], 1):
            spent.append(spent[-1] + self.price(cell))
            if spent[-1] > most:
                break
            end = end if cell in taken else number
        return way.path[:end + 1], spent[end]

    # -- where a power reaches from ------------------------------------------------------------------------------------
    def in_range(self, combat: Mapping[str, Any], actor: str, other: str, squares: int, *,
                 at: GridPoint | None = None) -> str:
        """Why something that goes ``squares`` far doesn't get from somebody to another: ``far``, ``unseen``, or "" when
        it does. Of themselves everyone is in range. ``at``: from there."""
        if actor == other:
            return ""
        mine, theirs = self.body(combat, actor, at), self.body(combat, other)
        if not mine or not theirs:
            return "unseen"
        near = [(one, cell) for one in mine for cell in theirs if apart(one, cell) <= squares]
        if not near:
            return "far"
        return "" if any(self.sees(one, cell) for one, cell in near) else "unseen"

    def to_reach(self, combat: Mapping[str, Any], actor: str, other: str, squares: int, *,
                 unstruck: bool) -> Way | None:
        """Somebody's cheapest way to where something that goes ``squares`` far gets to another; a way of one square when
        it does from here; ``None`` when no way leads to such a square. ``unstruck``: without leaving anyone's reach."""
        at = self._at(combat, actor)
        if at is None or self._at(combat, other) is None:
            return None
        if not self.in_range(combat, actor, other, squares):
            return Way((at,), 0)
        found = self.ways_of(combat, actor, unstruck=unstruck)
        return self._cheapest(found, (cell for cell in found
                                      if not self.in_range(combat, actor, other, squares, at=cell)))

    def joined(self, combat: Mapping[str, Any], actor: str, other: str) -> bool:
        """Whether one can be got to from another over the ground, whoever stands on it."""
        return self._joined(self.body(combat, actor), self.body(combat, other))

    def cut_off(self, combat: Mapping[str, Any], actor: str, target: str) -> bool:
        """Whether no way at all leads one to where their hand gets to a foe, not even past those who would strike them
        for it: a wall is between, or whoever stands in the only way."""
        at, body = self._at(combat, actor), self.body(combat, target)
        if at is None or not body:
            return True
        gets = self.within_hand(combat, actor, body)
        return not (gets(at) or any(gets(cell) for cell in self.ways_of(combat, actor)))

    # -- squares something breaks over soon (section 11) -----------------------------------------------------------------
    def out_of_locked(self, combat: Mapping[str, Any], actor: str, most: int) -> Way | None:
        """Somebody's cheapest way, for ``most`` points, out of squares that something breaks over soon; one that leaves
        nobody's reach before one that does. ``None`` when they stand in none, stay for an order, or can't get out."""
        at, locked = self._at(combat, actor), foe_powers.locked(combat, actor)
        if at is None or locked.isdisjoint(self.body(combat, actor)):
            return None
        ways = (self.ways_of(combat, actor, most=most, unstruck=unstruck) for unstruck in (True, False))
        return next((way for found in ways if (way := self._cheapest(found, (cell for cell in found if cell != at)))), None)

    # -- what lies on the ground (section 12) ----------------------------------------------------------------------------
    def out_of_the_fire(self, combat: Mapping[str, Any], actor: str, most: int, *, target: str = "", shoots: bool = False
                        ) -> Way | None:
        """Somebody's way out of what lies burning where they stand: for ``most`` points and out of nobody's reach, to
        the nearest square outside from which they would still get at ``target``, else to the nearest outside. ``None``
        when they stand in none, or none is to be had."""
        burning = leftovers.burning(combat)
        if burning.isdisjoint(self.body(combat, actor)):
            return None
        size = self.size_of(_d(_d(combat.get("participants")).get(actor)))
        found = self.ways_of(combat, actor, most=most, unstruck=True)
        outside = [cell for cell in found if burning.isdisjoint(body_at(cell, size))]
        body = self.body(combat, target) if target else ()
        gets = (self.in_sight(combat, actor, target) if shoots else self.within_hand(combat, actor, body)) if body else None
        return self._cheapest(found, outside, (lambda cell: 0 if gets(cell) else 1) if gets else None)

    # -- a square of their own -----------------------------------------------------------------------------------------
    def far_from_foes(self, combat: Mapping[str, Any], actor: str, most: int, *, unstruck: bool) -> Way | None:
        """Somebody's way to the square farthest from the foe nearest it, for ``most`` points; ``None`` when no square is
        farther than the one they stand on. ``unstruck``: without leaving anyone's reach."""
        at, foes = self._at(combat, actor), list(self.foes(combat).values())
        if at is None or not foes:
            return None

        def off(cell: GridPoint) -> int:
            return min(apart(cell, foe) for foe in foes)

        found, here = self.ways_of(combat, actor, most=most, unstruck=unstruck), off(at)
        return self._cheapest(found, (cell for cell in found if off(cell) > here), lambda cell: -off(cell))

    def to_square(self, combat: Mapping[str, Any], actor: str, cell: GridPoint, most: int) -> Way | None:
        """As much of somebody's way to a square as ``most`` pays for, or as near it as they come while it is taken or
        the way is shut; ``None`` when they stand there, or can't get nearer."""
        at = self._at(combat, actor)
        if at is None or at == cell:
            return None
        if cell in leftovers.burning(combat):  # the square itself is asked for, so they end even there (section 12)
            found = self.ways_of(combat, actor, most=most, into=True)
            if cell in found:
                return found.way(cell)
        found = self.ways_of(combat, actor)
        if cell in found:
            way = found.as_far(found.way(cell), most)
        else:
            toward = self.bare(cell)
            near = [one for one in found if found.cost(one) <= most and one in toward and at in toward
                    and toward.cost(one) < toward.cost(at)]
            best = min(near, key=lambda one: (toward.cost(one), found.cost(one), one[1], one[0]), default=None)
            if best is None:
                return None
            way = found.way(best)
        return way if len(way.path) > 1 else None

    # -- the squares the hero may name (section 8) ---------------------------------------------------------------------
    def knows(self, cell: GridPoint) -> bool:
        """Whether the hero has seen a square, or sees it now."""
        return self.inside(cell) and (self.sees(self.hero, cell) or self.known is not None and cell in self.known)

    def _seen_ways(self, start: GridPoint) -> Ways:
        """The ways over the ground the hero knows, whoever stands on it: nobody out of their sight is told of."""
        kept = self.kept.setdefault("seen_ways", {})
        if (self.hero, start) not in kept:
            kept[self.hero, start] = self.ways(start, (cell for cell in self.ground if not self.knows(cell)))
        return kept[self.hero, start]

    def _seen_on(self, combat: Mapping[str, Any], cell: GridPoint, but: str) -> str:
        """Whom the hero sees standing on a square: one of the fight by their id, a bystander as ``somebody``."""
        if not self.sees(self.hero, cell):
            return ""
        on = next((one for one, body in self.bodies(combat).items() if one != but and cell in body), "")
        return on or ("player" if cell == self.hero else "somebody" if cell in self.bystanders() else "")

    def why_not_held(self, combat: Mapping[str, Any], actor: str, cell: GridPoint) -> tuple[str, str]:
        """Why a companion can't be told to hold a square, and what the reason is about: ``unknown``, ``blocked`` with
        the ground's name, ``taken`` with who stands there, ``no_way``; two empty words when they can."""
        at = self._at(combat, actor)
        if not self.knows(cell):
            return "unknown", ""
        if not self.open(cell):
            rule = effective_terrain_rule(self.definition, self.snapshot, cell)
            return "blocked", rule.terrain_id.replace("_", " ")
        on = self._seen_on(combat, cell, actor)
        if on:
            return "taken", on
        if at is None or cell != at and cell not in self._seen_ways(at):
            return "no_way", ""
        return "", ""

    def may_hold(self, combat: Mapping[str, Any], actor: str) -> list[GridPoint]:
        """Every square a companion can be told to hold, in reading order."""
        at = self._at(combat, actor)
        if at is None:
            return []
        return sorted((cell for cell in self._seen_ways(at) if not self._seen_on(combat, cell, actor)),
                      key=lambda cell: (cell[1], cell[0]))

    def party(self, combat: Mapping[str, Any], seen: Iterable[GridPoint]) -> list[dict[str, Any]]:
        """The companions still in the fight, as the hero's grid offers them for orders (section 15): where each stands,
        while the hero sees them, and the squares they may be told to hold."""
        seen = set(seen)
        return [{"actor_id": one, **({"cell": list(at)} if (at := self._at(combat, one)) in seen else {}),
                 "may_hold": [list(cell) for cell in self.may_hold(combat, one)]}
                for one in living_party_ids(dict(combat)) if one != "player"]

    def hold_near(self, combat: Mapping[str, Any], actor: str, whom: Iterable[GridPoint], *, on: bool = False
                  ) -> GridPoint | None:
        """The square nearest a companion that they may hold beside any of those squares (``on``: or on one itself)."""
        at, those = self._at(combat, actor), list(whom)
        if at is None:
            return None
        ways = self._seen_ways(at)
        cells = [cell for cell in self.may_hold(combat, actor)
                 if any(self.touches(cell, one) or on and cell == one for one in those)]
        return min(cells, key=lambda cell: (on and cell not in those, ways.cost(cell), cell[1], cell[0]), default=None)


__all__ = ["TacticalMembers"]
