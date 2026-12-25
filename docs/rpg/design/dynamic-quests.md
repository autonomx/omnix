# Dynamic quests: a conversation can become a story worth playing (plan, 2026-12-05)

Status: **built (2026-12-06), commit `80733a77a4`.** The plan was reviewed in four rounds (2026-12-05/06); the owner's
decisions are in the roadmap's §7 as Q-17 to Q-23. All four steps of the build order ship together in document
version 18 (`session/campaign_state._to_v18_story_quests`). The code: `rules/quest/leads.py` (leads),
`rules/quest/story.py` (the package's checks, the fold, offers and what lapses, endings, the reveal, redaction),
`narration/game_master/story_call.py` (the story and chapter jobs), `rules/quest/progress.py` (the new conditions,
stage deadlines, `fail_when`, chapters' ends), `rules/player/requests.py` (the log's actions). Tests:
`src/tests/unit/rpg/test_story_quests.py`, `test_quest_log.py`, `test_quest_steps.py`, and the playthroughs
`test_story_quests.py` and `test_party_and_quests.py`. Not run: the model-dependent gates (intent with `pledge`,
narration, story quality). Q-24 (declining or expiry costs no regard) was confirmed by the owner on 2026-12-06.

## What the player experiences

The hero talks to people, and what they learn can become a quest. A clerk tells them that a bank transfer moves
through the night market on Thursday. A homeless man explains that his savings and his flat were stolen, and the
hero promises to help him get his life back. Soon after, the game master offers a quest built from that conversation.

The quest reads like a short story, not an errand list. It has a cast who want different things, someone working
against the hero, a hidden truth that comes out partway through, several ways through each stage, and an ending that
changes the world: the man gets his flat back and lives there from then on, a group thinks better or worse of the
hero, or a follow-up quest opens. A long story comes in chapters, and each new chapter is written from what the hero
chose in the last one.

The quest log is the player's to manage. They can set a quest active or inactive, abandon one, archive old ones, and
search the log.

## Rules (deterministic; the model proposes, code decides)

### 1. Leads: where a quest starts

A lead comes only from things the rules already decide. It never comes from the wording of anyone's line, whether
the player's or the speaker's.

- **A pledge.** The intent reading gets one new slot, `pledge: bool`, on a topic it already names (`topics`: a
  `goal:<id>` of the speaker, or one of their knowledge facts, from `speaker_topics` in `rules/dialogue/plan.py`).
  "I'll help you get your life back", said to someone whose goal is to get their home back, is a pledge on that goal.
- **A reveal.** This turn's dialogue plan shared a `KnowledgeShared` or `RumourHeard` whose knowledge entry is marked
  `hook: true`. This flag is new and optional; the author sets it in the world editor, or a package sets it with
  `KnowledgeAdded`. No existing knowledge is a hook until it is marked.

The homeless man's story therefore has to exist as his goal or his knowledge, written by the world's author or by an
earlier invention. Something a speaker merely improvises in a line is not a lead.

**The lead is recorded on the turn that makes it.** The rule adds `LeadNoted {lead_id, npc_id, topic, minute}` to the
direction section.
- `lead_id` includes the state revision that noted it. Revisions are never rewound, so a stale package cannot match a
  new lead after an undo.
- The story job is queued after that turn commits, with the key `rpg.game_master:story:lead:{lead_id}`.
- The fold refuses a package whose lead is not noted, or has already been used. A story job still running when its
  turn is undone therefore finds no lead in the new timeline, and its proposal is refused (`rewind.md`; `drop_undone`
  only drops proposals that are already pending).

**No lead is noted when:**
- the world's author switched generation off (Q-21);
- the speaker is protected (a companion, or someone a quest the hero took up needs; a quest still on offer protects
  no one here, owner 2026-12-06) or hidden from the hero;
- the hero is in combat;
- another lead is pending;
- the topic id is already an open quest's topic;
- the plan offered an authored quest this turn, or an offerable authored quest answers the same goal;
- the limits in section 6 are reached.

There is at most one lead per turn, and a pledge wins over a reveal.

**When the story job fails.** If the model fails, the job records a `gm_story` proposal marked `failed`. Folding it
uses up the lead (`LeadUsed`, outcome `failed`), with no other change. If the job cannot even record that, the lead
stays pending, and blocks new leads, until it lapses after a campaign day.

**Q-23** says every lead that passes these checks ends in an offer. In practice, a lead whose story fails or whose
package is refused gives no offer, and nothing else changes.

### 2. The story job

- **Its own job key** (section 1, and `story:chapter:{quest_id}:{n}` for chapters), so it is never deduplicated
  against a direction job, a chapter job, or a job for another lead.
- **Its own prompt template,** `rpg.game_master.story`, registered in `app/prompts/registry.py` and in the prompt
  golden.
- **The model:** the app's default model, through the direction call's connection (`build_app_llm_gateway`), at its
  default effort (Q-22). It has its own output budget (a package is far larger than the direction call's 600 tokens),
  and the direction call's 60 s time limit, tuned once measured.
- **Its context:** built with the direction call's `_palette`, `for_the_model` and `world_data()`. That is the public
  canon, with every world-authored secret filtered out. It also gets the lead (the topic, and the knowledge or goal it
  names), the hero's level and budgets, and the facts that hold. The player's words are untrusted data in it.
- **Its result** is a proposal of a new kind, `gm_story`, with its own `FOLD_IN_OWNERS` row. The next turn folds it
  in (section 3).

**What the story contains:**
- the premise and what is at stake;
- the cast: existing people by id, and new people with their play data. One cast person, the keeper, holds the hidden
  truth, and at least one person works against the hero;
- the places and items the story needs, existing ones by id or new ones;
- the hidden truth, and the stage that reveals it;
- the first chapter's stages, 3 to 5. Each stage has its ways through, and each way has:
  - a short public `label` ("bribe the night clerk");
  - a `told` line;
  - its `sets`;
- an optional deadline per stage;
- what each cast person knows, in the knowledge section's four modes: shared freely, for a price, once they trust the
  hero, or never;
- the opposition's goals and beats;
- the endings, each with a `when` on facts, its `sets`, and its fact effects (section 5);
- a reward within the level's budget (`rules/budgets.py`).

### 3. The package fold

The fold is all-or-nothing, and it is checked against the world and the package together. `_hidden` in
`rules/inventions.py` reads only the world, so the package needs its own reference check.

**Checks:**
- every id is the campaign's own (`gm:<campaign>:<name>`), new, and unique within the package;
- no name clashes with an entry the world already has;
- every reference resolves to the package or to something in the world the hero may be shown;
- the numbers are within the level's budgets (a price for what someone knows outside them is brought to the nearest
  end, not refused: the prompt states the band, and a number is no reason to lose a story);
- no fact the package sets contradicts one that holds, and none decides an outcome the world's author left to the hero;
- no opposition beat moves a protected person;
- at most 3 people, 2 places, 2 items and 1 creature, since the document is stored in parts (Q-13);
- the lead is noted and unused.

**The secret check:** no text names a world-authored secret. The story's own hidden truth may appear only in the
reveal stage's `told` lines and in the keeper's secret. Anywhere else, the package is refused. A chapter's text gets
the same exemption, applied before `names_a_secret_here` would refuse it for naming the keeper's secret.

**Folding order:** places, then people, then items, then creatures, then the quest. Each step is one of these changes:
- `InventionAdded`, for each new entry. A new keeper's row carries their `secrets`.
- `SecretAdded {npc_id, secret, quest_id}`, when the keeper is an existing person.
- `GoalAdded`, a goal and its beats, for a new or an existing person. The opposition's goals are marked `hidden`.
- `KnowledgeAdded`, in all four sharing modes, without `_person`'s limit of 4 facts and its `freely` default.
- `FactEffectsAdded`, the endings' fact effects, added to the world model.
- `QuestAdded`, the quest's full row, with every stage and way (with `told`, `sets` and `label`), the endings and
  `story: true`. It goes into `quest_state` (both copies, section 4) with the status `held`. A story quest gets no
  `world_model.quests` row, so lore links and `heard_of` (`narration/lore_links.py`) never see it, and held quests
  are left out of `linkable`.
- `LeadUsed`.

The lead's own facts are set by the package's `sets` and added as the speaker's knowledge, so later dialogue plans
carry them.

**The offer.** A `held` quest is not shown in the log and costs nothing.
- At the first turn the giver is with the hero, a rule emits `QuestStatusChanged(available)` and then `QuestOffered`.
  The reducer stamps `offered_at_minute` on the move to `available`, as it stamps `accepted_at_minute` on `active`.
  `QuestOffered` alone only sets `offered_by` on a row already in the log. For a story quest it is emitted with an
  empty `quest`, since the row is already in the log, so the turn response has nothing in it to redact.
- If the quest's `fail_when` already holds at that point, the quest becomes `expired` instead of being offered.
- While a quest is held, its giver is protected (`protected()`), so game-master moves and beats can't take them away
  before the offer.
- A fact effect that `closes` a held quest expires it.
- A held quest still unoffered after two campaign days becomes `expired`, without ever being shown.
- Held quests are left out of the scene's known entities (`session/turn/scene.py`), so the reading cannot name one.

This replaces "refuse until they meet", because a refused proposal is dropped for good
(`session/turn/proposals.py`).

**Not filed for the world's review (Q-18).** Every package entry has `provenance.package = <quest_id>`, and
`session/lore_review.file_inventions` skips them. Without this, the next ordinary `gm_invent` would file all of them,
since it files the whole lore layer. A test covers it: a package followed by a `gm_invent` files only the latter.

**Counting:** a package counts as one of the game master's events for the day (`rules/direction.EVENTS_PER_DAY`), not
one per entry.

### 4. Keeping the story private, and revealing it

A story quest's row in `quest_state` keeps its full steps, as an authored quest's row does. The quest rule
(`quest_progress`), the facts a way writes (`facts_written`, `rules/consequences.py`), the next objective, the reading
(`open_steps`), suggestions and fight placement all keep working unchanged. Nothing is stored in a new private
section.

The hidden parts are removed wherever data leaves the server, for rows marked `story: true`.

**Redaction at each boundary:**
- **The player's view** (`edge/api/payloads/player_view.py`): stages after the current one are dropped, along with
  every `told`, `sets`, the endings, and any deadline not yet in force. The current stage keeps its summary and its ways'
  labels. Held quests are left out. This applies to both copies the reducer writes: `simulation_state.quest_state` and
  the sheet's `state.quests` (`foundation/state/reducer.py` `_write_quests`).
- **The raw `game` payload:** the session routes return `"game": session.get("state")` beside the projected session:
  - `edge/api/feature_routes/rpg_session_routes.py` (two places);
  - `rpg_map_routes.py`;
  - `edge/api/payloads/sessions.py`.
  
  In all four, `game` is built from the projected session, so its quests are the redacted rows.
- **Hermes:** the Hermes context (`edge/hermes/context.py`) and the context pack (`edge/hermes/context_pack.py`) get
  the redacted rows. Live quests there are `available`, `active` and `awaiting_chapter` only; `held`, `inactive`,
  ended and archived quests are left out.
- **The turn response:**
  - `TurnOutcome.applied_changes` (`narration/presentation/turn_outcome.py`) reports private changes by type and ids
    only: `QuestAdded`, `QuestChapterAdded`, `SecretAdded`, `GoalAdded` (hidden), `KnowledgeAdded` (a "never" mode or
    a hook), `FactEffectsAdded`, `InventionAdded` for a package person, `BeatAdvanced` for a hidden goal, and a
    story's `FactSet` that is not `known`. `QuestStatusChanged` to `held` and `QuestOffered` are not private: they carry
    only ids (a story quest's `QuestOffered` has an empty `quest`, section 3).
  - `turn_pipeline.proposals` never carries a `gm_story` payload into the response.
  - A turn's `applied` includes the changes folded in at load (`session/turn/run.py`), so this covers the fold turn.
- **Turn history:** every other route that returns quest rows, changes or turn patches (turn rows, history, rewind
  previews) is audited in build step 3 and redacted the same way.
- **The campaign export** (`session/persistence/campaign_transfer.py`) carries the whole document and any pending
  proposals, story rows and `gm_story` payloads included. This is accepted, as it already is for world secrets: an
  export is the owner's own file. An import folds a `gm_story` only against a lead the imported document has noted.
- **The reading** (`open_steps`): for story quests, each way's `label`, not its `told`. Authored quests keep their
  `told` lines as now.
- **The dialogue plan:** hidden goals are left out of `_goals` and `speaker_topics`.
- **The direction call:** hidden goals are left out of `beats`, and story quests appear in `_state` by title and
  current stage only.
- **The game master's panel:** story quests have no `world_model` row, so `entries_met` never counts them and the
  panel would never mention them (`narration/game_master/panel.py`). The panel therefore lists offered and taken
  story quests from the log, by title and current objective only, so "what did I promise him?" is answered.
- **The narrator:** gets the current stage's summary and its ways' labels, the `told` line of the way just taken
  (never the `told` lines of ways not taken, which on the reveal stage hold the truth), and the facts the hero knows.

The hidden truth is a `secrets` entry of the keeper. The existing filters (`secrets_held`, `names_a_secret_here`, and
"a speaker's secrets are never sent to the model") then hold it with no new mechanism.

**The reveal.** When the hero takes a way of the reveal stage, the quest rule emits:
- `SecretRevealed {npc_id, secret, quest_id}`, which moves the secret from the keeper's `secrets` to their knowledge,
  shared freely;
- `KnowledgeShared` from the keeper, so the hero knows it;
- `FactSet quest:<id>:revealed`, with `known` set and the truth as its `told` line, read by the panel's `learned` and
  by `what_has_changed`.

From then on, that known fact is the narrator's evidence (Q-14 matches its claims by subject). The reveal turn's
narration is checked against the committed document, where the secret has already moved, not against the document the
turn started from. Otherwise the narration would be refused on the very turn the truth comes out.

**The keeper says it in their own voice.** When the reveal way is a `talk` to the keeper, the dialogue plan is built
before the turn's changes apply. It still holds the truth as the keeper's secret, so `line_keeps_the_plan` would
refuse a line that says it. So when the plan's settled step (`_settled_now`) is a reveal way, `build_plan` moves that
secret from `secrets` to `reveals` for this line, and the keeper may say it. If the line fails, the way's `told` line
carries the reveal instead.

### 5. Stages, chapters, endings and failure

- **At the end of a chapter** whose story has not reached an ending, the quest rule sets the status
  `awaiting_chapter` and `awaiting_since_minute`, instead of completing it. The chapter job is queued after that turn
  commits, with the key `story:chapter:{quest_id}:{n}`.
  - Its stages come back through `QuestChapterAdded`, which appends them to the row. They are checked as in section 3,
    and the fold refuses a chapter whose number is not the next one.
  - A story has at most 4 chapters.
  - Chapters do not count toward the day's events or the one-new-quest limit.
- **If no chapter comes back.** There is one attempt per chapter, and failure is judged by time alone: a campaign day
  after `awaiting_since_minute`, the quest ends with the ending the facts select.
- **Endings** are tried in order, and the first whose `when` holds is taken. The last one has no `when`, so there is
  always an ending.
  - In a story of one chapter, the checker refuses an ending (but the last) the hero cannot reach (2026-12-06):
    - its `when` reads a story fact that no way or opposition beat sets to that value. An unset fact matches no
      value, so "did not happen" is said by order, not by `false`.
    - or its facts are set only by different ways of one stage, of which the hero takes one.
    - The engine's own facts (`revealed`, `ending`) and a world's facts are not judged.
    - With more chapters to come it is not judged: a later chapter may set the fact.
    - Replayed over the 26 stories that folded in the live runs, it refuses 5, each with a dead ending.
  - The quest rule emits the chosen ending's `sets` as `FactSet` changes. It does not use a quest-level `sets`, which
    can hold only one outcome.
  - Its fact effects (added with the package, each one's `when` on the ending's facts) then do their work: whereabouts,
    standing, a quest that opens (`rules/consequences.py`).
  - Completion pays the reward and adds the giver's thanks, as today.
- **Deadlines:**
  - A stage's `deadline_hours` runs from `chapter_started_at_minute` (new). The current single deadline runs from
    `accepted_at_minute` across every chapter.
  - A quest's `fail_when` facts fail it when they hold, and the giver's regard drops by `FAILED_REGARD`.
  - An opposition beat closes a way by setting a fact that the way's `fact` condition needs (section 8). When it
    closes the last way, it also sets the `fail_when` fact.
- **The opposition:**
  - Its goals have beats like any goal's (`rules/routines.py`). Their conditions are facts the story sets, such as
    `quest:<id>:noticed` from a way's `sets`.
  - Each beat also has a new condition, `quest_open: <id>`, read from `quest_state`. It holds only once the hero has
    taken the quest (`active`, `inactive` or `awaiting_chapter`), so the opposition neither acts before acceptance nor
    after the quest ends. No single writer is needed.
  - Story beats have their own allowance: 2 a day per story, and at most 4 a day across all stories. That stops them
    being starved by `BEATS_PER_DAY` (3, shared, with invented goals last), and stops them starving the world's own
    beats.

### 6. Limits

- At most **2 active** generated quests. Held, available, inactive, archived and ended quests do not count; a
  player's own held director quest does, as it is taken already (`director-quests.md`).
  `accept_quest` (`rules/player/requests.py`) and "set active" refuse above this limit.
- `accept_quest` accepts only `available` quests. Today it refuses only completed, failed and active ones, so it
  would take a held, abandoned, expired, inactive or awaiting quest. Bringing an inactive quest back is the log's own
  "set active" action.
- At most **one new** generated quest a campaign day, counted when the package folds.
- An offer not taken within a campaign day of `offered_at_minute` becomes `expired`. Its opposition retires and no
  regard is lost.

### 7. Managing the quest log

Each action is a turn that takes no game time, makes no model call, and does not count as a meaningful event for the
game master's stall counter (`direction.meaningful`).

| Action | Applies to | What it does |
|---|---|---|
| Set inactive | active | Takes the quest off the play screen's objective line and out of the game master's steering. **The world keeps running** (Q-19). |
| Set active | inactive | Brings it back as it now stands. Refused above the limit. |
| Abandon | active, inactive, awaiting_chapter | The status becomes `abandoned`, and **the giver notices** (Q-20): `FAILED_REGARD` (−10) on their regard. If the giver is `world`, or no longer exists, only the status changes. The package's people, places and items stay in the world. |
| Decline | available | The existing `decline` action, which costs no regard (Q-24). |
| Archive / restore | completed, failed, abandoned, expired | Moves the quest out of the log or back. Nothing changes in the world. |

**How the log shows a quest** (`web/src/features/rpg/RpgQuestLog.tsx`, 2026-12-07): a card per quest, quests under
way first. Each card has a coloured state badge in words ("Under way", "On offer", "Set aside", "Done", "Failed"), who
gave it and the places it leads to (by the campaign's names for their ids), the objective as "Next", the step it is
on of how many with a bar, the steps already done (folded away; the steps ahead are never shown), and its rewards. The
views show how many quests each holds; abandoning or declining is marked and asks first.

**Every consumer of quest status, and what it does with the new statuses.** For `held`, every consumer ignores the
quest except:
- the offer rule and expiry;
- `protected()`, which protects its giver;
- fact-effect `closes`, which expires it.

Held quests are also left out of the scene, of lore links, and of Hermes (section 4).

| Consumer | `inactive` | `awaiting_chapter` | `abandoned`, `expired` |
|---|---|---|---|
| `QuestStatusChanged` Literal (`changes.py`), `extract._QUEST_STATUSES` (`foundation/state/extract.py`) | added | added | added (`held` too) |
| `quest_progress` (`progress.py`) | runs (deadlines, tallies, steps) | deadlines and `fail_when` only | skipped |
| `open_steps` (`progress.py`) | listed | not listed | not listed |
| place arrival (`rules/quest/arrival.py`) | runs | skipped | skipped |
| fight placement of a defeat step (`rules/combat/fight.py`) | runs | skipped | skipped |
| fact-effect `closes` (`consequences.py`) | fails it | fails it | no effect |
| `protected()` (`direction.py`) | protects the giver | protects the giver | no |
| `meaningful` (`direction.py`) | status changes from log actions don't count | counts | abandon doesn't count |
| `accept_quest`, `_offerable`, `_hero_quests` (`requests.py`, `plan.py`) | not offerable; shown in the hero's quests | shown | not offerable |
| `requests.status()` | listed as inactive | listed as waiting | not listed |
| suggestions (`session/turn/suggestions.py`) | no suggestions | none | none |
| `ended_at_minute` (`reducer.py`) | not set | not set | set |
| direction call `_state` (`direction_call.py`) | left out | title and stage only | left out |
| play screen objective line | left out | "waiting for what comes next" | left out |

**Search** runs on the page with no model call. It matches the redacted row's title, detail and giver, and the log
filters by status. Matching places and the stages done, and filtering by giver, place and authored or generated, are
not built.

### 8. New step conditions

`reach`, `talk`, `hold`, `defeat`, `check` and `companion` stay. Three are added, for authored and generated quests
alike:

- **`give`:** an item handed to a person. `ItemRemoved` (already "used, sold, given") gets an optional `to_npc`,
  which the existing give mechanic (`rules/interactions/items.py`) sets. The condition matches it this turn.
- **`fact`:** a world fact holds a value. Its fields are `subject` (the fact) and `value`.
- **`regard`:** a person's regard for the hero is at least a value. Its fields are `subject` (the person) and
  `at_least`.

Each gets its fields in `world_play_sections.QuestCondition`, its serialisation in `_condition_play` and
`_condition_canon`, its release check, its package check, its `_holds` case and its world-editor field. `before` was
dropped: stage deadlines and beats that close ways (section 5) cover interception without timestamps on facts.

### 9. Where generated quests live

- **Authored worlds too:** quests are generated in authored worlds, Aurelia and Vesper-9 included (Q-17).
- **The author can switch it off:** it is on by default, and the world editor has a switch (Q-21).
  - The setting is kept in the world's metadata and survives bundle export and import.
  - It is copied into each new campaign.
  - A campaign that lacks it reads it as on. This is a read default, not a reshape.
- **Campaign-only:** a package stays in the campaign that made it and is never filed or published (Q-18, section 3).
  Other inventions keep their path (`session/lore_review.py`).

## State it changes (StateChange types)

**New changes:**
- `LeadNoted` and `LeadUsed`;
- `QuestAdded` and `QuestChapterAdded`;
- `SecretAdded` and `SecretRevealed`;
- `GoalAdded`, `KnowledgeAdded`, `FactEffectsAdded`;
- `QuestArchived`.

**Extended changes:**
- `QuestStatusChanged`: the statuses `held`, `inactive`, `abandoned`, `expired` and `awaiting_chapter`;
- `ItemRemoved`: an optional `to_npc`.

**Reused:** `InventionAdded`, `QuestOffered`, `FactSet`, `KnowledgeShared`, `RegardChanged`, `StandingChanged`, and
the fact-effect whereabouts.

**Registration:** each new mechanic goes into `PipelineMechanic` (`session/turn/planning.py`). Each new change type
goes into `extract.CHANGE_SECTIONS` (from which `CHANGE_WRITES` is derived), `MECHANIC_OWNERS`
(`src/tests/unit/rpg/test_mechanic_owners.py`) and the private-change list of the turn outcome (section 4). No new
section is added: the quest row lives in `quest_state`, and goals, knowledge, secrets and fact effects live in the
world model, which is never projected.

## What the narrator is told

- The current stage, and the way the hero just took with its `told` line.
- The facts the hero knows, including `quest:<id>:revealed` after the reveal.
- Never future stages, the endings, the keeper's unrevealed secret, or hidden goals.

Story text is world text, so it is untrusted data in every prompt.

## Build order, document versions and gates

1. **Quest log management** (section 7, with expiry and the status table).
   - Document version: a new one, for the new statuses, `archived` and `offered_at_minute`. Its upgrade in
     `session/upgrades/` fills the defaults.
2. **The new step conditions** (section 8), for authored worlds first.
   - Document version: none. The new conditions are only in new canon, and `to_npc` is optional.
3. **Leads, the story job, the package fold, redaction, the reveal, endings and failure** (sections 1 to 6 and 9).
   - Document version: a new one, for the quest fields `story`, `endings`, `chapter_started_at_minute`,
     `awaiting_since_minute`, the leads, and the knowledge `hook` flag.
4. **Chapters** (`awaiting_chapter`, the chapter job and its time-out).
   - Document version: in the same version as step 3 if they ship together, otherwise a new one.

**Gates** (§6) for every step:
- the RPG Python suites;
- the playthrough suite (`src/tests/rpg/playthrough`);
- the published-world golden (`src/tests/characterization`), with any diff explained;
- `test_mechanic_owners`;
- architecture lint and metrics at 0;
- ruff, web tests, typecheck and build for the play screen and world editor.

Step 3 also changes the intent reading (`pledge`) and adds a prompt. It therefore runs the intent gate, the narration
gate and the prompt golden. It also adds a **story-quality gate**, which is model-dependent and run when the story
prompt changes. It scores a fixed set of leads for stakes, choice and surprise (as in the owner playtest rubric,
RQ-5.0) and checks that no hidden truth appears before its reveal. It is `scripts/rpg_story_eval.py` (with the
pledge reading on 30 typed lines); its first run (2026-12-06, `docs/measurements/rpg-story-quests-2026-12-06.json`)
folds 9 of 10 stories after prompt v2 and four checker fixes, and scores 3.78, 3.67 and 3.78: under the target of 4.
Three quality passes the same day (15 leads, Vesper-9's included) bring it to 3.8 to 4.0 a score with 10 or 11 of 15
folding; the judge rarely gives a 5, so the mean of 4 is reached only when no story draws a 3.

## Scenarios (scripted model, RQ-0.3 suite)

**Leads and packages**
- A pledge on a homeless man's goal notes a lead. The package folds as `held`, and the offer comes on the first turn
  he is with the hero, setting `available` and `offered_at_minute`. Until then he is protected, and the opposition
  does not act.
- An offer whose `fail_when` already holds expires instead of being offered.
- An undo of the lead turn makes the late package refused, even when the new timeline notes a lead on the same topic.
- A failed story job's proposal uses up the lead with no other change.
- A second lead while one is pending, a lead on a topic an open quest already has, and a lead in a world that switched
  generation off each note nothing.
- Packages are refused, with no state change, for:
  - an unknown reference;
  - a reward outside the budget;
  - a world secret in the text;
  - the hidden truth outside the reveal;
  - a fact contradicting one that holds;
  - too many entries;
  - a beat that moves a protected person.
- A package and a later `gm_invent` file only the latter for review.

**Privacy and the reveal**
- On the fold turn and on later turns, none of these contain the hidden truth, the future stages, the endings, the
  `told` lines or the hidden goals:
  - the player view (both quest copies);
  - every `game` payload;
  - the turn response (`applied_changes`, including hidden beats and unknown story facts, and `proposals`);
  - the history routes;
  - the Hermes context;
  - every model prompt.
- Held quests appear in none of them, can't be named by the reading, and can't be accepted.
- A `talk` reveal way: the keeper's line states the truth and is shown. The turn's narration may also state it and is
  not withheld. Afterwards the truth is a known fact, and the panel lists it as learned.
- The reveal stage's untaken `told` lines never reach the narrator.

**Stages, chapters and endings**
- A way's `sets` selects an ending, and that ending's fact effects move the man to his flat.
- `fail_when` fails the quest. A stage deadline runs from the chapter's start.
- A chapter's end waits as `awaiting_chapter`, and the next chapter continues from the facts. A chapter numbered out of
  order is refused. With no chapter after a day, the quest ends with the ending the facts select.
- The opposition's beat sets a fact that closes a way, and its beats stop once the quest has ended.

**Quest log**
- Set inactive: the objective line clears, but the deadline, the steps, arrival and `talk` steps still count, and the
  giver stays protected. Log actions don't reset the stall counter.
- Accepting and set active are refused above the limit.
- Abandon lowers the giver's regard by 10, or changes only the status for a `world` giver. Decline and expiry cost
  nothing.
- Archive changes nothing in the world, and search still finds the quest.

**Step conditions**
- `give`, `fact` and `regard` steps each complete a stage.

## Out of scope

- Generated main quests (`quests.md`).
- Sharing a generated quest with the world or with other campaigns (Q-18).
- Leads from a speaker's improvised words.
- Quests for more than one player.

## Open questions

- **Q-24 (settled, owner 2026-12-06: no):** Do declining an offer, or letting it expire, cost regard? Q-20 covers abandoning a quest the
  hero took. The proposed answer is no: only abandoning a taken quest costs regard.
