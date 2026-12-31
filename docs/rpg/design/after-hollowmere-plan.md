# After Hollowmere: what comes next

Status: **sections 0 to 10 built, 2026-12-31**, on `main` since the same day; Claude agents reviewed the build for six rounds:
satisfied in the third, not in the last three, over the work after it. All they found is mended; nobody has read the last
round's fixes ([after-hollowmere-plan-reviews.md](after-hollowmere-plan-reviews.md)). Sections 11 and the second
half of 12 are the owner's; the first half is in
[playtest-hollowmere-month-2026-12-31.md](../playtest-hollowmere-month-2026-12-31.md). This is the ninth
draft, 2026-12-29: a Claude agent alone reviewed it against the code and is satisfied after six
rounds (the same file). The owner asked for it after the
Hollowmere playthrough ([playtest-hollowmere-2026-12-28.md](../playtest-hollowmere-2026-12-28.md)): "write the plan for 1-7
in a file. for upkeep, have it an option to auto eat and drink, on by default". That option is decided. The same day the
owner added three things to section 4 (a warning when a companion is under-armed, a damage pick, picks past level 9) and
asked for section 8, the party in the Pack and Character panels. From a review of the RPG they then added the missed actions
(1b), the speed of ordinary turns (0b), the boss fights (4e), first-time help (9), the failing test (10) and their own
playtest (11). A second review, of the first draft, tightened sections 0, 1, 2, 5, 6 and 7 and added the final acceptance
(12). With it the owner decided that **buying** food and drink by yourself is an option of its own, apart from eating and
drinking (section 3). The review of the second draft kept the sections and their order, agreed with every recommendation, and
tightened what must stay exactly the same (0a), which coin a meal may never touch (3), how boss fights are judged (4e) and
what may be shown of a companion who is away (8). The fourth draft answers the first review made against the code: how days
pass (2), what counts as a missed action (1b), what a stored question holds (1a), and how a world's parts are kept (6). The
fifth answers the second: what one of the days passed goes through (2), and what exactly differs with eating by yourself off
(3). The sixth answers the third: how one stretch of the days is told from the next, and what a night in it counts as (2),
and what stays as it is with eating by yourself off (3). The seventh answers the fourth: a rent or a debt that falls due,
water, and an attack on the camp while days pass (2). The eighth and ninth take the last small points of the fifth and sixth,
which were both satisfied. Codex wasn't run. **The owner settled every question on 2026-12-29, Q-1131 to Q-1155, as
recommended**, and asked for the whole plan to be built in one go: their playtest (11) no longer comes before the larger
pieces but after them, and they run the whole suites themselves. Q-1171 came up while section 3 was built and was taken
the same way.

| # | What | Size | Stored shape |
|---|------|------|--------------|
| 0 | Faster turns: a day of the world, then the ordinary turn | small, then medium | none |
| 1 | Fewer missed actions; the game remembers what it asked | small, then ongoing | a new section |
| 2 | Letting days pass | large | two marks, a document version |
| 3 | Eating and drinking by yourself, and buying the food by yourself: two options | medium | marks on the hero's needs, a document version |
| 4 | Companions' blows grow with their level; a damage pick, picks past level 9, a warning when under-armed; boss fights of the right length | medium | none (one more kind of pick) |
| 5 | The Forge's promised rewards are paid | medium | world content |
| 6 | A drawn place no longer saves the whole world | medium | migration |
| 7 | Shorter lists of people; the price of a room | small | none |
| 8 | A tab for each companion in the Pack and Character panels | medium | a note when they part from the hero, a document version |
| 9 | First-time help, and the player guide in the app | small | none (a browser note) |
| 10 | Small repairs: the failing test, the outdated notes (done 2026-12-29) | very small | none |
| 11 | The owner's two-hour playtest | the owner's | none |
| 12 | Final acceptance: a month in Hollowmere, then the owner plays it | medium, then the owner's | none |

**Build order:**

