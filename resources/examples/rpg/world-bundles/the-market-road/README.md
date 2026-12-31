# The Market Road

The starter world: the classic new game is one of its openings (roadmap §4.4, RQ-2.8). A rain-soaked market town
on the old trade road, with the Rusty Flagon and its regulars, a market square, a road watched by bandits, an
abandoned mill, and an old quarry where a light burns that should have gone out years ago.

## Build the import file

The world is authored in `world.source.json`. Omnix compiles it (`genesis/worlds/world_source.py`) with the same
compilers a published world goes through (world revision, certified release, map definitions, one scenario per
opening). To write the bundle to a file, for importing by hand or sharing:

```bash
python resources/examples/rpg/world-bundles/the-market-road/materialize.py
```

This writes `resources/examples/rpg/world-bundles/the-market-road.omnix-world.zip` (not committed). The build is
deterministic.

Omnix installs the bundle into a workspace's library the first time a classic new game starts
(`genesis/worlds/builtin_worlds.py`), under an id that names the bundle's content, so an edited source installs
beside the older world and existing campaigns keep theirs.

The Town Council is the town's polity (politics.md, section 23; its `polity` block in `world.source.json`): a civic council over the town, the road, the quarry and the north with Frostpine Hollow (where the Northern Watch keeps the law under it), its speaker Bran, Elara the market's councillor, and a seat for the old families. The Northern Watch keeps the watchtower's law and is no polity. The council's offices, blocs and stances are Claude's, and wait for the owner's review.

What its people believe (belief-and-culture.md, section 13; its `belief` block in `world.source.json`): the Keeping of the Hill, the road's small faith, kept on Hillday at the stones in the market square and on Lantern Night, with its first cairn at Frostpine Hollow the place of pilgrimage; the road towns' culture (guest right, burial, the Founding Day fair) and the northfolk's in the pass and the north (cold to strangers, the pyre, First Thaw). The creed, the cultures and the places' shares are Claude's, and wait for the owner's review.

Its magic (powers.md; `powers` and `harm_kinds` in `progression-tree.json`): Arcana, whose force, fire, frost and lightning the mage's path throws, with Arcane Dart as its plain power. The creatures of the Icefang are weak to fire and resist cold. It is studied: casting past the pool turns on the caster, and its use is plain to everyone who sees it, but for Detect Magic. What a mage is not born knowing has to be found: Elandra in Glimmerdeep Pass teaches Frost Ward and Fireball, Elara sells the hedge mage's primer that holds both, and Marta in Frost Haven the storm folio that makes an archmage. The rewritten abilities, the teaching and the two writings are Claude's, and wait for the owner's review.

