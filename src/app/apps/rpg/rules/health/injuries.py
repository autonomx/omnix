"""Lasting injuries (disease-and-medicine.md, section 4): which one a fight or a fall leaves, how it is set, how long it
takes to mend and what it leaves behind, and a wound's lifecycle until it is dressed, turns or closes (Q-492).

An injury is a condition row: ``{kind, taken, set_state, mends, penalties, source}``. Its ``penalties`` are taken from the
rolls of the kinds they name and no others (Q-509).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.illness_kits import DAY

BROKEN_ARM, BROKEN_LEG, CRACKED_RIBS, CONCUSSION = "broken_arm", "broken_leg", "cracked_ribs", "concussion"
WOUNDED = "wounded"
CROOKED, SCARRED = "mended_crooked", "scarred"
UNSET, SET, SET_LATE, SET_BADLY = "unset", "set", "set_late", "set_badly"
SET_WITHIN = DAY  # a limb set this soon after it was taken takes the shorter mending
FESTERS_AFTER = 12 * 60
CONCUSSION_RESTED = 3 * DAY
TWO_HANDED = 2  # a broken arm's further penalty with a weapon that needs both
WALKS_AT = 150  # percent of walking's time on a broken leg
MOST_SCARS, SCAR_SOURCES = 9, 3


@dataclass(frozen=True)
class Injury:
    kind: str
    label: str
    limb: str  # "" for one that cannot be set
    soon: int  # days to mend, set in time
    late: int  # late, badly or never
    penalties: Mapping[str, int] = field(default_factory=dict)
    rates: Mapping[str, int] = field(default_factory=dict)
    crooked: Mapping[str, int] = field(default_factory=dict)  # what a crooked limb takes ({}: it never mends crooked)


INJURIES: dict[str, Injury] = {row.kind: row for row in (
    Injury(BROKEN_ARM, "a broken arm", "arm", 21, 35, {"attack": 2}, {}, {"attack": 1}),
    Injury(BROKEN_LEG, "a broken leg", "leg", 28, 42, {"sneak": 2, "climb": 2}, {}, {"sneak": 1, "climb": 1}),
    Injury(CRACKED_RIBS, "cracked ribs", "ribs", 14, 21, {"attack": 1}, {"fatigue": 125}),
    Injury(CONCUSSION, "a concussion", "", 7, 7, {"notice": 2, "recall_lore": 2}),
)}
CRUSHED = (BROKEN_ARM, CRACKED_RIBS, CONCUSSION)  # what a crushing blow can leave
BEATEN = (BROKEN_ARM, BROKEN_LEG, CRACKED_RIBS, CONCUSSION)  # and being beaten
FALLEN = (BROKEN_ARM, BROKEN_LEG)

# By the Sickness setting: Off, Mild, Normal, Harsh (its amount, section 11).
INJURY_CHANCE = {0: 0, 50: 15, 100: 35, 150: 50}
INFECTION_CHANCE = {0: 0, 50: 10, 100: 20, 150: 30}
HARSH = 150


def strength(simulation: Mapping[str, Any]) -> int:
    """The Sickness setting's amount: 0 Off, 50 Mild, 100 Normal, 150 Harsh."""
    from app.apps.rpg.rules.settings import amount

    return amount(simulation, "sickness")


