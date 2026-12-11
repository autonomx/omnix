"""The ``brokers`` section as the reducer keeps it (docs/rpg/design/guilds-and-fixers.md, section 15).

Pure helpers: each takes the section and a change and returns the new section. The section's parts are named once,
here. An opportunity is one piece of work the world offers; a job is its listing on one broker's board; ``taken``
holds the jobs the hero took through a broker, by job id, and ``record`` the hero's membership, grade and renown at
each broker. Workers' records sit beside the hero's (``workers``).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

OPPORTUNITIES = "opportunities"
COUNTERS = "counters"
CLOSED = "closed"
BOARDS = "boards"
RECORD = "record"
TAKEN = "taken"
WORKERS = "workers"
PARTS = (OPPORTUNITIES, COUNTERS, CLOSED, BOARDS, RECORD, TAKEN, WORKERS)

# An opportunity's states (section 7).
OPEN, CLAIMED, DONE, GONE = "open", "claimed", "done", "gone"
# A board's parts.
JOBS, PREVIEWS, POSTED_DAY, BRIEF, BRIEF_REASON, WORDS_REASONS = ("jobs", "previews", "posted_day", "brief",
                                                                 "brief_reason", "words_reasons")
PREVIEW_TITLES = "preview_titles"  # each locked preview's title as posted: the view reads it, never the sources
# A record's parts.
MEMBER, GRADE, RENOWN, PROMOTION, TESTS, WORKED_AT, FADED_AT, COUNTS = ("member", "grade", "renown", "promotion",
                                                                       "tests", "worked_at", "faded_at", "counts")
JOINED_AT, LEFT_AT, EXPELLED_UNTIL, FOR_GOOD = "joined_at", "left_at", "expelled_until", "for_good"
STORY_LAPSE_DAYS = 14  # a prepared story stays on its board two weeks (section 7)


class BrokersRefused(ValueError):
    """A change the section cannot take: a claim of an opportunity already claimed, a job it doesn't hold."""


