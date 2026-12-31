"""What the Omnix system map says: nodes, runtime edges and flows, written by hand.

scripts/system_map.py builds docs/architecture/omnix-system-map.{json,html} from this file. Feature
dependency and mount edges are not listed here: the build reads them from the feature catalog and each
feature.py, so they cannot drift. Everything else is a reading of the code; src/tests/scripts/test_system_map.py
fails when a cited path disappears, a flow hop has no edge, or the committed map is not a fresh build.
"""
from __future__ import annotations

LAYERS = [
    {"id": "client", "label": "Browser & desktop", "color": "#3b82f6"},
    {"id": "edge", "label": "Composition & edge", "color": "#8b5cf6"},
    {"id": "platform", "label": "Platform capabilities", "color": "#0ea5e9"},
    {"id": "apps", "label": "Apps", "color": "#10b981"},
    {"id": "kernel", "label": "Shared kernel", "color": "#f59e0b"},
    {"id": "data", "label": "Data", "color": "#ef4444"},
    {"id": "gpu", "label": "Local model services", "color": "#ec4899"},
    {"id": "external", "label": "External providers", "color": "#64748b"},
]


def node(id, label, layer, summary, paths, *, feature=None, port=None, key_files=(), invariants=(), tests=(), docs=()):
    n = {"id": id, "label": label, "layer": layer, "summary": summary, "paths": list(paths)}
    if feature:
        n["feature_id"] = feature
    if port:
        n["port"] = port
    if key_files:
        n["key_files"] = list(key_files)
    if invariants:
        n["invariants"] = list(invariants)
    if tests:
        n["tests"] = list(tests)
    if docs:
        n["docs"] = list(docs)
    return n


