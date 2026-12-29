# Enemies: where they live, how common they are, their levels, ranks, bosses, loot, and the game master's own

Status: **plan, 2026-12-10, seventh draft, agent-reviewed (satisfied).** The owner asked for it. The second draft added, at the owner's request,
levels, loot types, ranks, bosses and creatures designed by the game master. Nothing here is built. The numbers are
first values for the balance simulation to tune, not owner decisions. Q-186 to Q-193, Q-199 to Q-201 and Q-204 are
decided (2026-12-10); Q-194 to Q-198, Q-202 and Q-203 are open.

**Review round 1** (forwarded by the owner, 2026-12-10, of the first draft): approve the direction, with changes.
All of them are taken:
- a creature's habitats are two lists, terrains and site kinds, checked by one shared rule (section 2);
- choosing a creature is ordered, and a level never overrides a habitat (section 3);
- creatures have an encounter weight and a context (section 3);
- a site's ending is chosen by an exact order, and need not be a creature (section 4);
- creature definitions are kept apart from the creatures met (section 5);
- ranks change behaviour, not only numbers, and solitary creatures have no alpha (section 8);
- an encounter's experience is the encounter's, not the sum of its creatures' (section 9);
- a group's size comes from the creature's habits; the danger budget only trims it (section 12);
- a creature the game master designs can't get around the habitat rules (section 13);
- existing campaigns keep what was already made (section 16);
- the balance simulation gains the review's measures (section 17);
- the build order follows the review's (section 18).

The review also answered the first draft's questions. The owner adopted its answers on 2026-12-10; they are the
decisions in the table at the end.

**Agent review, round 1** (of the third draft, against the code): not satisfied. Taken in this draft:
- a document version for each step that changes the stored shape (section 16);
- the danger budget defined for groups, ranks, champions and bosses, with worked numbers (sections 7 and 8);
- levels clamped, with a defined fallback when nothing fits (sections 3 and 7);
- terrain and site kinds read from the map atlas's `land`, not a second copy (sections 1 and 4);
- creature designs removed from wayside specials and story acts, which settled decisions forbid (Q-87,
  main-story.md); a new question asks about it (Q-204);
- today's wayside described correctly, and its cards checked against the place (section 2);
- leaders, tactics, the `kin` trigger and who never breaks aligned with combat.md step D, which is updated with this
  plan (sections 8 and 12);
- an order between context, rank and behaviour, and what ranks do before step D (section 8);
- unique and boss creatures never stand in for a rank; the Icefang Alpha is the north's master (sections 8
  and 14);
- who owns what: one composing function, where a room's encounter is kept, the hunt action, the new section and its
  one change type (section 15);
- nothing on the turn path waits for a model: champion names and drop names come from stored data or code (sections
  8 and 11);
- the smaller points: state listed, a master in a region with no pressure, the experience cap's order, the balance
  bands named, `creature_findings` on base numbers, settings rows, "talks" made a rule, World Forge's free-text
  habitats mapped.

**Agent review, round 2** (of the fourth draft): not satisfied; nine of round 1's findings fixed. Taken in this draft:
- unique means a unique threat, a boss or a `unique` mark, never "a quest's target", so the cellar rats and a
  pressure's hunted creatures still fill rooms and groups (section 8);
- an invented place or room gets `land` when it is folded in, so the game master's sites have a terrain (section 1);
- regions' bands count from the first region with wild places, walk the world model's `routes`, and are stored once,
  under a new `region_play` key that leaves the `regions` readers alone (sections 7 and 16);
- the Icefang Alpha keeps its level, and the north gets a lair its bounty points to (sections 10 and 14);
- `passing` is a confronted fight that can be left freely (section 3);
- the version table's order fixed: habitats from traits first, groups with composing (section 16);
- `EcologyAdvanced` in `CHANGE_WRITES`, and a flag for the last encounter's champion (section 15);
- an author's site kind first; drop items never a site's reward; a definition's numbers, whoever wrote them, are its
  numbers at its level, and the cost is always the formula's (sections 4, 11, 7);
- combat.md's flee threshold and settings.md's Hostile encounters row updated.

**Agent review, round 3** (of the fifth draft): not satisfied; ten of round 2's findings fixed. Taken in this draft:
- a unique creature with no lair or `defeat` step in the campaign's copy is met as today, so existing campaigns keep
  the Icefang Alpha's fight and lever (section 8);
- a master is linked to its own lair (`region_play.master`: creature and lair), designed together, and its lair's
  allowance isn't checked (sections 4, 10, 13);
- the cost counts a creature's toughness against its band (section 7);
- `land.site` keeps atlas words; the plan's kinds stay in `play.site.kind` (section 1);
- stale keys fixed; a passing encounter ends `let_pass` (sections 3, 10, 16).

**Agent review, round 4** (of the sixth draft): **satisfied**. Its six minor points are taken in this draft: an
authored lair is a plain place; a designed master is folded before its lair; tough champions and bosses are lowered a
level until they fit; `let_pass` is a new end with its own label; a room's kind is read through its site; a repeated
sentence removed.

**Agent review, round 5** (of the owner's Q-187, Q-199, Q-201 and Q-204 additions): **satisfied**. Its minor points
are taken: what "learned" means and which rules record it; the bestiary reaches the web only as a derived view; what
a portrait needs beyond "as an interior design"; Q-187's nudge stated exactly and its examples corrected; Q-204's
card check and the sibling notes.

Related notes: [encounters.md](encounters.md) (behaviour, the road, wayside encounters), [combat.md](combat.md)
(the fight, and the planned combat depth: tactics, morale, distance), [party.md](party.md) (build steps C and D),
[maps.md](maps.md) (the atlas and a place's `land`), [needs.md](needs.md) (foraging, food), [settings.md](settings.md),
[progression.md](progression.md), [main-story.md](main-story.md).

## The problem

A fight is decided well: behaviours, weaknesses, talking down, slipping past, and a danger budget by level. But the
enemies themselves are thin:

- **Few kinds.** The starter world has 8 creatures, mostly bandits and wolves. Aurelia has 5, including its boss.
  Vesper-9 has none.
- **No habitat.** Only a dangerous road chooses a creature that belongs where it is met:

| Where met | How it is chosen today | Matches the land |
|---|---|---|
| A dangerous road (`rules/pressures.py` `road_encounter`) | one creature the region's pressure names as a lever (`defeat:<creature>`) | yes, by way of the pressure |
| A site's room (`rules/exploration.py` `build_site`) | one non-boss creature of the world that fits the hero's level, seeded by the site; the room keeps its `creature_id` | no: a cave and a crypt draw the same |
| "I attack the Wolf" (`rules/combat/fight.py` `_met_here`) | the named creature, anywhere wild | no: the snow wolves can be fought on the warm road |
| A wayside "others' fight" (`rules/wayside.py`) | one side may be one to three creatures of the world's bestiary, named by the game master's card for the whole region | not checked against the place |

  A wayside hostile band is people (strangers with numbers by `band_rank`), not creatures.
- **One level.** A creature has a single level, from the world's threat rating (`threat_stats` in
  `genesis/worlds/published_world_setup.py`: low 1, medium 3, high 5, extreme 8). It never grows. Regions have no
  level of their own: the danger budget follows the hero alone (`rules/budgets.py`).
- **No ranks.** Every wolf is the same wolf.
- **Bosses only where written.** A boss fights in phases, can bar escape (`no_escape`), keeps part of its wounds when
  left, and never breaks, but there is one only where a world names one, or in a site's last room when the game
  master names one.
- **Loot is a short list.** A creature drops what its definition lists: world items, each on a chance. Beasts drop
  no hide or meat. A creature the game master invented drops nothing. Beaten people yield nothing (combat.md).
- **The game master's creatures are half there.** The area fill (`narration/game_master/area_call.py`, prompt
  `rpg.game_master.area` v1) already invents one to three creatures for each area, but the model gives the numbers
  (level, health, damage, defence) and code only checks them against the level's budget (`creature_findings`);
  where the creature lives is not kept; it has no kind and no loot (`rules/inventions.py` `_creature`).
- **Data made, then dropped.** World Forge asks for a creature's `region_ids` and `habitats`
  (`genesis/forge/world_forge_domains.py`, free text such as "a contested travel route") and a `habitat` text
  (`genesis/forge/runtime_materialization.py`). No rule reads either.

## The aim

**What the player experiences.**
- Each region has its own ecosystem, and the land tells the player what they may meet: wolves and boars in the
  forest, bears and bats in a cave, the restless dead in a crypt, bandits on the road.
- Some creatures are common and some are rare. The same wolves may be hunting, guarding their den or scavenging by
  the road, and they behave accordingly.
- The north is harder than the road out of town, and the player can feel it.
- A wolf pack has young wolves, elders and an alpha that leads them. Rarely, a named champion appears.
- Every wild region can have a master in its lair, and beating it calms the region. A site always has an ending, but
  not always a monster: it may be a trap, a hazard or a person.
- A wolf leaves a pelt and meat, a bandit leaves coin and a knife, a crypt's dead leave old relics.
- New lands bring new creatures, because the game master designs them ahead of the hero, inside the same ecosystem
  rules.
- Naming a creature that doesn't live here is answered in the game's words: "No wolves here. They keep to the
  forest."

**Who decides what.**
- **The world's author, or World Forge,** writes creatures, where they live and how common they are.
- **The game master** designs new creature types and region masters, **in words only**: names, descriptions, and
  choices from closed lists. It is never called on the turn path.
- **Code decides** every number (level, health, damage, defence, experience, loot chances, prices), which creatures
  are met, how many, at what rank and doing what, and every name a turn needs when no stored one exists.
