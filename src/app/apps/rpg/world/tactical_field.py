"""The ground a fight is fought on (docs/rpg/design/action-points.md 4 and 6, edge-reactions-and-sustain.md 3.3): the
hero's map as the fight may ask about it.

The fight's rules can't see squares. They are given a ``TacticalField``, and it answers with what the squares say: who
stands beside the hero and whom a blow reaches, what a way costs, where a foe that closes in would walk this turn
(worked out once, as the hero's turn ends), and where one that joins starts. It reads the map and the fight and writes
neither; the fight writes what it decides on its own section, and the turn commits the hero's way as the map's event.
"""
from __future__ import annotations

import heapq
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat import afflictions, distance, foe_powers, points
from app.apps.rpg.world.map_actor_footprints import actor_footprint_cells
from app.apps.rpg.world.map_effective_geometry import effective_is_walkable, effective_movement_cost
from app.apps.rpg.world.map_grid_contracts import GridMapDefinition, GridPoint
from app.apps.rpg.world.map_instance_runtime import CampaignMapInstanceSnapshot
from app.apps.rpg.world.map_observer_runtime import has_line_of_sight
from app.apps.rpg.world.tactical_spatial import evaluate_cover, foes_on_grid, hero_on_map, people_on_grid

_AROUND = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))


@dataclass(frozen=True)
class Way:
    """A way over the ground: each square of it, from where it starts, and what it costs in all."""

    path: tuple[GridPoint, ...]
    cost: int


@dataclass(frozen=True)
class Aim:
    """What stands between the hero and a foe: how many squares, whether they see it, and what its cover adds."""

    squares: int
    seen: bool
    cover: int


@dataclass(frozen=True)
class Walk:
    """Where a foe that closes in goes this turn, if it does: worked out before anyone acts, and carried out at most
    once. ``strikes``: it arrives beside the hero with the points for its blow (or is owed a turn, and pays none).
    ``counted``: what it was worked out by, for one with powers (powers.md, 7): the points left for the way, whether a
    power of its own is used before it, and the fewest points it strikes with; ``None`` for one that is to stay and
    prepare a power."""

    cell: GridPoint
    path: tuple[GridPoint, ...]
    cost: int
    arrives: bool
    strikes: bool
    counted: tuple[int, bool, int] | None = None


