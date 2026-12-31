"""The squares a fight stands on (docs/rpg/design/fight-tactics.md, 3): who is where, who touches, sees and reaches
whom, and what a way over the ground costs.

``TacticalGround`` is the first part of what the fight's rules are given as their ground (``tactical_field.py``): the
others' walks (``tactical_walks.py``) and the hero's own stand on it. It reads the map and the fight; ``read`` hands
what the squares say to the one writer (``distance.read_squares``).
"""
from __future__ import annotations

import heapq
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.rules.combat import distance, foe_powers, leftovers
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.world.map_actor_footprints import actor_footprint_cells
from app.apps.rpg.world.map_effective_geometry import effective_is_walkable, effective_movement_cost
from app.apps.rpg.world.map_grid_contracts import GridMapDefinition, GridPoint
from app.apps.rpg.world.map_instance_runtime import CampaignMapInstanceSnapshot
from app.apps.rpg.world.map_observer_runtime import has_line_of_sight, line_cells
from app.apps.rpg.world.tactical_spatial import cover_between

AROUND = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))
Body = tuple[GridPoint, ...]


@dataclass(frozen=True)
class Way:
    """A way over the ground: each square of it, from where it starts, and what it costs in all."""

    path: tuple[GridPoint, ...]
    cost: int
    stoops: int | None = None  # from which square of the path on a big body goes as one of a single square (section 9)


@dataclass(frozen=True)
class Aim:
    """What stands between one who shoots and the one they aim at: how many squares, whether they see them, and what
    the cover adds."""

    squares: int
    seen: bool
    cover: int


def apart(a: GridPoint, b: GridPoint) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def steps(a: GridPoint, b: GridPoint) -> int:
    """How far over and down together: of two squares as near, the one straight ahead."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def cell_of(row: Mapping[str, Any]) -> GridPoint | None:
    cell = row.get("cell")
    return (int(cell[0]), int(cell[1])) if isinstance(cell, (list, tuple)) and len(cell) == 2 else None


def body_at(cell: GridPoint, size: int) -> Body:
    """The squares a body of ``size`` a side covers, ``cell`` being its upper-left one."""
    if size <= 1:
        return (cell,)
    return tuple((cell[0] + dx, cell[1] + dy) for dy in range(size) for dx in range(size))


@dataclass(frozen=True)
class Ways:
    """Every square one can get to from ``start``, with what it costs to get there and the one before it. ``held``: the
    squares of their own side's people, which are walked through and never stood on (fight-tactics.md, 3)."""

    start: GridPoint
    found: Mapping[GridPoint, tuple[int, GridPoint | None]]
    held: frozenset[GridPoint] = frozenset()
    whole: "Ways | None" = None  # for one that stoops: its ways with all of its body
    stoops: Mapping[GridPoint, GridPoint] = field(default_factory=dict)  # each square it stoops onto, and from where

    def __contains__(self, cell: object) -> bool:
        return cell in self.found and (cell == self.start or cell not in self.held)

    def __iter__(self) -> Iterator[GridPoint]:
        return (cell for cell in self.found if cell == self.start or cell not in self.held)

    def __len__(self) -> int:
        return sum(1 for _ in self)

    def cost(self, cell: GridPoint) -> int:
        return self.found[cell][0]

    def way(self, to: GridPoint) -> Way:
        path = [to]
        while (before := self.found[path[-1]][1]) is not None:
            path.append(before)
        path.reverse()
        if self.whole is None:
            return Way(tuple(path), self.found[to][0])
        upright = self.whole.way(self.stoops[path[0]]).path
        return Way((*upright, *path), self.found[to][0], len(upright))

    def as_far(self, way: Way, most: int) -> Way:
        """As much of a way as ``most`` pays for, ending on no square one's own people stand on; nobody stoops at the
        very end of it."""
        upright = len(way.path) if way.stoops is None or self.whole is None else way.stoops
        by = [self if self.whole is None or number >= upright else self.whole for number in range(len(way.path))]
        path = [cell for ways, cell in zip(by, way.path) if ways.found[cell][0] <= most]
        while len(path) > 1 and (path[-1] in by[len(path) - 1].held or len(path) == upright + 1):
            path.pop()
        return Way(tuple(path), by[len(path) - 1].found[path[-1]][0], upright if len(path) > upright else None)


