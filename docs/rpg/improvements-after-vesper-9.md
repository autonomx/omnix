# What to improve after the Vesper-9 playtest

Status: built, 2026-12-24, on the branch `rpg-after-vesper`, and on `main` since that day (document version 81 as merged,
77 on the branch; intent prompt 67, 62 on the branch, where the typed lines were measured). Each section ends with what was built and
measured. Two agents reviewed the build in five rounds and were both satisfied in the last
([record](improvements-after-vesper-9-reviews.md)). The owner decided its eight questions that day, each as
recommended (Q-1077 to Q-1084, at the end), and asked for all of it to be built. The plan itself had four outside
reviews, and an agent review that ended satisfied in its third round; Codex did not review it. The proposals were
written from `main` at `f9c0c9d4a0` (document version 75, intent prompt 59), before anything was measured for them.

A later playthrough of another world changed some of these rules again:
[improvements-after-hollowmere.md](improvements-after-hollowmere.md) is newer where the two disagree.

The game holds together over long campaigns. What it lacks is ease: being understood, early fights that end in good
time, and a poor hero's first days. This note proposes seven improvements in order.

The evidence is the [playtest report](playtest-vesper-9-2026-12-22.md): six campaigns, about 2,560 turns, played by
Claude with Claude Haiku at low effort as the model, with some hand edits to reach later content. It shows what breaks
and what drags. It can't show whether the game is fun, which the owner's own playtest is for.

## Summary

| # | Improve | What the player meets today | First step | Size (a guess) |
|---|---|---|---|---|
| 1 | Reading typed lines | A line with two acts does one of them, often without saying so | Put three wrong answers right; mark a second act | Medium |
| 2 | Early fights | 5 to 9 rounds where 3 to 5 is the target | Add Vesper-9 to the balance simulation, then tune | Medium |
| 3 | The first days' money | A full day's work pays about 12 credits; a day's food and the only bed cost about 26 | Add a cheap bed and coarse food | Small to medium |
| 4 | Progress that is hard to reach | Skills stop at rank 3; joining Nell's crew stayed out of reach | Measure skills; let good work open a crew's door | Small to medium |
| 5 | The storytelling | Scenery repeats, small things are invented | Tell the storyteller who people are and what it used lately | Medium |
| 6 | Companions | They seem to ignore "guard", and run short of food and water | Say what guarding does; find why they fall behind | Small to medium |
| 7 | Dead ends | The hero can't act against an occupation; a post names no duty or pay | Say what a post is; build the resistance work already designed | Medium |

**Recommendation:** do 1 and 2 first, because every player meets both in the first hour. Start no new systems until they
are done.

## What kind of problem each one is

The three kinds need different work: a missing mechanic is built, a poorly told one needs words, and one that may not
work as designed needs its cause found first.

| Kind | Items |
|---|---|
| **Missing** | Noticing and offering a second act (1). An opening weapon in Vesper-9 (2). Family feeding a hungry hero, a cheap bed and coarse food (3). Joining a crew by work (4). Other people's pronouns (5). An order to hold back (6). Resistance work, described in the politics design (7) |
| **There, but poorly told** | A sleep that can't reach the hour asked for (1). A fight that is going nowhere (2). What guarding does (6). A companion who can't treat the hero (6). A post's duty, and that it pays nothing (7) |
| **There, but may not work as designed** | Saying what was left undone in a fight, and the ten minutes a line costs when nobody understood it (1). The length of early fights (2). Skills past rank 3 (4). Repeated scenery, made-up facts and hours, and an undone turn that the storyteller still sees (5). "Hang back", read as guard (6). Companions falling behind on food and water (6) |

## What every item must meet

1. **Authority doesn't slip.** The model still only proposes, and no measure of wrong changes gets worse.
2. **Nothing fails silently.** When the game doesn't do something the player asked for, it says so.
3. **It is proved against its own "before".** Every item is measured or played before it is changed, and the same
   scenarios again after. For something that doesn't exist yet, the "before" is the scenario played to the point where
   the game can't do it.

| Section | Taken before the change |
|---|---|
| 1. Typed lines | The full intent measurement; the three wrong answers and the lines that cost ten minutes, played as whole turns; the two new sets of lines |
| 2. Early fights | Today's play under the new counting, at 100 and 500 turns, in Vesper-9 and Aurelia, with a fixed set of boss fights; the fight with the starting knife |
| 3. Money | Ten days of a hero who only works: each day's hunger, food eaten, bed and coin. Family help: not available today |
| 4. Progress | Today's order of spending and each of the three ways, played on to level 9 or 2,500 turns, with the figures at 500 kept for comparison. Joining by work: not available today |
| 5. Storytelling | The narration measurement on the gate model; the background details in the 50-turn stay; what the storyteller is shown after an Undo |
| 6. Companions | The fights of its table, on the map; three days of each companion's hunger and thirst, and the food and drink that left the pack for them |
| 7. Dead ends | A weak and a strong garrison left to today's rules; what a post says when it is taken. Resistance jobs: not available today |

The first values in this note (such as "1 fight in 10") are guesses to start from. Each is set again once its "before"
is known, and only ever to something better than the "before".

## 1. Reading typed lines

**Seen in play**
- "A bed, then sleep" buys the bed. "I pay Maud and ask about the contracts" pays. "I eat a hot meal and drink some
  water" drops the meal.
- Orders to two companions in one line reach only one of them.
- "I eat the stew", typed again after eating it, buys another.
- "I sleep until eight in the morning", said at midday, sleeps eight hours, to the evening.
- "I keep fighting" with too few action points repeats the refusal until the turn is ended.
- A question that no reading fits still costs ten minutes.

**Measured** (Haiku low, intent prompt 53; `main` is at 59, which is not measured)

| | Result | Goal |
|---|---|---|
| Kind of action read right | 77.8% (lower bound 75.4%) | lower bound at least 80% |
| Target read right | 85.2% (lower bound 82.8%) | lower bound at least 80%: met |
| Changed something when it shouldn't | 9 of 891 (upper bound 1.9%) | upper bound at most 1.5% |
| Changed nothing when it should have | 93 of 309 | no goal set |

Among kinds with 20 or more lines, the weakest are declining (21 of 42 right), using an item (12 of 24), asking (226 of
344) and talking (148 of 192).

Don't take the last row of the table as 93 misread lines. Resting was read right in 17 of 19 lines, yet 16 of its 19
count as having changed nothing. Some answers given on purpose also count as misses. The measure needs checking before
anyone tunes to it.

One caution on the weakest kinds: part of the drop came from the test set, and part was fixed after the run. 133 of the
lines concerned were played again on the fixed code, and 124 were read right against 91 before. Those lines were picked
for the fix, so this isn't a result for the whole set.

**In the code**
- The model gives up to three readings of a line, as guesses at one act. `decide` in `session/turn/intent.py` picks one,
  and when two are close it asks which was meant. Nothing marks a second act, so the game can't know one was left.
- Pairs that belong together are special cases, and most keep one act: eating and drinking (`fed_first`), a bed and
  sleep, a gift and an invitation. Three are already done together: several things taken or put down
  (`intent_lists.all_at_once`), a drink on setting off, and a sale and a purchase in one line, played as a barter.
- **The sleep** isn't misread. A sleep to a named hour is at most 18 hours (`rules/rest.py`), eight in the morning is 20
  away at midday, and the rule falls back to 8 hours. It says so only once the hero has slept. Two more sleeps miss
  their hour the same way: a sleep to an hour less than 8 hours ahead still takes 8, and a *rest*
  without a room ("we rest until eight") ends after 6; with a room it is a night's sleep. A sleep without a room is
  either refused, where beds are let, or a camp that keeps its hour.
- **"I keep fighting"** isn't misread either. No blow is affordable, so it is refused with "End your turn", and End turn
  is on offer as a card.
- **The ten minutes.** A line the game asks back about takes no time, nor does one it can't read in a fight. Outside a
  fight, a line with no reading is played as a free action: it is tried, nothing comes of it, and ten minutes pass
  (`plan_player_text`). That is right for a song or a gesture. But a question nobody understood and a broken answer from
  the model end there too, and nothing tells them apart.
- **A second place does the same.** When an act was read but its rule finds nothing to do, `session/turn/run.py` also
  plays a free action, for a typed line and for a pressed card. About a dozen places in `resolve_turn` lead there, and a
  few mean to: trying to swim with no point to learn it is told as an attempt.

**A settled decision this touches.** In a fight, one line is one action, and the account says when a line asked for more
(`design/action-points.md`, section 4, under Q-653). A search of the turn and combat code found nothing that says it, so
that half may never have been built. I found no such decision for lines outside a fight.

