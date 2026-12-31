# Reviews of After Hollowmere: what comes next

What each review of [after-hollowmere-plan.md](after-hollowmere-plan.md) found and what was done about it. The plan alone
says what is to be built. Section numbers are the plan's, as the draft that was read had them. The owner asked for a Claude
agent alone, so no Codex review was run. The owner's own two reviews, of the first and second drafts, came before these.

## Third draft, 2026-12-29

**Claude agent review, round 1 (2026-12-29).** Verdict: not satisfied. One blocking point, nine major, nine minor. It read the
code and ran nothing. Every point was checked in the code and holds.

| Review point | Fourth draft |
|---|---|
| R1-1, blocking. Days can't stop where the plan says: the hero's part of a turn is folded whole before the world moves, `move_on` looks at the law, undertakings, illness and word once a day, and stopping early replays the turn | Taken (2): a loop of its own, one stretch at a time, the hero, then the world, then the reasons to stop. What is known beforehand stops to the minute, all else at the end of its day (Q-1148). What a week begun in the afternoon equals is said |
| R1-2, major. The 24% counts lines read rightly and refused by a rule, so better reading can't reach 10% | Taken (1b): missed, misread and refused are three figures, and the aim is on the misread (Q-1149). Scenes that can't give what their label expects are put right |
| R1-3, major. The game asks in three ways and only one has choices to store | Taken (1a): a table of the three, what is stored of each, questions with no choices, and that a yes is never kept |
| R1-4, major. Other files read and write revision documents directly | Taken (6): they are listed and moved to one read and one write function first; what SQL looks for stays in the head; a test refuses new ones |
| R1-5, major. The publishing lock is one world's, and parts are shared across worlds | Taken (6): a link table with a foreign key, and a lock for the workspace's parts. The day's grace is dropped |
| R1-6, major. By rounding, three quarters would warn of the hardy too | Taken (4b): three fifths. The suggested two thirds would still warn of the hardy at level 3 |
| R1-7, major. One choice is given to all waiting picks | Taken (4d): each pick is chosen by itself, counting those before it, with a fixed order when the leanings are used up |
| R1-8, major. Told-once marks are promised with nowhere to live, and the table says nothing is stored | Taken (3): a table of the marks, where each lives and when it clears, a document version, and the top table and gates put right |
| R1-9, major. Nothing marks a gift or alcohol; stolen and forbidden food are not told apart today | Taken (3, rule 5): gifts and alcohol are dropped; stolen goods and a creed's or culture's taboos are named by what marks them |
| R1-10, major. Who eats first changes with Eat off, against "exactly as today" | Taken (3): said in the table and the tests, and asked as Q-1150 |
| R1-11, minor. 70% off still leaves a day over 1 s | Taken (0a): a second saving is planned, found by profiling again |
| R1-12, minor. The askers take only the campaign, and a fold writes in place | Taken (0a): kept by `TurnWorld`, dropped in `fold`, handed on as an optional argument |
| R1-13, minor. Payments fall on the world's week, not seven days on | Taken (3, rule 7): whichever is longer |
| R1-14, minor. Free water, further users, `buy`'s other effects, and eating as a chosen act | Taken (3): four users named, a bought drink said to be rare, what remains of `buy`, and the mark of need |
| R1-15, minor. In Hollowmere the week in a room comes to one night | Taken (7): said |
| R1-16, minor. Companions would fill the eight places | Taken (7): they take none, and the list grows when more than eight have something for the hero |
| R1-17, minor. The wrong file for drafting, and a waiver isn't a right by itself | Taken (5): the file, the one step that asks a model, and a right as a fact and the effect that reads it |
| R1-18, minor. The web image never sees `docs` | Taken (9): the guide's source moves under `web` |
| R1-19, minor. Where `expected_within` is, how false acts are bounded, where a third act waits, the gates' upgrade row | Taken (2, 1b, Gates) |

Found while checking, beyond the review:

- The owner settled Q-1147 the same day, and added that a fight's length depends on level, gear, powers, skills and tactics.
  Section 4e now gives its ranges for a middling party, a spread around it, and outer limits.
