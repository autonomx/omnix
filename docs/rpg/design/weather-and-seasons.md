# Weather and seasons as rules (plan, third draft 2026-12-11; building)

Status: **building on branch `rpg-weather`.** On 2026-12-11 the owner said to build on Claude's recommendations,
so Q-267 to Q-282 and Q-294 to Q-298 are decided as recommended in section 7 (roadmap §7).
(Q-283 to Q-293 belong to the appearance lane: this plan's later five were renumbered from Q-283..Q-287.)
- **Review 1 (forwarded, 2026-12-11)** approved the direction. Its three must-fix items are resolved in 2.2
  (continuous timelines), 2.4 (combining effects) and 2.6 (weather versus the calendar).
- **Review 2 (forwarded, 2026-12-11)** approved the architecture and the gameplay scope and asked for contract
  clarification, not redesign. This draft settles its four blockers:
  - the query horizon (2.2);
  - the order of combining, capping and scaling (2.4);
  - which region a road's weather comes from (2.3);
  - the upgrade anchor (2.2);

  and its further points: the checkpoint contract (2.2), `controlled` (2.7), season lengths (2.7), protection
  activation (2.3), water (2.3), perception versus concealment (2.5), the forecast seed (2.8) and structured reasons
  (2.1).

Section 8 lists every review point and where it went. This plan builds after the crime-and-law lane merges: that lane
holds document v46 and owns the noticing rule this plan changes.

## 0. What exists today

The weather is already simulated, but nothing in the game acts on it.

- **The clock carries a weather front.** `simulation_state.environment` holds `absolute_minutes`, the calendar, one
  `region_id`, one `climate_profile_id`, a seed and `active_events` with one weather front
  (`world/environment_weather.py`: condition, intensity trace to severe, lasting 6 to 24 hours, seeded by purpose).
  The world tick (`session/turn/world_tick.py`) advances it by the turn's minutes (`world/environment_time.py`).
  A new front is drawn when the old one ends, weighted by the climate's season and the recent-condition memory
  (`world/environment_memory.py`).
- **Four climates** (`world/climate_profiles.py`): temperate hills, northern mountains, quarry hills, road lowlands.
  Each has temperature ranges, sunrise and sunset, and weather weights for each of the six seasons, plus hazards and
  baselines for water, vegetation and forage.
- **Six seasons over a 360-day year** (`foundation/core/seasons.py`: six equal parts), derived from the minute.
  The economy's makers already read them (world-economy.md section 11, Q-238). The economy keeps its own week
  (`F.WEEK`, for market days).
- **A snapshot** (`world/environment_snapshot.py`) derives temperature °C, wind, visibility (clear, dim, reduced,
  poor, interior), light (daylight, dim, dark, from the season's sunrise and sunset), ground
  (`derive_terrain_condition`: dry, dusty, drought-hardened, muddy, slush, snow-covered, deep snow) and the long
  signals (forage, water, snowpack, frost, drought, flood). **Only the API reads it**, for the play screen and the
  narrator's ambient colour (`edge/api/feature_routes/rpg_session_routes.py`, `context_compiler.py`).
- **One road check.** `world/travel_graph._edge_is_available` decides whether a road is open (its required and
  blocking flags). A road (`TravelEdge`) has no region of its own; the places at its ends do.
- **Worn gear is known** (`interactions/equipment_runtime.worn_pieces`).

The gaps:

1. **No rule reads the weather.** Needs, roads, foraging, encounters and noticing behave the same in a blizzard as
   on a summer noon. needs.md lists "climate (heat raising thirst)" as out of scope.
2. **One sky for the whole campaign.** The environment keeps the opening place's region and climate. The Market Road
   authors `temperate_hills` for the town and `road_lowlands` for the trade road, but play only ever uses the first.
3. **The weather depends on how the clock was moved.** A three-day journey advances the clock in one call: at most
   one new front starts, at the end. The memory also crosses its thresholds (two hours of rain before mud) inside
   each call, so one long turn and many short ones can leave different ground. The seed of a new front includes
   `len(event_history)`, which stops growing at 12.
4. **A second weather source.** `rules/runtime_promotions._derive_time_weather` makes its own weather from the tick
   for a legacy panel (`narration/presentation/runtime_bridge_n1222.py`). That breaks "one owner per mechanic".
5. **Worlds can't shape it.** A bundle can name one of the four climates for each place and an opening weather. It
   can't define a climate, a calendar, a starting season, or a place without weather.
6. **Night is a fixed hour.** Crime's noticing treats 21:00 to 06:00 as night all year (crime-and-law.md), while the
   snapshot already knows that winter evenings are dark by 15:00.

## 1. What the player experiences

The play screen's weather line shows the season, the sky and the temperature in words ("Late autumn · heavy rain ·
cold"). Hovering it says what the weather is doing to the hero, and why ("The road is mud after a day's rain: roads
slower. Soaked: you tire faster.").

On the road, the weather costs time and strength, and the game says so ("The mud slows you: the way takes 175
minutes, not 140."). A hot day empties the waterskin faster. A storm keeps most travellers off the road. Fog and the
long winter dark hide the hero from watchers and watchers from the hero, and they make a lost thing harder to find.
In winter, foraging finds little food. With a waterskin, rain can be caught and snow melted by a fire. A night camped
in the rain without a tent rests the hero less than a dry one, and an inn's bed is unaffected. Each region has its
own sky, so the road out of the lowlands into the mountains can lead into snow.

Seasons turn: the days shorten, the harvest comes in (the economy already plays this), a pass a world marks as
winter-closed shuts, and a world's own calendar names its months. None of it kills on a journey (Q-85 holds).
Settings → Weather turns the weather's gameplay effects down, or off so that the weather is described but changes no
figure. The calendar's rules (daylight, seasonal roads, the economy's seasons) keep working either way.

## 2. Rules (deterministic; seeded rolls named by purpose)

### 2.1 Two owners: the environment simulates, `rules/weather.py` interprets

- **The environment owns the weather's truth**: its generation, timelines, anchors and checkpoints. The timeline is
  in a new module, `world/environment_timeline.py`, built on the existing front generator. The calendar
  (`world/environment_calendar.py`, `foundation/core/seasons.py`) owns the season, the week and daylight.
- **`rules/weather.py` is a pure interpreter, not a second simulator.** It never draws a front or writes anything.
  For a place and a minute, it reads the timeline and the calendar and returns one immutable (frozen) `Weather`
  value. Every rule that cares about weather reads this value, so no two systems can disagree about whether the
  road is snowy. Forecasts read the same timeline; there is no forecast generator.
- **Reasons are structured facts, not sentences.** Each band carries a `Reason`: what it is (`ground: mud`), the
  cause (`rain`), an amount and unit (`5 hours`), and its source (`recent weather`, `front`, `calendar`, `place`).
  The reader that uses the band writes the words, in its own line ("The mud slows you: the way takes 175 minutes, not
  140."). The interpreter has no wording of its own.

| Field | Bands | Owner | From |
|-------|-------|-------|------|
| `season` | the six engine seasons, with the world's names | calendar | the day of the year and the world's calendar (2.7) |
| `daylight` | day, dusk, night | calendar | this season's sunrise and sunset in the region's climate |
| `sky` | clear, cloud, rain, storm, snow, blizzard, fog, wind, dust | weather | the region's front |
| `strength` | light, heavy (trace and moderate count as light; heavy and severe as heavy) | weather | the front's intensity |
| `warmth` | freezing (< 0), cold (0–9), mild (10–24), hot (≥ 25) | weather | the snapshot's temperature |
| `ground` | dry (also dusty, drought-hardened), mud (muddy, slush), snow (snow-covered), deep snow | weather | the terrain condition |
| `visibility` | clear, reduced, poor (fog, rain, snow, dust; poor when heavy, and in any storm or blizzard) | weather | the front |
| `cover`, `sight` | none, some, deep, full (2.5) | both | daylight and visibility |
| `forage` | scarce, thin, fair, rich | both | the season and the recent rain (the forage signal) |
| `sheltered` | true indoors, in a settlement's buildings, in a site's rooms, and in a `controlled` place | place | the place's exposure (2.7) |

**`weather.here(simulation, place, minute)`** answers for any place and **any minute at or after its region's
anchor, past or future**. It always gives the same answer, and it never writes anything:
- the readers of a turn use it for the turn's hours as they are resolved (a journey's legs, each hour of needs);
- forecasts use it to look ahead;
- the play screen uses it for the present.

A minute before the anchor is outside the timeline. No rule asks for one, and `here` refuses it.

**Local modifiers** come after the region's sky. In phases 1 and 2 the only one is the place's exposure
(`sheltered`), plus `controlled` (2.7). Phase 3 adds `warmth_shift` (one band up or down: a high pass is colder, a
sheltered valley warmer). The reading is built so that more modifiers, such as a forest holding its wet or elevation,
can join later without changing any reader.

### 2.2 A continuous timeline for each region (Q-269, Q-281, Q-294, Q-298)

**The timeline.**

- **An anchor starts each region's timeline.** An anchor holds the minute, front 0 (its condition, intensity, start
  and end minutes), and the memory at that minute.
  - In a new campaign, every region is anchored at the opening minute. The opening region's front 0 is its authored
    weather (as `_initial_weather_condition` does now). Every other region's is seeded by
    `weather.anchor|<environment seed>|<region>`.
  - **In an upgraded campaign**, every region is anchored at the clock's minute when the upgrade runs. The opening
    region's front 0 is the stored front, cut at that minute: it starts there and lasts its remaining minutes. Its
    memory is the stored memory, taken as true at that minute, so the half of the front already past is not counted
    twice. Every other region gets a seeded front 0 at the same minute. History before the anchor is outside the
    timeline: it is not replayed.
- **A region's climate** is the one its places author most often (`climate_profile_id`), leaving out `controlled`
  places. A tie goes to the climate id that sorts first (bytewise), so iteration order never decides. Failing any
  authored climate, it comes from the region's atlas land (`ecology.region_land`, through a closed table: mountains →
  northern mountains, plains and roads → road lowlands, and so on), then from the world's default.