What its people make (professions.md; `professions` in `world.source.json`): smithing, carpentry and healing can each be followed from a first lesson to a master's piece. Elara (the smith), Tomas (a carpenter before he carried loads) and Marta (the healer) teach what they know; the makings of the finer things are in the Watch Armourer's Notes (sold at Elara's stall) and the Bowyer's Pattern Book (Bran's), and Marta teaches her winterheart tincture. Nobody here is a master of a trade, so the last of each is learned alone. Eight things were added for it: a hedging axe, two swords, a longbow, a cordial, the tincture and the two writings. The recipes, prices and what the ground bears are Claude's, and wait for the owner's review.

What its people play (leisure.md, section 6; `games` in `world.source.json`, each festival's `contest` in its `belief`): dice, which are chance; archery, a skill of the eye with a bow; and back-hold wrestling, which is strength. The road towns shoot for the Founding Day prize and the northfolk wrestle at First Thaw, where the winner is also given a pass-walker's cordial. The games and contests are Claude's, and wait for the owner's review.

## Included content

- 11 places in 5 regions (and one more that has to be found), joined by 11 roads with travel times, from the Rusty Flagon up the trade road to
  Glimmerdeep Pass and the snowbound north beyond it; each place says how it is met (climate, weather at an
  opening, indoors or out) and the names players call it by;
- 11 people with biographies, voices, goals, secrets and relationships: in town Bran the innkeeper, Mira (who will
  travel with the hero), Elara the merchant, Captain Aldric of the watch and Tomas the porter; in the north Thorin
  Ironfist, Elandra and Kael (the demo's party), Captain Bryn of the Northern Watch and Marta of the Frosted Flagon;
  and, out in the Brushland, Wenna, who minds four sheep and doesn't say much about it;
- how the world plays (RQ-2.0 sections): three sellers with prices, stock, restock and buy-back; a daily routine
  and goals for each person; what each knows and on what terms; four pressures; a bestiary with fighting numbers,
  behaviour and loot, and how each fights on the squares (`docs/rpg/design/fight-tactics.md`, 6 and 9): archers keep
  their distance, wolves are quick and come from two sides, a husk holds its ground, and the Icefang Alpha is three
  squares wide with a reach of two;
- 15 quests and the story seeds that lead to them, the town's naming the opening hook a new game can choose;
- *The Missing Guards*, a quest that is a question with another under it (`docs/rpg/design/deep-quests.md`): what
  happened to the two guards, and then why they wouldn't trust the town. Its two layers, the three spots that can
  be searched for it (the tack rail, the culvert, the burnt wagon) and Wenna are Claude's, and wait for the owner's
  review. It is `open`: a campaign that lets the storyteller write layers may grow another under it, and that one may
  use what Bran keeps to himself (`may_use`);
- the party (`docs/rpg/design/party.md`, 1 and 7): Bran, Elara, Captain Aldric, Captain Bryn and Marta keep posts the
  town needs and are never asked to join (`recruitable: never`); Mira's own story is *The Road Mira Charted*
  (`personal_story`), offered once she counts the hero a friend: the milestone tally, the pack at the Old Mill, and
  what her pattern came to. Written for the owner's review;
- three old stories (`docs/rpg/design/finds-and-old-stories.md`; `old_stories` and `texts`). *The last miller*: what
  became of Josse Arden and the town's seed corn, put together from the letters on the broken milestone, what is left in
  the Old Mill, and a room under its meal floor that is on no map until somebody finds it. Any two of them tell it, as
  long as the stone is one, and Bran can be told. *The fifth name*: the hoist that fell at the Old Quarry, and the one
  man of the five who wasn't on it. Tomas tells a piece of it, and can be told the whole; knowing it opens a small quest,
  *Where the Ladder Comes Out*. *The keeper who slept*: Hanne Orr's name on the wall of Frost Haven Keep, and what is
  left of a fire in Frostpine Hollow. Captain Bryn tells a piece and can be told, and an old sword found there is known
  for whose it was. The first cairn in the Hollow has words on it too. The stories, their words, the quest and the room
  are Claude's, and wait for the owner's review;
- illness (`docs/rpg/design/disease-and-medicine.md`, 13): the grey fever, the well sickness and the rat-bite fever a
  Giant Rat's bite carries (`illnesses`), a pressure on the town's wells that breaks out once it grows bad enough,
  Marta to treat the sick in Frost Haven (`heals`), and each council bloc's leaning on sickness. These are Claude's,
  and wait for the owner's review;
- what each quest gives (`docs/rpg/design/after-hollowmere-plan.md`, 5; `promises`): every reward has a kind and pays once, such as
  Elara's lower prices or a night on Bran's cot. The kinds are Claude's, and wait for the owner's review;
- 11 square-grid maps, with spawn points, zones and portals along the roads;
- 6 openings: one per starting place the new-game screen offers (`metadata.starting_place_key`), and the demo
  (`metadata.preset_id`), a campaign already under way: a level 14 ranger with her party, kit, quests, standing
  and journal at Glimmerdeep Pass (`starting_resources`).
- three ready-made heroes for the opening at the Rusty Flagon (`protagonist_options`, `docs/rpg/design/opening-screen.md`,
  1.2): Wren Ashby the hunter, Corin Hale the caravan guard and Isolde Marrow the hedge mage, each with a path of the
  growth tree, stats, gear and one sentence that holds on their first day. They are Claude's, and wait for the owner's
  review. The world's `cover` names the scene its title page and its cover are drawn from;
- a main story (`metadata.main_story`, `docs/rpg/design/main-story-sample-market-road.md`): *Rats in the Cellar* is
  its prologue at the Rusty Flagon, and each other new-game opening begins it on its own first quest
  (`openings`, Q-144): *A Spilled Load* in the Market Square, *The Broken Milestone* on the Northern Road, *Dusk at
  the Quarry* at the Old Quarry and *Runes in the Snow* at Glimmerdeep Pass.
