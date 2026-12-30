# Population: a town's people, made when the hero first arrives (plan, 2026-12-06)

Owner decisions: roadmap §7 Q-25 (every trading place has a named person to trade with; a minor person grows into a
full one when the hero gets involved), Q-26 (a town is peopled when the hero first arrives; the people are the
world's, copied per campaign; authored people stay; a world setting for how many, by default by the town's size) and
Q-27 (a city world's district is its town; homes are abstract; made per install; the World Forge route), Q-28 (the
app's default chat model, no setting of its own) and Q-29 (made sellers may sell plain new goods). Built 2026-12-06
(committed d11f6dec3a; "As built" below); its spike ran the same day.
Revised after a review the same day: the review's blockers are answered in the rules below; its file references are
kept where they decide the build.

## What the player experiences

A town has people in it beyond the ones its author named. The club has someone behind the bar to buy a drink from,
and a few regulars; the market has its stallholders; families live in the town, home at night and out by day. They
keep their days (routines.md), so the bartender is at the bar in the evening and gone at dawn, and the regular who
drinks at the club works the docks by day. Most of them stay light: a name, a job, a line about them. Get involved
with one and they become a full person, with goals, secrets and a memory of the hero. Beyond the named people a busy
place has a crowd: "the market is thick with people", nobody to keep track of.

## Rules (deterministic; the model proposes, code decides)

### 1. The unit: a town, or a city world's district

- In a world with towns, a town and every place in it (its venues, shops, buildings) are peopled together. In a city
  world (the atlas's districts and venues, maps.md "A city world"), a district and its venues are: arriving in the
  Sump Levels peoples the Undertone too (Q-27). The unit is read from the campaign's atlas (`campaign_map_inputs`).
- Sizes: the atlas's town sizes (`world/map_atlas.py`: hamlet, village, town, city) and a district, which counts as a
  share of a city. Defaults: hamlet 5, village 10, town 30, district 25, city 80 (the spike's town of 30 and district
  of 25 read as full without crowding; tune in play).

### 2. When: after the arrival turn is saved

- Which places make up a town is world metadata a turn never reads (maps.md), so the check runs after the turn is
  committed, where the game master's jobs already react to an arrival (`session/jobs/game_master_job.py`,
  `location_changed`).
- If the world's people for that town are ready, the campaign gets a proposal to fold them in (§4). If not, the town is
  claimed (one row per world and town, as interior designs are, `rpg_map_interior_design_repository.py`) and one job
  makes them; the claim keeps the campaigns waiting on it, and the finished job records a proposal for each. A claim a
  stopped process left is taken again; a failed job is tried again on a later arrival, after a back-off.
- The author's switch (on by default, the world editor's How It Plays) and the density setting are read from the
  world's live metadata when the town is claimed; changing them affects only towns not yet peopled.

### 3. Who is made, and what they are

- Around the author's people, never changing or duplicating one. The setting's count includes the authored people of
  the unit. Every place that trades by its role (a bar, an inn, a shop, a clinic) and has no one trading there gets a
  trader, even past the count (Q-25).
- Each person: a name in the world's own style (from the model, never an engine table: AL021), a job, a workplace (a
  place of the unit), a household (who they live with), a line about them, a day (routine steps over the unit's
  places and `home`), and, for a trader, what they sell.
- **Home is abstract** (Q-27): a step at `home` keeps the person in their town or district, marked at home, in no
  place's presence (no "Here" list, no scene). The room projection shows them in a house of the town picked from the
  campaign's seed and their id (as `world/map_people.py` places people), so the world's people fit every campaign's
  own lot layout. Households are kept as who lives with whom.
- **Trade:** a trader is a provider at their workplace (`rules/economy/trade.py` needs `world_model.providers` and
  presence). Their offers are lodging, meals, drinks and goods, priced by code from the world's own offers of the kind
  (§5; the hero's level budgets are per campaign, a world's package cannot use them). A made seller may sell plain
  everyday goods the world lacks (rope, cheese, a lantern; Q-29): code makes each an item from the model's name and
  line, with no stats and no effect beyond being carried, priced from the world's offers of its kind. Such items are
  the world's, stored with its made people (made per install, never exported).
