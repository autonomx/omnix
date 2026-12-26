"""What somebody's habit makes of their turn on the map (docs/rpg/design/fight-tactics.md, 6): one that holds strikes
from its place, goes back to it, or gives it up; one that keeps away steps back from the one beside it, or behind cover;
one that surrounds goes round. Whoever has nothing of their own to do walks as everybody does (``others._closes``)."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat import afflictions, distance, foe_powers, habits, shooting, walking
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.fight_core import participant
from app.apps.rpg.rules.combat.tactics import foe_target, leader, prey

IDLE_TURNS = 2  # turns running with nobody to strike, after which one goes for its target whatever its habit


def place(row: Mapping[str, Any]) -> tuple[int, int] | None:
    """The place somebody holds; ``None`` for one who holds none, or has given it up."""
    post = _l(row.get("post"))
    return (int(post[0]), int(post[1])) if len(post) == 2 and habits.moves_of(row) == "hold" else None


def _from_its_place(combat: dict[str, Any], ground: Any, actor_id: str, most: int | None = None) -> dict[str, Any]:
    row = participant(combat, actor_id)
    post = place(row)
    if post is None or ground is None:
        return {}
    ways: dict[str, Any] = ground.from_its_place(combat, actor_id, post, points.foes(row) - points.least_blow(row) if most is None else most)
    return ways


def _steps_back(combat: dict[str, Any], actor_id: str) -> bool:
    """Whether one that keeps away would leave the one beside it: exactly one, and not on two turns running."""
    row = participant(combat, actor_id)
    return (habits.moves_of(row) == "keep_away" and not row.get("stepped_away") and not afflictions.has(row, "pinned")
            and len(distance.engaged_with(combat, actor_id)) == 1)


def among(combat: dict[str, Any], ground: Any, actor_id: str) -> list[str] | None:
    """Whom somebody's habit has them choose their target from; ``None`` where it has no say."""
    if ground is None:
        return None
    if _steps_back(combat, actor_id):
        return shooting.seen(combat, ground, actor_id) or None
    reached = _from_its_place(combat, ground, actor_id)
    return [one for one in prey(combat, actor_id) if one in reached] or None


def waits(combat: dict[str, Any], ground: Any, actor_id: str) -> bool:
    """Whether somebody keeps their place with nobody to strike from it: whom they would go for is nobody's news."""
    row = participant(combat, actor_id)
    return place(row) is not None and not _from_its_place(combat, ground, actor_id) and not (
        distance.shoots_now(combat, actor_id) and shooting.seen(combat, ground, actor_id))


def straight(combat: dict[str, Any], actor_id: str) -> bool:
    """One that keeps away and has seen nobody for two turns goes for its target as one that presses does."""
    return int(participant(combat, actor_id).get("idle") or 0) >= IDLE_TURNS


# -- the turn's beginning and its end ----------------------------------------------------------------------------------
def begins(combat: dict[str, Any], ground: Any, actor_id: str, blows: list[dict[str, Any]]) -> None:
    """One that holds gives up its place for good when it or its leader was hurt, since its last turn, by somebody it
    can't get at from there, or when it has waited two turns for nobody."""
    row = participant(combat, actor_id)
    if place(row) is None or ground is None or not distance.in_the_fight(row) or distance.waiting(combat, actor_id):
        return
    ours = {actor_id, leader(combat, "enemy") if distance.is_foe(combat, actor_id) else "player"}
    standing, reached = prey(combat, actor_id), _from_its_place(combat, ground, actor_id)
    sees = shooting.seen(combat, ground, actor_id) if distance.shoots_now(combat, actor_id) else []
    hurt_by = {_s(entry.get("actor_id")) for entry in map(_d, _l(combat.get("combat_log"))[int(row.get("watched") or 0):])
               if int(entry.get("damage_applied") or 0) > 0 and _s(entry.get("target_id")) in ours}
    if not straight(combat, actor_id) and not any(one not in reached and one not in sees for one in standing if one in hurt_by):
        return
    row["moves"] = "press"
    for name in ("post", "idle", "watched"):
        row.pop(name, None)
    entry = {"kind": "leaves_place", "round": int(combat.get("round") or 1), "actor_id": actor_id}
    combat.setdefault("combat_log", []).append(entry)
    blows.append(entry)


def over(combat: dict[str, Any], actor_id: str, done: Iterable[Mapping[str, Any]], *, missed: bool, shooter: bool) -> None:
    """What the turn leaves for the next one: whether they stepped away on it, how many turns they have had nobody to
    strike, and from where on one that holds watches who hurts it and its leader. ``shooter``: a companion who shoots."""
    row = participant(combat, actor_id)
    if row.get("stepped_away"):  # two on the turn itself, one on the next
        row["stepped_away"] = int(row["stepped_away"]) - 1
        if not row["stepped_away"]:
            row.pop("stepped_away")
    if place(row) is None and habits.moves_of(row) != "keep_away" and not shooter:
        return
    if place(row) is not None:
        row["watched"] = len(_l(combat.get("combat_log")))
    if missed or not distance.in_the_fight(row):
        return
    acted = foe_powers.preparing(row) or any(_s(entry.get("actor_id")) == actor_id and (
        "hit" in entry or _s(entry.get("kind")) in {"power", "ability", "heal", "foe_call"}) for entry in done)
    if acted:
        row.pop("idle", None)
    else:
        row["idle"] = int(row.get("idle") or 0) + 1


