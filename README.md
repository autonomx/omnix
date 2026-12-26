# Omnix

> A local-first AI workstation for chat, live conversation, deterministic RPG, long-form storytelling, podcast production, voice synthesis, image generation, trading research, and governed agent workflows.

Omnix brings creative work, research, automation, and operational visibility into one React application backed by FastAPI and PostgreSQL. Feature modules share the same provider/model registry, jobs and runs, assets and artifacts, settings, diagnostics, and event infrastructure.

[Open the documentation portal](docs/index.html) · [Browse the feature catalog](docs/FEATURES.md) · [Read the architecture](docs/ARCHITECTURE.md)

## Download

**[Download Omnix for Windows](https://github.com/autonomx/omnix/releases/latest)**: get `Omnix-Setup-<version>.exe` from the latest release and run it.

- **Requirements:** Windows 10 or 11 (64-bit). Chat works on any machine with a provider API key; local voice and image models need an NVIDIA GPU with a recent driver.
- **Nothing else to install.** The installer brings its own Python, PostgreSQL and web app, and installs for your user only (no administrator rights). It is about 250 MB: the GPU runtime and models are not inside it.
- **First run:** sign in, then the setup screen checks your hardware and offers the GPU runtime and models with their sizes and whether each fits this machine. Nothing large downloads until you choose it, and you can come back later in Settings → Models.
- **The installer is not code-signed yet,** so Windows SmartScreen may show "Windows protected your PC". Choose **More info**, then **Run anyway**. Check that the file came from this repository's Releases page.
- **Updates:** Omnix checks this repository's releases, downloads a new version in the background and installs it when you quit.
- **Your data** stays in `%LOCALAPPDATA%\OmnixDesktop` and is kept when you uninstall (Settings → Apps → Omnix).

A macOS build is not published yet. To run Omnix from source instead, see [Run Omnix locally](#run-omnix-locally).

## What Omnix includes

- A shared React + TypeScript + Vite browser application under `web`.
- A FastAPI gateway with typed Pydantic contracts, service boundaries, and compatibility handoffs.
- PostgreSQL as the supported authoritative structured-data runtime.
- Local or remote provider integrations for LLM, TTS, STT, image, market-data, and governed external capabilities.
- Durable jobs/runs for long-running work, progress, logs, cancellation, retries, and resource ownership.
- Shared assets, reports, and artifact references for generated media and documents.
- Shared SSE events and WebSocket-capable realtime paths for progress and live conversation.
- A governed assistant and agent runtime with scoped capabilities, evidence, acceptance, review, and recovery.

## Workspace tour

The main mode switcher exposes eight primary workspaces. The screenshots below are repository assets in `docs/images`; runtime data, provider status, and available controls vary by local configuration.

### Chat and Assistant

Chat is the primary conversational surface at `/chatbot`. It supports persistent sessions, System or Character identity, provider/model selection, streaming responses, image and text context, memory, research, governed tools, artifacts, and long-running agent runs.

![Omnix Chat workspace with sessions, assistant activity, tool calls, and live voice](docs/images/chat.png)

Typical path:

1. Start or resume a session and choose the identity mode.
2. Confirm the provider, model, voice, and research defaults.
3. Send a prompt, attach supported context, or open Live Chat.
4. Review streamed output, tool calls, jobs, citations, and artifacts.
5. Keep durable results in sessions, assets, reports, or generated documents.

The browser owns presentation, drafts, filters, and playback controls. Session state, jobs, capability grants, generated outputs, and authoritative context remain backend-owned.

### Live Chat and live conversation

Live Chat is the immersive/fullscreen conversation surface connected to Chat. It combines a live room, character presence, private transcript, microphone capture, text fallback, turn timing, interruption handling, and TTS playback.

![Omnix Live immersive conversation room with character presence and private conversation panel](docs/images/live_chat.png)

A live turn crosses several boundaries: browser input and device state, STT capture, session turn coordination, provider/model response, accepted-final routing, TTS delivery, transcript persistence, and diagnostics. A reachable worker does not by itself prove that the complete turn is ready.

### Audiobook

Audiobook is a long-form production workspace at `/audiobook`. It takes a manuscript through quote extraction and review, speaker assignment, voice casting, sample previews, chapter rendering, and export. Source revisions and long-running work are tracked through shared assets and durable jobs.

![Audiobook library showing projects, production status, and source books](docs/images/audiobook1.png)

![Audiobook project showing its production steps, render status, and chapter outline](docs/images/audiobook2.png)

Review extracted spans before starting classification, then assign voices and preview passages before rendering chapters. Completed exports include their source and render provenance. See the [feature catalog](docs/FEATURES.md) and the operations guide at `docs/architecture/OMNIX_AUDIOBOOK_V1_OPERATIONS.md` for more detail.

### RPG (work in progress)

RPG is a deterministic simulation at `/rpg`. AI helps with presentation and interaction, but it does not own the game state. The route includes campaign/session selection, hero and party state, survival and equipment, world/location panels, objectives, journal, combat, structured turns, replay/checkpoints, reports, world authoring, and optional Hermes suggestions.

![Omnix RPG workspace with hero rail, story scene, world location, and world state](docs/images/rpg.png)

> **Work in progress:** the deterministic session and structured turn foundations are active while content completeness, generated artwork, world enrichment, and some authoring/editor flows continue to evolve. Treat placeholder presentation and optional generated media as non-authoritative until the corresponding backend state is accepted.

RPG workflow:

1. Create or select a world, campaign, and active session.
2. Review the player, party, location, world state, and available actions.
3. Submit a structured turn or choose a quick action.
4. Wait for the authoritative result and inspect the narrative/combat readout.
5. Review journal, objectives, replay state, reports, and any accepted generated assets.
6. Treat Hermes output as reviewed proposals, never as a replacement for deterministic RPG state.

### Storyteller

Storyteller is the long-form writing workbench at `/storyteller`. It combines local editing continuity with server-backed generation actions and a story library. Use it for premise development, drafting, revision, chapter/scene organization, interactive moves, reading, narration, and export.

The workflow is:

1. Enter a title and premise, then choose writing mode, tone, and style.
2. Generate or edit a draft and derive chapters/scenes from the document.
3. Apply targeted actions such as continue, rewrite paragraph, expand scene, dialogue polish, and summarize.
4. Select chapters/scenes and keep the document organized in the story library.
5. Optionally assign voices, generate narration or chapter audio, and export shared assets.

No dedicated Storyteller screenshot is currently present in `docs/images`; the feature catalog documents the current route and output model in more detail.

### Podcast

Podcast turns an episode brief and participant configuration into a staged multi-speaker production at `/podcast`.

![Omnix Podcast workspace with episode setup, participants, and live production stages](docs/images/podcast.png)

Configure topic, audience, duration, format, tone, language, speaker identities, beliefs, personalities, styles, goals, instructions, and voices. Review the generated script before audio production. The shared pipeline is producer plan, performance script, speaking turns, mix, and renderer. Live previews and final renders are separate outputs; final audio is stored as a shared asset.

### Voice Studio

Voice Studio is the main TTS production surface at `/voice`. It separates reusable voice identity from synthesis jobs: voice profiles live in the library, scripts define content, and jobs produce audio assets with playback and recovery state.

![Omnix Voice Studio with cloning controls, voice library, and jobs/playback queue](docs/images/voice_studio.png)

Use Voice Studio to:

- Create single-speaker or multi-speaker scripts.
- Search, preview, and assign reusable voice profiles.
- Assign a speaking style for each speaker.
- Tune stability, similarity, style, speed, pitch, volume, and effects.
- Submit TTS jobs and follow resource class, stages, logs, progress, and output references.
- Compare active, recent, and failed jobs, then retry or recover.

TTS readiness requires a usable voice profile, a provider advertising TTS capability, valid speaker segments, a reachable worker, and compatible output settings.

### Music Studio

The Music Studio at `/music` makes full songs with sung vocals on your own NVIDIA graphics card, with ACE-Step 1.5. Describe a song or write its lyrics, get two takes, keep one, then redo a part, make it longer, cover it in another style or mix its layers. Every edit is a new version, so the earlier ones stay. It is an optional installation: see [SETUP.md](docs/SETUP.md). A second engine can be used instead, under its own licence: [ACE Music](https://acemusic.ai) v1 Flash.

### Image Generation

Image Generation at `/image-generation` makes model residency explicit. A healthy service process may still have no model loaded, so download completeness, load state, worker readiness, and GPU/resource availability are checked before generation.

![Omnix Image Generation workspace with references, generation controls, and image assets](docs/images/image_generation.png)

Workflow:

1. Discover image-capable providers and models.
2. Check download, completeness, load, worker, and resource state.
3. Download missing files when permitted and explicitly load the selected model.
4. Enter a prompt and optional reference images, then submit an image job.
5. Follow generation and asset-storage stages through shared events.
6. Open the latest result or Image Assets gallery and retain prompt/provider/model metadata.

Unload heavyweight models when reclaiming GPU memory. Provider credentials, including gated model tokens, belong in protected environment/configuration storage.

### Trading

Trading is a charting, research, replay, alerting, strategy, and paper-simulation workstation at `/trading`. It is deliberately separated from unrestricted broker mutation authority.

![Omnix Trading workspace with candlestick chart, indicators, watchlist, and paper-trading bar](docs/images/trading.png)

The trading workflow is:

1. Select an instrument, provider binding, data source, and supported interval.
2. Configure chart tabs/layouts, chart type, indicators, drawings, and linked panels.
3. Add watchlists, comparisons, alerts, scanner criteria, or research context.
4. Use replay and backtest tools to test a hypothesis against historical data.
5. Review AI/Hermes analysis with its provenance and research context.
6. Use the paper-trading surface only with an explicitly configured paper account.

Market data provenance, chart workspace state, paper balances, orders, positions, and simulated fills are backend-owned or provider-owned according to their contract. AI analysis is research until a deterministic strategy/runtime explicitly owns execution authority.

## Shared platform model

Most feature work follows the same lifecycle:

```text
User input
  -> route through the shared gateway
  -> select domain service, provider, model, capability, or job
  -> execute inline or as a durable job/run
  -> stream progress and state through SSE or WebSocket
  -> persist structured truth in PostgreSQL
  -> register media/documents as shared assets or reports
  -> render, review, accept, retry, or recover
```

### Providers and models

Providers describe connection and capability families. Models describe selectable implementations, location, resource hints, health, and defaults. Feature code should select by capability through the shared registry instead of embedding provider-specific branching in every workspace.

### Jobs and runs

Use the shared job/run model for work that needs progress, cancellation, retries, logs, resource scheduling, or durable recovery. Jobs carry module/type identity, resource class, input references, semantic stages, status, progress, logs, and output references.

### Assets, reports, and artifacts

Generated audio, images, transcripts, stories, reports, exports, checkpoints, and other durable outputs are indexed through shared asset/artifact contracts. PostgreSQL stores structured metadata and relationships; large binary content remains in file/blob storage and is referenced by the asset record.

### Settings and diagnostics

Settings expose the supported configuration surface with scope, owner, writeability, application timing, and restart semantics. Diagnostics correlate gateway health, workers, providers, model residency, event streams, jobs, logs, and persistence without creating a second source of truth.

## Architecture

```text
Browser: React + TypeScript + Vite
  | typed API client, Query cache, UI state, design system, events
  v
FastAPI gateway
  | domain services, providers, jobs, assets, reports, settings, diagnostics
  | agent runtime, capability broker, compatibility handoff
  +--> PostgreSQL: authoritative structured state, migrations, recovery
  +--> blob/artifact storage: media, reports, exports, model resources
  +--> local or remote services: LLM, TTS, STT, image, Hermes, market data
```

The browser renders backend truth and submits intent. Backend services own domain state, capability authority, acceptance, evidence, review subjects, and recovery decisions. Model output is a proposal or evidence, not authority.

## Run Omnix locally

### Prerequisites

- Git.
- A supported Python version for the repository dependencies.
- Python, `pip`, and a virtual environment or Conda environment.
- Node.js and npm.
- Docker Desktop or another Docker-compatible runtime for PostgreSQL.
- Optional GPU/runtime dependencies for local LLM, TTS, STT, or image services.
- Optional provider credentials for remote APIs, gated model downloads, market data, or integrations.

### 1. Start PostgreSQL

PostgreSQL is the supported structured runtime database. Start the repository service:

```powershell
docker compose -f docker-compose.postgres.yml up -d
```

Set the connection URL without committing credentials:

```powershell
$env:OMNIX_DATABASE_URL = "postgresql://omnix:<password>@127.0.0.1:5432/omnix"
```

Run migrations and verify persistence:

```powershell
$env:PYTHONPATH = "src"
python -m app.persistence migrate
python -m app.persistence verify
```

### 2. Start the FastAPI gateway

PowerShell:

```powershell
$env:PYTHONPATH = "src"
python -m uvicorn app.composition.gateway.main:app --host 127.0.0.1 --port 8000
```

Bash, Linux, macOS, or WSL:

```bash
export PYTHONPATH=src
python -m uvicorn app.composition.gateway.main:app --host 127.0.0.1 --port 8000
```

Verify `http://127.0.0.1:8000/api/health` before diagnosing feature-specific failures.

### 3. Install and start the web app

In another terminal:

```bash
npm install
npm run web:dev
```

Open `http://localhost:5173/`. Vite proxies `/api` and `/events` to the gateway on port `8000`.

### Default local service map

| Service | Default port | Role |
| --- | ---: | --- |
| Web / Vite | `5173` | Browser application and development proxy |
| FastAPI gateway | `8000` | API, events, orchestration, and diagnostics |
| PostgreSQL | `5432` | Authoritative structured persistence |
| Launcher dashboard | `5055` | Optional Windows service control |
| TTS worker | `5101` | Speech synthesis |
| STT worker | `5201` | Transcription |
| Image service | `5301` | Image generation and model residency |
| Hermes sidecar | `8642` | Optional proposal/planning assistance |

Heavy model dependencies can run in separate processes, environments, or containers. The service boundary and environment variables are the contract; workstation-specific absolute paths are not.

## Providers, credentials, and optional services

Configure provider defaults through Settings and the relevant environment variables. Keep API tokens, database passwords, Hugging Face credentials, and integration secrets out of source, screenshots, browser storage, and committed fixtures.

For LM Studio authentication:

```powershell
$env:LM_API_TOKEN = "your-lm-studio-token"
```

## OpenAI-compatible endpoints

Omnix has one local OpenAI-shaped API surface plus an upstream provider
adapter. They serve different purposes and should not be treated as one
unrestricted proxy.

| Surface | Base URL | Main endpoints | Notes |
| --- | --- | --- | --- |
| Governed agent model gateway | `http://127.0.0.1:8000/api/agent-model/v1` | `GET /models`, `POST /chat/completions` | Requires `X-Omnix-Agent-Run-Id`, uses the run-bound provider/model, and enforces agent budgets and policy |
| Upstream OpenAI-compatible provider | Configured provider URL, commonly ending in `/v1` | Omnix calls `<base_url>/chat/completions` | Use for LM Studio, llama.cpp, OpenRouter, Azure-style, or other compatible deployments |

Local clients that need a general `/v1` chat endpoint, such as Open WebUI or
SDK scripts, should use the model server directly (LM Studio or llama.cpp).

The agent gateway is stricter. Discover the exact model bound to an existing
durable run, then pass that model ID unchanged:

```bash
curl http://127.0.0.1:8000/api/agent-model/v1/models \
  -H "X-Omnix-Agent-Run-Id: <durable-agent-run-id>"
```

Its completion endpoint supports JSON and SSE streaming, tools as model-call
options, multimodal message parts, optional session binding, provider/model
validation, authoritative run context, and output-token budget enforcement.
The custom run headers bind the request to Omnix state; they are not a
replacement for deployment authentication. Model output can propose tool calls
but cannot grant capabilities or execute tools.

See the [complete OpenAI compatibility guide](docs/OPENAI_COMPATIBILITY.md) for
endpoint schemas, curl and Python examples, status codes, provider setup,
realtime boundaries, and current implementation limitations.

Hermes is optional and runs as a sidecar. Setup helpers are available for Windows and POSIX environments:

```powershell
.\scripts\setup_hermes.ps1
```

```bash
bash scripts/setup_hermes.sh
```

Leave `HERMES_ENABLED=false` until the sidecar is reachable. Omnix retains capability/policy authority and application state.

## Development workflow

1. Read [ARCHITECTURE.md](docs/ARCHITECTURE.md) to find the owning layer.
2. Read [FEATURES.md](docs/FEATURES.md) to understand the user-facing workspace and shared concepts.
3. Make the smallest coherent change in the shared app/service boundaries.
4. Add focused regression coverage for behavior and failure modes.
5. Regenerate API contracts when backend schemas change.
6. Add forward PostgreSQL migrations for persistence changes.
7. Inspect the complete diff and run validation after the final mutation.

New browser UI belongs under `web`. Reuse the typed API client, shared event client, provider/model registry, jobs/runs, assets/artifacts, settings, diagnostics, and capability policy. Do not add new behavior to the retired classic template/static browser UI.

### Useful commands

```bash
npm run web:typecheck
npm run web:test
npm run web:test:e2e
npm run web:build
npm run web:preview
python -m pytest src/tests/unit -q --tb=short
```

For trading-focused frontend checks:

```bash
npm run test:trading
npm --workspace @omnix/web run typecheck:trading
npm --workspace @omnix/web run test:e2e:trading
```

## Repository scripts

Optional environment manifests and their setup/download helpers live under
`scripts/requirements/`; service and test helpers live under `scripts/`. This
keeps the root focused on application entrypoints and configuration. The moved
helpers resolve the repository root themselves and can be launched from the
root or another working directory:

| Location | Purpose |
| --- | --- |
| `scripts/requirements/activate_env.bat` / `scripts/requirements/activate_env.sh` | Open a shell with the project virtual environment activated |
| `scripts/requirements/bootstrap_omnix_flux_env.ps1` | Provision the optional CUDA/image conda environment |
| `scripts/requirements/download_model.bat` / `scripts/requirements/download_model.sh` | Download the example GGUF model into `resources/models/llm` |
| `scripts/requirements/download_tts_only.bat` | Download the Qwen3-TTS model into `resources/models/tts` |
| `scripts/start_parakeet_stt.bat` | Start the Windows Parakeet/Nemotron STT service on port `5201` |
| `scripts/run_tests.bat` | Run the legacy Windows pytest groups |
| `scripts/run_playwright_tests.py` | Run the Playwright, API, frontend, and live-voice suites |

The root `setup.bat`/`setup.sh`, `start_all.bat`/`start_all.sh` and
`start_llama_server.sh` (llama.cpp on port 8180) remain at the root because they
are the primary launch entrypoints. `start_all.sh` wraps `python -m app.composition.launcher
start`; container images and Compose profiles live in `deploy/docker/` and
`docker-compose.yml` (see [OPERATIONS.md](docs/OPERATIONS.md#containers)).

## Documentation

The repository keeps Markdown as editable source and generates browser-facing HTML counterparts:

- [Documentation portal](docs/index.html)
- [Documentation overview](docs/README.md) · [HTML](docs/README.html)
- [Feature catalog](docs/FEATURES.md) · [HTML](docs/FEATURES.html)
- [Architecture guide](docs/ARCHITECTURE.md) · [HTML](docs/ARCHITECTURE.html)
- [Setup guide](docs/SETUP.md) · [HTML](docs/SETUP.html)
- [Development guide](docs/DEVELOPMENT.md) · [HTML](docs/DEVELOPMENT.html)
- [Operations guide](docs/OPERATIONS.md) · [HTML](docs/OPERATIONS.html)
- [Hermes sidecar setup](docs/HERMES_SIDECAR_SETUP.md) · [HTML](docs/HERMES_SIDECAR_SETUP.html)
- [Platform specification](SPEC.md) · [HTML](SPEC.html)

After changing a Markdown source, regenerate the HTML pages from the repository root:

```bash
python docs/render_docs.py
```

Screenshots belong under `docs/images` and should be referenced with repository-relative Markdown paths. The renderer converts those images into responsive, captioned HTML figures and rewrites internal Markdown guide links to `.html` targets.

## Safety and authority boundaries

- PostgreSQL is the supported structured runtime database.
- The browser is not the authoritative store for sessions, RPG state, paper accounts, jobs, assets, or settings consumed by other processes.
- LLM/Hermes output does not grant tools, credentials, network access, destructive effects, or trading execution authority.
- Capability grants are explicit and scoped; approval policy cannot expand issued authority.
- Trading AI remains research or paper analysis unless deterministic execution policy explicitly owns the effect.
- Optional services may be unavailable without invalidating the core web shell.

## Project map

```text
web/           React workspaces, routing, API clients, state, events, tests
src/app/composition/gateway/        FastAPI browser/API boundary
src/app/providers/      Provider and model integration layer
src/app/jobs/           Shared job/run contracts and stores
src/app/assets/         Shared asset/artifact handling
src/app/apps/rpg/            Deterministic RPG domain and APIs
src/app/apps/trading/        Market data, research, replay, alerts, strategies, paper state
src/app/platform/agent_runtime/  Planning, grants, execution, evidence, review, recovery
src/app/persistence/    PostgreSQL runtime, migrations, repositories, blob storage
scripts/requirements/   Optional RPG/image manifests and setup/download helpers
docs/                   Human-maintained guides and generated HTML references
docs/images/            Workspace screenshots used by the docs
resources/              Models, examples, logs, and runtime resources
```

## Status

Omnix is actively evolving. The core web shell, shared platform contracts, feature workspaces, and documentation portal are in active development. RPG content/world authoring and optional model/service integrations should be treated as work in progress and environment-dependent.
