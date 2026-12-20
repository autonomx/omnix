"""The ``jobs`` part's reductions (docs/rpg/design/undertakings.md, section 3), called only by the reducer.

Only a change of someone's work is stored, one row a person, written by one change, ``WorkChanged``: whether a stall
opens or closes or somebody is taken on or let go. A row is ``{"what", "where", "for", "hours", "since",
"undertaking", "replaces", "left"}``; no row is the work the world wrote. ``apply`` takes the part as it is and returns
it after the change; a row the part can't take (an unknown kind of work, hours that aren't a span of the day, a part
already full) raises ``JobsRefused``, which the reducer turns into ``ChangeRejected``.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

from .changes import WorkChanged

# The closed list of new work (``rules/occupation.JOB_NAMES`` names each): a stall of one's own, a hand taken on, or
# none (the work hours are gone until they find something).
WORK_KINDS = ("stall", "hand", "none")
CAP = 150
LEFT_KEPT = 3
PARTED = ("well", "badly")


class JobsRefused(ValueError):
    """A change of work the part can't take."""


def _row(raw: Mapping[str, Any]) -> dict[str, Any]:
    what = _s(raw.get("what"))
    if what not in WORK_KINDS:
        raise JobsRefused(f"no such work: {what or '?'}")
    hours = _l(raw.get("hours"))
    if what != "none":
        if len(hours) != 2 or not all(isinstance(hour, int) and not isinstance(hour, bool) for hour in hours) \
                or not (0 <= hours[0] <= 23 and 1 <= hours[1] <= 24) or hours[0] == hours[1] % 24:
            raise JobsRefused("a job's hours are a span of the day")
        if not _s(raw.get("where")):
            raise JobsRefused("a job is at a place")
    left = [_d(item) for item in _l(raw.get("left"))]
    if len(left) > LEFT_KEPT or any(_s(item.get("how")) not in PARTED for item in left):
        raise JobsRefused("the last three places left, each parted well or badly")
    replaces = _l(raw.get("replaces"))
    return {"what": what, "where": _s(raw.get("where")), "for": _s(raw.get("for")),
            "hours": [int(hour) for hour in hours] if what != "none" else [],
            "since": int(raw.get("since") or 0), "undertaking": _s(raw.get("undertaking")),
            "replaces": [int(hour) for hour in replaces] if len(replaces) == 2 else [],
            "left": [{"where": _s(item.get("where")), "for": _s(item.get("for")), "day": int(item.get("day") or 0),
                      "how": _s(item.get("how"))} for item in left]}


def apply(part: Mapping[str, Any], change: WorkChanged) -> dict[str, Any]:
    held = {_s(npc): dict(_d(row)) for npc, row in _d(part).items()}
    if change.row is None:  # back at the work the world wrote, and parted badly with nobody
        held.pop(change.npc_id, None)
        return held
    if change.npc_id not in held and len(held) >= CAP:
        raise JobsRefused("the record of work is full")
    held[change.npc_id] = _row(change.row)
    return held


__all__ = ["CAP", "JobsRefused", "LEFT_KEPT", "PARTED", "WORK_KINDS", "apply"]
