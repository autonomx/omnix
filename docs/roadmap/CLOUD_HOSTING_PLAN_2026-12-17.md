# Cloud hosting: Omnix on a rented server, separate accounts, each user's own OpenRouter key

Status: **built, 2026-12-17: steps 1 to 5 on branch `cloud-hosting` (section 8); CH-1 to CH-12 decided by the owner the
same day (section 7). Left for the owner: the gates that need the real server or a model run (section 10).**
The owner asked on 2026-12-17 for
a hosted Omnix that uses cloud models only ("other services can just remain disabled"), with user logins, each user
paying for their own models with their own OpenRouter key, and "proper user login and data separation, so that each
user will have all their data separate for all the apps".

The heart of it: **one server, many accounts, nothing shared between them**. Each account's chats, characters,
memories, voices, campaigns, stories, jobs, settings and model key are its own; one account can neither see nor spend
another's. The server owns no model and no GPU: every model call goes to OpenRouter with the key of the account it is
made for.

## 0. What the owner decided

- Host Omnix on the web with cloud services only: chat models, text-to-speech and speech-to-text through OpenRouter.
  The local GPU services (TTS, STT, image, portrait) stay off on the server.
- Users sign in; each uses their own OpenRouter key.
- Free OpenRouter models are acceptable even though the free chat model needs data collection allowed (section 2).
- Every app keeps each user's data separate.

## 1. What Omnix has today

### 1.1 Accounts and separation: mostly built

- **Sign-in is on by default** (WP-4.1): email and password, guest accounts, invite links, "stay signed in"
  sessions, Google sign-in and OIDC (`src/app/security/auth/routes.py`, migration `0129_user_accounts.sql`).
  Outside development, registration is **invite-only** unless `OMNIX_AUTH_REGISTRATION` opens it, and guests follow
  it (`src/app/security/auth/settings.py:147-155`).
- **Every new account gets a workspace of its own** (`auth/service.py:505`, `create_account_with_workspace`; guests
  likewise, `:559`).
- **PostgreSQL row-level security on every tenant table** (WP-4.4, `0106_row_level_security.sql`): each pooled
  connection carries `omnix.workspace_id`, so a query that forgets its filter still sees only its own workspace.
  `src/tests/persistence/test_row_level_security.py:203` fails if any table with a `workspace_id` lacks the policy.
  The 171 tables covered include chats and messages, characters, memory, jobs, assets, the RPG's campaigns and worlds,
  audiobook and trading. Only six tables are exempt, each with its reason (sign-in passwords, invites, module
  lifecycle, and three GPU-lease tables), and `scripts/table_ownership.py` keeps that list honest.
- **Crossing workspaces is a named act**: `system_scope` admits only the 13 operations in `SYSTEM_OPERATIONS`
  (`src/app/persistence/tenant_scope.py:24`): identity provisioning, sessions, migrations, retention, outbox relay,
  notifications, audit, and three voice operations.
- **Settings are per workspace** (`src/app/settings/service.py`, keyed by `workspace_id`), read through the request's
  tenant (`src/app/settings/access.py:66`). The durable worker and the scheduler enter a job's workspace before running
  it (`composition/worker_runtime/durable_feature_worker.py`, `runtime/scheduler.py`).
- **Assets** in production are the PostgreSQL store (`assets/__init__.py:278-283`, `persistence/shared_asset_store.py`),
  scoped like every tenant table. The JSON manifest store is the fallback without PostgreSQL only.

### 1.2 Where separation breaks (the audit of 2026-12-17)