- **Each front follows from the last.** Front *n + 1* is a pure function of five things:
  - the environment seed and the region;
  - its climate;
  - *n* (replacing the capped `len(event_history)`);
  - the minute front *n* ends;
  - the memory after front *n*.
- **The memory is updated once per whole front**, by the front's minutes from its start (or from the anchor, for an
  upgraded front 0). It is never updated per turn, so the timeline does not depend on how the clock was advanced.
  Within a front, the ground at a minute is derived from the memory at the front's start plus the front's minutes so
  far.

**The invariant.** An answer depends only on the region's anchor and the minute. It never depends on:
- the order or number of reads;
- whether the region was ever occupied or checkpointed;
- how many turns the clock took to get there;
- which systems read the weather.

**Checkpoints: the cache contract.**

- **A checkpoint caches the timeline; it is never a source of truth.** It holds the same canonical data as an
  anchor: the front's index, the front (condition, intensity, start and end minutes), and the memory at the front's
  start. Its content is fully determined by its region's anchor and its minute.
- **Only the commit stores checkpoints, and gameplay alone decides which.** At a turn's commit, the world tick
  stores one checkpoint, at the commit's clock minute (the furthest committed position, never a read's last minute),
  for each region the turn was in:
  - the hero's region at the turn's start;
  - the region of each road travelled (2.3);
  - the hero's region at the commit.

  Forecasts, the play screen, the narrator's context and every other read write nothing.
- **Checkpoints count in the document's hash.** Because they are stored by gameplay alone, two runs with the same
  play leave the same checkpoints, however many systems read the weather. Adding a new reader changes no document
  and no golden. So no carve-out from the hash is needed (Q-298).
- **Nothing reads a checkpoint except the timeline.** No rule, claim or turn decision reads one directly, so a
  checkpoint can only make a walk shorter, never change its result.
- **The cost is bounded.** A walk starts from the latest anchor or checkpoint at or before the minute asked about,
  and covers about 1.6 fronts a day. The longest walk is the first read of a region far from its anchor: about 600
  steps for a year of play, each a hash and a small table. Phase 1 measures it against a budget of 20 ms for five
  years of play. Because the walk is checkpointed at the commit, it happens once. Nothing restarts from a fresh
  front, so there is no seam in any region's weather.
- **Time away walks front by front.** The tick ends each front at its own minute and draws the next there, until
  the clock catches up. Undo restores the document, so checkpoints go back with it.

### 2.3 What reads it (Q-267, Q-268, Q-296)

First values at Normal, combined, capped and scaled by 2.4. An effect counts only in **awake, unsheltered hours**,
except the camp's (rest exposure): an hour carries travel exposure or rest exposure, never both.

**Which region a reading uses.** Every reading names one region:
- a road travelled uses the road's region: an authored `region_id` on the road, or failing that, its destination
  place's region. On the Market Road, leaving town means meeting the trade road's sky. A road that truly crosses
  several regions can later be split into segments; this plan doesn't do it;
- a stretch spent at a place (a wait, a rest, a forage) uses the place's region;
- a wayside encounter on arrival uses the place arrived at.

