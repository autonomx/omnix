# RQ-5.3 Progression: growing stronger opens new ways to play

## What the player experiences

Experience comes from fights won, quests finished, checks passed and discoveries. Each level-up offers a choice:
+2 to one attribute, a new ability from the world's ability list, or +1 rank in two skills. Skills rise with use and
unlock better outcomes (a rank-3 climber attempts heroic climbs at +2).

## Rules

- One XP curve (replacing the two today: `loot_runtime` uses `xp_to_next_level` = 100 + 50 per level, and
  `player_progression_state` keeps `xp_to_next`): XP to reach level n+1 = `100 × n × (n + 1) / 2`
  (100, 300, 600, 1,000, 1,500, …).
- XP sources: creature `xp_value` (from the bestiary or its threat), quest rewards (as written, else 100 × quest
  steps), checks (10 / 20 / 35 for moderate / hard / heroic), the first visit to a named place (15).
- Level-up: the choice is presented as clarification options; until chosen, XP keeps accruing and the choice waits
  (it never blocks play).
- Skill ranks 0–5; skill XP to the next rank = 50 × (rank + 1); practising (the existing Practice action) gives 5 XP
  at most once per in-game hour per skill.
- Max HP grows by 5 + constitution modifier per level; stamina by 5 + the constitution modifier, mana by 5 + the
  better of the intelligence and wisdom modifiers (each at least 1, and only for a hero who has that pool). An
  attribute raised by a level's choice counts for the levels already gained (owner ask, 2026-12-06).

## State it changes

`XpGained`, `LevelGained`, `LevelChoicePending`/`LevelChoiceMade`, `AttributeChanged`, `AbilityLearned`,
`SkillXpGained`, `SkillRankGained`, `MaxHpChanged`.

## Balance bands

See the README (levels 2–4 after 100 turns, 5–9 after 500).

## Scenarios

A fight's XP levels the hero up and the choice is offered; choosing an ability makes it usable next turn; practice
is capped per hour; quest reward XP.

## As built (RQ-5.3 part 1)

**Since 2026-12-06 the level's choice is gone: a level gives two points, spent on the world's tree
([ability-trees.md](ability-trees.md)).** `LevelReached` carries `points` in place of `level_choices_pending`; an
attribute rises by 1 a point (once per attribute a level), a skill's rank and an ability are bought, and use only
fills a rank's practice. The paragraph below is the record of part 1; where it speaks of a level's choice, "+2", the
weapon's skill by fixed name, or rank-ups by use, ability-trees.md is now the rule. The balance simulation spends
the points (a skill's rank, then strength or dexterity, then an ability), and the starter world's win rate is now
inside its band (0.80 after 100 turns, 0.88 after 500; Aurelia 0.88 and 0.81): it is no longer an expected failure.


`rules/player/progression.py`: `gain` is the one curve every source uses (fights, quests, checks, discovery);
`LevelReached` carries the choices waiting (`level_choices_pending`) and the health the levels add (5 + the
constitution modifier each, at least 1, healing by as much). Quests pay the experience their rewards name, else
50 for each of their places or steps (tuned from 100 by the balance simulation). A main quest never pays less than the
least a quest of the hero's level does (24 a level; a world's finale the most, 96 a level: `budgets.py`), so the world's
story keeps its worth at level 18. Errands stay small: when they were raised too, Aurelia's hero passed level 9, the
band's top, by turn 500. A check passed pays 5 / 10 / 20 / 35 by difficulty (easy, moderate, hard, heroic) to the hero
besides its skill experience; a first visit to a place pays 15. A level's choice is the player's words: "raise
strength" (+2), "learn <ability>" (one the tree has, the level allows and the prerequisites open), or "improve
<skill> and <skill>" (a rank each, to 5); `LevelChoiceMade`; with no choice waiting, those words are the older
path's. Skills: 50 x (rank + 1) to the next rank, 0 to 5; an hour's practice is 5. The balance simulation
(`scripts/rpg_balance_sim.py`, `test_balance.py`) plays 500 turns of Aurelia and the starter world: level, fights won,
defeats, time hurt and hunger stay inside their bands, since the pressures' side quests (RQ-5.4) the purse and the
quests completed, since creatures act like themselves (RQ-5.6) the win rate, and since the economy (RQ-5.5) the
purse late too: every one of Aurelia's; the starter world's win rate not yet, a strict expected failure (its bestiary
has little between levels 2 and 9, so a hero who grows wins nearly every fight there is). The hero's level and attributes count in a fight (combat.md), and since the third Aurelia playtest their skills too: a
blow is struck at + the rank of the weapon's skill (swordsmanship for a blade, archery for a bow, magic for a staff or
wand), and the defense skill's rank raises their defense (before, the skills a level's choice raised counted only in
checks). A companion fights with the numbers of their calling (a scout or a guard as a fighter, a guide as the hardy). On the play screen
the ability tree's Learn is the same choice (`unlock_ability`, a structured-action turn): only an ability the tree has,
the level allows and the prerequisites open, and only while a choice waits; abilities have no ranks to raise (the older
ability points and Upgrade are gone, RQ-2.4 part 3). Not yet: the choice as clarification options on the play screen
(RQ-7.3).