1. **10**, the small repairs: done 2026-12-29.
2. **1**, the actions the game misses, first of the real work (1b's sorting of the misses, then 1a and the rest). **0** runs
   beside it, and shares no code with it.
3. **9**, first-time help, so that it is there for the owner's playtest.
4. **11**, the owner's two hours, was to come here. The owner asked on 2026-12-29 for everything to be built first.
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

**The rule: the result is exactly today's, for every state and every minute tested.** It is a change of speed only.

- **The answer must not change.** Today "nearest" is by whole days, and settlements the same number of days away go by id.
  One search from all the settlements at once would go by minutes and pick another town in those cases. So it is one
  search for each settlement, starting from all its places, then today's rule.
- **Backwards means against the arrows.** A road that runs one way only is turned round for the search, so the time found is
  still the time from the place to the settlement.
- **The world's means of word** (a telegraph, a feed) are applied after the search, as now. Its divisor counts only where the
  means cover both ends. A place in no settlement is its own end, so it is covered only if it is named. Where the means need
  no road, a covered settlement that no road reaches is one day away.
- **It is worked out again when anything it read has changed.** For the roads (`_edges`) that is: the routes and their state,
  the world's flags, sieges, and the three things below. For the places: a settlement that begins or ends, or a place that
  joins one. And the means of word themselves. What the hero holds and wards do not count, since word doesn't ask for a permit.
- **Three things change with the clock while no record does:** a flood or fire closes a road at one minute and frees it at
  another; a bridge that was built counts from the day after it was finished; a season shuts and opens roads. So what is
  compared is never the record but what it comes to at the minute asked about: the roads closed, the roads mended and the
  season then. That is cheap to work out, and cannot miss a boundary.
- **It lives with the turn.** `TurnWorld` keeps the answer and drops it in `fold` when a change it depends on is folded, since a
  fold writes the campaign in place and a reader could not tell. The three things that go by the clock are compared each time
  it is asked for. Rules stay pure and nothing is kept in a module: `person_settlement` and `residents` take the answer as an
  optional argument, and work as today without it. Only the three askers above are handed it, not the seventy-odd other uses.

**Done when**

- the same day gives exactly the same changes before and after (a comparison over 30 days of three worlds);
- a test asks both ways, old and new, for every place, and the two never differ: after a road is closed and a town besieged;
  a minute before and after a flood begins and ends, with nothing else changed between; across the midnight at which a
  bridge begins to count; across the turn of a season; with one-way roads; with two towns the same number of days away; and
  with means of word that cover everything, only some settlements, or need no road;
- a day of this campaign takes under 1 s, and a week under 6 s;
- `src/tests/rehearsal/rpg/turn_overhead.py` measures a midnight in a large campaign, so it cannot creep back.

**This change alone won't reach that.** Without the 70%, a day still takes about 1.4 s and a week about 10. So profile again
once it is in, and take the next largest cost, by the same rule: the result is exactly today's. Section 2 waits for the figure.

### 0b. The ordinary turn

**Today.** The game's own work in a turn takes 204 ms at 1 MB (p95, 2026-12-22) against a limit of 150, with 34 database
statements at the median against 20. In October it was 132 ms and 20. The slowest turns hold a full pass of Python's garbage
collector, 42 to 73 ms; without one the figure was 147. The wait the player feels is mostly the model's, and that was last
measured on 2026-10-31.

**Change.** Measure again first, after 0a, since the figures are older than several systems. Then in this order: gather the
statements that grew since October into fewer; keep the full collection out of the turn, by running it between turns; and
only then look for slow rules.

**The collection may only move, never disappear.** Everything else in the same process waits while it runs, so it runs when no
turn or live call is going on, and a limit on memory forces it if no such moment comes. Before and after are measured: how
often it runs, how long the longest pause is, and how memory grows.

**Done when** `turn_overhead.py` gives p95 at or under 150 ms at 1 MB and at most 20 statements, and the latency gate has been
run again, so the model's share is a figure of today. Over 500 turns memory levels off, at no more than a tenth above today's,
and no request beside the game waits longer than it does now.

## 1. Understanding typed lines

### 1a. The question the game asked

**What the player experiences.** "Which Tollens do you mean, the elder or the younger?" stays open until it is answered.
The player may look at their pack, ask the price of bread, and then type "the elder", and the game knows. A small strip
above the box shows the question, its choices, and a way to drop it.

**Today.** `_just_asked` (`session/turn/intent.py`) reads only the last turn told. The choices live in the browser
(`rpgTurnOffers.ts`), which keeps only the last turn's. One line in between loses both.

**Change**

- **The game asks in three ways, and each keeps its choices somewhere else.** When a turn ends in any of them it also returns a
  new change, `QuestionAsked`: the question, the line it was asked about, the place, the turn and the choices, as the table
  says. `QuestionClosed` ends it. One question is open at a time, and a new one replaces it.

| Who asks | Where its choices are today | What is stored |
|----------|-----------------------------|----------------|
| code, when a line fits two readings (`_plan_read` in `session/turn/player_text.py`) | `options` and `option_actions` of the plan | each choice with its action |
| the model, when it can't tell what was meant (`unclear`, or `unclear` about buying, a meal, a foe, a place) | worked out from the reason in `session/turn/suggestions.py`: the wares, the foes, the places. For a plain `unclear` they are only "Talk to ..." cards, and for `unclear:what` there are none | the wares, foes or places with their actions. For the other two, the question and the line only |
| a rule, before it does something ("a journey of three days: go?", which bed, what to make, which ride) | `choices` of the resolution | each choice as the plan it asks for |

- **"Which person do you mean?" carries its candidates.** Where the question is about one of several people or things, code
  gives it those that fit the words, so it is stored as the first row is and not as a plain `unclear`.
- **A question with no choices stored** is still open, still shown and still told to the model. Only the matching by code below
  has nothing to match.
- **A yes is never kept.** A rule that asks before it acts is asked again when its choice is taken later, with the price, the
  days and the danger of that moment. What it told the first time (the sum, the days, the danger, whichever it named) is stored
  with the choice, so the two can be compared. If they are the same, it goes ahead; if not, it says what changed and asks.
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
- **A question goes before waiting acts.** Both can be there at once: the first of three acts asks something, and two wait (1b).
  A short line ("yes", "the elder") is then read as the answer, and the acts are offered again once the question is closed.
- The web strip reads the open question from the campaign, so it survives a reload and shows on another device.

**Stored shape.** One new section in `foundation/state/sections.py` holding both the open question and the acts that wait (1b),
document version 83. Four changes write it: `QuestionAsked`, `QuestionClosed`, `ActsLeft` (the acts to come, in order, each with the
player's words and the turn they were typed) and `ActsDropped`. The upgrade adds nothing: a campaign without the section has no
open question and nothing waiting.

**Tests.** Asked, one other line, then answered; asked, three other lines, a reload, then answered; answered with words
that fit two choices; the asked-about person gone; and the question replaced by another. Each of the three ways of asking: a
plain `unclear` with no choices, answered two lines later; a journey agreed to three lines later, once with nothing changed and
once with the price or the road changed since. A question asked while two acts wait, answered,
and the acts offered again. The intent set gains lines that answer an older question, and lines that look like an answer but
aren't.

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

**But they are two different faults.** The gate counts every line after which nothing changed, whatever the reason. Every line
that asked to buy was read as buying (14 of 14), and four of five about resting as resting. About nine of the 19 were **read
rightly and then refused by a rule**: no coin, no bed here, not tired. Only the other ten or so were **misread** (about 13% of
the 79). A better prompt can't mend the first kind, and code can't mend the second.

1. **Sort the misses first.** Every miss of the 300, and of the lines the playthrough collected, goes under one cause:
   several acts, an odd question, the wrong person of two, a thing by another name, a kind of act confused with its
   neighbour, or read rightly and refused. The rest of 1b is ordered by that count, not by guess.
   - Of those refused, a line whose label expects a change that its scene cannot give (a purse with no coin, a room with no bed)
     is a fault of the set: the scene is put right, and the change is listed.
   - For the others the player must be told why nothing happened, and what would do (step 5).
2. **Lines with three acts.** `session/turn/second_act.py` handles one act more: it says what is left and offers it as
   one press. Make it a list: the first act is done, and the rest are said in order and offered one after another, up
   to three. Still one act a turn, so each has its own roll, time and stop (Q-1131).
   - The model marks one act more today (`then`). It learns to mark a list of at most two, each judged by code as now.
   - What is left waits in the campaign beside the open question (1a), since the browser keeps an offer for one turn only: the
     acts still to come, in order, in the player's own words. A line about something else leaves them waiting.
   - **They go** one by one as each is done, and all together when the player drops them, when a fight begins, when a journey is
     begun that isn't itself one of them, or six turns after the last of them was offered. All four are things code can see. Going
     somewhere is often the first act of the line ("go to the market and buy bread"), so that journey clears nothing.
   - Each is read again against the world as it is by then, never carried out as it was first understood: after walking to the
     merchant, "buy a sword" means one of the merchant's swords.
3. **The person or thing.** Code narrows the candidates before the model reads: who was last spoken to, who is here,
   what is carried, what was just named. What remains two after that is asked, which 1a now makes cheap.
4. **Questions.** A question about the world ("who rules here?") should never become an act. Collect those that failed,
   and give each an answer from the engine or an honest "you don't know".
5. **Never silently nothing.** When the reading holds an act and code cannot do it, the turn says so, and what would do. When
   the reading is unsure whether an act was meant, it asks, and 1a keeps the question open.

**Aim** on the whole 1,200 lines: **misread actions at or under 10%** (Q-1149), kind of action 88%, person or thing 92%, and false
acts at or under 1.5% by the upper bound the gate already uses (none in 221 lines gives 1.7%, so only the whole set can show it).
These are aims for the work. The gate's own limits in `current-state.md` change only when the owner says so.

**What each share is a share of** is fixed by the labels in the set (the lines whose right handling changes the game), never by
how a run went. Three figures are printed, here and in `current-state.md`:

- **missed**, as `scripts/rpg_intent_eval.py` has it today: nothing changed. It is kept so that old and new runs can be compared.
- **misread**: nothing changed, and the reading was not the labelled act on the labelled person or thing.
- **read rightly and refused**, with the rule that refused. Each must have told the player why; one that didn't counts as
  misread.

And beside them:

- A line that was answered with a question counts as missed and as misread, and how many those were is printed. So asking more
  can't pass for understanding more.
- Lines with several acts get a figure of their own, counted in acts: each act labelled in the line, against those done or
  offered next in the right order. It is not mixed into the 10%.

## 2. Letting days pass

**What the player experiences.** "I let a week pass at home." The game answers with one page: what the hero did, what was
eaten and paid, what happened to the people who matter, and why it stopped if it stopped early: "On the fourth day Vosk
sends word: the hearing is tomorrow."

**Today.** The longest wait is 12 hours (`rules/waiting.py`), and the longest sleep 18 (`rules/rest_hours.py`). A child is
an infant for 60 days at the brisk pace. The world is ready for whole days: `move_on` (`session/turn/world_tick.py`) cuts a long
turn at each midnight and lives each piece in order. **The hero is not.** A turn first does the hero's act and wears their body for
its whole length (`lived_through`), and only then moves the world on once. Within a piece, only the world's pressures go hour by
hour: the law, undertakings, illness and word are each looked at once. And a turn that must stop early is worked out again from
its beginning (`stop_at`), which only a wait and a journey can do.

**Change: a mechanic of its own**, `days_pass` (a row in `rules/mechanics.py`, a resolver in
`session/turn/resolution.py`, its rule in `rules/days/`, a package with one subject a file).

- **What can be asked:** "three days", "a week", "until the hearing", "until the child is born", "until spring". One turn
  passes at most 7 days, or 30 with an "until" (Q-1132). When what is waited for is further off than 30 days, or nobody
  knows when it comes, the game says so before any time passes, and offers the 30 days as one press.
- **Where:** a home, a rented room, an inn, paid by the night from the purse and told as a sum beforehand, or a camp.
  Everywhere there must be food and drink for at least the first day. Coin counts as food or drink only where section 3 would
  buy: buying is on, a seller is here, and the coin isn't kept back. Not in a fight, in a cell, in the middle of a journey,
  in hiding, where the hero has no leave to be, or while hunted there. A refusal says why, and what would do.
- **Sleep:** the hours from midnight to eight are slept, in the room or at the camp they are in, and the rest of the day is
  lived awake. Fewer than eight, because the days end or stop in the middle, give their share, as a sleep cut short does.
  Sixteen waking hours tire a hero by 40 at the Normal pace, and a night takes off 60 in a room and 40 in a camp, so
  tiredness doesn't pile up. Where it would (a harsher setting, bad weather), they sleep on into the day, as long as it takes
  to be awake until the next midnight. A hero who is already too tired for that when the days begin, at two in the afternoon
  say, lies down at once by the same rule. They never drop where they stand.
- **A night counts as a night's rest in every way.** `night` (`rules/rest.py`) gives what a night does to the body, without
  taking time of its own. But it doesn't say that a rest was taken: only `rest` does (`RestTaken`), and much goes by that. So
  each night also says so, whenever a night asked for today would: a whole one, and one cut short by need, a flood or an
  appointment, but not one in which the camp is come upon. Then, as after any night today:
  - the place becomes the one the hero wakes in after a fall, a guise that is only paint is gone, and what the hero was
    sustaining ends;
  - companions may talk as they rest, and **a choice between two companions that is still open is taken as refused**, so the
    one who asked leaves. The game says this before the days begin, and one opened during them stops them (below);
  - a night at home is a day at home (`home_rest` in `rules/family/scenes.py`): the hero hasn't been away, so no child grows
    distant, and no scene of coming home after a long time follows.
- **Needs:** each day the hero eats and drinks by section 3, and the company as it does now. The days stop when what there is
  to eat, to drink and to pay with will not cover the next one, for the hero and for everyone who eats from the pack. With
  **Eat and drink by yourself** off, the hero still eats from the pack for these days, as on a journey, and drinks water
  where it is free: asking for a week is asking to live it. **Water** is looked at like food. Where it is free, all drink and
  the waterskin is filled, each day. Where it isn't (plains, hills, forest, desert), a full waterskin is five draughts, which
  last one person about a day and a half, and then the days stop. What the next day takes is reckoned with the heat as it is
  and each body's illnesses, which today's reckoning leaves out (`a_days` in `rules/party/supplies.py`): in a hot desert
  waking thirst is half as much again. Nobody goes looking for water or food by themselves: that is a check with a risk, and
  the player's to try. With **Buy food and drink by yourself** off, nothing is bought: the game says beforehand how many days
  the food will last, and stops when it is gone.
- **What the hero does** is what they are there for: rest, or time with a partner or children when at home with them.
  Healing, lessons and tending go on at their own daily pace. No wage is earned (Q-1133).
- **Affection from a quiet day** counts at most once in seven days for each person, so days cannot be passed to buy a vow.
  Today's limits can't do this: they are kept for one day and one source, and a quiet hour also needs the two to have talked
  since the day before. So it is a source of its own, and the person's row keeps the day it last counted. **A child's
  closeness from a night at home** is held to the same seven days while days pass (Q-1153). Today it is three points each
  day, which a month in one line would make ninety.
- **The hero's affairs go on without them.** What the game takes and gives by itself goes on each day by the day's own rules,
  exactly as when the hero is playing: a business's takings and costs, dividends, upkeep, the household's week, companions'
  wages, and what others owe the hero. The page adds up what came in and what went out.
- **A rent and a debt are different: today only the player's own act pays them** (`_rent` in `rules/economy/property.py`,
  `_repay` in `rules/economy/credit.py`). However full the purse, a rent that isn't renewed ends and the place is lost, and a
  debt goes from overdue to notices, collectors and seizure. So before the days begin the game names each one that falls due
  within them, with its day and sum, and asks once: **Pay them as they fall due**, or **Stop the day before** (Q-1154). Each
  is tried first where the hero stands: one that can't be paid from here is named with the reason and not offered. A line
  that says it already ("let a week pass and pay the rent") isn't asked. The question is one the game remembers (1a), and the
  answer holds for these days only.
  - *Paid:* on the last day before it falls due, and one already overdue at once. The stretch that ends at midnight leaves
    the clock on the new day, so anything later would first be told as unpaid. It goes by the same two rules as when the
    player pays, with their refusals and their receipts, and is told with its sum. A debt is paid only when the purse covers
    all of it: `_repay` would otherwise take the whole purse as a part.
  - *Not to be paid*, or it can't be (too little coin, the one who lets the room isn't here, a house rented in another town),
    or it arose during the days: they stop the day before. **Whoever then asks for the days that are left lets it go by:**
    the game says what that costs ("The room will be let to somebody else"), doesn't ask again, and stops next only when it
    has grown worse.
