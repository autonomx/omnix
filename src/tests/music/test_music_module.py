"""What Music declares, and that it stays off until it is released."""
from __future__ import annotations

from app.jobs.models import ResourceClass
from app.runtime.feature_catalog import UNRELEASED_FEATURES, load_feature


def test_the_module_declares_its_jobs_and_where_they_run() -> None:
    feature = load_feature("music")
    assert feature.tier == "platform"
    assert {spec.type: spec.resource_class for spec in feature.job_handlers} == {
        "music.generate": ResourceClass.GPU_MUSIC, "music.analyze": ResourceClass.GPU_MUSIC,
        "music.import": ResourceClass.CPU, "music.export": ResourceClass.CPU, "music.lyrics": ResourceClass.GPU_LLM,
        "music.separate": ResourceClass.GPU_AUDIO,
    }


def test_the_module_is_unreleased() -> None:
    assert "music" in UNRELEASED_FEATURES
