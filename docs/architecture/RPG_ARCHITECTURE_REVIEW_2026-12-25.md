# RPG architecture review, 2026-12-25

A review of `src/app/apps/rpg` (1,672 Python files, about 366,000 lines) and, more lightly, `web/src/features/rpg`, at
`ee4f14f92d`. It covers four subjects: deepening modules and simplifying interfaces, anti-patterns, duplicate code, and
patterns that will scale. Sections 4 to 6 look closely at the intent reader, the older narrator and the World Forge
validators. Section 8 checks the proposals against the owner decisions in roadmap §7.

**Status: the owner accepted all three recommendations of section 8 on 2026-12-25, and those parts are built on the
branch `rpg-arch-cleanup`. Section 11 says what was built and what was left.** The rest is still a proposal. Sections 1
to 7 and 10 describe the code as it was reviewed, before those changes. The counts come from static analysis (Python
`ast`). Where a finding was only counted and not read, it says so. Section 10 lists what was not checked.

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
  there was not settled.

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
2. **Share the helpers** (section 3 and 6.2). Low risk, but the `_int` versions behave differently, so go one group at a
   time.
3. **Delete the older narrator.** **Built.** It removes the most code and one of the claim checkers.
4. **Turn accumulator and result type** (C, B).
5. **Mechanic registry** (A), a few mechanics per commit. This has the largest lasting benefit.
6. **Reducer lookup and declared steps** (E, D). The published-world golden should not change.
7. **Lint for rule packages** (F). Add the freeze early, since it only stops the counts from growing.
8. **The rest of G, then H and the topic job.** Compare the intent set before and after G; the readings should be the same.
9. **Typed views and the `fight` split**, as each area is touched, not as one rewrite.

## 10. What was not checked

- No test, lint, gate or live run. "Reached" and "unreached" come from a static trace by name. It counts too many calls
  rather than too few, but it cannot see a call made through a string.
- Roadmap §7 was not read in full. The rows that mention these areas were read, many only in their opening part; others were
  matched by keyword, and some rows cover a whole range of questions decided in a design note.
- Whether anything outside this repository calls the compatibility routes.
- The audits' rules themselves: this review covers their structure, not whether each one judges a world correctly.

## 11. What was built, 2026-12-25

### Names for intent corrections (4.2, step 1)

`session/turn/intent_corrections.py` gives each correction a name when it changes a reading. The names go to the log and
to the intent evaluation's report. Readings, prompts and `IntentCandidate.reason` are unchanged, and no rule reads the
names. The duplicate `PLACES` (4.1) is gone, and the status note (4.3) now says that the corrections read the player's
words. The rest of G, one ordered list of corrections, is not built.

### The older narrator (section 5, Q-1100)

- **Deleted:** the stack and its entry, 57 files, and ten test files that tested only the stack.
- **More than section 5 named:** seven helper files outside it, each used by only one file of the stack:
  `narration/dialogue_state.py`, `narration/npc_dialogue/intelligence.py`, `narration/prompt_profiles.py`,
  `narration/dialogue/npc_response_architecture.py`, and `current_turn_prompt_contract.py`, `grounding_validator.py` and
  `provider_payload.py` in `narration/presentation`.
- **Two modules that lost their last caller:** `foundation/persistence/narration_event_repository.py` and
  `world/memory/npc_memory_recall.py`. The project keeps its count of unreachable modules at 0.
- **Queued jobs:** any `rpg.narration` job still in the queue completes as `retired`, without loading or saving a campaign.
- **Kept:** the route, the old conversation engine and `write_conversation_line` (Q-443).

Left in place, each a decision of its own:

- `narrative_engine/legacy_retirement.py` runs on every live turn and stores its audit. Removing it changes what a turn
  records.
- `narrative_engine/world_forge.py` and `scene_change.py` are still unreached, but are not part of the older narrator.
- The table `omnix_rpg_narration_events` and its retention. Nothing writes to it now, and what it holds ages out.

### The unsigned authorship check (6.3, Q-1101)

- **Deleted:** the unsigned check. Its tests moved to the signed check first.
- **More than Q-1101 named:** the unsigned functions that wrote authorship, and the older structural repair proof. No app
  code called either, and each has a signed or path-aware version in use.
- **Still open:** the empty policy in `generation_publication_guard.py` (6.3, "To check").
