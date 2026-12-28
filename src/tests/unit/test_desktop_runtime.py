"""The desktop app's backend: environment contract, service boot, and the model services (roadmap §4.2, DT-3.3)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.desktop import env as desktop_env
from app.desktop import service_boot
from app.desktop.env import LaunchConfig, child_environment, service_environment
from app.desktop.services import HEADROOM_BASE_BYTES, HEADROOM_FACTOR, ModelServices, plans
from app.models import catalog as model_catalog

ROOT = Path(__file__).resolve().parents[3]
SECRETS = {"OMNIXDESKTOP_DB_OWNER_PASSWORD": "owner-pw", "OMNIXDESKTOP_DB_APP_PASSWORD": "app-pw",
           "OMNIXDESKTOP_NOTIFY_SECRET": "notify"}


def _config(tmp_path: Path) -> LaunchConfig:
    return LaunchConfig(install_root=tmp_path / "install", data_dir=tmp_path / "data", http_port=43110,
                        pg_port=43111, metrics_port=43112, notify_port=43113,
                        service_ports={"stt": 43121, "tts": 43122, "image": 43123},
                        ffmpeg=tmp_path / "install" / "ffmpeg" / "ffmpeg.exe")


def _inherited() -> dict[str, str]:
    """A developer's shell: their Omnix's variables must not reach the desktop children."""
    return {**SECRETS, "PATH": "C:/dev/bin", "SystemRoot": "C:/Windows", "TEMP": "C:/Temp",
            "OMNIX_DATABASE_URL": "postgresql://dev@127.0.0.1:5432/omnix", "OMNIX_RUN_TOKEN_KEY": "dev-key",
            "OMNIX_AGENT_DEFAULT_REPOSITORY": "F:/LLM/omnix", "PYTHONPATH": "F:/LLM/omnix/src",
            "HF_HUB_CACHE": "C:/Users/dev/.cache/huggingface/hub", "OMNIX_LAUNCHER_KILL_PORT": "1"}


def test_the_gateway_environment_is_the_contract_and_nothing_inherited(tmp_path) -> None:
    config = _config(tmp_path)
    env = child_environment(config, _inherited(), owner=False)
    assert env["OMNIX_DATABASE_URL"] == "postgresql://omnix_app:app-pw@127.0.0.1:43111/omnix"
    assert "OMNIX_MIGRATION_DATABASE_URL" not in env and "OMNIX_RUN_TOKEN_KEY" not in env
    assert "OMNIX_AGENT_DEFAULT_REPOSITORY" not in env and "PYTHONPATH" not in env
    assert env["HF_HUB_CACHE"] == str(config.packs / "models")
    assert env["OMNIX_GATEWAY_TTS_HTTP"] == "1"  # the gateway has no Torch: TTS goes to the service
    assert env["OMNIX_TTS_URL"] == "http://127.0.0.1:43122" and env["OMNIX_STT_URL"] == "http://127.0.0.1:43121"
    assert env["OMNIX_TRADING_PROSPECTIVE_GAP_HANDOFF_IMPORT"] == "0"
    assert env["OMNIX_AGENT_ALLOW_UNSANDBOXED"] == "false"
    assert env["OMNIX_AGENT_RELAY_CONTAINER"] == desktop_env.SANDBOX_RELAY
    assert env["OMNIX_AGENT_BROKER_URL"] == "http://127.0.0.1:43110/api/agent-runs"
    assert env["OMNIX_FFMPEG"].endswith("ffmpeg.exe")
    assert env["OMNIX_ALLOWED_ORIGINS"] == "http://127.0.0.1:43110"
    assert not any(value == "owner-pw" for value in env.values())
    owner = child_environment(config, _inherited(), owner=True)
    assert owner["OMNIX_MIGRATION_DATABASE_URL"].startswith("postgresql://omnix_desktop_owner:owner-pw@")


def test_a_model_service_gets_only_what_it_needs(tmp_path) -> None:
    config = _config(tmp_path)
    sites = [config.packs / "runtimes" / "tts-windows-x64" / "site", config.packs / "runtimes" / "torch-windows-x64" / "site"]
    env = service_environment(config, "tts", service_token="svc-token", site_dirs=sites,
                              model_dir=config.packs / "models" / "snap", inherited=_inherited())
    assert env["OMNIX_SERVICE_TOKEN"] == "svc-token"
    assert env["OMNIX_DATABASE_URL"] == "postgresql://omnix_app:app-pw@127.0.0.1:43111/omnix"
    assert env["OMNIX_TTS_PORT"] == "43122" and env["OMNIX_LAUNCHER_KILL_PORT"] == "0"
    assert env["HF_HUB_OFFLINE"] == "1" and env["OMNIX_TTS_MODEL_DIR"].endswith("snap")
    assert "PYTHONPYCACHEPREFIX" not in env and env["PYTHONDONTWRITEBYTECODE"] == "1"  # it only reads bytecode
    assert env["OMNIX_DESKTOP_SITE_DIRS"].split(";" if sys.platform == "win32" else ":")[0].endswith(
        "tts-windows-x64" + ("\\" if sys.platform == "win32" else "/") + "site")
    for leaked in ("OMNIX_RUN_TOKEN_KEY", "OMNIX_MIGRATION_DATABASE_URL", "OMNIX_AGENT_DEFAULT_REPOSITORY", "PYTHONPATH"):
        assert leaked not in env
    assert not any(value in {"owner-pw", "notify"} for value in env.values())
    with pytest.raises(ValueError, match="service token"):
        service_environment(config, "tts", service_token="", site_dirs=sites, inherited=_inherited())


@pytest.mark.skipif(sys.platform != "win32", reason="NVML's environment needs are Windows-specific")
def test_the_hardware_probe_sees_the_same_gpus_in_the_gateway_environment(tmp_path) -> None:
    """NVML fails to initialise without ``ProgramFiles``: the setup screen then called a 4090 'no NVIDIA GPU'."""
    from app.models.hardware import nvidia_gpus

    host = [gpu["name"] for gpu in nvidia_gpus()]
    if not host:
        pytest.skip("no NVIDIA GPU on this machine")
    env = child_environment(_config(tmp_path), {**os.environ, **SECRETS}, owner=False)
    env["PYTHONPATH"] = str(ROOT / "src")
    script = "import json; from app.models.hardware import nvidia_gpus; print(json.dumps([g['name'] for g in nvidia_gpus()]))"
    completed = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(completed.stdout) == host


def test_service_boot_refuses_folders_outside_the_packs(tmp_path) -> None:
    packs = tmp_path / "packs"
    (packs / "runtimes" / "a" / "site").mkdir(parents=True)
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    with pytest.raises(service_boot.ServiceBootError, match="not inside the packs folder"):
        service_boot.pack_site_dirs({"OMNIX_PACKS_DIR": str(packs), "OMNIX_DESKTOP_SITE_DIRS": str(outside)})
    with pytest.raises(service_boot.ServiceBootError, match="is missing"):
        service_boot.pack_site_dirs({"OMNIX_PACKS_DIR": str(packs),
                                     "OMNIX_DESKTOP_SITE_DIRS": str(packs / "runtimes" / "b" / "site")})


def test_a_service_process_loads_nothing_from_the_gateways_packages(tmp_path) -> None:
    """With -S and service_boot, only the standard library, the app source and the packs are importable."""
    packs = tmp_path / "packs"
    overlay = packs / "runtimes" / "svc" / "site"
    layer = packs / "runtimes" / "torch" / "site"
    for folder, name, value in ((overlay, "shared_name", "overlay"), (layer, "shared_name", "layer"),
                                (layer, "layer_only", "layer")):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.py").write_text(f"WHERE = {value!r}\n", encoding="utf-8")
    probe = (
        "import json, sys\n"
        "from pathlib import Path\n"
        "from app.desktop import service_boot as b\n"
        "folders = b.pack_site_dirs()\n"
        "b.prepare(folders)\n"
        "import shared_name, layer_only\n"
        "try:\n"
        "    import pytest\n"
        "    gateway = True\n"
        "except ImportError:\n"
        "    gateway = False\n"
        "print(json.dumps({'shared': shared_name.WHERE, 'layer': layer_only.WHERE, 'gateway_package': gateway,\n"
        "                  'foreign': b.foreign_modules(folders, app_source=Path(sys.argv[1]))}))\n"
    )
    env = {"PATH": "", "SystemRoot": __import__("os").environ.get("SystemRoot", ""),
           "PYTHONPATH": str(ROOT / "src"), "OMNIX_PACKS_DIR": str(packs),
           "OMNIX_DESKTOP_SITE_DIRS": __import__("os").pathsep.join([str(overlay), str(layer)])}
    completed = subprocess.run([sys.executable, "-S", "-c", probe, str(ROOT / "src")], capture_output=True, text=True,
                               env=env, check=False, timeout=120)
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout.strip().splitlines()[-1])
    assert result["shared"] == "overlay"  # the overlay comes before the Torch layer
    assert result["layer"] == "layer"
    assert result["gateway_package"] is False  # pytest is in this interpreter's site-packages, not in a pack
    assert result["foreign"] == []


# --- The model services ---------------------------------------------------------------------------------------

REVISION = "0123456789abcdef0123456789abcdef01234567"
CATALOG = model_catalog.parse_catalog({
    "runtimes": {
        "torch-win": {"kind": "torch-layer", "platform": "windows-x64", "lock": "t", "files": "t.json"},
        "tts-win": {"kind": "overlay", "base": "torch-win", "platform": "windows-x64", "service": "tts",
                    "lock": "x", "files": "x.json"},
    },
    "bundles": {"voice-output": {"label": "Voice output", "capability": "tts", "variants": [
        {"platform": "windows-x64", "models": ["tts-model"], "runtimes": ["tts-win"], "min_commit_mb": 4096}]}},
    "models": {"tts-model": {"repo": "org/tts", "revision": REVISION, "service": "tts",
                             "files": {"m": {"sha256": "a" * 64, "size": 10}}}},
})


class _Process:
    def __init__(self) -> None:
        self.code: int | None = None
        self.terminated = False

    def poll(self) -> int | None:
        return self.code

    def terminate(self) -> None:
        self.terminated = True
        self.code = 0

    def wait(self, timeout: float | None = None) -> int:
        return self.code or 0

    def kill(self) -> None:
        self.code = -9


@pytest.fixture
def services(tmp_path, monkeypatch):
    monkeypatch.setattr(model_catalog, "current_platform", lambda: "windows-x64")
    config = _config(tmp_path)
    for name in SECRETS:
        monkeypatch.setenv(name, SECRETS[name])
    state = SimpleNamespace(events=[], launched=[], free=True, commit=64 * 2**30, healthy=True)

    def launch(command, **kwargs):
        process = _Process()
        state.launched.append((command, kwargs["env"], process))
        state.kwargs = kwargs
        return process

    state.now = 1000.0
    manager = ModelServices(config, python="python", service_token=lambda: "svc-token", emit=state.events.append,
                            logs=tmp_path / "logs", app_source=ROOT / "src", catalog=CATALOG,
                            port_free=lambda port: state.free, available_commit=lambda: state.commit,
                            launch=launch, healthy=lambda port: state.healthy,
                            stop_process=lambda process: process.terminate(), clock=lambda: state.now)
    installed: dict[str, Any] = {"runtimes": set(), "models": set()}
    manager.runtimes = SimpleNamespace(current=lambda rid: rid in installed["runtimes"],
                                       runnable=lambda rid: rid in installed["runtimes"],
                                       site=lambda rid: config.packs / "runtimes" / rid / "site")
    manager.models = SimpleNamespace(installed=lambda mid: mid in installed["models"],
                                     snapshot=lambda mid: config.packs / "models" / mid)
    state.install = lambda: (installed["runtimes"].update({"torch-win", "tts-win"}), installed["models"].add("tts-model"))
    state.uninstall = lambda: (installed["runtimes"].clear(), installed["models"].clear())
    return manager, state


def _states(state) -> list[tuple[str, str]]:
    return [(event["service"], event["state"]) for event in state.events]


def test_a_service_starts_once_its_bundle_is_installed_and_reports_running_when_healthy(services) -> None:
    manager, state = services
    manager.reconcile()
    assert state.launched == []
    state.install()
    state.healthy = False
    manager.reconcile()
    command, env, _ = state.launched[0]
    assert command == ["python", "-S", "-m", "app.desktop.service_boot", "tts"]
    assert env["OMNIX_TTS_PORT"] == "43122" and env["OMNIX_SERVICE_TOKEN"] == "svc-token"
    assert env["OMNIX_TTS_MODEL_DIR"].endswith("tts-model")
    manager.reconcile()
    assert _states(state) == [("tts", "starting")]
    state.healthy = True
    manager.reconcile()
    assert _states(state)[-1] == ("tts", "running")


def test_a_busy_port_is_reported_never_killed(services) -> None:
    manager, state = services
    state.install()
    state.free = False
    manager.reconcile()
    assert state.launched == [] and _states(state) == [("tts", "blocked")]
    assert "port 43122 is in use" in state.events[-1]["message"]
    state.free = True
    manager.reconcile()
    assert len(state.launched) == 1


def test_too_little_memory_blocks_the_start(services) -> None:
    manager, state = services
    state.install()
    state.commit = 2 * 2**30
    manager.reconcile()
    assert state.launched == [] and "not enough memory" in state.events[-1]["message"]


def test_a_crashing_service_is_restarted_after_growing_delays_then_failed(services) -> None:
    manager, state = services
    state.install()
    manager.reconcile()
    for delay in (30.0, 60.0, 120.0):
        state.launched[-1][2].code = 1
        manager.reconcile()
        assert _states(state)[-1] == ("tts", "restarting")
        launched = len(state.launched)
        # Not before the delay: a crashed process's GPU ownership lease has to run out first.
        state.now += delay - 1
        manager.reconcile()
        assert len(state.launched) == launched
        state.now += 1
        manager.reconcile()
        assert len(state.launched) == launched + 1
    state.launched[-1][2].code = 1
    manager.reconcile()
    assert _states(state)[-1] == ("tts", "failed")
    state.now += 1000
    manager.reconcile()
    assert len(state.launched) == 4  # failed stays failed until its packs change


def test_a_service_that_released_an_idle_model_starts_again_at_once(services) -> None:
    from app.runtime.process_control import IDLE_EXIT_CODE

    manager, state = services
    state.install()
    manager.reconcile()
    for _ in range(5):  # never counted as a crash: no delay, never failed
        state.launched[-1][2].code = IDLE_EXIT_CODE
        launched = len(state.launched)
        manager.reconcile()
        assert len(state.launched) == launched + 1
    assert ("tts", "restarting") not in _states(state) and ("tts", "failed") not in _states(state)


def test_a_stop_asks_the_service_to_shut_down_before_killing_it(monkeypatch) -> None:
    import signal

    from app.desktop import services as services_module

    class _Stubborn:
        def __init__(self, exits: bool) -> None:
            self.exits, self.signals, self.killed, self.code = exits, [], False, None

        def poll(self):
            return self.code

        def send_signal(self, value):
            self.signals.append(value)
            if self.exits:
                self.code = 0

        def wait(self, timeout=None):
            if self.code is None:
                raise subprocess.TimeoutExpired("svc", timeout)
            return self.code

        def kill(self):
            self.killed = True

    graceful = _Stubborn(exits=True)
    services_module.stop_gracefully(graceful, timeout=0.01)
    expected = signal.CTRL_BREAK_EVENT if sys.platform == "win32" else signal.SIGTERM
    assert graceful.signals == [expected] and not graceful.killed
    hung = _Stubborn(exits=False)
    services_module.stop_gracefully(hung, timeout=0.01)
    if sys.platform == "win32":
        assert hung.killed
    else:  # the whole group, so nothing the service started outlives it
        assert hung.signals[-1] == signal.SIGKILL


def test_removing_the_bundle_stops_its_service(services) -> None:
    manager, state = services
    state.install()
    manager.reconcile()
    process = state.launched[0][2]
    state.uninstall()
    manager.reconcile()
    assert process.terminated and _states(state)[-1] == ("tts", "stopped")


def test_plans_use_the_measured_requirement(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(model_catalog, "current_platform", lambda: "windows-x64")
    config = _config(tmp_path)
    runtimes = SimpleNamespace(current=lambda rid: True, runnable=lambda rid: True,
                               site=lambda rid: config.packs / rid)
    models = SimpleNamespace(installed=lambda mid: True, snapshot=lambda mid: config.packs / "m" / mid)
    found = plans(config, CATALOG, runtimes, models)
    assert found["tts"].needed_bytes == 4096 * 2**20
    assert [path.name for path in found["tts"].site_dirs] == ["tts-win", "torch-win"]


def test_a_service_shared_by_two_bundles_needs_the_other_bundles_models_too(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(model_catalog, "current_platform", lambda: "windows-x64")
    config = _config(tmp_path)
    catalog = model_catalog.parse_catalog({
        "runtimes": {
            "torch-win": {"kind": "torch-layer", "platform": "windows-x64", "lock": "t", "files": "t.json"},
            "stt-win": {"kind": "overlay", "base": "torch-win", "platform": "windows-x64", "service": "stt",
                        "lock": "s", "files": "s.json"},
        },
        "bundles": {
            "voice-input": {"label": "Voice input", "capability": "live_stt", "variants": [
                {"platform": "windows-x64", "models": ["live"], "runtimes": ["stt-win"], "min_commit_mb": 9216}]},
            "transcription": {"label": "Transcription", "capability": "stt_batch", "variants": [
                {"platform": "windows-x64", "models": ["batch"], "runtimes": ["stt-win"], "min_commit_mb": 9216}]},
        },
        "models": {name: {"repo": f"org/{name}", "revision": REVISION, "service": "stt",
                          "files": {"m": {"sha256": "a" * 64, "size": 2 * 2**30}}} for name in ("live", "batch")},
    })
    runtimes = SimpleNamespace(current=lambda rid: True, runnable=lambda rid: True,
                               site=lambda rid: config.packs / rid)
    models = SimpleNamespace(installed=lambda mid: True, snapshot=lambda mid: config.packs / "m" / mid)
    found = plans(config, catalog, runtimes, models)
    assert found["stt"].bundles == ["voice-input", "transcription"]
    # One service loads both models: the measured 9 GB plus the second model's weights with headroom.
    assert found["stt"].needed_bytes == 9216 * 2**20 + 3 * 2**30


def test_models_load_one_at_a_time_and_a_loading_service_keeps_its_memory(services, monkeypatch) -> None:
    """Three services that each fit alone must not start together and exhaust commit (roadmap R-9)."""
    from app.desktop import services as services_module

    manager, state = services
    need = 8 * 2**30
    two = {name: services_module.ServicePlan(name, name, f"{name}-win", [], [f"{name}-bundle"], needed_bytes=need)
           for name in ("stt", "tts")}
    monkeypatch.setattr(services_module, "plans", lambda *args, **kwargs: two)
    state.commit = 12 * 2**30  # enough for one, not for both
    state.healthy = False
    manager.reconcile()
    assert [command[-1] for command, _, _ in state.launched] == ["stt"]
    assert ("tts", "waiting") in _states(state)
    state.healthy = True
    manager.reconcile()  # stt is healthy now, but still settling: its memory stays reserved
    assert len(state.launched) == 1 and manager.states["tts"].state == "waiting"
    monkeypatch.setattr(services_module, "SETTLE_SECONDS", 0.0)
    state.commit = 4 * 2**30  # what stt really left once loaded
    manager.reconcile()
    assert len(state.launched) == 1 and manager.states["tts"].state == "blocked"
    assert "not enough memory" in manager.states["tts"].message


def test_an_out_of_date_pack_keeps_running_until_its_update_replaces_it(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(model_catalog, "current_platform", lambda: "windows-x64")
    config = _config(tmp_path)
    updating: set[str] = set()
    runtimes = SimpleNamespace(current=lambda rid: False, runnable=lambda rid: rid not in updating,
                               site=lambda rid: config.packs / rid)
    models = SimpleNamespace(installed=lambda mid: True, snapshot=lambda mid: config.packs / "m" / mid)
    assert "tts" in plans(config, CATALOG, runtimes, models)  # an app update shipped a newer lock
    updating.add("torch-win")  # the new Torch layer is unpacked and about to replace the old one
    assert plans(config, CATALOG, runtimes, models) == {}


def test_a_service_stops_once_its_supervisor_is_gone(monkeypatch) -> None:
    """macOS has no Job Object: a service reparented away from its supervisor stops itself."""
    import signal as signals

    raised: list[int] = []
    exited: list[int] = []
    parents = iter([4242, 4242, 1])
    monkeypatch.setattr(service_boot.signal, "raise_signal", raised.append)
    monkeypatch.setattr(service_boot.os, "_exit", exited.append)
    monkeypatch.setattr(service_boot, "ORPHAN_GRACE_SECONDS", 0.0)
    service_boot._stop_when_orphaned(4242, getppid=lambda: next(parents), poll=0.0).join(timeout=5)
    assert raised == [signals.SIGTERM] and exited == [1]


def test_services_know_their_supervisor_and_get_their_own_process_group(services) -> None:
    manager, state = services
    state.install()
    manager.reconcile()
    _, env, _ = state.launched[0]
    assert env["OMNIX_DESKTOP_PARENT_PID"] == str(os.getpid()) and state.kwargs["stdin"] == subprocess.DEVNULL
    assert json.loads(env["OMNIX_MODEL_LOAD_COMMIT_MB"]) == {"tts-model": 4096}  # each model's measured need
    if sys.platform == "win32":
        assert state.kwargs["creationflags"] & subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        assert state.kwargs["start_new_session"] is True


def test_a_service_still_loading_its_models_is_not_healthy_yet(monkeypatch) -> None:
    """STT answers /health with 200 while it warms its models; the supervisor waits for "ok"."""
    import contextlib as contexts

    from app.desktop import services as services_module

    answers = iter([b'{"ok": false, "status": "loading"}', b'{"ok": true, "status": "ready"}', b"not json"])

    @contexts.contextmanager
    def urlopen(url, timeout):
        yield SimpleNamespace(status=200, read=lambda: next(answers))

    monkeypatch.setattr(services_module.urllib.request, "urlopen", urlopen)
    assert [services_module._healthy(47911) for _ in range(3)] == [False, True, True]


def test_a_service_that_never_gets_ready_stops_holding_the_others_back(services, monkeypatch) -> None:
    from app.desktop import services as services_module

    manager, state = services
    two = {name: services_module.ServicePlan(name, name, f"{name}-win", [], [f"{name}-bundle"], needed_bytes=2**30)
           for name in ("tts", "stt")}
    monkeypatch.setattr(services_module, "plans", lambda *args, **kwargs: two)
    state.healthy = False  # TTS lives on with its model failed to load ("ok": false)
    manager.reconcile()
    assert [command[-1] for command, _, _ in state.launched] == ["tts"] and manager.states["stt"].state == "waiting"
    monkeypatch.setattr(services_module, "LOAD_LIMIT_SECONDS", 0.0)
    manager.reconcile()
    assert [command[-1] for command, _, _ in state.launched] == ["tts", "stt"]


def test_the_image_service_loads_flux_on_demand_and_checks_its_memory_then(tmp_path, monkeypatch) -> None:
    """FLUX loads when the image view asks, not at start; the service gets its measured need to check before."""
    monkeypatch.setattr(model_catalog, "current_platform", lambda: "windows-x64")
    config = _config(tmp_path)
    env = service_environment(config, "image", service_token="svc-token",
                              site_dirs=[config.packs / "runtimes" / "image-windows-x64" / "site"], inherited=_inherited())
    assert "OMNIX_IMAGE_PRELOAD" not in env and env["OMNIX_IMAGE_PORT"] == "43123"
    catalog = model_catalog.parse_catalog({
        "runtimes": {
            "torch-win": {"kind": "torch-layer", "platform": "windows-x64", "lock": "t", "files": "t.json"},
            "image-win": {"kind": "overlay", "base": "torch-win", "platform": "windows-x64", "service": "image",
                          "lock": "i", "files": "i.json"},
        },
        "bundles": {"image-generation": {"label": "Image generation", "capability": "image", "variants": [
            {"platform": "windows-x64", "models": ["flux"], "runtimes": ["image-win"], "min_commit_mb": 22528}]}},
        "models": {"flux": {"repo": "org/flux", "revision": REVISION, "service": "image",
                            "files": {"m": {"sha256": "a" * 64, "size": 10}}}},
    })
    runtimes = SimpleNamespace(current=lambda rid: True, runnable=lambda rid: True, site=lambda rid: config.packs / rid)
    models = SimpleNamespace(installed=lambda mid: True, snapshot=lambda mid: config.packs / "m" / mid)
    plan = plans(config, catalog, runtimes, models)["image"]
    # Starting it needs only the process; loading FLUX needs the measured 22 GB, checked at load.
    assert plan.needed_bytes == 2 * 2**30 and plan.load_bytes == 22528 * 2**20


def test_an_image_load_with_too_little_memory_is_refused_for_the_model_it_loads(monkeypatch) -> None:
    """Each image model has its own need: FLUX.2 klein's measured 22 GB, Z-Image Turbo's more."""
    from app.platform.image import config as image_config
    from app.platform.image import lifecycle
    from app.models import host_memory

    monkeypatch.setenv("OMNIX_MODEL_LOAD_COMMIT_MB", json.dumps({"flux2-klein-4b": 22528, "flux2-klein-base-4b": 22528,
                                                                 "z-image-turbo": 36864}))
    settings = {"flux_klein": {}, "z_image_turbo": {}}
    monkeypatch.setattr(image_config, "get_provider_config", lambda provider: settings[provider])
    monkeypatch.setattr(host_memory, "available_commit_bytes", lambda: 30 * 2**30)
    lifecycle._validate_commit_budget("flux_klein")
    with pytest.raises(RuntimeError, match="z_image_turbo_insufficient_memory:available_gib=30.00 required_gib=36.00"):
        lifecycle._validate_commit_budget("z_image_turbo")
    settings["flux_klein"] = {"variant": "base"}  # the base variant is checked as its own model
    monkeypatch.setattr(host_memory, "available_commit_bytes", lambda: 8 * 2**30)
    with pytest.raises(RuntimeError, match="flux_klein_insufficient_memory:available_gib=8.00 required_gib=22.00"):
        lifecycle._validate_commit_budget("flux_klein")


def test_omnivoice_starts_from_its_own_runtime_pack_in_the_desktop_app(tmp_path, monkeypatch) -> None:
    """OmniVoice's child runs the bundled interpreter with its overlay first, on a port of its own (never 5103)."""
    from app.providers import omnivoice_provider

    overlay = tmp_path / "packs" / "runtimes" / "omnivoice-windows-x64" / "site"
    layer = tmp_path / "packs" / "runtimes" / "torch-windows-x64" / "site"
    snapshot = tmp_path / "packs" / "models" / "omnivoice"
    snapshot.mkdir(parents=True)
    (snapshot / "model.safetensors").write_bytes(b"w")
    monkeypatch.setattr(omnivoice_provider, "_desktop_site_dirs", lambda: [overlay, layer])
    monkeypatch.setattr("app.models.local.installed_snapshot", lambda model_id: snapshot if model_id == "omnivoice" else None)
    monkeypatch.setenv("PYTHONPATH", "app-source")
    provider = omnivoice_provider.OmniVoiceTTSProvider()
    provider.server.port = omnivoice_provider._free_port()
    command = provider._server_command()
    assert command[:5] == [sys.executable, "-S", "-m", "app.desktop.service_boot", "omnivoice"]
    assert command[5:] == ["--model-dir", str(snapshot.resolve()), "--port", str(provider.server.port)]
    assert provider.server.port != 5103
    env = provider._child_environment()
    assert env["OMNIX_DESKTOP_SITE_DIRS"].split(os.pathsep) == [str(overlay), str(layer)]
    assert env["PYTHONPATH"] == "app-source"


