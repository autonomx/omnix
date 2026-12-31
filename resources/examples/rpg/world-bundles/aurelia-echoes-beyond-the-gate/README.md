# Aurelia: Echoes Beyond the Gate

A ready-to-import fantasy isekai world for the Omnix RPG World Library.

## Build the import file

The original checksummed world data remains stored as nine reviewable Base64-compressed parts so the repository does not depend on Git LFS. Eleven production WebP artworks are committed beside the materializer under `artwork/`.

```bash
python resources/examples/rpg/world-bundles/aurelia-echoes-beyond-the-gate/materialize.py
```

This writes:

`resources/examples/rpg/world-bundles/aurelia-echoes-beyond-the-gate.omnix-world.zip`

Bundle SHA-256: `86014354caad33c193d71d094d8e644fc1158889e5b551823bc25667878570e9`

Open **Worlds & Campaigns**, select **World bundle**, choose the generated ZIP, and import it. Leave the optional world ID empty to use `world:aurelia-echoes-beyond-the-gate`, or enter another ID to create a clone.

## How it plays

Aurelia's author wrote its people's days (`play-sections.json`): where each of the ten is, hour by hour, and their goals. By day everyone keeps their place (Liora in the grove, Miri and Seraphine at the guild, Orik, Brindle and Rhea in the village); evenings and nights differ (Liora by the inn's hearth, Brindle pitching at the guild, Rhea checking the pass's barricades, Naia at the grove at dawn).

The author also wrote its pressures, how its creatures fight (the deeper the place, the stronger what lives there: the pass's Sky Mantas at level 4, the ashen Glass Wights at 5, the Loom's Rootbound Knights at 6, the Hollow Archon at 10), and every quest's steps: the first night ends with a companion chosen, the phone is mended and its voice followed and named, Orik's daughter's memory is won back past the Loom's knights (and pays the Moonroot Key), and the finale needs that key, the descent, Malrec, the Archon, and a choice of the gate's fate. Its main story (`main-story.json`) starts at Gateborn on *First Night in Aurelia*; the other two openings begin it on their own first quests (`openings`, Q-144, carried in by `lore-additions.json`): *A Page Cut from the Registry* at the Wayfarers' Guild (Guild Initiation) and *The Lost Scholar's Notes* at the Moonroot Ruins (Moonroot Expedition). Its economy and knowledge are still played from its lore. Its four roads leave Valecourt, Cinderhold and the Hollow Meridian unreached; a launch joins each to them (`lore_sections.joined_routes`).

Liora Fen's profile (who she is apart from her job: real-people.md, 1) is her author's, set by `lore-additions.json`'s `amend` on her character row; it brings her willingness to join a newcomer's party to **give** (party.md, 1), and waits for the owner's review. Her leanings (mercy, honesty and loyalty, all for: party.md, 2) are set the same way, and her own story is *The Wardens' Last Patrol* (`personal_story`, party.md, 7): the warden's cord at the grove, the patrol log under the Skybridge Pass's oldest cairn, and what its last entry says. Both wait for the owner's review.

What makes its people ill (disease-and-medicine.md, section 13): `play-sections.json`'s `illnesses` names echo fever, moonwell flux and echo-bite, which an Echo Wolf's bite carries, and its pressure *Echo fever in the March* breaks out in a settlement of the Starfall March once it grows bad enough. Naia of the Open Hand treats the sick (`heals`), and every bloc with a polity has a leaning on sickness, which decides whether its council shuts a stricken settlement (both in `lore-additions.json`). All of it is Claude's, and waits for the owner's review.

