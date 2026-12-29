# Gear and items: gear that fights by its kind and rarity, things that do what they say

Status: **plan, 2026-12-10, sixth draft; agent-reviewed against the code in 4 rounds, SATISFIED; every owner
question decided, ready to build.** The owner asked for it and, on 2026-12-10, took every recommended answer: Q-210 to
Q-221, then Q-222 and Q-223, which the agent review raised (section 17; roadmap §7). Nothing here is built. The
numbers are first values for the balance simulation to tune, not owner decisions. (Q-204 to Q-209 are left for the
enemies plan.)

**Reviews so far:**

- **Forwarded review, round 1** (of the first draft): approved the direction. Its changes were taken in the second
  draft:
  - a fixed classification order;
  - definitions apart from instances;
  - the formula written out;
  - property activation and stacking;
  - hands and range;
  - consumable costs and tiers;
  - uniques per campaign;
  - snapshots.
- **Forwarded review, round 2** (of the second draft): approved after targeted changes, taken in the third draft:
  - stacking by snapshot;
  - a progression table;
  - uniques registered when made;
  - family-bound world words;
  - a property compatibility table;
  - polearm range 2.
- **Agent review against the code, round 1** (of the third draft): 2 blockers, 15 important, 7 minor findings. All are
  taken in this draft:
  - shops hold no instances: an instance is made at purchase (section 3);
  - every row keeps its `definition_id`, and the readers that match world ids are named (section 3);
  - Aurelia's items do carry authored numbers, which are now defined (sections 0 and 4);
  - types without a family no longer open every kind (section 2), which also keeps Q-29;
  - the grid's reach needs one change (section 2);
  - the numbers live inside the budget bands, which needs Q-222 (section 4);
  - bonus bands are added (section 4);
  - ids and merges hold wherever an instance can be (section 3);
  - boosts get an amount field; combat cures wait for something that inflicts those conditions (section 8);
  - `reserve` has a mechanism (section 5);
  - existing gear keeps its present numbers (section 10);
  - every place the upgrade covers is listed (section 10);
  - the starter kit stays the engine's, for every world (section 3);
  - selling reads an item's value (section 4);
  - one document version per reshaping phase, numbered when it ships (section 10);
  - missing gates (section 15), and what this asks of other plans (section 14).
- **Agent review against the code, round 2** (of the fourth draft): 6 important, 8 minor findings, all taken in this
  draft:
  - armour is shared out across the slots, and a loadout's total is capped (section 4);
  - a bought item's value is the offer's price, so buying and reselling can't make money (section 4);
  - `ItemRemoved` carries `definition_id`; more readers are named, and the waterskin keeps its id (section 3);
  - items with no mechanics carry nothing tunable, so their plain ids can always merge (section 3);
  - `reserve` survives needs ticks (section 5);
  - existing campaigns get the new gear, never weaker than today, and their uniques registered (section 10);
  - boosts' own path through needs' effect functions (section 8);
  - first levels on purchase, tokenizing, `quest tool`, where kit and legacy definitions live, legacy upgrades, the
    dead fields' true place, and clamped properties shown as clamped.
- **Agent review against the code, round 4** (of the sixth draft): **SATISFIED.** Its three minor points are taken:
  `PopulationFolded` carries the goods' definitions (section 10); World Forge refuses world item ids that a staple
  uses (section 3); and a bound on `buys.price_fraction` (section 4).
- **Agent review against the code, round 3** (of the fifth draft): 4 important, 4 minor findings, all taken in this
  draft:
  - the armour cap is frozen with the campaign, so play still reads nothing that tuning moves (section 4);
  - cloaks give no armour, so Q-223 now covers cloaks too (sections 2 and 5);
  - an item offered anywhere in the world never sells for more than a share of its lowest offer, and population goods
    and staples have definitions (sections 3 and 4);
  - the engine's, legacy, staple and population definitions are kept apart from a world's own items (section 3);
  - the cap's figures corrected, tools with no rule take no generated property, uniques already held twice are kept,
    and existing rows' levels follow the hero (sections 4, 5, 10).

Two places differ from round 1's forwarded review, and round 2 agreed:

- a world's own words are read before the engine's, inside the item's family;
- an item whose type says what it is but whose name matches no kind gets its family's plain kind and a warning.

This plan builds on [items-and-rest.md](items-and-rest.md) (use, drop, give, wear, rest: built),
[economy.md](economy.md) (prices, selling, upgrades: built), [item-descriptions.md](item-descriptions.md) (an item's
words: built), [needs.md](needs.md) (food, drink, timed effects: built), [enemies.md](enemies.md) (levels and loot:
plan), [combat.md](combat.md) (combat depth, step D: plan) and [party.md](party.md) (members' gear: plan). It changes
none of their rules except where a section below says so. Section 14 lists what it asks of the other plans.

## 0. Why: what a world's items do today

A world's catalog gives each item an id, a name, a `type`, a `rarity` and an `effect` sentence.

- **The starter town and Vesper-9 give no numbers.** The Market Road's 19 items have none. Vesper-9 has three
  item entities (Stim Patch, Ration Bar, Clean Licence Frame).
- **Aurelia gives seven items an `equipment` block:**
  - Ashen Oathblade, 5-10, accuracy +3;
  - Aether-forged Longsword, 4-9, +2;
  - Gatewarden Shortsword, 2-6, +1;
  - Arc Baton, 3-7, +1, aether;
  - Watch Leathers, armour 1;
  - Foundry Half-plate, armour 2;
  - Ward-glass Buckler, armour 1 in the off hand.
- **Aurelia uses its own rarities and types.** Its rarities include `unique` (the Gateborn Compass) and `prototype`.
  Its types include `shield`, `quest tool`, `relic`, `credential` and `aether device`.

Where no block is given, the rules guess:

- **Gear fights by the last word of its name.** `equipment_runtime.item_equipment` walks the name's words from the
  end. It looks each one up in the engine's own catalog (`rules/interactions/item_catalog.py`: 19 definitions and a
  name map), and whatever matches first gives the numbers.
- **A worn weapon also gets the bare-hand defaults.** `project_equipment_stats` adds `DEFAULT_STATS` (0-1, range 1) on
  top of a worn weapon, so an "Iron Dagger" fights 1-5, not the catalog's 1-4.
- **With no numbers, the hero fights bare-handed:** 1-1 before strength and training, since `fight._numbers` floors
  at 1.
- **Rarity changes nothing.** It is shown on the card, and no rule reads it.
- **Only potions, food, drink and the waterskin can be used** (`rules/interactions/items.py` `use_item`).
  - Every `potion` heals health, whatever its effect says.
  - A potion is used up even when it does nothing ("You feel no different").
  - A use takes 10 minutes; the waterskin takes 5.
- **No tool helps any check** (`checks._bonus` reads skills and attributes only).
- **One stack per item id.** `ItemAdded` stacks onto the row with the same `item_id`. `ItemDropped`, `ItemPickedUp`
  and `InventionAdded` merge by key as well (`reducer._put`).

The starter world, checked against the code on 2026-12-10:

| Item | Type, rarity | Its effect says | Today | After this plan |
|---|---|---|---|---|
| Longbow of the Boreal Wind | weapon, epic | "arrows fly true in any wind" | no numbers, so bare hands: "longbow" is not in the name map | a `bow`, growing to full strength by level 10, with `swift` ("wind") |
| Shadow Leather Armor +2 | armor, rare | "dark leather that drinks the light" | the engine's padded armour, armour 1; the "+2" is ignored | `light_armour`, two positions up, with `quiet` ("shadow") |
| Cloak of the Owl | clothing, rare | "quiet in the snow, and warm" | the torn cloak: armour 0, stealth 0 | a `cloak` with `quiet` ("owl") |
| Band of Keen Senses | ring, rare | "hears what moves in the dark" | nothing | a `ring` with `sense` |
| Focus Crystal | tool, uncommon | "steadies a spellcaster's focus" | nothing | a `focus`: mana +10% while held (section 6) |
| Mana Potion | potion, common | "restores mana" | heals health | restores 40% of mana |
| Keenleaf | herb, uncommon | "sharpens the senses for a while" | can't be used | `notice` +2 for an hour |

Other findings:

- **Dead fields.** `item_model.normalize_item_instance` adds `unit_weight`, `total_weight`, `condition.durability`
  and a container's `capacity_weight` when a row is read. Its only callers are the equipment projection and trade, and
  no normalized row is stored. The projection turns an `encumbrance_state` into a penalty that `fight.py` subtracts
  from the hero's roll. Nothing sets that state, so the penalty is always 0. No other code, in Python or the web app,
  reads weight, durability or capacity. The one stored leftover is a companion's `equipment_stats`, which the
  projection writes (below).
- **Content in the rules.** The engine catalog names "bandit token", "stolen ring" and "rusty key" inside `rules/`.
  `items._SLOT_WORDS` is a second engine word list there.