**Proposal**
1. **Put the three wrong answers right,** each on its own:
   - *The sleep:* before any time passes, say that the hour can't be kept, and why. Only a press takes time: neither the
     refusal nor the offer does.
     - Too far off: offer to sleep a night's hours now, or to wait until nine in the evening. After the wait, sleeping
       until eight is only 11 hours and is offered. Today's rules allow both steps, and each is its own press.
     - Too near: say when the hero would really wake, and offer that sleep.
       An hour within 6 hours can be kept by a plain rest instead, so that is offered beside it.
     - A rest without a room to an hour more than 6 hours off: say that a rest ends after 6 hours, and offer it, or
       sleeping rough when that would keep the hour.
     - A rest to an hour less than 6 hours off is a rest of that length, with a room or without.
     - A sleep without a room stays as it is: refused where beds are let, before the hour is looked at, and otherwise a
       camp. What is offered is only ever something the rule would accept just then.
   - *The stew:* when the line names what the hero ate within the last hour of the game (a first value), say it is gone
     and ask before buying another. "Another stew" or "a second one" buys it at once. Today only the kind of food is
     told to the turn, and nothing is saved, so the last thing eaten and its minute must be.
   - *"I keep fighting":* with too few points for a blow it ends the turn, and the account says so (Q-1083). The map's
     own press to keep striking does the same, since it plays the same act (`grid_command` in
     `session/turn/tactical.py`). A plain "I attack" doesn't, and is refused as today.
2. **Take no time for a line that wasn't understood.** Both places above must tell three cases apart:

   | The line | What the game does | Time |
   |---|---|---|
   | Something the hero does that no rule covers: a song, a gesture | Tells it as an attempt | Ten minutes, as today |
   | Unclear, a question no reading fits, a broken answer, no model | Asks what was meant, or says what went wrong |
   None | | An act the game knows but can't do here: its target or its rule isn't there | Names what is missing | None
   |

   - Having no reading is never proof of the first case. The model has to name it, and code accepts it only when it is
     as sure as any other reading must be. Everything else is the second case.
   - Each place where a rule finds nothing says which case it is. One switch for all would break the few that mean to
     tell an attempt, such as trying to swim.
   - The model's naming of the first case has a small set of its own: songs, gestures and other harmless acts, beside
     questions and unclear lines. It is reported both ways, attempts read as unclear and unclear lines read as attempts.
3. **Let the reading mark a second act,** as something apart from a second guess. Measure the mark on the gate model
   with two sets of lines, 200 of each:
   - *Two acts:* every pair named in this section, orders to two companions among them.
   - *Look-alikes:* several kinds, each with its share. One act told in two verbs ("I sit down and eat the stew"), one
     act with its manner or its reason, one act on two things, and a plan told but not asked for.
   - Both sets are written and frozen before the prompt is tuned, and lines used for tuning are never among them.
4. **Then say what was left,** in fights and outside them: "You take the bed. You haven't slept yet", with the second
   act offered as one press.
   - When the first act is refused, the second isn't tried. It is named, and offered if it can be done alone: with 2
     points left and a blow that costs 4, "strike and step back" refuses the blow and offers the step back.
   - Only a mark the reading is sure of is spoken of. When it is unsure, the account says plainly what was done and
     claims nothing about a second act.
5. **Doing both waits for a short design** (Q-1077). It must settle whether two acts are one turn or two, how much
   time passes, what Undo takes back, and how it keeps to two model calls a turn. Candidate pairs: buy and eat, rent and
   sleep, pay and ask, orders to two companions. The second act would run only if the first succeeded.

**Done when**
- the mark finds the second act in at least 80% of the two-act lines (lower bound) and wrongly marks at most 5% of the
  look-alikes (upper bound). The bounds are the 95% Wilson ones the intent measurement already uses. With 200 lines of
  each, that is at least 172 found and at most 3 wrongly marked. Both counts are reported with their bounds and by kind
  of line, the 5% is a ceiling and no allowance, and every line it is sure of has its second act named in the answer;
- the three wrong answers are played as whole turns in a test, with what came before them. A line in the intent corpus
  alone would pass while the player still met the fault;
- in the same kind of test the clock doesn't move for an unanswerable question, an unclear line, a broken answer from
  the model, a target that isn't there (typed or pressed) or a sleep that can't keep its hour, in each of the three
  ways. It still moves ten minutes for a song, and for an attempt the game means to tell;
- the full intent measurement meets its goals: 80% for kind and target, and at most 1.5% wrong changes. It is run once
  more after section 6 changes the prompt's orders, and must still meet them.

**As built (2026-12-24).** All of it but doing both acts, which waits for its design (Q-1077). On the gate model
(Haiku, low effort, [figures](../measurements/rpg-second-act-haiku-low-2026-12-24.json),
`scripts/rpg_second_act_gate.py`) the mark found the second act in 178 of 200 two-act lines (lower bound 83.9%; the
goal is 80%) and wrongly marked 1 of 200 look-alikes (upper bound 2.8%; at most 5%). The weakest kinds are "strike and
step back" (17 of 25) and "do this, then go" (16 of 20). Of 40 harmless attempts 37 were read as attempts, and of 40
unclear lines none was. The three wrong answers and the clock are played as whole turns (`test_typed_lines.py`,
`test_lines_left_over.py`). Where it is more than the proposal:
- *The mark lasts through a question.* When the game asks which of two people was meant, or for a roll, the second act
  is still named after the answer.
- *A meal bought and eaten is one act,* as the game plays it already, and isn't marked.
- *The full intent measurement meets one goal of three.* 1,200 held-out lines, Haiku low, intent prompt 62
  ([figures](../measurements/rpg-intent-route-haiku-low-2026-12-24-v62.json)), against the run at prompt 53:

  | | Prompt 53 | Prompt 62 | Goal | |
  |---|---|---|---|---|
  | Kind of act right (lower bound) | 77.8% (75.4%) | 78.8% (76.4%) | lower ≥ 80% | short |
  | Person or thing right (lower bound) | 85.2% (82.8%) | 85.0% (82.5%) | lower ≥ 80% | met |
  | Wrong changes, of 891 (upper bound) | 9 (1.9%) | 8 (1.8%) | upper ≤ 1.5% | short |
  | Changes missed, of 309 | 93 | 83 | none set | |

  Read one by one, five of the eight wrong changes did what the line says (three sales, a dagger put away twice), two
  took a question for study ("who is Oren Pike?"), and one was plainly wrong: "I ready my ration" ate it. Sixteen of the
  missed changes are a rest by a hero who isn't tired, which is read rightly and changes nothing. Those two questions were
  in truth answered by a check of lore, which taught the hero a little; the owner decided later that day that this alone
  is no change, which makes it 6 (1.46%) and meets the goal ([rescored](../measurements/rpg-intent-route-haiku-low-2026-12-24-rescored.json)).
- *Two answers the measurement showed were wrong are put right since,* after the last review, so no reviewer has read
  them. "I flee" with no fight on said the line wasn't understood; it now says that no one is fighting the hero. A
  question with nobody to ask was answered as an act that failed: "could I sell my dagger somewhere?" got "You carry
  nothing like that to sell". It now asks whom the hero means to ask. The figures above are from before this, and it
  doesn't change them: both are still counted as lines asked back.

**Watch for:** the 1,200 lines of the full measurement are frozen, so the two new sets are kept and reported apart.

## 2. Early fights

**Seen in play and simulated**
- In four simulated campaigns of 100 turns, a Vesper-9 hero reached level 3, won 33 to 83% of 6 to 9 fights and lost
  none. An ordinary fight took 5 to 9 rounds. The low end is under the 55% the early target asks, so Vesper-9 may miss
  that target too.
- The starting knife does 1 to 3 damage. In campaign 6 a level 3 hero who never bought a weapon did 1 or 2 a blow to
  toll collectors with 44 health, and lost after about 40 rounds.
- Aurelia misses its early target too: 113 of 229 fights won (49%, against 55 to 90%). In 74 of them the foe got away,
  which the measure counts as not won.

**In the code** (`scripts/rpg_balance_sim.py`)
- The simulation already reports rounds for ordinary and boss fights apart, at 100 and at 500 turns.
- The targets for them (`PACING`: 3 to 5 rounds, 8 to 12 for a boss) are judged only at the last checkpoint. I found no
  test or script that runs that check, so nothing fails when early fights drag.
- Rounds are recorded only when one side is defeated, so a fight that somebody fled is missing from the median.
- Only the median is reported, and each campaign's is taken before the median of those (`typical`). Fights of 3, 3, 4, 4
  and 40 rounds pass, and one 40-round fight can't be seen in the result at all.
- `fights_won` counts only a side defeated, and the win rates by rank, region and boss rest on the same count. Those by
  rank and region leave out foes who are people.
- A fight opens before any blow. So one that was talked down, paid off or slipped past already counts as started, and
  not as won: `fights_started` really counts encounters.
- When some foes fall and the rest run, the ending is saved as a plain victory. Each foe's own state still tells who was
  beaten and who gave up. A person at no health is beaten, not dead: only a later act, or a recorded death, kills them.
- **After the first blow** the hero can't slip past, talk a foe down or pay a toll or a fine (`_not_now` in
  `rules/combat/fight.py`). What stays open is striking, using something carried and breaking away. In an arrest, going
  quietly, a bribe and asking for a hearing stay open too.
- The report joins campaigns by taking the median of each plain number. Anything that isn't one, such as the counts of
  fights by kind, is copied from the first campaign alone.
