from __future__ import annotations

import pytest

from app.apps.rpg.genesis.worlds import generation_publication_guard as guard


class _GenerationRepository:
    def __init__(self, results: list[dict], topics: list[dict]) -> None:
        self.results = results
        self.topics = topics

    def get(self, context, run_id: str) -> dict:
        del context
        return {
            "run_id": run_id,
            "world_id": "world:1",
            "draft_revision": 1,
            "context": {"target_topic_ids": ["setting_rules", "actors"]},
        }

    def list_topic_results(self, context, *, run_id: str) -> list[dict]:
        del context, run_id
        return list(self.results)

    def list_topics(self, context, *, world_id: str, draft_revision: int) -> list[dict]:
        del context, world_id, draft_revision
        return list(self.topics)


class _Work:
    def __init__(self, results: list[dict], topics: list[dict]) -> None:
        self.world_generation = _GenerationRepository(results, topics)

    def rollback(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        del args


def _install(monkeypatch: pytest.MonkeyPatch, results: list[dict], topics: list[dict]) -> None:
    monkeypatch.setattr(guard, "current_tenant", lambda *args, **kwargs: object())
    monkeypatch.setattr(guard, "unit_of_work", lambda database: _Work(results, topics))
    # These cases cover review status and promoted hashes; signed authorship has
    # its own tests (test_signed_world_authorship*), so every topic passes it here.
    monkeypatch.setattr(guard, "_authorship_reports", lambda nodes, *, authoring: [])


def test_publication_report_rejects_flagged_topic(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(
        monkeypatch,
        [
            {
                "topic_id": "setting_rules",
                "status": "accepted",
                "candidate_hash": "sha256:rules",
                "validation": {"reason_codes": []},
            },
            {
                "topic_id": "actors",
                "status": "needs_review",
                "candidate_hash": "sha256:actors",
                "validation": {"reason_codes": ["missing_required_structured_field"]},
            },
        ],
        [
            {
                "topic_id": "setting_rules",
                "status": "ready",
                "content_hash": "sha256:rules",
            }
        ],
    )

    report = guard.publication_review_report("run:1")

    assert report["publishable"] is False
    assert report["flagged_topic_ids"] == ["actors"]
    assert report["reason_counts"] == {"missing_required_structured_field": 1}
    with pytest.raises(guard.WorldGenerationRequiresReviewError) as raised:
        guard.publish_world_generation("run:1")
    assert raised.value.report == report


def test_publication_report_requires_promoted_hash_match(monkeypatch: pytest.MonkeyPatch) -> None:
    results = [
        {
            "topic_id": "setting_rules",
            "status": "accepted",
            "candidate_hash": "sha256:rules",
            "validation": {"reason_codes": []},
        },
        {
            "topic_id": "actors",
            "status": "accepted",
            "candidate_hash": "sha256:actors",
            "validation": {"reason_codes": []},
        },
    ]
    _install(
        monkeypatch,
        results,
        [
            {
                "topic_id": "setting_rules",
                "status": "ready",
                "content_hash": "sha256:rules",
            },
            {
                "topic_id": "actors",
                "status": "ready",
                "content_hash": "sha256:old-actors",
            },
        ],
    )

    mismatch = guard.publication_review_report("run:1")
    assert mismatch["publishable"] is False
    assert mismatch["hash_mismatch_topic_ids"] == ["actors"]

    _install(
        monkeypatch,
        results,
        [
            {
                "topic_id": "setting_rules",
                "status": "ready",
                "content_hash": "sha256:rules",
            },
            {
                "topic_id": "actors",
                "status": "ready",
                "content_hash": "sha256:actors",
            },
        ],
    )
    accepted = guard.publication_review_report("run:1")
    assert accepted["publishable"] is True
    assert accepted["hash_mismatch_topic_ids"] == []


def _accepted(*topic_ids: str) -> list[dict]:
    return [{"topic_id": topic_id, "status": "accepted", "candidate_hash": f"sha256:{topic_id}",
             "validation": {"reason_codes": []}} for topic_id in topic_ids]


def _topic(topic_id: str, content_hash: str, *edited_from: str, **kept) -> dict:
    return {"topic_id": topic_id, "status": "ready", "content_hash": content_hash,
            "provenance": {"authoring": {"edited_from": list(edited_from)}}, **kept}


def test_publication_accepts_an_authors_edit_of_the_accepted_version(monkeypatch: pytest.MonkeyPatch) -> None:
    results = _accepted("setting_rules", "actors")
    rules = _topic("setting_rules", "sha256:setting_rules")
    _install(monkeypatch, results, [rules, _topic("actors", "sha256:second", "sha256:actors", "sha256:first")])
    assert guard.publication_review_report("run:1")["publishable"] is True

    _install(monkeypatch, results, [rules, _topic("actors", "sha256:second", "sha256:never-accepted")])
    refused = guard.publication_review_report("run:1")
    assert refused["publishable"] is False
    assert refused["hash_mismatch_topic_ids"] == ["actors"]


def test_publication_accepts_a_topic_written_from_what_its_author_has_edited_since(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    results = _accepted("setting_rules", "actors")
    actors = _topic("actors", "sha256:actors", source="ai", dependency_hashes={"setting_rules": "sha256:setting_rules"})
    nodes = ({"topic_id": "setting_rules"}, {"topic_id": "actors", "dependencies": ["setting_rules"]})
    monkeypatch.setattr(guard, "_generation_nodes", lambda _run: nodes)

    _install(monkeypatch, results, [_topic("setting_rules", "sha256:second", "sha256:setting_rules"), actors])
    assert guard.publication_review_report("run:1")["dependency_hash_mismatches"] == []

    _install(monkeypatch, results, [_topic("setting_rules", "sha256:second"), actors])
    refused = guard.publication_review_report("run:1")["dependency_hash_mismatches"]
    assert [row["topic_id"] for row in refused] == ["actors"]
