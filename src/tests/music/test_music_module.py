"""What Music declares, and that a local installation runs it."""
from __future__ import annotations

from app.config.runtime import RuntimeConfig
from app.jobs.models import ResourceClass
from app.runtime.feature_catalog import enabled_feature_ids, load_feature


def test_the_module_declares_its_jobs_and_where_they_run() -> None:
    feature = load_feature("music")
    assert feature.tier == "platform"
    assert {spec.type: spec.resource_class for spec in feature.job_handlers} == {
        "music.generate": ResourceClass.GPU_MUSIC, "music.analyze": ResourceClass.GPU_MUSIC,
        "music.import": ResourceClass.CPU, "music.export": ResourceClass.CPU, "music.lyrics": ResourceClass.GPU_LLM,
        "music.separate": ResourceClass.GPU_AUDIO, "music.style": ResourceClass.GPU_MUSIC,
        "music.words": ResourceClass.GPU_AUDIO, "music.sing": ResourceClass.GPU_AUDIO,
    }


def test_a_local_installation_runs_the_module_unless_it_is_switched_off() -> None:
    assert "music" in enabled_feature_ids(RuntimeConfig.from_environment({}))
    assert "music" not in enabled_feature_ids(RuntimeConfig.from_environment({"OMNIX_FEATURES_DISABLED": "music"}))