def test_omnivoice_refuses_a_voice_with_no_transcript_in_the_desktop_app(tmp_path, monkeypatch) -> None:
    """Offline, OmniVoice cannot fetch Whisper to transcribe a sample: it says what to download instead."""
    from app.providers import omnivoice_provider

    sample = tmp_path / "Maya.wav"
    sample.write_bytes(b"RIFF")
    monkeypatch.setattr(omnivoice_provider, "_desktop_site_dirs", lambda: [tmp_path / "site"])
    monkeypatch.setattr(omnivoice_provider, "clone_reference", lambda speaker: (str(sample), ""))
    provider = omnivoice_provider.OmniVoiceTTSProvider()
    result = provider.generate_audio("Hello.", speaker="Maya")
    assert result["success"] is False
    assert "download Speech input" in result["error"]


def test_the_music_service_runs_from_its_pack_and_the_gateway_finds_it(tmp_path, monkeypatch) -> None:
    """The Music Studio bundle (ACE-Step 1.5): its own port, its overlay on a Torch layer of its own, and the URL."""
    monkeypatch.setattr(model_catalog, "current_platform", lambda: "windows-x64")
    config = LaunchConfig(install_root=tmp_path / "install", data_dir=tmp_path / "data", http_port=43110,
                          pg_port=43111, metrics_port=43112, notify_port=43113, service_ports={"music": 43125})
    gateway = child_environment(config, _inherited(), owner=False)
    assert gateway["OMNIX_MUSIC_URL"] == "http://127.0.0.1:43125"
    assert child_environment(_config(tmp_path), _inherited(), owner=False)["OMNIX_MUSIC_URL"] == ""
    env = service_environment(config, "music", service_token="svc-token",
                              site_dirs=[config.packs / "runtimes" / "music-windows-x64" / "site"],
                              inherited=_inherited())
    assert env["OMNIX_MUSIC_PORT"] == "43125" and env["HF_HUB_OFFLINE"] == "1"
    assert service_boot.ENTRY_MODULES["music"] == "services.music.music_server"
    catalog = model_catalog.load()
    runtimes = SimpleNamespace(current=lambda rid: True, runnable=lambda rid: True, site=lambda rid: config.packs / rid)
    models = SimpleNamespace(installed=lambda mid: True, snapshot=lambda mid: config.packs / "m" / mid)
    plan = plans(config, catalog, runtimes, models)["music"]
    assert plan.runtime == "music-windows-x64" and plan.bundles == ["music-studio"]
    assert plan.site_dirs == [config.packs / "music-windows-x64", config.packs / "torch-cu128-windows-x64"]
    assert plan.needed_bytes == HEADROOM_BASE_BYTES  # it starts without its model


