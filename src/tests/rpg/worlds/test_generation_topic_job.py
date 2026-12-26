"""One leased topic job: what it stores and answers when it succeeds, resumes, or fails."""
from __future__ import annotations

import contextlib
import importlib
from typing import Any

import pytest

from app.apps.rpg.genesis.forge.world_forge_generation import GeneratedTopic
from app.apps.rpg.genesis.worlds import generation_topic_job as topic_job
from app.apps.rpg.genesis.worlds.generation_jobs import WORLD_TOPIC_JOB_TYPE, canonical_hash
from app.persistence.database import DatabaseUnavailableError


class Store:
    """Records what the job asks of its repositories; ``answers`` holds what a call returns or raises."""

    def __init__(self, answers: dict[str, Any]) -> None:
        self.answers = {"get": {"run_id": "run"}, "get_topic_result": None, **answers}
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.jobs = self.world_generation = self.world_scenarios = self

    def __getattr__(self, name: str) -> Any:
        def call(*_args: Any, **kwargs: Any) -> Any:
            self.calls.append((name, kwargs))
            answer = self.answers.get(name, {"stored": name})
            if isinstance(answer, Exception):
                raise answer
            return answer

        return call

    def names(self) -> list[str]:
        return [name for name, _kwargs in self.calls]

    def sent(self, name: str) -> dict[str, Any]:
        return [kwargs for called, kwargs in self.calls if called == name][-1]


class Generator:
    def __init__(self, result: GeneratedTopic | Exception) -> None:
        self.result, self.calls = result, 0

    def generate(self, _node: Any, **_kwargs: Any) -> GeneratedTopic:
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def _topic(topic_id: str = "actors") -> GeneratedTopic:
    return GeneratedTopic(topic_id=topic_id, entities=({"id": "actor:one", "kind": "actor", "name": "One"},))


def _job(**payload: Any) -> dict[str, Any]:
    return {"id": "job", "job_type": WORLD_TOPIC_JOB_TYPE, "lease_token": "lease", "attempt_count": 2, "input_payload": {
        "run_id": "run", "world_id": "world", "draft_revision": 3,
        "topic": {"topic_id": "actors", "title": "Actors", "category": "actors"}, **payload}}


@pytest.fixture
def run(monkeypatch: pytest.MonkeyPatch) -> Any:
    spool: dict[str, Any] = {}

    def execute(job: dict[str, Any], generator: Any, *, spooled: Any = None, **answers: Any) -> tuple[Any, Store, dict]:
        store = Store(answers)

        @contextlib.contextmanager
        def unit_of_work(_database: Any) -> Any:
            yield store

        monkeypatch.setattr(importlib.import_module("app.persistence.unit_of_work"), "unit_of_work", unit_of_work)
        monkeypatch.setattr(topic_job, "_database", lambda database: database)
        monkeypatch.setattr(topic_job, "reconcile_world_generation", lambda run_id, database: {"run_id": run_id})
        monkeypatch.setattr(topic_job, "read_candidate_spool", lambda _job_id: spooled)
        monkeypatch.setattr(topic_job, "write_candidate_spool", lambda job_id, value: spool.update({job_id: value}))
        monkeypatch.setattr(topic_job, "delete_candidate_spool", lambda job_id: spool.pop(job_id, None))
        answer = topic_job.execute_claimed_world_topic_job(job=job, worker_id="worker", generator=generator, database="db")
        return answer, store, spool

    execute.spool = spool  # type: ignore[attr-defined]
    return execute


def test_an_accepted_topic_is_stored_as_the_result_and_as_the_worlds_topic(run: Any) -> None:
    answer, store, spool = run(_job(), Generator(_topic()))
    assert (answer["ok"], answer["result_status"]) == (True, "accepted")
    result, authored = store.sent("put_topic_result"), store.sent("put_topic")
    assert result["candidate"] == authored["content"]
    assert result["candidate_hash"] == authored["content_hash"] == answer["content_hash"] == canonical_hash(result["candidate"])
    assert result["candidate"]["provenance"]["job_id"] == "job"
    assert spool == {}


