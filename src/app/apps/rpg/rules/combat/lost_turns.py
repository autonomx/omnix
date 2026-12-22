"""A turn lost, and the one lock on what takes one (edge-reactions-and-sustain.md, 2.2; action-points.md, 7).

A lost turn is kept on the fighter who loses it (``loses_turn``): set as a weakness is struck, or as the turn comes up
of one who is stunned, or whom conditions leave nothing to do (powers.md, 5). It is used up once, as that turn comes. From the moment it is owed until the fighter has
taken a turn (``owed_a_turn``) nothing can cost them another, so no one is kept from ever acting. A foe whose weakness
cost it a turn reels, and blows at it have advantage, until the hero's next turn has been resolved (``reeling_until``,
a round: the hero has one turn a round). Helpers on the fight's section: the fight decides when to call them.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.combat import afflictions
from app.apps.rpg.rules.combat.conditions import actor_has_condition
from app.apps.rpg.rules.combat.runtime_core import participant


def locked(row: Mapping[str, Any]) -> bool:
    """Whether nothing can cost this fighter a turn now: one is already owed, or was lost and none taken since."""
    return bool(row.get("loses_turn") or row.get("owed_a_turn")) or actor_has_condition(dict(row), "stunned")


def reel(combat: dict[str, Any], foe_id: str) -> bool:
    """The foe's weakness is struck: it loses its next turn, and reels through the hero's. ``False`` while the lock
    holds: nothing is lost, and its reeling is not renewed."""
    foe = participant(combat, foe_id)
    if locked(foe):
        return False
    foe["loses_turn"] = True
    foe["reeling_until"] = int(combat.get("round") or 1) + 1
    from app.apps.rpg.rules.combat import foe_powers

    foe_powers.broke(combat, foe_id, "reeling")  # and whatever it was preparing is lost (powers.md, 7)
    return True


def reeling(row: Mapping[str, Any]) -> bool:
    return bool(row.get("reeling_until"))


def denied(combat: dict[str, Any], actor_id: str) -> None:
    """The turn comes up of one whom conditions leave nothing to do: it is lost, unless they are owed one, and then
    what denies it to them ends instead. One who loses it already loses nothing more."""
    row = participant(combat, actor_id)
    if row.get("loses_turn"):
        return
    if row.get("owed_a_turn"):
        afflictions.denied_nothing_to_do(combat, actor_id)
    else:
        row["loses_turn"], row["nothing_to_do"] = True, True


def lose(combat: dict[str, Any], actor_id: str) -> dict[str, Any] | None:
    """The turn of someone who owes one, as it comes up: lost and logged, and no other is owed until they have taken
    one. ``None`` when they owe none."""
    row = participant(combat, actor_id)
    if not row.pop("loses_turn", False):
        return None
    row["owed_a_turn"] = True
    entry = {"kind": "lost_turn", "round": int(combat.get("round") or 1), "actor_id": actor_id,
             "cause": "pinned" if row.pop("nothing_to_do", False) else "reeling" if reeling(row) else "stunned"}
    combat.setdefault("combat_log", []).append(entry)
    return entry


def taken(combat: dict[str, Any], actor_id: str) -> None:
    """A turn taken, whatever was done with it: the lock opens."""
    participant(combat, actor_id).pop("owed_a_turn", None)


def hero_turn_resolved(combat: dict[str, Any]) -> None:
    """The hero's turn is over, taken or lost: every foe reeling until now stops, before anyone else acts."""
    now = int(combat.get("round") or 1)
    for row in _d(combat.get("participants")).values():
        if int(_d(row).get("reeling_until") or now + 1) <= now:
            row.pop("reeling_until", None)


def from_the_old_note(combat: dict[str, Any]) -> None:
    """An open fight from before (the version 59 upgrade): the fight's one note becomes the named fighter's own, if
    they still stand; it names no one standing, and it is dropped."""
    actor = _s(combat.pop("pending_skip_turn_actor_id", ""))
    row = participant(combat, actor) if actor else {}
    if row and _s(row.get("status") or "active") == "active" and int(row.get("hp") or 0) > 0:
        row["loses_turn"] = True


__all__ = ["denied", "from_the_old_note", "hero_turn_resolved", "locked", "lose", "reel", "reeling", "taken"]
