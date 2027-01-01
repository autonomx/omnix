# Reviews of Towns and homes

What each review of [towns-and-homes.md](towns-and-homes.md) found and what was done about it. The plan alone says what is to be built. Section numbers are the plan's, as the draft that was read had them. Codex had no usage left until 20 January 2027, so a Claude agent alone reviews this plan.

## First draft, 2026-12-31

**Agent review, round 1 (2026-12-31).** Verdict: not satisfied, for four blocking and eleven major points. It read the code and ran nothing.

| Review point | Second draft |
|---|---|
| A1-1, blocking. Most readers of a home are left out: whose place it is, who sleeps there, who is met, robbed or cared for there are read from written days and places | Taken: 4.4 is new. One resolver for the step at home, a table of every reader and what it gets, `residents` on the row, one owner of the authors' fields |
| A1-2, blocking. A home can't be a building raised in play: only the next number is accepted, what is taken down is final, and `came_in_play` means several things | Taken: a change of its own, `HomeOpened`, and a mark of its own for public grounds; 4.3 says what each existing question answers for both. Public grounds are there before the people are ordered (3.4) |
| A1-3, blocking. The plan is fixed before the people exist, and yet sets their workshops | Taken: the plan has house lots that belong to nobody, some of which can take a workshop (3.2, step 6). Who uses one is in `dwellings`. 4.1 says when homes are given out, what is told before, and what happens to those who come later |
| A1-4, blocking. In a town with the old plan sixteen lots don't do for the households and the hero's plots | Taken: 4.1 holds back what the hero may still build; the rest of the people live in lanes the map doesn't show; whoever hands out lots reads `dwellings` (4.2) |
| A1-5, major. A town's map can be seen before the first arrival | Taken: 3.3, the same maker, unsaved; the first town at launch |
| A1-6, major. The turn has maps of its own | Taken: 3.3, both get the town from one function. T1 names the file |
| A1-7, major. Townspeople's visits and the hero's knock need the house, not a place | Taken: a visit keeps the door, `Whereabouts` gets a field `door`, and calling on each other opens nothing (4.3, 4.4) |
| A1-8, major. A house that is a place gives another evening than one that isn't | Taken: 4.4, one rule for minutes and one for each reader, and a test that plays the same week both ways. That burglars and fire reach houses the hero never entered is asked: Q-1255 |
| A1-9, major. The room gives away from the street what the hero mustn't know | Taken: 5.1 and 4.6, a plain house until the hero has been inside |
| A1-10, major. The room changes when the house becomes a place | Taken: 5.1, seed from settlement and door, size from the lot |
| A1-11, major. "Asked in lasts for that visit" is kept nowhere | Taken: 4.5, the law's row for a visit, with the manner `asked`, and when it ends |
| A1-12, major. A place can't become a number again | Taken: it never does. At 200 only the hero's own going in opens more (4.3) |
| A1-13, major. "Not listed among the ways" has several readers | Taken: a mark on the road and one function for all of them (4.3) |
| A1-14, major. The hero's own household has a home already | Taken: 4.1 |
| A1-15, major. The atlas has no sides, a mine is a site of its own, and some terrains are missing | Taken: 3.2, step 1, a table of what is needed and where it comes from |
| A1-16, minor. The model may draw a plan for any place with a description | Taken: 4.3 and 5.2 |
| A1-17, minor. The count of people includes the author's, and density changes it | Taken: 3.1. A district has a row of its own (6) |
| A1-18, minor. Q-1160 was open | Settled: the owner has decided it as this note reads it |
| A1-19, minor. The ground at the edge has no lot numbers | Taken: 3.1 |
| A1-20, minor. "No two alike" depends on the order of arrival | Taken: worked out for all towns of a world by id (3.2, step 3) |
| A1-21, minor. Authors' people without a written day | Settled by the order: own time's step 0b gives them days before homes are given out (section 9) |

Cases it asked about, now answered in 4.1 and 4.2: more households than houses, a household larger than any house, two that want the one empty house, a hero who buys first, a child without kin, a home that burns with people in it, a town whose map its author drew.

Found while checking, beyond the review:

- The count of open lots in 3.1 didn't fit its own rule (twice the plots). Corrected, with the totals.
- The pixel view's plan had moved on: it takes a town's size from the map, and asks whether T0 and T1 may go before it (its Q-1247). Section 7 is written anew.

It didn't check the web map at other sizes, how many people the authors wrote in each town, times and sizes, the game master's prompts, and the full bodies of `crime/discover`, `places/works`, `powers/trail` and `undertakings/steps`.

## Second draft, 2026-12-31

