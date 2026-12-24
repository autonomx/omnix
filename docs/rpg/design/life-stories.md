# Life stories: a quest that grows out of what happened

Status: **eleventh draft, 2026-12-23, revised after the owner's sixth review and five rounds with an agent, which is
satisfied. The owner took the recommended answer to all thirty-four questions that day (section 11), and said to build
it. Steps 1 to 5 are built on the branch `rpg-life-stories` and on `main` since that day, document version 73;** section 10 says how far,
and what was built differently. What is left is the owner's reading of
[three stories, three ways each](../../measurements/rpg-life-stories-three-ways-2026-12-23.md). Each review since the sixth draft is in [life-stories-reviews.md](life-stories-reviews.md).
Checked against `main` at document version 71 by reading the code and the bundles, and by listing who could have a story
in the three shipped worlds as they stand at launch. Some faults of today's game were run (section 4, *Some plans never
end*); nothing was played. Functions are named rather than lines. It was written on the branch `rpg-deep-quests`, which
is older than `main`, so the links to [conduct-and-character.md](conduct-and-character.md) and
[delayed-consequences.md](delayed-consequences.md) work only once the two are merged. What comes after step 5 is
planned in [life-stories-next.md](life-stories-next.md), Q-1012 to Q-1023, being built on `rpg-life-stories`.

The owner asked on 2026-12-21 for quests "to be like stories, with depth and scope that can grow as we dig deeper, and
not do x and talk to y or retrieve z". [Deep quests](deep-quests.md) answered the digging: a question with another truth
under it. That is one way for a story to grow, and the only one a quest has so far.

**The heart of it: a second way for a quest to grow. The next chapter comes from what happened, not from a secret.**
It follows one person through something that matters to them. The hero helps, refuses, meddles or stays away; the
person's life moves; and the next chapter is about where that left them. There need not be a mystery.

**Code decides, as in every plan:** what happened, what is open now, which turn begins a chapter and when the story is
over. The model tells it. It can't make a thing happen by writing that it did.

Most of this exists. People already have troubles, wishes, plans that fail and homes they leave. What is missing is the
join between those and a story the player can follow, and, for some people, permission to have a life at all (section 4,
*Who can have one*).

**The test for the whole idea is Bran, the innkeeper of the Rusty Flagon:** can he have a story that keeps moving
without the player ever finding out his secret about the old mill? Section 5 works it through.

## 1. What the engine has today

| What | Where | Used here for | What it doesn't do |
|---|---|---|---|
| **Troubles:** owing, short of coin, wronged, wanting out, a quarrel, someone missing | `rules/undertakings/troubles.py` | What the story opens on | Nobody follows one from start to end |
| **Undertakings:** 19 kinds of plan. One that fails leaves its trouble open, and another way is tried | `rules/undertakings/` | What the person does about it | Each is told by itself. An ended one is one of 20 kept |
| **The hero's part:** help, spoil, warn, inform, put in coin and more | `rules/undertakings/moves.py` | What the player can do | Its result isn't carried into anything later but trust and grudges |
| **Aspirations:** seven wishes, which turn, are reached or are given up | `rules/aspirations/` | What the person wants over a longer time | One person turns at most once in 120 days |
| **What the hero knows** of a plan or a wish | `UndertakingLearned`, `AspirationLearned` | What a chapter may tell | |
| **Coming back** after 14 days or more | `rules/aspirations/back.py` | The look back after the end | A line for each person |
| **People changed by great events** | [conduct-and-character.md](conduct-and-character.md), 6 | A turning point | |
| **A fact that waits for its day** | [delayed-consequences.md](delayed-consequences.md) | A cost that comes later | |
| **Chapters** written by a job, up to 4 | `fold_chapter` in `rules/quest/story.py` | The job and its place in the turn | The number of chapters is fixed when the story is made |
| **A companion's own story** | `rules/party/stories.py` | The nearest thing to this one | Companions only, and one chapter |

**Four things stand in the way:**

1. **A story must have a mystery.** `_check_package` refuses a story without a hidden truth, a stage that reveals it,
   somebody who keeps it, and somebody working against the hero.
2. **A quest freezes the people in it.** `never_picked` keeps anyone a quest under way needs out of every undertaking,
   and an aspiration leaves the same people out. That is right for a quest that must find its giver at home. It would
   stop the very life this kind of story is about.
3. **Lives move slowly.** A person rests 30 days between undertakings, and only one in three of the things that could
   turn a wish does. That suits a town. A player following one person could wait months for a second chapter.
4. **Many of the people players care about are left out, some of them for good.** `never_picked` skips everyone in
   office and on the watch. It also skips everybody whom **any act of any story thread has ever named**, even when that
   act or thread is over. No act exists at launch, so this shows in no count below, but it grows with every act the main
   story writes. Bran is caught by both: he chairs the town's council, and the main story's
   [design sample](main-story-sample-market-road.md) names him in its first act. And it skips anyone the game master has
   ever moved: such a move never ends, so one is enough to end an ordinary life.

## 2. What the player sees

- **A card in the Quests tab with the person's name on it,** and under it the chapters so far. No objective and no
  count of steps.
- **Each chapter says three things:** what happened, where it leaves them, and what they stand to lose. Two to four
  sentences.
- **What the hero could do,** as the same moves the undertaking's card has, with the same costs shown first. The player
  may also type anything, as always.
- **The story goes on without the hero.** The card says so once, when it opens. Staying away is a choice with a result,
  not a failed quest.
- **Only what the hero knows is told.** If the story turned while they were elsewhere, the chapter comes when they learn
  of it (section 4, *How the hero learns*). Coming back to town doesn't by itself tell them everything.
- **The player can let it go.** *Stop following* leaves the story where it stands and makes room for another (Q-1005).

## 3. Principles

1. **Following somebody makes their story more visible. It doesn't make their life better or worse.** It never changes
   the odds, the cost or the needs of a plan. It may give them more occasions to begin one. If that takes an occasion
   from a neighbour, it is measured and kept to the least that is enough (Q-979).
2. **A story is about one thing.** Its *continuing concern* is fixed when it opens, and every chapter develops it,
   settles it or shows why it changed.
3. **What the hero did must show, and only what they did.** Each chapter says truthfully what the hero did, for it or
   against it, and whether that is what decided it. Not helping is never the cause of a failure.
4. **A chapter is a turn, not a report.** Something is open that wasn't, or is closed for good. That a thing is *still*
   open is never a chapter.
5. **A mystery is optional and never needed.** If the person has a secret, it stays where it is, and the story neither
   needs it nor hints at it.
6. **An ending can be sad.** They may leave, be locked up or want nothing more to do with the hero.
7. **Three systems, three jobs.** [NPC lives](npc-lives.md) says what people want. [Undertakings](undertakings.md) says
   what they do about it. A life story is how the player lives through what comes of it. It reads the other two and asks
   them for an earlier turn. It never moves a person, starts a plan for them or settles one.

## 4. How it works

### Who can have one

Three groups, kept apart:

- **People whose lives move:** everyone the undertakings, wishes and social life reach. A story changes nothing for
  them.
- **People who could have a story:** of those, the ones the hero has met, whose trouble or wish the hero knows of. Not a
  child, a companion (theirs is the personal story) or somebody a quest under way needs.
- **The one being followed.** One at a time in the first version (Q-977). The others stay eligible. The last three
  things the hero did with each of them are kept, so a later story can begin from them.

**Today's rules leave too many out.** The written people of the shipped worlds, at launch, before any town is peopled:

| World | Written people | Left out | Because of |
|---|---|---|---|
| The Market Road | 11 | 4 | Bran and Elara sit on the council; Aldric and Bryn are the watch |
| Aurelia | 11 | **11** | Ten hold an office, one is on the watch |
| Vesper-9 | 17 | 4 | Three hold an office, one is on the watch |

In Aurelia no written person could have a story.

#### A settled life: what someone with a seat, or a part in the main story, may do

Two groups are left out of everything today, for reasons that call for less:

- **Whoever has a seat on a council, or chairs one** (Q-985), for as long as they have it. Not a ruler, an officer such
  as an inspector or a gate warden, or the watch: their doings belong to politics and the law.
- **Whoever an act of a story thread has named, main or side, while that thread isn't over** (Q-988). *Having been in a
  story* isn't the same as *being needed by one now*. An act is a quest, so the people it needs are already kept out
  while it is under way. Between acts they may live, within the limits below, since a later act may come back to them.

Both get **the same short list, and nothing that isn't on it:**

| | May they? | Why |
|---|---|---|
| **Owe, be short of coin, be wronged, fall out with someone, miss someone** | **Yes** | This is what an ordinary life brings |
| **Collect a debt, raise coin, help a friend, make peace, find out who did it, look for someone** | **Yes** | These six change neither their work nor their home |
| Want out of their work | No | Every plan that answers it is in the next row |
| Take other work, open a stall, learn a trade, move away | No | It could empty the seat, or take them from where the story will look for them |
| Petition the council, pay back a grudge, court somebody | No | The first is asking themselves. The second does harm. The third is for World lives to choose, and it leaves them out |
| The six plans that break the law, begun or joined | No | A councillor's crime belongs to politics |
| **Wishes,** a new one or one they already have | **No, for now** (Q-989, Q-996) | Nobody has decided it. A councillor who wants a place of their own is a bigger change than one who is short of coin |

**Every other reason to leave somebody out stands as it is:** children, companions, the hero's kin, the wanted and the
locked up, the watch, a guild's keeper, somebody a quest needs now, and whoever an author marks `settled`.

**Trouble by trouble.** Only the week's ordinary draw asks who somebody is before a trouble begins. The other ways reach
people with a seat today, and go on doing so:

| Trouble | How it begins | May it be theirs? | May they be the other one? | What they may do about it |
|---|---|---|---|---|
| **Owing** | The week's ordinary draw | **Yes, new** | **Yes, new:** the one who is owed | Raise the coin, or be helped by a friend. If it is owed to them, collect it |
| **Short of coin** | The same draw. New: a choked road (Q-986) | **Yes, new** | There is none | Raise the coin, or be helped by a friend |
| **Wronged** | They are robbed or burgled, they find out who did it, or the hero earned a grudge | Yes, as today | Yes, for something they did before | Find out who did it. **Once they know, nothing on the list answers it** |
| **A quarrel** | An argument, a debt asked for in a temper, or a courtship the family minds | Yes, as today | Yes, as today | Make peace, unless it is with the hero |
| **Someone missing** | Close kin in the cells of another town | Yes, as today | Yes, as today | Look for them |
| **Wanting out** | The ordinary draw | **Never** | There is none | Nothing |

A wrong whose doer they know stays open until something else settles it, or lapses after 120 days. Every plan that
answers it does harm, moves them away or takes it to the council. A life story may be about living with it.

**This must be its own rule, not a shorter list in `never_picked`.** Four things read that one list: ordinary troubles,
the choice of a plan, being asked into one, and wishes. Taking a name off it would hand out all four at once. So those
two groups stay on it, and a second function says who has a settled life and what is on their list. It is asked at four
moments. Three are the list's own, and the last is new:

| When | What it does | Today |
|---|---|---|
| **An ordinary trouble falls** | They may be drawn for owing or being short, and be the one who is owed. Never for wanting out. If nobody in the town may have the kind that was drawn, none falls that week, and no other kind is drawn instead | The kind is drawn first and the person after, so the rule belongs where the person is drawn. Owing with nobody to owe already becomes being short, and still does |
| **They choose a plan** | Only the six, and only for a trouble. Asking the trouble isn't enough: opening a stall also answers being short of coin, and moving away answers being wronged | They choose none. Anyone who may choose and has no trouble to answer is offered plans from their wish, and then a courtship. Both must be skipped for them |
| **Somebody asks them into a plan** | Only into the six. Teaching somebody or taking on a hand changes nothing for them and stays allowed | The lawless plans, organizing and moving away already ask `never_picked` |
| **They come to have a settled life** while in the middle of something: an act names them, or they win a seat | A plan they lead is dropped if it isn't one of the six, or if it was begun for a wish or a courtship, whatever its kind. Somebody else's plan that isn't one of the six, they leave | Nothing looks again once a plan has begun |

**How a plan is dropped.** The question comes first in the day: before coin is raised, a step is taken or a plan is
settled. A plan with nothing left to do still acts on the day it is settled: it opens the stall, takes the work or moves
its person away. The plan ends as *dropped*, with the settled life as its cause. Its kind empties its pot by its own
rule, and what the hero put in comes back to them. The way isn't added to those already tried, and a paused wish isn't
told that a plan for it failed. The rest of 30 days follows, as after any plan.

**Leaving somebody else's plan takes more than leaving its list of members.** A step they were to do, and a meeting
planned to ask them in, would still hold them, and the meeting would make them a member again without asking anyone. So
both are called off with their leaving, and the plan goes on or comes out as its kind does when such a step fails.
**A plan already done isn't dropped or left.** A burglary keeps its haul for ten days after the deed. What was done
before the settled life began runs out its days.

**A wish from before is paused, not lost** (Q-996). Today a stored wish is read before anyone asks whether its owner is
left out, and it is looked after every day whoever they are: it can be reached, and lead to another. So a councillor who
wanted a stall when they won the seat would go on wanting it. While somebody has the settled life, their wish starts no
plan, is neither reached nor given up, and leads to nothing new. It goes on when the settled life ends. A life story
about that wish waits with it, and ends where it stands after 30 days.

Every place that acts on a wish asks this: the plans offered from it, its daily look, what happens to its owner, how a
plan begun for it came out, and what the hero says about it. So does one that reads **somebody else's** wish: a teacher
looks for a pupil who wants to learn (`kinds/learn.py`) without asking whether that pupil is left out.

**Its clocks stop too** (Q-1002). Three of them run by the day: the rest of 120 days before a wish may turn again, the
180 days it can be set aside for, and the 180 days a way that failed counts against it. The day the pause begins is
written on the wish. When it ends, all three are moved on by the days between. So a wish with 20 days left to wait still
has 20 when their term is over, and nobody comes out of office with a wish that ran out while they couldn't act on it.
Two things don't stop: a death ends the wish as always, and a stall's own days belong to the stall. What the hero says
for or against a paused wish changes nothing in it, and the card says why. It isn't recorded as said either. Otherwise
it would use up the hero's one try in 90 days.

At launch, the seat rule adds six people: Bran and Elara; Orik, Brindle and Hollis in Aurelia; Selene Kade in Vesper-9.
Miri in Aurelia stays out, because she also keeps the guild's board. It applies whether or not a story is open, so it
changes every world a little and is measured by itself.

**World lives goes on leaving them out.** It never pairs, weds or takes by age anybody who holds an office, a seat
included. That stays, and ends with their term. So the audit must show the same answer there for a councillor before and
after.

#### When a story thread is over

**It keeps nobody** (Q-991). Three things remember a thread's people for good today: undertakings, wishes and World
lives. The first two share one list, and the third has a copy of the same lines. All are to read one thing instead:
*the people of the threads that aren't over*. A thread that has ended never starts again. A sequel is a new thread,
which keeps its own people once an act of its own has named them.

Only what the thread held them for goes. A councillor from a finished story still has a seat and still has only the
settled life, and somebody a new quest needs is still kept for it.

This narrows two answers already given, and only for threads that are over: that World lives never pairs or takes the
main story's cast (Q-453), and that wishes never reach it (Q-711). [Conduct](conduct-and-character.md) has gone the same
way: its Q-797 lets the main story's people change in character.

#### Who may move them

The settled life says what people do. It doesn't stop anything else from sending them away, and today little does:
`protected` covers only the people a quest needs now. Between two acts, the game master may move anyone in the story,
and so may another story (Q-992).

| Who would move them | While their thread isn't over |
|---|---|
| **Their own thread,** by an act or by the force behind it | **May.** It is their story |
| **An act of another thread** | **Only as a crossing it names.** Today a crossing must be named to set the other thread's facts or close its act, but not to move its people. That gap is closed |
| **A quest under way,** by one of its own endings or steps | **May,** if it came with the world. One the game master wrote during play may move only the people it needs itself. Otherwise it would be a way round the next row |
| **The game master, of its own accord** | **May not** |
| **The force behind another thread** | **May not** |
| **A step of their own goal,** written by the world's author, whether its day brings it or the game master brings it forward | **May.** See below |
| **A fact of the world:** one that waited for its day, or what a finished quest left behind | **May.** What was set in motion comes about |

**The person a life story follows is kept from the same two,** in a thread or not. Otherwise a move by the game master
would stop their story with nothing to show for it.

**Somebody who only has a seat isn't** (Q-995). The fourth review would keep them from both as well. Its reason is that
one move ends an ordinary life for good, and that is what changes next: a move by the game master will cost them a week.
Keeping them all would take people from the game master, three of Aurelia's eleven, to save each of them that week. A
force's move can hold them longer, for as long as its fact does, and that is something a story did to the town. An act
that names somebody makes them its thread's own, so the table above covers them from then on.

**This isn't done by adding them to `protected`.** That list is read in a dozen places. It would also shield them from
arrest, close leads and meetings to them, and put them straight back on the list of those who never begin a plan.

**It is one function, and code refuses the move.** It is given the person, what kind of thing would move them and which
thread or quest that belongs to, and answers yes, or no with the reason. Telling the game master beforehand only saves
it a wasted proposal. The refusal is what counts, and it is made at the one place each kind passes through:

| What would move them | Where it is asked | If the answer is no |
|---|---|---|
| The game master's own move | Where its proposal is checked, before any change is made | Refused with the reason, as for a protected person today |
| The force behind a thread | Where its move is checked | That move is recorded as failed, as today, so the thread doesn't wait for it |
| An act, by a fact, an ending or a step it gives somebody | Where the act is checked, when it is written | For somebody another open thread holds: refused, unless the act has a crossing that names **this person** as moved. Naming only the thread isn't enough |
| A story the game master writes, by an ending or by somebody working against the hero | Where the story is checked, when it is written | Refused, unless the story needs that person itself |
| A deeper layer written during play, by one of its endings (off by default, Q-843) | Where the layer is checked (`quest/written.py`) | The same |

**Two more ways were looked at and need no check of their own.** *A step of somebody working against the hero* was
checked with its story, and the quest named on its goal says whose it is. *A fact the game master sets itself,* at once
or for a later day, moves nobody: code already refuses it any fact that an author's or a story's effect rests on
(`authored_outcome`). A test holds both to that.

*An act* and *a force* are told apart by which of these they come through, not by a word the model writes. **It is asked
when a move is written, not when it comes about.** An ending may move somebody weeks later, and by then it is a fact of
the world. The review would have the check in the reducer. In this engine the reducer only writes what a rule has
decided, and proposals are checked one step before it, so that is where this goes. The effect is the same: no such
change is ever made.

**A move holds somebody. It must not mark them** (Q-994). Whoever has been moved stands where they were put, in place
of their whole day, so no plan of theirs could take a step. Leaving them out meanwhile is right. What is wrong is that
two of the three kinds of move never end:

| What moved them | When it ends today | Under this note |
|---|---|---|
| **A fact of the world,** set by an act, a force, a quest or a wait | When the fact no longer holds | The same |
| **The game master** | Never. A later move only sends them somewhere else | **After seven days.** Then their own day takes them back |
| **A step of their own goal** | Never | As the author wrote it. Later, a step may also say for how long, or that they go home |

**How the seven days end.** The game master's moves are kept apart, under a goal of their own, and each carries its
minute. One older than seven days is no longer read.

- **Another move starts the seven days again** (Q-1000). Step 1 counts how often anyone is held for more than a month
  that way.
- **What the move covered holds again.** Someone whom a fact of the world had sent to the mill, and the game master to
  the inn, is back at the mill.
- **They go even with the hero beside them.** Today somebody in the scene stays until their own day turns. The end of a
  move counts as such a turn, as the end of a meeting does. For that, code asks who is held twice: at the turn's start
  and at its end.
- **Somebody with no written day goes back to where the world put them.** This doesn't come by itself. A move also
  writes the place as the last one they were in, and somebody with no day stays in the last place. So a move marks that
  place as lent, as a cell or a hiding place is today, and a lent place is skipped once nothing holds them. **The same
  is true when a fact stops holding,** and is mended with it. In an older save nothing is marked, so a last place that
  is the ended move's own is taken for lent. One left by a fact that ended before the update can't be told from any
  other: whoever stands there stays, as today, until something moves them. That is accepted. All the written people of
  the three worlds have a day. Someone made during play may not.
- **A quarantine can still keep them** on the far side of its gates, as it does anybody. **The place must stay marked as
  lent while it does.** Today the gates hand back the last place and drop the mark, so they would stay for good once the
  gates open.
- **In a saved game,** whoever was moved more than seven days ago goes home on the first turn. That is meant.

**When two moves hold the same person,** the order stays as it is today:

| | Which counts |
|---|---|
| A game master's move and an author's step | The later one |
| Either of these and a fact of the world | **Never the fact,** even when it came later. A fact doesn't keep its minute |

So a fact that comes about during the seven days shows when they are over. For a week that is acceptable. Under an
author's step it wouldn't show at all, but no shipped world has such a step.

**One thing must be mended for this.** A goal keeps one date, and every step gives it a new one, even a step that moves
nobody. So an old move would look new and win over a later one. The minute of the move is kept beside its place.

So *is anything holding them now?* replaces *were they ever moved?* everywhere it is asked: troubles, plans,
invitations, wishes and meetings. When nothing holds them, they are back that day, with whatever they were allowed
before. The upgrade of a saved game changes nothing here: an old move has its goal's date. **Some facts are never
unset,** and somebody an act sent away by such a fact stays away, even once its thread is over. That is the story's
doing and right, but step 1 lists them.

**The author's own steps stay allowed,** though the third review would stop those too. A step that can't be taken holds
up every later step of that goal, and a main story can run to twenty acts, so the author's plan for that person could
stand still for most of a campaign. No shipped world has such a step today, so nothing hangs on it yet.

### Opening

A life story opens on a person who could have one, when no other is open and one of these holds:

- **the hero has taken a meaningful part** in their trouble or wish: helped with a plan or promised to, put in coin or
  lent it, stopped or spoiled something, or urged them for or against the wish. Talking about it, hearing of it or
  buying a drink isn't enough. Nor is a promise made in talk alone, which the game ties to no trouble: what the hero
  then does about it is;
- **the player chooses *Follow*** on the person's card, which needs the hero to know of the trouble or wish.

