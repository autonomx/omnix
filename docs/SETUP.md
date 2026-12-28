# Omnix Setup Guide

## Gateway roles and deployment inputs

The normal development launcher can run `python scripts/run_omnix_gateway.py --api-replicas 2`, supervising one gateway worker, two API processes, and one standalone job worker. Each process binds a validated frozen runtime configuration before loading features. Configure authoritative `OMNIX_DATABASE_URL` and use the existing PostgreSQL setup below; production never falls back to SQLite or memory.

| Input | Meaning |
| --- | --- |
| `OMNIX_GATEWAY_BACKGROUND_ROLE=worker`, `api`, `scheduler`, or `job-worker` | Gateway worker owns the singleton scheduler/recovery runtime; scheduler runs independently locked tasks; API serves requests; job-worker runs lease-fenced resource pools and feature job loops without singleton scheduler ownership. Default is worker. |
| `OMNIX_TTS_URL`, `OMNIX_STT_URL`, `OMNIX_IMAGE_URL` | HTTP(S) compute service endpoints without credentials/query/fragment. APIs use configured TTS remotely. |
| `OMNIX_GATEWAY_TTS_HTTP=1` | Worker also uses HTTP TTS; requires a TTS endpoint. |
| `OMNIX_TTS_MODEL_OWNER=gateway` or `tts-server` | Selects the sole process allowed to load local TTS. With `tts-server`, set `OMNIX_TTS_URL` for every gateway and job worker. |
| `OMNIX_DEVICE_ID` | Stable device label shared by processes using the same physical device; defaults to `<hostname>:gpu0`. |
| `OMNIX_DEVICE_{TTS,STT,IMAGE,LLM_LOCAL}_CAPACITY` and `..._REALTIME_RESERVED` | Per-device/model permit capacity and realtime reservation. Defaults to capacity 1 and reservation 0; configure identical values on all processes sharing the device. |
| `OMNIX_DEVICE_PERMIT_LEASE_SECONDS` | Lease lifetime before a dead holder can be reclaimed; default 120 seconds. |
| `OMNIX_LIVE_MAX_CALLS` | Maximum concurrent live-call WebSockets per gateway/API replica; defaults to the configured TTS permit capacity. Readiness reports the maximum, active and available slots. |
| `OMNIX_GATEWAY_REQUIRED_WORKERS` | Comma-separated workers required for readiness; unhealthy/mock required workers prevent readiness. |
| `OMNIX_GATEWAY_API_ORIGINS` | Up to eight distinct API origins, for diagnostics and local routing. |
| `OMNIX_SOFTWARE_REVISION` | Build identifier in runtime diagnostics and durable node registration. |
| `OMNIX_SERVICE_TOKEN` | Shared URL-safe service credential with at least 32 random bytes; the local launcher provisions protected storage when unset. Required on all non-health model-service routes and internal worker requests. |
| `OMNIX_MAX_UPLOAD_BYTES` | Positive integer; streamed model-service request budget, default 52428800 bytes including multipart overhead. |
| `VITE_ASSISTANT_STT_URL=/api/stt?authority=auto` | Browser speech routes through its gateway origin. The gateway sends the private credential to `OMNIX_STT_URL`. |

Optional explicit `OMNIX_GATEWAY_OWNS_BACKGROUND_RUNTIME` and `OMNIX_GATEWAY_ALLOW_LOCAL_TTS` flags must agree with the derived topology. API and scheduler replicas cannot instantiate local CUDA TTS. Multiple scheduler-role processes divide eligible scheduled work through per-task PostgreSQL locks and surviving processes take over locks released by a failed owner; singleton-worker recovery tasks remain on the worker role. Keep scheduler processes on trusted service networking and route control requests to the task owner. `OMNIX_SCHEDULER_THREAD_WORKERS` and `OMNIX_SCHEDULER_PROCESS_WORKERS` bound their respective executors. Keep speech worker-routed without a remote endpoint, or configure the shared service on every API process. For production, build the web app and install [the Nginx ingress example](architecture/OMNIX_PRODUCTION_INGRESS.md); the Vite proxy is for local development. See [operations](OPERATIONS.md) for readiness/recovery and [architecture gates](testing/ARCHITECTURE_GATES.md) for disposable test database and certification commands.