- **The narrator** only phrases the fight's log.

## 1. Terrain: what the land is

- The **habitat terrains** are a closed list (Q-186): `road`, `fields`, `forest`, `jungle`, `hills`, `mountain`,
  `snow`, `volcanic`, `swamp`, `desert`, `coast`, `water`, `underground`, `ruin`.
- **They are read from the map atlas, not stored twice.** Every world has an atlas (authored, or derived by
  `world/map_atlas.py`), and every world-model place keeps its ground under `land` (`place_fields`: the atlas's
  `kind`, `site`, `setting`, and its region's `terrain`), which foraging already reads (`rules/survival.py`). A pure
  function, `terrain_of(place)`, maps it in this order:
  1. the place's own `habitat_terrain`, when its author wrote one (world-authoring.md gets the field);
  2. `road` for a wild place with no atlas `site` whose name is a road word ("road", "track", "trail", "highway");
  3. the atlas `setting`: coast → `coast`, river and lake → `water`, hills → `hills`, mountain → `mountain`, forest →
     `forest`, swamp → `swamp`, desert → `desert`. `plain` is the atlas's setting for a place its lore says nothing
     of, so it yields to the next step (a plain in the tundra is snow; in a temperate region, fields) (built, step 1);
  4. the region's atlas terrain (`land.terrain`, which `place_fields` copies from the region onto each of its places):
     temperate → `fields`, forest → `forest` (or `jungle` when the region's name says
     "jungle" or "rainforest"), mountain → `mountain`, desert → `desert`, volcanic → `volcanic`, swamp → `swamp`,
     tundra → `snow`, coast → `coast`, urban → `ruin`;
  5. otherwise `fields`.

  `underground` comes only from an author's `habitat_terrain` (a world whose wild places are tunnels, as Vesper-9's
  would be). The words matched are generic, as `derived_behaviour`'s are (AL021).
- **Invented places get `land` too.** Today `land` is written only at launch and by the needs upgrade; a place or a
  site's room the game master invents has none (the reducer's `_play_invention`). From step 1, the invention fold
  (`rules/inventions.py`, the place family) puts `land` in the new place's row: its region's terrain (from any place of
  that region that has `land`), the setting of the place its first road leads from, and for a site the atlas's word
  for its kind in `land.site` (crypt → dungeon, lair → cave; cellar and sewer none; the others as they are), so the
  readers of `land` (foraging) see only atlas words; the plan's kind stays in `play.site.kind` (section 4). A site's
  rooms take their site's `land`. Rooms that had none start foraging by their site's ground, a change the golden's
  diff explains. A place still without `land` (an older invention) reads its region's
  terrain the same way, at read time.
- Towns and indoor places have no terrain. Creatures are still not met there (`routines.is_wild`), apart from a
  quest's own (the cellar rats), as today.

## 2. Habitats: where a creature lives

- A creature definition gains `habitats`, with two lists:
  - `terrains`: the habitat terrains it lives in. It may be empty: a skeleton lives in crypts and ruins and needs no
    outdoor terrain;
  - `site_kinds`: the kinds of site it lives in (section 4). It may be empty.
- It may also name `regions`: region ids it is restricted to. With no regions it can live in any region.
- **One shared rule, `lives_at(definition, place)`,** answers whether a creature lives at a place. Every rule that
  chooses a creature calls it:
  - **outdoors** (a wild place that is not a site): its `regions`, if any, include the place's region, **and** its
    `terrains` include `terrain_of(place)`;
  - **in a site**: its `regions`, if any, include the site's region, **and** either its `site_kinds` include the
    site's kind **or** its `terrains` include the terrain around the site (`terrain_of` the site's place, which never
    reads the site itself). A cave bear (terrains: mountain, forest; site kinds: cave) lives in a cave in a forest
    region and in the open forest. A bat (site kinds: cave) lives in any cave;
  - **a creature whose habitats name nothing** lives anywhere wild and in any site, as every creature does today.
- **Where habitats come from** (a bestiary row writes them as `terrains` and `site_kinds`, beside `regions` and
  `unique`; built, step 1):
  - the author, or World Forge (its prompt now asks for values from the closed lists; its older free-text
    `habitats` are mapped by their words, and dropped where no word fits);
  - otherwise derived from the creature's kind (section 6) and its traits: "hunts in the brush" → terrain `forest`,
    "lives in cellars" → site kind `cellar`, "frost on its breath" → terrains `snow` and `mountain`;
  - for a creature the game master designs, its design (section 13), restricted to its region.
- **Who calls it:**
  - `_met_here`: "I attack the Wolf" works only where wolves live, or where a quest sends the hero. Elsewhere it is
    refused in the game's words, naming the creature's habitat, and no turn is taken (Q-193);
  - **the hunt** (Q-193): "I hunt for wolves", "I lure it out", "I look for the bear" searches where the hero is
    and finds only what lives there (section 15);
  - the road (`road_encounter`): a pressure's creature must also live where the hero has arrived;
  - a site's rooms and its ending (section 4);
  - the wayside: the call's prompt is given only the creatures that live somewhere in the region, the world's and
    those the game master designed for that region (Q-204); code refuses a
    card whose creatures live nowhere in it (`fold_card`); and when a card is drawn (`due`), a card whose creatures
    don't live at the place the hero has reached is passed over, staying in the deck for a place where they do.

## 3. Ecology: how common, and what it is doing

- **Encounter weight.** A creature definition gains `encounter_weight`, how common it is where it lives: 1 very
  rare, 3 uncommon, 6 common (the default), 10 very common. The author sets it, and World Forge gets the field. A
  pick among creatures is a seeded draw weighted by it. A boss and a master have none: they are placed.
- **Choosing a creature.** Every rule that chooses one calls `compose_encounter` (section 15), which follows this
  order:
  1. the creatures that live here (`lives_at`), leaving out the ones that never stand in an encounter (section 8:
     unique creatures, except where a rule names them); in a site, first those whose `site_kinds`
     name its kind, and only if there are none, those living in the terrain around it;
  2. of those, the ones whose cheapest composition (section 7) fits the hero's danger budget; one is drawn by weight;
  3. if some live here but none fits: the one whose cheapest composition is the least over the budget is met,
     if it is at most **one rank's step** over (its cost at most 1.4 times the budget, the step from normal to elder,
     section 8). This is Q-188's "nearest rank, at most one rank off";
  4. otherwise nothing is met, and the place is quiet (Q-188). No creature is made for the moment; the gap counts
     toward the region's next top-up by the game master (section 13).

  A level never overrides a habitat: a low-level cave is never filled with forest wolves.
- **Context.** A creature met is doing something, from a closed list. `compose_encounter` chooses it from the place,
  the creatures and the group, seeded by the encounter:

| Context | When | What changes |
|---|---|---|
| `hunting` | the wild, by default | acts first in the first round on a seeded 1 in 3 (as `ambushes`) |
| `defending` | a `lair`, or a creature whose behaviour is `guards` | never tries to flee; doesn't pursue past its place (as `guards`) |
| `protecting_young` | a group with a young member (section 8) | its adults never try to flee while a young one stands |
| `scavenging` | beasts and vermin at a place on a road or beside a camp | can be driven off by intimidating at moderate difficulty (13), without speech; tries to flee below half health |
| `passing` | a seeded 1 in 5 in the wild, for creatures that don't `ambush` | it is still met as a confronted fight (as the road's today), but before any blow the hero may go on: breaking away always succeeds, with no roll and no parting blow (the absence of a roll and parting blows is as from `guards` today, though that ends as the hero fleeing), and ends it `let_pass`: not won, no experience, no loot. `let_pass` is a new end the readers that list ends by name learn (`outcome_facts`: "Let pass"; the narrator's line in `exchange_lines`) |

  Driving off a scavenger is an exception to the talking-down rule, which today needs every foe to speak (`_avoid`
  in `fight.py`): when every foe is scavenging, intimidating needs no speech. The narrator is told the context.

## 4. Site kinds, and how a site ends

- The **site kinds** are a closed list (Q-186): `cave`, `mine`, `crypt`, `ruin`, `camp`, `lair`, `tower`, `cellar`,
  `sewer`, `grove`.
- **Where a site's kind comes from**, `site_kind_of(place)`. A site's room is read through its site (`site_id`), so a
  sewer's room is in a sewer even though its `land.site` holds no atlas word:
  1. an author's `site_kind` on the place;
  2. an explored site's own `kind`, which the game master gives with the site beside its free-text `theme` (stored
     with the site in its invention, `play.site.kind`); a kind outside the list is refused, and one is derived from
     the theme's words;
  3. the place's atlas `site` (in `land.site`): ruin, cave, grove, tower, camp and mine map to themselves; dungeon →
     `crypt`; landmark, pass, port, lake, shrine and forest are not site kinds (the place is outdoors).
- **Rooms** are composed by section 3's order when the site is built, and each room keeps its encounter (section 15).
  A room of a site where nothing lives holds a hazard (`build_site` already lays hazards) or is empty.
- **The ending.** Every site ends in its last room, chosen in this order:
  1. the boss the author or the game master named (`boss_id`), if it lives there and fits the site's boss allowance
     (section 7), checked after it is raised to `boss`; when `boss_id` is its region's master in its own lair, the
     allowance is not checked (section 10);
  2. the encounter of a quest that sends the hero here;
  3. the family met most in the site's rooms, not counting solitary ones (ties by id): its strongest rank that fits
     the site's boss allowance once raised to `boss`;
  4. the strongest creature that lives there, solitary ones included, raised to `boss`, if it fits the allowance;
  5. otherwise an ending that is not a creature: a `camp` or `tower` ends in a person (a band's leader, numbers by
     `band_rank`); any other kind ends in a trap or hazard, one final check with the site's reward behind it.
