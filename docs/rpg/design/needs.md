# Needs: hunger, thirst and fatigue over time, and going without (built 2026-12-07)

Owner decisions: roadmap §7 Q-76 (needs rise with time; journeys eat from the pack; foraging; asked before a journey
the pack will not last), Q-78 (what going without does; Settings; food quality), Q-79 (calories, no body weight),
Q-80 (fatigue past critical: a penalty and a forced sleep), Q-81 (a new game starts at Mild), Q-82 (plenty of food
and water to buy). Before this, needs rose by a
fixed step per turn, so a three-day journey cost what a short walk did, and warning (60) and critical (85) were labels
only. Every number is a tunable default. The plan was reviewed by agents in seven rounds (2026-12-07) and built the
same day (campaign document v25); "As built" below records where the build differs from the plan's text.

## As built

- Time is kept in minutes, not hours: the survival section's `deprived` and `recovering` (minutes per need) and
  `awake_minutes`, written together by one change, `BodyClocked` (the plan's `DeprivationChanged`).
- `elapse(simulation, *, now, minutes, activity, turn_key, segment, stop_at, in_fight)` returns `Elapsed(changes,
  minutes, stopped, died)`; activities `awake`, `road`, `asleep`, `resting`, `none`.
- The body step is `session/turn/body.py` (`spans`, `body_step`, `body_said`), called by `run.py` after the
  resolution and before `world_tick`. `Resolution.needs` stays the turn's activity; a turn that stepped its own time
  (travel, a named wait, a rest) sets `Resolution.stepped` and the body step passes it by.
- A place's ground is one mapping under the world model place's `land` (`kind`, `site`, `size`, `setting`,
  `terrain`, `settlement`), from `world/map_atlas.place_fields`; rules read it with `rules/survival.land_of`.
- The provisions stall is `rules/economy/staples.py` (`stall:<settlement>`, service kind `staples`, offers with
  `staple: true`), named "Provisions stall" in every world: the art-style label is not built.
- A pool's `base_max` and `factor` are written by the reducer the first time something presses on the pool; until
  then a pool reads `base_max = max`, factor 100, so `new_game` and the published launch write neither. Growth keeps
  them in step once they exist.
- A turn's `Resolution.stepped` is the minutes at the start of its time whose effect on the body the turn already
  stepped itself; the body step runs only the rest (a fight met on arrival, and a lost one's hours unconscious).
- The waterskin is item `item:waterskin`, its water `survival.waterskin`; the reducer keeps the draughts within what
  the skins carried hold.
- The effective attribute (stats − worn + effects) is read by the rules that use an attribute in play: checks and
  the fight's modifier. Trade, equipment, inventions and tactical read equipment numbers, not attributes; the
  augment capacity reads `stats`, as spending does. The play screen shows the body on the survival card: worn points
  as a "Weakened: …" warning, the effects with their time left, the waterskin and the fatigue penalty.
- The provisions stall's counter drink is "A hot drink" (water is free in town).
- A journey's later roads start at the turn's start clock plus the minutes its earlier roads took (`_leg`'s
  `gone`). Time away (activity `none`) only ends effects: no need rises and no counter moves, and it brings no forced
  sleep. A forced sleep also follows a turn that stepped all its own time; a death in it is the setback.
- The health drain falls in proportion to the time left, a fraction on a seeded chance its size, so health reaches 0
  about the span's end whether the time comes in hours or in a turn's minutes. Its last point goes only at the span's
  end, so a living hero never stands at 0 health. With going without's effects off, `stages()` reads 0 for every
  need (and a need below critical always reads 0), but its counters are zeroed only at the next `elapse`.
- A night slept through keeps the body changes its drain check worked out (`stepped` is the night); a named wait
  steps only the minutes it lived, and the body step lives the turn's rounding past them.
- The v25 upgrade derives the ground from the world model's roads as the map graph reads them (a road with no id
  given `route:<from>:<to>`, open, both ways; a road with no end or a repeated id left out), and writes no ground if
  the atlas still refuses the world. The waterskin's water is full only when a skin is carried. Every pool gets
  `base_max` and `factor` written (unlike a new game, which leaves them to the reducer).
- Stocking up is offered (the card, and the map's 409 `shortfall`) only when the purse buys at least one of what
  the road lacks; otherwise the choices are going on or staying. A journey's trial walks copy the campaign once a
  road (`walk` reduces in place; `provisions` leaves the world model out of its trial), so a shortfall's search
  stays cheap. The stock-up trade raises no need, as a trade; a journey's minutes past the road (a fight met on
  arrival) are awake. A provision reading without its kind asks which; foraging for water with a full skin is
  refused before the search. The map's confirmed resend gets a new submission id from the server (no
  `client_action_id` is sent); map travel answers with where the journey left the hero.