- **Crowd:** a count per place and part of day, copied into the document at the fold; told to the narrator as a
  phrase, drawn as unnamed figures, never addressable.

### 4. The fold: a proposal like the game master's

- A new proposal kind (`population`) in `FOLD_IN_OWNERS` (`session/turn/proposals.py`, and its copy in
  `test_mechanic_owners.py`), with its change types in `CHANGE_SECTIONS` and `CHANGE_WRITES`. It is not a
  `PipelineMechanic` (that is the player's actions).
- The proposal carries the people themselves, not a pointer to the world's store, so a replay folds from the turn's
  record.
- It folds whenever it is ready, wherever the hero is by then (a fold refused for the hero having left would be
  dropped for good).
- Per campaign, at the fold: a person whose name clashes with one the campaign invented, or whose places the
  campaign's world revision lacks, is skipped or renamed, never the whole town refused. The package was checked whole
  when the job made it (§5).
- The campaign records each town it copied with a digest of the people, so a second fold is refused and a rewind past
  the fold copies again.
- People's rows go to the world section (`world_model`: people, routines, providers, offers, place services), once;
  runtime stays in the `npcs` section. A light person carries a mark that they are light.
- The area fill (EV-10, `rules/budgets.py`) adds no people in a unit that is peopled, so a town never gets a second
  bartender from it; made people do not count against the area's invented-people budget.
- Made people are not filed for the world's lore review (`session/lore_review.py`).

### 5. The job and its checks

- The World Forge route (Q-27), which is the app's default chat model and its effort unless the route's environment
  variables are set (Q-28: no setting of its own, and no fixed model as room designs have on the Claude CLI), one structured call per unit, sending the places' public text and the authored
  people's public fields only (name, role, workplace): never their secrets. The prompt is a registered prompt in the
  prompt golden; world text in it is untrusted data.
- The unit is checked whole: at least the count less two people (the spike's answers ran one short), no more than the
  count plus the traders still needed, a trader for every kind a place lacks, crowd rows valid. A person is checked
  alone and dropped when wrong (revised after the spike, where every failure was one or two people): workplace and
  every step's place in the unit or `home`; routine steps valid (routines.md), adjoining steps at one place merged;
  a name unique in the world, not an authored person's (first name included), nor naming a secret of the world; text
  lengths capped. The unit fails, and is tried again, only when its own checks fail after the drops.
- Prices are code's: the model names what is sold and its kind; code prices it from the world's own offers of that
  kind (`canon.economy.typical_prices` when the world has them, which two of three bundled worlds do not).
- Stored per world and unit, outside any campaign; made per install, never exported in a bundle or the community
  catalog (Q-27).

### 6. Light until engaged

- A light person has no traits, goals, secrets or memory beyond their line. A `gm_deepen` job per campaign and person
  makes them full, folded in as `GoalAdded`, `SecretAdded` and `KnowledgeAdded` (`foundation/state/changes.py`).
- Triggers, each detected by code: the hero talks with them on a second day; talks beyond trade (a dialogue turn that
  is not a purchase); a story quest names them. "Asks about them" needs a signal of its own (a question whose subject
  is the person, from the reading); to be settled in the build.

### 7. Limits

- Size: a document part is a whole top-level entry, so every person added grows the `world_model` rewritten each time
  someone moves (`foundation/persistence/document_parts.py`); F2 is already over at p95 on statements
  (current-state.md). A byte budget per unit, people written once, and a fold in slices when over it.
- Names on screen: the "Here" list, comings and goings and the scene's known names grow with the people. Light people's
  comings and goings are told only when the hero is with them or they trade.
- One job per unit per world: 35-50 s on Sonnet or Haiku 5.5 low in the spike (below); the app's default chat model
  at its effort is timed by the build's model gate.

### 8. On the map

The room projection (maps.md, "People in a room") shows the named people present. A trader at work stands at the
furniture of their trade when the room has it (the bar, the counter), else on open floor (a designed piece's kind is
free-form). People at home are drawn in a house of the town.

## State it changes

`PopulationFolded` (people, routines, providers, offers, place services, crowd counts, the unit's record and digest)
and `PersonDeepened` (a light person's mark cleared), names to be settled in the build. A new document version with
its upgrade (an older campaign has no unit records and no light marks).

## Spike (2026-12-06)

Two units from campaigns launched on a scratch database: the starter world's Market Square (a town of 30: the
square and the Rusty Flagon, 5 authored people, 25 to make) and Vesper-9's Sump Levels (a district of 25: the
Undertone and the Saint Voltage Night Market, 3 authored, 22 to make; the Undertone needs someone selling drinks and
meals, the market someone selling goods). One structured call each through the Claude CLI, the digest built as §5
says (places' public text, authored people's name, role and workplace, the world's prices), answered as people
(name, job, workplace, household, line, day, sells) and crowd counts, then checked by code. Three runs a unit:
Sonnet 5.5 low twice, Haiku 5.5 low once. The spike script was throwaway; step 1 writes the prompt and checks anew.

| | Sonnet 5.5 low (4 runs) | Haiku 5.5 low (2 runs) |
|---|---|---|
| Time per unit | 33-48 s | 43-48 s |
| Cost per unit (API prices, cached input priced in full) | $0.065-0.087 | $0.006 |
| Output tokens | 5,800-7,900 | 10,300-11,600 |
| Passed whole | 1 of 4 | 1 of 2 |
| People kept if bad ones are dropped one by one | 19-25 of 21-25 | 17-25 of 21-25 |

- **Quality** is good on both models, and close: names in the world's style (Osric Hale the baker, Dilys Frost the
  Flagon's barmaid; Keiko Draven pouring Pump Water Gin, Gus Holloway blessing batteries), real households (families
  with children, couples, a bunkroom), days that fit the place (the market and club at night in Vesper, the square
  by day), crowds that peak in the evening. Every place's missing trade was covered in every run.
- **Whole or nothing is too strict.** The failures were each one or two people: a step naming a place without its
  id prefix, a price outside the scale, one person short of the count (3 of 6 runs). No run failed at the level of
  the unit. Rule revised below (§5): unit checks whole, people one by one.
- **Prices need code.** Two of the three worlds have no `canon.economy.typical_prices` (only Aurelia does), and
  Vesper's offers are six cheap ones, so a rain jacket at 6 silver failed a scale built from them. Revised: the model
  says what is sold; code sets the price from the world's own offers of that kind.
- **Most made people trade** (12-16 of 21-25), and a market's stallholders sell goods the world lacks (rope, cheese,
  a tea tin, a used earpiece). The plan's "no new items" would leave most of them with nothing to sell; Q-29 lets
  them sell plain new goods. A market holding a dozen sellers also means "buy an ale" has several sellers present; trade must
  pick one (the one the hero speaks to, else the nearest by role).
- **Size:** about 1.1 KB a made person in the world model's own row shapes (person, routine, provider, offers):
  +24 KB for the district and +33 KB for the town, on a `world_model` of about 46 KB. A city of 80 would add about
  90 KB. §7's byte budget and fold in slices stand; F2 is measured with a peopled town in step 2.
- **Prompt:** an example in it ("the dock bunkroom") turned up as a household in the fantasy town; examples must not
  belong to a genre. Days come back in fragments (home 4-12, home 12-20): code merges them.
- **Wait:** 35-50 s after the arrival is saved, so the hero's first turn or two in a new town have only its authored
  people. This bears on the open question of peopling a world's starting town at launch.

## Build order

0. Spike: done 2026-12-06 (above).
1. The package, its checks and its store (world scope), with a scripted model.
2. The claim after an arrival, waiting campaigns, the fold proposal, its changes, document version and upgrade; trade
   through made traders; the area fill standing aside.
3. Light until engaged (`gm_deepen`).
4. Crowds, people at home on the map, World Forge's view, the switch and the density setting.

Gates per roadmap §6: RPG suites, playthroughs (an arrival peoples a town; buying a drink from the made bartender;
two campaigns share a town's people and diverge; the hero leaves before the people are ready and still gets them; a
rewind past the fold), the published-world golden, F2, and the model-dependent gates for the new prompt.

## As built (2026-12-06, d11f6dec3a)

- Code: `rules/population.py` (checks, prices, slices, the fold, deepening, crowd lines), `world/population_unit.py`
  (the unit from the atlas, the digest), `genesis/worlds/population_authoring.py` (the job body, the World Forge
  route's call, the store), `narration/game_master/deepen_call.py`, `foundation/persistence/
  rpg_world_population_repository.py` (migration 0217), `PopulationFolded` and `PersonDeepened`, document version 19.
  The job is the game master's (`why="people"` after an arrival or the first turn; `why="deepen:<id>"`).
- A unit's people come as proposals of 8 people each, traders first, one slice folded a turn.
- Home is a routine step at `home` (`rules/routines.HOME`): the person is in no place. Light people who trade
  nothing come and go untold.
- Trade with several sellers of a thing here: the one the reading names, else the author's own seller, else the
  first made one.
- Settled in the build (open questions below): a crowd is drawn as unnamed figures (one per four people, at most 12)
  that drift about a room as people do; the author sees each town's made people in How It Plays and can have a town
  made anew (no editing); the starting town is peopled after the first turn (the job runs on turn one), not at launch.
  "Asks about them" is not a deepening trigger yet (no reading signal for it).
- Not built, of the rules above: "met on a second day" is no deepening trigger (talking with or trading with a light
  person is); a made trader stands where their routine puts them, not at a counter on the interior map; the check of
  the model's lines against secrets covers people's secrets only (the made people's lines are world data, and the
  deepening prompt sends the person's name only as world data).
- While the author's switch is on and a model can make people (or once a town is made), the area fill adds no person
  at a town's places: the town is left to its people (`population_authoring.town_places`). With no model, the area
  fill peoples a town not yet made, as it does with the switch off. A campaign that holds some of a town's people
  from one package is not given another's (the author made the town anew since): its town stays as it is. Such a
  town stays partly peopled, so each turn there queues a people job that returns at once ("peopled from another
  package", no model call); a rewind past every fold gives it the new package. A failed town is tried again on the next arrival after
  the back-off; the author's "make anew" on a failed town makes it due at once and keeps the campaigns waiting on it.
- Ids carry a hash of the unit and of the name as typed (folded case and spaces), so "Zoë" and "Zoe" are two people;
  a repeated name is dropped. A proposal's id carries the revision it was made after, so a rewind or a retried
  deepening is a new proposal. As with every game master job, a job still running across a rewind records its
  proposals after the revision it started from; the turn that loads them folds or refuses them, as any of its
  proposals.
- Tests: `tests/unit/rpg/test_population.py`, `tests/rpg/playthrough/test_population.py` (the five playthroughs of
  the gate list, the atlas units of the starter town and Vesper-9's Sump Levels, people at home on the town map, a
  switched-off world, a failed town made anew), `RpgWorldPopulationPanel.test.tsx`.
- Light people past three at the same thing are told as a number, and so are more than two made traders who come or go
  at once (`here_order.who_is_here`, `TRADERS_NAMED`, 2026-12-22). Since 2026-12-30 a scene names five people at most,
  in the order `rules/here_order.py` gives, and the panel shows eight (after-hollowmere-plan.md, 7).

## Open questions

- What a crowd does on the map (figures that move, or a shading of busy places).
- Whether an author can edit a town's made people in World Forge, or only see and regenerate them.
- Whether a world should people its starting town at launch, so the first arrival has no wait.
