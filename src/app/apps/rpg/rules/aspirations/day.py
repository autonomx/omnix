"""The aspirations' part of the day's turn-over (docs/rpg/design/npc-lives.md, sections 4, 5, 6 and 10). Pure.

It runs after social life's day that ended and before undertakings' (``world_tick._undertakings_day``): ``lessons_day``
counts the day's practice, levels and arrangements that end; ``lives_day`` then ends what the dead wanted
(``unfulfilled``), counts days at better work, says what is reached and what time alone settled, and takes up what
comes after. ``after_undertaking`` is undertakings' settling of one begun for an aspiration: a way that failed goes into
``tried``, and peace made is the wish reached. Nothing here waits on the People's ambitions setting but taking up a new
one: what is earned is never held back.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.foundation.state.changes import AspirationMoved, StateChange, UndertakingSettled
from app.apps.rpg.rules.aspirations import kinds as A
from app.apps.rpg.rules.aspirations import lessons as L
from app.apps.rpg.rules.aspirations import nature as N
from app.apps.rpg.rules.aspirations import trades as T
from app.apps.rpg.rules.aspirations import turns

DAY = 1440
WORKED_DAYS = 30
STALL_LOOKS_DAYS = 60  # a stall's second 30-day look passed (undertakings.md, section 5)
MORE_IN = 3  # one in three want something more once they get there


def moved(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], day: int, **fields: Any
          ) -> AspirationMoved:
    """A change to the person's row as it stands, with ``fields`` over it."""
    base = {"npc_id": npc_id, "id": _s(row.get("id")), "wants": _s(row.get("wants")), "of": dict(_d(row.get("of"))),
            "because": dict(_d(row.get("because"))), "state": _s(row.get("state")) or "pursued", "turn": "worked",
            "until": row.get("until"), "keep_past": A.keep_past(simulation, npc_id), "day": day}
    return AspirationMoved(**{**base, **fields})


def next_id(npc_id: str, row: Mapping[str, Any]) -> str:
    """A new aspiration's id: the person and the next number, never reused."""
    last = _s(row.get("id")).rsplit(":", 1)[-1]
    return f"aspiration:{npc_id}:{int(last) + 1 if last.isdigit() else 2}"


def rows(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(key): _d(row) for key, row in sorted(_d(_d(_sections.aspirations_of(simulation)).get(B.PEOPLE)).items())}


def lessons_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    return [*L.counted(simulation, day), *L.forgotten(simulation, day)]


