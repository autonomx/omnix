# RPG architecture review, 2026-12-25

A review of `src/app/apps/rpg` (1,672 Python files, about 366,000 lines) and, more lightly, `web/src/features/rpg`, at
`ee4f14f92d`. It covers four subjects: deepening modules and simplifying interfaces, anti-patterns, duplicate code, and
patterns that will scale. Sections 4 to 6 look closely at the intent reader, the older narrator and the World Forge
validators. Section 8 checks the proposals against the owner decisions in roadmap §7.

**Status: every step of section 9 is built, 2026-12-25.** All of it is on `main`:
the first three (Q-1100 to Q-1102), then the rest with four small decisions (Q-1103 to Q-1106). Section 11 says what was built, where it
differs from the proposal and what is still open. Sections 1 to 7 and 10 describe the code as it was reviewed, before
those changes. The counts come from static analysis (Python `ast`). Where a finding was only counted and not read, it
says so. Section 10 lists what was not checked.

## Summary

The turn design is sound: pure rules, a closed set of changes, one reducer and enforced contexts. The trouble is inside
those boundaries. Adding a mechanic means editing many files, rule packages import each other freely, and small helpers
get copied instead of shared.

The three closer looks found:

- **Intent reader:** one 473-line function corrects the model's reading by matching the player's words. Its order carries
  meaning that is written down nowhere, and its corrections are recorded as if the model had made them.
- **Older narrator:** about 12,150 lines stay in the engine for one compatibility route that our web app does not call.
- **World Forge validators:** the audit registry is good. Around it, 14 gate functions can no longer run, and the
  authorship check exists in two versions.

No owner decision was found that forbids any proposal here. Three proposals needed a new owner question; all three are
answered (section 8).

## 1. Deepen modules, simplify interfaces

### 1.1 Mechanics have no single home

- `_resolve_turn` (`session/turn/resolution.py:276`) is one 667-line function that handles about 40 mechanics.
- Facts about each mechanic also sit in tables in `session/turn/planning.py`, `session/turn/told.py`,
  `rules/direction.py`, `rules/intrigue/gate.py` and others.
- `burn` is named in ten such files outside its own crime rules (`direction`, `intent/reading`, `intrigue/gate`, `bed`,
  `intent_prompt`, `planning`, `player_text`, `resolution`, `told`, `unplayed`), plus the owners test.

### 1.2 Interfaces that are too wide

| Interface | Problem | Change |
|---|---|---|
| `fight` (`rules/combat/fight.py:221`) | 33 parameters, covering both opening a fight and acting in one | `open_fight(Opening)` and `act(Command)` |
| `PlannedAction` (`session/turn/planning.py`) | One flat set of fields for every mechanic | A payload type per mechanic |
| `word_row` (`rules/word/records.py:137`), `commit_turn` (`rpg_repository.py:461`) | 21 parameters each | Pass one record |
| `foundation/state/access.py` | 82 accessors returning `Any` | Typed views such as `world.person(id)` and `world.place(id)` |

The missing typed views matter most. The raw `simulation` mapping is a parameter 5,453 times, there are 39,962 constant
`.get("...")` calls, and `_name(simulation, npc_id)`-style helpers have been rewritten dozens of times.

## 2. Anti-patterns

- **Tangled rule packages.** Counting imports inside functions, 439 modules form a single cycle, mostly under `rules/`.
  AL017 checks only imports between contexts, so nothing catches this.
- **Imports hidden in functions.** There are 7,641. About 88% of the distinct module links could move to the top of the
  file without creating a cycle (4,717 of 5,357, found greedily, so the exact number depends on the order tried). Check
  startup cost first: some may be lazy on purpose.
- **Order kept in comments.** `session/turn/consequences.py:199` runs about 50 lambdas in sequence. Some receive
  `applied` and others `[*applied, *changes]`, so a wrong choice is easy to miss.
- **Hand-repeated bookkeeping.** `run_planned_turn` (`session/turn/run.py:50`) repeats "reduce, add to the list, note the
  facts" about 12 times. `_Working.fold` (`session/turn/world_tick.py:142`) already does this in one call.
- **Reducer rules kept away from the changes.** `foundation/state/reducer.py` tries 18 handler families in turn. Its
  child-protection check depends on lists of type names (`HARMS`, `_NAMED_BY_ID`), so a new harmful change is unprotected
  until someone adds it there.
