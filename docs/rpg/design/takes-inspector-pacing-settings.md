# Another take, the prompt inspector, pacing and a rule for settings

Status: **fifth draft, 2026-12-18, for the owner; forwarded review 1 and agent reviews 1 to 4 taken, the fourth
SATISFIED (section 8); checked against the code; building on the recommended answer to Q-553 to Q-568
(owner, 2026-12-18: "go with recommended on any decision").** The owner asked for it on
2026-12-18 ("write a plan for all of these") after comparing Omnix's RPG with Open Game Master
(github.com/Lebbitheplow/open-game-master, an AI game master for 5e tabletop play), which has four things worth
taking: a narration reroll, a context inspector, a stall nudge, and a written rule for adding settings. Each is small,
and none changes how the rules decide what happens.

**The rule every plan keeps holds here too: code decides what happens, and the model never does.** A second take
rewrites the words of a turn that has already been decided, and changes nothing that a later turn reads as state.
The inspector only shows what was sent. Pacing decides *when* the game master is asked, and what it may not propose.
The settings rule governs the controls, not what they do.

Question numbers: Q-553 to Q-568. play-screen-look.md holds Q-569 onward and is still being drafted, so read
the next free number there.

## 0. What the engine has today

- **A turn's words live in one of two places**, depending on when the turn was narrated
  (`session/turn/narration_timing.py:1-7`).
  - **Narrated after the commit** (a turn the play screen follows on its stream): the turn commits with no words, and
    the narrative engine then writes them on a thread (`edge/api/turn_pipeline.py:556-589`). Its response goes only
    into `omnix_rpg_narrative_responses` (`session/committed_narration.py:143-146`). The document's recent
    interaction row keeps no `narrative_response_id`, and readers fill it from that table by
    `get_for_turn`: `narration_timing.with_narrations` (`:36-56`) and `scene_telling._visible` (`:40-55`).
  - **Narrated with the commit** (every turn submitted without the stream, such as Hermes, jobs and tools, and turns
    whose words are already written, such as a person's line or the game's own lines): the words are committed in the
    campaign document, as `runtime_state.recent_interactions[]`'s `visible_response`, `narration` and
    `canonical_narrative_response`, through `InteractionPresented`
    (`session/interaction_stages.py:48-91`, `narrative_engine/consumer_publish.py:55-69`).
  `omnix_rpg_turn_narrations` (migration 0181) holds only `runtime_state.narration_artifacts`, written by the
  `rpg.narration` job's other kinds (`session/narration_jobs.py:142-148`). It holds no player turn's words.
- **The canonical response is bound to its table at every step.**
  - The narrative engine plans, writes, validates and repairs. It falls back to fixed prose unless
    `llm_prose_required` is set, and saves unless `defer_repository_save` is set (`narrative_engine/service.py:71-101`).
    Its default response id is `narrative:{campaign}:{turn}:{revision}` (`:246-248`), and it stores the request's
    identity hash (`idempotent_service.py:36`, `:203`).
  - The table allows one response per turn: `UNIQUE (workspace_id, campaign_id, turn_id)`
    (`apps/rpg/migrations/0020_rpg_narrative_responses.sql`), with a conflict for a second hash
    (`narration/persistence/rpg_narrative_response_repository.py:27-62`).
  - Delivery saves a response not yet persisted (`narration/narrative_delivery.py:156-160`). Delivery cursors (0022)
    and retirement records (0023) have foreign keys on its `response_id`. Certification ties the visible projection,
    the session's latest interaction, the bundle and the hash to the canonical response, and writes a retirement
    record (`narrative_engine/production_path.py:119-205`). The delivery routes look responses up there by id.
  - The publisher guard counts and rejects any publisher not named canonical (`narrative_engine/publisher_guard.py:53-76`;
    `publish_canonical_bundle`, `:102-115`), and certification needs that count at zero (`production_path.py:131-134`).
  - Replay of a resubmitted turn loads the first telling and checks its id and hash
    (`narration/narrative_replay.py:50-61`).
  - The presentation request (`TurnPresentationRequest`, `narrative_engine/contracts.py:63`) is built in memory from
    the committed turn's result (`session/narrative_engine_bridge.py:327-405`, `:802-870`) and is not stored. The
    response keeps its blocks and evidence ids (`contracts.py:202-215`).
- **Narration's one side effect today is `heard_of`.** The lore entries a response named that the hero did not know
  become `heard_of` proposals (`narration/lore_links.py:280-294`), proposed in `_linked`
  (`edge/api/turn_pipeline.py:531`, `:540`) before `narration.final` is sent, and folded by
  `rules/hero_knowledge:heard_of` (`session/turn/proposals.py:30-31`). The next turn folds every unconsumed proposal
  of an earlier turn whose narration is final, and records the set on its turn row (roadmap §4.1).
- **The narration style** (Brief, Vivid, Immersive) is the play screen's, not stored in the campaign
  (`narration/narration_style.py:1-6`; storytelling.md, section 2).
- **Rewind** writes a new revision (rewind.md). Compaction, for a campaign past 5,000 revisions
  (`declarations.py:65-66`), deletes turns at or below its base revision, and canonical responses whose `revision` is
  at or below it (`:127-130`). **A bug that already exists:** every canonical response is stored at revision 1,
  because nothing sets `presentation_revision` (`narrative_engine/service.py:242-245` is its only reader). So
  compaction deletes every response of the campaign, recent turns' words included. Step 5 fixes it first (section
  1.2).
- **Evidence is not in the request.** `generate` retrieves its evidence from the service's `evidence_broker`
  (`service.py:72-74`, `_retrieve_grants`, `:142-225`). The bridge builds that broker from the grounding packet
  (`narrative_engine_bridge._generate`, `:467-480`), which is made from the committed turn's in-memory result
  (`genesis/forge/turn_grounding.py`, `runtime_evidence(result)`) with the lore and campaign bible at narration time.
  None of it is stored. The bridge also applies the play screen's style to the profile before the request is made
  (`:170-182`).
- **The fixed fallback is published even when model prose is required.** With `llm_prose_required`,
  `write_validate_repair` still publishes the validated fallback when the writer raises, and when validation fails
  after repair and revision, marking it `provider_required_fallback` (`narrative_engine/validation.py:684-697`,
  `:711-736`). It raises only for a writer that returns another source without raising (`:700-703`).
- **Model calls are counted, not recorded.** `CountedProvider` counts `chat` and `chat_completion`
  (`foundation/model_calls.py:83-104`) inside a turn's count, a context variable that exists only within a turn. The
  narrative writer counts its own (`narrative_engine/writer.py:409`, `narration/narrative_provider.py:369`). RPG
  acquires providers at these places:
  - `foundation/provider_access.py` (`routed_provider`, counted or not, and `get_provider`, used by
    `narration/runtime_narration_fallback.py:165`, `:196`);
  - the narrator's environment-configured provider (`narration/narrative_provider.py:551-560`);
  - the World Forge's profile provider (`genesis/worlds/providers/profile.py:405`) and its routing
    (`genesis/worlds/generation_routing.py:228`);
  - the authoring modules' direct `app.providers.service.get_provider`: `person_profile_authoring.py:147`,
    `population_authoring.py:73`, `item_description_authoring.py:98`, `main_story_drafting.py:94`,
    `map_atlas_authoring.py:145`, `map_interior_authoring.py:188`, `:214`, `progression_authoring.py:148`,
    `hero_family_proposal.py:113`, `creature_portrait_authoring.py:123` (all in `genesis/worlds/`), some of which run
    in play from the game master's jobs (`session/jobs/game_master_job.py:225-333`);
  - the world's voices (`session/world_voices.py:183`);
  - the Hermes sidecar, a separate process with its own model calls (`edge/hermes/plan_request.py:26`,
    `narration/response_generation/production_pipeline.py:133`).
  `foundation/debug_logging.py` writes opt-in JSONL events and keeps no prompt or reply. Prompts are versioned
  templates (`app.prompts.prompt_template`, e.g. `rpg.game_master.direction` v8) built from labelled parts.
- **The game master already has a stall.** `rules/direction.py` keeps the turn of the last *meaningful* event
  (`DirectionTracked`; `meaningful`, `:68-85`), and `stall` is the hero's turns since (`:102-104`). The direction
  call fires at every eighth (`STALL_TURNS = 8`, `:49`; `narration/game_master/direction_call.py:75`) with a free-text
  `WHY_NOW`. `tracked` runs in `_knowledge`, which is skipped for refused turns and `_NOTHING_DONE_IN_THE_WORLD`
  mechanics (`session/turn/run.py:61-62`, `:357-358`), so those turns emit nothing for the stall. The reducer keeps
  the larger `last_event_turn` (`reducer.py:2160-2172`). `allows` (`direction.py:112`) reads the simulation, which
  does not hold the turn count, and is called for each proposal by its fold owner at the next turn's load. A
  direction's `given_turn` is the turn count + 1 when given (`:241-258`).
- **Settings.** `rules/settings.py` holds 34 settings in six groups (survival 6, time 1, danger 4, economy 5, world
  11, party 7). A change is refused whole when any setting in it is easier in a hardcore campaign, or turns off one of
  `_NEVER_SPARED` there (going without, food days, water days, camp encounters, companion deaths; `:351-361`, `:406`).
  Travellers, Situations and Game master specials are in the world group (`:144-152`), and the danger group is road,
  camp, others' fights and damage taken (`:84-95`).