- A camp's rooms are people (a band, by `band_rank`), not creatures, when no creature lives in camps.

## 5. Definitions and the creatures met

- **A creature definition** is the reusable template: its name, kind, archetype, habitats, regions, encounter weight,
  level range, group, family, behaviour, weakness, resists, loot, champion names, and for a boss its phases. It lives
  in the campaign's copy of the world, or in its inventions when the game master designed it (section 13).
- **A creature met** is one participant in one fight (`combat_state.participants`, as today): the definition it came
  from, its level, rank, affixes, context, whether it `leads` its group, its name if it is a champion, its numbers and
  its status. `compose_encounter` makes it; `instantiate_campaign_creature` turns it into a participant.
- Many creatures met share one definition, and a pack can mix ranks. An elder wolf needs no definition of its own.
  The fight's log says exactly what was met, and rewind and replay read the stored encounter, never compose it again.
- Once made, a creature met keeps its numbers. Neither the game master nor the narrator can change them.

## 6. Kinds of creature: what it is, and how it fights

Two closed lists (Q-202). Each gives defaults that an author or the game master can override with choices. Code turns
them into numbers.

**Kind**: what the creature is.

| Kind | Talks (`speaks`) | Breaks (morale) | Usual habitats | Usual loot (section 11) | Rank words (section 8) |
|---|---|---|---|---|---|
| `beast` | no | yes | forest, hills, fields, mountain, snow; lair, cave | trophy, provisions, material | Young, Elder, Alpha |
| `vermin` | no | yes | swamp; cellar, sewer, cave | small trophy | Young, Elder, Alpha |
| `humanoid` | yes | yes | road, hills; camp, ruin, tower | coin, gear, provisions | Green, Veteran, Leader |
| `undead` | by its lore | never | ruin; crypt | relics, old coin | Lesser, Greater, Lord |
| `construct` | no | never | ruin; tower, mine | material | Lesser, Greater, Prime |
| `spirit` | by its lore | yes | forest, ruin; grove | essence | Lesser, Greater, Prime |
| `elemental` | no | never | mountain, snow, volcanic, desert | essence | Lesser, Greater, Prime |
| `aberration` | by its lore | yes | underground; cave, ruin | trophy, essence | Lesser, Greater, Prime |
| `plant` | no | never | forest, jungle, swamp; grove | material, provisions | Young, Elder, Ancient |
| `dragon` | yes | never | mountain, volcanic; lair | coin hoard, signature | Young, Elder, Ancient |

- "Talks" is today's `speaks`. "By its lore" is `derived_speaks` (`published_world_setup.py`): true only when its
  name or traits carry a speaking word. An author's `speaks` wins.
- "Never" breaks means it never tests its nerve once morale is built (combat.md step D).
- The kind derives from the creature's name, traits and lore when a world gives none, as behaviour is derived today,
  with generic words only; a creature no word fits is a `beast`. Such a beast by default talks by its lore, not
  by the table (the Hollow Archon keeps its speech), and its company is derived without a kind.
- A definition whose habitats name nothing gets its kind's usual ones, and also the terrains of the regions the
  world already places it in: those it keeps to (`regions`), and those whose pressure has a lever asking for it
  to be defeated. A creature a world already sends somewhere still lives there (`ecology.kind_habitats`).
- As built (step 9): the same holds for a creature whose own habitats name something but no place of a region it is
  sent into. The Market Road's Bandit Brute keeps to camps, and its trade road has none; it gains the road's terrains.
  A pressure's side quest hunts only a creature that lives somewhere of the world. A creature of the ruins (terrain)
  also lives in a ruin site (Aurelia's Glass Wight at the Moonroot Ruins). The playthrough found both: a hunt for the
  Brute could never be finished, and the balance simulation's player tried it for 400 turns.

**Archetype**: how it fights. These change the level's base numbers (section 7):

| Archetype | Health | Accuracy | Damage | Defence | Other |
|---|---|---|---|---|---|
| `brute` | ×1.3 | −1 | +1 | −1 | |
| `skirmisher` | ×0.8 | 0 | 0 | +2 | initiative +3 |
| `striker` | ×0.9 | +1 | +2 | −1 | |
| `guardian` | ×1.2 | 0 | −1 | +1 | armour +2 |
| `ranged` | ×0.8 | +1 | 0 | 0 | attacks at range (combat.md step D, section 3) |
| `swarm` | ×0.5 | 0 | −1 | −1 | met in numbers (section 12) |

The default is `striker`. Until combat depth's distance is built, `ranged` fights as `striker` does.

## 7. Levels, numbers and the danger budget

- **A creature type has a level range** (`levels`: lowest and highest), not one level:
  - an author may write it;
  - a world that gives one level L gets max(1, L − 1) to L + 3; one that gives only a threat gets the threat's level
    the same way;
  - every level is at least 1 and at most the world's highest level (`MAX_LEVEL`);
  - a boss and a master have one level (section 10).
- **A region has a danger band** (`danger`: lowest and highest level):
  - an author may write it, in the world model's new `region_play` key (section 16), and World Forge gets the field;
  - otherwise it is derived **once**, at launch or by step 3's upgrade, and stored there: walking the world model's
    `routes` (hidden places included, so a place found later changes nothing), the regions nearest the opening that
    have wild places are 1 to 3, and each further step of regions is 2 higher at both ends, capped at `MAX_LEVEL`. In
    the Market Road the town has no wild places, so the Trade Road is 1 to 3.
  - gear-and-items.md reads the band too: a purchase makes its item at the band's low end (its section 3). Until this
    plan's step 3 builds the bands, that plan uses the hero's level.
- **The level a creature is met at**, `level_for`:
  1. start from the hero's level;
  2. clamp it into the region's danger band. If the clamp moved it (the hero is outside the band), a seeded choice
     of 0 or one step toward the hero's level, which may leave the band by that one step; if not, no nudge (Q-187:
     the bands stay, nudged a little toward the hero);
  3. clamp it into the creature's range, and then into its rank's part of the range (section 8). When the rank's part
     is empty (a range of one or two levels), the whole range is used. The creature's own range always wins: a
     creature that lives in the region is met at a level it has, even outside the band;
  4. if the result doesn't fit the budget (below), section 8's rank lowering and section 12's trimming apply, and
     then section 3's choosing order.

  Example: a creature of range 2 to 7, in a band of 1 to 3, is met at 2 or 3 by a hero of level 1 to 3, and at 3 or 4
  by a level-5 hero; in the north's band of 7 to 9, a level-5 hero meets it at 6 or 7.
- **A definition's numbers**, whoever wrote them (an author's play section, or `threat_stats` at launch, as today),
  are its numbers at its written level; there is no "authored" flag to read.
- **Numbers come from the level.** A creature's base numbers at a level are the middle of that level's `creature`
  band (`rules/budgets.py`: health 6 + 4.5 × level, top damage 3 + level, defence 9.5 + 0.75 × level). A group's
  members after the first use the `group_member` band instead (0.6 of health and damage, `GROUP_SHARE`). The
  archetype (section 6) and the rank (section 8) change them from there.
  - At other levels a definition's numbers scale by the curve's ratio between the two levels, so an author's tough
    wolf stays tough.
  - `creature_findings` checks the base numbers, before the archetype and rank change them.
- **What an encounter costs.** A creature met costs 25 × its level × its rank's cost (section 8) × its toughness: its
  definition's health against the middle of its written level's band, between 0.5 and 2 (a creature at the band's
  middle is 1). A definition's stored `budget_cost` (today a copy of its `xp_value`) is not read for it. A group's members after the first cost half
  (`GROUP_COST`, 0.5). An encounter fits when its cost is at most the hero's `danger.high` (35 × level + 40).
  - Worked, for creatures at their band's middle: a level-3 hero's budget is 145. A normal level-3 wolf costs 75, a second 37.5, a third 37.5: 150, so a pack
    of normals is two, but a normal with two young level-2 wolves (15 each) is 105, so a pack of three.
  - At level 9 the budget is 355. The Icefang Wolf has 70 health against the band's 46.5, a toughness of 1.5, so at
    level 9 it costs about 338 and comes alone; a second would make 507 (its written `xp_value` of 320 still sets its
    experience, section 9).
- **Allowances beyond the budget:**
  - a **champion** encounter (section 8) has 2 × `danger.high`. A champion at the hero's level + 2 costs
    50 × (level + 2) at toughness 1, which fits from level 1 up (150 against 150 at level 1);
  - a **site's boss** has 2.5 × `danger.high`, checked after raising it to `boss`. A boss at the hero's level + 1
    costs 75 × (level + 1) at toughness 1, which fits at every level (150 against 187 at level 1);
  - for a tougher creature, the champion's or boss's level is lowered one at a time, not below its range's lowest,
    until it fits. If it still doesn't fit, a champion is not rolled (the encounter is met without one), and a site's
    ending moves on to section 4's next step;
  - a **region's master** is not budget-checked, and keeps its written level when it has one. It is placed, not rolled: the player finds its lair and chooses to
    go in, and its danger is shown before they do (Q-203).
- **A creature met carries its level** (`participants[*].level`, as today) and shows it (Q-203).

## 8. Ranks: young, normal, elder, alpha, champion, boss

Ranks change numbers **and** behaviour, through the rules that exist (fleeing, behaviours) and, once combat depth is
built, its nerve and tactics. There is no new behaviour system for each rank.

