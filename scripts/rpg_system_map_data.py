"""What the RPG system map says: its nodes, edges and flows, written by hand.

scripts/system_map.py builds docs/architecture/rpg-system-map.{json,html} from this file (``--map rpg``). It is the
Omnix map's ``rpg`` node opened up: the seven bounded contexts of src/app/apps/rpg (docs/architecture/RPG_CONTEXTS.md),
lowest at the bottom, the play screen above them and the Omnix services they lean on below. Every Python file under
src/app/apps/rpg must have an owner here (COVERAGE): a new package fails src/tests/scripts/test_system_map.py until
it is placed. Everything else is a reading of the code; the same test fails when a cited path disappears, a flow
hop has no edge, or the committed map is not a fresh build.

The ``rules`` nodes are in rpg_system_map_rules.py and the flows in rpg_system_map_flows.py, so that each file stays
under 1,000 lines (scripts/check_rpg_file_lines.py).
"""
from __future__ import annotations

from rpg_system_map_flows import FLOWS as FLOWS
from rpg_system_map_paths import A, FR, T, W
from rpg_system_map_rules import RULE_NODES
from system_map_data import node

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
    node("web_opening", "Title screen", "client",
         "What /rpg opens with (opening/RpgOpening): the campaign in front, its recap, the other campaigns' cards, "
         "New campaign and Worlds; for a new player, and behind Quick start, \"Who are you?\" with three ready-made "
         "heroes (RpgFirstVisit), whose request keeps its id until the server has answered; All campaigns "
         "(RpgAllCampaigns): search, rename, save to a file, import, delete with Undo, Recently deleted. It mounts the play screen when the player enters, keeps its scene in front until the "
         "campaign is loaded, and remembers for ten minutes, per tab, that the player was in play. sceneArt/ draws the "
         "scene behind it as SVG layers from a card's closed words (ground, light, sky, season, art style).",
         [W + "opening/", W + "sceneArt/", W + "api/rpgTitleClient.ts", W + "rpgStyles.ts"],
         key_files=[W + "opening/RpgOpening.tsx", W + "opening/RpgTitlePage.tsx", W + "opening/openingMemory.ts",
                    W + "opening/RpgAllCampaigns.tsx",
                    W + "sceneArt/drawScene.ts", W + "sceneArt/sceneView.ts"],
         invariants=["No turn is sent, and no campaign's play screen is mounted, before the player enters.",
                     "A drawing is standalone SVG markup made by code; a model never draws it (Q-285).",
                     "The remembered front card belongs to the title screen alone; play panels take the entered "
                     "campaign's id."],
         tests=[W + "opening/RpgOpening.test.tsx", W + "opening/openingMemory.test.ts",
                W + "opening/RpgAllCampaigns.test.tsx", W + "sceneArt/sceneArt.test.ts",
                "web/tests/e2e/rpg-opening.spec.ts"],
         docs=["docs/rpg/design/opening-screen.md"]),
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
          W + "RpgGridMinimap.tsx", W + "RpgGridBoard.tsx", W + "rpgLocalMap.ts", W + "RpgInteriorRedesign*"],
         key_files=[W + "RpgMapDialog.tsx", W + "RpgMapSurface.tsx", W + "RpgTacticalGrid.tsx", W + "mapArt/MapArtLayer.tsx"],
         docs=["docs/rpg/design/maps.md"]),
    node("web_forge", "World Forge & library", "client",
         "Worlds & Campaigns library, World Forge authoring (topics, dossiers, generation runs and review, maps, "
         "pictures, population, play sections, main story, growth tree), bundle transfer, community worlds and the "
         "player's own hero.",
         [W + "RpgWorld*", W + "rpgWorld*", W + "RpgCreateCampaignWizard.css", W + "publishedOpening*", W + "rpgCreateCampaignState*",
          W + "rpgWizardDefaults*", W + "RpgCampaignCharacter*", W + "useRpgHeroForm.ts", W + "useRpgCampaignCreation.ts",
          W + "RpgCommunityWorlds*", W + "RpgSharedWorldAdoptDialog.tsx",
          W + "rpgSharedWorld.ts", W + "RpgStarterBubblePromotionPanel*", W + "RpgAddWorldEntity*", W + "RpgEntityPlayFields*",
          W + "RpgPlaySectionForm.tsx", W + "rpgPlaySectionFields.ts"],
         key_files=[W + "RpgWorldAuthoringWorkspace.tsx", W + "RpgWorldGenerationPanel.tsx", W + "RpgCampaignCharacterStep.tsx",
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
         "(rpg.turn, rpg.narration, rpg.scene_lore, rpg.game_master, rpg.director, rpg.world_voices.*, rpg.talk_lines, "
         "rpg.lives_name, rpg.report.last10) and migrations/ beside it.",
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
         [FR, A + "edge/api/compat_router.py", A + "edge/api/route_helpers.py", A + "edge/api/payloads/", A + "edge/services/", A + "edge/api/__init__.py"],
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
         [A + "edge/api/web_contracts*", A + "edge/api/route_contracts.py", A + "edge/api/grid_contracts.py", A + "edge/api/hermes_web_contracts.py"],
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
         "PlannedAction (one mechanic, whose facts are its row in rules/mechanics.py); the owning rule resolves it as StateChange values, which resolved.py makes the turn's Resolution; the reducer applies "
         "them, each stretch of the turn folding into the one TurnWorld (turn_world.py); the body step and the world tick run for the minutes it took, each midnight landing the facts that are due "
         "and following what they lead to (rules/later.py FactPass); then what the turn led to (consequences.py, the "
         "steps declared in consequence_steps.py, one after another in that order), the local map, what the hero now knows, how people were "
         "changed by it and the journal; then the commit stage. Whom each person took the hero for is "
         "read once a turn (seen.py, over rules/intrigue/reading.py), and a hero in hiding comes out before an act that "
         "can't be done from there (hidden.py). Structured actions (cards, loadout, rewind, grid, "
         "settings) skip the intent call: structured.py names the act that answers each.",
         [T, A + "rules/mechanics.py", A + "session/pipeline.py", A + "session/loadout.py", A + "session/causal_turn_runtime.py", A + "session/site_maps.py"],
         key_files=[T + "run.py", A + "rules/mechanics.py", T + "planning.py", T + "resolution.py", T + "acts/play.py", T + "resolved.py", T + "structured.py", T + "resolvers.py", T + "proposals.py", T + "world_tick.py",
                    T + "turn_world.py", T + "consequences.py", T + "consequence_steps.py", T + "told.py", T + "body.py", T + "local_map.py", A + "session/pipeline.py"],
         invariants=["Every state change is a turn through this pipeline.", "Rules are pure; only the reducer changes the document (AL019).",
                     "One owning rule per mechanic: a row in rules/mechanics.py and a resolver in resolution.RESOLVERS; a change's sections are in CHANGE_WRITES.",
                     "No unseeded randomness, uuid4 or wall clock on the turn path (AL013)."],
         tests=["src/tests/unit/rpg/test_turn_pipeline_steps.py", "src/tests/unit/rpg/test_day_scheduler.py",
                "src/tests/unit/rpg/test_mechanic_owners.py", "src/tests/rpg/playthrough/"],
         docs=["docs/RPG_PRODUCTION_ROADMAP_2026-10-23.md", "docs/rpg/design/rewind.md"]),
    node("intent", "Intent reading", "session",
         "Step 2: one structured model call reads every typed line against the scene (people present, known people, "
         "exits, items, offers, abilities) and what the hero already holds though the scene may not list it (HERO: "
         "a passage held on a line, their rides and where each stands, close kin by tie) and returns ranked readings, "
         "a question, or two close readings; valid_readings drops what names nothing in the scene, save a home of the "
         "hero's own and a held passage gone on with, rejoined or given up. read_with_model then mends a reading that "
         "misses what the line plainly names (a quest of the log, several things taken at once, a question put to no "
         "one that the world answers); the words are only ever read beside the model's reading, never instead of it. The "
         "corrections stand by subject in corrections/ and run in the order corrections/order.py lists them in: a new one "
         "is a function there and its place in that list (intent_line.py runs them). Each has a name "
         "(intent_corrections.py), and the log and the evals say which of them changed a line. "
         "With no model, only the cards run (storyteller unavailable).",
         [T + "intent.py", T + "intent_prompt.py", T + "intent_scene.py", T + "intent_quests.py", T + "intent_lists.py",
          T + "intent_asked.py", T + "intent_corrections.py", T + "intent_line.py", T + "intent_rows.py", T + "intent_decide.py",
          T + "corrections", T + "scene.py"],
         key_files=[T + "intent.py", T + "corrections/order.py", T + "intent_line.py", T + "intent_prompt.py", T + "intent_scene.py", T + "scene.py", A + "rules/intent/reading.py"],
         invariants=["Model output is a proposal; the planner decides what a reading means."],
         tests=["src/tests/unit/rpg/test_turn_intent.py", "src/tests/unit/rpg/test_turn_intent_lines.py",
                "src/tests/unit/rpg/test_turn_intent_rows.py", "src/tests/unit/rpg/test_intent_corrections.py"]),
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
         "and the retired rpg.narration job, which completes one still queued without narrating. Another take of the latest turn (narration_takes) is "
         "written from the first telling's kept request and evidence, checked as any narration, and shown if chosen "
         "until the next turn's commit fixes the choice; it makes no proposal and changes no canonical row. "
         "narration_facts.py gathers what the campaign knows that a telling is written from and checked against.",
         [A + "session/committed_narration.py", A + "session/narrative_engine_bridge.py", A + "session/turn_presenter.py",
          A + "session/deferred_narration_guard.py", A + "session/narration_queue_runtime.py",
          A + "session/narration_trace.py", A + "session/jobs/narration_job.py",
          A + "session/narration_takes.py", A + "session/first_telling.py", A + "session/narration_facts.py"],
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
         "people on arrival, profiles, deepening, stories and their chapters, story threads and their tellings, quest "
         "layers, life stories, a broker's stories and job words), rpg.director (a director's quest), "
         "rpg.world_voices.describe/design, rpg.talk_lines (an overheard conversation's lines, written and checked "
         "after the turn into omnix_rpg_talk_lines; session/around_you.py joins them to the conversations the document "
         "lists, for the play screen), rpg.lives_name (a world newborn's name, two calls claimed in "
         "omnix_rpg_lives_names, proposed as lives_name; after a rewind or restore a name undone with its timeline "
         "is asked again, a spent budget stays spent), rpg.report.last10 (the last-ten-turn report). Their results are proposals or side tables, "
         "never a campaign write.",
         [A + "session/jobs/", A + "session/director_drafts.py", A + "session/lore_review.py", A + "session/around_you.py",
          A + "narration/talk_lines.py", A + "narration/lives_names.py"],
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
    node("title_screen", "Title screen", "session",
         "What the opening screen shows before a campaign is entered (docs/rpg/design/opening-screen.md): whether the "
         "player is coming back, has only deleted campaigns or is new; a card for each campaign last played (hero, "
         "companions, place, day and hour, the four words its scene is drawn from), kept beside the campaign list and "
         "worked out again when the campaign's revision or the code's CARD_VERSION changed (the play screen draws the same "
         "words behind the story, from the player view's scene); and the end of the last "
         "telling the play screen would show, read at each asking. Quick start: the starter world's ready-made heroes, "
         "and a campaign for one of them, made once for each request. New campaign: the worlds to choose from (installed, or "
         "bundled and not yet installed), a world's openings with their heroes, and an opening made ready for a hero of the "
         "player's own (genesis/worlds/new_campaign_choices.py). All campaigns: active or deleted ones, twelve at a "
         "time, by title, hero or place; a deleted one comes back unchanged until the retention sweep takes it. Pictures: a "
         "scene painted on request by the local image model after its drawing (pictures.py), one per place, ground, light, "
         "season and style, kept as the world's image targets are and shown in play too; the job loads the model and frees it. "
         "The hero's own picture (hero_picture.py, Q-1127), asked for from the play screen: another drawing, a painting or an "
         "upload, kept beside the campaign; painting_jobs.py reads both kinds of painting job. "
         "Scenery: the choice of skyline, trees, buildings, landmark and colour the world was given when it was made "
         "(world_scenery), which the web draws the scene from.",
         [A + "session/title/", A + "rules/places/scenery.py", A + "foundation/persistence/rpg_campaign_card_repository.py",
          A + "foundation/persistence/rpg_scene_picture_repository.py", A + "edge/api/feature_routes/rpg_title_routes.py",
          A + "session/hero_picture.py", A + "session/painting_jobs.py", A + "foundation/persistence/rpg_hero_picture_repository.py"],
         key_files=[A + "session/title/service.py", A + "session/title/card.py", A + "session/title/quick_start.py", A + "session/title/pictures.py",
                    A + "rules/places/scenery.py", A + "session/hero_picture.py"],
         invariants=["It plays no turn and changes no campaign: an older document is brought to the current version in "
                     "memory only.",
                     "Whatever is on a card raises the campaign's revision when it changes, or isn't on the card.",
                     "A campaign that can't be read has a plain card and never hides the others.",
                     "One quick-start request makes one campaign. One that never got its world binding was never opened: no "
                     "list shows it, and the daily sweep takes it after a day (foundation/persistence/quick_start_rows.py).",
                     "No scene is painted during play: only a press on the title screen asks for one, and entering a world gives "
                     "up one that hasn't begun. Its prompt is made of the scene's closed words, never of the world's text.",
                     "The hero's own picture is painted only at the player's press, from play too (Q-1127); it is never a turn, "
                     "nor in the campaign's document."],
         tests=["src/tests/unit/rpg/test_scenery.py", "src/tests/unit/rpg/test_title_card.py",
                "src/tests/unit/rpg/test_title_recap.py", "src/tests/rpg/playthrough/test_title_screen.py",
                "src/tests/unit/rpg/test_ready_heroes.py", "src/tests/rpg/playthrough/test_quick_start.py",
                "src/tests/rpg/playthrough/test_all_campaigns.py", "src/tests/rpg/playthrough/test_new_campaign.py",
                "src/tests/unit/rpg/test_scene_pictures.py", "src/tests/rpg/playthrough/test_scene_pictures.py",
                "src/tests/rpg/playthrough/test_hero_picture.py"],
         docs=["docs/rpg/design/opening-screen.md", "docs/rpg/design/looks.md"]),
    node("voice_cast", "Voice cast", "session",
         "A campaign's cast: the narrator and every speaker heard in a castable voice (matched by description words, "
         "seeded tie-break), the player's choices, and a world's designed voices. Presentation, kept outside the document.",
         [A + "session/voice_cast.py", A + "session/world_voices.py"], key_files=[A + "session/voice_cast.py"],
         tests=["src/tests/unit/rpg/test_voice_cast.py", "src/tests/unit/rpg/test_world_voices.py"],
         docs=["docs/rpg/design/designed-voices.md"]),
    node("session_support", "Session support", "session",
         "The rest of the session context: read-only ability and item details with model-written prose, ability "
         "coverage telemetry, the world conversation hook (ConversationHooks, R-3), and older action "
         "runtimes.",
         [A + "session/"], key_files=[A + "session/ability_detail.py", A + "session/item_detail.py", A + "session/conversation_hooks.py",
                                      A + "session/ability_coverage.py"],
         docs=["docs/rpg/design/item-descriptions.md"]),
    # ---- genesis
    node("world_library", "World library & releases", "genesis",
         "Reusable worlds as projects, drafts, immutable revisions and releases, with scenarios; authoring "
         "projections, topics and dossiers; bundles (export, import, transform); the built-in worlds installed on "
         "first use; the community catalog and sharing by pull request; adoption. What an author hid stays out of the "
         "projected lore until it is found (hidden_lore.py), and is checked with the old stories before a release "
         "(hidden_checks.py, story_checks.py). World Forge writes old stories for a world (old_story_drafting.py): the "
         "truth, then its pieces, held against the release's checks, against what each set of pieces shows by itself "
         "(story_grounds.py, old_story_reader.py), and read by somebody who isn't told the truth. The library's own list "
         "is a short view of each world (library_view.py), never its whole documents; a written quest's steps are read into "
         "objectives the rules can finish (quest_objectives.py).",
         [A + "genesis/worlds/", A + "genesis/contracts.py"],
         key_files=[A + "genesis/worlds/library_service.py", A + "genesis/worlds/postgres_service.py", A + "genesis/worlds/service.py",
                    A + "genesis/worlds/builtin_worlds.py", A + "genesis/worlds/world_bundle_import.py", A + "genesis/worlds/world_catalog.py",
                    A + "genesis/worlds/world_sharing.py", A + "genesis/worlds/story_checks.py", A + "genesis/worlds/story_grounds.py", A + "genesis/worlds/hidden_checks.py", A + "genesis/worlds/old_story_drafting.py",
                    A + "genesis/worlds/hidden_lore.py", A + "genesis/contracts.py"],
         invariants=["No world's names or content in rules, world, session or narration (AL021): worlds are bundles."],
         tests=["src/tests/rpg/worlds/", "src/tests/unit/rpg/test_builtin_worlds.py", "src/tests/unit/rpg/test_library_view.py",
                "src/tests/unit/rpg/test_quest_objectives.py", "src/tests/unit/rpg/test_lore_readings.py"],
         docs=["docs/rpg/world-author-guide.md", "docs/rpg/design/world-authoring.md"]),
    node("world_generation", "World Forge generation", "genesis",
         "Durable single-pass topic generation: jobs planned per topic, an in-process lease-backed worker pool per "
         "workspace (run as that workspace, so its rows and key), "
         "structured model calls, candidate spools, audits and review, then compiled into a revision and release. A "
         "publication the checks refuse can be put right in the background: the model proposes small edits, and one is "
         "kept only when the checks say it settles a problem and brings none.",
         [A + "genesis/worlds/generation_*", A + "genesis/forge/world_forge_*", A + "genesis/worlds/profile_generation_jobs.py"],
         key_files=[A + "genesis/worlds/generation_coordinator.py", A + "genesis/worlds/generation_topic_job.py", A + "genesis/worlds/generation_worker.py",
                    A + "genesis/worlds/generation_jobs.py", A + "genesis/worlds/generation_publication.py",
                    A + "genesis/forge/world_forge_generation.py"],
         tests=["src/tests/rpg/worlds/"], docs=["docs/rpg/design/world-forge.md"]),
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
         docs=["docs/rpg/design/maps.md", "docs/rpg/design/looks.md", "docs/rpg/design/item-descriptions.md"]),
    node("world_scenery", "World scenery", "genesis",
         "What a world's scenes are drawn from (docs/rpg/design/opening-screen.md §2.4): for each kind of ground, and for a "
         "special place, a skyline, trees, density, buildings, a landmark and a colour, chosen by a model from closed lists "
         "when the world is made or when its author presses *Choose scenery* in the World Forge. The words and the lists are "
         "rules/places/scenery_pieces.py's; the web draws them (features/rpg/sceneArt/scenery.ts).",
         [A + "rules/places/scenery_pieces.py", A + "genesis/worlds/world_scenery.py", A + "genesis/worlds/scenery_authoring.py",
          A + "foundation/persistence/rpg_world_scenery_repository.py"],
         key_files=[A + "rules/places/scenery_pieces.py", A + "genesis/worlds/scenery_authoring.py"],
         invariants=["The model picks words from closed lists and never draws; a word that isn't in its list becomes the plain "
                     "piece, one by one, and the web does the same for a piece it can't draw.",
                     "It is never chosen during play or when the game opens. A world without a choice is drawn with plain pieces.",
                     "Scenery isn't on a card and isn't in a campaign's document: a new choice shows without a turn, and takes "
                     "no painted picture away."],
         tests=["src/tests/unit/rpg/test_scenery_pieces.py", "src/tests/rpg/playthrough/test_world_scenery.py"],
         docs=["docs/rpg/design/opening-screen.md"]),
    node("music", "Music", "genesis",
         "What the game sounds like (docs/rpg/design/music.md). Which cues fit the moment is a pure rule read into the "
         "player's view beside the scene, best first (rules/places/music.py). A world's pieces are compact MP3 copies of "
         "songs in the Music Studio's library, named in the world's metadata: its author chooses or has them made in World "
         "Forge (genesis/worlds/world_music.py), and a bundle carries them as version 9 (music_checks.py). From a row of the "
         "chronicle that tells of the hero's own deed the player can have a song made (session/campaign_songs.py): the chat "
         "model writes the words from that row, the Music Studio sings them, and an inn sings it on a later evening.",
         [A + "rules/places/music.py", A + "genesis/worlds/world_music.py", A + "genesis/worlds/music_checks.py",
          A + "genesis/worlds/music_sounds.py",
          A + "foundation/persistence/rpg_world_music_repository.py", A + "edge/api/feature_routes/rpg_music_routes.py",
          A + "session/campaign_songs.py", A + "foundation/persistence/rpg_campaign_song_repository.py"],
         key_files=[A + "rules/places/music.py", A + "genesis/worlds/world_music.py", A + "genesis/worlds/music_checks.py"],
         invariants=["No turn asks the Music Studio for anything: only an author's or a player's press has something made.",
                     "A song changes nothing in the campaign: it is kept in a table of its own that no rule reads.",
                     "An offence nobody has named the hero for has no song.",
                     "A fight never falls back to calm music.",
                     "Pieces are the world's and never in a campaign's document, a revision or a prompt.",
                     "The RPG reaches Music only through app.platform.music.contracts, and its pages only through the RPG's routes.",
                     "A bundle's sound is an MP3 that a piece names, within the limits, or the bundle is refused."],
         tests=["src/tests/unit/rpg/test_music_cues.py", "src/tests/unit/rpg/test_world_music_checks.py",
                "src/tests/music/test_music_in_rpg_worlds_postgres.py", "src/tests/music/test_campaign_songs_postgres.py"],
         docs=["docs/rpg/design/music.md"]),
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
         "from the request's life_facts and rules/life_claims.py, outside spoken lines, and a change a world fact "
         "can make, prices, a closed seller or somebody gone, that nothing the hero knows, sees or was told this turn "
         "bears out, from fact_claims and rules/fact_claims.py), and stores an immutable "
         "response with a resumable delivery. chosen_response is the one reader of a turn's words: the take the player "
         "chose, else the canonical response. A deep quest's scene is read once more before it is shown "
         "(odd_check.py): what is odd in it and wasn't given is asked for again without it, then left out.",
         [A + "narration/narrative_engine/", A + "narration/narrative_*", A + "narration/persistence/",
          A + "narration/chosen_response.py", A + "narration/odd_check.py"],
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
         "designs, deepening a person, stories from leads and their chapters, story-thread acts and tellings, a quest's next "
         "layer, a life story's next chapter, a broker's stories and job words, director quests; and the panel the "
         "player asks. Bounded by rules/direction.py; every answer is a proposal. Direction, area, story and arc calls "
         "carry a CHRONICLE digest (chronicle_digest.py: the last season's weightiest rows plus those naming people "
         "present or the hero's settlement, at most 20, secrets filtered), context never to contradict.",
         [A + "narration/game_master/"],
         key_files=[A + "narration/game_master/direction_call.py", A + "narration/game_master/area_call.py",
                    A + "narration/game_master/story_call.py", A + "narration/game_master/arc_call.py",
                    A + "narration/game_master/panel.py", A + "narration/game_master/chronicle_digest.py"],
         tests=["src/tests/unit/rpg/test_game_master.py"], docs=["docs/rpg/design/game-master-directions.md"]),
    node("narrator_support", "Narration support", "narration",
         "The rest of the narration context: the model's lines for world conversations (ai/conversation_gateway.py) and "
         "the older mind of an NPC in the world tick (ai/llm_mind), the runtime dialogue state and the campaign journal "
         "runtime. None of it writes a turn's prose: the older narrator that did was deleted (Q-1100).",
         [A + "narration/"], key_files=[A + "narration/ai/conversation_gateway.py", A + "narration/runtime/dialogue_runtime.py",
                                        A + "narration/campaign_journal_runtime.py"]),
    # ---- world
    node("maps", "Maps & grids", "world",
         "Code-drawn maps from a world's atlas and geography (world, regions, towns, interiors, sites, wayside "
         "grounds), session-scoped map definitions from the world graph, grid map instances and their events, map "
         "actions, observers and fog, overlays with who is where and what they stand at (map_people.py, map_posts.py) and "
         "the hour's light and weather (map_drawn.py); a hidden place laid on the finished map at its find, moving nothing "
         "(map_hidden.py); the ground a fight stands on: who has which square and who comes on "
         "(tactical_entry.py), ways and their price, reach and cover (tactical_ground.py), what powers left lying there (tactical_leavings.py), everyone else's walks "
         "(tactical_walks.py), where a companion may be sent and what they walk for (tactical_members.py), and the "
         "hero's own (tactical_field.py).",
         [A + "world/map_*", A + "world/tactical_*", A + "world/grid_runtime_performance*", A + "world/persistence/"],
         key_files=[A + "world/map_world_integration.py", A + "world/map_drawn.py", A + "world/map_atlas.py",
                    A + "world/map_instance_runtime.py", A + "world/map_actions.py", A + "world/tactical_spatial.py",
                    A + "world/map_people.py", A + "world/map_posts.py"],
         tests=["src/tests/unit/rpg/test_drawn_maps.py", "src/tests/unit/rpg/test_map_presence.py", "src/tests/unit/rpg/test_interior_grid.py",
                "src/tests/unit/rpg/test_fight_on_the_grid.py", "src/tests/unit/rpg/test_fight_squares.py",
                "src/tests/unit/rpg/test_grid_orders.py"],
         docs=["docs/rpg/design/maps.md", "docs/rpg/design/fight-tactics.md"]),
    node("environment", "Time, weather & seasons", "world",
         "The one in-game clock (the simulation's environment) and its narration guardrails; the weather as rules "
         "(rules/environment: calendar, climates, fronts, terrain memory, long-horizon signals, the timeline and "
         "readings; rules/weather.py: the sky at any minute and its effects; rules/forecast.py: a hero reading the sky).",
         [A + "world/environment*", A + "rules/environment/", A + "rules/weather.py", A + "rules/forecast.py"],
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
         "signals), rumours, reputation, alliances and betrayal, a person's biography and evolution, population "
         "units.",
         [A + "world/social/", A + "world/conversation_settings.py", A + "world/npc_biography_registry.py",
          A + "world/npc_evolution_state.py", A + "world/population_unit.py"],
         key_files=[A + "world/social/conversation_engine.py", A + "world/population_unit.py"]),
    node("looks", "Looks", "world",
         "How people, creatures and items look: chosen from closed lists, seeded by id and purpose, derived from what "
         "the campaign keeps. Pure.",
         [A + "world/looks/"], tests=["src/tests/unit/rpg/test_looks.py"], docs=["docs/rpg/design/looks.md"]),
    # ---- rules (rpg_system_map_rules.py)
    *RULE_NODES,
    # ---- foundation
    node("state", "Campaign state & reducer", "foundation",
         "The closed vocabulary of StateChange values, reduce(document, changes) (the one place campaign state "
         "changes), the typed sections and CampaignStateView, section accessors named once, the plain readers (reads.py) and the world's people and places as records (world_view.py), proposals, and the "
         "reducer's books (coin, law, gear, affection, bond). By subject: changes_*.py holds the change types (their "
         "union is changes.py) and reduce_*.py how each is written (@writes in reduce_table.py; reducer.py looks the "
         "function up, and refuses to start with a change nobody writes).",
         [A + "foundation/state/"], key_files=[A + "foundation/state/changes.py", A + "foundation/state/reducer.py",
                                               A + "foundation/state/sections.py", A + "foundation/state/access.py", A + "foundation/state/reads.py", A + "foundation/state/world_view.py",
                                               A + "foundation/state/view.py", A + "foundation/state/proposals.py"],
         invariants=["Only the reducer writes the document (AL019).", "A section's keys are named once; no string-key reads of simulation_state/runtime_state (AL020)."],
         tests=["src/tests/unit/rpg/test_state_changes_reducer.py", "src/tests/unit/rpg/test_state_access.py", "src/tests/unit/rpg/test_world_view.py"]),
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
         invariants=["No world secret in a model's prompt: the gates' canary runs scan every recorded request, and what isn't "
                     "found or read yet in every answer to the player too."],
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
    ("web_opening", "web_play", "calls", "mounts the play screen for the campaign the player enters"),
    ("web_opening", "title_screen", "calls", "the cards, the recap, the quick start, all campaigns, and restore"),
    ("title_screen", "world_library", "calls", "the starter world's ready-made heroes, and the launch of one"),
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
    ("commit", "off_turn_jobs", "enqueues", "after_commit: rpg.game_master; queue_lines: rpg.talk_lines; queue_names: rpg.lives_name"),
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
    ("campaign_creation", "world_library", "calls", "builtin_worlds: launch_starter, launch_preset"),
    ("off_turn_jobs", "postgres", "sql", "job rows (create_job_once)"),
    ("off_turn_jobs", "campaign_store", "calls", "load_session_from_postgres"),
    ("off_turn_jobs", "game_master", "calls", "direct, fill_area, cast, top_up, deepen, stories, arcs, tellings, layers, life stories, brokers, director"),
    ("off_turn_jobs", "model_access", "calls", "an overheard conversation's lines, a newborn's name"),
    ("off_turn_jobs", "people_rules", "reads", "around_you: the conversations the document lists"),
    ("play_routes", "off_turn_jobs", "calls", "around_you, overheard: conversations joined to their lines"),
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
    ("game_master", "model_access", "calls", "one call a job: direction, area, wayside, creature, deepening, story, arc, telling, layer, life story, broker"),
    ("game_master", "repositories", "sql", "the proposal record (EV-11)"),
    ("game_master", "quests", "calls", "bounds (direction.py), leads, stories"),
    ("game_master", "chronicle", "reads", "the digest: the current line's rows for direction, area, story, arc calls"),
    ("game_master", "nature", "uses", "where the weather would let a flood or a wildfire be proposed"),
    ("game_master", "brokers", "calls", "a broker's story and job words, and the fold of them"),
    ("game_master", "aspirations", "uses", "the goals the hero knows of, never one untold"),
    ("presentation", "state", "uses", "TurnOutcome reads the applied changes"),
    ("presentation", "social_life", "uses", "a person's lore entry: who they know"),
    ("presentation", "aspirations", "uses", "a person's lore entry: since you met"),
    # world and rules on the state they change
    ("maps", "repositories", "sql", "map instances, interior designs, observers"),
    ("rules_core", "state", "uses", "StateChange values"),
    ("combat", "state", "uses", "StateChange values"),
    ("combat", "powers", "calls", "a power's blow, its kind of harm, what it leaves on the ground"),
    ("combat", "nature", "calls", "where a creature lives today, and in any season; the hero's animal in a fight"),
    ("economy", "state", "uses", "StateChange values"),
    ("economy", "crafts", "calls", "the craft mechanic: make, take apart, study, a lesson, a pattern"),
    ("crafts", "economy", "uses", "stations and rents, prices, the world's sellers"),
    ("crafts", "state", "uses", "the crafts part and its changes"),
    ("leisure", "state", "uses", "the leisure part and its changes"),
    ("leisure", "economy", "uses", "what an hour's work pays, the accounts coin moves to and from"),
    ("leisure", "crime", "calls", "a sitting cheated at: who notices, the act, the answer"),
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
    ("turn_pipeline", "powers", "calls", "learning, finding, workings and wards; who notices"),
    ("turn_pipeline", "crafts", "calls", "making and lessons; orders in the consequences"),
    ("turn_pipeline", "leisure", "calls", "games, contests and an hour's leisure"),
    ("turn_pipeline", "travel", "calls", "the way, the means and the hours of a journey; a line taken; a trip gone stale"),
    ("turn_pipeline", "brokers", "calls", "a job taken or handed in; brokers_day; visits and outcomes in the consequences"),
    ("turn_pipeline", "politics", "calls", "the day's close, before the markets and the people"),
    ("turn_pipeline", "belief", "calls", "the rites; penances in the world tick; judging and course in the consequences"),
    ("turn_pipeline", "family", "calls", "family acts and outcomes; family_day"),
    ("turn_pipeline", "word", "calls", "deeds witnessed and told; word's segments and its day"),
    ("turn_pipeline", "nature", "calls", "the look ahead at floods and wildfires; their day, their toll, the hero's animal"),
    ("turn_pipeline", "social_life", "calls", "what came of the day that ends; the new day's meetings"),
    ("turn_pipeline", "aspirations", "calls", "lessons, lives and wishes in the day; what changed since the hero was here"),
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
    ("undertakings", "life_stories", "calls", "causes of what ends; the road's troubles; what is held"),
    ("life_stories", "undertakings", "reads", "whose thread is running; troubles and plans"),
    ("life_stories", "state", "uses", "RoadWatched, TroubleEased, LifeStoriesKept, LifeStoryTold; causes on what ends"),
    ("turn_pipeline", "life_stories", "calls", "the record after each turn; follow and stop"),
    ("game_master", "life_stories", "calls", "a chapter's brief, what refuses its words, and the fold of them"),
    ("off_turn_jobs", "life_stories", "reads", "the chapters that wait for their words"),
    ("turn_pipeline", "health", "calls", "treat; bed's refusals; the segments in the world tick; tell, the last step"),
    ("health", "state", "uses", "ConditionsChanged, TreatmentGiven, HealthNoted; the health section"),
    ("health", "economy", "calls", "supplies at the medicine stalls, a healer's fee; an outbreak's market event"),
    ("health", "politics", "uses", "a council's quarantine decree and the law it is kept by"),
    ("health", "word", "calls", "word of an outbreak and of who healed whom"),
    ("combat", "health", "calls", "a carrier's bite and a fight's injuries (aftermath)"),
    ("people_rules", "health", "calls", "routines: who is laid up at home, who is off work"),
    ("chatter", "health", "uses", "whose sickness may be talked of, and as what"),
    ("turn_pipeline", "places", "calls", "outcomes and what follows in the world tick; what the hero sees, the last step"),
    ("places", "state", "uses", "PlaceConditionChanged, PlaceConditionKnown; the place_works section"),
    ("economy", "places", "uses", "a holder whose place is out of use sells and makes nothing"),
    ("people_rules", "places", "uses", "routines: where somebody goes whose place is out of use"),
    ("narrative_engine", "places", "uses", "how the scene's place stands, and claims about the town's buildings"),
    ("powers", "state", "uses", "StateChange values"),
    ("powers", "crime", "uses", "where a power is forbidden, licences, the act a watch answers"),
    ("powers", "economy", "uses", "what a teacher or a working costs"),
    ("hero", "powers", "calls", "the growth tree's powers: what one needs, takes and lends"),
    ("party", "powers", "calls", "a companion's powers, by themselves or as told"),
    ("maps", "powers", "uses", "what a power left lying on a fight's ground"),
    ("nature", "state", "uses", "StateChange values; what the hero knows of an event"),
    ("nature", "environment", "uses", "seasons, fronts and the timeline an event's course is worked out from"),
    ("maps", "nature", "uses", "the floods and fires the hero knows of"),
    ("chatter", "nature", "uses", "a flood, a fire or a creature on the move as something to talk of"),
    ("narrative_engine", "nature", "uses", "claims of a flood or a fire the hero can't know"),
    ("narrative_engine", "health", "uses", "claims of a sickness or a death"),
    ("narrative_engine", "leisure", "uses", "claims about a game or a contest"),
    ("belief", "state", "uses", "the belief section and its changes"),
    ("belief", "word", "calls", "what is told of a profaned place or a creed renounced"),
    ("belief", "politics", "uses", "sacred law among a realm's laws"),
    ("politics", "belief", "uses", "whose creed a ruler and a people hold"),
    ("family", "belief", "uses", "customs, naming and funerals by the home culture"),
    ("people_rules", "belief", "uses", "observance in routines; a creed's and a culture's terms in willingness"),
    ("social_life", "state", "uses", "the social section and its changes"),
    ("social_life", "occupation", "uses", "workmates, and the hours people have free"),
    ("social_life", "undertakings", "uses", "the troubles and steps people tell each other of"),
    ("undertakings", "social_life", "uses", "who is close enough to help, to ask or to be told"),
    ("life_stories", "social_life", "uses", "whom a story's people know, and how they get on"),
    ("people_rules", "social_life", "uses", "today's meetings in someone's day; how two people talk to each other"),
    ("aspirations", "state", "uses", "the aspirations section and its changes"),
    ("aspirations", "undertakings", "uses", "a way tried and how it ended; who may begin one"),
    ("aspirations", "occupation", "uses", "trades, and the work someone has"),
    ("aspirations", "family", "uses", "the griefs the family section holds: a death that turns someone"),
    ("aspirations", "social_life", "uses", "ties between people, and what is heard of them; meetings already held"),
    ("undertakings", "aspirations", "uses", "the next thing a wish still lacks"),
    ("life_stories", "aspirations", "uses", "the wish a chapter grows from"),
    ("people_rules", "aspirations", "uses", "a wish asked after, urged or dissuaded in talk; lesson hours in routines"),
    ("travel", "state", "uses", "RideMoved, passage changes; the rides and passage sections"),
    ("travel", "economy", "uses", "median_meal: what rides, fares and permits cost"),
    ("travel", "nature", "uses", "roads a flood or a fire closes"),
    ("travel", "places", "uses", "a stop or a repairer out of use; roads made easier"),
    ("travel", "environment", "uses", "the weather's part in an edge's minutes"),
    ("economy", "travel", "uses", "how long goods take by each way; rides sold and hired"),
    ("word", "travel", "uses", "how fast word goes from town to town"),
    ("world_state", "travel", "uses", "the travel graph's routes by way"),
    ("brokers", "state", "uses", "the brokers section and its changes"),
    ("brokers", "economy", "uses", "who pays, hauling and trade as work; the purse and the coin book"),
    ("brokers", "quests", "calls", "a job as a quest, a pressure as work, the director's checks on a story"),
    ("brokers", "people_rules", "uses", "whether a keeper is at the desk"),
    ("quests", "brokers", "calls", "a quest's end tells its opportunity; pressures register what they offer"),
    ("hero", "brokers", "calls", "requests: a broker's job asked for, taken, handed in"),
    ("economy", "brokers", "calls", "hauls and shortages registered as opportunities"),
    ("crime", "brokers", "calls", "bounties as a sheriff's work"),
    ("party", "brokers", "uses", "a member of a rival house"),
    ("quests", "state", "uses", "StateChange values"),
    ("party", "state", "uses", "StateChange values"),
    ("hero", "state", "uses", "StateChange values"),
    ("rules_core", "core", "calls", "seeded rolls by purpose"),
    # foundation to the platform
    ("repositories", "postgres", "sql", "omnix_rpg_* tables"),
    ("model_access", "providers", "calls", "provider service: counted calls, foreground priority"),
    ("job_worker", "postgres", "sql", "claims jobs (SKIP LOCKED, leases)"),
    ("job_worker", "off_turn_jobs", "runs", "rpg.game_master, rpg.director, rpg.world_voices.*, rpg.talk_lines, rpg.lives_name, rpg.report.last10"),
    ("job_worker", "committed_narration", "runs", "rpg.narration"),
    ("job_worker", "turn_route", "runs", "rpg.turn (fallback)"),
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
        "One owning rule per mechanic: a row in rules/mechanics.py and a resolver in session/turn/resolution.RESOLVERS; a change's sections are in CHANGE_WRITES (src/tests/unit/rpg/test_mechanic_owners.py).",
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
