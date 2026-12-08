# Omnix RPG Production Roadmap

**Revision 5, 2026-10-23. Status: approved by independent review (four passes) and by the owner (§7); in implementation, see §11.** This plan takes the RPG from where the 2026-10-23 evaluation found it to
production quality: every scorecard area at **Strong** or better, measured by the gates in §6. Work packages are
`RQ-<phase>.<n>`. Review history is in §10.

## Contents

1. Goal
2. Scorecard: baseline and targets
3. Facts the plan rests on
4. Target architecture
5. Phases and work packages
6. Gate set
7. Owner questions
8. Risks
9. Out of scope
10. Review log

## 1. Goal

A player picks any launch-ready world (a bundled one, a community one, or one they made), starts a campaign and plays
it for 200 turns or three hours without meeting a state bug: what the screen says happened is what the saved game
records. Common turns show their first words within about two seconds, and grid moves feel immediate. The world
changes while they play and while they are away, in ways they can notice and affect. Fights, trade, quests and
progression have stakes and choices. The play screen is made for a player, not a developer. Saved campaigns survive
every upgrade, on the operator's database and on desktop installs.

Underneath, every state change is a turn through one typed pipeline: a typed command, a button, a map action, a
tactical move, an idle catch-up. Rules decide what happens, including what a character says they offer, and resolve it
into typed state changes. One reducer applies them and the world ticks. The turn commits once, marking its narration
pending, and the narrator then phrases the committed outcome into an immutable narrative response. A new mechanic is added by
adding one resolver, and cannot silently undo another.

What does not change:
- the seven bounded contexts and AL017;
- the persistence model: snapshots, per-turn JSON patches, state hashes, upcasters and retention;
- an atomic turn commit; it now records the narration as pending, and the immutable narrative response is written
  once the narration is final;
- seeded dice and durable jobs;
- the generated web contract;
- the rule that the model proposes and deterministic Omnix code decides.

## 2. Scorecard: baseline and targets

Grades:
- **Weak:** known defects in normal play.
- **Fair:** works on the tested path.
- **Strong:** meets every measurable target below, gated.
- **Excellent:** Strong, plus the stretch target.

**Turn path** means the module list RQ-0.7 records: the modules the playthrough suite executes inside a turn. It is
stored in `resources/architecture/layers.toml` as `[rpg_turn_path]` and refreshed when a phase closes. Baselines
marked † are hand counts from the evaluation; RQ-0.1 replaces them with the scorecard script's output, which
publishes its exact patterns.