def test_the_music_bundle_asks_for_what_its_engines_were_measured_to_need() -> None:
    """The setup screen and the music service say the same about what fits."""
    from app.platform.music.engines import DEFAULT_ENGINE, SMALL_ENGINE
    from services.music import engine_files, needs

    variant = model_catalog.load().bundles["music-studio"].variant("windows-x64")
    larger = next(option for option in variant.options if option.model == DEFAULT_ENGINE)
    assert set(engine_files.PARTS[SMALL_ENGINE].models) == set(variant.models)
    assert set(engine_files.PARTS[DEFAULT_ENGINE].models) == {*variant.models, larger.model}
    for engine, asked in ((SMALL_ENGINE, variant), (DEFAULT_ENGINE, larger)):
        measured = needs.MEASURED[engine]
        assert asked.min_vram_mb >= (measured.gpu_for(480) + needs.GPU_MARGIN_GB) * 1024 - 1
        assert asked.min_commit_mb >= (measured.commit + needs.COMMIT_MARGIN_GB) * 1024


def test_the_audio_service_runs_from_its_pack_and_the_gateway_finds_it(tmp_path, monkeypatch) -> None:
    """The bundle for song voices and layers: its overlay on the shared Torch layer, and nothing fetched while it runs."""
    monkeypatch.setattr(model_catalog, "current_platform", lambda: "windows-x64")
    config = LaunchConfig(install_root=tmp_path / "install", data_dir=tmp_path / "data", http_port=43110,
                          pg_port=43111, metrics_port=43112, notify_port=43113, service_ports={"audio": 43126})
    gateway = child_environment(config, _inherited(), owner=False)
    assert (gateway["OMNIX_AUDIO_URL"], gateway["OMNIX_AUDIO_ENABLED"]) == ("http://127.0.0.1:43126", "1")
    without = child_environment(_config(tmp_path), _inherited(), owner=False)
    assert (without["OMNIX_AUDIO_URL"], without["OMNIX_AUDIO_ENABLED"]) == ("", "0")
    env = service_environment(config, "audio", service_token="svc-token",
                              site_dirs=[config.packs / "runtimes" / "audio-windows-x64" / "site"],
                              inherited=_inherited())
    assert env["OMNIX_AUDIO_PORT"] == "43126" and env["HF_HUB_OFFLINE"] == "1"
    assert service_boot.ENTRY_MODULES["audio"] == "services.audio.audio_server"
    catalog = model_catalog.load()
    runtimes = SimpleNamespace(current=lambda rid: True, runnable=lambda rid: True, site=lambda rid: config.packs / rid)
    models = SimpleNamespace(installed=lambda mid: True, snapshot=lambda mid: config.packs / "m" / mid)
    planned = plans(config, catalog, runtimes, models)
    assert planned["audio"].runtime == "audio-windows-x64" and planned["audio"].bundles == ["music-voices"]
    assert planned["audio"].site_dirs == [config.packs / "audio-windows-x64", config.packs / "torch-windows-x64"]
    assert planned["audio"].needed_bytes == HEADROOM_BASE_BYTES  # it starts without its models
    assert planned["music"].bundles == ["music-studio"]  # the singer's models don't start the music service anew