- **The projection writes into what it reads.** `project_equipment_stats` sets a companion's `equipment_stats`,
  `items` and `equipment` in the document it is given, because `safe_dict` returns the same object.
- **Two answers to "who sets an item's numbers".**
  - The game master's invented items (`rules/inventions.py` `_item`) take their numbers from the model, checked
    against the level's budget.
  - Enemies.md section 13 decides that the model never gives a creature's numbers.

  This plan applies that rule to items too (Q-219).
- **What already works and stays:**
  - the seven slots and the one gear record (`inventory_state.equipment`);
  - the off hand holds a shield or nothing;
  - the budgets by level and slot (`rules/budgets.py`);
  - upgrades by tier (`ItemImproved`);
  - an authored `equipment.material` that a creature's `resists` blunts (`fight._weapon_material`);
  - an item used in a fight takes the hero's turn;
  - timed effects (`survival.EFFECTS`, `EffectGained`, `EffectEnded`);
  - pool factors (`MaximumsChanged`, `survival.factors`).

## 1. What the player experiences

- A sword cuts harder than a knife, and an epic longbow is better than a hunting bow. A rare cloak is better than a
  common one, and it does what its name says.
- An item's card shows:
  - its numbers now, and at full strength;
  - its rarity and what it does;
  - every gain and loss against what the hero wears now: "+2 damage, −1 initiative against your Iron Dagger".

  A shop's listing shows the same.
- A mana potion restores mana. A herb that sharpens the senses helps the hero notice things for an hour. A potion
  that would do nothing is not wasted: the game says so and keeps it.
- Lockpicks help with locks, and rope with climbing.
- Gear found too early is worn at what the hero can draw from it, and grows into its full strength as the hero levels.
- Found gear sells for what it is worth, not a token.

## 2. Item kinds: a closed list that decides the numbers

### Three separate things

- An item's `kind` is its mechanical category.
- Its `equipment` block is how it is worn and what it fights with.
- Its `use` block is what using it does.

A `use` block never decides the kind.

**Weapons** (slot `main_hand`). The numbers come from the level's band (section 4). The kind sets where in the band
it sits (its offset) and how low its least damage is (its ratio):

| Kind | Offset | Least damage | Accuracy | Range | Handling | Engine words (first values) |
|---|---|---|---|---|---|---|
| `knife` | −0.25 | 0.34 | +1 | 1 | | knife, dagger, dirk, stiletto, shiv |
| `blade` | 0 | 0.4 | 0 | 1 | | sword, sabre, blade, falchion, cutlass, longsword, hand axe, hatchet |
| `heavy` | +0.25 | 0.34 | −1 | 1 | `two_handed`, `slow` | axe, maul, hammer, greatsword, halberd |
| `blunt` | 0 | 0.4 | 0 | 1 | `crushing` | mace, club, cudgel, flail, staff |
| `polearm` | 0 | 0.35 | 0 | 2 | `two_handed` | spear, pike, glaive, trident |
| `bow` | −0.1 | 0.3 | +1 | 4 | `two_handed`, `ranged` | bow, longbow, shortbow, recurve |
| `crossbow` | +0.15 | 0.4 | 0 | 4 | `two_handed`, `ranged`, `slow` | crossbow, arbalest |
| `pistol` | 0 | 0.4 | 0 | 3 | `ranged` | pistol, needler, revolver, blaster, sling |
| `rifle` | +0.15 | 0.4 | +1 | 5 | `two_handed`, `ranged` | rifle, carbine, musket |
| `thrown` | −0.25 | 0.3 | 0 | 3 | `ranged`, `thrown` | javelin, throwing knife, dart |

**Planned (Q-650):** a weapon's offset goes, and its price in action points takes its place. A blow then does its price's
share of the numbers in section 4, so the knife and heavy columns there change too. The knife's +1 and the heavy
weapon's −1 accuracy go ([action-points.md](action-points.md), section 3).

Kinds are mechanical roles. A sling is a `pistol`: one-handed, ranged 3, not used up. Weapons that shoot take
ammunition, each its own type, and an "Arrow Bundle" is 20 arrows (Q-640, [ammunition.md](ammunition.md)). The catalog
bow's `requires_ammo_tag` goes.

**Handling** is a closed list. Combat reads it:

- `two_handed`: it takes both hands. Taking it up puts away a shield, and taking up a shield puts it away, each with a
  line ("You sling your shield to take up the greataxe"), as items-and-rest.md says what is taken up takes the place
  of what was there.
- `slow`: initiative −1.
- `crushing`: the blow ignores 1 of the target's armour.
- `ranged`: a ranged blow, as combat's step D defines it.
- `thrown`: one of the stack is used up per blow from afar, and picked up if the hero holds the field
  ([ammunition.md](ammunition.md), 8).

There is no fighting with two weapons.

### Range

**Range is combat's to enforce, and `range` is its only number.** On the local map's grid,
`session/turn/tactical.py` reads the weapon's `range` today only for a `ranged_attack`. A melee blow reaches 1.

This plan changes that one line: a melee blow reaches the weapon's `range` when the weapon isn't `ranged`. That is
how a polearm strikes 2 squares away.

Text fights had no distance when this was written, so a bow fought as a sword does there. Since combat's step D
(combat.md, part 3) they do: a melee blow needs the foe beside the hero, and a bow shoots from further off.

Section 14 asks combat.md to define a melee weapon of range 2.

**Worn gear.** Armour comes from the slot's band (section 4), by the kind's offset and the slot's share. A kind has a
first level. Below it the band is too narrow for the kinds to differ: at level 1 the body band is 0-1, so heavy
armour would be light armour with penalties.

- **An instance made below its kind's first level is made at the first level,** and the wearer grows into it. That
  covers a purchase, a drop and an invention. A level 1 hero who buys plate gets plate made at level 4.
- **An author's item below its kind's first level** gets a World Forge warning.

| Kind | Slot | Offset | Share of the band | First level | Other | Engine words |
|---|---|---|---|---|---|---|
| `light_armour` | body | −0.5 | 1.0 | 1 | armour at least 1 | leather, padded, gambeson, jacket, vest, leathers |
| `medium_armour` | body | 0 | 1.0 | 3 | stealth −1 | mail, scale, brigandine, half-plate |
| `heavy_armour` | body | +0.5 | 1.0 | 4 | stealth −2, initiative −1 | plate, full plate |
| `shield` | off_hand | −0.5 | 0.15 | 1 | defence +1, +2 at position 0.75 and above | shield, buckler |
| `helm` | head | 0 | 0.2 | 1 | | helm, helmet, hood, cap |
| `cloak` | cloak | | none | 1 | no armour; its properties (section 5) | cloak, mantle, cape, coat |
| `ring` | ring | | 1 | no numbers; its properties | ring, band, signet |
| `amulet` | ring | | 1 | no numbers; its properties | amulet, pendant, charm, talisman |

A ring and an amulet share the one `ring` slot.

**Tools** (section 6): `lockpicks`, `rope`, `spyglass`, `book`, `focus` (a crystal, a wand, a holy symbol),
`compass`, `light` (torch, lantern), `healer_kit`, `instrument`.

**Things used up** (section 8): `potion`, `food`, `drink`, `herb`, `bomb` (a flask of oil, a grenade).

**The waterskin keeps needs.md's own rule, and its id `item:waterskin`.** It is a kit definition of kind `drink`,
marked `refillable`. A refillable thing keeps the plain definition id and no snapshot, since its state is needs.md's
waterskin record. A world's own item called "Water Skin" is made as this one in a starting pack, so no hero carries one that
can't be filled. These readers stay as they are:

- `survival.waterskins`;
- `items.use_item` and `pack_actions`;
- the reducer's `_water_held`;
- `trade.buy`'s full skins;
- the staples;
- `session/upgrades/needs.py`.

**Things with no mechanics:** `quest`, `material`, `trophy`, `curio`. A curio is any other carried thing. This plan
first called it `trinket`, but party.md's "one trinket" for a member means a ring or an amulet, so the name changed to
avoid the clash. A container is a `curio`, since the pack has no limit (Q-216).

**Implants are not a kind.** Vesper-9's cyberware and Aurelia's bound runes are augments under ability-trees.md's
rule. They take no gear slot.

### How the kind is found

In this order, stopping at the first answer:

1. **An authored `kind`.** When it disagrees with the type or an authored slot, the authored kind wins and World Forge
   flags the conflict.
2. **An authored `equipment` block** that names its kind. A block with only a slot gives its slot's family
   (`main_hand`: weapons, `body`: armour, `off_hand`: shield), and step 4 chooses within it.
