# Reviews of Living nature

What each review of [living-nature.md](living-nature.md) found and what was done about it. The plan alone says what is
to be built. Section numbers are the plan's, as the draft that was read had them.

## First draft, 2026-12-23

**Outside design review, handed over by the owner (2026-12-23).** Verdict: keep the design and its direction, but don't
build from the first draft. It agreed with every recommendation from Q-1024 to Q-1034. Its points were lettered A to F,
and each was checked in the code before the plan was changed.

| Review point | Second draft |
|---|---|
| A. A road closed by an event reaches some callers of `road_open` and not others; the last way out must be the hero's alone | Taken. `closed_by:` isn't the `closed:` that scheduled lines, the search for what blocks a way and the closure's line look for, so a train would have run through a flood. A table of who asks and what changes; closures hold for road, track and rail; the way out is in the hero's travel and not in `road_open` (sections 4.3 and 4.4) |
| B. "The turn stops there" has no rule: health's stop knows only waits and journeys, and a journey ends only at a place | Taken. Exact minutes in the record, a table by act, the earlier of nature's and health's stop, one second resolving (section 4.4) |
| C. The new state and mechanic aren't fully registered | Taken: the whole list (section 6) |
| D. The economy multiplies events, so "the worse of the two" isn't what would happen | Taken: the worst figure alone among `flood`, `wildfire` and `bad_harvest`; a town's `fire` stays apart (section 4.3) |
| E. Fire and flood spread alike, along any road, and creatures are driven to every neighbour | Taken: water runs `downstream`, fire goes to what can burn; at most two refuges at half weight (sections 3.3 and 4.2; Q-1059, Q-1061) |
| F. The animal's life isn't complete: health, food, where it goes, and its part in a fight | Taken: `max_hp`, mending, how it comes back, diet and finding food, a table of where it goes, and a section of its own for fights (sections 5.3 and 5.5; Q-1063, Q-1064) |
| The seven days of taming run from the last success, so an attempt can go on for weeks | Taken: seven days from the first (section 5.2) |
| The flooded ford can still come in a drought | Taken, in another place than expected: there is no such card in the code. The game master casts cards ahead, so a card gets `needs` (section 4.5) |
| Where the hero's knowledge of an event is kept isn't said | Taken: `known` on the record, written by seeing and by word (section 4.4; Q-1062) |
| Every region the hero has ever been in would roll daily | Taken: theirs and those one road away (section 4.1; Q-1060) |
| Say whether the Weather setting turns events off | Taken: it doesn't (section 4.1) |
| Use the calendar's own season ids | Taken (sections 3.1 and 4.1) |
| No unnamed deaths either | Taken as the recommendation of Q-1025 (sections 2 and 4.5) |
| A build order of seven steps, with no half-made closures | Taken in substance: step 3 closes nothing and step 4 isn't split. Eight steps are kept, since settlements wait for another plan (section 11) |

Found while checking, beyond the review:

- `economy/routes.conditions` never asks `road_open`. The first draft said that trade would follow by itself.
- `events.fold_event` would have let the game master start a `flood` in the economy with no record behind it, and a
  kind with `words` would have let a pressure do the same.
- Carriage, wood and forage, which the first draft took from, aren't groups of goods in the economy.
- A region's fronts begin with the campaign, and asking for an earlier minute is an error. Fourteen dry days can't be
  shown in a campaign's first fourteen.
- A look back can't use a region's stored checkpoint, so it walks from the campaign's start. It is now measured.
- Fronts are as fixed ahead as behind. The whole course can be worked out when an event begins, which makes most of
  the stops of point B a matter of reading the record.
- The planner would have given away closures the hero had never heard of.
- Nothing said which of a place's roads close.
- A creature would have gone on passage each time a season began, also between two seasons with the same grounds.
- A quest's time is counted from the minute it was taken up, so adding hours to it needs a change of its own.
- A foe in every second place of a band strikes the first ally, so an animal beside the hero would have taken up to
  half of all blows.

It isn't known what the review itself read of the code. World Forge's prompts, the bundles' export and import, and the
web components were not checked for this draft, and nothing was run. The second draft hasn't been reviewed.

## Second draft, 2026-12-23

**Claude review, round 1 (2026-12-24).** Verdict: not satisfied, for seven major points. It read the code and ran
nothing.

