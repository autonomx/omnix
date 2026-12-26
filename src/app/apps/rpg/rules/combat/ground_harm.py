"""Harm that comes of no blow in a fight: what a hazard on the ground does to whoever stands in it (docs/rpg/design/
fight-tactics.md, 12), what comes of a loss as one's own turn begins (powers.md, 5), and one pushed back by what hit
them. A loss here is as much of one as a blow's: a fall, a boss's phase and a power scattered come of it; the others'
nerve and the fight's end are looked at by whoever asks, as after a blow.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.rules import held_abilities
from app.apps.rpg.rules.combat import distance, foe_powers, leftovers
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.blows import phase_entered
from app.apps.rpg.rules.fight_core import combat_seed, hurt, participant
from app.apps.rpg.rules.powers import harm as harms


def as_set(simulation: Mapping[str, Any], row: Mapping[str, Any], amount: int) -> int:
    """What a loss that no blow makes comes to: for the party, as the campaign has its damage taken (settings.md)."""
    if _s(row.get("side")) != "party":
        return amount
    from app.apps.rpg.rules.settings import percent_of

    return percent_of(simulation, "damage_taken", amount)


def comes_of(simulation: Mapping[str, Any], combat: dict[str, Any], actor_id: str, lost: int) -> None:
    """What comes of health somebody has just lost to no blow: they are down at none left; else a power they prepare may
    scatter, whichever side they are on (section 11), and a boss may enter a phase."""
    row = participant(combat, actor_id)
    if int(row.get("hp") or 0) <= 0:
        row["status"] = "defeated"
        if actor_id == "player":
            held_abilities.lose_hold(combat, "downed")
        return
    foe_powers.hurt(combat, actor_id, lost)
    if _s(row.get("side")) == "enemy":
        phase_entered(simulation, combat, actor_id)


def burn(simulation: Mapping[str, Any], combat: dict[str, Any], ground: Any, actor_id: str,
         entries: list[dict[str, Any]], *, at: Iterable[tuple[int, int]] = ()) -> bool:
    """The hazard somebody stands in harms them, once from the start of one of their turns to the start of the next; of
    several the worst that can touch them. ``at``: their squares, where the ground doesn't know them yet (the hero on
    their way). Whether it harmed them."""
    row = participant(combat, actor_id)
    lying = leftovers.hazards(combat)
    if not lying or row.get("burned") or not distance.in_the_fight(row):
        return False
    under = set(at) or set(ground.body(combat, actor_id))
    there = [one for one in lying if not under.isdisjoint(leftovers.cells(one))
             and harms.stance(row, _s(one.get("harm"))) != "untouched"]
    if not there:
        return False
    hazard = max(there, key=lambda one: int(one.get("most") or 0))  # of two alike, the one that lay there first
    row["burned"] = True
    rolled = deterministic_roll(combat_seed(combat, "ground", _s(hazard.get("id")), actor_id),
                                int(hazard.get("least") or 1), int(hazard.get("most") or 1))
    dealt = points.for_a_foe(rolled) if _s(row.get("side")) == "enemy" else rolled
    resisted = harms.stance(row, _s(hazard.get("harm"))) == "resisting"
    dealt = as_set(simulation, row, max(1, dealt // 2) if resisted else dealt)
    before = int(row.get("hp") or 0)
    row["hp"] = max(0, before - dealt)
    hurt(combat, row, before - row["hp"])
    entry = {"kind": "ground_harm", "round": int(combat.get("round") or 1), "actor_id": actor_id, "name": _s(hazard.get("name")),
             "harm": _s(hazard.get("harm")), "damage_applied": before - row["hp"], "target_hp_after": row["hp"],
             "defeated": row["hp"] <= 0, **({"harm_resisted": True} if resisted else {})}
    combat.setdefault("combat_log", []).append(entry)
    entries.append(entry)
    comes_of(simulation, combat, actor_id, before - row["hp"])
    return True


def on_the_way(simulation: Mapping[str, Any], combat: Mapping[str, Any], actor_id: str, path: Iterable[tuple[int, int]]) -> int:
    """The most that what lies on the ground would take from one of the party who walked that way: the first of it their
    way meets, and nothing when it has harmed them this turn already."""
    lying, row = leftovers.hazards(combat), participant(dict(combat), actor_id)
    if not lying or row.get("burned"):
        return 0
    for cell in path:
        there = [one for one in lying if cell in leftovers.cells(one) and harms.stance(row, _s(one.get("harm"))) != "untouched"]
        if there:
            hazard = max(there, key=lambda one: int(one.get("most") or 0))
            most = int(hazard.get("most") or 1)
            return as_set(simulation, row, max(1, most // 2) if harms.stance(row, _s(hazard.get("harm"))) == "resisting" else most)
    return 0


def pushed(simulation: Mapping[str, Any], combat: dict[str, Any], ground: Any, striker_id: str,
           struck: Iterable[Mapping[str, Any]], squares: int, entries: list[dict[str, Any]], *,
           middle: tuple[int, int] | None = None) -> None:
    """Whoever a blow hit goes straight away from the striker, or from the ``middle`` of a burst, as far as the squares
    are free; those farthest off go first, out of the others' way. It draws no free blows, and what burns where they
    pass harms them. A blow made early or as a free one pushes nobody, nor does one on a map without squares."""
    if not squares or ground is None or not distance.on_the_grid(combat):
        return
    striker = participant(combat, striker_id)
    mine = ground.body(combat, striker_id)
    source = (middle,) if middle is not None else mine
    hit = [_s(blow.get("target_id")) for blow in struck if blow.get("hit")]
    there = [one for one in dict.fromkeys(hit) if ground.body(combat, one) and distance.in_the_fight(participant(combat, one))]
    for target_id in sorted(there, key=lambda one: -ground.gap(ground.body(combat, one), source)):
        row = participant(combat, target_id)
        if distance.size_of(row) > distance.size_of(striker):
            continue
        body = ground.body(combat, target_id)
        away = source if set(source).isdisjoint(body) else mine  # who stands in the very middle goes from the striker
        path = ground.pushed_path(combat, target_id, away, squares)
        if len(path) < 2:
            continue
        went = 0
        burns: list[dict[str, Any]] = []
        for cell in path[1:]:
            ground.puts(combat, target_id, cell)
            went += 1
            if burn(simulation, combat, ground, target_id, burns) and not distance.in_the_fight(row):
                break
        entry = {"kind": "pushed", "round": int(combat.get("round") or 1), "actor_id": striker_id, "target_id": target_id,
                 "squares": went}
        combat.setdefault("combat_log", []).append(entry)
        entries.extend([entry, *burns])
    ground.read(combat)


__all__ = ["as_set", "burn", "comes_of", "on_the_way", "pushed"]
