"""The broker's outcome rule, last of the consequence owners (guilds-and-fixers.md, section 9).

It reads every terminal ``QuestStatusChanged`` of the turn for a quest carrying a ``broker`` block or an
``opportunity_id``, whichever step wrote it, and every ``OffenceIdentified``. In order (section 6's guard): the
opportunity's end for the quest that holds its claim (either route); each broker job's end, its pay's cut and its
renown; then grade falls and expulsions; then withdrawals of jobs still running. A trader-route quest ends its
opportunity and nothing more.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import broker_book as B
from app.apps.rpg.foundation.state.changes import (
    BrokerTestRecorded,
    JobCompleted,
    JobEnded,
    JobLoud,
    OpportunityEnded,
    RenownChanged,
    StandingChanged,
    StateChange,
    SubjectClosed,
)
from app.apps.rpg.rules.brokers import ladder as L
from app.apps.rpg.rules.brokers import members as M
from app.apps.rpg.rules.brokers import money
from app.apps.rpg.rules.brokers import state as S
from app.apps.rpg.rules.brokers import world as W

CLIENT_STANDING = 2  # a job done well: the client's group thinks better of the hero


def _ended(changes: Sequence[Any]) -> dict[str, str]:
    """Each quest's terminal status this turn, the last written."""
    out: dict[str, str] = {}
    for change in changes:
        if getattr(change, "type", "") == "quest_status_changed" and _s(getattr(change, "status", "")) in S.ENDED:
            out[_s(change.quest_id)] = _s(change.status)
    return out


def _of_type(changes: Sequence[Any], kind: str) -> list[Any]:
    return [change for change in changes if getattr(change, "type", "") == kind]


def _group_people(simulation: Mapping[str, Any], group: str) -> set[str]:
    from app.apps.rpg.rules.consequences import group_members

    return {npc for npc, of in group_members(simulation).items() if of == group}


class _Tally:
    """Each broker's renown as this step moves it, so falls and expulsions read it whole."""

    def __init__(self, simulation: Mapping[str, Any]) -> None:
        self.simulation = simulation
        self.moved: dict[str, int] = {}
        self.failed: set[str] = set()  # brokers a member's job failed through this turn (section 6's expulsion)
        self.cuts = 0  # the cuts this step has taken, so the next is capped at what the purse has left

    def renown(self, broker_id: str) -> int:
        return S.renown(self.simulation, broker_id) + self.moved.get(broker_id, 0)

    def change(self, row: Mapping[str, Any], delta: int, source: str, day: int | None = None) -> list[StateChange]:
        broker_id = _s(row.get("id"))
        now = self.renown(broker_id)
        after = max(0, min(L.ceiling(row), now + delta)) if L.ceiling(row) > 0 else max(0, now + delta)
        if after == now and day is None:
            return []
        self.moved[broker_id] = self.moved.get(broker_id, 0) + after - now
        return [RenownChanged(broker_id=broker_id, delta=delta, source=source, ceiling=L.ceiling(row), day=day)]


def _completed(simulation: Mapping[str, Any], row: Mapping[str, Any], job_id: str, job: Mapping[str, Any],
               quest: Mapping[str, Any], seen: Sequence[Any], tally: _Tally) -> tuple[list[StateChange], list[str]]:
    from app.apps.rpg.rules.economy.trade import coins, purse
    from app.apps.rpg.rules.routines import companions

    broker_id = _s(row.get("id"))
    quest_id = _s(job.get("quest_id"))
    paid = money.paid_for(seen, quest_id)
    # never more than the purse holds as this step sees it: an earlier step (a seizure, upkeep) may have spent it
    cut = min(money.cut_of(simulation, row, job, paid), max(0, purse(simulation) - tally.cuts))
    tally.cuts += cut
    owed = money.owed_after(quest, paid)
    changes: list[StateChange] = [JobCompleted(broker_id=broker_id, job_id=job_id, paid=paid, owed=owed, cut=cut),
                                  *money.cut_change(simulation, row, job, cut)]
    lines = []
    if cut:
        lines.append(f"{W.opening_name(row)} keeps {coins(cut, simulation)} of it.")
    if owed:
        lines.append(f"There wasn't coin enough: {coins(owed, simulation)} is still owed.")
    day = M.today(simulation)
    index = L.index_of(row, _s(job.get("grade")))
    if job.get("test") is True:
        changes.append(BrokerTestRecorded(broker_id=broker_id, grade=_s(job.get("grade")), passed=True, day=day))
    if not job.get("open") and S.is_member(simulation, broker_id):
        when = L.index_of(row, _s(job.get("hero_grade")))
        gained = L.completed_renown(index, when)
        changes += tally.change(row, gained, f"completed:{job_id}", day)
        party = set(companions(simulation))
        for npc_id in sorted(S.workers(simulation, broker_id)):
            if npc_id in party:
                changes.append(RenownChanged(broker_id=broker_id, delta=gained // 2, source=f"worked:{job_id}",
                                             npc_id=npc_id, ceiling=L.ceiling(row)))
    from app.apps.rpg.rules.consequences import group_members

    client_group = group_members(simulation).get(_s(_d(quest.get("broker")).get("client")), "")
    if client_group:
        changes.append(StandingChanged(group_id=client_group, delta=CLIENT_STANDING, source=f"job:{job_id}"))
    if _s(job.get("source")) == "person":
        subject = _s(S.opportunity(simulation, _s(job.get("opportunity_id"))).get("subject"))
        if subject:
            changes.append(SubjectClosed(subject=subject, day=day))
    return changes, lines