**When several people qualify at once, code chooses** (Q-1003): the one the hero did something for or against last. In
the same turn, the later change in that turn's order counts, and then the person's id. *Follow* always wins. The others
keep what the hero did, but no story opens on them later out of that old news. It takes a new meaningful part, or
*Follow*.

**Something settled in the same moment opens nothing.** A gift that covers all somebody needs leaves nothing to follow,
so it is kept with the things the hero did for them. A loan that covers it leaves a debt, and a story may open on that.

**Following somebody else, or *Stop following*, puts the open story aside** (Q-1005). Without that, one that has gone
quiet would hold the only place for months. It can be taken up again with *Follow*, from where it stood, and what
happened meanwhile is told as far as the hero has learned it.

### The continuing concern

When the story opens, it is given one sentence that says what it is about: for Bran, *keeping faith with his regulars
when he is short of coin*. It promises only what the game can show (section 5).

**It says only what the hero knows, like a chapter.** Code knows from the first day that the road is behind it. The hero
may not, so neither the sentence nor the brief says so until they have learned it. Then the sentence may become
*…while the road squeezes him for coin*, and learning it is the event that changed it.

**The sentence is for the reader. Code never reads it back.** What the story is about is kept beside it, as ids:

| Kept | What it is | For Bran |
|---|---|---|
| **Who** | The person | Bran |
| **Opened by** | The trouble or wish it began with, as a copy: the game keeps only the last ten settled troubles | His being short of coin, with the road as its cause |
| **Concern** | The trouble, wish or debt it is about now, by its id, and what it has been about before (since version 78, in place of a list of people) | His being short of coin; once the hero lends to him, that loan |
| **Goal** | One of the person's goals in the world's own text. Where there are several, the model picks from the list and code checks that it is on it | "Keep the tavern calm, paid, and orderly" |
| **Events** | The turning points, by id | His plan, the loan, the quarrel |
| **Wording** | The sentence now, the ones before it, and the event that changed each | |
| **Not known yet** | Which of these the hero hasn't learned, a cause among them. The brief leaves them out | That the road is behind it |

**The first chapter is told from how things stand, not from a turning point.** When the story opens, code takes one
picture: the trouble or wish as it is, the ways already tried, the debts and quarrels around it, and what the hero has
already done about it. The first four rows are filled from that, and what the hero doesn't know goes in the last.
Turning points count from then on.

**How much is kept has limits** (Q-1006). A campaign can run for years, and with *Follow* a player can begin many
stories. The limits:

| Kept | At most | When there is one more |
|---|---|---|
| What the hero did with people who could have a story | 3 things each, for 30 people | The person the hero did something for longest ago goes |
| Stories put aside | 5 | The one left longest is closed, with a closing chapter if there is news the hero has learned. **It doesn't count as over:** *Follow* opens it anew, without a wait |
| Events **the hero hasn't heard of**, in one story | Two for each trouble, plan, debt, wish, home, work, time in the cells and person tied to it | The first and the latest are kept. Those between go, and the latest keeps what led to it |
| Events the hero has learned that no chapter has told | No limit in the open story: the next chapter tells them. In one put aside, or waiting for a quest, the latest 3 | The older ones are folded by code into one entry, as below |
| The sentence's earlier wordings | One a chapter, so 5 | There can't be |
| Stories that are over | 20, each as its concern's ids and its last chapter | The oldest goes, but never one whose trouble, wish or debt is still open. Otherwise nothing would stop the same story from being told again (section 4, *The end*) |

**What the hero has learned, or did, is never dropped before it is told.** The limit is only for what they haven't heard
of. There, what goes is a middle step, never how it began or where it stands. An event a chapter has spoken of as still
to come is kept until it is told or its story ends. If the hero later hears of one that has gone, it comes back as
something learned that day, with what they were told and no more.

**A fold loses detail, not deeds.** For each group of linked events it keeps their ids, what kind each was and how it
came out, what the hero did in it, and any cause that names the hero. Only the days between and the smaller facts go.
The next chapter may then be shorter about them, but "with your help" and "because you" can still be said, and by the
same tables as for any other event. **What a story can end by is never folded:** the latest the hero knows of where the
person lives, of whether they are held, and that they are dead.

**Something belongs in a chapter only if it means something for the concern** (since document version 78;
[the next step](life-stories-next.md), section 2): it brings it nearer, sets it back, holds it up, changes who it depends
on, or ends it. Code reads that from the change and its ids (`rules/life_stories/bearing.py`), and the model can't supply
it. Until then it was enough that ids tied it to one of the story's people, and more than half of the chapters told of
somebody else's trouble. Anything else that happens to the person is left out, or waits for a story of its own.

The concern is one trouble, wish or debt at a time. It passes on in one case only: when its end left the same person
with another. The chapter says so, and the model rewords the sentence.

### Turning points

These are read from the changes the turn has already made.

| What happened | The change it is read from |
|---|---|
| A plan worked, partly worked, failed, was stopped or was dropped | `UndertakingSettled` |
| The trouble was answered, or a new one began | `TroubleSettled`, `TroubleBegan` |
| A wish was reached, changed, set aside or given up | `AspirationMoved` |
| A loan with the hero was made, repaid or broken | `LoanChanged`, but only when the loan is new or its state changes |
| They moved away, or took other work | `HomeMoved`, `WorkChanged` |
| They were locked up, or let out | Who the cells hold, before and after the turn |
| A death: theirs, or that of close kin or one of the story's people | Who is dead, before and after the turn. `PersonDied` alone would miss some: it is written for age and illness, and a companion's death or one in a fight is written otherwise |
| Something changed who they are | `CharacterChanged` |
| *Kept, but no chapter by itself:* the hero put coin toward their plan | `HeroPartChanged`, with the sum |

**That a plan has begun isn't a turning point.** How it came out is. The card can show that something is under way.

**Most changes to a loan aren't turning points.** The same change is written for a week's interest, a reminder, a part
paid and a debt that moves house. The rule compares the loan before and after: it is new, it has been repaid, or it has
been broken (given up, or settled by taking something).

**A gift toward a plan is kept too** (Q-999). Coin put toward what he is raising settles nothing, but it is what the
hero did, and the next chapter must know it. The game already writes it on the plan, with the sum, and the plan is tied
to its trouble. The record takes it from there. It doesn't make a chapter by itself. Coin handed over for no stated
reason isn't tied to anything and doesn't count. That gives four different things a hero's coin can do:

| | The trouble | What the hero leaves behind |
|---|---|---|
| **A gift of it all** | Answered | Nothing owed |
| **A gift of part,** into a plan's pot | Still open, with less to find for as long as the plan lasts. If it fails, the coin comes back to the hero | Nothing owed |
| **A loan of it all** | Answered (Q-993) | A debt with a day |
| **A loan of part** | Still open, with less to find, whatever becomes of a plan | A debt with a day |

**What is still needed is one number,** worked out in one place and read by the plan, the loan, the gift and the card:
*the trouble's sum, less what has been found for it, less what is in the pot of a plan that is raising it now.* **What
has been found is new,** and is kept on the trouble. Today a loan of part changes nothing: whoever raises the coin still
raises all of it, since a plan fixes its sum on the day it begins, and a friend who helps is measured against the whole.
Both are to read the number as it is that day. Only a plan that is raising this sum has a pot that counts: a burglar's
haul doesn't.

- **A loan counts only if it was made for that trouble,** from its card or with the reason said. It then carries the
  trouble's id. Any other loan is only a loan. Accepting one stays as hard as today: one at a time from the hero, no
  more than so many days' wages, and only from a hero they trust well, or don't mistrust while their own till is low.
  What a loan covered stays found when it has been repaid, and only then can there be a second one.
- **Coin that covers what is still needed settles the trouble and stops whatever plan was answering it,** the raising of
  the sum or a friend's help. A gift does that today for the plan it is given in. A loan doesn't, and the plan would go
  on for up to 30 days and come out a second time.
- **The pot is then part of what was paid, and isn't handed back.** He needs 100, his pot holds 90 of the hero's coin,
  and the hero gives the last 10: that is 100 from the hero, and none of it returns. The pot goes where it goes when a
  sum is raised. Today such a gift costs the whole 100 again, and then the 90 should come back. One rule covers both:
  **what came in beyond the sum goes back to the hero, up to what they had put in.**
- **When a plan ends and the trouble is still open,** the hero's stake comes back to them and the rest goes home, as
  today when a sum isn't raised in time.
- **When the road's recovery ends the need, the plan answering it stops the same day,** and the hero's whole stake comes
  back (section 5). Today the plan would go on, since raising a sum looks at its own step and not at the trouble, and
  the hero's coin would go to the town for a need that is over. It holds for a friend's help too, but not for a plan
  already done, such as a burglary whose haul is being kept. It is a cause of its own, *no longer needed*, and not *what
  they needed was given,* which stays the hero's. **Nothing else stops a plan this way.** A friend's help at a meeting
  can settle that somebody wants out of their work, and a stall they are building goes on, as today.
- **The road is asked with the day's troubles, before coin is raised.** A sum that would have been complete that day
  isn't needed any more, and the stake comes back. The trouble ends as answered, with the road as its cause, and not as
  lapsed, which can mark a character. A plan that already has an end, from the hero or a settled life the same day,
  isn't settled a second time: only the trouble is.
- **What the hero put in is never forgotten.** It is added up from the plan's list of what they did, which holds the
  last 16 things. Coin put in before that drops off today, and then goes to the town. The hero's own gifts toward the
  sum are to stay on the list, one entry a day, where that day's first one stood. A sum is raised for 30 days at most,
  so they can't grow long. The limit of 16 then counts everything else, and the oldest goes first, as today. Coin the
  hero was paid or took is on the same list and isn't a gift, so it is kept no longer than before. That needs no new
  field in a saved game.
- **How much to give, and when** (Q-1009). Putting coin in a plan gives everything the hero carries, up to what is
  missing; no sum can be named. And a gift is a move on a plan, so with no plan under way the hero can only lend. The
  answer is a sum the player names, and a gift that is possible without a plan: it adds to what has been found and stays
  with them.

**Some plans never end, and that is mended first.** It happens today, without this note, in two ways.

*A plan that is stopped.* A plan is settled in one change and ended in another. Three of the 19 kinds end by themselves
once they are settled: burglary, revenge and sabotage. The other 16 rely on whoever stops them, and two stops don't see
to it: one with coin in the pot, and a leader who calls it off because of what they hold against the hero. Raising coin
was run for 200 days after each way of stopping it:

| How it was stopped | With coin in the pot | With an empty pot |
|---|---|---|
| **The hero gave all that was needed** | The trouble is settled. The plan goes on, and its person is busy for good | It ends |
| **The hero talked its leader out of it** | The leader is free. The plan goes on, and the trouble is never answered by anybody else and never lapses | It ends |
| **The leader called it off over doubts of the hero** | Both: the person is busy for good, and the trouble stuck | The same |

The third way needs no coin: two failed tries at talking somebody out of a plan are enough for it, within a few days.

*A stall with a spoiled step.* A hero who finds the pitch or gets the tools for somebody can do it badly on purpose. If
nobody sees, the step is marked spoiled. A stall opens when every step is done and fails when one has failed, and
spoiled is neither. Run for 200 days, it was still under way: the sum raised, 60 coins in the pot, its person busy and
their trouble stuck. If somebody sees, the step fails and the plan ends as it should. No other kind has this: a burglary
and a sabotage read a spoiled step when they are tried.

