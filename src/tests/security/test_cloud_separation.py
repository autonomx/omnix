"""A shared server closes what acts as the server and keeps each account's voices apart (cloud hosting plan 5.4-5.6)."""
from __future__ import annotations

import ipaddress
import json
from pathlib import Path

import pytest

from app.config.cloud import CLOSED_ASSISTANT_TOOLS, CLOSED_FEATURES
from app.config.runtime import RuntimeConfig
from app.runtime import config as runtime_config
from app.runtime.tenant_context import TenantContext, pop_tenant, push_tenant


@pytest.fixture
def cloud_profile(monkeypatch):
    monkeypatch.setattr(runtime_config, "_process_config", None)
    monkeypatch.setenv("OMNIX_PROFILE", "cloud")


@pytest.fixture
def local_profile(monkeypatch):
    monkeypatch.setattr(runtime_config, "_process_config", None)
    monkeypatch.delenv("OMNIX_PROFILE", raising=False)


@pytest.fixture
def workspace():
    token = push_tenant(TenantContext(user_id="user:a", workspace_id="workspace:a", membership_id="m:a",
                                      roles=frozenset({"owner"})))
    yield
    pop_tenant(token)


# --- What does not start -------------------------------------------------------------------------------------------

def _config(**env: str) -> RuntimeConfig:
    return RuntimeConfig.from_environment({"OMNIX_FEATURES": "all", **env})


def test_the_cloud_refuses_to_start_closed_features() -> None:
    from app.runtime.feature_catalog import enabled_feature_ids

    with pytest.raises(ValueError, match="OMNIX_FEATURES_DISABLED"):
        enabled_feature_ids(_config(OMNIX_PROFILE="cloud"))


def test_the_cloud_starts_with_the_closed_features_disabled() -> None:
    from app.runtime.feature_catalog import enabled_feature_ids

    started = enabled_feature_ids(_config(OMNIX_PROFILE="cloud", OMNIX_FEATURES_DISABLED=",".join(sorted(CLOSED_FEATURES))))
    assert not set(started) & CLOSED_FEATURES
    assert {"chat", "characters", "rpg", "story", "live-voice"} <= set(started)


def test_a_local_installation_starts_every_released_feature() -> None:
    from app.runtime.feature_catalog import UNRELEASED_FEATURES, enabled_feature_ids

    assert CLOSED_FEATURES - UNRELEASED_FEATURES <= set(enabled_feature_ids(_config()))


def test_the_assistant_offers_no_server_connectors_on_the_cloud(cloud_profile) -> None:
    from app.platform.assistant_tools.registry import default_assistant_tools

    assert not {tool.id for tool in default_assistant_tools()} & CLOSED_ASSISTANT_TOOLS


def test_a_closed_connector_is_blocked_even_when_asked_for_by_name(cloud_profile) -> None:
    from app.platform.assistant_tools.executor import _dispatch
    from app.platform.assistant_tools.models import AssistantToolRequest

    result = _dispatch(AssistantToolRequest(tool_id="browser", action_id="open"), "low")
    assert result.error == "tool_not_offered"
    assert result.state_changed is False


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.5", "192.168.1.2", "172.17.0.1", "100.64.0.1", "::1"])
def test_every_outbound_address_is_strict_on_the_cloud(cloud_profile, monkeypatch, address) -> None:
    from app.security import url_policy

    monkeypatch.setattr(url_policy, "allowed_private_networks", lambda: [])
    with pytest.raises(url_policy.UrlPolicyError):
        url_policy.check_address(ipaddress.ip_address(address))


def test_a_public_address_is_allowed_on_the_cloud(cloud_profile) -> None:
    from app.security import url_policy

    url_policy.check_address(ipaddress.ip_address("104.18.2.1"))


def test_image_generation_is_not_built_on_the_cloud(cloud_profile) -> None:
    from app.platform.image.lifecycle import _build_provider

    with pytest.raises(RuntimeError, match="image_generation_not_offered"):
        _build_provider("flux_klein")


def test_scene_pictures_are_off_on_the_cloud(cloud_profile) -> None:
    from app.apps.rpg.narration.visual.providers.registry import build_visual_provider

    key, _provider = build_visual_provider({"visual_provider": "comfyui"})
    assert key == "disabled"


# --- The database role ---------------------------------------------------------------------------------------------

class _Role:
    def __init__(self, row):
        self.row = row

    def connection(self):
        role = self

        class _Connection:
            def __enter__(self):
                return self

            def __exit__(self, *_exc):
                return False

            def execute(self, _sql):
                class _Cursor:
                    def fetchone(self):
                        return role.row
                return _Cursor()

        return _Connection()