def _at_work(simulation: Mapping[str, Any], npc_id: str, day: int) -> bool:
    """Whether they were at their job for at least half its hours on the day that ended (two looks, one needed)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.occupation import jobs_of

    row = _d(jobs_of(simulation).get(npc_id))
    start, end = (list(_l(row.get("hours"))) + [8, 17])[:2]
    if not row or int(end) <= int(start):
        return False
    looks = [(day - 1) * DAY + int(start) * 60 + 30, (day - 1) * DAY + int(end) * 60 - 30]
    there = [_s(getattr(routines.whereabouts(simulation, minute, since=minute).get(npc_id), "location_id", ""))
             == _s(row.get("where")) for minute in looks]
    return sum(there) * 2 >= len(there)


def reached(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], day: int) -> bool:
    from app.apps.rpg.rules.economy import ventures

    wants, of = _s(row.get("wants")), _d(row.get("of"))
    if wants == "learn_trade":
        return T.able(simulation, npc_id, _s(of.get("trade")))
    if wants == "better_work":
        return int(row.get("worked") or 0) >= WORKED_DAYS
    if wants == "own_place":
        stall = _d(ventures.stalls(simulation).get(npc_id))
        return bool(stall) and not stall.get("closed") and day - int(stall.get("opened") or day) >= STALL_LOOKS_DAYS
    if wants == "mastery":
        return T.master(simulation, npc_id, _s(of.get("trade")))
    if wants == "pass_it_on":
        trade = _s(of.get("trade"))
        taught = _d(_d(_sections.aspirations_of(simulation)).get(B.TRADES))
        return any(_s(_d(_d(mine).get(trade)).get("level")) in ("able", "master")
                   and _s(_d(_d(_d(mine).get(trade)).get("why")).get("teacher")) == npc_id for mine in taught.values())
    return False


def _after(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], day: int) -> list[StateChange]:
    """Once reached: two in three are content; the others want something more, when a new direction is due."""
    wants, of = _s(row.get("wants")), _d(row.get("of"))
    if N.roll(simulation, "more", f"{npc_id}|{_s(row.get('id'))}", day).randrange(MORE_IN) != 0:
        return []
    settlement = N.settlement_of(simulation, npc_id)
    from app.apps.rpg.rules.settings import ambitions

    if not ambitions(simulation) or not A.settlement_due(simulation, settlement, day):
        return []
    follow: list[tuple[str, dict[str, Any]]] = []
    if wants == "learn_trade":
        if not N.keeps_counter(simulation, npc_id):
            follow.append(("own_place", {}))
        follow.append(("mastery", {"trade": _s(of.get("trade"))}))
        follow.append(("better_work", {"way": "trade", "trade": _s(of.get("trade"))}))
    elif wants == "own_place":
        follow.append(("pass_it_on", {}))
    for kind, given in follow:
        settled = N.of_for(simulation, npc_id, kind, given, day)
        if settled:
            return [AspirationMoved(npc_id=npc_id, id=next_id(npc_id, row), wants=kind, of=settled,
                                    because={"after": _s(row.get("id"))}, turn="taken", cause={"reached": wants},
                                    settlement=settlement, keep_past=A.keep_past(simulation, npc_id), day=day)]
    return []


def lives_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.settled_life import settled_lives

    settled = settled_lives(simulation)
    out: list[StateChange] = []
    for npc_id, row in rows(simulation).items():
        state = _s(row.get("state"))
        if state in B.ENDED:
            continue
        if not K.alive(simulation, npc_id):  # whatever the cause, what they wanted ends unfulfilled
            out.append(moved(simulation, npc_id, row, day, state="unfulfilled", turn="unfulfilled",
                             cause={"died": True}, until=None))
            continue
        if npc_id in settled or "paused" in row:  # a settled life: it waits, its clocks with it (Q-996)
            if (npc_id in settled) != ("paused" in row):
                out.append(moved(simulation, npc_id, row, day, state=state,
                                 turn="paused" if npc_id in settled else "unpaused"))
            continue
        if state == "set_aside":
            if row.get("until") is not None and day >= int(row.get("until") or 0):
                out.append(moved(simulation, npc_id, row, day, state="pursued", turn="resumed", until=None,
                                 cause={"waited": True}))
            continue
        gone = turns.impossible(simulation, npc_id, row, day)
        if gone:
            out += gone
            continue
        if reached(simulation, npc_id, row, day):
            out.append(moved(simulation, npc_id, row, day, state="reached", turn="reached", cause={}))
            out += _after(simulation, npc_id, row, day)
            continue
        wants, of = _s(row.get("wants")), _d(row.get("of"))
        if wants == "make_peace" and all(ties.warmth(simulation, one, two) >= 0 for one, two in (
                (npc_id, _s(of.get("with"))), (_s(of.get("with")), npc_id))):
            # time alone brought both back: nobody says they made it up (section 2)
            out.append(moved(simulation, npc_id, row, day, state="given_up", turn="given_up", cause={"passed": True}))
            continue
        if wants == "be_forgiven" and not turns.unforgiven(simulation, npc_id, _s(of.get("with"))):
            # the wrong was let go, or answered some other way: nobody forgave them (step 5)
            out.append(moved(simulation, npc_id, row, day, state="given_up", turn="given_up", cause={"passed": True}))
            continue
        if wants == "better_work" and A.job_is_better(simulation, npc_id, of) and _at_work(simulation, npc_id, day):
            out.append(moved(simulation, npc_id, row, day, worked=int(row.get("worked") or 0) + 1))
    turned = {change.npc_id for change in out if isinstance(change, AspirationMoved)}
    return [*out, *(change for change in turns.events(simulation, day) if change.npc_id not in turned)]


def after_undertaking(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], changes: list[StateChange],
                      day: int) -> list[StateChange]:
    """An undertaking for an aspiration settled: a failed way goes into ``tried``; peace made reaches it. That
    they were refused, or that it worked, is a step of the wish (life-stories-next.md, section 3)."""
    from app.apps.rpg.rules.aspirations.wish_steps import refused, stepped

    why = _d(undertaking.get("why"))
    aspiration = _s(why.get("aspiration"))
    settled = next((change for change in changes if isinstance(change, UndertakingSettled)), None)
    if not aspiration or settled is None:
        return []
    npc_id = next((_s(_d(one).get("npc_id")) for one in _l(undertaking.get("members"))
                   if _s(_d(one).get("role")) == "leader"), "")
    row = N.row_of(simulation, npc_id)
    if _s(row.get("id")) != aspiration or _s(row.get("state")) in B.ENDED or N.paused(simulation, npc_id):
        return []
    if settled.result == "worked" and settled.cause.get("mended") and _s(row.get("wants")) in ("make_peace", "be_forgiven"):
        return [moved(simulation, npc_id, row, day, state="reached", turn="reached", cause={"mended": True})]
    if settled.result not in ("failed", "worked"):
        return []
    aim, need = _d(undertaking.get("aim")), _s(why.get("need"))
    other = _s(aim.get({"teacher": "teacher", "pupil": "pupil", "place": "place", "pitch": "trade",
                        "go_between": "between"}.get(need, "")))
    step = {"need": need, "with": other, "undertaking": _s(undertaking.get("id"))}
    if settled.result == "worked":  # a pitch or a place taken; lessons agreed write their own (arranged.py)
        return stepped(simulation, npc_id, row, day, "agreed", step) if need in ("place", "pitch") else []
    if "refused" in settled.cause:
        return refused(simulation, npc_id, row, day, step, undertaking)
    tried = {"need": need, "with": other, "cause": next(iter(sorted(settled.cause)), ""), "day": day,
             "undertaking": _s(undertaking.get("id"))}
    return [moved(simulation, npc_id, row, day, turn="tried", tried=tried),
            *turns.failed(simulation, npc_id, row, tried, day, undertaking)]


__all__ = ["after_undertaking", "lessons_day", "lives_day", "moved", "next_id", "reached", "rows"]