- **Each stretch of the days is a whole turn's worth of living.** An ordinary turn does much more than move the world on.
  After `move_on` it works out what the time led to (`led_to`, all the steps of `session/turn/consequence_steps.py`): debts
  and property, quests, the companions, love and family, the story. Then what the hero now knows, what is said of an illness,
  and who was changed by it all. Some of these do one thing a turn on purpose: one loan at a time, an illness told at least
  12 hours before it can kill. Lived once at the end of a week, they would leave out most of the week. So the part of
  `run_planned_turn` from the hero's body to the last of these becomes **one shared part, used by the ordinary turn, which is
  one stretch, and by the days, which are several** (`session/turn/days.py`):
  1. Take the next stretch: up to the coming midnight, to a moment known beforehand, or to the end of what was asked, whichever
     is first.
  2. The hero lives it: sleep, needs and meals, the purse, and what they are there for.
  3. `move_on` lives the world for the same minutes, with its own look at the floods and fires ahead.
  4. What it led to is worked out from this stretch's own changes, the campaign as it was when the stretch began, and who was
     there then.
  5. Look for a reason to stop. If there is none, go round again, from the clock as it now stands and not as it was planned.

  **The same look is taken before the first stretch.** It reads two rows of the table below: what falls due today and isn't
  to be paid, and food and drink for today. If it finds something, no time passes and the game says why. A payment is marked
  as said all the same, and the page offers to let the days pass anyway, with what that costs. Want of food or drink can't be
  passed over so. The other rows are read from the first midnight on: a parent with a gravely ill child at home may ask for
  days beside them.

| Once in every stretch | Once in the whole turn |
|-----------------------|------------------------|
| the hero's body, needs, meals and what they do | reading the player's line, and folding what waited since the last turn |
| `move_on`, who came and went, abilities that ran out | the count of turns |
| `led_to`, with every step | the scene's map and the world's map |
| what the hero knows, what is told of an illness, who was changed | the pace of the story, the journal's entry, the narration |
| the look for a reason to stop | the one commit |

- **An ordinary turn comes out as today, in the same order**, and the golden doesn't move for this. In that order other
  things stand in between, so the shared part is **three pieces**: (1) from the hero's body to what the time led to; (2) what
  the hero now knows; (3) what is told of an illness, and who was changed by it all. An ordinary turn makes the scene's map
  between the first two, and the pace of the story and the world's map between the last two. The days live all three pieces
  in every stretch, and do what is done once after the loop, when it is known which stretch was the last. That changes
  nothing for the hero, who is in the same place throughout. The third piece also gets the changes the maps and the pace
  made, and reads nothing of them today; a test keeps it so.
- **One turn, saved once.** A fault on the fifth day leaves the campaign as it was, and undo takes back the whole. It is still
  the one clock and the one `move_on`.
- **Each stretch has a stamp**, handed to `move_on` and to all that follows it. Today they read two numbers from the
  campaign, and neither changes between one day and the next here:
  - *the turn's number* seeds many of the hero's rolls and those in `led_to`, so every day would roll alike. When days pass,
    **the minute the stretch begins seeds those rolls instead** (`d` and the minute). So do the few that are seeded by the
    revision, like what is overheard (`rules/ambient_talk.py`);
  - *the campaign's revision* rises only when the turn is saved. A memory, a lead or a request gets its id from it, so two
    made on two days could get the same id, and the second would be taken for the first. When days pass, **such an id keeps
    the revision where it stands today and gets the minute added at its end**.

  **The revision never leaves an id.** It never goes back, while the minute does when a turn is undone. That is what keeps a
  chapter written for an undone week from being taken in the week played instead (`fold_act` in `rules/arc/acts.py`), and
  some rules read the revision out of a lead's id (`foundation/state/reduce_story.py`, `rules/quest/story_package.py`).

  **Whatever reads such an id must still understand it.** One reader wouldn't today: `deed_of` (`rules/party/deeds.py`) takes
  only a memory's subject of exactly three parts, `deed:{revision}:{kind}`. With a fourth, companions, and people of a creed,
  would judge nothing they saw, and nothing would say so. It learns the fourth part. Many others take what follows an id's last
  colon, so where one does, the minute is joined to that last part and gets no colon of its own. An id that is cut to a length
  (200 for a memory and a request) is cut short enough that the minute still fits.

  **Numbers that are stored and compared stay as they are:** the revision a thread or a quest's layer asked at, the turn in
  which a companion warned (`_tiered` in `rules/party/deeds.py`). They needn't tell two stretches apart. A thread waits for
  one act at a time, and either of a companion's two warnings stops the days, so they can only leave in a later turn. (If
  Q-1152 is answered the other way, the warning keeps its minute as well.)

  Ordinary turns keep their seeds and ids. The world's own rolls already go by the day and hour and stay as they are. Before the
  loop is built, every rule that takes the revision or the turn's number is listed and put in one of these three groups. The
  list also names, for each id and each memory's subject, **every function that reads it back**, and every table kept beside the
  campaign under it, like the lines of people's talk. `_lead_quest_id` is on it too: it makes a quest's id from the revision in a
  lead's id alone. That stays safe while no second lead is noted as long as one waits, and the list says so.
- **What a model writes comes later.** New chapters, layers of a quest and names are written by jobs after a turn is saved. So
  none arrives within the days. What waits for one goes on waiting, as it would for a player who types quickly.
- **Each stretch has its own beginning.** Much of a turn compares the campaign with what it was when the turn began, and a
  turn's work changes it in place. Were that the start of the whole week, a fact that came true on the second day would be
  new again on every later one, and change the same people five times. So each stretch gets a fresh look at the facts
  (`FactPass` in `rules/later.py`, which fixes its first picture when it is made) and a picture of the campaign as the
  stretch found it. Both go to everything that reads the turn's start today: who was there to see (`witnesses`), who came and
  went, what is said of the hero's and the companions' bodies, the steps of `led_to` that take what was before, what the hero
  learned, the floods and fires they see (`rules/nature/known.py`), who was changed, and the life stories. What is
  done once in the whole turn, like the story's pace, still compares with the start of the turn.
- **The picture is a copy of the campaign, at first.** Copying a document of 10 MB took 0.15 to 0.2 s (2026-12-29), so thirty
  copies of the long campaign would be some seven seconds, and they count in the half minute below. If that is too much, a
  reader is given only what it compares, one reader at a time, each with a test that it says the same.

**When it stops**

| Stops for | How it is known |
|-----------|-----------------|
| a court hearing, a contest, an undertaking the hero is in or means to be at | known beforehand, by `expected_within` (`session/turn/cut_short.py`) |
| a meeting the hero has set between two people | known beforehand, once `rules/undertakings/peace.py` says when the next one is and `expected_within` asks it too. Today it doesn't, so this is new, and a wait gains it as well |
| a flood or fire coming here | known beforehand, by the same look ahead a turn takes today |
| the hero falls: a death that throws them back, or the end of the campaign | at once, within the stretch. The setback takes its own hours as today, and nothing more is lived |
| **the camp is come upon in the night** (Q-1155) | at once, within the stretch, by today's own rule and chance (`camp_attacked` in `session/turn/cut_short.py`): half the night counts, without the marks of a night's rest, and the fight opens. What those hours led to is worked out, and nothing more is lived |
| the place is no longer one they may stay in: a home seized, a room's rent run out, a building out of use | at the end of the day |
| a grave illness of the hero or their kin | at the end of the day |
| a quest's deadline within the next day; a payment due in the next day that the purse will not meet (section 3's reckoning); a rent that runs out, or a debt that falls due or goes a step further (a notice, collectors, seizure), when it isn't to be paid or can't be; food or drink that won't last the next day | at the end of the day, looking one day on |
| a birth, a death or an arrest among kin and companions; a companion who warns that they may leave (Q-1152), leaves, or asks the hero to choose between two of them | at the end of the day |
| someone coming to the hero with something to say or ask; an attack on the home or its settlement | at the end of the day |
| war reaching the settlement; an office won, lost or challenged | at the end of the day |

- **What is known beforehand stops the days when it comes,** to the ten minutes the clock counts in, as a wait does today. It is
  looked for again before each stretch, so a hearing set on the third day for the fifth is met on the fifth.
- **Everything else stops them at the midnight that ends its day** (Q-1148). The world works these things out once a day, so
  there is no truer hour to stop at. The page says when in the day it happened, where that is known.

**When several things need the player at the same stop**, they are all told: first by the order of the table
above, then by when each began, then by id, so the same campaign always tells them the same way. Stopping uses nothing up.
A hearing, an arrest and a request each stay open where they already live (the court's, the captives', the quest's
own records) until the player answers them or their own time runs out. The page then offers to pass the days that are left
("Let the other three days pass"). That is a new request, checked again, and it says what is still waiting for an answer
and what it would miss. What has already stopped the days once doesn't stop them again, unless it has grown worse.
For that the campaign keeps, for each thing that stopped them, its kind, its id and how grave it was. The mark goes when a look
no longer finds the thing.

