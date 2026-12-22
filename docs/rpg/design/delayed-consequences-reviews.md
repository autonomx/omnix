# Delayed consequences: the review record

What each review of [delayed-consequences.md](delayed-consequences.md) found and what was done about it. The plan alone
says what is to be built. Section numbers are the plan's, as the draft that was read had them.

## First draft, 2026-12-21

**Forwarded review 1 (2026-12-21)**: keep the architecture and the three steps, with five fixes before building. Its
answers to the questions are advice; the owner has decided none of them.

| Review point | Second draft |
|---|---|
| A. `usual` is thrown away at the signing, because it holds then, and bread stays dear for ever (3) | Taken; a real fault. The value is looked at on the day only |
| B. Rows need an identity: campaign, occurrence, the author's id (3) | Taken. The id is the source's address and the author's `id`, and seeds the day. The campaign is in the seed, not in the id, since the row lives in the campaign's own document |
| B. A daily beat might make its row again and again | It can't: a beat is reached once, and so is a quest's step. The rule for a source that does repeat is written down (Q-881) |
| C. The last write must be tracked; the value alone doesn't show it (3) | The need is taken, **by another way**. The draft compared landings, which had a worse fault: an older deed's landing would have cancelled a newer deed's row. Cancelling waiting rows at each write, as the review proposes, has the same fault. Now each fact keeps the minute of the deed behind it, and the newest deed wins. The review's example comes out as it asks |
| C. Two sources due on one day must not be settled by id | Taken. The same rule settles it |
| D. The chronicle must not tell before the hero knows (3) | Taken, by what the chronicle already does: a thing is stored under its day and hidden until its word is heard. Writing it on hearing would need a second way of recording |
| E. One-time effects must happen on their day, also on a journey (3, Q-868) | Taken. The recommendation is now No. **Added:** pressures too, and how the end of the turn is kept from firing them again |
| Say what a missing `told_at` means | Taken: for things that come to the hero. The release check warns when it is missing for something that happens in a place |
| The hint contradicts "nobody is told ahead" | Taken. What is waiting is never shown; a hint is a line of the scene |
| What can kill on the day, and when is it checked | Taken. Only age, which comes after the landing. Alive means alive as the day begins |
| `finished`, `robbed` and `gave` are loose | Taken, with a table of the change behind each. In the code `finished` is killing someone who yielded, and `robbed` is a theft; the data now says `killed_yielded` and `stole` |
| Two fields called `who` | Taken. The inner one is `needs_alive` |
| Q-873: ties and backlog | Taken: the oldest first, dropped 3 days late |
| Q-875, Q-884: at the limit, fail the player's action visibly and whole | **Not taken.** A player shouldn't be refused a deed because a list is full. Each row can be made once, so the world's author bounds the number: 200 in a world, checked at release |
| New questions Q-877 to Q-884 | Q-877, Q-878, Q-879 and Q-881 are in. The other four repeat Q-869, Q-868, Q-878 and Q-875 |

**Found while checking, beyond the review:**

- The reducer keeps a fact *known* once the hero knew any value of it, so a change told far away would show in the
  journal at once. People's beats have this fault today (Q-885).
- `FactLearned` names no value, so old news would teach the hero the new state of things.
- A row that is dropped must take the later ones of its source with it, or "back to its old price" is told of a price
  that never rose.
- A row whose value holds already must still take the fact over. Otherwise the older deed's `usual` would end a newer
  deed's `dear`.
- Beats lose one-time effects on long journeys too, today (Q-886).

## Second draft, 2026-12-21

**Forwarded review 2 (2026-12-21)**: the design is approved; make a few rules exact, then have it reviewed against the
code by someone independent. It read the text only and not the repository. Its answers to the questions are advice; the
owner has decided none of them.