The local launcher starts one job worker with the default resource pools. Run `PYTHONPATH=src python -m app.composition.worker --pools llm=2,image=1,tts=1,research=2,cpu=4,stt=1` to configure them directly. The worker exposes per-pool readiness and Prometheus metrics on `127.0.0.1:8090` by default.

GPU/model calls use PostgreSQL device permits, not per-process semaphores. The gateway `/api/diagnostics` response lists configured capacity, active holders, queued priorities and the local TTS model owner. The first configured capacity for a device/model class is persisted; drain users before changing it and update `omnix_device_capacity` to the new value before restarting all processes. A live model-owner lease prevents a second process from loading local TTS; use `OMNIX_TTS_MODEL_OWNER` to choose the owner explicitly.

This guide covers a local developer/operator setup for the current Omnix application: PostgreSQL, Python backend, React web app, optional model workers/providers, Hermes, and the Windows launcher.

### Port map

Every listener binds to loopback unless configured otherwise (see the listener policy in [OPERATIONS.md](OPERATIONS.md)).

| Port | Service | Notes |
| --- | --- | --- |
| 5173 / 4173 | Vite dev server / preview | Development only |
| 8000 | Gateway worker (control and background owner) | `scripts/run_omnix_gateway.py --port` |
| 8001-8008 | Gateway API replicas | `--api-replicas N` takes the next N ports |
| 8080 | Nginx ingress / `omnix-web` container | 8443 for the HTTPS variant |
| 8090 | Job worker health and metrics | `OMNIX_JOB_WORKER_METRICS_PORT` |
| 8101 | Standalone OpenAI-compatible server | [OPENAI_COMPATIBILITY.md](OPENAI_COMPATIBILITY.md) |
| 8180 | llama.cpp `llama-server` | Was 8080, which the ingress uses |
| 1234 | LM Studio | External application |
| 5055 | Windows launcher dashboard | |
| 5101 | TTS service | `OMNIX_TTS_PORT` |
| 5201 | STT service | `OMNIX_STT_PORT` |
| 5301 | Image service | |
| 5432 | PostgreSQL | `OMNIX_POSTGRES_PORT` in Compose |
| 55432 | Disposable test PostgreSQL | Compose `agent-tests` profile |
| 8642 | Hermes sidecar | Optional |
| 3000 / 9090 / 16686 / 4318 | Grafana / Prometheus / Jaeger / OTLP collector | Compose `observability` profile |

## 1. Prerequisites

Install the tools needed for the parts of Omnix you intend to run.

### Required for the core web application

- Git.
- A modern Python supported by the repository dependencies.
- `pip` and a Python virtual environment or Conda environment.
- Node.js/npm compatible with the repository's Vite 7 toolchain.
- Docker Desktop or another Docker-compatible runtime for the provided local PostgreSQL service.

### Optional depending on features

- NVIDIA CUDA-capable GPU and the repository's matching PyTorch build for local image/TTS/other GPU models.
- LM Studio or another configured LLM provider.
- Dedicated TTS and STT environments/services.
- Hermes Agent for optional agent-sidecar workflows.
- Hugging Face credentials for gated/private model downloads where a selected model requires them.
- Provider credentials for remote AI, market-data, Google/GitHub, or other configured integrations.
- TP-Link Kasa/Tapo devices on the local network for smart-home capability testing.

## 2. Clone the repository

```bash
git clone <your-omnix-repository-url>
cd omnix
```

Do not commit local secrets, model credentials, provider tokens, or database passwords.

## 3. PostgreSQL

PostgreSQL is the authoritative structured-data runtime database. SQLite is not a supported runtime replacement.

### Start the provided local database

The repository includes `docker-compose.postgres.yml` using PostgreSQL 17.

For a disposable local-development setup you can use the compose defaults:

```bash
docker compose -f docker-compose.postgres.yml up -d
```

The defaults are:

```text
host:     127.0.0.1
port:     5432
user:     omnix
database: omnix
container: omnix-postgres
```

The compose file also has a default development password. For any environment beyond a throwaway local workstation, set an explicit `OMNIX_POSTGRES_PASSWORD` before provisioning the container.

Example with explicit credentials:

```bash
export OMNIX_POSTGRES_USER=omnix
export OMNIX_POSTGRES_DB=omnix
export OMNIX_POSTGRES_PASSWORD='replace-with-a-strong-local-password'
docker compose -f docker-compose.postgres.yml up -d
```

PowerShell:

```powershell
$env:OMNIX_POSTGRES_USER = 'omnix'
$env:OMNIX_POSTGRES_DB = 'omnix'
$env:OMNIX_POSTGRES_PASSWORD = 'replace-with-a-strong-local-password'
docker compose -f docker-compose.postgres.yml up -d
```

### Configure `OMNIX_DATABASE_URL`

Backend persistence reads a PostgreSQL URL from `OMNIX_DATABASE_URL` and rejects non-PostgreSQL runtime URLs.

Example:

```bash
export OMNIX_DATABASE_URL='postgresql://omnix:replace-with-a-strong-local-password@127.0.0.1:5432/omnix'
```

PowerShell:

```powershell
$env:OMNIX_DATABASE_URL = 'postgresql://omnix:replace-with-a-strong-local-password@127.0.0.1:5432/omnix'
```

If the password contains URL-special characters, URL-encode it in the DSN.

### Windows protected credential flow

The Windows launcher supports a user-protected PostgreSQL URL instead of keeping the active DSN in a general settings file.

After the `omnix-postgres` container has been provisioned with the desired credentials:

```powershell
.\scripts\manage_postgresql_credential.ps1 -Action provision-from-container
```

Check the protected credential:

```powershell
.\scripts\manage_postgresql_credential.ps1 -Action status
```

`start_all.bat` uses the script's `launch` path to inject `OMNIX_DATABASE_URL` into the launched Omnix process.

### Apply and verify migrations

With `PYTHONPATH=src` and `OMNIX_DATABASE_URL` set:

```bash
python -m app.persistence health
python -m app.persistence migrate
python -m app.persistence verify
```

You can inspect migration state without applying changes:

```bash
python -m app.persistence status
```

The persistence CLI also contains backup/restore and coordinated-recovery commands for operator workflows. Run the CLI help before using destructive or recovery-oriented operations:

```bash
python -m app.persistence --help
```

## 4. Python backend environment

Create/activate your environment, then install the base dependencies:

```bash
python -m pip install --require-hashes -r requirements.txt
```

Use Python 3.11. `requirements.txt` installs the gateway runtime from its
hash-locked dependency set. Install test tools from `requirements/dev.lock.txt`;
the image, TTS, and STT runtimes have separate locks and isolated environments.

`setup.bat` / `setup.sh` also download Memory v2's embedding model
(`intfloat/multilingual-e5-small`, about 490 MB, pinned and SHA-256 checked)
into `resources/models/multilingual-e5-small`. Rerunning setup skips files that
already match their checksum. If the download fails, setup warns and continues,
and memory retrieval matches words only until the model is present. On a host
installed by hand, run it once after the dependency install:

```bash
PYTHONPATH=src python -m app.platform.assistant_memory.v2.embeddings download
PYTHONPATH=src python -m app.platform.assistant_memory.v2.embeddings status
```

### GPU/PyTorch note

`requirements.txt` intentionally does not install the repository's CUDA
PyTorch build. The image, TTS, and STT locks target CUDA 12.4 and keep each
Torch runtime isolated. The Windows image environment can be installed with
`scripts/requirements/bootstrap_omnix_flux_env.ps1`.

For the GPU-enabled Windows environment, prefer the repository bootstrap rather than letting a generic dependency install silently replace PyTorch:

```powershell
.\scripts\requirements\bootstrap_omnix_flux_env.ps1
```

Review the script before running it on a machine with an existing customized ML environment.

## 5. Frontend dependencies

Install the root npm workspace:

```bash
npm install
```

Useful frontend commands:

```bash
npm run web:dev
npm run web:typecheck
npm run web:test
npm run web:test:e2e
npm run web:build
npm run web:preview
```

The supported browser application is `web`.

## 6. Start the gateway

Make sure the Python environment is active, `PYTHONPATH` includes `src`, the database is reachable, and required provider/service environment variables are set.

Linux/macOS/WSL:

```bash
export PYTHONPATH=src
python -m uvicorn app.composition.gateway.main:app --host 127.0.0.1 --port 8000
```

PowerShell:

```powershell
$env:PYTHONPATH = 'src'
python -m uvicorn app.composition.gateway.main:app --host 127.0.0.1 --port 8000
```

Verify:

```text
http://127.0.0.1:8000/api/health
```

The gateway also exposes runtime/worker status and the shared `/events` stream used by the web app.

## 7. Start the web app

In another terminal:

```bash
npm run web:dev
```

Open:

```text
http://localhost:5173/
```