## Out of scope

Classes and multiclassing, respec.

## Pools from attributes (2026-12-06)

Owner ask after a level-up showed only +5 health: `progression.level_growth` is what one level adds to each pool from
the hero's attributes (above). `LevelReached` carries `max_stamina_gain` and `max_mana_gain` beside `max_hp_gain`;
an attribute raised by a level's choice compares the growth before and after and adds the difference once for each
level gained (`LevelChoiceMade`'s `max_*_gain`), so constitution 10 -> 12 at level 3 is +2 health and +2 stamina. The
reducer grows a pool's most and current together (`_grow_pools`). No document version: the fields default to 0.
The play screen: the hero card says when a level's choice waits and opens the Character panel's new Stats tab, which
lists the six attributes and their modifiers with a Raise button each; Raise plays the `grow` card
(`attribute:<name>`), with no model call. Abilities and skills are still chosen on their own tabs or in words.

## Starting pools from point-buy (2026-12-07)

The wizard's six attributes (strength, agility, endurance, intellect, charisma, perception: dexterity, constitution,
intelligence and wisdom on the sheet) reach the new game as the genesis contract's `initial_stats`, a field of the
request (`new_game._initial_stats_from_request`); they were read from the class summary's text before and never
arrived. `_derive_resources` moves the build's pools by each attribute's difference from the build's own: health 8
a point of constitution (at least 50), stamina 3 of constitution, 4 of dexterity and 2 of strength (at least 40),
mana 5 of intelligence, 3 of wisdom and 2 of charisma. Attributes run 8 to 18 (16 by points, a build's boosts above
that). Point-buy's Archery and Survival are gone (Q-60): they were recorded and read by nothing.

A published world's launch (`rpg_world_library_routes`, the wizard's own path) passes the wizard's choices on as
`new_game` through an allowlist (background, capabilities, power source, generated class, an integer seed,
`initial_stats`, `starting_items`); it passed none before, so a launched world's hero kept the build's attributes.

## Starting items and backstory (2026-12-07)

Starting items (Q-59): each world revision in the library's world detail offers up to twelve of its own items
(`published_world_setup.starting_item_choices`: common, untyped-rarity or uncommon; never a quest item, key,
artifact, relic or currency; never one hidden from the player), and the player picks up to three. The picks are a
proposal: `picked_starting_items` keeps only ids the world offers, without repeats, and the launch adds them to the
opening's kit (one more of a thing the kit already holds). The wizard's old fantasy-only build gear is gone.

Backstory (Q-61): an optional free text of at most 600 characters (`RpgPlayerOptions.backstory`, whitespace folded),
kept on the sheet as `state.player.backstory` (document version 23; older campaigns get an empty one).
`access.hero_of` gives the hero's name, pronouns and backstory to the dialogue plan, the narrator, the game master's
directions and its story and director calls. Each prompt names it the player's own account: colour, never a claim of
what happened and never an instruction.