- The balance simulation's player eats food by its calories for the coin (the stall's rations), fills its waterskin
  where water is free, answers a journey asked first (buys what the road needs, else goes on), carries a full pack of
  spoils to a buyer, and counts a turn past critical in hunger or thirst. The tests' scripted reader reads fill,
  boil and forage lines as the provision family.
- **Since version 85 whole days can pass in one line** (`rules/days/`, [after-hollowmere-plan.md](after-hollowmere-plan.md),
  section 2). A day is begun only when there is food and drink for it: what hunger and thirst will rise by until midnight is
  reckoned for everyone who eats from the pack, with the heat and their illnesses, against the pack, free water and what
  may be bought here.
- Not built: made sellers' food kinds (the population prompt's `sells` kind, Q-29 below), a look's line naming the
  stall, and the narrator's body claims checked by subject (the narrator is told the body's words). Each is open in
  `docs/rpg/current-state.md`.

## What the player experiences

The Hunger, Thirst and Fatigue bars fill with the time that passes: a morning in town moves them a little, a day on
the road a lot. Food is sized in calories and drink in millilitres ("Travel ration, 2,500 kcal"); what the hero needs
in a day comes from what they do: about 2,500 kcal and 2.5 litres in town, 3,000 kcal and 3 litres on the road. On a
journey the hero eats and drinks from their pack on their own, fills their waterskin where the road passes water and
camps at night ("On the road you ate 3 rations, drank from your waterskin and filled it at Millbrook's well; you
camped twice."). Before a journey the pack will not last, the game says what would happen and asks. A hero out of
supplies away from any seller can forage for food or water, fill their waterskin at a river or well, and boil foul
water clean.

Past critical, going without wears the body down as in life. Without food the hero grows weaker over weeks (Strength
and Constitution first, then the rest), tires faster, stops healing, and in the last third loses health, dying at
about day 30; without water the same within about three days. Eating and drinking stop it at once, and the lost
points come back over days of eating well. Dying of hunger or thirst is a setback, as losing a fight is: the hero is
found and taken in (final only in a hardcore campaign). An exhausted hero does worse at everything and, at the end,
falls asleep where they are. A good or fine meal leaves the hero "Well fed" for some hours, above their usual best;
spoiled food and foul water may make them sick. Settings → Needs tunes all of it; a new game starts at Mild.

## Rules (deterministic; seeded rolls named by purpose)

### One owner for time passing on the body

`rules/survival.elapse(simulation, *, now, minutes, activity, turn_key, segment, stop_at)` is the one pure function
that turns a stretch of game time into the body's changes: each need's rise, the going-without counters, worn points
and their recovery, health drained, effects expired, the hours awake. `now` is passed in (the trial state's clock is
not moved by `TimeAdvanced`; only `WorldTicked` moves it). With `stop_at` it stops at the first crossing named
(below) and returns the minute.

Who calls it:
- **The body step**, a new step inside `run_planned_turn` (`session/turn/run.py`, after the resolution is reduced
  and before `world_tick`, in the same stage), runs for every turn that takes minutes. `Resolution.needs` (one
  profile) becomes `spans`: the turn's minutes by activity, so a lost fight is its minutes awake and then
  `DEFEAT_HOURS` asleep. A span of activity `none` (trade, use, give, clarify) raises no needs but expires effects.
  `run_world_tick_turn` (time away, the offline catch-up) calls it with `none` too. `world_tick` raises no needs any
  more (`_needs` and `SURVIVAL_TICK_RATE_PROFILES` retire).
- **Travel, wait and sleep** step time themselves (below): they call `elapse` per segment, emit its changes in their
  resolution and pass no spans, so the body step adds nothing for them.
- **A death in the body step:** the turn's outcome becomes the setback (below); what was said before it stands
  (a talk turn's speech is kept) and the setback is told. The extra minutes (to the death minute's end, then the
  setback's hours) get their own `TimeAdvanced` ticks and are passed to `world_tick`, which moves the clock, the
  people and the pressures over all of them. During a fight, death waits: the counter is held a minute short of the
  span until the fight ends, as the forced sleep waits.

### Needs rise by the hour (Q-76, Q-79)

Rates are in hundredths a game hour; a fraction left over becomes a whole one on a seeded chance its size (purpose
`needs.<need>|<turn>:<segment>`), a new function beside `settings.scaled`, which is left as it is. The per-need
setting (Off, Slow, Normal, Fast) multiplies the rates; Off never rises.

| Per hour | Hunger | Thirst | Fatigue |
|---|---|---|---|
| Awake (look, talk, a check, a search, wait, forage, a fight's minutes) | 2.1 | 4.25 | 2.5 |
| On the road (a march) | 2.6 | 5.5 | 2.6 |
| Asleep (a night's sleep, a camp, the hours unconscious after a lost fight) | 1.05 | 2.1 | eased by rest, as today |
| Resting awake (`rest` "while") | 2.1 | 4.25 | eased by rest, as today |

- Calories (Q-79): one hunger point is 60 kcal and one thirst point 30 ml. Items are sized in kcal or ml (authored,
  shown on the item); no body weight. A town day (16 hours awake, 8 asleep): hunger +42 (2,500 kcal), thirst +85
  (2.5 l), fatigue +40 then −60 in a room. A road day (16 marching, 8 in camp): hunger +50 (3,000 kcal), thirst +105
  (3.2 l), fatigue +42 then −40 in camp.
- From 0 without food hunger turns critical after 40 hours awake; without water thirst after 20.
- Default sizes: a snack 300 kcal, a meal 800, a feast 1,500, a day's ration 2,500; a cup 250 ml, a draught 750 ml. A
  waterskin holds 3.75 l (5 draughts, 125 points: more than a road day). `items.RELIEF` becomes the item's size.

### Journeys (Q-76)

- A road's time is door to door with its nights (`travel._road_minutes`, at the time pace, as settings make it).
- The stepping loop lives in `session/turn/travel.py`, as `_journey` already reduces between legs: one schedule
  across the whole journey. A road's marching hours are its hours less 8 for each whole day in them (a road under a
  day is all march; a 3-day road from dawn is 64 hours: three marches, two camps, arriving on the third evening).
  Carrying the hero's time awake (`awake_minutes`, kept by `elapse`, 0 after a night), the loop marches in stops of at
  most 4 hours and camps 8 hours when the hero has been awake 16 hours and more than 4 marching hours remain;
  otherwise it pushes on (a hero 16 hours awake on a 10-minute road walks it). Arrival is never a camp. State is
  reduced between stops; `elapse`, the eating rule and `rest.night` are pure helpers it calls with `now`, and each
  later road's `_leg` is given the stepped `now` (who is present at arrival is read at the arrival's time).
- A camp is a night: `rules/rest.night(simulation, *, now)` (a slice of `rest()`'s camp branch: fatigue −40, a quarter
  of missing health, pools back, the full-rest conditions) for the state as it stands, without minutes or
  `RestTaken`. `RestTaken`, the setback's waking place, is written only for a rest at a place.
- **Since version 84 everyone eats by one rule** (`rules/meals/`, [after-hollowmere-plan.md](after-hollowmere-plan.md),
  section 3): with **Eat and drink by yourself** on, a hero in a town is kept below 45 too, from the stall (a plain meal, or
  its coarse ration for a purse that wouldn't pay a week of plain meals, Q-1156) or the pack; whoever is hungriest eats
  first; stolen food and what a creed forbids are left; coin owed within the week (`rules/dues.py`) is never spent. The
  marks below are the road's, and what is left with the setting off.
- Eating (`rules/survival.provisions`): before each stop (at most 4 hours, so a stop raises thirst at most 22), the
  hero eats and drinks from the pack only as much as keeps each need's projected value at the stop's end below
  warning, as far as the pack allows: lowest quality first that is
  not spoiled, never a quest item, fine food last; the waterskin before cups. Passing a place that fills freely
  (below), the waterskin is filled.
- Asking first: before the journey, the loop projects it with the pack as it is. If the projection takes a need to
  critical, to the health drain or to death, the turn is refused once with what would happen ("Your water will run
  out on the second day; you would not live to reach Ashford."), with a confirmation:
  - typed travel: `Resolution` gains `choices`, which `_offered` deals for any mechanic (today only `clarify`); the
    card's action carries `confirm_supplies: true`, which `card_act.card` reads into a new `PlannedAction.confirmed`
    (the reason is overwritten with `"card"` today, so it cannot ride there);
  - map travel: refused with 409 `travel_supplies_confirm`; the map action request model and the edge's action dict
    (`rpg_map_routes.py`) gain `confirm_supplies`, and the play screen sends it with a new `client_action_id`.
  The intent model never confirms. A confirmed journey goes as projected, death included.
- Unasked, a journey's later roads stop at the place before a road whose projection reaches a new stage (critical,
  wear starting, the other attributes starting, health drain, death); the first road of a turn always goes (asked
  first when it must be).
- Map travel builds its own turn (`run.py` ~583-593: it calls `met_on_the_road` itself and passes `needs="travel"`):
  it goes through the same loop, spans and road-death rule as typed travel.
- A journey never kills (Q-85, owner 2026-12-08): where the body can go no further, the hero stops partway along the
  road and stands at `world/map_wayside.wayside_id(from, to, along)` (`along` the share of the road's march walked,
  so going on or back from the spot takes the rest of that march; a stop in the first fortieth from a place is at
  that place, one in the last at the spot short of the end). The walk's `elapse` runs with `stop_at="road"`: a need
  going without stops it at the minute health would start to drain (so no health is lost), and one already draining
  (the player went on) `survival.ROAD_SPARE` short of death, a night's time to forage where the hero stops. The
  forced sleep after a journey, or anywhere at a spot, stops at the same edges (`stop_at="spent"`: at the minute
  health would start to drain it does not sleep). The stop is `TravelResolution.stopped` with the spot as its
  `destination`: the
  `LocationChanged` (named "The road between A and B") and an empty `PresenceChanged`, no arrival, no quests, no
  road encounter (`met_on_the_road` is skipped); a camp cut short gives its share of the night. A journey asked first
  says the hero "would have to stop on the road" (naming the need that stops it). From the spot the hero travels to
  either end of its road or on through one (the end with fewer roads on, the nearer at a tie). A hero at the margin
  goes not a step further ("You can go no further as you are: you need water first."): they die only if the night's
  time passes without food or water where they stand (a setback, final in hardcore). The map keeps a spot as the
  hero's place when one of its roads (with an id) joins the two ends. At the spot the land is
  open country for foraging (the world map's land there is not read by the rules); the map draws its own ground
  (maps.md, "Wayside grounds").

### Waiting and sleeping

Wait and sleep step time the same way, with `stop_at`. A wait stops at a stage crossing ("You stop waiting: you are
parched."): critical, wear starting, the other attributes starting, health drain starting, death; not at each worn
point. A sleep stops only when the health drain would begin (not when it already has) or at death; a night cut short
gives its fatigue relief and health share in proportion to the hours slept, without a full rest's effects.
A line read as both a wait and a sleep ("I sleep until morning") is a sleep. A sleep may run to an hour the player
names, 16 hours at most.

**Since the Vesper-9 playtest (2026-12-22):**

- **Where to sleep** is answered by who lets a bed here, at other hours too. With no keeper awake or no coin, the
  refusal says the hero can sleep rough, and "I sleep rough until six" does.
- **Nights on a journey over several roads** are told as on one road: how many, and what was eaten and drunk from the
  pack.

### Foraging, filling and boiling (Q-76)

One new turn, `provision` (a `PipelineMechanic` owned by `rules/survival.py`, its own intent family and slot
`provision: forage_food | forage_water | fill | boil`; the intent prompt changes and the intent gates run):

- **Forage**, 90 minutes, a seeded Wisdom check (purpose `forage.<food|water>|<turn>`) on the checks' difficulty
  scale (checks.md). A place can be searched twice a day for food and twice for water, found or not; then it is
  searched out until the next day. The first row of the table that matches decides, in the table's order.

  | Place | Water | Food |
  |---|---|---|
  | a place with a `settlement` (a town, a building in it, or a venue of a city's district) | its well: fill freely (clean) | refused: food is bought here |
  | inside a building with no settlement | refused | refused |
  | site: lake, port | fill freely (clean; a port's fresh water) | fair (fish) |
  | site: ruin, cave, dungeon, mine | hard, foul | very hard |
  | site: grove, forest | fair (clean) | fair |
  | site: landmark, tower, camp, shrine, pass | by setting, then terrain | by setting, then terrain |
  | setting river, lake | fill freely (clean) | fair (fish) |
  | setting forest, hills, plain; terrain forest, temperate | fair (a stream, clean) | fair |
  | setting swamp; terrain swamp | easy, foul | fair |
  | setting coast; terrain coast | hard (rain or a spring, clean; the sea is salt) | fair (shore) |
  | setting mountain; terrain mountain, tundra | fair (snowmelt, clean) | hard |
  | setting desert; terrain desert, volcanic | very hard (clean) | very hard |
  | terrain urban (outside a town) | hard, foul | very hard |

  Success yields `foraged_food` (plain, a meal) or water into the waterskin (a cup without one). A failure still costs
  the time.
- **Fill**: where water fills freely, 10 minutes, no roll; anywhere in a settlement, inside its buildings too (the
  well is the settlement's, as the stall is). A hero who is thirsty (60 or more) drinks their fill as well, as many
  draughts as it takes; with no waterskin, drinking is all it is.
- **Boil**: 30 minutes anywhere outside a fight (the hero makes a fire): the waterskin's water becomes clean.
- What the table reads: the world model's places carry `kind`, `site`, `size`, `setting`, `terrain` and
  `settlement`, copied at launch from the world's adopted atlas (read in genesis, where `map_atlas_source` reads it for the
  maps) or else from the atlas derived from the lore. The upgrade, which reads only the document, derives them with a
  new public function in `world/map_atlas` that runs `derive_atlas` on a graph built from the document's world model
  (deterministic; session sits above world in `layers.toml`), given the campaign's genre from `setup_payload` (without
  it every world reads as a village and no district is found). Rules read the world model, never the atlas.

**Since the Vesper-9 playtest (2026-12-22):**

- "I drink my fill" where water is free slakes thirst whole, with or without a waterskin. Where there is none, the
  game says so instead of telling a drink.

### Going without (Q-78)

- Counters in game minutes, raised by `elapse` only (never by offline time): `deprived` per need while its bar is
  critical; `recovering` per need while its bar is below warning. Between warning and critical neither moves.
  Eating that brings the bar below critical stops `deprived`; 24 recovering hours set it to 0.
- The span from critical to death: the setting's days less the time to critical from 0 awake: food 30 × 24 − 40 =
  680 hours, water 3 × 24 − 20 = 52 hours. Lowering the days while deprived never kills at once: the counter is held
  below the new span's health-drain stage.
- Stages by share of the span (default days in brackets, from the last meal or drink):

  | Share | Food | Water |
  |---|---|---|
  | 0 | no healing by rest or by the hours; fatigue rises 1.5 times; sleep eases half | the same |
  | 0 | | Strength and Constitution −1, then −1 every 0.25 (13 h) |
  | 0.1 (day 4.5) | Strength and Constitution −1, then −1 every 0.18 (5 days) | |
  | 0.3 (day 10) | the other four −1, then −1 every 0.36 (10 days) | |
  | 0.5 (day 2) | | the other four −1, then −1 every 0.25 |
  | 0.5 to 1 | | health drains evenly to 0 from what it is |
  | 0.67 to 1 (day 21 to 30) | health drains evenly to 0 from what it is | |

  Health reaching 0 by the drain is the death at the span's end. Potions and a healer's services still heal.
- Mild and Harsh scale the intervals between worn points (Mild twice as long, Harsh two thirds) and the fatigue rise
  (Mild 1.25 times, Harsh 1.75); a worn point is always one point. The span is the days setting's alone.
- Worn points live in the survival section (`worn`, per attribute), never in `stats`. One accessor gives the
  effective attribute (stats − worn + effects, never below 1), read by every rule that reads an attribute for play:
  `checks.py`, `fight.py` (`_modifier`), trade, equipment, inventions, services, tactical, action execution and the
  narrator's context pack. Spending points and ability requirements read `stats`.
- Effective maximums are stored: each pool keeps `base_max` (what growth gives), `factor` (hundredths, 100 when
  nothing presses) and `max` (what play uses). A new change, `MaximumsChanged`, written by `rules/survival` whenever
  worn Constitution or an effect changes, carries each pool's factor: (100 − 5 a worn Constitution point) × (1 +
  effects). The reducer, which cannot import rules, does the arithmetic: it sets `max = max(1, round(base_max ×
  factor / 100))` on `MaximumsChanged`, adds growth's gains and losses (`LevelReached`, `PointsSpent`,
  `PointsRefunded` through `_grow_pools`/`_shrink_pools`) to `base_max` and recomputes `max` the same way, brings a
  pool above its `max` down, and writes the mirrors (`max_hp`, `state.player.resources`) with it. The other writers
  of a pool's maximum give `base_max` too: `new_game`, `published_launch._resources_from_kit`, the hero-record
  upgrade; a pool without one reads `base_max = max`, factor 100. Fight participants copy `max_hp` at a fight's start
  and re-sync, as today. So every reader of `max`, the reducer's caps included, stays as it is.
- Recovery: each 24 recovering hours of a need brings back one worn point of each attribute that need wore.

### Fatigue past critical (Q-80)

From critical, a penalty to every check and attack: −2 at Normal, −1 Mild, −3 Harsh (read by the checks' and the
fight's modifier through the same accessor). At 100 the hero falls asleep where they are at the end of the turn
(after a fight, never in it): the body step adds a camp night (`rest.night`, a sleep's needs), told ("You can go no
further and sleep where you stand."). Off: neither. Fatigue has no going-without counter.

### Dying of hunger or thirst: the setback (Q-1, Q-78)

- One setback rule, `rules/combat/stakes.setback(simulation, *, now, reason, turn_key)`, returns a record (the hero's
  health after, who is Battered, the coin and item lost, where they wake, who is present there at `now` plus the
  setback's hours) and the changes that are not the fight's to write (the move, the presence, the loss). `fight._defeat`
  applies health and conditions through its combat bookkeeping as today (`fight.py` writes them into the combat dicts
  and diffs them out later) and takes the rest from the record; the body step and the journey turn the record into
  `HpChanged` and `ConditionsChanged` themselves. Item loss stays seeded by the defeat count: starving records
  `DefeatRecorded` with its reason (`defeated`, `starved`, `parched`).
- After a lost fight the hours unconscious raise needs at the asleep rate. After starving, the setback's hours
  raise none and `NeedsSet` (new, absolute) leaves hunger and thirst at most 50, the counters at 0. Worn points stay
  and recover.
- In a hardcore campaign, `CampaignEnded(reason="starved" | "parched")`.

### Settings → Needs (Q-78, Q-81)

| Setting | Choices | What it does |
|---|---|---|
| Effects of going without | Off (labels only), **Mild** (the New Game default, Q-81), Normal, Harsh | Off: the counters are set to 0 and do not run; no worn points, health drain, death, fatigue penalty or forced sleep; worn points already taken recover |
| Days to die without food | 15, **30**, 45, Never | the span; Never: no health drain or death; the stages run on the 30-day span, at most 5 worn points an attribute |
| Days to die without water | 2, **3**, 5, Never | the same on the 3-day span |

The New Game presets: Story and Normal start at Mild, Harsh at Harsh. A setting's amount stays an integer: Never is
0, with "harder" running toward fewer days. A hardcore campaign refuses Off and Never outright (a check of its own,
not only "easier"). The per-need Off wins: that need never rises, so it never goes without.

### Getting food and water: plenty of it (Q-82)

Going without should come from going where there is nothing, never from a town that will not sell. Supply is code's,
not the population fold's (a fold is a model proposal that may never run: population off, no model, a failed town).

- **Every town has a provisions stall.** At launch (genesis, for each town and each city district of the atlas) and in
  the upgrade, each such unit gets an unnamed provider of its own, the provisions stall (id `stall:<unit>`, labelled
  by the world's art style: "provisions stall" for a village world, "vending kiosk" for a cyber one; generic words,
  AL021). The units are population's (`population_unit.unit_at`): a town, or a city district, a region of venues.
  Each place of the world model carries `settlement`, the id of the unit it belongs to (a building its town's, a
  venue its district's, none outside), computed as if hidden places were shown, so a place found later has its own; a
  place added in play (an invention, a site's room) takes its host's or its site's fields, and a place with none of
  the six fields reads as its region's terrain; the stall stands at the unit's anchor (the town, or the district's
  place with the most sellers, then the most people, and it stays where it once stood) and is "here" for every place of its settlement, inside buildings too. It is the first provider that is not a
  person: a provider flag `always_present` makes `trade._providers_here` (and `scene.py`'s check of what is here) keep
  it whoever else is present and wherever in its settlement the hero stands (today a provider counts only at its exact
  location), and a look
  in the settlement mentions it ("A provisions stall is open."). It sells only: its offers are of a new service kind, `staples`, sold by the count as `shop_goods` are, and its
  `service_kinds` never include `shop_goods`, which is what makes a provider buy (`trade.py` `sell`), so it is no pawn
  shop. When the world's own seller here sells the same thing, `buy` takes theirs first; the stall is last. It sells the staples: a day's ration, a snack, a waterskin, and a meal and a drink
  eaten there (the drink is ale, tea or the like, a cup: not water), plus a hearty meal (good). The world's own
  sellers keep their offers beside it; authored ration offers stay as written.
- **Water is free in town.** Every town and district has its well (Foraging: fill freely), so water is not sold;
  "fill my waterskin" in a town is the free fill. A journey fills the skin at the place it starts from and at every
  place on the way that fills freely.
- **Staples never run out.** A staple offer (`staple: true`, only on the stall's code-made offers) is never refused
  for stock: `buy` does not cap a staple's count at what is left, `StockTaken` stops at 0, and the count drives the
  scarcity markup only (`trade.stock_left`, `SCARCE_SHARE`); at 0 it sells at the markup. A road pressure still
  raises the price. (An authored famine that empties them is out of scope.)
- **One price source.** `rules/economy/pricing.staple_price(world_model, kind)`: the median of the world's own meal
  offers that are not staples, else 6 copper (`population.py`'s default); computed once when the offer is made and
  stored on it. `population.price_for` leaves staple offers out of its median too, so made sellers' prices do not
  move. "The median meal" means this one price everywhere (quality thresholds included). A ration
  is two meals, a snack half (at least 1 copper), a waterskin ten, a drink a meal's half, a hearty meal three. At the
  default: a meal 6, a ration 12, a snack 3, a drink 3, a hearty meal 18, a waterskin 60 copper. A road day's food is
  about a ration and a snack. Checked against the economy balance's purse band: the balance simulation's player (`scripts/
  rpg_balance_sim.py`) learns to eat, drink, stock up and confirm journeys, and counts starving from critical (85).
- **Bought by the count.** Goods up to `MOST_AT_ONCE` (10) an offer a turn (asked for more, the line says so). Meals and drinks at the counter are one for
  each who is there: "three hot meals" feeds three of the hero and the companions with them, whoever is hungriest
  first, each paid for; one bought for a named companion is theirs; more than there are mouths is not served, and the
  line says so. A meal or a drink taken at the counter is
  eaten at once with its size and quality (trade's own `RELIEF` retires into sizes); a counter meal is plain unless
  its price is at least twice the median meal (good) or four times (fine). An unnamed "buy" with several sellers
  here lists what each sells (today it says no one sells that unless there is one). The stall's hearty meal is how a
  hero becomes Well fed in any world.
- **Stocking up for the road.** A new action, a trade carrying `for_journey: <target>` (built as a `PlannedAction`
  field that only `card_act.card` sets from the card, so the intent prompt and gates are untouched by it): session code (which
  can see the journey's projection; rules cannot import `session/turn/travel`) works out the shortfall in rations and
  waterskins and buys it in one turn from the staples here, several offers at once, at most 10 of each, as far as the
  purse goes; then it deals the journey's choices again (`Resolution.choices`). Typed travel shows it as the
  confirmation's first card ("Buy what the road needs: 3 rations, 36 copper"). Map travel's 409
  `travel_supplies_confirm` carries the shortfall and its price; the play screen offers "Buy and go" (it submits the
  `for_journey` action, then the travel) and "Go anyway".
- **Made sellers' food (Q-29).** The population package's `sells` rows gain a kind, food, drink or goods (a prompt
  change, its check and model gate). Food and drink rows get a size and plain quality and ease a need; goods folded
  before have no kind and stay without effect.

### Food and drink quality, and timed effects (Q-78)

- Quality: spoiled, poor, plain, good, fine; relief 0.5, 0.75, 1, 1.25, 1.5 times. Where it comes from: an authored
  item's own `quality` and size; else read once at launch (and by the upgrade) from the world's base value against
  its median food or drink price, kept on the world model's item (Prices and scarcity never change it); a town's
  population goods (`pop:` offers) are plain (Q-29), sized by the offer; an item made in play is plain, a meal.
- The waterskin is a game item. A new game's starter pack has one, full; the upgrade gives one, full; the provisions stall
  and general goods offer it. Drinking from it is `use_item` (a draught). Its water (`draughts`, `quality`: clean, or
  foul once foul water goes in) is kept in the survival section; capacity is 5 draughts a waterskin carried; if the
  last one is sold, dropped or lost, its water goes with it.
- Effects are kinds defined in code (`rules/survival.EFFECTS`), stored as `{kind, expires_at}` (game minutes) in the
  survival section; what a kind does (attribute and maximum modifiers, need-rate and healing multipliers) is code:
  - `well_fed` (good): +2 Constitution, +10% maximum stamina, 6 hours.
  - `well_fed_fine` (fine): +2 Strength, +2 Constitution, +20% maximum stamina and health, 8 hours.
  - `sick` (spoiled food 40%, foul water 30%; purpose `sickness|<turn>`): −2 Strength and Constitution, thirst 1.5
    times, healing halved, 24 hours.
  One well-fed effect at a time: a better one replaces it, the same one refreshes it. A gained or ended effect writes
  `MaximumsChanged` with it. What wears off is told by name; a good meal wearing off is not the hero turning hungry.

## State it changes

All in the survival section (`simulation_state.survival`), keys named in `sections.py`/`access.py` and added to
`DEFAULT_SURVIVAL_STATE`, `normalize_survival_state` and integrity's known keys (so nothing prunes them):
`deprived`, `recovering`, `awake_minutes`, `worn`, `effects`, `foraged` (place → today's yields, older days
pruned), `waterskin` (`draughts`, `quality`). Pools gain `base_max`. New change types, each in `CHANGE_WRITES` (by
section) with an example in the test's `_examples`: `BodyClocked`, `AttributesWorn`, `MaximumsChanged`,
`EffectGained`, `EffectEnded`, `Foraged`, `WaterskinChanged`, `NeedsSet`. Owners: `rules/survival.py` for the body
(`elapse` in `TICK_OWNERS`; `provision` in `PipelineMechanic` and `MECHANIC_OWNERS`), `rules/combat/stakes.py` for
the setback. `rules/rest.py` imports `rules/survival` (fatigue and healing under going without), never the reverse.
Campaign document version 25 (`session/upgrades/needs.py`), its upgrade: counters and time awake 0,
no worn points or effects, a full waterskin, `base_max` = `max` and factor 100, needs above warning lowered to 60, the
places' ground (`land`: kind, site, size, setting, terrain and settlement), a provisions stall and its staple offers for each town and
district, the items' quality and size. New stored shape besides the survival section: a place's six fields, a
provider's `always_present` and `settlement`, an offer's `staple`. A turn's `PlannedAction` gains `confirmed` and `for_journey`, set only by a card or the map.

Build-time details found in review: the waterskin needs its own `use_item` branch that removes nothing and writes
`WaterskinChanged` (`use_item` takes one of a stack); a game item with no world definition works by its stack's
category, as population goods do. `DefeatRecorded` gains a `reason` (regenerate `generated.ts`); the ended-campaign
message ("they fell") gets wording for starving and thirst.

The play screen: the player view gains worn points (shown beside each attribute), effects with the time left (the
Effects tab, beside `ability_state.active_effects`), the waterskin, the fatigue penalty, and item sizes in kcal or ml;
web types follow. Settings gains the three rows.

Tests and gates: the published-world golden and the playthrough suites pin per-turn need deltas
(`test_world_and_time`, `test_settings`, `test_document_upgrade`), and unit `test_items_and_rest`, `test_settings`,
`test_player_view_needs`; all change, and the golden's diff is explained in the commit. The intent prompt changes, so
the intent gates run; the narration gates run for the new state words.

## What the narrator is told

The hero's state in words, never numbers: hungry, starving, thirsty, parched, weary, exhausted, weakened, well fed,
sick; and what the journey ate, drank and filled. Its claims about the hero's body are checked against that state by
subject (Q-14), as other claims are. Nothing it says changes them.

## Scenarios (at Normal; the hero starts fed, rested and at 0, at dawn, unless said)

1. Three days' road through two villages, four rations and a full waterskin: two camps; the skin filled at each
   village; two rations eaten (the hero eats only to stay under warning); arriving on the third evening tired
   (fatigue about 45), hungry just under warning, thirst below warning; not asked first.
2. The same road with water but no food: asked first ("you will be starving by the second day"); going on, hunger
   turns critical on day 2 and the hero arrives starving and exhausted (going without makes fatigue rise faster and
   camps ease it half: about 89, −2 to checks), no points worn (wear starts at day 4.5).
3. Stranded at a desert ruin (a ruin: water hard and foul), thirst 43 and no water: two searches for water fail and
   the place is searched out; thirst is critical by evening; 36 hours later Strength and Constitution are 3 down, the other
   four 1, and health has drained for 10 hours; the 2-day road to the oasis is refused first ("you would not live to
   reach it"); confirmed, the hero dies on the road and wakes, taken in, where they last rested.
4. A hearty meal at the provisions stall: Well fed, +2 Constitution and more stamina for 6 hours, on the Effects tab;
   a world's own dearest dish (four times its median meal) gives the fine effect.
5. A hero who fights through the night and walks on: about 33 hours awake on the road fatigue is critical (−2 to
   checks; −1 at Mild); at about 38 hours, at 100, the hero falls asleep where they stand once the fight is over.
6. A hardcore hero dies of thirst: the campaign ends.

## Out of scope

Companions' and other people's needs; other sources of food (hospitality from a friendly person, provisions in
quest rewards, a beast's meat), each a question for the owner first; food spoiling with time; places that forbid fire; climate (heat raising
thirst); body weight (Q-79).

## Since the Vesper-9 playtest (2026-12-23)

- Members drink where the hero drinks, when they are thirsty. What the road took is told: food from the pack, or only
  the waterskin.
- "I eat a meal and drink some water" does the first of the two instead of asking which. Eating with nothing to eat says
  so, and who sells food here.
- "We drink some water and set off for the market" is the walk, with the drink had on it. "We sleep rough here" is a camp,
  though a bed is let nearby. "What can we eat here?" lists the meals on sale.
- A rest or a wait lasts as long as the words say, minutes included; a rest of two hours is no night's sleep. A sleep
  cut short names the hour it ended at.

## Since the Hollowmere playtest (2026-12-28)

- At free water the hero drinks and fills in one act, whichever of the two the line asks for, and every waterskin
  carried is filled, not the first alone. Foraged water fills the skins too. Everyone with the hero drinks their fill
  beside them, thirsty or not, and is told ("Ysolde and Edda drink too.").
- Food and drink had with others is one each. At a counter "I share a hot meal with Ysolde and my mother" buys three, and
  drinks bought "for me and Ysolde" go to those named, not to whoever is thirstiest. From the pack "We eat coarse rations
  together, all three of us" feeds all three, one ration each, and says who went without when there were too few.
  "I eat a meal with Ysolde" stays the hero's own.
- What is bought at a counter is told as eaten there ("You eat it there."), so nobody looks for it in the pack.
- A good meal says "You feel well fed." only when the hero is not still hungry, and not twice.
- "I eat something" with food in the pack is eating, not gathering.