| Rank | Its part of the range | Health | Accuracy | Damage | Armour | Cost | Experience |
|---|---|---|---|---|---|---|---|
| `young` | the lowest third | ×0.7 | −1 | −1 | 0 | ×0.6 | ×0.5 |
| `normal` | all of it | ×1 | 0 | 0 | 0 | ×1 | ×1 |
| `elder` | the upper half | ×1.3 | +1 | +1 | 0 | ×1.4 | ×1.5 |
| `alpha` | the top level | ×1.6 | +1 | +2 | +1 | ×1.8 | ×2 |
| `champion` | the top, up to 2 above it | ×2.5 | +2 | +2 | +1 | ×2 | ×3 |
| `boss` | its own level (section 10) | ×4 | +3 | +2 | +2 | ×3 | ×6 |

**As built (step 9, the playthrough):** the champion's and the boss's numbers above were lowered to health ×2, accuracy
+1, damage +1, armour 0, and each has one affix, not two; `armoured` gives armour +1, not +2. Measured with the fight
rules on an Aurelia campaign, a lone level-1 hero against a site's level-2 Echo Wolf boss, 150 fights each:

| Boss as | No affix | One affix |
|---|---|---|
| planned (×4, +3, +2, armour +2) | none won | none won |
| built (×2, +1, +1, armour 0) | 78% won, 28 health left | 42% to 65% won |

A blow is what it rolls less the target's armour, at least 1, so +2 armour took most of a low-level hero's 2-to-5
blows, and the budget (section 7) counts health, not armour: "fits at every level" did not hold. The champion, met
above its range, now wins 56% one level above the hero (0 to 12% as planned): a risky, optional fight. The rank costs
(`RANK_COST`) are unchanged, which keeps the levels these ranks are met at where the plan put them.

**Behaviour, now** (with ranks, before combat depth):
- **Fleeing.** A creature keeps its definition's behaviour (a young Icefang Wolf still calls allies). Rank only moves
  the threshold of `flees_when_hurt`: young 50%, normal 30% (today's), elder 15%, alpha and champion never. Rank gives
  no creature a behaviour it doesn't have.
- **Order.** Context (section 3) comes first, then rank, then the definition: a defending young wolf never flees; a
  scavenging elder flees below half health.
- **Elders** have one affix on a seeded 1 in 3; **champions** two; **bosses** two (below).

**Behaviour, with combat depth step D** (combat.md is updated with this plan):
- **Nerve.** A young creature's nerve difficulty is +2, and it has a fourth one-time trigger, `kin`: the first time
  one of its own group falls. An elder's difficulty is −3. Kinds that never break (section 6), champions and bosses
  never test their nerve.
- **The alpha's tactic** is `avenge`, added to combat.md's closed list: it strikes whoever last struck one of its
  side, otherwise as `nearest`.
- **Leaders** (section 12): while a leader stands, its side's nerve tests get combat.md's −2.

**Who has which rank:**
- A `solitary` creature (section 12) has no alpha: its highest common rank is elder. A `swarm` creature has no elder
  or alpha.
- **Unique creatures never stand for a rank and never join a group.** Unique means a threat in
  `pressures._UNIQUE` (boss, legendary, deadly...), a `boss`, or a `unique: true` mark (an author's, or a master's).
  Being a quest's `defeat` target does not make a creature unique: the cellar rats and a pressure's hunted bandits
  and wolves are common creatures. Unique creatures are met only where a rule names them (a quest's places, a lair, a
  story act), never drawn at random. **Until a campaign's copy names a lair or a `defeat` step for a unique creature,**
  it is met as today: when the hero names it at a wild place where it lives (`lives_at`). So an existing campaign
  keeps the Icefang Alpha's fight and the pressure lever it is (`defeat:creature:market-road:icefang-alpha`). The Icefang Alpha (level 14, threat deadly) is never a pack's alpha; it
  is the north's master (section 14).
- **Families.** A creature may name a `family`. An authored member that is none of the above stands for the rank it
  is written as (`rank` on its definition). The ranks an author left out are derived.

**How often:**
- Each creature in an encounter is seeded young 25%, normal 55%, elder 20%. An alpha appears only as a group's leader
  (section 12).
- When the encounter doesn't fit the budget, ranks are lowered first, highest first (elder to normal to young), then
  the group is trimmed (section 12), then section 3's order applies.
- **Champions.** A wild encounter (the road, "I attack", the hunt, not a room) is a champion's on a seeded 1 in 25,
  scaled by the Hostile encounters setting (Off: none), never two encounters in a row (Q-198). The champion is the
  encounter's first creature raised to `champion`, alone or leading members that fit the normal budget.
- Bosses are placed, never rolled (section 10).

**Names** (Q-189):
- A rank is shown in the creature's name, with its kind's rank words (section 6): Young Wolf, Wolf, Elder Wolf, Alpha
  Wolf; Lesser Wight, Greater Wight. A world may give its own rank words for a family, and an authored family member
  keeps its own name (Elder Icefang Wolf, if the author wrote one).
- The creature's details also show the rank, its affixes and what they do.
- **A champion's name** is never asked of a model on the turn. It is the next unused name of the creature's
  `champion_names` (an author's, World Forge's, or the game master's design's), recorded as used. With none left, it is
  code's: "the", its first affix's word and the creature's name ("the Brutal Wolf"). Its numbers never depend on
  which name it gets.

**Affixes** are a closed list (Q-202). Each one uses only what the fight rules already have:
- `armoured`: armour +2;
- `swift`: initiative +3, and acts first in the first round (as `ambushes`);
- `brutal`: damage +2;
- `tough`: health ×1.3;
- `keen`: accuracy +2;
- `rallying`: calls an ally once (as `calls_allies`);
- `warded`: resists the hero's weapon's material (as `resists`).

A creature's `resists`, `warded` and weakness name materials from one closed list shared with the hero's weapons
(gear-and-items.md section 5, Q-215). The list holds the generic materials, and a world adds its own (`item_materials`:
Aurelia's "aether"). World Forge checks both sides against it.

They are seeded by the encounter. A creature never gets an affix that repeats its own nature (a creature that already
calls allies is never `rallying`). Affixes are shown after the name: "Elder Wolf · brutal".

**As built (step 4):** a boss, like an alpha and a champion, never flees. "Never two in a row" reads the hero's last
fight: no champion while that fight was the last champion's (`ecology.last_champion.encounter_id`). `warded` is
rolled only when the hero's weapon names a material the creature doesn't already resist (until gear-and-items.md's
materials list, the weapon's own `material`). An authored family member's rank is never rolled or lowered. A family's
own rank words wait for an author who writes them (the kind's words are used). The fight's opening tells each
creature's champion mark and affixes ("Greyfang is brutal and keen."), which the narrator is given.

## 9. Experience for an encounter

- A creature's experience is 25 a level (today's fallback), or its author's `xp_value` scaled to its level, times its
  rank's multiplier (section 8).
- **An encounter pays as one encounter.** Its experience is the sum for the creatures brought down, times a group
  factor (one creature 1, two 0.85, three 0.75, four or more 0.7), capped at three times one normal creature's
  experience at the hero's level (75 × level).
- A champion's and a boss's own experience is paid outside the cap; their escorts are inside it, and the group
  factor counts only them.
- The cap applies first; the Experience setting (settings.md, `progression.gain`) then scales the result, as it
  scales every award.

## 10. Bosses

Three kinds. All use what bosses have today: phases (each entered below a share of health, which may expose a
weakness or call allies), `no_escape`, wounds kept when left, never breaking.

- **A site's boss**, when its ending is a creature (section 4). Its level is the hero's + 1, clamped into the
  region's band and the creature's range. Raised to `boss`, it gets one phase from code when it has none: below half
  health it calls one ally of its kind, or, if solitary, its defence rises by 2. It guards the site's reward, as
  today.
- **A region's master.** A wild region may have one, in a lair (a site of kind `lair`) (Q-197).
  - Its level is its written level, or for a designed master the top of the region's band + 2. It is not
    budget-checked (section 7).
  - `region_play[region].master` names it and its lair: `{"creature": <definition id>, "lair": <place id>}`. A lair
    the game master designs is a site of kind `lair` whose last room's `boss_id` is the master. An authored lair is a
    plain world place (a world's source writes no site rooms): the master is met at the place itself, when the hero
    names it there or a quest's `defeat` step sends them. The author writes both, or the game master
    designs them together when the region is first filled in (section 13). A world's unique creature that already belongs to the region (a lever of its
    pressure, a bounty) is the natural master; the author marks it so.
  - It is met in its own lair (the one `region_play` names), and at the places of a quest that sends the hero to
    defeat it (`_met_here`'s quest rule, which needs a `defeat` step). Without either, section 8's "until" rule
    applies.
    It is found by exploring, or a quest or rumour points to its lair. It never comes to the hero on the road.
  - Beaten, it is gone for the campaign. The region is calm: its creatures are met at the bottom of their band for
    20 days (`ecology.calm`, section 16). If the region has a pressure and the master is one of its levers, the
    pressure falls as a lever's does; a region with no pressure only grows calm.
  - It is never the target of a pressure's hunt, as with bosses today.
- **A story boss** belongs to the main story: an act may name one bestiary creature (main-story.md). When the act
  names no numbers, it is met at `boss` rank at the act's level. This plan designs no story creatures.
- **A boss's own things:** an entrance line (the author's, or the master's design's), told when the fight starts; its
  signature item (section 11); and an escort of young or normals of its kind when the allowance holds them.
- **Wounds kept when left** are today keyed by the definition (`left` in `fight.py`). A boss raised from a common
  creature would pass its wounds to every later one of its kind, so `left` is keyed by where the boss stands (the
  room, or the region's master) instead. An older key, by definition, is still read for the bosses it was written for.

## 11. Loot: by kind, level and rank

- **Loot types** are a closed list (Q-202):

| Type | What it is | Comes from |
|---|---|---|
| `coin` | copper, by level and rank | humanoids; undead (old coin); dragons (a hoard) |
| `trophy` | a part of the creature (a pelt, fangs, a shard); sells; a quest may ask for it | beasts, vermin, aberrations |
| `material` | hide, bone, ore, essence; sells, and improves gear where a world's `upgrade` service asks for it (EV-5); no crafting yet (Q-196) | beasts, constructs, spirits, elementals, plants |
| `provisions` | meat, herbs, rations; feeds needs (needs.md) | beasts, plants, humanoids |
| `gear` | the world's weapons, armour and tools, by rarity | humanoids, undead (relics) |
| `consumable` | the world's potions and the like | humanoids |
| `signature` | one boss's own item, one of a kind | bosses and masters |

- **The drop items exist before the fight.** `_spoils` needs an item definition to build `ItemAdded`.
  - **When they are made:** a creature definition enters the campaign (the upgrade, a world's install, or a design
    folded in).
  - **What code makes:** a definition for each trophy, material and provisions drop of its kind:
    - id `item:drop:<definition>:<part>`;
    - name: the creature's name and a part word from its kind's closed list (beast: pelt, fang, meat; vermin: tail;
      construct: gears; spirit and elemental: essence; plant: sap, root; aberration: eye, ichor; undead: relic;
      dragon: scale, as built);
    - code's value and rarity. There is no weight: gear-and-items.md removed it (Q-216).
  - **Where they go:** into the campaign's `world_model.item_definitions` with origin `drop` (gear-and-items.md
    section 3), not into `world_model.items`. Site rewards, favours, lore and the other readers of a world's own items
    never see them, so `inventions._reward` needs no exclusion.
  - **Value:** it sits on the definition, set from the creature's level and rank when the definition is made, not on
    each dropped item. Two pelts of one definition therefore always stack (they keep the plain definition id).
  - **Authors and descriptions:** an author may name them instead. A description written once for the world (as item
    descriptions are, Q-129) is shown when it exists, and play never waits for it.
- **How much.** A drop's value comes from the creature's level and rank, by the economy's prices: about 2 copper a
  level for a normal creature's whole loot, times its rank's experience multiplier. Its chance comes from its kind's
  table and its rank: young creatures drop half as often; a champion gives one sure uncommon drop and a chance of a
  rare one; a boss gives its signature item and a rare one. An encounter's loot follows the same group factor as its
  experience (section 9).
- **Gear and consumables** are the world's own items. What such a drop is belongs to gear-and-items.md (its section
  11): an instance of a fitting world definition at the creature's level, with its rarity weighted by the creature's
  rank. Code makes its numbers.
- **A signature item** is the author's, or the master's design's, as an item invention. Its rarity is its designer's,
  legendary when none is given. It is always `unique`: one instance per campaign, registered when it is made, so a
  boss fought again never drops it twice (gear-and-items.md section 5).
- **Authored loot stays.** A creature's written `loot` list is kept, and its kind's table adds to it.
- **People** beaten in a fight still yield and give nothing (combat.md). This plan doesn't change that (Q-196).

**As built (step 5):** a kind's parts are made for every bestiary creature at launch, by the upgrade (v42) and by a
designed creature's invention. The first part also has a `fine` (uncommon) and a `flawless` (rare) grade; a champion
leaves a fine one for certain and may leave a flawless one, and a boss leaves a flawless one. Coin is a purse change
(`reason` `loot`), scaled by the group factor; parts are not, since each creature leaves its own. A drop is rolled by
the encounter, the creature and the drop, as authored loot already was, and authored loot keeps its old seeds. A
signature item is the author's item id, left by a creature at `boss` rank. There is no unique registry yet (it is
gear-and-items.md section 5's): a site's boss and a master are gone once beaten, so neither drops it twice. Gear and
consumable drops wait for gear-and-items.md section 11. A drop sells at its definition's price when the trader has no
offer for it. A boss with no phases written gets one from code: at half health it braces (`defense_bonus` 2) when
alone, or calls an ally. A beaten master is refused when called up again, and its site's ending and rooms skip it.

## 12. Groups: a pack, not one wolf

- **Today** a road encounter and a room hold one creature; an others' fight side may hold one to three; a people's
  band grows with level (`band_size`); `calls_allies` adds one more mid-fight,
  at its caller's level and of no rank (as a boss's phase does, at a third of its health).
- **A group's size comes from the creature's habits,** a definition's `group` from a closed list (Q-202), derived
  from its behaviour and traits when not written:

| Group | Usual size | Derived from |
|---|---|---|
| `solitary` | 1 | `guards`, "alone", "solitary" |
| `pair` | 2 | "pair", "mated" |
| `pack` | 2 to 4 | `calls_allies`, "pack", "hunts in packs" |
| `swarm` | 3 to 6 | archetype `swarm`, "swarm", "brood" |
| `band` | the band rules (`band_size`) | humanoids that "work in groups" |

  The size is seeded within the usual range. The budget then decides how many come and at what ranks (section 7): it
  lowers ranks first, then the count, never below one. It never adds creatures beyond the habit.
- **Who is in it.** Members are of the first creature's family. Another kind joins only when the author links it
  (`companions`, definition ids: the bandit archer with bandits).
- **Its leader.** `compose_encounter` marks one member `leads` in a group of two or more that isn't a swarm: the
  alpha when the budget allows one, otherwise an elder, otherwise the highest level (ties by id). A side with no
  member marked falls back on combat.md's rule (a definition marked `leader: true`, otherwise the highest level; a
  side of one has no leader). combat.md is updated to read `leads` first.