What is missing for the player and for us:

1. A turn whose words fell flat can only be kept or undone. Undoing it also undoes what happened.
2. When a model gate fails, nobody can see what the model was sent without rerunning it with ad-hoc logging.
3. The stall counts every turn. Eight turns of a good conversation (`KnowledgeShared`, `DialogueExchanged`,
   `RelationshipChanged` are not meaningful events) trigger a call that may drop a complication into the middle of
   it. After a hard fight, nothing stops the next trouble arriving at once.
4. Each plan adds settings by its own judgement. The panel has grown to 34 rows, using five vocabularies for the
   same kind of scale.

## 1. Another take (narration reroll)

### 1.1 What the player experiences

Under the latest turn's narration, once it has finished, an **Another take** button. Pressing it rewrites the same
moment: the same outcome, the same rolls, the same numbers, the same people, in other words. A small chooser keeps
the takes ("1 · 2 · 3"), and the one the player leaves showing is the turn's narration from then on, on the play
screen, in the story so far and in the narrator's memory of the scene. A take can be asked for at another narration
style ("Another take: Brief / Vivid / Immersive", the current one first); the play screen's own style does not
change. Once the player acts again, the turn's takes are fixed and the button moves to the new turn. A turn whose
words were committed with it (a person's line, the game's own line) has no button.

### 1.2 Rules

- **Only turns narrated after the commit.** A take is offered only for a turn whose recent interaction row in the
  stored document has no `narrative_response_id`: exactly the rows `with_narrations` fills from the response table.
  The words of every other turn are in the campaign document, and changing them would be a new revision. Those turns
  are refused ("this turn's words are part of the record").
- **Words only, never state** (Q-555). The first telling makes the turn's proposals, and no take adds, removes or
  replaces one. `propose_heard_of` runs for the first telling alone, and on a replay of a resubmitted turn too, never
  for a take. A take may link only the lore entries the first telling linked. That set is known only while the first
  telling is written (`with_links` reads the writer's marks, `lore_links.py:265-268`), so `_linked`
  (`edge/api/turn_pipeline.py:531`) stores the entry ids with the turn's stored request, and the next commit copies
  them onto the choice row, which outlives the request. Any other entry a take names is shown as plain text and never
  proposed, so a take cannot teach the hero what the first telling did not. An entry the first telling named and a
  take leaves out stays heard of. The next turn folds exactly the first telling's set whatever is chosen, so replay
  stays deterministic.
  - **On a replay with a chosen take**, `_linked` would otherwise run on the swapped words, and `spans` links any
    entry name it finds, marked or not (`lore_links.py:214-242`). It has two callers: `_respond`
    (`edge/api/turn_pipeline.py:499`), for a result without `narration_after_commit`, which is how a stream turn
    resubmitted without the stream replays (the flag is set only under the context variable,
    `interaction_stages.py:55`), and `_narrate_after_commit` (`:579`). `_linked` receives only the visible response,
    so both callers pass it the stored set (from the choice row, or the request row before the next commit) when the
    result carries a chosen take. It then proposes that set and links the shown words only against it, never reading
    entries from the take's text.
- **Only the latest turn, once its narration is final.** A take can be asked for when the first telling's narration
  is final (`narration.final` sent, nothing deferred pending), the campaign's head revision is still the turn's, and
  no submission of the campaign is queued or running. Anything else is refused with a reason.
- **What is stored with the first telling.** When the after-commit narration writes the first telling of a turn, it
  stores, in the takes request table:
  - the turn's `TurnPresentationRequest` **exactly as it was sent**, styled profile included, through its `as_dict`
    (it round-trips to the same `stable_hash`);
  - beside it, the bridge's **unstyled default profile** (`default_profile`, before `styled_profile` was applied,
    `narrative_engine_bridge.py:168-182`, `:863`), so a take can be styled Brief, Vivid or Immersive from the mode's
    own default. Brief and Immersive change the profile (`narration_style.py:54-62`), so the default cannot be
    recovered from the request;
  - the **evidence the first telling was given**: the records of the grant set `_retrieve_grants` built
    (`service.py:142-225`), as `grants.all_records()` (`evidence.py:60`), with their own hash;
  - the entry ids `_linked` linked (above).

  **How they reach the store.** Today `canonicalize_resolved_turn_result` returns only the result, and `_publish`
  drops `generated.request` and `generated.grants` (`narrative_engine_bridge.py:257-309`, `:872-878`). Step 5 carries
  the request, the default profile and the records out of the bridge to the after-commit narration, which stores
  them. `serialization.py` has only `canonical_response_from_dict`, so step 5 also writes `from_dict` for
  `TurnPresentationRequest` and `EvidenceRecord`.

  A take is written from these alone. It is refused when `_request_identity_hash` of the stored request, as sent,
  differs from the one the first response stored (`idempotent_service.py:36-45`, `:203`), or when the evidence's hash
  differs from the stored one. Only then is `presentation_profile` replaced, with the default profile styled as the
  player asked. The narration thread inserts the row with the campaign row locked `FOR SHARE`, and only while the
  campaign's head revision is the turn's, so a narration finishing after the next commit stores nothing. The next
  commit deletes every request row of the campaign, so at most one exists.
- **A take's own path.** The generation is reused, and the canonical save, delivery and retirement are not.
  1. The package's `NarrativeEngineService` (the idempotent subclass, `narrative_engine/__init__.py:43`, whose
     `_assemble` adds `repair_canonical_dialogue_response` and the identity hash; not the base class in `service.py`)
     is built with `EvidenceBroker([InMemoryEvidenceSource(stored records)])` (`evidence.py:86-92`). The evidence
     limit travels inside the stored request (`request.metadata`, read at `service.py:137`). Retrieving again from
     those records, with the same query and limit, gives back the same player, narrator and speaker grants, so the
     planner and validator see exactly the first telling's evidence (a gate checks it). `generate` runs with
     `defer_repository_save` set, so it never reaches the idempotent replay or its identity conflict
     (`idempotent_service.py:207-213`), `response_id` set to `take:{campaign}:{turn}:{n}`, `llm_prose_required` set,
     and the profile styled as the player asked.
  2. **The take path refuses fallback prose itself**, since `llm_prose_required` does not (section 0). The take
     fails when `writer_result.fallback_used` is true, when the writer's raw metadata holds
     `provider_required_fallback`, or when the generation's source is not `structured_provider`.
  3. `certify_narrative_persistence_and_delivery` (`narrative_engine/certification.py:108`, pure) runs on the take
     alone, and must pass.
  4. `publish_canonical_bundle` publishes it through the guard under the canonical publisher, with its own id and
     hash. The alternate-publisher count stays zero.
  5. The take store saves it, and the take's own stream sends the whole take in `take.final` (section 1.3). No
     delivery cursor is opened and no retirement record is written, since both key on the canonical table.

  The canonical response, its delivery, its certification and its retirement record are never touched.
- **One reader of the words.** `chosen_response(campaign, turn)` returns the chosen take's response, else the
  canonical one. It replaces `get_for_turn` in `with_narrations` and in `scene_telling._visible`, which is how the
  play screen's story and the narrator's story so far read a turn's words.
  - **Replay** of a resubmitted after-commit turn does not take `narrative_replay.py`'s path. Its foreground record
    was built at the commit, before narration, so it carries no canonical reference (`interaction_stages.py:50-55`,
    `foreground_turn_record.py:43`). The resubmission goes `narrate_committed_turn` → `present_authoritative_turn` →
    the idempotent `generate`'s replay of the stored response (`idempotent_service.py:215-217`). The swap goes at the
    end of `narrate_committed_turn`, **after** `enforce_production_narrative_result` (`committed_narration.py:99-116`).
    It replaces, from the chosen take's consumer bundle: `visible_response`, `narration`, `final_narration`,
    `summary`, `npc`, `dialogue_blocks`, `narrative_projections`, and the same fields in the nested result. Step 5
    first checks whether that replay succeeds today: its request is rebuilt from the compact record, and the identity
    check (`idempotent_service.py:106-117`) may refuse it. If it does, that is fixed before takes are built on it.
  - **The delivery routes** stay on the canonical response. They resume the first telling's stream, which is finished
    before any take exists.
  - **Calls left on the canonical table.** Besides `chosen_response`, these may keep calling `get_for_turn`, `get` or
    `list_campaign`:
    - the idempotent `generate` (`idempotent_service.py:215`, `:222`);
    - the response repository's own save (`rpg_narrative_response_repository.py:57`) and its wrappers
      (`narration/narrative_repository.py:63-84`);
    - `narrative_replay.py`;
    - the delivery routes (`rpg_narrative_delivery_routes.py`);
    - campaign transfer's `list_campaign` (`session/persistence/campaign_transfer.py:60`).

    A test checks that nothing else calls them.
  - **Export.** Campaign transfer reads every response through `list_campaign`
    (`session/persistence/campaign_transfer.py:60`, `:84`, `:206`). An export carries the first telling as the turn's
    response, plus the turn's choice and chosen take, and an import restores both, so the words read the same after a
    move (Q-553).
  - **The web.** The live story is the turn UI store (`web/src/features/rpg/rpgTurnUiStore.ts:467-500`) as well as
    the session's recent interactions (`rpgStoryState.ts:190`). A choice replaces the turn's entry in both.
  - **Audio** needs nothing built: the play screen's voices are cached by sentence text
    (`web/src/features/rpg/rpgVoices.ts:1-6`), so new words are spoken as new sentences. Step 5 confirms this.