News that needs nothing of the hero does not stop it: it goes on the page. Before starting, the game names any deadline
that falls inside the days asked for, an open choice between companions too, and offers to stop the day before it. For a
camp in the wild it also says that it may be come upon at night.

**How it is told.** First **why the days stopped: every reason, always**, on the page, in the journal and to the narrator. No
limit applies to these. Then what else happened, at most eight things for the narrator, chosen by how near they are to
the hero (own household, own quests, the settlement, the wider world). The rest is in the journal. Repeats are added up:
the playthrough's animals would have been fed seven times in seven lines.

**Stored shape.** Two marks, under a document version of its own whose upgrade adds nothing: the day a quiet day last
counted, on each person's row of affection and each child's of closeness; and what has already stopped the days.

**Cost.** One model call for the narration, whatever the length. The world's part is what 0a brings a day down to. What each
day led to and the copies come on top; the first hasn't been measured. **Thirty days take at most half a minute, all of it
counted,** and are measured on the long campaign before the web part is built. If they take longer, the longest "until" is
made shorter, not the days thinner.

**While they pass** the web shows which day it is, if it takes over two seconds. A running turn already reports to the
browser (`foundation/turn_stream.py`). It gets one event more, `days.passing` (the third of seven), sent through a function
the route hands down, so the loop knows nothing of the web. It is only a notice: nothing is saved until the end. The web
stops waiting for an answer after 45 s and goes on asking whether the turn is done, which is enough for this.

**Tests**

- **Seven days in one line are the same as seven requests of one day,** begun at midnight, with no model's writing coming in
  between: the same world, hero, purse, debts, holdings, quests, ties and illnesses. The turn numbers written beside them
  differ, and so do the revisions, so ids are compared with the revision left out. The day scheduler promises this for the
  world alone and whole days (`test_day_scheduler.py`); here it holds for the hero too.
- **Undone and passed again:** days pass, the turn is undone, and they pass again. Nothing written for the first time is
  taken in the second: no lead, chapter, layer or line of talk.
- **A fact that comes true on the second day** changes whom it changes once, and is learned and told once.
- **A month at home, then an ordinary night there:** no child is more distant, no scene of coming home after a long time, and
  closeness from nights at home counted five times at most. A sustained ability, a painted guise and an open choice between
  companions each end with the first night.
- **A rent and a debt with a full purse,** each three times: paid as they fall due; not to be paid, and stopped the day
  before; asked to be paid but refused, and stopped. A debt already three weeks late when the days begin. A house rented
  elsewhere. A debt paid this way is never first told as unpaid, and costs no regard. A debt larger than the purse, which
  leaves the purse alone. A rent that ends tonight: no time passes. Asked again, the days pass with the rent let go. The same
  after a stop, for the days that are left. Buying off, a full purse and an empty pack; buying on in a camp with no seller:
  no time passes, and asking again changes nothing. A child gravely ill when the days begin.
- **Water:** a week in the hills with food for seven days, which stops before anyone's thirst is critical: alone with one
  full skin, and with two companions and three skins; with two companions and one skin, which is refused before it begins; in
  a hot desert, and with a fever; the same week beside a river, which doesn't stop.
- **A camp come upon** on the third night: half a night, the fight open, no mark of a night's rest, nothing lived after it, and the
  same chance over many nights as when each is typed.
- **A promise broken on the second day** is judged by a companion and by one of a creed who saw it, and one of the same kind on
  the fourth day again. An id at its full length keeps its minute.
- **Things that take several turns today:** two loans due on one day; an illness that is told and then kills; a companion who warns
  and later leaves; two memories of one person on two days, both kept.
- **A week begun at two in the afternoon** is the rest of that day, six whole days and fourteen hours. It equals eight
  requests, each for one of those stretches: "until midnight", six single days, then "until two". Asked for as seven days one
  by one from two o'clock, each would be cut at midnight too, into fourteen stretches, and that needn't come out the same.
- One test for each row of the table: the known ones at their minute, the others at the end of their day, and none a day late.
- Three things on one day, all told and all still open afterwards; ten on one day of a week full of other news, and none of the
  ten left out.
- A hearing set during the days themselves; one 45 days off; the days left passed after a stop, not stopped again by the same
  thing.
- A fault on the fifth day, after which the campaign is as it was; the turn undone.
- A month in a room and a month in a camp, neither ending in a hero who drops; one begun exhausted; a death on the third day.
- A month with a partner gives affection for a quiet day five times at most (the 1st, 8th, 15th, 22nd and 29th day), and the
  same when asked for in thirty lines.
- The 60 days of a child in nine lines or fewer; no food and no coin; buying switched off; the hero with hunger switched off.

Playthrough: a birth to a young child, at home. The golden doesn't move, since no golden line asks for days.

## 3. Eating and drinking by yourself

**Decided by the owner (2026-12-29):** two options. **Eating and drinking** by yourself is on by default. **Buying** the food
and drink by yourself is a separate one, so a player can have the hero eat what they carry and still decide what the purse
is spent on. Whether buying is also on by default is Q-1145.

**What the player experiences.** Meals stop being chores. With food in the pack, or a coin and a seller at hand and buying
switched on, the hero eats and drinks when they need to, and nothing is said. The game brings up hunger only when it is about
to matter: "You have eaten the last of your food, and a meal here costs more than you have." A meal can still be chosen, for
the company, for a feast, or for what a good dish gives.

**Today.** A day in town costs 42 hunger and 85 thirst at the Normal pace. A plain meal gives back 13, a draught 25. So
three meals and three or four draughts a day, each a line of its own. On the road `provisions` (`rules/survival.py`)
already feeds the hero from the pack. In town only the companions are fed, by `members_fed` in `session/turn/body.py`.

**The two settings**, both in the group Survival:

| Key | Label | Default | What it says |
|-----|-------|---------|--------------|
| `auto_meals` | **Eat and drink by yourself** | On | "You eat and drink from what you carry before you go hungry. Off: in town you eat when you say so. On the road, and while days pass, you always eat from your pack, and your companions eat from it everywhere." |
| `auto_buy_meals` | **Buy food and drink by yourself** | On (Q-1145) | "In a town you buy a plain meal when you need one, for you and your companions, and keep your rations for the road. Coin you will owe within the week is left alone. Off: your coin is never spent on food unless you say so." |

What the two do together:

| Eat | Buy | The hero in a town | The hero on the road, and while days pass | Companions with the hero |
|:---:|:---:|-----------|----------------------------------|------|
| On | On | a plain meal is bought; the pack when there is no coin to spare or no seller | from the pack; while days pass in a town, meals are bought | as the hero: a meal is bought for them in a town, else the pack |
| On | Off | from the pack only; nothing is ever bought | from the pack only | from the pack only |
| Off | (hidden, and not read) | only when the player says so, as today; nothing is ever bought | from the pack only, as today but for what is named below | from the pack, everywhere, as today but for the same; **they never cause anything to be bought** |

**Three things change even with Eat off,** and nothing else does:

- when there isn't enough for everyone, rule 9 decides who eats first (Q-1150);
- where food is eaten without being asked for (the road, companions anywhere), stolen things and what is forbidden to the one
  who eats are now left alone (rule 5);
- a hero alone is told when their food runs low on the road, as a hero with companions is today.

Everything else stays: a hero on the road eats and drinks to keep below 60, companions keep below 50 and drink down to 25,
the waterskin goes before cups, water that is free is drunk only when the player says so, and a good dish is eaten last and
gives what it gives. Days passed are new, so they have no "today" to keep to: with Eat off they go by the road's rule, and
drink where water is free.

- **Buy** is shown only while **Eat** is on (`while_on`, which settings already have): with nobody eating by themselves
  there is nothing to buy a meal for. **While Eat is off, Buy is not read at all**, whatever it was last set to. That is the
  rule's doing (one function answers "may a meal be bought?"), not only the panel's. The value is kept: turn Eat on again and
  Buy is as the player left it.
- **Eat** is shown while hunger or thirst is on; `while_on` names one setting today and learns to name two.
- They meet the rule for settings (Q-564): without them a player types three lines a day that decide nothing, and no single
  default fits both those who enjoy the upkeep and those who don't. They stay out of the New Game wizard.
- A campaign already begun has no value for either, so each reads as its default (Q-1134). Because coin is then spent without
  being asked, the release notes say so, and the first meal bought in such a campaign is told once, with where to switch it
  off.

**The rule** (`rules/survival.py`). Four places feed people today and all go by it: `body_step` and `members_fed`
(`session/turn/body.py`), `cut_short.live_through`, and the check of supplies before a journey
(`session/turn/travel_means.py`), which must count only what the hero would in fact eat.

1. With Eat on, when a turn's time would take the hero's hunger or thirst to 45, below the warning at 60, they eat or drink.
   With Eat off, on the road and while days pass, they do so to keep below 60, as on the road today. **Companions keep their
   own marks whatever the settings say:** below 50, and they drink down to 25.
2. **Drink:** with Eat on, and for days passed, free wherever water is free, which is anywhere in a town, filling the
   waterskin too; else from the waterskin, then from cups in the pack; else, with buying on, a plain drink from a seller
   here. That last is rare: a seller where no water runs.
3. **Food, in a settlement with buying on:** a plain meal from the provisions stall, at its price there, so rations stay for
   the road (Q-1135). **A hero of small means has the stall's coarse ration instead** (Q-1171, found while building): where
   the coin that isn't owed would not pay for a week of plain meals for all who eat, and the ration feeds more for its price.
   It is eaten there and then. **Otherwise** (elsewhere, no coin, no seller, or buying off): from the pack, the lowest quality first,
   as today. So a good or fine dish is a last resort. It then gives what it gives today, and the receipt names it.
