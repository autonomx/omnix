from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from app.apps.rpg.genesis.worlds import generation_compilation, launch_repair_service
from app.apps.rpg.genesis.worlds.generation_publication import WorldGenerationPublication


class _Document:
    def model_dump(self, *, mode: str) -> dict:
        assert mode == "json"
        return {"kind": "revision"}


class _Release:
    artifact_stage = "playtested"
    runtime_seed = {"content_hash": "sha256:runtime"}
    materialization = {"content_hash": "sha256:materialization"}
    playtest_report = {"content_hash": "sha256:playtest"}

    def model_dump(self, *, mode: str) -> dict:
        assert mode == "json"
        return {"kind": "release"}


def _publication() -> WorldGenerationPublication:
    return WorldGenerationPublication(
        world_revision=_Document(),  # type: ignore[arg-type]
        world_release=_Release(),  # type: ignore[arg-type]
        certification={
            "launch_ready": True,
            "missing_requirements": [],
            "consistency_report": {
                "passed": True,
                "issues": [],
                "patches": [],
                "checks": {},
            },
        },
    )


def _review_result(*, severity: str, code: str) -> dict:
    return {
        "topic_id": "actors",
        "status": "accepted",
        "validation": {
            "waiver_status": "active",
            "outstanding_findings": [
                {
                    "code": code,
                    "severity": severity,
                    "item_id": "ent:actor:001",
                    "message": "Retained finding.",
                }
            ],
            "waiver": {
                "status": "active",
                "reason": "Reviewed by the Game Master.",
                "accepted_by": "local-game-master",
                "accepted_at": "2026-07-27T23:00:00+00:00",
            },
        },
    }


def test_warning_waiver_remains_visible_without_blocking_certification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        generation_compilation,
        "compile_world_generation_publication",
        lambda **_kwargs: _publication(),
    )

    artifact = generation_compilation.compile_world_generation_certified_artifact(
        run={"run_id": "run:1", "graph": {}},
        world={"id": "world:1"},
        topic_rows=[],
        review_results=[_review_result(severity="warning", code="style_repetition")],
        revision=1,
    )

    policy = artifact.certification["finding_waiver_policy"]
    assert artifact.certification["launch_ready"] is True
    assert policy["passed"] is True
    assert policy["active_waiver_count"] == 1
    assert policy["active_waivers"][0]["reason"] == "Reviewed by the Game Master."


def test_error_waiver_marks_certification_not_launch_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        generation_compilation,
        "compile_world_generation_publication",
        lambda **_kwargs: _publication(),
    )

    artifact = generation_compilation.compile_world_generation_certified_artifact(
        run={"run_id": "run:1", "graph": {}},
        world={"id": "world:1"},
        topic_rows=[],
        review_results=[
            _review_result(severity="error", code="semantic_contradiction")
        ],
        revision=1,
    )

    policy = artifact.certification["finding_waiver_policy"]
    assert artifact.certification["launch_ready"] is False
    assert "finding_waiver_policy" in artifact.certification["missing_requirements"]
    assert policy["passed"] is False
    assert policy["invalid_waivers"][0]["policy_reason"] == "severity_not_waivable"


def test_an_accepted_concentration_reaches_the_publication_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    published: list[dict] = []

    def publish(**kwargs):
        published.append(kwargs["run"])
        return _publication()

    monkeypatch.setattr(generation_compilation, "compile_world_generation_publication", publish)
    review = _review_result(severity="error", code="suspicious_reference_concentration")
    review["validation"]["outstanding_findings"][0]["field_id"] = "patron_id"
    run = {"run_id": "run:1", "graph": {}, "context": {"generation_context": {"starting_location": "place:1"}}}

    artifact = generation_compilation.compile_world_generation_certified_artifact(
        run=run, world={"id": "world:1"}, topic_rows=[], review_results=[review], revision=1,
    )

    assert artifact.certification["launch_ready"] is True
    assert published[0]["context"]["generation_context"] == {
        "starting_location": "place:1",
        "accepted_reference_concentrations": [{"topic_id": "actors", "field_id": "patron_id"}],
    }
    assert "accepted_reference_concentrations" not in run["context"]["generation_context"]


