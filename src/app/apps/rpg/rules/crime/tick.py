"""The law's tick step (docs/rpg/design/crime-and-law.md, sections 7, 8 and 9). Pure.

The tick only prepares: it never opens a fight or an arrest. ``law_tick`` carries out the decisions already stored
when they fall due (a ``report_later`` at the noticer's next routine step; an unpaid ``hush`` at the end of its day),
never deciding again; and once a week it recovers standing the crimes took (+1 while the law has no open offence)
and compacts the record.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    CasesCompacted,
    DecisionSetAside,
    HushSettled,
    LieFound,
    OffenceSettled,
    ReportMade,
    StandingChanged,
    StandingRecovered,
    StateChange,
)
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R

WEEK_DAYS = 7
RECOVERY = 1  # standing back per week while a law has no open offence
CLOSED = frozenset({"returned", "paid", "served", "pardoned", "dropped", "cold", "acquitted"})
SOUGHT_DAYS = 28  # how long a look is looked for, from the day its case became known (stealth-and-intrigue.md, Q-953)
PENDING_DECISIONS = frozenset({"report_later", "hush", "ask_back"})


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def due_reports(simulation: Mapping[str, Any], *, after: int, pending: Sequence[StateChange] = ()) -> list[StateChange]:
    """The stored decisions that fall due by ``after``: reports carried out (``ReportMade``, then the offence
    identified), unpaid hushes reported, and those of people gone from the world set aside."""
    from app.apps.rpg.rules.crime import perjury
    from app.apps.rpg.rules.dialogue.asks import gone

    section = L.state(simulation)
    hushed = _d(section.get(LB.HUSHED))
    changes: list[StateChange] = []
    identified: set[str] = set()
    told = {(change.act_id, change.npc_id) for change in pending if isinstance(change, ReportMade)}  # before a court
    for act_id, act in sorted(_d(section.get(LB.ACTS)).items()):
        act = _d(act)
        for row in act.get("decisions") or ():
            row = _d(row)
            npc, decision = str(row.get("npc_id") or ""), str(row.get("decision") or "")
            if row.get("done") or (act_id, npc) in told or decision not in {"report_later", "hush"}:
                continue
            if decision == "hush":
                hush = _d(hushed.get(f"{act_id}|{npc}"))
                if hush.get("status") == "paid":
                    changes.append(DecisionSetAside(act_id=act_id, npc_id=npc, why="hushed"))
                    continue
                if hush.get("status") == LB.OPEN and after < (_int(hush.get("due_day")) + 1) * L.MINUTES_PER_DAY:
                    continue
                if hush.get("status") == LB.OPEN:
                    changes.append(HushSettled(act_id=act_id, npc_id=npc, paid=False))
            elif _int(row.get("due")) > after:
                continue
            if gone(simulation, npc):
                changes.append(DecisionSetAside(act_id=act_id, npc_id=npc, why="gone"))
                continue
            changes.append(ReportMade(act_id=act_id, npc_id=npc))
            if act_id not in identified:
                identified.add(act_id)
                changes += R.reported(simulation, act, how="witness", pending=[*pending, *changes])
                changes += perjury.comes_out(simulation, R.incident_of(act_id), pending=[*pending, *changes])
    return changes


def recovered(simulation: Mapping[str, Any], *, charged: set[str] = frozenset(),  # type: ignore[assignment]
              weeks: int = 1) -> list[StateChange]:
    """A week's recovery (``weeks`` of it, when one tick crosses more than one): +1 standing a week for each group whose
    law has no open identified offence, from what the crimes took, never above 100."""
    from app.apps.rpg.foundation.state import access as _sections

    standing = _d(_sections.group_standing_of(simulation))
    changes: list[StateChange] = []
    for group, lost in sorted(_d(L.state(simulation).get(LB.STANDING_LOST)).items()):
        if _int(lost) <= 0 or group in charged or L.open_offences(simulation, f"{L.FACTION}{group}"):
            continue
        room = 100 - _int(standing.get(group))
        delta = min(RECOVERY * max(1, weeks), _int(lost), max(0, room))
        if delta > 0:
            changes += [StandingChanged(group_id=group, delta=delta, source="crime:recovered"),
                        StandingRecovered(group_id=group, delta=delta)]
    return changes


def _act_live(simulation: Mapping[str, Any], act_id: str, act: Mapping[str, Any], held_ids: set[str]) -> bool:
    """Whether something can still come of an act (section 8): a decision not yet carried out (an ``ask_back`` only
    for the week it was made: nothing asks again after), a stolen thing still about, or an identified open case. An
    anonymous case alone keeps nothing: it goes cold with its act."""
    asking = int(act.get("day") or 0) + WEEK_DAYS > L.today(simulation)
    if any(not _d(row).get("done") and _d(row).get("decision") in PENDING_DECISIONS
           and (_d(row).get("decision") != "ask_back" or asking) for row in act.get("decisions") or ()):
        return True
    if act_id in held_ids:
        return True
    law_id = str(act.get("law_id") or "")
    case = LB.case(L.state(simulation), law_id, R.incident_of(act_id)) if law_id else {}
    return bool(case) and case.get("status") == LB.OPEN and (bool(case.get("identified")) or sought(simulation, case))


def sought(simulation: Mapping[str, Any], case: Mapping[str, Any]) -> bool:
    """Whether a case known under a look is still open and its look still looked for."""
    return (case.get("status") == LB.OPEN and bool(case.get("guise")) and not case.get("identified")
            and L.today(simulation) < _int(case.get("known_day")) + SOUGHT_DAYS)


def compacted(simulation: Mapping[str, Any]) -> list[StateChange]:
    """The weekly compaction (section 8): acts nothing more can come of dropped; settled or cold cases summarized;
    the day's bookkeeping pruned (by the reducer)."""
    from app.apps.rpg.rules.interactions.items import inventory_items

    section = L.state(simulation)
    day = L.today(simulation)
    held_ids = {str(_d(row).get("act_id") or "") for row in [*inventory_items(simulation),
                                                              *(section.get(LB.HELD) or ())]}
    for rows in _d(_d(simulation.get("world_items")).get("by_location")).values():
        held_ids |= {str(_d(row).get("act_id") or "") for row in rows or ()}
    acts = _d(section.get(LB.ACTS))
    dropped = sorted(act_id for act_id, act in acts.items() if not _act_live(simulation, act_id, _d(act), held_ids))
    changes: list[StateChange] = []
    laws = sorted(_d(section.get(LB.CASES)))
    first = True
    for law_id in laws:
        incident_ids, summaries, cold = [], [], []
        for incident_id, case in sorted(L.cases(simulation, law_id).items()):
            act_id = str(case.get("act_id") or "")
            status = case.get("status")
            if status == LB.OPEN and not case.get("identified") and act_id in dropped:
                status = "cold"  # an anonymous case whose act is dropped: nothing more can come of it
                cold.append(incident_id)
            elif (status == LB.OPEN and case.get("guise") and not case.get("identified") and act_id not in acts
                    and not sought(simulation, case)):
                status = "cold"  # a look's case with no act of its own (a threat, resisting, a bribe)
                cold.append(incident_id)
            if status not in CLOSED or (act_id and act_id in acts and act_id not in dropped):
                continue  # a case kept while its act lives: a report still due finds it settled, not new
            fine = _d(case.get("fine"))
            incident_ids.append(incident_id)
            summaries.append({"kind": case.get("kind"), "day": _int(case.get("day")), "place_id": case.get("place_id"),
                              "status": status, "fine": _int(fine.get("assessed")),
                              **({"unnamed": True} if case.get("guise") and not case.get("identified") else {})})
        if cold:
            changes.append(OffenceSettled(law_id=law_id, incident_ids=cold, how="cold"))
        if incident_ids or first:
            changes.append(CasesCompacted(law_id=law_id, act_ids=dropped if first else [], incident_ids=incident_ids,
                                          summaries=summaries, day=day))
            first = False
    if first and (dropped or section.get(LB.POCKETS)):
        changes.append(CasesCompacted(act_ids=dropped, day=day))
    return changes


