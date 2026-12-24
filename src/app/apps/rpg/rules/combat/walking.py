"""Walking away in a fight, and what it costs (docs/rpg/design/fight-tactics.md, 5): the blows of the one whose reach
somebody leaves, a walk over the map carried out, and one who flees struck at as they go."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.rules.combat import distance, nerve, points
from app.apps.rpg.rules.combat.blows import strike
from app.apps.rpg.rules.combat.runtime_core import participant

Cell = tuple[int, int]
Conditions = dict[str, list[dict[str, Any]]]


def strikes_early(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: Conditions, actor_id: str,
                  struck_id: str = "player") -> list[dict[str, Any]]:
    """A foe that one of the hero's side walks away from makes the blows of its next turn at once (action-points.md, 6):
    each its whole points would pay for, at full strength: those by hand, and of one with none its shots, without the
    disadvantage of shooting someone so close. It makes none when that turn comes. They stop if the one it strikes
    falls."""
    if not distance.can_react(combat, actor_id) or distance.waiting(combat, actor_id):
        return []
    actor = participant(combat, actor_id)
    actor["reacted"] = actor["struck_early"] = True
    named, once = points.attacks_of(actor), int(actor.get("once_a_turn") or 0)
    made: list[dict[str, Any]] = []
    shoots = not distance.strikes_too(actor)
    for number, attack in enumerate(points.attacks_used(actor, points.foes(actor), shoots=shoots), 1):
        struck = strike(simulation, combat, conditions, actor_id, struck_id, kind="early_blow", attack=attack,
                        number=number, ranged=shoots, once=once if named else 0)
        once = 0 if struck["hit"] else once
        made.append({**struck, "early": True})
        if int(participant(combat, struck_id).get("hp") or 0) <= 0:
            break
    return made


def reacts(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: Conditions, striker: str,
           foe_id: str) -> dict[str, Any] | None:
    """The free blow of one of the hero's side at a foe that leaves their reach (edge-reactions-and-sustain.md, 3.1),
    once between their turns; ``None`` when they have none to give. Whether they reach it is for whoever asks."""
    if not distance.can_react(combat, striker) or distance.waiting(combat, striker):
        return None
    if striker == "player" and not distance.strikes_by_hand(simulation):
        return None
    participant(combat, striker)["reacted"] = True
    return strike(simulation, combat, conditions, striker, foe_id, kind="reaction")


def as_it_flees(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: Conditions, foe_id: str) -> list[dict[str, Any]]:
    """The free blows at a foe that turns to flee, in the fight's order until it falls: of each of the party and the
    guards whose hand gets to it on the map, and of the hero alone in a text fight."""
    made: list[dict[str, Any]] = []
    ours = set(distance.for_the_hero(combat)) if distance.on_the_grid(combat) else {"player"}
    for striker in distance.in_turn_order(combat):
        if striker not in ours or not distance.gets_to(combat, striker, foe_id):
            continue
        struck = reacts(simulation, combat, conditions, striker, foe_id)
        if struck:
            made.append(struck)
            if not distance.in_the_fight(participant(combat, foe_id)):
                break
    return made


def goes(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: Conditions, ground: Any, actor_id: str,
         path: Iterable[Cell], blows: list[dict[str, Any]]) -> tuple[Cell, ...]:
    """Somebody other than the hero walks over the map. Whoever's reach a step leaves strikes before it is taken: a foe
    makes its next turn's blows, and one of the hero's side gives a free one. A walker brought down lies where they
    were. How far they came."""
    path, row = tuple(path), participant(combat, actor_id)
    foe = distance.is_foe(combat, actor_id)
    for step, left in enumerate(ground.leaves(combat, path, walker=actor_id), 1):
        for other in left:
            row["cell"] = list(path[step - 1])
            if foe:
                free = reacts(simulation, combat, conditions, other, actor_id)
                made = [free] if free else []
            else:
                made = strikes_early(simulation, combat, conditions, other, actor_id)
            if not made:
                continue
            blows.extend(made)
            blows.extend(nerve.tested(combat))
            if not distance.in_the_fight(row):
                ground.read(combat)
                return path[:step]
    row["cell"] = list(path[-1])
    ground.read(combat)
    return path


__all__ = ["as_it_flees", "goes", "reacts", "strikes_early"]
