# After Hollowmere: what comes next

Status: **first draft, 2026-12-29; not reviewed, not built.** The owner asked for it after the Hollowmere playthrough
([playtest-hollowmere-2026-12-28.md](../playtest-hollowmere-2026-12-28.md)): "write the plan for 1-7 in a file. for
upkeep, have it an option to auto eat and drink, on by default". That option is decided. The same day the owner added
three things to section 4 (a warning when a companion is under-armed, a damage pick, picks past level 9) and asked for
section 8, the party in the Pack and Character panels. From a review of the RPG they then added the missed actions (1b), the
speed of ordinary turns (0b), the boss fights (4e), first-time help (9), the failing test (10) and their own playtest (11).
A second review, of the first draft, tightened sections 0, 1, 2, 5, 6 and 7 and added the final acceptance (12). With it the
owner decided that **buying** food and drink by yourself is an option of its own, apart from eating and drinking (section 3).
The open questions are Q-1131 to Q-1146, at the end, each with a recommendation.

| # | What | Size | Stored shape |
|---|------|------|--------------|
| 0 | Faster turns: a day of the world, then the ordinary turn | small, then medium | none |
| 1 | Fewer missed actions; the game remembers what it asked | small, then ongoing | a new section |
| 2 | Letting days pass | medium | none expected |
| 3 | Eating and drinking by yourself, and buying the food by yourself: two options | medium | none (two settings) |
| 4 | Companions' blows grow with their level; a damage pick, picks past level 9, a warning when under-armed; boss fights of the right length | medium | none |
| 5 | The Forge's promised rewards are paid | medium | world content |
| 6 | A drawn place no longer saves the whole world | medium | migration |
| 7 | Shorter lists of people; the price of a room | small | none |
| 8 | A tab for each companion in the Pack and Character panels | medium | none |
| 9 | First-time help, and the player guide in the app | small | none (a browser note) |
| 10 | Small repairs: the failing test, the outdated notes | very small | none |
| 11 | The owner's two-hour playtest | the owner's | none |
| 12 | Final acceptance: a month in Hollowmere, then the owner plays it | medium, then the owner's | none |

**Build order:**

