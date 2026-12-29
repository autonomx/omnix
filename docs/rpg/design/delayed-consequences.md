# Delayed consequences: what the hero did comes back some days later, and says why

Status: **eleventh draft, 2026-12-21; decided; all three steps built 2026-12-22**, on `main` since the same day
(document version 69, migration 0236; what is owed is in [current-state.md](../current-state.md)). It takes in six forwarded reviews and an agent's reviews
of the fourth to seventh, tenth and eleventh drafts against the code. The agent is satisfied with all three steps as of
this draft. The last two forwarded reviews approved the design with a few corrections, which are in here. What each said
and what was done is in
[delayed-consequences-reviews.md](delayed-consequences-reviews.md). Checked against `main` at document version 67 by
reading the code; nothing here was run. The owner decided every question in section 11 as recommended on 2026-12-21, and
asked for it to be built at once, so it doesn't wait for the other two branches (Q-876).

The owner asked on 2026-12-21 whether the game has a consequence system, or a delayed one. The answer was: consequences,
yes; delayed ones, only inside some systems, each with its own clock. Nothing general says "you did this, so that
happens in a week". This note adds it.

**The heart of it: a delayed consequence is a delayed *fact*.** The engine already turns a world fact into prices,
closed doors, moved people, standing, new quests and rising pressures. So nothing new has to learn to wait. The fact
waits, and on its day it lands as any fact does.

**The rule every plan keeps holds here too: code decides what happens; the model never decides.** Which facts wait, for
how long and what stops them is data an author wrote, or a proposal the rules checked.

## 0. Why: what the engine has today

Functions are named rather than lines, since lines move.

| What | Where | What it doesn't do |
|---|---|---|
| **World facts and their effects:** a quest's way or ending writes a fact, and effects hold on it (price, free offer, closed seller, a place's line, where someone is, standing, a quest opened or closed, a pressure) | `consequences` and `fact_effects` in `rules/consequences.py` | The fact is written on the turn. Only a free offer has a length in days (`waive.days`), and that ends an effect; nothing starts late. |
| **People's goals:** a beat may wait on a fact and set another | `daily_beats` in `rules/routines.py` | The nearest thing today. It needs a person with a goal, its `after_day` counts from the campaign's start and not from the deed, and it comes by a daily chance, so nobody can say "in about a week". |
| **Story threads' clocks** | `rules/arc/clock.py` | They move a thread, not one deed's result. |
| **Reports, hush money, word, kin's news, loans, revenge** | `rules/crime/tick.py`, `rules/word/`, `rules/family/news.py`, `rules/economy/credit.py`, `rules/undertakings/kinds/revenge.py` | Each owns its own delay, and rightly. None can carry a one-off an author thinks of. |
| **The game master** is asked to "bring a past choice back" | `narration/game_master/direction_call.py`, `fold_fact` | It can only do so now, and nothing checks that the choice was ever made. |

Three things are missing:

1. **A wait** on a fact, counted from the deed.
2. **A way to stop it**, so that acting in time matters.
3. **The link back.** "What has changed" shows that bread is dear. It never says it is because of what you signed.

A fourth lies beside them: **ordinary deeds write no fact.** Facts come from quests, stories, beats and the game master.
Letting a beaten man go is remembered by people and told as word, but an author can't hang anything on it.

## 1. What the player sees

These are examples, not content of any bundle.

- You sign the miller's charter. The clerk blots it and says, "They'll feel this by harvest." Eight days later, in the
  market: *Bread has gone up in Oxmere.* In the journal, under **What has changed**: *Bread has gone up in Oxmere. You
  signed the miller's charter.*
- You sign it, then bring the grain barge through on the fifth day. The eighth day comes and bread costs what it did.
- You are three days up the road when it happens. You don't know until someone tells you, there or back in Oxmere.
- You let Harn go. Two weeks later there is a job on offer that wasn't there before, and Harn is the one offering it.
- Harn dies in the meantime. Nothing comes of it, and nobody mentions a debt from a dead man.

The player never sees a list of what is coming. A hint, when the author wrote one, is told as a line in the scene.

## 2. Principles

1. **One mechanism.** A later fact and the effects that already exist. No second set of effects.
2. **It lands once, or not at all.** Never twice, never half.
3. **It can be stopped,** wherever that makes sense.
4. **The newest deed about a fact wins.** What counts is when something was done, not when its result arrives.
5. **It says why, to the hero.** Every later fact carries its cause, in the author's words. The world's people hear what
   changed, not why.
6. **The world changes on the day; the hero learns of it as they learn anything:** by being there or by word.
7. **What is waiting is never shown,** to the player, the narrator or the game master (who sees only its own): not the
   row, not its day, not that it is sure to come. A hint is something else, a line the author wrote for the scene of the
   deed.
8. **What owns a clock keeps it.** Crime, word, kin's news, loans and revenge don't move here.

## 3. The later fact

An author writes it where facts are written today, in `sets` (`FactWrite` in
`genesis/worlds/world_play_sections.py`), with new fields. This is a price that rises and falls again:

```json
[{"id": "bread_dear", "fact": "oxmere_bread", "value": "dear",
  "told": "Bread has gone up in Oxmere.",
  "after_days": [7, 10],
  "because": "You signed the miller's charter.",
  "hint": "The clerk blots it. \"They'll feel this by harvest.\"",
  "unless": {"grain_barge": "through"},
  "told_at": ["oxmere_market"]},
 {"id": "bread_usual", "fact": "oxmere_bread", "value": "usual",
  "told": "Bread has come back down in Oxmere.",
  "after_days": 30,
  "because": "The miller's charter has run out.",
  "told_at": ["oxmere_market"]}]
```

| Field | Meaning |
|---|---|
| `after_days` | A number of calendar days, or a least and a most. From 1 to 120 (Q-866). Without it the row is written at once, as today, and the others below may not be given. |
| `id` | **Required** with `after_days`. The author's name for the row, once in its source (Q-877). |
| `told` | **Required** with `after_days` (Q-896). The line the hero hears, as today, to 400 characters, which is what the chronicle keeps. |
| `told_at` | **Required** with `after_days` (Q-896). Exactly one of two: a list of 1 to 6 place ids, where it is told on the day and from where word carries it; or the word `"hero"`, for what comes to the hero wherever they are. One place is still a list. A bare place id or an empty list is refused, never corrected. |
| `because` | **Required** with `after_days`. The cause, one line, to 300 characters (Q-867). For the hero's own record; never part of the news (Q-889). |
| `silent` | `true` for a row the hero is not to hear of. It takes the place of the three above, which may then not be given. |
| `hint` | Optional. A foreshadowing line, told on the turn of the deed as part of its scene. Not on a beat's row, which has no scene. |
| `unless` | Optional. Facts and values. If **any** of them holds as the day begins, the row is dropped. It is looked at then and only then (Q-888). |
| `needs_alive` | Optional. A person it depends on. If they are dead on the day, it is dropped. |

A row without `after_days` works exactly as it does now, so no bundle changes. The `told_to` such a row may have, how
far off its word still teaches the fact, is refused on a later row (see "How the hero learns").

**The author always says how the hero learns of it.** There is no default, so nothing leaks because a field was
forgotten. `"hero"` means the hero knows on the day, wherever they are: a man who looks for them, a letter, a debt
called in. A thing that happens in a place names the place. What someone does in private, and nobody would tell of, is
`silent`.

**A silent row changes the world and not what the hero knows.** It lands with no line, no word and no chronicle entry:

- The fact's row takes the new value, with an **empty** line and cause. The old line never stays on the new value.
- If the hero knew the old value, that is what they go on knowing, and the journal shows it as before.
- What hangs on the fact works from that day, so the hero may notice a closed door. Nothing in the page or the
  narrator's prompt explains it: the narrator is given what the hero knows, not the silent fact.

