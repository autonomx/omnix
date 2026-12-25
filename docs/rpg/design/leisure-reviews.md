# Reviews of Leisure

What each review of [leisure.md](leisure.md) found and what was done about it. The plan alone says what is to be built.
Section numbers are the plan's, as the draft that was read had them.

## First draft, 2026-12-23

**Outside design review, handed over by the owner (2026-12-23).** Verdict: a good, small design whose rules for coin,
scoring, contests and cheating have to be exact before anybody builds it. Each point was checked in the code before the
plan was changed.

| Review point | Second draft |
|---|---|
| 1A. The day's limit doesn't say what it counts, for whom, or where; the opponent's own money is mixed up with it | Taken: net winnings, by market and by day. The opponent's purse is a separate limit, and play for nothing always goes on (sections 2.3 and 3; Q-1065) |
| 1B. Scoring isn't defined: how dice add up, what a tie does, how rounds count, how good the opponent is | Taken: the dice are added, a tie returns the stakes, a game in rounds goes to the first to win two, and a table says how good a person is at which game. The lead is capped at 3 (sections 2.1 and 2.2) |
| 1C. A contest has no timetable and no rule for who enters, or for a hero who comes late | Taken: hours, a deadline, four or eight entrants, a certain place for a hero who enters in time, a seeded draw; a late hero can still watch (section 2.6; Q-1068) |
| 1D. Cheating: what success gives, who is deceived, and which crime it is | Taken: an explicit choice, success wins outright, only where there is something to steal, never in a contest (section 2.5; Q-1067). It is recorded as a `pickpocket` with its own cause, so no new kind of crime is needed |
| 1E. One change does too many things, and a contest could be settled twice | Taken: the state is split by purpose. A contest has an id from its settlement and day which is never dropped, and one `ContestResolved` (section 3) |
| 2. Let a winner give back what the loser lost; use the memory people already have | Taken: `StakeReturned`, chosen by the player, with a small and capped effect on regard, not counted as a gift as well (section 2.7) |
| 3. The setting's name says too little | Taken: **Coin wagers**, on by default (section 2.8; Q-1042) |
| 3. The day's limit should be half a day's work | Taken (Q-1043) |
| 3. Cheating shouldn't be switched off by the setting, but must have something to gain | Taken in part, since the two pull apart. With Coin wagers off nothing can be won, so cheating isn't offered (sections 2.5 and 2.8) |
| 3. Q-1044, Q-1045 and Q-1046 | Agreed, and they stand |
| 4. A contest's money must add up, with entrants who can pay and no stake lowered in silence | Taken: transfers balance and happen together. The part of a pot above the hero's limit goes to the second. Other entrants' fees never leave their households' account, so nothing is written for them (section 2.6) |
| 4. Watching takes time, companions are there, too few entrants, and what a contest does for a name | Taken: the hours pass, companions are present, a contest with too few is called off, and word of it travels only by the news and memory that exist (section 2.6) |
| 5. More tests, a balance run among them | Taken: seventeen scenarios, the last a run of 60 days in `scripts/rpg_economy_sim.py` (section 8) |
| 5. A test of the highest stakes in a gaming house | **Not taken.** There is no gaming house in the first version (section 10) |
| 6. What to keep | Kept |
| 7. The same four steps with clearer borders | Taken (section 7) |

Found while checking, beyond the review:

- **The stakes were far too high.** What an hour's work pays was measured in Aurelia, Vesper-9, a forged world and the
  starter: 0.8 to 2.4 copper, where a meal costs 6. A stake of two meals was five hours' work or more, and a contest's
  fee of one to three meals two and a half hours' or more. Stakes are now up to two hours' pay (1 to 4 copper), the
  limit is four hours' (3 to 10) and a fee half an hour's (1).
- **The best player would have earned a worker's pay or more**, with sittings of half an hour. A sitting is now an hour.
  By exact calculation the highest lead wins .676, ties .054 and loses .27, a gain of .41 of the stake. A contest is
  worth 0.7 to 1.2 copper to the best player, less than an hour's work in each world.
- `property.day_wage` leaves out the cap that real paid work has, so `livelihood.hourly_k` is the measure.
- A companion without an account of their own would have staked their home town's household money wherever they were.
  They play for nothing.
