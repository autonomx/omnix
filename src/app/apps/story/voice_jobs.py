"""A story's designed voices, made in the background (``story.voices.describe`` and ``story.voices.design``;
docs/rpg/design/designed-voices.md). The describe job has the Storyteller's model describe the queued speakers; the
design job has Voice Studio's design engine make their voices, waiting for the engine to be swapped in as Voice
Studio's jobs do (``wait_for_engine``), without spending an attempt."""
from __future__ import annotations

import logging
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.jobs.handlers import JobFailure, JobResult, JobRun

from .designed_voices import DESCRIBE_JOB, DESIGN_JOB

DESCRIBE_TIMEOUT_SECONDS = 300  # two model calls at most
DESIGN_TIMEOUT_SECONDS = 900  # a few renders of a 15-20 s passage
MAX_ATTEMPTS = 2


class StoryVoicesJobInput(BaseModel):
    model_config = ConfigDict(extra="allow")
    project_id: str = Field(min_length=1, max_length=200)


def run_describe_job(run: JobRun[StoryVoicesJobInput]) -> JobResult:
    from .designed_voices import describe

    return JobResult(output_refs=(describe(run.input.project_id, str(run.job.id)),))


def run_design_job(run: JobRun[StoryVoicesJobInput]) -> Any:
    """Make the described voices; a job whose engine is not swapped in yet returns its deferred record."""
    from .designed_voices import design

    try:
        report = design(run.job, run.store, run.input.project_id)
    except Exception as exc:
        from app.platform.voice.contracts import failure_words, wait_for_engine

        deferred = wait_for_engine(run.store, run.job, exc)
        if deferred is not None:
            return deferred
        _fail_held(run, failure_words(exc))
        raise JobFailure("story_voices_design_failed", str(exc) or "The voices could not be made",
                         retryable=False, details={"project_id": run.input.project_id}) from exc
    return JobResult(output_refs=(report,))


def _fail_held(run: JobRun[StoryVoicesJobInput], reason: str) -> None:
    """The rows this job held fail with its reason (the engine could not be swapped in), so the panel says why and
    automatic mode may ask again later."""
    from .designed_voices import fail_held

    try:
        fail_held(run.input.project_id, str(run.job.id), reason)
    except Exception:  # the job's own failure is what matters
        logging.getLogger(__name__).warning("story_voices_fail_held_failed", exc_info=True)


__all__ = ["DESCRIBE_JOB", "DESCRIBE_TIMEOUT_SECONDS", "DESIGN_JOB", "DESIGN_TIMEOUT_SECONDS", "MAX_ATTEMPTS",
           "StoryVoicesJobInput", "run_describe_job", "run_design_job"]