**Agent review, round 2 (2026-12-31).** Verdict: not satisfied. One blocking point, four major, seven minor. Everything of round 1 was closed, but for what came back as B2-3, B2-4 and B2-5. It read the code and ran nothing.

| Review point | Third draft |
|---|---|
| B2-1, blocking. Public grounds stay in the base graph and so deal every town with the old plan anew; their words can make them a town on the map | Taken: laid over the world like whatever comes in play, left out of the base graph, a kind of their own, nothing read from their words (3.4, 4.3) |
| B2-2, major. People made for a town can't name the grounds, and one package serves many campaigns | Taken, but the other way round: **their written days don't name them at all.** People reach them through own time's evenings, so no package has to change (3.4). The test that they can be named is gone; one that nobody is lost has taken its place |
| B2-3, major. If days name the home's place, many rules that pass over `HOME` change | Taken: days always say `HOME`, only `whereabouts` translates; the readers are listed (4.4) |
| B2-4, major. A found place's lot is kept nowhere, and wanders when somebody moves | Taken: kept with the find; `dwellings` goes into the drawing's key (3.3, 4.2) |
| B2-5, major. The end of an asked visit has no warning and no consequence | Taken: whoever goes last says so, the visit is marked `warned`, a wait stops there, and an act is opened if the hero is still there later (4.5) |
| B2-6, minor. When a burglar's door becomes a place | Taken: with the beginning of the undertaking (4.4) |
| B2-7, minor. A town that is added in play shifts the order of shapes | Taken: saved plans first, new towns last, and a seed of world and town only (3.2) |
| B2-8, minor. The name in the row would give the household away | Taken: a neutral name by street and door (4.3) |
| B2-9, minor. Authors' home fields may name a whole town | Taken: only a building counts; who is one household in an inn or a barracks (4.2, 4.4) |
| B2-10, minor. "Five to nine lots" isn't true of a city | Taken: said plainly, with what a bought house uses up (4.1) |
| B2-11, minor. Towns with the old plan get no public grounds | Taken: they do (3.4) |
| B2-12, minor. `door` for somebody visiting | Taken: worked out afresh each time (4.4) |

Found while checking, beyond the review:

- An upgrade of the document can't give found places their lots, since it has no map. It happens in the turn in which the town's homes are given out, which has one (3.3).
- With a seed of world and town alone, a town is the same in every campaign of its world.

It didn't check whether areas filled in play can add whole towns, the full bodies of `undertakings/steps`, `crime/discover`, `places/works` and `powers/trail`, whether its list of readers is complete, the figures for sizes, times and people, the web maps, and the game master's prompts.

## Third draft, 2026-12-31

**Agent review, round 3 (2026-12-31).** Verdict: not satisfied. Three major points and five minor; none blocking. Everything of rounds 1 and 2 was closed. It read the code and ran nothing.

| Review point | Fourth draft |
|---|---|
| B3-1, major. Most people the authors wrote sleep "at" a square or a whole town, and so would have no home | Taken: only a building is a home; whoever sleeps on open ground of a settlement gets a house, camps in the wilds stay, and it is said what counts in a district (4.1). A test for each shipped world |
| B3-2, major. Taking the bed a friend offers calls the watch, and `entered` doesn't do what the rule expects | Taken: an offer leaves the visit `asked`; only being told to go marks it `warned`, with ten minutes to say goodbye; the act is written for the one who asked, without `entered` (4.5) |
| B3-3, major. Readers of `whereabouts` that don't compare two people get another answer once a home is a place | Taken as suggested: `location_id` stays empty for whoever is in a home, always, and only those who mean the inside of a house ask who is in it (4.4) |
| B3-4, minor. The lot of an empty house that is a place already | Taken: never free again (4.2) |
| B3-5, minor. The door of a visitor who stays on | Taken: the house they are in comes first (4.4) |
| B3-6, minor. What a ground's row must hold | Taken (3.4) |
| B3-7, minor. Rules that take the first public place | Taken, by one function and not by the shape of an id (3.4) |
| B3-8, minor. The order within a turn, and T1 against T3 | Taken (4.1, section 9) |

Found while checking, beyond the review:

- A fire: today nobody who is at home can be the one who finds it, not even next door. Neighbours can from now on (4.4).

It didn't check lines 1 to 60 and most of sections 5 and 6 again, the kinds of place a derived atlas gives, every file around a call of `whereabouts`, costs and times, and the pixel view's code.

## Fourth draft, 2026-12-31

**Agent review, round 4 (2026-12-31).** Verdict: not satisfied, for one major point. Six minor ones, nothing blocking. Everything of round 3 was closed. It read the code and ran nothing.