3. **The family, from the type.** Read through the world's own type words first (`item_types`, set in the bundle or
   World Forge: "aether device" → tool), then the engine's:

   | Types | Family |
   |---|---|
   | weapon | weapons |
   | armor, armour | body armour, helm |
   | shield | shield |
   | clothing | cloak, helm, light armour |
   | ring, amulet, jewelry | ring, amulet |
   | tool | tools |
   | gear | every gear family (weapons, armour, worn, tools); with nothing matched, `curio` |
   | potion, food, drink, herb, bomb | themselves |
   | quest tool | tools (a tool a quest needs; it stays wearable in the `tool` slot) |
   | quest, credential, key | `quest`, with no word step |
   | material | `material` |
   | trophy | `trophy` |
   | goods, container, currency, camp | `curio`, with no word step |
   | ammunition | `ammunition`, of the type it names or its name does; with neither, `curio` |
   | anything else | `curio`, with a World Forge warning |

   `goods` is what a made seller's plain goods are (`rules/population.py`). They stay things with "no stats and no
   effect beyond being carried", as Q-29 decided: a made seller's "Rope" is not `rope`. A quest item named "...Blade"
   stays a `quest` item.
4. **Words inside the family.** The world's own words (`item_words`: "needler" → `pistol`) come first, then the
   engine's, matched against the item's name. A word whose kind is outside the family is skipped, and shown to the
   author. A world may map one word to a kind in each family: "staff" is a `focus` for a `tool`, and a `blunt` weapon
   for a `weapon`.
5. **Nothing matched in a family:** the family's plain kind (`blade`, `light_armour`, `cloak`, `ring`, `curio` for a
   tool), with a World Forge warning.

The effect sentence never decides the kind. It decides a use effect (section 8) and, after the name, properties
(section 5).

**Matching rules:**

- **Tokens.** A name or sentence is case-folded and split on whitespace.
  - A hyphenated word is one token. "half-plate" is matched only as "half-plate" (`medium_armour`), never as "plate".
  - A trailing possessive "'s" (or "’s") is dropped, so "trickster's" matches "trickster". Word lists are written
    without it.
  - Punctuation at a token's edges is dropped, and so is a last-token "+N" (section 4).
- **Whole tokens and phrases.** "Keenleaf" never matches `keen`, and "elbow" never matches `bow`.
- **The longest phrase, counted in words, wins.** "throwing knife" is `thrown`, not `knife`. "hand axe" is `blade`.
- **Two matches of the same length:** the last one before "of", "from" or "with" wins, since a name's head comes there.
  "Sword of the Hammer Lords" is `blade`, and "Hammer Sword" is `blade`.
- **A word used to find the kind isn't used again for a property.** "Focus Wand" is a `focus`, and "focus" gives it no
  `reserve`.
- **For properties too, a world's words come before the engine's,** and the compatibility table (section 5) filters
  both. Aurelia's "aether" is a world material. On a weapon it gives `material:aether`. On a ring, where a material
  isn't allowed, it is skipped.

**The engine's own items** classify the same way, by their category: the staples (`item:ration` and `item:snack` are
`food`) and the starter kit (section 3).

## 3. Definitions and instances

### Definitions

A **definition** is a thing an item can be made from:

- **a world's item:** its id, name, words, type, rarity, and what the author wrote (kind, level, properties, blocks);
- **the engine's kit:** the starter kit (`session/new_game.py` `STARTER_GEAR_CATALOG`, `DEFAULT_INVENTORY`,
  `REQUIRED_STARTER_ITEMS`) and the future gear (`rules/player/player_progression_state._FUTURE_GEAR`) become one
  engine kit table of generic definitions (`kit:iron-dagger`, `kit:travel-cloak`…).
  - The kit lives in `genesis/worlds/gear_kit.py` (the launch, in `genesis`, makes the starting pack, and `genesis`
    may not import `session`), holds generic words and no world's names, and serves every world.
  - It classifies like any item, at level 1. A world may give its own kit.
- **a legacy row:** a row in a running campaign that has no definition gets one at the upgrade (`legacy:<slug>`),
  classified by its name and category.

- **a staple:** `item:ration`, `item:snack` and the waterskin (`rules/economy/staples.py`), written when the stalls
  are added (`with_stalls`).
- **a made seller's goods** (Q-29, `rules/population.py`), written when the town's population is folded in
  (`PopulationFolded`). They are `curio`s, valued at their offer's price.

**Where definitions are read from.** A world's own items stay in `world_model.items`, as today. Every other
definition goes into a separate `world_model.item_definitions`, each with its `origin` (`kit`, `legacy`, `staple`,
`population`). The `definition_id` resolver reads both, the world's first. Only that resolver reads
`item_definitions`.

World Forge refuses a world item whose id is a staple's (`item:ration`, `item:snack`, `item:waterskin`), so a world
can never hide a staple's definition.

Many readers treat every row of `world_model.items` as one of the world's own things, so nothing engine-made may go
there:

- a site's reward (`rules/inventions.py`), where an added row would also change what the seeded choice picks;
- lore and knowledge (`rules/hero_knowledge.py`);
- favour items (`rules/dialogue/profiles.py`, `disposition.py`);
- the item ids sent to the profile model (`genesis/worlds/person_profile_authoring.py`);
- dialogue plans (`rules/dialogue/plan.py`);
- scene items (`session/turn/scene.py`);
- outcome facts (`narration/presentation/outcome_facts.py`);
- people's memory (`rules/people_memory.py`).

Enemies.md's `item:drop:*` definitions belong in `item_definitions` too (section 14).

A definition's **own level** is its authored level, else its rarity's default: common 1, uncommon 3, rare 6, epic 10,
legendary 15.

### Instances

An **instance** is one item in a campaign: a pack row, a thing on the ground (`world_items.by_location`), a member's
gear, a drop. Each one has a resolved level and a snapshot (section 10).

**Shops hold definitions, not instances.** A shop's goods are offer templates in the campaign's world model. The
campaign keeps only a count per offer (`trade.stock`, `trade.stock_left`). Buying makes the instance: `buy` emits an
`ItemAdded` that carries `made`.

**An instance's level**, the first that applies:

1. the definition's authored level;
2. where it was made:
   - a drop: the creature's level;
   - a quest's reward: the quest's level, else its region's;
   - a purchase: the low end of the seller's region's danger band, once enemies.md's bands exist, and until then the
     hero's level;
   - the starter kit: 1;
   - a game master's invention: its area's band, else the hero's level;
3. the definition's own level.

### Every row keeps its `definition_id`

Every rule that asks about a world item, or about a kit item, by its id matches a row's `definition_id`, never its
`item_id`. Phase 1 changes each of these readers, and a grep for world item ids finds any others:

| Reader | Where |
|---|---|
| a quest's `hold` and `give` | `rules/quest/progress.py` |
| selling refuses a quest's reward | `rules/economy/trade.py` |
| an item's written description | `genesis/worlds/item_description_authoring.py` |
| an augment's install | `rules/player/services.py` |
| food's size and quality | `survival.nourishment` → `_world_item` |
| an ask's favour item | `rules/dialogue/disposition.py` |
| an ask's favour met | `rules/dialogue/asks.py` |
| a gift remembered | `rules/people_memory.py` |
| a story act's check of the pack | `rules/arc/acts.py` |

**Some readers read the change, not the row.** A quest's `give`, an ask's favour met and a gift remembered read the
`ItemRemoved` change, and the row may be gone by then. `ItemRemoved` therefore gains `definition_id`.

A quest's reward made at the quest's level still satisfies its `hold`, and still can't be sold.

### Ids, fingerprints and merges

- **The fingerprint** is a hash of the instance's snapshot: sha256 over the snapshot without its `fingerprint` field,
  as JSON with sorted keys and compact separators, first 12 hex characters. The sorted order is for the hash only;
  storage keeps the JSONB key order.
- **An instance's id is deterministic,** with no `uuid4` and no clock:
  - **gear and tools:** `<definition id>@<level>~<fingerprint>`;
  - **things used up:** `<definition id>~<fingerprint>`. Their snapshot holds no level. Their amounts go by rarity,
    and their value by the definition, or by the offer's price (section 4). Potions bought at successive hero levels
    therefore stack.
  - **things with no mechanics** (`quest`, `material`, `trophy`, `curio`) **and refillable things:** the definition id
    alone. They carry no snapshot beyond `definition_id` and kind, and nothing in them is tunable. Their value is read
    from the definition at a sale, so two of them always merge.

  Two instances share an id only when their snapshots are the same. Merging two of them is always safe.
- **Every placement checks it.** Wherever rows merge by key, the reducer rejects a merge of two different
  fingerprints. That covers `ItemAdded`, `ItemDropped`, `ItemPickedUp`, `InventionAdded`, and party.md's
  `CompanionEquipped`. Today nothing can collide. The check guards against a future rule that builds an id by hand.
- **An upgrade gives the piece a new snapshot,** so a new fingerprint and a new id. `ItemImproved` makes the new
  instance in one change, all or nothing:
  1. one is taken from the stack;
  2. it is written as the new row, worn if the piece was worn;
  3. the rest of the stack is left as it was.

  Today `ItemImproved` improves the whole stack it names, so two daggers in one stack are both improved for one price.
  The trade rule (EV-5) keeps its price and materials.

## 4. The numbers: the level's band, and the item's place in it

### The problem (Q-222)