- The browser keeps an offer for one turn only, so the second and third acts of a line needed a place in the campaign (1b).
- Most rolls are seeded by the turn's number, so every day of one long turn would roll alike. Each stretch is seeded by the
  minute it begins (2).

It didn't check what makes `certification` grow, how an import locks beyond its inserts, whether dishes carry marks for effects
and taint, Q-564's text, how the title screen knows of a campaign, or the figures taken from other documents.

## Fourth draft, 2026-12-29

**Claude agent review, round 2 (2026-12-29).** Verdict: not satisfied. One blocking point, three major, six minor. It closed all
of round 1's. It read the code and ran nothing. Every point was checked in the code and holds.

| Review point | Fifth draft |
|---|---|
| R2-1, blocking. The loop of days leaves out all that a turn does after `move_on`: debts, quests, companions, love, family, the story, what is told of an illness. Lived once at the end, a week would lose most of it | Taken (2): the turn from the hero's body to the last of these is one shared part, lived in every stretch by the days and once by an ordinary turn. A table says what is done once |
| R2-2, major. How the hero sleeps while days pass isn't said, nor what a forced sleep or a setback does | Taken (2): midnight to eight is slept, eight hours being one whole night; a tired hero sleeps on; a setback ends the days at once |
| R2-3, major. Affection once a week and "doesn't stop them again" need something stored | Taken (2): two marks and a document version; the top table and the gates say so |
| R2-4, major. With Eat off more changes than who eats first | Taken (3): the three differences are listed and tested; what happens when only such food is left is said, and asked as Q-1151 |
| R2-5, minor. An upgrade that adds nothing can't tell an old campaign | Taken (3): it writes that the notice is owed |
| R2-6, minor. The world's rolls already go by the day and hour | Taken (2): they stay as they are. This corrects what round 1's record says of the world's part |
| R2-7, minor. A staple has no stock | Taken (3, rule 4) |
| R2-8, minor. "As they were told" needs what was told | Taken (1a): stored with the choice |
| R2-9, minor. An open question and waiting acts at once; how acts are cleared; their changes | Taken (1a, 1b): the question goes first; four causes code can see; the changes are named |
| R2-10, minor. How progress reaches the browser, the gate sentence of section 4, how the workspace's lock is taken | Taken (2, 4, 6) |

Found while checking, beyond the review:

- Ids are made from the campaign's revision, which rises only when a turn is saved, so two memories, leads or requests of one
  turn's days could share an id. Each stretch has a stamp, the minute it begins, for ids and rolls alike (2).
- What a model writes arrives after a save, so no new chapter or layer comes within the days (2).
- What led to what needs the campaign as it was when the stretch began. A copy of a 10 MB document took 0.15 to 0.2 s, so only what
  three steps compare is kept (2).
- `expected_within` knows nothing of a meeting the hero has set between two people. That is new work in `peace.py` (2).
- The mark of need matters to fasts only; a taboo looks at what was eaten, whoever chose it (3, rule 5).
- Whether the days stop at a companion's warning is the owner's to say (Q-1152).

It ran no test, model or database. It read sections 5, 7, 8 and 9 again without tracing them, and didn't check the measured figures,
Q-564's text, how a tainted dish is marked, the browser's waiting times, how an import locks beyond its inserts, or why
`certification` grows.

## Fifth draft, 2026-12-29

**Claude agent review, round 3 (2026-12-29).** Verdict: not satisfied. Four major points, three minor; none blocking. It closed
nine of round 2's ten, and carried R2-4 on as R3-3. It read the code and ran nothing. Every point was checked in the code
and holds.