@pytest.mark.parametrize("row", [("postgres", True, False), ("owner", False, True), None])
def test_the_cloud_refuses_a_role_that_skips_row_level_security(row) -> None:
    from app.composition.production import assert_cloud_database_role

    with pytest.raises(RuntimeError, match="omnix_app"):
        assert_cloud_database_role(_Role(row))


def test_the_cloud_accepts_the_runtime_role() -> None:
    from app.composition.production import assert_cloud_database_role

    assert_cloud_database_role(_Role(("omnix_app", False, False)))


# --- Voices --------------------------------------------------------------------------------------------------------

@pytest.fixture
def library(tmp_path, monkeypatch):
    """A voice folder with the owner's own clone, a real person's, a hand-listed voice and a shared designed one."""
    root = tmp_path / "voice_clones"
    root.mkdir()
    for stem in ("Owner", "Famous-Person", "Listed-By-Hand", "Brother-Static"):
        (root / f"{stem}.wav").write_bytes(b"RIFF0000WAVE")
        (root / f"{stem}.json").write_text(json.dumps({"ref_text": f"{stem} speaking"}), encoding="utf-8")
    (root / "casting.json").write_text(json.dumps({"voices": {
        "default": {"castable": True},
        "Listed-By-Hand": {"castable": True, "description": "a man"},
        "Famous-Person": {"castable": False, "source": "designed"},
        "Brother-Static": {"castable": True, "description": "a sing-song man", "source": "designed"},
    }}), encoding="utf-8")
    from app.assets import canonical_voice_clones
    from app.providers import voice_references

    monkeypatch.setattr(canonical_voice_clones, "canonical_voice_clone_root", lambda: root)
    monkeypatch.setattr(voice_references, "VOICE_CLONES_DIR", str(root))
    return root


def test_only_shared_designed_voices_are_offered_on_the_cloud(cloud_profile, library) -> None:
    from app.assets.canonical_voice_clones import cloud_shared_voice_ids, discover_canonical_voice_clone_assets

    assert cloud_shared_voice_ids() == {"brother-static"}
    assert [asset.id for asset in discover_canonical_voice_clone_assets()] == ["voice-cloning:Brother-Static"]


def test_a_local_installation_lists_its_whole_library(local_profile, library) -> None:
    from app.assets.canonical_voice_clones import cloud_shared_voice_ids, discover_canonical_voice_clone_assets

    assert cloud_shared_voice_ids() is None
    assert len(discover_canonical_voice_clone_assets()) == 4


def test_the_casting_catalog_offers_only_shared_voices_on_the_cloud(cloud_profile, library) -> None:
    from app.platform.voice import voice_casting

    voices = voice_casting.offered_voices(("owner",), root=library)
    assert {voice["voice_id"] for voice in voices} == {"default", "Brother-Static"}


def test_the_shared_folder_is_read_only_on_the_cloud(cloud_profile, library) -> None:
    from app.platform.voice import voice_casting

    with pytest.raises(PermissionError):
        voice_casting.list_castable("Owner", name="Owner", description="mine", root=library)
    with pytest.raises(PermissionError):
        voice_casting.unlist_castable("Brother-Static", root=library)


def test_speech_never_falls_back_to_another_file_on_the_cloud(cloud_profile, library, monkeypatch) -> None:
    from app import assets
    from app.providers import voice_references

    class _NoAssets:
        def get_asset(self, _asset_id):
            return None

    monkeypatch.setattr(assets, "default_asset_store", lambda: _NoAssets())
    assert voice_references.clone_reference("Owner") == (None, "")
    assert voice_references.clone_reference("Famous-Person") == (None, "")
    assert voice_references.clone_reference(None) == (None, "")
    path, _transcript = voice_references.clone_reference("Brother-Static")
    assert Path(path).name == "Brother-Static.wav"
    assert {speaker["id"] for speaker in voice_references.clone_speakers()} == {"default", "Brother-Static"}


