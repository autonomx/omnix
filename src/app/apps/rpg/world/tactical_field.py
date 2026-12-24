"""The ground a fight is fought on (docs/rpg/design/action-points.md 4 and 6, edge-reactions-and-sustain.md 3.3,
fight-tactics.md 3): the hero's map as the fight may ask about it.

The fight's rules can't see squares. They are given a ``TacticalField``, and it answers with what the squares say: who
stands beside whom and whom a hand gets to (``tactical_ground.py``), where somebody walks as their turn comes
(``tactical_walks.py``), where one who joins starts (``tactical_entry.py``), and here the hero's own ways, what stands
between them and a foe, and the squares an area covers. It reads the map and the fight and writes neither, but for a
square given; the fight writes what it decides on its own section, and the turn commits the hero's way as the map's event.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.rules.combat import afflictions, distance, ground_harm
from app.apps.rpg.world.map_grid_contracts import GridMapDefinition, GridPoint
from app.apps.rpg.world.map_instance_runtime import CampaignMapInstanceSnapshot
from app.apps.rpg.world.tactical_ground import AROUND, Aim, Way, Ways, apart, steps
from app.apps.rpg.world.tactical_leavings import TacticalLeavings
from app.apps.rpg.world.tactical_spatial import COVER, CoverLevel, fighters_on_grid, hero_on_map, people_on_grid
from app.apps.rpg.world.tactical_walks import Walk


@dataclass(frozen=True)
class TacticalField(TacticalLeavings):
    # -- the hero's ways -----------------------------------------------------------------------------------------------
    def heros_ways(self, combat: Mapping[str, Any], *, most: int | None = None) -> Ways:
        if afflictions.has(_d(_d(combat.get("participants")).get("player")), "pinned"):
            return Ways(self.hero, {self.hero: (0, None)})
        return self.ways_of(combat, "player", most=most)

    def way_to(self, combat: Mapping[str, Any], to: GridPoint) -> Way | None:
        """The hero's cheapest way to a square, or ``None`` when there is none."""
        found = self.heros_ways(combat)
        return found.way(to) if to in found and to != self.hero else None

    def moved(self, path: Iterable[GridPoint]) -> "TacticalField":
        """The ground with the hero at the end of ``path``."""
        path = tuple(path)
        if len(path) < 2:
            return self
        actors = tuple(actor.model_copy(update={"cell": path[-1]}) if actor.actor_id == self.hero_id else actor
                       for actor in self.snapshot.actors)
        return replace(self, snapshot=self.snapshot.model_copy(update={"actors": actors}),
                       walked=(*(self.walked or path[:1]), *path[1:]))

    def carried(self) -> "TacticalField":
        """The ground with the hero where a push has left them, the squares they were pushed over part of their way."""
        pushed = self.kept.pop("pushed", None)
        return self.moved(pushed) if pushed else self

    def _nearest_of(self, found: Ways, cells: Iterable[GridPoint]) -> Way | None:
        best = min(cells, key=lambda cell: (found.cost(cell), steps(self.hero, cell), cell[1], cell[0]), default=None)
        return found.way(best) if best is not None else None

    def approach(self, combat: Mapping[str, Any], foe: str, *, reach: int) -> Way | None:
        """The hero's way to the nearest square from which a blow of ``reach`` gets to the foe; ``None`` with none."""
        body = self.body(combat, foe)
        found = self.heros_ways(combat)
        return self._nearest_of(found, (cell for cell in found if cell != self.hero and self.hand_reaches((cell,), body, reach)))

    def as_far_as(self, combat: Mapping[str, Any], way: Way, most: int) -> Way:
        """As much of the hero's way as ``most`` pays for, ending on no square a friend stands on."""
        return self.heros_ways(combat).as_far(way, most)

    def clear(self, combat: Mapping[str, Any], most: int, *, to: GridPoint | None = None) -> Way | None:
        """The hero's way out of every foe's reach with ``most`` points: to ``to``, else to the nearest such square."""
        foes = {foe: self.body(combat, foe) for foe in self.foes(combat)}
        found = self.heros_ways(combat, most=most)
        out = [cell for cell in found if cell != self.hero
               and not any(self.hand_reaches(body, (cell,), self.reach_of(combat, foe)) for foe, body in foes.items())]
        if to is not None:
            return found.way(to) if to in out else None
        return self._nearest_of(found, out)

    # -- what stands between them --------------------------------------------------------------------------------------
    def aim(self, combat: Mapping[str, Any], foe: str) -> Aim | None:
        """What stands between the hero and a foe; ``None`` for one with no square."""
        at = self.foes(combat).get(foe)
        if at is None:
            return None
        far, cover = min(apart(self.hero, cell) for cell in self.body(combat, foe)), self.shot(combat, "player", foe)
        return Aim(far, cover is not None, cover or 0)

    # -- the squares an area covers (powers.md, 4) ------------------------------------------------------------------------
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
            if not self.inside(cell) or not self.sees(start, cell):
                break
            covered.append(cell)
        return frozenset(covered)

    def about(self, middle: GridPoint | None = None) -> frozenset[GridPoint]:
        """The squares around the hero, or around another square, that no wall's corner cuts off."""
        middle = middle or self.hero
        cells = ((middle[0] + dx, middle[1] + dy) for dx, dy in AROUND)
        return frozenset(cell for cell in cells if self.open(cell) and self.sees(middle, cell))

    def area_of(self, combat: Mapping[str, Any], user: str, shape: str, squares: int, *, target: str = "",
                to: GridPoint | None = None) -> tuple[frozenset[GridPoint], GridPoint | None]:
        """The squares an area aimed at somebody, or a burst at the square ``to``, covers from where both stand now, and
        a burst's middle (fight-tactics.md, 11). A body of many squares is aimed at where it is nearest its user, then
        highest, then leftmost; a line runs from and to those of their squares that lie in one, through the target where
        it can. Nobody's own squares are in the area about them."""
        bodies = self.bodies(combat)
        mine, theirs = bodies.get(user, ()), bodies.get(target, ())
        if not mine:
            return frozenset(), None
        if shape == "around":
            return frozenset(cell for at in mine for cell in self.about(at)) - set(mine), None
        aimed = [to] if to else sorted(theirs, key=lambda cell: (min(apart(at, cell) for at in mine), cell[1], cell[0]))
        if shape == "burst":
            return (self.burst(aimed[0]), aimed[0]) if aimed else (frozenset(), None)
        lines = [(at, cell, covered) for at in mine for cell in aimed
                 if (covered := self.line(cell, squares, start=at) - set(mine))]
        best = min(lines, key=lambda one: (one[1] not in one[2], apart(one[0], one[1]), one[1][1], one[1][0],
                                           one[0][1], one[0][0]), default=None)
        return best[2] if best else frozenset(), None

    def foe_reaches(self, combat: Mapping[str, Any], foe: str, shape: str, squares: int, *, target: str = "player") -> bool:
        """Whether a foe's power gets to somebody: they are in its range and its sight, and an area would hold them."""
        bodies = self.bodies(combat)
        mine, theirs = bodies.get(foe, ()), bodies.get(target, ())
        if not mine or not theirs:
            return False
        if shape in {"one", "burst"}:
            return self.hand_reaches(mine, theirs, squares)
        return not self.area_of(combat, foe, shape, squares, target=target)[0].isdisjoint(theirs)

    def reaches(self, cell: GridPoint, squares: int) -> bool:
        """Whether the hero sees an open square no farther off than that."""
        return self.open(cell) and apart(self.hero, cell) <= squares and self.sees(self.hero, cell)

    # -- what the grid marks -------------------------------------------------------------------------------------------
    def cover_at(self, combat: Mapping[str, Any], cell: GridPoint, foes: Iterable[str]) -> CoverLevel:
        """What cover the hero would have on a square from those foes that shoot, the worst of them (section 10): full
        where none of them would see the hero, none where nobody shoots."""
        rows = _d(combat.get("participants"))
        shooters = [self.body(combat, foe) for foe in foes if distance.ranged_foe(_d(rows.get(foe)))]
        if not shooters:
            return "none"
        worst = min((self.cover_of(body, (cell,)) for body in shooters if any(self.sees(one, cell) for one in body)),
                    default=COVER["full"])
        return next(level for level, bonus in COVER.items() if bonus == worst)

    def choices(self, combat: Mapping[str, Any], *, most: int, blow: int, reach: int, shoots: bool,
                seen: Iterable[GridPoint], known: Iterable[GridPoint], simulation: Mapping[str, Any] | None = None,
                free: int = 0) -> dict[str, Any]:
        """What the hero's grid marks (action-points.md, 8), from the fight's own sums: each square their points walk
        to, with its cost, whether they could still strike from there, how many foes would strike as they go, what cover
        it gives, who of their own side they would no longer have beside them, and the most that what lies on the way
        would take from them; the foes a blow gets to from where they stand; and the party, to be told where to stand (fight-tactics.md, 15). ``seen``: the squares in the hero's sight, where a
        foe shows; ``known``: those they have ever seen, the only ones marked; ``free``: how many points of the walk a perk
        makes free now."""
        seen, known = set(seen), set(known)
        foes = {foe: body for foe in self.foes(combat) if not seen.isdisjoint(body := self.body(combat, foe))}

        def struck_from(cell: GridPoint) -> list[str]:
            if shoots:
                return [foe for foe, body in foes.items()
                        if any((not reach or apart(cell, at) <= reach) and self.sees(cell, at) for at in body)]
            return [foe for foe, body in foes.items() if any(self.gets_to(cell, at, reach) for at in body)]

        beside = {one: self.body(combat, one) for one in distance.beside_own(combat, "player")}
        found = self.heros_ways(combat, most=most + free)
        squares = []
        for cell in sorted(found, key=lambda one: (one[1], one[0])):
            if cell == self.hero or cell not in known:
                continue
            cost = max(0, found.cost(cell) - free)
            path = found.way(cell).path
            left = {foe for foes_left in self.leaves(combat, path) for foe in foes_left
                    if distance.can_react(combat, foe)}
            squares.append({"cell": list(cell), "cost": cost, "strikes": cost + blow <= most and bool(struck_from(cell)),
                            "blows": len(left), "cover": self.cover_at(combat, cell, foes),
                            "leaves_guard": [one for one, body in beside.items() if not self.beside((cell,), body)],
                            "harm": ground_harm.on_the_way(simulation or {}, combat, "player", path[1:])})
        return {"squares": squares, "targets": struck_from(self.hero), "party": self.party(combat, seen)}


def field_of(definition: GridMapDefinition, snapshot: CampaignMapInstanceSnapshot, simulation: Mapping[str, Any],
             combat: Mapping[str, Any], runtime: Mapping[str, Any] | None = None, *,
             known: Iterable[GridPoint] | None = None) -> TacticalField | None:
    """A campaign's map as the fight on it may ask about it: the hero and the place's people standing where the map
    shows them, everybody in the fight left to the fight; ``None`` for a map the hero isn't on. ``known``: the squares
    the hero has ever seen."""
    hero = hero_on_map(snapshot.campaign_id)
    if hero not in {actor.actor_id for actor in snapshot.actors}:
        return None
    shown = people_on_grid(definition, fighters_on_grid(snapshot, combat), {**simulation, "combat_state": dict(combat)}, runtime)
    fighting = set(_d(combat.get("participants"))) - {hero}
    field = TacticalField(definition, shown.model_copy(update={
        "actors": tuple(actor for actor in shown.actors if actor.actor_id not in fighting)}), hero,
        known=frozenset(known) if known is not None else None)
    field.lies(combat)
    return field


__all__ = ["Aim", "TacticalField", "Walk", "Way", "Ways", "field_of"]