Each such plan also takes one of its town's few places. **The mend is two rules,** applied when the day's plans are
settled:

- **A plan of one of the 16 kinds that is settled empties its pot by the rules above and ends.** It goes by kind,
  because the other three may still have something to do: a burglary keeps its haul for some days, and until then says
  only that nothing follows today.
- **A stall with nothing left to do and a step spoiled fails,** with the spoiled step as its cause, and the hero's stake
  comes back. The step says that it was the hero's doing.

**They also free the plans stuck in saved games.** A plan stuck for long may have outlived its trouble, since only the
last ten settled ones are kept. So when a sum was being raised, the plan itself says how much it was for. Whether it was
paid is read from its cause: *what they needed was given* means that it was, and with any other the stake goes back. A
loan that covers what is needed writes that cause too, with the loan's id beside it. **A stall is different:** its sum
is what a stall costs, not what its owner is short of. Its pot never counts toward the need, so whenever a stall stops,
the whole stake comes back. A plan made for a wish has no trouble at all, and is treated the same way. All of it is
tested for the 19 kinds, each way of stopping, a spoiled step where there can be one, with coin and without.

**And a stall that opens leaves its trouble open.** Whoever was short, or wanted out of their work, still is on paper
after their stall has opened. They can go on to look for other work, and only that or time, 60 days later, ends it. Two
other kinds leave it open on purpose, and say so: learning a trade isn't yet leaving one, and a petition is no answer.
The stall says nothing, and finding work, which answers the same wish to get out, does settle it. So an opened stall
settles it too, as answered, if it has a trouble and that is still open: one begun for a wish has none, and a meeting
may have settled it before. It is written before the plan ends, or the stall would be noted as a way that didn't work. A
story would otherwise say of a keeper with a new stall that nothing has changed.

**The story keeps each one in its own record:** what it was, its day, what caused it, the hero's part, and the day the
hero learned of it, empty until they do. It can't rely on the undertakings' list, which drops an ended one after twenty
others.

**The hero's part** has two halves, both worked out by code (Q-1004). The first is **which side they were on.** The game
already keeps each thing a hero does in a plan, by name and day, so nobody has to guess what they meant:

| Side | What they did |
|---|---|
| **For it** | Joined it, helped with a step, put in coin, gave what was asked for |
| **Against it** | Talked them out of it, spoiled a step, warned somebody, told the watch, threatened, stopped it or took what it was for |
| **Neither** | Asked about it, listened, advised another time, spoke of it to others, knew and stayed out |

The second is **what came of it.** Together they say what a chapter may say:

| | It worked, wholly or in part | It failed, was stopped or was dropped |
|---|---|---|
| **For it** | "With your help…" | "You helped, and it wasn't enough" |
| **Against it** | "In spite of what you did…" | "Because you…" **only if the record names the hero's act as the cause.** If not, that they were against it, and that it failed |
| **Neither** | What happened, and at most that the hero knew. No blame | The same |

- **When the hero's own act settled the trouble,** as when their coin covered all of it, that is "Because you…" too.
- **When the need ended by itself,** the plan was stopped but nothing fell short. For a hero who was for it: "You
  helped, and in the end it wasn't needed." For one who was against it, what ended the need, and no "because you".
- **Whether the hero caused it is read from a closed table,** since the end of a plan seldom names the hero. *They were
  talked out of it* and *what they needed was given* are only ever written by the hero's own move. *A step was spoiled*
  counts if that step is marked as the hero's doing. A loan for the trouble names itself, by its id. Five more ends rest
  on something the hero did, and the table says what each allows:

  | The end | Is it the hero's doing? | What a chapter may say |
  |---|---|---|
  | **Stopped in the act by the hero** | Yes. This one does name them | "Because you stopped them…" |
  | **Called off over doubts** | Yes: a doubt always points at something the hero did | To a hero who had seen them ask about the hero, that they gave it up because they no longer trusted the hero with it. To any other, only that they called it off. Never that the hero wanted that |
  | **The hero was in it and didn't come** | Yes | That they waited, and gave it up |
  | **The hero wasn't in it, and was there when it was to happen** | Yes. This one names them too | That their being there kept the others from it. Not that they meant to. The card needs a line of its own for this, since today it says *One of them couldn't be there* |
  | **Whoever it would have landed on was warned, or the watch was waiting** | Only if the plan's record has the hero's warning, or their word to the watch | "Because you warned them…" |

  Every other end is not the hero's, however likely it looks.
- **A hero who did both,** helped first and spoiled it later, is told both, in that order.
- **What followed from it is told as what followed.** A hero helps Bran ask Tomas, and the two quarrel: "With your help
  he asked, and they fell out over it." Never that the hero wanted the quarrel, or tried to prevent it.

**Events are grouped by cause, not by day.** Those that are linked and have already happened when a chapter is made go
into that one, even a week apart. One that comes later makes a later chapter, and a chapter that has been told is never
rewritten. Two that aren't make two chapters, even on the same day, and the second waits its turn. A chapter waits at
least two days of the game after the last one.

**Most changes don't say why today.** A trouble that is settled carries only its id, how and the day; a new home, new
work and a loan carry nothing. And some troubles are settled by a meeting between two people, with no plan at all. So
three changes get an optional cause, a kind and an id, written by the rule that makes them: `TroubleSettled`,
`HomeMoved` and `WorkChanged`. The cause is a plan, a loan, a gift, a meeting or the road. A loan has the id of its
trouble. **A change with no cause stands by itself:** it can be told, and nobody is given the credit or the blame.

**A chapter needs news** (Q-1001). It is made only from a group with at least one turning point that is tied to the
concern, that the hero has learned of, and that no chapter has told. **The chapter uses up only the events it tells.**
One in the same group that the hero hasn't heard of isn't in the brief, and stays for later. Days that pass, a trouble
that is still open, another plan begun or a gift of part don't bring one on. A story with no news waits, and the card
says that nothing has changed. There are two exceptions, each once in a story: the first chapter, told from how things
stand, and a closing one when the story ends without a turning point.

### How the hero learns

**An event is known only when something in the game has told the hero of that event.** The story adds no way of knowing.
It reads the ones there are:

| What the hero learns | How, today | What a chapter may say |
|---|---|---|
| **A plan,** one fact at a time: who, what, where, when, why, how | `UndertakingLearned`: overheard, listened to, seen, told or by word | Those facts and no others. Knowing who and what isn't knowing why |
| **A trouble** | The *why* of a plan, or overheard talk, which is kept in what the hero has heard | Whose it is and its kind. Never what lies behind it |
| **How a plan came out** | The Journal's card of any plan the hero knows one fact of. It shows the end, and a line on why, as soon as it is over (`undertakings/card.py`) | What the card says, learned that day. When a leader gives up over doubts of the hero, the card says only *They called it off.* That they had been asking about the hero shows on the card only while the plan is under way, so the story writes down that it was seen |
| **What lies behind a trouble** | **New, for the road alone** (Q-986): whoever tells the hero of a keeper who is short because of it says that the road is behind it, the keeper too. For any other cause nothing tells it | That the road is behind it, to a hero who has been told. Nothing otherwise |
| **Their own trouble, or that it is over** | **New** (*What the runs changed*, below): somebody who likes the hero well enough tells them in a talk, one thing a day | That it is so, learned that day. With the road, that trade is back |
| **A wish** | `AspirationLearned`: told by them, or heard | What they want |
| **Their own doing** | The hero's move, gift or loan | What they did, and what they could see come of it there and then. Not what the other felt, what it led to later, or why the coin was needed |
| **What changed while they were away** | Coming back after 14 days shows up to three things, one a person: a stall of their own, other work, a death, or lessons | That it is so. Never why |

**Somebody who has moved away isn't among them.** Earlier drafts said so, wrongly: *gone* there means dead, and of a
move the game says nothing. **New:** *Tomas doesn't live here any more.* A hero who comes home may then find him gone
and not know the reason. The chapter says that nobody has told them, and the reason can be a later one.

**The report says which event it showed** (Q-998). Only that one is marked as learned, not everything that happened to
the same person. **And what it had no room for must not be lost.** Today it is: the next return is compared only with
the last time the hero left. The story keeps such an event as not yet learned and offers it again at the next return.

**Which move it was.** The game keeps only the latest home somebody moved to. The story writes down each move of its own
people as it happens. If Tomas moves twice while the hero is away, the return says that he doesn't live here any more.
That marks his leaving this town as learned, and the second move is kept for later.

**What the hero doesn't know is kept and not told,** within the limits of Q-1006. When they learn it, it is told in the
order it happened, with what has been settled since told as past.

**There may be gaps.** Step 1 sorts every turning point into four: **learned**, **waiting** for the hero to come back
or for room in the report, **could have been learned**, and **no way to learn it today**, such as a debt that two people
settled between them when nobody spoke of it. The second comes by itself, and the third is the player's choice. The
fourth is a hole in the game. **If more than one in four falls into it, step 1 isn't passed:** the kinds that make it up
each get a way to be heard of first, as the road does (Q-986), and the count is made again. Nothing today shows that a
person *looks* troubled. It would be a good small sign, but the first version doesn't need it.

**What the runs changed.** The first count found the hole this section feared: a third of the turning points had no way
to be learned, most of them a trouble that was over. What a townsman settles by himself nobody spoke of, since people
only pass on a trouble while it is open. So whoever the hero talks to may now tell them of their own trouble, or that
one the hero knew of is behind them, by the same trust and the same limit of one a day as other private talk
(`rules/undertakings/confiding.py`). It holds for everybody, followed or not. After that no turning point was without a
way to be learned.

### What the next chapter is about

**This is asked only once there is news.** Then code lists what is open for them now and tied to the concern, in this
order:

1. **The concern,** if the hero knows of it and it isn't over, with the ways already tried crossed off.
2. **A cell,** if the person is held.
3. **Nothing.** Then the story is over.

Up to three things may be found true and open. **Here the model chooses** which of them the chapter turns on. That gives
the story some shape without letting it invent an event. If its choice isn't one of them, code takes the first.

### Telling it

A job writes the chapter from a brief that code makes: the person's public profile, the chapters so far, what happened
and when, the continuing concern, the hero's part, what is open, and what each way would cost. The brief holds only what
the hero knows, and goes through `for_the_model`, so no secret is in it. The model returns a title, the text and its
choice. The text is checked against the brief, as the narrator's claims are checked against the turn. A refused text is
asked for again with the reason. Plain lines made by code are used only when no model can be reached.

### Letting the person live

- **The card names its person under a key of its own** (`life.who`), which `protected` doesn't read. So they aren't
  frozen as a quest's people are.
- **They get more chances, never better ones.** This is a rule about pacing, and is written down as one. What a plan
  needs, what it costs and the odds that it works don't change, and the world's own limit holds. While the story is
  open, **they have a chance of their own each day, after the town's** (`rules/undertakings/choose.py`). A town's next
  plan falls to one person drawn from all who have a reason, so somebody followed could wait for months. If the town's
  draw brought nothing about them that day, they are asked by themselves, at the same odds as their town has: a plan of
  their own, a friend's help, or whoever they owe asking for it. It may stand one above the town's limit, so it takes
  nobody's place.
