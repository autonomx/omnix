"""Morale (combat.md, "Planned: combat depth", part 2): foes break and people surrender.

Every foe has a nerve threshold (a creature's ``morale_threshold``; a person's by calling). Four one-time triggers
test it: ``hurt`` (the first time below its threshold), ``leader`` (its side's leader out), ``half`` (half its side,
rounded up, out) and, for a young creature, ``kin`` (one of its own kind fallen). Right after the blow or event that
fires them, each foe so fired makes one seeded test, in initiative order: a d20 named ``nerve`` plus its level, against
12, +2 for each of its side out, -2 while its leader still stands (never for the leader itself). A person who breaks
yields at once; a creature spends its next turn trying to flee, and one that fails is cornered: it fights on, never
tested again. Pure, on the combat section the fight hands it.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.core.d20 import roll_d20
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat.runtime_core import (
    combat_seed, living_party_ids, participant,
)
from app.apps.rpg.rules.combat.tactics import leader

NERVE_START = 12
NERVE_PER_OUT = 2
NERVE_LEADER = 2
PERSON_THRESHOLD = {"fighter": 25, "hardy": 35, "townsfolk": 50}
CREATURE_THRESHOLD = 35
NEVER_BREAK_KINDS = frozenset({"undead", "construct", "elemental", "plant", "dragon"})
FLEE_SHARE_BY_RANK = {"young": 0.5, "elder": 0.15, "alpha": 0.0, "champion": 0.0}  # enemies.md section 8
TRIGGERS = ("hurt", "leader", "half", "kin")


def _out(row: dict[str, Any]) -> bool:
    return _s(row.get("status") or "active") != "active" or int(row.get("hp") or 0) <= 0


def threshold(row: dict[str, Any]) -> int:
    """The share of its health (in hundredths) at which a foe's nerve is tested."""
    if _s(row.get("kind")) == "person":
        return next((PERSON_THRESHOLD[rank] for rank in PERSON_THRESHOLD if rank in _l(row.get("tags"))), 50)
    return int(row.get("morale_threshold") or CREATURE_THRESHOLD)


def never_breaks(row: dict[str, Any]) -> bool:
    """Bosses, the foes of a no-escape finale, the fearless, champions, and the kinds that never break."""
    kinds = {_s(row.get("creature_kind")).casefold(), *(_s(tag).casefold() for tag in _l(row.get("tags")))}
    return (row.get("boss") is True or row.get("no_escape") is True or _s(row.get("behaviour")) == "fearless"
            or _s(row.get("rank")) == "champion" or bool(kinds & NEVER_BREAK_KINDS))


def flee_share(row: dict[str, Any], default: float) -> float:
    """Below what share of health a ``flees_when_hurt`` creature tries to flee: by its rank, else ``default``."""
    return FLEE_SHARE_BY_RANK.get(_s(row.get("rank")), default)


def _fired(combat: dict[str, Any], foe_id: str) -> list[str]:
    row = participant(combat, foe_id)
    used = set(map(_s, _l(row.get("nerve_tests"))))
    rows = {_s(actor): _d(other) for actor, other in _d(combat.get("participants")).items()}
    side = [actor for actor, other in rows.items()
            if _s(other.get("side")) == "enemy" and not other.get("summoned_by")]  # who was called counts for nobody
    out = [actor for actor in side if _out(rows[actor])]
    fired = []
    if (_s(row.get("behaviour")) != "flees_when_hurt"
            and int(row.get("hp") or 0) * 100 < threshold(row) * max(1, int(row.get("max_hp") or 1))):
        fired.append("hurt")
    head = leader(combat, "enemy")
    if head and head != foe_id and _out(rows[head]):
        fired.append("leader")
    if len(side) > 1 and len(out) >= (len(side) + 1) // 2:
        fired.append("half")
    if _s(row.get("rank")) == "young" and any(
            actor != foe_id and _s(rows[actor].get("definition_id")) == _s(row.get("definition_id")) for actor in out):
        fired.append("kin")
    return [trigger for trigger in fired if trigger not in used]