# -- the walk ----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Walked:
    """What is left of the turn after a habit's own walk, or its standing still: the points, the one they go for, and how
    the fight ended."""

    left: int
    target: str
    ended: str = ""


@dataclass(frozen=True)
class Walker:
    simulation: Mapping[str, Any]
    combat: dict[str, Any]
    conditions: dict[str, list[dict[str, Any]]]
    ground: Any
    actor_id: str
    target: str
    left: int
    used: bool  # a power of theirs came first: they go only as far as what is left pays for
    early: bool  # their blows of this turn are spent
    shoots: bool
    least: Callable[[bool], int]  # what the cheapest shot costs them, or the cheapest blow
    blows: list[dict[str, Any]]
    settle: Callable[[], str]

    @property
    def row(self) -> dict[str, Any]:
        return participant(self.combat, self.actor_id)

    def goes(self, way: Any, told: Callable[[tuple[Any, ...]], dict[str, Any]], *, over: bool = False) -> Walked:
        path = walking.goes(self.simulation, self.combat, self.conditions, self.ground, self.actor_id, way.path, self.blows,
                            stoops=way.stoops)
        ended = self.settle()
        if ended or not distance.in_the_fight(self.row):
            return Walked(0, self.target, ended)
        self.blows.append(told(path))
        return Walked(0 if over else max(0, self.left - way.cost), self.target)

    def steps(self, way: Any, how: str, *, over: bool = False) -> Walked:
        toward = "" if how == "to_place" else self.target
        return self.goes(way, lambda path: distance.walked(self.combat, path, actor=self.actor_id, toward=toward, how=how),
                         over=over)

    def comes_beside(self, way: Any) -> Walked:
        return self.goes(way, lambda path: distance.engage(self.combat, self.actor_id, self.target, path=path))


def walks(walker: Walker) -> Walked | None:
    """The walk somebody's habit asks for before they strike; ``None`` when it has none of its own."""
    if walker.ground is None:
        return None
    moves = habits.moves_of(walker.row)
    if place(walker.row) is not None:
        return _keeps_its_place(walker)
    if moves == "keep_away":
        return _keeps_away(walker)
    if moves == "surround" and not walker.shoots:
        return _goes_round(walker)
    return None


def _keeps_its_place(walker: Walker) -> Walked:
    combat, me, target = walker.combat, walker.actor_id, walker.target
    if walker.shoots and shooting.sees(combat, walker.ground, me, target) or distance.gets_to(combat, me, target):
        return Walked(walker.left, target)
    way = None if walker.early else _from_its_place(combat, walker.ground, me, walker.left - walker.least(False)).get(target)
    if way is not None:
        return walker.comes_beside(way)
    post = place(walker.row)
    back = walker.ground.to_square(combat, me, post, walker.left if walker.used else points.run(walker.left))
    if back is None or len(back.path) < 2:
        return Walked(walker.left, target)
    went = walker.steps(back, "to_place", over=True)
    habits.saw(combat, walker.ground, me, "hold")
    return went


def _keeps_away(walker: Walker) -> Walked | None:
    combat, ground, me, target = walker.combat, walker.ground, walker.actor_id, walker.target
    pays = 0 if walker.early else walker.left - walker.least(True)
    if pays > 0 and _steps_back(combat, me):
        way = ground.steps_away(combat, me, target, pays)
        if way is not None:
            walker.row["stepped_away"] = 2
            went = walker.steps(way, "away")
            habits.saw(combat, ground, me, "keep_away")
            return went
    if distance.engaged_with(combat, me):
        reached = distance.in_hand(combat, me)
        if distance.strikes_too(walker.row) and target not in reached:
            target = foe_target(combat, me, ground=ground, among=reached)
        return Walked(walker.left, target)
    if not shooting.sees(combat, ground, me, target):
        return None
    way = ground.to_cover(combat, me, target, pays) if pays > 0 else None
    if way is None:
        return Walked(walker.left, target)
    went = walker.steps(way, "to_cover")
    habits.saw(combat, ground, me, "keep_away")
    return went


def _goes_round(walker: Walker) -> Walked | None:
    """One with a hand on its target already goes to its far side only if that costs it no blow, struck or drawn."""
    combat, me, target, row = walker.combat, walker.actor_id, walker.target, walker.row
    if walker.early or not distance.gets_to(combat, me, target):
        return None
    way = walker.ground.to_far_side(combat, me, target, walker.left - walker.least(False))
    if way is None or len(points.attacks_used(row, walker.left - way.cost, shoots=False)) < len(
            points.attacks_used(row, walker.left, shoots=False)):
        return None
    went = walker.comes_beside(way)
    told(walker.combat, walker.ground, me, target, walker.blows)
    return went


def told(combat: dict[str, Any], ground: Any, actor_id: str, target_id: str, blows: list[dict[str, Any]]) -> None:
    """Somebody has walked up to their target: what of it the hero sees of their habit, and, for one that came across
    from another of its side, that it did."""
    if not blows or _s(blows[-1].get("kind")) != "engage" or _s(blows[-1].get("actor_id")) != actor_id:
        return
    row = participant(combat, actor_id)
    if habits.moves_of(row) == "surround" and distance.opposite(combat, actor_id, target_id):
        blows[-1]["opposite"] = True
        habits.saw(combat, ground, actor_id, "surround")
    elif habits.moves_of(row) == "press":
        habits.saw(combat, ground, actor_id, "press")


__all__ = ["IDLE_TURNS", "Walked", "Walker", "among", "begins", "over", "place", "straight", "told", "waits", "walks"]
