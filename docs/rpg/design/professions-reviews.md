# Reviews of Professions

What each review of [plan](professions.md) found and what was done about it. The plan alone says what is to be built. Section
numbers are the plan's, as the draft that was read had them.

## First draft, 2026-12-22

**Codex review, round 1 (2026-12-22, at max effort).** Verdict: not satisfied. One blocking point, nine major. It read the code and
ran nothing. Every point was checked in the code and holds.

| Review point | Second draft |
|---|---|
| R1-1, blocking. The value band is a hard rule, and section 11 only warns when an author's recipe breaks it | Taken, at the root. An author writes shares of goods, not numbers of units, and code sizes them at the hero's level (5.1), so a recipe with goods in it can't leave the band. One of exact items only is measured at every level and refused at release |
| R1-2, major. Nothing says who made a thing, so an order can't tell a bought piece from a made one | Taken. The piece is bound to the order at the bench: `made_for` in its row and the order's id at the end of its own, as stolen things have it (9). `progress._is_given` asks for it |
| R1-3, major. Gathering isn't in the ledger of the day's work | Taken. One count of the day's minutes for making, lessons and gathering, failed tries too; it and paid work make up the ten hours (3.5) |
| R1-4, major. Rows that are dropped when a list is full open their rule again | Taken. Nothing is dropped; every key is something the world has, and the size is stated (10) |
| R1-5, major. Sites have no size, authored goods no stand, and the unit of `left` isn't said | Taken. A ground is fair unless its author says poor or rich; full stands are written in units; fuel and luxury have their rows; `left` is in thousandths of a unit (8.3) |
| R1-6, major. The calendar has six seasons, the table four | Taken. All six are named, and what comes back is summed by the season of each day on the world's own calendar (8.3) |
| R1-7, major. An order isn't settled while the hero is away | Taken. `orders.turn` settles first, wherever the hero is, and only then asks whether it can offer (9, 10.2) |
| R1-8, major. The upgrade takes away epic and legendary things that could be made | Taken. A pattern from before opens its thing whatever its rarity and the hero's level, and nothing else (10.1, Q-939) |
| R1-9, major. One lesson a day: for the hero or for each trade? | Taken: for the hero (3.4, 10) |
| R1-10, major. Profit a day isn't defined for a recipe of one hour | Taken. As many pieces as fit in the ten hours, with prices moving as they are bought and sold (14). The hours themselves are a rule of play now (3.5) |

Found while checking, beyond the review:

- A thing's worth grows with the hero's level, so the fixed quantities the first draft let an author write would have been far too little at level 10. That is why 5.1 asks for shares.
- The ground table read site, then terrain, and left out the place's setting, which the forage table reads between them (8.1).
- A strongbox takes the ending off every id with a `!`. It has to do so only for stolen things, or an order's piece would lose its mark (9).
- A special material's worth and the property it gives now count in the band (5.3).

It didn't check World Forge, the editor, the Trades page, the prompts and claim gates, the brokers' caller of an order, or the dependent plans in full.

## Second draft, 2026-12-22

**Codex review, round 2 (2026-12-22, at high effort).** Verdict: not satisfied, with one blocking point and four major ones. It found all ten points of round 1 answered. It read the code and ran nothing.

| Review point | Third draft |
|---|---|
| R2-1, blocking. A material given by a special material counts against the rarity's properties, which gear-and-items.md has settled otherwise | Taken: `material: <word>` isn't counted and takes the place of the weapon's own; any other property counts (section 5.3). Scenario 22 |
| R2-2, major. No rule for exact items worth more than the 80% | Taken: the goods' rest is nothing then, and each group takes its one unit. It can only make the piece dearer to make, which the release warns of (section 5.1). Scenario 20 |
| R2-3, major. Brokers list an order, but nothing says how it is listed, built and taken | **Not as advised.** The gap is real, and the plan closes it by dropping it: an order is asked of a hero whose work the shopkeeper knows, which a board can't know. No broker lists one (section 9) |
| R2-4, major. The editor's way in and out isn't named | Taken: section 11 names every function on the way, what a draft from before does, and the test |
| R2-5, major. Nothing says what a claim about learning is held to | Taken: the turn's outcome lines, which are the evidence of a turn today, state each pattern, trade and level; the outcome card gets a kind `craft`. Section 12 also says what that check can't catch, and why it does no harm |

It didn't check World Forge's way for the new section, nor the prompts and goldens for the new readings.

## Third draft, 2026-12-22

**Codex review, round 3 (2026-12-22, at high effort).** Verdict: not satisfied, with two major points and none blocking. It found R2-1, R2-4 and R2-5 answered and withdrew R2-3. It read the code and ran nothing.

