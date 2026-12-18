"""A world newborn's name, written after the turn that bore them commits (``rpg.lives_name``;
docs/rpg/design/living-world.md, section 4, Q-458).

Off the turn's path: no change, no revision. The turn's after-commit hook queues a job for each newborn the turn bore
and for each newborn waiting with no naming row (one imported from another campaign): first its row in
``omnix_rpg_lives_names`` at 0 calls, then the job, keyed ``lives_name:<campaign>:<child>:<birth revision>`` (two
campaigns of one world share authored parents and days; a rewind's replayed birth is born at a new revision, its first
proposal dropped as undone). The job, before **each** model call, reads the campaign and goes on only while the child
still waits, then **claims** the call on the row (two in all, whatever retries or duplicate workers do), commits,
calls, and checks the reply as the fold will (``rules/family/lives.name_refused``). A refused name is asked again once
with the reason. A name that passes is given as a ``lives_name`` proposal, folded by ``lives.fold_name`` into
``LivesNamed`` at the campaign's next turn; with none, the newborn stays described for good.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.jobs.handlers import JobResult, JobRun, RetryableJobError
from app.jobs.models import CreateJobRequest, ResourceClass

JOB_TYPE = "rpg.lives_name"
MAX_ATTEMPTS = 2
PRIORITY = 3  # below the game master's jobs: a name is presentation
TIMEOUT_SECONDS = 90  # two calls at most
logger = logging.getLogger(__name__)


class RpgLivesNameJobInput(BaseModel):
    model_config = ConfigDict(extra="allow")
    session_id: str = Field(min_length=1)
    child_id: str = Field(min_length=1, max_length=300)
    birth_revision: int = Field(ge=0)


def job_key(session_id: str, child_id: str, birth_revision: int) -> str:
    """The job's idempotency key: the campaign, the child and the revision of the birth (section 4)."""
    return f"lives_name:{session_id}:{child_id}:{int(birth_revision)}"


def born(result: Mapping[str, Any]) -> list[str]:
    """The world newborns the committed turn bore (``person_born``), in order."""
    rows = [row for row in _l(_d(result.get("turn_pipeline")).get("changes")) if isinstance(row, Mapping)]
    return [child for row in rows if row.get("type") == "person_born"
            if (child := _s(_d(row.get("person")).get("id")))]


def restored(result: Mapping[str, Any]) -> bool:
    """The committed turn was a rewind or a restore (a ``revision_restored`` change)."""
    return any(isinstance(row, Mapping) and row.get("type") == "revision_restored"
               for row in _l(_d(result.get("turn_pipeline")).get("changes")))


def queue_names(session_id: str, result: Mapping[str, Any], document: Mapping[str, Any], revision: int, *,
                job_store: Any = None) -> list[str]:
    """A naming row and job for each newborn the turn bore, and for each waiting with no row at all; after a rewind or
    a restore, also for each waiting whose name was given and undone with its timeline (its rows all ``proposed``, no
    ``lives_name`` proposal of it still pending), at this revision (section 4). A newborn whose budget was spent stays
    described for good. Never fails the turn. The children queued."""
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.rules.family.lives import waiting

    try:
        now = born(result)
        others = [child for child in waiting(_d(sections.simulation_state_of(document))) if child not in now]
        if others:
            from app.persistence.unit_of_work import unit_of_work
            from app.runtime.tenant_context import current_tenant

            undone = restored(result)
            with unit_of_work() as work:
                known = work.rpg_lives_names.known(current_tenant(), session_id, others, undone=undone)
                if undone:  # a name still pending folds in yet: not asked again
                    known |= {_s(_d(row.get("payload")).get("child"))
                              for row in work.rpg_proposals.pending_of_kind(current_tenant(), session_id, "lives_name")}
            others = [child for child in others if child not in known]
    except Exception:
        logger.warning("rpg_lives_name_read_failed session=%s", session_id, exc_info=True)
        return []
    queued: list[str] = []
    for child in [*now, *others]:
        try:
            _queue_one(session_id, child, revision, job_store=job_store)
            queued.append(child)
        except Exception:
            logger.warning("rpg_lives_name_enqueue_failed session=%s child=%s", session_id, child, exc_info=True)
    return queued


def _queue_one(session_id: str, child: str, revision: int, *, job_store: Any = None) -> None:
    from app.jobs.store import default_job_store
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    context = current_tenant()
    with unit_of_work() as work:  # the row first: a claim never inserts, so a job without its row makes no call
        work.rpg_lives_names.make(context, session_id, child, birth_revision=revision)
        work.commit()
    store = job_store if job_store is not None else default_job_store()
    payload = RpgLivesNameJobInput(session_id=session_id, child_id=child, birth_revision=revision)
    store.create_job_once(
        CreateJobRequest(module="rpg", type=JOB_TYPE, resource_class=ResourceClass.GPU_LLM, priority=PRIORITY,
                         input_ref={"session_id": session_id, "child_id": child},
                         input_payload=payload.model_dump(mode="json")),
        idempotency_key=job_key(session_id, child, revision),
    )


