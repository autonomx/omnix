"""Job words: a listing's title and notice, written by the model and checked against the job's facts (section 7).

A listing is posted without words and marked with the day of the attempt. After the commit, the session's
``job_words`` job writes them for a broker's listings still without; the turn that folds its proposal checks names,
places, numbers and grades against the job's facts. A refused write keeps its reason for the next attempt, a day on.
Until then the job shows its facts in plain words.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import JobWordsWritten, StateChange, WordsRefused
from app.apps.rpg.rules import broker_ladder as L
from app.apps.rpg.foundation.state import broker_record as S
from app.apps.rpg.rules import broker_world as W

MOST_TITLE, MOST_NOTICE = 120, 600
_NUMBER = re.compile(r"\d+")


def _facts_text(simulation: Mapping[str, Any], row: Mapping[str, Any], job: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.brokers.jobs import plain_title

    opportunity = S.opportunity(simulation, _s(job.get("opportunity_id")))
    return " ".join([plain_title(simulation, row, opportunity), repr(_d(opportunity.get("facts"))),
                     W.name(row), *map(str, W.keepers(row))])


def checked(simulation: Mapping[str, Any], row: Mapping[str, Any], job: Mapping[str, Any], title: str,
            notice: str) -> str:
    """Why written words don't fit the job ("" when they do): a person or place of the world the facts don't name,
    a number the facts don't hold, another grade's label."""
    if not title.strip():
        return "the title is empty"
    if len(title) > MOST_TITLE or len(notice) > MOST_NOTICE:
        return f"the title is at most {MOST_TITLE} characters and the notice {MOST_NOTICE}"
    text = f"{title} {notice}"
    facts = _facts_text(simulation, row, job)
    world = _d(_sections.world_model_of(simulation))
    for family in ("npcs", "locations"):
        for entry_id, entry in sorted(_d(world.get(family)).items()):
            name = _s(_d(entry).get("name"))
            if len(name) > 2 and name in text and name not in facts and str(entry_id) not in facts:
                return f"{name} is not part of this job"
    allowed = set(_NUMBER.findall(facts))
    for number in _NUMBER.findall(text):
        if number not in allowed:
            return f"the number {number} is not in the job's facts"
    grade = _s(job.get("grade"))
    for index, entry in enumerate(W.grades(row)):
        label = L.label(row, index)
        if _s(_d(entry).get("id")) != grade and len(label) > 1 and re.search(rf"\b{re.escape(label)}\b", text):
            return f"the job is of grade {L.label(row, L.index_of(row, grade))}, not {label}"
    return ""


def fold_job_words(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A ``job_words`` proposal: each listing's words checked and written (``JobWordsWritten``), or refused with the
    reason kept for the next attempt (``WordsRefused``). A listing gone since folds nothing."""
    from app.apps.rpg.foundation.state.proposals import Folded, refused
    from app.apps.rpg.rules.brokers.members import today

    simulation = _d(_sections.simulation_state_of(document))
    broker_id = _s(payload.get("broker_id"))
    row = W.broker(simulation, broker_id)
    listed = S.listings(simulation, broker_id)
    changes: list[StateChange] = []
    for written in map(_d, _l(payload.get("jobs"))):
        job_id = _s(written.get("job_id"))
        job = listed.get(job_id)
        if not row or not job or _d(job.get("words")):
            continue
        title, notice = _s(written.get("title")).strip(), _s(written.get("notice")).strip()
        why = checked(simulation, row, job, title, notice)
        if why:
            changes.append(WordsRefused(broker_id=broker_id, job_id=job_id, reason=why[:MOST_NOTICE],
                                        day=today(simulation) + 1))
        else:
            changes.append(JobWordsWritten(broker_id=broker_id, job_id=job_id, title=title, notice=notice))
    return Folded(changes) if changes else refused("no listing waits for these words")


def words_prompt(simulation: Mapping[str, Any], broker_id: str) -> dict[str, Any]:
    """What a ``job_words`` job is told: the broker's words and each listing without words, its facts and the last
    refusal's reason."""
    from app.apps.rpg.rules.brokers.jobs import plain_title

    row = W.broker(simulation, broker_id)
    reasons = _d(S.board(simulation, broker_id).get("words_reasons"))
    jobs = []
    for job_id, job in sorted(S.listings(simulation, broker_id).items()):
        if _d(job.get("words")) or job.get("taken"):
            continue
        opportunity = S.opportunity(simulation, _s(job.get("opportunity_id")))
        jobs.append({"job_id": job_id, "source": W.source_word(row, _s(job.get("source"))),
                     "grade": L.label(row, L.index_of(row, _s(job.get("grade")))),
                     "facts": plain_title(simulation, row, opportunity), "last_refusal": _s(reasons.get(job_id))})
    return {"broker_id": broker_id, "broker": W.name(row), "words": dict(_d(row.get("words"))), "jobs": jobs}


def waiting(simulation: Mapping[str, Any], broker_id: str, day: int) -> list[str]:
    """The listings whose words are due on ``day`` (an attempt not yet made today)."""
    return [job_id for job_id, job in sorted(S.listings(simulation, broker_id).items())
            if not job.get("taken") and not _d(job.get("words")) and isinstance(job.get("words_due"), int)
            and int(job["words_due"]) <= day]


__all__ = ["checked", "fold_job_words", "waiting", "words_prompt"]
