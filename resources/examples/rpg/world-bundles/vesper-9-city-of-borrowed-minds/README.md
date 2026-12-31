# Vesper-9: City of Borrowed Minds

A ready-to-import cyberpunk authoring world for the Omnix RPG World Library. The setting is a drowned vertical megacity in 2099 where corporations own essential infrastructure, identity is a licensed service, memories can be repossessed, and an emergent intelligence may be trying to preserve every contradictory version of the people the city erased.

## Build the import file

```bash
python resources/examples/rpg/world-bundles/vesper-9-city-of-borrowed-minds/materialize.py
```

This writes:

`resources/examples/rpg/world-bundles/vesper-9-city-of-borrowed-minds.omnix-world.zip`

Bundle SHA-256: `7ca37a38c015fd63cd94f16a0b2749a02062b57da474a08e69686bab813cf8f9`

Open **Worlds & Campaigns**, select **World bundle**, choose the generated ZIP, and import it. Leave the optional world ID empty to use `world:vesper-9-city-of-borrowed-minds`, or provide another ID to create a clone.

The import is an authoring world with all lore topics ready. It intentionally does not include compiled maps, releases, runtime scenarios, or image files; those can be produced in the normal World Forge workflow after import.

## Author additions

Three files beside the catalogue are applied when the bundle is built (`materialize.py`):

- `lore-additions.json`: lore the catalogue lacks, appended to its topics. Three people at Black Rain Station (Ines
  Okoro, a guide who will join the hero; Pell Sato, a platform vendor; Dex Marlowe, a bunkhouse keeper), two
  consumables (the Stim Patch and the Ration Bar) and the Clean Licence Frame Oren Pike sells. A gentle opening for new players, Last Call at the Undertone, and
  its intro quest, A Clean Signal. The first quests of the main story for the other two openings: A Day for a Bunk
  (Dex Marlowe was paid with a certified day of a stranger's life, at Black Rain Station) and A Shift Nobody Worked
  (one of Juno Rask's crane hands remembers a shift he never worked, at Tidebreak Docks). That one is a question with
  two more under it (`docs/rpg/design/deep-quests.md`, section 3): its layers, the five people of the docks who know
  something of it, the five spots of Tidebreak Docks that can be searched, a child's red mitten, and the Union Meal Chit she pays with.
  To go as somebody else (`docs/rpg/design/stealth-and-intrigue.md`): a Filter Hood (Pell sells it), a Kestrel Duty
  Jacket, a Courier Slicker and a Skinprint Kit (Oren does); couriers may call at Halcyon Memory Clinic and Meridian
  Stack 77. Halden Ferris, hearing officer of the Continuity Window at Black Rain Station, judges the cases of its watch.
- `map-atlas.json`: what each place is on the map (a town, a building in it, a site, a venue) and how its regions lie. The five settlements of the economy exist because this file says so.
- `play-sections.json`: how the world plays, as the world editor's draft, which publishing writes into the revision.
  Today, its economy (Pell's goods, Dex's bunks and noodles, Brother Static's repairs, the shared bunks at the station, the docks and the Undertone, and Tamsin Rho's news) and the
  steps of every quest: A Clean Signal, and the six contracts (Contract Zero, Borrowed Face, The Last Honest Backup,
  Strikebreaker Protocol, The City Beneath the Tide, Choir in the Static), each its lore's objectives as steps (reach
  a place, talk to someone, pass a check) with its choice as branches that leave a world fact. Without steps a
  contract had no objective to offer and completed by visiting its places. Each person's routine (where they are and
  their lore's goal, with word of it after a day) and what they know: what they say openly, and the trouble they are
  in now, told without their hidden truth and marked as a hook, so a game master's story can start from it or from a
  promise to help with a goal (`docs/rpg/design/dynamic-quests.md`). What costs people something is marked
  (`docs/rpg/design/real-people.md`): what Pell saw of the body is weighed, so he asks before he tells it; the frame
  of A Clean Signal is an item Oren sells at 6 silver, with Brother Static's referral, and Brother Static wants it
  in hand; Mara keeping the coldcase and Tamsin running the trace in Borrowed Face are work they ask something for.
  People's profiles are written for the world when they are first met. The other sections are still inferred from
  the lore.
  Ines Okoro's own story (`personal_story`, `docs/rpg/design/party.md`, 7) is *The Okoro Debt*: what Helix holds
  over her sister, read from the account on Halcyon Memory Clinic's billing floor. Offered once she counts the hero a
  friend, and written for the owner's review.
- `main-story.json`: the world's main story, "Whose Yesterday", written into the world's metadata
  (`docs/rpg/design/main-story-sample-vesper.md`): Helix Meridian's Continuity Board behind it, A Clean Signal as its
  prologue at the Undertone, each other opening's own first quest (`openings`, Q-144: A Day for a Bunk for Borrowed
  Night, A Shift Nobody Worked for Black Rain Rising), and the epic fact `memory_title` its finale sets.
