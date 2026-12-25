"""The ``conduct`` part (docs/rpg/design/conduct-and-character.md, sections 3 and 8): what the hero's own deeds say of
them, on four scales. Written by ``ConductMoved`` alone, through the reducer; the arithmetic is here, so that the same
deeds always give the same words. Pure.

- ``scales``: each scale's value in tenths, -1000 to 1000 (the good end is above 0);
- ``words``: the word that holds on each scale, as its level: 1 to 3 on the good side, -1 to -3 on the other;
- ``acts``: by scale and side (``up``, ``down``), the three weightiest acts: kind, whom, day, place, what it weighed;
- ``today``: the day, what has counted today by kind, and how far each scale has moved each way;
- ``attacked``: whom the hero struck or threatened first, and on which day, until their yielding is settled;
- ``taken``: the hero's forty newest thefts by id: how much honesty each took, and how much hasn't been given back;
- ``confessed``: the last day turning oneself in counted; ``since``: the day this began to count.

**No model is ever told any of it** (section 4): not a speaker, not the narrator, not the game master.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

MERCY, HONESTY, GENEROSITY, LOYALTY = "mercy", "honesty", "generosity", "loyalty"
SCALES = (MERCY, HONESTY, GENEROSITY, LOYALTY)
# Each scale's words, from the mildest: the good end's, then the other's.
WORDS: dict[str, tuple[tuple[str, str, str], tuple[str, str, str]]] = {
    MERCY: (("Inclined to mercy", "Merciful", "Merciful to a fault"), ("Hard-handed", "Cruel", "Pitiless")),
    HONESTY: (("Plain-dealing", "Honest", "Honest to a fault"), ("Shifty", "Deceitful", "False to the bone")),
    GENEROSITY: (("Open-handed", "Generous", "Gives all they have"),
                 ("Close-fisted", "Grasping", "Takes whatever they can")),
    LOYALTY: (("Dependable", "Loyal", "Loyal to the end"), ("Unreliable", "Faithless", "Betrays anyone")),
}
MOST = 1000  # tenths: 100
GAINED = (150, 400, 700)  # where a word comes
LOST = 50  # how far below that it goes again
SMALL, PLAIN, GRAVE = 20, 50, 120
SMALL_MOST = 300  # how far a small act can carry a scale on its own side
DAY_MOST = 150  # how far a scale moves in a day, each way
ACTS_KEPT = 3
THEFTS_KEPT = 40

# What each kind of deed weighs, by scale (the table of section 3). A kind is a row, whoever it was done to.
KILLED_YIELDED, GAVE_BACK, STOLE, CONFESSED = "killed_yielded", "gave_back", "stole", "confessed"
WEIGHTS: dict[str, dict[str, int]] = {
    "attacked": {MERCY: -PLAIN},
    KILLED_YIELDED: {MERCY: -GRAVE},
    "let_go": {MERCY: PLAIN},
    "walked_on": {MERCY: SMALL},
    "threatened": {MERCY: -SMALL},
    "brought_in": {MERCY: SMALL},
    "deceived": {HONESTY: -PLAIN},
    "lied": {HONESTY: -PLAIN},
    "bribed": {HONESTY: -SMALL},
    STOLE: {HONESTY: -SMALL, GENEROSITY: -PLAIN},
    "tried_to_steal": {HONESTY: -SMALL},
    "stole_from_poor": {MERCY: -PLAIN},
    "set_fire": {MERCY: -PLAIN},
    GAVE_BACK: {HONESTY: SMALL},  # at most: the share of what that theft took (``taken``)
    CONFESSED: {HONESTY: PLAIN},
    "gift": {GENEROSITY: SMALL},
    "great_gift": {GENEROSITY: PLAIN},
    "kept_promise": {HONESTY: PLAIN, LOYALTY: PLAIN},
    "broke_promise": {HONESTY: -PLAIN, LOYALTY: -PLAIN},
    "companion_story": {LOYALTY: PLAIN},
    "informed": {LOYALTY: -PLAIN},
}
OUTSIDE_LIMITS = frozenset({KILLED_YIELDED})  # it always counts in full (section 3)


class ConductRefused(ValueError):
    """A change the part refuses; the reducer turns it into ``ChangeRejected``."""


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def part_of(raw: Any) -> dict[str, Any]:
    """The part, whole, whatever is kept of it."""
    part = _d(raw)
    today = _d(part.get("today"))
    acts = _d(part.get("acts"))
    return {
        "scales": {scale: _int(_d(part.get("scales")).get(scale)) for scale in SCALES},
        "words": {scale: _int(_d(part.get("words")).get(scale)) for scale in SCALES},
        "acts": {scale: {side: [dict(_d(row)) for row in _l(_d(acts.get(scale)).get(side))] for side in ("up", "down")}
                 for scale in SCALES},
        "today": {"day": _int(today.get("day")), "kinds": dict(_d(today.get("kinds"))),
                  "moved": {scale: {side: _int(_d(_d(today.get("moved")).get(scale)).get(side))
                                    for side in ("up", "down")} for scale in SCALES}},
        "attacked": {_s(npc): _int(day) for npc, day in _d(part.get("attacked")).items()},
        "taken": {_s(act): dict(_d(row)) for act, row in _d(part.get("taken")).items()},
        "confessed": part.get("confessed") if isinstance(part.get("confessed"), int) else None,
        "since": _int(part.get("since")),
    }


def level(value: int, held: int) -> int:
    """The word that holds at ``value``, as a level, when ``held`` held before: one comes at 15, 40 and 70, and goes
    again 5 below where it came."""
    side = 1 if value > 0 else -1
    size = abs(value)
    reached = sum(1 for mark in GAINED if size >= mark)
    kept = held * side if held * side > 0 else 0
    while kept > reached and size <= GAINED[kept - 1] - LOST:
        kept -= 1
    return side * max(kept, reached)


def word(scale: str, held: int) -> str:
    """A level's word on ``scale`` ("" in the middle)."""
    return "" if not held else WORDS[scale][0 if held > 0 else 1][abs(held) - 1]