| Review point | Fourth draft |
|---|---|
| R2-2, major, still open. Section 5.1 promises a warning whenever the inputs are worth more than the result; section 11 looks at three levels only | Taken: the release looks at every level from 1 to 30 and names those it warns of (sections 5.1 and 11) |
| R3-1, major. Work that crosses midnight has no day | Taken: everything is counted whole on the day it was begun and has to fit in that day's hours, as paid work is counted today (section 3.5). Scenario 23 |

Found while checking, beyond the review:

- Patterns are kept by a thing's definition. Section 10 now says how that is found for a carried, an improved, a stolen and an offered thing.
- What becomes of the theft when a stolen thing is taken apart: the act is a row of the law's and stays; its value is owed as that of a sold thing is (section 4.3). Scenario 24.
- "World Forge writes the section as its other play sections" was wrong: its play sections are drafted by code from the lore, and no model is asked. Section 11 now follows the way creeds and polities go, which a
  model does write, and names each function on it. Scenario 25.

It didn't check World Forge's way for the new section, nor the prompts and goldens.

## Fourth draft, 2026-12-22

**Codex review, round 4 (2026-12-22, at high effort).** Verdict: satisfied, with nothing open. It read the code and ran nothing. It followed World Forge's way, the day's hours, the orders and the upgrade
through the code, and left three things unclear because their code isn't there yet: the taking apart of a stolen thing, the delivery of an order's piece, and that such a piece keeps its mark when it is improved.

**Codex review, round 5 (2026-12-22, at max effort).** Verdict: satisfied, with nothing open. It read the whole plan again and followed the stolen thing that is taken apart, the orders, the check's
odds, the grounds, the other plans and the build order. It read the code and ran nothing. It didn't compare every place of the shipped worlds with the ground table.

**Claude agent review, round 1 (2026-12-22).** Verdict: not satisfied, with six major points and twelve minor ones. It read the code and ran nothing.

| Review point | Fifth draft |
|---|---|
| A1-1, major. Bonds of "1" and "2" are on the scale between two people of the world; the hero's bond is a trust from -100 to 100 | Taken: `at ease` (10) to be taught at all by friends, `friend` (40) for nothing, trust below 0 is at odds (sections 3.4 and 4.1, Q-948) |
| A1-2, major. Uncommon and rare stand at the same place in their band, so an able smith's lucky step to rare is worse than a learner's first tier | Taken: a step from uncommon to rare gets the tier too, and what a step down loses is said (section 6). Scenario 8 |
| A1-3, major. The points and the times of section 14 don't fit each other | Taken: new points (2, 3, 4, 5; a lesson 2), at most five a day in a trade, 160 for a master, the sums in a table, and which figure moves first (sections 3.2, 3.3, 14, Q-947) |
| A1-4, major. No field for the master met and the masterpiece; no act for studying a named work; most trades have nothing rare to make | Taken: `TradeChanged` has both, `study` is an act of two hours, the masterpiece is the best thing the world has in the trade up to rare, and masonry and a trade without anything above common end at `able` (sections 3.2, 3.5, 10). Scenario 27 |
| A1-5, major. Shots have no worth, and one bundle doesn't pay for a unit | Taken: they count at `ammunition.worth`, one good each, as many bundles at once as fill whole units; station, trade, hours and what the roll does are said (sections 3.1, 5.4, 6). Scenario 28 |
| A1-6, major. Bulk doesn't limit gathering today | Taken: a go takes what there is room for, the rest stays, and it is said before (sections 4.3 and 8.2). Scenario 12 |
| A1-7, minor. Thousandths don't add up | Taken: sixtieths, in which every share is a whole number (section 8.3) |
| A1-8, minor. The way of `teaches_patterns` | Taken: named, with a test (section 11) |
| A1-9, minor. Where the quest's code knows an order; which of several pieces is marked | Taken (section 9) |
| A1-10, minor. Points by the piece aimed at, count by what came out | Taken: both by the definition alone (sections 3.3 and 10) |
| A1-11, minor. A trade given up and begun again | Taken: its pieces count as new (section 10). Scenario 26 |
| A1-12, minor. An improvement raises no value, so its band proves nothing | Taken (sections 6, 7 and 14) |
| A1-13, minor. Nothing gives a property a price | Taken: said so (section 5.3) |
| A1-14, minor. An old copy of a gear item as an input | Taken: the ones given count, and a recipe of exact items only can't take gear (section 5.1) |
| A1-15, minor. "Adds a third" can be read two ways | Taken: the sum is written out (section 8.2) |
| A1-16, minor. Hours by "step of rarity" | Taken: one, two, three and four hours (section 4.1) |
| A1-17, minor. Five under or six | Taken: more than five, as the code draws it (section 6) |
| A1-18, minor. What a mason's +1 goes on | Taken: the roll of the day's labour (section 13) |

