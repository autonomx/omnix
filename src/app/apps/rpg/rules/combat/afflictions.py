"""The conditions of a fight (docs/rpg/design/powers.md, section 5): one closed list, what each does, whether it lands,
how long it holds and how it ends. One row of each on anybody, in the fighter's ``status_effects``, and they never stack.

Harm (``burning``, ``bleeding``, ``poisoned``) strikes and is counted at the start of its holder's turn
(``runtime_turns``); numbers (``slowed``, ``dimmed``, ``off_guard``) and denials (``pinned``, ``silenced``) are counted
at its end (``turn_over``). What lands in the holder's own turn is ``fresh``, and isn't counted at that turn's end. A
denial that ended can't land again until its holder has finished a turn without it (``recovering``). A turn lost is
``lost_turns``'s matter alone. Helpers on the fight's section: the fight decides when to call them.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.fight_conditions import (
    actor_has_condition,
    get_participant_status_effects,
    normalize_status_effects,
)
from app.apps.rpg.rules.fight_core import current_actor_id, participant
from app.apps.rpg.rules.powers import harm as harms

HARM: dict[str, str] = {"burning": "heat", "bleeding": "", "poisoned": "toxin"}  # and the kind of harm each is of
NUMBERS = ("slowed", "dimmed", "off_guard")
DENIALS = ("pinned", "silenced")
STUNNED = "stunned"
KINDS: tuple[str, ...] = (*HARM, *NUMBERS, *DENIALS, STUNNED)
DIMMED, OFF_GUARD = 3, 2  # to hit, and defence; what ``slowed`` takes is ``points.SLOWED``
STRENGTH_MOST = 4

# What each does, for a power's card.
TOLD: dict[str, str] = {
    "burning": "burning: health lost each turn, for 2 turns", "bleeding": "bleeding: health lost each turn, for 2 turns",
    "poisoned": "poisoned: health lost each turn, for 2 turns",
    "slowed": f"slowed: {points.SLOWED} fewer action points, for 2 turns", "dimmed": f"dimmed: −{DIMMED} to hit, for 2 turns",
    "off_guard": f"off guard: −{OFF_GUARD} defence, for 2 turns", "pinned": "pinned: can't move, for a turn",
    "silenced": "silenced: can't use a power, for a turn", "stunned": "stunned: loses its next turn",
}


def length(kind: str, *, boss: bool = False) -> int:
    """How many of its holder's turns it lasts; on a boss one, but for ``off_guard``, which would end before anyone
    could make use of it."""
    return 1 if kind in DENIALS or kind == STUNNED or (boss and kind != "off_guard") else 2


def is_boss(row: Mapping[str, Any]) -> bool:
    return bool(row.get("boss") or _l(row.get("phases"))) or _s(row.get("rank")) == "boss"


def has(row: Mapping[str, Any], kind: str) -> bool:
    return actor_has_condition(dict(row), kind)


def to_hit(row: Mapping[str, Any]) -> int:
    return -DIMMED if has(row, "dimmed") else 0


def defence(row: Mapping[str, Any]) -> int:
    return -OFF_GUARD if has(row, "off_guard") else 0


def by_strong_hit(kind: str, target: Mapping[str, Any]) -> str:
    """The condition a strong hit of a kind of harm leaves; "" for none (``jolted`` and ``corroded`` are marks of
    another sort, ``powers/blow.left_by``)."""
    if kind == "signal":
        return "silenced" if _l(target.get("powers")) or target.get("has_powers") else "dimmed"
    if kind == "spirit":
        return "pinned" if harms.nature_of(target).restless else ""
    return {"heat": "burning", "cold": "slowed", "blast": "off_guard", "toxin": "poisoned", "mind": "dimmed"}.get(kind, "")


def _worth(kind: str, target: Mapping[str, Any], strength: int, aside: bool) -> int:
    """The health a harm takes each turn, worked out once: no armour counts, and no weakness adds to it."""
    if kind not in HARM:
        return 0
    worth = max(1, min(STRENGTH_MOST, int(strength)))
    worth = points.for_a_foe(worth) if _s(target.get("side")) == "enemy" else worth
    for halved in (harms.stance(target, HARM[kind]) == "resisting", aside):
        worth = max(1, worth // 2) if halved else worth
    return worth


def why_not(target: Mapping[str, Any], kind: str) -> str:
    """Why a condition wouldn't land on someone now, as ``land`` says it; "" when it would."""
    if HARM.get(kind) and harms.stance(target, HARM[kind]) == "untouched":
        return "untouched"
    if kind in {_s(name).strip().casefold() for name in _l(target.get("condition_immunities"))}:
        return "immune"
    if kind in _d(target.get("recovering")) or kind == STUNNED and (target.get("loses_turn") or target.get("owed_a_turn")):
        return "recovering"
    return "already" if (kind in DENIALS or kind == STUNNED) and has(target, kind) else ""


