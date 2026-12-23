"""A settled life: what someone with a seat, or a part in a story still going, may do (docs/rpg/design/life-stories.md,
section 4). Pure.

Two groups lead one: whoever sits on a council or chairs it, for as long as they do (``seated``), and whoever an act of
a story thread has named, while that thread isn't over (``threads.kept_people``). They may owe, be short of coin, be
wronged, quarrel and miss someone, and may begin or be asked into the six plans that answer those (``MAY``), for a
trouble and never for a wish. Everyone else who is left out is left out as before: the two groups stay on
``people.never_picked``, and this says who of them only that keeps out (``may_live``).

Asked at four moments: an ordinary trouble falls (``troubles.ordinary``), they choose a plan (``choose``), somebody
asks them into one (``never_picked``, and ``steps.take`` when a meeting settled long ago comes about), and at the start
of a day for whoever has come to lead one in the middle of something (``begun_day``).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import MemberChanged, StateChange, StepTaken, UndertakingSettled
from app.apps.rpg.rules.life_stories.switch import on

MAY = ("collect", "help", "investigate", "make_peace", "raise_coin", "search")
ORDINARY = ("owes", "short")  # what of ordinary life's troubles may fall to them
CAUSE = "settled_life"  # why a plan of theirs was dropped


def seated(simulation: Mapping[str, Any]) -> set[str]:
    """Whoever sits on a council or chairs it, or acts for someone who does."""
    from app.apps.rpg.rules.politics import state as politics
    from app.apps.rpg.rules.politics.sitting import SEAT_KINDS

    return {politics.acting(_d(office)) for polity in politics.polities(simulation).values()
            for office in _d(_d(polity).get("offices")).values() if _s(_d(office).get("kind")) in SEAT_KINDS} - {""}


def settled_lives(simulation: Mapping[str, Any]) -> set[str]:
    """Everyone in either group, whatever else may keep them out."""
    from app.apps.rpg.rules.arc import threads

    return (seated(simulation) | threads.kept_people(simulation)) - {"", "hero"}


def may_live(simulation: Mapping[str, Any]) -> set[str]:
    """Those of them nothing else keeps out: they have the short list."""
    from app.apps.rpg.rules.undertakings.people import otherwise_kept

    return settled_lives(simulation) - otherwise_kept(simulation, lawless=False) if on() else set()


def allows(undertaking: Mapping[str, Any]) -> bool:
    """Whether a plan is one of the six, begun for a trouble."""
    why = _d(undertaking.get("why"))
    return (_s(undertaking.get("kind")) in MAY and bool(_s(why.get("trouble")))
            and not _s(why.get("aspiration")) and not _s(why.get("life")))


def _called_off(undertaking: Mapping[str, Any], npc_id: str, minute: int) -> list[StateChange]:
    """The steps they were still to do, and a meeting to ask them in: none comes about."""
    return [StepTaken(undertaking_id=_s(undertaking.get("id")), step_id=_s(step.get("step")), state="failed",
                      minute=minute)
            for step in map(_d, _l(undertaking.get("steps"))) if _s(step.get("state")) in ("planned", "missed")
            and (_s(step.get("who")) == npc_id or (_s(step.get("does")) == "recruit" and _s(step.get("with")) == npc_id))]


def begun_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """What those who came to lead a settled life were in the middle of: a plan of theirs that isn't one of the six is
    dropped, somebody else's they leave. Asked first in the day, before coin is raised or anything is settled. One
    already done runs out its days."""
    if not on():
        return []
    from app.apps.rpg.rules.undertakings import steps as S

    now = settled_lives(simulation)
    out: list[StateChange] = []
    for undertaking_id, row in S.live(simulation).items():
        if row.get("end") or allows(row):
            continue
        members = [_d(one) for one in _l(row.get("members")) if _d(one).get("in") is not False]
        leader = next((_s(one.get("npc_id")) for one in members if _s(one.get("role")) == "leader"), "")
        if leader in now:
            out.append(UndertakingSettled(undertaking_id=undertaking_id, result="dropped", cause={CAUSE: leader},
                                          day=day))
            continue
        if _s(row.get("kind")) in MAY:  # one of the six, begun for its leader's wish: anyone may still have a part
            continue
        named = {_s(one.get("npc_id")): _s(one.get("role")) for one in members}
        asked = {_s(_d(step).get("with")) for step in _l(row.get("steps")) if _s(_d(step).get("does")) == "recruit"}
        for npc_id in sorted((set(named) | asked) & now):
            out += _called_off(row, npc_id, day * 1440)
            if npc_id in named:
                out.append(MemberChanged(undertaking_id=undertaking_id, npc_id=npc_id, role=named[npc_id],
                                         joined=False, day=day))
    return out


__all__ = ["CAUSE", "MAY", "ORDINARY", "allows", "begun_day", "may_live", "seated", "settled_lives"]
