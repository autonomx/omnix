"""The retired ``rpg.narration`` job.

A turn is narrated by the narrative engine with its commit or beside it (RQ-6.2), and nothing queues this job any
more. The type stays registered so that one still queued from an earlier release completes, without narrating or
saving anything, instead of failing for want of a handler.
"""
from __future__ import annotations

from app.apps.rpg.session.jobs.handlers import RpgNarrationJobInput
from app.jobs.handlers import JobResult, JobRun

JOB_TYPE = "rpg.narration"
MAX_ATTEMPTS = 3


def run_rpg_narration_job(run: JobRun[RpgNarrationJobInput]) -> JobResult:
    request = run.input
    return JobResult(output_refs=({"type": "rpg_narration", "module": "rpg", "session_id": request.session_id,
                                   "turn_id": request.turn_id, "status": "retired"},))


__all__ = ["JOB_TYPE", "MAX_ATTEMPTS", "RpgNarrationJobInput", "run_rpg_narration_job"]