def test_speech_reads_the_workspaces_own_voice_on_the_cloud(cloud_profile, library, monkeypatch, tmp_path) -> None:
    from app import assets
    from app.assets.models import AssetRecord, AssetType
    from app.providers import voice_references

    clip = tmp_path / "mine.wav"
    clip.write_bytes(b"RIFF0000WAVE")
    asked: list[str] = []

    class _Store:
        def get_asset(self, asset_id):
            asked.append(asset_id)
            return AssetRecord(id=asset_id, module="voice-cloning", type=AssetType.VOICE_PROFILE,
                               mime_type="audio/wav", storage_path=str(clip),
                               metadata={"reference_text": "my own words"}, created_at="2026-12-17T00:00:00Z")

    monkeypatch.setattr(assets, "default_asset_store", lambda: _Store())
    assert voice_references.clone_reference("Mine-1a2b") == (str(clip), "my own words")
    assert asked == ["voice-cloning:Mine-1a2b"]


def test_a_cloud_clone_is_written_to_the_workspaces_folder(cloud_profile, workspace, tmp_path, monkeypatch) -> None:
    from app.platform.voice import jobs

    monkeypatch.setattr(jobs, "resources_data_root", lambda: tmp_path)
    assert jobs._voice_clone_dir() == tmp_path / "workspace_voices" / "workspace-a"
    marked = jobs._workspace_voice_id("Narrator")
    assert marked.startswith("Narrator-") and marked != "Narrator"


def test_a_cloud_clone_without_a_workspace_is_refused(cloud_profile) -> None:
    from app.platform.voice import jobs

    with pytest.raises(PermissionError):
        jobs._voice_clone_dir()


def test_a_local_clone_keeps_the_library(local_profile) -> None:
    from app.platform.voice import jobs
    from app.runtime.paths import VOICE_CLONES_DIR

    assert jobs._voice_clone_dir() == Path(VOICE_CLONES_DIR)
    assert jobs._workspace_voice_id("Narrator") == "Narrator"


def test_a_workspaces_new_blob_lives_in_its_own_folder(workspace) -> None:
    from app.persistence.shared_asset_store import PostgresSharedAssetStoreAdapter

    assert PostgresSharedAssetStoreAdapter._workspace_segment() == "workspace-a/"


def test_the_installations_blob_keys_are_unchanged() -> None:
    from app.persistence.shared_asset_store import PostgresSharedAssetStoreAdapter

    assert PostgresSharedAssetStoreAdapter._workspace_segment() == ""


def test_no_program_an_account_names_runs_on_the_cloud(cloud_profile) -> None:
    """A Codex or Claude path is the account's setting: on a shared server it names nothing that runs (review r1)."""
    import sys

    from fastapi import HTTPException

    from app.composition.gateway.kernel_routes import _codex_path_off_cloud
    from app.providers.chatgpt_codex_provider import ChatGPTCodexProvider
    from app.providers.claude_cli_provider import resolve_claude_executable

    assert ChatGPTCodexProvider._resolve_executable(sys.executable) is None
    assert resolve_claude_executable(sys.executable) is None
    assert ChatGPTCodexProvider.auth_status(sys.executable)["installed"] is False
    with pytest.raises(HTTPException) as refused:
        _codex_path_off_cloud()
    assert refused.value.status_code == 404


def test_a_local_installation_still_finds_its_programs(local_profile) -> None:
    import sys

    from app.providers.chatgpt_codex_provider import ChatGPTCodexProvider
    from app.providers.claude_cli_provider import resolve_claude_executable

    assert ChatGPTCodexProvider._resolve_executable(sys.executable)
    assert resolve_claude_executable(sys.executable)


def test_a_job_no_cloud_worker_takes_is_refused_when_submitted(cloud_profile) -> None:
    """Local-model work (audio tools, images) would wait for ever on a shared server (review r1)."""
    from app.errors import DependencyUnavailable
    from app.jobs.models import CreateJobRequest
    from app.persistence.job_store import _refuse_closed_resources_on_cloud

    with pytest.raises(DependencyUnavailable) as refused:
        _refuse_closed_resources_on_cloud(CreateJobRequest(module="voice", type="voice.separate", resource_class="gpu:audio"))
    assert refused.value.code == "not_offered_on_this_server"
    for job_type in ("models.install", "models.remove", "models.verify"):  # review r2: not through /api/jobs either
        with pytest.raises(DependencyUnavailable):
            _refuse_closed_resources_on_cloud(CreateJobRequest(module="voice", type=job_type, resource_class="cpu"))
    for resource in ("gpu:tts", "gpu:stt", "gpu:llm", "network", "cpu"):
        _refuse_closed_resources_on_cloud(CreateJobRequest(module="voice", type="tts.synthesize", resource_class=resource))