def _apart(a: GridPoint, b: GridPoint) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _steps(a: GridPoint, b: GridPoint) -> int:
    """How far over and down together: of two squares as near, the one straight ahead."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _cell(row: Mapping[str, Any]) -> GridPoint | None:
    cell = row.get("cell")
    return (int(cell[0]), int(cell[1])) if isinstance(cell, (list, tuple)) and len(cell) == 2 else None


@dataclass(frozen=True)
class TacticalField:
    definition: GridMapDefinition
    snapshot: CampaignMapInstanceSnapshot  # the hero and the place's people on it; the fight's foes are the fight's
    hero_id: str
    walked: tuple[GridPoint, ...] = ()  # the hero's way this command, from where they stood
    ground: Mapping[GridPoint, int] = field(default_factory=dict, repr=False, compare=False)  # each open square's price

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

    def open(self, cell: GridPoint) -> bool:
        return cell in self.ground

    def price(self, cell: GridPoint) -> int:
        return self.ground[cell]

    def touches(self, a: GridPoint, b: GridPoint) -> bool:
        """Whether the two squares are beside each other, with no wall's corner between them."""
        if a == b or _apart(a, b) != 1:
            return False
        return a[0] == b[0] or a[1] == b[1] or self.open((a[0], b[1])) or self.open((b[0], a[1]))

    def sees(self, a: GridPoint, b: GridPoint) -> bool:
        return (_apart(a, b) > 1 or self.touches(a, b)) and has_line_of_sight(self.definition, a, b, snapshot=self.snapshot)

    def standing(self, combat: Mapping[str, Any]) -> dict[str, GridPoint]:
        """The square of each foe still fighting that has one."""
        return {actor: cell for actor, row in sorted(_d(combat.get("participants")).items())
                if _s(_d(row).get("side")) == "enemy" and distance.in_the_fight(_d(row)) and (cell := _cell(_d(row)))}

    def _people(self, *, hero: bool = True) -> set[GridPoint]:
        return {cell for actor in self.snapshot.actors if hero or actor.actor_id != self.hero_id
                for cell in actor_footprint_cells(actor)}

    # -- ways ----------------------------------------------------------------------------------------------------------
    def ways(self, start: GridPoint, taken: Iterable[GridPoint] = (), *, most: int | None = None
             ) -> dict[GridPoint, tuple[int, GridPoint | None]]:
        """What it costs to reach each square from ``start`` by the cheapest way (of two as cheap, the shorter), and
        the square before it; never over ``taken``, nor past a corner one of them or a wall makes."""
        blocked = set(taken) - {start}

        def free(cell: GridPoint) -> bool:
            return cell not in blocked and self.open(cell)

        found: dict[GridPoint, tuple[int, int, GridPoint | None]] = {start: (0, 0, None)}
        frontier: list[tuple[int, int, int, GridPoint]] = [(0, 0, 0, start)]
        added = 0
        while frontier:
            cost, length, _, cell = heapq.heappop(frontier)
            if (cost, length) != found[cell][:2]:
                continue
            for dx, dy in _AROUND:
                to = (cell[0] + dx, cell[1] + dy)
                if not free(to) or (dx and dy and not (free((cell[0] + dx, cell[1])) and free((cell[0], cell[1] + dy)))):
                    continue
                spent, gone = cost + self.price(to), length + (14 if dx and dy else 10)
                if (most is not None and spent > most) or (to in found and (spent, gone) >= found[to][:2]):
                    continue
                found[to] = (spent, gone, cell)
                added += 1
                heapq.heappush(frontier, (spent, gone, added, to))
        return {cell: (cost, before) for cell, (cost, _, before) in found.items()}

    @staticmethod
    def _way(found: Mapping[GridPoint, tuple[int, GridPoint | None]], to: GridPoint) -> Way:
        path = [to]
        while (before := found[path[-1]][1]) is not None:
            path.append(before)
        return Way(tuple(reversed(path)), found[to][0])

    def _as_far(self, way: Way, most: int) -> Way:
        """As much of a way as ``most`` pays for."""
        cost, path = 0, [way.path[0]]
        for cell in way.path[1:]:
            if cost + self.price(cell) > most:
                break
            cost += self.price(cell)
            path.append(cell)
        return Way(tuple(path), cost)

    def heros_ways(self, combat: Mapping[str, Any], *, most: int | None = None
                   ) -> dict[GridPoint, tuple[int, GridPoint | None]]:
        if afflictions.has(_d(_d(combat.get("participants")).get("player")), "pinned"):
            return {self.hero: (0, None)}
        return self.ways(self.hero, {*self._people(hero=False), *self.standing(combat).values()}, most=most)

    def way_to(self, combat: Mapping[str, Any], to: GridPoint) -> Way | None:
        """The hero's cheapest way to a square, or ``None`` when there is none."""
        found = self.heros_ways(combat)
        return self._way(found, to) if to in found and to != self.hero else None

    def moved(self, path: Iterable[GridPoint]) -> "TacticalField":
        """The ground with the hero at the end of ``path``."""
        path = tuple(path)
        if len(path) < 2:
            return self
        actors = tuple(actor.model_copy(update={"cell": path[-1]}) if actor.actor_id == self.hero_id else actor
                       for actor in self.snapshot.actors)
        return replace(self, snapshot=self.snapshot.model_copy(update={"actors": actors}),
                       walked=(*(self.walked or path[:1]), *path[1:]))

    def approach(self, combat: Mapping[str, Any], foe: str, *, reach: int) -> Way | None:
        """The hero's way to the nearest square from which a blow of ``reach`` gets to the foe; ``None`` with none."""
        at = self.standing(combat).get(foe)
        if at is None:
            return None
        found = self.heros_ways(combat)
        near = [cell for cell in found if cell != self.hero and self._reaches(cell, at, reach)]
        best = min(near, key=lambda cell: (found[cell][0], _steps(self.hero, cell), cell[1], cell[0]), default=None)
        return self._way(found, best) if best is not None else None

    def as_far_as(self, way: Way, most: int) -> Way:
        return self._as_far(way, most)

    def clear(self, combat: Mapping[str, Any], most: int, *, to: GridPoint | None = None) -> Way | None:
        """The hero's way out of every foe's reach with ``most`` points: to ``to``, else to the nearest such square."""
        foes = self.standing(combat).values()
        found = self.heros_ways(combat, most=most)
        out = [cell for cell in found if cell != self.hero and not any(self.touches(cell, foe) for foe in foes)]
        if to is not None:
            return self._way(found, to) if to in out else None
        best = min(out, key=lambda cell: (found[cell][0], _steps(self.hero, cell), cell[1], cell[0]), default=None)
        return self._way(found, best) if best is not None else None

    def leaves(self, combat: Mapping[str, Any], path: Iterable[GridPoint]) -> list[tuple[str, ...]]:
        """For each step of a way, the foes whose reach it leaves."""
        foes, path = self.standing(combat), tuple(path)
        return [tuple(foe for foe, at in foes.items() if self.touches(before, at) and not self.touches(after, at))
                for before, after in zip(path, path[1:])]

    # -- what the squares say ------------------------------------------------------------------------------------------
    def _reaches(self, a: GridPoint, b: GridPoint, reach: int) -> bool:
        return self.touches(a, b) if _apart(a, b) <= 1 else _apart(a, b) <= reach and self.sees(a, b)

    def aim(self, combat: Mapping[str, Any], foe: str) -> Aim | None:
        """What stands between the hero and a foe; ``None`` for one with no square."""
        at = self.standing(combat).get(foe)
        if at is None:
            return None
        if not self.sees(self.hero, at):
            return Aim(_apart(self.hero, at), False, 0)
        cover = evaluate_cover(self.definition, foes_on_grid(self.snapshot, combat), attacker_id=self.hero_id, target_id=foe)
        return Aim(_apart(self.hero, at), cover.line_of_sight, int(cover.defense_bonus))

    # -- the squares an area covers (powers.md, 4) ------------------------------------------------------------------------
    def burst(self, middle: GridPoint) -> frozenset[GridPoint]:
        """A square and those around it that can be seen from it."""
        around = ((middle[0] + dx, middle[1] + dy) for dx, dy in _AROUND)
        return frozenset({middle, *(cell for cell in around if self.open(cell) and self.sees(middle, cell))})

    def line(self, toward: GridPoint, squares: int, *, start: GridPoint | None = None) -> frozenset[GridPoint]:
        """So many squares from the hero (or from ``start``), straight or diagonally through ``toward``, as far as the
        first wall; none when it lies in no such line."""
        start = start or self.hero
        dx, dy = toward[0] - start[0], toward[1] - start[1]
        if not (dx or dy) or (dx and dy and abs(dx) != abs(dy)):
            return frozenset()
        step = ((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))
        covered = []
        for far in range(1, squares + 1):
            cell = (start[0] + step[0] * far, start[1] + step[1] * far)
            if not (0 <= cell[0] < self.definition.width and 0 <= cell[1] < self.definition.height) or not self.sees(start, cell):
                break
            covered.append(cell)
        return frozenset(covered)

    def about(self, middle: GridPoint | None = None) -> frozenset[GridPoint]:
        """The squares around the hero, or around another square, that no wall's corner cuts off."""
        middle = middle or self.hero
        cells = ((middle[0] + dx, middle[1] + dy) for dx, dy in _AROUND)
        return frozenset(cell for cell in cells if self.open(cell) and self.sees(middle, cell))

    def foe_area(self, combat: Mapping[str, Any], foe: str, shape: str, squares: int) -> frozenset[GridPoint]:
        """The squares a foe's area aimed at the hero covers, from where both stand now (powers.md, 7)."""
        at = self.standing(combat).get(foe)
        if at is None:
            return frozenset()
        return (self.burst(self.hero) if shape == "burst" else self.about(at) if shape == "around"
                else self.line(self.hero, squares, start=at))

    def foe_reaches(self, combat: Mapping[str, Any], foe: str, shape: str, squares: int) -> bool:
        """Whether a foe's power gets to the hero: they are in its range and its sight, and an area would hold them."""
        at = self.standing(combat).get(foe)
        if at is None:
            return False
        if shape in {"one", "burst"}:
            return self._reaches(at, self.hero, squares)
        return self.hero in self.foe_area(combat, foe, shape, squares)

    def reaches(self, cell: GridPoint, squares: int) -> bool:
        """Whether the hero sees an open square no farther off than that."""
        return self.open(cell) and _apart(self.hero, cell) <= squares and self.sees(self.hero, cell)

    def read(self, combat: dict[str, Any], *, reach: int) -> None:
        """Who is beside the hero, whom their blow of ``reach`` gets to, and who has no way to them, written by the
        one writer (``distance.read_squares``)."""
        foes = self.standing(combat)
        over = self.ways(self.hero) if foes else {}  # over the ground, whoever stands on it: a crowd is not a wall
        distance.read_squares(combat, beside={foe for foe, at in foes.items() if self.touches(self.hero, at)},
                              in_reach={foe for foe, at in foes.items() if self._reaches(self.hero, at, reach)},
                              cut_off={foe for foe, at in foes.items() if at not in over})

    def choices(self, combat: Mapping[str, Any], *, most: int, blow: int, reach: int, shoots: bool,
                seen: Iterable[GridPoint], known: Iterable[GridPoint]) -> dict[str, Any]:
        """What the hero's grid marks (action-points.md, 8), from the fight's own sums: each square their points walk
        to, with its cost, whether they could still strike from there and how many foes would strike as they go; and
        the foes a blow gets to from where they stand. ``seen``: the squares in the hero's sight, where a foe shows;
        ``known``: those they have ever seen, the only ones marked."""
        seen, known = set(seen), set(known)
        foes = {foe: at for foe, at in self.standing(combat).items() if at in seen}

        def struck_from(cell: GridPoint) -> list[str]:
            if shoots:
                return [foe for foe, at in foes.items() if (not reach or _apart(cell, at) <= reach) and self.sees(cell, at)]
            return [foe for foe, at in foes.items() if self._reaches(cell, at, reach)]

        found = self.heros_ways(combat, most=most)
        squares = []
        for cell, (cost, _) in sorted(found.items(), key=lambda row: (row[0][1], row[0][0])):
            if cell == self.hero or cell not in known:
                continue
            left = {foe for foes_left in self.leaves(combat, self._way(found, cell).path) for foe in foes_left
                    if distance.can_react(combat, foe)}
            squares.append({"cell": list(cell), "cost": cost, "strikes": cost + blow <= most and bool(struck_from(cell)),
                            "blows": len(left)})
        return {"squares": squares, "targets": struck_from(self.hero)}

    # -- the foes' side ------------------------------------------------------------------------------------------------
    def walks(self, combat: Mapping[str, Any]) -> dict[str, Walk]:
        """Where each foe that closes in would go this turn (action-points.md, 6), in the order they act: none onto a
        square someone stands on now or an earlier one ends on, so they hold whichever of them happen."""
        foes = self.standing(combat)
        taken = {*self._people(), *foes.values()}
        toward = self.ways(self.hero)
        out: dict[str, Walk] = {}
        for actor in distance.in_turn_order(combat):
            row = _d(_d(combat.get("participants")).get(actor))
            at = foes.get(actor)
            held = afflictions.has(row, "pinned") and not row.get("owed_a_turn")  # owed a turn, the pin ends as it comes
            if at is None or held or distance.ranged_foe(row) or self.touches(at, self.hero) or at not in toward:
                continue
            counted = self._counted(combat, actor, row)
            if counted is None:  # it is to prepare a power, and stays; its walk is worked out if it doesn't
                out[actor] = Walk(at, (at,), 0, False, False)
                continue
            walk = self._walk(row, at, taken - {at}, toward, counted)
            if walk is not None:
                out[actor] = walk
                taken.add(walk.cell)
        return out

    def _counted(self, combat: Mapping[str, Any], foe: str, row: Mapping[str, Any]) -> tuple[int, bool, int] | None:
        """What a foe's walk toward the hero is worked out by (``Walk.counted``): what it is to do with its powers first
        (powers.md, 7)."""
        left, powers = points.foes(row), foe_powers.powers_of(row)
        used = None
        if foe_powers.preparing(row):
            used = int(foe_powers.preparing(row).get("power") or 0)
        elif powers and not row.get("struck_early"):
            if foe_powers.first(combat, self, foe, "player", prepared=True) is not None:
                return None
            used = foe_powers.first(combat, self, foe, "player", prepared=False, left=left)
        if used is not None:
            left = max(0, left - foe_powers.price_of(powers[used]))
        return left, used is not None, self._least(combat, foe, row, used=used is not None)

    @staticmethod
    def _least(combat: Mapping[str, Any], foe: str, row: Mapping[str, Any], *, used: bool) -> int:
        """The fewest points with which it does anything once it is beside the hero: a blow, or a quick power."""
        quick = [] if used or row.get("struck_early") else [foe_powers.cheapest_beside(combat, foe, "player")]
        return min([points.least_blow(row), *(price for price in quick if price)])

    def walk_again(self, combat: Mapping[str, Any], foe: str, walk: Walk, left: int, *, used: bool,
                   promised: Iterable[GridPoint]) -> Walk | None:
        """A foe's walk as its turn has come to be: the one worked out for it, while what that counted on is so; else
        another, on squares nobody stands on or was promised. ``None`` when it has nowhere to go."""
        row, foes = _d(_d(combat.get("participants")).get(foe)), self.standing(combat)
        counted = (left, used, self._least(combat, foe, row, used=used))
        at = foes.get(foe)
        if walk.counted == counted or at is None:
            return walk if walk.counted else None
        taken = {*self._people(), *(cell for actor, cell in foes.items() if actor != foe), *promised}
        return self._walk(row, at, taken - {at}, self.ways(self.hero), counted)

    def _walk(self, row: Mapping[str, Any], at: GridPoint, taken: set[GridPoint],
              toward: Mapping[GridPoint, tuple[int, GridPoint | None]], counted: tuple[int, bool, int]) -> Walk | None:
        most, used, least = counted
        owed, early = bool(row.get("owed_a_turn")), bool(row.get("struck_early"))
        # A way that makes up for a lost turn is free; after a power it goes only as far as what is left pays for.
        far = points.comes_after(points.foes(row)) if owed else most if used else points.run(most)
        found = self.ways(at, taken)

        def order(cell: GridPoint) -> tuple[int, int, int, int]:
            return found[cell][0], _steps(at, cell), cell[1], cell[0]

        best = min((cell for cell in found if self.touches(cell, self.hero)), key=order, default=None)
        if best is not None:
            way = self._way(found, best)
            if owed and way.cost <= far:
                return Walk(best, way.path, 0, True, not early, counted)
            if not owed and not early and way.cost + least <= most:
                return Walk(best, way.path, way.cost, True, True, counted)
            way = self._as_far(way, far)  # a run: the whole turn
        else:  # no free square beside the hero: as near as it can come
            near = [cell for cell in found if found[cell][0] <= far and cell in toward and toward[cell][0] < toward[at][0]]
            if not near:
                return None
            way = self._way(found, min(near, key=lambda cell: (toward[cell][0], *order(cell))))
        cell = way.path[-1]
        return Walk(cell, way.path, most, self.touches(cell, self.hero), False, counted) if cell != at else None

    def enter(self, combat: dict[str, Any]) -> bool:
        """A square for each foe that has none yet (edge-reactions-and-sustain.md, 3.3): one the fight counts as beside
        the hero, beside them; any other where it can't walk up and strike this turn, else out of reach, else within
        it, the nearest first, always with a way to the hero and on no one's square; one that finds none waits. When
        no foe is on the field and those waiting have none, the fight leaves the grid for good. Whether it changed."""
        if combat.get("off_grid"):
            return False
        rows = _d(combat.get("participants"))
        new = [actor for actor in distance.in_turn_order(combat) if _s(_d(rows.get(actor)).get("side")) == "enemy"
               and distance.in_the_fight(_d(rows.get(actor))) and _cell(_d(rows.get(actor))) is None]
        if not new:
            return False
        toward = self.ways(self.hero)
        placed = False
        for actor in new:
            row = rows[actor]
            taken = {*self._people(), *self.standing(combat).values()}
            free = [cell for cell in toward if cell not in taken]
            beside = [cell for cell in free if self.touches(cell, self.hero)]
            away = [cell for cell in free if not self.touches(cell, self.hero)]
            safe = []
            if "player" not in map(_s, _l(row.get("engaged"))):
                strikes = points.foes(row) - points.least_blow(row)  # what it can walk and still strike
                # Its way to the hero is theirs to it, less its own square, which it needn't pay for.
                safe = [cell for cell in away if toward[cell][0] - self.price(cell) > strikes]
                beside, away = [], away or beside
            order = beside or safe or away
            cell = min(order, key=lambda cell: (toward[cell][0], _steps(self.hero, cell), cell[1], cell[0]), default=None)
            if cell is not None:
                row["cell"], placed = [cell[0], cell[1]], True
        if not self.standing(combat):
            distance.leave_the_grid(combat)
            return True
        return placed


def field_of(definition: GridMapDefinition, snapshot: CampaignMapInstanceSnapshot, simulation: Mapping[str, Any],
             combat: Mapping[str, Any], runtime: Mapping[str, Any] | None = None) -> TacticalField | None:
    """A campaign's map as the fight on it may ask about it: the hero and the place's people standing where the map
    shows them, the fight's foes left to the fight; ``None`` for a map the hero isn't on."""
    hero = hero_on_map(snapshot.campaign_id)
    if hero not in {actor.actor_id for actor in snapshot.actors}:
        return None
    shown = people_on_grid(definition, foes_on_grid(snapshot, combat), {**simulation, "combat_state": dict(combat)}, runtime)
    foes = {actor for actor, row in _d(combat.get("participants")).items() if _s(_d(row).get("side")) == "enemy"}
    return TacticalField(definition, shown.model_copy(update={
        "actors": tuple(actor for actor in shown.actors if actor.actor_id == hero or actor.actor_id not in foes)}), hero)


__all__ = ["Aim", "TacticalField", "Walk", "Way", "field_of"]