- **This waits for combat depth step D** (Q-190). Before then, groups may be composed and tested, but every
  encounter is met as its first creature alone, and no leader is marked, until morale and the loss of a leader work.

**As built (step 8):** `rules/groups.py` (pure) composes a group. It comes in its habit's numbers. Its members are
its own kind, or of its family or its author's `companions`, that live here. Each is at a seeded rank, or at its
written one. A pack's or band's first creature is raised to its alpha when the budget allows. Then the highest
lowerable rank is lowered, then the last member goes, never below one. A champion leads members that fit the normal
budget, and a unique creature or a boss comes alone. A pair, pack or band of two or more is led (`leads`) by its
champion or alpha, else an elder, else its highest level, ties by id.

`compose_encounter` calls the group only when `groups.GROUPS_MET` is on. It is off, so every encounter is still its
first creature alone, the seeded rolls are unchanged, and the golden doesn't move. Combat depth step D turns it on:
there the fight reads `leads` first (combat.md), and the nerve and tactics of ranks (section 8) arrive with it.

## 13. Creatures the game master designs

The world's own creatures are a start, not the whole bestiary. The game master designs new creature types ahead of
the hero, within the world's lore and palette, inside the same ecosystem rules. It is never called on the turn path.

- **What the model gives:** words (a name, a description, traits, a weakness, champion names, a master's entrance line
  and signature item, drop names); choices from the closed lists (kind, archetype, group, terrains, site kinds,
  behaviour, resists, a lair's site kind); an encounter weight from the four values; a level range, which code keeps
  inside the region's band.
- **What the model never gives:** health, damage, defence, accuracy, experience, costs, loot chances, prices or
  values. The area call's next version (`rpg.game_master.area` v2) asks for the creature type, and code makes the
  numbers (sections 6 to 8).
- **The same call's items change too.** Gear-and-items.md (Q-219) has the call give an item's words, kind and rarity,
  and at most one property, with no numbers. Whichever of the two plans ships second takes the next prompt version
  and keeps the other's change.
- **A designed creature can't get around the habitat rules:**
  - its `regions` are the region it was designed for. It is never available everywhere. A later design call may
    extend it to a neighbouring region with a terrain it lives in, which code checks;
  - its habitats must name at least one terrain or site kind present in that region;
  - its family and its ranks are checked like any authored creature's; it can't be unique unless it is a master.
- **Code's checks**, before a type is stored and again when it is folded in: every choice is from its closed list;
  the name is no person's and no other creature's in the campaign; its habitats fit its region; its level range
  overlaps the region's band; no secret, and no number written in its words (as wayside cards are checked). A refused
  type is not stored, and the call is tried again later, as the wayside call is.
- **When the game master designs one** (always as a job after a turn):
  1. **an area's fill**, as today: its budget's `creature` count (one to three), now as types;
  2. **a region's top-up**, cast ahead as the hero nears a region: when fewer than 3 kinds live there at its band,
     or a place there was found quiet (section 3). A job for each region, keyed by the region and the stretch of 20
     turns, as the wayside call's are, so at most one call a region every 20 turns;
  3. **a region's master** where none is written, when the region is first filled in: the call proposes the master
     and its lair site together, the site's `boss_id` being the master, and the fold writes `region_play`'s
     `master`. The pair is folded as one proposal, the master's creature first: today's area fold order puts sites
     before creatures (`_AREA_ORDER` in `session/turn/proposals.py`), and `build_site` keeps a `boss_id` only when that
     creature is already in the campaign;
  4. **the player's wish**, through game-master directions ("I want to hunt something huge in the marsh"): the next
     top-up of that region takes the wish as its request, within the direction rules (`allows`) and the region's
     habitats.
- **Not designed for a card or an act.** The wayside call and a story act never design a creature (Q-87;
  main-story.md: an act invents none). But a type already designed for a region **counts as that region's bestiary
  for its wayside cards** (Q-204): a card there may name it, and `lives_at` still checks it. A story act keeps to the
  world's own creatures.
- **Limits:** a region keeps at most 8 kinds of its own (the world's and the game master's together); a world's
  author can turn designs off (`gm_guide.creatures: false`), as dynamic quests can be (Q-18).
- **Where it is kept:** Q-194. **Which model:** Q-195.
- **Without a model**, no new types are made: the world's creatures only, with code's ranks, levels and names. A place
  where none live stays quiet.
- **Its portrait** (Q-201): a designed creature gets a portrait, made as a place's interior design is (Q-16,
  maps.md "Places designed from their description"): the model writes a constrained shape description (primitives
  and the world's art style's materials, never text), and code checks it and draws it. It is made lazily, the first
  time the creature is shown, never on the turn path, on the same model route as interior designs (`generation_routing`'s
  World Forge route: Sonnet 5.5, low effort). Until it is ready, or with no model, the creature is shown without one.
  A world's own creatures keep their authored art, if any. It needs its own version of each part of the interior
  pipeline:
  - **a repository** in `foundation/persistence`, as `rpg_map_interior_design_repository.py` (claim, finish, stale
    after a while, two attempts), keyed by workspace, scope and definition id; the scope is `campaign:<id>` until
    Q-194 says otherwise; a new table, the next free migration number, and persistence tests (AGENTS.md);
  - **the design job** in `genesis/worlds` (as `map_interior_authoring.py`), which may not import `session` (AL017);
  - **a trigger** in `edge`: the bestiary view (section 13b) carries each creature's portrait status (`ready`,
    `pending`, none), and serving it claims a design for a creature with none, as the map routes claim an interior
    design when a definition is drawn; the web refetches on a revision signal, as it does for interiors;
  - **a renderer** in the web app for one figure. The shape format (`MapPieceDrawing`, pieces in a cell box) is
    proven only at furniture size, so a short spike comes first, as Q-16's did: a few creatures of each kind, checked
    by eye, before the pipeline is built.

  There is no redesign of a portrait for now.