def step(value: int, weight: int, *, small: bool, moved: int, limited: bool = True) -> int:
    """How far an act of ``weight`` moves a scale standing at ``value`` (section 3, the exact rules): less the further
    out, a small act only so far on its own side, and no more than the day allows (``moved`` of it already used)."""
    side = 1 if weight > 0 else -1
    along = value * side  # above 0: outward from here
    size = abs(weight)
    far = size * (MOST - along) // MOST if along >= 0 else size
    if small:
        far = max(0, min(far, SMALL_MOST - along))
    if limited:
        far = max(0, min(far, DAY_MOST - moved))
    return side * min(far, MOST - along)


def _keep(rows: list[dict[str, Any]], row: dict[str, Any]) -> list[dict[str, Any]]:
    """The three weightiest, of equals the newest, weightiest first."""
    return sorted([row, *rows], key=lambda one: -_int(one.get("weight")))[:ACTS_KEPT]


def apply(raw: Any, change: Any) -> dict[str, Any]:
    """The part after a ``ConductMoved``."""
    part = part_of(raw)
    today = part["today"]
    if today["day"] != change.day:
        today = part["today"] = {"day": change.day, "kinds": {},
                                 "moved": {scale: {"up": 0, "down": 0} for scale in SCALES}}
    for deed in change.deeds:
        if deed.kind not in WEIGHTS:
            raise ConductRefused(f"no such deed: {deed.kind}")
        _count(part, deed, change.day)
    for npc_id in change.attacked:
        part["attacked"].setdefault(npc_id, change.day)
    for npc_id in change.settled:
        part["attacked"].pop(npc_id, None)
    part["words"] = {scale: level(part["scales"][scale], part["words"][scale]) for scale in SCALES}
    if part["confessed"] is None:
        del part["confessed"]
    return part


def _count(part: dict[str, Any], deed: Any, day: int) -> None:
    weights = dict(WEIGHTS[deed.kind])
    limited = deed.kind not in OUTSIDE_LIMITS
    if deed.kind == GAVE_BACK:  # the same share of what the theft took as the things are of what was taken
        theft = part["taken"].get(deed.act_id)
        weights[HONESTY] = min(_int(theft.get("took")) * deed.share // 1000, _int(theft.get("left"))) if theft else 0
        if not weights[HONESTY]:
            return
        theft["left"] = _int(theft.get("left")) - weights[HONESTY]
    kinds = part["today"]["kinds"]
    before = _int(kinds.get(deed.kind))
    kinds[deed.kind] = before + 1
    if deed.kind == CONFESSED:
        part["confessed"] = day
    if limited and before:  # half the second time, then not at all until tomorrow
        weights = {scale: (abs(weight) // 2 if before == 1 else 0) * (1 if weight > 0 else -1)
                   for scale, weight in weights.items()}
    for scale, weight in weights.items():
        if not weight:
            continue
        side = "up" if weight > 0 else "down"
        used = part["today"]["moved"][scale]
        small = abs(WEIGHTS[deed.kind][scale]) == SMALL
        far = step(part["scales"][scale], weight, small=small, moved=used[side], limited=limited)
        part["scales"][scale] += far
        if limited:
            used[side] += abs(far)
        part["acts"][scale][side] = _keep(part["acts"][scale][side], {
            "kind": deed.kind, "whom": deed.target, "day": day, "place": deed.place, "weight": abs(weight)})
        if deed.kind == STOLE and scale == HONESTY and deed.act_id and far:
            taken = part["taken"]
            taken.pop(deed.act_id, None)
            taken[deed.act_id] = {"took": abs(far), "left": abs(far), "day": day}
            while len(taken) > THEFTS_KEPT:  # the oldest go; of one day's, by their ids
                taken.pop(min(taken, key=lambda act: (_int(taken[act].get("day")), act)))


__all__ = ["ACTS_KEPT", "CONFESSED", "ConductRefused", "GAVE_BACK", "KILLED_YIELDED", "SCALES", "STOLE", "WEIGHTS",
           "WORDS", "apply", "level", "part_of", "step", "word"]
