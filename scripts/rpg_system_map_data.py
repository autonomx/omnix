"""What the RPG system map says: its nodes, edges and flows, written by hand.

scripts/system_map.py builds docs/architecture/rpg-system-map.{json,html} from this file (``--map rpg``). It is the
Omnix map's ``rpg`` node opened up: the seven bounded contexts of src/app/apps/rpg (docs/architecture/RPG_CONTEXTS.md),
lowest at the bottom, the play screen above them and the Omnix services they lean on below. Every Python file under
src/app/apps/rpg must have an owner here (COVERAGE): a new package fails src/tests/scripts/test_system_map.py until
it is placed. Everything else is a reading of the code; the same test fails when a cited path disappears, a flow
hop has no edge, or the committed map is not a fresh build.
"""
from __future__ import annotations

from system_map_data import S, node

LAYERS = [
    {"id": "client", "label": "Play screen & World Forge (web)", "color": "#3b82f6"},
    {"id": "edge", "label": "edge: routes & Hermes", "color": "#8b5cf6"},
    {"id": "session", "label": "session: the turn pipeline", "color": "#0ea5e9"},
    {"id": "genesis", "label": "genesis: worlds & campaigns", "color": "#14b8a6"},
    {"id": "narration", "label": "narration: prose & presentation", "color": "#ec4899"},
    {"id": "world", "label": "world: places, maps, time", "color": "#10b981"},
    {"id": "rules", "label": "rules: pure mechanics", "color": "#f59e0b"},
    {"id": "foundation", "label": "foundation: state, storage, models", "color": "#f97316"},
    {"id": "platform", "label": "Omnix services & data", "color": "#64748b"},
]

A = "src/app/apps/rpg/"
W = "web/src/features/rpg/"
FR = A + "edge/api/feature_routes/"
T = A + "session/turn/"

# The Python files that must each have an owner.
COVERAGE = ("src/app/apps/rpg/",)

