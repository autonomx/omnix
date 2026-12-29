# Undertakings: what people are up to, and the side stories that grow from it

Status: **ninth draft, 2026-12-20, after two forwarded reviews and four agent reviews against the code (section 17). The
fourth agent review counts steps 1 and 2 as satisfied once its four medium points are in, as they are, and the later
steps as satisfied in direction. Meetings, work and free hours (both section 3) and who knows whom (section 7) came
after it. A forwarded review of this plan and social-life.md together, and a fifth agent review of those parts against
the code, have been worked in; the agent counts steps 1 and 2 as satisfied with its points in.  A sixth agent review, of
all three notes together, has been worked in, and counts every step of this plan as satisfied, the later ones in
direction. Every owner question is decided, as recommended (Q-677 to Q-698, 2026-12-20). Built, on `main` since 2026-12-21
(section 16 says what each step has); Q-717 to Q-736 are open.**

The owner asked for it on 2026-12-20, after trying NPC chatter. First: "for npc talk, lets say 2 npcs are talking
about robbing a bank, and i join in. i would wanto be able to either join them, or inflitrate them to stop them, or
join and betray them." Then, on the answer that this does not work today: "the example of robbing is an example. the
point is that the conversation can lead to a side story with many path the user can take. also, this does point to a
flaw in our system: People in the world don't commit crimes. people should be able to commit crimes and other
activities".

So there are two parts, and the second rests on the first:

1. **People do things of their own**, good, bad and ordinary, whether or not the hero is there: they start a business,
   search for someone, pay off a debt, settle a grudge, rob a strongroom. This plan calls each one an **undertaking**.
2. **Overhearing or being told about one opens a side story.** The hero can help, hinder, play both sides, take it
   over, sell it out or walk away, and change their mind on the way.

**The heart of it is one rule: the undertaking is real before anyone speaks of it.** Code decides who is up to what,
what they have done towards it and how it ends. The model only writes how people talk about it. A conversation can
therefore lead somewhere, because there is something behind it.

It is built in three layers, and each works without the one above it: **what happens** (sections 3 to 7), **how the
hero finds out and takes part** (8 to 11), and **how it is told** (12).

Every number is a first value for the playthrough suite to tune, not an owner decision.

## 0. Why: what the engine has today

| What | Where | What is missing |
|---|---|---|
| People have goals, with steps (**beats**) reached by a seeded roll, at most 3 a day | `rules/routines.py` (`daily_beats`, `advance`) | A beat can set facts, move its person and start word going about. It can't take or spend coin, do a crime, fail, or involve a second person. Its steps are written in advance |
| Crime: theft, break-ins, strongboxes, witnesses, watch, arrest, bounties | `rules/crime/` | **Only the hero can do any of it.** `ActCommitted` is "what the hero did"; those present are those at the hero's place, and each decides by their trust in the hero. "The world's own criminals acting" was left out on purpose (crime-and-law.md, section 23, Q-261) |
| Wanted people the hero can take in for a reward | `rules/crime/wanted.py` | `wanted_by` is written by the world's author. Nobody becomes wanted by doing something |
| Debts | `rules/economy/credit.py` | Only the hero borrows and lends. No one in the world owes anyone else |
| Feuds and memories | `rules/family/feuds.py`, `rules/people_memory.py` | Both are about the hero. Nothing records what two other people hold against each other |
| Coin | `foundation/state/coin_book.py` | Sellers have accounts of their own. Everyone else shares their settlement's households, so one person can't save up, or hide a haul |
| Talk the hero overhears, marked ⚑ when it teaches something | `rules/ambient_talk.py` | Its topics are hooks, news, quests, worries, the hero, the pair and small talk. None is "what these two are planning" |
| A lead becomes a quest with several ways, remembered choices, opposition and endings | `rules/quest/leads.py`, `rules/quest/story.py` | The ways are written beforehand by the model. A path it didn't think of doesn't exist |
| Real-time chatter | `rules/chatter.py` | By design it establishes nothing (npc-chatter.md) |
| Who people are | `rules/dialogue/profiles.py` | Temperament is written only for people who have been with the hero. Everyone else is 3 in everything |

Debts, grudges, character and coin matter most: they are the reasons people act, and **today there is no record of them
to read** for most people. Sections 4 and 6 add what is missing.

## 1. What the player experiences

**Robbery.** In the Undertone, two people stop talking when the hero sits down. Listening costs a moment and a check:
"...Thursday, when the old man does the count." ⚑ The journal's new card says what the hero knows: *Something is
planned at the counting house. When: Thursday, heard from Lucho.* The hero can:

- sit down and ask for a share. They want to know who vouches for a stranger, and what the hero brings;
- say nothing and warn the counting house, or the watch, or sell the news to a rival;
- join, scout the place for them, and tell the captain the night before;
- join, do the job, and leave with the bag;
- rob it on Wednesday;
- talk Lucho out of it, because he only needs forty coins for what he owes, and lend it to him;
- do nothing. On Friday the town talks of it, or of two people in the cells.

**Not a crime.** A cook wants to leave her master and keep a stall of her own in the market. She is short of coin, and
her master doesn't know. The hero can put money in, find her the goods, tell the master, or take up the same trade
first. A month on there is a new stall with her name over it, or a cook who no longer speaks to the hero.

**A mixed one.** A widow is asking about the men who were on the road the night her husband died. The hero can help her
look, warn the man, bring him to the watch before she reaches him, or stand beside her when she does.

All three run on the same rules.

## 2. Principles

- **Code decides, the model phrases.** Who, what, when, with what chance and to what end is code's, seeded by the
  campaign. *The model can reveal, interpret and propose. Only validated world events change what is true.*
- **The world doesn't wait.** An undertaking moves on its days with or without the hero. Doing nothing is a choice
  with a result.
- **Paths are not a list.** The hero has a set of **moves** (section 9). The many paths are the orders and mixtures of
  them. Nobody writes "the betrayal branch".
- **Nobody is asked which side they are on.** The engine keeps what the hero did, and separately what each person has
  reason to think. A betrayal is what it's called when the two part ways and someone finds out.
- **One owner for each consequence.** Undertakings start things. Coin is still the economy's, a crime the law's, news
  word's, ties family's, offices politics'.
- **Readiness is what has been done, not a number.** The steps taken are kept. How prepared or exposed an undertaking
  is gets worked out from them, so anyone can say why it failed.
