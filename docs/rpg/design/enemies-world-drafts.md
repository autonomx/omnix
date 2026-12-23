# New creatures for the worlds: drafts for review

Status: drafts (enemies.md section 14, Q-191, Q-192). None of this is in a bundle yet. Once approved, each creature
goes into its world's bundle, and the golden diff names the change.

The drafts in machine form are in `enemies-drafts/`, one file per world. Each creature there has a `lore` part (its
words) and a `play` part (a `CreaturePlay` row). `src/tests/unit/rpg/test_enemy_world_drafts.py` checks each one:

- every choice is from the closed lists, and no word names a number;
- every creature lives inside its region's band;
- every region gets a creature of its own;
- each master is one of a kind, above its band, with a hidden lair in its region.

No draft writes a number other than a level range. Code makes the rest from the creature's kind and level (section 7).
Loot comes from each kind's parts (section 11). A master adds its own signature item.

## The Market Road (9 new)

Bands: the Trade Road is 1 to 3, and the Abandoned Works and the Mountain Pass are 3 to 5 (all derived). For the
north, an authored band of 8 to 11 is proposed (Q-248).

| Creature | Region | What it is | Levels | How common | Weakness |
|---|---|---|---|---|---|
| Brush Boar | Trade Road | beast, brute, alone; charges when cornered | 1–3 | common | a braced spear |
| Road Adder | Trade Road | beast, striker, alone; strikes from the verge | 1–2 | uncommon | cold |
| Feral Dog | Trade Road (the mill) | beast, skirmisher, pack; calls the others | 1–3 | common | a thrown scrap of meat |
| Cave Bear | Abandoned Works | beast, brute, alone; guards its den in the tunnels | 3–5 | uncommon | fire |
| Tunnel Bats | Abandoned Works | beast, swarm; flee when hurt | 3–4 | common | bright light |
| Quarry Crawler | Abandoned Works | vermin, skirmisher, pair; ambushes from the cut | 3–5 | uncommon | crushing blows |
| Crag Cat | Mountain Pass | beast, striker, alone; takes the last in line | 3–5 | uncommon | a raised torch |
| Glimmerling | Mountain Pass | elemental, skirmisher, pack; born of the quarry light | 4–5 | uncommon | darkness |
| Rime Shambler | the north | undead, brute, pair; the frozen dead of the pass | 8–10 | uncommon | fire |

The rats it already has stay in the mill's cellars. The quarry husk stays in the Works, and the icefang wolves in the
north. **The Icefang Alpha becomes the north's master.** It keeps level 14 and gets a hidden lair, the Icefang Den,
above Frostpine Hollow. Its signature item is the Old Spearhead, and it gets an entrance line. Its bounty
(`quest:market-road:icefang-alpha`) gains the den among its places, and a `defeat` step for the alpha.

## Aurelia (9 new, plus fields for the 5 it has)

Bands, all derived: Starfall March, Meridian Heartland and Cloudspine are 1 to 3, Moonroot Deep is 3 to 5, and the
Ashen East is 5 to 7.

| Creature | Region | What it is | Levels | How common | Weakness |
|---|---|---|---|---|---|
| Riftmoth Swarm | Starfall March | vermin, swarm; dust that makes you forget | 1–2 | common | smoke |
| Runaway Foundry Sentry | Meridian Heartland | construct, guardian; keeps a patrol no one gave it | 2–3 | uncommon | a broken aether seal |
| Tower Kite | Meridian Heartland | beast, skirmisher, pair; dives on what shines | 1–3 | common | a thrown net |
| Cloudsea Harrier | Cloudspine | beast, skirmisher, pack; drives prey to the edge | 1–3 | common | ringing bells |
| Memory Leech | Moonroot Deep | vermin, striker, swarm; feeds on remembering | 3–4 | common | salt |
| Lanternroot Shambler | Moonroot Deep | plant, brute; walking memory-tree roots | 4–5 | uncommon | fire |
| Ash Salamander | Ashen East | elemental, skirmisher, pair; swims through ash | 5–6 | common | water |
| Glass-Sleeper Warframe | Ashen East | construct, ranged; a war machine woken from the glass | 6–7 | uncommon | cold water |
| Cinder Colossus | Ashen East (master) | construct, brute; the war machine the others followed | 9 | very rare | cold water |