NODES = [
    # ---- client
    node("web_play", "Play screen", "client",
         "/rpg workspace: the scene text, the composer, story cards and replies, the player rail (sheet, party, quests, "
         "loadout), the outcome card, dice, the combat surface, settings and save points. Lazy-loaded by module.ts; "
         "backend modules rpg and hermes. Presentation only: every state change is a POST that becomes a turn. The root "
         "is the motion scope and holds four named areas (hero, story, panel, rail), docked or sheet by its own "
         "measured width; a table theme (themes/, followed from the world's genre, chosen in the browser) dresses it.",
         [W], key_files=[W + "module.ts", W + "RpgWorkspace.tsx", W + "RpgActionComposer.tsx", W + "RpgSceneText.tsx",
                         W + "RpgStoryCards.tsx", W + "RpgPlayerRail.tsx", W + "RpgCombatSurface.tsx", W + "RpgDice.tsx",
                         W + "useRpgAddressee.ts", W + "RpgPlayPanels.tsx", W + "useRpgLayout.ts",
                         W + "rpgTableThemes.ts"],
         invariants=["Browser state is presentation only; the campaign document is the server's.",
                     "No global stylesheet holds an .rpg- rule; a theme file holds tokens only "
                     "(scripts/check_play_screen_look.py).",
                     "The guise, hearing and captives cards (RpgIntrigueCards.tsx) show what the server's public view "
                     "says and no more: never who was taken in or who knows."],
         tests=[W + "RpgWorkspace.test.tsx", W + "rpgTableThemes.test.ts", "web/tests/e2e/rpg-play-screen.spec.ts",
                "web/tests/e2e/rpg-table-themes.spec.ts"],
         docs=["docs/rpg/design/play-screen-look.md"]),
    node("web_turn", "Turn store & stream", "client",
         "rpgTurnUiStore installs a fetch interceptor for turn POSTs and follows each submission on its SSE stream "
         "(accepted, committed, outcome, narration.delta/final, error), polling the turn draft when EventSource is "
         "missing. useRpgResumeAfterAway sends the time away as a world_tick turn. useRpgTakes asks for another take of "
         "the latest turn, follows the take's own stream and settles which telling the turn shows (RpgTakes).",
         [W + "rpgTurn*", W + "useRpgResumeAfterAway.ts", W + "rpgPlayerMessage.ts", W + "RpgTakes*", W + "useRpgTakes.ts",
          W + "api/rpgTakesClient.ts"],
         key_files=[W + "rpgTurnUiStore.ts", W + "rpgTurnEntries.ts", W + "rpgTurnOffers.ts"],
         tests=[W + "rpgTurnUiStore.test.ts", W + "RpgTakes.test.tsx"],
         docs=["docs/rpg/design/turn-stream.md", "docs/rpg/design/takes-inspector-pacing-settings.md"]),
    node("web_maps", "Maps & tactical grid", "client",
         "The map dialog: world, region, town, interior and site levels drawn in SVG from the server's drawn maps "
         "(mapArt/), painted surfaces under them, people and creature figures, the tactical grid in a fight. Browsing "
         "known places is a read; travel and grid moves are turns.",
         [W + "RpgMap*", W + "rpgMap*", W + "RpgTacticalGrid*", W + "rpgTacticalGrid*", W + "mapArt/", W + "figures/",
          W + "RpgGridMinimap.tsx", W + "rpgLocalMap.ts", W + "RpgInteriorRedesign*"],
         key_files=[W + "RpgMapDialog.tsx", W + "RpgMapSurface.tsx", W + "RpgTacticalGrid.tsx", W + "mapArt/MapArtLayer.tsx"],
         docs=["docs/rpg/design/maps.md"]),
    node("web_forge", "World Forge & library", "client",
         "Worlds & Campaigns library, World Forge authoring (topics, dossiers, generation runs and review, maps, "
         "pictures, population, play sections, main story, growth tree), bundle transfer, community worlds and the "
         "create-campaign wizard.",
         [W + "RpgWorld*", W + "rpgWorld*", W + "RpgCreateCampaignWizard*", W + "rpgCreateCampaignState*",
          W + "rpgWizardDefaults*", W + "RpgCampaignCharacter*", W + "RpgCommunityWorlds*", W + "RpgSharedWorldAdoptDialog.tsx",
          W + "rpgSharedWorld.ts", W + "RpgStarterBubblePromotionPanel*", W + "RpgAddWorldEntity*", W + "RpgEntityPlayFields*",
          W + "RpgPlaySectionForm.tsx", W + "rpgPlaySectionFields.ts"],
         key_files=[W + "RpgWorldAuthoringWorkspace.tsx", W + "RpgWorldGenerationPanel.tsx", W + "RpgCreateCampaignWizard.tsx",
                    W + "RpgWorldCampaignSetup.tsx"],
         docs=["docs/rpg/world-author-guide.md", "docs/rpg/design/world-forge-campaigns.md"]),
    node("web_voices", "Voices", "client",
         "Speaks the narration and people's lines: asks for the turn's speech plan, then one speech-audio request per "
         "sentence; the voices panel picks or designs a speaker's voice.",
         [W + "rpgVoices*", W + "RpgVoices*", W + "RpgVoiceDesigns*", W + "RpgSpeakButton*"],
         key_files=[W + "rpgVoices.ts"], tests=[W + "rpgVoices.test.ts"], docs=["docs/rpg/design/designed-voices.md"]),
    node("web_chatter", "Around you & chatter", "client",
         "Who talks near the hero. Talk that matters is read with the turn; chatter has a clock of its own here "
         "(rpgChatterPlayer.ts), which waits while the player has something else to attend to, asks for one conversation "
         "and shows it a line at a time, asking before each whether it still stands.",
         [W + "RpgAroundYou*", W + "RpgTalkFaces.tsx", W + "rpgTalkRead.ts", W + "RpgChatter*", W + "rpgChatter*",
          W + "useRpgChatter.ts", W + "RpgTalkSettings.tsx", W + "rpgPresence.ts", W + "rpgTabs.ts"],
         key_files=[W + "rpgChatterPlayer.ts", W + "useRpgChatter.ts", W + "RpgAroundYou.tsx"],
         tests=[W + "rpgChatterPlayer.test.ts", W + "RpgChatter.test.tsx", W + "RpgAroundYou.test.tsx",
                "web/tests/e2e/rpg-chatter.spec.ts"],
         docs=["docs/rpg/design/npc-chatter.md", "docs/rpg/design/ambient-talk.md"],
         invariants=["It never moves the story, takes focus or opens anything, and no line is read to a screen reader.",
                     "A conversation is asked for by this clock alone; the server never starts one."]),
    node("web_gm", "GM, director & Hermes", "client",
         "The game master panel (questions, directions), director quests and their drafts, the author's lore review, "
         "and the Hermes assist and sequence preview.",
         [W + "RpgGameMaster*", W + "RpgDirector*", W + "RpgLoreReviewPanel*", W + "HermesSequencePreview*", W + "RpgHermes*",
          W + "hermesSequence*", W + "hSeqPreviewModel.test.ts", W + "useRpgHermesAssist.ts"],
         docs=["docs/rpg/design/game-master-directions.md", "docs/rpg/design/director-quests.md"]),
    node("web_api", "RPG API client", "client",
         "Typed clients over openapi-fetch; schemas come from api/generated.ts, generated from the gateway's OpenAPI.",
         [W + "api/"], key_files=[W + "api/gateway.ts", W + "api/generated.ts", W + "api/rpgSessionClient.ts",
                                  W + "api/rpgMapActionClient.ts", W + "api/rpgWorldLibraryClient.ts"],
         invariants=["Regenerate web API types in the same change as a route's contract (npm --workspace @omnix/web run api:generate)."]),
    # ---- edge
    node("feature", "Feature declaration", "edge",
         "feature.py: the rpg FeatureModule (depends_on chat; uses image, voice), its two routers, its job handlers "
         "(rpg.turn, rpg.narration, rpg.scene_lore, rpg.game_master, rpg.director, rpg.world_voices.*, the report job) "
         "and migrations/ beside it.",
         [A + "feature.py", A + "declarations.py", A + "__init__.py"], key_files=[A + "feature.py"],
         docs=["docs/architecture/RPG_CONTEXTS.md"]),
    node("turn_route", "Turn route", "edge",
         "turn_pipeline.py: the one way a turn enters, for the turn route, map and tactical routes, loadout and Hermes. "
         "Gates (launch-ready, campaign ended, turn budget), the campaign's turn order, the foreground submission, "
         "pipeline.apply_turn on a worker thread, then the response at the commit and narration beside it, every event "
         "published to the submission's stream. rpg.turn jobs run the same steps (turn_job.py). Once the narration is "
         "final it keeps the first telling, with the lore entries it linked, for another take.",
         [A + "edge/api/turn_pipeline.py", A + "edge/api/turn_job.py", A + "edge/api/stale_view.py", A + "edge/api/traced_response.py"],
         key_files=[A + "edge/api/turn_pipeline.py"],
         invariants=["A view-dependent action names the revision it saw; a stale one is refused with the fresh state (RQ-8.9).",
                     "The submission id is the idempotency key."],
         tests=["src/tests/unit/rpg/test_turn_routes.py", "src/tests/unit/rpg/test_turn_pipeline.py"],
         docs=["docs/architecture/RPG_ENTRY_POINTS.md"]),
    node("play_routes", "Campaign routes", "edge",
         "Feature routes for play: launch and new game, sessions, save points, resume, rewind, loadout, the turn and "
         "its stream, another take of its narration, voices, the game master panel, director quests, bestiary, lore links, narrative delivery, "
         "campaign lore; plus the compatibility router (/api/rpg/session/*, /player/*, /adventure/*).",
         [FR, A + "edge/api/compat_router.py", A + "edge/api/payloads/", A + "edge/services/", A + "edge/api/__init__.py"],
         key_files=[FR + "rpg_session_routes.py", FR + "rpg_voice_routes.py", FR + "rpg_game_master_routes.py",
                    FR + "rpg_director_routes.py", FR + "rpg_narrative_delivery_routes.py", FR + "__init__.py"],
         invariants=["A new mutating route needs a row in RPG_ENTRY_POINTS.md: a turn kind or an exemption."],
         tests=["src/tests/rpg/test_rpg_entry_points_inventory.py"], docs=["docs/architecture/RPG_ENTRY_POINTS.md"]),
    node("map_routes", "Map routes", "edge",
         "Map definitions, the map chain and overlays (cache-aware reads), map actions and tactical moves and attacks "
         "(as structured-action turns), interior redesign, observers, geometry patches, progressive maps, the "
         "people's day (/spatial-ticks).",
         [FR + "rpg_map_routes.py", FR + "rpg_map_editor_routes.py", FR + "rpg_tactical_spatial_routes.py",
          FR + "rpg_npc_spatial_routes.py", FR + "rpg_observer_routes.py", FR + "rpg_geometry_patch_routes.py",
          FR + "rpg_grid_performance_routes.py", FR + "rpg_progressive_map_routes.py"],
         key_files=[FR + "rpg_map_routes.py", FR + "rpg_tactical_spatial_routes.py"]),
    node("world_routes", "World routes", "edge",
         "Reusable worlds: library, revisions and releases, scenarios and their launch, topics and dossiers, "
         "generation runs and review, images and pictures, map atlas, population, growth tree, lore review, bundles, "
         "sharing and deletion.",
         [FR + "rpg_world_*", FR + "rpg_picture_routes.py", FR + "rpg_progression_tree_routes.py", FR + "rpg_lore_review_routes.py"],
         key_files=[FR + "rpg_world_library_routes.py", FR + "rpg_world_routes.py", FR + "rpg_world_generation_review_routes.py"]),
    node("web_contracts", "Web contracts", "edge",
         "Pydantic shapes of what the web client reads from the RPG and Hermes routes (responses=documented(...)); "
         "the gateway OpenAPI export feeds web/src/api/generated and features/rpg/api/generated.ts.",
         [A + "edge/api/web_contracts*", A + "edge/api/route_contracts.py", A + "edge/api/hermes_web_contracts.py"],
         key_files=[A + "edge/api/web_contracts.py"]),
    node("hermes", "Hermes (RPG)", "edge",
         "The hermes feature: suggestions, plans, approved commands and sequences for a campaign, checked by a "
         "validator and submitted as ordinary turns. Assistance only, never a game-state store.",
         [A + "edge/hermes/"], feature="hermes",
         key_files=[A + "edge/hermes/approved_routes.py", A + "edge/hermes/canonical_submitter.py", A + "edge/hermes/validator.py"],
         tests=["src/tests/hermes/"], docs=["docs/HERMES_SIDECAR_SETUP.md"]),
    node("release_gates", "Release gates & replay", "edge",
         "Release gates and finalization, the dialogue quality benchmark and local fixtures, the local live smoke, "
         "and the replay adapter that rebuilds a campaign's turn chain.",
         [A + "edge/", A + "edge/release_gates.py", A + "edge/replay/"],
         key_files=[A + "edge/release_gates.py", A + "edge/local_live_smoke.py", A + "edge/replay/rpg_adapter.py"]),
    # ---- session
    node("turn_pipeline", "Turn pipeline", "session",
         "Steps 1-6 of every turn (roadmap §4.1): load the turn-start campaign and fold in pending proposals; plan a "
         "PlannedAction (one PipelineMechanic); the owning rule resolves it as StateChange values; the reducer applies "
         "them; the body step and the world tick run for the minutes it took, each midnight landing the facts that are due "
         "and following what they lead to (rules/later.py FactPass); consequences, quests, the local map and "
         "what the hero now knows follow; then the commit stage. Whom each person took the hero for is read once a turn "
         "(seen.py, over rules/intrigue/reading.py), and a hero in hiding comes out before an act that can't be done "
         "from there (hidden.py). Structured actions (cards, loadout, rewind, grid, "
         "settings) skip the intent call.",
         [T, A + "session/pipeline.py", A + "session/loadout.py", A + "session/causal_turn_runtime.py", A + "session/site_maps.py"],
         key_files=[T + "run.py", T + "planning.py", T + "resolution.py", T + "resolvers.py", T + "proposals.py", T + "world_tick.py",
                    T + "body.py", T + "local_map.py", A + "session/pipeline.py"],
         invariants=["Every state change is a turn through this pipeline.", "Rules are pure; only the reducer changes the document (AL019).",
                     "One owning rule per mechanic: PipelineMechanic + MECHANIC_OWNERS/CHANGE_WRITES.",
                     "No unseeded randomness, uuid4 or wall clock on the turn path (AL013)."],
         tests=["src/tests/unit/rpg/test_turn_pipeline_steps.py", "src/tests/unit/rpg/test_mechanic_owners.py", "src/tests/rpg/playthrough/"],
         docs=["docs/RPG_PRODUCTION_ROADMAP_2026-10-23.md"]),
    node("intent", "Intent reading", "session",
         "Step 2: one structured model call reads every typed line against the scene (people present, known people, "
         "exits, items, offers, abilities) and what the hero already holds though the scene may not list it (HERO: "
         "a passage held on a line, their rides and where each stands, close kin by tie) and returns ranked readings, "
         "a question, or two close readings; valid_readings drops what names nothing in the scene, save a home of the "
         "hero's own and a held passage gone on with, rejoined or given up. No code reads the player's words. With no "
         "model, only the cards run (storyteller unavailable).",
         [T + "intent.py", T + "scene.py"], key_files=[T + "intent.py", T + "scene.py", A + "rules/intent/reading.py"],
         invariants=["Model output is a proposal; the planner decides what a reading means."],
         tests=["src/tests/unit/rpg/test_turn_intent.py"]),
    node("dialogue", "Dialogue step", "session",
         "Talk on the pipeline: the speaker's DialoguePlan decides what they may say, reveal and offer; one model call "
         "writes the line beside the intent call (hold_reply); the line is checked against the plan (no secret, no "
         "wrong price, nothing offered it does not hold) before it becomes DialogueExchanged and the turn's answer. "
         "A joining speaker's ALSO line that only says they stay quiet (\"alone\") is no line.",
         [T + "dialogue.py", A + "session/scene_telling.py"], key_files=[T + "dialogue.py", A + "session/scene_telling.py"],
         invariants=["A speaker's secrets never reach the model.", "World text is untrusted data in prompts."],
         tests=["src/tests/unit/rpg/test_dialogue_plan.py", "src/tests/unit/rpg/test_dialogue_line_stream.py"],
         docs=["docs/rpg/design/dialogue.md"]),
    node("commit", "Turn commit", "session",
         "Step 7: one unit of work writes the campaign document (changed parts only) and its revision, the turn row "
         "and patch, the interaction, the submission's claim, folded proposals' consumed markers, map events and a "
         "pending narration delivery, and fixes which telling of the turn before is shown; then queues the game master "
         "when the turn calls for it. Turns of one campaign "
         "run one at a time, in arrival order (turn_order).",
         [A + "session/interaction_stages.py", A + "session/interaction_lifecycle.py", A + "session/interaction_event_store.py",
          A + "session/interaction_timeline.py", A + "session/foreground_turn_record.py", A + "session/turn_budget.py",
          A + "session/persistence/rpg_turn_service.py", A + "session/persistence/turn_order.py",
          A + "session/persistence/turn_metrics.py", A + "session/jobs/foreground_turn.py", A + "session/jobs/foreground_context.py",
          A + "session/jobs/foreground_submission_store.py", A + "session/jobs/turn_job_guard.py"],
         key_files=[A + "session/interaction_stages.py", A + "session/persistence/rpg_turn_service.py", A + "session/persistence/turn_order.py"],
         invariants=["Only the turn's commit saves the campaign (AL018).", "PostgreSQL is authoritative; one revision per committed turn."],
         tests=["src/tests/unit/rpg/test_turn_maps_hash.py", "src/tests/unit/rpg/test_rpg_turn_budget.py"]),
    node("campaign_store", "Campaign store & versions", "session",
         "Loading and saving campaign documents outside a turn (session_records: optimistic revision), the typed "
         "envelope and CURRENT_SCHEMA_VERSION with its upcasters (upgrades/), the upgrade as a system turn, save "
         "packages for export and import, list summaries.",
         [A + "session/campaign_state.py", A + "session/upgrades/", A + "session/persistence/", A + "session/service.py",
          A + "session/session_store.py", A + "session/session_runtime_store.py", A + "session/durable_store.py",
          A + "session/migrations.py", A + "session/state_normalization.py", A + "session/survival_persistence.py",
          A + "session/public_state_bridge.py", A + "session/list_summaries.py"],
         key_files=[A + "session/campaign_state.py", A + "session/persistence/session_records.py",
                    A + "session/persistence/campaign_upgrade.py", A + "session/session_runtime_store.py"],
         invariants=["A change to the stored shape is a new CURRENT_SCHEMA_VERSION with its upgrade in session/upgrades/; loads and saves never reshape.",
                     "A document newer than the code is refused."],
         tests=["src/tests/unit/rpg/test_campaign_state_upcasters.py", "src/tests/unit/rpg/test_upgrades.py",
                "src/tests/unit/rpg/test_campaign_document_v6.py"]),
    node("committed_narration", "Committed narration", "session",
         "Steps 8-10: after the commit, the narrative engine presents the committed outcome (replay hydrated, "
         "presented, delivery opened, production checks, shadow report); with the stream it runs on a daemon thread "
         "beside the request and never saves the campaign. Also the fixed narration of a question back or a refusal, "
         "and rpg.narration jobs for deferred and ambient narration. Another take of the latest turn (narration_takes) is "
         "written from the first telling's kept request and evidence, checked as any narration, and shown if chosen "
         "until the next turn's commit fixes the choice; it makes no proposal and changes no canonical row.",
         [A + "session/committed_narration.py", A + "session/narrative_engine_bridge.py", A + "session/turn_presenter.py",
          A + "session/deferred_narration_guard.py", A + "session/narration_jobs.py", A + "session/narration_queue_runtime.py",
          A + "session/narration_trace.py", A + "session/narration_worker.py", A + "session/jobs/narration_job.py",
          A + "session/narration_takes.py", A + "session/first_telling.py"],
         key_files=[A + "session/committed_narration.py", A + "session/narrative_engine_bridge.py", A + "session/turn_presenter.py",
                    A + "session/narration_takes.py"],
         invariants=["Narration changes no state; its side effects are proposals a later turn folds in.",
                     "Another take never makes a proposal, links what the first telling did not, or touches a canonical row."],
         tests=["src/tests/unit/rpg/test_committed_narration.py", "src/tests/rpg/test_rpg_narration_job.py",
                "src/tests/unit/rpg/test_narration_takes.py", "src/tests/persistence/test_rpg_narration_takes_integration.py"],
         docs=["docs/rpg/design/takes-inspector-pacing-settings.md"]),
    node("campaign_creation", "New game", "session",
         "The classic new game and demo presets: deterministic setup from the wizard's choices (no model, image, "
         "voice or job), launched as an opening of a built-in world.",
         [A + "session/new_game.py", A + "session/new_game_settings.py"], key_files=[A + "session/new_game.py"],
         tests=["src/tests/rpg/session/test_rpg_new_game_genesis_route.py"]),
    node("off_turn_jobs", "Off-turn jobs", "session",
         "Durable jobs after a commit: rpg.game_master (direction, area fills, wayside casting, creature top-ups, "
         "people on arrival, profiles, deepening, story threads), rpg.director (a director's quest), "
         "rpg.world_voices.describe/design, rpg.talk_lines (an overheard conversation's lines, written and checked "
         "after the turn into omnix_rpg_talk_lines), rpg.lives_name (a world newborn's name, two calls claimed in "
         "omnix_rpg_lives_names, proposed as lives_name; after a rewind or restore a name undone with its timeline "
         "is asked again, a spent budget stays spent), the last-ten-turn report. Their results are proposals or side tables, "
         "never a campaign write.",
         [A + "session/jobs/", A + "session/director_drafts.py", A + "session/lore_review.py"],
         key_files=[A + "session/jobs/game_master_job.py", A + "session/jobs/director_job.py", A + "session/jobs/world_voices_job.py",
                    A + "session/jobs/talk_lines_job.py"],
         invariants=["Off the turn's path: no latency, no turn's model calls; one job per committed revision and purpose (idempotency key)."],
         tests=["src/tests/unit/rpg/test_game_master.py", "src/tests/unit/rpg/test_director_writing.py",
                "src/tests/unit/rpg/test_talk_lines.py", "src/tests/persistence/test_rpg_talk_lines_integration.py"]),
    node("chatter", "Chatter", "session",
         "Small talk two people near the hero have in real time (docs/rpg/design/npc-chatter.md): a pure planner picks "
         "who, about what and what the writer is told; one short call that can be stopped in the middle writes it; a "
         "check refuses a secret, unheard news, an event of consequence, a deal, a name nobody handed it and invented "
         "close family, and a refused conversation is a silence. Joining in (chatter_join.py) is an ordinary turn with "
         "the lines that were shown, recorded with it; rules/dialogue/small_talk.py marks the exchange.",
         [A + "session/chatter.py", A + "session/chatter_hold.py", A + "session/chatter_join.py", A + "rules/chatter.py",
          A + "narration/chatter_lines.py", A + "foundation/stoppable_call.py", A + "foundation/persistence/rpg_chatter_repository.py",
          A + "edge/api/feature_routes/rpg_chatter_routes.py", A + "edge/api/web_contracts_chatter.py"],
         key_files=[A + "session/chatter.py", A + "session/chatter_hold.py", A + "rules/chatter.py",
                    A + "narration/chatter_lines.py", A + "foundation/stoppable_call.py"],
         invariants=["It changes nothing in the campaign: no turn, no write, no time passes.",
                     "It makes way: a turn stops it first and never waits for it, and it begins only while the turn lock "
                     "and the second lock (persistence/turn_order.py) are both free.",
                     "One at a time is the claim's promise, and a conversation is stored only at the revision it began at.",
                     "Nothing the hero hasn't learned, and no secret, is in the writer's prompt or passes the check.",
                     "Joining makes nothing true: what was made up is remembered by nobody, links to nobody and reaches the "
                     "other writers only under the small talk heading."],
         tests=["src/tests/unit/rpg/test_chatter.py", "src/tests/unit/rpg/test_chatter_lines.py",
                "src/tests/unit/rpg/test_stoppable_call.py", "src/tests/persistence/test_rpg_chatter_integration.py",
                "src/tests/unit/rpg/test_small_talk.py", "src/tests/rpg/playthrough/test_chatter_join.py"],
         docs=["docs/rpg/design/npc-chatter.md"]),
    node("voice_cast", "Voice cast", "session",
         "A campaign's cast: the narrator and every speaker heard in a castable voice (matched by description words, "
         "seeded tie-break), the player's choices, and a world's designed voices. Presentation, kept outside the document.",
         [A + "session/voice_cast.py", A + "session/world_voices.py"], key_files=[A + "session/voice_cast.py"],
         tests=["src/tests/unit/rpg/test_voice_cast.py", "src/tests/unit/rpg/test_world_voices.py"],
         docs=["docs/rpg/design/designed-voices.md"]),
    node("session_support", "Session support", "session",
         "The rest of the session context: read-only ability and item details with model-written prose, ability "
         "coverage telemetry, the world conversation hooks (ConversationHooks, R-3), and older action and companion "
         "runtimes the ambient narration still reaches.",
         [A + "session/"], key_files=[A + "session/ability_detail.py", A + "session/item_detail.py", A + "session/conversation_hooks.py",
                                      A + "session/ability_coverage.py"]),
    # ---- genesis
    node("world_library", "World library & releases", "genesis",
         "Reusable worlds as projects, drafts, immutable revisions and releases, with scenarios; authoring "
         "projections, topics and dossiers; bundles (export, import, transform); the built-in worlds installed on "
         "first use; the community catalog and sharing by pull request; adoption.",
         [A + "genesis/worlds/", A + "genesis/contracts.py"],
         key_files=[A + "genesis/worlds/library_service.py", A + "genesis/worlds/postgres_service.py", A + "genesis/worlds/service.py",
                    A + "genesis/worlds/builtin_worlds.py", A + "genesis/worlds/world_bundle_import.py", A + "genesis/worlds/world_catalog.py",
                    A + "genesis/worlds/world_sharing.py", A + "genesis/contracts.py"],
         invariants=["No world's names or content in rules, world, session or narration (AL021): worlds are bundles."],
         tests=["src/tests/rpg/worlds/", "src/tests/unit/rpg/test_builtin_worlds.py"], docs=["docs/rpg/world-author-guide.md"]),
    node("world_generation", "World Forge generation", "genesis",
         "Durable single-pass topic generation: jobs planned per topic, an in-process lease-backed worker pool per "
         "workspace (run as that workspace, so its rows and key), "
         "structured model calls, candidate spools, audits and review, then compiled into a revision and release.",
         [A + "genesis/worlds/generation_*", A + "genesis/forge/world_forge_*", A + "genesis/worlds/profile_generation_jobs.py"],
         key_files=[A + "genesis/worlds/generation_coordinator.py", A + "genesis/worlds/generation_worker.py",
                    A + "genesis/worlds/generation_jobs.py", A + "genesis/worlds/generation_publication.py",
                    A + "genesis/forge/world_forge_generation.py"],
         tests=["src/tests/rpg/worlds/"]),
    node("world_launch", "Campaign launch", "genesis",
         "A campaign from a certified release: the published world's places, people, routes, kit and bestiary set up "
         "for the turn engine, the hero record, growth tree and main story, the starter bubble; the launch-ready "
         "gate every turn passes; one-click repair for launch.",
         [A + "genesis/worlds/published_*", A + "genesis/worlds/runtime_seed.py", A + "genesis/worlds/starter_bubble*",
          A + "genesis/worlds/launch_repair_service.py", A + "genesis/forge/launch_readiness.py", A + "genesis/forge/promoted_launch.py",
          A + "genesis/forge/wizard_world.py", A + "genesis/creation_progress.py"],
         key_files=[A + "genesis/worlds/published_launch.py", A + "genesis/worlds/published_world_setup.py",
                    A + "genesis/forge/launch_readiness.py"],
         tests=["src/tests/characterization/test_rpg_published_world_golden.py"]),
    node("campaign_lore", "Campaign lore & canon", "genesis",
         "A campaign's bible and lore: canon compiled from the world, runtime lore materialized and stored, "
         "scene lore written off the turn (rpg.scene_lore), the canon a turn is grounded in.",
         [A + "genesis/forge/", A + "genesis/persistence/"],
         key_files=[A + "genesis/forge/scene_lore_job.py", A + "genesis/forge/campaign_bible_runtime.py",
                    A + "genesis/forge/runtime_lore_store.py", A + "genesis/forge/turn_grounding.py"],
         tests=["src/tests/unit/rpg/test_scene_lore_cache.py"]),
    node("world_maps_art", "World maps & pictures", "genesis",
         "What a world's maps and pictures are made from: the atlas, map blueprints, interiors designed from a "
         "place's description, painted maps, drawn campaign maps, world and campaign images, creature portraits, item "
         "descriptions, progressive map materialization.",
         [A + "genesis/worlds/map_*", A + "genesis/worlds/campaign_drawn_maps.py", A + "genesis/worlds/campaign_images.py",
          A + "genesis/worlds/world_image*", A + "genesis/worlds/profile_aware_world_images.py",
          A + "genesis/worlds/creature_portrait_authoring.py", A + "genesis/worlds/item_description_authoring.py",
          A + "genesis/worlds/progressive_materialization*"],
         key_files=[A + "genesis/worlds/map_atlas_authoring.py", A + "genesis/worlds/map_interior_authoring.py",
                    A + "genesis/worlds/map_paint.py", A + "genesis/worlds/world_images.py"],
         docs=["docs/rpg/design/maps.md", "docs/rpg/design/looks.md"]),
    node("world_people", "People, stories & play", "genesis",
         "A world's people and what they play: towns peopled on first arrival, people's profiles, the author's main "
         "story and stories, play sections, the growth tree, gear kits, approved inventions.",
         [A + "genesis/worlds/population_authoring.py", A + "genesis/worlds/person_profile_authoring.py",
          A + "genesis/worlds/author_main_story.py", A + "genesis/worlds/author_stories.py", A + "genesis/worlds/play_section_*",
          A + "genesis/worlds/world_play_sections.py", A + "genesis/worlds/progression_authoring.py", A + "genesis/worlds/gear_kit.py",
          A + "genesis/worlds/approved_inventions.py"],
         key_files=[A + "genesis/worlds/population_authoring.py", A + "genesis/worlds/person_profile_authoring.py"],
         docs=["docs/rpg/design/population.md", "docs/rpg/design/real-people.md", "docs/rpg/design/main-story.md"]),
    node("creator", "Creator (adventure preview)", "genesis",
         "The older adventure creator behind /api/rpg/adventure/*: templates, validation, world simulation and "
         "snapshots for previews. Not on the turn path.",
         [A + "genesis/creator/", A + "genesis/"], key_files=[A + "genesis/creator/world_simulation.py"]),
    # ---- narration
    node("narrative_engine", "Narrative engine", "narration",
         "The one canonical publisher of a turn's prose: plans beats from the committed outcome and evidence, writes "
         "them through the narrator's model, validates claims against the outcome (repair, else the fallback line; "
         "among them harm to a child and a world person's wedding, birth or death that wasn't committed, by subject, "
         "from the request's life_facts and rules/family/claims.py, outside spoken lines, and a change a world fact "
         "can make, prices, a closed seller or somebody gone, that nothing the hero knows, sees or was told this turn "
         "bears out, from fact_claims and rules/fact_claims.py), and stores an immutable "
         "response with a resumable delivery. chosen_response is the one reader of a turn's words: the take the player "
         "chose, else the canonical response.",
         [A + "narration/narrative_engine/", A + "narration/narrative_*", A + "narration/persistence/",
          A + "narration/chosen_response.py"],
         key_files=[A + "narration/narrative_engine/service.py", A + "narration/narrative_engine/planner.py",
                    A + "narration/narrative_engine/writer.py", A + "narration/narrative_engine/validation.py",
                    A + "narration/narrative_engine/claims.py", A + "narration/narrative_provider.py",
                    A + "narration/narrative_delivery.py"],
         invariants=["The narrator only phrases the committed outcome; its claims are checked against it."],
         tests=["src/tests/unit/rpg/test_material_claims.py", "src/tests/unit/rpg/test_storyteller_failures.py"],
         docs=["docs/rpg/design/storytelling.md", "docs/rpg/design/scene-prose.md"]),
    node("presentation", "Turn presentation", "narration",
         "TurnOutcome (the one frozen result of a turn), the turn response contract and its byte budget, the outcome "
         "card's facts, the visible response, lore links in text, narration style and live drafts, world text "
         "marked as data, scene grounding.",
         [A + "narration/presentation/", A + "narration/lore_links.py", A + "narration/narration_style.py",
          A + "narration/narration_drafts.py", A + "narration/world_data.py", A + "narration/scene_grounding.py"],
         key_files=[A + "narration/presentation/turn_outcome.py", A + "narration/presentation/turn_response.py",
                    A + "narration/presentation/outcome_facts.py", A + "narration/presentation/visible_response.py"],
         tests=["src/tests/unit/rpg/test_outcome_facts.py", "src/tests/unit/rpg/test_turn_response_budget.py"]),
    node("game_master", "Game master calls", "narration",
         "The model calls the game master makes off the turn: direction, areas filled ahead, wayside casting, creature "
         "designs, deepening a person, stories from leads, story-thread acts, director quests; and the panel the "
         "player asks. Bounded by rules/direction.py; every answer is a proposal. Direction, area, story and arc calls "
         "carry a CHRONICLE digest (chronicle_digest.py: the last season's weightiest rows plus those naming people "
         "present or the hero's settlement, at most 20, secrets filtered), context never to contradict.",
         [A + "narration/game_master/"],
         key_files=[A + "narration/game_master/direction_call.py", A + "narration/game_master/area_call.py",
                    A + "narration/game_master/story_call.py", A + "narration/game_master/arc_call.py",
                    A + "narration/game_master/panel.py", A + "narration/game_master/chronicle_digest.py"],
         tests=["src/tests/unit/rpg/test_game_master.py"], docs=["docs/rpg/design/game-master-directions.md"]),
    node("narrator_support", "Older narrator stack", "narration",
         "The older narration stack: response generation, the AI world-scene narrator and grounding validators, the "
         "runtime dialogue state, the campaign journal runtime, prompt profiles and runtime narration fallbacks. "
         "Reached by ambient narration and world conversations, not by a turn's prose.",
         [A + "narration/"], key_files=[A + "narration/response_generation/production_pipeline.py",
                                        A + "narration/ai/world_scene_narrator.py", A + "narration/runtime/dialogue_runtime.py",
                                        A + "narration/campaign_journal_runtime.py"]),
    # ---- world
    node("maps", "Maps & grids", "world",
         "Code-drawn maps from a world's atlas and geography (world, regions, towns, interiors, sites, wayside "
         "grounds), session-scoped map definitions from the world graph, grid map instances and their events, map "
         "actions, observers and fog, overlays, the ground a fight stands on: ways and their price, reach, cover and "
         "foes' walks (tactical_field.py).",
         [A + "world/map_*", A + "world/tactical_spatial.py", A + "world/tactical_field.py", A + "world/grid_runtime_performance*", A + "world/persistence/"],
         key_files=[A + "world/map_world_integration.py", A + "world/map_drawn.py", A + "world/map_atlas.py",
                    A + "world/map_instance_runtime.py", A + "world/map_actions.py", A + "world/tactical_spatial.py"],
         tests=["src/tests/unit/rpg/test_drawn_maps.py", "src/tests/unit/rpg/test_interior_grid.py"],
         docs=["docs/rpg/design/maps.md"]),
    node("environment", "Time, weather & seasons", "world",
         "The one in-game clock (the simulation's environment) and its narration guardrails; the weather as rules "
         "(rules/environment: calendar, climates, fronts, terrain memory, long-horizon signals, the timeline and "
         "readings; rules/weather.py: the sky at any minute and its effects).",
         [A + "world/environment*", A + "rules/environment/", A + "rules/weather.py"],
         key_files=[A + "world/environment_time.py", A + "world/environment_snapshot.py", A + "rules/environment/timeline.py",
                    A + "rules/environment/climates.py", A + "rules/weather.py"],
         tests=["src/tests/rpg/session/test_rpg_environment_clock.py", "src/tests/rpg/session/test_rpg_weather_fronts.py"],
         docs=["docs/rpg/design/time.md", "docs/rpg/design/weather-and-seasons.md"]),
    node("world_state", "Causal world & places", "world",
         "The causal world runtime from World Forge planning (pressures, events, deltas through its own pure "
         "reducer), pressure effects, the world graph and travel graph, the world event log, and the world's ports "
         "for the contexts above (contracts.py).",
         [A + "world/"], key_files=[A + "world/causal_runtime.py", A + "world/causal_reducer.py", A + "world/pressure_effects.py",
                                    A + "world/world_graph.py", A + "world/travel_graph.py", A + "world/contracts.py"]),
    node("social", "People & conversations", "world",
         "The world's people among themselves: conversations between people (beats, pivots, scheduler, world "
         "signals), rumours, reputation, alliances and betrayal, a person's biography and evolution, population units, "
         "memory recall.",
         [A + "world/social/", A + "world/conversation_settings.py", A + "world/memory/", A + "world/npc_biography_registry.py",
          A + "world/npc_evolution_state.py", A + "world/population_unit.py"],
         key_files=[A + "world/social/conversation_engine.py", A + "world/population_unit.py"]),
    node("looks", "Looks", "world",
         "How people, creatures and items look: chosen from closed lists, seeded by id and purpose, derived from what "
         "the campaign keeps. Pure.",
         [A + "world/looks/"], tests=["src/tests/unit/rpg/test_looks.py"], docs=["docs/rpg/design/looks.md"]),
    # ---- rules
    node("rules_core", "Rules core", "rules",
         "What every rule shares: the reading vocabulary (IntentCandidate, SceneView), checks and rolls, "
         "consequences and what the hero knows, exploration, settings, budgets, the location registry, wording, "
         "state hashing and integrity, and the rules' contracts for the contexts above. Facts that wait: later.py puts "
         "them by, lands or stops them as a day begins and runs a turn's passes over what facts lead to; deeds.py hangs "
         "facts on what the hero does outside a quest; later_game_master.py holds the game master's own to its limits; "
         "fact_claims.py finds a narrator's claim of a change the hero can't know.",
         [A + "rules/"], key_files=[A + "rules/contracts.py", A + "rules/intent/reading.py", A + "rules/checks.py", A + "rules/rolls.py",
                                    A + "rules/consequences.py", A + "rules/later.py", A + "rules/later_game_master.py",
                                    A + "rules/fact_claims.py", A + "rules/hero_knowledge.py", A + "rules/exploration.py",
                                    A + "rules/settings.py", A + "rules/validation/state_hash.py"],
         invariants=["Pure: a rule reads the campaign and returns StateChange values; it writes nothing.",
                     "What waits, and what landed unheard, is in no answer the player gets."],
         tests=["src/tests/unit/rpg/test_consequences.py", "src/tests/unit/rpg/test_rolls.py",
                "src/tests/unit/rpg/test_later_facts.py", "src/tests/unit/rpg/test_deed_facts.py",
                "src/tests/unit/rpg/test_later_facts_game_master.py", "src/tests/unit/rpg/test_fact_claims.py",
                "src/tests/rpg/playthrough/test_later_facts.py"],
         docs=["docs/rpg/design/delayed-consequences.md"]),
    node("combat", "Combat & creatures", "rules",
         "A fight as one pure rule (fight.py), a command at a time: the hero's turn is paid for in action points "
         "(points.py, hero_turn.py, hero_acts.py); shots used up, thrown things and reloading (shots.py); turn order, tactics, distance, reactions, nerve, conditions, stakes "
         "and spoils; "
         "abilities; creature kinds, ranks, groups, ecology, designs and loot; wayside encounters.",
         [A + "rules/combat/", A + "rules/ability_use.py", A + "rules/creature_kinds.py", A + "rules/designs.py",
          A + "rules/ecology.py", A + "rules/groups.py", A + "rules/loot.py", A + "rules/ranks.py", A + "rules/wayside.py"],
         key_files=[A + "rules/combat/fight.py", A + "rules/combat/points.py", A + "rules/ability_use.py", A + "rules/wayside.py"],
         tests=["src/tests/unit/rpg/test_fight.py", "src/tests/unit/rpg/test_encounters.py"],
         docs=["docs/rpg/design/combat.md", "docs/rpg/design/action-points.md", "docs/rpg/design/ammunition.md", "docs/rpg/design/edge-reactions-and-sustain.md",
               "docs/rpg/design/enemies.md", "docs/rpg/design/encounters.md"]),
    node("powers", "Powers", "rules",
         "Magic, hacking, faith and gear on one set of rules: what a world's powers may be, checked by name as its tree is "
         "accepted (contract.py), the kinds of harm and how each kind of creature stands to them (harm.py), and a power's own "
         "sums to hit and to harm (blow.py). A fight plays them: who an area takes (combat/areas.py) and what an aimed one "
         "may reach (combat/aims.py), and the condition one leaves, with its roll and its end (combat/afflictions.py). Outside "
         "a fight a power finds, opens a lock and mends (finding.py). Foes have them too (combat/foe_powers.py, foe_casting.py, "
         "foe_warnings.py): a strong one is gathered a turn ahead and told, and can be scattered or stepped out of. Companions "
         "pick them on their path (party/member_powers.py) and use them by themselves or as told (combat/companion_powers.py, "
         "party/powers.py). A world's sources and kinds are kept beside its creatures (world.py). How a world has its powers: "
         "what one needs, takes and counts (things.py, paying.py), what it risks (risk.py, trail.py), who notices "
         "(noticed.py) and where it is forbidden (crime/forbidden.py, crime/licences.py), how it is found or taught "
         "(learning.py) and the bond that lends it (bond.py). Powers worked over hours (workings.py) and a place's own wards, "
         "which bar, see or hold until one gives way (wards.py, opening.py).",
         [A + "rules/powers/"], key_files=[A + "rules/powers/contract.py", A + "rules/powers/harm.py", A + "rules/powers/blow.py", A + "rules/powers/finding.py",
                                           A + "rules/combat/afflictions.py", A + "rules/combat/areas.py", A + "rules/combat/aims.py",
                                           A + "rules/combat/foe_powers.py", A + "rules/combat/companion_powers.py", A + "rules/party/member_powers.py",
                                           A + "rules/powers/learning.py", A + "rules/powers/noticed.py", A + "rules/powers/things.py",
                                           A + "rules/powers/workings.py", A + "rules/powers/wards.py", A + "rules/powers/opening.py"],
         invariants=["A world names its own powers and kinds of harm; the rules know only the shared list of kinds.",
                     "A power refused spends nothing.",
                     "A working broken off costs only its hours; a ward holds no person's secret, and is never the main story's only way.",
                     "A condition is landed, counted and ended in one place, and a boss is never stunned."],
         tests=["src/tests/unit/rpg/test_powers.py", "src/tests/unit/rpg/test_afflictions.py", "src/tests/unit/rpg/test_finding.py",
                "src/tests/unit/rpg/test_foe_powers.py", "src/tests/unit/rpg/test_companion_powers.py", "src/tests/unit/rpg/test_power_ways.py",
                "src/tests/unit/rpg/test_power_law.py", "src/tests/unit/rpg/test_power_politics.py",
                "src/tests/unit/rpg/test_power_learning.py", "src/tests/unit/rpg/test_power_worlds.py",
                "src/tests/unit/rpg/test_power_workings.py", "src/tests/unit/rpg/test_power_wards.py", "src/tests/unit/rpg/test_ward_checks.py"], docs=["docs/rpg/design/powers.md"]),
    node("economy", "Economy & trade", "rules",
         "Trade with the people here and the world's markets, prices and quotes, currency, the economy's day, "
         "caravans and routes, hauling, livelihood, crafting, credit, property, laws over trade, the crime economy.",
         [A + "rules/economy/"], key_files=[A + "rules/economy/trade.py", A + "rules/economy/markets.py", A + "rules/economy/world.py"],
         tests=["src/tests/unit/rpg/test_trade_rule.py", "src/tests/unit/rpg/test_world_economy.py"],
         docs=["docs/rpg/design/economy.md", "docs/rpg/design/world-economy.md"]),
    node("crime", "Crime & law", "rules",
         "Stealing, locks and strongboxes, trespass, who notices, the law's record and reach, arrest, bribes, cells, "
         "bounties and hunters, wanted people, stolen goods, the law's tick. One context for every act (notice.Scene: "
         "the hero's where they stand, another's built by crime/scene.py at the act's own place and minute), the "
         "market chest (crime/chest.py), and other people's acts (crime/others.py, undertakings.md 7): a burglary's "
         "roll and haul, what those who saw it do, the box found robbed, the watch's one piece a day, a charge, the "
         "cells for their days or a run to a hideout and a place on the board, and bringing them in. They live in "
         "law.others (foundation/state/others_book.py), apart from the hero's record. A law with a judge hears a case "
         "(stealth-and-intrigue.md, section 13): bail and the day set, the four moves and the finding (court.py, "
         "court_moves.py, court_card.py), lies told there that come out (perjury.py), other people's hearings "
         "(others_court.py). The cells' other ways out, the one who helps and the chest of evidence are cells_ways.py; "
         "calling on the law's prisoners is visiting.py.",
         [A + "rules/crime/", A + "foundation/state/others_book.py"],
         key_files=[A + "rules/crime/steal.py", A + "rules/crime/record.py", A + "rules/crime/tick.py",
                    A + "rules/crime/others.py", A + "rules/crime/scene.py", A + "rules/crime/court.py",
                    A + "rules/crime/cells_ways.py"],
         tests=["src/tests/unit/rpg/test_crime_law.py", "src/tests/unit/rpg/test_intrigue_cells.py",
                "src/tests/unit/rpg/test_intrigue_law.py"],
         docs=["docs/rpg/design/crime-and-law.md", "docs/rpg/design/stealth-and-intrigue.md"]),
    node("intrigue", "Unseen, and as somebody else", "rules",
         "Who the hero is taken for, and what is done out of sight (stealth-and-intrigue.md). seen_as.py answers, for "
         "one person and one moment, whether they see the hero, a covered face or the one a look claims to be; "
         "reading.py settles it once a turn; as_seen.py writes what was seen on the right account, so a covered hero's "
         "deeds move no trust and no name of theirs. guise.py, claims.py, names.py, looks.py and marks.py are the looks, "
         "the false names and what gives them away; uncover.py what follows. gate.py and doors.py let a look through a "
         "door. hiding.py, following.py and overhearing.py are hiding, trailing and listening from there; kept.py what "
         "two people keep back. arrests.py and tie.py take whoever the law or the hero takes; debts.py and esteem.py "
         "say whose they are. captives*.py, freeing.py, free_ways.py and moves.py are those held: who took them, the "
         "price and the last day, the ways to free them, leading them home. quests.py reads the freed and guise "
         "conditions; view.py, captives_card.py and telling.py word it for the player.",
         [A + "rules/intrigue/", A + "foundation/state/intrigue_book.py", A + "foundation/state/captives_book.py",
          A + "session/upgrades/intrigue.py"],
         key_files=[A + "rules/intrigue/seen_as.py", A + "rules/intrigue/as_seen.py", A + "rules/intrigue/reading.py",
                    A + "rules/intrigue/gate.py", A + "rules/intrigue/hiding.py", A + "rules/intrigue/captives.py",
                    A + "foundation/state/intrigue_book.py"],
         invariants=["Who was taken in, who knows and who doubts never reaches the browser or a speaker's prompt.",
                     "Whom each person took the hero for is read once a turn, before the act, and every rule of the "
                     "turn asks that reading.",
                     "What a person didn't see the hero do moves neither their trust nor the hero's name; it is kept, "
                     "and counts once they learn who it was.",
                     "A campaign without the part reads as it did before: everybody sees the hero.",
                     "Nobody a world's author wrote as held is freed, moved or killed but by a rule that says so."],
         tests=["src/tests/unit/rpg/test_intrigue_reported.py", "src/tests/unit/rpg/test_intrigue_as_seen.py",
                "src/tests/unit/rpg/test_intrigue_names.py", "src/tests/unit/rpg/test_intrigue_speakers.py",
                "src/tests/unit/rpg/test_intrigue_captives.py", "src/tests/unit/rpg/test_intrigue_checks.py"],
         docs=["docs/rpg/design/stealth-and-intrigue.md"]),
    node("politics", "Politics", "rules",
         "Who holds power over a place (sovereign, law, market, customs, occupier) through the region > settlement > "
         "location chain, each policy's authority and revenue recipient, the watch rows the crime rules read, and "
         "policies laid over the economy's derived laws; the political kits as data, polities authored from a world's "
         "polity blocks (built at launch, their treasuries minted once) or founded in play, their checks, the "
         "polity card, and the political day at each midnight's close: legitimacy, the agenda and code-made "
         "proposals, sittings and votes, decisions in effect the next day; succession to vacant offices, challenges "
         "below 25 legitimacy, settlements' allegiance and secession, and the hero's petitions, favours, bribes and "
         "backing (the politics mechanic); relations, offers, vassalage and grants between polities, and "
         "corporations' boards, control and dividends; war without the hero's scenes: levies, marches, battles, "
         "sieges whose blockade closes the economy's routes, occupation, risings, captives and peace. Anathema "
         "(rules/politics/anathema.py, belief-and-culture.md 10.2): the faith issue brings excommunicate or pardon "
         "to a sitting (a devout bloc leans to act), the anathemas rows only politics writes, removal at a "
         "subject's death or fall, and the ruler's daily anathema cause; a polity block's creed and "
         "honours_sanctuary and a bloc's devout mark are kept. Schism (rules/politics/schism.py, 10.3): a "
         "theocratic or sect polity's challenge whose success founds a runtime creed built by code, a break-away "
         "polity keeping it and the record belief's resolver reads, all politics' state, in one batch.",
         [A + "rules/politics/"], key_files=[A + "rules/politics/authority.py", A + "rules/politics/effective.py", A + "rules/politics/state.py",
                                             A + "rules/politics/kits.py", A + "rules/politics/polities.py", A + "rules/politics/card.py",
                                             A + "rules/politics/day.py", A + "rules/politics/issues.py",
                                             A + "rules/politics/legitimacy.py", A + "rules/politics/sitting.py",
                                             A + "rules/politics/succession.py", A + "rules/politics/challenges.py",
                                             A + "rules/politics/allegiance.py", A + "rules/politics/acts.py",
                                             A + "rules/politics/relations.py", A + "rules/politics/corporate.py",
                                             A + "rules/politics/war.py", A + "rules/politics/government.py",
                                             A + "rules/politics/tellings.py", A + "rules/politics/anathema.py",
                                             A + "rules/politics/schism.py",
                                             A + "genesis/forge/world_forge_polities.py",
                                             A + "narration/game_master/telling_call.py"],
         invariants=["With no politics section, every reading equals today's: watch_rows returns the authored rows and "
                     "effective_model returns the stored profile itself.",
                     "An authored polity changes no law, market or customs reading of its world; only the sovereign "
                     "reading is new.",
                     "Runtime polities are capped (RUNTIME_POLITIES_MOST) and only they dissolve; the reducer refuses "
                     "the rest."],
         tests=["src/tests/unit/rpg/test_politics_authority.py", "src/tests/unit/rpg/test_politics_polities.py",
                "src/tests/rpg/worlds/test_world_polities.py", "src/tests/rpg/playthrough/test_politics_launch.py",
                "src/tests/unit/rpg/test_politics_day.py", "src/tests/unit/rpg/test_politics_influence.py",
                "src/tests/unit/rpg/test_politics_diplomacy.py", "src/tests/unit/rpg/test_politics_war.py",
                "src/tests/unit/rpg/test_politics_government.py", "src/tests/unit/rpg/test_politics_forge.py",
                "src/tests/unit/rpg/test_politics_cards.py", "src/tests/unit/rpg/test_politics_tellings.py",
                "src/tests/unit/rpg/test_belief_schism.py",
                "web/src/features/rpg/RpgPoliticsCards.test.tsx", "web/src/features/rpg/RpgWorldPolitiesPanel.test.tsx"],
         docs=["docs/rpg/design/politics.md"]),
    node("family", "Family & kin", "rules",
         "Kin as data: ties between people (partners, parents, siblings, guardians) with stable ids, from a world's "
         "people, population's households and play; the tie graph, partner states, ages, bands and shields read in "
         "foundation/state/kinship.py (the reducer holds the one-partner invariant and refuses every HARMS change "
         "against a child or a youth); current kin, their history and lineage (rules/family/kin.py), which politics' "
         "kin eligibility reads; ties from romance's vows and endings in the consequence step; children's safety where "
         "the owners filter first (fold-ins, the narrator's claims, the hero's acts); authored kin checked. What kin "
         "do (rules/family/news.py): word passed once, news of a death drawn before its ties end and landing on a "
         "fixed day with grief and a seeded feud (an avenger met on the road, rules/family/feuds.py), estates to "
         "heirs. The kin mechanic (rules/family/acts.py: a wedding, a marriage's end, a home, a child asked for, "
         "adopted or fostered) and the household's day (rules/family/home.py: births on the due day, care's state "
         "machine, milestones, household expenses, a spouse's request, a home lost), run last among the day rules. "
         "The hero's own kin from the new game's choices (rules/family/hero_kin.py), one HeroKinMade at launch. "
         "Family scenes, closeness at home and gifts (rules/family/scenes.py), told to the narrator; carers, wages, "
         "strain and absence on the day; naming, apprenticeship, a blood price (a feud's private bounty is crime's). "
         "A match through politics' marriage move and the causes a marriage or a feud gives a relation "
         "(rules/family/matches.py); the family card and its acts (rules/family/card.py). The world's people's own "
         "lives (rules/family/lives.py, living-world.md): a season's turn per settlement pairs, weds and starts "
         "terms and takes elders by age (PersonDied: the estate, then news from its own place and day, then the "
         "ties ended) under the World lives setting; world children born on the due day (PersonBorn) and named off "
         "the turn (lives_name folded as LivesNamed). Who of them has died, wed or had a child is the narrator's "
         "life_facts (rules/family/claims.py: facts, and claimed, the check that refuses an uncommitted one; a "
         "figure of speech, a hedge or a question claims nothing). Funerals (rules/family/funerals.py, "
         "belief-and-culture.md 11): one a death with kin news, a reading of place and day; attending is the kin "
         "act (FuneralAttended), remembered by each recipient as their news lands (FuneralRemembered). The "
         "family customs resolve field by field, the home culture's first (rules/belief/cultures.family_custom).",
         [A + "rules/family/"], key_files=[A + "foundation/state/kinship.py", A + "foundation/state/family_book.py",
                                           A + "rules/family/kin.py", A + "rules/family/outcomes.py",
                                           A + "rules/family/safety.py", A + "rules/family/ages.py",
                                           A + "rules/family/checks.py", A + "rules/family/news.py",
                                           A + "rules/family/acts.py", A + "rules/family/home.py",
                                           A + "rules/family/hero_kin.py", A + "rules/family/scenes.py",
                                           A + "rules/family/matches.py", A + "rules/family/card.py",
                                           A + "rules/family/lives.py", A + "rules/family/claims.py",
                                           A + "rules/family/funerals.py", A + "session/upgrades/family.py",
                                           A + "session/upgrades/world_lives.py"],
         invariants=["A person has at most one current partner (couple or wed), and none wed while a separated tie "
                     "stands; every reducer branch on PARTNER_WRITES holds it.",
                     "No change on HARMS names a child or a youth: the reducer refuses it, whatever path reached it.",
                     "A world's tie is never edited: a change in play is a family.tie_changes record by its id.",
                     "Wider kin are read, never stored; only lineage_of decides anything from ended ties."],
         tests=["src/tests/unit/rpg/test_family_kin.py", "src/tests/unit/rpg/test_family_home.py",
                "src/tests/unit/rpg/test_family_life.py", "src/tests/unit/rpg/test_family_lives.py",
                "src/tests/unit/rpg/test_mechanic_owners.py"],
         docs=["docs/rpg/design/family.md", "docs/rpg/design/living-world.md"]),
    node("chronicle", "Chronicle", "rules",
         "A record of what happened, kept outside the document (omnix_rpg_chronicle, migration 0229) and never read "
         "by a rule: a pure selector (rules/chronicle.py, its own owner) runs in run.py on a turn's whole applied list "
         "and the rows go to the repository's commit_turn, which inserts them after its conditional UPDATE with the "
         "revision's parent (record_revision into omnix_rpg_chronicle_lines; also on an out-of-turn save and on "
         "archiving). The rows that count are on the current revision's line of descent, one recursive query seeded "
         "with the current revision. witnessed is evidence (the hero's own deeds, a seen word on a turn whose "
         "presence was taken, a word heard there), never inference. A rewind or a restore is no event: its turn "
         "makes no rows. A row says what happened (telling.plain), a lie makes none, and an event and its own word are "
         "one row. Every reader takes stored rows through as_read: the journal's Chronicle (session/chronicle_view.py: "
         "the rows the hero knows, by season; all once the campaign ended) and the game master's digest "
         "(where an offence of the hero's no telling names them for has no doer); the line reads newest first by revision and ordinal both; export "
         "carries the current line only, in its exact reverse, and an import keeps the newest 2000.",
         [A + "rules/chronicle.py", A + "session/chronicle_view.py"],
         key_files=[A + "rules/chronicle.py", A + "session/chronicle_view.py",
                    A + "foundation/persistence/rpg_chronicle_repository.py", A + "migrations/0229_rpg_chronicle.sql",
                    "web/src/features/rpg/RpgChronicle.tsx"],
         invariants=["Every UPDATE omnix_rpg_campaigns that sets revision calls record_revision in the same function; "
                     "every INSERT INTO omnix_rpg_campaigns is one of four named roots.",
                     "A failed commit writes no rows; a submission already committed writes none again.",
                     "witnessed is set only from recorded evidence, never from where the hero ends the turn.",
                     "A rewind or a restore (RevisionRestored) makes no chronicle rows."],
         tests=["src/tests/unit/rpg/test_chronicle.py", "src/tests/persistence/test_rpg_chronicle_integration.py",
                "web/src/features/rpg/RpgChronicle.test.tsx"],
         docs=["docs/rpg/design/living-world.md"]),
    node("word", "News & reputation", "rules",
         "Word: one record for each thing that happened and is talked about, made by one maker (records.py) whoever "
         "calls it; each occasion it is told a transmission whose arrivals over open routes are worked out once and "
         "stored (travel.py: settlements, arrival_days, reach by weight, the law's and family's messengers); what a "
         "settlement tells of it by band, naming read in two passes (telling.py); the hero's deeds as word, the "
         "consequence step before the talk around the hero, every deed a word (a record where only the party saw "
         "it) with presence captured before the world's tick (deeds.py); the talk overhears word that has reached "
         "its settlement (ambient_talk reads rumours.news_here); family's news to kin on the messengers' days; politics' and war's news as word from its close, family's weddings and births in the deed step (world.py); reputation per "
         "settlement as a reading, lies exposed on the world's evidence, the willingness term and recognizes "
         "(reputation.py); the hero's claim, boast, denial, tales, carrying word and a crier (tales.py, the word "
         "mechanic); the tick's parts (day.py); word brought by travellers (brought.py, living-world.md section 3): a "
         "caravan's cargo taken at its departure and brought at its arrival in word's day before old word is dropped, "
         "a person a beat or the game master moves bringing word from the place before the move, a traveller on the "
         "road telling the hero (a hearing), a lost caravan's word due when it was. Rumours (rules/rumours.py) are a "
         "reader over it.",
         [A + "rules/word/"],
         key_files=[A + "rules/word/records.py", A + "rules/word/travel.py", A + "rules/word/telling.py",
                    A + "rules/word/reputation.py", A + "rules/word/deeds.py", A + "rules/word/tales.py",
                    A + "rules/word/day.py", A + "rules/word/world.py", A + "rules/word/kit.py", A + "rules/word/brought.py",
                    A + "session/upgrades/word.py"],
         invariants=["One maker: every word is made through rules/word/records.py; a word never changes once made, "
                     "new tellings are transmissions.",
                     "A transmission's arrivals are worked out once, when it starts, and stored; nothing recomputes "
                     "them.",
                     "Reputation is a reading: it writes no trust, standing, renown or names list.",
                     "Model output never decides what happened, who heard or when; tellings are derived by code."],
         tests=["src/tests/unit/rpg/test_word.py", "src/tests/unit/rpg/test_beats_and_rumours.py",
                "src/tests/unit/rpg/test_word_brought.py"],
         docs=["docs/rpg/design/news-and-reputation.md"]),
    node("belief", "Belief & culture", "rules",
         "Belief and culture: a resolver over a world's creeds and cultures (world data, checked at import: "
         "world.py), not a new owner. Who believes and how firmly is derived, never stored (creeds.py: a minor "
         "follows their guardian, else a parent, the hero first; an adult authored, else their parent's creed, the "
         "hero's at the child's coming of age; else a seeded roll over their first home's shares; then the schism "
         "records; lineage bounded at four generations); a person's own culture is their first home's, a place's "
         "local culture governs what happens there (cultures.py); what a card and dialogue are told (telling.py). "
         "Judging: a committed act breaks a taboo in taboos.py (a consequence step between crime's and witnessing; "
         "one TabooBroken an act, every violation by holder, the everyday ones once a day); judging.py moves each "
         "witness not of the party once a turn by the strongest of what people's memory says they saw (profaned, "
         "saw_deed), by devotion's column; party judges members (a creed's tenets in their leanings, a profaned "
         "deed); word carries profaned and renounced; standing.py reads the hero's standing with a creed and a "
         "culture where asked and gives willingness its terms, nothing stored; days.py reads the calendar's "
         "observance days, rest days and festivals and what they do (observant believers at their creed's place "
         "within its hours, read by routines' whereabouts; believers' stalls shut on a no-work day, read by trade; a "
         "festival's one demand term in the economy's day; a gathering's crowd for crime's steal; the day's name for "
         "small talk and the narrator); a lodging's guest-right makes harm_host a taboo; family's customs, naming and "
         "funerals read the home culture (rules/family/funerals.py). law.py says where sacred law holds (crime marks the "
         "act's own offence sacred: severity +1, the fine times 3/2) and where sanctuary does (the rite takes it; "
         "crime's arrest, hunters, wayside bands and avengers wait outside while it holds). The hero's acts of faith are the rite mechanic (acts.py: prayer, offering, service, "
         "initiation, renouncing, confession and the penance it asks, pilgrimage; refused with a reason and no time "
         "spent); course.py (a consequence step after judging) ends a pilgrimage on arrival, settles a fast from "
         "survival's by mark and the midnight's DayBegan, and ends sanctuary; day.py (inside the world tick's segment "
         "loop after the law's step, and at each midnight) lapses penances and pilgrimages, ends sanctuary at its "
         "term and keeps the section bounded. It owns only the hero's creed and its history, rites, pilgrimage, penance, forgiveness, sanctuary and the "
         "day's taboos broken (the belief section, foundation/state/belief_book.py). A world's creeds and cultures are "
         "its play section ``belief``, checked at release; the World Forge writes them from its cultures and "
         "\"Creeds and Beliefs\" stages (genesis/forge/world_forge_belief.py).",
         [A + "rules/belief/"],
         key_files=[A + "rules/belief/world.py", A + "rules/belief/creeds.py", A + "rules/belief/cultures.py",
                    A + "rules/belief/state.py", A + "rules/belief/telling.py", A + "rules/belief/taboos.py",
                    A + "rules/belief/judging.py", A + "rules/belief/standing.py", A + "rules/belief/acts.py",
                    A + "rules/belief/course.py", A + "rules/belief/day.py", A + "rules/belief/days.py",
                    A + "rules/belief/law.py",
                    A + "foundation/state/belief_book.py",
                    A + "session/upgrades/belief.py"],
         invariants=["Nothing about the world's people's belief is stored: creed and devotion are derived from the "
                     "seed, the person, kinship (ended ties included), the hero's creed history, schism records and "
                     "the world's shares.",
                     "No god acts by any rule; the model never decides whether a deed offends or a rite was kept.",
                     "No minor is the actor of a rite, penance, pilgrimage or sanctuary (refused by the reducer).",
                     "One witness list: belief and party read people's memory's profaned and saw_deed notes; each "
                     "person is moved once a turn for what they saw, never for what they only heard; Light moves "
                     "nobody.",
                     "Every collection the belief section keeps is bounded; no bound forgets something in force."],
         tests=["src/tests/unit/rpg/test_belief_who.py", "src/tests/unit/rpg/test_belief_judging.py",
                "src/tests/unit/rpg/test_belief_rites.py", "src/tests/unit/rpg/test_belief_customs.py",
                "src/tests/unit/rpg/test_belief_law.py", "src/tests/unit/rpg/test_belief_forge.py",
                "src/tests/rpg/worlds/test_world_belief.py"],
         docs=["docs/rpg/design/belief-and-culture.md"]),
    node("people_rules", "People & dialogue", "rules",
         "The dialogue plan and what a person will do for the hero (disposition, profiles, asks, offers, replies, "
         "threats, names), what people remember, the secrets filter, rumours, towns peopled on arrival, people's "
         "routines through the day, and the talk within the hero's earshot (ambient_talk: two people's conversation "
         "planned by code, the last consequence step; what the hero overhears is heard in the turn; its lines are "
         "written after it by narration/talk_lines.py, checked speaker by speaker, shown by session/around_you.py).",
         [A + "rules/dialogue/", A + "rules/people_memory.py", A + "rules/secrets.py", A + "rules/rumours.py",
          A + "rules/population.py", A + "rules/routines.py", A + "rules/ambient_talk.py"],
         key_files=[A + "rules/dialogue/plan.py", A + "rules/dialogue/disposition.py", A + "rules/secrets.py", A + "rules/routines.py",
                    A + "rules/ambient_talk.py"],
         invariants=["secrets.py is the one filter between a world's secrets and anything shown or sent to a model.",
                     "A conversation the hero overhears is planned by code and committed in the turn: its speakers, its "
                     "topic, what each may say and what the hero learns; the model only phrases it afterwards "
                     "(ambient-talk.md)."],
         tests=["src/tests/unit/rpg/test_dialogue_plan.py", "src/tests/unit/rpg/test_secrets.py", "src/tests/unit/rpg/test_routines.py",
                "src/tests/unit/rpg/test_ambient_talk.py"],
         docs=["docs/rpg/design/dialogue.md", "docs/rpg/design/real-people.md", "docs/rpg/design/routines.md",
               "docs/rpg/design/ambient-talk.md"]),
    node("occupation", "Work & days", "rules",
         "What people do for a living (undertakings.md, section 3): one reading of someone's work, work_of (what, "
         "where, which hours, whom for, with whom), read from a routine step's kind (work, home, leisure, duty) and a "
         "routine's job.for, a broker's floor and the place someone trades from; a day with no marks has its work "
         "guessed, and a guess is only for planning around (never a workmate or an employer). role_of is the one answer "
         "to what someone's work is: a new job's name from a closed list, else the world's role, which is never "
         "written to; the rules that ask about work (lenders, fences, keepers, givers of work, prompts) read it, those "
         "that ask who someone is keep role. Free hours are the waking hours left once work is out. Only a change of "
         "work is stored: the jobs part, one row a person, written by WorkChanged alone (foundation/state/jobs_book.py); "
         "routines.days_of lays it over the world's days (the old work's steps out, the new hours in at the new place, "
         "sleep kept, empty hours at home) before the broker's floor, and whereabouts, crime's notice and places and "
         "the party read days_of. Made people keep their marks and sleep (population.marked_day).",
         [A + "rules/occupation.py", A + "foundation/state/jobs_book.py", A + "session/upgrades/undertakings.py"],
         key_files=[A + "rules/occupation.py", A + "foundation/state/jobs_book.py", A + "rules/routines.py"],
         invariants=["One reading of someone's work: work_of; one answer to what their work is: role_of. The world's "
                     "role is never written to.",
                     "A guessed day is only for planning around: it never makes anyone a workmate, an employer or a "
                     "place short of hands.",
                     "jobs is written by WorkChanged alone; where someone is stays routines.whereabouts' to say, "
                     "through days_of."],
         tests=["src/tests/unit/rpg/test_occupation.py"],
         docs=["docs/rpg/design/undertakings.md", "docs/rpg/design/npc-lives.md"]),
    node("undertakings", "What people are up to", "rules",
         "The world's people's own doings (undertakings.md): troubles (who owes whom, who is short, who wants out of "
         "their work; ordinary life gives one a week at most, time settles them), a bent for people nobody has met "
         "(seeded, stored nowhere until it decides something, then kept and read by profile_of), the choice at each "
         "day's turn-over (an open trouble a kind can answer, weighed by character and means, under the setting's cap), "
         "steps planned in someone's free hours and held as reservations whereabouts reads below the hero's scene, "
         "meeting places within reach, an undertaking's pot in the coin book, and venture: a stall of one's own that "
         "the market's day runs (rules/economy/ventures.py), and burgle: a box in reach, a partner met, the place "
         "looked over, a tool bought, and a night window (rules/undertakings/window.py) the world tick settles at its "
         "minute, put off once when the hero stands there or a member is away. Who knows whom (rules/acquaintance.py). "
         "How the hero finds out (rules/undertakings/finding.py): six facts kept apart in undertakings.known, a topic "
         "of ambient talk heard out of doors too (lowered voices for a careful lawless pair), listening closer as a "
         "turn of its own mechanic, signs from steps the hero was there for, chatter's cue, and the Journal's card "
         "(rules/undertakings/card.py). Taking part (rules/undertakings/moves.py): the moves of section 9 by the card's "
         "buttons or typed words read into the same scene choices (family undertaking), the hero's part kept with what "
         "they did, being told by a trusted member just spoken with; the window reads a warning, the watch told where "
         "and when, a tool spoiled, a box robbed first. What members hold against the hero (rules/undertakings/"
         "doubts.py): doubts with a reason, passed on when members meet, acted on a step a day, the sign first. The "
         "day itself (rules/undertakings/played.py): a window with the hero in it, or lying in wait, opens and is "
         "played (the act at the hero's turn, else the end); in it and away, they wait for the hero to the end; the "
         "hero's share or the whole bag; expected_at, what the hero believes is on, stops a wait, a sleep and time "
         "away. accomplice (rules/undertakings/accomplice.py): the hero's own offence for helping, knowing what it "
         "was for, cleared by telling the watch first. revenge (rules/undertakings/kinds/revenge.py): a wrong against "
         "the hero answered by blackening their name, only after word that they have been asking about the hero. "
         "Ordinary life's kinds (kinds/talk.py, a talk both keep and a decision): raise_coin, employment (a hand's "
         "work by WorkChanged), collect (another's debt naming them), learn (a teaching tie), help (a friend's need) "
         "and make_peace (a go-between). Finding out: search (kin far away miss one in the cells; who saw them taken "
         "and the watch are asked) and investigate (a wrong with no known doer; whom the watch would ask; a named "
         "doer is known and the pieces go to the case, crime.others.pieces). More crime: sabotage (burgle's steps and "
         "window against a wronger's place, commit(kind='sabotage'), nothing taken) and blackmail (a talk with a doer "
         "they saw and kept quiet about: paid, refused, or reported as a threat). Lives that change (lives-that-change.md): "
         "courtship (two talks for a pair World lives chose; warmer or hurt, cold kin mind); organize (three with one grievance press "
         "their polity: OthersPetitioned); relocate (a move to kin or a friend elsewhere: HomeMoved in the homes part, "
         "rules/homes.py, read by person_settlement, routines and the market's households). rob (a caravan on a road "
         "through their region: CaravanRobbed) and fence (goods a theft carried off, sold at a third to the town's "
         "richest stall; people's goods in homes, crime.others' haul) and smuggle (goods carried past a customs post "
         "into another region and sold at full price, or seized). "
         "The report leaves all of it out but what the hero learned and their part (view.reported).",
         [A + "rules/undertakings/", A + "rules/meeting_places.py", A + "rules/acquaintance.py", A + "rules/economy/ventures.py",
          A + "foundation/state/undertakings_book.py"],
         key_files=[A + "rules/undertakings/choose.py", A + "rules/undertakings/steps.py", A + "rules/undertakings/finding.py",
                    A + "rules/undertakings/moves.py", A + "rules/undertakings/doubts.py",
                    A + "rules/undertakings/played.py", A + "rules/undertakings/accomplice.py",
                    A + "rules/undertakings/kinds/revenge.py", A + "rules/undertakings/kinds/talk.py",
                    A + "rules/undertakings/kinds/venture.py", A + "rules/economy/ventures.py",
                    A + "foundation/state/undertakings_book.py", A + "rules/undertakings/view.py"],
         invariants=["No one becomes a criminal from nothing, and nobody on section 4's list is ever picked.",
                     "Nothing is made or lost: a pot's coin moves by transfers, and an undertaking ends only with its "
                     "pot empty.",
                     "A reservation shows an innocent activity; every change of this plan is left out of a turn's "
                     "report, and the world's time is reported once.",
                     "Anything that lands on the hero comes after a sign and a turn: a member acts a step a day at "
                     "most, past the step before (the book refuses anything else); revenge waits for its word to "
                     "reach the hero on an earlier day.",
                     "What the hero believes is on is read from the facts they know, never from the real window."],
         tests=["src/tests/unit/rpg/test_undertakings.py", "src/tests/unit/rpg/test_undertakings_day.py",
                "src/tests/unit/rpg/test_undertakings_finding_out.py",
                "src/tests/unit/rpg/test_undertakings_more_crime.py",
                "src/tests/unit/rpg/test_undertakings_courtship.py",
                "src/tests/unit/rpg/test_undertakings_organize.py",
                "src/tests/unit/rpg/test_undertakings_rob.py",
                "src/tests/unit/rpg/test_undertakings_relocate.py",
                "src/tests/unit/rpg/test_undertakings_goods.py",
                "src/tests/unit/rpg/test_lives_review_goods.py"],
         docs=["docs/rpg/design/undertakings.md", "docs/rpg/design/lives-that-change.md"]),
    node("social_life", "People with each other", "rules",
         "The world's people's lives with each other (social-life.md). Ties (rules/social/ties.py): how two know each "
         "other (household, neighbours by a seeded block of homes, workmates, one creed's services, and kept words: "
         "teaching, business, outside the law) and each side's warmth, -3 to 3, starting mild from the seed and the "
         "bent or where the author wrote it; a row in social.ties only once something moved it, at most a step a week "
         "a side, fading back after sixty days; caps of 8 a person and 200 in all, a quarrel taking the mildest row's "
         "place. Talk is told their manner as anyone could see it, never why (chatter.to_each_other), and a tie makes "
         "a name in acquaintance.knows. Meetings (rules/social/meetings.py): each active settlement's day gets one for "
         "every five named adults (one away from the hero, twenty in the world), a drink, a meal, a call, an errand or "
         "company, in both people's free hours at an open place within reach; held in social.today, read by "
         "routines.whereabouts below a step and a service. Together (rules/social/together.py): half an hour awake at "
         "one close place, or in the open with a reason; chance encounters drawn, not searched for; what came of it "
         "one seeded roll (chat, got on, helped, argued, made up), a quarrel trouble at -2. The day's part "
         "(rules/social/day.py) runs on both sides of undertakings': what came of the day that ends first, the new "
         "day's meetings last. Telling (rules/social/telling.py): private things (a trouble, a step seen, a quarrel, "
         "what someone was told) pass one at a meeting, weakening from saw to told to they say, never to a stranger "
         "but by the candid, never about a child, kin or a close friend, as a trouble's shares allow; kept six a "
         "person for thirty days or until settled; the watch is led along them, hearsay never evidence.",
         [A + "rules/social/", A + "foundation/state/social_book.py", A + "session/upgrades/social.py"],
         key_files=[A + "rules/social/ties.py", A + "rules/social/meetings.py", A + "rules/social/together.py",
                    A + "rules/social/telling.py", A + "rules/social/day.py", A + "foundation/state/social_book.py"],
         invariants=["How people feel about each other is never worked out from how they feel about the hero, and "
                     "the start is the bent's, never the written profile's.",
                     "A tie is written only when something moved it; nothing here is in a turn's report.",
                     "The writer is told a pair's manner, never its cause.",
                     "A private thing is known only to someone who was with someone who knew it; an author's "
                     "knowledge and secrets and the hero's confidences are never passed on."],
         tests=["src/tests/unit/rpg/test_social_ties.py", "src/tests/unit/rpg/test_social_meetings.py",
                "src/tests/unit/rpg/test_social_telling.py", "src/tests/unit/rpg/test_social_what_shows.py"],
         docs=["docs/rpg/design/social-life.md"]),
    node("aspirations", "What people want from life", "rules",
         "What the world's people want from life (npc-lives.md). Where one comes from (rules/aspirations/nature.py): "
         "their row, else an author's mark on a goal (aspires, none included), else nothing for an author's person "
         "with unmarked goals (Q-711), else their nature by the seed: four adults in ten, by weights among the kinds "
         "open to them; never anyone undertakings never picks. What it is of is settled when the row is written. "
         "Trades (rules/aspirations/trades.py): a closed list tied to the market's goods; what someone can do from "
         "their row, the author's trades, a made person's job words, shopkeeping and the own craft of whoever trades "
         "from a place; a level not given drawn by the seed. What the hero sees (rules/aspirations/view.py): code "
         "decides whether they tell (shares, trust 20, candour 4), goals_told keeps a marked goal from every reader "
         "until told, a profile's wants waits with it, and code's now line says a job taken since. Only "
         "AspirationLearned leaves the server; a made town, a profile and an extension go by ids. Getting there "
         "(rules/aspirations/kinds.py, lessons.py, day.py): someone with no trouble to answer may begin an "
         "undertaking for the next thing still missing (undertakings.choose owns the begin), at most once in 120 days a "
         "person and 300 a town; the only one doing a needed work stays. A lesson holds teacher and pupil at its hour "
         "(rules/routines.py); lessons_day counts a day both kept, thirty make them able, ninety with none end it. "
         "lives_day reaches, ends or resumes rows; settle_day hands a failed way to after_undertaking. Changing "
         "direction (rules/aspirations/turns.py): two ways failed in 180 days, or none left, set it aside or take a "
         "neighbour; the hero seen spoiling it is a wronged trouble; out of the cells, a death in the family, a "
         "falling-out with the one they work for or a quarrel ended unmended may turn them, one in three; a teacher at "
         "odds with their master costs a step of the master's tie; the hero's word (dialogue topics urge_aspiration, "
         "dissuade_aspiration) is decided by code, once a season. Coming back (rules/aspirations/back.py, read once a turn "
         "by session/turn/run.py): a settlement left is SettlementLeft; back after 14 days, up to three visible "
         "changes among people met by then are ChangesSeen and the hero's lines; the person's lore entry carries "
         "since_you_met. Later aspirations (step 5): be_forgiven, from a new wrong by a warm one, is carried by "
         "make_peace as amends, which forgives the wrong; mastery is lessons from a master, 60 more days.",
         [A + "rules/aspirations/", A + "foundation/state/aspirations_book.py", A + "session/upgrades/aspirations.py"],
         key_files=[A + "rules/aspirations/nature.py", A + "rules/aspirations/trades.py",
                    A + "rules/aspirations/view.py", A + "foundation/state/aspirations_book.py",
                    A + "rules/aspirations/kinds.py", A + "rules/aspirations/lessons.py",
                    A + "rules/aspirations/day.py", A + "rules/aspirations/turns.py",
                    A + "rules/aspirations/back.py"],
         invariants=["Nearer only by what happened: no percentage, and nothing earned is held back.",
                     "A marked goal reaches no prompt, topic or memory until the hero knows of it.",
                     "Nobody undertakings never picks has an aspiration."],
         tests=["src/tests/unit/rpg/test_aspirations_wanting.py",
                "src/tests/unit/rpg/test_aspirations_getting_there.py",
                "src/tests/unit/rpg/test_aspirations_changing.py",
                "src/tests/unit/rpg/test_aspirations_back.py",
                "src/tests/unit/rpg/test_aspirations_later.py"],
         docs=["docs/rpg/design/npc-lives.md"]),
    node("conduct", "The hero's conduct, and who noticed", "rules",
         "What the hero's own deeds say of them (conduct-and-character.md, sections 3 to 5). One reader says what the "
         "hero did in a turn from its committed changes (rules/deeds.py; the party's deeds_in is built on it). "
         "counting.py says which of them count and for what; the arithmetic, the words and the acts kept behind them "
         "are the part's own (foundation/state/conduct_book.py: four scales of -100 to 100 in tenths, a day's limits, "
         "whom the hero struck, what each theft took). It runs as a turn's last step (_people_changed in "
         "session/turn/run.py), whether or not anyone saw. telling.py words it for the player: the You card's lines, "
         "the turn's your_character line, a finished tale's last page. ways.py opens the ways of a quest an author "
         "marked with a word (conduct), and takes the closed ones out of whatever leaves the server. Letting someone "
         "who yielded go is a turn of its own (rules/combat/yielded.py, mechanic spare). Who was there and who missed "
         "something is kept with each turn (rules/noticing.py, foundation/state/witnesses.py), and every reader that "
         "tells a person what happened, talk, narration and word among them, asks it first.",
         [A + "rules/conduct/", A + "rules/deeds.py", A + "rules/noticing.py", A + "foundation/state/conduct_book.py",
          A + "foundation/state/witnesses.py", A + "session/upgrades/conduct.py"],
         key_files=[A + "rules/deeds.py", A + "rules/conduct/counting.py", A + "rules/conduct/ways.py",
                    A + "rules/noticing.py", A + "foundation/state/conduct_book.py"],
         invariants=["Conduct belongs to the player and to conditions code checks: no prompt of any kind holds it, and "
                     "no person, creed or law reads it.",
                     "Every deed is read from a committed change, never from the player's words or a model's reading.",
                     "A person is told of an act only if they noticed it, or learned of it since.",
                     "A quest's way that isn't open is offered to nobody, does nothing, and leaves the server only "
                     "once taken."],
         tests=["src/tests/unit/rpg/test_conduct_counting.py", "src/tests/unit/rpg/test_conduct_sparing.py",
                "src/tests/unit/rpg/test_conduct_telling.py", "src/tests/unit/rpg/test_conduct_ways.py",
                "src/tests/unit/rpg/test_noticing.py", "src/tests/rpg/playthrough/test_conduct.py"],
         docs=["docs/rpg/design/conduct-and-character.md"]),
    node("character", "What events make of people", "rules",
         "The world's people changed, rarely, by great events (conduct-and-character.md, sections 6 and 7). events.py "
         "notes them from a turn's committed changes as they happen (a death in the family, the cells, being let go, a "
         "robbery, a wish reached or given up, a quarrel never mended, three thefts nobody answered for), in the turn's "
         "last step and on every turn but a rewind. day.py goes through what is held once a day, in the world tick "
         "(last in the day, _undertakings_day), the gravest first: a seeded roll, a year between a person's changes and a quarter "
         "between a settlement's. table.py says what each may change: one trait by one, or one leaning by one step. "
         "company.py keeps what each companion has seen the hero do and may let it change them. author.py is a world "
         "fact's own effect (character in its consequence). now.py says who someone is by now: undertakings, crime, "
         "talk and the party read people through it, never the profile alone. telling.py words it: to the writer as "
         "what_has_become_of_them, on the person's card once the hero has spoken with them again.",
         [A + "rules/character/", A + "foundation/state/character_book.py"],
         key_files=[A + "rules/character/events.py", A + "rules/character/day.py", A + "rules/character/table.py",
                    A + "rules/character/now.py", A + "rules/character/company.py", A + "rules/character/telling.py",
                    A + "foundation/state/character_book.py"],
         invariants=["The kept profile and bent are never rewritten: a change is a row of its own, laid over them.",
                     "Never a child, someone passing through, or whom their author marked settled.",
                     "A change has a reason, and one that names a secret is shown without it.",
                     "No writer is told a leaning's name."],
         tests=["src/tests/unit/rpg/test_character_changing.py", "src/tests/unit/rpg/test_character_company.py",
                "src/tests/rpg/playthrough/test_character.py"],
         docs=["docs/rpg/design/conduct-and-character.md"]),
    node("quests", "Quests, story & direction", "rules",
         "Quests of several steps, arrival quests, leads and the game master's stories, director quests, quest marks; "
         "the story threads (acts, clocks, choices, growth); pressures; what the game master may invent and its bounds; the story's pace: a run of idle turns asks the game master, and a peak's breath holds "
         "its trouble back (direction.py).",
         [A + "rules/quest/", A + "rules/arc/", A + "rules/pressures.py", A + "rules/inventions.py", A + "rules/direction.py"],
         key_files=[A + "rules/quest/progress.py", A + "rules/quest/story.py", A + "rules/arc/turn.py", A + "rules/direction.py"],
         tests=["src/tests/unit/rpg/test_quest_steps.py", "src/tests/unit/rpg/test_story_arc.py", "src/tests/unit/rpg/test_story_pacing.py"],
         docs=["docs/rpg/design/quests.md", "docs/rpg/design/main-story.md", "docs/rpg/design/dynamic-quests.md"]),
    node("party", "Party", "rules",
         "Who travels with the hero: joining and leaving, callings and orders, deeds and bonds, pairs, growth and "
         "paths, romance, personal stories, interjections, scouting, the party's daily upkeep.",
         [A + "rules/party/"], key_files=[A + "rules/party/join.py", A + "rules/party/deeds.py", A + "rules/party/upkeep.py"],
         tests=["src/tests/unit/rpg/test_party_joining.py"], docs=["docs/rpg/design/party.md"]),
    node("hero", "Hero, gear & needs", "rules",
         "The hero's progression and growth tree, requests (quests, practice, status), services, items and gear, "
         "equipment, rest, survival and needs, the level's budgets.",
         [A + "rules/player/", A + "rules/interactions/", A + "rules/rest.py", A + "rules/survival.py", A + "rules/budgets.py"],
         key_files=[A + "rules/player/progression.py", A + "rules/player/tree.py", A + "rules/interactions/items.py",
                    A + "rules/interactions/gear.py", A + "rules/rest.py"],
         tests=["src/tests/unit/rpg/test_progression.py", "src/tests/unit/rpg/test_items_and_rest.py"],
         docs=["docs/rpg/design/progression.md", "docs/rpg/design/gear-and-items.md", "docs/rpg/design/needs.md"]),
    # ---- foundation
    node("state", "Campaign state & reducer", "foundation",
         "The closed vocabulary of StateChange values, reduce(document, changes) (the one place campaign state "
         "changes), the typed sections and CampaignStateView, section accessors named once, proposals, and the "
         "reducer's books (coin, law, gear, affection, bond).",
         [A + "foundation/state/"], key_files=[A + "foundation/state/changes.py", A + "foundation/state/reducer.py",
                                               A + "foundation/state/sections.py", A + "foundation/state/access.py",
                                               A + "foundation/state/view.py", A + "foundation/state/proposals.py"],
         invariants=["Only the reducer writes the document (AL019).", "A section's keys are named once; no string-key reads of simulation_state/runtime_state (AL020)."],
         tests=["src/tests/unit/rpg/test_state_changes_reducer.py", "src/tests/unit/rpg/test_state_access.py"]),
    node("repositories", "Repositories", "foundation",
         "PostgreSQL repositories for every RPG table: campaigns stored in parts (head + changed parts), turns, "
         "patches and narrations, foreground submissions, proposals, map instances, interiors, worlds and "
         "generation, voices and speech audio, profiles, portraits, director drafts, lore review, overheard lines (talk lines), newborns' naming budgets, the chronicle and its lines of descent, narration takes and their choice; save packages.",
         [A + "foundation/persistence/"], key_files=[A + "foundation/persistence/document_parts.py", A + "foundation/persistence/rpg_repository.py",
                                                     A + "foundation/persistence/rpg_proposal_repository.py",
                                                     A + "foundation/persistence/foreground_submission_repository.py",
                                                     A + "foundation/persistence/turn_narrations.py", A + "foundation/persistence/state_delta.py"],
         invariants=["Cached or reassembled documents keep JSONB key order (shorter keys first, then bytewise)."],
         tests=["src/tests/unit/rpg/test_document_parts.py", "src/tests/rpg/persistence/"]),
    node("model_access", "Model access", "foundation",
         "The RPG's one boundary to the provider service: the model route from settings, an app LLM gateway, "
         "foreground-first priority for a turn's calls, counting the calls a turn makes, and recording what each was "
         "sent, answered and made of (model_records: in the gates always, in play through prompt_inspector's queue and "
         "writer while the workspace's operator has it on; provider_access is the only acquisition, AL023).",
         [A + "foundation/provider_access.py", A + "foundation/llm_app_gateway.py", A + "foundation/llm_gateway_adapter.py",
          A + "foundation/llm_priority.py", A + "foundation/model_calls.py", A + "foundation/model_records.py",
          A + "foundation/prompt_inspector.py", A + "foundation/persistence/rpg_model_call_repository.py",
          A + "foundation/semantic_packet_contract.py"],
         key_files=[A + "foundation/provider_access.py", A + "foundation/llm_app_gateway.py", A + "foundation/model_calls.py",
                    A + "foundation/model_records.py"],
         invariants=["No world secret in a model's prompt: the gates' canary runs scan every recorded request."],
         tests=["src/tests/unit/rpg/test_llm_gateway_adapter.py", "src/tests/unit/rpg/test_rpg_llm_route.py",
                "src/tests/unit/rpg/test_model_records.py", "src/tests/unit/rpg/test_prompt_inspector.py",
                "src/tests/persistence/test_rpg_model_call_records_integration.py", "src/tests/unit/rpg/test_model_prompts.py",
                "src/tests/unit/rpg/test_prompt_canaries.py"]),
    node("tracing", "Tracing & turn stream", "foundation",
         "A turn's events, or another take's, in order for the play screen's stream (turn_stream), pipeline spans and stage metrics, "
         "trace headers, debug logging, timeline and tick-diff analytics.",
         [A + "foundation/turn_stream.py", A + "foundation/performance_trace.py", A + "foundation/debug_logging.py",
          A + "foundation/response_trace_headers.py", A + "foundation/analytics/"],
         key_files=[A + "foundation/turn_stream.py", A + "foundation/performance_trace.py"]),
    node("core", "Determinism & safe values", "foundation",
         "Seeded randomness and ids by purpose (core/determinism.py), seasons, tolerant readers of loosely typed "
         "state (safe_values), the foundation's contracts, dynamic NPC profiles, the world sandbox helpers.",
         [A + "foundation/"], key_files=[A + "foundation/core/determinism.py", A + "foundation/safe_values.py",
                                         A + "foundation/contracts.py"],
         invariants=["Turn-path randomness is seeded and named by purpose (AL013)."],
         tests=["src/tests/unit/rpg/test_safe_values.py"]),
    # ---- platform
    node("gateway", "Omnix gateway", "platform",
         "The FastAPI gateway mounts the rpg and hermes features' routers and serves the SSE stream. Sign-in, "
         "request guard and rate limits apply before an RPG route. The Omnix map's gateway node.",
         ["src/app/composition/gateway/"], port="8000", key_files=["src/app/composition/gateway/feature_registry.py"]),
    node("job_worker", "Job worker", "platform",
         "The standalone job worker claims RPG jobs (SKIP LOCKED, per-attempt leases) and runs the feature's handlers.",
         ["src/app/composition/worker/", "src/app/jobs/"], docs=["docs/architecture/ADR-0013-durable-job-fencing.md"]),
    node("providers", "Model providers", "platform",
         "The shared provider service and model routes: LM Studio or llama.cpp locally, Claude CLI and other cloud "
         "routes; structured output for World Forge.",
         ["src/app/providers/"], key_files=["src/app/providers/model_route.py"]),
    node("voice_platform", "Voice platform", "platform",
         "The shared cast speech: voice casting by description, the speech plan in sentences, one sentence per "
         "request as streamed PCM16, designed voices on the VoiceDesign engine.",
         ["src/app/platform/voice/"], key_files=["src/app/platform/voice/speech_service.py", "src/app/platform/voice/voice_casting.py"]),
    node("image_platform", "Image generation", "platform",
         "The image feature the RPG uses for world and campaign pictures and creature portraits.",
         ["src/app/platform/image/"]),
    node("postgres", "PostgreSQL (RPG tables)", "platform",
         "omnix_rpg_* tables: campaigns and their parts, turns, snapshots, submissions, deliveries and responses, "
         "proposals, maps, worlds, scenarios and generation runs, voices; jobs. RPG migrations live beside feature.py.",
         [A + "migrations/", "src/app/persistence/unit_of_work.py"], port="5432",
         invariants=["Schema changes are forward migrations; PG tests use a scratch database (OMNIX_TEST_DATABASE_URL)."]),
    node("world_bundles", "World bundles", "platform",
         "The worlds Omnix ships with, as bundles: The Market Road (the starter world, as readable source), Aurelia "
         "and Vesper-9.",
         ["resources/examples/rpg/world-bundles/"]),
    node("hermes_sidecar", "Hermes sidecar", "platform", "The Hermes agent sidecar, when enabled.",
         ["src/app/providers/hermes_client.py"], port="8642"),
]