- **Private names used across modules.** There are 1,023 such imports, a sign that some files were split by size rather
  than by subject.
- **Possibly swallowed errors.** Of 383 broad `except Exception` handlers, about 100 neither re-raise nor visibly log.
  Some do return the error to the caller, so they need reading one by one.

## 3. Duplicate code

233 groups of structurally identical functions, with 557 extra copies. The examples below were read; the smaller groups
need checking before anyone merges them, because the comparison ignores the names of the functions called.

- **Value helpers.** `_int` is defined in 65 files with 13 different bodies. Text `"5"` reads as 5 in
  `rules/crime/bounties.py:41` but 0 in most others. `foundation/safe_values.py` already exists for this.
- **The current day.** More than ten helpers compute it. `people_memory.today` (`rules/people_memory.py:85`) counts from
  1 and the others from 0. No place was found that mixes them, but the shared name invites it.
- **Route errors.** Nine route files each define `_raise_domain_error`. Two return 422 for a validation error; the other
  seven would return 409, since pydantic's `ValidationError` is a `ValueError`.
- **Rule results.** 64 classes carry `changes` and `lines`, most with some mix of `refused`, `minutes` and `rolls`.
- **Economy.** `_recent` is the same in `rules/economy/hauling.py:116` and `story.py:403`, and `_measure` in
  `markets.py:93` and `routes.py:135`.
- **World generation.** `_blocked_marker_rows` (`genesis/worlds/generation_authorship.py:353`,
  `generation_authorship_signing.py:537`) and `graph_from_payload` (`generation_payloads.py:14`,
  `generation_publication.py:53`) each exist twice.
- **Upgrades.** Six document upgrades only add an empty section, each in a module of its own.
- **Web.** `record`/`recordValue` and `humanize` are rewritten in many files, and several API clients repeat the same
  error parsing. `RpgCampaignCharacterStep.tsx:105` holds about 30 separate `useState` values that should be one reducer.

## 4. The intent reader

Files: `session/turn/intent.py` (998 lines) and its `intent_*.py` siblings. `intent.py` was read closely, the siblings
mostly in outline.

### 4.1 One long chain of corrections

`_read` (`intent.py:523`) asks the model for a reading, then corrects it. It is 473 lines long, with 93 `if` statements,
61 returns and 23 imports inside the function.

- **The order is the meaning, and nothing states it.** Most corrections return at once, so an earlier one hides every later
  one. Each comment quotes the player's line that caused it, but not what it must run before or after.