def _read(work: Any, context: Any, session_id: str) -> tuple[dict[str, Any], int]:
    """The campaign's committed simulation and revision, read only."""
    from app.apps.rpg.foundation.state import access as sections

    campaign = work.rpg.get_campaign(context, session_id, read_only=True) or {}
    return _d(sections.simulation_state_of(_d(campaign.get("state")))), int(campaign.get("revision") or 0)


def give(session_id: str, revision: int, child: str, birth_revision: int, name: str) -> int:
    """The name, given to the campaign as a ``lives_name`` proposal folded in by its turns from ``revision``."""
    from app.apps.rpg.foundation.persistence.rpg_proposal_repository import record_proposals
    from app.apps.rpg.foundation.state.proposals import Proposal

    proposal = Proposal(proposal_id=job_key(session_id, child, birth_revision)[:300], kind="lives_name",
                        source="game_master", after_revision=max(0, int(revision)), reason=f"a name for {child}",
                        payload={"child": child, "name": name})
    return record_proposals(session_id, [proposal])


@model_call("lives_name")
def write_name(request: RpgLivesNameJobInput, *, generate: Any = None) -> dict[str, Any]:
    """Claim, call, check and give, at most twice; what happened (``proposed``, or why not)."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.narration.lives_names import TIMEOUT_SECONDS as CALL_SECONDS, prompt, read_reply
    from app.apps.rpg.rules.family.lives import name_refused, naming_digest, waiting
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    context = current_tenant()
    child, birth = request.child_id, request.birth_revision
    reason, failure = "", ""
    for _ in range(2):
        with unit_of_work() as work:
            simulation, revision = _read(work, context, request.session_id)
            if child not in waiting(simulation):
                return {"outcome": "not waiting"}
            if generate is None:
                gateway = build_app_llm_gateway()
                if gateway is None:
                    return {"outcome": "no model"}
                generate = gateway.generate
            if work.rpg_lives_names.claim(context, request.session_id, child, birth_revision=birth) is None:
                return {"outcome": "no call left"}
            work.commit()  # the claim is durable before the call
        try:
            raw = generate(prompt(naming_digest(simulation, child), reason=reason), timeout_s=CALL_SECONDS,
                           provider_options={"temperature": 0.9, "max_tokens": 40})
        except Exception as exc:
            logger.warning("rpg_lives_name_call_failed child=%s", child, exc_info=True)
            reason, failure = "", f"the call failed ({type(exc).__name__})"
            continue
        name = read_reply(_s(raw))
        reason = failure = name_refused(simulation, child, name)
        attach_outcome("refused" if reason else "accepted", reason)
        if reason:
            logger.info("rpg_lives_name_refused child=%s reason=%s", child, reason)
            continue
        give(request.session_id, revision, child, birth, name)
        return {"outcome": "proposed", "name": name}
    return {"outcome": "refused", "reason": failure}


def _finish(request: RpgLivesNameJobInput, *, proposed: bool) -> None:
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    with unit_of_work() as work:
        work.rpg_lives_names.finish(current_tenant(), request.session_id, request.child_id,
                                    birth_revision=request.birth_revision, proposed=proposed)
        work.commit()


def run_lives_name_job(run: JobRun[RpgLivesNameJobInput]) -> JobResult:
    request = run.input
    report: dict[str, Any] = {}
    failed = True
    try:
        report = write_name(request)
        failed = False
    except Exception as exc:
        raise RetryableJobError("rpg_lives_name_failed", str(exc) or "the newborn's name failed",
                                details={"child_id": request.child_id, "attempt": run.attempt}) from exc
    finally:
        if not failed or run.final_attempt:  # no attempt follows: the row is done, named or for good described
            try:
                _finish(request, proposed=report.get("outcome") == "proposed")
            except Exception:
                logger.warning("rpg_lives_name_finish_failed child=%s", request.child_id, exc_info=True)
    return JobResult(output_refs=({"type": "rpg_lives_name", "module": "rpg", "session_id": request.session_id,
                                   "child_id": request.child_id, **report},))


__all__ = ["JOB_TYPE", "MAX_ATTEMPTS", "PRIORITY", "RpgLivesNameJobInput", "TIMEOUT_SECONDS", "born", "give", "restored",
           "job_key", "queue_names", "run_lives_name_job", "write_name"]