def land(combat: dict[str, Any], target_id: str, kind: str, *, source_id: str, strength: int = 1,
         aside: bool = False) -> str:
    """A condition reaches whoever was hit: ``landed``, ``renewed``, or why not: ``untouched`` by what it is,
    ``immune``, ``recovering`` from the last one, or there ``already``. There is no roll to resist it."""
    target = participant(combat, target_id)
    if kind not in KINDS or not target:
        return ""
    barred = why_not(target, kind)
    if barred:
        return barred
    rows = get_participant_status_effects(target)
    there = next((row for row in rows if row["kind"] == kind), None)
    lasts, worth = length(kind, boss=is_boss(target)), _worth(kind, target, strength, aside)
    own_turn = current_actor_id(combat) == target_id
    row = {"effect_id": f"effect:{kind}:{target_id}", "kind": kind, "source": "power", "source_actor_id": source_id,
           "target_actor_id": target_id, "duration_turns": max(lasts, int(there["duration_turns"]) if there else 0),
           "stacks": 1, "magnitude": max(worth, int(there["magnitude"]) if there else 0),
           "tick_timing": "end_of_turn" if kind in NUMBERS or kind in DENIALS else "start_of_turn",
           **({"fresh": True} if own_turn and (kind in NUMBERS or kind in DENIALS) else {})}
    target["status_effects"] = normalize_status_effects([row if one is there else one for one in rows] if there else [*rows, row])
    return "renewed" if there else "landed"


def _recovers(row: dict[str, Any], kinds: Iterable[str], turns: int) -> None:
    denied = [kind for kind in kinds if kind in DENIALS]
    if denied:
        row["recovering"] = {**_d(row.get("recovering")), **dict.fromkeys(denied, turns)}


def end(combat: dict[str, Any], actor_id: str, kinds: Iterable[str]) -> list[str]:
    """What a power, a phase or ``lost_turns`` ends before its time. A denial leaves its holder ``recovering`` until
    the end of the next turn they take; one ended in the middle of their own turn, until the end of the one after."""
    row, wanted = participant(combat, actor_id), set(kinds)
    rows = get_participant_status_effects(row)
    gone = [one["kind"] for one in rows if one["kind"] in wanted]
    if gone:
        row["status_effects"] = [one for one in rows if one["kind"] not in wanted]
        _recovers(row, gone, 2 if current_actor_id(combat) == actor_id else 1)
    return gone


def denied_nothing_to_do(combat: dict[str, Any], actor_id: str) -> None:
    """One owed a turn, with nothing they could do in it: what denies it to them ends instead, as the turn begins."""
    end(combat, actor_id, DENIALS)
    recovering = _d(participant(combat, actor_id).get("recovering"))
    if recovering:  # this turn is itself one without it
        participant(combat, actor_id)["recovering"] = dict.fromkeys(recovering, 1)


def turn_over(row: dict[str, Any], *, lost: bool) -> None:
    """The holder's turn ends, taken or lost: numbers and denials are counted, what landed in it is fresh no more."""
    if not lost and row.get("recovering"):
        left = {kind: int(turns) - 1 for kind, turns in _d(row["recovering"]).items() if int(turns) > 1}
        if left:
            row["recovering"] = left
        else:
            row.pop("recovering")
    kept: list[dict[str, Any]] = []
    gone: list[dict[str, Any]] = []
    for one in get_participant_status_effects(row):
        if one["tick_timing"] == "end_of_turn" and not one.pop("fresh", False):
            one["duration_turns"] -= 1
        (kept if one["duration_turns"] > 0 else gone).append(one)
    if kept or gone:
        row["status_effects"] = kept
        _recovers(row, [one["kind"] for one in gone], 1)


def phase_opened(combat: dict[str, Any], actor_id: str) -> None:
    """A boss's new phase leaves nothing on it; what it recovers from, it still does."""
    end(combat, actor_id, KINDS)
    row = participant(combat, actor_id)
    row.pop("corroded", None)


def told_on(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What is on a fighter now, for the fight's display: each kind and the turns it has left."""
    return [{"kind": one["kind"], "turns": int(one["duration_turns"]), "magnitude": int(one["magnitude"])}
            for one in get_participant_status_effects(dict(row)) if one["kind"] in KINDS]


__all__ = ["DENIALS", "DIMMED", "HARM", "KINDS", "NUMBERS", "OFF_GUARD", "STRENGTH_MOST", "STUNNED", "TOLD", "by_strong_hit",
           "defence", "denied_nothing_to_do", "end", "has", "is_boss", "land", "length", "phase_opened", "to_hit",
           "told_on", "turn_over", "why_not"]
