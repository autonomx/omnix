"""A world's pictures are painted as a batch: the first must not free the model the rest need."""
from __future__ import annotations

from contextlib import nullcontext
from types import SimpleNamespace

from app.apps.rpg.genesis.worlds import world_image_jobs, world_images
from app.platform.image.contracts import ImageGenerateInput
from app.settings import effective_defaults


def _target(name: str) -> dict:
    return {"target_id": f"world:{name}", "target_type": "world", "entity_id": name, "role": "cover", "metadata": {},
            "suggested_prompt": name, "source_content_hash": "sha256:x"}


def test_a_world_batch_keeps_the_model_loaded_whatever_the_profile_says(monkeypatch):
    payloads: list[dict] = []

    def job(*, owner_id, payload, job_store):
        payloads.append(payload)
        return SimpleNamespace(id=f"job:{len(payloads)}", status="queued")

    work = SimpleNamespace(connection=SimpleNamespace(execute=lambda *_: None), commit=lambda: None)
    monkeypatch.setattr(world_images, "unit_of_work", lambda _database: nullcontext(work))
    monkeypatch.setattr(world_images, "require_world_writable", lambda *_: None)
    monkeypatch.setattr(world_images, "default_job_store", lambda: None)
    monkeypatch.setattr(world_images, "current_tenant", lambda: SimpleNamespace(user_id="u", workspace_id="w"))
    monkeypatch.setattr(world_image_jobs, "create_world_image_job", job)
    targets = [_target("cover"), _target("banner")]
    world_images.generate_world_images("world:w", target_ids=[row["target_id"] for row in targets],
                                       target_reader=lambda _world, database=None: {"targets": targets})
    assert len(payloads) == 2

    profile = effective_defaults.SettingsProfile()
    assert profile.image.unload_after_generation is True
    monkeypatch.setattr(effective_defaults, "load_effective_profile", lambda: profile)
    for payload in payloads:
        sent = effective_defaults.apply_job_defaults({"module": "image-generation", "type": "image.generate", "input_payload": payload})
        assert ImageGenerateInput.model_validate(sent["input_payload"]).unload_after_generation is False