A = "src/app/"
NODES = [
    # ---- client
    node("desktop", "Desktop app", "client",
         "Electron shell that hosts the web app and boots/supervises the Python services. Installers publish as GitHub releases (unsigned). "
         "Staging (desktop/staging/stage.py) ships git-tracked files only; the voice library holds default_ref plus SHIPPED_VOICES (resources/assistant).",
         ["desktop/", A + "desktop/"], key_files=[A + "desktop/service_boot.py", A + "desktop/supervise.py"],
         docs=["docs/DESKTOP_APP_ROADMAP_2026-10-21.md"]),
    node("web_shell", "Web app shell", "client",
         "React 19 + Vite 7 SPA. modulesManifest.ts registers 20 workspace modules; routes, nav, view-API scope and runtimes derive from it. ModuleWorkspace lazy-loads; viewRuntime starts only the active module's controllers. design/ holds the tokens, the motion tokens and their reduced-motion gate (motion.css, motion/), and the press response and travelling pill that only a data-motion-scope root gets.",
         ["web/src/app/", "web/src/main.tsx", "web/src/design/"], port="5173 (dev)",
         key_files=["web/src/app/modulesManifest.ts", "web/src/features/ModuleWorkspace.tsx", "web/src/app/viewRuntime.ts", "web/src/app/router.tsx", "web/src/design/motion.css"],
         invariants=["One browser app; never add a second frontend framework.", "Browser state is presentation only; backend owns domain truth."]),
    node("web_chat", "Chat workspace", "client",
         "/chatbot: chats, characters, Live Chat calls (voice, portrait video, group calls with up to four guests), memory tab, generative UI, agent runs.",
         ["web/src/features/assistant/"], key_files=["web/src/features/assistant/module.ts"],
         tests=["web/src/features/assistant/"]),
    node("web_rpg", "RPG workspace", "client",
         "/rpg: campaign play, World Forge, maps, game-master panel. Backend modules: rpg, hermes.",
         ["web/src/features/rpg/"], key_files=["web/src/features/rpg/module.ts"]),
    node("web_trading", "Trading workspace", "client",
         "/trading: charting terminal (Lightweight Charts, TradingView-parity), scanners, alerts, catalysts, research.",
         ["web/src/features/trading/"], key_files=["web/src/features/trading/module.ts"]),
    node("web_media", "Media studios", "client",
         "Storyteller, Audiobook, Podcast, Voice, Voice Cloning, STT, Image Generation, Dubbing workspaces, and the Music Studio. "
         "Job progress is polled (Audiobook: react-query refetchInterval 3-5 s; Image Generation: 1.5 s while a job is active). "
         "Image Generation also listens to /events, through its own EventSource, to invalidate its job and asset queries. "
         "Storyteller follows its story job on the shared /events stream (useJobEventRefresh: job.running shows writing..., "
         "job.completed shows the page) and polls once a second only while that stream is closed (useStoryJob.ts). "
         "Podcast's live avatars speak the preview through the Chat workspace's TTS socket and portrait link "
         "(assistant workspace/character-speech-player.ts, portrait/CharacterStage.tsx; avatar socket ?character_id=).",
         ["web/src/features/storyteller/", "web/src/features/audiobook/", "web/src/features/podcast/", "web/src/features/voice/",
          "web/src/features/voice-cloning/", "web/src/features/stt/", "web/src/features/image-generation/", "web/src/features/dubbing/",
          "web/src/features/music/"]),
    node("web_platform", "Platform views", "client",
         "Providers, Models, Jobs, Assets, Reports, Settings, Setup, Diagnostics.",
         ["web/src/features/platform/", "web/src/features/settings/", "web/src/features/setup/"]),
    node("web_api", "Typed API client", "client",
         "Transport + kernel client. Each feature calls the gateway through features/<name>/api/gateway.ts with schemas from its generated.ts (from the gateway OpenAPI + route-owners.json).",
         ["web/src/api/", "web/src/api/generated/"], key_files=["web/src/api/client.ts", "web/src/api/generated/openapi.json", "web/src/api/generated/route-owners.json", "web/scripts/generate-api-types.mjs", "scripts/export_gateway_openapi.py"],
         invariants=["Refresh generated API artifacts in the same change as a backend contract change (npm --workspace @omnix/web run api:generate, then api:check)."]),
    node("web_events", "Event client (SSE)", "client",
         "Consumes the gateway /events stream (IDs + heartbeats) and invalidates TanStack Query caches; useJobEvents for job progress. A refetch trigger only: content comes from the REST reads. Used by chat (useChatJob.ts, 1 s polling when the stream is closed) and the platform jobs view; Image Generation opens its own EventSource.",
         ["web/src/events/"], key_files=["web/src/events/eventClient.ts", "web/src/events/useJobEvents.ts"]),
    # ---- edge
    node("launcher", "Launcher", "edge",
         "Operator launcher/dashboard: runs release migrations, then starts and supervises the gateway and GPU services from code-defined ServiceSpecs (service_manager.py); "
         "startup-critical services first, the rest (TTS, STT, portrait) deferred to a background thread. launcher.toml only configures interpreters. The gateway, not the launcher, starts the job worker.",
         [A + "composition/launcher/"], port="5055", key_files=[A + "composition/launcher/service_manager.py", "start_all.bat"]),
    node("gateway", "FastAPI gateway", "edge",
         "Browser-facing API (app.composition.gateway.main:app). Mounts every feature's routers, kernel routes (chat, jobs, assets, events, replay), websockets. Serving roles own request-driven chat dispatch (in-process _ChatGenerationDispatcher threads). "
         "The background role (OMNIX_GATEWAY_BACKGROUND_ROLE: worker by default, or api / scheduler / job_worker) decides whether this process also runs schedulers, the outbox relay and recovery; scripts/run_omnix_gateway.py starts the local job worker.",
         [A + "composition/gateway/"], port="8000",
         key_files=[A + "composition/gateway/app_factory.py", A + "composition/gateway/feature_registry.py", A + "composition/gateway/kernel_routes/", A + "composition/gateway/event_loop_lag_monitor.py"],
         invariants=["Never block the gateway event loop (trading jobs run on their own loop thread).", "The lag monitor lets go of its thread snapshot (event_loop_lag_monitor.py): kept, it holds every running job's data until a full garbage collection, which stops every thread.", "Ingress allowlist is shared with the Vite proxy."],
         tests=["src/tests/api/gateway/", "src/tests/unit/gateway/"], docs=["docs/architecture/OMNIX_PRODUCTION_INGRESS.md", "docs/architecture/ADR-0011-worker-api-gateway-split.md"]),
    node("worker", "Job worker pools", "edge",
         "Standalone durable job workers (python -m app.composition.worker), started as a child by scripts/run_omnix_gateway.py. Feature BackgroundWorkers that require run_job_workers (audiobook, RPG, agent runtime, voice automation and engine swaps) run only here. Claim registered job types with SKIP LOCKED + per-attempt lease tokens; bounded resource pools. "
         "Runs job pools only: schedulers, the outbox relay and recovery belong to the gateway's background role (OMNIX_GATEWAY_BACKGROUND_ROLE, default worker).",
         [A + "composition/worker/", A + "composition/worker_runtime/"],
         invariants=["Durable leases fence stale completion; recovery finalizes abandoned work once."],
         docs=["docs/architecture/ADR-0013-durable-job-fencing.md"]),
    node("runtime", "Runtime kernel", "edge",
         "Immutable RuntimeConfig -> RuntimeCapabilities (serve_api, run_chat_dispatch, own_background_runtime, run_recovery, run_schedulers, run_job_workers, run_local_tts, use_remote_tts). Feature catalog resolves enabled features and their depends_on.",
         [A + "runtime/", A + "composition/runtime_composition.py"],
         key_files=[A + "runtime/config.py", A + "runtime/capabilities.py", A + "runtime/feature_catalog.py", A + "runtime/scheduler.py", A + "runtime/ownership_fencing.py"],
         invariants=["Process capabilities never expand agent or trading authority.", "Explicit composition; no runtime patching (ADR-0014/0015).", "Modules import each other only through declared contracts in the depends_on direction (ADR-0016)."],
         tests=["src/tests/kernel/"], docs=["docs/architecture/ADR-0014-explicit-runtime-composition.md", "docs/architecture/ADR-0016-platform-tiers.md", "docs/architecture/OMNIX_RUNTIME_INVARIANTS.md"]),
    node("security", "Security & auth", "edge",
         "Sign-in (accounts, guests, invites, Google) on by default; request guard, rate limits, run tokens, URL policy, keychain/secret stores, service credentials; on the cloud profile, each workspace's own sealed keys, operator-only installation rights, and the operator's account commands (composition/operator_cli.py: invites, the operator role, one-time password-reset links, resealing keys after a rotation, deleting an account with persistence/account_deletion.py); no program an account names runs, and OIDC is refused.",
         [A + "security/", A + "composition/operator_cli.py"], key_files=[A + "security/auth/", A + "composition/operator_cli.py", A + "security/request_guard.py", A + "security/run_tokens.py", A + "security/secrets.py", A + "security/provider_secret_store.py", A + "security/workspace_secrets.py"],
         invariants=["Secrets live in credential/env stores, never browser state or committed defaults.",
                     "On the cloud profile a workspace's keys are its own (sealed in PostgreSQL by OMNIX_SECRET_KEY); the environment and the installation's credentials are never read for an account."], tests=["src/tests/security/"]),
    # ---- platform
    node("chat", "Chat", "platform",
         "Sessions/messages, admission, durable generation jobs, compaction, context budget, generative UI, assist modes, live-call actions/greeting/tasks/proactive lines, the post-call recap job, camera and screen glances, a watched film's story so far (screen_story.py), overlap judge.",
         [A + "platform/chat/"], feature="chat",
         key_files=[A + "platform/chat/admission.py", A + "platform/chat/generation_jobs.py", A + "platform/chat/live_overlap_judge.py", A + "platform/chat/generative_ui/", A + "composition/gateway/kernel_routes/core_chat_routes.py"],
         invariants=["Recovery finalizes an abandoned chat generation once.", "Chat asks the agent runtime about a typed turn only through turn_routing.route_typed_turn, which owns the turn deadline, the routing context and the routing metadata kept on the user message."], tests=["src/tests/chat/"],
         docs=["docs/architecture/OMNIX_CHAT_GENERATIVE_UI_ROADMAP.md"]),
    node("live_voice", "Live voice (calls)", "platform",
         "Live Chat calls. Prompt pipeline (profile -> spoken style -> companion context -> cache -> dependency timings), LLM routing/stream, TTS lane with speculative phrases and silent-take retry, PCM/avatar websockets, call roster, portrait link, release gates.",
         [A + "platform/live_voice/"], feature="live-voice",
         key_files=[A + "platform/live_voice/pipeline.py", A + "platform/live_voice/llm/routing.py", A + "platform/live_voice/speech/tts_lane.py",
                    A + "platform/live_voice/transport/websocket.py",
                    A + "platform/live_voice/transport/avatar_websocket.py", A + "platform/live_voice/portrait/link.py"],
         invariants=["The voice is never held up by the portrait (bounded queue; drop and mark degraded).", "Do not restart services during a live call."],
         tests=["src/tests/live_voice/"], docs=["docs/roadmap/LIVE_COMPANION_ROADMAP_2026-11-15.md", "docs/architecture/OMNIX_LIVE_PORTRAIT_ROADMAP.md"]),
    node("voice", "Voice", "platform",
         "TTS engines and swap controller, model packs/installs, voice design/clone, transcription, export, TTS PCM websocket, STT proxy (browser speech through the gateway; injects the account voiceprint and call names, and writes a heard call name back as the name; on the cloud profile the same segmented-v1 socket is served by cloud_live_stt.py, each segment the browser finalizes transcribed by OpenRouter with the workspace's key). "
         "The shared cast speech the RPG and Storyteller call (Storyteller roadmap ST-4.0/4.1): voice_casting.match_voices casts speakers by description words with a caller's seeded tie-break; "
         "speech_service plans tagged lines into sentences (240 characters) and speaks one sentence per POST as streamed PCM16, retrying the first piece once when the TTS is saturated, "
         "replacing a near-silent take before it is heard (phrase_speech_check, which live calls use through voice.contracts), "
         "caching whole sentences only through the caller's cache port (rpg_speech_audio, story_speech_audio) and never a runaway take or one that lacks its words. "
         "A character's own voice (docs/rpg/design/designed-voices.md): character_voices holds the prompt and checks for the two descriptions the caller's model writes "
         "(the design engine's, and the casting line; no one named, no likeness), and design.design_castable_voice renders one reference passage on the VoiceDesign engine, "
         "saves it to the library and lists it castable in casting.json (voice_casting.list_castable/unlist_castable, written whole under a lock). "
         "designed_voices holds what both apps share: the store base (DesignedVoiceStore: queued, describing, described, designing, ready or failed, claimed by job id), "
         "the describe and design steps their jobs run, a voice made again with the user's directions (pending until ready, the old one kept as previous), "
         "go_back to that previous voice once, and may_design (voice:clone; in a job, the workspace's own person). "
         "music_turns lends the voice engine's place to the music service under the swap controller's lease, whose fence is the turn's number, once the owner has loaded the music model by hand; "
         "/api/tts/song says that a song keeps a reply from being spoken, and stops it.",
         [A + "platform/voice/"], feature="voice",
         key_files=[A + "platform/voice/stt_proxy_routes.py", A + "platform/voice/tts_engines.py", A + "platform/voice/swap_controller.py", A + "platform/voice/tts_pcm_websocket.py",
                    A + "platform/voice/speech_service.py", A + "platform/voice/voice_casting.py"],
         invariants=["Sidecar credentials stay server-side; a browser-sent speaker_profile is dropped.",
                     "A call never waits for a song and never loses its voice to one; a spoken reply or a job (providers/speech_purpose.py) waits for the take."], tests=["src/tests/voice/"],
         docs=["docs/architecture/OMNIX_VOICE_STUDIO_PARITY_ROADMAP.md"]),
    node("characters", "Characters", "platform",
         "Character profiles, avatars (Live2D, visemes, avatar generation), voice consent, live-call profile and rendering. "
         "First-run assistant defaults (assistant_defaults.py): setup gives the System Assistant the shipped portrait and Maya voice where it has none.",
         [A + "platform/characters/"], feature="characters",
         key_files=[A + "platform/characters/service.py", A + "platform/characters/live_call.py", A + "platform/characters/avatar_service.py"],
         tests=["src/tests/characters/"]),
    node("assistant_memory", "Assistant memory", "platform",
         "Memory v2 (authoritative): structured extraction, consolidation, conversation readings, scene memory, recall into prompts, Memory tab management. On for every character and the System Assistant.",
         [A + "platform/assistant_memory/"], feature="assistant-memory",
         key_files=[A + "platform/assistant_memory/structured_extraction.py", A + "platform/assistant_memory/consolidation.py",
                    A + "platform/assistant_memory/conversation_reading.py", A + "platform/assistant_memory/chat_prompt.py"],
         invariants=["Rebuilds delete what the plan omits; verify after real turns."], tests=["src/tests/assistant_memory/"],
         docs=["docs/MEMORY_V2_ARCHITECTURE.md", "docs/MEMORY_V2_CONTRACTS.md"]),
    node("companion_activity", "Companion activity", "platform",
         "Presence, initiative, cognition, embodiment and delivery quality for companions; reducer-owned state.",
         [A + "platform/companion_activity/"], feature="companion-activity", key_files=[A + "platform/companion_activity/reducer.py"],
         tests=["src/tests/companion_activity/"]),
    node("assistant_tools", "Assistant tools", "platform",
         "Governed tool adapters: browser, Gmail, Calendar, Contacts, GitHub repo, Kasa/home, MCP, Hermes bridge. Gate, owner grants, proposals, ledger.",
         [A + "platform/assistant_tools/"], feature="assistant-tools",
         key_files=[A + "platform/assistant_tools/gate.py", A + "platform/assistant_tools/registry.py", A + "platform/assistant_tools/ledger.py", A + "platform/assistant_tools/owner_grants.py"],
         invariants=["Integrations enter through this policy layer; never raw credentials or host access to the model."],
         tests=["src/tests/assistant_tools/"]),
    node("agent_runtime", "Agent runtime", "platform",
         "Semantic routing (CHAT/WORKFLOW/AGENT), planning, TaskGraph, capability/resource grants, workspace isolation, Pi runtime with broker/guard extensions, evidence, acceptance, coding quality, independent review.",
         [A + "platform/agent_runtime/"], feature="agent-runtime",
         key_files=[A + "platform/agent_runtime/chat_bridge.py", A + "platform/agent_runtime/planning.py", A + "platform/agent_runtime/pi_runtime.py",
                    A + "platform/agent_runtime/evidence.py", A + "platform/agent_runtime/acceptance.py", A + "platform/agent_runtime/AGENTS.md"],
         invariants=["Profiles are ceilings, not grants.", "Approval policy never expands issued capabilities.", "Coordinator/reviewer/subagent authority is explicitly narrowed.",
                     "Durable PostgreSQL state decides recovery-sensitive lifecycle.", "Evidence binds to subject/task revision/workspace state.",
                     "LLM output is evidence or a proposal; Omnix code owns authority and completion.",
                     "A run ends only through run_settlement (fail_run / complete_run / cancel_run), which writes through update_state so lease fencing and the revision check still apply."],
         tests=["src/tests/agent_runtime/"], docs=["docs/architecture/AGENT_EXTENSION_GUIDE.md"]),
    node("research", "Research", "platform",
         "Quick search (inline in a chat turn) and deep research (a durable job: planner, extraction, validated synthesis; the adversarial gate is a test-time evaluation), outbound web policy, source store, retention.",
         [A + "platform/research/"], feature="research",
         key_files=[A + "platform/research/planner.py", A + "platform/research/synthesis.py", A + "platform/research/outbound_web.py"],
         tests=["src/tests/research/"]),
    node("music", "Music", "platform",
         "Music Studio: songs with vocals on the owner's own graphics card, and their edits. It never runs on the cloud "
         "(config/cloud.py CLOSED_FEATURES). A request (/api/music/requests: write, redo, continue, intro, "
         "cover, trim) makes one to eight takes at a time, one durable job each (music.generate, GPU_MUSIC), keyed by request and take number; "
         "a kept take becomes a version of its song, and versions form a tree. The engine is a port (engines.py) with a "
         "fake one for tests; the owner chooses it for the whole computer (PUT /api/music/engine), and OMNIX_MUSIC_ENGINE counts while there is no choice. Only the owner loads the model, by hand (POST /api/music/model/load and unload), and songs wait for that; Omnix joins an edit into its original itself (splice.py), so everything outside the "
         "chosen part stays bit-identical. Positions are samples at 48 kHz. Uploads are imported by music.import and "
         "need the person's confirmation of their rights, which is kept. music.lyrics has the chat model draft a style and "
         "lyrics, or lyrics alone (draft.py), which go into the form and never straight into a song. "
         "music.export writes a version to a file, and a project to a backup or back from one (exports.py, backup.py); "
         "the Library page (web/src/features/music/Library.tsx) shows songs, versions and the space they use. An "
         "opened song has the editor (SongEditor.tsx): its waveform, the selected part, its sections, and one form for each tool; an upload also has the form for what is in it (RecordingDetails.tsx). music.separate (GPU_AUDIO) has the audio "
         "service split a version into vocals, drums, bass and other (layer_jobs.py), which add up to the song exactly; the "
         "mixer (LayersTool.tsx) makes a new version of them (layers.py). music.sing (GPU_AUDIO) has a version sung in the "
         "voice of another one (singer_jobs.py): the voices come from the audio service, the singing from the music service, "
         "and the band stays; a take that follows a recording can be sung in its voice the same way once all takes are made, and stays as made when that fails; a voice from an uploaded recording, or from what followed one, needs its owner's agreement every time (voices.py). Other modules lay songs under speech through its "
         "contract (under_speech.py lowers a song while somebody speaks). The assistant makes songs with music.make_song "
         "(assistant_tool.py), only from the personal-assistant profile and only after approval. A song or cover can lean "
         "towards the sound of a library recording (which leads when the style is empty; the chat model then writes words to suit what was heard in it; heard.py keeps that description, the owner's to correct, "
         "and music.words has speech recognition write down what is sung, as an example for new lyrics), or wear a style learnt from the owner's recordings: music.style "
         "(GPU_MUSIC, styles.py) has the engine learn it from recordings confirmed one by one for that use; teaching.py "
         "knows the songs whose maker's licence forbids it. A kept song can have a cover, painted by an image job (covers.py) if the image model is loaded. The "
         "defaults are the music section of the settings profile.",
         [A + "platform/music/"], feature="music",
         key_files=[A + "platform/music/takes.py", A + "platform/music/service.py", A + "platform/music/repository.py", A + "platform/music/splice.py", A + "platform/music/layers.py", A + "platform/music/singer_jobs.py", A + "platform/music/voices.py", A + "platform/music/under_speech.py", A + "platform/music/assistant_tool.py", A + "platform/music/styles.py", A + "platform/music/teaching.py", A + "platform/music/covers.py", A + "platform/music/heard.py", A + "platform/music/words_jobs.py", A + "platform/music/engines.py", A + "platform/music/exports.py", A + "platform/music/backup.py"],
         invariants=["A take's row says what was submitted; its job never decides what to make", "Only a kept take becomes a version", "An upload is not used before its rights are confirmed"],
         tests=["src/tests/music/"], docs=["docs/architecture/OMNIX_MUSIC_STUDIO_ROADMAP.md"]),
    node("image", "Image", "platform",
         "Image jobs and providers, Flux pipeline loading, explicit download/load/unload (service availability separate from GPU residency), jobs that load the model they need and free it afterwards (load_if_needed, for a painted RPG scene), reference assets.",
         [A + "platform/image/"], feature="image",
         key_files=[A + "platform/image/service.py", A + "platform/image/jobs.py", A + "platform/image/lifecycle.py"], tests=["src/tests/image/"]),
    # ---- apps
    node("character_interactions", "Character interactions", "apps",
         "Group calls: up to four guests; the floor decides which character answers and lets characters join in.",
         [A + "apps/character_interactions/"], feature="character-interactions", key_files=[A + "apps/character_interactions/floor.py"],
         tests=["src/tests/character_interactions/"]),
    node("desktop_companion", "Desktop companion", "apps",
         "Screen observation, attention, commentary and shadow watch for the desktop companion; movie mode hears the shared film and reads its subtitles (movie.py) and folds its story.",
         [A + "apps/desktop_companion/"], feature="desktop-companion", tests=["src/tests/desktop_companion/"]),
    node("rpg", "RPG engine", "apps",
         "Deterministic RPG. Every state change is a turn through session/turn/run.py: rules are pure and return StateChange; only the reducer mutates; only the turn commit saves. Narrator phrases the committed outcome. "
         "Opened up, context by context, in its own map: python scripts/system_map.py --map rpg (docs/architecture/rpg-system-map.html).",
         [A + "apps/rpg/"], feature="rpg",
         key_files=[A + "apps/rpg/session/turn/run.py", A + "apps/rpg/session/turn/planning.py", A + "apps/rpg/foundation/state/changes.py",
                    A + "apps/rpg/foundation/state/reducer.py", A + "apps/rpg/foundation/state/sections.py", A + "apps/rpg/foundation/persistence/document_parts.py",
                    A + "apps/rpg/session/campaign_state.py", "scripts/architecture_lint.py"],
         invariants=["Only the reducer changes the document (AL019); only the turn commit saves (AL018).", "One owning rule per mechanic (a row in rules/mechanics.py and a resolver in resolution.RESOLVERS); one declared writer per section (CHANGE_WRITES).",
                     "No string-key reads of simulation_state/runtime_state (AL020).", "No world names/content in rules/world/session/narration (AL021).",
                     "No unseeded randomness, uuid4 or wall clock on the turn path (AL013).", "Keep JSONB key order when caching/assembling documents.",
                     "Stored-shape change = new CURRENT_SCHEMA_VERSION + upgrade in session/upgrades/.", "World text is untrusted; speaker secrets never reach the model."],
         tests=["src/tests/rpg/", "src/tests/unit/rpg/", "src/tests/rpg/playthrough/", "src/tests/characterization/"],
         docs=["docs/rpg/current-state.md", "docs/rpg/design/", "docs/RPG_PRODUCTION_ROADMAP_2026-10-23.md"]),
    node("hermes_rpg", "Hermes (RPG edge)", "apps",
         "RPG edge to the Hermes sidecar: suggestions, sequence review, narrative research. Assistance only, never a game-state store.",
         [A + "apps/rpg/edge/hermes/"], feature="hermes", tests=["src/tests/hermes/"], docs=["docs/HERMES_SIDECAR_SETUP.md"]),
    node("trading", "Trading", "apps",
         "Market data (IBKR monitor), scanners/gapper discovery, catalysts, alerts and delivery, backtests, bounce model, prospective-gap handoff/climatology import, paper execution.",
         [A + "apps/trading/"], feature="trading",
         key_files=[A + "apps/trading/api.py", A + "apps/trading/market_data_api.py", A + "apps/trading/execution.py", A + "apps/trading/prospective_gap_inputs.py"],
         invariants=["AI/shadow analysis is research; only deterministic strategy/runtime owns execution authority.", "Never widen order authority as a side effect of research or agent changes.",
                     "Trading jobs run on their own loop thread, never the gateway's.",
                     "A monitor turns on and off through monitor_task.monitor_switch (its name, and <name>_IN_TESTS under pytest)."],
         tests=["src/tests/trading/"], docs=["docs/architecture/OMNIX_TRADING_OPERATIONS.md", "docs/architecture/ADR-0004-omnix-trading-terminal.md"]),
    node("audiobook", "Audiobook", "apps",
         "Document structure and classification, speech plan, performance direction, render planner/cache, render, assembly and export. "
         "Its ingest, render and preview loops are a BackgroundWorker that runs only in the job-worker process; one leased job per chapter, checkpointed per span. "
         "A story handed over from Storyteller (POST /api/audiobook/projects/import-story, story_import.py) becomes a project whose source is the story's Markdown and whose "
         "spoken lines are stored by its source asset (omnix_audiobook_story_sources); Find speakers gives a line to a cast speaker the story named without a model, and sends the rest to the classifier when one is configured, to review otherwise. "
         "Songs from the music library lie under chapters when a book is exported (chapter_music.py); the mastered "
         "chapters stay as they were.",
         [A + "apps/audiobook/"], feature="audiobook",
         key_files=[A + "apps/audiobook/render_planner.py", A + "apps/audiobook/render_service.py", A + "apps/audiobook/assembly_service.py"],
         tests=["src/tests/audiobook/"], docs=["docs/architecture/OMNIX_AUDIOBOOK_V1_OPERATIONS.md"]),
    node("story", "Storyteller", "apps",
         "Story projects (/api/story/projects: a project's pages, versions, cast, notes and moves in omnix_story_* "
         "tables, workspace-scoped with RLS; trash kept 30 days by a retention declaration) and story jobs "
         "(story.generate on a project: one page per LLM call through the structured gateway (story/page_contract.py: "
         "narration and dialogue blocks, proposed characters, suggested moves; a cut-off reply is asked for again), with "
         "a per-action prompt from story/prompts.py carrying the story so far and the bible (cast and notes) as quoted "
         "data; each spoken line's speaker is checked against the cast and flagged when unknown, and proposed "
         "characters join the cast at once (0213 let those still waiting as suggestions join); it appends a page, or for rewrite/expand/dialogue/summarize a version, "
         "keyed by job id so a retry adds nothing; a Generate of several chapters appends one page per chapter, each "
         "opening the next from the story so far and keyed by job id and chapter number, so a retry writes only the "
         "rest). An interactive page is written from the run's latest rolling "
         "summary, the pages since it (at least the last two) and the bible (prompts.interactive_context), so the "
         "prompt stays bounded; a move is free or made as a cast character the player plays (a line, an action, a "
         "note to the narrator, or narrate on: omnix_story_moves.kind and character_id), with a reply length that "
         "caps the page's tokens and a short reply's blocks (page_contract.within_length), and the narrator never "
         "speaks for the played character (page_contract.page_contract, "
         "check_page without=) except where it retells their action before the reply (prompts.retells_move, "
         "StoryPageReply.retelling), and there only in the player's own words (check_page own_words=); an action or "
         "a free move is an attempt whose outcome the story decides by who acts, the world and the scene (prompts "
         "_OUTCOME_INSTRUCTION); a short reply skips the rolling summary until one is due (prompts.summary_due); "
         "the story keeps its own record of the cast and world beside the writer's text (story/world_state.py): with "
         "the summary, a page records what it changed (omnix_story_pages.changes: a character's now line, a fact "
         "discovered), the state is those changes replayed along the visible run and goes with every page, the "
         "writer corrects, pins or removes an entry on the run's newest page (POST .../state), a character's change "
         "may carry the name the story revealed, which the cast entry takes with its old name as an alias unless "
         "the writer named it (omnix_story_characters.name_locked), and a character the writer removed is not "
         "brought back "
         "(omnix_story_projects.dismissed_characters); "
         "the visible run is one chain of parent_page_id, so undo and Continue from here hide pages and never delete "
         "them, and Keep this run saves a kept_run version; continuing from a selected line (POST "
         ".../pages/{id}/cut, service.cut_after_line) hides what follows it, putting a copy of the page through the "
         "line with its move and the writer's corrections in its place, keeps a writing story as a version first, and "
         "moves the plan's beats off the pages set aside. A project can carry a plan (story/outline.py: chapters "
         "of beats kept in the project's outline; an outline job plans it, the writer edits it, and a beat is drafted "
         "into its chapter as a page tied to the beat) and presets (preset notes with a tone and writing style; the one "
         "in use gives the story its tone and style, and its instructions go with every page). A page is read aloud in cast voices through platform voice "
         "(story/voices.py: the writer's choice, the character's designed voice or an automatic cast in omnix_story_voice_cast, sentences cached in "
         "omnix_story_speech_audio; story/designed_voices.py asks for a character's own voice by button or automatically after a page, "
         "kept in omnix_story_designed_voices and made by the story.voices.describe and story.voices.design jobs). The writer edits a page's blocks in place, keeping each spoken line's speaker; "
         "a rewrite, expansion or dialogue polish of a selected block range on one page is kept as a version with a "
         "pending selection (the range, its original and proposed blocks), which the writer accepts into that range "
         "only while the range is unchanged (the manuscript before it kept as a version) or rejects. A story exports "
         "as an EPUB, Word or PDF book (story/export.py). Also the podcast script job (podcast.generate: plan with "
         "beats -> parts that carry the points already made -> a checking pass that rewrites flagged repeats -> pacing "
         "and a quality report). Podcast research (/api/podcast/research, research:run) is one quick web search on "
         "the episode's topic, returned as source notes the producer edits before the script is written. "
         "Songs from the music library open, end and lie under a finished episode (podcast_music.py, a job), and play in "
         "the browser under a story read aloud (web/src/features/storyteller/useStoryMusic.ts, saved in read_settings.music).",
         [A + "apps/story/"], feature="story",
         key_files=[A + "apps/story/service.py", A + "apps/story/repository.py", A + "apps/story/jobs.py", A + "apps/story/prompts.py", A + "apps/story/outline.py", A + "apps/story/page_contract.py", A + "apps/story/export.py", A + "apps/story/podcast_script.py", A + "apps/story/podcast_research.py"],
         tests=["src/tests/story/", "src/tests/unit/test_podcast_script.py", "src/tests/unit/test_podcast_research.py"]),
    node("dubbing", "Dubbing", "apps", "Translate, fit and mix dubbing steps as jobs.",
         [A + "apps/dubbing/"], feature="dubbing", tests=["src/tests/dubbing/"]),
    # ---- kernel
    node("providers", "Providers & models", "kernel",
         "One provider/model facade for every feature: LM Studio, llama.cpp, Claude CLI, OpenRouter, Cerebras, ChatGPT Codex, OpenAI-compatible; TTS/STT providers, Smart Turn, Nemotron EOU streaming. On the cloud profile speech is OpenRouter's (openrouter_speech.py: streamed PCM TTS with clip voices, transcription with word times), with each workspace's key, models and choices read per call.",
         [A + "providers/"], key_files=[A + "providers/facade.py", A + "providers/openrouter_speech.py", A + "providers/openrouter_api.py", A + "providers/registry.py", A + "providers/lmstudio_provider.py", A + "providers/claude_cli_provider.py", A + "providers/tts_service.py"],
         invariants=["Features never own provider discovery; use the shared facade.",
                     "Provider ids and llm:<provider>:<model> references are parsed only by catalog.provider_id_of and model_route (ModelRoute, model_name_of); callers do not split them."],
         tests=["src/tests/providers/"]),
    node("prompts", "Prompts", "kernel", "Prompt registry, renderer and repository; golden file guards prompt text.",
         [A + "prompts/"], key_files=[A + "prompts/registry.py", "src/tests/unit/prompts/prompt_golden.json"]),
    node("capabilities", "Capabilities", "kernel",
         "Capability registry, approvals, executor, MCP policy, tool-call contract. Agent runs reach it through agent_runtime/capability_requests.py; profiles.py and resource_grants.py narrow what a run may use.",
         [A + "capabilities/"], key_files=[A + "capabilities/registry.py", A + "capabilities/approvals.py", A + "capabilities/executor.py", A + "capabilities/tool_call.py", A + "platform/agent_runtime/capability_requests.py"],
         invariants=["A model cannot obtain a capability by deciding it needs one."]),
    node("jobs", "Jobs & runs", "kernel",
         "Shared job/run model: type, priority, resource class (CPU, GPU-LLM/TTS/STT/image), stages, progress, logs, outputs, cancel/retry.",
         [A + "jobs/"], key_files=[A + "jobs/executor.py", A + "jobs/handlers.py", A + "persistence/job_repository.py", A + "composition/gateway/kernel_routes/core_jobs_routes.py"],
         invariants=["Long-running work enters the job system, never a request handler or feature-local queue.",
                     "A job that finds a song being made on the graphics card goes back to its queue without spending an attempt (gpu_turns.py).",
                     "The worker's claim starts a job and tells the observers; a feature's run (JobHandlerSpec.run) returns a JobResult or raises a JobFailure, and the registry completes or fails the job."]),
    node("events", "Events & outbox", "kernel",
         "Writers append to omnix_outbox_events in the same transaction; the relay delivers per-aggregate in order. Run streams and the /events SSE stream.",
         [A + "events/"], key_files=[A + "events/outbox_relay.py", A + "events/run_streams.py", A + "composition/gateway/kernel_routes/live_event_stream.py", A + "persistence/outbox_repository.py"],
         invariants=["Use the shared event transport; websockets only for truly interactive flows."]),
    node("assets", "Assets", "kernel",
         "Shared asset/artifact model (identity, type, owning module, MIME, storage, metadata). Guarded bounded UTF-8 reads for text assets.",
         [A + "persistence/asset_service.py", A + "persistence/asset_repository.py", A + "persistence/blob_store.py"],
         key_files=[A + "composition/gateway/kernel_routes/core_assets_routes.py", A + "persistence/s3_blob_store.py"]),
    node("persistence", "Persistence", "kernel",
         "Unit of work, transaction policy, repositories, document store, retention, tenant scope, forward migrations. Deleting an account (account_deletion.py, cloud CH-10) removes every row of each workspace it alone belongs to, in foreign-key order, and returns the blob keys for after the commit.",
         [A + "persistence/"], key_files=[A + "persistence/unit_of_work.py", A + "persistence/transaction_policy.py", A + "persistence/migrations/", A + "persistence/repository_registry.py"],
         invariants=["Schema change = forward migration under persistence/migrations (or the module's migrations/) + persistence tests.", "Preserve idempotency and recovery semantics."],
         tests=["src/tests/persistence/"], docs=["docs/architecture/MIGRATION_POLICY.md", "docs/architecture/ADR-0010-postgresql-production-authority.md"]),
    node("settings", "Settings & config", "kernel",
         "Settings registry (scope, persistence owner, writability, restart needs) and env variable registry.",
         [A + "settings/", A + "config/"], key_files=[A + "settings/registry.py", A + "config/variables.json", A + "settings/profile_experience.py"],
         invariants=["Register settings with an explicit persistence owner; env/status settings are read-only."], docs=["docs/CONFIGURATION.md"]),
    node("model_catalog", "Model catalog", "kernel", "Local model catalog, packs, downloads, hardware checks, locks.",
         [A + "models/"], key_files=[A + "models/catalog.json", A + "models/packs.py", A + "models/downloads.py"]),
    node("observability", "Observability", "kernel", "Logging, metrics (Prometheus), tracing, content-free diagnostics, reports.",
         [A + "observability/"]),
    # ---- data
    node("postgres", "PostgreSQL 17", "data",
         "Sole structured-data authority: records, jobs/runs, sessions, campaigns, agent records, outbox. Live on 5432; tests use a scratch DB on the 16432 container.",
         ["docker-compose.postgres.yml"], port="5432 (live) / 16432 (tests)",
         invariants=["Tests set OMNIX_TEST_DATABASE_URL literally to a scratch database, never the live one."]),
    node("blobs", "Blob & file storage", "data", "Generated media, large artifacts, model weights, logs/exports (local files or S3).",
         ["resources/"], key_files=[A + "persistence/blob_store.py", A + "persistence/s3_blob_store.py"]),
    node("world_bundles", "World bundles", "data", "RPG worlds as data bundles (the starter town included); community catalog in a separate repo.",
         ["resources/examples/rpg/world-bundles/"]),
    # ---- gpu
    node("tts_svc", "TTS service", "gpu", "Fish S2 Pro / Qwen3 TTS server with engine warm-up and trial takes.",
         ["src/services/tts/"], port="5101", key_files=["src/services/tts/tts_server.py", "src/services/tts/fish_api_server.py"]),
    node("stt_svc", "STT service", "gpu", "Parakeet and Nemotron EOU streaming STT, energy endpointing, speaker scoring against the account voiceprint.",
         ["src/services/stt/"], port="5201", key_files=["src/services/stt/nemotron_eou_stt_server.py", "src/services/stt/parakeet_stt_server.py", "src/services/stt/speaker_scoring.py"]),
    node("image_svc", "Image service", "gpu", "Optional image generation service; starts without weights, loads/unloads on demand.",
         ["src/services/image/"], port="5301", key_files=["src/services/image/image_service_app.py"]),
    node("audio_svc", "Audio service", "gpu", "Audio processing server (uploads, effects).",
         ["src/services/audio/"], port="5401", key_files=["src/services/audio/audio_server.py"]),
    node("portrait_svc", "Portrait service", "gpu", "Talking-head video: FLOAT and FlashHead Lite engines, LivePortrait idle loops, VRAM cap, stream leases.",
         ["src/services/portrait/"], port="5501",
         key_files=["src/services/portrait/portrait_server.py", "src/services/portrait/float_runtime.py", "src/services/portrait/flashhead_runtime.py", "src/services/portrait/liveportrait_idle.py"],
         invariants=["Cap VRAM and stream large arrays; heavy loads have frozen the PC."], docs=["docs/architecture/OMNIX_LIVE_PORTRAIT_ROADMAP.md"]),
    node("music_svc", "Music service", "gpu",
         "Makes the Music Studio's songs. No model in the service: the engine (ACE-Step 1.5 in two sizes, ACE Music v1 Flash, or a fake one "
         "for tests) is named by whoever asks for the turn; it is a child process, started for a turn on the graphics card after somebody loaded the model by hand (remembered only in memory) and ended to give the memory back. The turn holds the GPU "
         "lock file alone (gpu/lock.py); others ask it to leave. "
         "Flash runs in its own Python environment (omnix-music-flash); it redoes and continues only its own songs, from "
         "the notes kept inside their files (platform/music/carried.py), and frame_noise.py takes its buzz out. "
         "The same child process can learn a style (ace_step_training.py); it saves as it goes, so a stopped lesson goes on. "
         "Changing a song's singer (singers.py, SoulX-Singer) needs no turn: a process of its own, only when somebody asked, "
         "which holds the lock together with the voice engines and ends with its song; the owner can load it to stay for several songs, "
         "until it is unloaded or the music model is loaded, and then it holds no lock between them.",
         ["src/services/music/", A + "gpu/lock.py", A + "gpu/memory.py"], port="5601",
         key_files=["src/services/music/music_server.py", "src/services/music/host.py", "src/services/music/engine_process.py", "src/services/music/ace_step_engine.py", "src/services/music/ace_music_engine.py", "src/services/music/engine_files.py", "src/services/music/needs.py", "src/services/music/singers.py", A + "gpu/lock.py"],
         invariants=["An engine whose needs weren't measured on this computer is never loaded.", "No model that makes songs is loaded without the lock held alone; the singer holds it together with others, never beside such a model.", "The lock goes back only after the engine's process has ended."],
         tests=["src/tests/music/"], docs=["docs/architecture/OMNIX_MUSIC_STUDIO_ROADMAP.md"]),
    node("omnivoice_svc", "OmniVoice service", "gpu", "OmniVoice TTS server.", ["src/services/omnivoice/"],
         key_files=["src/services/omnivoice/omnivoice_server.py", A + "providers/omnivoice_provider.py"]),
    # ---- external
    node("llm_local", "Local LLM", "external", "LM Studio (OpenAI-compatible) or llama.cpp server.", [A + "providers/lmstudio_provider.py", A + "providers/llamacpp_provider.py"], port="1234"),
    node("llm_cloud", "Cloud / CLI LLMs", "external", "Claude CLI, OpenRouter, Cerebras, ChatGPT Codex, OpenAI-compatible endpoints.",
         [A + "providers/claude_cli_provider.py", A + "providers/openrouter_provider.py", A + "providers/cerebras_provider.py", A + "providers/chatgpt_codex_provider.py"]),
    node("hermes_sidecar", "Hermes sidecar", "external", "Hermes agent sidecar (when enabled).", [A + "providers/hermes_client.py"], port="8642",
         docs=["docs/HERMES_SIDECAR_SETUP.md"]),
    node("integrations", "Account integrations", "external", "Google (Gmail, Calendar, Contacts), GitHub, Kasa home devices, browser automation, MCP servers.",
         [A + "platform/assistant_tools/"]),
    node("public_web", "Public web", "external", "Web search and page fetches under the outbound web policy.", [A + "platform/research/outbound_web.py"]),
    node("market_data", "Market data", "external", "IBKR market data, Finviz gapper discovery, news/economic calendar sources.",
         [A + "apps/trading/ibkr_market_data_monitor.py", A + "apps/trading/finviz_gapper_discovery.py"]),
    node("github_research", "GitHub main (research)", "external",
         "Scheduled research runs publish the premarket handoff (resources/trading/prospective_gap_inbox/YYYY-MM-DD.json, by 09:20 ET) and climatology state on main. Omnix imports from GitHub, never from a checkout.",
         [A + "apps/trading/prospective_gap_inputs.py"],
         invariants=["A handoff is immutable once imported; never publish an older climatology state."]),
]

