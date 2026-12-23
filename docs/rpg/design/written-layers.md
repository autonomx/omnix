# Written layers: making the deeper questions good enough to turn on

Status: **paused, 2026-12-22, by the owner's decision, once the small fixes under way are done.** Second draft; its
eight questions were decided the same day, all as recommended, and stand for whoever takes it up again. It continues
[deep-quests.md](deep-quests.md), step 3. Built, on branch `rpg-deep-quests`: the secret-matcher fix (section 3) and
step 1's measurement (section 4). **Steps 2 to 7 aren't started.** What comes first instead is
[life-stories.md](life-stories.md), a way for a quest to grow that needs no hidden truth. Functions are named rather
than lines, since the branch is being merged elsewhere.

## In short

A deep quest can have its next question written by a model while the campaign is played. That works mechanically and is
switched off, because in three trials no model wrote questions that were good enough. The main fault is that **the game
would announce an answer the player couldn't have worked out from the clues.**

Step 1 measured the measure itself, on our own hand-written questions as well:

- **The cold reader can be trusted to tell good from bad.** Of all the clue sets that can bring the answer, it solved 46
  of 62 in our own questions and 78 of 174 in the written ones.
- **The fault is now precise: a written question hangs on one clue.** Sets that hold that clue were solved 70 times of
  103, sets without it 8 of 71. Our own questions hang on no single clue.
- **The judge can't be trusted yet.** Our own questions fail its bar too. And through a fault in the trial script it
  never saw what an ending does, so the first draft's case against the endings was wrong.
- **One of our own questions failed completely**: the second of *The Missing Guards*. Its question has since been
  reworded, which helps by half; its answer's parts need rewording too (section 4).

The rest of the plan: write in stages, have a reader who doesn't know the answer test the clues before a draft is taken,
repeat the trial on new quests too, and stop if it fails again. Written layers stay off throughout, and turning them on
stays the owner's decision (Q-843).

## 1. Background

**A layer** is one question of a quest: *Whose shift does Lomax remember?* It has

- an answer, split into two to four **parts** (A to D);
- three to five **clues**, each listing in `shows` which parts it shows, and why;
- two to four **endings**, ways to settle it;
- a **loose end**, the thing that still doesn't add up and leads to the next question.

**When it counts as answered.** Code adds up the `shows` of the clues found. When every part is covered, the question is
answered (`layers.answered`), and on that turn **the game tells the player the whole answer** (`layer_steps.py`). So
nobody gets stuck when a clue is weaker than it claims. The harm is that the detective work is done by the game: the
player is told a conclusion they had no way to reach.

Code can check that a clue *claims* to show part B. It can't check that it does. For written layers nothing in the game
does that properly today.

**Two kinds of clue set** are used below:

- A **set that can bring the answer** covers every part, and one of its clues could have been the last one found: without
  that clue a part was missing. The hero can hold exactly this set at the moment the game says *answered*. Orders of
  finding that end in the same set count once.
- A **smallest set** is one of those with no clue to spare.

**How a layer is written today** (`narration/game_master/layer_call.py`, run as a background job by
`session/jobs/game_master_job.py`):

| Step | What happens |
|---|---|
| Asked for | One question ahead, when the first clue of the deepest question is found |
| Written | One large model call gives everything at once: answer, parts, clues, endings, loose end, new people |
| Checked by code | `written.check`: records, names, limits, two sources for each part, no secrets, endings that change something |
| Checked by a model | One small call: does a new line contradict a record, and do the clues give *a fair reason* for each part? **It is shown the answer.** |
| Refused | The reason goes back to the writer. Three tries, on up to three days; after that the loose end stays cold |
| Used | The draft waits, is read by the same rules again, and once more when its question opens |

## 2. The problem

### What the three trials gave

Each asked for 18 questions: six starting quests, three times each. Sonnet did the cold reading and the judging.