def test_a_local_installation_queues_every_kind_of_job(local_profile) -> None:
    from app.jobs.models import CreateJobRequest
    from app.persistence.job_store import _refuse_closed_resources_on_cloud

    _refuse_closed_resources_on_cloud(CreateJobRequest(module="voice", type="voice.separate", resource_class="gpu:audio"))


def test_model_packs_are_never_installed_on_the_cloud(cloud_profile, monkeypatch) -> None:
    from fastapi import HTTPException

    from app.models import packs
    from app.platform.voice.model_pack_routes import _require_desktop

    monkeypatch.setattr(packs, "desktop_mode", lambda: True)
    with pytest.raises(HTTPException) as refused:
        _require_desktop()
    assert refused.value.status_code == 404


# --- Work handed to other threads runs as the account that started it ---------------------------------------------

def _tenant(name: str) -> TenantContext:
    return TenantContext(user_id=f"user:{name}", workspace_id=f"workspace:{name}", membership_id=f"m:{name}",
                         roles=frozenset({"owner"}))


def test_a_streamed_chat_reply_runs_as_the_account_that_opened_it(workspace) -> None:
    """The streamed turn's producer thread ran with no tenant: on a server it fell to the installation's (5.6)."""
    import asyncio

    from app.platform.chat.live_chat_async_sse_bridge import eager_async_sse_stream
    from app.runtime.tenant_context import pushed_tenant

    async def collect() -> list:
        tenant = pushed_tenant()
        stream = eager_async_sse_stream(lambda: iter([tenant and tenant.workspace_id, _seen()]))
        return [item async for item in stream]

    def _seen():
        seen = pushed_tenant()
        return seen.workspace_id if seen is not None else None

    assert asyncio.run(collect()) == ["workspace:a", "workspace:a"]


@pytest.mark.parametrize("module_name, kick, loop", [
    ("app.apps.rpg.genesis.worlds.generation_worker", "kick_world_generation_worker", "_worker_pool_loop"),
    ("app.apps.rpg.genesis.worlds.progressive_materialization_worker", "kick_materialization_worker", "_worker_loop"),
])
def test_world_workers_run_one_pool_per_account_as_that_account(monkeypatch, module_name, kick, loop) -> None:
    """A pool claims through its tenant's row-level security: one started as the installation never ran an
    account's world, and one shared pool would have run only the first account's."""
    import importlib
    import threading

    from app.runtime.tenant_context import pushed_tenant

    module = importlib.import_module(module_name)
    release, ran = threading.Event(), []

    def fake_loop(*args) -> None:
        seen = pushed_tenant()
        ran.append((seen.workspace_id if seen else None, args[-1]))
        release.wait(5)
        with module._worker_lock:
            module._active_workspaces.discard(args[-1])

    monkeypatch.setattr(module, loop, fake_loop)
    monkeypatch.setattr(module, "_active_workspaces", set())
    started = []
    for name in ("a", "a", "b"):
        token = push_tenant(_tenant(name))
        try:
            started.append(getattr(module, kick)())
        finally:
            pop_tenant(token)
    try:
        assert started == [True, False, True]
        for _ in range(100):
            if len(ran) == 2:
                break
            threading.Event().wait(0.02)
        assert sorted(ran) == [("workspace:a", "workspace:a"), ("workspace:b", "workspace:b")]
    finally:
        release.set()


def test_a_pool_a_request_starts_carries_its_workspace_and_nothing_else_of_the_request(workspace) -> None:
    """Review r3: a copy of the request's context took its principal and request id into a pool that outlives it."""
    import contextvars

    from app.runtime.tenant_context import pushed_tenant, tenant_only_context

    marker = contextvars.ContextVar("request_marker", default=None)
    marker.set("request-1")
    pool = tenant_only_context()
    assert pool.run(lambda: (pushed_tenant().workspace_id, marker.get())) == ("workspace:a", None)