| Review point | Third draft |
|---|---|
| 2A, Q-887. A write of the value that holds already must count as a newer deed | Taken. In the code a quest's write does count today, but a person's beat leaves such a write out (`advance`). It now makes a `FactClaimed`, which gives the fact a newer number and nothing else |
| 2B. Tell the deed's identity from its rows' | Taken: the source's address and the row's id, both defined. The number is given by the reducer as it commits |
| 2B. Full ids must be unique over every authoring path | Taken, as a check at release over the whole world. The ways of one step share an address today, so they are checked together |
| 2C, Q-888. Say when `unless` stops a row | Taken, as it proposes: only as the day begins |
| 2D. Precedence must not depend on processing order: day, minute, sequence | Taken, and **made simpler**. Commits are serial and a long turn runs its days in order, so one number that only grows says it all. The minute is gone |
| 2E. Say what the 200 rests on | Taken. No source happens twice; one that ever does needs its own limit |
| 3A, Q-889. The cause is the hero's, not the news's | Taken. **Added:** the narrator is told that nobody in the scene says it, and the author's rule for a beat's cause, which may be something the hero never saw |
| 3B. Lines that still read well when heard late | Taken as advice to authors, and the examples changed |
| 3C. One function for what the hero knows | Taken: `known_facts`. It has to be in `foundation/state/`, since the reducer shows the journal |
| 3D, Q-890. The game master's rows need identities and a memory | Taken for step 3. One that landed can't come again already, since its fact holds; only the dropped ones need remembering |
| 3D. How overdue proposals are ordered | Taken: of those due, the lowest number first |
| 3E. What `gave` means | Checked. No sale, payment or theft names who got the item, so it is never one. A quest's hand-over **is** the same change, and is now left out (Q-892) |
| Q-891. Specify days and the day's picture | Taken into section 3. It isn't a question for the owner |
| The added tests | All in, with several beats on one day |

**Found while checking, beyond the review:**

- A silent takeover must not change a fact's `source`. A sleeping story thread reads it to learn who woke it
  (`_waking_source`), and would have credited the wrong quest. The second draft had this fault.
- With an order on every fact, the rule no longer needs "of another source", which would have treated everything the
  game master writes as one deed, since all of it has the source `game_master`.
- A hero who missed two changes and hears only of the first should then know the first. The second draft would have
  left them with what they knew before both.
- A turn writes its own deeds at its end, so a turn that runs past midnight is too late to stop what lands at it. That
  is now said.
- The second draft said that the published-world golden would change only by Q-885 and Q-886. Every fact's row gets a
  number, so it changes by that too.

## Third draft, 2026-12-21

**Forwarded review 3 (2026-12-21)**: a strong draft, with one fault that matters; add its four points and the missing
tests, then have an agent check it against the code. It asks for no wider scope. Its answers to the questions are
advice; the owner has decided none of them.

| Review point | Fourth draft |
|---|---|
| 1, Q-893. Old news with the value that holds again tells the hero it came back | Taken; a real fault, and the third draft's own. Orders are compared. **Made exact:** the word must be as new as the deed that made the value what it is, not as the last deed about the fact. A `FactClaimed` raises the second without changing anything, and a word that is still true would have looked old |
| Q-894. Several beats on one day that change one fact | Taken: beats run one at a time, each with its effects. The code is worse than the review supposes (below) |
| Q-895. Remember the game master's landed facts too | The aim is taken, **the list is not**. A fact is never taken away, and `fold_fact` refuses one that has any value, so it can't be proposed again. What could come again is the same line under a new name, and that is now refused |
| Q-896. Must a later fact have a line? | Taken: required, or the row says `silent` |
| Private developments of the world's people would reach the hero by omission | Taken, and **taken further**: `told_at` is required too, with `"hero"` as the explicit way to say "at once". There is no default left |
| The added tests | All in |
| Send it to an independent agent, with the eye on `FactClaimed`, `known_facts`, `FactLearned` and `daily_beats` | To be done on this draft |

**Found while checking, beyond the review:**

- Two beats on one day about one fact go wrong in the game today. The second write is compared with the picture from
  before both, so a beat that puts a value back is left out, and the fact keeps the first beat's value.