| # | What is shared across accounts | Where | Effect on a shared server |
|---|---|---|---|
| G1 | **Model keys and other secrets** are one store for the whole server | `security/provider_secret_store.py`; `settings/access.load_secrets` has no tenant; the provider takes the server's key before the workspace's setting (`providers/service.py:152`) | Every account spends the owner's key; nobody can bring their own. On Linux the store is environment-only (`provider_secret_store.py:168-183`) |
| G2 | **Voice clone files**: every file in `resources/voice_clones` | `assets/canonical_voice_clones.py`, read by the voice library (`platform/voice/voice_library_routes.py:28`), characters (`platform/characters/service.py:177`), voice references, audiobook and the TTS engines list | Every account sees and can speak with every clone on the server, including the owner's own voice and clones of real people |
| G3 | **Programs that run on the server** | `claude_cli` and `chatgpt_codex` providers (the owner's subscriptions), `lmstudio` and `llamacpp` (the owner's GPU), the agent runtime's shell sandbox, the desktop companion (the server's screen), model-pack installs (any workspace owner may install, `platform/voice/model_packs.py:172`) | Any account could run the owner's CLIs, load models on the server, run commands, or read the server's desktop |
| G4 | **User-typed server addresses** | provider `base_url` settings (`lmstudio`, `llamacpp`, `openai_compatible`), `tts_worker_url`, `stt_worker_url`, `image_worker_url` (`settings/registry.py:16-35`), all per workspace; the URL policy allows loopback (`security/url_policy.py`) | An account could point the server at its own internal ports (the database, the gateway's private API) |
| G5 | **Trading** runs on the owner's broker credentials, market-data feeds and research publishing | `apps/trading`, `provider_secret_store` trading credentials | Its tables are scoped, but what it trades with is the owner's |
| G6 | **The database role** | `0106` notes that superusers and `BYPASSRLS` roles skip row-level security; production must use a separate runtime role (`OMNIX_DATABASE_URL`, docs/OPERATIONS.md) | If the server connects as the owner role, separation rests on every query's own filter alone |
| G7 | **Process caches keyed by id** | `docs/architecture/PROCESS_LOCAL_STATE.md` (for example the RPG's kept documents, `rpg_repository.py:113`, keyed by campaign) | Safe only where the cache is read after a scoped database read; each needs checking, not assuming |
| G8 | **Files the server writes** | RPG debug logs, agent logs, voice design output (`platform/voice/design.py:136`) under `resources/` | Not served to users today, but they hold users' text; keep them operator-only |
| G9 | **No password reset or email check** | `auth/routes.py` has no reset route; SMTP exists only for trading alerts | A user who forgets a password needs the operator; Google sign-in avoids it |

G2, G3 and G4 are the ones that would leak or misuse data on day one. G1 is the one that makes the plan possible.

### 1.3 Models today

- **Chat**: OpenRouter and OpenAI-compatible adapters exist. The catalog gives OpenRouter only streaming, a model list
  and an API key (`providers/catalog.py:114`), and the adapter sends neither `tools` nor `response_format`, so
  structured calls fall back to JSON in the prompt (`providers/structured/contracts.py:26-45`). Capabilities are
  declared per provider, but OpenRouter's differ by model.
- **TTS**: local engines only (`catalog.py:115-130`). A live call cuts the reply into phrases and sends each over
  `/api/tts/live-call/websocket` to the TTS service (the `live_call_turn` flow, steps 14-17).
- **STT**: Parakeet for files. A live call streams microphone PCM over `/api/stt/ws/transcribe` to the STT service,
  which finds the end of each turn (Nemotron end-of-utterance) and scores the account's voiceprint (steps 1-6).
- **The RPG** routes its prompts to LM Studio by default (`apps/rpg/narration/prompt_profiles.py:63-67`), and its
  model gates were tuned on Haiku through the Claude CLI.
- **Features can be switched off per deployment**: `OMNIX_FEATURES` and `OMNIX_FEATURES_DISABLED`
  (`config/runtime.py:282-290`).

## 2. The probe (2026-12-17)

`scripts/openrouter_cloud_probe.py` called each free model once with the owner's key; the clone used Brother Static,
a designed voice. All three work, at no cost:

| Model | Result |
|---|---|
| `fish-audio/s3-pro:free` (TTS) | First audio after 0.30 s (0.68 s cloned), about 2 s for 10 s of mp3, sent as it is made; clones from one clip and its transcript; inline tags (`[sighs]`) kept; works with data collection denied |
| `fish-audio/transcribe-2-pro:free` (STT) | A 19 s clip in 1.5 s, 1.9% of words wrong, 52 word timestamps; the output carries markers (`<\|speaker:0\|>`, `[emphasis]`) to strip; request and response only, no streaming |
| `nvidia/nemotron-3-ultra-550b-a55b:free` (chat) | Streaming (74 tokens in 2.4 s), tool calling and JSON schema output all correct, **only with data collection allowed**: its one provider trains on what it is sent |

Free limits are per key: 20 requests a minute; 50 a day, or 1,000 a day once the account has bought 10 credits. A live
call turn takes one transcription, one chat request and one TTS request **a phrase**, so five or more requests; 1,000
a day is about 200 turns.

## 3. Principles

1. **One account, one workspace, nothing shared.** Every piece of a user's data lives in their workspace, under
   row-level security, or in a store keyed by it. What the server keeps for everyone (the published worlds, castable
   designed voices) is read-only and contains nobody's own data.
2. **A user's key pays for that user's work only.** It is used for calls made in their workspace and nowhere else.
   **There is no server key to fall back on** (CH-1): a call without the workspace's key is refused with a reason the
   user can act on ("add your OpenRouter key in Settings").
3. **A key never leaves the server.** Entered once, it is encrypted at rest, never sent back to the browser (the
   page shows only that one is set and its last four characters), and never logged, traced or put in a prompt.
4. **The cloud profile closes what a stranger must not reach.** On a shared server, nothing runs a program, loads a
   model or calls an address the user typed inside the server's network. The local installation keeps every feature it
   has; the profile is a deployment setting, never a fork of the code.
5. **Separation is tested, not assumed.** A two-account test covers every app (section 6) and runs with the rest.

## 4. The deployment

```
browser ── Cloudflare (DNS, TLS, optional Access) ── nginx (deploy/nginx) ── gateway (API, worker)
                                                                             ├─ job worker
                                                                             ├─ PostgreSQL 17 (runtime role, no BYPASSRLS)
                                                                             └─ blobs (SeaweedFS)
                                     each user's calls ── https://openrouter.ai/api/v1 (their key)
```

- **A compose file for the cloud** (`docker-compose.cloud.yml`): the existing gateway, worker, job worker, PostgreSQL,
  migrate and blob services; no `tts`, `stt`, `image`, portrait or model-download services. Observability optional.
- **A small CPU server**: 2 to 4 vCPU and 4 to 8 GB of RAM to start (Hetzner or similar), sized after measuring.
  Cloudflare in front for DNS and TLS, with Cloudflare Access optional while the user list is small.
- **Settings by environment**: `OMNIX_ENV=production`, `OMNIX_PROFILE=cloud` (section 5.4),
  `OMNIX_AUTH_REGISTRATION=invite`, guests off, `OMNIX_SECRET_KEY` (section 5.1), the runtime database role, and
  `OMNIX_FEATURES_DISABLED` for what the profile turns off.
- **Backups** of PostgreSQL and the blob store, daily, kept off the server.

## 5. The work

### 5.1 Each workspace's own keys (G1)

- **A table** `omnix_workspace_secrets` (`workspace_id`, `name`, `key_id`, `nonce`, `ciphertext`, `updated_by`,
  `updated_at`; migration 0230) with the `tenant_isolation` policy every tenant table has. `name` is
  `provider:openrouter`, `provider:cerebras`, `research:brave` or `research:tavily`; later keys use the same table.
- **Encryption** (`security/workspace_secrets.py`) with AES-GCM from `cryptography` (already locked,
  `requirements/gateway.lock.txt:324`). The server key is `OMNIX_SECRET_KEY` (base64 of 32 random bytes), read from
  the environment and never stored in the database; a cloud process does not start without it. A sealed value is
  bound to its workspace and name, so a row copied into another workspace does not open. `key_id` names the key that
  sealed a row; after a rotation the old keys are listed in `OMNIX_SECRET_KEYS_PREVIOUS` until their rows are sealed
  again. A row no listed key opens reads as not set, and is logged.
- **One gate**: the public functions of `security/provider_secret_store.py`, which every caller already goes through.
  On `OMNIX_PROFILE=cloud` model and search keys are the calling workspace's own; the environment
  (`OPENROUTER_API_KEY` and the rest) and the OS store are never read; trading credentials, alert secrets and the
  model-hub token read as missing and cannot be set, so the installation's credentials stay out of reach even if one
  of those features is switched on by mistake. Only a workspace's owner or an admin sets its keys; each change is
  audited (`secret.set`, `secret.delete`), without the value. A local installation behaves as before.
  `settings.access.load_secrets()` and the provider's config (`providers/service.py:152`) need no change, and the
  provider cache keys on a hash of the key, so two workspaces never share a provider instance.
- **No tenant, no key**: the workspace is the one a request or job pushed (`runtime.tenant_context.pushed_tenant`),
  never the process default, and never the installation's own `workspace:local`. A call outside a workspace gets no
  key (logged once) and fails as a missing key would; a save outside one is refused. On the cloud profile the server
  also refuses to start with sign-in disabled, since every request would then act as `workspace:local`.
- **Still to show for step 1**: each background path that calls a model runs inside its workspace. Jobs and the
  scheduler do today; live call pre-warming, memory reactions (`assistant_memory/turn_reactions.py`) and the RPG's
  writer pools (`dialogue.py:333`, `map_interior_authoring.py:440`, `item_description_authoring.py:244`) must be
  shown to carry it. Until then those paths fail closed on the cloud, never on another account's key.
- **The settings page**: enter, replace or remove the key; see that one is set (last four characters); a "check" that
  calls OpenRouter's `GET /key` and shows the free daily requests left.
- **Signing in with OpenRouter** (OAuth with PKCE, which as far as we know OpenRouter offers) can replace pasting a
  key later (CH-7).

### 5.2 Chat through OpenRouter

- **Capabilities by model, not by provider**: OpenRouter's model list states each model's supported parameters
  (`tools`, `response_format`, `structured_outputs`, `reasoning`). The adapter reads them (cached, refreshed daily)
  and sends `tools` and `response_format` where the chosen model takes them; the structured gateway asks the adapter
  for the model's modes instead of the catalog's provider-wide set.
- **Data collection** is the workspace's choice, a setting sent as `provider.data_collection` on every call: `deny`
  by default, with the settings page saying plainly that the free chat model needs `allow` (CH-3).
- **Limits** are told to the user, not hidden: a 429 for the minute is retried with backoff; the daily limit
  reached says so ("your free requests for today are used up").
- **Every feature on the workspace's choice of model**: chat, live calls, memory, research, story and the RPG read the
  workspace's provider and model; on the cloud profile that is OpenRouter. The RPG's prompt profiles map to it; its
  model gates (intent, narration, dialogue) are re-run on the default model before it is offered (CH-4).

### 5.3 Speech through OpenRouter

- **A TTS provider** for `POST /audio/speech`: default `fish-audio/s3-pro`; a voice is a clip and its transcript
  (`input_references`, as Omnix already keeps for Fish voices); delivery tags passed through; `pcm` for live calls,
  read as it arrives into the live TTS lane (the sample rate to be measured), `mp3` elsewhere. It registers in the
  catalog without `LOCAL_DEVICE`, so API replicas may use it (ADR-0012).
- **Voices on the cloud** are each workspace's own: a user adds one by uploading a clip with its transcript (stored as
  their asset). Voice design (a local engine) is not offered; the shared designed voices castable in `casting.json`
  are offered read-only (section 5.5).
- **An STT provider** for `POST /audio/transcriptions` (`verbose_json`, word timestamps, markers stripped) for
  transcription jobs, dubbing and subtitles, cutting long audio to the documented limits (25 MB a file; under 60 s a
  piece is safest).
- **Live calls** need the end of a turn found without the STT service. As built: the page already finds the end of a
  turn itself (its loudness and silence timers ask for the final transcript), so on the cloud the gateway serves the
  same `segmented-v1` socket (`platform/voice/cloud_live_stt.py`) and transcribes each segment the page finalizes with
  OpenRouter and the workspace's key. The page is unchanged; a voice-activity model in the page was not needed.
  Partial captions and the account voiceprint are lost (no authority probe); the overlap judgement is unchanged (it is
  the chat model). Live calls are offered on the cloud once this passes its latency check on the server (CH-5).

### 5.4 The cloud profile (G3, G4, G5, G8)

`OMNIX_PROFILE=cloud`, read once at start, refusing to start if a setting contradicts it:

| Closed | How |
|---|---|
| Providers that run programs or reach the server's network: `claude_cli`, `chatgpt_codex`, `lmstudio`, `llamacpp`, `openai_compatible` | Left out of the catalog on this profile; settings naming them refused |
| Server addresses users type: `tts_worker_url`, `stt_worker_url`, `image_worker_url`, provider `base_url` | Server-only (environment); not writable from a workspace |
| The URL policy | `strict` for every outbound address: loopback and private networks refused unless the operator lists them |
| Features: trading, desktop companion, agent runtime, Hermes, audiobook, dubbing (`config/cloud.py` `CLOSED_FEATURES`) | `OMNIX_FEATURES_DISABLED` must list them, or the server refuses to start; their routes are not mounted |
| Image generation and the talking portrait | Their engines are local: refused on this profile (`image_generation_not_offered`), the RPG's pictures off |
| Assistant tools that reach the server's or the owner's world: browser, calendar, contacts, GitHub, Gmail, home, Kasa, MCP | Not listed and refused when called (`tool_not_offered`) |
| Local speech engines and engine selection | Refused (`tts_engine_not_offered`, `stt_engine_not_offered`); speech is OpenRouter's |
| Installation settings (providers, features, the server's own) | Only the `operator` role, granted by the operator's CLI, holds them; a workspace owner does not |
| Model-pack installs, engine swaps | Refused for every account, the operator's too |
| Programs an account's settings name (the Codex and Claude CLI paths) | Never resolved, so never run; the Codex sign-in routes answer 404 |
| Jobs whose engine is a local model (`gpu:audio`, `gpu:image`) | Refused when submitted (`not_offered_on_this_server`); the job worker runs the cpu, llm, tts, stt and research pools |
| OIDC sign-in (every account in one workspace) | The server refuses to start: local accounts only, Google sign-in included |
| The generic secret store (`security/secrets.py`): assistant-tool OAuth tokens and world-sharing tokens, named per workspace but kept in one server store | On Linux it is the read-only environment store, so those features fail closed today; they move to `omnix_workspace_secrets` before they are offered |
| Files the server writes | Under the server's data folder, never served; logs hold ids, not user text, where they can |

Whether the agent runtime, audiobook and dubbing come back later is CH-6.

### 5.5 Voices kept apart (G2)

- On the cloud profile, the server-wide clone folder is **not** a voice library: listing, characters, voice
  references, audiobook and the engines list read the workspace's own voice assets, plus the shared designed voices
  that `casting.json` marks castable, read-only.
- The cloud image ships no `resources/voice_clones` content but those shared designed voices. **None of the owner's
  own clones, and no clone of a real person, goes to the server.**
- On a local installation nothing changes.

### 5.6 Separation proved across every app (G6, G7)

- **The database role**: the server runs as a role without `BYPASSRLS` and not the table owner (0106's own note);
  start-up refuses a superuser on the cloud profile.
- **The two-account test** (section 6) is the proof. Every finding it makes is fixed at its owner, not filtered in the
  page.
- **Process caches**: each entry of `PROCESS_LOCAL_STATE.md` that is keyed by an id another workspace could name is
  checked to be read only after a scoped database read (or keyed by workspace as `map_atlas_source.py` is); the
  checks go into that document's review column.
- **Events and streams**: SSE, the RPG's turn stream and live-call sockets deliver only to the session's own
  workspace; a guessed id from another workspace gets a 404, not an empty stream.

### 5.7 Accounts for strangers (G9)

- Registration stays invite-only (CH-8); guests off. The operator's CLI issues invites with nobody signed in, the
  first account's included (`python -m app.composition.operator_cli invite`).
- **Password reset** by the operator (CH-9): `reset-password EMAIL` prints a one-time link (a day) to
  `/login?reset=...`, where the page asks for the new password; using it signs the account out everywhere
  (migration 0231, `POST /api/auth/password/reset`). Email later if SMTP is set up. Google sign-in needs no reset.
- **Deleting an account** (CH-10): `delete-account EMAIL --confirm EMAIL` removes every row of each workspace the
  account alone belongs to, from every table with a `workspace_id` (104 cascade from the workspace, the rest are
  deleted in foreign-key order), its audit trail, its sealed key, then the user; after the commit, its blobs and its
  voice folders. A workspace shared with someone else keeps its rows and the account leaves it. The installation's own
  account is never deleted. Backups taken earlier keep the account until they age out.

## 6. Gates

- **Unit and integration** (PostgreSQL on the scratch database, `OMNIX_TEST_DATABASE_URL` set literally): the secrets
  table under row-level security; encryption round trip, a wrong master key refused, rotation; two workspaces with two
  keys each calling with their own; a call without a tenant refused on the cloud profile; the profile's start-up
  refusals; the strict URL policy; the voice library on the cloud profile listing only the workspace's and the shared
  castable voices.
- **Adapters** against recorded OpenRouter responses (chat with tools and schema, speech, transcription, 429s), and
  `scripts/openrouter_cloud_probe.py` as the live smoke check with a real key.
- **The two-account test**: two accounts on one server; account A fills every app (a chat with memory, a character,
  an uploaded voice, an RPG campaign and a forged world, a story, a transcription job, settings, a key). Account B
  lists everything and requests each of A's ids directly: it sees nothing of A's and gets a 404 for every id, over
  HTTP, SSE and WebSocket alike. Then the same with B's key removed: B's calls are refused and A's key is never used.
- **Latency** on the cloud: a chat reply's first words, a live-call turn end to end (against today's 8.1 s median),
  TTS first audio.
- **The usual gates** for what is touched: ruff, architecture lint, the web build and its tests, the system map
  updated for the new nodes (`scripts/system_map_data.py`).

## 7. Owner decisions

**Decided 2026-12-17.** CH-1 as the owner put it: "users should only see their own account, never [the] owner's".
No server key, and more than that: to every other user the owner's account is an ordinary account, and nothing of
it (its key, voices, chats, characters, worlds or settings) is visible or usable by anyone else. CH-2 to CH-12: the
recommendation, as written.

| Q | Question | Decision | Needed before |
|---|---|---|---|
| CH-1 | **No server key**: a workspace without its own key cannot call models, rather than falling back to the owner's? | Yes, and users see only their own account, never the owner's (above). | step 1 |
| CH-2 | **The key belongs to the workspace** (each account has its own today); a member invited into another's workspace uses that workspace's key? | Yes. | step 1 |
| CH-3 | **Data collection off by default**, each user allowing it in settings (needed for the free chat model)? | Yes: the user decides about their own data. | step 2 |
| CH-4 | **Default models**: `nvidia/nemotron-3-ultra-550b-a55b:free`, `fish-audio/s3-pro`, `fish-audio/transcribe-2-pro`, each changeable to any OpenRouter model? | Yes, after the RPG gates pass on the chat model. | step 2 |
| CH-5 | **Live calls on the cloud** with turns found in the browser (a second slower, no partial captions, no voiceprint)? (Alternative: no live calls on the cloud.) | Build it, offer it after the latency check. | step 4 |
| CH-6 | **Off on the cloud**: trading, desktop companion, agent runtime, Hermes, image, portrait; audiobook and dubbing later, once the speech providers are in? | Yes. The agent runtime stays off until its sandbox is reviewed for strangers. | step 3 |
| CH-7 | **Paste a key first**, OpenRouter sign-in later? | Yes. | step 1 |
| CH-8 | **Invite-only registration**, guests off? | Yes, while users are people you know. | step 5 |
| CH-9 | **Password reset** by an operator's one-time link first, email later? | Yes. | step 5 |
| CH-10 | **Account deletion** before registration opens to the public? | Yes. | before opening registration |
| CH-11 | **Shared voices** on the cloud: only designed voices marked castable, none of the owner's or real people's clones? | Yes. | step 3 |
| CH-12 | **The server**: a small Hetzner (or similar) CPU server behind Cloudflare, PostgreSQL on it with daily off-site backups? | Yes; managed PostgreSQL only if backups become a chore. | step 5 |

## 8. Build order

Each step is usable on a local installation before the next, and none changes how the owner's own Omnix works.

| Step | Work | Must prove |
|---|---|---|
| 1 | Workspace secrets (5.1): table, encryption, tenant-aware `load_secrets`, the settings page, no-tenant refusal | Two workspaces, two keys, each call on its own; no server fallback on the cloud profile. **Built** (8dab651d9e, 7bcffa28a7): the table, the sealing, the gate, the start-up refusals, the key check on the settings page; the background paths carry their workspace (section 10) |
| 2 | OpenRouter chat by model (5.2): capabilities from the model list, tools and schema, data collection, limits; the RPG's routes and its model gates on the default model | The probe's results through Omnix itself; the RPG gates' bands. **Built** (8cf491a08a, 7bcffa28a7); the RPG's gates on the default model are left (section 10) |
| 3 | The cloud profile and voices apart (5.4, 5.5), the database role (5.6) | Start-up refusals; nothing closed is reachable; the voice library separated. **Built** (5c847baa64) |
| 4 | Speech (5.3): TTS and STT providers; live calls with the page's own turn ends | Latency on the cloud; a live call end to end. **Built** (2c9bbcd158); measured from here, the server's latency is left |
| 5 | The deployment (section 4), accounts for strangers (5.7) | The two-account test on the real server; a restore from backup. **Built**: `docker-compose.cloud.yml`, `docs/operations/CLOUD_DEPLOYMENT.md`, the operator's CLI, password reset, account deletion; the real server is left |

The two-account test is written in step 1 and grows with each step; the cloud is not opened to anyone until it
passes on the server.

## 9. Out of scope

- GPU services on the cloud (local TTS, STT, image, the talking portrait).
- Billing: users pay OpenRouter directly; Omnix charges nothing and meters nothing.
- Several gateway replicas (ADR-0012 covers it when needed); one server first.
- Sharing between accounts (a shared world, a shared character): everything is private until a later plan.
- Trading for other users.

## 10. As built (2026-12-17)

Branch `cloud-hosting`, worktree `F:/LLM/omnix-cloud`; how to run it: `docs/operations/CLOUD_DEPLOYMENT.md`.

**Measured from the owner's machine** with the owner's key (2026-12-17): TTS first audio 0.85 s through Omnix with a
cloned designed voice (Brother Static), 0.70 s to render 3.95 s of speech; OpenRouter's PCM is 44.1 kHz 16-bit mono,
first bytes in 0.24 to 0.78 s. STT 0.47 s for a short clip, word for word. A typed chat turn through Omnix's own
gateway (the production app on the cloud profile, served over HTTP on this machine, a runtime database role, the
account's own sealed key and data collection allowed): first words 1.61 s median over five turns (0.95 to 2.47 s),
the whole reply 6.4 s median (1.6 to 12.4 s, replies of 200 to 1,800 characters) on
`nvidia/nemotron-3-ultra-550b-a55b:free`. A live-call turn is these parts in a row: once the page has found the end of
the turn, about 0.5 s to transcribe, about 1.6 s to the reply's first sentence and about 0.85 s to its first audio,
some 3 s before network to the server (today's local median is 8.1 s). That is an estimate from parts; the end-to-end
figure is measured on the server (CH-5).

**Found by running it as a server.** The tests above ran each part alone; booting the production app on the cloud
profile and chatting as a new account found three faults, now fixed with regression tests:

- *No account but the installation's could chat.* The fence that lets a gateway start a foreground chat turn
  required the gateway's runtime node to belong to the job's workspace, and the node is registered as the
  installation's. Every other account's turn was refused ("record-only job cannot enter running state"), and the
  per-workspace recovery would have taken a live turn of theirs for abandoned. A node is a process identity (its
  table holds no workspace data): it is now matched by id and lease alone, in the fence and in recovery; the job row
  stays the caller's by row-level security (`execution_repositories.py`, `job_repository.py`;
  `test_chat_execution_ownership_integration.py`).
- *A streamed reply ran without its account.* The thread that produces a streamed reply
  (`live_chat_async_sse_bridge.py`) did not carry the request's context, so on a server it ran as the installation's
  workspace. It now runs as the request (`test_cloud_separation.py`).
- *World Forge would not have run for anyone.* The in-process world-generation and map-materialization pools claim
  jobs through their tenant; started from a request without its context they ran as the installation's workspace and
  never saw an account's jobs, and one shared pool would have served only the first account to start it. There is
  now one pool per workspace, run as that workspace, and World Forge's topic and batch calls carry the caller's
  context too, as do the camera glances (`test_cloud_separation.py`).

**Background work keeps its workspace.** Work handed to another thread copies the caller's context, so it reads its
own workspace's rows and spends its own key: the chat dispatcher's turns (its worker threads ran each queued turn
without the tenant of the request that queued it, so what the turn read through the request's tenant, its job,
settings and key, resolved to the installation's workspace), the live-call speculation and call actions, the live
TTS producers, research jobs and page extraction, and the memory readers. Anything else that runs without a tenant
finds no key and fails closed: it never uses another account's.

**Proved** (unit, and PostgreSQL on a scratch database): `tests/security/test_cloud_profile.py`,
`test_workspace_secrets.py`, `test_cloud_separation.py`; `tests/unit/providers/test_openrouter_cloud.py`,
`test_openrouter_speech.py`; `tests/voice/test_cloud_live_stt.py`; `tests/persistence/test_cloud_accounts_integration.py`
(two accounts through the gateway on the cloud profile, each with only its own key and the server's key never
read; reset links; the operator role; invites; deleting an account removes its rows, blobs and voices and nothing of
another's; and a second two-account test over the apps: Alice makes a chat, a character with a memory, a story and a
job, and Bob's lists hold none of them, each of her ids answers him 404, and he can neither add to nor forget her
character's memory); `tests/chat/test_chat_execution_capacity.py` (a queued turn runs as its own tenant). Character
ids are unique across the server and were taken from the name, so a second "Maya" or a chosen id told one account
another's character names (a 409 "character already exists: maya"); on the cloud every such id is now made unique.

**The RPG on the default chat model (CH-4): not passed.** The intent eval (`scripts/rpg_intent_eval.py --provider route`
with `OMNIX_RPG_GATE_PROVIDER=openrouter`, the first 100 held-out items, all scenes reached, no rate limit or failed
call; 110 requests) on `nvidia/nemotron-3-ultra-550b-a55b:free`: the action family right 46 of 100 (Wilson 0.37 to
0.56) against Haiku low's 82% on the full set (0.80 to 0.84); the target 36 of 77; no false state change (0 of 68),
but 14 of 32 changes missed; 7.5 s a turn at the median against Haiku's 3.1 s. Most misses read as a free action. The
RPG therefore ships **off** on the cloud (`rpg` in the compose file's `OMNIX_FEATURES_DISABLED`); it comes back when a
chat model passes, which an account would then be told to choose. Chat, memory, research and the other apps are not
held by this gate.

**A restore, rehearsed** on scratch databases with the documented procedure (`pg_dump --format=custom` in the
PostgreSQL container, `pg_restore` into a disposable database): 6 s for this volume; `python -m app.persistence
verify` healthy with no pending migration or drift; the main tables' row counts equal; all 37 accounts in it signed
in on the restored copy (6 with the password their reset tests set).

**Process caches** (5.6), reviewed entry by entry for every app the cloud offers (the closed features excluded):
none answers one workspace with another's data. They fall into five kinds.

- *Keyed by workspace*: the memory settings, the live prompt's identity and voice-speaker caches, the RPG's lore
  pins, drawn grids and kept interiors, and (changed in this review) the memory initiative's "last surfaced" times,
  whose System Assistant owner id is the same in every account, so one account's surfacing cooled down another's.
- *Keyed by a hash of the content or the key*: the provider cache, the RPG's drawn maps and its world integration,
  the scene lore.
- *Keyed by an id only its owner holds*: chat sessions and messages, live speculations and handshakes, speculative
  TTS, prewarm marks, the screen frames, story and timeline, the call's paralinguistic state, the RPG's turn order,
  foreground submissions and local maps. These ids are random UUIDs, and each cache is filled and read inside a
  request or call already authorised for that session.
- *Read after a scoped read*: job events, the companion context (session plus the approved memory's signature),
  temporal preloads (profile, workspace, session and owner).
- *Shared on purpose, public data only*: the research search and extraction cache (web results) and the model
  catalog's context windows (OpenRouter's public model list).

The file-backed stores' `_STATES` (chat, characters, memory) key on the database path. On the cloud the
PostgreSQL repositories are the authority, so these stores are not used there.

**Keys after a rotation**: `operator_cli reseal-keys` seals every stored key with the current `OMNIX_SECRET_KEY`;
once it reports no unreadable row, the old key leaves `OMNIX_SECRET_KEYS_PREVIOUS`.

**Left for the owner** (needs the server, the owner's key or a model run):

- Rent the server and run it (CH-12), behind Cloudflare Access until the rest passes. The image's arm64 build if the
  server is ARM (Oracle's free tier, Hetzner's CAX).
- The two-account test on the real server, over every app (section 6), including SSE and the live-call sockets (run
  here through the gateway, as above; the RPG's own is `test_rpg_tenant_isolation_integration.py`).
- A restore from a real backup into a disposable database (rehearsed here on scratch databases, as above).
- A chat model for the RPG (CH-4): Nemotron free did not pass (above), so the RPG is off on the cloud. Try other
  OpenRouter models with the intent eval (the full gate is about 1,600 requests, over a free key's 1,000 a day), and
  decide whether the RPG is offered with a paid model the account chooses. (World generation's pools are one per
  workspace; one server-wide set of slots keeps all of them together within the strictest limit any pool brings,
  review round 3, and gives a freed slot to whoever has waited longest, so one account's long queue never holds the
  server while another's job waits, review round 4; `test_cloud_separation.py`. Round 4 also had a character id
  whose random suffix lands on another account's id retried with a fresh one, never shown as a 409.)
- A live call end to end on the server and its latency (CH-5).
- Not offered on the cloud until built: voice design (a local engine), image and portrait, audiobook and dubbing
  (CH-6), and the generic secret store's features (assistant-tool sign-ins, world sharing), which fail closed until
  they move to `omnix_workspace_secrets`.
