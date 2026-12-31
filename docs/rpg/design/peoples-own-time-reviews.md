# Reviews of People's own time

What each review of [the plan](peoples-own-time.md) found and what was done about it. The plan alone says what is to be built. Section numbers are the plan's, as the draft that was read had them.

**Codex has not reviewed this plan.** It was started twice on 2026-12-31. The first run named a model the account can't use, the second met the usage limit, which lasts until 20 January 2027. Neither gave a verdict. The Claude agent is therefore the whole review.

## First draft, 2026-12-31

**Claude agent, round 1 (2026-12-31).** Verdict: not satisfied. Three blocking, twelve major, seven minor. The claims about the code were checked and hold.

| Review point | Second draft |
|---|---|
| **R1-1, blocking.** "After work" means nothing for two shifts, for night work and for people without work | 3.1: own time is a list of windows worked out from the day, with a table of results that is the first test |
| **R1-2, blocking.** The choice can't be built as written: rolls, order, thresholds, start and length are open | 3.2 to 3.4 give the order, the rolls, the figures and what happens when something fails; 3.5 works out one evening |
| **R1-3, blocking.** The day off has no rule for most jobs | Section 4 asks first whether somebody is needed at the post, and has a rule for each answer |
| **R1-4, major.** More than one place reads a counter's hours | One reading, `counters.kept`, and a table of who asks it from 0d on |
| **R1-5, major.** A tavern counts as open while its keeper is awake | 3.3: somebody must be at work or standing in there. Days off are planned first |
| **R1-6, major.** Closed roads aren't seen, and the ten-minute rule hides them | 3.3: each road is asked, and the ten minutes count only where no road is written |
| **R1-7, major.** `free_hours` gives an evening to people who have none | 3.1: not used. No window, no outing. Section 1 says it as it is |
| **R1-8, major.** A creed's rest day against "never the same day" | Section 4: a day on which work is forbidden wins, any other is a wish |
| **R1-9, major.** One day in seven contradicts Q-1234 | Section 4: one in each week of the world's calendar, and the world or the workplace may say otherwise. What our own worlds say is Q-1237 |
| **R1-10, major.** 200 lines are too few for the rules that read them | Section 7: the rules read a small row for each person, never the lines |
| **R1-11, major.** Likes worked out anew drift when the world changes | Section 5: drawn once, then kept |
| **R1-12, major.** An evening counted as a meeting changes meetings and chance encounters | 3.2: separate records, meetings first, and a test |
| **R1-13, major.** The trial's people hardly ever overlap, and it has no pass marks | Section 8: other hours and a fuller town, and what must hold before the owner reads |
| **R1-14, major.** `hours.problems` has no contract | Section 2: what it takes, gives and names; built in 0a, asked of worlds in 0b. The table has sleeping hours |
| **R1-15, major.** Planning on arrival could happen twice | 3.2: a mark for the settlement and the day |
| **R1-16, minor.** Keepers who live at their counter spoil the measure | 3.6: counted apart |
| **R1-17, minor.** Not every rest day shuts a stall | Section 1 |
| **R1-18, minor.** "A bed every evening" has exceptions | Section 2 names two |
| **R1-19, minor.** The job table and the list of likes were incomplete | Section 5: all seventeen, with ids; the likes are the parent note's |
| **R1-20, minor.** Being called back and worse stand-ins disappeared without a word | Section 4, "Left for later" |
| **R1-21, minor.** Asking people every other day breaks the choice | Section 7: fewer people are asked instead |
| **R1-22, minor.** Two of the trial's names are used in shipped worlds | Hanne and Orrin. Bob stays, he is the owner's |

Found while checking, beyond the review: about seventy files read somebody's day, not forty (section 2); in a three-man post two days off next to each other would make the same person stand in twice running (section 4).

New questions for the owner: Q-1237, Q-1238, Q-1239.

What it didn't check: nothing was run; the cost figures; Aurelia's hours and the reach of places in Aurelia and Vesper-9; the makers' prompts, a person's page and talk; steps 0c to 0f in depth.

## Second draft, 2026-12-31

**Claude agent, round 2 (2026-12-31).** Verdict: not satisfied. No blocking finding, five major, six minor. Round 1's findings are closed but for R1-4, which goes on as R2-3 and R2-4. The claims about the code were checked and hold.