| Reader | Effect at Normal | Where |
|--------|------------------|-------|
| **Needs** | Axes: heat, thirst ×1.5 when hot; wet, fatigue ×1.25 in heavy rain, any storm, snow or blizzard; cold, fatigue ×1.25 when freezing. Wet and cold are separate: a dry freezing day is cold only, a mild soaking day wet only. The ground adds no rate: mud costs by making the road longer, which already costs hours. Each hour reads the weather at its own minute, in its own region. | `survival.elapse` hourly rates |
| **Rest exposure** (Q-279) | A camp eases fatigue by 40 points, against a room's 60. Axes: wet (heavy rain, storm, snow or blizzard at the camp's start) eases 10 fewer unless a tent is pitched (`shelter`); cold (freezing) eases 10 fewer unless `cold` protection is worn. A room, or any sheltered place, is unaffected. Needs while asleep keep their sleep rates. | `rest.RESTS` camp |
| **Roads** | `minutes = paced minutes × ground × going`, read at the minute the hero sets out on that road. Ground is the most severe that applies: dry ×1, mud ×1.25, snow ×1.5, deep snow ×2; `footing` protection lightens it one band. Going is ×1.25 in a storm or blizzard; fog and night add nothing (a road is followed by lantern). The line names the cause. | `travel._leg`, after pacing |
| **Seasonal closures** | Checked for each road at the minute the hero sets out on it (2.9), not only when the way is planned. A journey whose next road has closed stops at the place before it, as at a barred road. | `world/travel_graph.road_open` |
| **Foraging** | The food roll's target (`survival.provision`'s `DIFFICULTIES[...] + check_shift`): rich −2, fair 0, thin +2, scarce +4. The whole adjustment, its season part included, is a weather effect: Off removes it (2.6). | `survival.provision` |
| **Water** (Q-280) | Catching rain is an hour's action with a waterskin, unsheltered, while it rains: `fill` takes 60 minutes and fills the skin by the share of that hour the rain was moderate or heavier, or a storm (whole draughts of `WATERSKIN_HOLDS`; read minute by minute along the timeline, across fronts if one ends). The line says how much ("The rain eases after twenty minutes; your skin is a third full."). Without a waterskin: "You have nothing to catch it in." Melting snow: where snow lies or falls, 30 minutes by a fire fills the waterskin. The fire boils it as it melts, so it is clean, however old the snow. A journey's road with at least 60 such minutes fills the skin by the same share. Off removes both actions (2.6); otherwise their times are not scaled. | `survival.provision`; the journey's provisioning |
| **Wayside: who is out** | One axis per kind, the strongest condition that applies. Storm or blizzard: travellers ×0.5, others' fights ×0.5, hostile bands ×0.75 (some use the weather). Situations may draw weather cards (a flooded ford) when the sky fits. Fog and night change no one's numbers at first. | `wayside.due`, `wayside.camp` |
| **Concealment and perception** | 2.5: cover between people, sight for finding things. | crime `notice.py` (after merge), `rolls.stealth_terms`, outdoor search checks |

- **Harsh exposure** (Q-268): at Harsh only, each awake hour freezing and unsheltered without `cold` protection
  counts as going without (needs.md's wear schedule for Strength and Constitution). It still stops a journey where
  Q-85 stops it, and eating and warmth end it.
- **Protection** (Q-272) is a closed list of kinds an item may give. Each lightens its own axis only, and two items
  of the same kind don't stack:

  | Kind | Counts when | Lightens |
  |------|-------------|----------|
  | `wet` (cloak, oilskin) | worn (`worn_pieces`) | the wet axis on needs |
  | `cold` (furs, warm clothes) | worn | the cold axis on needs and camps, and Harsh exposure |
  | `footing` (boots) | worn | the road's ground, by one band |
  | `shelter` (a tent) | carried when making camp: making camp pitches it, in the camp's time | the camp's wet axis |

  `heat` and `light` are kept as names for later. The gear plan's closed trait list (Q-210..Q-221) gains
  `protects: [...]`. Phase 2 gives cloaks, boots and a tent their kinds in the starter worlds' stock.

### 2.4 Combining, capping and scaling: one algorithm (Q-277, Q-295)

Every weather effect goes through one function, `weather.effect(simulation, reader, conditions)`, in this order:

1. **The strongest condition in each axis counts once.** The axes are:
   - needs: heat, wet, cold;
   - camp: wet, cold;
   - roads: ground, going;
   - wayside: one per kind;
   - cover and sight: darkness, visibility.

   Conditions that describe the same exposure (falling snow, a blizzard) are one wet entry.
2. **The axes combine at their Normal values.** Multipliers multiply; additive shifts add.
3. **The reader's Normal cap applies to that combination:** fatigue ×1.5 (wet × cold would be ×1.5625), thirst
   ×1.5, roads ×2.5 (deep snow × blizzard), a camp's total shift −20, and a forage shift +4.
4. **The setting scales the capped deviation**, with *k* = 0 at Off, 0.5 at Mild, 1 at Normal and 1.5 at Harsh.
   A multiplier becomes 1 + (*m* − 1) × *k*; an additive shift becomes *s* × *k*, rounded toward zero.
5. **Absolute limits apply last**, at every setting:
   - a camp always eases at least 20 points;
   - a road takes at most ×3 its paced minutes;
   - no wayside kind falls below ×0.25 of its chance.

Worked example: fatigue, wet and freezing at once. The combination is ×1.5625, capped at ×1.5. That gives ×1 at Off,
×1.25 at Mild, ×1.5 at Normal and ×1.75 at Harsh. A camp in a freezing storm without a tent or furs shifts −20: it
eases 40 at Off, 30 at Mild, 20 at Normal, and 20 at Harsh (−30 would ease only 10, so the absolute minimum of 20
holds).

Cover's visibility step is discrete. It is 0 at Off, at most 1 at Mild, and as read at Normal and Harsh. Darkness is
never scaled (2.6). Tests pin every pair of axes that can meet, and every setting, so a new condition can't slip a
double penalty in unnoticed.

### 2.5 Darkness, visibility, concealment and perception

Three readings, and two uses of them:

- **Darkness** is the calendar's (`daylight`): day 0, dusk 1, night 2. It counts outdoors and indoors (a sleeping
  house is dark, as crime has it).
- **Visibility** is the weather's: clear 0, reduced 1, poor 2. It counts outdoors only.
- Their sum, capped at 3, is a level: none, some, deep or full.

| Situation | Darkness | Visibility | Level |
|-----------|----------|------------|-------|
| Clear summer afternoon | day | clear | none |
| Foggy summer afternoon (heavy fog) | day | poor | deep |
| Clear winter evening at 17:00 | night | clear | deep |
| Rainy winter night | night | reduced or poor | full |

**Concealment (`cover`)** is between people. The one hiding gains and the one watching loses, whichever side the hero
is on:

| Cover | The one hiding | The one watching |
|-------|----------------|------------------|
| none | +0 | as now |
| some | +1 | notice chances −2 |
| deep | +2 | notice chances halved (crime's night rule, generalised) |
| full | +3 | halved and −2 |

Night alone is deep cover, which is what crime's night is today, now on the season's own hours instead of a fixed
21:00 to 06:00. Readers: crime's watchers, the hero slipping past a creature, and creatures or people the hero tries to
spot.

**Perception (`sight`)** is finding things, which hide from no one: a dropped ring, a track, a landmark. It only makes
things harder. An outdoor search or spotting check takes the level as added difficulty: some +1, deep +2, full +3.
Indoors, only darkness counts.

A place's own light (a lit tavern at midnight) is out of scope. It will be a third input to both readings later.

### 2.6 Weather versus the calendar, and Settings → Weather (Q-270, Q-282)

Two groups of rules, kept apart:

| Calendar and season rules: **always on** | Weather rules: **Settings → Weather** |
|------------------------------------------|---------------------------------------|
| season, the week, sunrise and sunset | heat, wet and cold on needs and camps |
| the `daylight` (darkness) part of cover and sight | ground and going on roads |
| a world's calendar, months and festivals | the whole forage adjustment, season part included |
| seasonal roads (`closed_in`), only where a world authors them | catching rain and melting snow |
| creatures' seasons and hours, only where authored | who is out on the road |
| the economy's seasons (already built) | the `visibility` part of cover and sight; Harsh exposure |

- **The setting row: Off, Mild, Normal, Harsh.**
  - At Off, the weather's gameplay effects are disabled. The weather is still simulated and described (the line,
    the narrator), and the calendar and season rules stay active.
  - Mild, Normal and Harsh scale the effects through 2.4.
- **Default and presets.** A campaign without the setting reads Off, as every setting reads its default
  (settings.md). The New Game wizard sets it from difficulty: Story → Mild, Normal → Normal, Harsh → Harsh. A
  hardcore campaign only gets harsher (Q-47).
- **What Off still changes in an existing campaign**, all from the calendar:
  - darkness gives cover to the hero slipping past a creature at dusk or night, and makes outdoor searching harder
    at night;
  - crime's night follows the season, but crime is new itself.

  Weather-dependent needs, roads, forage, water and the wayside are as today. Review 2 agrees: calendar rules don't
  depend on the weather setting (Q-282).

### 2.7 A world's calendar, climates and `controlled` places (Q-273, Q-278, Q-297)

