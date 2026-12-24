"""Shots, sight and cover for everybody but the hero (docs/rpg/design/fight-tactics.md, 10): whoever shoots must see the
one they shoot at, and what stands before that one adds to their defence. The squares are the ground's
(``world/tactical_ground.py``); a text fight has neither sight nor cover.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.rules.combat import distance
from app.apps.rpg.rules.combat.tactics import guard_of
from app.apps.rpg.rules.powers.contract import Power


def _on_the_map(combat: Mapping[str, Any], ground: Any) -> bool:
    return ground is not None and distance.on_the_grid(combat)


def sees(combat: Mapping[str, Any], ground: Any, actor_id: str, other: str) -> bool:
    return not _on_the_map(combat, ground) or ground.shot(combat, actor_id, other) is not None


def seen(combat: Mapping[str, Any], ground: Any, actor_id: str, those: Iterable[str] | None = None) -> list[str]:
    """Of ``those``, or of everyone of the other side still in the fight, whom somebody sees from where they stand."""
    others = distance.against(combat, actor_id) if those is None else those
    return [other for other in others if sees(combat, ground, actor_id, other)]


def cover(combat: Mapping[str, Any], ground: Any, actor_id: str, target_id: str) -> int:
    """What cover adds to the defence of the one a shot takes: whoever guards the one it was aimed at has their own."""
    if not _on_the_map(combat, ground):
        return 0
    return ground.shot(combat, actor_id, guard_of(combat, target_id) or target_id) or 0


def power_cover(combat: Mapping[str, Any], ground: Any, actor_id: str, target_id: str, power: Power, *, aside: bool) -> int:
    """The same against a power that goes as a shot does; of a burst, only for the one in its middle."""
    if not _on_the_map(combat, ground) or not power.ranged or aside and power.shape == "burst":
        return 0
    return ground.shot(combat, actor_id, target_id) or 0


__all__ = ["cover", "power_cover", "seen", "sees"]