**As built (step 6):** `rules/designs.py` turns a model's type into a definition. Every choice is from its closed
list, and the words may not name a number. Levels are clamped into the region's band, or refused when they can't
reach it. Code makes every number from the kind and the lowest level; the model's numbers are ignored. The area call
is v2: creatures come as types, and a master with its lair comes when `MASTER` is true. A master and its lair are
folded together in `_fold_master`, the creature first, and the area counts both. A master sits two levels above
its band's top, at one level, unique, at `boss` rank. Its signature item is a drop definition
(`item:drop:<slug>:signature`, legendary), since there is no unique registry yet. The top-up call
(`rpg.game_master.creatures` v1) runs after a turn that moves the hero, gives a direction, or adds to the world. It
looks at the near regions already filled in that have fewer than 3 kinds at their band or a quiet place, and still
have room. A quiet place is derived (a wild, unhidden place where nothing lives), not recorded. A job is keyed by the
region and the stretch of 20 turns; a wish's job is keyed by its direction id instead. The direction call is v6:
`gm_invent`'s creature carries no numbers. Q-194 (a) and Q-195 were taken as recommended: campaign only, the default
chat model for the area and top-up calls, and Sonnet 5.5 for portraits. A portrait is served by its own route
(`GET /api/rpg/sessions/{id}/bestiary/portraits`), not by the player view's bestiary field. That route claims a
portrait for each designed creature met, and the page polls it every 15 seconds while one is pending. Portraits
are kept in `omnix_rpg_creature_portraits` (migration 0225), so the campaign document has no new version. The spike
drew an ash hound, a glass wight, a bog lurker and cinder wasps in a 4×4 box, and every shape was kept.

## 13b. The bestiary page (Q-199)

The play screen gets a **Bestiary** page: every kind of creature the hero has met, and what they have learned of it.

- **What it shows**, for each kind met: its name and kind, its portrait (Q-201, from step 6; until then none) or the
  world's art, where it was met (regions and terrains), the ranks met, how many were beaten, its weakness once
  learned, what it resisted, and the drops it has given. Nothing the hero has not seen: no numbers, no habitats they
  haven't met it in, no weakness not yet learned.