**How to write the lines.** The hero may hear `told` days late, and the journal shows it for as long as it holds. So it
should be true both ways: "Bread has gone up in Oxmere", not "Bread went up this morning". `because` is something the
hero may know once they know the fact. On a quest it is their own deed. On a person's beat it may be something they
never saw, so the author writes only what the hero could have put together.

### Making one

When a quest's way, a finished quest or a person's beat writes its facts, each row with `after_days` becomes a
**pending row** instead of a `FactSet`.

- **Two names, for two things.** The **source** is what happened: a quest's step, a finished quest, a beat. It has an
  address today (`millers_charter:sign`), and no rule lets one happen twice in a campaign, so the address names the one
  time it did. The **row's id** is one result of it: the address, `#`, and the author's `id`, as in
  `millers_charter:sign#bread_dear`. One source may have many rows, also about one fact.
- **Its day** is a number of days, drawn once by a roll seeded by the campaign and the row's id, and kept. Two rows
  about one fact therefore draw their own days, and loading, rewinding or playing the turn again gives the same ones.
- **It is due on a day, not at an hour:** the day it was written plus the days drawn. A day is the clock's minutes
  divided by 1440, as everywhere in the engine. It lands at the midnight that begins the day it is due, and a row is
  due when that day is the one now beginning, or an earlier one.
- **These are calendar days, not periods of 24 hours.** After a deed at 23:59, `"after_days": 1` lands a minute later.
  An author who wants at least one full day between them writes 2.
- **The day it was written** is the clock's day when the deed is written, and a turn writes the hero's deeds at its end,
  after its time has passed. A turn that runs past midnight counts from the new day. A beat's row counts from the day
  whose turn-over brought the beat, and that of a beat the game master brought forward (`fold_beat`) from the clock's
  day when it is folded in.
- **It takes the next order number** (below), and keeps it when it lands.
- **An id is made once in a campaign.** The state keeps the ids it has made, also after they landed or were dropped,
  and the reducer leaves out a second one. This is a safety net: the quest rules complete nothing twice, but only the
  beats are guarded in the reducer too. A source that is meant to repeat needs a way for its author
  to say so, and then each time has its own address (Q-881).
- **A row that waits is in no word yet.** A beat's word lists every fact the beat sets (`facts_told` in `advance`). Its
  later rows must be left out of that list, or the word would carry news of something that hasn't happened.
- **What the fact is worth now doesn't matter here.** It is looked at on the day. The first draft skipped a row whose
  value held already, which would have thrown `usual` away at the signing and left bread dear for ever.

### The newest deed wins

**Every write about a fact takes the next number from one counter in the campaign,** its *order*. It doesn't matter
whether the fact is written now or is to come later. The reducer gives the number as it applies the change, so it
follows the order in which things are committed, never the order of ids in the document. A higher number is a newer
deed. A later fact lands with the number it got on the day of the deed, not a new one.

**A fact's row keeps two of these numbers:**

- `order`, its **order**: the last deed about it. This settles which deed wins.
- `value_order`, its **value's order**: the deed that made the value what it is. It changes only when the value does.
  This settles what old news still teaches (see "How the hero learns").

A number is enough, and no minute is needed: turns are committed one after another, and a long turn runs its days in
order. That one comparison settles every case, and nothing has to be tracked in between:

| Case | What happens |
|---|---|
| You sign the charter. Later another quest makes bread cheap, and a third puts it back to usual. The charter's day comes. | The fact has a higher number, so the charter's row is dropped, though the value looks untouched. |
| You sign the charter. On day 3 something else writes `usual`, which it is already. | The same: the write changes nothing you can see, but it counts. The charter's row is dropped (Q-887). |
| Deed A, on day 1, lands on day 10. Deed B, on day 3, lands on day 20. | Both land. B is newer, so A's landing doesn't cancel it. |
| Deed A, on day 1, lands on day 20. Deed B, on day 3, lands on day 10. | Only B lands. An older deed never undoes a newer one. |
| Both are due on the same day. | The newer deed lands and the other is dropped. |
| Two deeds in one minute, or one turn. | The one committed later is the newer. |
| `dear` and then `usual` from one source | Both land. The second has the higher number. |
| A person's beat writes the fact on the day a row lands. | The row lands, then the beat's write stands. The beat happened that day; the deed is older. |

A proposal of the game master's that is refused is no deed and takes no number. A fact written before this feature has
none and counts as oldest.

### Writing the value that holds already

**Such a write is a claim, whoever makes it:** a quest, an ending, a failed check, a beat, a thread's clock, the game
master's additions or a landing. It raises `order` and leaves `value_order`, `source`, the line and the cause with the
deed that really changed the value. No effect fires and no line is said again.

Today each writer does it its own way. A quest's write replaces the whole row and says its line again, though nothing
changed. A beat's is left out (`advance` in `rules/routines.py`, "not again"), so it wouldn't count as a newer deed. And
`source` matters: a sleeping story thread reads it to learn who woke it (`_waking_source` in `rules/arc/turn.py`), so a
write that changed nothing must not take it over.

Two things a claim may still do:

- **Teach the hero.** If the hero did it themselves, or the row says `"hero"`, and they didn't know the fact **as it
  is**, they know it now, as it is, and its line is said once. What they knew before is dropped. A hero who believes
  the guild is friendly, when a silent row has made it hostile, doesn't know the fact as it is, though its row says
  `known`. If the fact has a landing's word they haven't heard, the claim counts as hearing it (`WordHeard`), or the
  chronicle would go on hiding what the journal shows. The word meant is the one whose `fact_order_at_creation` is at
  or above the fact's `value_order`. Its `line` stays empty, since the fact's own line is said already. Its `how` is a
  new value, `"own_deed"`: `"there"` would make the chronicle say the hero saw the landing. Its `band` is `"here"` and
  `named` is true, since the hero knows the fact exactly; with less, someone could tell it to them later as news.
- **Give a line to a fact that has none,** because a silent row or an addition set it. The fact takes the claim's line
  and cause, and it is told as its author says. Otherwise a later word would teach a fact with an empty line.

"The hero did it themselves" is what the write's `known` flag says today: a quest's write has it, a beat's doesn't. A
thread's clock has it too (`rules/arc/clock.py`), since its line is told to the hero. The reducer goes by the flag.
`consequences` says a claim's line, as it does for the facts it writes; for a landing's claim, the landing does.

A claim is a change of its own, `FactClaimed`, made by the helper of section 4. It isn't a `FactSet`, because several
rules read each `FactSet` of a turn as news: `meaningful` in `rules/direction.py` counts it as an event, and
`lever_pulls` in `rules/pressures.py` moves a pressure by it. Those writers of section 4 that have no rows of `sets`
make their claims through the helper too. The helper may judge by a picture that an earlier change of the same turn has
made old, so **the reducer applies the same rule** to a `FactSet` whose value holds when it gets there. Such a `FactSet`
is still in the turn's list, so both readers skip one that changed nothing. `lever_pulls` goes by the picture its own
pass starts from (see "Effects on the day"), carried forward write by write through the pass's list, so that two real
changes of one fact in one pass both count. `meaningful` goes by the facts before the turn. It doesn't have them today,
so the turn hands it the first picture, through `pace_tracked` and `tracked`. It also skips a landing the hero doesn't
hear of.

### Landing

At a day's turn-over (`_turn_over` in `session/turn/world_tick.py`), **first, before `daily_beats`,** so that a beat
waiting on the fact can come the same day. Rows due are taken **from the highest order to the lowest**, so when two are
about one fact the older finds the newer there and is dropped, and lands after all if the newer was stopped. For each:

1. A fact in `unless` holds: **dropped**.
2. The person in `needs_alive` is dead: **dropped**.
3. The fact has a higher order than the row: **dropped**.
4. The fact holds with this value already: a `FactClaimed` with the row's order, by the rule above. No effect fires,
   since nothing changed.