- `belief/days.festival` passes on only a festival's name and whether people work, so `contest` has to be passed on too.
- People have no attributes in the engine, which is why the opponent's side is a table.
- A contest in a game of pure chance is a lottery. Contests are for skill and strength.
- A contest the hero neither enters nor watches isn't worked out at all.

Not checked: World Forge's prompts, the export and import of bundles, and the web components. The second draft hasn't
been reviewed.

## Second draft, 2026-12-23

**Claude review, round 1 (2026-12-24).** Verdict: not satisfied, for three major points. It read the code and ran
nothing.

| Review point | Third draft |
|---|---|
| A1-1, major. A cheat recorded as `pickpocket` "with the game as its cause": the act has no cause, and the opponent would remember being robbed | Taken: a kind of its own, `cheat`, with a row in each table crime's kinds are listed in, and a table of what is recorded in each case (section 2.5). How heavy it is: Q-1075 |
| A1-2, major. Giving the stake back rested on nothing in the state | Taken: `last_win`, valid while the clock still reads the minute the sitting ended; which market, day and purse are put right (sections 2.7 and 3, scenario 8) |
| A1-3, major. Where work pays badly the second got as much as the winner, or more | Taken: a quarter of the pot to the second, always less than the winner; what is over stays with the households (section 2.6, scenario 11) |
| A1-4, minor. A second reader, `belief/world._annual`, drops what it doesn't know; two festivals on one day | Taken (section 6) |
| A1-5, minor. `weapon_skill` falls back on the best skill with any weapon | Taken: only a skill whose words name the game's weapon (section 2.2, scenario 18) |
| A1-6, minor. Who is free and fit, and nobody goes to a fair | Taken: the draw's rule, and a hold at the fair (section 2.6, scenario 12); when somebody isn't at work and where people gather (section 2.4) |
| A1-7, minor. What stops for noon, and that a stop comes up to ten minutes early | Taken: waits, sleep and time away; the window opens at ten to twelve; work and journeys don't stop (section 2.6, Q-1068, scenario 13) |
| A1-8, minor. The cheat's difficulty, and many tries a day | Taken: a pocket's difficulty without darkness; one try a day with each opponent (section 2.5) |
| A1-9, minor. Children | Taken: for nothing only, and not in contests (sections 2.3 and 2.6) |
| A1-10, minor. A win watched by five would be told two days away | Taken: released at weight 1, with a deed of its own (section 2.6, scenario 19) |
| A1-11, minor. The most in a day is the limit twice and the fee | Taken (section 2.6) |
| A1-12, minor. The prize's change, a full pack, which limit a refusal names, the version | Taken (sections 2.3, 2.6, 3, 6) |

Found while checking, beyond the review:

- Time that passes while the player is away asks only the undertakings when to stop, not the hearing, so an entered
  contest needs its own place there.
- A good cheat can earn as much an hour as work or more, by the reviewer's calculation. The plan said a game never
  beats work. It now says so of honest play, and the rest is a question for the owner (Q-1076).

It didn't measure wages again, and didn't check the tactics branch, World Forge's prompts, the bundles, the web
components, or other readers of coin the hero gains.

## Third draft, 2026-12-24

**Claude review, round 2 (2026-12-24).** Verdict: satisfied, with eight minor points. The points of round 1 are closed.
It read the code and ran nothing.

| Review point | Fourth draft |
|---|---|
| A2-1, minor. Ten real minutes away move the clock, so a save loaded later doesn't keep the choice to give a stake back | Taken: said plainly (section 2.7, scenario 8) |
| A2-2, minor. From noon to half past, time away could pass the window of a contest the hero entered | Taken: it moves the clock by nothing while the window is open (section 2.6, scenario 13) |
| A2-3, minor. Time away stops up to nineteen minutes early, not ten | Taken: the window opens at twenty to twelve (sections 2.6 and 5, scenario 13) |
| A2-4, minor. `steal._committed` can't be used for a cheat | Taken: the rule writes the act itself, through `marks.marked` and `steal.react` (section 2.5) |
| A2-5, minor. An onlooker of a failed try would remember a cheat done | Taken: two events, each with its importance (section 2.5, scenario 10) |
| A2-6, minor. Night halves the others' chance to notice, indoors too | Taken: the scene is given without cover (section 2.5, scenario 10) |
| A2-7, minor. When the hold at the fair ends, and who the witnesses are after the result | Taken (section 2.6) |
| A2-8, minor. A fifth limit on the stake, and how long a voided sitting takes | Taken: the account's coin; ten minutes (sections 2.3 and 2.5) |