EDGE_KINDS = {
    "http": "HTTP request",
    "sse": "Server-sent events (one-way push)",
    "sql": "PostgreSQL access",
    "calls": "In-process call",
    "uses": "Builds on another node's types (no call of its own)",
    "enqueues": "Queues a durable job",
    "runs": "The job worker runs the job's handler",
    "mounts": "The gateway mounts the routers",
    "reads": "Reads data files",
    "writes": "Writes generated files",
}

# (from, to, kind, label)
EDGE_ROWS = [
    # client
    ("web_play", "web_turn", "calls", "the composer, cards and replies submit through the turn store"),
    ("web_play", "web_maps", "calls", "map dialog, tactical grid"),
    ("web_play", "web_voices", "calls", "speak buttons"),
    ("web_play", "web_gm", "calls", "header panels"),
    ("web_turn", "web_api", "calls", "POST turn, resume, rewind, loadout"),
    ("web_maps", "web_api", "calls", "map definitions, overlays, map actions, tactical moves"),
    ("web_forge", "web_api", "calls", "library, generation, launch"),
    ("web_voices", "web_api", "calls", "speech-plan, speech-audio, voices"),
    ("web_gm", "web_api", "calls", "game master, director, Hermes"),
    ("web_api", "gateway", "http", "/api/rpg/*, /api/hermes/rpg/*"),
    ("gateway", "web_turn", "sse", "/api/rpg/sessions/{id}/submissions/{submission_id}/stream"),
    # edge
    ("gateway", "feature", "mounts", "FEATURE in the feature catalog: routers, job handlers"),
    ("gateway", "play_routes", "mounts", "create_rpg_routes_router, compatibility router"),
    ("gateway", "map_routes", "mounts", "feature routes"),
    ("gateway", "world_routes", "mounts", "feature routes"),
    ("gateway", "hermes", "mounts", "hermes feature routers"),
    ("feature", "postgres", "sql", "migrations/ applied at startup"),
    ("play_routes", "turn_route", "calls", "/turn, /resume, /rewind: execute_foreground_rpg_turn; /loadout-action: submit_rpg_turn"),
    ("map_routes", "turn_route", "calls", "map actions and tactical moves as structured-action turns (submit_rpg_turn)"),
    ("hermes", "turn_route", "calls", "approved command: canonical_submitter -> submit_rpg_turn"),
    ("hermes", "hermes_sidecar", "http", "suggestions, plans, sequence review"),
    ("play_routes", "campaign_creation", "calls", "/new-game, /presets/{id}/start"),
    ("play_routes", "campaign_store", "calls", "sessions, save points, export and import"),
    ("play_routes", "voice_cast", "calls", "the campaign's cast (rpg_voice_routes)"),
    ("play_routes", "voice_platform", "calls", "speech_plan, speak_sentence"),
    ("play_routes", "repositories", "sql", "speech audio cache, director drafts, game master panel log"),
    ("play_routes", "game_master", "calls", "the panel: a question is not a turn"),
    ("play_routes", "off_turn_jobs", "enqueues", "rpg.director, rpg.world_voices.*"),
    ("play_routes", "narrative_engine", "calls", "resumable narrative delivery"),
    ("play_routes", "tracing", "calls", "the submission stream reads turn_stream"),
    ("play_routes", "looks", "calls", "bestiary and player view looks"),
    ("play_routes", "creator", "calls", "/api/rpg/adventure/* previews"),
    ("map_routes", "maps", "calls", "definitions, overlays, interiors, observers"),
    ("world_routes", "world_launch", "calls", "scenarios/{id}/revisions/{rev}/launch"),
    ("world_routes", "world_library", "calls", "worlds, revisions, releases, bundles, sharing, generation start"),
    ("world_routes", "world_generation", "calls", "generation review, retry, continue, publish"),
    ("world_routes", "world_maps_art", "calls", "atlas, blueprints, interiors, images, pictures"),
    ("world_routes", "world_people", "calls", "population, play sections, growth tree"),
    ("world_routes", "off_turn_jobs", "enqueues", "fill_areas_at_launch: the start's areas (EV-10)"),
    ("web_contracts", "web_api", "writes", "gateway OpenAPI -> api/generated.ts (api:generate)"),
    ("play_routes", "web_contracts", "uses", "responses=documented(...)"),
    # turn route
    ("turn_route", "world_launch", "calls", "require_campaign_launch_ready"),
    ("turn_route", "commit", "calls", "campaign_turn (turn order), turn budget, execute_foreground_turn (submission claim)"),
    ("turn_route", "turn_pipeline", "calls", "pipeline.apply_turn on a worker thread"),
    ("turn_route", "committed_narration", "calls", "narrate_committed_turn, or _narrate_after_commit on a daemon thread"),
    ("turn_route", "presentation", "calls", "_respond: TurnOutcome against the turn-start document"),
    ("turn_route", "tracing", "calls", "turn_stream.publish: accepted, committed, outcome, narration.final, error"),
    # session
    ("turn_pipeline", "campaign_store", "calls", "_load: load_runtime_session"),
    ("turn_pipeline", "repositories", "sql", "fold_at_load: pending proposals"),
    ("turn_pipeline", "intent", "calls", "plan_player_text -> read_with_model"),
    ("turn_pipeline", "dialogue", "calls", "hold_reply / settle_held_reply; resolve talk"),
    ("turn_pipeline", "rules_core", "calls", "plan_action; checks, consequences, facts that wait, knowledge, exploration"),
    ("turn_pipeline", "combat", "calls", "fight, abilities, wayside"),
    ("turn_pipeline", "economy", "calls", "trade, work, craft, lend, own; economy_day"),
    ("turn_pipeline", "crime", "calls", "steal, law; the law's tick"),
    ("turn_pipeline", "intrigue", "calls", "the turn's reading; stealth, claims, freeing; the captives' day"),
    ("turn_pipeline", "party", "calls", "party, orders, romance; party_upkeep"),
    ("turn_pipeline", "quests", "calls", "quest progress, story arc; arc_day"),
    ("turn_pipeline", "hero", "calls", "items, rest, practice, growth, needs"),
    ("turn_pipeline", "people_rules", "calls", "routines in the world tick"),
    ("turn_pipeline", "state", "calls", "reduce(document, changes)"),
    ("turn_pipeline", "environment", "calls", "advance_environment_time"),
    ("turn_pipeline", "world_state", "calls", "causal_tick; travel graph"),
    ("turn_pipeline", "maps", "calls", "on_the_local_map, projected_map_state"),
    ("turn_pipeline", "commit", "calls", "InteractionCommitStage"),
    ("turn_pipeline", "committed_narration", "calls", "publish_fixed_narration: a question back, a refusal"),
    ("turn_pipeline", "core", "calls", "seeded rolls and ids by purpose"),
    ("intent", "model_access", "calls", "one structured intent call"),
    ("intent", "rules_core", "uses", "IntentCandidate, SceneView (rules/intent/reading.py)"),
    ("dialogue", "people_rules", "calls", "build_plan, offers, replies, names"),
    ("dialogue", "model_access", "calls", "the line, written beside the intent call"),
    ("dialogue", "presentation", "calls", "narration drafts, lore-link quotes"),
    ("commit", "postgres", "sql", "persist_foreground_turn: one unit of work"),
    ("commit", "off_turn_jobs", "enqueues", "after_commit: rpg.game_master, rpg.talk_lines (queue_lines)"),
    ("commit", "committed_narration", "calls", "the narration lifecycle stage"),
    ("chatter", "people_rules", "calls", "ambient_talk: who is here, what may be told, how they get on"),
    ("web_chatter", "chatter", "http", "POST chatter: one conversation; GET chatter/now: may the next line be shown"),
    ("turn_route", "chatter", "calls", "chatter_hold: stopped as a turn's first act, held off while its story is told"),
    ("chatter", "postgres", "sql", "omnix_rpg_chatter: what was said; omnix_rpg_chatter_state: the claim"),
    ("chatter", "model_access", "calls", "overheard: one call, stopped from another thread"),
    ("campaign_store", "repositories", "sql", "session_records: load and save documents"),
    ("campaign_store", "state", "uses", "typed sections; upcasters"),
    ("committed_narration", "narrative_engine", "calls", "present_authoritative_turn, delivery, replay"),
    ("committed_narration", "presentation", "calls", "build_visible_response"),
    ("committed_narration", "narrator_support", "calls", "ambient narration (narration_jobs)"),
    ("campaign_creation", "world_library", "calls", "builtin_worlds: launch_starter, launch_preset"),
    ("off_turn_jobs", "postgres", "sql", "job rows (create_job_once)"),
    ("off_turn_jobs", "campaign_store", "calls", "load_session_from_postgres"),
    ("off_turn_jobs", "game_master", "calls", "direct, fill_area, cast, top_up, deepen, stories, arcs, director"),
    ("off_turn_jobs", "world_people", "calls", "people_for_arrival, profiles_for_present"),
    ("off_turn_jobs", "voice_platform", "calls", "designed voices: describe, design"),
    ("voice_cast", "voice_platform", "calls", "match_voices, offered and owned voices"),
    ("voice_cast", "repositories", "sql", "voice cast, world voices"),
    ("session_support", "social", "calls", "ConversationHooks: the world conversation tick"),
    ("session_support", "narrator_support", "calls", "model lines for world conversations"),
    # genesis
    ("world_launch", "world_library", "calls", "load_published_resources, load_release_definitions"),
    ("world_launch", "campaign_store", "calls", "CampaignSessions port: the new campaign"),
    ("world_launch", "postgres", "sql", "unit_of_work: campaign and bible"),
    ("world_launch", "hero", "calls", "seat_state, world_tree"),
    ("world_launch", "quests", "calls", "the main story begins"),
    ("world_library", "world_generation", "calls", "start: plan topic jobs, kick the worker pool"),
    ("world_library", "repositories", "sql", "world, scenario, library tables"),
    ("world_library", "world_bundles", "reads", "built-in bundles installed on first use"),
    ("world_generation", "world_library", "calls", "publish: revisions and releases"),
    ("world_generation", "repositories", "sql", "generation runs and leased jobs"),
    ("world_generation", "providers", "calls", "StructuredOutputGateway: topic generation"),
    ("campaign_lore", "model_access", "calls", "scene lore"),
    ("campaign_lore", "repositories", "sql", "campaign bible, runtime lore"),
    ("world_maps_art", "maps", "calls", "atlas, interiors, drawn maps"),
    ("world_maps_art", "image_platform", "calls", "world and campaign pictures, portraits"),
    ("world_maps_art", "model_access", "calls", "interior designs, item descriptions"),
    ("world_people", "model_access", "calls", "people, profiles, stories"),
    ("world_people", "repositories", "sql", "world population, person profiles"),
    ("creator", "social", "calls", "world simulation previews"),
    ("job_worker", "campaign_lore", "runs", "rpg.scene_lore"),
    # narration
    ("narrative_engine", "model_access", "calls", "narrative_provider: the narrator's prose"),
    ("narrative_engine", "postgres", "sql", "narrative responses and deliveries"),
    ("game_master", "model_access", "calls", "direction, area, wayside, creature, story, arc calls"),
    ("game_master", "repositories", "sql", "the proposal record (EV-11)"),
    ("game_master", "quests", "calls", "bounds (direction.py), leads, stories"),
    ("game_master", "chronicle", "reads", "the digest: the current line's rows for direction, area, story, arc calls"),
    ("presentation", "state", "uses", "TurnOutcome reads the applied changes"),
    # world and rules on the state they change
    ("maps", "repositories", "sql", "map instances, interior designs, observers"),
    ("rules_core", "state", "uses", "StateChange values"),
    ("combat", "state", "uses", "StateChange values"),
    ("economy", "state", "uses", "StateChange values"),
    ("crime", "state", "uses", "StateChange values"),
    ("politics", "state", "uses", "the politics section"),
    ("family", "state", "uses", "the family section and kinship"),
    ("chronicle", "state", "uses", "a turn's applied changes, read only"),
    ("campaign_store", "chronicle", "calls", "record_revision on every revision move; rows in commit_turn"),
    ("politics", "family", "uses", "lineage for kin eligibility"),
    ("party", "family", "uses", "a vow refused while another partner stands"),
    ("economy", "politics", "uses", "effective laws over the derived profile"),
    ("crime", "politics", "uses", "watch rows"),
    ("intrigue", "state", "uses", "the intrigue section and its captives"),
    ("crime", "intrigue", "uses", "whom a witness, a guard and a judge took the hero for"),
    ("intrigue", "crime", "calls", "a jailbreak's offence, the places' doors, whose prisoner"),
    ("people_rules", "intrigue", "uses", "trust and words for the one they take the hero for"),
    ("word", "intrigue", "uses", "whose tale a deed becomes"),
    ("family", "intrigue", "uses", "kin told of a rescue, a guise and a captive"),
    ("word", "state", "uses", "the word section"),
    ("word", "crime", "uses", "report_due and the law's notice"),
    ("crime", "word", "calls", "found transmissions and arrival_days"),
    ("politics", "word", "calls", "politics' news as word at the close"),
    ("people_rules", "word", "calls", "rumours read word; willingness reads reputation"),
    ("people_rules", "state", "uses", "StateChange values"),
    ("people_rules", "occupation", "calls", "days_of reads the record of work; role_of answers what someone's work is"),
    ("occupation", "state", "uses", "WorkChanged; the jobs part"),
    ("turn_pipeline", "undertakings", "calls", "the day's troubles, choice and stalls; steps in each piece"),
    ("turn_pipeline", "conduct", "calls", "_people_changed, a turn's last step; who was there kept with the turn"),
    ("turn_pipeline", "character", "calls", "events noted in the last step; the day's changes in the world tick"),
    ("conduct", "state", "uses", "ConductMoved; who was there, and unaware, kept with each turn"),
    ("character", "state", "uses", "CharacterNoted, CharacterChanged, CharacterTheft, CompanionTally, CompanionSaw"),
    ("undertakings", "character", "calls", "who someone is by now, over their profile or bent"),
    ("party", "conduct", "calls", "the one reader of the hero's deeds"),
    ("undertakings", "occupation", "calls", "work_of and free hours for planning; WorkChanged for a stall's keeper"),
    ("undertakings", "economy", "calls", "a pot in the coin book; a person's stall in the market's day"),
    ("undertakings", "state", "uses", "TroubleBegan, UndertakingBegan, StepTaken, VentureOpened..."),
    ("quests", "state", "uses", "StateChange values"),
    ("party", "state", "uses", "StateChange values"),
    ("hero", "state", "uses", "StateChange values"),
    ("rules_core", "core", "calls", "seeded rolls by purpose"),
    # foundation to the platform
    ("repositories", "postgres", "sql", "omnix_rpg_* tables"),
    ("model_access", "providers", "calls", "provider service: counted calls, foreground priority"),
    ("job_worker", "postgres", "sql", "claims jobs (SKIP LOCKED, leases)"),
    ("job_worker", "off_turn_jobs", "runs", "rpg.game_master, rpg.director, rpg.world_voices.*, rpg.talk_lines"),
    ("job_worker", "committed_narration", "runs", "rpg.narration"),
    ("job_worker", "turn_route", "runs", "rpg.turn (fallback)"),
]

