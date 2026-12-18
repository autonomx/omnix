"""The prompt inspector off the turn's path (takes-inspector-pacing-settings.md, part 2): a bounded queue that drops
and counts, a failed write that fails nothing, a record cut within its bound with a marker, a job's calls named by its
campaign, the operator's permission, and records in no export."""
from __future__ import annotations

import inspect
import json
import queue
from types import SimpleNamespace

import pytest

from app.apps.rpg.foundation import model_records, prompt_inspector
from app.apps.rpg.foundation.persistence import rpg_model_call_repository as repository
from app.runtime.tenant_context import local_tenant_context, pop_tenant, push_tenant


@pytest.fixture()
def recorder(monkeypatch):
    """The recorder with its own queue and writes kept in a list, a tenant bound and the sink added, once: another test
    of this process may have handed out a provider, which adds it for good."""
    written: list[dict] = []
    monkeypatch.setattr(model_records, "_SINKS", [])
    monkeypatch.setattr(prompt_inspector, "_QUEUE", queue.Queue(maxsize=3))
    monkeypatch.setattr(prompt_inspector, "_WRITER", None)
    monkeypatch.setattr(prompt_inspector, "_OFF_UNTIL", {})
    monkeypatch.setattr(prompt_inspector, "_DROPPED", [0])
    monkeypatch.setattr(prompt_inspector, "_write", lambda tenant, record: written.append(record.as_dict()))
    token = push_tenant(local_tenant_context())
    model_records.add_sink(prompt_inspector._sink)
    try:
        yield written
    finally:
        model_records.remove_sink(prompt_inspector._sink)
        pop_tenant(token)


def _call(kind: str = "intent") -> None:
    with model_records.model_call(kind):
        call = model_records.begin("chat", ([{"role": "user", "content": "look"}],), {}, provider=None)
        model_records.finish(call, result="words")
        model_records.attach_outcome("accepted")


def test_a_turns_calls_wait_for_its_id_and_a_refused_turns_keep_only_the_campaign(recorder) -> None:
    with model_records.recording_turn("campaign:a"):
        _call("intent")
        assert prompt_inspector.flush() and recorder == []
        model_records.settle_turn("interaction:4", 4)
        _call("narrator")
    with model_records.recording_turn("campaign:a"):
        _call("refused")
    assert prompt_inspector.flush()
    assert [(row["kind"], row["campaign_id"], row.get("turn_id"), row.get("revision")) for row in recorder] == [
        ("intent", "campaign:a", "interaction:4", 4), ("narrator", "campaign:a", "interaction:4", 4),
        ("refused", "campaign:a", None, None)]
    assert all("turn" not in row for row in recorder)


def test_a_full_queue_drops_and_counts(recorder, monkeypatch) -> None:
    monkeypatch.setattr(prompt_inspector.threading, "Thread",
                        lambda **_: SimpleNamespace(start=lambda: None, is_alive=lambda: True))  # nobody drains it
    for _ in range(5):
        _call()
    assert prompt_inspector.dropped() == 2 and recorder == []


def test_a_failed_write_fails_no_turn(recorder, monkeypatch) -> None:
    def broken(tenant, record):
        raise RuntimeError("no database")

    monkeypatch.setattr(prompt_inspector, "_write", broken)
    _call()
    assert prompt_inspector.flush()
    monkeypatch.setattr(prompt_inspector, "_write", lambda tenant, record: recorder.append(record.as_dict()))
    _call("after")
    assert prompt_inspector.flush() and [row["kind"] for row in recorder] == ["after"]


def test_a_workspace_switched_off_queues_nothing(recorder) -> None:
    prompt_inspector.switched(local_tenant_context().workspace_id, False)
    _call()
    prompt_inspector.switched(local_tenant_context().workspace_id, True)
    _call("on")
    assert prompt_inspector.flush() and [row["kind"] for row in recorder] == ["on"]


def test_a_long_record_is_cut_within_its_bound_and_says_by_how_much() -> None:
    text = "é" * 300_000
    record = {"request": {"messages": [{"role": "user", "content": text}]}, "parts": [{"label": "whole", "text": text}],
              "result": {"content": "short"}, "outcome": {"outcome": "accepted"}}
    cut = repository.bounded(record)
    assert len(json.dumps(cut, ensure_ascii=False).encode("utf-8")) <= repository.RECORD_BYTES + 200
    kept = cut["request"]["messages"][0]["content"]
    assert kept.startswith("éé") and "[cut: " in kept
    said = int(kept.split("[cut: ")[1].split(" ")[0])
    assert said + kept.index("… [cut") == 300_000
    assert cut["result"] == {"content": "short"} and cut["outcome"] == {"outcome": "accepted"}
    small = {**record, "request": {"messages": []}, "parts": []}
    assert repository.bounded(small) == small


