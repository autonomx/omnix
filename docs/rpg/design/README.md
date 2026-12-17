# RPG gameplay design pack (RQ-5.0)

Status: **approved for implementation, 2026-10-23.** The owner accepted the roadmap's gameplay decisions
(`docs/RPG_PRODUCTION_ROADMAP_2026-10-23.md` §7, Q-1); the numbers below are first values, tuned by the balance
simulation (RQ-5.3, RQ-5.5) and the owner playtest (RQ-9.2), and recorded here when they change.

Each gameplay package (RQ-5.1–5.7) has a one-page note in this folder written from the template below. A note says
what the player experiences, the rules that decide it, the state it changes, what the narrator is told, and the
playthrough scenarios that prove it. Implementation follows the roadmap's architecture: a resolver in the owning
mechanic (§4.3) returns `StateChange` values; the narrator only phrases the outcome.

| Note | Package | Required for G1 Strong |
|------|---------|------------------------|
| [stakes.md](stakes.md) | RQ-5.1 Stakes: defeat, injuries, fleeing | yes |
| [checks.md](checks.md) | RQ-5.2 Skill checks outside combat | yes |
| [progression.md](progression.md) | RQ-5.3 XP, levels, skills | yes |
| [quests.md](quests.md) | RQ-5.4 Multi-step, branching, failable quests | yes |
| [economy.md](economy.md) | RQ-5.5 Sinks, sources, prices that move | stretch |
| [encounters.md](encounters.md) | RQ-5.6 Creature behaviour, negotiation, stealth | stretch |
| [rewind.md](rewind.md) | RQ-5.7 Undo and save points | yes |
| [world-forge-campaigns.md](world-forge-campaigns.md) | RQ-2.8 A World Forge campaign plays from a world | yes |
| [world-authoring.md](world-authoring.md) | RQ-4.1 An author writes how a world plays | yes |
| [world-forge.md](world-forge.md) | World Forge: a model's world that publishes and plays every system | no |
| [storytelling.md](storytelling.md) | Storytelling depth: a scene, not a summary (plan, 2026-12-04) | no |
| [scene-prose.md](scene-prose.md) | Scene prose: a turn reads as one written scene; narrator craft, ambient colour, a person's answer as prose with marked quotes, quotes shown with the speaker's portrait (plan, 2026-12-09; Q-148, Q-149 decided; not built) | no |
| [maps.md](maps.md) | Maps: world, region, town and interior, drawn in code from a world's atlas (plan, 2026-12-05) | no |
| [looks.md](looks.md) | How people, creatures and items look: one look record from closed lists, drawn by a parts kit in the world's style or painted by the World Forge, things met in play as campaign targets (plan, 2026-12-11; Q-283 to Q-293 decided; building) | no |
| [dynamic-quests.md](dynamic-quests.md) | Dynamic quests: a conversation becomes a story quest; quest log management (built 2026-12-06, `80733a77a4`) | no |
| [director-quests.md](director-quests.md) | Director quests: a player's or author's premise or story becomes a full story quest (plan, 2026-12-06) | no |
| [designed-voices.md](designed-voices.md) | Designed voices: a character's own voice made from their description by Voice Studio's design engine, castable, kept for the whole world; RPG and Storyteller (plan, 2026-12-09; Q-153 to Q-160 decided, automatic mode on by default; not built) | no |
| [population.md](population.md) | Population: a town's people made when the hero first arrives, the world's and copied per campaign (plan, 2026-12-06) | no |
| [ability-trees.md](ability-trees.md) | Ability trees: the world's paths, points for skill ranks, abilities and attributes, augments, respec (built 2026-12-06, uncommitted) | no |
| [settings.md](settings.md) | Settings: the player tunes needs, time pace, danger, prices, experience, checks and world activity; the wizard's choices are presets (built 2026-12-07, uncommitted) | no |
| [needs.md](needs.md) | Needs: hunger, thirst and fatigue rise with time; journeys eat from the pack; foraging; going without wears the body down; food quality and timed effects (plan, 2026-12-07; Q-76, Q-78 decided, not built) | no |
| [memory.md](memory.md) | Memory: people remember what the hero confided, promised and did, for the whole campaign (plan, 2026-12-07; Q-68 to Q-75 decided, ready to build) | no |
| [game-master-directions.md](game-master-directions.md) | Game master directions: the player tells the game master what they want next, in their own words (built 2026-12-07, uncommitted; Q-49 to Q-54 decided; model gates left) | no |
| [main-story.md](main-story.md) | Main story: an expanding story that starts personal and grows epic, with several story threads, acts written by the game master from what happened, forces on a clock (plan, 2026-12-08; Q-91 to Q-122 decided; agent-reviewed in 4 rounds; Aurelia sample approved as the benchmark) | no |
| [main-story-sample-aurelia.md](main-story-sample-aurelia.md) | Sample main story for Aurelia: the author's arc, act 1 in full, the later acts and two side threads (approved by the owner as the benchmark, Q-122) | no |
| [main-story-sample-vesper.md](main-story-sample-vesper.md) | Sample main story for Vesper-9, "Whose Yesterday" (first draft, 2026-12-09, Q-99; agent-reviewed in 3 rounds; the owner kept its force; needs bundle content) | no |
| [main-story-sample-market-road.md](main-story-sample-market-road.md) | Sample main story for the starter town, "The Lamp Under the Hill" (first draft, 2026-12-09, Q-99; agent-reviewed in 3 rounds; the owner gave the town two factions and a history topic; needs bundle content) | no |
| [dice.md](dice.md) | Dice on screen: the hero's rolls shown as dice, offered before the roll and rolled by the player's click (built 2026-12-08 on branch `rpg-dice`, merged to main 2026-12-09; Q-123 to Q-127) | no |
| [real-people.md](real-people.md) | Real people: everyone has a bio and a personality; nobody helps a stranger for nothing; asks, arranged quest steps, a hidden personality on the person's card (plan, 2026-12-08; Q-131 to Q-143 decided; agent-reviewed against the code in 8 rounds, satisfied (the last two on the asks' paths); three forwarded reviews taken; not built) | no |
| [item-descriptions.md](item-descriptions.md) | Item descriptions: a thing that came with none is described once for its world by the default chat model, on its lore or inventory card (built 2026-12-08, uncommitted; Q-129) | no |
| [party.md](party.md) | The party: companions join only if willing (or for a wage), judge the hero's deeds by their leanings, carry orders that matter on the road, grow, have needs, speak unasked, have their own stories, and can leave or (in hardcore) die and romance (plan, 2026-12-10; Q-161 to Q-181 decided, family deferred to its own note; agent-reviewed against the code in 3 rounds, SATISFIED; Q-182 to Q-185 decided; no open questions) | no |
| [enemies.md](enemies.md) | Enemies: habitats and ecology decide where creatures are met and how often, site kinds and endings, levels and regions' danger bands, ranks that change behaviour, bosses and region masters, loot types, creatures the game master designs, larger bestiaries (plan, 2026-12-10, seventh draft; review round 1 taken; agent-reviewed in 5 rounds, satisfied; Q-186 to Q-193, Q-199 to Q-201, Q-204 decided; Q-194 to Q-198, Q-202, Q-203 open; not built) | no |
| [gear-and-items.md](gear-and-items.md) | Gear and items: item kinds whose numbers come from kind, rarity and level inside the slot budget; properties; things used up that do what their words say; tools that help checks; comparing gear; definitions kept apart from their instances, which snapshot their numbers; carrying and the dead weight fields (plan, 2026-12-10, sixth draft; forwarded reviews 1 and 2 taken; agent-reviewed against the code in 4 rounds, SATISFIED; Q-210 to Q-223 decided 2026-12-10, every recommended answer; ready to build; not built) | no |
| [world-economy.md](world-economy.md) | World economy: a world that makes, moves, owns and owes; per-world currency, accounts with exact conservation, holders and item-level stock, settlements, labour and households, prices from supply, caravans, seasons and events, treasuries and laws, the hero's livelihood, crafting, crime, classes, credit, property, trade runs (plan, 2026-12-10, eighth draft; two forwarded reviews; agent-reviewed against the code in 5 rounds, SATISFIED; Q-224 to Q-247 decided) | no |
| [crime-and-law.md](crime-and-law.md) | Crime and law: things belong to people; theft, pickpocketing, trespass and break-ins rolled against who is watching; witnesses report by temperament; one record per law, word travelling town to town; arrest, fines, the cells, bribes; bounties on the hero and for the hero; stolen goods recognized (plan, 2026-12-10, seventh draft, frozen for owner decisions; forwarded reviews 1 to 3 taken, round 3 approved the architecture; agent-reviewed against the code in 4 rounds, SATISFIED; takes over the economy's built law record; Q-248 to Q-266 open, Q-263 withdrawn) | no |
| [weather-and-seasons.md](weather-and-seasons.md) | Weather and seasons as rules: one reading of the sky per region, read by needs, roads, foraging, wayside encounters and noticing; world calendars and climates, seasonal roads (plan 2026-12-11, third draft after forwarded reviews 1 and 2; Q-267 to Q-282 and Q-294 to Q-298 decided; built: phases 1 to 3, a local's word on the weather and the play screen's weather hover; agent-reviewed, SATISFIED) | no |
| [travel-modes.md](travel-modes.md) | Travel modes: rides known by role (mount, pack, wagon, vehicle) and named by each world or its era's kit (pre-industrial, industrial, modern, future, post-collapse); feed and fuel; routes by way (road, track, water, rail, air); routes kept on the graph; hired lines on services or called, trips kept across nights and hold-ups, one event by the ride's length; time as moving, resting and waiting; the party's means; the quickest way (plan, 2026-12-11, seventh draft: forwarded owner reviews 1 and 2, agent code review rounds 1 to 4 (round 4 SATISFIED), then forwarded owner review 3 approving the architecture, frozen; Q-324 to Q-342 open, built on the recommendations; built: phases 1 to 3; agent-reviewed against the code in 4 rounds, round 4 SATISFIED) | no |
| [guilds-and-fixers.md](guilds-and-fixers.md) | Guilds and fixers: brokers of paid work in each world's own words (a guild, a fixer, a sheriff's office); a board of jobs drawn from the world's real troubles; grades the world names, certified or reputed, earned and lost; joining, rivals, perks; the people on the broker's floor to recruit (plan, 2026-12-11, fourth draft; forwarded reviews 1-2 taken; forwarded round 5 taken; agent-reviewed against the code in 7 rounds, SATISFIED; Q-309 to Q-323 decided; built 2026-12-11, all six phases; agent code review SATISFIED in round 2; merged to `main`) | no |
| [family.md](family.md) | Family: the world's families as ties rules can read (partner, parent, sibling, guardian) and age bands; kin pass word, learn what the hero did to their kin, grieve and may feud; a wedding after romance's vow, by the world's customs, and matches arranged by houses; a home and household; children born, adopted, fostered or taken in, growing by a family pace, cared for, never in danger; lines and heirs for politics (plan, 2026-12-11, sixth draft after forwarded reviews 1 to 3 and agent reviews 1 and 2 against the code: romance's `committed` makes a partner tie that family then owns, partner states and one current partner checked by the reducer for every writer, marriage wishes apart from romance and four ways to end a marriage, ties with explicit or derived stable ids, three readers (`kin_of` current, `kin_history_of` words, `lineage_of` descent for politics and estates), news drawn before a death's ties end on a due day fixed at the event, birth dates where ages are known and approximate ages otherwise, fostering as guardianship, a carer set with the hero among them and one care state machine, property upkeep, household expenses and carers' wages on separate accounts, a lost home, milestones committed by code, estates by their own reading, politics' relations keeping their causes (Q-431), structured family at creation, child safety refused by the reducer through a foundation kinship reader (`CombatAdvanced` and war's captives in `HARMS`, minors in `direction.protected()`), seven requests to the politics plan; Q-377 to Q-407 and Q-431 open; agent review SATISFIED in round 3; not built) | no |
| [news-and-reputation.md](news-and-reputation.md) | News and reputation: one word per event, told by transmissions between settlements at the road's speed, each one's arrivals fixed when told (crime's word and family's news on the same rule); the truth kept while the telling blurs by distance; the hero's deeds heard of where they were seen or found, named or described; reputation as a reading of what a place has heard (fame, traits judged by each person's values, known on sight), fading; claiming, boasting, denying, lying and being found out, carrying word, a crier, buying silence; the world's rumours, force moves, deaths, politics' news and war's battles as word (built 2026-12-17, steps 1 to 5 on branch `rpg-word`, merged to main 2026-12-17 as document version 53, steps 1 to 6 with challengers; see its section 20; plan, tenth draft 2026-12-17: forwarded reviews 1 and 2 taken (the second approving the architecture); agent-reviewed against the code in 10 rounds, the third, fourth and tenth SATISFIED; rounds 6 to 9 made every deed of the hero's a word (an unreleased record where only the party saw it) with every foe down or yielded among its `subjects`, captured presence before the world's tick, per-person completeness after the upgrade (`records.people_before`, `dead_before`), `fought` only for a scene or an ordered tactic, tales matching others' words treated as claims, and steps 1 and 2 in one document version; the fourth's findings taken (a lie's actor the hero, a failed check an exposure, denials keyed apart, settlements as `land.settlement`'s units, places outside settlements); the fifth, after politics, war and travel modes merged, taken (the tick on the day scheduler, politics' news as word with a ruler's messengers and the economy's price news kept by their owners, word over water and air routes and past permits, the hero's part in a battle, the hero's own account at `near`, a person subject a witness whose memory records a true deed, a quest released at its giver's town, overhearing): one maker, the deed step last in the turn's consequences, silence through crime's `report_due`, found offences re-released unnamed, crime's notice stored as relative days, force moves keeping today's pacing; naming apart from a telling's detail, lies exposed per settlement on evidence the world has, one word per story; Q-408 to Q-430 decided 2026-12-17 on the recommendations, Q-418 as build now) | no |
| [living-world.md](living-world.md) | The living world: word carried by caravans, people moved by a beat and travellers on the road (a `carried` transmission to one settlement, one band worse); the world's people pairing, wedding, having children and dying of age off-screen, by code at each season's turn, with nobody the story needs taken (World lives setting); a chronicle of committed events outside the document, read by the player as far as the hero knows and by the game master as a digest. First draft 2026-12-17; Q-444 to Q-460 open; not built. |
| [politics.md](politics.md) | Politics: polities in each world's own political kit (feudal lords, corporations, councils, warlords, sects, syndicates and more), chosen per polity; five authorities over a place (sovereign, law, market, customs, occupier) with today's readers as baselines; `effective_laws` over the derived economy profile; an economy contract (obligations requested by politics, executed and reported by the economy; polity treasuries); a chronological day scheduler interleaving war, economy and politics; runtime polities; offices, eligibility and succession; blocs with public and private stances; scored proposals and sittings decided by code; legitimacy aggregated by kind; challenges; vassalage contracts; real wars with structured orders, battles, sieges by blockade, occupation, resistance and captives; corporate shares and boards; the hero's five kinds of influence and climb to rule (plan, 2026-12-11, eighth draft after forwarded reviews 1 and 2 and agent review rounds 1 to 5: policy authority per proposal and revenue recipient, scopes region > settlement > location, martial law through `watch_rows`, dues on net receipts held in escrow with no runtime mint, every daily system on a day's turn-over, minutes or close with `DayBegan` as the guard and calendar throttles, equivalence on a midnight-cut test fixture, policy authority and revenue recipient per policy, scope inheritance, martial law as a watch row, dues on net receipts with no runtime mint, every daily system in the scheduler with calendar throttles, selection apart from passage, charter boards and control without identity change, local secession and risings; Q-338, Q-346, Q-347, Q-349 decided; Q-339 to Q-376 otherwise open; agent review SATISFIED for build steps 1 to 3; not built) | no |