- `test_balance.py` checks Aurelia and the starter world, not Vesper-9.

**Proposal**
1. Add Vesper-9 to the balance test. Check the rounds at 100 turns as well as 500, for ordinary and boss fights apart.
2. **Count encounters and fights apart** (Q-1078). This is counting only: no reward, experience or quest changes.
   - *An encounter* is every hostile one that opened. It is *resolved favourably* when the foes are beaten, give up or
     flee, or are talked down, paid or slipped past. The hero running away, being taken in or losing isn't favourable.
   - *A fight* is an encounter in which a blow was struck. It ends in one of these: foes beaten or given up, foes fled,
     the hero got away, the hero lost, or, in an arrest, the hero went quietly, asked for a hearing or paid a bribe.
     Talking down, paying a toll and slipping past end encounters only, since the game refuses them after a blow.
   - *Each foe* is counted by their own state: beaten, gave up or fled. "Killed" is used only where a death is recorded.
   - `fights_won` and `win_rate` keep today's meaning, so old numbers can still be compared.
   - The early target is judged on favourably resolved encounters. Its band is set after item 3, since 55 to 90% was
     chosen for victories.
   - Each figure names what it is a share of, and is reported with the count behind it:

     | Figure | Taken over |
     |---|---|
     | `win_rate`, as today, and the share resolved favourably | Every encounter that opened |
     | The share of each ending | Fights that ended |
     | The median of rounds | Fights fought to the end |
     | The share past 10 rounds, the number past 20, the length 95 in 100 stay under | Every ordinary fight, however it ended, and those still going |

   - The last row needs all the campaigns together, since one has only 6 to 9 fights. So each campaign hands over its
     list of fights, with rounds and ending, and shares are worked out from the joined list, never from medians.
3. **Measure today's game again with the new counting before changing anything in it.** Counting the 74 foes who got
   away would put Aurelia at about 82%, against 49% won, with no change to play. That is hand arithmetic from the old
   counts, not a baseline. Reaching a target by counting differently is no improvement.
4. **Put a weapon that fits the world and level in the hero's hand.** Try it before lowering foes' health, because it
   leaves later fights alone.
   - An opening can already set one (`opening_kit` takes gear by slot and by the world's own item). For Aurelia and the
     Market Road, whose openings carry a kit in that form, this is content.
   - *Vesper-9 needs a little code first.* Its openings name their things only in words ("Role tool"), and what
     prepares a world for play never reads them: it takes the kit from an earlier version of the opening, and Vesper-9
     ships none (`repair_world_for_launch`). So each opening is given a kit in the proper form beside its words, and
     the first preparation passes it on. The knife itself is the code's stand-in for a world to come.
   - *A player who picks their own starting gear keeps their choice,* in the hand too. There are two ways to pick:
     - The older new-game path (`starter_gear`) replaces the pack and the purse, but the kit's gear would still be named
       as worn (`published_opening_state.py`), so the hero would hold a weapon they don't have. Pack and hand must come
       from one place there, and nothing of the kit's is left.
     - The wizard's picks (`starting_items`) are *added* to the kit, as Q-59 decided, and stay so. A weapon picked there
       is in the hand (the first, when several are), and the kit's weapon stays in the pack. Which is in the hand goes a
       step beyond the words of Q-59.
   - An opening that names worn gear replaces all of the stand-in's, its cloak too, so the kit names everything worn. A
     gun comes with its shots.
   - A world already imported has to be imported again to get it. Campaigns already begun keep what they have.
5. When a fight is going nowhere, have the account say so and name what can really be done now: break away, go quietly
   in an arrest, or use a stronger weapon or a thing the hero already carries. Never talking or paying, which the game
   refuses by then. Buying a better weapon is told as advice for after the hero has got away. Code works out when, not
   the model. A first rule: at the pace of the last five rounds, the foes wouldn't be down within ten more. This is what
   answers the 40-round fight: an opening weapon does little for a hero who reaches level 3 without ever replacing it.
   - It comes as the hero's turn begins, because breaking away takes a whole turn and is refused once they have acted.
   - Each way out is checked by the rule that would play it (`rules/combat/ways_out.py`). Breaking away isn't named when
     a foe lets nobody go or the hero is held.
   - Breaking away is a roll in most fights, so the word calls it a try: "You could try to break away."
   - It is said once, and again only after five more rounds that go no better (a first value).

**Done when,** in the first 100 turns in Vesper-9 and Aurelia:
- ordinary fights fought to the end have a median of 3 to 5 rounds, at most 1 ordinary fight in 10 runs past 10, and at
  most 1 in 100 past 20 (first values). About 200 fights are needed, which is what 28 campaigns give. With 200, the last
  one allows two: it is a check on that sample, not proof of the true share;
- the share of each ending is reported, and neither the hero's losses nor the fights the hero left have risen;
- a new campaign starts with the opening's weapon in the pack and in the hand, in each shipped world, and it does its
  own damage in the first fight. One begun on the older path with chosen gear has that gear in both, and nothing of the
  kit's. One begun in the wizard with a weapon picked holds that weapon and still has the kit's things in the pack;
- the fight with the starting knife, a level 3 hero against the toll collectors on fixed dice, is a test of its own: the
  word that it is going nowhere comes by round 6 and names only ways out the rules allow just then. Breaking away ends
  the fight on dice where it succeeds. On dice where it fails the fight goes on, and the word isn't repeated next turn;
- a test fails when any target is missed at 100 **or** at 500 turns: the rounds of ordinary fights, the rounds of boss
  fights, and the share of a boss fight spent on potions (`boss_potion_share`), beside today's bands at 500 turns. With
  fewer than 20 boss fights (a first value) it says "not measured", which isn't a pass. Few are met in 100 turns, so a
  fixed set of boss fights, with a hero of the level that point expects, makes up the number and is reported apart.

**As built (2026-12-24).** All five items, measured again with the fight tactics branch merged in
([figures](../measurements/rpg-fight-pace-2026-12-24.json), 28 campaigns a world). Every opening of the three shipped
worlds puts a well-made weapon of its world in the hero's hand. Vesper-9's lowest street foes may now be level 1, where
a new hero from the docks met only foes above them. The Vesper-9 rows are the opening at Black Rain Station. From
Tidebreak Docks, 11 / 7% of fights go past 10 rounds now and 3.0 / 0.6% past 20.

| After 100 / 500 turns | Before | Now | Goal |
|---|---|---|---|
| Aurelia: rounds of an ordinary fight | 6 / 5 | 5 / 3 | 3 to 5 |
| Aurelia: resolved favourably | 84 / 88% | 92 / 96% | |
| Aurelia: a fixed boss, rounds | 15.5 / 13 | **14 / 16** | 8 to 12 |
| Vesper-9: rounds of an ordinary fight | 6 / 5 | 4 / 3 | 3 to 5 |
| Vesper-9: resolved favourably | 60 / 57% | 93 / 95% | |
| Vesper-9: past 10 rounds | 14 / 8% | **13** / 6% | 10% |
| Vesper-9: past 20 rounds | 0.5 / 0.2% | **6.4 / 1.3%** | 1% |
| Vesper-9: a fixed boss, rounds | 15.5 / 13 | 12 / **7** | 8 to 12 |
| Starter: rounds of an ordinary fight | 4 / 4 | 4 / 4 | 3 to 5 |
| Starter: a fixed boss, rounds | 12 / 6 | 12 / 11 | 8 to 12 |

The figures in bold miss their goal. The balance test (`test_balance.py`) plays them again after the last fixes, and its
pending list holds what it still finds outside: Aurelia's bosses at both points (14 / 15 rounds), Vesper-9's long fights at
both, and its hero's level, 10 at turn 500 where the band ends at 9. It fails when one of them comes right. Since the merge
with `main` (2026-12-24) a fixed boss in Vesper-9 takes 13 / 6 rounds in it, and both are on the list too.
- *Vesper-9's long fights.* Two armoured guardians, the Lockdown Warden and the Sludge Mender, stand a level or two over
  a new hero, whose pistol takes about 2 a shot off them. Most of the rise since "before" is the simulated player's: it
  now makes the skill checks its quests ask for, goes further into the city and stays in fights it used to leave (it got
  away from 34% of them before, and from 3% now). With the older player none of 220 fights from Black Rain ran past 20
  at 100 turns, and 4 of 215 from the docks did (1.9%).
- *Boss fights.* No one number for a boss's health mends both worlds: 2.0, 1.7 and 1.5 times an ordinary foe's were
  tried. Aurelia's creatures are sturdy for their level, and a Vesper-9 hero who does its quests is level 10 by turn
  500. Such a hero's boss fights are at the edge: 6 to 8 rounds, by the start that is played, against a boss that no wild creature of
  that world raises past level 5. Mending it is a change to
  single creatures, which is left to the owner.
- *The hero's losses* rose a little in the starter world: from none to 1.6% of fights at 100 turns, and from 0.6 to 2.0%
  at 500. They fell in Vesper-9 (2.9 to 0.1%), and Aurelia has none.

The simulated player never made a skill check before, which is why Vesper-9's quests and purse looked so poor. Now it
ends turn 500 with 17 quests done and 1,865 coppers' worth.

**Watch for:** the fight tactics branch is changing how foes and companions move and strike. Items 1 to 5 can go first.
Tune foes only after it merges, against a new baseline.

## 3. The first days' money

**Seen in play**
- Four hours' work pays about 5 credits. A meal costs 3, or 7 when trouble on the roads chokes trade.
- A meal barely helps someone starving, and a starving hero's own mother offers neither food nor a bed.
- Sleeping rough costs nothing but a poor rest.

**In the code**
- An employer takes a hand for at most 4 hours a day, and the hero can work at most 10 hours a day, which making things,
  gathering and lessons in a trade now draw on too (`rules/economy_figures.py`, `hours_left_today`). At the rate seen, a
  full day with three employers pays about 12 credits.
- Vesper-9's one priced bed, a capsule bunk, is written as 20 credits, before the local price level changes it.
- The wage is the settlement's own (`hourly_k` in `rules/economy/livelihood.py`), paid from the employer's cash, with a
  roll that makes it half as much again or a quarter less. It is capped at a tenth of a quest's reward for the level.
- The provisions stall also sells a travel ration for the price of two meals. It holds about a day's food in town, where
  three plain meals are needed to match it (`rules/economy/staples.py`, `rules/survival_body.py`). Water is free there.
- Stall prices move together with the local supply of food, to at most twice their own, and choked trade adds a fifth.

| A day | A ration | Three meals instead | The bunk | Ration and bunk | Earned |
|---|---|---|---|---|---|
| Normal prices | 6 | 9 | 20 | 26 | about 12 |
| High prices, as seen | 14 | 21 | 20 | 34 | about 12 |

The ration's prices are worked out from the meals', not seen in play. The bunk's is the written one. A room's price
follows the wealth of the place: about 0.6 of the written one where it is poor, 1.5 times where it is prosperous and 2.5
times where it is rich. Every sum here is for a common place.

So a day's work buys a ration at normal prices with about 6 to spare, and falls just short of one at high prices. It
never buys the bunk. The game doesn't point a poor hero to the ration either. Closing the whole gap with wages would
take two to three times today's, and those wages are part of the whole economy.

**Proposal**
1. Being poor is to be tight but possible (Q-1079): a way up, and not a trap.
2. So leave wages alone and add two cheap things:
   - *A shared bed* at about 3 credits in a common place, so 2 to 8 with the wealth of the place.
   - *A coarse ration:* the size of a travel ration, of the quality the code calls `poor`, at half its price. Poor food
     relieves three quarters as much, so four of them last three days: about 4 credits a day at normal prices and 9 at
     high ones.
   Both must be on sale where a campaign can start, in each shipped world. The sums are done again for each of those
   places, from its own wealth, wage and prices. Where a day's work doesn't cover them, set the bed's written price so
   that it does.
3. Have the stall, or whoever hears that the hero is hungry and short of money, point to the ration.
4. **Let family and close friends help a hero in need.** The code has no purse or store of food for a single family. It
   keeps one account for all the households of a settlement (`households_of` in `coin_book.py`), where what their people
   earn goes. The help is paid from that account. No purse for each family is added, and the game doesn't speak of one.
   - *Who:* a parent, grown child, brother, sister or partner, or a close friend (75 trust, the game's own measure of a
     friend), who is here, awake when asked and not against the hero. They offer food themselves when the hero is
     hungry (60 or more) and can't pay for a ration, or when asked.
   - *Where:* only in the settlement where the giver lives, and from that settlement's account. On the road the pack is
     shared already (Q-168), so a companion gives nothing more there.
   - *What:* one travel ration's worth of plain food (2,500 kcal, a day's), eaten there and not carried off to sell. A
     bed too, only when their home is a place in the world with somewhere to sleep. Most made people's homes aren't, and
     they then say they have none to give.
   - *The bed:* offered to a hero who can't pay for one, or when asked, between 21:00 and 05:00 (the hours the code
     calls dark). It is given when the hero lies down to a night's sleep in that home, and counts as a room, whether or
     not the giver is asleep by then. Saying yes
     earlier reserves nothing and uses nothing up. It costs the account nothing.
   - *How often:* one meal and one bed in a day of the game from one household, each counted by itself, so food at noon
     leaves the bed for the evening. A night belongs to the day it began: a bed taken at two in the morning is the day
     before's.
   - *Which household:* `household()` in `rules/acquaintance.py` only says whether two people share one, by a written
     household or by a roof. That can run on: A may share a written household with B, and B a roof with C. So a
     household here is everybody joined by such links. No name for it is needed: the day is saved under the person who
     gave, and somebody refuses when anyone so joined to them gave the same thing that day. A mother and a brother under
     one roof don't both give, and a sister with a home of her own still can. If a household splits or joins later, what
     each person gave stays with them.
   - *From where:* whole units of food that a seller in the settlement really holds, at the going price (`cheapest` in
     `rules/economy/quotes.py`), so the households' account and the stock both fall. Not by the way a stall restocks:
     that one never refuses, brings in what is missing from outside, and has new coin made to cover its losses. When
     the account or the stock is short they say so and give nothing. A nearly empty account can't be charged below zero.

