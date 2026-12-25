# Ability trees: a hero grows along the world's own paths

Status: **built, 2026-12-06** (all four phases; uncommitted). Owner decisions Q-40 to Q-45 (roadmap §7). What was
built and where it departs from this plan: [Built](#built). Replaces the level choice of
[progression.md](progression.md) (RQ-5.3) and the generic ability catalog (`session/ability_catalog.py`).

## Why

A Vesper-9 hero at level 2 was an "Adventurer" with Aimed Shot, Frost Arrow (mana), Camouflage and Radiant Flare.
Worlds have no abilities of their own: every hero's tree is built from one generic catalog keyed by role (recon,
combat, technical...), and the genre adds a class name, a passive and a trait only for a few exact combinations
(the default build, recon and mundane, has none in cyberpunk). A fight picks the weapon's skill by words in the
weapon's name, else swordsmanship. Nothing a world says reaches its hero's growth.

## What the player experiences

- At creation the hero chooses a **path** (a branch of the world's tree: a Vesper-9 netrunner, a fantasy world's
  hedge-witch, a pirate world's gunner). They start with that path's first abilities and a few skill ranks.
  Both new-game forms list the paths of the chosen world's own tree, or of the generic tree a world without one
  plays (since 2026-12-24; until then the wizard asked for a "Primary focus" and a "Power source", and launch guessed
  a path from them). A launch that names a path the world lacks is refused (`hero_path_refused`).
- Each level gives **points**. The player spends them when they like, on the tree screen or in words ("put a point
  in pistols", "learn Black Ice"). Unspent points wait; play is never blocked.
- Points buy three things:
  - **Skill ranks** (0 to 5). Each rank does something named: "Pistols 2: +1 to hit, +2 damage", "Pistols 4: a
    natural 19 is a critical". Skills are the world's own (pistols, cutlass, rigging, netrunning, alchemy). Using a
    skill fills its practice; full practice unlocks the next rank, and a point buys it (Q-44: you learn by doing, a
    point makes it stick).
  - **Abilities**, branching off skill ranks and each other ("Quickdraw needs Pistols 2"; "Ricochet needs
    Quickdraw"), 3 tiers deep with a capstone at the end.
  - **Attributes** (+1).
- Some abilities need an **augment**: an item installed by a person of the world's kind (cyberware by a ripperdoc;
  a bound rune by an enchanter; a charm from a sea witch; a gene graft at a clinic). The item is bought or found,
  the install is a turn with that person (money and time), and the hero has limited room for augments.
- **Respec** is a service in the world: a person of the world's kind (a trainer, a mentor, a ripperdoc) refunds the
  points for money and time.
- **One tree view** (Q-45) shows everything: each path's skills as chains of rank nodes, the abilities branching
  off their ranks and off each other, and every option, not only the ones within reach. Each node is owned, can
  be bought now, or locked, and a locked one says what it needs (a point, practice, a rank, a parent, a level, an
  augment). Selecting a node shows its effects and cost and offers Buy. The points waiting and each skill's practice
  bar are on the view. "Dimension coverage" and the bare "Assign 1" go; a hotbar slot is "Put on hotbar".

```
GUNSLINGER path                         2 points waiting

Pistols  [1]━[2]━[3]━[4]━[5]      practice ████░░ (rank 3)
               ┃         ┃
           Quickdraw   Dead Eye*
               ┃
           Ricochet

Defense  [1]━[2]━[3]━[4]━[5]
                    ┃
               Iron Nerve

[n] owned   [n] can buy   [n] locked   * needs augment: Smartlink
```

## One rule for every genre

Nothing in the rules names a genre or a world (AL021). A world's **progression section** says, in its own words,
what the engine needs, and every piece maps to a role the rules already understand:

| The world names | Mapped to | Example (cyberpunk / fantasy / pirate) |
|---|---|---|
| Skills | a role: `weapon` (with the weapon words it covers), `defense`, a check (`sneak`, `persuade`, `climb`, `pick_lock`, `recall_lore`, `search`, `notice`, `intimidate`, `deceive`), `power` (the pool below) | Pistols (pistol, smartgun) / Longbow (bow) / Cutlass (cutlass, sabre) |
| Per-rank effects | the fixed effect vocabulary: hit, damage, critical range, defense, check bonus, pool size, cost or cooldown reduction, an action opened | +1 to hit at ranks 1, 3, 5 |
| Resource pools | `stamina` and `power` (stored ids), with the world's labels | Stamina + RAM / Stamina + Mana / Stamina + Nerve |
| Abilities | `ability_use`'s operations (damage, heal, change a roll, a status, reveal a clue, open an access route) | Short Circuit / Frost Arrow / Grapeshot |
| Augments | an item kind, an installer role, a capacity | cyberware, ripperdoc, 3 + CON mod / runes, enchanter / charms, sea witch |
| Respec | a service role and its price | ripperdoc / mentor / old bosun |

A world's tree is valid only if every effect is from the vocabulary and every number is inside the level budget
(the same check `validate_ability_tree` makes now, widened to skills, augments and points). The model proposes;
the checker decides.

## Rules (first values; the balance simulation tunes them)

- **Points:** 2 a level. A skill rank costs 1, an ability 2 (a capstone 3), an attribute +1 costs 1 (at most +1 an
  attribute per level). Two points are today's budget for one level choice (+2 attribute, an ability, or two ranks),
  so the balance bands hold to start with.
- **Skill ranks:** 0 to 5. Buying rank n + 1 needs a point, the hero's level ≥ n, and the skill's practice for it
  full (Q-44). Practice comes from use: a check with the skill, a blow with its weapon, the Practice action (5, once
  an in-game hour per skill), the amounts today's skill experience uses; 50 × (n + 1) fills it. Practice never
  raises a rank by itself; it waits, full, until a point is spent. Buying a rank takes only what it needed: practice
  beyond that stays, and goes on filling while a rank waits, up to two ranks beyond the one bought
  ([perks-and-styles.md](perks-and-styles.md), 3.2). A failure at difficulty 13 or more teaches half, and the same try
  again within two hours nothing (3.3).
- **Tree:** 3 to 4 paths. Each path holds 2 to 4 skills and the abilities that branch off them; an ability needs any
  of a skill rank, a parent ability, a level, an augment. Tiers: tier 1 needs a rank 1 or nothing, tier 2 rank 2 or a
  tier-1 parent and level 3, tier 3 level 6, the capstone level 9 and rank 4. A path chosen at creation gives its
  tier-1 abilities and rank 1 in its first skill free. A hero may buy from any path.
- **Perks:** a passive ability with `keeps`, one name of a closed list, changes how the hero does something and works
  by itself ([perks-and-styles.md](perks-and-styles.md), 4; `rules/perks.py`). It hangs on a skill, costs nothing to
  use and can't be used by hand. `rules/player/perk_check.py` says what a tree may not write of one.
- **Styles:** a skill may have two or three lines of three or four abilities, each asking for the one before, that end
  in a mastery ([perks-and-styles.md](perks-and-styles.md), 5; `rules/player/styles.py`). A hero with one mastery of a
  skill can't buy another of the same skill; everything else stays open, and retraining opens it again. A path holds
  3 to 14 abilities (8 before the styles), and a world with styles, perks or a longer path is a version 6 file.
- **Fights:** the weapon's skill is the tree's `weapon` skill whose words match the weapon (else the hero's best
  weapon skill, else none); its rank effects apply. This replaces the hard-coded word list in `rules/combat/fight.py`.
- **Augments:** an augment node needs its item installed. Install: a turn with a person of the installer role, the
  world's price (default the item's value / 2) and an hour; capacity is the world's (default 3 + constitution
  modifier). Removal is the same service; the item comes back to the pack, and the nodes that need it stop working
  until it is reinstalled (their points stay spent).