| Review point | Sixth draft |
|---|---|
| R3-1, major. The minute can't take the revision's place: rules read the revision out of ids and store it as a number, and unlike a revision a minute goes back when a turn is undone | Taken (2): an id keeps the revision and gets the minute added at its end; the minute alone seeds rolls; stored numbers stay as they are; `move_on` is handed the stamp; a test undoes the days and passes them again. This corrects what round 2's record says of the stamp |
| R3-2, major. Far more than three steps read the campaign as the turn found it, and the facts pass is made once, so a fact true on the second day would change people again on each later one | Taken (2): a fresh facts pass and a picture of its own for each stretch, with every reader named; a whole copy at first, its cost counted in the half minute. This corrects round 2's record too |
| R3-3, major. With Eat off more would still change: the road's mark of 60, companions' of 50 and 25, free water, a good dish left uneaten, feeding before sleep | Taken (3): today's marks stay with Eat off, and companions' always; everyone eats before lying down, not asleep; a good dish is a last resort, as today, and no longer on the list of what is never eaten |
| R3-4, major. `night` doesn't say a rest was taken, and home, guises, sustained abilities and companions go by that | Taken (2): each whole night says so, and what follows is listed. A child's closeness from it is held to once in seven days (Q-1153) |
| R3-5, minor. The shared part is three pieces, not two | Taken (2) |
| R3-6, minor. A quest's way has no id, a road asks for a carried permit and not a fact, and "knowledge" names nothing that is there | Taken (5): paid under the quest, the step and the way's place; a way through is an item with a permit; knowledge is a fact learned. A piece of the world heard of is there as well (`EntryMet`), which the review didn't name |
| R3-7, minor. A hero already tired at two in the afternoon; what "eight stretches asked for one by one" are | Taken (2): they lie down at once; each of the eight is asked for by its end |

Found while checking, beyond the review:

- A rest is also the answer to an open choice between two companions: unanswered, the one who asked leaves. So the first night of
  the days would settle it. The game says so beforehand, and one opened during the days stops them (2).
- Nothing marks food as tainted, so the plan no longer promises to leave it (3, rule 5).
- With Eat off a hero who passes a week in a town would have drunk only from the waterskin beside a free well. Days passed are new,
  so they drink where water is free (2, 3).
- Once in seven days is five times in thirty, not four (2, tests).

It didn't check how the turn's number is used for trespass and hiding while days pass (the sixth draft doesn't let them begin in
hiding or where the hero has no leave to be), whether the lines of people's talk clash with those of an undone turn (now part of the
list made before the loop is built), how often good food is carried, why `certification` grows, Q-564's text, or the measured
figures. It ran no test, model or database.

## Sixth draft, 2026-12-29

**Claude agent review, round 4 (2026-12-29).** Verdict: not satisfied. Four major points, five minor; none blocking. All seven of
round 3's are closed. It read the code, walked three cases through the plan's rules, and ran nothing. Every point was checked in
the code and holds.

| Review point | Seventh draft |
|---|---|
| R4-1, major. A rent and a debt are never paid by the day's own rules, only by the player's act, so a hero with a full purse loses the room or gets collectors, and nothing stops the days | Taken (2): both are named beforehand, and the game asks once whether to pay them as they fall due or stop the day before (Q-1154). The days also stop when the place is no longer one the hero may stay in |
| R4-2, major. A camp is checked for food and never for water; one skin lasts about a day and a half | Taken (2): drink is looked at as food is, before the days begin and each day, for everyone who eats from the pack. The skin is filled where water is free; nobody forages by themselves |
| R4-3, major. Nothing says whether a camp can be come upon at night | Taken (2): yes, by today's rule and chance; the stretch ends there with the fight open (Q-1155) |
| R4-4, major. `deed_of` reads a memory's subject only when it has three parts, so with the minute added no companion would judge a deed | Taken (2): it learns the fourth part, and the list made before the loop names every function that reads an id or a subject back |
| R4-5, minor. Ids are cut to 200, the minute must fit; `_lead_quest_id` keeps the revision alone; some seeds use the revision | Taken (2), all three |
| R4-6, minor. A companion warned earlier can leave during the days | Taken (2): that stops them too |
| R4-7, minor. A night cut short by need or an appointment keeps `RestTaken` today | Taken (2): as today, and not when the camp is come upon |
| R4-8, minor. The gates leave out 7, and the web work of 2 and 3 | Taken (gates) |
| R4-9, minor. The guide is brought up to date before 2, 3, 4 and 8 change what it says | Taken (9, gates): each brings it up to date itself |