- **Shorter rests and coming first were tried and aren't used** (section 10, *What the runs said*). A followed person
  rests as long as anyone.
- **What an ended trouble leaves is for everybody.** Three in four troubles that end leave something behind within a few
  days: a quarrel after a debt that was asked for, a favour owed to whoever helped, a purse left short by a sum that was
  raised (`rules/undertakings/leaves.py`). At most two follow from one beginning, and none of it is chosen for the
  followed. Nobody rests before they answer one, since it is the last thing going on. That is what makes a second
  chapter come of the first instead of out of the air.
- **Nobody begins to want out of their work without a way to it,** and a town doesn't lose its day to somebody who
  can't act on it. Both were found by the runs, and hold for everybody.
- **Wishes keep their own pace** (Q-997). One turns at most every 120 days, a town of sixty adults or more at most
  every five, and what happens to somebody turns them only one time in three. Nothing here changes that, so a story
  about an ambition moves mostly by the plans made for it, and seldom by the wish itself.
- **A story about a wish is about the wish** (Q-1012, in place of Q-1010). Until version 78 a trouble of theirs joined it
  after 30 quiet days. What the hero does about another trouble of theirs makes no chapter now, and the last one tells it.
- **They aren't taken away by chance.** The World lives setting, which marries people off and lets them die of age,
  leaves them alone until the story is over. What comes of a plan, theirs or the hero's, isn't chance in this sense.
- **If a quest comes to need them** while the story is open, the story waits. The card says that nothing has changed.

### The end

It ends when the concern is settled or nothing tied to it is open, when they move away, die or are locked up for longer
than 30 days, or at the fifth chapter, which comes 30 quiet days after the fourth and 90 at most. The last chapter says
where they ended up, what has changed, what is still open and what the hero had to do with it
(`rules/life_stories/closing.py`; [the next step](life-stories-next.md), section 5). **Nothing is handed out for the
story's sake:** what changed has already changed. The hero gets a little experience, the same for every ending (Q-982).

**A story that reaches the fifth chapter with its concern still open** says where it stands and stops (Q-990). The same
concern can't open again by itself, by *Follow* or after any number of days. It takes a new event tied to it that the
hero has learned of: Tomas falls out with him after all, or the road leaves him short again. Otherwise the player
would be told the same story twice.

Later, a hero who comes back sees what became of them (*since you met*). After 60 days they may have a story about
something else.

## 5. Worked through: Bran and the Rusty Flagon

Bran is practical, guarded and protective of his regulars. The world says he wants to "keep the tavern calm, paid, and
orderly", and that he "watches debts carefully". His secret is that he lent money against the old mill. **Nothing below
uses it, hints at it or needs it.**

**The answer to the test is yes, but not with the parts as they are.** Three things keep him out today:

- **His seat.** He chairs the council. The settled life (Q-985) lets him in.
- **The main story,** once an act has named him. The same list lets him in when that act is over (Q-988). When the whole
  story is over, only his seat still holds him (Q-991).
- **The quests he gives.** *Rats in the Cellar* is under way from the first day and ends with telling him, and *The
  Missing Guards* needs him too. He is left alone while either lasts. That is right, but the second can last long, so
  step 1 counts the days.

And two things are missing around him:

- **A reason to be short of coin** (Q-986). Ordinary life can make a person short with no reason given. For a keeper the
  world already has one: bandits raid the caravans, "and trade into town is drying up". Trade on that road starts at 55,
  the bandits push it down, and under 40 the shops already charge more. **New:** under 40, a keeper on that road may
  become short, with the road as the recorded cause. It works for any keeper in any world. **The hero must be able to
  hear it:** whoever tells them that a keeper is short, the keeper too, can say what is behind it.
- **How often, and how it ends** (Q-1008). Nothing says either yet. The answer: one keeper in a town at a
  time, and the same one not again for 60 days. Once trade has been back over 40 for seven days, the trouble ends with
  the road's recovery as its cause. If it dips under 40 again, the seven days start over. Today nothing would end it but
  coin or 60 days. A plan that is raising the coin stops then too, and what the hero put in comes back (section 4,
  *Turning points*).
- **Someone who owes him** (Q-986). He "watches debts carefully", but no debt of his is written. Tomas the porter would
  owe him for meals. The world's text doesn't say that he eats there, so that is added too.

**Tomas's debt is more than one line in the bundle:**

- **No bundle can state a trouble.** It needs a field of its own (who, what kind, to whom, how much), a check, and a
  place in the launch. A campaign that has already begun doesn't get it.
- **It would be written off after 60 days,** as any debt is, perhaps before Bran is ever free to ask. A debt the world's
  author wrote doesn't lapse.
- **Tomas may raise the coin himself,** and while he does, Bran doesn't ask. If he has paid before the story opens,
  there is no debt in it, and the second column below is a different story. That is right in play. The scripts of step 2
  begin where he hasn't.

**What the game can't tell,** and so no chapter may promise or say:

- **That the Flagon loses its customers or closes.** Nobody but the hero is seen to spend there, and it can't fail.
  Closing it would also take the town's beds away (Q-987).
- **That Tomas's coin helps the Flagon.** When one townsman pays another, the debt is settled and no coin moves, since a
  town's households share one account. Bran is as short afterwards as before.

**What it can tell** is how he stands with people: whether he asks for what he is owed, lets it go or falls out over it;
whether he takes help, and from whom; whether he listens to the hero; and whether it leaves him softer or harder.
That is what his story is about.

### Chapter 1. A Careful Man, Short of Coin

It opens when the hero has heard that Bran is short and does something about it, or chooses *Follow*. Bran, who watches
everybody's debts, is short himself. He wants his tavern calm, paid and orderly. Tomas owes him, and asking for it is
where *paid* and *calm* pull apart. *He stands to lose:* the calm, if he has to start asking the people he looks after.

*The concern:* keeping faith with his regulars when he is short of coin.

**All of that is on record:** that he is short, what Tomas owes, his goal in the world's own words, his character, and
whatever the hero has done about it. If the hero hasn't heard of Tomas's debt, it is left out. **An earlier draft said
more than the record does:** fewer boots at the door, and that he had begun counting what is on the slate. The game
shows neither, so a chapter that said so would be made up.

That the road is *why* he is short, the chapter says only to a hero who has been told. To another it can come as a later
chapter: the road was behind it all along.

### Chapter 2 depends on what the hero does

| | The hero lends him the coin | The hero follows him, but leaves it to him | The hero talks him out of asking |
|---|---|---|---|
| **What code records** | A loan with a day to repay, for all he is short of. He accepts it from a hero he trusts well, or from one he doesn't mistrust while the inn's own till is low. His trouble is answered, and the hero caused it. The road is as bad as it was | He asks Tomas for what he owes. He may be paid, give more time, forgive it, or quarrel if he has a temper | He had meant to ask Tomas. The plan is stopped, and the hero stopped it |
| **The hero's part** | Their coin settled it: "Because you…" | None | Against it, and it was their doing: "Because you…" |
| **What is open now** | He owes the hero, and the day is coming | He is still short, whatever Tomas did. If they quarrelled, that too | He is still short, and Tomas still owes him |
| **Title** | *On Your Slate* | *What Tomas Owes* | *Let It Lie* |
| **What it is about** | He watches other people's debts, and now has one of his own | He looks after his regulars, and has just asked one of them for coin | He took the hero's word over his own judgement, and he is still short |
| **How it may end** | He repays it. Or he can't, and the hero decides what a friend's debt is worth | He raises the coin another way. Someone makes peace between the two of them, or nobody does | He raises it another way, without a quarrel. Or he asks after all, a month later (Q-1007) |

**The last cell needs a rule that isn't there** (Q-1007). Once a plan has ended, that way is crossed off for that
trouble for good, however it ended. So a Bran who was talked out of asking never asks again, and one who gave Tomas more
time never comes back for the coin, though the code's own note says *for a while*. The answer: a way that was only
talked out of, or put off, may be tried again after 30 days, by anybody.

A hero he doesn't trust that far can still give him the coin, or put some toward what he is raising, while such a plan
is under way and they know of it. Both leave him with nothing to repay.

**A loan for less than he needs settles nothing** (Q-993), and neither does a gift. It is a turning point, since he now
owes the hero, but he is still short of the rest. What he has already raised counts, and so does what the hero gives.
He can't borrow a second time while the first loan is open, so the rest must come as a gift, from his own plan or from
somebody else. The card says how much would cover it before the hero lends. A loan that covers the rest settles it, and
stops his own plan if one is under way. What the hero had already put in that plan's pot is part of what was paid, so he
owes only what was lent.

If the talk in the third column fails, he goes ahead, and knows what the hero tried. How that comes out is a chapter
too, and the hero was against it. **That holds for the first try only.** After a second he holds enough against the hero
to give the whole thing up a few days later. Then the chapter is about that: he meant to ask Tomas, and let it go. That
he no longer trusted the hero near it, it says only if the hero saw him asking about them. He is still short, and Tomas
still owes him.

**And help can fall short.** The hero puts some coin toward what he is raising, he goes on with it himself, and it
fails. The gift brings no chapter when it is given. The failure brings one, and it says both: the hero helped, and it
wasn't enough. It doesn't say the trouble is settled, and there is no second chapter for the gift. Today the hero's coin
comes back to them when such a plan fails, and what he had raised himself goes back to the town. So he is short of the
whole sum again, and the chapter says so.

**The third column is milder than the second draft made it.** There the hero spoiled his plan and was hated for it.
The game doesn't allow it: only looking a place over, getting a tool and finding a pitch can be spoiled, not asking for
a debt or raising a sum. A hero who makes an enemy of Bran this way would need a new move. The first version leaves it
out, and the owner's reading in step 2 says whether the story needs it.

**There is a fourth way: do something about the road.** Finishing *Bandit Trail* or the merchant's job, or beating the
bandits, already pushes that trouble back. A hero who does it for the caravans changes Bran's story without ever
speaking to him about coin. The chapter may say that the road is better, that this is what ended his being short
(Q-1008), and that the hero beat the bandits, each if the hero knows it. If he was raising the coin, he stops, and a
hero who had put some in gets it back: they helped, and in the end it wasn't needed. **It never says they did it for
him.** Trade comes back once the bandits' trouble is over (*Built differently*).

**He can become a different person.** A quarrel, a robbery or a spoiled plan can leave a mark on someone's character
today, one time in four. A Bran who is warmer or harder than he was in chapter 1 is a turning point like the others.

One caution. What he keeps to himself about *The Missing Guards* (no talk of lights before the fair) is a secret like
the other and never reaches a chapter.

### A second example: Tomas, who wants to leave

Tomas, the porter, is the technical example, for a story that starts from a wish. The world says he wants to "earn
enough to leave town". **Today nothing can come of it:** living somewhere else isn't one of the seven wishes
([npc-lives.md](npc-lives.md) names it, `somewhere_else`, for later), he has nobody in another settlement to go to, and
his goal isn't marked, so he is taken to be content.

He would need one new wish, with the coach fare of 2 gold 5 silver as its first need, a tie with Marta, who keeps the
inn at Frost Haven, and the mark on his goal (Q-981). Then the same first chapter could lead to three others: the hero
pays part of the fare, and he finds it hard to go; the hero lets it be, and he stops asking; the hero stops the burglary
he planned for the fare, and he holds it against them.