def test_the_song_voices_bundle_has_the_singer_and_every_model_of_the_audio_service() -> None:
    from services.audio import audio_server
    from services.music import engine_files, needs

    catalog = model_catalog.load()
    variant = catalog.bundles["music-voices"].variant("windows-x64")
    separators = {model_id for _file, _label, model_id in audio_server.SEPARATION_MODELS.values()}
    assert set(variant.models) == {*engine_files.SINGER, *separators, "gtcrn-speech-enhancement", "audioseal-wm-16bits"}
    assert all(catalog.models[model].files for model in variant.models)  # the desktop app installs pinned files only
    singer = needs.MEASURED["singer"]
    assert variant.min_vram_mb >= (singer.gpu_load + needs.GPU_MARGIN_GB) * 1024 - 1
    assert variant.min_commit_mb >= (singer.commit + needs.COMMIT_MARGIN_GB) * 1024


def test_songs_say_what_to_download_where_the_desktop_app_has_no_audio_service(monkeypatch) -> None:
    from app.models import packs
    from app.platform.music import layer_jobs
    from app.platform.voice import audio_service

    monkeypatch.setenv("OMNIX_AUDIO_ENABLED", "1")
    monkeypatch.setenv("OMNIX_AUDIO_URL", "http://127.0.0.1:43126/")
    monkeypatch.setattr(packs, "desktop_mode", lambda: True)
    monkeypatch.setattr(packs, "capability_installed", lambda capability: False)
    assert audio_service.audio_service_url() == ""
    assert layer_jobs.not_set_up() == audio_service.AUDIO_NOT_IN_THE_APP
    assert model_catalog.load().bundles["music-voices"].label in audio_service.AUDIO_NOT_IN_THE_APP
    with pytest.raises(audio_service.AudioServiceNotSetUp, match="Download it in Settings"):
        audio_service.AudioServiceClient().enhance(b"x", "a.wav")
    monkeypatch.setattr(packs, "capability_installed", lambda capability: capability == audio_service.CAPABILITY)
    assert audio_service.audio_service_url() == "http://127.0.0.1:43126" and layer_jobs.not_set_up() == ""