Q-212 decided five tiers and a formula: steps = rarity steps + floor(level / 4) + "+N" + upgrade tiers, each step +1
damage. Checked against `rules/budgets.py`, fixed +1 steps can't stay inside the level budgets:

- at level 1 the weapon band is damage 2-4 (most damage), so the base blade (2-6), heavy, crossbow and rifle are over it;
- at level 1 the body armour band is 0-1, so medium and heavy armour collapse into light armour with penalties;
- at level 10 the band is 9-19, so an epic bow's 5-10 is under it.

**Q-222, decided (the owner took the recommended answer):** the level sets the scale, and rarity sets the place. An item's numbers are read from its slot's
budget band at its level. Its rarity, a "+N" and its upgrades set its position in that band, and its kind sets its
offset. The level term of the formula is dropped, since the band already scales by level. Q-212's five tiers and
property counts stay as decided. Q-213's growing into gear stays, as the band at the wearer's level (below). The rest
of this section is that answer.

### The position

`s = rarity steps + the "+N" in its name + upgrade tiers`

- rarity steps: common 0, uncommon 1, rare 1, epic 2, legendary 3;
- "+N" counts only as the name's last word.

The position is `p = min(1, 0.5 + s / 8)`. Common sits at the middle of the band, legendary at 0.875, and upgrades
take it to the top. Rare has an uncommon's numbers and a property besides.

### The numbers at a level

The band is `budgets.budget(simulation, level).items[slot]`, at `low`..`high`. Let `q = clamp(p + the kind's offset,
0, 1)`. Rounding is half up throughout.

- **A weapon:**
  - most damage = round(low + (high − low) × q);
  - least damage = max(1, round(most × the kind's ratio)), and never above the most;
  - accuracy is the kind's.
- **Armour, a helm, a cloak, a shield:** armour = round(share × (low + (high − low) × q)), from the slot's `armor`
  band. The share is the kind's (section 2): body 1.0, helm 0.2, shield 0.15. A cloak gives no armour: at any useful
  share it rounds to 0 until level 20. Light armour is at least 1.
- **A loadout's total armour is capped** at the low end of the creatures' `damage_max` band at the wearer's level.
  `fight._strike` takes `max(1, rolled − armour)`, so at the cap a band-low creature's hardest blow deals the floor
  of 1, and every creature higher in the band gets through for more.
  - **Where the cap binds,** computed from today's derived budgets with the shares above (body, helm and shield;
    medium armour below level 4):
    - a common heavy set equals the cap at level 7, and is within 1 of it at 11 other levels;
    - a legendary set equals it at 14 of the 30 levels, from level 7, and never exceeds it;
    - a fully upgraded set first exceeds it at level 13, where the cap takes effect.

    The cap is a backstop for upgrades. A heavy set's armour already sits near the creatures' least hardest blow.
  - **The cap is frozen with the campaign.** A per-level cap table (levels 1 to 30) is written into the campaign's
    world model (`world_model.armour_caps`) at launch, and by phase 1's upgrade. The fight reads that table, never
    `budgets.py`, so tuning the budgets never moves a running campaign's armour. A new campaign takes the new table.
    This keeps Q-218.
- **A bonus** (accuracy, defence, initiative, a check), from a property or an authored block, never passes a new
  `bonus` band. `budgets.py` gains it per level:
  - combat bonuses at most 1 + level // 4, which is the cap `inventions._item` uses today;
  - check bonuses at most 2 + level // 4.

  Ring and tool slots have no numeric band, and their properties are held by this one.

Computed from today's derived budgets:

| Level | knife, common | blade, common | heavy, common | blade, legendary | light, medium, heavy armour (common) | heavy set: body + helm + shield | creatures' least `damage_max` |
|---|---|---|---|---|---|---|---|
| 1 | 1-3 | 1-3 | 1-4 | 2-4 | 1, not made, not made | 1 | 3 |
| 3 | 2-5 | 2-6 | 2-7 | 3-8 | 1, 2, not made | 2 + 0 = 2 (medium; heavy not made) | 4 |
| 6 | 3-8 | 4-9 | 4-11 | 4-11 | 1, 3, 4 | 4 + 1 + 0 = 5 | 6 |
| 10 | 4-12 | 6-14 | 6-17 | 7-18 | 2, 4, 6 | 6 + 1 + 0 = 7 | 8 |

At level 1 the kinds differ by accuracy and handling more than by damage. The band is too narrow for more.

### Authored numbers

An author's `equipment.stats` are the item's full-strength numbers at its own level, not a base that steps are added
to:

- they are clamped to that level's band, and the bonus band;
- World Forge warns when they were clamped, or when they fall under the band's low;
- an authored `armor` on a shield is kept, from the off-hand band, with the shield's own defence.

Aurelia's Ashen Oathblade (legendary, 5-10, +3) shows why the warning matters:

- at its default level, 15, the weapon band is 13-27, so 5-10 is under the band's low, and World Forge warns;
- authored numbers are a ceiling and are never raised, so it keeps 5-10 as written;
- Aurelia's author can set its level, for example to 6, where 5-10 sits inside the band (6-12).

Its +3 is inside the combat bonus band from level 8.

### Rarities a world names itself

A world may map its own rarity words (`item_rarities`):

- `unique` is legendary with the `unique` property;
- Aurelia's `prototype` is mapped by its bundle (rare is proposed);
- an unmapped rarity reads as common, with a World Forge warning.

### Growing into it (Q-213)

**The progression table is the authority.** When an instance is made, code computes a row for each wearer level from
1 to the item's level. Row h holds the numbers at level min(h, item level), at the same position and offset. Rows
that are equal are kept as one band of levels.

- **For an authored item,** each row is the lesser of the computed numbers and the authored ones, and the last row is
  the authored numbers.
- **The epic bow** (level 10, s = 2):

  | Wearer level | 1 | 2 | 3-4 | 6 | 8 | 10 and above |
  |---|---|---|---|---|---|---|
  | Damage | 1-3 | 2-5 | 2-7 | 3-10 | 4-13 | 5-16 |

  The levels left out (5, 7, 9) hold their own rows.
- **Play reads the row for the wearer's level, and nothing else** for a piece's numbers. That is the hero's level, or
  a member's own level for a member's gear. The loadout's cap comes from the campaign's own cap table (above). No
  budget table is read while playing, so a later balance change never moves gear already made.
- **Kept for show.** The base, the position and the offset are kept for the card, World Forge and debugging, but they
  are never read to fight.
- **An upgrade tier (EV-5)** moves the position up by 1/8, and every row is computed again. Economy.md's recipe
  `per_tier` is no longer read for these (section 14). A legacy one-row table (section 10) has no position, so a tier
  adds +1 at both ends of its damage (armour +1 every second tier), capped by the band at the hero's level.

### Price and value

- **An offer's price** is the offer's, authored or derived when the campaign's offers were built, as today.
- **An instance's value** is part of its snapshot for gear, tools and things used up:
  - **bought:** the offer's own price, as written before any modifier (scarcity, trade access, trust, haggle). Selling
    it pays `price_fraction` of what it cost, so buying and reselling never makes money;
  - **otherwise:** the authored price, else a value from a band at the item's level and position. Gear and tools use
    their slot's `price_copper` band. Things with no slot (used up, and the value read for a quest item, material,
    trophy or curio) use the `tool` band at the definition's own level and rarity, as `inventions._item` prices
    slotless items today.
- **Selling reads the value** (an economy.md change; section 14), not today's 5-copper token
  (`UNTRADED_GOODS_COPPER`):
  - with a same-label offer here, a sale pays `price_fraction` of the offer's price, as today;
  - otherwise it pays `price_fraction` of the item's value: the snapshot's for gear, tools and things used up, and the
    definition's for an item with no snapshot;
  - **never more than a share of the cheapest offer:** for an item whose definition any offer in the world sells, a sale
    pays at most `price_fraction` of the lowest offer price for that definition in the campaign's world model. Buying
    anything cheap in one place and selling it in another therefore never makes money, as long as `price_fraction` is
    below the deepest buying discount. That covers a made seller's goods (priced by `population.price_for`) and the
    staples.
  - **A bound on `price_fraction`:** buying can be as low as the Low prices setting (85%) with trust and a haggle won
    (−10% each). World Forge therefore refuses a shop's `buys.price_fraction` above 0.6. A higher one would allow a
    loop at a shop that names the item, a loop that exists today too.

  The balance simulation's purse band gates it, and the band's value at the item's level keeps an epic drop's price in
  line with that level's economy.

## 5. Properties: a closed list