## Note template

```
# <Package>: <one-line promise to the player>

## What the player experiences
## Rules (deterministic; seeded rolls named by purpose)
## State it changes (StateChange types)
## What the narrator is told
## Balance bands (if any)
## Scenarios (RQ-0.3 suite)
## Out of scope
```

## Balance bands

The balance simulation (RQ-5.3) plays 500 scripted turns per world with a deterministic "reasonable player" policy
(rest when HP < 40%, buy food when hunger > 60, take every quest offered, fight what the world spawns, flee below
25% HP) and fails when a band is broken.

| Measure | Band after 100 turns | Band after 500 turns |
|---------|----------------------|----------------------|
| Player level | 2–4 | 5–9 |
| Purse (in copper; 1 silver = 10, 1 gold = 100) | 50–2,000 | 200–10,000 |
| Fights won / fights started | 0.55–0.90 | 0.55–0.90 |
| Defeats | ≤ 3 | ≤ 10 |
| Turns spent below 25% HP | ≤ 15% | ≤ 15% |
| Hunger ≥ 80 (starving) | ≤ 5% of turns | ≤ 5% of turns |
| Quests completed | ≥ 1 | ≥ 4 |

## Playtest rubric (RQ-9.2)

The owner scores each dimension 1–5 after a session; G1 Strong needs a mean ≥ 4 on stakes, choice and progression.

| Score | Stakes | Choice | Progression | Living world | Clarity | Speed |
|------:|--------|--------|-------------|--------------|---------|-------|
| 1 | Nothing I did could go wrong | Every turn had one sensible move | Nothing about me changed | The world stood still | I could not tell what happened | I waited and lost the thread |
| 3 | Some risks felt real | I weighed options now and then | I grew, but it did not change how I played | Things happened, mostly off to the side | I usually knew what changed | Waits were noticeable but bearable |
| 5 | Risk shaped my decisions | Meaningful forks most turns | Growth opened new ways to play | The world moved and I moved it | I always knew what changed and why | It felt immediate |