Found while checking, beyond the review:

- A second potion on a brilliant roll would double what the goods were worth, two times in three for a master. Used-up things and shots now leave a unit of their goods over instead (section 6).

It didn't read the base items of Aurelia and Vesper-9, mines and groves inside settlements, the Trades page, the prompts, or the stealth and disease notes in full.

## Fifth draft, 2026-12-22

**Claude agent review, round 2 (2026-12-22).** Verdict: not satisfied, with no blocking point and one major. All 18 points of round 1 are closed. It read the code and ran nothing.

| Review point | Sixth draft |
|---|---|
| A2-1, major. A good that the world doesn't trade has no bulk, no buyer and no recipe, so what the hero gathers of it is dead weight or worse | Taken (8.1, "A good the world doesn't trade"; 8.2, 5.4): one function gives its group, base and bulk to all who ask, `crafting._base` has the engine's base for each group that is traded or borne by a ground, and it is sold by the ordinary sale at half price. A guard keeps a bulk of 0 out. Scenario 29 |
| A2-2, minor. A writing that teaches could be crafted | Taken (4.2, 3.1, 11): a writing or a permit can't be made, and a recipe for one is refused at release |
| A2-3, minor. A piece the day's limit left with no point still used up its kind's points | Taken (3.3, 10): it isn't counted, and `repeat_day` is kept with the trade. A taking apart always counts, since the second one teaches. Scenario 30 |
| A2-4, minor. The masterpiece asked for a pattern that a world may not have | Taken: it goes by the rarity of the definition, and where only epic or legendary exists the lowest may be tried |
| A2-5, minor. The mason had no practice, and one change two owners | Taken: a point for every four full hours of one go at a work, owned by `work`; `use_item` is named as the owner for a pattern that is read |
| A2-6, minor. The count of section 14 included trades with nothing to make | Taken |
| A2-7, minor. Bundles of shots could cost more than they are worth, or fit no weapon | Taken: the number is rounded to one that pays, told before; only types that a weapon of the world fires. Scenario 28 |
| A2-8, minor. The unit left over went by goods and by groups | Taken: by groups of goods only |
| A2-9, minor. `yields` had no rule inside a settlement | Taken: it counts there too |

It asked two questions. May a good that isn't traded be sold? Yes, by the rule of the ordinary sale that is there already. May a writing be copied? No.

## Sixth draft, 2026-12-22

**Claude agent review, round 3 (2026-12-22).** Verdict: not satisfied, with no blocking point and one major. The other eight points of round 2 are closed. It read the code and ran nothing.

| Review point | Seventh draft |
|---|---|
| A3-1, major. The ordinary sale takes one piece at a time, and only a shop whose buy-back list fits buys at all, so nobody in The Market Road would buy the stone. That world has no sling either | Taken (8.1): the sale of such a good is a branch of `_sell_goods` with named buyers, for as many as were named, and the sum is rounded once. Who should buy is the owner's to say (Q-949). Scenario 29 is written anew |
| A3-2, minor. A banned good could pass for one that nobody trades | Taken (8.1): the ban is asked first, and the two readers in `crime.py` take the group from `good_of` |
| A3-3, minor. The pattern of an epic masterpiece asks for a master | Taken (3.2): one who is able can learn that one pattern |
| A3-4, minor. Running campaigns carry goods without weight | Taken (8.1, 10.1): the readers go by the definition, the upgrade writes the old rows anew, and it says what one over the limit can do |
| A3-5, minor. How masonry begins, what the bench says, which of several goods a ground bears | Taken (3.2, 8.1) |

Found while checking, beyond the review:

- `markets.derive` puts a good into the model's `goods` before it takes the banned ones out of `accept`. So "is it in the model" can't tell a banned good from a traded one, and the order of the questions in 8.1 is what does.
- A book needs its author's `kind`, since `gear._TYPES` doesn't have the word (3.1).

It didn't check forged worlds' shops without a buy-back list, compound turns, prompts, goldens or the web page, and it ran no simulation.

## Seventh draft, 2026-12-22

**Claude agent review, round 4 (2026-12-22).** Verdict: satisfied, with nothing blocking or major open. All earlier points are closed, and five new ones are minor. It read the code and ran nothing.