| Review point | Fifth draft |
|---|---|
| B4-1, major. The list of rules that mean the inside of a house says it is complete and isn't: nothing done in an opened home would be discovered, and a prisoner there would be unguarded | Taken: the known ones are named, the full list is made in T3 by a search, a lint rule keeps new ones out, and there is a test with a theft, a killing and a prisoner (4.4, section 9) |
| B4-2, minor. Whether a burnt home can be used is asked of a place, and there is none | Taken: asked of the place behind the door; the lodging is written with the fire (4.4) |
| B4-3, minor. The order at the tenth minute, and those who know of no warning | Taken (4.5) |
| B4-4, minor. What somebody does at home while the hero is there | Taken: compared by door (4.4) |
| B4-5, minor. Texts that name a place | Taken: the name comes from the door (4.3) |
| B4-6, minor. `sleepers` reads the written days, where a square is still a bed | Taken (4.4) |
| B4-7, minor. People of districts have no home before T6 | Taken: said in the test (section 9) |

Found while checking, beyond the review:

- More comparisons of the same kind: how many are awake somewhere (`undertakings/steps`), what the hero sees of an undertaking (`undertakings/view`), who came or went (`session/turn/world_tick`), who is about in passing (`ambient_talk_topics`). They are in the list.

## Fifth draft, 2026-12-31

**Agent review, round 5 (2026-12-31).** Verdict: **satisfied.** Everything of the rounds before was closed; four minor points, none of which needs another round. It read the code and ran nothing.

| Review point | Sixth draft |
|---|---|
| B5-1, minor. The tick looks only at the end of a piece of time: a theft in the night is never found by somebody who is home only to sleep, and the guest who stays is judged at midnight | Taken: whoever woke in the house during the piece counts, and the tenth minute is asked for itself (4.4, 4.5) |
| B5-2, minor. Whose a burnt house is while its people lodge | Taken: theirs for thirty days, and not empty (4.2) |
| B5-3, minor. `AT_THEIR_DOOR` gives somebody a place and a door at once | Taken: only for whoever has no door (4.4) |
| B5-4, minor. `turned_out` asked after the fire finds nobody | Taken: asked before it is written down (4.4) |

It didn't check: the number of callers of `whereabouts`, or each of them (T3's search); how a wait or a sleep is stopped at the moment somebody says good night; how townspeople's own burglaries become known; the sections that didn't change in this round.

## Sixth draft, 2026-12-31

**A review the owner brought (2026-12-31).** Its verdict: the direction is right; to be amended before T3 and T4. It had read the plan, not the code. Each point was checked against both. The agent hasn't read the seventh draft.

| Review point | Seventh draft |
|---|---|
| 1.1, the most serious. With 200 homes open, fires and burglars go elsewhere, against Q-1255 | The fault is real, and taken by a shorter way: no number refuses a home any more. Events open few (a fire in 500 days in a town, three burglaries in 400 days of play). T4 measures the cost with 200 open and says what is done if it is too high (4.3, section 8). **Not taken:** working out a theft or a fire on the number alone. It would need a second set of the rules for finding, mending and driving out. The test asked for is in section 9 |
| 1.2. 26 to 34 homes in a city leaves out the 35 of its own formula | Taken: the column gives the formula's numbers, 3, 5, 14 and 35, and the totals follow. The 2.3 behind it is counted in T0 and over 200 seeds in T3, with a limit at which it is changed (3.1) |
| 1.3. The square seems to promise a market, an inn and a shrine to every town | Taken (3.2, step 4) |
| 1.4. Shapes have to be dealt the same way each time; what about towns with an author's map? | Taken, and it was worse than the review says: saved plans were counted first, so the shape of an unvisited town hung on where the hero had been. Now it is dealt from the world as it began, and saved plans have no say (3.2, step 3). A town with an author's map counts if its author names a shape |
| 1.5. A door one can walk to and a door one is offered are two things | The plan had both rules, in two places. Now it says so (3.2) |
| 1.6. Keep the walls apart from the furniture; a model's design mustn't invent doors, treasure or rules | Taken: shell and pieces (5.1). The second half holds in the code today (`checked_design` keeps size, floors and furniture) and is now written down and tested (section 5, section 9) |
| 1.7. A plain test that old towns don't move | Taken: the test there was is spelled out, from the saved campaign through the upgrade (section 9) |
| 2. Neighbours aren't friends by being neighbours | Taken (4.2) |
| 2. A child taken in needs a recorded guardian | Taken as a recorded **carer**, not as a `guardian` tie: `family/acts.py` lets nobody adopt a child who has a guardian (4.1) |
| 2. Damage shows inside | Taken for ruins, as for every building today; damaged or shut stays a mark and words (5.1) |
| 2. Keep the town's drawing apart from windows, names and what the hero knows | Taken (4.6) |
| 4. T0: one town at several densities; T4: a house that is still a number | Taken (section 9). T0 asks for the same town, larger and smaller; each step of the maker draws under a name of its own, so that it can be (3.2) |

