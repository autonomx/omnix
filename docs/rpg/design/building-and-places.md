# Building and changing places: what stands can fall, and what is missing can be built

Status: **built 2026-12-22 and 2026-12-23, all eight steps, on branch `rpg-building`, from `main`
0dfee94cd9; on `main` since 2026-12-23. Before that, `main` was merged into the branch twice on 2026-12-23, first with stealth and
intrigue, then with life stories, so the campaign's document is version 74 (72 at first, then 73). The text below is the nineteenth draft; where the build differs, the section has
an "As built" note. Owed: the model gates (narration for steps 1 and 4, the intent set for steps 3 to 7), the full suites and the owner's play. The
code's review ended satisfied in its third round. The plan's reviews and the code's: [building-and-places-reviews.md](building-and-places-reviews.md). The owner's questions Q-915 to Q-928, Q-956, Q-957 and Q-971
(section 17) were decided on 2026-12-22, all as recommended.**

The owner asked for it on 2026-12-22: "Building and changing places: the hero can buy a house, stall or workshop, but
can't build. Settlements don't develop, and politics rules out places being destroyed or rebuilt. This is the biggest
gap in the diagram."

**The heart of it: a place has a state, and work changes it.** Today a place is a name, a description and its doors, and
nothing that happens ever touches them. This plan gives every place a condition, which a fire or a siege can worsen, and
gives the world one kind of record, a work, by which hands, materials and coin make a place better, make it whole
again, or make a new one.

Code decides what burns, what falls, what is built and when it is done. The model never decides any of it. It describes
a place whose state it has been told.

The plan has four parts, and each is useful without the next:

1. **Condition** (sections 3 to 5): places are damaged and ruined, and everything that uses them knows it.
2. **Works** (6 and 7): repair and rebuilding, paid for in the economy that exists.
3. **The hero builds** (8 and 9): a plot, a house of one's own on the map, a room added.
4. **Settlements develop** (10 and 11): councils spend what they raise on works that change how the town lives.

Every number is a first value for the playthrough suite and the balance run to tune, unless a question says otherwise.

## 0. Why: what the engine has today