def test_a_topic_held_for_review_is_not_the_worlds_topic(run: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(topic_job, "result_status", lambda _topic: "needs_review")
    monkeypatch.setattr(topic_job, "review_report", lambda _topic: {"status": "needs_review", "blocking": True})
    answer, store, _spool = run(_job(), Generator(_topic()))
    assert answer["result_status"] == "needs_review"
    assert "put_topic" not in store.names()


def test_a_result_already_stored_finishes_the_job_without_the_model(run: Any) -> None:
    generator = Generator(_topic())
    answer, store, _spool = run(_job(), generator, get_topic_result={"candidate_hash": "h", "status": "accepted"})
    assert generator.calls == 0
    assert (answer["replayed_existing_result"], answer["content_hash"]) == (True, "h")
    assert store.sent("complete")["output_refs"][0]["replayed_existing_result"] is True


def test_a_spooled_candidate_is_stored_without_the_model(run: Any) -> None:
    generator = Generator(_topic())
    spooled = {"run_id": "run", "topic_id": "actors", "candidate": _topic().as_dict(), "status": "accepted"}
    answer, _store, _spool = run(_job(), generator, spooled=spooled)
    assert (generator.calls, answer["result_status"]) == (0, "accepted")


def test_another_jobs_spool_is_refused(run: Any) -> None:
    answer, _store, _spool = run(_job(), Generator(_topic()), spooled={"run_id": "other", "topic_id": "actors"})
    assert (answer["status"], answer["detail"]) == ("failed", "world_generation_spool_identity_mismatch:job")


def test_a_dependency_that_changed_stops_the_job_before_the_model(run: Any) -> None:
    generator = Generator(_topic())
    answer, _store, _spool = run(_job(dependency_hashes={"lore": "planned"}), generator,
                                 get_topic={"content": _topic("lore").as_dict(), "content_hash": "changed"})
    assert generator.calls == 0
    assert answer["detail"] == "world_topic_dependency_mismatch:lore:authoring_hash"


def test_a_failed_job_stores_why_and_is_not_tried_again(run: Any) -> None:
    answer, store, _spool = run(_job(), Generator(RuntimeError("no answer")))
    assert (answer["ok"], answer["detail"]) == (False, "no answer")
    result = store.sent("put_topic_result")
    assert (result["status"], result["candidate"]) == ("failed", None)
    assert store.names()[-3:] == ["set_max_attempts_to_current", "fail", "commit"]


def test_a_stored_topic_does_not_fail_because_the_run_could_not_be_brought_up_to_date(
        run: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(self: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("run not reconciled")

    monkeypatch.setattr(topic_job.TopicJob, "outcome", broken)
    stored: list[str] = []
    monkeypatch.setattr(topic_job, "_fail", lambda *_args: stored.append("failed"))
    with pytest.raises(RuntimeError, match="run not reconciled"):
        run(_job(), Generator(_topic()))
    with pytest.raises(RuntimeError, match="run not reconciled"):
        run(_job(), Generator(_topic()), get_topic_result={"candidate_hash": "h", "status": "accepted"})
    assert stored == []


@pytest.mark.parametrize("source", ["retry_directive", "durable_authoring"])
def test_a_failed_retry_keeps_the_candidate_it_was_to_replace(run: Any, source: str) -> None:
    prior = _topic().as_dict()
    given = source == "retry_directive"
    answer, store, _spool = run(
        _job(directives={"manual_retry": {"prior_candidate": prior} if given else {"fields": ["name"]}}),
        Generator(RuntimeError("no answer")),
        get_topic=None if given else {"status": "ready", "draft_revision": 3, "content": prior})
    assert (answer["ok"], answer["result_status"], answer["retry_error"]) == (True, "needs_review", "no answer")
    result = store.sent("put_topic_result")
    assert result["candidate"]["entities"] == prior["entities"]
    assert result["candidate"]["provenance"]["manual_retry_failure"]["prior_candidate_source"] == source
    assert result["validation"]["reason_codes"][0] == "manual_retry_failed_prior_candidate_retained"
    assert "fail" not in store.names()


def test_a_lost_database_leaves_the_candidate_in_its_spool(run: Any) -> None:
    with pytest.raises(DatabaseUnavailableError):
        run(_job(), Generator(_topic()), put_topic_result=DatabaseUnavailableError("gone"))
    assert run.spool["job"]["candidate"]["topic_id"] == "actors"
