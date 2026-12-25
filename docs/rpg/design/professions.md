# Professions: a trade to learn, recipes to find, and ground that gives what it has

Status: built 2026-12-23 on branch `rpg-professions`, all ten steps (section 15); on `main` since that day, document version 75 (73 on the branch). Where a thing was built otherwise than first planned, the section says what was built. What is owed: `docs/rpg/current-state.md`.
Reviews: [professions-reviews.md](professions-reviews.md); the Claude agent was satisfied with the twelfth draft. It then read the next three against the web side, World Forge and the world bundles, and was satisfied with the fifteenth; this one takes its last four minor points. The build was reviewed by three agents, satisfied in the second round (the same file). The owner's questions Q-939 to Q-949, Q-963, Q-964 and Q-972 (section 17) were decided on 2026-12-22, all as recommended.

The owner asked for deeper professions: "crafting uses one generic recipe per type of gear, with no recipes to discover. Gathering is one
check per site per day." Q-235 (world-economy.md) has already settled where recipes come from: the code's shapes, the world's named
recipes, and recipes people teach, for coin or a favour. It also settled that a station is needed and that the check moves the result one
rarity up or down. Only the first of the three sources was built. This note builds the other two, and what a profession needs around them.

**The heart of it:** what the hero can make depends on what they have learned, how well they know the trade and what they make it from;
every recipe is learned from somebody or something in the world, and a place gives what lies there until it is worked out.

## 0. Why: what the engine has today

| | What the code does | Where |
|---|---|---|
| What can be made | Every definition the world knows that isn't unique, legendary ones too, by anybody, from the first day | `crafting.recipe` |
| From what | One shape per family of gear or kind of used-up thing: groups of goods worth 80% of the result at base prices | `crafting.SHAPES`, `USED_UP_SHAPES`, `F.RECIPE_INPUT_K` |
| How well | d20 and the better of Intelligence and Dexterity against moderate. Making a hundred swords changes nothing | `crafting.craft` |
| What a creature leaves | Fangs, pelts, gears, ichor, scales. They are sold, or an upgrade offer names them. No recipe takes them | `loot.KIND_PARTS`, `crafting._carried_goods` |
| Gathering | One Wisdom check a day in a mine, a forest or a grove, for three units of one good, "materials". It is the same good in all three | `livelihood.gather`, `F.GATHER_UNITS` |
| How much lies there | No limit but the day | `Foraged(kind="materials")` |
| Trades | People of the world have them: a closed list of ten, at three levels, taught in lessons that take weeks. The hero has none | `aspirations/trades.py`, `aspirations/lessons.py` |
| Improving gear | Bought from a seller, for coin and materials. The hero can't do it, even in their own forge | `trade.improve` |
| Shots | Can't be made | `crafting.recipe`: a plain kind has no shape |
| Asking for something made | Nobody ever asks the hero | |
| The world's own recipes | An author can write what an upgrade takes, and nothing else | `world_play_sections.UpgradeRecipe` |

So a smith's daughter, a surgeon and a thief all make the same sword from the same units with the same roll.

## 1. What the player sees

*The names here are examples, not content of any bundle.*

- "Hesta watches you draw the wire out. 'Again,' she says. That is the third evening. **You are able at smithing now.**"
- "You take the lancer's breastplate apart. Most of it is scrap by the end, but you see how the plates are hung. **Pattern learned: Lancer's
  breastplate.** Two units of metal and one of cloth are worth keeping."
- "The seam is thin today: two units of metal. There is perhaps a day's digging left in it before it wants a rest."
- "You have the skill for this and the metal, but not the pattern. Hesta sells that breastplate; she would know it."
- "A cloak lined with the wyrm's scales. *It keeps out fire.*"
- "Corlan wants a rare longsword for the shop and can't get one. He will pay better than the market, if it is here in twelve days."
- A **Trades** page beside the abilities: the hero's trades, their level and what the next one takes, the patterns they know with what each needs
  and where, and what they know of but can't make yet (section 10.3).

## 2. Principles

1. **Common things stay free to all.** Anybody with goods and a station can make a common thing, as today. A trade opens what is better.
2. **A recipe has a source in the world.** A teacher, a page, or the thing itself. None is given for a level or a point.
3. **The hero's trades are the world's.** The same list, the same three levels and the same words as everybody else's. What Hesta is able in,
   the hero can be able in.
4. **Making isn't a mint.** The economy's band holds for every recipe of every world, at every level: a result is worth at most a quarter more than
   what went into it, as it is written down before the roll. Code sizes the goods so that it does (5.1), and a recipe it can't size is
   refused at release. Better work pays by selling what others can't make, not by turning goods into coin.
5. **Repeating teaches nothing.** A trade grows by new and harder pieces.
6. **Code decides.** The model reads what the player wants and tells what happened. It never makes up a recipe, a yield, an effect or a price.
7. **It works in a world whose author wrote nothing about it.** Everything has a rule that derives it.
8. **A day has so many hours of work in it.** Making, taking apart, improving, lessons and gathering draw on the same ten hours a day as paid work
   (`WORK_HOURS_A_DAY`; section 3.5).

## 3. The hero's trades

### 3.1 Which

Seven of the ten trades of `aspirations_book.TRADE_LIST` make something the hero can make:

| Trade | Makes | At | Gathers better |
|---|---|---|---|
| smithing | melee weapons of metal, medium and heavy armour, shields, helms, pistols and rifles; lockpicks and the plain tools | the forge; the tools at the workbench | metal |
| carpentry | bows, crossbows, slings, thrown weapons, instruments | the workbench | timber |
| weaving | light armour, cloaks | the workbench | — |
| fine_work | rings, amulets; spyglasses, compasses, focuses, books without a teaching in them (section 4.2) | jewels at the forge, the rest at the workbench | — |
| healing | potions, herbs, bombs; healer's kits | the apothecary's table; the kits at the workbench | medicine |
| cooking | food, drink | the kitchen hearth | — |
| masonry | nothing carried; the hands of a work (building-and-places.md, 6) | none | stone |

These are the engine's four stations (`crafting.FORGE`, `WORKBENCH`, `TABLE`, `HEARTH`), and no trade brings a fifth. A piece's station is its shape's, or its named recipe's (5.1). A table is for rent from an apothecary and from whoever the world says treats the sick (`heals`).

**A book** is the one exception to the rule that a curio can't be made. By its type alone the engine reads it as a curio (`gear._TYPES` has no `book`); a definition whose author gave it the `kind` `book` is a tool of that kind
(`gear.KINDS`) and is made as one, as long as it teaches nothing (4.2). A book without the `kind` stays a curio.

Shots belong to the trade that makes what fires them: arrows, bolts and sling stones to carpentry, at the workbench; rounds to smithing, at the forge.

The table is by the gear kinds of `gear.KINDS`, whole: a test fails when a kind that can be made has no trade. `materials` are gathered as well by
anybody. Husbandry, shopkeeping and guarding aren't trades of the hero in this plan.

A world may call a trade by another word (`trade_words`, section 11): "gunsmithing" for smithing. It changes the word and nothing else.

### 3.2 Levels

| Level | How it is reached | On the check | What it opens |
|---|---|---|---|
| none | | +0 | common things |
| learning | the first piece of the trade made or taken apart, or the first lesson | +1 | uncommon things whose pattern is known; first improvement |
| able | 40 points of practice | +2 | rare things whose pattern is known; improvements up to the third |
| master | 160 more, the last of the trade learned (from a master, from a named work, or by 100 points more alone), and a masterpiece | +4 | epic and legendary things whose pattern is known; every improvement |

- The hero has at most **three** trades, as everybody does (`PERSON_TRADES_MOST`; Q-940). A fourth isn't begun by making something: common
  things can still be made without a trade. The hero can give one up, and is asked once before it is done (6.1). Its practice is lost, the
  patterns stay known but can't be used.
- A trade is never lost by neglect. People of the world lose theirs after a year; the hero is the player's (Q-940).
- A **masterpiece** is the best the hero can yet make: the first piece, after the 200 points are there, that comes out at least as well as meant and whose definition has the highest rarity, rare at most, among the things
  of this trade above common that the hero **knows of** and that are **to be had in play** (below). In a world whose only smith's work above common is an uncommon shield, that shield is it. It is worn, sold or kept like any other.
  - Where the hero knows of only epic or legendary things of the trade that are to be had (at a release: where the world has only such), the lowest of those rarities is the masterpiece: once the points are there and the last of the trade is learned, one who is `able` may try it, with its pattern and at its own difficulty. For this one pattern of that rarity can be learnt by one who is `able`, in any of the ways of section 4 that ask for the thing's level: the first they learn, whichever it is, and no second before they are a master. A pattern from before (10.1) isn't counted. Without this the door would stay shut. If an uncommon or a rare thing turns up afterwards, that is the masterpiece from then on; the pattern they learnt stays theirs, and waits until they are a master.
- **What is to be had in play.** A definition that merely stands in the world's lists can't be asked for. `trades.attainable(simulation, trade, seen)` works it out in three steps, each from the one before, so it always ends. `seen` says what of the world it may look at: in play **what the hero knows of** (next point), at a release everything.
  1. **What is there as it is:** what the hero carries; what an offer sells, unless it is lost (below); what lies in a place or in a room that isn't cleared; the loot of a creature of the world, but for a region's master who has fallen (`ecology.master_beaten`); the
     reward of a quest that isn't over, where it is a thing: only a reward that begins with `item:` gives one (`quest/arrival.py`), the others are words. A unique that was made already (`gear_items.unmade`) is there only where it now is.
     - An offer is **lost** when its stock is 0 and never comes back (`restock_per_day` 0), or its seller is dead and nobody keeps the stall. That is the question `powers.learning._gone` asks for a writing of a power, and both ask one function from now on. A stock of 0 that fills again isn't lost, and a good that a market of the world trades never is.
  2. **What the hero could make now,** out of goods that can be got (below) and exact items of step 1: common things, which need no trade, and in a trade they have and at their level, those whose pattern they know or can get by the test of 3.; then what they could make with those as well, until nothing new comes.
  3. **A definition of the trade above common is attainable** when what goes into it can be got (each group of goods is one that the world trades or that one of its grounds bears, `crafting._base` with 8.1; each exact item is in step 1 or 2), **and** its pattern can be: the hero knows it, or somebody
     alive teaches it (4.1), or a writing that holds it is in step 1, or the thing itself is **in step 1**. That it could be made is no way to its pattern: then everything made of plain goods would be its own proof.

  **A station isn't asked for.** That nobody in the towns seen so far keeps an apothecary's table doesn't close healing: a town that hasn't been visited gets its people at the first arrival, and a workshop of one's own has a forge, a workbench and a table (`property.own_stations`). The page says at each recipe where such a station is, or "You know of no apothecary's table." The release warns when nobody in the world as written keeps one.

  It is asked before the turn's own goods are used up, so a piece made with the only horn there was still counts. It knows what the campaign holds so far. Towns get their people at the first arrival and the game master adds places, so what it finds can grow, and being a state it follows.