- **Respec:** with a person of the respec role, all points spent on abilities, skills and attributes come back.
  Price: 20 × points refunded × level in the world's money (first value); time: an evening. Augments stay installed.
  Ranks go back to the path's free ones; the practice the hero earned stays, so the refunded ranks can be bought
  again at once.
- **Determinism:** spending, installing and respec are turns through the pipeline; no model call decides them.

**Since the Vesper-9 playtest (2026-12-22):**

- **One line may spend several points** ("2 points into strength", or several choices named in one line), up to what
  the hero has. An answer that names the choice outranks an unsure reading.
- **Retraining and augments are asked for in words.** The one asked names what they do and the price; "do it, I'll
  pay" does it. A world sets its own rate (`respec.price_per_point_level`): the engine's 20 made it 2,880 credits at
  level 9 in Vesper-9, which now has 1. Its augments cost 160 to 360, where the hero had 334 after the whole main
  story, and the Forge is told 100 to 400.
- **An ability used from the hotbar** is told by its name.
- **An ability whose name sounds like talk** ("I talk to the Moth") is that ability when the line is only its name.

## Where a tree comes from

- **World Forge drafts it** (Q-41) in a launch step `progression`, from the world's lore: its paths, skills,
  abilities, augments, pool labels and service roles. The writer gets the lore as untrusted data and the vocabulary
  above; the checker validates it, with up to two aimed repairs (as the director writer does). World Forge shows the
  tree on a Progression page with a redraft.