Found while checking, beyond the review:

- A stretch that ends at midnight leaves the clock on the new day, and a debt due that day is at once told as unpaid and costs the
  lender's regard. So what is paid by itself is paid on the last day before (2).
- All readers that split an id were searched. `deed_of` is the only one found that breaks. Many take what follows the last colon,
  so there the minute is joined without a colon (2).

It didn't check the measured figures, why `certification` grows, brokers' and undertakings' stored numbers in depth, how the browser
behaves in a long turn, section 8's note against every way a companion can part, the wording by which a line is read as days
passing, or sections 0, 1, 4 and 5 again.

## Seventh draft, 2026-12-29

**Claude agent review, round 5 (2026-12-29).** Verdict: **satisfied.** No blocking or major point; seven minor ones. All nine of
round 4's are closed. It read the code, walked nine cases through the plan's rules, and ran nothing. Every point was checked in the
code and holds.

| Review point | Eighth draft |
|---|---|
| R5-1, minor. `_repay` doesn't refuse when there is too little coin: it takes the whole purse | Taken (2): a debt is paid only when the purse covers all of it |
| R5-2, minor. Nothing looks for a reason to stop before the first day | Taken (2): the same look is taken first, and then no time passes. Food, drink or coin for a first day is asked everywhere, not only in a camp |
| R5-3, minor. No way to let a rent or a debt go by | Taken (2, Q-1154): asking for the days that are left does so, once the game has said what it costs |
| R5-4, minor. Paying may be offered for a rent that can't be paid from here | Taken (2): each is tried first |
| R5-5, minor. The reckoning of a day's thirst leaves out heat and illness | Taken (2) |
| R5-6, minor. Two companions and one skin would be refused, not stopped | Taken (2, tests): both cases |
| R5-7, minor. The note of a companion who waits would be out of date if made with the order | Taken (8): it is made when the hero leaves, or they are carried off |

It didn't check the half minute and the cost of the copies, which are estimates; each rule that takes the revision or the turn's
number, a list the plan makes before the loop; or the web side of 8 and 9.

## Eighth draft, 2026-12-29

**Claude agent review, round 6 (2026-12-29).** Verdict: **satisfied.** No blocking or major point; three new minor ones. All seven
of round 5's are closed. It read the changed parts against the code, walked eleven cases through the plan's rules, and ran nothing.
Every point was checked in the code and holds.

| Review point | Ninth draft |
|---|---|
| R6-1, minor. Coin counts as food for the first day even where nothing may be bought | Taken (2): only where buying is on, a seller is here and the coin isn't kept back |
| R6-2, minor. It isn't said which reasons the first look reads, or whether a payment it stopped for can then be let go by | Taken (2): what falls due today, and food and drink. The payment is marked though no time passed, so asking again lets it go by. Want of food or drink can't be passed over |
| R6-3, minor. A companion taken while waiting elsewhere would be noted as last seen in a state the hero never saw | Taken (8): the note is made only when they are taken from beside the hero |

The review ends here. The agent was satisfied twice with nothing blocking or major open, and the ninth draft takes its own three
suggestions and changes nothing else. It hasn't read that wording. Codex wasn't run: the owner asked for the agent.

What nobody checked: the estimates of time and size, each rule that takes the revision or the turn's number, the web side of 8 and
9, and how a line is read as days passing.

# Reviews of the build

What the reviews of the code that builds the plan found, on the branch `after-hollowmere`. Two Claude agents read it, one sections
0 to 3 and one 4 to 9. Numbers are the reviewers' own.

## Round 1, 2026-12-31

Verdict of both: not satisfied. Each finding was reproduced or traced in the code before it was fixed, and all eight hold.

