"""What an ended trouble leaves behind (docs/rpg/design/life-stories.md, section 4, *What an ended trouble leaves*).
Pure.

A trouble that was answered simply went away, so nothing ever followed from how it was answered. Now it may leave
another one, by a seeded roll (``LEAVES_IN``), for anybody:

| It was | How it ended | It may leave |
|---|---|---|
| a debt, or a sum short | a friend's help covered it | a debt to that friend, of the same sum |
| a debt | they raised it, or were asked for it and paid | them short, of half the sum |
| a sum short | they raised it | part of it borrowed: a debt to a neighbour, of half the sum |
| a debt | nobody paid, and it was written off | a quarrel: whoever was owed, with them |

One that the hero's own coin ended leaves nothing, nor does a debt forgiven, or one no longer needed because the road is
better. What is left names the trouble it came from as its cause (``after``: how many before it, at most
``LEAVES_MOST``), and falls to nobody who has an open trouble already. Nobody rests before they answer one
(``choose``): it is the last thing going on, not a new one.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange, TroubleBegan
from app.apps.rpg.rules.life_stories import causes
from app.apps.rpg.rules.undertakings import figures as F
from app.apps.rpg.rules.undertakings import troubles as T

AFTER = "after"


def left_over(trouble: Mapping[str, Any]) -> bool:
    """Whether another trouble left this one behind it."""
    return _d(trouble.get("cause")).get("from") == AFTER


def _plan(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> tuple[str, str]:
    """The plan that settled it: its kind and who led it, or two empty strings."""
    from app.apps.rpg.rules.life_stories.events import leader_of, undertaking_of

    cause = _d(_d(trouble.get("settled")).get("cause"))
    if cause.get("kind") != causes.PLAN:
        return "", ""
    row = undertaking_of(simulation, _s(cause.get("id")))
    return _s(row.get("kind")), leader_of(row)


def _neighbour(simulation: Mapping[str, Any], npc_id: str, near: Sequence[str]) -> str:
    """Whom they would borrow from: whoever of their town they are fondest of, ties by id."""
    from app.apps.rpg.rules.social import ties

    asked = [one for one in near if one != npc_id]
    return min(asked, key=lambda one: (-ties.warmth(simulation, npc_id, one), one)) if asked else ""


def left_by(simulation: Mapping[str, Any], trouble: Mapping[str, Any], near: Sequence[str]) -> dict[str, Any]:
    """What this ended trouble would leave: ``{"who", "kind", "about", "sum"}``, or {}. ``near`` are those of the
    person's town whom it may fall to."""
    who, kind, about = _s(trouble.get("who")), _s(trouble.get("kind")), _s(trouble.get("about"))
    how, total = _s(_d(trouble.get("settled")).get("how")), int(trouble.get("sum") or 0)
    if kind == "owes" and how == "lapsed" and about in near:
        return {"who": about, "kind": "quarrel", "about": who, "sum": 0}
    if kind not in ("owes", "short") or how != "paid" or total <= 0:
        return {}
    plan, leader = _plan(simulation, trouble)
    half = max(1, total // 2)
    if plan == "help" and leader in near:
        return {"who": who, "kind": "owes", "about": leader, "sum": total}
    if kind == "owes" and plan in ("raise_coin", "collect"):
        return {"who": who, "kind": "short", "about": "", "sum": half}
    if kind == "short" and plan == "raise_coin" and (lender := _neighbour(simulation, who, near)):
        return {"who": who, "kind": "owes", "about": lender, "sum": half}
    return {}


def ended_lately(simulation: Mapping[str, Any], day: int) -> dict[str, dict[str, Any]]:
    """The troubles that ended today or the day before, by id."""
    return {key: row for key, row in sorted(T.troubles(simulation).items())
            if row.get("state") != "open" and int(_d(row.get("settled")).get("day") or 0) in (day - 1, day)}


def left_day(simulation: Mapping[str, Any], day: int, *, people: Mapping[str, Sequence[str]], may: set[str]
             ) -> list[StateChange]:
    """What the troubles that ended since the day before leave. ``people`` are each town's residents, ``may`` those a
    trouble may fall to."""
    from app.apps.rpg.foundation.state.undertakings_book import TROUBLES_OPEN
    from app.apps.rpg.rules.life_stories import switch

    if not (switch.on() and switch.LEAVES):
        return []
    record = T.troubles(simulation)
    left = {_s(_d(row.get("cause")).get("trouble")) for row in record.values()}
    busy, room = {_s(row.get("who")) for row in T.open_of(simulation)}, TROUBLES_OPEN - len(T.open_of(simulation))
    towns = {npc: town for town, those in people.items() for npc in those}
    out: list[StateChange] = []
    for trouble_id, row in ended_lately(simulation, day).items():
        ended, after = _d(row.get("settled")), int(_d(row.get("cause")).get(AFTER) or 0)
        if trouble_id in left or after >= F.LEAVES_MOST or len(out) >= room:
            continue
        who = _s(row.get("who"))
        near = [npc for npc in people.get(towns.get(who, "")) or () if npc in may]
        rng = rng_for(T._seed(simulation), int(ended.get("day") or 0), "undertakings:leaves",
                      stable_sub_index(trouble_id))
        made = left_by(simulation, row, near) if rng.randrange(100) < F.LEAVES_IN else {}
        if not made or made["who"] not in near or made["who"] in busy:
            continue
        busy.add(made["who"])
        cause = {"from": AFTER, "trouble": trouble_id, AFTER: after + 1}
        if _d(ended.get("cause")).get("kind") == causes.PLAN:
            cause["undertaking"] = _s(_d(ended.get("cause")).get("id"))
        out.append(TroubleBegan(trouble={"id": f"trouble:{day}:{made['who']}:{AFTER}:{len(out)}", **made, "cause": cause,
                                         "since": day}))
    return out


__all__ = ["AFTER", "ended_lately", "left_by", "left_over", "left_day"]
