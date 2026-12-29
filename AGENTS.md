# Omnix Engineering Guidance

Omnix is a mixed Python + React/TypeScript repository with durable agent, trading, persistence, speech, and web subsystems. Treat this file as repository engineering guidance; Omnix runtime policy and issued capabilities remain authoritative.

## Engineering workflow

For implementation work:

1. Inspect the relevant module, callers, tests, registrations, schemas, migrations, and generated contracts before editing.
2. Identify which layer owns the behavior and preserve its invariants.
3. Make the smallest coherent change that satisfies the request; avoid downstream patchwork when the root contract is wrong.
4. Add or update focused regression coverage for changed behavior.
5. Inspect the complete final diff and search impacted call sites before declaring the implementation ready.
6. Run task-relevant validation after the final code change. Earlier passing tests are stale after a mutation.

## Finding your way

To learn which module owns a file, what it talks to, which invariants and tests apply, or how a request travels
(chat turn, live call, RPG turn, durable job, agent run, trading handoff), ask the system map. Do not read
`docs/architecture/omnix-system-map.json` whole (about 100 KB); each answer below is a few hundred tokens:

- `python scripts/system_map.py owner <path>`, `node <id>`, `flow <id>`
- `python scripts/system_map.py flows`, `nodes`, `search <text>`
- `--map rpg` before any of these asks the RPG's own map (`docs/architecture/rpg-system-map.*`, data in
  `scripts/rpg_system_map_data.py`): its contexts, a turn, a launch, the game master, World Forge, step by step

The map is a starting point, not the authority: read the cited files before changing them. Keeping it true is
part of the change that makes it untrue: when your work moves, renames or reorders what a node's summary, an edge
or a flow step describes, run `python scripts/system_map.py owner <path>` and `node`/`flow` on what you touched,
fix `scripts/system_map_data.py` in the same commit, then run `python scripts/system_map.py build` and commit the
regenerated JSON and HTML. `src/tests/scripts/test_system_map.py` catches missing paths and a stale build, not
a description that has stopped being true.

## Python

Prefer the repository's existing pytest configuration and focused test files before broad suites.

Typical checks include:

- `python -m pytest <focused-test> -q --tb=short`
- `ruff check <changed-python-paths>` when lint is relevant/configured
- project-specific type checks where an existing configuration exists

Do not install new developer tools merely to satisfy a generic checklist unless the task explicitly requires that dependency.

## React / TypeScript web app

The main web package is under `web`.

From repository root, prefer package-scoped commands such as:

- `npm --prefix web run test -- <focused-test>`
- `npm --prefix web run build`
- the package's existing typecheck command when applicable

Keep UI behavior, CSS ownership, component tests, and generated API contracts in sync.

## Agent runtime / authority-sensitive code

For `src/app/platform/agent_runtime`, capability authority, approvals, evidence, acceptance, TaskGraph, persistence, and recovery are security/correctness boundaries.

- Profiles are ceilings, not grants.
- Approval policy must never expand issued capabilities.
- Coordinator/reviewer/subagent authority must remain explicitly narrowed.
- Durable PostgreSQL state is authoritative for recovery-sensitive lifecycle decisions.
- Evidence and validation must be bound to the correct subject/task revision/workspace state.
- LLM output is evidence or a proposal; deterministic Omnix code owns authority and completion.

## RPG

The RPG lives in `src/app/apps/rpg` (web: `web/src/features/rpg`). Before changing it, read
`docs/rpg/current-state.md` (where it stands and what is open) and, for a game system, its note in
`docs/rpg/design/`. `docs/RPG_PRODUCTION_ROADMAP_2026-10-23.md` is the plan and its history: §4 architecture,
§6 gate set, §7 owner decisions, §11 status log. `python scripts/system_map.py --map rpg owner <path>` names a file's
node, its invariants and tests; every Python file under `src/app/apps/rpg` must have one, so a new package needs a
node or a path in `scripts/rpg_system_map_data.py` (the rules' nodes: `rpg_system_map_rules.py`, the web's: `rpg_system_map_web.py`).

Invariants (most are counted by `scripts/architecture_lint.py` or `scripts/architecture_metrics.py`; keep them at 0):

- Every state change is a turn through one pipeline (`session/turn/run.py`). A rule is pure: it reads the campaign
  and returns `StateChange` values (`foundation/state/changes.py`, the types in its `changes_*.py` siblings). Only the
  reducer (`foundation/state/reducer.py`, its writes in `reduce_*.py`) changes the document (AL019), and only the turn's
  commit saves it (AL018).
