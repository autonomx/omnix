"""A world's designed voices, made off the turn (``rpg.world_voices.describe`` and ``rpg.world_voices.design``;
docs/rpg/design/designed-voices.md). The describe job has the chat model describe the queued speakers; the design
job has Voice Studio's design engine make their voices, waiting for the engine to be swapped in as Voice Studio's
jobs do (``wait_for_engine``), without spending an attempt."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.session.world_voices import DESCRIBE_JOB, DESIGN_JOB
from app.jobs.handlers import JobFailure, JobResult, JobRun

DESCRIBE_TIMEOUT_SECONDS = 300  # two model calls at most
DESIGN_TIMEOUT_SECONDS = 900  # a few renders of a 15-20 s passage
MAX_ATTEMPTS = 2


class RpgWorldVoicesJobInput(BaseModel):
    model_config = ConfigDict(extra="allow")
    world_id: str = Field(min_length=1, max_length=300)


def run_describe_job(run: JobRun[RpgWorldVoicesJobInput]) -> JobResult:
    from app.apps.rpg.session.world_voices import describe

    return JobResult(output_refs=(describe(run.input.world_id, str(run.job.id)),))


def run_design_job(run: JobRun[RpgWorldVoicesJobInput]) -> Any:
    """Make the described voices; a job whose engine is not swapped in yet returns its deferred record."""
    from app.apps.rpg.session.world_voices import design

    try:
        report = design(run.job, run.store, run.input.world_id)
    except Exception as exc:
        from app.platform.voice.contracts import failure_words, wait_for_engine

        deferred = wait_for_engine(run.store, run.job, exc)
        if deferred is not None:
            return deferred
        _fail_held(run, failure_words(exc))
        raise JobFailure("rpg_world_voices_design_failed", str(exc) or "The voices could not be made",
                         retryable=False, details={"world_id": run.input.world_id}) from exc
    return JobResult(output_refs=(report,))


def _fail_held(run: JobRun[RpgWorldVoicesJobInput], reason: str) -> None:
    """The rows this job held fail with its reason (the engine could not be swapped in), so the panel says why and
    automatic mode may ask again later."""
    from app.apps.rpg.session.world_voices import fail_held

    try:
        fail_held(run.input.world_id, str(run.job.id), reason)
    except Exception:  # the job's own failure is what matters
        import logging

        logging.getLogger(__name__).warning("rpg_world_voices_fail_held_failed", exc_info=True)


__all__ = ["DESCRIBE_JOB", "DESCRIBE_TIMEOUT_SECONDS", "DESIGN_JOB", "DESIGN_TIMEOUT_SECONDS", "MAX_ATTEMPTS",
           "RpgWorldVoicesJobInput", "run_describe_job", "run_design_job"]