def law_tick(simulation: Mapping[str, Any], *, before: int, after: int, turn: int = 0, road_until: int = 0,
             pending: Sequence[StateChange] = ()) -> tuple[list[StateChange], list[str]]:
    """The law's tick, from ``before`` to ``after`` (campaign minutes), on turn ``turn``: a stay in the cells served
    out, the watch's alerts arriving (it opens nothing: the arrest waits for the hero's turn), those who come on the
    hero where they may not be, the hero's unseen acts found, decisions due, bounties posted, raised or withdrawn,
    and on a week's turn recovery and compaction. ``pending`` is what the world's tick already changed (people's
    comings and goings); ``road_until`` is when the turn's journey, if any, brings the hero where they are going."""
    from app.apps.rpg.rules.crime import bounties, cells, court, discover, goods, reach, trespass
    from app.apps.rpg.rules.crime.record import applied

    if not L.state(simulation):
        return [], []
    told: list[str] = []
    changes: list[StateChange] = []
    stay = cells.held(simulation)
    row = court.hearing(simulation)
    if row:  # a hearing of the hero's: opened, ended, put off, missed (stealth-and-intrigue.md, section 13)
        changes, told = court.due(simulation, before=before, after=after, road_until=road_until)
    if stay and int(stay.get("until") or 0) <= after and stay.get("law_id") != row.get("law_id"):
        out, said = cells.released(applied(simulation, changes) if changes else simulation, now=after)  # as court left it
        changes, told = [*changes, *out], [*told, *said]
    arrived, said = reach.alerts_due(simulation, after=after, pending=pending)
    changes, told = [*changes, *arrived], [*told, *said]
    came, said = trespass.staying(simulation, before=before, after=after, turn=turn, pending=changes)
    changes, told = [*changes, *came], [*told, *said]
    found, said = discover.discoveries(simulation, before=before, after=after, pending=changes)
    changes, told = [*changes, *found], [*told, *said]
    changes += due_reports(simulation, after=after, pending=changes)  # each act recorded once a tick
    if not stay:  # owners who see their stolen things on the hero (section 14), with what this tick records
        known, said = goods.seen_worn(simulation, pending=changes)
        changes, told = [*changes, *known], [*told, *said]
    if any(isinstance(change, LieFound) for change in changes):
        from app.apps.rpg.rules.crime.perjury import SAID

        told = [*told, SAID]
    from app.apps.rpg.rules.intrigue import marks, tie

    changes += marks.looks_of(simulation, changes)
    named, said = tie.due(simulation, pending=[*pending, *changes])  # looks put to the hero (stealth-and-intrigue.md, 8.2)
    changes, told = [*changes, *named], [*told, *said]
    posted, said = bounties.postings(simulation)
    changes, told = [*changes, *posted], [*told, *said]
    from app.apps.rpg.rules.economy.market_trade import week

    days = week(simulation)  # the world's calendar week (politics.md, section 22)
    week_before = before // L.MINUTES_PER_DAY // days
    week_after = after // L.MINUTES_PER_DAY // days
    if week_after > week_before:  # a week turned: its reports first, then the week's bookkeeping
        from app.apps.rpg.foundation.state.changes import OffenceIdentified

        charged = {L.group_of(change.law_id) for change in changes if isinstance(change, OffenceIdentified)}
        changes += recovered(simulation, charged=charged, weeks=week_after - week_before)
        changes += compacted(simulation)
    return changes, told


__all__ = ["RECOVERY", "WEEK_DAYS", "compacted", "due_reports", "law_tick", "recovered"]