| Review point | Third draft |
|---|---|
| A1-1, major. An act stopped by an event is resolved a second time from a minute the tick hands back; for a journey that means a stop in the middle of a road | Taken, by another way than a second stop: the course can be worked out ahead, so every act of hours asks `events_until` before it is resolved, and a journey gets no minute to stop at (sections 4.2 and 4.4) |
| A1-2, major. The planner, "Available routes" and the roads line would give away a closure the hero hasn't heard of, and nothing says how long an old closure is believed | Taken: `known` holds places and roads with the minute each was learned, how each is learned is a table, one check `as_known` serves everybody who plans or tells, and a closure is believed for its kind's longest height (sections 4.3 and 4.4; Q-1062). The warning no longer names roads that will close |
| A1-3, major. A hero on a wayside spot of a closed road can't leave it | Taken: they can go on to either end; the spot counts as taken for staying (section 4.4) |
| A1-4, major. Land is guessed for every place, so taverns, cellars and lanes would flood and burn | Taken: only open country with land of its own can be taken, and only a road of the country can close or counts (sections 4.1 and 4.2) |
| A1-5, major. What reaches a settlement doesn't fit the rule for buildings that is now on `main` | Taken: one more source in `causes.hits`, with its count, steps and cause, and no `fire` in the economy (section 4.6; Q-1028) |
| A1-6, major. A quest has two clocks, and "the event alone keeps the hero from it" isn't defined | Taken: both clocks, and a rule for when a step is held (section 4.4) |
| A1-7, major. A flood that runs into the next region needs that region's record too | Taken: it stays in its region at first (section 4.2; Q-1073) |
| A1-8, minor. Rain during the smoke could end a fire before its height | Taken: counted from `high_from` (section 4.2) |
| A1-9, minor. The economy's checks would refuse a proposal before it is sent on | Taken: sent on first, with the two checks that hold for it named (section 4.7) |
| A1-10, minor. A quest's creature "gets at least one" refuge where there is none | Taken: it then stays at its ordinary grounds (section 3.4) |
| A1-11, minor. Callers of `lives_at` missing from the table | Taken: `site_ending`, `designs`, `wayside_call`, and a line of its own in `not_met_here` (section 3.5) |
| A1-12, minor. Nothing says where a slow road is slow | Taken: in `ways.edge_minutes`, for the ground's ways (section 4.3) |
| A1-13, minor. Roads without an id, and trade over a road that is also a boat's way | Taken (sections 4.2 and 4.3) |
| A1-14, minor. "A day sooner" leaves the goods event and later places as they were | Taken (section 4.5) |
| A1-15, minor. The fight as `rpg-fight-tactics` builds it, and `handle` in `CHECK_KINDS` | Taken (sections 5.5 and 6) |
| A1-16, minor. Old versions, a broken table, a passage with no pair of regions | Taken: version 75 and the next free one, the table, section 3.2 |

Found while checking, beyond the review:

- Fronts, seed and records are all known when a turn begins, so no event of a turn has to be found out afterwards. That
  removes the second resolution altogether, and with it the question which of two stops is the earlier.
- An act of days rolls the regions of the turn's start, also when it ends elsewhere. The draft didn't say so.
- A pilgrimage, a court's day and a debt also run on behind a flood. They are left so, as a question (Q-1074).

It didn't check rides beyond the waiting line, the inside of `outbreaks.daily`, prompts, the web, World Forge's prompts,
bundles, or what a launched campaign's places say of their land. Nor did it measure the look back of 14 days.

## Third draft, 2026-12-24

**Claude review, round 2 (2026-12-24).** Verdict: not satisfied, for two major points. The sixteen points of round 1 are
closed. It read the code and ran nothing.

