"""What lies on the ground, in the turns of everyone but the hero (docs/rpg/design/fight-tactics.md, 12): one harmed by
what burns under them steps out of it, and a foe a barrier leaves no way to anybody strikes the barrier. A companion's
turn asks for the first (``members.py``), a foe's and a guard's for both (``others.py``)."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import given_int as _given_int
from app.apps.rpg.rules.combat import afflictions, distance, foe_powers, habit_turns, leftovers, walking
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.fight_core import participant


def way_out(combat: dict[str, Any], ground: Any, actor_id: str, left: int, *, target: str = "", shoots: bool = False) -> Any:
    """The way out of what harmed them as this turn began, to where they could still strike ``target`` before anywhere
    else; ``None`` for one who isn't in it, is held where they are, holds a square or was told to stay by somebody, or
    would leave a foe's reach."""
    row = participant(combat, actor_id)
    if ground is None or not row.get("burned") or afflictions.has(row, "pinned"):
        return None
    if habit_turns.place(row) is not None or foe_powers.told_to_stay(row):
        return None
    return ground.out_of_the_fire(combat, actor_id, left, target=target, shoots=shoots)


def steps_out(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]], ground: Any,
              actor_id: str, target_id: str, left: int, shoots: bool, blows: list[dict[str, Any]]) -> int:
    """A foe or a guard gets out of the fire, for the points of the way; the points left. It leaves nobody's reach, so
    nobody strikes at it, and it is harmed no second time."""
    way = way_out(combat, ground, actor_id, left, target=target_id, shoots=shoots)
    if way is None or len(way.path) < 2:
        return left
    path = walking.goes(simulation, combat, conditions, ground, actor_id, way.path, blows)
    blows.append(distance.walked(combat, path, actor=actor_id, how="out_of_it"))
    return max(0, left - way.cost)


def breaks_through(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
                   ground: Any, foe_id: str, left: int, early: bool, blows: list[dict[str, Any]], settled: Callable[[], str]
                   ) -> tuple[int, str] | None:
    """A foe with no way to anybody but through a barrier goes to the nearest one, as far as its points take it, and
    strikes it with each blow they still pay for; every one lands, and no armour stands against it. The points left, and
    how the fight ended; ``None`` when nothing on the ground shuts it out, or it keeps its place. One whose blows were
    made ``early`` only walks."""
    row = participant(combat, foe_id)
    if ground is None or not leftovers.barriers(combat) or not ground.shut_out(combat, foe_id):
        return None
    if afflictions.has(row, "pinned") or habit_turns.place(row) is not None:
        return None
    found = ground.barrier_way(combat, foe_id)
    if found is None:
        return None
    way, ground_id = found
    path, cost = way.path, way.cost
    if cost > left:
        path, cost = ground.part(combat, foe_id, way, points.run(left))
    if len(path) > 1:
        path = walking.goes(simulation, combat, conditions, ground, foe_id, path, blows)
        ended = settled()
        if ended or not distance.in_the_fight(row):
            return 0, ended
        blows.append(distance.walked(combat, path, actor=foe_id, how="to_barrier"))
        if tuple(path) != tuple(way.path):
            return 0, ""
        left = max(0, left - cost)
    if early:
        return left, ""
    named = bool(points.attacks_of(row))
    for number, attack in enumerate(points.attacks_used(row, left, shoots=not distance.strikes_too(row)), 1):
        least, most = (_given_int(attack.get(key), int(row.get(key) or 0))
                       for key in ("damage_min", "damage_max"))
        blows.append(struck := leftovers.strike(combat, foe_id, ground_id, least=least, most=max(least, most), number=number))
        left = left - points.attack_price(attack) if named else 0
        if struck["gone"]:
            ground.read(combat)
            break
    return left, ""


__all__ = ["breaks_through", "steps_out", "way_out"]