- A rule can't know an order, since the reducer gives it. So the reducer writes what a word tells of a fact, and a
  hearing names its word instead of carrying the value.
- A beat's word lists all the facts the beat sets. A later one has to be left out, or the word would tell of it.
- A silent row on a fact that was told before would leave an old line in the journal for good. The release check warns.

## Fourth draft, 2026-12-21

**Forwarded review 4 (2026-12-21)**: the design is approved, with corrections before building; no redesign and no new
questions. Its answers to the questions are advice; the owner has decided none of them.

| Review point | Fifth draft |
|---|---|
| 1A, Q-879. The landing rules lost the cascade that takes a source's later rows with a dropped one | It was still there, at the end of "Landing", and scenario 3 tested it. **Made exact:** all later rows about that fact go, whatever their day and whatever dropped the first; a row that only claims isn't dropped |
| 1B. A write of the value that holds must mean the same from every writer | Taken; a real gap. A quest's write replaces the row today, with its `source` and line. Now it is a claim whoever makes it, and the reducer keeps the rule. **Added:** two things a claim may still do (below) |
| 2A. Name the word's order and say how it is used | Taken: `order`, `value_order` and `fact_order_at_creation`, copied once when the word is made. The comparison is a list where the first line that fits holds |
| 2B. What a silent row does to a fact the hero knew | Taken. The value changes and the line and cause are emptied; what the hero knew stays as it was |
| 2C. Calendar days or 24 hours | Taken: calendar days, with the 23:59 example. **Added:** which day a deed counts from, since a turn writes its deeds at its end |
| 3. The game master's repeats must be compared in a normal form | Taken: without case, punctuation or extra spaces |
| 4. A beat sees the effects of the one before | Taken, with the day's sequence written out. It sees the whole world, not only the facts |
| The five added tests | All in: scenarios 3, 4, 5, 12 and 24 |
| Send the fourth draft to an independent agent | Done; see the next section |

**Found while checking, beyond the review:**

- A claim can't be wholly without effect. A hero who does a thing whose fact holds unheard must know it afterwards. And
  a fact set silently has no line, so the first claim that brings one must give it, or a later word would teach nothing.
- Several rules read every `FactSet` of a turn as news, so a claim needs its own change and not only a rule in the
  reducer.
- The thread clocks, used waivers and a quest's own ending facts write facts without rows of `sets`. Section 4 left them
  out.
- The release warning about a fact with no line had been out of date since `told` became required. It is now about
  silent rows.

## Fifth draft, 2026-12-21

**An agent's review, against the code (2026-12-21).** It read the fourth draft and then the fifth, so what the fifth had
already mended isn't listed. Its verdicts: step 1 not satisfied, for eight faults it calls small, with the design
holding; step 2 not satisfied, for one; step 3 satisfied with minor points. The faults were checked in the code by
the plan's author before they were taken in, and all nine are real.

| Review point | Sixth draft |
|---|---|
| 1. The picture the effects start from is taken too late: it misses what was folded in at the load, and a refused turn's days | Taken. The picture is from before the folding, both callers hand it on, and the pass at the end is the same whichever way the turn went |
| 2. On a journey the hero already stands where they will arrive, so news of a day on the road is heard days early | Taken; beats have the fault today (Q-886). No place counts as the hero's before `road_until` |
| 3. Far off, the hero hears the line and doesn't learn the fact, so the chronicle shows what the journal doesn't | Taken. A landing's word carries its fact at every distance, and `told_to` is refused on a later row |
| 4. `hear` has two checks, and only one may go | Taken: the one for a fact with no row stays |
| 5. `fact:` levers would pull at the end for what landed on the way, or twice | Taken. Each pass is given the changes since the pass before, and a claim pulls nothing |
| 6. The guard on an author's outcomes doesn't look at people's goals | Taken, with `when`, `sets` and `unless` |
| 7. The turn's report to the page would show rows and landings unheard of | Taken: what is hidden and what is blanked is listed |
| 8. The chronicle has nowhere for a cause, and its texts go to the game master | Taken: a column of its own, kept out of the digest, a kind for a fact, the landing's day and its word's id |
| 9. Someone bound and taken to the law is settled as if let go, so an arrest would be `spared` | Taken, in the shared reading; the word's and the party's readings have the fault today |
| Minor: which flag means the hero did it; claims seen by readers of `FactSet`; who says a claim's line; hearing an old word; `hint` on a beat; rows without `after_days`; what `due` means; an effect with several conditions; the name `known_facts`; what `gave` leaves out; `stole` from a person | All taken |
| Minor: a scenario with a beat that waits on a quest can't be written, since a beat has no such condition | Taken: replaced |
| Minor: the check on the narrator's claims knows nothing of world facts, so it would not catch an early telling | Taken. The plan claimed a guard that isn't there; what protects this is that the prompt never holds it |
| Minor, step 3: waiting rows, facts unmarked in the prompt, an empty cause, who names the row | All taken |