The five Aurelia has get kinds, regions, terrains and levels:

| Creature | Kind | Regions | Levels |
|---|---|---|---|
| Echo Wolf | beast, pack | Starfall March, Moonroot Deep | 1–4 |
| Glass Wight | undead, striker | Moonroot Deep | 4–5 |
| Rootbound Knight | undead, guardian | Moonroot Deep | 4–6 |
| Sky Manta | beast, pair | Cloudspine | 3–4 |
| Hollow Archon | aberration, one of a kind | Moonroot Deep | its written level |

The Hollow Archon stays the world's boss. **The Cinder Colossus is the Ashen East's master** (Q-249). It sleeps in the
Glass Barrow, a new hidden lair east of Cinderhold. Its signature item is the Colossus Heart.

## Vesper-9 (7 of its own)

**In the bundle since 2026-12-22**, with the Old Cistern, the Sealed Floors and the bands below.

Its ecology is the city's, not the wild's. It lives in the abandoned and underground parts, through sewers, towers
and ruins. Vesper-9 is a city with no ordinary roads, so it has no derived bands yet. The bands below are proposed
(Q-250): the Sumps and the Glassline are 1 to 3, the Forge Quarter and the Drowned Ward 3 to 5, and the Crown Spires
5 to 7.

| Creature | Region | What it is | Levels | How common | Weakness |
|---|---|---|---|---|---|
| Scrubber Drone | Sump Levels | construct, swarm; a cleaning drone gone feral | 1–2 | very common | a magnetic pulse |
| Sludge Mender | Sump Levels | aberration, guardian; seals breaches with itself | 2–3 | uncommon | fire |
| Hollowed Courier | Glassline, Sumps | humanoid, brute, pair; a borrowed mind never returned | 2–3 | uncommon | their own name spoken |
| Lockdown Warden | Forge Quarter, Glassline | construct, guardian; enforces a lockdown no one ordered | 3–5 | uncommon | an electric surge |
| Grey Bloom | Forge Quarter | construct, swarm; nanites that eat metal | 3–4 | common | salt water |
| Vat Hound | Drowned Ward | beast, striker, pack; bred guards that swim the streets | 3–5 | common | an ultrasonic whistle |
| The Quorum | Crown Spires (master) | aberration, guardian; a mind made of a hundred borrowed minds | 9 | very rare | a single shared truth |

**The Quorum is the unusual boss** (Q-191). It is the Crown Spires' master and lives on the Sealed Floors, twelve
walled-off floors of Meridian Stack 77 (a new hidden place). Its weakness shakes its nerve rather than stunning it,
and it calls the hollowed to its side. The draft also adds the Old Cistern, an open sewer under the Saint Voltage
market, so the Sumps' creatures have a wild place to live.

## Questions for the owner

| # | Question | Recommendation |
|---|---|---|
| Q-248 | The Market Road's north derives a band of 5 to 7, below its own icefang wolves (level 9). Should it get an authored band? | Yes, 8 to 11. It keeps the wolves and the Rime Shamblers as the north's own, and keeps the alpha (14) above them. |
| Q-249 | Should Aurelia's Ashen East get a master of its own (the Cinder Colossus), beside the Hollow Archon as the world's boss? | Yes. A region master is optional, and the Ashen East's war machines asleep under the glass make a natural one. |
| Q-250 | Vesper-9 has no road network to derive bands from. Should it take the bands proposed above? | Yes, until World Forge's Vesper-9 is rebuilt with roads. |
| Q-251 | Should the drafted creatures go into the bundles as written, or with changes? | Owner's review. |
