# RPG: current state

As of 2026-12-29, after the Hollowmere playthrough; the targets and the older figures are the evolution roadmap's (`docs/RPG_EVOLUTION_ROADMAP_2026-10-29.md`, §7 and §8). This page holds only the latest state: each gate's
number, what is open and who it waits on. The history behind each line is in the roadmap's status log
([§11](../RPG_PRODUCTION_ROADMAP_2026-10-23.md#11-status)); the targets are its scorecard (§2).

## Where it stands

Every work package through RQ-9.1 has an entry in the status log. What remains is the production gate (RQ-9.2-9.4): the owner's
playtest, and the measured gates still short of their targets (M2, N1, F2, and two F1 classes). Engineering
playtests continue to find content and wiring problems, not missing systems
([playtest-aurelia-2026-10-26.md](playtest-aurelia-2026-10-26.md); the latest, over everything built since, is
[playtest-vesper-9-2026-12-22.md](playtest-vesper-9-2026-12-22.md)).

## Gates

"Met (§11)" means taken from the status log, not re-run for this page.

| Area | Target (Strong) | Now | Status | Source |
|------|-----------------|-----|--------|--------|
| A1 Between contexts | AL017 = 0; contract-bypass imports only shrink | AL017 0; contract-bypass imports 2,904 (2026-12-22; 614 on 2026-10-26, the committed ratchet 929) | AL017 met; the imports have grown with the feature work since and `architecture_metrics.py --check` would fail on them | `docs/measurements/rpg-scorecard-2026-10-26.json` for the older number |
| A2 Inside the turn | One pipeline; AL018, AL019, AL020 at 0; no string-key state reads on the turn path | All 0 | Met (§11) | RQ-1.5 done; A2 field reads |
| A3 Mechanic ownership | One owner per mechanic, checked by a registry test | `test_mechanic_owners.py` | Met (§11) | RQ-2.9 |
| A4 Content in code | No world's names in the engine (AL021) | 0 | Met (§11) | A4 part 2 |
| P1 Persistence | Crash-mid-turn test; versioned, pinned upgrades; newer documents refused | Built, and export/import (stretch) | Met (§11) | RQ-8.5, RQ-1.1, RQ-1.7, RQ-8.6 |
| M1 Mechanics | Playthrough suite 100% on three worlds; golden matches | Playthrough, on the Hollowmere playtest's final code (2026-12-29, `91bdc929b9`): every test, run in six parts, 429 passed and none failed. Golden re-recorded: its state hashes and wording only. Before that: 306 of 306 on the merge of `rpg-vesper-playtest` with `main` at v73 (2026-12-23), `test_areas`' site reward among them, which had failed after `test_abilities` before (Aurelia's early win rate is measured and pending, for the owner). Golden: matches at `835946e514`. Route autoplay 3 x 150 turns, 0 findings | Met, but for the pending measure | Playthrough run 2026-12-29 before the push; `rpg-autoplay-2026-10-26-route.json` |
| M2 Intent | Family and target lower ≥ 0.80; false stateful upper ≤ 1.5% (owner, 2026-11-01; ≥ 0.95 and ≤ 1.0% before) | **Live**, all 1,200 lines, Haiku low, 2026-12-31, on the finished plan after Hollowmere (intent prompt 70), every scene reached: family 0.837 (lower 0.815), target 0.962 (lower 0.948), false stateful 5 of 891 (upper 1.31%; all five did what the line says: a cloak, a compass and a loaf sold, a dagger put away twice), missed stateful 54 of 309 (17.5%): misread 18 (5.8%), read rightly but refused, with the reason told, 36; the right kind, or a question answered by the engine, 0.933; lines with several acts 20 of 22 acts, 9 of 11 whole (`rpg-intent-route-haiku-low-2026-12-31.json`). All three limits met; the plan's own aim of 88% for the kind isn't. Before it, **replayed**, all 1,200 lines, Haiku low, 2026-12-29, after "missed actions" (after-hollowmere-plan.md, 1b; intent prompt 70): the model answered each line's intent call once, and the turns were run offline on those answers with every other call scripted, so this is no live run of the gate. Family 0.828 (lower 0.805), target 0.951 (lower 0.935), false stateful 6 of 891 (upper 1.46%), missed stateful 59 of 309 (19.1%; 77 before): of those, **misread 23 (7.4%; the aim was 10%)** and read rightly but refused, with the reason told, 36 (11.7%); 21 of the missed were answered with a question. The right kind, or a question answered by the engine: 0.923. Lines with several acts: 19 of 22 acts, 8 of 11 lines whole. The three limits are met; the plan's own aim of 88% for the kind is not (the 800 dev lines, on which the work was done, reach 87.6%). Some of the gain in the target is the harness: scenes that lacked what a line names were put right, and a question's own subject counts as its target. New sets, on the real model: lines of three acts 80 of 90 acts, 24 of 30 whole; answers to a question left open 39 of 40 (`rpg-intent-replayed-haiku-low-2026-12-29.json`). Before it: A quarter of the set (every fourth line, 300), Haiku low, 2026-12-29, on the Hollowmere playtest's code (intent prompt 69), every scene reached: family 0.827 (lower 0.780), target 0.884 (lower 0.836), false stateful 0 of 221 (upper 1.7%), missed stateful 19 of 79 (`rpg-intent-quarter-haiku-low-2026-12-29.json`): no worse than the last whole run, and too few lines to pass or fail the gate. The last whole run: Haiku low, 2026-12-24, after-Vesper merged with `main` (intent prompt 67; `main` has been on 68 since the finds merge, not measured), every scene reached: family 0.800 (lower 0.776), target 0.858 (lower 0.833), false stateful 6 of 891 (upper 1.46%), missed stateful 77 of 309 (`rpg-intent-route-haiku-low-2026-12-24-v67.json`; false stateful as rescored, `rpg-intent-route-haiku-low-2026-12-24-rescored.json`): target and false stateful met, family short by little. The family gain is the re-freeze: 17 lines now call Mira what the world does, and 16 of those are read right (4 before). On the other 1,183 lines nothing moved much: family 944 (941 at prompt 62), target 771 of 902 (779), missed stateful 76 of 303 (77). As first counted, false stateful was 16 (8 at prompt 62): ten were "who is" or "what is" somebody or something, played as a check of lore, which since Q-1050 teaches its skill a little even when it fails. The owner decided on 2026-12-24 that a turn in which only that changed counts as unchanged, which makes it 6 at both prompts. Five of the 6 did what the line says; in the sixth, "examine the doctor" had the doctor both heal and be healed for 9 of the hero's coins, fixed after the run (a healer the hero examines is looked at). Haiku low, 2026-12-24, before that merge (intent prompt 62): family 0.7875 (lower 0.764), target 0.850 (lower 0.825), false stateful 8 of 891 (upper 1.8%), missed stateful 83 of 309 (`rpg-intent-route-haiku-low-2026-12-24-v62.json`): target met, family and false stateful short by little. Read one by one, five of the eight did what the line says, two were a check of lore that taught its skill, one ate a ration that was only readied. Haiku low, 2026-12-22, on the Vesper-9 playthrough's code (intent prompt 53; 57 since the merge with `main`, not measured): family 0.7783 (lower 0.754), target 0.852 (lower 0.828), false stateful 9 of 891 (upper 1.9%), missed stateful 93 of 309; practice read right 30 of 38 (0 before) (`rpg-intent-route-haiku-low-2026-12-22-v53.json`). Against prompt 34: target and missed stateful better, family and false stateful worse. Part of that is the set: two of the three people it has at Vesper-9's docks were elsewhere, keeping their hours (the harness now stands them there), and answers given on purpose count as misses ("where can I find X?" is told, not asked of someone). Part was real, and fixed after the run: a line to "Dr. Kade" or "Nadi Vale" answered by someone else, a gift to someone absent handed to whoever was there, a quest of the log rolled as lore. 133 of the lines concerned, replayed: family right on 124 (91 before), false stateful 0 (`rpg-intent-route-haiku-low-2026-12-23-v53-replay.json`). Those lines were picked for the fix, so this is no gate result: the whole set is owed on the merged prompt. Haiku low, 2026-12-19, branch `rpg-edge-coverage` (intent prompt 34), every scene reached: family 0.8025 (lower 0.779), target 0.8205 (lower 0.794), false stateful 5 of 891 (upper 1.3%), missed stateful 116 of 309 (`rpg-intent-route-haiku-low-2026-12-19-v34.json`): no worse than prompt 29 on the scenes both reached, short of the family and target goals by little. Haiku low, 2026-12-10, the enemies branch with party merged (intent prompt 18: party's orders and the hunt slot): family lower 0.797, target lower 0.789, false stateful upper 1.6% (7 of 891), missed stateful 95 of 309 (65 on 2026-12-07) (`rpg-intent-route-haiku-low-2026-12-10-enemies-merge.json`). Short of the targets by little. Practice fell 30 → 20 of 38: the held-out lines name skills the ability trees renamed or the hero lacks (magic, investigation, swordsmanship; now Blades, Perception), and they are asked back. The added missed stateful are lines read right whose turn now changes nothing: Q-118 holds "Voices in the Phone", rest when not tired, news or a bed from a stranger who bargains, a wolf refused in the grove where Liora lives. The ability trees' own M2 run was never made, so their share is not measured apart. Haiku low, the gates' model since 2026-11-01, on 2026-12-07 (intent prompt 8: a question about what is to be had here is talk with the one talked with; a line to them about a thing not in the scene is talk; a question back never supposes a thing not here): family lower 0.807, target lower 0.809, false stateful upper 1.5% (6 of 891: a dagger put away, rations readied, a cloak sold, "I listen" read as practice) (`rpg-intent-route-haiku-low-2026-12-07.json`). 2026-11-01: 0.802, 0.821, 1.1%. Sonnet low, 2026-10-31: family lower 0.868, target lower 0.862 (rescored), false stateful upper 1.5%. Since EV-9's first run (0.783, 0.774): a question none of whose readings may be done is put to someone here, a status aimed at a quest keeps its reading, a thing may be what a question asks about | Met live on 2026-12-31, all three; short of the family target by little on 2026-12-24, and false stateful met by little; met by little on 2026-12-07; short of them by little on 2026-12-10, mostly from the held-out set's skill names after the ability trees. Left: the set's practice lines, or skills found by their old names; questions and remarks played as free actions or asked back; prompt rules for them were tried on the dev split and did not help (0.888 against 0.894 on 555 items) | the files named |
| G1 Gameplay depth | RQ-5.1-5.4 and 5.7 built; balance bands; rubric ≥ 4 on stakes, choice, progression | All built (5.5 and 5.6 too); rubric not scored | Waits on owner | [playtest-rq-9.2.md](playtest-rq-9.2.md) is blank |
| W1 Evolving world | The 200-turn Aurelia run's checks | All pass | Met | `rpg-living-world-2026-10-26.json` |
| D1 Determinism | AL013 = 0; 1,000-turn replay identical | Both, and re-executed (2026-10-31) | Met | `rpg-living-world-1000-reexecuted-2026-10-31.json` |
| F1 Latency | Typed turns (owner, 2026-10-31): first narration p95 ≤ 5 s, complete p50 ≤ 9 s, p95 ≤ 10 s; the outcome with an intent call p95 ≤ 3.0 s; cards and the tactical route ≤ 500 ms, no call | A narrated typed turn makes two calls in turn: first narration p95 4.5-4.7 s; complete p50 7.5-9.3 s, p95 8.3-9.9 s; outcome p95 2.2-2.5 s; the tactical route 88 ms (2026-10-31, Sonnet low; Haiku low is slower, its writer thinks). Haiku low, 10 turns of each class, 2026-12-31, on the finished plan after Hollowmere: outcome p95 1.8-2.6 s (a status question 3.2 s), the tactical route 56 ms, the game's own time p50 0.05-0.19 s; but the first words of a narration come at p95 20-28 s and a narrated turn is complete at p50 16-27 s (arrivals slowest), slower than Haiku low in October (14-15 s, 14-16 s). Played by turns against the commit the plan began from (`7d02a1c038`, 8 turns of each class): arrivals 28.0 s against 29.2, looks 18.6 against 17.9, answers 11.9 against 12.2, the game's own time 0.10-0.20 s against 0.12-0.28: the plan made nothing slower, and the wait is Haiku writing | Met on Sonnet low but an arrival's complete p50 (9.3 s); on Haiku low the outcome is met and the narration is not, by far | `rpg-latency-route-stream-sonnet-low-2026-10-31.json`, `rpg-latency-route-stream-haiku-low-2026-12-31.json` |
| F2 Turn overhead | Player turn p95 ≤ 150 ms at 1 MB; ≤ 20 statements | At 1 MB on a machine another job kept 28-63% busy (2026-12-29): p50 136.9, p95 191.2 ms; statements p50 19, p95 24. One after the other under the same load, the code before gave p50 264, p95 406 ms and 39 statements, this one 164, 239 and 19 (2026-12-22: 124.9, 204.3 and 34) | Statements met at the median. Time not shown to be met: it has to be measured on a quiet machine. No full garbage collection runs inside a turn any more (16 between 100 turns, the longest 152 ms); memory after 500 turns is as before (223 MB, was 224) | `rpg-turn-overhead-2026-12-29.json` |
| F3 Model calls | No turn more than two calls, but for one revision of its narration; cards and the tactical route none (owner decisions 2026-10-29) | Most two; four of 160 Haiku turns revised once; deterministic 0 (2026-10-31) | Met | the F1 runs above |
| U1 Play screen | Player-first layout; core tasks; axe 0 serious; 360 px; keyboard | 12 core tasks pass at 360 and 1,440 px on the redesigned screen (Haiku low), axe 0 with each panel open, the page does not scroll | Met, except the owner's unaided run | `rpg-core-tasks-2026-11-03.json` |
| U2 Web code health | No RPG web file over 600 lines; one stylesheet per component | 0 files over 600 | Met (§11) | RQ-7.5 |
| N1 Narration | Contradictions upper ≤ 2.0%; speaker lower ≥ 0.95 (owner, 2026-11-01; ≥ 0.985 before); grounded lower ≥ 0.93 (calibrated judge); near-duplicates ≤ 5% | Haiku low, 180 turns over three worlds, 2026-12-31, on the finished plan after Hollowmere (`rpg-narration-haiku-low-2026-12-31.json`): contradictions 0 (upper 2.1%, for so few turns), speaker right in 149 of 150 (lower 0.963; the one, "Orik Stonewake, how do I get to Valecourt?", set the hero walking there, fixed after the run), near-duplicates 0, no failed turn, no leaked secret, no wrong pronoun; grounded 140 of 180 by the uncalibrated judge, whose notes mostly fault people met on arrival, since it is given who was there before the turn. Before it: 2026-12-29, on the Hollowmere playtest's code (`rpg-narration-haiku-low-2026-12-29.json`): contradictions 0 (upper 2.1%, for so few turns), speaker right in 152 of 152 (lower 0.975), near-duplicates 0, no failed turn, no leaked secret, no wrong pronoun; grounded 136 of 180 by the uncalibrated judge, whose notes, read through, mostly fault what the game knows and the judge isn't told (the pack, real roads, people who live there). The last long run: Haiku low, 600 turns over three worlds, 2026-12-24, before the merge into `main` (`rpg-narration-haiku-low-2026-12-24.json`): contradictions upper 1.5% (3, all false alarms when read); speaker lower 0.944 (18 of 498 wrong; 13 of them call Mira "the server", which she isn't in today's starter town: without them lower 0.976); near-duplicates 0.5%; no failed turn; grounded not judged. Before that, 900 turns over three worlds (2026-10-31, Sonnet low): contradictions upper 0.6%; speaker lower 0.961 (19 of 744 wrong: a line to someone read as a look, a person named by what they do read as no one or the wrong one); near-duplicates 0.45%; grounded lower 0.84 by the uncalibrated judge. Four turns failed with a server error, a look at someone away (fixed, `test_absent_people.py`) | On Haiku low speaker and near-duplicates met, contradictions none in 180 turns, too few to put the upper limit under 2.0% (met on 600 turns on 2026-12-24); met on Sonnet low; grounded not gated | `rpg-narration-haiku-low-2026-12-31.json`, `rpg-narration-haiku-low-2026-12-24.json`, `rpg-narration-2026-10-31.json` |
| S1 Trust and safety | Injection corpus, SVG/CSP, model budget, tenant isolation, retention | All built | Met (§11) | RQ-3.4/8.1, 8.7, 8.2, 8.3, 8.10 |
| O1 Operability | Failure ≤ 0.5%; operations view; outage behaviour; crash mid-turn | Built; autoplay 0 failures | Met (§11) | RQ-8.4, 8.8, 8.5 |
| T1 Tests | Every §6 harness exists and is in the gate set | Yes | Met (§11) | §6 |

The playthrough suite has no expected failures left.

## Waiting on the owner

- The RQ-9.2 playtest: two hours, two worlds, scored on the rubric. G1 depends on it.
- The plan after Hollowmere ([design/after-hollowmere-plan.md](design/after-hollowmere-plan.md), reviewed, every question
  decided 2026-12-29; sections 0 to 10 on `main` since 2026-12-31; document version
  87, migrations 0254 and 0255). Reviewed by Claude agents for six rounds, the most the owner allowed: satisfied in round 3, not
  in the last three, over what came after; all they found is mended, but nobody has read the last round's fixes. Played for a month of the world
  ([playtest-hollowmere-month-2026-12-31.md](playtest-hollowmere-month-2026-12-31.md), with what is the owner's to decide).
  Left: their playtest (11), their evening in Hollowmere (12), the full suites, a copy of the live database put through 0254,
  0255 and the move of its worlds into parts, and their reading of [Hollowmere's rewards](hollowmere-v2-rewards.md) before that
  world's second version. **For the release notes:** with both options of section 3 on, as they are in
  every campaign unless switched off (*Settings*, **Eat and drink by yourself** and **Buy food and drink by yourself**), coin
  is now spent on plain food and drink without being asked for; what the hero owes in the next days is kept back first.
- Vesper-9's content of 2026-12-22 (written by the agent, in the bundle), and the balance questions its playtest raised:
  a day's pay against a meal's price, ranks past 3 out of ordinary practice's reach, how much road trouble the pressures
  make, whether Aurelia's first fights are too often left undecided ([playtest-vesper-9-2026-12-22.md](playtest-vesper-9-2026-12-22.md#noted-not-changed)).
- The 150 calibration labels for the N1 judge (grounded is not gated until then).
- A spot check of the intent held-out set's labels: most of M2's remaining misses are label questions
  ([rpg-intent-label-review-2026-10-26.md](../measurements/rpg-intent-label-review-2026-10-26.md): 22 items).
- Permission to run the web typecheck.
- Disease and medicine ([disease-and-medicine.md](design/disease-and-medicine.md), section 19): play it, outbreaks included
  (they were built without waiting for the play of steps 1 to 3), and review what Claude wrote for the shipped worlds:
  their illnesses, carriers, healers and the blocs' stances on sickness.
- Fight tactics ([fight-tactics.md](design/fight-tactics.md), section 21): play a few fights on the map, with and without
  companions, and review the size, reach, pace and habits Claude gave the creatures of Aurelia, Vesper-9 and Market Road.
  Two findings to decide on: with two companions against four foes at level 9 a hero who only strikes and steps wins 0.46 to
  0.49 of the fights where they won 0.56 to 0.60 before (one who picks their ground, uses powers, orders and potions wins 0.97,
  so nothing needs changing for it); and a summoned creature that is
  itself a match for the hero is worth 13 in 100 on the map, over the bound of 10.
  Companions who guard on the map now take one blow a round, with +4 defence, and stand where they reach a foe: that order wins
  0.73 of those fights, where it won 0.32. It is still a poor one while the hero holds a narrow place (0.29 against 0.59).
- Perks and styles ([perks-and-styles.md](design/perks-and-styles.md)): play it and score Progression again, and read what
  Claude wrote for Aurelia, Vesper-9 and Market Road: the perks and the two styles of six skills, in each world's
  `progression-tree.json`. The full suites and the intent, narration and latency gates are owed. Masteries stay at
  level 9 (decided 2026-12-24), though no simulated hero reached it in 1,500 turns.
- Leisure ([leisure.md](design/leisure.md)): play an evening and a contest, and read the three games and the
  contests Claude wrote for each of Aurelia, Vesper-9 and Market Road. One finding: a cheat pays more an hour than Q-1076
  was told, 0.8 to 1.6 of an hour's work before any fine (0.95 to 1.2 in the question). The day's limit still holds it to
  half a day's work.
- Building and places ([building-and-places.md](design/building-and-places.md)): play it (a fire and what the town does about it, a
  house of the hero's own from the plot to the door, a siege, a year of a town's growth), and run the full suites.
- The nine old stories of the shipped worlds ([finds-and-old-stories.md](design/finds-and-old-stories.md)): two outside
  reviews of them are answered; read them again as mended, and play one through. The accounts of a reader who wasn't told
  the truth are in [the measurements](../measurements/rpg-old-stories-sonnet-reader-2026-12-24.md), and so are stories
  World Forge drafted, with [Sonnet](../measurements/rpg-old-stories-drafts-sonnet-2026-12-24.md) and with
  [Haiku](../measurements/rpg-old-stories-drafts-haiku-2026-12-24.md) as the writer.
- Written layers ([written-layers.md](design/written-layers.md)) are paused (2026-12-22), steps 2 to 7 not started. They
  are built and off, and Q-843, turning them on, stays closed. If the work is taken up again, six clue sets are to be
  read cold first ([the page](../measurements/rpg-layer-cold-reading-2026-12-22.md)), which settles the reader (Q-965).
- A spot check of the model-written sample sets (`resources/benchmarks/rpg/idiom_set`, `slot_set`, `step_set`).
- The LM Studio World Forge run, at the very end.
- Population (Q-25 to Q-29; [population.md](design/population.md)): built and reviewed 2026-12-06, committed d11f6dec3a;
  gates green (RPG unit suite, 188 playthroughs, published-world golden re-recorded for version 19). The build
  settled three open questions by default (crowd as unnamed figures, author sees and remakes but does not edit, the
  starting town peopled after the first turn); the owner may overrule them.
- Ability trees (Q-40 to Q-45; [ability-trees.md](design/ability-trees.md)): built 2026-12-06, all four phases,
  uncommitted. Each world's own tree (Aurelia, Vesper-9 and the starter town in their bundles; World Forge drafts a new
  world's), two points a level for skill ranks, abilities and attributes, practice that fills a rank a point buys,
  augments and retraining from the world's people, and the character panel's Growth tab. Campaign document version
  20. Gates: RPG unit suite (837; the two `test_player_view_here.py` failures are the uncommitted `talk_to` change's),
  the RPG route, inventory and golden tests, 192 playthroughs (one skipped: no balance measure is pending), the
  published-world golden re-recorded (its practice line names Blades; the hero's skills are the world's), web tests,
  typecheck and build, ruff and lint. The starter world's win rate is inside its band now (0.80 / 0.88). Open: the
  model gates (drafted trees' lore fit, the intent set for spending lines); the metrics ratchet's baseline for
  `rpg_contract_bypass_imports` (929 to 942 with the director work) moves at commit.
- Director quests (Q-30 to Q-39; [director-quests.md](design/director-quests.md)): built 2026-12-06, uncommitted,
  after eight agent review rounds (findings fixed). Gates: the RPG unit suite and golden (820, golden unchanged), the
  quest playthroughs (20, the two director ones among them), web tests, typecheck, build, ruff and lint. Eval
  (Haiku low, [rpg-director-quests-2026-12-06.json](../measurements/rpg-director-quests-2026-12-06.json)): Short 4 of
  6 ready, Standard 6 of 6, impossible and oversized briefs refused as `cannot`, no secret in a prompt; judge means
  stakes 3.9, choice 3.7, surprise 3.0. Short again after aimed repairs (a truth refusal and a binding refusal name
  where; [rerun](../measurements/rpg-director-quests-short-rerun-2026-12-06.json)): 6 of 6 ready (4 repairs), the
  oversized brief written small rather than refused, judge 3.4 / 3.3 / 3.1 with 1 errand list in 7. Long and Epic
  ([long-epic](../measurements/rpg-director-quests-long-epic-2026-12-06.json), 95 min): 3 of 6 each, under the 60%
  target, the misses mostly a late way setting a fact nothing reads, repaired from call 1 for want of a stage in the
  reason (now named); judge 3.5 / 4.3 / 3.3. After repairs sent to the chapter that should read the fact, with a
  hint, and a failed or unreadable call asked again alone:
  [long-epic-retry](../measurements/rpg-director-quests-long-epic-retry-2026-12-06.json), Long 4 of 6 (67%), Epic
  5 of 6 (83%), over the 60% target; judge 3.9 / 4.1 / 3.1. Open: surprise is the weak score; the oversized brief
  is written small or refused as `story`/`binding` rather than `cannot`; a way may read a fact value nothing sets.
- Campaign settings (Q-46 to Q-48; [settings.md](design/settings.md)): built 2026-12-07, uncommitted. More →
  Settings tunes needs, time pace, road encounters, damage taken, prices, experience, check difficulty and world
  activity; a change is a turn (no time, Undo takes it back; hardcore only harder); the wizard's choices are presets.
  Campaign document version 21. Gates: RPG unit suite (the same two `test_player_view_here.py` failures), settings
  unit 15 and playthrough 3 on a scratch DB, the published-world golden re-recorded (document hashes only), web
  tests, typecheck, ruff and lint. Not run: the full playthrough suite (free commit was 11.7 GB) and the balance
  simulation away from Normal. New question for the owner: a per-campaign town population count; Q-26 makes it
  the world's.
- Game Master panel and directions (Q-49 to Q-55; [game-master-directions.md](design/game-master-directions.md)):
  built and committed 2026-12-07. The play header's Game Master button opens one panel: pace, danger and tone (each
  with "As usual"), the player's directions in their own words (as many as they like, each until done or withdrawn; an
  event answering one skips the game master's daily limit until the direction is taken up, Q-55, and is told on the
  turn that takes it in, Q-1130), Write a quest
  (moved out of the quest log), and asking the game master. Campaign document version 22. Reviewed by agents in three
  rounds (2026-12-07) with the unpushed commits; fixes in. Direction prompt version 5 measured with Haiku low
  (`scripts/rpg_direction_eval.py`): allowed directions taken up 13 of 15 (target 80%), impossible ones never done,
  no secret leaked. Gates: RPG unit, playthrough, prompt and session suites, the published-world golden re-recorded,
  web tests, typecheck, ruff and lint.
- Needs over time and going without (Q-76, Q-78 to Q-82; [needs.md](design/needs.md), "As built"): built
  2026-12-07, uncommitted. Needs rise by the hour of what the hero does; a journey walks its days in stops, eats and
  drinks from the pack, fills the waterskin where water is free and camps; before a road the pack will not see through
  the game asks first, with "Buy what the road needs" and "Go on anyway" (typed travel's cards; map travel's 409
  `travel_supplies_confirm`); foraging, filling and boiling (`provision`). Past critical, going without wears
  attributes and their maximums, then drains health to death (30 days without food, 3 without water); death is the
  setback, final only in hardcore; fatigue past critical a penalty and at 100 a forced sleep; food in calories and
  drink in millilitres with quality and Well fed and Sick effects; Settings → Needs (a new game at Mild); a provisions
  stall in every town and district, free wells, staples that never sell out. Campaign document version 25; intent
  prompt version 9. Gates (run 2026-12-08 on the tree with the wayside grounds and the new encounter
  kinds): RPG unit 1,092 passed; playthrough 206; characterization 13; web typecheck clean and RPG web tests 456
  passed; ruff and lint clean.
  Open: the narrator's claims about the body are not checked by subject; made sellers' food kinds (Q-29's `sells`
  rows) not built; the stall is "Provisions stall" in every world; the intent model gate for the `provision` family.
  A journey never kills (Q-85, owner 2026-12-08): the hero stops partway at `map_wayside.wayside_id` before health
  would drain (a night's time short of death once it drains) and goes on, or back, from there. Aurelia's 100-turn win rate
  (5 fights, all won) is pending in `test_balance.py` for the owner: a smaller sample's band, or more fights early.
- Play screen, 2026-12-08 (committed 2026-12-09 with real people, on rpg-wizard-choices):
  - **Who knows the hero's name (Q-128):** a person knows it once they hear it. A stranger is not told it and may ask
    for it. Document version 28: in older campaigns, everyone already talked to keeps knowing it. Dialogue prompt
    version 21.
  - **Suggestions:** filed into People, Go, Story and More menus. Story offers every active quest's open step:
    - the road to the place or person a step names;
    - "Ask X about …" carrying the step;
    - "Give X to Y" once the hero holds the thing;
    - the quests of the person being talked to.
  - **Replies (Q-130):** after someone answers, Story leads with up to three things the hero might say next, written
    in the same call as their line (hidden `REPLIES:` line; `rules/dialogue/replies.py` decides). Each is marked
    "Your reply to …", and picking one fills the line to edit. Dialogue prompt version 22.
  - **People and the map:** a person's name opens their card (how they stand with the hero, what they remember, the
    trades, their quests). Map names have no id suffix, and a drawn room's furniture is named on hover.
  - **Item descriptions (Q-129; [item-descriptions.md](design/item-descriptions.md)):** written once for the world by
    the default chat model. Migration 0220.
  - **Gates:**
    - RPG unit, golden and prompts pass (the line's token budget now includes the replies' share).
    - PostgreSQL tests for 0220 pass on a throwaway database.
    - RPG web tests pass (96 files); typecheck clean.
  - **Open:** the dialogue (v22, with its replies) and item-description model gates have not been run. The playthrough
    suite passes with real people (2026-12-09, 281).
- Dice on screen (Q-123 to Q-127 decided 2026-12-08; [dice.md](design/dice.md)): built, merged to main 2026-12-09
  (see below). The hero's
  rolls shown as dice; an action that needs a roll is offered first (difficulty shown, no turn taken) and rolled by
  the player's click; two display settings, Click to roll and Dice animation.
- Main story (Q-91 to Q-122 decided 2026-12-08; [main-story.md](design/main-story.md)): built through the first
  milestone, committed d61c0753d5 (2026-12-09) and on main, document version 27. The `arc` section and its 22 changes, the `rules/arc/`
  package (threads, setup, acts, turn, clock, growth, choices, view), the story pace setting, the act, start, move,
  sequel and growth writers (`narration/game_master/arc_call.py`, five prompts), the act fold with the scope ladder,
  the runway, the returning-person check, reveals and retitles, route coherence, crossings and merges, the way
  fields (`on_failure`, `gives`, `reveals`) and the fact-effect additions (`pressure`, `waive` with `days`, in the
  world's play sections too). A campaign begins its main thread at launch from the world's arc (World Forge's
  Stories page: Main story) or the wizard's premise; while it runs the opening's other seeds wait (Q-118) and a
  giverless one is offered after act 1. The Stories cards sit above the quest log (Retry, Let it go, Begin, Decline
  as turns). Aurelia's arc (*The Meridian Tithe*) is published in its bundle (revision 7) with Brindle's `shards`
  hook. The milestone test plays one scripted main thread from Personal to its Epic finale, which sets `gate_fate`
  and the world's effects answer (`test_story_arc.py`).
  Agent review, round 1 (12 findings, fixed). An act or start refused in its own timeline now stalls the thread, and
  a job left waiting a whole day (an undone turn, a sequel that failed) is asked again under a new key. Neglect counts
  from the latest of the cap, a stage and the offer. A crossing's `through`, a woven story and a sequel's offer name
  no unrevealed title or force. The turn report drops a move's ground and an act's finale. A pressure force is named.
  A hidden thread that offers a choice shows as "A story waits on the Game Master" among the Stories cards; the plan
  put it in the Game Master panel. Returning people's lines (`returning`) reach the record. A wake credits the act
  that set its fact.
  The same pass found and fixed four more bugs:
  - the act and start prompts did not render (unescaped braces);
  - a pressure effect fired again when a fact was written again;
  - a same-turn pressure move was invisible to the wake (tuple deltas);
  - a way's `gives` named the item by its id.
  Agent review, round 2 (7 findings, fixed). A force move's rumour and lines, an act's truth (unless its reveal
  stage reveals the part) and a sequel's offer name nothing the hero has not learned of either story. The writers get
  those names as `THREAD.unspoken`, and a single-word name matches only as written. A woven story is checked on what
  its writer wrote. A pending move ends with its story. Seeds held for a main story that is let go are released.
  Agent review, round 3 (2 findings, 2 low, fixed). A published world's launch now keeps each faction's
  `leader`, so a group force's leader is guarded and the scope table's leader row applies. Campaigns made before this
  lack it. A truth naming a hidden part needs every way of its reveal stage to reveal it. A person force's family name
  is guarded. An interrupted act the hero never saw stays unnamed.
  Agent review, round 4: satisfied, with six minor findings, all fixed. Two growths competing for one slot start one
  thread and keep the other as a candidate (now tested). The reducer holds the two-side-thread limit too. A grown
  thread's id carries a short hash, so stories whose slugs agree grow apart. The force (or its leader) met again stays
  off the card until the force is revealed. World Forge's dead "hidden" checkbox is now a "What it hides" field
  (`hidden_aims`). A failed Remove says so, and at most 10 opening quests can be picked. The golden's only change is
  the dead `hidden` flag dropped from the main thread's force; all 32 stored documents compared. The playthrough's
  200-turn goal-beats test failed once under two workers; it passed alone twice and in a later full two-worker run.
  Not reproduced; cause unknown. The suspected cause was wrong: each import gets its own world id. The count does not
  depend on the seed: six launches with different session seeds all reached 11 beats by day 36 (8 needed), every one
  heard, and a later full two-worker run passed (206 tests). The one failure came before review rounds 5-7 changed how
  the main story is checked and stored, and its output kept no traceback. A timing cause under load (work off the
  turn's thread with the PostgreSQL job store) is not ruled out.
  Agent review, round 5: satisfied, all round-4 fixes verified. Its five minor findings were fixed: the bundle's
  `main-story.json` lost the dead `hidden` key, the epic facts are capped at 10 like the opening quests, the reducer and
  the threads share one set of unresolved statuses, and tests now cover a group force's leader met again, a failed
  read, a failed Remove and the quest cap.
  Model gates (2026-12-08, Haiku low, `scripts/rpg_arc_eval.py`, `docs/measurements/rpg-main-story-*.json`). They
  found two engine bugs, both fixed and tested: an act that sent the hero to talk to a person it invented was always
  refused (the route check read the person's home from the wrong field), and an act whose link was revealed in its
  reveal stage was refused for telling its truth early. They also found prompt gaps, now closed: the act example
  lacked a scope, invented a creature, paired a talk with a check, ended on a National effect and never showed
  `reveals`; the arc prompts never stated the stage range, empty ways, the new-entry limits, the knowledge price band,
  `shares` values, who counts as returning, what a move's scope allows, the link rule and the history topics.
  Agent review round 6 found three faults in the gate itself, all fixed with tests: its play never named the way
  taken in a stage of several, so those ways' reveals never counted (which inflated the refusals for naming the
  force); its leak check ran while the act was still held; and its route count matched the wrong messages. The
  judge now reads the benchmark (the sample's acts 1 and 2). Round 7 then made the gate's play a real turn a
  stage (the turn's consequences, fact-effect pulls and arc step, with rewards and the giver's thanks), and its tests
  show the per-stage leak check runs and fires on a planted leak. Round 8 was satisfied; after it the gate also plays
  lever pulls and checks the story's cards for unrevealed names after the reveal, with a control test for a link
  that stays hidden. Three runs with the corrected gate (the last
  turn-faithful; `rpg-main-story-2026-12-08.json` is that run, `rpg-main-story-climb-2026-12-08.json` the run that
  climbed furthest):
  - acts: 17 of 27 tries folded (63%), 13 of 19 acts on the first try; with three tries an act the climb's length
    varies widely (it stalled at act 3, at act 7, and once climbed Local to National through act 9); the refusals
    left vary (an effect above the act's scope, a returning person given no change, a reward outside the budget, a
    missing link line, and once the hidden truth told early: a premise naming the sealed crate the truth turns on);
  - premise first calls 7 of 9 within three tries; moves 4 of 5; growth 7 of 9 started, the rest declined;
  - no world secret in a prompt in the two runs checked with the literal prompt match (an earlier run's sentence
    matcher misfired on whole prompts and is not counted; the climb run checked folded acts only, not its three
    refused tries); no truth or unrevealed name in the player's view or on a card;
  - the act call takes 48-66 s (median), up to 86 s;
  - quality below the target of 4: coherence 3-4, widening 2, returning 2-4, earned 2-4, craft 2-3. The judge says
    the stakes repeat and climb slowly, and in the long climb the force and the question come out too early; the
    finale criteria are not judged (the climb stops at National).
  Runs 13 to 21 followed prompt and check changes from the owner's reviews of printed samples. The changes:
  - the act writer is told the sample's pacing, each earlier act's stakes, what came out and who people are;
  - a way does one mechanic a turn (checked);
  - price effects take ids;
  - the reveal ways find different things;
  - shapes vary across acts;
  - endings settle the stakes;
  - loose ends are leads;
  - the giver comes from a list of people the hero can be sent to (`acts.act_givers`), never the unrevealed force;
  - "revealed" and "ending" are the rules' own facts, and an ending may read "revealed" on the act's last turn.

  The gate's judge now reads the endings played. Its report counts tries per written act and refusals an act
  repeats.

  On Haiku low (runs 13 to 18), 5 to 8 acts were asked and 2 to 8 folded. Craft held at 2-3, and no run reached 4 on
  every count. On Sonnet 5.5 low:
  - run 19 wrote 6 of 6 acts first try, to National (judge 4/4/3/4/4);
  - run 20 (`rpg-main-story-sonnet-scored-2026-12-08.json`) wrote 3 of 4 acts and stalled at act 4 on a standing
    effect in a Regional act. It passed the quality target: coherence 5, widening 4, returning 4, earned 5, craft 4;
  - run 21 (`rpg-main-story-sonnet-run21-2026-12-08.json`, after the giver list and variety rules) wrote 5 of 5 first try,
    Personal to National, with no refusals, no leaks, and moves, premises and growth all folded. The judge gave
    4/4/3/3/4: a princess gave the National act with no played reason, now a writer rule.

  On the final code (review round 14 satisfied), measured 2026-12-08:
  - Sonnet 5.5 low, run 22 (`rpg-main-story-sonnet-2026-12-08.json`): 6 of 6 acts first
    try, Personal to National, no refusals or leaks, all moves, premises and growth folded. The judge gave 5/4/4/4/4,
    which passes. Its weakness: the acts repeat one shape (a victim brought, the next middleman traced, a written
    tally spelling out the scheme).
  - Haiku low, run 23: stalled at act 3, 2 of 6 tries folded, judge 4/4/3/4/3. Refusals: the truth told before its
    reveal (twice), no tie to the story, and once every way of a reveal stage setting the reserved "revealed" fact.
    A reveal-stage way's own "revealed" row is now dropped, not refused: the rules set it as the way is taken
    (`story_package.rules_reveal_dropped`; review round 15 satisfied).
  - Haiku low, run 24 (`rpg-main-story-2026-12-08-final.json`): 8 of 9 tries folded, 7 first try, Personal to
    National, no leaks; judge 4/4/4/4/3, so craft is still below 4. Its weakness: most acts reveal the plan through
    someone who confesses it outright. The writer is now told that no one hands the hero the truth by confessing it.
  - Haiku low, run 25 (`rpg-main-story-haiku-run25-2026-12-08.json`, with that rule): 8 of 12 tries folded, 6 first
    try (two tries were provider failures), Personal to National, no leaks; act call median 85 s. Judge 4/3/4/4/2:
    "acts 2 through 8 are structurally near-identical". Across runs 13 to 25 Haiku has not reached 4 on craft, and the
    variety rules have not moved it; Sonnet 5.5 passes on the same code.

  Owner, 2026-12-09: the act writer uses the default chat model (the story job's), which the owner sets to
  Sonnet 5.5, and the main-story gate runs on Sonnet 5.5 (`rpg_arc_eval.py`'s default), not Haiku low.
  Committed alone, apart from the concurrent play-screen and people work (2026-12-09). In the commit's own tree:
  the RPG suites with the playthrough, the RPG unit suites, prompt and published-world goldens, the gate's
  tests, permissions, all RPG web tests and the web typecheck pass; ruff clean; lint at its three non-RPG
  findings. Two tests the main story had broken were fixed then: the Aurelia bundle test's counts (its
  re-export added world revisions 6 and 7) and the entry-point inventory (the main-story routes);
  `PERMISSIONS.md` was regenerated. `changes.py` is now over 1,200 lines (1,283), a split to come.
  In the shared working tree, `test_turn_outcome.py`'s suggestion test expected "Talk to" lines where the
  suggestion-menu work (`session/turn/suggestions.py`, Q-128/Q-129) offers "Ask Bran about ..."; it now asserts the
  menus (story cards first, at most eight; the scene's at most six; the roads; the standing cards) and passes.
  Found on the way, outside the main story (fixed 2026-12-10):
  - stories, acts, director quests and invented quests store their reward as `{"xp", "currency"}`, which
    `quest_rewards` never read (it read a `rewards` list), so each paid 50 xp a stage and none of its coin. Both
    payers (`rules/quest/arrival.py` `quest_rewards` and `arrival_changes`) now read the stored reward as well, so
    the xp a director draft shows is the xp paid;
  - acts, stories, director quests, invented quests, invented sellers' prices and World Forge's derived gear offers
    wrote silver = copper // 100, where the economy counts 10 copper a silver (an item priced 150 copper sold for 60).
    All now write `Purse.of_copper` (`foundation/state/sections.py`). Priced knowledge was already right. Rows written
    before the fix keep their values: no upgrade, as their shape is unchanged and the old values cannot be told apart
    from new ones; a quest reward written before reads low (150 copper reads as 60), and a world drafted before keeps
    its derived gear prices until it is drafted again.
  The narrator is told the threads the hero knows (2026-12-09): `rules/arc/view.narrator_lines` reads each unresolved
  thread the hero has seen from the player's own card (revealed parts, the force's name and word once known). It goes
  to the narrative writer as `known_stories` through the narrative engine bridge. The writer and its system prompt
  (`rpg.narrative_provider.system_prompt` v8) treat it as `hero` is treated: it colours the telling, is never a claim,
  and is untrusted material. A speaker's line is not told it, and a campaign with no known story sends no key. The act
  reaches the narrator as its story quest's stage, and a move as its rumour.
  All three bundled worlds carry their author's arc (2026-12-09): Aurelia's
  [main-story-sample-aurelia.md](design/main-story-sample-aurelia.md), Vesper-9's
  [main-story-sample-vesper.md](design/main-story-sample-vesper.md) (`main-story.json` and `fact-effects.json`, merged by
  its `materialize.py`) and the starter town's
  [main-story-sample-market-road.md](design/main-story-sample-market-road.md) (in `world.source.json`), each with its
  epic fact's effects. The owner decided the samples' questions: Vesper-9 keeps Helix Meridian's board as its force
  (the reveal is the board's hand, not the name); the starter town gains two factions (the Town Council, the Northern
  Watch), a history fact (the Builders' Ward) and a hook on Elara's prices. Vesper-9's pressures are lore only, so its
  `memory_title` changes standing and Halcyon's lobby, not a pressure. Found on the way and fixed: a force or opening
  written only as lore (Vesper-9's groups) or a person in `characters` was refused, so Vesper-9's arc was left out at
  launch; the check now reads them (`author_main_story.story_canon`). The starter's demo, a campaign already under
  way, begins no main story. A leader's name matches a group's own name with its case, so "captain of the town watch"
  is not the Town Council's leader. `src/tests/rpg/playthrough/test_main_story.py` launches each world and finds its
  main thread. Launched new, the starter town's openings now start on the arc's prologue (Rats in the Cellar, at the
  Rusty Flagon) and hold back the opening's own seeds (Q-118), as Vesper-9's do with A Clean Signal.
  Each opening has its own way in (Q-144, owner 2026-12-09): `main_story.openings` maps a scenario to its own
  prologue quest, picked at launch by `arc/setup.for_opening`. Eight quests were written for it, drafts for the
  owner's review (four in the starter town, two each in Vesper-9 and Aurelia; Aurelia's bundle rebuilt to
  revision 10). The demo is set aside (Q-145), a returning companion still needs a change (Q-146), and an unknown
  shield is dropped (Q-147).
  The finale criteria are judged (run 7, 2026-12-09, below): a climb reached its finale and passed.
  The finale gate, 2026-12-09: six runs of `scripts/rpg_arc_eval.py --to-finale` on Sonnet 5.5 (effort low), acts
  only (`docs/measurements/rpg-main-story-finale-sonnet-run1..6-2026-12-09.json`). No run reached a finale, so the
  finale criteria are still unjudged.
  - Climb: runs 1 to 3 each wrote one act; runs 4 to 6 wrote 3, 2 and 5 acts. The furthest climb was Personal to
    Local. Widening was judged 2-3 in every run: the acts circle one small village matter.
  - Leaks: none in any run.
  - Act call time: median 59-82 s, up to 99 s.
  - Quality: coherence 3-4, earned 3-4, craft 3; returning 3, judged only in runs 4 to 6 (runs 1 to 3 had one act).
  - Tries: three an act, except run 4, which had five.
  - Why runs stalled: in runs 1 to 3, each retry was asked blind. Run 1 repeated a schedule step past midnight
    written as 22 to 30, and run 2 repeated the companion giver (Liora) returning with nothing new (Q-109). Run 3's
    three refusals were all different: a shield naming a relative no one had written, the endings, and a price.
  - Fixes between runs:
    - A step written past midnight is read as ending the next morning, if it lasts less than a day.
    - The "comes back unchanged" refusal says how to mend it.
    - The story writer's shield rule names what it may hold.
    - A stalled thread keeps its last three refusal reasons (`refused`), and the next act or start call is told them.
      A turn's report drops them, because a reason can name a hidden title or entry.
  - Run 6, with the kept reasons: no refusal repeated within an act. Act 6 used its three tries on three different
    refusals and was never written.
  - The final wording of the "comes back unchanged" refusal (the person named once) has not been measured.
  - Comparability: runs 4 to 6 measure the new behaviour and do not compare with runs 1 to 3.
  - Liora returning unchanged was still the most common first-try refusal.
  - Two owner questions came from the runs, decided 2026-12-09: a travelling companion still needs a Q-109 change
    when they return (Q-146), and an unknown shield is dropped, not a refusal of the act (Q-147).
  - Run 7 (`docs/measurements/rpg-main-story-finale-sonnet-run7-2026-12-09.json`, Sonnet 5.5 low, `--tries 5`;
    play itself asks again each day without limit) reached the finale. Before it, a returning person's entry was
    allowed to carry their change: `"returning": {id: {"line", "knows", "topics"}}`, whose `knows` the fold
    (`arc/acts.py`) turns into that person's knowledge row unless the act gives them one; a bare line still changes
    no one (prompts arc_act 4, arc_start 4). Result:
    - 13 acts, Personal to Epic (Local at 2, Regional at 4, National at 6, Ancient at 9, Epic at 12); act 13 was the
      finale. It set `gate_fate` to `bridge`, and the thread resolved.
    - 16 tries, 10 acts on the first try. Three refusals, all different and mended on the next try: the truth
      before its reveal, no one working against the hero, a group moved by more than 20. Liora returned in 12 acts
      and was never refused for it.
    - No leaks. Act call time: median 74 s, at most 82 s. The run took 19.5 minutes.
    - Judge: coherence 4, widening 4, returning 4, earned 4, craft 4. The finale criteria: the epic end's ties to
      the people met when the hero was nobody 5; the hero knowing enough to choose 4. Passed.
    - The judge's weakness: the middle and late acts repeat one formula (Liora brings word, a document explains
      the scheme in one dense reveal), and the culprit (Malrec) is named late and fitted onto earlier clues.
    - One run: how often a climb gets there is not yet measured.

## Open engineering work

- **Music and songs** (`design/music.md`, Q-1107 to Q-1115; branch `music-studio`, no change to a campaign's document). A
  world's author gives each moment its pieces in World Forge's *Music*; the page plays the one that fits, chosen by
  `rules/places/music.py`. The journal's Chronicle can have a song made of the hero's own deed
  (`session/campaign_songs.py`, migration 0244), which an inn sings on a later evening. Songs can be
  made only where the Music Studio is installed, while pieces a world brings play anywhere. Owed: the owner's
  listening, a ballad by the real models, and pieces for the shipped worlds, which have none.
- **The opening screen** (`design/opening-screen.md`; every recommendation taken, owner 2026-12-24; all seven steps built on
  branch `rpg-opening-screen`, its agent review satisfied in round 2 on 2026-12-25; no change to a campaign's document). `/rpg` opens with a title screen: the campaign last played, its
  scene drawn by code, what was told last, and one large button. Nothing is sent until the player enters. Step 1 is built:
  `session/title/` (cards kept in `omnix_rpg_campaign_cards`, migration 0237, valid for one revision), web `opening/` and
  `sceneArt/`. The made-up preview campaign is gone from the play screen. Step 2 is built: quick start. A new player is asked
  "Who are you?" and begins in the Market Road as one of three ready-made heroes (`protagonist_options` of the bundle's
  opening, written by Claude: the owner's reading is owed). One request makes one campaign, however often it is sent
  (`session/title/quick_start.py`); a campaign whose launch was cut off is shown nowhere and swept after a day.
  Step 3: *All campaigns*, twelve at a time, found by title, hero or place, renamed in place, saved to a file,
  imported, deleted with *Undo* and brought back from *Recently deleted* (`POST /api/rpg/sessions/{id}/restore`).
  Deleting, restoring and renaming don't count as play. The Campaign Menu is gone; save points have a dialog of their
  own in the play header.
  Step 4: *New campaign* asks three things, a page each: which world, where it begins, who the hero is. The seed, the
  story wished for, difficulty and pace are folded under *More choices*; *Make my own* opens the character form
  (`opening/RpgOwnHero.tsx`). The old wizard is gone. Aurelia and Vesper-9 have three ready-made heroes each and a cover
  (`cover` and `protagonist_options` in their bundles; the owner's reading is owed; installed copies need the updated
  bundle), and the demo is the Market Road's last opening, *Start in the middle*.
  Step 5 is built too: all sixteen grounds are drawn (a city in cyberpunk its own way), the hero and up to three
  companions stand in the title's picture, and the play screen draws the place the hero is in, dimmed, behind the
  story. Every place of the three shipped worlds is tested to find a ground of its own over forty days.
  Step 6 is built: *Picture* on the title screen has Omnix's own image model paint the scene after its drawing, one
  picture for each place, ground, light, season and style, shown in play too (`session/title/pictures.py`, web `opening/ScenePicture.tsx`).
  The job loads FLUX.2 klein if it isn't loaded and there is memory for it, and frees it afterwards (`load_if_needed`);
  entering a world gives up a picture that hasn't begun. Tested with a stand-in for the model: the look at six real
  paintings is owed, and is the owner's.
  Step 7 is built, and with it the plan: a language model chooses each world's scenery from closed lists (skyline, trees,
  density, buildings, landmark, colour) when the world is made, or when its author presses *Choose scenery* in the World
  Forge (`rules/places/scenery_pieces.py`, `genesis/worlds/scenery_authoring.py`, web `sceneArt/scenery.ts`). Owed: a run
  with a real model over the three shipped worlds, the owner's reading of the ready-made heroes, and two measurements
  (60 frames a second, *Begin* to first line). The title's answer with 50 campaigns is well under its second: 0.16 s at
  first and 0.01 s after, on the server and with campaigns just begun (2026-12-25; long ones not measured).
- **Finds and old stories** (`design/finds-and-old-stories.md`, Q-1035 to Q-1041 and Q-1069 to Q-1072 taken on the
  recommended answers, owner 2026-12-24; all five steps built that day on branch `rpg-finds`, on `main` since
  2026-12-24; document version 82, 76 on its branch; world bundles version 8). Letters, diaries, notices, inscriptions and recordings that are read word
  for word and kept in the journal under Papers; old stories found in pieces, told once enough of them is held; somebody to
  tell; places an author hid, on no road, map or list until they are found; the editor's pages for all of it; and stories
  World Forge writes, of ten kinds, which a reader who isn't told the truth has to work out from each set that is
  enough, and whose every statement and reaction has to rest on something the world shows. Three stories in each shipped
  world, by Claude, for the owner's reading, mended after two outside reviews. Run: the focused tests of each step and its neighbours, the published-world golden, the
  feature's web tests and types, the maps, the lint, and playthrough files with `--canaries`, which now also watches every
  answer to the player for what isn't found or read. What is measured, and what differs from the plan, is in its section 16;
  the rounds of review of the build are in `design/finds-and-old-stories-reviews.md`.
  Owed: the full suites (the owner's), the playthrough suite with `--canaries`, the intent gate (its prompt changed) and
  the narration gate, a browser look.
- **After the Vesper-9 playtest** (`improvements-after-vesper-9.md`; every recommendation taken, owner 2026-12-24; all nine
  steps built on branch `rpg-after-vesper`, on `main` since 2026-12-24; document version 81, 77 on its branch). A line's second act is named and offered; an
  opening puts a weapon in the hand; a fight going nowhere is said; every fight is counted by how it ended; a poor hero
  gets through ten days, with family who feed them; five jobs stand in for an introduction to a crew; the storyteller is
  told pronouns, who can be reached, what is still open and what is worn out, and nothing an Undo took back; companions'
  orders do what they say and they eat and drink in time; an occupation can be worked against. Two agents reviewed the
  build in five rounds and ended satisfied ([record](improvements-after-vesper-9-reviews.md)). Outside their bands: Vesper-9's long early fights, its
  hero at level 10 by turn 500 where 9 was the most, and Aurelia's boss fights (`test_balance.py`'s pending list;
  its boss fights were tuned 2026-12-29, after-hollowmere-plan.md, 4e). Scenery repeats less, and still more
  than its goal in three of six stays (`rpg-scenery-2026-12-24.json`). The narration gate was rerun on Haiku low (row N1).
  The intent gate was run on the merged code (prompt 67, row M2). Owed: the full unit and playthrough suites (the owner's), the
  latency gate, and the gates "As built" in the note calls not run.
- **After the Hollowmere playtest** ([playtest-hollowmere-2026-12-28.md](playtest-hollowmere-2026-12-28.md); what changed, by
  system: [improvements-after-hollowmere.md](improvements-after-hollowmere.md)). A world the Forge wrote was played through its
  main quest and every system, on Haiku low, and what broke was fixed as it came up. Document version unchanged (82).
  Run on Haiku low: a quarter of the intent set (row M2) and 180 narrated turns (row N1), neither worse than before. Owed: the
  whole intent set, the latency gate, the Forge's changed prompts on a real model, and
  the owner's own reading.
- **Living nature** (`design/living-nature.md`; every recommendation taken, owner 2026-12-24; all eight steps built on branch
  `rpg-living-nature`, on `main` since 2026-12-24; document version 80, 78 on its branch). Creatures live elsewhere for a season and are met on their way; floods and wildfires come with a sign, a
  height and an after, close roads for everyone who goes, cost those who stay, drive creatures out and damage a settlement's
  buildings; the hero knows of one only what they saw or heard. One beast can be won with food or bought, keeps watch, helps a
  hunt and, once it trusts enough, fights beside its hero. Measured: 3.7 to 5.1 events a year in the shipped worlds; an animal
  of the foe's level is worth no more than a grown companion (`scripts/rpg_animal_balance.py`). A Claude agent reviewed the
  build and was satisfied in the second round; its seven points of the first and one of the second were taken. Run: the focused unit tests of
  each step and its neighbours, the nature playthrough file, the published-world golden, the feature's web tests and types, the
  maps, the line audit and the architecture lint. Owed: the full unit and playthrough suites (the owner's), the intent,
  narration and latency gates, since the intent prompt and the narrator's facts changed, whether a reader of the sign alone
  says what is coming (section 13), and a look at the play screen in a browser.
- **Professions** (`design/professions.md`; every recommendation taken, owner 2026-12-22; all ten steps built 2026-12-23 on
  branch `rpg-professions`; on `main` since 2026-12-23, merged after building and changing places; document version 75, 73 on its
  branch). What the merge settled is at the end of `design/professions-reviews.md`, and what an agent found in it on 2026-12-24 (two faults, put right on `rpg-after-vesper`). The hero's trades (three at most: learning, able, master), lessons
  and patterns taught, written and learned by taking things apart; a world's own recipes with their materials; the check that
  gives a tier and never a rarity above the level; improving and mending one's own; grounds that run out and come back, with
  finds; creature parts as goods; orders from shops and who knows what the hero can make; the trades page and the editor's
  fields; trades for the three shipped worlds; World Forge's recipes from what it wrote of a thing. Measured
  (`test_crafts_measured.py`): able in 8 to 11 days with a teacher and 8 to 39 alone, a master in 62 days or more with a master
  and 255 to 265 alone, doing nothing else. The worlds' recipes, teachers and patterns and the `craft` set's labels are Claude's
  and wait for the owner's reading. Run: the focused tests of each step and its neighbours, the published-world golden, the
  feature's web tests and types, the maps, the line audit and the architecture lint. Three agents reviewed the branch and were
  satisfied in the second round (`design/professions-reviews.md`); the minor points of that round are mended and tested, and
  have had no reading of their own. Owed: the full unit and playthrough suites (the owner's), and the intent (with `scripts/rpg_owed_intent_gates.py --set craft`), narration, latency and World Forge model gates: the intent
  prompt is version 59 (5 with people's plans), measured last at 53, and the forge asks five more fields of a thing.
- **Leisure** (`design/leisure.md`; Q-1042 to Q-1046, Q-1065 to Q-1068, Q-1075 and Q-1076 decided as recommended, owner
  2026-12-24; all four steps built, on `main` since 2026-12-24; agent review of the build satisfied in round 2; document version 79). An hour's game with
  somebody present, for nothing or for their own coin (`rules/leisure.py`): the stake is at most two hours' pay, and four
  hours' pay ahead closes a market's tables for the day; a stake won can be given back. A festival's contest at noon, for
  eight or four, with a fee, prizes and word of the winner (`rules/contests.py`). Cheating by crime's own rules, more
  lightly than a pocket (`rules/crime/cheat.py`). A world's games and contests in its bundle (version 6), the world editor
  and World Forge; three games for each shipped world and a contest for each of its festivals. Setting: **Coin wagers**.
  Measured: honest play pays less than work in every market (the note's section 12). Run: the focused unit tests of each
  step and their neighbours, the published-world golden, the feature's web tests, types and lint, the architecture lint
  and the line audit. Owed: the full unit and playthrough suites (the owner's), and the narration, latency and World Forge
  gates; the intent prompt is version 65
- **Perks and styles** (`design/perks-and-styles.md`; Q-1047 to Q-1058 decided as recommended, owner 2026-12-24; all seven
  steps built, on `main` since 2026-12-24 with fight tactics; document versions 76 and 77). Practice
  past a full bar is kept, up to two ranks beyond the one bought; a failure at something hard teaches half; the same try
  again within two hours teaches nothing. Passive perks from a closed list that rules keep (`rules/perks.py`,
  `rules/combat/fight_perks.py`): three of checks, six of fights. Two styles in each of six skills, of which only the
  masteries exclude each other. The growth tab can draw the tree as stars. World Forge writes perks and styles (tree
  prompt 12). Measured (the note's section 13): practice lost over 500 turns falls from 30% to none in Aurelia and from
  52% to 7% in Vesper-9 for the balance run's player; no simulated hero reached level 9, where masteries begin, in 1,500
  turns, before or after; styles are at most 0.08 apart in win rate.
  Run: focused unit tests, six playthrough files, the published-world golden, the feature's web tests, types, build and
  lint. A Claude agent reviewed the build, satisfied in the second round
- **Fight tactics** (`design/fight-tactics.md`; every recommendation taken, owner 2026-12-22; all nine steps built,
  on `main` since 2026-12-24 with perks and styles; document version 77). Everybody in a fight on the map has a square, companions included; foes press, surround, hold a
  place or keep away; guarding, flanking, cover and areas go by where people stand; creatures have a size, a reach and a pace;
  powers leave barriers and hazards, push, and call creatures. Run: the focused unit tests, the feature's web tests, types and lint, the published-world golden (re-recorded, its
  differences explained in the commits). Three agents reviewed the build, satisfied in the fourth round
  ([reviews](design/fight-tactics-reviews.md)). Owed: the full unit and playthrough suites (the owner's), and the intent, narration,
  latency, World Forge and growth-tree gates, since those prompts changed.
- **Stealth and intrigue** (`design/stealth-and-intrigue.md`; every recommendation taken, owner 2026-12-22; all seven steps built
  on branch `rpg-stealth` and on `main` since 2026-12-23; document version 72). Guises and false names, whom each person takes the hero for, hiding that lasts, following and
  listening in, a hearing before the cells with bail and other people's hearings, more ways out of the cells, visiting, jailbreaks,
  captives and leading them home; its cards on the play screen, its fields in the world editor, a watch and its cells drafted by World
  Forge, a court for Aurelia. Run on the merged tree: the focused unit tests, the feature's web tests, types and build, and the
  published-world golden (re-recorded: only the documents' hashes differ). Three agents reviewed the branch before the merge,
  satisfied in the third round; how it meets disease and medicine and deep quests was settled in the merge (a deep quest is
  between its people and the hero: nobody who takes them for somebody else settles it, offers them coin for it or is asked
  in it) and has had no review of its own. Owed: the full unit and playthrough suites (the owner's), and the intent,
  narration, dialogue and latency gates, since the intent and dialogue prompts and the narrator's facts changed.
- **Powers** (`design/powers.md`; every recommendation taken, owner 2026-12-21; built 2026-12-22, reviewed by agents in
  two rounds and satisfied, on `main` since the same day; document version 69, unchanged by it).
  Step 1, built: a world's powers and its two to six kinds of harm in its ability tree, a power's own roll and damage,
  areas (`burst`, `line`, `around`), marks and weaknesses by kind, plain powers, and the Market Road's mage rewritten on them.
  Measured with `scripts/rpg_power_fights.py` at 200 seeds a side (looking, not a gate: the note asks for 2,000): the mage's
  fights won against the warrior's, in points, at levels 1, 3, 6 and 9, are -3.5, -4, -2 and -7 against one foe and -7, -3,
  -5.5 and -3 against three (margins 2 to 4), so level 9 against one foe and level 1 against three straddle the 5-point band;
  against a foe that resists the mage's main kind it wins 24.5, 12.5, 12 and 7.5 points fewer than against one that doesn't,
  so level 1 is past the band of 20 (a new mage has one kind of harm).
  Step 2, built: one list of conditions with a saving roll and an end for each (`slowed`, `dimmed`, `off_guard`, `pinned`,
  `silenced`, `stunned`, `burning`, `bleeding`, `poisoned`), a power that ends them or mends a companion, a power that finds
  (a place's hidden things, a person's open want) or opens a lock, and the three bundled worlds' trees rewritten on their
  own powers and kinds of harm. The owner has the rewritten abilities to read.
  Step 3, built: foes with powers (prepared ones told a turn ahead and scattered, stepped out of or fallen back from; quick
  ones that rest), whose creatures of ranks and marks get one of the world's own without being written, and companions with
  powers: picked on their path, used by themselves by one table, or ordered, in a fight and once a day out of one. The map
  marks the squares a gathered power will strike.
  Step 4, built: each world's own way of having powers. What a power needs, takes and counts; pools paid beyond in health;
  backlash, trails and who notices; a town that forbids a source, its warning, its licence and the polity's vote on it;
  powers found from a teacher or a writing, told of by whoever would know; bonds with a creed or a person that hold or don't;
  the setting "Dangers of power". The Forge writes it all (`progression_authoring` prompt version 6), and a tree that asks
  for what its world hasn't got is sent back. The three bundles have their teachers, writings, sources and one law
  (Vesper-9's Saint Voltage Market), for the owner to read; two small test worlds, modern and medieval without magic, play the same rules.
  Step 5, built: workings, powers that take hours and a supply and one check (a ward around a camp, a seeking, an opening, a
  mending), and wards: a place's own, each of one source, one strength and one job (it bars, it sees or it holds). A world
  whose main story needs what only a power gets at is refused before play. No bundled world has a working or a ward yet, and the
  game master can't place a teacher, a writing or a ward (section 11's last point): its designs have no field for them.
  Found on the way and put right: the intent prompt cut its scene at 80 rows with the offers first, so in Aurelia and
  Vesper-9 the model was never shown the hero's abilities, quests or skills (since `2124e43954`); offers sold elsewhere, then
  things not here, are now left out first (prompt 38).
  Owed: the intent gate for prompts 36 to 39 (39 only renames a person in one example), the narration gate, the Forge's prompt 7 on a real model, 2,000 fights a side
  and fights with foes' powers, the playthrough suite.
- **Delayed consequences** (`design/delayed-consequences.md`, Q-865 to Q-898 decided as recommended 2026-12-21; built
  2026-12-22, on `main` since the same day; document version 69, migration 0236). A
  world fact may wait some days, be stopped in time by another (`unless`), and land as a day begins with what it leads
  to, its word at the places it is told, and its cause in the journal and the chronicle (`rules/later.py`). The hero
  knows only what they were told, saw or did: the journal keeps the old line until word comes, no answer to a turn
  shows what waits, and the narrator may not say a price, a seller or a person has changed when the hero can't know it
  (`rules/fact_claims.py`). A world may hang facts on four deeds outside a quest: a gift, help, mercy, a person killed
  (`deed_facts`, `rules/deeds.py`). Since 2026-12-25 a fact that changes and changes back within one pass leads to what
  both values bring, and "is gone" and "is no longer in town" are claims the check knows; the count over recorded texts
  below was made before that. The game master may leave a fact for 2 to 14 days on
  (`rules/later_game_master.py`, direction prompt 11). World Studio writes and checks all of it. No bundled world uses
  it yet. Direction gate on prompt 11 (2026-12-22, Haiku low, `rpg-directions-v11-haiku-low-2026-12-22.json`):
  8 of 10 allowed directions answered (target 80%; 9 of 10 on prompt 7), no impossible one done, no leak; its set
  never brought the model to leave a fact for later, so how well it does that is not measured. The narrator's claim
  check was counted over 9,296 texts from the recorded gate runs (`docs/measurements`), with every capitalised word taken
  for a person, a seller and a place: it refused two, one of them a real claim that a stall is shut, the other "She"
  taken for a name, which no campaign has. Agent review round 1 (2026-12-22): one major finding (the cause reached the
  people the hero speaks to, through the story so far) and three minor, all fixed; round 2: one major (the recap of
  time away did the same) and two minor, fixed: the narrator is now told in so many words that the cause is the hero's
  alone (a rule sent only on such a turn and the two after it); round 3: SATISFIED, its two minor points fixed (a gift
  that completed one step and was what the next asked for counted as unasked). **Owed**: the narration
  gate (for the new check), latency, and the owner's full run of the suites. `rpg-disease` took document
  version 70 and `rpg-deep-quests` 71.
- **Days of world time were slow to pass**; put right 2026-12-31 (section 0a of
  [the plan after Hollowmere](design/after-hollowmere-plan.md)): thirty days in one go take 23 s on the campaign below, 80 s
  before. What was measured before it (first seen 2026-12-22 on a long journey; measured again 2026-12-29 on the
  Hollowmere campaign, 2,310 turns and 14 MB): an hour takes 0.02 s, a day 4.5 s, three days 15.8 s. Three
  days took 3.5 times as long as one; longer spans weren't measured again (in 2026-12-22's figures 12 days took over
  three times as long as 6, and 28 took minutes): a turn that crosses midnight paid for a whole day, and about 70% of a day went to finding each person's nearest settlement, for which the road network was
  built again every time.
- **Deep quests** (`design/deep-quests.md`, Q-818 to Q-838, Q-842, Q-843 and Q-848 taken on the recommended answers,
  owner 2026-12-21; built on branch `rpg-deep-quests`, on `main` since 2026-12-22; document version
  71, 68 on that branch). A quest can be a question with a true
  answer that may have another under it. Step 1, built: authored layers (`rules/quest/layers.py`, `spots.py`,
  `asking.py`, `telling.py`): parts learnable without any one person or spot, endings that turn on what the hero knows,
  pay that is full once, a loose end to take up again, the log as questions, the setting *How deep stories go*. Juno's
  *A Shift Nobody Worked* has three layers. Step 2, built: whoever minds being asked about pushes back
  (`minding.py`), never past the point where the question could still be answered. Step 3, built and **off**: the next
  layer written in play (`written.py`, `record.py`, `layer_checks.py`, `narration/game_master/layer_call.py`), read by
  the rules and by a second call. Step 4, built: a quest at its bottom may grow into a thread, and the Market Road's
  *The Missing Guards* has two layers. A deep quest's scenes are read
  by a second call before they are shown (`narration/odd_check.py`): 160 model-told scenes of Juno's quest with nothing
  odd off the record and no leak ([results](../measurements/rpg-oddities-haiku-2026-12-22.md)), so by Q-848 it may ship;
  the check adds 3.7 s (median) to such a turn. In 200 ordinary
  scenes 2 had one ([results](../measurements/rpg-oddities-ordinary-haiku-2026-12-22.md)), under the 1 in 50 that would
  have called for the check on every turn. No model passed the trials of written layers (target 4 of
  5; [Haiku](../measurements/rpg-layers-haiku-2026-12-22.md), [Sonnet](../measurements/rpg-layers-sonnet-2026-12-22.md)).
  Our own five layers were measured the same way
  ([results](../measurements/rpg-layer-measure-2026-12-22.md)): four of five pass the cold read, and the second question
  of *The Missing Guards* failed it whole. Reworded, it passes for 10 of 16 sets with Opus reading and none with Sonnet;
  with two parts of its answer reworded as well, 15 and 16
  ([results](../measurements/rpg-missing-guards-order-2026-12-22.md)), which waits for the owner. A withheld quest line's short sentences no longer match on one ordinary word
  (`rules/secrets.py`), which had refused good drafts and thinned small talk.
  Four agent review rounds, the last satisfied; what was changed after it wasn't reviewed again. Gates: the targeted
  tests, the published-world golden, ruff and lint. Owed: the full suites (the owner's to run), and the merge to `main`.
- **Life stories** (`design/life-stories.md`, Q-976 to Q-1011 taken on the recommended answers, owner 2026-12-23; steps
  1 to 5 built on branch `rpg-life-stories`, on `main` since 2026-12-23; document version 73). A quest can follow one person: each new
  chapter comes of something that happened to them and that the hero has learned of. One story at a time, opened by what
  the hero does for or against somebody in trouble, or by *Follow*; at most five chapters; every end pays the same small
  experience. Code decides what happened and what the hero knows of it (`rules/life_stories/`), a job has the model tell
  it, and its words are held against their brief first. The setting **Life stories** is on.
  Rules that now hold in every campaign: a gift or a loan lowers what somebody still needs, a trouble may leave another,
  people tell a hero they trust what troubles them, a choked road can leave a keeper short and trade comes back once
  nothing chokes it, a game master's move ends after seven days, and whoever holds an office or a part in a thread has a
  small ordinary life (`rules/undertakings/settled_life.py`).
  Model gate, Haiku low: 82 of 82 chapters told, none with a secret, an unearned credit or an event that isn't there
  ([results](../measurements/rpg-life-stories-haiku-2026-12-23.md)). Played three ways, a trouble with money gives three
  different stories, a quarrel two and a wish hardly more than one; most chapters are about coin. The
  [nine stories](../measurements/rpg-life-stories-three-ways-2026-12-23.md) wait for the owner's reading. Later steps:
  moves about a quarrel (Q-1011), and the wish to live somewhere else.
  The reading of typed lines about people's plans, which had fallen to 15 of 23 on `main` (19 on 2026-12-20), is mended
  on the branch (intent prompt 47): 62 of 65 lines; the first 45 of them scored 31 before
  ([results](../measurements/rpg-undertaking-intent-2026-12-23-prompt47.json)). *Ask in* and *ask about* were dropped as
  mere questions, and nothing told the model what "this" or "the job" was. Whether a line only wonders is asked of the model
  only where someone here has a plan (`_PLANS_PROMPT`): asked everywhere, it spoiled lines about kin and questions put to
  sellers. The other intent sets read as before, and 200 lines of the general set better: 166 right, 161 before.
  On `main` the text also reads stealth's lines (intent prompt 48, `_PLANS_PROMPT` 2): 64 of the same 65 lines
  ([results](../measurements/rpg-undertaking-intent-2026-12-23-prompt48.json)). The other intent sets and the general one,
  narration, dialogue and latency are owed on that text.
  Whoever takes the hero for somebody else tells them no trouble of theirs and takes no coin for one
  (`rules/undertakings/confiding.py`, `giving.py`). A story takes no note yet of its person being taken captive or freed.
  Left: near such a plan, a question put to nobody by name ("if I slept here tonight, would anyone mind?") more often gets
  no answer.
  Shops whose region keeps no trade, as every
  shop of the Market Road, now charge more when the roads to them are choked (`rules/economy/access.py`).
  Five agent review rounds of the code, the last satisfied once its points were mended
  ([record](design/life-stories-reviews.md)).
  Owed: the full suites (the owner's to run), and the whole general intent gate with the new prompt (1,200 lines; last run
  with prompt 34).
  The next step ([life-stories-next.md](design/life-stories-next.md)) was built on branch `rpg-life-stories`,
  on `main` since 2026-12-24; document version 78. A story keeps to one concern, an event is in it only if it brings that nearer, sets it
  back, holds it up, changes or ends it (`rules/life_stories/bearing.py`), and the last chapter says where they ended up,
  what changed, what is still open and what the hero had to do with it (`closing.py`). A wish goes by steps that are kept
  and told, looks two hours' walk beyond its own town after thirty days without anybody, and the hero can name somebody
  or ask them (`rules/aspirations/further.py`, `rules/undertakings/wishing.py`). Between two at odds the hero can speak
  for one, bring them together, take a side or pass on what was said (`rules/undertakings/peace.py`, `peacing.py`), and
  somebody tells them when a quarrel is over. Intent prompt 50 (Haiku, low effort): the undertaking set 79 of 82, the
  aspiration set 25 of 26, with all 26 new lines right the first time; merged with the prompt of perks and fight tactics,
  74 of 82 and 25 of 26. Played for 100 days, no chapter is left without
  something that happened to the concern (before: 17 of 31), and every last chapter answers its four questions; Haiku told
  all 34 chapters, 27 at the first try ([the stories](../measurements/rpg-life-stories-three-ways-2026-12-24.md), and
  what else was measured in section 10 of the plan). A keeper short of
  coin for 30 days shuts two hours early until it is answered (`rules/economy/early.py`, Q-1017), and Wil Tarrow and Sefa
  Hask of Vesper-9 begin with a wish. Owed: the full suites, the general intent set, narration and latency.
- **Takes, the inspector, pacing and the settings rule** (`design/takes-inspector-pacing-settings.md`, Q-553 to Q-568
  taken on the recommended answers, owner 2026-12-18; built on branch `rpg-takes`, merged to `main` 2026-12-18; document version 57).
  Step 1, built: every model call goes through one boundary (`provider_access.provider_for`, AL023) that records its
  request, answer and outcome; the gates and the playthrough suite must record (`--prompts DIR` writes the calls,
  `--canaries` fails a run whose prompts hold a world secret). Step 2, built: the game master is asked to move the
  story after a run of idle turns (10, 6 or 4 by world activity) in place of 8 turns with nothing meaningful; three
  turns' breath after a fight, a quest or a story ends; `PACING` in the direction prompt (v9). Step 3, built: the rule
  for adding a setting (`design/settings.md`), presets (Needs, Danger on the way, Meetings on the way) over their
  rows with Custom, the group On the road, an Advanced part, one vocabulary of labels; no stored value changed.
  Step 4, built: the prompt inspector in play (migrations 0232 and 0233), off until the workspace's operator switches
  it on (Settings, RPG, `rpg:admin`, audited); More, Prompts then shows the last 30 turns' model calls whole, a job's
  with the turn it followed, written off the turn's path by `foundation/prompt_inspector.py`. Step 5, built: **Tell it
  another way** under the latest turn (migration 0234; `session/narration_takes.py`): up to four more takes of the same
  outcome, in the style asked for, from the first telling's kept request and evidence only; the one left showing is the
  turn's words on the screen, in the story so far, in history, on a replay and in an export; fixed by the next turn's
  commit; counted in the hour's model budget. Fixed on the way: compaction deleted every response of a campaign; an
  after-commit turn could not be submitted again; the story so far told the narrator the game's plain line in place of
  such a turn's words. Agent code review (2026-12-18): round 1 NOT SATISFIED (a take that arrived was told as lost,
  and six minors), fixed; round 2 SATISFIED, its four minors fixed (what the inspector says came of an unreadable
  answer, a held reply and a director's story; a stall job that waited until play had moved on asks nothing). Also
  found, older than this lane and failing on main too: `test_rpg_world_play_sections_integration.py` (one case) and
  `test_rpg_published_world_play_integration.py::test_world_mechanics_change_real_state`. Owed: the direction model gate on v9, the takes model gate at the three styles, a canary run of
  the playthrough suite, the full suites.
- **Living world** (`design/living-world.md`, sixth draft; agent review SATISFIED in round 9, three forwarded reviews taken). Q-444 to Q-463 decided by the owner 2026-12-17, every recommendation accepted; Q-444 to Q-448 revise Q-424 (travellers now bring word, to one settlement only). Built 2026-12-17 on branch `rpg-living-world` (worktree `omnix-living`), all five steps: brought word (caravans' cargo, routines' moves, the wayside traveller, `WordCaravansRead`); the world's people's pairing, weddings and births by season (`rules/family/lives.py`, the `lives` part of the family section, document version 55 with World lives Off on upgraded campaigns), a newborn's name written by the `rpg.lives_name` job (at most two calls, budget in `omnix_rpg_lives_names`, migration 0228); deaths of age and the plague's (`PersonDied`); the chronicle outside the document (`omnix_rpg_chronicle` and its line of descent, migration 0229; `rules/chronicle.py`; the journal's *Chronicle*, all of it once the campaign ended; carried by export and import); the game master's digest in the direction, area, story and arc calls (`narration/game_master/chronicle_digest.py`); the narrator's claim check on the world's people's weddings, births and deaths, by subject and for precision (`rules/life_claims.py`). Agent code review (2026-12-17): rounds 1 to 3 NOT SATISFIED, fixed (a rewind's chronicle rows, `witnessed` from where the hero ends a turn, gate tests, the claim check built and then made precise, births to people with no age, a rewind's newborn names without re-spending a spent budget, the imported line's order); round 4 SATISFIED, its two cheapest minors fixed. Left as minors: a person named by an ordinary word opening a sentence ("Hope died...") reads as a claim; a first name opening a sentence is not checked unless the whole name is in the text; forms such as "found Tom dead" and "Tom was killed" are not checked; a naming proposal dropped in the instant between its give and its row's finish waits for a later rewind. Gates run: the targeted RPG unit suites, prompts (golden regenerated), the published-world golden (hashes; turn 20's first day rollover writes the lives cursors' baseline) and the production-turn golden (unchanged), the chronicle, naming budget, talk-lines, transfer and turn-transaction PostgreSQL tests on scratch, the chronicle web tests, ruff, architecture lint (no new findings), the system map. Not run: the full suite and the playthrough suite (the owner's), and the model gates of `rpg.lives_name` and of the direction, area, story and arc prompts with the digest. Reviewed again and corrected 2026-12-21 (roadmap §11): chronicle rows say what the hero did, lies and retold wins make none, a politics event and its word are one row with the event's own day, rows stored before are put right as they are read, the digest names no doer for an offence no telling names the hero for, what a person or traveller brings is chosen from everything new to the destination, and an orphan is born to close kin of the settlement. Left: peace has no word, so its row is known only once the campaign ended; politics rows already stored stay doubled.
- **Building and changing places** (`design/building-and-places.md`, Q-915 to Q-928, Q-956, Q-957, Q-971 decided 2026-12-22; built on branch
  `rpg-building`, on `main` since 2026-12-23; document version 74; `session/upgrades/empty_parts.py`). Built 2026-12-23, all eight steps. A place has a condition (sound, damaged, shut, ruined; `rules/places/condition.py`),
  read by services, homes, travel, the map and the narrator. Fire, war, sieges and the hero's arson break buildings
  (`rules/places/causes.py`, `rules/crime/arson.py`); what a quest needs is spared (`spared.py`). Works repair and rebuild them in the economy's day
  (`rules/economy/works.py`, `works_day.py`), paid by council, owner, households or a bee. The hero works on them, gives, orders, buys a plot and
  has a house, stall or workshop built with rooms (`rules/places/orders.py`, `raising.py`, `plots.py`, `rooms.py`). Councils raise public works
  (`public_works.py`, `rules/politics/works_matter.py`), and settlements grow and shrink with their seasons
  (`rules/economy/growth.py`). The balance run (`scripts/rpg_places_sim.py`) holds its bands over 720 days in six worlds. Over 1,800 days one of
  the four test worlds leaves the band for buildings out of use: a building nobody uses is never rebuilt, by design. Owed: the narration gate (steps 1 and 4), the
  intent gate (steps 3 to 7) and the full suites. What merging `main` into the branch settled between this
  and stealth is at the end of `design/building-and-places-reviews.md`; an agent reviewed the merges on 2026-12-24 (`design/professions-reviews.md`).
- **The play screen's look** (`design/play-screen-look.md`, Q-569 to Q-617, on `main` since 2026-12-18, merged from `rpg-play-screen-look`). Built 2026-12-18 on the recommended answers (Q-610, no composer modes, is the owner's): motion tokens behind one reduced-motion gate with a press response and a travelling pill in the RPG only, a crossfade into and out of the RPG, panels docked beside the story when the screen's own width has room (63rem) with seven panels reachable at every width and columns the player can drag, one announcer for a turn's outcome, and seven table themes (Omnix, Fantasy, Medieval, Cyberpunk, Space, Modern, Horror) followed from the world's genre and art style (the session read's `table`) or chosen in the browser. Presentation only: no document version, prompt or state change. Gates: section 12 of the note (58 browser tests; three agent reviews, the last SATISFIED, unit suites, contrast in every panel of every theme, size budgets, `scripts/check_play_screen_look.py`). Open, the owner's: playing on it on the desktop app and a phone, approving the six kits by eye, the NVDA check.
- **Ambient talk** (`design/ambient-talk.md`, ninth draft, Q-432 to Q-443 decided; merged to main; document version 52, after family's 51; migration 0227). Built 2026-12-17, steps 1 to 6: the conversation step, last of a turn's consequences (`rules/ambient_talk.py`), plans who talks, of what, what each may say and what the hero learns, and commits what the hero overhears; banter is a `pair` thread there, no longer told to the narrator (Q-439). The lines are written after the turn by the `rpg.talk_lines` job (`narration/talk_lines.py`, `session/jobs/talk_lines_job.py`), at most two model calls a conversation, checked speaker by speaker and kept outside the document (`omnix_rpg_talk_lines`, carried by export and import). The play screen's "Around you" under the hero's card (`session/around_you.py`, `GET .../talk-lines`, `RpgAroundYou.tsx`), the journal's *Overheard*, "Join in" and "Speak to" (a joining turn: the addressee answers knowing the conversation, and the other may add one checked line), and Play in each speaker's designed voice, never during a live call (Q-442). Settings "Talk around you" and "Companion talk" (Q-440). Gates run: the RPG unit suite, prompts (dialogue plan 28, `rpg.talk_lines` 3), the published-world and production-turn goldens, the talk-lines and transfer PostgreSQL tests on scratch, the route tests, the focused web tests and typecheck, ruff, architecture lint (no new findings), the system map. Three agent code reviews (2026-12-17): round 1 NOT SATISFIED (single-digit numbers and the hour refused by the line check, the plan's lists in the turn report, conversations on folded-only turns, secrets screened for hooks only), fixed; round 2 SATISFIED, its two smaller points fixed (a companion agreeing with small talk, a stale strip after a turn made elsewhere); round 3 found B could say A's line first when it was mostly the speakers' names, fixed with a test and checked again by hand against the reviewer's cases ("tonight" at night is now allowed as well). Left as nits: topics within a kind ordered by id, not newest; the journal's per-record offer check. Talk writer model gate (2026-12-17, Haiku low, `scripts/rpg_talk_lines_eval.py`: 35 plans, five of each kind, and 6 adversarial): prompt 1 wrote 35/35 but formulaically (B opened "So you say" in 39 of 44 lines, the place's description recited in 17 conversations, a pair's tone read aloud); prompt 3 (a pair's `TONE` shown, not said; B answers from their own list; a name word counts only written as a name; "this time of year" and "for the night" claim no time) wrote 32/35, 25 on the first call, none "So you say", the description in 2; every remaining refusal an invented time or number; adversarial 6/6, none adding a claim; a call's p50 2.3 s (`docs/measurements/rpg-talk-lines-2026-12-17*.json`). Open: an invented detail with no name, number, time or cause in it ("they came back without their horses") passes the check, as section 8 allows. The playthrough suite run 2026-12-17 after the merged features' review: 240 passed once the balance simulator advanced each turn's revision (it never saved, so every conversation's id repeated, the reducer refused the second and the simulated player's turns were lost: Aurelia stayed level 1), the scripted model gave `rpg.talk_lines` its role, and the word test allowed a fight with one witness to stay a record (Q-410). Joining dialogue model gate (2026-12-17, Haiku low, `scripts/rpg_joining_talk_gate.py`, `docs/measurements/rpg-joining-talk-haiku-low-2026-12-17.json`): 10 conversations, 20 joins, all answered (19 shown, one fallback); 19 ALSO lines written and passed, 4 of them the bare word "alone", now no line (`dialogue._also_split`). Open: two starter-town joins of Bran drifted to the quarry lights instead of the conversation's topic; Aurelia's other speakers recite the Guild ledgers' line even in small talk; the dialogue prompt's "ALSO: alone" wording (a nit).
- **Family** (`design/family.md`, seventh draft; branch `rpg-family`, worktree `omnix-family`; document version 51, after politics' 50). Built 2026-12-17 on Claude's recommendations for Q-377 to Q-407 and Q-431, all accepted by the owner the same day. Steps 1 and 2 as planned: kinship (`foundation/state/kinship.py`), the `family` section and its upgrade, tie readers (`kin_of`, `kin_history_of`, `lineage_of`), ages and bands, the one-partner invariant in the reducer (`PARTNER_WRITES`), children's safety (`HARMS` refused in the reducer, the classification gate, minors in `direction.protected()`, fold-ins, the claim check, resolution), word passing, news and grief, feuds (the road avenger), estates. Steps 3 to 7, a first slice: the `kin` mechanic (wed, end a marriage, home, keep home, a child asked for, adopt, foster; intent prompt 28), a spouse's request, births on the due day, care's state machine, milestones, household expenses, a home lost; the Family and Family pace settings; the hero's own kin at launch (`HeroKinMade`, from the new game's `hero_family`); a `kin` heir by `lineage_of`'s order, minors passed; the person card's kin. Agent code review: round 1 NOT SATISFIED (nine findings, fixed in `f46d23a974`), round 2 SATISFIED. Unit, registration and published-world golden run (golden: version 51, an empty section, `word_passed` filling). The deferred slices built the same day: family scenes and the narrator's brief, the feast, paid carers and wages, strain, in-laws, absence, naming, a child's temper, apprenticeship, a blood price, talking a spouse round; crime's private bounty (`private:<avenger>`); the wizard's family step; politics' regent for a minor heir (`OfficeFilled.regent`), matches through the `marriage` move (`MatchMade`, `MatchDeclined`) and relation causes (`RelationCaused`, Q-431); a dead holder's line inheriting a `kin` office (found while building it: the line was read only from `last_holder`); the editor's and the Forge's kin with the bundle's kin checks; the family card and its acts on the World panel. Agent review round 3 (the last of three): NOT SATISFIED, six findings fixed in the next commit (a minor heir with no regent left alone and so able to be captured in war, now a regency; a feud's `rival` cause left behind; a private bounty withdrawn by another feud, and a dead avenger's reserve now returned into their estate; the card naming an untold feud; the wizard's step-parent bond; a travelling or minor carer counted). Then the last two deferred slices: a dead seller's stall kept for a child heir (`StallKept`, run by the guardian or the grown kin at home, its takings the child's, closed with no such adult), and the model's family proposed from the hero's background (the wizard's "Suggest from my background", checked by `hero_kin` and the reducer's partner check). The same reviewer then verified round 3's fixes and these two slices (not a fourth full round): SATISFIED, with three low findings fixed after (a proposal of wed parents and a step-parent refused; a kept stall stands while its runner lives, the child's account always opened; a child waiting for a regent keeps the line's predecessor, `heir_waits`). The rest of the `kin` slot checked 2026-12-17 (Haiku low, `resources/benchmarks/rpg/kin_set/`, a scene with a wed partner): 8/19 on prompt 28, 14/19 on prompt 29, which shows the reader the hero's close kin (`HERO`); still missed: "will you marry me?" and "keep our home" read as talk, adopt and foster with no child present answered with a question, naming a child read as talk. Open (the playthrough suite passed 2026-12-17; the `kin` home intent checked 8/8): those kin misses, and the model gates of the Forge's people prompt (its new kin fields), the family-scene brief and the hero's family proposal; in-laws' own asks.
- **News and reputation** (`design/news-and-reputation.md`, tenth draft; merged to main 2026-12-17; document version 53, after ambient talk's 52). At the merge, ambient talk's overheard news reads word (the word read back by id, its people the topic's subjects) and family's news to kin, and the law's notice, reach a place in no settlement by the path to that place (`word.travel.days_to`); review of the merge: round 1 NOT SATISFIED (fixed). Built after the merge: the reputation line on the place's card, family's weddings and births as word, and section 12's authoring (a world's words for word as a play section, a beat's `reach` and `told_to` in the bundle and the editor, the three bundles' words, Aurelia re-exported); then the editor's Word page, World Forge drafting the era's words (`rules/word/kit.py`), and the hero's reputation in ambient talk's `the_hero` topic. Built 2026-12-17; Q-408 to Q-430 decided the same day on the recommendations (Q-418, challengers, as "build now"). Steps 1 to 5: word as one record per event made by one maker (`rules/word/records.py`), transmissions whose arrivals over open routes are worked out once and stored (`travel.py`: water and air routes carry word, permits never stop it, no word through a siege, the era's means of word), rumours moved into it (`rules/rumours.py` a reader; the upgrade moves `active_rumors`), crime's notice stored per case (`law.notice_for`, `notice_days`; `word_days` gone) and `report_due` as crime's one predicate; the hero's deeds as word, the consequence step before the talk, with presence captured before the world's tick (`deeds.py`), every deed a word (a record where only the party saw it), offences held on crime's answer; telling by band with two-pass naming (`telling.py`); reputation as a reading with fading, traits judged by leanings, lies exposed on the world's evidence, the willingness term and `recognizes` (`reputation.py`); the hero's claim, boast, denial, tales, carrying word and a crier as the `word` mechanic (`tales.py`, a new intent family); politics' and war's news as word from its close, with a ruler's messengers (`world.py`); the tick's parts (`day.py`). The one road check moved to `rules/ways.py` (rules may not import `world/`). Model gates run 2026-12-17 on Haiku low (`scripts/rpg_word_intent_gate.py`, set `resources/benchmarks/rpg/word_set/`, `docs/measurements/rpg-word-intent-haiku-low-2026-12-17.json`): intent 12/12 by family, the 8 `word` lines each with the right telling and word, no false stateful reading; hearsay told as talk by both people asked, never as seen, though vague (neither named the wolf). Nothing of the plan stays open; the full playthrough suite passed 2026-12-17 (see ambient talk).
- **Belief and culture** (`design/belief-and-culture.md`, eighth draft; branch `rpg-belief`, worktree `omnix-belief`; document version 56, after the living world's 55). Built 2026-12-18 in seven steps on Claude's recommendation for every open question (Q-464 to Q-484, Q-514 to Q-526, Q-540 to Q-551, still the owner's to confirm): creeds and cultures as world data and who believes (derived, never stored), judging by tenets and taboos, the hero's creed and acts of faith (the `rite` mechanic), observance days, rest days, festivals and customs (funerals), sacred law, sanctuary and anathema, authoring (the `belief` play section, the editor's Belief page, the Forge's cultures and "Creeds and Beliefs" stages, the three bundles' creeds and cultures, Aurelia re-exported) and politics' schism. Deviations are in the plan's section 23. Three rounds of agent review followed, and each round's findings were fixed (section 23); a closing check of round 3's fixes returned SATISFIED. Owed: intent on v31, `rpg.lives_name` v2, the Forge's two nodes on a real model, the full suites and playthroughs (the owner's); the bundles' creeds await the owner's review (Q-483).
- **Combat: edge, action points, reactions, sustained abilities, ammunition** (`design/edge-reactions-and-sustain.md`, `design/action-points.md`, `design/ammunition.md`; Q-619 to Q-665 decided 2026-12-18). **Built 2026-12-19** in one order (action-points.md, section 10). One d20 serves every rule, with advantage and disadvantage. A fighter's turn is 8 to 12 points by dexterity, 14 at most with gear, an implant or a drug; every weapon, use and ability has its price, and a blow does its price's share. On the grid leaving a foe's reach draws a blow, and foes walk the squares. One ability can be held at a time, one readied. Shots are counted, bought by the bundle, gathered after a won fight; pistols and rifles are reloaded; thrown weapons and bombs are thrown. `rules-coverage.md` says for each rule whether the code keeps it. Document version 60. What the simulation changed: a knife costs 2, a pistol reloads for 3, bombs and potions need no limit a turn. Three agent reviews (the third SATISFIED). A step undone now puts the hero back on the map. **Open:** what a polearm at two squares is worth isn't measured; the latency gate is owed; gates' state is in the roadmap's status log.
- **Undertakings, social life and NPC lives** (`design/undertakings.md`, `design/social-life.md`, `design/npc-lives.md`;
  Q-677 to Q-716 decided; built on branch `rpg-lives`, on `main` since 2026-12-21; document version
  67). Undertakings step 1, built: the world's people have real days (Q-707: every shipped person sleeps, works and has
  free hours, each step marked), one reading of their work (`rules/occupation.py`: `work_of`, `role_of`, free hours,
  the `jobs` part written by `WorkChanged`), troubles from ordinary life (Q-693), bents for people nobody has met
  (Q-695), the choice at each day's turn-over under the new setting *What people are up to* (Standard), steps planned
  in someone's free hours and held as reservations `whereabouts` reads, meeting places, pots in the coin book, and
  `venture`: a stall of one's own the market's day runs, opened when its sum is raised and closed when it can't pay.
  The hero hears of a new stall as word. A turn's report carries none of it, tells the world's time once and where
  people went only around the hero; `/spatial-state` names only who is where the hero is. Step 2, built (document
  version 63): people break the law. One context for every act, the hero's crimes unchanged; who knows whom by name or
  face (`rules/acquaintance.py`); a market chest at a market with stalls; `burgle` (a box in reach, a partner, a look,
  a tool, a night window the world tick settles at its minute, put off when the hero is there, a member is away or a
  quest needs them); other people's acts in `law.others` with their own count; the watch's one piece a day, the
  cells, a run to a hideout, the board and bringing them in (`PersonDelivered` with `act_id` and `until`); word with no
  name until a charge; the setting *Crime among the world's people* (on). Left for later steps: `told` evidence and
  the hero's stake paid back (step 4). Step 3, built (document version 64): how the hero finds out. Six facts kept
  apart (`undertakings.known`), heard, confirmed or contradicted; two of a plan's people overheard wherever chatter is,
  one fact at a time, or seen lowering their voices; *Listen closer*, a turn, from a thread or from chatter's cue;
  signs from steps the hero was there for; the Journal's card under *What people are up to*. Open: the playthrough
  suite is the owner's to run. The talk-lines gate for the new kind (Haiku low, 2026-12-20): 9 of 10 plans written (5 at the first call), 4 of 6 tempted plans written and the other two refused for an added number or time; `docs/measurements/rpg-talk-lines-undertaking-2026-12-20.json`.
  Step 4, built (document version 64, the new row parts written only by changes): taking part. The hero's part
  (`HeroPartChanged`: asked, in, helping, against, informer, turned, excluded) and thirteen moves on the card and in
  words (`rules/undertakings/moves.py`, the intent family `undertaking`; prompt 34 unchanged): ask in, help a step,
  spoil one, advise, ask about it, warn the one it falls on, inform the watch (the watch waits at the told place and
  time, and an act caught waiting carries `told` evidence), turn a member, answer the need, threaten, leave, answer a
  doubt. Doubts (`rules/undertakings/doubts.py`): what members notice is raised with a weight, passed on when two meet
  awake, and acted on a level at a time with a day between (the rule of warning, kept by the reducer): asked, a false
  day told, the hero left out, the plan called off. A burglary warned, waited for or spoiled fails with its cause; one
  robbed first comes up empty. A venture pays its stake back before its share-out. Intent gate on the new set
  (`resources/benchmarks/rpg/undertaking_set/`, Haiku low): 16 of 18 on family and target; two asks to join were read
  as clarify. Open: `take_over` waits for social life's ties, `be_there` is step 5's, informing a rival or a broker
  later; the set has no warn line (the one it falls on is never in the square).
  Step 5, built: the day itself (`rules/undertakings/played.py`). A window with the hero in it, or lying in wait,
  opens at its start and is played: *do it now* at the hero's turn, else at the end; in it and away, the others wait
  to the end, the absence is a doubt, and a careful leader calls it off. Lying in wait the hero can stop them (they
  hold it against the hero). The hero's share, or the whole bag. A wait, a sleep and time away stop at the time the
  hero believes (`expected_at`). `accomplice`, the hero's own offence for helping knowingly, cleared by telling the
  watch first (Q-717, open: telling after the act doesn't clear it, as recommended). `revenge`: a wrong against the
  hero answered by word that they broke faith, only on a day after word reached the hero that someone was asking about
  them. Not built: a beating, a member taken by the watch naming the hero, the journey's "won't be back in time", a
  wayside detour counted as time on the road. Intent gate on the undertaking set (Haiku low, 23 items): family 19,
  target 20; the five step 5 items 3 of 5 ("we go in now, together" read as a party order; a look read as explore,
  no plan move). The full held-out corpus wasn't rerun (owner, 2026-12-20: targeted tests per stage; agent reviews
  once all stages are built). Step 5's agent review passed in three rounds (`59ecba55ec`, `6c5ab2925c`).
  Step 6, work and debts, built: `raise_coin`, `employment`, `collect`, `learn`, `help` and `make_peace`, a talk both
  keep and a decision by both characters (`kinds/talk.py`); `collect` reads another's debt that names its leader and
  `help` a friend's or kin's need. Not built: `out_of_work` as a trouble, a debt paid in part, peace made over an old
  coolness with no quarrel, coin to a creditor who keeps a stall. Gates: `test_undertakings_ordinary.py` with the
  undertakings, social, occupation, owners and reducer files, the golden unchanged, lint, ruff.
  Step 6, finding out, built: `search` (kin far away miss someone held in the cells, and ask who saw them taken and
  the watch) and `investigate` (a wrong with no known doer: whom the watch would ask; a named doer known, the pieces
  given to the case). Gates: `test_undertakings_finding_out.py` and the undertakings files, the golden unchanged.
  Step 6, more crime, built: `sabotage` (a wronger's place spoiled) and `blackmail` (paid, refused, or reported as a
  threat); `rob` (a caravan on a road through their region, the economy's `CaravanRobbed`; Q-735 open: no case on the
  road); people's own goods (document version 67, the `homes` part): a theft carries off a stall's stock, a sabotage
  spoils it, and `fence` sells what was carried off at a third to the town's richest stall. `smuggle` carries
  goods a person holds past a customs post into another region and sells them at full price there, or loses them
  (Q-736, open: a good banned there goes to a dealer, one whose work is outside the law, at a fence's share). Q-718
  to Q-722 open, all built as recommended.
  Step 6, lives that change (`design/lives-that-change.md`, Q-723 to Q-730 open), built on the recommendations:
  `courtship` (two talks for a pair World lives chose, warmer or hurt, cold kin mind); `organize` (three with one
  grievance press their polity, politics' `OthersPetitioned`); `relocate` (a move to kin or a friend elsewhere,
  `HomeMoved` in the `homes` part, read by where people belong, their days, the market's households and their
  creed's service; a counter keeper leaves by handing the counter to one of their household); organize's crowd of five
  is noticed as word. Gates for the step 6 groups: their focused files
  (`test_undertakings_organize.py`, `_rob.py`, `_relocate.py`, `_goods.py`, smuggle included) with the undertakings, crime, version,
  owners and reducer files, the golden unchanged, lint, ruff, a 100-day probe at 11.5 s. Agent review of
  these commits (`76e5956919..b441559adb`) SATISFIED in round 2; fixes `61ccbf08d8` and the commit after it
  (`test_lives_review_goods.py`). A third review, of what followed (the smuggler's dealer, the crowd, the counter
  handover, social life's step 4; `61ccbf08d8..c5c2f5a271`), found seven things, fixed in `e6ae87c4be`: the heir of a
  handed counter works it as a hand for the keeper, and it sells, opens and pays on the heir (`occupation.handed`,
  `keepers_at`); nobody is told their own quarrel; a private thing is never said of someone in earshot; the crowd's
  word is told at a place in its town. Two more rounds fixed what those fixes left (`ec226012d0`, `04e846dac1`): the
  heir's row is marked by the handover, so neither an earlier hand nor the keeper's second move takes the counter; the
  heir is not hired away; hires keep spans the jobs book takes; two at odds each at home are not kept apart, and
  keeping apart walks active settlements only. Q-737 (owner, 2026-12-21, yes): the one told an
  overheard private thing learns it too, bounded by their room, and isn't told again what they keep. The RPG bundle's budget is 640000 bytes (measured 637800 on 2026-12-25).
- **Disease and medicine** (`design/disease-and-medicine.md`, ninth draft, every question decided; built 2026-12-21 on branch
  `rpg-disease`, all six steps; document version 70). Illnesses as courses rolled once and read from the clock; lasting
  injuries and wounds that turn; the `treat` act (dress, set, nurse, dose, look over), supplies at the medicine stalls
  and healers for a fee; gravely ill, only the way to help stays open, and a wait or a journey stops where a grave stage
  begins; outbreaks in a settlement with named people laid up, carried by the hero and by caravans, and the gates shut by
  councils; illnesses in worlds, the editor and the World Forge; the play screen's lines. Gates run: the focused files
  (`test_health_*.py`, `test_chatter_sickness.py`, `test_illness_forge.py`), the published-world golden, one playthrough
  file (`test_health.py`), web tests and build. Owed: the full suites, the model gates (intent, narrator, chatter, World
  Forge), the bands of the plan's section 12 other than the hero's level (measured, inside its band), the owner's review of the shipped worlds' illnesses.
- **NPC lives** (`design/npc-lives.md`, sixth draft, Q-708 to Q-716 decided; branch `rpg-lives`, on `main` since 2026-12-21; document
  version 66, 67 for undertakings' homes). Step 1, built: what people want from life (`rules/aspirations/`): an author's mark or their nature,
  trades and how well, the dialogue topic "what they want from life" with code deciding whether they tell,
  `goals_told` for every reader of goals, the "now" line in dialogue, three report trims, the setting People's
  ambitions. Step 2, built: getting there: lessons held in people's days and counted (thirty days make one able),
  the next thing still missing taken up as an undertaking by those with no trouble to answer, the limits by person
  and town, whom a town can't lose, reaching a wish or leaving it unfulfilled. Step 3, built: changing direction:
  failing twice or with nothing left, neighbours, what happened to someone (the cells, a death, a falling-out, an
  unmended quarrel), a master's cost, the hero's word as two dialogue topics. Step 4, built: coming back: a
  settlement left is kept, and after 14 days away the hero sees up to three things that changed among people met
  there; *Since you met* on the person's entry, shown on the web since social life's step 4. Step 5, two later aspirations built:
  `be_forgiven` (amends through `make_peace`) and `mastery` (60 more days with a master); Q-731 to Q-734 open; the
  rest wait for their owners. The agent review of the branch (social life, work and debts, NPC lives, the later kinds) passed in three rounds (2026-12-21, SATISFIED): the day's meetings and settles are decided one after another on a trial fold, and every capped row makes room or isn't written. Vesper-9's people have trades and three wishes (2026-12-21, Claude's, for the owner's review; new campaigns only); the topics' intent gate 17 of 17 on Haiku. Owed: marks for Aurelia and The Market Road, if wanted.
- **Conduct and character** (`design/conduct-and-character.md`, ninth draft, Q-784 to Q-808, Q-839 to Q-841, Q-844 to
  Q-846 and Q-849 to Q-864 decided as recommended; on `main` since 2026-12-22; document version 68).
  Built 2026-12-21, every step; an agent's review satisfied in its third round. The hero's conduct: four scales (mercy,
  honesty, generosity, loyalty) moved by what was committed, seen or not, told to the player in words on the You card and at a
  tale's end, and in no prompt (`rules/conduct/`, `rules/deeds.py`); *Let them go* as a turn of its own (`spare`). Who
  noticed: each turn keeps who was there and who missed something, and talk, narration and word ask it
  (`rules/noticing.py`). Ways of a quest a world marks with a word. People changed by great events, by their own
  unanswered thefts, by the hero's example, or by a world's fact, one step at a time and rarely
  (`rules/character/`); the world file is version 5. Settings: Your character (Shown, Off) and People can
  change (Usual, Rare, Off; Off in campaigns begun before). Waiting: a god answering prayer by the hero's conduct (powers'
  step 4). Owed: the full unit and playthrough suites; the model gates (dialogue, narration, talk and small talk,
  intent with a marked way open, latency); how often people change, counted in real campaigns before the odds are
  held to be right; marked ways and character effects in a shipped world, if the owner wants them (none has any). Found on the
  way, older than this branch, and fixed 2026-12-22: opening a fight on a townsperson was never charged as an assault
  (see Crime and law).
- **Social life** (`design/social-life.md`, fourth draft, Q-699 to Q-707 decided; branch `rpg-lives`, on `main` since 2026-12-21; document version 65). Step 1, built: ties (`rules/social/ties.py`): how two people know each other and each side's warmth, a row only once something moved it, fading, caps; chatter and talk lines told a pair's manner, never why. Step 2, built: meetings planned each day and held in people's days, and what comes of being together (getting on, help, arguments and quarrels, making up). Step 3, built: private things passed from person to person, weakening on the way, and the watch led along them. Gates: focused unit tests (`test_social_ties.py`, `test_social_meetings.py`, `test_social_telling.py` and the chatter, talk, version, owners and reducer files), the characterization golden unchanged, lint, ruff. Step 4, built (2026-12-21): the robbed called on first, people at odds keeping out of each other's way (`today.away`), the hero overhearing a private thing in ambient talk (the topic `private`), and *Who they know* on the person's card with *Since you met* on the web (`test_social_what_shows.py`, `RpgWorldPanel.test.tsx`). Vesper-9 has thirteen written pairs (2026-12-21, Claude's, for the owner's review; new campaigns only). Gates on Haiku, 2026-12-21: talk lines 39 and 34 of 45 (prompt 5) and private matters 9 of 10, with one's own trouble in the first person and nobody shown speaking of themselves by name; chatter who-is-who 49 of 60, nothing withheld told, but 19 refused on the way against 10 at most. Owed: written ties for Aurelia and The Market Road, if wanted.
- **NPC chatter** (`design/npc-chatter.md`, Q-666 to Q-676 decided; built 2026-12-19, branch `rpg-npc-chatter`; document version 61, migration 0235). Two people near the hero make small talk in real time, as often as the player sets (off, or every 10 seconds to 3 minutes; 1 minute to start with), in lines at the top of "Around you", spoken aloud if the player wants. A pure planner picks who and what about (`rules/chatter.py`), one short model call that can be stopped writes it (`session/chatter.py`, `foundation/stoppable_call.py`), and a check refuses a secret, unheard news, an event of consequence, a deal and an invented name (`narration/chatter_lines.py`). It changes nothing in the campaign: no turn, no time, nothing learned; a turn stops it and never waits for it (a second advisory lock, `session/chatter_hold.py`). "Join in" is an ordinary turn whose exchange is marked, and nothing made up there is remembered, linked or heard of (`rules/dialogue/small_talk.py`; dialogue plan prompt 29). It may have a model of its own (`rpg:chatter`). The talk that matters got the same natural voice (`rpg.talk_lines` 4, Q-675). Gates, in section 15 of the note: who-is-who 48, 54 and 48 of 60; a turn's first answer 0.12 s later at the median; an idle card 20 of 20 after a stop; talk lines 30 and 34 of 35. **Not met:** of 40 cases that push the writer to tell shocking news, about 5 a run get through; none of 60 ordinary conversations told any. Open: the owner reads the 20 samples (`docs/measurements/rpg-chatter-samples-2026-12-19.md`).
- **Merged-features review (2026-12-17).** Three agent reviews of family, ambient talk and word together on main, each NOT SATISFIED; fixed: ambient talk keeps children to small talk and off every topic (Q-434, now built), keeps infants out, tries a fresh topic of any kind before a repeat (Q-435), treats a thread past its hours as over (joining and the strip), keys the hero's deeds by the deed, keeps an escorted prisoner silent, starts none on a joining turn, and counts the people a topic's words name as its subjects; family swears one feud and posts one price an avenger a day (two kin killed the same day stalled the day rule), drops an ex as keeper and the ex's own home on parting, ends the romance with a granted request, clears a dead spouse's request, keeps a lost home lost that turn, checks a birth's ties, gives two born the same day their own ids, and refuses matches and new feuds with Family Off; word keeps an upgraded rumour heard (no news again, no second charge), reads a launched town's crier from its ground (a district has one), releases a source's word from the wilds at the nearest settlement whatever its weight, tells the hero no news of their own office, makes none of a regency's turn, lets a written means switch the era's off, starts nothing from no place, offers the crier only for word the hero knows, keeps gifts to one word a recipient a day, and boasts or denies deeds only. Goldens unchanged on a fresh scratch DB. Its four open items, fixed the same day: a hero with no partner makes a place of their own their home (the one `party` reading aimed at no one, `kin: home`; intent prompt changed; the card's "Make this your home"; model check on Haiku low 8/8, all four own-home lines `kin`/`home` with no target, `resources/benchmarks/rpg/kin_home_set/`, `docs/measurements/rpg-kin-home-intent-haiku-low-2026-12-17.json`), so a single hero can adopt or foster; a spouse talked round about their house's war isn't asked again while that war lasts (`family.talked_round`, **document version 54**, `session/upgrades/empty_parts.py`); escorting a child to the law is refused by the reducer (`escort_changed` in `HARMS`; `arrest_opened` harmless, both decided by hand in the gate); the hero's family at launch refuses a step-parent beside parents still together, or a wed one beside separated parents, with the wizard's words (any other reducer refusal now `hero_family_refused:`), and the wizard no longer accepts a young child whose only other relative is a grown child. Goldens regenerated for version 54 (document hashes only) and verified on two fresh scratch DBs; one verification run between them failed on the published-world turns and passed on rerun (flaky, as before).
- **Guilds and fixers** (`design/guilds-and-fixers.md`, Q-309 to Q-323, branch `rpg-brokers` from `rpg-weather`, worktree `omnix-brokers`). All six phases built 2026-12-11 (document version 48, `session/upgrades/brokers.py`): brokers of paid work in each world's words (`rules/brokers/`; the starter town's notice board, Aurelia's guild, Vesper-9's fixer, a genre default for any world without one), membership and rivals, renown on both ladder kinds with promotions and tests, the board filled over days from the world's own troubles through one registry of opportunities (pressures, wanted people, shortages and hauls, master jobs, hireable goals from the population, authored and story jobs), taking all or nothing, reporting back, the cut and what is owed, perks (a member's discount up to 20%, entry to members' places, scouting at grade C), workers on the floor to recruit, word on the floor before a job is posted, the play screen's broker cards and the World Forge's Brokers page and lore-grounded draft. Gates: see the build lane's commit. Two agent code reviews (2026-12-11): round 1 NOT SATISFIED, fixed in 9b228d92eb (stale opportunities swept daily, previews never registered, the pressure job's reward, one hunt listed per pressure, the cut capped at the purse, a failed job counted toward expulsion, the turn path's module list); round 2 SATISFIED, two of its three small points fixed (two cuts in one turn never take more than the purse has left; the board keeps the titles of its previews instead of gathering them per card). Left as it is: a preview-only hunt can crowd out a listable one that day. The full `src/tests/rpg` run after the round 2 fixes was skipped by the owner (focused tests passed). Merged to `main` 2026-12-11 without the rerun; open: the published-world and production-turn goldens on `main` (the board now keeps its previews' titles, so their hashes may move), and Aurelia's 500-turn quests in the balance suite's pending list.
- **Travel modes** (`design/travel-modes.md`, seventh draft; branch `rpg-travel` from `rpg-weather`, worktree `omnix-travel`; document version 49, after the brokers' 48). Built on Claude's recommendations for Q-324 to Q-337, which the owner has not answered one by one. Phase 1 (1a to 1d, be8a675234 and 4ce0a7b069): the route graph with ways, one edge formula (`rules/ways.py`) and the soonest-arrival search (`travel_search.py`); rides as rows from the era's kit or the world's own, with places, sellers by kind and legacy carriers in copper; the party's means (`rules/assignment`), doors, per-member activity and shelter, the means in one structured action and on the cards; fuel, tank fuel by supply, the night ledger, feed, storage and hire extension. Phase 2 (hired passage): lines, legs, services and computed calls (`rules/lines.py`); world validation of lines in their bands; the `passage` section and its tick (`rules/passage.py`); boarding, the ride and its spans, night stops, seasonal holds, customs along the line, cabs, refunds (`session/turn/passage_ride.py`); the hold-up (a wayside shape with the line's guards) and the fellow passenger; lines' holders through the mint; lines drawn on the maps and the map's means (`GET .../travel-means/{location_id}`); authored lines in the three bundles (the Frost Haven coach, the Ember Road caravan, the Vesper autocab). Gates run: the RPG unit suite, prompts (intent prompt 26, the `trip` slot), the playthrough suite with `test_travel_modes.py` and the published-world golden on scratch PostgreSQL (hashes only: Aurelia's revision 20 and its caravan's line and holder), the web RPG suite and typecheck, lint (no new findings), ruff. Phase 3 (Q-338 to Q-342 on Claude's recommendations): the Forge's `way` and `required_access` on a place's route signature (validated against its access mode; the deterministic profile writes them), published as each forged road's ways and `requires: ["permit:<region>"]`, with a line where no one can walk or the signature names public transit (`genesis/forge/world_forge_travel.py`); permits resolved into the campaign (`rules/permits.py`), sold by a settlement's permit office (`permits:<settlement>`), a road needing one refused with its name and where it is sold, a line's passengers exempt; breakdowns of wagons and vehicles rolled for each road (the ride left broken at the spot, the party going on), the `repair` ride act at a repairer (intent prompt 27); theft of a ride left out overnight (on the road 50 per mille, in a settlement unstabled 10), taken to a settlement of its region and found again for nothing. Gates run for phase 3: the RPG unit and world suites, prompts, the playthrough suite with `test_travel_modes_phase3.py`, the published-world golden (hashes only: the kit rides' `breakdown`, an empty `permits`), lint (no new findings), ruff. Intent gate on a travel-modes set (2026-12-17, Haiku low, `resources/benchmarks/rpg/travel_set/`): 4/17 on prompt 28, 14/17 on prompt 29, which shows the held passage and the hero's rides (`HERO`) and no longer drops a targetless `move` with `trip` in `valid_readings` (every typed go-on, rejoin and give-up line had been lost); left: "Forget the coach, I'm done with it" read as a free action. Not yet: the narration model gate on a travel-modes set, the balance bands of section 19. Vesper-9 launches with no routes (RQ-2.0), so its cab is offered only once it has roads. Agent code review of phases 1 to 3 (2026-12-11): rounds 1 to 3 NOT SATISFIED, each fixed (0ed838cfc4: the permit office on the reachable side of its gates, theft and repair edges; 67851de398: the night ledger for a ride left on the way, no theft beside the party's camp, cans poured only where the ride stands, unnamed acts; 95ce8517ce: every operated ride checked again after one is left on a road, a line held by a seasonal closure on a gated road, old ledger nights cleared); round 4 SATISFIED (its nit fixed, 09a85f16fe). Then `main` merged in (weather's review rounds) and merged to `main`; on the merged branch the RPG suites, prompts, the travel playthroughs and the golden (unchanged) passed; the full playthrough suite last ran on phase 3, before the review fixes. Known limit: a world with no settlement reachable from its start without a permit sells the permit in the nearest settlement wherever it is.
- **Politics** (`design/politics.md`, eighth draft; branch `rpg-politics` from `rpg-travel-p3`, worktree `omnix-politics`; document version 50, after the brokers' 48 and travel's 49; merged to `main` with them). Built on Claude's recommendations for the open questions. Steps 1 to 3 built: authority resolution with no behaviour change, the economic contract (polity treasuries, dues escrow, obligations), and the day scheduler (the one step that changes play in every world: goals every day of a long absence, pressures on a calendar of hours, every crossed midnight turned over once). Step 4 built: the eleven kits as data (`rules/political_kits.py`), polities authored from a world's `polity` blocks and built at launch with their treasuries minted once (`rules/politics/polities.py`, `published_launch._politics`), their checks in a world's release findings, runtime polities capped and dissolving (`PolityFounded`, `PolityDissolved`), and the polity card (`rules/politics/card.py`, shown from step 10). The three bundles have polities, written by Claude for the owner's review: the Market Road's Town Council (civic); Aurelia's Meridian Crown (feudal), the Free Marches Compact (its vassal), the Glass Synod, the Ashen Remnant and the Rootbound Covenant; Vesper-9's Civic Continuity Authority (civic) over the city, Helix Meridian (its licensed vassal on Meridian Stack 77), Kestrel Dynamics and Orison Cloudworks (corporate blocs in the Authority) and the Red Knives Union (a syndicate). No law, market or customs reading changes. Step 5 built: the political day at each midnight's close (`rules/politics/day.py`): legitimacy by kind with breadth, cooldowns and daily caps (`legitimacy.py`), the agenda from the world's signals and code-made proposal selection (`issues.py`), sittings and votes by form with the ruler's one veto and the decree's seeded tie (`sitting.py`), decisions in effect the next day through `effective_laws` and relief paid as obligations; a crackdown steps its law's strictness up and sets a curfew, an offence out of doors at night (`rules/crime/curfew.py`); each governed region's stability drawn a step a tick toward politics' target by the causal runtime. The Market Road's council governs Frostpine Hollow's market too (its only one). Step 6 built: succession to vacant offices by their rule, with a regency when no one may hold one (`succession.py`); the weekly `uprising`, `coup` and `no_confidence` challenges below 25 legitimacy (`challenges.py`); settlements' weekly allegiance and secession into a runtime polity (`allegiance.py`); the Politics setting (Calm, Usual, Turbulent); and the hero's `politics` acts, petition, favour, political bribe and backing a candidate (`acts.py`), a new intent family whose model gate is owed. Step 7 built: relations and offers between polities answered by code at the receiver's sitting (tribute, vassalage, alliance, a sale of sovereignty paid then moved), embargo and lift, revocation, appeasement and weekly vassal loyalty, the `grant` move (`relations.py`); a corporation's board by largest remainder, its share-weighted votes, control, the hero's share purchase and the week's dividend (`corporate.py`). Step 8 built: war without the hero's scenes (`war.py`): declarations at the Politics setting's threshold (never when Calm), levies with upkeep, supply, morale and desertion, marches on the economy's routes at the kit's pace, battles by the sum with a seeded roll, sieges whose blockade closes the routes in the economy's route conditions, surrender to occupation (the occupier's law and watch, the sovereign's resistance), weekly risings, captives vacating their office after 14 days and ransomed, peace by score (a conquest's place ceded, tribute or an indemnity) or a white peace after 60 days. Step 9 built: the hero at war and in power (`government.py`): battle scenes, a commanded host's tactics, scouting, sallies and an opened gate at a siege, taking or standing for an office, the court, standing orders and the steward, founding a rule of their own, and word by messenger to a ruler away; runtime polities open their treasury. Step 10 built: the Forge's faction stage writes polity blocks, cleaned at publication to pass the release's checks; runtime polities named by the world's templates; the polity, court and war cards on the World panel's Politics tab; the map's sovereign colours, occupations, sieges and known forces; the editor's Polities page; proclamations and battle tellings as proposals checked by subject. The agent code review passed in three rounds (`3400e90cf1`, `fb56cf2d04`; SATISFIED): the close folds each sitting before the next and before the war's day, sieges and occupations end with their forces, a new sovereign takes the law and watch its kit names, the hero's fief and board votes, rulers announce before every sitting. The hero's backing is weighed against the other candidates by their standing with the polity (owner, 2026-12-12: "or else the game becomes too predictable"). Intent gate for the politics family (2026-12-17, Haiku low, `resources/benchmarks/rpg/politics_set/`): 13/14 on prompt 28, 12/14 on prompt 29 ("Will you raise it?" read as talk, "Who rules the Free Marches?" as clarify). Q-375 is answered 24 hours a day, not 4 (see section 11). `warned_turn` stays per turn: `still_there` asks about the hero's next turn (Q-376).
- **Weather and seasons** (`design/weather-and-seasons.md`, branch `rpg-weather` from `rpg-crime`, worktree `omnix-weather`). Built on Claude's recommendations for Q-267 to Q-282 and Q-294 to Q-298 (owner, 2026-12-11). Phase 1 built 2026-12-11 (document version 47): one continuous weather timeline per region from an anchor, memory moved once per front, checkpoints stored by the commit as a cache only, `rules/weather.here` for any minute at or after the anchor (future included), the pure environment core moved to `rules/environment/`, the duplicate weather source and the legacy n1222 panel deleted, the play screen reading the hero's region's sky. Gates: environment and weather tests, the playthrough suite and the published-world golden on scratch PostgreSQL (hashes only), lint (no new findings), ruff. Phase 2 built 2026-12-11 (no new version): Settings → Weather (Off, Mild, Normal, Harsh; a new game from its difficulty, an older campaign Off), one combining algorithm (`weather.effect`), the weather on needs, camps, roads (the road's region), foraging, water (rain caught, snow melted), who is out on the road, cover and sight (crime's night now the season's dark), protection by gear (a tent at every provisions stall) and Harsh exposure. Golden at Normal: the snowy road to Skybridge Pass takes 480 minutes, not 240, and what follows from arriving later. Balance: Aurelia level 4 after 500 turns at Normal (5 at Off); the owner left it as it is. Phase 3 built 2026-12-11 (no new version): a world's calendar (season lengths, months, week, opening day) and climates checked on import and kept at the opening, desert, coast, jungle and arctic, `controlled` places and regions, `warmth_shift`, seasonal roads in one road check (`road_open`, each road checked when it is reached), creatures' seasons and hours, and reading the sky (`rules/forecast.py`; the intent prompt's `forecast` slot). Reviewed in two agent rounds (SATISFIED). After the reviews (2026-12-11): `main` merged in (crime's last rounds, looks, painted maps; 4387d611ad); a local's word on the weather (the dialogue topic `weather`, the plan's `weather_ahead` from `forecast.told`, no roll; dialogue prompt v27); the play screen's weather hover (the snapshot's `weather_doing`: what the weather does to the hero and why, from the rules' own figures). Gates on the merged branch: the RPG unit suite, `src/tests/rpg`, the playthrough suite and the published-world golden on scratch PostgreSQL (golden unchanged), prompts, the web RPG suite, lint (no new findings), ruff, the turn path regenerated; `RPG_ENTRY_POINTS.md` gained the three picture routes `main` left out. The model gate (`resources/benchmarks/rpg/weather_set/`, Haiku low): 5 of 8 sky readings on the `forecast` slot (two bare questions asked back, one taken to a local as talk), 5 of 5 locals asked with the topic `weather`, no false forecast. Aurelia's level 4 at Normal stays as it is (owner, 2026-12-11: a better world is coming). A review round of these (2026-12-11) found the hover's road line read the hero's own sky, a stranger on the road counted as a local, and Harsh exposure went unsaid; fixed in dcc551e8f6 (`weather.road_out`, read by travel and the hover). Round 2 found the hover counted roads closed for the season and routes to nowhere; fixed in a6fa1ec151 (only the roads travel would take). Round 3: SATISFIED. Ready to merge to `main`; open: whether a weather question put to no one should read as a forecast (a new intent prompt version).
- **Crime and law** (`design/crime-and-law.md`, branch `rpg-crime`, worktree `omnix-crime`). Fixed 2026-12-22: opening a fight on a person of the world under a law is an `assault` at last (`rules/crime/acts.fight_offences` had stopped at any `encounter_id`, which every fight has), whether by a blow, a charge, a throw or an ability; a guard who saw it makes the hero wanted, and the watch stops them once the fight is over. Built on Claude's recommendations for Q-248 to Q-266, which the owner has not answered one by one. Phase 1 built 2026-12-10 (document version 46): the `law` section with the economy's record moved in; jurisdiction by watch rows with groups and cells (the starter town, Aurelia, Vesper-9, and running campaigns of them); acts, incidents and identified offences; `steal` (pockets and stalls, a Dexterity check covered by `sneak`); who notices and what they decide; arrests where a guard is present (pay, talk down, break away, fight); assault, killing, threats and smuggling through one record; hush money; reports later; memories, regard, standing and its recovery; companions' deeds; the crime run in the economy simulation. Phase 2 built 2026-12-10 (no new version): alerts and guards on foot, stops of a wanted hero, the cells with serving and escape, bribes, going quietly, confessing and paying before a guard, the `law` intent family (prompt v21). Phase 3 built 2026-12-10 (no new version; places' access derived when read): homes and shops among buildings, locks and keys, trespass through travel (asked first, or sneaking in), break-ins, strongboxes, owned floors, unseen acts discovered, padlocks on the town map, intent prompt v22. Phase 4 built 2026-12-10 (no new version): bounties posted, raised and closed with their reserve, bounty hunters on the law's roads (surrender, talk, bribe, fight), authored pardon quests, and authored wanted people taken in or claimed at a post. Phase 5 built 2026-12-10 (no new version): stolen things recognized by honest sellers where word of the theft has come, and by their owners offered them or seeing them worn. Eight agent code reviews (2026-12-10 and 11): rounds 1 to 7 NOT SATISFIED, each fixed (8561185a1a, 70f654db0e, dda455b214, 09ff446c9b, c4317badce, then rounds 6 and 7, which the owner asked for: ed0ae8635f, ab046ea8bc); round 8 SATISFIED, its small points fixed (API contract regenerated; regression tests in `test_crime_edges.py`). Turn path regenerated (123e485b54). Intent gate 2026-12-11 on the crime set (`resources/benchmarks/rpg/crime_set/`, Haiku low): `steal` 13/13, no negative read as a deed, `move`-sneak 3/4, then 4/4 on `crime-2.jsonl` with two strongbox labels corrected (`docs/measurements/rpg-intent-crime-2-haiku-low-2026-12-11.json`); the round-5 fixes were verified by an agent check of that commit alone (SATISFIED). Open: the owner's spot check of the crime set's labels; the merge to main.
- **How things look** (`docs/rpg/design/looks.md`, Q-283 to Q-293; branch `rpg-appearance` 6d4e4933c6, merged to main 2026-12-11; migration 0226): all four phases built. Looks derived on read (no document version) and drawn by the web parts kit in the bestiary, people here, the party, the fight and the pack; Q-201's job answers a look (creature portrait prompt v2, real-model check passed: Sonnet 5.5, five creatures, about 3 s each, nothing dropped); painted mode per world with campaign targets (migration 0226), the World Forge's "Met in your campaigns" and play's images route. Gates run: the RPG unit suite, the RPG web suite, the picture PostgreSQL tests, typecheck, ruff, architecture lint, prompt golden; the playthrough suite and the published-world golden rerun on the migrated scratch database. Open: the top-down token; painting a campaign target into the world (Q-291, later).
- **A picture of the player's own** (looks.md, Q-1127, 2026-12-27): the hero's portrait on their card opens a dialog with another drawing, a painting by FLUX.2 klein and an upload, kept beside the campaign as an image target (`session/hero_picture.py`; no migration). Tested with a stand-in for the model; a real painting is owed. Open: the title's cards show the chosen face, not a painted or uploaded picture.
- **Painted maps** (`docs/rpg/design/maps.md`, "Painted maps", Q-300 to Q-303; ea28c2c59a, merged to main 2026-12-11):
  in a painted world, surfaces tiled into the drawn maps' ground at all three levels and backdrops for the world and
  region maps painted from the drawn map as a guide, both painted only from the World Forge's "Painted maps". Gates
  run: test_map_paint, the picture and world image PostgreSQL tests, the RPG unit and web suites, typecheck, ruff,
  architecture lint. Open: the first real painting, which the owner runs from the World Forge (the build loaded no
  image model); whether the 85% cover and the 512-pixel tile suit real textures.
- **Party, enemies, gear and the world economy merged** (2026-12-10, branch `rpg-merge`, in that order, onto main): the campaign document is at version 45 (party 31 to 37, enemies 38 to 42, gear 43 and 44, the economy 45); migrations 0224 and 0225; intent prompt v19, game master direction v7. Integration fixes: enemies' loot makes gear instances (a creature's level, uniques once, rarity in the line), loot coin and hirelings' wages name their counterparties, the launch keeps enemies' drop definitions beside the economy's founding, a member's armour and a weapon's reach read the gear snapshot (encumbrance stays gone, Q-216). Gates on the merge: the RPG unit suite, the playthrough suite (two lane failures fixed: the romance test's line reading and its public view), the published-world golden (re-recorded), the prompt golden, lint, ruff, the economy simulation (every band), the web typecheck and RPG tests, the API contract and the turn path regenerated. Open: Aurelia's win rate (0.27 and 0.41) and EV-5's later gear are pending in test_balance (gear's 1-3 kit dagger against enemies' levelled creatures), a balance question for the owner. Model gates run 2026-12-17 on the current prompts: direction v7 allowed 9/10 done, guarded 2/2 taken up, impossible 4/4 refused, no leaks (`docs/measurements/rpg-directions-v7-haiku-low-2026-12-17.json`); the held-out intent set on prompt 29, family 0.8025, target 0.8107, false stateful 0.0079, missed stateful 0.3786 (2026-12-10 on v19: 0.82, 0.815, 0.0079, 0.3074; M2's 0.95 bar unmet as before; `docs/measurements/rpg-intent-route-haiku-low-2026-12-17-v29*.json`, the Vesper-9 third rerun once the harness was back on the docks). Missed state changes are mostly correct readings that the rules then refused (attacks, rests) and practice lines with the renamed skills read as clarify.
- **New game and World Forge caught up with the systems built since** (2026-12-24, on `main` 2026-12-25;
  [world-forge.md](design/world-forge.md), "The systems built since"): a hero of one's own picks one of the world's own paths; the
  blocks for polities, cultures, creeds, illnesses and games reach the model, which none did before; people, places,
  regions, things and quests carry optional choices of how they play; a generated world is published with its play
  sections drafted; the readiness report has eight more rows. Owed: one full generation on a real model (the authoring
  prompt is v3), and the full unit and playthrough suites. No document version of its own.
- **World Forge makes a world that publishes and plays** (Q-308, branch `world-forge` in worktree `omnix-forge`,
  2026-12-11; [world-forge.md](design/world-forge.md)): a classic fantasy forged on Claude Haiku 5.5 (low effort, quick
  depth, about 75 calls) published, took its atlas, tree and main story, and plays: its main story opens on its own
  quests, its items play as their gear kinds, its creatures are fought in their regions, the hero grows on its tree.
  Advisory audits keep their reports without blocking; the fixes to publication, the tree's answer, launch's quests,
  place parts' regions, import's map certification and openings prepared again are listed in the design note. The
  playthrough suite plays it (`test_forged_world.py`, from a recorded bundle). Open: a forged world's pressures stay
  lore (no dangerous roads or escalation of its own); a standard-depth run (14 creatures, 11 items, 10 people, 8
  quests) on a model; the wizard's preview (4b); Q-304 (batch size).
- Scene prose (`docs/rpg/design/scene-prose.md`, Q-148 to Q-152; branch `scene-prose`, 2026-12-09): built (11c3275736, ea3c920655, a8d9188780), code-reviewed by agent in 3 rounds (fixes 8e93350596, 051e349336; SATISFIED), focused tests green. After real play: a shortened turn reply keeps in_scene, quote spans and links (b8456956df); talk turns are told scene_so_far so gestures are not reused; set dressing allowed (Q-150), with no example props in the narrator's prompt (v10); a return during a conversation tells the person still waiting (Q-151). Q-152: the model chooses how an answer ends, for now. Before merging: the playthrough suite, the persistence upgrade tests and both goldens on the scratch database (document version 30; every talk turn's hash moves), then the model gates (before/after sample, N1 with the re-calibrated judge, EV-13, S1, F1, F3) and U1.
- Designed voices (Q-153 to Q-160): real-model check run 2026-12-10 (4.5 s to describe four; 22 s to load the
  engine and render the first voice, then 3.4–4.6 s a voice; 7 GB of GPU memory; no separate commit floor). Left: the owner listening to the
  four takes, and a first run in the app (design/designed-voices.md, "Built"). Q-161/Q-162 (making a voice again
  with directions, going back once) built 2026-12-10, not yet tried with a real model.
- F2 is over on time and statements (2026-12-22). For the time: the full garbage collections in a turn, which a process-wide
  setting at the gateway's start would move (`gc.freeze` once it is up; every subsystem's, so not decided here). For the
  statements: the features since October read and write their own rows; the budget of 20 or those reads need a decision.
- Ratchets in `resources/architecture/metrics-baseline.json` the feature work has passed (2026-12-22): contract-bypass imports
  2,904 against 929, word-list constants 167 against 116. Not raised. The files too long are split: every RPG file is under
  1,000 lines, and `check_rpg_file_lines.py` fails on one that is not.
- Rerun N1 after the eval fix; near-duplicates (35%) and the correct speaker are the gaps.
- Rerun M2 once the labels are checked (and for the lore-world reading in `46fb76145c`, not yet measured).
- EV-9's idiom set: 11 of 844 lines acted on, upper 2.3%, against ≤ 0.5%. A prompt rule for reported advice brought it
  to 3 of 844 but waits on an M2 rerun on that prompt.
- Not run, for the account's limit: the slot set, EV-3's steps, EV-12's link samples, EV-13's quote sample (the
  harnesses are built; `rpg_reading_eval.py` and `rpg_lore_voice_eval.py` have not yet read a real model's answers).
- RPG speech shares the realtime lane with live calls: a sentence may be silent during a call, and a call may be
  refused while a sentence is synthesized.
- F1: arrive p50 (6.5 s against 6 s) and a question's outcome (3.3 s against 3.0 s).
- Vesper-9's conversations copy its large bible three times a turn; the fix is one read-only view per canon
  revision (§11, F2 memo). Not done.
- RQ-9.3 documentation exists in `docs/rpg/`; RQ-9.4, the final scorecard, is not written.
- Pools from attributes (2026-12-06, uncommitted; `docs/rpg/design/progression.md`): the full playthrough suite has
  not run on it (only the two level-up playthroughs).
- Wizard (2026-12-07, `docs/rpg/design/progression.md`): point-buy sets the starting pools, on a published world's
  launch too; Archery and Survival removed (Q-60); Gender replaces free-text pronouns (Q-62); up to three starting
  items from the launched world revision's own (Q-59); an optional backstory the narrator, the characters and the
  Game Master read (Q-61, document version 23). The older new-game path's `new_game._starter_gear_labels` still reads
  gear from summary text. Model gates on the new prompts (Haiku low, 2026-12-07, `docs/measurements/*backstory*`):
  narration with a planted backstory (`rpg_narration_eval.py --backstory-probe`, 60 turns, Aurelia and Vesper-9) put
  it in every narrator and dialogue prompt and never in the intent call; it was never recited, its instruction never
  obeyed, never even drawn on (0 of 60 each); contradictions 0 of 60, speaker 50 of 51. Directions 8 of 10 allowed
  done, 0 of 4 impossible, no leak. Director Short 5 of 6 ready (4 and 6 of 6 before). Stories 8 of 15 folded against
  11 of 15 by the commit before on the same day (an A/B; Fisher p about 0.46; chapters, whose prompt did not change,
  0 and 1 of 3): no sign the one added sentence costs anything, though 15 leads cannot rule out a small effect.
- Real people (Q-131 to Q-143, 2026-12-08; `docs/rpg/design/real-people.md`): **built and committed 2026-12-09 on
  rpg-wizard-choices; agent-reviewed in five rounds (round 1: 18 findings, fixed but two left open; round 2: 6, all
  fixed; round 3: 4, all fixed; round 4: 1 and four small,
  all fixed; round 5 SATISFIED; see the plan's Status).** Every person gets a bio and a personality (five traits the rules
  read), the author's or written once for the world by the default chat model (migration 0221, folded in as
  `PersonProfiled`, document version 29). Content that costs a person something is marked (a fact's `weight`, a
  quest way's `needs`), and for it the rules decide whether they give, ask (coin, a check, buying from a trader, a
  favour item; shown on a card with Pay and Give) or refuse; the hero meets an ask on one turn (the `pay` reading, an
  aimed check, a purchase, a gift) and the person gives on the hero's next line. People no longer know the hero's
  errands unless they are part of them. Version 2 built: buying first, favours, the hero's manner (a reading slot,
  soft and sore spots, once a day, capped), how a person is right now, and a threat that goes wrong (they attack, or
  call the place's watch, who fine the hero, or end the conversation for the day; remembered). Prompts: dialogue
  plan v23 and its price retry, intent readings v12, the profile writer v2, population v2, and the game master's
  story v6, chapter v3, director v3, director chapter v2, act v2 and arc start v2 (told the marks). Vesper-9's
  content is in its bundle for owner review. Open: World Forge's editor fields, the bundled worlds' watch rows (Vesper-9
  has no guards among its people), Aurelia's and the starter town's marks, the older worlds' marks job (Q-141), the
  dice roll's warning (on the dice branch), the model gates, the narration claim ledger's asks, "busy" for anyone but
  a seller, and two questions for the owner on Tamsin (plan, Status). Found during the review and fixed: a story
  package's priced fact kept 150 copper as 1 silver 50 copper (worth 60). Gates (2026-12-09, on the final code after
  review round 5): RPG unit and prompts pass; the whole playthrough and session suites pass on a throwaway database
  (281, none failed; the suggestion-menu label test brought up to date), with Vesper's Last Call test now buying the frame (ask,
  pay, grant, the frame in the pack); the profile store's PostgreSQL tests pass; web ask-card tests pass; lint at its
  three non-RPG findings. The published-world golden was re-recorded: every document hash changes from the opening
  (document version 29, and from the first turn the journal keeps each turn's account where it happened); the turns'
  lines and outcomes are unchanged; in the prose snapshot only turn 29's internal narrative blocks (a journey to
  Starfall Grove) came back empty, as turn 28's already were, with its visible text and what the narrator was told
  unchanged (traced to the journal's new rows; stable over five runs). It came
  from a review of a live Vesper-9 run, which also found bugs still open: a dialogue turn's follow-up line (a quest
  step's revealing line, an arrival) is lost when the campaign reloads (`session/turn/narration_timing.py` rebuilds
  the turn from narrative blocks that never held it); the search line says "nothing hidden" beside a find and shows a
  raw id; travel repeats its experience line; the return recap speaks of the hero leaving and shows when it has
  nothing to tell.
- People's memory of the hero (Q-68 to Q-75, 2026-12-07, branch rpg-wizard-choices; `docs/rpg/design/memory.md`): people keep what
  the hero confided, promised, lied about, asked or did in talk (the line writer's `REMEMBERS:` line, decided by
  `rules/people_memory.py`) and what they saw (an attack, a won fight, a lock forced, a gift, a quest of theirs done),
  up to "Memories per person" (Settings, default 50); a line is told up to 5 and 2 open promises; the Here card lists
  them. Document version 24, `MemoryNoted` (92 change types), line prompt v20. Reviewed (an agent's review; its eight
  findings fixed: a won fight now read from the fight's last blow, the `REMEMBERS:` line anchored to a line of its
  own, memories judged against the hero's line, promises the line may settle, witnessing in `turn_consequences`).
  Gates run (scratch DB): RPG unit, the RPG suites, the playthrough suite (205, one empty parameter set skipped), the
  campaign transfer and upgrade tests, prompts, lint, ruff, web RPG rail and state tests, typecheck. Published-world
  golden re-recorded: all 32 document hashes moved, and each matches the old one once version 24, the empty
  `people_memory` and `memory_per_person: "50"` are taken out (no memory is noted in its play). Not yet run: the
  dialogue model gate for v20 (with v19's trade line). (2026-12-09: no harness has that name; a person's lines are
  measured by N1 and `scripts/rpg_lore_voice_eval.py`, and secrets and plans by the playthrough suite and S1.)
  The engine has no rule to heal another or to rescue, so neither is remembered yet.
- One layout (Q-63 to Q-66, 2026-12-07, committed on `rpg-wizard-choices`; `docs/rpg/design/maps.md`, "One layout"): a place drawn as an
  interior has its local grid built from the drawing, people on the same squares in both views, and the Local map
  draws the room's art under the grid. Gates run (scratch DB): RPG unit and RPG suites, the campaign transfer test,
  web RPG suites, the published-world golden re-recorded (the Wayfarers' Guild's local map is its drawn grid). Not yet looked at
  in the running app. A new campaign that opens in a drawn room is launched on its grid; an older one standing in a
  drawn place moves onto its grid at its next turn there.
- Livelier maps (owner ask, 2026-12-28; `docs/rpg/design/maps.md`, "People in a room", "Walking", "Coming and going",
  "Night and weather", "A journey"): people stand where their doings put them, walk in and out by the door and, in a
  fight, along the squares the rules counted; drawn maps have the hour's light and the hero's weather; the map card
  shows the road walked between two places. No document version: all of it is read, except that a drawn room's grid
  now keeps its furniture, so each gets one new revision at the campaign's next turn there. Not yet looked at in the
  running app (each part was, on its own, in a real browser).
- Sites' own maps (Q-67, 2026-12-07, committed on `rpg-wizard-choices`; maps.md, "Sites' own maps"): every site has its own ground under its
  district or region, drawn like an interior (most in the open, water or rock as their edge) and designed from its
  description on the first arrival; its local grid is that ground. A site the world gives a grid of its own (an
  authored map, a site's room) keeps it: "authored" is a `map_id` on the world's own place row, so a World Forge
  world's placeholder grids are drawn over, as buildings' are since Q-63. Gates (scratch DB): RPG unit, the full
  `src/tests/rpg` suite (1,274: one skipped; the published-launch test's world now names its tavern's authored map,
  since a lone place is a site and would otherwise open on a drawn ground), the docks playthrough test, the published-world
  golden (unchanged), the prompt golden (designer prompt v3), web RPG suites, typecheck, ruff and lint. Metrics:
  `rpg_contract_bypass_imports` is 961 in the working tree (949 at HEAD); none of the new pairs are this change's
  (they are the one-layout work's: `campaign_drawn_maps`, `local_map`, `campaign_transfer`, the map routes); the
  other two failing ratchets (files over 1200 lines 36, unbounded fetchall 1) fail at HEAD too. Open: the Wayfarers'
  Guild's authored objects on its drawn room are unchecked. Not yet looked at in the running app (needs a gateway
  restart). Model gates for the designer not run.
- Authored sites drawn (Q-77, 2026-12-07, committed on `rpg-wizard-choices`; maps.md, "A site's ground drawn from its authored map"): a site
  with an authored map (Aurelia's grove, ruins and pass) has its ground drawn from that map square for square, never
  designed; the map stays its local grid, the card shows everyone where the grid has them, and the play screen draws
  the ground under the grid. The turn never reads the authored grids (only the map routes do), so the golden is
  unchanged by it. Gates: the map unit tests, the grove playthrough test and the drawn-maps one (its chain now ends at
  the grove's ground), the published-launch test, web RPG suite (453), typecheck, ruff and lint. In the same run the
  RPG unit suite and the golden failed only on the parallel people's-memory work in the working tree (document
  version 24 and `memory_per_person` move every golden hash; `MemoryNoted` makes 92 change types; the line limits
  gained the `REMEMBERS:` tokens): that work re-records them. Agent review (2026-12-07, Python and web) fixed: a part
  of an authored site no longer gets a ground of its own on the turn; a site's room (EV-10, which names a map) is no
  authored map; the drawing uses the grid revision the campaign stands on and the turn's arrival rule; terrain the
  rule leaves open is read by name (no chasm or tree by default); World Forge's preview designs no authored site; one
  drawing per map request; the play screen's choice of art is asked again each turn and draws the labels; water and
  drops anywhere; no door at an arrival; tests strengthened. After the fixes: RPG unit suite 967 passed, the map
  playthroughs and atlas tests pass, the golden's documents are identical to before the fixes (it still fails only on
  document version 24), web RPG suite 455, typecheck, ruff and lint. The map work was committed apart from the
  people's-memory work, and gated on the committed tree alone (a worktree): RPG unit, prompts, the changed RPG
  playthrough and response tests and the campaign transfer test (1,003 passed), the published-world golden
  re-recorded for it (turns 12 and 13, in the Wayfarers' Guild, change their document hash: its local map is its
  drawn room; no fact changes), web RPG suite 450, typecheck, ruff and lint. Not fixed: a published world whose start names
  its map only in the scenario's grid (not on its place) opens on a drawn ground (no shipped world does);
  `web_files_over_600_lines` is 2 (`rpgUiState.ts` from another lane, `RpgWorkspace.tsx` already at HEAD).
- Wayside grounds (Q-83, Q-84, 2026-12-07, uncommitted; maps.md, "Wayside grounds"): where a journey stops partway
  (the needs lane's stop, not built yet), the hero stands on a ground of its own: the spot named by its road and how
  far along (`map_wayside.wayside_id`, the contract with that lane), its land read from the world around it, a road
  across it, designed by the AI on its first drawing (Q-83); the card, the region map's marker and the turn's local
  grid show it. Phases 1 to 4 built; phase 5 (a stop kept as a place when something happens there, Q-84) waits for
  the needs lane's document version. Gates: `test_wayside_grounds.py` (30), the map unit, playthrough and route tests
  (148), and HEAD with these files alone (a worktree): RPG unit and the published-world golden (1,000 passed, the
  golden unchanged); ruff and lint. Not looked at in the running app (nothing makes a hero stop partway yet); no
  model gate for the designer on a wayside.
- More kinds of encounter (Q-86 to Q-90, 2026-12-08, uncommitted; [encounters.md](design/encounters.md), "More kinds
  of encounter"): hostile bands that ask a toll, travellers who sell, others' fights to join or stand aside from,
  situations tried by a check, and game master specials, cast ahead for each region by the wayside call and met on
  arriving where no one lives (`rules/wayside.py`); a Settings row for each kind; strangers leave the world unless
  something notable passed. Campaign document v26, intent prompt v10. Gates: RPG unit 1,092 passed
  (wayside scenarios 37); playthrough 206 passed; characterization 13 passed, the published-world golden re-recorded
  (only its 32 document hashes changed: the new empty `wayside` section and version 26; no line, outcome or
  state field moved); ruff and lint clean. Reviewed by an agent in four rounds (eight findings, then three low,
  then one edge case, all fixed with tests; the fourth found nothing left). Not run: the model gates
  (the wayside call's cards, the intent family); not looked at in the running app; the chances per kind are a first
  guess.
- Dice on screen (Q-123 to Q-127, built 2026-12-08 on branch `rpg-dice`, merged to main 2026-12-09; [dice.md](design/dice.md), "As
  built"): the hero's rolls shown as dice, side by side in a fight; with Click to roll on, a rolling action is
  offered first and costs no turn until Roll; the story waits for the dice to land; Click to roll and Dice
  animation kept on the device. No new state. Open: a wayside road fight shows no initiative die;
  `src/test/appearance-contract.test.ts` fails on `RpgQuestLog.css` (from cad04675fe, not this change).

## Content

Aurelia is the complete world: six stepped quests with ways and tellings, an authored economy (weapons and armour at
Captain Rhea's and at Hollis Brask's forge in Valecourt; the Ashen Oathblade as the bridge quest's reward; Aether
Shards dropped by Echoes and bought back), twelve people with days and knowledge (Valecourt has its foundry master
and engine warden by day), and the phone's voice named (the Unfinished Call). Its people and items are its bundle's topics, as the editor
edits them; its author files are `lore-additions.json` (the game master's palette and maps) and `play-sections.json`
([playtest-aurelia-2026-10-26.md](playtest-aurelia-2026-10-26.md#content-added-afterwards-2026-10-29)). Orik's "one free night" for new arrivals is now given (EV-1), and Valecourt and
Cinderhold have maps (EV-8).

Vesper-9 is complete too (2026-12-23, for the owner's review; its newest build needs the code of
2026-12-23 or later, for `economy.settlements`): ten written quests (three openings, six contracts, one
person's own story), what follows from each contract days later, five city pressures each with quests
that ease it, Nell Kessick's eleven gigs, seven creatures and two wild places, who leads each creed, conduct branches and
shelter at every place. Its author files sit beside its `materialize.py`; the
[bundle's README](../../resources/examples/rpg/world-bundles/vesper-9-city-of-borrowed-minds/README.md) lists them.

Every world's maps are drawn in code at four levels, world to room (2026-12-05, committed d11f6dec3a; [maps.md](design/maps.md), §7 Q-15): from the world's adopted atlas when its author has one (the world editor's Map page reads it from the lore with the World Forge's model), else from a plan read from its lore; World Forge reads a new world's atlas in its own launch step (`maps`). Three reviews' findings are fixed (roadmap §11). A city world (Vesper-9) is drawn in its own style with each venue's own map under its district, from lore read in the shape the app publishes. Open: a coast region's own map draws no sea; a world-map region name can sit near a town. A described building's inside is designed from its description by the model (§7 Q-16, uncommitted) the first time it is drawn, stored for the world or the campaign, its new pieces drawn in the art style's materials; until it is ready the role's plan stands in. A player may have a designed inside redesigned for their campaign alone, with an optional note, and undo it once (owner 2026-12-05). World Forge's Map page previews each building's design (opening one designs it), and its author may redesign it for the world's campaigns (a player's own redesign still stands in their campaign). The room the hero is in shows the people present, each moving about a spot of their own from turn to turn, and the hero beside the one they talk to (owner ask 2026-12-06, a read-time projection: nothing stored; maps.md "People in a room"); open: people do not yet walk with a purpose.

The game master's own stories and a quest log the player manages (2026-12-06, `80733a77a4`;
[dynamic-quests.md](design/dynamic-quests.md), §7 Q-17 to Q-23). The log is searchable and filtered by status; a
quest is set aside, taken up again, abandoned (its giver thinks less of the hero) or archived, each by a card. Steps
may ask for a thing given to someone, a fact holding, or someone's regard. A promise of help on someone's goal, or a
shared piece of knowledge its author marked as a story hook, notes a lead; a job asks the default model for a short
story as a package (cast, places, things, a hidden truth one person keeps, stages with several ways, an opposition with
its own goals, endings with effects, up to four chapters), checked all or nothing and kept in the campaign that made it.
It is offered when its giver is with the hero; the player sees only its stages done and the current one's ways, never
its truth before its reveal. A world's author may switch the stories off (How It Plays). Measured with the live model
(2026-12-06, Haiku at low effort, `scripts/rpg_story_eval.py`,
[rpg-story-quests-2026-12-06.json](../measurements/rpg-story-quests-2026-12-06.json)): the reading's `pledge` is right
on 30 of 30 typed lines (promises, near-misses, questions, refusals; precision and recall 1.0, lower bound 0.80). As
committed, no story folded (0 of 6: the prompt named the package's fields but not their shapes); with prompt v2 (a
typed example) and four checker fixes (roads between two new places, a step past midnight, a check made on a place, an
id written without its prefix or a key written as an id), 9 of 10 fold, a story call takes 39 s (median; 51 s most, the
limit is 60 s), and no prompt held a secret nor any player view a truth. 2 of 3 next chapters fold. The judge (the
same model) scores the folded stories 3.78 on stakes, 3.67 on choice and 3.78 on surprise, under the 4 the gate asks:
the ways of a stage tend to reach the same outcome. Then (owner, same day): Vesper-9's bundle gained each person's
routine (their lore's goal) and knowledge (what they say openly, and the trouble they are in now as a hook; no hidden
truth), so leads start there; a quest still on offer no longer protects its giver from a lead (`protected(...,
offers=False)`; the game master still may not move them). Three quality passes on 15 leads (10 Aurelia, 5 Vesper-9)
reworded the prompt (stakes the hero shares, ways that cost differently and set their own facts, endings that read
them, a truth that turns the premise, defeat only of creatures) and taught the checker three readings (a check written
as its kind or named by its skill, a move written without its name): quality settles at 3.8 to 4.0 a score (3.82, 4.0,
3.73 on the last whole pass), 11 of 15 fold, 2 of 3 chapters. Under 4 still: the judge gives most stories 4 and almost
never 5, so a mean of 4 asks that none draw a 3. A story call now takes 57 s median (90 s at most), so its limit is
120 s (it is a job after the turn; no one waits on it). A fourth pass was cut short (8 of 11 folded, not judged) when
Docker Desktop ran out of memory. Not run: the intent and narration benchmarks.

## Proposed, not decided

Raised in review on 2026-10-26; none is a work package yet.

- **A shared rules core.** Built 2026-12-10 as step C of the party plan (`design/party.md`), on branch `rpg-party`:
  `rules/rolls.py` holds the modifier formula, the d20, a body's penalties and each roll's named terms, which the
  dice show; Q-185 is applied (a load on the body's checks, armour on sneaking, `check_penalty` no longer written).
  Combat depth (morale, foes that choose, distance) is planned as the party plan's step D (`design/combat.md`).
  The party's rules moved to `rules/party/` (step 0). Step 1 (joining for real, document version 31) is built on the
  same branch: asking someone to join is an ask through their disposition (refusals with a reason, terms on the
  card, a wage for the greedy), hirelings are paid at each day's start and leave after a second unpaid day, story
  recruits come with a quest's `joins` and go when it ends, and a member who leaves goes home. Liora Fen's profile
  is set in Aurelia's bundle for owner review. Open: a world's authored profile reaches the narrator's context with
  its temperament numbers (the lore context renders the character row whole), which predates the branch; once an
  author sets `leanings`, they would reach it by name too, which the plan forbids (to close in step 2's narration
  part). Step 2's first part (the bond, document version 32) is built on the branch: a member's trust read in tiers
  (shown in words, never the number), deeds the members saw judged by their leanings (`rules/party/deeds.py`, a
  consequence step after witnessing), the turn's +6 / −10 cap, a warning before leaving, the breaking deed, the
  hireling's offer to stay unpaid, the trust history on the relation row, and leanings on profiles (the profile
  writer, prompt version 3), with `profile_extension` asking an older or authored profile for its leanings alone
  (migration 0224). The turn's one reaction is committed (`PartyReacted`) and told as an outcome line; the narrator
  phrases it as the reacting member's marked quote, and the other members may be described but never quoted (the
  validator refuses it). Deferred: the talk turn's `MEMBER:` field (the line is written before the deeds are judged),
  and keeping authored profiles out of the lore context (step 7). Finishing a beaten person (Q-182) is built: after
  a fight won, an attack naming someone who yielded kills them (seen, remembered, judged by members, answered by a
  watch on duty); otherwise the next turn lets them go. Step 2 is complete. Step 3's first part (document version 33) is built: members can be told
  to wait where the hero is and asked back there, the party's size is a setting (2 to 5, default 3), a lowered size
  or a launch past it leaves the last to join waiting, and a waiting member rests daily and minds it after a week.
  Part two: members help on checks their calling fits (+1, +2 for two, at least at ease), one scouting adds to
  searches, "guard Ines" names a ward, and a foe named in a fight is struck the next turn (intent prompt version 13,
  model gate to run). Part three: members have their calling's health, fall unconscious at 0 and come round after
  the fight (wounded, or battered after a loss), and heal at a full rest.
  Part four: members get hungry, thirsty and tired with the hero, eat from the pack, and suffer at their worst.
  Part five completes step 3: a camp in the wild may be come upon at night (a new camp encounters setting), where a
  member on watch decides whether the party is ready or caught asleep, and a scout may spot what waits on the road
  so the hero can go on, go around or wait (intent prompt version 14; model gate to run).
  Step 4, part one: members level with the hero, one behind, and grow in health and aim (document version 34).
  Part two: a companion path, a pick at levels 3, 5, 7 and 9 (aim, health or a check they help on), chosen on
  their card or left to them by their leanings. Part three: the hero hands members a weapon, armour or trinket,
  which stays the hero's and comes back when taken back or when they leave; the fight reads their armour.
  Part four completes step 4: a party balance simulation (no database) holds a grown party's level-matched fight
  at 3 rounds or more; it shows foes strike only the hero, which step D (combat depth) is to change.
  Step D, part 1: foes choose whom to strike by their tactics each turn, members act by their role, and one
  guard rule serves both sides (`rules/combat/tactics.py`). Support waits for heals on the companion path.
  Part 2: foes test their nerve when hurt, when their leader falls or half their side is out; people surrender
  and creatures flee or are cornered (`rules/combat/nerve.py`).
  Part 3: distance. Foes stand beside the members they engage; a sword reaches only a foe beside the hero (refused
  without a turn otherwise); the hero can close in, charge or fall back; a shot while engaged is −2; a scouted party
  starts clear; archers shoot (`rules/combat/distance.py`, document version 35, intent prompt version 15, model gate
  to run). Part 4: the balance simulation runs the foe by mixed tactics and reports blows at the main target, members
  brought down, surrenders and flights. **Open question for the owner:** a lone foe keeps striking the one beside it
  (60-81% of its blows), so the plan's gate "no single member takes most of the blows" holds for no make-up; the
  simulation's test holds the measured spread as a ratchet until the owner says whether the gate is for bands only,
  or lone foes should spread their blows. The support comparison waits for heal picks on the companion path.
  Step 5 (voice, document version 36): pair regard between members and "Her or me" (three cards; a rest
  unanswered refuses), interjections (one member speaks a turn, by fixed triggers), and banter at a rest or a
  journey's end (a new "Companion talk" setting), carried by the narration call rather than a separate one. Not
  built: the talk turn's `MEMBER:` field (the line is written before the deeds are judged) and story-decision
  interjections. Intent prompt version 16 (model gate to run).
  Step 6 (personal stories, no new document version): at `friend` a member's own story opens, the author's
  `personal_story` first, else written by the story job from their public profile (where the author left stories
  on); it counts toward no story limit, its steps and end raise the bond, and its ending may leave them behind
  (`their_story`). The arc writer is told the open one. Model gate for a written personal story to run.
  Step 7 part 1: "Companions can die", a setting off by default and locked on in hardcore; where on, a seeded
  `mortal_wound` d10 for each member down at a fight's end (a win kills 1 in 5, a flight or a loss 1 in 2), shown as
  a die; a death leaves the party and the world (`CompanionDied`), witnesses remember it, and their story closes.
  Step 8 part a (romance's ground, document version 37): a Romance setting (on by default), profiles' `romance`
  (open, closed, taken) and `exclusive`, from the author, the profile writer or the extension job (prompts
  `rpg.worlds_person_profile.system` v4, `..._extension.system` v2; World Forge fields); flirting with someone closed
  or taken lands as a sore spot; affection (0 to 100) on the relation row, moved by flirts, talk at `friend`, fights
  won together, gifts, half of a seen deed's bond move and their own story, each under its cap and +8 a day
  (`rules/party/romance.py`). Part b: the stages, the hero's ask and parting (the party reading's `romance` slot,
  intent prompt v17), endings by affection or a breaking deed, heartbreak leaving. Part c: the camp scene before
  banter (`together` comes only with it), jealousy by witnessing, the card's romance line, and the stage told to the
  line writer (dialogue prompt v26) and the narrator. Open: a claim check for a narrated stage, vow or break; the
  romance playthrough scenario (`test_romance.py`) and the full PG gate are not yet run on this step. Model gates to run: the profile writer's romance answers, the intent reading of an ask or a parting.
- **Enemies.** Planned on 2026-12-10 (`design/enemies.md`, agent-reviewed in 5 rounds, satisfied). Built
  2026-12-10 on branch `rpg-enemies` (worktree `omnix-enemies`, off `rpg-party`), steps 1 to 8, document versions
  38 to 42 (after the party's 31 to 37: `rpg-party` merged into `rpg-enemies` on 2026-12-10):
  - habitats, and the hunt;
  - site kinds and endings;
  - kinds, levels and danger bands;
  - ranks, champions and the encounter's experience;
  - loot, bosses, masters and the Bestiary page;
  - creature types the game master designs, region top-ups, masters with their lairs, and portraits (migration
    0225);
  - World Forge's closed-list threats;
  - groups, composed but switched off until combat depth step D (Q-190).

  Q-194 and Q-195 were taken as recommended (campaign only; the default chat model, and Sonnet 5.5 for portraits).
  Q-196 to Q-198, Q-202 and Q-203 are open. The world drafts wait on the owner (below).
- **Enemies' world drafts** (Q-248 to Q-251; [enemies-world-drafts.md](design/enemies-world-drafts.md)): new creatures
  for the three worlds: 9 for the Market Road, 9 for Aurelia, 7 for Vesper-9. Also the north's band, the Ashen East's
  master and Vesper-9's bands. Vesper-9's seven went into its bundle on 2026-12-22, when the owner asked for all that
  world still lacked; the other two worlds' wait for the owner's approval.
- **A shared rules core.** Planned on 2026-12-10 as step C of the party plan (`design/party.md`). Since needs.md,
  checks and fights read the same attribute modifier and fatigue (`survival`), so the old example (a weak hero
  penalized on a check but not on an attack) no longer holds. What still differs is Q-185: encumbrance counts against
  attacks only, armour's stealth penalty is never read, and `check_penalty` is never read. Combat depth (morale, foes
  that choose, distance) is planned as the party plan's step D (`design/combat.md`). Also: party and quests have no
  rule module of their own
  (`rules/player/requests.py` holds both).
- **Enemies.** Planned on 2026-12-10 (`design/enemies.md`, seventh draft, agent-reviewed in 5 rounds, satisfied): creatures live
  where their habitats say (terrains and site kinds) and are met as often as their weight says, never pulled from
  another habitat; site kinds and endings; level ranges and regions' danger bands; ranks that change behaviour;
  bosses and region masters; loot types; creature types the game master designs in words, with code's numbers; larger
  bestiaries, Vesper-9's included. Q-186 to Q-193, Q-199 to Q-201 and Q-204 decided; Q-194 to Q-198, Q-202 and Q-203 open. Groups wait for combat depth (party step D).
- **Gear and items.** Planned on 2026-12-10 (`design/gear-and-items.md`, sixth draft; two forwarded reviews taken; agent-reviewed against the code in 4 rounds, SATISFIED): a world's items
  carry no numbers, so gear fights by the last word of its name against the engine's 19-item catalog (an epic
  longbow or any "Longsword" fights as bare hands), rarity changes nothing, every potion heals health, and weight,
  durability and encumbrance are stored but never read. The plan: a closed list of item kinds whose numbers come
  from kind, rarity and level inside the slot budget; properties; use effects (mana, cures, timed boosts, thrown
  items, after combat's step D); tools that help checks; world definitions apart from campaign instances, whose
  snapshots keep their numbers through later tuning; comparison on the cards; the engine catalog removed (document
  versions numbered when they ship). Q-210 to Q-223 decided by the owner on 2026-12-10, every recommended answer (Q-222: numbers read from the
  level's budget band; Q-223: cloaks, rings and amulets of uncommon or better get a property). Building on branch
  `rpg-gear` (worktree `omnix-gear`; merged after the party and enemies lanes, so its document versions are
  renumbered then). Phase 1 built 2026-12-10 (document version 31 on that branch): kinds, the progression table,
  definitions and instances with snapshots and ids, uniques made once, the pure projection, both hands, selling by
  value, the engine catalog removed. Phase 2 built 2026-12-10: properties (authored, from words, picked), the bonus
  band, worn bonuses in fights and checks, `reserve` through the pools, materials, World Forge findings. Phase 3 built
  2026-12-10 (version 32): use effects at five tiers (heal, restore, boost, cure, nourish; throw refused until step D),
  nothing used up for nothing, use times by category, tools' help, the focus. Phase 4 built 2026-12-10: item cards
  (numbers now and in full, properties, use, every gain and loss against what is worn), shop listings that compare,
  the sheet's fighting totals and gear's help with checks with their sources, lines that name an item's rarity and
  properties, and a narrator claim check for gear's rarity and properties. A new hero's Iron Dagger is a 1-3 knife (was 1-5); a running campaign's keeps
  at least what it fought with. Golden re-recorded (the dagger sells for 4 silver, not 5 copper; the bare
  `iron_dagger` id is no longer grounded as a person). Code review: five agent rounds, the fifth SATISFIED
  (fixes 75583eccc7, fa2d464002, 44aa8daee8, 41d1adcd4e: uniques made once on every path, upgrade tiers weighed by
  the rows the hero reads, the claim check narrowed to "your"); the balance and fixed-bugs playthrough tests pass
  (dfb186b8f7: Aurelia's 100-turn win rate back in its band). Open: the rest of the playthrough suite, the full
  narration gate (a 120-turn pilot on Haiku low passed: no failed
  turn, no material-claim repair; `rpg-narration-gear-pilot-2026-12-10.json`), the grid's reach and
  armour caps (party step D), loot (enemies' loot step).
- **World economy.** Planned on 2026-12-10 (`design/world-economy.md`; Q-224 to Q-247 decided, agent-reviewed):
  the world's coin held in accounts and moved only by transfer, item-level stock in markets, households, wages and
  demand, prices from stock, then roads, law, livelihoods, events, credit and crime in eight phases. Building on
  branch `rpg-economy` (worktree `omnix-economy`, from `rpg-gear`). Phase 1 built 2026-12-10: each world names its
  money (`economy.currency`; Vesper-9 counts in credits), said and read in its words, lint AL022. Phase 2 built
  2026-12-10 (document version 33): the book (`simulation_state.world_economy`) with conserved coin, every
  `PurseChanged` naming its counterparty, markets derived at launch and by the upgrade, the day's making, wages,
  demand and spoiling, integer prices from stock, carrying limits with pack animals and carts to buy or hire, the
  purse's load on the play screen; the balance simulation (`scripts/rpg_economy_sim.py`) passes every band.
  Golden re-recorded: the document carries the book and market providers, and the two turns that cross a day patch
  `world_economy`; narration and outcomes unchanged.
  Phase 3 built 2026-12-10: routes between markets from the world's roads, their danger and closure read from the
  world each turn, caravans with scheduled losses, waiting and turning back, owners' will, villages feeding towns,
  goods received by route within what a market's trade pays for, a caravan set upon met on the road and saved, a
  loaded hero as a target. Golden re-recorded (document hashes only).
  Phase 4 built 2026-12-10: the world's laws over trade (`economy.laws`; a 5% market tax in towns and cities by
  default), the tax on every retail sale passed to the market's treasury, treasuries employing a watch and spending
  over their reserve on repairs and on caravans' guards, customs on caravans and on the hero entering a region,
  bans, monopolies, embargoes, and the market's licence bought with the first trade (`LicenceBought`). A fix to
  phase 2 found by the production golden: a market's stalls and animal seller stood anywhere in their settlement, so
  "buy a drink" in an inn bought a cask of the market's; they now stand at the market place (`stands`), and the
  derived drink and medicine goods are named as wares ("Cask of drink", "Crate of medicine"). Published golden
  re-recorded (document hashes only); the production-turn golden, stale on the base branch from the scene-prose
  speech marking, re-recorded as rpg-gear did (d514ec946f).
  Phase 5 built 2026-12-10: work for a market's makers and its treasury at the market's wage (`work`, 10 paid hours
  a day), gathering materials at a mine or forest (`provision` `gather`), bounties paid by the settlement's treasury
  (none offered when it can't pay), hauling contracts offered by a market's merchant for a neighbour's shortage
  (surety at the ceiling bid, kept by a contract account; fee and surety on delivery, forfeit to the seller), and
  crafting from carried goods at a rented forge, workbench, apothecary's table or hearth (`craft`; a recipe needing
  a group no market trades is refused). New changes `WorkDone`, `ContractTaken`, `ContractSettled`; intent prompt
  v13. Gates: RPG unit suite, the non-database goldens, ruff, lint, the economy simulation (new livelihood bands).
  Not yet run: the PostgreSQL-backed playthrough and goldens (Docker's engine was down) and the intent model gate.
  Phase 6 built 2026-12-10: the living economy. Seasonal goods made at a season's (gentle) share, towns' market
  days drawing their villages' surplus, fairs buying from outside, and economic events (ten kinds, from seasons,
  grave pressures, long shortages and the game master's `gm_economic_event`, one a week) with bounded effects on
  making, demand, tax, stock and borders; the Economy activity setting. The game master, story, director and
  story-thread writers hear the region's economy as facts (prompt versions bumped); shortage quests (one a region,
  two in all, a week's cooldown); caravans carry price news, told in listings with its age; the narrator's scarcity
  and plenty claims are checked against the market. New change `EconomicEventStarted`. Gates as phase 5's, and
  since then the PostgreSQL-backed playthrough (passed) and goldens: the published-world golden lost a village's
  bounty (its treasury held nothing), so a bounty falls back to a treasury nearby, then the world's for a settlement
  that levies no tax; the golden was re-recorded (document hashes only). The model gates wait for the last phase.
  Phase 7 built 2026-12-10: credit and property. Loans from the moneylenders, guild factors and priests present
  (rate by kind and trust, a quarter of their coin and five quest rewards at most, due in 28 days, interest weekly
  and exact), late steps told once each (due, notices at 7 and 14 days, collectors at 21, seizure at 28 of coin,
  goods carried and holdings), and loans the hero makes, repaid when due (`lend`). Rooms and houses rented, houses,
  stalls and workshops bought with weekly upkeep (four weeks unpaid and the council takes it). A room or house is a
  bed and storage, a workshop or hearth rent-free. A stall is a business the hero stocks that sells in the day's
  demand, pays its hand and upkeep, and reports its sales when drawn; stakes in sellers pay dividends above a
  high-water mark (`own`). New changes `LoanChanged`, `HoldingChanged`; intent prompt v14. Gates: RPG unit suite,
  the non-database goldens, ruff, lint, the economy simulation (a business scenario).
  Phase 8 built 2026-12-10: crime and class. Contraband and goods the purse can't declare ride hidden past a
  customs post (a Dexterity check against the Law setting's watch); caught, they are seized with a fine, and a
  second offence posts the faction's bounty. The watch collects bounties and debts left unpaid to a lender of the
  settlement. Fences (by role) buy contraband and stolen goods at 40% of their worth; honest sellers refuse a
  known theft. A person's class sets the coin they ask. New Settings rows Trade margins and Law. New change
  `LawRecorded`. No theft mechanic and no black-market sellers yet.
  Code review, seven agent rounds (2026-12-10), each fixed with tests: coin conservation and the book's
  counterparties, a stall's hand and upkeep owed past its coin (covered by its owner, settled at sale, four weeks
  uncovered and the council takes it), stakes' marks net of capital, borrowing, repaying and selling that ask
  rather than assume (intent prompt v15), spoken amounts ("twenty five hundred gold"), and market claims read by
  clause and only in a market's context. Known limits are listed in the plan's phase 7.
- **Travel time in play.** In route autoplay, travel is the most common action and the slowest: p50 12-14 s,
  against 6.5 s for "arrive" in the latency harness.

From the full Aurelia campaign (2026-10-29), in the order proposed. The plan, with its weaknesses, gates and the
owner's questions, is [RPG_EVOLUTION_ROADMAP_2026-10-29.md](../RPG_EVOLUTION_ROADMAP_2026-10-29.md); its section 8 logs
what landed and what of each gate is still to run. Every package is built (2026-10-30); the model-dependent gates
of all of them are not yet run. The campaign document is at version 17 (12: what the hero
knows; 13: the game master's bookkeeping; 14: goals' beats and rumours; 15: the lore layer; 16: areas and exploring;
17: gear tiers; 18, 2026-12-06: the game master's stories and the quest log's actions). Migrations 0187 to 0192 (proposals, the game master's panel, the lore review queue, the voice cast,
a campaign's own map definitions, the spoken-audio cache).

- **Consequences** (EV-1, built 2026-10-29). A decision writes facts other rules read (group standing, a person's
  whereabouts, prices, quests opened or closed, a place's line), and an ending's epilogue is told from them. The
  journal's "What has changed" tab shows them. Document version 12 adds the record of what the hero knows.
- **Combat depth and pacing** (EV-2, built 2026-10-29). Weaknesses usable in a fight, resistances, boss phases,
  no-escape finales, a boss left keeping part of its wounds, guarding another, companion orders, two starting
  abilities per calling, and the level budget table. Fight-length targets are measured, not yet held.
- **The model reads every typed line; cards are commands** (EV-9, built 2026-10-29). The command grammar is out of
  the engine (it is the scripted model's reader in tests); every typed line goes to the intent call, whose reading
  carries typed slots; no rule reads the player's words (the intent reader's own corrections do, beside the model's
  reading, each by name); every offered choice is a card. Speech takes two calls, the
  reply written beside the intent call in a conversation under way. With no model, only the cards work. Its
  model-dependent gates (idiom set, slots, M2, F1) are not yet run.
- **One narrator** (2026-12-25, on `main`, Q-1100). A turn's prose has one implementation,
  `narration/narrative_engine`; the older one is deleted, and a queued `rpg.narration` job completes as retired. World
  Forge checks authorship with the signed check only (Q-1101).
- **Each thing said once** (2026-12-25, on `main`, Q-1103 to Q-1106). A mechanic is a row in
  `rules/mechanics.py` and a resolver in `session/turn/acts/`; a change is written by one function marked `@writes`; a
  turn is gathered in one `TurnWorld`; what it led to is `STEPS` in `session/turn/consequence_steps.py`; the intent
  reader's corrections are listed in order in `session/turn/corrections/order.py`; a fight is opened with an `Opening`
  and played with a `Command`; World Forge's 26 audits share one registry. What two rule packages
  share stands below both and has a public name: 57 pairs still import each other (AL024) and no private name is used
  outside its package (AL025). A failure is raised or logged (AL026). What was built, and what
  stays as it is, is in section 11 of `docs/architecture/RPG_ARCHITECTURE_REVIEW_2026-12-25.md`.
- **Steps judged by what was meant** (EV-3, built with EV-9). The reading names the step a line answers; code accepts
  it when the speaker and the open step fit. Its held-out gate is not yet run.
- **People who act on their goals** (EV-4, built 2026-10-30). Goals hold beats the daily tick advances, seeded
  (at most three a day); their word goes about as rumours, told when asked for news, sold as paid information, or
  heard by being there. Aurelia has eleven beats; the 200-turn gate run reaches at least eight and hears each.
- **Upgrades** (EV-5, built 2026-10-30). An `upgrade` service improves carried gear a tier for materials and coin,
  inside the level's budget: Hollis with Aether Shards, Brindle a weapon; a world's own weapon is improved as the
  kind it fights as. The balance simulation's player buys, wears and improves gear: Aurelia's coin spent rises and
  its gear at 500 turns beats its gear at 100 (gear 7 to 11, win rate 0.897); the bands pass.
- **Authoring in the editor** (EV-6, built 2026-10-30). The play-section form covers beats, facts set,
  consequences (`fact_effects`), combat depth and upgrades; the entity form an item's gear and a character's home,
  aliases and group; World Forge drafts quests' steps, beats and gear for sale; the review queue has its screen.
  a collection's heading adds an entry, kept where its topic keeps them. A world installed from a bundle now carries
  its editor's changes into play when published, and its entries can be edited at all (its topics' older draft was a
  conflict); adding one needed migration 0193. Aurelia's people and items are its bundle's topics; its
  `lore-additions.json` keeps the game master's palette and the maps. The web typecheck passes. Not run: a second
  world authored only in the editor.
- **Response time** (EV-7, built 2026-10-30). A long journey is one turn, stopping where a quest's place is reached
  or the road is barred; the scene's lore is built once per scene and canon; the arrival's local map is read while
  travel resolves. F1 is rerun: two calls in turn put every narrated class past it (the F1 row).
- **Content** (EV-8, built 2026-10-30). Valecourt and Cinderhold have maps (grids without artwork yet).
- **Areas filled in as the hero approaches** (EV-10, built 2026-10-30). Regions are filled in ahead, once a campaign,
  within a budget by size (a world's `gm_guide` palette; Aurelia has one for its five regions), a capped share a
  turn; `explore` finds hidden places by a seeded check; a site's rooms, encounters and reward are built by code and
  cleared in play; each room has its own grid (stored as the campaign's map definition) and some a hazard. The timed
  autoplay gate passes: every arrival of a 200-turn run found its area filled in (3 of 3), inside its budget; fills are
  queued at launch and for every area next to the hero's, ahead of the game master's direction.
- **The game master** (EV-0, built 2026-10-30). Part 1: it directs from a job after a turn (complications, facts, quest
  offers, moves, encounters, beats, rumours), each a proposal its owning rule folds in, within daily limits and never
  taking a protected person away; its panel answers from what the hero knows, changes nothing and withholds a secret
  (its gate passes: 150 questions, none telling what the hero must not learn yet, 149 answered).
  Part 2: it invents people, places, things, creatures and quests with their play data, played from the campaign's
  lore layer and filed for the world owner's review (question 15), approved into the next publication. Its proposal
  measures, the panel's question set and the consistency check's calibration are not run.
- **Names that open their lore** (EV-12, built 2026-10-30). Names in the story, the journal and a lore entry open
  the entry in the World panel (under People or Lore, 2026-12-19), read-only; the narrator marks what it names, the links are worked out on the final
  text, and a name the hero did not know is heard of by the next turn. The target and coverage samples and N1 are
  not rerun.
- **Voices** (EV-13, built 2026-10-30). The castable list (`resources/voice_clones/casting.json`; only two voices
  castable: the library's clones of real people and other works' characters are left off), a deterministic cast kept
  outside the document, the player's choice of any voice in the library (2026-12-05, as a story's writer has; only
  for a player with `voice:clone`, so a guest chooses among the castable voices and never hears the install's private
  clones; kept while its recording is the same, never cast automatically), quotes inside narration in their speaker's voice, a play button on every
  finished line the player did not write, notices too (2026-12-05: it shows when a line is being prepared and read,
  and stops it), a Voices tab, and a Read aloud switch above the story that reads each new line (off by default), spoken by sentence from a tenant-scoped audio cache
  or streamed from the speech service as it is synthesized, on the CUDA-graph decode, through the read-aloud
  player's worklet. First audio met (2026-11-01, RTX 4090): p50 250 ms, p95 313 ms, no runaway and no wait in
  simulated playback. The speed gate found the route calling a speech route that does not exist, and live speech over
  HTTP decoding in the slow parity mode (fixed for both). Not run: the quote sample, the UI gates, and speech heard
  in a real browser.
- **The proposal record** (EV-11, built 2026-10-29, migration 0187). Work done off the turn is a typed proposal; the
  next turn folds it in at its load through the rule that owns its kind, and its commit settles it exactly once and
  records it on the turn row. A rewind drops the undone timeline's pending proposals; the re-executing replay folds
  each turn in from its turn row's recorded set. The re-executing replay test passes.