| | Target | Haiku, first | Haiku, sharper prompts | Sonnet, same prompts |
|---|---|---|---|---|
| Accepted by the rules, of 18 (at the first try) | | 3 (0) | 10 (5) | 14 (4) |
| Median time to write one | | 128 s | 172 s | 98 s |
| Smallest clue sets that gave a cold reader the whole answer | every one | 0 of 11 | 7 of 39 | 17 of 57 |
| Questions where every set did | all | 0 of 3 | 0 of 10 | 0 of 14 |
| Changes the meaning of the last answer (1 to 5) | 4 | 2.7 | 2.3 | 3.1 |
| Fair clues | 4 | 3.3 | 2.9 | 3.1 |
| Endings that cost something (**judged blind**, see below) | 4 | 2.0 | 2.0 | 2.2 |
| A shape of its own | 4 | 3.0 | 2.5 | 2.9 |
| Truths spread over the world | 4 | 4.0 | 3.2 | 4.0 |

### The faults, as they stand after step 1

1. **A written question hangs on one clue (the deciding one).** One clue nearly says the answer, usually somebody's own
   confession or a page that spells it out, and the others only hint. The judge names such a clue in all 14 of Sonnet's
   questions, while most of their clue sets can't be solved. Both are true at once. A player who misses that one clue
   and gathers the others is told an answer that didn't follow.
2. **The answer often adds a fact and changes nothing.** Nine of Sonnet's 14 get 3 or less for this. By the judge's scale
   3 is "it adds a reason, and the earlier answer stands as it was". Our own do only a little better, so the score
   can't carry much weight.
3. **They resemble each other.** "A shape of its own" is the one score that clearly separates: 2.8 for written
   questions, 4.1 for ours. In six of the 14 the judge recognises another quest's turn: a debt somebody hides, or a false
   appearance kept up.
4. **Good drafts were refused by mistake.** Fixed, section 3.

**Withdrawn: "endings with a plainly right answer".** The first draft called this the second fault, on scores of 2.0 to
2.2. The trial script gave the judge an empty field where it should have shown what each ending changes. Shown it,
Opus gives the endings of Sonnet's questions 3.7, and those of our own 3.9. Endings still need care, but they aren't
what holds this back.

## 3. Fixed: ordinary words taken for secrets

A draft may not give away what the hero hasn't found in *other* quests, so it is compared with every such line. A
sentence with fewer than four meaningful words matched when all of them occurred, and Juno's clues are full of short
sentences: "Key 7 in." refused any text with the word *key*, "No name on it." any with *name*.

- All 16 refusals of *Bunk Nine* for "a secret of the world's", over the three trials, were this mistake. The one other
  refusal for that reason was right.
- The same comparison cleans what the writer is *given* about people (`record.offered`), so ordinary sentences were
  silently left out. It also cleans small talk between people (`chatter.withheld`), whether written layers are on or not.

**Now** (`rules/secrets.py`, `QuestLine`), for a line of a quest the hero hasn't come to:

| The sentence has | It counts as told when |
|---|---|
| Four meaningful words or more | Most of them are there, as before |
| Two or three, and a name | All of them are there in one sentence, or the sentence is there word for word |
| One to three, and no name | It is there word for word |
| Fewer than three words in all | Not by itself. It is joined to its neighbours until they have four meaningful words |

Everybody's secrets and the world's hidden truths keep the old, stricter rule.

**Checked by replaying:** the 16 wrong refusals no longer happen, and the right one still does. All 93 withheld lines are
caught when repeated whole. Twenty tiny sentences ("Hask.", "It stops.", "Whose child?") now pass when said alone, which
is the price. Tests cover both directions, separately for a draft, for what the writer is given, and for small talk.

## 4. Step 1: what the measure is worth (done)

`scripts/rpg_layer_measure.py`, result in
[rpg-layer-measure-2026-12-22.md](../../measurements/rpg-layer-measure-2026-12-22.md).