# (from, to, kind, label)
EDGE_ROWS = [
    ("desktop", "web_shell", "hosts", "hosts the web app"),
    ("desktop", "gateway", "spawns", "boots & supervises services"),
    ("web_shell", "web_chat", "loads", "lazy route"),
    ("web_shell", "web_rpg", "loads", "lazy route"),
    ("web_shell", "web_trading", "loads", "lazy route"),
    ("web_shell", "web_media", "loads", "lazy route"),
    ("web_shell", "web_platform", "loads", "lazy route"),
    ("web_chat", "web_api", "calls", "api/client.ts + assistant API clients"),
    ("web_rpg", "web_api", "calls", "feature gateway.ts"),
    ("web_trading", "web_api", "calls", "feature gateway.ts"),
    ("web_media", "web_api", "calls", "feature gateway.ts"),
    ("web_media", "web_chat", "calls", "Podcast live avatars: speakAsCharacters, CharacterStage"),
    ("web_platform", "web_api", "calls", "kernel client"),
    ("web_events", "web_chat", "calls", "invalidates queries"),
    ("web_events", "web_platform", "calls", "jobs view"),
    ("web_api", "gateway", "http", "/api (typed)"),
    ("web_chat", "gateway", "websocket", "mic PCM (STT socket), reply phrases (TTS socket)"),
    ("gateway", "web_chat", "websocket", "STT results, reply PCM, portrait frames"),
    ("gateway", "web_chat", "sse", "chat turn reply stream"),
    ("gateway", "web_rpg", "sse", "turn stream"),
    ("events", "web_events", "sse", "/events stream"),
    ("web_events", "web_media", "calls", "Image Generation invalidates its job queries; Storyteller follows its story job"),
    ("launcher", "postgres", "sql", "release migrations before any service starts"),
    ("launcher", "gateway", "spawns", "start/supervise"),
    ("gateway", "worker", "spawns", "run_omnix_gateway.py starts the local job worker"),
    ("launcher", "tts_svc", "spawns", "start/supervise"),
    ("launcher", "stt_svc", "spawns", "start/supervise"),
    ("launcher", "image_svc", "spawns", "start/supervise"),
    ("launcher", "audio_svc", "spawns", "start/supervise"),
    ("launcher", "portrait_svc", "spawns", "start/supervise"),
    ("gateway", "runtime", "calls", "RuntimeConfig + feature catalog"),
    ("worker", "runtime", "calls", "composes handler registry"),
    ("gateway", "security", "calls", "auth + request guard"),
    ("gateway", "observability", "calls", "logs, metrics, lag monitor"),
    ("gateway", "jobs", "calls", "kernel jobs routes"),
    ("gateway", "assets", "calls", "kernel assets routes"),
    ("gateway", "events", "calls", "kernel event stream"),
    ("gateway", "settings", "calls", "settings + diagnostics"),
    ("runtime", "persistence", "calls", "selects repositories"),
    ("worker", "jobs", "calls", "claim SKIP LOCKED + lease"),
    ("worker", "audiobook", "calls", "runs its ingest/render/preview loops"),
    ("gateway", "trading", "calls", "scheduler runs the handoff/climatology import (thread executor)"),
    ("worker", "image", "calls", "runs job handlers"),
    ("worker", "music", "calls", "runs job handlers"),
    ("worker", "story", "calls", "runs story and podcast jobs (llm pool)"),
    ("gateway", "chat", "calls", "in-process generation dispatcher; scheduled recovery of abandoned jobs"),
]

