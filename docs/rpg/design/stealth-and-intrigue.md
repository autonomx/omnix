# Stealth and intrigue: you can be somebody else, stay unseen, and be judged for it

Status: **all seven steps built on branch `rpg-stealth` by 2026-12-23** (document version 70 there), and on `main` since
the same day as document version 72. What the build settled where this note left room is in section 24. **Twenty-second draft, 2026-12-22, checked against `main` at document
version 69 by reading the code. Reviews: [stealth-and-intrigue-reviews.md](stealth-and-intrigue-reviews.md);
the Claude agent was satisfied with the tenth draft. The owner then had the web side, World Forge and the world bundles
reviewed, and it was satisfied with the twenty-first. This one takes that round's four minor points. Three Claude agents then
reviewed the built branch, each its own part, and were satisfied by the third round (2026-12-23). The owner's
questions Q-901 to Q-914, Q-950 to Q-955 and Q-970 (section 22) were decided on 2026-12-22, all as recommended.**

The owner asked for it on 2026-12-22: "Stealth and intrigue: disguise, false names, eavesdropping, trials, jailbreaks
and rescue. Sneaking is only a roll today. The crime, news and ambient talk plans each leave parts of this for later,
and no plan picks them up."

**The heart of it is one question the game never asks today: who do they take you for?** Now, whoever notices the hero
recognises the hero. This plan puts a step between the two. A person can see somebody and not know who it is, or take
them for somebody else, and what they do next follows from whom they think they saw: how they talk, what they let you
do, what they tell the watch and what the town says.

Code decides who is fooled, who is unseen, what is overheard and what a court finds. The model never decides any of
it. It writes the words of people who have been told, by code, whom they think they are talking to.

It has three parts, and each is useful without the next:

1. **Being somebody else** (sections 3 to 9): a guise, a false name, and what the law and the news make of them.
2. **Not being seen** (10 to 12): hiding that lasts, following somebody, listening in.
3. **What comes after** (13 to 15): a hearing before the cells, more ways out of them, and getting other people out.

Every number is a first value for the playthrough suite to tune, unless a question says otherwise.

## 0. Why: what the engine has today

| What | Where | What it doesn't do |
|---|---|---|
| Sneaking, deceiving | `rules/checks.py` (`check`), kinds in `rules/player/growth_tree.py` | A plain `sneak` ends in one line, "You slip by unseen.", and leaves nothing behind. A plain `deceive` stores no lie |
| Noticing an act | `rules/crime/notice.py` (`NOTICE`, `notices_in`, `decide_in`) | Whoever notices knows it was the hero. There is no "somebody in a hood" |
| The law's case | `rules/crime/record.py` (`known`, `reported`, `identify`) | `reported` makes a case known **and** identified in one step. Only a discovered crime (`rules/crime/discover.py`) starts without a name |
| Being in a private place unseen | `rules/crime/trespass.py` (`VisitChanged` with `manner` open or hidden, and a `band`) | The one lasting kind of hiding, for private and restricted places only |
| Who may go in | `rules/crime/places.py` (`let_in`, `may_be_in`) | Household, member, trusted, quest. Clothes and claims don't count |
| Who knows the hero's name | `rules/dialogue/names.py` (`gives_the_name`, `HeroNameHeard`), `rules/word/reputation.py` (`recognizes`) | The hero can only give their true name. **A fault:** `_INTRODUCES` matches "my name" and "introduce", so "My name is Tam" records that the listener heard the hero's *real* name |
| Word of a deed | `rules/word/deeds.py` (`_named`) | A word names the hero or describes the hero. It can't be about somebody the hero pretended to be |
| Listening in | `rules/undertakings/finding.py` (`listen`), `rules/ambient_talk.py` | The hero stands in the open. `listen` learns facts of an undertaking only. Private talk is overheard one step weaker, and secrets are filtered out |
| Arrest, cells, escape | `rules/crime/arrest.py`, `cells.py` | From arrest straight to a sentence worked out from the fine. One try a day to escape, by lock or by sneaking. Only the hero escapes |
| Other people held | `rules/crime/others.py` (`held_now`), `rules/politics/war.py` (captives) | They wait out their days. The hero can't visit them, free them or speak for them |
| A companion left behind | `rules/combat/aftermath.py` (`come_round`) | Only where companions can die: after a flight they lie where they fell and wait. Nobody takes them. Elsewhere the party carries them off |