@dataclass(frozen=True)
class TacticalGround:
    definition: GridMapDefinition
    snapshot: CampaignMapInstanceSnapshot  # the hero and the place's people on it; the fighters' squares are the fight's
    hero_id: str
    walked: tuple[GridPoint, ...] = ()  # the hero's way this command, from where they stood
    ground: Mapping[GridPoint, int] = field(default_factory=dict, repr=False, compare=False)  # each open square's price
    # What is worked out once and stays so while the hero walks: the areas of open ground, who sees what, their reach.
    kept: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    def __post_init__(self) -> None:
        if not self.ground:
            object.__setattr__(self, "ground", {
                cell: points.square(effective_movement_cost(self.definition, self.snapshot, cell))
                for cell in ((x, y) for y in range(self.definition.height) for x in range(self.definition.width))
                if effective_is_walkable(self.definition, self.snapshot, cell)})

    # -- the squares ---------------------------------------------------------------------------------------------------
    @property
    def hero(self) -> GridPoint:
        return self.snapshot.actor(self.hero_id).cell

    def inside(self, cell: GridPoint) -> bool:
        return 0 <= cell[0] < self.definition.width and 0 <= cell[1] < self.definition.height

    def lies(self, combat: Mapping[str, Any]) -> None:
        """Take in the barriers of the fight as they stand now (section 12): their squares are walls while they do.
        What was worked out about the ground with others in their place is dropped."""
        up = tuple((tuple(sorted(leftovers.cells(row))), row.get("sight") is not False) for row in leftovers.barriers(combat))
        if up == self.kept.get("barriers", ()):
            return
        drawn = self.kept.setdefault("drawn", dict(self.ground))
        kept: dict[str, Any] = {name: self.kept[name] for name in ("drawn", "drawn_areas", "reach", "pushed") if name in self.kept}
        self.kept.clear()
        self.kept.update(kept, barriers=up, blind=frozenset(cell for cells, seen in up if not seen for cell in cells))
        shut = {cell for cells, _ in up for cell in cells}
        self.ground.clear()  # type: ignore[attr-defined]
        self.ground.update({cell: price for cell, price in drawn.items() if cell not in shut})  # type: ignore[attr-defined]

    def open(self, cell: GridPoint) -> bool:
        return cell in self.ground

    def price(self, cell: GridPoint) -> int:
        return self.ground[cell]

    def touches(self, a: GridPoint, b: GridPoint) -> bool:
        """Whether the two squares are beside each other, with no wall's corner between them."""
        if a == b or apart(a, b) != 1:
            return False
        return a[0] == b[0] or a[1] == b[1] or self.open((a[0], b[1])) or self.open((b[0], a[1]))

    def sees(self, a: GridPoint, b: GridPoint) -> bool:
        if apart(a, b) <= 1:
            return a == b or self.touches(a, b)
        seen = self.kept.setdefault("seen", {})
        if (a, b) not in seen:
            blind = self.kept.get("blind") or ()
            seen[a, b] = has_line_of_sight(self.definition, a, b, snapshot=self.snapshot) and not (
                blind and any(cell in blind for cell in line_cells(a, b)[1:-1]))
        return bool(seen[a, b])

    def cover_of(self, shooter: Body, target: Body) -> int:
        """What the ground adds to the defence of a body that is seen, against a shot from there (section 10)."""
        known = self.kept.setdefault("cover", {})
        if (shooter, target) not in known:
            known[shooter, target] = cover_between(self.definition, self.snapshot, shooter, target)[1]
        return int(known[shooter, target])

    def shot(self, combat: Mapping[str, Any], actor: str, other: str, *, at: GridPoint | None = None,
             stoops: bool = False) -> int | None:
        """What cover adds to the defence of one whom somebody shoots at, from ``at`` or where they stand; ``None``
        when they don't see them."""
        mine, theirs = self.body(combat, actor, at, stoops=stoops), self.body(combat, other)
        if not any(self.sees(one, cell) for one in mine for cell in theirs):
            return None
        return self.cover_of(mine, theirs)

    # -- bodies --------------------------------------------------------------------------------------------------------
    @staticmethod
    def size_of(row: Mapping[str, Any]) -> int:
        """How many squares a side somebody's body covers now: one for one that stoops (section 9)."""
        return distance.size_now(row)

    def body(self, combat: Mapping[str, Any], actor: str, at: GridPoint | None = None, *, stoops: bool = False) -> Body:
        """The squares somebody covers, from ``at`` or where they stand (``stoops``: the one they would stoop on); none
        for one without a square."""
        if actor == "player":
            return (at or self.hero,)
        row = _d(_d(combat.get("participants")).get(actor))
        cell = at or cell_of(row)
        return body_at(cell, 1 if stoops else self.size_of(row)) if cell is not None else ()

    def standing(self, combat: Mapping[str, Any]) -> dict[str, GridPoint]:
        """The square of each one still in the fight who has one, the hero's first."""
        rows = _d(combat.get("participants"))
        hero = {"player": self.hero} if distance.in_the_fight(_d(rows.get("player"))) else {}
        return {**hero, **{actor: cell for actor, row in sorted(rows.items())
                           if actor != "player" and distance.in_the_fight(_d(row)) and (cell := cell_of(_d(row)))}}

    def foes(self, combat: Mapping[str, Any]) -> dict[str, GridPoint]:
        """The square of each foe still fighting that has one."""
        return {actor: cell for actor, cell in self.standing(combat).items() if distance.is_foe(combat, actor)}

    def bodies(self, combat: Mapping[str, Any]) -> dict[str, Body]:
        return {actor: self.body(combat, actor, at) for actor, at in self.standing(combat).items()}

    @staticmethod
    def gap(one: Body, other: Body) -> int:
        """How many squares two bodies stand from each other: one for those side by side."""
        return min(apart(a, b) for a in one for b in other)

    def bystanders(self) -> set[GridPoint]:
        """Where the place's people stand who are none of the fight's: in everybody's way."""
        return {cell for actor in self.snapshot.actors if actor.actor_id != self.hero_id
                for cell in actor_footprint_cells(actor)}

    def taken(self, combat: Mapping[str, Any]) -> set[GridPoint]:
        """Every square somebody stands on."""
        return {self.hero, *self.bystanders(), *(cell for body in self.bodies(combat).values() for cell in body)}

    # -- reach ---------------------------------------------------------------------------------------------------------
    def reach_of(self, combat: Mapping[str, Any], actor: str) -> int:
        """How many squares somebody's hand gets to: the hero's by what they hold (``read``), another's their row's."""
        if actor == "player":
            return int(self.kept.get("reach") or distance.REACH)
        return max(distance.REACH, int(_d(_d(combat.get("participants")).get(actor)).get("reach") or 0))

    def gets_to(self, a: GridPoint, b: GridPoint, reach: int) -> bool:
        """Whether a hand of ``reach`` gets from the one square to the other."""
        return self.touches(a, b) if apart(a, b) <= 1 else apart(a, b) <= reach and self.sees(a, b)

    def beside(self, a: Iterable[GridPoint], b: Body) -> bool:
        return any(self.touches(one, other) for one in a for other in b)

    def hand_reaches(self, a: Iterable[GridPoint], b: Body, reach: int) -> bool:
        return any(self.gets_to(one, other, reach) for one in a for other in b)

    # -- ways ----------------------------------------------------------------------------------------------------------
    def ways(self, start: GridPoint, blocked: Iterable[GridPoint] = (), *, held: Iterable[GridPoint] = (),
             most: int | None = None, may: Callable[[GridPoint, GridPoint], bool] | None = None, size: int = 1,
             dear: frozenset[GridPoint] = frozenset()) -> Ways:
        """What it costs to reach each square from ``start`` by the cheapest way (of two as cheap, the shorter), and
        the square before it; never over ``blocked``, nor past a corner one of them or a wall makes. ``held`` is
        walked through and not stood on. ``may``: which steps they would take. A body of ``size`` squares a side goes
        where all of it fits, and each of its squares is the upper-left one of where it stands (section 9). ``dear``:
        squares gone round where it can be done (``leftovers.DEARER``), though they cost no more than others."""
        if dear:
            return self._round_them(start, blocked, held, most, may, size, dear)
        if size > 1:
            return self._big_ways(start, set(blocked), set(held), most, may, size)
        shut, next_to = set(blocked) - {start}, self.kept.setdefault("next_to", {})
        found: dict[GridPoint, tuple[int, int, GridPoint | None]] = {start: (0, 0, None)}
        frontier: list[tuple[int, int, int, GridPoint]] = [(0, 0, 0, start)]
        added = 0
        while frontier:
            cost, length, _, cell = heapq.heappop(frontier)
            if (cost, length) != found[cell][:2]:
                continue
            for to, price, far, corners in next_to.get(cell) or self._next_to(cell):
                spent, gone = cost + price, length + far
                if to in shut or (most is not None and spent > most) or (to in found and (spent, gone) >= found[to][:2]):
                    continue
                if corners and (corners[0] in shut or corners[1] in shut):
                    continue
                if may is not None and not may(cell, to):
                    continue
                found[to] = (spent, gone, cell)
                added += 1
                heapq.heappush(frontier, (spent, gone, added, to))
        return Ways(start, {cell: (cost, before) for cell, (cost, _, before) in found.items()}, frozenset(held) - {start})

    def _round_them(self, start: GridPoint, blocked: Iterable[GridPoint], held: Iterable[GridPoint], most: int | None,
                    may: Callable[[GridPoint, GridPoint], bool] | None, size: int, dear: frozenset[GridPoint]) -> Ways:
        """The ways chosen as if each of the ``dear`` squares cost so much more, each told with what it does cost."""
        known = self.kept.setdefault("dearer", {})
        if dear not in known:
            known[dear] = replace(self, ground={cell: price + leftovers.DEARER if cell in dear else price
                                                for cell, price in self.ground.items()}, kept={})
        found = known[dear].ways(start, blocked, held=held, may=may, size=size)
        costs = self._costs(found, size)
        return replace(found, found={cell: (costs[cell], before) for cell, (_, before) in found.found.items()
                                     if most is None or costs[cell] <= most})

    def _big_ways(self, start: GridPoint, blocked: set[GridPoint], held: set[GridPoint], most: int | None,
                  may: Callable[[GridPoint, GridPoint], bool] | None, size: int) -> Ways:
        def over(cells: set[GridPoint]) -> set[GridPoint]:
            """Where a body would lie on one of those squares."""
            return {(x - dx, y - dy) for x, y in cells for dx in range(size) for dy in range(size)}

        shut, own, next_to = over(blocked) - {start}, over(held) - {start}, self.kept.setdefault(f"next_to_{size}", {})
        found: dict[GridPoint, tuple[int, int, GridPoint | None]] = {start: (0, 0, None)}
        frontier: list[tuple[int, int, int, GridPoint]] = [(0, 0, 0, start)]
        added = 0
        while frontier:
            cost, length, _, cell = heapq.heappop(frontier)
            if (cost, length) != found[cell][:2]:
                continue
            if cell not in next_to:
                next_to[cell] = self._big_steps(cell, size)
            for to, price, far, corners in next_to[cell]:
                spent, gone = cost + price, length + far
                if to in shut or (most is not None and spent > most) or (to in found and (spent, gone) >= found[to][:2]):
                    continue
                if any(corner in shut for corner in corners) or may is not None and not may(cell, to):
                    continue
                found[to] = (spent, gone, cell)
                added += 1
                heapq.heappush(frontier, (spent, gone, added, to))
        return Ways(start, {cell: (cost, before) for cell, (cost, _, before) in found.items()}, frozenset(own))

    def _big_steps(self, cell: GridPoint, size: int) -> list[tuple[GridPoint, int, int, tuple[GridPoint, ...]]]:
        """The steps the ground alone allows a big body, as ``_next_to`` has them for one of a single square: each
        costs what the dearest of the squares it newly covers does."""
        def fits(at: GridPoint) -> bool:
            return all(one in self.ground for one in body_at(at, size))

        here, (x, y) = set(body_at(cell, size)), cell
        out: list[tuple[GridPoint, int, int, tuple[GridPoint, ...]]] = []
        for dx, dy in AROUND:
            to, corners = (x + dx, y + dy), ((x + dx, y), (x, y + dy)) if dx and dy else ()
            if fits(to) and all(fits(corner) for corner in corners):
                price = max(self.ground[one] for one in body_at(to, size) if one not in here)
                out.append((to, price, 14 if dx and dy else 10, corners))
        return out

    def _next_to(self, cell: GridPoint) -> list[tuple[GridPoint, int, int, tuple[GridPoint, ...]]]:
        """The steps the ground alone allows from a square, worked out once: where to, what it costs, how long it is
        (ten, and fourteen across a corner), and the two squares a corner's step goes between."""
        x, y = cell
        found: list[tuple[GridPoint, int, int, tuple[GridPoint, ...]]] = [
            ((x + dx, y + dy), self.ground[x + dx, y + dy], 14 if dx and dy else 10,
             ((x + dx, y), (x, y + dy)) if dx and dy else ())
            for dx, dy in AROUND
            if (x + dx, y + dy) in self.ground and not (dx and dy and not ((x + dx, y) in self.ground
                                                                           and (x, y + dy) in self.ground))]
        self.kept.setdefault("next_to", {})[cell] = found
        return found

    def ways_of(self, combat: Mapping[str, Any], actor: str, *, most: int | None = None, unstruck: bool = False,
                into: bool = False) -> Ways:
        """Somebody's ways from where they stand: through their own side's people and the squares something breaks over
        soon (section 11), never through the other side's or a bystander. ``unstruck``: only over steps that take them
        out of nobody's reach (section 5). Everyone but the hero goes round what lies burning on the ground where they
        can, and ends no way in it but ``into`` it (section 12)."""
        bodies = self.bodies(combat)
        foe = distance.is_foe(combat, actor)
        against = {cell for other, body in bodies.items() if distance.is_foe(combat, other) != foe for cell in body}
        own = {cell for other, body in bodies.items() if other != actor and distance.is_foe(combat, other) == foe
               for cell in body}
        if "player" not in bodies:  # a hero who is down still lies there
            (against if foe else own).add(self.hero)
        start = self.hero if actor == "player" else bodies[actor][0]
        row = _d(_d(combat.get("participants")).get(actor))
        size, pace = 1 if actor == "player" else self.size_of(row), "" if actor == "player" else distance.pace_of(row)
        most = most if most is None else distance.at_pace(pace, most)
        may = None
        if unstruck:
            strikers = [(body, self.reach_of(combat, other)) for other, body in bodies.items()
                        if distance.is_foe(combat, other) != foe]
            within: dict[GridPoint, frozenset[int]] = {}

            def by(cell: GridPoint) -> frozenset[int]:
                if cell not in within:
                    walker = self.body(combat, actor, cell)
                    within[cell] = frozenset(number for number, (body, reach) in enumerate(strikers)
                                             if self.hand_reaches(body, walker, reach))
                return within[cell]

            def may(cell: GridPoint, to: GridPoint) -> bool:
                return by(cell) <= by(to)
        held = own | foe_powers.locked(combat, actor)
        burning = leftovers.burning(combat) if actor != "player" else frozenset()
        found = self.ways(start, against | self.bystanders(), held=held if into else held | burning, most=most, may=may,
                          size=size, dear=burning)
        return found if not pace else replace(found, found={
            cell: (distance.paced(pace, cost), before) for cell, (cost, before) in found.found.items()})

    def stooping_ways(self, combat: Mapping[str, Any], actor: str, upright: Ways) -> Ways:
        """A big body's ways where it must stoop (section 9): whole along ``upright`` to some place, there onto one of
        the squares it covers, and on as a creature of one square. Of ways as cheap the one with most squares walked
        whole, then the place and the square it stoops onto, each by the highest and then the leftmost."""
        row = _d(_d(combat.get("participants")).get(actor))
        size, pace, foe = self.size_of(row), distance.pace_of(row), distance.is_foe(combat, actor)
        bodies = {other: body for other, body in self.bodies(combat).items() if other != actor}
        shut = self.bystanders() | {cell for other, body in bodies.items() if distance.is_foe(combat, other) != foe for cell in body}
        own = {cell for other, body in bodies.items() if distance.is_foe(combat, other) == foe for cell in body}
        if "player" not in bodies:
            (shut if foe else own).add(self.hero)
        next_to, whole = self.kept.setdefault("next_to", {}), self._costs(upright, size)
        burning = leftovers.burning(combat)
        frontier: list[tuple[Any, ...]] = []
        for place in upright:
            walked = len(upright.way(place).path) - 1
            for cell in body_at(place, size):
                frontier.append((whole[place], -walked, place[1], place[0], cell[1], cell[0], 0, cell, None))
        heapq.heapify(frontier)
        found: dict[GridPoint, tuple[int, GridPoint | None]] = {}
        stoops: dict[GridPoint, GridPoint] = {}
        while frontier:
            cost, walked, py, px, sy, sx, length, cell, before = heapq.heappop(frontier)
            if cell in found:
                continue
            found[cell] = (cost, before)
            if before is None:
                stoops[cell] = (px, py)
            for to, price, far, corners in next_to.get(cell) or self._next_to(cell):
                if to not in found and to not in shut and not any(corner in shut for corner in corners):
                    price += leftovers.DEARER if to in burning else 0
                    heapq.heappush(frontier, (cost + price, walked, py, px, sy, sx, length + far, to, cell))
        if burning:  # chosen as if it cost more, and told with what it does cost
            costs: dict[GridPoint, int] = {}
            for cell, (_, before) in found.items():  # each after the one before it
                costs[cell] = whole[stoops[cell]] if before is None else costs[before] + self.ground[cell]
            found = {cell: (costs[cell], before) for cell, (_, before) in found.items()}
        return Ways(upright.start, {cell: (distance.paced(pace, cost), before) for cell, (cost, before) in found.items()},
                    frozenset(own | burning | foe_powers.locked(combat, actor)), upright, stoops)

    def _costs(self, ways: Ways, size: int) -> dict[GridPoint, int]:
        """What each place costs by its squares alone: pace is reckoned once, over the whole way."""
        costs = {ways.start: 0}

        def cost(place: GridPoint) -> int:
            chain = []
            while place not in costs:
                chain.append(place)
                place = ways.found[place][1] or ways.start
            for one in reversed(chain):
                covered = set(body_at(place, size))
                costs[one] = costs[place] + max(self.ground[cell] for cell in body_at(one, size) if cell not in covered)
                place = one
            return costs[place]

        for place in ways.found:
            cost(place)
        return costs

    def area(self, cell: GridPoint) -> int:
        """Which part of the open ground a square lies in: all that can be got to from one another over the ground,
        whoever stands on it, parted once (fight-tactics.md, 3). Two in different parts are cut off."""
        if "areas" not in self.kept:
            self.kept["areas"] = self._parted(self.ground)
        return int(self.kept["areas"].get(cell) or 0)

    def drawn_area(self, cell: GridPoint) -> int:
        """The same of the ground as it was drawn, whatever barrier stands on it (Q-958)."""
        if "drawn" not in self.kept:
            return self.area(cell)
        if "drawn_areas" not in self.kept:
            self.kept["drawn_areas"] = self._parted(self.kept["drawn"])
        return int(self.kept["drawn_areas"].get(cell) or 0)

    @staticmethod
    def _parted(ground: Mapping[GridPoint, int]) -> dict[GridPoint, int]:
        areas: dict[GridPoint, int] = {}
        for start in ground:
            if start in areas:
                continue
            number = areas[start] = len(areas) + 1
            edge = [start]
            while edge:
                x, y = edge.pop()
                for dx, dy in AROUND:
                    to = (x + dx, y + dy)
                    if to in areas or to not in ground or (dx and dy and not (
                            (x + dx, y) in ground and (x, y + dy) in ground)):
                        continue
                    areas[to] = number
                    edge.append(to)
        return areas

    # -- what the squares say ------------------------------------------------------------------------------------------
    def read(self, combat: dict[str, Any], *, reach: int | None = None) -> None:
        """Who is beside whom, whom each one's hand gets to, who is reached from opposite sides and who is cut off,
        written by the one writer (``distance.read_squares``). ``reach``: how far the hero's hand gets, from what they
        hold; it is remembered until it is told again."""
        self.lies(combat)
        if reach is not None:
            self.kept["reach"] = reach
        if not distance.on_the_grid(combat):
            return
        bodies = self.bodies(combat)
        said: dict[str, dict[str, Any]] = {actor: {} for actor in bodies}
        reached: dict[str, list[str]] = {actor: [] for actor in bodies}  # by whom of the other side
        order = distance.sides_in_order(combat)
        for actor, body in bodies.items():
            foe, reach_now = distance.is_foe(combat, actor), self.reach_of(combat, actor)
            others = [other for other in order if other in bodies and other != actor]
            beside = [other for other in others if self.beside(body, bodies[other])]
            hands = [other for other in others if distance.is_foe(combat, other) != foe
                     and self.hand_reaches(body, bodies[other], reach_now)]
            for other in hands:
                reached[other].append(actor)
            against = [other for other in order if other in bodies and distance.is_foe(combat, other) != foe]
            said[actor] = {
                "reaches": hands,
                # One of its own side whose square it is walking through is as near as one beside it.
                "company": [other for other in others if distance.is_foe(combat, other) == foe
                            and (other in beside or set(bodies[other]) & set(body))],
                **({"engaged": [other for other in beside if distance.is_foe(combat, other) != foe],
                    "cut_off": bool(against) and not any(self._joined(body, bodies[other]) for other in against),
                    "walled_off": not self._joined(body, (self.hero,), drawn=True)} if foe else {})}
        for actor, body in bodies.items():
            sides = {other: self.side_of(bodies[other], body) for other in reached[actor]}
            said[actor]["opposite"] = [[one, other] for at, one in enumerate(sides) for other in list(sides)[at + 1:]
                                       if sides[one] != (0, 0) and sides[one] == (-sides[other][0], -sides[other][1])]
        distance.read_squares(combat, said)

    def _joined(self, a: Body, b: Body, *, drawn: bool = False) -> bool:
        area = self.drawn_area if drawn else self.area
        return bool({area(cell) for cell in a} & {area(cell) for cell in b} - {0})

    @staticmethod
    def side_of(body: Body, target: Body) -> tuple[int, int]:
        """On which side of a target somebody stands: wholly left of it, level with it or wholly right of it, and the
        same for above and below (fight-tactics.md, 7)."""
        def where(axis: int) -> int:
            mine, theirs = [cell[axis] for cell in body], [cell[axis] for cell in target]
            return -1 if max(mine) < min(theirs) else 1 if min(mine) > max(theirs) else 0
        return where(0), where(1)

    def leaves(self, combat: Mapping[str, Any], path: Iterable[GridPoint], *, walker: str = "player",
               stoops: int | None = None) -> list[tuple[str, ...]]:
        """For each step of a way, those of the other side whose hand it takes the walker out of (section 5).
        ``stoops``: from which square on they go stooping."""
        path, foe = tuple(path), distance.is_foe(combat, walker)
        bodies = {other: body for other, body in self.bodies(combat).items() if distance.is_foe(combat, other) != foe}
        at = [{other for other, body in bodies.items()
               if self.hand_reaches(body, self.body(combat, walker, cell, stoops=stoops is not None and number >= stoops),
                                    self.reach_of(combat, other))} for number, cell in enumerate(path)]
        return [tuple(other for other in bodies if other in before - after) for before, after in zip(at, at[1:])]


__all__ = ["AROUND", "Aim", "Body", "TacticalGround", "Way", "Ways", "apart", "body_at", "cell_of", "steps"]
