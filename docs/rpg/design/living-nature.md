# Living nature: herds that move, floods and wildfires, and a beast that walks beside you

**Status:** built 2026-12-24, all eight steps, and on `main` since the same day (document version 80; 78 on its branch).
A Claude agent reviewed the build and was satisfied in the second round; the plan before it had an outside review and
four rounds by a Claude reviewer ([living-nature-reviews.md](living-nature-reviews.md)). What is still to be run is in
[current-state.md](../current-state.md). Questions Q-1024 to Q-1034, Q-1059 to Q-1064, Q-1073 and Q-1074
(section 12) were decided by the owner on 2026-12-24, all as recommended.

The owner asked for it on 2026-12-23: "creatures have habitats, but don't migrate. There are no animal companions or
taming, and no fires or floods as events."

**The heart of it: the land has a life of its own, and it can be read.** Game goes down to the valleys when the snow
comes. After three days of rain the river rises, and whoever noticed the water that morning took the high road. The
dog that ate from your hand on Tuesday is waiting by the gate on Thursday. None of it happens for the hero's sake, all
of it leaves signs, and a player who reads the signs does better.

Code decides which creatures are where, when a river rises, which roads it closes and whether a beast trusts the hero.
The model tells it, and never decides it.

There are three parts, each useful without the others:

- **A. Creatures on the move** (section 3): seasonal grounds, the days of passage, and being driven out.
- **B. Floods and wildfires** (section 4): events in the land with a beginning, a course and an end.
- **C. Animal companions** (section 5): taming a beast, keeping it, and what it does for the hero.

Every number is a first value for the playthrough suite and the balance run to tune, unless a question says otherwise.

## 0. Why: what the engine has today

| What | Where | What it doesn't do |
|---|---|---|
| Creatures live by region, terrain and kind of site; one rule answers whether one lives at a place | `rules/ecology.py`: `lives_at`, `lives_in_region`, `whereabouts` | The answer is the same all year. `active_seasons` and `active_at` only hide a creature; its docstring says it "moves no creature" |
| Weather by region as a line of fronts anyone can read for any minutes after its start | `rules/weather.py`: `fronts`, `rain_minutes` | Three days of rain make mud and nothing else |
| Signals for the land, among them `flood_pressure` and `drought_pressure` | `rules/environment/signals.py` | Only `forage_availability` is read by a rule. The others are computed and shown, and nothing comes of them |
| Events in the economy, each with its days and its effect on goods | `rules/economy/events.py`: `KINDS` | A bad harvest and a town fire are there; no flood and no wildfire. An event is figures only: no place burns and no road closes |
| Outbreaks: a record that begins by a daily roll, runs its days, makes its own economy event and ends | `rules/health/outbreaks.py`, `events.outbreak_events` | The pattern this plan follows for part B |
| One check of whether a road can be taken | `rules/ways.py`: `road_open` | It knows flags, permits, wards and seasons. Its docstring says "Weather never closes a road". Trade routes don't ask it (section 4.3) |
| A wait or a journey that stops where a grave illness begins: resolved a second time, once the world's tick has found it | `session/turn/health_told.stops_at`, `session/turn/run.py` | Illness only. A journey cut this way stops in the middle of a road |
| A wait that ends for something the hero means to be at, cut before it is resolved | `session/turn/resolution_acts._expected_within` | The pattern for an event's height (section 4.4) |
| What war, sieges and fires do to buildings, a building hit at most once a day | `rules/places/causes.py`: `hits`, `damage` | Reads sieges, storms and the economy's `fire`; its `Cause` is a closed list without a flood |
| Things met in the wild, cast ahead by the game master as cards | `rules/wayside.py`, kind `situation` | Nothing ties a card to the land: a flooded ford can be met in a drought |
| Rides: mounts and pack animals with feed and stabling | `rules/rides.py`, `rules/ride_acts.py` | Bought or hired, never tamed; they carry and do nothing else |
| Those who fight beside the hero without being in the party | `rules/combat/fighters.py`: `ALLY` | People only, for one encounter, outside the fight's squares, and nothing about them is kept afterwards |

[weather-and-seasons.md](weather-and-seasons.md) left out migration and "disasters as events … and fire spreading";
[party.md](party.md) left out animal companions; [travel-modes.md](travel-modes.md) left out training. This plan takes
up those three gaps.

**What building-and-places.md already owns.** [building-and-places.md](building-and-places.md) (built, on `main`) has
fires inside settlements: a daily chance by a settlement's size, the buildings hit, who is displaced and how it is
rebuilt. This plan doesn't make a second kind of town fire. It owns what begins **in the land**, and hands what it does
to a building over to that plan's conditions (section 4.6).

## 1. What the player sees

The examples are not content of any bundle.

> **You reach Hollow Ford.** The deer trails here are a week old. The herd has gone down to the lowland fields, as it
> does when the snow comes.

> The river is up to the second step of the mill, and brown. *(A sign: the Alder is rising.)*

> **The Alder has flooded.** The ford road and the low meadows are under water. The bridge road is open and takes four
> hours longer.

> **You:** I put the rest of the dried meat down and back away.
> *Handle · grey dog, 14 against 10.* It eats, watching you. It doesn't run. *(Second day of three.)*

On the map a flooded or burning stretch is marked, but only as the hero last saw it or heard of it. Around you shows
the signs. The party panel gets a small card for the animal, with its trust, its health and when it last ate.

## 2. Principles

1. **Signs come first.** Every event has a stage before its height that can be noticed, and a road it has closed is
   told of before the hero walks onto it.
2. **Never a trap.** No event closes the hero's last way out, and none makes a quest impossible (section 4.4).
3. **Nature doesn't kill by a roll.** No event ends the life of the hero or of anyone else, named or not (Q-1025).
4. **An answer, not a simulation.** No herd is stored or moved step by step. Where a creature lives today is worked
   out from its definition, the day and the open events.
5. **The world's own words.** A flood is the river's flood in a village and a drain backing up in a city. The rule
   knows two kinds; the world names them.
6. **Only what the hero could know is told.** Herds, events and roads appear when seen, heard or read as a sign.

## 3. Part A: creatures on the move

### 3.1 Seasonal grounds

A creature's definition may name where it goes and when:

```json
"grounds": [{"seasons": ["late_autumn", "winter"], "terrains": ["fields", "forest"], "regions": ["lowlands"]}]
```

In a season an entry names, its regions, terrains and site kinds stand **in place of** the creature's own; what an
entry leaves out stays as it was. The first entry that names the season counts. A creature with no `grounds` stays where
it is, all year. Seasons are the calendar's six ids (`foundation/core/seasons.SEASON_ORDER`): `early_spring`, `spring`,
`summer`, `early_autumn`, `late_autumn`, `winter`.

`follows: <creature id>` makes a hunter go where its prey goes: it takes that creature's entries as its own. One step
only: a creature that follows can't be followed.

### 3.2 The days of passage

A creature moves when a season begins whose grounds differ from those of the season before. In the example above it
leaves in late autumn and goes back in early spring; nothing happens when late autumn turns to winter.

Creatures don't all leave at midnight. Each kind sets out on a seeded day among the season's first ten, or its first
quarter where that is shorter, since a world may give its seasons other lengths
(`creature_passage|<creature>|<year>|<season>`). It is then **on passage** for four days: it lives in both its old and
its new grounds, and its encounter weight counts double at a place with a road that leads from a region of its old
grounds into one of its new, where the two name different regions. An entry that changes only terrains has no such
place, and nothing doubles. This is when a hunter waits at the pass. Until its day it is still in the old grounds.

### 3.3 Driven out

An open flood or wildfire empties the places it has taken: a creature that lives there by its terrain doesn't, until
the event has ended and for `RETURN_DAYS` = 20 after. A site's rooms and what lives underground are never taken
(section 4.1), so neither empties them. Creatures whose habitat is water stay in a flood.