What earlier plans left for this one: crime-and-law.md section 23 (disguises, trials and courts, visiting the cells,
breaking others out, rescue), news-and-reputation.md section 18 (disguise and a false name), ambient-talk.md section 13
(eavesdropping, "the one way overhearing gives a secret, under its own rules") and undertakings.md ("There are no
disguises in the game; if they come, they come here").

## 1. What the player sees

The examples are not content of any bundle.

- You put on a porter's coat and pull the cap low. The status row says **"Dressed as a porter: it holds well."** The
  man at the warehouse gate looks you over and lets you by. The foreman you once worked for looks twice: "Take that
  cap off. I know you."
- You tell the innkeeper your name is Tam Reeve. She calls you Tam from then on. The town hears that Tam Reeve paid
  for the widow's roof. Your own name is worth nothing here yet, and you may one day want that to be known.
- You rob the counting house in a mask. Next day the crier asks after "a masked stranger, in a grey cloak". The watch
  walks past you. If you put the mask on again in the same street, they won't.
- You hide behind the casks and wait. Two people come in. **"You are hidden. They have not seen you."** They talk more
  freely than they would, and you hear one thing nobody would have told you.
- You are arrested for it. The reeve hears the case on the third morning. You see what stands against you: "Two people
  saw you. The silver was in your pack." You may plead, speak for yourself, call somebody who will speak for you, or
  say nothing. The finding is read out.
- Your companion didn't get away from the ambush. The bandits have them at the mill and want forty silver. You can
  pay, talk, sneak in or fight.

## 2. Principles

1. **One reading of who the hero is to a person.** `intrigue/seen_as.py` answers it, and talk, trade, the law, word and
   narration all ask it. No rule works out for itself whether a disguise holds.
2. **People test a disguise when they have a reason to**, not all day long. Walking through a market in a hood costs
   nothing and rolls nothing.
3. **The world goes by what it saw.** A report names the face that was seen. It becomes the hero's when something ties
   the two together, and the player can always see what did.
4. **Being found out costs more than never having tried.** It is a real choice, not a free coat.
5. **Without a guise, a hiding place or a hearing, the game plays as it does today.** A campaign that never uses this
   package stores nothing for it and rolls nothing.
6. **The player's true deeds stay theirs.** What the hero did counts for their conduct and for the companions who saw
   it, whatever face they wore.

## 3. Who they take you for

`seen_as(simulation, npc_id)` gives one of:

| Reading | Meaning |
|---|---|
| `self` | As today: the hero, known by name or not |
| `guise` | Somebody else: the guise worn now, or the false name this person was given (section 6) |
| `covered` | Somebody whose face they can't see |

It is read in this order:

1. A person travelling with the hero, one who watched the hero change into the look worn now, and a member of an
   undertaking that the hero takes part in: `self`. The members know whom they took in and expect them. Taking part means
   that the hero's `part` in it is `taking_part`, or `left` after they had: somebody only `invited`, or shut out, isn't
   known by it. (A captive being led out isn't travelling with the hero in this sense.)
2. This person has seen through the look worn now, or through the false name they were given (`knows`, section 5):
   `self`.
3. A look is worn: `covered` when it is only a covered face; else `guise`, by the name this person was given in that
   look, or by none.
4. No look is worn, and this person has a `taken` row from when the hero's face was bare: `guise`, by that name.
5. Otherwise `self`.

A `taken` row is only ever written for somebody whose look ended `fooled` (sections 5 and 6), so steps 3 and 4 never
hand a false name to a person who had recognised the hero.

A person who took the made-up hero for Tam and later meets the hero with a bare face meets a stranger: step 4 needs the
face to have been bare. The same person meeting the same look again meets Tam again.

The reading stores nothing and rolls nothing. The looks that change it are section 5's.

## 4. The guise

There are three ways to cover who you are:

| Way | Needs | Time | Check |
|---|---|---|---|
| **Covered**: a hood, a mask, a scarf | An item in the `head` or `cloak` slot whose row says `covers` | 1 minute | None |
| **Dressed as** a trade or a group | An item in the `body` slot whose row says whom it `passes_for` | 5 minutes | `deceive`, difficulty 10 |
| **Made up**: a changed face and hair | A disguise kit (a `tool`), one use of it | 20 minutes | `deceive`, difficulty 13 |

- Dress and make-up can be worn together: one check at 13, and the result counts one band better (at most `strong`).
- The check's band is kept as the guise's **hold**: `strong`, `success` or `cost`. A `failure` makes no guise ("It
  wouldn't fool a child") and uses up the kit's use. Trying again soon is at a disadvantage, as for any check.
- It is rolled once, when it is put on, and the player sees how well it holds in words.
- **A guise is a look and a name.** The look is what is seen: its items, or a made-up face. The name is what somebody
  was told, or nothing. Two people can know one look by two names; each keeps the one they were given (section 6).
  Whatever goes by the face goes by the look, whatever name it had: the watch's notices and stops, a person's having
  seen through it, and the ties of section 8.
- The hero can wear one look at a time. The last five are kept, with what the world thinks of each. Putting the same
  clothes or kit on again is the same look; the older ones go when nothing refers to them (section 16).
- **Changing in front of people gives it away.** Anybody awake who is present and not of the party when it is put on or
  taken off knows from then on that the two are one (`knows`), except when the hero is hidden from them (section 10).
- It ends when the hero takes it off, sleeps the night through (make-up only), is taken in for the cells or a hearing, or
  takes off the item it rests on. A fight costs a made-up face or a dress one band; below `cost` it is gone. Where a
  name is only written down, at customs or on paying a fine, the look stays on and is tied (8.1).

**What dress lets you do.** Dress that `passes_for` a group which keeps a restricted place counts at its door. Dress
that `passes_for` a trade counts the same at a shop's or a home's working rooms, where the world's row for the place
says which trades come and go (`callers`): in the hours that the place is open, or between eight and six at a home,
which has none.

`places.let_in` and `may_be_in` stay as they are. They are asked by the map and by the day's ticks, which can't have
people look at the hero. The door is asked in two places, and only one of them rolls.

**Before the journey**, `trespass.entry` asks what it asks today, in its order: first a ward that bars the way, which
no coat changes. Then, where `let_in` gives no reason, the dress worn counts there and the player hasn't said to sneak
or to go in openly, its answer is that a coat may pass, and the journey goes on. It writes nothing and rolls nothing,
so it can be asked twice for one journey, as it is. The map has no way to say how one goes in: it refuses, as it does
for any trespass, with "Say so if you mean to go in dressed as a porter", at every hour.

**On arrival**, whoever keeps the place and is awake there *then* looks (section 5), in the turn that is taken anyway.
They look **before the arrival is worked out**: in `travel._leg`, on the last road, when the hero stands at the end of it
with its minutes, meals and wear behind them, and before `arrival_changes`, the `LocationChanged` and all that follows
from being there. An arrival gives a good deal by itself: a quest that asks for the place is done and paid, a first visit
gives experience, and `met_on_the_road` brings the room's danger or whoever waits there. None of it may come to somebody
who wasn't let in, so there is nothing to take back afterwards.

Whoever has said to sneak or to go in openly isn't looked at: `_leg`, and for a cab `passage_ride._call` and `_arrived`, are
told what was said (`planned.entering`), and their way in is today's.

- There is at least one and **all** are `fooled`: the hero is in. They open the door themselves, so its lock isn't
  asked. The arrival goes on as any does, and `resolution.trespassed`, which finds the looks written, stores the visit with a
  third `manner`, `guised`, and an act of the kind `impersonation` that nobody has noticed. This is `trespass.guised`,
  beside `entered`, which isn't called.
- One of them `knows` or is `wary`: the hero is turned away. The road ends where it began, at the last place on the way
  before this one, or at the spot on the road they set out from, with the road's time gone and whoever is there at that
  minute present. The place doesn't count as visited. There is no offence. The looks are written with the turn,
  so whoever comes again the same day gets the same answer from that person, and `knows` lasts as long as the look.
- Nobody who keeps the place is awake there: a coat fools no door. The hero is back before it in the same way, and hears
  what `entry` says today, that it is locked, or "Go in anyway?". Going in after that is the trespass it is today.

**Where the turned-away hero ends** is the last place on the way that `let_in` lets them be in, or where a visit of theirs is open
already. That is nearly always the place right before. But a way can lead through a yard they may not be in either: put back
there they would stand in it with no visit open, and nobody would react, so they end before the yard. The steps back take no time of their own. If no
place on the way is one, they end where they set out.

**A turned-away journey is over.** `TravelResolution` gains `turned_away`. The last road's result then holds what the road
itself changed, the presence at the place where the hero ends and the time. It has a `LocationChanged` only when that place isn't
the one the hero is stored at, as `passage_ride._ended` does it, and never one for the place they weren't let into. `_journey` returns on it
as it does on `halted`, with that place as its destination, and `resolution.journey` returns on it as on `stopped`, so
`met_on_the_road` isn't run a second time for a place the hero has only come back to. `trespassed` then asks
`trespass.leaving` about the place where the hero ends and not the one they set out for: somebody who sneaked into a hall
and is refused at its inner office is still on their visit to the hall.

**By a hired passage.** `entry` is asked for a ride too, before anything is paid. It is asked about the place the ride goes to,
`stop_id` where one is named and else `target_id`, and so is `trespassed`:

- A **cab** (`passage_ride._call`) goes to any place in its range, so a coat may pass as on foot. The look comes at the head
  of `_arrived`, before `present_at` and `arrival_changes`. Turned away, the hero stands where the last road of the way
  begins (by the rule above), which is where they called the cab if it was only one road. After more roads than one that is a place
  they are not stored at yet, since a cab writes only its arrival: they get there as by any ride, with its `LocationChanged` and, the first
  time, the experience of a first visit and what a quest gives for being there. The fare is spent, the time is gone, and the trip
  is closed (`TripClosed`, `reason: "turned_away"`).
- A **line with stops of its own** doesn't take the hero back, so the coat isn't counted for it. That it is one is only known
  in `resolve_travel`, which finds the line by the player's words. So `passage_ride.resolve_line` asks `entry` once more, with the
  coat left out, whenever the hero is about to ride such a line: on boarding, on going on after a night or a held stop, and on
  rejoining it after a hold-up. It refuses with its question ("Go in anyway?") as today's door does. Whoever put the coat on
  during the night isn't carried into a trespass they were never asked about.

Whoever comes in later (`trespass.staying`) looks at a `guised` visit instead of noticing it. If they aren't fooled,
the act is noticed and decided on by the rules of a trespass, as `impersonation`. An impersonation that nobody saw
through isn't found out afterwards: `discover.FOUND` doesn't list it. Where a ward sees what is done
(`wards.reports`), an impersonation is known at once like every other act, and names the hero (Q-954).

Dress gives no powers of office. A hero in a guard's coat can't arrest, fine or give orders in this plan.

## 5. Looks: when somebody tests it

A person looks at the hero, once per person, look and day, when they have a reason:

- the hero talks to them or trades with them;
- a guard on duty is where a wanted hero is, or stops them (section 8), or is there when an unpaid loan is due to be
  collected (section 7);
- they keep a door the hero wants through, or come upon the hero in a private or restricted place;
- they notice an act of the hero's (`notices_in` has said so);
- they see something of their own on the hero, stolen from them (section 8);
- a quest of theirs is done as the hero arrives where they are (section 7);
- they hear the hero give a false name, or make a claim (section 6). Hearing a name is a look of its own, once per
  person and name, also when they had already looked at the clothes that day.

The chance to see through it, in hundred, by how well they know the hero and how well the guise holds:

| They know the hero... | strong | success | cost | covered only | bare face, false name |
|---|---|---|---|---|---|
| **closely**: kin, a former companion, a romance, or trust of 50 or more | 60 | 80 | 95 | 80 | 100 |
| **by name** (`recognizes`) | 25 | 45 | 65 | 25 | 100 |
| **by sight**: has a relation row with the hero, or remembers them | 10 | 25 | 45 | 10 | 100 |
| **by description**: a wanted notice or word of the hero has arrived where they are | 5 | 15 | 30 | 0 | 25 |
| **not at all** | 0 | 5 | 15 | 0 | 0 |

Then +10 for a cautious person (caution 4 or more), −10 for an incautious one (2 or less), and −10 in the dark. A 0 and
a 100 stay as they are. When a companion stands with the hero whom the looker knows closely, the hold counts one column
worse (`strong` as `success`, `success` as `cost`; `cost`, a covered face and a bare one stay). The roll is seeded by
look, name, person and day.

The outcome is one of three:

- **`fooled`**: nothing is said.
- **`knows`**: they see that it is the hero. This is what seeing through gives anybody of the first three rows.
- **`wary`**: they see that something is wrong, not who it is. This is what it gives the last two rows. A guard who is
  `wary` and has a description of a wanted hero stops them and looks at the face, which is `knows`.

A covered face claims nothing, so nobody can be made `wary` by a hood in the street. At a door, in a private place or
before a guard on duty it is simply not accepted: they ask the hero to uncover. Doing so ends the guise, and refusing
is answered as an unwelcome visitor is today.

The look comes first and what follows from it second, in the same turn: whoever `knows` gets no `taken` row, and an
older one of theirs for that look goes; a `wary` person gets none either.

Only `knows` and `wary` are stored, and `fooled` for the day. `knows` lasts as long as the look does: they aren't fooled
by the same coat twice. A look is one draw per person at the moment it matters, so a street full of people costs
nothing.

**What a person who isn't fooled does.** Somebody with trust of 25 or more keeps it to themself and says so quietly. Two
things nobody keeps to themself: that the hero killed kin of theirs, and, for an exclusive partner of the hero's, the hero
courting another (section 7).
Somebody else speaks to the hero as the hero, and a false name counts as a lie to them (section 7). A `wary` person
deals no further with the guise that day: no claim works on them, no door opens, and a guard asks them to uncover.

## 6. A false name and a claim

**A name.** The hero can say any name in talk: "Call me Tam." The turn's reading gets one more field for a talk turn,
the name the hero gives as their own. It is a proposal. Code accepts it only if those words are in the player's line,
it is at most 40 letters, and it isn't the hero's own name or that of a person of this world the listener knows. Then:

- With a look worn, the guise is that look with that name; with a bare face it is a name alone, and nothing is worn.
- **Each listener keeps the name they were given**, on their own `taken` row. Telling one person "Tam" and another
  "Jory" in the same coat makes two names of one look, and neither row changes the other.
- Somebody who knows the look, or the bare face, by one false name and then hears another knows that one of them is
  false: they are `wary` at once, without a roll, and their row goes.
- One look can have three names at most, and so can the bare face in one settlement. A fourth isn't taken: "You have
  gone by enough names in this coat."
- "I introduce myself" with a look on gives the name last used with it. If it has none yet, the hero is asked for one.
- `gives_the_name` no longer takes "my name" alone for the hero's true name: a line that names somebody else is that
  person's name, whether or not the model read it so. This mends the fault in section 0 and is worth building first.

Everybody present and awake who hears it looks (section 5, its last column when the face is bare), and only those who
are `fooled` take the hero for that person from then on (`taken`). Whoever knows the hero by name or by sight knows at
once that it is false: a bare face hides nothing. The hero rolls nothing. A name costs nothing to say, and a stranger
has no reason to doubt it.

**A claim** says what the hero is: "I'm the new clerk." It is worth something, so it is tested. It is a `deceive` check
as today, aimed at one person, with a purpose that code has a rule for:

| Claim | What it gives when it works | Difficulty |
|---|---|---|
| "I belong here" | The door of this place, this visit, by the step of section 4 | 16; 10 in dress that `passes_for` the group or trade |
| "I come from ..." (somebody they answer to, whom the hero names) | One `when_trusted` fact about their work as though trusted, or one thing carried out for that person by them that code already allows them to do for the hero | 16 |
| "It wasn't me, it was..." | Section 8: a report not made that day | 19 |

A claim that fails makes the person `wary`. A claim without a use code knows is only talk, answered as any talk is.

A false name and a claim live on the guise. A person who later learns the truth keeps one memory of it ("gave me a
false name"), and the guise is tied (section 8) where a law cares.

## 7. What it changes to be taken for somebody else

For a person whose reading isn't `self`:

| What | Read as |
|---|---|
| Trust | The guise's own, kept on this person's `taken` row, −20 to 20, from 0 |
| Standing with their group | A stranger's; or, in dress that `passes_for` that group, `respected` |
| The hero's name and fame | The guise's name, and what word has reached them of the guise (section 9) |
| Memories of the hero | None but of the guise |
| Prices, what they sell, what they tell | By the trust and standing above |

**What can be done as somebody else is a list, and everything else needs the hero's own name.** More than a dozen
packages read the hero's trust with a person, many of them through a small function of their own (family, politics,
credit, brokers, party, undertakings), and several of what they grant are ties to the hero that nothing could later put
on Tam. So the rule is a gate, and not a hunt for readers. A mechanic that deals with a fooled person goes on only as
this table says:

| Mechanic | Whom it deals with | As somebody else |
|---|---|---|
| `look`, `talk`, `check` | The target | Yes. But no check on an ask to join, or on a way of a quest by which they join (`party`, below) |
| `trade`, `give` | The seller, buyer or receiver | Yes, for coin. No credit, and no paying (`pay_ask`) what somebody asks for joining |
| `use_item`, `ability` | The one it is used on | Yes |
| `quest` | Who gives it or takes it back | An ordinary one. Not a main story's or a deep quest's, which are for the hero and aren't offered to Tam |
| `steal`, `fight`, `spare`, `law` | The victim, the foe, the guard | Yes: what they do to a person needs nobody's name |
| `stealth` | Who is hidden from, followed, listened to or freed | Yes, all of it |
| `undertaking` | Whoever is spoken to, stopped or robbed | Listening, warning, betraying and threatening; and stopping them in the act (`stop`), which is done to a person and needs nobody's name. Not joining, advising, asking others in, talking them out of it or seeing to their need, nor a gift or a loan towards their trouble. What only a member does (`help`, `spoil`, `leave`, `answer`, `act`, `take_share`, and `take_bag`, which today's rule gives only to who took part) is done among people who know the hero in any coat (section 3) |
| `broker` | The broker's person here | Asking and paying for word. Not joining, and no job that needs a member. A job open to anybody is taken as a stranger's, also when the hero is a member (section 16) |
| `word` | The place, by talk or by its crier | Carrying word, a tale, a denial and a boast of what the guise did, all under the guise's name. Claiming a deed of the hero's is allowed, and ties the two (section 9) |
| `wayside`, `ride` | Who is met on the road; who lets or minds the ride | Yes, for coin |
| `party`, `romance`, `kin`, `lend`, `own`, `politics`, `rite`, `growth_service`, `learn_power` | The person asked, the lender, the owner who sells or lets, the office's holder, the priest, the teacher | No |
| `burn` | Whose building it is | Yes: it is done to a building, and the act carries the look (section 8) |
| `build` | Whoever answers for the settlement's plots, where it is a person | No plot, no order and no gift of a public work. A council house sells in the hero's own name, and work and coin given to a building deal with nobody |
| `treat` | The healer who is asked | Yes, for coin. During an outbreak at a stranger's price, whatever the hero's creed or friends |
| `settle` | Whoever a deep quest's ending is told to, or offers coin to leave a question alone | No. Letting a question lie, and looking into one, deals with nobody and isn't asked |
| `order` | A companion | Not asked: whoever travels with the hero always sees the hero (section 3) |
| `wait`, `clarify`, `travel`, `drop`, `take`, `rest`, `practice`, `status`, `equip`, `unequip`, `let_go`, `hotbar`, `grow`, `rewind`, `act`, `note_preference`, `explore`, `settings`, `provision`, `story_arc`, `craft`, `work`, `life_story` | Nobody | Not asked. What it costs or records is the hero's |

**Whom it deals with is found by the mechanic's own rule, not from the plan's target.** Many plans name no person: a
priest is `rite:...`, a broker `broker:...`, an office `politics:...`, and a service and a lesson carry no target
at all. So the gate isn't one test in the planner. The person is found by the function that the mechanic uses to choose
them today, and the gate is asked as soon as they are found, before anything is rolled or paid:

| Mechanic | Found by (`rules/` unless it says otherwise) |
|---|---|
| `talk` | `session/turn/dialogue.speaker_for`: the one named, else the one in focus, else the only one here |
| `look`, `use_item`, `ability`, `order`, `party`, `romance` | The plan's target. A power that reads somebody asks `powers/finding.someone_here` |
| `check` | `checks._target`, when it is a person |
| `trade` | `economy/trade.sellers_here` with the seller named, else any here (`buy`, `sell`); the ask's own person (`pay_ask`) |
| `give` | `interactions/items.give_item`: the one named, else the only one present |
| `quest` | The quest's own giver (`player/requests.accept_quest`, `manage_quest`). Tidying the log deals with nobody |
| `steal` | `crime/steal.steal`: the pocket's owner; for a stall, whoever minds it (`_attended`) |
| `fight`, `spare` | `combat/fighters.person_here`; `combat/yielded` |
| `law` | The guards of `crime/dealings._arrest_law`, or whoever is at the desk |
| `stealth` | The person named; for hiding nobody, since everybody present is looked at one by one (section 10) |
| `undertaking` | `undertakings/moves._member_here`; `undertakings/giving.move` for a gift or a loan towards a trouble |
| `broker` | `brokers/world.keeper_here`. One who works by message answers from anywhere, and is one person too |
| `wayside` | The people of the encounter (`wayside.encounter_of`): the side that is dealt with |
| `ride` | `ride_acts.repairer_in`, for a repair. Parking and taking deal with nobody |
| `lend` | `economy/credit.lenders_here`: the one named, or the only one; with several the hero is asked whom, as today. The borrower, when the hero lends |
| `own` | `economy/property._lodging_here` and `_seller_here`. A house or stall that the town itself sells deals with nobody and isn't asked: the deed is in the hero's own name, whatever they wear |
| `work` | Nobody. `economy/livelihood.openings` lists the settlement's makers and its treasury, and neither is a person: a day's work is paid to whoever does it |
| `growth_service` | `player/services.provider_here` |
| `learn_power` | `powers/learning.teacher_here` |
| `rite` | `belief/acts.officiant_here`. A prayer or an offering at a shrine finds nobody and isn't asked |
| `politics` | `politics/acts.holders_here`: the holder of the office |
| `burn` | `crime/arson.burn`: the building's owner or keeper |
| `build` | `places/plots.asked_of`: an office's holder, else anybody of the settlement. At a council house nobody |
| `treat` | `health/treat.may_ask` |
| `settle` | `quest/settling.settle`: those the ending needs here, or whose regard it needs. `quest/minding.offers`: whoever offers |
| `kin` | The person that `family/acts.act` is given. A funeral has a rule of its own (below) |
| `word` | Nobody. `word/tales.act` tells the *place*, and the crier has no person's id. What the guise changes there is under whose name it goes (section 9) |

**Several who could do it.** `_providers_here`, `provider_here`, `teacher_here`, `officiant_here`, `keeper_here` and
`holders_here` choose one of several by an order of their own (the nearest price, the first id). Each keeps that order and gets one key in front of it: those who aren't fooled come before those who are. So
a guise never hides a service that an old acquaintance here would give, and only when everybody who could is fooled does
the gate answer. When the hero *names* somebody, that one is asked and no other.

The player is told why it stopped, and that saying who they are is a way: "She'd do that for somebody she knew. She only
knows Tam." The table is a row per mechanic in code. One test asserts that every `PipelineMechanic` has a row, `stealth`
included, and another that every row with a person has an entry in the table of finders, so a mechanic added later has to
answer both questions.

**The gate holds as well for what a turn leads to.** After the mechanics the turn runs its consequence steps
(`turn_consequences` in `session/turn/consequences.py`), and some of them begin something between a person and the hero without anybody
having asked for it that turn. For somebody who is fooled they don't. For one who has seen through the look and hasn't shown it, `guise.shown`
comes first, since what they then say or do tells it anyway. The steps that ask:

| Step | With somebody who is fooled |
|---|---|
| `undertakings/moves.told` (a member who trusts the hero asks them in) | They ask nobody in. A later talk with the hero may |
| `undertakings/confiding.confided` (somebody tells the hero their own trouble, life stories) | They tell nobody. It waits for a talk with the hero |
| `party/join.recruits_met` (an ask to join that is met) | The ask stays open. Nothing done as somebody else meets it: `ask_consequences`, which runs later and would mark the same ask met by the gift, leaves it out too. The gift stays a gift, so the two that ask by themselves whether something was given for an ask (`asks.brought_for_an_ask` and `conduct/counting.asked_for`) don't count it as asked for. Paying it or arguing for it is refused by the gate, before a coin or a roll (`trade` and `check`, above) |
| `quest_progress`, for a way that `joins` somebody (`party/join.join_consequences` acts on it) | While they are here and fooled, `quest_progress` doesn't take that way, and neither does the plan of their own line (`DialoguePlan.way`). The way itself stays in `open_ways`: an ask that belongs to it and is met already would be closed as `moot` if it went. When the hero deals with them in that turn and the way would have been taken, the player is told: "She'd come with somebody she knew. She only knows Tam." |
| `quest_progress` and whatever else ends a quest: its giver's thanks or displeasure | By the rule for a quest's end below, which also holds when the giver is far away |
| `story_turn` | An act of the main story and a deep or a director's quest stay held while their giver is fooled. An ordinary quest is offered to Tam |
| `quest/minding.minding`: whoever minds a deep quest's question comes to the hero with an offer or a threat | They let it wait. What a person was asked by a guise is no asking of the hero's either, so nobody hears of it and minds |
| `brokers/visits`: a promotion | It waits while every keeper here is fooled. The step asks again on each visit, so it comes later by itself. One who works by message sees nobody and isn't asked |
| `economy/crime.law_turn`: an unpaid loan taken in coin and goods ("The watch knows you here") | While a look is worn it waits, unless a guard on duty here takes the hero for the hero or the look is tied with that law. The guards on duty *now* look for this, as at a stop (section 8): it is a look of its own and not the turn's reading, since the tick may have changed the watch. Collecting takes down the name, so it ties the look, and that law's cases with it are named `tied` (8.2). Where no law holds there is no guard, and a masked debtor pays only when they come bare-faced. A false name on a bare face changes nothing |
| `brokers/outcomes`: the hero expelled for good for killing one of the broker's group | With a look worn as the action left it, not before the group knows that it was the hero. That is when the killing is identified (`OffenceIdentified` for a case that is a killing then counts as `killed` and not only as `wronged`), or by what one of the group's people remembers: a `SAW_KILLING` of that look whose victim is one of the group, once whoever has it openly takes the hero for the hero or the look is tied where they live. A `SAW_KILLING` without a mark counts at once: whoever has it, a companion of the hero's among them, knew the hero and let it show. The memory is written with a law or without one, while an act is stored only under a law (`crime/acts.killing`), so this holds on any ground, for as long as they remember. It is asked in the turn of the killing, and in one in which a look is tied, found out or shown. A bare face is judged as today, seen or not |
| `crime_consequences`, `witnessed`, `undertakings_warned`, `romance_consequences`, `family_consequences`, `word_deeds`, `conversations` | By their own rules below and in sections 8 and 9 |

`pressure_offers`, `haul_offers` and `shortage_offers` offer ordinary quests and go on; an offer made by somebody who is
here gets the `look` (section 16), and one that comes by word doesn't. A companion's own story (`party/stories`) doesn't either, since they always see the hero. A test lists every step of `turn_consequences` with
one of three answers, so a new step has to choose:

- *asks whom they take the hero for*: the steps in the table;
- *moves something with people who see the hero, and leaves it to `as_seen`* (below): `settle_wayside` (strangers helped), `let_go`, `belief_judging`,
  `taboos_broken`, and `ask_consequences` for every ask but one to join;
- *has nobody to ask*: interest and notices, rent, facts, arcs, conduct, who gets out of a fallen building, and what concerns only the hero's own companions.

A way of a quest that rests on the hero being *sent* by somebody doesn't hold for Tam either: whoever was announced was the hero
(section 18).

**Trust as they see it.** `disposition.trust_met(simulation, npc_id)` gives the trust of whoever this person takes the
hero for. It is read where the table says yes, and nowhere else:

| Reader | For |
|---|---|
| `dialogue/disposition.py`: the score, and a `when_trusted` fact | What they share |
| `dialogue/plan.py`: `_trust`, and by it `stance_toward_hero` and `build_plan` | How they speak. The People tab's card and the person's lore entry keep the hero's own |
| `checks.py`: the target's trust | Persuading, deceiving, frightening |
| `economy/trade.py`: the two trusted prices | Buying and selling |
| `interactions/items.py`: a gift | What it is worth to them |
| `crime/notice.py`: `_regard` | What a witness does |
| `undertakings/moves.py`: `warn` alone | Whether they believe the warning |
| `aspirations/turns.py`: `word`, which reads `members.bond` today | Whether they let the hero talk them into or out of what they want |
| `aspirations/view.py`: `tells`, which reads `members.bond` today | Whether they tell what they want from life |

`trust_of`, `members.bond` and every other reader keep the hero's own trust. Some of them are named here because they
stand close to this plan: the other moves of an undertaking and a broker's membership (stopped by the gate); a quest's
own condition on trust, which asks what the hero has earned; whoever can be called at a hearing, the turnkey, and help
from outside (sections 13 and 14), since the cells end the guise. That matters for the day's ticks too: what somebody
far away feels about the hero doesn't change because the hero has a hood on.

`stance_toward_hero` and the disposition's score also add the standing of the person's group. For a fooled person that is
the second row of the first table above. A test lists every function in `rules/` that reads a person's trust in the hero
as "as they see it" or "the hero's own", so a new reader has to choose.

**What the hero may see of it.** Two views show what a person thinks of the hero and remembers: the People tab's card
(`player_view._remembers` and the stance beside it) and the person's lore entry (`narration/lore_links._with_you`, its `regard` and
`remembers`). Both ask one function, `disposition.shown_to_hero(simulation, npc_id)`: the stance by the hero's own trust and
standing, without `held`, and the memories without a mark. So neither can say what the other keeps back. A test looks for any
other caller of `stance_toward_hero` or `memories_of` whose answer goes to the browser.

**Trust as it moves.** A `RegardChanged` made by the turn's own action, for somebody who hasn't shown the hero that
they know them, says so: it gains `guise` (the look, and the name this person was given), and `held` where they have seen
through it. The change stays what it is, since `witnessed`, `noticing` and the fight read its `reason` later in the same turn;
the reducer does something else with it:

- with `guise` alone the move goes to the trust on their `taken` row, and makes that row, without a name, if there is none. If their
  row is of another look or name than the change, which only a quest's end can bring about (below), the trust isn't kept and only the
  memory is written: whoever they met since doesn't get Tam's thanks;
- with `held` it goes to `held`, a number of its own for this person (section 16). It is the hero's trust, only not shown
  yet: `trust_of` and `trust_met` count it in, and the card and the list of relationships don't. In the first turn in which they
  deal with the hero *as* the hero, in that look or without it, it is written out as an ordinary `RegardChanged` (below).

One function does it, `guise.as_seen(simulation, changes)`. The turn calls it on what the mechanics made, before the first
`reduce`, and on what each consequence step makes, before that is reduced (`session/turn/run.py`), with the looks of the same
list counted. So none of the writers changes. It isn't called on the ticks. A reason that isn't about what this person has just seen
stays the hero's: a loan's, a companion's judgement, what kin heard or feel for each other. The end of a quest is a third kind, with the
rule after this. A test lists every reason of `RegardChanged` as one of the three. That list alone decides, and not whether the person is still there: when the consequence steps
run, the world's tick has moved people already, and whoever saw the theft may be at home by then. For the same reason whom each
person took the hero for is asked **once a turn**, of the campaign as the action left it: the turn keeps that reading beside
`witnessed_by` (`session/turn/run.py`), before the tick, and hands it to `as_seen` in every step. Only a person who shows the
hero in a later step that they know them (`guise.shown`, below) is changed in it. Another test lists who reads the change: those that would
set something going between this person and the hero (`family/outcomes.in_laws`, `family/scenes`) pass over one with a `guise`.
Kin news and romance do more, and have their own rules below.

**A quest's end.** Most quests end far from whoever gave them, and what the hero wears there says nothing about whom that person thinks of.
The quest's row keeps the `look` and the name under which the hero took it from its giver, or, taken while they were elsewhere, those
under which it was offered (section 16). So:

- A quest that is **done** while its giver is with the hero: whom they take the hero for at that moment, as everywhere. "With the hero"
  is asked of the moment the action left, and not of the one after the tick, which may have sent them home with the parcel in their hand. For a
  quest of steps that is the turn's own reading. A quest of places ends inside the arrival (`quest/arrival.py`), before the first `reduce`:
  there it is the people at the place arrived at, and its giver looks at the hero first (section 5).
- A quest that is done while they are elsewhere: whoever they gave it to. `seen_as` is asked with the row's look and name in place of
  what is worn now: the hero, if it was given to the hero or if they have found that look out since; else that guise. The row alone
  says which guise; their `taken` row, which may be another's by now, isn't asked.
- A quest that is **given up, fails or is withdrawn**: whoever they gave it to, also when they are present. Nobody else could fail it, and
  putting on a hood first saves nothing.

Where the row's look decides, `held` goes by that look too: only if they have found *it* out and haven't shown it. What comes of a quest
that was given to the hero moves openly, on the card and in the line, whatever the hero wears now and whether or not they see through it. Otherwise a card
that stands still would say that they do.

It holds for all that comes of the end: the regard (`completed:`, `failed:`, `abandoned:`, `withdrawn:`), the memory of it (`QUEST_DONE`), and the
news to the giver's kin. A promise that the end settles keeps the mark it was made with. What the quest pays and does in the
world is the hero's in any case (Q-912).

**Showing it.** `guise.shown(simulation, npc_id)` makes what belongs to that moment, in one place: `told` on their look, the open
`found_out` memory, and one `RegardChanged` with the reason `seen_through`, whose size is `held` as it stands (the loss for
finding out is in it). The reducer clears the person's `held` on that reason and on no other. The reason is the hero's own, has no
`guise`, and sets nothing else going: no memory, no news to kin, no affection.

**What they remember.** The same function marks each `MemoryNoted` of such a person: `guise` as above, and `knew` where they have
seen through. This holds for every kind: a theft seen, an attack, a killing, a threat, a gift, a promise.

- The text says whom they saw: "I saw a masked stranger steal a ring", "Tam gave me a knife". The engine's own texts all say
  "the hero", and the function puts the look or the name there; a text the line writer proposed has the name already. For
  one who `knew` it is "the hero, in a mask". The text is cut to `MAX_TEXT` again after that, since `witnessed` cuts it before and a
  longer one is refused. A memory whose subject is `hero` gets the look as its subject. Others keep theirs, as "I saw a masked
  stranger attack Ana" does. So the reducer's rule for replacing (`_note_memory`: the same kind, subject and event) gets the
  mark's look as a fourth part, and what a mask did never takes the place of what the hero did, or the other way round.
- `memories_of(simulation, npc_id)` gives, as it is called today, only what this person knows to be the hero's: a memory without the
  mark, one with `knew`, and one of a look they have found out. So the conditions that look for an event (`party/join`,
  `party/deeds`, `party/romance`) don't take Tam's gift for the hero's, and "remembers them" in section 5 means the hero. Two
  ask for all of them: the writer of this person's line, who gets that guise's when they take the hero for Tam, and everything
  they know to be the hero's when they don't; and the settling of a promise when its quest ends.
- `rules/ambient_talk.py` reads the stored rows itself, in two places. `tellable_memories` leaves out rows with `knew`, since they
  keep it to themself, and `deed_words`, which writes "the hero won a fight" of its own, puts the look or the name there.
  `_foe` asks whether whoever they take the hero for *now* has attacked them; for one who `knew`, that is the hero.
- A memory with the mark is never on the card or in the lore entry and never in the report, whether they knew or not.
- When they find the hero out they get one more, `found_out`, whose subject is the look: "The masked stranger was the hero".
  When that is open it has no mark and is on the card for good. When they keep it to themself it has the mark and `knew`, and the
  open one is written when they show it.

**Kin who hear of it.** News of a killing, an attack or a quest done goes to the family (`family/news.py`), and today it always
names the hero when anybody saw it. It lands as regard, as angry grief and as a sworn feud with a price on the hero, so a mask would
be worth nothing against a dead man's brother. The record says whom they were told of:

- *Who tells.* Of a killing, an onlooker who saw the hero do it and doesn't keep it to themself. Of an attack, its victim, and of a quest,
  its giver, each as they took the hero (for a quest, by the rule for its end). If such a teller *openly* takes the hero for the hero, the record is `blamed`, as today. Otherwise, where
  somebody saw it, it has `guise`, the look and the name, and isn't `blamed`. So a victim or a giver who has seen through the look and
  says nothing tells their kin of the look, as a rescued captive does (section 15). If they told them of the hero, the brother's card
  would say what they keep to themself. A false name on a bare face changes nothing for a killing
  or an attack, as with the law (section 8): the face was seen. For a quest it does: Tam did it. A hearer who saw the
  killing themself goes by their own eyes.
- *Two on one day.* A record's id is made of the event, the people and the day (`rules/family/news.py`), so a masked attack
  and an open one on the same day would share it. The id mustn't name the look, since ids go to the browser. A second piece
  of news of the same event, people and day but another look gets `:2` at the end of its id, a third `:3`; one with the
  same look is the same news, as today.
- *Nobody saw it.* The record isn't `blamed` today either, but the memory still says "I heard the hero killed Ana", since
  `heard_memories` chooses its words by the event alone. It becomes "somebody killed Ana". This is a fault of today's and is
  mended with step 2, or before.
- *How it lands with `guise`.* The kin grieve, and are angry with that look: `state_of_mind` says "grieving, angry" only while they take
  the hero for it. There is no regard, no feud and no price, and nothing in the line of the turn. When the hero is with them they get
  the memory "I heard a masked stranger killed Ana" or "I heard Tam did Ana a good turn", with the mark. For how the death changes
  them (`character/events`) it is a death, and not one by the hero's hand.
- *When it turns out to be the hero.* The look is the hero's for this person once the law or the settlement where they live has it in
  `tied`, or once they have found the hero out themself; for a killing also while they still keep that quiet. News that lands after that lands as
  the hero's. For news of a killing or an attack that has landed, the day rule (`family_day`) asks on each day for a year of the calendar
  (`year_days`, as long as a feud lasts), and the first time it holds writes `KinNewsNamed`: the record is `blamed`, and the
  regard, the feud's roll and the price follow as if the news had come that day, once. The grief isn't begun again, but
  `KinNewsNamed` clears its `at`: what is left of the angry days turns on the hero. The next time the hero is with them
  they remember "I heard it was the hero who killed Ana". A quest done as Tam is never named so: good done as Tam isn't moved
  to the hero (Q-912).
- *Kin who know and kept quiet* show it when a killing lands on them as the hero's (`guise.shown`, before the regard).

**Love.** The romance step (`party/romance.romance_consequences`) reads what was said and done, and not only regard, so a mark on the regard isn't enough.
It gets the turn's reading and leaves out everybody who hasn't shown that they know the hero:

- Whoever is flirted with or given something by "Tam" gains no affection for the hero and reaches no stage, and no line says that they have grown fond of
  them. There is no affection for a guise (section 21). For one who knows and keeps quiet nothing is kept back for later either.
- An exclusive partner who is fooled and sees the masked stranger court somebody sees nothing that is theirs to mind: no
  memory, no loss. It isn't made up for when they find out later; finding out has its own price (below).
- An exclusive partner who knows doesn't keep this to themself: `guise.shown` first, and then the jealousy as today.

**A grudge.** Being stopped, threatened or, by one of their own, robbed of the loot by the hero leaves a trouble in somebody's life whose subject is
the hero (`troubles.grudge`, a `TroubleBegan` with `about: "hero"`), and out of it can come a revenge.

- Whoever was fooled gets no such trouble, then or later: they don't know whom to be angry with, and being found out has its own
  price (below). It costs the masked hero nothing else, and that is what a mask is for.
- One who takes the hero for the hero, or has seen through the look, gets it as today. The change is never sent to the browser
  and the turn's line is the same for everybody, so nothing tells which of them it was.
- `spoil` and `take_bag` are done by a member alone, so the other members know who it was (section 3).
- When somebody who knew and hadn't shown it begins a `revenge`, its sign ("Word reaches you that Mara has been asking about
  you") says that they know. So that is a moment of showing it: `guise.shown` comes first.

**A funeral** is attended with one's own face and under one's own name. With a look worn, or where one of the dead's kin here
takes the bare face for somebody else, `attend` is refused, costs no time and says why: "They only know Tam." So what the
kin remember of who came (`funerals.remembered`) is always about the hero.

**What the player is told of it** is the same for both: "Mara thinks less of the masked stranger", "Mara thinks more of Tam". It is
said of everybody present who hasn't shown that they know the hero, fooled or not. So who saw an act is no secret, today or
in a mask. Whom they took the hero for is one, and what they mean to do about it.

An ordinary quest may be taken as Tam and is finished as Tam or as oneself; the reward goes to whoever hands it in, and
the trust goes to the one they think did it ("A quest's end", above).

A quest step may ask for a guise: one new condition kind, `guise` (talk to this person while taken for this group or
trade).

**Being found out.** When a person learns that somebody they dealt with was the hero, by a look, by hearing the true name
tied to it, or because the hero says so:

- the guise's trust with them is gone (it is never moved to the hero, not even for a quest done well as Tam, Q-912), and
  the hero's own trust with them falls by 15 (by 5 if the hero tells them first, unasked), as `held` while they don't show it;
- somebody the guise helped more than it hurt (guise trust of 10 or more) loses only 5, or nothing if told;
- it goes into their memory, once (`found_out`, above).

**Honesty.** A claim that wins something counts as a lie for the conduct scales, as a `deceive` check does today. A false
name by itself does not (Q-905).

## 8. The law goes by the face it saw

An act done with a look on stores which (`ActCommitted.guise`). Everybody who noticed it looks (section 5), and each
stored decision says whom they saw (`saw`): the hero or the guise. A false name on a bare face changes nothing here: the
face was seen, and the law works as today.

| Who reports | The case |
|---|---|
| Somebody who saw the hero, among all who report by now | Known, and tied by the witness (below) |
| Only people who saw the guise | Known, with the guise on it. Not identified: no fine on the hero, no standing lost, no bounty |
| Nobody | As today: discovered later without a name, or never |

Undisguised, everything stays as it is now, a stranger's report included (Q-902).

**One guard on one function.** `record.identify` writes nothing for a case that has a guise, on its own row or on its
act's, unless `guise.tie` calls it. Both are asked, since a case can have one that its act has not: a threat, `resisting`
and `bribery` have no act, and a theft done bare-faced can become known through a masked stranger with the ring (below).
So a caller that nobody thought of leaves the case with the guise on it instead of naming the hero.

One more may name such a case: a witness who saw the hero's **bare face** do it, where the act has no guise and only the
case has. That names this one case. The look isn't tied by it, since this witness never saw the look.

Everybody who calls `reported` or `identify` today, and what they do when there is a guise ("ties at once" is section 8.2's):

| Caller | With a guise |
|---|---|
| `steal.react`, `tick.due_reports`, `trespass.staying` and `still_there`, `acts.killing` | By the rows of **all** who report in this turn or tick, not only the first. One of them saw the hero: the later step ties it, by `witness`. None did: known, with the guise. An arrest on the spot opens in both cases |
| `arrest.resisted`; `bribe`, when it is refused | The new offence is known, with the look of the fight's row on it (below) |
| `dialogue/threats` (`called_watch`) | By the look of the person threatened. This case has no stored act, so it carries the guise itself. After a finishing the watch is called where the killing is known *or* identified (`_law_called` asks only for `OffenceIdentified` today) |
| `politics/government` (a gate opened to a siege) | Known, with the guise: no single witness is kept there. Without a guise it is named by `named` (8.2). It passes `how="seen"` today, which `OffenceIdentified` doesn't allow, so where a law holds the turn fails; that is mended with this step, or before |
| `politics/resistance` (seen at an ambush of a garrison) | As an opened gate: known, with the guise, or named by `named` without one |
| `politics/acts` (a bribe refused by an office) | Can't come up: section 7's gate stops whoever is fooled, and whoever isn't saw the hero |
| `economy/crime` (customs) | The post takes down a name: ties at once, by `caught`, with the `assessed` and `paid` that `_caught` has worked out for its own case |
| `powers/trail`, `powers/wards` | Ties at once, by `named`: a trail and a ward know whose working it was, and no coat changes that (Q-954) |
| `dealings._confess` | Ties at once, by `confessed`: once for each look among what is confessed, before the arrest is opened on what that leaves |
| `goods.recognized`, which an owner and an honest dealer (`refused_by_seller`) both come to | On the bare face, or by an owner or a dealer who sees through the look worn now: ties at once, by `recognized`. By an owner or a dealer who is fooled: the case becomes known, with the look worn now if it had none, and nobody is tied. They see their ring on a masked stranger. It is said on the turn in which they look, so once a day |
| `cells.escape` | Never has a guise: the cells end it |
| `court.missed`, `perjury.offence` | A hearing missed, and a lie to a court: always the hero's own, since a hearing knows them |

A test lists the callers of both functions, so a new one has to have a row.

**Looking for the guise.** An open case with a guise is a notice for that look, with the names its witnesses knew, and
it arrives in other places as a named one does (`notice_days`). While the hero wears that look where the notice has
arrived, under whatever name, the watch stops them (`reach.stop_due` reads one more thing). The board and the crier say
whom they look for. A look is looked for during 28 days from the day its case became known, and `tick._act_live` keeps
the act for that time (Q-953). After it the case is still open and can still be tied while its act is kept for another
reason, as when the stolen goods are about; then it goes cold as an unnamed one does today (Q-901). A case that has a
guise and no act (a threat, `resisting`, `bribery`) has nothing to go cold with, so the weekly compaction closes it as
`cold` once its 28 days are over. There is no bounty on a guise: a bounty is put on a name the law has.

**A wanted hero in disguise.** Before a stop, each guard on duty looks. If all are `fooled` there is no stop, and no
`StopMade` is stored. Hunters (`hunters.due`) meet the hero half as often. This is the main use of a guise for a hero
with a price on them, and the main risk: a guard who `knows` stops them, and the guise is tied.

### 8.1 Arrested in a guise

An arrest today adds up the open *identified* offences (`arrest.due_after`) and doesn't open at 0. So a mask that is
stopped for its own crimes would walk on. The arrest of a look therefore reads **what the law has against a stranger in
this look**: `guise.as_stranger(simulation, law_id, look, pending)` lays three things over the campaign without
committing them, as `dealings._confess` does with its own (`record.applied`):

1. `pending`, what the same resolution has already done, so a threat made in front of a guard, or the `resisting` of the
   fight just lost, is in it;
2. the tie's changes, so the look's cases have their fines;
3. of that law's open cases only the look's, and the standing of somebody it has never met. What the law has against
   the hero stays out of it, since nobody there knows who this is (Q-955).

Every function of an arrest gets that reading in place of the campaign: `open_arrest` with its sum and its `hostile`,
`can_pay`, `talkable`, `talked_down`, `bribe.offence_to_drop`, `resisted`, and the cards of the fight
(`session/turn/fight_cards.py`). It is handed on with a `pending` that no longer holds this law's changes, so nothing is
counted twice. So the sum is of the look's own offences, a bribe drops one of those, and a killing behind the mask makes
the watch hostile, while a hero wanted for a killing who is stopped in a mask for a purse is asked for the purse. The
fight's row keeps `guise: <look>` beside its `law`.

The endings that take down a name (`paid`, `cells.jail`, a defeat in `aftermath.taken_in`) work on the campaign itself
with `pending` and the tie laid over it: `guise.as_tied(simulation, law_id, look, pending)`. There the hero's own open
cases of that law stand beside the look's. The cards of paying and of going quietly say so before it is chosen: "They
will write down who you are."

Who the masked person is comes out only by how it ends:

| It ends with | Tied | Then |
|---|---|---|
| A guard who `knows` the hero, or saw the hero do it | At once, as the arrest opens | Everything as today |
| Paying | Yes, `tied`, before a coin is taken | Their name is taken down. Nothing else is owed to that law: `paid`, whole or in part. Something is: `paid` takes that too as far as the purse goes, and the arrest stands at the rest, as after a part payment today. The name makes the watch hostile (a killing, a hated standing): no coin is taken, the terms are gone, and going quietly, breaking away and fighting are left |
| Going quietly, or beaten | Yes, `tied` | The cells, or a hearing (section 13), for all that law has against the hero. The guise ends there |
| A bribe that is taken | No | That case is dropped and stays unnamed. If nothing else is owed they let the hero go |
| A bribe that is refused | No | `bribery` is known, with the guise. The arrest stands |
| Talked down | No | Half the fine is let off on the look's cases, kept there as `warned` (below), and the arrest stands at the half |
| Breaking away, or beating the watch | No | `resisting` is known, with the guise (Q-950) |

The tie's changes are written first and the ending's after them, on the campaign as the tie leaves it. Stolen things go
back to their owners with the tie and not when the arrest opens, so whoever breaks away still has them; the sum already
leaves out what they would settle.

**A warning outlasts the tie.** A case that isn't identified has no fine yet, and `law_book.offence_identified` later
cuts what was remitted on it to the part above the base, which is right for goods that were given back and would undo a
warning. So `fine_remitted` with `why: warning` on such a case writes `warned`, a number of its own on the case, and it
**stays one** when the case is identified. `law_book.fine_outstanding` takes it off beside `remitted` and `paid`, and the
room for goods that come back (`assessed` less base less `remitted`) doesn't count it. If it were added to `remitted` at the tie, the
goods returned right after would find that much less room, and the warning would be lost again: with a base of 5, goods worth
10 in the pack and 2 let off, 5 would be owed and not 3. Whoever was let off half in the mask owes half when the mask
comes off.

**A look that is already tied** has no secret left. Where `guises.tied` has the law:

- whatever becomes known there with that look is tied, by its own way, with its fine and its standing: at once by those
  who tie at once, and what is reported at the step of 8.2;
- those on duty for that law know the coat: they aren't fooled by it, and stop the hero in it as the hero;
- `GuiseTied` clears the `guise` of an arrest by that law that is under way. So after a part payment the rest of it is an
  ordinary arrest, and breaking away then is `resisting` by the hero, by name.

Another law and another settlement's people still see only the coat. A settlement in `tied` counts what is told there of
the look as the hero's from then on (section 9).

### 8.2 Tying the two together

A guise becomes the hero's in a law's eyes when:

- the hero is arrested in it and it ends as the table above says, or is arrested after giving a false name: the hero's
  own name is read out, and whoever is there and was fooled finds them out (section 7);
- somebody who saw through it, or who saw the hero change, reports an act done in it, or a ward or a trail names them;
- stolen goods from such an act are recognised in the hero's hands (`goods.recognized`);
- the hero confesses, or claims the deed publicly (`word:claim`);
- the watch collects an unpaid loan from them in it (section 7), which takes down their name.

Then every open case of that law with that look is identified, under all its names, through `record.identify`, with its
fine and its standing. Another law learns it only by its own tie. The player is told which cases came with it.

**One function, and once each.** `guise.tie(simulation, law_id, look, ways, pending, own)` writes one
`OffenceIdentified` for each open case of that law with that look, and one `GuiseTied`. It leaves out
every case that is identified, or that `record.pending_cases` says is about to be. `own` is a case whose `assessed` and
`paid` the caller has worked out itself, which is customs' (smuggling has no base, so the tie could only assess 0).

**By what each case is named.** Before a court it matters what there is against the hero in each case, and a guard who
stops a mask on Tuesday hasn't caught anybody at Monday's theft. `ways` is `{case: how}` for the cases that gave the look away,
each by its own way: `witness`, `recognized`, `confessed`, `caught`. Every other case of the look is named by `tied`, and so are
all of them when an arrest's ending took down the name. `tied` says only that the coat is the hero's. What was seen of the coat
then counts against the hero: whoever saw the mask do it is a witness to it (section 13). `OffenceIdentified.how` gains two
values, `tied` and `named`; the second is for what names the hero with no person as its witness: a ward, a trail, the gate of a siege.
Several causes can meet in one turn: a witness reports while the goods are recognised. The first to call names the
cases, and the next finds nothing left to name.

**Who calls it.** Everybody in the table of section 8 that "ties at once", an arrest's ending, and `law_turn` when it collects a loan, call it themselves
and hand on what it gives, since what they do next is worked out on what it leaves: a confession opens the arrest on it,
and customs takes the coins. Only reports wait for a later step, because one report can't see the others of the same
turn:

- in a turn, a consequence step of its own, `guise_tied`, after `crime_consequences` and before `taboos_broken` and
  `witnessed`, so those two read what is known;
- in `law_tick`, after `due_reports` and `goods.seen_worn` and before the week's bookkeeping, where `recovered` gives no
  standing back to a law that charged the hero in the same tick.

The step names a case by `witness` when somebody who saw the hero reports it, or when the look was tied before and anybody reports it. Its causes are read from
the campaign and the pending changes: a decision that is done, by somebody who saw the hero, on a case that isn't
identified; or a known case with a look that is tied. So one that arises after the step has run is found by the next
one, in the next turn or tick, and none is lost. A bounty for what a tick tied is posted by the next one, as for a
report today: `bounties.postings` reads the campaign.

**A case that closes without a name stays without one.** A bribed one ends as `dropped`, which `count_of` counts as an
earlier offence once it is a summary. The summary of a case that was never identified says so (`unnamed`), and
`count_of` and the folded counts of `cases_compacted` leave it out.

### 8.3 New offences

A claim that it was somebody else can delay one report by a day. Blaming a named innocent is left out (section 21).

Offences new to `record.SEVERITY` and `BASE_MEALS`:

| Kind | Severity | Base, in meals | When |
|---|---|---|---|
| `impersonation` | 2 | 10 | Being where the coat was let in and the hero would not have been (a restricted place in its keepers' dress, a shop's or home's working rooms in a trade's), found out |
| `perjury` | 2 | 15 | A lie told before a court, found out (section 13) |
| `jailbreak` | 3 | 20 | Freeing somebody a law holds (section 15) |

Impersonation takes the place of the trespass it would have been: one visit, one offence.

## 9. Word and the guise

A deed done as somebody else goes round as somebody else's. `word.records` keeps on the row the look and the name its
witnesses knew; the town tells it of "Tam Reeve", "a masked stranger" or "one of the porters". It moves no reputation of
the hero's. With a bare face, a deed whose witnesses all take the hero for Tam goes round as Tam's.

- A deed done in one coat before people who know it by different names goes round under the name most of its witnesses
  knew, and by the lower id among names that tie. The row's look is what later ties it.
- A guise with a name can become known in a settlement by the same rule and numbers as the hero. That is the point of a
  good false name, and people greet Tam as they would the hero.
- Word of the guise becomes the hero's in a settlement when the two are tied there: by a public claim (which exists,
  `tales.claim`), an arrest there, or somebody who `knows` telling it. From that day the rows count for the hero, at
  what they are then worth, good and bad.
- A description (`described` word) already fits the bare-faced hero, and stays as it is.

## 10. Hiding that lasts

Hiding is a state instead of a line. The hero hides where they are, and stays hidden until something ends it.

- **To hide** is a `sneak` check, difficulty 10, +1 for each person awake there beyond the first (at most +4), −2 in the
  dark, +1 for each companion with the hero (at most +3). Nobody can hide where `notice.cover` is 0 and somebody is
  looking: "There is nothing here to hide behind."
- The check's band is kept. Each person awake there then gets one draw from `NOTICE`'s `other` column at that band. If
  one sees the hero, the hero isn't hidden, and that person makes of it what they would. So nobody ever sees a hidden
  hero and keeps quiet: whoever wins a draw has found them.
- **Whoever comes later** gets one draw as they arrive, at the same band. This is what `trespass.staying` does now for a
  private place. For such a place its visit stays the one that holds; elsewhere the new row does. Who comes later is read
  from the clock (`whereabouts` before and after the time that passed), so no list of who has looked is kept. One
  reading, `hiding.concealed(simulation)`, answers for both.
- **While hidden** the hero can wait, listen, watch, steal, sneak into the next place, put on or take off a guise, and
  strike first. Anything else (talking, trading, resting, using light) comes out of hiding first, and says so.
- Stealing from hiding uses the better of the two bands for the one draw of noticing, and leaves no
  second one. The victim's own draw stays.
- Nobody talks to a hidden hero, and nobody's routine reacts to them. Those present are listed as they are.
- **Being found** in a public place costs a doubt or a word ("What are you doing back there?") and trust −2 with that
  person, once a day. In a private or restricted place it is the trespass it is today.

**Striking from hiding.** A fight the hero opens from hiding starts with the foes unready: the hero acts first, then each
other member of the party who can, and only then any foe. The first blow has the edge that seeing them first gives today
(`seen_first`, passed on to `distance.begin`).

- It is done in the order of the fight. The opening (`rules/combat/opening.py`: `opened`, `start`) gets `unready`, the mirror of `surprised`:
  `start` sorts `initiative_order` by side with the party before the foes and the hero before the party, each side
  keeping its rolled order. Nothing else is stored, and `others.until_hero` and `runtime_turns.next_turn` need no
  change, since they only walk that order.
- As with `surprised`, the order holds for the whole fight, so nobody ever acts twice before somebody else's turn.
- It comes before every other rule for who is first: an ambusher, a swift foe and a hunting one are unready too. Foes who
  join later are added as today.
- A companion who is stunned or down loses that turn as in any round. A foe who is hurt before its first turn answers as
  today where the rules let it.
- Today's `surprised` says that the hero's side is the one surprised, so it can't be used as it is. The two never come
  together.

It is still an attack, with everything the law makes of it.

**What the check itself no longer does.** `checks._consequence` gives `sneak` a line and nothing else, and gives a
`deceive` practice and what a lie costs. As it leaves `steal` and the checks an undertaking sets to their own rules, it
leaves the `sneak` that hides and the `deceive` that puts on a guise to this plan's. Putting the same look on again on
the same day earns no practice, so nobody learns to lie by changing coats.

A bare `sneak` with nothing to hide from keeps its present line. "I sneak past the guard" on the way somewhere goes on
as today, with the band now deciding whether the hero *arrives* hidden.

## 11. Following somebody

"I follow her." It takes the hero along on one person's next step of their own day (`routines`), if that begins within
three hours.

- One `sneak` check a leg, difficulty 13, −2 at night, −2 in a crowd, +1 a companion. The person's caution counts as it
  does for listening (+2 at 4 or more).
- `strong` or `success`: the hero arrives where they went, hidden (section 10) with that band. `cost`: the hero
  arrives, and isn't hidden. `failure`: the person sees they are followed and changes their mind; the hero stays, and
  it leaves a doubt on any undertaking of theirs (`undertakings/doubts.py`) and trust −3.
- **Section 10 has the last word on hiding.** Where the followed person goes, the hero can be hidden only if they could
  hide there: not where `notice.cover` is 0 and somebody is looking. Then a `strong` or `success` still means that
  nobody knows they were followed, but the hero stands there in plain sight, and the player is told so before
  anything else happens. Those already there get section 10's draw, as at any arrival.
- What the hero sees there is what is there: `finding.signs` already turns being at a step into a fact of an
  undertaking, and stays its owner.
- It goes only where the hero may walk. At a door they may not pass, they learn which door, and that is all.

It is one leg a turn, and the hero says "again" to go on.

## 12. Listening in

Listening gives three kinds of thing, all of them real before anybody spoke:

| What | Rule | From hiding |
|---|---|---|
| A fact of an undertaking | `finding.listen`, still the only owner. `finding.talk_topics` asks `hiding.concealed` before it takes a failure to have hushed them | Difficulty 2 lower. A failure loses the hiding place; `hushed` and the doubt come only if they see who it was |
| Private talk between two people | `social.telling.heard`, one step weaker when overheard | At full strength |
| **A thing neither would tell the hero** | New, below | Only from hiding |

**The new part.** People know authored facts (`KnowledgeFact`) which they share freely, for a price, when they trust
you, or `never`. When two people awake in one place both know the same fact of the last two kinds, and don't know that
the hero hears, their talk may turn to it:

1. Code picks it: a `when_trusted` or `never` fact both hold, not yet known to the hero, not one that a sleeping thread
   of the story keeps back. The heaviest is last. At most one a conversation and one a day for a pair.
2. The hero rolls `notice`, difficulty 13, or 16 for a `never` fact; +2 if either is cautious, as `listen` does.
3. If it is won, the fact is shared (`KnowledgeShared`, one for each of the two, since the hero has now heard it from
   both) and **only then** given to the line writer, which writes the two people speaking of it. If it is lost, the
   writer is told only that they lowered their voices.
4. Won or lost, the pair is marked for the day (`Overheard`, one row in `intrigue.overheard`), and code doesn't pick
   anything for them again until the next day. So a failed try can't be repeated by listening on, by leaving and coming
   back, or in another conversation of theirs the same day. The row goes with the day's tick.

So the model never holds a thing the hero has not just learned. A person's raw `secrets` text stays out of every prompt,
as now. An author who wants a secret to be overheard writes it as a `never` fact and gives it to two people who are
together at some hour. No world does yet: World Forge's `_knowledge` names one holder for each fact, and gives none as
`never`. So step 4 isn't done with the rule alone. World Forge drafts up to four shared guarded facts for a world, the
shipped worlds get two each by hand, and release says so when a world has none (section 17).

A person whose thing was overheard doesn't know it. If the hero later says it to them, they ask where it came from: the
line writer is told that this person never told anybody, and nothing more.

## 13. Before the court

Between the arrest and the cells there may be a hearing. It happens only where the world gives the law a court: its
`watch` row says where it sits (`court_id`) and who judges (`judge_id`, or an office of its government). A law without
one works as today, and so does a law with a court while it has no jail to hold anybody in (`law.jail_for` gives none):
waiting for a hearing needs cells, so release refuses such a law (section 17), and a jail or a judge lost in play means
that no new hearing is set.

**A hearing that can't sit.** One already set is looked at by the day's tick and when it opens. It can't sit when the
office has nobody after the judge, when the court's place is gone or belongs to another law now, or when the law has no
jail any more. Then it is closed as `dropped`, bail comes back, and the offences are as open as they were before it. If
the jail is still there, a hero waiting in it pays or serves as today, and the days waited count. If it isn't, they are
let go: `cells.let_go`, a function of its own, writes `Released(served=False)` and `HeldReturned` with its own line.
`cells.released` can't be used, since it settles every open offence as served. The law goes on looking for them by its
open cases.

**One hearing is one law's.** It is about the open identified offences of the law which arrested the hero, and no other.
What another law has against the hero stays open there, and has a hearing of its own, if that law has a court, when that
law arrests the hero. There is never a second hearing while one is set: the hero is in the cells, or free on bail with a
day to keep. If another law arrests a hero who is on bail, and holds them past the hour, the hearing is put off to the
first morning at least a full day after they are free, once, and the bail stands. A tie or a report that arrives before the hearing opens
adds its offence to it; one that arrives later waits for the next arrest.

**When.** The hero can ask for a hearing instead of paying or serving, for any offence. When they are taken to the cells
for severity 3 or more there is always one. Paying in full at the stop stays open as today and counts as pleading guilty
(Q-951). A killing can't be paid: that watch is hostile and offers no terms, so it always comes to the cells and to a
hearing. It sits on the first morning at least one full day after the arrest, and at most three days after it. Until
then the hero waits in the cells, or pays **bail** of half the fine and goes free. Bail comes back when the hero appears.
Not appearing forfeits it and is an `escape` offence. There is no bail for a killing (Q-952).

**Waiting in the cells.** The `Jailed` row says `awaiting`, and while it does:

- `cells.released` asks for it first, and opens the hearing instead of settling anything. So its three callers do right:
  `law_tick`, and both in `cells.serve`. "Serve the rest" is then waiting until the hearing.
- A try to escape that fails adds no day. It counts against the hero at the hearing, once ("tried to escape", below),
  and the row that `escape` writes anew keeps `awaiting`.
- Getting out without leave (an escape, the back door, a rescue) closes the hearing as `dropped`. The offences stay open
  and identified, there is one `escape` however it was done, and the next arrest sets a new hearing.
- The days waited count: they are taken off the time the finding gives, and if nothing is left the hero is released at
  once, as served.

**What stands against the hero** is what the law's records hold, and the player sees it as sentences:

| Against | Points |
|---|---|
| Caught at it (`caught`, or a guard's decision `arrest` on the act), or confessed | 4 |
| Stolen goods recognised, or `named`: a ward, a trail, the gate of a siege | 3 |
| One witness; two or more | 2; 3 |
| Resisted arrest, or tried to escape | 1 |
| `infamous` in this settlement | 1 |

Severity sets the sentence, not the points. Where there are several offences each has its own points and its own finding,
and one hearing covers them all.

**Who is a witness.** Not everybody who saw it. An act keeps a decision for all who noticed, and among them are people who
decided to say nothing: a friend, a fence, somebody who doesn't care (`notice.decide_in`: `quiet`, `ask_back`,
`let_go`). `court.witnesses(simulation, law_id, incident)` counts a person when all of this holds:

- what they decided comes to a report, which is `record.REPORTING`, and it wasn't set aside, paid off or settled since. It
  asks what `record.report_due` asks, for one row instead of for the whole act, and both use one function;
- they are alive and in the world.

A guard who came at the hero there and then (`arrest`) is "caught at it" and is no witness besides. So is an offence done to the
watch itself: `resisting`, a refused bribe, an escape, what customs found. Another case without a stored act, a threat, has
one witness, the person it was done to. In a killing nobody keeps quiet, as today, so everybody who saw it counts.

**A mask doesn't change who is a witness.** Only identified offences come to a hearing, and a case with a look is identified only when that look is
tied to the hero in this law's eyes. So whoever saw the mask do it has seen the hero do it, as the court takes it, fooled or not. `saw` is
for section 8, where it decides whether a report ties the look; the court doesn't read it. A case named `tied` has no points for that
by itself: a masked theft that two people reported stands at 3 when the hero is stopped in the mask the next day and goes quietly, and
one that a single person reported at 2.

Those who kept quiet add no point, are not read out and don't come. A friend among them can still be called for the hero.

**Whom the hero knows to have seen it:** everybody with a decision on the act. That is no secret today: `steal.react` and `trespass.staying`
name them in the turn's lines, and after a theft, a trespass, an attack or a killing the turn's outcome names each one ("Mara trusts you
less"), and their card says what they saw. In a mask the outcome names them all the same (section 7). An act in the open, as after
curfew, is seen by everybody who is there. `court.known_witnesses(simulation)` reads the decisions, and no mark is needed.

Before the hearing opens the hero is told who "saw it", quiet or not, and **not** whether they will say so, nor whom
they took the hero for. One who had no mind to speak takes no coin and says so.
When it opens the charges are read out with the witnesses that count, and the list is written into the hearing: so the
points always agree with the reasons the hero is given, and each of them can be questioned.

**What the hero can do.** One move a turn, each at most once, at most four:

| Move | Rule | Points off |
|---|---|---|
| Plead guilty | Ends the hearing with a lesser finding | |
| Speak | `persuade`, `deceive` or `recall_lore` against 13, +3 in a strict court, −3 in a lax one | strong 2, success 1, cost 0, failure −1 (one more against) |
| Call somebody | A person present or in the settlement with trust of 25 or more. A respected one counts double | 1, at most 2 |
| Question a witness | `intimidate` or `notice` against 13 | That witness's points, or one more against |
| Pay the judge | Only where the row says `corrupt`; twice the fine, once; `bribe`'s own rule. A killing has no fine and counts here as one of 60 meals | 3, or a bribery offence |

**With several offences** a move is made once and counts where it belongs:

- Speaking, calling somebody and paying the judge are about the whole hearing: what they take off, or a failure adds,
  counts for **each** offence. Twice the fine means twice the sum of all the fines.
- Questioning a witness counts for each offence that witness is counted in, and no other. So does a witness who stays away.
- Pleading guilty is for the offences the hero names, or all of them. The hearing goes on for the rest.
- `infamous` counts for each; resisting or escaping only for the offence of that arrest.

No offence falls below 0.

`deceive` that works is **perjury** if it comes out: when the witness, the goods or a later confession show it. Before
the hearing the hero's friends and coin can also work on somebody who saw it, by the rules that exist for hush
money; such a witness doesn't come.

**The finding**, for each offence, by the points left:

| Points | Finding | What follows |
|---|---|---|
| 0 or 1 | Not proved | Settled `acquitted`, a new end for a case (below). No fine, no time; half of the standing lost comes back. Stolen things still go to their owners |
| 2 | A lesser finding | Half the fine, or the time worked out from it. For a killing, 7 days |
| 3 or more | Proved | The fine or time as today, and a quarter more if the hero asked for the hearing |

A killing proved is the 14 days it is today. No court in this plan puts anybody to death (Q-908). Smuggling's fine is
what its case says is `assessed` and still owed, since customs has already taken a part.

**`acquitted` is an end like the others.** `OffenceSettled.how` and the crime note's list of a case's states gain it, and
every reader of a closed case has to know it:

- `tick.CLOSED` takes it, so the case is compacted into a summary as the others are;
- the hero wasn't found guilty, so it isn't counted as an earlier offence: `record.count_of` leaves it out of the cases
  and of the summaries, and `law_book.cases_compacted` leaves it out of the folded counts, as both do for `cold` and
  `returned`;
- the law's readers that ask for `open` (`law.open_offences`, `legal_status`, bounties, the watch's stop) need no change;
- a later witness of the same act opens nothing, since `record.reported` leaves an identified case alone.

What the hero is found guilty of is closed as today: `paid` or `served`.

The sentence is then served or paid by today's rules. The judge's words are the model's; the finding, its reasons and
the sentence are handed to it.

**Other people's hearings.** Where a law has a court, somebody the watch has charged (`others.py`) is heard by the same
table with code's own plain defence, on the third day after they are taken, instead of going straight to their days.
A hero who saw the act can speak for or against them if present, worth 2 points; a lie is perjury. This gives an
undertaking that ended in arrest one more scene, and it costs the day's tick one reading for each person held.

**What a court is called** comes from the world's row, or else from its government's kind: a reeve's morning, a
magistrate, a captain's table, a tribunal. The rules know only the place and the person.

## 14. Out of the cells

One try a day stays, whatever the way. The present two ways stay at difficulty 19. New ones:

| Way | Rule |
|---|---|
| Pay the turnkey | Only a `corrupt` law; twice the fine (a killing's as in section 13), by `bribe`'s rule. The hero is let out by the back door: still an `escape`, known the next morning |
| Talk the turnkey round | `persuade` or `deceive` at 19, or 16 when the turnkey trusts the hero |
| Help from outside | A companion waiting in the settlement with trust of 25 or more visits once a day and can be asked (below) |

**Help from outside** is asked for in one turn and used in another, so it is stored (`HelpBrought`, one row in
`intrigue.help`): who, what they bring (a duplicate key, a distraction or a coat), and the day.

- One helper at a time, and one asking a day, whether they say yes or no. The day is kept by itself (`help_asked`,
  written by `HelpAsked` with the answer, yes or no), so it stands when the help itself is used up or gone: a try that
  fails in the morning brings no second helper that day. They say yes with the trust above. A member
  who is `law` or `caution` at heart may still think less of it: an escape is a deed the party judges already
  (`party/deeds.py`, `escape`), and nothing is added to that here.
- It counts for the hero's next try at the lock or past the turnkey, which is then at 13 instead of 19. It is used up by
  that try. Without a try it is gone at the end of the next day, and so it is when the hero leaves the cells in any
  other way, or the helper dies, leaves the party or is held themself.
- When the try fails, the turnkey takes the helper too: they are held at that jail as an `accomplice` until the next
  morning at eight, as a row of `captives` with the law as their keeper and an end (section 15). They pay nothing and
  aren't sought after. When it works, they walk out with the hero, and nobody holds it against them.

Things stay in the evidence chest, as now. A free hero can go back for them. The chest is no strongbox by
`places.has_strongbox`, which knows only owners' places, so it gets a target of its own, `evidence:<law>`, offered at
the jail while the law holds things of the hero's. It is a `pick_lock` of 16 and the `break_in` it would be anywhere,
and what comes out is `HeldReturned` for that law. A dress the turnkey takes for the watch's helps as at any door.

**Outlasting it.** A hero with days to serve can listen to who else is held (section 12), and speak to them: they are
`present` in the cells for talk.

## 15. Getting somebody out

**Who can be held.** Three sources, read by one function (`captives.held`):

1. people a law holds (`others.held_now`), at its jail;
2. **captives**, kept by people who are no law: authored by the world, or made by a fact of a quest;
3. **a companion left behind** when the party fled from people, where the campaign lets companions die
   (`companions_can_die`): instead of being left waiting where they fell, they are taken by those they fought (Q-910),
   as the table below says. With that setting off nobody is left behind, today or with this plan: a companion who was
   down comes round at 1 health, wounded, and is with the party (`aftermath.come_round`). So nobody is taken either.

| The party fled from | The companion |
|---|---|
| Bandits and other people of the road | Is theirs. An encounter's strangers leave the world when it ends, so the lowest id among those who live, who speaks for them (a band is all of one rank), and at most two more are named in `EncounterEnded.kept`, as those who helped or traded with the hero are. They hold the companion at the nearest site of the region by the minutes of the way, the lowest id among equals, or where the fight was if the region has no site |
| People of the world, such as a gang at its own place | Is held by them where they are |
| The watch | Is held at its jail as an `accomplice`, like the helper of section 14, until eight the next morning |
| Hunters | Is handed to the law they work for, and held as above |
| Beasts, and whatever isn't a person | Is left waiting where they fell, as today |

`aftermath.come_round` writes `CaptiveTaken` where it writes the order to wait today, and names the captors there.
`wayside.settle` ends the encounter afterwards, in the consequence steps, and `wayside.kept` adds whoever holds
somebody.

**Captors of the road** have no group, no home and no day of their own, so the plan says what they have:

- `CaptiveTaken` names the place where they hold the companion. When the encounter ends, the kept are marked `roams`, as
  today: they live nowhere, and are where the row says (below).
- `by` is the one who speaks for them. It is that person's regard which counts when the hero speaks for the captive, and
  who took the captive back is remembered by those who saw it. When `by` dies, the lowest id of `others` who lives speaks
  for them from then on. When nobody of them lives, the row is `over` and the captive is free.
- They wear nobody's dress, so the way "in disguise" isn't open with them.
- When it is over (paid, freed, gone after the 14 days, or the captive dead), the row stays as `over` until the first
  day's tick on which the hero isn't at their place. Then `CaptorsGone` takes those who live out of the world, with
  what `EncounterEnded` takes with its `gone`, and removes the row.

**Where they are.** People are where `routines.whereabouts` says, and a `location_id` alone would not hold anybody: an
active companion is where the hero is before anything else is asked, a daily routine would walk a captive out of the cell,
and a person without one is looked up in the index first. So `whereabouts` asks this plan's rows **before the party**, as
it asks `others.held_now` for the cells:

- a **captive** of any kind is at the row's `place_id`, whatever their day says;
- so are `by` and `others` of a row that has `others`, the captors of the road, those of them who live: `whereabouts` asks
  whether somebody is dead only further down, so this question comes first here. Captors who are people of the world go on with
  their own days: at an hour when none of their group is at the place, nobody is guarding it, and that is a way in;
- whoever is in `led` is where the hero is, as `wanted`'s escort is today.

The activity of a captive and of the captors of the road is `held`, the word `routines` has for people in cells. `_lent()`
counts it already, so nobody takes the place where they are held for their home.

`CaptiveTaken` also takes them all out of the presence at the fight's place, unless they are held right there, so nobody
who has carried a companion off stands beside the hero in the same scene.

**A member who is held is not a member who waits.** `CaptiveTaken` sets `waiting_at`, as today's order does, since the
reducer counts the party's places by it. But a captive is left out of `active_members` *and* `waiting_members`: the
first would have them fight and rest with the hero, the second would feed them, wear their bond and list where they are.
The rules that read `waiting_at` themselves (`party/orders.py`, `join.py`, `deeds.py`) ask first whether the person is held, and
an order or a call to somebody who is says that they are held, and no more. `CaptiveFreed` takes `waiting_at` away: they are
with the party again if it has room, and else wait where they were freed. For somebody who is no member it changes the
captive's row alone.

- **Pay and leaving stand still.** `upkeep.party_upkeep` runs over `all_members`, waiting or not. For a captive it takes no
  wage, counts no missed day and wears no bond. Nobody leaves the party while they are held: not for missed wages, and not in
  `join.py`'s loop at the end of a quest, which asks them again on the first day they are free.
- **Their own story stands still too** (`party/stories.py`). None opens, and a lead for one that was noted before they were taken waits: the
  game master isn't asked to write it while they are held. A story that is open can go on, and may be about freeing them. When it ends while they
  are held, `_moves` gives the bond, which is for what was done, and leaves the rest: no line that they stay at the hero's side, no offer
  to stay on without pay and no `CompanionLeft` for one who `stays_behind`. That rest is given in the turn
  that frees them, when `personal_stories` finds a `CaptiveFreed` for them and their story completed. It needs no mark of its own:
  whoever `stays_behind` and is still a member hasn't left yet, and `offer_made` says whether the offer was made.
- **The party's card** shows `waiting_at` as a place (`reducer._show_party`, "Waiting at …" in `RpgPlayerRail.tsx`). For
  a captive it says "Held", and where only when the hero knows it (`known` on the row). The hero knows at once when the watch, hunters
  or people of the world at their own place took them. Of captors of the road they learn it by a `CaptiveTold`: with the message the
  next morning, or in the turn in which they come to the place where the captors are, if that is first.
- **Until then the place isn't told by another road.** One function, `captives.unknown_place(simulation)`, names those
  whose place the hero doesn't know: the captive, and the captors of the road who took them. Everything that would
  give the place away asks it:
  - `player_session_view`, since the browser gets `player_state` whole: it takes `waiting_at` and `waiting_since` off
    the member's row;
  - `reported`, which keeps a `WhereaboutsChanged` row of anybody who was where the hero is, with where they went: it
    leaves these people's out;
  - `routines.comings_and_goings`, "{name} leaves for {place}.": it says nothing of them, since the fight's own ending
    has told that they were carried off;
  - `resolution._not_here`, "{name} is not here: at this hour, … is at {place}.", the answer to every look at or talk to
    somebody absent: it says "Mara is not here: they carried her off." of the captive, and of a captor only that they
    aren't here;
  - `dialogue/plan._step_places`, which puts the place of a quest's person in the speaker's prompt: a step about them has none;
  - the quest's cards (`_QuestCards.where`, `seek` and `go`): no card goes there.
  - A **power that seeks** a person (`powers/workings._found`) is the exception: finding somebody is what it is for. It
    names the settlement, the site or the region, never the very house, and may find nothing. What it named goes with a
    `CaptiveTold` onto the row (`told_as`), and the card says "Held, in Old Mill". When that is the very place,
    as a site of one place is, `known` is set as well; else the place stays unknown for everything above. Sought and found, a
    captor of the road tells the same of the one they hold. A working that found nothing writes no `CaptiveTold`.

  A test lists the readers of `whereabouts` that put a place into words, a card or a prompt, so a new one has to be decided.

A helper caught at an escape (section 14) is held by the law for a night in the same way, by a `captives` row that names
the law and the hour it ends.

One person is held by one of them. Somebody `others.held_now` names can't be taken captive, and somebody with a
`captives` row can't be arrested until they are free; if a quest's fact would make a captive of somebody a law holds, the
law keeps them and the fact is refused. A companion is a source of its own only at the moment they are taken: from then
on they are a captive like the others.

War's captives stay politics' own. Its ransom and exchange stand, and freeing one by hand is not in this plan.

**Visiting.** In the jail's open hours the hero can ask to see somebody the law holds. The guard lets one person in for
as long as a talk takes. A wanted hero is looked at like anybody else in front of a guard. The prisoner can tell the
hero what they know, and be given one small thing.

**The ways to free somebody:**

| Way | From a law | From captors |
|---|---|---|
| Pay | Their fine, at the desk, if they have one | The ransom: 20 meals, times 1 + their level or rank; once |
| Speak for them | At their hearing (section 13) | `persuade` or `intimidate`, 16; by the captors' own regard |
| In disguise | Dress of the watch, a claim that they are to be moved, 16 | The same with the dress of the captors' group, if they have one |
| In secret | Get in (sections 4 and 10), open the cell (`pick_lock` 16) and out | The same |
| By force | A fight with those on duty | A fight with those who hold them |

A freed person walks with the hero as somebody taken in does (`wanted.escort` is the model, one at a time), hides when
the hero hides, and is **safe** when they reach a settlement or home outside the captors' reach. For a law's prisoner
that is another law's ground.

- Freeing a law's prisoner is a `jailbreak`, noticed and reported like any act, under a guise if one is worn. The
  person is `sought` from then on, in `others.py`'s own states.
- Freeing a captive is no offence. It gives +20 trust with whoever the freed person takes the hero for (by `as_seen`, section
  7), and it makes word (`rescued`). The word names the hero, and their kin's +10 goes to the hero, only when the freed person
  openly takes them for the hero, since they are who tells it. One who has seen through the look and keeps it to themself
  tells it of the masked stranger, like one who was fooled: only their own +20 waits, as `held`. So nothing in the report, the line or
  the kin's cards tells the two apart. A rescue by a masked stranger is never moved to the hero later, like any good done as Tam
  (Q-912), also not when that person shows that they knew. The captors' group remembers whom they saw take them, if they have a
  group and it knows.
- A captive isn't killed by a clock of the engine's. An author can set a day (`captive.until_day`, counted from the
  campaign's first) on which they are moved, or on which they die (Q-911). The day's tick does it, a quest that needs
  them fails by the rule for a dead person, and the quest's own text tells the hero the day.

**A companion taken** is out of the party's day and out of reach for orders. The captors' price and where they are is known
the next morning, by a message to wherever the hero is in the same region. If the hero does nothing for 14 days they get away by
themselves, at 1 health and trust −20, and come back or go home by their own loyalty.

## 16. State, changes and owners

One new section, `intrigue`, named in `foundation/state/sections.py`, absent until first used:

| Key | Holds | Bound |
|---|---|---|
| `worn` | The id of the look worn, and the minute | One |
| `guises` | `{look id: {kind, look, passes_for, items, hold, made, names: [], tied: {law or settlement: day}}}` | The one worn, those with an open case, word or `taken` row, those named by a quest that hasn't ended, and the last five; three names each |
| `face` | `{settlement id: [names]}`: the false names given with a bare face, by settlement, or by region where there is none | Three names each; a settlement's row goes when no `taken` row from there has one of its names |
| `looks` | `{look id: {npc id: {day, seen, names: {name: seen}, told}}}`; `told`: the hero has been shown it, since the turn that wrote it dealt with this person, or a later one did | `fooled` goes the next day; `knows` and `wary` with the look |
| `taken` | `{npc id: {look, name, trust, day, settlement}}`: what this person takes the hero for, and where they were told. `look` is `face` for a bare face | 60 (below) |
| `held` | `{npc id: number}`: how the trust in the hero has moved with somebody who has seen through a look and hasn't shown it (section 7) | 40; the smallest goes first, and with somebody who is dead or gone |
| `hidden` | `{place_id, band, since}` | One |
| `overheard` | `{pair of ids: day}`: a guarded talk was listened to, won or lost (section 12) | Those of today |
| `captives` | `{npc id: {place_id, by, others, since, why, ransom, until, known, told_as, over}}`; `known`: the hero knows where; `told_as`: what a power named (section 15); `others` and `over` for captors of the road, `until` only for a helper held by a law | Those held |
| `led` | The person walking out with the hero | One |
| `help` | `{npc_id, brings, day}`: help from outside that has come and isn't used (section 14) | One |
| `help_asked` | The day help was last asked for, whatever the answer. Nothing but the next asking changes it | One number |
| `hearing` | `{law_id, incidents, day, minute, bail, moves, witnesses}`; `witnesses` is there only once it is open: `{incident: [npc ids]}` | One, of one law |

**A full `taken`.** A sixty-first row always fits, by putting one out. First go rows of people who are dead or have left
the world; then those with trust 0, the oldest first; then the oldest of those not present, whatever its trust; and last
the oldest of those present. Only a row made new this turn can't be put out in the same turn. One turn makes at most 20
new rows, for the hearers in the order of their ids, those spoken to first; whoever else was in the room takes the hero
for a stranger as before. So of 60 rows at least 40 are older than the turn, and there is always one to put out, whoever
is present, whatever they heard and whatever their trust. What goes is that person's opinion of Tam: they still remember the talk in their own memory, and at the
next meeting take the hero for Tam again from 0 when the hero gives the name, or for a stranger. Nothing of it is moved
to the hero's own trust. A `guises` row that a dropped `taken` row alone kept goes with it. A look is also kept while news to kin has it and can
still be named (section 7), which is a year of the calendar at most.

`ActCommitted`, a case (`IncidentKnown`) and a word row each gain a `guise` (the look and the name), empty by default,
and so does the fight's row of an arrest. An act's stored decision gains `saw`, and so does `ActNoticed`, which writes one later. It stands only on an act
with a guise and means that this person saw the hero in it; without a guise everybody who noticed did. It is absent when false.
`RegardChanged` gains `guise` and `held`, and `MemoryNoted` and its stored row `guise` and `knew` (section 7), absent when unset. `VisitChanged`'s `manner` gains `guised`.
A record of news to kin gains `guise` and `named` (the day it turned out to be the hero), and a person's grief `at`, the look they are angry with, which `KinNewsNamed` clears.
Five records that a speaker is later told of gain `look`, how the hero went at the time: the look worn, or `face`, and the name given
there; absent for a bare face under the hero's own name. They are a kept exchange (`DialogueExchanged`), a trade in the ledger
(`TradeRemembered`), what became of somebody who yielded (`YieldedSettled`, and the event in their character that is made of it),
an ask that was met (`AskMet`) and a quest that was offered (`QuestOffered`, and the quest's row). It says how the hero
went and not who believed it, which the hero knows, so it may be sent.
A quest is often taken at another time than it was offered, and a world's opening quests are in the log from the start without an offer. So
the row's `look` is settled when the quest is taken. `player/requests.accept_quest` puts `look` on its `QuestStatusChanged` when the
giver is there: how the hero goes now, or `hero`, which takes an older look off the row. It is `hero` for a bare face under the hero's own
name, and whatever is worn for a giver who takes the hero for the hero by the first step of section 3: a companion or a member of the same
undertaking, whom the player knows to know. `face` with a false name is put there only if this giver was told that name, whether they believed it or not; a name told to
somebody else in the settlement doesn't count. With the
giver elsewhere the change says nothing, and the offer's look stands; without one it is the hero's. No other change to `active` carries it, so setting
a quest aside and taking it up again in a hood changes nothing. A new offer of the same quest replaces the look, also with none. A
broker's job is taken from the broker, who may name an absent client as its giver (`brokers/jobs.py`): a member's job has no look, since the broker knows its member
and names them; an open job has the one it was taken in, and that is who the client hears of. Today `take` calls a job open only when the hero is no
member. While the keeper here hasn't shown that they know the hero, it counts the hero as none: `open` is true on the quest and on
`JobTaken`, the look is set, and no renown or test comes of it. A job for members is refused by the gate.
An interaction's row gains `told_guise` beside `told_cause` (`run._told_cause`, `interaction_timeline.py`), and so does the
journal's row of the turn: true when somebody present hadn't shown that they know the hero while a look or a false name was
in use. Neither row is sent with it: `foundation/state/witnesses.py` (`without`, `shown_journal`) takes only `witnessed` out of what
the player's screen gets today, and takes `told_guise` out with it.
`RegardChanged` now writes `intrigue` beside `npcs`: its rows in `CHANGE_WRITES` (`test_mechanic_owners.py`) and in
`foundation/state/extract.py` get the second section.
A case gains `warned` (section 8.1), which `fine_outstanding` takes off, and the summary of one that was never identified `unnamed`.
`OffenceSettled.how` gains `acquitted`, `OffenceIdentified.how` `tied` and `named`. `Jailed` gains `awaiting`.

| Change | Owner |
|---|---|
| `GuiseMade`, `GuiseWorn`, `GuiseDropped`, `GuiseTied` | `intrigue/guise.py` |
| `GuiseLooked`, `TakenFor` | `intrigue/looks.py` |
| `HeroHid`, `HeroFound` | `intrigue/hiding.py` |
| `Overheard` | `intrigue/overhearing.py` (the new part of section 12) |
| `CaptiveTaken`, `CaptiveTold`, `CaptiveFreed`, `CaptiveLed`, `CaptorsGone`, `HelpAsked`, `HelpBrought`, `HelpSpent` | `intrigue/captives.py` |
| `HearingSet`, `HearingMoved`, `HearingClosed` | `crime/court.py` |
| `KinNewsNamed`: `{record_id, day}` | `family/news.py`, whose section it writes |

There are two new mechanics in `PipelineMechanic`: `stealth` (guise, hide, follow, free) and none for the court, whose
moves belong to `law` like the rest of arrest and cells. Listening stays with `undertaking`, whose rule asks the new
part. Each mechanic is entered in `MECHANIC_OWNERS`, `CHANGE_WRITES`, `run._ACTION_TYPE`, `run._FAMILY` and
`direction.ACTIVITY`, and the ticks (looks of arrivals, hearings, captives) in `TICK_OWNERS`.

**What the browser is sent.** A turn's report carries every change that `undertakings/view.reported` doesn't leave out,
fields and all, so each new one is decided there and has its line in a test of `reported`:

| Sent | Sent in part | Left out (`HIDDEN`) |
|---|---|---|
| `GuiseMade`, `GuiseWorn`, `GuiseDropped`; `HeroHid`, `HeroFound`; `Overheard` when it was won; `CaptiveFreed`, `CaptiveLed`; `HelpAsked`, `HelpBrought`, `HelpSpent`; `HearingClosed` | `CaptiveTaken`: without its place while `known` is false, and not at all for somebody who isn't of the party and whom the hero hasn't seen taken. `WhereaboutsChanged` without the people of section 15. `ActCommitted` without `decisions`, `present` and `guise`; `OffenceIdentified` without `how`; `WordMade` without `guise`. `RegardChanged` with a guise as the look's words or the name given, the same whether it is `held` or not, and never with `held`. `CaptiveTold` with its place only when `known` is set, else with `told_as` alone. `HearingSet` and `HearingMoved` are sent whole: the witnesses are in them only from the opening on | `KinNewsSent`, `KinLearned` and `NewsHeard`, which are sent today; `ActNoticed`, `ReportMade`, `DecisionSetAside` and `IncidentKnown`, which are sent today; `GuiseLooked`, `TakenFor`, `GuiseTied`, a `MemoryNoted` with a guise, `KinNewsNamed`, `CaptorsGone`, and an `Overheard` that was lost |

The law's own four are sent whole today. Three carry what a person who saw an act means to do about it, which nobody has told the
hero. The fourth, with what the case is identified by, would say who was fooled by what is missing: a case known today and not
identified had a witness who was fooled, and one identified "by a witness" had one who wasn't. That the hero is wanted by name shows
in their standing and in what the turn tells, as today. The family's three say whom each of the kin was told of and when, which nobody
has told the hero either; taking single fields out of them wouldn't do, since a record without `blamed` where another has it says as
much. Nothing in the web client reads any of the seven (only the generated types name them), so
leaving them out changes no screen. This comes with step 2, where the decisions first say who was fooled.

A tie the hero notices is told by the turn's own line (section 8), not by its change. An act's `saw`, the `guise` of an
act, a case or a word, and the names on `taken` are never in the report: together they would say who was fooled. The
fight's row of an arrest has a `guise` too, and `combat_state` is sent whole: `player_session_view` takes it off there.
Who saw the act is one reading, `court.known_witnesses(simulation)` (section 13; the hearing's own list once it is open), for
the moves and the card of section 18.

**Cost of a turn.** With the section absent, `seen_as` returns `self` after one lookup. `present`-wide work happens only
when a guise is worn and somebody has a reason to look, or while hidden, and only for those who arrived. Hearings and
captives are read by the day's tick alone. The overhead gate is already over its target on `main`, so this plan may not
add a stored read: everything is in the campaign document.

**Upgrade.** A new document version adds the plain hood to the stalls that may sell it (section 17) and nothing else to a
campaign: absent keys mean today's behaviour. As with every version
so far, a campaign takes the new number when it is loaded, whether or not it ever uses a guise
(`session_records.load_session_from_postgres`). When the upgrade is stored, an older build refuses the campaign from
then on. When storing it fails, the campaign is upgraded in memory only and the stored row is still at the old version,
as for every version. The number is taken at the merge. A campaign that is already running on a shipped world doesn't get
the court and the shared facts that world gains in steps 4 and 5: a campaign keeps the world it was launched from, and
these are for new ones.

**New modules on the map.** `rules/intrigue/` and `rules/crime/court.py` get their node or path in
`scripts/rpg_system_map_data.py`, with what they own, read and are tested by, and the map is built again in the same
commit (`python scripts/system_map.py build`).

## 17. What a world says, and what release checks

| Row | New field | Without it |
|---|---|---|
| An item | `covers` (hides the face), `passes_for` (a group or a trade) | Clothes are clothes. A plain hood exists as a staple in every world with a clothes seller |
| An item | `disguise_kit` with its uses | No make-up |
| A place | `callers`: trades which come and go here | Only a group's dress opens a restricted door |
| `watch` | `court_id`, `judge_id` or `judge_office`, `court_name` | No hearing |
| A person | One key, `captive`: `{by, at, ransom, until_day, then}`; `by` a group or empty for people of no group, `then` with a day only (`moved` to a place, or `dead`), for Q-911 | Nobody is a captive at the start, and no captive has a day |
| A quest condition | `guise`, `freed` | |

Release refuses: an unknown group, trade, place or person; a court for a law none of whose rows names a jail; a judge who is dead, or is one of that watch's guards; a captive whose place nobody can reach; a quest that needs a guise which no
item of the world gives. It warns: a court, or a jail, that stands outside the settlement its row keeps (below); a restricted place whose keepers' dress exists nowhere; a law with a jail and no
court (a choice, but say it); a fact marked `never` that one person alone knows, since nobody can overhear it; a world
in which no two people share a guarded fact; a captive whose day ends in `dead` and whom no quest names, since the hero
has to be told the day.

**Which settlement a place is in** is not in the revision. `law.settlement_of` reads a place's `land`, which only
`published_launch.ground_places(world_model, revision, world)` sets, from the atlas the author adopted (kept in the
world's metadata), else the revision's own, else the one its lore implies. A release check has the revision alone, and
for an adopted atlas it would answer wrongly. So this one question is no refusal:

- In play a court counts by the rule a jail has: `law.courts` is `law.jails` with `court_id`, through the same
  `_valid_jail`. A court elsewhere is no court, and that law holds no hearings.
- The editor has the world. `_view` builds the model with `session_world_model`, grounds it with `ground_places` as
  `opening_creeds` does (also when the roads can't be drawn, and then it asks nothing), and gives the two notes
  `court_outside_its_law` and `jail_outside_its_law`. The second is new for today's jails, which are only checked to be
  a place.
- A world's own release without the editor (a bundle that is installed) gets no such note. Our three bundles are tested
  for it once each, launched.

**Where it is checked.** `genesis/worlds/semantic_validation.play_section_release_findings` puts the findings together:
`play_section_findings`, which checks a watch's place, jail, people and group but is given only the ids of places, then
politics, kin and wards. `ward_findings(canon, locations)` is the model: it has the places' rows. The new checks are one
function in a module of its own, `intrigue_checks.intrigue_findings(canon, sections, locations)`, called last, since it
needs the rows (`callers`), the roads (a captive that can be reached) and politics that has been read. The names follow
the ones that exist:

| Field | Refused as |
|---|---|
| `passes_for` | `play_section_unknown_group:items:...` or `play_section_unknown_trade:items:...` |
| `callers` | `play_section_unknown_trade:places:...` |
| `court_id` | `play_section_unknown_place:watch:...`; `play_section_court_without_jail:watch:...` |
| `judge_id`, `judge_office` | `play_section_unknown_person:watch:...`, `play_section_unknown_office:watch:...`; `play_section_judge_is_a_guard:watch:...`, `play_section_judge_is_dead:watch:...` |
| `captive` | `play_section_unknown_group:characters:...`, `play_section_unknown_place:characters:...` (also for the place they are moved to), `play_section_unreachable_captive:characters:...`; a price or a day below 0 is refused by its own field |
| A quest's `guise`, `freed` | `play_section_unknown_group:quests:...`, `play_section_no_guise_for:quests:...`; `play_section_unknown_person:quests:...`, `play_section_not_a_captive:quests:...` |

`judge_office` is looked up in the world's politics rows, which `_politics_findings` has read by then. Each row of the table has a test with a world that breaks it and one that doesn't. The warnings are
release notes, by the way `belief_release_notes` gives its own; the editor shows only notes that are named in the `notes`
of `_view` (`play_section_authoring.py`), so they are added there too. Every new code, refused or warned, gets its words
in `describeFinding` (`rpgPlaySectionFields.ts`), since a code that has none is shown to the author as it is.

**The plain hood** (Q-913) is a row of the engine's own, `hood`, in `rules/economy/staples.py`: gear for the head that
`covers`. Its row in `STAPLES` says `where: clothes`, a condition that no staple has today: `with_stalls` gives such a
row only to the stall of a settlement where one of the world's own sellers offers something for the head, the body or
the shoulders (`head`, `body`, `cloak`), read from the offers that are in the model at that moment. It can't ask the
market, which `markets.derive` works out later from a model that has its stalls. `stall_offers` hands on `slot` and
`covers` with the item, as it does `kcal` and `quality`, and `staple_definitions` has them too. The document's upgrade
runs `with_stalls` again, as it does for any staple that is new. That one row does change the published-world golden, and the commit says so.

**Two ways in, and each field has one.** A watch and a quest's play are *play sections*, which the author keeps in one
draft (`PlaySectionsDraft`) laid over the canon by `with_play_sections`. An item, a place and a person are *entities* of
the world's lore: a play section has nowhere to put their fields (`play_section_authoring.py`), and each is saved with
its own entity, as `teaches_powers`, `wards` and `wanted_by` are. A field left out at one of the places below is lost
without a word.

| Field | The editor | Kept on the way by | In the campaign |
|---|---|---|---|
| **Play sections** | | | |
| `watch`: `court_id`, `judge_id`, `judge_office`, `court_name` | A new section `watch` of the play-section form, which has none today (`PlaySectionId`): its place, people, group, jail, strictness, `corrupt` and what it forbids, as the model has them, and these four. `_references` and its contract gain `groups`, `trades` and `offices` to choose from | The model `Watch`, so `_dump` and `parse_play_sections` have them | The law's row, beside `jail_id` |
| A quest's conditions `guise` and `freed` | The quest rows of the same form. Its lists are closed: both join `CONDITIONS`, `CONDITION_SUBJECTS` (`guise`: a group or a trade; `freed`: a person) and `CONDITION_VERBS` in `rpgPlaySectionBasics.ts` | `ConditionKind`; `quest_play_fields._condition_play` and `_condition_canon`. `guise` keeps a `target`, which `_condition_canon` writes for `check` and `give` only today: `{"guise": <group or trade>, "target": <person>}`. `freed` is `{"freed": <person>}` | `quest/progress.py` reads them |
| **Entities** | | | |
| An item's `covers`, `passes_for`, `disguise_kit` (how many times it can be used) | `RpgEntityPlayFields.tsx`, the part for gear | `lore_sections._item` | The item's row in `published_world_setup`; `gear_items.KEPT_FIELDS` and `trade.bought_items` for the one in the pack. The uses gone are kept as a device's are (`powers/things.py`) |
| A place's `callers` | The same form gets a part for places, which it doesn't have today: `entityPlayKind` answers for items and people only | `lore_sections.lore_location_rows`, where `wards` are filled in | The place's row in `published_world_setup` |
| A person's `captive` | The same form, the part for people | `lore_sections`' row of a person | The person's row in `published_world_setup`. The launch makes a row of `intrigue.captives` of it (`why: authored`), and from then on that row alone says who is held |

- **The check reads the canon after both.** `intrigue_checks.intrigue_findings` (above) is given the canon with the draft laid
  over it (`play_section_publication.py`), and finds the entities by `_ids(canon, "items")` and `_ids(canon, "characters")`,
  and the places by their rows. So one check sees both kinds. It is called from the one function that a draft, an import and
  a release all go through, and the codes above name the entity's section, or `watch` or `quests`.
- **What stays off the page.** Who is held, by whom and where is learned in play: a person's `captive` joins
  `_LEARNED_IN_PLAY` and `_NOT_ON_THE_PAGE` in `published_canon_projection.py`, or the person's public page and the
  world's bible in a prompt would tell it. A quest's page shows the whole row of the quest, so a way with a `guise` or
  `freed` condition is left off it: it would say who is held and what coat opens the door.
- **Taking a field out again.** `RpgEntityPlayFields.tsx` clears a field by leaving its key out, and the save lays the
  form over the stored row (`{**before, **replacement}`), so the old value stays. That is so for `teaches_powers` and the
  others today. The form sends `null` for a play field that was cleared, and the save takes a play field out whose new
  value is `null`; a field that holds an object, as `captive` does, is replaced whole. Which fields are play fields is
  one named list on the server, beside `_store_replacement` (`entity_authoring.py`), with a test that every field the
  form writes is on it; a `null` in any other field is kept as it is today. The `null` is put in when the form is sent,
  for a play field the opened entity had and the draft no longer has: kept in the draft it would show as 0 in the
  inputs for numbers, which only ask whether a value is there. An author who deletes such a key in the raw text now
  clears it too. The first of the four plans of 2026-12-22 that is built mends this for all of them. Clearing each field
  is part of the test below.
- **An export.** An older install has to refuse a world that uses any of these fields, instead of opening it without its
  captives and its court. Each step adds the detectors of its own fields to `bundle_version`: step 2 an item's three and
  a place's `callers`, step 5 a watch's four, step 6 a person's `captive`, and a condition with the step that has it. A
  detector looks in the rows concerned and not for the word anywhere, since lore may say "covers" or "captive". The
  number is 5 while no release reads 5 (v0.2.0 of 2026-11-27 reads 1 and 2), and after such a release the next one. A
  world that uses none is exported at the version it has today; both are tested.
- A test takes one world with every one of these fields set from the bundle through the editor's save, the release and
  the launch, and compares each at the end.

**World Forge.** Its topics for items, places and people have closed lists of fields, and nothing in it writes a watch.
What it does for this plan is all in `generate_play_sections`, the draft an author asks for in the editor, which is code
alone and fills only sections that are empty:

- *Shared facts (step 4).* `_knowledge`, which gets the world's model beside the canon to know who lives where, gives a
  person's first kept fact also to one other person, with the same
  `fact_id` and words: the lowest id among living people of the same place who are their kin or in the same group. At
  most four such facts for a world, in the order of ids, and none where nobody fits. They stay `when_trusted`; a
  `never` fact is the author's to write.
- *A watch and its cells (step 7, Q-970).* A new `_watch(canon, model)` beside `_brokers` drafts them.
  `generate_play_sections` gets the world as well as its revision, which its one caller has
  (`draft_play_sections_from_lore`), and grounds the model for this section with `ground_places`; if the roads can't be drawn it
  offers no watch.
  - *Who.* Somebody living whose role has the word guard, watch, watchman, constable, sheriff, marshal or patrol (whole
    words), and who is in a group, held as `_brokers` reads it. "Warden" isn't one: Aurelia has a warden of a gate's engine.
    In each settlement the group is the one with most such people there, the lowest id if two are level; its people of
    that kind, at most eight, are the watch.
  - *Where.* The row names a place, not a settlement: `staples.settlements(model)` gives it, the town itself or, for a
    district of a city, the first of its places. `law.row_for` finds a row by the place or by a settlement that is a
    place itself, so in a town one row covers every house, and in a district it covers only the place it names. There the
    draft writes one more row for each other place of the district where one of these guards works, at most four, all with the
    same people and group, as Vesper-9's two rows are written.
  - *The cells* are where the first of them works, if that is a place of the settlement, else the row's own place. All
    rows of a district name the same one.
  - *No court.* A group of World Forge's has members and no leader's field, so nothing in its lore says who would judge.
    The court is one choice in the editor, a place and a judge, and the warning above ("a jail and no court") says it is
    missing.
  - A row that the checks above refuse isn't offered. Tests: a town, a district of a city, and a world with no guard.
- *Everything else is the author's.* What an item covers and passes for, who calls at a place and who is held are
  written in the editor. Until then a generated world has the plain hood, bare-faced false names, hiding and
  listening. It has a law and cells if its author took the draft or wrote a watch, and hearings only if they also named
  a court.

**The shipped worlds.** Each gets two shared guarded facts in step 4 (Vesper-9 has no guarded fact at all today, so both
are new). Aurelia gets the court in step 5: the watch of `location:aurelia:starfall-village` has its captain, a group and
its cells, and lacks a court and a judge who isn't one of its guards. The files are `world.source.json` for the Market
Road, and `play-sections.json` for the two others, with `author_play_sections.py` for Aurelia; then the bundle is packed
again, with its checksum where one is kept.

## 18. What the narrator and the speakers are told

- **A speaker** gets the hero as they take them: the guise's name or none, its look, what this person knows of it. They
  are never told that it is false, nor that there is anything they don't know. `names.hero_as_known` is where it is
  done, since every line writer already goes through it; `unnamed` takes out the true name from what went on around
  them, as now. That isn't all a writer is told: the table below has the rest.
- **The narrator** gets both: "The hero goes as Tam Reeve, a porter; the foreman takes them for that." Its claims are
  checked as now: a line in which somebody fooled calls the hero by their true name is refused and written again.
- While hidden, the narrator is told that nobody there has seen the hero, and that nobody may speak to them.
- A look that ended `wary` is told as what the person shows, never as a number.
- What the hero is told of the court is code's list. The judge may not add a reason to it.

**What a speaker's writer is told of the hero, field by field.** `DialoguePlan.context()` and `scene_context` hand the writer some
twenty things about the hero, and each could give away what the speaker doesn't know, or make them speak of yesterday's
talk with somebody they have never met. For a speaker who takes the hero for somebody else:

| Field | What it holds then |
|---|---|
| `hero` | The guise's name or none, its look and the pronouns. No background |
| `stance` | By the guise's trust and standing (`trust_met`, section 7) |
| `remembers_of_hero` | Their memories of this guise (section 7) |
| `this_scene`, `earlier_with_them`, `mood` | Only exchanges whose `look` is the one they see now: a bare face's for a bare face, whatever name it gave. The choice is made inside `exchanges_shown`, which `scene_context` counts the mood from as well, so "they have been talking a while" isn't said of yesterday's talk with the hero |
| `memory_subjects` | The titles of their own quests only where they gave them to this `look`, as in `heros_quests` below |
| `right_now` | "Grieving, angry" only while they take the hero for the one they are angry with (section 7). The rest as today |
| `asked_what_they_want_from_life` | What they tell by the guise's trust (section 7) |
| `scene_so_far`, `just_happened` | Without the turns that have `told_guise`: the account of such a turn was written for the player, who knows. `told_cause` is left out in the same places |
| `past_trades_with_hero` | Trades with this `look` |
| `heros_quests` | Quests whose row has this `look` (section 16). Of any other they don't know that this is who has it |
| `gives_for_what_was_met` | What was met by this `look`. What they want first (`wants_first`) stands, whoever asks |
| `has_heard_of_the_hero` | What has reached them of the guise (section 9) |
| `between_them_and_the_hero`, `knows_of_the_heros_powers`, `expects_the_hero_sent_by` | Nothing. Whoever was announced to them was the hero, so a way that rests on being sent doesn't hold for Tam |
| `how_they_take_your_word_on_what_they_want` | By the guise's trust (section 7) |
| `how_the_hero_came_across`, `brushes_the_hero_off`, `what_these_words_do` | As today: they are about this very line |
| `what_has_become_of_them`, `news_to_tell`, `common_knowledge`, `joining_talk` | As today, but "the hero" in them is a third person: by name if the speaker knows that name, else "somebody". What a masked hero did to them is the masked stranger's, by the event's `look` |
| `also_may_add` | Only when both speakers take the hero for the same one. Otherwise the call writes the first one's line alone |

- A speaker who knows the hero gets the rows of the bare face and those of every look they have found out, by the rule for kin
  (section 7: `knows`, or `tied` where they live). One who knows and hasn't shown it is told the same, and that they keep it to
  themself; the *narrator* is told of them in the words it has for the fooled, or its text would give them away.
- `unnamed` runs whenever the name a speaker has isn't the true one (`dialogue._scene_as_known`), and not only when they have none.
  "The hero" stays the writer's neutral word for the one they are talking to.
- A line in which a fooled speaker says the hero's true name is refused, as the narrator's is, unless the plan gave them that
  name for a third person.
- A reply written ahead is thrown away when the hero changes their look, without new code: `hero` is in what it was written
  for (`_held_context`).
- One function per kind of row picks by look, so that a field can't be missed. A test lists every field of `context()` and of
  `scene_context` as "about the hero" or not, and each that is needs its row here; another lists who reads `dialogue.exchanges`
  and `trade.ledger`. The name's part comes in step 1, the looks' in step 2.

**What the screen shows.** `player_session_view` hands the browser a list of sections that doesn't have `intrigue`, and
stays so: the section says who was fooled. Each row below is built from it by a function of its own, as `_here` and
`_brokers` are, with its type in the web client and a test of the component.

| What | Where it is seen | What it says | What it keeps back | Step |
|---|---|---|---|---|
| `guise` | "Your character" and the status row | The look, the name in use, how it holds in words, what is wanted under it as far as the hero knows, and who has seen through it | Who was fooled, any chance, and somebody who knows and hasn't shown it: only rows with `told` are named | 1 the name, 2 the rest |
| `talk_to` | The card of a person who is here | "You have told them you are Tam", for everybody who was told a name, in the same words whether they believe it or not, until they show the hero that they know. The trust and the memories on the card stay the hero's own, as today | Whether they believe it, and what they think of Tam: a card that showed that trust for some and not for others would name the fooled. How they speak and what they do shows it, and so does a refusal of what only the hero may ask ("She only knows Tam", section 7) | 1 |
| The lore entry | The entry of a person the hero has met (`RpgLoreEntryPanel.tsx`): "how they take you" and "remembers" | As the card: the hero's own standing and memories (`shown_to_hero`, section 7) | As the card | 1 |
| `hidden` | The status row | "Hidden", and how well in words | Nothing: whoever sees the hero has found them (section 10) | 3 |
| `hearing` | A card of its own in "Your character", which shows nothing of the law today, and the current goals | The law, the day and hour, the charges, what the hero knows of the evidence, the bail, the moves left | Until it opens, whether somebody who saw it will say so. Always, whom they took the hero for (sections 13 and 16) | 5 |
| `captives` | The party's card for a companion, the current goals for others | "Held", by whom, the price, the last day if they were told it, and where: the place once `known`, before that what a power named (`told_as`) | The place while it isn't known; an authored captive the hero hasn't found or been told of | 6 |
| `help` | The current goals, while the hero is in the cells | Who came and what they brought | | 6 |

- **To type.** The reading of a line is also shown the ways out that can't be done now (a guise with nothing for one,
  a guise taken off, coming out of hiding), so such a line is refused with its reason and not read as another act
  (`moves.to_read`).
- **To click.** What can be done now is offered as the suggestion cards are (`session/turn/suggestions.py`): take the look
  off or put on one from the pack; come out of hiding, or strike; the moves before the court and at the hearing; pay,
  visit or free a captive who is here. A card is for what is certain to be allowed; what needs a roll says so. No card
  tells whether a guise would be believed.
- **The map.** `crime/places.mark` puts a padlock and "Restricted" on a place that is shut to the hero. It stays there
  whatever they wear: a map that opened to a porter's coat would say whom the coat fools before anybody has looked.

## 19. With the other plans

| Plan | What changes there |
|---|---|
| Crime and law | Identification can wait for a tie; a hearing; three offences; more ways out. Its section 8 lists a case's states and gains `acquitted` when step 5 is built |
| Building and places | A ruin gives cover to hide behind and has no door to be fooled at. A place that is shut has no keepers awake |
| Fight tactics | Striking from hiding sets the order of the fight; where everybody stands is that plan's, and it comes after |
| Professions | A trade's dress may be one the hero really knows. Knowing the craft makes a claim no easier here |
| Family | News to kin says whom they were told of: the hero, or a look. A look that turns out to be the hero's names old news once (section 7). A funeral needs one's own face |
| Party and romance | A guise wins no affection. An exclusive partner who knows the hero in a mask doesn't keep a courtship to themself |
| News and reputation | A word row can be about a guise; the hero's fame doesn't read it until tied |
| Undertakings | `finding.listen` gets easier from hiding. The members of one the hero has joined know them whatever they wear. Whoever was fooled and is stopped or threatened holds no grudge against the hero (section 7) |
| Delayed consequences | A tie found late is a fact that can wait, by that plan's own kinds. This one adds none |
| Conduct | True deeds count as before |
| Belief | Sanctuary holds for whoever is there, in any coat |
| Powers | A trail or a ward knows its user whatever they wear, and ties the coat to them (section 8, Q-954). A power that changes the face gives a made-up guise with its band; that belongs to powers' own list, later |
| Politics | Offices need one's own name. A coup's or war's captives stay there |
| NPC lives | A word on what somebody wants goes by the trust in whoever they take the hero for. People in guise of their own are left out: the engine has no "who does the hero take them for" |

## 20. Building it

| Step | What | Model gates |
|---|---|---|
| 1 | The `_INTRODUCES` fault; false names; `seen_as`; `taken`; speakers told the persona | intent, narration |
| 2 | Guises, looks, dress at doors; the law and word by guise; ties | intent, narration, latency |
| 3 | Hiding as a state; striking from hiding; following | intent |
| 4 | Listening from hiding; the guarded fact two people share; such facts drafted by World Forge and written in the shipped worlds | narration |
| 5 | The court; bail; other people's hearings; the watch in the editor's form; a court for Aurelia | intent, narration |
| 6 | The cells' new ways; visiting; freeing; captives; a companion taken | intent |
| 7 | World Forge's draft of a watch and its cells (Q-970) | none |

Each step is a release of its own. Steps 3 and 5 don't need 2, and 7 needs 5, whose warning says that a court is missing. A step has the screen's rows for it
(section 18), its fields in the editor and in the bundle (section 17), and its line in the test of `reported` (section
16): it isn't done with its rules alone. It ends with `npm --prefix web run api:generate`, the web tests of what it
changed and the web build, beside its unit tests, its mechanic's rows, its
rows in `rules-coverage.md`, its nodes on the system map, the playthrough suite, and the published-world golden, which
must not change where no world uses the new fields, but for the hood on the stalls (step 2).

Playthrough scenarios:

1. "My name is Tam" to a stranger: they call the hero Tam next day, `knows_hero_name` lacks them, and somebody who
   knows the hero isn't fooled.
2. Masked theft with one witness: the case is known and not identified; the standing doesn't move; the mask in the same
   street next day is a stop with the sum of that theft; the bare face isn't. The hero pays: the case is identified and
   paid, once, and the stolen goods go back. In a second run the hero breaks away: the case still has no name,
   `resisting` is known with the guise, and the goods are still in the pack.
3. The same, then the goods are sold to their owner: every case of that guise under that law is identified, once each.
4. A wanted hero in a guise passes a fooled guard; a second guard knows them; the arrest identifies the guise's cases.
5. A porter's coat opens the warehouse past the man who keeps it; the foreman who comes in later knows the hero; one
   `impersonation`, no trespass. At night, with nobody there awake, the same coat finds the lock shut. The map, asked at
   either hour, refuses and rolls nothing. In a second run the man who keeps it knows the hero: they stand outside, the
   turn is taken, and back within the hour the answer is the same without a roll. A quest with a step that asks the hero to reach
   the warehouse, and which doesn't list it among its own places (one that does lets the hero in by itself, `let_in`), is not
   done, no experience is given, and the place isn't among the visited; let in the next time, all three come once. In a
   third run they come by cab from two roads away and stand at the corner before the warehouse, the fare spent and
   the trip closed. In a fourth they have sneaked into the yard and are refused at its office: the visit to the yard goes on.
   Whoever says "I sneak in", in the coat, is not looked at at the door, on foot or by cab: the sneak is rolled. On a line that
   stops for the night on its way there, the coat put on in the morning changes nothing: they are asked whether to go in anyway.
   Where the way leads through a yard that is closed to them as well, they end before the yard.
6. Hidden; one person comes in and doesn't notice, a second does; what each was told differs.
7. A `never` fact shared by two people is heard from hiding, and is in no prompt before the roll was won.
8. Striking from hiding: the party acts before any foe, and the law sees an assault.
9. A hearing with nothing found on the hero: three points for two witnesses who report; one is bribed away, which leaves two; the
   speech comes out at `cost` and takes nothing off: a lesser finding, half the fine, one `OffenceSettled`. In a second run
   a candid carter and a friend of the hero's saw it: the card names both as people who saw it, two points are read out for the carter
   alone, and the friend can be called for the hero. In a third only the friend did, and the goods gave the hero away: three points, and no witness is read out.
10. Bail paid and the hearing missed: forfeited, `escape`, wanted.
11. A companion is taken after a flight, ransomed; the same, freed in secret; the same, left for 14 days.
12. A jailbreak in a watch coat: the prisoner is `sought`, the case is on the guise.
13. In one coat, "Tam" to the innkeeper and "Jory" to the carter: each uses their own name next day; said to both at
    once, the second name makes the first listener wary. The watch stops the coat for either name's crime.
14. A child is asked to come and live with "Tam": refused by the gate, no `kin` change, and the player is told why.
15. Following somebody onto a bare quay with people on it: they don't know they were followed, and the hero is in plain
    sight.
16. Two offences with two witnesses who report each; one witness saw both and is bribed away; one good speech: each offence stands at
    1, both are not proved. With the witness of only one of them away, that one stands at 1 and the other at 2.
17. In one turn a witness who saw through the coat reports it, and the goods of that act are recognised: one
    `OffenceIdentified` for each case, `recognized` for that one and `tied` for the look's others.
18. The hero waits in the cells for a hearing and the jail is lost: let go with their things, the case still open and not
    `served`. In a second run they had paid bail: it comes back.
19. A name said to a hall of 70 with 60 rows kept: 20 rows are new, and 60 are kept.
20. A campaign that uses none of it: the document has no `intrigue` key after 100 turns, and rolls are unchanged.
21. As "Tam", the hero asks a fooled priest for a rite, a fooled innkeeper for a room by the month and a fooled teacher
    for a lesson, by plans that name no person: each is refused by the gate and nothing is paid. A day's work goes on. The same hero follows a fooled person,
    hides from them and frees a fooled prisoner: all go on.
22. As "Tam" with a guise's trust of 15 and the hero's own at −30: their line's writer is told "friendly" or "neutral"
    by the 15, the warning about a robbery is judged by the 15, and the People tab shows the −30, the hero's own
    memories and "You have told them you are Tam". A second person was told the name, knows the hero and hasn't said so:
    their card has the same line.
23. A guarded talk is listened to and lost. Listening on, leaving and coming back the same day gives no second roll; the
    next day does.
24. Two laws hold open offences. The first arrests: its hearing names only its own. The second's stay open, and its
    arrest brings a second hearing.
25. A companion brings a key. The try fails: the companion is held until eight the next morning, no second asking works
    that day, and the document has no `help` row for them after, while `help_asked` still holds the day. The next day a
    second companion can be asked. One who says no uses up the day as well.
26. The party flees from bandits with a companion down, once with companions who can die and once without: taken in the
    first, wounded and with the party in the second.
27. An acquittal: the case is compacted within its days, isn't counted when the hero is next caught for the same kind,
    and a later witness of that act opens nothing.
28. A fight opened from hiding against an ambusher and a swift foe, with two companions, one of them stunned: hero, then
    the companion who can act, then the foes, and the same order in the second round.

29. Caught in the act in a mask by a guard who doesn't know the hero, with two witnesses who report later in the day: the
    arrest opens with the theft's sum. In a second run the second witness to report saw the hero change: the case is
    tied by `witness`, though the first saw only a mask.
30. A masked killing: the watch is hostile to the mask and offers no terms, and lets the bare face pass. Beaten, the hero
    waits for a hearing without bail; a lesser finding is 7 days, less those waited. The dead person's sister, who wasn't
    there, hears of it next day: she grieves, angry with the masked stranger, her card's trust stays, she swears no feud and
    puts no price on the hero. The hearing has tied the look: on the next day the regard falls, and the feud is rolled, once.
31. The hero escapes from the cells with a hearing set: it closes `dropped`, there is one `escape`, and the next arrest
    sets a new one. A try that fails adds no day and one point.
32. The party flees from four bandits with a companion down: three of them stay in the world. Right after the flight neither
    they nor the companion are present where the hero is, and the companion is in none of the hero's next fights and rests. They are
    at the nearest site then and the next day, and the price comes the next morning. It is paid, the hero leaves, and the day after the three
    are gone from the world and the row with them. From wolves, the companion waits where they fell. From the watch,
    they are free at eight the next morning. Over three days held a hireling is owed nothing, and doesn't leave; the card says
    "Held", and names the site from the morning of the message. A companion whose own story ends with them staying behind,
    while they are held, stays behind on the turn they are freed.
33. A masked theft is seen, and nothing more happens for 28 days: the mask is no longer stopped, the case goes cold at the
    next compaction, and nobody is charged. With the goods still in the pack the case stays open, and selling them to
    their owner on day 40 ties it.

34. A trespass in a mask, stopped and talked down to half, then paid: half is taken, the case is `paid` and has a name.
    In a second run the hero breaks away and confesses a week later: half is still what they owe. In a third it is a theft with
    the goods in the pack: base 5, goods worth 10, stopped for 5, talked down by 2. They pay 3, the goods go back, and nothing is left owing.
35. A hero wanted for a killing is stopped in a mask for a small theft: the watch asks for the theft's sum. They pay:
    no coin is taken, the watch knows the name and offers no terms. In a second run they bribe, and walk on unnamed.
36. Bare-faced, the hero confesses to thefts done in two masks: every case is identified by `confessed`, and the arrest
    opens with the sum of all.
37. Customs catches the hero in a guise for the second time: the case has the fine that customs worked out, what was
    paid is paid, and the rest is owed.
38. A part payment in a mask, then breaking away: `resisting` is the hero's by name. A theft in the same mask a week
    later under that law, seen by somebody it fools, is the hero's when it is reported; under another law it isn't.
39. In front of a guard a masked hero threatens a shopkeeper: the arrest opens with the threat's fine.
40. What the browser gets, over scenarios 1 to 39: no turn's report, line of the turn or view tells which of the people
    who were told a name believe it, who knows and hasn't shown it, whom the kin of somebody hurt blame, whether somebody who saw an act will report it (before the hearing opens), a
    companion's prison before the hero knows it (also not as `waiting_at`, as where the captors "leave for", when the
    hero asks for them by name, or on a quest's card), or an authored captive nobody spoke of. The one exception is a
    refusal under the gate or at a funeral ("She only knows Tam"): it tells it of the one who was asked, because the player
    has to learn why it stopped. A power that seeks the
    companion names the site, and from then on the card does too; when they are held in a house of a town it names the town, and no card
    or line names the house. A masked theft that a fooled witness reports two days later
    leaves nothing in that turn's report.
41. A masked theft in Aurelia is reported by two people it fooled. Next day a guard it fools stops the mask, and the hero goes
    quietly: the case is named `tied`, and at the hearing it stands at 3 for two witnesses, and not at 4. With one of them it is 2.
42. In a mask the hero steals before three people: one is fooled, one has seen through and says nothing, one says so. The outcome says of
    the first two, in the same words, that they think less of the masked stranger; their cards and their lore entries show the
    regard and memories they had, and no trace of the theft. The third's shows both. A week later the second talks to the bare-faced hero and lets them
    know: only then their trust on the card falls, and "The masked stranger was the hero" stands there. The first remembers
    a masked stranger, and their line's writer isn't told that it was the hero.
43. A masked hero attacks one person before another and later finishes somebody who had yielded: every memory of it is of the masked
    stranger. As "Tam" the hero gives a fooled swordsman a gift: asked later by the hero, bare-faced, to come along, the
    swordsman has no gift of theirs to remember.
44. The hero opens a gate to a siege where a law holds: the turn succeeds, the offence is named, and before the court it stands at 3.
45. A world of World Forge's, published without a draft: the hero can buy a hood, give a false name and hide; there is
    no hearing, and nothing says there is. With the draft taken, a watch, its cells and two people who share a secret
    are there, the release passes, and the editor warns that the law has no court. The author names one: there are
    hearings.
46. A masked theft in the last minutes before the witness's routine takes them home, and another across midnight: when the memory is
    written they are elsewhere. It is of the masked stranger, their trust in the hero doesn't move, and card and lore entry show nothing.
47. Masked, and then on the same day bare-faced, the hero attacks Ana. Her brother gets two pieces of news: he remembers both, and only the
    second costs the hero regard. Finishing a quest for Ana as Tam, he hears that Tam did her a good turn, and it stays Tam's. His card
    and the report are the same whether Ana, who gave it to Tam or was attacked in the mask, was fooled or has seen through it and says nothing.
48. As Tam the hero flirts with the exclusive partner, who is fooled: no affection, no stage, no line. Then with somebody else
    before them: nothing. In a mask the partner has seen through they do so again: the partner shows that they know, and it hurts them.
49. In a mask the hero steals from a merchant, and the next day bare-faced again: the merchant has two memories, one of the masked
    stranger and one of the hero. Overheard talk about a fight that Tam won says "Tam", and one who knows better doesn't tell it.
50. The hero kills somebody in a mask and nobody sees it: the kin hear that somebody killed them, not that the hero did.
51. Yesterday the bare-faced hero talked with a merchant, sold them a ring, took a quest from them and flirted. Today they come as Tam, in a
    coat the merchant doesn't see through: what the merchant's writer is told holds none of it, nor the hero's name or background. Next
    day in the same coat it holds the talk with Tam and only that. Bare-faced again it holds the first day's. When the
    merchant is talking with somebody who does know the hero and the hero joins them as Tam, the call writes only the line of
    the one spoken to.
52. Masked, the hero lies in wait for a thief of the world's and stops them: the thief, fooled, has no trouble about the hero and never
    begins a revenge. The same bare-faced: both, as today. The same in a mask the thief has seen through: the trouble is there, no line or
    report says so, and when the revenge begins the thief shows that they know.
53. The hero attacks Ana in one mask and on the same day in another: her brother gets two pieces of news, the second with `:2`, and no
    id names a look. For a killing in a mask, on the tenth day of his grief, the law ties the mask: from the next day his anger is at the hero, and the
    grief ends when it would have.
54. A masked hero comes to a funeral: refused, no time gone, nobody remembers them. Without the mask they attend.
55. In a mask the hero frees a captive: the captive's trust in the hero on the card doesn't move, the word is about a masked
    stranger, and the captive's sister gains no regard for the hero, also after the mask is tied. With a captive who has seen
    through the mask and says nothing, the report, the line, the card, the word and the sister's regard are the same.
56. Mara is in a plan and trusts the hero. Tam talks with her: she asks nobody in. One who has seen through Tam first shows
    that they know, and then asks the hero in.
57. Yesterday the hero asked a swordsman to come along, and he wants a ring for it. Tam gives him the ring: he doesn't join, and next
    day, asked by the bare-faced hero, the ask is still open and wants something. In the same mask a promotion at the broker's waits until the hero comes
    bare-faced, a main story's act isn't offered by a giver who is fooled, and the watch takes nothing for an unpaid loan until a
    guard sees who it is. Had the swordsman wanted coin, Tam's offer to pay is refused and the purse stays as it was.
58. Bare-faced, the hero takes a job from Ana and does it in a mask a day's walk away: Ana's regard, her memory and what her
    brother hears are about the hero. Given up from the log with the hood on, before her or far away, it costs the hero's own regard.
    The card then shows the same loss whether or not she sees through the hood.
    A job she gave to Tam and that is done bare-faced out of her sight earns Tam her trust; handed to her bare-faced, the hero, also when
    the same turn's tick sends her home. One of the world's opening quests, taken from Ana as Tam and done far away, is Tam's. One she
    offered to Tam and the bare-faced hero took from her is the hero's. When she has met another masked stranger since, that one gets no
    trust for what Tam did.
59. In a mask the hero, a member at a broker's, kills one of its group before two people it fooled: still a member, and no line
    says otherwise. When the law ties the mask they are expelled for good. In a world without a law they are expelled when one of the
    group who saw it finds the mask out and says so, and not while that one keeps it quiet. One who sees through it on the spot and
    says so gets them expelled in that turn.
61. A companion's own story is accepted in a mask. The companion leaves, and the quest is done far away: they thank the hero. A member
    takes an open job at the broker's as Tam: it is a stranger's job, brings no renown, and its client hears of Tam.
62. The hero told an innkeeper "Tam" and took a job from Ana, who never heard the name: it is the hero's. Ana, told "Tam", gave Tam a
    job and has since met a masked stranger: Tam's job, done far away, earns the hero nothing with her.
60. A quest's way takes Mara along once she is paid. The hero paid her yesterday and walks past her in a mask today: the ask stays
    met, and tomorrow, bare-faced, she comes.

The seeded names of the new rolls are their own, so no existing roll moves.

## 21. Out of scope

- People of the world in disguise, spies among the hero's friends, doubles.
- Love for a guise: nobody is courted, wed or won as Tam.
- Giving orders or making arrests in a false office.
- Blaming a named innocent, forged papers, blackmail with what was overheard.
- Lawyers as a trade, juries, appeals, laws the hero can change.
- Squares and lines of sight on the map: who can see the hero is by place, not by square.
- Prison life longer than the present 14 days.
- Freeing war's captives by hand.

## 22. Questions for the owner

The owner decided all of them on 2026-12-22, as recommended. Q-950 to Q-955 and Q-970 came up in review, after the
others were decided.

| Q | Question | Recommendation, taken |
|---|---|---|
| Q-901 | May a guise's crimes stay the guise's for good, if nothing ever ties them to the hero? | Yes. The case goes cold as an unnamed one does today |
| Q-902 | With a bare face in a town where nobody knows the hero, should a witness's report still name the hero, as now? | Yes, keep it. Changing it would make most early crime free |
| Q-903 | Does a guise earn a reputation of its own? | Yes, by the same rules, and it can be claimed later |
| Q-904 | What does being found out cost? | 15 trust, 5 if the hero says so first or the guise did them good |
| Q-905 | Does a false name alone count against honesty? | No. A claim that wins something does |
| Q-906 | Can a listening hero learn what an author marked `never`? | Yes, from hiding, at the higher difficulty. It is the only way short of a quest |
| Q-907 | Is a hearing forced for grave offences where a court exists? | Yes, from severity 3. Below that it is asked for |
| Q-908 | Can a court sentence the hero to death or banishment? | Not to death. Banishment may come later as a sentence for a killing |
| Q-909 | Does asking for a hearing and losing cost more? | Yes, a quarter more. Otherwise everybody always asks |
| Q-910 | Are companions taken captive when the party flees from people? | Yes, under the same setting that lets companions die. With it off nobody is ever left behind, as today |
| Q-911 | Can a captive die because the hero was slow? | Only where an author's quest says so, and the hero is told the day |
| Q-912 | Do quests taken under a false name count for the hero? | The quest does. The trust stays with the guise until it is tied, and ends then (section 7) |
| Q-913 | Should every world get a plain hood, or only worlds that write one? | Every world with a clothes seller: a mask is not a setting's detail |
| Q-914 | May the hero's party also be disguised? | They count as the hero's company: a guise is judged on the hero, and a companion whom the looker knows closely makes the look one column worse |
| Q-950 | Does a masked hero who breaks away from the watch stay unnamed? | Yes, with `resisting` known against the mask. Otherwise a mask is worth nothing once anybody stops it |
| Q-951 | Where a court exists, may the hero still pay in full at the stop for a grave offence? | Yes, except for a killing. It counts as pleading guilty |
| Q-952 | Is there bail for a killing? | No |
| Q-953 | How long is a masked stranger looked for? | 28 days from the day the case became known. No bounty is put on a mask |
| Q-954 | Do wards and trails of power name the hero, whatever they wear? | Yes: they know the working and not the coat. It is what a world with powers has against masks |
| Q-955 | When the watch stops a mask, does the hero's own record under that law count? | No, until the name comes out by paying, the cells or a guard who knows them. Otherwise the sum itself tells who it is |
| Q-970 | Should World Forge draft a watch and its cells for a world? | Yes, in the draft an author asks for in the editor, and as the last step. Until it is taken or written, a generated world has no law and no cells, as today. The court stays the author's to name: World Forge's lore doesn't say who judges |

## 23. How we know it works

A player who robs a place in a mask, is asked by the innkeeper whether they have heard of it, and later loses it all
because they sold the wrong ring, should be able to say afterwards what gave them away. If the answer is a dice roll
they never saw a reason for, it has failed.

## 24. What the build settled

Where the sections above left a choice, or the code asked for one. Each is what the branch does, and each can be changed.

**False names (sections 6, 7)**

- The false names of a bare face are found out one by one: learning that "Tam" was the hero says nothing of "Jory". A name that
  nobody believed was still given, so introducing oneself doesn't also tell that person the hero's own. Whoever grew wary
  of a name and is told the truth finds out only the last one they had believed, and only if they remember something of it.

**Hiding, following (sections 10, 11)**

- "Hide" is a choice of its own among the scene's stealth cards, also in an empty room. A bare sneak check with somebody awake
  there is the same rule.
- The hero comes out before an act that can't be done from hiding. If the act is then refused they stay hidden. Leaving without
  sneaking comes out first.
- `notice.cover` is 0 by day, so by day nobody hides while somebody looks on.
- In a private or restricted place, coming out or failing to hide makes the visit open (or guised), and those awake notice by
  crime's own rule. No `HeroHid` row is kept in a trespass.
- Being found hiding in public costs 2 trust once a day a person (`found_hiding`), kept in `intrigue.found`, which section 16
  doesn't list.
- Following "again" is another follow.

**Listening, and what two people keep back (section 12)**

- A lost roll on a guarded talk leaves the hiding place and the talk as they were. At band cost, everybody awake looks once.
- With an undertaking and a guarded talk between the same two, the undertaking is heard first. A guarded talk can't be joined.
- The roll for talk that is about and the explicit "listen" share the day's mark.
- World Forge lets one confidant (kin or the same group, the same place, grown) in on at most four kept facts.

**The court (section 13)**

- The finding's points are summed with a floor of 0. The day in court is a window of three hours, and the court rises after eight.
- A second put-off is a missed hearing. Bribery refused by a judge waits for the next arrest. Pleading, offence by offence, uses one
  of the four moves each.
- In the cells the play screen offers only the law's choices.
- A hearing put off because another law held the hero leaves a full day to come to it: those cells may be a day's walk away.
  It is put off too when they let the hero out less than a full day before it.
- A wait or a rest stops when the hearing is due. The road excuses nobody: a journey that ends after the court has risen is a
  missed hearing. A hero arrested again gets a paid bail back; one who runs from the cells has lost it.
- A judge who is held or sought can't judge, and a court without a judge counts as none. Aurelia's judge is Orik.
- Other people's hearings are read by the day's tick after the hearing's day. Speaking against somebody is the truth, for +2 and
  without a roll; speaking for them is `deceive` at 13. Nobody is heard who wears a look.

**The cells and those held (sections 14, 15)**

- Nobody held can be recruited or sells anything, and no opening scene places them away from where they are held.
- Whoever the hero is leading out slips away if the hero is jailed on the way. A law's own prisoner stays wanted.
- When somebody is taken a second time, the first captors leave where they stood, unless they are busy or are the new ones.
- Somebody unseen who dies in captivity or gets free by other means isn't reported to the player.
- A failed talk or a refused coin adds a day, as a failed escape does. Ways that need a turnkey aren't offered with none on duty.
- Speaking to a law's prisoner is the visit itself; no visit is stored.
- A masked rescue's word is never the hero's, even when the look is later tied to them.
- A fact-made captive comes from a one-time `captive` effect of a world fact, which section 15 names without a shape. It is
  refused if anybody holds them already.
- `intrigue.freed` keeps who was freed, so that a quest's `freed` step stays met if they die later. The key is an addition.
- A quest whose step asks only for the freedom of somebody who died fails.
- A chosen person who is led home can't be joined by a second: that one goes their own way.
- An unseen jailbreak is found by the law's guards or the household there. A guard who believes a "to be moved" claim reports the
  coat next morning at eight.

**The editor and World Forge (section 17)**

- A guard's work place is the `work` step of their written routine, and otherwise where the lore has them. Children are never guards.
- `licence` on a watch has no field in the form.

**Old campaigns (section 16)**

- The upgrade adds only the hood to a stall beside a clothes seller. Rebuilding the stalls would have cost them the shots that an
  inventor's or a world's own weapon put there.