def _failed(simulation: Mapping[str, Any], row: Mapping[str, Any], job_id: str, job: Mapping[str, Any],
            tally: _Tally) -> list[StateChange]:
    broker_id = _s(row.get("id"))
    if job.get("open") or not S.is_member(simulation, broker_id):
        return []
    index = L.index_of(row, _s(job.get("grade")))
    tally.failed.add(broker_id)
    changes = tally.change(row, L.failed_renown(index), f"failed:{job_id}")
    if job.get("test") is True:
        changes.append(BrokerTestRecorded(broker_id=broker_id, grade=_s(job.get("grade")), passed=False,
                                          day=M.today(simulation)))
    return changes


def _loud(simulation: Mapping[str, Any], seen: Sequence[Any], tally: _Tally) -> list[StateChange]:
    """A quiet job's window touched by an identified offence, whenever identified: the loss once per job."""
    from app.apps.rpg.foundation.state import law_book

    law = _d(_sections.law_of(simulation))
    now = M._minute(simulation)
    changes: list[StateChange] = []
    louded = {_s(change.job_id) for change in _of_type(seen, "job_loud")}
    for offence in _of_type(seen, "offence_identified"):
        case = law_book.case(law, _s(offence.law_id), _s(offence.incident_id))
        act = law_book.act(law, _s(case.get("act_id")))
        minute = int(act["minute"]) if isinstance(act.get("minute"), int) else None
        for job_id, job in sorted(S.taken(simulation).items()):
            if job.get("quiet") is not True or job.get("loud") or job_id in louded:
                continue
            start, end = int(job.get("from_minute") or 0), job.get("until_minute")
            end = int(end) if isinstance(end, int) else now
            if minute is not None:
                inside = start <= minute <= end
            else:  # a case from before the law version: judged by its day
                inside = start // (24 * 60) <= int(case.get("day") or offence.day) <= end // (24 * 60)
            if not inside:
                continue
            row = W.broker(simulation, _s(job.get("broker_id")))
            louded.add(job_id)
            changes.append(JobLoud(broker_id=_s(row.get("id")), job_id=job_id, incident_id=_s(offence.incident_id)))
            if not job.get("open") and S.is_member(simulation, _s(row.get("id"))):
                changes += tally.change(row, L.failed_renown(L.index_of(row, _s(job.get("grade")))),
                                        f"loud:{job_id}")
    return changes


def _against(simulation: Mapping[str, Any], row: Mapping[str, Any], seen: Sequence[Any]) -> tuple[bool, bool]:
    """Whether the turn wronged the broker's group (an offence against one of them identified) and whether one of
    them was killed."""
    from app.apps.rpg.foundation.state import law_book

    people = _group_people(simulation, _s(row.get("group_id")))
    if not people:
        return False, False
    law = _d(_sections.law_of(simulation))
    npcs = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    killed = any(_s(change.npc_id) in people for change in _of_type(seen, "person_finished")) or any(
        _s(change.victim_id) in people and _d(npcs.get(_s(change.victim_id))).get("dead") is True
        for change in _of_type(seen, "act_committed"))
    wronged = any(_s(law_book.case(law, _s(change.law_id), _s(change.incident_id)).get("victim_id")) in people
                  for change in _of_type(seen, "offence_identified"))
    return wronged, killed