4. **It buys only what is eaten there and then.** It never fills the pack for a journey (Q-1146). Of today's `buy`
   (`rules/economy/trade.py`) it keeps the price and the stall's stock, where there is one: a staple has none. It leaves out
   the haggling, the trust and the seller's memory of a trade, and any time or practice.
5. **Never by itself:** what a quest needs; what is spoiled; anything stolen (`stolen_from` on the thing); and what the
   hero's creed or culture forbids, by the taboos there are. Never against a fast the hero keeps. The same for companions, in
   town and on the road. Today the pack's food leaves out the quest's and the spoiled only, so the other two are new there.
   Nothing marks a gift, food that is tainted, or what has alcohol in it, so none of these is promised. A meal eaten this way
   is marked as eaten from need. That mark matters to **fasts** alone, which look at whether a meal was chosen. A **taboo**
   looks at what was eaten, whoever chose it (`rules/belief/taboos.py`), so only leaving the dish out keeps the hero from
   breaking one.

   **When stolen or forbidden food is all there is,** nobody eats it by themselves (Q-1151). The game says so once ("All that
   is left is the bread you took from Mara's stall"), with **Eat it** as one press, and then the warnings of today go on.
   Quest things and spoiled food are not offered.
6. **Never** in a fight or in a cell. It is caught up at the next chance. **Nobody eats asleep, so they eat before lying
   down,** for the hours of the sleep ahead: companions do this today before any night, and everyone does in a camp on the
   road. With Eat on, and for days passed, the hero does it before any night.
7. **Coin: a purchase made by itself never makes a payment the hero must make unaffordable.** A plain meal or drink is bought
   only if the purse afterwards still covers everything that must be paid within the week, as counted here:
   - **What counts:** hirelings' wages, the household's and carers' week, a home's upkeep, a stall's shortfall, a rent about
     to run out, a debt due or overdue, and any tax or other compulsory payment, now or added later. Some fall on the world's
     own week and some on a day of their own, so the reckoning looks at whichever is longer: to the end of the world's week, or
     seven days on.
   - **By the economy's own rules, never an estimate beside them.** The rule that charges a payment also says when it next
     falls due and how much it will be (`rules/party/upkeep.py`, `rules/family/home.py`, `rules/economy/property.py`,
     `rules/economy/credit.py`), and one function adds them up. A new kind of payment joins there.
   - **Income is not counted.** Nobody can say when the hero will next be paid, so those days stand for "before the next
     income": each weekly payment falls at least once within them.
   - **When the coin is spoken for,** the hero eats from the pack. With nothing there either, the game says so once ("What
     you have left is owed for the household's week") with **Buy a meal** as one press: the choice is the player's.
   - No time is taken beyond the turn's own.
8. **The company** eats from the same pack as the hero, whatever the two settings say, as today. Meals are bought for them only
   when both settings are on, from the hero's purse and under rule 7.
9. **When there isn't enough for everyone**, whoever is hungriest eats first, one portion at a time; at equal need the hero,
   then companions by id. Today the hero eats their fill first and companions follow in the order they are listed, so
   the last of them could go without while others were nearly full. This order holds on the road too, and with both options off.

A meal the player chooses keeps everything it gives today. One bought by itself is a plain one, and gives only its food.

**What is said.** Nothing in the scene. The turn's receipt has one line for the day ("Meals and drink: 9 copper"). The
narrator is told only when the hero cannot be fed: once when nothing is left that the settings allow, then at the warnings of
today. With buying off and food for sale here, that one line says so ("You have eaten the last of your food. Mara sells
bread"), with **Buy a meal** as one press.

**What is remembered.** Today only one mark is kept, how low the party's supplies were last said to be, and only for a hero with
companions (`rules/party/supplies.py`). A hero alone is never told. These join it in the hero's needs, under a document version
of its own. Its upgrade writes one thing: that a campaign begun before the options still has to be told of its first bought meal.
Nothing else could tell an old campaign from a new one afterwards.

| Mark | Set | Cleared |
|------|-----|---------|
| supplies told as low or gone, now for a hero alone too | when it is said | when they are filled up past that again |
| the first bought meal is still to be told | by the upgrade, in a campaign begun before the options | when it is told |
| "all that is left is stolen or forbidden" was told | when it is said | when there is other food again |
| "what you have left is owed" was told | when it is said | when a meal can be bought again, or the coin is no longer owed |
| what was eaten and paid today | with each meal | at midnight, once the day's line is written |

**What it does to the game.** Hunger remains a matter of the road, the wilds, prison, siege, famine and an empty purse.
Because the cost of living is now always paid, the economy gate is run with both options on: a hero who works must still
come out ahead.

**Tests.** A week in town leaves needs under the warning, with the purse less by three meals a day; no coin, food in the
pack; neither; only quest food; only stolen food, told once and eaten by the press; only a good dish, eaten last, with its
effect and its name in the receipt; a dish the hero's creed forbids, for the hero, for a companion, in town and on the road;
a fast; each row of the table of the two settings, for the hero and for a companion; with buying off, a month in which the
purse never moves for food; eating off, as today but for the three things listed, each with a test of its own, with a hungry
companion beside a stall and Buy left on, and the marks of 60, 50 and 25 kept; a night's sleep with a hungry company, fed
before it and not in it; Eat off and on again, with Buy as it was; a purse one copper short of each kind of payment after a
meal, and one that just covers it, on the first and the last day of the world's week; what the forecast says of a week
against what the economy then takes; two portions for a party of four, the same however they are listed; each mark said once,
after a reload too; an old campaign without the keys; and the published-world golden, whose diff will show meals and is
explained in the commit.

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

- **Under-armed** is when what they fight with, by 4a and with their picks, does on average less than **three fifths** of a common
  blade at their level. Worked out for levels 1 to 30, that is the townsfolk with bare hands from level 2 on, and never a fighter
  or a hardy one: rounding takes the hardy down to 0.63 at level 3, and the townsfolk are between 0.40 and 0.57.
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
- **They also choose better.** Today one choice is made and given to every pick waiting, which is why all four of Ysolde's were
  health. Now each pick is chosen by itself, counting those before it, the ones taken a moment ago included:
  1. the first pick their leanings name that they do not already hold twice, a daring one or a guard naming *strikes harder* after
     to hit;
  2. with none left, the kind they hold least; at equal numbers to hit, then health, then strikes harder, then checks.

  A pick not open to them is passed over: a fourth *strikes harder*, or checks for a calling that helps with none.

**Tests.** The table of 4a at each level; a poor weapon never makes the blow weaker; the warning for every calling with bare
hands at every level from 1 to 30 and for a better weapon in the pack, and none for what the hero wears or a quest needs; the
damage pick with and without a weapon, and refused the fourth time; picks waiting at 12 to 27; an old campaign's companion
catching up, by hand and by themselves, with three waiting at once that don't all come out the same; the reducer refusing a
pick at a level that has none.

**Gate.** The balance simulation ([combat.md](combat.md)) with a hero of level 5, 10, 13, 16, 19 (where the Hollowmere
playthrough ended) and 25, alone and with one, two and three companions one level behind. Each is run with fighters, hardy
companions and townsfolk; with bare hands and with a weapon of their level; close up and from a distance; with powers and
without; and with companions who took damage wherever they could and who took none. It gives the win rate, the median rounds
and each one's share of the damage. For a middling party (4e), a fight at its level must not end sooner than its range. If it
does, the shares and the picks go down, not the enemies up. The companions' part of this work (4a to 4d) must not change the
numbers of a hero who fights alone: those runs come out the same, blow for blow, before and after it. Bosses are tuned apart,
in 4e.

[party.md](party.md) section 5 is brought up to date with the new picks.

**Built 2026-12-29 (4a to 4d).** Two things differ from the text above.

- The warning's rule is in `rules/combat/companion_arms.py`, not `rules/party/`: there it would have made the party's rules
  and the item rules import each other.
- **Merchants and scholars keep back** (combat.md, part 1). The simulation showed that with a blade or bare hands they never
  strike in most fights, so "a blade would serve them better" alone would have misled. Their card now says that they keep
  back, and names a weapon that shoots before any other.

What the gate gave (`scripts/rpg_companions_sim.py`; a boss of the hero's level against a middling party, one of each
calling, with weapons and powers of their level; median rounds):

| Hero's level | alone | one | two | three |
|---|:---:|:---:|:---:|:---:|
| wanted | 8–12 | 6–10 | 6–10 | 5–8 |
| 5 | 13 | 9.5 | 6 | 7 |
| 10 | 13.5 | 8 | 6 | 6.5 |
| 16 | 11 | 8.5 | 6.5 | 6 |

So no company makes a boss fall too soon, and the shares and picks stay as they are. A hero alone is at the edge or just over
it, which is 4e's matter. Their fights came out the same, blow for blow, before and after this work (48 make-ups, 12 fights
each). Three picks of harder blows and three of truer ones are worth the same, so it is a real choice. Against one ordinary
creature of the hero's level a fight takes 7 to 8 rounds alone and about 4 with two or three companions.

### 4e. Boss fights, tuned together with this

**Today.** A boss should take 8 to 12 rounds, and nothing says for how many fighters: the fixed set of boss fights is fought
with whoever the simulated campaign happens to have along. Those measured outside it are listed as `PENDING` in the
playthrough suite's `test_balance.py`:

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
- **For a hero alone too.** The stronger companions must not be what makes a boss bearable, so each boss is fought by the hero
  alone and with one, two and three companions.

**One range cannot hold for both.** In the party simulation, going from one companion to three cuts a fight from 5 rounds to 3,
and from 8 to 5. So each has its own (decided, Q-1147; first values), and its own way of being put right:

| Who fights | Rounds | What is changed when it is out |
|------------|:---:|------|
| the hero alone | 8–12 | the boss: how sturdy it is, how high it may rise. Companions' numbers have no part in it. |
| with one or two companions | 6–10 | the companions' shares and picks (4a, 4c), never the boss, which is already right for one |
| with three | 5–8 | the same |

The hero alone is settled first. If a party's fights are too short even with today's companions, their shares are not the
cause: that goes to the owner, and is not hidden by making the boss harder for everyone.

**How long a fight takes also depends on level, gear, powers, skills and tactics**, as the owner added (2026-12-29). So the ranges
are for a middling party: at the boss's level, with gear of that level, the powers and skills such a party has, played sensibly
but not cleverly. The simulation prints the spread around it:

| Varied | From | To |
|--------|------|-----|
| level | two below the boss | two above |
| gear | plain, some levels behind | the best to be had at that level |
| powers and skills | none used | used whenever they help |
| tactics | stand and strike | cover, distance, weak points, guarding each other |

- **A well prepared party may win sooner than its range, and a poorly prepared one take longer or lose.** That is what preparing is
  for, and nothing is tuned to take it away.
- **The outer limits are for the spread, as first values:** no boss falls in under 3 rounds to a party at its level, however
  well prepared, and none takes over 20. Past those something is wrong with the boss or with one power or item, and that one
  is put right.
- Each of the four must make a difference of its own that can be seen in the figures. One that changes nothing is a finding.

**Done when** `PENDING` holds nothing about the length of fights, each world's bosses are within the range of each row for a
middling party, and the spread stays within the outer limits. The owner's playtest (11) comes before this work, so it says
how today's bosses feel. The evening of section 12 says whether these ranges feel right.

**Built 2026-12-29.** `rpg_balance_fights` fights its fixed set with nobody, one, two and three companions, and judges each by
its own row; `rpg_companions_sim.py --spread` prints how much level, gear, powers and tactics each move a fight. What was tuned
is the worlds' own numbers:

- **Aurelia:** less health for the Sky Manta, the Glass Wight and the Echo Wolf. **Vesper-9:** less for the Cerberus Squad, the
  Vat Hound, the Pale Choir Drones and the Lockdown Warden, and the squad and the hounds rise to level 10. Its two guardians,
  the Warden and the Sludge Mender, are hurt by what they are weak to, and the Mender fights as a brute. **The Market Road:** a little less for its
  small creatures, and the Quarry Husk and the Bandit Brute rise to level 10.
- Median rounds, alone and with one, two and three companions, on 28 heroes a world:

| World | After 100 turns | After 500 turns |
|-------|:---:|:---:|
| Aurelia | 12, 9, 7, 7 | 12, 8, 7, 6 |
| Vesper-9 | 12, 9, 8, 8 | 9, 6, 6, 6 |
| The Market Road | 11, 7, 7, 7 | 11, 8, 7, 7 |

- **A region's danger still caps what an ordinary encounter there may be,** so a creature that may rise to level 10 does so only
  where its region lets it: in Vesper-9 the squad was given the Crown Spires for that.
- **The spread stays inside the outer limits for a party at its level.** Only a lone hero whose gear is four levels behind, or a
  lone archer at level 5, goes past 20 rounds.
- **Two bands of the balance run moved, with their reason, and `PENDING` stays empty.** Meals take no turns any more (3), so
  its player's 500 turns hold 42 fights in Aurelia where they held 34, and the hero ends at level 11 where they ended at 9: the
  late level's band is 5–12, not 5–9. The pace a fight is the same. And since that player never leaves the first regions, whose
  creatures stay at level 1 to 4, an ordinary fight after 500 turns may take 2 rounds; after 100 it is still 3 to 5.
- **A campaign under way keeps the creatures it began with;** they are copied when it starts.
- Aurelia's sections reach its bundle only through `author_play_sections.py`. Its source is 37 files now instead of 1,049: an
  export holds the world as it stands, no longer every revision before.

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
| right | a pass through the lower gate; free lodging | for a price waived, the fact this ending leaves and the effect that reads it (`WaiveEffect`, which already says for how many days). For a way through, **an item that carries a `permit`**: a road that asks for one looks at what the hero carries and at nothing else (`held_access` in `rules/ways.py`) |
| knowledge | the real meaning of the quickening beat | a fact of the world, by id, that the hero then knows (`FactLearned`), or a person, place or thing they have then heard of (`EntryMet`). Both are there today. A meaning that is only prose in the lore has to be made a fact first, which the drafting step may propose |
| world | a closed road open again, a district freed | the fact this ending leaves (`sets`, which a quest already has), and what in the world reads it |
| story | the party is remembered | nothing; it is said, and marked as only said |

**The rule: every promise is one real, checked outcome.** A quest that frees a district needn't also invent a trinket for it.
But a world change counts only when something answers to it: a price, an offer, a door, a road, a place's look, a person or
another quest reads the fact. A fact that nothing reads is "story".

- A reward may belong to **one ending**, as several of Hollowmere's do ("depending on the choice").
- **Drafting.** Quests are drafted by code from the lore today, with no model asked (`_quests` in
  `genesis/worlds/play_section_generation.py`), and that stays. It gives a kind only where the words leave no doubt: a sum of
  money, or the id of one of the world's things. **For the rest a model is asked**, in one new step that gets the quest, its
  endings, the lines of prose and the lists of ids it may name, and answers with a kind for each line. The step runs after
  the draft in a Forge run, and by one press on the world's page. Its answer is a proposal, shown to the author before it is
  kept.
- **Code checks it:** the ids exist, sums are within the level's budget, an item has a name, a type and one use, and a
  world change or a right has its reader.
- **Before publication** (`genesis/worlds/play_section_checks.py`): every line of prose has a kind, and every quest gives
  at least one thing that is not only "story". A promise with no kind is a fault that the world's page names, with one
  press to have it drafted (Q-1136: it blocks publication).
- **Paid once.** A quest pays for one ending, one time. The payment and the mark that it was paid are written by the same
  turn, under the quest, the step and which of its ways was taken (a way has no id, and is known by its place in the list, as
  the turn knows it today), and the reducer refuses a second. A campaign keeps the revision of the world it began on, so the
  places don't move under it. A turn sent twice, a reload, or an ending reached again pays nothing more; undoing the turn
  takes both back together.
- **The hero is told** in the reward's own words, and what was received is named.
- **Hollowmere itself:** its eight quests get their kinds, reviewed by the owner, and it is published again as version 2 in
  the catalogue. Campaigns under way keep the revision they began on (Q-1137).

**Tests.** Each kind paid once, read from the campaign afterwards and not from the text; the same turn sent twice; the ending
undone and reached again; an ending's reward only for that ending; a world with none of this reads as today; the checks
refuse a missing id, an unkinded line and a world change that nothing reads. One real-model run drafts the kinds for a new
world, and a person reads them.

**Built 2026-12-31.** The kinds are `genesis/worlds/play_sections_rewards.py`, what pays them `rules/quest/promises.py`, the
checks `promise_checks.py`, the drafting `reward_drafting.py` (code first in `reward_kinds.py`, then a model), and the page's
button "Draft what the rewards are". The three shipped worlds have their kinds, which wait for the owner's reading. What is
as it wasn't written above:

- **Experience is a kind too:** the shipped worlds promise it by name. Like a story, it doesn't count as something real.
- **A sum its author wrote out in words isn't held to the level's budget.** A sum a model gives is.
- **What holds is proposed, and the rest is named.** A model is sent back twice with what is wrong. Three failures used to
  throw the whole quest's draft away for one line.
- **Only publishing from the world's page is refused for a promise with no kind.** Launching, repairing and forging a world
  are not: a world already played would stop starting. A forged world drafts its own kinds after its old stories.
- **The page's form for Consequences lost things:** any change in it dropped an offer's reason and its days, and turned an
  effect on a pressure into an empty one on a place. Both are mended.
- **The real-model run was of the drafting step on Hollowmere's eight quests,** not of a whole Forge run. Of its lines one
  has no kind, and several things came out as only said: [hollowmere-v2-rewards.md](../hollowmere-v2-rewards.md) lists them
  for the owner. A whole Forge run is owed.

## 6. Large worlds

**Today.** Drawing one place that was left for later (`materialize_deferred_location` in
`genesis/worlds/progressive_materialization.py`) publishes a whole new world revision, though only the topology, the
blueprint list and the provenance change. Of Hollowmere's revision (19.6 MB as compact JSON) the canon is 18.2 MB, and the
topology a few kilobytes. Beside each revision goes a **release** of up to 5.6 MB, 3.6 MB of it a word index: the playthrough's
database holds twelve identical copies for Hollowmere. A hero who sees forty new places adds about a gigabyte of the same
text.

**First, a step of its own: why `certification` grows.** This part of a release differs every time and has gone from 14 KB to
1.8 MB. Parts can't help with something that is never the same twice, and on its own it breaks the aim below. Find out what
it keeps adding and whether anything reads it, and stop the growth. Storage isn't called done before that, however much
the parts save.

**Then: a revision and its release are kept in parts, each stored once.** Scenario snapshots stay whole: the largest is under
3 KB.

- A new table holds parts by the hash of their content. A revision's row keeps the small head and the hashes of its parts:
  the canon's large sections one by one, the entity manifest, the adventure seeds, and a release's indexes one by one.
- Drawing a place then writes the head and the parts that changed. The canon's parts are shared by every revision that has
  the same ones.
- **One function reads a document and one writes it**, in the repository layer. `publish_world_revision` takes a whole document and
  `get_world_revision` returns one, identical, in JSONB key order, with the same content hash. Campaigns' documents already work
  this way (`foundation/persistence/document_parts.py`). Its ordering code is reused, not copied.
- **`RpgWorldScenarioRepository` is not the only one that touches these rows today,** so the others are moved to the two functions
  first, as a step of its own that changes nothing else:

| What it does today | Where |
|--------------------|-------|
| reads whole documents | `foundation/persistence/rpg_world_library_repository.py`; `world_bundle_export.py`, `progressive_materialization.py`, `starter_bubble_service.py`, `progressive_materialization_job_planning.py` (all in `genesis/worlds`) |
| writes them | `world_bundle_import.py` |
| looks inside one in SQL | `progressive_materialization.py` and `starter_bubble_service.py`, by the provenance; `world_sharing.py`, by `certification.launch_ready` |

  What is looked for in SQL stays in the head as plain JSON: the provenance of a drawn place, and `launch_ready`. A test refuses any
  other file that names the document column of these two tables, so a new reader cannot find half a document. The five files
  that only count or delete rows need no change.
- **Migration 0254** adds the tables and lets a row be in parts. Rows already there are read as they are. A separate,
  repeatable command moves them over in small batches after a backup, with a check that every document reads back
  the same.
- **A workspace's parts are its own.** The key is the workspace and the hash together, and the new tables get the same
  row-level security as the others (migration 0106). Two workspaces with the same world store it twice: sharing it would
  let one learn what the other has.
- **The database itself knows what is in use.** A second new table links each revision and release to its parts, with a foreign key.
  So a part in use cannot be deleted, whatever the code does, and a link goes with its revision.
- **One lock for a workspace's parts.** Today's lock is on one world, and parts are shared between worlds, so it can't
  protect them. It is a lock of PostgreSQL's own by name (an advisory lock, keyed by the workspace and held until the
  transaction ends), which can be taken shared or alone, as the order of turns already does
  (`session/persistence/turn_order.py`). Whoever writes a revision or release (publishing, importing a file, the move) first
  takes the workspace's lock, shared; the sweep takes it alone. The world's own lock comes second, always in that order. So a
  part found already there cannot go before it is linked. The sweep works in small batches, so nobody waits long for it.
- **Moving old rows cannot lose an edit.** Published revisions never change, and drafts live in tables the command doesn't
  touch. Each row is moved in a transaction of its own, under those locks, only if its hash is still the one
  read, and is read back before the whole copy is dropped. Stopped halfway, it goes on from where it was.
- **A part is removed only when nothing links to it**, by a sweep run outside play, never within a turn. It goes through the
  workspaces one at a time, each as that workspace, since the row-level security lets nobody see them all.

**Two smaller savings**, each to be checked first:

- 6.5 MB of the canon is `generation_provenance` and 3.7 MB is `indexes`. If nothing reads the first in play, play stops
  loading it. If the second can be worked out from the rest, it need not be stored.
- Of the shared file's 84 MB of JSON, 18.9 MB is the drafting history of the world's topics. An export leaves it out by
  default (Q-1138).

**Done when** drawing one place in Hollowmere writes under 1 MB, revision and release together, and the fortieth no more than the
first; reading a revision is no slower
than today; a bundle exported before imports after; every revision and release of a copy of the live database reads back
identical, by each of the readers in the table; a second workspace can read none of the first one's parts; and publishing one world
while another with the same parts is deleted, an import, the move and the sweep run beside it loses nothing.

**Built 2026-12-31.** *Certification* didn't grow from one release to the next. A release compiled from a generation run kept
every audit's findings twice, and each release made from it copied them; `genesis/worlds/release_certification.py` keeps
what is read, and Hollowmere's went from 1.8 MB to 148 KB. The one reader and writer is
`foundation/persistence/world_documents.py`, the parts `world_document_parts.py`, the tables migration 0254, the retention
policy 0255 (the platform's migrations own that table), the move `genesis/worlds/store_worlds_in_parts.py`. What differs from
the text above:

- A row keeps the number of its parts, and the link table names them: the hashes aren't written twice.
- The sweep takes a workspace's lock only if it is free, and otherwise leaves that workspace for its next run. It never waits
  while holding something, so the order of the locks can't matter to it.
- The canon's `indexes` are the same text as the release's, so in parts they are stored once anyway. They aren't worked out anew.
- `generation_provenance` is left out when a revision is read for play, and stays in the stored document.

Measured with Hollowmere: its 24.4 MB are 27 parts. Drawing its one deferred place wrote 83 KB, revision and release together.
With 41 more places added for the test, the first wrote 93 KB and the fortieth 121 KB, because the list of drawn places
is itself a part and grows by about 0.7 KB with each. So the fortieth writes **more** than the first, against the aim above,
and far under 1 MB. Reading the revision took 180 to 186 ms in parts and 185 to 190 ms whole, and 115 ms for play. **Owed:** the
move on a copy of the live database, which couldn't be reached while Docker was stopped.

An export leaves out the topics' drafting history unless **Include the drafting history** is ticked, and a world shared to the
community never carries it. Hollowmere's is 18.2 MB of the file's 84.3 MB of JSON.

## 7. Smaller things

**Who is here.** In a town the People panel lists everyone, 20 to 30 at once (`talk_to` in
`edge/api/payloads/player_view.py`, `RpgWorldPeople.tsx`).

- The server puts them in order: companions and kin; those with something for the hero (a quest, a debt, a word to pass);
  those last spoken to; those who sell or serve; those the hero knows; the rest. Within each, by name and then by id, so
  the order never flickers.
- The panel shows the first eight, then "and 17 more", which opens the rest with a box to filter by name or trade. The box
  looks through everyone present, not only those shown. Someone with something for the hero is never behind it: when more than
  eight have something, the list is that much longer. Companions have a place of their own on the screen already and take none
  of the eight.
- The scene's text names at most five, in the same order, and counts the others ("a dozen more at the benches"). Anyone can
  still be spoken to by name. The five is a limit, not a wish: the narrator is handed only those names and the count, and the
  narration gate counts the scenes that name more. Someone the player just asked for or spoke to is one of the five.

**The price of a room.** At the Lamplit Rest a week costs 1 gold 8 silver, as much as a house for a month.
`room_rent` (`rules/economy/property.py`) takes the higher of three days' wage and three nights at the cheapest lodging
there. A house is 20 days' wage a month, whatever the inns ask. So where nights are dear against wages, a room overtakes a
house.

- A week in a room costs at most a quarter of a house's month there, or one night where a single night costs more than
  that (Q-1139). As a formula: `min(today's weekly price, max(one night, a house's monthly rent / 4))`. It is the house's
  *rent* there, never its price to buy.
- Where one night costs more than a day's wage, the world's page says so before publication: that is the real fault in
  Hollowmere's prices, and its version 2 puts it right. Until then a week there costs one night, by the formula: today's prices
  leave nothing between. A campaign under way keeps its world's prices, so this is all it gets.

**Two sentences.** "The Marrow Guild has sat on day twenty-two of its treasury", and the wordless person who "says" their
thanks. Both are put right, with a test.

**Built 2026-12-30.** The order is `rules/here_order.py`, one for the panel, the scene and what the narrator is handed. Where the
text above leaves something open:

- Among "the rest", people the world's author wrote come before townsfolk the game made.
- The panel says somebody's trade when they serve here, when the hero knows them, or when the game made them. A world's own
  word for a stranger may give a secret away ("the hidden heir"), so it is left out.
- The People menu of the composer and the Here card fold as the panel does. Whoever the hero is talking to is never folded away.
- The narration gate counts the scenes that name more than five of the people here (`crowded_scenes`).
- The council now "meets on day 22 to decide what to do about its treasury".
- Hesk's thanks are the world's own text, so his "says" is put right in Hollowmere's version 2. What Omnix does is say so before
  a world is published: a quest text in which somebody who does not speak says something is a note on the world's page
  (`genesis/worlds/telling_notes.py`), beside the one about a bed dearer than a day's wage. Neither refuses anything.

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
- **There is no new action:** `hand`, `take_back` and `grow` are there already, each a turn as now. One small thing is
  stored: the note made when a companion parts from the hero (below), with its own document version.
- **Web.** One `RpgPersonTabs` row serves both panels. The companion's views are files of their own, since
  `RpgLoadoutTabs.tsx` stays the hero's. The row is a proper tab list with the arrow keys, and scrolls sideways on a narrow
  screen.
- **The party card** keeps its short lines. The companion's name on it opens their Character tab.
- **A companion who is waiting somewhere or held** keeps their tab, with no buttons, and it shows **only what the hero can know**:
  - what doesn't change while they are away: their calling, their level and picks when they parted;
  - **as they were last seen**, marked so ("When you last saw her, two days ago"): health and conditions in words, and what
    they wore and carried of yours. This is a note made when the two part, not today's row read again: when the hero leaves
    the place where they wait, or they are carried off from beside the hero. One taken from somewhere else (`by_fact` in
    `rules/intrigue/captives_taken.py`) keeps the earlier note, since the hero saw nothing. It isn't made when they are told
    to wait, since the hero may stay, or come back and heal them. One who leaves the party needs none: they have no tab;
  - where they are only as far as the hero knows, and for everything else "You don't know how she is now." A campaign from
    before the note says that alone.

  What the hero doesn't know is left out by the server. Today the player's view takes out only where a carried-off companion
  is (`_without_unknown_places`), so their present health is still sent: that is closed too. Back beside the hero, or met
  again, the tab shows everything.

  One thing is still told of a companion who waits elsewhere: that they have fallen gravely ill, or died
  ([disease and medicine](disease-and-medicine.md), 3, Q-747). That was decided so that nobody is lost without a word.
- **In a fight** the tabs can be read, and offer only what a fight allows.

**Tests.** The sheet's damage, armour and chance to hit equal what a fight then uses, for each calling, with and without gear
and picks; an item's numbers at the companion's level, not the hero's; lent against their own; a secret thing they own is
absent from what the server sends, not only from the screen; a companion held and hurt since, whose tab and whose data from
the server still say how they were last seen; one waiting, one unconscious; a parting from before the note; one told to wait,
healed there an hour later and then left; one waiting in another town and taken there by a quest's fact; no companions. On
the web: moving between names and panels, handing over and taking back from the tab, a companion leaving while their tab is
open, the keyboard, and a narrow screen. Then a look in the browser with a party of three.

**Built 2026-12-29** (document version 86). The sheet is `rules/combat/member_sheet.py`, the note `foundation/state/parting.py`,
and what of them may be sent `edge/api/payloads/party_view.py`. Three small choices the text above leaves open:

- **Defence** stands beside armour, since a fight uses it too.
- A thing of the same name as another in the pack is offered once, the one the hand-over would take. Something they
  have one of already isn't offered.
- Their numbers cost about 2.5 ms a companion with sixty weapons and mail in the pack, so the view makes them each time.

Looked at in a real browser with a party of three, 1,500 and 390 pixels wide: one waiting, one unconscious, one with something
lent and a long name. Two things were put right from it: the names wrapped instead of scrolling, and health last seen read as
one bare word.

## 9. First-time help

**What the player experiences.** In a first campaign a small card above the box says one thing at a time, when it is useful:
that anything can be typed, when the first person is near; where the Pack is, when the first thing is picked up; what the
numbers mean, at the first roll; what a fight allows, at the first fight; that a turn can be undone, after the first bad
one. Each is one or two sentences, with **Got it** and **No more tips**. Anyone who wants the whole of it opens **How to
play**.

**Today.** The title screen and Quick start get a player into a story, and nothing helps them after that. A good guide
exists ([player-guide.md](../../../web/src/features/rpg/help/player-guide.md), about 1,700 words), but nothing in the app links to it.

**Change**

- **How to play** is on the title screen and in the play screen's header. It opens the guide inside the app, from one source,
  so the page and the file cannot drift apart. It works offline and in the desktop app. The source moves under `web`, since
  the web image is built from that folder alone and never sees `docs`; the documentation's two links to it point there.
- **The tips** are at most eight, a fixed list on the web side: each has its moment, read from the turn just told, and its
  words. No model call, no turn, nothing written to the campaign. Which were seen is kept in the browser, for all
  campaigns, and **Show tips again** is in the settings.
- They never cover the story or take the cursor, never come two in one turn, and never while the storyteller is still
  telling.
- **When several moments fall in one turn,** the tip about what the player must act on now comes first: the fight, then the bad
  turn that can be undone, the roll, the Pack, and last that anything can be typed. The others are not lost. Each waits its
  turn, one for each turn told, and is shown if it still fits; a tip about fights waits for the next fight. A tip counts as
  seen only when it was on the screen.
- Someone who already has a campaign has seen the game, so tips start off for them (Q-1144).
- The guide itself is read through once and brought up to date with what was built since. Sections 2, 3, 4 and 8 are built
  after this one and change what it says, so each brings the guide up to date in the same change.

**Tests.** Each tip at its moment, once; a first turn with a person, a find, a roll and a fight in it: the fight's tip, then
the others one a turn; a reload while two are waiting; closed for good; none with a campaign already there; the guide opening
from both places; the keyboard and a screen reader; a narrow screen.

## 10. Small repairs

Both done on 2026-12-29.

- **The failing test.** `src/tests/rpg/test_rpg_entry_points_inventory.py` failed because nine routes from the music work were
  missing from [RPG_ENTRY_POINTS.md](../../architecture/RPG_ENTRY_POINTS.md). Each was read and listed: five change a world's
  music and four a campaign's songs, and none changes a campaign, so all nine are exempt. The checks before the last push did
  not run this test, so it joins the list run before every push that touches a route.
- **Outdated notes in [current-state.md](../current-state.md).** The playthrough suite's row now gives its whole run (429
  passed, on the final code, in six parts beside each other), and the note on long journeys gives the times measured for 0a. The
  page's opening date was still 2026-11-01, and is put right with this draft.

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
- the playthrough suite, whole, on the finished code;
- one new world forged by a real model with today's prompts (begun with four worlds, paused by the owner 2026-12-31 for the
  tokens it uses; the faults it showed are put right);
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
| all | the focused tests named above, ruff, the architecture lint, the file-length check, the system map, `rules-coverage.md`; the player guide, where the change alters what it says |
| 0, 2, 3, 4 | the playthrough suite, the published-world golden with its diff explained, the balance and economy simulations |
| 1 | the whole intent set (1,200 lines) and the latency gate, on Haiku at low effort; missed, misread and refused actions reported beside false ones |
| 0b | the turn overhead rehearsal and the latency gate |
| 2, 3, 7 | the narration gate: new kinds of outcome are told; no more than five people named (7) |
| 1, 2, 3, 6, 8 | PostgreSQL tests on a scratch database; the upgrades (1, 2, 3 and 8, each its own document version in the order they are built) and the migration (6) on a copy of the live one |
| 5 | one real Forge run, and the owner's reading |
| 2, 3, 4, 7, 8, 9 | the web tests and build; the generated API types; a look at the panels in the browser, wide and narrow |