| Review point | Fourth draft |
|---|---|
| A2-1, major. `events_until` is asked with different copies of the campaign within one turn, so the rows a journey was asked against may not be the rows the tick writes | Taken: one `course.Ahead` for the turn, made from the campaign as the turn found it, asked by everyone and extended when the turn gets longer; the tick writes its rows and rolls nothing (section 4.2, scenario 3) |
| A2-2, major. Refusing an act that has no rule for being cut short gives the event away, and would be the usual case | Taken, the first of the two ways it offered: such an act is finished, and the hours after cost what staying costs. Only what the hero knows refuses or warns (section 4.4, scenario 8) |
| A2-3, minor. "Never ruined" fails for a building that is damaged already | Taken: `Hit` gets a worst condition (section 4.6, Q-1028, scenario 20) |
| A2-4, minor. Which quests are held, in six details | Taken: `hero_ways`, any place cut off closes a way, which conditions have a place, where a person is, only the closed minutes, the chapter's share dropped by `QuestChapterAdded`, and the journal's line named as new (section 4.4, scenario 9) |
| A2-5, minor. The check against the truth is a new one, needed in both ways of travelling; a cab asks no road; what is found must be known at once | Taken (sections 4.3 and 4.4, scenarios 5 and 6). A cab asks as a line does and not road by road: for its whole way, when it comes |
| A2-6, minor. The way out: offered by belief, checked by truth | Taken (section 4.4) |
| A2-7, minor. "Nobody sleeps or camps" has two exceptions | Taken: a hero who drops from exhaustion, and a road entered before (section 4.4). The second costs nothing, since the event is at the road's end and not along it |
| A2-8, minor. The shipped worlds have hardly any ground, and "land of its own" is true of every place at launch | Taken: said so, `floods: false` beside `true`, what is to be written for each world, and targets only where there is ground (sections 4.1, 9, 11 and 13) |
| A2-9, minor. A situation can't spare a building that isn't picked yet | Taken: one hit fewer in the event's row for the settlement (section 4.5) |

Found while checking, beyond the review:

- A scheduled line asks about each road of its leg at the minute it would get there. For an event that would make it
  wait for a flood nobody can know of. It asks for the minute it leaves, for the whole leg.
- The rows have to be written before the economy's day and the buildings' day read them, so the nature step is the
  first of the day's turn-over.

It didn't check the texts of news and caravans, whether something that comes due inside the tick can add a place or a
road, the exact terrain of the Market Road's places, or parts A and C in depth.

## Fourth draft, 2026-12-24

**Claude review, round 3 (2026-12-24).** Verdict: not satisfied, for two major points, both in part C. The points of
round 2 are closed. It read the code and ran nothing.

| Review point | Fifth draft |
|---|---|
| A3-1, major. There is no moment at which a beast can be won: every meeting is an open fight, creatures never yield, and breaking away leaves nothing behind | Taken: the first try is a way out of a meeting before any blow, it writes the attempt whether it succeeds or not, and later tries need no meeting; what a bad failure is (section 5.2, sections 6 and 8, scenarios 22 and 23) |
| A3-2, major. No food says what it is made of, and food is used up whole | Taken: `food_of`, with everything unmarked fit for all; a day's food in kcal; whole items, with what is over kept for one day (section 5.3, section 9, scenario 24) |
| A3-3, minor. The turn's `facts` are made after the resolution, so `Ahead` can't travel with them | Taken: made before `resolve_turn` and passed by name (section 4.2) |
| A3-4, minor. The planner reads the doubled time of a slow road and gives the event away | Taken: by belief for the planner, by truth for the walk (sections 4.3 and 4.4, scenario 25) |
| A3-5, minor. The cap on driven creatures has nothing to hold to in an empty place; weights are small whole numbers | Taken: when it holds, thousandths, and the place handed in (section 3.3) |
| A3-6, minor. Which hours of staying are paid for | Taken: every fourth hour since the place was taken, waits, time away, a camp attacked the same night (section 4.4, scenario 26) |
| A3-7, minor. The second die of a hunt's edge would always be the same | Taken: a seed of its own, a new cause, shown; ward and animal halve once (section 5.4) |
| A3-8, minor. "Beast" is also the answer for a creature no word told | Taken: only a kind that was written or matched counts (section 5.1, scenario 27) |
| A3-9, minor. A new kind of check opens more doors than the plan said | Taken, and welcome (section 6) |

Found while checking, beyond the review:

- An ability that helps every check is known by its list holding all the kinds, so one held from before would lack the
  new one. The upgrade adds it.
- There is no search for somebody's trail in the code. The animal helps a hunt, and nothing else.
- `treat` works on people and their illnesses. It doesn't take an animal; a dressing is used in the animal's own care.
- The stealth rule does count companions beside a hiding hero, so the animal's one more there stands.

It didn't check the balance of the numbers, section 5.5 against the fight-tactics branch, `treat` on an animal, the
search for a trail, whether an authored consequence can start an economic event past `fold_event`, the web side, or
every quest the worlds ship.

## Fifth draft, 2026-12-24

**Claude review, round 4 (2026-12-24).** Verdict: satisfied. The points of round 3 are closed. It left nine minor
points, each checked in the code before it was taken. It read the code and ran nothing.

