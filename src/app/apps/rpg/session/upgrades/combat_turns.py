"""Version 59 (edge-reactions-and-sustain.md, 6; action-points.md, 9): an open fight as turns of several actions have it,
and weapons whose kind is in what a blow costs.

- A turn lost belongs to the fighter who owes it, not to a note on the fight.
- What stands against the party has twice its health in a fight, and so has what is kept of a boss the hero left. The
  fight says that it has been done (``foe_health``), so it is done once.
- The hero's turn opens with all its points; whoever else was defending keeps their +2 until their next turn.
- A weapon's numbers, where it was made from a definition, are worked out again without its kind's old step. Its id stays
  what it was, so what is worn stays worn. A legacy piece keeps the numbers it fights with.

Deterministic and idempotent.
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections


def upgrade_combat_turns(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    _weapons(document, simulation)  # first: the points and the numbers below read what is worn
    combat = _sections.combat_state_of(simulation)
    if isinstance(combat, dict) and combat:
        _fight(simulation, combat)
    return document


def _fight(simulation: dict[str, Any], combat: dict[str, Any]) -> None:
    from app.apps.rpg.rules.combat import hero_turn
    from app.apps.rpg.rules import action_points as points
    from app.apps.rpg.rules.combat.lost_turns import from_the_old_note

    from_the_old_note(combat)
    combat.pop("tactical_state", None)  # the grid's movement budget: points are what a step costs now
    fighting = combat.get("active") is True
    people = [row for row in _d(combat.get("participants")).values() if isinstance(row, dict)]
    if not combat.get("foe_health"):
        for row in people if fighting else ():
            if _s(row.get("side")) == "enemy":
                row.update({key: points.for_a_foe(int(row.get(key) or 0)) for key in ("hp", "max_hp") if key in row})
        if _d(combat.get("left")):
            combat["left"] = {key: points.for_a_foe(int(hp or 0)) for key, hp in combat["left"].items()}
        combat["foe_health"] = points.FOE_HEALTH
    for row in people:
        if row.pop("guarding", False) and fighting:
            row["unspent"] = 2
    if fighting and _s(combat.get("current_actor_id")) == "player" and not hero_turn.record(combat) \
            and isinstance(_d(combat.get("participants")).get("player"), dict):
        hero_turn.begin(simulation, combat)


def _weapons(document: dict[str, Any], simulation: dict[str, Any]) -> None:
    from app.apps.rpg.rules.interactions import gear, gear_items

    band_of = gear_items.band_of(simulation)
    for snap in _snapshots(document):
        kind = gear.kind_of(_s(snap.get("kind")))
        if kind.family != gear.WEAPON or _s(snap.get("definition_id")).startswith("legacy:"):
            continue
        snap["offset"] = kind.offset
        snap["table"] = gear.progression(
            kind.name, int(snap.get("level") or 1), float(snap["position"]), band_of,
            authored={str(key): int(value) for key, value in _d(snap.get("authored")).items()} or None,
            floor={str(key): int(value) for key, value in _d(snap.get("floor")).items()} or None,
            properties=[str(name) for name in snap.get("properties") or ()])


def _snapshots(value: Any) -> Iterator[dict[str, Any]]:
    """Every made piece's snapshot, wherever the document holds it: the pack, the ground, a member's things, a chest."""
    if isinstance(value, dict):
        if isinstance(value.get("table"), list) and isinstance(value.get("position"), (int, float)) and value.get("kind"):
            yield value
            return
        for inner in value.values():
            yield from _snapshots(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _snapshots(inner)


__all__ = ["upgrade_combat_turns"]