- The tree is stored in the world's metadata, so every campaign of a world shares it, and copied into the campaign at
  creation (a campaign's tree never changes under it).
- The three committed worlds (Aurelia, Vesper-9, the starter town) get their tree drafted once and committed into
  their bundles, reviewed like any bundle change.
- A world installed before this, with no tree, gets one drafted when its first new campaign starts. If the model is
  unavailable, a **generic tree** stands in: plain words, no magic or technology, pools named Stamina and Focus.

## State it changes

New changes, in the progression mechanic (`PipelineMechanic`, `MECHANIC_OWNERS`, `CHANGE_WRITES`):
`PointsSpent` (a skill rank, an ability or an attribute), `AugmentInstalled`, `AugmentRemoved`, `PointsRefunded`
(respec). `LevelReached` carries the points gained in place of `level_choices_pending`; `LevelChoiceMade` goes.
`SkillXpGained` stays as practice; `SkillRankGained` is no longer made by use, only by `PointsSpent`.

The campaign's stored shape changes: a new document version, with an upgrade (`session/upgrades/`) that copies the
world's tree in (or the generic one), converts each waiting level choice to 2 points, and refunds the abilities and
ranks the old tree gave as points (each skill's practice kept full up to the rank it had), so the player chooses again for free once. The hero's level, experience,
attributes and health are kept.

## What the narrator is told

What was bought, installed or refunded, in the world's names. A narrator never grants an ability or a rank.

## Scenarios

A Vesper-9 hero's tree has no mana and no fantasy names. Levelling gives 2 points; a rank is bought and the fight
uses it (+hit on the next blow); an ability whose parent is missing is refused with the reason; an augment node is
refused until the ripperdoc installs the implant; respec without the money is refused, with it the points return;
the old campaign upgrade gives back its points. The same scenarios run on Aurelia with its own names.

## Phases

1. **Shape and rules:** the progression section and its checker, points, ranked skills with effects, the weapon's
   skill from the tree, pool labels, the generic tree, the document version and its upgrade. Gates: RPG unit,
   playthroughs, golden (diff explained), balance simulation.
2. **World Forge draft:** the launch step, the writer and its repairs, the Progression page, the three committed
   worlds' trees. Gate: an eval of drafted trees (valid on the first or a repaired try, lore fit judged ≥ 4).
3. **Play screen:** the one tree view (paths, rank chains, abilities, every node's state and needs), points,
   practice bars, Buy, "Put on hotbar", in-words spending.
4. **Augments and respec:** the install, removal and respec services with the people who offer them.

## Built

- **Rules** (`rules/player/tree.py` the shape and its checker, `growth.py` the generic tree and a hero's start,
  `progression.py` points and what each purchase needs, `services.py` augments and respec, `growth_view.py` the
  tree view's read model). Campaign document version 20, its upgrade `session/upgrades/growth_trees.py`.
- **World Forge:** the launch step `progression` (after the maps; tried once, never retried), the writer
  `genesis/worlds/progression_authoring.py` with up to two repairs, the "How Heroes Grow" page with draft, adopt and
  discard (`/api/rpg/worlds/{world_id}/progression-tree/...`).
- **Committed worlds:** Aurelia (Gatewarden, Wayfarer, Weaver, Echoborn; Stamina and Aether; two augments),
  Vesper-9 (Street Runner, Veil Diver, Chrome Medic, Memory Broker; Stamina and Bandwidth; five augments, the
  ripperdoc and clinic install them) and the Market Road (Warrior, Rogue, Mage, Bard; Stamina and Mana; no augments),
  each in its bundle's `progression-tree.json`, read by its `materialize.py` (the starter town through
  `world_source.with_progression_tree`).
- **Play screen:** the character panel's Growth tab (`RpgGrowthTree`, `RpgGrowthServices`): path chips, each
  skill's five-rank chain with its practice bar, the abilities hanging from the rank or ability they need, a
  selected node's needs in words and its Buy / Learn / Put on hotbar / Use / Practise actions, attribute +1s,
  augments and retraining. The rail's button says how many points are waiting and opens it. "Dimension coverage",
  the skills and traits tabs and the bare "Assign N" are gone.

Departures from the plan:

- The power pool is stored as `mana` in every world; the tree's `pools.power.label` names it (Aether, Bandwidth,
  Mana, Focus). Renaming the stored pool would touch every rule that reads it, for no change a player sees.
- The upgrade gives a campaign made before version 20 the **generic** tree, not its world's: an upgrade reads only
  the document (loads never reach outside it). Its hero chooses again for free, as planned.
- A world installed before this, with no tree, is not drafted at its first campaign: it plays the generic tree until
  its author drafts one on the How Heroes Grow page (a draft is a model call, which a campaign's launch must not wait
  on).
- An installer can also **supply** an augment the hero does not carry, at its value on top of the install price.
- A critical hit needs a skill rank that gives one (a `critical` effect); a hero without such a rank never lands one.
- The three committed worlds' trees were written with this change from each world's lore and passed the checker; they were not
  drafted by the model. **Not run:** the phase-2 eval of drafted trees (valid first or repaired, lore fit ≥ 4) and
  the intent model gate for the new spending and service lines; both are model gates for the next real-model run.

## Out of scope

Classes and multiclassing beyond paths (a hero may buy from any branch), party members' trees (companions keep
their calling's numbers), crafting.
