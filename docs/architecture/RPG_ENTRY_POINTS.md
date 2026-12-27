# RPG entry points (RQ-0.8)

Status: inventory of 2026-10-23, at `a6034e01bd` (branch `rq-b`). Input to RQ-1 (one turn pipeline, roadmap §4.1).

This lists every mutating RPG HTTP route (POST, PUT, PATCH and DELETE under the RPG feature routers, the
compatibility router and the Hermes routers) and every RPG job kind, with what each writes, the concurrency token it
relies on, and the turn kind it becomes under §4.1 (`player_text`, `structured_action`, `world_tick`, `system`) or the
exemption that keeps it outside the pipeline, with the reason.

`src/tests/rpg/test_rpg_entry_points_inventory.py` builds the routers and fails when a mutating route is registered
that this file does not list, or when this file lists a route that no longer exists. A new mutating route therefore
needs a row here, with a turn kind or an exemption.

## Terms

- **Campaign document**: the session (`state`, `simulation_state`, `runtime_state`, manifest), stored as its head
  in `omnix_rpg_campaigns.state_jsonb` and its large entries in `omnix_rpg_campaign_parts`, a write storing only
  the parts it changed (`foundation/persistence/document_parts.py`); hashed into `state_hash`.
- **Out-of-turn save**: `save_session` / `save_runtime_session` outside a turn. Under PostgreSQL the save is an
  optimistic `UPDATE ... WHERE revision = <loaded revision>`; when the loaded revision equals the stored one and the
  hash differs, the save becomes the next revision (`session_records.py:121-142`). It writes no turn row and no
  patch. The token is the revision the handler loaded, not one the client sent, so two such saves from stale reads
  conflict only if they interleave inside the same load-save window.
- **World tables**: `omnix_rpg_world_*` and `omnix_rpg_scenario_*` (projects, drafts, topics, revisions, releases,
  generation runs, images, map blueprints). They hold authored worlds, not a campaign.
- **Exemptions** follow §4.1: persistence modules, campaign creation, import, adoption and admin routes may write
  outside the pipeline. This file adds three more reasons, each to be confirmed when RQ-1 lands: *read-only* (a POST
  that only reads or computes), *world authoring* (writes world tables, never a campaign), and *narration transport*
  (delivery cursors, which §4.1 step 10 keeps outside the campaign).

## Turns and play actions