The Vite development server proxies `/api` and `/events` to `http://127.0.0.1:8000`.

A healthy core development setup therefore looks like:

```text
5173  Omnix React/Vite web app
8000  Omnix FastAPI gateway
5432  PostgreSQL (default local port)
```

## 8. Configure an LLM provider

Omnix uses its shared provider registry rather than a chat-specific provider stack. Configure providers through the application Settings/Providers surfaces and the relevant environment/configuration fields.

### LM Studio token

If LM Studio requires API authentication, set `LM_API_TOKEN` before starting the backend:

```bash
export LM_API_TOKEN='your-lm-studio-token'
```

PowerShell:

```powershell
$env:LM_API_TOKEN = 'your-lm-studio-token'
```

The LM Studio provider sends it as a Bearer token. Provider configuration can also supply an API key through the provider settings contract.

Do not put real API keys in documentation, committed source files, screenshots, or test fixtures.

## 9. Optional local model services

Omnix can split model workloads across services/environments. The current Windows launcher is configured around these default loopback ports:

| Service | Default URL/port |
| --- | --- |
| Gateway | `http://127.0.0.1:8000` |
| Launcher dashboard | `http://127.0.0.1:5055` |
| TTS | `http://127.0.0.1:5101` |
| STT | `http://127.0.0.1:5201` |
| Image | `http://127.0.0.1:5301` |
| Hermes | `http://127.0.0.1:8642` |

Environment variables used by the launcher/runtime include:

```text
OMNIX_TTS_URL
OMNIX_STT_URL
OMNIX_IMAGE_URL
OMNIX_GATEWAY_URL
HERMES_BASE_URL
```

```omnix-diagram service-topology
```

The exact worker startup command depends on the local environment and model installation. The important contract is that the configured service URL is reachable and reports the capability/readiness expected by the provider registry.

### Music Studio (optional)

The Music Studio has been measured on an NVIDIA card with 24 GB of memory. The default model needs about 17.5 GB of it
free, the small one about 15 GB. It has its own environment:

1. Run the setup with `OMNIX_SETUP_MUSIC=1`. It builds the `omnix-music` environment from hashed packages.
2. Start Omnix. The launcher starts the music service on port 5601 when that environment exists.
3. Install the ACE-Step 1.5 models under Settings, Models.

The service itself holds no model. It loads one only for a song, after the voice engine has made room, and gives the card
back when no song waits. The settings:

- **Music model**, at the top of the Music Studio, chooses among the installed models and shows how much free GPU
  memory each needs. Choose the small one when music is often refused for lack of GPU memory, for example beside speech
  recognition. The choice holds for the whole installation, needs no restart, and only the installation's owner can make
  it.
- `OMNIX_MUSIC_ENGINE` names the model that is used while nobody has chosen one there, such as
  `ace-step-1.5-turbo` for the small one.
- `OMNIX_MUSIC_ENABLED=0` leaves the service off.
- On Windows with Docker, loading needs about 5 GB of free RAM. If Docker takes too much of it, set `memory` in
  `.wslconfig`.

#### Changing a song's singer (optional)

"Change the singer" in the song editor, and "The music and the voice" where a song is made to sound like a recording,
need four more downloads under Settings, Models, all named SoulX-Singer or
Whisper base, and the audio service, which takes the voices out of the songs. It runs in the `omnix-music` environment
beside the voice engine and needs about 3.5 GB of free GPU memory, 6.5 GB of RAM and 10 GB of commit, plus a margin. It starts
when it is asked for and ends with the song. To change several songs, "Load singer" keeps it in memory until you unload
it or load the music model.

#### ACE Music v1 Flash, a second engine (optional)