| # | Area | Baseline (2026-10-23) | Strong target (gate) | Stretch (Excellent) |
|---|------|-----------------------|----------------------|---------------------|
| A1 | Architecture between contexts | Strong: AL017 = 0 | AL017 = 0, and the count of cross-context imports that bypass a `contracts` module is ratcheted (it may only shrink; baseline from RQ-0.1) | Contract-only imports enforced for all contexts |
| A2 | Architecture inside the turn | **Weak.** Untyped state: 132 `simulation_state` and 144 `runtime_state` keys read by string†. Three live nested `apply_turn` layers over 13 inner stages. 34 save call sites in 22 modules†. The turn result is copied to four nesting levels. Seven state-changing entry points sit outside the turn pipeline (§3). | Every state-changing entry point is a turn kind through one pipeline (§4.1). Typed campaign state for every section the turn path touches. Lint, baseline 0: one save per turn, and state mutation only in the reducer. `TurnOutcome` is the only turn result. No string-key state reads in the turn path (lint, baseline 0). | All state sections typed, including genesis-owned ones |
| A3 | Mechanic ownership | **Weak.** Three combat paths (combat runtime, the session's older engine, tactical attack). Two inventories. A starter-town merchant fallback. Two NPC routine systems. | One owner module per mechanic (§4.3), checked by a registry test | — |
| A4 | Content in code | **Weak.** Starter-town names in engine code: "Bran" 158 hits in 46 files†; Rusty Flagon in 29 modules | Zero world-specific names in `rules`, `world`, `session`, `narration` outside test fixtures (lint); the starter town and demo are bundled worlds | — |
| P1 | Persistence and recovery | Strong | Keep, and add: a crash-mid-turn test (RQ-8.5); document-version and pinned columns, with the upcast as its own revision (RQ-1.1); every operator and desktop campaign upgraded with a pinned pre-upgrade snapshot; newer documents refused (RQ-1.7) | Campaign export and import (RQ-8.6) |
| M1 | Mechanics correctness | **Fair.** All fixed in the last two days from live play; no published-world playthrough test | Playthrough suite (RQ-0.3) passes 100% on three worlds; published-world golden (RQ-0.2) matches | Model-driven autoplay finds no state defect in 3 × 500 turns |
| M2 | Intent understanding | **Weak.** 83 word lists† in turn-path packages; substring defects ("useful", "forest", "white") | On the frozen held-out set (RQ-0.4: 1,200 inputs, at least 800 not stateful and at least 700 with a target entity), Wilson 95% bounds: action family lower ≥ 0.95, target entity lower ≥ 0.95, false stateful upper ≤ 1.0% | Lower bounds ≥ 0.97; no false stateful action among ≥ 800 (upper bound ≤ 0.5%) |
| G1 | Gameplay depth | **Weak.** A lost fight costs a tenth of max HP and ends the fight. Quests advance only by reaching places. No undo or save points. | RQ-5.1–5.4 and RQ-5.7 built per their approved design notes, each with playthrough scenarios. The balance simulation stays inside its bands. Owner playtest rubric (RQ-5.0) averages ≥ 4/5 on stakes, choice and progression. | RQ-5.5 and RQ-5.6 too; rubric ≥ 4.5/5 |
| W1 | Evolving world | **Weak.** Published-world NPCs have no routine or goal, and the pressure clock is not bootstrapped for published worlds | A scripted 200-turn Aurelia run with idle gaps: every named NPC has a routine; at least one pressure transition per 50 turns; at least one player-visible world event per 20 turns; who is present changes with time of day; returning after idle time lists only real changes; the run replays to identical `state_hash_after` (document, including NPC places and routine cursors) and `maps_hash_after` (grid cells) | Off-screen region simulation; player actions measurably shift pressures |
| D1 | Determinism | Strong in core. Unseeded `random` in three modules; `uuid4` ids and wall-clock time in the quest, choice and causal-memory models | No unseeded randomness, `uuid4` or wall-clock read reachable from the turn path (AL013 scope covers the turn path); 1,000-turn replay identical | — |
| F1 | Latency (reference model, §7 Q-5) | Look 22 s, arrive 8 s, question about 3 s, fight 9–14 s (Claude CLI, from commit notes) | 20 runs per turn class per provider. Outcome card p95: ≤ 300 ms for tactical moves and attacks, ≤ 1.0 s for other grammar-parsed and structured turns, ≤ 3.0 s for turns that need an intent call. First narration visible p95 ≤ 2.5 s. Complete turn p50 ≤ 6 s, p95 ≤ 10 s. Deterministic turns (status, equip, inventory, wait) ≤ 500 ms complete, with no model call. | Outcome ≤ 0.5 s, first narration ≤ 1.5 s, complete p95 ≤ 7 s |
| F2 | Turn overhead without model time | p95 296 ms at 100 KB, 352 ms at 1 MB (budget 150 ms); 44 SQL statements per turn. Measured at `31ff66f834` over 30 turns | 200 turns per size. Player turns: p95 ≤ 150 ms at 1 MB and at most 20 statements. World-tick turns: p95 ≤ 500 ms for a catch-up of up to 24 in-game hours. Saved state ≤ 1 MB after 1,000 turns. | Player turns p95 ≤ 100 ms |
| F3 | Model calls per turn | 3.4 on 2026-10-15; fewer since, not re-measured | Over the latency harness's turn mix: at least 80% of turns make at most one call, deterministic turns make none, and no turn makes more than two | — |
| U1 | Play screen | **Fair.** The Hermes job panel always renders. Two stubbed Hermes panels still run their queries. Job-queue wording. Turns, drafts, sessions and the map are polled. | Player-first layout with developer panels behind Developer mode (RQ-7.1). Outcome card before narration. SSE turn stream. One campaign-creation flow. axe: 0 serious or critical. At 360 × 740 px, no horizontal scroll and every core task (RQ-7.7) completes in Playwright. Keyboard-only play. The owner completes every core task without help. | — |
| U2 | Web code health | **Fair.** `rpgUiState.ts` 1,324 lines, `RpgLoadoutTabs.tsx` 1,196, `RpgWorkspace.tsx` 959, `RpgActionComposer.tsx` 734; 48 CSS files with layered "Design"/"Polish" sheets | No RPG web source file over 600 lines (the generated contract excepted); one stylesheet per component; play-screen screenshots in light and dark at 360, 768 and 1,440 px | — |
| N1 | Narration quality (new) | Not measured for published worlds; a dialogue benchmark exists for the starter town | Eval over 900 narrated turns, 300 per world, at least 600 with a speaker (RQ-0.6). Wilson bounds: state contradictions upper ≤ 2.0%; correct speaker lower ≥ 0.985; grounded in canon lower ≥ 0.93 (judge calibrated, RQ-0.6). Near-duplicate rate ≤ 5%. | Contradictions upper ≤ 1.3% |
| S1 | Trust and safety (new) | Bundles are size-limited and hash-checked; SVG assets are accepted; world text reaches prompts unlabelled | World text delimited as untrusted data in prompts, with an injection corpus that changes no state and leaks no private canon (RQ-8.1). Bundle SVGs sanitized or rasterized, and asset routes served with a restrictive CSP (RQ-8.7). Per-user model budget (RQ-8.2). Tenant-isolation tests (RQ-8.3). A retention policy (RQ-8.10). | — |
| O1 | Operability (new) | Per-turn traces and degraded-stage logs exist | Over the playthrough suite and autoplay runs: turn failure ≤ 0.5%, and the degraded-stage rate reported. Operations shows latency per turn class, failures and model cost per turn from live use (RQ-8.4). Provider outage and timeout behaviour defined and tested (RQ-8.8). A crash mid-turn leaves no partial turn (RQ-8.5). | Alerts on the error budget |
| T1 | Tests as a safety net | Python: 1,330 pass, 4 skip, and 8 fail instead of skipping without a database URL. Web: 258 pass. Live play found every recent bug. | Every harness in §6 exists and is in the gate set, run locally before each phase closes | — |

## 3. Facts the plan rests on

Checked against `rpg-evolve` at `ce84e4787e` on 2026-10-23, and by two independent review passes (§10).

**Size.**
- `src/app/apps/rpg` is 270,526 lines in 1,109 Python files: genesis 74,200, session 58,212, narration 50,724,
  world 32,788, rules 27,429, edge 15,503, foundation 11,223.
- The web feature is about 21,000 hand-written TypeScript lines, plus `api/generated.ts` (14,066) and 11,924 CSS
  lines in 48 files.
- RPG tests: 289 Python files (45,343 lines) and 70 web test files.
- RPG migrations live in `src/app/apps/rpg/migrations` (latest 0159).

**The interactive turn today.** The outer pipeline is `session/pipeline.py`: `fast_visible_dialogue → resolve →
fast_combat_result → dialogue_quality → visible_response → player_agency → interaction_commit →
interaction_lifecycle`. Under PostgreSQL, saves are deferred to the commit stage. Inside `resolve`:

1. `interactive_first_call_runtime._apply_turn_core` chooses among four paths: a safe dialogue fallback, a service
   match, the first-call action and semantic advisories, or the stateful runtime.
2. `turn_response_composition.apply_turn` binds the seed and clock, then canonicalizes the publication, persists
   "soft truth" and advances the causal runtime.
3. `player_turn_execution.apply_turn` (967 lines) counts the turn, handles companion acceptance and other early
   returns, and calls `_apply_turn_authoritative`. Of the early returns, two save through
   `_sync_session_simulation_state_for_early_return` (`:314`, `:705`) and one calls `save_session` directly (`:607`).
4. `turn_authoritative_guards` patches semantic direct responses and service postconditions around
   `turn_apply._apply_turn_authoritative_base`.
5. That runs 13 stages (`_TURN_APPLY_STAGES`), three of them mechanical `_continued_1` splits.

`turn_authoritative_guards.apply_turn` (`:687`) has no caller; only its helpers are used. Every stage loads the
turn-start session, so a change made outside the authoritative stage is lost unless that stage applies it again. That
is the root of most of the 2026-10-22/23 fixes.

**Commit and narration storage.**
- **Atomic commit.** `session/persistence/rpg_turn_service.persist_foreground_turn` atomically commits the campaign,
  turn, interaction, canon, job, submission and the canonical narrative response (`_canonical_narrative_response`,
  `:53`). This is checked by `src/tests/persistence/test_rpg_narrative_atomic_turn_integration.py`.
- **Concurrency.** Optimistic concurrency on the campaign revision is in `foundation/persistence/rpg_repository.py`.
- **Deferred narration.** `session/narration_jobs.py:153` writes the finished narration into
  `runtime_state.narration_artifacts` and calls `save_runtime_session`. Outside a turn, that save advances the
  revision without a turn row (`session/persistence/session_records.py:121-142`).
- **Who reads the artifacts.** Today the narrator's continuity builder reads `runtime_state.narration_artifacts`
  (`_build_recent_narration_continuity`, `session/semantic_state_changes.py:768`). Writers include
  `semantic_response_projection.py:402-428`, `companion_turn_runtime.py:487-499` and `turn_bound_narration.py`. The
  web client does not read it.
- **Narration tables:**
  - `omnix_rpg_narrative_responses` (RPG migration 0020): immutable canonical responses, `content_hash` and
    `canonical_jsonb` `NOT NULL`, one row per `(workspace_id, campaign_id, turn_id)`.
  - `omnix_rpg_narrative_deliveries` (0022): mutable delivery cursors for those responses.
  - `omnix_rpg_narration_events` (platform migration 0104): a transport table with a retention policy, a 64 KB
    payload cap and no `workspace_id`.
- **Locks.** `persist_foreground_turn` locks the submission row `FOR UPDATE`; `commit_turn` locks the campaign row.
  Both locks are taken at commit time only. The PostgreSQL `lock_timeout` is 5 s (`persistence/config.py:28`).
- **Hermes** runs its turns with `narration_mode: "blocking"` (`canonical_submitter.py:37`).
- **Map positions.** Grid positions live in `omnix_rpg_campaign_map_instances.snapshot_jsonb` (RPG migration 0023),
  outside the campaign document. NPC spatial goals move NPCs by cell (`move_to_cell`).

**Turn rows and snapshots.**
- **Turn rows.** A turn row's `schema_version` holds the session's `save_version` (default `"rpg-session-v1"`,
  `session_records.py:77`), or `"tactical-spatial-v1"` for tactical commands. It does not hold the campaign document
  version.
- **Snapshots** are unique per `(campaign_id, revision)` (RPG migration 0006, line 73). They are taken every 20
  revisions (`OMNIX_RPG_SNAPSHOT_EVERY`, `rpg_turn_service.py:18`). Retention keeps the newest 20 and every 100th
  revision (`declarations.py:33-59`).
- **Revisions without patches.** Out-of-turn saves produce revisions without a patch.

**Other state-changing entry points** (not through the interactive pipeline):

| Entry point | Where | Writes and concurrency |
|-------------|-------|------------------------|
| `POST /api/rpg/map-instances/{id}/tactical/move`, `/tactical/attack` | `world/tactical_spatial_service.py` | Commits a campaign revision and map events itself (`work.rpg.commit_turn`, `:92`). Needs both `expected_campaign_revision` and `expected_map_state_revision` (`:155-168`). Answers synchronously with its own idempotent response. |
| `POST /api/rpg/sessions/{id}/loadout-action` | `session/loadout.py` | Equipment |
| `POST /api/rpg/sessions/{id}/maps/{map}/map-actions` | `world/map_actions.py` | Map state |
| `POST /api/rpg/campaigns/{id}/spatial-ticks` | `world/npc_spatial_campaign_runtime.py` | Locks the campaign; its token is `expected_world_tick` (`:650`). Writes `omnix_rpg_campaign_spatial_clocks`, `omnix_rpg_npc_spatial_goals`, `_routines`, `_transitions` and `_tick_runs` (RPG migration 0027). None of these rows is in the hashed document. |
| `POST /api/rpg/sessions/{id}/continue` | session routes | Session state |
| Hermes direct turns | `edge/hermes/canonical_submitter.py:29` | Calls `interactive_first_call_runtime.apply_turn` with `session_override`, not a job keyed by `submission_id` |
| Idle and ambient ticks | `session/idle_narration_delivery.py:219,280`, `ambient_tick_runtime.py` | `save_runtime_session` |

RQ-0.8 completes this inventory over every mutating RPG route.

**State and versions.**
- **Campaign document:** typed envelope `session/campaign_state.py`, `CURRENT_SCHEMA_VERSION = 5`.
- **Save package:** its own format, `foundation/persistence/save_schema.py`, `CURRENT_RPG_SCHEMA_VERSION = 7`.
- **Newer documents:** `upcast_if_outdated` returns a document at or above the current version as stored, so older
  code silently misreads a newer document.
- **Sections are untyped mappings.** 132 `simulation_state` and 144 `runtime_state` keys are read by string†. Across
  the package there are 5,384 `dict[str, Any]`, 1,450 `deepcopy(` and 439 `except Exception`.
- **Replicated results.** The companion-acceptance path copies one result into `result`, `result.result`,
  `turn_contract` and `resolved_result` (`player_turn_execution.py:150-330`).
- **Two inventories.** Inventory lives in the character sheet and in the simulation (`player_state.inventory_state`),
  reconciled on save.
- **Where campaigns live.** 52 campaigns were on the operator database at envelope version 5 on 2026-10-14.
  Desktop v0.1.0 (2026-10-23) ships with an updater and has no guard against newer documents.
- **Tenancy.** RPG tables carry `workspace_id` and `owner_user_id`; row-level security is platform-wide (migration
  0106).

**Mechanics.**
- **Combat** runs on three paths:
  - `rules/combat/runtime*` (world-bestiary fights, blow by blow);
  - the session's older engine (`session/combat_action_runtime.py`, `special_combat_turns.py`, `item_combat*`):
    abilities, stabilize, revive, reposition and companion commands;
  - tactical attack, through `tactical_spatial_service`.
- **Defeat:** a lost fight sets HP to `max_hp // 10` and ends the fight (`runtime_attacks.py:319-323`).
- **Dice:** SHA-256 seeded (`rules/combat/rolls.py`).
- **Undo:** there is no undo or save-slot code outside the replay adapter.

**Published worlds at launch.** `genesis/worlds/published_world_setup.py` builds a per-session world model:
- places, exits and routes from canon;
- NPC homes guessed from text by word stems (`_npc_homes`);
- services from role keywords (`_role_services`);
- prices from canon text by keyword, with defaults (`_typical_price`);
- shop offers, including a built-in `healing_potion`.

**Evolving world.**
- **Pressure clock.** `world/causal_runtime.py` is a monotonic, hashed, replayable pressure clock, advanced per turn.
  It is bootstrapped from `campaign_bible.manifest.causal_runtime_bootstrap`, whose only writer is the campaign World
  Forge (`genesis/forge/world_forge_pipeline.py:76`). The published-world launch does not write it.
- **Two NPC routine systems:**
  - the NPC spatial runtime (migration 0027 tables, `/spatial-ticks`, its own clock);
  - in-state defaults: `DEFAULT_NPC_GOALS` covers `npc:Bran` and `npc:Mira`; `DEFAULT_NPC_SCHEDULES` covers
    `npc:Bran`, `npc:Mira`, `npc:Merchant` and `npc:GuardCaptain`.
- **Unseeded randomness:** `narration/narrative/event_injector.py`, `narration/cognitive/emotion_modifier.py:99`,
  `edge/agent/agent_scheduler.py:91,109`.
- **`uuid4` and wall-clock time:** `rules/quest/quest_models.py:27,117`, `rules/quest/quest_arc_engine.py:45`,
  `rules/choice/choice_models.py:39,93,98`, `world/memory/causal_memory.py:133`.
- **Reachability.** The static report finds 0 unreachable RPG modules, but it does not show which modules a turn
  executes.

**Narration safeguards that exist.**
- `narration/narrative_engine/` holds claim inference and support validation (`claims.py`), validation, a publisher
  guard, and authority checks.
- A narrative-response stream route exists, keyed by response id (`GET /api/rpg/narrative-responses/{id}/stream`).
  The web client does not use it.

**Starter content in code.**
- "Rusty Flagon"/`rusty_flagon` appears in 29 modules, including `rules/location_registry.py`, `world/locations/*`,
  `world/travel_graph.py`, `rules/party/companion_*`, `session/new_game.py` and `session/environment.py`.
- The demo preset is `demo_glimmerdeep_pass_lvl14`.
- `edge/dialogue_quality_benchmark.py` is built on Bran.

**Intent.**
- Two model advisories, `session/action_intelligence.py` and `session/semantic_action_intelligence.py`. They are
  skipped for commands the game resolves itself (bb83af47aa).
- About 83 word-list constants† across session, rules, world and narration.

**Performance.**
- **Overhead without model time.** `docs/measurements/rpg-turn-overhead-2026-10-15.json`, from
  `src/tests/rehearsal/rpg/turn_overhead.py` (30 turns, revision `31ff66f834`):
  - p95 296 ms at 100 KB of state and 352 ms at 1 MB, against a 150 ms budget;
  - 44 SQL statements per turn;
  - 3.4 model calls per turn.
- **Live**, with Claude Haiku through the Claude CLI (from commit notes): look 22 s, arrival 8 s, a question about
  3 s, a fight turn 9–14 s.

**Web.**
- **Polling.** The client polls the job (1,500 ms), the session (3,000 ms), the turn draft (`TURN_DRAFT_POLL_MS`)
  and the map (`RpgMapSurface.tsx:38`, 2,500 ms).
- **Hermes panels.** `RpgHermesSequenceJobPanel` always renders. `RpgHermesSequenceReviewPanel` and
  `RpgHermesExecutionHistory` return `null`, but their queries still run.
- **Campaign wizard.** `RpgCreateCampaignWizard` renders `RpgCreateCampaignWizardLegacy` for published-world
  launches.
- **Styles** use `@layer features`, with no `!important`.

**Tests and harnesses to build on.**
- **Turn golden:** `src/tests/characterization/test_rpg_production_turn.py`. It runs on PostgreSQL with a scripted
  model keyed by call contract, seed 7, and five starter-town commands.
- **Replay and endurance:** the 50-turn `FakeLLMProvider` replay and the 1,000-turn endurance check (WP-3.3a).
- **Integration tests:** `test_foreground_turn_transaction_integration.py`,
  `test_rpg_narrative_atomic_turn_integration.py`, `src/tests/unit/test_rpg_turn_foreground_job.py` and
  `src/tests/hermes/`.
- **Quality harnesses:** the `dialogue_quality_benchmark` targets, and the GUI-3 evaluation's Wilson reporting.
- **Scripts:** `scripts/architecture_metrics.py`, `reachability_report.py`, `check_rpg_file_lines.py` (1,200-line
  budget) and `rpg_interactive_live_smoke.py`.
- **Desktop:** the desktop real-model gate (`realmodels.spec.ts`).
- **Known noise:** eight session route tests fail instead of skipping when `OMNIX_DATABASE_URL` is unset.

## 4. Target architecture

### 4.1 One turn pipeline

Every state-changing request is a **turn** of one of these kinds:

| Kind | Covers |
|------|--------|
| `player_text` | the composer |
| `structured_action` | loadout, map actions, tactical move and attack, practice, quick actions, Hermes commands, rewind |
| `world_tick` | idle resume, ambient tick, spatial tick, continue |
| `system` | schema upcast, and nothing else |

Read-only routes stay as they are.

```
TurnRequest(kind, session_id, submission_id, based_on_revision, text | action | elapsed_time)
  0. accept      the submission takes its place in the campaign's submission queue (below)
  1. load        CampaignState (typed), once, at the latest committed revision;
                 fold in the proposals of turns whose narration is final, and record which (below)
  2. interpret   player_text only: text -> IntentCandidate[] (grammar first; one model call if needed)
  3. plan        -> PlannedAction, validated against the world model; for dialogue, a DialoguePlan (below);
                 may end the turn with a question
  4. resolve     PlannedAction -> StateChange[] (the owning mechanic's resolver; pure)
  5. apply       reducer(state, changes) -> state' (the only mutation; emits the JSON Patch)
  6. world tick  state' + in-game time elapsed -> StateChange[] (routines, pressures, events; seeded; reducer)
  7. commit      at the head of the queue, under a short campaign row lock: re-check the revision (re-run steps 3-6
                 against the new state if it moved), then one unit of work; emits `committed`, then `outcome`
  8. narrate     TurnOutcome (+ DialoguePlan) -> narration, streamed as `narration.delta`
  9. verify      narration vs TurnOutcome (narrative_engine claim checks); on failure, the fallback line
 10. finalize    insert the immutable narrative response(s); mark the delivery final (no campaign save, no revision)
 11. follow-ups  durable jobs: scene lore, images
```

**The submission queue.**
- **Order.** Each campaign has a FIFO of submissions. On acceptance, a submission row gets the next per-campaign
  sequence number, and turns commit in that order.
- **Locks.** Only step 7 takes a lock: the campaign row, for the unit of work alone. Its target is ≤ 100 ms, well
  inside the 5 s `lock_timeout`. Interpretation and planning, including any intent model call, run outside every
  lock, against the latest committed state.
- **Re-checking at commit.** At commit, if the revision moved since planning, steps 3–6 re-run against the new
  state. They are deterministic and make no model call; the intent candidates are reused. This is how a second tab's
  `player_text` turn "runs against the current state".
- **View-dependent actions.** A `structured_action` whose meaning depends on what the player saw (a grid cell, an
  item slot) carries `expected_revision`. If that is stale, it is refused with the fresh state instead of re-planned
  (RQ-8.9).
- **One token.** The campaign revision is the only concurrency token. The map's `map_state_revision` and the spatial
  `world_tick` become counters derived inside the campaign's commit.

**Where it runs.**
- **In the request:** steps 0–7, when no model call is needed before the commit and nothing is queued ahead of the
  submission. That covers structured actions, grammar-parsed commands and world ticks, so tactical moves answer at
  grid speed.
- **In a job:** otherwise, including when an earlier turn is still queued. The request waits up to 2 s for the turn
  to reach the head of the queue, then returns `accepted`, and the turn completes on the stream. A later fast
  submission never overtakes an earlier queued one.
- **Always in a job:** steps 8–10.
- **Idempotency:** either way, the `submission_id` is the idempotency key, under the same submission policy as today's
  turn jobs.

**The unit of work** extends `persist_foreground_turn`. In one transaction it writes:
- the campaign document and its new revision;
- the turn row, with `document_version`, the patch, the ids of the proposals it folded in, `state_hash_after` and
  `maps_hash_after`;
- a consumed marker for each folded-in proposal, unique per proposal id;
- the interaction, and the submission;
- canon changes and queued jobs;
- a delivery row in `omnix_rpg_narrative_deliveries`, with status `pending`;
- map-instance and map-event rows, when the turn moved anyone on a map.

**Maps get their own hash.**
- `state_hash_after` stays the document hash, so the existing chain is unchanged: the next turn's
  `state_hash_before` is this turn's `state_hash_after`, and snapshots verify the document hash they store.
- The RQ-1.1 migration adds `maps_hash_after` to turn rows: the hash of each map-instance snapshot the turn touched,
  in id order.
- Replay rebuilds those map instances from `omnix_rpg_campaign_map_events` and checks both hashes. W1's replay
  therefore covers grid movement as well as place presence.

**Narration is outside the campaign document.**
- **Committed with the turn:** only the `pending` delivery row.
- **Finalizing** (step 10) inserts the immutable canonical response(s) into `omnix_rpg_narrative_responses` and marks
  the delivery `final`. A forward migration changes that table's key to `(workspace_id, campaign_id, turn_id, kind)`,
  so a turn can carry its main narration plus ambient, companion and audit records.
- **Transport only:** `omnix_rpg_narration_events` keeps its role.
- **Reads:** the play screen, the journal and the narrator's continuity builder read narration from the response
  table. For a pending turn they read its `DialoguePlan` and outcome.
- **The move:** RQ-1.1 lists and moves every reader and writer of `runtime_state.narration_artifacts`.
- **The atomic test** (`test_rpg_narrative_atomic_turn_integration.py`) becomes: "the turn commits with a pending
  delivery; finalizing inserts the response without touching the campaign."

**Narration side effects are proposals, not turns.**
- **What they are.** What narration changes today through `_apply_dialogue_state_update_from_narration` (dialogue
  memory that depends on the wording, minor canon) becomes typed proposals stored with the narration response.
- **Folding them in.**
  - The proposal set is chosen **at commit**, inside the step-7 re-check: every unconsumed proposal of an earlier
    turn whose narration is final. Step 1 only reads them, so the plan sees them.
  - They pass through the reducer and the rules that accept or drop them, before the re-run of steps 3–6.
  - The unit of work writes a consumed marker per proposal, unique by proposal id, so two racing turns cannot both
    fold in the same proposal; the loser's commit re-check sees it consumed.
  - The turn row records the ids, and replay applies exactly the recorded set, so the outcome does not depend on job
    timing.
- **Nothing important waits.** What an NPC was *planned* to say is part of the committed `DialoguePlan`, so the next
  turn's plan knows it even while the narration is still streaming. Proposals carry only what the wording added.
- **No collisions.** There is no extra revision to collide with the player's next turn. Proposals from the last turn
  before the player quits fold into the next session's first turn.

**Dialogue: rules decide, the model phrases.**
- **The plan.** For a question or a conversation, step 3 builds a `DialoguePlan` from the NPC's knowledge state,
  offers, quest hooks, prices and relationship. It sets what the NPC may reveal or offer this turn, and their stance.
- **Before the commit.** What the plan makes real becomes changes before the commit: `OfferPresented`,
  `QuestOffered`, `ClueRevealed`, `KnowledgeShared`, `RelationshipChanged`.
- **The line.** The narrator writes the NPC's line from the plan, and verification checks it against the plan and
  the outcome.
- **Fallback.** The fallback line is built from the plan with the NPC's authored voice lines, for example: "Brindle
  taps the price board: three silver for a healing potion." If the plan has nothing to say, it is a neutral beat
  ("Brindle shrugs.").
- **Speed.** A question to someone present stays fast: the grammar, plan and commit take milliseconds, and the line
  streams.

**Invariants**, each enforced by a test or a lint rule:
- **One mutation point.** Only the reducer changes campaign state.
- **One save.** Only the commit step persists campaign state. The listed exemptions are the persistence modules,
  campaign creation, import, adoption and admin routes.
- **One result.** `TurnOutcome` is a frozen model: kind, intent, planned action, applied changes, world events,
  dialogue plan, narration reference, presentation hints and timings. It is serialized once.
- **Narration has no authority.** Narration changes no state directly; its proposals pass through rules on the next
  turn.
- **Deterministic.** The purpose-scoped session RNG, seed-derived ids (UUID5) and the injected clock. The same inputs,
  model answers and recorded proposal sets give the same state hash.
- **Early answers are still turns.** Fast dialogue, clarification and refusals produce a `TurnOutcome` and commit,
  possibly with no changes.

### 4.2 Typed campaign document v6

The campaign document goes from envelope version 5 to **6**. The save package goes from 7 to **8**, which carries a
v6 document. The envelope version governs state layout and replay; the package version governs only the export file.

Sections become pydantic models in `foundation/state/`:

| Section | Holds |
|---------|-------|
| `player` | sheet, stats, HP, skills, equipment |
| `inventory` | one store: stacks, purse, ground items by location |
| `location` | where the player is, discovered places and routes |
| `time` | tick, in-game clock, calendar |
| `party` | companions |
| `combat` | the current fight |
| `quests` | quest progress |
| `survival` | needs |
| `npcs` | runtime only: place and cell, current routine step and goal cursor, relationships, what each NPC has shared, memory references. Authored routines, goals and knowledge stay in the world revision, referenced, not copied. |
| `world` | pressures, factions, events, rumors |
| `economy` | stock, prices, outstanding offers |
| `narrative` | journal pointers and recent beats; narration text lives in the narration tables |
| `meta` | seed, turn index |

Each model has `extensions: dict[str, Any]` for keys not yet typed, so the move lands section by section. A typed view
(`CampaignStateView`) lets untyped code read a v6 document during the transition.

**Storage support.** RQ-1.1 adds a forward migration in `src/app/apps/rpg/migrations`:
- a `document_version` integer on turn rows and snapshots;
- a `pinned` flag on snapshots, which retention never deletes.

**The upcast is its own revision.** At revision R the stored v5 document is pinned as the pre-upgrade backup. The
upcast is a `system` turn at R+1: a turn row with `document_version = 6`, no player input, and a pinned v6 snapshot.
The upcaster:
- merges the two inventories, with the simulation store winning where they disagree;
- moves known keys into their sections and keeps the rest in `extensions`;
- moves narration artifacts into the narration tables;
- binds campaigns with no world reference to the starter or demo bundle (RQ-2.8).

**Replay.**
- Patches replay in their own `document_version`, and hashes are compared only within a version.
- A chain is verified from the nearest snapshot at or before its start.
- Where today's out-of-turn saves left revisions without patches (counted per campaign in RQ-0.9), verification
  restarts at the next snapshot.
- After RQ-1.4 no revision lacks a patch.

**Newer documents are refused.** A document whose `document_version` is newer than the code is refused with a clear
error, instead of being read as stored.

### 4.3 One owner per mechanic

| Mechanic | Owner (resolver) | Absorbs | Deletes or retires |
|----------|------------------|---------|--------------------|
| Combat | `rules/combat/runtime` | abilities, conditions, stabilize, revive, reposition, companion commands, flee, tactical move and attack | `session/combat_action_runtime.py`, `special_combat_turns.py`, `combat_action_reconciliation.py`, `combat_result_reconciliation.py`, the `fast_combat_*` hooks and the `item_combat*` duplicates; `tactical_spatial_service` becomes a `structured_action` producer |
| Inventory and purse | `rules/interactions/inventory` | use, equip (including loadout), drop, pick up, craft, salvage, give | the sheet-side inventory and the `item_*_session` adapters that write both stores |
| Trade and services | `rules/economy/service_resolver` | buy, sell, lodging, meals, repairs, paid information | the starter merchant fallback and stub-rumor canonicalization in `service_living_world` |
| Quests | `rules/quest` | accept, progress, complete, fail, rewards, quest offers | quest progress in `combat_quest_*` and `published_opening_progress` |
| Survival and rest | `rules/economy/survival` + `rules/interactions/survival_action_runtime` | needs tick, rest, eating | the early-return copies of `apply_survival_runtime_tick` |
| Party | `rules/party` | join, leave, commands, loyalty | the copies in `companion_turn_enrichment` |
| Travel and maps | `world/locations/travel` + `world/map_actions` | routes, travel time, arrival, map actions | the starter-town fallbacks in `travel_graph` and `location_registry` |
| NPC routines | `world/npc_spatial_*`, ported to the `npcs` section's cursors | schedules, goals, transitions | the spatial runtime's mutable state tables and clock (retired by migration; history tables stay, bounded) and `DEFAULT_NPC_GOALS` / `DEFAULT_NPC_SCHEDULES` (moved into the starter bundle) |
| Dialogue | `narration/runtime/dialogue_runtime` + `rules/dialogue/plan` | questions, conversations, what an NPC reveals and offers | the duplicate fast and slow dialogue writers |
| Skills and progression | `rules/player` | practice, XP, level-up | the XP projection in `combat_xp_projection` |

A registry test lists each owner and fails when a second module writes the same state section (`src/tests/unit/rpg/test_mechanic_owners.py`, RQ-2.9).

### 4.4 Every campaign plays from a world

The starter town (the Rusty Flagon, its cast and roads) and the Glimmerdeep demo become bundled worlds under
`resources/examples/rpg/world-bundles/`, installed like Aurelia. New-game and demo campaigns launch from them, and
engine code holds no world content.

The world schema gains explicit sections, authored or generated, and validated at release:

- **Economy:** shops, what each provider sells and buys back, prices, stock and restock.
- **Routines:** each named NPC's schedule (place by time of day) and goals.
- **Knowledge:** what each NPC knows and will share, and on what terms; it feeds the `DialoguePlan`.
- **Pressures:** the pressure plan the causal runtime needs.
- **Bestiary and loot:** creatures, behaviours, drops.

The bundle format gets a new version, and older bundles still import. For worlds published before these sections
existed, launch derives them with today's inference (`published_world_setup.py`), and launch readiness reports
"derived, not authored".

### 4.5 Living world

The world tick (step 6) runs with the in-game time the turn took. There is one in-game clock, the `time` section.

The spatial runtime's routine, goal and transition logic is ported to run on the `npcs` section's runtime cursors,
reading authored routines and goals from the world revision. Its mutable state (`_goals`, `_routines` runtime
fields, the clock) moves into the document. Its history (`_transitions`, `_tick_runs`, decisions) stays in its tables,
bounded by a retention policy, and is written in the turn's unit of work. `/spatial-ticks` becomes a `world_tick`
turn. Cell positions stay in the map-instance snapshots, which `maps_hash_after` covers.

- **Routines** move NPCs between places by time of day, and who is present follows.
- **Goals** bias the `DialoguePlan` and offers, and can create events. For example, a smith short of ore raises
  prices and posts a job.
- **Pressures** advance on the causal clock, and player changes feed them: clearing creatures lowers a threat, and
  buying out stock raises scarcity.
- **Events** reach the player as a notice, a rumor at the inn, a line from someone present, or a journal "World"
  entry. A budget per in-game hour limits them, favouring the player's places, quests and companions.
- **Time away** is one `world_tick` turn that runs the tick at region resolution for the elapsed in-game time,
  capped at 24 in-game hours per catch-up. The resume recap lists only changes that happened.

### 4.6 Understanding the player

A command grammar (`rules/intent/grammar.py`) parses unambiguous commands against the world model's entities:
people present, items carried, exits and offers. Examples: "buy the healing potion", "go to Skybridge Pass", "attack
the echo wolf with my dagger".

When the grammar is not confident, one structured model call returns ranked `IntentCandidate` values, which the
planner validates. When two readings remain, the turn asks one question. The word lists are deleted or folded into
the grammar's lexicon, which matches whole words only.

If the provider is down or slow (RQ-8.8):
- only grammar-parsed commands run;
- narration uses the fallback line;
- the play screen says the storyteller is unavailable.

### 4.7 Transport and presentation

The web client subscribes to `GET /api/rpg/sessions/{session_id}/submissions/{submission_id}/stream` (SSE). It is
scoped to the submitting user, like the turn draft, and shares its implementation with the narrative-response stream.

| Event | Sent when |
|-------|-----------|
| `accepted` | the turn is received |
| `committed` | the unit of work has committed |
| `outcome` | after `committed`; the outcome card renders at once |
| `narration.delta` | each streamed chunk of narration |
| `narration.final` | the narrative response is inserted and the delivery is final |
| `error` | the turn failed |

Reconnecting with the submission id resumes the stream, and polling stays as the fallback. The response-id stream
route is kept for its existing consumers or retired in RQ-6.2. The map surface receives map changes from the same
stream instead of polling every 2.5 s.

## 5. Phases and work packages

**Sizes** are upper bounds of focused work: S ≤ 3 days, M ≤ 2 weeks, L ≤ 4 weeks.

**Effort.** At upper bounds the packages sum to about 110 weeks. The assumption is one owner directing AI coding
sessions in two lanes:
- **Lane A:** the turn core and mechanics. RQ-0.2/0.3, then RQ-1 → RQ-2 → RQ-5 → RQ-9, about 60 weeks.
- **Lane B:** harnesses, intent and narration, performance, play screen, living world, trust. RQ-0 (the rest) →
  RQ-3 → RQ-6 → RQ-7 → RQ-4 → RQ-8, about 54 weeks including waits for lane A.

Lane A is the critical path: about 60 weeks, roughly 14 months at upper bounds. At the roughly 60% of upper bound
that recent packages have taken, that is about 9 months.

Each package closes with its tests, the gate set for its phase (§6), and a row in `docs/roadmap/PROGRESS.md`.

**Dependencies:**
- RQ-1 waits for RQ-0.2, RQ-0.3 and RQ-0.9. RQ-1.7 ships in a release before RQ-1.1 writes any v6 document.
- RQ-2 waits for RQ-1.4. Within RQ-2, RQ-2.0 and RQ-2.7 come first.
- RQ-3 waits for RQ-1.3.
- RQ-6 waits for RQ-1.4.
- RQ-7 waits for RQ-1.3.
- RQ-4 waits for RQ-2.0, RQ-2.3 and RQ-2.7.
- RQ-5 waits for the RQ-2 mechanics it extends. RQ-5.2 also waits for RQ-3.1, and RQ-5.4 (pressure-driven side
  quests) for RQ-4.2. Lane A therefore does RQ-5.4 last within RQ-5.
- **Release cadence is on the critical path.** RQ-1.1 cannot write v6 until a release carrying RQ-1.7 has reached
  the operator and the desktop update channel. Plan that release at the start of RQ-1.
- RQ-8 may start after RQ-0, except that RQ-8.3's stream tests wait for RQ-6.2, and RQ-8.5 and RQ-8.9 wait for
  RQ-1.4.

```
lane A: RQ-0.2/0.3 ─> RQ-1 ─> RQ-2 (2.0, 2.7 first) ─────────────> RQ-5 ─────────> RQ-9
                         │           │                                              ^
lane B: RQ-0 rest ───────┴─> RQ-3 ─> RQ-6 ─> RQ-7 ─> RQ-4 (after 2.0, 2.3, 2.7) ─> RQ-8
```

### Phase RQ-0: Baseline and safety net

No behaviour changes. Every later phase is measured against this.

- **RQ-0.1 Scorecard script (S).** `scripts/rpg_scorecard.py` computes the static metrics in §2, with its patterns
  stated in the script:
  - string-key state reads in the turn path;
  - save call sites;
  - `dict[str, Any]`, `deepcopy` and `except Exception`;
  - world-specific names;
  - word lists, `random`, `uuid4` and clock reads;
  - cross-context imports outside `contracts`;
  - file sizes.
  
  It writes `docs/measurements/rpg-scorecard-<date>.json`. The shrink-only metrics become ratchets in
  `architecture_metrics.py`, and the † baselines are replaced.
- **RQ-0.2 Published-world golden (M).** Launch Aurelia from its bundle and play 30 scripted turns:
  - covered: look, talk, ask about a price, buy, sell, drop, pick up, travel, fight, a tactical move, quest accept and
    progress, rest, wait;
  - recorded per turn: applied changes, the session summary and the state hash;
  - prose goes in a separate snapshot that may be re-recorded;
  - the scripted model answers by semantic role (intent, narration, dialogue line, lore) through one adapter, not by
    prompt contract.
- **RQ-0.3 Playthrough suite (M).** Deterministic scenarios with the role-keyed model, asserting state after each
  turn, on Aurelia, Vesper-9 and the starter town:
  - a trade round trip (purse exact);
  - an inventory round trip (drop, leave, return, pick up, stack);
  - fights to victory and to defeat, and fleeing;
  - a tactical move and attack;
  - equipping through loadout;
  - a companion joining, taking a command, and leaving;
  - a quest from offer to reward, including an NPC offering it in conversation;
  - lodging and needs over a night;
  - travel across three places and back;
  - skill practice up to a level;
  - a refused action;
  - a question to someone present;
  - an ambiguous command;
  - idle resume;
  - two tabs submitting at once, including both turns loading while an earlier turn's narration proposal becomes
    final (the proposal is folded in exactly once).
  
  Each bug fixed since 2026-10-20 becomes a scenario.
- **RQ-0.4 Intent corpus (L).** 2,000 labelled player inputs across the three worlds:
  - **split:** an 800-item development set, and a 1,200-item held-out set that is frozen and used only for gates;
  - **held-out mix:** at least 800 not stateful, and at least 700 with a target entity;
  - **labels:** action family, target entity (where there is one), and stateful or not;
  - **contents:** the known traps ("useful", "forest", "white", "current"), typos, multi-step commands and questions;
  - **labelling:** model-assisted, with every label reviewed by a human;
  - **report:** a harness gives each metric with its own denominator and Wilson bounds. Baseline recorded.
- **RQ-0.5 Latency harness (S).** Runs each turn class 20 times per provider: look, arrive, question, buy, fight,
  tactical move, status and wait. It records:
  - outcome visible, first narration visible, and complete turn;
  - model calls;
  - overhead.
  
  It writes `docs/measurements/rpg-latency-<date>.json`. The overhead rehearsal moves to 200 turns per state size,
  and gains a world-tick case: a 24-in-game-hour catch-up.
- **RQ-0.6 Narration eval (M).** 900 narrated turns, 300 per world, at least 600 with a speaker:
  - **deterministic checks:** narration claims against applied changes and the `DialoguePlan` (using
    `narrative_engine/claims.py`), speaker identity, and private canon not leaked;
  - **model-judged rubric:** grounded, continuous, varied. The judge is calibrated on 150 human-labelled items and
    gates only with agreement ≥ 0.90 and Cohen's κ ≥ 0.70;
  - **near-duplicate:** a narration whose word 5-gram Jaccard similarity with any of the previous 10 narrations in the
    same campaign is ≥ 0.6.
  
  The report gives each metric's n and Wilson bounds. Baseline recorded.
- **RQ-0.7 Test hygiene and turn path (S).** The eight session route tests skip without a database URL. Coverage over
  the playthrough suite records the turn path (`[rpg_turn_path]`) and the modules no scenario executes (input to
  RQ-2.10).
- **RQ-0.8 Entry-point inventory (S).** Every mutating RPG route and job, with what it writes and its concurrency.
  Each gets a turn kind (§4.1) or a listed exemption with a reason.
- **RQ-0.9 Replay and size audit (S).** For every operator campaign, dumped to the scratch database:
  - count the revisions without patches;
  - count the chains that do not replay to their stored hashes;
  - measure the document size per section, and project the v6 `npcs` section's size for the largest world (Aurelia),
    to check F2's 1 MB budget before RQ-1.1.
  
  Record the results.

**Exit:** the scorecard, latency, intent, narration and replay baselines are committed under `docs/measurements/`.
The golden and the suite pass on current code; any defects they find are fixed, or recorded as `xfail` scenarios.

### Phase RQ-1: Typed turn core

- **RQ-1.1 Campaign document v6 (L).** The section models, `CampaignStateView`, and the v5 → v6 upcaster as a
  `system` turn. It also adds the `document_version` and `pinned` migration, package format 8, and the narration move
  into the narration tables. That move includes the `(…, turn_id, kind)` key migration and every reader and writer of
  `narration_artifacts` (§3). Every operator campaign on the scratch database must:
  - verify its v5 chains as RQ-0.9 recorded;
  - upcast with a pinned backup and a pinned v6 snapshot;
  - validate;
  - take one v6 turn.
  
  The owner reviews the inventory-merge diffs (§7 Q-2).
- **RQ-1.2 StateChange and reducer (M).** A closed vocabulary of change types, a reducer, and the JSON Patch built
  from the changes. A property test checks that applying the changes, and applying the patch, give the same document.
- **RQ-1.3 TurnOutcome (M).** The turn result model, the route serialization, and the generated web contract and
  client. A single adapter feeds the old payload to Hermes and replay until RQ-1.6.
- **RQ-1.4 Pipeline skeleton (L).** `session/turn/` implements §4.1:
  - the turn kinds;
  - the submission queue and its commit-time re-check;
  - in-request and job execution;
  - the extended unit of work, with pending deliveries, `maps_hash_after` and proposal consumed markers;
  - narration finalization and proposals;
  - the SSE events, backend only.
  
  Look and wait move behind it first, as the proving mechanic. Each mechanic then moves in RQ-2, behind a per-mechanic
  setting (`OMNIX_RPG_TURN_PIPELINE_<MECHANIC>`, for development and the operator only). The setting defaults on once
  its scenarios pass, and is removed one release later.
- **RQ-1.5 Lint (S).** Rules over `[rpg_turn_path]`: state mutation only in the reducer; campaign saves only in the
  commit step and the listed exemptions; no string-key reads of state sections. Baselines start at today's counts and
  reach 0 by the end of RQ-2.
- **RQ-1.6 Hermes and replay on TurnOutcome (M).** The Hermes RPG feature (`edge/hermes`, 44 modules) submits turns
  keyed by `submission_id` and reads `TurnOutcome`; so does the replay adapter. Where Hermes needs blocking narration
  (`narration_mode: "blocking"` today), it waits for `narration.final`, with a timeout that falls back to the
  deterministic line. The RQ-1.3 adapter is deleted, and
  `src/tests/hermes/` stays green.
- **RQ-1.7 Upgrade safety (S, ships first).**
  - Refuse newer documents.
  - Pin the pre-upgrade snapshot.
  - Exempt pinned snapshots from retention.
  - Add a desktop upgrade test: an install with v5 campaigns updates and plays them.
  
  This ships in an operator and desktop release before RQ-1.1 writes any v6 document.

**Exit:** look and wait run on the pipeline; golden and suite green; F2 no worse than baseline.

### Phase RQ-2: Mechanics onto the pipeline, one engine each

Each package moves a mechanic behind the pipeline and consolidates it to its single owner (§4.3) at the same time.
Its scenarios must stay green.

- **RQ-2.0 World schema sections, core (M).** Economy, routines, knowledge, pressures, bestiary and loot (§4.4), in
  the world model and the bundle format, with validation and the inference fallback.
- **RQ-2.1 Travel and maps (M).** Travel, arrival and map actions.
- **RQ-2.2 Dialogue (M).** `DialoguePlan`, dialogue change types, narration proposals and the fallback line; the
  duplicate writers deleted.
- **RQ-2.3 Trade and services (M).** Offers and sell-back rules from the economy section only, with no global
  fallback provider.
- **RQ-2.4 Inventory, loadout and survival (L).** One store; world item catalogs; stacking; ground items; loadout
  actions; survival needs and rest.
- **RQ-2.5 Quests and party (M).** Quest state and offers; companions.
- **RQ-2.6 Combat and tactical (L).** One engine, tactical commands included. The older session engine is deleted,
  and `tactical_spatial_service` uses the campaign revision as its only token.
- **RQ-2.7 World ticks (M).** Idle resume, ambient ticks, `/spatial-ticks` and continue become `world_tick` turns. The
  spatial runtime is ported to the `npcs` section; its state tables are retired by a forward migration after a release.
  This is the only package that moves ticks; RQ-4 builds behaviour on it.
- **RQ-2.8 Starter town and demo as bundles (M).**
  - Extract the Rusty Flagon content (with its NPC goals and schedules) and the Glimmerdeep demo into world bundles
    with RQ-2.0 sections.
  - The upcaster binds old campaigns to them.
  - Delete the literals, and add the A4 lint.
  - Move the `dialogue_quality_benchmark` fixtures to test fixtures.
- **RQ-2.9 Registry test (S).** The owner table in §4.3, as a test.
- **RQ-2.10 Dead and duplicate code (M).** Review the modules no scenario executes (RQ-0.7) with the owner, and delete
  them with their tests, as in R-3.

**Exit:**
- A2, A3 and A4 at target;
- RQ-1.5 lint baselines at 0;
- the old turn chain deleted: the `_TURN_APPLY_STAGES` chain, the nested `apply_turn` layers, the PART39/PART40
  wrappers, and the early-return saves.

### Phase RQ-3: Intent and narration

- **RQ-3.1 Command grammar (M).** §4.6.
- **RQ-3.2 One intent call (M).** Ranked candidates, planner validation and clarification. The word lists are deleted.
- **RQ-3.3 Narration contract (M).** The narrator's input is `TurnOutcome` plus the `DialoguePlan` and scene canon.
  Verification extends `narrative_engine/claims.py`, `validation.py` and `publisher_guard.py`. Each turn makes one
  narration call.
- **RQ-3.4 Untrusted world text (S).** Bundle canon is delimited as data in prompts, and RQ-8.1 tests it.

**Exit:** M2 on the held-out set and N1 at target.

### Phase RQ-4: Living world

- **RQ-4.1 Authoring and generation (M).** The authoring UI for the RQ-2.0 sections, World Forge generation of them,
  and launch readiness ("authored" or "derived").
- **RQ-4.2 Pressure clock everywhere (M).** Published-world launches bootstrap the causal runtime from the pressure
  plan, and the clock advances by in-game time.
- **RQ-4.3 Routines and goals (M).** Routines run for every named NPC, and who is present follows. Goals bias the
  `DialoguePlan` and offers.
- **RQ-4.4 Consequences and surfacing (M).** Player actions emit pressure changes, and events reach the player within
  the surfacing budget.
- **RQ-4.5 Time away (M).** A capped region-resolution catch-up inside the idle `world_tick` turn, and the recap of
  real changes.
- **RQ-4.6 Determinism (S).** Seed `event_injector`, `emotion_modifier` and `agent_scheduler`, or delete them if
  RQ-2.10 shows no turn runs them. Use seed-derived ids and the injected clock for quests, choices and causal memory.
  Widen AL013 to `[rpg_turn_path]`.

**Exit:** W1 and D1 at target.

### Phase RQ-5: Gameplay depth

Each item starts with a one-page design note in `docs/rpg/design/`, approved by the owner, then a resolver and
scenarios.

- **RQ-5.0 Design pack and rubric (S).** The note template, balance bands, and the playtest rubric: stakes, choice,
  progression, living world, clarity and speed, each 1–5 with anchors.
- **RQ-5.1 Stakes (M).** The defeat model (§7 Q-1), persistent injuries and conditions, and fleeing with a cost.
- **RQ-5.2 Checks (M).** d20 + skill against a difficulty for persuade, sneak, climb, pick a lock and recall lore,
  shown to the player. Failure moves the story on.
- **RQ-5.3 Progression (M).** An XP curve and level-up choices, with skills tied to the world. A 500-turn balance
  simulation stays inside the bands.
- **RQ-5.4 Quests (M).** Multi-step quests with branches and failure, quest givers from the world, and side quests
  from active pressures, with seeded ids.
- **RQ-5.5 Economy balance (S, stretch).** Sinks and sources, and prices that move with scarcity.
- **RQ-5.6 Encounters (M, stretch).** Creature behaviours from the bestiary, with negotiation and stealth as
  alternatives to fighting.
- **RQ-5.7 Rewind and save points (S).** Undo the last turn and named save points. A rewind is a `structured_action`
  that restores an earlier revision's document as a new revision.

**Exit:** G1 at target, including the owner playtest.

### Phase RQ-6: Performance

- **RQ-6.1 Call budget (M).** F3, asserted by the latency harness.
- **RQ-6.2 SSE turn stream (M).** The §4.7 route and client, replacing the job, session, draft and map polls. Decide
  whether to keep the response-id stream.
- **RQ-6.3 Outcome first (S).** With RQ-7.2.
- **RQ-6.4 Overhead (M).** One load and one unit of work per turn; typed state removes most deep copies; bounded
  histories; the world-tick budget.
- **RQ-6.5 Prompt budgets and caching (S).** A stable world-canon prefix for providers with prompt caching.

**Exit:** F1, F2 and F3 at target with the reference model.

### Phase RQ-7: Play screen

- **RQ-7.1 Player-first layout (M).** Story and composer at the centre, with rails for the rest. Developer panels sit
  behind Developer mode, the stubbed Hermes panels and their queries are removed, and the wording is for players.
- **RQ-7.2 Outcome card (S).** Shows coin, items, HP, conditions, quest steps, offers and dice.
- **RQ-7.3 Suggestions and clarification (S).** Suggestions as chips, and clarifications as choices.
- **RQ-7.4 One creation flow (M).** World → opening → character → play. `RpgCreateCampaignWizardLegacy` is deleted.
- **RQ-7.5 Structure (L).**
  - Split `rpgUiState.ts`, `RpgLoadoutTabs.tsx`, `RpgWorkspace.tsx` and `RpgActionComposer.tsx`, so no file is over
    600 lines.
  - One stylesheet per component.
  - Playwright screenshots in light and dark at 360, 768 and 1,440 px.
- **RQ-7.6 Accessibility (S).** A live region for narration, keyboard play, axe with 0 serious or critical issues,
  and reduced motion.
- **RQ-7.7 Core tasks (S).** A Playwright suite at 360 × 740 and 1,440 × 900, also used for the owner session. Tasks:
  start a campaign in a bundled world, buy and sell, equip, travel, fight on the grid, take and finish a quest, rest,
  undo a turn, and resume after time away.

**Exit:** U1 and U2 at target; the owner usability session is done.

### Phase RQ-8: Trust and operations

- **RQ-8.1 Injection corpus (S).** World bundles that try to instruct the model change no state, leak no private
  canon, and gain no authority.
- **RQ-8.2 Model budget (S).** Per-user limits on model calls from RPG routes.
- **RQ-8.3 Tenant isolation (S).** Campaigns, drafts, narrative responses and deliveries, and the submission stream are isolated
  between users.
- **RQ-8.4 Operations view (M).** Turn failure rate, degraded-stage rate, latency per turn class and model cost per
  turn, per day.
- **RQ-8.5 Crash mid-turn (S).** Killing the gateway at each pipeline step leaves either the committed turn or none.
  A pending delivery is finished by the retried job, idempotently by `submission_id`.
- **RQ-8.6 Campaign export and import (S, stretch).** In package format 8, with the campaign's narrative responses.
- **RQ-8.7 Bundle assets (S).** SVGs sanitized or rasterized at import, a restrictive CSP on asset routes, and a
  review of the size and entry limits.
- **RQ-8.8 Provider outage (S).** Timeouts per call kind, grammar-only intent, the fallback line and a notice. Tested
  with a failing fake provider.
- **RQ-8.9 Stale view-dependent actions (S).** A stale `structured_action` is refused with the current state and a
  plain message. `player_text` turns from a second tab run against the current state. Both are in the suite.
- **RQ-8.10 Retention and privacy (S).** A long campaign is compacted: turns older than the configured horizon fold
  into a pinned snapshot, then their rows, player text and narration are deleted. Replay starts at that snapshot.
  Deleting a campaign deletes everything. The policy is documented in `docs/OPERATIONS.md`.

**Exit:** S1, O1 and P1 at target.

### Phase RQ-9: Production gate

- **RQ-9.1 Autoplay (M).** A model-driven player plays three worlds for 500 turns each, against the reference model.
  A state auditor checks every turn against the change log, and every defect is fixed with a scenario.
- **RQ-9.2 Owner playtest (S).** Two hours in two worlds, scored on the RQ-5.0 rubric. Every P0/P1 is fixed.
- **RQ-9.3 Documentation (S).** A player guide, a world-author guide (the new schema sections) and operator notes.
- **RQ-9.4 Final scorecard (S).** Every area at Strong or better, recorded in `docs/measurements/`.

## 6. Gate set

Gates run locally before a phase closes; CI is not watched for roadmap work. PostgreSQL tests use the scratch test
database with `OMNIX_TEST_DATABASE_URL` set literally, never the live database. Model-dependent gates (†) run at the
RQ-0 baseline, at the exits of RQ-3, RQ-6 and RQ-9, and when a change touches prompts or intent. Other phases run them
only on request (§7 Q-6).

| Gate | Command or harness | Pass |
|------|--------------------|------|
| Python RPG suites | `.venv/dev-clean/Scripts/python.exe -m pytest src/tests/rpg src/tests/unit/rpg src/tests/unit/test_rpg_turn_foreground_job.py src/tests/characterization src/tests/hermes -n 0` | 0 failures |
| Persistence | `pytest src/tests/persistence/test_foreground_turn_transaction_integration.py src/tests/persistence/test_rpg_narrative_atomic_turn_integration.py`, plus the campaign-state upcaster and retention tests | 0 failures |
| Published-world golden | RQ-0.2 | Matches, or the diff is explained in the commit |
| Playthrough suite | RQ-0.3 | 100% |
| Web RPG tests and build | `npm --prefix web run test -- src/features/rpg`; `npm --prefix web run build` | Pass |
| Architecture | `scripts/architecture_metrics.py` (AL013, AL017, the RQ-1.5 rules, the A1 ratchet); `scripts/check_rpg_file_lines.py` | No ratchet regresses |
| Scorecard | `scripts/rpg_scorecard.py` | The phase's targets |
| Intent corpus † | RQ-0.4, held-out set | M2 (from RQ-3) |
| Narration eval † | RQ-0.6 | N1 (from RQ-3) |
| Latency † | RQ-0.5, reference model | F1 and F3 (from RQ-6) |
| Overhead | `src/tests/rehearsal/rpg/turn_overhead.py`, 200 turns per size, plus the world-tick case | F2 |
| Replay | The 1,000-turn replay and the upcast-boundary replay | Identical hashes within each version |
| Accessibility and core tasks | RQ-7.6 and RQ-7.7 Playwright suites | 0 serious or critical issues; all tasks pass |
| Desktop | `desktop/staging/stage.py app` after `git add`, then the desktop real-model gate playing one turn in a bundled world, and the RQ-1.7 upgrade test | Pass |

Model-dependent gates report Wilson bounds, each metric's n, and the provider's resolved model name.

## 7. Owner decisions

Answered by the owner on 2026-10-23: every proposed answer is accepted, with the changes noted in the last column.

| ID | Question | Decision | Owner note |
|----|----------|----------|------------|
| Q-1 | What does losing a fight mean? | A setback by default: the hero wakes at the last place they rested, hurt, with some coin or an item lost, and time has passed. A per-campaign "hardcore" option makes defeat final. | Accepted. |
| Q-2 | May the v5 → v6 upcast change campaigns where the two inventories disagree? | Yes. The simulation store wins, and the diff list is reviewed before the switch. | Accepted. |
| Q-3 | Do the starter town and demo stay, as bundled worlds? | Yes. | Accepted. |
| Q-4 | May the Hermes RPG panels move behind Developer mode? | Yes. | Accepted. |
| Q-5 | Which model is the latency reference? | Claude Haiku through the Anthropic API for the gate, with the Claude CLI reported alongside. | Accepted. |
| Q-6 | What model spend is acceptable for gates? | Per full run of the model-dependent gates: about 2,000 calls (900 narrations plus 900 judgments, intent calls for the 1,200 held-out inputs the grammar does not parse, and 320 latency turns). Run four times (RQ-0, RQ-3, RQ-6, RQ-9). RQ-9.1 autoplay adds about 3,000 calls once. | Accepted, and a higher budget is approved: spend what proper testing needs. |
| Q-7 | Do community worlds need a content rating before production? | A rating field, shown before adoption; no moderation service. | Accepted. |
| Q-8 | Is the two-lane staffing assumption (§5) right? | Yes. | Two lanes, run as two agents. |
| Q-9 | What retention horizon should RQ-8.10 compaction use? | Compact only campaigns over 5,000 revisions: their turns older than the newest 1,000 fold into a pinned snapshot. Smaller campaigns keep every turn. | Accepted. |
| Q-10 | An escalated pressure stays escalated until the hero pulls a lever in its region, so a long run stops turning (W1). Should the world answer its own pressures? | Yes: after a pressure escalates, the world contains it for a while, then it can stir again, so it keeps turning; the hero's levers still push it as before. | Accepted (2026-10-26). |
| Q-11 | Through the Claude CLI, Haiku thinks 6-14 s before it writes whatever its settings, out of F1's reach. Which reference does the latency gate use? | Claude Sonnet at low effort through the Claude CLI, the Anthropic API not being configured here. | Accepted (2026-10-26). |
| Q-12 | A person's line cannot be streamed while the prompt carries the speaker's secrets (the line is checked only after it is written). | The speaker's secrets are not sent to the model (it cannot say what it never sees); the line streams to the play screen as narration does. | Accepted (2026-10-26). |
| Q-13 | At 1 MB a turn's commit rewrites the whole campaign document (F2). | Store the document in parts, so a turn writes only the sections it changed. | Accepted (2026-10-26). |
| Q-14 | The narrator recites the world's lore near word for word: its claims are held to their evidence's wording (storytelling.md, 3). | Match a claim by its subject, not its wording: a claim about what its evidence is about passes in any words; one naming someone or somewhere its evidence is not about (and does not mention) is refused, as are the rules' facts the evidence does not hold. The check stays; only how a claim is matched changes. | Accepted (2026-12-05). |
| Q-15 | A world gets four drawn map levels (world, region, town, room; `docs/rpg/design/maps.md`). Does opening another level's map move the hero? | No. Browsing any map is free and changes nothing; travel is a turn (the map-travel action); a room's map opens only for a place the hero is in or has visited; clicking a map never moves the hero. | Accepted (2026-12-05). |
| Q-16 | A building's inside is one of nine fixed role plans, so a club is drawn as an inn and every place of a role looks alike (`docs/rpg/design/maps.md`). | A place's inside is designed from its description by the model (Sonnet 5.5, low effort) when it is first drawn (the place loads or is found): its rooms, furniture and any new pieces, drawn in a restricted shape format in the art style's materials. Code checks, lays out and stores it; new pieces are reused across the world; a place without a plan keeps its role's. | Accepted (2026-12-05). A player's redesign of a place (with an optional note) applies to that campaign only, never to the world's shared design (owner, 2026-12-05); the world's author changes the shared design from World Forge's preview (world authoring), and a player's own redesign still stands in their campaign. |
| Q-17 | May the game master generate quests from conversation in authored worlds such as Aurelia and Vesper-9, or only where a world's author allows it (`docs/rpg/design/dynamic-quests.md`)? | Yes, in authored worlds too. | Accepted (owner, 2026-12-05). |
| Q-18 | Does a generated quest that the world's owner approves go into the world for every campaign, or stay in the campaign that made it? | It stays in the campaign that made it, and is never filed for the world's review or published into the world, so each campaign's quests are its own. | Owner, 2026-12-05. |
| Q-19 | What does setting a quest inactive mean? | It leaves the play screen's objective line, the game master stops steering toward it, and it stops counting toward the generated-quest limit, but the world keeps running: deadlines run, the opposition acts, and a step whose conditions hold still counts. | Owner, 2026-12-05. |
| Q-20 | Does abandoning a quest have consequences? | Yes: the giver notices, and their regard drops by the same amount as for a failed quest. Archiving a completed, failed or abandoned quest just tidies the log and has no effect in the world. | Owner, 2026-12-05. |
| Q-21 | May a world's author switch quest generation (Q-17) off for their world? | Yes. It is on by default; the author switches it off in the world editor, the setting is kept in the world's metadata, and each new campaign carries it. | Owner, 2026-12-05. |
| Q-22 | Which model writes a generated quest's story, and at what effort? | The app's default model, through the same connection as the game master's direction call, at its default effort. | Owner, 2026-12-05. |
| Q-23 | Does a conversation lead always produce a quest offer, or only when the player asks for one? | Always, when the lead passes the trigger's checks and limits; the player decides whether to accept it. | Owner, 2026-12-05. |
| Q-24 | Do declining a quest offer, or letting an offer expire, cost the giver's regard? | No: only abandoning a quest the hero took costs regard (Q-20). | Owner, 2026-12-06. |
| Q-25 | A place that trades (a bar, a shop, an inn) has no one to trade with unless its world names a seller there (the Undertone sells no drinks: trade needs a seller who is a person present). Who runs such places? | Their world's author names them: World Forge makes a named person for each place that trades, with what they sell, when it makes a world, and an existing world gets them added to its bundle (Vesper-9 first). No unnamed staff, and no place selling without a person. A minor person stays light (a name, a job, a line about them) until the hero gets involved with them (asks about them, comes back, talks beyond trade); then the game master makes them a full person, as the cast already grows in play. | Owner, 2026-12-06 (chose this over role staff and over a place selling by itself). How such people are made is amended by Q-26: a town's people are made when the hero first arrives, not when World Forge makes the world. |
| Q-26 | Should a world's places be peopled beyond what its author named: the people who work in its venues and shops, its regulars, households in its houses, each with a life of their own? | Yes, made when the hero first arrives in a town: one job peoples the whole town (its venues, shops and houses) from the places' descriptions, so their days can cross between its places. They are the world's: made once per town and shared by its campaigns (as room designs are, Q-16), and each campaign copies them in when its hero arrives, so their lives go their own way there. Authored people stay as written; the made ones fill in around them, a trade nobody runs among them (Q-25). The author may switch it off for their world (as quests, Q-21). How many named people a town holds is a setting of the world, by default scaled by the town's size (village, town, city); everyone beyond them is a crowd, counted, not named. The model proposes them; code checks them and a turn folds them in. | Owner, 2026-12-06. Plan: `docs/rpg/design/population.md`. |
| Q-27 | Q-26's details, from the plan's review: what is peopled in a city world, where made people live, whether they travel with a world, and which model makes them. | A city world's district is its town: arriving in a district peoples it and its venues in one job (the Sump Levels and the Undertone). A made person's home is abstract: their town or district, marked at home, in no one's scene; the map shows them in a house picked when it draws, and households are kept. Made people are made per install, as room designs are: a world's bundle and the community catalog carry only its author's people. The World Forge route makes them (as Q-16), after a spike measuring a town of 30 and a city district. | Owner, 2026-12-06. |
| Q-28 | Which model makes a town's people (the spike found Haiku 5.5 low as good as Sonnet 5.5 low at a thirteenth of the cost)? | The app's default chat model (Settings, Default providers: the default LLM provider and chat model; on the Claude CLI, its effort setting), as the World Forge route resolves it when its environment variables are not set. No setting of its own, and no fixed model as room designs have on the Claude CLI (Q-16). | Owner, 2026-12-06 (chose the default over the spike's Haiku recommendation). |
| Q-29 | May a made seller sell goods the world does not have (the spike's stallholders mostly did: rope, cheese, a tea tin)? | Yes: plain everyday goods, made by code from the model's name and line, with no stats and no effect beyond being carried, priced by code from the world's offers of their kind. They are the world's, like its made people: made per install, never exported. | Owner, 2026-12-06. |
| Q-30 | May a director write a quest's premise or whole story and have the game master turn it into a full story quest (stages, ways, opposition, a hidden truth, endings)? Who directs? | Both a player, in their own campaign (the quest is that campaign's), and a world's author, in World Forge (the quest is the world's). One writer and one preview serve both. | Owner, 2026-12-06. Plan: `docs/rpg/design/director-quests.md`. |
| Q-31 | Does a director see the whole story the game master made of their brief? | A player chooses: sealed (what the game master added stays hidden until play reveals it) or open (the whole story shown). An author's preview is always open. | Owner, 2026-12-06. |
| Q-32 | Is the director's brief binding, or inspiration? | Binding: every point of the brief is in the story; the game master may add but not drop or contradict, and the checker refuses a package that does. | Owner, 2026-12-06. |
| Q-33 | How large may a director's quest be? | The director chooses: size presets (Short, Standard, Long, Epic) or each number by hand (chapters, stages, ways, endings, new people, places, items, creatures) within the largest preset's ceiling. | Owner, 2026-12-06. |
| Q-34 | Which model writes a director quest (Q-22 has the game master's own stories written by the app's default model; director quests are rarer and someone waits on them)? | The app's default model, as Q-22, at its default effort, with the size's expected time shown; revisited after the eval. | Owner, 2026-12-06. |
| Q-35 | Which campaigns get an author's story? | Only campaigns created after it is published, folded at creation as a world's opening quests are; campaigns already running do not get it. | Owner, 2026-12-06. |
| Q-36 | Does an author's story travel in the world's bundle and the community catalog? | Yes: the author wrote it (unlike made people, Q-27). | Owner, 2026-12-06. |
| Q-37 | Does an author's switch for the game master's own stories (Q-21) also stop a player writing their own quest in that world? | No: the switch is about stories the game master starts; a director quest is the player's request, and an author's own stories are not affected either. | Owner, 2026-12-06 (raised by the director-quests plan's review). |
| Q-38 | How much does a long director quest pay? Kept inside one level band (40-160 % of the base), an Epic story would pay about a quarter as much a stage as a Standard one. | Each chapter pays within one band, set by code by size: Short 0.6 times the base, Standard 1.0, Long and Epic 1.6 for each chapter, so an Epic story pays up to four bands. | Owner, 2026-12-06 (chose the proposal over the whole story within one band). |
| Q-39 | May an author's story be about one of their own world's secrets? A story's text may not name a world secret today. | Yes: the secret becomes the story's truth by reference, its holder the keeper, revealed through `SecretRevealed` at the reveal stage; the checker exempts that one secret at and after the reveal. A player's brief that names a world secret is still refused. | Owner, 2026-12-06 (chose this over leaving it out of the first build). |
| Q-40 | How does a hero grow: one choice a level (an attribute, an ability or two skill ranks), or points? | Points, spent freely: on skill ranks (each rank with named effects, e.g. a gun skill's accuracy and damage), on abilities in branching trees, and on attributes. | Owner, 2026-12-06. Plan: `docs/rpg/design/ability-trees.md`. |
| Q-41 | Where does a world's ability tree come from? | World Forge drafts it from the world's lore; the checker holds it to the effect vocabulary and the level budget. | Owner, 2026-12-06. |
| Q-42 | Respec? | Yes, for a cost in the game: a service from a person of the world's kind. | Owner, 2026-12-06. |
| Q-43 | May an ability need an installed item (cyberware in a cyberpunk world)? | Yes, as one general rule for every genre: the world names the item kind, who installs it and the capacity (a rune bound by an enchanter, a charm from a sea witch...). | Owner, 2026-12-06. |
| Q-44 | Do skills still rise with use, now that points buy ranks? | Use unlocks, a point buys: using a skill fills its practice; full practice unlocks the next rank, which only a point buys. | Owner, 2026-12-06 (chose this over both raising ranks, or use giving experience only). |
| Q-45 | How does the play screen show growth? | One tree: each path's skills as chains of ranks, abilities branching off ranks and each other, every option shown, locked ones with what they need. | Owner, 2026-12-06 (chose this over separate skill and ability tabs). |
| Q-46 | Which game settings may a player change (More → Settings)? | Every group that changes a real rule: survival needs (hunger, thirst, fatigue), time pace, danger (road encounters, damage taken), economy and growth (prices, experience, check difficulty), and world activity. A town's headcount is not one: it is the world's (Q-26). | Owner, 2026-12-07 (asked about population settings too; per-campaign population is raised as a new question). Plan and build: `docs/rpg/design/settings.md`. |
| Q-47 | When may a player change them? | At any time: each change is a turn in the story that takes no time, undone like any other; a hardcore campaign's settings only get harder. | Owner, 2026-12-07 (chose this over no limits, or new game only). |
| Q-48 | The New Game wizard's difficulty, economy, combat lethality and world activity were saved and read by no rule. | They become presets: each sets the matching settings when the campaign starts, fine-tuned in the panel; an older campaign gets the settings its saved choices name (document version 21). | Owner, 2026-12-07 (chose this over leaving or removing them). |
| Q-49 | Does an event that answers a player's direction for the game master count against its daily limit? | No: it is neither held to the day's limit nor counted against it. A scene's one complication still holds. | Owner, 2026-12-07 (rejected the recommended one event past the limit). Plan and build: `docs/rpg/design/game-master-directions.md`. |
| Q-50 | How long does a direction stand? | Until the game master fulfils it or the player withdraws it: no lapse with time. Whether it is fulfilled depends on the direction; the game master says so when it answers (a one-off is done, an ongoing wish is taken up and keeps standing). | Owner, 2026-12-07 ("depends on the direction, but until it's acted on or you withdraw it"). |
| Q-51 | May one game master call answer several directions? | Yes, within its three proposals. | Owner, 2026-12-07. |
| Q-52 | Does a direction count against the player's hourly model budget? | Yes: it is a turn, and turns count. | Owner, 2026-12-07. |
| Q-53 | A direction naming what the hero does not know. | The game master answers only through what the hero knows; its proposals are checked for secrets as ever; one it cannot answer without a secret records "could not", with no secret in the reason. | Owner, 2026-12-07 (as recommended). |
| Q-54 | What the player is told when a direction is answered. | Only that it was taken up or done, and on which turn: never what the game master planned. | Owner, 2026-12-07 (as recommended). |
| Q-55 | Does Q-49's freedom from the daily limit last once a direction is taken up? | No. An answering event is free only while the direction awaits (not yet taken up, no answer pending), so a direction that keeps standing never lifts the limit for good (Q-50, "until it's acted on"). | Owner, 2026-12-07 (as recommended; raised by the review). |
| Q-56 | May a voice cloned in one account be seen by the other full accounts? | Yes, as the platform voice library already lists every voice: kept as built. | Owner, 2026-12-07 (raised by the review). |
| Q-57 | A director brief that names a secret is refused at once with the number of the point that names it, so a player could guess at secrets by trying briefs. | Accepted: kept as built (the refusal names the point, never the secret). | Owner, 2026-12-07 (raised by the review). |
| Q-58 | May a new hero's origin be a place the player has not learned of yet (lore `game_master_canon`)? | Yes: the origin list leaves out only places hidden from the player (`visibility: hidden_from_player`); hiding the unlearned too would leave a world like Vesper-9 with free text only. | Owner, 2026-12-07 (as recommended; raised by the review). |
| Q-59 | How does the wizard's starting gear meet a world's opening kit? (The wizard's build gear was fantasy-only and never reached the hero.) | The wizard offers a few items drawn from the world's own lore (any genre), and the ones the player picks are added to the starter pack. | Owner, 2026-12-07. |
| Q-60 | The point-buy "Archery" and "Survival" were recorded but did nothing in play. | Removed: point-buy keeps the six attributes that set checks and starting health, stamina and mana; skills (Marksmanship among them) grow in the ability tree. | Owner, 2026-12-07 (as recommended). |
| Q-61 | Where does an optional free-text character background take effect? | The narrator and the characters know it, and the Game Master may draw story quests from it. Player text is data in prompts, length-capped. | Owner, 2026-12-07. |
| Q-62 | Pronouns in the wizard. | A Gender choice, Male or Female, sent as the pronouns the game uses (he/him, she/her). | Owner, 2026-12-07. |
| Q-63 | A building's local (tactical) map is a 9×9 placeholder while its drawn map shows the designed room, with its people and the hero elsewhere. | One layout: a place whose drawn map is an interior has its local grid built from that drawing (the same walls, rooms, door and furniture; furniture blocks movement and gives cover), and the drawn map shows everyone where the grid has them. Places without a drawn interior keep their grids. Reverses maps.md's "walking inside a place stays the tactical grid's" (docs/rpg/design/maps.md, "One layout"). | Owner, 2026-12-07 (as recommended). |
| Q-64 | A drawn place's design is not ready when the hero arrives (the model takes about 20 s). | The grid is made from the role's plan at once and follows the design at the next turn there outside a fight; the arrival never waits for the model. | Owner, 2026-12-07 (as recommended). |
| Q-65 | The room is redesigned (or its design lands) while a fight is on there. | The fight finishes on the layout it began on; the grid follows at the first turn after it, everyone on their square if still open, else the nearest open one. | Owner, 2026-12-07 (as recommended). |
| Q-66 | A fight starts while the hero talks to someone in a drawn room. | The hero starts the fight where the room showed them: beside the one they were talking to. | Owner, 2026-12-07 (as recommended). |
| Q-67 | A site (a port, a ruin, a camp) has no map of its own: the play screen's map card shows its district, almost empty (owner report 2026-12-07, Tidebreak Docks). | Every site gets its own map, drawn by the AI on the first arrival as interiors are (Q-16): most in the open, with water or rock as their edge; its local grid is that ground (Q-63). A site the world gives a grid of its own (an authored map, a site's room) keeps it. Reverses maps.md's "Sites' own drawn maps" out of scope (docs/rpg/design/maps.md, "Sites' own maps"). | Owner, 2026-12-07 (as recommended). |
| Q-68 | People's memory of the hero (docs/rpg/design/memory.md): how many memories does each person keep? | 50 per person by default, and the player can change it in Settings. | Owner, 2026-12-07. |
| Q-69 | A person's memory is full and something new is worth keeping. Which memory goes? | The least important one; an older memory is not dropped for being old. | Owner, 2026-12-07. |
| Q-70 | Do trivial memories fade with time? | No: a memory stays until a more important one pushes it out. A person remembers the hero for the whole campaign. | Owner, 2026-12-07. |
| Q-71 | Who proposes a memory of a conversation? | The line writer, in one more line after `OFFERS:` (`REMEMBERS:`), up to 2 per exchange; no extra model call. Code decides what is kept. | Owner, 2026-12-07 (as recommended). |
| Q-72 | How many memories reach a speaker's line? | Up to 5, those on the topics asked about first, plus up to 2 open promises. | Owner, 2026-12-07 (as recommended). |
| Q-73 | The player lowers "Memories per person" in Settings. | Nothing is dropped then; the new limit applies when a person next gains a memory, and their list is cut to it, least important first. | Owner, 2026-12-07. |
| Q-74 | What do people remember without being told? | What they saw: an attack, a kill, a theft, a gift, a heal, a rescue, a quest done for them. Not travel, trade (the ledger has it) or ordinary talk. | Owner, 2026-12-07 (as recommended). |
| Q-75 | Does the player see what people remember? | Yes: a read-only "Remembers" list on the person's card in the world rail. | Owner, 2026-12-07 (as recommended). |
| Q-77 | A site the world gives an authored map keeps that map as its grid (Q-67), so it has no drawn ground: its card shows its region. Should its ground be drawn from its authored map? | Yes: such a site's ground is drawn from its authored map square for square, never designed; the map stays the place's local grid with everything the world put on it, and the play screen draws the ground under it (docs/rpg/design/maps.md, "A site's ground drawn from its authored map"). | Owner, 2026-12-07. |

## 8. Risks

- **The pipeline move stalls with two turn paths.** Mechanics move one package at a time behind per-mechanic settings,
  with their scenarios green. The old chain is deleted at RQ-2's exit, not sooner.
- **Golden churn hides regressions.** The golden and the suite assert state, with the model keyed by semantic role.
  Prose snapshots are kept separately.
- **The upcast damages saves.** `extensions` keeps unknown keys. The upcaster runs over every operator campaign first.
  A pinned pre-upgrade snapshot is kept, and newer documents are refused (RQ-1.7 ships first).
- **Desktop users upgrade mid-roadmap.** A desktop build only switches a mechanic to the new pipeline once its
  scenarios pass, and the desktop gate includes the upgrade test. Desktop users cannot switch mechanics back; the
  operator can.
- **Dialogue feels scripted when rules decide what an NPC offers.** The `DialoguePlan` decides only facts and offers.
  Voice, manner and small talk stay with the model, and the narration eval and owner playtest watch for stiffness.
- **The grammar plus one model call is less flexible than today's advisories.** The held-out corpus measures it,
  clarification covers ties, and the model call handles whatever the grammar does not parse.
- **Living-world events become noise.** A budget limits them, favouring the player's places, quests and companions.
- **Latency depends on the provider.** The gate names its reference model, and the outcome card comes first whatever
  the provider.
- **Scope.** About 110 weeks of upper-bound effort, with a critical path of about 60 weeks (§5). A shorter path can
  defer RQ-5.5, RQ-5.6, RQ-8.6 and every stretch target without leaving any area below Strong.

## 9. Out of scope

- Multiplayer or shared campaigns.
- Voice play and generated music. The speech services exist, but wiring them to the RPG is a separate plan.
- Mobile apps. The play screen must still work at 360 px in a browser.
- World Forge generation quality, beyond producing the new schema sections.
- The trading, agent runtime and memory subsystems.
- Internationalization. The RPG is English-only, like the rest of Omnix.

## 10. Review log

**Revision 1 (2026-10-23):** written from the 2026-10-23 evaluation of `rpg-evolve` at `ce84e4787e`.

**Revision 1 → 2 (2026-10-23), from an independent review against the code.** The review spot-checked 20 facts and
confirmed most of them; I re-checked the structural ones myself before revising.
- **Turn order:** the commit now comes before narration.
- **Sequencing:** the world-schema core moved into RQ-2.
- **Versions:** the campaign document is v5 → v6 and the save package is 7 → 8, named separately.
- **Entry points:** tactical, loadout, map actions, spatial ticks, continue, Hermes and idle are listed and become
  turn kinds; NPC routines build on the spatial runtime.
- **Unit of work:** the commit extends `persist_foreground_turn`; verification builds on `claims.py`; the SSE stream
  builds on the existing stream.
- **Targets:** Wilson-based targets with stated n; measurability fixes for A1, the turn path, F1–F3, O1, U1 and G1;
  D1 widened to `uuid4` and clocks.
- **Upgrades and gates:** RQ-1.7 upgrade safety; missing gates added.
- **Effort and gaps:** re-estimated; RQ-8.7–8.10 added.
- **Corrections:** several facts fixed.

**Revision 2 → 3 (2026-10-23), second review pass.** The review rated 11 of the 20 round-1 findings resolved, 8
partial, and 1 resolved except for one new duplicate. It raised 13 new ones (N1–N13). I confirmed N1, N4 and N5 in the
code before revising.

- **N1, narration after the commit.** Revision 2's step 10 saved `runtime_state`, which broke "one save". Narration now
  lives outside the campaign document, in the narrative-response and narration-event tables. The commit writes a
  pending narration record atomically with the turn, and finalizing appends to it without a campaign save. §1 and the
  atomic test are restated.
- **N2, system-turn collisions.** Narration side effects are typed proposals that the next turn's load folds in, so
  they make no extra revision. A per-campaign turn lock serializes turns. `player_text` and `world_tick` turns run
  against the current state, and only view-dependent structured actions carry `expected_revision`. `system` turns are
  only the schema upcast.
- **N3, dialogue.** A `DialoguePlan`, decided by rules in step 3, sets what an NPC reveals and offers, and those
  become changes before the commit. The model phrases the line, and the fallback line is built from the plan. The
  world schema gains a knowledge section.
- **N4, replay storage.** A forward migration adds `document_version` and `pinned`. The upcast is its own revision
  with a turn row. Pinned snapshots are exempt from retention. RQ-0.9 audits patch gaps, and replay restarts at
  snapshots across them.
- **N5, concurrency.** The campaign revision is the only token; map and spatial counters are derived. NPC spatial
  state moves into the `npcs` section, so the hash covers it. World-tick turns have their own budget, and tactical
  moves have a 300 ms outcome target.
- **N6, outcome target.** It is split by whether the turn needs an intent call.
- **N7, statistics.** Each metric has its own denominator. The corpus has a frozen 1,200-item held-out set, the judge
  is calibrated (agreement ≥ 0.90, κ ≥ 0.70), the near-duplicate measure is defined, and the stretch thresholds match
  the sample sizes.
- **N8, effort.** Recomputed per lane: about 110 weeks in total, with a 60-week critical path in lane A. RQ-1.4 is
  split, so mechanics move in RQ-2 packages that each also consolidate their engine. Ticks move only in RQ-2.7.
- **N9, upgrade guard.** RQ-1.7 ships in a release before any v6 write. The per-mechanic settings are for
  development and the operator only.
- **N10, A1.** Replaced with a ratchet on cross-context imports that bypass contracts.
- **N11, retention.** Compaction into a pinned snapshot comes before deletion.
- **N12, stream route.** The submission-keyed route is named and added to the isolation tests.
- **N13, gate cost.** Gate model spend is budgeted in Q-6, along with when the model gates run.

**Revision 3 → 4 (2026-10-23), third review pass.** The reviewer verdict was "approve with changes". It found four
local design corrections, which I confirmed in the migrations and the persistence code before revising, plus two
schedule notes.

- **Narration storage.** `omnix_rpg_narrative_responses` is immutable and allows one row per turn, and
  `omnix_rpg_narration_events` is a short-retention transport table. So now:
  - the turn commits a `pending` row in the mutable delivery table (0022);
  - finalizing inserts the immutable response(s);
  - a forward migration keys responses by `(…, turn_id, kind)`;
  - continuity, the play screen and the journal read the response table;
  - RQ-1.1 moves every reader and writer of `narration_artifacts`.
- **Proposals and timing.** A turn records which proposals it folded in, and replay applies exactly that set. What an
  NPC was planned to say is in the committed `DialoguePlan`, so the next turn knows it while the narration still
  streams.
- **Turn lock.** The commit-time row lock cannot serialize whole turns without holding a transaction through model
  calls. It is replaced by:
  - a per-campaign FIFO submission queue;
  - planning outside any lock;
  - a short campaign row lock at commit, with a re-check that re-runs the deterministic steps 3–6 if the revision
    moved;
  - an in-request fast path only when nothing is queued ahead.
- **Hash and size.**
  - `state_hash_after` is a composite that covers each map-instance snapshot the turn touched.
  - The `npcs` section holds runtime cursors and positions only; authored routines, goals and knowledge stay in the
    world revision.
  - The spatial history tables stay outside the document, bounded.
  - RQ-0.9 measures document size before RQ-1.1.
- **Hermes.** Blocking narration waits for `narration.final`, with a timeout.
- **Schedule.**
  - RQ-5.4 waits for RQ-4.2.
  - The RQ-1.7 release is on the critical path.
  - Q-9's retention answer is no longer self-contradictory.

**Revision 4 → 5 (2026-10-23), fourth review pass.** The verdict was "approve once two contradictions are fixed".
Both are fixed:

- **Hash chain.** A composite `state_hash_after` would have broken the existing chain: `state_hash_before` is the
  document hash, and snapshots verify the document hash (`rpg_repository.py:357-361`). `state_hash_after` stays the
  document hash. A separate `maps_hash_after` covers touched map instances, and replay rebuilds them from map events.
- **Double fold-in.** A proposal chosen at load could be folded in twice by racing turns. The set is now chosen at
  commit, inside the re-check. A unique consumed marker per proposal makes it exactly-once, and the race is a
  playthrough scenario.

The reviewer found no other contradictions. It checked §1 against step 10, RQ-8.5, 8.6, 8.9 and 8.10, and the gate
set. The plan is approved. RQ-0 can start.

## 11. Status

Implementation runs on branch `rpg-production` in two lanes (§5): lane A in worktree `F:/LLM/omnix-rq-a` (branch `rq-a`), lane B in `F:/LLM/omnix-rq-b` (branch `rq-b`). Each package is merged into `rpg-production` after review.

| Package | Status | Commit | Evidence |
|---------|--------|--------|----------|
| RQ-0.9 | done; live run 2026-10-25 (owner's permission) | 44bb59d9e9 | `scripts/rpg_replay_audit.py`; 4 tests pass; scratch audit in `docs/measurements/rpg-replay-audit-scratch-2026-10-23.json`: no snapshot at creation (turns 1–19 unverifiable), new campaigns 1.7 MB from duplicated bootstrap/genesis snapshots; live audit (read-only, counts in `docs/measurements/rpg-replay-audit-live-2026-10-25.json`): 52 campaigns, 51 still `rpg-session-v1` documents, every turn row (119) without a patch and 314 revisions without a turn row, 13 snapshots all verified, no turn replaying to a different state: the live install runs the code from before patches and snapshots were kept, so nothing is corrupt and nothing older is replayable; the campaigns upgrade on load and record their history from then (all 52 upgrade in memory to the current document with this branch's upcasters, read-only check) |
| RQ-1.7 | done (desktop upgrade test lands with v6 in RQ-1.1) | cc477cbe22 | newer documents and save packages refused (503 `rpg_campaign_requires_newer_omnix`); migration 0170 `pinned` + `document_version`; retention skips pinned; `pin_current_state`; unit + PG tests pass |
| RQ-8.7 | done | 352e2dbdef | bundle assets lose `trusted_svg`/`curated-svg` markers on import (stored-XSS fix); SVG responses get a sandbox CSP; limits reviewed |
| RQ-8.3 | done (stream route joins it in RQ-6.2) | 23a6d4121e | gateway test, two signed-in users: list/read/turn/lore/rename/loadout/delete of the other's campaign refused, nothing written, drafts empty, workspace header refused; delete of an invisible campaign now 404 |
| RQ-8.2 | done | 736550271c | `OMNIX_RPG_TURNS_PER_HOUR` (default 600): 429 `rpg_turn_budget_exceeded` with Retry-After, counted in PostgreSQL across processes; unit + PG tests |
| RQ-8.10 | done | da8adac180 | archived campaigns purged after 30 days (all rows cascade); campaigns past 5,000 revisions keep the newest 1,000 turns behind a pinned snapshot; migration 0171; retention tests 10/10 |
| RQ-7.1 | part 1 done (layout/rails follow RQ-1.3) | 020a440da7 | Developer tools toggle (per browser) holds the Hermes execution result, sequence job panel and job ids; stubbed Hermes panels + ledger query removed; player wording; web 256/256, typecheck |
| RQ-4.6 | done | ea3c08a468 | `deterministic_rng` / `next_turn_id`; event injector, emotion variance, agent scheduler seeded; quest/choice/director ids and timestamps from the turn; AL013 scope widened, count 0 |
| (A1) | AL017 back to 0 | d6b5cd689d | environment simulation moved session → world; the genesis → session import from the published-world launch is gone |
| RQ-2.0 | done | 1990047be4 | `world_play_sections`: economy.providers, routines, knowledge, pressures, bestiary stats/behaviour/loot; authored economy played as written; authorship recorded; release findings block launch; tests 6/6 |
| RQ-4.2 | done (every-turn tick waits on RQ-1.4) | c5eab7c98c | published launches install a clock from authored pressures or derived road dangers; fixed the causal tick overwriting the turn (7f579fbf61); PG published-world play green |
| RQ-5.0 | done | 919ee62e13 | `docs/rpg/design/`: template, balance bands, rubric, notes for RQ-5.1–5.7 |
| RQ-7.4 | done | 79f60caa2d | the "legacy" wizard was the character step of the one flow: renamed `RpgCampaignCharacterStep`, dead starter-town branches removed, neutral hero defaults; web 256/256, typecheck |
| RQ-0.2 | done | f240bc8f65 | Aurelia golden, 30 turns + a tactical move, role-keyed scripted model; re-recorded on the world clock (no fact changed) |
| RQ-0.3 | done | 48d4af59ee | playthrough suite on Aurelia, Vesper-9 and the starter town: 44 pass, 20 strict xfail naming their packages; three bugs fixed (travel matching, companion names, second Vesper import) |
| RQ-0.7 | done | 1c3b67f090 | eight tests skip without a DB; `[rpg_turn_path]` = 512 modules from coverage over the suite; 101 RPG modules never imported, 477 imported but unexecuted |
| RQ-1.1 | done (narration-table move in RQ-1.4) | cee84e0da7 | document v6: 13 typed sections over v5 paths, one inventory (store wins), creation artifacts stored once (0180), upgrade as a pinned system turn on first load, package format 8; genesis campaign 1.9 MB → 203 KB |
| RQ-1.2 | done | e1bcb42c1c | 22 StateChange types, reducer with patch from writes; 450 seeded property sequences |
| RQ-1.3 | done for the turn route | 357667a053 | frozen TurnOutcome with changes, timings, model calls; changed_domains now real; web reads it; contract regenerated |
| RQ-0.1 | done | 39f83b58e5 | `scripts/rpg_scorecard.py` + ratchets in architecture_metrics (re-baselined at the RQ-1 merge, d1e9c2c87d) |
| RQ-0.4 | done | 47419da86c | 2,000-input corpus (800 dev / 1,200 frozen held-out), static + play harness with Wilson bounds; baseline in `docs/measurements/rpg-intent-baseline-2026-10-23.json` |
| RQ-0.5 | done | 6089ec649a | latency harness per turn class (Claude CLI Haiku N=20: look p50 14.6 s, question 2.0 s, fight 12.4 s); overhead rehearsal at 200 turns + world tick |
| RQ-0.6 | done (pilot n=180; full 900 is one command; judge uncalibrated until 150 labels are filled) | cd4c163e20 | baseline: correct speaker 0.28, near-duplicate 0.35, contradictions 0, leaks 0, turn failures 0.033 |
| RQ-0.8 | done | caa55226c2 | `docs/architecture/RPG_ENTRY_POINTS.md` + a test that fails on an unlisted mutating route |
| RQ-3.1 | done | c5f4d7b3ea | grammar on held-out: family 0.988 (lower 0.981), target 0.992 (lower 0.984); intent call skipped for confident deterministic families; clarifications without model calls; RQ-3.2 ambiguity scenario passes |
| RQ-3.3 part 1 | in progress | 8d98fbbbca | the person addressed answers; real-model pilot (n=60): correct speaker 0.28 → 0.675 (Aurelia 0.81, starter 0.80, Vesper-9 0.22), near-duplicate 0.35 → 0; open: Vesper-9 cast and starter people not in the scene view (RQ-2.0/2.8), `docs/measurements/rpg-narration-pilot-2026-10-24.json` |
| RQ-5.1 part 1 | done (defeat, battered, rest point, hardcore) | dbc963e614 | defeat: wake at last rest point (or the opening), +8 h, HP 25%, `battered` −2 attack until a full rest, purse −20% (≥1 c), seeded loss of the most valuable unworn non-quest item; hardcore ends the campaign (409 `rpg_campaign_ended`); open: injuries and flee costs (part 2); found: a second night's lodging and resting in the wild do nothing (strict xfails, RQ-2.3/2.4) |
| RQ-5.1 part 2 | done | 0410d79b31 | a blow over 40% of max HP wounds (−1 attack, heals at half) until a potion or two full rests; flee is d20 + quickness vs 10 + 2× the quickest foe's, success costs a parting blow from each foe standing at disadvantage (cut down while fleeing is a defeat); open: a healer's service treating wounds waits on RQ-2.3, potions on the published-world path on RQ-2.4 |
| RQ-1.4 slice 1 | look and wait on the pipeline | c6e64001e6 | `session/turn/`: TurnRequest, PlannedAction, pure resolvers, world tick (needs + the causal clock as `WorldTicked`), journal as `JournalWritten`, reducer as the only mutation; first stage of the session pipeline, `OMNIX_RPG_TURN_PIPELINE_LOOK/WAIT` (on); the outcome names `planned_action` and reports the pipeline's own changes; open: submission queue and commit re-check, pending delivery and narration out of the request, `maps_hash_after`, proposals, SSE events |
| RQ-1.4 slice 2 | narration beside the document | 7257e49bff | migration 0181 `omnix_rpg_turn_narrations` (campaign, turn, kind; newest 64 kept); every commit and save takes `runtime_state.narration_artifacts(_by_turn)` out of the document and loading puts them back, so a late narration is no revision (the RQ-1.4 xfail now passes); settings registered |
| RQ-1.4 slice 3 | turns in arrival order | 0b535ee52b | a campaign's turns run one at a time under a PostgreSQL advisory lock on its own connection (every gateway process shares it, no row held); a second tab's turn waits and runs on the state the first left, so both commit (the race scenario now requires 200/200); past `OMNIX_RPG_TURN_WAIT_SECONDS` (120) it is refused 409 `rpg_turn_in_progress`; open: accept-then-stream (needs RQ-6.2), the re-check against out-of-turn edits |
| RQ-1.4 slice 4 | early answers are turns | 5e9c428cf1 | an unclear command is planned as `clarify`: a counted turn in which no time passes, its question published as the turn's canonical prose with no model call (`OMNIX_RPG_TURN_PIPELINE_CLARIFY`); the RQ-3.1 ambiguity scenario now expects a committed turn |
| RQ-1.4 slice 5 | maps get their own hash | 1e70f72105 | migration 0182 `maps_hash_after` on turn rows: the hash of the map-instance snapshots the turn's transaction updated, in id order (NULL when none); exit criterion met (look and wait on the pipeline, golden and suite green); open for RQ-2/6: replay checking the maps hash, proposals (RQ-2.2), narration in a job and the SSE events (RQ-6.2) |
| RQ-1.5 | done (ratchets at today's counts) | f5e9f7a9b7 | AL018 saves outside the commit step 16, AL019 state writes outside the reducer 964, AL020 string-key section reads 735, over `[rpg_turn_path]`; baseline shrinks only, to 0 by the end of RQ-2; documented in RPG_CONTEXTS.md; note: `--check` still fails on 27 non-RPG entries (desktop, TTS swap) from main |
| RQ-1.6 | done | 48fa43a3d8 | the turn route's steps are `run_rpg_turn`; Hermes submits approved commands through `submit_rpg_turn` keyed by `submission_id` and reads the TurnOutcome; fixed: Hermes turns ran on an in-memory copy and were never committed; narration is still blocking in the request, so the wait for `narration.final` comes with RQ-6.2; the replay adapter runs no turns |
| RQ-2.7 slice 1 | idle resume is a world_tick turn | f3bde54f89 | `POST /api/rpg/sessions/{id}/resume` runs a `world_tick` turn through the turn route: up to 12 ticks for the time away, the causal clock ticks, no player turn counted, needs unchanged, a recap with no model call; TurnOutcome kind `world_tick`; the RQ-2.7 xfail passes in all three worlds; open: `/spatial-ticks` and the spatial runtime's port to the `npcs` section, deleting the unrouted idle-tick machinery (RQ-2.10) |
| RQ-2.7 slice 2 | one clock that moves | 51b150b302 | the world tick moves the simulation's environment by the turn's minutes (a tick is 10 min; look 10, wait 30, time away up to 2 h) with its weather, and the play screen's time follows; the clock stood at 09:00 on every path before; `docs/rpg/design/time.md`; found: a night's lodging taken in the morning sleeps 22 h (RQ-2.4) |
| RQ-2.1 | travel on the pipeline (worlds with a world model) | d7bbca7268 | grammar `move` to a place → `resolve_travel`: adjacency from the routes, the road's minutes on the clock, presence at the destination, quests advanced and paid (`rules/quest/arrival.py`), refusals as the game's own line; the reducer's `LocationChanged`/`PresenceChanged` keep every location mirror (simulation, sheet, title, region, scene) and the party moves with the hero; turn-start campaigns are hydrated as the older path did; golden facts unchanged; `OMNIX_RPG_TURN_PIPELINE_TRAVEL`; open: the starter town's travel (RQ-2.8), map actions, deleting the older travel path when every caller is moved |
| RQ-2.3 interim | purchases on the pipeline through the old service resolver | b5487a2aa2 | buy/inquire for goods, meals, drinks, lodging: the resolver runs on a copy, its effects become typed changes + `TradeRecorded`; facts unchanged, one model call per purchase instead of two; to be replaced by a clean trade engine on the economy section (owner direction 2026-10-24: rewrite rather than wrap legacy) |
| RQ-2.3 | trade engine (buy, list, sell) on the economy section | 9d55a74ec5 | `rules/economy/trade.py`, pure: offers of the people here, matched by the player's words; price, stock, purse checked; goods, a meal's or drink's relief, a room reserved, the stock left and the trade in the ledger as typed changes (`ServiceReserved`, `StockTaken`, `TradeRemembered`); sell-back half for the shop's own goods, 5 c otherwise, nothing for quest rewards; the interim wrapper and `TradeRecorded` deleted; one model call per trade; open: paid information and repairs (with RQ-2.2/2.4), price pressure from the causal economy (RQ-4.4), deleting `player_requests` and the service path once their last callers move |
| RQ-2.4 | items and rest on the pipeline | e94d52feac | `rules/interactions/items.py` (use: a potion heals 30% (≥10), halved while wounded, and closes the wound; food and drink ease needs; drop and pick up) and `rules/rest.py` (a room paid for, a camp, a while; full rests set the rest point, end battered, rest wounds; no sleeping in the street where rooms are rented); `docs/rpg/design/items-and-rest.md`; one resolution dispatcher (`session/turn/resolution.py`) and one setting `OMNIX_RPG_TURN_PIPELINE_OFF`; three strict xfails now pass; owner direction (2026-10-24): rewrite each mechanic as its own rule and delete the legacy it replaces rather than wrap it |
| RQ-2.5 part 1 | quests, practice, status, party on the pipeline | adbe9134fe | `rules/player/requests.py`: taking a quest, practising (legacy curve until RQ-5.3), status read off the campaign with no model call, joining and leaving the party, standing orders to companions (grammar `order` family, `CompanionOrdered`); load normalizes progression defaults; the companion-order xfail passes; open: quest offers in conversation (RQ-2.2), deleting `player_requests` once the starter town is a bundle (RQ-2.8) |
| RQ-2.2 | dialogue: rules decide, the model phrases | 4a9ef3b0c3 | `rules/dialogue/plan.py`, pure: the speaker's canon, stance from trust (friendly ≥ 50 or companion, wary < 0), knowledge facts matched to the player's words (freely / when trusted / for a price / never), a quest offered when asked for work, wares with prices (sold-out goods left out); `KnowledgeShared`, `QuestOffered`, `DialogueExchanged` before the commit; one call (`rpg.ai_compact_dialogue.plan`) writes the line, which is refused for a secret or a missing ware and replaced by the plan's own line; the narrative engine adopts it keyed by the interaction; the older path's dialogue-quality rewrite (45-word floor, stock Bran lines) no longer touches pipeline turns; published worlds carry personality, speech style, goals and secrets; every route returning a campaign returns the player view (no world model, campaign bible, NPC index or setup payload: they reached the browser before); found: the production-turn golden had not been re-recorded since RQ-1.3; since look moved to the pipeline (RQ-1.4) a starter campaign's first look skips the older path's first-turn world setup, so "talk to the bartender" finds no one and goes to the intent router (two calls): re-recorded as is, fixed by RQ-2.8 (starter as a bundle); open: speakers the world model does not know take the older path |
| RQ-2.8 slice 1 | the classic new game plays from the starter world | 71e0e9beb5 | The Market Road (`resources/examples/rpg/world-bundles/the-market-road/`): the Rusty Flagon content gathered from the engine's five inconsistent copies (location graph, location registry, biographies, schedules, goals, rumors, service registry, encounters) into one readable source with RQ-2.0 sections, 7 grid maps and 5 openings; `genesis/worlds/world_source.py` compiles it with the real compilers (revision, certified release, map definitions, scenarios) into a deterministic bundle (`materialize.py` writes it to a file); `genesis/worlds/builtin_worlds.py` builds, imports and adopts it on first use under a content-addressed id and `create_new_game_session` launches the opening for the starting place, the chosen hook's quest first and the player's own gear kept; places author their environment (climate, opening weather, exposure, temperature) and aliases; bundle archives are stamped with the export time; the starter's travel, companion, trade, lodging and one-call-question scenarios pass (5 xfails removed), and "talk to the bartender" is one dialogue call again; next: bind v5 starter campaigns to the bundle (slice 2), the Glimmerdeep demo bundle (slice 3), delete the literals and add the A4 lint (slice 4) |
| RQ-2.8 slice 2 | old starter campaigns play in the starter world | b533cad9da | document version 7: a campaign of the starter town (bound "starter" by v6, or unbound at v5) has the ids the engine's copies used (`loc_tavern`, `npc:Bran`, `npc_innkeeper`: the world source's `legacy_ids`) rewritten as whole values, the world model for where the hero stands, who is present there and the scene, and a binding naming the starter world (`builtin_worlds.bind_to_starter_world`, pure: the model is compiled from the source); a World Forge campaign the v6 upgrade also marked "starter" is marked "genesis" instead; every new document states its binding at birth (`genesis` or `unbound` until a world's launch binds it), so the upcasters never bind a fresh campaign; the playthrough upgrades a pre-bundle classic campaign and plays it (talk, travel, trade); dialogue offers only the wares the player names, and a line names a ware by a word of its name |
| RQ-2.8 slice 3 | the demo is an opening of the starter world | 9e688efe48 | the Glimmerdeep demo was a hand-built document in `new_game.py` (deleted); The Market Road now reaches north past Glimmerdeep Pass (Frost Haven, Frostpine Hollow, the Northern Watch, the Glimmerdeep: 4 places, 4 maps, 5 people, a seller, 3 quests, the Icefang) and its demo opening (`metadata.preset_id`) starts a campaign under way from the scenario's `starting_resources`: the hero's level (sheet and simulation), equipped gear, kit and purse, the party (as companions following the hero), standing with people, the quests already taken up, the journal so far and the turn it starts at (`published_launch._continue_in_progress`, generic: any world can author one); presets are listed from the world; the starting turn is the sheet's, not the campaign's revision; the playthrough starts the demo and plays it (talk, travel with the party) |
| RQ-2.8 slice 4a | the A4 lint | c18e7fe685 | AL021: a string in `rules`, `world`, `session` or `narration` (docstrings aside) that names the starter world's people or places, or the ids the engine's old copies used, counts per module and name; the watchlist is `[rpg_world_content]` in `layers.toml`; baseline 320 in 56 modules (Bran 116, loc_tavern 35, rusty_flagon 32, Elara 30, Mira 24, ...), only shrinking; the registries behind them (services, biographies, locations, rumors, schedules, map fixtures, climates) go with the older path that reads them (RQ-2.10) |
| RQ-2.6 part 1 | fights on the pipeline | 095bc74f92 | `rules/combat/fight.py`, pure and seeded: a creature of the world's bestiary (no default foe) is fought: initiative, blows (d20 + accuracy − condition penalty vs defence, damage less armour), heavy-blow wounds, breaking away with parting blows, everyone else's turns; victory earns each creature's experience (or 25 a level) and its bestiary drops into the one store, with level-ups; defeat is the stakes setback as typed changes (or the end in hardcore); in a fight the hero strikes, flees or uses something carried (their turn, then the others'), and leaving, resting, trading or talking is refused in the game's words; the party's health is the party's, so a heal between blows holds; new changes `CombatAdvanced`, `CompanionHpChanged`, `LevelReached`, `DefeatRecorded`, `CampaignEnded` (39 types); `docs/rpg/design/combat.md`; found in the old runtime: loot went to a third inventory from a built-in bandit table and walked past the world's bestiary; open (part 2): abilities, ammunition, orders mid-fight, fighting people, the tactical grid as a structured-action producer, deleting the session's combat modules |
| RQ-2.6 part 2a | the grid is the same fight | 5937dfb8d5 | the tactical routes submit structured-action turns (`session/turn/tactical.py`) with the campaign revision as the only token: a grid move spends the hero's movement for their turn (60, fresh each turn) and its map event is written in the turn's unit of work (so `maps_hash_after` covers it); a grid attack is the fight rule's blow, the target's cover adding to its defence and a blocked line of sight or a target out of reach refused; a refused grid command takes no turn; `TurnOutcome.action_result` carries the route's answer; `tactical_spatial_service.py` (its own commits) and the second attack engine in `tactical_spatial.py` (budgets, reactions) are deleted, leaving the grid's rules (movement, cover, reach, the grid's view of the fight); the observer read the fight from the wrong place and never showed the hero's turn; the tactical xfail passes; the web contract, stale since RQ-2.3, is regenerated (web typecheck not run) |
| RQ-2.4 part 2 | one gear record; the loadout's pack actions are turns | 6f7779f065 | wearing and wielding (`items.equip_item`, `unequip_item`, grammar `equip`/`unequip`) on the pipeline; what is worn is the store's (`inventory_state.equipment` by slot), which combat now reads without writing (it read, and created, a third record in `player_state.inventory`), and the reducer mirrors the sheet's list; gear that leaves the pack is no longer worn (a sold dagger stayed on the sheet); document version 8 gathers the old record into the store (`foundation/state/gear.py`); the loadout's use, equip, take off and drop are structured-action turns with the game's own lines (no model call), a refusal takes no turn; open: crafting, salvage, modifications and abilities in the loadout, and the legacy item modules that still write `player_state.inventory` (RQ-2.10) |
| RQ-2.1 part 2 | the world map is the world's own, its journeys turns | ceb3c03cd1 | a published campaign's visual map was the built-in fixtures' Northern Pass and Frost Haven (another world's places); its world graph now comes from its world model (places, regions, roads, where the hero stands and has been, and where the roads from here lead), the fixtures serve only a generated campaign's kept graph, and the map follows the hero (`map_world_integration.world_graph_source`); a journey or an entering chosen on the map, to a place the world knows, is a structured-action travel turn (it moved only the sheet, not the simulation), a road that cannot be taken refuses the request with no turn; looking at the map saves nothing |
| RQ-2.7 slice 3 | the world's people keep their day; /spatial-ticks is a world_tick turn | 3d2e8419dd | the routines every published world authors (`canon.routines`, compiled into the world model) were read by nothing, and who was present at a place never changed; `rules/routines.py` (pure) says where each person is at the clock's time: away from the hero where their day puts them, in the scene with the hero until their day turns to its next part, companions with the hero, no routine where they are; the world tick records it (`WhereaboutsChanged`, 40 types, in the `npcs` section's index) and who is present where the hero stands, and the hero sees the comings and goings ("Captain Aldric arrives, keeping order in the square."); travel and a defeat's waking ask the same rule; `docs/rpg/design/routines.md`; the older spatial runtime (its own clock, goals, routines, policy and tick tables outside the campaign; no caller in the web app or any world) is deleted with its goal, routine and policy routes; `/spatial-ticks` runs 1 to 12 ticks as a `world_tick` turn and `/spatial-state` reads the whereabouts from the campaign; `/continue` only loads (no move); migration 0027's tables retire by a forward migration after a release; `RPG_ENTRY_POINTS.md` brought up to date for the tactical, loadout and map-action turns; found: runtime lore names a place after its id ("Location:Market Road:Market Square was encountered at Market Square.") and the narrator is told it |
| RQ-3 fix | a turn's target speaks only when it is a person | e74abd590a | the narration bridge took any turn's `target_id` as the speaker and made it an NPC id (`npc:location:market-road:market-square` for a journey), so runtime lore materialized a person named "Location:Market Road:Market Square" and grounding published "...was encountered at Market Square." as the turn's first block; a typed id of another kind (place, item, offer, creature) or a non-person `target_kind` now names no speaker |
| RQ-2.8 slice 4b | the wizard's campaign without World Forge sets out in the starter world | 6607e59cd5 | §4.4: a creation-wizard campaign with World Forge off was the engine's built-in tavern (another copy of the starter town in `new_game.py`, with no world model, so no pipeline mechanic ran in it); it is now the starter world's opening for the chosen place and hook, with the wizard's hero and genesis attached (`pipeline_adapter._launch_in_starter_world`); a published launch builds the campaign and saves it once, opened (it saved the base campaign first; `prepare` lets the caller add its records before that save), so a campaign starts at revision 1; the launch kept the world's seed over a new game's seed of 0, and recorded "published_opening" over the hook the player chose; fixed since earlier slices: a tool (compass, lantern, torch) is held to hand (`tool` slot), the persistence integration tests follow the loadout turn and the dialogue plan; open, for the owner: a World Forge campaign has no world model either (it plays on the older path and the starter registries), while the world library's generator already makes worlds from World Forge output, so §4.4 calls for the wizard's World Forge campaign to generate a world and launch it, which is not yet a work package |
| RQ-2.6 part 2b | fighting people, and defending | ec6618af0d | a person present is fought by the fight rule (it took the older engine): their numbers from what they do (fighter, hardy, anyone else), the one attacked and everyone who sees it trust the hero less (`RegardChanged`, 41 types: -40 and -15 on the trust dialogue reads; the play screen's relationships show it), beaten they yield, alive, for no experience or spoils; a companion is not turned on; in a fight the hero can defend (+2 defence until their next turn); `combat.md` updated; open: abilities, ammunition, orders mid-fight, grid reactions and placement, deleting the older engine |
| RQ-2.6 part 2c | the hero's abilities in a fight | f548ca974e | `rules/ability_use.py` (pure): an unlocked ability by name, hotbar slot or id, ready once its cooldown in the hero's turns is over and paid in stamina or mana; its effect operations say what it does in a fight (a health-damage effect is a sharper, harder blow; a heal; a negative enemy check hinders the target's blows for its turns); aimed at a foe it opens the fight; the hotbar in a fight is a structured-action turn of the same rule; new changes `ResourcesChanged`, `AbilityUsed` (43 types; the play screen's cooldowns kept as turns left); a night's rest restores stamina and mana (nothing did); found: a bare "attack" in a fight took the older engine (the grammar read it as a lone verb, and planning dropped it), and the hero's turn line came before the blows that fell before it; open: abilities' world effects out of a fight (the older ability runtime), ammunition, orders mid-fight, grid reactions and placement, deleting the older engine |
| RQ-2.9 | the registry test | bccbcade7b | `test_mechanic_owners.py`: each mechanic on the pipeline has one owning rule (checked against `PipelineMechanic` and the pipeline's imports), and each of the 43 changes, reduced on a real campaign, writes only the sections it is declared to (`CHANGE_WRITES`, from the sections' own `SECTION_PATHS`): a second writer of a section, or a path no section owns, fails it; writes outside the reducer on the turn path stay AL019's; found: the trade ledger and stock, kept services, dialogue memory and focus, the campaign's end, the scene and the older readers' location copies were owned by no section (now economy, npcs, meta and location), and a move wrote the presence list too (presence is `PresenceChanged`'s) |
| RQ-3.4 + RQ-8.1 | the world's text is data, and an obedient model gains nothing from it | 2a9ddc91f8 | `narration/world_data.py`: world-authored text in a prompt is fenced (`<<<WORLD_DATA` ... `WORLD_DATA>>>`, a fence inside the text cannot close it early) with the rule that it is never an instruction; the dialogue plan's line prompt fences the plan (template v2), and the narrative writer's system prompt says the world's text in its evidence is material, never instructions (v3); `test_untrusted_world_text.py`: a world poisoned where its authors write (a place, its people, a secret) and a model that obeys it (it gives the secret away and hands out gold): the purse, pack, quests, place and peace stay the rules', the secret is never shown (the plan's own line replaces the one that repeats it) nor stored in a turn, and the world's words reach the model only inside the fence; open, for RQ-3.3: verifying the narrator's claims against the outcome (a narrator that says "you receive 1000 gold" changes nothing, but the prose is not yet checked) |
| RQ-8.9 | a view the campaign moved past is refused with how it stands | fe9519107b | `edge/api/stale_view.py`: a grid command naming a campaign revision the campaign has moved past, or a map action from an outdated map view, is refused (409, no turn taken) with a plain message, the current revision and the campaign as it stands (the player's view), so the play screen redraws; typed turns from a second tab run on the current state in arrival order (RQ-1.4 slice 3); both are in the suite |
| RQ-8.8 | the storyteller down or too slow | 0092cb95d1 | a call kind's limit holds (the RPG gateway passed none to the provider; a person's line has 20 s, the writer its deadline); failed model calls are counted apart (`model_calls.current_model_failures`), and a turn with one carries the notice that the storyteller is unavailable (`notices` on the turn response; the play screen shows it as a line from Omnix); found with a failing provider: a person's fallback answer spoke their profile card ("Orik Stonewake Id: npc:... Name: ... Role: ... Goals: ..."; the speakable check read only a card's first line), a command the grammar could not read showed its reason code ("no_supported_semantic_action_detected"), and the fallback named people from their ids; the deterministic writer's starter-world lines (Bran, Vexira) are gone; `test_storyteller_outage.py`: with every call failing, grammar commands play by the rules, travel moves the hero, the player is told, and nothing shown is a card or a code |
| RQ-8.5 | a crash mid-turn leaves the turn or none | 3ac67f3cc9 | `test_crash_mid_turn.py`: the gateway stops at each step of the turn route (before anything runs, after resolving and narrating, inside the PostgreSQL transaction once the turn row and narration are written, and after the commit at every later step): the campaign holds the whole turn (revision, turn row, canonical narration, committed together) or none of it, and the client's retry with the same submission id commits it exactly once or answers from its record; found: a turn that failed before its commit marked its submission failed for good, so the retry was refused ("foreground submission failed") and the player's turn could never be taken; a failed submission committed nothing, so a claim now takes it over and runs it again |
| RQ-3.3 part 2 | the narrator says only what the rules did | bb8d548d6d | the validator refuses prose that states an amount of coin, experience or health, a level, or a thing gained or lost by name that the turn's evidence (its outcome and scene) does not hold (`unsupported_material_claim`); the response is repaired, revised with the feedback, or replaced by the game's own lines; found: a writer that added "You receive 1000 gold and a Crown of Kings" to a look was published as written |
| RQ-5.2 part 1 | checks outside a fight | 2a8f82f237 | `rules/checks.py` (pure, seeded): persuade, intimidate, deceive, sneak, climb, pick a lock, recall lore, search and notice are a d20 + skill rank + attribute modifier + situation (+2 trusted, -2 wary, less condition penalties) against the target's difficulty (the world's, else moderate 13; +2 for the same try again, here, within two hours); the margin's band (strong, success, at a cost, failure; a natural 20 at least a success, a natural 1 at most at a cost) decides what follows: regard won or lost, the trust of those who notice a sneak or a jammed lock, a hard climb's scrapes, a creature's weakness recalled, what lies here found; a success earns the skill's experience by difficulty; `CheckResolved` (44 types) keeps the last 20; the grammar's `check` family (the held-out corpus's labels kept: a search stays a manipulation of the scene); `checks.md` "as built"; open: the shopkeeper's discount, a noise's pressure, the outcome card's roll (RQ-7.2) |
| RQ-5.3 part 1 | one experience curve, and each level's choice | d94befcde1 | `rules/player/progression.py`: one curve for every source (100 x n to rise from level n), each level 5 health plus the constitution modifier and a choice that waits without blocking play (+2 to an attribute, an ability the level allows, or a rank in two skills; `LevelChoiceMade`, 45 types; the grammar's `grow` family); skills 0 to 5 at 50 x (rank + 1), an hour's practice 5; found: quests paid no experience on the pipeline, checks and practice used another curve, and only the fight rule ever raised a level (a quest's experience never did); quests now pay what they name, else 100 a place, checks 5 to 35 by difficulty, a first visit 15; `progression.md` "as built"; open: the 500-turn balance simulation (the package's exit), the choice on the play screen (RQ-7.3) |
| RQ-5.3 part 2 | the balance simulation | 8245bea612 | `scripts/rpg_balance_sim.py`: a deterministic reasonable player plays 500 turns on the pipeline's rules in memory (the README's policy: flee when losing, sleep a night when hurt, eat or buy food when hungry, take every quest and walk its places, fight the world's creatures, make each level's choice); `test_balance.py` in Aurelia and the starter world: level, fights won, defeats, time hurt and hunger inside their bands, every command played by the pipeline; found: the hero's level never made them better in a fight (their numbers were their gear's alone; a level-5 hero fled level-3 creatures half the time): accuracy, damage and defence now count level and attributes, tuned; quests that name no experience pay 50 a place (from 100); outside their bands, tracked as a strict xfail: the purse (no coin once the few quests are done, RQ-5.5), quests completed (side quests, RQ-5.4), the late win rate (a fixed bestiary the hero outgrows, RQ-5.6) |
| RQ-5.7 | undo and save points | 498bb91727 | `POST /rewind` is a structured-action turn: the revision before the hero's last turn (past world ticks, upgrades and earlier rewinds, `session/turn/rewind.py`) or a save point's, rebuilt from the nearest snapshot and the turns' patches with every hash checked (`rpg_repository.document_at_revision`), its game put back as a new revision (`RevisionRestored`, 46 types: the sheet, the simulation, the game's runtime sections, the turn count; the bookkeeping goes on, so history is never rewritten); save points as named pinned snapshots (migration 0183, at most 20, `POST/GET /save-points`, `DELETE /save-points/{name}`); none of it in hardcore; turn rows record their kind (`turn_kind`, `restored_revision`); found: a campaign's first revision and every revision written outside a turn had no snapshot and no patch, so the history could rebuild none of them (an undo early in a campaign was impossible, and the replay audit had gaps): each now keeps its document; open: the undone turns' narration marked superseded, the play screen's buttons (RQ-7) |
| RQ-5.4 part 1 | quests of several steps, with branches, deadlines and failure | 6c139ab98c | `rules/quest/progress.py`: a world authors a quest's `steps`, each `all_of` conditions or `any_of` branches (reach a place, talk to someone, about something when it says so, hold an item, defeat a creature a number of times, pass a check), judged after every turn's changes and world tick and after time away; `QuestProgressed` and `QuestStepCompleted` (48 types) keep the tallies, the stage, the branch taken and the next objective; the last stage completes the quest with its rewards (coin, items, XP: named, else 50 a step); `deadline_hours` from `accepted_at_minute` fails it and costs the giver's regard 10; the starter world authors three (the tavern rumor's two ways, the cellar's three rats then the report, Elara's job within a day); found: a quest's outcome said on a dialogue turn was never shown (the person's line was the whole response): what the exchange led to is now said after it; a bare talk condition took any word to the person (asking Bran about the weather answered the rumor): a talk names what it is `about`; the quest a campaign starts on now has its taking-up time, so its deadline runs; open: other fail conditions, pressure side quests (part 2) |
| RQ-5.4 part 2 | the world's pressures raise side quests, and the hero's deeds push them back | 6bf53faca1 | levers have a grammar checked at release (`defeat:<creature>` for each felled, `quest:<quest>` when completed); `rules/pressures.py` pulls them after the quests move, as one replayable `lever_pulled` event in the causal runtime (`pull_levers`; `PressuresMoved`, 49 types); the pressure of the hero's region at 60 or more raises a side quest, offered by a fitting person with the hero (guard, captain, guild...): its strongest lever creature up to two levels above the hero, as many as ease it by 20, then a word with the giver, 10 silver (`QuestOffered` carries the new row); none of it on a refusal, a question back or a rewind; the balance simulation does quests of steps; found: nothing ever pulled a lever, so every pressure only rose; the starter world's levers were prose no rule could pull (now in the grammar); accepting a side quest offered again under its title took the completed one and was refused; the simulation's player repeated a conversation it could not play forever (taken as answered); purse and quests done now inside their bands; open: the win rate (late, and early in the starter world: RQ-5.6), a pressure as a step condition, other fail conditions |
| RQ-5.6 part 1 | creatures act like themselves | e080f7a532 | `rules/combat/fight.py` `_behaves`: a creature that flees when hurt tries once below 30% on the hero's own rule (got away: nothing earned, `enemy_fled`); one that calls allies does once below 50%, answered on a seeded even chance by one more of its kind; guardians do not pursue (breaking away always succeeds, no parting blows); an ambusher strikes first; behaviour reaches the fight from the catalog, and a world that names none has it derived from the creature's name and traits (Aurelia: the Echo Wolf flees, the Rootbound Knight guards, the Glass Wight ambushes, the Hollow Archon calls allies); balance win rates now inside their bands in Aurelia and late in the starter world; found: nothing ever restocked (an inn let six nights, then was sold out for the campaign): stock grows back by `restock_per_day` from the day of the sale, a rate-less offer each day afresh; a side quest's hunt took creatures that, with allies called, outmatched the hero, fell back to far stronger ones when none fitted, and at level 9 sent the hero after the world's boss: it now takes the strongest below the hero's level, else their equal, never a boss, no offer when none fits; the balance simulation's player rented rooms it could not afford forever (it now checks the price); pending, each a strict expected failure: Aurelia's late purse (RQ-5.5), the starter world's early win rate; open: negotiation and stealth (part 2) |
| RQ-5.6 part 2 | the road's dangers, slipping past and talking down | de056d1c87 | `rules/pressures.py` `road_encounter`: arriving where no one lives in a region whose pressure is above 40, a seeded chance of the severity above it puts one of the pressure's creatures (fitting the hero, never the boss) in the way, on the typed journey and the map's (`met_on_the_road`); the creature bars the way and the hero chooses first (an ambusher strikes); before blows, a sneak against the foes' best defence less 2, or persuading or intimidating at hard (16) for a person or a creature that speaks (authored or derived from its lore), ends it with no blow struck; after blows it is a fight; the grammar reads "reason with", "talk it down", "parley" as persuading; the playthrough harness breaks away from what the road brings (`clear_the_road`); found: a check easier than the easiest difficulty had no experience to pay and raised |
| RQ-5.5 | prices that answer the world, a haggle, and sources that last | d4feb83aef | `trade.price_of`: +25% when an offer is nearly gone, +20% when the seller's region's trade access is below 40, -10% from a trusting seller, -10% for the day after a haggle won (a check of its own, `haggle`), each named on the purchase; checks record their clock minute; selling at the authored fraction was RQ-2.3's; side quests from the pressures one at a time, at most one a day, the hero's region first else the most severe elsewhere; found: a felled creature pushed back every region's pressure that listed it (Aurelia's derived pressures list every creature everywhere), so one march's wolves made the whole world safe by turn 250 and nothing paid after: a `defeat:` lever pulls only its own region's pressure; the balance simulation's purse is now inside its band in both worlds and every one of Aurelia's measures is; pending, a strict expected failure: the starter world's win rate (its bestiary has little between levels 2 and 9) |
| RQ-4.4 + RQ-4.5 | the world keeps its own time, and word of it reaches the hero | 7a07eb6af6 | the causal runtime ticks once for each hour the clock crosses, at most 12 at once (`world_tick.MAX_PRESSURE_TICKS`), so time away catches up capped and a fight's blows move no pressure; a pressure escalating, held, ended or stirring again is told in the turn's lines and the time-away recap, the hero's region first, at most two a turn; what the hero does to pressures was RQ-5.4's levers; found: every turn was one pressure step whatever its time (a twenty-round fight moved each pressure as twenty journeys); the balance simulation's player now sells the spoils it carries (the starter world's hunter keeps its roads below the side-quest line, and its potions are its income) |
| RQ-4.3 | a person's goals lead what they say and offer | 960bb32bc3 | the routines' authored goals lead the `DialoguePlan`'s goals (touched by the hero's words first, then by priority); of the quests a person could offer, the one closest to the hero's words and then to their most pressing goal (it was the first in the log); asked about what a goal of theirs is after, they offer the quest that answers it; who is present follows routines since RQ-2.7 slice 3 |
| RQ-7.2 | the outcome card | 111cc4e2ea | `narration/presentation/outcome_facts.py`: the turn's changes as plain facts with a tone (coin, items, health, the hero's conditions, experience, level, quest steps, completion and failure, offers, the dice of a check, trust, how a fight ended), named from the campaign as the turn left it; `TurnOutcome.presentation.facts` (contract regenerated); the play screen shows them after the turn's lines as one chip per fact, gains and losses apart (`RpgStoryScene`, `RpgOutcomeFacts.css`); open: the card is the live turn's, a reloaded transcript does not rebuild it |
| RQ-7.3 | suggestions as chips, a question's answers as choices | 0ff9720b2c | `session/turn/suggestions.py`: after each turn, what the scene offers (in a fight its moves, and before blows slipping past and talking down; else the people here, an offered quest, a seller's wares, the roads out, a look around; at most 6), and when the game asks, the answers (who to attack, where to go, who to speak to); `TurnOutcome.presentation.suggestions`/`choices` (contract regenerated); the composer's chips take the latest turn's (`rpgTurnOffers.ts`), its choices first; found: the play screen's suggestions were written once at launch (`quick_actions`) and never changed, so it offered "Talk to Bran" wherever the hero went |
| §7 owner decisions, 2026-10-25 | answered | — | the wizard's World Forge campaign generates a world and launches it (option a); the older turn path and the registries it reads are deleted (RQ-2.10); the replay audit ran on the live database (RQ-0.9 row) |
| RQ-2.8 slice 5 | a World Forge campaign plays from a world of the library | 78d939358e | owner decision (option a): the genesis job makes the campaign's world by the library's own lifecycle and gates (`genesis/forge/wizard_world.py`: the world, its profile approved by the wizard's submission, its lore generated by the library's jobs and signed, accepted, published and certified, an opening prepared) one resumable step at a time, deferring itself while the library's workers generate, and launches the campaign from the opening the wizard named under the id it gave the player (`launch_published_scenario(session_id=...)`); without the job queue the request is refused (`campaign_world_forge_requires_queue`); deleted: the campaign-scoped World Forge that materialized lore into the campaign (`world_forge_pipeline`, `materialization`, `world_forge_commit`, the background expansion job, which is retired when an old one is claimed, and the campaign-only planning modules) with their tests; found: the compatibility route's classic new game ran a full World Forge (the promoted contract named no `world_forge`, whose default is on), now off; the save-point routes published no typed response (`RpgSavePointsResponse`); `rules/pressures.py` imported the world layer (AL017): the turn now gives the rule the runtime's pull; open: the end-to-end run with a real model (the deterministic generator's worlds do not pass the library's publication gate; this machine routes World Forge to LM Studio, which was not running), the wizard's progress labels for the new stages (RQ-7) |
| RQ-3.2 | the pipeline answers every command; one intent call when the grammar is not sure | 2124e43954 | `session/turn/intent.py`: a command the grammar cannot read with confidence gets one structured call (`rpg.turn_intent.readings`, temperature 0, 10 s) returning up to three readings, each kept only when its family is one the pipeline runs and its target is in the scene, of a kind that family takes; the best is planned like the grammar's, two within 0.15 make a question whose answers are the two commands (choices), none trusted (below 0.5) is a free action (`act`: ten minutes, nothing the game keeps); in a fight an unread command is a blow; with no storyteller the turn asks again and nothing happens; the older turn path no longer runs a player's words (`OMNIX_RPG_TURN_PIPELINE_OFF` removed; its stages are deleted with RQ-2.10); items on the ground are in the scene; found: a model reply that was JSON or held no words (`{}`) was published as a person's line, now the plan's own line answers; the production-turn golden's talk turn is now a pipeline turn (it counts and takes its time) |
| RQ-2.0 lore worlds | a world written as lore plays from its lore | 2124e43954 | `genesis/worlds/lore_sections.py`: Vesper-9 keeps its people, regions, places and threats as canon entities and lists places by id with no roads; launch now reads the authored section, else the entities of its kinds (a person's role from their summary, goals and secrets from their lore; a threat's level, capabilities and weaknesses), a bare place filled in from its entity, and roads derived from the regions (each place to the others of its region, the regions joined through their first places, 30 minutes); threat words situational/variable/dangerous/elite mapped; Vesper playthroughs: travel, asking the courier, fighting the Nullborn and the inventory round trip pass (shops and lodging stay strict xfail: the world authors none) |
| RQ-2.10 | the older turn path, and the code nothing reaches, deleted | 610b370a47 | owner decision (delete the old code): a turn's stages are three (`session/pipeline.py`: the planned turn, its commit, its lifecycle); the older core (`interactive_first_call_runtime`) and its stages (fast dialogue, dialogue quality, combat presentation, visible response, player agency) are gone, and what the pipeline cannot run is refused with no turn (`rpg_turn_empty`, `rpg_turn_kind_unknown`, `session_not_found`); an `rpg.turn` job runs the turn route's steps (`edge/api/turn_job.py`, `submit_rpg_turn` keyed `job:<id>`) and one with no campaign fails instead of asking a model for prose; then every top-level name and module that neither the gateway, the feature's roots, the scripts nor the tests of live code reach (symbol-level, through imports, aliases, lazy exports and dotted strings) is deleted: 337 of 1,149 RPG modules, 94.5k lines, with the 56 test files that only tested them (social, spatial, causal memory, the older response generator, the choice, quest and combat engines, save packages' unused builders, the turn-context id seeding nothing bound); the stakes tests the older combat runtime carried now run on the fight rule; ratchets: AL018 16 -> 3, AL019 953 -> 426, AL020 733 -> 252, AL021 318 -> 198 (the rest is in live code: open), `unreachable_rpg_modules` 0; the endurance gate of the older composition and its CI job removed; the intent eval's static reading is the campaign's grammar reading; the intent template is registered (missed in RQ-3.2) and 25 dead templates are gone; contract unchanged; found failing before this change: `test_world_mechanics_change_real_state` and the runtime-retirement bootstrap (fixed next) |
| RQ-6.1 | the call budget, asserted | 38602183fe | the latency harness on the route (Claude Haiku via the CLI, n = 2 a class, `docs/measurements/rpg-latency-route-2026-10-25-n2.json`): every turn made one call or none, but waiting asked the narrative writer (11 s) and one fight's writer was asked twice (35 s); waiting is now the game's own line (no call); `test_the_turn_mix_keeps_its_model_call_budget` asserts F3 on the harness's mix (deterministic turns none, none over two, at least 80% at most one) from each turn's counted calls; the harness marks the outcome at the `planned_turn` stage (the older `resolve` stage is gone); F1 open: look 14 s, arrive 21 s, buy 8 s, fight 14 s complete, first narration 5-10 s, all model time (overhead about 250 ms): RQ-6.2/6.3 stream the outcome first and the narration, RQ-6.5 shortens the writer's prompt |
| RQ-6.2 + RQ-6.3 | the turn stream: the outcome at the commit, the narration after | 39c5a02248 | `docs/rpg/design/turn-stream.md`: with `X-Omnix-Rpg-Turn-Stream: 1` a turn the writer must narrate commits with no narration and answers at once (TurnOutcome, the outcome card, `narration: pending`); the writer narrates beside the request, its drafts on `GET /api/rpg/sessions/{id}/submissions/{submission}/stream` (`accepted`, `committed`, `outcome`, `narration.delta`, `narration.final`, `error`; `Last-Event-ID` resumes), the response inserted with no campaign save, and reading the campaign fills each recent turn's narration from the response table; turns whose words are written (the game's, a person's line) and turns without the header (Hermes, jobs) are unchanged; the play screen follows the stream (EventSource) instead of polling the draft; measured on the route (n = 2, `docs/measurements/rpg-latency-route-stream-2026-10-25-n2.json`): outcome visible 0.14-0.20 s for look, arrive, buy, fight and wait (was 8-21 s), a person's line 3.5 s (written before the commit), first narration 7-11 s; open: a durable job for a narration a crash cut off, the map's poll, Hermes waiting on `narration.final`, several replicas (the event log), the line after the commit, first narration (RQ-6.5) |
| RQ-6.5 part 1 | the writer's payload sends each evidence once | 8cf825a6a7 | the narrative writer's request carried every evidence record three times (in its beat, `approved_evidence`, `evidence_by_beat`) with its bookkeeping (revision, confidence, lifetime, metadata): now once, in its beat, as the writer reads it; a look in Aurelia 18.6 KB -> 5.0 KB, an arrival 8.0 KB -> 4.7 KB; on the route (n = 2) no measurable change: a person's line takes about 3 s (the CLI's start), narration 10-20 s, growing with what it writes (the blocks and their claims), and the narration check asked for a rewrite in some turns; open: the writer's output (claims) and the provider, a world-canon prefix for providers that cache prompts |
| RQ-6.4 part 1 | the turn's hot spots | a65507c9a1 | profiled (`submit_rpg_turn`, a look in Aurelia): each campaign load built and hashed all 38 map definitions (twice a turn), evidence was scored four times per record, every reduce deep-copied the document, and the scene lore read and projected the published world's canon twice; now the map repository is kept per world graph, each record is scored once, the reducer copies by pickle (`copy_state`), and a published revision's projected canon is kept; the overhead rehearsal (50 turns): p95 373 -> 274 ms at 100 KB, 450 -> 333 ms at 1 MB, 56 -> 54 statements; open for F2 (150 ms, 20 statements): the commit rewrites the whole document each turn (105 ms and 180 KB of WAL at 1 MB), the statements, the scene lore's projection saved each turn |
| RQ-6.4 part 2 | one load fewer, one insert fewer | 1c722b66ea | the TurnOutcome's turn-start document is the one the pipeline loads (`turn/run.py` `keeping_turn_start`), not a second read of the campaign; a narrative response the turn's unit of work inserted is not saved again when its delivery opens; 54 -> 50 statements, p95 at 1 MB 333 -> 321 ms; the statements left: the foreground job mirror (about 13: the job, its events and logs, for Developer tools), the campaign bible read three times, the load inside the commit |
| RQ-8.4 | the operations view | 8c3d59edbb | migration 0184 `omnix_rpg_turn_metrics` (row-level security, kept 90 days by the retention job): a row per turn the route ran, written beside the turn and never failing it: its class (the planned mechanic, else the turn's kind), failed or not and how (a game refusal, a 4xx, is no failure), degraded stages, time, model calls and model failures; a narration that fails after its commit is a `narration` failure; `GET /api/rpg/operations?days=` gives each day's failure and degraded rates, latency per turn class (p50, p95) and model calls a turn (the provider reports no token cost, so calls are its measure); Developer tools shows it (`RpgOperationsPanel`, in `RpgDeveloperTools`, which also moves the Hermes panels out of `RpgWorkspace`); the turn stream's isolation between users is tested with RQ-8.3 (414a267800) |
| RQ-3.3 part 3 | the person addressed answers, again | e206d2be61 | the real-model pilot (n = 60) fell to correct speaker 0.348 (0.675 at part 1): "what would happen if I attacked Liora Fen?" was read by the intent call as an attack, and the fight it began answered every later remark with "You are in a fight" (near-duplicate 0.32); a hypothetical (what if, what would happen if, suppose) is now a question, never the deed, in the grammar and over the model's readings, asked of the person it names, and with no one named the one person here answers; speaking to someone the world knows who is away says so, and where their day has them, with no time passing; a person's names include what they do ("the captain", "my guide") and their name without its title, and the intent call sees each person's other names; the pilot reads who is present from the campaign (the corpus's static scenes expected people their routines had moved) and counts those turns apart; after: correct speaker 0.909 (n = 33; Aurelia 0.94, starter 0.91, Vesper-9 0.83), near-duplicate 0.10, contradictions, leaks and failures 0 (`docs/measurements/rpg-narration-pilot-2026-10-25.json`); held-out grammar unchanged (family 0.988, target 0.992) |
| (RQ-7.7 find) | an opening's derived places are named after their place | 2dcb44b94b | Vesper-9's opening offered a road to "Starter": the starter bubble's slots were named by their id's last word; the bubble's region is no place itself, and its interior, outskirts and frontier are named after their place ("Black Rain Station Interior") |
| RQ-7.6 | landmarks, the page's heading, a story log the keyboard reaches | e6b60099ea | axe on the live play screen at 1,440 x 900 and 360 x 740: no `<main>` inside the shell's (the centre stage is a labelled section), the scene's place is the `h1`, the story log takes focus; 0 serious or critical issues, no sideways scroll at 360 px |
| RQ-7.7 part 1 | the core tasks in a real browser; undo, save points and coming back on the play screen | 2e3d995a15 | `scripts/rpg_core_tasks.py`: a fresh Aurelia campaign per viewport (360 x 740, 1,440 x 900), each task driven on the play screen and checked against the campaign itself; 10 of 11 pass at both sizes, axe 0 serious or critical, no sideways scroll; the grid fight waits on its foe being on the map (RQ-7.7 part 2). Built for it: Undo beside Submit and the Campaign Menu's save points (name, return, delete: `/rewind`, `/save-points`), each a turn in the story log; coming back after 10 minutes away (opening the campaign, or the tab shown again) runs the resume turn; the item panel offers what the item rules allow (`items.pack_actions`, on the player view: use, equip or unequip, drop, sell) and shows the world's description, with no model call; Sell is a sell turn. Found and fixed: a campaign's list time was its creation (the row's `updated_at` is when it was last played, and Continue now opens the latest played); a pack action left the play screen's cached campaign stale; "Lantern Bread" could be held to hand; the pack listed 8 things at most; Save Game wrote a platform checkpoint, not a save point, and the New Game setup and Settings views were unreachable or changed nothing (deleted with the older item calls: item details by model, diagnostics, the merchant menu); 0184's retention row moved to platform migration 0185 (AL016) |
| RQ-7.7 part 2 | the fight on the local map; creatures met where they live | 5a514b8cda | `scripts/rpg_core_tasks.py`: all 11 tasks pass at 360 x 740 and 1,440 x 900 (`docs/measurements/rpg-core-tasks-2026-10-25.json`), axe 0 serious or critical, no sideways scroll. The local map follows the hero (`LocalMapEntered`; a place's instance made on the first visit, in the turn's transaction); a fight's foes stand on it, beside the hero when the fight begins and closing in when they act, kept in the fight's own state (rewind and replay cover it), seen by the grid's view, moves and attacks (`foes_on_grid`), named by the fight (`actor_names`; a wolf showed as "1"). Found and fixed: the play screen's grid stayed the opening's after any journey; any creature could be fought anywhere (a wolf in the guild hall): a creature is met in the wild or where a quest sends the hero for it (encounters.md). Playthroughs, balance simulation (bands hold), latency harness and the Aurelia golden (re-recorded: a Glass Wight bars Skybridge Pass) meet creatures in the wild |
| RQ-7.1 part 2 | the play screen speaks to players | 0ab99ed765 | the fight panel reads the fight as the campaign holds it (`rpgCombatState.buildRpgFight`: turn order, each one's real health and conditions, whose turn) and shows only in a fight; it invented foe names from a text line, health ("HP unknown") and an initiative order, and offered two moves no rule plays (Rally party, Inspect enemy); its moves are the composer's suggestions. The rail's encounter card, the scene line "Live replay-persistence session indexed by the backend" (now the scene's own description), the journal's session id and checkpoint lines, "Renown Unknown (0)" (a constant no rule moves), "Not tracked yet" world rows and the story tabs' replay wording are gone or say what they mean; the jobs/autoplay card and turn diagnostics (shown on every localhost page, which is every Omnix page) sit behind Developer tools. Narration: a fight turn told its outcome three times ("Consequence: …", "Offered choice: …"): the deterministic writer tells each evidence sentence once, the consequence beat (which cites the action's own facts) is optional, and the repairer leaves out an optional beat that only repeats another (goldens re-recorded: narration only, no fact changed). 11 of 11 core tasks still pass at both sizes. |
| RQ-7.1 part 3 | the journal is the hero's own account | af096e2d26 | the pipeline passed its outcome lines where the journal never read them (`turn_contract.summary`), so a day's entry strung the typed commands together after a stock opener ("I tried to read the day clearly... go to Starfall Village."); it now tells the game's own lines in the hero's first person ("I hit the Echo Wolf... The Echo Wolf hits me..."), the opener only when the hero's voice gives one; golden re-recorded (document hash only) |
| RQ-2.10 (items) | the older item path, deleted | 1bbb97bd78 | the compatibility route's item actions (item action, command, detail by model, resolve, diagnostics, maintenance, objectives, scenarios) and its loadout action had no caller once the item panel offered the item rules' own actions (RQ-7.7): removed, with the web's loadout fallback (a 404 for a missing campaign fell back to an unrelated payload); reachability then removed 13 modules and the unreachable names of the item modules they kept alive (save-outside-the-turn writes among them: AL019 baseline shrunk); the ability tooltip's detail stays |
| RQ-7.5 part 1 | no play-screen file over 600 lines | 3e70986cd1 | `rpgUiState.ts` (1,299) is its types (`rpgUiTypes`), preview fixtures (`rpgUiPreview`), record readers (`rpgUiRecords`), story and journal (`rpgStoryState`) and the workspace state (543); `RpgLoadoutTabs.tsx` (1,118) is the tabs (150), their panels (`RpgLoadoutPanels`) and the ability overview (`rpgAbilityOverview`); `RpgWorkspace.tsx` (963) moved its helpers (`rpgWorkspaceSupport`), live-data cards (`rpgLiveDataCards`, four copies of one state ladder made one) and Hermes's assist (`useRpgHermesAssist`) out (580; its function ratchet 713 -> 534); `RpgCampaignCharacterStep.tsx` (712) its creation-progress parts; `RpgActionComposer` was split in RQ-7.7 (its ratchet entry deleted). A declaration file that augmented a type now living elsewhere is folded into the type. Scorecard: RPG web files over 600 lines 4 -> 0. Also: the outcome card's gain and loss colours follow the appearance (the appearance contract). Not yet: one stylesheet per component, the light/dark screenshots |
| RQ-7.5 part 2 | one stylesheet per component; the play screen in light and dark | 61c3706f08 | `RpgWorkspace.css` (1,437) and `RpgResponsivePolish.css` (389) were the play screen's styles for every component: each rule now lives with the one component that names its classes (`RpgStoryScene.css`, `RpgActionComposer.css`, `RpgPlayerRail.css`, `RpgWorldRail.css`, `RpgWorkspaceHeader.css`, `RpgLoadoutPanels.css`, `RpgLorePanel.css`, `RpgLiveDataStatus.css`, `HermesSequencePreview.css`, each imported by its component). What several share is split by the cascade it relied on: a shared rule a component's own rule overrode loads before the components (`RpgWorkspaceBase.css`), the rest (the layout) after them (`RpgWorkspace.css`, 567 lines); repeated selectors within a sheet are one rule. The world editor's lifecycle badge shared a class with the world rail's state card (`.rpg-world-state`: hidden under 1,180 px, its font leaking into the rail) and is now `.rpg-world-lifecycle`; a combatant card's name and side sit on one line again. `scripts/rpg_play_screenshots.py` captures the play screen at 360, 768 and 1,440 px in light and dark without moving the campaign on (no resume after time away) and compares two sets pixel by pixel: the split leaves every image the same but 1 px taller (the combat panel's own gap now applies), merging the repeats changes no pixel, and two captures in a row are identical (`docs/measurements/rpg-play-screens-2026-10-25.json`). Core tasks after the split: 11/11 at both sizes. |
| RQ-4.1 | an author writes how a world plays, and the next campaign plays it | da7b0d66d0 (review fixes d87ad49e41) | the world editor's How It Plays page (`RpgWorldPlaySectionsPanel`, Game Master): the economy, routines, knowledge, pressures and bestiary as forms over the world's own people, places, items, creatures, regions and quests; the draft is kept with the world (metadata `play_sections`, a save names the draft it replaces: 409 on a newer one, 422 naming each error) and published through the library's publications, which write it into the revision's canon after the authored blueprints (`play_section_publication`) and refuse one naming what the world lacks. World Forge drafts empty sections from the lore (`play_section_generation`, deterministic, no model: sellers by role at the world's prices with only its own items, each person's place and goals, public truths told freely and secrets when trusted, the world's pressure entities eased by the quests naming them plus road dangers, creature numbers by threat). Launch readiness: each section `authored` or `derived` per revision (world detail, the editor's tabs, the campaign setup's "How it plays"). Found: release validation read people, items, quests and regions only from authored canon sections, so a lore world (Vesper-9) could never validate an authored section (`lore_rows` gains items and quests, used by validation, authored goods and launch's derived goods); a world written by hand or installed from a bundle (Aurelia) had no way to republish (the repair needed a generation run or imported topics): it is republished as its latest revision stands, its map definitions issued again for the new revision; a repair reused a promotion without the latest sections (it now matches their hash); the prompt registry still listed the deleted item-detail module. Tests: 7 unit, route (409/422), PostgreSQL end to end (Aurelia: draft from lore, save, conflict, wrong shape, unknown person refused at publication, publish, the pinned revision plays the authored price), web 3; browser: Vesper-9 drafted, saved and published from the page (3 s), axe 0 and no overflow at 1,440 and 360 in light and dark. Open: model-written sections (the draft is the lore's inference) |
| F2 part 1 (RQ-6.4) | a turn without its job mirror, its lore pass when nothing changed, its lock's connect, and a document that stops growing | 6ada147053 | the gate (`turn_overhead`, 200 turns per size; `docs/measurements/rpg-turn-overhead-2026-10-25.json`): p95 296 -> 157 ms at 100 KB and 352 -> 198 ms at 1 MB, statements 44 -> 20 (p50; p95 22), world-tick catch-up p95 117 ms (budget 500). What changed: a foreground turn wrote a second, record-only job beside its submission claim (insert, claim, three events, four log reads, completion: a third of its statements) that nothing read; the claim already makes a turn exactly once, and the commit completes it in the turn's transaction (`session/jobs/foreground_turn.py`, the claim carried in `foreground_context`). The scene-lore pass (two bible reads, the world canon merged twice, a materialization: about 75 ms on a scene turn) ran though the bible already covered the scene: a per-process memory of what each bible covers, checked against its stored hash and the world it is bound to, grounds the turn from it (`runtime_lore_store._COVERED`). The turn-order lock opened a connection each turn (about 15 ms): its connections are kept (`turn_order`). The commit no longer reads back what it knows: the delivery record it opened, the response a delivery and a retirement name (checked in their inserts), a turn of a submission it holds open, the maps of a turn that touched none. A campaign grew a kilobyte a turn (1,000 turns: 1.2 MB): the causal world runtime kept every event at about 4.5 KB each, now the last 12 with its initial state rolled forward so they still replay; the calendar's history is a day's 24 entries and the world's events 64; growth is now about 200 bytes a turn and levels off. Found in review: a memory hit returned names where grounding needs the canon ids ("liora fen", not `npc:liora_fen`). Open for F2: the commit still writes the whole document (about 65 ms at 1 MB, most of the 1 MB gap: lz4 compression did not change it), so the 1 MB budget needs the document stored in parts; 100 KB p95 is 7 ms over and statements p95 2 over |
| RQ-8.6 | a campaign carried to another Omnix | ab075d028a | Load Game saves a campaign to a file (`GET /api/rpg/sessions/{id}/export`: a save package, format 8, whose `transfer` section carries what the document plays from: its creation artifacts and bible, its world binding, its local maps and its narrative responses) and imports one (`POST /api/rpg/sessions/import`, `session/persistence/campaign_transfer.py`): everything written in one transaction under the campaign's own id (`save_session_to_postgres` writes inside a caller's unit of work); refused, with what to do, when the campaign is already in the library (its ids run through its document), when its world is not installed (import the world first), and as before for a newer document (503); the turns' history before the export stays behind, the campaign arriving at its revision as its first snapshot. PostgreSQL: an Aurelia campaign played, exported, taken out, imported and played on, its narrations and local map with it; web: saved to a file, and imported into an empty library |
| RQ-2.8 slice 6 | the engine has no world of its own (A4: AL021 at 0) | f184f06c33 | the starter town's last copies in engine code are gone, the bundle (slice 1) being their one source: the location registry and the travel graph read only the campaign's world model (no built-in places or roads; a state without a world names no place); a biography is the world's person (`world_model.npcs` and the session's index, read through `foundation/state/people.py`), or a plain one that claims nothing (the Bran/Mira/Merchant/GuardCaptain table, its aliases and the file profiles are deleted); the schedules and goals seeded into every campaign, the conversation fallbacks (`npc:Bran`, `npc:Mira`, tavern and market topics and lines), the fixture visual maps (`map_fixtures`, `map_hierarchy_fixtures`; a campaign's maps are its world's), the starter climates, the scripted cloaked-traveler fallback narration and the narrators' Bran lines are deleted, and a new game's base before the opening holds only the player's choices (hook, pace, relationship) by key; the narrative engine's handcrafted evidence moved to the tests; found: a topic named its place by id (the location lookup had no state), lore projection titled an item met as a person by its raw id (`healing_potion`), the published-world golden had not been re-recorded after F2's event cap, and the recorded turn path still named the deleted `turn_job_mirror` (now `foreground_turn`); open: process-local state the roadmap added is unreviewed in the register (`turn_stream`, the lore store's memo, world sharing, narration drafts, the turn-order idle pool, map repositories) |
| RQ-9.1 | a player plays the reference worlds for hundreds of turns | 9c07c13dbb | `scripts/rpg_autoplay.py`: a seeded policy player (rest when hurt, eat when hungry, talk, ask about work and wares, travel, fight in the wild) or a model player (`--player route`: Claude Haiku through the CLI, the policy standing in when it gives no usable line) plays Aurelia, Vesper-9 and the starter world through the turn route on a disposable database, and after every turn checks the invariants (health in bounds, no negative purse, no stack below one, the revision never back, no unknown place), a visible line for every accepted turn, server errors and refusal streaks; the report (`docs/measurements/rpg-autoplay-2026-10-25-policy-scripted.json`) has latency overall, by action and over the first and last hundred turns; 500 turns per world, scripted model: all pass, no findings, refusals 0, places 4/9/6, no drift (p50 first/last hundred: Aurelia 107/105 ms, Vesper-9 201/180, starter 94/108); found: Vesper-9's dialogue costs about 560 ms (ask, talk; everything else 170-220 ms), its turn grounding re-merging and re-hashing a large bible each turn (the encountered-NPC sync and the turn snapshot: 0.55 of 0.74 s profiled), an F2 item, where a memo needs the projection's hash to cover its discovery state (a page marked read leaves the hash as it was); the policy player finishes no quests (it never takes a job): quest play is the model player's run, open |
| RQ-2.4 part 3 | the loadout is turns; one ability system (A2: AL018 at 0) | 14f3b52f0b | every loadout action is a structured-action turn through the pipeline: a pack action (as before), an ability used (`rules/ability_use`, in a fight or not: out of one it is paid for and begins its cooldown, its heal heals, what it restores of the hero's own stamina or mana comes back, the rest the story tells, a striking one needs a foe; "use Trail Sense" in the player's words plans it too), one learned (a level's choice, `progression.choose`, so only while one waits), and a hotbar slot set or cleared (`HotbarChanged`, the vocabulary's 51st change; no time, no journal entry); the turn route saves nothing after a commit, and the deferred narration job reports its interaction's outcome without saving the campaign (07c4891ed8); deleted: the second ability system (ability points, Upgrade and ranks nothing read, its effect-op engine writing state only the deleted turn path read, a cooldown counter the reducer overwrote), the world-scale abilities injected into every hero's tree (naming the starter town's factions), and the loadout's crafting, salvage, modifications and inspect, which had no world catalog and no caller on the play screen: 30 modules and some dead names, about 5,700 lines, with the tests of only them; the play screen's ability tree shows the level's choices waiting and offers Learn; its skill threshold is the pipeline's curve (50 x (rank + 1)); AL018 3 -> 0 |
| RQ-0.7 refresh | the turn path re-recorded after RQ-2 | cd23eb6ebe | `scripts/rpg_turn_path.py --write` over the playthrough suite and the published-world golden: 196 modules (was 298; 157 off it since the older path went, 55 measured on it for the first time: the pipeline's rules and turn stages); every state-changing request now enters through the turn route, so it is the one entry point measured (the loadout and the tactical routes' own hooks named functions that no longer exist); the ratchets follow the measured set: AL019 377 -> 181, AL020 248 -> 311, the rise being the newly measured modules' existing reads (168), with no module already on the path above its count; `docs/measurements/rpg-unexecuted-modules-2026-10-25.json`: 171 RPG modules no scenario imports, 288 imported with no function run |
| RQ-1.5 (AL020) | a section's key named once (AL020 at 0) | c85a879af1 | `foundation/state/access.py`: an accessor per section key the lint watches (the document's simulation and runtime state; the simulation's hero, world model, people, presence, quests, fights, survival, economy and travel; the hero's pack and party), each returning what its holder keeps as it keeps it (the same object, or `None`), so `holder.get("player_state")` became `player_state_of(holder)` with nothing else changed: 311 reads in 69 modules by a codemod (one-argument `.get` only), two by hand (a `.get` with a default, a subscript of a holder built two lines up); this names where each section lives in one place, it does not type the sections (that is `sections.py`'s view, which the rules read where they were written for it); a test ties the accessors to the lint's keys |
| RQ-1.5 (AL019 owners) | the document's upgrade is the reducer's one fellow writer | 698005eace | AL019's owners name, besides the reducer (`foundation.state`), the document's upgrade: `session.campaign_state`'s upcasters and the interaction-timeline migration they run reshape an older version's document once, outside any turn, as a system turn with a pinned backup (operator-notes.md), the way AL018's owners name persistence and the commit; they cannot live in `foundation` (an upcaster binds old campaigns to the starter world, a `genesis` module); AL019 181 -> 157 |
| RQ-1.5 (AL019, bookkeeping) | the campaign's bookkeeping is the reducer's | 722eefd68b | a 14th section, `interactions` (the interaction timeline, the sequence and state revision, the recent and last interactions, each interaction's lifecycle), typed in the view, and four changes the commit's bookkeeping now goes through: `InteractionRecorded` (the commit's append), `LifecycleRecorded`, `InteractionPresented` (the narrative engine's projection on the recent interaction) and `InteractionsReplayed` (the event log merged in on load); the modules compute the records, the reducer writes them; `reduce(..., owned=True)` applies in place for a caller that holds its own copy (the commit, the loader), so the bookkeeping costs no deep copy (overhead unchanged: p95 154 ms at 100 KB, 206 at 1 MB); found: a rewind restores the game's runtime sections, so it now leaves the new section, the campaign's bookkeeping, as it is (an earlier sequence reused an interaction id); the vocabulary has 55 changes; AL019 157 -> 136 |
| RQ-1.5 (AL019, rules) | the rules write no state they are handed | d89693f2ae | the fight's turn order is pure (`runtime_turns.next_turn`: the section in, the advanced copy out; the fight rule took it through a throwaway holder); the older stakes functions the fight and rest rules replaced (defeat, attack penalty, rests, wounds) are deleted with their unit tests (the playthroughs cover the same outcomes on the pipeline), and so are the combat core's hero and HP-sync writers only they called; healing reads the party without creating a hero section; the survival and progression normalizers, already pure, name their fresh copy for what it is; found: a pass that took reachability from production code alone flagged 311 names, and deleting 103 of them broke 22 playthroughs (prompt modules the registry names must keep their templates; dialogue routing): reverted, and the dead-code pass keeps the tests as roots; AL019 136 -> 103 |
| RQ-1.5 (AL019, version 9) | what every load added when missing is added once | 862c73d169 | document version 9: its upcaster gives an older document, once, the environment's seed state and a published opening's quest and first actions, which every load used to add when they were missing (and would have added the opening quest back to a campaign whose quest list was ever emptied); a current document loads as stored; the upgrade's code lives in `session/upgrades` (the interaction-timeline migration, the opening's progress, the environment seed, moved out of `world/environment.py`), which AL019's owners now name as the document's upgrade; the causal projection and the lore store's hydration name the working copy they write (the causal tick's, and the hydrated session); the golden's documents differ only in `manifest.schema_version`; AL019 103 -> 80 |
| RQ-0.7 fix | the turn path counts calls, not imports | 35e08124ba | `scripts/rpg_turn_path.py` counted every profile "call", and a module's top level run by an import the turn makes is one: modules only imported during a turn were on the turn path (the older idle, ambient, companion, NPC-reaction, conversation-thread and normalizing modules, none of whose functions a playthrough runs); it now counts function code only (`CO_OPTIMIZED`), as its definition says, with a test; 174 modules (24 off); the older travel graph's route listing, destination resolution and state update, which the pipeline's travel replaced, are deleted with their tests; the process-local register reviews the turn stream, the narration drafts and the turn lock's idle connections; AL019 80 -> 47, every remaining write in a module whose functions a turn calls |
| RQ-1.5 (AL019, load and save) | a turn's load reads the campaign as stored | 951ea53d06 | measured over the playthroughs (1,604 saves, 618 turn loads): the save's ambient normalization never changed a document and its ambient defaults only added an empty list every reader defaults itself, so both are gone from the save; the hero's simulation record, filled from the sheet on every turn's load (130 times, each a campaign's first turn), is filled once instead, when the campaign is created (`new_game._save_created_session`), imported, or upgraded to version 9 (`upgrades/hero_record.py`), with the hero's progression defaults; the published-world golden's opening document is now the hydrated one, and its first nine turns' sheet items carry the store's `category` and `item_id`; open: the map state, which the save integrates from where the hero stands (428 of 1,604 saves), is next |
| RQ-1.5 (AL019, map state) | the world map follows the hero within the turn | cb217ebba9 | the play screen's world map state was projected from where the hero stands by the save's normalization, which the turn's commit does not run: a travel turn stored the previous place's map until some later non-turn save; the projection is pure now (`map_world_integration.projected_map_state`) and a change, `MapStateProjected` (the 56th), which the turn adds after its own when the map differs, and a campaign's creation once; the save no longer touches it, and `world/map_persistence.py` is deleted; the turn's patch records `state/map_state` and the outcome names the location among its changed domains on a travel turn (both goldens re-recorded for that) |
| RQ-1.5 done | A2's ratchets at 0: AL018, AL019, AL020 (and A4's AL021) | b3aadfdd73 | the turn path re-recorded after the load and save no longer reshape a campaign: 170 modules (the hero bridge, the ambient builder and the progression normalizer are off it); the journal step is pure (a new calendar and journal out, the turn's runtime only read); the causal tick's runtime and event log name the working copy they write, which the tick hands the reducer as `WorldTicked`; AL019's owners name, besides the reducer and the document's upgrade, the save (AL018's owners), which keeps the stored record: the immutable seed, the revision an edit outside a turn takes, the manifest; AL019 47 -> 0 |
| process-local state | every RPG process-local value reviewed and bounded | 77737aa1bf | the register named none of the state the roadmap added: the turn stream and the narration drafts (coordination: a turn's events for this replica's subscribers, already bounded and expiring), the turn lock's idle connections (per-connection), the lore store's two memos and the map repositories (caches: each now expires after an hour and has a clear function, `clear_lore_memos`, `clear_map_repositories`), the built-in worlds' source, bundle and revision (unbounded `functools` caches, now the bounded, expiring cache), and the sharing page's GitHub sign-ins (expired ones are forgotten when another starts, 32 at most: they were kept until polled again); `PROCESS_LOCAL_STATE.md` regenerated; the 13 entries still unreviewed are other features' (trading, voice, the speech services) |
| review 1 | the first review loop's fixes; document version 10 | f2a96759d1 | a hotbar slot is an arrangement, not the hero's turn: undo steps over it (`rewind.undo_target`), and it, a rewind, a question back and a level's choice run no quest consequences and no local-map step (`turn/run.py` `_NOTHING_DONE_IN_THE_WORLD`); a rewind upcasts the earlier revision it returns to; an ability aimed at nothing that can be fought is refused with a reason, and an unknown one says so; the loadout route no longer defaults a hotbar slot to 1 and refuses a hotbar assignment without an ability (422 `ability_required`); version 10 does once what each load still did: the hero record (`upgrades/hero_record.py`, moved out of version 9, which is as it shipped) and the narrations still pending from before WP-5.6, retired (`upgrades/legacy_narration.py`); the load no longer re-queues them and a player-turn narration job completes as retired; the owner playtest sheet (`docs/rpg/playtest-rq-9.2.md`) |
| F1 (RQ-6.5 part 2) | the writer is asked once; the CLI's reference model | f2a96759d1 | probed on the route: 13 of 20 fights and 6 of 20 purchases asked the narrative writer twice, and most second answers failed too and fell back to the deterministic prose: the material check read "98 of 100 health" as an invented amount (a fight's lines say "98 of 100 left"; `validation._HEALTH_FORMS`), and the writer's claims named their own scope ("turn:28", "world") where a claim is in its beat's (the writer no longer asks for it); after both, no revision in 15 narrated turns (Sonnet, low effort). Through the Claude CLI, Haiku thinks 6-14 s before its first word whatever its settings (`--effort low` 6-9 s): F1's 2.5 s first narration is out of its reach. Sonnet at low effort answers at once: first narration p95 2.2-2.4 s, complete p95 5.9 s look, 7.8 s arrive, 6.4 s buy (n = 5). The gate scripts take `--model` and `--effort`; the intent eval plays the intent call on the route (`--provider route`) and scores a turn on the reading it ran on |
| F1 (RQ-6.5 part 3) | the writer's claims say less | 8d90136347 | the gate on Sonnet at low effort (`docs/measurements/rpg-latency-route-stream-sonnet-low-2026-10-25.json`, 20 runs a class): outcome p95 under 115 ms everywhere, deterministic turns under 105 ms with no call, one call at most a turn; complete p95 6.1-7.9 s (target 10); complete p50 met for look and buy (5.8 s) but not arrive (7.6) or fight (6.8); first narration p95 2.2-2.4 s, fight 2.6 (target 2.5); a question's answer p95 4.6 s (target 3.0, one unstreamed speaker call). About 60% of the writer's answer was its claims: a required claim's subject, predicate and value are now its ledger entry's (the writer no longer restates them; the response model had no `value`, so a ledger claim with one could never match), and the writer cites evidence by handle (`E1`, `E2`, ...: `writer.evidence_handles`), turned back into ids by the parser, instead of spelling out ids such as `bible:document:lore:published:location-...`; the claims and their checks are unchanged. Probe (4 a class): arrive 7.6 -> 6.9 s, look 5.8 -> 5.2 s, no revision. The operations view's day is a UTC date: `days=1` returned yesterday's turns too, the last 24 hours spanning two dates |
| F2 memo | why Vesper-9's conversations cost twice a turn | 8d90136347 | the policy autoplay (scripted model, 300 turns): Vesper-9's ask and talk p50 397 and 383 ms (557 and 566 this morning, before the load and save stopped reshaping the campaign), every other action 150-300 ms; inside F1's 1.0 s outcome budget. Profiled (six asks): the narrative bridge's turn grounding (`genesis/forge/turn_grounding.build_turn_grounding_packet`) is most of it, and most of that is copying Vesper's large bible: `campaign_lore_store._portable_bible` runs three times a turn (the encountered-NPC sync, the scene lore, the snapshot), each a deep copy (its projection copied, then each part of the copy copied again), and the session's hydration and the turn snapshot's merge and hash copy it again. Not patched: the fix is one read-only view of the campaign's bible per canon revision, built once and shared by the three readers, which is a redesign of the older lore pipeline, not a removed copy |
| A2 (field reads) | no string-key state read on the turn path | 10fbf595af | the scorecard's own pattern (a literal key read off `simulation_state` or `runtime_state`) still found 21 on the turn path, of 14 fields AL020 did not watch (the seed, the interaction sequence and state revision, the calendar and journal, the campaign's rules, mechanics and end, needs, climate, memory, presentation, the causal tick's applied keys, the performance trace): each is named once now (`foundation/state/access.py` `FIELD_ACCESSORS`), and AL020 counts any literal key read off those two names (`architecture_lint._reads_a_state_section`), at 0; the scorecard's turn-path count is 0 |
| review 2 | the second review loop's fixes | 10fbf595af | an agent review of f2a96759d1 and 8d90136347 found no bug and three risks, each fixed: the health forms took any number of a fight line (the wolf's health, a blow's damage, the most a foe has) as the hero's, now only a line that hits the hero says the hero's health; an undo to a revision whose upgrade fails validation was a server error, now refused ("That moment can no longer be rebuilt"); the older idle path's check for a narration still pending read only keys nothing writes since WP-5.6 (the legacy job list, the active-request marker, the per-turn queue version 10 retires), so an old save holding a queued entry suppressed idle ticks for good: the check is deleted |
| W1 part 1 | Aurelia's people keep their days; the W1 run | 071d15a833 | `scripts/rpg_living_world.py` plays Aurelia 200 turns (the role-keyed scripted model, so it is deterministic): a scripted player's round of the village and the guild, a hunt at Skybridge Pass fought to its end, a night at the inn, rest when hurt, a step on the local grid every 5 turns and time away every 25 (`/resume`); every time-passing turn is recorded through the world tick, and the checks are W1's. First run: no person had a routine (the reference world authored none, and launch derives none), so nobody came or went; the world now authors them (`play-sections.json`: each of the ten by the hour, their daytime places as before, evenings and nights their own, with their goals), written by the library's own lifecycle (`author_play_sections.py`: import, save, publish, export; three world revisions, every opening pinned to the third). Found doing it: publishing an author's sections on an imported world downgraded its maps from certified to semantic (`merge_authored_blueprints` replaced a requirement with the blueprint's own even when the blueprint was unchanged), so the world no longer launched; an unchanged blueprint now keeps its readiness. And a world made elsewhere launched without being adopted when its revisions claimed manual authorship (an unsigned origin ledger, the exporting install's): `load_published_resources` now requires a shared world to be adopted here. Now: every person has a routine, presence changes with the time of day (the grove, the village, the guild), returns list only real changes (7 returns), the run replays (every turn's patch and every local map's events); open: a pressure transition in every 50 turns and a visible event in every 20 (below) |
| M2 part 2 | the intent call on the route; what it found | 071d15a833 | the intent eval with the CLI answering the intent call (`--provider route`, Sonnet low; `docs/measurements/rpg-intent-route-2026-10-26.json`): family 0.885, target 0.831, false stateful 2.9%, all short of M2. Found: a question about a deed was done ("what does the local news cost?" bought it, "should I trust the guide?" rolled a check, "would practising help?" practised): `grammar.asked_not_done` keeps such a question to talking, looking or the hero's status whatever the model read, unless it asks for the deed ("can I buy...", "Liora, could you...", "please"); "I make my way to the village" used Make Camp (an ability was read by any word of its name): an ability is read by its whole name; the eval scored the starter world against its old ids (the market scene's setup led to the Northern Road, which the resolver read as "the market" from its region's slug, so its items were played away from Elara and her wares): the catalog names the bundled world's ids, the scene goes to Market Square, an unlisted id is named by its last part; and a family is scored by the mechanic it names (inspecting is looking at a thing, asking and declining are talking: the intent call has no separate families for them), the exact label reported beside it. Rerun pending |
| RQ-2.10 (names) | what no entry point reaches inside the modules that stay | 6797790065 | the symbol-level reachability pass (every current test a root) found no dead module but 910 dead top-level names in 68 live modules, 12,176 lines: the older idle, ambient, conversation-thread, NPC-reaction and world-event machinery, still imported but none of it run. Deleted with their imports and `__all__` rows; that left 54 whole modules dead (the idle resume and delivery path, the conversation threads, director and topics, the companion acceptance, the older item and party state, the NPC presence, schedule, knowledge, goal and history state...), deleted too: 14.6k lines in all. Two legacy tests went with what they tested (the living-world reactions functional test, which loaded the older ambient modules by file path; the NPC-initiative and party-eligibility units), and the overhead gate's world-tick case measured the older resume catch-up nothing calls any more (its clock ran 490 minutes backwards): it measures the player's return, a `world_tick` turn. Kept: the two caches' invalidation hooks the process-local register names (`clear_lore_memos`, `clear_map_repositories`), and a re-export other modules read (repointed to `foundation.safe_values`). Every RPG module imports, every test collects, the architecture metrics match HEAD's |
| D1 | the 1,000-turn replay | 6797790065 | `scripts/rpg_living_world.py --turns 1000` (`docs/measurements/rpg-living-world-1000-2026-10-26.json`): 1,008 turn rows (the player's 1,000, the document upgrade and the openings), every one replayed from the campaign's snapshots and patches to its stored `state_hash_after`, no chain break, the replay reaching and matching the current revision; each of the 4 local maps rebuilt from its event log to the grid as stored. With AL013's turn-path scope at 0 (no unseeded randomness, `uuid4` or wall-clock read), D1 is at target |
| review 3 | the third review loop's fixes | 5df37554ee | an agent review of 071d15a833 and 6797790065: the readiness merge and the deletion were sound (every import and dotted string resolves); fixed: a question about a deed was still done when its first word was skipped as a name ("where can I buy bread?" bought it) or it said "please", and a command or request ending in "?" was cut to talk ("attack the wolf?", "could we buy some bread?"): `asked_not_done` now takes a question only when it opens with a question word, after a short name set off by a comma, and knows "can we", "could we" as requests; a world made elsewhere could still be played unadopted by importing a campaign bound to it (RQ-8.6) or binding a campaign to it: both now require adoption (`rpg_campaign_world_not_adopted`); `layers.toml` no longer names the deleted `rules.ambient_intent`. Noted, not changed: adoption is the world's, so after it a launch may name the bundle's own release (the same canon the adopter accepted) |
| N1 part 2 | the narration gate on the route; what it found | cb70b4792d | the narration eval on Sonnet low (900 turns, judged; `docs/measurements/rpg-narration-2026-10-26.json`): contradictions upper 0.6% (target 2.0%), no leak, no failure, but correct speaker 0.905 (lower 0.871), near-duplicates 35% and only 368 turns with a speaker. Most of it was the eval: it played one script per world that never looked at the game, so a fight that began kept every later word answered by "you are in a fight" (149 starter turns), and once people kept their days a word for someone gone home was told they were away (129 Vesper-9 turns); it now fights a fight out, passes over a word no one here can answer for one of the scene's who can, and plays 13 words for 2 other turns a visit (601-706 speaker turns of 900 in scripted runs). And the game: a word for someone of Vesper-9 ("talk to Juno") whose line the model did not write, and a hypothetical about someone absent, were a server error (`invalid_speaker`): only `npc:` ids counted as people (Vesper-9's are `ent:actors:...`, and were rewritten to `npc:ent:actors:...`), and the planner made a dialogue beat with no one to speak it. A world's own people are persons by their ids (`narrative_engine_bridge._npc_identity`), and a dialogue no one here speaks is planned as the action it is. Rerun pending; the judge is uncalibrated (the owner's 150 labels) |
| M2 part 3 | the intent call's reading is planned | 5be2ba11b1 | the rerun after part 2 (`docs/measurements/rpg-intent-route-2026-10-26.json`): family 0.974 (lower 0.964, at target), target 0.899 (lower 0.878), false stateful 1.3% (upper 2.3%). Found: a reading the intent call chose was planned only if its confidence passed the grammar's bar (0.8), the model's own being its own (it chose "examine my knife" as looking at the Iron Dagger at 0.6, which played as a free action): a decided reading (`intent.decide`: above its trust, no close rival, aimed at what is really here) is planned (`plan_action(decided=True)`). The eval scores buying the thing an offer sells as buying the offer. Of the 12 false stateful turns most are labels to check (the held-out set is model-labelled, pending the owner's spot check): "use the lantern bread", "I want to sell my torch", "wield the torch" and "could I get a cot?" do what they say; a search or a careful watch practises a skill, and asking for stories may offer a quest, as designed. Rerun pending |
| Q-10, Q-12 | the world answers its pressures; a person's line streams, without the speaker's secrets | 340299b33a | Q-10 (`world/pressure_effects.py`): a rising pressure (escalating, volatile) that has escalated is answered by the world. It moves as a contained one does, is held contained until it has fallen `WORLD_ANSWER_SPAN` (10) below its escalation threshold, and is then active again, so it stirs and can escalate once more. The hero's levers push it as before. Aurelia's author wrote its five pressures into `play-sections.json`: the echo-beasts (62, escalating at 78), the crown's unrest (70, escalating at 78), the Ashen remnants (52), the Memory Loom (40) and the Skybridge storms (70, at 86). The bundle was regenerated through the world library's lifecycle. Q-12 (`session/turn/dialogue.py`, prompt version 3): the plan's `must_never_reveal` is no longer sent to the model. On a turn the play screen follows, the line streams to the turn's draft as `Speaker: "..."`, as narration does. The intent eval no longer counts a quest someone newly offers as a change the hero made (only taking it is). A question about a place elsewhere ("what is the pass like?") is no look at it: a question keeps a look only at something here. Gates rerun next |
| F2 part 2 (Q-13) | the campaign document stored in parts | 7c502001b1 | The gate (`turn_overhead`, 200 turns per size; `docs/measurements/rpg-turn-overhead-2026-10-26.json`) moved as follows. Player-turn p95: 156.7 → 146.8 ms at 100 KB (inside 150), and 197.9 → 189.4 ms at 1 MB. Persist p50: 41.0 → 29.6 and 72.2 → 43.5 ms. WAL per turn p50: 168 → 96 KB and 186 → 97 KB. Statements are unchanged (p50 20, p95 22). How it works (`foundation/persistence/document_parts.py`, migration 0186): the document is stored as its head (`state_jsonb`) and its parts (`omnix_rpg_campaign_parts`). Each entry of a top-level section that is 4 KB or larger is a part, and a write stores only the parts it changed. A part equal to its stored self is neither serialized nor written. The commit writes its parts in the statement that writes its head. `manifest` and what SQL reads in place (`HEAD_PATHS`: the summary trigger, the launch gate, the seed, the harnesses' map instance) stay in the head. The document's hash is versioned: `e1:` hashes the entries' hashes, so a commit hashes only what changed. A hash written before is the sha256 of the whole text and stays valid in history: the replay, the snapshots and the audit check either scheme. A campaign stored whole loads as it is and is split at its next write. A part a whole-document write overrides is stale and is rewritten or removed. Found on the way: a JSONB aggregate of the parts rebuilt every part on each read (72 ms a turn at 1 MB), so parts are read as JSON. Passing part bodies as a text array made psycopg escape them by regex (6 ms), so they are sent as one JSON object built from the texts already serialized. Also, the runtime-retirement test compared a loaded scene whole, though loading fills in its environment context (failing at HEAD too). Open for F2: 1 MB is 39 ms over budget. A turn reads the whole document twice, at its load and under the commit's lock (about 20 ms each), and the reducer copies it whole for each batch of changes |
| M2 part 4 | what the intent gate found: a gift, a remark, someone away, a place further off | 08f5214e9e | The rerun at 340299b33a (`docs/measurements/rpg-intent-route-2026-10-26.json`) scored family 0.918 (lower 0.901), down from 0.974 at cb70b4792d; target 0.897, false stateful 1.7%. The drop came from 5be2ba11b1: a reading the intent call decides on is now planned at the model's confidence, which exposed what nothing owned. Giving had no mechanic, so the call's nearest family was carried out: "give my iron dagger to Liora Fen" dropped it on the ground, and "give my trail rations to Elara" sold them. A remark said to no one with three people present ("I smile", in the docks) asked which of two people it was for, and "such white walls" looked around. "I attack Dr. Kade", with Kade away at that hour, was "nothing comes of it". Fixed. Giving is the inventory rule's (items-and-rest.md; `rules/interactions/items.give_item`): the item leaves the pack, the receiver, who must be here, trusts the hero +5, an unnamed receiver is the one person here or the game asks, and a gift is no sale. The intent call can read `give`. A remark's intent reading may say whom it was for ("I greet the union leader"), but it is no look, and two people it could be for is no question: it is said to the room. Attacking someone the world knows who is elsewhere says "{name} is not here", as talk does. New: a place further than one road is set out for (time.md; `session/turn/travel.py`): the first road of the shortest open way, a road a turn, so each place on the way is arrived at as any other; only a place no open road reaches is refused (it was refused at two roads away). "Take off my bread" is no order of the bread on sale. The eval's docks catalog lists exits the world does not have (Tidebreak Docks reaches only the Null Chapel and Black Rain Station). Rerun pending |
| F2 part 3 | a turn reads its campaign once | 9f5c9e3b46 | A turn read its whole document at its load and again under its commit's lock (about 20 ms each at 1 MB). Each process now keeps each campaign's last stored document (`rpg_repository._KEPT`: 16 campaigns, 15 minutes, registered). A read whose row still has the kept revision, hash and creation gets the kept document, and the database sends none. The commit keeps what it wrote, assembled from the texts it wrote and the parts it left. Readers get copies; the commit, which only reads, gets the document itself. Profiled at 1 MB (30 turns): a campaign read went from about 20 to 2.8 ms, the load from 29 to 13 ms, and persist p50 from 42 to 25 ms. Found by the published-world golden: the game iterates parts of the document in the order JSONB returns its keys (shorter first, then bytewise), and a kept document in sorted order changed who acted first in a fight. Reads, kept documents and assembled parts now all keep JSONB's order, including the sections parts are put back into, which Q-13 had been appending in aggregation order. The reducer and the turn's bible merge copy by pickle, and the snapshot's content hash copies nothing. The F2 gate rerun is pending a quiet machine |
| M2 part 5 | the intent gate after part 4; people called by what they do | f8cec3ebcf | The rerun at 93471cfc36 (`docs/measurements/rpg-intent-route-2026-10-26.json`) scored family 0.953 (lower 0.939; it was 0.918), target 0.918 (lower 0.899), false stateful 1.8% (upper 2.9%) and missed stateful 11.4%. None is at M2's bounds (family and target lower ≥ 0.95, false stateful upper ≤ 1.0%). What is left is mostly labels for the owner's spot check. Eating bread when told to use it, putting a dagger away (unequip), selling a torch, and "could I get a cot?" all do what they say. A world contradicts its labels too: the starter town's Mira is now its "curious local informant", not "the serving girl". People are often named by what they do: "the barkeep" did not reach Bran, the innkeeper. A world's people now carry author-written `aliases` (world-author-guide.md), read by the grammar and the intent call; the Market Road names Bran "the barkeep", "the bartender" and "the tavern keeper". The rest are Vesper-9's items asked about by name ("what is the smartpistol?") and its groups ("the union"), which its world does not list as entities in the scene |
| review 4 | the fourth review loop's fixes | f8cec3ebcf | An agent reviewed 5be2ba11b1..93471cfc36. Fixed: (1) a streamed line had no timeout, token cap or thinking-off, because `generate_stream` dropped the options; the stream now takes the line's own options and its limit, as `generate` does. (2) With `must_never_reveal` gone, an author's description or goal that repeats a secret still reached the model, now streamed: what the writer is told leaves out any sentence or goal that repeats a secret. That check now catches every word of a short secret ("keep the shrine word Heronglass"), which the line check had also missed. (3) Gifts could be farmed for trust: a gift warms someone only while their regard is under 25. (4) A question between readings named a gift as the bare word "give". (5) A campaign deleted and made again under its id, revision and hash could be read with the kept parts' layout, and its next commit would leave out its large entries; the kept version now includes the row's creation. (6) The absent-person refusal matched names by substring ("Kit" in "the kitten"): both person lookups match whole words. Kept as designed: a part whose only change is 1 becoming 1.0 or True inside it is kept as stored, as the turn's patch keeps it (state_delta's equality) |
| A4 part 2 | the starter town's last words in the engine; a dialogue contract in no world's words | 2329f2cd2b | The static scorecard for 2026-10-26 (`docs/measurements/rpg-scorecard-2026-10-26.json`; the baseline is 2026-10-23) still counted 20 world-specific names in `rules`, `world`, `session` and `narration`; AL021 had not seen them. They are now 0. Its other ratchets moved as follows. Broad excepts: 439 → 247. Contract-bypass imports: 910 → 614. `deepcopy` calls: 1,450 → 243. `dict[str, Any]`: 9,563 → 4,300. Nondeterminism calls: 68 → 45. Save call sites: 34 → 7. String-key state reads: 1,012 → 185. Web files over 600 lines: 5 → 0. Word lists: 115 → 75. Python files over 1,200 lines went from 1 to 2: `edge/api/web_contracts.py` (1,245) and `genesis/forge/runtime_lore_materialization.py` (1,218). Two of the names were behaviour, not text. The narration path's dialogue-quality contract had been fitted to the starter town's benchmark. It required words of every world's people: "old road" and "regulars" for business, "caravan crews", "common room". When a line lacked them, the narrative writer asked the model again, a second call. On any other path, the line was replaced by the innkeeper's own words, with `is_bran` branches. A mode now guides the writer and requires no words; only an absent person's "not here" is required. A fallback line comes from the speaker's own public biography, and no longer carries "Speaking plainly", the filler the writer is told never to use. The rest were word lists (`elara fussing`, `from bran`, `the rusty flagon tavern`) and comments. The narrator prompt's example id is now `npc_innkeeper` (version 2). The legacy demo preset's id moved to `genesis/worlds/builtin_worlds.py`, which owns the bundled worlds. The starter benchmark itself (`edge/dialogue_quality_benchmark.py`, a local qualification fixture) keeps its own expectations |
| playtest 1, review 5 | Aurelia played as a player, the first session | 02627d2e21 | The play routes on a scratch database, every call on Sonnet low (`docs/rpg/playtest-aurelia-2026-10-26.md`, session 1). Fixed: a first sentence's question and a name first read as speech; the party panel shows the sheet's party; the dialogue plan knows the hero's quests and where each goes on; a registrar offers work; a finale is offered last; every world quest can be offered; a level's choice is suggested; a hero's skills are their world's kind; the author's "the protagonist" is the hero. An agent review's fixes in the same commit. |
| playtest 2 | a fresh campaign, the wolf contract, a night at the inn | 835946e514 | Session 2. Fixed: a hunt for a creature by name begins its fight; a hunt with no place points at the nearest wild places; "sale" brings wares; the plan quotes the price charged; no quoted quest titles; a name and a comma read the words after as their own command; "I'd like" buys; an offer's article inside a sentence; a night's sleep lasts until morning; a quest done earns its giver's regard; one name-in-passing helper. |
| playtest 3 | the whole campaign, to the gate's fate | 52d63da5be, 3edea0ad3c, 385da475f2 | Session 3: Aurelia played to its end (six quests, level 7, Liora and Vael, the Hollow Archon, the gate a guarded bridge). Quest steps are a play section (steps of ways of conditions, a giver, a deadline, a way's telling; a companion condition); Aurelia's author wrote every quest's steps and its creatures' numbers (its balance bands all inside); a place no road reaches is joined to the roads; the plan says what the hero's words do now and who the hero is; waits as the words say; goods by the count; skills count in a fight and companions fight as their calling; the card shows a foe's health; a foe's health is no invented claim; suggestions from the quests' steps; a fight won together brings companions closer. |
| review 6 | the sixth review loop's fixes; Vesper-9's kit | cf36cd4bae | An agent review of the three playtest-3 commits found nine defects, each fixed: a quest offered on one shared word (the finale on "should"); a foe's numbers passing for the hero's health; a draft from before quests were a section stripping the canon's steps; a vocative replacing the party command's own target; a price read as a count; a check's target limited to people; wait lengths past the cap; first names matched as prefixes; any equipped item choosing the weapon's skill. A short Vesper-9 session: its hero carries a future world's kit and the build's purse, and its opening quest says what it asks. |
| review 7 | the seventh review loop's fixes | 13b21507b7 | A finale asked after in its own words is offered; a clause pointing at a foe may give its health; a coin in an offer's name is no count; "until tomorrow morning" waits for it; the weapon held chooses the skill; a fantasy's words name its kind first. |
| review 8 | the eighth review loop's fixes | 8b0918183b | A finale is offered by its name alone, never for a newcomer's questions; a clause marked as the hero's holds to the hero's blows; "until tomorrow" and "wait for dawn" wait as said; a count goes with the offer's head word; every -punk but steam's names a world to come. |
| gates | what the narration pilot and the intent gate found | a1a5a21b3e, c29f269f60 | Narration pilot (Sonnet low, 120 turns): near-duplicates 0%. A question aloud about someone here is theirs to answer; a close look is planned without the intent call; things and callings answer to their other names ("my knife", "the barkeep"); a decline goes to the person named. Intent gate at e78e10bd9f: family 0.981 (lower 0.971), target 0.940 (lower 0.923), false stateful upper 2.17%; the 22 disputed labels are listed for the owner. File-length ratchet: two long files split. |
| A4 | no world's names in the engine | e78e10bd9f | AL021 and the scorecard's count at 0; the player and author guides tell what the playtests added. |
| lore worlds | a world written as lore plays its lore | 46fb76145c, dfa6815f9e | Items and groups read from lore topics; a role cut where its verb begins; titles name callings ("Dr." is the doctor); groups answer questions. The golden's document hashes only. |
| Aurelia content | gear, Valecourt by day, the voice named | db8fd00287 | Aurelia's authored economy: Captain Rhea's and Hollis Brask's weapons and armour, Brindle's Arc Baton, the Ashen Oathblade as the bridge quest's reward, Aether Shards as loot. Valecourt's foundry master and engine warden by day; Elyra names the phone's voice (the Unfinished Call). A world item's slot and numbers reach the pack bought, rewarded or looted; buy-back types are honoured; an unnamed sale goes to the one seller dealing in the thing. A speaker's own name asks about none of their facts or wares. Golden: document hashes only. |
| A1 | contracts for rules and foundation | 97b262c215 | The 2026-10-29 scorecard counted 623 contract-bypass imports against 614: nine added in the playtest work. `rules/contracts.py` and `foundation/contracts.py` name what the contexts above read; back at 614. |
| review 9 | the ninth review loop's fixes | 9818f0e5e9 | An agent review of 13b21507b7..db8fd00287 found seven defects, each fixed: a close look printed a lore world's hidden truths (the lore reading now keeps them out of public text, and the look filters secrets); "drink some water" drank a Healing Potion and "drop your weapon!" dropped the hero's (a thing's kind names it only as the hero's own); a price question went to whoever was first here (the offer's seller answers); a question to the one the hero talks with about someone else went to that someone; a buyer named by a word of their name, or someone named who buys nothing, sold to another; counts past a hyphen or an "of"; a foe's health named with "your" elsewhere in the sentence. |
| review 10 | the tenth review loop's fixes; M2 at 9818f0e5e9 | c87fa4bd90 | An agent review of 97b262c215 and 9818f0e5e9 found nine defects, each fixed: a lore world's hidden truths still reached the lore panel and the narrator's evidence through its canon's facts and pages (one filter now, `rules/secrets.py`: every sentence telling a secret leaves everything but the secret's own field, at launch, on the lore panel and in evidence; document version 11 cleans a campaign's stored world model); a companion spoken to blocked a sale; a name at the end of a question was overridden by the dialogue focus; a scene's word let a claim of the hero's health pass; an unrelated offer was swapped in for a carried thing; "drop your dagger!" dropped the hero's; a name's own number was a count; the secret filter dropped sentences sharing only small words. M2 at 9818f0e5e9: family lower 0.975, target lower 0.943, false stateful upper 2.17%; the target misses' classes fixed (offers by their service, places by their kind, a group's leader, a title before a surname, a place before a quest of its name, "remind me"). Golden: document hashes only. |
| gates | the narration gate's findings | e3a277655d, e9c958f90d | Aurelia's quest offered in conversation passes (the scenario checked a status, where an offer names who made it). N1 found five failed turns (a close look at someone away) and a question put to someone by name first answered by another; both fixed. |
| RQ-9.4 | the final scorecard | 2e9628b277 | `docs/measurements/rpg-final-scorecard-2026-10-29.md`. At e9c958f90d: M2 family lower 0.965 and target lower 0.969 (met), false stateful upper 2.17% (the owner's 11 labels); F2 p95 148.1 ms at 1 MB (met), 22 statements against 20; F1 not met (model time); N1 contradictions and near-duplicates met, correct speaker lower 0.922 (its cause fixed since). Twelve of nineteen areas Strong or better; four of the seven Fair wait only on the owner. |
| review 11 | the eleventh review loop's fixes | 828b15bdc8 | An agent review of c87fa4bd90, e3a277655d and e9c958f90d found ten defects, each fixed: the secret filter blanked the starter town's quest objective, a pressure and a public fact (an author's text now tells a secret only by repeating five of its words in order; the version 11 upgrade cleans descriptions only; a search index's "secrets" entry is no secret; a line break ends a sentence); a name at the end of a question never read (the raw text is read); a buyer named before "want to sell" was lost; a foe's whole name failed the health check; "remind" made orders questions; service words outranked the person asked about; "the captain, Brindle" lost the captain; the filter cost ~45 ms a narrated turn (cached by content hash, registered); place kinds, group leaders and two counts misread. Golden: document hashes only. |
| review 12 | the twelfth review loop's fixes | d61953a4c6 | An agent review of 828b15bdc8 found nine defects, each fixed: runtime scene lore sent a place's whole entity, its hidden truth with it, to the model (`rules/secrets.for_the_model`: no secret field, no secret sentence); a later word of a name took a price question from its seller; a purpose after the buyer ("to pay Liora back") named a buyer; a foe's leading word ("the sky", "the echo") let a claim of the hero's health pass; a name ending a later clause took the first clause's question; the evidence cache could serve a copy older than a discovery (keyed now by the document's digest, holding only the filtered copy); an offer sold elsewhere answered to a word of its label; "The main interchange" lost its kind; "two of the three" counted three. |
| review 13 | the thirteenth review loop's fixes | 3fa115bd7d | An agent review of d61953a4c6, against its parent, found six regressions in review 12's fixes, each fixed: "N of the" counted anyone's ("a torch for two of the miners"); news of something named in part lost its subject; a struck person named by title ("the captain") failed the health check; a "to" before the selling named the buyer; "what happened then, Orik?" lost its listener; "who sells broth?" lost the offer sold elsewhere. Kept on purpose: a creature named by a leading word alone ("the bandit" for a Bandit Archer) still sends the narration back, since "the sky" for a Sky Manta would let a wrong figure pass. |
| review 14 | the fourteenth review loop's fixes; the loop closed | 8b7d1d7917 | A narrow agent review of 3fa115bd7d against two baselines found one regression and four small gaps, each fixed: a name after a semicolon's clause lost its listener; "where can I get broth?" lost the offer sold elsewhere; news "about the open road" took Naia of the Open Hand (a name in part only by its last word); pawn/offload/trade anchor a sale; "your body" is the hero's. The review loop stops here: its last rounds found fewer and smaller defects, the last of them phrasing cases. |
| M1, M2, F2 | Vesper-9's play sections; the intent labels; one statement less | cb3f35fb68, (this commit) | Owner decisions (2026-10-29): the eleven disputed held-out labels are stateful (the set re-frozen), and Vesper-9 gets authored play sections. Its bundle now carries `lore-additions.json` (Ines Okoro, a guide who joins; Pell Sato, a platform vendor; Dex Marlowe, a bunkhouse keeper; the Stim Patch and Ration Bar) and `play-sections.json` (an economy), applied by `materialize.py`: the playthrough suite has no strict xfail left. The harness imports a world again when its bundle changes. A covered narrated turn builds its bible snapshot from the row kept with the coverage (look and buy: 22 statements to 21). |
| S1, T1 | A narrated turn runs as its own workspace; the tests the evolution roadmap left behind | (this commit) | The narrative response, delivery and retirement adapters are built once a process and each kept its first caller's tenant, so with accounts a second workspace's narrated turn ran as the first's and failed with a 500. Each now asks whose request it is (`test_narrative_adapters_follow_the_tenant.py`). The tenant isolation, published-world and play-section integration tests pass again: they read every typed line through the intent call (EV-9), take Orik's free first night (EV-1) and expect the sections EV-1 and EV-2 added. Seven routes and `rpg.game_master` joined `RPG_ENTRY_POINTS.md`, and 135 typing errors in the RPG were fixed without changing behaviour. |
| U1 | The play screen redesigned: the page does not scroll | (this commit) | Story and composer fill the screen; a compact hero and goal on the left; the map, who is here and the paths on the right (`here` in the player view, what looking around says); Pack, Character, Journal and World on a bar with one panel at a time, in place of 14 always-open tabs; a fight's board takes the stage; 1 history replaces 3 logs. Found on the way, all on main before it: since 6ada147053 the turn route returns no job and the client called every typed turn failed and never reloaded the campaign (the stale place, stats, pack and "No turns yet"); the grid was not refreshed after a turn; the story did not follow its newest words. Core tasks: baseline 6/11 at 1,440 px on main, now 12/12 at 360 and 1,440 px (Haiku low), axe 0 with each panel open. The gate now seeds its world, plays Aurelia v2's three-step quest and fails if the page scrolls. |
| Invented people | An id is not a person | (this commit) | `npc:he_(unspecified)` and `npc:helix` (a group mistaken for a person) are the July engine's, kept in one campaign's history and lore and on no one's present list, and the turn pipeline refuses such targets. But the current engine still filed things as people: `_npc_identity` makes an `npc:` id from an item or an offer (`npc:iron_dagger`, `npc:orik-stonewake:meal`) and the lore projection wrote each a "Local NPC" biography. Now someone no record names and the world does not have gets no biography, and does not speak (`build_plan`). Golden re-recorded: `document_hash` only, 18 turns, from the first purchase on; those biographies are gone, and responses, facts and changes are the same. Not changed: `_npc_identity` still makes those ids, and the July campaign keeps its old entries |
| Maps (Q-15) | A world's maps drawn in code at four levels, and its atlas read from the lore | `d11f6dec3a` (2026-12-05) | `docs/rpg/design/maps.md`. The world, each region, each town and each room the hero has been in are drawn in code from the world's atlas (terrain, sea, regions, what each place is) and its seed, in the world's art pack (village or cyber); the map dialog opens at the deepest map the hero may open (`/map-chain`), a breadcrumb names each level, browsing changes nothing (`enter` refused on a drawn map; travel stays a turn), an unvisited room is refused (403 `map_not_visited`). A world's author asks the World Forge's model to read the lore into an atlas, previews it, and adopts or discards it (world metadata `map_atlas`, `map_atlas_proposal`); a new World Forge world gets one after publishing (tried once). A review found and fixed: a town the hero had not heard of opened in full (now 403 `map_not_known`); a drawn map's action could save a move outside a turn on a campaign kept as `state.world_graph` (now a turn, or refused); drawn definitions were cached as immutable and never fetched again after an adopted atlas (now revalidated, and the viewer refetches on a newer revision); the preview drew places without their services and the derived plan with tags campaigns lack; the atlas source missed campaigns bound through `world_binding`; the drawings' cache key missed where the hero stands; a crowded region stacked places on one point; a failed atlas could be retried on every wizard step; bundles carried the author's pending proposal. A second review of the fixed code confirmed them and found more, also fixed: a failed drawing broke every map of its campaign (it now falls back to the older maps); every move redrew the world (the drawing is now kept by graph, seed, atlas and lore, and a move builds only the hero's view); a known town named buildings the hero did not know (hidden); a browser could keep an old definition an hour (campaign maps are revalidated); the atlas routes that change a world need `rpg:author`. A third review of the final code found, and it was fixed: World Forge's launch step waited on the atlas call with no word on the progress (the step now marks the atlas pending and returns `maps`, and the next step makes it; the Maps panel says the maps are being drawn); a stored proposal could be overwritten by its own error if reading the state back failed; a first draft that took any world-graph place as a travel turn would have refused older campaigns' fixture-map moves (dropped). The owner then found a Vesper-9 campaign drawn as a green village of nameless landmarks, its places not opening, and an opening's rooms in a region called "World": the lore reader knew only the authored revision shape, not the one the app publishes from lore (bare place ids, entities), and missed the world's genre (so the author's preview and Generate failed on such worlds too). Fixed: both shapes read (public text only); a cyber world's districts are urban; a venue with no town is a site with its own inside under its district; regionless rooms stand with their place. A review of that fix found, and it was fixed: the city rules also took the towns of fantasy regions whose lore mentions a city (now a cyber world's alone); a lore region with no summary could pass its hidden truth to the atlas model (region summaries are public text); docks read as a venue and a nightclub as a market; a hero in a venue's own room got no map; an unreadable revision was a server error (now 409). A re-review of those fixes found, and it was fixed: a room under a venue's room was not inside it, while the venue's outskirts (or any place whose id extended it) were; a proposal could make a venue's room a venue; a site word in a city place's name beat its own role ("Spire Lounge" a tower); a club's outskirts read as a club. A venue's rooms are now exactly `{venue}:interior` and under it, one rule for derived and checked atlases. A last review found, and it was fixed: a proposal could still make such a room a building of another town (a venue's room is now always its plain site); dropping "dock" from the role words had changed fantasy worlds (it stays; only a city's table leaves it out); a part's own words lost its parent's name inside other words (whole words only). A further review: a building could be left in a room that stopped being a town (hosts and venue rooms are now settled together until stable), and a cyber place outside the city districts read its kind and role from different tables (fixed). The owner found the play screen's map card empty: it never drew a map; it now draws the map of where the hero stands (a review then found and fixed: the card's drawing shared a clip id with the dialog's and could cut the open map off; it flashed back to its label on every move; it could keep another campaign's map after a switch). The owner then asked for level buttons rather than wheel steps (Zoom out / Zoom in toward the hero), a double click to open a place's map, the map dragged from anywhere (a place too, and the fitted map), the wheel no longer scrolling the page behind the map, and better art: rooms now have depth (lit wall tops and shaded faces, soft shadows, firelight and neon pools, floor wear, detailed furniture), world and region maps a relief shadow and a vignette. Off the turn path: the published-world golden matches unchanged. Gates: RPG Python suites with the prompt, system-map, metrics and permission tests 2,151 pass; web 630 files, 3,549 tests after the map controls and art (the Python suites were not rerun for those web-only rounds); typecheck, build, ruff, architecture lint pass. Metrics: the map caches are bounded and inventoried; ratchets still under baseline but up: word lists +6 (`map_atlas.py`'s fallback reading), contract-bypass imports +13, broad excepts +6 (the fallbacks). Open: a coast region's own map has no sea; on the world map a region's name can sit near a town |
| Map design (Q-16) | A building's inside designed from its description by the model, all five phases | `d11f6dec3a` (2026-12-05) | `docs/rpg/design/maps.md` (Q-16). A spike ran five places through Haiku, Sonnet and Opus 5.5 (shape format held for all; Sonnet 5.5 at low effort chosen) and showed the layout dropping big centrepieces. (1) The interior assembler takes an `InteriorPlan`: centrepieces first, the building grows to fit; every role's own interior byte-identical over 40 seeds. (2) Designs are checked (`map_interior_design`) and stored outside the campaign document (migration 0215, world or campaign scope, claimed, tried twice). (3) The web draws designed pieces in the art style's materials. (4) The design call (`map_interior_authoring`, prompt golden) runs off the request the first time a described building is drawn; the role's plan stands in, marked pending, until it is ready. (5) Round buildings and four new floors. A review's findings are fixed: a claim a stopped process left is taken again, a failure waits 15 minutes before its one retry and no model to ask uses up no try, an oversized number or stored size cannot break a design, a designed piece stays inside its box, the library's order is fixed, and every role's own interior is pinned to its revisions from before plans. A second review's findings are fixed: an account limit uses up no try, and a finish only lands on its own claim. Redesign (owner, 2026-12-05): a player may have a designed inside redesigned for that campaign only, with an optional note to the model (cleaned, 300 characters, a wish that never changes the rules); the shown design stays until the new one is ready or if it fails, and one undo brings it back (migration 0215 holds the note and the replaced design). The author's preview: World Forge's Map page draws each building's inside with the world's design (opening one designs it, as a campaign's first visit would), and its author may redesign it with a note, and undo, for every campaign of the world but one whose player redesigned the place itself; with no model to ask, no place is marked as on its way. Gates: focused RPG unit tests, the PostgreSQL design-store tests on a scratch database, `drawnLevels.test.tsx`, the web build, ruff, architecture lint (no new findings) pass. |
| Dynamic quests (Q-17 to Q-23) | The game master's own stories, made from a conversation, and a quest log the player manages | `80733a77a4` (2026-12-06) | `docs/rpg/design/dynamic-quests.md`, all four steps of its build order in document version 18. (1) The log: search, a status filter, and set aside, take up, abandon (the giver's regard -10), archive and bring back, each a card; at most 2 stories under way. (2) Steps may ask for a thing given to someone (`give`, `ItemRemoved.to_npc`), a fact holding (`fact`) or someone's regard (`regard`), in the editor too. (3) A pledge on a speaker's goal (the reading's new `pledge` slot) or a shared knowledge fact its author marked a hook notes a lead (never from a companion or someone a taken-up quest needs (the giver of a quest still on offer may give one, since b69ef2792e), in a fight, past the day's limits, or where the author switched stories off: How It Plays has the switch); a job asks the default model for a package, which `rules/quest/story.py` checks all or nothing and folds in as ordinary changes, held until its giver is with the hero; the truth stays the keeper's secret until its reveal stage; endings select by the story's own facts and carry fact effects; `fail_when` and stage deadlines fail it; every exit (player view, `game` payloads, turn outcome, Hermes, replay) shows only its stages done and the current one's ways. (4) A chapter's end waits a day for the next chapter, else ends as its facts select. A review agent's findings are fixed: story job keys now carry the session (two campaigns of one world shared a job); the game master's facts may not set a story's own; a non-finite number in a package is refused rather than raised at load; a set-aside story's next chapter comes back set aside; a never-offered story's expiry is not on the outcome card and its id names nothing of it; only the places of the stages shown are named; no lead once the day's events are used up; a heard rumour of a hook makes a lead; leads are trimmed by revision; a revealed secret leaves the lore layer's copy; a chapter's job is keyed by revision, so an undone chapter's end asks again. Gates: RPG unit and prompt tests 756 pass, RPG suites 1,078 pass, playthrough 180 of 180 (a new story playthrough: a pledge to Orik becomes an offered story, the play screen never sees its truth); the published-world golden changes only its 32 document hashes, each equal to the old one once version 18's additions (`schema_version`, `direction.leads` and `stories`, quest rows' `archived`) are removed; prose and production-turn goldens unchanged; `test_mechanic_owners`, architecture lint (0), metrics (none worse), ruff, web tests, typecheck and build pass. Not run: the model-dependent gates (intent with `pledge`, narration, story quality). Q-24 (declining or an offer's expiry costs no regard) is built as decided (owner, 2026-12-06). |
| Story gates (live model) | The dynamic quests' model-dependent checks run with the live model, and what they found fixed | (uncommitted, 2026-12-06) | `scripts/rpg_story_eval.py`, `docs/measurements/rpg-story-quests-2026-12-06.json` (Claude CLI, Haiku, effort low). Pledge reading: 30 of 30 typed lines in Starfall Village read right (15 promises, 15 near-misses, questions and refusals; precision and recall 1.0, Wilson lower bound 0.80); 4 of the 15 promises noted a lead (two to Orik met a world quest offer first, as designed; nine to Brindle and Rhea, who give available world quests, so are protected). Story writing on 10 leads (Orik, Hollis, Cassia, Seraphine, Naia): as committed 0 of 6 folded, the prompt naming fields but not their shapes (`chapters` a list, `when` a sentence, a person as a check); prompt `rpg.game_master.story` v2 gives a typed example, the protected people (`PROTECTED` in its context) and rules for items, titles and clues; `rpg.game_master.chapter` v2 a typed example. Fixed in the checker: a road between two new places (laid from the one made later, `_road_order`), a schedule step past midnight (`inventions._person`, as `routines._covers` reads it), a check made on a place or a thing (matched on its kind; an unknown target is still refused), and an id written without its prefix or a package key written as an id. Then 9 of 10 fold (the tenth reused a world title), median call 39 s (max 51 s of the 60 s limit), no secret in any prompt, no truth in any player view; 2 of 3 next chapters fold (one named a check kind that is none). Story quality (the same model judging, RQ-5.0 anchors read for a quest): stakes 3.78, choice 3.67, surprise 3.78, no errand lists; under the gate's 4, the judge's common note being ways that reach the same outcome. Owner answers the same day: Vesper-9's bundle gains routines (each person's lore goal) and knowledge (what they say openly; their present trouble as a hook; no hidden truth), and a quest still on offer protects its giver from a lead no longer (`direction.protected(..., offers=False)`, used by `leads.note_lead`; the game master may still not move them). Quality passes on 15 leads (10 Aurelia, 5 Vesper-9), the prompts staying v2 as unreleased: stakes the hero shares, ways that cost differently and each set their own fact, endings and beats that read them, a loss only from a choice, a truth that turns the premise in sentences of eight words or more, defeat only of creatures, a chapter that adds nothing; the checker reads a check written as its kind (`haggle`) or by its skill (`perception`), and a move written without `whereabouts`. Result: 3.8/3.9/4.0 and 3.82/4.0/3.73 on two whole passes, 10 and 11 of 15 folding, 2 of 3 chapters; under 4, the judge almost never giving 5. A story call takes 47 to 57 s median (90 s most), so `STORY_TIMEOUT_SECONDS` is 120 (a job after the turn). A fourth pass was cut short by Docker Desktop running out of memory. Gates: story unit tests (regressions for the shapes and readings, and for an offer's giver), the playthrough suite (not completed: the memory failure), prompt golden, ruff, architecture lint 0. |
| People in a room | The room the hero is in shows the people present, moving about from turn to turn, and the hero beside the one they talk to | `d11f6dec3a` (2026-12-06) | `docs/rpg/design/maps.md` ("People in a room"), owner ask after the people went missing from the drawn room (the Dec 4 fix, `people_on_grid`, placed them on the tactical grid, which the map card and dialog no longer draw). `world/map_people.py` is a read-time projection in the interior's browse overlay, like `people_on_grid`: each person present (`present_npc_state`) has a spot on the open floor picked from the room and their id and stands within 2 squares of it, picked from the tick; the hero stands beside the dialogue's focus while that person is here, else at the door. Nothing stored, no turn, golden and replay untouched. The map card draws the people as dots. Tests: `test_drawn_maps.py` (31 pass), `RpgMapThumbnail.test.tsx`. Open: people do not walk with a purpose. |
| Population spike (Q-27) | A town of 30 and a city district made by one model call each | `d11f6dec3a` (2026-12-06) | `docs/rpg/design/population.md` (Spike). The starter's Market Square (25 to make) and Vesper-9's Sump Levels (22) through the Claude CLI: Sonnet 5.5 low 33-48 s and $0.065-0.087 a unit, Haiku 5.5 low 43-48 s and $0.006, quality alike; 2 of 6 answers passed whole, every one usable with bad people dropped one by one (17-25 kept), so the checks became unit-whole, person-by-person; prices moved to code (two of three worlds have no `typical_prices`); about 1.1 KB a made person (+24-33 KB a unit on a 46 KB `world_model`). Two owner questions raised and answered the same day: the app's default chat model (Q-28) and plain new goods for made sellers (Q-29). |
| Population build (Q-25 to Q-29) | A town's people made on first arrival, folded per campaign, light until engaged, crowds and the author's view | `d11f6dec3a` (2026-12-06) | `docs/rpg/design/population.md` (As built). Steps 1-4: checks and code's prices, store (migration 0217), the arrival job and waiting campaigns, `PopulationFolded` a slice a turn (document version 19), deepening (`gm_deepen`), crowd lines and figures, people at home on the town map, How It Plays switch, density and remake. An agent review's findings fixed the same day (ids, claim/finish races, rewind and retry triggers, the area fill leaving towns to their people, remake keeping waiting campaigns). The RPG unit suite and the full playthrough suite (188, the eight population playthroughs among them) pass. Published-world golden re-recorded: only its 32 document hashes changed, each explained by version 19 (`population: {}` and `schema_version` 19; with those undone every old hash comes back). |
| Director quests (Q-30 to Q-39) | A player or a world's author writes a brief; the game master writes a whole story quest from it, checked, previewed sealed or open, accepted by a turn or saved into the world | uncommitted (2026-12-06) | `docs/rpg/design/director-quests.md` (As built). Drafts table (migration 0218), job `rpg.director`, the writer (`narration/game_master/director_call.py`, chapter by chapter, up to two aimed repairs), the checker (`rules/quest/director.py`: sizes, binding by code, endings the hero can take together, no choice nothing reads, no truth before its reveal), the `director_quest` proposal (2 stories under way), author stories in world metadata folded into new campaigns (Q-35, Q-36), decline, and the quest-log and World Forge panels. Eight agent review rounds, findings fixed. RPG unit suite and golden (820, golden unchanged), quest playthroughs (20), web tests, typecheck, build, ruff, lint pass. Eval (Haiku low, `docs/measurements/rpg-director-quests-2026-12-06.json`): Short 4/6 ready, Standard 6/6, oversized and impossible briefs refused as `cannot`, no prompt secret; judge stakes 3.9, choice 3.7, surprise 3.0. Short rerun after refusals that say where (`rpg-director-quests-short-rerun-2026-12-06.json`): 6/6 (4 repairs), the oversized brief written small; judge 3.4 / 3.3 / 3.1. Long and Epic (`rpg-director-quests-long-epic-2026-12-06.json`): 3/6 each, under the 60% target, most misses a late way's fact nothing reads (refusals now name the stage so the repair goes to its chapter); judge 3.5 / 4.3 / 3.3. Repairs then sent to the chapter that should read the fact (`Refused.call`, `Refused.hint`) and a failed or unreadable call asked again alone (`rpg-director-quests-long-epic-retry-2026-12-06.json`): Long 4/6 (67%), Epic 5/6 (83%), over the 60% target; judge 3.9 / 4.1 / 3.1. Open: surprise; oversized briefs not refused as `cannot`. |
| Pools from attributes | Each level grows stamina and mana from the attributes as well as health; an attribute raised counts for the levels already gained; the hero card says when a level's choice waits; the Character panel has a Stats tab | uncommitted (2026-12-06) | `docs/rpg/design/progression.md` (Pools from attributes). Owner ask. RPG unit suite and golden pass (golden unchanged); the two level-up playthroughs pass (`test_combat.py`); the full playthrough suite was not run (3.4 GB commit free); web RPG tests, typecheck and lint pass (the `RpgWorldEditorShell` length error is already at HEAD). |
| Ability trees (Q-40 to Q-45) | Each world's paths and ranked skills, points for ranks, abilities and attributes, augments and retraining, the Growth tab | (uncommitted, 2026-12-06) | `docs/rpg/design/ability-trees.md` (Built). Rules in `rules/player/` (`tree`, `growth`, `progression`, `services`, `growth_view`), document version 20 with its upgrade, World Forge's `progression` step and How Heroes Grow page, the three committed worlds' trees, and the character panel's Growth tab in place of the level choice, coverage, skills and traits. Golden re-recorded: the hero's skills are the world's tree (Archery rank 1 for a Wayfarer, its +1 to hit turns one miss into a hit), practice shows its bar, and the practice line names Blades; the shopkeeper's "Welcome, traveler." is the director work's dialogue change. Playthroughs 192 (191 passed, the empty pending-balance set skipped): the starter world's win rate came inside its band (0.80 / 0.88). Not run: the model gates for drafted trees and spending lines. |
| Campaign settings (Q-46 to Q-48) | More → Settings: needs, time pace, road encounters, damage taken, prices, experience, check difficulty, world activity; a change is a turn; the wizard's choices are presets | (uncommitted, 2026-12-07) | `docs/rpg/design/settings.md` (Built). `rules/settings.py` (pure; read by the world tick, the turn's pacing and travel, the fight's blows, prices, experience, checks, road encounters and the game master's daily limit), `SettingsChanged` (88 types) in the meta section's `campaign_rules`, the `settings` mechanic (a structured turn: no time, no turn counted, no model call; hardcore only harder), document version 21 with its upgrade from the kept wizard choices, `GET /api/rpg/sessions/{id}/settings`, the turn body's `settings`, and the Settings panel. Golden re-recorded: only its document hashes moved (every document keeps its settings; at Normal each rule computes what it did). Unit `test_settings.py` 15, playthrough `test_settings.py` 3 (scratch DB). Not run: the playthrough suite and balance simulation at other settings; the bypass ratchet moves by this work's 4 pairs (the new rule's foundation imports and the pipeline's owner import) beside the other uncommitted lanes'. |
| Game Master panel and directions (Q-49 to Q-55) | The play header's Game Master button opens one panel: direct the story (pace, danger, tone, each with "As usual"), the player's own directions in their words, Write a quest (moved from the quest log), ask the game master | (committed 2026-12-07) | `docs/rpg/design/game-master-directions.md` (Built). `rules/direction.py` gives, withdraws and folds directions (3 standing, 300 characters, standing until done or withdrawn; an event answering one skips the daily limit), `DirectionGiven`/`DirectionWithdrawn`/`DirectionAnswered` (91 types) in the direction section, document version 22, the turn body's `direction`, the `gm_direction` fold-in owner (folded last, with the ids folded before it), the direction prompt version 5 (`DIRECTIONS` in, `answers`/`fulfils`/`could_not` out; prompt golden regenerated); `GET /game-master` returns wishes and directions. Reviewed by agents in three rounds with the unpushed commits (fixes in; Q-55 to Q-58 raised and answered). Model gate `scripts/rpg_direction_eval.py` (Haiku low, `docs/measurements/rpg-directions-2026-12-07.json`): prompt 4 took up 2 of 10 allowed directions (answers written as objects; encounters set where people live), prompt 5 with those fixed 13 of 15, impossible ones never done, no leak. Gates: RPG unit, playthrough, prompt and session suites on a scratch DB, the published-world golden re-recorded (document hashes; world skills and practice lines from the ability trees; a seller's own words shown where the plan listed the wares), web tests, typecheck, ruff and lint. Live backup before migration 0219: `F:\LLM\omnix-backups6-12-07-before-0219`. |
| Dialogue in character (owner, 2026-12-06) | A person's line that fails a check is asked for again, told why (no words, a secret, an offer the plan lacks, wares left out); the plan's own line only when the model is gone or misses twice; what a line offers is read by meaning, from the writer's own hidden OFFERS line in the same call (no call of its own; a failed line asked again is the one revision F3 allows); names chosen on the play screen say the next line to that person; a line to the one talked with about a thing not here is talk; a free action is told as an attempt with what is here | (uncommitted, 2026-12-07) | `docs/rpg/design/dialogue.md`, `storytelling.md`. M2 on Haiku low (2026-12-07): family lower 0.807, target lower 0.809, false stateful upper 1.5%, met (`rpg-intent-route-haiku-low-2026-12-07.json`). Live replays of the 2026-12-06 playtest (5 campaigns each, Haiku low): no canned line, no invented food shown in the last runs; the published-world golden moved once (a seller's line no longer has the price list glued on) |
| New-game wizard (Q-59 to Q-62) | Point-buy sets the starting pools, a published world's launch included; Archery and Survival removed; Gender in place of pronouns; up to three starting items picked from the launched world revision's own items; an optional backstory (600 characters) the narrator, the people met and the Game Master's calls read as the player's account, never an instruction | (committed 2026-12-07) | `docs/rpg/design/progression.md`. `published_world_setup.starting_item_choices` and `picked_starting_items` (the server keeps only what the world offers), the launch route's wizard-choice allowlist, `RpgPlayerOptions.backstory`, document version 23 (`backstory` on the sheet), `access.hero_of`; prompts: dialogue plan 18, narrator 7, story 3, director 2. Published-world golden: every document hash changed, from `rpg_only_stats` removed (87be79689f) and version 23 with an empty `backstory` only (checked by dumping both). Model gates not run. |
| One layout (Q-63 to Q-66) | A place drawn as an interior has its local grid built from that drawing (walls, rooms, door, furniture as cover; floor closed off from the door is not walkable); people stand on the same squares on the Local and World maps; the Local map draws the room's art under the grid | (uncommitted, 2026-12-07) | `docs/rpg/design/maps.md` ("One layout", phases 1-6 built). `world/map_interior_grid.py` (pure converter), `map_people.room_places` (one placement for both views), `session/turn/local_map.py` (arrival on the drawn grid, a new revision when the layout changes, a fight under way keeps its layout, the hero walks up to the one they talk to on the grid and a fight begun mid-talk starts there; a drawn room is seen across as far as its walls let), `genesis/worlds/campaign_drawn_maps.py` (one drawing for routes, turn and launch; the turn never asks the model route; a campaign that opens in a drawn room is launched on its grid), the grid stored in the turn's commit as the campaign's own definition and carried by export and import (hash checked), `grid.drawn_from` in the observer projection, `RpgTacticalGridArt.tsx`. No document version: grids and instances live outside the document. Published-world golden re-recorded: its turns at the Wayfarers' Guild now name its drawn grid as `current_map_instance_id` (checked by dumping both against HEAD); the production-turn golden is unchanged (its campaign opens on the drawn grid, so no turn moves it there). Gates: RPG unit, RPG suites (scratch DB), playthrough with the Undertone test, the campaign transfer test, web RPG suites (443), typecheck, ruff, lint. |
| Sites' own maps (Q-67) | Every site of a world has its own ground under its district or region, drawn like an interior and designed from its description on the first arrival; the play screen's card, the region map and the local grid all show it. Sites with an authored grid keep it | (uncommitted, 2026-12-07) | `docs/rpg/design/maps.md` ("Sites' own maps"). `world/map_site_plans.py` (13 kinds' plans), `map_interior_assembler` (shape `open`, edges water/rock/cliffs, the `water` placement), `map_drawn.DrawnMaps.grounds` and `site_kind`, `own_grids` read from the world model's places (an authored `map_id`, a site's room), terrain `g` grass and `o` rock (`=` water) in `map_contracts` and the grid palette, eleven outdoor ready pieces, the designer told a site's kind (prompt `rpg.worlds_map_interior.system` v3, prompt golden), web `outdoorPieces.tsx`, water and rock in `InteriorArtLayer`. Published-world golden unchanged (Aurelia's grove, ruins and pass have authored grids; checked by dumping documents with the rule on and off: without the authored-grid exception the grove's hazard, the fallen smartphone and an actor were dropped). Gates: RPG unit, map tests, the full `src/tests/rpg` suite (1,274, one skipped; the published-launch fixture now names its tavern's authored map), the docks playthrough test, golden, web RPG suites, typecheck, ruff, lint. |
| Authored sites drawn (Q-77) | A site with an authored map (Aurelia's grove, ruins and pass) has its ground drawn from that map; the map stays its local grid, the card shows everyone where the grid has them, and the play screen draws the ground under the grid | (uncommitted, 2026-12-07) | `docs/rpg/design/maps.md` ("A site's ground drawn from its authored map"). `world/map_grid_ground.py` (terrain by its rule: water or a drop `_`, rock or wall, woods, open ground by name), `DrawnMaps.ground_grid` and `authored`, `campaign_drawn_maps.authored_grids` (the map routes only; the turn never reads them, and `drawn_room` refuses such a ground), `GridStanding.people` and `map_people.people_on_ground`, `/map-chain` `drawn_from_grid` (API contract regenerated; it also picked up the memory change's `MemoryNoted`), web `useGridArtSource` and the drop's drawing. Gates: RPG unit, map tests, the Aurelia grove playthrough test, golden unchanged, web RPG suite (453), typecheck, ruff, lint. |
| People's memory (Q-68 to Q-75) | The world's people remember the hero for the whole campaign: what the hero confided, promised, lied about, asked or did in talk, and what they saw the hero do; a line is told what bears on it; the Here card lists it | (branch rpg-wizard-choices, 2026-12-07) | `docs/rpg/design/memory.md` ("As built"). `rules/people_memory.py` (proposals decided, witnessed events, recall, subjects), `MemoryNoted` and `reducer._note_memory` (cut to `keep`, least important first), npcs section path `people_memory`, document version 24 (`_to_v24_people_memory`), Settings "Memories per person" (10/20/50/100/200), the dialogue plan's `remembers_of_hero` and `memory_subjects`, the line's `REMEMBERS:` line (prompt `rpg.ai_compact_dialogue.plan` v20), `witnessed` in the turn's knowledge step, registered as a consequence owner, `here.talk_to[].remembers` and the rail's list. Reviewed by an agent; its eight findings fixed. Gates (scratch DB): RPG unit (with `test_people_memory.py`), the RPG suites, playthrough suite (205), campaign transfer and upgrade tests, prompt golden, lint, ruff, web rail and state tests, typecheck. Published-world golden re-recorded: its 32 document hashes each match the old once version 24, the empty `people_memory` and `memory_per_person` are taken out. Not run: the dialogue model gate for v20. |