- **Reservation, lease and the check at the finish** (Q-553).
  - **Reserving.** A request reserves the turn's next take number with a row (`writing`, its lease 2 minutes on by the
    database's clock). It is refused when 5 numbers are already used, or when another take of the turn is `writing`
    within its lease. The first telling and every ready, writing, late and failed take count toward the 5, since each
    spent a call. A `writing` row past its lease becomes `failed` at the next request, so a crash never blocks the
    turn.
  - **Finishing.** When the model answers, one transaction checks again: head revision, no queued or running
    submission, choice not fixed. If all hold, the take becomes `ready`. If not, it becomes `late` and can never be
    chosen. A failure makes it `failed`. A finish that finds its row gone (the next commit deleted it) stores nothing
    and sends `take.refused`.
  - **Nothing else moves.** No outcome touches the chosen take or any proposal.
- **The choice.** A `PUT` inserts the choice row, or updates it with `ON CONFLICT … DO UPDATE … WHERE fixed_at IS
  NULL`, so a fixed row never changes. It is refused when the take is not `ready`, or
  while a submission of the campaign is queued or running, because a running turn reads the story so far before its
  commit.
- **Fixing the choice at the next commit.** The next turn's commit **upserts** a fixed choice row for the turn that
  holds the campaign's request row, which is always an after-commit turn. It keeps a take already chosen and only sets
  `fixed_at`, or inserts take 1 where the player never chose, and copies the request row's `linked_entry_ids` onto
  it. It does so inside `commit_turn`'s unit of work under the campaign row lock
  (`foundation/persistence/rpg_repository.py:460`). In the same unit it deletes every request row of the campaign
  and the takes that were not chosen. With no request row (a turn narrated with its commit, or one
  whose narration had not finished), there is nothing to fix. A late `PUT` then finds a fixed row, or no takeable
  turn, and is refused, so no unfixed row is ever made for an older turn. A separate table written in the commit's
  unit of work is not a campaign save, so AL018 holds.
- **Budget** (Q-556). A take counts against the player's hourly model budget. There are two counts, both by campaign
  owner over a time window (`rpg_repository.py:699-713`), and takes join both:
  - `require_turn_budget` counts turns, and becomes turns plus takes (`session/turn_budget.py:67-75`);
  - the game master routes count turns plus questions, and become turns plus questions plus takes
    (`rpg_game_master_routes.py:33-41`).

  Take rows are deleted at the next commit, so they cannot be what is counted. Each reserved take number also writes
  a usage row (`omnix_rpg_narration_take_usage`: owner, campaign, `created_at`) that the commit never deletes. Both
  counts read those rows, and rows older than the budget's window are pruned. The take request checks the first.
- **Hardcore.** Allowed, since a take decides nothing (Q-555).
- **Rewind.** A rewound turn keeps its chosen take, and its history shows those words (the interactions section
  survives rewind, `reducer.py:2248-2260`). The choice is never a revision.
- **Compaction, fixed first.** Before any take is built, compaction's delete of canonical responses is keyed by the
  turn's `resulting_revision`, not by the response's own `revision`, which is always 1 (section 0). A response's
  `turn_id` is the interaction id (migration 0020), so the delete joins `omnix_rpg_turns.interaction_id =
  responses.turn_id` for the turns being deleted, not the turn row's own id. That fixes a bug that exists today. The
  three take tables' `turn_id`, like the API's `{turn_id}`, is that same interaction id. They carry the turn's
  resulting revision in their `revision` column and are deleted the same way (`declarations.py:120-135` gains three
  deletes). Usage rows are not compacted; they are pruned by age.

### 1.3 State and storage

Nothing in the campaign document changes, and the document version stays the same. Four tables (one migration,
row-level security like every workspace table); `turn_id` in each is the interaction id, as in the response table:

- `omnix_rpg_narration_takes`: `workspace_id`, `campaign_id`, `turn_id`, `revision`, `owner_id`, `take` (2..5),
  `status` (`writing`, `ready`, `late`, `failed`), `lease_until`, `style`, `response_jsonb` (null until ready),
  `content_hash`, `created_at`, `finished_at`. Primary key `(workspace_id, campaign_id, turn_id, take)`, the
  reservation's final safeguard. A `ready` row never changes. The next commit keeps only the chosen row.
- `omnix_rpg_narration_take_requests`: `(workspace_id, campaign_id, turn_id)`, `revision`, `request_jsonb` (as
  sent), `default_profile_jsonb` (unstyled), `identity_hash`, `evidence_jsonb`, `evidence_hash`,
  `linked_entry_ids`. At most one row per campaign, deleted at the next commit.
- `omnix_rpg_narration_choice`: `(workspace_id, campaign_id, turn_id)` → `take`, `revision`, `linked_entry_ids`,
  `fixed_at`. No row means the first telling, and is possible only before the next commit.
- `omnix_rpg_narration_take_usage`: `id` (identity), `workspace_id`, `owner_id`, `campaign_id`, `created_at`. One
  row per reserved take number, for the budget; pruned by age.

`revision` in the first three is the turn's resulting revision.

**A take has its own stream.** The turn stream is keyed by submission, and `narration.final` is terminal: it closes
the stream, and later events are dropped (`foundation/turn_stream.py:22`, `:61-62`). A take is asked for only after
that, so it publishes under its own submission id, `take:{turn_id}:{n}` (`stream_key(session_id, that id)`):
`take.started`, then `take.final` (the whole take) or `take.refused`, both added to `TERMINAL`. API: `POST
/api/rpg/sessions/{id}/turns/{turn_id}/takes` (body: `style` or nothing) returns the reserved number and that
submission id, which the client follows on the existing
`/api/rpg/sessions/{id}/submissions/{submission_id}/stream` route (`rpg_session_routes.py:738-771`); `PUT
.../takes/choice` (body: `take`); `GET .../takes`.

### 1.4 Gates