**Calendar** (bundle `calendar`, all optional). The defaults are today's game:
- `days_per_year` (default 360);
- `days_per_week` (default the economy's `F.WEEK`, which then reads it from the calendar);
- `seasons`: the six engine seasons in their fixed year order, from early spring to winter, each with the world's
  `name` and its `days`;
- `months`: a list of `{name, days}` (optional; with none, a date reads "Day 41 of the year");
- `opening_day`, so a world can open in winter.

Validation and meaning, checked on import:
- Days of the year are numbered from 1. Day 1 is the first day of the first season that has days, and the year wraps:
  the day after the last is day 1 of the next year.
- Seasons are given as **lengths**, and their start days are derived. The six lengths add up to `days_per_year`. A
  season may have 0 days (a world without winter), but at least one must have some.
- Month lengths add up to `days_per_year`. Months and seasons are independent: a season may begin in a month's
  middle.
- `opening_day` is a day of the year.
- With no seasons given, there are six equal seasons as now, and the remainder days go to winter.

The calendar's limits are kept in one place. `season_id_for_day` takes the calendar, and every reader asks the
calendar. Phase 3 finds and removes code that assumes 360 days, equal seasons or a fixed week (users of
`DEFAULT_DAYS_PER_YEAR` and `F.WEEK`). A world can't change the week by accident: it changes only when the world sets
`days_per_week`. The six season ids stay the engine's, so climates and the economy keep working.

**Climates** (bundle `climates`): a world may define profiles in the built-in shape, checked on import (temperatures
ordered, weights positive, all six seasons). New built-ins: **desert**, **coast**, **jungle**, **arctic**. The World
Forge picks from them by terrain.

**`controlled`** is legal at two levels:
- **A place** may be `controlled`, such as an underground facility inside a temperate region. The place is
  sheltered. It has a fixed authored temperature (default 18 °C, mild), no sky, no weather effects, no forecast
  ("The air here never changes."), and darkness only as an indoor place has it. The region around it keeps its own
  sky, and a controlled place doesn't count toward the region's climate.
- **A region's** climate may be `controlled`, when the world says so or when all its places are. Then the region has
  no timeline at all, and every place in it reads as a controlled place.

At either level, the calendar and seasons are untouched: festivals, harvests and the economy run as in any world.

### 2.8 Reading the sky (Q-275)

- **Asking.** "What's the weather going to do?" is a look-kind action (`exploration`): a Wisdom check, with survival
  practice, against 10.
- **The answer.** It tells, in words, the coming change, its rough timing and its severity, from the region's timeline
  projected ahead (2.1): "The rain should ease before nightfall." "A storm is likely before morning." "The weather
  looks settled through tomorrow." It gives no raw values.
- **The roll** is seeded by `forecast|<environment seed>|<region>|<front index>`. So it is the same for a given
  campaign, region and coming front, and differs between campaigns. Asking again with the hero unchanged gives the
  same result. If the hero's Wisdom or practice changes, the same roll is judged against the new total. What was
  read is not stored, but the reading is a check of its own kind (`forecast`), so the same front read again within two
  hours, from anywhere in the region, gives no practice (perks-and-styles.md, 3.3).
- **A local** of the region tells it without a roll in small talk (real-people.md).
- A `controlled` place or region has no forecast.

### 2.9 Seasonal roads (Q-271)

A road may name `closed_in` seasons. The closure goes into the one road check: `world/travel_graph._edge_is_available`
becomes `road_open(edge, state, minute)`, which returns open or a reason. It answers for flags and seasons now, and
for political, quest or other authored restrictions later. Every travel decision uses that one answer:
- the shortest way, when it is planned;
- the list of routes;
- each road again, at the minute the hero sets out on it (2.3);
- the refusal line ("The pass is snowed in until spring.").

Weather itself never closes a road.

### 2.10 Creatures' seasons and hours (Q-274)

A creature definition may name `active_seasons` and `active_at` (day, night). These are **eligibility filters
only**: `ecology.lives_at` stops choosing an inactive creature for an encounter. They do not make a creature
migrate, hibernate or move. Those behaviours belong to a later ecology system. With neither named, a creature is
active always, as now.

## 3. State it changes

- **Document version** (next after crime's v46): `environment.skies` keyed by region, each holding
  `climate_profile_id`, `anchor` and `checkpoint` (both with front index, front with start and end minutes, and
  memory). The upgrade follows 2.2 and leaves the clock fields where they are. Key names go in
  `foundation/state/sections.py` and `access.py` (AL020).
- **No new StateChange type.** The world tick already writes the environment section, and skies are part of it. The
  readers' effects travel in their existing changes (`NeedsChanged`, a journey's minutes, the forage roll, a rest,
  an encounter dealt, `fill`'s draughts).
- **No new mechanic** in `PipelineMechanic`. Reading the sky is `exploration`'s, and a setting change is
  `settings`'. `MECHANIC_OWNERS` and `CHANGE_WRITES` are unchanged.
- **Deleted**: `runtime_promotions._derive_time_weather`. The legacy panel reads `weather.here`, or the panel goes if
  nothing live renders it (to check first).

## 4. Phases

Each phase starts only when the questions it depends on are settled:

| Phase | Settled before it starts |
|-------|--------------------------|
| 1 | the query horizon (Q-294), the upgrade anchor and the checkpoint contract (Q-281, Q-298), regional skies (Q-269) |
| 2 | combining and scaling (Q-277, Q-295), road regions (Q-296), protection (Q-272), perception versus concealment (2.5), the effects (Q-267, Q-268, Q-279, Q-280), the setting (Q-270, Q-282) |
| 3 | calendar validation (Q-278), `controlled` (Q-297), the forecast (Q-275), seasonal roads (Q-271), creatures (Q-274), worlds' climates (Q-273) |

1. **The timeline, proven first.** Region timelines with anchors and checkpoints, memory updated per front, time
   away walked front by front, future projection, climate resolution with its tie-break, `rules/weather.py` with
   structured reasons, the duplicate source deleted, and the play screen's line reading `weather.here`.
   - **Exit criteria:** tests for the invariant in 2.2:
     - reads at minutes 5000, 3000 and 5000 again, and a future read before and after the clock reaches it;
     - one three-day turn against 432 ten-minute turns;
     - a region checkpointed against one never visited;
     - extra readers and forecast reads leave the document byte-identical;
     - an upgraded campaign mid-front counts the front's past half once;

     and the cost budget. No rule reads the weather yet: the golden moves only by its document hashes and the
     opening sky.

   **As built (phase 1, 2026-12-11, document version 47).**
   - **Where it lives.** The rules layer may not import the world layer (AL017), so the pure core moved down:
     `rules/environment/` holds the climates (`climates.py`, was `world/climate_profiles.py`), the calendar
     (`calendar.py`), the front generator (`fronts.py`, was `world/environment_weather.py`), the memory
     (`memory.py`), the long signals (`signals.py`), the timeline (`timeline.py`) and the temperature and light
     readings (`readings.py`). `rules/weather.py` interprets them. The world layer keeps the clock's advance and the
     commit's checkpoints (`world/environment_time.py`) and the play screen's snapshot
     (`world/environment_snapshot.place_snapshot`, built on `weather.front_at`).
   - **Skies.** `environment.skies.<region>` holds `climate_profile_id`, `anchor` and `checkpoint`;
     `environment.weather_since` is the minute every anchor not yet stored is drawn at (a pure function of the seed,
     the region, its climate and that minute, so storing it changes nothing). `active_events`, `recent_conditions`
     and `event_history` are gone from the environment (the upgrade keeps non-weather events).
   - **Which regions a commit checkpoints:** every region with a stored sky and the hero's region at the commit
     (`weather.regions_to_keep`). Roads' regions join in phase 2, when travel reads them. Still gameplay alone.
   - **The temperature** is seeded per front, not per minute, so it doesn't flicker between reads of one front.
   - **Cost.** A cold five-year walk takes about 33 ms (the climate is read without a copy, and the walk doesn't
     re-normalize its own memory). The budget is 40 ms, not the 20 ms first written: one profile lookup and one hash
     per front leave no more to take out cheaply, and a checkpoint means the walk happens once.
   - **Deleted:** `rules/runtime_promotions.py` and `narration/presentation/runtime_bridge_n1222.py` (no web
     renderer read the legacy panel), and `world/environment_regions.py` (no callers).
   - **The play screen** reads the hero's region's sky (`rpg_session_routes._environment_snapshot_from_state`); a
     legacy published snapshot is kept as it was.
   - **Golden:** only the 32 document hashes changed (version 47 and the opening sky); every field and line of prose
     is as before.
2. **The readers.** `weather.effect` and Settings → Weather, then:
   - needs and camps, roads with their regions, foraging and water, and who is out on the road;
   - cover and sight with seasonal daylight, which replaces crime's fixed night;
   - protection kinds with their activation.

   Tests for every axis pair at every setting (2.4), and playthroughs at Normal and at Off. The golden is diffed at
   Normal and its diff explained.

   **As built (phase 2, 2026-12-11; no new document version).**
   - **Settings → Weather** is a row of the World group (Off, Mild, Normal, Harsh; default Off). A new game takes it
     from the wizard's difficulty (`settings.preset(new_game=True)`: Story Mild, Normal Normal, Harsh Harsh); a
     campaign given its settings by the version 22 upgrade keeps Off. A hardcore campaign may only raise it.
   - **One algorithm**: `weather.effect(simulation, reader, conditions)` with each reader's limits in
     `weather.READERS` (caps and absolute limits as sizes of the deviation); deviations are scaled toward zero.
     The readers' conditions are `weather.needs`, `camp`, `road`, `forage` and `wayside`; cover and sight are
     `weather.level`.
   - **Needs**: `survival.elapse(..., under=weather.Under(...))` reads the sky at each awake hour's own minute (the
     hero's place, or a road's region). **Harsh exposure** keeps its own count beside hunger's and thirst's
     (`survival.COLD`, in `deprived`, `recovering` and `worn`, present only while it runs): every 4 hours freezing
     in the open without `cold` protection wears a point of Strength and of Constitution (at most 5, never health,
     so it never kills); each 6 hours out of the cold brings a point back. Sleep and rest count as out of it.
   - **Camps**: `rest.rest` and `rest.night(under=..., minute=...)` read the camp's start; the line says why ("You
     sleep badly: the wet gets into a camp with no tent pitched."). The members' relief takes the same shift.
   - **Roads**: `travel._leg` reads the road's region (the route's `region_id`, else the destination's) as the hero
     sets out, lengthens the paced (and laden) minutes, walks the road and camps under that sky, and says it ("The
     mud slows you: the way takes 175 minutes, not 140 minutes.").
   - **Water** takes no new intent: `fill` where no water is free catches rain (an hour, by the share of it the rain
     was moderate or heavier, read front by front) or melts and boils snow (30 minutes), in the open with a
     waterskin. A road with an hour or more of such rain fills the waterskin. Off: neither.
   - **Who is out**: `wayside.due` and `camp_due` read the sky at the hero's place at the clock's minute (the turn's
     start; the arrival minute is not passed down).
   - **Cover and sight**: `rolls.cover_terms` adds cover to a sneak (+1 to +3) and takes sight from a search or a
     notice (-1 to -3). Crime's watchers (`notice.watched`): some -10 points (the plan's -2 on the d20 scale, as a
     percent chance), deep halved, full halved and -10; the thief's difficulty falls by the cover level (night -2
     as before). The fixed 21:00 to 06:00 night is gone from the rules (`notice.is_night` is kept, unused by them).
   - **Protection**: an item's kinds are its definition's `protects`, else its gear kind's (a cloak keeps off the
     wet), else words in its name (furs and wool cold, oilskin wet, boots footing, tent shelter). `wet` and `cold`
     count worn; `footing` and `shelter` count carried, since there is no feet slot and a tent is pitched from the
     pack. Every provisions stall sells a tent (20 of the world's meals); the version 47 upgrade adds it to the
     stalls of a running campaign.
   - **Not built**: (the play screen's hover came after the reviews; see phase 3's last bullets) a road
     with its own region is not checkpointed by the commit (a cache: only the next walk is longer).
   - **Golden at Normal** (a new game's weather): the road to Skybridge Pass lies under deep snow, so it takes 480
     minutes, not 240 ("The deep snow slows you: ..."), with two more draughts from the waterskin and the needs that
     much higher; the hero reaches Starfall Village four hours later, so other people are about and the pressures
     stand differently. Nothing else moved.
   - **Balance at Normal**: Aurelia's reasonable player is level 4 after 500 turns (5 at Off): muddy and snowy roads
     take longer and need more rations (133 bought against 51), so it starts half the fights. Kept in the balance
     test's pending list as a question for the owner (the weather's figures, or the band). One playthrough waits for
     morning when a slow road brings the hero in after the captain's hours.
3. **Seasons as content.** World calendars (season lengths, months, week, opening day), custom and new built-in
   climates, `controlled` places and regions, `warmth_shift`, seasonal roads in `road_open`, creatures' seasons, and
   reading the sky. The intent prompt learns "read the sky".

   **As built (phase 3, 2026-12-11; no new document version).**
   - **A world's calendar**: the bundle's canon `calendar`, checked on import (`rules/environment/calendar.world_calendar`,
     every problem named) and kept in `environment.calendar` at the opening. `foundation/core/seasons` owns the
     figures (`calendar_figures`, `season_on`, `day_of_year_for`); every reader asks it: the weather, festivals and
     fairs, season starts, market days, rent, credit, caravans. The week is the economy's 7 unless the world sets
     `days_per_week` (`figures.week`). A date reads in the world's months, else "Day 41 of the year".
   - **Climates**: desert, coast, jungle and arctic built in (the World Forge's lands map to them); a world's own
     `climates` checked on import (`world_climates`) and drawn by the timeline (its fingerprint keys the memo);
     `region_climates` names a region's climate (or `controlled`) and comes before its places' majority.
   - **`controlled`**: a place (`environment.controlled`, or its climate `controlled`) reads as sheltered, its
     authored temperature (18 °C by default), sky "none" and no effects, and leaves its region's climate alone; a
     region (said so, or all its places) has no timeline. No forecast in either ("The air here never changes.").
   - **`warmth_shift`**: a place's −1 or +1 band (clamped), on the place only, not on the road.
   - **Seasonal roads**: a route's `closed_in` seasons and optional `closed_line`. `world/travel_graph.road_open`
     replaces `_edge_is_available` and answers "" or why (`barred`, `closed:<season>`); the routes listed, the way
     planned, and each road again at the minute the hero reaches it (`_journey` passes the clock plus the minutes
     gone) all ask it. A shut road is routed around; when nothing else leads there: "The way to X is closed until
     early spring." (or the world's own line). The setting never opens one.
   - **Creatures**: `active_seasons` and `active_at` (day, night; dusk counts as both) filter `ecology.lives_at`
     (`anytime=True` for where a creature lives at all, used by `lives_in_region`). Asked to fight one that is not
     out: "No owl is about now. It comes out at night."
   - **Reading the sky**: `rules/forecast.py`, an explore reading with the `forecast` slot. A Wisdom check with the
     hero's notice skill against 10 (the check setting's shift added), seeded by
     `forecast|<environment seed>|<region>|<coming front index>`, 10 minutes, practice on a success; the answer is
     the first real change within a day, in words ("A storm is likely before morning.", "The rain should ease before
     nightfall.", "The weather looks settled through tomorrow."). A local's word came after the reviews (below).
   - **After review round 1**: the economy is founded on the opening's clock (the world's own year and week); the
     opening region takes its climate through `weather.climate_of`, as every other region does (its land, its
     controlled places); a hero stopped on a road (`wayside:` spot, grammar now in `foundation/core/wayside_spots`)
     is under the road's region, else its nearer end's; a controlled region has no fronts (no rain to catch) and its
     snapshot no weather line or wind; a world's climate ids are refused unless lower case with `_`; a road's
     `closed_in`, `closed_line` and `region_id` reach the campaign (`published_world_setup._road_weather`) and
     `closed_in` is checked on import (`world_bundle_roads_invalid`); a trespass sneak counts the cover once (its
     check's own term); a storm already blowing "should worsen".
   - **After review round 2**: a road without its own region is walked under its destination's sky, but a hero
     stopped on it stands under its nearer end's (the spot does not record which way the hero was going; the map
     places a spot by its nearer end too). A road that should keep one sky both ways names its `region_id`. The
     narrator is told a controlled place has no weather ("None (enclosed …)"), not that it is untracked.
   - **A local's word** (after the reviews, 2026-12-11): the dialogue topic `weather`, offered by a local of the
     hero's region (they live in it and do not travel with the hero; a stranger met on the road and one who roams
     live nowhere, as `routines.is_wild` has it) where the region has a sky. Asked, the plan's
     `weather_ahead` is `forecast.told` for the hero's region now, with no roll; the line's writer says it in the
     speaker's words, no surer, sooner or worse (dialogue prompt v27), and the plan's own line says it when the model
     cannot. Only when asked, and not by one who has ended the talk for the day: no one volunteers the weather.
   - **The play screen's hover** (after the reviews, 2026-12-11): the environment snapshot (built on read, never
     stored) carries `weather_doing`, one sentence a reader from the rules' own figures at the campaign's setting and
     with the hero's protection. The roads out are each read under the sky travel walks them under
     (`weather.road_out`, which travel reads too): "Roads out of here take longer (×1.56): the ground is mud and the
     storm batters you." when they are slowed alike, else the slowest by name ("The road to … takes longer"), with
     boots said ("the snow lies deep (your boots help)"). Then "You tire faster (×1.25): you are soaked by the
     storm.", Harsh exposure ("The cold wears at your Strength and Constitution …"), "A night camped out rests you
     less (−10): wet without a pitched tent.", foraging for food where food can be foraged (not in a settlement or a
     building), and how well hidden the hero is (darkness too). The rail's Weather row shows it on hover; the World
     panel's conditions show it under the row. A review round (2026-12-11) found the road line read the hero's own
     sky, a stranger counted as a local, and exposure went unsaid; fixed as above.
   - **The model gate** (2026-12-11, Haiku low, `resources/benchmarks/rpg/weather_set/`): 5 of 8 lines that read the
     sky ran on the `forecast` slot; two bare questions in a market with people in earshot were asked back, and one
     went to the local there as talk about the weather. 5 of 5 locals asked about the weather ran as talk with the
     topic `weather`, aimed right; no negative read the sky.
   - **Tests**: `src/tests/unit/rpg/test_weather_seasons.py` (33); `web/src/features/rpg/rpgUiState.environment.test.ts`,
     `RpgWorldRail.test.tsx`, `RpgWorldPanel.test.tsx`.

