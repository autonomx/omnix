"""The ``social`` part of the simulation (docs/rpg/design/social-life.md, section 11): written by its changes alone.

- ``ties``: a row for two people only once something moved how they feel or made one of the *kept* ways they know each
  other, keyed ``"<lower id>|<higher id>"``: ``{"pair": [lower, higher], "kept": {word: day}, "sides": {npc id:
  {"warmth", "start", "why", "day"}}, "last": day}``. A side with no entry is where it started. The row goes when both
  sides are back where they started and it keeps no word. At most ``TIES_MOST`` in all and ``PERSON_TIES_MOST`` a
  person; a change that needs room names the row it ``replaces``.
- ``today``: the day's meetings (step 2).
- ``heard``: the private things each person has seen or been told (step 3); the hero's apart in ``hero_heard``.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

TIES = "ties"
TODAY = "today"
HEARD = "heard"
HERO_HEARD = "hero_heard"
TIES_MOST = 200
PERSON_TIES_MOST = 8
KEPT = ("teaching", "business", "outside_the_law")
WARMTH_MOST = 3


class SocialRefused(ValueError):
    """A change the part can't take."""


def key(one: str, other: str) -> str:
    low, high = sorted((one, other))
    return f"{low}|{high}"


def part_of(raw: Any) -> dict[str, Any]:
    raw = _d(raw)
    return {TIES: {_s(name): dict(_d(row)) for name, row in _d(raw.get(TIES)).items()},
            TODAY: dict(_d(raw.get(TODAY))),
            HEARD: {_s(name): [dict(_d(row)) for row in _l(rows)] for name, rows in _d(raw.get(HEARD)).items()},
            HERO_HEARD: [dict(_d(row)) for row in _l(raw.get(HERO_HEARD))]}


def rows_of(ties: Mapping[str, Any], npc_id: str) -> list[str]:
    return [name for name, row in ties.items() if npc_id in _l(_d(row).get("pair"))]


def _settled(row: Mapping[str, Any]) -> bool:
    """Both sides back where they started, and no word kept."""
    sides = _d(row.get("sides"))
    return not _d(row.get("kept")) and all(int(_d(side).get("warmth") or 0) == int(_d(side).get("start") or 0)
                                           for side in sides.values())


def _tie(ties: dict[str, dict[str, Any]], change: Any) -> dict[str, dict[str, Any]]:
    one, other = change.npc_id, change.other_id
    if one == other:
        raise SocialRefused("a tie is between two people")
    name = key(one, other)
    out = dict(ties)
    if change.replaces:
        if change.replaces not in out or change.replaces == name:
            raise SocialRefused(f"no tie to make room from: {change.replaces}")
        del out[change.replaces]
    row = dict(out.get(name) or {"pair": sorted((one, other)), "kept": {}, "sides": {}})
    if name not in out:
        if len(out) >= TIES_MOST or any(len(rows_of(out, npc)) >= PERSON_TIES_MOST for npc in (one, other)):
            raise SocialRefused("no room for another tie")
    kept = dict(_d(row.get("kept")))
    if change.kept:
        if change.kept not in KEPT:
            raise SocialRefused(f"not a kept word: {change.kept}")
        kept[change.kept] = change.day
    if change.unkept:
        kept.pop(change.unkept, None)
    sides = {npc: dict(_d(side)) for npc, side in _d(row.get("sides")).items()}
    if change.warmth is not None:
        before = _d(sides.get(one))
        start = int(before.get("start")) if "start" in before else change.start
        sides[one] = {"warmth": change.warmth, "start": start, "why": change.why, "day": change.day}
    renewed = change.kept or (change.warmth is not None and change.why != "faded")  # fading renews nothing
    row.update({"kept": kept, "sides": sides,
                "last": max(int(row.get("last") or 0), change.day) if renewed else int(row.get("last") or 0)})
    if _settled(row):
        out.pop(name, None)
    else:
        out[name] = row
    return out


def apply(part: Any, change: Any) -> dict[str, Any]:
    from app.apps.rpg.foundation.state.changes import TieMoved

    out = part_of(part)
    if isinstance(change, TieMoved):
        out[TIES] = _tie(out[TIES], change)
    else:
        raise SocialRefused(f"not a social change: {type(change).__name__}")
    return out


__all__ = ["HEARD", "HERO_HEARD", "KEPT", "PERSON_TIES_MOST", "TIES", "TIES_MOST", "TODAY", "WARMTH_MOST",
           "SocialRefused", "apply", "key", "part_of", "rows_of"]