- Every RPG file is under 1,000 lines: source, tests, web feature and scripts (`scripts/check_rpg_file_lines.py`). Split
  by subject before a file gets there. Only generated files and data fixtures are exempt.
- One owning rule per mechanic. A new mechanic is a name and a row in `rules/mechanics.py` (`PipelineMechanic`,
  `MECHANICS`: its owner and every fact the turn asks of it) and a resolver in `RESOLVERS`
  (`session/turn/resolution.py`). A new change type goes into `CHANGE_WRITES`
  (`src/tests/unit/rpg/test_mechanic_owners.py`).
- Model output is a proposal. Deterministic code decides what a reading means and what happened; the narrator
  only phrases the committed outcome, and its claims are checked against it.
- A change to a rule updates its row in `docs/rpg/rules-coverage.md` (`src/tests/scripts/test_rpg_rules_coverage.py`).
- A state section's keys are named once (`foundation/state/sections.py`, `foundation/state/access.py`); no
  string-key reads of `simulation_state` or `runtime_state` (AL020).
- A rule package doesn't import another that imports it (AL024), and doesn't use another's private names (AL025).
  Today's counts are frozen in the baseline and only fall.
- `except Exception` on any RPG path raises or logs at warning or above (AL026); expected failures are named.
- No world's names or content in `rules`, `world`, `session` or `narration` (AL021). Worlds are bundles
  (`resources/examples/rpg/world-bundles/`), the starter town included.
- No unseeded randomness, `uuid4` or wall-clock reads on the turn path (AL013); use
  `foundation/core/determinism.py` and seeded rolls named by purpose.
- The engine iterates the campaign document in JSONB key order (shorter keys first, then bytewise). Code that
  caches, assembles or round-trips a document keeps that order (`foundation/persistence/document_parts.py`).
- A change to a campaign's stored shape is a new document version (`session/campaign_state.CURRENT_SCHEMA_VERSION`)
  with its upgrade in `session/upgrades/`; loads and saves never reshape a campaign.
- World text is untrusted data in prompts. A speaker's secrets are never sent to the model.
- The owner decisions in roadmap §7 are settled. Raise a new question rather than reopening one in code.

Validation follows the roadmap's §6 gate set. For a rules change, at least: the RPG Python suites, the playthrough
suite (`src/tests/rpg/playthrough`) and the published-world golden (`src/tests/characterization`), whose diff must
be explained in the commit. PostgreSQL tests use a scratch database with `OMNIX_TEST_DATABASE_URL` set literally,
never the live one. Model-dependent gates (intent, narration, latency) run when a change touches prompts or intent.
After a gate's number or an open item changes, update `docs/rpg/current-state.md` along with the §11 log.

## Persistence

Schema changes require a forward migration under `src/app/persistence/migrations` plus relevant persistence tests. Preserve idempotency and recovery semantics.

## Trading

AI trading/shadow analysis is research unless a deterministic strategy/runtime explicitly owns execution authority. Do not widen order/trading authority as a side effect of research or agent changes.

## Shell/runtime constraints

Agent shell commands are intentionally narrow. Avoid shell composition (`;`, pipes, redirection, command substitution) and issue commands separately. Stay inside the issued workspace and use repository-root commands rather than changing shell directories when package-prefix options exist.

## Trading research process (scheduled premarket and post-close research)

The scheduled research process publishes two files on `main`; Omnix imports
them into PostgreSQL automatically (`trading.prospective_gap_handoff_import`,
04:00-09:30 ET) and never reads them from a checkout. Publish only these data
paths; do not change code from a research run.

- **Premarket handoff:** commit the frozen research handoff as
  `resources/trading/prospective_gap_inbox/YYYY-MM-DD.json`, a
  `SchedulerPremarketHandoff` (`"handoff_version": "prospective-gap-scheduler-handoff-v1"`),
  by 09:20 ET. A handoff is immutable once Omnix imports it: publish it once,
  and never rewrite a session that has been published.
- **Climatology:** when the confirmed baseline advances after the close,
  update `resources/trading/prospective_gap_state/climatology.json`
  (`prospective-gap-climatology-state-v1`). Never publish a state older than
  the previous one. Omnix imports it before the next premarket freeze.
- **Journal:** `resources/trading/activity_log/` is no longer tracked; do not
  commit journal files. Put the day's review (predictions, scoring, integrity
  notes) in the body of the handoff or climatology commit and in the run's
  final report.

Manual equivalents: `python -m app.apps.trading.prospective_gap_inputs import-handoff --github YYYY-MM-DD`
and `import-climatology --file PATH`.