- **Learned** means one of: a blow that struck its weakness (the fight log's entry with `weakness`, `fight.py`); a
  won `recall_lore` check about it (`checks.py`, which shows a creature's first weakness on a success); or the clue
  ability `know_their_weakness` (`player/growth.py`). A boss phase's `exposed` flag is not learning. A resistance is
  learned from a blow's `resisted` entry.
- **Where it is kept:** `ecology.bestiary` (definition id → `met`, `beaten`, `ranks`, `regions`, `terrains`,
  `learned`, `resisted`, `drops`), written by `EcologyAdvanced`. Its emitters are the rules that see these things: the
  combat rule (a fight's start: met; its end: beaten and drops; a blow: a weakness struck or a resistance), the check
  rule (a won `recall_lore`), and the rule that resolves the clue ability. `CHANGE_WRITES` names the section, not
  the emitter, so several rules may emit it. A creature only slipped past or let pass is met, not beaten.
- **Rewind** restores it with the document, as it does every section. The step-5 upgrade starts it empty: what was met
  before isn't known.
- **The web app** never reads the section. `ecology` and the creature definitions (`campaign_mechanics`, which hold
  numbers) stay out of the play screen's state (`SIMULATION_VIEW` in `edge/api/payloads/player_view.py`). The view
  gains a derived `bestiary` field, built as `needs` is, with only: name, kind, portrait reference and status,
  region names, terrains, ranks, beaten count, learned weakness text, resisted materials and drop names. The player
  view's type in the generated contract (`web/src/features/rpg/api/generated.ts`) carries that shape, and the
  contract is regenerated (it also gains `EcologyAdvanced` among the change types).
- **Scenarios:** a wolf met appears with its region and terrain; a weakness appears only after a blow struck it, a
  `recall_lore` check found it, or the clue ability named it, never from a boss phase alone; a creature never met is
  absent; the view shows no number; rewinding before a first meeting removes it.

## 14. More creatures in the worlds

This is world content, not code (AL021): the creatures live in the bundles. The aim is meaningful variety across
regions, not a count (Q-192). Every new creature has a habitat, a behaviour and group, distinct traits, a weakness, a
kind and archetype, lore, an encounter weight, a level range, champion names, and loot that fits it.

- **The Market Road:** 8 to 10 more, so each region has its own:
  - the Trade Road's brush: a boar, an adder;
  - the mill: the rats it has, and a feral dog pack;
  - the Abandoned Works: the quarry husk it has, a cave bear in the old tunnels, bats;
  - the Mountain Pass: a mountain cat, and a thing born of the quarry light;
  - the north: the icefang wolves it has, and one more of its own. The Icefang Alpha it has becomes the north's
    master: it keeps its level (14), the north gains a hidden lair site near Frostpine Hollow (named with it in
    `region_play`'s `master`), and its bounty
    (`quest:market-road:icefang-alpha`) gains a `defeat` step for it with the lair among its places, so the bounty can
    be finished there. The golden's diff names this.

  Regions get danger bands where the derived ones don't suit the world, and places get `habitat_terrain` where the
  atlas's reading is wrong.
- **Aurelia:** 7 to 9 more, from its lore, and the same fields for the 5 it has. The Hollow Archon stays the world's
  boss.
- **Vesper-9** (Q-191): 5 to 7 of its own, with at least one unusual boss, and an ecology unlike the other worlds':
  maintenance drones, rogue security constructs, nanite swarms, bred predators, borrowed-mind husks, mutated
  maintenance organisms. Its wild places are its abandoned and underground parts (`habitat_terrain` `underground` or
  `ruin`; site kinds `sewer`, `tower`, `ruin`).
- **World Forge:** asks for 12 to 20 creatures, at least two living in each wild region, with every field above from
  the closed lists, and may name a master for each wild region. Its lore-quality check counts regions with none.

Drafts of the new creatures are written for the owner's review before they go into the bundles (Q-192).

**As built (step 7):**

- **The drafts** are in `enemies-world-drafts.md`, and in machine form in `enemies-drafts/`. The Market Road has 9 new
  creatures, Aurelia 9 new plus fields for its 5, and Vesper-9 7. `test_enemy_world_drafts.py` checks them.
  Nothing was in a bundle until 2026-12-22, when Vesper-9's seven went into its bundle (`lore-additions.json`,
  `play-sections.json`) at the owner's request to add all that the world lacked. The Market Road's and Aurelia's
  still wait (Q-248, Q-249, Q-251).
- **World Forge's threats topic** asks for 6 to 9 creatures at quick depth, 12 to 16 at standard and 16 to 20 at
  epic. Each threat must name its `region_ids` and choose from the closed lists: `creature_kind`, `archetype`,
  `company`, `terrain` and `how_common`, and optionally `fights_by` and `site_kind`. Each list is an enum in the
  model's schema. One terrain and one site kind are chosen, since the profile has no list type. A threat may name
  `master_of` (a region) and `lair_place_id` (a place). `region_play` takes that master only when the lair is a
  place of that region, and never over an author's master. A World Forge region may write its band
  (`danger_low`, `danger_high`); a region without one gets a derived band.
- **Launch** reads these choices from the lore row wherever the world's play row leaves them out, so a world played
  straight from its lore keeps them. The editor's generated play sections take them too.
- **The quality check** gives the threats topic one issue for each region where no threat lives
  (`provider_threats_region_without_creature`), so a world that leaves a region empty is asked again. A closed-list
  choice is not prose, so the "explain every required field" check skips enum fields. Many threats may share a
  region, so `region_ids` is exempt from the reference-concentration check.

## What the narrator is told

As today, the fight's log. New lines: each creature's name with its rank, affixes and context ("two young wolves and
their alpha, guarding the den"); a champion's name; a boss's entrance line and its phases; a group's leader; each drop
by its type. The narrator may describe a creature from its lore and habitat. It never adds a creature, a rank, an
affix, a group member, a context or a drop that the log doesn't have.

**Since the Vesper-9 playtest (2026-12-22):**

- Looking for a creature that isn't here says where it keeps and takes no time (`combat/meetings.not_seen_here`); it
  used to be told as standing there.

## 15. Who owns what

- **`rules/ecology.py`** (new, pure; no state change of its own): `terrain_of`, `site_kind_of`, `lives_at`,
  `danger_band`, `level_for`, the rank, affix and context draws, the cost, and **`compose_encounter(simulation, *,
  place, purpose, seed_key, named="")`**, which returns an encounter: its creatures met (definition, level, rank,
  affixes, `leads`, a champion's name) and its context, or nothing (a quiet place). Every draw is seeded by
  `seed_key` and named by purpose (AL013).
- **Its callers**, each in the rule that owns the encounter today:
  - `pressures.road_encounter` returns an encounter instead of one creature id (`resolution.met_on_the_road` starts
    the fight with it);
  - `exploration.build_site` composes each room's encounter **when the site is built**, and the room keeps it
    (`encounter`: its creatures met and context, in place of `creature_id`). `room_foe` returns it. A room built
    before keeps its `creature_id`, read as one normal creature at its definition's written level, as today;
  - **"I attack the Wolf"** (`fight.py`): when the hero names a creature that lives here and no fight is under way,
    the fight is composed then, seeded by the place and the turn, with the named creature first: the whole group it
    comes in;
  - **the hunt** is an action of the exploring rule (`rules/exploration.py`, the `explore` mechanic, a `hunt` slot
    naming a creature or none): a seeded search; found, it opens a fight composed for the place, with the named
    creature if it lives here; not found, "You find no sign of wolves here", and a turn's time passes. Its intent
    reading is a new slot of the explore family. What a taken quest sent the hero here to defeat, and still asks for,
    is found without a roll: its card meets it outright, and the words do the same (the Hollowmere playtest);
  - the wayside's `fold_card` and `due` call `lives_at` (section 2);
  - the area call's fold (`inventions._creature`) stores a designed type, and makes its drop items (section 11).
- **The `ecology` section** (new, in `simulation_state`, named in `foundation/state/sections.py`): `calm` (region →
  the minute it ends), `last_champion` (whether the last wild encounter was a champion's), `names_used`, `bestiary` (section 13b). It is
  written by one new change type, `EcologyAdvanced`, listed in `CHANGE_WRITES` with the section's paths and
  emitted by the combat rule (`fight()`, where every fight starts: each wild encounter records `last_champion`; a
  master's defeat records the calm; the bestiary's meetings, wins, drops and blows), and for the bestiary's learned
  weaknesses also by the check rule and the clue ability's rule (section 13b). No new mechanic.
- **Settings:** Hostile encounters (`road_encounters`) scales the road's creatures, as today, and champions (Off:
  none). Others' fights compose their creature sides by the same rules. Rooms, masters and the hunt are not rolled
  encounters, so these rows don't turn them off. Damage taken and Experience apply as today.

**As built (review, round 1):**

- **The hunt** reads the danger budget as the composer does (`ecology.within_reach`), not a definition's written
  experience. It finds what lives here within one rank's step of the budget; a named creature that lives here but is
  beyond that is told apart ("You find the trail of the Dire Wolf, but it is more than you can face yet."). An
  unnamed hunt draws by weight (`ecology.chosen_here`), and the fight is composed of the creature found, lowered to the
  budget (`compose_encounter(among=...)`).
- **Fitting:** a creature's cheapest composition reads the lowest level `level_for` can give here, and an authored
  family member is priced at the rank it is written as. One drawn as fitting is lowered to the budget itself; only the
  nearest, when nothing fits, keeps the one rank's step over it.
- **A designed type** is refused, on every path, where the author forbids designs or its region keeps all the kinds it
  may; a direction's type is the region where the hero stands, whatever the model names.
- **One passing by** keeps a swift affix's initiative but never strikes first, so the hero may let it pass.
- **Coin** is paid by the level the creature was met at, and its rank. **The v39 upgrade** groups a creature by its
  kind (or the kind its words name), as a new campaign's launch does.

**As built (review, round 2):**

- **A room is cleared only by its own encounter.** `room_encounter` marks the encounter with its `room`, the fight it
  starts carries the mark, and `rooms_cleared` clears a room as beaten only when the fight won is marked with it. A
  hunt or another creature fought there leaves the room's boss, master or keepers standing. A hunt is refused while
  a room's encounter stands ("What holds this place is still here: there is no hunting while it stands.").
- **No champion in a site's room**, whatever the purpose that composes it there (section 8).
- **One of a kind is not hunted** ("It is met in its own lair, or where a quest sends you after it.").
- **No top-up call** is made where the world's author forbids designs, wish or not.

## 16. State, and existing campaigns

**A document version for each step that changes the stored shape.** The steps ship apart, and a campaign already at
one step's version would never run an upgrade added to it later (party.md). So each step brings its own version and
its own upgrade in `session/upgrades/`, numbered from the current version (30) in the order they ship, interleaved
with the party's steps. As merged after the party's versions 31 to 37, steps 1 to 5 are versions 38 to 42 (habitats
38, site ecology 39, kinds and levels 40, ranks 41, loot, bosses and the bestiary 42):

| Step (section 18) | Stored shape it adds | Its upgrade |
|---|---|---|
| 1 Habitats | creature definitions: `habitats`, `regions`, `unique`; world model: `region_play` (authored rows: `danger`, `master`); places: `habitat_terrain` (authored), `land` on invented places | habitats derived from each definition's name and traits, and from World Forge's free text where a word fits; none where no word fits (it lives anywhere, as today); `land` given to invented places and rooms that lack it |
| 2 Sites and ecology | definitions: `encounter_weight`, `group`, `companions`; sites: `kind`; rooms: `encounter` | weight 6; groups derived; existing sites' kinds derived from their themes; rooms keep `creature_id` |
| 3 Definitions and levels | definitions: `kind`, `archetype`, `levels`, `rank` (authored family members); `region_play`: derived `danger` bands | derived as sections 6 and 7 say (`speaks` and `group` as stored); a definition with no habitats gets its kind's usual ones and its placed regions' terrains; bands derived once and stored. Authored family members' `rank` comes with step 4's families |
| 4 Ranks | participants: `rank`, `affixes`, `context`, `name`; definitions: `family`, `champion_names`; the `ecology` section (`last_champion`, `names_used`) | an open fight's creatures are `normal`, with no affixes; an empty section |
| 5 Loot and bosses | `world_model.item_definitions`: the drop definitions (origin `drop`; gear-and-items.md); `ecology.calm`, `ecology.bestiary`; `left` keyed by place | drop definitions made for every creature definition; `left` keeps its old keys, read as before; an empty bestiary (what was met before the upgrade isn't known) |
| 8 Groups | participants: `leads` | an open fight is unchanged |

Steps 6 (designs: a designed type uses the fields above) and 7 (world content, in the bundles) add no stored shape.

`region_play` is a new world-model key, so the existing readers of `regions` (`map_atlas.atlas_from_world_model` and
the story's region text) are untouched.

**Existing campaigns.** What was already made stays as it was; only new content uses the new rules. Rooms already
built keep their creatures, and a site's boss stays its boss; a site built before is not rebuilt. A fight in progress
is not changed. New rooms, sites and encounters use the new rules. The upgrades read only the campaign's own copy of
its world (its creature definitions, places, `land` and atlas), never the world's summaries.

**Changes:** a designed type is an invention (`InventionAdded`, family `creature`), as today. A fight's creatures, levels,
ranks, affixes and context are `CombatAdvanced`. Drops are `ItemAdded` and `PurseChanged`. A champion's record and a
region's calm are `EcologyAdvanced`. A master that is a lever moves its pressure by the pressure rule's own change.

## 17. Gates and scenarios

- **Gates:**
  - the RPG suites and the playthrough suite;
  - the published-world golden: its creatures, sites and loot change, and the diff is explained in the commit;
  - the balance simulation, with these measures (the purse bands are the design README's, after 100 and 500 turns):

| Measure | Why |
|---|---|
| different creatures met per 100 turns | repetitive encounters |
| share of encounters whose creature lives where it is met (target: all) | ecosystem violations |
| how often each rank is met | too many young or elders |
| group size | oversized packs |
| win rate by rank and by region | unfair difficulty |
| health lost per encounter | the real danger of an encounter |
| experience per 100 turns, and player level against its bands | levelling too fast from ranks and groups |
| how often alphas, champions and masters are met | too many leaders and champions |
| how often a place is quiet | too few creatures where the hero goes |
| a site's boss: win rate and health lost | unfair boss fights |
| purse after 100 and 500 turns | loot inflation |

    The whole encounter's reward is measured, not each creature's.
  - the World Forge model gate: the share of generated creatures with valid fields, and wild regions with at least
    two creatures;
  - the game master's design gate: the share of designed types that pass code's checks, and a lore-fit rating by a
    judge model, as the wayside gate plans;
  - the wayside model gate: cards whose creatures live nowhere in the region (target: none stored).
- **Scenarios:**
  - a place's terrain is read from its atlas `setting`, then its region's terrain; tundra reads as snow;
  - a wolf is met in the forest and refused on the town's road, in the game's words naming the forest, with no turn
    taken; hunting for wolves in the forest finds them, and on the road finds none;
  - a cave bear lives in a cave in a forest region and in the open forest; a bat lives in any cave; a skeleton only in
    crypts and ruins;
  - a low-level cave with no cave creature that fits meets one at most one rank's step over the budget, never a
    forest wolf; a place where nothing fits within that is quiet;
  - a very rare creature is met far less often than a common one in the same forest;
  - wolves by the road are scavenging and can be driven off by intimidating at 13; wolves at their den never flee;
  - a site ends with its named boss; with none, with the most-met family's strongest rank that fits once raised; a
    camp with no creature ends with a band's leader; a cave with no creature ends with a trap;
  - a creature of range 2 to 7 is met at 2 or 3 near the start by a low-level hero and at 3 or 4 there by a level-5
    hero, and at 6 or 7 in the north by a level-5 hero; a hero inside the band gets no nudge; a creature's own range
    wins over a band it doesn't reach;
  - an authored creature scales from its written numbers;
  - a level-3 hero meets two normal wolves, or a normal and two young;
  - a young wolf flees below half health; an elder holds to 15%; a defending young wolf never flees;
  - the Icefang Alpha is never a pack's alpha, is the north's master at level 14, and its bounty can be finished in
    its lair; a solitary creature never has an alpha;
  - the cellar rats, a quest's target, still fill a mill room; a hunted bandit still bars the road;
  - a site the game master invented reads its region's terrain from its `land`;
  - the Market Road's Trade Road is 1 to 3, and a level-1 hero meets level-1 wolves there;
  - passing wolves can be left with no roll and no parting blow, and the fight ends `let_pass`, not won;
  - in an existing Market Road campaign after the upgrades, "I attack the Icefang Alpha" in the north still starts its
    fight, and beating it still pulls its pressure's lever;
  - a region's master stands in its own lair's last room without the site's allowance being checked; a designed master
    and its lair, folded together, keep the master as the lair's boss;
  - an authored lair with no rooms meets its master at the place itself;
  - a site's boss of a tough family is lowered a level until it fits, or the ending moves on;
  - a crypt site's rooms carry `land.site` "dungeon", and foraging reads it as it reads a dungeon;
  - an Icefang Wolf, tougher than its band, comes alone where two average level-9 creatures would fit;
  - a Wolf pelt is never a site's reward;
  - a pack of three pays less experience than three lone wolves, and never above the cap; a champion's own experience
    is outside it;
  - a champion is the first creature raised, named from its `champion_names` or by code, never two encounters in a
    row, and none with Hostile encounters off;
  - a wolf drops a pelt and meat whose definitions existed before the fight, and two pelts stack; a bandit drops coin; a boss its signature
    item;
  - a master beaten calms its region for 20 days, and moves its pressure only if it is a lever;
  - a wolf raised to a site's boss and left keeps its wounds in that room only;
  - a type the game master designed for the swamp lives only in that region, and its numbers are code's;
  - a designed type with a number in its words, or a habitat outside the list, is refused;
  - a wayside card naming a type designed for this region is stored; one naming a type designed for another region is
    refused (today's `checked_card` accepts any campaign creature, so `fold_card` and `due` gain the `lives_at` and
    `regions` check);
  - a wayside card whose creatures don't live at the place reached stays in the deck;
  - an existing campaign's built rooms keep their creatures and boss after the upgrades; a new site uses the new rules;
  - a world whose creatures name no habitat, kind or range plays as before, with ranks and levels from code;
  - with no model, no type is designed, champions get code's names, and play is the same otherwise.

## 18. Build order

1. **Habitats:** `terrain_of` from the atlas, the two habitat lists, region restrictions, `lives_at`, the refusal, and
   the hunt (sections 1, 2 and 15).
2. **Sites and ecology:** site kinds, `compose_encounter` with weights, contexts and the choosing order, rooms that
   keep their encounter, a site's ending (sections 3 and 4).
3. **Definitions and levels:** kinds, archetypes, level ranges, regions' bands, code making every number, the cost
   (sections 5 to 7). The danger budget's and the creature numbers' interfaces are settled here, with the party's
   step C shared rules core, before ranks (Q-200).
4. **Ranks:** ranks and their behaviour now, names, affixes, champions, the encounter's experience (sections 8 and
   9).
5. **Loot, bosses and the bestiary page** (sections 10, 11 and 13b).
6. **The game master's designs:** area call v2, top-ups, masters, portraits (section 13).
7. **World content:** the Market Road, Aurelia, Vesper-9, and World Forge's request and checks (section 14).
8. **Groups and leaders,** with combat depth step D: groups met whole, leaders, the nerve and tactics of ranks
   (sections 8 and 12).
9. **Balance and regression** after each step: the balance simulation, the published-world golden, the wayside and
   design gates, and the playthrough suite (section 17).

## Owner decisions (2026-12-10)

The owner adopted review round 1's answers to the first draft's questions, and later the same day answered Q-187,
Q-199, Q-201 and Q-204. Q-186 and Q-189 covered only part of what
the later drafts ask, so the rest is open as Q-202 and Q-203.

| Q | Decision |
|---|---|
| Q-186 | The terrains and site kinds are the lists in sections 1 and 4, with `jungle` and `volcanic` added. No `sky` yet: it is another dimension of geography, not a terrain. City ruins are `ruin`, as terrain and as a site kind. `arctic` may come later, if `snow` stops being enough. |
| Q-188 | When creatures live at a place but none fits the hero's level, the nearest rank of one that lives there is met, at most one rank off. When none lives there, the place is quiet. A creature is never pulled from another habitat to fill an encounter. A quiet place only counts toward the region's next top-up by the game master, cast ahead (section 13). |
| Q-189 | A rank is shown in the name: Young Wolf, Wolf, Elder Wolf, Alpha Wolf, with each kind's rank words. Authored names override derived ones. The creature's details also show a small rank mark, never on its own: the player can always see why a creature is more dangerous. How a level is shown is Q-203. |
| Q-190 | Groups wait for combat depth step D. Their data and the choice of a group may be built before, but leaders stay off until morale and the loss of a leader work. |
| Q-191 | Vesper-9 gets a small bestiary of its own: 5 to 7 creatures, at least one an unusual boss, with an ecology unlike the other worlds' (section 14). |
| Q-192 | The new creatures are drafted here, and the owner reviews them before they go into the bundles: 8 to 10 for the Market Road, 7 to 9 for Aurelia. Meaningful variety across regions comes before a count. Each has a habitat, behaviour, distinct traits, a weakness, a combat identity, lore and fitting loot. |
| Q-193 | Naming a creature that isn't here is refused, and the world stays authoritative. Looking for one ("hunt", "lure", "find") is a different action, which can find only what lives where the hero is. |
| Q-187 | (c) Regions keep their danger bands, nudged a little toward the hero: a creature's level is clamped into its region's band, then moved a seeded −1, 0 or +1 toward the hero (section 7). The north stays dangerous; the road out of town grows easier as the hero grows. |
| Q-199 | Yes: the play screen has a Bestiary page of the creatures met and what the hero has learned of them (section 13b). |
| Q-200 | Built alongside the party and combat work. Habitats don't wait for the party. Groups wait for step D. The danger budget's and the creature numbers' interfaces are settled, with the party's step C core, before ranks. |
| Q-201 | A designed creature gets a portrait, designed by the model as a shape description and drawn by code, as interior designs are (Q-16), made lazily off the turn path (section 13). |
| Q-204 | A creature type the game master designed for a region counts as that region's bestiary for its wayside cards (it lives there, `lives_at` checks it, and its numbers are code's). Story acts keep to the world's own creatures. This refines Q-87 for wayside cards. |
| Q-252 | (2026-12-10) The starter world's early win rate: fewer elders before level 3. A hero below level 3 meets an elder on 5 in 100 of the rank roll, not 20 (the rest normal), so the first hundred turns' fights stay forgiving (`ranks.EARLY_RANK_ODDS`). |

## Open questions for the owner

- **Q-194. Where a designed creature is kept.** (a) The campaign only, as inventions are today; (b) the world, for
  every campaign of it on this install, as item descriptions are (Q-129); (c) the campaign, with an offer to the
  world's author to keep it in the world. Recommendation: (a) now, (c) later.
- **Q-195. Which model designs creatures.** The default chat model (as town population, Q-28), or a set model (as
  map assets use Sonnet 5.5, Q-16)?
- **Q-196. Loot and people.** Should beaten people (bandits, a band that took a toll) leave their coin and gear?
  Today they yield and give nothing. Materials sell and feed a world's upgrade service; should a crafting plan
  follow?
- **Q-197. A region's master.** Should every wild region have one (the game master designs those an author left
  out), or only where an author names one? Beaten, does the region stay calmer for a while (planned: 20 days), for
  good, or not at all?
- **Q-198. Champions.** Should a champion that flees or is left come back later, remember the hero, and grow (a
  nemesis)? Or is a champion one fight only (planned)?
- **Q-202. The later lists.** Are the closed lists added after the review right: contexts (section 3), kinds and
  archetypes (section 6), ranks and affixes (section 8), loot types and drop part words (section 11), and groups
  (section 12)?
- **Q-248 to Q-251. The world drafts** (`enemies-world-drafts.md`): the north's authored band, the Ashen East's
  master, Vesper-9's proposed bands, and the drafts themselves.
- **Q-203. How a level is shown.** As a number, or as a word against the hero's level (easy, even, dangerous,
  deadly)? A region master's danger is shown before the hero enters its lair either way.
