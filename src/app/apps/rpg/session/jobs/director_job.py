"""A director's quest written off the turn (``rpg.director``; docs/rpg/design/director-quests.md, Writing it).

One job a draft and claim: it has the model write the whole story and code check it, then stores the draft ready or
failed (``session/director_drafts.write``). A regenerate takes a new claim, so a job left from before finds the draft
no longer its own and stores nothing.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.jobs.handlers import JobResult, JobRun
from app.jobs.models import CreateJobRequest, ResourceClass

JOB_TYPE = "rpg.director"
MAX_ATTEMPTS = 1  # a failed draft is the director's to regenerate
TIMEOUT_SECONDS = 1500  # an Epic story: four chapter calls, and up to four more for its repair
PRIORITY = 6  # with a story for a lead: someone is waiting on it


class RpgDirectorJobInput(BaseModel):
    model_config = ConfigDict(extra="allow")
    draft_id: str = Field(min_length=1)
    claim: str = Field(min_length=1)


def enqueue_director(draft_id: str, claim: str, *, job_store=None) -> dict[str, str]:
    from app.jobs.store import default_job_store

    store = job_store if job_store is not None else default_job_store()
    payload = RpgDirectorJobInput(draft_id=draft_id, claim=claim)
    job = store.create_job_once(
        CreateJobRequest(module="rpg", type=JOB_TYPE, resource_class=ResourceClass.GPU_LLM, priority=PRIORITY,
                         input_ref={"draft_id": draft_id}, input_payload=payload.model_dump(mode="json")),
        idempotency_key=f"{JOB_TYPE}:{draft_id}:{claim}",
    )
    return {"job_id": job.id, "status": str(getattr(job.status, "value", job.status))}


def run_director_job(run: JobRun[RpgDirectorJobInput]) -> JobResult:
    from app.apps.rpg.session.director_drafts import write

    report = write(run.input.draft_id, run.input.claim)
    return JobResult(output_refs=(report,))