Its atlas (`lore-additions.json`'s `map_atlas`) says what each of its places is, as its lore does: Valecourt a city, Cinderhold a town, Starfall Village a village, and the Wayfarers' Guild a hall of that village, which can therefore burn and be repaired (building-and-places.md, section 12). The rest of its towns' houses are no places of their own.

It holds three old stories (finds-and-old-stories.md; `old_stories` and `texts` in `play-sections.json`, the places and the books in `lore-additions.json`), each put together from things found and read. *Two winters of letters*: what Starfall's letter carrier did in the Nine-Banner War, from the names cut in the grove's oldest trunk, what is left in the old post box by the moonwell, and the desk and the pigeonholes of the sorting room behind the guild's shelves, which is on no map until somebody finds it. *The hundred of Skybridge*: who held the bridge for nine days, from the stone to them, the garrison's kitchen book and the wall walk. *Shut from this side*: what became of the gatewright's daughter, from the threshold, the post and the fallen leaf of the gate at Moonroot. Orik Stonewake, Captain Rhea and Elyra Moonroot have something to say to whoever tells them. A notice by Valecourt's engine hall belongs to no story. The stories, their words and the room are Claude's, and wait for the owner's review.

How its creatures fight on the squares (fight-tactics.md, sections 6 and 9; `play-sections.json`'s `bestiary`): the Sky Manta is two squares wide and quick; the Glass Wight goes for the weakest; the Rootbound Knight holds its ground and is slow; Echo Wolves are quick and come from two sides; the Hollow Archon is two squares wide with a reach of two, comes from two sides once it splits, and is slow at the last. All of it is Claude's, and waits for the owner's review.

The sections are written in the way a world author writes them, by the world library's own lifecycle: `author_play_sections.py` imports the bundle into a disposable database, saves and publishes the sections (a new world revision, each opening pinned to it), exports the world, and writes its `world.json` into the source parts, the checksum above and this README.

```bash
OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \
    python resources/examples/rpg/world-bundles/aurelia-echoes-beyond-the-gate/author_play_sections.py --allow-database <disposable db>
```

What its people make (professions.md; `professions` in `play-sections.json`, the things and trades in `lore-additions.json`): smithing and carpentry can each be followed to a master's piece. Hollis Brask is a master smith and Elyra Moonroot an able carpenter; the makings of the skybridge crossbow and the Cloudspine longbow are in the Bridge-bowyer's Roll, sold at the Wayfarers' Guild. Skybridge Pass and Starfall Grove bear metal, which no market in Aurelia deals in. Three things were added for it: the Foundry Row Sword, the Cloudspine Longbow and the roll. The recipes, prices and what the ground bears are Claude's, and wait for the owner's review.

What its people play (leisure.md, section 6; `games` in `play-sections.json`, each festival's `contest` in its `belief`): falling shards, which are chance; star-shooting, with a bow; and stone-lifting, which is strength. The Free Marches shoot at the stars on Starfall Night, and the Crown's lands lift the stones on Crown Day. The games and contests are Claude's, and wait for the owner's review.

What its quests give (after-hollowmere-plan.md, section 5; `promises` in `play-sections.json`): each reward its lore promises has a kind and pays once: money, a thing, somebody's regard, what the hero comes to know, or what an ending leaves in the world. Six quests' reward lines were reworded in `lore-additions.json`, so that each says what is given. All of it is Claude's, and waits for the owner's review.

## Production artwork

The materializer replaces the earlier lightweight SVG placeholders while preserving the existing asset IDs referenced by maps and characters. The import contains:

- dedicated Aurelia cover art for the world-card catalog;
- Starfall Grove arrival art;
- portraits for Liora Fen, Archon Malrec, Princess Seraphine Valecourt, and Vael Ardyn;
- illustrated Starfall Village and Moonroot Ruins maps;
- Skybridge Pass and Wayfarers' Guild location art;
- an illustrated Aurelia world map.

The images are optimized for world cards, map/location previews, and character codex portraits while remaining embedded in the portable world bundle.

## Premise

During a citywide blackout on modern Earth, the protagonist is pulled through a broken Meridian Gate and awakens in Starfall Grove. Aurelia is a luminous high-fantasy world where memory, conviction, and unrealized possibility become magic. Earthborn arrivals can manifest remembered concepts as temporary powers, but overuse can erase the memories that made those powers possible.

The central campaign asks whether the way home should be closed, opened, or transformed into a guarded bridge between worlds.

## Included content

- 11 complete lore topics with append-only topic history;
- 10 named characters with biographies, goals, secrets, relationships, and speaking styles;
- 6 political factions;
- 3 creeds and 2 cultures (belief-and-culture.md, section 13; `play-sections.json`'s `belief`, and the polities' `creed` and devout blocs in `lore-additions.json`): the Choir of the Glass behind the Glass Synod, sung in Hollow Meridian; the Rootbound Remembrance of the Covenant, with its pilgrimage to the Moonroot Ruins; the Ashen Oath of the old legion at Cinderhold; the Free Marches' culture and the Crown's lands'. They are Claude's, and wait for the owner's review;
- the ways of its Aether (powers.md; `powers` in `progression-tree.json`, with `lore-additions.json` and `play-sections.json`): the schools are studied, turn on the caster past the pool and are plain to whoever sees them; the Echoes are a gift of the Earthborn. Liora Fen, Captain Rhea Sunward, Elyra Moonroot, Cassia Venn and Naia of the Open Hand teach, and Brindle, Rhea and Miri sell three writings. They are Claude's, and wait for the owner's review;
- 5 regions and a connected travel topology;
- 7 certified square-grid maps with portals, spawn points, zones, objects, and hazards (Valecourt and Cinderhold
  added by the evolution roadmap's EV-8, as grids without artwork yet);
- 3 published launch scenarios;
- 6 main quest arcs plus supporting adventure seeds;
- a Resonance magic system with five schools and Earthborn Echo abilities;
- economy, services, items, bestiary, religions, history, cosmology, and GM guidance;
- 11 checksummed production WebP artworks.

## Playable maps

1. **Starfall Grove** — the canonical arrival point beneath the broken gate.
2. **Starfall Village** — frontier market, inn, moonwell, and public quest board.
3. **Wayfarers' Guild** — registration, contracts, party formation, and training.
4. **Skybridge Pass** — a tactical mountain crossing above the cloud sea.
5. **Moonroot Ruins** — a memory-haunted dungeon containing the ancient Memory Loom.
6. **Valecourt** — the royal city of engines: the city gate, Foundry Row, the palace workshops and the canal.
7. **Cinderhold** — a walled refuge of black stone in the ash fields, its shrine court lit day and night.

## Launch scenarios

### Gateborn: First Light

The primary level-one isekai opening. Meet Liora Fen, survive an unstable rift, investigate a dead smartphone that rings without power, and reach the guild.

### Wayfarer Initiation

Begin after registration, form a party, choose a first contract, and investigate a Glass Synod infiltrator.

### The Moonroot Expedition

A level 3–5 opening for an established party entering the ruins to recover stolen memories before the Hollow Meridian wakes.

## Major characters

- **Liora Fen** — foxkin gatewarden, guide, and first companion.
- **Princess Seraphine Valecourt** — reformist princess-engineer rebuilding ancient gateworks.
- **Vael Ardyn** — exiled Ashen general seeking atonement.
- **Miri Kestrel** — hyper-competent Wayfarers' Guild registrar.
- **Orik Stonewake** — innkeeper and retired portal mason.
- **Naia of the Open Hand** — an Earthborn saint who arrived eighty years ago and has not aged.
- **Archon Malrec** — leader of the Glass Synod and keeper of the Hollow Meridian.
- **Brindle Gearwing** — kobold relic mechanic who builds impossible devices from Earth electronics.
- **Elyra Moonroot** — dryad memory archivist and guardian of the ruins.
- **Captain Rhea Sunward** — commander of Starfall Village's guard.

## Verification

The deterministic regression reconstructs the bundle, validates its SHA-256 through the production archive parser, verifies every artwork's stable asset ID, WebP MIME type, archive extension, and byte-size floor, and checks the lore, character, faction, map, scenario, and release counts.