| A day with these | Food | Shared bed | Needed | Earned |
|---|---|---|---|---|
| Normal prices, plain ration | 6 | 3 | 9 | about 12 |
| Normal prices, coarse ration | 4 | 3 | 7 | about 12 |
| High prices, coarse ration | 9 | 3 | 12 | about 12, so the bed is not certain |

**Done when**, over ten days and in at least 9 of 10 runs, a simulated hero who starts with nothing and only works stays
under the hunger warning (60) after the first day's pay, at normal and at high prices, and at normal prices also sleeps
in a paid bed each night from then on. Quests still pay better than work. Each day's hunger, food eaten and coin are
recorded, and hunger may not be creeping up: its average over the last three days is at most 10 above that of days two to
four (first written as 5, see "As built"). Three days would prove nothing: a hero who eats almost nothing gets through them without starving.

Family help has a test of its own, since a hero who only works never needs it: a hungry hero without money, beside a
parent, is offered food at noon and eats; the households' account and the stock fall by what was given. That evening the
same parent still gives a bed, and the hero sleeps in it. A second meal that day is refused, by that parent and by a
brother under the same roof, and works again the next day; so does a second bed. A bed taken at two in the morning
leaves the next evening's free. A sister in a home of her own can still help that day. With the account or the market
empty, they say so and give no food, and no goods are brought in and no coin is made to cover it. With no place to
sleep, food is offered and no bed.

**As built (2026-12-24).** All eight openings measured in the three shipped worlds pass at normal and at
high prices, 10 runs of 10 in all 16 cases ([figures](../measurements/rpg-first-days-2026-12-24.json),
`scripts/rpg_first_days_sim.py`). A day's work paid 9 to 12 (24 in one opening of Vesper-9), food cost 5 to 8 a day at
normal prices and 6 to 16 at high ones, and a bed 2 to 6. Where it differs from the proposal:
- *The bound on creeping hunger is 10.* Four coarse rations last three days, so a hero's hunger depends on which day of
  the three it is, by more than 5.
- *Aurelia's shared bed is written as 2, not 3.* A day's work in Starfall Village pays about 9, and at 3 only 8 runs of
  10 passed.
- *Cinderhold lets no bed,* so the hero of Aurelia's Moonroot expedition sleeps in Starfall Village.
- *The coarse ration has a ceiling:* it never costs more than a part of the world's usual meal, or scarcity made it dearer
  than a day's work (`COARSE_DEAREST_K`). In the starter town it is far cheaper than the travel ration, whose price of 40
  is the author's.
- *No buying at one stall to sell dearer at another:* a trader pays at most what the cheapest stall asks. The cheap
  ration had opened that loop.

**Watch for**
- Professions came in on 2026-12-23 and add another way to earn. The sums above are for work alone, whose wage they
  didn't change. Settle the numbers with them in.
- The coarse ration needs its own entry in what the stall draws from the market (`STALL_DRAWS_K`), or its price never
  moves and the food comes from nowhere.
- Stalls are filled when a campaign starts. Campaigns already begun get it only through a new document version.
- The coarse ration is the cheapest food for its size, so every hero may buy it, not only a poor one. If that isn't
  wanted, price it a little higher.
- The simulated player buys the most food for its money and the cheapest room (`_food_offer` and `_lodging` in
  `scripts/rpg_balance_sim.py`), so both goods will fatten its purse. Take the money figures again before judging them.

## 4. Progress that is hard to reach

**Skills past rank 3**
- The playtest found rank 4 out of reach of ordinary practice, along with the sustained abilities that need it.
- The code doesn't obviously explain this. Rank 4 needs 200 practice, and a turn that lands a blow gives 5, so about 40
  such turns should fill it. Two likelier causes are that practice stops while a full bar waits for a point
  (`progression.practice`), and that a level gives only 2 points to share between skills, abilities and attributes.