**Found while checking, beyond the review:**

- "No source happens twice" is kept by the reducer for a beat, but not for a quest's step or its end. The state now
  keeps the ids it has made, and the reducer leaves out a second one.

## Sixth draft, 2026-12-21

**The same agent's next review, against the code (2026-12-21).** Its verdicts: step 1 not satisfied, for two faults in
the new text; steps 2 and 3 satisfied once those are mended. Both were checked in the code and are real.

| Review point | Seventh draft |
|---|---|
| 1. A `fact:` lever compared with the facts before the turn would miss a fact that goes there and back on one journey | Taken. Each pass compares with its own starting picture; only the count of events uses the turn's start |
| 2. The news was to be "heard on arrival as any word is", but nothing in the game is heard by arriving | Taken; the plan supposed something that isn't there. The word waits to be asked for, overheard or brought. Whether arriving should tell it is now a question for the owner (Q-897) |
| Minor: a day's pass doesn't see the changes made before the tick; where the first picture is kept; the turn that was refused; splitting `lever_pulls`; the early returns | Taken: what is handed over is written out |
| Minor: steps after the beats may write facts | Taken: one more pass closes the turn-over |
| Minor: a beat brought forward has no day of its own | Taken: the clock's day |
| Minor: no rule completes a quest's step twice, so that scenario can't be played | Taken: the scenario gives the reducer the same row twice |
| Minor: a word nobody tells the hero is dropped after 60 days, and the hero never learns what they caused | Taken: such a word is kept while its fact holds and is unheard |
| Minor, step 2: where a new play section is registered, and its own release checks | Taken |

## Seventh draft, 2026-12-21

**The same agent's last review, against the code (2026-12-21).** Its verdicts: **steps 1, 2 and 3 all satisfied,** with
nothing blocking and four small points for step 1. It read the code and ran nothing. It didn't read the unmerged
branches of deep quests and conduct, which may move some of the functions named, so those names need checking again
when the building starts.

| Review point | Eighth draft |
|---|---|
| Two changes of one fact within one pass: the second would look as if it changed nothing | Taken: the picture is carried forward write by write |
| The line of a pressure that a fact moved could tell of a landing the hero hasn't heard of | Taken: it keeps the same rule as an effect's own line |
| The other steps at the end still need the whole turn's list of changes | Taken; said outright |
| `meaningful` has no facts from before the turn | Taken: the turn hands it the first picture |

## Eighth draft, 2026-12-21

**The fifth forwarded review (2026-12-21).** Its verdict: approve the design, with four corrections and one point made
clearer, and stop adding to it. Each was checked by reading the code; nothing was run.

