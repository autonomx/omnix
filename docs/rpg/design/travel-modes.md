# Travel modes: each world's own rides, hired passage, and roads that are not all the same

Status: **seventh draft, 2026-12-11; architecture approved by the owner's third forwarded review; not built.** The owner asked to explore it on 2026-12-11, from a gap no note
covered: travel is the most common action in play and the slowest (route autoplay p50 12-14 s, `current-state.md`),
and the hero can only walk. The owner added the same day that different world types have different kinds of ride: a
horse and a stagecoach in one world, a motorbike and a maglev in another. So the rules know rides only by what they do
(section 3), and each world, or its era's kit, says what they are. Two forwarded owner reviews shaped the second and
third drafts; an agent code review (rounds 1 to 4 of its own, 2026-12-11, round 4 SATISFIED) shaped the fourth to
sixth (section 24); a third forwarded owner review approved the architecture and asked for the corrections in the
seventh (section 23). The architecture is frozen: what remains are corrections, not new systems. The owner questions
are Q-324 to Q-337 (section 25), each with Claude's recommendation. Arithmetic, rounding and tie-breaking are
engineering contracts in the plan, not owner questions. Every number is a first value for the playthrough and balance
suites to tune.

Depends on the weather lane (`weather-and-seasons.md`, worktree `omnix-weather`): both change `travel._leg`, and this
plan builds on its `road_open(edge, state, minute)` and its ground and going. Weather merges first. The weather plan's
settled decision holds here: **weather never closes a road** (its Q-271); only a route's authored `closed_in` seasons
do.

## 0. Why: what the engine has today

- **Everyone walks.** A road's time is the world's `travel_time` text on the route (`DEFAULT_ROAD_MINUTES` 30 when it
  gives none), paced by the time setting (`contracts.paced_minutes`). The hero marches 16 hours of each day
  (`travel.marching_minutes`), stops every 4 hours to eat and drink, and camps after 16 hours awake (`travel.walk`).
- **The journey is a simulated sequence, but the clock does not move during it.** `_journey` reduces the document
  after each road, so the next road, the people present on arrival (`routines.present_at`), quests
  (`arrival_changes`), customs (`laws.hero_customs`, checked on every road) and wayside rolls read the body as it is by
  then. `TimeAdvanced` only counts ticks (`reducer.py`); the campaign clock moves at the turn's world tick
  (`world_tick.py`). Every reader during a journey therefore takes **the clock at the turn's start plus the minutes gone
  so far** (`_leg`'s `gone`). `walk` steps the body (`survival.provisions`, `survival.elapse` with activity `road`,
  `rest.night` for camps) and the turn reports those minutes as `stepped` (`resolution.py`), so the turn's body step
  (`body.lived_through`, called from `run.py`) does not live them again. The body has five activities: `awake`,
  `road`, `asleep`, `resting` and `none` (`survival.RATES`); party members' bodies are carried along at the hero's one
  activity (`survival.members_lived`, `provisions`).
- **The way is chosen again at every place.** `_journey` calls `_first_road` before each road, so a journey re-plans
  as it goes (the weather lane relies on this to route around a road closed by season).
- **The route graph is thin.** `travel_graph_for_state` makes one edge each way per pair of places. An edge keeps its
  ends, a label, and `travel_time_ticks` rounded up to whole hours. The builder does **not** pass a route's required
  or blocking flags to the edge, though `TravelEdge` has fields for them, and it keeps only the **first** route between
  two places (`linked`). No edge keeps the route's id, exact minutes or how it is travelled; `travel._road_minutes`
  re-reads the route list (the first route between the pair). `travel._way` is a breadth-first search: the way with
  the fewest roads, not the quickest.
- **A spot on a road is named by its two places, not its route.** `wayside_id(a, b, along)` (`world/map_wayside.py`)
  sorts the pair; `_leg` from a spot reads the first route between them; `_first_road` lets a hero at a spot leave
  toward either end; `wayside_place` draws the first road between them.
- **A journey turn** takes at most `MOST_ROADS` (4) roads. It stops short at a quest's place, a barred road, a site's
  room that waits, a road encounter, or a wayside encounter rolled on arriving where no one lives (`wayside.due`).
  **Camps on a journey roll no encounters**: `wayside.camp_due` is called only when the hero rests (`resolution.py`'s
  camp).
- **Map travel** is a structured action carrying the destination only (`rpg_map_routes._map_travel_turn`:
  `{"type": "map_travel", "location_id", "confirm_supplies"}`). `PlannedAction` forbids fields it does not declare
  (`planning.py`).
- **Carriers exist, for goods only.** A fixed catalogue (`markets.CARRIERS`) of a pack animal (40 bulk) and a cart
  (150 bulk), offered with stock by a settlement's animal seller (`animals:<settlement>`), bought or hired
  (`rules/economy/carrying.py`, `world-economy.md` section 20). A purchase makes **one row with a quantity**
  (`trade.py`), and capacity counts by quantity. The animal seller buys back `mount` rows at half price. Carriers
  **slow** a journey, by 10% and 25% (`figures.PACK_ANIMAL`, `figures.CART`, `slows_k`, rounded half-up): the slowest
  one held sets the pace (`carrying.slowed`). Their rows carry `"type": "mount"`, but nothing is ridden. They have no
  place of their own: they are wherever the hero is. Their prices are absolute copper, the same in every world.
- **Carrier upkeep** is charged at the world tick for the days passed (`carrying.daily`), after hirelings' wages, all
  to one payee: the food holder of the settlement the hero is in when the tick begins, else the road's sink
  (`carrying._payee`). What the purse cannot pay is **waived** ("the animals graze"); nothing is lost. A hired carrier
  owes no upkeep and goes back once its last campaign day (`hired_until`) is over.
- **Fuel is a household staple.** `fuel` is one of the staple groups every settlement makes and its households use
  (`figures.STAPLES`, `markets` derivation), feeding wages and starting cash; it is sold at a `Fuel stall`.
- **Prices follow the world's meal.** Rations, staples and tolls are shares of the world's median meal
  (`pricing.median_meal`).
- **Fights can have allies; wayside strangers are temporary.** `Opening(allies=...)` puts people beside the hero; a
  wayside skirmish the hero joins does so with the helped side's people. Wayside strangers are made from the game
  master's checked cards for an encounter and leave the world when it ends, unless something notable passed between
  them and the hero (`wayside.end`, `kept`); an encounter ends when the hero leaves its place (`settle`). A skirmish
  has no toll (`act` refuses `pay`); standing aside settles it by the sides' strength (`_stood_aside`).
- **World Forge already describes how a route is travelled.** Its spatial route signature has `access_mode`
  (`foot_route`, `public_transit`, `controlled_vehicle`, `water_crossing`, `rail_corridor`, `portal_gate`),
  `capacity_class`, `route_blocker` and `failure_condition` (`genesis/forge/world_forge_spatial_routes.py`). Only
  certification reads it; play never does.
- **Worlds speak of rides nobody can use.** Aurelia's bundle names ships, docks and caravans; Vesper-9 has transit,
  trains and rail. The Market Road's 11 routes run from 5 minutes to 4 hours, all on foot.
- **There is one genre classifier.** `genre_kind` (`rules/player/player_progression_state.py`) reads a world's free-text
  `genre` as `fantasy`, `future` or nothing (steam is nothing); the markets' seasons and the starting kit read it.
- **Companions have no purse or belongings.** They eat and drink from the hero's pack, at the hero's rates, carried
  along the hero's stretches of time; the hero pays hirelings' wages (`party.md` section 4).

What is missing: a reason to spend money on speed, a way for distance to matter beyond rations, any route that is not
a road, and rides that fit the world they are in.

## 1. What the player experiences

- **Each world has its own rides.** On the Market Road the animal seller has a riding horse beside the mule and the
  ox cart, and a stagecoach leaves the square each morning. In Vesper-9 a vehicle dealer sells an e-bike, the maglev
  runs every few minutes, and an air-cab comes when called. After the collapse there is a bicycle, a scrap bike that
  needs fuel almost no one sells, and an armed convoy once a week. The cards and the narration use the world's words;
  the numbers behind them follow what kind of ride it is.
- **Travelling somewhere offers a choice, not only the fastest way.** For a road of 8 hours on foot:

  > **Travel to Harrowgate**
  > - *Ride your horse*: about 5 hours, no fare (the default)
  > - *Take the stagecoach*: 4 hours, 12 copper, leaves at 8:00 (in 3 hours)
  > - *Walk*: about 8 hours, no fare

  The time on an own-ride card is to the place "if nothing stops you": a quest's place, an encounter or a barred road
  can end the journey sooner, as today. A line's card gives its timetable and the stops it passes. Each stop is a
  destination the player can choose **before boarding**; stops that hold an open quest are marked ("Ashford, where
  Mira waits").
- With a ride of their own, the hero's journeys take less time. A vehicle seats companions and carries goods; it needs
  fuel or charge where an animal needs feed. A ride waits at the door of an inn or a ruin while the party goes in on
  foot, and a ride left somewhere stays there until the hero comes back for it.
- **A line is one choice, one turn:** the wait, the ride, the stops passed, and the arrival. A ship or a night train
  runs through the night: the hero sleeps aboard while it moves, and wakes there. A three-day walk can be one night's
  passage. A day coach stops for the night at a stop on its way, and goes on in the morning, with or without a hero
  who is not there.
- Some routes are **water**, **rail** or **air**: only a line takes them. Some are **tracks**: a wagon or a car cannot
  take them, and a rider goes slower. The party goes only where every member can.
- Bad weather slows roads and water and keeps no one in port; a river frozen by season holds the boats. Inside a
  coach, a train or a car the hero stays dry.
- The road is safer aboard, not safe: a coach can be held up. A longer ride is more exposed than a short one.
- Speed costs money and upkeep and saves days: fewer rations, goods that reach market before they spoil.
- On the map, lines are drawn (water and air lines dashed), and parked rides show where they wait.

## 2. Principles (from AGENTS.md and the roadmap's invariants)

- **One owner per act** (section 12). Travel stays the `travel` mechanic (`session/turn/travel.py`) for every journey,
  own or hired. A new `ride` mechanic owns the acts on a ride that move no one (park, take back, pour fuel, extend a
  hire). The trip's lapses are a tick owner (`passage`). The ride rows' places, feed, storage and fuel stay in the
  economy's carrying rule, widened. Each goes into `PipelineMechanic` and `MECHANIC_OWNERS` (or `TICK_OWNERS`), and
  each new change type into `CHANGE_WRITES` with the sections it writes.
- **One definition of an edge's time** (section 5), used alike by the search, the cards' estimates and the journey.
- **One mechanic, each world's own words.** The rules read a ride's role and figures, never its name. A world names its
  rides, or takes its era's kit (section 4), as it names its money. No world's names in the rules (AL021); a kit is
  engine data that names no world.
- **Figures within bands**, and money in the world's meals (section 3), so the balance suites hold for every world.
- **Time is simulated in order** (section 7), every reader at the turn's clock plus the minutes gone.
- **Every ride is somewhere** (section 9): with the party, or parked at a place. One row per ride.
- **Model output is a proposal.** The intent reading may name a means. Code decides whether it is possible, what it
  costs and how long it takes. The narrator phrases the committed ride; its claims are checked.
- **Seeded rolls named by purpose,** decided once and stored: `passage|<trip_id>|kind`, `passage|<trip_id>|position`,
  `passage|<trip_id>|aside`. No wall clock: departures read the campaign clock.
- **The stored shape changes only by a new document version** with its upgrade (section 14). A section's keys are
  named once (`foundation/state/sections.py`, `access.py`). A running campaign never gets new ride figures from an
  engine update except through a version.

## 3. The three kinds of data

### Routes (the world's)

| Field | Meaning |
|-------|---------|
| `id` | already there; the edge now keeps it |
| `ways` | a set from `road`, `track`, `water`, `rail`, `air`; none means `{road}` |
| `travel_time` | already there: the time **on foot** for `road` and `track` (night-inclusive, as now); for a route with no walkable way, its time at pace ×1.0 of the line that takes it |
| `one_way` | `true` for a route that runs one way only (a current, a chute); default both ways, as now |
| `requires` | a permit or other access needed to take it (phase 3); none by default |
| required and blocking flags, `closed_in` | already on routes (`closed_in` from the weather lane); now passed to the edge |

Two routes between the same two places are two edges (a road around and a ferry across).

### Rides (the world's, or its era's kit)

A ride has **one operator** (the member who rides, drives or leads it, the hero or a companion) and up to `seats`
passengers besides. A `pack` ride has no seat and no rider: it is led (section 6).

| Field | Meaning |
|-------|---------|
| `id`, `name`, `description` | in the world's words |
| `role` | `mount`, `pack`, `wagon`, `vehicle` (closed) |
| `seller` | `animals` or `vehicles`: who sells and hires it |
| `ways` | the ways it takes, a subset of its role's |
| `pace` | share of walking time on a road |
| `led_pace` | `pack` only: its pace when led by a mounted member; absent, it cannot keep up and goes at `pace` |
| `cargo` | trade goods' bulk it carries (today's `carries`) |
| `seats` | passengers it carries **besides its operator** |
| `size` | the space it takes aboard a line (a person is 1) |
| `upkeep` | `feed` (an animal), `fuel` (a powered ride) or `none` |
| `feed` | `feed`: a day's feed, in meals |
| `tank`, `hours_per_unit` | `fuel`: units of tank fuel it holds, and operating hours one unit gives |
| `price`, `hire` | to buy, and to hire for a campaign day, in meals |
| `storage` | `stable`, `park` or `none` (a bicycle by a door): which settlement fee keeps it overnight (section 9) |
| `sheltered` | whether its operator and passengers are out of the weather (a closed car: yes; a horse, a cart: no) |