| Review point | Third draft |
|---|---|
| **R2-1, major.** A stand-in has no sleep, no midnight and no rank | Section 4: sleep moves with it, rows in absolute minutes, two days at the gate as a table and a test. 3.1 and 3.2: standing in is work, and it is taken out before meetings are drawn |
| **R2-2, major.** An inn with two keepers would shut at six once a week | Section 4: whoever is left keeps a lone innkeeper's day, and an inn never loses its evening |
| **R2-3, major.** Which hours `counters.kept` means isn't said | Section 4: work hours, or the world's own. "Is it kept" and "does somebody sell" are two questions, with one rule between them. Section 1 says that an inn is never shut by hours today |
| **R2-4, major.** Does `kept` work out its answer or read the plan? | Section 4: it works it out, for any settlement and any day. The day off is drawn once for each person |
| **R2-5, major.** Staying at home has no length, so a reason could be untrue | 3.3: it lasts until the window ends and has a row. Jost has a usual evening in the trial |
| **R2-6, minor.** The pass marks measure luck | Section 8: a year with each of twenty seeds; the printed month is the first seed's |
| **R2-7, minor.** How likes are drawn is only half said | Section 5: a table of starting figures |
| **R2-8, minor.** An eating place without a keeper by name would be shut | 3.3: it counts as open, as today |
| **R2-9, minor.** A home that is no place; which misses count; three friends who say no | 3.3 answers all three |
| **R2-10, minor.** Arrival would draw meetings | 3.2: it draws none |
| **R2-11, minor.** How the job table matches words | Section 5: from the beginning of a word, from `role_of`; *armourer* added |

What it didn't check: nothing of the game was run; the cost figures; Vesper-9's people, of whom few have a `role` that the job table could read; the makers' prompts, the page and talk; whether the Market Road's new hours suit its quests.

## Third draft, 2026-12-31

**Claude agent, round 3 (2026-12-31).** Verdict: **satisfied.** No blocking or major finding is open. Six minor ones, all taken as corrections of the third draft.

| Review point | Third draft, corrected |
|---|---|
| **R3-1, minor.** "When it is kept, somebody sells" fails when an errand or a service takes the keeper | Section 4: `kept` is the timetable, and what takes a keeper away that day is laid over it |
| **R3-2, minor.** Moved sleep must be kept out of meetings too | 3.2, step 1 |
| **R3-3, minor.** The first night of an illness has no answer | Section 4: the shift is finished, the next one is covered |
| **R3-4, minor.** A creed that forbids work against a post that can't wait | Section 4, "Which day", 1 |
| **R3-5, minor.** Bob is close to the limit of half the days | Section 8 says what is changed first |
| **R3-6, minor.** The danger table asks for an older test | Section 10 |

What it didn't check: nothing of the game was run; the cost figures and the measure in 3.6; Vesper-9's people against the job table; the makers' prompts, the page and talk; steps 0b to 0f beyond what shapes 0a.

## Third draft, corrected, 2026-12-31: a new review

After the owner asked for the notes to be reviewed together, a new agent read this one afresh, beside [towns and homes](towns-and-homes.md), farming and the activities.

**Claude agent, round 1 (2026-12-31).** Verdict: **not satisfied**, for six major points. It read the code and ran nothing.

| Review point | Fourth draft |
|---|---|
| **A1-1, major.** The day's rows and `kept` worked out anew can part within a day | Taken, section 4: a planned day's rows are the answer, and only what takes somebody away since is laid over them. Who works there counts from the next turning. A test at noon |
| **A1-2, major.** Who belongs to a post when somebody is dead, travelling, held or replaced by an heir isn't said | Taken, section 4, "Who belongs to a post". How long the others stand in is Q-1257 |
| **A1-3, major.** `kept` misses what closes a counter today | Taken, section 4: a table, each row with a test. A believer's inn on the rest day is the third exception in section 2 (Q-1256) |
| **A1-4, major.** The list of readers is incomplete, and sleep has none | Taken, section 4: more readers, and one reading of sleep. Section 2 says that only 0b needs no change to them |
| **A1-5, major.** Outings and stand-ins must turn somebody's day, and on arrival the plan has to come before people are placed | Taken, 3.2, with two tests in section 9 |
| **A1-6, major.** The way and the visit must be the same before and after a home becomes a place | Taken, 3.3 and 3.4: the rule for minutes and the door of towns and homes, 4.4; a joint test |
| **A1-7, minor.** Section 12's list contradicts the body | Taken: each point is in its own section, and 12 says only where the work stands |
| **A1-8, minor.** Visits to somebody who lives where they work | Taken, 3.4 |
| **A1-9, minor.** A stand-in can fall on a plan fixed earlier | Taken, section 4: whoever has a plan doesn't stand in. Planning ahead asks `kept` (3.2, step 1) |
| **A1-10, minor.** The place in the day's turn-over | Taken, 3.2: last, after `health_daily`; yesterday's rows go then |
| **A1-11, minor.** Three settlements at most, against "coming back changes nothing" | Taken, 3.2 and 7: marks stay all day, eight settlements, and none is forgotten |
| **A1-12, minor.** What `kept` costs | Taken, sections 4 and 7: once for each state and day; a figure in the trial |

Found while checking, beyond the review:

- `crime/notice.asleep` reads the written day in the world alone. It misses new jobs already today, without any of this.
- `leisure.py` has its own reading of *at work now*. It is on the list.

What it didn't check: the tests and figures of the trial; the code of 0a as code; `lines.py`; the packed bundles of Aurelia and Vesper-9; the job table of section 5; the costs in section 7.

## Fourth draft, 2026-12-31