| Review point | Eighth draft |
|---|---|
| A4-1, minor. An author's goods never reach a published world, and several traded goods of one group have no rule | Taken (8.1): the ground gives the cheapest at base, then by id, traded or not. The plan leaves the fields uncarried, and says what whoever carries them has to do for recipes |
| A4-2, minor. Which buyer comes first: a permit office would, an empty till blocks a stall, two shops have no order | Taken (8.1): permit offices are left out, the buyer can pay for one unit, the most cash comes first and then the id, and any shop or stall that fits can be named |
| A4-3, minor. Masonry that was given up begins again with the next four hours | Taken (3.2): only a lesson begins it again |
| A4-4, minor. Which pattern is "that one pattern" | Taken (3.2): the first one learnt, and no second before master |
| A4-5, minor. A buyer without coin has no answer | Taken (8.1): the refusal that `_sell_goods` has already |

Found while checking, beyond the review:

- Nothing in the state remembered that a trade was given up, so the rule for A4-3 couldn't have been kept. Section 10 has `left` for it, and scenario 26 tests it.

It didn't derive The Market Road's market. Shopkeepers whom the game invents may have no buy-back list and would then buy the stone before a stall, so scenario 29 should run without them. It didn't check forged worlds, compound turns, prompts, goldens or the Trades page, and it ran no simulation.

## Eighth draft, 2026-12-22

**Claude agent review, round 5 (2026-12-22).** Verdict: satisfied, with nothing blocking or major open. The five points of round 4 are closed, and two new ones are minor. It traced `left` and the order of buyers through the plan's own rules. It read the code and ran nothing.

| Review point | Ninth draft |
|---|---|
| A5-1, minor. With three trades already, a lesson in a fourth has no answer | Taken (3.4): refused before coin and hours are spent. Scenario 26 has the case |
| A5-2, minor. "The settlement's stall" could be read to include the provisions stall, which never buys back | Taken (8.1): a market stall by its service kind, a person's venture among them |

Both are the reviewer's own suggestions, so they weren't sent back to it. The last Codex round reads them with the rest.

It read only the changed sections again and those that the two traces need. What round 4 didn't check still stands.

## Ninth draft, 2026-12-22

**Outside review handed in by the owner (2026-12-22).** It gives no verdict in a word: it would keep the draft's architecture and start building after its corrections, without a wider scope. It read the draft alone, not the code and not this record. Its numbers are its own.

| Review point | Tenth draft |
|---|---|
| 1.1, important. Giving a trade up takes the day's points with it, so a trade left and begun again has five fresh points | Taken (3.3, 10): the day's count is kept by trade in `days`, and leaving the trade doesn't touch it. Scenario 31 |
| 1.2, important. A world without a master, a named work or a masterpiece that can be made shuts the trade, though the plan says none is shut | Taken (3.2, 3.3, 11): the masterpiece is chosen among what is to be had in play; where the way is closed the trade stops at `able`, the page says why, the release warns, and it opens again. That is an exception to Q-947, so it goes to the owner as Q-963. Scenarios 32 and 40 |
| 1.3, important. An order's row isn't spelled out, nor what the week and "one open" count | Taken (9, 10): the row's fields, one order in the world, the week from the last offer. A lapsed offer uses the week and breaks nothing. Scenarios 34 and 35 |
| 2.1. The stations aren't named by trade | Taken (3.1, 5.4) |
| 2.2. A find without room: what becomes of it, and of `once` | Taken (8.4): a good is laid on the ground or left in its stand, and `once` counts from the finding. Scenario 33 |
| 2.3. Do an author's `yields` add to the table or replace it | Taken (8.1, 11): they replace it. Scenario 37 |
| 2.4. When daylight is asked for | Taken (8.2): once, when a go begins. Scenario 38 |
| 2.5. A blank book against the rule for curios | Taken (3.1, 4.2, 5.4): an explicit exception by the `kind`. Scenario 39 |
| 3. The table of 3.3 doesn't say what each row supposes | Taken (3.3, 14): each row's conditions, and the count of section 14 is what holds, played well and played plainly |
| 4. A shopkeeper has to know the hero's trade, and the plan doesn't say how | Taken (9, 12): a memory or word of a master's piece, by one function. Section 12 said that people know it from a piece in their hand, which section 9 denies; that is put right. Scenario 36 |
| 6. Scenarios for all of these | Taken: 31 to 40 |

Found while checking, beyond the review:

- The plan said that one over the limit can't take up more goods. Only buying asks for room; `items.pick_up` doesn't. It now asks (8.4).
- An order whose shopkeeper dies had no end (9).
- A shop could spend its coin between the offer and the taking. The taking is refused then, as a haul's is (9).

## Tenth draft, 2026-12-22

