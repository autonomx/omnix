"""The rpg.narration job is retired: nothing queues it, and one left in the queue completes doing nothing."""
from __future__ import annotations

import pytest

from app.apps.rpg.feature import FEATURE
from app.apps.rpg.session.jobs import narration_job
from app.jobs.handlers import JobExecutionContext, JobHandlerRegistry
from app.jobs.models import CreateJobRequest, JobStatus, ResourceClass
from tests.support.in_memory_jobs import InMemoryJobStore


@pytest.mark.parametrize("kind", ["player_turn", "ambient_conversation", "grounding_soft_audit"])
def test_a_job_left_in_the_queue_by_an_earlier_release_completes(monkeypatch, tmp_path, kind) -> None:
    from app.apps.rpg.session import session_runtime_store

    def untouched(*args, **kwargs):
        raise AssertionError("a retired job neither reads nor saves a campaign")

    monkeypatch.setattr(session_runtime_store, "load_runtime_session", untouched)
    monkeypatch.setattr(session_runtime_store, "save_runtime_session", untouched)
    jobs = InMemoryJobStore(tmp_path / "jobs")
    queued = jobs.create_job_once(
        CreateJobRequest(
            module="rpg", type="rpg.narration", resource_class=ResourceClass.GPU_LLM, priority=20,
            input_ref={"session_id": "session:1", "turn_id": "turn:4"},
            input_payload={"session_id": "session:1", "turn_id": "turn:4", "interaction_id": "interaction:4", "tick": 4,
                           "job_kind": kind, "narration_request": {"turn_id": "turn:4"}},
        ),
        idempotency_key=f"rpg.narration:session:1:turn:4:{kind}",
    )
    spec = next(spec for spec in FEATURE.job_handlers if spec.type == narration_job.JOB_TYPE)
    JobHandlerRegistry((spec,)).execute(JobExecutionContext(job_store=jobs), queued)

    finished = jobs.get_job(queued.id)
    assert finished.status == JobStatus.COMPLETED
    assert finished.output_refs[0]["status"] == "retired"