| Review point | Sixth draft |
|---|---|
| A4-1, minor. `handle` as an ordinary check has no ability it rests on and no outcome of its own, and four lists name the kinds by hand | Taken: wisdom, a branch with neutral lines, where a typed one goes, and the four lists (section 6) |
| A4-2, minor. An animal could eat a quest's item | Taken: only what the hero could eat on a journey (section 5.3) |
| A4-3, minor. A beast in a site's room, let pass, doesn't clear the room and would stand there again | Taken: never the creature of a site's room (section 5.2, scenario 22) |
| A4-4, minor. There are more ranks than elder and alpha | Taken: only `young` and `normal` (section 5.1) |
| A4-5, minor. No group is met today, only its first creature | Taken: the rule for a group begins when groups are met; scenario 23 is split (section 5.2) |
| A4-6, minor. The beast that comes back needs its rank and affixes; one out hunting may strike first | Taken: both kept in `handling`; once it has struck there is no chance (sections 5.2 and 6, scenario 22) |
| A4-7, minor. `food_of` would be dropped at launch, since published items copy named fields only | Taken: the places that name fields, and a test from bundle to pack (section 9) |
| A4-8, minor. Section 13 asked for more than the cap gives | Taken: where others live, a quest's creature aside (section 13) |
| A4-9, minor. The game master's own code stops the two events before `fold_event` sees them | Taken: the three places are named (section 4.7) |

Found while checking, beyond the review:

- The planner keeps road times; "known to be slow" has to be part of the key (section 4.3).
- The animal's one more in stealth is added in the two difficulties, not in the list of people beside the hero
  (section 5.4).

It didn't check the balance of the numbers, the timetables of scheduled lines, whether a boarding time could give a slow
road away, bundle code beyond the fields of items and creatures, `habits.fitted` on the fight-tactics branch, the two
timings of section 11, or section 9's counts against the shipped worlds. The sixth draft wasn't read again: it only
takes the reviewer's own points.

## The build, 2026-12-24

**Claude review, round 1 (2026-12-24).** Verdict: not satisfied, for two major points. It read the branch from its base
to step 8 and ran small checks of its own. Every point was checked in the code before it was taken.

| Review point | What was done |
|---|---|
| N1-1, major. A large animal that waits at one town stays there when the hero goes straight to the next, and a line then leaves it at the wrong one | Taken: it comes after the hero to the edge of the next town (`animals.comes_along`, section 5.3) |
| N1-2, major. "The boy from the roof", "the drover's daughter" and "the drover's son" are people a hero may court, with nothing that says they are grown | Taken: a courier, a sister and a brother; a test keeps children's words off these cards |
| N1-3, minor. The crossing's check was made for a hero who stopped before the far end, and took the place of the journey's other rolls | Taken: once for each time they set out, with lines of its own for part of the way; the rolls stand beside the others (section 4.4) |
| N1-4, minor. The map's words named places the hero has never heard of | Taken: such places and roads aren't drawn, and a road is spoken of by the ends they know (section 8) |
| N1-5, minor. Burnt ground went off the map 45 days after the fire, though it is burnt for 150 | Taken: `burnt_known` (sections 4.3 and 6) |
| N1-6, minor. An animal left at a stop bore one night less than one told to stay | Taken: the same three (section 5.3) |
| N1-7, minor. Looking for a creature told of a fire the hero knew nothing of | Taken: why it is gone is said only where they know, or stand on the burnt ground |

Found while checking, beyond the review:

- One left outside a roof far from where it last was now waits at the nearest place it can be.
- A situation's card may name the settlement an event is heading for. The plan now says that this is meant (section 4.5).

It didn't check the dice a player rolls themselves for a try with food, giving up one beast for another from card to
end, the sixty minutes of a failed try when the beast turns, whom a foe strikes in a text fight, what a journey costs
to work out twice, or undo.

**Claude review, round 2 (2026-12-24).** Verdict: satisfied. The seven fixes hold. It looked at what it had left out
of round 1 and found it right: the dice of a try with food, giving up one beast for another, the hour of a try that ends
in a fight, a journey worked out twice (no cost it could measure) and undo, by reading.

| Review point | What was done |
|---|---|
| N2-1, minor. Smoke seen over a place later counted as knowing that it burnt | Taken: a sign alone teaches nothing of burnt ground (section 4.3) |

It also noted that in a text fight an animal told to guard is struck only while no person stands beside the hero, which is
section 5.5's choice, now said there.

It didn't run the playthrough suite, the goldens, the mechanic owners, the balance run or anything on PostgreSQL, and
didn't check narration takes, the web side in a browser or the model gates. The fix of N2-1 wasn't read again.
