# RPG bounded contexts (Track R)

Status: **R-1, R-2 and R-3 done (2026-10-08). Each context is a package under
`app/apps/rpg` and no context imports a context above it: the AL017 baseline is
0.** See "R-3: inverting the upward imports" below. Date: 2026-10-08.

RPG is about 285,000 lines in 1,208 files under `src/app/apps/rpg`, with 129
top-level entries. Measured at any import scope, 32 of those entries form a
single import cycle, with `session` at its centre: `session` (78,000 lines)
imports 36 other entries and 14 import it. This map splits RPG into seven
contexts that may only depend downward. It is the map the lint enforces
(`[rpg_contexts]` in `resources/architecture/layers.toml`, rule AL017).

## The contexts, lowest first

| # | Context | What it holds | Files | Lines |
|---:|---|---|---:|---:|
| 1 | **foundation** | RPG's own kernel: core types, persistence, provider access and priorities, tracing, safe values, foreground turn records | 98 | 17,529 |
| 2 | **rules** | Deterministic game rules: actions, items, economy, combat, interactions, encounters, party, player, survival, quests, choices, validation | 131 | 27,852 |
| 3 | **world** | The simulated world: world state, locations, maps and grids, spatial and tactical layers, NPCs and their agency, social state, memory | 194 | 38,033 |
| 4 | **narration** | Everything that writes prose: AI calls, narrative engine, narration, dialogue, response generation, presentation, coherence, journal and story arcs | 210 | 49,971 |
| 5 | **genesis** | Making worlds and campaigns: the World Forge (`worlds/` and `session/genesis/`), creator, profiles, packs, migrations, modding | 254 | 74,341 |
| 6 | **session** | The turn pipeline: session, orchestration, runtime, execution, control, jobs, recovery | 229 | 63,792 |
| 7 | **edge** | What faces outward: HTTP API, the RPG Hermes feature, replay, the feature declaration, release gates and quality fixtures | 92 | 13,333 |

The full entry lists are in `layers.toml`. An entry may name a subpackage, and
the longest match wins: `session.genesis` belongs to genesis although the rest
of `session` does not.

**Why this order.** Rules must not know how they are narrated, and the world
must not know which turn is running. Narration reads rules and the world.
Genesis builds worlds and campaigns from all of those. The session pipeline
runs a turn through everything below it. The edge serves it.

**The main finding.** The World Forge lives inside `session` as
`session/genesis/`, and `worlds/` (40,000 lines) depends on it. That is why
`worlds` appeared to depend on the turn pipeline 54 times. Assigned to genesis,
those imports are within one context.

## What AL017 checks

- An import at any scope from one context into the same or a higher one is a
  violation, fingerprinted as `<from>-><to>:<entry>`.
- Importing a submodule does not also count as importing its parent package.
- An entry that belongs to no context is a violation
  (`rpg_entry_without_context:<entry>`), so a new top-level entry must be
  placed on the map.

Imports within a context are not checked.

## The turn path's invariants (AL018-AL020, RQ-1.5)

Over the modules a turn executes (`[rpg_turn_path]`), three rules count what the one turn pipeline
(roadmap §4.1) retires. The baseline holds the counts when the rules arrived (2026-10-24: 16, 964, 735)
and only shrinks; RQ-2 takes each to 0 as it moves the mechanics onto the pipeline.

| Rule | Counts | Allowed in |
|---|---|---|
| AL018 | a campaign save (`save_session`, `save_session_to_postgres`, `save_runtime_session`) | the persistence packages and the commit step (`session.interaction_stages`) |
| AL019 | a write into a campaign's state by subscript, through the names turn code gives it (`session`, `simulation_state`, `player_state`, …) | the reducer (`foundation.state`) |
| AL020 | a read of a state section by string key (`.get("simulation_state")`, `["player_state"]`, …) | the typed view (`foundation.state`) |

AL019 and AL020 are heuristics over names: state reached under another name is not counted, so a count of
0 is necessary, not sufficient; the playthrough suite's replay of each turn's reported changes is the check
that holds.

## No world content in engine code (AL021, RQ-2.8)

Every campaign plays from a world (roadmap §4.4): the starter town is The Market Road, a bundle under
`resources/examples/rpg/world-bundles/the-market-road/`. AL021 counts strings in `rules`, `world`, `session`
and `narration` (docstrings aside) that name its people or places, or the ids the engine's old copies of it used
(`loc_tavern`, `npc:Bran`); the watchlist is `[rpg_world_content]` in `resources/architecture/layers.toml`. The
baseline holds the count when the rule arrived (2026-10-24: 320 in 56 modules) and only shrinks, to 0.

## Rule packages among themselves (AL024, AL025)

Imports within a context are not checked by the order above. Within `rules`, two counts are frozen: AL024, the pairs of
packages that import each other (57; it was 108 on 2026-12-25), and AL025, the uses of a package's private names
(`_name`) outside it (0; it was 182). Both only shrink.