| Entry point | Module | Writes | Concurrency | Turn kind or exemption |
|---|---|---|---|---|
| `POST /api/rpg/sessions/{session_id}/turn` | `edge/api/feature_routes/rpg_session_routes.py` → `edge/api/turn_pipeline.py` | Under PostgreSQL the whole turn commits atomically in `persist_foreground_turn`: campaign document and revision, turn row and patch, interaction, canon, queued jobs, submission, canonical narrative response. Every command runs on the turn pipeline (`session/pipeline.py`: planned turn, commit, lifecycle); the older path's early returns went with it (RQ-2.10). | Submission row `FOR UPDATE` and campaign row lock at commit; optimistic campaign revision (`RevisionConflict` → 409); `x-omnix-rpg-submission-id` is the idempotency key | `player_text` |
| `POST /api/rpg/sessions/{session_id}/loadout-action` | `edge/api/feature_routes/rpg_session_routes.py` (`_loadout_turn`) → `edge/api/turn_pipeline.py`; `session/loadout.py` for the rest | use, equip, take off and drop: a structured-action turn in the turn route's unit of work (RQ-2.4); crafting, salvage, modifications and abilities still save the campaign document out of turn (`save_session`) | Turns: one at a time per campaign, a refusal takes no turn; the rest: loaded revision only | `structured_action` |
| `POST /api/rpg/sessions/{session_id}/maps/{map_id}/map-actions` | `edge/api/feature_routes/rpg_map_routes.py`, `world/map_actions.py`, `session/turn/map_travel.py` (`map_travel`) | travel or enter to a place of the campaign's world: a structured-action travel turn (RQ-2.1); a fixture map's other moves save the overlay state out of turn only when they change it; a drawn map refuses Enter and any other change (409 `map_action_not_available`); inspecting saves nothing | Client sends `definition_revision` and `overlay_revision` (409 when stale); a journey is one turn at a time per campaign, a road that cannot be taken is refused with no turn; a drawn map the hero does not know or has not been inside is 403 (`map_not_known`, `map_not_visited`) | `structured_action` |
| `POST /api/rpg/sessions/{session_id}/maps/{map_id}/interior-design/redesign` | `edge/api/feature_routes/rpg_map_routes.py`, `genesis/worlds/map_interior_authoring.py` (`request_interior_redesign`), `foundation/persistence/rpg_map_interior_design_repository.py` | The campaign's own design of a building's inside (`omnix_rpg_map_interior_designs`, `campaign:` scope): the player's cleaned note and the shown design kept for undo; one structured model call off the request, checked before it is kept. Presentation only: no campaign document, no turn reads it (docs/rpg/design/maps.md, Q-16) | The design row: refused while one is being made (409 `design_in_progress`); a finish lands only on its own claim | Exemption, presentation outside the campaign document |
| `POST /api/rpg/sessions/{session_id}/maps/{map_id}/interior-design/undo` | `edge/api/feature_routes/rpg_map_routes.py`, `genesis/worlds/map_interior_authoring.py` (`undo_interior_redesign`) | The campaign's design row: the replaced design back, the note forgotten (409 `nothing_to_undo`) | The design row (ready, with a replaced design) | Exemption, presentation outside the campaign document |
| `POST /api/rpg/sessions/{session_id}/director/drafts` | `edge/api/feature_routes/rpg_director_routes.py`, `session/director_drafts.py` (`start_campaign_draft`) | A player's draft row (`omnix_rpg_director_drafts`, `campaign:` scope) and its `rpg.director` job; never the campaign document (docs/rpg/design/director-quests.md) | One draft in progress a campaign (409) | Exemption, a proposal's draft outside the campaign document |
| `POST /api/rpg/sessions/{session_id}/director/drafts/{draft_id}/accept` | `edge/api/feature_routes/rpg_director_routes.py`, `session/director_drafts.py` (`accept_campaign_draft`) | A `director_quest` proposal keyed by the campaign's revision; the next turn folds it in through the quest rule (`rules/quest/director.py`) | The draft (ready, not taken); the proposal's revision key | Exemption, off the turn: a proposal, not a change (EV-0) |
| `POST /api/rpg/sessions/{session_id}/director/drafts/{draft_id}/regenerate` | `edge/api/feature_routes/rpg_director_routes.py`, `session/director_drafts.py` (`regenerate`) | The draft row with the director's note, the draft before kept for one undo; a new `rpg.director` job | The draft's claim (409 while one is being written, or once accepted) | Exemption, a proposal's draft outside the campaign document |
| `POST /api/rpg/sessions/{session_id}/director/drafts/{draft_id}/undo` | `edge/api/feature_routes/rpg_director_routes.py`, `session/director_drafts.py` (`undo`) | The draft row: the draft before back (409 `nothing_to_undo`) | The draft row (not taken) | Exemption, a proposal's draft outside the campaign document |
| `DELETE /api/rpg/sessions/{session_id}/director/drafts/{draft_id}` | `edge/api/feature_routes/rpg_director_routes.py`, `session/director_drafts.py` (`discard`) | The draft row settled `discarded` | The draft row (not taken) | Exemption, a proposal's draft outside the campaign document |
| `POST /api/rpg/map-instances/{map_instance_id}/tactical/move` | `edge/api/feature_routes/rpg_tactical_spatial_routes.py` → `session/turn/tactical.py` (`grid_move`) | A structured-action turn in the turn route's unit of work: campaign revision, turn row and patch, and the map event (covered by `maps_hash_after`) (RQ-2.6) | `expected_campaign_revision` only; one turn at a time per campaign; a refused command takes no turn | `structured_action` |
| `POST /api/rpg/map-instances/{map_instance_id}/tactical/attack` | `edge/api/feature_routes/rpg_tactical_spatial_routes.py` → `session/turn/tactical.py` (`grid_attack`) | As tactical move: the fight rule's blow as a structured-action turn | As tactical move | `structured_action` |
| `POST /api/rpg/map-instances/{map_instance_id}/geometry-patches` | `world/map_geometry_patch_service.py` | Map-instance snapshot and a map event (`omnix_rpg_campaign_map_instances`, `_map_events`); no campaign revision | Map instance row `FOR UPDATE`; command's `expected_map_state_revision`; `command_id` | `structured_action` (its map change must commit with a campaign revision so `maps_hash_after` covers it) |
| `POST /api/rpg/map-instances/{map_instance_id}/observers/{observer_actor_id}/observe` | `world/map_observer_service.py` | Observer knowledge rows (RPG migration 0028): what an actor has seen of the map | `expected_knowledge_revision`, optional | `structured_action` until each turn's commit records what the player saw; then read-only |
| `POST /api/rpg/sessions/{session_id}/rewind` | `edge/api/feature_routes/rpg_session_routes.py` → `edge/api/turn_pipeline.py` → `session/turn/screen_acts.py` (`rewind`) | The turn route's unit of work: a new revision whose game is an earlier revision's (rebuilt from the history and checked against it; `RevisionRestored`), its turn row and patch, the command marked `rewind` with the revision restored (RQ-5.7) | As the turn route; refused with no turn in hardcore or when the history cannot rebuild the moment | `structured_action` |
| `POST /api/rpg/sessions/{session_id}/save-points` | `edge/api/feature_routes/rpg_session_routes.py`, `foundation/persistence/rpg_repository.py` (`put_save_point`) | The campaign's current state pinned as a named snapshot (`omnix_rpg_snapshots.save_point_name`, migration 0183); the document is unchanged | Campaign row lock (pinning); at most 20; refused in hardcore | Exemption, save point: no change to the game |
| `POST /api/rpg/sessions/{session_id}/turns/{turn_id}/takes` | `edge/api/feature_routes/rpg_narration_take_routes.py`, `session/narration_takes.py` (`ask_for_take`) | Another telling of the latest turn (`omnix_rpg_narration_takes`, migration 0234) written from its first telling's stored request and evidence; the campaign document is unchanged (docs/rpg/design/takes-inspector-pacing-settings.md) | The campaign's turn lock held shared, the campaign's revision is the turn's, the choice not fixed; five takes a turn; the model budget | Exemption, presentation: no change to the game |
| `PUT /api/rpg/sessions/{session_id}/turns/{turn_id}/takes/choice` | `edge/api/feature_routes/rpg_narration_take_routes.py`, `session/narration_takes.py` (`choose_take`) | Which telling the player reads and the next turn is told after (`omnix_rpg_narration_choice`); the campaign document is unchanged | As asking for a take; fixed by the next turn's commit | Exemption, presentation: no change to the game |
| `POST /api/rpg/sessions/{session_id}/chatter` | `edge/api/feature_routes/rpg_chatter_routes.py`, `session/chatter.py` (`make_conversation`) | A conversation overheard between two people near the hero, or why there is none: its claim and its lines (`omnix_rpg_chatter`, migration 0235); the campaign document is unchanged (docs/rpg/design/npc-chatter.md) | One conversation of a campaign at a time, claimed before the model is called; a turn stops the one being written; a guest's hourly ceiling | Exemption, presentation: no change to the game |
| `POST /api/rpg/sessions/{session_id}/chatter/stop` | `edge/api/feature_routes/rpg_chatter_routes.py`, `session/chatter.py` (`stop_conversation`) | Nothing: the model writing a conversation is told to stop, and none of it is kept | None | Exemption, presentation: no change to the game |
| `DELETE /api/rpg/sessions/{session_id}/save-points/{name}` | `edge/api/feature_routes/rpg_session_routes.py` | The snapshot's name cleared and its pin removed | None | Exemption, save point: no change to the game |
| `POST /api/rpg/sessions/{session_id}/resume` | `edge/api/feature_routes/rpg_session_routes.py` → `edge/api/turn_pipeline.py` → `session/turn/run.py` (`run_world_tick_turn`) | The turn route's unit of work: the world_tick turn's document (clock and causal sections), turn row and patch, submission, its recap as the canonical response (RQ-2.7) | As the turn route: one turn of the campaign at a time, `x-omnix-rpg-submission-id` | `world_tick` |
| `POST /api/rpg/sessions/{session_id}/continue` | `session/new_game.py` (`continue_rpg_session`) | Today only loads. `load_session` replays interaction events and may recover pending interaction narration, which can save runtime state | None | `world_tick` (the resume catch-up of §4.5; today no route runs it, see "Not reachable" below) |
| `POST /api/rpg/campaigns/{campaign_id}/spatial-ticks` | `edge/api/feature_routes/rpg_npc_spatial_routes.py` → `edge/api/turn_pipeline.py` → `session/turn/run.py` (`run_world_tick_turn`) | The world goes on for 1 to 12 ticks: a world_tick turn in the turn route's unit of work (the clock, people's whereabouts and presence by their routines, the causal sections) (RQ-2.7); the older spatial runtime and its tables' writers are deleted | As the turn route: one turn of the campaign at a time, `x-omnix-rpg-submission-id` | `world_tick` |
| `POST /api/rpg/sessions/{session_id}/lore/discovery` | `edge/api/feature_routes/rpg_campaign_lore_routes.py`, `genesis/forge/campaign_lore_store.py` | `omnix_rpg_campaign_bibles` (a lore document's discovery state, new canon revision), then the portable projection into the campaign document by `save_session` (errors swallowed) | Campaign and bible rows `FOR UPDATE`; bible `expected_revision`; campaign save on the loaded revision | `structured_action` (the player marks lore discovered) |
| `POST /api/rpg/sessions/{session_id}/lore/regenerate` | `genesis/forge/campaign_lore_store.py` (`regenerate_campaign_lore_document`) | Model call, then `omnix_rpg_campaign_bibles` (new canon revision) and the campaign projection save | Bible `expected_revision` | Exemption, canon authoring (a model rewrite of one page). Must stop saving the campaign projection (RQ-1.4) |
| `POST /api/rpg/sessions/{session_id}/lore/materialize` | `genesis/forge/runtime_materialization.py` (`materialize_runtime_lore`) | Model call, then `omnix_rpg_campaign_bibles` (runtime definition, new canon revision) and the campaign projection save | Re-reads the source revision under lock; bible `expected_revision` | Exemption, canon authoring, as regenerate |
| `POST /api/rpg/narrative-responses/{response_id}/cancel` | `edge/api/feature_routes/rpg_narrative_delivery_routes.py`, `narration/narrative_engine/delivery.py` | `omnix_rpg_narrative_deliveries` (cursor cancelled before publication) | The response's `semantic_hash` | Exemption, narration transport |
| `POST /api/rpg/sessions/{session_id}/rename` | `session/new_game.py` (`rename_rpg_session`) | Campaign document (manifest and state title) by out-of-turn `save_session` | Loaded revision | Exemption, admin (title). Should write the title column without a document revision |
| `POST /api/rpg/sessions/{session_id}/restore` | `edge/api/feature_routes/rpg_title_routes.py`, `session/persistence/session_records.py` (`restore_session_in_postgres`) | A deleted campaign active again: its document (`manifest.archived`, the next revision and a snapshot) and its status, with the time it was last played kept (docs/rpg/design/opening-screen.md, 2.5) | Campaign row `FOR UPDATE`; an active campaign is left as it is; 404 once it was swept | Exemption, admin (the undo of delete) |
| `POST /api/rpg/title/{campaign_id}/picture` | `edge/api/feature_routes/rpg_title_routes.py`, `session/title/pictures.py` (`paint`) | The scene's image target (`omnix_rpg_world_image_targets`, type `scene`) and its image job; the campaign document is unchanged | The target row, locked: while its job waits or runs, that job is the answer; 409 when the campaign's scene is another by now | Exemption, presentation: no change to the game |
| `DELETE /api/rpg/title/{campaign_id}/picture` | `edge/api/feature_routes/rpg_title_routes.py`, `session/title/pictures.py` (`remove`) | The scene's image target removed and a job that waits cancelled; with `waiting_only` only the job; the campaign document is unchanged | The target row, locked | Exemption, presentation: no change to the game |
| `POST /api/rpg/sessions/{session_id}/delete` | `session/persistence/session_records.py` (`archive_session_in_postgres`) | `omnix_rpg_campaigns.status = 'archived'`, `revision + 1`, `manifest.archived` set in the document by SQL | None (unconditional `UPDATE`) | Exemption, admin (archive). Should not bump the document revision |
| `POST /api/rpg/sessions/import` | `session/persistence/campaign_transfer.py` (`import_campaign`) | A new campaign under the package's id: document, creation artifacts, bible, world binding, local maps, narrative responses, in one transaction | Refused when the campaign is in the library or its world is not installed | Exemption, admin (a campaign brought from a file, RQ-8.6) |
| `POST /api/rpg/sessions/{session_id}/game-master` | `edge/api/feature_routes/rpg_game_master_routes.py`, `narration/game_master/panel.py` | A question and its answer in the game master's panel log (`work.rpg_game_master_panel`); reads the campaign and never writes it | None: an appended row, recording the revision it answered from | Exemption, read-only: changes nothing in play (EV-0) |
| `PUT /api/rpg/prompt-inspector` | `edge/api/feature_routes/rpg_model_call_routes.py`, `foundation/persistence/rpg_model_call_repository.py` (`switch`) | The workspace's prompt inspector switch (`omnix_rpg_prompt_inspector`, `rpg:admin`, audited); never a campaign (takes-inspector-pacing-settings.md, 2) | None: one row a workspace | Exemption, an operator's switch: no change to the game |
| `POST /api/rpg/sessions/{session_id}/speech-plan` | `edge/api/feature_routes/rpg_voice_routes.py`, `session/voice_cast.py` | The campaign's voice cast, kept outside the document, when a speaker is first cast | None: the cast is deterministic | Exemption, narration transport (EV-13) |
| `POST /api/rpg/sessions/{session_id}/speech-audio` | `edge/api/feature_routes/rpg_voice_routes.py` | The campaign's spoken-audio cache, once a sentence is whole | None: keyed by what was rendered | Exemption, narration transport (EV-13) |
| `PUT /api/rpg/sessions/{session_id}/voices/{speaker_id:path}` | `edge/api/feature_routes/rpg_voice_routes.py`, `session/voice_cast.py` | The player's voice choice in the cast, kept outside the document | None: the last choice stands | Exemption, narration transport (EV-13) |
| `POST /api/rpg/sessions/{session_id}/voice-designs` | `edge/api/feature_routes/rpg_voice_routes.py`, `session/world_voices.py` | Queued rows in `omnix_rpg_world_voices` for the world's speakers, this campaign's own choices for them dropped, then the describe job; never the document | The rows' status (one already on its way is left) | Exemption, narration transport (EV-13): voices are presentation (designed-voices.md) |
| `PUT /api/rpg/sessions/{session_id}/voice-designs/automatic` | `edge/api/feature_routes/rpg_voice_routes.py`, `session/world_voices.py` | The world's automatic setting (`omnix_rpg_world_voice_settings`); switched on, the speakers met are queued | None: the last setting stands | Exemption, narration transport (EV-13): voices are presentation (designed-voices.md) |
| `POST /api/rpg/sessions/{session_id}/voice-designs/previous` | `edge/api/feature_routes/rpg_voice_routes.py`, `session/world_voices.py` (`go_back`) | The world's row for the speaker: the previous voice heard again and listed castable, the newer one dropped (Q-162); never the document | The row's current voice (a voice made meanwhile stands) | Exemption, narration transport (EV-13): voices are presentation (designed-voices.md) |

## Campaign creation and binding

| Entry point | Module | Writes | Concurrency | Turn kind or exemption |
|---|---|---|---|---|
| `POST /api/rpg/new-game` | `session/new_game.py`, `genesis/forge/async_coordinator.py` | New campaign (campaign row, participant, document), campaign genesis job when generated | New ids | Exemption, campaign creation |
| `POST /api/rpg/presets/{preset_id}/start` | `session/new_game.py` (`start_rpg_preset`) | New demo campaign (Glimmerdeep) | New id | Exemption, campaign creation |
| `POST /api/rpg/scenarios/{scenario_id}/revisions/{scenario_revision}/launch` | `genesis/worlds/published_launch.py` | New campaign launched from a published world: campaign row and document, world binding, campaign bible, map instances | New id; pinned world and scenario revisions | Exemption, campaign creation |
| `POST /api/rpg/quick-start` | `edge/api/feature_routes/rpg_title_routes.py`, `session/title/quick_start.py` (`quick_start`) | New campaign of a ready-made hero in a world's opening, as the launch of a scenario writes it; the starter world is installed when it is first needed; an attempt that never opened is archived | The campaign's id comes from `request_id`, so a repeated request gets the same campaign; one request of an id at a time (503 `quick_start_running`) | Exemption, campaign creation |
| `POST /api/rpg/local-qualification/dialogue-fixture` | `edge/local_dialogue_quality_fixtures.py` | A benchmark campaign document (`save_session`) | Local requests only (`_require_local_dialogue_fixture_request`) | Exemption, test fixture (local qualification only) |
| `POST /api/rpg/campaigns/{campaign_id}/world-binding` | `genesis/worlds/postgres_service.py` (`bind_campaign_world`) | The campaign's world binding row (world, revision, release, scenario) | Pinned revisions; authorship checks | Exemption, adoption (binds a campaign to a world). RQ-2.8 binds unbound campaigns in the upcast |
| `POST /api/rpg/campaigns/{campaign_id}/legacy-world-import` | `genesis/worlds/legacy_bible_import.py` | World tables (a world and scenario compiled from the campaign's bible); the campaign is not changed or rebound | Reads the bible revision | Exemption, import |
| `POST /api/rpg/campaigns/{campaign_id}/materialization-signals` | `genesis/worlds/progressive_materialization_job_service.py` | Enqueues `rpg.world.map.materialize` jobs for the campaign's world | `create_job_once` | Exemption, world authoring (a world job; no campaign write) |

## World authoring, library and sharing

All of these write world tables or the world library and sharing state, never a campaign document. Exemption for each:
**world authoring** (or library and sharing), unless noted.

| Entry point | Module | Writes | Concurrency | Turn kind or exemption |
|---|---|---|---|---|
| `POST /api/rpg/worlds` | `edge/api/feature_routes/rpg_world_routes.py` | New world project | New id | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/archive` | `rpg_world_routes.py` | World project status | None | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/restore` | `rpg_world_routes.py` | World project status | None | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/authorship-audit/remediate` | `rpg_world_routes.py` | World draft authorship metadata | Draft revision | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/drafts/{source_draft_revision}/restore` | `rpg_world_routes.py` | World draft (restored as a new draft revision) | Source draft revision | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/revisions` | `rpg_world_routes.py` | Published world revision | Draft revision | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/revisions/{world_revision}/releases` | `rpg_world_routes.py` | World release | World revision | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/map-atlas/proposal` | `rpg_map_routes.py`, `genesis/worlds/map_atlas_authoring.py` | World metadata `map_atlas_proposal` (one structured model call reads the lore; the answer is checked before it is kept) | None (replaces the waiting proposal) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/map-atlas/adopt` | `rpg_map_routes.py`, `genesis/worlds/map_atlas_authoring.py` | World metadata `map_atlas` (the campaigns' drawn maps follow it; presentation only, no turn reads it) | The waiting proposal (409 `map_atlas_proposal_missing`) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/map-atlas/discard` | `rpg_map_routes.py`, `genesis/worlds/map_atlas_authoring.py` | World metadata `map_atlas_proposal` removed | None | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/map-atlas/maps/{map_id}/interior-design/redesign` | `rpg_map_routes.py`, `genesis/worlds/map_atlas_authoring.py` (`redesign_world_interior`), `genesis/worlds/map_interior_authoring.py` | The world's design of a building's inside (`omnix_rpg_map_interior_designs`, `world:` scope): the author's cleaned note and the shown design kept for undo; one structured model call off the request, checked before it is kept. Every campaign of the world that has not redesigned the place itself draws it; presentation only, no turn reads it (Q-16) | The design row: refused while one is being made (409 `design_in_progress`); a finish lands only on its own claim | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/map-atlas/maps/{map_id}/interior-design/undo` | `rpg_map_routes.py`, `genesis/worlds/map_atlas_authoring.py` (`undo_world_interior_redesign`) | The world's design row: the replaced design back, the note forgotten (409 `nothing_to_undo`) | The design row (ready, with a replaced design) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/stories/drafts` | `rpg_director_routes.py`, `session/director_drafts.py` (`start_world_draft`) | An author's draft row (`world:` scope), checked against a new campaign of the world's latest revision, and its `rpg.director` job | The world is the author's to write (409) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/stories/drafts/{draft_id}/edit` | `rpg_director_routes.py`, `session/director_drafts.py` (`edit_world_draft`), `genesis/worlds/author_stories.py` (`edited`) | The draft row with the author's text edits, checked again | The draft row (ready) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/stories/drafts/{draft_id}/save` | `rpg_director_routes.py`, `session/director_drafts.py`, `genesis/worlds/author_stories.py` (`save_story`) | World metadata `director_stories` (saving again replaces the story); new campaigns fold it in at launch | The draft row; the check against the latest revision | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/stories/drafts/{draft_id}/regenerate` | `rpg_director_routes.py`, `session/director_drafts.py` (`regenerate`) | The draft row with the author's note, the draft before kept for one undo; a new `rpg.director` job | The draft's claim (409 while one is being written) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/stories/drafts/{draft_id}/undo` | `rpg_director_routes.py`, `session/director_drafts.py` (`undo`) | The draft row: the draft before back (409 `nothing_to_undo`) | The draft row | Exemption, world authoring |
| `DELETE /api/rpg/worlds/{world_id}/stories/drafts/{draft_id}` | `rpg_director_routes.py`, `session/director_drafts.py` (`discard`) | The draft row settled `discarded` | The draft row | Exemption, world authoring |
| `DELETE /api/rpg/worlds/{world_id}/stories/{story_key}` | `rpg_director_routes.py`, `genesis/worlds/author_stories.py` (`remove_story`) | World metadata `director_stories` without the story (404 `director_story_not_found`); campaigns that have it keep it | None | Exemption, world authoring |
| `PUT /api/rpg/worlds/{world_id}/main-story` | `rpg_director_routes.py`, `genesis/worlds/author_main_story.py` (`save_main_story`) | World metadata `main_story` (saving again replaces it), checked against the world's latest revision (409 `world_not_published`, `main_story_refused:...`); new campaigns begin it at creation (main-story.md) | None | Exemption, world authoring |
| `DELETE /api/rpg/worlds/{world_id}/main-story` | `rpg_director_routes.py`, `genesis/worlds/author_main_story.py` (`remove_main_story`) | World metadata without `main_story`; campaigns begun with it keep their thread | None | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/main-story/proposal` | `rpg_director_routes.py` | Nothing stored: one model call proposes a main story for the author to edit and save | None | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/old-stories/proposal` | `rpg_world_authoring_routes.py`, `genesis/worlds/old_story_authoring.py` (`propose_old_story`) | Nothing stored: model calls write one old story, and a reader who isn't told it tests it, for the author to edit and save (finds-and-old-stories.md) | None | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/hero-family/proposal` | `rpg_director_routes.py` | Nothing stored: one model call proposes the hero's family for the New Game wizard (family.md) | None | Exemption, world authoring |
| `PUT /api/rpg/worlds/{world_id}/pictures` | `rpg_picture_routes.py`, `genesis/worlds/campaign_images.py` (`set_picture_mode`) | World metadata: drawn or painted pictures (Q-284); presentation only, no turn reads it | None | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/campaign-images/generate` | `rpg_picture_routes.py`, `genesis/worlds/campaign_images.py` (`generate_campaign_images`), `genesis/worlds/world_images.py` | The world's image jobs for the targets the campaigns' heroes have met, those named or every one waiting (Q-288); painting never runs from a turn | None (nothing waiting: no jobs) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/map-paint/generate` | `rpg_picture_routes.py`, `genesis/worlds/map_paint.py` (`generate_map_paint`), `genesis/worlds/world_images.py` | The world's image jobs for painted map surfaces and backdrops (Q-300..Q-303); a backdrop needs its guide image (`map_backdrop_guide_required`) | None | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/scenery` | `rpg_title_routes.py`, `genesis/worlds/scenery_authoring.py` (`choose_world_scenery_again`) | The world's scenery chosen again by one model call in the background: its `@scenery` row in `omnix_rpg_map_interior_designs` (`world:` scope); presentation only, no turn reads it; the choice shown stands until the new one is there | The row's claim (409 while one is being chosen) | Exemption, world authoring |
| `POST /api/rpg/title/worlds/{world_id}/ready` | `rpg_title_routes.py`, `genesis/worlds/new_campaign_choices.py` (`ready_opening`) | The starter world installed the first time one of its openings is chosen; nothing for any other world | An installed world is left as it is (404 when there is no such opening, 409 for a shared world not adopted yet) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/population/regenerate` | `rpg_map_routes.py`, `genesis/worlds/population_authoring.py` (`regenerate`) | The unit's row in `omnix_rpg_world_population` discarded: the next hero to arrive has them made anew; campaigns that have them keep theirs (Q-25) | None (409 `population_not_regenerable`) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/progression-tree/proposal` | `rpg_progression_tree_routes.py`, `genesis/worlds/progression_authoring.py` (`propose_world_tree`) | World metadata `progression_tree_proposal`: one structured model call reads the lore, the tree checker repairs up to twice, and what is still wrong is kept with it (docs/rpg/design/ability-trees.md) | None (replaces the waiting proposal; 503 with no model) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/progression-tree/adopt` | `rpg_progression_tree_routes.py`, `genesis/worlds/progression_authoring.py` (`adopt_world_tree`) | World metadata `progression_tree`: the world's new campaigns grow on it; campaigns already begun keep the tree they started with | The waiting proposal, valid (409 otherwise) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/progression-tree/discard` | `rpg_progression_tree_routes.py`, `genesis/worlds/progression_authoring.py` (`discard_world_tree_proposal`) | World metadata without `progression_tree_proposal` | None | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/extras` | `rpg_world_extras_routes.py`, `genesis/worlds/world_extras.py` (`start_world_extras`) | A published world's missing maps, growth tree, main story and old stories, made in the background by the makers the wizard uses (world metadata, and the `@scenery` row); then its openings prepared again, so that they play with the old stories. A draft waiting for its author is left as it is | A press while they are being made changes nothing (409 for a world that isn't published, 503 with no model) | Exemption, world authoring |
| `POST /api/rpg/scenarios` | `rpg_world_routes.py` | New scenario project | New id | Exemption, world authoring |
| `POST /api/rpg/scenarios/{scenario_id}/archive` | `rpg_world_routes.py` | Scenario status | None | Exemption, world authoring |
| `POST /api/rpg/scenarios/{scenario_id}/restore` | `rpg_world_routes.py` | Scenario status | None | Exemption, world authoring |
| `POST /api/rpg/scenarios/{scenario_id}/revisions` | `rpg_world_routes.py` | Published scenario revision | Scenario draft | Exemption, world authoring |
| `PATCH /api/rpg/worlds/{world_id}` | `rpg_world_authoring_routes.py` | World metadata draft | `expected_draft_revision` | Exemption, world authoring |
| `PATCH /api/rpg/worlds/{world_id}/topics/{topic_id}` | `rpg_world_authoring_routes.py` | World topic draft | `expected_draft_revision` and `expected_content_hash` | Exemption, world authoring |
| `PATCH /api/rpg/worlds/{world_id}/topics/{topic_id}/entities/{entity_id}` | `rpg_world_authoring_routes.py` | World entity draft | `expected_draft_revision` and `expected_content_hash` | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/topics/{topic_id}/entities/{entity_id}/regenerate` | `rpg_world_authoring_routes.py` | Model call, world entity draft | `expected_draft_revision` and `expected_content_hash` | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/topics/{topic_id}/restore` | `rpg_world_authoring_routes.py` | World topic draft (restored) | `expected_draft_revision` and `expected_content_hash` | Exemption, world authoring |
| `PUT /api/rpg/worlds/{world_id}/play-sections` | `rpg_world_authoring_routes.py` | World play-sections draft (economy, routines, knowledge, pressures, bestiary) | `expected_content_hash` | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/play-sections/publish` | `rpg_world_authoring_routes.py` | World revision and release with the play-sections draft; each scenario repinned | Latest world revision (repair) | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/play-sections/draft-from-lore` | `rpg_world_authoring_routes.py` | None; returns a draft from the world's lore, writes nothing | None | Exemption, read-only |
| `POST /api/rpg/worlds/{world_id}/enrich-dossiers` | `rpg_world_dossier_routes.py` | Model calls, world entity dossiers | Draft revision | Exemption, world authoring |
| `PATCH /api/rpg/worlds/{world_id}/topics/{topic_id}/entities/{entity_id}/dossier` | `rpg_world_dossier_routes.py` | World entity dossier | `expected_draft_revision` and `expected_content_hash` | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/topics/{topic_id}/entities/{entity_id}/regenerate-dossier-preview` | `rpg_world_dossier_routes.py` | Model call; returns a preview, writes nothing | `expected_draft_revision` and `expected_content_hash` | Exemption, read-only |
| `POST /api/rpg/worlds/{world_id}/topics/{topic_id}/entities/{entity_id}/regenerate-dossier` | `rpg_world_dossier_routes.py` | Model call, world entity dossier | `expected_draft_revision` and `expected_content_hash` | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/topics` | `rpg_world_library_routes.py` | World topic | `expected_revision` | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/map-blueprints/materialize` | `rpg_world_library_routes.py` | World map blueprints for locations without one | None | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/map-blueprints/{map_id}` | `rpg_world_library_routes.py` | One world map blueprint | Blueprint revision | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/generation` | `rpg_world_library_routes.py` | World generation run and `rpg.world.topic.generate` jobs | Run id | Exemption, world authoring |
| `POST /api/rpg/world-generation/{run_id}/retry-failed` | `rpg_world_library_routes.py` | Generation run, retried topic jobs | Run state | Exemption, world authoring |
| `POST /api/rpg/world-generation/{run_id}/continue` | `rpg_world_library_routes.py` | Generation run, next topic jobs | Run state | Exemption, world authoring |
| `POST /api/rpg/world-generation/{run_id}/fixes` | `rpg_world_fix_routes.py`, `genesis/worlds/generation_publication_fixes.py` (`start_publication_fixes`) | A generated draft's topics: the entries its publication is refused for, corrected in the background by the model's small edits, each kept only when the publication checks say it settles a problem and brings none; all saved in one transaction | A press while it runs changes nothing (409 for a published world or a run that isn't finished, 503 with no model); each topic is saved over the content hash it was read at | Exemption, world authoring |
| `POST /api/rpg/world-generation/{run_id}/publish` | `rpg_world_library_routes.py` | World revision and release from a run | Run state | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/repair-for-launch` | `rpg_world_library_routes.py` | World drafts repaired for launch readiness | Draft revision | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/prepare-openings-for-launch` | `rpg_world_library_routes.py` | Opening scenarios | Draft revision | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/starter-bubble/promote` | `rpg_world_library_routes.py` | World revision (starter area promoted) | Source revision | Exemption, world authoring |
| `POST /api/rpg/world-generation/{run_id}/retry-review` | `rpg_world_generation_review_routes.py` | Generation run, retried topic jobs | Retry budget | Exemption, world authoring |
| `POST /api/rpg/world-generation/{run_id}/results/{topic_id}/accept` | `rpg_world_generation_review_routes.py` | Accepted topic result into the world draft | `expected_candidate_hash` | Exemption, world authoring |
| `POST /api/rpg/world-generation/{run_id}/accept-all` | `rpg_world_generation_review_routes.py` | Accepted topic results | Candidate hashes | Exemption, world authoring |
| `POST /api/rpg/world-generation/{run_id}/results/{topic_id}/decision` | `rpg_world_generation_review_routes.py` | Retry decision for a topic | Run state | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/image-generation` | `rpg_world_image_routes.py` | Image provider calls, world image assets and targets | Target revision | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/image-prompts/regenerate` | `rpg_world_image_routes.py` (path held in `_PROMPT_1`) | Model call, world image prompts | None | Exemption, world authoring |
| `PATCH /api/rpg/worlds/{world_id}/image-targets/{target_id:path}` | `rpg_world_image_routes.py` | One image target | Target revision | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/image-targets/{target_id:path}/regenerate` | `rpg_world_image_routes.py` | Image provider call, one image asset | Target revision | Exemption, world authoring |
| `PATCH /api/rpg/worlds/{world_id}/genre-profile` | `rpg_world_profile_routes.py` | World genre profile review | `expected_profile_revision` | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/genre-profile/approve` | `rpg_world_profile_routes.py` | World genre profile approval | `expected_profile_revision` | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/genre-profile/retry` | `rpg_world_profile_routes.py` | `rpg.world.profile.generate` job | Profile state | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/deferred-locations/{location_id}/materialize` | `rpg_progressive_map_routes.py`, `genesis/worlds/progressive_materialization.py` | New world revision with the location's map | `source_world_revision`; next revision under lock | Exemption, world authoring |
| `POST /api/rpg/worlds/{world_id}/materialization-jobs/schedule` | `rpg_progressive_map_routes.py` | `rpg.world.map.materialize` jobs | `create_job_once` | Exemption, world authoring |
| `POST /api/rpg/worlds/import` | `rpg_world_bundle_routes.py` | World tables and assets from a bundle | Bundle hash; new or given world id | Exemption, import |
| `DELETE /api/rpg/worlds/{world_id}` | `rpg_world_deletion_routes.py`, `genesis/worlds/lifecycle_service.py` | Deletes the world project, its jobs and map definitions, **and every campaign bound to it** (`DELETE FROM omnix_rpg_campaigns ... IN (bindings)`) with their map instances | Acknowledgement plus the world's exact title (`confirmation_title`) | Exemption, admin (deletion). Deleting campaigns is a campaign write outside the pipeline; RQ-8.10 retention should own it |
| `POST /api/rpg/world-catalog/{entry_id}/install` | `rpg_world_sharing_routes.py` | World tables from the community catalog | Catalog entry | Exemption, import |
| `POST /api/rpg/worlds/{world_id}/adopt` | `rpg_world_sharing_routes.py` | A copy of a shared world | Source revision | Exemption, adoption |
| `POST /api/rpg/worlds/{world_id}/share` | `rpg_world_sharing_routes.py` | Publishes a world to GitHub; sharing records | None | Exemption, library and sharing |
| `PUT /api/rpg/world-sharing/github/token` | `rpg_world_sharing_routes.py` | The user's GitHub token | None | Exemption, admin (credentials) |
| `POST /api/rpg/world-sharing/github/device` | `rpg_world_sharing_routes.py` | A GitHub device sign-in flow | Flow id | Exemption, admin (credentials) |
| `POST /api/rpg/world-sharing/github/device/{flow_id}/poll` | `rpg_world_sharing_routes.py` | The GitHub token when the flow completes | Flow id | Exemption, admin (credentials) |
| `DELETE /api/rpg/world-sharing/github` | `rpg_world_sharing_routes.py` | Removes the GitHub token | None | Exemption, admin (credentials) |
| `POST /api/rpg/worlds/{world_id}/lore-review/{draft_id}/check` | `edge/api/feature_routes/rpg_lore_review_routes.py`, `session/lore_review.py` | The draft's consistency findings in the lore review queue | None | Exemption, world authoring (EV-0) |
| `POST /api/rpg/worlds/{world_id}/lore-review/{draft_id}/decision` | `edge/api/feature_routes/rpg_lore_review_routes.py`, `session/lore_review.py` | The draft's status, and an approval in the world's metadata for the next publication | The draft's status: a decided draft is a 409 | Exemption, world authoring (EV-0) |
| `POST /api/rpg/worlds/{world_id}/topics/{topic_id}/entities` | `edge/api/feature_routes/rpg_world_authoring_routes.py` (`add_world_entity`) | A new entity in the topic's draft | `expected_draft_revision`, `expected_content_hash` | Exemption, world authoring (EV-6) |

## Tools and diagnostics

| Entry point | Module | Writes | Concurrency | Turn kind or exemption |
|---|---|---|---|---|
| `POST /api/rpg/debug/event` | `rpg_debug_routes.py` | A log event only | None | Exemption, read-only (logging) |
| `POST /api/rpg/map-instances/{map_instance_id}/performance-profile` | `rpg_grid_performance_routes.py`, `world/grid_runtime_performance_service.py` | Nothing: profiles the grid runtime and counts map events | None | Exemption, read-only |
| `POST /api/rpg/map-editor/validate` | `rpg_map_editor_routes.py` | Nothing: validates the posted definition | None | Exemption, read-only |
| `POST /api/rpg/map-editor/apply` | `rpg_map_editor_routes.py`, `world/map_content_editor.py` | Nothing: applies operations to the posted definition and returns it | None | Exemption, read-only |
| `POST /api/rpg/map-editor/export` | `rpg_map_editor_routes.py` | Nothing: returns the posted definition as a file | None | Exemption, read-only |

## Compatibility router (`edge/api/compat_router.py`)

| Entry point | Module | Writes | Concurrency | Turn kind or exemption |
|---|---|---|---|---|
| `POST /api/rpg/session/get` | `edge/api/payloads/genesis_sessions.py`, `edge/api/payloads/sessions.py` | **Multi-action.** By `action`: `new_game` and `start_preset` create a campaign; `rename` and `delete` as their typed routes; `loadout_action`, `item_action`, `item_command`, `item_resolve`, `item_diagnostics` (with `record`), `item_maintenance` (without `dry_run`) and `item_scenario` (with `run`) change the campaign document by out-of-turn `save_session`; `continue`, `item_detail`, `ability_detail` and `item_objectives` read. The web client still calls it (`rpgSessionClient.ts`, `rpgItemApi`) | Loaded revision only | Split: creation actions exempt (campaign creation); the item and loadout actions become `structured_action` through the typed routes; the rest read-only. Retire the route when the client no longer uses it |
| `POST /api/rpg/session/list` | `edge/api/payloads/sessions.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/adventure/validate` | `edge/api/payloads/adventure.py` | Nothing: validates the posted setup | None | Exemption, read-only |
| `POST /api/rpg/adventure/preview` | `edge/api/payloads/adventure.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/adventure/inspect-world` | `edge/api/payloads/adventure.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/adventure/inspect-world-snapshot` | `edge/api/payloads/adventure.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/adventure/compare-world` | `edge/api/payloads/adventure.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/adventure/compare-entity` | `edge/api/payloads/adventure.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/adventure/simulate-step` | `edge/services/adventure_world_service.py` | Nothing persistent: simulates a step of the posted setup | None | Exemption, read-only |
| `POST /api/rpg/adventure/simulation-state` | `edge/services/adventure_world_service.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/inspect/timeline` | `edge/api/payloads/inspection.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/inspect/timeline_tick` | `edge/api/payloads/inspection.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/inspect/tick_diff` | `edge/api/payloads/inspection.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/inspect/npc_reasoning` | `edge/api/payloads/inspection.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/inspect/world_events` | `edge/api/payloads/inspection.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/player/state` | `edge/api/payloads/player.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/player/journal` | `edge/api/payloads/player.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/player/codex` | `edge/api/payloads/player.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/player/objectives` | `edge/api/payloads/player.py` | Nothing | None | Exemption, read-only |
| `POST /api/rpg/player/encounter` | `edge/api/payloads/player.py` | Nothing | None | Exemption, read-only |

## Hermes (`edge/hermes`)

| Entry point | Module | Writes | Concurrency | Turn kind or exemption |
|---|---|---|---|---|
| `POST /api/hermes/rpg/approved-flow` | `edge/hermes/approved_routes.py`, `canonical_submitter.py` | When enabled, submits an approved command as a turn through the turn route's steps (`submit_rpg_turn`, keyed by `submission_id`, RQ-1.6) | None of its own; the turn's saves | `structured_action` (Hermes command), through the pipeline with a submission id |
| `POST /api/hermes/rpg/sequence/execute-step` | `edge/hermes/sequence_approved_executor.py` | Submits one approved step through the canonical submitter, as approved-flow; writes the sequence state file | Loop guard; none for the campaign | `structured_action` (Hermes command) |
| `POST /api/hermes/rpg/sequence/review` | `edge/hermes/approved_routes.py`, `sequence_state.py` | The sequence state in a local JSON file (`resources_data_root()/hermes_rpg_sequences.json`), not the database | None | Exemption, admin (developer tooling); the file store is process-local state for RQ-8 to move or retire |
| `POST /api/hermes/rpg/sequence/plan` | `edge/hermes/sequence_planner_loop.py` | Nothing: model-planned sequence | None | Exemption, read-only |
| `POST /api/hermes/rpg/context-pack` | `edge/hermes/context_pack.py` | Nothing | None | Exemption, read-only |
| `POST /api/hermes/rpg/narrative-research` | `edge/hermes/narrative_research.py` | Nothing: bounded research over the campaign bible | None | Exemption, read-only |
| `POST /api/hermes/test` | `edge/hermes/api.py` | Nothing | None | Exemption, read-only |
| `POST /api/hermes/adapter/preview` | `edge/hermes/api.py` | Nothing | None | Exemption, read-only |
| `POST /api/hermes/rpg/context` | `edge/hermes/api.py` | Nothing | None | Exemption, read-only |
| `POST /api/hermes/rpg/suggestions` | `edge/hermes/api.py` | Nothing | None | Exemption, read-only |
| `POST /api/hermes/rpg/turn-readout` | `edge/hermes/api.py` | Nothing | None | Exemption, read-only |
| `POST /api/hermes/plan` | `edge/hermes/plan.py` | Nothing: a model plan, validated, `state_changed: false` | None | Exemption, read-only |
| `POST /api/hermes/approve` | `edge/hermes/api.py` | Nothing: always answers `mode: "blocked"` | None | Exemption, read-only |
| `POST /api/hermes/lookup` | `edge/hermes/api.py` | Nothing: `dry_run: true` | None | Exemption, read-only |

## Job kinds

| Job kind | Module | Writes | Concurrency | Turn kind or exemption |
|---|---|---|---|---|
| `rpg.turn` | `edge/api/turn_job.py` | The turn, through the turn route's steps (`submit_rpg_turn`, keyed `job:<id>`); a job with no campaign fails | Submission policy (`_rpg_submission_policy`), `submission_id`; campaign revision at commit | `player_text` (the job form of the turn route) |
| `rpg.narration` | `session/jobs/narration_job.py` | Nothing. Every job retires: one still in the queue completes as `retired`, with no narration and no campaign save (Q-1100) | None | Exemption, retired. A turn's prose is written by pipeline steps 8–10 (§4.1) |
| `rpg.scene_lore` | `genesis/forge/scene_lore_job.py`, `runtime_lore_store.enrich_scene_lore` | Model calls, then `omnix_rpg_campaign_bibles` (newcomers' dossiers, new canon revision) | Bible `expected_revision` under lock | Exemption, canon follow-up (§4.1 step 11); writes canon only |
| `rpg.report.last10` | `session/jobs/last10_report.py` | The job's own output (a report over recent turns) | None | Exemption, read-only |
| `rpg.campaign_genesis.generate` | `genesis/forge/async_coordinator.py` (background worker `rpg_campaign_genesis`) | Generated canon, then the campaign document by `sessions.save` (the session materialized from the World Forge), creation progress | Job id per campaign | Exemption, campaign creation (before the first turn) |
| `rpg.campaign_world.expand` | `genesis/forge/async_coordinator.py` | More generated canon after launch, then the campaign document by `sessions.save` and expansion progress: an out-of-turn save that can land while the player is playing | Job id per campaign; loaded revision | **Open.** Not campaign creation once the first turn has run. Proposal: its result becomes proposals folded in by the next turn, like narration side effects (§4.1); needs a decision in RQ-1 |
| `rpg.world.topic.generate` | `genesis/worlds/generation_worker.py` | World generation topic results | Run and job state | Exemption, world authoring |
| `rpg.world.profile.generate` | `genesis/worlds/generation_worker.py` | World genre profile | Profile revision | Exemption, world authoring |
| `rpg.world.map.materialize` | `genesis/worlds/progressive_materialization_worker.py` | New world revision with a materialized location map | Source world revision | Exemption, world authoring |
| `rpg.game_master` | `session/jobs/game_master_job.py` | Proposals in the proposal record, for the next turn to fold in through each kind's owning rule; never the campaign document | One job a committed revision | Exemption, off the turn: a proposal, not a change (EV-0, EV-11) |
| `rpg.director` | `session/jobs/director_job.py`, `session/director_drafts.py` (`write`), `narration/game_master/director_call.py` | A director's draft row: one structured model call writes the quest, deterministic code checks it, and it is stored ready or failed; never the campaign document | The draft's claim (a finish lands only on its own claim) | Exemption, off the turn: a draft of a proposal (director-quests.md) |
| `rpg.talk_lines` | `session/jobs/talk_lines_job.py` | The lines of a conversation the hero overheard (`omnix_rpg_talk_lines`), two model calls at most; never the campaign document (ambient-talk.md, 8) | One job a conversation (its key) | Exemption, off the turn: words for a conversation already committed |
| `rpg.lives_name` | `session/jobs/lives_names_job.py` | A `lives_name` proposal naming a world's newborn, two model calls at most (`omnix_rpg_lives_names`); never the campaign document (living-world.md, 4) | One job a birth (its key) | Exemption, off the turn: a proposal, not a change |
| `rpg.world_voices.describe` | `session/jobs/world_voices_job.py`, `session/world_voices.py` (`describe`) | One structured model call describes the world's queued speakers; their rows become described or failed; never the campaign document | The rows' claim (the job id) | Exemption, off the turn: presentation (designed-voices.md) |
| `rpg.world_voices.design` | `session/jobs/world_voices_job.py`, `session/world_voices.py` (`design`) | Voice Studio's design engine makes each described voice into the library and the castable list; the row is ready (the old voice unlisted) or failed | The rows' claim (the job id); waits for the engine swap | Exemption, off the turn: presentation (designed-voices.md) |

`rpg.new_game.create` is the type of a creation progress envelope (`genesis/creation_progress.py`), not a durable job.

## In-turn writers and paths with no entry point

- **Ambient ticks.** "wait" and "look" are pipeline turns whose world tick (§4.1 step 6) moves the clock, people's
  days and presence (RQ-2.7). The older ambient commands (`is_ambient_tick_command`: `__ambient_tick__` and the rest)
  have no caller outside the older turn path (`turn_action_resolution`, `turn_world_resolution`) and go with it
  (RQ-2.10).
- **Idle resume.** `session/idle_narration_delivery.py` (`apply_idle_tick`, `apply_idle_ticks`,
  `apply_resume_catchup`) loads and saves with `save_runtime_session` (lines 219, 280, 342), but no route, job or
  other module calls these functions today: idle catch-up is not reachable in production. `/continue` only loads. The
  `world_tick` turn for time away (§4.5) is therefore new behaviour, not a move of an existing path.
- **Out-of-turn saves inside the turn route.** `player_turn_execution` early returns (§3) and the narration-artifact
  writers (`semantic_response_projection.py`, `turn_bound_narration.py`) were the older turn path's; they were deleted
  with it (RQ-2.10).

## Counts

- 173 mutating routes: 42 play actions and campaign tools, 8 creation and binding, 84 world authoring, library and
  sharing, 5 tools, 20 compatibility, 14 Hermes; and 15 job kinds.
- Proposed turn kinds: `player_text` 1 route (+ `rpg.turn`); `structured_action` 9 routes (loadout, map actions,
  tactical move and attack, geometry patches, observe, lore discovery, Hermes approved flow and execute-step) plus the
  item and loadout actions of `/api/rpg/session/get`; `world_tick` 2 (`resume`, `spatial-ticks`; `continue` only loads); `system` none
  (the schema upcast has no route).
- Out-of-turn campaign document saves reachable from routes or jobs today: loadout, map actions, lore (three routes,
  projection save), rename, delete (SQL), the compatibility multi-action route, the local dialogue fixture,
  `rpg.campaign_genesis.generate` and `rpg.campaign_world.expand`.