## 5. Scenarios (at Normal unless said)

1. **Two skies.** The Market Road: rain in town, clear on the trade road. The road out of town reads the trade
   road's region (its destination), and the hero walks out of the rain.
2. **A wet road.** After a day's rain, a 140-minute road: "The mud slows you: the way takes 175 minutes, not 140."
   If the rain is still heavy, fatigue rises ×1.25 on each hour of the way.
3. **No double penalty.** A blizzard on deep snow: ×2 × 1.25 = ×2.5, and ×3 at most even at Harsh. Wet and freezing
   at once: fatigue ×1.5 at Normal, ×1.25 at Mild, ×1.75 at Harsh.
4. **Order doesn't matter.** The mountains' weather at minute 5000, then 3000, then 5000 again: the first and third
   answers are equal. A forecast of tomorrow equals tomorrow's weather when tomorrow comes. A three-day journey and
   the same days in ten-minute turns end with the same fronts, ground and document.
5. **A long absence.** The hero leaves the mountains for 30 days. On their return the weather continues the
   mountains' own timeline: there is no fresh front and no seam.
6. **An upgrade mid-storm.** A campaign upgraded halfway through a 12-hour storm keeps the storm for its last 6 hours
   and counts only those 6 into the memory. The next front follows by index.
7. **A wet camp.** A camp in heavy rain without a tent eases 30 fatigue, and with a tent pitched 40. In a freezing
   storm with neither tent nor furs it eases 20 at Normal and at Harsh. An inn room eases 60 in any weather. A tent
   left unpacked in town shelters no one.
