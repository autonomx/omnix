"""What a shared server closes and what it offers instead (cloud hosting plan 5.2, 5.4)."""
from __future__ import annotations

import pytest

from app.runtime import config as runtime_config
from app.settings import cloud
from app.settings.registry import CORE_SETTING_SPECS, core_setting_specs


@pytest.fixture
def cloud_profile(monkeypatch):
    monkeypatch.setattr(runtime_config, "_process_config", None)
    monkeypatch.setenv("OMNIX_PROFILE", "cloud")


@pytest.fixture
def local_profile(monkeypatch):
    monkeypatch.setattr(runtime_config, "_process_config", None)
    monkeypatch.delenv("OMNIX_PROFILE", raising=False)


def _specs():
    return {spec.key: spec for spec in core_setting_specs()}


def test_a_new_cloud_workspace_starts_on_openrouter_with_data_collection_denied(cloud_profile) -> None:
    specs = _specs()
    assert specs["provider"].default == "openrouter"
    assert specs["openrouter"].default["model"] == cloud.DEFAULT_CHAT_MODEL
    assert specs["openrouter"].default["data_collection"] == "deny"
    assert "api_key" not in specs["openrouter"].default
    assert specs["audio_provider_tts"].default == cloud.CLOUD_TTS_PROVIDER
    assert specs["audio_provider_stt"].default == cloud.CLOUD_STT_PROVIDER
    for key in ("tts_worker_url", "stt_worker_url", "image_worker_url", "lmstudio", "llamacpp"):
        assert specs[key].writable is False, key


def test_a_local_installation_keeps_its_settings(local_profile) -> None:
    assert core_setting_specs() is CORE_SETTING_SPECS
    assert all(spec.validator is None for spec in CORE_SETTING_SPECS)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("provider", "claude_cli"),
        ("provider", "llm:lmstudio"),
        ("provider", "chatgpt_codex"),
        ("provider", "openai_compatible"),
        ("openrouter", {"model": "x", "base_url": "http://127.0.0.1:5432"}),
        ("openrouter", {"data_collection": "sometimes"}),
        ("audio_provider_tts", "faster-qwen3-tts"),
        ("audio_provider_stt", "parakeet"),
    ],
)
def test_closed_choices_are_refused_on_save(cloud_profile, key, value) -> None:
    with pytest.raises(cloud.CloudSettingRefused):
        _specs()[key].validator(value)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("provider", "openrouter"),
        ("provider", "llm:cerebras"),
        ("openrouter", {"model": "anthropic/claude-haiku-4.5", "data_collection": "allow"}),
        ("audio_provider_tts", cloud.CLOUD_TTS_PROVIDER),
    ],
)
def test_hosted_choices_are_accepted(cloud_profile, key, value) -> None:
    _specs()[key].validator(value)


def test_stored_closed_choices_read_as_the_hosted_ones() -> None:
    view = cloud.cloud_view({
        "provider": "claude_cli",
        "openrouter": {"model": "", "base_url": "http://10.0.0.1", "data_collection": "maybe"},
        "audio_provider_tts": "fish-s2-pro",
        "audio_provider_stt": "parakeet",
        "tts_worker_url": "http://127.0.0.1:5101",
        "image_worker_url": "http://localhost:5401",
    })
    assert view["provider"] == "openrouter"
    assert view["openrouter"] == {"model": cloud.DEFAULT_CHAT_MODEL, "base_url": "https://openrouter.ai/api/v1", "data_collection": "deny"}
    assert (view["audio_provider_tts"], view["audio_provider_stt"]) == (cloud.CLOUD_TTS_PROVIDER, cloud.CLOUD_STT_PROVIDER)
    assert view["tts_worker_url"] == view["stt_worker_url"] == view["image_worker_url"] == ""


def test_a_route_to_a_closed_provider_runs_on_the_workspaces_openrouter_model(cloud_profile) -> None:
    from app.providers.service import _provider_config

    settings = {"provider": "lmstudio", "openrouter": {"model": "m/a", "api_key": "sk-in-settings"}}
    for name in (None, "claude_cli", "llamacpp", "chatgpt_codex", "openai_compatible"):
        provider, config = _provider_config(name, settings, {"api_keys": {"openrouter": "sk-workspace"}})
        assert provider == "openrouter"
        assert config.model == "m/a" and config.api_key == "sk-workspace"
        assert config.extra_params["data_collection"] == "deny"
    # A key typed into a settings document is never used on a shared server; only the sealed one is.
    assert _provider_config("openrouter", settings, {"api_keys": {}})[1].api_key == ""


def test_a_local_route_is_unchanged(local_profile) -> None:
    from app.providers.service import _provider_config

    provider, config = _provider_config("openrouter", {"openrouter": {"model": "m/a", "api_key": "sk"}}, {"api_keys": {}})
    assert provider == "openrouter" and config.api_key == "sk" and "data_collection" not in config.extra_params


def test_the_registry_never_builds_a_closed_provider_on_the_cloud(cloud_profile) -> None:
    from app.providers.exceptions import ProviderRegistrationError
    from app.providers.registry import get_registry

    for name in sorted(cloud.CLOSED_CHAT_PROVIDERS):
        with pytest.raises(ProviderRegistrationError):
            get_registry().create_provider(name)
    listed = {item["name"] for item in get_registry().list_providers()}
    assert listed.isdisjoint(cloud.CLOSED_CHAT_PROVIDERS) and "openrouter" in listed


def test_a_background_catalog_refresh_runs_as_the_calling_workspace(monkeypatch) -> None:
    import threading

    from app.providers import model_catalog
    from app.runtime.tenant_context import pop_tenant, push_tenant, pushed_tenant, tenant_context

    monkeypatch.setattr(model_catalog, "_WINDOWS", {})
    seen, done = [], threading.Event()

    def lookup(_provider_id):
        seen.append(pushed_tenant())
        done.set()
        return None

    context = tenant_context(user_id="user:a", workspace_id="workspace:a", membership_id="m:a", roles=("owner",))
    token = push_tenant(context)
    try:
        model_catalog.advertised_context_window("openrouter-test", "m", provider_lookup=lookup)
    finally:
        pop_tenant(token)
    assert done.wait(5) and seen == [context]