| Review point | What was done |
|---|---|
| A1. A promise that ran out before the first midnight was missed when the days began, and "Stop the day before" was offered for a day that had no day before it | The first look reads such promises too, unless the player let them go. The card is offered only when a day comes before one of them |
| A2. The bed taken by day for the next night wasn't reckoned with, so the days began and the coin for food was gone by the evening | The look before each day counts that bed, and nothing begins that the coin can't feed. The question says how long what is carried and can be bought will last |
| A3. A plain "no" answered a question from turns before | "No" answers only the question of the turn before; "never mind" always lets it be |
| B1. An older version of the game would read a world stored in parts as a whole one with its parts missing | The head says `stored_in_parts`, which the older version refuses. The release and upgrade notes say so |
| B2. What a companion away from the hero went through was told as it happened | Growth, picks, needs, wounds and conditions of a member away change without a line, a report or a fact for the narrator |
| B3. The tip on undoing was shown before anything had gone wrong | It waits for the moment it is about |
| B4. A marked way's reward kinds were sent with the story | They are left out with the rest of the marked way |
| B5. The Pack didn't say why nothing could change hands | It gives the reason: a fight, or a companion who was told to wait here |

Found while checking, beyond the review:

- A bed let to the hero but refused at the door was slept in without being paid for. It is slept rough now, and the reason is told.
- A sleep by day used no bed though the hero had one.
- A world without topics, published again with a draft from before quests were a section, lost what answers its forged rewards and was
  refused. They are kept.

## Round 2, 2026-12-31

The agent that read sections 4 to 9: **satisfied**, with four minor points. The one that read 0 to 3: not satisfied, for one major
point. Both found every finding of round 1 closed.

| Review point | What was done |
|---|---|
| A4, major. A debt that is to be paid was taken off the coin for food twice, so that the days stopped though the coin was there | Taken: it is taken off once. The debt still counts against the price of the evening's bed |
| A5, minor. A second night already paid for was charged again in the question before the days | Taken: each paid night is followed through, and only the nights after them cost coin |
| A6, minor. With both a payment and a promise inside the days, the player presses one card more than needed | **Not taken.** Both are things the player may want to stop for, and the card says which |
| B6, minor. The warning about an unpaid wage told of a grave illness the hero couldn't know of | Taken: only of a companion who is with the hero |
| B7, minor. The narrator was told how a companion who waits elsewhere looks | Taken: only of those who are with the hero |
| B8, minor. The upgrade notes said that every read of an older version refuses a world in parts | Taken: some may show it as empty |
| B9, minor. This record said "waits elsewhere" where the Pack says "waits here" | Taken |

Found while playing, beyond the review:

- "I look at Iven's wares" showed another seller's when the model aimed at that one. The seller who is named is shown.
- **A world brought in by a bundle couldn't be repaired or published again** when its reviewer had accepted a concentration of its
  references: the bundle carries the run without its reviews, and the check held it against the world. Hollowmere is such a world. A
  world that came published isn't refused for what was passed where it was made, and an export carries what was accepted.

What they didn't check: the days with a real model, the move of a live library into parts, and the web in a browser.

## Round 3, 2026-12-31

**Both agents are satisfied**, with three minor points. They found every finding of round 2 closed.

| Review point | What was done |
|---|---|
| A7, minor. "I examine Bran's stolen goods" and "I look for whoever stole Bran's goods" were told as Bran's wares | Taken: a line about what was stolen, lost or ruined, or that looks for something, isn't a look at wares |
| A8, minor. A test of the days wrote two settings where nothing reads them | Taken: the line is gone. Both are on by default |
| B10, minor. In a world that came published, a topic edited here isn't checked for a concentration of its references | **Not taken.** The world has no review here in which its owner could accept what was passed where it was made, so correcting a word in such a topic would keep the world from being published again. A reference to nothing, a duplicate and every audit still count |
| B11, minor. What a reviewer had accepted of a topic was held good for the text a retry wrote anew | Taken: a topic that is written again is judged again |

Found while playing, beyond the review:

- "I ask her what she pays for it", said to the person the hero was talking with, was asked back. It is said to her.

