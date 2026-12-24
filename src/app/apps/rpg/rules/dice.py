"""The hero's rolls as the play screen shows them (docs/rpg/design/dice.md, Q-123 to Q-127).

A rule that rolls for the hero describes each roll with ``die``: what it was for, the die's range, the natural roll, the
bonus, the total and what it was against, and the result. The play screen rolls the dice to these numbers; nothing here
is stored. The roll the hero's chosen action makes is marked ``chosen``: it is the one the game offers before rolling
(Q-124). The world's rolls (an encounter's chance, loot, sickness) are never described.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

# A check's band, and an attack's result, as the dice say them.
RESULTS = frozenset({"strong", "success", "cost", "failure", "hit", "miss", "critical", ""})

_CHECK_LABELS = {
    "persuade": "Persuade", "intimidate": "Intimidate", "deceive": "Deceive", "haggle": "Haggle", "sneak": "Sneak",
    "climb": "Climb", "pick_lock": "Pick the lock", "recall_lore": "Recall lore", "search": "Search", "notice": "Notice",
    "steal": "Steal", "medicine": "Medicine", "burn": "Set a fire", "handle": "Handle a beast",
}


def check_label(kind: str, target_name: str = "") -> str:
    """A check's name on its die: "Sneak", "Persuade · Orik"."""
    label = _CHECK_LABELS.get(kind) or kind.replace("_", " ").capitalize()
    return f"{label} · {target_name}" if target_name else label


def die(label: str, natural: int, *, bonus: int = 0, against: int | None = None, against_label: str = "Difficulty",
        result: str = "", low: int = 1, high: int = 20, chosen: bool = False,
        terms: Iterable[Mapping[str, Any]] = (), rolled: Any = None, causes: Iterable[str] = (),
        notes: Iterable[str] = (), contested: bool = False) -> dict[str, Any]:
    """One roll of the hero's: ``natural`` on a die from ``low`` to ``high``, plus ``bonus``, against ``against``.
    ``terms`` name what makes up the bonus (``rules/rolls.py``), those that add something, in order. ``rolled`` and its ``causes`` say
    which edge the roll had and why, and the die not kept (edge-reactions-and-sustain.md, 2.3).
    ``notes``: what the hero's perks did to it, a line each; left out when none acted (perks-and-styles.md, 8).
    ``contested``: ``against`` is somebody else's throw (leisure.md, 2.1), so the offer doesn't say it."""
    from app.apps.rpg.rules.rolls import EDGES, shown

    return {"label": label, "low": int(low), "high": int(high), "natural": int(natural), "bonus": int(bonus),
            "total": int(natural) + int(bonus), "against": None if against is None else int(against),
            "against_label": against_label if against is not None else "", "result": result if result in RESULTS else "",
            "chosen": chosen, "terms": shown(terms), "edge": rolled.edge if rolled is not None else "",
            "other": rolled.other if rolled is not None else None, "edges": [EDGES[cause][0] for cause in causes],
            **({"notes": told} if (told := [note for note in notes if note]) else {}),
            **({"contested": True} if contested else {})}


def offered(rolls: Any) -> dict[str, Any] | None:
    """What the game shows of the chosen roll before it is made: its name, die, bonus, edge and what it is against,
    never either roll, nor what somebody else throws against it."""
    for row in rolls or ():
        if isinstance(row, dict) and row.get("chosen") is True:
            shown = {key: row[key] for key in ("label", "low", "high", "bonus", "against", "against_label", "terms",
                                               "edge", "edges")}
            return {**shown, "against": None, "against_label": "", "contested": True} if row.get("contested") else shown
    return None


__all__ = ["RESULTS", "check_label", "die", "offered"]