**Where they go** is a short list, not every neighbour. When a place is taken, each creature that has to leave, quest or
no quest, gets at most two **refuges**, written into the event's record:

- the nearest places by road that the event's whole course never takes and that aren't a settlement, no more than two
  roads away;
- first those of its own terrain, then any other wild ground; ties by a seeded draw;
- none, if there is no such place: it is then simply gone until it comes back.

At a refuge it is met at half its usual weight. Where other creatures live too, all the driven ones together weigh at
most as much as those do; where nothing else lives there is nothing to hold them to, and one that a quest still wants
(section 3.4) is never scaled down. So wolves come near the farms after a fire, for a reason the player can find, and no
meadow becomes a menagerie (Q-1061). `weight_of` gives small whole numbers and `_weighted` isn't told the place today:
it gets the place, and counts weights in thousandths, so that a half and a share don't round to nothing.

### 3.4 Who doesn't move

- One of a kind, and a region's master: they have their lair, and no event drives them from it.
- Undead, constructs and spirits, unless the author wrote `grounds` for them. A flood or a fire doesn't drive them out.
- **A creature a quest the hero has taken still asks for.** While `meetings.still_wanted` says a quest wants more of it
  beaten, it also lives at its ordinary grounds. A season never makes a quest impossible, and nor does a fire: where
  its ordinary grounds are taken, its refuges stand in for them. **Where it has none, it stays at its ordinary
  grounds**, taken or not. `still_wanted` is asked when the creature is looked for, so this holds as well for a quest
  taken up in the middle of a flood.

### 3.5 One rule, and what its callers get

`lives_at` stays the one answer. It asks a new pure module, `rules/nature/ranges.py`, for the creature's habitats and
regions today. `anytime=True` means "in any season", as it does now, and so covers all its grounds (never a refuge).

| Caller | Gets |
|---|---|
| Encounters, hunting, wayside cards drawn at a place, groups, pressures (`compose_encounter`, `exploration.hunt`, `wayside_cards`, `groups`, `pressures`) | Where it lives today |
| What ends a site (`exploration.site_ending`, its master and its other kinds) | Any season: a site's end is worked out once and mustn't change with the month |
| `meetings.not_met_here`, for a creature the hero names | Today. It takes "lives here in some season" to mean "out only at some hours or seasons" and says when; it gets a line of its own for a creature that has moved: "The elk have gone down to the lowlands." That line says where only if the hero knows it |
| `quests_told`, `lives_in_region` and with it `designs.region_kinds` and the game master's `wayside_call`, bundle and launch checks | Any season |
| `keeps_to`, `whereabouts` | Today's grounds first, then where it goes ("It keeps to the forest; in winter, to the fields") for a creature the hero has met |

### 3.6 Signs and word

On arriving in a region in a creature's days of passage, or in the ten days after it left, the scene has one line about
it, at most one a day for each region: only creatures the hero has met or heard of are named; others are "tracks,
many, going south". The gossip rule may carry "the elk are down early" as any other word.

## 4. Part B: floods and wildfires

### 4.1 Where one can begin

Rolled once a day for **the hero's region and those one road from it**, as they stand when the turn begins (Q-1060).
No other region rolls, wherever the hero has been before. An event that has begun runs its course wherever the hero
goes. When many days pass in one turn, it is still the regions of the turn's start that roll.

**Only open country can be taken.** A place counts only when it is outdoors and nobody's: no settlement and no place
inside one, no building (`condition.is_building`), no room of a site (`site_id`), nothing underground, nothing
`controlled` (`weather.controlled_place` is said of a place, not of a region), and with land of its own that says what
it is: an authored `habitat_terrain`, or a setting or terrain from the atlas. `ecology.terrain_of` answers `fields` for
a place that says nothing, and a chapel or a cistern in a city can read as coast or lake, so its answer alone won't do.
At launch every place gets at least its region's terrain (`beginning.ground_places`), so this last condition only
leaves out places that came later. An author has the last word: `floods: true` or `floods: false` on a place.

**A world without such places has no such events,** and the shipped worlds have little ground today (section 9). A
world of streets may well have floods at its quays and never a wildfire.

| | Flood | Wildfire |
|---|---|---|
| Ground | Open country by water: terrain `water`, `coast` or `swamp`, unless marked `floods: false`. Or any outdoor place its author marked `floods: true`, in a settlement too: a quay, an underpass | Open country of terrain `forest`, `jungle`, `hills` or `fields`, not burnt in the last 60 days |
| Condition | At least 24 hours of catchable rain in the last 72 (`weather.rain_minutes`), or a thaw: rain in `early_spring` after snow in the last ten days | `summer` or `early_autumn`, and no catchable rain for 7 days |
| Chance a day | 60‰, and 20‰ more for each further 6 hours of rain, at most 200‰ | 300‰, doubled on a day of wind or dust |
| Climate | Half as much again where its climate carries `flash_flood_risk` or `flooded_road_risk` | Half as much again where it carries `dust_risk` |

One event at a time in a region, two in the world, and 45 quiet days in a region after one ends. The setting
**Floods and wildfires** scales the chances (Q-1026).

**Measured when it was built (step 3).** The first draft asked for 14 rainless days, 15‰ a day, and let 3 hours of rain
end a fire. Two rainless weeks are 0 to 1.5% of the fire season's days in the shipped worlds' climates, so there were
no fires at all, and one shower ended the few there were. The figures above give, at Normal and over 60 seeded years, 4
to 5 events a year near a hero in a region with ground, a quarter of them wildfires where there is ground for both:
about one in 75 to 90 days.

**What the conditions read.** The region's fronts, not the stored signals: the fronts are the same whoever asks, while
the memory behind the signals is only kept where the hero has been. Two things follow.

- A region's fronts begin at the campaign's `weather_since`, and asking for an earlier minute is an error
  (`timeline.BeforeAnchor`). A window that would begin earlier isn't met: no wildfire in a campaign's first 7 days.
  A flood needs its 24 hours within the days there are.
- **The Weather setting doesn't matter.** Off means that weather is only described; the fronts are there all the same,
  and so are their floods. Whoever wants none turns this plan's own setting off.

### 4.2 Its course

**The whole course is worked out when the event begins, and stored.** That can be done because the region's fronts are
as fixed for next week as for last week. Whether a road is open at a given minute is then a look at the record, and
the planner, the map and a journey under way can't disagree about it.

A record: `{id, kind, source, region_id, origin, day, sign_from, high_from, after_from, ends, taken, reached, refuges,
known}`. Each time is a minute of the campaign clock. `taken` has a row for each place: `{place_id, from, roads}`;
`reached` one for each settlement hit: `{settlement, day}`; `roads` holds route ids (`wayside_spots.route_id_of`, which
answers for a route without an id too).

**It is worked out ahead, once for the whole turn.** A later day's roll rests on the regions of the turn's start, their
fronts, the seed and the records there are, and all of these are known when a turn begins. So a turn has one
`course.Ahead`, made from the campaign **as the turn found it**. It is made before `resolve_turn` is called and passed
on by name: to `resolve_turn`, to the second resolution, and to `run_planned_turn`, which hands it to what the hero
lives through and to `world_tick`. A caller of `run_planned_turn` that resolved its turn some other way (map travel,
say) does the same, and one that asks for no minutes ahead may leave it to be made there. The turn's `facts` can't carry
it: they are made after the resolution. `ahead.until(minute)` gives the stored records and those that will begin up to
that minute; asked for a later minute it rolls on from where it stood, always with the inputs it was made from.

- **Everyone in the turn asks this one:** the cut of a wait or a night, each road of a journey, a line leaving a stop. A
  journey's own copy of the campaign has the hero somewhere else already, and must not be rolled from: it would ask
  other regions and get other rows. Before each road the journey puts the rows up to that road's end into its copy, so
  that `road_open` reads them like stored ones.