8. **Water.** With a waterskin, an hour of heavy rain fills it. If the rain stops after twenty minutes, the skin is a
   third full. Without a waterskin: "You have nothing to catch it in." In the snow, a fire melts and boils a
   waterskin's worth in 30 minutes. With Weather Off, neither action is offered.
9. **Fog, both ways.** A pickpocket in heavy fog at noon is in deep cover, and the notice chances are halved. The hero
   searching that fog for a dropped ring finds it at +2 difficulty: the fog hides the ring from the hero, but gives
   the ring nothing.
10. **Off.** With Weather Off, roads, needs, camps, forage, water and the wayside equal today's figures. Night still
    gives cover and makes outdoor searching harder (Q-282).
11. **The pass.** A world's pass `closed_in: ["winter"]`. A journey planned in late autumn that reaches the pass on
    the first day of winter stops before it: "The pass is snowed in until spring." The same with Weather Off.
12. **A bunker.** A `controlled` facility in a temperate region: rain outside, 18 °C and no weather inside, and its
    region's climate unchanged. A `controlled` world has no weather line and no forecast, and its harvest festival
    still comes in its season.
13. **A world's year.** A world with 400 days, a 0-day winter and 10 months of 40 days: seasons derived from their
    lengths, and the week as before unless the world sets one.
14. **Never kills.** A blizzard journey on failing supplies stops where Q-85 stops it, at Harsh too.

## 6. Out of scope

- **Weather in the living world:** people going indoors in a storm, quieter markets, small talk about the impassable
  road, a storm remembered. `weather.here` is open to the people, memory and economy rules for this later (Q-276).