**Claude agent review, round 6 (2026-12-22).** Verdict: not satisfied, for one major point. It read the code and ran nothing.

| Review point | Eleventh draft |
|---|---|
| A6-1, major. What is "to be had in play" takes an offer at any stock and anything that can be made, so a writing sold once and gone, a dead seller's wares or a rare thing of plain goods whose pattern nobody has is still asked for as the masterpiece, and the trade is shut | Taken (3.2, 11): three steps, what is there as it is, what the hero could make now, and only then what is attainable. A lost offer and a fallen region's master don't count, and that a thing could be made is no way to its pattern. Scenario 32 |
| A6-2, minor. A piece that gave no point isn't in `made`, so the shopkeeper it is sold to doesn't learn that the hero makes such things | Taken (3.3, 9, 10): `PieceMade` is always written and says whether it counted; a row may be 0. Scenario 41 |
| A6-3, minor. How an order ends isn't told apart: by what is written today an offer nobody took would bring the thirty days and a broken promise, and a refused taking leaves no change to end it with | Taken (9): a table of the ways it ends. The thirty days follow `failed` and `abandoned` only, a taking without coin is a turn that ends the offer, and an order that expires breaks no promise. Scenario 42 |
| A6-4, minor. Word of a masterpiece often never starts, may not name the hero, and is dropped after 60 days | Taken (9, 12): the plan says so, whoever makes an offer by word alone gets the memory with it, and the act has its name and weight. Scenario 43 |
| A6-5, minor. `study` before the trade is begun has no row to be written in | Taken (3.2): refused before its hours; `master_met` and `masterpiece` go when the trade is given up. Scenario 44 |
| A6-6, minor. Fetching from a room or house and thefts take goods up too, and none asks for room | Taken (8.4, 10.1): one function that each of them asks. Scenario 45 |

Its notes for whoever builds it are taken too: `items.drop_item` is the name in the code (8.4), what was sold is in the turn's `ItemRemoved` (9), and an order's questions go from cheap to dear, with `attainable` last (9, 10.2).

Found while checking, beyond the review:

- The tenth draft said that people of the world rise to master. They do only by lessons from another master (`aspirations/lessons.py`), and the engine draws none. No example world has a named work, and only one has masters, both healers. So the rule of the tenth draft would have ended nearly every trade
  in every shipped world at `able`. There is now a third way by long practice (3.2), and Q-963 asks the owner about it with the recommendation turned round.

It didn't check: any world's market, so not how many trades are shut in one; the loot of an author's rooms; World Forge's code and its prompts, the goldens and the web side; turns with several acts; and what `attainable` costs.

## Eleventh draft, 2026-12-22

**Claude agent review, round 7 (2026-12-22).** Verdict: not satisfied, for one major point in the new third way. All six points of round 6 are closed. It read the code and ran nothing. It agrees with the changed recommendation on Q-963.

| Review point | Twelfth draft |
|---|---|
| A7-1, major. Where a trade's only things above common are epic or legendary, or can be made only once, nothing gives an able hero points: the epic waits for the points and the points for the epic. The trade is shut while the page names three ways | Taken (3.3, 10.2): where nothing uncommon or rare can be made again and again, the day's first common piece gives the 1 point of a repeat. Scenario 46 |
| A7-2, minor. A trade without a common thing can't be begun without a teacher | Taken (3.2, 3.3, 4.3, 11, 14): taking a thing apart begins a trade as well, so an uncommon thing is enough. With neither it takes a teacher, the page and the release say so, and it goes to the owner as Q-964. Scenario 47 |
| A7-3, minor. What the hero could make now leaves out common things, which need no trade, and the release asks for a hero without any trade | Taken (3.2, 11) |
| A7-4, minor. The table of changes and `orders.turn` still mark every ending as broken; a "no" has no way in the code; the taking has a third outcome | Taken (9, 10) |
| A7-5, minor. `counted` is defined for the day's limit only | Taken (3.3, 10): it is true only for a piece that gave a point. Scenario 48 |
| A7-6, minor. The word would read "mastered someone", and with a text of its own it would leave out the name | Taken (12): words in `_VERBS` and `_ALONE`, no text |
| A7-7, minor. Each kept row would be measured against the same room | Taken (8.4). Scenario 45 |

Its note for whoever builds it, the label of `void` on the page, is in section 9.

It didn't check: whether a weaver or a jeweller lives in The Market Road's towns; which trades are open in each shipped world by the whole of `attainable`; what `attainable` costs and the figures of section 14; World Forge's code and prompts, the goldens and the web side; two endings of one order in the same turn; and the sections that the draft didn't change.

