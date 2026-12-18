# The 72 active abilities, effect by effect

The inventory behind [edge-reactions-and-sustain.md](edge-reactions-and-sustain.md) (section 4), read from the three
bundled worlds' progression trees and the rules as they stood on 2026-12-18. One row for each ability. It records what
was found, so the plan's numbers can be checked; once the plan's step 1 lands, `docs/rpg/rules-coverage.md` and its
test keep the facts current.

**Today:**

| | Abilities |
|---|---|
| Works in full | 35 |
| Partly: some effects work, or only in some places | 8 |
| Nothing: no effect is kept by any rule | 29 |
| **All** | **72** |

**What they become.** An ability is counted once for each group it has an effect in, so these overlap:

| Group | Abilities | Which of them do nothing today |
|---|---|---|
| Readied | 11 | all 11 |
| Sustained | 13 | 8. The other 5 work in part: Gatebearer, War Cry, Know Their Weakness, Adrenal Surge, Arcane Mastery |
| Hindrance | 13 | none. 12 only hinder (some also strike or heal), and War Cry is sustained too |
| Story only, at least one effect | 22 | all 22. For 10 it is all they have; 6 are also readied and 6 also sustained |

So the 29 that do nothing are 11 readied, 8 sustained and 10 with only story effects. An id is unique within its
world, not across them: `aimed_shot` is in two.

Effects are written as authored: `enemy_attack -2, 2 turns` is `modify_next_check` on that check; `target.hp -10` is
`resource_delta`. A damage amount is turned into a bonus to the blow's damage.

## Aurelia (25)

| Id | Ability | Works today | Doesn't work | Today | Becomes |
|---|---|---|---|---|---|
| `shield_rush` | Shield Rush | target.hp -12 | — | Works in full | unchanged |
| `ember_brand` | Ember Brand | target.hp -14 | — | Works in full | unchanged |
| `hold_the_gate` | Hold the Gate | enemy_attack -2, 2 turns | — | Works in full | hindrance, unchanged |
| `searing_arc` | Searing Arc | target.hp -20 | — | Works in full | unchanged |
| `pride_of_the_wall` | Pride of the Wall | self.hp +18; enemy_attack -2, 2 turns | — | Works in full | hindrance, unchanged |
| `gatebearer` | Gatebearer | target.hp -32 | melee_attack +3, 2 turns (its own blow only) | Partly | sustained (4b) |
| `aimed_shot` | Aimed Shot | ranged_attack +2; target.hp -10 | — | Works in full | unchanged |
| `trail_sense` | Trail Sense | — | reveal_clue local_tracks | Nothing | free: story only (4a) |
| `make_camp` | Make Camp | — | self.stamina +12 (outside a fight only) | Partly | stamina in a fight too (4d, if its simulation holds) |
| `waystep_blink` | Blink | — | stealth +3, 2 turns | Nothing | sustained (4b) |
| `volley` | Volley | target.hp -18 | — | Works in full | unchanged |
| `far_step` | Far Step | ranged_attack +4; target.hp -16 | — | Works in full | unchanged |
| `road_between` | The Road Between | — | check +5, 2 turns; unlock_scene_affordance | Nothing | sustained (4b); that effect marked story only (4a) |
| `mending_weave` | Mending Weave | self.hp +14 | — | Works in full | unchanged |
| `ward_weave` | Ward Weave | enemy_attack -2, 2 turns | — | Works in full | hindrance, unchanged |
| `root_memory` | Root Memory | — | reveal_clue hidden_context; reveal_clue local_tracks | Nothing | free: story only (4a) |
| `deep_mending` | Deep Mending | self.hp +20 | — | Works in full | unchanged |
| `thornwall` | Thornwall | enemy_attack -3, 2 turns; target.hp -12 | — | Works in full | hindrance, unchanged |
| `living_weave` | Living Weave | self.hp +30 | self.stamina +20 (outside a fight only) | Partly | stamina in a fight too (4d, if its simulation holds) |
| `remembered_tool` | Remembered Tool | — | check +2 | Nothing | readied (4a) |
| `earth_knowledge` | Earth Knowledge | — | reveal_clue hidden_context | Nothing | free: story only (4a) |
| `named_promise` | Named Promise | — | modify_relationship; persuade +3 | Nothing | readied (4a); that effect marked story only (4a) |
| `schematic` | Impossible Schematic | — | unlock_scene_affordance; pick_lock +3 | Nothing | readied (4a); that effect marked story only (4a) |
| `shared_resonance` | Shared Resonance | — | persuade +4, 2 turns; modify_relationship | Nothing | sustained (4b); that effect marked story only (4a) |
| `first_echo` | First Echo | — | check +5, 2 turns; reveal_clue hidden_route | Nothing | sustained (4b); that effect marked story only (4a) |

## Market Road (23)