def test_the_music_engine_runs_as_the_service_does(monkeypatch) -> None:
    from services.music import engine_child, engine_process

    monkeypatch.delenv("OMNIX_PACKS_DIR", raising=False)
    assert engine_process.engine_command("fake") == [sys.executable, "-m", "services.music.engine_child", "fake"]
    assert engine_process.engine_command("fake", "other-python")[0] == "other-python"
    monkeypatch.setenv("OMNIX_PACKS_DIR", "packs")
    command = engine_process.engine_command("fake")
    assert command == [sys.executable, "-S", "-m", "app.desktop.service_boot", "music-engine", "fake"]
    assert service_boot.ENTRY_MODULES["music-engine"] == engine_child.__name__


def test_the_small_music_model_counts_in_the_desktop_app_until_the_larger_one_is_downloaded(tmp_path, monkeypatch) -> None:
    from app.platform.music import engines

    monkeypatch.delenv("OMNIX_MUSIC_ENGINE", raising=False)
    monkeypatch.setattr(engines, "installed_snapshot", lambda model_id: None)
    monkeypatch.delenv("OMNIX_PACKS_DIR", raising=False)
    assert engines.configured_engine() == engines.DEFAULT_ENGINE
    monkeypatch.setenv("OMNIX_PACKS_DIR", str(tmp_path))
    assert engines.configured_engine() == engines.SMALL_ENGINE
    monkeypatch.setattr(engines, "installed_snapshot", lambda model_id: tmp_path)
    assert engines.configured_engine() == engines.DEFAULT_ENGINE