def test_a_record_reaches_the_database_whatever_its_text_holds() -> None:
    text = "a\x00b\x00\x00 and a written \\u0000, \\\x00 and half a pair \ud83d"
    assert json.loads(repository._encoded({"text": text})) == {
        "text": "ab and a written \\u0000, \\ and half a pair ?"}


def test_what_cannot_be_described_is_recorded_as_such_and_the_call_goes_on() -> None:
    class Odd:
        def __str__(self) -> str:
            raise ValueError("no words")

    with model_records.recording_required() as recording, model_records.model_call("intent"):
        call = model_records.begin("chat", ([{"role": "user", "content": "look"}],), {"stop": {Odd(): 1}}, provider=None)
        model_records.finish(call, result=Odd())
    [record] = recording.records
    assert record.request["undescribed"] == "ValueError" and record.result["undescribed"] == "ValueError"


def test_every_way_rpg_asks_hermes_is_recorded(monkeypatch) -> None:
    from app.apps.rpg.foundation import provider_access
    from app.apps.rpg.narration.response_generation.production_pipeline import HermesSidecarRecoveryClient
    from app.runtime import http_client

    answer = {"choices": [{"message": {"content": '{"evidence": []}'}}], "plan": "wait"}
    posted: list[str] = []
    http = SimpleNamespace(post=lambda url, **_: posted.append(url) or SimpleNamespace(
        raise_for_status=lambda: None, json=lambda: answer))
    sidecar = provider_access.hermes_client(base_url="http://hermes.test", timeout=1.0)
    sidecar._client.http = http
    monkeypatch.setattr(http_client, "shared_http_client", lambda name: http)
    with model_records.recording_required() as recording:
        assert HermesSidecarRecoveryClient(sidecar).plan({"line": "where is the mill"}, timeout_seconds=1.0) == {"evidence": []}
        assert sidecar.rpg_plan({"context": {}}) == answer
    assert posted == ["http://hermes.test/v1/chat/completions", "http://hermes.test/v1/rpg/plan"]
    asked, planned = recording.records
    assert (asked.kind, asked.route, planned.kind, planned.route) == ("hermes", "hermes", "hermes", "hermes")
    assert "where is the mill" in json.dumps(asked.request) and asked.result == {"content": '{"evidence": []}'}


def test_a_jobs_calls_name_its_campaign_and_no_turn() -> None:
    from app.apps.rpg.session.jobs.recorded import recorded

    def run(job):
        """A World Forge call made by the game master's job."""
        _call("forge_dossier")
        return job.input.revision

    with model_records.recording_required() as recording:
        assert recorded(run)(SimpleNamespace(input=SimpleNamespace(session_id="campaign:b", revision=7))) == 7
    [row] = [record.as_dict() for record in recording.records] or [None]
    assert (row["campaign_id"], row["revision"], "turn_id" in row) == ("campaign:b", 7, False)


def test_only_the_operator_moves_the_switch_or_reads_the_records(monkeypatch) -> None:
    from app.security import permissions

    for method, path in (("PUT", "/api/rpg/prompt-inspector"), ("GET", "/api/rpg/sessions/{session_id}/model-calls"),
                         ("GET", "/api/rpg/sessions/{session_id}/turns/{turn_id}/model-calls")):
        assert permissions.ROUTE_PERMISSIONS[(method, path)] == "rpg:admin"
    assert not permissions.has_permission({"member"}, "rpg:admin")
    monkeypatch.setattr(permissions, "_cloud", lambda: True)
    assert not permissions.has_permission({"owner"}, "rpg:admin")  # a shared server's operator alone
    assert permissions.has_permission({"operator"}, "rpg:admin")


def test_no_export_reads_the_records() -> None:
    from app.apps.rpg.session.persistence import campaign_transfer

    source = inspect.getsource(campaign_transfer)
    assert "model_call" not in source and "prompt_inspector" not in source