def tested(combat: dict[str, Any]) -> list[dict[str, Any]]:
    """Each foe still fighting whose nerve the last blow or event tested, in initiative order: the test's log entry
    (also kept in the combat log); a person who breaks yields, a creature that breaks will try to flee. After them,
    whatever a foe was preparing that this blow or event, or its nerve, has stopped (powers.md, 7), and the creatures
    whose summoner is out of the fight, which go with them (fight-tactics.md, 12)."""
    from app.apps.rpg.rules.combat import foe_powers, summoning

    entries = []
    order = [_s(_d(row).get("actor_id")) for row in _l(combat.get("initiative_order"))]
    rows = _d(combat.get("participants"))
    for foe_id in [*order, *sorted(actor for actor in rows if actor not in order)]:
        row = participant(combat, foe_id)
        if (_s(row.get("side")) != "enemy" or _out(row) or never_breaks(row) or row.get("cornered")
                or row.get("breaking") or row.get("summoned_by")):
            continue
        fired = _fired(combat, foe_id)
        if not fired:
            continue
        row["nerve_tests"] = [*map(_s, _l(row.get("nerve_tests"))), *fired]
        side = [_d(other) for other in rows.values()
                if _s(_d(other).get("side")) == "enemy" and not _d(other).get("summoned_by")]
        head = leader(combat, "enemy")
        steadied = head and head != foe_id and not _out(participant(combat, head))
        needed = NERVE_START + NERVE_PER_OUT * sum(1 for other in side if _out(other)) - (NERVE_LEADER if steadied else 0)
        roll = roll_d20(combat_seed(combat, "nerve", foe_id, "+".join(fired))).natural
        level = max(1, int(row.get("level") or 1))
        held = roll + level >= needed
        entry = {"kind": "nerve", "round": int(combat.get("round") or 1), "actor_id": foe_id, "triggers": fired,
                 "roll": roll, "bonus": level, "needed": needed, "held": held}
        if not held:
            if _s(row.get("kind")) == "person":
                row["status"] = "yielded"  # out of the fight, alive: no experience, no spoils (Q-182 applies)
                entry["yielded"] = True
            else:
                row["breaking"] = True  # its next turn: it tries to flee
        combat.setdefault("combat_log", []).append(entry)
        entries.append(entry)
    return [*entries, *foe_powers.scattered(combat), *summoning.dismissed(combat)]


def flee(combat: dict[str, Any], foe_id: str, *, unengaged: bool = False) -> dict[str, Any]:
    """A broken creature's turn: the flee roll creatures use, +5 engaged with no one; away, it has fled; else it is
    cornered, and fights on untested."""
    row = participant(combat, foe_id)
    row.pop("breaking", None)
    roll = roll_d20(combat_seed(combat, "flee", foe_id, "broken")).natural
    bar = 10 + 2 * max([int(participant(combat, member).get("initiative_bonus") or 0)
                        for member in living_party_ids(combat)] or [0])
    total = roll + int(row.get("initiative_bonus") or 0) + (5 if unengaged else 0)
    escaped = total >= bar
    if escaped:
        row["status"] = "fled"
    else:
        row["cornered"] = True
        row["nerve_tests"] = list(TRIGGERS)
    entry = {"kind": "foe_flee", "round": int(combat.get("round") or 1), "actor_id": foe_id, "roll": roll,
             "needed": bar, "escaped": escaped, "broken": True, **({} if escaped else {"cornered": True})}
    combat.setdefault("combat_log", []).append(entry)
    return entry


__all__ = ["CREATURE_THRESHOLD", "FLEE_SHARE_BY_RANK", "NERVE_START", "NEVER_BREAK_KINDS", "PERSON_THRESHOLD",
           "TRIGGERS", "flee", "flee_share", "never_breaks", "tested", "threshold"]