1. **10**, the small repairs: minutes, and the test suite is whole again.
2. **1**, the actions the game misses, first of the real work (1b's sorting of the misses, then 1a and the rest). **0** runs
   beside it, and shares no code with it.
3. **9**, first-time help, so that it is there for the owner's playtest.
4. **11**, the owner's two hours. What they find comes before everything below.
5. **3**, then **2**, which needs both a cheap day (0) and a hero who feeds themselves (3).
6. **4** with the boss fights, then **8**, which shows its warning and picks.
7. **7, 5, 6**.
8. **12**, the final acceptance, once everything above is in.

Every number below is a first value for the playthrough suite and the balance simulation to tune.

## 0. Faster turns

### 0a. A day of the world

**Today.** Measured on 2026-12-29 on a copy of the playthrough's long campaign (2,310 turns, a 14 MB document): an hour
of world time takes 0.02 s to work out, a day 4.5 s and three days 15.8 s. So a week would take over half a minute, and
every ordinary turn that crosses midnight already pays the 4.5 s.

**Why.** In a profile of one day, about 70% goes to one question: `person_settlement` (`rules/word/reputation.py`) asks
`nearest_settlement` (`rules/word/travel.py`) for each person, and each asking builds the whole road network again. It
was built 3,289 times in the day. The askers are `rules/undertakings/people.residents`, the aspirations' steps
(`rules/aspirations/`) and the planning of meetings (`rules/social/meetings.py`).

**Change.** The road network is built once and searched backwards, once from each settlement. That gives every place its
nearest settlement for a few dozen searches, where today each person asks for a network of their own.

- **The answer must not change.** Today "nearest" is by whole days, and settlements the same number of days away go by id.
  One search from all the settlements at once would go by minutes and pick another town in those cases. So it is one
  search for each settlement, then today's rule, with the world's means of word (a telegraph, a feed) applied as now.
- **It is worked out again when anything it read has changed.** For the roads (`_edges`) that is: the routes and their state,
  the world's flags, sieges, mended roads, floods and fires on the road, and a new season. For the places: a settlement
  that begins or ends, or a place that joins one. What the hero holds and wards do not count, since word doesn't ask for a
  permit.
- **It lives with the turn's own facts** (`TurnWorld`) and is handed to those who ask, never kept in a module, so rules stay
  pure.

**Done when**

- the same day gives exactly the same changes before and after (a comparison over 30 days of three worlds);
- a test asks both ways after every change of a day that closes a road, floods one, besieges a town and turns the season,
  and the two never differ;
- a day of this campaign takes under 1 s, and a week under 6 s;
- `src/tests/rehearsal/rpg/turn_overhead.py` measures a midnight in a large campaign, so it cannot creep back.

If a week is still slow after this, profile again before building section 2.

### 0b. The ordinary turn

**Today.** The game's own work in a turn takes 204 ms at 1 MB (p95, 2026-12-22) against a limit of 150, with 34 database
statements at the median against 20. In October it was 132 ms and 20. The slowest turns hold a full pass of Python's garbage
collector, 42 to 73 ms; without one the figure was 147. The wait the player feels is mostly the model's, and that was last
measured on 2026-10-31.

**Change.** Measure again first, after 0a, since the figures are older than several systems. Then in this order: gather the
statements that grew since October into fewer; keep the full collection out of the turn, by running it between turns; and
only then look for slow rules.

**Done when** `turn_overhead.py` gives p95 at or under 150 ms at 1 MB and at most 20 statements, and the latency gate has been
run again, so the model's share is a figure of today.

## 1. Understanding typed lines

### 1a. The question the game asked

**What the player experiences.** "Which Tollens do you mean, the elder or the younger?" stays open until it is answered.
The player may look at their pack, ask the price of bread, and then type "the elder", and the game knows. A small strip
above the box shows the question, its choices, and a way to drop it.

**Today.** `_just_asked` (`session/turn/intent.py`) reads only the last turn told. The choices live in the browser
(`rpgTurnOffers.ts`), which keeps only the last turn's. One line in between loses both.

**Change**

- A clarify plan already has `options` and `option_actions` (`session/turn/planning.py`). When a turn ends in one, it
  also returns a new change, `QuestionAsked`: the question, the line it was asked about, each choice with its action, the
  place, and the turn. `QuestionClosed` ends it. One question is open at a time, and a new one replaces it.
- **What is kept is a plan, never an instruction:** each choice is a mechanic of `MECHANICS` with the ids it needs, checked
  when it is stored as any plan is. None of the model's own words are ever carried out.
- **An answer is matched by code first:** a line that is only one choice's name, or "the first", "the elder", "both"
  where both can be done. It then runs that choice's action with no model call. Two choices that fit are never guessed
  between.
- **Otherwise the model is told** the open question and its choices, as it is told `JUST_ASKED` today. It may say that the
  line answers it, or that it doesn't.
- **It closes** when it is answered or dropped, when the hero leaves the place, when a fight begins, when none of its
  choices can still be done, or after six turns. A choice is planned again from the start when it is taken: the person is
  still here, the thing still there, the price today's. If it can't be done any more, the game says why.
- The web strip reads the open question from the campaign, so it survives a reload and shows on another device.

**Stored shape.** A new section in `foundation/state/sections.py`, document version 83. The upgrade adds nothing: a
campaign without it has no open question.

**Tests.** Asked, one other line, then answered; asked, three other lines, a reload, then answered; answered with words
that fit two choices; the asked-about person gone; and the question replaced by another. The intent set gains lines that
answer an older question, and lines that look like an answer but aren't.

### 1b. Missed actions, and better reading of the rest

**Built first of all the real work.** A missed action is a line in which the player did something and the game changed
nothing. It is the fault a player feels most: they typed it clearly, and it did not happen.

**Today**, on 300 lines with Haiku at low effort (2026-12-29): the right kind of action 83%, the right person or thing 88%, an
act the player did not ask for 0 of 221, and **19 of 79 actions missed (24%)**. The last whole run, on 2026-12-24, missed 77 of
309 (25%), so it is no accident of the smaller set. An act not asked for must not become more common: a wrong act costs more
than a question.

The 19 are not spread evenly:

| Kind | Missed |
|------|:---:|
| buying | 6 of 12 |
| resting | 4 of 5 |
| going somewhere | 4 of 19 |
| practising | 2 of 10 |
| dropping, taking off, asking | 1 each (of 6, 5 and 1) |

Buying and resting are over half of them, and both are things a player does every day, so they are read first.

1. **Sort the misses first.** Every miss of the 300, and of the lines the playthrough collected, goes under one cause:
   several acts, an odd question, the wrong person of two, a thing by another name, a kind of act confused with its
   neighbour, or read rightly but dropped later by code (nobody here sells it, no bed here). The last kind is not a
   misreading: there the player must be told why nothing happened. The rest of 1b is ordered by that count, not by guess.
2. **Lines with three acts.** `session/turn/second_act.py` handles one act more: it says what is left and offers it as
   one press. Make it a list: the first act is done, and the rest are said in order and offered one after another, up
   to three. Still one act a turn, so each has its own roll, time and stop (Q-1131). What is left is read again against the
   world as it is by then, never carried out as it was first understood: after walking to the merchant, "buy a sword" means
   one of the merchant's swords.
3. **The person or thing.** Code narrows the candidates before the model reads: who was last spoken to, who is here,
   what is carried, what was just named. What remains two after that is asked, which 1a now makes cheap.
4. **Questions.** A question about the world ("who rules here?") should never become an act. Collect those that failed,
   and give each an answer from the engine or an honest "you don't know".

5. **Never silently nothing.** When the reading holds an act and code cannot do it, the turn says so, and what would do. When
   the reading is unsure whether an act was meant, it asks, and 1a keeps the question open.

**Aim** on the whole 1,200 lines: **missed actions at or under 10%**, kind of action 88%, person or thing 92%, with false acts
still at or under 1.5%. The missed share is printed with the gate's other figures in `current-state.md` from now on. These
are aims for the work. The gate's own limits in `current-state.md` change only when the owner says so.

## 2. Letting days pass

**What the player experiences.** "I let a week pass at home." The game answers with one page: what the hero did, what was
eaten and paid, what happened to the people who matter, and why it stopped if it stopped early: "On the fourth day Vosk
sends word: the hearing is tomorrow."

**Today.** The longest wait is 12 hours (`rules/waiting.py`), and the longest sleep 18 (`rules/rest_hours.py`). A child is
an infant for 60 days at the brisk pace. The world itself is ready: `move_on` (`session/turn/world_tick.py`) cuts a long
turn at each midnight and lives each day in order.

**Change: a mechanic of its own**, `days_pass` (a row in `rules/mechanics.py`, a resolver in
`session/turn/resolution.py`, its rule in `rules/days_passing.py`).

- **What can be asked:** "three days", "a week", "until the hearing", "until the child is born", "until spring". One turn
  passes at most 7 days, or 30 with an "until" (Q-1132). When what is waited for is further off than 30 days, or nobody
  knows when it comes, the game says so before any time passes, and offers the 30 days as one press.
- **Where:** a home, a rented room, an inn, paid by the night from the purse, or a camp with food enough. Not in a fight,
  in a cell, in the middle of a journey, or while hunted there. A refusal says why, and what would do.
- **Needs:** each day the hero sleeps, eats and drinks by section 3, and the company as it does now. The days stop when
  food and coin will not cover the next one. With **Eat and drink by yourself** off, the hero still eats from the pack for
  these days, as on a journey: asking for a week is asking to live it. With **Buy food and drink by yourself** off, nothing
  is bought: the game says beforehand how many days the food will last, and stops when it is gone.
- **What the hero does** is what they are there for: rest, or time with a partner or children when at home with them.
  Healing, lessons and tending go on at their own daily pace. No wage is earned (Q-1133). Affection from a quiet day
  counts at most once a week, so days cannot be passed to buy a vow.
- **The hero's affairs go on without them.** A stall's or a business's takings, dividends, rent, upkeep, debts, taxes and
  companions' wages are paid and received each day by the day's own rules, exactly as when the hero is playing. The page
  adds up what came in and what went out.
- **No second clock.** The days go through `move_on`, which already lives long turns day by day and hour by hour. The new
  part is only where to stop.

**It stops at the end of the hour in which something needs the player:**

| Stops for | Already there |
|-----------|---------------|
| a court hearing, a contest, an undertaking coming due, a meeting agreed on | `expected_within` in `session/turn/acts/watching.py` |
| a flood or fire coming here; a grave illness of the hero or their kin | `cut_to`, `stop_at` |
| a quest's deadline within a day; a rent, debt or tax due that the purse cannot meet | new |
| a birth, a death or an arrest among kin and companions; a companion about to leave | new |
| someone coming to the hero with something to say or ask; an attack on the home or its settlement | new |
| war reaching the settlement; an office won, lost or challenged | new |

**When several things come in the same hour**, the days stop once, and all of them are told: first by the order of the table
above, then by when each began, then by id, so the same campaign always tells them the same way. Stopping uses nothing up.
A hearing, an arrest and a request each stay open where they already live (the court's, the captives', the quest's
own records) until the player answers them or their own time runs out. The page then offers to pass the days that are left
("Let the other three days pass"). That is a new request, checked again, and it says what is still waiting for an answer
and what it would miss.

News that needs nothing of the hero does not stop it: it goes on the page. Before starting, the game names any deadline
that falls inside the days asked for, and offers to stop the day before it.

**How it is told.** The resolver gives the narrator a list in order, at most eight things, chosen by how near they are to
the hero (own household, own quests, the settlement, the wider world). The rest is in the journal. Repeats are added up:
the playthrough's animals would have been fed seven times in seven lines.

**Cost.** One model call for the narration, whatever the length. The web shows that days are passing if it takes over two
seconds.

**Tests.** A week in one turn gives the same world as seven single days with nothing done in them (the day scheduler's own
promise, `test_day_scheduler.py`), and the same purse, debts and holdings; one test for each row of the table; three of them in
one hour, all told and all still open afterwards; a hearing 45 days off; the days left passed after a stop; the 60 days of a
child in nine lines or fewer; no food and no coin; buying switched off; the hero with hunger switched off. Playthrough: a birth to a young child, at home. The golden doesn't
move, since no golden line asks for days.

## 3. Eating and drinking by yourself

**Decided by the owner (2026-12-29):** two options. **Eating and drinking** by yourself is on by default. **Buying** the food
and drink by yourself is a separate one, so a player can have the hero eat what they carry and still decide what the purse
is spent on. Whether buying is also on by default is Q-1145.

**What the player experiences.** Meals stop being chores. With food in the pack, or a coin and a seller at hand and buying
switched on, the hero eats and drinks when they need to, and nothing is said. The game brings up hunger only when it is about to matter: "You
have eaten the last of your food, and a meal here costs more than you have." A meal can still be chosen, for the company,
for a feast, or for what a good dish gives.

**Today.** A day in town costs 42 hunger and 85 thirst at the Normal pace. A plain meal gives back 13, a draught 25. So
three meals and three or four draughts a day, each a line of its own. On the road `provisions` (`rules/survival.py`)
already feeds the hero from the pack. In town only the companions are fed, by `members_fed` in `session/turn/body.py`.

**The two settings**, both in the group Survival:

| Key | Label | Default | What it says |
|-----|-------|---------|--------------|
| `auto_meals` | **Eat and drink by yourself** | On | "You eat and drink from what you carry before you go hungry. Off: in town you eat when you say so. On the road, and while days pass, you always eat from your pack." |
| `auto_buy_meals` | **Buy food and drink by yourself** | On (Q-1145) | "In a town you buy a plain meal when you need one, and keep your rations for the road. Off: your coin is never spent on food unless you say so." |

What the two do together:

| Eat | Buy | In a town | On the road, and while days pass |
|:---:|:---:|-----------|----------------------------------|
| On | On | a plain meal is bought; the pack when there is no coin or no seller | from the pack; while days pass in a town, meals are bought |
| On | Off | from the pack only; nothing is ever bought | from the pack only |
| Off | (hidden) | only when the player says so, as today; nothing is ever bought | from the pack only, as today |

- **Buy** is shown only while **Eat** is on (`while_on`, which settings already have): with nobody eating by themselves
  there is nothing to buy a meal for. **Eat** is shown while hunger or thirst is on; `while_on` names one setting today and
  learns to name two.
- They meet the rule for settings (Q-564): without them a player types three lines a day that decide nothing, and no single
  default fits both those who enjoy the upkeep and those who don't. They stay out of the New Game wizard.
- A campaign already begun has no value for either, so each reads as its default (Q-1134). Because coin is then spent without
  being asked, the release notes say so, and the first meal bought in such a campaign is told once, with where to switch it
  off.

**The rule** (`rules/survival.py`, used by `body_step` and by `cut_short.live_through`):

1. When a turn's time would take hunger to 45 or thirst to 45, below the warning at 60, the hero eats or drinks.
2. **Drink:** from the settlement's well or a safe river, free, filling the waterskin too; else from the waterskin; else,
   with buying on, a plain drink from a seller here.
3. **Food, in a settlement with buying on:** a plain meal from the provisions stall, at its price there, so rations stay for
   the road (Q-1135). **Otherwise** (elsewhere, no coin, no seller, or buying off): from the pack, the plainest first.
4. **It buys only what is eaten there and then.** It never fills the pack for a journey (Q-1146).
5. **Never by itself:** what a quest needs, what is spoiled or known to be tainted, a dish with an effect of its own, a
   gift, anything stolen, or a drink with alcohol in it. Never against a fast the hero keeps.
6. **Never:** in a fight, asleep, in a cell, or in the middle of a talk. It is caught up at the next chance.
7. **Coin:** plain meals only, and never the last coin set aside for a rent or debt due that day. No haggling, no trust
   gained, no skill practised, and no time taken beyond the turn's own.
8. **The company** eats from the same pack as it does now, whatever the two settings say. With buying on, plain meals are
   bought for them too, from the hero's purse.
9. **When there isn't enough for everyone**, whoever is hungriest eats first, one portion at a time; at equal need the hero,
   then companions by id. Today the hero eats their fill first and companions follow in the order they are listed, so
   the last of them could go without while others were nearly full. This order holds on the road too.

A meal the player chooses keeps everything it gives today. One eaten by itself gives only its food.

**What is said.** Nothing in the scene. The turn's receipt has one line for the day ("Meals and drink: 9 copper"). The
narrator is told only when the hero cannot be fed: once when nothing is left that the settings allow, then at the warnings of
today. With buying off and food for sale here, that one line says so ("You have eaten the last of your food. Mara sells
bread"), with **Buy a meal** as one press.

**What it does to the game.** Hunger remains a matter of the road, the wilds, prison, siege, famine and an empty purse.
Because the cost of living is now always paid, the economy gate is run with both options on: a hero who works must still
come out ahead.

**Tests.** A week in town leaves needs under the warning, with the purse less by three meals a day; no coin, food in the
pack; neither; only quest food; a fast; each row of the table of the two settings; with buying off, a month in which
the purse never moves for food; eating off, exactly as today; two portions for a party of four, the same however they are
listed; an old campaign without the keys; and the published-world golden, whose diff will show meals and is explained in the commit.

## 4. Companions in high-level fights

**Today** (`rules/combat/fighters.numbers_of`). A companion strikes with the better of the weapon on record for them and
their calling's fixed numbers: fighter 2–6, hardy 1–4, townsfolk 1–3. A level gives them 2 health, and every third
level 1 to hit. At levels 3, 5, 7 and 9 they also take a pick (`rules/party/paths.py`): 1 to hit, 2 health, 1 on the checks they
help with, or a power. Nothing makes the calling's own blow harder, and nothing comes after level 9. Most companions have no
weapon on record, so they strike at level 16 as they did at level 1. In the playthrough Ysolde was level 18 with four
health picks and no weapon, and the game never said that a blade would help.

### 4a. The blow grows with the level

A companion with no weapon on record fights with what someone of their calling would carry at their level: a
share of `common_blade(simulation, level)`, which their powers already use.

| Level | Common blade | Fighter (all of it) | Hardy (three quarters) | Townsfolk (half) |
|------:|:---:|:---:|:---:|:---:|
| today, any | | 2–6 | 1–4 | 1–3 |
| 1 | 1–3 | 2–6 | 1–4 | 1–3 |
| 5 | 3–8 | 3–8 | 2–6 | 1–4 |
| 10 | 6–14 | 6–14 | 4–10 | 3–7 |
| 13 | 7–18 | 7–18 | 5–13 | 3–9 |
| 16 | 9–22 | 9–22 | 6–16 | 4–11 |

- The calling's numbers stay as the floor, so nobody gets weaker. A real weapon still counts when it is better, so giving
  a companion a good one is still worth it.
- Enemies' health is left alone. Lowering it would make the hero's own fights too short.

### 4b. A warning when they are under-armed

**What the player experiences.** A merchant who came along at level 18 with bare hands has a line on their card:
"Under-armed: their blows are weak for level 18." If the pack holds something better, it says that instead, with one press
to act on it: "The Pit Cleaver would serve them better. Hand it over."

- **Under-armed** is when what they fight with, by 4a, does on average less than three quarters of a common blade at their
  level. After 4a that is the townsfolk with bare hands, not the fighters or the hardy.
- **Something better** is a weapon or armour in the pack that the hero is not wearing, that no quest needs, and whose
  numbers *at the companion's level* beat what they have. The best one is named.
- One rule works both out (in `rules/party/`, from the numbers the fight itself uses), so the card can never disagree with
  the fight. The server sends the words, and the screen works nothing out.
- It shows on the party card, and on the companion's own tabs (section 8). It is never said in the scene, and takes no
  turn. Handing the thing over is today's `hand` action, a turn as now.

### 4c. A damage pick

A fourth numbers pick beside to hit, health and checks: **Strikes harder**. Each one adds a tenth of a common blade's most
at their level, and at least 1, to both ends of the blow, whatever they hold. That is 1 at level 5, 1 at level 10 and 2 at
level 16, so an early pick keeps its worth. At most three of a companion's picks may be this one.

It does not add to their powers, which already grow with their level.

### 4d. Picks past level 9

After 3, 5, 7 and 9, a pick every third level: **12, 15, 18, 21, 24 and 27** (Q-1142). A companion is always one level
behind the hero, so 27 is the last one they can reach under the game's top level of 30. The limit of two powers stays.

- **Campaigns already begun:** picks waiting are worked out from the level and the picks taken, so nothing stored changes.
  A level 18 companion finds three waiting at once.
- **One who chooses for themselves** picks only while rising past a level today, so an old campaign's Ysolde would never
  take hers. They now take every pick waiting, at the next midnight or when they next rise.
- **They also choose better.** The table of leanings gives the same pick every time, which is why all four of Ysolde's
  were health. They now take the first pick their leanings name that they do not already hold twice, and a daring one or
  a guard may name the damage pick.

**Tests.** The table of 4a at each level; a poor weapon never makes the blow weaker; the warning for each
calling with bare hands and for a better weapon in the pack, and none for what the hero wears or a quest needs; the damage pick with and without
a weapon, and refused the fourth time; picks waiting at 12 to 27; an old campaign's companion catching up, by hand and
by themselves; the reducer refusing a pick at a level that has none.

**Gate.** The balance simulation ([combat.md](combat.md)) with a hero of level 5, 10, 13, 16, 19 (where the Hollowmere playthrough
ended) and 25, and companions one level behind, for a party of one, two and three. Each is run with fighters, hardy
companions and townsfolk; with bare hands and with a weapon of their level; close up and from a distance; with powers and
without; and with companions who took damage wherever they could and who took none. It gives the win rate, the median
rounds and each one's share of the damage. A fight matched to the party's level must not end sooner than its target. If it does, the shares
and the picks go down, not the enemies up. A party of one must not move at all.

[party.md](party.md) section 5 is brought up to date with the new picks.

### 4e. Boss fights, tuned together with this

**Today.** A boss should take 8 to 12 rounds. Those measured outside that are listed as `PENDING` in the playthrough suite's
`test_balance.py`:

| World | Rounds | Why |
|-------|:---:|------|
| Aurelia, after 100 and 500 turns | 14, 15 | its creatures are sturdy for their level |
| Vesper-9, after 100 turns | 13 | at the edge |
| Vesper-9, after 500 turns | 6 | its strongest creatures stop at level 5, and the hero is 10 |

Two armoured guardians of Vesper-9, the Lockdown Warden and the Sludge Mender, also drag out a new hero's first fights: a
pistol takes about 2 a shot off them.

**Change.** Measure again once 4a to 4d are in, since stronger companions shorten fights, and only then tune what is still out:

- First by the **world's own numbers**: how sturdy Aurelia's creatures are, how high Vesper-9's strongest may rise. No single
  number for a boss's health fitted every world when it was tried on 2026-12-24.
- The two guardians get an answer in play (a weak point, a tool, a way past) or less armour.
- **For a hero alone too.** The stronger companions must not be what makes a boss bearable, so each boss is measured with a
  party of one and of three.

**Done when** `PENDING` holds nothing about the length of fights, and each world's bosses take 8 to 12 rounds. The owner's
playtest (11) says whether 8 to 12 feels right.

## 5. The rewards a forged world promises

**Today.** A quest pays the coin its lines name, the world items they name by id, and experience (`rules/quest/arrival.py`).
The Forge writes its rewards as prose, so the rest is promised and never paid. Hollowmere's eight quests promise a copy
of Vosk's dawn tally, a pit-pass, free lodging, a salvager's tether-line, a purse and the buyers' ledger. The
playthrough's fixes made a purse with no sum pay 50 copper a step. They did nothing for things.

**Change: each reward has a kind**, written in the quest's play section (`QuestPlay` in
`genesis/worlds/play_sections_quests.py`) beside its prose.

| Kind | Example | What is stored, and what the engine does |
|------|---------|------------------------------------------|
| item | a salvager's tether-line | a whole item (name, type, one use), or the id of one of the world's; it is in the pack afterwards |
| coin | a share of the strike purse | a sum in the world's own money, fitting the quest's level; it is in the purse afterwards |
| standing | standing with the bread queues | one named group or person, and by how much |
| right | a pass through the lower gate; free lodging | an item that opens a door or a price waived, by the effects there are (`WaiveEffect`, a gate's fact), with how long it lasts |
| knowledge | the real meaning of the quickening beat | the piece of lore, by id, that the hero then knows |
| world | a closed road open again, a district freed | the fact this ending leaves (`sets`, which a quest already has), and what in the world reads it |
| story | the party is remembered | nothing; it is said, and marked as only said |

**The rule: every promise is one real, checked outcome.** A quest that frees a district needn't also invent a trinket for it.
But a world change counts only when something answers to it: a price, an offer, a door, a road, a place's look, a person or
another quest reads the fact. A fact that nothing reads is "story".

- A reward may belong to **one ending**, as several of Hollowmere's do ("depending on the choice").
- **Drafting.** The play-section draft (`genesis/worlds/world_play_sections.py`) asks for the kinds along with the steps.
  Code checks them: the ids exist, sums are within the level's budget, an item has a name, a type and one use, and a
  world change has its reader.
- **Before publication** (`genesis/worlds/play_section_checks.py`): every line of prose has a kind, and every quest gives
  at least one thing that is not only "story". A promise with no kind is a fault that the world's page names, with one
  press to have it drafted (Q-1136: it blocks publication).
- **The hero is told** in the reward's own words, and what was received is named.
- **Hollowmere itself:** its eight quests get their kinds, reviewed by the owner, and it is published again as version 2 in
  the catalogue. Campaigns under way keep the revision they began on (Q-1137).

**Tests.** Each kind paid once, read from the campaign afterwards and not from the text; an ending's reward only for that
ending; a world with none of this reads as today; the checks refuse a missing id, an unkinded line and a world change that
nothing reads. One real-model run drafts the kinds for a new world, and a person reads
them.

## 6. Large worlds

**Today.** Drawing one place that was left for later (`materialize_deferred_location` in
`genesis/worlds/progressive_materialization.py`) publishes a whole new world revision, though only the topology, the
blueprint list and the provenance change. Of Hollowmere's revision (19.6 MB as compact JSON) the canon is 18.2 MB, and the
topology a few kilobytes. Beside each revision goes a **release** of up to 5.6 MB, 3.6 MB of it a word index: the playthrough's
database holds twelve identical copies for Hollowmere. A hero who sees forty new places adds about a gigabyte of the same
text.

**Change: a revision and its release are kept in parts, each stored once.** Scenario snapshots stay whole: the largest is under
3 KB.

- A new table holds parts by the hash of their content. A revision's row keeps the small head and the hashes of its parts:
  the canon's large sections one by one, the entity manifest, the adventure seeds, and a release's indexes one by one.
- Drawing a place then writes the head and the parts that changed. The canon's parts are shared by every revision that has
  the same ones.
- `RpgWorldScenarioRepository` hides it: `publish_world_revision` takes a whole document and `get_world_revision` returns
  one, identical, in JSONB key order, with the same content hash. Campaigns' documents already work this way
  (`foundation/persistence/document_parts.py`). Its ordering code is reused, not copied.
- **Migration 0254** adds the table and lets a row be in parts. Rows already there are read as they are. A separate,
  repeatable command moves them over in small batches after a backup, with a check that every document reads back
  the same.
- **A workspace's parts are its own.** The key is the workspace and the hash together, and the new table gets the same
  row-level security as the others (migration 0106). Two workspaces with the same world store it twice: sharing it would
  let one learn what the other has.
- **Moving old rows cannot lose an edit.** Published revisions never change, and drafts live in tables the command doesn't
  touch. Each row is moved in a transaction of its own, under the lock publishing takes, only if its hash is still the one
  read, and is read back before the whole copy is dropped. Stopped halfway, it goes on from where it was.
- **A part is removed only when no revision and no release names it**, by a sweep run outside play, never within a turn. The
  sweep takes the same lock as publishing, and leaves parts younger than a day alone, so it can never take one that a
  revision being written is about to name.

**Three smaller savings**, each to be checked first:

- 6.5 MB of the canon is `generation_provenance` and 3.7 MB is `indexes`. If nothing reads the first in play, play stops
  loading it. If the second can be worked out from the rest, it need not be stored.
- Of the shared file's 84 MB of JSON, 18.9 MB is the drafting history of the world's topics. An export leaves it out by
  default (Q-1138).
- A release's `certification` differs every time and has grown from 14 KB to 1.8 MB, so parts won't help it. Find out what it
  keeps adding, first of all: on its own it would break the aim below.

**Done when** drawing one place in Hollowmere writes under 1 MB, revision and release together; reading a revision is no slower
than today; a bundle exported before imports after; every revision and release of a copy of the live database reads back
identical; a second workspace can read none of the first one's parts; and publishing while the move or the sweep runs loses
nothing.

## 7. Smaller things

**Who is here.** In a town the People panel lists everyone, 20 to 30 at once (`talk_to` in
`edge/api/payloads/player_view.py`, `RpgWorldPeople.tsx`).

- The server puts them in order: companions and kin; those with something for the hero (a quest, a debt, a word to pass);
  those last spoken to; those who sell or serve; those the hero knows; the rest. Within each, by name and then by id, so
  the order never flickers.
- The panel shows the first eight, then "and 17 more", which opens the rest with a box to filter by name or trade. The box
  looks through everyone present, not only those shown. Someone with something for the hero is never behind it.
- The scene's text names at most five, in the same order, and counts the others ("a dozen more at the benches"). Anyone can
  still be spoken to by name.

**The price of a room.** At the Lamplit Rest a week costs 1 gold 8 silver, as much as a house for a month.
`room_rent` (`rules/economy/property.py`) takes the higher of three days' wage and three nights at the cheapest lodging
there. A house is 20 days' wage a month, whatever the inns ask. So where nights are dear against wages, a room overtakes a
house.

- A week in a room costs at most a quarter of a house's month there, or one night where a single night costs more than
  that (Q-1139). As a formula: `min(today's weekly price, max(one night, a house's monthly rent / 4))`. It is the house's
  *rent* there, never its price to buy.
- Where one night costs more than a day's wage, the world's page says so before publication: that is the real fault in
  Hollowmere's prices, and its version 2 puts it right.

**Two sentences.** "The Marrow Guild has sat on day twenty-two of its treasury", and the wordless person who "says" their
thanks. Both are put right, with a test.

## 8. The party in the Pack and Character panels

**Asked for by the owner (2026-12-29):** tabs to see what each companion carries, and their character's stats.

**What the player experiences.** The Pack and Character panels have a row of names along the top: **You**, then each
companion, with their face. Press Ysolde in the Pack and you see what she wears and holds, what of it is yours, and what in
your pack would serve her better. Press her in Character and you see her level, her health, how she fights and where each
number comes from, and what she can learn. The name chosen stays chosen when you go from one panel to the other. With no
companions the row isn't there, and both panels look as they do now.

**Today.** Both panels are the hero's only (`RpgLoadoutTabs.tsx`, opened by `RpgPlayPanelContent.tsx`). A companion is a few
lines in the party card (`RpgPlayerRail.tsx`): health, bond, the names of what they wear with **Take back** for what is lent,
and their picks. No number of theirs is shown anywhere: not what a weapon does in their hands, their armour, or their
chance to hit.

**The Pack, for a companion**

- Their three places, **weapon, armour and trinket**, each with its picture and its card, read at *their* level. An empty
  place says so.
- Each thing is marked **yours, lent** or **their own**. A lent one has **Take back**; their own cannot be taken.
- Below, **From your pack**: the things that fit one of the three places, the better ones first, each with what would
  change ("damage 5–12 → 10–24") and **Hand over**. This is the warning of 4b, in full.
- Their own spare weapons, armour and trinkets are listed, to look at only. Anything else they own is not (Q-1143): a
  letter they have not told you of should come out in play.

**Character, for a companion.** Three tabs, since Trades, Hotbar and Effects are the hero's alone:

| Tab | What it shows |
|-----|---------------|
| Status | role and what they are here for, health, needs and conditions in words, bond and romance in words as on the card, a hireling's wage, where they are if they are not with you |
| Stats | level; health, damage, armour and chance to hit, **each with where it comes from** ("chance to hit +9: calling 2, level 5, picks 2"); which checks they help with, and by how much |
| Growth | the picks taken and at which level, those waiting with today's buttons, the level of the next one, and their powers with whether today's use is gone |

Companions have none of the hero's six attributes, and the tab does not invent any. It shows only numbers the rules use.
Bond stays in words, never a number (Q-164).

**How**

- **The numbers come from the rules.** A new pure function in `rules/party/` returns a companion's sheet from the same
  functions the fight uses (`numbers_of`, `member_accuracy`, their armour, `help_terms`), split into its parts, as the
  hero's gear sheet is (`_gear_sheet` in `edge/api/payloads/player_view.py`). The player's view adds it to each row of the
  party. The browser adds up nothing.
- **An item's card** is made by the function that makes the hero's, given the companion's level.
- **Nothing new is stored, and there is no new action:** `hand`, `take_back` and `grow` are there already, each a turn as now.
- **Web.** One `RpgPersonTabs` row serves both panels. The companion's views are files of their own, since
  `RpgLoadoutTabs.tsx` stays the hero's. The row is a proper tab list with the arrow keys, and scrolls sideways on a narrow
  screen.
- **The party card** keeps its short lines. The companion's name on it opens their Character tab.
- **A companion who is waiting somewhere or held** keeps their tab, with no buttons, and says where they are only as far as
  the hero knows. **In a fight** the tabs can be read, and offer only what a fight allows.

**Tests.** The sheet's damage, armour and chance to hit equal what a fight then uses, for each calling, with and without gear
and picks; an item's numbers at the companion's level, not the hero's; lent against their own; a secret thing they own is
absent from what the server sends, not only from the screen; a companion waiting, held and unconscious; no companions. On
the web: moving between names and panels, handing over and taking back from the tab, a companion leaving while their tab is
open, the keyboard, and a narrow screen. Then a look in the browser with a party of three.

## 9. First-time help

**What the player experiences.** In a first campaign a small card above the box says one thing at a time, when it is useful:
that anything can be typed, when the first person is near; where the Pack is, when the first thing is picked up; what the
numbers mean, at the first roll; what a fight allows, at the first fight; that a turn can be undone, after the first bad
one. Each is one or two sentences, with **Got it** and **No more tips**. Anyone who wants the whole of it opens **How to
play**.

**Today.** The title screen and Quick start get a player into a story, and nothing helps them after that. A good guide
exists ([player-guide.md](../player-guide.md), about 1,700 words), but nothing in the app links to it.

**Change**

- **How to play** is on the title screen and in the play screen's header. It opens the guide inside the app, from one
  source, so the page and the file cannot drift apart. It works offline and in the desktop app.
- **The tips** are at most eight, a fixed list on the web side: each has its moment, read from the turn just told, and its
  words. No model call, no turn, nothing written to the campaign. Which were seen is kept in the browser, for all
  campaigns, and **Show tips again** is in the settings.
- They never cover the story or take the cursor, never come two in one turn, and never while the storyteller is still
  telling.
- Someone who already has a campaign has seen the game, so tips start off for them (Q-1144).
- The guide itself is read through once and brought up to date with what was built since.

**Tests.** Each tip at its moment, once; closed for good; none with a campaign already there; the guide opening from both
places; the keyboard and a screen reader; a narrow screen.

## 10. Small repairs

- **The failing test.** `src/tests/rpg/test_rpg_entry_points_inventory.py` fails: nine routes that change something are missing
  from [RPG_ENTRY_POINTS.md](../../architecture/RPG_ENTRY_POINTS.md), all of them from the music work. Five change a world's
  music (`/worlds/{world_id}/music/...`) and four a campaign's songs (`/sessions/{campaign_id}/songs...`). Each is read, then
  listed with its kind of turn, or as exempt with the reason. The checks before the last push did not run this test, so it
  joins the list run before every push that touches a route.
- **Outdated notes in [current-state.md](../current-state.md).** The playthrough suite's row still tells of two halves and three
  failures, though the whole suite has passed since. The note that a long journey's time grows with the square of its days
  is no longer what is measured (one day 4.5 s, three days 15.8 s): 0a replaces it.

## 11. The owner's playtest

Two hours, two worlds, by the form in [playtest-rq-9.2.md](../playtest-rq-9.2.md), which is still blank. Gate G1 waits for
it, and no test or model can stand in for it: whether the choices matter, whether the world feels alive, whether it is fun.

- It comes after 10, 1, 0 and 9, so the two hours are not spent on faults already known, and before the larger pieces, so its
  findings can still change them.
- Before it, the form is checked against today's screens: it was written before the title screen, the panels and several systems.
- What is found goes into the form's log. Every P0 and P1 there is put right before section 3 begins. A low score on
  stakes, choice or progression is taken up with the owner before more is built.

## 12. Final acceptance

Two different things, done apart, once everything above is in.

**A month in Hollowmere, by me: is it correct?** The campaign is played for at least 30 days of the world, at home and on the
road, with days passed in one line, a household to feed, a trial, a quest of each reward kind, and companions of level 18 and
above in a fight. Beside it, everything the first playthrough still owes is run:

- the whole intent set of 1,200 lines (300 were run), and the narration gate;
- the latency gate;
- the playthrough suite whole, in one run;
- one new world forged by a real model with today's prompts;
- an independent review of the whole change.

It passes when nothing contradicts the game, no turn fails, and turns are as quick on the last day as on the first.

**The owner plays it: is it good?** An evening in the same world. It is a second reading, after the playtest of section 11, and
no test can answer for it:

- Is letting days pass a relief, or confusing?
- Does eating by yourself feel natural, and is the coin it spends no surprise?
- Do people and the world still change while you are busy with your own life?
- Did each quest give what it promised?
- Are companions of use in a hard fight?
- Is it still quick after a month?

A "no" to any of these is put right before another large system is begun.

## Gates

| Section | What must pass |
|---------|----------------|
| all | the focused tests named above, ruff, the architecture lint, the file-length check, the system map, `rules-coverage.md` |
| 0, 2, 3, 4 | the playthrough suite, the published-world golden with its diff explained, the balance and economy simulations |
| 1 | the whole intent set (1,200 lines) and the latency gate, on Haiku at low effort; missed actions reported beside false ones |
| 0b | the turn overhead rehearsal and the latency gate |
| 2, 3 | the narration gate: new kinds of outcome are told |
| 1a, 6 | PostgreSQL tests on a scratch database; the upgrade and the migration on a copy of the live one |
| 5 | one real Forge run, and the owner's reading |
| 4, 8, 9 | the web tests and build; the generated API types; a look at the panels in the browser, wide and narrow |

New settings, mechanics and changes get their rows in [settings.md](settings.md), `rules-coverage.md` and the mechanic
owners' test.

## Questions for the owner

| Q | Question | Recommendation |
|---|----------|----------------|
| Q-1131 | A line with three acts: do all in one turn, or the first and offer the rest? | The first, and offer the rest in order. Each act keeps its own roll and its own chance to go wrong. |
| Q-1132 | How many days may pass in one line? | Up to 7; up to 30 with an "until" (a hearing, a birth, or until something happens). |
| Q-1133 | Does a hero with a trade earn while days pass? | Not at first. A wage without work would beat playing; look again once the economy gate has run. |
| Q-1134 | Do the two options also take their defaults in campaigns already begun? | Yes, with a line in the release notes, and the first meal bought is told once in the campaign. |
| Q-1135 | In town, buy a meal first or empty the pack first? | Buy a plain meal first and keep the rations for the road; the pack when there is no coin. |
| Q-1136 | Does a promise with no kind of reward block publishing a world? | Yes, with one press to have it drafted. A real change in the world counts as a reward. |
| Q-1137 | Publish Hollowmere again once its rewards and prices are right? | Yes, as version 2, after the owner has read the eight quests. |
| Q-1138 | Leave a world's drafting history out of the file that is shared? | Yes by default, with a choice to include it for someone who will go on writing the world. |
| Q-1139 | How should a week in a room compare with a month in a house? | At most a quarter of it. |
| Q-1140 | Should a companion's better blow wait for a weapon the player gives them? | No: they grow by themselves, and a good weapon still beats it. |
| Q-1141 | Should days be allowed to pass at an inn, or only at home? | At an inn too, paid by the night. |
| Q-1142 | How often does a companion pick after level 9? | Every third level: 12, 15, 18, 21, 24 and 27. Ten picks in all, against four today. |
| Q-1143 | Does a companion's tab list everything they own? | No: what they wear, what you lent, and their spare weapons, armour and trinkets. Anything private stays out until they tell you. |
| Q-1144 | Do first-time tips also show for someone who already has campaigns? | No: they start off, and can be turned on in the settings. |
| Q-1145 | Is buying food and drink by yourself on by default too? | Yes. A hero in town would otherwise eat their rations and then go hungry beside a stall, which is the chore this removes. |
| Q-1146 | Should buying by yourself also stock the pack before a journey? | Not at first: how much to carry is a real choice, and the game already says when supplies are short. |
