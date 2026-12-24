# Reviews of Perks and styles

What each review of [the plan](perks-and-styles.md) found and what was done about it. The plan alone says what is to be
built. Section numbers are the plan's.

All four reviews agreed with the recommended answers to Q-1047 to Q-1058. That is advice. The owner hasn't answered
them.

## First draft, 2026-12-23

**Outside review, given to us by the owner.** Verdict: the direction is right, with corrections to make before the plan
is approved. Its claims about the code were checked, and they hold.

| Review point | Second draft |
|---|---|
| A perk could work with a weapon it has nothing to do with | Taken: a stricter test for the weapon (4.1) |
| A check with a perk could be decided twice | Taken: the order of a check (4.2) |
| Reactions, guarding and first blows aren't defined for each perk | Taken (4.2) |
| Any tier-4 ability could be taken for a mastery | Taken: a mastery is written as one, and kept apart from needs (5.2) |
| The limit of 8 abilities is held in several places | Taken: all of them are listed (5.4) |
| Some active abilities in the examples have no rule | Taken: only where a rule already keeps the effect (5.1) |
| The star view would be too full | Taken: one path on the screen at a time (6) |
| `quick_work`: five minutes and not ten | Taken differently. The clock moves in steps of ten minutes, so that saves nothing. It rests on a strong success instead (4.2) |
| `saved_by_craft` needs a better name | Taken differently: `second_chance`, and not `grit`, which is a skill in Vesper-9. It also asks for moderate difficulty |

Found while checking, beyond the review:

- Buying a rank clears the practice bar today, and retraining can leave more than two ranks waiting (3.2).
- A feint that draws a blow has no rule (5.1).
- In a text fight everyone on one side counts as near, which would let `step_between` protect everybody (4.2).

## Second draft, 2026-12-23

**Outside review, given to us by the owner.** Verdict: one more revision before the owner's questions are settled. Its
claims about the code were checked on `main` at `f9c0c9d4a0`, and they hold.

| Review point | Third draft |
|---|---|
| Nothing says what happens to practice past the second waiting rank | Taken: the next bar fills to one short of full and the rest is lost, with a worked example (3.2) |
| After retraining, practice should stop until fewer than two ranks wait | Taken differently: no rank is earned until then, but the bar still fills to one short of full. That is the rule for two waiting ranks already, so retraining needs none of its own (3.2) |
| A repeated success still pays practice in full, so it can be farmed | Taken: a repeat teaches nothing, whatever its result (3.3) |
| Two different requests to one person count as the same try | Taken: what is asked is part of the test, for the disadvantage and for practice alike (3.3) |
| A meaningful change in the situation should make it a new try | Taken in part: only what the check's record holds can count, which is the subject, the target, the place and the treatment. Better tools or evidence help the roll instead (3.3) |
| Half of an odd number isn't defined | Taken: rounded down, at least 1 (3.3) |
| A tier-4 perk costs 3 points and not 2 | Taken (4.1) |
| The record of a changed check should show both results | Taken: the first, the final one and the perk (4.2, 7) |
| `second_chance`: which day, and a check that crosses midnight | Taken: days since the campaign began, and the day the check begins in (4.2) |
| "A natural 1 stays a failure" isn't always true | Taken: it never sets off the perk. On an easy check it can already be a success at a cost (4.2) |
| `try_again`: which repeat has the advantage | Taken: the first. Later ones are plain rolls (4.2) |
| `step_between` must hand on an attack once, for blows, shots and powers alike | Taken: one function settles who takes it, before the roll, and nobody looks again (4.2) |
| `fresh_foe` mixes two facts | Taken: two marks on the foe's row (4.2) |
| `keep_hold` doesn't say that the wound still lands | Taken (4.2) |
| 14 abilities don't leave room for every shape a style may have | Taken: 14 stays, and the first content is two styles of three steps (5.4, 9) |
| The star view must not work out for itself what can be bought | Taken (6) |
| Q-1049 says "one more rank" where the plan says two | Taken (14) |
| Q-1056 is a target for balance and not a rule | Taken (14) |
| The hero could become known for how they play | Taken as a later step, outside this plan (15) |

Found while checking, beyond the review:

- A repeated success pays experience toward a level as well as practice, so that stops too (3.3).
- The attack isn't handed on twice today. It would be with `step_between`: `blows.strike` looks for a guard itself, and
  would find someone who guards the hero (4.2).
- The subject has to be compared and not the ask's number, because a first try may be made before the ask has one (3.3).
- `main` has moved to document version 75, with building and professions in it (7, 16).

## Third draft, 2026-12-23

