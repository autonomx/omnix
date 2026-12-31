"""A release keeps whether each audit passed and how often it found what, never every finding (Hollowmere's 1.8 MB)."""
from __future__ import annotations

import json

from app.apps.rpg.genesis.worlds.release_certification import kept_certification
from app.apps.rpg.genesis.worlds.service import compile_world_release, compile_world_revision


def _issues(code: str, count: int) -> list[dict[str, object]]:
    return [{"code": code, "message": "long " * 200, "evidence": {"n": n}} for n in range(count)]


def _certification() -> dict[str, object]:
    advisory = {"schema_version": "rpg_world_advisory_audits_v1", "failed_report_ids": ["local_markets"],
                "reports": {"local_markets": {"passed": False, "issues": _issues("too_few", 40) + _issues("odd", 2)},
                            "ordinary_life": {"passed": True, "issues": []}}}
    return {
        "launch_ready": True, "missing_requirements": [], "consistency_report": {"passed": True, "issues": []},
        "starter_bubble_release": {"passed": True, "materialization": {"hub_location_id": "loc:a"}},
        "advisory_audits": advisory,
        "post_normalisation_audits": {"passed": True, "issues": [], "failed_report_ids": [],
                                      "reports": {"spatial_reachability": {"passed": True, "issues": _issues("far", 3)}},
                                      "advisory_audits": advisory},
        "audit_stages": {"passed": True, "pre_repair": {"passed": False, "issues": _issues("raw", 5)},
                         "repair_delta": {"resolved": _issues("raw", 5), "resolved_count": 5}},
    }


def test_findings_are_counted_and_what_is_read_later_is_kept_whole() -> None:
    whole = _certification()
    kept = kept_certification(whole)
    for key in ("launch_ready", "missing_requirements", "consistency_report", "starter_bubble_release"):
        assert kept[key] == whole[key]
    assert kept["advisory_audits"] == {
        "schema_version": "rpg_world_advisory_audits_v1", "failed_report_ids": ["local_markets"],
        "reports": {"local_markets": {"passed": False, "issue_counts": {"odd": 2, "too_few": 40}},
                    "ordinary_life": {"passed": True}}}
    assert kept["post_normalisation_audits"]["passed"] is True
    assert kept["post_normalisation_audits"]["reports"] == {
        "spatial_reachability": {"passed": True, "issue_counts": {"far": 3}}}
    assert kept["audit_stages"]["pre_repair"] == {"passed": False, "issue_counts": {"raw": 5}}
    assert kept["audit_stages"]["repair_delta"] == {"resolved_count": 5}
    assert len(json.dumps(kept)) < 2_000 < len(json.dumps(whole)) / 20


def test_cutting_down_twice_changes_nothing() -> None:
    once = kept_certification(_certification())
    assert kept_certification(once) == once
    assert kept_certification(None) == {}


def test_every_release_is_compiled_with_the_short_one_however_long_the_one_it_is_made_from() -> None:
    revision = compile_world_revision(world_id="w", revision=1, title="W", canon={}, entity_manifest={}, topology={})
    first = compile_world_release(revision, release=1, certification=_certification())
    second = compile_world_release(revision, release=2, certification={**first.certification, "drawn": "loc:b"})
    assert first.certification == kept_certification(_certification())
    assert second.certification == {**first.certification, "drawn": "loc:b"}