What they didn't check: a real import, repair and publication in one go, a real model, the browser, and the full suites.

## Round 4, 2026-12-31

One agent read everything committed since round 3. **Not satisfied**, for one major point.

| Review point | What was done |
|---|---|
| C1, major. In court, a line that speaks of somebody else's guilt, takes a plea back or says "guilty of nothing" was taken for the hero's own plea | Taken: only the hero's own words of their own guilt are a plea, and what is taken back or denied isn't |
| C2, C6, minor. A search for clothes was missed without "the", and a look from afar counted as a search of another place | Taken |
| C3, minor. "Sell one of them" and a stated number were read as the whole stack | Taken: a stated count is kept |
| C4, minor. "A day" without a sum was read as a wage, and work paid "later" as unpaid work | Taken: a wage names a sum, and what is owed or paid later isn't a gift |
| C5, minor. A line could be tied to a quest other than the one it names | Taken: the title must be the quest's own |
| C7, minor. A layout could still close a circle through a reference the engine adds itself | Taken: the engine's own references are laid first. The test failed on the code before |
| C8, minor. A gateway that starts beside another took over the jobs the other was writing, and a job asked to stop was queued again | Taken: a job is taken up again only when the process that held it has ended, and one asked to stop is canceled |

What it didn't check: PostgreSQL, a real model, the browser, the suites, a second layout that also fails, and whether a quest's
rewards line can show what is hidden.

## Round 5, 2026-12-31

The same agent read what round 4 changed. **Not satisfied**, for two major points.

| Review point | What was done |
|---|---|
| 1, major, and 10, minor. The court's plea was a list of words to rule out, so "I ask the court to prove I did it" and "I took it back to its owner" were pleas, and "Guilty, your honour" was none | Taken, the other way round: a plea begins with the admission, and ends there or goes on with why or how sorry the hero is. Anything else is speech |
| 2, major. "All my hides but one" sold every hide | Taken: a number held back is kept, and where some are held back with no number, code leaves the model's count alone |
| 3 and 4, minor. A price before the goods was read as their count; "all but two", "all three" and "two or three" were read wrong | Taken |
| 5, minor. "They pay two silver a day there" hired somebody | Taken: the line must offer the wage, and offer it now |
| 6, minor. "I abandon the Winter Vigil quest" was refused | Taken: the short name will do where the line says quest, or leaves out only the title's article |
| 7, minor. Looks from afar and searches for clothes still missed | Taken |
| 8, minor. A dependency the layout declares could still close a circle with the engine's own fields | Taken: the engine's are laid first, then the declared ones, then the references |
| 9, minor. A canceled job left its attempt open; after a container is made anew, a world waits up to an hour | The attempt is closed. **Not taken:** the wait. The lease is what keeps two gateways off one job, and opening the world's page starts the writing again |

What it didn't check: PostgreSQL, a POSIX system, a real model, the browser, the suites and the lint.

## Round 6, 2026-12-31

The last round. The same agent read the one commit of round 5's fixes and tried about 170 lines on it. **Not satisfied**, for one
major point; the rest of round 5 it found settled. All of it was fixed after the round, with its own lines as tests, and no
reviewer has read those last fixes.

| Review point | What was done |
|---|---|
| Major. A defence after the admission was still a plea: "I took it, but I paid for it", "because my brother gave it to me" | Taken as it advised: "I am guilty" may go on as the hero likes, "I took it" only with need, being sorry or asking mercy |
| 1, minor. "But 2 silver is my lowest price" and "but keep one lamp" held hides back | Taken: the number must be of the goods sold |
| 2, minor. Paying the ferryman, or an inn's price a day, hired somebody, and "and food too" refused a real offer | Taken |
| 3, minor. "A cloak and dagger man" listed clothes; "from the pier" stopped a search | Taken |
| 4, minor. "I plead guilty to all charges" and two others were missed | Taken |

It tried 1,500 random layouts: the 247 without a circle came back unchanged. What it didn't check: PostgreSQL, a real model,
the whole reading of a line by the model, the suites and the lint.