- **What the hero knows of.** `trades.known(simulation)` gathers it from what the campaign already keeps (`hero_knowledge.known_entries`, the bestiary's record, the quest log), so nothing new is stored. An entry counts when the hero has `visited` or `met` it, not when they have only `heard_of` it; the place they stand in always counts, since before the first turn the record is empty:
  - what they carry, wear, or keep in a room, a house or a strongbox of their own;
  - every thing of the world they have had in their hands: `known_entries` has it as met from the turn it came into the pack (`ItemAdded`, `ItemPickedUp`), and keeps it when it is used up or sold. It holds the world's own items; a creature's part that the engine made isn't among them, and comes by the bestiary. Such a thing is known **by name**, and the page may name it. Where another of it comes from is a second question: step 1 counts it only from a source the hero knows, which is what they carry or keep, a shop or a place they have visited, a creature that has left it before them, or a quest in their log;
  - what the shops and stalls sell in a settlement they have visited, and what the markets there trade;
  - what lies in the open at a place or in a room they have been in, and what the ground of a place they have visited bears (8.1);
  - what a kind of creature has left before their eyes, not what its table holds. The bestiary's record keeps `drops` as **names** and not as ids (`spoils.py`), so a name is looked up only among the things that this kind can leave: its loot, its parts, its ammunition, a boss's `signature` (`loot.py`). A name that two of those share counts for both; one that none of them has any more counts for nothing;
  - the rewards their quest log shows, but not those of a quest that is `held`, which nobody has named to them yet;
  - what a person they have met teaches (4.1), and what a writing they hold teaches (4.2): holding it is enough, since a look at its first page says what it is about;
  - every pattern they know, and what the named recipe of such a pattern takes.

  A place the world marks `hidden` or `secret` is left out until it was visited, with what lies there. (An item's own mark doesn't reach the campaign: `lore_sections._item` doesn't pass it on. An item is kept from the hero by where it lies.) In play every question of this plan is put to this set: the masterpiece, the closed way, the last of its kind, the common piece that still teaches (3.3), the orders and the page.
  So nothing the hero is told gives away an uncleared room or a teacher they haven't met. Who has seen little of the world may become a master by a lesser piece; that takes 200 points first, and it isn't taken back when a finer thing turns up.
- **The last of a trade** is learned in one of three ways:
  1. a lesson (3.4) from a person `trades.master` says is one;
  2. a **named work**: a unique piece of the trade's kinds that the hero carries, studied for two hours at any quiet place (an act of its own, `study`); it isn't harmed;
  3. from nobody: 100 points beyond the 200, so 300 in all.

  The masterpiece may come before it or after it: whichever is last makes the hero a master, in that turn.
- **The last of its kind.** Before a try, a taking apart or an improvement uses up an exact item that can't be had again, or the only copy of a thing above common, and `attainable` would be empty without it, the hero is told so and asked once (6.1): "There is no other horn that you know of. A master's piece would need it." If they go on, that is their choice.
  The first two are written down once, in `master_met`, whenever they happen, also before the points are there. It is a field of the trade's row: `study` is refused before its hours are spent while the trade isn't begun, and who gives the trade up loses it, with `masterpiece`. The third needs nothing written, since the points say it.
  It is there because worlds seldom have the other two. The engine draws nobody a master, and a person of the world becomes one only by lessons from another (`aspirations/lessons.will_teach`), so a world whose author wrote none never gets one; and of the three example worlds, none has a named work and one has masters, both healers. The owner decided for this third way (Q-963).
- **When the way to master is closed.** A trade ends at `able` only while `attainable` is empty: nothing above common that the hero knows of can be had, so there is no masterpiece, and nothing that being a master would open. This too is a state and never a mark: the page asks each time it is opened, and the level each time a piece is
  made that could be the masterpiece. When such a thing turns up, the way is open, and no practice was lost by waiting. The page says it as what the hero has found so far, since it can't speak of towns they haven't seen: "You know of nothing finer to be made in this trade." Where it is only a good that is missing, it names that: "You know a crossbow's making, but nobody you know of trades timber, and no ground you have seen bears it." The release warns of it (section 11).
- **Masonry** makes nothing to carry and stops at `able` too. Its practice comes from lessons and from hours as hands in a work (building-and-places.md, 6.6): 1 point for every four full hours of one go. A day has ten hours, so that is 2 a day at most.
  The first four full hours, or the first lesson, begin the trade as a first piece begins another, and it is one of the three. With three already, the hours are only paid work, and the page says why. One who doesn't want it gives it up; after that only a lesson begins it again, so that the next building doesn't (`left`, section 10). Until then hours at a work are only paid work, and the page says so.

### 3.3 Practice

A made piece gives practice by its definition: how rare that is, and how often the hero has made it. How the piece came out doesn't matter; one learns from a rough one too.

| The piece | Points |
|---|---|
| Common, first time | 2 |
| Uncommon, first time | 3 |
| Rare, first time | 4 |
| Epic or legendary, first time | 5 |
| The same definition again, second to fifth time | 1 each |
| After that | 1 for the first such piece of a day in the trade, whichever definition it is of, else 0 |
| Taking apart (4.3), once for each definition | 1 |
| A lesson (3.4) | 2 |

**A trade gains at most 5 points a day,** from all of these together; what is over is lost. That is what keeps a rich hero in a big city from being a master within a fortnight. **Only a piece that gave a point is counted** in `made`. One that gave none, because the day's limit left nothing or because the hero has no such trade, leaves the points of its definition for the next. In a small world those are the scarce ones. That the hero has made such a thing is kept all the same, as a row with 0: whoever sells or gives one away is known by it (section 9).

**What a trade gained on a day is kept apart from the trade itself** (`days`, section 10). Giving a trade up takes its practice and leaves the day's count, so a trade that is left and begun again in one day has what remains of its
five points, however often that is done, and its one repeat of the day stays spent.

For one who is able, a common piece gives nothing by any row of the table, neither the first time nor as the day's first repeat. So the way up leads through patterns, not through forty belts.
**But for this:** where nothing uncommon or rare of the trade can be made again and again, the first common piece of a day gives them the 1 point of a repeat; it is the day's one repeat (`repeat_day`), not a second beside it. "Again and again" asks `attainable` for a definition of those two rarities whose exact inputs, if it has any, come from an offer that fills up again or can themselves be made again and again.
Without it a hero in a trade with common things and one epic would stand still: the epic waits for the points (3.2) and nothing gives any. The points are `practice` of the trade and aren't the skill points
of ability-trees.md: skills and trades don't pay for each other.

**What it comes to,** for a hero who does nothing else:

| | Points a day | `able` (40) | `master` (160 more) |
|---|---|---|---|
| The most there can be | 5 | day 8 | day 40 |
| A lesson a day and one piece that still teaches | 3 | day 14 | 54 days more |
| A lesson a day and nothing else | 2 | day 20 | 80 days more |
| No teacher, in a world with three things of the trade | 18 points from those, then 1 a day | about day 30 | some 155 days more with a named work to study, some 255 without. That takes one of the three to be uncommon; where none above common can be made again, the day's common piece gives the same 1 |

What each row supposes:

- **The most there can be:** every day has a piece that still gives its points in full. That takes some forty different things of one trade, of a rarity the hero's level lets them make, each with its pattern learned, its goods bought and its hours free. A world would
  have to be made for it. The row is the ceiling that the daily limit sets, not a plan to follow.
- **A lesson a day and one piece that still teaches:** a teacher above the hero's level on every day (so from `able` on a master), within reach each day; the piece is the day's first repeat, or a new one now and then. From `able` on it has to be above common.
- **A lesson a day and nothing else:** the same teacher; no goods and no patterns.
- **No teacher:** no lesson at all; the three things are common or their patterns known; the repeats to the fifth are counted, taking apart isn't.
- In all of them the masterpiece comes on top, and the way isn't closed (3.2). The first three meet a master on the way.

The table is reckoned by hand to show the order of size. What holds is the count of section 14, which runs the rules on every fixture world, once for the best that world allows and once for a hero who plays plainly.

So a small world makes a trade slow and doesn't shut it (Q-947), with two limits. A trade in which nothing above common can be had ends at `able`, and there is nothing beyond it to open (3.2).
And a trade needs something to begin with. Where it has no common thing, taking an uncommon one apart begins it, and the second one taken apart teaches its pattern (4.3). **Where it has neither, only lessons lead to `able`,** since nothing else it has can be made before that. Without a teacher in the world such a trade can be begun and not followed; the page says that it takes a teacher, and the release warns (section 11, Q-964).
In the same way, where it has no common thing and nothing uncommon or rare that can be made again and again, one who is `able` gets on only by lessons from a **master**, since an able teacher has no more to give them (3.4). The page and the release say that as well.

### 3.4 Lessons

Somebody here who is able in the trade (`trades.able`), awake and not at odds with the hero, can give a lesson.

- **What they think of the hero** is their trust, from -100 to 100, in the tiers of `foundation/state/bond.py`. "At odds" is trust below 0. A stranger has 0 and isn't at odds.
- **Who will:** the person's own `teaches` decides as it does between people: "nobody" never, "anyone" always, "friends" when their bond with the hero is
  `at ease` or better (10; one finished quest of theirs earns that). With nothing written: those who are `at ease` with the hero, those whose aspiration is to pass it on, those of warm character
  (`character_of(…).trait("warmth") >= 4`), **and** those who keep a shop or a station, for coin. `lessons.will_teach` asks `ties` between two people
  of the world, which go from -3 to 3, so the hero's side has a function of its own beside it, with the same order of questions.
- **How long, how much:** two hours; twice the hourly wage of the place an hour, to them (`market_trade.payee`). From a `friend` (40) it is
  free (Q-948).
- **What it gives:** 2 points, and only while the teacher's level is above the hero's. **One lesson a day in all**, whatever the trade and the
  teacher: a hero with two trades has one lesson today, not two. A lesson never makes a master by itself.
- **With three trades already,** a lesson in another is refused before coin and hours are spent, and the hero is told that they would have to give one up first. Masonry that was given up then stays in `left`.
- **It does not count against their pupils** (`PUPILS_MOST`), and takes no `LESSONS` row: those are arrangements of weeks between people, run by the
  day's tick. The hero's lesson is one turn.

### 3.5 The day's hours

Paid work is held to `WORK_HOURS_A_DAY` (10) today by its own ledger, which knows only employers (`livelihood.worked_today`). Making has no limit but the
clock. From now on there is one sum:

- `crafts.hours` holds the day and the minutes spent that day on making, taking apart, improving, lessons, being taught or reading a pattern, studying a named work, and gathering. Every try is counted, a failed one
  too, by `HandsUsed{day, minutes}` beside its other changes. A new day starts it from nothing.
- **Spent today** is that and the hours of `worked_today`. One function, `trades.hours_left`, gives what is left, and `livelihood.work`, `craft` and gathering all
  ask it before anything is spent. Paid work goes on writing `WorkDone` and nothing else, so nothing is counted twice.
- **Everything is counted whole on the day it was begun,** past midnight too, as `livelihood.work` counts its hours today. What is begun has to fit in that day's hours left, and
  the next day starts with all ten. A night at the bench can so follow a day's rest and come before a day's work; over any run of days it is still ten hours a day, and what a hero
  who doesn't sleep pays is the needs' business.
- What doesn't fit in the hours left isn't begun: "That is six hours' work, and you have four left in you today." A piece takes ten hours at most (5.1), so every piece fits
  a whole day.

## 4. Patterns

A **pattern** is knowing how to make one definition. A common thing needs none. Anything uncommon or better needs its own.

| Rarity of the thing | Trade level | Pattern |
|---|---|---|
| common | none | no |
| uncommon | learning | yes |
| rare | able | yes |
| epic, legendary | master | yes |
| unique | can't be made, as today | |

The author may give one of the world's named recipes (section 5) another level or free it from needing a pattern.

There are three ways to a pattern, and a quest's reward may be the second.

### 4.1 Taught

A person teaches the patterns:

1. the author gave them (`teaches_patterns`, the twin of `teaches_powers`), with the author's price and hours;
2. else, derived: **of what they themselves sell**, in a trade they are able in, up to the rarity their own level opens. The hero can see the thing on
   the shelf, so there is nothing to explain.

`will_teach` for the hero (3.4) decides whether they will. The price is a quarter of the thing's value at the hero's level. It takes one hour for an uncommon thing, two for a rare one, three for an epic and four for a
legendary one. **A favour** instead of coin: the first pattern is free from a `friend` (40), and from anybody whose quest the hero has finished. The debt is counted per person
(`favours`, section 10), so ten patterns don't come from one quest, and a friend gives one for nothing, not all they know. What costs nothing anyway uses up no favour.
No pattern takes longer to teach than a day's ten hours. When several people here would teach the same pattern and the line named none of them, the
hero is asked which, with what each one asks and a card for each: of those who would teach them, and whose lesson the day still holds. A line that names
somebody who isn't here is told so; nobody else teaches it instead.

The hero needs the trade's level first. Hesta says so: "You'd only spoil good metal."

### 4.2 Written

An item may hold patterns (`teaches_patterns` on the item): a plan, a schematic, a cook's notebook. Read for an hour, it teaches those the hero's
level is enough for, and is used up when nothing is left in it. The rest stays in it, and the hero is told what level it wants.

**A writing can't be made.** `recipe` refuses any definition that holds `teaches_patterns` or `teaches_powers` or is a permit, whatever its kind; a named recipe for one is refused at release. Otherwise one common manual could be copied at a bench, read, and
copied again, and a teaching would come from metal and cloth. A blank book, or one that only tells something, can be made, if it has the `kind` `book` (3.1).

They are the author's, World Forge's, or the game master's rewards from the world's own items. Code derives none. Where such an item can lie (a site
room's loot, a shop, a quest's reward, a creature's table) is what those rules already are.

### 4.3 Taken apart

The hero takes apart a thing they carry, at the station it is made at.

- Only a made thing of a kind that can be made; not a unique, not a quest's item in use, not what is lent, hired, pledged or worn.
- It takes half the hours the thing takes to make. The piece is gone.
- **What comes back:** units of the groups of its recipe worth 30% of its value at base prices, rounded down for each. Where a shop of the world asks less for one than its value, 30% of that: a cheap thing gives nothing. What the hero has no room for (8.2) is left
  behind and lost, and they are asked before they begin (6.1).
- **The pattern:** a check, as in making it, one difficulty lower. Failed, the piece has still shown something: from the **second** piece of the same definition on, taking
  one apart always teaches it. The hero's level has to be high enough for the thing, or taking it apart teaches nothing, which is said before it is done; one who took two apart too early learns from the next, once they have the level.
- **One who hasn't the trade begins it by this,** if they have room for another (3.2), with the 1 point of 3.3. That first piece teaches no pattern, but it counts as the first, so the second of its definition does, if the level is enough for it.
- **Its 1 point is given once for each definition,** and is spent also when the day's limit leaves nothing of it: unlike a made piece (3.3), since what counts here is what was seen inside.
- **A stolen thing** taken apart is a theft hidden: if somebody present would know it (`goods.recognized` under the crime plan's rules for a thing seen
  worn), they do. What comes out carries no mark, as goods bought with stolen coin don't. The act itself is a row of the law's own (`acts`, by the id the thing's id ends in), so it stays
  when the thing goes. The act can't be given back whole any more, so its value stays owed, as that of a stolen thing that was sold does (`record.whole_back`).

Trying things blindly at a bench until something comes of it isn't in this plan (Q-942).

## 5. Recipes

### 5.1 The world's named recipes

An author can write a recipe for a definition; it replaces the code's shape for that definition and for nothing else:

| Field | Means |
|---|---|
| `makes` | the definition, and how many come out (1; 1 to 20 for used-up things; 1 to 10 for shots, counted in bundles) |
| `trade`, `level` | the trade and the level it takes; left out, by section 3.1 and the table of section 4 |
| `station`, `hours` | one of the four stations; 1 to 10 hours; left out, the shape's |
| `goods` | up to four groups of goods, each with its **share** in thousandths, adding up to 1000, as the code's shapes have them |
| `items` | up to three exact items, each with a quantity |
| `known` | true: nobody has to learn it |
| `note` | a line of the author's about it, shown with it and told to the narrator |

An exact input is what makes a recipe a reason to go somewhere: "the horn of a marsh stag". It is never what the hero has on, nor what is hired; when
all there is of it is what they have on, the refusal says so. A unit of goods counts once, as an exact input or for its group. One that a quest or an upgrade here
asks for is asked about first, as creatures' parts are (5.2).

**How much it takes** is the code's to say, because a thing's worth grows with the hero's level and a number written once would be too little at one level and too
much at another:

1. The inputs are to be worth `RECIPE_INPUT_K` (80%) of everything that comes out, at the hero's level, as for the code's shapes. That is the band of principle 4.
   Where the cheapest shop of the world asks more for the thing than its value, what comes out counts at that price: a shop buys at a share of its own price, and a potion worth 40 that
   one sells for 300 could otherwise be brewed for 32 and sold for 150 (found by the measuring of step 7).
2. The exact items count at what the ones given are worth, piece by piece (`gear_items.value_of`). A blade of the hero's first days is a cheap blade, whatever their level now.
3. The goods make up the rest by their shares, rounded up, at least one unit of each group. When the exact items alone are worth the 80% or more, the rest is nothing and each group
   takes its one unit. Such a piece costs more than it need, never less: it can't leave the band on the side that matters. The release warns when the inputs are worth more than
   the result at any level (section 11).

So a recipe with goods in it is in the band at every level by its construction. One with **exact items only** has nothing that grows, so it is measured at every
level from 1 to `budgets.MAX_LEVEL`: if the result is worth more than 1.25 times the items at any of them, the world isn't released. The exact items of such a recipe can't be gear, because
an old copy is worth less than the release would reckon with: gear as an input asks for goods beside it.

### 5.2 What counts as a good

`_carried_goods` counts only market goods today. From now on a **creature's part** of kind `material` also counts as `materials`:

- By worth: the parts used add up to `floor(sum of their values / the group's base)` units. A fine fang is worth more units than a plain one.
- The market's own goods are used first, then parts from the cheapest up, and the answer says which parts will go. If more than 20% of what goes in
  would be lost to rounding, the hero is asked first (6.1).
- Trophies and curios are never used up unless a recipe names them. Neither is a part an active quest asks for, or one that an upgrade
  offer of this settlement names: then the hero is asked (6.1).

### 5.3 Special materials

A special material stands in for a group and leaves its mark on the piece.

| Field | Means |
|---|---|
| `item` | the material's definition |
| `for` | the group it stands in for, and how many units it is worth |
| `gives` | one of: `material: <word>` for a weapon (what a creature's weakness and resistance already ask), or one property out of `gear`'s closed list |
| `on` | which kinds take it |

- One a piece, put in by name: "with the wyrm's scale". It takes the place of the group's units and needs the pattern and the level **able**.
- **A `material: <word>` isn't counted** against the number of properties a rarity may carry: it is what a weapon is, as gear-and-items.md section 5 has settled. It takes the place of
  the material the weapon's own words name, so a weapon has one. Only weapons take it.
- **Any other property counts.** It has to be one that the item's kind and rarity may have by the same section, and there has to be room for it. If the piece is full, it is
  refused before anything is spent.
- Worlds without a list derive one row for each elemental creature part (spirit and elemental `essence`) and for a dragon's scale: a resistance to the
  element its creature is of, on armour, shields and cloaks. A creature of no element gives nothing.
- A property that code only picked to make up a piece's number (gear-and-items.md, section 5) gives way to the mark; one its author wrote or its own words name doesn't.
- The element of a creature is what its author wrote it untouched by or resistant to, else the harm of its own powers, else what its name and tags say. The mark is the
  property `resists:<kind of harm>`: its wearer, the hero or a companion, takes half of that harm in a fight, as a creature that resists it does.
- Such a derived row stands in for the group the piece takes most of. A special material never stands in for more units than it is worth, so the band of 5.1 holds.
- Its worth counts among the inputs like an exact item's (5.1). Nothing in the engine gives a thing a higher price for a property or a material (`gear.value_at` knows slot, level and place), so the piece
  sells for what it would without the mark, and the band holds. The mark is for the one who carries it.
- The mark is in the made row (`gear_items.made_from` reads `material` and `properties` from the definition's row, which `craft` passes to it changed). So it is in the
  snapshot and the fingerprint, and two different cloaks don't stack.

### 5.4 The code's shapes, a little wider

- **Bows and other wooden weapons** take timber 700, cloth 300 at a workbench; **light armour** cloth 1000 at a workbench. Today both go
  through the forge's one shape for their family.
- **Shots:** each from one good: sling stones from stone, arrows and bolts from timber, both at a workbench; rounds from metal at a forge; the world's own types by
  what they are fired from. Common, and free to all as every common thing.
  - A shot is a plain thing without a value of its own, so what is made counts at `ammunition.worth`, which goes by the bundle's price.
  - A bundle can be worth less than one unit of what it is made from (rounds at 6 copper, metal at 15). So one making is **as many bundles as fill whole units**: the smallest number, from 1 to 10, whose units cost
    no more than the bundles are worth. With the base prices that is one bundle of arrows from one timber, one of stones from two stone, three of rounds from one metal. The hero may name more, up to 10. A number whose units
    would cost more than its bundles are worth goes up to the next that doesn't, or down when there is none up to ten, and the hero is told both numbers before it begins. Where
    ten bundles don't pay for a unit, the type can't be made, and it says so.
  - Only a type that some weapon of the world fires (`ammunition.resolve` over its definitions). Every world has the engine's five types as definitions, and rounds in a world without guns would be practice for nothing.
  - One hour for up to five bundles, two for more.
- **Focus, book, instrument:** as tools, at the workbench, by the trade of 3.1. For a book that is an explicit exception from "a curio can't be made", for the `kind` `book` alone, and never for one that teaches (4.2).
- Everything else stays.

`world-economy.md`'s gate holds for each: a recipe a world has no goods for can't be made, and it says so. A world has the goods it trades and those its grounds bear (8.1).

## 6. The check

As decided in Q-235: a d20 against a difficulty. Five or more over it, or a natural 20, is a rarity better; more than five under it, or a natural 1, a rarity worse, and never below common. Those are the
lines `crafting.craft` draws today (its docstring says "5 or more short", and is put right with this).

| Aimed at | Difficulty |
|---|---|
| common, uncommon | moderate, as today |
| rare | hard |
| epic, legendary | very hard |

- To the better of Intelligence and Dexterity comes the trade's level (3.2). The campaign's check setting moves it as before.
- **The step up never passes what the hero's level opens** (nor, for a pattern from before, the rarity of the thing itself; 10.1). One who is able and does a rare piece brilliantly gets a rare piece with its first improvement
  instead. Otherwise a lucky apprentice would make legendary swords.
- **The first improvement** given so is made as a seller's is: by the function section 7 takes out of `trade.improve`, which goes on until a number the player can read has changed.
- **A step from uncommon to rare gets it too.** Those two stand at the same place in their band (`gear.RARITY_STEPS` gives both 1): a rare thing has no better numbers than an uncommon one, only room for more
  properties. Without this rule one who is able and rolls well would come home with less than one who is learning. So a brilliant uncommon piece is, by the hero's level: `learning`, uncommon with one tier; `able` or
  `master`, rare with one tier. The other way round, a rare piece that comes out rougher is an uncommon one with the same numbers: it loses the room for properties, isn't a masterpiece and isn't what an order asked for.
- A piece with no trade behind it (a common one, by anybody) can still come out uncommon, as today.
- **Used-up things and shots have no tiers.** One that can't go up is done with less: if its recipe took two units or more, one is left over, of the group of goods that took the most (by name when two took the same; exact items and a special material don't count, and a recipe without goods leaves nothing).
  A second potion instead would double what the goods were worth, and a master would get it two times in three. A rough shot is a shot: shots have no rarity to lose.
- Before anything is spent, the hero sees the station, hours, rent, goods and the odds of rougher, as meant and finer (6.1).

### 6.1 Asking first

`craft` does a thing or refuses it today; it can't ask. Travel can: the first answer is a refusal that costs nothing and carries cards, and the card that says "go on" is the same act with a mark that it was asked (`travel._asked_first`, `PlannedAction.confirmed`). Trades do the same, once for all of
these acts:

- **What is asked, and its key.** One answer holds everything there is to ask about an act, so nobody clicks through three questions:

  | Asked | Key | Step |
  |---|---|---|
  | the plan of a piece: station, hours, rent, goods, the odds, and the number when it isn't the one named (5.4) | `plan:<definition>:<number>` | 1 |
  | giving up a trade (3.2) | `leave:<trade>` | 1 |
  | what comes out of a thing taken apart, what of it can't be carried, and when it can teach nothing (4.3) | `apart:<item id>` | 1 |
  | the last of its kind (3.2) | `last:<definition>` | 1; from step 6 on also for an exact input. An improvement takes goods and creatures' parts alone, so it loses nothing that is the last of its kind; `part:` asks about the parts |
  | more than 20% lost to rounding (5.2) | `rounding` | 6 |
  | a part that a quest or an upgrade offer names (5.2) | `part:<definition>` | 6 |
  | an own improvement: hours, rent, goods and the numbers it changes (7) | `improve:<item id>` | 8 |
  | a piece that isn't of the hero's making, for an order (9) | `unmarked:<item id>` | 9 |

- **What says that it was asked.** The "go on" card has `agreed`, the list of the keys that were shown. `card_act.card` copies it to a new field of `PlannedAction`, `agreed`, for `craft` and for `give`; like `confirmed`, only a card can set it, and a reading of the model's never does. The rule works everything out again and asks only
  for what isn't in the list. So an answer about one thing is never taken for another, and when something has changed in between, that is asked. The card holds the turn it was offered in, as every card does, and is refused after another turn.
- **Rolled by the player.** Where the player rolls for themselves, the act that was agreed to is then offered as a roll (`roll_offer`). `offer_card` builds that card from the reading alone, which would lose the list and ask again; it takes `agreed` along.
- **From the page** (10.3) the plan of a piece is already in view, and its button carries `plan:…`. Anything else is still asked.
- **A typed "yes"** is a line like any other and isn't tied to the question, as with travel: the card is the answer, and the question's text says so.
- Refused, the turn costs no time, no goods and no coin, and makes no roll.

## 7. Improving and mending one's own

The hero who knows the trade improves a piece themselves:

- one tier at a time (EV-5's tiers), up to the tier their level opens (3.2) and never past `MAX_TIERS`;
- at the piece's station, for half its hours; no fee, but the station's rent;
- for the groups of its recipe, worth 80% of what the tier adds to the piece's value by `gear.value_at` at the next position, at least one unit of
  each. An author's upgrade offer for that slot in this settlement changes nothing: that is the seller's way of doing it;
- without a roll, as from a seller.

An improvement doesn't raise what a piece sells for: `gear.improved` leaves its `value` as it was, for a seller's improvement and for the hero's own. So the goods are gone for good, and there is nothing here to
hold to a band; what is paid buys numbers, not coin.

The part of `trade.improve` that works out the new piece becomes a function of its own, used by both. The change is `ItemImproved`, as now.

There is no wear and no mending in the engine, and this plan adds none.

## 8. Gathering

### 8.1 What a place has

A place has a **stand** of each good its ground bears.

| The ground | Bears |
|---|---|
| mine | metal, stone |
| cave | stone, materials |
| forest, grove | timber, medicine, materials |
| lake, swamp, river, coast | medicine, materials |
| ruin | materials, stone |
| pass, hills, mountain | stone, medicine |
| plain, temperate | medicine |
| anything else; settlements and buildings | nothing |

It is read as the forage table is (`survival.forage_table`): nothing in a settlement or a building; else the place's site if the table has it; else its setting; else its
region's terrain.

`GATHER_SITES` becomes this table. An author may write a place's own in `yields`: which goods, out of the five of the table and `luxury` (a gem mine) and `fuel` (a
coal pit), and how much of them (8.3). `yields` counts wherever it is written, inside a settlement too: a coal pit in a town is the author's to say, and the table alone gives a town nothing.
**`yields` replaces the table for that place and adds nothing to it:** what isn't listed isn't borne there. A mine with only `fuel` written gives fuel, no metal and no stone; an author who wants all three writes all three, and an empty list is a ground that bears nothing.

**A good the world doesn't trade.** A settlement makes metal and stone only when a mine lies in its own region, and timber only with a forest there (`markets._basics`). So a quarry in a region without a settlement can bear stone that no market of
the world knows, as the one of The Market Road does. Today only gathered materials can be in that case, and they weigh nothing in the pack. From now on such a good is a good like any other:

- **What it is.** The good of its group that an author wrote, if there is one, else `goods:<group>`, by the engine's figures. `gear_items.definition` finds that one without a fallback in every world, as it finds the staples and the shots, and one function,
  `carrying.good_of`, gives group, base and bulk: the economy's row, else the engine's. `bulk_of`, `load`, `goods_carried` and `worth` read it, so it weighs what it weighs and can be lost, robbed or dropped as other goods are.
- **What it makes.** `crafting._base` gives the engine's base for every group that the world trades or that one of its grounds bears (`stands.borne`), as it does for materials today. So arrows can be cut from timber that nobody sells.
  Its definition has the shape of `markets.goods_definitions`, with a kind `goods` and a `price`, so `gear_items.value_of` gives what it is worth. These readers go by the definition and never by what an old row's snapshot calls it.
- **Which one,** where an author wrote several of a group (iron and silver), traded or not: the cheapest at base, then by id, since a go is counted in units and is to be worth about 30 copper. In a published world there are none yet: `published_world_setup` doesn't carry an item's `goods_group` and `bulk`, so every ground gives the engine's goods.
  This plan leaves that so. Whoever carries the two fields through also has to size and count a recipe by the goods that are put in, since `crafting._base` reads the first good of a group and `_carried_goods` takes any.
- **Who buys it** (Q-949). `_sell_goods` gets a branch of its own for it, because the ordinary sale takes one piece at a time and most shops' buy-back lists don't name goods. The buyer is the one the hero names, else the first of these that is here and can pay for one unit:
  1. a shop that has no buy-back list, or one that names `goods` or `material`, but never the permit office, which has no list either; of several the one with the most cash, then by id;
  2. at the market place, the settlement's market stall with the most cash (then by id), whatever it deals in: a holder with the service kind `MARKET_KIND`, a person's venture among them (`ventures.opened`). The provisions stall isn't one; it never buys back.

  Any of these shops and stalls can be named, the richest or not. Somebody named who is none of them refuses, as today. When all who would buy it lack the coin for one unit, the refusal is the one that is there: no one here has the coin to buy it just now. They pay half its base price for as many as were named and as their cash allows, worked out for the whole: `floor(count × base / 2)`, at least 1. The rest is as for other goods: a ban, what they know for stolen, the licence and
  `MOST_GOODS_AT_ONCE` come first. The buyer's cash goes down and the goods leave the world, as with everything a shop buys back. No market opens for it, no price moves and no caravan carries it. Where a settlement has neither buyer, nobody buys it, and the hero is told so.
- **What is asked first.** In this order: is it banned here (`laws.is_banned`, with the group from `good_of`)? Then it is refused as a banned good, also when the ban is why no market has it. Does some settlement accept it, only not this one? Then it is refused as it is now. Else nobody trades it, and the sale above is open.
  `crime.is_contraband` and `_banned_entering` take the group from `good_of` too, so that a ban on metal holds for a metal nobody trades.
- **What the bench says.** `crafting.craft` names a missing group by the good's name from `good_of`, and says "The market sells them" only where one does; else it says what kind of ground bears it.

### 8.2 A go

The hero names what they are after; unnamed, what the place has most of by worth. One go:

- takes two hours and a Wisdom check against moderate, with the level of the trade that gathers it better (3.1);
- finds a **plain go** of units if it succeeds, about 30 copper at base prices: metal 2, timber 6, stone 10, medicine 1, materials 3, fuel 15. A strong success adds a third of a plain go; being able adds
  another third, being a master two. The thirds are added up and rounded up once: `ceil(plain × (3 + thirds) / 3)`. So materials are 3 and 4 as today, 4 and 5 for one who is able, 5 and 6 for a master;
- for `luxury` finds one unit, on a strong success only: one is worth nearly three plain goes;
- takes them from the stand. When there is less, that is what there is;
- on a failure finds nothing, and the stand stays. The two hours are spent (3.5).

The hero may go again the same day, as long as the day's hours allow (3.5): five goes and no work, or one go and eight hours for an employer.

**Light is asked for once, at the minute a go begins.** Outdoors it has to be day or dusk then (`weather.season_and_daylight` for the place and that minute); a mine or a cave needs a light carried, at any hour. A go begun at dusk is finished, also
when it is night before the two hours are over; the next one is refused, and the hero is told that it is too dark to look.

**They take what they can carry.** Buying asks for room today (`carrying.room`), and gathering never did, because three units of materials hardly weigh anything. A go now takes the smallest of what was found, what the
stand has and `room // bulk` of the good (a good that an author gave no bulk takes no room); the rest stays in the stand. On foot, with room for ten, that is two of stone, three of timber, five of metal or fuel. A pack animal or a cart with the party makes it worth the walk,
which is what they are for. The hero is told before the go how much they have room for, and a go for which there is no room at all is refused before the hours are spent. What becomes of a find that doesn't fit is in 8.4.

Units don't grow with the hero's level. They are goods, and goods have the market's price.

### 8.3 Worked out, and back again

| Good | A full stand, in units: poor / fair / rich | A plain go's units come back in |
|---|---|---|
| timber | 12 / 24 / 36 | 9 days |
| materials | 6 / 9 / 15 | 6 days |
| medicine | 2 / 3 / 5 | 5 days in spring and summer; 10 in early spring, early autumn and late autumn; not in winter |
| stone | 30 / 50 / 80 | 6 days |
| metal | 4 / 8 / 12 | 10 days |
| fuel | 30 / 60 / 90 | 9 days |
| luxury | 1 / 1 / 2 | 30 days |

These are about half of what the plan first had. The measuring of step 7 found that a village whose one ground bears four goods paid a gatherer half as much again as a day's
work, for five hours of it.

- **How rich a ground is:** `fair`, unless the author says otherwise. The map gives a size to towns only, so it can't say. A row of `yields` is a good with, if the author
  likes, `rich: poor, fair or rich`. Nothing else about a stand is the author's.
- A stand is only written down once the hero has taken from it; until then it is full. Its row is `left`, **in sixtieths of a unit** of that good, and the day it was so. What
  has come back since is worked out when it is read, never past full, and only whole units can be taken; the sixtieths are kept, so going often doesn't lose any. A row that is
  full again is dropped the next time the place is gathered at. No tick runs for it.
- **What comes back** is a day's share for each day after the row's day up to today: a plain go's units over the days of the table, by the season that day was in. In sixtieths every share is a whole number:
  timber 40, materials 30, stone and fuel 100, metal 12, luxury 2, medicine 12 or 6 or 0. So ten days bring back two metal exactly.
  The seasons are the six of `foundation/core/seasons.py` with the world's own lengths (`season_on` on its calendar): so many days of each between the two dates, whole
  years by their sum. A season the world gives no days adds nothing. Only medicine asks for the season; for the rest every day is the same.
- The weather's effect on foraging (weather-and-seasons.md) applies to medicine on the check, as it does for food.
- A mine whose stand is empty says so and says when to come back. Nothing closes, and no price moves because of it.

### 8.4 Finds

On a natural 20 there is one thing more, from the place's list:

1. the author's `finds` for that place or that kind of ground: items with a weight;
2. else one unit of the best good the ground bears that wasn't asked for.

Each find of an author's list may be marked `once`; then it is found once in the campaign, and it counts as found when it is found, whether it was taken along or not.

**Without room for it,** it isn't lost and needs no second 20:

- Only trade goods take room, so a find that isn't one always goes into the pack.
- The unit of 2. belongs to the stand of that good. It is taken from there if there is room, and else simply left in it. When that stand is empty, there is no find.
- An author's find that is a good and doesn't fit is laid down where the hero stands: `ItemAdded` and, in the same turn, `ItemDropped`, as if they had taken it up and put it down, with `owner: hero` where `items.drop_item` would give it. It lies there until
  somebody takes it, and picking it up later is the ordinary picking up: no check, no hours. The hero is told that it lies there and what room it wants.

**Taking up goods asks for room too.** Buying does, and nothing else does today, so a hero could lay down what is too heavy and take it up again over the limit. From now on one function, `carrying.fits(simulation, row, quantity)`, says how many units of a thing the hero has room for: all of what isn't a trade good, and of a good what
`carrying.room` allows. Each way of taking something up asks it:

- **picking up** (`items.pick_up`): as many units as fit; refused with the bulk and the room when that is none;
- **fetching what is kept at a room or house** (`property._keep`, which writes its own `ItemPickedUp`): the same, row by row, each asked with the room that the rows before it have left, and the hero is told what stays there;
- **a theft from an owned floor** (`steal.floor`, which takes the whole row today): as many as fit, and its value is of those; refused before the roll when that is none;
- **a theft from a stall** (`steal.stall`, one unit): refused before the roll when it doesn't fit.

What is in a strongbox, a reward, and what somebody gives still come whatever the room is, as they do today.

### 8.5 Skinning and the rest

What a creature leaves stays as `loot` has it: it drops, by its grade. The hero's trades change nothing there in this plan.

## 9. Somebody wants something made

A shopkeeper who sells a trade's things and **knows that the hero is able in that trade** may **order** a piece. It is a quest, made and paid like a haul
(`hauling.py`), with its own source, `order`.

- **How they know.** Nobody is asked to guess from a stranger's face. A shopkeeper knows it when they keep a memory of it, or when word of it has come to their town:
  - **A memory** is a `MemoryNoted` of the kind `saw` about the hero, with the event `craft:<trade>` and importance 4 ("I saw the hero make a rare longsword; they know their trade"). `people_memory.witnessed` writes it from the turn's changes, as it writes what
    people saw of a fight, for a hero who is `able` or better when the turn is over: to those there and awake when the hero makes, or improves by their own hand, a piece of that trade above common; to one who is given, or whose shop is sold (`TradeRemembered.provider_id`, where that is a person; what was sold is in the `ItemRemoved` of the same turn), a piece above common that the
    hero has made before (its definition has a row in `made`, also one with 0; nothing in a pack says who made a thing, so what they learn is that the hero makes such things, which is true); and to one who taught the hero in that trade.
  - **Word** is the deed of a master's piece (section 12), once it has reached the settlement and names the hero there. Often there is none: a piece made with nobody outside the party there stays a record that never travels (`word/deeds._Maker.make`), the word may not know the hero's name, and it is dropped 60 days after it last arrived somewhere.
    So it is a bonus, and the memory is the road to rely on. A shopkeeper who makes an offer because of the word alone gets the memory with it, in the same turn, so they don't forget it when the word is gone.
  - One function, `repute.knows_craft(simulation, npc, trade)`, asks for both. Somebody who saw the hero as a learner knows nothing of the kind yet, and a memory that was crowded out by weightier ones is made anew the next time they see it. The player can bring it
    about: sell the good piece to the shop from which the orders are to come.
- **What:** a definition they sell, or one of the world's of a kind they sell, that the hero knows of, knows the pattern of or could learn here, and that is to be had in play (3.2); rare if the hero is a master, else
  uncommon.
- **When:** **one order in the whole world at a time,** offered or taken. A settlement offers at most one in seven days, counted from the day of its last **offer**, taken or not. It is offered in person by somebody present whose shop deals in it. An offer nobody takes lapses after a
  day, as a haul's does; that uses up the settlement's week and is no broken order.
- **What is written down.** The quest's row `order` holds what was agreed, and nothing of it is worked out again later:

  | Field | Holds |
  |---|---|
  | `shopkeeper` | the person who ordered; they are the quest's giver as well |
  | `market` | the settlement, for the week, for the thirty days and for where it can be taken |
  | `holder` | the shop's account, which pays |
  | `definition`, `rarity` | what is wanted, and the least it has to be |
  | `price` | the sum agreed, in copper, at the hero's level on the day of the offer |
  | `day` | the day of the offer |
  | `contract` | the account with the coin, made from the quest's id (`quest:order:<market>:<definition>:<day>`); it is opened when the order is taken |

  The day it is due is the quest's own `deadline_hours`, which runs from the taking.
- **Paid:** 95% of its value at the hero's level when it was offered, against the bid the shop would give otherwise, out of the shop's cash. The
  coin is put aside in a contract account at the taking, so it is there. A shop that hasn't got it offers nothing, and with one that has spent it in the meantime the order ends (below).
- **Due** in 14 days: the quest's own `deadline_hours`, which fails it wherever the hero is, also while it is set aside in the log.
- **How an order ends.** Each way has its status, and the status alone says what follows:

  | It ends because | Status | The coin | The settlement | What they think of the hero |
  |---|---|---|---|---|
  | the piece was handed in | `completed` | paid to the hero | its week goes on | as for any quest done |
  | the time ran out | `failed` | forfeit to its owner, the shop (`ContractSettled`) | orders nothing for 30 days | as for any quest failed |
  | the hero gave it up after taking it | `abandoned` | the same | the same | as for any quest given up |
  | nobody took it within the day (a "no thanks" is talk, and the offer stands till then) | `expired` | none was put aside | its week is used up | nothing |
  | the shop can't pay when it is taken | `expired` | none was put aside | its week is used up | nothing |
  | the shopkeeper has died | `expired` | back to the shop, by the same change as a forfeit | its week goes on | nothing |

  So the thirty days follow `failed` and `abandoned` of an order that was taken, and not everything in `hauling._ENDED`. A taking that finds the shop without coin isn't a refused turn, since a refused one leaves no change: it writes the status, and the shopkeeper says that they can't after all.
  **A promise about it:** a quest that expires counts today as a broken promise of the hero's (`people_memory._PROMISE_SETTLED`). For one whose source is `order` it settles none, because it never expires by the hero's fault, and the promise is closed without being kept or broken: `status: "void"`, a new value. A line's writer is told it as "came to nothing" (`people_memory._told`), the page has the same words for it (`PROMISE_LABELS` in `RpgWorldRail.tsx`), and conduct counts it as neither (`conduct/counting.py` counts `kept` and `broken` only).
- **It has to be made, not bought.** Buying the piece across the street and handing it over would be a trade of coin for coin. Nothing in a pack says who made a thing
  (`ItemAdded.made` means only that the thing is new, for the count of uniques, and isn't kept), so the piece is bound to the order **at the bench**:
  - when a craft comes out while an order is open, is of the ordered definition and at least of the ordered rarity, one piece of it is the order's, a row of its own if the recipe made several. That row carries `made_for: <quest id>`
    and its id ends in `!<quest id>`, the way a stolen thing's carries its act (`steal.marked`). So it never stacks with one that was bought, and the player sees "for Corlan" on it.
  - **How the player sees it.** The card of a thing (`gear_cards.card`) gets `made_for`, the shopkeeper's name and never the quest's id; so do its contract and its type in the web, and `RpgItemPanel.tsx` shows "For Corlan" on the piece, while the order is open. Without it two equal swords would lie in the pack and only one would be taken.
  - A piece that came out rougher isn't what was ordered and gets no mark; it is sold as any other thing. A finer one gets it, at the price agreed. A second one made is the hero's own.
  - The mark goes where the row goes: dropped and picked up, or improved (the new id takes the same ending). A strongbox takes the ending off an id today
    (`reducer._as_added`, for stolen things); it does so from now on only for a row with an `act_id`.
- **Delivered** by giving it to them. The quest's `give` step names the quest beside the definition (`made_for`), and `progress._is_given` then asks that the id of what was given ends in it.
  One without the mark is a gift like any other, and the hero is asked before it goes (6.1): "That isn't the piece they ordered: it has to be of your own making, for them. Give it all the same?"
- When the order is over without its piece handed in, the mark means nothing any more. The piece is sold or worn as it is.
- **Where the quest's code has to know it.** A haul is told by its own row on the quest, and each step asks for that row. An order gets a row of the same kind, `order`, and a branch beside each: the taking
  (`rules/player/requests.py`: `orders.taken` puts the coin aside, or refuses, or, when the shop hasn't got it, returns the end of the offer as its change, which `accept_quest` passes on without starting the quest), the payment (`rules/quest/arrival.py`: `orders.delivered`, beside `haul` and `shortage`; the quest writes no reward of its own beside it), and
  the forfeit (`orders.turn`, below).
- **The order of its questions** goes from cheap to dear: whether an order is open, the settlement's week and thirty days, who is present, `knows_craft`, and only then `attainable`.
- **Settled everywhere, offered here.** `orders.turn`, beside `hauling.offers` in the turn's consequences and built like it: first the coin of every taken order that is over without its piece goes back to the shop, and it is marked as broken if it is `failed` or `abandoned`; an order whose shopkeeper is dead and an
  offer that lapsed are ended, wherever the hero is and whatever they know. Only then comes the question whether a new one can be offered, which asks for a trade and a shopkeeper.

**No broker lists an order.** The shopkeeper asks because they know this hero can make it, and a board can't know that. So an order isn't registered as an opportunity, `OPENERS` and
`jobs.build` stay as they are, and the only way to one is the person who wants the piece.

## 10. State, changes and owners

A new section `crafts` of `simulation_state`, named in `foundation/state/sections.py`, with its accessor in `access.py`:

| Key | Holds | Bounded by |
|---|---|---|
| `trades` | by trade: `level`, `practice`, `master_met` (a person or a definition; empty where the last was learned alone), `masterpiece` (definition) | 3 |
| `days` | by trade, whether the hero still has it or not: `day` and `points` (3.3), `repeat_day` (the last day a repeat gave its point). A row of an earlier day counts as none | the trades of 3.1 |
| `left` | the trades that were given up and not begun again; only masonry's hours ask it (3.2) | the trades of 3.1 |
| `lesson_day` | the day of the last lesson, in any trade | one number |
| `hours` | `day`, `minutes` (3.5) | one row |
| `patterns` | by definition: `how` (taught, favour, written, apart, before), `from`, `at` | the world's definitions |
| `made` | by definition: how many that counted, from 0 to 5; a row with 0 says that the hero has made it and got no point for it | the same |
| `apart` | by definition: how many, up to 2 | the same |
| `stands` | by place, by good: `left`, `day` | the world's grounds, up to three goods each or the author's |
| `finds` | the `once` finds that were found, taken along or not (8.4) | the author's lists |
| `favours` | people who gave a pattern for a favour, with the quest | the world's people |
| `orders` | by settlement: the day of the last offer, and of the last broken order | the world's settlements |

**"By definition" is by the thing's definition, never by the id of one piece:** `gear_items.definition_id_of(row)` for what the hero carries, which finds it for a made, improved or stolen piece alike, and
the definition an offer's item was sold as for what lies in a shop, as `crafting._definition_of` finds it today. A thing of which neither gives a definition the world has can't be made, and teaches nothing.

**None of them is ever cut short.** Each is what keeps a rule ("the first time", "once", "not for 30 days"), and forgetting a row would open that rule again. They need no limit: every key is something the
world has, and each row is a few numbers. A hero who has made every definition of a world of 300 adds some 10 kB. Only a stand that is full again may go, since a full stand and no row are the same.

| Change | What it writes | Owner |
|---|---|---|
| `TradeChanged{trade, level, practice, day, day_points, repeat_day, lesson_day, master_met, masterpiece}` | `trades`; the trade's row of `days` from `day`, `day_points` and `repeat_day`; and `lesson_day` when it was a lesson. `master_met` and `masterpiece` are empty unless this turn brought them, and the reducer refuses a second. It takes the trade out of `left` | `craft`; `work` for a mason's hours at a work, which makes none while masonry is in `left` |
| `HandsUsed{day, minutes}` | `hours` | `craft`, `provision` (gathering) and `use_item` (a pattern read): the one that spent them |
| `TradeLeft{trade}` | `trades` and `left`; the rows of that trade's definitions in `made` go to 0 and those in `apart` go out, so that one who takes it up again learns again from the first piece, and people who knew that the hero makes such things still can. `days` stays as it is | `craft` |
| `PatternLearned{definition_id, how, source, at}` | `patterns`, and `favours` with `how: favour` | `craft`; `use_item` for a written one |
| `PieceMade{definition_id, counted}`, `PieceTakenApart{definition_id}` | `made`, `apart`. `PieceMade` is written for every piece; `counted` is true only when it gave a point (3.3), and else it makes the row if there is none and adds nothing. A taking apart always counts, since the second one teaches (4.3) | `craft` |
| `StandWorked{place_id, good, left, day, found}` | `stands`, and in `finds` a `once` find of this go, also one that was laid down | `provision` |
| `OrderMarked{settlement, day, broken}` | `orders`: with every offer, and again with `broken` when a taken one ended as `failed` or `abandoned`, never for one that `expired` | `orders.turn` in the turn's consequences, as hauls are |

A piece made for an order needs no change of its own: the mark is in `ItemAdded.fields` and `item_id`. An order's coin goes by the changes a haul's does (`ContractTaken`, a transfer in
`MarketGoodsMoved`, `ContractSettled`, `PurseChanged`). A find laid down is `ItemAdded` and `ItemDropped`, and what people know of the hero's trade is `MemoryNoted`.


- `craft` stays one mechanic. Its reading gains three slots: `craft`, the act, where nothing means `make`, as today; `trade`, one of 3.1; and `with` (in Python a reserved word, so the field has an alias), a carried material. The family takes an `item` or an `offer` today and nothing else, and a reading with another target is dropped (`FAMILIES`, `valid_readings`), so it takes a `person` and no target as well:

  | Act | Target | Second target | Slot `trade` |
  |---|---|---|---|
  | `make` | the thing: an item or an offer | — | — |
  | `take_apart`, `improve`, `study` | a thing carried | — | — |
  | `lesson` | the teacher | — | the trade. Left open, it is the only one they would teach the hero; with more than one, the answer asks which |
  | `pattern` | the thing whose pattern it is | the teacher. Left open, it is the only one here who teaches it; with more than one, the answer asks who | — |
  | `leave` | none | — | the trade. Left open, the answer asks which |

  An act with a target of the wrong kind is asked about like a `craft` without a target today (`craft_without_target`), and costs nothing. Reading a written
  pattern is `use_item`, as reading a power's writing is (`powers.learning.read`). Gathering stays under `provision`, and its reading gains the good.
- `rules/economy/crafting.py` keeps `recipe` and `craft`. New: `rules/crafts/trades.py` (levels, practice, lessons), `patterns.py` (who teaches what, taking apart), `materials.py`,
  `stands.py`, `orders.py`. `livelihood.gather` becomes a call into `stands`.
- `Foraged(kind="materials")` is no longer written. The kind stays in the model, for older turns.
- Rows in `rules-coverage.md`, `MECHANIC_OWNERS` and `CHANGE_WRITES`; nodes for the new modules in `scripts/rpg_system_map_data.py`, then `python scripts/system_map.py build`.
- Rolls: `craft.<definition>|<turn>` as now, `apart.<definition>|<turn>`, `gather.<place>.<good>|<turn>`, `find.<place>|<turn>`.

### 10.1 Campaigns that are already running

The new document version adds an empty `crafts`. A campaign from before could make anything that is known; from now on that takes patterns. So that nobody
loses what they had, the upgrade:

- writes a pattern (`how: before`) for every definition that isn't common, isn't unique, can be made, and that the hero **carries** or a shop in the settlement where the hero now is sells, epic and legendary
  ones too;
- makes the hero `able` in the trades of those, at most three: the trades of the most of them, then by the list's order. No trade if there is none.

**A pattern from before opens its thing whatever the hero's level,** and without the trade if it is one of those that didn't fit in three. It opens nothing else: another legendary thing takes a master. The check is
that of section 6, the step up stops at the rarity of the thing itself, and one that comes out finer than an open rarity gives a tier.

**What they carry.** Goods of the ground that weighed nothing so far weigh from now on (8.1). The upgrade writes the snapshot of each such row anew from its definition, so that old and new units lie in one pile. Nothing is taken from a hero who is over the limit by it: they walk and ride on as they are, and can sell, use or lay down goods.
They can't take up, fetch, gather, buy or steal more goods until there is room (8.4), and to leave a ride or a wagon behind whose room is needed is refused with that reason, as it is today (`session/turn/travel.py`, `rules/ride_acts.py`).

What a hero made years ago isn't on record, so it can't be more exact than that (Q-939). The first turn after says in one line what has changed. A new campaign runs the upgrade too; with no turn played it is left as it is: no trade, no pattern, no line.

### 10.2 What a turn costs

Nothing on a turn that isn't about a trade, but `orders.turn`. It looks through the quests for one of its source, as `hauling.offers` does and at the same cost, and returns when there is none and either the hero
has no trade or no shopkeeper is present. `attainable` goes over the whole world once; it is asked when the page is opened, when a piece is made that could be the masterpiece, for the first common piece of a day of one who is `able` in its trade (3.3), and as the last question before an offer (section 9), so on few turns, and its cost
is measured on the largest fixture world before step 1 is merged. The page is read when it is opened, not with every turn.

### 10.3 The page

Nothing in the web makes, learns or shows a trade today, and the session's payload is a list of named parts that `crafts` isn't among. It stays off it: the page has a route of its own.

- **The route.** `GET /api/rpg/sessions/{session_id}/trades`, in a new `edge/api/feature_routes/rpg_trades_routes.py`, with a response model of its own as every route there has. It is built by `edge/api/payloads/trades_view.py` from the rules' own functions, and holds:

  | Part | Each row holds |
  |---|---|
  | `trades` | the trade, the world's word for it, level, practice, what the next level takes, by which of the three ways the last can be learned that the hero knows of, the masterpiece they made, and the line about a closed way or a missing teacher (3.2, 3.3) |
  | `makes` | what they can make or know the pattern of: name, trade, rarity, station and where they know one, hours, rent here, each input with how much it takes and how much they have, the author's `note`, the odds, and if it can't be made here and now, why |
  | `known_of` | things of a trade that they know of (3.2) and have no pattern for: name, trade, the level it takes, and where they know the pattern could come from: a person by name, a writing they hold, or the thing itself taken apart |
  | `lessons` | who is here and would teach what, for how much and how long |
  | `hours_left` | of today |

  Every row that can be acted on holds its **card**, made by the server: the family, the target, the slots, what is `agreed` (6.1) and `offered_turn`, the turn of this answer. The web sends it back as it got it. `card_act.card` refuses a card of an earlier turn only when it carries that number, so a card put together in the browser would never be out of date.
  Nothing in it comes from outside `trades.known`. In particular it never says that there is something the hero doesn't know of.
- **The tab.** "Trades" joins the Character panel (`RpgCharacterTab` and `tabs` in `RpgLoadoutTabs.tsx`), as a component of its own, `RpgTradesTab.tsx`, with a query that is made when the tab is open and again after a turn.
- **What can be done from it.** Make, study, take a lesson or a pattern, give up: each is its row's card, sent as any card is. Taking apart, and improving from step 8 on, are actions of a thing in the pack (`buildSelectedItemActions`), beside its others. Those send a command and a payload of the loadout today, and know a thing by its name; these two are a kind of action of their own that sends the card the server put on the item's row, with the item's id and the turn. That card stands under a key of its own, `turn_cards`, by kind: `card` on the row is already the item's description (`_with_pack_actions`). `pack_actions` lists the two kinds only outside a fight.
- **A card may name more than the prompt lists.** The prompt gets twelve things (section 12), and a reading is only taken when its target is in the scene (`valid_readings`). So the scene holds all that can be made, taken apart or learned here, and only the prompt's list is cut.
- **Tests.** The view: a teacher who hasn't been met, a room that hasn't been cleared and a hidden thing are in none of its parts, and the masterpiece isn't chosen by them. The web: the tab with no trade, with three, with a closed way; each button sends its row's card unchanged, `offered_turn` included; the question's cards (6.1). The contract: a card of the last answer, sent after another turn, is refused with `stale_card`, and the tab reads the page again.

## 11. What an author writes

A play section `professions`. Its whole way, there and back, is that of `brokers`: `SECTIONS` and `parse_play_sections` read it from the canon; `PlaySectionsDraft` has a field that is `None` for a
draft from before, which leaves the canon's as it is; `play_sections_document` loads it into the editor's draft; `with_play_sections` writes it back, and takes it out when the author emptied it;
`published_world_setup.py` puts it into the world model. In one thing it follows `quests` instead: the editor shows a draft that was saved before the section existed with the world's own section filled in (`_view`, `play_section_authoring.py`).
For `brokers` it doesn't, so an author who opened such a draft would see an empty list, and the first recipe they added would replace all that the world has. A test loads a world with a full section, changes another
section, saves, and finds this one unchanged; a second opens a draft from before, adds one recipe, and finds the others still there. It holds:

- `trade_words`, `recipes` (5.1), `materials` (5.3), `yields` by place (in place of the table's goods, 8.1) and `finds` by place or ground (8.4);
- on a person: `teaches_patterns`; on an item: `teaches_patterns`.

**The forms.** An editor section is one flat list of rows (`rpgPlaySectionFields.ts`), and this one is five things, so it gets five entries in the editor that write into the one section:

| Entry | One row | Chosen from |
|---|---|---|
| Recipes | one recipe: the fields of 5.1, goods and items as small lists within the row | items, trades, goods groups, stations |
| Special materials | one material (5.3) | items, goods groups, kinds, properties |
| What a place gives | one place, with its goods and how rich each is. A row without a good is a ground that bears nothing (8.1), and the form says so; no row is the table | places, goods groups |
| Finds | one place or kind of ground, with its things, weights and `once` | places, grounds, items |
| Words for trades | one trade and its word | trades |

`_references` and its contract gain `trades`, `stations`, `goods_groups`, `grounds`, `gear_kinds` and `properties`, each the engine's own list. **`teaches_patterns` needs a form too:** its model, `teaches_powers`, has none in the web, so an author can't say today who teaches a power. `RpgEntityPlayFields.tsx` gets a list for people
(thing, price, hours) and one for items (things). Each code of a finding or a warning below gets its words in `describeFinding`.

**Taking a field out again.** The form clears a field by leaving its key out, and the save lays the form over the stored row, so the old value stays (`{**before, **replacement}`, `entity_authoring.py`). As stealth-and-intrigue.md, section 17, has it: the form sends `null` for a play field that was cleared, and the save takes out such a field. Which fields those
are is one named list on the server, and `teaches_patterns` joins it. The first of the four plans of 2026-12-22 that is built brings the rule; the others add their fields.

**An export.** An older install has to refuse a world that uses any of this, instead of opening it without its recipes. `bundle_version` gets two detectors, in step 4: a `professions` section that isn't empty, and `teaches_patterns` on a person's or an item's row; not the words anywhere, since lore may have them. The number is 5 while no
release reads 5 (v0.2.0 of 2026-11-27 reads 1 and 2), and after such a release the next one, which Vesper-9's `materialize.py` then has to write as well: it names its version itself. A world that uses neither is exported at the version it has today. Both are tested.

**`teaches_patterns` goes the whole way `teaches_powers` goes,** which is a longer list than the section's, because it sits on people and items: `lore_sections.py` (both the item's and the person's row),
`published_canon_projection.py` (`_OF_POWERS`, `_LEARNED_IN_PLAY` and their like for this package), `world_bundle.py`, `published_world_setup.py` (person and item), and in play `gear_items.KEPT_FIELDS` and the list of kept
fields in `trade.bought_items`, without which a written pattern that is bought or picked up is blank paper. The test buys one, drops it, picks it up and reads it.

**Refused at release:** a recipe, material or pattern that names an item, person or place the world doesn't have; a recipe for a unique, for a writing that teaches or for a permit (4.2); two recipes for one
definition; a special material whose property its kinds can't have; a recipe that needs itself, directly or through others; a trade, group or ground outside the lists; shares that don't add up to 1000; **a recipe
whose result is worth more than 1.25 times its inputs at any level from 1 to 30** (5.1). There is no way round the last one: it is the economy's rule, not advice.

All of these can be told from the published world alone: the worth of a good is the engine's base for its group, since a published world brings none of its own (8.1).

**Warned about:** a recipe whose inputs are worth more than the result at any level from 1 to 30, with the levels named ("at levels 1 to 3"); an exact input that nobody
sells, no creature leaves, no place bears and no quest gives; a pattern above uncommon that nobody teaches, nothing holds and nobody sells the thing of; a trade nobody in the world is able in; a
trade of which the world has nothing above common; one whose things above common can none of them be had (3.2); a trade with no master and no named work; a trade with neither a common nor an uncommon thing, and nobody who teaches it; a station that a recipe or a shape of the world needs and that nobody in it keeps. Of the four before the station, the first two say that the trade ends at `able` as the world stands, the third that its last step is learned alone and takes 100 points more, or, where nothing in it can be practised again and again (3.3), that a hero can't get beyond `able`; the fourth that a hero can't get on in it. Each names what would change it.
The warnings ask the same function as the page does, with everything in view, for a campaign that has just begun and a hero who is `able` in every trade, since else each thing that is made from another made thing would be warned about.

**What they run on.** The checks of a release get the published revision and nothing else, and an import is certified the same way. That isn't enough here: which ground a place has comes with the launch (`published_launch.ground_places`, which wants the world's record too), and so do the traded goods (`markets.founded`), what creatures leave and the engine's own things
(`with_definitions`). Without them every trade of every world would be warned about. So:

- the launch's pure steps that make these become two functions in a module of their own (`genesis/worlds/beginning.py`), which the launch calls too, so that the two can't come apart. They are two because the launch makes its weather, and the rest of the campaign, in between:
  - `begun_world(revision, world, opening, hero, present_at_start)`: the world model from `session_world_model` to `with_things`, and the hero's pack. The launch uses the hero on the way: the pack goes through `starting_pack` and `outfitted`, and the stalls that sell shots and tools are made from the pack, the tree, the path and the powers they know (`with_ammunition`, `with_powers`, `with_things`). So `hero` holds the pack, the level, the ability tree, the path and the known powers. `present_at_start` is the starting map's, and empty for a release.
  - `begun_economy(revision, world, simulation, purse)`: from the world's pressures and its creatures (`bestiary_mechanics`, which need the revision alone), over their habitats and what they leave (`all_drop_definitions`), rides and offices, to `founded`. Without the first two no creature would leave anything, and a trade that lives on one herb of theirs would be called closed. So a release gives it no more than the world model and an environment with the opening's day and calendar.
- **For a release the hero is nobody:** no pack, level 1, the world's own tree as `_tree(world)` gives it, no path, no known power, an empty purse. What a hero of some path would have brought to the stalls of the starting place is missing then. That is tools, supplies and shots, and the shapes of shots are asked for by the world's weapons as well;
- **which opening:** the first one of the world, by id; without one, the metadata's `starting_location` and the calendar's first day. Openings differ in the start, the day, the hero's pack and the first quests. The start and the day decide none of the warnings: people live and teach wherever they are, every quest of the world counts, and a stall's stock isn't asked about but whether it can come back. What an opening puts into the pack does decide something, since it may be the only copy there is, so the things of every opening's kit count as there (3.2, step 1). An archived opening can't be started: it is left out of both;
- the warnings are `professions_notes(revision, world, openings)`, named in the `notes` of `_view` beside `later_notes`, where the world is at hand. It gets the revision **with the draft's canon** (`revision.model_copy(update={"canon": drafted_canon})`, as the notes beside it do), or it would speak of the published recipes and not of those the author is writing. `_view` knows no openings yet: its callers read them in the same transaction (`world_library.iter_scenarios`). They are notes and stop nobody from publishing. A world whose map can't be read yet (`MapWorldIntegrationError`) gets one note, that this couldn't be looked at;
- nothing of it is asked at an import. What is refused above is asked there;
- `_view` runs at every opening and every save of the editor. Its time is measured before and after on the largest shipped world and written into the step's commit; if the notes add more than half a second, they are worked out when the author asks for them, by a button, and not with every save;
- the test for the move comes before anything else of the step: the documents of a launch of each shipped world, with a hero who has a path, powers and chosen gear, are the same byte for byte before and after.

**World Forge** writes the section in two parts: the model says a few plain things about an item while it writes that item, and code makes recipes of them (`genesis/forge/world_forge_professions.py`, new).

It can't go the way the creeds and polities are meant to go. Their contracts are put into the request by `_payload` (`world_forge_foundation.py`), and the providers that run today replace that part whole by the contract made from the topic's own fields (`generation_first_pass_provider.py`, `generation_recovering_provider.py`); an answer with any other key is refused.
So nothing of those three reached the model when this was written. Mended 2026-12-24: the blocks are declared fields of their topics ([world-forge.md](world-forge.md), "The systems built since").

1. **What the model may write.** Five fields of the topic `equipment_vehicles`, beside `item_kind` and `rarity` (`_ITEM_FIELDS`, `world_forge_profile_graph.py`), all of kinds the topics already have:

   | Field | Value | What the model is told |
   |---|---|---|
   | `made_by` | `usual`, or one of the six trades that make things | Only for an uncommon or better thing that is made in a way of its own; `usual` for everything else |
   | `main_good`, `second_good` | `usual`, or a group of goods | What most of it is made of, and what else |
   | `made_with_ids` | up to three things of the same topic | Only what it can't be made without: a horn, a core |
   | `teaches_making_ids` | up to three things of the same topic | Only for a plan, a manual or a notebook |

   Each item is written by a call of its own, which can't count the world's recipes, so the rule is one for a single item and no number is asked for. It can name things that aren't written yet, since the list of the topic's things is settled before the first is written, and every call may refer to it.
2. **What code makes of it.** `forged_professions(canon, world)` runs in `generation_publication.py` after `forged_polities`. An item whose `made_by` isn't `usual` gets a recipe: that trade, 700 parts of the main good and 300 of the second, or 1000 of the one that is named, or the shape's own when neither is; one of each of `made_with_ids`; station, hours and level by the rules.
   `teaches_making_ids` becomes `teaches_patterns`. Each is held to the import's own checks, the value band at levels 1 to 30 among them, and one that fails is dropped with a note, never repaired by guessing: the publication's provenance lists each as `<item>:<why>` (`makings_dropped`), and the World Editor shows it among the notes until the thing has a recipe, or the writing teaches something. At most twelve recipes are kept: those with an exact input first, then the rarer, then by id. No model is asked at this point.
   The five fields are then taken off the item's row in the canon, so the section and `teaches_patterns` are the only place a rule reads, and an author who changes one has changed it. The canon's facts keep them, as they keep every field of a topic: they are the record of what World Forge wrote, and no rule of the trades reads them.
3. **What code adds.** `trade_words` by the world's era, which its period or genre names (`rules/crafts/words.py`); a world before industry keeps the plain words. Special materials, yields and teachers are left out: the engine derives them (4.1, 5.3, 8.1), and an author can write them.
4. **For a world that has none,** "draft from lore" (`play_section_generation.generate_play_sections`, which asks no model) returns the section as it was written, and otherwise the trade words alone. It
   invents no recipes. Such a world plays by the code's shapes.

A trade that a settlement lives by and that has no named recipe is a note of the release, not a refusal.

The test runs a world through the providers that generation uses, with a model that is played by the test, and reads the five fields in the request it gets and the recipes in the world that is published (`test_world_forge_professions.py`). Nothing becomes of a world whose items were written before: one that is published stays as it is,
and one that is still being written keeps the topics and the fields it was begun with, since a run stores its own graph; its things then name no making, and it gets the era's words alone.

**The worlds that are shipped.** Worked out by hand from their sources, with the shapes of 5.4 and the grounds of 8.1, and without the people the engine adds at a first arrival:

| Trade | The Market Road | Aurelia | Vesper-9 |
|---|---|---|---|
| smithing | Nothing can be made: there is metal in the quarry's region but no timber, and every weapon asks for both. Nobody teaches it | Nothing can be made: no metal. Hollis Brask's lessons lead to `able` | Nothing can be made: no metal for its four guns. Brother Static's lessons lead to `able` |
| carpentry | A bow and a crossbow can be bought and taken apart, but there is no timber and no teacher | **Open to master:** the uncommon Skybridge Crossbow is sold and can be made | No timber |
| weaving | Ends at `able`: common cloaks alone. Two rare things can't be had | Ends at `able` | Ends at `able` |
| fine_work | Closed: its two things can't be had | Closed: one legendary thing, which the hero carries, and no metal | Closed |
| healing | **Open to master,** by one uncommon herb that one creature leaves half the time | Ends at `able`: a common potion alone | Ends at `able`, though it has the only two masters |
| cooking | Ends at `able` | Ends at `able` | Ends at `able` |
| masonry | Nobody teaches it | Ends at `able` (Orik) | Nobody teaches it |

So in three worlds two trades can be followed to the end, and none in Vesper-9. Without a change to the worlds, the first thing a player would see is a page of closed trades. Step 5 writes what is missing (Q-972), with nothing but this section's own fields, a few items and the sellers' lists:

- **The Market Road:** smithing, carpentry and healing. **Aurelia:** carpentry, which is open, and smithing with Hollis Brask. **Vesper-9:** healing, with its two masters, and smithing.
- For each of these trades: where its missing good comes from (metal in Aurelia and Vesper-9, timber in The Market Road and Vesper-9), as `yields` of a place the world already has; a common thing; an uncommon one that can be made again and again; a rare one that can be had; and a person or a writing that teaches it.
- Where it is written: The Market Road's `world.source.json`; for the other two `play-sections.json` and `lore-additions.json`, with Aurelia's checksum in its `materialize.py` made anew. A campaign that is running keeps the world it was launched from.
- Section 14's count runs on the three, and a test asks that at least these trades reach master in each. The other trades stay as the table has them, and the page says why.

## 12. The model

- **Reading:** the families `craft` and `provision` gain the fields of section 10. The things that can be made, taken apart or learned **here** are listed for the prompt, at most 12:
  those the player's words name first. An intent prompt version, its golden, and the intent gate.
- **Telling:** the narrator is told what was done, with whom, from what, how it came out and what was learned. It isn't told the odds. It may describe the work.
  What was done is stated in the turn's outcome lines, with the name of the piece, the pattern, the trade and the level it reached. Those lines are the evidence a turn's claims are held to today
  (`runtime:turn:outcome`), so a pattern or a level that was gained has to have its line; a test asks for one for each change of section 10 that the player should hear of. The outcome card
  (`outcome_facts`) gets a new kind, `craft`, for a pattern learned, a level reached and a trade given up: `FactKind` is a closed list there, and the web's types are made from it.
- **What that check can't do:** it matches a claim to its evidence by subject and by words (Q-14), and can miss a pattern the narrator made up beside a real one. It gives the hero nothing: only
  `PatternLearned` does, and the page and the card show what is known. The narration gate gets cases of a lesson without a new level and of a piece taken apart in vain, which are where a model would
  most like to say more than happened.
- **People** know a hero's trade by the memory or the word of section 9, once the hero is able in it, and by nothing else: a thing in a hand doesn't say who made it. The memory reaches a person's lines as their other memories do (`people_memory.recall`). The word is
  a deed of the news plan (`word/deeds.py`, "made a master's piece in Hesta's forge"), made by the turn in which the hero becomes a master. Its act, `mastered`, is new in `word/records.BASE_WEIGHT`, with the weight 3, and has no trait: it makes a name and says nothing of the hero's character. It carries no `text`, since a text is told as it stands, without the hero's name; it is told from its act, so `mastered` has its words in `word/telling._VERBS` and in `_ALONE` ("made a master's piece"), or it would read "mastered someone". `people_memory.IMPORTANCE` gets the kind's row for `craft:<trade>`.
- A recipe's `note` and a page's words are the author's text, untrusted in prompts as all world text is.

## 13. With the other plans

| Plan | What meets |
|---|---|
| world-economy.md | Sections 13 and 14 are finished by this. The coin book is untouched but for orders' contracts. Its simulation's bands are kept and widened (section 14) |
| npc-lives.md | The same trades and levels, read from `trades.levels`. The hero isn't in `aspirations`. The hero teaching a trade to somebody is out of scope |
| gear-and-items.md | Rarity, tiers, properties, materials and values are its. Nothing is added to the kinds |
| ammunition.md | Section 11 foresaw making shots |
| powers.md | Writings and teachers are built as its are. A focus is made here, never a power |
| disease-and-medicine.md | A remedy is a potion or herb by its definition: its recipe, or the shape, at the apothecary's table. A patient's plan isn't touched. A remedy never needs a pattern above uncommon unless its author says so |
| building-and-places.md | A workshop or a forge room is a station of one's own. A station in a place that is damaged works, one in a place that is shut or ruined doesn't. Masonry and carpentry help the hero's hands in a work: the trade's level (3.2) is added to the roll of that day's labour (`livelihood.work`'s, its 6.6), and to nothing else. If that plan is built later, masonry is lessons and gathering only until then |
| weather-and-seasons.md | The season on herbs; the weather on the check outdoors |
| undertakings.md, crime-and-law.md | A stolen piece taken apart (4.3). Forging papers and coin is out of scope |
| stealth-and-intrigue.md | A guise may have a craft's word. A fooled person teaches no pattern: that asks for the hero's own name |
| ability-trees.md | Trades aren't skills and take no points. No tree is changed, so a campaign's own copy of its trees doesn't matter |

## 14. Measuring

Added to `scripts/rpg_economy_sim.py`, on every fixture world, at levels 1, 5 and 10, with the bands it already has:

- each recipe, shot and special material: the result's value at most 1.25 times the inputs'. This proves the code's sizing; a world's own recipes are held to it at its release (section 11). An own improvement
  isn't among them, since it raises no value (section 7); what is checked is that it costs at least the goods of one unit a group;
- **a whole day at the bench, the odds counted in:** for each recipe, as many pieces as fit in the ten hours of 3.5 (ten of an hour's work, two of four hours), one after another. The goods are bought at the market's ask
  and the pieces sold at its bid, both moving with each trade as they do in play, up to what the buyers' cash allows; the value of each piece is the mean over all twenty rolls; the station's rent comes
  off. What is left is at most the level's quest reward a day, for a hero of every trade level with an attribute bonus of +3 and +5. The same for a day of the best mix: the dearest recipe first, then what still fits;
- a day of gathering and making from what was gathered: under the same figure;
- gathering for a month round one settlement's grounds: at most a day's paid work a day on average;
- orders: at most one quest's reward a week, the goods paid;
- taking apart everything a shop sells: always a loss.

**If the second fails** the first figure to change is the trade's bonus on the check, not Q-235's step.

And one count, by the rules alone on every fixture world, for each trade with at least one thing to make. It, and not the table of 3.3, is what the figures are held to. It plays each trade twice: **as well as that world allows** (each day the lesson and the pieces that
give most, of the things to be had there, with the hours of 3.5 and the travelling between teacher, station and goods), and **plainly** (one lesson or one piece a day, whichever comes first). It prints, for both, the days to `able` and to master, how many patterns were
used, by which of the three ways the last was learned, and where the way to master was closed. A hero who does nothing but their trade and has a teacher is `able` in 8 to 15 days of the calendar when played well and in at most 45 plainly, one without a teacher in no more than 40 when played well (a trade that takes a teacher or a master, by 3.3, is played with one only; where the world has none it is left out of the count and named), and nobody is a master
in fewer than 40. A trade with nothing to make, which masonry is before there are works, takes the 20 days of lessons alone and isn't counted. **If it fails** the first figure to change is a lesson's 2 points, then the 40 and 160; the limit of 5 a day stays.

**What was measured** (`scripts/rpg_trades_sim.py`, `scripts/rpg_trades_practice.py`; the fixture worlds and the three published ones):

- Every band holds. A bought-in day at the bench pays next to nothing: a made piece sells for about two thirds of what its goods cost, for a master too. What pays is gathering one's own goods first
  (at most 0.48 of a quest's reward) and gathering alone (at most 0.94 of a day's work, in Aurelia).
- Three figures were changed for it: a recipe is sized by a shop's price where that is the higher (5.1), a cheap thing gives back no more than it is sold for (4.3), and the stands of 8.3 were halved.
- `able` takes 8 to 11 days with a teacher and 8 to 39 without; plainly 20 to 22. A master takes 62 or more days where one teaches, and some 255 to 265 alone.
- Fine work has nothing to make in Aurelia and Vesper-9, and in Market Road only what can't be begun without a teacher. Weaving and cooking stop at `able` in all three, since nothing above common can be made.

## 15. Build order

| Step | What | Model gate |
|---|---|---|
| 1 | `crafts` state, upgrade, trades and practice; levels on the check and what they open; the shapes of 5.4; patterns taken apart and taught by derived rules; what the hero knows of (3.2); asking first (6.1); the page, its route and its tab (10.3) | intent, narration |
| 2 | Lessons, favours, masters | intent |
| 3 | Gathering: grounds, stands, goods asked for, finds | intent |
| 4 | The play section, its checks, its five entries in the editor and the fields of people and items; the notes of a release, with `begun_world` and `begun_economy` taken out of the launch first; the bundle's version: named recipes, written patterns, `teaches_patterns` | — |
| 5 | The three shipped worlds get their trades (section 11, Q-972) | — |
| 6 | Creature parts as goods; special materials | narration |
| 7 | The measuring of section 14 becomes a gate | — |
| 8 | Improving one's own | intent |
| 9 | Orders; "For Corlan" on the thing's card | narration |
| 10 | World Forge's four fields, and code makes the section of them | forge |

Each step runs the unit suites, the playthroughs, and the published-world golden with its difference explained. Step 1 changes what can be made, so its golden changes on purpose, and so does step 5's. Steps 1, 4 and 9 change what the web is sent, and each step that changes something the page shows has its part in the web: `npm --prefix web run api:generate` and `api:check`, the component's tests
and the build belong to each. Until step 5 is in, the page of a shipped world is mostly closed trades, so steps 1 to 5 go out together.

Playthrough scenarios (31 to 40 came with the tenth draft, 41 to 45 with the eleventh, 46 to 48 with the twelfth, 49 to 53 with the fourteenth, 54 to 56 with the fifteenth):

1. A hero without a trade makes a common cloak; is `learning` weaving; is refused an uncommon one, and told who here would know the pattern.
2. They buy one, take it apart, fail to learn, take a second apart and know it.
3. They make it, twice well and once rough, and each gives practice. The sixth gives a point if it is the day's first such piece, the seventh the same day none.
4. A lesson; a second the same day is refused; a teacher no better than the hero gives none. A stranger who keeps a shop teaches for coin; one written `teaches: friends` doesn't at trust 9 and does at 10.
5. A pattern for a favour, once; the second costs coin, also from a friend.
6. A page with an uncommon and an epic pattern teaches one and keeps the other.
7. The way to master: 200 points and no master's lesson: `able` still, and the page names the three ways. The lesson, the masterpiece, a master.
8. An able smith rolls a 20 on a rare sword: rare, with one tier. An epic one stays shut. The same roll on an uncommon sword, by one who is learning and by one who is able: uncommon and rare, both with one tier and the
   same numbers. A rare sword that comes out rougher is uncommon and no masterpiece.
9. A wyrm's scale in a cloak resists fire in the next fight; a second special material is refused before anything is spent.
10. Parts are used from the cheapest, and one that a quest asks for isn't without asking.
11. Metal in a mine until the stand is empty; back after ten days for one go; herbs in winter don't come back.
12. A hero on foot in a quarry goes home with two of stone and the rest is still there; with a cart they take the whole go; with a full pack they are told before the two hours. Two hours of gathering that finds nothing and eight for an employer; a tenth hour is the last, and neither work, a go nor a piece can be begun. The next day all can.
13. An order taken. The same thing bought and handed over is a gift and pays nothing; one made and one bought lie apart in the pack; the made one is paid from the contract, also after it was dropped, picked up and improved.
14. An own improvement up to the third tier as `able`; the fourth refused.
15. A campaign of version 69 is loaded whose hero carries a legendary blade that isn't unique: patterns for what it carries, the trades that go with them, one line said. They can make that blade, and no
    other legendary one.
16. A world with no goods for medicine: no potion, and why.
17. An order is taken and the hero goes two towns away for three weeks: it fails on its day, the shop has its coin back, and for 30 days that town orders nothing.
18. A hero with two trades: one lesson in the morning, the second trade's refused the same day.
19. A medicine stand emptied in late autumn, read again through winter and early spring, in a world with the usual year and in one whose winter has no days.
20. A recipe with an exact horn and metal at levels 1, 10 and 30: more metal each time, the horn once; at level 1, where the horn is worth more than the piece asks, one unit of metal. The same with the
    horn alone: the world isn't released.
21. A gem mine: one stone on a strong success, two in all on a rich ground, the next after 30 days.
22. A weapon with every property its rarity may carry takes a special material that gives `material: silver`, and is silver in the next fight; one that gives a property is refused before anything is spent.
23. A hero who has worked four hours begins a six-hour piece at eight in the evening: it is done at two, the day before has its ten hours, and the new day begins with ten. Paid work begun at that hour counts the same.
24. A stolen cloak is taken apart: what comes out has no mark, the theft is still on record, and its value stays owed.
25. A forged world, written through the providers that generation uses, whose model named a trade for three items, one of them made with a thing the world doesn't have and one out of the band at some level: one recipe is kept, two are noted, and the world is released. The four fields are gone from the items.
26. A day with a lesson, a first rare piece and two repeats: five points, not eight. A trade given up and taken up again begins with the first piece as new. A mason who gave it up and works eight more hours at a building is paid and is no mason; one lesson makes them one again, and the hours count from then. With three other trades by then, that lesson is refused, and costs neither coin nor hours.
27. A world whose only smith's thing above common is an uncommon shield: with the points, the last of the trade learned in any of the three ways, and that shield, the hero is a master. In one with nothing above common the
    trade ends at `able`, and the page says why.
28. Rounds are made three bundles at a time from one metal; one bundle named is answered with three, and four with five. In a world where nothing fires them there are none to make. A brilliant making of a potion that can't go up leaves one unit of its goods over; one that took a single unit
    leaves nothing.
29. The Market Road's quarry, whose stone no market of that world trades: on foot, two units, which weigh what stone weighs; with a cart, the whole ten. No shop there buys stone, so the richest stall of the market takes all ten in one sale, for half of ten times the base price, from its cash. No weapon of that world fires sling stones, so there are none to make. In a second world with a sling and the same quarry they are made. In a third the only market bans stone: it is refused there as a banned good.
30. A day with a lesson and an uncommon first piece, then a rare first piece: no point for the last, and the next day the same definition gives its four. A common manual that teaches a pattern is refused at the bench.
31. A cook gives the trade up and begins it again three times in one day, each time with a first piece: five points in all, and none after that until midnight.
32. A smith in a world with no master and no named work: at 200 points still `able`, at 300 with the masterpiece a master. What is asked for as the masterpiece, in worlds that each have an uncommon shield on sale beside it, is the shield every time: when the only rare sword is sold nowhere, left by nothing and taught by nobody;
    when it is of plain goods and nobody has its pattern; when its one writing was sold once, never comes back and was read by nobody who has the level; when only a region's fallen master carried it. In a fifth the rare sword's stock is 0 today and fills again: the sword it is.
33. An author's `once` find that is a good of bulk 5, found with room for 2: it lies there. The hero sells what they carry, comes back and picks it up without a check. A later 20 at the same place doesn't give it again. The unit of another good that doesn't fit is still in its stand.
34. An order is offered on day 10 and nobody takes it: over on day 11, none there until day 17, and no thirty days.
35. An order is open in one town, and in a second one a shopkeeper who knows the hero stands before them: no offer until the first is over. Then the second town offers, though the first one's week isn't out.
36. The hero is able and a stranger to the shop: no order. They sell the shop an uncommon blade such as they have made: the keeper remembers, and an order can come. Buying the same blade and selling it on without ever having made one tells nobody anything.
37. A mine whose author wrote only `fuel`: no metal and no stone, and the bench doesn't send the hero there for them.
38. A go begun at dusk ends in the dark with what it found; the next is refused as too dark. In a mine the same two are open at any hour with a lamp, and neither without.
39. A blank book of the `kind` `book` is made at a workbench; one without the `kind` is refused as a curio; a manual is refused as a writing.
40. A named recipe with a horn that nothing in the world leaves: the release warns of it; in play the page shows the recipe, says that nothing here is known to give a horn, and doesn't count it for the masterpiece.
41. Five points on one day, then a rare sword that gives none, sold to the smith the same day: she knows the hero makes such swords. The next one gives its four points.
42. An order is taken when the shop has spent its coin: it ends, nobody thinks the worse of the hero, a promise about it isn't broken, and there are no thirty days. The same when the shopkeeper dies on the ninth day, and the shop has its coin back.
43. A masterpiece made alone at the hero's own forge: no word of it goes round, and a shop that never saw a piece of theirs orders nothing. One made before three people in town: an offer comes from a shop that knew by word alone, and the same shop still knows a year later.
44. A named blade is studied by somebody who hasn't begun smithing: refused, no hours spent. A smith who studied it gives the trade up and begins again: it has to be studied again.
45. Six units of metal (2 of bulk each) and four of timber (3 each) are kept at the hero's house and there is room for a bulk of 15: the metal is fetched and one unit of timber, and three units of timber stay. A thief with room for two units takes two of five from an owned floor, and answers for two.
46. A smithing world with a belt buckle, an ordinary knife and one epic blade, no master and no named work: the smith makes a knife a day and is at 300 points in the end, tries the blade and is a master. The same when the one thing above common takes a horn of which there is only one: a smith who would use it at 60 points is asked first, and one who keeps it has a masterpiece to make at 200. A second horn lies in a room the hero hasn't been in: they are asked as before, and afterwards the page says that the way is closed, until they find the room.
    With an uncommon shield beside them that can be made any day, the knives give an able smith nothing.
47. A trade whose only things are an uncommon crystal and a rare ring: the hero takes a crystal apart and has begun it, takes a second apart and knows its pattern. In a trade with a rare cloak alone and no weaver, the page says that it takes a teacher.
48. A hero with three trades makes five common cloaks, gives one trade up and makes a sixth: weaving has begun, with the 2 points of a first piece.
49. A hero at 200 points in smithing, with the last of the trade learned, knows of an uncommon shield; a rare sword lies in a room nobody has cleared, and a person they haven't met teaches it. The page names neither, and the shield is the masterpiece. In a second campaign they saw the sword on a wall before: there the shield isn't enough.
50. The hero types that they make a sword out of the last horn: they are shown station, hours, rent, goods, odds and that there is no other horn, and nothing is spent. They choose to go on: it is made, asked nothing more, also where the player rolls for themselves. Had something new to ask about come up in between, such as a quest that names a part of it, the card would bring that question. A typed "yes" makes nothing.
51. From the page a common belt is made by its button without a question. The page stays open while the hero says something to the smith; the button of the old page is then refused as out of date, nothing is spent, and the page is read anew. The same with "Take apart" on a thing in the pack.
52. A world is exported whose only new thing is one row of `yields`: an install that reads less than its version refuses it. One with none of this has the version it had.
53. In each of the three shipped worlds the trades that section 11 names for it are followed to master by the rules alone, and an order for a rare piece shows "For …" on the one that was made and not on the one that was bought.

## 16. Out of scope

- Blind experimenting (Q-942); random recipes; recipes made up by the model in play.
- Wear and mending; quality beside rarity and tiers.
- The hero teaching a trade, or having hired hands make things. A business of theirs already sells (`ventures`).
- Farming, fishing and breeding; licences, guild rules and owners' rights on a ground. A guild's monopoly on a trade would be politics.
- People of the world using patterns or stands: their making is the market's.
- Forged papers and false coin.
- Orders on a broker's board.

54. The Market Road: a Keenleaf that the Icefang Alpha left is taken and used up in a potion. The page still knows of it, and the way to master in healing is as open as before. A pelt that a wolf left, which the engine made, is taken and sold: the bestiary's name keeps it known. A hero who has never met the beast isn't told of the herb.
55. Before the first turn the page is opened: what the stalls of the starting place sell is known. A town the hero has only heard of adds nothing, and neither does the reward of a story's quest that nobody has offered.
56. "I give up weaving", "teach me smithing" to a smith, and "show me how that shield is made" with two smiths present: the first names its trade and is asked once, the second is a lesson with the smith, the third asks which of the two. "I give it up", with two trades, asks which.

## 17. Questions for the owner

The owner decided all of them on 2026-12-22, as recommended. Q-963, Q-964 and Q-972 came up after the others were decided.

| Q | Question | Recommendation, taken |
|---|---|---|
| Q-939 | Today anybody can make anything the world knows. Should things better than common need a trade and a pattern? | Yes: without it there is nothing to discover. Running campaigns can go on making what they carry and what is on sale where they are, of any rarity, whatever their level (10.1) |
| Q-940 | How many trades may the hero have, and are they forgotten? | Three, as everybody else; one can be given up; none is lost by neglect |
| Q-941 | Are trades a growth of their own, or part of the ability trees? | Their own: they grow by making and by teachers, cost no points and work in worlds whose trees say nothing of them |
| Q-942 | Should the hero find recipes by trying things at a bench? | No. It turns into guessing at a list. Taking things apart gives the same pleasure with an answer |
| Q-943 | May a masterly result still go a rarity above what the hero's level opens? | No: it gives a tier instead, and a potion leaves some of its goods over. Otherwise luck jumps over the whole road |
| Q-944 | Do grounds run out? | Yes, and come back within days or weeks. Never for good: a player shouldn't be able to ruin their own region |
| Q-945 | Should people order pieces from the hero? | Yes, one at a time, paid from the shop's real coin |
| Q-946 | May common creature parts be used as materials without a recipe that names them? | Yes, by their worth, and asked about when a quest or an offer wants them |
| Q-947 | How long should a trade take a hero who does nothing else? | One to two weeks to be able, forty days at least to be a master, and slower in a small world but never shut (3.3). A hero who also adventures takes a season or more. Halving both is one number each |
| Q-948 | Does a friend teach for nothing? | Lessons yes, from trust 40; patterns only the first, and one more for a quest finished for them. Otherwise one friend is a free school |
| Q-949 | Who buys a good of the ground that no market of the world trades (8.1)? | A shop that takes anything or takes goods, else the market's richest stall, at half its base price from their own cash. So every ground is worth a visit and no new market opens. The other way is that nobody buys it, and the hero is told so before the hours are spent |

| Q | Question | Recommendation, taken |
|---|---|---|
| Q-963 | Must a hero who wants to be a master find one, or a great work to study (3.2)? Most worlds have neither: a person becomes a master only by learning from another, and the example worlds hold no named work and two masters, both healers | No, if they are ready to go on longer: 100 points of practice more (300 instead of 200) do as well. So a teacher is worth finding and no world shuts the step, as Q-947 asks. The other way is that the trade stops at `able` there; that keeps mastery rare, and in most worlds out of reach. (The tenth draft recommended stopping. That was before it was known how few worlds have either.) |
| Q-964 | A trade whose world has neither a common nor an uncommon thing of it can't be practised by one who isn't `able` yet (3.3). Is it right that it then takes a teacher, and from `able` on a master, if nothing in it can be made again and again? | Yes: such worlds are few, one plain thing added by the author mends it, and the release says so. The other way is to let a beginner make rare things there, against the table of 3.2 |
| Q-972 | Should the three shipped worlds get what their trades lack, as part of this plan (section 11, step 5)? As they are, two trades in all three together can be followed to master, and none in Vesper-9 | Yes: two or three trades in each, with a place that gives the missing good, something to make at each rarity and somebody who teaches it. It is a few days of writing and no new rule. The other way is to leave the worlds alone; then the feature is mostly shut in the worlds a new player sees first |

## 18. The test of success

A player can say what their hero does for a living. They know one person who taught them, one thing they took apart to learn it, and one place they go for what it takes. They carry something no shop sells, made
from something they brought back themselves. And no part of it pays better than adventuring.