def held(rows: Iterable[Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in rows or () if _d(row).get("kind") in INJURIES]


def broken_leg(rows: Iterable[Any]) -> bool:
    return any(row.get("kind") == BROKEN_LEG for row in held(rows))


def taken(kind: str, *, at: int, source: str) -> dict[str, Any]:
    """A new injury's row."""
    injury = INJURIES[kind]
    return {"kind": kind, "taken": at, "set_state": UNSET if injury.limb else "", "mends": at + injury.late * DAY,
            "penalties": dict(injury.penalties), "source": source}


def roll(simulation: Mapping[str, Any], actor_id: str, event: str, rows: Iterable[Any], allowed: Sequence[str], *,
         at: int, source: str) -> dict[str, Any] | None:
    """The one lasting injury an event may leave an actor (Q-508, Q-534): the chance resolved once, then which, from what
    the causes allow, less what they hold."""
    chance = INJURY_CHANCE.get(strength(simulation), 0)
    if chance <= 0 or deterministic_roll(f"injury|{actor_id}|{event}", 1, 100) > chance:
        return None
    has = {row["kind"] for row in held(rows)}
    kinds = [kind for kind in INJURIES if kind in allowed and kind not in has]
    if not kinds:
        return None
    return taken(kinds[deterministic_roll(f"injury_kind|{actor_id}|{event}", 0, len(kinds) - 1)], at=at, source=source)


def can_be_set(row: Mapping[str, Any]) -> bool:
    return bool(INJURIES.get(_s(row.get("kind"))) and INJURIES[_s(row.get("kind"))].limb
                and row.get("set_state") in {UNSET, SET_BADLY})


def after_setting(row: Mapping[str, Any], *, now: int, well: bool) -> dict[str, Any]:
    """The limb after an attempt to set it: well within a day, ``set``; well later, or after a bad setting,
    ``set_late``; badly, ``set_badly``. The day it was taken, which both mendings count from, never moves."""
    injury = INJURIES[_s(row.get("kind"))]
    at = int(row.get("taken") or 0)
    if not well:
        return {**row, "set_state": SET_BADLY}
    soon = row.get("set_state") == UNSET and now - at <= SET_WITHIN
    return {**row, "set_state": SET if soon else SET_LATE, "mends": at + (injury.soon if soon else injury.late) * DAY}


def rested(rows: Sequence[Mapping[str, Any]], *, began: int) -> list[dict[str, Any]]:
    """The rows after a full rest begun at ``began``: a concussion rested before the first midnight after it mends in
    three days."""
    return [{**row, "mends": min(int(row.get("mends") or 0), int(row.get("taken") or 0) + CONCUSSION_RESTED)}
            if row.get("kind") == CONCUSSION and began < (int(row.get("taken") or 0) // DAY + 1) * DAY else dict(row)
            for row in rows]


def next_mending(rows: Iterable[Any]) -> list[int]:
    return [int(row.get("mends") or 0) for row in held(rows)]


def mended(simulation: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], now: int
           ) -> tuple[list[dict[str, Any]], list[tuple[str, str]]]:
    """The rows with every injury past its mending closed, and what closed as ``(kind, crooked limb or "")``: at Harsh a
    limb left unset, or set badly, mends crooked (Q-511)."""
    kept: list[dict[str, Any]] = []
    closed: list[tuple[str, str]] = []
    for row in rows:
        injury = INJURIES.get(_s(row.get("kind")))
        if injury is None or now < int(row.get("mends") or 0):
            kept.append(dict(row))
            continue
        crooked = bool(injury.crooked) and strength(simulation) >= HARSH and row.get("set_state") in {UNSET, SET_BADLY}
        closed.append((injury.kind, injury.limb if crooked else ""))
    for kind, limb in closed:
        if limb and not any(row.get("kind") == CROOKED and row.get("limb") == limb for row in kept):
            kept.append({"kind": CROOKED, "limb": limb, "penalties": dict(INJURIES[kind].crooked)})
    return kept, closed


def scarred(rows: Sequence[Mapping[str, Any]], source: str) -> list[dict[str, Any]]:
    """The rows with one more scar (Q-538): one row, a count to nine, its last three sources."""
    row = next((row for row in rows if row.get("kind") == SCARRED), {})
    scar = {"kind": SCARRED, "count": min(MOST_SCARS, int(row.get("count") or 0) + 1),
            "sources": [*_l(row.get("sources")), source][-SCAR_SOURCES:]}
    return [*(dict(other) for other in rows if other.get("kind") != SCARRED), scar]


# -- a wound's lifecycle (Q-492) ----------------------------------------------------------------------------------------
def wound(actor_id: str, *, source: str, fight: str, at: int) -> dict[str, Any]:
    """What a wound taken now also carries: who and what it came from, when, and what has been done about it."""
    return {"id": f"{source}|{fight}|{actor_id}", "since": at, "dressed": False, "infection_checked": False}


def open_wound(row: Any) -> bool:
    """Whether a row is a wound the body still has: one a rest closed only waits for its roll."""
    return _d(row).get("kind") == WOUNDED and _d(row).get("closed") is None


def festers_at(row: Mapping[str, Any]) -> int | None:
    """When an undressed, unchecked wound makes its one infection roll; ``None`` for one that never will."""
    since = row.get("since")
    if row.get("kind") != WOUNDED or not isinstance(since, int) or isinstance(since, bool) \
            or row.get("dressed") is True or row.get("infection_checked") is True:
        return None
    return since + FESTERS_AFTER


def turns(simulation: Mapping[str, Any], actor_id: str, row: Mapping[str, Any]) -> bool:
    chance = INFECTION_CHANCE.get(strength(simulation), 0)
    return chance > 0 and deterministic_roll(f"wound_infection|{actor_id}|{_s(row.get('id'))}", 1, 100) <= chance


def a_rest_less(row: Mapping[str, Any], *, at: int) -> dict[str, Any] | None:
    """A wound a night's rest nearer healing at ``at``: ``None`` once it is healed, or closed with its roll still due
    (section 4: a wound can't heal past its roll inside one act)."""
    if not open_wound(row):
        return dict(row)
    left = int(row.get("rests_left") or 2) - 1
    if left > 0:
        return {**row, "rests_left": left}
    return {**row, "rests_left": 0, "closed": at} if festers_at(row) is not None else None


__all__ = ["BEATEN", "BROKEN_ARM", "BROKEN_LEG", "CONCUSSION", "CRACKED_RIBS", "CROOKED", "CRUSHED", "FALLEN", "INJURIES",
           "Injury", "SCARRED", "SET", "SET_BADLY", "SET_LATE", "TWO_HANDED", "UNSET", "WALKS_AT", "WOUNDED",
           "a_rest_less", "after_setting", "broken_leg", "can_be_set", "festers_at", "held", "mended", "next_mending",
           "open_wound", "rested", "roll", "scarred", "strength", "taken", "turns", "wound"]