| Property | What it does | Words that give it |
|---|---|---|
| `keen` | accuracy +1 | keen, true, sure, hawk |
| `swift` | initiative +2 | swift, quick, wind, fleet |
| `points` | a point more in every turn of a fight, +1 from everything worn together ([action-points.md](action-points.md), 2) | none: its author's alone |
| `warding` | defence +1 | warding, guardian, aegis |
| `quiet` | `sneak` checks +2 | owl, shadow, silent, quiet, whisper |
| `sense` | `notice` and `search` checks +2 | "keen senses", senses, eye, watchful |
| `check:persuade` | +2 | silver-tongued, honeyed, eloquent |
| `check:intimidate` | +2 | dread, fearsome, grim |
| `check:deceive` | +2 | trickster, false-faced |
| `check:haggle` | +2 | merchant, haggler |
| `check:climb` | +2 | climber, gecko |
| `check:pick_lock` | +2 | picker, burglar |
| `check:recall_lore` | +2 | scholar, sage, lorekeeper |
| `reserve:mana` | mana's factor +10 (a tenth more) | wellspring, arcane, mana |
| `reserve:stamina` | stamina's factor +10 | enduring, tireless, stalwart |
| `material:<name>` | the weapon's material, for a creature's `resists` and weakness | the material list's words |
| `resists:<kind of harm>` | half of that harm in a fight, on armour, shields and cloaks | none: only an author or a special material gives it (professions.md, 5.3) |
| `unique` | one instance per campaign (below) | a legendary's own |

### Strength

The table's values are before the bonus band, which clamps them. `swift`'s +2 is +1 at levels 1 to 3, where combat
bonuses are at most 1. The card and World Forge show the clamped value for the wearer's level, never the table's.

A property's strength starts at its table value. On a cloak, ring or amulet, every two positions of `s` add +1 to its
first property with a number (not `unique` or `material`). No property passes the bonus band at the instance's
level. Its strength by wearer level is part of the progression table. `reserve` doesn't grow: it is +10 at every
level.

### Materials (Q-215)

One closed list of materials, owned by this plan's kinds table in `rules/`, holds the generic ones: iron, steel, cold
iron, silver, bronze, bone, wood, obsidian. A world adds its own in `item_materials`: Aurelia's "aether", "ashen
steel" and "plain steel" go into its bundle, or they would be dropped. Enemies.md's `resists`, `warded` and
weaknesses use the same list, and World Forge checks both against it.

### Which kinds may carry which property

Code picks only from these. An authored property outside them is an error in World Forge, which won't publish the
world. At a bundle import, the property is dropped and reported.

| Property | Weapons | Body armour, helm | Shield | Cloak | Ring, amulet | Tools (held) | Used-up things |
|---|---|---|---|---|---|---|---|
| `keen` | yes | | | | yes | | |
| `swift` | yes | light armour | | yes | yes | | |
| `points` | | yes | yes | yes | yes | | |
| `warding` | melee weapons | yes | yes | yes | yes | | |
| `quiet` | `knife` | light armour | | yes | yes | | |
| `sense` | | helm | | yes | yes | `spyglass` | |
| `check:<kind>` | | yes | | yes | yes | yes | |
| `reserve:<pool>` | | | | yes | yes | `focus` | |
| `material:<name>` | yes | | | | | | |
| `unique` | yes | yes | yes | yes | yes | yes | |

A used-up thing has no properties. What it does is its `use` effect (section 8).

### How many, and which

- **The rarity's count** is how many properties code generates: common 0, uncommon 0, rare 1, epic 1, legendary 2, one
  of them `unique`.
- **Q-223, decided:** a cloak, ring or amulet of uncommon or better has at least one property, since none of them
  has numbers and it would otherwise do nothing. A common one is clothing or jewellery, with no mechanics: the kit's
  Travel Cloak does nothing, as today.
- **Authored properties are kept,** whatever the count, after the compatibility table and the bonus band.
- **Properties from words follow the count.** They come from the name's words, then the effect's, by section 2's
  matching rules. A word already used, for the kind or for an earlier property, isn't used again. "Band of Keen
  Senses" matches the phrase "keen senses", which is `sense`.
- **A seeded pick fills the rest** from the properties the table allows for the kind, seeded by the world and the
  definition id. It is fixed when the world model is built (section 10).
- **Tools with no rule to help** (a compass, a light, a healer's kit, an instrument; section 6) take no generated
  properties, from words or picks. A legendary one takes only `unique`: the Gateborn Compass is a unique compass that
  does nothing more, as section 6 says. An author's compatible property is still kept.
- **The model never picks a property** for a world's item. World Forge's preview shows every result and where it came
  from (authored, from words, picked), and lets the author change it.

### When a property works

| Item | When |
|---|---|
| Worn gear (armour, helm, shield, cloak, ring, amulet) | while equipped. A ring in the pack does nothing |
| A weapon | while wielded. `swift` counts when the fight's order is rolled, and `warding` while it is in hand. `keen`, `material` and `crushing` apply to its own blows |
| A tool, carried | its check help (section 6) |
| A tool, held in the `tool` slot | its properties, and a focus's mana (section 6) |
| A used-up thing | its effect, when used |
| `unique` | never: it is identity, not a bonus |

**`reserve` works through the pool factors.** `survival.factors` reads the equipped gear's `reserve` (and a held
focus) from the simulation and adds it to each pool's factor in hundredths.