Found while checking, beyond the review:

- Who puts the turn's overhead right before T1 is settled: step A of pixel-view.md (its Q-1270). Section 8 says so now.

## Seventh draft, 2026-12-31

**A second review the owner brought (2026-12-31).** Its verdict: the architecture is approved, T0 can start; four points to be put right in the plan. Each was checked against plan and code. The agent hasn't read the eighth draft.

| Review point | Eighth draft |
|---|---|
| 2.1. In towns with the old plan, unnamed smithies and inns that become homes change their look, and the test says nothing may change | Taken: ground and look are two things and are compared apart (4.1, section 9). The code allows it: `map_settlement_assembler` takes spot and size from the lot and the seed, only the look from the kind. Lots drawn as houses are given out first |
| 2.2. Opened homes add up, and the causes counted leave some out | Taken: ten thousand days are played once, and the opened homes counted by cause and state (4.3). A part of its own cures saving only, so a second cure is named for the rules that go through all places. Births and deaths the hero isn't at no longer open a house: townspeople die of age in play (`family/lives.py`), and every old house would have become a place in time |
| 2.3. An eleventh floor in a game with one floor | Taken: the floor is a word in the address (section 6) |
| 2.4. A house that burns before the first visit has no saved walls | Taken: the walls are saved in the turn the house is opened, by whatever opens it (4.3, 5.1), and so come with T4 |
| 3A. Who owns a home when its people leave or die | Taken: theirs who live there, else nobody's (4.2) |
| 3B. A carer for each child | Taken (4.1, 4.2) |
| 3C. People go into their own homes; the hero as owner opens one too | Taken (4.3, 4.5); the test that forbade it is put right |
| 3D. What is in a house doesn't depend on what the hero knows | Taken (5.1) |
| 4. T0: no odd buildings or cut-off streets when a town is larger or smaller | Taken; eight of ten stays (section 9) |
| 5. More tests | Taken (section 9) |

Found while checking, beyond the review:

- The seventh draft wrote an owner into the row of an opened home. `whose_place.owner_of` believes a written owner before whoever lives there, so after a move the house would still have been the old owner's. Now only the hero is ever written as one (4.3).
- A door in the lanes has no lot to take its size from. It is small (5.1).

## Eighth draft, 2026-12-31

**A third review the owner brought (2026-12-31).** Its verdict: the architecture is approved and very close to ready; four points to be made clear, then T0. Each was checked against plan and code. The agent hasn't read the ninth draft.

| Review point | Ninth draft |
|---|---|
| 1.1. The hero's ownership has to last apart from whether a house is a place, and be kept in `dwellings` | The order of answers is taken (4.2, `whose_home`), and that a house of the hero's is given to nobody. **Not taken: a record in `dwellings`.** The holding is that record today (`holding_at`), and `reduce_economy._owned_place` writes and clears the place's owner from it. A second one could disagree. A bought house has always been raised as a place in the same turn (`places/bought.place_for`), and the plan keeps that: buying opens it, so none is owned while still a number |
| 1.1. Is a household one owner or several, and who stands for it? | Taken: all together; the first of `residents` speaks for them, in an order that is fixed (4.2). Today it is the first sleeper, in whatever order they come |
| 1.2. What the hero knows when people move | Taken: kept by person, with the day; a house is shown as last known until the hero finds out (4.6), with the test (section 9) |
| 1.3. A precise contract for leaving homes out | Taken, and no longer only a cure for cost: three ways to ask, a table of who uses which, and a lint rule that starts at none (4.3). It comes first in T4 |
| 1.4. Towns drawn by their author | Taken: ground and buildings kept as drawn, every building with a kind, only houses given to households (3.2) |
| 2. Write down the counts and not only whether they pass | Taken (3.1) |
| 2. Several seeds for the ten thousand days | Taken: three for each world (4.3) |
| 2. A household's workshop beside the world's smithy | Taken (3.2) |
| 2. Owning and living there are two things | Taken (4.2) |

Found while checking, beyond the review:

- **The plan was wrong about `map_id`.** It took it for a town's map drawn by its author, and left such towns out. It is a small grid for scenes: all eleven places of the Market Road have one, and Frost Haven, Valecourt and Cinderhold, which are towns, would never have got a plan. Now it changes nothing (3.2). No author can draw a town today, so the section for it is new.
- `HomeOpened` needs to write no owner at all (4.3).
- With "no" for every home, `built_of` would have kept the hero from having a bought house taken down. One they bought counts as a building of theirs (4.3).