| What | Where | What it doesn't do |
|---|---|---|
| A place | The world model's `locations` rows (name, description, exits, `land`, `access`, `owner_id`, hours) | Has no state. Nothing in the game can change it but a hidden site being found (`SiteFound`) and a line added by a fact (`rules/consequences.py`, `place`) |
| A new place while playing | `InventionAdded` with `family: "place"` (`rules/inventions.py`, the reducer's `_play_invention` and `_join_roads`) | The game master's only. Rules read such a place like any other, but nothing the player does can make one, it has no owner or lot, and it is filed for the world's review |
| The hero's property | `rules/economy/property.py`: a room, house, stall or workshop, one of a kind per settlement | It is a record in the coin book, not a place. A house bought in a town has no street, door or inside |
| The council's surplus | `rules/economy/world.py` (`draws`): cash over the reserve is paid to the households "for repairs" | Nothing is repaired. The coin only goes back into circulation |
| The council's hired hours | `rules/economy/livelihood.py` (`openings`, "the council's repairs") | The hero earns a wage for work that leaves no mark |
| Fire | `rules/economy/events.py`, kind `fire` | Burns a share of every holder's stock and cuts output for 14 days. No building burns |
| War | `rules/politics/war.py` (sieges, `_battle`, `_occupy`) | A town is taken and nothing in it is broken. `_walled` is only "is it a town or bigger" |
| Making a polity's choice | `rules/politics/issues.py` (`PROPOSALS`) | Taxes, guards, laws and treaties. Nothing is ever built |
| A settlement's size | `rules/economy/markets.py` (`derive`): size, households, storage, guards, worked out from the world once | Never changes but by law (`politics/effective.py`) |
| The town's map | `world/map_drawn.py` (`_town`) | Gives the world's buildings the town's lots, in order of their ids. A place added later could move the others |

What earlier plans left for this one: politics.md section 28 ("Places erased or rebuilt, or new places on the map"),
world-economy.md sections 19 and 24 (a place bought is a record), family.md (a home as a record), and
crime-and-law.md (arson).

## 1. What the player sees

The examples are not content of any bundle.

- You come back to the ford after the siege. The mill is a black shell. **"The mill is a ruin: it burned when the town
  was taken, nine days ago."** The miller lives with her sister now and grinds nothing, and flour is dear.
- There is a gang on the chapel roof. **"Being repaired: about six days more, if the council's coin holds."** You can give them
  a day's work for a wage, bring timber, or put in coin.
- You ask at the council house for a plot. There are two left inside the walls. You choose the one by the river and say
  what you want: a workshop with a room above. They tell you the most it can cost in coin, and how many days it takes.
- Three weeks later it stands on the map, where you put it. You sleep there, work at your own forge there, and callers
  come to its door.
- The town has a granary now. The next bad harvest hurts it less than the one before, and people say who paid for it.

## 2. Principles

1. **A place's id is never given to another place.** Quests, records, news, homes and maps name places by id. A ruin is the
   same place in another state. No place the world wrote ever leaves the world; one that was raised in play can be taken
   down, and its name is kept (section 3).
2. **One question, one function.** `condition_of(simulation, place_id)` answers what state a place is in, and every
   reader in 3.1 asks it. No rule keeps its own list of what is shut.
3. **A place changes only for a reason in the world**, from the closed list in section 4 or by a work. There is no
   random decay.
4. **Coin only moves, and goods have a maker.** A work is an account like the others. What it pays, somebody receives. What it
   uses, somebody sold to it, gave to it, or was paid to cut, quarry and haul for it (6.4).
5. **It joins what exists.** The economy's day moves the work, politics chooses it, delayed facts can cause it,
   property owns it, the news tells it. This plan adds no second economy and no second owner.
6. **Nothing the story needs is lost.** Section 5 says what is spared.
7. **Code never kills anyone by breaking a building.** People get out. Deaths stay with the rules that have them, or with an
   author who wrote them.
8. **A world where nothing is damaged and nothing is asked for plays as it does today**, to the coin, with "Settlements
   develop" switched off (10.2). Switched on, two things begin by themselves: public works, and now and then a fire (section 4).

## 3. Condition

A place that stands is in one of four conditions. The row is stored only when it isn't `sound`.

| Condition | What it means | How it reads |
|---|---|---|
| `sound` | As its description says. No row | nothing said |
| `damaged` | Usable. Part of it is broken | "The roof is half gone; they work under canvas." |
| `shut` | Standing, and not usable until repaired | "Burnt out and boarded up." |
| `ruined` | It has to be rebuilt | "A shell: two walls and a chimney." |

The row, under `simulation_state.place_works.conditions.<place_id>`:

`{condition, cause, by, since, was, line}`

- `cause` is one of `fire`, `war`, `arson`, `author`, `pulled_down`.
- `by` is who did it, when somebody did: a person's, a polity's or the hero's id. Else empty.
- `since` is the day. `was` is the condition before it.
- `line` is an author's own sentence, when the cause was authored. Otherwise the text comes from a short table by
  condition, cause and kind of place.

Conditions move by steps: `sound → damaged → shut → ruined`. A cause says how many steps it moves a place, and a place
already ruined stays so. A repair goes back to `sound` whatever the step.

**A building that is taken down leaves the world** (section 6.1). Only a place in `place_works.raised` can be, never one
the world wrote. Its row is moved out of `locations`, with its roads both ways, its entry in `raised` and its condition, and what is left is
`place_works.cleared.<place_id>`: `{name, kind, settlement, day}`. Well over a hundred modules read `locations` themselves,
and none of them has to learn anything: for them the place isn't there. Its lot and its plot are free again, and a holding
at it is closed. A building put up on the same lot is a new place with a new id.

- **Its name can still be asked for.** `place_name(simulation, place_id)` looks in `locations`, then in `cleared`. The
  readers that show the name of a place from an old id use it: the journal, a finished quest's line, a person's memory,
  the works' history. Word that has gone round keeps its own text.
- `condition_of` answers `cleared` for such an id, so a rule that holds an old one is refused and doesn't fall back on `sound`.
- Section 6.1's refusals see to it that nothing alive still points there on the day it goes.

### 3.1 What each reader does with it

| Reader | `damaged` | `shut` | `ruined` |
|---|---|---|---|
| Sellers and services at the place (`trade.sellers_here`, through `closed_providers`) | open | closed | closed |
| Work done there (`own_stations`, a provider's stations in `crafting.py`) | yes | no | no |
| Rooms to rent, own home (`rest.py`, `property.home_here`) | yes, one band less rest (below) | no | no |
| Who may go in (`crime/places.py`: `may_be_in`, `let_in`, `hours`) | as before | as a closed shop: staying is trespass, unless it is the hero's (`is_heros`, 9.3) | open ground: anyone, any hour |
| What the hero keeps there (`property.keeps_here`, `_keep`; also asked by `family/acts.py` and `family/card.py`) | yes | what is there can be taken away, nothing added | the same |
| The people whose day is there (`routines.whereabouts`) | as before | they are at a stand-in (3.2) | they are at a stand-in |
| Travel to it, exits through it | as before | as before | as before |
| The map, as the hero knows it (3.5) | a mark, "Damaged" | a mark, "Out of use" | a mark, "In ruins", and its inside one open ruin (8.4) |
| Weather (`environment.exposure`) | as before | as before | outdoors |
| The narrator and the place's description | one line | one line | one line **before** the description, which speaks of the past |

- **Rest in a damaged home** is one step worse in the band `rest.py` already works with. If that proves to be a tax on
  the player and no more, it goes.
- **A place inside a place.** Rooms and venues with a `site_id` or a parent building take the worse of their own condition and
  their building's. A site (a dungeon) has no condition of its own in this plan; it is not a building.
- **What a building is** is one function, `is_building(simulation, place_id)`: a place whose `land.kind` is `building`; and in a **district** (3.4) a place
  where something is sold, somebody works or lives, or that is closed to the public. A venue there has the kind `site`, like a
  landmark, because no town hosts it.
- **Exits stay.** A ruined gatehouse can still be walked through. Closing a way is a route's business (section 10,
  bridge), so no place can become unreachable because something burned.

### 3.2 The people of a place that is shut or ruined

`routines.whereabouts` decides where a person is by asking many sources in turn: custody, hiding, a fact that moved them, a
reservation, a service, a lesson, a meeting, the day's schedule, and for somebody with no step at that hour, where they were
last put. Moving only the schedule would leave the smith teaching in a burnt smithy. So the condition is applied **once, to
the answer** of the last five of these (service, lesson, meeting, schedule, last put): when the place chosen is shut or ruined,
the person is at `stand_in(simulation, place, activity)` instead.

| What they were doing | The stand-in |
|---|---|
| Sleeping | The settlement's `HOME`, the step kind the engine already uses for "at home, somewhere not on the map" (`homes.living`) |
| Anything else | The settlement's market or square, if it has a sound one, else its open ground (3.4) |

- **They go back when it is whole.** The stand-in is given with the activity `DISPLACED`, which joins `_lent()`: the row that is
  kept of it is no home to stay in. So one without a schedule, whom only the world's row puts in the burnt house, is
  asked for by that row again each time: the stand-in while the house is a ruin, the house itself afterwards.
- A seller standing there sells nothing: their service is shut. They can be talked to, and that is the point.
- A lesson, a meeting or a service that was set before the place was hit is held at the stand-in and goes on. New ones aren't
  set at a place that is shut or ruined.
- **Whoever compares asks the same function.** A held row keeps the place it was set for (`at`), and some rules
  compare it with where the person is. `lessons.counted` does: it asks `whereabouts` for three minutes of yesterday, and
  a lesson counts only if both were at `row["at"]`. It compares with `stand_in` of that place now, so both sides of the
  comparison speak of the same condition, also when the fire came between the lesson and the count. The same goes for any
  other reader of a lesson's, a meeting's or a service's place. Work done together (`lessons._together_at_work`) is
  compared with the workplace itself: a day on which the workshop is shut or ruined teaches nobody the trade there.
- **Not moved**: whoever is held in cells, in hiding, with the hero as a companion or an escort, told to wait
  somewhere, put there by a fact, or there for a step of an undertaking. Those sources say where a person is for a reason of
  their own: an author or the player may want somebody in the ruin, and a thief may go into a burnt shop. So
  `undertakings/steps.take`, which asks whether the doer was at `step.at`, stays as it is. Somebody the doer wanted to meet at a shop
  that is shut isn't there, and the step is missed and planned again by its own rule. A place whose cells hold somebody is
  spared (section 5), so nobody is in cells that fell.
- A person in the scene with the hero stays there until their day turns. A place's change turns the day of everybody who
  was in it, so nobody is left standing in the fire (section 4.1).

Nothing is stored for it. When the place is whole again, the days are as they were. A person whose workplace has been
shut 60 days is out of work for `occupation.py`, which may then find them other work by its own rules.

The hero's companion or family home (`HomeSet`) at a place that is shut or ruined isn't lost: `home_lost` is for a
home that is gone for good. The family stays with others (the same `HOME` step), and the family card says so.

### 3.3 The economy

Shops the economy made up (`HOLDER_PREFIX`, `MAKER_PREFIX`) aren't tied to a place and aren't touched. An **authored**
provider with a `location_id` is: while its place is shut or ruined, its holder is closed for retail, and its stock waits. The
economy's day reads this as the profile overlay it already reads for laws (`politics/effective.py`), so a closed holder
sells nothing, pays no wages and draws nothing. The hero's own business at a place that is shut or ruined is a holder with a
place like any other, so the same holds for it: no sales, no wages, and no costs of the day (`business_costs`). This is the
first thing that lays anything on **holders** in the overlay, and it is built in step 1.

What it dealt in is still demanded, and the other holders that deal in it sell more or run short. That is the whole
effect on prices. There is no extra shortage.

### 3.4 Districts

In a city world a settlement can be a **district**: an urban region with venues in it (`population_unit.unit_at`). Its id is the region's. It has no row of
its own in `locations`, no town map and no lots, so three things that this plan asks of a settlement are said here once:

- **Its anchor** is `meeting_places.anchor_of`: the town itself, and in a district the venue its economy already goes by. Where this
  plan needs one fixed place to join a road to, to check a name against or to copy the ground from, it is this one.
- **Its open ground**, `open_ground(simulation, settlement)`, is where people go who can't be where they were: the town itself, and in a district
  the first by id of its places open to the public that is neither shut nor ruined, else the anchor.
- **A raised place never becomes the anchor.** `staples.settlements` takes the place with the most sellers and people and `unit_at` the first by id, and either may be a `built:` one. Both pass over
  rows that have `built`, or the district's stall and a ride that was stolen would turn up at the hero's house.
- **Nor is it one of the places people are made for**, in a town as in a district. `unit_at` also lists the places of its unit, and `rules/population.py` gives made people their work
  and their home among them. The hero's house isn't on that list. Asked about a raised place itself, `unit_at` still answers with the unit it lies in.

### 3.5 What the hero knows of it

The rules go by what is so. The **screen** goes by what the hero knows (Q-971): a map that showed a fire three days' ride away would be news before the news.

- `place_works.hero_knows.<place_id>` holds the condition the hero last knew of and the minute it is true for: `{condition, minute}`. `known_condition(simulation, place_id)` answers
  from it: `sound` where there is no row.
- `place_works.left.<id>` holds the minute the hero last left a settlement, or a building that lies in none. Until then they saw everything there. The day kept today for "since you were last here"
  (`SettlementLeft`) doesn't do: it is the last twelve settlements only, and stamped with the hero's arrival somewhere else. This one is the minute the turn that took them away began.
- Both are brought up to date by one function, `rules/places/known.py: learned(before, after, changes, hero_at)`, and go into one change, `PlaceConditionKnown`. The hero learns in three ways:
  - **by being there.** Of a settlement they are in they see every building; elsewhere only the place they are at. A place they see to be sound loses its row;
  - **by word** (`WordHeard`). The words of section 13 name the place and what became of it (`place_told: {place_id, condition}`), and every telling teaches it, from however far away: such a word has a `text`, which is told as written at every distance (`telling.line`), so whoever hears it hears the name. The limit of a fact, `near` unless it says otherwise (`facts_carried`), would keep the map whole after a traveller's "The inn at Mill End burned down" from three days away. It counts only when its event is
    later than the row's `minute` and than the minute in `left`. A word that says a place is whole again leaves the row, as `sound` with its minute, so that an older word heard afterwards changes nothing. Several words in one turn are taken in the order of their events;
  - **by paying for it.** While the hero is the payer of a work, or has given a tenth or more to somebody else's, what becomes of its building reaches them the day it happens, wherever they are: the work is done, or the building is hit again and needs more. Their list of works says it (`my_works`), so the map must too.
    A fire at a building of theirs with no work on it they hear of by word, as 9.4 says, and until then their list of holdings shows it as they last knew it.
- **In this order:** first `left`, when this turn took the hero away; then the words, each held against `left` as it now is; then the works they pay for; and last what they see where they are. So an old fire told in the town itself, before an inn that was rebuilt while they were away, never makes a ruin of what stands before them.
- It is asked at the end of a turn, after its consequences, and at each midnight, from the two ways time passes: a turn, and time away (`run_world_tick_turn`). A rewound turn doesn't ask it: the document it puts back has its own rows.
  On a journey the document has the hero at its end from the start, so a midnight is given `hero_at`, empty while they are on the road (`_turn_over`), and then they see nothing. The words told at that midnight take the same: `_Words` asks `hero_location` today, and a hero on the
  road to a town would hear what was told there the night before they came. That is so for politics' words already, and is mended with it.
- With no row in `conditions` and `hero_knows`, and nobody leaving, it returns after three lookups.
- What the world began with is known from the first day, as its description is: the launch writes a `hero_knows` row for each authored condition, beside the condition.
- Who asks it: the map (8.4), the rows of the player's screen (section 14), and the check of the narrator's claims (section 13). Travel, trade and everything else asks `condition_of`, and the
  hero finds out when they get there.

## 4. What damages a place

A closed list. Each has one owner, and each gives `PlaceConditionChanged`.

| Cause | When | What it hits | Steps |
|---|---|---|---|
| **A fire** (`fire` in `economy/events.py`; when one begins is below) | The day the event begins, in a settlement | One building there. In a town or bigger, two | roll: 600‰ one step, 300‰ two, 100‰ three |
| **A town taken by force** (`war.py`: a siege that ends by storm, below) | That day | Buildings by size: hamlet and village 1, town 2, district 2, city 3 | 500‰ one, 350‰ two, 150‰ three |
| **A siege that goes on** | Every tenth day of it | One building | one step |
| **An author's outcome** (`place_outcomes`, section 12) | When its fact comes to hold | The place it names | the condition it names |
| **Arson** (section 4.2) | The act | The place acted on | by how it went |

- **When a fire begins.** Today no fire ever begins by itself: `events.scheduled` knows the harvests, the pressures a
  world's author wrote, which act on a region, and unrest after a shortage, and else only the game master brings one. So `scheduled` gets one more
  source: each settlement, each day, a seeded chance by its size (hamlet 1 in 2,000, village 1 in 1,000, town 1 in 500,
  district 1 in 500, city 1 in 300), times the new setting of 10.2, and none while another fire's row is still running there. In a world of ten settlements that is about
  four or five fires a year. The setting's figure is one more input of `advance`, as `idle` is (6.4). It is built with the fires, in step 2. A campaign that began before
  has no value kept for it and reads the default, so there too a fire may break out from then on (Q-957).
- **How a town falls.** `_battle` never ends with a town taken; only `_sieges` calls `_occupy`, and in four ways. `_occupy` and
  its event get a field `how` for them: `gate` (the hero opened it), `held` (a corporation's hold ran out), `starved` (the staples
  were short too long) and `stormed`. **Only `stormed` is "by force"** and breaks buildings. Hunger and storm are one condition in `_sieges` today; where both
  hold on the same day it is `starved`.
- **The pick is seeded** (`foundation/core/determinism.py`, keyed by campaign, event id or war id, and day) from the
  candidates sorted by id. A candidate is a building in the settlement (`is_building`, 3.1), the world's own, the
  game master's or a raised one, that stands and isn't ruined.
- **A spared place (section 5) is still a candidate**, but the cause can leave it `damaged` at worst. One that is
  spared and damaged already isn't a candidate: nothing would change.
- **The same day's causes are applied in a fixed order**, in the places' day at midnight (section 6.5): war, siege, fire. An
  author's outcome has landed before them. A place an author's outcome changed that day, or a work finished that day, isn't
  a candidate, and a place is hit by at most one cause a day.
- Only when the settlement has no candidate at all does a fire burn in the abstract, as today, and nothing is said of a
  building.
- The event's own effects (stock lost, output down) are unchanged. The building is added to them.
- The game master can propose a fire already (`fold_event`, one event a week). Its `place` says where the event is: a
  settlement, a region or the world, and stays that. It gains one optional field, `building_id`, read only for a fire
  whose place is a settlement: a building there that the hero has seen or heard of. It is kept in the event's row, which
  `events.covers` doesn't read. Code checks it is a candidate, else picks as above. The game master can't name how bad it is.

### 4.1 When the hero is in it

If the hero stands in a place as it becomes shut or ruined, they are told and moved out to the settlement's open ground (3.4), with the
companions. Everybody else there has their day turned and is at the stand-in (3.2). One that is only damaged is left as it is.
Nobody is hurt by the change itself. A fire the hero has to fight or run from is an encounter,
and belongs to a plan for hazards (powers.md, and the fight tactics plan).

What the hero left inside is safe: a chest or a floor with items in it is kept with the place and can be reached when
the place can be entered, a ruin included.

### 4.2 Arson

`burn` is a new act of the crime plan's kind: a serious offence, noticed by `notice.py`, with the place's owner as the victim and
the value of the damage as its value (what the repair will cost, section 6.2). It has 4 in `record.SEVERITY`, where nothing
stands today (assault and sabotage have 3, a killing 5), 40 in `BASE_MEALS`, twice sabotage's, and 1 in `VALUE_TIMES`: the damage is paid
once, on top of the fine.

- It needs something to burn it with and ten minutes there. The check is the same one a break-in uses.
- Fails: no damage; the attempt can be noticed. Succeeds: one step. Succeeds by 5 or more: two steps. It can't ruin a
  sound place in one act.
- A spared place (section 5) may be damaged by it and no worse.
- The people asleep in the place wake and get out. That is a rule, not a roll: this plan has no killing by fire.
- Only a place the hero can stand in may be burned. Pulling down one's own building is a work (section 6.1), not arson.

Whether the hero should be able to at all is Q-917.

## 5. What is spared

Before anything but an author moves a place, the change is held to `damaged` at most when the place is any of these:

1. named by an active or offered quest, by a story thread's open act, or by a fact waiting to land
   (`locations`, a step's place, the giver's and the receiver's workplace); or a place whose cells hold somebody now, or where somebody is held
   by people who are no law (stealth-and-intrigue.md, section 15);
2. the **last** open place of its kind in the settlement for: lodging, healing, a council house, a shrine or temple;
3. the place the hero sleeps in or keeps their things in, by a fire, a siege or the town's fall, unless the hero has been told
   it is in danger (section 9.4);
4. marked `keeps: true` by the world's author;
5. the settlement itself (in a district its anchor), a gate or a road's end, which are never candidates at all.

Rule 1 reads the quests as they are on that day. A quest offered later about a ruined place is allowed only when its
author or its writer knows it: the game master's reading of a place includes its condition, and the check on a written
quest refuses a ruined place as somewhere a person works or a service is given.

`spared(simulation, place_id)` returns the reason, or an empty string, and is the only place these are written. It limits
how far a cause goes. It doesn't take a place out of the pick, so the town's one inn can catch fire too, and be mended.

## 6. Works

A **work** is one job of building: something to be made, hands to make it, materials and coin. All of them are rows
of one ledger, whoever pays.

### 6.1 The kinds

| Kind | What it does when done | Who may order it |
|---|---|---|
| `repair` | A damaged or shut place becomes sound | its owner, the council, the hero as a gift |
| `rebuild` | A ruined place becomes sound | the same |
| `build` | A new place stands on a plot (section 8) | the hero |
| `extend` | A room is added to a holding of the hero's (section 9) | the hero |
| `raise` | A public work stands in the settlement (section 10) | the council, or the hero as a gift (10.4) |
| `clear` | A raised building is taken down and leaves the world (section 3); its lot and plot are free | the hero for their own; the council for a hero's ruin, by section 9.4 alone |

**One repair or rebuild at a time for a place.** Whoever orders a second one joins the first: their coin goes into its
account and nothing new is opened. **`no_repair`** (section 12) refuses both, to everybody, the hero included. Only an
author's outcome mends such a place.

**Clearing** takes 15 days of labour and no materials. It is refused, with the reason said, while any of these holds, and
they are asked again before the building goes (6.5):

- a companion told to wait, or anybody else but the hero's party, is in it by `whereabouts`;
- anything is stored or lies in it, or an animal or a vehicle is kept there;
- somebody lives there: the family's home, a guest, a person whose home was moved there (`homes.moved_to`);
- it is named by an active or offered quest, a story's open act, a fact waiting to land, an undertaking's planned step, or a lesson or
  meeting that is set;
- another work is open on it.

The hero can be in it on that midnight, asleep for the last time. That alone doesn't stop it: they are put outside first, as in 4.1.

### 6.2 What a work needs

Two sums, both in days of the settlement's wage, so a world's own prices hold:

- **Hands**: days of labour.
- **Materials**: worth in days of wage, split over the economy's groups `timber`, `stone` and `metal` by the kind of
  building. The need of a group is kept as a **worth in copper at the goods' base price**, not as a number of units, since
  several goods can be of one group. A unit of a good of that group fills as much of it as its base price. Of what the site buys, only
  whole units that fit in what is still needed are taken; the last piece of a group is fetched, and is as big as what was left (6.4).

**The wage and the base prices are fixed when the work is opened** and kept in its row. No good is ever paid for above
1250‰ of its base, the market's tax included (6.4), and no group is ever filled past its need. So the sum named at the order, hands and 1250‰ of the materials, is the
**most** the work can cost.

| Work | Hands | Materials | timber / stone / metal |
|---|---|---|---|
| House | 100 | 100 | 600 / 350 / 50 |
| Workshop | 60 | 60 | 450 / 350 / 200 |
| Stall | 35 | 35 | 850 / 50 / 100 |
| A world's own building (repair and rebuild) | as a house; as a workshop if a station is there; ×2 if its role is a hall, temple or inn | | as the house or the workshop |
| Rooms, public works | in 9.1 and 10.1 | | also there |

A repair costs 200‰ of these from `damaged`, 500‰ from `shut`. A rebuild costs 900‰: the plot and the stones
are there.

**Building is cheaper than buying, and slower.** Everything in days of wage in a town:

| | Bought today (`PRICE_DAYS`) | Plot (8.1) | Hands + materials | Built, at most |
|---|---|---|---|---|
| House | 300 | 60 | 100 + 125 | 285 |
| Workshop | 200 | 40 | 60 + 75 | 175 |
| Stall | 120 | 24 | 35 + 44 | 103 |

**A crew** is how many days of labour can be put in per day: 4 for a holding, 6 for a big building, 10 for a public
work. So with the coin there, a house takes about 25 days, a workshop 15, a stall 9.

### 6.3 The ledger and the account

`world_economy.works`, in the coin book beside the holdings. The key is `work:<settlement>:<n>`, `n` from the ledger's own
counter.

**Every work has a settlement**, fixed when it is opened: the one its place is in, and for a place outside any, the nearest one by open path
(`word/travel.nearest_settlement`). There the wage and the prices are taken, the materials bought, the hands hired and the account closed, so none of these ever lacks somebody to pay or be paid by.
With no settlement in reach nobody would come to do it, and the order is refused with that reason. If the path closes later, the work goes on: its settlement stays.

`{kind, place_id, lot, settlement, payer, paid, given, for, state, opened, wage, needs{hands, goods{group: worth}}, base{good:
copper}, stock{good: units}, brought{group: worth}, fetching{group: worth}, done, helped, cash, rest, crew, bee, late_since, late_for, mark{day, lacks}}`.
Labour (`needs.hands`, `done`, `helped`) is kept in hours, eight to a day (`WORK_DAY_HOURS`), and shown in days.

- It is an **account part**: `WORKS` joins `ACCOUNT_PARTS` in `foundation/state/coin_book.py`, with its own prefix, so
  its cash is counted by the conservation check. A work's coin is always real coin put there by somebody.
- `payer` is one account: the hero's purse, a holder, a treasury, or a settlement's households. `paid` is what this payer
  has put in as coin. `for` is the owner of what is made.
- `given` is `{who: worth}`: what everybody else has given, in coin, goods or unpaid hours. **It is a record for the deed
  (6.6) and no claim.** Whoever joins a work that is open gives, also when they would have ordered it themselves; the first
  payer stays the payer.
- `state` is `open`, `done` or `abandoned`. A work without coin is open and waits; `late_since` and its
  reason say so, and there is no fourth state to keep in step with them. They are only for what is **said**. How long a work may wait before somebody else takes it goes by `mark` (6.4).
- `rest` is the part of a copper that the wages have left over (6.4). `bee` says that the settlement does it for nothing (section 7).
- **When the payer changes** (6.4, 9.2, 10.4), the account and all in it go to the new one with the work. What the old payer had put in
  moves to `given`, `paid` begins at nothing, and they have no claim on what is left. The `mark` is set anew. `bee` is kept only if the new payer is the households (section 7). When it ends, the crew goes from a bee's two back to what a work of its kind has there (6.2), what was built and
  brought stays, what the households did for nothing is in `given` as their hours and goods, and from then on hands and goods are paid for.
- **When the place gets worse while its repair is open**, the needs are worked out again for the new condition, and it
  becomes a `rebuild` if the place is ruined. They can only grow (200‰, 500‰, 900‰ of the same sums, at the wage and base
  prices kept in the row), so `done` and `stock` stay as they are and nothing is ever left over by it.

**Closing an account** is one function, for every way a work ends, so that nothing is counted twice or lost:

1. Materials. A finished work has used all it needed, and it never buys more. One given up has used the share of its materials that its labour is
   of the whole; the rest is sold to the settlement's holders that deal in the group, at the bid, as far as their cash above their working
   capital goes, and what they can't pay for they get for nothing. A group that nobody there deals in goes to the town's people for their own use, and is
   gone like all that households use. What was begun and not yet fetched (`fetching`) was never paid for and is dropped.
2. Coin. What is in the account then goes to the payer up to `paid`, and what is over goes to the households of the
   work's settlement.

**An author's outcome that makes the place sound** gives the work up, by the same function. It lands before the
economy's day (6.5), and `BuildingClosed` or `BuildingRevised` is given with the landing, so that day's work already
goes by it.
- Finished rows are kept as one short record (`place_id`, kind, day, who paid) for the place's history. The last 40 a
  campaign are kept, and those of the hero's buildings and public works always. The works' step of the day drops the older ones, after the day's
  accounts are closed. The reducer merges the book by key and can't take a row away by that, so `EconomyAdvanced` names them in `works_dropped`.

### 6.4 A day of work

One step of the economy's day, right **before** `draws`. `draws` is where a holder's and a treasury's surplus is worked out and
paid away, and nothing of it is left afterwards. What a treasury's own stall earned reaches the treasury only inside `draws` and goes on to the households in the same breath. So the step begins with the stall: the part of `draws` for one holder becomes a function of its own,
and is called here for the holders a treasury owns. `draws` then finds nothing left there, and on a day without works every coin ends where it does today.
Next this step works out the same two figures itself, by functions that `draws` then
shares (a treasury's cash over `reserve(market)`; a holder's over its working capital, its stakes' and what it owes the hero), and moves the work's part first (section 7 and 10.3). Then, for
each open work, by key:

1. **Materials**, from two sources. What a group **still needs** is always its need less `brought` and less `fetching`. What the work's cash allows is
   counted after two sums are set aside: 1250‰ of all that is in `fetching`, and then the wages of the labour that the goods already at the site
   allow today. When they allow none, all of the rest can go into goods; else a work with one day's wages left would keep them for a crew that has nothing to build with.
   - **Bought.** For each group, up to a tenth of its whole need (rounded up to a unit), but no unit that is worth more than the group still needs, from the settlement's holders that deal in it, at the ask.
     It buys as many units as keep the day's sum for that group, with the market's tax, within 1250‰ of their worth at the base
     price. The limit is on the sum and not on each unit, since a single stone at 3 would round above it. Never below a floor: 300‰ of that good's
     target stock stays for the town.
   - **Fetched.** The day's fetching is worth the crew's days of wage, and the hours the hero has put in since the last
     midnight (`helped`, set back to nothing here), or whoever helps would soon stand there with nothing to build with. What wasn't bought of that worth is cut, quarried or
     carted in by the settlement's own people. It is added to `fetching` of the group that is furthest behind by share (`brought` and `fetching` against its need), equal ones
     in the order timber, stone, metal, up to what that group still needs; what is over goes to the next group the same day, until the day's worth is used
     or no group needs any. **Except in a bee, nothing is begun that the cash doesn't cover** at 1250‰, what was begun before counted in, so a work without coin begins nothing.
     **As soon as a group's `fetching` covers the base price of a unit, whole units are at the site that
     evening** and their worth goes from `fetching` to `brought`; the rest stays for the next day. When a group needs nothing more but what is in `fetching`, that comes too, as the **last
     piece**, whatever its size: it counts in `brought` and is no unit in `stock`. So a unit of metal worth more than a hamlet's day comes on the
     second day that metal is fetched, the 2 copper of timber left over from fourteen whole units come as well, and a group with a need smaller than one unit gets just that much.
     They are paid for when they come: 1250‰ of the day's worth that came, rounded down, to the
     households as a wage is. Where the cash doesn't reach after all, they come on the day it does. They are made by the day's work, as a maker's goods are, and only a work can ask for them. The good is
     the settlement's own of that group (the cheapest, if it has several), or where it deals in none, the world's plain one (`derived_good`).
   - **Given** goods count at once. What a group lacks is measured here without `fetching`, by need less `brought`; if it then has more in `fetching` than it lacks, what is over is dropped; it was never paid for.
     A unit worth more than what is lacking is taken as a gift all the same and counts for what was lacking.
   So a building site doesn't empty the market, and it doesn't stand still for ever in a town with no forest and no mine near, where nobody makes stone or metal and what there is comes by
   caravan. A village makes two units of timber a day at most (`EXTRACTED`); a house that had to be bought from
   that alone would wait for months.
2. **Hands.** The day's labour is the least of: the crew; what the cash pays for; what the materials allow; what is left.
   "What the materials allow" is: the crew's labour never brings the work's progress ahead of the share of materials brought. A work that needs none (`clear`) counts as having all of them. The hero alone
   may get ahead of it, by 100‰ or by two days of labour (16 hours), whichever is more (6.6). The crew doesn't use that room up, so it is there for the hero again each morning.
3. **Wages.** Labour × the wage goes to the settlement's households, as every wage does. A day's labour is seldom whole days, so the coin is hours × the wage ÷ 8 with `rest`
   added, rounded down, and what is left over stays in `rest` for the next payment. So all the wages of a work together are never more than was named for its hands. Hours beyond what is left to do aren't
   paid. In a bee nobody is paid and nothing is bought: what an account still holds then stays in it until it is closed (6.3).
4. **What is said of a wait.** If nothing was done today, `late_since` is set the first time, with its reason: `coin`, `siege`, `weather` or `festival`;
   a day with work clears it. A day with work is one on which something was bought, added to `fetching`, brought or built. A day that added nothing isn't one, however much was begun before it:
   so the day after the coin ends says `coin`. Materials are never the reason: with coin they come.
5. **When a wait has been too long.** It can't be asked by whether something was done today: nearly every treasury gets a few copper from its own stall, and a day on which they
   buy one plank would begin the count again for ever. It goes by what the work still **lacks**: the wages of the labour not done, and 1250‰ of the goods not brought, less the cash in the
   account. `mark` keeps the day and that sum. It is set when the work is opened, when its payer changes and when its needs grow, and again each time what it lacks has fallen, since the mark, by **a quarter of the whole cost** or
   to nothing. A work is **overdue** when it lacks something and its mark is older than its wait. A day of siege moves the mark on by a day. So whoever pays steadily keeps the work, and nobody holds one up with small coin.

   | Work | Its wait | What follows |
   |---|---|---|
   | `build`, `extend` or `clear` of the hero's, and a repair or a rebuilding of a place of their own | none | It waits as long as it takes |
   | A repair the hero ordered of a place that isn't theirs | 30 days | It passes to whoever's task the place is (section 7), with all that was put in (6.3). It is still the hero's gift by what they gave |
   | The same outside any settlement | 90 days | Nobody's task: it is `abandoned`, and the place keeps the condition it had |
   | A repair by a holder | 60 days | The council's |
   | A repair by the council | 60 days | A bee (section 7) |
   | A repair by the households | 30 days, since it is the same people who would do it as a bee | A bee |
   | A clearing by the council (9.4) | 90 days | `abandoned`, and ordered again later |
   | A bee | none | It needs no coin, so it always ends |
   | A public work the hero ordered (10.4) | 30 days | The council's |
   | A public work of the council's | half a year of the calendar, for **a tenth** of its cost | `abandoned`. It may take three years to pay for (10.2), so it is measured by a smaller step. A day on which the council's repairs took all of its share (10.3) moves the mark on by a day |

   There are four quarters in a cost, and each passing on begins one more wait, so in the very worst case a repair is a year late before the bee begins; with a treasury that can pay next to nothing it is 60 days, or 120 if a holder had it first; households that can pay next to nothing begin after 30.
6. When the hands are all in and the materials too, it is `done`, that day, and its account is closed.

**No work is done**, and nothing is bought or fetched, on a day the settlement is under siege or keeps a festival, or when bad weather takes the day: a storm or a blizzard
over more than half of the hours from 06:00 to 18:00. `economy_day` works these days out before the days are run and
hands them to `advance` as one input, `idle = {day: {settlement: reason}}`, the way `_festivals` hands it the
festivals. The weather comes from `weather.fronts` for the settlement's region and that day's minutes, which gives the
same fronts whatever stretch is asked for. A region whose sky somebody controls gives none, and loses no day.

Labour isn't taken from the settlement's pool of workers in this draft: the crew are a few people of a town whose
households are hundreds. In a hamlet of 20 the crew is held to a tenth of the households, at least 1.

**It must hold that `n` days in one go equal `n` single days**, storms and festivals among them. So everything the step
reads is in the book, in the profile, or a function of the day. Nothing it reads is changed by a rule outside the economy's day during the same
stretch, but by the midnight steps before it, which the scheduler already runs one by one.

### 6.5 When it is done

The economy's day marks the row `done` and names it among its notable things. The **places' day**
(`rules/places/works.py`, `places_day`) runs right after `economy_day` in the midnight's turn-over
(`world_tick._turn_over`), and does two things in this order: it finishes the works done that day, then it applies that day's
causes (section 4). The whole midnight, for places:

1. The political close of the day that ends: a town changes hands, a siege begins or goes on.
2. The day's facts land, an author's `place_outcomes` with them.
3. The economy's day: the works go on, and a fire begins.
4. The places' day: works finished, then war, siege and fire.

So a repair that ends on the day the town burns leaves the place whole that night, and the fire takes another. A work
finished for a place that is sound already changes nothing. For each row done, `places_day` gives:

- `PlaceConditionChanged` to `sound`, for a repair or a rebuild;
- `PlaceRaised`, for a build (section 8);
- `HoldingChanged` with its new room, for an extension (section 9);
- `PlaceCleared`, for a clearing, when nothing in 6.1's list holds, after a `HoldingChanged` that ends the holding the hero has there now, if they have one
  (9.2 says how it is found). If something does, it is asked again each midnight, and the hero is
  told once what is in the way;
- `PlaceRaised` for a public work that was given a lot, with no owner and no holding (10.1). One without a lot gives no
  change of a place. Either way its effect is read from the finished row (section 10);
- a line for the hero when it is theirs, when they are there, or when they gave to it;
- the deed for the news (section 13).

### 6.6 What the hero can do about any work

**Where it can be done.** One rule for all of it, `works.at_hand(simulation, work)`: anywhere in the work's settlement
(`market_here`), as `work` is found today, or at the work's place. A new building has no place before it is done, a hamlet has no council house, and
nobody needs to stand in a burnt inn to pay for its roof. For a place outside any settlement it is at that place. An order
to repair goes by the same rule.

- **Work on it**, by a choice of its own (`build:work:<work>`, 8.2). The council's "repairs" opening in `openings` can't serve: it is there only where
  a tax pays guards, its employer is the treasury, and `work` takes the opening with the most hours left, whichever that is. So `work` gets an
  optional work to aim at. The hours of a day (ten at most), the hours left today and the roll are the same as there. **The wage comes from the
  work's own account**, by the hour, as far as its cash goes: an eighth of the wage kept in its row, held to the hero's level as
  `hourly_k` holds it. **Unpaid**, if the hero says so, for the hero's own building, and for a bee. The hours count as labour
  done either way, eight of them as a day of labour, and one and a half times as much when the roll is a good success, up to what is
  left. They come on top of the crew's, and the next day's fetching goes by them (6.4). The hero may get ahead of the materials by the room 6.4 gives them; past it
  the work is refused with that reason ("The stone isn't here yet"), and they can bring some. In a town with coin in the work that doesn't happen to who works on it day after day. In a hamlet, or without coin, it can. If [professions.md](professions.md) is built, the hero's level in the work's trade is added to that roll. The council's old
  opening stays as it is for a day's wage with nothing to show.
- **Bring materials.** Goods of the groups needed, from the pack, up to what is still needed (need less `brought`, whatever is being fetched): sold to the work at what it would pay a holder
  that day (never above 1250‰ of the base) while its cash allows, or given. Only what is sold has to fit whole; the last thing given may be worth more than what was lacking (6.4).
- **Give coin** to it, up to what it still lacks (6.4). A gift isn't given back when the work ends (6.3). A bee wants no coin and buys nothing, and says so: it is helped with hands and with goods that are given.
- **Order a repair** of a place that isn't theirs: the hero is its payer. If one is open already, they join it, which is
  a gift. The owner must be alive and willing (nobody refuses a free roof), and the hero gains what a gift of that worth
  gains by the rules on gifts and deeds.
- **Give up** a work they are the payer of (`build:stop:<work>`): a `build`, an `extend`, a `clear` or a `repair`. The account
  is closed by 6.3 and the place keeps the condition it has. A plot's price isn't given back, and the plot is free again. Of a
  public work the hero ordered, only their part in it can be left: the council becomes its payer, as when it is overdue (10.4).

A gift of coin, goods or unpaid hours counts as a deed when the work is done, once, by what it was worth against the
whole: under a tenth nobody speaks of it. A public work the hero ordered themselves counts as the largest deed of its kind (Q-927), whatever others added.

## 7. Who repairs what

Damage must not be a slow way to empty the world. So there is always somebody whose task it is.

| Place | Who orders the repair | From |
|---|---|---|
| A seller's or a service's own place, damaged | Its holder | up to 600‰ of each day's surplus of its account, before it is drawn (6.4). Who has a stake in that business, the hero included, is paid less by it while it repairs, as after any bad week |
| The same, shut or ruined | The council, since a closed holder earns nothing. Its holder adds what it has over its working capital on the day the work is opened, unless it is a bee from the start | the council's surplus |
| A home, or a place nobody owns | The households | their account, at most 100‰ of it in one work |
| A public place (council house, gate, shrine, market) | The council | its surplus (10.3) |
| The hero's | The hero, and nobody else (section 9.4) | the purse |
| A place outside any settlement | Nobody, unless the hero orders it. The work is done from the nearest settlement (6.3), and it is never on that one's queue nor done as a bee. An author can mend it by an outcome, which is no work | the purse |

- The queue is worked out each week per settlement: what isn't sound, without an open work, and isn't `no_repair`. The first in the
  queue is the last healer, the last lodging and the council house, then shops and services, then the rest; equal ones by day
  damaged, then by id. One repair is opened at a time in a hamlet or a village, two in a town, three in a city.
- **A holder's repair** that is overdue after 60 days (6.4) becomes the council's.
- **A floor.** If a repair of the council's is overdue after 60 days or one of the households' after 30, or if it would be the council's and the settlement **has no council**, the settlement does it as a **bee**: the households give the hands for
  nothing, at a crew of 2, and fetch the materials for nothing as well. Every settlement has a treasury in the book, so that says nothing about a council: it has none where no polity
  rules it (`authority.sovereign_of` is empty) and no market tax is taken. As built, one that a polity rules but that takes no tax and has had nothing over its reserve lately (10.2's running sum is 0) is treated the same: its council could never pay, and the balance run had a village's smithy shut for the 60 days for nothing. The households become the payer (6.3) and `bee` is set. Where a bee begins on the day the work is opened, the holder of the place adds no coin, since a bee would never spend it.
  `bee` ends when anybody but the households becomes the payer, as when the hero buys the house back (9.2). A bee needs no coin at all, so it always ends. It takes long, but a place can't stay shut for ever because
  a hamlet has no treasury. A ruin that nobody needs (no service, no worker, no sleeper) is let stand: ruins are good places.
- With these numbers and the coin there, a shut shop in a town is open again two to three weeks after the fire, a ruined inn in about
  six weeks. By a bee the shop takes two to three weeks and the inn about three months, after the 60 days (30 for a house). That is the pace to judge by (section 16).

## 8. The hero builds

### 8.1 A plot

A settlement has **plots**: how many buildings the hero may add. By size: hamlet 2, village 3, town 4, district 2, city 6.
The number is fixed by the settlement and lessens by those built on. A settlement's author may set it, zero included.

At the council house, or with whoever answers for the settlement when it has none, the hero asks what is to be had. Each
plot is one of the town's own free lots on its map, known by its number there (8.4). Where it is is told by one rule: "by the" and the name of the nearest gate or named building to the lot's middle on the town's map ("by the Road to Mill End", "by the Rusty Flagon"), the lower id when two are equally near. In a district, which has no
lots (3.4), a plot is only a number (`plot:1`, `plot:2`) up to the district's count, and it is described by the district's own words; nothing is ever refused there for want of a lot. It
costs a fifth of what that kind of building is bought for in that settlement (`F.PRICE_DAYS`: 60 days' wage for a house, 40 for a workshop, 24 for a stall),
paid to the treasury or the households.

Refused, with the reason said:

- by a council the hero is wanted by, or whose standing with the hero is in the lowest two bands;
- under siege; where a law forbids it (`property` as a kind of law, when a polity has one);
- when the hero already owns that kind there, or has one of that kind **being built** there (one of a kind per settlement stays
  the rule). `property._held` sees only holdings, and a house under way is none yet, so the order and `property._buy` both also ask the
  ledger for an open `build` of the hero's of that kind in that settlement.
- when the name is taken by a place the settlement's anchor (3.4) has a road to, or by the anchor (8.3).

In the wild there are no plots in this plan (Q-921).

### 8.2 The order

One turn: the plot, the kind (`house`, `workshop`, `stall`) and any rooms (section 9). Code answers with the coin, goods and
days, and the hero says yes or no. On yes: the plot is paid for, the work's account is opened with **at least a third**
of its cost, and the hero may put in the rest at any time. When the coin runs out the work waits, and the hero is told.

**How a line becomes an order.** A new reading family, `build`, aimed at one of the choices the scene lists, as the
`politics` and `broker` families are. Code writes the choices from what is possible here and now; the model only picks one:

| Choice | Slots it may use |
|---|---|
| `build:ask:<settlement>`: what plots there are, and what a building costs | |
| `build:house:<plot>`, `build:workshop:<plot>`, `build:stall:<plot>`: the order. The plot is the number of a lot, or a district's own (8.1) | `money` (what is put in), `build_rooms` (from the list of 9.1), `place_name`, `place_words` |
| `build:work:<work>`: hours of work on it (6.6) | `quantity` (hours), `unpaid` |
| `build:stop:<work>`: give it up (6.6) | |
| `build:find:<holding>`: a house bought earlier gets its place on the map (9.2) | |
| `build:room:<holding>:<room>`; `build:clear:<place>`; `build:keep:<place>`: another year for a ruin of the hero's (9.4) | `money` |
| `build:raise:<settlement>:<kind>`: give a public work (10.4) | `money`, `place_name` |
| `build:repair:<place>`: order or join a repair | `money` |
| `build:give:<work>`: coin or goods for an open work | `money`, `quantity`, the item as the second target |

An order without a named sum is answered with the price and changes nothing, and the choice stays on the card. So yes or
no is the player's next line or a click, and no question waits in the state. `place_name` (60 characters) and
`place_words` (200) are new slots beside `kin_name`, and `unpaid` is a new yes or no.
Refused, each with its reason: `stop` for a work somebody else pays for, or one that is done; `find` for a holding that has a
place, that isn't the hero's any more, or where no lot is free; `work`, `give`, `stop` and `repair` where the work isn't at hand (6.6); `work` when no
hands are needed or there is nothing to build with, on a day no work is done (6.4), or when they have worked their hours. In a fight the family is refused as the other dealings are ("busy").

The name and the line of description are kept as the player's words, held to a length, cleaned as every player's text
in a prompt is, and used for the place's name and description. They change no rule: "a fortress with a dragon" is a house
called that.

### 8.3 The place

When it is done, `PlaceRaised` puts one row in the campaign's `locations`:

- id `built:<settlement>:<n>`. `n` is the next number of `place_works.count`, one counter for every place raised in the
  campaign, whether it was built, bought (9.2), found (9.2) or a public work (10.1). It only ever goes up, so no id is given twice, and
  it can't clash with the world's ids or the game master's `gm:` ones. Whoever makes the change reads the counter and
  puts the id in it; two places raised on one midnight take the numbers in the order of their works' keys;
- the name (the player's, else one from the table of texts with the hero's own name: "Ilse's house"), the description, its **ground** `land: {kind: building, settlement: <id>}`, with `size`, `setting` and `terrain`
  copied from the ground of the settlement's anchor (3.4; `size` is left out in a district, whose size is no place's), `group_id` and the region of its
  settlement, and `access: private` for every kind. A workshop or a stall isn't a `shop` to the crime rules: a shop with no
  worker of the world's is open all day to anybody (`places.hours`), and the hero's customers are the economy's figures, not people in the room;
- `owner_id: player`. `places.owner_of` stays as it is and answers nobody for it, since each of its callers expects a person of the
  world (who is robbed, whose strongbox, who presses the charge). Whether a place is the hero's is a question of its own, `is_heros(simulation,
  place_id)`, which reads this field (9.3);
- the same shape for everything `PlaceRaised` makes, a public work too. Nearly every rule that asks which settlement a place is in goes by `land.settlement` (the market that is here, whose law and
  court, who sells, the brokers, the scene), and what kind of place it is goes by `land.kind`. A place without them would lie outside its own town;
- roads both ways to the settlement's anchor, five minutes. `_join_roads` files a road under the **name** of the place it leads
  to, so a second place of the same name would take the first one's road. So a name is checked against the exits of the anchor
  twice: at the order, where it is refused, and at the raising, where a name that was taken since gets a number behind it ("Ilse's house, 2"). A clearing
  removes a road only if it still leads to the cleared place;
- `built: {day, work, lot}`; `lot` is the lot's number on the town's map (8.4), and `work` is empty for a place that no work made.

It is **not an invention**: no lore layer, no world review. It is the campaign's own, listed under
`place_works.raised`, and nothing of it is ever offered to the world. A campaign's upgrade never touches it.

And the holding: `HoldingChanged` as a purchase would make it, with `place_id` added. A purchase of a stall opens its
business as well (`HolderOpened` by `_business_id` and `business_profile`, then `HoldingChanged` with `business` and `drawn_sold`), and so does
this, here and when it is bought back (9.2): else the hero has a stall that can sell nothing. A workshop is no business, today or here: it has
its stations and its upkeep. Its `price`, which its upkeep and its sale go by, is the lower of the bought price and
what this building cost at most with its plot (6.2). It sells for 800‰ of that as any does, so nobody gets rich by building to sell. **The link goes one way**, from the holding to the place. The row in `raised` (`{settlement, lot, work, day}`) names no holding, since one place can
have several, one after another (9.2). From then on `home_here` and
`own_stations` answer **at that place** for a holding with a `place_id`, and anywhere in the settlement for one
without, as today.

### 8.4 On the map

**Everything is drawn as if nothing had been raised, and what was raised is laid on top.** Today one new place and one new road redraw every town in the world: `_mixed_seed`
(`map_settlement_assembler.py`) mixes the ids of all places and all routes into a town's seed, so its lots, their sizes and which of them is the smithy are dealt anew. The gates are the first four
exits by id, so there would be a "Road to Ilse's house", and perhaps no gate to the next town. And roads are drawn one after another by id, the later joining the earlier.

So `base_graph(graph)` is the world graph without the rows that have `built` and without the routes that lead to one. `world_graph_source` hands `built` on with a place's name, region and
services, so the graph knows them. The atlas is read against this base, and from it are made the towns' lots, sizes, roles, gates and streets, the points of the places, the regions' windows and the roads. That holds for the
drawn maps and for the turn's own (`map_world_integration`), which use the same assembler. The raised places come after, in the order of their numbers. Then building a house changes no other thing on any map, and
clearing one neither, but for this: if the roles were dealt anew in the meantime (3. below), a building of the world's that had to take another lot goes to the one it would have had, and in a district the places that were raised later may move a little. A campaign with nothing raised has its whole graph for a base, so its maps stay as they are.

**The lot in a town:**

1. A town has a fixed number of lots, sixteen today, and each has a number (`_lot_index`) that stays with its corner of the town. The id of a lot's object also holds its role, and roles are dealt anew when the
   game master adds a place to the world. So what is **stored** is the number (`built.lot`, and `lot` in a work's row). It is given at the order, from the free ones, and kept.
2. The lots of raised places and of open works are taken out first. Then the world's own buildings take theirs from the rest, by the rule there is. They choose as they would have without the raised ones, since a lot
   that was free when it was given is one that none of them had chosen.
   The numbers held by open works aren't in the world's graph. They are handed to `map_drawn.drawn_maps` beside it and are part of its key, or a map kept from before the order would show another building on that lot.
3. When the game master adds a place, the roles are dealt anew, as they are today, and the world's buildings may change their lots, as they do today. The raised place keeps its own, and a world building that would have
   had it takes another.
4. If a later version of the assembler has fewer lots, a raised place without one is listed on the town's map without a drawn building, and can still be entered from the list. The same goes for a building of
   the game master's when no lot is left for it. The browser makes that list from the map's objects, so the assembler gives each of them an object that isn't drawn: a point at the edge of the market, its name, its
   `location_id` and its inside. A test of the list has one.

**The town's own people don't live in it.** `people_at_home` picks a house for each made person who is at home, from all the buildings that are drawn as a house. It picks from the houses of the base map as before, and one
whose pick is a lot that was built on goes to the next house by number, and when no house is left, to any other building of the town that has no name of its own. So nobody is drawn asleep in the hero's house, and nobody else's home moves.

**What it is on the map is told by code, never read from its words.** The stored atlas doesn't have a place that was raised in play, and `stored_atlas` derives such a one from its name and
description. "The Old Mine", as the player calls their house, would be a mine. So a row with `built` gets its entry from its kind: a building with the role `house`, `smithy` for a workshop,
`market` for a stall, and for a public work the role nearest to it; its host is the town.

**In a district** there is no town map. A raised place stands on the district's own map as its venues do, a place with that role and an inside of its own, which `map_drawn` draws for a venue already. The
points of a region's places are worked out one after another, each at a distance from those before it, and the map's window from all of them (`map_geography.positions`, `region_window`). The raised ones aren't in the base, so they get their
points last, in the order of their numbers, inside the window that is there. Their roads are drawn last as well, on the region's map and on the world's: they may join a road that is there and never bend one. A stop on the way
(`map_drawn.wayside`) is found from the world map's roads, so it stays where it was. In a town no road is drawn for a raised place, since a building's end of a road is its town.

**The turn's own map of a region** (`map_world_integration`) sets its places on a grid by their number in the list, the rows as far apart as the map's height allows. One more place would move them all, and one set after the last row would lie outside the map, which the contract refuses
(`map_object_out_of_bounds`). So a raised place gets no cell there. It stands at its settlement's point, in a district at the point of the place it was raised beside, moved a little by its number and always inside the map, and its route is drawn between those two points.
This is tested with four and with nine places in a region.

**What the drawn maps are kept by.** `map_drawn.drawn_maps` keeps a campaign's maps for an hour under a key made of the graph, the atlas, the lore and the designs. The graph's hash is in it, so a built place is drawn at once.
A place's condition is in none of these. So the ids of the places drawn as ruins are handed to `drawn_maps` beside the held lots, and are in its key: those the hero knows to be ruined (3.5), and for the place they
are in, what it is. Without that a map looked at before the fire would be shown for an hour after it, and a rewind to before the fire would show the ruin. Marks aren't part of a drawn map; they are laid over it at each reading.

**The marks.** One function, `condition_markers(definition, simulation, visible)`, gives one for each place on a town's or a region's map that the hero knows not to be sound. Both overlays that a map is shown with ask it: the turn's own
(`project_session_map_overlay`), which has no marks of places today, and the browser's (`browse_overlay`), where `shut_markers` stands today and only for towns. `MapMarker.kind` gets one more value, `damaged`, with the words as its label
("Damaged", "Out of use", "In ruins"). A place has one mark: for a place that is shut or ruined it is this one, whoever may go in; for one that is only damaged, the padlock if it has one, with "damaged" added to its words. The browser draws the
new kind with a figure and a style of its own (`RpgMapOverlayLayers.tsx`), and the list beside the map says the same words.

**The hero's own is always on the map.** A town's map names a building only when its id is among the known ones: places visited, the one the hero is in, and where the roads from there lead. A house in town is on none of the
roads from the inn, so a new house would be one more unnamed building until its owner had gone in. `world_graph_source` therefore adds to `discovered_location_ids` every place that `is_heros`, and every place the hero has given to or
worked on. It adds nothing to `visited_locations`: they still haven't been inside.

An old campaign that keeps a graph of its own (`state.world_graph`) is mapped from that and not from its places. Nothing makes such a graph today, and what the game master adds isn't on those maps either. There a raised place is in the lists and
can be entered, and isn't on the map.

**Its inside is designed as any building's is** (Q-16: a place the story added is the campaign's own, designed from its
description). A raised place is a building with a description, so `map_drawn.designable` takes it the first time it is
drawn, and the design is stored for the campaign, never for the world. Code puts one sentence of its own before the
player's words: the kind, the size and the rooms ("A workshop with a forge and a room above."). The rooms on that list are
checked in the answer as the design's validators check a role's needs; the player's words are data to it. Until the design is there, or if
it fails, the role's plan is drawn, as today. A new room asks for a new design by the redesign that exists for a
campaign, once, when its work is done.

**A ruin's inside is drawn by code**: the building's outline, broken walls, open to the sky, and what was left in it. The
model is asked for nothing: `designable` and `redesignable` both answer no for a place drawn as a ruin, or a building burned before its first visit would be designed as if it stood, and the player offered a new design for a
shell. `_interior` asks for the ruin's plan first, before a design and before the role's plan, and doesn't put the outer walls around it that every building gets. The design it had is kept, and is used again when the place is rebuilt.
Nothing is stored at the fire. The drawn grid of a room is stored as the campaign's own map when the hero is in it (maps.md, "One layout"), and `session/turn/local_map._drawn_arrival` makes a new revision when the room's drawing is no longer
the one that is stored. So the first arrival after the fire stores the ruin, and the first after the rebuilding stores the house again. Whoever stands inside on the day is put outside first (4.1), so there is always an arrival.

## 9. What the hero owns

### 9.1 Rooms

A holding with a place can have rooms, at most three, each a work of its own (`extend`) or in the first order:

| Room | What it does | Hands and materials | timber / stone / metal |
|---|---|---|---|
| Stable | The hero's animals and one vehicle are kept there without a fee | 25 + 25 | 850 / 100 / 50 |
| Cellar | A chest of the house holds twice as much; food in it spoils half as fast | 30 + 30 | 200 / 750 / 50 |
| Guest room | One companion or guest more sleeps there as at home | 25 + 25 | 650 / 300 / 50 |
| Forge | A forge's work can be done there | 30 + 50 | 150 / 550 / 300 |
| Workbench or table | The same, for that station | 15 + 20 | 800 / 0 / 200 |
| Study | The hero's own study counts as done in quiet | 20 + 25 | 900 / 50 / 50 |

Each is one condition in one existing rule: `carrying`, `chest`, `rest`, `own_stations`, `lessons`. A room with nothing to
hook to isn't in the list.

*As built:* the cellar and the study are left out, because the game has nothing for them to hook to yet: no chest has a
limit, no stored food spoils, and no rule asks for quiet to study in. The guest room's rule is the party's: a companion who
waits in one loses no bond by it (`rules/party/upkeep.py`).

### 9.2 Bought houses get a place too

A house, stall or workshop **bought** from now on is one of the town's unnamed buildings: it takes a free lot, one that isn't drawn as a house as long as there is one, so that the town's people keep their homes, and gets a
`PlaceRaised` at once, without a work. If the town has no free lot, it is a record as today. In a district it needs none, and gets its place without (8.4). Holdings already in a
campaign stay records; the hero can ask for them to be "found" on the map at a visit, for nothing. This is the last
step of part 3 (Q-920).

**When a holding with a place ends**, the building stays where it is and still takes up its plot. A holding ends in four ways, in four
places of the code: a sale (`property`), upkeep unpaid too long (`property`), a debt collected (`credit.py`, which closes an owned holding and its business), and a business seized. Each
goes through one function, `property.ended(simulation, holding_id)`, which gives the `HoldingChanged` and with it what this section says of the works open there. Its
`owner_id` goes with the holding: the reducer sets it when a `HoldingChanged` gives the hero a holding with a `place_id`, and
empties it when that holding is no longer held. From then on it is a building nobody owns, as many in a town are, repaired by the
households (section 7). Its `access` stays `private` and it has no household, so `let_in` lets nobody in, and its business is closed with the holding, so nobody
sells there. A work of the hero's that is open there is closed by 6.3 if it is an `extend` or a `clear`, and they get back what 6.3 gives them. **An open repair goes on, and changes its payer** (6.3): the settlement's households take it over, as for any
place nobody owns, with its account and materials. What the hero had paid moves to `given`: it was part of what the buyer took over, they have no claim on it, and it counts as other gifts do when the repair is done (6.6). Its `for` is empty, as the place's owner is.
One who wants the coin back gives the repair up before selling, and the sale says so before it is confirmed. There are always such households, since a holding is always in a settlement (`property._rent` and `_buy` write it, and Q-921 keeps it so). When the hero buys the place again while the repair is open, the payer changes back by the same rule: what the
households paid is in `given`, and what the hero pays from then on is `paid`. If it had become a bee, it is one no longer. Both changes are a `BuildingRevised` in the turn or the tick that ends or begins the holding, after its `HoldingChanged`. A family home there is lost by the rule that exists (`family/home.home_lost`, which looks at the
holding's own record). When the hero buys that kind of holding there again, they get the empty one, the lowest id first, before a new place is raised. So buying and selling can't fill a town with
houses.

They get it by a **new holding with the same `place_id`**, since an ended one is never opened again (`reducer._holding_changed` refuses it). The new record takes over the rooms of the last holding of that place, which were built into
the walls. What the hero had left there lies under the old holding's id, and is fetched as it is today: from any house or room they have in that market, whatever became of
the holding it was left in (`property._keep`). **Whose place it is now** is one function, `property.holding_at(simulation, place_id)`: the holding that is `held` and has this `place_id`, or none. There is never more than one. Everything that needs the holding of a place asks it:
the clearing (6.5), the year of a ruin (9.4), the upkeep, `home_here` and `own_stations`. The year of a ruin is counted from the day it fell or the day this holding began, whichever is later.

### 9.3 Others in the house

`let_in` answers `household` for a place that `is_heros`, before it asks anything else, and `may_be_in` and the trespass rules hear it from there. `places.locked`
doesn't ask `let_in`, so it answers no for such a place itself: nobody is offered their own front door to pick. A place of the hero's
has no strongbox and nobody in it to rob: `crime/strongbox` and `crime/steal` go by `owner_of`, which names nobody. Those who live there are the ones the family
plan's home names. Anybody else is let in by the hero, and the crime plan's rules on trespass, theft and break-in apply
to the hero as victim only as far as they do already. Thieves who come to the hero's house are out of scope.

### 9.4 It can burn as well

- The hero's building can be hit by the same causes. Rule 3 of section 5 spares it from a surprise: it is held to
  `damaged` by a fire, a siege or the town's fall, unless a siege of the town has been known to the hero for ten days or more. Then it is hit like
  any other.
- The hero is told by the way news reaches them (`word`), not at once across the world.
- Its goods stay. Its upkeep stops while it is shut or ruined. If the hero lets a **ruin** of theirs lie for a year of the
  calendar with no work open on it, the council clears it (6.1): word goes to the hero 30 days before, and an order to
  rebuild, or a visit to ask for another year, stops it. The council never clears a building that is only shut, one with
  anything of the hero's in it, or one that 6.1 would refuse for another reason. The holding is closed and nothing is paid.
- *As built:* what a stall has in its till and on its shelves counts as something of the hero's in it, so nobody else clears it
  while there is any. When the hero has their own stall taken down, it is settled at that midnight as at a sale: what it owes is paid
  first, the rest of its takings comes to them, its stock is sold to the market at its bid, and what nobody can pay for goes to the pack.
- Selling a damaged holding gives the price less the repair.

## 10. Settlements develop

### 10.1 Public works

A closed list. Each needs a size, is had once, and changes **what one or two named rules already work out**. Their materials are split
as 650 / 300 / 50 (timber, stone, metal) for a granary, 200 / 750 / 50 for a wall and 900 / 0 / 100 for a village's palisade, 500 / 400 / 100 for a watch house, a bridge or a road, 600 / 350 / 50 for a market
hall, and 550 / 400 / 50 for a school and an infirmary. One function says
what stands: `raised_here(simulation, settlement, day)`, from the finished rows and what the world's author wrote
(section 12). A work counts from the day **after** the one it was done on. No effect is stored a second time.

| Work | Least size | Hands + materials | What it changes | Where |
|---|---|---|---|---|
| Granary | village | 150 + 150 | Room for staples +500‰, and they spoil half as fast | The settlement's `capacity` for the group (overlay), and a new `spoils_k` of the settlement, 1000 without a granary, by which `world.spoil_and_store` multiplies the good's own |
| Wall or palisade | village | 500 + 600 | A village counts as walled; a town, which always does, holds better: the 1500‰ in `_power` is 1650‰ | `war._walled` answers a level in thousandths instead of yes or no. A town: 1500, 1650 with this work, 1000 while its walls are broken (section 11). A village: 1000, 1650 with this work, 1000 again while that is broken. `war._power` reads it. **`_sieges`** reckons the watch at 1500‰ everywhere today, in a village without walls too, when it asks whether a place is stormed. It takes a town's level as it is, and for any other place the higher of 1500 and its level. So a village whose palisade is broken is as if it never had one. All ask `raised_here` |
| Watch house | village | 120 + 120 | Guards +250‰ where a tax pays them; the watch's minutes to a place in its own settlement × 0.7 | The settlement's `guards` (overlay); `crime/reach.on_duty`'s minutes, which `alerts_due` goes by |
| Market hall | town | 250 + 250 | A stall's day costs a third less; a fair brings half as much again | `economy/ventures.pitch_day`; the room a fair fills in `world.fair` |
| Bridge or made road | village | 200 + 250 | One road out of the settlement, named when it is chosen, takes × 0.8 of its time, and weather lengthens it half as much. A road out is one that leads to a place of another settlement or of none; a settlement all of whose roads stay inside it can't have this work, and it is never among those a council or the hero may choose | One helper, `road_minutes(simulation, road_id, day)`, read by the hero's travel (`rules/ways.py`), by word's edges (`word/travel._edges`) and by the overlay, which works out the `days` of each caravan route over that road again as `economy/routes.derive` does; the weather's part in `rules/weather.road` |
| School | town | 180 + 150 | The people who learn there need a fifth fewer days | `TO_ABLE` and `TO_MASTER` as `aspirations/lessons.py` counts them for a teacher of that settlement. The hero's own paid lessons cost 800‰ there (below) |
| Infirmary | town | 200 + 200 | Better care, less spread | As built, the disease plan being on `main`: half the chance that an outbreak arrives there, with a season, a caravan or the hero, and half the chance to catch one in a day (`health/outbreaks._cared_for`); every rolled treatment, the hero's and a healer's, is 2 easier (`health/treat.INFIRMARY`) |

- **The overlay.** What is a figure of the settlement's profile (`capacity`, `spoils_k`, `guards`, and `households` with
  growth, and the `days` of a caravan route) goes through `politics/effective.effective_model`, which already hands the economy's day, the markets and the caravans one
  model with the laws laid on. Today it returns the world's own model untouched when no law or market authority changes
  anything (`_touched`). It must also count a settlement as touched when something was raised there, when its households have changed, and when a place
  with a holder in it is shut or ruined (3.3); a world with none of these gets the same object as now.
- **The order in it**: what `derive` worked out; then growth (10.5); then public works; then the laws. So a work's share is
  of the town as it has grown, and a law has the last word, as today.
- **Several days at once.** The clock's midnights are run one by one (`world_tick._turn_over` for each), so
  `economy_day` is nearly always handed one day. It can be handed several, and today it works out one model and gives it to
  `advance` for all of them. That would be wrong as soon as a work is finished or a town grows on one of those days, so **`economy_day`
  asks day by day**, while `advance` and its `_Day` keep their signature and are called with a range of one:

  ```
  moved = book
  for day in range(last + 1, today + 1):
      at = simulation with its world_economy = moved
      model = model_of(at, day)
      moved = advance(model, moved, day, day, conditions(at, world_model, model), pressures, …, idle, festivals)
  ```

  The change it gives is made from `book` and the last `moved`, as today. Three things make it hold:
  - `model_of` and `effective_model` get an optional `day` (default: the clock's). It is used for the works alone; laws,
    margins and authority are read as before.
  - What the overlay reads that a day of the economy can change is in the book itself: the finished works and the growth (10.5).
    So `at` has it. The rest (laws, conditions of places, pressures, the weather's `idle`) doesn't change inside the call, since only a
    midnight's other steps change it.
  - `advance` already promises that n days at once equal n single ones, so in a world with no works and no growth this gives today's book to
    the coin. To save the time there, the one call for the whole range stays when the book has no open work, no finished public work and no
    growth to work out.
- **The direct readers** aren't part of the overlay: `war`, `crime/reach`, `ventures.pitch_day`, the hero's travel, word's edges and the lessons
  ask `raised_here` or `road_minutes` when they are worked out, with the day they work for. None of them changes with
  growth.
- **A hero's lesson.** `learning.price` is given only the world, the tier and the terms, so it can't know a school. Beside it stands `lesson_price(simulation, tier, terms)`: `price`, times 800‰ if `raised_here` finds a sound school today in
  the settlement where the hero is. A teacher teaches who is there with them, so it is the teacher's settlement as well. The three that name a teacher's price ask it: `lessons_here` (the tree view), `learn` (the
  purchase) and `told_by`'s "you teach it for". A **writing** on sale (`for_sale`) keeps asking `price`: a school makes no book cheaper.
- A public work becomes a **place** too, when there is a lot for it. The lot is chosen and kept when the work is opened
  (`lot` in its row), and only if more lots are free than the hero has plots left there, so that the council never
  builds on the hero's last one. On the day it is done it gets a `PlaceRaised` (6.5) with `access: public`, no owner and no
  holding; a wall's place is its gatehouse. Then it can burn as well, and `raised_here` counts it only while it is
  sound or damaged. **Without a lot it is only a row**: it stands, has its effect and can't be damaged. A bridge or a road never has
  one, and nothing in a district has.
- What the world wrote counts: a town whose author wrote a granary has it. The release check reads the places' roles and
  the new `public_works` row (section 12), and the engine never guesses from a name.

### 10.2 Who chooses, and when

**The setting.** `Setting("settlements_develop", "world", "Settlements develop", …)` in `rules/settings.py`, one of its own, with
`off` (0), `slow` (50) and `normal` (100, the default), and `harder=0`, as it isn't a difficulty. "Economy activity" can't serve for it: it has no "off", and
it says how many caravans travel. **Off**: nobody chooses a public work, no settlement grows, and no fire begins but the game master's. **Slow**: a council chooses once a
year and not once a season, and a fire is half as likely. The setting comes with the fires, in step 2; what it says of councils and growth holds from steps 6 and 8. What burns or falls is repaired by section 7 with every setting, and the hero may give a public work with every setting. Q-956.

**What a work answers.**

| What has pressed | The work |
|---|---|
| scarcity | granary |
| crime, order | watch house |
| beasts, security | wall |
| trade | market hall, or a road where the size is too small for one |
| nothing | the first the settlement lacks and is big enough for, of: market hall, road, school, granary. The infirmary joins here once the disease plan is in |

`issues.ISSUES` has more: treasury, ambition, loyalty and faith. No work answers those. For them, and when the work of a row stands there already or the settlement is too small for it, the row "nothing" is
read, and `asked_for` (below) stays empty, so it counts as an answer to nothing.

**Under a polity it is a matter of its own.** It can't be one more proposal beside the others: `ranked` sorts a matter's proposals by how much they answer it, so
one that answers a famine a little would never come before relief or an export ban, and one that answers it a lot would replace them. A council
builds when nothing burns. So `issues.matter` gives, **once a season**, the matter `{issue: "works", proposal: "works", alternative: "", target:
"<settlement>:<kind>", asked_for: <issue>}` at the first sitting at which

- no petition waits, the hero's or the people's. `SittingAnnounced` takes a waiting one off the row, whatever the matter is, so it would be lost to a
  matter that doesn't hear it;
- and no other issue presses (none is at `MATTER_AT`), or
- the issue that presses most is the one it has dealt with already: the same as "what has pressed" below. So a trouble that lasts for years can't keep a wall from ever being built against it.

It is announced, lobbied for, voted on and vetoed by what stands: `SittingAnnounced`, `V.decide`, `PolicyDecided`, `PolicyVetoed`. What is new:

- `works` in `PROPOSALS` (authority `A.MARKET`, no policies) and in the words for issues; it isn't in `ISSUES`, so `signals` and petitions don't know it.
- The lean of a member who has none written: 0 today for every proposal, and with a sum of 0 a council votes everything down. As a devout
  bloc leans to act on a matter of faith (`DEVOUT_LEAN`), so everybody leans +1 to a public work, and in a warlord's polity −1 to any but a wall. An author can write
  leanings on `works` as on any other proposal.
- **Asked again at the sitting.** Between the announcement and the sitting the treasury may have been emptied or the town lost. So `_sit` asks `works_eligible` once more before
  the vote: the settlement is on the polity's ground, the polity holds `A.MARKET` in **that** settlement (`may_bring` is content with any one of them), it can afford the work (below), and its treasury holds
  at least its reserve that day. "At least" and not "more", since a treasury gives away each evening all it has over its reserve, so a healthy one stands just at it. The same is asked when the matter is announced.
  If not, the decision's outcome is "no longer possible": nothing is opened, no legitimacy is lost, and `works_asked` isn't written, so it can come up again.
- **Legitimacy.** `_sit` gives "answered" when the proposal's `effects` name the matter's issue, which for `works` is never so. For this matter it looks at
  `asked_for`: a work that was passed against something that pressed counts as an answer to it, once, on the day it is passed. One that answers "nothing" earns none.
- **What is said.** "Whether to build a granary in Aldermoor" needs the kind and the town out of `target`, and the word tables are given only the issue or the proposal. So one helper, `matter_words(simulation, polity_id, row)`, takes
  the whole matter or decision, answers for `works` from its target and for every other as the tables do now. Whoever has such a row in hand asks it: the announcement and `_sit`'s lines in `politics/day.py`, `sitting_line` and
  the announcement in `rules/word/world.py`, `politics/card.py`, the labels of a favour and a bribe in `politics/acts.py`, `tellings.moments` and `tellings.wrong_claims`, and `government.offers`, where the hero rules or is the steward
  ("Decide on … at court"). A standing order the hero leaves there for `works` is a yes or a no to public works of any kind in any town. A decision keeps its `target` today only when it passed; for `works` it keeps it with every outcome, or "the granary was voted down" couldn't be said. "No longer possible" gets a line of its own there ("the treasury can't bear it now"): today every outcome those lines don't know is told as
  "has no means to answer". A veto keeps only the proposal's name in its change, so its line is made from the row's `matter`, which is still there.
- On a yes, `_sit` gives `BuildingOpened` beside its `PolicyDecided`. The polity's row keeps `works_asked`, the day this matter was last decided, yes or no, which is how the next close knows that the season has had it. `PolicyDecided` writes it.
- **What has pressed** is the issue of its latest decision of the past 60 days whose issue is one of `ISSUES`, so neither a sitting on works nor one at which nothing pressed; else nothing. A vetoed matter needs no rule: `PolicyVetoed` leaves
  it in the row, it comes up again at the next sitting, and what is decided then is on record.
- **Which settlement** of its ground: of those that can afford the work (below) and had nothing raised in the last year (as built: with two seasons the balance run gave eight works a year in ten settlements), the one where this issue is highest by `settlement_signals`; equal
  ones by more households, then by id. With no such settlement there is no such matter.

**Without a polity**, a settlement with a treasury decides in the places' day of a season's first day (a year's, when slow), by the highest of its own signals if that is at
`MATTER_AT`, else "nothing".

`settlement_signals(simulation, settlement, day)` in `issues.py` gives scarcity, crime, beasts and order for **one** settlement, by the formulas `signals`
has for a polity's ground: `signals` itself takes a polity and adds up all of it.

**What it can afford.** The work is opened only if a year of what the treasury has lately had over its reserve would pay 600‰ of its share for a third of it: `surplus × days in a year ÷ 30 × 600‰ ≥ cost ÷ 3`. `surplus` is a running sum
of about the last 30 days, `s − s ÷ 30 + today's`, in `world_economy.surplus.<settlement>`. The economy's day writes it where it works out that figure anyway (6.4), and only while the setting isn't off.

### 10.3 What it pays with

Today all of a treasury's surplus goes to the households the same day (`draws`). With open works of the council's, up to
600‰ of that day's surplus goes to their accounts first, until each has all it needs: repairs before public works, then by key. The rest goes to the households
as before.

The work's wages go to the same households, and so does what is paid for fetching. Only what is bought goes elsewhere, to the holders who sell it, who
pay it on as wages and draws. So the settlement's circulation changes little and slowly, and that is what the balance
run has to show (section 16).

With nothing to repair and nothing chosen, `draws` is as today to the coin.

### 10.4 The hero gives a public work

The hero can order one (Q-927) from the list of 10.1 at the council house, or with whoever answers for the settlement when it has none, as a plot is asked for (8.1) (`build:raise:<settlement>:<kind>`):

- one that the settlement has the size for and doesn't have, while no public work is open there;
- with at least a third of its cost put in at once. The council adds nothing, but takes it over when it is overdue after 30 days (6.4), as with a repair;
- refused by a council that would refuse the hero a plot (8.1);
- it counts as the settlement's work of that season (10.2), so the council chooses none beside it;
- its place, if it gets one, has the name the hero gave it, held to a length and cleaned as in 8.2, and nobody owns it.

### 10.5 Growth

The last step, and only after the rest has run in the balance run for two years of days: a settlement's `households` drift.

- Once a season, by at most 20‰, up when wages were paid and staples met on at least 900‰ of the season's days and the
  settlement has room; down after a season of shortage, war, plague or with a tenth of its buildings ruined.
- Never beyond 1.3 or below 0.7 of what the world wrote. A village stays a village: `size` never changes in this plan.
- The number is stored in the coin book (`world_economy.growth.<settlement>`: `{k, met, paid, days}`, `k` in thousandths and
  the season's counts so far), because the economy's day is what counts and changes it, at the end of a season's last day.
  `derive`'s own figures stay the base it is measured from. In the overlay of 10.1 it scales everything that `derive` works out from the number of households: of the settlement `households`, `demand_k`,
  `shares_k`, `targets`, `capacity` and `guards`; of each local holder its `share`, `working` and `positions`, and a maker's `output_k`. What is a choice and no quantity (`accept`, the
  basket's goods, prices) stays. One function does it, the one `derive` shares, so that a town grown by a tenth
  is what `derive` would have made of a town a tenth bigger; a test compares the two, field by field, so that a figure added to `derive` later can't be forgotten here.
- Every one of these figures is worked out from the base and `k` each time, never from yesterday's, so roundings don't add up over the years.
- The people the hero can meet aren't changed by it. Population is peopled on first arrival, and stays.

*As built:*

- **Those who come bring coin, and those who leave take some.** The balance run over five years showed why: with the same coin
  spread over more households, a growing town's people ran out of money, and after one bad harvest it couldn't buy the fuel its own makers
  had (832 days short instead of 192). A new household now brings what one had when the world began, in its purse and in the trades it owns, and
  a leaving one takes an equal part of what the households there hold. Both are counted in the ledger as coin that came in or
  went out (`in`, `out`), so the conservation equation holds as before. With it a settlement that grows is short on no more days than
  one that doesn't.
- What is dug up (ore, stone and the like) isn't scaled: `derive` works it out from the settlement's size and the site, not from its households.
- "Wages were paid" is a day on which nine in ten of its places of work are staffed; "a season of shortage" is one with the staples met on
  fewer than half of its days; a plague counts when it is grave (it takes a fifth or more of what is made); war is a siege under way or a storming that season.
- "Has room" is a plot left inside its outline (8.1). The ruins that count are those the settlement would have standing again: not an author's own ruin, the hero's,
  or an empty shell nobody rebuilds, which would empty a small village for good.
- A season is judged only if at least half of its days were counted. With the setting off nothing is counted and nobody comes or goes, and a
  settlement keeps the size it had come to.
- In a world at peace and with no hero, settlements grow until they are at 1.3 or have no plot left. The towns, which are short of bread more often, grow more slowly than the villages.

Whether to have it at all is Q-924. Without it `households` is what the world wrote, always.

## 11. War and its marks

- A town that is **stormed** is hit once (section 4). One that opens its gate, starves or is held until it gives in isn't.
- The occupier inherits the queue and pays for the repairs from the treasury it now holds. A warlord's kit does the
  walls first and nothing for the shrine; a civic one the lodging and healer first. That is the queue's order by kit, and
  nothing else.
- Walls are broken while the wall's place is shut or ruined, or, where there is no such
  place, for 30 days after the settlement was stormed. Then `_walled` answers 1000, no wall. `_sieges` goes by it for a town (10.1), so a town stormed last week is easily stormed again. A village is
  never easier to storm than today, with a broken palisade or without one.
- `politics.md`'s out-of-scope line on places is replaced by a pointer here.

## 12. What a world's author can write

A play section `place_works`, all of it optional. A settlement's id is a town's, or a district's, which is its region's (3.4):

| Row | What it says |
|---|---|
| `settlements.<id>.plots` | How many the hero may build on; 0 for none |
| `settlements.<id>.public_works` | Which stand already: `[{kind, place_id?, road?}]`; `road` for a bridge alone, the route's id |
| `names.<kind>` | What this world calls a kind of public work ("grain vault"): at most 40 characters, one line, for a kind of the list |
| `places.<id>.keeps` | Never worse than damaged (section 5) |
| `places.<id>.condition` | The place's condition when the campaign begins, with its line: a world may open with ruins |
| `places.<id>.no_repair` | It is let stand: the ruin is the point. Nobody can order its repair, and only a `place_outcomes` row mends it |
| `place_outcomes` | `[{when: {fact: value}, place, condition, line, once}]`: a fact that breaks or mends a place |

`place_outcomes` lands as the other fact effects do (`consequences.effects_come`), once, when its condition comes to
hold, and so also from a fact that waits (delayed-consequences.md). It may set any condition, `sound` included, and
isn't held back by section 5: an author knows their story. Deaths in it are a fact effect of their own, if the author
writes one.

**Release checks.** Refused: an id that isn't a place; a condition out of the list; an outcome that ruins a place at
which another quest's step, a thread's act or a service that quest needs is set, with no fact that forbids that quest; plots over the
size's number × 2; a public work under its size, or a bridge without a road out; `condition`, `keeps`, `no_repair` or an outcome for a place that isn't a building (3.1); a settlement's id that is neither a town nor a district. Warned: a settlement whose only lodging or healer may be ruined by an
outcome, or is `no_repair`; an outcome with no line; `keeps` on more than half a settlement's places; a settlement in which no place is a building, since nothing there can burn, be repaired or be named here.

**What the checks go by.** Whether a place is a building, how big a town is and what is a district is a place's *land*, which the launch works out from the map's atlas (`published_launch.ground_places`): the one the author adopted, which
is in the world's own metadata, else the canon's, else what the places' words suggest. `play_section_findings` is given only the ids of places and regions today. So the part of `ground_places` that reads this becomes a function that both use,
`place_lands(revision, start, adopted_atlas)`, and the check gets what it answers. The editor and the release have the world's row and hand its adopted atlas over. An import checks the bundle's own, which has the metadata too. A caller that has only a revision checks by the canon's
atlas or the derived one. An author can adopt another atlas after the release, so the launch asks once more: plots and public works over what the size allows are held down to it, and a condition for something that is no building is passed over. The game never stops for it.

**How it gets from the author to the campaign.** `place_works` is one more play section, and each of these has to know it, or an
author's row is lost on the way without a word:

| Where | What |
|---|---|
| `genesis/worlds/world_play_sections.py`: `WorldPlaySections` | The published section, a dict checked by its own rules, as `belief` and `travel` are. Absent means empty |
| the same: `SECTIONS` | The section's name |
| the same: `PlaySectionsDraft` | `None` by default: a draft that says nothing leaves what the canon has. An empty one removes it |
| the same: `parse_play_sections`, `play_sections_document`, `with_play_sections` | Read, written and laid over the canon like the others |
| `rules/places/authored.py`: `findings(section, world)` | Every check above. `play_section_findings` calls it, which both the editor's view (`play_section_authoring._view`) and the release (`semantic_validation.play_section_release_findings`) ask, with codes of the form `play_section_unknown_place:place_works:<id>`. `draft_findings` sees only the shape of a draft and has no world to check against |
| `play_section_publication.py` | It hands the adopted atlas to the check. The rest goes through `with_play_sections` and the release findings. A test publishes a draft with the section and reads it back |
| `play_section_later.py` | `_read` counts the facts that `place_outcomes` wait for as used, and `later_notes` counts such a row among what the hero meets only where it is, as a closed door is |
| `rules/consequences.py`: `authored_outcome` | It reads `place_outcomes` beside `fact_effects`. Without this the game master could set the fact an author's ruin waits for |
| `rules/arc/acts.py`: `fact_scope` | It reads them too and rates one as `effect_scope` rates a place's effect, `local`. Without this an act of the story that ruins a place would count as a personal matter |
| `rules/arc/setup.py`, `author_main_story.py` | Nothing. A main story's epic fact must still be answered by a fact effect; a ruined place alone isn't an answer |
| `published_world_setup.py`, `published_launch.py` | The section reaches `world_model.place_works`. The conditions at the beginning are laid down once, when the campaign is made, **after** `ground_places`: before it no place has a land, and none would be a building |
| `world_bundle.py`: `bundle_version` | A world whose `place_works` isn't empty, in the canon or in the draft kept with its metadata, is exported at a version that an older install refuses. Else that install would open it without its ruins and say nothing. The number is 5 while no release reads 5 (v0.2.0 of 2026-11-27 reads 1 and 2), and after such a release the next one. A world without the section is exported as today. Both are tested, and that a world goes out and in again without loss: an import gives settlements and places new ids, in the section's keys too |
| `play_section_authoring.py` | `_references` gets `settlements` (towns and districts, with their size) and marks which places are buildings; the warnings are among `_view`'s `notes`, or the editor doesn't show them |

**The editor** gets one page, "Buildings and works", in step 1:

- its entry in `SYSTEM_SECTIONS` (`genesis/worlds/authoring_presentations.py`), and in the browser a panel of its own, `RpgWorldPlaceWorksPanel.tsx`, as `belief` has. It is registered in `RpgWorldEditorShell.tsx` in all three places: `DEDICATED_SECTIONS`, `WORLD_PANELS` and the icons. Without
  them the page falls to the general one for lore, which can't edit a play section;
- fields and not raw JSON: for each settlement its plots and which works stand, with the place or the road; for each building its condition, line, `keeps`, `no_repair`, and its outcomes as rows of fact, value, condition, line and once; the world's names for the works. It saves
  through the draft of all play sections, whole;
- words for every code of this section in `describeFinding` (`rpgPlaySectionFields.ts`), refused and warned, since a code without words is shown as it is;
- clearing a field: it is left out of the draft, and is gone, since `save_play_sections` replaces the draft whole. (The `null` that the plans for stealth and for professions ask for is about the forms of single people and items, which are laid over the stored row. This page has none of those.)
- a test of the component that fills, saves, clears a field, reads it back empty, and shows a finding.

A campaign keeps the release it was begun on: nothing today moves one to a newer release. If that is ever built, it takes the new `plots`, `keeps`, `no_repair` and `place_outcomes`,
and never lays down a beginning's `condition` again.

**World Forge** writes none of this in the first version, nor does the draft that an author can ask for (`generate_play_sections`). A world without the section plays with the defaults: plots by size, nothing raised,
nothing ruined. What it does need from a world is **buildings**: a world's inn that the map takes for a landmark can't burn. World Forge proposes an atlas that says what each place is, and an author adopts it; a world whose author hasn't is read by its places' words, and the warning above says when that finds no building.

**The shipped worlds** hardly do, by the maps they have today:

| World | Buildings by today's atlas | What is done, in step 1 |
|---|---|---|
| The Market Road | One. Its canon has no atlas, but the launch derives one, in which the Rusty Flagon Tavern is a building of Market Square | Nothing. The one inn is the last place of its kind, so the world's causes leave it `damaged` at worst (section 5) |
| Aurelia | One, the guild hall of Starfall Village | Its atlas names what its towns' places are, where the lore says it |
| Vesper-9 | Its places are venues of districts, and those count by 3.1 | Nothing |

The table is by `ground_places`, run on each world as a launch runs it; another way to derive an atlas, without the campaign's own graph, takes the tavern for a site. So `place_lands` derives on that graph, as `map_atlas_authoring._campaign_graph` builds it, and the check, the editor and the launch agree.
Aurelia is packed again as its README says, with its new checksum. A campaign that is under way keeps the world it was begun on. One old enough to have got its places' lands by the upgrade (`session/upgrades/needs.py`) has them from its places' words, and may have fewer buildings or none; there a fire burns in the abstract, as today.
From step 2 the starter town can have a fire, so goldens and long playthroughs on the Market Road may move: the seeded chance is drawn for it as for every town, and the commit says which moved. A ruin to begin with, or an outcome, is for the worlds' authors to write later.

**No world names or words in the rules.** The texts for conditions and works come from one table by kind; a world may
replace a work's name in its section (`names`), nothing else.

## 13. What the news and the narrator are told

- **Word.** Two ways, as today. What the **hero** did in a turn (a gift, an order, arson) is a deed by `word/deeds.deeds`, which
  reads the turn's changes and knows only the hero's acts: `built`, `repaired`, `gave_to_town` and `burned` join
  its table (`records.TRAITS`). What **happens at midnight** isn't theirs, and nothing carries it yet:
  `places_word(before, simulation, changes, day)` in `rules/word/world.py`, beside `politics_word`, called at the end of the places'
  day, so it is there before `word_daily` runs. It tells of a place that burned or fell, a place
  whole again and who paid for it, a public work finished, a building of the hero's finished. Each of these has a `text` that names the place, and those about a condition have `place_told` (3.5). A deed the hero did in their own turn (`word/deeds.deeds`) needs none: they were there. Every word of the midnight does, also one that counts as the hero's deed. A work the hero gave a tenth or more to is told as their deed, once,
  here and not in the turn they gave it.
- **The narrator** gets, for the place the hero is in: its condition and since when and why; an open work with its
  progress in words ("half done", "waiting for coin", "stopped by the storm"), who pays, and who is at work there. For the settlement: at most one line, the most
  recent change the hero hasn't seen.
- **Claims.** `rules/fact_claims.py` can't check this: its subjects are only those that the world's own `fact_effects`
  name. So the plan adds a sibling, `rules/places/claims.py`, with the same two functions. `facts(simulation)` gives the
  places that have a condition, an open work, or a work ended in the last 30 days, by name, with what the hero can know
  (`known_condition`, 3.5): what they see where they stand, and what has reached them as word. `claimed(text, facts, told)` finds a sentence that calls one of
  them open or closed, whole or ruined, finished or unfinished, against that. The bridge
  (`session/narrative_engine_bridge.py`) puts it in the request beside `fact_claims`, and
  `narration/narrative_engine/validation.py` refuses the narrator's own prose with `unsupported_place_claim`; a person speaking may
  be wrong. As there, the refusal reads the same whether the claim is untrue or only unheard of, so it tells nothing. A place without a
  row isn't a subject, and what is said of it isn't checked.
- **People** who work, live or worship at a changed place have it among the things on their mind, by the ambient talk's own
  sources: one line, "my shop burned nine days ago, and the council hasn't begun".
- No secret goes in. Who set a fire is told only where the crime record has it as known.

## 14. State, changes and owners

New section `simulation_state.place_works`: `{conditions, hero_knows, left, raised, cleared, count, outcomes}`. In the coin book: `works` and its counter, `growth` and `surplus`. In a polity's row: `works_asked`.
Keys named once, in `foundation/state/sections.py`.

| Change | What it does | Owner |
|---|---|---|
| `PlaceConditionChanged{place_id, condition, cause, by, day, line}` | Sets the condition row, or takes it away for `sound`, and turns the day of whoever was there. Refused for an unknown place, one that was cleared, and a condition it has already | `rules/places/condition.py` |
| `PlaceConditionKnown{places: {place_id: {condition, minute}}, seen_sound: [place_id], left: {id: minute}}` | What the hero now knows of these places (3.5), which rows go because they saw the place whole, and what they left | `rules/places/known.py` |
| `PlaceRaised{place_id, row, lot, work_id}` | One new `locations` row, its roads, its entry in `raised`, and the counter: a building of the hero's, whose holding follows in a `HoldingChanged` of its own, or a public work with a lot (no holding, no owner). `work_id` is empty for a place bought or found. Refused for an id in use, one that was cleared, or a number that isn't the counter's next | `rules/places/raise_place.py` |
| `PlaceCleared{place_id, day}` | Moves the row out of `locations` to `cleared`, with its roads, its condition, what the hero knew of it (`hero_knows`, `left`), and its entry in `raised`. The grid the hero last stood on there stays with the campaign's other map instances: a turn undone reads it, and as no id is given twice nothing else does. Refused for a place that isn't in `raised`, and for one that a `held` holding still names: whoever clears it ends that holding first, in the same turn | the same |
| `BuildingOpened{work_id, row}`, with a `PurseChanged` to it | A work and its account | `rules/places/works.py` |
| `BuildingGiven{work_id, by, goods, coin, hours, worth}` | What the hero put in: to `paid` if they are its payer, else to `given` | the same |
| `BuildingRevised{work_id, row}` | New needs for a worse condition, or a new payer (6.3) | the same |
| `BuildingClosed{work_id, row, sold, back}` | Given up by its payer, or by an author's outcome. Closes the account (6.3) | the same |
| `EconomyAdvanced.works`, `.works_dropped`, `.growth`, `.surplus` | The day's progress, the accounts closed that day, the old finished rows that go (6.3), the towns' growth and their running surplus, with the rest of the book. The reducer merges the change's parts by key, so each row is given whole, with all its fields | `rules/economy/world.py`, as for its other parts |

The works' changes need names that don't read like `WorkDone` and `WorkChanged`, which are about employment. The
builder may call them `BuildingOpened` and so on; what they own is as here.

New mechanics: `build` (plot, order, extend, clear, order a repair, give a public work, give, stop, find) and `burn`. Each goes into
`PipelineMechanic`, `run._ACTION_TYPE`, `run._FAMILY`, `direction.ACTIVITY` and the lists of `test_mechanic_owners.py`. The choice `build:work`
is planned as the mechanic that exists, `work`, with the work it is aimed at, so an hour of labour has one owner. It gives a `WorkDone` for the hours, a `PurseChanged` from the work's account when it is paid, and a `BuildingGiven` whose `hours` are
the labour; the reducer adds them to `done` and `helped`, and counts them as `given` only when they were unpaid.

**From the line to the mechanic**, for both, or the player can only ask and nothing happens:

| Step | Where | What is added |
|---|---|---|
| The families and target kinds | `rules/intent/reading.py` (`Family`, `EntityKind`, `ReadingSlots`) | `build` with its kind `build`; `burn`, aimed at a `place`; the slots of 8.2 |
| What each may be aimed at | `session/turn/intent.py` | Their descriptions, `build → {build}`, `burn → {place}` |
| The choices in the scene | `session/turn/scene.py` | `rules/places/dealings.choices(simulation)`, as `politics.acts.choices` is read |
| The plan | `session/turn/planning.py` (`_plan`) | A branch for each; in a fight, busy |
| The resolution | `session/turn/resolution.py`, `foundation/state/extract.py` | The mechanic's own function, and its change types under its family |

A test for each choice goes from a reading to the planned mechanic and its changes. The families change the intent
prompt, so its golden and the intent gate are run at steps 3, 4 and 7.

**What the browser is sent.** Every change of a turn goes to the browser whole unless `rules/undertakings/view.py` hides it, so each new one is decided there and has its line in the test of `reported`:

| Sent | Sent in part | Left out (`HIDDEN`) |
|---|---|---|
| `PlaceConditionKnown`; `PlaceRaised`, `PlaceCleared`, `BuildingOpened`, `BuildingGiven`, `BuildingRevised` and `BuildingClosed` when they are of the hero's own place or work, or in the settlement they are in | `WordMade`, `WordTransmitted`, `WordDropped` and `WordCaravansRead`: a word with a `place_told` that the hero hasn't heard is left off. `reported` does that for a word of an unheard fact (`unheard`), and looks only for `facts`, in the stored words and in `WordMade`: both ask for either from now on. `place_told` is a new field of a word's row (`word_row`). `PlaceConditionKnown` without `left` | `PlaceConditionChanged`: it names a place the hero may not have heard of and `by`, who did it. What the hero may know of it comes as `PlaceConditionKnown`. The rest of those in the first column |

`EconomyAdvanced` needs nothing: its own `reported()` sends the days and how many records moved, never the records. The test holds that for the works too.

**What the player's screen shows.** `player_session_view` hands on a fixed list of sections, and `place_works` doesn't join it. Each row here is made by a function of its own in `edge/api/payloads/`, with its type in the web contract and a component with a test:

| Field | Where it is seen | What it says | What it keeps back | Step |
|---|---|---|---|---|
| `place_state` | The scene's heading | The condition of the place the hero is in, in the table's words, and the open work there with how far it is in words | Who set the fire, unless the crime record has it as known | 1 the condition, 2 the work |
| `works_here` | A group "Work to be done here" beside the people | What is at hand (6.6): the place, who pays, what is still lacking in coin and goods | What a treasury holds | 3 |
| `plots` | The answer to "what plots are there", as a card | Each free plot, where it is, and for each kind the plot's price and the most the building can cost | | 4 |
| `holdings` | "Your character", a new part "What you own" | Each holding: its kind, its name and place or only the town for one without, its rooms, its condition as known, and its upkeep. The game shows holdings nowhere today | | 4 the list, 5 the rooms |
| `my_works` | The same part | Each open work of the hero's: progress, what was paid, the most it can still cost, and what it waits for | | 4 |
| `settlement_works` | The scene's heading in a settlement, folded | Which public works stand, and the open one | The council's book | 6 |

What can be done now is offered as suggestion cards (`session/turn/suggestions.py`), each with its choice of 8.2 as the target: from step 3 "Work on …" and "Give to …", from step 4 "Ask about land to build on", the three orders with their price and "Give up …". At most two of them are on the scene's list at once, the hero's own work first; the
whole list is in the parts above, whose buttons send the same lines. An order's yes is the card with the price on it. The route's contract changes with every row, so `npm --prefix web run api:generate`, `api:check`, the web's tests and its build belong to the gates of steps 1 to 6.

**Stored shape.** A new document version, with an upgrade that adds the empty section and the empty ledger. Holdings gain an
optional `place_id`, absent in old ones, and `HoldingChanged` writes that place's `owner_id` too (one more entry in `CHANGE_WRITES`). Nothing else of an old campaign changes. JSONB key order: every iteration over
`conditions`, `works` and `raised` is sorted.

**Cost.** The turn's overhead is over its target already, so on an ordinary turn nothing is worked out here but the lookups of 3.5, the condition of the place the hero is in, and the stand-in in `whereabouts`, which is skipped when `conditions` is empty. While something is
broken, `learned` also walks the rows of `conditions` and `hero_knows`, which are few, and never the places. The rest runs at midnight.

**Rewind and takes.** All of it is in the document and rewinds with it. The map is drawn from the document.

**The system map** gets a node for `rules/places`, and `rules-coverage.md` a row for each rule.

## 15. With the other plans

| Plan | What meets |
|---|---|
| politics.md | The matter of public works, how a town falls, the walls' level, the occupier's queue. Section 28's line goes |
| world-economy.md | The works' step in the day, the account part, `draws`; section 19's holdings get places |
| delayed-consequences.md | `place_outcomes` land by it. "Put off the repair and it falls" is written with what is there |
| crime-and-law.md | `burn`, the hero as an owner, trespass at a shut place |
| stealth-and-intrigue.md | A ruin gives cover: its light and exposure are the outdoors'. It has no door to be fooled at. A person who answers for a town's plots sells none, and takes no gift, from somebody they take for another; a council house does, in the hero's own name. A fire is set under the look that is worn, and a hidden hero comes out by it. A building where somebody is held is spared, and one being taken down doesn't name a captive whose place the hero doesn't know. No court sits in a courthouse that can't be used |
| family.md | The home at a built place; a home that is shut |
| disease-and-medicine.md | The infirmary changes care and spread by its own bands. It joins the list once that plan is on `main` |
| main-story.md, quests | What is spared; a written quest knows a place's condition |
| world-forge.md | Later: a forge stage for ruins and works |
| undertakings.md, npc-lives.md | People who found a business (`ventures.py`) still get no place. When both are built, a `VentureOpened` may take a lot by `PlaceRaised` (Q-925) |
| maps.md | Stored lots; the campaign's designs for raised places (Q-16); a ruin's inside, stored as a new revision of the room's grid at the next arrival ("One layout", Q-63); marks of a place's condition on both overlays; the hero's own places among the known ones |

## 16. Build order

| Step | What | Model gates |
|---|---|---|
| 1 | Condition: the row, `condition_of`, every reader of 3.1, the stand-in, what the hero knows (3.5), the marks and a ruin's inside, the narrator's line and `place_state` on the screen. The section `place_works` whole, with its checks, its bundle version and the editor's page; Aurelia's buildings (12) | narration |
| 2 | Causes: fire, its chance and the setting that scales it, war and how a town falls, siege; what is spared. Works of kind `repair` and `rebuild`, their step in the economy's day, the queue, the bee | none |
| 3 | The hero and works: working on it, giving, ordering a repair; the deeds; `works_here` and its cards | intent |
| 4 | The hero builds: plots, the order, `PlaceRaised`, the stored lot, the holding with a place, clearing; `plots`, `holdings`, `my_works` and their cards | intent, narration |
| 5 | Rooms; bought houses get a place; the hero's damage and upkeep | intent |
| 6 | Public works, the matter of public works, a public work given by the hero (the balance run holds, 2026-12-23: about four a year in ten settlements) | intent |
| 7 | Arson (Q-917) | intent |
| 8 | Growth (Q-924), only if the balance run is steady (it is, 2026-12-23, once those who come bring coin: 10.5) | none |

Steps 1 and 2 go together to `main`: without repair, damage only piles up. The web's part of a step is made in that step and not after it, with the contract generated again and the web's tests and build run (section 14).

**Before step 6 merges**: the economy's balance run over 720 days, on the published worlds, with works on and off. It must show
the coin conserved every day, no settlement's staples met on fewer days than without (but for one day in a hundred: buying stone moves a caravan's day), wages within 50‰, and between two and six
public works a year in a world of ten settlements. **After step 2**: over the same run no settlement has more than a tenth of its
buildings shut or ruined on more than 100‰ of the days, but one at war. A world with no building passes that without having been tried. So the run says for each world how many buildings it has and how many were hit, and is also made on a test world of ten settlements with at
least six buildings each; that one decides, with four seeds (`scripts/rpg_places_sim.py`).

**Scenarios** for the playthrough suite:

1. A fire in a village shuts the smithy. The smith stands in the square, sells nothing, and says why. Weeks later it is open and nothing else has changed.
2. The same fire, the same seed, where the smithy is an active quest's place: it is picked again, and is only damaged.
3. A town is taken by force. Two buildings are hit. A second run from the same seed hits the same two.
4. Thirty days with a two-day storm and a festival in them pass in one journey, and in thirty rests. The works' ledger is the same to the coin, and no work was done on those days.
5. The hero works two days on the roof of a town's chapel, which has the coin for its repair: paid the same wage as before, and it is done sooner. Working on it every day, they are never sent away for want of stone.
6. The hero buys a plot and orders a house, puts in a third, runs out of coin, comes back with coin and timber, and the house is done for no more than the sum they were told. From the day after the coin ran out the work says it waits for coin. It is on the map, the smithy hasn't moved, and the hero sleeps and is at home there and not in the square.
   Looked at from the inn, before they ever went in, the map shows the house by its name; the same from another venue in a district.
   Inside it the market, the law and the council are the town's. The maps of the world, of every region and of every town are the same before and after, but for that one lot: the same lots, roles, gates and roads. Nobody of the town is drawn at home in it, and everybody else is
   where they were.
7. The hero orders a second house in the same town while the first is being built, and is refused, with the reason; so is buying one. The same when it stands.
8. A hamlet without a treasury and with a shut inn: the bee repairs it, and no copper moves for it. The same in a hamlet that makes nothing but staples, where a day of
   two people is worth less than one unit of metal: the metal comes on the second day of fetching metal, and the inn is done. In that hamlet, at a wage of 6 and with a crew of two, a damaged house and a shut smithy that the hero pays for are both finished as well, each at no more than the sum
   named.
9. An authored fact ruins the bridge house after 12 days. The quest that forbids that fact is gone from the offers, and the journal says what caused it.
10. A town raises a granary. In the next bad harvest its shortage days are fewer than in the same run without.
11. The narrator is made to say the ruined mill is grinding. The claim is refused.
12. An old campaign, upgraded: its house is still "somewhere in the town", and works as before.
13. Rewind to before the fire: the smithy is sound, and so is the map, within the hour in which the ruin was looked at. The other way round as well: the inside of an inn is looked at, it burns down that day, and is looked at again at once: a ruin, for which no design is asked and none is offered.
14. The smith gives a lesson the evening the smithy burns. Teacher and pupil are both in the square, and the lesson goes on.
15. The hero has the house taken down. While a chest in it holds things it is refused. After that it is in no `locations`, on no map, no road leads there, its lot can be asked for again, and an old journal line that names it still reads.
16. The hero orders a repair the council has begun: their coin goes into the same work. It burns again half way: the work becomes a rebuild, and what was put in counts.
17. A repair would be done on the day an author's outcome ruins the place. The outcome lands first: the place is a ruin, and the work goes on as a rebuild. In the other order of the story, an outcome that makes the place sound closes the work, and its coin goes back.
18. The hero gives 100 to a repair the council pays for with 200, and it is given up half way. The council gets back no more than its 200, the households what is over, and the world's coin is the same to the copper.
19. A granary is finished on day 5 of ten, and a season turns on day 8. `economy_day` over the ten days in one call and in ten calls gives the same book, and the granary counts from day 6 in both.
20. Two towns raise a granary, one with a free lot and one without. The first has a new place, which can burn, and then the granary doesn't count until it is repaired. The second has the effect and no place.
21. The hero buys a house, sells it and buys one again. There is one new place on the map, not two, with the same id; it had no owner in between, and they weren't let in. The room they had built is still there.
22. A draft with `place_works` is published, made into a bundle, read in again and played. The place is a ruin on the first day, and the outcome lands when its fact comes to hold.
23. The house of scenario 21 falls to ruin, after the second purchase, and lies for a year. The council clears it: the second holding is ended, the first stays ended, the place is gone, and no `held` holding names it.
24. A town has a sound school. A teacher there asks 800‰ of their price in the tree view, in what they say and at the purchase, the same coin in all three. A writing of the same power costs what it did, and the lesson costs the whole again while the school is shut.
25. The hero has paid 80 into the repair of their house and sells it. The households are the payer, `paid` is 0 and `given` has the hero's 80; the repair is given up later and the hero gets nothing back. In another run they give the repair up first and get back what is left of the 80, and then sell. In a third they buy the house again half way: they are the payer once more, with `paid` from 0, and no copper is made or lost in any of them. The same when the house is seized for a debt.
26. The hero pays for the repair of a mill that lies outside every settlement. The nearest town's wage, prices, sellers and hands serve it. They give it up half way: they get back up to what they paid, what is over goes to that town's households, the timber left is sold there, and the world's coin is the same to the copper. With no open path to any settlement the order is refused. A copy of the case in which the path closes after the work began goes on and is finished.
27. A house is ordered in that hamlet by the hero and is done as well, at no more than the sum named. Then a city with neither a forest nor a mine near. The hero's house there is done in about as many days as in a town beside both, its stone and metal fetched, and at no more than the sum named. The coin is conserved, and the market keeps its floor of timber.
28. A person with no schedule lives, by the world's row, in a house that is ruined. They are in the square. When it is rebuilt they are in the house again, and not in the square.
29. The hero's stall is finished: it opens a business, sells, and pays its keep. It burns: no sale and no cost until it is repaired. It is sold and bought back: it has a business again.
30. The hero gives their house the name of the smithy. It is refused. They take another, somebody else's new place takes that one before the house is done, and it gets a number. Every place in town can still be reached.
31. A council with a chronic shortage decides on relief at one sitting and on a granary at the next. It passes. When its treasury is emptied between the announcement and the
   sitting, nothing is opened, the word says that the treasury can't bear it now, and it comes up again. In a quiet month whose treasury stands at its reserve to the coin, it is opened. A petition that waits is heard first. In a warlord's polity the same matter fails, and a wall passes.
   Announcement, vote, court card and chronicle all name the granary and the town.
32. A town starves and gives in: no building is hit. Another is stormed: two are, and for 30 days its watch counts as without walls. A village that never had any is stormed by the same strength as today, one with a palisade needs a tenth more, and one whose palisade is a ruin the same as today again.
33. The setting off, over a year: no public work, no growth, no fire. A smithy that the game master's fire shut is repaired all the same.
34. The hero, in the village square, works ten hours on the frame of their own house, unpaid, and ten the next day on the council's repair in a village with no guards, paid from that work's account. Both are further on by a day and a quarter at least. From the next village both are refused. They give their own building up: they get back what is left, and not the plot's price.

35. A village under a polity, without guards, has a treasury whose stall brings in two copper a day. Its inn is shut, and the hero buys bread there every week. Some days a plank is bought from what the stall brought; after 60 days the repair is a bee all the same, and it ends. In another village
    the council pays a third of the cost each month: it keeps the work and finishes it. A council's granary that it pays for over two years isn't given up.
36. In a city world the hero orders a workshop in a district, names it "The Old Mine", and helps to build it. It stands on the district's map as a workshop with an inside of its own, no other venue has moved, and the hero can walk there, work and leave. A siege they have known of for more than ten days
    shuts it on a night they are in it: they are outside, at an open venue of the district. A smith whose venue burned is at that venue too. The district's stall stands where it stood, and a ride that is stolen there doesn't turn up at the hero's door.
37. A work at a wage of 5 goes on by three hours a day for a month, in one go and day by day: the same coin is paid, and never more than was named for the hands.
38. The hero's house stands, and the game master adds a place elsewhere in the world. The house is on the same lot. Whatever the world's buildings do, each has one lot and no two share one.
    The house is cleared afterwards: the maps are those of a campaign that never had it.
39. The hero sells a damaged house in a hamlet without a council. The households take over its repair, and when it has waited their 30 days for coin they go on with it as a bee. The hero buys it back half way: the hands are paid again, nothing done is lost, it is done for no more than what
    the work still lacked that day at the wage and prices of its row, and the households are named among those who gave.
40. An inn burns down in a town three days away. The hero's map shows it as they last saw it, and the turn's report says nothing. A traveller tells them: the map has the mark "In ruins", and a look inside, where they have been before, shows the ruin. They go there when it has been rebuilt without their hearing of it: it is sound from
    the moment they enter the town. They leave, and in the next town hear of the old fire for the first time: the map still shows it whole. In another run they hear first that it was rebuilt and then, from somebody else, that it burned: whole again.
    And when it burns on a night they are on the road to it, they know nothing until they arrive. And in a last run they come to the town after the rebuilding, and only there, a turn later, does somebody tell them of the fire: the inn before them stays whole on the map and in the check of what the narrator says. And where the council rebuilds an inn, the hero gives a fifth and rides off, their map shows it whole the morning after it is finished.
41. A district's shop is private after hours and shut by a fire: one mark, "Out of use", on the turn's map and on the browser's. When it is damaged only, the padlock stays, and its words say so.
42. A world with one ruin, a bridge without a road out and a public work in a hamlet is checked in the editor: the last two are refused in words. Mended, it is exported at the new version, and read in again under new ids with its ruin. The same world without the section is exported at the version it had.

## 17. Questions for the owner

The owner decided all of them on 2026-12-22, as recommended. Q-956, Q-957 and Q-971 came out of the reviews, after the others were decided.

| Q | Question | Recommendation, taken |
|---|---|---|
| Q-915 | May places be ruined by the world without an author's word (fire, war)? | Yes, with section 5's list spared |
| Q-916 | Should ruined places be repaired by the world itself, or wait for the hero? | By the world, slowly. The hero can make it faster. A world that waits for the hero empties itself |
| Q-917 | May the hero commit arson? Crime and law left it out of its first version (Q-248), so a yes widens that scope | Yes, as a serious crime with no deaths. It is the last but one step and can be left out |
| Q-918 | Do people ever die in a building that falls? | No, only when an author wrote it |
| Q-919 | How long should building a house take? | About four weeks of the world's time, less when the hero works on it |
| Q-920 | Should a bought house get a place on the map as well? | Yes, new ones at once and old ones when the hero asks |
| Q-921 | May the hero build outside settlements: a cabin, a camp, a cleared site made theirs? | Not in this plan. It needs its own rules on safety and supply. A cleared site is the best next step |
| Q-922 | One of each kind per settlement, as now, or more? | As now. More makes it a landlord's game |
| Q-923 | Is development on for every world, or a setting? | On, with the world's activity setting for the economy scaling it, and off when that is off. That setting turned out to have no "off": see Q-956 |
| Q-924 | Should settlements' populations grow and shrink? | Yes, within 0.7 to 1.3 of what the world wrote, as the last step and only if the balance run is steady |
| Q-925 | Should people's new businesses get a building? | Later, when this and the lives plans are both in play |
| Q-926 | Can the hero found a settlement? | No. Politics lets the hero found a polity at an ungoverned place, and that is enough for now |
| Q-927 | Should the hero be able to pay for a public work alone and have it named for them? | Yes, by section 10.4's rules. The name is the player's words, held to a length, and it counts as the largest deed of its kind |
| Q-928 | May the game master name which building burns? | Yes, from those the hero knows, within its one event a week. Code still says how badly |
| Q-956 | "Economy activity" goes from quiet to busy and can't be switched off. What scales development, then? | A setting of its own, "Settlements develop": off, slow, normal (10.2). Repair goes on with every setting |
| Q-957 | No fire ever begins by itself today, only by the game master. Should fires break out by chance, and in campaigns under way as well? | Yes, seldom: about one in two years in a town (section 4), scaled by the same setting. In campaigns under way as well, since the player can switch it off |
| Q-971 | Does the map show that a place far away burned before word of it reached the hero? | No (3.5). The map shows what the hero last saw or heard. It costs one small ledger. The cheaper way is a map that is always right, and that gives away every siege and fire |

## 18. Out of scope

- Strongholds, garrisons, siege engines and defending a building square by square.
- Fire as something that spreads over a map in a fight (the powers and fight tactics plans).
- Furniture, decoration, and laying out rooms by hand.
- Roads and rivers newly drawn on the map; a settlement changing its size class; new settlements.
- Slow decay of places nobody looks after.
- Tenants, rent as an income, and property bought to sell on.
- Thieves and raiders at the hero's house.

## 19. The test of success

A player who has been away for a season comes back and something in the town is different, and somebody there can say
why. They can point to a building on the map and say "I built that", or "that burned because of me". And after two years
of days, no world is a field of ruins, and none is short of a coin.