5. Otherwise it **lands**: a `FactSet` with the row's source, cause and order.

**The first two are read from the world as the turn-over starts,** one picture for all the day's rows, so one landing
can't stop another. The third and fourth are read as the landing goes.

**Stopped means the condition holds when the day begins.** One that came to hold on day 5 and was undone on day 6 stops
nothing on day 7. That suits facts that stay, such as a barge that came through. An author who wants "once is enough"
uses a fact that nothing takes back. A turn's own deeds are written when the turn ends, so a turn that runs past the
midnight is too late to stop what landed at it.

**A dropped row takes the later rows of its source about the same fact with it:** all of them, whatever day each is due,
and whichever of the three reasons dropped it. If the barge came through and bread never rose, nobody is told on day 30
that it has come back down. Rows of the same source about other facts stay. A row that only claims was not dropped, so
its later rows stay too.

**Alive means alive then too.** Of what the turn-over runs, only age kills (`family_day`, once a season), and it comes
after the landing. The disease plan lets nobody die of illness in its first version. So someone who dies that day still
brings the consequence about, and someone who died the day before doesn't. A beat may still come on a day a row was
dropped, if its own condition holds.

### Effects on the day

- **Lasting effects** (price, closed, place, whereabouts) are read from the facts, so they hold from that day.
- **One-time effects** (standing, a quest opened or closed, a pressure, the start of a free offer) fire **on that day
  too,** right after the landing and before the beats, also on a long journey (Q-868).

Today one-time effects fire only at the end of the turn, on what the facts are by then. A standing that falls on day 7
and rises on day 25 of one journey would lose its first half. The first draft accepted that; it was wrong.

The second part needs a small change to `consequences`. It works out what is new by leaving out every fact the turn has
written, so a fact settled on day 7 would fire again when the turn ends. Instead each pass compares **the facts as the
pass before left them** with the facts now. `fact_effect_pulls` in `rules/pressures.py` does half of this already with
`held_before`, and must use the same picture. A fact written again with the value it had then moves no standing, which
is already the rule for pressures.

