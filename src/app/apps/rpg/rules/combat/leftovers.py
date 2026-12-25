"""What lies on the ground of a fight (docs/rpg/design/fight-tactics.md, 12): the barriers and hazards powers have left
there, in the fight's own list ``ground``. How each is written is ``rules/powers/leavings.py``'s; here it is laid, kept
for its rounds, struck and gone. What a hazard does to whoever stands in it is ``ground_harm.py``'s. It is read by the
hero's map too (``world/tactical_ground.py``), so it knows nothing of blows or turns.
"""
from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from typing import Any

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat.runtime_core import combat_seed
from app.apps.rpg.rules.powers.leavings import BARRIER, HAZARD, Leaves

Cell = tuple[int, int]
DEARER = 4  # what a burning square weighs more, for everyone but the hero, as they choose their way


def lying(combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(combat.get("ground"))]


def _of(combat: Mapping[str, Any], kind: str) -> Iterator[dict[str, Any]]:
    return (row for row in lying(combat) if row.get("kind") == kind) if combat.get("ground") else iter(())


def barriers(combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    return list(_of(combat, BARRIER))


def hazards(combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    return list(_of(combat, HAZARD))


def cells(row: Mapping[str, Any]) -> tuple[Cell, ...]:
    return tuple((int(cell[0]), int(cell[1])) for cell in _l(row.get("cells")))


def burning(combat: Mapping[str, Any]) -> frozenset[Cell]:
    """Every square a hazard lies on."""
    return frozenset(cell for row in _of(combat, HAZARD) for cell in cells(row))


def lay(combat: dict[str, Any], leaves: Leaves, *, by: str, power: str, name: str, on: Iterable[Cell]) -> dict[str, Any] | None:
    """Put it there, in the place of what the same power of the same maker had left, and say so in the fight's log;
    ``None`` with no square to lie on. It goes as the round begins that lies its number of turns on."""
    squares = [list(cell) for cell in on]
    if not squares:
        return None
    row: dict[str, Any] = {"id": f"ground:{by}:{power}", "kind": leaves.kind, "name": name, "power": power, "by": by,
                           "cells": squares, "until_round": int(combat.get("round") or 1) + leaves.turns}
    if leaves.barrier:
        row.update(health=leaves.health, health_max=leaves.health, sight=leaves.sight)
    else:
        row.update(harm=leaves.harm, least=leaves.least, most=leaves.most)
    combat["ground"] = [*(one for one in lying(combat) if one.get("id") != row["id"]), row]
    entry = {"kind": "ground_laid", "round": int(combat.get("round") or 1), "actor_id": by, "ground_id": row["id"],
             "lies": leaves.kind, "name": name, "squares": len(squares)}
    combat.setdefault("combat_log", []).append(entry)
    return entry


def gone(combat: dict[str, Any], entries: list[dict[str, Any]]) -> None:
    """What has lain its rounds goes, as the round begins; each said in the fight's log and in ``entries``."""
    now = int(combat.get("round") or 1)
    kept = [row for row in lying(combat) if int(row.get("until_round") or 0) > now]
    for row in lying(combat):
        if row not in kept:
            entries.append(_over(combat, row))
    combat["ground"] = kept


def _over(combat: dict[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    entry = {"kind": "ground_gone", "round": int(combat.get("round") or 1), "actor_id": _s(row.get("by")),
             "ground_id": _s(row.get("id")), "lies": _s(row.get("kind")), "name": _s(row.get("name"))}
    combat.setdefault("combat_log", []).append(entry)
    return entry


def strike(combat: dict[str, Any], foe_id: str, ground_id: str, *, least: int, most: int, number: int = 1) -> dict[str, Any]:
    """A foe's blow at a barrier: it always lands, no armour stands against it, and at no health left it is gone."""
    row = next(one for one in lying(combat) if one.get("id") == ground_id)
    dealt = max(1, deterministic_roll(combat_seed(combat, "barrier", foe_id, ground_id, str(number)), least, most))
    left = max(0, int(row.get("health") or 0) - dealt)
    entry = {"kind": "barrier_struck", "round": int(combat.get("round") or 1), "actor_id": foe_id, "ground_id": ground_id,
             "name": _s(row.get("name")), "damage_applied": dealt, "health_after": left, "gone": left <= 0}
    combat["ground"] = [{**one, "health": left} if one.get("id") == ground_id else one for one in lying(combat)
                        if one.get("id") != ground_id or left > 0]
    combat.setdefault("combat_log", []).append(entry)
    return entry


def left_behind(combat: Mapping[str, Any]) -> list[str]:
    """What is said of what lies there as the fight leaves the map, and is no part of it any more."""
    names = sorted({_s(row.get("name")) for row in lying(combat)})
    return [f"The fight moves on, and what {_and(names)} had left on the ground is behind you."] if names else []


def _and(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def health_word(row: Mapping[str, Any]) -> str:
    """How a barrier holds, in a word: the player isn't told its numbers."""
    left, most = int(row.get("health") or 0), max(1, int(row.get("health_max") or 1))
    return "whole" if left >= most else "damaged" if left * 2 > most else "about to give way"


__all__ = ["DEARER", "barriers", "burning", "cells", "gone", "hazards", "health_word", "lay", "left_behind", "lying", "strike"]