- **Proposal:** measure first: when each skill's bar fills, how long it then waits, where the points go, and which
  skills get practice at all. Don't lower a threshold before that.
- **500 turns are too few.** The balance bands put a hero at level 5 to 9 by then, so most would never reach the levels
  asked about. For this measure a campaign goes on until level 9, or until 2,500 turns, and there are 20 for each way
  of spending (first values). The turn at which levels 8 and 9 came is reported too. A campaign that stops short of a
  level counts as "not measured" for it, never as a pass or a miss. With fewer than 10 measured, the way itself is "not
  measured". Figures at 500 turns are kept only to compare with older ones.
- **If the waiting bar is the cause, let practice carry over, up to a limit.** The perks and styles plan already has
  the rule ([section 3.2](design/perks-and-styles.md), its question Q-1049): at most two ranks wait to be bought, and
  with two waiting the next bar stops one short of full. That plan owns the rule, and
  its own branch (`rpg-perks`) builds it, so it isn't built here a second time. The owner has said yes to it
  (2026-12-24). The figures from before it are taken on this branch, which doesn't have it. A point still buys each
  rank, as Q-44 decided.
- **Three ways to spend.** The simulated player buys a waiting skill first, then strength or dexterity, then an ability
  (`_point_to_spend`). A level gives 2 points and lets strength and dexterity each rise by one, so those two take every
  point a skill leaves: on that order **a point never buys an ability**, and it can't show when one is reached. So run
  three fixed orders, with today's beside them to compare with old figures:

  | Way | What the next point goes to |
  |---|---|
  | Skills first | A skill whose bar is full, then an ability, then an attribute |
  | Evenly | Skill, ability and attribute in turn. A kind with nothing to buy passes |
  | Abilities first | An ability, then the skill the next one asks for, then any other skill, then an attribute |

  - Within a kind the order is fixed too: the weapon skill of the opening path before other skills; the opening path's
    abilities by level, then by id; strength and dexterity in turn.
  - When it is an ability's turn and only points are missing, the points are saved for it.
  - For each way, record the turn and level at which a skill reaches rank 4, how long a full bar waited, and whether at
    level 9 the path's last ability is open and can be paid for.
- **A target for rank 4** (first values, agreed by the owner on 2026-12-24). From the first rank, rank 4 takes 450
  practice, or about 90 turns that land a blow with that skill, and three points. The abilities that ask for rank 4
  also ask for level 9 and three points more: six of the 16 a hero has had by then. So: the weapon skill of the hero's
  opening path, when a blow lands with it in at least one turn in five, reaches rank 4 by level 8. At level 9 its last
  ability then waits only for points: Last One Standing in Vesper-9 and Deadeye in the starter world. (An earlier draft
  named Aurelia's Gatebearer. It asks for rank 4 in brandfire, a power, and not in blades, so a weapon skill opens no
  last ability there.)
  - Only a blow that lands counts, once a turn, because a miss gives no practice. The simulation's own dice decide what
    lands, and the report gives the share of turns that did. A run under one in five is counted apart, as "not
    measured".
  - A way of spending meets the target when at least 8 in 10 of its measured campaigns do (a first value).
  - This is the same question as Q-1056 of the perks and styles plan. The one answer settles both.

**Joining Nell's crew**
- It asks for an introduction: a member who trusts the hero at 75. Five gigs and every quest came to 50. Since then a
  second member can vouch as well, which helps, but still asks for 75.
- The 75 isn't Nell's. It is one number in the engine (`FRIEND_TRUST` in `rules/brokers/members.py`), set by the guilds
  and fixers design, so it holds for every crew that asks for an introduction.
- **Proposal:** let good work count as another way in: five jobs completed for that crew stand in for the introduction.
  Keep 75 for a personal favour. The owner agreed to this change of a settled design (Q-1082).
  - Only jobs completed for that crew count. Failed, abandoned and withdrawn ones don't, and neither does another crew's
    work. The campaign already counts each crew's jobs by how they ended (`counts` in `broker_book.py`), so nothing new
    is saved.
  - It replaces the introduction and nothing else. A crew's fee, standing, level and test still hold, and the test job
    isn't one of the five. That count includes a completed test like any other job, so take off one for each grade whose
    test is saved as passed (`tests`, beside it). Nell's crew asks only for the introduction.
  - Who was put out of a crew, or is barred from it, is held to today's rules for coming back.

**Done when** the owner has agreed the target for rank 4, and the result is reported for all three ways of spending,
with whether the path's last ability is open and paid for at level 9, and with how many campaigns were measured. The
hero who spends evenly and the one who spends on skills first must both be measured and meet both. If the one who spends
on abilities first misses either, the note says by how much and why. A hero with five completed jobs for a crew and no
friend in it can join without hand edits. One with four completed and one failed can't, and neither can one with four
and a passed test.

**As built (2026-12-24).** The three ways of spending are measured with `scripts/rpg_pacing_measure.py`
([figures](../measurements/rpg-progress-2026-12-24.json): 20 campaigns each of 2,500 turns, a hero who mostly fights).
Every measured campaign that spent on skills first or evenly reached rank 4 by level 8.

| World, way of spending | Rank 4 bought (turn, level) | Rank 4 by level 8 | Last ability open at 9 | And could be paid for |
|---|---|---|---|---|
| Vesper-9, skills first | 377, level 4 | all of 20 | 20 | **1** |
| Vesper-9, evenly | 1,086, level 6 | all of 20 | 19 of 19 | **15** |
| Starter, skills first | 392, level 4 | all of 20 | 20 | **8** |
| Starter, evenly | 1,117, level 6 | all of 20 | 19 of 19 | 19 |
| Aurelia, skills first | 456, level 3 | all of 20 | **0 of 19** | **0** |
| Aurelia, evenly | 1,616, level 6 | all of 13 measured | **0 of 8** | **0** |
| Any of the three, abilities first | never bought by turn 2,500 | not measured | not measured | |

- **The goal is not met in full.** Rank 4 by level 8 is met for both ways that had to meet it. That the last ability is
  also paid for at level 9 is not: skills first misses it in all three worlds, evenly just misses it in Vesper-9 (15 of
  19, 79%, where 8 in 10 were asked), and in Aurelia it isn't even open.
- *Aurelia's last ability* is a power. The Wayfarer's Road Between asks for rank 4 in Waystep, not in the bow. The simulated
  player raises the bow first and fights with it: its middle campaign kept 250 points of practice in Waystep, or 50 when
  it spent evenly, where rank 4 takes 450 or more. It trains Waystep now and then, but a full bar waits for a point, and the
  points go to the bow first. A hero who leads with the path's power has not been measured. The
  other three paths end in a power too.
- *Skills first misses "paid for",* usually by one point: two wait where the last ability asks for three. It comes at the
  next level. That is a price of the order chosen, and nothing was changed for it.
- *Abilities first never gets there.* Every point goes to an ability before a skill is bought, so the weapon skill stays
  at rank 1 and the hero at level 4 to 6 after 2,500 turns.
- Rank 4 is not too far off: it is bought at level 3 to 6. What a hero loses is practice past a full bar while no point
  waits, over seven tenths of it. The perks branch builds the carry-over for that (Q-1049), and it is on `main` since.
- Five completed jobs stand in for the introduction to a crew (`rules/brokers/members.py`), with the cases above as tests.
- The ordinary player, who fights less, has not been measured over 2,500 turns.

## 5. The storytelling

**Seen in play**
- The same scenery returns again and again: one trader's shutter and day-book.
- Facts are made up: someone unsure of a service's hour gave one anyway. A sleeping healer answered at once, and a
  companion on open docks spoke as if indoors.
- Props drift: a toll crew's clipboard ended in a bystander's hands.
- People talk as if something were agreed that isn't. Juno did so about an ending that still needs more of their trust.
- Two foes with one name confuse the storyteller, and Juno was once called "him".

**Measured:** contradictions and near-duplicates met their goals on 2026-10-31, on Claude Sonnet at low effort. The full
measurement was never rerun on Haiku or on the systems added since; only a small pilot was, for gear.

**In the code**
- The storyteller may add ordinary set dressing, and is already told that it is never a clue, a reward, a way out or
  anything handed to the hero (Q-148, Q-150). That stays. The shutter is allowed; the made-up hour is a fact and isn't.
- It is also told not to reuse an image from `scene_so_far`, but that holds only the last two turns. Anything older can
  come back.
- Only the hero has pronouns. No other person carries any, and neither the Vesper-9 nor the Aurelia world file names
  them. Vesper-9's text calls Juno "she", but nothing hands that to the storyteller as a fact about her.
- **When a service is open** is written nowhere as such, apart from a faith's services. But a seller's day says when
  they are at their stall, and the game already reads it to say when someone who is out will be about (`next_out`).
- A person the hero wakes is already told to the writer as woken (`disposition.mood`), and whether the hero is indoors
  goes to the storyteller. So the healer and the docks need their cause found, not only a new field.