**The first picture is the facts as the turn found them,** before the proposals folded in at its load and before the
hero's action. `fold_at_load` (`session/turn/proposals.py`) takes it before it folds, and hands it over with its record;
a turn that folds nothing takes the facts of the campaign as loaded. A pass needs two things: the picture that the pass
before left, and the list of changes since. So `world_tick` is given the first picture and the turn's changes so far,
and returns the picture its last pass left and the changes since that pass. Both its callers in `session/turn/run.py`
(a turn, and `run_world_tick_turn` when time passes alone) give those to the pass at the end. When no day turned, that
is the only pass, with the first picture and all the changes. **Only the fact effects and the `fact:` levers read these
shorter lists.** Every other step at the end (quests, the word and the party's view of the deeds, the other levers)
still gets the whole turn's list, or the deeds of a turn that crosses a midnight would be lost.

**The pass at the end runs whichever way the turn went,** except for a rewind (below). When the action was refused or
came to nothing, `turn_consequences` is called today only if something was folded in, and gets only that. It must get
the tick's changes too, and be called for those alone, still with `player=False`. If days pass on such a turn they are
days like any other, and what landed or came by a beat on them must not lose its effects. `consequences` and
`fact_effect_pulls` both stop early when the list holds no `FactSet`; the comparison of the pictures takes that place.

**A day's pass runs the fact effects and the `fact:` levers, and nothing else.** Writing the hero's own facts and using
up waivers stay at the end of the turn, once. `lever_pulls` does more in one function: levers for creatures felled and
quests done, and the hunts others took. Those stay at the end, so it is split. Its `fact:` levers read the list of
changes, so each pass sees only its own and none pulls twice.

**A fact may change and change back before a pass,** as when the load folds in one value and the hero's deed writes
another. The two ends are then the same, and comparing them alone would lose what the first value led to. So a pass
walks its list of changes and parts it wherever a fact that has changed in it changes again. What the first part led to
comes first, and the second is judged by the world with that in it, so a quest the first value opened is there for the
second to close. The facts a deed writes together, each once, stay one part. A line is said only if the hero knew the
fact as it was in its own part.

**One more pass closes the turn-over,** since steps after the beats may write facts too. With no fact changed since the
last one, a pass does nothing.

**All of this is one contract, kept in one place.** The picture and the list of changes since it are one small object,
made in `rules/later.py`. The load makes it, the turn and the tick write their changes to it, and only its own function
runs a pass. No caller in `run.py` or `world_tick.py` picks a list or a picture for itself. The order is always this:

1. The facts as the turn found them: the first picture.
2. The proposals folded in at the load.
3. What the hero's action did, and what the turn's hours did to their body.
4. Each midnight crossed: the landings, a pass, each beat with a pass after it, the rest of the turn-over, a pass.
5. The turn's end: the hero's own facts and what else the turn led to, with the last pass among them.

Two functions run a turn, `run_planned_turn` and `run_world_tick_turn`, and these are all the ways through them:

| The turn | 2 | 3 | 4 | 5 |
|---|---|---|---|---|
| the action worked | yes | yes | if a midnight was crossed | all of it |
| refused, or nothing done in the world | yes | only its hours, if it took any | if a midnight was crossed | with `player=False`, if anything was written in 2 to 4 |
| time passes alone | yes | only its hours | if a midnight was crossed | with `player=False` |
| a rewind | no | the earlier game is put back | no | no pass |
| not committed | nothing is kept, and the next turn starts again from 1 | | | |

A pass that finds no fact changed does nothing, so it is safe to run on every way but a rewind. A rewind is a committed
turn whose one change puts a whole earlier game back (`RevisionRestored`), and the effects its facts had are in that
game already. Comparing it with the picture from before would find facts that "changed", and standing, quests and
pressures would move a second time. So a rewind runs no pass, and the turn after it takes its first picture from the
game put back.

The day's landings are one moment, with one pass of effects after them. No fact can change twice among them, so nothing
is lost by that.

People's beats have the same fault on long journeys today (Q-886).

**Beats need more, since two on one day may change the same fact** (Q-894). `daily_beats` works out a whole day's beats
from one picture and folds them together. Two things go wrong:

- One beat makes the guild angry and the next makes it calm. A single pass afterwards sees only calm, and the anger's
  effects never happened.
- Today it is worse. `advance` leaves out a write of the value that holds, and looks for it in the picture from before
  both beats. The guild was calm then, so the second write is left out **and the guild stays angry**.

So a day runs **one step at a time**:

> the landings → their effects → the first beat → its effects → the second beat → its effects → and so on → the rest
> of the turn-over → its effects

Each beat is judged by the whole world as the one before it and its effects left it, not only by the facts: a quest that
has just opened or closed counts, and so does a pressure that has just moved. `_windows` in
`session/turn/world_tick.py` already works like that. The order of the goals, the chances and the day's allowances stay
as they are.

### How the hero learns

**With `"told_at": "hero"`** the fact is known and its line is said on that turn. `consequences` says no line for a
fact the tick wrote, so the landing says it, once.

**With places** it lands unknown, as a beat's fact does, and its line becomes a word through `told` in
`rules/word/records.py`: heard at once by a hero who is there, carried on by the road otherwise, and known when heard.
No new way of learning is made.

- **Whoever hears the line knows the fact.** A beat's word teaches its fact only as far as `told_to` says, `near` when
  it says nothing (`facts_carried` in `rules/word/telling.py`). Farther off, the hero hears the line and learns nothing,
  and the chronicle would show what the journal doesn't. A landing's word therefore carries its fact at every distance.
- **On the road the hero is nowhere.** A journey's days run with the hero already standing where they will arrive. A
  landing, or a beat, on a day before the arrival would be heard at once, days too early. Before the journey's end
  (`road_until`, which `_windows` has and `_turn_over` must be given) no place counts as the hero's. `"hero"` reaches
  them on the road too. Beats have this fault today (Q-886).
- **Arriving is not hearing.** Nothing in the game tells a hero a town's news because they came into it. They ask for
  it, pay for it, overhear it, or a traveller or a messenger brings it. A landing's word waits for one of those like
  any other (Q-897).
- **A landing's word is kept while its fact holds and the hero doesn't know it.** Unheard word is dropped 60 days after
  it last arrived somewhere (`_dropped` in `rules/word/day.py`). The hero could then never learn what their own deed
  did. That function already keeps some words for as long as they are in force, and this is one more. The test is by
  order, not by value: the word is kept while its `fact_order_at_creation` is at or above the fact's `value_order` now
  (both are explained below) and the hero doesn't know the fact as it is. After `usual`, `dear` and `usual` again, the
  word of the first `usual` tells a value that holds, but not the change that made it so, and it is dropped as other
  words are. `value_order` only rises, so a word that has lost this protection never gets it back. A word from before
  this feature has no such number and isn't kept by this rule.

**A word tells the line, never the cause.** Oxmere knows that bread has gone up. It doesn't know what you signed.
The cause goes into the hero's own journal and chronicle when they learn the fact. No telling of the word says it, no
witness remembers it, and it is in no other person's prompt (Q-889).

Two leaks have to be closed for that, both found in the code:

- **A change would be known before it is heard.** The reducer keeps a fact *known* once the hero knew any value of it.
  Bread that comes back down would show in the journal at once, three towns away.
- **Old word would teach the new value.** `FactLearned` names a fact and no value, so hearing old news of dear bread
  after the price fell would reveal the fall.

**So there are two views of a fact: what is so, and what the hero knows.** When a known fact changes unheard, its row
keeps the value, line, cause and `value_order` **the hero last knew**. A word about a fact carries the value, the line,
the cause (for the journal only) and `fact_order_at_creation`: the fact's `order` as it stood when the word was made. It
is copied once and never changes, whatever happens to the fact afterwards. On hearing the word, **orders are compared,
never values** (Q-893), and the first line that fits holds:

| | `fact_order_at_creation` is | What the hero then knows |
|---|---|---|
| 1 | at or above the fact's `value_order` now: the value it tells has held ever since | the fact as it is |
| 2 | above the `value_order` they last knew, or they knew nothing | what the word tells, though it is no longer so, or not without a break |
| 3 | anything else | what they knew |

In the second case the word's number becomes the `value_order` they last knew, so that the next word is measured by it.

The value alone would not do. Bread is `usual`, then `dear`, then `usual` again, and the hero knows it is dear. Now an
old word of the first `usual` reaches them. Its value holds, but it is news from before the rise, so it must not tell
them that bread has come back down. Nor would the fact's `order` now do in place of its `value_order`: a claim raises
it, and a word that is still true would then look old.

**The reducer writes the word's part,** since only it knows the numbers. As it applies `WordMade`, it copies the value,
line, cause and order from the fact's row as it then stands, so a fact is always written before the word that tells of
it. The landing folds its `FactSet` first and makes the word from the world after it. For a fact with no row the reducer
copies nothing, and the word teaches nothing of it.

`FactLearned` names the word it came by, and the reducer teaches what that word tells. Without a word, for a hero who
was there, it teaches what is so. `hear` in `rules/word/records.py` has two checks today. It skips a fact the hero
knows: that one goes, and the reducer decides. It skips a fact with no row: that one stays, since the reducer rejects
a `FactLearned` about one.

A word from before this feature has no number and no value. It teaches the fact only if the fact's value hasn't changed
since the upgrade.

**One function gives the hero's view,** `facts_as_known`, in `foundation/state/`, where the reducer can use it too.
All who show or tell what the hero knows use it: the journal (the reducer's `_show_what_has_changed` and
`what_has_changed`, which the epilogue reads), `narration/lore_links.py` and `narration/game_master/panel.py`. Nothing
that shows or tells reads `known` for itself. The rules, and the game master's own planning, go on reading what is so.

**A second function says whether they know it as it is,** `known_as_it_is`, beside the first. `known` alone can't: it
stays true when a known fact changes unheard. The orders tell:

| The `value_order` the hero last knew | They know |
|---|---|
| the same as the fact's | the fact as it is |
| lower | what it was, or what it was before it came back to the same value |
| none | nothing of it |

A second change they don't hear of leaves what they last knew as it was. Everything here that asks "does the hero know
the fact" asks this function: a claim, the keeping of a word, what an effect says of itself, the turn's report,
`meaningful`, and the game master's `because_of`.

Beats have the first leak today (Q-885).

**What an effect says of itself** ("The guild now regards you warily.") is said on the day only if the hero knows the
fact, and all of them if it waits on several. Otherwise it isn't said, and the fact's own line tells it in time. **The
reason for a price** keeps this rule too. `price_factor` and `waived` give the effect's `why`, and the seller says it
with the price. The price is what it is, but its reason would tell of a fact the hero hasn't heard. For `price_factor`
it is left out until they have. For `waived` it can't be, since an empty reason there means "not free": the default,
"it is on the house", stands in for it. A place's line (`place_lines`) is different: it is what the hero sees, standing
there.

There are two exceptions. **A group's standing** moves on the day: the page shows the new band at once, and the group's
people act on it. The hero sees that something changed and not why. Holding the number back would need a second
standing beside the true one, for little gain. **A quest that opens or closes** shows in the quest log, so its line is
said. An author who hangs a quest on a fact that is told at places, or silent, is warned at release, since the log
would tell before the word does. The line of a pressure ("it grows worse") keeps the same rule when a fact moved it, by
a `fact:` lever or by `fact_effect_pulls`.

**The turn's report must not tell either.** It lists the turn's changes for the page (`applied_changes` in
`narration/presentation/turn_outcome.py`), so what is unheard would leave by that door:

- `LaterFactSet` and `LaterFactSettled` go into `HIDDEN` (`rules/undertakings/view.py`), which keeps a change out.
- A `FactSet` or `FactClaimed` the hero doesn't know goes out without value, line or cause. `public_change` in
  `rules/quest/story.py` does that today, but only for a model's story and a story thread.
- A `WordMade` goes out without what the reducer added to its facts. One that carries a fact and that the hero hasn't
  heard is left out, since its text is the fact's line and its id holds the row's. That holds for a beat's word too.
- A `StandingChanged` goes out without its `source` when it comes from a fact the hero doesn't know as it is.
- A `RevisionRestored` goes out with an empty `document`. That is the whole earlier game, and it goes out with it today;
  with this plan it would hold every row that waits.

### The link back

The fact's row keeps `because`. "What has changed" shows the line and then the cause, both from the hero's view above.
The page needs no change, since it shows lines of text.

A turn that brings the news tells the cause straight after it ("You know why: ..."), whatever else the turn had to say
(`later.beside_their_news`): said last, it read as the reason for the line before it. When the turn didn't tell the news
itself, the cause comes with it. A quest that is a cause is told as what the hero did: "You finished "The Lost Lamp"."

**The chronicle** records no facts today. A later fact with a line gets an entry, with its cause (Q-869). The chronicle
already does what this needs: it stores a thing under the day it happened, tied to its word, and `known` shows it only
once the hero has heard that word. So the entry is stored on the landing and **stays hidden until the hero learns of
it**. Then it stands under the day it happened. The day they heard it is kept with the word. The word's own entry is
left out, as politics does, or the same news would stand there twice. So an entry is shown in one of two ways:

| Landing | The entry | Shown |
|---|---|---|
| told at places | holds the id of the landing's word | once the hero has heard that word |
| told to `"hero"` | marked `witnessed`, with no word id | at once |

No word is made up to carry the second kind. It needs no other name of its own either: an entry is already told apart
by its turn and its place in that turn, and a row lands once. A silent row has no entry, and neither has a claim, since
nothing in the world changed. When the campaign has ended the whole chronicle opens, as it does today.

It needs four things the chronicle doesn't have:

- **A place of its own for the cause.** An entry is one text, cut at 400 characters. With the cause inside it, the cause
  would go to the game master too, since `chronicle_digest.py` puts those texts into its prompts. So the table gets a
  column, by a forward migration. The journal's view shows it with an entry the hero knows; the digest leaves it out;
  a campaign's export and import carry it.
- **A kind for a fact.** `_KINDS` in `rpg_chronicle_repository.py` drops a row of a kind it doesn't list.
- **The landing's own day,** not the day the turn ends on.
- **The id of the landing's word,** when it has one, so that hearing that word shows the entry.

## 4. Where a later fact may start

Five places build a `FactSet` from rows of `sets` today:

| Place | Where | First version |
|---|---|---|
| A quest's way, and a finished quest | `facts_written`, `rules/consequences.py` | yes |
| A beat of a person's goal | `advance`, `rules/routines.py` | yes, when an author wrote it |
| A story's failed check (`on_failure`) | `_failed_forward`, `rules/quest/progress.py` | no |
| A story's ending | `ending_changes`, `rules/quest/story.py` | no |
| A thing the game master adds | `rules/inventions.py` | no |

They should all go through **one helper** that sorts a row into now, later or a claim. A place left out would write a
later fact at once, silently. A failed check, an ending and an addition may have no later rows yet, but they use the
helper all the same, for claims.

Other writers have no rows of `sets`: a thread's clock (`rules/arc/clock.py`), a waiver that is used up, a quest's own
ending and revealed facts, and the game master's `fold_fact` and `fold_complication`. They have nothing to sort, but
may write a value that holds, so they ask the helper for the change to make, and the reducer keeps the rule in any
case.

**Stories a model writes wait** (Q-870), for two reasons:

- Their packages are checked for endings that can be reached, and a fact that may never come breaks that check.
- The way just taken puts its `sets` into the facts straight away (`rules/quest/progress.py`), so that an ending the
  same turn can read them. A later row would choose an ending by something that hasn't happened.

Until then a package's row with `after_days` must be **refused**. Today `sets` in `rules/quest/story.py` keeps only the
fact, the value and the line, so it would drop the field and write the fact at once.

## 5. Ordinary deeds (step 2)

A new play section, `deed_facts`, lets an author hang facts on what the hero does outside a quest:

```json
{"id": "harn_let_go", "deed": "spared", "who": "harn",
 "sets": [{"id": "harn_owes", "fact": "harn_owes", "after_days": [10, 16], "needs_alive": "harn",
           "because": "You let Harn go.", "told_at": "hero",
           "told": "Harn is looking for you. He has work, and he remembers."}]}
```

With a fact effect that opens Harn's quest on `harn_owes`, the example in section 1 is complete.

The deeds are a closed list (Q-871). Each is one committed change, never a reading of the player's words:

| Deed | What it is | The change |
|---|---|---|
| `spared` | someone who yielded in a fight was let go | `YieldedSettled`, not finished, in a turn with no `EscortChanged` that takes them to the law |
| `killed_yielded` | someone who had yielded was killed | `YieldedSettled`, finished |
| `stole` | a theft or a picked pocket that came off, from a person | `ActCommitted`, `theft` or `pickpocket`, done, whose `victim_id` is a person's |
| `gave` | an item handed over for nothing in return, other than what a quest or the person asked for | `ItemRemoved` with `to_npc`, when that item met no quest step's own `give` condition and no ask of theirs (`AskMet`) in the turn |

The code calls the second `finished` and the third `robbed`. An author would take the first for a finished quest and the
second for a hold-up, so the data uses its own names.

**`spared` is not "bound and taken in".** Someone who yielded and is led off to the law is settled by the same change
(`take_in` in `rules/crime/wanted.py`), with an `EscortChanged` beside it. The word's and the party's readings take that
for sparing today, so the hero is told of as merciful for an arrest. The shared reading below tells the two apart, which
mends that as well.

**`gave` is never a sale or a payment.** Only `give_item` in `rules/interactions/items.py` names who got an item.
Selling, paying, theft and seizure take it without that, and handing stolen goods back to their owner is its own
change. But a quest's hand-over is the same change as a gift. It is left out here (Q-892): the quest's own `sets` are
the place for what follows from it, and otherwise one parcel would count twice. What counts is the item and the step's
condition, not that some step was completed in the turn, since another may have been. An item the person had asked for,
as the price of something, is left out too. Handing kit to a companion counts only when `who` names them.

- `who` is the person the deed was done **to**, or left out for anyone. Left out, it counts the first time only.
  `needs_alive` is the person the consequence depends on. Here both are Harn; they needn't be.
- Each entry works once in a campaign, and `deed:` with its `id` is the source's address.
- It counts whether or not anyone saw. Who *knows* is the word's business.
- The deed is noticed by the same readings `rules/word/deeds.py` and `rules/party/deeds.py` use, so that "spared" can't
  mean two things.

**Someone nobody wrote about** still brings nothing back by this road. The answer for them is an undertaking, the
opposite of `revenge`: a person who was spared or helped, and whose character fits, does the hero a good turn on a later
day. That belongs to [undertakings.md](undertakings.md), which has the people, the days and the warnings for it. It is
left for its own decision (Q-872).

## 6. The game master (step 3)

The game master may already propose a fact (`gm_fact`). It gains three fields rather than a new kind:

- `after_days`, from 2 to 14.
- `because_of`, the id of a fact the hero **knows as it is**, or of a quest that is **finished**. The rules refuse one
  that isn't there, or that has no line. The cause shown is that fact's or quest's own line, so the model can't invent
  a past. The model is shown the facts today without which of them the hero knows (`_state` in
  `narration/game_master/direction_call.py`); that has to be marked, or it would guess.
- `told_at`: `"hero"`, or a list of exactly one place it is shown. It has no silent rows.

| Limit | Value |
|---|---|
| Its later facts waiting at once | 3 (Q-873) |
| Landing in a day | 1. Of those due, the lowest order first, whatever day each was due; the others wait a day. One still waiting 3 days after its day is dropped |
| Counts as one of the day's events | when proposed, as any of its facts does |
| Checks (contradiction, an author's outcome, a secret in its line) | when proposed **and again when it lands**, since the world moves on in between |

It is shown its own waiting rows, so that it doesn't propose one twice. It is never shown the author's.

**Code names each one** (Q-890): `game_master:` and the row's order. The reducer writes the name, since it gives the
order. The model never gives an id. These ids are **not** kept in the list of ids already made: an order is never given
twice, so there is nothing to guard against, and the list would grow for as long as the campaign lasts.

**The same thing isn't proposed twice** (Q-895):

- **One that landed** can't come again. A fact is never taken away, only given another value, and `fold_fact` refuses a
  fact that has any value, the same or another. So no list of landed ones is needed.
- **One that waits** isn't a fact yet, so `fold_fact` doesn't see it. A proposal with the fact or the line of a waiting
  row is refused. When the row is an author's, `authored_outcome` refuses the fact already.
- **Its line under a new name** could come again. A line is refused if a fact the game master wrote has the same one.
  Those lines are on the facts' rows.
- **One that was dropped** leaves nothing behind. Its fact and line are kept for 30 days, and both are refused in that
  time. **That list is never longer than 45.** A row is dropped only when a day turns over, at most 3 wait at once, and
  each waits at least 2 days, so no place among the 3 can give more than 15 dropped rows in 30 days. A proposal that
  was refused leaves nothing here. So a hero who asks for direction again and again, with the clock standing still,
  adds nothing. The list is cleaned when a day turns over, and it needs no limit of its own.
- **Names and lines are compared without case, punctuation or extra spaces,** or a comma would make an old line new. The
  line the player reads stays as it was written.

**What this gives, plainly:** a game master's fact changes no price and opens no quest, because it may not write a fact
an author's effect or quest reads. It is a line, kept, which the narrator and the next direction can build on. The game
master doesn't get to delay an encounter or a quest offer; it is asked again soon enough and can propose one then
(Q-874).

This step changes a prompt. It needs a new version of `rpg.game_master.direction` and the model gate.

## 7. State and owners

| What | Where |
|---|---|
| Pending rows: id, source, fact, value, `told`, `because`, `silent`, `unless`, `needs_alive`, `told_at`, the order, day due | a new section, `simulation_state.later_facts`, by id |
| The next order number; the ids already made from authors' rows; in step 2, the deeds already used; in step 3, the game master's dropped ones | the same section |
| `because`, `order`, `value_order`, and what the hero last knew while a change is unheard | a fact's row; missing on facts from before, where both numbers count as 0 |
| The value and line a word tells of, and `fact_order_at_creation` | the word's own list of facts. The cause is kept there for the hero's journal, in a field no telling reads |

- **Changes:** `LaterFactSet` makes a row. `LaterFactSettled` ends one: landed, claimed or dropped, with the reason.
  `FactClaimed` gives a fact a newer order; it carries a line and cause for a fact that has none, and whether the hero
  learns of it. `FactSet` gains `because`. Both have an order that only a landing gives; without one the reducer takes
  the next. `FactLearned` gains the id of the word it came by. A `WordMade` is given its facts' values, lines, causes
  and orders by the reducer. New changes are also listed in the table of `foundation/state/extract.py`.
- **Owner:** a new module, `rules/later.py`. It holds the helper of section 4 and the day's landing. It goes into
  `TICK_OWNERS`, and in step 2 into `CONSEQUENCE_OWNERS`. The three new changes go into
  `CHANGE_WRITES`, and `FactSet` there gains the counter. The effects stay in
  `rules/consequences.py` and `rules/pressures.py`, called for the day.
- **Order:** the document is walked in JSONB key order, so the landing sorts its rows itself.
- **`deed_facts`** (step 2) is a new play section: it goes into `SECTIONS`, `parse_play_sections`, `PlaySectionsDraft`
  and `_dump` in `genesis/worlds/world_play_sections.py`, into `published_world_setup.py`, and into the editor.
- **Section key:** named once in `foundation/state/sections.py` and `access.py`.
- **Document version:** one more than `main` has when this is merged. `main` is at 67 and the disease branch has already
  taken 68, so the number is chosen at the merge. The upgrade adds the empty section and nothing else.
- **An author's outcomes stay protected:** `authored_outcome` looks through the quests and the fact effects, for what
  they write and what they read. It must look under `unless` too, or the game master could stop an author's
  consequence. It doesn't look at **people's goals at all** today: what their beats write (`sets`) and wait on
  (`when`, `unless`) must be covered, and `deed_facts` in step 2.
- **Rewind and takes:** a rewind must run no pass of effects (section 3). Beyond that they need nothing more than the
  chronicle's rows do today; the rest is all in the document.
- **The size is bounded where the rows are written,** not in play (Q-875). A world may have 200 rows with
  `after_days`, checked at release. A campaign then never has more waiting, nor more ids kept, **because no id is made
  twice** (section 3). Whoever adds a source that repeats must give it a limit of its own in play (Q-881). **So
  nothing the player does is ever refused or lost because a list is full.** The game master's 3 come on top; they are
  proposals, and a fourth is refused. Its dropped ones are at most 45 (section 6), and its ids aren't kept.

**World checks at release**, beside the ones there now. These refuse the world:

- `id` is missing, or another new field is given without `after_days`.
- `told`, `told_at` or `because` is missing on a row that isn't `silent`, or given on one that is.
- **Two rows anywhere in the world have the same full id,** the source's address and the author's `id` together. The
  ways of one step share its address, so an `id` may stand only once among them all.
- `needs_alive` or `told_at` names nobody or nowhere in the world.
- `told_at` is neither the word `"hero"` nor a list of 1 to 6 places. The parser says the same.
- `hint` stands on a beat's row, or `told_to` on a later one.
- Two rows of one `sets` about the same fact could fall on the same day or out of order. The least wait of the second
  must be longer than the most of the first. A row without `after_days` counts as day 0, so it stands before the later
  ones; after one, it would always be the newer deed and the later row would never land.
- `unless` names a fact that nothing in the world writes.
- In step 2, a `deed_facts` entry has a deed that isn't in the list, a `who` who isn't in the world, or another's `id`.
- There are more than 200 rows with `after_days`.

These warn:

- Nothing reads the fact of a `silent` row, so nobody would ever notice it.
- A quest's step waits on a later fact that can come only after the quest's own deadline.
- `"told_at": "hero"` on a price, a closed door, a place's line or a person's whereabouts, or on a person's beat: the
  hero would know of something far away, or private, the moment it happens.
- A quest hung on a fact that is told at places, or is silent (section 3).
- A `silent` row on a price, a closed door, a place's line or a person's whereabouts: the hero meets it unexplained.
- A `silent` row on a fact that another row tells of: the journal would go on showing the old line.

**The editor** offers one choice, "How the hero hears of it": at places, to the hero, or not at all (`silent`). Changing
it empties the fields that no longer apply, so what it saves always has one of the shapes the parser takes.

The new fields go in `rpgPlaySectionFields.ts` (`hint` only where a quest writes facts, not a beat),
`edge/api/web_contracts.py` and the generated contracts. A field left empty is left out of the saved world, as
`told_to` is, so that worlds already published stay the same.

## 8. What the narrator is told

- On the turn of the deed: the `hint`, if there is one, as a line of the scene. **Not** that a row was made.
- When the hero is there or hears of it: the committed line. The cause goes with it marked as what **the hero** knows,
  so that nobody in the scene says it. It is in no other person's prompt.
- Never: the waiting rows, their days, what stopped one, that one was stopped, or a landing the hero hasn't heard of.

The cause and the hint are checked for secrets as the line is.

**Two things can go wrong, and each needs its own guard.**

| Fault | Guard |
|---|---|
| The narrator repeats something it was given and shouldn't say yet | It isn't given it. Nothing that waits, no landing the hero hasn't heard of, is in the prompt |
| The narrator makes it up: it says bread has gone up when nothing says so | A check on what it wrote (Q-898) |

The first guard does nothing about the second fault. A model can invent a price rise it was never told of, and by
chance it may even be one that waits. The check on the narrator's claims today (`narration/narrative_engine/claims.py`)
reads the turn's evidence and knows nothing of world facts.

**The new check** is a fourth of a kind that exists. `narration/narrative_engine/validation.py` already refuses prose
that claims a false state of the market, harm to a child, or a birth or a marriage that isn't so. The new one is
`unsupported_fact_claim`:

- **What it looks for:** that something a fact's effect can change **has changed**. In step 1: prices at a seller or in
  a region gone up or come down, a seller closed or open again, a person gone away or come back. It takes only the
  sellers, regions and people that the world's `fact_effects` name.
- **"Is no longer in town" is a claim** that a person has gone, like "has left town". "Is gone" with nothing after it is
  one too, but not where the hero stands with the person or where that person's days are spent: there it may only mean
  that they left the room.
- **What it doesn't take for a claim:** a question, a denial, a fear or a rumour ("bread may go up"). A claim must be
  about its own subject, as elsewhere (Q-14): dear bread in Oxmere doesn't bear out dear bread in Harrow.
- **Whose words:** the narrator's own, not what people say. A person may be wrong or may lie, as the market check has
  it.
- **What bears a claim out:** the facts **as the hero knows them** and their effects, what the turn's evidence and the
  scene show, and, **in a market the hero stands in,** what its goods cost there now, since prices move for other
  reasons too.
- **Never what the hero can't reach.** The economy knows every market's prices, but only the one the hero stands in
  (`market_here`) may bear a claim out. For any other place it takes a fact they know, or news told in the turn's
  evidence. `facts` in `rules/economy/story.py` may not be used here: it covers the hero's whole region, and is for
  the game master and those who write its stories. The same goes for a closed seller or a person who has gone: seen
  where the hero stands, or known.
- **Never the full state.** A claim that happens to match a landing the hero hasn't heard of is refused like any other,
  and in the same words, so the refusal tells the model nothing. Standing in the market, the narrator may say that
  bread is dear, since the price can be seen, but is given no reason for it.
- **What follows is what follows today:** the writer gets one more try with the reason, then the plain line stands. The
  refused text never reaches the player.

What it is given is put together in `session/narrative_engine_bridge.py`, where the market's and the family's facts are
put together now.

**It won't catch everything.** It reads free prose, and it is made to let a doubtful sentence pass rather than refuse a
good one. Standing, quest offers and facts that have only a line aren't in it. What the player can rely on is what code
writes: the price asked, the journal, the quest log and the chronicle.

**It is a commit of its own in step 1.** Before it refuses anything it is run over narrations already written, to count
the good sentences it would refuse (done 2026-12-22: over 9,296 recorded texts it refused two, one of them rightly). It changes no prompt, but it can cost a second try, so it needs the narration and
the latency gates.

## 9. How it sits with the other plans

- **[deep-quests.md](deep-quests.md)** (being built) adds effects on regard and knowledge, and facts from a settled
  layer. Its new writer must use the helper of section 4. Its effects then work late with no more to do.
- **[conduct-and-character.md](conduct-and-character.md)** (being built) counts the deed on the day it is done. A later
  fact is not a second deed and moves no scale. An author's effect on a person's character waits for the fact like the
  rest, but keeps that plan's timing (Q-858), not the passes of section 3: it is made once, at the end of the turn the
  fact lands in, by comparing the facts as the turn was loaded with those at its end. So a condition that a landing makes
  true and a later beat of the same journey undoes changes nobody.
- **[undertakings.md](undertakings.md)** keeps revenge, and would own the good turn of Q-872.
- **[news-and-reputation.md](news-and-reputation.md)** carries the telling.

Both branches touch `rules/consequences.py`. Building this after they were merged would have saved a conflict; the owner
chose not to wait (Q-876), so whichever is merged later takes the other's changes in and the next document version.

## 10. Build order and tests

| Step | What | Model gate |
|---|---|---|
| 1 | The later fact: fields, state, landing, the cause in the journal, world checks, the editor; the check on what the narrator says has changed | for the check only: narration and latency |
| 2 | `deed_facts` | no |
| 3 | The game master's later facts | yes |

Step 1 is useful alone. Each step updates `docs/rpg/rules-coverage.md` and the RPG system map.

**Scenarios to test:**

1. A way sets a fact after 7 days. On day 6 the price is the old one, on day 7 the new one, and the journal names the
   cause.
2. `usual` holds at the signing. `dear` lands, and `usual` lands after it. Their days are drawn apart.
3. `unless` holds as the first row falls due: nothing lands, nothing is said, and the `usual` row is gone with it. The
   same with three later rows about the fact, on different days: all three go, and a row about another fact stays.
4. `[7, 10]` gives the same day after a reload, a rewind and the turn played again. A deed at 23:59 with
   `"after_days": 1` lands at the midnight a minute later; with 2, a day after that.
5. Every row of the table under "The newest deed wins", each as its own test. The write of the same value is tested from
   a quest, a beat and a thread's clock: only `order` moves, and the thread that reads the fact's `source` still finds
   the deed that changed it.
6. The fact holds with that value already: no line, no second standing, no second quest. The older deed's own `usual`
   no longer ends it; the newer deed's does. A quest that claims a fact the hero hadn't heard of teaches it to them. A
   claim with a line on a fact that has none gives it that line.
7. The person in `needs_alive` died the day before: dropped. They die of age on the day: it lands.
8. Two rows about one fact are due on one day and `unless` stops the newer: the older lands.
9. `unless` comes to hold on day 5 and is undone on day 6: the row lands on day 7.
10. A turn that runs past the midnight brings the barge through at its end: too late, and the price has risen.
11. A journey crosses day 7, when a standing falls, and day 25, when it rises: both happen, on their own days. The same
    with a pressure.
12. An effect with two conditions, one met by a landing and one by a beat on the way: it fires once. Three beats that
    write different facts on one day: each effect fires once, and none is missed. Two beats that change **the same**
    fact on one day: both are written, both values' effects fire, in turn, and the fact ends as the second left it. A
    `fact:` lever pulls once for each change, on its day, and not for a claim. A fact that goes from calm to angry and
    back pulls both levers, on two days or within one pass, and both values' effects fire: a quest the first opens, the
    second closes. A fact folded in at the load of a turn that crosses a
    midnight pulls once.
13. `told_at` a town the hero isn't in: nothing on the day in the journal, the chronicle, the epilogue or the narrator's
    prompt. Heard on day 12, it stands in the chronicle under day 8, once.
14. The hero knows bread is dear; it comes back down unheard. The journal still says dear. Old word of dear bread
    reaches them: it still does. The new word comes: it changes. The new word first and the old one after: it stays.
15. The hero knows the usual price. Bread rises and falls unheard, and only the old word reaches them: the journal says
    it has gone up, as they were told. The other way round: `usual`, `dear`, `usual`, the hero knows it is dear, and an
    old word of the first `usual` reaches them. The journal still says dear, until word of the last change comes.
    A word that is still true teaches the fact after a `FactClaimed` too.
16. The cause is in the journal and the chronicle, and in no telling, no person's memory and no dialogue prompt.
17. Two rows with one full id: the world is refused, also when they stand in two ways of one step.
18. A model's story package with `after_days` in it is refused.
19. A turn that isn't committed lands nothing, loses nothing and uses no number. On a committed turn whose action was
    refused or came to nothing, the effects of what was folded in, of what landed and of the beats all happen, once.
    The same when time passes alone.
20. A campaign from version 67 loads. No bundle uses the fields, so the published-world golden changes only by the order
    numbers on each fact written, what a word now says of its facts, a quest's write of a value that held (its line is
    no longer said twice), and what Q-885, Q-886 and Q-894 mend. The commit explains it.
21. Step 2: Harn let go gives his row once; a second sparing gives none. Each deed of the table comes from its change
    and from nothing the player says. A sale, a parcel a quest asked for and an item that met an ask are no `gave`; a
    gift in a turn that completes some other step is one. Someone bound and taken to the law wasn't spared.
22. Step 3: a `because_of` that never happened is refused; a fact that became a contradiction while waiting is dropped;
    of three due the lowest order lands first; one that was dropped isn't taken again the next day. One that landed is
    refused with the same value, with another, and under a new name with the same line, also when only a comma differs.
23. The narrator's and the game master's prompts, and the turn's report to the page, hold no author's waiting row,
    nothing of a landing the hero hasn't heard of, and no cause of one. The digest of the chronicle holds no cause.
24. A row with `after_days` and no `told`, no `told_at` or no `because` is refused, unless it is `silent`. A silent one
    lands: its price holds, and there is no line, word, journal line or chronicle entry. If the hero knew the old value,
    the journal still says it, the old line isn't on the new value, and the narrator's prompt holds nothing of the new.
25. A beat with a rumour, one fact now and one later: its word tells the first and not the second, also when it is heard
    after the second has landed.
26. A journey of ten days towards Oxmere; the row lands on the fourth. Nothing is heard that day, nor by arriving.
    Someone in Oxmere asked for news tells it, and the fact is known. With `"hero"` it is known on the fourth. A beat
    on that day does as the first. Not asked about for 90 days, the word can still be heard while the fact holds.
27. The hero hears the landing's word in a town far off, at the `far` and at the `distant` band: the journal and the
    chronicle both show it from then on.
28. The reducer is given the same `LaterFactSet` twice: the second is left out, also when the first has landed or was
    dropped.
29. The game master proposes a fact that a person's beat writes or waits on: refused.
30. The narrator writes that bread has gone up in Oxmere, and the hero is **somewhere else**. With nothing to say so,
    with `dear` still waiting, with `dear` landed but unheard, and with the economy holding a high price there, it is
    refused with the same reason, and the player never reads it. Once the hero has heard of it, it stands. So does a
    baker who says it, and "bread may go up".
31. A landing told to `"hero"`: its chronicle entry shows on that turn, under its day, with its cause and no word. One
    told at places shows only once its word is heard. A claim makes no entry.
32. `usual`, then `dear`, then `usual` again, all unheard: after 60 days the word of the first `usual` is dropped, and
    the word of the second is still there.
33. The game master has rows dropped as fast as the limits allow for 60 days: its list never holds more than 45. Asked
    for direction a hundred times on one day, with every proposal refused, the state doesn't grow.
34. `told_at` as a bare place id, an empty list, seven places or `["hero"]`: refused by the parser and at release. The
    editor can't save any of them.
35. The hero knows the guild is friendly, and a silent row makes it hostile. A deed of theirs then writes `hostile`:
    they know it is hostile, its line is said once, and no effect fires again. The same when the guild went hostile and
    back to friendly unheard, and their deed writes `friendly`.
36. Bread is dear in Oxmere and the hero has heard nothing. In its market the narrator may say that it is dear, and
    the baker's price gives no reason. On the road there, and in the next town, the claim is refused.
    "She is no longer in town" and "she is gone", by name, of a person an effect may send away, are refused in the same
    words whether or not she has gone, and stand once the hero knows it.
37. A landing told in Oxmere is unheard when a deed of the hero's claims the fact: the journal and the chronicle both
    show it from that turn, and neither says the hero saw it happen.
38. A landing has moved a standing, opened a quest and raised a pressure, and the hero undoes the turn. All three are as
    they were at the earlier revision, on that turn and the next one, and the fact waits again. The turn's report
    doesn't carry the earlier game.
39. A free offer rests on a fact the hero hasn't heard. The offer is free, and the reason given is the default one.

**Tested through whole turns.** Scenarios 10, 11, 12, 19, 26 and 38, and every row of the table of turns in section 3,
are played through `run_planned_turn` and `run_world_tick_turn` in the playthrough suite, committed and loaded again.
Tests of single functions don't stand in for them: the likely fault is one system seeing the new facts while another
still sees the old.

**Out of scope:** effects that grow in steps, chains the engine works out for itself, a "what may come" list for the
player, delays in hours, and moving any system's own clock here.

## 11. The owner's decisions

All decided on 2026-12-21, as recommended.

| No. | Question | Decision |
|---|---|---|
| Q-865 | Is a delayed consequence a delayed fact, rather than a delay on each effect? | Yes. One mechanism, and every effect gets it at once. |
| Q-866 | How long may one wait? | 1 to 120 days, as a number or a range with a seeded draw. |
| Q-867 | Must an author write the cause? | Yes. The link back is half the point. |
| Q-868 | On a long journey, may standing, quest and pressure effects wait for the journey's end? | **No** (changed). They happen on the day; only the telling waits. |
| Q-869 | Should the chronicle record one? | Yes, with its cause, under the day it happened, and hidden until the hero has heard of it. The cause needs a column of its own. |
| Q-870 | May a story written by a model use later facts? | Not yet. Its endings must stay provably reachable. |
| Q-871 | Which ordinary deeds count at first? | `spared`, `killed_yielded`, `stole`, `gave`, each tied to one committed change. More when a world needs one. |
| Q-872 | Should people nobody wrote about repay the hero for sparing or helping them? | Yes, but as an undertaking with its own short note, after step 2. |
| Q-873 | How many later facts may the game master have waiting? | 3, landing one a day at most, the oldest first, dropped after 3 days over. |
| Q-874 | May the game master delay encounters and quest offers too? | No. It is asked again and can propose them then. |
| Q-875 | What bounds the number waiting? | **The world, not the campaign** (changed): at most 200 rows written in one world, checked at release. Nothing the player does can run into it. |
| Q-876 | When is it built? | At once, on its own branch (the recommendation was to wait until deep quests and conduct are merged, since all three change `rules/consequences.py`). |
| Q-877 | Must every later row have an id of its own? | Yes. It tells rows apart, gives each its own day, and keeps one from being made twice. |
| Q-878 | When several deeds are about one fact, which wins? | The newest deed, by the order in which they were done and not by when they land. It settles the same day too. |
| Q-879 | May one source plan several values of a fact? | Yes, on days that can't overlap. If one is dropped, those after it go too. |
| Q-881 | If something that can happen again starts one, is it made each time? | No, once, unless its author says so. Nothing in the first version repeats, and one that does needs its own limit. |
| Q-885 | A person's beat that changes a fact the hero knew shows in the journal before they hear of it, today. Mend that too? | Yes, in step 1, by the same change. |
| Q-886 | Should the effects of people's beats fire on their own day on a long journey too, and their news not reach a hero who is still on the road? | Yes, both, in step 1, by the same call. |
| Q-887 | Does a write of the value that holds already stop an older deed's later fact? | Yes, whoever writes it. It takes the newer order; no effect fires, and nothing the hero knew is told again. |
| Q-888 | Does `unless` stop a later fact for good once it has held, or only if it holds as the day begins? | Only as the day begins. Simpler, and right for facts that stay. |
| Q-889 | Do the world's people learn the cause with the news? | No. It is for the hero's journal and chronicle; the news carries the line. |
| Q-890 | Does code name the game master's later facts, and remember those that were dropped? | Yes, for 30 days. |
| Q-892 | Does handing over what a quest, or the person, asked for count as `gave`? | No. The quest's own `sets` say what follows, and an ask is a bargain. |
| Q-893 | An old word tells a value that holds, but only again: does hearing it tell the hero so? | No. Orders are compared, not values. A word teaches the fact only if its value has held ever since. |
| Q-894 | Two beats on one day change the same fact: does each count? | Yes, in step 1. Beats run one at a time, each with its effects. Today the second may be lost. |
| Q-895 | May the game master propose again what has landed? | No, never the same fact, nor its line under another name. The dropped ones are refused for 30 days. |
| Q-896 | Must a later fact say what the hero hears, and where? | Yes: a line and a place, or `"hero"`. An author who wants neither marks it `silent`. |
| Q-897 | Does a hero who comes to the place later hear the news just by arriving? | No, not at first. No news works that way today; they ask, overhear it, or are told. If play shows that causes are missed, it can be added for all word at once. |
| Q-898 | Is the narrator's own prose held to what the hero knows about prices, closed sellers and who has gone away? | Yes, in step 1 (section 8). People in the scene may still be wrong. |

The first review's Q-880, Q-882, Q-883 and Q-884 ask what Q-869, Q-868, Q-878 and Q-875 ask, so they aren't listed. The
second's Q-891, whether days and the day's picture should be specified, isn't the owner's to settle; section 3 does it.
The sixth review's Q-899 (does knowing what a fact was count as knowing it?) and Q-900 (may a price the hero can't see
bear out what the narrator says?) follow from Q-893 and Q-898. Both are no, and sections 3 and 8 say so. The next free
question number is Q-901.