| Review point | Ninth draft |
|---|---|
| 1. Keeping something out of the prompt doesn't stop the narrator from making it up | Taken; the eighth draft claimed too much. The two faults are now kept apart, and step 1 gets a check on the narrator's own prose, beside the ones for the market and the family (Q-898). It covers prices, closed sellers and whereabouts, and says what it can't catch |
| 2. A landing told to `"hero"` has no word, so its chronicle entry must be shown some other way | Taken: it is marked `witnessed` and has no word id. The review's extra reference to the event isn't needed, since an entry is already told apart by its turn and its place in it |
| 3. "Kept while its fact holds" must go by order, not by value | Taken: `fact_order_at_creation` at or above `value_order`, and not yet known to the hero |
| 4. The game master's dropped rows need a limit | They had one that wasn't written down: at most 45, since rows are dropped only when a day turns over. Now stated and tested |
| `told_at` must have one exact shape | Taken: `"hero"`, or a list of 1 to 6 places; the game master's is a list of one. Nothing is corrected silently |
| The review says people act on what they know, not on what is so | Not something this plan gives. A person's beats and the rules read what is so, as today; only the hero has a view of their own |

Found while checking point 4: the game master's ids would have been kept for ever in the list of ids already made. They
aren't kept now, since an order is never given twice.

## Ninth draft, 2026-12-21

**The sixth forwarded review (2026-12-21).** Its verdict: approve, with two corrections, then a new agent review against
the code. Each point was checked by reading the code; nothing was run.

| Review point | Tenth draft |
|---|---|
| 1. A claim must tell a hero who knows an old value from one who knows the fact as it is | Taken: `known_as_it_is` compares the two `value_order`s, and everything that asks the question uses it |
| 2. What the economy knows of a far market must not bear out the narrator | Taken. The ninth draft also named the wrong function: `facts` in `rules/economy/story.py` covers the whole region and is for the game master, not the narrator. Only the market the hero stands in counts now |
| 3. The turn's order should be one contract, not special cases | Taken: one object holds the picture and the changes, and a table gives every way through a turn |
| Three more tests, and whole-turn tests for time alone and refused actions | Taken: scenarios 30 and 35 to 37, and the list played through whole turns |
| Q-899 and Q-900 for the owner | Answered in the note instead, since both follow from questions already asked |

Found while checking:

- The reason a seller gives for a price comes from the effect, and would have told of a fact the hero hasn't heard.
- A hero who learns a fact by their own claim would have had it in the journal but not in the chronicle, whose entry
  waits for the word.

## Tenth draft, 2026-12-21

**The agent's review of the tenth draft against the code (2026-12-21).** Its verdict: satisfied with steps 2 and 3, not
yet with step 1, for one blocking point, a rewind. It read the code and ran nothing. Each finding was checked in the
code before it was taken in.

| Review point | Eleventh draft |
|---|---|
| 1. **Blocking.** A rewind is a committed turn too. Comparing the pictures over it would fire standing, quests and pressures a second time | Taken: it has a row of its own in the table of turns and runs no pass; scenario 38 |
| 2. The report of a rewind carries the whole earlier game, and so every row that waits | Taken: it goes out without the document |
| 3. The reason for a free offer can't be left out, since an empty one means "not free" | Taken: the default reason stands in; scenario 39 |
| 4. The page shows a group's new standing at once, before the hero has heard why | Taken as an exception, named beside the quest log; the change goes out without its source |
| 5. A claim that counts as hearing the word: which word, and heard how? | Taken: the word goes by its order, its line is empty, and it has a `how` of its own |
| 6. `fold_complication` writes a fact too, and wasn't in the list of writers | Taken |

The agent didn't check the world editor and the web contracts, the details of `world_play_sections.py`, the branches of
disease, deep quests and conduct, or how many good sentences the new check on the narrator would refuse.

## Eleventh draft, 2026-12-21

**The same agent, on the changed passages (2026-12-21).** Its verdict: satisfied with all three steps, nothing blocking.
It followed a rewind through the code: the waiting rows, the facts and their order, and what they moved all come back
together, and an undone midnight turns over again. It read the code and ran nothing.

| Review point | Done in the same draft |
|---|---|
| The claim that counts as hearing the word doesn't say how well the hero knows it | Taken: `band` is `"here"` and `named` is true |
| `RevisionRestored` needs a `document`, so it can't be left out of the report | Taken: it goes out empty |