[ACE Music v1 Flash](https://acemusic.ai) makes new songs, and redoes and continues the songs it made itself. It can't
make covers or intros, learn a style, sound like a recording or change an upload: ACE-Step does those. An installation
uses one of the two at a time, and the library shows the songs of both.

1. Read the model's licence, the ACE Music v1 Flash Community License Agreement, under Settings, Models. It allows
   commercial use with conditions. Omnix lets only the owner of the installation make songs with it, shows the credit
   that it asks for, and never teaches a style from its songs.
2. Run the setup with `OMNIX_SETUP_MUSIC=1` and `OMNIX_SETUP_MUSIC_FLASH=1`. The second builds the `omnix-music-flash`
   environment (Python 3.13). `OMNIX_MUSIC_FLASH_PYTHON` names another interpreter.
3. Install ACE Music v1 Flash under Settings, Models.
4. Choose it under **Music model** at the top of the Music Studio, which names it only once it is installed. Choose an
   ACE-Step model there to go back.

### Fish Audio S2 Pro TTS engine (optional)

Omnix has two local TTS engines: Qwen3-TTS (default) and Fish Audio S2 Pro. One
is loaded at a time. Choose the engine with **TTS engine** at the top of Voice
Studio: Omnix unloads the current engine, then loads the chosen one, and the
choice becomes the default for every TTS caller (Voice Studio, chat voice, live
calls and new audiobook renders). Loading S2 Pro takes about 45 seconds and
16-18 GB of GPU memory, so it does not fit next to a local LLM on a 24 GB card.
Omnix starts the Fish server through `src/services/tts/fish_api_server.py`, which
loads the checkpoint without fish-speech's 20 GB float32 staging copy (that copy
exhausted the Windows commit limit next to the other services) and sizes the
context with the `fish-s2-pro` setting `max_seq_len` (default 12288 tokens, about
5,000 characters per request; 32768 needs about 4 GB more GPU memory).

S2 Pro needs its own Python 3.12 environment (torch 2.8, transformers 5). The
engine runs the Fish API server from that environment on `127.0.0.1:5102`:

```powershell
git clone --depth 1 https://github.com/fishaudio/fish-speech.git resources/models/tts/fish-speech
conda create -y -n fish-speech python=3.12
uv pip install --python $HOME/miniconda3/envs/fish-speech/python.exe --index-strategy unsafe-best-match `
  --extra-index-url https://download.pytorch.org/whl/cu128 -e "resources/models/tts/fish-speech[cu128]" "tensorboard==2.19.0"