**What was read:** our five hand-written questions (three of Juno's, two of *The Missing Guards*) and Sonnet's 14. Every
set that can bring the answer was read by a model that had only those clues, the question and what the hero knew before.
Each reading was marked part by part by two models, which also named the clues it rested on.

- Our own questions: read by Opus and by Sonnet, every set three times, and each clue alone.
- Sonnet's: read by Opus. Smallest sets three times. Larger sets once, and three times where one failed though a smaller
  set inside it passed.
- Opus judged all 19 three times, and Sonnet our five.

A set **passes** when most of its readings had every part, for sure or as a suspicion.

### The cold reader

| Marked by Opus | Our own, read by Opus | Our own, read by Sonnet | Sonnet's 14, read by Opus |
|---|---|---|---|
| Smallest sets that pass | 13 of 17 | 9 of 17 | 19 of 59 |
| … that were whole in all three readings | 8 of 17 | 8 of 17 | 9 of 59 |
| All sets that can bring the answer, that pass | 46 of 62 | 40 of 62 | 78 of 174 |
| Questions where every such set passes | **4 of 5** | **1 of 5** | **0 of 14** |
| Larger sets that fail though a smaller one inside passes | 0 | 0 | 10 |

- **It separates good from bad**, by a wide margin.
- **The smallest sets aren't enough, as the review said.** In our own questions testing them would do. In the written
  ones ten larger sets fail where a smaller one passes: an extra clue leads the reader away.
- **One reading isn't enough to decide.** About a third of the smallest sets changed between readings.
- **Marking is steady.** Two markers agreed on 2,525 of 2,726 parts (93%), and on the whole set in 91% of our own
  readings and 85% of the written ones.
- **Which reader matters.** Sonnet solves clearly fewer of our own sets than Opus does. Nothing here says which of them
  is more like a player.

### Which clue shows what

- Of 45 credits in our own questions (a clue said to show a part), one was never what a reading rested on. Of 105 in the
  written ones, nine never were.
- Leaving out every credit that readings rested on less than half the time, 10 of the 14 written questions still have
  two sources for each part. **Yet none of the 14 passes.** So relabelling can't mend them. What a clue shows depends on
  what is found beside it, and the clues have to be rewritten together.

### *The Missing Guards*, second question

*Why wouldn't they come back to town?* Not one of its 16 sets was solved, by either reader. The clues are clear. The
question is wrong for its answer:

- Readers do answer it: the watch's own order had sent the wagons to where the bandits were (part A).
- Parts B and C say why that order was given, and that Aldric didn't know who was at the mill. Nobody who is asked why
  the guards stayed away thinks to say that.

A player who found the clues would be told two things that don't answer what they were asked.

**Mended (Q-975).** The question is now *Why wouldn't they trust the town, and did the town mean them harm?* Its
sets were read again ([results](../../measurements/rpg-missing-guards-order-2026-12-22.md)):

| | Sets passing, Opus | Sets passing, Sonnet |
|---|---|---|
| The old question | 0 of 16 | 0 of 16 |
| The new question, same parts | 10 | 0 |
| The new question, with parts B and C reworded (on the branch now): the readings it was written from | 15 | 16 |
| **The same, read afresh** | **14** | **11** |

The last row is the fair one. What is still missed is part C, that the town meant no harm.

**What it teaches step 2:** the wording of the parts matters as much as the question. A part has to be one thing, said as
a reader would conclude it. With two facts in one part, or with what somebody *didn't* know, readers who had understood
the story were marked as missing it. Much of what looked like Sonnet reading worse than Opus was this.

### The judge

| Mean, 1 to 5 (target 4) | Our own, by Opus | Our own, by Sonnet | Sonnet's 14, by Opus |
|---|---|---|---|
| Changes the meaning | 3.5 | 3.4 | 3.1 |
| Fair clues | 2.7 | 3.5 | 2.3 |
| Endings that cost something | 3.9 | 3.4 | 3.7 |
| A shape of its own | 4.1 | 3.8 | 2.8 |
| Truths spread over the world | 3.3 | 4.1 | 3.8 |

- **Our own questions miss the target on at least three of the five**, whoever judges. A bar our best work fails can't
  decide anything.
- **"Fair clues" contradicts the cold reader.** It scores low when a clue is plain. Juno's last question gets 2.0 from
  Opus, and Opus solved all of its 16 sets.
- **"Changes the meaning" doesn't fit a quest's first question**, which has no earlier answer to change. That is two of
  our five.
- Scores moved by a point between two askings in about a third of the cases, and never by more.

### What this can't tell

- **Only Claude models could be asked.** The review prefers a reader from another family, and none was set up here.
  Opus also wrote our own questions, which may be why it reads them more easily than Sonnet does.
- Haiku's ten questions weren't read again.
- No person has read the sets cold.

### What follows

| | Outcome |
|---|---|
| Cold reading | Holds. It becomes the gate, over **every** set that can bring the answer |
| The bar for it | "Always, by every reader" is more than our own questions manage. Decided: Q-965 |
| The judge | Can't decide as it is. It is mended before the next trial (Q-973) |
| Our own questions | One needed mending (Q-975): question and parts are done |

**Three things to carry into step 2,** from the owner's review of the six sets and what followed:

- **Say what must be established and what may only be suspected.** A clue set can prove one part of an answer and make
  another likely. Today both count as shown. The writer should mark which is which, and the game shouldn't announce a
  suspicion as a finding.
- **When a reader misses something, check the answer and the clue before blaming the reader.** Both real faults found so
  far were in our wording.
- **A cold reading says whether a mystery is fair, and nothing more.** It can't say whether a story is any good.

## 5. The proposal from here

### Step 2. Write in stages

| Stage | The call | What must hold before the next |
|---|---|---|
| **The truth** | Three different answers. A second call picks one, or none | Below |
| **The clues** | The parts, then exactly four clues, for that answer only | Code's rules on clues, then the cold read (step 3) |
| **The endings** | For that answer and those clues only | Code's rules on endings, then the check on cost (step 4) |

**Each candidate answer names:**

- which earlier fact it casts in a new light, by its id;
- which of the hero's own recorded acts or choices it touches, by its id. Code checks that both exist;
- what is new in it;
- why everything found earlier still holds.

If none is chosen, that try ends and the loose end is kept. The writer isn't made to take the least bad one.

**The question comes last in this stage, and is checked against the parts:** every part must be something a person would
say in reply to it. Each part is one thing, in the words of somebody who has worked it out. *The Missing Guards* shows
why.

The result is put together into **the same single draft as today**. `written.check` reads it whole, and it is read again
when it comes back and when its question opens. No stage gets around a rule. A stage that is refused is written again by
itself, and what was already good is kept.

### Step 3. A cold reader before the draft is taken

1. Code lists every set that can bring the answer.
2. Each set goes to a reader who has **only** the question, those clues and what the hero already knew. The smallest
   sets go first, since a failure there is the cheapest to find.
3. A marker, in a call of its own, says for each part: had for sure, suspected, or not; and which clues it rested on, or
   that this can't be told.
4. When a set misses a part, the writer is told which clues, which part, and what the reader thought instead.
   - Where the marker can say which clue failed, that one is rewritten.
   - **Where it can't, the clues of that set are rewritten together.** Blame isn't guessed.
5. The sets that hold a changed clue are read again.
6. Code takes away credits that no reading rested on. Each part must still have two sources, and these must be two
   *different* pieces: two people repeating the same sentence are one.

The draft is taken when every set has been solved. The reader decides nothing about the game. It can only take credits
away or refuse a draft.

**Kept apart by code, not only by the prompt:** what the reader is sent is built from the question, the found clues and
the earlier answers alone. A test holds that the new answer, its parts, `shows`, the scoring and the writer's reasons
are nowhere in it.

**This also deals with a clue that says everything.** Such a clue can't carry the question any more, since the sets
without it have to be solvable too. One clue may still show the whole answer, as in each of Juno's questions (Q-966). In
a written question a person who can tell everything never tells it freely, only when trusted or for a price.

### Step 4. Endings with a real cost

- Each ending names **who bears the cost, what they lose, which stored change that is, why them, and what the hero gains
  by it.** It is kept for the check and never shown.
- Code checks that the change named is among the ending's effects and falls on that person. "They will feel betrayed"
  with nothing behind it is refused.
- A separate call, without knowing which ending the writer prefers, says whether **one ending is so clearly better that
  the others aren't defensible.** If so they go back once, with that reason. If it says so again, the draft is refused.
- The same act told to different people counts as one ending.

### Step 5. Fewer refusals for small things

| Refusal | In Sonnet's trial | Change |
|---|---|---|
| "a secret of the world's" | 6 | Fixed, section 3 |
| An ending shows a thing "which is no clue with proof" | 5 | List for the endings' call exactly what can be shown |
| A person, place or group it wasn't given | 5 | Say in the prompt that no other name may appear, groups included, and list the allowed ones last |
| "a layer has 3 to 5 clues" | 4 | The clues' own call asks for four and nothing else |

A refusal also says **which field** broke the rule. It never quotes the secret. Code mends only what has one possible
meaning; it doesn't invent or drop content.

### Step 6. Mend the judge

- Show it what each ending does (done).
- Replace "fair clues" by one question the cold read doesn't answer: **is one clue so plain that finding it leaves
  nothing to work out?**
- Leave out "changes the meaning" for a quest's first question.
- Ask three times and take the middle score.
- **Use our own questions as the yardstick**, judged in the same run by the same judge (Q-973).

### Step 7. The trial again

- The same 18 questions, for comparison with section 2.
- **And at least six starting quests nobody has tuned a prompt against**, chosen before step 2 begins and not run until
  the end.
- Writer: the app's default model (Q-835). Reader, marker and judge: a different one, and of another family if there is
  one (Q-967).
- The owner reads a sample of what passes.

**It passes when,** on the old and on the held-back quests separately:

1. every set that can bring the answer passes Q-965's bar, in every question taken;
2. the judge's scores meet Q-973's bar;
3. the giver did it, hid it or gained by it in at most a quarter of the questions.

**The report gives,** for each group: mean, median and lowest of each score, and how many fell under the floor; how many
questions were taken, refused by the rules, refused by the reader, stopped by the limit on calls, and never written; and
calls and time for each.

A quest whose question can't be written ends at its last answer, which is acceptable. A bad question isn't.

**If it fails,** the prompts are revised at most twice. After that the work stops and section 7 applies.

## 6. What it costs, and what can go wrong

**How many sets there are to read,** in the 24 questions Haiku and Sonnet had accepted in the last two trials:

| Clues in the question | Questions | Smallest sets | Sets that can bring the answer |
|---|---|---|---|
| 5 | 15 | 3 to 8 | 14 to 16 |
| 4 | 8 | 3 to 5 | 7 or 8 |
| 3 | 1 | 3 | 3 |

**That is why step 2 asks for exactly four clues.** The number of readings halves, and two sources for each part are
still possible: all eight have them.

| Calls for one question | Four clues | Five clues |
|---|---|---|
| Truths, and picking one | 2 | 2 |
| Clues | 1 | 1 |
| Readers, one for each set, and two markings | 10 | 16 to 18 |
| Endings, and their check | 2 | 2 |
| Today's last check on the whole draft | 1 | 1 |
| **With nothing sent back** | **16** | **22 to 24** |
| Each time one clue is rewritten, with the sets that hold it | about 6 | about 10 |
| Endings sent back | 2 | 2 |

So a limit of 30 allows two rewrites with four clues, and barely one with five. Since none of Sonnet's 14 would pass
today, **rewriting will be the rule**, and some drafts will hit the limit. The trial reports how many. If it is most of
them, the limit or the design is wrong, and that goes back to the owner.

All of it runs in the background, one question ahead, and no turn waits for it. On a paid model it is about five to ten
times the calls of today, for each question, in campaigns that turned it on.

| Risk | What is done about it |
|---|---|
| The question isn't ready when the hero reaches it | The loose end waits, as today. The trial reports the time against how long a layer takes to play |
| The job runs too long: it has one attempt, and each call up to 120 s | Its lease and total time are checked before building. It gets a limit on calls and on time (Q-968) |
| The reader is the same model as the writer and guesses alike | The trial's reader is another model. If the two disagree much, the game's reader isn't good enough (Q-974) |
| One reading's luck lets a bad set through | The game reads each set once, to save calls. The trial reads three times, so luck shows there |
| Clues get so plain that nothing is left to find out | The judge's new question, step 6 |
| Prompts get tuned to six quests | The held-back quests |

**What doesn't change:** the setting is off by default; the model proposes and code decides; one draft, read by the same
rules three times; how a question is asked for, answered and settled; what authors may write; how a campaign is stored.

## 7. Other ways

| Way | Why not first |
|---|---|
| **Only a stronger model** | Sonnet beat Haiku and still had no question where every set worked. The game must also work with the app's default model |
| **Count a question as answered only when a set that a reader solved is found** | The solved sets nearly all need the same one clue. Miss it and the question can't be answered fairly |
| **Don't tell the answer when it is found** | Hides the fault. The player still can't work it out, and now isn't told either |
| **A model drafts, the owner approves, before play** | **The fallback.** Good for main quests, with the same stages and reader as an author's tool. It can't follow what a player did |
| **Leave it off for good** | Always possible. Authored deep quests are complete without it. Quests then end where their author stopped |

Whatever becomes of written layers, **the cold reader is worth keeping as an author's check.** It found a fault in a
shipped quest that four rounds of review had missed.

## 8. Questions for the owner

**All eight were decided as recommended, by the owner, on 2026-12-22.** One thing in Q-965 is still the owner's to do:
read the [six sets](../../measurements/rpg-layer-cold-reading-2026-12-22.md) the readers disagree on. That settles which
reader the bar is measured with.

| Q | Question | Decided | Needed before |
|---|---|---|---|
| Q-965 | What must a question's clue sets pass? | **Every set that can bring the answer is solved in at least two of three readings.** With Opus reading, four of our five pass, and the fifth has a real fault. With Sonnet only one does. The readers disagree on about six sets: read those yourself, without the answers, and use the reader who is more like you | step 2 |
| Q-966 | May a written clue show the whole answer? | Yes, one in a question, never told freely by a person, and only when the sets without it can be solved too | step 2 |
| Q-967 | Must the trial's reader, marker and judge be a different model from the writer? | Yes, and of another family if you set one up | step 7 |
| Q-968 | How much may one question take? | 30 calls on one try, and exactly four clues. Reaching the limit is a failed try, and tries stay as they are, on up to three days | step 2 |
| Q-969 | If the second trial fails too, is the fallback built? | Decide then. It is a different feature, a tool for authors | after step 7 |
| Q-973 | What is the judge's bar, now that our own questions fail "4 or more"? | On each score the mean is no lower than our own questions get in the same run, and no question's middle score is under 3, unless our own fall under it too | step 7 |
| Q-974 | If a player has only one model set up, may it read its own clues? | Yes, in a separate call that never sees the answer, but only if the trial shows that such a reader agrees with the outside one. Otherwise written layers need a second model | step 3 |
| Q-975 | Is the second question of *The Missing Guards* changed now? | Yes, on its own, whatever is decided here. Ask something its whole answer replies to, then read its sets again | nothing waits for it |

Q-976 to Q-1010 are [life stories'](life-stories.md); the next free number is Q-1011. Q-843, whether to turn written
layers on, stays closed until step 7 has passed and the owner has read its results.

## 9. Order of work

1. ~~Section 3's fix, with its tests.~~ Done.
2. ~~Step 1, the measurement.~~ Done.
3. *The Missing Guards*: ~~the question, then parts B and C~~ done, and read afresh.

**Paused here (2026-12-22).** What follows is for when it is taken up again.

4. **Steps 2 and 3** together, then steps 4 to 6.
5. **Step 7**, and the report. Then Q-843, separately.

Where it lands: `narration/game_master/layer_call.py` (the calls), a new module beside it for the cold read, which the
trial then uses too, `rules/quest/written.py` (credits, refusals) and `scripts/rpg_layer_eval.py`. A changed prompt gets
a new version. The rules' coverage row, the system map and `current-state.md` are updated with it.

**Tests without a model,** using scripted replies:

- every set that can bring the answer is read, and none twice;
- a miss with a clear cause sends back that clue, and one without sends back the set's clues together;
- a credit is taken away and never added, and a part left with one source refuses the draft;
- what the reader is sent never holds the answer, the parts, `shows` or the writer's reasons;
- a candidate answer that names a fact or an act that isn't recorded is refused;
- an ending whose named cost isn't among its effects is refused;
- a refusal never quotes a secret;
- reaching the limit on calls ends the try cleanly;
- the finished draft passes the same `written.check` as today's.

## 10. Out of scope

- Turning written layers on.
- Changing the authored quests, apart from Q-975.
- False clues, first sights and people who destroy evidence in written layers, which stay with authors.
- Whether players enjoy a written question. Only play shows that, and the trial can't.