- **No dead ends and no surprise punishments** (section 10's rule of warning).

## 3. An undertaking

### What is kept

A new section, `undertakings`, holds each live one as:

| Field | What it is |
|---|---|
| `id` | from the campaign, the day and the settlement; never reused |
| `kind` | one of the closed list in section 5 |
| `members` | who of the world's people is in it: person, role (`leader`, `partner`, `hand`), since when, and whether still in it. **Never the hero**, whose part is kept in `hero` alone |
| `affected` | who it touches but who isn't in it: the owner robbed, the master left, the man searched for |
| `aim` | what it is about, **typed by its kind**: a burglary's place and account; a venture's trade, market and sum; a search's person |
| `why` | what started it (section 4), **typed**: `trouble` and its id, or `aspiration` and its id with the need it answers ([npc-lives.md](npc-lives.md)). Neither's words or state are copied here |
| `steps` | what must be done first (below) |
| `stage`, `since` | where it stands |
| `window` | where and when it is done: a place, a start and an end in campaign minutes, and who must be there |
| `pot` | its coin, if it has any: an account of its own (section 6) |
| `doubts` | what its members have reason to hold against the hero (section 10) |
| `hero` | the hero's part in it, whether they lead it, and the facts they know (sections 8 to 10) |
| `chain` | the undertaking it grew from and how deep the chain is |
| `end` | the result, its **cause** (which step, person or event), and the day |

### Steps

Each step is a small record:

| Field | Example |
|---|---|
| `step` | `s2` |
| `does` | `look_over` (closed per kind: `recruit`, `look_over`, `get_tool`, `get_paper`, `raise_sum`, `find_place`, `ask_about`, `bring_thing`) |
| `who` | Lucho |
| `with` | the second person, when the step is a meeting (below) |
| `at`, `from`, `to` | the street before the counting house, Tuesday 14:00 to 15:00 |
| `needs` | 6 coins, or a thing, or another step done first |
| `state` | `planned`, `under_way`, `done`, `failed`, `missed`, `spoiled` |
| `gave` | what came of it, **typed**: a `finding` from a closed list (`hours`, `lock`, `way_in`, `tool`, `sum`, `pitch`, `goods`, `person`, `lead`) and the id or number it points to. Rules read only this. "Knows when the count is done" is a sentence made from it |
| `seen_by` | who was there and noticed |

Two things are worked out from the steps whenever they're needed, and stored nowhere:

- **`ready`**: what share of its kind's requirements are met. A requirement marked *must* that isn't met stops it.
- **`heat`**: who outside it has noticed something, and what they noticed. A chance is taken from it only through
  those people.

A spoiled step looks `done` to the members until something shows otherwise. The server knows; the card says only what
the hero knows.

### Meetings

**People meet whether or not the hero is near.** A step that takes two (`recruit`, `ask_about`, and later a debt asked
for, a lesson, a go-between's visit) is a meeting: both have a reservation for the same place and hour. If one of them
can't be there, it is `missed`, as any step is.

- **When:** the first hour free for both, with time to get there and back.
- **Where:** a lawful meeting is where one of them works, or at a public place open then. A lawless one is at whichever
  public place in reach has fewest people awake at that hour. Not where they mean to rob, unless the settlement has no
  other: several have one place in all.
- **Nobody is simply there.** Today a person's day jumps from place to place with no time between, which is bearable for
  a shop and a bed two minutes apart. A meeting isn't let off: the place has to be within 30 minutes by open road of
  where each of them comes from and where each has to be next. The reservation covers the way there, the hour and the
  way back, and on a way of ten minutes or more they are on the road, at no place. Two places of one settlement with no
  road written between them count as ten minutes apart. A home that is in no place, as most made people's are, counts as
  at its settlement's `anchor`. A step done alone and a window follow the same rule. If nowhere fits, another hour is
  tried, then another day. A road that closes makes it `missed`, never done.
- **Which places are open** is one reading for every meeting, `rules/meeting_places.py`. It asks what exists
  (`crime/places.access` and `open_at`, which know a shop's hours and a private home) and adds three things: an inn or
  tavern needs whoever serves there awake in it; a home needs one of its household awake; and in bad weather a place out
  of doors doesn't count, except one that offers lodging, meals or drink. (Starfall's inn and the Frosted Flagon are
  part of places the size of a town, which `weather.sheltered` calls open.)
- **What it does is code's, and the same either way:** the step's result, and who noticed them together. No words are
  written or kept for a meeting the hero wasn't at, and it costs no model call.
- **If the hero is at that place then**, the meeting is something they walk in on. That is when there is talk to
  overhear (section 8).

So there are three things, and they aren't mixed up:

| | Where | What it costs |
|---|---|---|
| **a meeting** | anywhere in an active settlement | a record in its step, no words |
| **talk the hero can hear** | where the hero is | the talk-line job that exists |
| **what is learned from it** | what code picked to be heard | one fact, on the card |

**Ordinary meetings**, with no undertaking behind them (a drink with a friend, a call on a neighbour), come later
(Q-698), in [a note of their own](social-life.md).

### Stages

The same four for every kind. What is *inside* them is the kind's own.

1. **Idea.** One person wants it. Nothing has been done and it is easily dropped.
2. **Getting ready.** Its two to four steps.
3. **Doing it.** Its window, settled by its kind's rules (section 5).
4. **What follows.** `worked`, `partly`, `failed`, `stopped` or `dropped`, each with its cause. The effects land
   through their owners. After a burglary this stage lasts ten days, while the haul can still be found.

### Work and free hours

This plan speaks of working hours throughout, and **nothing in the game says which hours those are.** A day is steps
of place, hours and a line of words ("arguing prices over supper"), marked only awake or asleep. A job is a line too
(`role`: "porter of the market square"), matched by words where a rule needs it. No rule can tell Elara's stall from
her supper.

So there is one reading, `rules/occupation.work_of`, that every rule here and in [social-life.md](social-life.md)
asks. It gives **what** they do, **where**, **which hours**, **whom for** and **with whom**. It isn't a second schedule:
where someone is stays `routines.whereabouts`' to say.

**It reads marks, not prose.** Two small things are added to what a world writes:

- **a step's `kind`:** `work`, `home`, `leisure` or `duty` (the watch, a temple's, an office). Sleep stays where it is,
  in the step's `state`. Travel isn't a kind: it's worked out from the roads (Meetings, above);
- **a person's `job`**, only where it can't be told from the rest: `for`, the person or group they work for, when that
  isn't whoever keeps the place (their own id: they work for themselves). It is written on their routine, beside the
  day it describes, so it reaches a campaign as the steps do.

| What | Read from, the first that fits |
|---|---|
| **hours and place** | their row in `jobs`, a stall's included; a broker's floor; steps marked `work` or `duty`, a guard's hours and place among them, since a watch row names no hours; the steps at the place they trade from |
| **what** | `role_of`: a new job's name, else `role` |
| **whom for** | `job.for`; a new job's employer; the watch's law. **Whoever trades from a place works for themselves.** Anyone else there works for the one who trades from it, if there is only one. Otherwise nobody |
| **with whom** | others whose work is at the same place **and for the same one**, whatever their shifts. Two who both work for nobody aren't workmates |

- **Who writes the marks.** The shipped worlds' are written by hand together with their days (Q-707). World Forge and
  the maker of a town's people are asked for them, and the answer is checked. For a made person most of it is already in
  the answer, and lost when they come into the campaign (`rules/population._rows` keeps no `workplace`, and no sleep).
  That keeps both from now on: steps at their workplace are `work`, steps at home `home`, and sleep the last eight hours
  of their longest stretch at home, or from ten to six where they are home all night and first go out after ten (a retired
  midwife who gossips on a bench from noon had slept every morning away). Those made before are guessed.
- **With no marks at all** (an older world), the longest waking step of six hours or more is *taken for* work, and a
  step of a whole day for work from eight to six, free from six to nine in the evening and sleep from ten to six. That
  is `guessed`, and a guess is only for planning around: it never makes anyone a workmate, an employer, or a place short
  of hands.
- **Free hours** are the waking hours left once work, duty, services and reservations are taken out. Some written days
  leave none (Bran from 6 to 24, Orik from 5 to 24, Captain Rhea at all hours), so they are given some together with the
  one-step days.
- **It is worked out when asked. Only a change of work is stored,** in a part of its own, `jobs`: person, what, where,
  for whom, hours, since when, and the undertaking it came from. One change writes it, `WorkChanged`, whether a stall
  opens or closes or somebody is taken on or let go. It outlives the undertaking by far. The world's own `role` is never
  written to. Whether someone has work is simply whether this finds any.
- **`whereabouts` reads `jobs`, so they really go there.** A row changes the person's day before anything else is asked
  of it: every written step marked `work` is taken out, the new hours are put in at the new place, and hours left empty
  are at home. This is more than `brokers/floor.spliced` does today, which only lays a window over the day. With that
  alone, someone who left the forge would still stand in it before and after their new hours. **For someone whose steps
  have no marks** (an older campaign, a world forged before this, a town already made), the step guessed to be their
  work is the one taken out, and the row says which. It is the one thing a guess decides. A one-step day goes whole. The
  hours left empty are then spent at home, which is no place, and never at their `location_id`, which is often the old
  workplace (`brokers/floor.py` fills empty hours from it).
- **One function gives everyone's day as changed,** `routines.days_of(simulation)`: `jobs` first, then the broker's
  floor. New hours win over everything but sleep. `whereabouts` uses it, and so do the rules that read the written
  schedule directly today (`crime/notice.py`, `crime/places.py`, `party/join.py`), or a witness would keep the old hours
  and a companion who leaves would go home to the old work.
- **Someone a beat or the game master moves away** loses the job at the next turn-over. They would never be there.
- **When a job ends, occupation decides what comes next, in the same fold.** `VentureClosed` is never written without
  its `WorkChanged`, so nobody goes on keeping a stall that isn't there. The places they left are asked in turn, the
  latest first, then the work they came with. One they parted with badly is never asked. A place takes them back if it
  still stands, has room, and they **parted well** with whoever runs it. If none does, the row says `none`: the work
  hours are simply gone until they find something. (`out_of_work`, from step 6 on. Until then they always go back to the
  work they came with.)
- **How they parted is written down, never guessed.** The row keeps the last three places: where, for whom, the day, and
  `well` or `badly`. Leaving is `well`. `badly` needs a reason on record: a crime against that place, a broken
  agreement, an open `quarrel` or `wronged` between the two, or an enemy of theirs chosen over them (npc-lives.md,
  section 6). The row goes once they are back at the work they came with and have parted badly with nobody.
- **`role_of` is the one answer to what somebody is.** About twenty rules match the words of `role` today. Those that
  ask about someone's **work** (who keeps a forge, who deals in stolen goods, who lends) go through it, or a cook who
  now sells cloth would still be taken for the one at the hearth. Those that ask who someone **is** (looks, how they
  fight, callings, age) keep `role`. A new job's name comes from a closed list, never from the employer's words: a
  "temple cleaner" matches a lender today.
- **Having the same trade isn't knowing each other.** Two smiths in two towns are strangers.

Eleven of Vesper-9's twelve people, and five of The Market Road's ten, have a day of one step and never sleep by it.
**Real days for them are the first thing built** (Q-707): a crime at two in the morning means nothing in a
town that is always awake.

**Since the Vesper-9 playtest (2026-12-22):**

- A person made without a shift, at home all day, sleeps ten to six (`rules/population.marked_day`). People made
  before this keep the day they were given.

### Who has the person's time

A person is also in a daily schedule, at services, perhaps at a broker's counter, in a goal, or in a quest. **One
function already decides where each person is**, `routines.whereabouts`, and it takes the first rule that fits. A step
or a window is one more rule in that list, a **reservation** read there. It isn't a second simulation of daily life.
The order is:

1. travelling with the hero, or taken in by them;
2. in the cells, brought there by the hero or by the watch;
3. told to wait;
4. dead;
5. moved by a world fact or by a beat of their goal;
6. in the scene with the hero, until their day turns. A reservation's start turns it, and so does its end, as a
   service's two ends do now;
7. **an undertaking's reservation**, or the place where someone sought is hiding;
8. a creed's service;
9. a lesson agreed ([npc-lives.md](npc-lives.md), later);
10. an ordinary meeting ([social-life.md](social-life.md), later);
11. their daily schedule, with a new job or a stall in it, and a broker's counter.

- **What ranks above it wins, and the undertaking pays.** A person in the cells on the night doesn't do the job. The
  step or window is `missed`. A missed step is planned once more; a missed window is put off once, up to seven days,
  then the undertaking is dropped with that as its cause.
- **What ranks below it is avoided when planning.** Steps are put outside the person's working hours and, for the
  observant, outside services, unless the step is at their work.
- **One undertaking a person at a time**, then 30 days' rest. An answer to a wrong (`revenge`) doesn't wait for that
  rest, but it does wait for its warning.
- **If a quest comes to need someone in one** (`rules/direction.protected`), theirs is put off for as long as the
  seven days allow, then dropped. If the hero already has a part in it, it goes on, and its members can't be jailed or
  leave town by it while the quest needs them.

## 4. Why someone starts one

### Where people belong

A **settlement** is a place's `land.settlement`. A person, or a place outside any, belongs to the nearest one by road
(`word/reputation.person_settlement` and `word/travel.nearest_settlement`, which word already uses). So the keeper of an
inn on the road belongs to the hamlet down the hill. Someone with no settlement in reach starts nothing.

### Troubles: the missing record

Goals are written by the world. But who owes whom, and who was wronged by whom, is kept nowhere. So the section holds
**troubles**:

| Field | Example |
|---|---|
| `id` | from the campaign, the day and the person; never reused. Two debts to one person are two troubles, and paying one leaves the other |
| `who` | Lucho |
| `kind` | `owes`, `short` (needs a sum for something), `wronged`, `missing` (someone or something), `quarrel`, `wants_out` (of their work); with the later kinds also `out_of_work` and `wants_away` |
| `about` | the person, place or thing, by id |
| `sum` | 40 coins, when it is about coin |
| `cause` | **what it came from**, always set: an event by id, an author, or `ordinary` |
| `since`, `state` | the day; `open` or `settled`, and how |
| `tried` | the kinds already tried for it that didn't work |
| `shares` | only where its author set it: who they would tell, in the words a person's `knowledge` has ([social-life.md](social-life.md), section 6) |

They come from four places, and each is a record before anyone acts on it:

1. **What happened.** A theft leaves the one robbed `wronged`; kin of someone jailed are `wronged`; a stall that closed
   leaves its owner owing.
2. **What is already recorded:** a wish to marry, a pressure on the town. What somebody wants from life is no trouble
   (section 4).
3. **The author**, in the world's bundle.
4. **Ordinary life.** A seeded roll, at most one a week in a settlement, gives someone a small debt, a lost thing, a
   quarrel with a named neighbour, or enough of their work. It **begins that day**. The game never claims it had been
   going on before the campaign knew of it. (Q-693)

Without the fourth source most towns would have nothing to act on.

A trouble nobody acts on is settled by time, by its kind. After 60 days a debt is written off, a sum is no longer
wanted, a quarrel cools, someone makes their peace with their work, and a lost *thing* is given up. After 120 a wrong is
let go. **How it was settled is kept apart:** `paid`, `answered`, `forgiven` (someone chose to) or `lapsed` (time did).
No coin moves when a debt lapses, so nobody may say it was repaid, and `collect` and talk read which it was. **A missing
person is never settled by time**, only by being found or known to be dead. So ordinary life loses things, never people.
The days aren't counted while an undertaking is answering the trouble, and begin again when one ends without settling
it. Otherwise it would be gone before its person could try another way.

### Character, for people nobody has met

Temperament and leanings are written by the model, and only for people who have been in a scene with the hero. The
shipped worlds' bundles hold none. Everyone else reads as 3 in everything, so a rule that asks for character would never
pick anyone the hero hasn't met, and no crime would ever happen out of sight.

So someone with no profile has a **bent**: five traits and perhaps one leaning, worked out from the campaign's seed and
the person's id. It's the same every time it's asked for, is stored nowhere, and at first is read only by this plan's
rules.

**Once it has decided something that happened, it is who they are.** Their id is then kept in `bents`. That means
everyone in an undertaking, and also everyone whose character settled what they did about one: a witness who reported,
kept quiet or took the hush money, the one robbed, an informer, someone asked or warned. From then on:

- `profiles.profile_of` gives the bent's numbers for them to every rule, the hero's crimes included, where it would
  have said 3. They still count as not yet written, so their profile is still made. With nobody in `bents`, nothing
  about the hero's crimes changes.
- Profiles are written once for a world and shared by its campaigns, so the writer is left alone. When a profile comes
  into *this* campaign (`profiles.fold_person_profile`) for someone in `bents`, its temperament is replaced by the
  bent's five numbers, and its leanings give way to the bent's one where the two disagree, now or when an extension adds
  them later.

The witness the hero meets is then the one who took the money. An author's profile always comes first. (Q-695)

### The choice

One new step in the day rules, beside `daily_beats`, costing no model call. For each person in an active settlement it
takes the first of these that gives them something to do:

1. **an open trouble** that some kind could really answer here;
2. **their aspiration,** by its first need that isn't met yet. [NPC lives](npc-lives.md) says what that is. If it is
   only a matter of time, there is nothing to begin;
3. nothing. That is most people on most days.

A trouble that nothing can answer yet stays open and is never counted as dealt with, and it doesn't stand in the way of
the second. Until NPC lives is built, there is no second. Goals go on by their own beats (`daily_beats`), and no rule
reads their words.

Then it weighs:

- **motive:** the trouble or the need, and which kinds answer it;
- **character:** greed, caution, temper, warmth and candour, and leanings (law, gain, daring, mercy, honesty). A
  cautious, warm person who owes raises the coin. A greedy, hot one looks at the strongroom;
- **means:** whether the kind's *must* requirements (section 5) can be met at all. Nobody plans a burglary in a village
  with nothing to burgle.

A seeded roll picks at most one new undertaking per settlement per day. **No one becomes a criminal from nothing:** a
lawless kind needs a trouble *and* a character that allows it, and `why` says which. An aspiration is never enough. The
formulas are in section 16.

**Who is never picked:**

- minors; companions and the hero's partner or kin; the dead; those in the cells or sought;
- the main story's cast; a broker's keeper; a person in office; the watch; wayside strangers and roamers;
- anyone moved or sent away by a world fact, a beat or the game master, since that always wins over a reservation;
- **for a lawless kind**, also anyone a quest on offer or under way needs (`direction.protected`), since it could jail
  them. For a lawful kind only a quest under way counts (`offers=False`). In a town of ten, the wider rule would leave
  nobody;
- for a venture, anyone who already keeps a stall, shop or inn;
- anyone the author marks `settled`.

### Which places are active

A settlement becomes active on the day the hero first arrives at a place that belongs to it; at the launch, the one the
hero's first place belongs to. From then on it has its days for good, whether the hero is there or not. **No past is
made up for it:** its first undertaking can begin the next day at the earliest.

Caps, first values: 1, 2 or 4 live at once in a settlement (quiet, standard, busy), and 12 in the world. When the
world is full, nothing new starts and nothing under way is pushed out. When there is room for fewer than want to
start, the hero's settlement goes first and the rest take turns, the longest without one first, ties by id.

## 5. The kinds

A closed list in code, named in each world's own words (a heist, a stick-up, a raid on the granary): twelve in the first
catalogue, and six more after it (below). They share the record and the stages. **Each has its own requirements and its
own way of being settled.**

| Kind | Must have | How it is settled | It can end as |
|---|---|---|---|
| `burgle` | a strongbox; a look at it; a way in | the lock, then who notices, then what is really in it (section 7) | the haul and away; empty-handed; seen; caught |
| `rob` | a person or caravan on a known road; enough hands | a contest of the two sides' strength; people yield before they die | coin taken; driven off; caught later |
| `smuggle` | goods a law forbids, a buyer, a road | the posts the hero's own smuggling meets | paid; goods seized; seen |
| `sabotage` | a target's goods or works; a way in | as `burgle`, but goods or a day's making are destroyed | done; seen; caught |
| `revenge` | `wronged` by a named person; their place known | by its form: their trade, their name or a beating | done; failed; talked out of it |
| `blackmail` | something really known about someone with coin | the other's character and purse: pay, refuse or go to the law | paid; refused; reported |
| `venture` | a trade the market takes; the sum | **no roll.** It opens when everything is there, then lives by the market's own days | open; still short; closed later |
| `raise_coin` | a sum and what it's for | work, selling, asking: so much a day from real accounts | raised; not in time |
| `learn` | a trade, someone `able` in it who is willing, an hour and a place both can keep | asking, and both characters | **agreed**, or refused. What it leaves is the arrangement. The days of practice and the skill are npc-lives.md's |
| `search` | someone or something really somewhere | each step asks someone who could know; found when someone does | found; found too late; given up |
| `make_peace` | an open `quarrel`, **or** two who know each other with a side below 0 and no open trouble; a go-between both can bear | both characters, what happened, what is offered | mended: the trouble, if any, is settled and each side below 0 is brought up to 0; or worse |
| `help` | someone in real need | hands, goods and days | done; not enough |

**A lawful plan mostly turns on whether it has what it needs.** It isn't a dice roll that says a stall failed.

**Two first, the rest after.** `burgle` and `venture` are built end to end, through the hero's part in them and what
follows, before any other (Q-678). They are as unlike as any two here, so a record that fits both will fit the rest.

### Six more, later

The first twelve lean towards trouble. What they lack is ordinary life: work, what people owe each other, where they
live, whom they love and what they want from those who rule them. Six more kinds answer that (Q-697). They use the same
record, steps and moves, so they add nothing for the intent reading to tell apart.

| Kind | What sets it off | Must have | How it is settled | What lasts | Whose that is |
|---|---|---|---|---|---|
| `employment` | `wants_out`, or `out_of_work` after a stall closed or a stay in the cells | a maker, stall or inn of a market in reach where fewer named people work (`work_of`) than it has room for. (Positions today are a number on a market's maker, tied to no place) | the employer's view of them, and what each step found out | their daily round has the new place | occupation's, by `WorkChanged`, which `work_of`, `role_of` and the overlay a stall's keeper uses all read from that day; a stall opened later replaces it. Their old workmates stay whatever they were to each other. It makes a job and changes their day, and **pays nobody by name**: an employer's payroll goes to its settlement's households as a whole, as today. A wage of one's own needs the purses of section 18 |
| `collect` | someone else's open `owes` that names them. It is read from there, never kept twice, so debts made before this kind exists can be collected | the debtor's place known; a debt still open | both characters, the sum, how it is asked for: paid, paid in part, given more time, forgiven, or a quarrel | the trouble settled, or a `quarrel` or `wronged` | troubles. Coin moves only where one of them keeps a stall; between two people of one town's households there is nothing to move |
| `investigate` | `wronged` with no known doer. (Someone `missing` is `search`'s) | something really happened, and evidence of it exists (section 7) | a piece at a time, as the watch looks, by asking | they know who, and choose: the watch, `collect`, `revenge`, or silence | crime's `others`, whose evidence gains a finder |
| `relocate` | `wants_away`: after a wrong, a lost home, no work, or a pressure on the town | a settlement the hero knows, a road to it, a place there | the journey's days; then whether there's work there | their home and daily round are in the other settlement, and people know where they went | a new part: where someone lives now, read by `whereabouts` and by which settlement they belong to |
| `courtship` | a pair chosen by World lives (`family/lives.py`) | two adults, both free by family's partner check, both open to it | meetings; both characters; kin who mind | a tie, perhaps a wedding, or a hurt | **family's**, by its own changes |
| `organize` | a pressure or an issue several people share | a polity, and at least three people with the same grievance | who joins, and what the ruler's people notice | a petition, a bloc's influence, a crowd in the square | **politics'**, by its own changes |

**What each needs settled before it is built:**

- **`relocate`** could empty a small town. So at most one person a month leaves a settlement, never below six named
  adults there, never the only one who sells, heals or keeps the watch, and never anyone a quest needs. Its note lists
  every rule that asks where someone lives: the two above, the market's (whose households, which class), word's and
  politics' (allegiance, government, schism) all read the world's own rows today.
- **`courtship`** mustn't do a second time what exists. With the **World lives** setting on (as it is in a new game),
  `rules/family/lives.py` already pairs, weds, and gives children to the world's people, a season at a time
  (living-world.md, section 4). So this kind picks nobody: it is the way there for a pair that rule has chosen, seen in
  its meetings and talk, and without World lives there is none. Its note is family's. Adults only, always; nobody the
  hero is courting or wed to; nothing intimate shown.
- **`organize`** does nothing in a world without a government. It may raise what politics already counts. It never
  decides a sitting or starts an uprising itself. Politics' change for working on a government is the hero's alone
  today (`PoliticalActDone`), so its note adds one for other people.
- **`investigate`** may turn to what the hero did. Then the rule of warning holds (section 10): the hero sees someone
  asking around before anything comes of it.

### When something deserves a kind of its own

Only when all three differ from every other kind: what it must have, how it is settled, and what it leaves behind.
Otherwise it is the same kind with another aim and other words. By that test:

| Idea | Where it goes |
|---|---|
| nursing, caring for kin, rebuilding after a fire, feeding people | `help` |
| commissioning or mending something, finding rare goods | `help` or `search`, once goods come in (build step 6) |
| exploring a ruin for something, looking for a treasure | `search` |
| recovering stolen things | `investigate`, then `collect` |
| taking an apprentice | `learn`, seen from the other side |
| buying supplies, running a caravan, fencing goods | the economy's and crime's own work, not a kind |
| births, weddings, disputes in a family | family's |
| defying a ruler, a coup, a schism | politics' |
| escapes, rings that go on from job to job | out of scope (section 18) |

### A life, one undertaking after another

A smith wants to leave their master (`wants_out`). They look for a place elsewhere (`employment`) and are turned down.
The trouble stays open, so a month later they may try for a stall of their own (`venture`). It opens. A year on, someone
else wants to learn from them (`learn`). Nobody wrote that story, and the hero may have met them at any point in it or
at none.

Nothing new is needed for this: a failed undertaking leaves its trouble open, the 30 days' rest passes, and the choice
asks again. It won't pick a kind the trouble has in `tried`, so people try another way instead of the same one. **The
limit of two in a chain** (section 11) is for one person's harm answering another's. It doesn't count
someone trying again.

More kinds mean more variety, not more going on: the caps of section 4 stay as they are. So that a town doesn't see the
same thing twice running, a kind that ended there in the last 60 days counts half when the choice is made. Both rules
hold from step 1.

### A venture is a market stall, to begin with

The market's day already runs retail sellers: it stocks them, buys from them, taxes them and takes their earnings for
the households. A person's stall is one more of those. An inn or a tavern needs beds, meals and prices made in code,
which nothing does today; it comes later.

| What | How |
|---|---|
| **Whose it is** | the holder and the provider both have **the keeper's own id**, as every person who sells today. So it is open when they stand there, its prices follow their trust, a theft from it wrongs them, and the hero can buy a stake in it, all by rules that exist. **So whoever sells from a place already isn't fit for `venture`, nor for `employment`:** their id is taken, and nobody can take over a counter yet. The holder's `owner`, the account its earnings above its working sum are paid to, is the **settlement's households**, as for every retail seller. Were the keeper their own owner, the money would be paid from an account to itself and pile up |
| **Trade** | one group of goods that the settlement's own people buy, not banned there or held by a monopoly. One new stall for each group in a settlement |
| **Sum** | ten days of the market's wage. The pitch is rented, not bought |
| **Opening** | one change, `VentureOpened`, writes the holder (kind retail, the pot as its cash), and the provider and offers where the market chest stands (section 6). `WorkChanged` comes with it for the keeper's new work and hours. Once npc-lives.md is built, it also needs a keeper `able` in shopkeeping or in what the stall sells |
| **The keeper** | their row in `jobs`, and through it their day (section 3). `VentureClosed` comes with the `WorkChanged` that ends it |
| **Stocking** | its share is **a third of one day's local demand**, so it sells out each day and leaves the rest to the market's stall. Its margin is 140 in a thousand against the market's 150. The market buys from the lowest margin first, so without this difference the two ids' spelling would decide who sells |
| **Living** | its working sum is what it opened with. Cash above that goes to the households, as every stall's does: that is the keeper's wage. It pays its pitch to the treasury and hires nobody |
| **Closing** | looked at every 30 days: closed if it owes 14 days' pitch, or if its cash and stock are worth less than half of what it began with. At the next day's turn-over, if the keeper is dead or gone with no one running it for a child. `VentureClosed` empties its share and stops its pitch, as a hero's lost stall (`closed_profile`). When its stock is gone, a second one pays back the hero's stake as far as the coin goes, or tells them it's lost, then removes the provider, the offers and the account, its last coin going to the households |

These shares were tried on Starfall and on the hamlet of an older starter campaign over 200 days. At a third of a day's
demand the stall lives and so does the market's own. At a third of the market stall's *stock*, which the third draft
had, the newcomer took the whole trade and the old stall went broke.

Weddings and births stay family's, war and office politics', caravans the economy's. An undertaking may feed one of
them. It never does their work a second way.

**Later, not now:** kidnapping, killing for hire, escapes from the cells, plots against a ruler, rings that go on from
one job to the next.

## 6. Coin

Kinds that handle coin need a world whose economy is on. Without one they aren't picked.

- **A pot.** An undertaking that handles coin has an account of its own, `pot:<id>`, in the coin book beside the
  strongboxes and reserves. `UndertakingBegan` opens it. `UndertakingEnded` is refused while there is coin in it, and
  removes it. (Coin sent to an account the book doesn't know is counted as destroyed, so this order matters.)
- **Nothing is made or lost.** Every move is a transfer between two accounts, checked by the test that the world's coin
  adds up.
- **Only saving is capped.** What a pot draws from its settlement's households is at most a hundredth of their cash a
  day, and nothing while they hold less than half of what they started with. A hamlet's savings can't vanish into one
  plan. Every other sum moves whole, as far as the account it comes from holds it:

| Coin into a pot | From | Limit |
|---|---|---|
| saved or collected (`raise_sum`) | the settlement's households | the cap above |
| the hero's share, gift or loan | the hero's purse | what the hero gives |
| a haul | the strongbox | all that was in it, at once |
| a price paid to them (blackmail, smuggling) | the payer's account | what that account holds |

- **Where it goes at the end.** A venture's pot becomes the stall's cash. A haul stays in the pot for ten days (stage 4,
  `what follows`), so the watch can still find it. The hero's share goes to the purse on the night. After the ten days a
  debt's sum goes to whoever is owed (`household_of_person`) and the rest to the households its takers belong to. If the
  watch finds it first, it goes back where it came from.

### Whose money it is

**People still have no savings of their own, and this plan doesn't give them any.** A person's coin is their
settlement's households', unless they keep a stall or shop. So when a haul is shared out, it goes to the households its
takers belong to, and no one can say that Lucho is now a rich man. Debts between people are real records with real sums,
but what pays them is a pot or the households. Nothing on a card or in a prompt may say that a person has a purse, a
hoard or savings.

Purses for everyone would be a better base for lending, bribes and inheritance. They would also change the market's day
for every person in every world, so they need a plan of their own (section 18).

### What there is to take

- A strongbox holds 2 to 10 meals' worth of coin, filled each week from its owner's account (`crime/strongbox.py`).
  That is several days' wages: worth it for one or two people, not for a band. So **a burglary has at most two people in
  it**, the hero not counted, and the haul is what the box really holds.
- An author may make a place's strongbox richer (`strongbox_meals`), for a bank or a counting house.
- In the shipped worlds almost no building has a strongbox, because almost every seller is a market stall. So each
  settlement with stalls gets **a market chest** (Q-696):

| What | How |
|---|---|
| **Where** | at the settlement's `anchor`, where its market stalls stand, **if somebody's day brings them there**. A world may name who looks after it, in a new field on the place, `strongbox: {keeper}`: in the starter Market Square's is Elara. Frostpine Hollow has stalls and nobody at all, so it gets no chest: nothing there would ever be seen. **New stalls (section 5) stand at the same place** |
| **Trading there** | the chest and new stalls stand only at a public place where `market_trade.market_here` finds their settlement's market, or the hero could buy nothing from them. In a newly launched starter Market Square is a town with a market of its own. In a campaign brought up from before document version 25 it has no settlement, and there it gets neither |
| **Whose** | the coin is always from the settlement's richest market stall. The `keeper` is whoever looks after the chest: they find it robbed and are the one wronged. With none, only the stall loses. It isn't the place's `owner_id`, which would make everything lying in the square theirs and picking it up a theft |
| **What the rules need** | `places.has_strongbox` accepts a market chest at a public place, with a keeper or without. The victim, the finder and how long an opened lock stays open come from the keeper. `strongbox.filled` is told the account to fill it from. Its lines say "the market chest" |
| **How much** | the same 2 to 10 meals, but **at most a quarter of that stall's cash**. Coin only |
| **How often** | once emptied, by anyone, it stays empty for 28 days. The weekly rule can't hold this: `strongbox.filled` fills whenever the week has changed, so a chest robbed on a Sunday would be full on Monday. A market chest's record gets `empty_until`, a campaign day. `StrongboxTaken` carries it, the day it was emptied plus 28, whoever did it, and `filled` looks at it before the week. Opening it while it's empty doesn't start the time again |

The launch copies only the fields of a place it names (`published_world_setup.py`), so the new one is added there,
checked, with a test that it reaches a launched campaign. So are, later, a person's `ties`, `keeps_to_place`,
`settled`, `trades` and a goal's `aspires`: people are built there field by field too. A step's `kind` goes into
`RoutineStep`, which refuses a field it doesn't know, and a routine's `job` into `NpcRoutine`. A campaign launched
before this keeps the world it has.

The chest is there for the hero as well as for everyone else. The last two limits matter: refilled each week like other
strongboxes, one thief with no one to see them would empty a hamlet of coin in about 200 days.

## 7. When people break the law

This is the flaw the owner named, so it is worth having even if the hero never overhears a word.

### One set of rules, two records

**The rules are shared.** Who could see it, who noticed, what each decides to do and what is there to take are one set
of functions for the hero and for everyone else. Today `crime/notice.py` reaches for the hero at every turn, so passing
it another doer isn't enough: a burglary two valleys away would be judged by the weather over the hero's head. Each act
is given **one context**, built once, and the shared functions read nothing else about the scene:

| In the context | For the hero, as now | For another person |
|---|---|---|
| `doer` | the hero | the member doing it |
| `victim` | the owner | the same; a market chest's keeper, or none |
| `place`, `minute` | the hero's place, the clock | the window's place and the minute it is settled |
| `band` | the action check | the roll in the next table |
| `law` | `law.law_at` there | the same, asked with the place |
| `cover` | the weather, dark and shelter there | the same (`weather.here` already takes a place and a minute) |
| `present` | the scene's people, the party left out | those `routines.whereabouts` puts there at that minute |
| `regard` | each one's trust in the hero | each one's regard for the doer (next table) |
| `due` | counted from the clock | counted from `minute` |

`present`, `notices`, `decide`, `decisions` and `cover` take the context. The hero's calls become thin wrappers that
build it from what they read now, and a test holds the hero's results to exactly what they were. What `decide` is told
of someone's character comes from `profile_of`, or from their bent (section 4).

| What the hero's act has | What another person's has |
|---|---|
| The action check (`checks.check`) | A d20 and a skill against the same difficulty, with the same bands by margin. **Skill:** +3 for work outside the law (`economy/crime.FENCES`), +2 for caution 4 or more, +2 for each done step that helps (a look, a tool) |
| Who is there: the hero's place | Who is there: `routines.whereabouts` at the window's minute |
| Trust in the hero | **Regard for the doer**, always passed in and never read from the hero's trust: 50 (trusting) for kin and a partner, -50 for someone with an open trouble against them, else 0 |

**What each decision becomes** when the doer is someone else. `notice.decide` is shared; the hero-only answers to it
(`steal.react`) are not:

| Decision | What it becomes |
|---|---|
| `arrest` (a guard saw) | caught there: charged, and to the cells |
| `call` | a report at once. The doer gets away empty-handed |
| `attack` | driven off and hurt, empty-handed; then a report as `call` |
| `report_later` | a report at their next step, as now |
| `hush` | a tenth of the haul from the pot to their households, and quiet; a report if there is no haul |
| `ask_back` (kin robbed by kin) | no report; a `wronged` trouble |
| `quiet`, `let_go` | no report. They may still tell the watch if asked |

**Whether a noticer knows the doer** is one reading, `rules/acquaintance.knows(one, other)`. Living in one town isn't
enough to put a name to somebody:

| It says | When |
|---|---|
| `name` | kin, household (the same written `household`, or asleep in one *building*: a whole town is one place in places), workmates; a written relationship, or later a [tie](social-life.md); an open trouble between them; the other sells, heals, keeps the watch or holds an office in their settlement; or both belong to one hamlet or village, where everybody knows everybody |
| `face` | otherwise, both belong to the same settlement |
| `none` | a stranger |

In the deepest dark or weather (`cover` 3) it is one step less, except for kin, household and workmates. There are no
disguises in the game; if they come, they come here. A noticer who can't name the doer still reports what they saw.

**Coin only, at first.** People have no packs, so others take a strongbox's coin and leave its things. Goods, fences and
recognized loot come with a later version. The hero is never handed goods whose theft the law has no act for.

**The records are separate where the consequences are.** Fines, standing, the arrest and the hero's case history belong
to the hero alone. Other people's acts go in a part of the law section, `others`, with **its own count of the past**.
The hero's is read to tell a first offence from a second, so nobody else's may enter it.

| Field | What it is |
|---|---|
| `act` | id, the law it was done under, place, the account robbed, coin taken, the minute |
| `seen` | who noticed, and what each decided, due when |
| `evidence` | each with its kind, source, day and who it points to |
| `state` | the case's: `unknown`, `reported`, `settled`, `closed` |
| `doers` | **each with a state of their own**, since one may be caught while the other runs: `free`, `charged`, `held` (the place and until when), `sought`, `dropped`, `served`, `dead` |
| `wanted` | on a doer who is `sought`: the reward in meals, since when, and whether it has been paid |

### How the watch gets there

- **A crime is known** by a report, or when the box is next looked at: its owner's next working hour there, or eight in
  the morning at a market. Then it is `reported`, word goes about with no name in it, and the one robbed has a trouble.
- **By evidence that exists, not by a daily roll for the culprit.** Four kinds:

| Evidence | Where it comes from |
|---|---|
| `witness` | someone in `seen`, when they report or are asked. It points to the doer if they know their `name` or their `face`, and says which. From a stranger's eyes it says what happened and points to nobody |
| `seen_before` | someone who noticed one of its steps |
| `tool` | left behind when the lock's band was a failure; it points to whoever got it |
| `told` | someone informed, the hero included, or one of the two confessed |

- Each day the watch works on its oldest reported act and asks one person or looks at one thing. A seeded roll decides
  whether it finds that piece. After 30 days with no charge the case is closed unsolved.
- **A charge** needs one `witness` who knew the doer by name, or two pieces from different sources that point to the
  same person. A face alone is one piece.
- **Where no law holds**, or there is no watch, the act is still an act: someone is wronged and word goes about. Nobody
  is charged.
- **A corrupt watch** (`law.corrupt`) may lose one piece, once, for two meals from the pot.

### How it ends

| What | Its end |
|---|---|
| **Taken** | by the watch: to the cells from where their day has them, for 7, 14 or 30 days by the act's severity, then home (Q-694). It is their state `held`, which `routines.whereabouts` reads as it reads those the hero brought in |
| **Ran** | some of those charged. They are **at a real place** within two days, chosen by the seed and held by a `sought` reservation: one with no settlement, no watch, and nobody whose day brings them there. An inn the neighbours drink at is no hiding place. The hero can meet them, fight them and take them in. With no such place, they don't run. After 60 days the law drops it and they come home, but not while the hero has a job or quest to bring them in, or has them in tow |
| **On the board** | those who ran. **Today the board knows only the author's:** `wanted.terms` reads `wanted_by` from the world. It is taught to read a `sought` doer's entry too, the author's first, and gives both in the same shape, always `alive_only`. `wanted`, the board, taking in, brokers' bounties and "no assault to fight them" all go through `terms`, so they follow. The world's own `wanted_by` is never written to. The reward is fixed when they run: half of what was taken, divided by the number who did it, from 1 to 20 meals for each, paid as now (`livelihood.payer_for_place`). Someone sought for two acts has one entry, the older |
| **Brought in by the hero** | by the rules that exist, to the same `PersonDelivered`. **It gains an `act_id` and an `until`**, the day the rule worked out. With them the doer becomes `held` until that day, all their acts are answered for, their reward is marked paid and the escort ends. It neither reads nor writes `law.delivered`, which refuses the same person twice and keeps them for good, so someone can be brought in again for a later crime. Without them it holds for good as now. It has to be that change, because a broker's bounty, a quest to bring someone in and the companions' opinion all look for it. **People an author made wanted stay held for good.** Releasing them would put them back on the board to be caught again every month |
| **Killed by the hero** | a killing like any other, since the law wants them alive. They leave the board and nothing is paid |
| **The case** | settled or closed, then folded into `others`' own count |

**People go home afterwards.** Someone with no daily schedule stays where they were last recorded, which would leave a
released burglar living in the cells. A creed's service already has an exception for this in `whereabouts`. Cells and
reservations join it.

### Limits

No killing off screen in the first version: someone robbed is hurt at worst. No sexual crime, ever, and nothing with a
child as doer or victim. A setting turns lawless undertakings off. The hero isn't blamed for others' crimes in the
first version (Q-686), and crimes against the hero come later (Q-685).

## 8. How the hero finds out

| How | What it gives |
|---|---|
| **Overhearing** (a new topic kind, `undertaking`, in ambient talk) | One fact. A ⚑ line. Always two people who are at the hero's own place at that hour, best of all a meeting they walked in on |
| **Listening closer** | One more on a passed check. Failing is noticed: they stop, and one may have a doubt |
| **Being told** | Someone who trusts the hero, or wants something, brings it up, as asks work today |
| **Seeing a sign** | A step's person at its place in its hour: Lucho outside the counting house, two days running. Or two people together who don't usually meet |
| **Word** | Afterwards, as news |

**Since the Vesper-9 playtest (2026-12-22):**

- Listening in on two named people is this section's own way of finding out (`moves.listen_choice`), when something is
  live between them.
- Two plotters seen together are told in the turn ("You notice X and Y talking something over"), not only on the
  People card. "What were they up to?" is answered from what the hero knows.

### What the hero knows

Each fact is kept apart, because some of it will be wrong:

| Field | Example |
|---|---|
| `fact` | one of `who`, `what`, `where`, `when`, `why`, `how` |
| `value` | Thursday night |
| `from` | overheard from Lucho; told by; seen; asked; word |
| `day` | when the hero learned it |
| `state` | `heard`, `confirmed` (a second source, or their own eyes), `contradicted` (two sources disagree) |

**A fact can be false.** Members who doubt the hero may give them a wrong day. The card then says "Lucho says
Thursday", and nothing on the screen or in what the server sends hints that it isn't so. It turns `contradicted` only
when the hero learns something that disagrees.

### What must not slip out

- The card has **no title that gives it away**. Until `what` is known it is "Something Lucho is up to". Each piece of
  colour belongs to one fact and is made when that fact is learned, so there is never an unheard reason or name
  waiting in the save's public part or in a prompt.
- The talk writer gets what these two **may say here**, and that they are holding something back. It isn't told what.
  Code makes that list for each talk: the one or two facts it has picked to be heard, each as its type and its value
  ("when: Thursday"; "a detail: the old man does the count"), with how the speaker feels about it. Nothing else of the
  undertaking goes with it: not its kind, its aim, who leads or why. That is enough for a natural line. The check
  talk has now (`talk_lines.check`) holds the lines to that list: one that adds a name, a number, a time or a cause
  fails. It also refuses every sum of coin, listed or not, so a sum is never the fact picked to be heard.
  The forwarded review would have given it the secret with an order to keep it. Omnix's rule is that a speaker's
  secrets are never sent to the model, because a model told a secret sometimes tells it. That rule stands.
- Suggested replies, the narrator, the memory writer and the game master's prompts and proposals read only what the hero
  knows. The payload test of section 14 holds them to it.

### Within earshot, out of doors too

Today ambient talk in a town's open ground is only the hero's companions' (`ambient_talk.earshot` gives `party`
there); everyone can be overheard only in a room or a camp. Two people with a plan in Market Square would never be
heard at all. So this one kind of talk can be heard wherever real-time chatter can (`chatter.hearing`, Q-668): at the
hero's exact place, indoors or out, except where the author wrote `talk: none`. The other kinds stay as they are.
Nobody is overheard from another house, or from across the town.

### Lowered voices, and chatter

Lawless talk isn't said in front of the hero unless the speakers don't mind strangers, or the place is their own. The
hero sees two people lower their voices and can choose to listen. Lawful plans are spoken of openly.

Real-time chatter keeps its rule: nothing said in it becomes true. When two people in the room really have something
going, chatter may show **a cue that code wrote**, such as "They lower their voices when you look over", with a
**Listen** button. The cue says nothing of what it is about. Pressing it is a turn, and the turn decides what is
learned (Q-681).

## 9. The hero's moves

The card's buttons are the sure way. Typed words are read into the same moves, only when the hero knows of a live
undertaking, and where the reading is unsure the game asks which was meant. Both go through the same rule, with the
same checks.

| Move | Needs | What it costs or risks | What it changes |
|---|---|---|---|
| **Ask in** | a member here, `what` or `who` known | a refusal is remembered; some ask for proof first | the hero `invited`, `taking part` or refused |
| **Help** | a step open; for coin, the purse | the time, the coin, the thing; seen doing it | that step `done`, with the hero in `who` |
| **Advise** | taking part | if it goes wrong, they know whose idea it was | the window, the way or the aim, if the leader agrees |
| **Spoil** | a step the hero does or can reach | a check; whoever notices has a doubt | that step `spoiled`, looking `done` |
| **Ask about it** | a member or someone who could know | a third question in a day is a doubt | one more fact, true or not |
| **Warn** | `what` or `where` known; the one affected, here | members may learn of it | believed or not, by trust and by how much the hero's facts hold; then a guard, a moved strongbox, a changed lock |
| **Inform** | the law, a rival or a broker, here; at least two facts | the same; a price can be asked: at most 3 meals, once, from that person's account or the watch's treasury | they act on **what the hero told them**, wrong or right |
| **Turn someone** | a member alone with the hero | they may tell the others | they leave, or keep the hero's secret |
| **Answer the need** | `why` known | the coin, the thing or the time | the trouble `settled`; the undertaking loses its reason and usually ends |
| **Threaten** | a fact they would pay to keep quiet | they may pay, refuse, or come after the hero | coin from the pot, and a trouble with the hero as its subject |
| **Take it over** | taking part, the leader's trust lower than the hero's among the members | the leader becomes a rival | the hero leads (`hero.leads`); the old leader is a `partner` |
| **Do it first** | `where` known | an ordinary crime or purchase of the hero's, by its own rules | the aim is gone; they find out on their day |
| **Be there** | `where` and `when` known | section 11 | the window is played |
| **Leave** | taking part | early, nothing; after the last step, a doubt or worse | the hero `left` |

**Before coin is paid or something can't be undone, the card says so**: what it costs, and what the hero can tell of
the risk. It never shows a hidden chance.

**Joining, infiltrating and betraying are the same opening with different moves after it**, and the player can decide
between them on the last night.

**Since the Vesper-9 playtest (2026-12-22):**

- Each move's name says which undertaking it belongs to, so typed words can reach it.
- Coin put in is the sum named; it is asked for when none is, and refused above what the hero has. Before, any sum
  took the whole purse.
- What is told says what was done, where and for whom, and that a take hasn't been shared out yet.

## 10. What they think of the hero

The first draft kept one `belief` for this. It mixed three things, now apart:

| What | Where it's kept | Values |
|---|---|---|
| **How they feel about the hero** | where it is today: trust and memories | unchanged |
| **The hero's part in it** | `hero.part`, one for the whole undertaking and the only place it's kept, with `hero.leads` | `none`, `invited`, `taking_part`, `excluded`, `left` |
| **What a member holds against them** | `doubts`, a list for each member | each with what, who saw it, the day, and its weight |

- **A doubt always has a reason someone could have.** A member saw the hero with the watch; a step the hero did turned
  out bad; the place was plainly warned; too many questions. Each points to a committed event and to who noticed. How
  suspicious a person is comes from adding up their doubts. There is no hidden meter that drifts.
- **Thinking isn't knowing.** The engine keeps that the hero *did* inform, and separately that Lucho *thinks* so. He can
  be wrong, and he can be right for a bad reason. A doubt can be answered: a good account, a friend's word or a proof
  strikes it out.
- **Members talk.** A doubt passes to another member when they next meet, with the first as its source: at a meeting of
  theirs, or on any day whose round has them both awake in one place. That is looked at once, at the day's turn-over,
  at eight, noon, six and nine, and only while there is a doubt someone hasn't been told.
- **Then they act,** by how much they hold: they ask; they leave the hero out of a step; they give a false day to see
  what happens; they confront or exclude them; they call it off.
- **Finding out** works the same way: an informer is named by someone who was there, a witness talks, the bag is empty.

### The rule of warning

One rule for everything that could land on the hero from an undertaking:

> Anything that would cost the hero coin, things, health, freedom or a person's good will for long is shown first. The
> hero gets at least one sign in the world after its cause and before it lands, and at least one turn in which they
> could act on it.

Examples of a sign: someone asks where the hero was last night; a date is changed and the hero hears it from someone
else; a friend says Lucho has been asking about them. **Being caught in the act is the exception**, since the hero
chose the moment. So is a fight the hero starts.

## 11. The day itself

### When it happens

The world already lives a turn's time in pieces, cut at each midnight. In each piece people are placed as they are **at
its end**, then the law has its tick. So **each window's start and end becomes one more cut**. At such a cut three
things run and no more: people are placed as they are at that minute, **other people's** law has its tick (`others`),
and the window is settled. A burglary at two in the morning meets who was there at two, not at six.

**The hero's own law doesn't run at a window's cut.** Who walks in on the hero, who knows the stolen ring on their hand,
alerts, reports and bounties run where they run today, over the whole of today's piece; so do curfew, word, trips and
the pressures. Somebody else's burglary never has the hero judged halfway along their road.

**Nothing is skipped by that.** Each of those systems is handed the piece's start and end and does everything that falls
between them, at the piece's end as today, so a cut that leaves them alone takes no minute away from them. What a window
needs of them at its own minute it asks for at that minute: who is at a service comes from `whereabouts`, the law, the
weather and the dark from the act's context. Ordinary meetings need no cut either.

A window has two events, and they are never the same thing:

| | When | What it means |
|---|---|---|
| `WindowOpened` | at its start, if the hero takes part or lies in wait, or stands there in plain sight | it has begun; the hero's turns there are played while it is open |
| `UndertakingSettled` | once, at **the act's minute** | what happened, with who was there at that minute |

The act's minute is the window's start when the hero has nothing to do with it: the start was chosen as the hour when
fewest are awake there, so nothing is won by rolling another minute inside it. Played with the hero, it is the minute of
the turn that did it. Left to the end, it is the end. Witnesses, cover and the watch are always asked for that minute.

Steps need no cut. Each is worked out at its own last minute, asking `routines.whereabouts` who was at that place then,
with `since` the piece's start. (Left out, nobody's day has turned, and someone in the hero's scene would never go.)

- **The player's act comes first.** What a move does directly (a guard set, a box moved, a report made) is part of the
  move's own result, before the world's time passes. So a warning given this turn counts against a burglary due later in
  the same turn. Only what it *leads to*, such as a doubt, waits for the consequence steps after the world's tick.
- **On a journey the hero is on the road, not at its end.** The turn applies the arrival first and then lives the time,
  so the world's clock would find the hero standing at the far end all the way there. The scheduler is told how many of
  the turn's minutes were the journey's. (A setback or a forced sleep can run the turn on after arriving.) At a window's
  cut inside them, the hero, the party and anyone in tow are on the road, at no place, and nobody is recorded as present
  at the far end. `whereabouts` gets a value of its own for this: an empty place won't do, since it falls back to where
  the hero is recorded. The rules that read the hero's place today go on as they are.
- **The hero isn't part of it:** it's settled at the window's start, off screen, by the kind's rules. If the hero is
  standing there in plain sight they wait, as they would for anyone. If the hero goes before the end, it is done at the
  window's end, with those who are there then. If the hero is still there at the end, it is missed, and put off once.
- **The hero takes part, or lies in wait there:** it stays open until its end and is played. If they do nothing, it's
  settled at the end without them.
- **The hero takes part but isn't there:** the others wait until the window's end, then do it without them or call it
  off, by the leader's caution. The absence is a doubt.
- **Several at one cut** go by start, then by id. Each is settled on the world as the one before left it.
- **Saving, loading and undo** need nothing special: a turn is all or nothing, and the window is a date in the save.

### Time that would pass it by

One function, `expected_at`, gives the next time the hero **believes** something is on that they take part in or mean to
be at. It reads only the facts they know. The real window would give a false day away: the game would stop them on a
night they weren't told of.

| What passes the time | What happens |
|---|---|
| A wait or a rest | stops at the expected time, as a named wait stops today when a need reaches a new stage |
| A journey | the card and the travel answer say it won't be back in time. It isn't stopped |
| Time away from the game | stops short of it. Closing the tab never loses a night's work |
| Anything else (a long craft, the cells, a setback) | passes it, and counts as not being there |

### On screen

It is played with the rules that exist: locks, sneaking, guards, a fight, a chase, an arrest. What the others do is
their own check, told by the narrator. The steps taken are what the hero finds there: the way in is open or it isn't.
**The last choice stays open to the end:** hold the door, cut the rope, or take the bag.

The haul is shared as agreed. Taking more is a theft from them, and they know how much was there.

### Afterwards

- **Memory and trust**, for everyone it touched, by what each of them knows the hero did.
- **The law on the hero.** Helping is an offence, `accomplice`, one step less severe than the act helped. It needs both:
  the hero **knew** what it was for (`what` learned before helping), and what they did was one of its steps or being
  there. Buying a man a rope without knowing is no offence. (Q-692)
- **Having informed** clears only what the hero did **before** they told the law, or what the law asked them to do
  after. Going on to share the haul is an offence again.
- **What grows from it.** A wrong leaves a trouble, and that trouble may begin another undertaking, `revenge` against
  the hero included, after its warning. A chain of one harm answering another goes at most two deep. Someone helped may
  bring the next idea to the hero first.

## 12. How it is told

### Beside quests

An undertaking isn't a quest: it has no objective, since the hero's aim is theirs to choose, and it doesn't count
against the quest limits. Its card sits in the Journal's Quests tab under **What people are up to**: what the hero
knows and from whom, when it is due if they know that, what they can tell of people's doubts, and the moves that fit
now. When it's over the card says what was known, what the hero did, how it ended **and why**.

A person in it, or against it, may still **offer a quest** about it through the rules for leads: the counting house asks
for a guard on Thursday.

### Twists

The game master's stories may take up a live undertaking as their ground, once the hero is involved. A twist is one of
two things:

1. **something already true in the save that the hero hasn't learned**, brought to light; or
2. **a new event, with a cause and a time**, that passes the checks every event passes: the owner moved the money this
   morning, because he was warned.

"The money was never there" can't simply be declared. It would change what was already so.

### What the model is asked

| Call | When | What it returns | If it fails |
|---|---|---|---|
| The talk overheard | the talk-line job that exists | lines, from what may be said | no lines; the fact is still learned and on the card |
| The colour of a fact | off the turn, when that fact is learned | a name, the reason in a sentence, or a telling detail | the world's plain words for its kind |
| An answer to a move | the speaker's answer, as now | a line | as now |

No turn makes more calls than today. One the hero never hears of costs no model call at all. World text and the
player's words remain data in every prompt.

## 13. Settings

- **What people are up to:** Off, Quiet, Standard (default), Busy. Off starts no more and lets those under way end.
- **Crime among the world's people:** On (default) or Off. Off leaves only the lawful kinds. The hero's own crimes
  aren't affected.

**A setting stops what hasn't happened and undoes nothing that has.** With crime off, a lawless undertaking whose window
hasn't been settled is dropped. One already done keeps its act, its evidence and its haul, and the law finishes with it:
cells, board and all. Anyone in hiding still comes home.

Both take effect at the next day. An author may set either for their world, give a kind its name, forbid a kind, or
write a trouble or an undertaking that begins at launch or on a fact.

## 14. Storage, owners and changes

- **The section** `undertakings`: `troubles` (at most 60 open), `live` (12), `ended` (the last 20), `rested` (each
  person's last day in one), `bents`, and `places`: for each active settlement the day it became active and the day
  each kind last ended there. At those numbers it must stay under 60 KB; the document's size gate is run there.
- **The law section** gains `others`, at most 60 acts, a settled or closed one folded first into its own count, never
  one with a doer still `held` or `sought`. A market chest's haul record gains `empty_until`.
- **The coin book** gains `pots`, as an account part, so the count of the world's coin includes them.
- **The changes:**

| Owner | Changes |
|---|---|
| undertakings | `TroubleBegan`, `TroubleSettled`, `UndertakingBegan` (opens its pot), `StepPlanned`, `StepTaken` (state, what it gave, who noticed), `PlanChanged` (window, way or aim, and whose idea), `MemberChanged`, `WindowOpened`, `UndertakingSettled` (result and cause; stage 4 begins), `UndertakingEnded` (its pot empty and gone; writes `rested`, the place's last day for the kind, and the trouble's `tried`), `SettlementWoke` (a settlement becomes active), `CharacterKept` (people into `bents`, made by whichever rule's decision their bent settled) |
| the hero's side | `UndertakingLearned` (one fact), `HeroPartChanged`, `DoubtRaised`, `DoubtAnswered` |
| crime | `OtherActCommitted`, `OtherActMoved` (the case: reported, evidence, settled, closed), `OtherDoerMoved` (one doer: charged, held, sought with the reward, dropped, served, dead); `PersonDelivered` gains `act_id` and `until`; `StrongboxTaken` gains `empty_until`, set only for a market chest and only when coin came out |
| economy | `VentureOpened`, `VentureClosed`, and the coin transfers that exist, with a pot as an account |
| occupation | `WorkChanged` (into `jobs`, at most 150; section 3 says when a row goes) |

- **Files:** `rules/undertakings/` with `troubles.py`, `bent.py`, `choose.py`, `kinds/` (one file a kind: its
  requirements, steps and settling), `steps.py`, `day.py`, `window.py`, `moves.py`, `doubts.py` and `view.py`.
  `rules/crime/scene.py` builds the context of an act (section 7), `rules/crime/others.py` owns other people's acts,
  `rules/economy/ventures.py` a person's stall. A new mechanic `undertaking` goes into `PipelineMechanic`, with a row
  for every change in `MECHANIC_OWNERS`, `CHANGE_WRITES` and `rules-coverage.md`. Shared with
  [social life](social-life.md), and built here first: `rules/occupation.py` (work), `rules/acquaintance.py` (who knows
  whom), `rules/meeting_places.py` (where one can meet) and the reservations `whereabouts` reads.
- **Where it runs:** troubles, choosing, planning and stalls' 30-day look in the day's turn-over, after the economy's
  day; steps and windows in the scheduler's pieces, after the law's tick; a move's direct effect in its own resolution;
  what it leads to in a consequence step after the quests and before crime's.
- **The same campaign replays the same.** Every roll is named by its purpose, the undertaking's id and the day. Choices
  between equals go by id.
- **Undo** takes everything back with the document. Colour for an undone fact is refused, as leads' are.
- **An old campaign** gains empty parts in a new document version. The settlement the hero is in becomes active that
  day, and others when the hero next comes to them.

### What leaves the server

The save doesn't go to the browser, and the player's view sends only named parts, so a new section is hidden by itself.
**A turn's report is the other way round:** it sends every change whole unless a rule trims it
(`quest/story.public_change`). These hold from step 1, when there is already something to hide:

- **Every change in the table above is left out of the report**, from its changes and from its changed sections. Even a
  bare type would say that someone had committed a crime. `UndertakingLearned` and `HeroPartChanged` are sent, as the
  hero has them. A test walks every change type this plan adds and fails for one with no rule.
- **The world's time is reported as one piece.** Each piece reports its minutes today, so a cut at two in the morning
  would show as two and four hours. The report sends one `WorldTicked` with the turn's total.
- **Where people went** (`WhereaboutsChanged`) is reported only for people coming to or leaving the hero's place. Today
  it sends everyone. `GET /spatial-state` likewise, and the one playthrough test that reads everyone there asks the
  campaign instead.
- **A reservation shows an innocent activity**, from a short closed list ("out and about", "seeing to something"). That
  is what the presence line, the narrator and the map say. The real one stays in the step. The closed list is also how
  `whereabouts` knows a last place was only lent (section 7). Once ordinary meetings exist, a meeting of two says what
  an ordinary one would ("having a drink with Elara"), from the same list, or the words would give it away.
- **Coin moves** to or from a pot are left out of the report, the hero's own payment or share aside. So is a strongbox
  filled (`StrongboxRolled`) or emptied (`StrongboxTaken`) because somebody else opened it.
- **Word of a crime** (`WordMade`) carries no doer until they are charged.
- **The game master's digest** and the chronicle get an ended undertaking only as far as the hero heard of it.
- **The payload test** takes a campaign with live undertakings, of which the hero knows nothing, and searches everything
  a turn, a load, the inspector and each route sends, and every prompt, for their ids, reasons, places and times.

## 15. Owner questions

**All decided by the owner on 2026-12-20, each as recommended** ("for decisions, go with recommended"; on Q-698, "i
agree"). **Changed** marks a recommendation altered since the first draft.

| Id | Question | Decided |
|---|---|---|
| Q-677 | **Do people's undertakings go on without the hero?** | Yes. It is what makes the choice matter |
| Q-678 | **Which kinds?** | All twelve of section 5. **Changed:** `burgle` and `venture` complete first, then the rest in groups. A venture is a market stall at first; inns and taverns later |
| Q-679 | **May anyone turn to crime?** | Only with both a motive and a character that allows it; never the protected, the young, companions or kin |
| Q-680 | **How is it overheard?** | Lawful plans openly; lawless ones only as lowered voices the hero may choose to listen to |
| Q-681 | **Does real-time chatter lead to one?** | Through a cue and a Listen button. Chatter's own words still never become true |
| Q-682 | **Is it a quest?** | No: its own card under "What people are up to", with no objective. People in it may still offer quests |
| Q-683 | **Must the player say which side they are on?** | Never. The engine compares what was done with what each person has reason to think |
| Q-684 | **How does suspicion rise?** | Only from things a member could have seen or heard. **Changed:** one rule of warning covers every serious consequence (section 10) |
| Q-685 | **May the world's people rob the hero?** | Later, and on its own switch. Losing things to an unseen roll needs care |
| Q-686 | **May the hero be blamed for someone else's crime?** | Not in the first version |
| Q-687 | **May anyone die in one, off screen?** | Not in the first version; hurt at worst. In a scene with the hero, the fight rules decide as always |
| Q-688 | **Can companions help or object?** | They judge it by their leanings, as they do any deed, and may help on the day. Their own undertakings wait |
| Q-689 | **May the hero start one?** ("Let's rob the bank.") | Yes, as the last step: the same record with the hero as leader |
| Q-690 | **How many at once?** | 2 in a settlement at Standard, 12 in the world |
| Q-691 | **May the game master add a twist?** | Yes, once the hero is involved. **Changed:** only by revealing what is already so, or by a new event with a cause |
| Q-692 | **Is helping a crime?** | Yes, `accomplice`, if the hero knew. **Changed:** telling the law clears what came before it, not what comes after |
| Q-693 | **May ordinary life give people small troubles** (a debt, a quarrel, a lost thing) **the world's author didn't write?** | Yes, at most one a week in a settlement, beginning that day and recorded. Without it most towns have nobody with a reason to act |
| Q-694 | **Do people who are caught come back?** | Yes, after 7, 14 or 30 days by how serious it was. Otherwise a long campaign empties its towns. People an author made wanted stay held, as now |
| Q-695 | **May code decide the character of people the hero hasn't met?** | Yes, from the campaign's seed, and it stays theirs once it has decided something they did, as a burglar or as a witness. Otherwise only people the hero has met could ever do wrong |
| Q-696 | **May every market have a locked chest that can be robbed**, by the hero too? | Yes, with what strongboxes hold today, at most a quarter of a stall's cash, and empty for 28 days after. Most shipped towns have nothing else to burgle |
| Q-697 | **Should ordinary life get six more kinds later** (finding work, collecting a debt, looking into something, moving away, courting, organizing)? | Yes, after `burgle` and `venture` have proved the ground. Work, debts and looking into things come with the first groups. Moving away, courting and organizing come last, each after a short note with family or politics. A new idea gets its own kind only if it passes section 5's test |
| Q-698 | **Should people also meet for no particular reason**, away from the hero (a drink with a friend, a call on a neighbour)? | Yes, after its own short note, and, by Q-700, before the later kinds instead of last. Meetings that belong to an undertaking come from the start. Ordinary ones need something the game doesn't keep yet: who is friends with whom. Nothing would be written down unless a meeting changed something. The note is [social-life.md](social-life.md) |

**Raised while building step 5 (2026-12-20), open:**

| Id | Question | Recommended |
|---|---|---|
| Q-717 | **Does telling the watch after the act clear the hero's part in it?** Section 11 says informing clears what the hero did *before* telling the law. Told before the window, that is plain. Told after the act, everything the hero did came before. | **No.** After the act, the hero's word is a piece of the case against the others, and their own part stays on the record as an accomplice's, found only if someone saw them or names them. Otherwise anyone could take part, take nothing, and tell afterwards for free. **Built this way** until the owner answers; the other way would clear an accomplice act not yet known to the law when the hero informs |

**Raised while building step 6's more crime (2026-12-21), open.** Built on the recommendations where they say so:

| Id | Question | Recommended |
|---|---|---|
| Q-718 | **How does `rob` meet the economy's caravans?** A caravan under way is lost today by the economy's own roll, its cash sunk. People setting upon one needs that loss to go to their pot, as an economy change of its own. | **A change `CaravanRobbed`, the economy's**: a caravan on a road within a day of the robbers' settlement, its cash into the pot and the load lost as now; the robbers' strength against its guards decides; the owner's will to send another falls as for a loss. **Built this way** (2026-12-21) |
| Q-719 | **What does `smuggle` carry, for people who aren't the hero?** The posts and their customs exist for the hero's goods and the caravans' loads; nobody else holds goods that a law forbids. | **Goods held by people (Q-720) first**; until then, none. A smuggler would be someone who keeps a stall and sells a forbidden good bought where it is lawful, met by the posts as a caravan's load is. **Built in part** (Q-736): what is smuggled is the duty, not a forbidden good |
| Q-720 | **Goods and fences: may people hold goods of their own?** Today only stalls, markets and the hero hold goods; a burglary takes coin only. | **Yes, a few rows a person** in a new part, so a haul of goods, a fence who buys it at a third, and a sabotage that spoils a shop's stock can be real. A new document version. **Built this way** (version 67, the `homes` part's `goods`; `fence`) |
| Q-721 | **Does `sabotage` take anything from the market's goods?** Built, it is a crime with nothing taken: a `wronged` for the one it lands on, a case for the watch. | **Not until Q-720**: then it spoils the place's stock rows. **Built this way**: a sabotage done spoils the stall's largest stock, three units at most |
| Q-722 | **What is `blackmail` reported as?** The law has no blackmail; it has `threat` (severity 2). | **A `threat`** by the blackmailer against the one leaned on, told by them, worked as any case. **Built this way** |
| Q-735 | **Does the law hear of a caravan robbed?** *Open.* The road has no place, no scene and no watch for `crime.others` to work. | **Not yet**: its owner's word of the loss reaches its market as a caravan lost does; a case, a bounty and the hero's part wait for a road's own scene |
| Q-736 | **Who buys what a smuggler carries?** *Open.* With goods of their own (Q-720), a person could carry a forbidden good; but the customs posts meet only the hero and caravans on a road, and only a fence buys a forbidden good. | **Both**: goods a person holds are carried past a customs post into another region, undeclared, and sold at full price to a stall there whose law allows them; a good its law bans goes to a dealer there (someone whose work is outside the law, `economy.crime.FENCES`), at a fence's share of its worth from their household's coin, and the dealer keeps it. Seized at the post they are lost. **Built this way** |

## 16. Build order

The two first kinds go all the way through before the others begin. Each step is playable by itself.

1. **The ground.** First, by itself, **days and work**: the marks, real days for the shipped worlds (Q-707), `work_of`,
   `role_of` and its twenty readers, `jobs`, and free hours. Then the section, troubles, bents, the choice, steps and
   meetings, reservations, the cuts, pots, `venture`, the first setting, and all of "What leaves the server". *A cook
   opens a stall nobody scripted.* Until step 3 the hero learns of it as news and by finding it there.
2. **People break the law.** First the context of an act, with the hero's crimes unchanged by it. Then `burgle`; the
   market chest; `others`, evidence, the watch, the cells and coming back, those who run, the board and bringing them
   in; the second setting. *This answers "people in the world don't commit crimes".*
3. **Finding out.** The talk topic, listening closer, signs, the cue in chatter, the facts and the card.
4. **Taking part.** The moves and their reading; the hero's part; doubts and the rule of warning.
5. **The day itself.** Windows with the hero in them, `expected_at`, the haul, `accomplice`, what grows from it with
   `revenge`. Then [social life](social-life.md), its steps 1 to 3 (Q-700): the kinds below need to know who knows whom.
6. **The other kinds**, a group at a time, ordinary life first (Q-697):
   - **work and debts:** `raise_coin`, `employment`, `collect`, `learn`, `help`, and `make_peace`, which NPC lives
     needs;
   - **finding out:** `search`, `investigate`;
   - **more crime:** `rob`, `smuggle`, `sabotage`, `blackmail`; then goods and fences, and ventures beyond a stall;
   - **lives that change:** `relocate`, `courtship`, `organize`, each after its own short note.

   After the first of these groups comes [NPC lives](npc-lives.md), its steps 1 to 4: what people want in the long run
   needs work and teaching to be real. Its step 5 comes last, one aspiration at a time with its owner.
7. **More from it.** The game master's twist, and the hero's own undertakings. This doesn't wait for the last group of
   step 6.

**The cost to know about:** step 4 adds new things for the intent reading to tell apart, and that gate is already a
little short of its targets. Moves are read only where the hero knows of a live undertaking, which keeps them out of
every other turn. If the gate still falls, the buttons carry the moves and fewer are read from typed words.

**Step 1 as built (2026-12-20, branch `rpg-lives`).** Everything listed for it but the cuts: a window's start and end
become cuts in step 2, where `burgle` brings the first windows (a venture has none; its steps need no cut, section
11). Also left to step 2: a quest coming to need someone in one puts it off (section 3), the market chest, and word of
a crime without its doer. Left to step 4: the hero's stake paid back when a stall closes. Until step 3 the hero hears
of a new stall as word (`rules/word/world.stall_word`) and finds it at the market.

**Step 2 as built (2026-12-20, branch `rpg-lives`).** The context first (`notice.Scene`; `hero_scene` for the hero,
`crime/scene.other_scene` for anyone else), with a test holding the hero's notices and decisions to what they were;
`rules/acquaintance.knows`; the market chest (`crime/chest.py`, its keeper named on the place by the world); `burgle`
with its window (`rules/undertakings/window.py`), settled at its minute inside the world tick's segment rather than by a
cut of its own, since nothing else in the segment reads that minute; `others` in the law section with its own count;
the watch, the cells, the run, the board and `PersonDelivered` with `act_id` and `until`; word with no name until a
charge (`rules/word/world.crime_word`); a quest that comes to need a member puts the window off; and the setting
`crime_among_people`. Document version 63. Left to step 4: `told` evidence (the hero informing, a confession). Left
to later: `attack` hurts nobody yet (the doer is driven off empty-handed and it is reported as `call`). In the
shipped fixture a 400-day run brings three burglaries, every day's coin balanced, the slowest day 0.15 s.

**Step 3 as built (2026-12-20, branch `rpg-lives`).** The facts in `undertakings.known` (`UndertakingLearned`, sent
in the report; document version 64), with heard, confirmed and contradicted; talk overheard as a topic kind of ambient
talk, first in its order, heard wherever chatter is (`rules/undertakings/finding.talk_topics`): the one fact goes to
the writer as its `must_say`, with a note that both hold the rest back, and a careful lawless pair lower their voices
(`hushed`: no lines are written, the thread can't be joined, the hero learns who). Listening closer is a turn of a new
mechanic, `undertaking`, sent as `{undertaking: {move: "listen", conversation_id | speakers}}`: the hero's `notice`
check against 13, 15 for a careful speaker (caution 4 or more), never read from typed words until step 4. Signs come
from `StepTaken.hero_saw`; to make the first one possible, a burglar now looks the place over on two days (`s2`,
`s3`), and a look twice counts as one for skill. Chatter's cue is code's words, kept off the writer's prompt. The
card is in the Journal's Quests tab below the quests. Not built: *being told* (someone who trusts the hero brings it
up) waits for the moves of step 4, and the colour of a fact (a model call off the turn) for later: the card uses the
plain words, as section 12 says it does when that call fails. "Careless" is caution 1 or less, and "their own place"
a place one of them sleeps in; both are first values.

**Step 4 as built (2026-12-20, branch `rpg-lives`).** The moves in `rules/undertakings/moves.py`, each through one
function whichever way it is asked for: the card's buttons (the turn route's `undertaking` field, with `move`,
`undertaking_id` and `target`, `step` or `choice`), or typed words, read by the intent call into the same moves listed
in SCENE as choices of a new family, `undertaking`, which are there only while the hero knows of one under way (and,
since 2026-12-23, with what the hero knows of it beside them, so that "this" and "the job" mean something, and with
*ask in* and *ask about* made by a line that asks, which used to be dropped as a mere question). A move
that can't be made refuses with its reason and no turn. Built: *ask in*, *help* (a step in its person's place, where it
is done, or coin toward a venture's sum, which comes back if it ends without a stall, and from the stall when it is
taken down), *spoil* (unseen, the step looks done; with a member there, the hero's `sneak` against 12, 2 more for each),
*advise* (a night later or earlier; the window keeps `idea: hero`), *ask about* (a member, or someone who saw a step and
can say who), *warn* (believed by trust 30, or by a fact from two sources or the hero's own eyes; the aim keeps
`warned` and the window is then failed), *inform* (the watch waits where and when it was told: if that is inside the
window, those who come are taken in the act with nothing taken, the hero's word the `told` piece; told a wrong day, it
waits for nothing; after the act the hero's word is a piece of the case; a price once, at most 3 meals from the
treasury), *turn* (alone with a member, `persuade`; without its leader it ends), *answer the need* (a debt paid to the
one owed or a shortfall made up: the trouble `answered` and the plan `stopped`), *threaten* (a careful member pays
from the pot, then their household; a hot one won't; either way a `wronged` trouble with the hero as its subject),
*leave*, and *answer* a doubt (a friend's word, or the hero's account on a check). The hero's part is `hero` on the
record, with the last 16 things they did; `HeroPartChanged` is sent, the doubts never. **Doubts**
(`rules/undertakings/doubts.py`): each with its event and who saw it; at the day's turn-over each passes to a member
who met its holder awake at 8, 12, 18 or 21 the day before; then each member acts one step further at most, by what
they hold (1, 3, 4, 6): they ask about the hero (the card's sign), give a false day (a day later, told as true when
next asked), and, the leader only, shut the hero out and call it off. The book refuses a step that skips the one
before or comes the same day, so the rule of warning is kept where nothing can go round it. **Being told** is a
consequence step: a member who trusts the hero 40, holds nothing against them and has just spoken with them asks them
in. A failed listen is a doubt. At the window, a warned place, a spoiled tool and a box already empty each fail it,
and its people wonder about the hero only if the hero is or was in it or asked one of them. One change beyond the
table: `DoubtActed`, the step a member takes. Not built: *take it over*, which compares the hero's standing among the
members with their leader's and so waits for the ties of [social life](social-life.md); *do it first* needs nothing
of its own (it is the hero's own crime, and the window finds the box empty); *be there* is step 5's; inform to a rival
or a broker waits for the later kinds.

**Step 5 as built (2026-12-20, branch `rpg-lives`).** The day itself, in `rules/undertakings/played.py`, with the
window's settling (`rules/undertakings/window.py`) reading the hero's part. A window with the hero in it, or lying in
wait, there at its start, opens (`WindowOpened`, never sent) and is played: *Do it now, with them* settles it by its
kind at the turn's minute, else it is settled at the end. In it and away at the start, the others wait to the end; then
each holds the absence against the hero (`absent`, weight 2), and a leader of caution 3 or more calls it off while a
bolder one goes on. *Be there* is the hero meaning to be at the place and time they know; lying in wait, *Step out and
stop them* fails it with nothing taken, the hero sees who, an act the watch knows nothing of until the hero tells it
is kept, and each of them holds it against the hero; doing nothing, or at the place with no part in it, the hero only watches it done at the end (no part, no accomplice). A hero on the road through a window is not at its place. After an act the
hero was there for, *Take your share* (what was taken, split among those there, the hero counted) or *Take the whole
bag* (each member then holds their part against them, `wronged` with its sum). `expected_at` reads the latest `where`
and `when` the hero has (a false day told as true is believed, even once the real night has passed without them), and a wait, a night's sleep and time away stop at it;
a journey isn't stopped, and the card doesn't yet say it won't be back in time. `accomplice`
(`rules/undertakings/accomplice.py`): the hero's own act, kind `accomplice` (severity 1, base fine 3 meals), once for
an undertaking, when its act is done or a share taken, if the hero knew `what` by the day of a step helped, being
there, or a share; telling the watch clears what came before and being there after (the watch asked for it), not a
share after; whoever saw the act with the hero in it reports them at their next step (Q-717 for informing after).
`revenge` (`kinds/revenge.py`): a `wronged` about the hero, taken up at the next turn-over without the rest or the
day's roll (`AT_ONCE`, `RESTS` off), its form the hero's **name**: a step asking around about the hero, word of which
reaches the hero after their next turn wherever they are (they learn who and what); then, on a later day only, a word
where people gather that the hero broke faith with them (true when the hero took the bag, a lie otherwise, counting as
lies do until shown up). Without the sign it is put off a day, three times, then cools. *See to what it was for*
pays back the wrong's sum and ends it; *Talk them out of it* works as on any plan. A plan aimed at the hero can't be joined, waited for or stopped, and only a lawless plan can be stopped or told to the watch. Word of another's crime is keyed by its place and minute, never by the act's id, which names the plan behind it. A trouble's chain depth is kept in
its cause, at most two deep. Not built: a beating (it needs a fight of its own off the hero's scenes, Q-687), a member
taken by the watch naming the hero, the travel answer for a journey that won't be back in time, and someone helped
bringing the next idea to the hero first.

**Step 6, work and debts, as built (2026-12-20, branch `rpg-lives`).** Six kinds on one shared shape
(`kinds/talk.py`): a talk, an `ask_about` step with `with` that both must keep at its place and hour, then a decision
from both characters by a seeded roll named by purpose. `raise_coin` answers its leader's `owes` or `short` with
venture's day of raising (`venture.saved`, the hero's stake as for a venture): raised, the trouble is paid and the pot
goes to the households; not in time, the stake back and the trouble open. `employment` answers `wants_out` of someone
who sells from nowhere: a shop or a place that serves in the settlement, with a keeper and fewer than three hands;
taken on, `WorkChanged` makes them a `hand` there in the keeper's hours, and the trouble is answered. `collect`
(`NAMED`) answers another's `owes` that names its leader: paid, forgiven, more time, or from a temper of 4 or more a
`quarrel`; no coin moves. `learn` answers `wants_out` with a teacher at 0 or warmer who is `able` in a trade the
leader isn't (this build knows only `shopkeeping`, of whoever trades from a place; npc-lives' skills widen it):
agreed, a kept `teaching` tie, and the trouble stays open. `help` (`HELPS`) answers another's `short` or `owes` when
the helper is close kin or at warmth 2: done, the trouble paid when what the helper can spare (meals by warmth less
greed) covers it, not enough otherwise; either way the one helped warms to them. `make_peace` answers an open
`quarrel` through a go-between all are at 0 or warmer with: mended, each side below 0 brought to 0 whatever the week
and the quarrels forgiven; worse, a step colder each. Not built: `out_of_work` as a trouble, `collect` paid in part or
ending `wronged`, `make_peace` for an old coolness with no trouble, coin to a creditor who keeps a stall.

**Step 6, finding out, as built (2026-12-21, branch `rpg-lives`).** Two kinds on the talk shape. Someone is `missing`
to their close kin (adults) when the watch holds them in the cells and the kin live in another settlement
(`search.lost`, after ordinary life's troubles and within their room); the trouble lapses when the one missing is free
or dead. `search` answers `missing`: up to two talks, in order with those who saw them taken and then the law's guards,
as many as can be met; found (`answered`) when one tells (60 in a hundred at candour 3, ten more or less a point),
too late when they died first, given up otherwise. `investigate` answers a `wronged` with no doer named that an act of
another person left (`cause.act`): up to two talks with those the watch would ask (`crime.others.pieces`); each tells
by candour; a doer named or pointed to twice is known: the wrong is answered, a `wronged` about the doer is the
leader's, and unless they keep silent (candour under 3) the pieces found go to the case with their finder, where the
watch's own `charged` reads them. Not built: a thing missing (only people so far), the rule of warning for the hero's
own deeds (others' acts have no hero among their doers), and choosing `collect` or `revenge` against the doer (revenge
answers only the hero).

**Step 6, more crime, as built (2026-12-21, branch `rpg-lives`).** `sabotage` answers a `wronged` held against a
named person of the world (the hero's is `revenge`'s): `burgle`'s steps and window against a place of the wronger's
that has a strongbox, done by `crime.others.commit` with `kind="sabotage"`: nothing taken, the one it lands on finds
it at once (a `wronged` with no doer named, which `investigate` may answer), the watch working the case as for a
theft; done, the leader's wrong is answered (Q-721: nothing taken from the market's goods). `blackmail` answers
`owes` or `short`, for whom `burgle` is fit, when they saw another's act, knew a doer by name, kept quiet
(`hush`, `ask_back`, `quiet`) and the doer is free: a talk, then the doer's character and purse: paid from the doer's
account to the leader's as far as it holds (nothing between two of one household), refused, or reported by the
candid or hot-tempered (candour or temper 4) as a `threat` the watch works (Q-722). The hero's warning and the watch
waiting work on `sabotage` as on `burgle`. `rob` (Q-718) and people's goods with `fence` (Q-720) were built after
(below), and `smuggle` (Q-719, Q-736); ventures beyond a stall are not.

**Step 6, lives that change (2026-12-21).** Their note is [lives-that-change.md](lives-that-change.md), Q-723 to
Q-730, all open. `courtship` and `organize` are built on its recommendations (`organize` through politics' new
change, `OthersPetitioned`); `relocate` is built with its part, `homes` (below).

**Step 6, `rob` (2026-12-21), built on Q-718's recommendation.** `rules/undertakings/kinds/rob.py` answers a `short`
or an `owes`: the leader asks one greedy neighbour (greed 4, someone undertakings may take for a lawless thing), and
the mark is a caravan travelling a route through their settlement's region that the hero hasn't saved. Two against
its guards (55 in a hundred, 25 against guards): robbed is the economy's new change `CaravanRobbed`, its purse to the
leader's household (their town's where nobody holds), its load lost and its owner warier of the road as for a loss;
or they are driven off. The road keeps no watch, so no case is opened (Q-735, open).

**Step 6, people's goods and `fence` (2026-12-21), built on Q-720's and Q-721's recommendations.** Document version
67 adds the part `homes` (`foundation/state/homes_book.py`): where someone lives now (`HomeMoved`, for `relocate`)
and the goods a person holds of their own (`GoodsHeld`): three kinds a person, twenty units of one, two hundred
people. A theft done with a pot carries off the robbed stall's largest stock as well as its coin, three units at most
and no more than the leader can keep (`crime.others.stock_at`, `rules/homes.room_for`): out of the stall's count
(`MarketGoodsMoved`) and into the leader's goods; a sabotage done spoils the same rows and nobody keeps them. The act
records `goods`. `rules/undertakings/kinds/fence.py` answers a `short` or an `owes` while the leader holds goods:
one talk with a counter keeper of the settlement (someone undertakings may take for a lawless thing), then the
settlement's richest stall takes them into its stock at a third of its asking price, from its account to the leader's
household, as many as it can pay for; the trouble is paid when that covers it. Nothing between two of one household.
`rules/undertakings/kinds/smuggle.py` answers the same while the leader holds goods a settlement of another region
allows, past a customs post entering it (its faction's treasury kept), with a stall to buy: one greedy neighbour comes
along, as for `rob`; one talk; then the post, 55 in a hundred through at the Standard law (70 lenient, 40 strict).
Through, the far stall pays its full asking price into the leader's household, as many as it can pay for; seized, the
goods are lost to the trade and the trouble stays. A good banned where they go is sold to a dealer there instead (one
whose work is outside the law), at a fence's share of its base worth (`FENCE_K`), and kept by the dealer. No case is
opened (Q-735).

### First values for steps 1 and 2

All named once in code, for the playthrough suite to tune.

| What | First value |
|---|---|
| A bent's traits | 1 to 5 with weights 10, 20, 40, 20, 10; one leaning half the time, for or against evenly |
| An ordinary trouble | 50 in 100 a week in each active settlement; until step 6 `owes` 40, `short` 25, `wants_out` 35 (later shared with `missing` and `quarrel`) |
| What is owed or short | 3 to 10 meals; `owes` names an adult of the same settlement |
| A start | each day an active settlement under its cap: 5, 10 or 20 in 100 (quiet, standard, busy), if anyone is fit to |
| Who and what, once something starts | by weight over every fit person, trouble and kind |
| `venture` | answers `wants_out`, `short` and the aspiration `own_place`; weight greed + (6 - caution), 3 more for a leaning to gain or daring |
| `burgle` | answers `owes` and `short`. **Fit only if** greed or temper is 4 or more, or they are against the law; and caution is 3 or less; and they aren't for law or honesty. Weight greed + temper |
| A partner | half of burglaries look for one: an adult fit for it who is kin, or whose day is spent at the same place |
| A stall | a third of one day's local demand as its share; margin 140 in a thousand; its opening sum as its working sum |
| `venture`'s steps | `find_place` (an hour at the market), `raise_sum` (daily, up to 30 days), `get_tool` (an hour: the stall's goods) |
| `burgle`'s steps | `recruit` (if a partner), `look_over`, `get_tool`; an hour each, one a day, in the first free waking hour after work; 18:00 for someone with no schedule |
| A step noticed | by anyone awake there at its minute, 10 in 100 each; `get_tool` always by the seller |
| `burgle`'s window | 3 to 7 days after it starts; two hours, starting at the hour from 22 to 4 when fewest people are awake there, ties to the earliest |
| Getting in | difficulty as the hero's: 13, 1 more for each person awake there beyond the first (at most 4), 2 less at night |
| The watch's day | 30 in 100 to find the piece it looks for, times the law's scale (`law.scale`) |
| Running | 40 in 100 of those charged; 20 more with caution 2 or less |
| A stay | severity 1 or 2: 7 days; 3: 14; 4 or more: 30 |

### Gates

The RPG suites, the playthrough suite and the published-world golden at every step; the payload test from step 1; the
intent gate at step 4; the turn overhead gate with 12 live; the document's size with every part full; the hero's crimes
unchanged by the shared rules (step 2).

**One long turn with everything in it** (step 2): thirty days on the road, with two windows overlapping, a service, a
curfew where the hero arrives, word held and released, a stale trip and the pressures' ticks. Against the same turn with
the windows taken out, everything else must come out the same, what the windows themselves caused aside.

**One answer about someone's work** (step 1): after a stall opens, closes, and (step 6) somebody is taken on, `role_of`,
`work_of`, `whereabouts`, the market, the card and every prompt agree, at every hour of the old day and of the new one.

**The same crime twice** (step 2): given the same context, rolls and regard, the hero's act and another person's must
have the same people notice, the same decisions and the same coin gone. Only the records may differ.

**The market over 400 days** (steps 1 and 2), on newly **launched** worlds, the starter's Market Square and Starfall,
and on a hamlet: three new stalls, one of them closing, and the chest robbed the day before a new week, on its first
day, and again inside the 28 days. The world's coin adds up every day, the chest is never filled early, and no market
stall goes without coin for 14 days.

**A 200-day run of each of the three shipped worlds, launched and not brought up from an old save, with a fixed package
of made people folded in (a launched world holds only its authored people, and the rest are made when the hero arrives),
must show** (these fail the build): at least one target for a burglary and one trade for a venture in every settlement
with a market; both kinds started in most of 20 seeds; no market stall without coin for 14 days running; nobody on
section 4's list ever picked; the world's coin adding up every day; no person in two at once or in two places at the
same minute; everyone home after the cells; every undertaking and trouble ended with a cause; no case charged without
evidence; no reward paid twice for one doer of an act; the same run twice giving the same campaign.

**It also reports** (to tune by, not to pass): how many start, work and fail, by kind; how long stalls last; the lawless
share, hoped near one in three; how many of a town's people are ever in one; how many cases are solved.

### Scenarios (scripted model)

1. Someone who owes: warm and cautious, they start nothing lawless; greedy and hot, they plan a burglary. The same debt.
2. A burglary away from the hero: coin moves from the chest to the pot, word arrives without a name, a witness's report
   leads to a charge, the doer runs, and the board has them. The hero finds them where they hide.
3. The same with nobody there to see it: no suspect, closed unsolved.
4. The doer is in the cells for something else on the night: the window is missed, put off once, then dropped.
5. A step due in working hours, at a service, and while travelling with the hero: each is settled by the order in
   section 3.
6. A venture with its sum raised opens as a stall: it sells in the market's day, pays its pitch, its keeper stands
   there, and the hero can buy from it. One short of its sum doesn't open. One that can't pay closes, sells off, and its
   keeper has their old day back.
7. Two people with a plan in the hero's earshot: a cue, a check, one fact learned, and nothing else in any payload.
8. A failed listen: they stop, and one has a doubt that says why.
9. The hero sleeps through the night: it is settled with those who were there at two in the morning.
10. The hero joins, helps, takes part and is paid the agreed share; the law would call them an accomplice.
11. The hero pays for a rope without knowing what it's for. No offence.
12. The hero joins and informs, and goes no further. The watch waits. The hero is cleared, and nobody inside knows who
    talked.
13. The hero informs and then shares the haul. Cleared of the first, not of the second.
14. A member saw the hero with the captain: doubt, a false day told as true. A rest stops on the false day and not on
    the real one. No payload says the day was false.
15. A wrong belief: the hero did nothing, is doubted, and answers it.
16. The hero joins and leaves with the haul. They know who. `revenge` begins without waiting 30 days, and its warning
    comes first.
17. The hero settles the debt. The plan ends at once with that as its cause.
18. The hero warns the target and isn't believed, then brings a proof and is.
19. A warning given in the same turn the burglary is due counts.
20. The hero spoils a step: it looks done to the others until the day, and the ending names it.
21. The hero robs it first. The plan collapses, and they wonder who knew.
22. Save and load, and undo, with a window open and a doubt raised: the same as if never interrupted.
23. The talk and colour models fail: the facts are learned, the card uses plain words, nothing stops.
24. Arriving in a new town: nothing under way, nothing said to have been.
25. With both settings off, nothing starts and those under way end.
26. Someone nobody had met burgles the chest, and the hero meets them later, with their profile already in the world's
    store from another campaign: their character here has the same five numbers.
27. The hero brings in a fugitive: one reward, and they are off the board. An author's wanted person stays held.
28. Another's crime, then the hero's first of that kind: still the hero's first.
29. The hero robs the market chest, and again the week after: the second time it is empty. The town's coin holds up.
30. A long journey under a curfew across someone else's window: the hero is judged where they arrive, as today.
31. The chest is robbed on the last day of a week. It is empty the next day, the next week and on the 27th day after,
    and full when next opened from the 28th.
32. A burglary in a storm at night, while the hero stands in noon sun in another region: its witnesses, dark, weather
    and law are those of the place and minute it was done.
33. Two burglars: one is caught there, one runs. One is in the cells and one on the board. The hero takes a broker's
    bounty for the second and brings them in: the job is done, one reward is paid, and both are home in time.
34. An unmet witness takes the hush money. The hero meets them later: their written character is as greedy as that was.
35. A haul of eighty coins is in the pot at once. The hero pays a cook's whole sum in one go. Neither meets the cap on
    saving.
36. Someone owes two people. Paying one settles that debt and leaves the other.
37. The hero's journey ends at the place and within the turn of somebody else's burglary. They weren't there for it
    unless they had arrived by its minute.
38. (Step 6) Someone who wants out of their work is turned down for another place. After their rest they try for a
    stall, not the same thing again. Their trouble has been one record all along.
39. (Step 6) A debt is collected: the one trouble both of them share is settled, and no coin appears or goes.
40. (Step 6) The robbed keeper finds out who did it before the watch does, and may go to the watch, the thief or nobody.
41. The hero travels, with a companion and a prisoner, to a place they may not enter, wearing something stolen there.
    Somebody else's window falls on the way. Nobody at the far end sees any of them until they arrive.
42. Someone is brought in, serves their days and goes home, and is brought in again for a later crime: held again, home
    again, one reward each time.
43. The hero stands in the burglars' way, then leaves after forty minutes. It is done at the window's end, with those
    who are there then.
44. Two people meet to plan while the hero is in another town: the step is done, no words are made, and no model is
    asked.
45. The same meeting with the hero in the room, and then in Market Square: one fact can be overheard in both. In the
    house next door, and where the author wrote `talk: none`, nothing.
46. One of the two is in the cells at the hour of their meeting: it is missed, and planned once more.
47. Elara's stall is her work and her supper isn't: a step of hers is planned at seven in the evening, not at noon. A
    person with one step a day is free in the evening and nobody's workmate by accident.
48. In a town, a witness who has only seen the burglar about gives a face: no charge until a second piece points the
    same way. One who works with them gives a name, and that is enough. In a village anyone does.
49. A partner lives four hours down the road: the two never meet on a weekday evening, and nobody appears in two places.
50. Crime is switched off the day after a burglary: the watch still looks, the doer is still caught, and the next one
    planned never happens.
51. A debt nobody pays lapses after 60 days. No coin has moved, and nobody says it was repaid.
52. Two who work one counter on different shifts are workmates, and are never at a meeting in either's hours.

## 17. The reviews (2026-12-20)

**A forwarded review of the first draft**, made without the code: the right direction, not ready to build.

| It found | Where it is answered |
|---|---|
| Steps were described and never stored; `ready` and `heat` were bare numbers | Section 3 |
| Nothing said who has a person's time | Section 3: one order, in the function that already decides where people are |
| One generic check for every kind | Section 5 |
| The card's name and colour could give away what wasn't heard | Section 8 |
| A second set of crime rules for other people | Section 7: one set of rules, two records |
| The watch finding people by a daily roll; no end for jail, flight, rewards or goods | Section 7 |
| `beliefs` mixed regard, membership and suspicion | Section 10 |
| What the hero knows needed its source and how sure it is | Section 8 |
| "Use it" was three moves; no costs or conditions; typed moves alone were a risk | Section 9 |
| No minute, no order, no rule for on or off screen | Section 11 |
| Contradictions: the twelve kinds and the build order, the 30 days' rest and revenge, "a warning first" in one place | Sections 5 and 16, 3, and 10 |
| When a place comes alive; the cap; twists that change what was so; targets used as gates; more tests | Sections 4, 12 and 16 |

**One part was not taken:** telling the talk writer what must stay secret. It would break the rule that a speaker's
secrets are never sent to the model (section 8).

**The reading of the code for the second draft** found that debts and grudges between people aren't recorded (section
4), that ordinary people have no account of their own, and how little a strongbox holds (both section 6).

**A first agent review, of the second draft against the code:** not satisfied. Its findings were checked and all taken:

| It found | What was done |
|---|---|
| Opening an account doesn't make a seller: no goods, no sales, no closing | Section 5: a venture is a market stall, built on the hero's |
| People the hero hasn't met have no temperament, so nobody would ever turn to crime | Section 4: a bent; Q-695 |
| The shipped worlds have almost nothing to burgle, and a till and its strongbox are the same coin | Section 6: the market chest; the till is gone; Q-696 |
| People are placed only at a piece's end, so a burglary at two would meet six o'clock's people | Section 11: windows are cuts, steps are asked at their own minute |
| A turn's report sends every change whole, so it would leak from step 1 | Section 14: what leaves the server |
| No check for another doer, hero-only answers to a witness, goods with nowhere to be | Section 7: two tables, and coin only |
| People stuck in the cells; fugitives nowhere; an author's wanted person caught every month; others' crimes counting as the hero's | Section 7 |
| A same-turn warning came too late; stopping at the window was loose, and could lose a night to a closed tab | Section 11 |
| "Settlement" undefined where an inn lies outside one; who is never picked; pots without limits; values missing | Sections 4, 6 and 16 |

**A second agent review, of the third draft:** not satisfied, close. Most of the first was resolved. It ran the market's
own code for 200 days on two worlds and found that three of the new parts didn't work as written. All taken:

| It found | What was done |
|---|---|
| A new stall took the whole trade or none of it, its id could block the hero's purchase, and nobody could stand at it or invest in it | Section 5: the keeper's own id, a third of a day's demand, its own margin |
| The market chest stood where nobody goes in the starter, belonged to nobody, and robbing it weekly emptied a hamlet | Section 6: where, whose, how much, how often |
| The five numbers were to be given to the profile writer, whose profiles are shared between campaigns | Section 4: put in when the profile comes into the campaign |
| The report still showed when a window was; a window's cut could have the hero judged for curfew on the road | Sections 14 and 11 |
| Fugitives hiding in their own inn; rewards from empty treasuries; a gate no world could be sure to pass | Sections 7 and 16 |

**A third agent review, of the fourth draft:** everything else resolved, and two sentences that would have gone wrong in
the starter, both checked and taken: the hero couldn't have bought anything from a stall in Market Square, and naming
Elara the square's owner would have made picking up a dropped rope a theft (section 6). It counts the plan as satisfied
for steps 1 and 2 with those in, and found nothing that blocks steps 3 to 7. Its seven small notes are in sections 4, 5,
6, 14 and 16. It also ran three new stalls with the chest robbed every 28 days for 400 days: the stalls lived, the
hamlet had no shortages, and the thief-catcher's reward couldn't be farmed.

**A second forwarded review, of the fourth draft**, made with the code: approve the direction, four things to fix before
building. Each was checked in the code and holds.

| It found | What was done |
|---|---|
| The weekly filling would refill a chest that should stay empty for 28 days | Section 6: `empty_until` |
| `crime/notice.py` reads the hero's place, weather, clock and trust throughout; another doer and place aren't enough | Section 7: one context for an act |
| The wanted board reads only what the world's author wrote; `ran` wasn't among the states | Section 7: each doer has a state; `wanted.terms` reads both |
| The cap on saving would have applied to a haul and to the hero's coin | Section 6: only what comes from the households is capped |
| Troubles had no id, and a missing person would have been settled by time | Section 4 |
| People still have no money of their own; who a stall's earnings go to | Sections 5 and 6 say so; section 18 |
| A witness's character could change once the hero met them | Section 4: whoever a bent has decided for |
| When a window opens and when it is settled; the hero at the journey's end all the way | Section 11 |
| The hero's part was kept twice; what a step gave was a sentence | Section 3 |
| What the talk writer is given, said exactly | Section 8 |
| Two more gates | Section 16 |

**One thing was done another way:** it asks for a minute picked inside the window for what happens off screen. It stays
the window's start, which is already the hour picked for being quiet (section 11). **One thing was added while checking
it:** a fugitive handed in has to be a `PersonDelivered`, or a broker's bounty for them could never be finished (section
7).

**A forwarded suggestion on the fifth draft:** the twelve kinds leave out most of ordinary life; add six, for about
eighteen, without making it a hard limit, and only after the first two have proved the ground. Taken (section 5, Q-697),
with what the code has today checked for each. What was changed: `relocate`, `courtship` and `organize` wait for notes
of their own, because homes can't change today and the other two belong to family and politics; and a test says when
something is a kind at all. Its three levels (what someone wants, its steps, what follows) are how the plan already
works: the kind, `steps`, and effects through their owners.

**A fourth agent review, of the sixth draft against the code:** nothing high, four medium, twelve low. The medium ones
were checked in the code, and all sixteen are taken:

| It found | What was done |
|---|---|
| A trouble could lapse while someone was still acting on it, or before they could try again | Section 4: its days stop, then begin again |
| "Not the kind that just failed" had nothing to read | Sections 4 and 14: `tried`, `places` |
| The hero's own law still ran at a window's cut, so people at a journey's end could catch them hours before they arrived; companions and a prisoner weren't on the road with them | Section 11; scenario 41 |
| No change wrote `bents`, `rested` or a settlement's first day; a delivery had no day to end on and would have been refused the second time | Sections 7 and 14; scenario 42 |
| **Low:** leaving the scene midway; a reservation's end; someone in tow when the law drops it; shares of a reward; hours after arriving; sums in talk | Sections 3, 7, 8, 11 and 16; scenario 43 |
| **Low, the later kinds:** what work, debts, courting, moving, organizing and looking into things can really read today | Section 5 |

It counts steps 1 and 2 as satisfied with the medium ones in, and the later steps as satisfied in direction. It asks for
no further round on steps 1 and 2.

**A forwarded suggestion on the seventh draft:** people talk only where the hero is, and should meet and talk all over a
town without them; keep apart what happens in the world, what can be heard, and what it means. Its account of today's
code was checked and is right. Taken: a step can be a meeting of two, anywhere (section 3). Checking it also showed
that a plan could never have been overheard out of doors (section 8). Meetings with nothing behind them are Q-698.
News keeps spreading by settlement and not from mouth to mouth, as news-and-reputation.md decided.

**A forwarded note on occupations** (with social-life.md's first draft): jobs and daily rounds answer different
questions and must not become two schedules. Checking it showed that "working hours", which this plan leans on, had
nothing to be read from. Taken as one reading (section 3, Work and free hours).

**A forwarded review of this plan and social-life.md together:** approve the direction, revise before building. What
it says of the code was checked there. Its points on social life are answered in that note. Of this plan's:

| It found | What was done |
|---|---|
| Work was to be guessed from place, hours and words, with nothing marked | Section 3: marks on steps, `job.for`, and a guess used only for planning around |
| Real days for the shipped worlds shouldn't be optional | Section 16: the first thing in step 1 (Q-707, agreed) |
| Meetings would put people somewhere without their going there. (The daily schedule does so today) | Section 3: roads both ways, or no meeting |
| No one source for which places are open | Section 3. Most of it existed (`crime/places.open_at`) |
| Two people of one town don't know each other by that | Section 7: `name`, `face` or a stranger |
| A debt "worked off" that nobody paid | Section 4: `lapsed` |
| Switching crime off mustn't undo a crime | Section 13 |
| The line on wages | Section 5, said exactly. It isn't as the review has it: there is a payroll, but it is paid to a settlement's households, to nobody by name |

**One point wasn't taken:** running curfew, word, belief, trips and the pressures at a window's cut too. Several of
them read the hero, and the fourth agent review found that such a cut judges the hero at a journey's end hours before
they get there. None loses anything, since each works from a piece's start to its end. The long turn it asks for is a
gate now (section 16).

**A fifth agent review, of the ninth draft's new parts and of social-life.md:** not satisfied as written, one high and
eleven medium, each a sentence or two to put right, and no change to the design. It counts every step as satisfied with
them in. All are taken. What it found on social life is in that note. Of this plan's:

| It found | What was done |
|---|---|
| **High:** the starter was described from old campaigns brought up to date. A new launch has Market Square as a town with a market of its own. (Its own earlier rounds had measured the same way. Checked by building the world) | Section 6: no `market_of`; section 16: the gates run on launched worlds |
| Vesper-9 does have people and markets | Section 16: it is in the 200-day run |
| Homes in no place can't be measured from; a lawless pair in a one-place town had nowhere to meet; two inns would have shut in the rain | Section 3, Meetings |
| A made person's workplace isn't kept; three sellers in one village would have worked for each other; a whole town was one household | Sections 3 and 7 |
| **Low:** days with no free hour, a guard's hours, new fields lost at launch, words that give a meeting away | Sections 3, 6 and 14 |

Found while writing [npc-lives.md](npc-lives.md): the world's people already pair and marry (section 5, `courtship`).

**Forwarded amendments for NPC lives** (with a review of that note's first draft). Taken: `why` typed, a trouble first
and then an aspiration, one record of work, `learn` as an arrangement whose days and skill are kept elsewhere, the build
order, the gate on work. Left out: what this note said already, and everything on `out_of_debt`, which is no longer an
aspiration (npc-lives.md, section 2). After a second review: a new job takes the old one's hours away, what happens when
it ends, who can't open a stall, and `make_peace` for an old coolness, built a group earlier. After a third: how people
parted, and who is asked to take them back.

**A sixth agent review, of all three notes together:** steps 1 to 5 and the work-and-debts group satisfied with its
points, the rest in direction. Taken here: the step taken out when nothing is marked, `days_of`, whose words `role_of`
answers for, people moved away from a job, made people in the long runs, and no aspiration before NPC lives is built.

**Not checked by anyone yet:** towns really made by a model, worlds made by World Forge, the cost of many cuts on a long
journey, and the 60 KB size. Steps 1 and 2 have gates for the last two.

## 18. Out of scope

- Kidnapping, murder for hire, jailbreaks, coups, gangs with a treasury and territory.
- Crimes by or against children, and any sexual crime, in every version.
- Undertakings in settlements the hero has never been to.
- Trials.
- Purses and savings of their own for everyone (section 6).
- The hero's companions planning things behind their back.

## 19. The test of success

The player overhears half a sentence, and an hour later is in the middle of something nobody scripted for them. They
could have gone another way at each step, and the people involved would have remembered it differently. When it ends
they can see why it ended so. In another town they once passed through, where they never listened, the same sort of
thing has been going on without them.
