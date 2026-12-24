"""Writings that teach a making: a plan, a schematic, a cook's notebook (docs/rpg/design/professions.md, section 4.2).
Pure.

One is read for an hour. It teaches what the hero's level is enough for, and is used up when nothing is left in it; the
rest stays in it, and the hero is told what level it wants.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.rules.crafts import patterns as P, recipes as R

READ_MINUTES = 60


def held(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The makings a carried thing holds that take a pattern: ``definition_id``, ``name``, ``trade``, ``rarity``,
    ``level``; [] for anything that holds none."""
    from app.apps.rpg.rules.interactions import gear_items

    own = gear_items.definition(simulation, gear_items.definition_id_of(item), fallback={})
    out = []
    for row in P.rows_of(item.get("teaches_patterns")) or P.rows_of(own.get("teaches_patterns")):
        made = R.ingredients(simulation, _s(row["item_id"]))
        if made and made["pattern"]:
            out.append({**{key: made[key] for key in ("name", "trade", "rarity", "level")}, "definition_id": _s(row["item_id"])})
    return out


def read(simulation: Mapping[str, Any], item: Mapping[str, Any], now: int) -> tuple[list[Any], list[str], bool]:
    """An hour's reading: what it teaches, in changes and words, and whether anything is left in it for later; no
    change when there is nothing in it for the hero today."""
    from app.apps.rpg.foundation.state.changes import PatternLearned

    name = _s(item.get("name")) or "writing"
    new = [row for row in held(simulation, item) if not P.knows(simulation, row["definition_id"])]
    if not new:
        return [], [f"The {name} has no pattern in it that you don't know already; you keep it."], False
    # Of what a masterpiece may ask for before its level, one: the first in it (3.2).
    ready, later, early = [], [], set()
    for row in new:
        if P.too_early(simulation, row) or row["rarity"] in early:
            later.append(row)
            continue
        ready.append(row)
        if not P.reaches(simulation, row["trade"], row["level"]):
            early.add(row["rarity"])
    wants = [P.too_early(simulation, row) or f"{row['name']} has to wait until your masterpiece is made." for row in later]
    if not ready:
        return [], [f"You leaf through the {name} and can't follow it yet.", *wants], True
    changes = [PatternLearned(definition_id=row["definition_id"], how="written", source=_s(item.get("item_id")), at=now)
               for row in ready]
    learned = " and ".join(row["name"] for row in ready)
    lines = [f"You read the {name} for an hour and learn how {learned} {'are' if len(ready) > 1 else 'is'} made."]
    return changes, [*lines, *(["The rest of it is beyond you for now.", *wants] if wants else [])], bool(later)


__all__ = ["READ_MINUTES", "held", "read"]