def test_the_live_portrait_service_runs_from_its_pack_and_the_gateway_finds_it(tmp_path, monkeypatch) -> None:
    """The live-portrait bundle (FLOAT): its own port, its overlay on the Torch layer, and the gateway's URL for it."""
    monkeypatch.setattr(model_catalog, "current_platform", lambda: "windows-x64")
    config = LaunchConfig(install_root=tmp_path / "install", data_dir=tmp_path / "data", http_port=43110,
                          pg_port=43111, metrics_port=43112, notify_port=43113,
                          service_ports={"stt": 43121, "tts": 43122, "image": 43123, "portrait": 43124})
    gateway = child_environment(config, _inherited(), owner=False)
    assert gateway["OMNIX_PORTRAIT_URL"] == "http://127.0.0.1:43124"
    assert child_environment(_config(tmp_path), _inherited(), owner=False)["OMNIX_PORTRAIT_URL"] == ""
    env = service_environment(config, "portrait", service_token="svc-token",
                              site_dirs=[config.packs / "runtimes" / "portrait-windows-x64" / "site"],
                              inherited=_inherited())
    assert env["OMNIX_PORTRAIT_PORT"] == "43124" and env["HF_HUB_OFFLINE"] == "1"
    assert service_boot.ENTRY_MODULES["portrait"] == "services.portrait.portrait_server"
    catalog = model_catalog.load()
    runtimes = SimpleNamespace(current=lambda rid: True, runnable=lambda rid: True, site=lambda rid: config.packs / rid)
    models = SimpleNamespace(installed=lambda mid: True, snapshot=lambda mid: config.packs / "m" / mid)
    plan = plans(config, catalog, runtimes, models)["portrait"]
    assert plan.runtime == "portrait-windows-x64" and plan.bundles == ["live-portrait", "live-portrait-flashhead"]
    assert plan.site_dirs == [config.packs / "portrait-windows-x64", config.packs / "torch-windows-x64"]
    # Its load is FlashHead's measured 12 GiB plus FLOAT's own models (the larger engine's need, with the other's
    # weights on top). The service starts (and restarts after an idle unload) without its model: only the base
    # headroom is asked before a start (review finding, 2026-10-31).
    float_only = {"float", "float-code"}
    assert plan.load_bytes == 12288 * 2**20 + int(sum(catalog.model(mid).size for mid in float_only) * HEADROOM_FACTOR)
    assert plan.needed_bytes == HEADROOM_BASE_BYTES