- **Weather in combat:** ranged attacks in fog, wind or rain, footing on ice (Q-276).
- **Ecology behaviour:** migration, hibernation, creatures' schedules.
- **A place's own light** as part of cover and sight.
- **Roads split into segments** across several regions.
- **Other kinds of protection:** `heat` (shade, a hat) and `light` (a torch).
- **And:** local geography beyond `warmth_shift`, climate change over years, weather magic or machines, disasters as
  events (the profiles' hazard weights stay unused), body temperature as its own bar, and fire spreading.

## 7. Owner questions

| Q | Question | Claude's recommendation |
|---|----------|------------------------|
| Q-267 | Which systems does the weather touch in the first build? | Needs and camps, roads, foraging and water, who is out on the road, concealment and perception (2.3). Combat, people and markets later (Q-276). Reviews: agree. |
| Q-268 | How strong, and can it hurt? | Gentle at Normal: rates, minutes and targets only; no damage and no closed road; a journey never kills (Q-85). Harsh adds exposure: freezing unsheltered without cold protection wears like going without, and still stops where Q-85 does. Reviews: agree. |
| Q-269 | One sky for the world, or one per region? | One continuous timeline per region (2.2). Reviews: agree. |
| Q-270 | Existing campaigns and new ones? | Settings → Weather (Off, Mild, Normal, Harsh). A campaign without it reads Off; the wizard sets new games from difficulty. Reviews: agree. |
| Q-271 | May a world close roads by season? | Yes, roads only (`closed_in`), in the one road check `road_open`, checked again as each road is reached, routed around and told. Weather never closes a road. Reviews: agree. |
| Q-272 | Does gear protect? | Yes: `wet`, `cold`, `footing` when worn; `shelter` when a carried tent is pitched at camp; non-stacking; `heat` and `light` later. Reviews: agree. |
| Q-273 | Worlds' calendars and climates? | Yes (2.7): calendars, custom climates checked on import, and desert, coast, jungle and arctic. Reviews: agree. |
| Q-274 | Creatures by season and hour? | Yes, as eligibility filters only, never migration or hibernation. Phase 3. Reviews: agree. |
| Q-275 | Reading the sky? | Yes: a Wisdom check or a local's word, in words, from the projected timeline. The roll is seeded by the environment seed, region and front. Phase 3. Reviews: agree. |
| Q-276 | Weather in combat, and people and markets in bad weather? | Not in this plan. Ask again after phase 2 has been played. Reviews: agree. |
| Q-277 | How do effects combine when several conditions apply? | The strongest condition per axis counts once; axes combine; a Normal cap per reader (2.4). Review 2: agree. |
| Q-278 | How are months, seasons and the week defined? | Season lengths (start days derived, 0 allowed, at least one non-zero), months as `{name, days}`, both adding up to the year; days from 1, wrapping; the week stays the economy's unless the world sets `days_per_week` (2.7). Review 2 preferred lengths. |
| Q-279 | How does weather affect camping? | Rest exposure is separate from travel exposure: 40 eased, −10 wet without a pitched tent, −10 freezing without worn cold protection; at least 20 at every setting (2.3, 2.4). |
| Q-280 | What water can the hero use from rain and snow? | Rain is caught only into a waterskin, by the share of an hour it rains hard enough. Snow is melted and boiled by a fire in 30 minutes. Off removes both actions; their times are not scaled (2.3). |
| Q-281 | How are timelines kept continuous without unbounded work? | Anchors plus checkpoints that cache one canonical timeline; memory per front; no restarts; a measured walk budget (2.2). Review 2: agree. |
| Q-282 | Does Weather Off also turn off daylight and the calendar? | No. Calendar rules stay on; the documented consequence is night's cover and harder night searching in existing campaigns (2.6). Review 2: keep this. |
| Q-294 | Can `weather.here` answer future minutes? | Yes: any minute at or after the anchor, past or future, pure; the turn's readers and forecasts use it; only the commit stores (2.1, 2.2). Review 2: yes. |
| Q-295 | In what order are combining, caps and scaling applied? | Strongest per axis, combine, Normal cap, scale the deviation by *k*, then absolute limits (camp ≥ 20, roads ≤ ×3, wayside ≥ ×0.25) (2.4). |
| Q-296 | Which region owns a road's weather? | The road's authored `region_id`, else its destination's region. Splitting roads into segments comes later (2.3). Review 2: this preference. |
| Q-297 | Can `controlled` apply to one place inside an ordinary region? | Yes: per place (sheltered, fixed temperature, no sky, left out of the region's climate) or per region (no timeline) (2.7). |
| Q-298 | Do checkpoints count in the document's hash, and what may store them? | They count, and only the commit stores them: one per region the turn was in, at the commit's minute. No read stores anything, so adding a reader changes no document (2.2). Review 2 suggested excluding them from the hash; storing by gameplay alone makes that unnecessary. |

## 8. Reviews: where each point went

### Review 1 (forwarded, 2026-12-11)

| Point | Resolution |
|-------|------------|
| The 14-day restart breaks continuity | Removed. Anchors and caching checkpoints, one canonical timeline (2.2). |
| Which skies persist, and when | The commit stores them, by gameplay (2.2). |
| Independence from read order | An invariant with phase 1 exit tests; turn length too (2.2). |
| An immutable `Weather` that explains itself | Frozen, with structured reasons (2.1). |
| `rules/weather.py` interprets, never simulates | Two owners (2.1). |
| Cold and wet are not interchangeable; no stacking | Separate axes; the strongest counts once (2.3, 2.4). |
| Camping separate from travel; what −40 means | Rest exposure; "eases fatigue by 40 points" (2.3). |
| Road stacking; fog shouldn't slow a road | Ground × going; fog and night add nothing (2.3). |
| Rain isn't unlimited water | A waterskin, and the share of an hour (2.3). |
| Who is out, separate from who sees whom | Two readers (2.3, 2.5). |
| Darkness, visibility and concealment | Three readings (2.5). |
| Months and season boundaries | Season lengths and months (2.7). |
| Local terrain modifiers | After the region's sky; `warmth_shift` first (2.1). |
| The `controlled` contract | 2.7. |
| Seasonal roads in the existing availability check | `road_open` (2.9). |
| Creatures are eligibility only | 2.10. |
| Forecast in words, not rerollable | 2.8. |
| Weather Off versus the calendar | Two groups (2.6). |
| One scaling function | `weather.effect` (2.4). |
| Protection broader than two traits | Four kinds, two for later (2.3). |
| Living world and combat later | 6, Q-276. |
| Seasonal daylight in phase 2; phase 1 proves the timeline | 4. |

### Review 2 (forwarded, 2026-12-11)

| Point | Resolution |
|-------|------------|
| The query horizon contradicts its readers (blocker) | `here` answers any minute at or after the anchor, future included; projection, gameplay use and persistence separated (2.1, 2.2, Q-294). |
| Scaling versus caps has no order (blocker) | One algorithm, with Normal caps and absolute limits named apart; camp ≥ 20 is absolute (2.4, Q-295). |
| Which region a road reads (blocker) | Authored `region_id`, else the destination's region (2.3, Q-296). |
| Seasonal availability when the road is reached | Each road is checked again at the minute the hero sets out on it (2.3, 2.9). |
| The upgrade anchor (blocker) | Anchored at the upgrade minute; front 0 cut there with its remaining minutes; stored memory taken as true; history before it outside the timeline (2.2). |
| Checkpoints hold canonical data, not an index | Front index, front with start and end minutes, and memory (2.2, 3). |
| `controlled`: region versus place | Legal at both levels; places left out of the region's climate (2.7, Q-297). |
| Season boundary validation; the week | Season lengths, days from 1, wrapping, validation rules; the week owned by the calendar, unchanged unless set (2.7). |
| Protection activation | Worn for `wet`, `cold`, `footing`; a tent pitched at camp for `shelter` (2.3). |
| Rain over an interrupted hour; old snow; Off for actions | The share of the hour, read along the timeline; the fire boils snow clean; Off removes both actions, and their times aren't scaled (2.3). |
| Perception versus concealment | `cover` between people and `sight` for finding things (2.5). |
| The checkpoint cache contract and hashes | Only the commit stores, by gameplay, at the commit's minute; reads never write; checkpoints count in the hash because gameplay alone decides them (2.2, Q-298). |
| The forecast seed; roll versus result | The environment seed added; the same roll, judged against the hero's current total (2.8). |
| Structured reasons | `Reason` facts; readers write the words (2.1). |
| Q-282 wording: Off disables effects, the weather stays descriptive | Adopted (2.6). |
| The forage season part under Off | Stated: Off removes the whole adjustment (2.3, 2.6). |
| Climate ties don't depend on iteration order | Most places, then the id that sorts first (2.2). |
| Questions by phase | The table in 4. |