FLOWS = [
    {"id": "player_turn", "name": "A typed line", "trigger": "The player types what the hero does",
     "summary": "The turn route gates the turn and runs it on the pipeline: load the turn-start campaign and fold in "
                "pending proposals, one intent call reads the line, the owning rule resolves it as changes, the reducer "
                "applies them, the hero's body and the world move on for the minutes it took, and one unit of work "
                "commits. The POST answers at the commit with the outcome; the narrator phrases the committed outcome on "
                "a daemon thread and its prose reaches the play screen on the submission's stream.",
     "steps": [
         S("web_play", "The player types a line in the composer", files=[W + "RpgActionComposer.tsx"]),
         S("web_turn", "The turn store opens the submission's stream and sends the turn", files=[W + "rpgTurnUiStore.ts"]),
         S("web_api", "POST /api/rpg/sessions/{id}/turn", files=[W + "api/rpgSessionClient.ts"]),
         S("gateway", "Sign-in and request guard; the RPG router"),
         S("play_routes", "rpg_session_routes: the turn route -> execute_foreground_rpg_turn", files=[FR + "rpg_session_routes.py"]),
         S("turn_route", "_run_rpg_turn: the launch-ready, campaign-ended and turn-budget gates; publishes accepted",
           files=[A + "edge/api/turn_pipeline.py"]),
         S("world_launch", "require_campaign_launch_ready", files=[A + "genesis/forge/launch_readiness.py"]),
         S("commit", "campaign_turn waits for this campaign's earlier turns; execute_foreground_turn claims the submission",
           frm="turn_route", files=[A + "session/persistence/turn_order.py", A + "session/jobs/foreground_turn.py"]),
         S("turn_pipeline", "pipeline.apply_turn -> PlannedTurnStage -> apply_planned_turn_stage", frm="turn_route",
           files=[A + "session/pipeline.py", T + "run.py"]),
         S("campaign_store", "Step 1: _load reads the turn-start campaign (upgraded first if stored at an older version)",
           files=[A + "session/session_runtime_store.py", A + "session/persistence/campaign_upgrade.py"]),
         S("repositories", "fold_at_load: the proposals pending from earlier turns, each through the rule that accepts or drops it",
           frm="turn_pipeline", files=[T + "proposals.py", A + "foundation/persistence/rpg_proposal_repository.py"]),
         S("intent", "Step 2: plan_player_text builds the scene and calls read_with_model", frm="turn_pipeline",
           files=[T + "intent.py", T + "scene.py"]),
         S("model_access", "One structured call, counted, at foreground priority", files=[A + "foundation/llm_app_gateway.py", A + "foundation/model_calls.py"]),
         S("providers", "The chosen model route"),
         S("turn_pipeline", "Step 3: plan_action -> PlannedAction (a question back when unclear)", frm="intent",
           files=[T + "planning.py"]),
         S("rules_core", "Step 4: the owning rule reads the campaign and returns a Resolution of StateChange values",
           files=[T + "resolution.py", T + "resolvers.py", A + "rules/contracts.py"]),
         S("state", "Step 5: reduce(document, changes), the only mutation", frm="turn_pipeline",
           files=[A + "foundation/state/reducer.py", A + "foundation/state/changes.py"]),
         S("environment", "Step 6: the body step, then the world tick, a day scheduler: the turn cut at each midnight, the "
                          "clock and weather advanced a segment at a time on a working copy",
           frm="turn_pipeline", files=[T + "body.py", T + "world_tick.py", A + "world/environment_time.py"]),
         S("people_rules", "People go where their day takes them; who is present follows", frm="turn_pipeline",
           files=[A + "rules/routines.py"]),
         S("world_state", "causal_tick at the calendar's hours (4 a day, keyed by the hour, a high-water mark): "
                          "pressures and what they push on", frm="turn_pipeline",
           files=[A + "session/causal_turn_runtime.py", A + "world/causal_runtime.py"]),
         S("maps", "The local map the hero stands on; the world map projected from where they now are", frm="turn_pipeline",
           files=[T + "local_map.py", A + "world/map_world_integration.py"]),
         S("commit", "Step 7: InteractionCommitStage -> commit_interaction -> persist_foreground_turn", frm="turn_pipeline",
           files=[A + "session/interaction_stages.py", A + "session/persistence/rpg_turn_service.py"]),
         S("postgres", "One unit of work: changed document parts and revision, turn row and patch, interaction, submission, "
                       "consumed proposals, map events, a pending delivery",
           files=[A + "foundation/persistence/document_parts.py"]),
         S("off_turn_jobs", "after_commit queues rpg.game_master when the turn calls for it, and rpg.talk_lines for each "
           "conversation the hero overheard (ambient-talk.md)", frm="commit",
           files=[A + "session/jobs/game_master_job.py", A + "session/jobs/talk_lines_job.py"]),
         S("turn_route", "Publishes committed and the outcome; the response returns at the commit, narration pending", frm="commit",
           files=[A + "edge/api/turn_pipeline.py", A + "narration/presentation/turn_outcome.py"]),
         S("web_turn", "The outcome card renders at once", frm="web_api", files=[W + "RpgStoryScene.tsx"]),
         S("committed_narration", "_narrate_after_commit: narrate_turn_after_commit on a daemon thread; the campaign is not saved",
           frm="turn_route", files=[A + "session/committed_narration.py"]),
         S("narrative_engine", "Plans beats from the committed outcome, writes them, checks the claims (else the fallback line)",
           files=[A + "narration/narrative_engine/planner.py", A + "narration/narrative_engine/writer.py",
                  A + "narration/narrative_engine/validation.py"]),
         S("model_access", "The narrator's prose", files=[A + "narration/narrative_provider.py"]),
         S("postgres", "The immutable response is inserted and the delivery marked final", frm="narrative_engine",
           files=[A + "narration/persistence/rpg_narrative_response_repository.py"]),
         S("tracing", "narration.final on the submission's stream", frm="turn_route", files=[A + "foundation/turn_stream.py"]),
         S("web_turn", "The scene text arrives on the SSE stream (turn-draft polling as the fallback)", frm="gateway", via="sse",
           files=[W + "rpgTurnUiStore.ts"]),
     ]},
    {"id": "dialogue_turn", "name": "Talking to someone", "trigger": "The player picks a person here and says a line",
     "summary": "The same turn, with the line written beside the intent call: the speaker's DialoguePlan decides what "
                "they may say, reveal and offer; one model call phrases it; the line is checked against the plan before "
                "it becomes a change; the narrative engine adopts it as the turn's spoken answer.",
     "steps": [
         S("web_play", "The player picks whom to speak to and types the line", files=[W + "useRpgAddressee.ts"]),
         S("web_turn", "POST /turn with the addressee"),
         S("web_api", "POST /api/rpg/sessions/{id}/turn"),
         S("gateway", "The RPG router"),
         S("play_routes", "The turn route"),
         S("turn_route", "Gates, turn order, the submission, as for a typed line"),
         S("turn_pipeline", "present_addressee; hold_reply starts the line before the intent call", files=[T + "run.py"]),
         S("dialogue", "hold_reply: the speaker's plan and their line, in parallel with the intent call", files=[T + "dialogue.py"]),
         S("people_rules", "build_plan: what this person may reveal and offer, their stance; secrets filtered",
           files=[A + "rules/dialogue/plan.py", A + "rules/dialogue/disposition.py", A + "rules/secrets.py"]),
         S("model_access", "One call phrases the line from the plan", frm="dialogue"),
         S("intent", "The reading: talk, to the addressee", frm="turn_pipeline", files=[T + "intent.py"]),
         S("dialogue", "settle_held_reply: the line kept to the plan (no secret, no wrong price, nothing it does not hold), else discarded",
           frm="turn_pipeline", files=[T + "dialogue.py"]),
         S("state", "DialogueExchanged and what the plan made real (offers, knowledge, regard) reduced", frm="turn_pipeline"),
         S("commit", "One unit of work", frm="turn_pipeline"),
         S("turn_route", "The response, with the person's line"),
         S("committed_narration", "The narrative engine adopts the line as the turn's spoken answer",
           files=[A + "session/narrative_engine_bridge.py"]),
         S("narrative_engine", "One scene, every quote in it the speaker's", files=[A + "narration/narrative_engine/projections.py"]),
     ]},
    {"id": "structured_turn", "name": "A grid move or a card", "trigger": "The player moves or attacks on the tactical grid, uses a card, or changes the loadout",
     "summary": "A structured action names what it does, so no model reads it: the route submits it as a "
                "structured_action turn through the same gates and pipeline. A view-dependent action carries the "
                "revision it saw and is refused with the fresh state when the campaign moved on.",
     "steps": [
         S("web_maps", "A move or attack on the tactical grid, with the revision the player saw", files=[W + "api/rpgTacticalGridClient.ts", W + "RpgTacticalGrid.tsx"]),
         S("web_api", "POST /api/rpg/map-instances/{id}/tactical/move or /attack"),
         S("gateway", "The RPG router"),
         S("map_routes", "rpg_tactical_spatial_routes: a grid command -> submit_rpg_turn", files=[FR + "rpg_tactical_spatial_routes.py"]),
         S("turn_route", "submit_rpg_turn: the same gates; a stale view is refused with the fresh state",
           files=[A + "edge/api/turn_pipeline.py", A + "edge/api/stale_view.py"]),
         S("turn_pipeline", "_structured_turn dispatches by action (grid, card, loadout, rewind, ability, hotbar, grow, settings)",
           files=[T + "run.py", T + "tactical.py"]),
         S("combat", "A move or a blow is one command of the hero's turn, paid for in points; everyone else acts as the turn ends", files=[A + "rules/combat/fight.py", A + "world/tactical_field.py"]),
         S("state", "reduce", frm="turn_pipeline"),
         S("maps", "The map event and the maps hash go with the turn", frm="turn_pipeline", files=[T + "local_map.py"]),
         S("commit", "One unit of work", frm="turn_pipeline"),
         S("postgres", "Campaign, turn, map events"),
         S("web_maps", "The grid redraws from the response and its overlay", frm="web_api"),
     ]},
    {"id": "world_tick", "name": "Coming back after time away", "trigger": "The play screen opens a campaign the player left",
     "summary": "Time away is one world_tick turn: a tick per five seconds away, at most twelve. The world's clock, "
                "people, party, economy, story clocks and causal runtime move on as changes, a day at a time behind "
                "DayBegan (the day scheduler), and the recap lists only "
                "what happened.",
     "steps": [
         S("web_turn", "useRpgResumeAfterAway measures the time away", files=[W + "useRpgResumeAfterAway.ts"]),
         S("web_api", "POST /api/rpg/sessions/{id}/resume {elapsed_seconds}"),
         S("gateway", "The RPG router"),
         S("play_routes", "rpg_resume_session -> execute_foreground_rpg_turn, turn_kind world_tick", files=[FR + "rpg_session_routes.py"]),
         S("turn_route", "The gates and the campaign's turn order"),
         S("turn_pipeline", "run_world_tick_turn: the elapsed ticks", files=[T + "run.py", T + "world_tick.py"]),
         S("environment", "The clock and the weather", frm="turn_pipeline"),
         S("people_rules", "Routines: where everyone is now", frm="turn_pipeline"),
         S("party", "party_upkeep at each day's turn-over", frm="turn_pipeline", files=[A + "rules/party/upkeep.py"]),
         S("economy", "economy_day at each day's turn-over, one EconomyAdvanced a day", frm="turn_pipeline",
           files=[A + "rules/economy/world.py"]),
         S("quests", "arc_day: the story threads' clocks", frm="turn_pipeline", files=[A + "rules/arc/clock.py"]),
         S("world_state", "causal_tick", frm="turn_pipeline"),
         S("state", "reduce, then the recap of what changed", frm="turn_pipeline"),
         S("commit", "One unit of work", frm="turn_pipeline"),
     ]},
    {"id": "game_master", "name": "The game master after a turn", "trigger": "A committed turn calls for direction, an area to fill, people to make or a story to write",
     "summary": "Off the turn's path: the commit queues an rpg.game_master job keyed to its revision; the job worker runs "
                "it against the committed campaign; the game master's model call answers with proposals, which are "
                "stored, never written into the campaign. The next turn's load folds them in through the rules that "
                "accept or drop them.",
     "steps": [
         S("commit", "after_commit picks the job's why: direction, fill:<area>, wayside:, topup:, people, profiles, deepen:",
           files=[A + "session/persistence/rpg_turn_service.py", A + "session/jobs/game_master_job.py"]),
         S("off_turn_jobs", "enqueue_game_master: create_job_once, keyed per campaign revision and purpose, with its priority"),
         S("postgres", "The job row"),
         S("job_worker", "Claims rpg.game_master in the GPU_LLM pool", frm="postgres"),
         S("off_turn_jobs", "run_game_master_job"),
         S("campaign_store", "load_session_from_postgres: the committed campaign", files=[A + "session/persistence/session_records.py"]),
         S("game_master", "direction_call, area_call, wayside_call, creature_call, deepen_call, story_call or arc_call",
           frm="off_turn_jobs", files=[A + "narration/game_master/direction_call.py", A + "narration/game_master/area_call.py"]),
         S("quests", "Bounded by rules/direction.py: what the game master may do and invent", files=[A + "rules/direction.py", A + "rules/inventions.py"]),
         S("model_access", "The game master's call", frm="game_master"),
         S("providers", "The model route"),
         S("repositories", "Proposals stored in the proposal record (EV-11)", frm="game_master",
           files=[A + "foundation/persistence/rpg_proposal_repository.py", A + "foundation/state/proposals.py"]),
         S("turn_pipeline", "The next turn's load folds them in; its commit marks them consumed", frm="repositories",
           files=[T + "proposals.py"]),
         S("state", "What the rules accepted, reduced"),
     ]},
    {"id": "campaign_launch", "name": "Starting a campaign", "trigger": "The player creates a campaign from a published world",
     "summary": "The wizard launches a scenario of a certified world release: the published world is set up for the turn "
                "engine, the hero is seated with their growth tree and main story, the campaign is saved in one unit of "
                "work, and the start's areas are queued for the game master to fill ahead of the hero.",
     "steps": [
         S("web_forge", "The create-campaign wizard: world, opening, hero, settings",
           files=[W + "RpgCreateCampaignWizard.tsx", W + "RpgWorldCampaignSetup.tsx"]),
         S("web_api", "POST /api/rpg/scenarios/{id}/revisions/{rev}/launch"),
         S("gateway", "The RPG router"),
         S("world_routes", "rpg_world_launch_scenario", files=[FR + "rpg_world_library_routes.py"]),
         S("world_launch", "launch_published_scenario", files=[A + "genesis/worlds/published_launch.py"]),
         S("world_library", "load_published_resources, load_release_definitions", files=[A + "genesis/worlds/postgres_service.py"]),
         S("repositories", "World, release and scenario rows"),
         S("world_launch", "published_world_setup: places, people, routes, starting kit, bestiary", frm="world_library",
           files=[A + "genesis/worlds/published_world_setup.py"]),
         S("hero", "seat_state and world_tree: the hero's growth tree", files=[A + "rules/player/growth.py"]),
         S("quests", "The main story begins", frm="world_launch", files=[A + "rules/arc/setup.py"]),
         S("campaign_store", "The CampaignSessions port creates the campaign", frm="world_launch", files=[A + "session/service.py"]),
         S("postgres", "One unit of work: the campaign and its bible", frm="world_launch"),
         S("off_turn_jobs", "fill_areas_at_launch: the start's areas filled ahead (EV-10)", frm="world_routes",
           files=[A + "session/jobs/game_master_job.py"]),
         S("web_forge", "The new campaign opens on the play screen", frm="web_api"),
     ]},
    {"id": "world_generation", "name": "World Forge generation", "trigger": "An author generates a world's topics",
     "summary": "Generation is durable and single-pass: the library plans one job per topic and kicks an in-process, "
                "lease-backed worker pool; each job makes a structured model call, spools and audits its candidate for "
                "review; publication compiles the run into an immutable revision and release.",
     "steps": [
         S("web_forge", "Generate in World Forge", files=[W + "RpgWorldGenerationPanel.tsx"]),
         S("web_api", "POST /api/rpg/worlds/{id}/generation"),
         S("gateway", "The RPG router"),
         S("world_routes", "rpg_world_start_generation", files=[FR + "rpg_world_library_routes.py"]),
         S("world_library", "start_world_library_generation: scope and strategy", files=[A + "genesis/worlds/library_service.py"]),
         S("world_generation", "generation_jobs plans a job per topic; kick_world_generation_worker starts the pool",
           files=[A + "genesis/worlds/generation_jobs.py", A + "genesis/worlds/generation_worker.py"]),
         S("repositories", "The run and its jobs, leased", files=[A + "foundation/persistence/rpg_world_generation_repository.py"]),
         S("world_generation", "execute_claimed_world_topic_job: the topic's generator", frm="repositories",
           files=[A + "genesis/worlds/generation_coordinator.py", A + "genesis/forge/world_forge_generation.py"]),
         S("providers", "A structured call (StructuredOutputGateway)", files=[A + "genesis/worlds/generation_first_pass_provider.py"]),
         S("world_generation", "Candidates spooled, audited and offered for review; publication compiles the run", frm="providers",
           files=[A + "genesis/worlds/generation_publication.py"]),
         S("world_library", "A new revision and release"),
         S("web_forge", "Follows the run: GET /api/rpg/world-generation/{run_id}", frm="web_api"),
     ]},
    {"id": "speech", "name": "Hearing the scene", "trigger": "The narration is final and the player listens",
     "summary": "Voice is separate from the turn: the play screen asks for the turn's speech plan (who speaks which "
                "sentence in which voice), then one speech-audio request per sentence, served from the campaign's "
                "cache or streamed from the speech service and kept once whole.",
     "steps": [
         S("web_voices", "After narration.final, the speech plan", files=[W + "rpgVoices.ts"]),
         S("web_api", "POST /api/rpg/sessions/{id}/speech-plan"),
         S("gateway", "The RPG router"),
         S("play_routes", "rpg_voice_routes", files=[FR + "rpg_voice_routes.py"]),
         S("voice_cast", "The cast: narrator and speakers, each in a castable voice", files=[A + "session/voice_cast.py"]),
         S("voice_platform", "speech_plan: tagged lines into sentences", frm="play_routes", files=["src/app/platform/voice/speech_service.py"]),
         S("web_voices", "The plan arrives", frm="web_api"),
         S("web_api", "Each sentence: POST /api/rpg/sessions/{id}/speech-audio"),
         S("gateway", "The RPG router"),
         S("play_routes", "rpg_speech_audio"),
         S("repositories", "The cached sentence, by render identity", files=[A + "foundation/persistence/rpg_speech_audio_repository.py"]),
         S("voice_platform", "speak_sentence: streamed PCM16, a near-silent take replaced unheard, kept once whole", frm="play_routes"),
     ]},
    {"id": "hermes_command", "name": "A Hermes command", "trigger": "The player approves a Hermes suggestion",
     "summary": "Hermes assists, never owns state: its plan is checked by the validator and the approved command is "
                "submitted as an ordinary turn through the turn route.",
     "steps": [
         S("web_gm", "Hermes assist and the sequence preview", files=[W + "useRpgHermesAssist.ts", W + "api/hermesClient.ts"]),
         S("web_api", "POST /api/hermes/rpg/..."),
         S("gateway", "The hermes router"),
         S("hermes", "approved_routes", files=[A + "edge/hermes/approved_routes.py"]),
         S("hermes_sidecar", "Suggestions and plans"),
         S("hermes", "The validator checks the approved command", frm="hermes_sidecar", files=[A + "edge/hermes/validator.py"]),
         S("turn_route", "canonical_submitter -> submit_rpg_turn", files=[A + "edge/hermes/canonical_submitter.py"]),
         S("turn_pipeline", "An ordinary turn"),
         S("commit", "One unit of work"),
     ]},
    {"id": "map_view", "name": "Looking at the map", "trigger": "The player opens the map",
     "summary": "Browsing the map is a read: the drawn maps come from the world's atlas and the campaign as it stands, "
                "with overlays for what the hero knows. Travelling from the map is a turn (map_travel).",
     "steps": [
         S("web_maps", "The map dialog opens a level", files=[W + "RpgMapDialog.tsx", W + "api/rpgMapClient.ts"]),
         S("web_api", "GET /api/rpg/sessions/{id}/map-chain, /maps/{map_id}, /maps/{map_id}/overlay"),
         S("gateway", "The RPG router"),
         S("map_routes", "rpg_map_routes (cache-aware)", files=[FR + "rpg_map_routes.py"]),
         S("maps", "map_world_integration and map_drawn: the session's maps from the world graph and atlas; projections for fog and objects",
           files=[A + "world/map_world_integration.py", A + "world/map_drawn.py", A + "world/map_projection.py"]),
         S("repositories", "Map instances and interior designs", files=[A + "foundation/persistence/rpg_map_instance_repository.py"]),
         S("web_maps", "SVG from mapArt, painted surfaces under it", frm="web_api", files=[W + "mapArt/MapArtLayer.tsx"]),
     ]},
]