**Proposal**
1. **Say who people are.** Give each person pronouns that go to the storyteller with their name, and add cases to the
   measurement.
   - The shipped worlds state them for their own people, from what their text already says. People the game makes get
     them when they are made.
   - Fill the shipped worlds before anything falls back to "they": for Juno that would contradict the world's own text.
   - Where nothing is stated, as in a campaign already begun, the storyteller uses the name and doesn't guess.
   - Five sources have to be covered: people a world's author wrote, people World Forge writes, people made in play, the
     three shipped worlds (Vesper-9, Aurelia, the Market Road), and campaigns already begun. "She/her" is World Forge's
     default for the player's own hero and must not become anybody else's.
2. **Show it more of what it told.** Give it about six tellings instead of two: the last two as now (up to 1,200
   characters each), and four older ones cut to 300, so never more than 3,600 in all, with the instruction to choose
   other details. No model call is added.
   - **Save the place with each telling:** where the hero stands when the turn is over, from the game's own record and
     not from the prose. For a journey that is where they arrived. The four older ones are then taken first from this
     same place, among the last fifty turns the game keeps, and only then from anywhere. So a return within fifty turns
     is covered too. A telling from before the change has no place and counts as from elsewhere.
   - **Read the longer list.** The game keeps two: the last twelve turns, which the storyteller reads today
     (`recent_interactions`), and the last fifty (`interaction_timeline`). The four older tellings come from the second.
   - Take the newest that pass the filters, not the newest and then filter. The storyteller's filter needs everybody
     awake in the scene to have been there, so one newcomer can remove every older telling. Count how many are left in
     the 50-turn stay before calling this solved.
   - The older ones pass the same filters as the last two do today. A telling is left out when somebody present wasn't
     there for it or missed something in it, and a person's line is never written from one that told a hidden cause or a
     disguise. Like the last two, they stay out of the request's identity.
   - The storyteller and the people who speak get their earlier turns from one place, with the same turns left out. The
     filters look at each telling's own record of who was there, so they work on the older ones as well.
   - **Put a fault right first.** Undo puts the game back but not the record of what was told, so the storyteller, and
     the next person to speak, may still be shown the undone turn. Leave out the turns an Undo or a return to a save
     point left behind, and the line that says the hero returned, which is no scene.
     - *Which they are:* the campaign gets a list of the turns left behind. It has none today. A return already carries
       the whole earlier game (`RevisionRestored`), and with it the number of the last turn told by then. The new list
       is the one that earlier game had, plus every turn after that number up to the return itself. It is made and saved
       in `_restore` (`reduce_hero.py`). The return's own number isn't known there: it is given afterwards, when the
       turn is recorded. So the list is left open at its end, and that record closes it with its own number.
     - *How long it gets:* it is kept as ranges, and one that ends before the oldest telling still kept is dropped.
     - *Why the earlier game's list,* and not today's with more added: a save point can lie on a line that was itself
       left behind. Going back to it makes that line's turns count again, and a list that only grows would hide them for
       good. After two Undos in a row the two ways give the same.
     - *Why not look it up:* this needs no query, and a rule that only reads the campaign can use it. The numbers never
       come round again, unlike a turn's id.
     - *However far back:* a return may go back further than the fifty turns whose tellings are kept. Every kept telling
       after the number is then left out, and older ones aren't brought back.
     - *Who must use it:* everything that reads recent turns to write or judge new words. Besides both writers
       (`_before` in `session/scene_telling.py`), that is why something was done (`told_why`), small talk, the question
       a short answer belongs to (`_just_asked` in `session/turn/intent.py`) and the dialogue checks. The page's
       history, exports and audits go on reading the whole record.
     - A campaign with an Undo from before the change shows those turns until fifty newer ones have pushed them out.
   - Repeats after walking back to a place more than fifty turns later aren't covered. Do more only if they still show.
3. **Say who can be reached, and when.** Give both writers, for a person or service that comes up: where they are,
   whether they are awake, whether the service can be had now, and the hours when the person's day tells them. Somebody
   who couldn't know the hour, or an hour nothing tells, is given as not known, and the person says so.
4. **Hold the line on props.** Scenery stays welcome, and must not turn into an object, a service, somebody's belonging
   or a fact.
5. State what is **not** settled when a person speaks about an open offer or quest ending.
6. Tell two foes of one name apart in what the storyteller is given ("the first collector", "the second").
7. **Measure repeated scenery by what it is, not by its words.** Today's near-duplicate measure compares the five-word
   runs of whole tellings (`scripts/rpg_narration_eval.py`), so one shutter mentioned every turn passes. Play a 50-turn
   stay in one place in each shipped world. Afterwards a model lists each telling's background details, with one name
   for one thing however it is worded, and code counts them by place. Ten tellings a stay are checked by hand, and the
   report says how many details the model missed and how many it wrongly took for one. It runs apart from play, so it
   adds no call to a turn.
8. Rerun the narration measurement on Haiku at low effort (Q-1080).

**Done when**
- the narration goals are met;
- everybody whose pronouns a shipped world states is given those and no others, and a person with none stated is given
  none, with a case for each of the five sources;
- in the 50-turn stay the most repeated background detail comes up in fewer tellings than before the change, and in no
  more than 10 (a first value), leaving out what the player asked about or what the turn was about. The same stay with a
  walk away and back in the middle is counted too;
- three cases from the playtest pass: a person who can't know a service's hour says so, a sleeping healer doesn't answer
  as if awake, and a companion on open docks doesn't speak as if indoors;
- after an Undo, two in a row, a return to a save point, one more than fifty turns back, and one on a line left behind,
  nothing the undone turns told is shown to the storyteller or to a person who speaks, and what came before them still
  is, as far as it is kept. On a line that counts again, its turns are shown again. A witness who missed a turn, and a
  cause or disguise that was hidden, are still left out of the older tellings.

**As built (2026-12-24).** All eight items. Pronouns, reachability, open endings, two foes of one name and Undo are tests,
with a case for each source and each kind of return. Where it is more than the proposal, or less:
- *Worn-out details are named to the writer.* Telling it not to repeat scenery did nothing measurable: the most repeated
  detail came up in 12 to 26 of 50 tellings before, and in 14 to 23 after. So code now counts the things and gestures
  told of a place and hands over those told twice in the last ten tellings or three times in the last thirty, to be left
  out (`ease.worn_details`).
- **The goal of 10 is met in two or three of the six stays.** The most repeated detail, in 50 tellings
  ([figures](../measurements/rpg-scenery-2026-12-24.json)):

  | | Before | Told not to repeat | Worn details named |
  |---|---|---|---|
  | Vesper-9, staying | 19 | 23 | 8, and 13 when listed again |
  | Vesper-9, with a walk | 26 | 20 | 9 both times |
  | Starter, staying | 17 | 21 | **13**, and **15** |
  | Starter, with a walk | 25 | 18 | **13** |
  | Aurelia, staying | 12 | 14 | **11** |
  | Aurelia, with a walk | 12 | 14 | 8 |

  It is lower than before in all six. What still comes back most is what a room is made of, the bar and the hearth of
  an inn. This was the third attempt, and no fourth was made. The listing itself varies, as the second counts of the
  same tellings show. In 60 tellings checked by hand it listed 259 details, missed about 8 and named about 7 wrongly.