## Twelfth draft, 2026-12-22

**Claude agent review, round 8 (2026-12-22).** Verdict: satisfied. All seven points of round 7 are closed, and nothing blocking or major is open. It read the code and ran nothing. It agrees with the recommendations on Q-963 and Q-964.

| Review point | Thirteenth draft |
|---|---|
| A8-1, minor. A trade with no common thing, and nothing that can be made again and again, stops at `able` without the page or the release saying so | Taken (3.3, 11, 14, Q-964): it takes a master from `able` on, and both say so |
| A8-2, minor. The only thing above common, or the one input it needs, can be used up before the points are there, and the trade is closed for good | Taken (3.2): the hero is told and asked before the last one goes. Scenario 46 |
| A8-3, minor. The release still warns falsely of a recipe that takes an uncommon made thing, since its hero knows no patterns | Taken (3.2): what could be made now counts patterns that can be had too |
| A8-4, minor. Five wordings: scenario 45 in units and not in bulk; the second piece and the level; `repeat_day`; the point of a taking apart when the day is full; a trade that takes a teacher in a world with none, in the count | Taken (3.3, 4.3, 14, scenario 45) |

The answers to these four minor points were not sent back to it.

It didn't check: whether a weaver or a jeweller lives in The Market Road's towns, and which trades are open in each shipped world by the whole of `attainable`; what `attainable` costs, and the figures of section 14 beyond reckoning by hand; World Forge's code and prompts, the goldens, and the web side beyond the promise's label;
two endings of one order in the same turn; and the sections that the draft didn't change, but for 3.4, 4.1, 4.2 and 8.2. No test, build or simulation was run.

## Thirteenth draft, 2026-12-22

**Claude agent review, round 9 (2026-12-22): the web side, World Forge and the world bundles alone.** The owner asked for this round, since the earlier ones had hardly looked there. A fresh agent read it. Verdict: not satisfied, for one blocking and ten major points. It read the code and the shipped worlds' sources and ran no test or model.

| Review point | Fourteenth draft |
|---|---|
| W1, blocking. The way World Forge was to write recipes isn't the one that runs: what `_payload` adds is replaced by the providers, there is no `items` topic in the graph that is built, and an unknown block is refused | Taken (11): four plain fields of the topic `equipment_vehicles`, and code makes the recipes. The test goes through the providers that generation uses. That the contracts of polities, cultures and creeds never reach the model is named as a fault of its own |
| W2, major. In the three shipped worlds two trades can be followed to master, and none in Vesper-9 | Taken (11, 15): the table is in the plan, and a new step 5 writes what is missing. It goes to the owner as Q-972 |
| W3, major. A release check gets the revision alone, and grounds, traded goods and what creatures leave come with the launch | Taken (11): one function `begun_simulation` that the launch uses too, and the warnings as notes of the editor, where the world is at hand |
| W4, major. The Trades page has no route, contract, tab or test | Taken (10.3, 15) |
| W5, major. What the hero has "heard of" has no rule, and the page could tell secrets | Taken (3.2, 10.3): `trades.known` gathers it from what the campaign keeps, and every question in play is put to that set |
| W6, major. What is "asked first" has nothing to carry it, and a yes would be asked again | Taken (6.1): one pattern for all of them, with a list of what was asked on the card |
| W7, major. "Six to twelve recipes" can't be asked of a model that writes one item at a time | Taken (11): a rule for a single item, and code keeps twelve at most |
| W8, major. An older draft in the editor shows an empty form, and the first edit replaces the world's section | Taken (11): the draft is filled from the world, as `quests` is |
| W9, major. A world with recipes is exported at a version that older installs open without them | Taken (11): two detectors |
| W10, major. The editor's forms are named and not described, and `teaches_patterns` has none | Taken (11): five entries, the new lists to choose from, and forms for people and items |
| W11, major. The player can't see which of two swords was made for the order | Taken (9) |
| W12, minor. The warnings belong to `notes` | Taken (11) |
| W13, minor. `FactKind` is closed | Taken (12) |
| W14, minor. Only a reward that begins with `item:` is a thing | Taken (3.2) |
| W15, minor. Whether a missing station closes a trade | Taken (3.2, 11): it doesn't; the page says where one is or that none is known, and the editor notes it |
| W16, minor. A recipe that stands in the section and on the item | Taken (11): the four fields leave the item |

Its remark on Q-964 is taken as well: where only a good is missing, the page names it (3.2).

Found while checking, beyond the review:

- `roll_offer.offer_card` builds its card from the reading alone, so for a player who rolls for themselves the yes would be lost and asked again. It takes the list along (6.1).
- A reading is taken only when its target is in the scene, and the prompt lists twelve things. The page's buttons would fail for the thirteenth. The scene holds all, the prompt's list is cut (10.3).
- A field that an author clears in the editor keeps its old value, because the save lays the form over the stored row. All four plans now have one rule for it (11).

It didn't check: what the engine's own townspeople add to the table; whether the Icefang Alpha is a region's master; what the new fields do to stages of World Forge that are finished, its prompt goldens and its cost; the setup and settings screens; the community catalogue.

## Fourteenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 2 (2026-12-22).** Verdict: not satisfied, for two major points; four are minor, and all sixteen of the round before are closed. It read the code and ran nothing.

| Review point | Fifteenth draft |
|---|---|
| W17, major. `begun_simulation(revision, world, start)` can't be the launch's function: the launch uses the hero's pack, tree, path and powers on the way. The notes would read the published recipes, and which opening they look at isn't said | Taken (11, 15): two functions, `begun_world` with the hero and `begun_economy`; what the hero is for a release; the first opening, with the kits of all; the draft's canon; the test of the move and the time of `_view` |
| W18, major. The bestiary's `drops` are names, and a thing taken and used up would be forgotten | Taken (3.2, scenario 54): names are looked up among what that creature can leave, and every thing the hero has had counts |
| W19, minor. The reading has no slot for the trade, and `craft` takes no person | Taken (10): slot `trade`, and a table of targets by act (scenario 56) |
| W20, minor. The masterpiece where only epic things are known | Taken (3.2) |
| W21, minor. A card without `offered_turn` is never out of date | Taken (10.3, scenario 51): the server makes the cards, with the turn on them |
| W22, minor. What a writing teaches, the place where one stands, "heard of", a quest that is `held` | Taken (3.2, scenario 55) |

Found while checking, beyond the review:

- The launch makes its weather and the rest of the campaign between the world model and the economy, and the economy reads both. So the shared part is two functions and not one (11).
- What an opening puts into the hero's pack may be the only copy of a thing in the world, so the notes count the kits of every opening (11).
- The buttons of a thing in the pack send its name and not its id. "Take apart" sends a card with the id (10.3).

It didn't check: what `attainable` and `_view` cost; the size of the goldens; other branches; finished stages of World Forge.

## Fifteenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 3 (2026-12-22).** Verdict: satisfied. W17 to W22 are closed, no blocking or major point is open, and four minor points are new. It read the code and ran nothing.

| Review point | Sixteenth draft |
|---|---|
| W23, minor. A release has no simulation to give `begun_economy`, so no creature would leave anything; `present_at_start` is missing; archived openings would count | Taken (11): the function begins at the pressures and the creatures; the argument is there; archived openings are left out |
| W24, minor. Is what the hero has seen a set of things or of sources? | Taken (3.2, scenario 46): a thing is known by name, and counts as to be had only from a source they know |
| W25, minor. Nothing a creature leaves is ever left lying; a boss's signature item is missing | Taken (3.2, scenario 54) |
| W26, minor. An item's row already has a `card`, its description | Taken (10.3): `turn_cards`, by kind |

Taken as well: the slot `with` is a reserved word in Python and needs an alias (10).

It advises the recommended answer on Q-963, Q-964 and Q-972. Not checked: whether the byte-for-byte launch test passes on the shipped worlds, the time `_view` takes with the new notes, the cost of `attainable`, the size of the goldens, and sections 3.3 to 5, 7 to 9 and 13 this time.

## The build, 2026-12-23

The code of all ten steps was reviewed by three Claude agents, each with a part of it. They read the code and ran small trials of their own.

### Round 1

| Part | Verdict |
|---|---|
| A. The hero's trades, making, the turn, the upgrade, what the narrator is told | Not satisfied: 4 major, 6 minor |
| B. Gathering, orders, the economy | Satisfied, 7 minor |
| C. Worlds, World Forge, the web | Satisfied, 5 minor |