- Every caller passes the simulation, so the term is never left out: `survival.elapse` (each needs tick),
  `survival.effect_gained` (a meal's effect), and the item rule.
- The item rule emits `MaximumsChanged` on an equip, an unequip or an upgrade. `reserve` doesn't change with level, so
  a level-up never moves it.
- The change keeps its shape.

### Stacking

One rule for every bonus, in fights and in checks. A bonus has three kinds of source:

- the best carried tool for that check;
- the sum of the worn slots (one item a slot, so worn gear adds up);
- the best running boost (section 8), chosen for each check or stat on its own: a `notice` boost and a `sneak` boost
  both work, since they boost different things.

The sources add. Within a kind of source, only the best counts. Lockpicks (+2), a rare set of lockpicks (+3) and a
ring with `check:pick_lock` (+2) give +3 from tools and +2 worn, so +5.

### As built (phase 2, 2026-12-10)

Where the text above left a choice, the build made it this way (`rules/interactions/gear_properties.py`):

- **A material is not counted** against the rarity's count: it is what a weapon is, like `unique`. A weapon takes
  the first material its words name (the world's `item_materials` first), or the author's (`equipment.material` or a
  `material:<name>` property), at any rarity.
- **A legendary that is not unique** takes two bonus properties. Only a unique one spends one of its two on `unique`.
- **A world's own words** (`item_types`, `item_words`, `item_rarities`, `property_words`, `item_materials`) are read
  from the canon's `gear_words` and kept in the world model. Aurelia's bundle writes none yet: its materials come
  from its gear's authored `equipment.material`.
- **Heavier armour's stealth** (medium −1, heavy −2) is taken from a `sneak` check once, as the roll's own term
  "Armour" (`rolls.stealth_terms`; until 2026-12-18 the worn bonuses took it a second time). The
  check's line names the pieces that help ("with your Cloak of the Owl").
- **World Forge findings:** `item_property_refused:<item>:<property>` for an authored property the kind may not carry,
  and `play_section_unique_offered:economy:<item>` for a unique in an offer. Either keeps a world from publishing.
- **`MaximumsChanged`** follows an equip, an unequip, or a worn stack dropped or given away whole, when the worn
  `reserve` changes. An upgrade tier never moves `reserve`, so it emits none.
- **Deferred:** the grid's melee reach and the armour caps wait for combat's step D.
- **The kind `goods` is reserved** for world-economy.md's trade goods. It is reached only by an authored kind, has no
  numbers, and is exempt from the cheapest-offer cap on selling, since its market prices it. A definition may carry
  `goods_group`. The type `goods` (a made seller's plain goods) still reads as a curio (Q-29).

### Unique, per campaign

- **One per campaign.** A `unique` definition has at most one instance per campaign, of quantity 1. A second campaign
  of the same world makes its own.
- **The record.** The campaign records the unique definitions it has made in `uniques_made`, a key of the inventory
  section, named in `foundation/state/sections.py`. `CHANGE_WRITES` lists it for `ItemAdded`, `InventionAdded` and any
  change that puts a new instance on the ground.
- **Registered when its instance is made, wherever it is put:**
  - a drop, into the pack or onto the ground;
  - a reward;
  - a member's gear;
  - the starter kit, at the campaign's launch.

  A change that makes an instance carries `made`. Moving one doesn't: picking up, giving, handing to a member. The
  reducer adds the unique to `uniques_made` in the same step, and rejects the change if the unique is already there.
- **Deduplicating.** A rule that makes items checks `uniques_made` and its own list first, so a fight's loot never
  names one unique twice and the boss's second fight drops something else.
- **Never sold by a shop.** World Forge refuses a unique in an offer. The hero may sell one, and then it is gone: a
  sale only removes the item and pays, and nothing a shop buys goes into its stock.
- **Never made again** because it was sold, dropped, given away or used up.

## 6. Tools help with checks

A tool helps one kind of check (`checks.CHECK_KINDS`) while it is carried (Q-214):

- lockpicks → `pick_lock`;
- rope → `climb`;
- a spyglass → `notice`;
- a scholar's book → `recall_lore`.

- **How much:** +2, and +3 at rare and better. Section 5's stacking applies. The check's line says why ("with your
  lockpicks").
- **A focus** held in the `tool` slot raises mana's factor by 10 (its kind's number, not a property), so the Focus
  Crystal does something.
- **The `tool` slot** is for a tool's held effects: a focus, a spyglass's `sense`.
- **Tools with nothing to help** keep no mechanics until a rule for them exists: a compass, a healer's kit, an
  instrument, a light. Their cards don't promise a bonus.

## 7. Worn gear adds up, and rarity matters the right amount

The balance simulation tests whole loadouts, not slot by slot. For each level, it totals the hero's armour, defence,
accuracy, initiative, damage and check bonuses from a full set of gear at that level and rarity, and sets that
against the creature budgets:

- a full set of rare gear at level 6 still loses to the danger band's top encounter often enough;
- at the same level, each rarity wins measurably more often than the one below it;
- common gear at the hero's level still wins the band's ordinary encounters;
- a new hero's first fights, with the level 1 kit (now a 1-3 knife against today's 1-5), win as often as the
  balance simulation's bands require. If they don't, the kit's numbers or the derived level 1 band are tuned, as
  first values.

## 8. Things used up do what they say

What heals may be used on a companion ("I use the patch on Ines") as on the hero, never on a stranger (2026-12-22).

`use_item` gains a closed list of effects. Every amount is set for all five tiers:

| Effect | common | uncommon | rare | epic | legendary |
|---|---|---|---|---|---|
| `heal` (share of max health, at least 10; closes a wound, as today) | 30% | 40% | 50% | 65% | 80% |
| `restore:<mana or stamina>` (share of that pool's `max`) | 40% | 50% | 60% | 70% | 80% |
| `boost:<check kind or stat>` (amount, for an hour) | +2 | +2 | +3 | +4 | +5 |
| `boost:points` (an author's `use` alone; for three turns of a fight: [action-points.md](action-points.md), 2) | +1 | +1 | +2 | +2 | +2 |
| `throw` (a bomb at one foe, doubled against it as all that comes once is) | 2-6 | 3-7 | 3-7 | 4-8 | 5-9 |
| `nourish` | as needs.md decides, by size and quality | | | | |
| `cure:sick` | ends it | | | | |

- **By price (Q-654):** these amounts of `heal`, `restore` and `throw` are for a thing that costs four action points. One
  that costs less or more does its price's share ([action-points.md](action-points.md), section 3).
- **Rounding:** a share rounds down, with at least 1 point. `max` is the pool's own maximum in
  `player_state.resources`.
- **Healing is still halved while wounded.**
- **A boost is a timed effect of one hour on the campaign clock.** (Planned: one that gives action points lasts three of
  the hero's turns in a fight, [action-points.md](action-points.md), section 2.)
  - `EffectGained` gains an `amount` field, and the stored effect row keeps it. `normalize_survival_state` keeps only
    `kind` and `expires_at` today, so this is a document reshape (section 10).
  - A boost's kind is `boost:<target>`, a family beside `survival.EFFECTS`. Each function that filters effects by
    `EFFECTS` today learns the family, or a boost would never be read or ended:
    - `elapse` keeps and ends only `EFFECTS` rows;
    - `effects_now` and `effective_attribute` filter by `EFFECTS`;
    - `effect_gained` indexes `EFFECTS[kind]`.

    Boosts get their own path in each: kept, ended by their `expires_at`, listed, and gained with an `amount`.
    Attributes ignore them.
  - Checks read boosts for check kinds. Combat reads them for accuracy and defence.
  - A boost for the same target replaces a running one only when it is stronger.
  - It isn't tied to a fight: an hour outlasts any fight.
- **Cures.** `cure:sick` ends needs.md's timed `sick` effect (`EffectEnded`). Combat's `poisoned`, `bleeding` and
  `burning` have no cure in this plan, because nothing inflicts them today (`conditions.py` only ticks them). When
  something does, its cure goes through combat, which owns the fight's state (`CombatAdvanced`): the item rule
  proposes the cure, and combat applies it.

**How the effect is found:**

1. an author's `use` block;
2. the kind (`food` and `drink` nourish; a `bomb` throws);
3. the effect's words, whole words and phrases: "restores mana" → `restore:mana`; "sharpens the senses for a while" →
   `boost:notice`; "cures fever" → `cure:sick`.

A `potion` is `heal` only when its words say health or say nothing.

**Nothing used up for nothing.** A thing that can do nothing now is refused, kept, and takes no turn:

- a heal at full health with no wound;
- a restore at full;
- a cure with nothing to cure;
- a boost weaker than or equal to the one running;
- a `bomb` with no one named to throw it at.

Food and drink keep needs.md's own rule. Something that can't be used at all is refused as today, and World Forge
lists it for the author.

**Time and turns:**

- **In a fight:** every use takes the hero's action, as today. Combat owns the action. The item rule owns the effect.
- **Out of a fight,** by category:
  - a potion, a drink from a bottle, a herb: 1 minute;
  - food: 10 minutes;
  - the waterskin: 5 minutes.

### As built (phase 3, 2026-12-10)

- `rules/interactions/gear_uses.py` holds the effect list, its amounts at the five tiers, and how an effect is found.
  A used-up thing's snapshot carries its `use` (the effect and its amount at the instance's rarity). A row made
  before that is read from its definition, as it would be made now.
- **The words** are small closed lists: sickness words cure (`cure:sick`); a boost needs a marking word ("sharpens",
  "for a while") and a target's word ("senses" → `notice`); pool words restore ("mana", "stamina", "vigour"); heal
  words heal. A potion whose sentence says nothing heals; one whose sentence names nothing on the lists can't be used.
- **Boosts** are `boost:<target>` rows with an `amount`. Survival keeps, ends and lists them, and the play screen
  names them ("Notice +3"). Checks add the running one for their kind, and the fight adds `accuracy` to the hero's
  blows and `defense` against blows at the hero.
- **Tools** help a check while carried: the best one counts, +2, or +3 at rare and better. The roll's line names it
  first ("with your Fine Lockpicks and Burglar Ring"). A focus in the `tool` slot raises mana's factor by 10.
- **Version 32** keeps a stored effect's `amount`. Its upgrade keeps each effect row as `kind`, `expires_at` and
  `amount`.

## 9. Seeing and comparing gear

All from code, with no model call:

- **The item card** shows:
  - the kind and the rarity (its colour);
  - the numbers for the wearer now, and the full numbers with the level they come at ("damage 1-3 now, 5-16 at
    level 10");
  - the handling;
  - the properties and what each gives;
  - the use effect.
- **Comparison** is against what is worn in the same slot, by the numbers the hero gets now. It shows every gain and
  loss, never only "better". A shop's listing does the same, for an instance as it would be made now.
- **The hero sheet** shows the totals that fights and checks use, and where each comes from.
- **A loot line** names an item's rarity when it is uncommon or better.
- **The narrator is told structured facts:** an item's kind, rarity, properties and what each gives ("rare; quiet:
  sneak checks +2"). Its claims about gear are checked by subject (Q-14), so a common knife can't be called
  "legendary", and no item gains a property it lacks.

### As built (phase 4, 2026-12-10)

- `rules/interactions/gear_cards.py` makes, from code alone, an item's card (`card`), the comparison (`compare`), the
  sheet's totals (`sheet`) and the facts a line gives (`told`, `named`). The player view gives each carried thing its
  `card` and the campaign its `gear_sheet`; the item panel and the character card show them. The rarity colours
  the card's edge and its word.
- **Comparison** weighs a piece against what it would replace at the hero's level, a two-handed weapon's shield and
  a shield's two-handed weapon included. Damage reads "+2 damage" when both ends move alike, else "damage 2-6 (from
  1-3)". A tool with no numbers into an empty hand compares nothing.
- **The sheet** reads the fight's own sums (`fight.hero_parts`, which the fight now adds up from), so the totals
  shown are the totals fought with. Its checks are gear's part only (worn properties, the best tool, a running boost,
  armour's cost to a sneak), as `checks._gear_help` adds them; a check's rank and attribute are on the roll.
- **Lines that tell the narrator:** a loot line, a quest reward, a purchase and putting a piece on give its facts
  in brackets ("You take Fang Blade (rare blade; keen: accuracy +1) from the wolf"), when it is uncommon or better
  or has a property. A shop's listing gives an offer's facts and its comparison beside the price. The narrator's
  prompt is unchanged: the facts come in the turn's evidence.
- **The claim check** (`validation._unsupported_gear`): a rarity or one of keen, swift, warding and quiet, said of a
  weapon, armour, shield, helm, cloak or jewel in its own phrase ("your legendary knife", "a keen blade"; not "you
  stay quiet, dagger drawn"), holds only when the facts give that word to that kind. The facts are the turn's lines
  and, on every turn, those of what the hero wears (the request's `gear_facts`, common pieces too; the writer is not
  sent them). What the hero wears answers only for "your" (the hero's own); a piece the turn's lines speak of answers
  for any phrase of its kind. Another's keen knife, or "a swift dagger strike" (a deed), is not a claim. Words of a
  kind that often mean something else ("band", "plate", "staff") are not read.
- **Use** is offered for food and drink, the waterskin, and a used-up thing whose effect works now; a bomb in a fight.
- **From the first review:** drops of one kind from several creatures of a fight each drop (only a unique drops
  once); an upgrade tier always changes a number, going on to the next place in the band where one changes, and one
  that can change nothing is refused unpaid; a made unique is no site's reward again; the ask card's Give button
  finds a favour held as an instance; a worn piece sold, or a reserve worn with its pool's factor unset (a campaign
  upgraded wearing it), moves the pools (`survival.stale_factors`: the next hour, or the next change to what is
  worn, sets it); a legacy row keeps its rarity and what it says it does. From the second: a tier is weighed by
  the rows the hero reads now and as they grow, not rows below their level; a plain unique (a trophy) drops once a
  fight. From the third: a plain unique's snapshot says it is unique, so it is recorded as made (it dropped again
  in every later fight, reward or site); a unique is made one at a time; a unique named twice in one step (two
  quests ending together, a reward list) is made once; the improve line counts a property's strength. From the
  fourth: quests ending in one step share what they gave (`arrival.rewarder`, and the arrival's own loop), so the
  second quest naming a unique neither makes it nor says it; a plain unique's card says "unique".
- **The narration pilot** (Haiku low, 120 turns over three worlds, `docs/measurements/rpg-narration-gear-pilot-
  2026-12-10.json`): no turn failed, no writer answer repaired or refused for a material claim, contradictions 1 of
  120 (a person asking a price, not gear), correct speaker 96 of 98, near-duplicates 1 of 120.

## 10. What is stored, and existing campaigns

### Definitions in the world model

Each item's resolved kind, family, properties, handling, `use` effect, and where each came from are derived once:

- at World Forge launch;
- at bundle import;
- in the World Forge preview, where the author can change them.

Derivation is a pure function of the world and the item. A pick is seeded and named by purpose
(`foundation/core/determinism.py`). No model is called.

### The instance's snapshot

It is made with the instance, and carried on its row wherever it lives:

- `definition_id`, kind, rarity, level, slot, handling;
- the progression table (the authority), and the position, offset and base, kept for show;
- the properties with their strength by row, and the material;
- the use effect and its amounts;
- the value;
- the upgrade tiers;
- the fingerprint.

Play reads the snapshot and the wearer's level, and nothing else.

### Changes whose shape changes (no new change types)

- `ItemAdded` carries the snapshot, `definition_id` and `made`. Any change that puts a new instance on the ground or in
  a member's gear carries them too.
- `ItemImproved` carries the new instance's id and snapshot (section 3).
- `ItemRemoved` carries `definition_id` (section 3).
- `PopulationFolded` carries the made sellers' goods' definitions, built by the population rule (on `people[*]`,
  beside `offers`), so the reducer writes them into `world_model.item_definitions` without classifying anything.
  `CHANGE_WRITES` gains that path.
- `EffectGained` carries `amount` (section 8).
- `MaximumsChanged` is emitted on gear changes too, with its shape unchanged (section 5).

Mechanic owners:

- the item rule owns use, equip, unequip and the `reserve` maximums;
- combat owns handling and blows;
- checks own tool, property and boost bonuses;
- trade owns buying (`made`) and selling by value.

`MECHANIC_OWNERS` and `CHANGE_WRITES` gain what this adds.

### Purity

`project_equipment_stats` is rewritten as a pure read of the snapshots. It no longer writes into the document it is
given, and no longer adds `DEFAULT_STATS` to a worn weapon. Bare hands are the fight's own numbers. Phase 1's upgrade
removes the `equipment_stats` it left stored on companions.

### Document versions

There is one version per phase that reshapes the stored document, numbered when the phase ships. Party.md and
enemies.md number theirs from 30 in the order they ship, so this plan doesn't claim a number. A campaign upgrades
through each version in turn.

- **Phase 1's version:**
  - definitions in the world model;
  - snapshots, ids and `definition_id` on every row;
  - `uniques_made`;
  - the dead weight, capacity, encumbrance and durability fields gone (Q-216, Q-217): from `normalize_item_instance`,
    the projection and `fight.py`'s always-zero penalty. Stored rows don't hold them, except companions'
    `equipment_stats`.
- **Phase 3's version:** `amount` on stored effects.

### Phase 1's upgrade covers every place an item lives in a running campaign

- the pack (`inventory_state.items`) and its `equipment` slot map;
- the projection (`state.player.inventory`);
- what lies on the ground (`world_items.by_location`);
- members' inventories and equipment;
- every item in the campaign's world model (`world_model.items`), not only inventions, since these were built before
  definitions existed;
- the offers' item templates (`world_model.offers[*].effects.items_added`), which point at definitions;
- item inventions' rows in the lore layer (`lore_layer.entries[*].row`), which `session/lore_review.py` reads;
- the new `world_model.item_definitions` (kit, legacy, staple and population definitions) and
  `world_model.armour_caps`, which it writes.

How it treats each row:

- **Existing rows get the new gear, never weaker than today.**
  - **A row with a definition** (a world's, the kit's) becomes a normal instance with its kind, properties and
    progression table. Its level is the definition's authored level, else the greater of the definition's own level
    and the hero's level at the upgrade. A common sword bought at level 8 is a level 8 sword, as it would be if bought
    after the upgrade. A legendary held at level 2 is grown into. The Longbow of the Boreal Wind becomes a
    bow with `swift`, and the Cloak of the Owl gets `quiet`.
  - **Every progression row is raised to at least the numbers the row fights with today.** That includes today's
    `DEFAULT_STATS` addition (an Iron Dagger keeps at least 1-5) and any upgrade tiers already in its stats
    (`trade.improve` added them), whose count is kept as its tiers. So nothing gets weaker.
  - **A legacy row with no definition** gets a one-row table of the numbers it fights with now, at the hero's level.
- **Uniques.** `uniques_made` is seeded with every row's definition that is `unique` (by rarity or property),
  wherever the row is: the pack, the ground, a member's gear. A legendary a campaign already holds is never made
  again. Old data may hold two rows of one unique, or a stack of 2. The upgrade keeps them all, since nothing is
  lost. "One instance, of quantity 1" holds for instances made from then on.
- **Classification by name and category.** Stored rows don't name the engine catalog (`def:` ids appear in no
  stored row), so the upgrade classifies them as section 2 does.
- **Ids.** Each row takes the id its snapshot gives it, and the `equipment` slot map is rewritten to match. Rows that
  end up with the same id have the same snapshot, so they merge.
- **Worn gear stays worn, and owners stay,** except where the new rules forbid it:
  - a worn row whose new kind has no slot, or a different one, goes into the pack;
  - a two-handed weapon worn beside a shield keeps the weapon, and the shield goes into the pack.

  Nothing is lost.
- **Loads and saves never reshape a campaign.** Only the upgrade does.

**The engine catalog goes.** The kinds table replaces `item_catalog.py` and `items._SLOT_WORDS`, so no item names
remain in `rules/`.

## 11. Where items come from

- **World authors:** as today, with kind, level, properties and blocks optional.
- **Loot:** enemies.md section 11 owns which loot types drop and how often. This plan owns what a `gear` or
  `consumable` drop is: an instance of a fitting definition at the creature's level, with its rarity weighted by the
  creature's rank.
  - **A signature item** is legendary and `unique` unless its designer gave it another rarity. It stays `unique`
    either way.
  - Code makes its numbers.
- **The game master's inventions** (Q-219): the area call's item asks the model for words, a kind, a rarity, and at
  most one property from the lists. Code makes the numbers. This drops the model-given numbers in `inventions._item`
  and bumps the area prompt's version (section 14).
- **Shops:** a purchase makes an instance (section 3).
- **Party members** (party.md section 5): a member's gear is the same instances, read at the member's own level.

## 12. Carrying (decided: Q-216, Q-217)

The pack has no limit, and gear doesn't wear out. The dead fields go in phase 1's upgrade, along with the always-zero
`encumbrance_penalty` in the projection and in `fight.py`.

## 13. Tools, compasses and lights (decided: Q-214)

See section 6. Rules for the compass, the healer's kit, instruments and light are their own notes, later.

## 14. What this asks of other plans

Written into those notes on 2026-12-10: enemies.md (sections 6, 7, 11, 13, 16 and its scenarios), combat.md
(step D's distance section and scenarios), party.md (section 5, gear) and economy.md (a new "Planned" section).

- **Enemies.md:**
  - **Weight.** Its section 11 drop rows carry "value, weight and rarity", but Q-216 removed weight, so its drop rows
    drop it.
  - **Signature items.** A signature item's rarity is its designer's, and it is always `unique` (section 11).
  - **Levels.** Instance levels read its regions' danger bands once its step 3 builds them. Until then this plan uses
    the hero's level.
  - **The area prompt.** Both plans bump `rpg.game_master.area`. Whichever ships second takes the next version and
    keeps the other's change.
  - **Materials.** Its `resists` use this plan's material list (section 5).
- **Combat.md, step D:**
  - it defines a melee weapon of range 2: it strikes an engaged foe, and on the grid reaches 2 squares;
  - it builds `throw` (Q-220);
  - when it adds poison, bleeding or burning, it applies their cures (section 8).
- **Party.md:**
  - a member's "one trinket" is a ring or an amulet;
  - `CompanionEquipped` checks fingerprints on merge;
  - a member's gear is read at the member's level.
- **Economy.md:**
  - selling pays `price_fraction` of an item's value when no offer here names it, and a bought item's value is the
    offer's price (section 4). The balance simulation's purse band is its gate;
  - an upgrade recipe's `per_tier` is no longer read for new instances: a tier is 1/8 of a position.
- **Enemies.md, drops' value:** a trophy's or material's value is its drop definition's, set by code from the
  creature's level and rank when the drop is defined, not stored on each instance. Plain-id drops then always merge.
  Its `item:drop:*` definitions go in `world_model.item_definitions` (origin `drop`), not `world_model.items`, so
  they need no exclusion from site rewards.

## 15. Gates

**Unit tests:**

- every starter-world, Aurelia and Vesper-9 item, and every engine kit and staple item, derives the expected kind,
  family, properties, numbers and effect (section 0's table becomes a test);
- the band formula at each level, the position, offsets and rounding;
- least damage never above the most;
- the kinds' first levels;
- authored numbers as a ceiling;
- unknown rarities;
- the bonus band;
- comparison text;
- each use effect at all five tiers;
- a tool's help on a check;
- the pure projection.

**The ambiguous cases, each a test:**

- **Classification:**
  - a name matching two kinds ("Hammer Sword", "throwing knife", "Hand Axe");
  - two properties ("Band of Keen Senses");
  - "Keenleaf" matching nothing;
  - "Focus Wand" not taking `reserve`;
  - an authored kind against its type;
  - a world word outside the family ("staff" on a `weapon`);
  - a `quest` named "...Blade" staying a quest item;
  - a made seller's "Rope" (`goods`) staying a curio.
- **Instances and ids:**
  - two instances of one definition at different levels, which don't stack;
  - one definition at one level with two snapshots (before and after a table change): different ids, and they never
    merge in the pack, on the ground or when picked up;
  - a quest reward made at the quest's level satisfying `hold` and `give`, and refused for sale;
  - an upgrade of one of two daggers in a stack, which improves only that one.
- **Uniques:**
  - a unique boss item dropped on the ground and not picked up, with its boss fought again: made once;
  - a fight whose loot would name one unique twice.
- **Numbers and bonuses:**
  - an over-level item at every wearer level from 1 to its own, against its progression table, and the same numbers
    after a budget-table change;
  - three sources for one check (section 5's example: +5);
  - two boosts for one check (the stronger works), and for two checks (both work);
  - a weapon with `swift`, `warding` and `keen`;
  - every property on a kind the compatibility table refuses;
  - a ring with `reserve:mana` equipped, then taken off: mana's maximum rises, then falls;
  - the same ring through an hour of needs and a meal: the reserve stays;
  - a full heavy set at every level from 1 to 30, common and legendary: its total armour against the creatures'
    least `damage_max`, before and after the cap.
- **Using things:**
  - a potion drunk in a fight, which takes the action;
  - a potion at full health, kept with no turn;
  - a bomb with no one to throw it at: refused, kept, no action.
- **The grid and selling:**
  - a polearm striking 2 squares away on the grid;
  - selling a found sword with no offer here, which pays a share of its value;
  - buying a sword, a made seller's goods and a staple in one town and selling each in another, repeated: the purse
    never grows.
- **Definitions kept apart:** no site reward, favour, lore entry, profile prompt, dialogue plan, scene item or memory
  names a kit, legacy, staple or population definition, and a site's seeded reward is the same as before phase 1.
- **The cap:** a budget-table change leaves a running campaign's armour totals as they were.
- **Ids and the waterskin:**
  - two trophies of one definition from creatures of different levels: one stack;
  - potions bought at hero levels 2 and 5: one stack;
  - the waterskin keeps `item:waterskin` through phase 1's upgrade, and drinking, refilling and buying full skins
    work as before;
  - a quest's `give`, an ask's favour and a gift memory, read from `ItemRemoved.definition_id`.

**The document upgrade**, unit tests and a PostgreSQL test on the scratch database:

- an old campaign with engine-kit rows, Aurelia's authored gear, a tiered upgrade, an invention, things on the ground,
  a member's gear, a worn Gateborn Compass, a held Ashen Oathblade and a bow worn beside a shield loads and upgrades;
- every worn item stays worn, unless section 10 sends it to the pack. Owners and places stay. No row fights worse than
  before. The Oathblade is in `uniques_made`;
- then it saves, loads again and saves again, and the second save equals the first.

**The suites:**

- the RPG Python suites;
- the playthrough suite, with new scenarios: drink a mana potion, chew keenleaf before a `notice` check, wear an epic
  bow at level 1 and grow into it, pick a lock with lockpicks, sell a found sword;
- the published-world golden (`src/tests/characterization`), with its diff explained in the commit;
- the balance simulation (section 7);
- architecture lint and metrics at 0: no item names in `rules/`, no unseeded picks, no `uuid4` in ids.

**Model gates:**

- the narration gate, since the narrator's prompt gains structured item facts, with a Q-14 claims test (a
  "legendary" claim about a common knife is caught);
- the area-call gate, for Q-219's prompt.

**The web app (phase 4):**

- the regenerated API contract (`edge/api/hermes_web_contracts.py` and its generated types);
- `npm --prefix web run build` and the typecheck;
- component tests for the card, the comparison and the sheet.

## 16. Phases

1. **Kinds, definitions and instances:**
   - the kinds table, families, handling and matching;
   - the engine kit table;
   - definitions in the world model;
   - instances with `definition_id`, levels, ids, fingerprints and merge checks;
   - the readers moved to `definition_id`;
   - bands, positions and the progression table (after Q-222);
   - values and selling by value;
   - `uniques_made`;
   - the pure projection, and the catalog and dead fields gone;
   - its document version and upgrade.

   Fights read the snapshots. This fixes section 0's table for gear on its own.
2. **Properties:**
   - the compatibility table and activation;
   - the bonus band and stacking;
   - `reserve` through the pool factors;
   - properties read by combat and checks;
   - the grid's melee reach.
3. **Used-up things and tools:**
   - the effect list at five tiers, with boosts' `amount` and its document version;
   - nothing used up for nothing;
   - time by category;
   - tools' help;
   - the focus.

   `throw` was built with [ammunition.md](ammunition.md).
4. **The play screen:** cards, comparison, the sheet's totals, loot lines, and the narrator's structured facts, with
   the narration gate.
5. **Sources:** loot and the game master's inventions, after enemies.md's decisions and with its area prompt version.

## 17. Owner decisions, and open questions

Decided by the owner on 2026-12-10. Every question took its recommended answer (roadmap §7):

- **Q-210. The kinds:** section 2's kinds and handling. A kind is added only for different mechanics, not different
  words.
- **Q-211. How a kind is found:** section 2's order, with a world's words before the engine's inside the family.
  Nothing matched gives the family's plain kind or a `curio` (first named `trinket`), with a warning. No model.
- **Q-212. Rarity:** five tiers, the formula, and the property counts. The formula's level term and step size were
  replaced by Q-222.
- **Q-213. Gear above the hero's level:** worn, growing into full strength by a progression table.
- **Q-214. Tools:** help while carried, with the best tool for a check counting. Tools with no rule get none for now.
- **Q-215. Materials:** one shared closed list, to which a world may add its own.
- **Q-216. Carrying limit:** none, with the dead fields removed.
- **Q-217. Durability:** none, with the field removed.
- **Q-218. Snapshots:** an instance keeps its progression table and value when the tables are tuned.
- **Q-219. The game master's items:** words, a kind, a rarity and at most one property from the model. Code makes
  every number.
- **Q-220. Thrown things:** waited for combat's step D; built with [ammunition.md](ammunition.md), 2026-12-19.
- **Q-221. Showing the numbers:** exact numbers now and at full strength, and every gain and loss.

Decided by the owner later on 2026-12-10, each the recommended answer:

- **Q-222. Numbers inside the level budgets:** (b). Each item's numbers are read from its slot's band at its level.
  Rarity, "+N" and upgrades set its position, and the kind its offset. The formula's level term is dropped. Q-212's
  tiers and property counts, and Q-213's growing into gear, stand (section 4). Option (a), keeping +1 steps and
  retuning the budgets, was not taken.
- **Q-223. Cloaks, rings and amulets:** yes. One of uncommon or better always has at least one property. A common one
  stays clothing or jewellery (section 5).