What two packages both need belongs below them: a reader of the campaign in `foundation/state`, a fact about people or
places in a small module at the top of `rules` (`whose_place.py`, `occupation.py`, `spots.py`). AL024 counts packages
only. It doesn't see a module at the top of `rules` that imports a package importing it, so keep those modules to
reading.

## Errors nobody hears of (AL026)

A handler that catches everything (`except Exception`) and neither raises nor logs at warning or above turns a failure
into an answer. AL026 counts them by function: 24 are left (84 on 2026-12-25), each a deliberate fallback that says so
or passes the error on. It only shrinks: name the exceptions that are expected, or log the one that wasn't.

## The original baseline: 60 upward imports (now 0)

| From → to | Imports |
|---|---:|
| foundation → narration | 14 |
| narration → session | 10 |
| foundation → world | 8 |
| genesis → session | 7 |
| foundation → genesis | 5 |
| foundation → session | 4 |
| rules → world | 3 |
| foundation → rules | 2 |
| world → session | 2 |
| rules → session, rules → genesis, rules → narration, world → narration, world → genesis | 1 each |

Most of them came from two foundation modules, `core` and `persistence`, that
reached up into the contexts they serve. The baseline only shrinks: a new
upward import fails the lint.

## R-3: moving RPG into its contexts

**Done: the moves (2026-10-08).** RPG now has nine top-level entries: the seven
context packages, plus `feature.py`, `declarations.py` and `migrations/`, which
must stay together at the package root (migration and declaration discovery
find them next to `feature.py`). `world`, `narration` and `session` are both
an old entry and a context root; every other entry moved inside its context
(`app.apps.rpg.<context>.<entry>`), and the World Forge moved from
`session/genesis` to `genesis/forge`. The move was a pure `git mv` plus
`scripts/rewrite_imports.py`; cross-entry relative imports were made absolute
first. Five top-level modules that were shadowed by same-named packages (never
importable) were deleted. AL013 keeps its scope through `[rpg_core].exclude`.

**Done: inverting the upward imports (2026-10-08, AL017 60 -> 0).** Three kinds
of change, each checked against a simulation of AL017 before it was made:

- **Moves to the owning context** (pure `git mv` plus the rewrite). Repositories
  live with the types they store: `narration/persistence`, `world/persistence`,
  `genesis/persistence` and `session/persistence` (which also composes every
  context's repositories). Modules that served a higher context moved up (the
  foreground turn record, the narrative provider, the action intelligence
  prompts); dependency-light modules that lower contexts needed moved down (the
  location registry, ambient intent and pending interactions to `rules`; the
  LLM gateway adapter, the semantic packet contract, dynamic NPC profiles and
  `NarrativeEvent` to `foundation`; the memory prompt chain, the dialogue
  runtime and the LLM orchestration state to `narration`).
- **Ports**, in a context's `contracts` module, where a lower context has to
  call a higher one. `world.contracts.ConversationHooks`: the world
  conversation tick asks for model-written lines, and the session supplies
  them (`session/conversation_hooks.py`).
  `genesis.contracts.CampaignSessions`: the World Forge loads, saves, archives
  and creates campaign sessions through the store its callers pass
  (`SessionCampaignSessions` in `session/service.py`), as it already received its database and
  LLM gateway. Ports are passed explicitly, never registered in module state.
- **Small extractions**: the narrator's scene grounding
  (`narration.scene_grounding`), the traced JSON response (edge), the party
  view (narration presentation), the creation progress builders
  (`genesis.creation_progress`), and a frozen copy of the v6 companion
  normalization inside the v5 -> v6 save migration.

Moving the legacy game loop out of `foundation.core` showed that it and 116
modules reachable only through it (19,700 lines), and later the simulation
sandbox (`world.simulation`), were never reached by a production entry point;
they were deleted with the tests that only exercised them (owner decision).
Production boot imports fell from 2,073 to 1,965 modules.

**Not done:** contract-only imports. Only `world` and `genesis` have a
`contracts` module, holding the ports above; other cross-context imports still
name the module they need. Routing every cross-context import through a
contracts module is a separate, much larger change and is not enforced.

The original plan:

R-3 waits for WP-8.6 to close, because moving files would collide with the RPG
work still landing. One context per pull request series: a pure `git mv`, then
an import rewrite (`scripts/rewrite_imports.py`), then a baseline shrink.

1. **genesis first.** Move `session/genesis/` next to `worlds/`. That removes
   the World Forge from the turn pipeline and most genesis → session imports.
2. **foundation.** Move the session state types that `core` and `persistence`
   reach for into foundation, and invert the remaining upward calls through
   ports.
3. **Then rules, world, narration, session and edge**, each under
   `app/apps/rpg/<context>/` with a `contracts` module. Cross-context imports
   then go through contracts only. (As built: contexts are packages and AL017
   is 0, but only `world` and `genesis` have a `contracts` module, for their
   ports; contract-only imports are not enforced. See "Not done" above.)

Acceptance (from the roadmap): RPG has 15 or fewer top-level entries, the
`rpg-production-turn` golden and the 50-turn replay are unchanged, and the
AL017 baseline is 0.
