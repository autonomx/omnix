# CI follow-ups, 2026-12-31

What was left when the failures on `main` were fixed on 2026-12-31, and what the proper fix is. Three things are open:

1. Eight architecture limits were raised to the numbers of that day, so that the check passes again.
2. The speech-to-text image has a critical vulnerability in `pyarrow`, and the scheduled image scan stays red until it is
   resolved.
3. The RPG balance test needs half an hour or more for each world on GitHub.

## 1. The eight raised limits

The limits are in `resources/architecture/metrics-baseline.json`. `python scripts/architecture_metrics.py --check` fails when
a number goes over its limit. Each limit is now exactly the current number, so one more of any of them fails the check again.

| Limit | Before | Now | Target | What to do |
|---|---|---|---|---|
| `functions_over_150_lines` | 344 | 376 | 20 | Clean up |
| `boot_imported_modules` | 2042 | 3316 | only falls | Clean up |
| `files_over_1200_lines` | 35 | 39 | 5 | Clean up |
| `web_hardcoded_colors` | 51 | 757 | 300 | Correct the count, then clean up |
| `rpg_contract_bypass_imports` | 929 | 5659 | only falls | Correct the count, then clean up |
| `rpg_word_list_constants` | 116 | 169 | 0 | Correct the count, then clean up |
| `web_important` | 0 | 6 | 50 | Nothing: well under its target |
| `web_mutation_observer_files` | 0 | 2 | 2 | Nothing: at its target |

After any cleanup, lower the limit with `python scripts/architecture_metrics.py --update-baseline`. It writes only equal or
better numbers, so a gain can't be lost again. It needs a complete measurement, and `boot_imported_modules` and four others
are measured only in CI (the `architecture-metrics` job); locally, lower the one `"value"` by hand.

### Clean up: long functions

32 fewer brings the number back under the old limit. 77 of the Python ones are between 151 and 170 lines, so the old limit is
cheap to reach. The value is in the largest:

| Lines | Function | File |
|---|---|---|
| 957 | `annotate_span_batches` | `src/app/apps/audiobook/annotation.py` |
| 819 | `evaluate_candidates` | `src/app/apps/trading/strategy_monitor_candidates.py` |
| 774 | `evaluate_stoch_rsi_5m` | `src/app/apps/trading/strategy_stoch_rsi_5m.py` |
| 640 | `_stream_phrase` | `src/app/platform/live_voice/transport/websocket.py` |
| 639 | `register_character_integration_routes` | `src/app/apps/character_interactions/routes.py` |
| 603 | `_apply_decision` | `src/app/apps/trading/strategy_ai_shadow_monitor.py` |
| 600 | `create_trading_strategy_router` | `src/app/apps/trading/strategy_api.py` |
| 555 | `freeze_premarket` | `src/app/apps/trading/prospective_gap_runtime.py` |

The functions that only register routes are long but simple; split them last.

### Clean up: modules loaded at startup

The gateway imports 3,316 modules before it answers. 1,698 of them are the RPG and 275 are trading, so loading the RPG's
parts when they are first used is most of the possible gain. The full list is `boot_module_names` in the artifact
`ci-architecture-metrics` of any Omnix CI run (`architecture-boot-runtime.json`); compare two runs to see what a change added.

### Clean up: files over 1,200 lines

Three are over by fewer than ten lines: `src/app/platform/voice/jobs.py` (1,205), `src/app/apps/audiobook/routes.py` (1,208) and
`src/app/apps/trading/strategy_leader_momentum_diagnostics.py` (1,208). `scripts/apply_pi_engineering_tools_once.py` (1,209) looks
like a one-time script; check whether it can be deleted. The largest are `strategy_ai_shadow_monitor.py` (2,988) and
`prospective_gap_runtime.py` (2,570), both in `src/app/apps/trading`. Generated files aren't counted.

### Correct the count first: colours in the web app