**This comes after Bran** (section 10). It adds a kind of wish, and Bran's story doesn't need one. His secret, what is
in the sealed crates, stays out of it in the same way.

## 6. What is new

| New | Size |
|---|---|
| **A plan that is stopped, or whose step was spoiled, ends,** and **a stall that opens settles its trouble** (section 4, *Turning points*) | Mends of faults, not a part of this feature: two rules where the day's plans are settled, one line where a stall opens, and a list that doesn't forget the hero's coin |
| **The life story's own record,** a part of the campaign of its own: the concern and its ids, its events (day, cause, the hero's part, when and how the hero learned), its chapters, when it may turn next, and what an unfinished one was about. And the last three things the hero did with each person who could have a story | A new document version |
| **One rule** that opens it, reads the turning points, says what is open and ends it: `rules/life_stories/` | One new mechanic, with its owner and its rows in the coverage table |
| **The settled life** (Q-985, Q-988): who has one, and the short list of what they may do | One new function beside `never_picked`, asked at the four moments of section 4, the last at the start of the day. Wishes ask it only to pause (Q-996), with the day the pause began kept on the wish (Q-1002). The end of a plan can say that its way isn't to be crossed off |
| **The people of the threads that aren't over** (Q-991) | One function, in place of the same two lines in `never_picked` and World lives |
| **Who may move them** (Q-992) | One function, asked at the five places in section 4 where a move is checked, and shown in the game master's prompts. An act's crossing can name a person as moved |
| **A game master's move that ends** (Q-994) | One condition where such moves are read, one where somebody's place is worked out, a mark on a place that a move lent, and the move's own minute beside it. It changes every campaign, story or not |
| **What coming back shows** (Q-998): somebody who moved away, which event it was, and what is still waiting | One more kind of change, and an id, in a report that exists |
| **A keeper short because of the road** (Q-986, Q-1008) | A cause for a trouble that exists, a way to hear of it, how often, how it ends, and the plan that stops with it. Two days are written down for it: when trade was last back over 40, on the trouble, and when each keeper's last such trouble ended, for 60 days |
| **A debt written in a bundle** (Q-986) | A field, its check, its place in the launch, and no lapse. Then Tomas's in the Market Road, with the line that he eats there |
| **What is still needed** (Q-993) | One function, *found* on the trouble, a trouble's id on a loan, and a covering loan that stops the plan. Raising a sum and helping a friend read that number instead of a fixed one |
| **A cause** on a settled trouble, a new home and new work | An optional field on three changes, and the closed table that says when it was the hero |
| **A way tried again** (Q-1007) and **a gift of a named sum, with or without a plan** (Q-1009) | A day beside a way already tried; one move changed and one added |
| **The brief, the job and the check** of the text | A new job beside the story job, sharing its queue |
| **Its place in the day:** a followed person's own chance, after the town's | A few conditions in a rule that exists |
| **What an ended trouble leaves,** and **people who say what troubles them** (section 4) | Two small rules for every campaign, found by step 1 |
| **The card,** with *Follow* and *Stop following* | One component in the Quests tab, and a button on the person's card |
| **Later: the wish `somewhere_else`** and Tomas's lines | An eighth kind of wish |

**Not added:** a general engine for stories, a system of theories, or a second one for ambitions.

`_check_package` stays as it is. A life story has its own check and doesn't loosen the one for mysteries.

## 7. Settings

**Life stories: On (default) or Off,** beside the game master's stories. It needs Undertakings and Ambitions on; with
either off, none opens. An author can keep a person out with the mark they have today, `settled`.

## 8. How we will know it works

**The cold reader of [written layers](written-layers.md) has no say here.** It measures whether a mystery is fair. It
can't tell a good story from a dull one.

**Three kinds of story are tried, not one:** a business in trouble (Bran), an ambition (one of the three people in
Vesper-9 whom the world gives a wish, Brother Static, Ines Okoro or Pell Sato, taken long enough ago that it may turn)
and a friendship going wrong (a quarrel between two people of a town). **Each is played three ways:** the hero helps,
meddles, or knows and stays out.

- **By code:** the three ways give different second chapters; every chapter's events are tied to the concern; the hero's
  part is the one the record shows; nothing they learned or did is lost before it is told, and of what they missed only
  what Q-1006 lets go; nothing is told that no record shows them learning; the person isn't frozen; nobody with a
  settled life does anything off the list, is asked into it or acts on a wish; nobody is moved by anyone who may not, or
  is left out by a move that has ended; a gift or loan of part leaves the trouble open, and each of the four uses of
  coin leaves its own record; the hero never gives more than was needed on the day they gave it, and all they put in a
  plan comes back when it stops unpaid; every plan that is stopped also ends; the hero is named as the cause only where
  the closed table says so; a return marks only what it showed; an event the hero hasn't heard of is still there after
  the chapter that left it out; what is kept stays under its limits; no chapter without news, and no news told twice; a
  paused wish has as many days left after the pause as before; of several who qualify, the same one is chosen every
  time; the odds, costs and needs of their plans are the same with the story open and closed.
- **By a model gate:** nothing in a chapter that isn't in its brief, no secret, and no credit or blame the brief
  doesn't give, over 60 chapters.
- **By reading:** the owner reads three whole stories from played campaigns, one of each kind, not picked for being
  good. For each:
  - Would you want to know what happens next?
  - Did what you did matter?
  - Does each chapter follow from the one before, and is it still the same story?
  - Has the person changed, or have you come to see them differently?

**It has worked if** two players who met Bran tell different stories about him, and both can say what they did that made
the difference.

## 9. What could go wrong

- **Too little happens.** The rules may give a person one turning point and then nothing. This is the biggest doubt, so
  step 1 measures it before anything is built.
- **Too few people qualify, and fewer with every act.** Without Q-985, one shipped world has no written person who could
  have a story. Without Q-988, a long campaign uses up its best-known people.
- **The hero never hears.** A story can move and the player not know it. Step 1 counts how much is ever learned, and
  isn't passed if more than one turning point in four can't be.
- **One rule lets them in and another keeps them out.** Seven parts of the game each decide who may be touched:
  troubles, plans, invitations, wishes, World lives, moves and stories. That is how today's gaps came about. The audit
  in step 1 puts them side by side, and stays as a test. A new way to begin a trouble or move a person fails it until it
  has a row.
- **One rule quietly undoes another.** Being allowed to be moved must not end being allowed to live, and letting
  somebody answer a debt must not wake an old wish. Both were true of the last draft. The audit tries each pair.
- **The same chapter comes twice.** A trouble can stay open for weeks, and *still short of coin* is true every day of
  them. That is why a chapter needs news, and why the audit leaves a trouble alone for weeks to see that nothing comes.
- **It reads as a log.** "He was short of coin. He raised it." The concern, the stakes and the model's choice of what to
  turn on are there for this. The owner's reading decides.
- **Everyone's story is about coin.** Two of the three ordinary troubles are. If step 1 shows it, the answer is more
  kinds of trouble, not better wording.
- **Following somebody makes their life worse,** because more happens to them, **or their neighbours' emptier,** because
  the followed take the day's one plan. Step 1 and the balance run compare followed people with others.

## 10. Build order

0. **Finish what is under way:** the wording of *The Missing Guards*, the fresh readings, and Juno's tag if it needs it.
   Written layers stay paused, and the two are never merged into one quest generator.