def outcomes(simulation: Mapping[str, Any], seen: Sequence[Any]) -> tuple[list[StateChange], list[str]]:
    """The broker's answers to the turn (``seen``: the turn's applied changes and the consequence steps' so far)."""
    from app.apps.rpg.rules.brokers.jobs import withdraw

    changes: list[StateChange] = []
    lines: list[str] = []
    ended = _ended(seen)
    minute = M._minute(simulation)
    left = {_s(change.broker_id) for change in _of_type(seen, "broker_membership_changed")
            if _s(change.why) == "left"}
    already = {_s(change.job_id) for change in _of_type(seen, "job_ended")}
    tally = _Tally(simulation)
    # 1. each ended quest: its opportunity's end, and a broker job's own end
    for quest_id, status in sorted(ended.items()):
        quest = S.quest_of(simulation, quest_id)
        opportunity_id = _s(quest.get("opportunity_id"))
        opportunity = S.opportunity(simulation, opportunity_id)
        if opportunity and opportunity.get("state") == B.CLAIMED and _s(opportunity.get("claimed_by")) == quest_id:
            changes.append(OpportunityEnded(opportunity_id=opportunity_id,
                                            state=B.DONE if status == "completed" else B.GONE, minute=minute))
        block = _d(quest.get("broker"))
        job_id = _s(block.get("job_id"))
        job = S.taken(simulation).get(job_id) or {}
        if not job or _s(job.get("outcome")) or job_id in already:
            continue
        row = W.broker(simulation, _s(job.get("broker_id")))
        changes.append(JobEnded(broker_id=_s(row.get("id")), job_id=job_id, outcome=status, ended_at_minute=minute))
        if _s(row.get("id")) in left:  # abandoned by leaving: the resolver counted its renown (section 6)
            continue
        if status == "completed":
            made, said = _completed(simulation, row, job_id, job, quest, seen, tally)
            changes += made
            lines += said
        else:
            changes += _failed(simulation, row, job_id, job, tally)
    # 2. quiet jobs made loud, whenever the offence is identified
    changes += _loud(simulation, seen, tally)
    # 3. falls, promotions offered or withdrawn, expulsions; then 4. withdrawals of jobs still running
    day = M.today(simulation)
    for row in W.brokers(simulation):
        broker_id = _s(row.get("id"))
        if broker_id in left or not S.is_member(simulation, broker_id):
            continue
        wronged, killed = _against(simulation, row, seen)
        if wronged and not killed:
            changes += tally.change(row, L.failed_renown(max(0, L.hero_index(simulation, row))), "wronged")
        renown_after = tally.renown(broker_id)
        before = L.hero_index(simulation, row)
        moved = L.after(simulation, row, renown_after) if broker_id in tally.moved else []
        changes += moved
        index_after = next((L.index_of(row, _s(change.grade)) for change in moved
                            if getattr(change, "type", "") == "grade_changed"), None)
        if index_after is None:
            index_after = before if W.certified(row) else L.read_index(row, renown_after)
        expelled = M.expulsion(simulation, row, killed=killed, renown_after=renown_after, index_after=index_after,
                               day=day) if (killed or wronged or broker_id in tally.moved or broker_id in tally.failed
                                            or any(M.trust(simulation, npc) <= M.EXPEL_TRUST
                                                   for npc in W.keepers(row))) else None
        if expelled is not None:
            changes.append(expelled)
            lines.append(f"{W.opening_name(row)} will have nothing more to do with you"
                         + (" ever again." if expelled.for_good else " for now."))
        if index_after < before:
            lines.append(f"{W.opening_name(row)}: your {W.word(row, 'grade')} falls to {L.label(row, index_after)}.")
        for job_id, job in S.running_jobs(simulation, broker_id):
            quest_id = _s(job.get("quest_id"))
            if quest_id in ended:
                continue  # it ended this turn: never withdrawn (section 6's guard)
            too_high = L.index_of(row, _s(job.get("grade"))) > index_after + 1 and not job.get("open")
            if expelled is not None or too_high:
                changes += withdraw(simulation, job_id, job, "expelled" if expelled is not None else "fell")
                opportunity_id = _s(job.get("opportunity_id"))
                if S.opportunity(simulation, opportunity_id).get("state") == B.CLAIMED:
                    changes.append(OpportunityEnded(opportunity_id=opportunity_id, state=B.GONE, minute=minute))
                lines.append(f"The {W.word(row, 'job')} {S.quest_of(simulation, quest_id).get('title') or ''} is "
                             "taken from you.".replace("  ", " "))
    return changes, lines


__all__ = ["outcomes"]