A track's pace is `min(pace × 1.35, max(pace, 1.0))`: slower than the road, never faster. A track's `travel_time` is
already its time on foot, so the track takes away a ride's advantage over walking, up to walking's pace, and nothing
more: a ride at or slower than walking (a pack animal at ×1.1) is unchanged on it. This is intended.

A ride's `seats` are its passengers' places, whatever its role: a `mount` with one seat carries one companion behind
its rider.

**Role bands** (first values). Money is in **meals**, the world's `pricing.median_meal`, turned into whole copper when
the definitions are resolved into the campaign (section 3, end):

| Role | Ways | Pace | Led pace | Cargo | Seats | Size | Feed a day | Price | Hire a day |
|------|------|------|----------|-------|-------|------|------------|-------|------------|
| `mount` | road, track | ×0.3 to ×0.7 | — | 0 to 10 | 0 to 1 | 2 to 4 | 0.15 to 0.5 | 15 to 70 | 0.6 to 1.7 |
| `pack` | road, track | ×0.9 to ×1.2 | ×0.7 to ×0.9 | 20 to 50 | 0 | 2 to 4 | 0.15 to 0.5 | 12 to 45 | 0.5 to 1.4 |
| `wagon` | road | ×0.8 to ×1.3 | — | 100 to 200 | 1 to 3 | 8 to 12 | 0.15 to 0.5 | 30 to 85 | 1 to 2 |
| `vehicle` | road | ×0.1 to ×0.3 | — | 20 to 100 | 1 to 4 | 6 to 10 | — | 100 to 340 | 2.5 to 7 |

A `fuel` ride's `tank` is 4 to 40 units and `hours_per_unit` 1 to 4, whatever its role (a motorbike is a `mount` with
fuel). A `none` ride has no feed or fuel. Storage fees (section 9) are 0 to 0.5 meals a night.

**Legacy rides.** Every running campaign keeps today's two carriers as rides of its own, with their figures in copper
as they are, whatever the world's meal (section 14):

| Ride | Role | Ways | Pace | Led pace | Cargo | Seats | Size | Feed | Price | Hire | Storage | Sheltered |
|------|------|------|------|----------|-------|-------|------|------|-------|------|---------|-----------|
| `pack_animal` | `pack` | road, track | ×1.1 | — | 40 | 0 | 3 | 2 | 150 | 5 | `stable` | no |
| `cart` | `wagon` | road | ×1.25 | — | 150 | 1 | 10 | 1 | 300 | 8 | `stable` | no |

A running campaign's animal sellers keep offering them as they do now, beside any rides its world's kit adds; a new
campaign's sellers offer its world's or kit's rides only. A hero with a cart now drives it (`awake` rates, section 7)
where today they walk beside it (`road`); the golden names that change.

### Lines and trips (the world's; the trip the hero's)

A line has a **role**, the **ways** it runs on and a **service** (`scheduled` or `on_demand`), kept apart so one role
can run on several ways.

| Field | Meaning |
|-------|---------|
| `id`, `name` | in the world's words ("The Harrowgate coach", "Line 4 maglev") |
| `role` | `coach`, `caravan`, `boat`, `ship`, `rail`, `air`, `cab` (closed) |
| `ways` | the ways it runs on, inside its role's (a `cab` takes one of `road`, `water`, `air`) |
| `service` | `scheduled` (every role but `cab`) or `on_demand` (`cab`) |
| `home` | the settlement it belongs to; its fares go to its holder, `line:<id>` (section 15) |
| `stops` | `scheduled`: the places it calls at, in order |
| `legs` | `scheduled`: for each pair of stops, the **ordered route ids** between them; a leg may cross several edges without stopping |
| `range` | `on_demand`: the most route hops it goes from where it is called (1 to 6) |
| `services` | `scheduled`: its departures (section 10) |
| `called_minutes` | `on_demand`: how long it takes to come (default 15) |
| `pace` | inside its role's band |
| `runs_at_night` | whether it travels through the night |
| `capacity` | how many people it takes on one service, the hero included |
| `berths` | sleeping places on one service (0 for none), never more than `capacity` |
| `fare` | per person, per walking hour of the journey (section 10), in meals |
| `ride_fare_k` | a ride's fare per unit of `size`, as a share of `fare`; absent, it takes no rides |
| `ride_space` | the total `size` of rides it takes on one service |
| `cargo` | trade goods' bulk each person may bring, besides what rides aboard carry |
| `guards` | the share its guards take off the hostile chance |
| `meals` | whether the fare includes meals |
| `sheltered` | whether those aboard are out of the weather |

**Role bands** (first values; money in meals):

| Role | Ways | Pace | Night | Capacity | Berths | Fare a walking hour | Ride fare share | Ride space | Cargo | Guards | Sheltered |
|------|------|------|-------|----------|--------|---------------------|-----------------|------------|-------|--------|-----------|
| `coach` | road | ×0.4 to ×0.6 | no | 4 to 12 | 0 | 0.15 to 0.5 | — | 0 | 10 | 0.3 to 0.7 | yes |
| `caravan` | road, track | ×0.8 to ×1.0 | no | 4 to 30 | 0 | 0.15 to 0.35 | 0.25 to 0.5 | 10 to 30 | 150 | 0.5 to 0.8 | no |
| `boat` | water | ×0.6 to ×1.2 | no | 4 to 60 | 0 to 10 | 0.15 to 0.5 | 0.25 to 0.75 | 4 to 16 | 40 | 0.3 to 0.6 | no |
| `ship` | water | ×0.6 to ×1.2 | yes | 10 to 200 | 4 to 100 | 0.35 to 0.85 | 0.5 to 1.0 | 10 to 40 | 150 | 0.5 to 0.8 | yes |
| `rail` | rail | ×0.1 to ×0.3 | yes | 20 to 500 | 0 to 100 | 0.15 to 0.35 | 0.25 to 0.5 | 0 to 20 | 20 | 0.8 to 0.95 | yes |
| `air` | air | ×0.05 to ×0.3 | yes | 4 to 200 | 0 to 50 | 0.85 to 2.5 | 0.5 to 1.0 | 0 to 10 | 10 | 0.8 to 0.95 | yes |
| `cab` | road, water or air | road ×0.1 to ×0.3, water ×0.5 to ×1.0, air ×0.05 to ×0.2 | yes | 2 to 6 | 0 | 0.5 to 1.35 (air 1.7 to 4) | — | 0 | 20 | 0 | yes (water: no) |

A **trip** is the hero's place on a line, kept in a `passage` section while it is open (section 10).

**Definitions are resolved into the campaign.** At launch and by the upgrade, the world's rides (or its era kit's),
its lines and its storage fees are copied into the world model with their money turned into whole copper at the
world's meal (half up, at least 1). A later change to an engine kit reaches a running campaign only through a new
document version.

## 4. World types: eras and their kits

A world says which rides it has. A world that says nothing gets its **era's kit**: engine data, a list of rides with
roles, figures inside the bands, default words, and its tank fuel's name and supply (section 15). The kit decides
what exists; the world may rename, add or remove. A kit gives the roles a line may have, not lines: lines belong to a
map.

**The era is a closed list** (Q-333): `pre_industrial`, `industrial`, `modern`, `future`, `post_collapse`. It is decided
at launch, first that applies:

1. the world's explicit `travel.era`;
2. its explicit setting or time period, through a closed table of period words ("1920s", "Victorian", "near future",
   "after the fall", ...);
3. its `genre`, through the **one** genre table (below);
4. `pre_industrial`, the engine's default genre being fantasy.

**One genre classifier.** The genre words move into one table, owned by one module, keyed by era. `genre_kind` is
derived from it (`future` for the `future` era, `fantasy` for `pre_industrial`, nothing for the rest, steam included),
so its readers, the markets' seasons and the starting kit, give exactly what they give now; a test pins that. Keeping
its results means the `future` words stay exactly today's substrings (`cyber`, `sci`, `future`, `space`, `tech`,
`punk`): every "-punk" genre but steam reads as `future` at the genre step. A world that is otherwise (a dieselpunk
world, say) declares its era or its period, which come first.

A noir world set in 1940 is `modern` by its period whatever its genre says; a "noir" world with no period is read by
its genre, and a world that wants otherwise declares its era.

| Era | Typical genres | Own rides (role) | Lines (role) | Tank fuel |
|-----|----------------|------------------|--------------|-----------|
| `pre_industrial` | fantasy, historical, intrigue, grimdark | riding horse (`mount`, feed, ×0.6), mule (`pack`, feed), ox cart (`wagon`, feed) | stagecoach (`coach`), caravan; ferry, riverboat (`boat`); sailing ship (`ship`); boatman (`cab` on water) | none |
| `industrial` | steampunk, gaslight, weird west | horse (`mount`), bicycle (`mount`, none, ×0.5), wagon (`wagon`) | railway (`rail`), coach; steamboat (`boat`), steamer (`ship`), airship (`air`); hansom (`cab` on road) | none |
| `modern` | thrillers and mysteries set now | bicycle (`mount`, none), motorbike (`mount`, fuel, ×0.3), car (`vehicle`, fuel), van (`vehicle`, fuel, cargo 100) | bus (`coach`), train (`rail`), ferry (`boat`), flight (`air`), taxi (`cab` on road) | petrol, `plenty` |
| `future` | cyberpunk, science-fiction cities | e-bike (`mount`, fuel), hover car (`vehicle`, fuel), cargo drone (`pack`, fuel) | maglev or transit (`rail`), shuttle (`air`), air-cab (`cab` in the air) | charge, `plenty` |
| `post_collapse` | survival, post-apocalyptic | bicycle (`mount`, none), scrap bike (`mount`, fuel), handcart (`pack`, none, no led pace), draft animal (`wagon`, feed) | armed convoy (`caravan`, guards 0.8, every 7 days), raft ferry (`boat`) | fuel, `scarce` in a few places and `none` in most |

What the era changes is what the player meets, not how the rules work:

- **What is sold where.** A settlement has the sellers its world or kit gives it: `animals` (today's animal seller)
  and `vehicles`; tank fuel at the fuel stall where the supply allows (section 15).
- **Which ways exist.** A pre-industrial world has no `rail` or `air` routes; an industrial one may.
- **Mixed worlds** (a fantasy world with airships, a western with horses and a railway) declare their own list.

**The three bundles:**

- **The Market Road** (`pre_industrial`): riding horse, mule, ox cart; a stagecoach on the trade road; a river ferry
  if its atlas has the river (to check).
- **Aurelia** (`pre_industrial` with its own additions): its caravans and ships, already in its text, as lines.
- **Vesper-9** (`future`): e-bike, hover car, charge at the fuel stall; transit as `rail`; air-cabs. Its walking roads
  stay for the alleys.

## 5. Ways, the route graph and an edge's time

- **Walking** takes `road` and `track`. Each ride takes its `ways`. `water`, `rail` and `air` are lines only (the
  hero's own boats and fliers are out of scope).
- **Unsaid is a road** (Q-329): every world plays as it does today.
- **The edge keeps the route.** The builder (`travel_graph_for_state`), not only `TravelEdge`, changes: each route is
  an edge each way it runs (`one_way` respected), with `route_id`, `ways`, exact `minutes` (parsed once), flags,
  `closed_in` and `requires`. Parallel routes are separate edges. `_road_minutes` reads the edge. `travel_time_ticks`
  stays for the readers that use it.
- **One open-check.** Whether an edge can be taken is the weather lane's `road_open(edge, state, minute)` (flags and
  `closed_in` seasons), extended here with the means' ways and the edge's `requires`. Nothing else decides it.
- **A spot on a road names its route.** `wayside_id` gains the route: `...#<route_id>`. `_leg` and `_first_road` from a
  spot use that route, and respect its `one_way`; `wayside_place` looks the route up by id. The version's upgrade maps
  an old spot id (a hero, or anything, at one) to the first route between its places, which is what it meant.
- **Rides stay out of buildings and rooms.** A ride goes on an edge only when neither end is a building (`land.kind` in
  `survival.BUILDINGS`) or a site's room below its entrance (`land.site`). Going into one, the party's rides **wait at
  the door**: at the outer end (the street or square, the site's entrance), without asking. This is the one exception to
  "a ride is never left silently" (section 6), and the turn's lines say where they wait. Their place is then
  `waiting` at that place (section 9), not `with_party` and not `parked`: `rides_with_party` does not count them while
  the party is inside. A journey that starts inside walks out to the place where they wait; there they join the
  assignment, and the search (below) starts from that place with them. A waiting ride also rejoins whenever the party
  is at its place and moves on by an edge it can take. Rejoining at a door asks no money: a storage debt goes with the
  ride, as it does for a ride with the party (section 9). If the party leaves the building by a way that does not
  pass that place, the rides stay waiting there, and the turn says so ("Your horse is still in the square.").

### An edge's time, one formula

All in integers, thousandths for shares (`K` = 1000):

`edge_minutes = max(1, half_up(route_minutes × pace_setting_k × ground_k × going_k × means_k, K⁴))`

- `route_minutes`: the route's `travel_time`.
- `pace_setting_k`: the campaign's time pace (`settings`), for **own means only**; lines ignore it (section 10).
- `ground_k` and `going_k`: two factors from the weather lane at the minute the means sets out on the edge, in the
  edge's region (a route's `region_id`, else as the weather lane reads it), each `K` where it does not apply, by way:

  | Way | Ground (dry 1, mud 1.25, snow 1.5, deep snow 2) | Going (storm or blizzard 1.25) |
  |-----|-----------------------------------------------|-------------------------------|
  | `road`, `track` | yes | yes |
  | `water` | no | yes |
  | `rail` | no | no |
  | `air` | no | yes |

- `means_k`: the party's pace on the edge's way (section 6), or the line's pace.

Rounded **once**, half up, per edge. The same function serves the search, the cards and the journey, and it
**replaces** the weather lane's own road-minutes calculation in `_leg` (one formula, not two). The weather lane's
`footing` protection lightens the ground by one band for members on foot or riding a `mount`; the party's ground is the
heaviest any member meets (a member without footing sets it), and footing does nothing for a `wagon` or `vehicle`. The
hero's footing is read as the weather lane reads it; a companion's from the `protects` of gear lent to them (party.md
section 5), since companions hold only lent gear. A companion with none sets the party's ground: that changes the
weather lane as built (where only the hero's footing counts), and the golden names it. For own means,
the edge's minutes are then marched as today: `marching_minutes(edge_minutes)` gives the time on the move, and
`walk` adds meals and camps. On a multi-day route a ×0.6 ride's marching share is not exactly 0.6 (a "3 days" route
marches 1920 minutes against walking's 2880); that is the intended consequence of pacing the night-inclusive time.

### The quickest way

- **The search** (Q-332) minimises **the projected arrival minute**: the elapsed time the cards show, camps
  included, not only the minutes on the move. It is a deterministic search over the edges the party's assignment can
  take (section 6). Its state at a place is a **label**: the projected minute and the hero's awake minutes on reaching
  it. An edge from a label is costed by the formula above at the label's minute, marched (`marching_minutes`), and
  stepped by `walk`'s own stop-and-camp rule (a camp of `NIGHT_MINUTES` once awake `CAMP_AFTER` with more than
  `LAST_PUSH` of the edge left), which gives the next label. Meals add no time (`walk` eats between stops). The search
  keeps at each place every label no other beats on both minute and awake minutes, so it is exact for that rule and
  needs no general simulation. Ties on the arrival minute go to fewer awake minutes, then fewer edges, then the route
  ids in order, compared as a sequence.
- **What the projection leaves out.** The body's own state (a spent body that camps early, `survival.going_without`),
  supplies and fuel are not projected: supplies and fuel are checked by the asked-first rules (sections 6, 8). So the
  journey can arrive later than the card said only where the body gives out, which the card cannot know.
- **Re-planned at each place, as today.** `_journey` keeps calling the search before each edge; a road closed by season
  since the last place is routed around, or stops the journey there as a barred road does now.
- **Memoised within a turn** (the search, the edge formula's weather reads), since the cards estimate every means and
  `shortfall` re-runs travel; the latency gate includes the cards' estimation.
- **Walking compatibility.** The search lands first with walking alone. A synthetic graph proves it differs from the
  old search where it should (two long edges against three short ones: the old takes two, the new three). The three
  published bundles are run separately: where their journeys keep their ways, the golden is unchanged; where a journey
  now takes a quicker way, the difference is named in the commit as intended. The rule is not weakened to keep an old
  choice.

## 6. The party's means

Every member needs a way to travel. The hero's ride is not the party's.

**The order of deciding:**

1. **The assignment**, from the rides with the party, before any way is searched:
   - the hero operates the ride the action names (`ride_id`, section 11: "take the horse"), else their fastest ride
     by road pace, unless told to walk (Q-331); a named ride that is not with the party, or cannot be operated by the
     hero (a `pack` ride), is refused with the reason;
   - each companion, in the party's order, takes the first that applies: a free seat in a ride already assigned (the
     hero's first, then others in assignment order); a ride with the party that no one operates (a spare horse: the
     companion rides it; a spare vehicle: the companion drives it); else they walk;
   - each `pack` ride is led by a mounted member if there is one, at its `led_pace` if it has one; otherwise led on foot
     at its `pace`; a spare `mount` no one rides follows a rider at its own `pace` (the Hollowmere playtest: a second
     horse held the party to walking, and every ride took as long as the walk);
   - seats are given in that order; berths aboard a line too (hero first, then the party's order);
   - a `wagon` or `vehicle` with the party that no one is left to operate (the hero chose the horse, and no companion
     is free for the car) would be left: the journey is **asked first** ("No one is left to drive the car: leave it
     here?"), under the rule that a ride is never left silently.
2. **The search** (section 5) over the edges every member's means can take: the walkers' `road` and `track`, each
   ride's `ways` (the intersection). The pace on an edge is the slowest member's on that edge's way (Q-327).
3. **The comparison.** The search is also run for the party all on foot, leading every `pack` ride and leaving every
   `wagon` and `vehicle` behind.
   - **No way for the assignment:** the journey is **asked first** (refused with cards): "The path over the ridge is no
     road for the car. Leave it at Ashford and walk (6 hours)?"
   - **A way, but walking is quicker** (a cart, at ×1.25, always is): the journey **goes** by the assignment, and the
     cards of the next turn, and the travel cards before it, offer the walking choice beside it ("Walking the track is
     quicker: leave the cart?"). Nothing is asked.
   - **A ride is never left silently**: leaving one is always the player's choice, except waiting at a door (section 5).

**Cargo goes where the rides go.** What the party can carry is the hands' bulk as today plus every ride with the party.
A ride can be parked (or left for a quicker way) only if the goods left fit what stays with the party; otherwise the
card says how much must be sold, dropped or left first ("Your goods need 30 bulk more than the horse and your hands can
carry"). Goods are never left with a ride in this version.

**Upkeep and fuel** are the hero's, for every ride, since companions have no purse (party.md).

**Needs.** Each member's body is carried along the hero's stretches at its **own** activity (section 7).
`survival.elapse`, `members_lived` and `provisions` take an activity per body, not one for all.

## 7. Time: movement and the body, two things

Every minute of a journey is part of a **span**. A span has two separate properties:

- its **movement**: `moving` (the means covers ground) or `still`; and
- each member's **body activity**: `road`, `awake` or `asleep`, with a rest kind when asleep (`camp` or `room`), and
  whether they are **sheltered** (the ride's or line's `sheltered`, or a roof).

Movement decides the place along the way and fuel. The body activity decides needs and rest; shelter decides whether
the weather's wet and cold axes apply (weather 2.3). They do not decide each other.

| Situation | Movement | Body activity (Q-336) | Fuel | Rest |
|-----------|----------|-----------------------|------|------|
| Walking, leading a pack animal | moving | `road` | — | — |
| Riding a `mount`, as its rider or as the passenger behind | moving | `road` | if powered, burned | — |
| Driving a `vehicle` or `wagon` | moving | `awake` | if powered, burned | — |
| A passenger in a moving `wagon`, `vehicle` or line | moving | `awake` | — | — |
| Asleep on a moving line (a night ship) | moving | `asleep` | — | `room` in a berth, else `camp` |
| Waiting for a departure, a stop's dwell, a cab | still | `awake` | — | — |
| Camping, or asleep at a stop | still | `asleep` | — | `camp`, or `room` if lodged |

- **A span**, as the build keeps it, holds its minutes, its movement, each member's activity, rest and shelter, and the
  powered rides operated during it (illustrative fields, not a name).
- **One step, once.** A journey or ride turn steps all its spans itself, in order, and reports their total as
  `stepped`, so `body.lived_through` steps only what is left (a fight met on arrival).
- **One clock.** Every reader during a journey or ride takes the turn's clock plus the minutes gone: departures,
  actual call times, the weather of the next edge, who is present at a stop or arrival, quests, customs, wayside rolls,
  the trip's position and delay. The campaign clock itself moves at the world tick, as now.
- **The day's 16 hours** of travel stay for own means: the hero rides and drives as they walk, and sleeps. A line that
  runs at night is not bound by them; passengers sleep aboard while it moves.
- **Camps on a journey** stay as they are: they roll no encounter (`camp_due` is the rest mechanic's). Rolling camp
  encounters on journeys would be new behaviour, not part of this plan.

## 8. Fuel

- **Powered rides burn fuel by the minutes they are operated**, by anyone in the party, whatever their role (a ridden
  motorbike burns as a driven car does).
- **Counted in minutes.** A powered ride's row keeps `fuel_units` (whole units in the tank) and `fuel_minutes_used`
  (minutes run on the current unit). Each moving span adds its operated minutes; each time `fuel_minutes_used` reaches
  `hours_per_unit × 60`, one unit is used and the rest carries over. Both survive saving, loading and interrupted
  journeys. Fuel is a function of the total operated minutes alone: a test runs the same total split one, two and three
  ways and gets the same units. (A journey's operated minutes can differ by the per-edge rounding of section 5, at most
  a minute an edge; that is the minutes' contract, not the fuel's.)
- **The tank's count.** `fuel_units` counts the units not yet used up, the one being run included; when
  `fuel_minutes_used` reaches `hours_per_unit × 60`, `fuel_units` falls by one and the minutes over carry into the
  next unit. With `fuel_units` at 0 the tank is empty and `fuel_minutes_used` is 0: the last unit's last minute is the
  last minute the ride runs, and minutes over are not carried into nothing. A save and load keeps both numbers.
- **Handed over full.** A powered ride bought or hired comes with its tank full. One named for a journey with an empty
  tank is refused with a card that fills it where its fuel is sold ("Fill the e-bike's tank here"), and "I fill the
  bike's tank" with no cans in the pack buys the fuel from that seller.
- **Running low is asked first**, as a pack that will not see the hero through is (`travel._asked_first`: "Fill up
  here" / "Go on anyway"). The card says what going on means ("The bike runs dry near the ford; you walk on from
  there").
- **Running dry goes on in the same turn.** At the minute the tank empties, the edge is split there: the ride is
  parked at the wayside spot on its route at that share along it (section 9), a span ends, the assignment is made
  again without that ride (section 6), and the journey goes on from the spot by the new assignment, with a new span,
  under the same turn's rules: the roads already begun count toward `MOST_ROADS` (the split edge counts once),
  encounters, customs, the body and arrivals as on any journey. The spot is passed, not arrived at: no wayside roll
  there. If the new assignment cannot take the party on (a ride left with no one to operate it), the journey stops at
  the spot and asks first, as section 6 does. Where no ride is left, the party walks on.
- **Tank fuel is not the household staple.** It is an offer at the fuel stall with its own stock (section 15), never
  the `fuel` good households make and use. Two ways to buy it:
  - **into a tank**: one purchase into a named ride's tank, up to `tank`; the purse pays, the offer's stock goes down,
    the units are in the tank and never in the pack;
  - **in cans**: an item in the pack (bulk 1 a unit). Pouring cans into a tank is a `ride` act (section 12) that removes
    the cans and fills the tank by the same units, for a ride with the party or kept where the hero stands (never a
    stolen one).

## 9. Where rides are, feed and storage

**One row per ride.** A purchase of N rides makes N rows, each with a deterministic id (`carry:<ride id>:<n>`), where
`n` comes from one counter per campaign (`next_ride_number`, kept beside the rows): it only ever rises, is taken
once for each row made (bought, hired or split by the upgrade), and is never reused after a ride is sold, let go or
returned. Hiring
keeps today's rule: one hired ride of each kind at a time (`trade.py`), one row. The version's upgrade splits today's rows of quantity above 1 the same way. One accessor,
`rides_with_party(simulation)`, is what capacity, pace, the assignment and the play screen read; selling, giving or
dropping a ride is refused unless it is with the party and the hero is where the buyer is. The animal seller's buy-back
of `mount` rows reads the same accessor.

**Every ride has a place.** A ride row keeps `place`: `with_party`; `parked` at a `location_id` (a settlement's street
or square, a site's entrance, a wayside spot on its route), by the player's choice or where it ran dry; or `waiting`
at a `location_id`, at the door of a building or a site the party went into (section 5).

- **With the party:** it counts for pace and cargo.
- **Parked:** it counts for nothing until the hero is at its place and takes it back ("Take your horse from the
  stable"), a `ride` act that pays any storage owed there first. A powered ride that ran dry stays at its wayside spot.
- **Waiting:** it counts for nothing while the party is inside, and rejoins by itself when the party moves on from its
  place by an edge it can take (section 5), asking no money. Overnight in a settlement it owes storage as a parked
  ride does.
- **Aboard a line**, a ride is with the party for the turn of the ride; every ride turn ends (arrival, night stop, event,
  hold) with the party's rides with the party where the hero is. So no ride is stored "aboard".
- **Rides that cannot come aboard** are parked at the boarding stop before the line leaves (section 10).
- **Hired rides** keep their place too. A hire runs through a **campaign day** (`hired_until`, as now). A journey that
  would outlast it is asked first ("Hire it for 2 more days (2 copper)" / "Go without it"); extending is a `ride` act
  paid to the seller's holder. A hired ride never leaves in the middle of a journey. A hired ride parked away from its
  seller when its day ends goes back to its seller.

**The night ledger.** The world tick charges by day (`carrying.daily`, after hirelings' wages, as now), but a journey
can spend its nights in several places. So travel and passage write, on each ride row, where it spent each night of the
turn (`nights`: day → settlement or `road`). The tick reads the ledger for each day it charges, uses the ride's place at
the tick's start for any day without an entry, and clears the entries it has charged, with any for days before them
(a journey's first night, begun on a day already charged, was reckoned from the ride's place when that day was
charged). Nothing else charges feed or storage, so nothing is charged twice.

**Feed and storage, two charges.**

- **Feed** is an owned animal's, every day, wherever it is: paid for the day's night place, to the settlement's food
  holder, or to the road's sink (`upkeep_on_the_road`) for a night on the road, at a site or aboard. A hired animal's
  feed is in its hire, as now.
- **Storage** is the settlement's, for a ride kept overnight in a settlement, parked, waiting or with the party, by its
  `storage` kind (`stable`, `park`; `none` pays nothing): the settlement's fee (the world's, else the kit's), paid to
  the same food holder. There is none at a site or a wayside spot. Hired rides owe storage like owned ones.
- **Order.** In each day: hirelings' wages first (as now), then feed, ride by ride in row-id order, then storage in the
  same order; each is paid in full or not at all.
- **Unpaid feed** (new behaviour, Q-328): an owned animal whose day's feed is not paid gains an unfed day
  (`unfed_days`); its second unfed day in a row lets it go, said in a line ("Your horse, unfed two days, is gone."). A
  paid day sets the count back to 0. Today unpaid upkeep is waived; this changes that, and the golden names it.
- **Unpaid storage** never lets a ride go and never stops a journey: the amount is added to the row's `storage_owed`,
  owed to the settlement where it was incurred (`storage_owed` is a map, settlement → copper; a ride can owe in several
  towns). Each debt is paid, in full or not at all, first among that ride's charges at
  the next night the ride spends in that settlement, or when the hero takes it back from parking there (taking it back
  needs the purse to cover it; otherwise the card says how much is owed), or when it is sold there: the debt is paid
first from the proceeds, the purse paying what the proceeds do not, and a sale that the two together cannot cover is
refused with the amount owed. A
  ride with the party leaves town with its debt; nothing is refused for it. No coin moves until it is paid, so the book
  stays conserved. Storage owed is never counted as unfed. Running campaigns' legacy carriers now pay storage in town
  where today they pay only upkeep; the golden names that change. A debt **lapses**, no coin moving, when the ride is
  let go, sold elsewhere, or returned from hire.
- **In this version rides are never hurt, broken, killed or stolen** (Q-328). Theft by others and breakdowns are
  phase 3; the place each ride keeps is what they will need.

**Since the Vesper-9 playtest (2026-12-22):**

- **A building only passed through strands no ride.** The hero goes in by one door and out by the other on a longer
  way, and the ride is brought round (`travel._brought_round`). Going into a building to stay still leaves it at the
  door.
- **"Where is my bike?"** is answered by the status: each ride, where it stands, and a hire's last day. A hire that
  ends says where the ride was left.
- **Who mends one:** a repairer in this town, else one the hero knows of, with the whole price
  (`ride_acts.menders_told`, `price_to_mend`). The repairer, asked, names the same price.

## 10. Hired passage: services, trips and the ride

### Services (the timetable)

A scheduled line's `services` lists its departures:

| Field | Meaning |
|-------|---------|
| `direction` | `forward` (stops in order) or `back` |
| `departs` | the minute of the day it leaves its first stop that way |
| `every_days`, `first_day` | it runs on campaign days where `(day − first_day) mod every_days = 0`: 1 daily, 7 weekly |
| `calls` | for each stop, the published minutes after `departs` it arrives and leaves |

**Published times are the world's.** `calls`, when not authored, are computed once, at resolution (section 3), edge by
edge: each route of a leg takes `max(1, half_up(route_minutes × line pace, K))` of its **unpaced** minutes (its
**published edge time**, kept with the leg); a leg is the sum of its edges; each stop adds 10 minutes. The campaign's time pace and the
weather do not touch them, so a setting changed in play never moves a timetable or an open trip. Calls may pass
midnight and span days. A line that does not run at night travels only between 06:00 and 20:00 (`DAY_LINE_HOURS`,
first values): it is laid out to stop at a stop for the night (validated); computed calls push a leg that would end
after 20:00 to leave that stop at 06:00 the next morning, the published call then reading that time. A day line's leg
longer than the 14-hour window is refused by world validation. "The next morning's departure" from a night stop is
always that stop's published leaving call for the next day. A **service instance**
is one departure: line, direction, day, minute. World validation refuses two services of one line that would give the
same instance (the same direction and departure minute on a day both run).

**Actual times, edge by edge.** A leg's actual time is the sum of its edges' times, each by section 5's one formula
with the line's pace as `means_k`, `pace_setting_k` at `K` (lines ignore the time pace), and `ground_k` and `going_k`
for that edge's way and region at the minute the line sets out on that edge; each edge is rounded once, at least 1.
There is no second calculation for lines: a leg crossing a muddy region and a dry one is slowed on the muddy edge
only. The trip keeps the instance's `delay_minutes`: the sum over the edges travelled of (actual − published edge
time), plus the minutes of an event or a hold. A call's actual time is its published time plus the delay so far. Cards
for boarding show the published timetable; cards for an open trip show published plus the current delay.

### The trip

Boarding opens a trip in the `passage` section (at most one open):

| Field | Meaning |
|-------|---------|
| `trip_id` | `<line>|<direction>|<day>|<departs>|<boarding turn>`, stable for the whole trip |
| `instance` | the service instance the hero is on now (it changes when a day line goes on next morning, or a held trip moves to a later one) |
| `from`, `to` | the boarding stop and the destination stop |
| `at` | the stop, or the leg, route and share along it, where the trip is now |
| `status` | `riding` (only within a turn), `overnight` (a day line's night at a stop), `interrupted` (an event), `held` (a seasonal closure) |
| `delay_minutes` | the instance's delay so far |
| `next_departure` | the actual minute the trip next leaves from `at` |
| `heads`, `rides`, `berths` | the members and ride ids aboard, and who has a berth |
| `event` | decided at boarding: none, or its kind and position; once it has happened, the people it made; once over, `resolved_at` (below) |
| `paid`, `meals_paid` | the fare paid, and what the line's holder paid out of it for meals included (step 5) |
| `fare_minutes`, `fare_minutes_travelled` | the unpaced walking minutes the fare paid for, and those travelled so far: each edge's unpaced walking minutes are added when the line finishes that edge (a trip is held or given up only at a stop, so no part of an edge is ever counted) |

The play screen shows the trip as a ticket. The trip continues from what it stored, never from the boarding stop.

### Taking a line is one turn (Q-325, Q-326)

1. **The choice.** The card or the reading names the line and the destination stop, chosen before boarding. Code checks
   that the line serves both in the direction; that the party fits its `capacity`; for a night ride, who gets the
   `berths` (hero first, then the party's order; the rest sleep as at a camp); that goods fit `cargo` per person plus
   the cargo of rides aboard; that rides fit `ride_space`; and that the purse covers the fare. **Room is the line's
   capacity less the party**: no other passengers are simulated, so a service is never "full" of strangers. Rides that
   cannot come are parked at the stop (section 9), within the cargo rule of section 6, and the card says so ("Your
   horse stays at the Ashford stable: the coach takes no horses.").
2. **The departure.** The next service instance from this stop in this direction. Boarding is allowed at or before its
   departure minute. If it leaves within `LONGEST_WAIT` (12 hours, `rules/waiting.py`), the wait is part of the turn,
   asked first when over an hour. If not, boarding is refused with the date ("The convoy leaves in 4 days, on the
   12th."); waiting for it is ordinary waiting.
3. **The fare**, reckoned once over the whole journey and rounded once, half up, at least 1:
   `fare × (journey's walking minutes ÷ 60) × (heads + ride_fare_k × total size of rides aboard)`. The walking minutes
   are the sum of its legs' **unpaced** route minutes (`travel_time`, night-inclusive; for an unwalkable leg, its line
   time at ×1.0). It is paid at boarding to the line's holder; the trip opens; the event is decided (below) and stored.
4. **The ride**, stepped as section 7 says: the wait, each leg, each stop's dwell, nights aboard (asleep while moving).
   **Customs** are checked for every border crossed between the boarding stop and where the turn ends, leg by leg, at
   the leg's minute (`laws.hero_customs`), as on foot.
5. **Needs aboard.** Meals from the pack as on foot; where the fare includes `meals`, the line serves them at the body's
   meal times with the same effect as an inn's meal service, and the cost (each meal at the world's meal) is paid in
   coin by the line's holder to the home settlement's food holder at boarding, and kept as the trip's `meals_paid`.
6. **A night stop.** A day line reaching its night stop ends the turn there: the trip is `overnight` and its
   `next_departure` is the next morning's. The card "Sleep at the inn and go on with the coach" is one turn: the hero
   lodges, waking at the departure, and boards. The room is the hero's if they hold one there; otherwise the card is
   offered only where the stop has a room offer the purse covers, and choosing it **rents the room through the trade
   rule's room offer** (a purchase, as renting is now), then sleeps. Travel does not write the rest itself: it calls
   the `rest` rule's room and night (as `walk` calls `rest.night` for camps), with the wake minute set to the
   departure. Where no room is held or can be rented, the card is "Sleep by the stop and go on": the `rest` rule's camp
   (allowed where rooms are for rent), the same wake. The hero may do
   anything else at the stop meanwhile.
7. **The event**, if one was decided and is a hold-up, happens at its stored position: the trip is `interrupted` there
   and the turn ends; the event is resolved once (below); "Rejoin the coach" goes on from that position with the same
   instance, its delay counted. (The fellow passenger interrupts nothing; below.)
8. **Seasonal closures on the way, only ever at a stop.** When the line is about to leave a stop, its next leg is
   checked as a whole: every edge of it with `road_open`, at the minute the line would reach that edge. If any is
   closed by season, the line does not leave: the trip is `held` at that stop, the turn ends there, the trip and its
   fare kept. A leg under way is always finished, so a line never stops between its stops, and a place it only passes
   is never where a trip waits. When the leg opens, "Go on" boards the first instance through that stop, the same
   trip. **Weather never holds or cancels a line** (weather Q-271): storms only slow the legs whose way going
   applies to.
9. **The arrival** is as on foot: who is there, quests, a first visit's experience.

**Stops passed are passed.** A ride does not stop at places on its way for quests or wayside rolls; it stops where the
trip ends. A place on the way is reached by choosing it as the destination before boarding.

**A cab** (`on_demand`) needs no timetable: it comes in `called_minutes` (still, `awake`), goes by the quickest way on
its way within `range` hops (its pace, the campaign's time pace not applied), and carries no event. Its trip opens and
closes in the same turn; its fare is reckoned the same way. A place past its range gets no card, and a refusal says how
far it does go on the way there ("Black Rain Station is further than the autocab goes; on the way there it goes as far
as the Null Chapel.": `passage_ride._cab_way`, 2026-12-22).

### The trip's life (the `passage` tick)

A `passage` rule runs **in the world tick**, after the turn's resolution, while a trip is open (a tick owner,
`TICK_OWNERS`). It closes the trip when the clock the tick reaches has passed its time. Separately, every `travel` trip
act (`go_on`, `rejoin`) first checks the trip against the turn's clock and refuses a stale one ("The coach left at
8:00."), closing it in that turn's changes. One rule decides staleness, called from both places. Its outcomes:

| Trip | Closes when | Refund | The party's rides |
|------|-------------|--------|-------------------|
| `overnight` | the clock is past `next_departure` and the hero has not boarded | none: passage is bought again | with the party, as they are |
| `interrupted` | the clock is past the event's `resolved_at` + 30 minutes without "Rejoin", or the hero leaves the spot (a hold-up is only ever on a walkable leg, so the spot can always be walked from) | none | with the party, as they are |
| `held` | the hero gives it up, or leaves the stop by any other means | the unused share of what the line kept: `half_up((paid − meals_paid) × (fare_minutes − fare_minutes_travelled) ÷ fare_minutes)`, at least 0 | with the party, as they are |
| any | the hero is defeated (the setback may move the hero), or boards another line | none | with the party, as they are |
| any | the trip reaches `to` | — | with the party at `to` |

Since every ride turn ends with the party's rides with the party, a closed trip never strands a ride. A closed trip is
gone: the ticket leaves the play screen, and no card offers "Go on" or "Rejoin" for it again; going on is a new
boarding and a new fare.

**The refund is always there.** A `line:` holder is inert (section 15): it receives fares and pays only that trip's
meals and its refund. The hero has at most one open trip, so the holder always holds `paid − meals_paid` of it and
never needs to reserve funds; the refund never exceeds that, and a test pins that it is never capped. Meals cost more
than the fare only on a badly authored line: world validation refuses a line whose meals for its longest journey cost
more than that journey's fare for one person.

### One event at most, by the ride's length

Decided once at boarding. Only two kinds can happen: **hostile** (a hold-up) and **traveller** (a fellow passenger).
**A hold-up happens only on a walkable leg** (a `road` or `track` route), so the party can always walk on from where
it stopped. The decision, in thousandths (`K`):

1. **The hostile chance** `p_h`: the wayside hostile chance (`wayside.BASE_CHANCE`, at the campaign's encounter
   settings) for each started 4 hours of the ride's moving time on **eligible edges** (walkable edges in a region
   whose deck holds a usable hostile card), capped at three times; × (1 − `guards`), × the danger weight of the most
   dangerous region those edges cross, × the wayside's laden weighting (a hero carrying goods of worth is a target),
   as on foot. It is 0 when there is no eligible edge (a ferry, a sea voyage, a train, a flight, or no band in the
   regions crossed).
2. **The traveller chance** `p_t`: the wayside traveller chance for each started 4 hours of the ride's **whole**
   moving time, capped at three times; 0 when the destination region's deck has no traveller card.
3. **One roll for one event.** If `p_h + p_t` exceeds `K`, both are scaled down in proportion so they sum to `K`.
   One seeded roll `u` in `[0, K)`, `passage|<trip_id>|kind`: `u < p_h` is a hold-up, `u < p_h + p_t` a fellow
   passenger, else nothing. There is never a second chance on the same trip.
4. **Where**, for a hold-up only: a separate roll, `passage|<trip_id>|position`, picks an eligible edge and the share
   along it, weighted by moving minutes, so where it happens never changes whether it does; the band is drawn from
   that edge's region's deck.

A long coach or caravan ride is more exposed to a hold-up than a short one; any ride's length raises its chance of a
fellow passenger; a short maglev ride has almost no event. Once resolved, it never happens again on that trip.

The first version adds what the rules need for these two, and nothing else (Q-337):

- **A hold-up** is a new wayside shape, `holdup`, owned by `wayside`. The band is drawn from the chosen edge's region's
  deck as a hostile card is now (step 4 above; an edge whose deck has none is never chosen). The line's guards are made as people only when the
  hold-up happens, `max(1, half_up(guards × 4))` of them, the way wayside strangers are; they are kept on the trip's
  event record and are never `kept` by the wayside's rule, so they leave the world when the hold-up's encounter ends
  (`wayside.end`, when the hero rejoins or leaves the spot). Unlike `hostile`, a hold-up **opens no fight at once**: it
  stands as an encounter with three choices, planned as wayside choices are now (`mechanic="wayside"`, the choice as
  `reason`):
  - `pay`: the band's toll (`toll_for`, Q-90), in coin, at most the purse;
  - `stand_aside`: the guards win on a seeded roll (`passage|<trip_id>|aside`) at the line's `guards` share; if they
    lose, the band takes the toll in coin, `min(toll_for, purse)`; goods are never taken in this version;
  - `help`: opens a fight with the guards as `allies`, as a joined skirmish does now; the fight's turns are then the
    `fight` mechanic's, as for any fight.

  Rejoining the coach or walking away **before choosing** is standing aside, with the same seeded roll, as leaving a
  skirmish unjoined is now (`wayside.settle`).

  **When a hold-up is over, and who says so.** The `wayside` rule owns the end of every encounter, and so of a
  hold-up: one function of it ends a hold-up and, with the changes that end any encounter (`wayside.end`), emits
  `TripEventResolved` (trip id, `resolved_at`), which writes the `passage` section (in `CHANGE_WRITES`). It is reached
  two ways, both already wayside's: `wayside.settle`, the turn consequence that ends an encounter once its choice is
  made, its fight is over or the hero has left its place; and `wayside.passed`, which a `travel` act calls first when
  it moves the hero on, so a "Rejoin" before choosing settles the hold-up as stood aside before the coach goes on.
  `resolved_at` is the minute the encounter ended: the turn's clock plus the minutes gone when it ended (for `help`,
  the end of the fight's last turn, so a long fight is not counted against the 30 minutes). Nothing else writes it;
  the `passage` tick only reads it.
- **A fellow passenger** interrupts nothing. They are met **on arrival at the destination stop**: a wayside traveller
  from the destination region's deck (**none if the deck has none**), made as a campaign person when the hero arrives,
  with the encounter's place there, getting off with the hero. Their encounter is opened before the arrival's
  `wayside.due`, which therefore rolls nothing there (one encounter a place). They stay or leave as any wayside
  traveller does (the wayside's `kept` rule).

## 11. Reading the player, cards and the map

- **The travel reading gets a `by` slot:** `walk`, a ride (by name or role: "ride", "drive", "take the car"), or a line
  (by name or role: "take the ferry", "the night train", "call a cab"). Code matches the player's words to the
  campaign's rides and lines by name and role; the reading's guess at a role is not trusted. Unsaid: the party's default
  means (section 6). **Passage is never bought unasked** (Q-331): a typed "go to Harrowgate" walks or rides, and the
  cards offer the line beside it. An intent prompt version, and the intent gate on a travel-modes set (section 19).
- **Cards:** the choices of section 1. Own means show the formula's estimate (section 5); lines show their timetable
  (section 10). A refused means says why (a track, a water route, a seasonal closure, no fuel, too little coin, no room
  for the horse, goods that will not fit if a ride is left).
- **One action for typed and map travel.** The structured travel action gains a **means**: `walk`; `own`, with an
  optional `ride_id` naming the ride the hero operates ("Ride your horse" and "Drive your car" are two cards, two
  actions; absent, the fastest, section 6); or a line with its destination stop. Map travel (`rpg_map_routes._map_travel_turn`) sends the means the
  player chose from the same cards; typed travel's reading becomes the same action. One travel rule resolves both; the
  map has no travel of its own. Its supplies check (409 `travel_supplies_confirm`) counts the means' own time, meals and
  fuel.
- **On the map,** lines are drawn on the world and region maps in SVG (`rpg-maps-svg-only` decision): water and air lines
  dashed, rail as rail. Parked rides show at their place.

**Since the Vesper-9 playtest (2026-12-22):**

- "Where is X?", "how far?" and "how do I get to X?" tell the time by the party's means and the first place on the
  way, and no time passes (`travel.way_told`).
- A town or district by name is its nearest place; "my room" or "home" is the hero's own.

## 12. Acts and their owners

| Act | Mechanic (owner) | Action fields (`PlannedAction`) | Change types | Sections written |
|-----|------------------|---------------------------------|--------------|------------------|
| Travel on foot or by own means | `travel` | `target_id`, `means` (`walk` / `own`), `ride_id` (optional, with `own`: the ride the hero operates) | as now, plus `RideMoved` (place), `RideFuelUsed`, `RideNightsNoted` | player, inventory |
| Board a line, go on, rejoin, call a cab | `travel` | `target_id`, `means` (`line`), `line_id`, `stop_id`, `trip_act` (`board` / `go_on` / `rejoin` / `call`) | `TripOpened`, `TripMoved`, `TripClosed`, `PurseChanged`, `RideMoved`, `RideNightsNoted` | passage, player, inventory, world economy |
| Give up a held trip | `travel` | `trip_act` (`give_up`) | `TripClosed`, `PurseChanged` (refund) | passage, world economy |
| Park, take back (paying storage owed) | `ride` (new) | `ride_id`, `ride_act` (`park` / `take`) | `RideMoved`, `PurseChanged` | inventory, world economy |
| Pour cans into a tank | `ride` | `ride_id`, `ride_act` (`fill`) | `ItemRemoved`, `RideFuelAdded` | inventory |
| Extend a hire | `ride` | `ride_id`, `ride_act` (`extend`), `days` | `RideHireExtended`, `PurseChanged` | inventory, world economy |
| Buy a ride, buy tank fuel (into a tank or as cans) | `trade` | the offer, and `ride_id` for a tank | as purchases now, plus `RideFuelAdded` | inventory, world economy |
| A trip's lapse | `passage` tick (`TICK_OWNERS`) | — | `TripClosed`, `PurseChanged` (a held trip's refund) | passage, world economy |
| Feed and storage | the world tick's carrying (`carrying.daily`, as now) | — | `PurseChanged`, `RideMarked` (`unfed_days`, `storage_owed`, nights cleared), `ItemRemoved` (an animal let go) | inventory, world economy |
| A hold-up's choices | `wayside` (its existing act family) | `reason` (`pay` / `stand_aside` / `help`), as wayside choices are now | as wayside acts now; `help` opens a fight (then the `fight` mechanic's) | as now |
| A hold-up's end | `wayside` (`settle`, its turn consequence in `CONSEQUENCE_OWNERS`; `passed`, called by a `travel` act) | — | as an encounter's end now, plus `TripEventResolved` | as now, plus passage |

`PlannedAction` gains `means`, `line_id`, `stop_id`, `trip_act`, `ride_id`, `ride_act` and `days`. `ride_id` means
one thing for both mechanics: the ride the act is about (the one the hero operates on a journey, or the one parked,
taken, filled or extended). Each new change type
goes into `CHANGE_WRITES` with its sections; each new mechanic into `PipelineMechanic` and `MECHANIC_OWNERS`; the
`passage` tick into `TICK_OWNERS`.

## 13. What the narrator is told

- The means, in the world's words, and the time: "You ride to Millbrook; the road takes 5 hours." "You take the
  Harrowgate coach from 8:00; it passes Ashford and reaches Harrowgate at 12:10." "The maglev takes you to the Spire in
  9 minutes."
- The wait, the fare, the fuel used, rides left at a door or parked, the night aboard, a hold, the event if any, the
  places passed (by name, without their people), customs, and the arrival as now.
- A ride's and a line's description is world text, untrusted in the prompt as all world text is.
- The narrator does not invent a ride, a fare or a conveyance the hero does not have; claims are checked by subject
  (Q-14).

## 14. State and the document version

One new document version, with its upgrade in `session/upgrades/`. The upgrade reads the world's bundle files the way
the law upgrade does (`session/upgrades/law.py`).

| What | Where | The upgrade |
|------|-------|-------------|
| The world's era, rides and storage fees, resolved | the world model, `travel` | the bundle's, or the era kit's, money turned into copper at the world's meal; plus the legacy `pack_animal` and `cart` (section 3) |
| A route's `ways`, `one_way`, `requires` | the world model's routes | from the bundle; none means `{road}` |
| Lines, legs and services, with computed calls | the world model, beside the routes | from the bundle |
| Tank fuel's name and supply | the world model's economy | from the bundle, or the kit |
| Sellers of rides and tank fuel offers | the world economy's markets | derived as markets are now (section 15) |
| Lines' holders | the book | opened through the mint (section 15) |
| A ride the hero has | a carrier row per ride: its ride id, `place` (`with_party`, `parked` or `waiting`, with a `location_id`), `fuel_units`, `fuel_minutes_used`, `unfed_days`, `storage_owed` (settlement → copper), `nights`, `hired_until` | today's pack animal and cart rows become `pack_animal` and `cart` rides, `with_party`; rows of quantity above 1 split into one row each |
| The ride counter | `next_ride_number`, beside the carrier rows | one past the rows the upgrade made |
| Wayside spot ids | everywhere in the document a place id is stored: the hero's `location_id`, people's `location_id`, visited places, presence, the hero's knowledge, encounters, parked rides | each mapped to the same spot on the first route between its places (the build lists every place-id field and the upgrade's test covers each) |
| The open trip | a new `passage` section of `simulation_state`, named in `sections.py` and `access.py` | empty |

**Stores outside the document** are not upgraded. Designed interiors and wayside grounds (`omnix_rpg_map_interior_designs`,
migrations 0215-0216, keyed by scope and place id, world-scope rows shared by every campaign of a world) and the other
stores keyed by place id are read with a **fallback**: a spot on the first route between its two places reads a row
stored under the old pair id when none is stored under its new id. New rows are written under the new id. No data
migration renames them, and a world's shared designs keep working for every campaign. The stores it covers:

- `omnix_rpg_map_interior_designs` (above);
- `omnix_rpg_map_definitions` (migration 0023; campaign rows from 0191), world and campaign rows alike: a wayside
  ground's drawn map id is `interior:generated:` + the spot's id, so the map id is translated too (a miss would only
  redraw);
- `omnix_rpg_campaign_map_instances` (migration 0023), keyed by `location_id` and `map_id`: both are translated
  together, so a hero at an old spot keeps that spot's map state;
- `omnix_rpg_map_observer_knowledge` and `omnix_rpg_map_observation_events` (migration 0028), which follow the instance
  found (they hang off its id), so what the hero had seen there is kept;
- `omnix_rpg_map_blueprint_revisions` (migration 0026), if the build finds it ever holds a wayside map.

Not keyed by place, and untouched: painted surfaces (`surface:{style}:{name}`), backdrops (by world or region map id),
image targets (people, creatures, item kinds), the spoken-audio cache (by text and voice). A persistence test covers the
fallback on each store it reads.

A ride row names its ride by id; its figures are read from the campaign's resolved definitions, not copied into the
row. New change types: `RideMoved`, `RideFuelUsed`, `RideFuelAdded`, `RideNightsNoted`, `RideMarked`,
`RideHireExtended`, `TripOpened`, `TripMoved`, `TripEventResolved`, `TripClosed` (section 12).

**The resolved definitions are the campaign's.** A ride's figures, a line's, the storage fees and the era are read
from what was resolved into the world model, the world's own overrides included, never from the engine's kit at
play time. A persistence test changes a kit's figure and the world's override after launch, saves and loads, and finds
the campaign's figures unchanged.

## 15. Money

- **Rides are offers with stock, not book goods,** as carriers are now: each settlement's sellers (`animals`,
  `vehicles:<settlement>`) are derived at launch and by the upgrade, stocked with the rides of their kind the world or
  kit gives that settlement; hire offers are made as carriers' are now (`HIRED`); coin goes to the seller's holder.
- **Tank fuel** is an offer at the fuel stall with its own stock, separate from the `fuel` staple: the household
  economy, its making, wages and starting cash do not change. Its stock comes from the supply policy, authored per
  settlement or region (else the kit's): `plenty` (stock 40 a day), `some` (10), `scarce` (2), `none` (no offer). Its
  price is a share of the world's meal by policy (`plenty` 0.3, `some` 0.5, `scarce` 1.5 meals a unit). Coin goes to the
  fuel stall's holder.
- **New holders open through the mint.** `vehicles:<settlement>` sellers and each line's holder, `line:<id>` (a new
  holder kind), are opened at launch and by the upgrade through `mint:`, so the book stays balanced. A vehicle seller
  opens with enough to buy back its dearest ride twice at the buy-back share; a line with ten fares of its longest
  journey. A `line:` holder is **inert**: it takes no part in market days (no making, wages or demand); it only receives
  fares and pays meals and refunds.
- **The animal seller's working figure** (`markets.py`, its `working` stock value) sums the seller's own ride offers
  instead of `CARRIERS`.
- **Fares** go to the line's holder. **Meals** included in a fare are paid by the line's holder to its home's food
  holder. **Refunds** come from the line's holder, which always holds them (section 10).
- **Feed and storage** go where the night is spent (section 9).
- **Hauling:** faster carriage shortens goods' time on the road; where the economy's spoiling reaches carried goods,
  speed sells. A caravan or a van is the trader's ride. The balance simulation's player learns to ride and take lines.

## 16. Latency and pacing: what this does and does not do

| Means | What it changes |
|-------|-----------------|
| Riding an animal | less game time on the road, fewer provisions |
| Driving a vehicle | the same, with fuel to pay |
| A coach or caravan | several roads in one turn, past places without stopping |
| A train, ship or airship | a large part of the map in one turn |

- **Own rides** reduce game time and travel costs. They do not raise `MOST_ROADS` and do not by themselves reduce travel
  turns.
- **Lines** reduce the number of travel turns.
- **Neither** reduces the seconds of one turn. The 12-14 s is the intent call, the narration of a journey and its
  arrival, and the arrival's local map: a separate engineering item, starting with a breakdown of a travel turn's time,
  which the stored measurements do not have. The cards' estimates for every means must not add to it (memoised search,
  section 5).

**Measured, in route autoplay on the three bundles, before and after, by means:** travel turns per 100 turns, turns from
the start to each region's first town, game hours on the road, and p50/p95 seconds per travel turn. The aim: fewer
travel turns where lines are taken, less road time where rides are, no slower turns.

## 17. Connections to other plans

- **Weather:** ground and going in an edge's time by way; seasonal closures through `road_open`; shelter aboard.
- **Economy:** tank fuel, rides at the sellers, fares and meals in the book, freight by caravan.
- **Guilds** (`guilds-and-fixers.md`): escort contracts, caravan work and carriage jobs on the board, once both are built.
- **Crime and law:** customs along a line; a wanted hero stopped boarding where the stop has a watch (later);
  contraband in a line's cargo; permits for controlled routes (phase 3); stolen rides, using the place every ride keeps.
- **People:** travellers met at journey's end, drivers and boatmen as the world's people in later work.

## 18. Building it: what each existing part must account for

| Part | What the build must do |
|------|------------------------|
| `world/travel_graph.py` | change the builder: route id, ways, minutes, `one_way`, flags and `closed_in` passed through, parallel routes kept |
| the spot grammar (`world/map_wayside.py` today; `foundation/core/wayside_spots` after the weather merge) | route-qualified spot ids; `wayside_place` by route id; a spot's region from its route's `region_id` (the weather lane's "nearer end's region" then reads the route) |
| the weather lane's `road_open` | the one open-check, with ways and `requires` |
| `session/turn/travel.py` | the order of reductions, arrivals, encounters, needs and customs; spans for every minute; the edge formula; the elapsed-time search with its labels; the assignment, the named ride, rides waiting at doors; going on after running dry; `_leg` and `_first_road` from a route-qualified spot; the clock as turn start plus minutes gone |
| `rules/survival.py` | an activity and shelter per body in `elapse`, `members_lived` and `provisions` |
| `rules/economy/carrying.py` | rides' rows, places and `rides_with_party`; pace from the assignment instead of `slows_k`; the night ledger in `daily`; feed, storage and unfed days |
| `rules/economy/markets.py`, `trade.py` | resolved ride definitions instead of `CARRIERS`; one row per ride bought; sellers by kind; tank fuel offers by supply |
| `rules/player/player_progression_state.py` | `genre_kind` derived from the one genre table, its results unchanged |
| `rules/wayside.py` | the `holdup` shape; guards outside `kept`; a hold-up's end emitting `TripEventResolved` from `settle` and `passed`; a passenger met at a destination stop |
| `session/turn/resolution.py`, `body.py`, `run.py` | keep `stepped`: a journey or ride reports every span it stepped |
| `session/turn/planning.py` | the new `PlannedAction` fields; the `ride` mechanic |
| `rpg_map_routes.py` | send the chosen means in the structured action; no map-only travel |
| `foundation/state/sections.py`, `access.py`, `changes.py`, `reducer.py` | the `passage` section; the new change types |
| `src/tests/unit/rpg/test_mechanic_owners.py` | `MECHANIC_OWNERS`, `TICK_OWNERS`, `CHANGE_WRITES` entries |

## 19. Gates and balance bands

Phase 1 lands in four steps, each with its own gate; phase 2 after them.

**1a. The graph and the search.**
- Published bundles' walking journeys keep their ways, or each changed way is named; the synthetic graph shows the
  quickest way beats the fewest roads; a way with a little less marching that forces one more camp loses to one that
  arrives sooner; equal arrivals break ties in the stated order; parallel routes are both offered; flags reach the
  edges; route-qualified spots (old ids mapped by the upgrade); `road_open` the one check.

**1b. Rides as rows, their definitions and places.**
- One row per ride (old rows split); legacy rides keep today's figures in copper; kit rides priced from the world's
  meal; eras decided in order, `genre_kind`'s results unchanged; sellers by kind; parked rides count for nothing and are
  taken back where they are; save and load keep every ride's place and marks; an engine kit change does not reach a
  running campaign.

**1c. The party's means.**
- Every member has an assignment; the named ride is the one the hero operates, typed and map alike; the intersection
  of ways; the comparison with walking; a ride left only by choice (a vehicle no one is free to drive is asked first);
  goods must fit; rides wait at buildings' and sites' doors, are not counted while the party is inside, and rejoin
  without asking for money; per-member activity and shelter (walking, riding a mount and riding behind its rider at
  `road`, driving and passengers in a wagon, vehicle or line at `awake`); the means in one structured action, typed
  and map alike; the intent gate.

**1d. Fuel, feed and storage.**
- Fuel the same for the same operated minutes, the partial unit surviving save and load; tank fuel into a tank never
  also in the pack; supply `none` means no offer, and household fuel unchanged (the coin bands pass); the night ledger
  charges each night once and to the right place; unpaid feed lets an animal go after two days; unpaid storage never
  lets a ride go; a sale pays a storage debt first or is refused; ride numbers never repeat across buying, selling and
  buying again; hire extension asked first; running dry goes on in the same turn by the new assignment, within
  `MOST_ROADS`, walking when no ride is left; an empty tank is `fuel_units` 0 with `fuel_minutes_used` 0 after a save
  and load.

**Phase 2 (hired passage).**
- Daily and weekly services, both directions, across midnight and several days; computed calls unaffected by the time
  pace; capacity, berths, cargo and ride-space limits; fares reckoned once and rounded once; boarding at or before the
  departure minute; customs along the line; a missed morning departure loses the trip and its ticket; an interrupted
  trip lapses 30 minutes after `resolved_at`, a long fight not counted; `TripEventResolved` only from the wayside's end
  of a hold-up; a held trip refunds the unused share of `paid − meals_paid` by `fare_minutes_travelled`, after a save
  and load, never capped; a lost or abandoned trip does not; a leg crossing two regions is slowed edge by edge, and its
  delay is the edges' sum; a seasonal closure anywhere on the next leg holds the trip at the stop before it, never
  between stops; trips resume from their stored position; events never repeat; the kind roll's three outcomes at
  their proportions, scaled when the chances sum past one; guards leave when the hold-up ends; hold-ups only on
  eligible edges; an empty deck means no hold-up; the passenger met at the destination; sleeping aboard while moving;
  the trip survives save and load.

**Throughout.**
- **Rules:** the RPG Python suites; the playthrough suite with the scenarios below; the published-world golden, every
  diff explained.
- **World validation:** every ride and line inside its role's bands; every `water`, `rail` and `air` route used by a
  line; each line's legs continuous, in its direction (`one_way`), and each edge allowing one of its ways; every day
  line laid out to stop for the night; `berths` no more than `capacity`; no two services giving the same instance; a
  line's meals for its longest journey costing no more than that journey's fare for one; each era's kit passes the
  same checks; the resolved definitions survive a kit change (section 14).
- **Intent gate:** a travel-modes set across eras (walk, ride, drive, a named line, a line by role, a cab, "not the
  coach", "I don't want to ride"), Haiku low. Target: means read right wherever named; no passage bought unasked.
- **Narration:** a ride's claims pass the claims check; rides are named in the world's words, not another era's (no
  "horse" in Vesper-9).
- **Balance bands (first values), in each era's kit:** the cheapest `mount` pays for itself in rations, rooms, feed and
  storage within 20 days of road; a `coach` between two towns a day's walk apart costs between one and two days'
  rations plus a night's room; a `fuel` ride's fuel for a day's road costs no more than a day's rations where supply is
  `plenty`; the balance simulation's player buys a ride by day 10 and takes at least one line in 200 turns, and the coin
  bands still pass. The simulation runs once with each era's kit on the same map.
- **Latency:** the cards' estimates add no measurable time to a turn (memoised).

## 20. Scenarios (playthrough)

Graph, search and rides:

1. Walking on the new graph: published journeys keep their ways and times, or each change is named.
2. The synthetic graph: three short edges beat two long ones.
3. Two routes between the same places: the ferry and the road are both offered; a stop on the ferry's water route keeps
   its route.
4. Mud on the short road makes the long road quicker: the search and the card agree, and the journey takes the long road.
5. A road closed by season since the last place: the journey routes around it, as the weather lane does now.
6. Buy two horses: two rows; one is parked at the stable, the other ridden.
7. Ride a road; the time is the formula's and the card said so.
8. A pack animal led by a mounted companion goes at its `led_pace`; a handcart (no led pace) at its own pace.
9. The hero drives, one companion rides the spare horse, one walks: the party goes at walking pace, only where the
   walker and the car can both go.
10. A track ahead: the card offers to leave the car; leaving it would leave 30 bulk of goods that will not fit, so it
    asks to sell or drop them first.
11. The party rides into town and goes into the inn: the horses wait in the square without asking, and come along when
    the party rides on.
12. Fuel: the same operated minutes, split one, two and three ways, use the same units; the partial minutes survive a
    save and load.
13. Running dry: asked first; going on, the bike is parked at its wayside spot mid-road, and in the same turn the
    assignment is made again in section 6's order without the bike (the hero on the horse, a companion in its seat,
    the rest on foot), and the party goes on at walking pace; with no ride left, the party walks on; coming back to the
    bike later, it is there.
14. Tank fuel into the tank: not in the pack; a `none` settlement has no tank fuel; household fuel prices unchanged.
15. A journey with nights on the road and one in town: feed to the road's sink and the town's food holder, storage only
    in town, each night once.
16. Two unpaid days of feed let a horse go; a paid day between them keeps it. Storage unpaid: the car is kept, and taking
    it back pays what is owed.
17. A hired horse and a two-day journey: asked to extend first.
18. A noir world with "1940s" in its setting is `modern`; Vesper-9's `genre_kind` is still `future`.

Hired passage:

19. Take a coach: wait, pay, ride, arrive, in one turn; customs at the border it crosses; Ashford, with an open quest,
    was offered as a destination before boarding.
20. A day coach stops at its night stop; "Sleep at the inn and go on with the coach" wakes at the departure and boards,
    the same trip. A hero who stays in town past the departure loses the trip at their next turn.
21. A night ship: asleep in a berth while it sails (room rest); the third companion, with no berth, sleeps as at a camp;
    the horse comes aboard within ride space; on a maglev the e-bike is parked at the stop.
22. A storm slows the ferry (going) and not the maglev; no line is held by weather.
23. A river frozen by season: the boat is held at the stop before it; given up, the unused share is refunded.
24. A hold-up on a coach: pay, stand aside, or help the guards as allies; "Rejoin the coach" goes on from where it was
    stopped; no second event; the guards are gone once the hold-up ends. With an empty hostile deck, no hold-up; on a
    sea voyage, no hold-up at all.
25. A fellow passenger gets off with the hero at the destination and is there to talk to.
26. An interrupted trip the hero walks away from lapses.
27. A weekly convoy: boarding five days early is refused with the date.
28. A cab in a `future` world: called, comes in 15 minutes, flies where its range reaches.
29. The ride's minutes are stepped once: the body step after a ride lives no minute twice.
30. World validation refuses a water route with no line, a line whose legs break or run against a one-way route, and a
    figure outside its band.
31. Map travel sends the chosen means; it resolves exactly as the typed choice does.
32. A hero with a horse, a motorbike and a car: "Take the horse to Millbrook" and the "Ride your horse" card both
    send the horse's `ride_id`; the car, with no one free to drive it, is asked about first.
33. A way with slightly less marching but one more camp loses to the way that arrives sooner; the card's time is the
    arrival.
34. A coach leg over a muddy region and a dry one: only the muddy edge is slower, and the delay is the sum.
35. A held coach given up after a save and load: the refund is the unused share of what the line kept, by the minutes
    travelled.
36. A hold-up the hero helps to fight for several turns: the 30 minutes to rejoin start when the fight ends.

## 21. Out of scope

- The hero's own boat, flier or train: `water`, `rail` and `air` are lines only.
- Flying mounts (a griffon, a dragon): they would need the hero's own `air` way.
- Currents, tides and wind beyond weather's going.
- Weather closing roads or holding lines (weather Q-271).
- Camp encounters on journeys.
- Other passengers simulated on a line.
- Mounted and vehicle combat; chases.
- Breeding, training or naming rides beyond their row's name.
- Goods left with a parked ride (a stash).
- Portals and teleporting (`portal_gate`).
- Line events beyond the hold-up and the fellow passenger.
- A travel turn's seconds (section 16): their own item.

## 22. Phases

**Before 1a:** the weather lane merged to main (1a builds on its `road_open`, ground and going, and replaces its
road-minutes calculation in `_leg`), and the owner's answers to the questions 1a settles: Q-329 (unsaid is a road)
and Q-332 (the soonest arrival). The rest are needed by the step that builds them.

1. **Routes and own rides**, in four steps with the gates of section 19: **1a** the graph, the edge formula, `road_open`
   and the search, landed with walking alone; **1b** rides as rows, eras and kits resolved into the campaign, legacy
   rides, sellers, places, the version and its upgrade; **1c** the party's assignment, the ways' intersection, doors,
   per-member activity and shelter, the means in one action, cards and intent; **1d** fuel, tank fuel and supply, the
   night ledger, feed, storage, hire extension. The three bundles get their era and rides in 1b.
2. **Hired passage.** Lines, legs, services and computed calls; validation; the `passage` section, trips and their tick;
   capacities, berths and fares; the ride turn and its spans; night stops; seasonal holds; customs along the line; cabs;
   the hold-up and the fellow passenger; lines' holders through the mint; lines on the map; authored lines in the three
   bundles.
3. **The World Forge, permits and welfare.** The Forge generates a route's physical way first, then what may use it: its
   signature gains `way` and `required_access` beside `access_mode` (`controlled_vehicle` on a `road` that `requires` a
   permit, never an ordinary walking road; `foot_route` as `road` or `track` by its own `way`; `public_transit` as a line
   on the route's way; `water_crossing` → `water`; `rail_corridor` → `rail`; `portal_gate` stays out). The Forge picks
   the world's era and rides. Permits and restricted access; vehicle breakdowns; theft of rides and their recovery,
   using the place each ride keeps.

### Phase 3 in detail (built on the recommendations of Q-338 to Q-342)

- **The Forge's way and access.** A place's `travel_route_signature` (how the roads to it are travelled) may carry
  `way` (`road`, `track`, `water`, `rail`, `air`) and `required_access` (`none` or `permit`) beside `access_mode`;
  both optional, so older forged worlds and the model's profiles stay valid. When given they must agree with
  `access_mode`: `foot_route` is `road` or `track`; `water_crossing` is `water`; `rail_corridor` is `rail`;
  `controlled_vehicle` is a `road` with a `permit`, and only it takes a permit; `public_transit` any way;
  `portal_gate` none (it stays out: a road as today). The deterministic profile writes them from `access_mode`.
  Publication gives each route to a place its `ways` and, for a permit, `requires: ["permit:<region>"]`, the region
  of the place it leads to. Every route that is not walkable, and every `public_transit` route, gets a line in the
  canon's `travel.lines`: the era's role for its way (water a `boat`, rail `rail`, air `air`, a road `coach`, else
  the first of the era's roles that takes the way), both ends its stops, a daily service each way, its figures at the
  middle of its role's bands; the world's `travel.era` is the era decided from its genre. Release validation then
  holds forged lines to the same checks as authored ones.
- **Permits** (Q-338). A route's `requires` names an access. The world may author each in `travel.permits`
  (`id`, `name`, `description`, `price` in meals ×1000, `sold_in`: a settlement); one it does not author is a
  "Travel permit" at two meals, sold in the settlement nearest the routes that need it among those the hero can reach
  from the world's start without any permit (an authored `sold_in` beyond every gate is moved there as well), so no
  permit is sold only behind the road it opens (reachable by the roads open at the start, each the way it runs; a world
  with no settlement reachable so falls back to the nearest settlement, a known limit). A permit is
  an item with a `permit` field, offered by the permit office of `sold_in` (a derived seller, `permits:<settlement>`,
  opened like the ride sellers with enough to buy one of each back; as built, in place of an authored seller whose
  role reads as an official), bought as any item, kept and never used up. A route that needs a permit the hero lacks is
  refused with its name and where it is sold. A line's passengers need none: the line holds its own.
- **Breakdowns** (Q-339). A `wagon` or `vehicle` ride may break down while it is operated: its definition's
  `breakdown` (per mille for ten operated hours; kit wagons 10, vehicles 20, animals 0; band 0 to 200), rolled for
  each road of the journey (`breakdown|<item>|<turn>|<road>`) for the minutes it is operated on it, and where on the
  road by a second roll.
  A broken ride is left at that wayside spot as one run dry is, marked `broken`, and the party goes on by the
  assignment made again without it, in the same turn, the rides still operated checked again (dry and breakdown) for
  the rest of the road. It cannot be operated or taken along until repaired.
  **Repair** is a `ride` act (`repair`) where a repairer works (a provider of the settlement whose services or offers
  include `repair`): a tenth of the ride's price, and, for a ride elsewhere, its recovery at a meal for each walking
  hour (begun) between; an hour's work, and the ride is then parked here, whole (outdoors: the settlement's own place
  when the hero asks from a room). A hired ride breaks and is mended the same way, at the same fee. A ride both broken
  and stolen is refused until it is found: taking it back where it was taken clears the theft and leaves it parked,
  still broken, for a repairer there.
- **Theft** (Q-340). Each night, in the night ledger's order, an owned ride left neither with the party (now, or that
  night by its ledger entry: a ride left on the way is noted only for the camps before it was left; nor beside the
  party's own camp, off a settlement: the hero's place at the tick, for every night of its span, as the ledger's
  fallback is) nor in paid
  storage may be stolen: 50 per mille a night on the road (a wayside spot, a site), 10 in a settlement with its
  storage unpaid or none, never in paid storage or with a hireling's watch (a hired ride is never stolen: it goes
  back; as built no hireling stays behind with a ride, so the watch does not arise). The roll is `ride_theft|<item>|<day>`. A stolen ride's place becomes a settlement of the same region (else
  the world's), never the one it was left in while there is another, picked by a second roll, marked `stolen`; the hero is told it is gone and which way it went. Taking
  it back there costs nothing and clears the mark; no storage is owed for its nights as stolen.
- **What stays out** (Q-341): breakdowns of lines (a line's delays are weather's); an animal hurt or killed on the
  road; theft from the party's own camp; the watch searching for a stolen ride (the crime lane's stolen goods may
  read the mark later).

## 23. Review rounds

**Owner's forwarded review, round 1 (2026-12-11): taken in the second draft.** Kept: one travel system, five eras,
role-based rules, world names, own rides apart from hired passage. Changed: capacity split into cargo, size and seats;
the edge keeps its route; a deterministic shortest-time search; trips with stable ids and the event decided at
boarding; services each way with `every_days`; time stepped once and in order; `led_pace` banded; cabs as an on-demand
service; bands for upkeep, prices and fares; unpaid feed as new behaviour; upkeep where the night is spent; hire
extended before a journey; the party member by member; choice cards; latency by means; era by explicit era, then
period, then genre; events by the ride's length; `access_mode` mapped to a route, not a ride.

**Owner's forwarded review, round 2 (2026-12-11): architecture approved in principle; taken in the third draft.**
Movement and body activity as two properties of a span; fuel counted by minutes with the partial unit kept; every ride
with a place; operator and passengers; the intersection of ways; line capacity, berths, ride fares and a holder;
fares reckoned once; refunds for a failed service; one segment-time function with weather; a synthetic graph for the
golden; trips held and resumed from their stored position; a missed morning departure loses the trip; published and
actual times; fuel scarcity as supply; storage apart from feed; the Forge's `way` and `required_access`; event keys
apart; guards bounded; the builder's flags and parallel routes; map travel's means; cab range in hops; ordered legs;
the resolved kit kept; a hire is a campaign day; quest stops chosen before boarding; the phase gates.

**Owner's forwarded review, round 3 (2026-12-11): architecture approved; taken in the seventh draft.** The sixth
draft judged a credible implementation specification; scope frozen ("resist adding further systems"), no further
agent rounds. Corrections taken, none adding a system:

- The hero's ride by name: `ride_id` on the travel action, the same for typed and map travel; a vehicle no one is left
  to drive asked first (sections 6, 11, 12).
- Line times edge by edge through section 5's one formula, delays summed; seasonal closures met only at a stop, the
  next leg checked whole before leaving it (section 10).
- The search minimises the projected arrival, camps included, with labels of minute and awake minutes; what it leaves
  out said (section 5).
- `fare_minutes_travelled` and `meals_paid` kept on the trip; the refund from them, never capped (section 10).
- A hold-up's end owned by the wayside, `TripEventResolved` with `resolved_at` at the fight's end (sections 10, 12).
- Running dry goes on in the same turn by a new assignment and span, within `MOST_ROADS` (section 8).
- A passenger behind a mount's rider at `road` (section 7); seats the same field for every role (section 3).
- Smaller: the track rule's intent (section 3); one roll for one event, chances scaled when they sum past one, the
  place on a separate roll (section 10); a closed trip's ticket gone (section 10); `berths` within `capacity`,
  unique instances, meals within the fare (sections 3, 10, 19); a ride counter that only rises (section 9); a sale
  paying storage first (section 9); the empty tank's count (section 8); the resolved definitions pinned by a
  persistence test (section 14); rides waiting at a door as their own place, rejoining without paying (sections 5, 9).

## 24. Agent code review

**Round 1 (2026-12-11): NOT SATISFIED; taken in the fourth draft.** Found against the code and the weather plan:

- Weather holds contradicted the weather plan's settled Q-271: lines are now held only by seasonal closures through
  `road_open`; a per-way table of ground and going; shelter aboard and in closed rides (sections 5, 7, 10).
- Rides were rows with quantities: one row per ride, the upgrade splitting old rows, one accessor (section 9).
- Wayside spots were named by their places, not their route: route-qualified ids, mapped by the upgrade (section 5).
- The trip's life was undefined: the `passage` tick and its table; rides never stored aboard; "sleep and go on" wakes at
  the departure; boarding at or before it (section 10).
- The hold-up was not an existing encounter: a new `holdup` shape with its choices and keys; an empty deck means none;
  guards outside `kept` (section 10).
- The fellow passenger would have left at the event's spot: met on arrival instead; strangers are temporary (sections 0,
  10).
- Journey camps roll no encounters (sections 0, 7, 16).
- The clock does not move during a journey: every reader at the turn's clock plus the minutes gone (sections 0, 7).
- Feed and storage by night had no channel to the tick: the night ledger, the order of charges, hired rides' feed, unfed
  days by day (section 9).
- A full service had no source: room is capacity less the party; berths by order (section 10).
- Timetables moved with the time pace: calls computed unpaced at resolution; delay defined; cards by kind (section 10).
- Edge-time arithmetic: one integer formula rounded once; marching after pacing; the track rule never faster than the
  road; fuel as a function of operated minutes (sections 3, 5, 8).
- One activity for every body, and a circular assignment: per-body activity in `survival`; assignment, then search, then
  the comparison with walking (sections 6, 18).
- Acts had no owners or fields: the table of section 12.
- Rides would enter buildings and rooms: they wait at the door (section 5).
- Money: holders opened through the mint; refunds capped; meals as coin; rides as offers; bands in meals (sections 3,
  15).
- A fuel supply policy would change household economies: tank fuel is its own offer (sections 8, 15).
- Customs along a line (section 10).
- The upgrade's legacy rides and bundle reading (sections 3, 14).
- A second genre classifier: one table, `genre_kind` derived from it (section 4).
- Minor: `RATES` has five activities; "the animals graze" means waived; the section 1 example matches the bands; names
  apart (`capacity`, the line's `home` holder, `held` only for trips); re-planning at each place kept; memoised search;
  event kinds, laden weighting and guard rounding; fares on unpaced night-inclusive minutes, refunds rounded; `road_open`
  the one check; phase 1 split into four steps.

**Round 2 (2026-12-11): NOT SATISFIED; the three blocking findings of round 1 fixed; taken in the fifth draft.**

- A hold-up on a water, rail or air leg would strand the party: hold-ups only on walkable legs (section 10).
- The `passage` rule had two timings: it runs in the world tick, and the trip acts refuse a stale trip through the same
  staleness rule (section 10).
- Storage owed on a ride with the party: carried as owed to its settlement, paid first at its next night there, at
  take-back or at sale; never stops a journey; the legacy carriers' new storage charge named in the golden (section 9).
- Typed travel when walking is quicker: asked first only when the assignment has no way; otherwise it goes, and the
  walking choice is offered as a card (section 6).
- Minor: waiting at a door as the one exception to "never left silently", and rides left where the party did not pass
  (section 5); ground and going as two factors over K⁴, the formula replacing the weather lane's in `_leg`, footing in
  a mixed party (section 5); the hold-up opens no fight at once, its choices as `reason` with `stand_aside`, guards
  leaving when the hold-up ends (sections 10, 12); the spot grammar's home after the weather merge, every stored spot id
  mapped, a spot's region from its route (sections 14, 18); day lines' hours, lodging through `rest` with a camp
  fallback (section 10); `line:` holders inert, a vehicle seller's opening cash, the animal seller's working figure
  (section 15); legacy rides' full figures, legacy sellers kept, one hire of each kind, carts driven at `awake`
  (sections 3, 9); `genre_kind`'s words kept (section 4); no passenger when the deck is empty, and before `wayside.due`
  (section 10).

**Round 3 (2026-12-11): NOT SATISFIED; the 13 round-2 findings fixed or nearly; taken in this draft.**

- Designed wayside grounds live in PostgreSQL, not the document: stores outside the document are read with a fallback
  to the old pair id, new rows written under the new id, no data migration (section 14).
- Minor: `storage_owed` a map by settlement, debts lapsing when a ride is let go, sold elsewhere or returned
  (sections 9, 14); line legs' actual time by `ground_k` and `going_k` (section 10); the event's length reworded
  (section 10); rejoining or leaving a hold-up before choosing is standing aside (section 10); companions' footing from
  lent gear, named in the golden (section 5); a night stop's morning departure as its published call, over-long day
  legs refused, the room rented through the trade rule's offer (section 10).

**Round 4 (2026-12-11): SATISFIED.** All of round 3 fixed; nothing regressed. One minor point taken in this draft: the
fallback's list of stores outside the document named (map definitions with their map ids, map instances by place and
map id, observer knowledge and events, blueprint revisions to confirm), and painted surfaces dropped from it, since
they are not keyed by place (section 14).

## 25. Owner questions

Each has Claude's recommendation; none is decided. The owner's forwarded reviews agreed with every recommendation, with
the qualifications now in the plan.

- **Q-324. Scope.** The hero's own rides on land and hired lines on every way now; the hero's own boats and fliers
  later? *Recommend: yes.*
- **Q-325. Departures.** Scheduled lines run on services (daily, weekly or every few days, each way), the wait part of
  the boarding turn up to 12 hours; cabs come when called? *Recommend: yes.*
- **Q-326. A ride is one turn.** No getting off between stops; a trip kept across a night stop, a seasonal hold or a
  hold-up; at most one event, decided at boarding; a missed morning departure loses the trip? *Recommend: yes.*
- **Q-327. The party's means.** Each companion takes a seat, operates a spare ride of the hero's, or walks; the party
  goes only where every member can, at the slowest's pace; the hero pays every fare, feed, fuel and storage?
  *Recommend: yes.*
- **Q-328. Rides' welfare in this version.** Never hurt, broken, killed or stolen; an animal let go after two unfed days
  (new behaviour: today unpaid upkeep is waived); unpaid storage kept as owed, never losing the ride; a vehicle without
  fuel waits where it stopped? *Recommend: yes,* with theft by others and breakdowns in phase 3.
- **Q-329. Worlds that say nothing about routes.** Every route is a road, and no lines? *Recommend: yes.*
- **Q-330. A night aboard.** A berth is a night in a room (fatigue eased 60); without one, a camp (40)?
  *Recommend: yes.*
- **Q-331. The means chosen unasked.** The hero rides or drives the fastest ride they have, unless told to walk or
  which ride to take; passage
  is never bought unasked, only offered beside it? *Recommend: yes.*
- **Q-332. The quickest way, not the fewest roads.** A deterministic search for the soonest arrival, camps and weather
  included, for every member's means? *Recommend: yes.* A changed way on a published bundle is named in the commit, not avoided.
- **Q-333. World types as eras.** Five eras with engine kits; a world's era from its explicit era, then its period, then
  its genre (one classifier with `genre_kind`), then `pre_industrial`; a world may rename, add or remove rides inside
  the bands? *Recommend: yes.* Shared with the guilds plan's genre kit (Q-314) if both are built: one era list.
- **Q-334. Fuel.** Powered rides burn tank fuel by the minute operated, sold at the fuel stall as its own offer where the
  supply policy allows, apart from the household fuel; animals eat by the day whether they travel or not?
  *Recommend: yes.*
- **Q-335. Bounded figures.** A world sets a ride's and a line's figures only inside its role's bands, money in the
  world's meals? *Recommend: yes.*
- **Q-336. How tiring each means is.** Walking and riding a mount (as its rider or behind them) use the body's `road`
  rates; driving, sitting in a wagon, a vehicle or a line use `awake` rates; sleeping aboard is `asleep` while the line moves; inside a closed ride or line the weather's
  wet and cold do not reach the body? *Recommend: yes.*
- **Q-337. Line events in the first version.** A new `holdup` wayside shape (pay, stand aside on a seeded roll at the
  guards' share, or help the guards as allies), the guards made only when it happens and gone when it ends, only on
  walkable legs, no hold-up when the region has no band; and a fellow passenger met at the destination; at most one of
  the two, on one roll; nothing else? *Recommend: yes.*
- **Q-338. Permits.** A route's `requires` names a permit, the world's own or a "Travel permit" at two meals sold in the
  nearest settlement at an end of the route; an item, bought from an official-seeming seller there, kept, never used
  up; lines' passengers need none? *Recommend: yes.*
- **Q-339. Breakdowns.** Wagons (10 per mille for ten operated hours) and vehicles (20) break down; one roll a
  journey; the broken ride is left where it broke and the party goes on; a repairer mends it for a tenth of its price,
  fetching it from elsewhere at a meal per walking hour? *Recommend: yes.*
- **Q-340. Theft.** A ride left on the road (50 per mille a night) or in a settlement without paid storage (10) may be
  stolen and taken to a settlement of the region, the hero told which way; taken back there for nothing? *Recommend:
  yes.*
- **Q-341. Phase 3's limits.** No line breakdowns, no hurt or killed animals, no theft from the camp, no watch search?
  *Recommend: yes.*
- **Q-342. The Forge's routes.** A forged place's signature may name its `way` and `required_access`; publication
  gives its routes ways and a regional permit, and a line to each route no one can walk and each `public_transit`
  one? *Recommend: yes.*