- **Five places decide what a reading means:** before validation (`_with_ids`), inside it (`valid_readings`, line 246,
  which also changes a reading's family), in `_read`, in `decide` (line 453), and again after `decide`.
- **The same code is repeated.** `_read` builds an `IntentCandidate` by hand 38 times. Fifteen lines of the file repeat the
  guard `not _called(scene, text)`.
- **The file is full.** It is at the 1,000-line limit, so new corrections go to siblings chosen by available space.
- One small leftover: the prompt context includes `PLACES` twice (lines 547 and 550).

### 4.2 Corrections are recorded as the model's own

Across the intent files, `reason="model_reading"` is written 43 times, mostly where code made the decision. Only a few
corrections give their own reason, such as `work_asked`. A trace or a gate therefore cannot tell what the model read from
what a rule changed, and nobody can say which corrections are still needed.

### 4.3 The status note no longer describes the code

`docs/rpg/current-state.md` says of EV-9 that "no rule reads the player's words". The intent files now hold about 58
compiled patterns and 33 inline regex calls, most of them reading the player's line. Each may be justified, but the note
or the code should change. Roadmap §4.6 still describes the command grammar that EV-9 removed.

## 5. The older narrator

A turn's prose comes from `narration/narrative_engine`. Beside it stands an older stack: the scene narrator and its
grounding in `narration/ai`, all of `narration/response_generation`, and `narration/runtime_narration_*.py`.

**The older stack has one way in:**

1. `POST /api/rpg/adventure/simulate-step` (`edge/api/compat_router.py:106`)
2. `advance_world_simulation` and its conversation hook (`session/conversation_hooks.py`)
3. an `rpg.narration` job of the kind `ambient_conversation`
4. `run_narration_request` (`session/narration_jobs.py`), which calls the older narrator

No hand-written code in `web/src` calls that route; it appears only in the generated API types. The same job type already
retires player turns without narrating them (`session/jobs/narration_job.py`). About 12,150 lines of functions are
reachable only through this path, out of 29,071 in `narration`. Eleven test files import the stack.

Other findings:

- **Unreached code.** Nothing in the app reaches `narrative_engine/world_forge.py` (348 lines of functions) or
  `scene_change.py` (97). The package's `__init__` only re-exports them.
- **Three systems check claims:** `narrative_engine` (`validation.py`, `claims.py`), `response_generation/claim_ledger.py`
  and the grounding files in `narration/ai`. Owner decision Q-14 should have one implementation, the first.
- **A guard in place of a deletion.** `narrative_engine/legacy_retirement.py` scans source files to prove the older stack
  does not publish prose. Deleting the stack removes the need for it.

**Proposal:** retire the route's ambient narration, then the stack, its tests and its prompts in the prompt registry. Two
things to settle first: whether anyone outside this repository calls the route, and what to do with jobs already queued.
`write_conversation_line`, the other half of the hook, needs its own check.

## 6. World Forge validators

Files: `genesis/worlds/generation_*.py`. There are 27 audit modules with about 8,600 lines.

### 6.1 What already works

`graph_audit.py` defines `GraphAudit(name, report, require)`, and `generation_compilation.py` runs 26 audits from one
registry with one signature. Copy this shape elsewhere; do not replace it.

### 6.2 What to simplify

- **Fourteen gates can no longer run.** Q-308 made 14 of the 26 audits advisory, and `_require_certified` skips those. Their
  `require_*` functions and error classes remain registered but have no production use.
- **Each blocking audit does its work twice.** The report and the gate each compute the issues. A certified release does
  this before and after normalising, so four times in all. The gate could read the report's result.
- **One issue class per audit.** There are 25, nearly all `code, path, message, evidence` plus one or two ids. Six of the
  starter-area classes have exactly the same fields.
- **Copied helpers.** Among the 27 modules, `_normalise` is defined in 7, and `_domains`, `_payload` and
  `_signature_payload` in 6 each.
- **Two result styles.** The newer play-section checks return plain sentences, the audits return issues with codes.

### 6.3 Authorship is checked by two versions of the code

- Every enforcement point found uses the signed check (`generation_authorship_signing.py:560`). The unsigned
  `validate_publishable_authorship` (`generation_authorship_runtime.py:453`) has no caller in the app, only tests.
- The two versions copy their helpers, and three functions define which strings count as lore. If those definitions drift,
  a string could be signed under one and checked under another.
- **To check:** `generation_publication_guard.py` takes the policy from the topic's metadata. If that is missing it passes
  an empty policy, where `validate_policy_bound_authorship` would fall back to the signed one. Whether a real run can get
  there was not settled. (Settled since: section 11, "The small decisions".)

This is a trust boundary. Merge the helpers first, with the signed tests as the guard, and remove the unsigned check as a
separate change.

### 6.4 One function runs a whole topic job

`execute_claimed_world_topic_job` (`generation_coordinator.py:211`) is 483 lines. It claims, generates, validates, stores
and handles failure, and it stores a result in three places with nearly the same twelve arguments. Split it into those
phases around one `TopicJob` record and one `store` helper.

## 7. Patterns that will scale

### A. One registration per mechanic

Pure facts live in `rules` and resolvers in `session`, so the context order holds:

```python
# rules: data only
"burn": MechanicFacts(action="burn", family="crime", pace="busy", in_fight=False)

# session/turn
RESOLVERS = {"burn": burning, "rite": rite, "treat": treated}
```

`_resolve_turn` becomes the shared refusals plus a lookup. A test checks that both tables cover every mechanic.

### B. One result type

A shared `Outcome(changes, lines, minutes, refused, rolls, record)` and one function that turns it into a `Resolution`.
That replaces most of the 73 hand-written refusal returns.

### C. One turn accumulator

Move `_Working` to its own module and use it in the runner, the consequences and the world tick.

### D. Declared steps

Each consequence or daily system takes the same `TurnContext`:

```python
Step("crime", crime_consequences, after=("law",), when=met_someone)
```

Keep today's order as an explicit list, and let a test check the `after` constraints.

### E. Reducer lookup by change type

A dictionary from change class to handler, with `harms` and `actor` declared on the class. A missing handler then fails
at startup.

### F. Public entry points for rule packages

Each package exposes a small `api.py`. A new lint freezes today's cross-package cycles and private imports, and the
counts may only fall.

### G. Named, ordered intent corrections

```python
Correction("meal_from_pack", families={"use", "buy"}, when=eats_own_food, apply=eat_from_pack,
           example="I eat a meal")
```

One loop runs the list in its written order and records the correction's name as the reason. Each rule package keeps its
own matcher beside its rule, and each example becomes a test. The model's original reading is kept in the trace. This adds
no model call.

### H. One issue type for World Forge audits

`WorldIssue(code, path, message, subject, evidence)` and a shared `TopicWorld` that indexes entities, aliases and places
once. An audit then supplies one function that returns issues, and the registry derives the report and the gate and marks
the audit blocking or advisory. Reports are stored and shown in the review screen, so their saved form and issue codes
must not change.

## 8. Check against the owner decisions (roadmap §7)

No decision was found that forbids patterns A to H. These set limits on them:

| Source | What it means here |
|---|---|
| Roadmap §4.1 and §4.3 | One reducer, one save, one owning rule per mechanic. B to E must keep this, and A must keep `test_mechanic_owners.py`. |
| Stored turns and campaign documents | Change type names, the document's shape and its key order must survive B and E. |
| Q-12, Q-14 | A speaker's secrets never reach the model, and a claim is matched by its subject. Both stay in the current narrator. |
| Q-148 to Q-150 | The narrator may add ambient detail and ordinary props. Older grounding code must not be reused in a way that refuses them. |
| F1 latency gate | G must not add a model call. |
| Q-308 | The 14 advisory audits stay advisory. H changes their structure, not their effect. |
| Roadmap §9 | World Forge quality is outside that roadmap, so H is separate work. |

Three questions for the owner, each **decided as recommended** on 2026-12-25 (Q-1100 to Q-1102):

1. **May the older narrator and the ambient narration of `simulate-step` be deleted?** Recommended: yes, once it is
   confirmed that nothing outside the repository uses the route.
2. **May the unsigned authorship check be deleted?** Recommended: yes, after its tests are moved to the signed one.
3. **May an intent correction be removed when it no longer changes any reading?** Recommended: yes, but only when its own
   example line passes without it, since each was added for a real line.

## 9. Order of work

1. **Record names for intent corrections** (the first half of G). **Built.** Small, and it starts collecting the evidence for question 3.
2. **Share the helpers** (section 3 and 6.2). **Built.** Low risk, but the `_int` versions behave differently, so go one group at a
   time.
3. **Delete the older narrator.** **Built.** It removes the most code and one of the claim checkers.
4. **Turn accumulator and result type** (C, B). **Built.**
5. **Mechanic registry** (A). **Built.** A few mechanics per commit. This has the largest lasting benefit.
6. **Reducer lookup and declared steps** (E, D). **Built.** The published-world golden should not change.
7. **Lint for rule packages** (F). **Built,** but for the `api.py` of each package. Add the freeze early,
   since it only stops the counts from growing.
8. **The rest of G, then H and the topic job.** **Built.** Compare the intent set before and after G; the readings should be the same.
9. **Typed views and the `fight` split.** **Built;** the views for the first readers only, the rest as each area is touched, not as one rewrite.

## 10. What was not checked

- No test, lint, gate or live run. "Reached" and "unreached" come from a static trace by name. It counts too many calls
  rather than too few, but it cannot see a call made through a string.
- Roadmap §7 was not read in full. The rows that mention these areas were read, many only in their opening part; others were
  matched by keyword, and some rows cover a whole range of questions decided in a design note.
- Whether anything outside this repository calls the compatibility routes.
- The audits' rules themselves: this review covers their structure, not whether each one judges a world correctly.

## 11. What was built, 2026-12-25

No campaign's document changed shape, no change type was renamed, no prompt sent on a turn changed and no model call was
added. Where a rewrite was compared with the code it replaced, its part below says how.

### Shared helpers (section 3, step 2)

- **Python:** about 480 private copies in some 350 files now come from `foundation/safe_values.py`,
  `foundation/state/reads.py` (names, clocks and places of a campaign), `edge/api/route_helpers.py`,
  `genesis/worlds/topic_graph.py` and `foundation/core/determinism.py`.
- **Integers:** the versions that read a value differently kept their behaviour under names of their own. The docstring
  of `safe_values.py` says which one accepts what.
- **Economy:** `market_trade.last_offered` and `routes.region_measure` replace the two pairs.
- **Web:** `rpgValues.ts` reads loosely typed values, and `api/rpgRequest.ts` holds the request and refusal handling of
  the eight world clients. About 85 copies went. Readers that differ on purpose stayed, such as the ones that keep spaces.

### One accumulator, one result, one table of asked-for acts (B, C, step 4)

- `TurnWorld` (`session/turn/turn_world.py`) is the campaign as the turn has it so far. The runner, the world's tick and
  the consequences each had their own copy of its loop.
- Every rule answers with a `RuleOutcome` (`changes`, `lines`, `minutes`, `refused`, `rolls`, `record`). `refuse`,
  `done_in` and `came_to` (`session/turn/resolved.py`) replace about 130 results built by hand.
- What the play screen asks for by name (a card, a pack button, a click on the map) is one table
  (`session/turn/structured.py`). `run.py` is 515 lines and no longer knows the acts one by one. An action type nothing
  answers to is refused; it used to reach the grid.

### Declared steps (D, step 6)

`STEPS` in `session/turn/consequence_steps.py` lists what a turn led to, each step with what it reads and what it must
come `after`. One loop runs them in the order they had. `test_consequence_steps.py` holds the order to the constraints.

### One registration per mechanic (A, step 5)

- `MECHANICS` (`rules/mechanics.py`) has a row per mechanic: owner, words, pace, guise and gates. It replaces ten tables.
- `RESOLVERS` (`session/turn/resolution.py`, now 123 lines) names the function that plays each one. The functions are in
  `session/turn/acts/`, by subject. A test holds both tables to every mechanic there is.
- `PlannedAction` keeps one flat set of fields. A payload type per mechanic (1.2) was not built.

### Reducer lookup (E, step 6)

Each of the 504 changes has one function, marked `@writes(TheChange)`, in a `reduce_*.py`. The engine doesn't start with a
change nobody writes or one written twice. Whom a change harms and whether it binds its actor stand on its class. Old and
new reducers gave the same document, patch or refusal for an example of every change, for adults, children and an empty
campaign.

### Lint for rule packages (F, step 7)

AL024 counts the pairs of rule packages that import each other, AL025 the private names used outside their package. Both
can only fall. They began at 108 and 182; "The follow-up" below says where they are now.

### Intent corrections (4, G, steps 1 and 8)

- The reader's 80 or so corrections are named functions in `session/turn/corrections/`, by subject, each with the
  player's line it was written for. `corrections/order.py` states the order; `session/turn/intent_line.py` runs them.
- The names go to the log and to the intent evaluation's report. `IntentCandidate.reason` is unchanged, and no rule reads
  the names.
- Compared with the old reader on the 215 answers the tests record and about 200,000 crosses of them, the readings are
  the same but in one case, which the old reader crashed on: a growth named when the model returned no reading at all.
- The model's intent gate was not run. Its prompt is unchanged.

### World Forge audits and the topic job (6.2, 6.4, H, step 8)

- All 26 audits state what they find as a `WorldIssue` and are registered once as a `GraphAudit`. One with an error type
  is a gate, one without is advisory; the 14 of Q-308 stay advisory. A certified compile runs each audit once.
- There is no `TopicWorld` class. The shared readers are functions in `topic_graph.py` and `signature_contract.py`. Nine
  kinds of issue keep their own saved form.
- Saved reports and issue codes are the same on about 21,400 recorded and altered worlds, with one exception. The
  countervailing-power audit named different groups from run to run, following Python's hash order; now it always names
  the same ones.
- `generation_topic_job.py` runs a job in phases (claim, contract, spool, generate, store, fail) around one `TopicJob`.
  33 scenarios gave the same calls and answers before and after.

### The `fight` split and typed views (1.2, step 9)

- `open_fight(Opening)` and `act(Command)` replace the function of 33 parameters (`rules/combat/opening.py`, `fight.py`,
  `command.py`). 13,179 recorded calls gave the same result.
- `world_view.py` gives typed views of a campaign's people and places. 45 reads of a single row go through it or
  through a reader that already existed. The other direct reads change as their areas are touched.
- `word_row` and `commit_turn` keep their parameters. A record type would only repeat the stored row's field list.

### The older narrator (5, Q-1100, step 3)

- **Deleted:** the stack and its entry, 57 files, and ten test files that tested only the stack.
- **More than section 5 named:** seven helper files outside it, each used by only one file of the stack:
  `narration/dialogue_state.py`, `narration/npc_dialogue/intelligence.py`, `narration/prompt_profiles.py`,
  `narration/dialogue/npc_response_architecture.py`, and `current_turn_prompt_contract.py`, `grounding_validator.py` and
  `provider_payload.py` in `narration/presentation`.
- **Two modules that lost their last caller:** `foundation/persistence/narration_event_repository.py` and
  `world/memory/npc_memory_recall.py`. The project keeps its count of unreachable modules at 0.
- **Queued jobs:** any `rpg.narration` job still in the queue completes as `retired`, without loading or saving a campaign.
- **Kept:** the route, the old conversation engine and `write_conversation_line` (Q-443).

### The unsigned authorship check (6.3, Q-1101)

- **Deleted:** the unsigned check. Its tests moved to the signed check first.
- **More than Q-1101 named:** the unsigned functions that wrote authorship, and the older structural repair proof. No app
  code called either, and each has a signed or path-aware version in use.

### The small decisions (Q-1103 to Q-1106)

- **`legacy_retirement.py` is deleted** (Q-1103). A turn no longer records its scan of the source files. The column
  `deletion_audit_jsonb` stays for the turns that have one.
- **`narrative_engine/world_forge.py` and `scene_change.py` are deleted** (Q-1104).
- **The table `omnix_rpg_narration_events` is dropped** (Q-1105; migrations 0239 and 0240). A build from before these
  migrations will not start on a database that has them.
- **The empty policy at publication** (Q-1106; 6.3, "To check"). An older run that kept no graph could reach it. A node
  without a policy is now held to the one its own ledger was signed with.

### The follow-up

- **Independent review.** Four reviewers read the merged changes and found no change of behaviour. What they did find is
  fixed. The one that mattered: 34 change types put their own dicts and lists into the document, so a later write in the
  same turn could alter what the turn had recorded. The reducer now hands each writer a copy.
- **Error handlers.** Every broad handler was read. Each now logs the failure, names the errors it expects, or is gone;
  24 that report the failure another way stay (AL026). Three hid real bugs: scene lore was reported as saved when
  nothing had kept it, a topic whose result was stored could be marked failed, and a mistyped persistence mode silently
  used memory.
- **Rule packages.** 108 pairs are now 64, and the 182 private names are 0. What two packages both need moved below them.
  No package has an `api.py`: a module's `__all__` says what it offers.
- **The play screen and the hero's step.** `RpgWorkspace.tsx` is a frame of 87 lines over three columns. The hero's
  choices are one form (`useRpgHeroForm`), and each section of the step is a component.

### The last open points

- **Imports inside functions (2).** 2,070 are left of 7,518; the rest stand at the top of their module. Each one left has
  a reason: about 1,300 of the names are replaced by a test where they are defined, about 500 would close an import
  cycle, about 350 keep a heavy library or another feature out of the start, and 50 have a comment saying why. Loading
  the RPG feature takes 2.6 s against 2.1 s, because more of it is read at once. A start without the RPG still reads none
  of it.
- **Rule packages.** 64 pairs are now 57. Shared rules moved to where their readers are: `politics/matches`,
  `economy/standing`, `quest/limits` (stories under way at once) and `crime/watch` (the watch on duty). What a captive's
  death brings their family is folded by the day rule.
- **The document upgrades (3).** Ten versions that only added an empty part are rows of one table,
  `session/upgrades/empty_parts.py`. The rest keep a module each, since each does something of its own.
- **`PostgresRpgWorldForgeRepository` and its table are deleted** (migration 0241). A build from before it will not start
  on a database that has it.
- **What entering the RPG loads** is 638 KB, from 749 KB: World Forge's editor is downloaded when World Lore is opened.
  The budget came down with it, from 674 to 640 KB.

### What stays as it is

The 57 pairs left are not planned work. Most are a rule asking the rule that owns the answer: what a fine is, who is
held, whether somebody is trusted. Moving single functions no longer parts a pair without putting a rule where it doesn't
belong. Merging was counted too: dialogue with party, or crime with economy, would remove six pairs each and make one
package of two subjects. AL024 keeps the count from growing.