EDGE_ROWS += [
    ("chat", "providers", "calls", "LLM generation"),
    ("chat", "prompts", "calls", "a few templates (greeting, proactive, camera, screen); turns use chat's prompt_assembly"),
    ("chat", "jobs", "calls", "durable generation job"),
    ("chat", "persistence", "sql", "sessions, messages"),
    ("chat", "events", "calls", "chat.turn.completed to the outbox"),
    ("events", "assistant_memory", "calls", "outbox relay delivers chat.turn.completed"),
    ("assistant_memory", "jobs", "calls", "assistant_memory.suggest job"),
    ("character_interactions", "chat", "calls", "scene director picks the reacting member"),
    ("chat", "live_voice", "calls", "LiveVoiceChatPort: live prompt, model route, reply"),
    ("live_voice", "providers", "calls", "LLM stream (routing.py)"),
    ("live_voice", "prompts", "calls", "live prompt pipeline"),
    ("live_voice", "tts_svc", "http", "phrase TTS (PCM)"),
    ("live_voice", "portrait_svc", "websocket", "PCM in, frames out"),
    ("voice", "tts_svc", "http", "synthesis, engine swap"),
    ("voice", "stt_svc", "websocket", "STT relay + voiceprint"),
    ("voice", "audio_svc", "http", "audio processing"),
    ("voice", "omnivoice_svc", "http", "OmniVoice TTS"),
    ("voice", "jobs", "calls", "clone/design jobs"),
    ("music", "jobs", "calls", "take, import and check jobs"),
    ("music", "assets", "calls", "store songs and takes"),
    ("music", "voice", "calls", "loudness normalising; splitting a song into layers on the audio service, also to change its singer"),
    ("music", "image", "calls", "a song's cover, an image job; it needs the image model loaded"),
    ("music", "music_svc", "calls", "starts runs and fetches their sound"),
    ("voice", "music_svc", "http", "the swap controller gives and ends music's turn on the graphics card"),
    ("live_voice", "music_svc", "http", "a call that starts sends music away"),
    ("image", "image_svc", "http", "generate, load/unload"),
    ("image", "jobs", "calls", "image jobs"),
    ("image", "assets", "calls", "store image"),
    ("assistant_memory", "providers", "calls", "extraction model"),
    ("assistant_memory", "persistence", "sql", "memory v2 store"),
    ("assistant_tools", "capabilities", "calls", "policy + approvals"),
    ("assistant_tools", "integrations", "http", "governed adapters"),
    ("assistant_tools", "hermes_sidecar", "http", "Hermes bridge"),
    ("assistant_tools", "persistence", "sql", "ledger, grants"),
    ("agent_runtime", "capabilities", "calls", "grants (ceilings)"),
    ("agent_runtime", "providers", "calls", "model gateway"),
    ("agent_runtime", "persistence", "sql", "runs, evidence"),
    ("agent_runtime", "jobs", "calls", "workspace prepare + run start jobs"),
    ("agent_runtime", "gateway", "http", "Pi calls the model gateway and broker"),
    ("worker", "agent_runtime", "calls", "prepares workspaces, launches Pi, supervises"),
    ("chat", "capabilities", "calls", "execute_capability with a grant"),
    ("chat", "agent_runtime", "calls", "TYPED_TURN_ROUTER port (turn_routing.py)"),
    ("chat", "research", "calls", "begin deep research"),
    ("research", "chat", "calls", "appends the answer"),
    ("research", "providers", "calls", "planner/synthesis"),
    ("research", "jobs", "calls", "deep research job"),
    ("worker", "research", "calls", "runs the deep research job"),
    ("research", "public_web", "http", "search + fetch"),
    ("desktop_companion", "providers", "calls", "desktop vision; movie story fold on the chat's model"),
    ("desktop_companion", "voice", "calls", "batch STT of a film's sound (movie mode)"),
    ("rpg", "providers", "calls", "intent + narration"),
    ("rpg", "persistence", "sql", "turn commit"),
    ("rpg", "world_bundles", "reads", "load world"),
    ("hermes_rpg", "hermes_sidecar", "http", "suggestions"),
    ("trading", "market_data", "http", "quotes, scans"),
    ("trading", "github_research", "http", "import handoff/climatology"),
    ("trading", "persistence", "sql", "research + alerts"),
    ("audiobook", "jobs", "calls", "render jobs"),
    ("audiobook", "providers", "calls", "TTS provider (offline class)"),
    ("audiobook", "assets", "calls", "rendered audio"),
    ("audiobook", "persistence", "sql", "projects, sources, story lines, analysis"),
    ("story", "jobs", "calls", "story jobs"),
    ("story", "persistence", "sql", "story projects, pages, versions"),
    ("story", "providers", "calls", "one story page per call (structured gateway)"),
    ("story", "voice", "calls", "cast matcher and shared speech service (story pages read aloud); designed voices (story/designed_voices.py)"),
    ("rpg", "voice", "calls", "cast matcher and shared speech service (rpg_voice_routes); designed world voices (session/world_voices.py)"),
    ("dubbing", "jobs", "calls", "dubbing jobs"),
    ("jobs", "persistence", "sql", "job rows"),
    ("jobs", "events", "calls", "job events (omnix_job_events + pg_notify)"),
    ("events", "persistence", "sql", "outbox rows"),
    ("assets", "persistence", "sql", "asset metadata"),
    ("assets", "blobs", "writes", "media bytes"),
    ("settings", "persistence", "sql", "server-owned settings"),
    ("security", "persistence", "sql", "identity, audit"),
    ("model_catalog", "blobs", "writes", "model downloads"),
    ("providers", "llm_local", "http", "OpenAI-compatible"),
    ("providers", "llm_cloud", "http", "API / CLI"),
    ("providers", "model_catalog", "calls", "model metadata"),
    ("persistence", "postgres", "sql", "psycopg pool"),
]