- `fact-effects.json`: what the world's facts change, added to the play sections' `fact_effects`: each value of
  `memory_title` (`owned`, `held_in_trust`, `personal`) moves the hero's standing with Helix Meridian, the Ghostline
  Collective or the Civic Continuity Authority, and changes what Halcyon's lobby shows.
- `known-at-start.json`: what anyone in Vesper-9 knows when a campaign begins, so the Lore tab opens with it: the
  overview page and entries of the setting, history, districts, organizations, cultures, technology, gear, roles and
  laws as public, networks and threats as partially known, and the places' overview page. People, quests, crises,
  encounters and openings stay game-master canon until play reveals them; hidden truths are never shown either way.

Its groups that govern are polities (politics.md, section 23; `lore-additions.json`'s `amend`, applied by `materialize.py` to the catalogue's rows): the Civic Continuity Authority (civic, over every district, its blocs the corporations and its own Continuity Council, Public Advocates and Automated Compliance), Helix Meridian (corporate, sovereign over Meridian Stack 77 under the Authority's licence), Kestrel Dynamics and Orison Cloudworks (corporate, blocs in the Authority with no ground of their own) and the Red Knives Union (a syndicate, its strike coordinator Juno Rask). Their offices, blocs, shares and stances are Claude's, and wait for the owner's review.

What its people believe (belief-and-culture.md, section 13; `play-sections.json`'s `belief`): the Continuity Charter, the Authority's civic creed, sworn at a clerk's first stamp and read on Charter Day, held most in the Crown Spires; the Litany of Erased Names, a street faith of the docks, the sump and the Drowned Ward, kept at night in the Null Chapel (its sanctuary and its place of pilgrimage); the undercity's culture (water funerals and the Lantern Drift) and the spires'. The creeds, cultures and shares are Claude's, and wait for the owner's review.

Its powers (powers.md; `powers` in `progression-tree.json`, with `lore-additions.json` and `play-sections.json`): Netcraft, learned by study and done through gear. Everything the veil diver does needs a veiljack deck in their pack; the coroners' overlay is studied alone. It is quiet, and going past the pool leaves a trail its owner can follow. Tamsin Rho teaches the diver's programs and Brother Static the overlay; Pell Sato sells the burned dive manual and the coroners' notes, Oren Pike the ghosthand's. The watch at Saint Voltage Market forbids Netcraft without the Authority's Mesh-work Permit, sold in the Sump Levels. The teaching, the writings and the law are Claude's, and wait for the owner's review.

Its creatures (`docs/rpg/design/enemies-world-drafts.md`, Vesper-9's seven): Scrubber Drone, Sludge Mender, Hollowed Courier, Lockdown Warden, Grey Bloom, Vat Hound and The Quorum, with where they live, how they fight and what they are weak to (`bestiary`, which also writes those of the six threats the catalogue had). Two wild places come with them: the Old Cistern, an open sewer under the night market, and the Sealed Floors, twelve walled-off floors of Meridian Stack 77 that are nobody's until the hero finds them.

Its paid work (guilds-and-fixers.md; `brokers`): Nell Kessick's book, a Ghostline fixer at the Undertone, with written gigs, its own words (gig, gig list, street cred) and two goals people would hire someone for.

What follows from what the hero does (delayed-consequences.md, conduct-and-character.md): the facts the six contracts leave have effects in `fact-effects.json`, some at once and some days later, each with the reason the player is told; deeds that people talk about set facts of their own (`deed_facts`: letting someone walk, killing someone who had yielded, robbing Pell); some branches of a contract open only to a hero known for the conduct they ask. The contracts ease the city's five pressures as they are done.

Its weather and shelter: which of its places are indoors, underground or open to the rain, so a severe storm, a curfew and the narrator agree about who is out in it. Its creeds name who may lead their rites: an archivist for the Litany, an inspector for the Charter. The autocab goes six hops, which crosses the city; vehicles are hired, and a ride mended ("Ride repair"), where the lore has somebody for it.

Its old stories (`docs/rpg/design/finds-and-old-stories.md`; `old_stories` and `texts` in `play-sections.json`), each put
together from things found and read, and told by nobody until then. *Nine lanterns*: whom Odile Marsh hid from the licence
sweeps, from a plate over a door in Lantern Street, a ledger at the Null Chapel and the loft over the cobbler's shop, which
is on no map until somebody finds it. *Sixty-one coats*: how the warden of the eastbound platform came to be alone with her
passengers' coats on Black Friday, from a board at Black Rain Station and what still lies on the Dead Mile. *One lift a
night*: who worked Crane Two through the strike of '88, and why, from the strike book at Tidebreak Docks, the crane's cab and
a box at Slip Nine. Tamsin Rho, Dex Marlowe and Oda Brandt have something to say to whoever tells them.

All of this (2026-12-22, the old story 2026-12-24) is Claude's, and waits for the owner's review.

Whom its people know, what they can do and what they want from life (social-life.md, section 3; npc-lives.md, sections 3 and 4). `lore-additions.json`'s `amend` gives thirteen pairs their ties, each side its own word and warmth, and four people their trades: Brother Static and Dr. Selene Kade master healers, Dex Marlowe able in cooking, Ines Okoro in guarding. `play-sections.json` marks five goals as wishes: Brother Static would teach somebody to mend a body, Ines Okoro would learn enough medicine to keep a client alive, Pell Sato would show somebody how to run a counter, Wil Tarrow would learn to mend people after seeing what was done to Lomax, and Sefa Hask would learn to mend machines, since she will not go back up to run them (the last two chosen by the owner, 2026-12-24). Nobody else has one: their goals are the story's, or they hold an office, run gigs or keep the watch, which the rules leave alone. Every line rests on what the lore says openly, never on a hidden truth (what Dr. Kade is to Mara, or Tamsin's suspicion about Ilya). All of it is Claude's, and waits for the owner's review.

What makes its people ill (disease-and-medicine.md, section 13). `play-sections.json`'s `illnesses` names drift flu, condenser lung, canal gut, the Sump Rot and septic wounds. `lore-additions.json` adds one crisis, the Sump Rot, in the Sump Levels: a sickness that breaks out in a settlement there once it grows bad enough. Brother Static and Dr. Selene Kade treat the sick (`heals`), and every bloc has a leaning on sickness, which decides whether its council shuts a stricken district. No creature here carries an illness in its bite. All of it is Claude's, and waits for the owner's review.

What its people make (professions.md; `professions` in `play-sections.json`, the things and what people teach in `lore-additions.json`): medtech and fabrication, the city's words for healing and smithing, can each be followed to a master's piece. Selene Kade now sells stims and clinic ampoules at the Halcyon clinic, rents its table and teaches her Second Pulse; Brother Static teaches the Coldfeed Pistol. Metal, timber and salvage come from Tidebreak Docks, scrap from Black Rain Station. The three things, the recipes, prices and what the ground bears are Claude's, and wait for the owner's review.

What its people play (leisure.md, section 6; `games` in `play-sections.json`, each festival's `contest` in its `belief`): static, which is chance; quorum, a game of wits; and deck running, which is quickness. The undercity runs the decks at the Lantern Drift, and the spires sit down to quorum at the Founders' Gala. The games and contests are Claude's, and wait for the owner's review.

How its creatures fight on the squares (fight-tactics.md, sections 6 and 9; `play-sections.json`'s `bestiary`): a Cerberus Squad works round its target and turns on whoever hurt one of its three; Glass Wasps are quick and come from two sides; a Pale Choir Drone is two squares wide, slow, and holds the ground it patrols; the Nullborn hold theirs too; collectors and the Echo-Sick come straight on. All of it is Claude's, and waits for the owner's review.

What its quests give (`docs/rpg/design/after-hollowmere-plan.md`, section 5; `promises` in `play-sections.json`): each reward its lore promises has a kind and pays once: money, a thing, somebody's regard, or what the hero comes to know. A reward that is only a way into a place the city keeps shut, as *Pre-charter access* is, is said and gives nothing more. All of it is Claude's, and waits for the owner's review.

## Included content

The bundle contains all 18 Cyberpunk profile topics shown by the World Profile Preview:

1. World Overview and Setting Rules
2. History and Timeline
3. Megacities, Districts and Corporate Zones
4. Places, Facilities and Points of Interest
5. Corporations, Gangs, Governments and Institutions
6. Cultures and Subcultures
7. Actors and NPCs
8. Networks, Virtual Spaces and Artificial Intelligences
9. Technology and Augmentations
10. Weapons, Equipment, Vehicles and Commodities
11. Roles, Archetypes, Skills and Talents
12. Threats, Drones, Security Forces and Engineered Creatures
13. Economy, Services, Laws and Surveillance
14. Current Conflicts and Pressures
15. Quests, Jobs and Contracts
16. Encounter Seeds
17. Opening Threads
18. Opening Scenarios and One-Shots

The catalogue's topics hold 91 canonical entries, before the additions above: 5 historical eras, 5 districts, 7 locations, 6 factions, 4 cultures, 8 major NPCs, 4 networks and AI spaces, 6 augmentations, 8 equipment entries, 5 playable archetypes, 6 threat types, 4 economic and legal systems, 5 advancing world pressures, 6 contracts, 6 encounter seeds, 3 opening threads, and 2 launch scenarios.

Every topic has a three-paragraph overview. Every canonical entry has multi-paragraph lore covering its public role, ordinary lived detail, hidden truth, and consequences. NPCs include goals, dependencies, pressures, next actions, reaction conditions, knowledge limits, and speaking styles. Factions have resources, dependencies, internal divisions, current objectives, next actions, failure responses, and visible signs. Pressures include current state, next tick, escalation conditions, and observable evidence.

## Image prompts only

No image assets are generated or embedded. Every image-enabled entry includes:

- `image_role`, matching the profile role in the preview;
- `image_prompt`, written for grounded cinematic cyberpunk RPG art;
- a shared prohibition on rendered text, logos, watermarks, and UI overlays.

The bundle manifest therefore has an empty `assets` collection. Prompts remain attached to the lore entries so artwork can be generated and assigned manually.

## Core campaign

The campaign begins as residents suffer stolen or contradictory memories, the Red Knives Union prepares a general strike, the Tidebreak seawall begins to fail, Helix and Orison fight over corporate succession, and the emergent intelligence called **Moth** communicates through dreams, transit audio, and erased identities.

The central question is not merely whether Moth is alive. It is whether a city built on licensed identity can recognize any person—human, copied, composite, erased, or artificial—whose existence is inconvenient to its owners.

### Last Call at the Undertone

A gentle level-one opening for players new to the city, at the Undertone, a neutral nightclub in a retired pump chamber. The hero's day licence is glitching; Brother Static will fix it if they fetch a clean frame from Oren Pike at the night market next door. An errand with no fight in it, which introduces the city's people, places and rumours (A Clean Signal: talk to Brother Static, see Oren Pike at Saint Voltage Night Market, return).

### Borrowed Night

A level-one opening at Black Rain Station. A dying courier with the player's face arrives carrying a sealed memory coldcase as Kestrel locks down the platforms and the twenty-year-lost ghost train approaches Platform Zero.

### Black Rain Rising

A strike-and-disaster opening at Tidebreak Docks. A contraband container holds stolen identities beside missing seawall pump controllers, forcing the party to balance worker solidarity, flood safety, evidence, and the lives stored inside the cargo.

## Source layout

The curated Python catalogue is compressed into reviewable Base64/zlib parts under `catalogue-parts/`, following the repository's existing sample-bundle approach and avoiding Git LFS. The materializer verifies the catalogue checksum, creates deterministic `manifest.json` and `world.json` entries, and writes a checksummed Omnix world ZIP with no binary assets.