**Outside review, given to us by the owner.** Verdict: approved with minor revisions. It ran nothing, and couldn't open
this record, which isn't committed. Each point was checked in the code on `main` before it was taken.

| Review point | Fourth draft |
|---|---|
| "Once a point is spent, the next practice completes the bar" isn't true after retraining | Taken: it is once fewer than two ranks wait, with an example that needs two points (3.2, scenario 3) |
| The subject is compared one way only: a try that named nothing, then one that names a subject, counts as new | Taken: nothing named matches anything, on either side, with a table (3.3, scenario 5) |
| The rule about repeats should cover practice and experience for every check, workings too | Taken, and further than asked: see below (3.3) |
| `quick_work` can make repeats free, and then the two hours never run out | Taken: first tries only (4.2, scenario 9) |
| A passive perk could be used by hand or put on the hotbar | Taken for use by hand: refused before anything else is looked at (4.3, scenario 10). **The hotbar refuses one already** (`ability_use.set_hotbar`); the plan now says so and tests it |
| `fresh_foe` must notice every kind of damage | Taken: one function sets the mark wherever a foe loses health (4.2, scenario 19) |
| The halved blow of `step_between` shouldn't turn no damage into 1 | Taken: at least 1 only if there was damage to halve. **Armour isn't how that happens:** a blow that hits always does at least 1 today. A power that only leaves a condition is the case (4.2, scenario 17) |
| World Forge's schema and its limit of eight abilities a path must change together | In the third draft already (5.4) |
| Four more scenarios | Taken, one of them new (10) and the rest inside 5, 9 and 19 (12) |

Found while checking, beyond the review:

- **A perk used by hand would have paid 5 practice each time, for nothing.** It has no cost and no cooldown, and
  `ability_use.not_ready` doesn't look at an ability's kind (4.3).
- A working pays practice twice, by its check and by the use of the ability. A repeat has to stop both (3.3).
- The test of a repeat reads only the last 20 checks. With checks that take no time, that could be too few for two hours
  (4.2).
- The reader isn't shown perks among the abilities to use, so it couldn't have named one to refuse. Code finds the name,
  and only in a line read as using an ability (8).
- A foe already loses health in three places on `main`, and in a fourth on the fight tactics branch (4.2).
- The evidence chest turns a check that takes no time into one that takes ten minutes (4.2).
- The pacing measure is in step 8 of the improvements note, not step 6, and now has three ways of spending points and
  not two (3.1, 11).

## Fourth draft, 2026-12-24

**Outside review, given to us by the owner.** Verdict: a coherent design. It asks for five changes before the plan is
ready to build, and says not to hold up the pacing work for them. It ran nothing, and couldn't open this record. Each
point was checked in the code on `main` before it was taken.

| Review point | Fifth draft |
|---|---|
| A repeated working is paid by two separate paths, and both must be stopped | Taken: the rule was there, and now both places are named, with what a repeat still costs (3.3, scenario 5) |
| "Every check of the last two hours" has no limit | Taken: `quick_work` saves time once at most until the clock moves, which limits the list, and a full list makes every try a repeat (3.3, 4.2, scenario 9) |
| Keep one compact entry for each kind of try | Taken differently: the rows stay whole. Three other rules read them, and the limit above keeps them few (3.3) |
| Measure how many free successes a skilled hero can chain | Taken: a balance run of its own, with a limit (12, 13) |
| The exact comparison of subjects, and `check` must pass the subject on | Taken: written as the rule in code (3.3) |
| Do checks against creatures compare the subject too? | Taken: yes, for the four kinds that speak to somebody. A check aimed at nobody or at a thing ignores it (3.3) |
| `wayside.py` also turns no minutes into ten; check every caller | Taken: both keep the zero, and one test lists every caller (4.2) |
| The stronger `try_again` needs a number, not yes or no | Taken (3.3, 4.2) |
| `second_chance` with the ordinary form on one skill and the stronger on another | Taken as recommended: the count is the hero's, and the check's own skill says how far it goes (4.2, scenario 6) |
| The caller should say whether `second_chance` may act | Taken, and for `quick_work` too, with a table of all callers (4.2) |
| Tests for each wrong shape of a style | Taken (scenario 28) |
| How a style of four fits the tiers | Taken: tiers 1 to 4, opening with an active ability (5.1) |
| The third style in the example could be read as first content | Taken: marked as a later one (5.1) |
| Dropping failed styles must leave nothing behind | Taken (9, scenario 29) |
| Who takes an attack is looked up twice for a power, so it could be handed on twice | Taken in part. The plan already has one function settle it. **It doesn't happen today:** `strike` doesn't look for a guard when the attack is a power. It would once a companion guards a hero who stepped in (4.2) |
| `fresh_foe`: a foe already hurt, and the hero's own power first | Taken: both were in the rules, and now in scenario 19 |
| `answer`: once before the hero's next turn, not once a round | Taken (4.2, scenario 11) |
| `PerkUsed` isn't the only addition to what is stored | Taken: the only lasting one about the hero's growth, and the others are named (7) |
| One `perk` field is too few for a check | Taken: a list, each with what it did, and the narrator is told of all (4.2, 7, 8) |
| Old records without the new fields must read as before | Taken (7, scenario 26) |