EDGE_KINDS = {
    "http": "HTTP request (service or provider call)",
    "websocket": "Bidirectional realtime socket",
    "sse": "Server-sent events (one-way push)",
    "sql": "PostgreSQL access through persistence",
    "calls": "In-process call",
    "depends_on": "Declared required feature dependency (feature.py depends_on)",
    "uses": "Declared optional feature dependency (feature.py uses)",
    "mounts": "Gateway mounts the feature's routers/lifecycle",
    "spawns": "Process start/supervision",
    "loads": "Web route lazy-loads the workspace",
    "hosts": "Desktop shell hosts the web app",
    "reads": "Reads data files",
    "writes": "Writes files/blobs",
}


def S(node, action, frm=None, files=(), via=None):
    s = {"node": node, "action": action}
    if frm:
        s["from"] = frm
    if via:
        s["via"] = via
    if files:
        s["files"] = list(files)
    return s


FLOWS = [
    {"id": "chat_turn", "name": "Text chat turn", "trigger": "User sends a message in Chat",
     "summary": "The POST returns a chat.generate job; an in-gateway dispatcher thread builds the prompt inside chat, calls the model (not streamed) and commits the reply with the job's completion. /events only tells the browser to refetch. chat.turn.completed goes to the outbox, and the relay hands it to memory, which enqueues a suggest job for the job worker. Live-call turns use POST /messages/stream instead (see live_call_turn).",
     "steps": [
         S("web_chat", "User submits a message from the composer", files=["web/src/features/assistant/chat/useSendChatMessage.ts"]),
         S("web_api", "POST /api/chat/sessions/{id}/messages (client.ts sendChatMessage); the context route /api/assistant/context/chat/sessions/{id}/messages only when agent, research, desktop or local-folder context is on",
           files=["web/src/api/client.ts", "web/src/features/assistant/api/assistantClient.ts"]),
         S("gateway", "Auth + request guard; core_chat_routes send_chat_message", files=[A + "composition/gateway/kernel_routes/core_chat_routes.py"]),
         S("chat", "admit_chat_turn, then start_chat_generation_job hands the turn to the in-gateway _ChatGenerationDispatcher threads (not the job worker)",
           files=[A + "platform/chat/admission.py", A + "platform/chat/generation_jobs.py"]),
         S("persistence", "Stores the user message, the chat.generate job and its job.created event"),
         S("postgres", "Rows committed"),
         S("chat", "route_typed_turn picks the lane; build_prompt_context recalls memory and history and adds the compaction summary; chat's own prompt_assembly renders it", frm="chat",
           files=[A + "platform/chat/contracts.py", A + "platform/chat/prompt_store.py", A + "platform/chat/prompt_assembly.py", A + "platform/chat/prompt_rendering.py"]),
         S("providers", "provider_lease, then one non-streamed call to the chosen provider/model", frm="chat"),
         S("llm_local", "Model writes the reply (or a cloud/CLI LLM)"),
         S("persistence", "_commit_chat_reply commits the reply and the job's completion together", frm="chat", files=[A + "platform/chat/generation_jobs.py"]),
         S("events", "Job lifecycle rows go to omnix_job_events with pg_notify('omnix_events')", frm="jobs", files=[A + "persistence/execution_repositories.py"]),
         S("web_events", "/events carries the job status only", files=[A + "events/event_reader.py", "web/src/events/useJobEvents.ts"]),
         S("web_chat", "The event is a refetch trigger (useChatJob.ts); with /events closed the job query polls every 1 s",
           files=["web/src/features/assistant/chat/useChatJob.ts"]),
         S("web_api", "GET /api/jobs/{id}, then GET /api/chat/sessions/{id} on a terminal status; the reply renders", frm="web_chat"),
         S("events", "chat.turn.completed goes to omnix_outbox_events", frm="chat", files=[A + "platform/chat/persistence/chat_runtime.py"]),
         S("assistant_memory", "The platform.outbox-relay task (1 s, in the gateway's background role) delivers it; turn_reactions enqueues assistant_memory.suggest",
           files=[A + "events/outbox_relay.py", A + "platform/assistant_memory/feature.py", A + "platform/assistant_memory/turn_reactions.py"]),
         S("jobs", "The suggest job runs in the job-worker process"),
     ]},
    {"id": "live_call_turn", "name": "Live voice call turn", "trigger": "User speaks during a Live Chat call",
     "summary": "The browser drives the call over three sockets and one stream: mic PCM to the STT relay; the final transcript posted as a chat turn whose reply streams back as SSE; reply phrases sent to the TTS socket, PCM back; portrait frames over the avatar socket.",
     "steps": [
         S("web_chat", "Mic PCM streams to /api/stt/ws/transcribe",
           files=["web/src/features/assistant/workspace/audio-capture-browser.ts", "web/src/features/assistant/workspace/live-voice-websocket.ts"]),
         S("gateway", "Accepts the STT socket (a voice route)"),
         S("voice", "stt_proxy_routes relays audio; injects the account voiceprint and call names (browser speaker_profile dropped)", frm="gateway", files=[A + "platform/voice/stt_proxy_routes.py"]),
         S("stt_svc", "Streaming STT (Nemotron EOU / Parakeet), endpointing, speaker scoring"),
         S("voice", "Partials, endpoint and final segments relayed back; a word said as a name and heard like one of the call's names is written as it (conversation/heard_names.py)",
           frm="stt_svc", files=[A + "conversation/heard_names.py"]),
         S("web_chat", "The browser decides the turn; speech over the reply first goes to POST /api/live-call/sessions/{id}/overlap-judgement (live_overlap_judge.py, the call's model)", frm="gateway",
           files=["web/src/features/assistant/workspace/live-voice-turn-coordinator.ts", A + "platform/chat/live_overlap_judge.py"]),
         S("web_api", "Posts the final transcript as a turn: POST /api/chat/sessions/{id}/messages/stream", frm="web_chat",
           files=["web/src/features/assistant/workspace/live-chat-submission-gateway.ts"]),
         S("gateway", "core_chat_routes serves the turn as an SSE stream", files=[A + "composition/gateway/kernel_routes/core_chat_routes.py"]),
         S("chat", "Stores the turn; asks live voice for the prompt, the model route and the reply through LiveVoiceChatPort", via="mounts", files=[A + "platform/live_voice/chat_integration.py"]),
         S("live_voice", "Prompt pipeline: profile -> spoken style -> companion context -> cache -> dependency timings", frm="chat", files=[A + "platform/live_voice/pipeline.py"]),
         S("assistant_memory", "Companion context + memory for the prompt", frm="live_voice"),
         S("providers", "llm/routing.py picks the provider; tokens stream", frm="live_voice", files=[A + "platform/live_voice/llm/routing.py"]),
         S("llm_local", "Model streams the reply"),
         S("web_chat", "Reply text streams back as SSE; the browser cuts it into phrases and sends each over /api/tts/live-call/websocket", frm="gateway", via="sse",
           files=["web/src/features/assistant/workspace/live-speech-delivery-plan.ts", "web/src/features/assistant/workspace/live-voice-pcm-session.ts"]),
         S("gateway", "TTS socket (a live_voice route) streams each phrase", files=[A + "platform/live_voice/transport/websocket.py"]),
         S("live_voice", "Synthesizes through the TTS provider; phrase_speech_check retries near-silent takes", frm="gateway", files=[A + "platform/voice/phrase_speech_check.py"]),
         S("tts_svc", "TTS renders phrase PCM"),
         S("portrait_svc", "portrait/link.py copies phrase PCM in (bounded, never holds the voice); frames come back", frm="live_voice", files=[A + "platform/live_voice/portrait/link.py"]),
         S("web_chat", "PCM returns over the TTS socket and plays in an AudioWorklet; frames arrive over /api/tts/live-call/avatar-websocket", frm="gateway",
           files=["web/src/features/assistant/workspace/live-voice-pcm-worklet.ts", A + "platform/live_voice/transport/avatar_websocket.py"]),
     ]},
    {"id": "group_call", "name": "Group call: who answers", "trigger": "A call with up to four guest characters",
     "summary": "Chat owns the roster and picks who answers: a named member, else a model proposal checked by code, else the last speaker, else the host. The reply carries the speaker in X-Omnix-Scene-Speaker, and the browser maps it to that guest's voice and portrait pack. Reactions between members go through character interactions' greeting stream.",
     "steps": [
         S("web_chat", "Call panel adds a guest", files=["web/src/features/assistant/workspace/live-call-scene.ts"]),
         S("web_api", "POST /api/chat/sessions/{id}/scene/guests"),
         S("gateway", "Routes to chat"),
         S("chat", "scene_routes.py seats the guest", via="mounts", files=[A + "platform/chat/scene_routes.py"]),
         S("web_api", "After each add or remove: refreshLiveCallRuntime, GET live-call/runtime", frm="web_chat"),
         S("gateway", "Routes to character interactions"),
         S("character_interactions", "Returns scene_guests with the call runtime", files=[A + "apps/character_interactions/routes.py"]),
         S("characters", "Each guest's voice and avatar"),
         S("web_api", "The person's turn: STT, then POST /api/chat/sessions/{id}/messages/stream", frm="web_chat"),
         S("gateway", "core_chat_routes streams the reply", files=[A + "composition/gateway/kernel_routes/core_chat_routes.py"]),
         S("chat", "scene.turn_scene and scene_director.directed_turn_scene pick the speaker; the reply carries X-Omnix-Scene-Speaker", via="mounts",
           files=[A + "platform/chat/scene.py", A + "platform/chat/scene_director.py"]),
         S("web_chat", "Maps the header to that guest's voice and portrait pack", frm="gateway", via="sse",
           files=["web/src/features/assistant/workspace/live-voice-unified-audio-controller.ts"]),
         S("gateway", "TTS and avatar sockets for that voice and pack", frm="web_chat"),
         S("live_voice", "Speaks the reply as that guest", frm="gateway"),
         S("tts_svc", "Guest's voice"),
         S("portrait_svc", "Guest's portrait stream", frm="live_voice"),
         S("character_interactions", "Reactions: the browser asks live-call/greeting/stream (scene_reaction, scene_line, scene_talk); _SceneAsk runs under a companion_activity lease", frm="gateway",
           files=[A + "apps/character_interactions/routes.py"]),
         S("chat", "scene_director.choose_reactor / choose_talker picks the member", files=[A + "platform/chat/scene_director.py"]),
         S("assistant_memory", "floor.py: SceneMemoryCharacters for per-character scene memory; SceneFloor ends the lease when the person speaks", frm="character_interactions",
           files=[A + "apps/character_interactions/floor.py"]),
     ]},
    {"id": "rpg_turn", "name": "RPG turn", "trigger": "Player acts in a campaign",
     "summary": "One pipeline, run in the gateway on a worker thread: load the turn-start campaign, the model reads intent (a proposal), deterministic rules return StateChange values, the reducer applies them, the commit saves. The POST returns at the commit; the narrator phrases the committed outcome on a daemon thread and streams it over SSE. Voice is a separate request. The rpg.turn job is only a fallback.",
     "steps": [
         S("web_rpg", "Player submits an action"),
         S("web_api", "POST /api/rpg/sessions/{id}/turn"),
         S("gateway", "turn_pipeline builds the TurnRequest once (turn_request) and its TurnDelivery, opens turn_scope, passes the gates and takes the turn lock, then runs the turn with asyncio.to_thread (the rpg.turn job only when the route 404s)",
           files=[A + "apps/rpg/edge/api/feature_routes/rpg_session_routes.py", A + "apps/rpg/edge/api/turn_pipeline.py"]),
         S("rpg", "TurnRequest; load the turn-start campaign", files=[A + "apps/rpg/session/turn/request.py", A + "apps/rpg/session/turn/run.py"]),
         S("providers", "read_with_model reads the intent; model output is a proposal", files=[A + "apps/rpg/session/turn/intent.py"]),
         S("rpg", "plan_action picks the PipelineMechanic; resolve_turn (pure) returns StateChange values; run_planned_turn has the reducer apply them. "
           "With Click to roll on (X-Omnix-Rpg-Roll-First) and a roll of the hero's to make, the turn returns the roll offer here instead and saves nothing", frm="providers",
           files=[A + "apps/rpg/session/turn/planning.py", A + "apps/rpg/session/turn/resolution.py", A + "apps/rpg/foundation/state/changes.py", A + "apps/rpg/foundation/state/reducer.py",
                  A + "apps/rpg/session/turn/roll_offer.py"]),
         S("persistence", "InteractionCommitStage -> persist_foreground_turn saves the turn; the repositories store the document in parts, keeping JSONB key order",
           files=[A + "apps/rpg/session/pipeline.py", A + "apps/rpg/session/interaction_stages.py", A + "apps/rpg/session/persistence/rpg_turn_service.py", A + "apps/rpg/foundation/persistence/document_parts.py"]),
         S("postgres", "Campaign + turn rows committed"),
         S("web_rpg", "The POST returns at the commit, narration pending", frm="web_api"),
         S("providers", "_narrate_after_commit on a gateway daemon thread: committed_narration.narrate_turn_after_commit runs the narration steps; the narrator phrases the committed outcome; its claims are checked against it", frm="rpg",
           files=[A + "apps/rpg/session/committed_narration.py"]),
         S("web_rpg", "SSE /api/rpg/sessions/{id}/submissions/{submission_id}/stream (turn-draft polling as fallback)", frm="gateway", via="sse",
           files=["web/src/features/rpg/rpgTurnUiStore.ts", A + "apps/rpg/foundation/turn_stream.py"]),
         S("web_api", "Voice is separate: POST .../speech-plan and .../speech-audio", frm="web_rpg", files=["web/src/features/rpg/rpgVoices.ts"]),
         S("gateway", "RPG voice routes"),
         S("rpg", "rpg_voice_routes plans the voice cast", files=[A + "apps/rpg/edge/api/feature_routes/rpg_voice_routes.py"]),
         S("voice", "Voice-cast speech audio"),
     ]},
    {"id": "durable_job", "name": "Durable background job (audiobook render)", "trigger": "User starts a long-running render",
     "summary": "Submit -> one leased job row per chapter -> the job-worker process's render loop claims it (SKIP LOCKED + lease token), renders span by span with checkpoints -> audio stored as assets. The page polls; it does not listen to /events.",
     "steps": [
         S("web_media", "Start an audiobook render"),
         S("web_api", "POST /api/audiobook/projects/{id}/render"),
         S("gateway", "Audiobook routes", files=[A + "apps/audiobook/routes.py"]),
         S("audiobook", "start_render plans the render and writes one audiobook.render-chapter job per chapter (resource class gpu:tts:offline)",
           files=[A + "apps/audiobook/service.py", A + "apps/audiobook/render_planner.py"]),
         S("jobs", "Job rows"),
         S("persistence", "Job row"),
         S("postgres", "Committed"),
         S("worker", "Job-worker process (python -m app.composition.worker) runs audiobook's ingest, render and preview loops; RUN_JOB_WORKERS is granted only to that role",
           frm="gateway", files=["scripts/gateway_cluster.py", A + "composition/worker/__main__.py", A + "runtime/capabilities.py"]),
         S("audiobook", "run_render_once yields to higher-priority TTS, then claims the next chapter job; a heartbeat renews the lease", frm="worker",
           files=[A + "apps/audiobook/render_service.py", A + "apps/audiobook/leases.py"]),
         S("jobs", "claim_next: FOR UPDATE SKIP LOCKED + per-attempt lease token", files=[A + "persistence/job_repository.py"]),
         S("providers", "get_tts_provider synthesizes one span per call; tts_priority makes offline work yield to realtime and preview, across processes", frm="audiobook",
           files=[A + "providers/tts_priority.py"]),
         S("assets", "Each span is checkpointed under an immutable render key", frm="audiobook"),
         S("blobs", "Media bytes written"),
         S("web_api", "The page polls the project every 3 s and the project list and exports every 5 s (react-query refetchInterval)", frm="web_media",
           files=["web/src/features/audiobook/useAudiobookData.ts"]),
         S("web_media", "Chapter job states and the result render", frm="web_api"),
     ]},
    {"id": "image_generation", "name": "Image generation with residency", "trigger": "User loads a model and generates an image",
     "summary": "Service availability is separate from GPU residency. Generate is a generic image.generate job (resource class gpu:image) that the job worker's image pool runs; the page polls and also listens to /events. Load and unload are a side path: image routes/models.py -> image_http_client -> the service's /provider/load (lifecycle.py is the service's own residency cache). A request with load_if_needed has the service load its model first, if memory allows, and free it again when it is done.",
     "steps": [
         S("web_media", "Image Generation page: generate", files=["web/src/features/image-generation/ImageGenerationWorkspaceMultiModel.tsx"]),
         S("web_api", "POST /api/jobs with type image.generate and resource class gpu:image (createJob)"),
         S("gateway", "Generic kernel jobs route", files=[A + "composition/gateway/kernel_routes/core_jobs_routes.py"]),
         S("jobs", "Image job row", frm="gateway"),
         S("persistence", "Job row committed"),
         S("worker", "The image pool claims the job", frm="jobs", files=[A + "composition/worker_runtime/pools.py"]),
         S("image", "run_image_job generates the image and completes the job", frm="worker", files=[A + "platform/image/feature.py", A + "platform/image/jobs.py"]),
         S("image_svc", "POST /generate on the GPU; NDJSON progress", files=[A + "platform/image/service.py"]),
         S("assets", "Store image asset", frm="image"),
         S("blobs", "Image bytes"),
         S("web_api", "The page polls its jobs every 1.5 s while one is active", frm="web_media"),
         S("web_events", "Its own EventSource('/events') invalidates the job queries and refetches assets on completion", frm="events"),
         S("web_media", "The image renders"),
     ]},
    {"id": "music_song", "name": "Make a song", "trigger": "User asks for a song in the Music Studio",
     "summary": "Every take is a durable gpu:music job. It waits until the owner has loaded the music model by hand. Then the voice module's swap controller gives music its turn on the graphics card: beside the voice engine where that was measured, otherwise with the voice engine unloaded, and only when nobody is speaking. Until then the job goes back to its queue. A call that starts ends the turn at once; other work asks music to leave after its take.",
     "steps": [
         S("web_media", "Music Studio: the form", files=["web/src/features/music/CreateSongForm.tsx", "web/src/features/music/RequestList.tsx"]),
         S("web_api", "POST /api/music/requests"),
         S("music", "The request, its takes and a job for each", frm="gateway", files=[A + "platform/music/takes.py"]),
         S("jobs", "music.generate job rows, once per take"),
         S("worker", "The music pool claims the job", frm="jobs", files=[A + "composition/worker_runtime/pools.py"]),
         S("music", "make_take finds no engine ready: it asks for a turn (request_music) and defers itself", frm="worker", files=[A + "platform/music/jobs.py", A + "persistence/tts_music_turns.py"]),
         S("voice", "The swap controller drains the voice jobs, has music take the card's lock, parks the voice engine if it must and loads the music engine", files=[A + "platform/voice/music_turns.py", A + "platform/voice/swap_controller.py"]),
         S("music_svc", "Holds the lock alone and starts the engine's process", files=["src/services/music/host.py", A + "gpu/lock.py"]),
         S("music", "The job comes back, starts the run under its key and follows it", frm="worker", files=[A + "platform/music/jobs.py", A + "platform/music/engine_client.py"]),
         S("music", "Joins an edit into its original and checks that nothing else changed", files=[A + "platform/music/splice.py"]),
         S("assets", "Stores the take as FLAC", frm="music"),
         S("voice", "No more songs, or voice work waits: music gives the card back and the voice engine is loaded again", frm="music", files=[A + "platform/voice/music_turns.py"]),
         S("web_api", "The page reads its takes; a kept one becomes a version of its song", frm="web_media"),
     ]},
    {"id": "interactive_story", "name": "Interactive story move", "trigger": "Player makes a move in Storyteller's story mode",
     "summary": "A move is a generic story.generate job on the project: free, or made as a cast character the player plays (a line, an action, a note to the narrator, or narrate on), with a reply length. The worker writes one page from the run's latest summary, the pages since it (at least the last two) and the bible with the story's record of the cast and world, checks it, keeps the played character's lines to the player, and commits the page (its parent is the run's tip), the move and any new summary and changes before the job completes; a short reply skips the summary and changes until one is due. The reader follows the job on /events and polls only while that stream is closed.",
     "steps": [
         S("web_media", "Story mode reader: a typed or suggested move, as the player or in character, with the reply length", files=["web/src/features/storyteller/StoryRunReader.tsx", "web/src/features/storyteller/StoryPlayControls.tsx", "web/src/features/storyteller/useStoryPlay.ts", "web/src/features/storyteller/useStoryRequests.ts"]),
         S("web_api", "POST /api/jobs with type story.generate, the project id and the move (createJob)", files=["web/src/features/storyteller/useStoryJob.ts"]),
         S("gateway", "Generic kernel jobs route", files=[A + "composition/gateway/kernel_routes/core_jobs_routes.py"]),
         S("story", "_story_submission caps the premise; the job's resource class is gpu:llm", files=[A + "apps/story/feature.py"]),
         S("jobs", "Story job row"),
         S("persistence", "Job row committed"),
         S("worker", "The llm pool claims the job", frm="jobs", files=[A + "composition/worker_runtime/pools.py"]),
         S("story", "run_story_job loads the project; _player_move reads the move; interactive_context picks the newest summary and the pages since it; summary_due decides whether this page brings it up to date; world_state.story_state replays the run's changes into each character's now line and the discovered facts for the bible", frm="worker",
           files=[A + "apps/story/jobs.py", A + "apps/story/prompts.py"]),
         S("providers", "StructuredOutputGateway writes one page per call within the reply length's token cap; a cut-off reply, or one only of the played character's lines, is asked for again", files=[A + "providers/structured/gateway.py", A + "apps/story/page_contract.py"]),
         S("persistence", "check_page checks speakers against the cast and keeps only the changes that name a character or a fact; a line said in character opens the page, an action is retold before the reply keeping the played character's lines only in the player's words, and the model's other lines for that character are dropped; a short reply is cut to its length's blocks; record_job_result commits the page, its move (kind, character), summary and changes, adds the characters it introduced to the cast unless the writer dismissed them, renames a character whose name the page revealed (not one the writer named), then the job completes",
           frm="story", files=[A + "apps/story/page_contract.py", A + "apps/story/service.py", A + "apps/story/repository.py"]),
         S("events", "job.running, then job.completed on /events", frm="jobs"),
         S("web_events", "useJobEventRefresh refetches the tracked job; the project refetches when it settles", frm="events",
           files=["web/src/events/useJobEvents.ts", "web/src/features/storyteller/useStoryJob.ts"]),
         S("web_media", "The reader shows the run with the new page after the move, scrolled to it, with what it changed under it; in-character pages read as one conversation and notes to the narrator sit beside the story; the Characters and World tabs show the record", files=["web/src/features/storyteller/storyRunModel.ts", "web/src/features/storyteller/StoryStateEntries.tsx"]),
     ]},
    {"id": "story_to_audiobook", "name": "Narrate a story in Audiobook", "trigger": "Writer presses Narrate in Audiobook (writing mode or a kept run)",
     "summary": "Apps do not import each other, so the web client relays: Storyteller builds the import from the story's pages and cast, Audiobook creates a project from it and runs its normal steps; Find speakers trusts a line's speaker when the story named a cast member and sends the rest to review.",
     "steps": [
         S("web_media", "Narrate in Audiobook: a kept run is saved as a kept_run version first; storyAudiobookImport builds chapters of narration and spoken lines and the cast",
           files=["web/src/features/storyteller/useNarrateInAudiobook.ts", "web/src/features/storyteller/storyAudiobook.ts"]),
         S("web_api", "POST /api/audiobook/projects/import-story through the audiobook feature's public importStoryToAudiobook", files=["web/src/features/audiobook/index.ts"]),
         S("gateway", "Audiobook routes", files=[A + "apps/audiobook/routes.py"]),
         S("audiobook", "import_story writes the story's Markdown as the source and saves its spoken lines keyed by the source asset",
           files=[A + "apps/audiobook/service.py", A + "apps/audiobook/story_import.py", A + "apps/audiobook/project_repository.py"]),
         S("persistence", "Project, source and story lines committed (workspace-scoped)"),
         S("web_media", "The browser opens /audiobook?project=<id>", frm="web_api", files=["web/src/features/storyteller/useNarrateInAudiobook.ts"]),
         S("audiobook", "Later, in the job worker, Find speakers: StoryLineMatcher gives each matched span its story speaker; unmatched or unverified lines go to the classifier when one is configured, to review otherwise", frm="worker",
           files=[A + "apps/audiobook/worker.py", A + "apps/audiobook/story_import.py"]),
     ]},
    {"id": "agent_run", "name": "Agent run", "trigger": "User asks for a task that needs an agent",
     "summary": "The chat turn routes to AGENT (or compiles a TaskGraph); the gateway issues the run spec under profile and grant ceilings and enqueues jobs; the job worker prepares an isolated workspace and launches Pi; Pi calls back to the gateway for the model and for every capability (brokered); the supervisor validates the candidate before finish.",
     "steps": [
         S("web_chat", "User asks for a task"),
         S("web_api", "POST /api/chat/sessions/{id}/messages(/stream)"),
         S("gateway", "Chat routes", files=[A + "composition/gateway/kernel_routes/core_chat_routes.py"]),
         S("chat", "Admits the turn; the typed-turn router port hands it to agent runtime", via="mounts", files=[A + "platform/chat/admission.py"]),
         S("agent_runtime", "route_typed_chat_turn picks CHAT / DIRECT / WORKFLOW / AGENT; a composite objective compiles to a TaskGraph, otherwise one run",
           files=[A + "platform/agent_runtime/chat_bridge.py", A + "platform/agent_runtime/turn_plan.py", A + "platform/agent_runtime/chat_lane_task_graph.py", A + "platform/agent_runtime/task_graph_runtime.py"]),
         S("agent_runtime", "submit_start issues the run spec through run_issuance (issue_run_spec; a child through issue_child_spec, narrowed to its parent) under profile and resource-grant ceilings (profiles are ceilings, not grants) and persists the queued run; only an IssuedRunSpec is created",
           files=[A + "platform/agent_runtime/run_lifecycle.py", A + "platform/agent_runtime/run_issuance.py", A + "platform/agent_runtime/profiles.py", A + "platform/agent_runtime/resource_grants.py"]),
         S("jobs", "agent.workspace.prepare, then agent.run.start", files=[A + "platform/agent_runtime/jobs.py"]),
         S("worker", "The job worker claims the jobs"),
         S("agent_runtime", "Prepares the isolated workspace (worktree; Docker sandbox for mutating runs); start_prepared_run takes the lease and launches the Pi subprocess", frm="worker",
           files=[A + "platform/agent_runtime/isolation.py", A + "platform/agent_runtime/pi_runtime.py"]),
         S("gateway", "Pi calls back over HTTP: the model gateway /api/agent-model/v1 and the broker /api/agent-runs/{id}/capabilities, which records each call as a CapabilityCall (its execution and its evidence query settle together)", frm="agent_runtime",
           files=[A + "platform/agent_runtime/model_gateway.py", A + "platform/agent_runtime/broker_api.py", A + "platform/agent_runtime/capability_call.py"]),
         S("providers", "The model gateway calls the session's provider", frm="agent_runtime"),
         S("llm_cloud", "Model (cloud or local) reasons and proposes tool use"),
         S("capabilities", "The broker applies run policy, approval and budget, then execute_capability(CapabilityGrant('agent_run', ...))", frm="agent_runtime",
           files=[A + "capabilities/executor.py"]),
         S("assistant_tools", "execute_with_grant: gate, then the adapter", frm="capabilities", files=[A + "platform/assistant_tools/executor.py"]),
         S("agent_runtime", "After Pi reports completion the supervisor runs acceptance, evidence coverage, coding quality and independent review on the candidate", frm="worker",
           files=[A + "platform/agent_runtime/run_acceptance.py", A + "platform/agent_runtime/acceptance.py", A + "platform/agent_runtime/evidence.py"]),
         S("persistence", "Durable run, evidence and review records"),
         S("postgres", "Authoritative for recovery"),
     ]},
    {"id": "tool_call", "name": "Governed assistant tool call", "trigger": "A chat lane, intent detection, the live-agent planner, a live-call action job or the agent broker requests an integration action",
     "summary": "Every path enters through execute_capability with a CapabilityGrant; assistant_tools' gate checks the registry, enabled flags, approval policy and a policy floor that can only tighten; the adapter runs only if executable; the ledger records the call even when blocked. (The REST propose -> approve -> execute path in proposals.py reserves a ledger row and calls the adapter directly.)",
     "steps": [
         S("chat", "A tool request arises (the main chat model's text is not parsed for tool calls)",
           files=[A + "platform/assistant_tools/intent.py", A + "platform/assistant_tools/live_agent_proposals.py", A + "platform/chat/live_call_actions.py"]),
         S("capabilities", "execute_capability(CapabilityGrant(source, subject, approver, policy_floor)) dispatches to the CAPABILITY_RUNTIME port", frm="chat",
           files=[A + "capabilities/executor.py"]),
         S("assistant_tools", "execute_with_grant: review_assistant_tool_request checks the registry projection, enabled flags, approval policy, policy floor and connection; never expands issued capabilities", frm="capabilities",
           files=[A + "platform/assistant_tools/executor.py", A + "platform/assistant_tools/gate.py", A + "platform/assistant_tools/registry.py"]),
         S("integrations", "The adapter runs only if the decision is executable (browser, calendar, contacts, GitHub, Gmail, home, Kasa, MCP)"),
         S("persistence", "Ledger + audit, also for blocked calls", frm="assistant_tools", files=[A + "platform/assistant_tools/ledger.py"]),
         S("chat", "Result context returns to the turn", frm="assistant_tools"),
     ]},
    {"id": "research_query", "name": "Deep research", "trigger": "User sends a deep-research turn (web_research_mode=deep or /research)",
     "summary": "The gateway builds a preview plan and creates a job awaiting plan approval; once released, the job worker searches, fetches under outbound policy, extracts and synthesizes with validated citations (deterministic fallback), and appends the answer to the chat. Quick research runs inline in the turn; trading uses only quick search and page extraction; the adversarial gate is a test-time evaluation.",
     "steps": [
         S("chat", "Deep-research turn on /api/assistant/context/chat/sessions/{id}/messages(/stream)", files=[A + "platform/chat/assistant_context/routes.py"]),
         S("research", "begin_deep_research appends the user message, builds a preview plan (deterministic LocalResearchPlanner by default) and creates the assistant.deep_research job awaiting plan approval",
           files=[A + "platform/research/api.py", A + "platform/research/planner.py"]),
         S("jobs", "The job waits; the user edits the plan (PATCH .../plan) and releases it (POST .../start)"),
         S("worker", "The job worker claims it and runs execute_research_job", files=[A + "platform/research/feature.py", A + "platform/research/jobs.py"]),
         S("research", "DeepResearchExecutor runs the approved plan", frm="worker", files=[A + "platform/research/executor.py"]),
         S("public_web", "Search through the provider chain (Brave, Tavily, browser, DuckDuckGo); page fetch under OutboundWebPolicy",
           files=[A + "platform/research/web_search.py", A + "platform/research/provider_chain.py", A + "platform/research/extraction.py", A + "platform/research/outbound_web.py"]),
         S("research", "Extraction, evidence evaluation, source store", frm="public_web", files=[A + "platform/research/source_store.py"]),
         S("providers", "Synthesis; structured output validated (citations, snapshot ids), else a deterministic fallback marks the result partial",
           files=[A + "platform/research/synthesis.py"]),
         S("llm_cloud", "The session's model drafts the synthesis"),
         S("chat", "The answer is appended to the session as an assistant message", frm="research"),
     ]},
    {"id": "trading_handoff", "name": "Trading premarket handoff import", "trigger": "Scheduled 04:00-09:30 ET",
     "summary": "Research publishes a frozen handoff on GitHub main; the gateway's scheduler imports it into PostgreSQL every 300 s in its thread executor; the trading loop's monitor later freezes, confirms and finalizes the session. Research is read-only: no order authority. The /api/trading/prospective-gap/* routes (prospective_gap_api.py) have no web consumer.",
     "steps": [
         S("github_research", "Research run commits resources/trading/prospective_gap_inbox/YYYY-MM-DD.json by 09:20 ET (and climatology after the close)"),
         S("gateway", "The scheduler (background role worker or scheduler) fires trading.prospective_gap_handoff_import, executor=thread, every 300 s", frm="gateway",
           files=[A + "runtime/scheduler.py"]),
         S("trading", "handoff_import_task runs in the scheduler's thread executor, not the trading loop",
           files=[A + "apps/trading/prospective_gap_inputs.py", A + "apps/trading/route_registration.py"]),
         S("github_research", "Imports climatology first; then, if the session's handoff is not in PostgreSQL yet, fetches it with gh api or httpx (never from a checkout)", frm="trading"),
         S("persistence", "Stores the handoff with ON CONFLICT DO NOTHING; different content for the same session raises HandoffConflict", frm="trading"),
         S("postgres", "Committed"),
         S("trading", "ProspectiveGapMonitor on the trading loop: freeze 09:24-09:28 from the stored handoff, then confirmation and finalize", frm="trading",
           files=[A + "apps/trading/prospective_gap_monitor.py", A + "apps/trading/prospective_gap_runtime.py"]),
         S("market_data", "Market data for the frozen candidates"),
     ]},
    {"id": "startup", "name": "Startup & composition", "trigger": "Launcher or desktop app starts Omnix",
     "summary": "The launcher runs release migrations, starts the gateway, and defers the GPU services. The gateway binds RuntimeConfig, derives process capabilities, composes repositories and features and mounts routers; its background role (worker by default) owns schedulers, the outbox relay and recovery; it also starts the job-worker process, which runs job pools only.",
     "steps": [
         S("launcher", "start_auto_services from code-defined ServiceSpecs (or the desktop app); launcher.toml only configures interpreters",
           files=[A + "composition/launcher/service_manager.py"]),
         S("postgres", "_run_release_migrations applies migrations before any service starts"),
         S("gateway", "The startup-critical gateway ServiceSpec starts scripts/run_omnix_gateway.py -> production.create_production_app", frm="launcher",
           files=["scripts/run_omnix_gateway.py", A + "composition/production.py"]),
         S("runtime", "RuntimeConfig -> RuntimeCapabilities.from_config; feature catalog resolves enabled features + depends_on",
           files=[A + "runtime/config.py", A + "runtime/capabilities.py", A + "runtime/feature_catalog.py"]),
         S("persistence", "runtime_composition selects repositories; bootstrap check, connection budget, settings service", files=[A + "composition/runtime_composition.py"]),
         S("postgres", "Connect"),
         S("gateway", "Mount each feature's routers + FeatureLifecycle; the background role (OMNIX_GATEWAY_BACKGROUND_ROLE, default worker) holds OWN_BACKGROUND_RUNTIME, RUN_RECOVERY and RUN_SCHEDULERS", frm="runtime",
           files=[A + "composition/gateway/feature_registry.py", A + "config/runtime.py"]),
         S("worker", "run_omnix_gateway.py / gateway_cluster starts the job worker (python -m app.composition.worker): job pools only, RUN_JOB_WORKERS, no schedulers or recovery",
           files=["scripts/gateway_cluster.py", A + "composition/worker/__main__.py"]),
         S("chat", "The scheduled platform.chat-generation-recovery task in the gateway finalizes abandoned chat generation once", frm="gateway",
           files=[A + "platform/chat/generation_jobs.py"]),
         S("tts_svc", "Deferred GPU services (TTS, STT, portrait) start on a background thread once the gateway and web are reachable", frm="launcher"),
     ]},
]