Found while checking, beyond the review:

- The coin won by cheating has to stand in the act's `taken`, or the law couldn't make the hero pay it back.
- The draw may not ask where people are: the hold at the fair is part of that answer, and would ask the draw again.

It didn't check the tests, wages, the tactics branch, World Forge's prompts, the intent and narration prompts, the web
beyond the return after an absence, or the reducer of `ActCommitted`.

## Fourth draft, 2026-12-24

**Claude review, round 3 (2026-12-24).** Verdict: satisfied, with six minor points. The points of both earlier rounds
are closed. It read the code and ran nothing.

| Review point | Fifth draft |
|---|---|
| A3-1, minor. An act dated from the start of an hour's sitting: past midnight, hush money is asked for and overdue in one turn | Taken: the act happens when the sitting ends or breaks off (section 2.5, scenario 10) |
| A3-2, minor. The hold at the fair needs the minute the contest ended | Taken: in the record and in `ContestResolved` (sections 2.6 and 3, scenario 12) |
| A3-3, minor. When exactly time away stands still | Taken: only for an entered contest with neither a result nor a cancellation (section 2.6, scenario 12) |
| A3-4, minor. Which functions the draw may ask | Taken: named (section 2.6) |
| A3-5, minor. Who opens the arrest, and what the law takes | Taken: `_crime_reaction`; no coin is handed back, the fine's value part goes to the opponent's household, and a win given back still owes it (section 2.5) |
| A3-6, minor. The intent evaluation has a list of its own | Taken (section 8, the gates) |

Its two pieces of advice: Q-1075 in the lighter form, and yes to Q-1076. The changes are its own suggestions, so there
was no further round.

It didn't check the numbers a calling gives on the fight-tactics branch, the wages again, World Forge, the intent and
narration prompts, or the web beyond the return after an absence. It said that step 1 needs that branch merged. It
doesn't: `calling_numbers` is on `main` too (`rules/combat/fighters.py`).

## The build, 2026-12-24

**Claude review of the build, round 1.** Verdict: not satisfied, with one major point and four smaller ones. It read the
diff from `main` and ran the leisure tests.

| Review point | What was done |
|---|---|
| B1-1, major. An open games menu isn't read again after a turn, so its next card is refused as stale | Fixed: the menu is among what the workspace reads again after every turn |
| B1-2. A fair's place that shuts after the hero entered keeps the fee, and time still stops for the contest | Fixed: it is called off, and the fee is given back for the asking (section 2.6, `contest.shut`) |
| B1-3. A loss told after a tie passes the narrator's check | Fixed: "nobody wins" is no longer read as a loss |
| B1-4. A cheat taken back and tried again rolls anew | Fixed: its rolls are the day's, as the throws are |
| B1-5. Somebody who brought nothing is asked again at the next sitting | Fixed: an empty purse is settled for the day too |

Two things it noted and didn't hold against the build: somebody who plays no more with the hero refuses them in any
disguise as well, and a hero in custody or out of town still has time held for a contest they entered. The plan settles
neither.

**Round 2.** Verdict: satisfied, with no major point. Four minor ones and one of wording; four are fixed and one is left as it is.

| Review point | What was done |
|---|---|
| B2-1. "You take the dice" and "you take the bet" were read as a win, so true prose of a lost game was refused | Fixed: only the prize, the pot and the stakes are taken by a winner, and "you nearly win" is no win |
| B2-2. The narrator was still told that a contest is on after its place had shut | Fixed: it is told as called off |
| B2-3. Small talk still promised it | Fixed |
| B2-4. A forfeited fee came back if the place shut later that day | Left. The hour a place shut isn't written down, and the other way a hero who comes back at one would lose the fee for a contest that was never held. It gives back a fee, no more |
| B2-5. "I enter the a hand of crowns" | Fixed |
