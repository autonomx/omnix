"""Those held and help from outside, in the ``intrigue`` part (docs/rpg/design/stealth-and-intrigue.md, sections 14
to 16). Written through the reducer alone, by ``intrigue_book.apply``. Pure.

- ``captives``: by person, ``place_id``, ``by`` (a group, the first of the road's captors, a law for a helper it
  holds, or nobody named), ``since`` (minutes), ``why`` (authored, fled, fact, accomplice), ``ransom`` in coins, and
  where they are so ``known`` (the hero knows where), ``told_as`` (what a power named), ``until`` (minutes, a helper
  alone) and ``others`` (the road's captors alone, whose row stays ``over`` until they have gone);
- ``led``: the one person walking out with the hero: ``npc_id``, and whom (``by``) and what place they got away from;
- ``help``: help from outside that has come and isn't used: ``npc_id``, ``brings``, ``day``;
- ``help_asked``: the day it was last asked for;
- ``freed``: whom of the world's own captives (``authored``, ``fact``) somebody got out alive, for a quest that asked it.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

CAPTIVES, LED, HELP, HELP_ASKED, FREED = "captives", "led", "help", "help_asked", "freed"
OF_THE_WORLD = frozenset({"authored", "fact"})
KEYS = {"captive_taken", "captive_told", "captive_freed", "captive_led", "captors_gone", "help_asked", "help_brought",
        "help_spent"}


class CaptivesRefused(ValueError):
    """A change of these rows that the part refuses."""


def rows(part: Any) -> dict[str, dict[str, Any]]:
    """Every row of somebody held, those ``over`` included."""
    return {npc: _d(row) for npc, row in _d(_d(part).get(CAPTIVES)).items()}


def held(part: Any) -> dict[str, dict[str, Any]]:
    """The rows of those who are held now."""
    return {npc: row for npc, row in rows(part).items() if not row.get("over")}


def freed(part: Any) -> list[str]:
    """Those of the world's own captives who were got out and aren't held again."""
    return [_s(npc) for npc in _l(_d(part).get(FREED))]


def _put(part: Mapping[str, Any], key: str, value: Any) -> dict[str, Any]:
    out = dict(part)
    if value:
        out[key] = value
    else:
        out.pop(key, None)
    return out


def _taken(part: Mapping[str, Any], change: Any) -> dict[str, Any]:
    kept = rows(part)
    row = {"place_id": change.place_id, "by": change.by, "since": change.since, "why": change.why}
    row.update({key: value for key, value in (("ransom", change.ransom), ("until", change.until),
                                              ("known", change.known), ("told_as", change.told_as)) if value})
    if change.others is not None:
        row["others"] = list(change.others)
    out = _put(part, CAPTIVES, {**kept, change.npc_id: row})
    out = _put(out, FREED, [npc for npc in freed(part) if npc != change.npc_id])
    if _s(_d(part.get(LED)).get("npc_id")) == change.npc_id:
        out.pop(LED, None)
    if _s(_d(part.get(HELP)).get("npc_id")) == change.npc_id:
        out.pop(HELP, None)
    return out


def apply(part: Mapping[str, Any], change: Any) -> dict[str, Any]:
    """The part after ``change``."""
    kind = _s(getattr(change, "type", ""))
    if kind == "captive_taken":
        return _taken(part, change)
    if kind == "captive_led":
        return _put(part, LED, {"npc_id": change.npc_id, "by": change.by, "place_id": change.place_id}
                    if change.npc_id else None)
    if kind == "help_asked":
        return {**part, HELP_ASKED: change.day}
    if kind == "help_brought":
        if _d(part.get(HELP)):
            raise CaptivesRefused("somebody has brought help already")
        return _put(part, HELP, {"npc_id": change.npc_id, "brings": change.brings, "day": change.day})
    if kind == "help_spent":
        if not _d(part.get(HELP)):
            raise CaptivesRefused("there is no help to use")
        return _put(part, HELP, None)
    kept = rows(part)
    row = kept.get(change.npc_id)
    if row is None or (row.get("over") and kind != "captors_gone"):
        raise CaptivesRefused(f"{change.npc_id} isn't held")
    if kind == "captive_told":
        row = {**row, **({"told_as": change.told_as} if change.told_as else {}), **({"known": True} if change.known else {})}
        return _put(part, CAPTIVES, {**kept, change.npc_id: row})
    if kind == "captive_freed" and change.how != "dead" and row.get("why") in OF_THE_WORLD:
        part = _put(part, FREED, sorted({*freed(part), change.npc_id}))
    if kind == "captive_freed" and "others" in row:  # the road's captors stand there until the hero has gone
        return _put(part, CAPTIVES, {**kept, change.npc_id: {**row, "over": True}})
    return _put(part, CAPTIVES, {npc: one for npc, one in kept.items() if npc != change.npc_id})


__all__ = ["CAPTIVES", "FREED", "HELP", "HELP_ASKED", "KEYS", "LED", "CaptivesRefused", "apply", "freed", "held", "rows"]