META = {
    "name": "Omnix system map",
    "schema": "omnix-system-map-v2",
    "purpose": "Orientation for an AI agent before changing Omnix: which node owns a behavior, what it talks to, which invariants and tests apply, and how the main request paths flow.",
    "how_to_use": [
        "Do not read this file whole. Ask scripts/system_map.py: owner <path>, node <id>, flow <id>, flows, nodes, search <text>.",
        "Find the owner of a file: longest matching prefix in path_index, else search nodes[].paths and key_files.",
        "Before editing a node: read its docs, honor its invariants, run its tests; check edges into it for callers.",
        "Flows are ordered steps; each step names the node, what happens there, the edge used to arrive (from/edge) and the files to read.",
        "depends_on/uses/mounts edges are derived from the feature catalog and feature.py; calls/http/websocket/sse/sql edges are runtime traffic read from the code.",
        "src/tests/scripts/test_system_map.py keeps this file a fresh build with every cited path present; regenerate with python scripts/system_map.py build.",
    ],
    "global_invariants": [
        "PostgreSQL is the only structured-data authority; browser state is presentation only.",
        "Long-running work goes through the shared job system; outputs through the shared asset model; push through the shared event stream.",
        "Use the shared provider/model facade and settings registry; register agent/tool authority in the canonical capability system.",
        "Modules import each other only through declared contracts in the depends_on direction; an app never imports another app (ADR-0016).",
        "Model output is evidence or a proposal; deterministic Omnix code owns authority, state changes and completion.",
        "Schema changes need a forward migration + persistence tests; backend contract changes need regenerated web API types.",
    ],
    "validation": {
        "python": "python -m pytest <focused-test> -q --tb=short (use the .venv/dev-clean interpreter)",
        "lint": "ruff check <changed-python-paths>; python scripts/architecture_lint.py (reads git-tracked files: stage new files first)",
        "web": "npm --prefix web run test -- <focused-test>; npm --prefix web run build",
        "api_contracts": "npm --workspace @omnix/web run api:generate; npm --workspace @omnix/web run api:check",
        "postgres_tests": "Set OMNIX_TEST_DATABASE_URL literally to a scratch DB on the 16432 container; never the live 5432 DB.",
    },
    "key_docs": ["AGENTS.md", "SPEC.md", "docs/ARCHITECTURE.md", "docs/architecture/ADR-0016-platform-tiers.md",
                 "docs/architecture/OMNIX_RUNTIME_INVARIANTS.md", "docs/testing/ARCHITECTURE_GATES.md", "docs/rpg/current-state.md"],
}