- *The narration measurement* (Haiku at low effort, 600 turns, 200 in each of the three worlds,
  [figures](../measurements/rpg-narration-haiku-low-2026-12-24.json)):

  | | Goal | Measured |
  |---|---|---|
  | Told against what happened, upper bound | at most 2.0% | 1.5% (3 of 600): met |
  | Told nearly as before | at most 5% | 0.5% (3 of 600): met |
  | The right person answers, lower bound | at least 95% | 94.4% (480 of 498): **short as counted** |

  Read by hand, the three told against what happened were false alarms: coins on a counter and a blow asked about, not
  struck. Of the 18 where the right person didn't answer, 13 call Mira "the server" or "the serving girl". In today's
  starter town she is an informant who would travel with the hero, and nobody is a serving girl, so "No serving girl is
  here" is the right answer; the measurement's list of names is from an older starter town. Without those 13 it is 480
  of 485, lower bound 97.6%, which meets the goal. The list was put right after the
  measurement, at the merge: Mira is called by her name or "the informant". The intent measurement shares the list, so its
  later scores can't be set beside earlier ones to the last line. Its frozen lines spoke of a serving girl too; the owner
  had them renamed on 2026-12-24, 17 of 1,200 ([the corpus's README](../../resources/benchmarks/rpg/intent_corpus/README.md)).
  No turn failed, came out empty or gave away a secret. In nine turns in Aurelia, Captain Rhea or Miri was "she",
  though that world stated no pronouns for either. It states "she/her" for both since the merge.
- *A first run was thrown away.* The model stopped answering after 179 turns, and the rest was stock lines. The script
  now stops when that happens. Those 179 turns showed three faults in how a line to somebody here is read, put right
  before the run above ([the record](improvements-after-vesper-9-reviews.md), "After the rounds").
- *Found and left alone:* in 4 of 641 recorded answers what a speaker does is told as the hero's own act.

## 6. Companions

**Seen in play**
- Told to guard or get back, they still trade blows.
- They fall behind on food and water, and say so each time they drink the hero's.
- Asked to look after the sick hero, a companion who is no healer stands guard instead.

**In the code**
- **Guarding** works this way on purpose, in part. A guard takes the blows aimed at the one they guard and strikes
  whoever attacked them last. When nobody has, the guard strikes a foe anyway, as their role in the party would
  (`member_target` in `rules/combat/tactics.py`). The answer to the order says only "Ines will stand guard."
- **"Hang back" is read as guard.** The intent prompt tells the model so (`_ORDERS_MEAN` in
  `session/turn/intent_prompt.py`), and a guard fights. This is probably why "get back" seemed to be ignored.
- **A role that holds back exists:** `keeps_back` strikes only a foe that came for them. No order asks for it. On the
  fight tactics branch it also says where they go: away from the foes, by a way that leaves nobody's reach.
- **Waiting** is refused during a fight, on purpose, because "one made to wait would leave it unfinished"
  (`rules/party/orders.py`).
- **A new order replaces the one before**, except "strike" and the use of a power: those are for one turn, and the
  standing order holds again after it (`reduce_party.py`). The answer doesn't say which order ended.
- **Eating** from the pack is already built, as decided in Q-168: companions with the hero eat and drink after the hero,
  outside fights, when a need would reach its warning level. So why they still fall behind isn't known. An empty pack is
  one possible cause: in town the hero eats by choice and the companions only from the pack.

**What the fight tactics branch changes.** On its map, "stay" in a fight means hold this square and strike what they
reach, and a guard takes the blow only when standing beside the one they guard. The words below must be written for
that. The branch is still being changed and isn't on `main`, so read its rules again after the merge before writing
them.

**Proposal**
1. After fight tactics merges, say what a guard really does, as that design has it: whom they protect, that on the map
   they must stand beside them to take the blow, and that they strike from there, first whoever attacks the one they
   guard and otherwise whoever is in reach. A guard who strikes isn't a fault. Not being told so is. An order that
   replaces another says so: "Ines leaves Juno's side and hangs back." On that branch a guard who is held, or can't
   get all the way there, takes no blow for them, and nothing says so. Say it once: "Ines can't get to Juno. Nobody is
   guarding them."
2. After it merges, add an order to hold back, with the behaviour `keeps_back` has there (Q-1084), and point "hang
   back" and "get back" at it in the prompt.
   - *Whom they strike:* only a foe who attacked them, and only when that foe is in reach.
   - *Where they go:* to where the nearest foe is farthest, by a way that leaves nobody's reach. Between equal squares
     the branch takes the cheapest way, then a fixed order, so the same fight always goes the same. They chase nobody.
     Held, or with no such way, they stay where they are.
   - It is a new order beside that design's list, and not a new meaning for "stay". On its card it needs another name,
     because "hold back" typed by the hero already ends the hero's turn. The stance saved for it needs its own too:
     `hold` there already means holding a square.
3. Find out why companions fall behind on food and water, then fix that. Leave Q-168 as it is.
   - Reading the code gives three likely causes, for a trace of three days to confirm. A companion takes one draught
     at a time, and only when thirst would reach 60, so they hover just under it. At free water they drink only from
     60 up, so one at 59 leaves the well thirsty and starts on the pack. And one skin serves everybody: 5 draughts,
     where a person needs 3 or 4 a day.
   - A first fix for the second: whenever the hero drinks or fills a skin at free water, everybody with them drinks
     too. A hero with a full skin and no thirst isn't refused while a companion could drink.
   - Drop the line for each sip. Warn when supplies run low, before anybody is hungry, food and drink each for itself:
     once when it is low and once more when it is gone. Low is under a day's for the whole party, and for water never
     more than half of what the skins carried can hold: a party of two never has a day's water in one skin, and would be
     warned at every well. Both may come again after the party has filled up past that level.
4. A companion who is no healer says so, never claims to have treated the hero, and offers to guard them while a healer
   is found.

**Done when** each order says what it does and what it replaces, and these hold in played fights on the map:

| Set up | What must happen |
|---|---|
| The guard stands beside the one they guard, who is attacked | The guard takes the blow |
| The guard stands apart from them | The guard doesn't take it, and goes to them on their turn |
| Someone in the guard's reach attacked the one they guard, and another foe is in reach too | The guard strikes the attacker |
| The attacker has moved off, and another foe is in the guard's reach | The guard stays beside the one they guard and strikes the foe in reach |
| Nobody has attacked the one they guard, and a foe is in reach | The guard strikes that foe, without leaving their side |
| The way to the one they guard is blocked, or the guard is held | The guard doesn't take the blow, and the game says once that nobody is guarding them |
| A companion told to hang back, whom nobody attacks | They strike nobody, and their own move never leaves the nearest foe nearer than before |
| The same, with every way past a foe's reach | They stay where they are and strike nobody |
| The same, attacked by a foe in reach | They strike only that foe |
| The same, when that foe then moves off | They don't follow |

And over three days on the road and in town:
- in a well-supplied party every companion's hunger and thirst, read from the campaign, stays under the warning (60),
  none complains, and the pack is short by what they ate and drank;
- a party short of food or water gets one warning when it is low and one when it is gone, each naming what is short.
  Otherwise a game that had only stopped mentioning hunger would pass.

**As built (2026-12-24).** Every row of the table is a test (`test_orders_say.py`), and so are the three days on the
road and in town (`test_party_supplies.py`).
- *Companions fell behind* for the three causes read in the code, and the rule was rewritten to answer all three: the
  hero and everybody with them eat and drink from one pack over every stretch of time, each when they need to, and
  everybody drinks at free water.
- *A hero alone gets no warning of low supplies.* The needs on their own sheet say it.
- *The order is called "Hang back"* on its card. One who shoots and was told to hang back doesn't shoot either. Sent at a
  foe they strike for that turn, and then hang back again.
- *Whoever hangs back gives no free blow* to a foe that leaves their reach, unless that foe struck them.

## 7. Dead ends

**An occupied place**
- In play, no act answered the occupation of Lantern Street.
- In the code an occupation can end: by a weekly rising, by the garrison leaving or losing, or by peace
  (`rules/politics/war.py`). A rising needs two things at once: a resistance of 30 or more, and a garrison that is
  weak, meaning below half the bands that took the place or below a tenth of the resistance. Then it has a 15% chance
  each week, and a failed one halves the resistance. Nothing raises the resistance again.
- An occupied place counts as its occupier's own ground, so the garrison's supplies are filled again every day. Its
  morale never rises again, and under 20 its bands melt away until it is gone.
- The answer is already designed and not built. The politics design (section 14) lets the hero join the resistance, take
  its jobs from the existing sources of work, and add 10% to a rising they fight in. It names "an ambush on its roads"
  among the resistance's acts, and adds 5% for each week the side that lost the place paid for it. The code has neither.
- **Proposal:** build that, rather than a new mechanic. Each job says what it changes: the resistance, or the garrison.
  Raising the resistance alone is enough only against a small garrison: at its full 100, the garrison must still be
  under 10 bands. So there must be at least one job that weakens it:

  | An ambush on a patrol of the garrison | First values |
  |---|---|
  | Who offers it | A named person of the place who is loyal to the side that lost it, in the way people already give quests |
  | What success does | The garrison loses a quarter of the bands that took the place, a half rounded up, and at least one. It never loses its last band |
  | What failure does | Nothing to the garrison |
  | What being seen or caught does | It is sabotage under the occupier's law, an offence the game already has |

  | Bands that took the place | Left after each success | A rising is possible, with a resistance of 30 |
  |---|---|---|
  | 1 or 2 | | At once, with no ambush |
  | 4 | 3, 2 | After the second |
  | 8 | 6, 4, 2 | After the third |
  | 12 | 9, 6, 3 | After the third |

  - It is a patrol, and not a convoy, because no convoy exists in the code: an occupied place fills the garrison's
    supplies by itself each day, so burning its stores would change nothing.
  - The loss of bands is a change of its own, made by the politics rules. Whoever offers the job only offers it.
  - When nobody loyal is left in the place to offer it, there is no job. Asked how to act against the occupation, the
    game says so, and names whatever else could end it.
  - The last band is kept, and the job is no longer offered then. A garrison that is gone ends the occupation with no
    rising at all. For the same reason jobs shouldn't lower its morale.
- **The chance of a rising each week,** as designed: 15%, and 10 points more when the hero fights in it, so 25%. That
  holds only with the Politics setting on Normal and nobody paying for the resistance. Each week paid for adds 5 points.
  On Turbulent a rising is rolled half as often again. On Calm the design has one only where the hero fights, while the
  code still rolls 1 in 1,000 without them. A hero who fights in one can still see it fail. The game must say so, and
  never promise the end of the occupation.
- **How the hero fights in one.** The rising is rolled in the background once a week, with no scene of its own, so the
  hero has to say yes before that roll. When a rising is possible, whoever gives the resistance's jobs offers it and
  names the night. The promise is saved with the place and the week. It counts only if the hero is in that place when
  the week is rolled: anywhere in the settlement or district, asleep or not, but never on the road. It ends with that
  roll. The weeks the losing side paid for are saved there too. What the hero
  plays of the fight itself is for the design of this work, which comes before its code.

**An officer's post**
- Taking one says only that the office is the hero's. Asking now tells what the hero's offices let them do.
- The politics design mentions office pay, "which nothing keeps yet": a figure exists for bribes and starting money, and
  nobody is paid it. This note builds no pay. It only has the game say truthfully that there is none.
- **Proposal:** on taking a post, and on its card, state three things apart: its duties, what it lets the hero do, and
  its pay. Until somebody really is paid, the pay reads "It pays no wage". The figure kept for bribes is never shown as
  pay. Real pay is a separate decision.

**Done when** every post says those three things, and two occupations have been played:
- *A weak garrison:* jobs that raise the resistance to 30 make a rising possible, and the hero is told so.
- *A strong garrison,* of the 12 bands that took the place: the same jobs don't, and the game says the garrison is what
  stands in the way. One failed ambush leaves it at 12, and one where the hero is seen is taken up as a crime. Three
  that succeed then make the rising possible.

In the strong one the hero then promises to fight, is there when the week is rolled, and the 10 points count. The same
promise doesn't count for a hero who has left. In a place with nobody loyal left, no job is offered and the game says
why.

In both the dice of the rising are fixed for the test, one that succeeds and one that fails. Fixed dice don't show that
the chance is right, so it has tests of its own: with and without the hero, with weeks paid for, and on each of the
three Politics settings. The garrison's losses are tested from 1, 2, 4, 8, 10 and 12 bands.

**As built (2026-12-24).** Both occupations are played (`playthrough/test_resistance.py`), and the rules are in the
politics design ([section 14](design/politics.md), *As designed for play*). What that design settled:
- *Two jobs raise the resistance,* carrying word and bringing food, by 10 each. One job is open in a place at a time and
  one is offered a day. They pay no coin.
- *An ambush is three checks,* two of them needed, and a fourth for not being seen. There is no fight on the map, and no
  wound comes of it.
- *The losing side pays by itself:* a week's upkeep of one band at each week's end, when its treasury holds four such weeks
  besides. The hero can't make it pay.
- *The rising has no scene of its own.* The day's close tells how the night went, and that the hero was in it.
- *A place really occupied in play starts at its sovereign's legitimacy* (60 in Aurelia), above the 30 a rising needs.
  So there the garrison is usually the only thing in the way, and the first two jobs seldom come up.
- A post's three sentences come from the polity's own row, on its card and when it is taken, given or won.

## Order of work

1. **Finish the merge of 2026-12-23.** Building and professions are on `main`. No agent has reviewed how they met it,
   and both owe their full suites and their intent and narration measurements; professions also owes latency and World
   Forge's. Faults found there are fixed before the baseline, or every comparison mixes two causes. The owner can play
   an hour at any time, noting each moment of confusion or boredom, and that may change what follows.
2. **Baseline.** Check the "changed nothing" measure, run the full intent measurement on prompt 59, and record the
   combat numbers with the new counting: encounters, every ending of a fight, true victories, the median, the long
   fights and the fixed boss fights (section 2, items 1 to 3). Every other section takes its own "before" just ahead of
   its work, from the table under "What every item must meet", since the game will have changed by then.
3. **Being understood** (section 1): the three wrong answers, the sleep's refusal before any time passes among them; no
   time for a line that wasn't understood, in both places that spend it; the mark for a second act, then saying and
   offering it.
4. **Early fights, first half:** the opening weapon, with the code and the kits it needs, and the word on a fight going
   nowhere (section 2, items 4 and 5).
5. **Small fixes** that fight tactics doesn't touch: the undone turn that is still told (section 5, item 2; it needs a
   document version), the sick hero, companions' food and water, what a post is.
6. **When fight tactics merges:** take the combat baseline again, and the intent one, since it changes the prompt's
   orders. Then tune early fights and do the companions' orders (section 6, items 1 and 2), and run the full intent
   measurement once more, because "hang back" changes the prompt. Combat numbers from before the merge aren't compared
   with those after it.
7. **The storytelling** (section 5), measured before and after: pronouns, who can be reached and when, repeated details.
8. **Money and progress** (sections 3 and 4), measured with professions in and the three ways of spending, then changed;
   family help with its own test.
9. **Resistance work** (section 7), the largest single piece.

**What a campaign must newly keep.** Nine things:
- the last thing the hero ate, and when (section 1);
- the round a fight was last said to be going nowhere (2), which ends with the fight;
- the day each person last gave food, and the day they last gave a bed (3);
- the new goods on the stalls (3);
- the turns left behind, and the place of each telling (5);
- each person's pronouns (5);
- that the party was warned of low supplies (6);
- the hero's promise to fight in a rising, and the weeks paid for (7).

Resistance work may add more, which its own design settles. By `AGENTS.md` each is a new
document version with its upgrade, even where the field may be empty. Those built together can share one. The upgrade
stocks the new goods and invents nothing else: an older campaign's earlier tellings have no place, and its people no
stated pronouns.

**Work already under way.** Two other branches are on the owner's machine only and never pushed, so a reviewer reading
the remote won't find them. `rpg-fight-tactics` is at `4f335d0ec2`, with all nine steps of its design built and its
review going on. It is 69 commits behind `main`. Its document version, 73, is taken, so it takes 76, and its intent
prompt is 43 against 59 on `main`. Expect a long merge. `rpg-perks` builds the perks and styles plan. The build of this
note is on `rpg-after-vesper` and takes the document versions from 77; whoever merges last renumbers. It
merged last, and took 81.

## The owner's decisions

All eight were decided on 2026-12-24, each as recommended. The letters are those the earlier drafts and reviews used.

| | Question | Decided |
|---|---|---|
| Q-1077 (A) | Outside fights, may one line do two acts? | For now, no: say what was left and offer it as one press. Doing safe pairs in one go gets its own design first. In a fight it stays one action, as decided |
| Q-1078 (B) | How does the balance measure count a foe who got away? | As an encounter *resolved favourably*, a new figure that the early target is judged on. Fights in which a blow was struck are counted apart, each ending on its own, and talking down or paying a toll is never one of them. Fights won stay true victories, and the hero getting away is never favourable. Rewards, experience and quests don't change |
| Q-1079 (C) | How hard should a poor hero's first days be? | Tight but possible. At normal prices a day's work buys a day's food and a cheap shared bed; at high prices it buys coarse food, and the hero may have to sleep rough or at a relative's. A sure bed at high prices as well would need higher wages everywhere |
| Q-1080 (D) | Which model must the game read and tell well on? | Both on Claude Haiku at low effort, which the playtest used and the reading is measured on today (the storytelling was last measured on Sonnet). A model the owner plays on besides must pass as well; none has been named. Each result is kept with the model's exact id, its provider and its effort |
| Q-1081 (E) | Do new systems wait? | Yes: finish fight tactics, then start building nothing new until sections 1 and 2 are done |
| Q-1082 (F) | May good work for a crew stand in for an introduction? | Yes, five jobs completed for that crew, beside the 75 trust. It changes the guilds and fixers design |
| Q-1083 (G) | When the points left can't pay for a blow, does "I keep fighting" end the turn? | Yes, and it does only that: the foes act, a new turn begins, and the account says so. It never strikes and then ends the turn, so one line is still one action (Q-653). Only a lack of points counts: an empty weapon still answers "reload" and a foe out of reach "close in", unless the points left can't pay for that either: then the turn ends as well. "I strike twice" doesn't end the turn. The setting that ends a turn "when I can't strike again" stays: it follows a line that struck, and this is for one that couldn't |
| Q-1084 (H) | A companion told to hold back is attacked. Do they strike back? | Only at whoever attacked them, and only in reach. Where they stand is a rule of its own: away from the foes, chasing nobody. The role that holds back already does both on the fight tactics branch |

The two that were still open, both in section 4, were decided the same day, each as recommended:
- the target for rank 4, with its first values, which is also Q-1056 of the perks and styles plan;
- practice carries over up to two waiting ranks, which is Q-1049 of that plan.

## Left out on purpose

- **Turn overhead** misses its goals (204 ms against 150 at 1 MB, and 37 database statements against 20). It is tracked
  in [current-state.md](current-state.md), and was not what slowed play: a turn took 11 to 60 seconds, mostly the model.
- **Not played:** wearing a dress at a guarded door, and freeing a captive.
- **Smaller faults** are in the report under [Noted, not changed](playtest-vesper-9-2026-12-22.md#noted-not-changed).

## Questions for the next reviewer

1. Is each item under the right kind (missing, poorly told, may not work as designed)?
2. Does any proposal break a settled decision (roadmap, section 7) or a rule in `AGENTS.md`?
3. Is any "Done when" too easy to meet without the game getting better?
4. Are the first values right to start from: the target for rank 4, its 2,500 turns and the three orders of spending,
   the ambush's quarter, the 20 boss fights, one and two days' supplies?
