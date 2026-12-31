"""What the members of an undertaking hold against the hero (docs/rpg/design/undertakings.md, section 10). Pure.

- **A doubt always has a reason someone could have**: what it is, the committed event it points to (``event``), who saw
  it. How suspicious a member is, is their doubts added up (``held``), never a meter that drifts.
- **Members talk.** At the day's turn-over each doubt passes to a member who hasn't it yet and was awake in one place
  with its holder at one of ``PASS_HOURS`` the day before, with the first as its ``source``.
- **Then they act**, by what they hold, one step further a day at most (``DOUBT_LEVELS``): they ask about the hero
  (the sign: the card says so), give a false day, and, the leader only, exclude them and call the whole of it off.
  Each step comes after the one before it on an earlier day, so the hero always has a sign and a turn before anything
  lands: the rule of warning. The book refuses anything else.
- **A doubt can be answered** (``rules/undertakings/moves.answer``): the hero's account, a friend's word.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    DoubtActed,
    DoubtRaised,
    HeroPartChanged,
    StateChange,
    UndertakingSettled,
)
from app.apps.rpg.rules import routines, undertaking_figures as F
from app.apps.rpg.foundation.state.undertakings_book import live

DAY = 1440
ACTS = ("asked", "false_day", "excluded", "called_off")


def members(row: Mapping[str, Any]) -> list[str]:
    return [_s(_d(member).get("npc_id")) for member in _l(row.get("members")) if _d(member).get("in") is not False]


def leader(row: Mapping[str, Any]) -> str:
    found = [_s(_d(member).get("npc_id")) for member in _l(row.get("members"))
             if _d(member).get("in") is not False and _s(_d(member).get("role")) == "leader"]
    return found[0] if found else ""


def _mine(row: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    return _d(_d(row.get("doubts")).get(npc_id))


def unanswered(row: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    return [dict(_d(one)) for one in _l(_mine(row, npc_id).get("held")) if not _d(one).get("answered")]


def held(row: Mapping[str, Any], npc_id: str) -> int:
    """What a member holds against the hero: their unanswered doubts' weight, added up."""
    return sum(int(one.get("weight") or 0) for one in unanswered(row, npc_id))


def level(row: Mapping[str, Any], npc_id: str) -> int:
    """How far they have acted on it: 0 not at all, then one of ``ACTS`` by its place."""
    return int(_d(_mine(row, npc_id).get("acted")).get("level") or 0)


def raised(row: Mapping[str, Any], npc_id: str, what: str, event: str, day: int, *, source: str = "",
           seen_by: Iterable[str] = ()) -> list[StateChange]:
    """A doubt for a member who is in it, of the weight its kind has; nothing for anyone else."""
    if npc_id not in members(row):
        return []
    return [DoubtRaised(undertaking_id=_s(row.get("id")), npc_id=npc_id, what=what, event=event, source=source,  # type: ignore[arg-type]
                        seen_by=tuple(sorted(set(seen_by))), weight=F.DOUBT_WEIGHTS[what], day=day)]


def raised_by(row: Mapping[str, Any], people: Iterable[str], what: str, event: str, day: int) -> list[StateChange]:
    """The same doubt for each member among ``people``, who all saw it."""
    saw = sorted(set(people) & set(members(row)))
    return [change for npc in saw for change in raised(row, npc, what, event, day, seen_by=saw)]


def false_when(row: Mapping[str, Any], npc_id: str) -> int | None:
    """The day a member who doubts the hero far enough tells them instead of the real one (section 8: a fact can be
    false), or None: they tell it as it is."""
    window = _d(row.get("window"))
    if level(row, npc_id) < 2 or not window:
        return None
    return int(window.get("from") or 0) + F.FALSE_DAYS * DAY


def asking(row: Mapping[str, Any]) -> list[str]:
    """The members who have asked about the hero: the sign the card shows."""
    return [npc for npc in members(row) if level(row, npc) >= 1]


def _met(simulation: Mapping[str, Any], one: str, other: str, day: int) -> bool:
    """Awake in one place at one of ``PASS_HOURS`` of ``day``."""
    from app.apps.rpg.rules.crime.notice import asleep

    world = _d(_sections.world_model_of(simulation))
    for hour in F.PASS_HOURS:
        minute = day * DAY + hour * 60
        where = routines.whereabouts(simulation, minute, since=minute)
        here, there = getattr(where.get(one), "location_id", ""), getattr(where.get(other), "location_id", "")
        if here and here == there and not asleep(world, one, minute) and not asleep(world, other, minute):
            return True
    return False


def passing(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[StateChange]:
    """Each doubt told on to a member who met its holder the day before and hasn't it yet."""
    out: list[StateChange] = []
    people = members(row)
    for holder in people:
        for doubt in unanswered(row, holder):
            event = _s(doubt.get("event"))
            for other in people:
                if other == holder or any(_s(one.get("event")) == event for one in
                                          map(_d, _l(_mine(row, other).get("held")))):
                    continue
                if _met(simulation, holder, other, day - 1):
                    out += raised(row, other, _s(doubt.get("what")), event, day, source=holder,
                                  seen_by=_l(doubt.get("seen_by")))
    return out


def acting(row: Mapping[str, Any], day: int) -> list[StateChange]:
    """Each member one step further, where what they hold reaches it and their last step was on an earlier day."""
    out: list[StateChange] = []
    undertaking_id = _s(row.get("id"))
    head = leader(row)
    for npc in members(row):
        step = level(row, npc) + 1
        acted = _d(_mine(row, npc).get("acted"))
        if step > len(ACTS) or held(row, npc) < F.DOUBT_LEVELS[step - 1] or (acted and int(acted.get("day") or 0) >= day):
            continue
        if step >= F.LEADER_ONLY_FROM and npc != head:
            continue
        out.append(DoubtActed(undertaking_id=undertaking_id, npc_id=npc, level=step, act=ACTS[step - 1], day=day))  # type: ignore[arg-type]
        part = _s(_d(row.get("hero")).get("part"))
        if ACTS[step - 1] == "excluded" and part in ("invited", "taking_part"):
            out.append(HeroPartChanged(undertaking_id=undertaking_id, part="excluded", by=npc, day=day))
        if ACTS[step - 1] == "called_off" and not row.get("end"):
            out.append(UndertakingSettled(undertaking_id=undertaking_id, result="stopped", cause={"doubt": npc},
                                          day=day))
    return out


def _with_doubts(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [row for _, row in sorted(live(simulation).items()) if row.get("doubts")]


def told_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The day's turn-over, first: what members told each other the day before (the rest cost nothing)."""
    return [change for row in _with_doubts(simulation) for change in passing(simulation, row, day)]


def acted_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """Then what they do about what they now hold."""
    return [change for row in _with_doubts(simulation) for change in acting(row, day)]


__all__ = ["ACTS", "acting", "asking", "acted_day", "false_when", "held", "leader", "level", "members",
           "passing", "raised", "raised_by", "told_day", "unanswered"]