New settings, mechanics and changes get their rows in [settings.md](settings.md), `rules-coverage.md` and the mechanic
owners' test.

## Questions for the owner

All decided on 2026-12-29, as recommended.

| Q | Question | Recommendation |
|---|----------|----------------|
| Q-1131 | A line with three acts: do all in one turn, or the first and offer the rest? | The first, and offer the rest in order. Each act keeps its own roll and its own chance to go wrong. |
| Q-1132 | How many days may pass in one line? | Up to 7; up to 30 with an "until" (a hearing, a birth, or until something happens). |
| Q-1133 | Does a hero with a trade earn while days pass? | Not at first. A wage without work would beat playing; look again once the economy gate has run. |
| Q-1134 | Do the two options also take their defaults in campaigns already begun? | Yes, with a line in the release notes, and the first meal bought is told once in the campaign, with where to switch it off. Coin owed within the week is never touched. |
| Q-1135 | In town, buy a meal first or empty the pack first? | Buy a plain meal first and keep the rations for the road; the pack when there is no coin. |
| Q-1136 | Does a promise with no kind of reward block publishing a world? | Yes, with one press to have it drafted. A real change in the world counts as a reward. |
| Q-1137 | Publish Hollowmere again once its rewards and prices are right? | Yes, as version 2, after the owner has read the eight quests. |
| Q-1138 | Leave a world's drafting history out of the file that is shared? | Yes by default, with a choice to include it for someone who will go on writing the world. |
| Q-1139 | How should a week in a room compare with a month in a house? | At most a quarter of it. |
| Q-1140 | Should a companion's better blow wait for a weapon the player gives them? | No: they grow by themselves, and a good weapon still beats it. |
| Q-1141 | Should days be allowed to pass at an inn, or only at home? | At an inn too, paid by the night. |
| Q-1142 | How often does a companion pick after level 9? | Every third level: 12, 15, 18, 21, 24 and 27. Ten picks in all, against four today. |
| Q-1143 | Does a companion's tab list everything they own? | No: what they wear, what you lent, and their spare weapons, armour and trinkets. Anything private stays out until they tell you, and of one who is away only what you last saw. |
| Q-1144 | Do first-time tips also show for someone who already has campaigns? | No: they start off, and can be turned on in the settings. |
| Q-1145 | Is buying food and drink by yourself on by default too? | Yes. A hero in town would otherwise eat their rations and then go hungry beside a stall, which is the chore this removes. What must be paid within the week is kept back. |
| Q-1146 | Should buying by yourself also stock the pack before a journey? | Not at first: how much to carry is a real choice, and the game already says when supplies are short. |
| Q-1147 | Should a boss take as long with companions as alone? | **Decided by the owner 2026-12-29, as recommended:** 8 to 12 rounds alone, 6 to 10 with one or two companions, 5 to 8 with three. "Though it depends on level, items, powers/skills, tactics": the ranges are for a middling party, and 4e says how the rest is measured. |
| Q-1148 | When something nobody could foresee happens while days pass, do they stop at the end of that day, or in that very hour? | At the end of the day, first. The world works these things out once a day; doing it every hour would make each day many times slower, and change ordinary turns too. What is known beforehand still stops them on time. |
| Q-1149 | Is the 10% aim for every action after which nothing changed, or only for those the game misread? | Only the misread ones. About half of today's misses were read rightly and refused for a good reason (no coin, no bed), and refusing is then right. They are counted beside it, and each must tell the player why. |
| Q-1150 | Should the hungriest eat first also when both options are off? It is one of three small changes there (3). | Yes, always. It is a fairer sharing of what there is, spends nothing, and two orders would be harder to understand than one. |
| Q-1151 | When only stolen or forbidden food is left, should the hero and companions eat it by themselves rather than starve? (A good dish isn't meant: it is eaten last, as today.) | No. The game says so once and offers it as one press. Breaking a creed or eating what was stolen stays the player's choice. |
| Q-1152 | While days pass, do they stop when a companion warns that they may leave, or only when they have left? | At the warning, while something can still be done about it. |
| Q-1153 | While days pass, does a night at home bring the children closer every day, as it does when the player types each night? | No: once in seven days, as a quiet day with a partner. Otherwise a month in one line would raise a child as well as a month of play. They never grow distant while the hero is at home. |
| Q-1154 | When a rent or a debt falls due while days pass, should it be paid by itself? | Ask once before the days begin: pay them as they fall due, or stop the day before. Otherwise a hero with a full purse could lose their room or be sent collectors without having had a say. After a stop, asking for the days that are left lets it go by, once the game has said what that costs. |
| Q-1155 | Can a camp in the wild be attacked while days pass, as on any night typed today? | Yes, at the same chance, and the days stop there with the fight. Otherwise a month in dangerous country would be safer in one line than night by night. At a home or an inn it can't happen, as today. |
| Q-1171 | What does a hero of small means eat by themselves in a town? (Raised while building, 2026-12-29.) | The provisions stall's coarse ration. A plain meal gives 13 points for 6 to 20 copper, so a day on them costs up to 80, where a day's work pays about 10: a hero who left eating to the game starved within four days in two of the three worlds. The ration gives 31 points for 4 to 6 copper, and is what a day's work always buys (Q-1079). Measured with it: ten days of plain work, at both price levels, in all three worlds, leave the hero fed and with more coin than before. |