| Id | Ability | Works today | Doesn't work | Today | Becomes |
|---|---|---|---|---|---|
| `power_strike` | Power Strike | target.hp -12 | — | Works in full | unchanged |
| `second_wind` | Second Wind | self.hp +10 | — | Works in full | unchanged |
| `cleave` | Cleave | target.hp -18 | — | Works in full | unchanged |
| `shield_wall` | Shield Wall | enemy_attack -2, 2 turns | — | Works in full | hindrance, unchanged |
| `war_cry` | War Cry | enemy_attack -3, 2 turns | melee_attack +2, 2 turns | Partly | sustained (4b); hindrance, unchanged |
| `champion` | Champion | self.hp +30; enemy_attack -3, 2 turns | — | Works in full | hindrance, unchanged |
| `aimed_shot` | Aimed Shot | ranged_attack +2; target.hp -10 | — | Works in full | unchanged |
| `backstab` | Backstab | target.hp -14 | — | Works in full | unchanged |
| `smoke_and_mirrors` | Smoke and Mirrors | — | stealth +3, 3 turns | Nothing | sustained (4b) |
| `pinning_shot` | Pinning Shot | enemy_attack -2, 2 turns; target.hp -8 | — | Works in full | hindrance, unchanged |
| `cutpurse` | Light Fingers | — | sneak +4; reveal_clue hidden_route | Nothing | readied (4a); that effect marked story only (4a) |
| `deadeye` | Deadeye | ranged_attack +5; target.hp -30 | — | Works in full | unchanged |
| `magic_missile` | Arcane Bolt | target.hp -12 | — | Works in full | unchanged |
| `detect_magic` | Detect Magic | — | reveal_clue hidden_context | Nothing | free: story only (4a) |
| `frost_ward` | Frost Ward | enemy_attack -2, 2 turns | — | Works in full | hindrance, unchanged |
| `fireball` | Fireball | target.hp -20 | — | Works in full | unchanged |
| `know_their_weakness` | Know Their Weakness | reveal_clue weakness | attack +3, 2 turns | Partly | sustained (4b) |
| `archmage` | Arcane Mastery | target.hp -32 | check +4, 2 turns | Partly | sustained (4b) |
| `inspiring_song` | Inspiring Song | — | check +2 | Nothing | readied (4a) |
| `tavern_friend` | Friend in Every Tavern | — | modify_relationship | Nothing | free: story only (4a) |
| `silver_tongue` | Silver Tongue | — | persuade +3 | Nothing | readied (4a) |
| `ballad_of_rumours` | Ballad of Rumours | — | reveal_clue local_rumor | Nothing | free: story only (4a) |
| `legend` | Living Legend | — | persuade +5, 2 turns; modify_relationship | Nothing | sustained (4b); that effect marked story only (4a) |

## Vesper-9 (24)

| Id | Ability | Works today | Doesn't work | Today | Becomes |
|---|---|---|---|---|---|
| `double_tap` | Double Tap | target.hp -12 | — | Works in full | unchanged |
| `stim_patch` | Stim Patch | self.hp +10 | — | Works in full | unchanged |
| `suppressing_fire` | Suppressing Fire | enemy_attack -2, 2 turns; target.hp -8 | — | Works in full | hindrance, unchanged |
| `smartlink_lock` | Smartlink Lock | ranged_attack +3; target.hp -16 | — | Works in full | unchanged |
| `adrenal_surge` | Adrenal Surge | self.hp +18 | melee_attack +3, 2 turns | Partly | sustained (4b) |
| `last_one_standing` | Last One Standing | target.hp -30; enemy_attack -3, 2 turns | — | Works in full | hindrance, unchanged |
| `ping` | Ping | — | reveal_clue hidden_context | Nothing | free: story only (4a) |
| `short_circuit` | Short Circuit | target.hp -12 | — | Works in full | unchanged |
| `ghost_door` | Ghost Door | — | unlock_scene_affordance; pick_lock +3 | Nothing | readied (4a); that effect marked story only (4a) |
| `black_ice` | Black Ice | enemy_attack -3, 2 turns | — | Works in full | hindrance, unchanged |
| `ghosthand` | Ghosthand | — | reveal_clue hidden_route; sneak +4 | Nothing | readied (4a); that effect marked story only (4a) |
| `moth_whisper` | Talk to the Moth | — | reveal_clue hidden_context; check +5, 2 turns | Nothing | sustained (4b); that effect marked story only (4a) |
| `triage` | Triage | self.hp +14 | — | Works in full | unchanged |
| `diagnostic_scan` | Diagnostic Scan | reveal_clue weakness | — | Works in full | unchanged |
| `firmware_patch` | Firmware Patch | self.hp +20 | — | Works in full | unchanged |
| `iris_overlay` | Forensic Overlay | — | reveal_clue hidden_threat; search +3 | Nothing | readied (4a); that effect marked story only (4a) |
| `null_ground` | Null Ground | enemy_attack -3, 2 turns | — | Works in full | hindrance, unchanged |
| `second_life` | Second Life | self.hp +30 | self.stamina +20 (outside a fight only) | Partly | stamina in a fight too (4d, if its simulation holds) |
| `name_a_price` | Name a Price | — | haggle +2 | Nothing | readied (4a) |
| `call_a_favour` | Call a Favour | — | modify_relationship | Nothing | free: story only (4a) |
| `authenticate` | Authenticate | — | reveal_clue social_leverage; reveal_clue hidden_context | Nothing | free: story only (4a) |
| `leverage` | Leverage | — | intimidate +3 | Nothing | readied (4a) |
| `witness_circle` | Witness Circle | — | modify_relationship; reveal_clue local_rumor | Nothing | free: story only (4a) |
| `everyone_remembers` | Everyone Remembers You | — | persuade +5, 2 turns; modify_relationship | Nothing | sustained (4b); that effect marked story only (4a) |