- **Unit:**
  - a take of the stored request keeping every claim, roll and number, its certification passing;
  - **a take's evidence ids equal to the first telling's**;
  - an identity hash mismatch and an evidence hash mismatch each refused;
  - a take styled Vivid from a first telling written at Brief using the mode's own default profile, and a first
    telling at Brief and at Immersive each passing the identity check;
  - a take naming an entry the first telling did not link, shown unlinked and not proposed; no `heard_of` from a
    take; a replay of a resubmitted turn with a chosen take proposing exactly the stored set, both on the stream and
    resubmitted without it (`_respond`'s `_linked`);
  - `take.final` delivered on the take's own stream after the turn's stream has closed;
  - refusals: a turn narrated with its commit, a moved revision, a queued or running submission, an unfinished first
    telling, a sixth number, a second writing take, an unreachable model;
  - **the take failed, never published, in each of the three fallback cases**: the writer raising, validation failing
    after repair and revision (`provider_required_fallback`), and a writer returning another source;
  - the canonical response, its delivery and its retirement record unchanged by any take;
  - `late` never choosable; an expired lease turned `failed`;
  - the play screen's style unchanged by a take's;
  - the replay swap after certification, with each named field taken from the chosen take;
  - no caller of `get_for_turn`, `get` or `list_campaign` outside the listed ones (the test lists them);
  - an export and an import keeping the choice and the chosen take.
- **Concurrency, PostgreSQL (scratch):**
  - a take requested while the first telling is still being written;
  - a take finishing after the next turn committed, its row gone, storing nothing and sending `take.refused`;
  - a take finishing after a submission was queued, left `late`;
  - two requests racing for the last number, one refused by the key;
  - a choice racing the next turn's commit, the loser refused;
  - a turn never chosen: the next commit writing its fixed row at take 1, and a late `PUT` refused;
  - a first telling whose narration finishes after the next commit storing no request row;
  - takes still counted in the hour's budget after the next commit deleted their rows;
  - a crashed `writing` row expiring;
  - a failed take leaving the chosen take and the proposal set untouched;
  - the next turn folding the first telling's set whatever was chosen, and its row recording it;
  - the stored request and the unchosen takes deleted at the next commit;
  - compaction keyed by the turn's resulting revision: a compacted campaign keeping its recent turns' responses (the
    bug fixed), and deleting takes, choices and requests with their turns.
- **Playthrough:** a stream turn and two more takes, the second chosen, the next turn's story so far holding its words;
  a resubmitted turn replayed showing the chosen take; Undo after a take restoring the turn before; a rewound turn's
  history showing its chosen take; a person's line with no button.
- **The published-world golden:** unchanged (it makes no takes).
- **Model gate:** narration at three styles over the same twenty committed stream turns. Every take passes the claim
  check and certification, and the takes differ in their words (a measured share, not a model's judgement).
- **Web:** the button only on eligible turns once final, the chooser, the style menu, refusals shown in words, a
  choice replacing the turn's entry in both the turn UI store and the recent interactions.

## 2. The prompt inspector

### 2.1 What it is for

To answer, for any turn: what each model call was sent, what it answered, what the code made of the answer, and how
long it took. It serves two readers: **us**, when a model gate fails or a turn reads wrong, and **the gates
themselves**, which can then check every prompt for leaks (section 2.4). The gates' records come first, and they never
depend on the operator's switch.

### 2.2 Rules

- **One wrapper, at every acquisition.** `CountedProvider` becomes `ModelBoundary`, which counts and records, and
  `foundation/provider_access.py` gains `provider_for(provider_id=None, *, counted=True)`, the one way RPG acquires a
  provider. Every site in section 0 moves onto it: `routed_provider`, `get_provider`, the narrator's environment
  provider, the World Forge's profile provider and routing, the ten authoring call sites, and the world's voices. The
  narrator's uncounted provider is still recorded. The narrative writer's own counting stays, and its calls are
  recorded by the wrapper beneath it.
- **The Hermes sidecar** makes its model calls in its own process. `provider_access` gains `hermes_client(...)`, the
  one place a `HermesSidecarClient` is made, wrapped so that RPG records what it sends the sidecar (kind `hermes`).
  The two sites (`edge/hermes/plan_request.py:26`, `narration/response_generation/production_pipeline.py:133`) move
  onto it. The sidecar's own prompts are out of scope (section 7), and the leak checks say so.
- **Image providers** (`narration/visual`) send image prompts, not chat. They are out of this plan, listed in
  section 7.
- **A lint rule, AL023: acquisitions, not imports.** It checks the syntax tree, not the text (a regex would flag the
  error message at `llm_app_gateway.py:340`), for calls that acquire a provider in `src/app/apps/rpg` outside
  `provider_access.py`: `get_provider(`, `get_routed_provider(`, `get_runtime_provider(`, `registry.get_provider(`,
  `provider_factory(` (the alias the narrator uses, `narrative_provider.py:534`, `:554`) and `HermesSidecarClient(`.
  It also refuses any name bound to `registry.get_provider` or `service.get_provider` by import or assignment, so an
  alias cannot slip by. Type and helper imports from `app.providers` stay allowed: `ChatMessage`, `ProviderError`,
  `StructuredOutputGateway`, `llm_admission`, `catalog.provider_id_of` and the rest.
- **What the coverage rests on.** The gate's counter sits on the wrapper, so it cannot see a call that skips the
  wrapper. Coverage of every call therefore rests on AL023 keeping every acquisition in `provider_access`, and the
  plan claims no more than that.
- **Streaming.** A streamed call (`chat_completion(stream=True)`, `llm_app_gateway.py:235`) records stage 1 when it
  starts, and stage 2 when its iterator ends, raises or is closed. The reply is joined from the chunks the caller read.
- **The request as RPG hands it to the provider service.** A record holds the call's `messages` as passed, and every
  keyword that affects the model: model, temperature, top-p, maximum tokens, stop, response format or schema, tools,
  and the provider and route. These are recorded from an allowlist. Any other keyword is recorded by name alone, so a
  new one shows up without its value. Credentials, headers, keys and client objects are never recorded. This is the
  **application request**, labelled so. A provider's own transformation of it (a CLI provider folding the system
  message into its prompt, a hosted API's body) is the provider service's, outside RPG, and step 1 lists which
  providers transform.
- **Parts explain the request, and do not stand in for it.** A prompt built from parts carries them beside the
  request (`WHY_NOW`, `CONTEXT`, `WORLD`, `DIRECTIONS`, the chronicle digest, the narrator's beats and evidence, the
  intent's grammar candidates), through one helper, `assemble(template, parts)`, which returns the messages and their
  parts. A test checks, for every RPG prompt template, that the recorded request's messages are byte for byte those
  `assemble` returned, and that the parts join to them. A call site with no parts records `whole`, and step 1 lists
  those sites.
- **Three stages of a record.** (1) The request and its metadata, before the call. (2) The provider's result, the raw
  reply or the provider's error, with latency and tokens where reported. (3) The outcome, attached by the code that
  owns the answer when it finishes with it, through a context the wrapper opens (`attach_outcome`): `accepted`,
  `malformed` (the parser refused it), `refused` (a rule refused it, with the reason), `repaired`, `fallback`. A
  record without stage 3 shows `outcome unknown`.
- **Off the turn's path, and never its authority.** A record is enqueued once, when stage 3 is attached, or when the
  context the wrapper opened closes without one (then `outcome unknown`), so each record is written whole in one
  insert and never updated. In play the wrapper hands that finished record to a bounded in-process queue, drained by
  a writer thread into its own table, and never writes on the caller's thread. A full queue drops the record (logged
  and counted), and a failure to write is logged and dropped, never a turn's error.
  Timestamps are the database's (`now()` at the insert), so the turn path reads no clock (AL013). Nothing reads a
  record to decide anything in play.
- **In a gate, recording is required.** The gate harness opens `recording_required()`, a counter on the wrapper
  itself, which counts every call through it inside or outside a turn, World Forge and job calls included. At the end
  of a run, the records must equal that count, or the gate fails.
- **Who sees it** (Q-558). It shows exactly what was sent, and what the game master is sent includes what the player
  must not know yet (open beats, quests not offered, the palette). So it is **off by default**, switched on per
  workspace by its operator (an admin setting, not a campaign setting), and never shown in ordinary play, never in
  an export, never sent to a model. Where it is on, the play screen's More menu gains **Prompts**, the last turns'
  calls listed by kind, each opening to its request, parts, reply and outcome. **Every view is audited**: who, when,
  which campaign and turn. Step 4 uses Omnix's existing audit trail if one fits, else a table of its own. Switching
  it on records from then on and never recovers earlier calls: nothing is recorded while it is off.
- **Bounds** (Q-559), whichever is reached first: the last 30 of a campaign's turns, with their off-turn calls (the
  game master's direction, area, story and arc jobs, each tied to the turn it followed); 7 days; 256 KB a record (a
  longer part is cut with a marker saying how much). **The insert enforces them**: it deletes the campaign's records
  past either bound in the same transaction, by the database's clock, so a delayed or failed job cannot leave records
  kept forever. A daily job only sweeps campaigns no longer played, and a workspace cap of 10,000 records holds
  whatever else happens. Compaction deletes records with their turns.

### 2.3 State and storage

- **Gate files, first.** The model-gate scripts (intent, narration, latency, the game master's evals) and the
  playthrough suite gain `--prompts DIR`, writing each case's records as JSON beside its result, **whole, never cut**,
  so a failing case opens to what was sent. This needs no table and no switch.
- **In play:** `omnix_rpg_model_call_records` (a new migration, row-level security): `id` (a database identity
  column, the primary key, since records are written from several processes, job workers included), `workspace_id`,
  `campaign_id` and `turn_id` (both nullable: a World Forge call from a game master's job has a campaign and no turn,
  and one outside play has neither), `revision`, `kind`, `prompt_id`, `prompt_version`, `request_jsonb`,
  `parts_jsonb`, `result_jsonb`, `outcome_jsonb`, `route`, `latency_ms`, `tokens_in`, `tokens_out`, `created_at`,
  indexed on `(workspace_id, campaign_id, turn_id, id)`. It is not campaign state and is not in the document, a
  revision, an export or an import.
- API (operator only, audited): `GET /api/rpg/sessions/{id}/turns/{turn_id}/model-calls`.

### 2.4 Leak checks the records make possible (Q-560)

"A speaker's secrets are never sent to the model" is held today by the code that builds each prompt
(`rules/secrets.for_the_model`, `rules/contracts.secrets_held`, the profile writer's filters). The records let the
gates check it from outside the builders, in two ways. Neither is a proof.

- **Canaries, the main check.** In a separate run of the playthrough suite and the model gates (never the golden,
  since the canaries change world text and so shift secret and claim checks), a fixture transform appends a unique
  token (`⟦canary:<8 hex>⟧`) to every protected field. The fields are named here, not inferred:
  - every field in `rules/secrets.SECRET_FIELDS` (`secrets`, `secret`, `hidden_truth`, `hidden_truths`,
    `rules/secrets.py:28`) on a thing of the world, **string values only**: `secret` is also a boolean flag
    (`rules/quest/leads.py:65`, `genesis/worlds/item_description_authoring.py:138`), which the transform leaves alone;
  - the summary of a goal marked `hidden` (`direction_call.py:98` keeps them out of the palette);
  - a creed's `secret` (`rules/belief/world.py:278-279`).

  Not canaried: the author's notes the game master's guide reads. They are sent by design, with only the sentences
  that repeat a secret removed (`direction_call.py:136-141`), and their secrets are covered by `SECRET_FIELDS`.
  **Declared exemption:** the director's call sends an author's chosen secret by design (Q-39,
  `narration/game_master/director_call.py:150-152`), so a canary found in that call's request, in that part, is
  expected and reported, never a failure. The exemption is one entry in the scan's table, with its reason. A test fails
  when `SECRET_FIELDS` gains a field this list lacks. Every recorded request is scanned for every canary
  **before any cut**. A canary in any request fails the gate and names the call, the part and the field. A token
  survives only when copied whole, so this catches the leaks that matter most: a protected field placed in a prompt.
- **Text matching, a second detector.** Each protected field's text, normalised, is also matched against every
  request (at least 12 characters, to keep false hits down). It catches a secret copied without its canary, and
  misses short secrets and paraphrases, so it reports and never stands as the guarantee.
- **What neither catches:** a secret paraphrased by a model call whose own input held it (a summary written from a
  protected field), and the Hermes sidecar's own prompts. The first needs the builders to take only data classed as
  safe for the model, a typed classification of prompt inputs. That is larger than this plan and out of scope
  (section 7).

### 2.5 Gates

- **Unit:**
  - every site on `provider_for`; AL023 refusing an acquisition and allowing a type import;
  - the allowlist: a credential never recorded, an unknown keyword by name only;
  - `assemble` byte-identical for every template;
  - the three stages, with `outcome unknown` without the third;
  - a gate failing on an unrecorded call, including a World Forge call outside a turn;
  - a World Forge call from a game master's job recorded with its campaign and no turn;
  - the queue: a full queue dropping and counting, a failed write never failing a turn;
  - the bounds by insert, the cut marker, the workspace cap;
  - the switch, with nothing recorded while off; a view audited; records never in an export;
  - the canary list against `SECRET_FIELDS`.
- **PostgreSQL (scratch):** the table's isolation by workspace; the bounds enforced by the insert with the job not run;
  compaction deleting records.
- **Playthrough (canary run):** the scan over the whole suite's records, with a planted leak caught, and the text match
  reporting.
- **Web:** the Prompts panel only where the switch is on.

## 3. Pacing: when the game master is asked, and what it may not do

### 3.1 What the player experiences

Play that is going somewhere is left alone: a long talk, a run of trading, a crafting session, a journey. When play
stands still (looking around, waiting, being asked what they mean), the game master brings something sooner than it
does now. After a fight or a quest's end, there is a breath: no new trouble from the game master for three turns,
though word, rumours and offers still come.

### 3.2 Rules (all in `rules/direction.py`, the stall's owner)

- **Each of the hero's turns is classed once**, from the turn's mechanic, its resolution's `refused` flag (known
  within the turn, not a change) and its applied changes, never from the model. The order is:
  1. **meaningful**: `meaningful` holds (unchanged);
  2. **idle**: the turn was refused, or its mechanic is `look`, `wait` or `clarify`;
  3. **neither**: housekeeping that is not play: `status`, `hotbar`, `equip`, `unequip`, `drop`, `settings`,
     `note_preference`, `rewind`, `grow`, `story_arc`;
  4. **busy**: every other mechanic of `PipelineMechanic` (`session/turn/planning.py:15-19`), `growth_service`
     included, since it takes time (`run.py:752-755`).

  The classes are one closed table in `rules/direction.py`, `ACTIVITY`, keyed by mechanic. A registry test checks
  that every `PipelineMechanic` has an entry, so a new mechanic declares its class beside its owner row. The table is
  direction's reading of the turn, and no mechanic writes it.
- **Where it is emitted.** A new pure step,
  `direction.pace_tracked(simulation, *, turn_count, mechanic, refused, applied)` (unrelated to `run.py`'s `_paced`,
  the time pace, `:281`), runs in `session/turn/run.py` for every hero turn, outside the `_knowledge` guard
  (`:357-358`), so refused, clarify and housekeeping turns reach it. It returns at most one `DirectionTracked`. That
  change gains three optional fields: `idle_run`, `last_peak_turn` and `last_peak_kind`. Each one set replaces the
  stored value, and each one `None` keeps it. `last_event_turn` is required (`foundation/state/changes.py:853`), so
  `pace_tracked` passes the stored value (or the turn's own, on a meaningful turn), and the reducer's rule for it
  (the larger) is unchanged. `tracked` and `counted`
  leave the new fields `None`. The direction section has other writers (`PreferenceNoted`, `DirectionGiven`,
  `DirectionWithdrawn`, `DirectionAnswered`); the three new fields have one, `DirectionTracked`.
- **The stall is a run of idle turns** (Q-561, option A of the forwarded review).
  - An idle turn adds one to `idle_run`, a busy or meaningful turn sets it to 0, and a `neither` turn leaves it.
  - The direction call fires on the idle turn whose `pace_tracked` change raised `idle_run` to the threshold or a
    further multiple of it, read from that turn's changes (`turn_pipeline.changes`), never from the stored count alone.
    Reading the stored count would fire again on every `neither` turn that follows, since they leave it at the
    multiple (`trigger`, `direction_call.py:72-76`). A productive stretch always resets the run, so an old run cannot
    fire just after one.
  - The threshold follows world activity, with no new setting: quiet 10, standard 6, busy 4. The fixed
    `STALL_TURNS = 8` goes.
  - `turns_without_event` stays in the context as it is. Scene ends, returns and directions call the game master as
    now.
- **A breath after a peak** (Q-562).
  - **A peak** is a committed `CombatEnded` (however the fight ended), a `QuestStatusChanged` to `completed` or
    `failed` that is not `by_log`, or an `ArcEnded`. A quest step and a story thread's stage (`ArcProgressed`) are not
    peaks: they come often, and would keep the breath renewing.
  - **The window.** A peak committed on turn P sets `last_peak_turn = P`. Proposals fold at a later turn's load. The
    breath is its own check, `breathing(simulation, turn)`, where `turn` is the folding turn,
    `turn_count_of(document) + 1`, as `fold_direction` counts it (`direction.py:281`). `allows` gains an optional
    `turn` argument and calls `breathing` for complication and encounter, where `turn` is required; their fold owners
    already hold the document (`consequences.py:383`, `combat/encounters.py:38`). Arc moves do not go through
    `allows`, whose day's limit (`direction.py:117-118`) force moves are not under today: `arc/clock.py:fold_move`
    calls `breathing` directly. Other `allows` callers may leave `turn` out, and the breath does not apply to them:
    - the fold callers `consequences.py:364`, `rumours.py:101`, `routines.py:209`, `:415`, `inventions.py:267`,
      `quest/progress.py:362`, `quest/story.py:903`;
    - the turn-time callers `quest/leads.py:77` (`note_lead`) and `party/stories.py:164` (`_opening`), which hold only
      the simulation.

    A fold is protected when its turn is in P+1 to P+3. A housekeeping turn that advances the turn count (equip, drop,
    status) uses up a turn of the window, and one that does not (settings, hotbar, a wish) leaves it. A peak inside a
    window starts a new one.
  - **What it holds back.** While a fold is protected, `allows` refuses `complication` and `encounter`, with the
    reason "the hero has just come through something". A refused proposal is dropped, as every refused proposal is
    (`foundation/state/proposals.py`). The game master's story-thread force moves (`gm_arc_move`) are held in
    `rules/arc/clock:fold_move`, which returns that refusal after its timeline refusal (`clock.py:235-237`) and
    **before** its own `try`. So the move is not recorded as
    failed (`clock.py:279-282`), the thread's wanted move stays, and `_reasked` (`clock.py:112-127`) asks again after a
    campaign day. A held force move therefore comes a day later, not three turns later, and that delay is intended.
  - **What it lets through.** Facts, rumours, quest offers, people moving and beats stay allowed. So do economic events
    (they run over days and are told as news), and wayside cards cast ahead (`gm_wayside` stores a card; meeting one is
    the wayside rules' and is unchanged). `allows` already judges each proposal on its own, so a refused complication
    never takes a rumour from the same call with it.
- **The player's own wish passes the breath only if it came after the peak.** A proposal answering a direction is
  exempt only when that direction stands (`awaits`, as now) and its `given_turn` is greater than `last_peak_turn`. So
  the game master cannot pass the breath by calling an encounter an answer to an older wish, and a player who asks for
  more after a fight gets it.
- **Pacing as data, not a sentence** (Q-563). The direction call's free-text `WHY_NOW` becomes a `PACING` part:
  `{"reason": "stall" | "scene_ended" | "returned" | "directed", "idle_run", "turns_without_event", "since_peak",
  "last_peak", "breath": true | false, "wants", "on"}`.
  - Code sets `wants` to `pressure` when the hero has a quest whose status is exactly `active`, listing those quests'
    ids in `on`, and to `opportunity` when there is none. `available`, `inactive`, `awaiting_chapter` and `held`
    quests never count.
  - The prompt (`rpg.game_master.direction`, a new version) reads `wants` as a lean and never as a rule, and every
    proposal keeps the checks it has.

### 3.3 State

`simulation_state.direction` gains `idle_run`, `last_peak_turn` and `last_peak_kind`, named once in
`DirectionSection` (`foundation/state/sections.py`) and written only through `DirectionTracked` by the reducer. That is
a new document version: the next one free when it merges (main is at 56 since belief merged,
`session/campaign_state.py:24`, so 57 today). Its upgrade in `session/upgrades/` sets `idle_run` to 0 and no peak.
Rewind undoes it with the document.

### 3.4 Gates

- **Unit:**
  - the class of every mechanic, and the order (a refused trade idle, a meaningful look meaningful, `story_arc`
    neither, `growth_service` busy);
  - `pace_tracked` reached by a refused turn and a clarify;
  - a ten-turn talk resetting the run; six looks at standard firing, and four at busy;
  - nine looks, a trade, then one look, not firing; `neither` turns leaving the run;
  - six looks firing once, then an equip, a drop and a status turn not firing again;
  - `None` fields keeping the stored values;
  - a complication and an encounter refused for folds on P+1 to P+3 and allowed on P+4, with a rumour from the same
    call folded, and an economic event allowed;
  - an arc move held on P+1 by `breathing`, not recorded as failed, and asked again after a campaign day; an arc
    move on a day whose game-master limit is reached still landing, as today;
  - `allows` without `turn` refused for complication and encounter (a test), and accepted for the rest;
  - an equip inside the window using a turn of it, a setting not;
  - a direction given before the peak not exempt, and one given after it exempt;
  - a quest step not a peak; the window read the same after a rewind and a load;
  - `wants` and `on` for each quest status;
  - the upgrade.
- **Registration:** the `ACTIVITY` table complete for `PipelineMechanic`; `MECHANIC_OWNERS` and `CHANGE_WRITES`
  unchanged; the complication and encounter fold owners passing `turn`, and `fold_move` calling `breathing`; the
  system map's `quests` and `turn_pipeline` nodes updated.
- **Prompts golden** regenerated for the new direction version. **The published-world golden**: the document hash
  moves with the new fields, and the commit explains the diff.
- **Model gate:** the direction call with `PACING` over the existing game-master eval set, scored as today, read
  through step 1's records.

## 4. A rule for adding settings

### 4.1 The rule (Q-564)

Written into settings.md and asked of every plan's Settings section, and of every review:

1. **A complete, sensible default for new games.** If one choice serves most players, the feature needs no setting.
   Off as a new game's default is right only when not using the system is itself a reasonable preference, never to
   hide a system that is not finished. An upgraded campaign keeping a new system off is a separate matter: it
   protects a game already under way.
2. **Out of the New Game wizard** unless it must be decided before the first turn and has no safe default. Today the
   wizard asks difficulty, economy, lethality and world activity, and each becomes a preset (Q-48).
3. **One control per idea.** A preset beats several rows; **Custom** opens the preset's rows.
4. **Shown only where it can matter**: no Family pace row while Family is off, no Sickness detail while Sickness
   is off.
5. **Justified before built.** The plan's Settings section says what goes wrong without the control, why a default or
   an existing control cannot cover it, and who will use it. A section that cannot say all three adds no setting.
   News and reputation's "None in this version" (Q-427), with world activity covering it, is the model.
6. **Words a player understands**, one vocabulary for one kind of scale (Q-567), a description on every row, and the
   panel's accessibility as now (radio groups, labels, keyboard).

### 4.2 Presets are a view

Nothing below changes what any setting does or adds a stored key. Settings are stored by key, so moving a row between
groups changes nothing stored. What changes is presentation: `GROUPS`, the `group` field of the six encounter rows
in `SETTINGS`, the option labels (section 4.3), `catalog()` (which gains each group's presets and Advanced rows), and
the panel.

- **How a preset works.** A group may hold presets, each over some of its rows, and plain rows. The panel shows a
  preset by name when all its rows hold its values, and **Custom** otherwise.
- **Choosing one.** Choosing a preset is one `SettingsChanged` naming the rows that differ. `change` refuses it whole
  or applies it whole (`rules/settings.py:351-361`), so a hardcore campaign never ends up half on a preset. In
  hardcore, the panel greys out a preset that `change` would refuse and names why, as it does for single choices now
  (`RpgSettingsPanel.tsx:17-20`, `:116-120`).
- **After a change** the panel reads each preset again from the committed settings.

**Survival** holds one preset, **Needs** (Q-566), over its six rows. Values are from `rules/settings.py` (the defaults
and the Story and Harsh difficulties, `_DIFFICULTY`, `:221-226`):

| Needs | Hunger | Thirst | Fatigue | Going without | Food days | Water days |
|---|---|---|---|---|---|---|
| Off | off | off | off | off | never | never |
| Gentle (Story difficulty) | slow | slow | slow | mild | 30 | 3 |
| Normal (the defaults) | normal | normal | normal | mild | 30 | 3 |
| Harsh (Harsh difficulty) | fast | fast | fast | harsh | 30 | 3 |

In hardcore, Off is always refused: going without, food days and water days are never spared. Normal's Going
without is `mild`, whose label becomes Gentle (section 4.3), so the Normal preset's Custom view shows one row at
Gentle. That is the game's default as it is, and is left so.

**A new group, On the road** (Q-565), takes the six encounter rows from Danger and World and holds two presets.
There are two rather than one because hardcore treats the halves differently (the first three only get harder; the
last three may change either way, settings.md), and the difficulties touch only the first three. One control over all
six would read Custom for every Story or Harsh game.

| Danger on the way | Hostile encounters (`road_encounters`) | Camp encounters | Others' fights |
|---|---|---|---|
| Off / Fewer / Normal / More | the same value | the same value | the same value |

| Meetings on the way | Travellers | Situations | Game master specials |
|---|---|---|---|
| Off / Fewer / Normal / More | the same value | the same value | the same value |

Danger keeps Damage taken as its one plain row (as Time holds one row). A Story game shows Needs Gentle and Danger on
the way Fewer, and a Harsh game Needs Harsh and Danger on the way More. In hardcore, Danger on the way Off is refused,
since camp encounters are never spared.

**Advanced, not Custom, for a tuning row with no preset** (Q-568). Memories per person sits in World, which has no
preset, since its settings are separate ideas. The row moves into World's **Advanced** part, labelled "How much each
person remembers of you", with the numbers as hints. Custom is only ever a preset's own rows.

### 4.3 One vocabulary (Q-567)

Labels only: every value stays the key it is, and nothing stored changes.

| Scale | Words | Settings whose labels change |
|---|---|---|
| Intensity | Off, Gentle, Normal, Harsh | Going without (Mild → Gentle), Weather (Mild → Gentle), planned Sickness (Mild → Gentle) |
| Activity | Quiet, Normal, Busy | World activity, Economy activity (Standard → Normal) |
| Turbulence | Calm, Normal, Turbulent | Politics (Usual → Normal) |
| Strictness | Relaxed, Normal, Strict | Law (Lax → Relaxed), Customs and faith (Light, Usual → Relaxed, Normal) |

Rates (Slow, Normal, Fast), frequencies (Off, Fewer, Normal, More) and Damage taken (Gentle, Normal, Deadly, the
wizard's lethality words) keep their words. The panel goes from 34 rows to about 24, with Custom and Advanced keeping
every row one click away.

### 4.4 Gates

- **Unit:**
  - every `Setting` with a label, a description and a group from the closed list, and On the road holding the six
    encounter rows;
  - each preset table's values being options of its settings;
  - a preset read only when every row matches;
  - a preset chosen as one change, refused whole in hardcore (Needs Off, Danger on the way Off or Fewer), with the
    panel's view greyed out to match;
  - labels changed and keys and values unchanged (the catalog compared before and after).
- **Playthrough:** the settings playthrough (`src/tests/rpg/playthrough/test_settings.py`) passing unchanged, with a
  preset chosen and undone added, and a Story game shown as Needs Gentle and Danger on the way Fewer.
- **Web:** presets, Custom, Advanced, the new group, accessibility (axe where the panel has a scenario).

## 5. Owner questions (Q-553 to Q-568)

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-553 | **Another take for the latest turn only**, a turn narrated after its commit, once final and before the next turn, at most 5 numbers a turn (the first telling and every take reserved, whatever became of it), the chosen take being what the play screen and the story so far read, the first kept canonical for delivery, certification and replay? | Yes. | part 1, step 5 (must settle) |
| Q-554 | **No free-text steer**: a take is "again" or at another narration style (Brief, Vivid, Immersive), which never changes the play screen's style? (Open Game Master takes free guidance such as "darker", which would be untrusted text in the narrator's prompt and a second style control.) | Yes: the style is the existing control. | part 1, step 5 |
| Q-555 | **Takes change words only**: the first telling's proposals are the turn's whatever is chosen, and a take links nothing the first did not, so takes are allowed in hardcore? | Yes. | part 1, step 5 (must settle) |
| Q-556 | **Each take counts against the hourly model budget**, in the same count as turns? | Yes. | part 1, step 5 |
| Q-557 | **A person's line, and any turn whose words are committed with it, gets no Another take**: its words are in the campaign document, so a take would be a revision, a turn. (First draft: a later build of the same feature.) | Leave it out; a later plan if wanted, as a turn that takes no time. | — |
| Q-558 | **The inspector is the operator's**: off by default, switched on per workspace, recording only while on, every view audited, never in ordinary play, an export or a prompt, and no credential ever recorded? | Yes: what the game master is sent would spoil the story. | part 2, step 4 |
| Q-559 | **Inspector bounds**: the last 30 turns or 7 days, whichever first, 256 KB a record, enforced by the insert, a workspace cap of 10,000 records? | Yes. | part 2, step 4 |
| Q-560 | **Leak checks**: canaries in the named protected fields, in a run of their own, scanned in every recorded request before any cut and failing the gate; text matching as a second detector that reports; the Hermes sidecar's own prompts and a typed classification of prompt inputs left to a later plan? | Yes. | part 2, step 1 |
| Q-561 | **The stall is a run of idle turns** (busy and meaningful turns reset it, housekeeping leaves it), each mechanic classed in one table, at a threshold set by world activity (quiet 10, standard 6, busy 4) instead of a fixed 8? (Alternative: idle turns counted since the last meaningful event, busy turns pausing the count.) | The run: a productive stretch always resets it. | part 3 (must settle) |
| Q-562 | **A breath after a peak** (a fight's end, a quest completed or failed, a story thread ended): for folds on the next 3 turns, no complication, encounter or story-thread force move from the game master, a direction given after the peak exempt? | Yes. | part 3 |
| Q-563 | **Pacing as a `PACING` part**, code's `wants` (`pressure` on the quests whose status is `active`, else `opportunity`) a lean, in place of the free-text reason? | Yes. | part 3 |
| Q-564 | **The settings rule** of section 4.1, in settings.md, asked of every plan and review? | Yes. | part 4 |
| Q-565 | **A new group, On the road**, with two presets, Danger on the way and Meetings on the way, each Off, Fewer, Normal, More with Custom, over the six encounter rows? | Yes. | part 4 |
| Q-566 | **One Needs preset** (Off, Gentle, Normal, Harsh, Custom) by section 4.2's table? | Yes. | part 4 |
| Q-567 | **One vocabulary** by section 4.3's table, labels only? | Yes. | part 4 |
| Q-568 | **Memories per person under World's Advanced**, with its numbers as hints; Custom kept for a preset's own rows? | Yes. | part 4 |

## 6. Build order

Each step is its own branch and review. The recorder comes first because the leak checks and the later prompt
changes need it, and the words reader must be whole before the button is shown.

1. **The recorder and the leak checks for the gates** (part 2, sections 2.2 to 2.4 without the table):
   - `provider_for` and `ModelBoundary`, with every acquisition site moved onto it, and AL023;
   - the allowlist, `assemble` and its byte test, the three stages;
   - `--prompts DIR`, and recording required in a gate;
   - the canary transform and its list test, and both scans in their own run of the playthrough suite and model gates.

   Found while building it: calls that record `whole` (a kind, no parts) are the World Forge's topic, registry,
   recovery and world-profile generators, the campaign's lore writers (`genesis/forge`), the voice descriptions, the
   ability card and the older scene and conversation writers; every other call has parts. Where the structured-output
   gateway adds its schema or a correction to the messages, the record's parts read `differs`, and the whole request
   stands beside them. Providers that transform the request after RPG hands it over: the Claude CLI and Codex
   (system messages joined, a conversation folded into one prompt) and LM Studio's native chat (system and user text
   joined); the hosted ones send the messages as they are. The gate helpers (`--prompts`, `--canaries`) live in
   `src/tests/rehearsal/rpg/recording.py`.
2. **Pacing** (part 3): the `ACTIVITY` table, `pace_tracked`, the optional fields of `DirectionTracked`, `idle_run`, the
   threshold, the breath and `allows`' `turn`, `PACING`, the document version and its upgrade, the direction prompt's
   new version, the model gate read through step 1's records.
3. **The settings rule** (part 4): the rule in settings.md, the On the road group, presets as a view, the tables,
   Advanced, the labels, the panel.
4. **The inspector in play** (part 2's table, its queue and bounds, the API, the panel, the operator switch, the
   audit).
5. **Another take** (part 1), in this order:
   1. first, compaction's response delete keyed by the turn's resulting revision (the bug in section 0), and the check
      that an after-commit turn's replay passes its identity check today;
   2. `chosen_response`, with `with_narrations` and `_visible` moved onto it and the caller test;
   3. the stored request, default profile and evidence records carried out of the bridge, and `from_dict` for
      `TurnPresentationRequest` and `EvidenceRecord`;
   4. the four tables, the reservation and lease, the usage rows, the finishing check;
   5. the take's own path, the replay swap and `_linked` on the stored set;
   6. the choice and its fixing in `commit_turn`, the budget, compaction's take deletes;
   7. the routes and the take's own stream;
   8. last, the play screen's button.

   **What building it found** (the text above is the plan as reviewed; where they differ, this holds):
   - **The compaction join.** A response's `turn_id` is the submission's interaction id, which the turn row does not
     always hold in `interaction_id`. The delete joins through `omnix_rpg_interactions`
     (`event_jsonb->>'interaction_id'`) as well as `omnix_rpg_turns.interaction_id` (`declarations.py`).
   - **A replay did fail** the identity check for an after-commit turn (`NarrativeTurnIdentityConflict`): its request
     cannot be rebuilt from the compact record. `narrative_replay.py` now hydrates such a turn from its stored
     response before any request is made, so the replay no longer goes through `generate`.
   - **"No submission queued or running" is the campaign's turn lock**, taken shared for the instant of each check
     (`turn_order.holds_off_turns`), not the submission rows: a turn waiting in the queue has no row yet, and a row
     left `running` by a crash would refuse takes for good. A turn only queued behind a finishing take therefore does
     not make it `late` unless it has begun; its commit settles the choice either way.
   - **The story so far** read the game's plain line for an after-commit turn in place of its narration
     (`scene_telling._visible`). It now reads `chosen_response`, so prompts after such turns carry the told words.
   - **An export** carries a turn's choice and take only when the choice is not the first telling, since no row means
     take 1. Undo and the history need nothing more.
   - **The replay's proposals** are the first telling's linked set at the turn's revision, both read from the kept row.

Each step updates the RPG system map (`scripts/rpg_system_map_data.py`: the `committed_narration`,
`narrative_engine`, `model_access`, `game_master`, `quests`, `rules_core` (settings), `turn_route` (`_linked`, the
stream, the routes), `turn_pipeline` (`run.py`, `narration_timing.py`), `dialogue` (`scene_telling.py`), `tracing`
(`turn_stream.py`'s `TERMINAL`), `repositories` (`commit_turn`, `recent_turns_by_owner`), `commit` (the choice fixed
in the commit, `turn_budget.py`), `feature` (`declarations.py`'s compaction) and `web_turn` and `web_play` (the take
stream and the chooser) nodes;
`python scripts/system_map.py --map rpg owner` on what it touched), `docs/rpg/current-state.md` and the roadmap's
section 11 as it lands. Migrations go under `src/app/apps/rpg/migrations` with persistence tests on the scratch
database.

## 7. Out of scope

- Editing narration by hand (Open Game Master lets the lead fix a word in place). Our words are checked against the
  outcome. A hand edit would need the same check, and the player would be writing the narrator's text.
- Another take for a turn narrated with its commit, a person's line included (Q-557), for an older turn, or for a
  turn's outcome (that is rewind, rewind.md).
- Showing the inspector to players, or a "what the game master planned" view (Q-54 keeps the game master's plans
  hidden).
- Recording a provider's own wire request beneath the application request, the Hermes sidecar's own prompts, and
  image providers' prompts (section 2.2).
- A typed classification of prompt inputs, so that builders take only data classed safe for the model (section
  2.4). It is the stronger guarantee and wants its own plan.
- A chance that ramps with quiet turns (Open Game Master's dice). A threshold set by world activity is simpler to
  test and to explain.
- Settings that are not the campaign's (the voice, the model route, the narration style), which stay where they are.

## 8. Review record

**Forwarded review 1 (2026-12-18)**, on the first draft: "direction good, not approved unchanged", three important
problems and several corrections. Every point was taken after checking it in the code:

| Point | Second draft |
|---|---|
| A take's proposals could change what the next turn folds, so a player could reroll for better ones | Takes change words only: the first telling's proposals stand whatever is chosen. The one narration proposal today is `heard_of` (`lore_links.py:280-294`), so a take may link only the entries the first telling named |
| Reuse the generation, not the canonical save | `defer_repository_save`; a take published under the canonical publisher with its own id (corrected in the third draft: its own certification and no delivery cursor) |
| A take racing the next turn; two takes racing for the last slot; in-progress takes in the limit | Reservation by row under the key, one writing at a time, every reserved number counted, a check at the finish |
| The first telling final first; style per take; audio; history after rewind | Each stated |
| The record must be what reached the provider, through one common recorder | One wrapper and an allowlist of model-affecting keywords; parts as explanation, byte-tested (the third draft found every acquisition site) |
| Request, result and outcome are different stages | Three stages |
| A missing record must fail a gate | Recording required in gates |
| A 12-character text scan cannot show no secret was sent; the scan before any cut | Canaries as the main check, text matching as a second detector; typed classification out of scope |
| Audited views, no backfill, no credentials, retention, pruning that cannot fail open | Each stated; bounds enforced by the insert |
| Busy turns keeping an old idle count | A run of idle turns, reset by busy or meaningful ones (option A) |
| Classification precedence; owned by the mechanics | An ordered class in one closed `ACTIVITY` table keyed by mechanic |
| Peaks; the window; the direction exemption; each proposal judged alone | Peaks named; P+1 to P+3; exempt only for a direction given after the peak; `allows` judges each proposal |
| `pressure` with several quests | `pressure` on the active quests, listed in `on` |
| Five groups said, six listed; preset mappings; partial presets in hardcore; Party Custom; vocabulary; Off as a default | Six; tables; refused whole by `change`; Advanced in World; Relaxed, Normal, Strict; reworded |

**Agent review 1 (2026-12-18)**, on the second draft: "NOT SATISFIED", five blocking findings and fifteen minor,
every one taken after checking it in the code:

| Finding | Third draft |
|---|---|
| B1 A take cannot use the canonical publish, deliver and certify path: delivery saves an unpersisted response into the one-per-turn table (`narrative_delivery.py:156-160`), cursors and retirement records key on it, certification is per result, and the default response id is the first telling's | A take's own path: `generate` with `defer_repository_save`, its own `response_id` and `llm_prose_required`; its own certification; `publish_canonical_bundle`; the take store; the whole take in `take.final`, with no cursor or retirement record; replay certifies the first telling, then swaps in the chosen projection |
| B2 `omnix_rpg_turn_narrations` holds no player turn's words; turns narrated with the commit keep their words in the document; a rewrite of that table would be overwritten by any saver | Takes only for turns narrated after the commit (the rows `with_narrations` fills); `chosen_response` replaces `get_for_turn` in `with_narrations` and `_visible`; the table rewrite dropped; section 0 corrected; Q-557 now leaves out a person's line, whose words are in the document |
| B3 No stored presentation request to write a take from | The request stored with the first telling, checked by its identity hash, deleted when the next turn fixes the choice |
| B4 Many more provider acquisitions than four; an import lint would break about 40 type imports; the turn's count cannot see World Forge or job calls | Every site listed and moved onto `provider_for`; AL023 on acquisition calls only; a wrapper-side counter for gates; Hermes recorded as what RPG sends, its own prompts out of scope |
| B5 Meetings' rows are in World, which was given no preset | A new group, On the road, with both presets; Danger keeps Damage taken; `GROUPS` and `catalog()` change |
| m1 `allows` cannot see the turn count | `allows` gains `turn`, the folding turn, from every fold owner |
| m2 Idle and housekeeping turns emit nothing; `counted` builds `DirectionTracked` | `pace_tracked` outside the `_knowledge` guard; optional fields, `None` keeping |
| m3 `story_arc`, `growth_service`; housekeeping turns and the turn count | `story_arc` neither, `growth_service` busy; the window's use by housekeeping stated |
| m4 Other game-master trouble still folds | Story-thread force moves held too; economic events and wayside cards stated as let through |
| m5 "Active" ambiguous | Status exactly `active`; the others named |
| m6 Q-569 onward already taken by play-screen-look.md | Next free noted here and in belief-and-culture.md and disease-and-medicine.md (Q-601 since agent review 2) |
| m7 Line numbers, `_NEVER_SPARED`, the style's home | Corrected |
| m8 Budget owner, stuck `writing` rows, `late` in the count | `owner_id` and the shared hourly count; a lease; `late` counted |
| m9 The choice racing the commit | `WHERE fixed_at IS NULL`; fixed in `commit_turn`'s unit of work; refused while a submission runs |
| m10 Compaction | Takes, choices, requests and records deleted with their turns |
| m11 Canary fields | Named explicitly, with a test against `SECRET_FIELDS`; a run of its own, never the golden |
| m12 Recording on the turn path | A bounded queue and writer thread; the database's clock |
| m13 Normal shows a Gentle row | Stated and kept |
| m14 Document version | The next free at merge (main 55, belief 56) |
| m15 Audio | The voice cache is by sentence text; nothing built for it, confirmed in step 5 |

**Agent review 2 (2026-12-18)**, on the third draft: "NOT SATISFIED", two blocking findings and nineteen minor,
every one taken after checking it in the code:

| Finding | Fourth draft |
|---|---|
| B1 `generate` reads evidence from its broker, which the bridge builds from the turn's grounding packet; none of it is stored, so a take from the stored request has no evidence | The grant set stored with the request (`evidence_jsonb`, `evidence_hash`); a take's service built on `EvidenceBroker([InMemoryEvidenceSource(stored)])`; gate: a take's evidence ids equal the first telling's |
| B2 `llm_prose_required` still publishes fallback prose when the writer raises and when validation fails after repair (`validation.py:684-697`, `:711-736`) | The take path refuses the take itself on `writer_result.fallback_used`, `provider_required_fallback` in the raw metadata, or a source other than `structured_provider`; the gate restated so |
| m1 Question numbers stale | Q-601 is next, read from play-screen-look.md; the notes in belief-and-culture.md and disease-and-medicine.md updated |
| m2 An after-commit turn's replay goes through `narrate_committed_turn`, not `narrative_replay.py` | The swap after `enforce_production_narrative_result` (`committed_narration.py:99-116`), over the named fields; `propose_heard_of` on the first telling during a replay; whether today's replay passes its identity check is checked first in step 5 |
| m3 Other `get_for_turn` callers; certification calls neither; export reads `list_campaign` | The callers listed; an export carries the choice and the chosen take |
| m4 No row to fix when the player never chose | The next commit upserts a fixed row at take 1; a late `PUT` refused |
| m5 The linked set cannot be recomputed | `linked_entry_ids` stored from `_linked` |
| m6 The stored profile is already styled | The unstyled default profile stored |
| m7 Every `neither` turn after a firing fires again | Fires only on the idle turn whose `pace_tracked` change raised `idle_run` to a multiple; a gate |
| m8 Turn-time `allows` callers; `fold_story` missing | `turn` optional, required for the three held kinds; the callers named |
| m9 No fold outcome means "wait"; `fold_move` records a failure | The breath refuses before `fold_move`'s `try`; `_reasked` asks again after a campaign day; a gate |
| m10 `last_event_turn` required; the section's other writers | `pace_tracked` passes the held value; the new fields have one writer, the others named |
| m11 `_guide` notes, the director's secret, boolean `secret` | `_guide` dropped from the canaries; a declared exemption for `director_call.py:150-152`; string values only |
| m12 `provider_factory`, a regex AL023, the Hermes constructor, streaming, image providers, coverage | AL023 on AST calls, aliases included; `hermes_client` in provider_access; stage 2 at the iterator's end; image providers out of scope; coverage rests on AL023 |
| m13 When a record is enqueued | Once, at stage 3 or when its context closes |
| m14 Every canonical response has revision 1, so compaction deletes them all (pre-existing) | Fixed first in step 5, keyed by the turn's resulting revision; the take tables keyed the same; section 0 corrected |
| m15 Two budget counts | Both named, by campaign owner |
| m16 Line numbers; "only `GROUPS` and `catalog()`" | Corrected; the rows' `group` fields, the labels and the panel named |
| m17 Unchosen takes kept until compaction | Deleted when the choice is fixed |
| m18 More system map nodes | `rules_core`, `turn_route`, `turn_pipeline` and `dialogue` added |
| m19 The live story is the turn UI store | A choice replaces the entry there and in `recent_interactions` |

**Agent review 3 (2026-12-18)**, on the fourth draft: "NOT SATISFIED", four blocking findings and eight minor, every
one taken after checking it in the code. It confirmed round 2's fixes, B1 and B2 included:

| Finding | Fifth draft |
|---|---|
| B1 The identity hash covers the styled profile, so a request stored unstyled fails the check at Brief and Immersive | The request stored as sent, its hash checked as sent; the unstyled default profile in its own column, replacing `presentation_profile` only after the check |
| B2 The turn stream closes at `narration.final`, so take events would be dropped | Each take on its own stream key, `take:{turn_id}:{n}`, with `take.final` and `take.refused` terminal; the POST returns the key |
| B3 On a replay with a chosen take, `_linked` would propose entries from the take's words | With a chosen take, `_linked` proposes the stored set and links the words only against it |
| B4 The budget counts by time window, and take rows are deleted at the next commit | A usage row per reserved number, never deleted by the commit, pruned by age; both counts read it |
| m1 Belief merged: version 56, 34 settings, customs and creeds built, lines moved, `_paced` exists | 57 next; counts, built items and lines corrected; the step renamed `pace_tracked` |
| m2 `allows` would put arc moves under the day's limit | A separate `breathing` check, called by `allows` for complication and encounter and by `fold_move` directly, after its timeline refusal |
| m3 The request row and the choice racing the next commit | The insert only while the head revision is the turn's, under `FOR SHARE`; the commit deletes every request row and fixes the turn that holds one |
| m4 How the request and evidence reach the store; `from_dict`; records, not a grant set; the idempotent subclass | Carried out of the bridge in step 5; `from_dict` for both; `grants.all_records()` and the stored limit; the package's `NarrativeEngineService` |
| m5 A response's `turn_id` is the interaction id | Compaction joins on `interaction_id`; the take tables and the API use the same id |
| m6 The caller allowlist | The repository wrappers and `list_campaign` added |
| m7 `linked_entry_ids` deleted with the request row | Copied onto the choice row |
| m8 Inspector rows with no turn; `seq` from several processes | Nullable campaign and turn; an identity primary key |

**Agent review 4 (2026-12-18)**, on the fifth draft: **"SATISFIED"**, no blocking findings. It confirmed every
round-3 fix in the code, among them that a take's `defer_repository_save` skips the idempotent replay, so a new
profile and response id meet no identity conflict. Its seven minor findings were taken:

| Finding | Taken |
|---|---|
| m1 play-screen-look.md now runs past Q-610 | The notes here and in belief-and-culture.md and disease-and-medicine.md point to it for the next free number |
| m2 `_linked`'s second caller, `_respond`, on a resubmission without the stream | Both callers named and given the stored set; a gate |
| m3 The commit deletes a `writing` take, so it cannot end `late` | A finish with its row gone stores nothing and sends `take.refused`; the gate restated |
| m4 The `PUT` has no row to update before the first choice | Insert or update `ON CONFLICT … WHERE fixed_at IS NULL`; the commit keeps a chosen take and sets `fixed_at` |
| m5 The evidence limit travels in the request; `list_campaign` missing from the caller test | The separate column dropped; `list_campaign` added |
| m6 More system map nodes | `tracing`, `repositories`, `commit`, `feature`, `web_turn`, `web_play` added |
| m7 The POST returns a submission id, not a stream key | Stated, with the existing stream route |