- **The world's tick rolls nothing.** It writes the rows whose day the turn has reached, as they are, first in the
  day's turn-over, before the economy's day and the buildings' read them. What the tick itself changed on the way
  (somebody's goal, a consequence that came due) has no say in them.
- **A turn that gets longer** by a forced sleep or a setback's hours asks the same one for more. A turn resolved a
  second time (section 4.4) starts from the same campaign and gets the same rows.
- What the hero did in the turn can shorten an event that is there (section 4.5). It takes effect on the stored record;
  the rows ahead aren't rolled again for it.

| Stage | Flood | Wildfire | What holds |
|---|---|---|---|
| Sign, from `sign_from` | `rising`, 24 hours | `smoke`, 24 hours | A sign in the region; nothing is closed |
| Height, from `high_from` | `high`, 2 to 5 days | `burning`, 3 to 8 days, or until 12 hours of catchable rain have fallen since `high_from`, if that comes first, though never less than a day | Closed roads, driven creatures, danger |
| After, from `after_from` to `ends` | `falling`, 3 days | `smouldering`, 2 days | Roads are open again and slow (section 4.3) |

Rain in the hours of smoke doesn't count: every fire has a height, and what the sign promised comes.

`sign_from` is a seeded hour between 6 and 20 on the day it was rolled, so that a river doesn't rise at midnight.

It begins at one place, picked by a seeded draw among those that qualify, taken from `high_from`. On each later day of
its height it may take one more, four at most. The two kinds spread differently (Q-1059):

- **A flood goes down the water.** A place may name where its water runs, `downstream: <place id>`, and a flood takes
  that place next. Where the author wrote nothing, it is a place joined by a road that qualifies as flood ground
  itself. 300‰ a day. It stays in its region: the region has one record, one quiet time and one line of fronts, and a
  flood that ran on would need two of each. Where `downstream` leads over the border it ends there (Q-1073).
- **A fire goes where there is something to burn.** To a place joined by a road, in the same region, of wildfire ground
  that hasn't burnt in the last 60 days. 400‰ a day, twice that on a day of wind, and none on a day with an hour of
  catchable rain.

A settlement isn't taken: it can be **reached** (section 4.6).

**Which roads close.** Only a road of the country can: one of the ways road, track or rail, with neither end in a
building, a site's room or underground, and not one between two places of the same settlement. A five-minute lane from a
tavern to its square neither closes nor counts. Of the roads left to a taken place, half of them, rounded up, close by a
seeded draw from the day it is taken; those its author marked `floods: true` come first in a flood. A road already
closed by the event counts as one.

When many days pass at once, each day is rolled in order, as outbreaks are. The record is kept for 45 days after
`ends`, which is also the region's quiet time and covers the 20 days in which creatures come back; then it goes.

### 4.3 What it does

- **Roads.** `road_open` gets one more answer, `closed_by:<event id>`, for a road in the event's `roads` at a minute of
  its height (Q-1024). It holds for road, track and rail; a way by water or air stays open, so a road that is also a
  boat's way is closed to a walker and open to the boat. Weather still never closes a road; an event does. Everyone
  who asks gets it, and those who look for the word `closed:` have to learn the new one:

  | Who asks | What changes |
  |---|---|
  | Whoever **enters** a road: the hero, in `_journey` and in `_leg` (a journey of one road never goes through `_journey`); word | `road_open` as it is, with the truth, at the minute of entering. For the hero this is a **new check after** the planner has picked the next road: `_next_edge` is `soonest`, and that plans by belief |
  | Whoever **plans or tells** for the hero: `travel_search.soonest`, `travel_means._routes_line`, `_way` and `_closed_on_the_way`, `environment_snapshot._roads_line`, the map | The same check `as_known`: of events, only the closures the hero believes in (section 4.4). Otherwise a road that vanished from "Available routes" would give the flood away |
  | `_way`, looking for what blocks a way | Leaves events out as it leaves seasons out. The event's closure is told in its own words, before a season's |
  | `travel_graph.closed_line` | A line for an event: what closed it, and the way round if there is one |
  | A scheduled line (`passage_ride._closed_ahead`) | Tests only `closed:` today and would run straight through. It waits at its stop for an event as for a season. For events it asks about its whole leg at the minute it leaves, not at the minute it would get there: otherwise it would wait for a flood nobody can know of yet. What closes after it has left doesn't stop it |
  | A cab (`passage_ride._call`, `_cab_way`) | Asks no road today but through `soonest`. It asks as a line does, for its whole way at the minute it comes, and with the truth, since its driver knows the streets: it goes round, or says what is closed and doesn't take the fare |
  | `word/travel.py` | Word goes round as it does for a season; it never uses the hero's way out |

- **Slow roads.** In the days after, an event's roads take twice the time. That is one more factor in
  `ways.edge_minutes`, for the ways on the ground, so the hero and a scheduled line both feel it. Caravans, whose
  journeys are counted in days of a route, don't. The planner asks `edge_minutes` too (`travel_search.edge_time`), and a
  doubled time on the map would tell of a flood as surely as a closed road. So the factor goes by who asks, as in the
  table: the walk and the ride (`travel_leg`, `passage_ride`) by the truth, the planner and every time told to the
  player by what the hero knows: twice the time for a road they know to be slow, for at most the days after of its kind
  (3 for a flood, 2 for a fire) from the minute they learned it. What the planner keeps of a road's time
  (`travel_search.Memo`) has "known to be slow" in its key.
- **Trade.** `economy/routes.conditions` doesn't ask `road_open`: it reads a road's own `status`, sieges and
  quarantines. It gets the event's closed roads as one more set, compared by `route_id_of` (it reads a bare `id` today),
  and a route over one of them isn't open that day. A route's `roads` don't say by which way the goods go, so a road
  that is also a boat's way is left out of that set: its goods go by water.
- **Goods.** Two new kinds in `events.KINDS`, `flood` and `wildfire`, scope region, a new source `disaster`, made from
  the record as an outbreak makes its plague (`disaster_events`, beside `outbreak_events`) and ended when it ends. A
  flood takes from `food` and `livestock`; a wildfire from `timber`, `fuel` and `livestock`. They have no `words`, so
  no pressure can raise one that has no record. A town's `fire` stays the settlement's own kind.
- **No loss counted twice.** `events.effects` multiplies every event's figures. Among `flood`, `wildfire` and
  `bad_harvest` it takes, for each group of goods, the worst figure alone, and multiplies that with the rest.
- **Creatures** are driven out (section 3.3).
- **The ground.** A wildfire's places are kept as `burnt` with the day it ended, and those the hero knows of as
  `burnt_known`: ground stays burnt, and known to be, long after the event is off the record. Smoke seen over a place
  is not yet knowing that it burnt. For 60 days foraging there is a step poorer, then for 90 days a step richer. The
  trades' grounds (professions.md, on `main`) read the same mark.
- **Word.** The event is a public happening at its height and at its end, told as an outbreak is (`outbreak_word` is
  the pattern), and carried on from there.

### 4.4 The hero in its way

**What the hero knows** is on the record: `known: {stage, minute, how, places, roads}`. `stage` is what they last saw or
heard of; `places` and `roads` hold, for each taken place and closed or slow road they know of, which it is and the
minute they learned it (Q-1062). The map, the planner, the narrator and the companions' talk read `known`, never the
truth beside it.

| They learn | When |
|---|---|
| The sign, and where it is ("the water is rising at Hollow Ford") | They are in the region during the sign |
| That a place is taken, or a road closed | They stand at that place, or at either end of that road, during the height; or a line or a cab won't go and says why |
| The stage, the places taken and the roads closed at the minute it was told | A word of the event reaches them |
| That a road is open again, and slow while the days after last | They stand at either end of it, or a word of the event at that stage, or of its end, reaches them |

**How long they believe it.** A closure counts for the planner and the map until the hero sees or hears otherwise, and
at most for the longest height its kind can have (5 days for a flood, 8 for a fire) from the minute they learned it.
Everybody knows that floods go down, so this gives nothing away, and no road stays shut in their mind for good. The day
they learned it stands beside it: "under water, as you heard six days ago".

- **Warned.** In the sign stage every scene in the region has the sign. A road the hero believes closed is named before
  they set out. A road that **will** close is not: the record knows it and nobody else does. The sign says where the
  water rises, and what follows from that is the player's to think of.
- **A closure they didn't know of** is found at the place before it. The journey stops there, as it does at a pass
  shut for the season, says what is wrong, and from then on it is known: in the journey's own copy at once, or the
  planner would pick the same road again, and in the campaign with the turn's changes. If another way is open from
  there, the journey takes it.
- **A road entered before it closed** is finished. A closure is asked for when a road is entered, never in the middle.
- **A hero on a spot of a closed road** can go on to either end. `soonest` asks for a spot's own road like any other,
  so from a spot it leaves events out for that one road. While the road is closed, the spot counts as a taken place for
  staying and sleeping.
- **Leaving is always possible.** If the roads **the hero believes** open lead to no settlement but the one they are in,
  they are offered to cross a road they believe an event has closed, at twice its time and with a check (moderate). A
  failure costs health by the wayside's `HAZARD_DAMAGE`, never the last of it, and may wet the pack; it doesn't turn the
  hero back. This is the hero's own exception, kept in their travel. `road_open` still says closed, so no caravan, line
  or word goes with it. On entering, the truth is asked: a road that has come open again is walked like any other, and
  they learn it. One who sets out by a road they think open and finds it closed is offered the crossing then, if it was
  their last. The check is made once for each time they set out on such a road, however far they come: whoever stops
  part of the way, for hunger or the night, has paid it, and may go on to either end.
- **Staying** at a taken place costs one such blow for each 4 hours at the height of a wildfire, and none in a flood.
  The hours are counted from the place's own `from`: a turn pays for each fourth hour it crosses, so many short turns
  cost what one long one does. A wait there is allowed, and pays. The world's time while the player is away costs no
  blows and isn't cut, as it runs no needs. Nobody can choose to sleep, camp or begin an act of hours there. Two things
  still happen: a hero who drops from exhaustion (`body.forced_sleep`) sleeps where they fall, and pays for the hours as
  for any staying; and a road entered before it closed is finished with its camps, at no cost, since the event is at its
  end and not along it.
- **Quests.** A quest's time doesn't run while events' closures alone keep the hero from it. That is asked of its
  present step, by the ways open to this hero (`hero_ways`):
  - A way is closed when **any** place it needs is cut off: there is a way there without the events' closures, and none
    with them. Its other conditions don't help it.
  - The place of a `reach` is that place. For a `talk`, and for the `target` of a `give`, a `guise` or a `check` that
    names a person, and for `freed`, `companion` and `deliver_person`, it is where that person is now
    (`routines.whereabouts`). For a `check` that names a place it is that place, and for a `defeat` the quest's own
    `locations`, of which one within reach is enough.
  - A condition that holds already needs no place, and `hold`, `fact`, `regard`, `member` and `report` never have one.
    Somebody whose place the hero doesn't know (`captives.unknown_place`) has none either.
  - The step is held when it has ways and all of them are closed. One that needs no place, or is within reach, keeps the
    time running. A story waiting for its next chapter has no present step, and isn't held.
  - `quest/progress._failed` has **two clocks**: a quest's deadline runs from when it was taken up, a story's stage's
    from its chapter's start. The turn adds to both only the minutes in which the step was held, from the hour a road
    closed to the hour it opened, asked from where the hero is when the turn ends (`QuestTimeHeld`, the quest rule's own
    change), and before the quests are judged. Each clock takes its own off. `QuestChapterAdded` drops the chapter's
    share, as it sets the chapter's start.
  - It is held by the truth, whether the hero knows of the closure or not. No page shows a quest's time left today. The
    journal gets one new line, "Its time doesn't run while the ford is under water", once the hero knows of the closure.
  - Quests with layers (deep-quests.md) that have no steps have no time that runs out. Other dated things aren't held: a
    pilgrimage's 90 days, a court's day, a debt (Q-1074).

**When its height comes while the hero is busy.** What matters is the minute their place is taken, `from` in the
record. An act that can be cut short asks `ahead.until` for its own end before it is resolved (section 4.2), so an event
that is still to begin inside the act is seen as one already there.

| Act | What happens |
|---|---|
| A wait | Is cut to the first whole tick at or after that minute **before** it is resolved, as it is cut for something the hero means to be at, whichever comes first. Then the choice to leave or stay |
| Rest, sleep, a camp | The same, the night giving its share as when the body cuts one short (`cut_short.py`). When a camp is attacked in the same night, the earlier of the two ends it. One that begins in the last hours of a sign the hero has seen says so first |
| Work, crafting and other acts of hours | **Are finished**, like a road entered before it closed: only waits, nights and a power's workings have a rule for ending early, and to refuse the act would tell of a flood nobody knows of. The hours after that minute cost what staying costs. Then the choice to leave or stay |
| A power's working | Breaks off at that minute as it does for hunger, and nothing it takes is used up |
| A journey | **Never stops on the road, and gets no minute to stop at.** Each road is asked about at the minute it is entered (section 4.3), so it stops at a place, or goes round. What it learned on the way is written as known by the tick, after the records themselves |
| A scheduled line, a cab | A line waits at its stop, as for a season; a cab doesn't set out. Once under way, neither stops |

The stop for a grave illness stays as it is and comes after: `run.py` resolves such an act a second time, and the second
time it is cut to the earlier of the two, since both ways of cutting ask how long the act still is.

**Nothing is refused or warned of but from what the hero knows.** An act of hours at a place they know is taken is
refused. One at the place where the sign is ("the water is rising here"), of more than two hours, says so first and goes
on if they still want it, whether anything comes or not. Everything else begins as ever. The acts that
can last hours: rest, work, crafting, a trainer's lesson or respec, learning a power, a working, building, a rite and
practice (`nature_stop.OF_HOURS`; one counts from two hours).

### 4.5 Something to do about it

An event brings at most two **situations**, in its sign stage or at its height, near its place: people on a roof, a
levee to be raised, a firebreak to be cut, a drover with twenty sheep and one bridge. They are ordinary wayside
situations with a card the rule writes, tried with an ordinary check. A success does one thing the card names:

- the event's height ends a day sooner: its later times move, places and settlements it would have come to after that
  are dropped with their refuges, and the end of its goods event moves with it,
- the settlement it names is hit on one building less: the event's row for it says so, and `causes.hits` takes one off
  its count. Which buildings are hit is drawn only at the midnight itself, so no card can promise one by name, or
- somebody is brought out, who remembers it (`HELPED_REGARD`).

A card may name the settlement the event has still to come to, and so tells where it is heading. That is what the hero
finds out by being there, and the one place where they do.

A failure costs what the wayside's hazard costs. Nobody dies of it (Q-1025). They need no quest, and the game master
may still make one of the event, as of any happening.

**The game master's own cards.** The wayside's cards are cast ahead for a region, and nothing asks whether a card fits
the land that day. A card gets an optional `needs`, `high_water` or `fire`, and is drawn only while an event of that
kind is at its height in the region, or, for water, while the flood condition of section 4.1 holds. The call that casts
the cards is told of the field, and a card whose words speak of a flood or a wildfire without it is refused.

### 4.6 Settlements

A settlement joined by a road to a taken place can be **reached** once, at the height, on a roll of 250‰. The day is
part of the course and stands in `reached`.

What it does to buildings is `rules/places`' to decide and to write (Q-1028). `causes.hits` reads the open records as
one more source, beside sieges, storms and the economy's fires:

- **How many:** one building, two in a town or a city, as a fire there.
- **How hard:** its own steps, one (800‰) or two (200‰), and **`shut` at worst**. `harmed` moves a building on from
  where it stands, so two steps would make a ruin of one that is damaged already; `Hit` gets a worst condition, which is
  a ruin for every cause there is and `shut` for these two. One that is shut already is left as it is. A fire that
  begins in a town may leave a ruin; one that came over the fields is met by people who saw the smoke.
- **Spared places** can be picked as by any cause, and are `damaged` at worst.
- **The cause** is `fire`, or `flood`, a new word in `Cause` and in what the page says of a building.
- **Once a day:** `_touched` and `struck` keep a building from being hit twice in a day, whoever hits it.

It starts **no** `fire` in the economy, which would hit the buildings a second time and count the goods twice.
Displacement, stand-ins, works and rebuilding are then that rule's, unchanged.

### 4.7 The game master's part

It may propose an event of either kind for a region whose conditions in section 4.1 hold and whose limits leave room;
the roll is all it saves. It can't make a flood in a dry week. The proposal comes in as an economic event does today,
and `events.fold_event` sends these two kinds on to the nature rule, as it sends a plague to health: no `flood` or
`wildfire` is ever started in the economy without a record. They are sent on **before** the economy's own checks: an
event in the land needs no kept economy. `narration/game_master/direction_call.py` stops them earlier still, in three
places that change with it: `_kinds` offers no economic event where no economy is kept, `_economic_event_wrong` refuses
a region the economy doesn't have, and `_economy` then tells the model nothing. The two kinds are offered with the
regions whose conditions hold, and with no others. Two of the economy's checks hold for them too: the scope must be a
region, and the game master has one event a week in all, which a nature record with the source `game_master` counts
toward (as `outbreaks.proposed_since` does). The limits of section 4.1 are the nature rule's.

Chatter may speak of an event the hero could know of: `narration/chatter_lines.py` forbids disasters that didn't happen,
and gets the list of those that did.

## 5. Part C: animal companions

### 5.1 Which beasts

Kind `beast`, not one of a kind, not a region's master, of rank `young` or `normal`, and at most two levels above the
hero at the first try. `beast` is also what `creature_kinds.derived_kind` answers when no word of a creature's name told
it anything, so that answer alone isn't enough: its author wrote the kind, or `matched_kind` finds it in the name and
tags. A stored definition doesn't say which it was, so a launch keeps that beside the kind (`kind_told`); for an older
campaign `matched_kind` is asked again. An author can say `tame: false` for one of these, `tame: true` for one no word
told, or `tame: true` for a creature of another kind (a small drone, say), which is then bought or found and never won
with food. `diet` on a definition is `meat`, `plants` or `both`; one that names none eats either. `large: true` marks
one that doesn't go indoors; every other is small.

### 5.2 Winning one

Every meeting with a creature is an open fight in which nobody has struck yet, a hunt's included, and creatures don't
yield. So the first try is **a way out of a meeting**, beside talking past people and slipping past.

1. **A chance.** No blow has been struck (`ways_out.blooded`), and one of these holds: the beast is passing or
   scavenging (`ecology.encounter_context`), the hero found it by hunting, which the fight's record is told, or it is a
   young one alone. Never one that defends a lair or its young, and never the creature of a site's room: only a defeat
   or a flight clears a room (`exploration._won`), so one let pass would stand there again. Today a meeting is with one
   creature, whatever its group (`groups.GROUPS_MET`). When whole groups are met it is one of them, the lowest in
   level, then by id, and the others go on.
2. **Food and patience.** The act **handle** takes an hour and a day's food for that beast (section 5.3). The check is a
   new kind, `handle`, covered by the skill that covers `notice`, as stealing is covered by sneaking
   (`rules/player/tree.CHECK_COVERED_BY`). Difficulty easy, moderate or hard by its level against the hero's. A full
   success and one at a cost both count; the second uses up another day's food, if there is that much.
3. **The meeting is over with the first try**, whether it succeeded or not: ended as one let pass, with no experience
   and no spoils. `player_state.handling` is written either way, with the creature, its level, rank and affixes, the
   place and the day.
   From then on the beast keeps near that place, and a later try needs no meeting, only the hero there on another day.
4. **Three days.** It needs three successes on three different days (Q-1032), **within seven days of the first try**.
   After that it has gone and nothing is left of the attempt. One beast at a time is being won: a first try with another
   ends the one before, and says so beforehand. A failure loses the day.
5. **A bad failure**, one on a natural 1 or by ten or more, ends the attempt, if its diet isn't `plants`: the beast
   comes at the hero. In a meeting the fight simply goes on, with its foes to move. On a later day it is a new meeting
   in which that creature comes alone, as it was met: its level, rank and affixes (`fight`'s `confront`, with an
   encounter of that one).
6. Striking it, or one of its kind at that place, ends the attempt. A beast out hunting may strike first, one time in
   three (`_start`): then there is blood, and no chance.
7. **It follows** after the third success. The player names it.

Whoever plans the turn decides which rule has it: in a fight **handle** is the fight rule's action, like `parley`, whole
turn and refused once there is blood; it asks `nature/animals` for the check and its changes. With no fight on it is the
mechanic `animal`.

A dog or a hawk can also be bought from a seller of `animals` where the world lists one: it starts with less trust
than one the hero won (Q-1034).

### 5.3 Keeping one

One at a time (Q-1030), besides rides and besides the party's limit. Its row is its own, neither a member of the party
nor a ride: `{id, creature, name, level, trust, place, place_id, hp, max_hp, state, away_until, fed_day, fed_over,
cared_day, won_day}`. Its level is its definition's or the hero's when it was won, whichever is lower, and stays that.

- **Trust** 0 to 100. Won by food: 40. Bought: 25. A day fed: +3. A day of care (the act, 30 minutes, once a day): +4.
  A day unfed: −10. Left behind for more than three days: −3 a day. Struck by the hero: −30.
- **At 0** it goes. That is told, and it may be met again in its grounds.

**Food.** Once a day it eats from the pack: it doesn't use the rides' account, which pays for feed in coin. A day's food
is counted as the hero's is (`survival.nourishment`): 2,500 kcal, one ration, for a large one, and half of that for a
small one.

- **What fits.** Food says nothing today of what it is made of. An item may say `food_of`, `meat`, `plants` or `both`;
  one that says nothing, a ration or any other staple, is `both` and fits every diet. Of what fits it takes only what
  the hero could eat on a journey (`survival._edible`): never a quest's item, never spoiled food.
- **Whole items.** Food in the pack is used up whole, the hero's too. It takes the smallest single item that is enough,
  else the largest first until it is enough. What is over counts toward the next day (`fed_over`) and no further, so a
  ration feeds a small one for two days. If all that fits isn't enough for the day, nothing is taken.
- A try at winning one costs a day's food in the same way, and what is over is lost.

With too little in the pack it finds its own (Q-1064) if it spent the day outdoors and off the road of a settlement: a
meat eater where a creature it could take lives, a plant eater on any ground that can be foraged, neither at a place
burnt in the last 60 days or taken by an event. Otherwise the day is unfed.

**Health** (Q-1063). `hp` is stored and is what it brings to a fight.

- It mends a tenth of its health each night, and another tenth on a day of care. A dressing used in that care mends one
  tenth more. The act `treat` is for people, by their illnesses and wounds, and neither it nor a healer takes an animal.
- At no health it is out of the fight and `away` for three days. It comes back **hurt**, with half its health and 10
  less trust, and mends from there. It doesn't fight below a third of its health.
- It is never killed (Q-1031), as rides aren't. It has no illnesses.

**Where it is.**

| Where the hero goes | The animal |
|---|---|
| Along a road, on foot or riding | Comes along, at the party's pace |
| Into a settlement | A small one comes along; a large one waits at the edge, as a ride does |
| Indoors | A small one only |
| Underground | Comes along, unless its `diet` is `plants` and it is large |
| Onto a scheduled line | A small one comes aboard, at no fare; a large one stays at the stop |
| Told to **stay** | Stays, and is fed only by what it finds |

One that waited joins again when the hero is next at that place. One that waits at the edge of a town comes after the
hero when they go straight on to the next town, and waits at the edge of that one. Left behind means that the hero is in
another place overnight; the three days run from there, for one left at a stop as for one told to stay. If the place it waits at is taken by an event, it goes to the nearest place
that isn't and is found there.

### 5.4 What it does

| Trust | It | Rule |
|---|---|---|
| 25 | keeps watch | A camp's chance of being surprised is halved |
| 40 | tracks | A hunt's search has the upper hand: a new cause in `rolls.EDGES`, "It has the scent" |
| 70 | fights | It stands beside the hero as an `ALLY` (section 5.5) |

Each is one modifier on a rule that exists. Two details of them:

- `exploration.hunt` rolls its die with an empty seed and a first number of its own. The second die of an edge is drawn
  from the seed (`foundation/core/d20.py`), and from an empty one it would be the same number in every hunt. The hunt
  gives it a seed (`hunt_scent|<turn>|<place>`), and shows both dice as other rolls do.
- `wayside.camp_due` already halves its chance for a ward. A ward and an animal together still halve it once.

It doesn't talk, carry, open doors, wear gear, take orders beyond **stay**, **come**, **guard** and **let it be**, or
count as a person anywhere: not for romance, stories, wages or the law. Where the stealth rule counts who is with the
hero, it counts as one more: added in `hiding.difficulty` and `following.difficulty`, not in `routines.with_hero`, which
many rules read as a list of people.

### 5.5 In a fight

Allies today are strangers of one encounter, made from a person's numbers and forgotten when it ends. An animal that
stays needs four things more, and is built last for that reason:

- **Its own row.** `animal_in_fight` makes it from `creature_kinds.numbers_at` at its level, with the health stored in
  `player_state.animal`. It isn't passed through `in_fight_size`: that is how foes are made larger, and an ally isn't.
- **Its health after every turn.** What a blow takes from it is written back as `AnimalChanged` with the turn, as a
  companion's is; a fight broken off or saved in the middle keeps it.
- **Who strikes it.** A foe in every second place of a band strikes the first ally in the list
  (`combat/others.target_of`). With a single animal beside the hero that is up to half of all blows, and it would be
  down in most fights. The animal comes after any people in the list, and a foe turns on it only if it struck that foe
  since the foe's last turn or was told to **guard**.
- **Where it stands.** On `main` allies are outside the squares: they reach and are reached by everyone, and so is the
  animal. [fight-tactics.md](fight-tactics.md) is being built and changes all of this: an `ALLY` gets a square, foes
  choose by `tactics.foe_target`, creatures have a size, a reach and a pace, and an area catches whoever stands in it.
  If it is on `main` first, step 8 uses its rules: `habits.fitted` gives the animal's size, reach and pace from its
  definition, and the rule about whom a foe turns on becomes a reason in `foe_target`, not a second choice beside it.

It gives no experience and takes none, and brings nothing in a fight the hero ran from: it runs too.

**Measured 2026-12-24** (`scripts/rpg_animal_balance.py`, 40 fights at each of levels 4 to 6 against Aurelia's
creatures): its kind's numbers stand as they are, for a beast of the foe's level is worth no more than a grown companion.

| Beside the hero | Fights won | Health lost | Blows aimed at it | Brought down |
|---|---|---|---|---|
| nobody | 0.81 | 0.51 | | |
| one grown companion | 0.94 | 0.25 | 0.30 | 0.00 |
| a sky manta, level 4 | 0.93 | 0.29 | 0.23 | 0.02 |
| the same, guarding | 0.93 | 0.24 | 0.46 | 0.23 |
| an echo wolf, level 1 | 0.84 | 0.41 | 0.11 | 0.18 |
| the same, guarding | 0.85 | 0.37 | 0.27 | 0.82 |

A weak one told to guard against foes of four levels more is brought down in most fights; that is the hero's choice, and
it costs three days and ten trust. In a fight told without a map a lone foe that it struck turns on it in every third
round, in every second when it guards. With a person beside the hero there, only the person is struck, so telling the
animal to guard changes nothing.

## 6. State it changes

A new section `nature`: `events` by id, `burnt` and `burnt_known` by place, and `told`, the day a region's sign of creatures on the move
was last shown (section 3.6). A region's quiet time is read from the ended records, and refuges are in the event's own.
Days are rolled after the last one the world's tick turned (`day_turned`), so nothing keeps the day of the last roll. A quest gets `held_minutes` and `chapter_held_minutes` (section 4.4). The
animal is `player_state.animal`, and a beast being won is `player_state.handling`: `{creature, level, rank, affixes,
place_id, first_day, last_day, days}`, where `days` are those with a success.

| Change | Owner |
|---|---|
| `NatureEventBegan` (the whole record), `NatureEventChanged` (its later times and places, after a situation), `NatureEventKnown` (`known`), `NatureEventForgotten` (45 days on), `GroundBurnt` | `nature`, a step of the world tick. `NatureEventKnown` also from a word, and from what a journey passed |
| `BeastHandled` (the try, its day, the place, how it went), `AnimalJoined`, `AnimalChanged` (trust, food, health, place, state), `AnimalLeft` | The new mechanic `animal` (`session/turn/animals.py`). `rules/nature/winning.py` makes the first, `animals.py` the others. A first try comes through `fight`, a bought one through `trade` (`sold.py`), and a day's food through the world tick |
| `QuestTimeHeld` | `quest` |
| `NatureSignTold` (the region and the day) | `rules/nature/signs.py`, at the turn's end |

Of part A only that last one is stored. The world tick's new step runs after the weather and before the economy, so that an event's
goods count the same day.

**What has to be registered**, and is checked by a test unless it says otherwise:

- the section and its typed model in `foundation/state/sections.py`, `nature_of` in `access.py`;
- the changes in a `changes_*.py` module, their writes in a `reduce_*.py` one;
- each change in `CHANGE_SECTIONS` (`foundation/state/extract.py`), and in `CHANGE_WRITES` with an example;
- the tick's module in `TICK_OWNERS`; `animal` in `PipelineMechanic`, `MECHANIC_OWNERS`, the turn's `_ACTION_TYPE` and
  `_FAMILY`, and `ACTIVITY` in `rules/direction.py`;
- the reading of a typed line for `animal`: the intent prompt, its fixtures and its cards;
- `handle`, the check of section 5.2, in `CHECK_KINDS` as well as in the table that says which skill covers it. That
  opens it to everything that names a kind of check, which is welcome: wayside cards, story packages, a quest's layers,
  belief's rites and the skill trees the model writes. What helps **every** check is recognised by its list being all of
  `CHECK_KINDS` (`held_abilities.helps_words`), so an ability held from before would lack the new kind: the upgrade adds
  it to each stored list that held all the others;
- `handle` as an ordinary check, asked for by a card or a story when no animal is being won: it rests on wisdom
  (`_RESTS_ON` in `rules/checks.py`, where a kind without an entry is an error), and `_consequence` gets a branch for it
  with neutral lines, like `medicine`'s, or it would end as a search does. One typed at a beast that can be won goes to
  `animal`, as `medicine` aimed at a patient goes to care. Four lists written by hand name the kinds too: `CHECK_WORDS`
  (`rules/held_abilities.py`), the web's `CHECK_KINDS` (`rpgPlaySectionBasics.ts`), and the prompts of
  `narration/game_master/director_call.py` and `story_call.py`;
- `handle` among the fight's actions, and with those that end once there is blood;
- `flood` and `wildfire` in `events.NAMES`, `disaster` in `events.SOURCES`, `flood` in the `Cause` of `rules/places`;
- a node for `rules/nature/{ranges,course,hits,animals}.py` in `scripts/rpg_system_map_rules.py`, and rows in
  `rules-coverage.md`.

Rolls are seeded and named by purpose; nothing reads the wall clock.

## 7. What the narrator is told

- The sign, the stage and what is closed, as the hero knows it. Never the end day, the next place (a situation's own
  card aside, section 4.5) or a chance: the
  record holds the whole course, so what goes into the prompt is picked field by field, never the record.
- That a creature is on passage, or gone, with where only if the hero knows it.
- The animal: its name, kind, whether it is at the hero's side, hurt or hungry, and its manner toward the hero in one
  word made from its trust. It has no lines to say.
- Claims are checked as others are: a flood, a closed road or an animal the state doesn't have is a claim to refuse.

## 8. The web side

- **Map:** marked stretches for known events, the closed road with its reason and the way round, burnt ground. The
  server leaves out what the hero doesn't know; the page never gets it. That goes for names too: a place they have
  never heard of isn't marked, nor a road unless they can name both its ends.
- **The fight's cards:** **Handle**, with its food, on a beast that can be won, for as long as no blow has been struck.
- **Around you:** signs; **Handle** at the place of a beast being won, with the day it stands at and the days left.
- **Party panel:** the animal's card, with stay, come, guard, care and let go.
- **Bestiary:** the grounds by season, for a creature the hero has met.
- **Settings:** the row for floods and wildfires.

Generated API contracts, component tests and CSS go with each.

## 9. World Forge, the editor and bundles

- Creature definitions take `grounds` (the drafts said `moves`, which fight tactics took for how a creature stands),
  `follows`, `tame`, `diet` and `large`, and a launch writes `kind_told` on each (section 5.1); items `food_of` (see
  below); places take `floods` and `downstream`, roads `floods`. The launch checks refuse a season, region, place or
  creature that isn't there, a `follows` of two steps, a `downstream` that comes back to where it began, and a creature
  whose `grounds` leave it nowhere to live.
- `food_of` reaches a campaign only if `published_items._item` copies it: it names every field it keeps. The game reads
  it from the world's item, as it reads kcal. `gear_items.KEPT_FIELDS`, `gear_kit.py` and `economy/trade.py` name
  fields too and are gone through with it. A test follows the field from a bundle to the food in a pack.
- World Forge proposes `grounds` for beasts where the world has seasons that differ, and the same checks read them.
- **Animals for sale.** `price_meals` is what a beast costs, in the world's own median meals: a seller of animals has one
  of each kind that is priced. `bred` marks a kind that is only ever bred and sold: it runs wild nowhere and is met
  nowhere. Both are the author's, and neither may be a person or a creature that is one of a kind.
- Bundles carry the new fields through export and import. One without them imports as it does now.
- The shipped worlds get one to three entries of `grounds` each, and `floods` and `downstream` on the places by water.
  Their beasts get `diet` and `large`, and their food `food_of` where it is plainly one or the other. No world's names
  go into code.
- **That is content to be written, not only marks.** By their atlases, Aurelia has flood ground at one place alone, a
  mountain pass whose setting reads as coast (it gets `floods: false`), and wildfire ground at three. Vesper-9 has its
  docks (its other quay is written as a ruin, and needs the mark) and stays without wildfires. The Market Road has no
  atlas of its own, only what its lore implies; its places are gone through in step 3. The river side of Aurelia's river
  town and Vesper-9's quays are the first to be marked. Where a mark would sit on a whole town, the author gives the
  river side a place of its own.

## 10. Old campaigns

A new document version (80) adds the empty section. Floods and
wildfires read **Off** in a campaign from before, as sickness did, and can be turned on. Creatures move only once the
world's definitions have `grounds`; a running campaign has its own copy of those, so its creatures stay as they were.
Taming works at once.

## 11. Build steps

| Step | What | Useful alone because |
|---|---|---|
| 1 | `ranges.py`: seasonal grounds and passage, behind `lives_at`; the callers' table; checks; `grounds` in the shipped worlds | Winter is a different hunt from summer |
| 2 | Signs and `whereabouts` by season; bestiary | The player can learn it |
| 3 | The event core: the record with its whole course, the daily roll and the turn's `Ahead`, signs, what the hero knows, the setting, the narrator, `floods` in the shipped worlds. **It closes nothing yet**, and says nothing of closed roads | The land has weather with consequences to read |
| 4 | The consequences, together: closed roads for every caller in section 4.3, stops, the way out, quests' time, trade, the economy kinds, driven creatures, burnt ground, the map | The consequences are felt |
| 5 | Situations, `needs` on cards, word, the game master's proposal | There is something to do about it |
| 6 | Settlements reached, through `rules/places/causes.py` | Towns are part of it |
| 7 | Handling and keeping an animal: trust, food, health, where it is; watch and tracking; the card | A companion without a fight rule |
| 8 | The animal in a fight | The last part, and the one the balance run must see |

Step 4 isn't split. A road closed for the walker and open for the train, or a flood that a caravan crosses, is worse
than none.

### Scenarios for the playthrough suite

1. A herd's grounds before, on and after its day of passage; a hunt finds it in the new region and not the old. No
   passage when a season begins with the same grounds.
2. A quest wants three wolves and winter comes: they are still to be found. A fire takes their forest: they are at a
   refuge.
3. 30 hours of rain in 72 and the seeded roll hits: sign, height, after, end, each at its minute, and the same record
   when the hero stays and ten days pass in one turn or in twenty, and from the turn's `Ahead` before they pass. A
   journey over three regions and two midnights: the rows each road was asked against are the rows written.
4. A flood closes one of two roads: travel takes the other. It closes both: a crossing, slow, with a check, and in the
   same hour a caravan and a word don't cross.
5. A flood the hero hasn't heard of: the planner, "Available routes", the roads line and the map show the road as open;
   the journey stops before it, or takes the other way from there, and the road is known from then on; the same for a
   journey of one road. Heard of and never seen again: believed for five days, then planned with again.
6. A scheduled line meets a flooded stretch, waits and says why, and the hero knows. One that goes by water runs. One
   that leaves an hour before the road closes neither waits nor hints at it. A cab goes round, or doesn't set out.
7. A wait of three days in which a flood is rolled and reaches its height: it stops at that minute. The same with a
   grave illness that begins earlier: it stops there, and once only. A journey of four days in which a flood is rolled
   on the first and closes its last road on the second: it stops at the place before that road, never between places.
8. A sleep begun two hours before the place is taken: cut short, with its share of the night. Six hours of crafting
   begun then: finished, not refused and nothing said beforehand if no sign was seen, and in a fire one blow for the
   four hours after.
9. A quest with 48 hours behind a closed road for 30: it fails 30 hours later than it would have. The same for a
   story's stage; its next chapter starts with nothing held. One with a second way in the open: not held. One way that
   needs a word with somebody here and a place behind the water: held.
10. A flood in a region with a bad harvest: food is at the worse of the two figures.
11. A dry week and a proposal of a flood from the game master, also sent in as an economic event: refused both ways.
12. A wildfire in a burnt or controlled region, in `winter`, or in a campaign's first 7 days: none.
13. A situation won: the event ends a day sooner. A flooded ford in a drought: never drawn.
14. Three days of food within seven, a failure between; the same with the third on the ninth day: gone. A strike: gone.
15. An animal unfed until it leaves; one that finds its own food; one hurt in a fight, back on the fourth day with half
    its health, and mending.
16. A large animal waits at a town's edge through a visit of two nights and joins again.
17. A campaign from before: no events, no change to any creature's grounds.
18. The hero on a spot of the ford road when it closes: they can go on to either end, and can't sleep there.
19. A town with a tavern by its square, a cistern under it and no open country: nothing is ever taken, no lane closes.
20. A settlement reached by a wildfire: one building damaged or shut, none ruined, also where the one picked was
    damaged already, no `fire` in the economy, and none hit twice on a day of siege.
21. A quest's wolves, whose forest burns with no refuge near: still at their forest.
22. A wolf met passing, one scavenging by a road, one found by a hunt, each before a blow: **Handle** is there, the
    meeting ends with it, and the next day's try needs no meeting. One defending its lair, one in a site's room, one
    that struck first, and any after a blow: it isn't.
23. A failure on a natural 1 with a wolf met passing: the fight goes on. On the second day: the same wolf comes, alone,
    with the rank and affixes it had, and the attempt is over. Once groups are met, a pack of three: one is being won,
    the other two are gone.
24. Four rations and a small animal: eight days fed. A large one: four. A pack with one snack: nothing is taken from it.
25. A road in its days after that the hero hasn't heard of: the planner gives its ordinary time and the walk takes twice
    that.
26. Eight turns of half an hour at a burning place cost what one of four hours does.
27. A creature no word of whose name told a kind, stored as a beast: can't be won until its author says so.

Gates: the RPG Python suites, the playthrough suite, the published-world golden, the balance run (steps 4 and 8), and
the narration, intent and latency gates for steps 3 and 7. Two times are measured, in steps 1 and 3:

- `lives_at` is asked for many creatures at many places; what `ranges.py` adds must not show in a turn's overhead.
- A look **back** over 10 days (snow before a thaw) can't use a region's stored checkpoint, which stands at the last commit: it walks from
  the campaign's start. The walk is remembered while the process runs, so the first turn after a restart in a long
  campaign is the one to measure. If it shows, the nature step keeps a point of its own 15 days back.

Measured 2026-12-24 on the three shipped worlds' launches: one `lives_at` takes 23 to 31 microseconds, so a table of
every creature at every place takes 1 to 4 milliseconds. The first look back over 10 days in a campaign of 1,500 days
takes about 50 milliseconds, once after a restart, and 0.3 after that. No point of its own is kept.

## 12. Questions for the owner

The owner decided all of them on 2026-12-24, as recommended.

An outside review agreed with every recommendation from Q-1024 to Q-1034 and proposed Q-1059 to Q-1064. The last two
came from the next review.

| # | Question | Recommendation, taken |
|---|---|---|
| Q-1024 | May a flood or fire close a road, where weather never does? | Yes, at its height only, and never the hero's last way out |
| Q-1025 | May an event kill people? | No, neither named people nor unnamed ones. It takes roofs, goods and days. A death nobody caused or could prevent is a poor story |
| Q-1026 | How often, and in which campaigns? | A setting: Off, Rare, Normal, Often. Normal aims at about one near the hero in 60 to 90 days. New games by difficulty, old campaigns Off |
| Q-1027 | Which kinds first? | Flood and wildfire. Drought and snow slides can follow on the same record |
| Q-1028 | May a flood or a wildfire damage a settlement's buildings, by the rule that war and fires use? | Yes: one, or two in a town or a city, shut at worst and never ruined, whatever state it was in before. A spared place is damaged at worst, as by every cause |
| Q-1029 | Do creatures move where the author wrote nothing? | No. A guessed migration would contradict somebody's lore |
| Q-1030 | How many animals at once? | One. It is a companion; a pack of them is a build |
| Q-1031 | Can the animal die? | No. It is hurt and comes back, like rides |
| Q-1032 | How long does taming take? | Three successes on three days, within a week. One roll would make it a pickup |
| Q-1033 | Does it fight? | Yes, from 70 trust, as an ally with its own numbers |
| Q-1034 | Can animals be bought, and can an author allow other kinds? | Yes to both. A city world has no woods, and may have a small machine |
| Q-1059 | How does an event spread? | A flood down the water, where the author wrote it, else to water ground next to it; a fire to what can burn. Along any road alone, a flood would climb a hill |
| Q-1060 | Which regions roll for events? | The hero's and those one road away. Events elsewhere would be noise and cost time each day |
| Q-1061 | Where do driven creatures go? | To at most two wild places nearby, at half weight, never into a settlement |
| Q-1062 | How does the hero learn of an event far away, and how long do they believe it? | By word that reaches them, or by coming to it. The planner doesn't give away a closure they haven't heard of. They believe one until they see or hear otherwise, and no longer than the longest flood or fire lasts, with the day shown |
| Q-1063 | In what state does a hurt animal come back? | With half its health after three days, and mending a tenth a night |
| Q-1064 | May the animal find its own food? | Yes, outdoors, where its diet and the ground allow. Otherwise a long journey in the wild would punish having one |
| Q-1073 | May a flood run on into the next region? | Not at first. It would need two records' worth of state for something most players would never notice |
| Q-1074 | Are other dated things held behind a flood: a pilgrimage, a court's day, a debt? | No. Only quests, whose failure the player would see as the game's fault. The others can be met late, by their own rules |

## 13. How we know it works

- Over 100 seeded campaign years in each shipped world: events per year near a hero in a region with ground for them
  inside the band Q-1026 names, none in a region without, none without its sign stage, and no hour in which the hero
  can't leave.
- Every creature with `grounds` lives somewhere on each day of the year.
- No place where others live has encounters that weigh more than double because of driven creatures, a quest's creature
  aside (section 3.3).
- A reader who sees only the scenes of a sign stage says what is coming in at least 8 of 10.
- No response of the server names an event or a closure the hero doesn't know.
- The balance run: danger per hour within its band with an animal at 70 trust, and with creatures driven out.

## 14. Out of scope

- Populations: numbers hunted down, breeding, extinction, food chains beyond `follows`.
- Fires inside towns that begin there (building-and-places.md); fire as a weapon or spreading on the fight's map
  (fight-tactics.md).
- Hibernation, earthquakes, eruptions, storms at sea.
- Riding a tamed beast, breeding, training tricks, an animal that grows in level, animals' illnesses, an animal's own
  story.
- Animals kept by other people, beyond what a scene says.
- Holding a pilgrimage's days, a court's day or a debt for a flood (Q-1074).

## 15. Relation to other notes

| Note | How |
|---|---|
| [weather-and-seasons.md](weather-and-seasons.md) | Reads its fronts and climates; changes neither |
| [enemies.md](enemies.md) | `lives_at` stays its rule; this gives it the day's grounds |
| [encounters.md](encounters.md) | A card may say what it `needs` of the land |
| [building-and-places.md](building-and-places.md) | Owns town fires and every building's condition; its `causes.hits` reads one source more, with the cause `flood` |
| [travel-modes.md](travel-modes.md) | `road_open` gets one answer more, and a line waits for it; rides are unchanged |
| [disease-and-medicine.md](disease-and-medicine.md) | Its stop for a grave illness is unchanged; an act stops at whichever comes first |
| [quests.md](quests.md) | A quest's time can be held |
| [news-and-reputation.md](news-and-reputation.md) | Carries an event as it carries an outbreak; hearing it makes it known |
| [party.md](party.md), [fight-tactics.md](fight-tactics.md) | The animal is an ally and no member; where everybody has a square, so has it |
| [professions.md](professions.md) | Built; its grounds read `burnt` |
| [world-economy.md](world-economy.md) | Two event kinds and a source, by the outbreaks' pattern, and losses that don't multiply |