$HOME/miniconda3/envs/fish-speech/Scripts/hf.exe download fishaudio/s2-pro --local-dir resources/models/tts/fish-s2-pro
```

`tensorboard==2.19.0` keeps tensorboard compatible with the protobuf 5 that
fish-speech pins; newer tensorboard fails at import. `OMNIX_FISH_PYTHON`, or
`fish` under `[python.environments]` / `[python.paths]` in `launcher.toml`,
selects another interpreter; the `fish-s2-pro` settings hold the port, checkpoint
and sampling defaults. The server log is `resources/logs/tts/fish-s2-pro.log`.

S2 Pro clones a voice from its sample **and** the exact words spoken in it.
Selecting the engine transcribes, with the configured STT service, every Voice
Library sample that has no transcript yet and saves it beside the sample
(`<voice>.json`, `ref_text`); existing transcripts are kept. Qwen3-TTS uses the
same transcript, so a voice that gains one changes its audiobook voice revision.
The S2 Pro weights are under the Fish Audio Research License (non-commercial
use).

### Image service and model residency

The default Windows launcher starts the lightweight image service without preloading the heavyweight image model:

```text
OMNIX_IMAGE_ENABLED=1
OMNIX_START_IMAGE_SERVICE=1
OMNIX_IMAGE_PRELOAD=0
OMNIX_IMAGE_WARMUP=0
OMNIX_IMAGE_REQUIRE_EXPLICIT_LOAD=1
```

Use the Image Generation workspace to download (if necessary), explicitly load, and unload the selected model. A running image service does not mean model weights are resident in VRAM.

## 10. Hermes Agent sidecar

Hermes is optional and out of process. Normal Chat remains usable when Hermes is disabled/offline.

Windows PowerShell:

```powershell
.\scripts\setup_hermes.ps1
```

Linux/macOS/WSL2:

```bash
bash scripts/setup_hermes.sh
```

The helpers write local defaults similar to:

```env
HERMES_ENABLED=false
HERMES_BASE_URL=http://127.0.0.1:8642
HERMES_TIMEOUT_SECONDS=45
```

Configure Hermes itself:

```bash
hermes setup
hermes model
```

Only set `HERMES_ENABLED=true` after the sidecar is reachable. See [HERMES_SIDECAR_SETUP.md](HERMES_SIDECAR_SETUP.md) for the runtime boundary and skip-install options.

## 11. Launcher dashboard

`python -m app.composition.launcher start` starts Omnix on every platform; `start_all.bat`
and `start_all.sh` are thin wrappers around it. The launcher:

- refuses to start while another launcher is running or still starting;
- checks that the TTS and STT runtimes run Python 3.11 (a missing one is a
  warning: that voice service does not start);
- sets the service URLs and the live-agent/Hermes, Kasa, image-service and
  diagnostic defaults (a variable you set first wins);
- starts the existing PostgreSQL container named by `--postgres-container` and
  waits until it is healthy (the Windows wrapper passes `omnix-postgres`, or
  `OMNIX_POSTGRES_CONTAINER`);
- verifies database connectivity, then applies pending migrations;
- serves the launcher dashboard on port `5055`, asks it to start the gateway,
  and starts the web app once the gateway is healthy;
- opens the dashboard in a browser when `OMNIX_LAUNCHER_OPEN_BROWSER=1`.

On Windows, `start_all.bat` first loads the protected PostgreSQL credential
(section 3) and then calls the launcher:

```powershell
.\start_all.bat                                        # start Omnix
.\start_all.bat --postgres-only                        # only start the PostgreSQL container
.\start_all.bat --database-credential-injected-check   # check without starting services
```

### Interpreters and POSIX

Neither launcher contains workstation paths. Each interpreter resolves from its
environment variable (`RPG_FLUX_PYTHON`, `RPG_TTS_PYTHON`, `RPG_STT_PYTHON`,
`OMNIX_FISH_PYTHON`), then `resources/config/launcher.toml` (copy
`launcher.example.toml`; the local file is ignored by git), then the `rpg-flux`,
`rpg-tts`, `rpg-stt` and `fish-speech` Conda environments under `CONDA_ROOT`
(default `~/miniconda3`).

On Linux and macOS, `./start_all.sh` runs the same `python -m app.composition.launcher start`
(add `--postgres-container <name>` to have it start a Docker container). A
service whose interpreter or tool (for example `npm`) is missing shows as
failed in the dashboard with the reason in its log.

`setup.sh` installs the Linux GPU locks (`requirements/*.linux.lock.txt`).
Both setup scripts start `docker-compose.postgres.yml` only when Docker is
available and nothing already listens on `OMNIX_POSTGRES_PORT` (5432), so an
existing database is never touched.

For local HTTPS, `python src/generate_certs.py --host <name> --ip <address> --out <dir>`
writes a self-signed `cert.pem` and `key.pem` for the names given.

Useful launcher-related environment values include:

```text
OMNIX_APP_OPEN_URL
OMNIX_LAUNCHER_URL
OMNIX_LAUNCHER_AUTO_START
OMNIX_LAUNCHER_OPEN_BROWSER
OMNIX_GATEWAY_STARTUP_TIMEOUT_SECONDS
OMNIX_BLOB_ROOT
```

`OMNIX_GATEWAY_STARTUP_TIMEOUT_SECONDS` defaults to 420 seconds. The launcher
waits that long for the gateway to become healthy and the web app to answer. Increase it for unusually slow
first boots that import or warm large local runtime dependencies.

## 12. Optional Kasa/Tapo smart-home integration

The launcher defines local defaults for TP-Link Kasa discovery/control:

```text
OMNIX_KASA_ENABLED=1
OMNIX_KASA_DISCOVERY_TARGET=255.255.255.255
OMNIX_KASA_TIMEOUT_SECONDS=4
OMNIX_KASA_DEVICE_HOST=
OMNIX_KASA_DEVICE_ALIAS=
```

`python-kasa` is a backend dependency. Credentials, if required for a device family, should be passed through the appropriate local credential/environment path rather than committed to source.

Smart-home actions are governed assistant capabilities; enabling the network adapter does not bypass capability/approval policy.

## 13. Trading and market-data configuration

Trading charts/research depend on configured market-data providers. Use Settings → Trading & Market Data for provider credentials and feature defaults where available.

Examples of current configuration/use include:

- canonical stock/crypto instruments and provider bindings;
- CoinMarketCap-oriented market-data configuration in Settings;
- read-only authoritative market quote capabilities such as Alpaca IEX when configured;
- feature-specific scanner/replay/research/catalyst data services.

Do not assume that enabling market data grants live broker/order authority. Paper simulation and read-only data are distinct from real broker mutation.

## 14. Web research configuration

Settings → Assistant & Chat exposes research-related defaults including:

- default research mode;
- primary web-search provider;
- fallback provider priority;
- research budgets;
- runtime/provider status.

Research integrations may require credentials depending on the configured provider. Keep provider secrets outside browser local state and source control.

## 15. Build and validate

### Frontend

```bash
npm run web:typecheck
npm run web:test
npm run web:test:e2e
npm run web:build
```

### Generated API contracts

```bash
npm --workspace @omnix/web run api:generate
npm --workspace @omnix/web run api:check
```

### Python

Run the relevant focused tests during development and the broader suite before merging:

```bash
pytest
```

Agent-runtime, trading, RPG, persistence, provider, and browser/e2e areas also have dedicated test scripts/suites in `scripts/` and `src/tests/`.

### Database verification

```bash
python -m app.persistence verify
```

## 16. Common troubleshooting

### Browser shows API errors / Vite reports `ECONNREFUSED`

Check the gateway first:

```text
http://127.0.0.1:8000/api/health
```

If it is down, start the FastAPI gateway before debugging the browser app.

### PostgreSQL startup fails

Check:

```bash
docker ps
docker logs omnix-postgres
```

Then verify the DSN and migrations:

```bash
python -m app.persistence health
python -m app.persistence status
python -m app.persistence verify
```

### Backend says SQLite is unsupported

Set `OMNIX_DATABASE_URL` to a `postgresql://...` URL. PostgreSQL is the supported structured runtime backend.

### LM Studio returns unauthorized

Set `LM_API_TOKEN` or the provider API-key configuration and restart/reload the provider as appropriate.

### Image Generation says model unloaded

That is expected with explicit-load mode. Use Image Generation to download/check the model and load weights before submitting a generation job.

### Image worker is unavailable

Check `OMNIX_IMAGE_ENABLED`, `OMNIX_IMAGE_URL`, the worker process, and Settings/Diagnostics runtime status.

### TTS/STT work remains queued or fails

Check that the service URL is configured and the corresponding worker/provider reports healthy. Voice and STT jobs use dedicated GPU resource classes and require the matching service environment.

### Hermes features are unavailable

Keep normal Chat running, then verify:

```text
HERMES_ENABLED=true
HERMES_BASE_URL=http://127.0.0.1:8642
```

and ensure the Hermes sidecar itself is running/configured.

### Smart-home device is not found

Verify local-network reachability, `python-kasa`, the discovery target, device credentials if applicable, and any explicitly pinned host/alias.

### Frontend types are stale after an API change

Regenerate and check the OpenAPI-derived client/types:

```bash
npm --workspace @omnix/web run api:generate
npm --workspace @omnix/web run api:check
```

## 17. Production/operator considerations

Omnix is designed local-first, but the same rules apply when services are split across machines:

- bind public services intentionally; development defaults use loopback;
- use strong database credentials;
- terminate TLS and authenticate any non-loopback service exposure;
- isolate model workers and secrets appropriately;
- keep PostgreSQL backups coordinated with blob/artifact backups;
- use the persistence backup/recovery tooling and verify restore procedures;
- do not expose unrestricted agent workspace/broker capabilities to untrusted networks;
- keep destructive tool actions behind explicit approval and scope controls.

For the deeper component model, see [ARCHITECTURE.md](ARCHITECTURE.md).

## Listener defaults

Omnix-managed listeners bind to `127.0.0.1`. `OMNIX_BIND_HOST` selects the address;
any non-loopback address also requires `OMNIX_ALLOW_LAN=true`. The launcher
passes the validated address to gateway, web, STT, TTS and image services.
Legacy `OMNIX_TTS_HOST` and `OMNIX_GATEWAY_HOST` listener settings are replaced
by `OMNIX_BIND_HOST`.

For an explicitly exposed Vite listener, set `OMNIX_BIND_HOST=0.0.0.0` and
`OMNIX_ALLOW_LAN=true` before running `npm --prefix web run dev:lan`
or `npm --prefix web run preview:lan`. Add the browser's exact origin
to `OMNIX_ALLOWED_ORIGINS` and hostname to `OMNIX_ALLOWED_HOSTS`. Allowed CORS
origins default to localhost and 127.0.0.1 on ports 5173 and 4173. Wildcards
are rejected. Configure an authenticated ingress before exposing a deployment.

The gateway, launcher and model services validate `Host` for every request.
`OMNIX_ALLOWED_HOSTS` extends the default localhost and loopback allow-list.
Every POST, PUT, PATCH and DELETE requires `X-Omnix-Client` (for example `web`,
`gateway` or `cli`); browser mutation and WebSocket origins must be explicitly
allowed. The web client and launcher UI add the header automatically.