def test_preparing_a_published_world_s_openings_keeps_what_its_reviewer_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Making its openings playable compiles the world again: refused there, a published world couldn't be played."""

    review = _review_result(severity="error", code="suspicious_reference_concentration")
    review["validation"]["outstanding_findings"][0]["field_id"] = "patron_id"
    run = {"run_id": "run:1", "draft_revision": 1, "graph": {}, "context": {}}
    images = {"image:1": {"asset_id": "asset:1"}}
    work = SimpleNamespace(
        world_scenarios=SimpleNamespace(get_world=lambda _context, _world, for_update: {"id": "world:1", "source_mode": "hybrid"}),
        world_library=SimpleNamespace(list_generation_runs=lambda _context, world_id, limit: [run]),
        world_generation=SimpleNamespace(
            list_topics=lambda _context, world_id, draft_revision: [],
            list_topic_results=lambda _context, run_id: [review] if run_id == "run:1" else [],
        ),
        connection=SimpleNamespace(execute=lambda *_args: SimpleNamespace(fetchone=lambda: (1,))),
    )

    @contextmanager
    def unit_of_work(_database=None):
        yield work

    class _Compiled(Exception):
        pass

    def publish(**kwargs):
        raise _Compiled(kwargs)

    monkeypatch.setattr(launch_repair_service, "unit_of_work", unit_of_work)
    monkeypatch.setattr(launch_repair_service, "current_tenant", lambda: SimpleNamespace(workspace_id="workspace:local"))
    monkeypatch.setattr(launch_repair_service, "approved_world_asset_bindings", lambda *_args: images)
    monkeypatch.setattr(launch_repair_service, "compile_world_generation_publication", publish)

    with pytest.raises(_Compiled) as compiled:
        launch_repair_service._publish_repaired_world("world:1", starting_location_id="place:1", database=None)

    asked = compiled.value.args[0]
    assert asked["run"]["context"]["generation_context"]["accepted_reference_concentrations"] == [
        {"topic_id": "actors", "field_id": "patron_id"}]
    assert asked["asset_bindings"] == images


@pytest.mark.parametrize(("lineage", "launch_ready", "kept"), [
    ({"world_bundle_import": {"source_world_id": "world:1"}}, True, [{"topic_id": "actors", "field_id": "patron_id"},
                                                                     {"topic_id": "places", "field_id": "owner_id"}]),
    ({"world_bundle_import": {"source_world_id": "world:1"}}, False, [{"topic_id": "places", "field_id": "owner_id"}]),
    ({}, True, [{"topic_id": "places", "field_id": "owner_id"}]),
])
def test_a_world_that_came_published_in_a_bundle_isnt_refused_for_what_its_reviewer_passed(
    monkeypatch: pytest.MonkeyPatch, lineage: dict, launch_ready: bool, kept: list,
) -> None:
    """A bundle carries the run and not its reviews: a world brought in could be played, and never be repaired."""

    run = {"run_id": "run:1", "world_id": "world:1", "lineage": lineage,
           "graph": {"nodes": [{"topic_id": "actors", "metadata": {"field_definitions": [{"field_id": "patron_id"}]}},
                               {"topic_id": "places"}]},
           "context": {"generation_context": {"accepted_reference_concentrations": [
               {"topic_id": "places", "field_id": "owner_id"}]}}}
    work = SimpleNamespace(connection=object(), world_generation=SimpleNamespace(
        list_topic_results=lambda _context, run_id: []))
    monkeypatch.setattr(launch_repair_service.world_documents, "has_launch_ready_release", lambda *_args: launch_ready)

    seen = launch_repair_service._as_reviewed(work, SimpleNamespace(workspace_id="workspace:local"), run)

    accepted = seen["context"]["generation_context"]["accepted_reference_concentrations"]
    assert sorted(accepted, key=lambda row: row["topic_id"]) == kept


def test_what_a_reviewer_accepts_joins_what_the_run_already_holds() -> None:
    """A world brought in and reviewed again keeps both; an exported run carries them so (``world_bundle_export``)."""

    known = {"topic_id": "places", "field_id": "owner_id"}
    run = {"context": {"tone": "dry", "generation_context": {"accepted_reference_concentrations": [known]}}}
    kept = generation_compilation._accepting(run, [known, {"topic_id": "actors", "field_id": "patron_id"}])["context"]
    assert kept["tone"] == "dry"
    assert kept["generation_context"]["accepted_reference_concentrations"] == [
        known, {"topic_id": "actors", "field_id": "patron_id"}]