The count leaves out `web/src/design/tokens.css`, because naming a colour there is the rule. The RPG's theme files
(`web/src/features/rpg/themes/*.css`) do the same job and are counted: at least 263 colours. Leave out the declarations of theme
variables in those files too (`scripts/architecture_metrics.py`, `DESIGN_TOKENS` and `web_hardcoded_colors`). What then remains
to clean up is mostly `web/src/features/rpg/opening/RpgOpening.css` (165) and the drawn figures in
`web/src/features/rpg/figures/` (148 in three files), where the colours of a drawing may well be content.

### Correct the count first: RPG imports past a contract

The count is of imports from one RPG area into the inside of another. 2,496 of the 5,659 go from `rules` to `foundation`, and
3,645 in all go to `foundation` from the areas with the most. `foundation` is the shared base that the others are meant to
use, so its public modules should be allowed (`scripts/rpg_scorecard.py`). The real ones to look at are then `session` to
`rules` (931), `genesis` to `rules` (311) and `narration` to `rules` (148).

### Correct the count first: RPG word lists

The aim is that code doesn't decide what a player meant by matching words. The count takes every constant whose name ends in
`WORDS`, `KEYWORDS`, `VERBS`, `TERMS`, `MARKERS` or `PHRASES` (`WORD_LIST_NAME` in `scripts/rpg_scorecard.py`), so it also counts
lists used to write text or to draw a creature, such as those in `src/app/apps/rpg/world/looks/`. Count only the lists that
read the player's or the model's text. Start the cleanup with `src/app/apps/rpg/edge/hermes/sequence_checkpoint_policy.py`
(seven lists).

### Order

1. Correct the three counts and set their limits to the new, lower numbers.
2. Split the three files that are just over 1,200 lines and enough 151 to 170-line functions to be under the old limits.
3. Load the RPG and trading lazily at startup.
4. Split the largest functions, one for each change, with the tests of that area.

## 2. `pyarrow` in the speech-to-text image

The scheduled "Omnix images" workflow fails on CVE-2026-111497: `pyarrow` 25.0.1 can write outside its memory when it
decompresses Brotli data. It is in the speech-to-text locks and in the desktop pack for speech-to-text.

The simple upgrade doesn't work. With `pyarrow` 26.0.0 or 26.0.1, `datasets` 5.0.1 fails at `Dataset.from_dict` with
`PicklingError: MonthDayNano`. `datasets` 5.1.0 and later need `huggingface-hub` 1.31 or later, and the lock has 0.36.2 because
of `transformers` 4.57.6. `pyarrow` 27.0.0 wasn't tried.

How exposed Omnix is: its own code uses neither package. They come with NeMo, which uses them only to load Hugging Face
training data, and `nemo.collections.asr` still imports with `pyarrow` 26.0.1.

The choices:

- **Take 26.0.1 and accept that `datasets` is broken in that image.** Recommended: it removes the vulnerability, and nothing
  Omnix runs should need `datasets`. Transcribe a real recording with the rebuilt image before shipping it.
- **Upgrade the whole set** (`transformers`, `huggingface-hub`, `datasets`, `pyarrow`). Cleaner, but it can change how the
  speech models behave, so it needs the full speech checks.
- **Record an exception for this CVE in the scan.** The scan turns green and the vulnerable version stays.

After changing the locks, run `python scripts/desktop_locks.py check`.

## 3. The RPG balance test's run time

`src/tests/rpg/playthrough/test_balance.py` plays 28 campaigns of 500 turns in each of three worlds. On a four-core GitHub
machine one world takes 35 minutes or more with every core busy, about 0.6 seconds of processor time for each turn. It used
to push other jobs over their 40-minute limit, which cancelled them without naming their failures. Each world now has its own
job in `.github/workflows/ci.yml` with a limit of 90 minutes, and `rpg-tests.yml` leaves the test out.

The nightly run still has it in with everything else, under a 90-minute limit.

The proper fix is to profile one campaign (`simulate` in `scripts/rpg_balance_sim.py`) and make a turn cheaper, which would also
make the game faster. Fewer campaigns would be quicker as well, but the comment on `typical` says why there are 28: with
fourteen the early win rate still moved by 0.07 between starts.