1. **Check who may do what, then measure. Only the mend changes a campaign.**

   **Three things come before the audit.** *The plans that never end, and the stall that settles nothing* (section 4,
   *Turning points*), are mended by themselves, with their own tests, in every campaign (one test of today's looks up a
   stall's trouble long after, and the published-world golden may move), since the runs would count them as quiet lives.
   *All the questions are answered.* *And the pure rules this step tries are written in their final place, behind one
   switch.* They are the settled life, the pause, who may move whom, a move's end, what is still needed with the
   covering loan, the road as a cause with its end and the plan it stops, a way tried again, a gift of a named sum, and
   the shorter rests. The switch is a value in the campaign, as the one for written layers is, and a campaign without it
   has it off. No player sees it, and only the audit and the runs turn it on. With it off, no new field is written, so
   no document changes its shape. What is measured is then what will ship, not a copy of it. Step 2 removes the switch.

   **First the audit.** For every written person of the three worlds, in six states (at launch, needed by an act,
   between two acts, after the thread is over, with a seat, followed), a table of what each of the seven parts says: may
   an ordinary trouble fall to them, may they begin each kind of plan, be asked into one, have a wish, be paired by
   World lives, be moved and by whom, and have a story. It is made twice, with the switch off and on. **Every difference
   must be one this note asks for, and no two parts may disagree about the same person.**

   **Then two lists, made from the code and not from memory.** *Every way into a plan:* what begins a trouble, begins a
   plan, asks somebody in, has them help, or takes a plan to its next step. *Every way to move a person:* the seven rows
   of *Who may move them*, and each place in the code that writes one. The second also has what holds somebody
   without being a story's move: a new home or new work, an arrest, a marriage, a quarantine, a sick bed, hiding, and
   joining the hero. Each entry says where it asks, or why it needn't.

   **Eleven things are tried by themselves,** since a table wouldn't show them:

   1. **An old wish.** Somebody who already has one gets a settled life. They begin no plan off the list, and the wish
      neither moves nor is lost. After 200 days it goes on with as many days left as it had, whether it was waiting to
      turn, set aside, or had a failed way behind it. While it is paused, nothing uses it: no plan, no turn, no end, no
      word of the hero's, no teacher looking for a pupil. A death ends it.
   2. **Every kind of move:** an act with and without a crossing that names the person, a force, one working against the
      hero in a story, a fact that waited, the game master, a story or a deeper layer it wrote, and an author's step,
      each while it lasts and after it ends. The step is tried twice, brought by its day and by the game master. No
      shipped world has such a step, so one is made for the test. Facts that move somebody and are never unset are
      listed.
   3. **The end of a game master's move:** with the hero there and away, after a second move, over an older fact and a
      newer one, over an author's step, after a step that moves nobody, with a quarantine between, for somebody with no
      written day, and in a saved game. **The person must stand where they stood before,** or where their day has them.
   4. **The draw,** for each of the three ordinary troubles, in a town where everybody has a settled life.
   5. **The hero's coin:** a gift and a loan, of all and of part, leave four different records tied to the same trouble.
      A part lowers what a plan still has to raise, and what a friend would have to spare. All of it stops a plan under
      way, and the plan ends. With 90 of the hero's coin in the pot and 100 needed, a last 10 settles it and none of the
      100 comes back. A loan made for something else changes nothing. After a part loan is repaid, what it covered still
      counts. When the road recovers while he is raising the coin, and while a friend is helping, the plan stops that
      day and the hero has all of their coin back.
   6. **What brings a chapter on.** A trouble left alone for 50 days, a plan begun and a gift of part bring none.
      (After 60 days an ordinary trouble lapses, and that is news.) One piece of news brings one. News the hero hasn't
      heard brings none until they do.
   7. **Who is chosen,** when the hero has done something for three people in one turn, and again after loading a save.
   8. **A plan under way when the settled life begins,** for each of the 19 kinds, on the day it would be settled, led
      and joined, with a meeting to ask them in still planned, and already done with its haul kept. No stall opens,
      nobody moves, nobody is made a member by that meeting, no pot is left over and no way is crossed off. What was
      done before runs out its days.
   9. **What coming back shows.** Somebody moves twice while the hero is away, and more happens than the report has room
      for. The first move is learned, and the rest is kept.
   10. **What a chapter leaves over.** Two linked events, one of them learned. The other isn't told and isn't lost.
   11. **How much is kept.** The hero follows one person after another for 1,000 days. The record stays under its
       limits, and everything the hero did or learned is told, if only in a fold.

   5, 6, 7, 9, 10 and 11 need the story's own record. They are tried on a trial version of it that lives with the
   audit, since the real one is step 3. The parts of 5 about the plan itself run on the real rules.

   **Numbers 1 to 5 and 8 must pass before the owner reads anything of Bran.** Otherwise a good story could rest on a
   rule that doesn't hold.

   **Then the runs.** Run the shipped worlds for 100 days with a scripted hero who helps, meddles or stays out, on the
   same seeds. To meddle is to spoil a plan where that can be done, and otherwise to talk them out of it. Each run adds
   one thing to the run before:

   | Run | What it adds | What it tells us |
   |---|---|---|
   | **A** | Nothing: the rules as they are | Where we start |
   | **B** | The settled life | Whether letting them in is enough |
   | **C** | Shorter rests for the followed | Whether pace is the problem |
   | **D** | The followed come first | What that adds, and what it takes from others |

   *For the followed:* turning points each, how far apart, of which kinds, which carry no cause, how many were learned,
   are waiting, could have been learned or had no way to be, how often a second plan follows the first, how their plans
   come out, and the days a quest kept them out. *For everybody else:* how many plans they begin, how many days longer
   they wait for one, and how many they lose to the followed, set against run B on the same seeds. *For the three kinds
   of story* (section 8): whether they really differ. The main story's acts are written by a model, so the runs have
   none.

   **An ambition needs a longer run.** In 100 days no wish can turn twice. The one in Vesper-9 is run for 250, starting
   with a wish taken more than 120 days before, under the rules that did best above. It tells us how much of such a
   story comes from the plans and how much from the wish.

   **One more run puts the design sample's first act in.** Today that act is only a text in a design note, so it is
   first written as something that can be loaded. The run follows Bran through it and out the other side, and checks
   five things:

   1. between acts he can have the troubles on the list, and answer them;
   2. he never begins, joins or goes on with anything off it;
   3. neither the game master nor another thread's force moves him, though the script tries, and another thread's act
      does only with a crossing that names him;
   4. he is kept again as soon as a later act needs him;
   5. once the thread is over, only his seat holds him back, unless a fact the act set still keeps him somewhere.

   **If fewer than half of the followed get two turning points in 30 days, stop and look at why** (Q-984). A run that
   passes isn't taken up for that alone: the least change that is enough is the one to build.

   #### What the runs said (2026-12-23)

   **Passed, but not by any of the four rules planned.** The first count found three holes: a third of the turning
   points couldn't be learned, an answered trouble led to nothing, and a followed person waited months for the town's
   draw to fall on them. Rests were not what kept them. So five rules were run, on the same seed for 100 days, in the
   three worlds with the three heroes:

   | Run | What it is | Followed with two turning points in 30 days | Turning points in 30 / 100 days | Plans of the others |
   |---|---|---|---|---|
   | **B** | The settled life alone | 0 % | 0.5 / 2.3 | 2.4 |
   | **L** | B, and what an ended trouble leaves | 11 % | 0.6 / 3.2 | 2.7 |
   | **E** | L, and people who say what troubles them | 28 % | 0.9 / 3.5 | 2.8 |
   | **G** | E, and the followed come first in the draw | 28 % | 1.0 / 4.3 | 2.8 |
   | **N** | E, and the followed have a chance of their own | **66 %** | **1.9 / 9.2** | 5.9 |

   **N is what was built** (section 4, *Letting the person live*). In N:

   - **By world:** Aurelia 100 %, The Market Road 83 %, Vesper-9 42 %. By hero (absent, helping, meddling) 66 % each:
     what the hero does changes what happens, not how much.
   - **Learned or not:** 51 % learned, 2 % waiting, 46 % could have been, **none without a way.**
   - **What came next:** 77 % of those who began a plan began a second. The gap between two turning points was 4 days.
   - **The neighbours** didn't pay for it. They began more plans than in B, not fewer, and waited 10 days for one
     instead of 9.
   - **How stories ended:** 26 went quiet, 25 reached the fifth chapter.

   **Three things to know about these numbers:**

   - **They are mostly about coin,** as section 9 feared: a plan that worked 159 times, a debt or sum paid 144, newly
     short 60, newly owing 58, against 14 plans that failed, 7 stalls, 6 quarrels and 5 debts forgiven. More kinds of
     trouble are the answer, not better wording. That is left for a later note.
   - **Only one seed was run,** and 54 of the 63 campaigns in N finished: the machine ran out of memory, and the missing
     ones are Aurelia's and Vesper-9's. The other rules were stopped at 138 of 252, once the order was clear.
   - **The followed person trusts the hero from the start** in these runs, and the scripted hero pays half of a trouble
     once. A player who is a stranger to them waits longer.

   **Who is reached at all:** The Market Road 7 of 11 written people (6 before), Aurelia 3 of 12 (none before), Vesper-9
   11 of 17 (10 before). In the Market Road, Bran joins them once *Rats in the Cellar* is done. Somebody whose whole day
   is spent more than half an hour from their town can only do what needs no step in it.

   **Stories about a wish are too slow.** Two people with a wish were followed for 250 days in Vesper-9, by a hero who
   helped and by one who was away. Dell Lomax's story had two chapters, on day 0 and day 140. Brother Static's had its
   first and nothing after it, though he had eight troubles of his own in that time: none of them was tied to the wish,
   so none belonged to the story. Stories about a trouble or a debt move; one about a wish mostly waits. What to do
   about it is Q-1010.

   **One fault of the scripted hero:** in Vesper-9 the helper asked to give half of a sum in copper, which that world
   doesn't use, so it gave nothing. Its numbers there are those of a hero who only follows. The script was mended
   before step 5.
2. **Bran, by the rules alone.** The rules of step 1 are turned on for every campaign, with what a finished thread lets
   go. This is where the document gets a new version: the mark on a lent place, a move's minute, *found* on a trouble,
   the trouble on a loan, the causes, and the day a wish was paused. For the road there are two more: the day trade came
   back over 40, kept on the trouble and cleared if it dips again, and the day each keeper's last trouble over the road
   ended, dropped after 60 days. Neither can be worked out later, since the world keeps its last 12 events and the last
   10 settled troubles. The day beside a way already tried is one as well (Q-1007). The upgrade
   fills in none of them, and an old campaign reads as one that has nothing yet. Tomas's debt is added, with a way to
   hear of the road and to lend for a trouble. Then comes Bran's story three ways in a script, with the chapters in
   code's plain lines. A fourth script gives him part of the coin and lets his own plan fail (section 5), and a fifth
   mends the road without a word to him, and must not say it was done for him. These two are checks, not stories. The
   owner reads the three. **Go on only if they are three different stories worth telling.**
3. **The smallest mechanic that tells them:** the record, the rule and the card.
4. **The telling:** the brief, the job, the check and the model gate.
   #### What the model gate said (2026-12-23)

   **82 chapters of 18 stories were asked for, and all 82 told** (Haiku, low effort): 71 at the first try, 10 at the
   second, 1 at the third, 8.3 seconds each in the middle and 24.7 at most
   ([results](../../measurements/rpg-life-stories-haiku-2026-12-23.md)). Read by hand against their briefs, none told a
   secret, gave the hero credit they hadn't earned or made anything happen. Six have a small slip:

   - Bran's story when the road recovers, chapter 5, speaks to Bran where it should speak to the player;
   - Kael's when the hero meddles, chapters 2 and 5, calls the bounty "still unclaimed", which nothing says, and
     chapter 4 says in its title who the quarrel was with;
   - Marta's when the hero helps, chapter 1, says "the inn stays open", which was never in doubt;
   - Ilya Sorn's, chapter 5, says "what is left is Moth", which is hard to follow.

5. **Played campaigns** with the three kinds of story, the owner's reading, then the setting's default.

   #### What the played stories said (2026-12-23)

   | Kind | Who | Helped, meddled, stayed out |
   |---|---|---|
   | **A business in trouble** | Bran | **Three different stories.** The second chapters differ in who owes whom |
   | **A wish** | Brother Static of Vesper-9 | **One story, with other sums in it.** Five chapters in 69 days, all of them about the coin he was short of. The wish itself never moved |
   | **A friendship going wrong** | Elandra and Kael | **Two stories.** With help or without, a friend makes peace between them on the fifth day. When the hero talks him out of it, a later try makes things worse |
   | *The same, a second pair* | Thorin and Elara | **None.** Nothing came of it in 90 days, and it closed |

   So the test of section 8 holds for the first kind, half for the third and hardly for the second. Three reasons:

   - **The hero has nothing to do about a quarrel.** They can step into a plan to make peace once they know of it, and
     such a plan may be over in days. Coin doesn't mend a quarrel, and nothing else was on offer when this was played
     (Q-1011; since then [there is](life-stories-next.md)).
   - **A quarrel is rarely what a story opens on.** In 30 runs of 60 days none did, so both pairs were set at odds
     before the first day. That is the script's doing, not the game's.
   - **One listening friend ends one side's quarrel.** So [social life](social-life.md) has it (section 5, `helped`).
     The two stay as cold as they were, and the story has nothing left that is open. Thorin's went that way.

   **The setting's default is On,** as section 7 has it. A story costs nothing until the hero has a part in somebody's
   trouble, and the player can stop following at any time. The owner's reading may change that.
6. **Later:** the wish `somewhere_else` and Tomas; more than one story at a time.

### Built differently

Found while building, and decided by what the code or the runs showed:

- **Three rules hold for every campaign, not only for the followed:** people say what troubles them (*How the hero
  learns*), an ended trouble may leave another, and a day on which the town's draw picked somebody who couldn't act is
  no longer lost. The third was a fault of today's game.
- **The switch for the runs** was a flag in the module, not a value in the campaign, and step 2 took it out.
- **The rules of the runs are B, L, E, G and N,** not the four planned.
- **The record is the real code,** not a trial version of it: the runs measured what the game now does.
- **A story with nothing open closes after 30 quiet days,** when the hero never heard how it came out.
  Days it lay aside don't count.
- **A story put aside to make room** is kept among those that are over, marked `closed`, and *Follow* takes it up. It
  gets no last chapter (since version 78), and *Follow* is on the person's own card.
- **A story opened anew before the chapters of the one it goes on from were written** tells their news itself, the older
  folded, so nothing is lost. For that a chapter keeps its events as they were until its words are there.
- **A story may come to its end while it is put aside.** *Follow* then gives its last chapter and what an ending pays,
  and the one that is open stays open.
- **Coin put into one step of a plan on one day is one event** with all of it; each gift is its own. What is put in after
  a chapter told of that day is another.
- **Being held ends a story only by the latest time in the cells,** and only if the hero knows of that one.
- **One story keeps at most 40 events the hero hasn't heard of,** whatever they are about.
- **Trouble over a road begins with the week's other troubles.** Its cause is told with the trouble, by whoever's it is,
  so there is no later event for learning the reason alone.
- **Trade comes back.** It didn't: a pressure only ever pushed trade down, and stopped when it was over, so the road
  could never have ended a trouble. Now trade climbs again, as fast as it fell, up to 50, once no pressure bears on it.
  This holds for every campaign and every shop's prices.
- **A town whose own region keeps no trade** is judged by the worst of the roads out of it. The Market Road's town is
  one: without this, Bran could never have been short because of the road.
- **An author's debt:** at most two a person, each worth 1 to 20 meals. It lapses once one of the two is dead.
- **Bran is reached only once *Rats in the Cellar* is over,** since that quest needs him.
- **People are known by the world's own list,** not by an id that begins with `npc:`. Vesper-9's ids begin otherwise,
  and rules that looked at the id had passed over everybody in it. That was a fault of today's game too.
- **The record is a part of the campaign of its own,** `life_stories`, not in the quest log: the player's view carries
  that log, and the record holds what the hero hasn't heard.
- **Coming back shows what waited:** the change the hero is shown on returning after 14 days or more is what teaches
  them that somebody moved.
- **The hero's sides are kept when a story ends,** so its last words can look back on every chapter.
- **The card's coin moves give all that is needed,** and only when the purse covers it. A smaller sum is typed, and the
  card says so.
- **The moves of a plan stand on both cards,** the story's and the plan's own.
- **A chapter stands on the card before its words do.** It says that it is being written, and the hero is told of it
  when the words are there. The opening and the end are told at once.
- **Two reads of a chapter, not one.** Rules hold it against its brief: no name, number, credit, blame, order or secret
  that isn't there. Then a second, small call reads the two side by side for what a rule can't see. Three tries, each
  told why the last was refused; after three refused jobs it is asked for once a day.
- **Code's plain words** are used when no model is set up, or none could be reached three times running, never because a
  text was refused.
- **The model writes the concern as well,** one line in the first chapter, and again only when news changed what the
  story is about. It picks which of the person's own goals the story turns on, once.
- **Naia of the Open Hand,** Aurelia's twelfth written person, belongs to no town, so nothing reaches her.
- **Typed words of a loan are never read as a gift.** The model that reads what the player types took a stranger's
  "I'll lend you twenty" for a gift, and the coin was gone with no debt. Code now looks for words of lending or paying
  back, unless the line says there is no need to.
- **Reading the played stories against what happened found four faults, all mended.** The brief called a trouble over
  before the hero had learned it. Coin the hero gave somebody with a wish was missing from their story, since the
  month's wait held for it too. "It is the roads that choke trade" didn't say that the trouble came of that: it is
  now "Bran is short of coin, because the roads choke trade". And a chapter about the other side of a quarrel had
  nothing to say of the person it follows, so it was refused three times. The brief now has how things stood when the
  hero last heard of them.

## 11. What the owner decided

The first thirty-four on 2026-12-23, each as recommended. Two have come up since, and the owner asked for the
recommended answer to every question. So Q-1010 is built, and Q-1011 came with [the next step](life-stories-next.md).

| Id | Open to the owner's change | As recommended |
|---|---|---|
| Q-1010 | *Replaced by Q-1012.* **What should a story about a wish do when the wish stands still?** In the 250-day run it had one or two chapters, while its person had troubles of their own that it never told | **Let the next trouble of theirs that the hero learns of become part of it,** once 30 days have passed without a chapter. The other way, turning wishes faster, changes the lives of everybody (Q-997) |
| Q-1011 | *Built with [the next step](life-stories-next.md), section 4, with two moves more (Q-1016).* **Should the hero be able to do something about a quarrel?** Today they can only help or hinder somebody else's plan to make peace, if they hear of it in time. So a story about a quarrel hardly turns on what they did | **Yes, but in a later step.** Two moves would do: speak for one to the other, or bring the two together, at the odds a go-between has. [Social life](social-life.md) names both (section 8) and leaves them to `make_peace`, so they belong to every campaign and not to life stories alone |

Decided:

| Id | Question | Decided |
|---|---|---|
| Q-976 | **Where does it show?** | **In the Quests tab, as a card of its own kind,** with no objective. It is what the player is following, and that is where they look |
| Q-977 | **How many at once?** | **One, in the first version,** in a place of its own beside the two stories under way. The others stay eligible, with what the hero did kept |
| Q-978 | **Does it open by itself, or does the player ask?** | **Both:** by itself after a meaningful part (a plan helped or stopped, coin, a promise to take part in a plan), never after small talk; or with *Follow* on the person's card |
| Q-979 | **May a followed person get more chances to act than others?** | **Yes in principle,** at the same odds, costs and needs. Shorter rests and coming first are measured apart. Coming first takes a day from a neighbour, so it is used only if shorter rests aren't enough, and then with a limit |
| Q-980 | **May it end badly, and can they die?** | **Badly, yes.** They don't die by chance while the story is open; they can from what somebody does |
| Q-981 | **May Tomas get a tie with Marta and his goal marked?** It adds to what the world says of him | **Yes, but later,** with the wish he needs (step 6) |
| Q-982 | **What does the player get at the end?** | **A little experience, the same for every ending,** and no coin. A better reward for a "good" ending would tell the player what to choose |
| Q-983 | **Is a chapter told if the hero doesn't know yet?** | **No.** What happened is kept, with its day and cause, until something in the game tells them of it. Coming back shows only what can be seen |
| Q-984 | **What if step 1 shows too few turning points?** | **Stop before building** and find out why. Two in 30 days is a first check, not proof that a slower story can't work |
| Q-985 | **May people who sit on a council, or chair one, have a settled life:** ordinary troubles, and the six lawful plans that change neither work nor home? Not rulers, officers or the watch | **Yes.** Without it Bran, Elara and all of Aurelia's written people are left out |
| Q-986 | **May a choked road leave a keeper short of coin, and may Tomas owe Bran a tab?** The first is a rule for every world, the second a debt in the Market Road | **Yes to both,** with a way for the hero to hear of the road. They give Bran a reason and a choice. Tomas paying settles the debt between them and brings the Flagon no coin. *The debt needs more than a line: a bundle can't state one yet (section 5)* |
| Q-987 | **Should an inn or shop be able to lose its customers and close?** | **Not in the first version.** It needs accounts that townspeople spend into, and a town that can lose its beds. Worth its own note if Bran's story feels too safe |
| Q-988 | **Does having been in an act of the main story, or of a side thread, keep someone from ordinary troubles and life stories for good?** | **No.** Only a quest or an act that needs them now does. Until the thread ends they have the settled life, so nothing they do changes their work or home or makes them a criminal |
| Q-989 | **Does the settled life include wishes?** | **Not in the first version.** It would be a decision of its own, and must not come along by accident |
| Q-990 | **May a story that stopped at its fifth chapter with its concern open begin again?** | **Only after something new, tied to that concern, that the hero has learned of.** Never by itself |
| Q-991 | **When a story thread is over, do its people get back wishes and World lives too?** This narrows Q-453 and Q-711 | **Yes,** unless something else keeps them out: a seat, a new quest, a mark by the author |
| Q-992 | **While their thread isn't over, may the game master or another story move its people?** The same for a followed person | **No,** and code refuses it. An act of another story may with a crossing that names the person. Their own thread, a quest under way and the author's own steps for them still may. The third review would stop the author's steps as well; that could hold up the author's plan for most of a campaign |
| Q-993 | **Must a loan from the hero cover all that is still needed to settle being short?** | **Yes.** A smaller one is a debt and leaves them short of the rest. *What it covers counts as found, so less is left to raise (section 4)* |
| Q-994 | **Does having been moved once leave someone out of ordinary life for good?** | **No, only while it lasts.** A fact's move ends with the fact, as today. A game master's move ends after seven days, in every campaign. An author's step lasts as the author wrote it |
| Q-995 | **Is somebody with a seat kept from the game master's moves before anyone follows them?** The fourth review says yes | **No, as long as such moves end (Q-994).** A move then costs them a week, as it does anybody. If they go on for good, the answer is yes |
| Q-996 | **May a wish from before go on making plans for somebody with a settled life?** | **No. It is paused,** and goes on when the settled life ends. Otherwise the ban on wishes means nothing for whoever already has one |
| Q-997 | **May a followed person's wish turn again sooner than 120 days?** | **Not in the first version.** If the 250-day run shows that ambitions are too slow, it becomes a question of its own, tried in a run that long |
| Q-998 | **Does the report on coming back mark one particular event as learned?** | **Yes,** the one it showed. The others wait for the next return, and moving away becomes something it can show |
| Q-999 | **Is a gift toward a plan part of the story, even when it doesn't cover what is needed?** | **Yes,** with its sum, tied to the trouble. It doesn't make a chapter by itself |
| Q-1000 | **Does a second move by the game master start the seven days again?** | **Yes.** It is a new decision about that person. Step 1 counts how often anyone is held longer than a month that way |
| Q-1001 | **May there be a chapter when nothing new has happened, only the same trouble still open?** | **No.** Each chapter needs something the hero has learned and no chapter has told. A quiet story waits |
| Q-1002 | **Do a paused wish's clocks go on running?** | **No.** They stop, and go on with the days they had left. Otherwise a term on the council would use up a wish nobody could act on |
| Q-1003 | **When the hero has done something for several people, whose story opens?** | **The latest one's,** with a fixed order for ties. The others keep their record, and open only on something new or with *Follow* |
| Q-1004 | **May a chapter say what the hero wanted?** | **Only which side they were on,** read from what they did. What followed is told as what followed |
| Q-1005 | **May the player stop following somebody, or change to another?** | **Yes, at any time.** The story is put aside as it stands, and *Follow* takes it up again |
| Q-1006 | **How much may the stories keep?** Nothing sets a limit yet, and a campaign can run for years | **The table in section 4** (*The continuing concern*): five stories put aside, two events the hero hasn't heard of for each thing, three deeds each for 30 people. What the hero has learned or did is never dropped before a chapter has told it. At most it is folded, and what they did stays in the fold |
| Q-1007 | **May somebody try again what they were talked out of, or gave more time for?** Today a way that has ended is crossed off for that trouble for good | **Yes, after 30 days, for everybody.** Being talked out of it once isn't a failure. If no, Bran never asks Tomas after all, and that ending goes |
| Q-1008 | **Does being short because of the road end when the road recovers, and how often may it come?** | **It ends after seven days of trade over 40,** with the recovery as its cause. A dip under 40 starts the seven days over. A plan raising the coin stops with it, and what the hero put in comes back. One keeper in a town at a time, and the same one not again for 60 days |
| Q-1009 | **May the hero choose how much coin to give, and give it when no plan is under way?** Today it goes only into a plan, and it is everything they carry, up to what is missing | **Yes to both.** A gift outside a plan stays with them and lowers what they still need. If no, a gift of part happens only when the hero's purse is short |

## 12. Out of scope

- **A mystery inside a life story.** A person can have both, side by side.
- **Stories about a group, a town or a feud.** The main story and politics have those.
- **Theories, and people who each believe something different.** Worth a note of its own later, for deep quests.
- **Changing deep quests, or written layers,** which are paused after the fixes under way (see
  [written-layers.md](written-layers.md)).
- **Stories for people in a campaign's crowd** who have no name.
