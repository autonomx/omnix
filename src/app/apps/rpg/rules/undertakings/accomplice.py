"""``accomplice``: the hero helping somebody else's crime (docs/rpg/design/undertakings.md, section 11; Q-692). Pure.

Helping is an offence, one step less severe than the act helped (``crime/record.SEVERITY``). It needs both: the hero
**knew** what it was for (``what`` learned on or before the day of the deed), and what they did was one of its steps,
being there when it was done, or a share of what it took. Buying a man a rope without knowing is no offence.

**Having informed** clears what the hero did before they told the watch; and being there after it is what the watch
asked of them, since its part was to wait for it. A step done or a share taken after it is an offence again.

The offence is the hero's own act (``ActCommitted``, kind ``accomplice``), once for an undertaking, recorded when the
act it helped is done, or when a share is taken: noticed by whoever saw that act with the hero in it, and decided by
each as a report at their next step; else noticed by nobody, like any act of the hero's nobody saw. What the hero did
after the act is told to the watch is a piece of that act's case, and changes nothing here.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import ActCommitted, StateChange

DAY = 1440
KIND = "accomplice"
DEEDS = ("help", "there", "take_share", "take_bag")
REPORTED = frozenset({"report_later", "call", "arrest", "attack"})  # who would tell of the act tells of the hero in it
REPORT_AFTER = 60  # a report of the hero's part, at the noticer's next step: an hour on when the act gave no time


def _what_day(simulation: Mapping[str, Any], undertaking_id: str) -> int | None:
    """The first day the hero knew what it was."""
    from app.apps.rpg.rules.undertakings.finding import known_facts

    days = [int(row.get("day") or 0) for row in known_facts(simulation, undertaking_id)
            if _s(row.get("fact")) == "what" and _s(row.get("state")) != "contradicted"]
    return min(days) if days else None


def deeds(simulation: Mapping[str, Any], row: Mapping[str, Any], extra: Sequence[Mapping[str, Any]] = ()
          ) -> list[dict[str, Any]]:
    """What the hero did in a lawless one that makes them an accomplice, in the order they did it; ``extra``, what
    they do this turn, comes last."""
    from app.apps.rpg.rules.undertakings.finding import lawless

    if not lawless(row):
        return []
    did = [*(_d(one) for one in _l(_d(row.get("hero")).get("did"))), *(_d(one) for one in extra)]
    told = max((index for index, one in enumerate(did) if _s(one.get("move")) == "inform"), default=-1)
    knew = _what_day(simulation, _s(row.get("id")))
    out = []
    for index, one in enumerate(did):
        move = _s(one.get("move"))
        if move not in DEEDS or knew is None or knew > int(one.get("day") or 0):
            continue
        if index < told or (move == "there" and told >= 0):  # before telling the watch, or what it asked
            continue
        out.append(one)
    return out


def act_id_of(undertaking_id: str) -> str:
    return f"act:{undertaking_id}:hero"


def offence(simulation: Mapping[str, Any], row: Mapping[str, Any], *, act: Mapping[str, Any], minute: int,
            extra: Sequence[Mapping[str, Any]] = ()) -> list[StateChange]:
    """The hero's part in ``act`` (the other people's act, as committed), if they were an accomplice to it: their own
    ``ActCommitted``, once. ``extra``: a deed this same turn adds (a share being taken, with its day)."""
    from app.apps.rpg.foundation.state import law_book as LB
    from app.apps.rpg.rules.crime import law as L

    held = deeds(simulation, row, extra)
    if not held:
        return []
    act_id = act_id_of(_s(row.get("id")))
    law_id = _s(act.get("law_id"))
    if not law_id or LB.act(L.state(simulation), act_id):
        return []
    there = any(_s(one.get("move")) == "there" for one in held)
    seen = [_d(one) for one in _l(act.get("seen"))] if there else []
    decisions = [{"npc_id": _s(one.get("npc_id")),
                  "decision": "report_later" if _s(one.get("decision")) in REPORTED else "quiet",
                  "due": int(one.get("due") or minute + REPORT_AFTER)} for one in seen if _s(one.get("npc_id"))]
    from app.apps.rpg.rules.intrigue.marks import marked

    return [marked(simulation, ActCommitted(act_id=act_id, law_id=law_id, kind=KIND, place_id=_s(act.get("place_id")),
                         victim_id=_s(act.get("victim")), value=int(act.get("coins") or 0),
                         present=[one["npc_id"] for one in decisions], decisions=decisions,
                         band=_s(act.get("band")), outcome="done" if int(act.get("coins") or 0) else "failed",
                         day=minute // DAY, minute=minute))]


__all__ = ["DEEDS", "KIND", "act_id_of", "deeds", "offence"]