Found while checking, beyond the review:

- Many callers set their own time and ignore the check's. There `quick_work` would have been announced and saved nothing
  (4.2).
- The list of recent checks also answers whether a haggle was won today, whether somebody caught the hero lying, and
  whether a doorkeeper believed them. Rows merged for the sake of repeats would have broken those (3.3).
- **A fault of today, apart from this plan:** the first two of those are meant to hold for the day, but are forgotten
  after 20 more checks. It is worth a small fix of its own.
- For a lock or a search, the record's subject can be the quest it was tried for. Compared like a request, it would have
  let one lock teach once for each quest (3.3).
- `second_chance` would have let a hero talk a whole band down once a day after failing at it, so it doesn't act in a
  fight (4.2).

## Fifth draft, 2026-12-24

**Claude agent review, round 1 (2026-12-24), the agent alone: Codex wasn't run.** Verdict: not satisfied, for three
major points. It read the code and ran nothing. Every point was checked in the code, and all eleven hold.

| Review point | Sixth draft |
|---|---|
| R1-1, major. Styles are given to skills whose checks they can't touch: Vesper-9's negotiation covers intimidate and climb, not haggling, and Aurelia's herbcraft covers climbing alone | Taken. 5.3 now chooses by the skill's own checks: persuasion in Aurelia, streetwise in Vesper-9. The six other skills that give only numbers get one perk each, for a check they cover. Q-1052's recommendation, the examples in 1 and 4.2, and 5.1 changed with it |
| R1-2, major. When styles are dropped, a tree with an effect and its stronger form fails the rule against the same effect twice, so the fallback refuses what it should save | Taken. The exception rests on the line of `prerequisites` and not on the style (4.5, 9). Scenarios 28 and 29 |
| R1-3, major. Reading the sky pays practice outside `check`, with a fixed die, so one right reading pays every ten minutes | Taken. It leaves a row of its own kind and pays once for a region and front in two hours. 3.3 has a table of every place that pays practice |
| R1-4, minor. The record doesn't hold what a person was asked: `subject` is empty unless a check makes or meets an ask, and a quest's id may stand there | Taken. A new field, `about`, used for this test alone. Haggling no longer compares subjects (3.3, 7, scenario 5) |
| R1-5, minor. Seven callers drop a check's second line by its position, so a perk's own line would vanish | Taken. What a perk did is said inside the roll's own line (4.2, scenario 7) |
| R1-6, minor. `tree.normalized_tree` drops unknown fields, and a passive with only `keeps` is refused | Taken. Both are in 5.4's table |
| R1-7, minor. How the stronger form is written, and what tier 4 allows, isn't said | Taken. `stronger: true`, with an example and its rules (4.1, 4.5) |
| R1-8, minor. An ability that builds on another needn't ask for its tier's rank | Taken for perks and for every step of a style (4.5) |
| R1-9, minor. A fifth place says that practice is full: the answer to a typed question about skills | Taken (3.2) |
| R1-10, minor. Q-1056 says level 6 or 7, and the improvements note says by level 8 | Taken: by level 8 in both |
| R1-11, minor. The checker doesn't refuse a check perk that can never act | Taken (4.5, scenario 28) |

Found while checking, beyond the review:

- `ability_use.spend`, a fight's turn and an hour of practice are the only other places that pay practice. Each has a
  price of its own, but for the repeated working that the plan already closed.
- The Market Road's deception covers only deceiving, so its styles can use the three check perks but nothing that
  haggles.

**What it didn't check.** It ran no tests, no balance run and no model. It didn't read the fight tactics branch, the web
code, the editor or the installer, nor how a structured provider returns a skill's inner fields.

## Sixth draft, 2026-12-24

**Claude agent review, round 2 (2026-12-24), the agent alone.** Verdict: satisfied, with nothing blocking or major open.
It closed all eleven points of round 1 and raised four minor ones. Each was checked in the code, and all four hold.