def test_every_workspaces_world_pools_together_stay_within_the_servers_limit(monkeypatch) -> None:
    """Review r3: with one pool per workspace, a pool's own limit no longer bounded the server."""
    import threading
    import time

    from app.apps.rpg.genesis.worlds import generation_worker as worker
    from app.runtime.tenant_context import pushed_tenant

    lock, running, peak, left = threading.Lock(), [0], [0], {"workspace:a": 3, "workspace:b": 3}

    def one_job(**_kwargs):
        workspace = pushed_tenant().workspace_id
        with lock:
            if left[workspace] == 0:
                return None
            left[workspace] -= 1
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        time.sleep(0.05)
        with lock:
            running[0] -= 1
        return {"status": "completed"}

    monkeypatch.setenv("OMNIX_RPG_WORLD_GENERATION_WORKERS", "1")
    monkeypatch.setattr(worker, "run_world_generation_worker_once", one_job)
    monkeypatch.setattr(worker, "_recover_interrupted_jobs", lambda **_: {"discarded": 0, "requeued": 0})
    monkeypatch.setattr(worker, "_DAG_IDLE_POLL_SECONDS", 0.01)
    monkeypatch.setattr(worker, "_active_workspaces", set())
    monkeypatch.setattr(worker, "_SERVER_SLOTS", worker._ServerSlots())
    for name in ("a", "b"):
        token = push_tenant(_tenant(name))
        try:
            assert worker.kick_world_generation_worker() is True
        finally:
            pop_tenant(token)
    deadline = time.monotonic() + 10
    while worker._active_workspaces and time.monotonic() < deadline:
        time.sleep(0.02)
    assert not worker._active_workspaces
    assert left == {"workspace:a": 0, "workspace:b": 0}
    assert peak[0] == 1


def test_one_accounts_long_world_queue_never_holds_the_server_while_anothers_job_waits(monkeypatch) -> None:
    """Review r4: a pool that loops straight back for its next job queues behind another workspace's waiting pool."""
    import threading
    import time

    from app.apps.rpg.genesis.worlds import generation_worker as worker
    from app.runtime.tenant_context import pushed_tenant

    lock, order, left = threading.Lock(), [], {"workspace:a": 6, "workspace:b": 1}
    a_running = threading.Event()

    def one_job(**_kwargs):
        workspace = pushed_tenant().workspace_id
        with lock:
            if left[workspace] == 0:
                return None
            left[workspace] -= 1
        a_running.set()
        time.sleep(0.05)
        with lock:
            order.append(workspace)
        return {"status": "completed"}

    monkeypatch.setenv("OMNIX_RPG_WORLD_GENERATION_WORKERS", "1")
    monkeypatch.setattr(worker, "run_world_generation_worker_once", one_job)
    monkeypatch.setattr(worker, "_recover_interrupted_jobs", lambda **_: {"discarded": 0, "requeued": 0})
    monkeypatch.setattr(worker, "_DAG_IDLE_POLL_SECONDS", 0.01)
    monkeypatch.setattr(worker, "_active_workspaces", set())
    monkeypatch.setattr(worker, "_SERVER_SLOTS", worker._ServerSlots())
    for name in ("a", "b"):
        token = push_tenant(_tenant(name))
        try:
            assert worker.kick_world_generation_worker() is True
        finally:
            pop_tenant(token)
        assert a_running.wait(5)
    deadline = time.monotonic() + 10
    while worker._active_workspaces and time.monotonic() < deadline:
        time.sleep(0.02)
    assert not worker._active_workspaces
    assert left == {"workspace:a": 0, "workspace:b": 0}
    # B asked while A's first job ran: it goes no later than A's second, not after A's whole queue.
    assert order.index("workspace:b") <= 2, order


def test_the_server_slots_are_one_set_held_to_the_strictest_limit_any_pool_brings(monkeypatch) -> None:
    """Review r4: slots were keyed by limit, so pools with different limits would have added up."""
    from app.apps.rpg.genesis.worlds import generation_worker as worker

    monkeypatch.setattr(worker, "_SERVER_SLOTS", worker._ServerSlots())
    assert worker._server_slots(2) is worker._server_slots(1) is worker._server_slots(2)
    assert worker._SERVER_SLOTS._capacity == 1


def test_a_character_id_suffix_that_lands_on_another_accounts_id_is_retried_not_shown(cloud_profile, workspace) -> None:
    """Review r4: a random suffix colliding with someone else's id gave the caller a 409 naming an id they never chose."""
    from types import SimpleNamespace

    from app.platform.characters import CreateCharacterRequest
    from app.platform.characters.repository import CharacterConflictError
    from app.platform.characters.service import CharacterService

    tried: list[str] = []

    class Repository:
        def get(self, _character_id, *, include_archived=False):
            return None

        def create(self, request):
            tried.append(request.id)
            if len(tried) == 1:
                raise CharacterConflictError(f"character already exists: {request.id}")
            return SimpleNamespace(id=request.id)

    created = CharacterService(Repository()).create(CreateCharacterRequest(id="nobody", display_name="Nobody", personality_prompt="Quiet."))
    assert len(tried) == 2 and tried[0] != tried[1]
    assert created.id == tried[1] and created.id.startswith("nobody-")