def _d(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _int(value: Any) -> int:
    return int(value) if isinstance(value, int) and not isinstance(value, bool) else 0


def _part(section: Mapping[str, Any], part: str) -> dict[str, Any]:
    return _d(section.get(part))


def _with(section: Mapping[str, Any], part: str, key: str, value: Any) -> dict[str, Any]:
    rows = _part(section, part)
    rows[key] = value
    return {**section, part: rows}


def _record(section: Mapping[str, Any], broker_id: str) -> dict[str, Any]:
    return _d(_part(section, RECORD).get(broker_id))


def _board(section: Mapping[str, Any], broker_id: str) -> dict[str, Any]:
    return _d(_part(section, BOARDS).get(broker_id))


def _opportunity(section: Mapping[str, Any], opportunity_id: str) -> dict[str, Any]:
    return _d(_part(section, OPPORTUNITIES).get(opportunity_id))


def counted(section: Mapping[str, Any], opportunity: Mapping[str, Any]) -> dict[str, Any]:
    """``section`` with an opportunity's number counted for its subject (numbering never goes back)."""
    subject, number = str(opportunity.get("subject") or ""), _int(opportunity.get("number"))
    if not subject or number <= _int(_part(section, COUNTERS).get(subject)):
        return dict(section)
    return _with(section, COUNTERS, subject, number)


def registered(section: Mapping[str, Any], opportunity: Mapping[str, Any]) -> dict[str, Any]:
    """``section`` with an opportunity in the registry: a new one as it is, one already there keeps its state and
    gains what the new row adds (a trader's offered quest, another board)."""
    opportunity_id = str(opportunity.get("id") or "")
    if not opportunity_id:
        raise BrokersRefused("an opportunity needs its id")
    held = _opportunity(section, opportunity_id)
    row = {**dict(opportunity), **held} if held else {"state": OPEN, **dict(opportunity)}
    if held:
        boards = sorted({*map(str, held.get("boards") or ()), *map(str, opportunity.get("boards") or ())})
        row["boards"] = boards
        for key in ("offered_quest_id",):
            if opportunity.get(key) and not held.get(key):
                row[key] = opportunity[key]
    return counted(_with(section, OPPORTUNITIES, opportunity_id, row), row)


def job_id_of(broker_id: str, opportunity_id: str) -> str:
    """A listing's id: one broker's job for one opportunity."""
    return f"{broker_id}|{opportunity_id}"


def board_posted(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    for opportunity in change.opportunities:
        section = registered(section, opportunity)
    board = _board(section, change.broker_id)
    jobs = _d(board.get(JOBS))
    for job in change.jobs:
        job = dict(job)
        jobs[str(job["job_id"])] = job
        opportunity = _opportunity(section, str(job.get("opportunity_id") or ""))
        if opportunity:
            boards = sorted({*map(str, opportunity.get("boards") or ()), change.broker_id})
            section = _with(section, OPPORTUNITIES, opportunity["id"], {**opportunity, "boards": boards})
    board.update({JOBS: dict(sorted(jobs.items())), PREVIEWS: list(change.previews), POSTED_DAY: change.day,
                  PREVIEW_TITLES: {key: change.preview_titles[key] for key in change.previews
                                   if key in change.preview_titles}})
    return _with(section, BOARDS, change.broker_id, board)


def board_lapsed(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    board = _board(section, change.broker_id)
    jobs = _d(board.get(JOBS))
    for job_id in change.job_ids:
        job = _d(jobs.pop(job_id, None))
        opportunity = _opportunity(section, str(job.get("opportunity_id") or ""))
        if opportunity:
            boards = [str(row) for row in opportunity.get("boards") or () if str(row) != change.broker_id]
            section = _with(section, OPPORTUNITIES, opportunity["id"], {**opportunity, "boards": boards})
    for opportunity_id in change.gone:
        opportunity = _opportunity(section, opportunity_id)
        if opportunity and opportunity.get("state") == OPEN:
            section = _with(section, OPPORTUNITIES, opportunity_id, {**opportunity, "state": GONE,
                                                                     "ended_day": change.day})
    board[JOBS] = jobs
    return _with(section, BOARDS, change.broker_id, board)


def claimed(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    opportunity = _opportunity(section, change.opportunity_id)
    if not opportunity:
        raise BrokersRefused(f"no opportunity {change.opportunity_id}")
    if opportunity.get("state") != OPEN:
        raise BrokersRefused(f"{change.opportunity_id} is not open")
    section = _with(section, OPPORTUNITIES, change.opportunity_id, {
        **opportunity, "state": CLAIMED, "claimed_by": change.quest_id, "route": change.route,
        **({"broker_id": change.broker_id} if change.broker_id else {})})
    boards = _part(section, BOARDS)
    for broker_id, board in boards.items():  # a claim closes every listing of it (section 7)
        jobs = _d(_d(board).get(JOBS))
        key = job_id_of(str(broker_id), change.opportunity_id)
        if key in jobs:
            jobs[key] = {**_d(jobs[key]), "taken": "hero" if broker_id == change.broker_id else "elsewhere"}
            boards[broker_id] = {**_d(board), JOBS: jobs}
    return {**section, BOARDS: boards}


def taken_by_others(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    board = _board(section, change.broker_id)
    jobs = _d(board.get(JOBS))
    job = _d(jobs.get(change.job_id))
    if not job:
        raise BrokersRefused(f"no job {change.job_id}")
    jobs[change.job_id] = {**job, "taken": "others", "taken_day": change.day}
    section = _with(section, BOARDS, change.broker_id, {**board, JOBS: jobs})
    opportunity = _opportunity(section, change.opportunity_id or str(job.get("opportunity_id") or ""))
    if opportunity and opportunity.get("state") == OPEN:
        row = {**opportunity, "state": GONE, "ended_day": change.day, "by_others": True}
        row.pop("draft", None)  # a story's prepared draft is dropped with it
        if change.push:
            row["push"] = {"pressure_id": change.pressure_id, "amount": change.push, "pending": True}
        section = _with(section, OPPORTUNITIES, opportunity["id"], row)
    return section


def ended(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    opportunity = _opportunity(section, change.opportunity_id)
    if not opportunity:
        return dict(section)
    return _with(section, OPPORTUNITIES, change.opportunity_id,
                 {**opportunity, "state": change.state, "ended_minute": change.minute,
                  "ended_day": change.minute // (24 * 60)})


def compacted(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    rows = _part(section, OPPORTUNITIES)
    for opportunity_id in change.ids:
        rows.pop(opportunity_id, None)
    out = {**section, OPPORTUNITIES: rows}
    boards = _part(out, BOARDS)
    for broker_id, board in boards.items():  # listings of a dropped opportunity go with it
        jobs = {key: job for key, job in _d(_d(board).get(JOBS)).items()
                if str(_d(job).get("opportunity_id") or "") in rows}
        boards[broker_id] = {**_d(board), JOBS: jobs}
    return {**out, BOARDS: boards}


def _taken(section: Mapping[str, Any], job_id: str) -> dict[str, Any]:
    row = _d(_part(section, TAKEN).get(job_id))
    if not row:
        raise BrokersRefused(f"no job {job_id} was taken")
    return row


def membership(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    record = _record(section, change.broker_id)
    record[MEMBER] = change.member
    if change.member:
        record[JOINED_AT] = change.day
        record.pop(EXPELLED_UNTIL, None)
        if change.grade:
            record[GRADE] = change.grade
        record.pop(PROMOTION, None)
    else:
        record[LEFT_AT] = change.day
        record.pop(PROMOTION, None)
        if change.why == "expelled":
            if change.for_good:
                record[FOR_GOOD] = True
            elif change.until is not None:
                record[EXPELLED_UNTIL] = change.until
    if change.renown is not None:
        record[RENOWN] = change.renown
    record.setdefault(RENOWN, 0)
    return _with(section, RECORD, change.broker_id, record)


def renown(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    def clamp(value: int) -> int:
        value = max(0, value)
        return min(value, change.ceiling) if change.ceiling > 0 else value

    if change.npc_id:
        workers = _part(section, WORKERS)
        floor = _d(workers.get(change.broker_id))
        worker = _d(floor.get(change.npc_id))
        if not worker:
            raise BrokersRefused(f"{change.npc_id} is no worker of {change.broker_id}")
        floor[change.npc_id] = {**worker, RENOWN: clamp(_int(worker.get(RENOWN)) + change.delta)}
        workers[change.broker_id] = floor
        return {**section, WORKERS: workers}
    record = _record(section, change.broker_id)
    record[RENOWN] = clamp(_int(record.get(RENOWN)) + change.delta)
    if change.day is not None:
        record[WORKED_AT] = change.day
    return _with(section, RECORD, change.broker_id, record)


def apply(section: Mapping[str, Any], change: Any) -> dict[str, Any]:  # noqa: C901 - one branch per change type
    """The section after a change that writes only the ``brokers`` section."""
    kind = change.type
    if kind == "broker_membership_changed":
        return membership(section, change)
    if kind == "renown_changed":
        return renown(section, change)
    if kind == "promotion_offered":
        record = _record(section, change.broker_id)
        record[PROMOTION] = {"grade": change.grade, "test": change.test, "passed": not change.test}
        return _with(section, RECORD, change.broker_id, record)
    if kind == "promotion_withdrawn":
        record = _record(section, change.broker_id)
        record.pop(PROMOTION, None)
        return _with(section, RECORD, change.broker_id, record)
    if kind == "grade_changed":
        record = _record(section, change.broker_id)
        record[GRADE] = change.grade
        promotion = _d(record.get(PROMOTION))
        if change.why == "promoted" and promotion.get("grade") == change.grade:
            record.pop(PROMOTION, None)
        return _with(section, RECORD, change.broker_id, record)
    if kind == "broker_test_recorded":
        record = _record(section, change.broker_id)
        tests = _d(record.get(TESTS))
        tests[change.grade] = {"passed": change.passed, "day": change.day}
        record[TESTS] = tests
        promotion = _d(record.get(PROMOTION))
        if change.passed and promotion.get("grade") == change.grade:
            record[PROMOTION] = {**promotion, "passed": True}
        return _with(section, RECORD, change.broker_id, record)
    if kind == "broker_faded":
        record = _record(section, change.broker_id)
        record.update({RENOWN: change.renown, FADED_AT: change.day})
        return _with(section, RECORD, change.broker_id, record)
    if kind == "board_posted":
        return board_posted(section, change)
    if kind == "board_lapsed":
        return board_lapsed(section, change)
    if kind == "opportunity_registered":
        return registered(section, change.opportunity)
    if kind == "opportunity_claimed":
        return claimed(section, change)
    if kind == "opportunities_compacted":
        return compacted(section, change)
    if kind == "job_taken":
        row = {key: value for key, value in change.model_dump(exclude={"type", "minute"}).items()}
        row.update({"from_minute": change.minute, "outcome": "", "owed": 0})
        return _with(section, TAKEN, change.job_id, row)
    if kind == "job_taken_by_others":
        return taken_by_others(section, change)
    if kind == "broker_report_requested":
        return dict(section)  # read by the ``report`` condition from the turn's applied changes (section 8)
    if kind == "job_ended":
        row = _taken(section, change.job_id)
        row.update({"outcome": change.outcome, "until_minute": change.ended_at_minute})
        record = _record(section, change.broker_id)
        counts = _d(record.get(COUNTS))
        counts[change.outcome] = _int(counts.get(change.outcome)) + 1
        record[COUNTS] = counts
        return _with(_with(section, TAKEN, change.job_id, row), RECORD, change.broker_id, record)
    if kind == "job_completed":
        row = _taken(section, change.job_id)
        row.update({"paid": change.paid, "owed": change.owed, "cut": change.cut})
        return _with(section, TAKEN, change.job_id, row)
    if kind == "job_withdrawn":
        row = _taken(section, change.job_id)
        row["withdrawn"] = change.why
        return _with(section, TAKEN, change.job_id, row)
    if kind == "opportunity_ended":
        return ended(section, change)
    if kind == "job_loud":
        row = _taken(section, change.job_id)
        row["loud"] = change.incident_id
        return _with(section, TAKEN, change.job_id, row)
    if kind == "owed_collected":
        row = _taken(section, change.job_id)
        row["owed"] = max(0, _int(row.get("owed")) - change.amount)
        return _with(section, TAKEN, change.job_id, row)
    if kind in {"job_words_written", "words_refused", "words_due"}:
        return _words(section, change)
    if kind == "story_prepared":
        opportunity = {"id": change.opportunity_id, "source": "story", "subject": f"story:{change.broker_id}",
                       "number": _int(change.opportunity_id.rsplit(":", 1)[-1]) if change.opportunity_id.rsplit(
                           ":", 1)[-1].isdigit() else 0,
                       "level": change.level, "grade": change.grade, "broker_id": change.broker_id,
                       "settlement": "", "draft": dict(change.draft), "day": change.day, "brief_id": change.brief_id,
                       "lapses": change.day + STORY_LAPSE_DAYS}
        section = registered(section, opportunity)
        board = _board(section, change.broker_id)
        board.pop(BRIEF, None)
        board.pop(BRIEF_REASON, None)
        return _with(section, BOARDS, change.broker_id, board)
    if kind == "workers_named":
        workers = _part(section, WORKERS)
        workers[change.broker_id] = {**_d(workers.get(change.broker_id)),
                                     **{npc: dict(row) for npc, row in change.workers.items()}}
        return {**section, WORKERS: workers}
    if kind == "brief_pending":
        board = _board(section, change.broker_id)
        board[BRIEF] = change.model_dump(exclude={"type"})
        return _with(section, BOARDS, change.broker_id, board)
    if kind in {"brief_lapsed", "brief_refused"}:
        board = _board(section, change.broker_id)
        if _d(board.get(BRIEF)).get("brief_id") == change.brief_id:
            board.pop(BRIEF, None)
        if kind == "brief_refused":
            board[BRIEF_REASON] = change.reason
        return _with(section, BOARDS, change.broker_id, board)
    if kind == "push_applied":
        opportunity = _opportunity(section, change.opportunity_id)
        if not opportunity:
            return dict(section)
        push = _d(opportunity.get("push"))
        return _with(section, OPPORTUNITIES, change.opportunity_id, {**opportunity, "push": {**push, "pending": False}})
    if kind == "subject_closed":
        return _with(section, CLOSED, change.subject, change.day)
    raise BrokersRefused(f"not a brokers change: {kind}")


def _words(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    board = _board(section, change.broker_id)
    jobs = _d(board.get(JOBS))
    if change.type == "words_due":
        for job_id in change.job_ids:
            if job_id in jobs:
                jobs[job_id] = {**_d(jobs[job_id]), "words_due": change.day}
        return _with(section, BOARDS, change.broker_id, {**board, JOBS: jobs})
    job = _d(jobs.get(change.job_id))
    if not job:
        return dict(section)  # the listing lapsed while its words were written
    reasons = _d(board.get(WORDS_REASONS))
    if change.type == "job_words_written":
        job["words"] = {"title": change.title, "notice": change.notice}
        job.pop("words_due", None)
        reasons.pop(change.job_id, None)
    else:
        job["words_due"] = change.day
        reasons[change.job_id] = change.reason
    jobs[change.job_id] = job
    return _with(section, BOARDS, change.broker_id, {**board, JOBS: jobs, WORDS_REASONS: reasons})


__all__ = ["BOARDS", "BRIEF", "BRIEF_REASON", "BrokersRefused", "CLAIMED", "CLOSED", "COUNTERS", "COUNTS", "DONE",
           "EXPELLED_UNTIL", "FADED_AT", "FOR_GOOD", "GONE", "GRADE", "JOBS", "JOINED_AT", "LEFT_AT", "MEMBER", "OPEN",
           "OPPORTUNITIES", "PARTS", "POSTED_DAY", "PREVIEWS", "PREVIEW_TITLES", "PROMOTION", "RECORD", "RENOWN", "TAKEN", "TESTS",
           "WORDS_REASONS", "WORKED_AT", "WORKERS", "apply", "claimed", "counted", "job_id_of", "registered"]