**Claude agent, round 2 (2026-12-31).** Verdict: **not satisfied**, for four major points. Everything of round 1 was closed but A1-5, which came back as B2-1. It read the code and ran nothing.

| Review point | Fifth draft |
|---|---|
| **B2-1, major.** Planning at the start of `move_on` is too late for an arrival: the journey itself places people | Taken, 3.2: one function for "the hero comes to a settlement", asked by every place that says who is there on arrival. The test in section 9 is a journey that begins after the row does |
| **B2-2, major.** Somebody taken away at noon, whose shift begins that night, has nobody standing in | Taken, section 4: stand-in rows are added for shifts that begin later in the day. A 22:00 shift is in the noon test |
| **B2-3, major.** The border between two days: arriving after midnight, early shifts whose stand-in has to sleep the evening before, a stand-in from midnight | Taken, 3.2, "The border between two days" |
| **B2-4, major.** An innkeeper short of coin closes two hours early, against "till ten" and "an inn never loses its evening"; the cut is taken in two places | Taken, section 4: applied once, and an inn's comes off its morning. Whether it should is Q-1262 |
| **B2-5, minor.** Illness counts from midnight, in the middle of a night shift | Taken, section 4 |
| **B2-6, minor.** A hand hired at noon has their new hours at once | Taken, section 4: the job's row says from which day it holds |
| **B2-7, minor.** From when the week of absence counts, and what a return does | Taken, sections 4 and 7 |
| **B2-8, minor.** Two keepers of different creeds | Taken, section 4: the other one still sells, as today |
| **B2-9, minor.** Steps are compared by their number | Taken, 3.2: by place, start and end |
| **B2-10, minor.** `kept` in places that aren't planned | Taken, section 4: no days off there |
| **B2-11, minor.** More readers that mean a certain minute | Taken, section 4 |

Found while checking, beyond the review:

- Farming's hourly hands keep their hours with the steading and not in `jobs`. `day_of` lays them over the day as well (3.2).

What it didn't check: nothing was run; the code of 0a against the draft; places found by search only; whether every row of a cell or an arrest has a date it began; the job table, the makers' prompts, the page and talk; hours in the packed worlds.

## Fifth draft, 2026-12-31

**Agent review, round 3 (2026-12-31).** Verdict: not satisfied, for one major point. Everything of the rounds before is closed. It read the code and ran nothing.

| Review point | Sixth draft |
|---|---|
| B3-1, major. A journey over midnight plans the arrival day before that day, and the days between, have been lived; meetings are drawn afterwards and clash with the outings | Taken: then the arrival day's own turn-over writes the plan, only for the settlement reached that same day; the journey's own list of who is there is a guess that holds nobody (3.2, section 9) |
| B3-2, minor. The hours in which the arrested one was to stand in, and what happens when nobody can | Taken: those hours too; the post is then empty and says so (4) |
| B3-3, minor. The second placing at midnight would turn nobody | Taken: counted from the start of the piece that has ended, with a test (3.2, 9) |
| B3-4, minor. What the job's row must hold | Taken, in the four parts named (4, 7) |
| B3-5, minor. Hours worked for the hero have no rank | Taken: above an outing and the written day, below standing in (3.2). It is A4-1 of the farming review as well |
| B3-6, minor. An inn with two keepers, and the line at the door | Taken (4) |
| B3-7, minor. Which day the week of absence is counted from | Taken: the earlier |
| B3-8, minor. Homes have to be given out before the first plan | Taken: the same function does it first (3.2) |

Found while checking, beyond the review:

- `travel_leg` also makes the lines that say who is here from its own list. For a journey over midnight they have to be made after `move_on`, or they would name people who aren't there.

It didn't check: the trial and its costs, the code of 0a against this draft, `aftermath.py` and `clearing.py`, the job table, the makers' prompts, the page, the packed worlds' hours.

## Sixth draft, 2026-12-31

**Agent review, round 4 (2026-12-31).** Verdict: **satisfied.** Everything of round 3 was closed; five minor points, each settled by a sentence, none of which needs another round. It read the code and ran nothing.

| Review point | Seventh draft |
|---|---|
| B4-1, minor. The journey's guess at who is there still reaches the lines of coming and going, and who counts as met | Taken: nobody is told as coming or going on such a turn, and only those placed at the end count (3.2) |
| B4-2, minor. Homes on an arrival over midnight | Taken: the same turn-over gives them out, before the plan (3.2) |
| B4-3, minor. Arriving at 0:00, and a defeat without `on_road` | Taken: "on another day than they left"; the change says itself that its list is a guess (3.2) |
| B4-4, minor. "As all of today's are" isn't certain | Taken: struck (4) |
| B4-5, minor. What a dismissal leads to | Taken: the written day comes back, as today; a row can say *no work* when that work has ended itself (4) |

It didn't check: the trial, its figures and its costs; the code of 0a against this draft; every kind's `at_window`; `aftermath.py` and `clearing.py` beyond a search; every reader of `PresenceChanged`; the job table, the makers' prompts, the page and talk; hours in the packed worlds.