META = {
    "name": "RPG system map",
    "schema": "omnix-rpg-system-map-v1",
    "purpose": "Orientation for an AI agent before changing the RPG: which node of src/app/apps/rpg and "
               "web/src/features/rpg owns a behaviour, what it talks to, which invariants and tests apply, and how a "
               "turn, a launch, the game master and World Forge flow. The Omnix map (omnix-system-map) has the RPG as one node.",
    "how_to_use": [
        "Do not read this file whole. Ask scripts/system_map.py --map rpg: owner <path>, node <id>, flow <id>, flows, nodes, search <text>.",
        "Layers are the RPG's bounded contexts, highest first (edge, session, genesis, narration, world, rules, foundation): "
        "a context imports only the ones below it (AL017).",
        "Owner of a file: the longest cited path, folder or prefix* that covers it. Every Python file under src/app/apps/rpg has one.",
        "Before editing a node: read docs/rpg/current-state.md and its design note, honour its invariants, run its tests.",
        "uses edges are type dependencies (a rule's StateChange values); calls/sql/http/sse/enqueues/runs are runtime traffic.",
        "src/tests/scripts/test_system_map.py keeps this file a fresh build; regenerate with python scripts/system_map.py build.",
    ],
    "global_invariants": [
        "Every state change is a turn through one pipeline (session/turn/run.py).",
        "Rules are pure and return StateChange values; only the reducer changes the document (AL019); only the turn's commit saves it (AL018).",
        "One owning rule per mechanic: PipelineMechanic + MECHANIC_OWNERS and CHANGE_WRITES (src/tests/unit/rpg/test_mechanic_owners.py).",
        "Model output is a proposal; deterministic code decides what happened; the narrator only phrases the committed outcome, and its claims are checked.",
        "A state section's keys are named once (foundation/state/sections.py, access.py); no string-key reads of simulation_state or runtime_state (AL020).",
        "No world's names or content in rules, world, session or narration (AL021); worlds are bundles.",
        "No unseeded randomness, uuid4 or wall-clock reads on the turn path (AL013).",
        "Cached, assembled or round-tripped documents keep JSONB key order.",
        "A stored-shape change is a new CURRENT_SCHEMA_VERSION with its upgrade in session/upgrades/.",
        "World text is untrusted data in prompts; a speaker's secrets never reach the model.",
        "The owner decisions in roadmap §7 are settled; raise a new question rather than reopening one in code.",
    ],
    "validation": {
        "rules_change": "The RPG Python suites, the playthrough suite (src/tests/rpg/playthrough) and the published-world golden "
                        "(src/tests/characterization), whose diff the commit explains (roadmap §6).",
        "python": "python -m pytest <focused-test> -q --tb=short (the .venv/dev-clean interpreter)",
        "lint": "ruff check <paths>; python scripts/architecture_lint.py (AL013, AL017-AL021; reads git-tracked files)",
        "postgres_tests": "OMNIX_TEST_DATABASE_URL set literally to a scratch database, never the live one.",
        "model_gates": "Intent, narration and latency gates when a change touches prompts or intent.",
        "web": "npm --prefix web run test -- src/features/rpg/<test>; npm --prefix web run build",
    },
    "key_docs": ["docs/rpg/current-state.md", "docs/RPG_PRODUCTION_ROADMAP_2026-10-23.md", "docs/architecture/RPG_CONTEXTS.md",
                 "docs/architecture/RPG_ENTRY_POINTS.md", "docs/rpg/design/README.md"],
}