| Point | What was done |
|---|---|
| A1, major. Reading a book of making took none of the day's hours | It takes its hour, and is refused when none is left |
| A2, major. Of two people who teach a pattern the first by id was taken, at their price | The hero is asked which, with a card for each |
| A3, major. A pattern from before the trades could make a thing finer than it is | It can't |
| A4, major. A worn or hired thing could go into a piece, and one a quest asks for without a question | Neither goes in; an exact thing that is asked for is asked about |
| A5. Giving up a trade missed recipes that name their trade | They are set back too |
| A6. A person named beside a making was taken for a material | Left out |
| A7. The author's note of a recipe was never said | It is, with the piece |
| A8. A unit counted twice, by name and for its group | Once |
| A9. A favour was used up on what costs nothing | It isn't |
| A10. A recipe's input without an id asked for nothing by name | Left out |
| B1. Something sold at a counter that somebody else keeps now was remembered by the one who left | Whoever keeps it remembers |
| B2. Each room of a mine was a mine of its own | One ground |
| B3. No room for what the first house holds ended the fetching | The other houses are asked too |
| B4. Stolen goods without a value of their own were worth nothing | Worth their base price |
| B5. Scenario 21 said two things about the gem mine | One |
| B6, B7. Scenarios 21, 41 and 45 had no test | They have |
| C1. The trades page offered cards in a fight | Each says why not |
| C2. One who teaches nobody stood on the page as a way to a pattern | Not any more |
| C3. An author could ask for more hours than a day has | Ten at most |
| C4. Teaching a thing nobody has to learn went unsaid | A note says so |
| C5. A bundle whose `teaches_patterns` had the wrong shape was taken for an older one | It is version 5 |

Found while mending: of alike things in one row of the pack, the one in use stays out and the others can go in. Four tests elsewhere still named document version 72.

### Round 2

The first two reviewers read the changes of round 1 again; the second of them read the third's points too.

| Part | Verdict |
|---|---|
| A. The hero's trades, making, the turn | Satisfied, 3 minor |
| B and C. Gathering, orders, the economy, worlds, the web | Satisfied, 3 minor and one wording |

| Point | What was done |
|---|---|
| A pattern asked of somebody who isn't here was taught, for coin, by somebody else who is | The refusal says they aren't here |
| The question between teachers offered one who takes the hero for a stranger, and was put when the day was used up or the pattern beyond the hero | Only those who can teach it today are offered; the reason is said at once otherwise |
| A special material the hero has on was said not to be carried | It is said to be on them. Trade goods that are worn stay out as well |
| A room of a site shared its stand, but not what its author wrote that it bears and hides | Both |
| A person's or a book's `teaches_patterns` written as one id or one row was not checked at a release | It is refused when the thing is unknown |
| More hours than ten were dropped at a release and cut to ten in a campaign | Ten in both |
| "Which stays there", of a thing in the other house | "Which stays where it is" |

These last changes are covered by tests and have had no review of their own.

Settled without a change: gathering, making and handing over an order are refused in a fight (`session/turn/planning.py`), and a stall the hero owns gives them no orders.

## Merged with building and changing places, 2026-12-23

The branch was merged after building and changing places, on top of stealth, life stories and the Vesper-9 playthrough's fixes. No agent has
reviewed the merge. The campaign's document is version 75: a campaign gets the `place_works` part first, then `crafts`.

| Where | What was settled |
|---|---|
| A ruined or shut forge | Nobody rents its station or gives an order there, by building's own rule of who is open; the hero's own workshop can't be worked in either |
| "Make" with nothing named, or a thing that can't be made | The refusal says what the hero could make here with what they carry, up to six things. It came from the Vesper-9 playthrough and now asks the hero's trades and patterns too |
| The intent prompt | Version 59, and 5 with people's plans: every side had changed it |
| Two files that passed 1,000 lines | What a line trades is in `session/turn/intent_deals.py`, the words of a property in `rules/economy/property_words.py`. Nothing in them changed |
| The Aurelia bundle | Exported again from both sides' sections: 42 revisions |

## The merge of building and professions, 2026-12-24

An agent read how the two features met each other, stealth, life stories and the Vesper-9 fixes (merges `0f5fd1f7a8` and
`359d0426b7`), on the branch `rpg-after-vesper`. It read the code and ran nothing. Nothing blocking.

| Review point | What was done |
|---|---|
| Major. "I pick up the timber and the stone" measured the whole of the hero's room for each, so both were taken where only one fits | Taken: what is picked up first takes its room before the next is asked (`each_of`, `pick_up` in `rules/interactions/items.py`) |
| Minor. The release's notes on trades began their campaign without the ruins the author wrote, so a seller whose place lies in ruins counted as one that sells | Taken: launch and notes put the ruins in by one function (`begun_ruins` in `genesis/worlds/beginning.py`) |
| Wording. A hero in town but outside their own workshop is told "There is no forge here to rent" | **Not taken.** It is true, and one has to be inside (building-and-places.md, 8.3) |

Traced and found sound: who claims a line, the hours of a day shared between paid work, building work and trades, ruined
places in play, orders whose shopkeeper dies, clearing and burning, the daily steps, the order of the upgrades, word and
politics, secrets, and the web files both had changed. Not checked: the whole of the merged intent prompt, and anything by
running it.