| Review point | Seventh draft |
|---|---|
| R2-1, minor. One request can have two names, as a quest's step and as a fact, or as a claim and as a plain lie, and is then paid twice | Taken. Names show two requests only when they are of the same sort. Joining the party stays apart (3.3, scenario 5) |
| R2-2, minor. On the fight tactics branch `shooting.cover` also works out who takes a shot, so the hero would be given the companion's cover | Taken. It is the third place that uses the one function (4.2, scenario 17) |
| R2-3, minor. A failed threat ends the talk for the day, so `try_again` does almost nothing on a skill that covers only threats | Taken. Such a skill gets `second_chance` (5.3), and World Forge's prompt says so (9) |
| R2-4, minor. Two styles hold 4 perks in 6 abilities, so a smaller path fails the limit of half, and dropping the styles doesn't save it | Taken. The prompt gives the sizes: 8 abilities, or 10 with a perk on another skill (9) |

Also taken, from its notes: today's list shows a state it doesn't know as locked, so **closed** has to reach the list in
step 5 and not first in step 7 (11).

It counted what each shipped path would hold with this content, if none of today's abilities serves as a step: from 6 to
14, the most being Vesper-9's memory broker.

**What it didn't check.** It ran nothing. It didn't read the installer or the editor's client for a longer path, or most
of the tree's web view. How often the model reads one request in two ways, the balance, and how long World Forge's
larger answers get need the gates.

## Seventh draft, 2026-12-24

**Claude agent review, round 3 (2026-12-24), the agent alone.** Verdict: satisfied, with nothing blocking or major open.
It closed the four points of round 2 and confirmed both changed rules. It raised three minor ones, each a line or a
table row, and said that none needs another round. All three were checked in the code and hold.

| Review point | Eighth draft |
|---|---|
| R3-1, minor. The play screen has the old rule for a full bar in it as well, and would hide the hour of practice when it is newly allowed | Taken. It is the sixth place (3.2, 11), and the web's tests and build run for steps 2, 3, 5, 6 and 7 (12) |
| R3-2, minor. The generic tree's perks are in no build step, and an old campaign's upgrade would give them to it | Taken: step 5 (11), and the exception in 7 |
| R3-3, minor. Two "sent by" claims for one request can have two names, as a step and as a fact | Taken. They are compared by what they ask for, by the same rule (3.3) |

Also taken, from its notes: the new checks stay out of `playable_errors`, and the shipped worlds are held to them by the
trees' own tests (4.5).

**The review ends here.** No reviewer has read the eighth draft, whose changes are the ones the agent proposed.

**What no reviewer checked:** how often the model reads one request in two ways, the balance, how long World Forge's
larger answers get, and when a structured provider gets the strict schema. These need the gates or a build.

## The build, 2026-12-24

All seven steps, on branch `rpg-perks`. One Claude agent read the finished code against the plan. It ran small unit
tests and its own small scripts, and changed nothing.

**Round 1.** Verdict: not satisfied. All eight findings were taken.

| Review point | What was done |
|---|---|
| F1. A companion who walks past foes was judged by where the walk began, so the hero, or a guard, could take a blow from too far off, or miss one beside them | `walking.goes` reads the ground again before each blow a step draws |
| F2. The whole way to a rank left out its level and the practice still to earn | The growth view gives both |
| F3, F5. A power the weapon carries and a thrown bomb got a first blow's advantage, or used it up | One test decides both the advantage and the mark. The plan's sentence names both cases |
| F4. When a working's roll and its use teach one skill, one of the two lessons was lost | The second is worked out from the first |
| F6. Aurelia's "Eyes on Me" promised a taunt that no rule keeps | It is Ringing Steel, and its words say what it does |
| F7, F8. Small faults in the growth view: a change wasn't read out, and a mastery wasn't called one | Mended |

**Round 2.** Verdict: satisfied, with nothing blocking or major open. It closed the eight points, read the merge with
fight tactics again, and raised two minor points and three nits.

| Review point | What was done |
|---|---|
| R1, minor. The balance run compared one mean for each style, which can hide a gap in fights with companions, and didn't judge the win-rate bands | It judges each level and party size, and flags a style that leaves the bands where a hero without perks is inside them |
| R2, minor. Rounds in an early fight weren't measured, and the numbers weren't written down | A table for level 2 (`early`). The numbers are in the plan's section 13 |
| R3, nit. A perk bought in the middle of a fight took a walk towards a foe for a blow at it | Only blows are read. It can't happen in play today, since growing in a fight is refused |
| R4, nit. A companion passing through the hero's own square didn't count as beside them | They do |
| R5, nit. `press_on` hardly moves the run, and `keep_hold` can't: its hero never holds a working | The script says so |

No reviewer has read the fixes to round 2, or what the World Forge runs led to: clearer words in its prompt and in two of
the checker's messages.

**What it didn't check:** database, playthrough, golden and model gates, the web tests, and the merge's tests, docs and
web files.
