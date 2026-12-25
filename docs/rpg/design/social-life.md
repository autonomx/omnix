# Social life: who people know, whom they meet, and what they tell each other

Status: **fourth draft, 2026-12-20, after two forwarded suggestions, a forwarded review and an agent review against the
code (section 14), which counts every step as satisfied with its points in, as they are, and did again when it read all
three notes together; Q-699 to Q-707 decided by the owner as recommended; built on branch `rpg-lives`, on `main` since 2026-12-21 (section 8).** It is the note Q-698 asked
for (undertakings.md, section 15), and it is more than that question imagined.

[Undertakings](undertakings.md) are what people are trying to get done. This note is the rest of their lives together:
they know each other, they meet, they tell each other things, and they grow closer or fall out, whether or not the hero
is there. **Talk is only how the hero sees some of it.**

Come back to a town after a month: two traders have become friends. The smith has fallen out with a neighbour, and now
they don't stay in the same room. The guard spends his evenings at the tavern. Somebody's lost ring is common talk among
five people and unknown to the rest. The hero caused none of it.

Every number is a first value to tune, not an owner decision.

## 0. What the engine has today

| What | Where | What is missing |
|---|---|---|
| People's days | `rules/routines.py` | Days are short and never vary. In the three shipped worlds most named people use one or two places. Of 45 to 66 possible pairs in each, only 13 (The Market Road), 18 (Aurelia) and 9 (Vesper-9) are ever awake in one place. Two people in Vesper-9 never share one with anybody |
| Jobs | a person's `role`, a line of words | No rule knows whose work is where, at what hours, for whom or with whom. `chatter._trade` takes a shared word in two roles for something between them |
| Family | `rules/family/`, `kinship` | Complete for kin. Nothing for friends, workmates or rivals |
| What people are to each other | a person's `relationships` in the world's bundle | Words only ("an old friend who pays her tab"). No rule can read them and nothing changes them. `chatter.to_each_other` hands them to the writer |
| What they feel for the hero | trust, `rules/people_memory.py` | All of it is about the hero |
| Word | `rules/word/` | Public events travel between settlements. Once word is in a town everyone there has it: "there is no gossip within a town" |
| Services, festivals | `rules/belief/days.py` | Already bring people together on their days. Kept as they are |
| Homes | `routines.HOME` | Made people's homes are in no place, so nobody can be seen calling on them there |
| What people know | each person's `knowledge`, with `shares`: `freely`, `for_price`, `when_trusted`, `never` | Only what they tell the hero. The terms are an author's and stay theirs (section 6) |
| An older social simulation | `world/social/` | Reached only from the creator's preview. Not extended, as decided (Q-426, Q-443) |

## 1. Principles

- **Code decides who met, what came of it and who now knows what.** The model only writes words, and only when the hero
  can hear them.
- **Nothing is written down unless it changed something.** An ordinary chat leaves no record.
- **One place, one hour, and near enough to talk.** People tell each other things only when they are together (section
  4). Nobody knows something because the town does, public word aside.
- **How people feel about each other is never worked out from how they feel about the hero.**
- **Every consequence has the owner it has today.** Kin are family's, coin the economy's, crimes the law's, public word
  word's, troubles undertakings'.

## 2. Work, days and meetings

Each answers its own question, and only one of them is a schedule:

| | Answers | Whose |
|---|---|---|
| **Work** | what someone does, where, in which hours, for whom, with whom | `occupation.work_of`, a reading built in undertakings' first step (its section 3) |
| **The day** | where they are at any hour | `routines.whereabouts`, the only one that says so |
| **Meetings** | who sees whom beyond that | this note, section 4 |
| **Where their life is going** | what they want, what they can do, how they have changed | [NPC lives](npc-lives.md) |

Work gives people reasons, not friends:

- **Workmates** are those who work at one place for the same one, on whatever shifts. They have a `work` tie. Those on
  different shifts know each other and are hardly ever together.
- **Work that deals with people** brings errands: the smith's to whoever sells metal, the guard's to the inns on their
  round, anyone's to a healer. An errand is where they come to know each other (`business`, section 3).
- **The same trade isn't a tie.** Two smiths who never met are strangers with something to talk about. `_trade` goes on
  giving chatter a subject, and no longer counts as something between them.
- **A new job** (undertakings' `employment`, or a stall) changes whom someone works with from that day. The old tie
  stays, and fades like any other if nothing renews it.

## 3. Ties

A tie is what two people are to each other, kin aside. It has two parts: how they know each other, and warmth.

### How they know each other

Read from what is already true, or kept in the row when something made it so (marked *kept*). One or more of:

| Word | When |
|---|---|
| `household` | they live under one roof: the same written `household`, or asleep in one building. Three people who sleep in a place that is a whole town don't |
| `neighbour` | their homes are next to each other: at one place, or at two joined by a road of ten minutes or less in one settlement. Most made people's homes are in no place. Their settlement's households are then put in a ring by the campaign's seed, and the two beside each are its neighbours. People arrive in slices, so each slice has a ring of its own, and a household keeps its place in it for good, the dead included. Otherwise every newcomer would part two neighbours |
| `work` | workmates (section 2) |
| `teaching` | one teaches the other a trade. The teacher is `able` in it and needn't be a master. *Kept*, from the day lessons are agreed (npc-lives.md, section 4). Wanting to learn, or to teach, makes nobody a pupil. When the lessons end the word stays |
| `faith` | both keep the same creed's services at the same place, week after week (`observant` or more). Once at a wedding is nothing |
| `business` | *kept*, from an errand of one to the other: one in three makes it, by a seeded roll, so that nothing has to be counted |
| `outside_the_law` | *kept*, when a lawless undertaking of theirs ends |
| `regular` | they are awake in one close place (section 4) at the same hour by their daily rounds, and nothing above fits. Meetings don't count, since only today's are kept |

A person with none of these to another can still know them by name or by face. That question is
[undertakings](undertakings.md)' `acquaintance.knows` (its section 7), and a written tie is one of the things it reads.

### Warmth

One number for each side, -3 to 3: 3 close friend, 2 friend, 1 friendly, 0 they know each other, -1 cool, -2 at odds, -3
enemies. **The two sides are separate.** Elara can count Bran a close friend, and he her a useful acquaintance.

The first suggestion lists friend, close friend and rival as kinds of their own. They are warmth, so that a workmate can
become a friend and then a rival without changing kind.

- **Where it starts:** between -1 and 1 for each side, from the campaign's seed and the two people's bents
  (undertakings.md, section 4). It is always the bent, never the written profile, so nobody's feelings change because a
  profile was written later.
- **It moves** at most one step a week for each side, and only for a reason (section 5). One exception: a `make_peace`
  that ends mended, or peace the hero makes, brings each side that was below 0 up to 0.
- **It fades:** not renewed for 60 days, one step back towards where it started, for each side by itself. An author's
  fades to what the author wrote.

### What is stored

**Most ties are never stored. One is written only when something moved it,** or made it one of the *kept* words. Then
there is one row for the two, under both ids in order: the kept words, and for each side its warmth, what last moved it
and on which day.

- **A row goes only when both sides are back where they started** and it holds no kept word. Dropped any earlier, the
  tie would be worked out afresh, and someone who had made up could wake up an enemy.
- A person has at most 8 such rows, a campaign at most 200. **When there is no room, a new mild change (one step) isn't
  written,** and one of two steps or more, or a quarrel, takes the place of the row nearest its start. Never one that an
  open trouble rests on, and never an author's.
- Kept words alone fade too: after a year with nothing between the two, the word goes.

### What an author writes

A person's `ties` in the bundle: the other's id, how, and **this person's** warmth. Each side writes their own.

- **Only one side written:** the other's warmth starts as anyone's does, but not below 0 if the written one is above it.
- **The two disagree about how:** both count, since a tie can be several things.
- **Someone's id that isn't in the world** is refused when the world is checked.
- At most 8 a person. They are read from the world and cost no row until something moves them, and don't count against
  the 8 above. Nothing ever removes one. Events move its warmth like any other's.
- The shipped worlds' written `relationships` are given theirs by hand, about thirty lines in all. Where there is a
  written line and no number, warmth starts at 0, so that code never contradicts "an old friend".

## 4. Meetings

[Undertakings](undertakings.md) (section 3) brings the means, and this note adds no second set: a **reservation** for
one place and hour read by `routines.whereabouts`, the **way there and back** in it, and **one reading of which places
are open**. This note adds meetings with no plan behind them.

**Once a day, at its turn-over, each active settlement gets its meetings for that day:** one for every five named
adults there, 1 to 6. Settlements the hero isn't in get at most one each, and the world 20. Only today's are kept.

| Reason | Who | Where |
|---|---|---|
| `drink`, `meal` | friendly or closer; workmates after work | an inn, tavern or bar with somebody serving |
| `call` | kin, neighbours, friends; someone just robbed first (and someone ill, once other people's illness is recorded, disease-and-medicine.md) | at their home, if it is a place; else where they work |
| `errand` | anyone with a seller, a maker or a healer | that person's workplace, in its hours |
| `company` | two to four who know each other | a square, a well, a shrine with its keeper there, a club |

- **Hours come from people's free hours** (`work_of`), mostly the evening: never from work, a service, sleep, or an
  undertaking. Only an `errand` may be in the visitor's working hours, when it belongs to their work. Whoever is visited
  at their work needn't be free. A person has at most one a day, and not two days running.
- **Both walk there and back** in the time they have, within 30 minutes by open road. If no place does, there is no
  meeting. This is also why a meeting is always within one settlement or beside it.
- **A meeting ranks below** an undertaking's reservation and a creed's service, and above the daily round. If one of
  them is needed elsewhere when the hour comes, it is missed. An ordinary meeting isn't planned again. Anyone
  travelling, held, protected for a scene or moved by the story isn't chosen.
- **An author can mark someone `keeps_to_place`,** and they are only ever visited.
- **An ordinary meeting is never a step of anything.** Over a drink somebody may hear of a teacher or a place with room,
  and the tie makes them likelier to ask. The lesson, the hiring or the loan is an undertaking's, with its own hour.
- **Bad weather** keeps meetings indoors. **A festival or a service** replaces that evening's.

### Who is together

Sharing a place isn't always meeting. In Aurelia nearly everyone stands in "Starfall Village", which is one place for a
whole village. So two people are together when both are **awake at one place at the same minute, for half an hour or
more**, and:

- **in a close place** (what talk calls a `room`: a building, a venue, a camp), that is enough;
- **in the open** (a square, a street, a whole village), only if they came to meet, are kin or workmates there, or have
  a written tie. The others have merely been seen about.

Being at one place at different hours is nothing. Neither is a visit cut short by a service, an arrest or an
undertaking. The same test says who can tell whom something (section 6), whose warmth can move, and who becomes a
`regular`.

**People whose days put them together need no meeting.** Each day a settlement gets as many of these chance encounters
as it has meetings, so 6 at most. Each is drawn, not searched for: the seed picks a person, then an hour of their day,
then one of those together with them. If there is nobody, that draw is spent. A crowd of 120 costs no more than a room
of three.

### Keeping out of each other's way

People at odds (-2 or less on either side) don't choose each other. When a day brings both to one place in **the free
hours** of the one who likes the other less, and that person has somewhere else open that they go to anyway, they go
there. It is settled once, at the day's turn-over, from the two's daily rounds, and kept in `today` as a reservation
that ranks with ordinary meetings. One person's keeping away never sets off another's. Otherwise they stay: nobody
leaves work, a duty, a service or their own home over a dislike. The hero can see either one, as someone leaving, or as
two people on far sides of a room.

## 5. What comes of being together

For each meeting and each chance encounter, one seeded roll picks what happened. Character, warmth and open troubles
weigh it. **Character is the written profile's, or else the bent's, and nothing here adds anyone to `bents`:** in a year
that would be whole towns, and would change how they judge the hero's own crimes. **What changes is worked out for each
of the two**, so one may come away warmer and the other not:

| What | When it can | For the one it concerns | For the other |
|---|---|---|---|
| `chat` | always; by far the most common | nothing | nothing |
| `got_on` | they have something in common: a leaning, kin, a trade to talk over, or warm characters | +1 if they enjoyed it (their own character decides), up to 2 | the same, separately |
| `told` | one knows something worth telling (section 6) | now knows it | nothing |
| `helped` | one has an open trouble and the other is kind, or fond of them | the one helped: +1 | nothing |
| `argued` | a reason that exists, and one at -1 or less, or a hot temper | whoever was offended: -1 | -1 only if they took offence too |
| `made_up` | a quarrel, and one of them warm or a month gone | whoever forgives: to 0 | to 0 only if they forgive too |

- **Working side by side doesn't make friends by itself.** A chat moves nothing, and getting on stops at friend. Only
  help, or something gone through together, makes a close friend.
- `argued`, `helped` and `made_up` always name a reason that exists: a trouble, a debt, something learned, the same
  trade.
- **An argument becomes a `quarrel` trouble** when either side reaches -2, and it is that person's. It is settled when
  that person has made it up.
- **`helped` is a listening ear:** comfort, advice, a good word. It settles nothing that needs coin, goods, a search, a
  journey or a job, so `owes`, `short`, `missing`, `out_of_work` and `wants_away` stay open. It may talk someone round
  about a `quarrel` or `wants_out`, and that is then `answered`. Real help is undertakings' `help`.

**Off screen, nothing here costs coin, hurts anyone, begins a romance, breaks a family or ends a job.** Something that
big is an undertaking, and a trouble is how it begins.

So this feeds undertakings: a quarrel may become `revenge` or `make_peace`, a tie says who a burglar would ask to help,
who would teach, and who would lend a hand.

## 6. What people tell each other

**Public events keep travelling as word does today.** A battle, an election, the hero's deeds, "the market chest was
robbed": when word arrives, the town has it. Making every public event pass from mouth to mouth would undo a settled
design, and the player would mostly see people not knowing what everyone should.

**Private things pass from person to person.** They are what word never carries:

- someone's trouble (a debt, a quarrel, wanting out of their work);
- something seen: Lucho at the back of the counting house; two people together who don't usually meet;
- a tie: those two have fallen out;
- what somebody wants from life, once they have said so (npc-lives.md);
- what somebody told them.

| Field | Example |
|---|---|
| `about` | the trouble, step, act or tie, by id. The truth stays there |
| `what` | the one fact passed on, typed as undertakings' facts are |
| `from`, `first` | who told them, and who knew it first |
| `sure` | `saw`, `told`, `they_say` |
| `day` | when they learned it |
| `knows` | which details came through: the hour, the place, the name |

- **Who tells whom:** someone friendly or closer, or anyone at all when the teller's candour is 4 or more. A cautious
  person waits for a friend. One thing at a meeting.
- **What an author wrote stays on the author's terms.** A person's written `knowledge` is not gossip at all, whatever
  its `shares` says: it is for the hero to earn. Nothing here reads it or passes it on, so a `never` stays never and a
  fact with a price isn't given away over a drink. An author's *trouble* may carry the same word: `freely` is told as
  any is, `when_trusted` only to someone the teller counts a friend (2 or more), `for_price` and `never` to nobody.
  Without one, a trouble is `when_trusted`, or `freely` with a candour of 4 or more.
- **What is never told:** an author's secrets; what the hero confided in them; what would harm the teller, their kin or
  a close friend; anything about a child. An undertaking's member may let a fact slip to a *close* friend, and then that
  friend is one more person who has noticed (its `heat`).
- **An ambition is told as a trouble is:** to a friend, or to anyone by the candid. An author's `shares` on it rules as
  on a trouble, and without one an author's is told like anyone's. Only the wish itself, never the next step, an
  undertaking or a sum. It is kept **as what they said that day**. If they change their mind, whoever heard the old wish
  goes on believing it until told otherwise, and the row doesn't go with it.
- **It weakens on the way.** What one person saw, the next was told, and from the third on "they say". Each time after
  the first, a detail may drop out of `knows` (the hour, then the place, then the name). **It never turns into something
  untrue by itself.** Lies people tell on purpose come later.
- **It ends.** A person keeps at most 6 such things, for 30 days, or until the matter is settled or no longer on record.
- **When there is no room,** what goes first is a settled matter, then the oldest `they_say`, then the oldest `told`,
  then `saw`. Never one about an undertaking under way, an unsolved crime or an open trouble while anything else can go;
  if all are such, the new one isn't taken in. What a witness saw of a crime is safe either way, since the law keeps it
  with the act.

Three stores, and no fact is in two: what an author wrote (`knowledge`), what the hero was told (dialogue's
`known_facts`), and what people have lately seen or been told of each other (`heard`, here).

**The hero has `heard` rows like anyone,** up to 40, through the same `PrivateHeard`. That is the one record of what the
hero knows of people's ties, quarrels and troubles, and what their cards and the talk writer's rule (section 8) read.
Theirs last as long as the matter does.

**What reads it:**

- someone in an undertaking who asks about a thing (`ask_about`, `search`, `investigate`) gets an answer from people who
  really know it;
- the watch, when it asks: `they_say` is never evidence. It only tells them whom to ask next;
- doubts about the hero (undertakings.md, section 10) pass in the same way;
- talk the hero overhears, and what people say when asked about each other.

## 7. The town through the day

No new system. It is what meetings and existing days add up to, with one check: in a settlement of eight or more
named adults, the places with most people awake at eight, at noon and at nine in the evening shouldn't all be the same.
Taverns and squares fill in the evening, homes at night, shrines on their days.

**The town reacts** through readers that exist: the one robbed has a trouble; word goes about; friends call on them;
people tell what they saw. A new stall gets `errand` visits, and its keeper gets ties. Prices, shortages and the watch's
strength stay with the economy and politics. Nothing here moves them a second way.

## 8. What the hero sees

- **People doing things together:** "Bran is having a drink with Elara" in the room, the comings and goings and on the
  map. An undertaking's meeting looks exactly the same, in words from the same list (undertakings.md, section 14). Until
  now it would have stood out, so ordinary meetings also hide the others.
- **Someone leaving** when somebody they are at odds with comes in, or staying, and not looking over.
- **Talk.** The writer of ambient talk and of chatter is told only what **anyone in the room could see**: how the two
  know each other where it is plain (they work one counter), and a manner, from a short list in code ("easy with each
  other", "polite and no more", "stiff today"). **Not why.** The cause of a coolness, or a quarrel the hero never saw,
  goes to the writer only once the hero has learned of it. So it can't slip out in a casual line. What the author wrote
  of the two (`relationships`) goes as it does today, with everything withheld taken out. A private thing meant to be
  heard is picked by code and learned as any overheard fact is, in ambient talk alone: chatter still teaches nothing.
- **The person's card:** *Who they know*, with only what the hero has seen or been told, and from whom.
- **What the hero does about it:** speak for one to the other, bring the two together, take a side, or pass on what one
  said of the other: four moves of the person's card, for a quarrel or a wish for peace the hero knows of
  ([life-stories-next.md](life-stories-next.md), section 4).

## 9. Hero and gossip

What the hero does in public is word's already, with fame and reputation. **What the hero tells one person in confidence
stays with them** in this version. Someone may say they saw the hero with the captain, since that was there to be seen.

## 10. Settings

**People's social life:** On (default) or Off. Off makes no meetings, moves no ties and passes nothing on. The ties
written so far stay for talk to use. How busy a town is follows "What people are up to". People's ambitions is a switch
of its own, and neither changes the other.

## 11. Storage, owners and changes

- **A section `social`:** `ties` (200), `today` (the day's meetings, 20), `heard` (6 a person, 300 in all, by section
  6's order when full; the hero's 40 apart). Under 70 KB full, measured by one size gate together with undertakings' 60
  and npc-lives.md's 80.
- **Changes:** `MeetingsPlanned` (a day's), `TieMoved`, `PrivateHeard`; troubles through undertakings' own.
- **Files:** `rules/social/` with `ties.py`, `meetings.py`, `together.py`, `telling.py` and `view.py`. One new mechanic,
  `social`, with its rows in `MECHANIC_OWNERS`, `CHANGE_WRITES` and `rules-coverage.md`, and a system-map node.
- **Where it runs:** in the day's turn-over, on both sides of undertakings' part. First, what came of the day that ends;
  then undertakings' troubles and choosing, so that last night's quarrel can matter this morning; then the new day's
  meetings, in the hours that are left. No model call, ever. A meeting needs no cut of its own in the day. Looking back
  at an hour gone by, `whereabouts` would still put the party, and whoever is in the hero's scene, at the hero's place
  *now*. So it is asked with undertakings' "on the road" value for them (its section 11), and the party isn't drawn for
  chance encounters.
- **What leaves the server:** every change here is left out of a turn's report, but `PrivateHeard` when it is the
  hero's, by the same test as undertakings'. The payload test is one for both notes: with ties, meetings and private
  things the hero knows nothing of, it searches a turn's report, the map and the place, the state view, the Journal and
  every prompt, chatter's included.
- **An old campaign** gains empty parts in a new document version. Nothing is said to have happened before.

## 12. Build order

It needs undertakings' first step: real days (Q-707), work and free hours, reservations with their roads, which places
are open, who knows whom, troubles, bents, active settlements and the trimmed report.

1. **Ties.** Read, written and authored, with the hero's own `heard`; used at once by ambient talk, chatter and the
   person's card.
2. **Meetings** and what comes of them, except `told`. *A town that changes between visits.*
3. **Telling.** Private things, their weakening, and everything that reads them.
4. **What shows:** avoiding, calls on the robbed, and *Who they know* filled from what was told.

**Where this belongs among undertakings' steps** (Q-700): undertakings 1 to 5 first, then this note's steps 1 to 3, then
undertakings' later kinds, with [NPC lives](npc-lives.md) after the first group of them. What people tell of their
ambitions waits for its step 1. Finding work, collecting, investigating, courting and organizing all need to know who
knows whom and who has heard what.

**Step 1 as built (2026-12-20, branch `rpg-lives`).** Document version 65 (`session/upgrades/empty_parts.py`), the
`social` part (`foundation/state/social_book.py`) and one change, `TieMoved`, never sent. `rules/social/ties.py`: `how`
reads household, neighbours, workmates and one creed's services (observant or more, in one settlement) and the kept
words; `start` is the author's number, else -1 to 1 from the seed and the bent's warmth, raised to 0 where a written
line or the other's written warmth says so; `moved` keeps a side to a step a week, `faded` steps it back after 60 days
and lets a kept word go after a year; the caps make a mild change wait and let a quarrel take the mildest row's place,
never one an open trouble rests on or an author's. Chatter and talk lines are told how two plainly know each other and
their manner (`manner`); a tie makes a name in `acquaintance.knows`. The setting *People's social life* (on). Built
differently from the note: neighbours are a seeded **block** of a settlement's homes (by size, 2 to 16 blocks) rather
than a ring, so a newcomer only ever adds neighbours; one creed's services are taken as one settlement's; a road of ten
minutes between two homes isn't read. Not yet: `regular` (step 2's together-test), the person's card (step 4).

**Written ties (2026-12-21).** A person's `ties` reach a campaign from the world's lore row, as `kin` does. The world's
checks refuse more than eight, one with nobody of the world, with themselves or named twice, a word that isn't one, a
warmth outside -3 to 3, and a tie that says nothing; a person's public page never shows them. Vesper-9 has thirteen
pairs, each side its own row, resting only on what its lore says openly. Aurelia and The Market Road have none yet.

**Step 2 as built (2026-12-20).** `MeetingsPlanned` (never sent) keeps the day's meetings in `social.today`.
`rules/social/meetings.py` plans them at the turn-over, after undertakings have chosen: one for every five named
adults, 1 to 6, one where the hero isn't, 20 in the world; a person picked by the seed, then a reason (drink, meal, call,
errand, company) whose people exist, an hour all have free (steps and services taken out; the evening first; an errand
in the visitor's working hours too), and a place open then and within reach of both homes. Nobody meets two days
running, nobody at odds, and no one with the hero, protected, a child, held, hiding or moved. `routines.whereabouts` holds
them there below a step and a service, and a meeting's start turns even a scene's day. `rules/social/together.py`:
together is three looks fifteen minutes apart, awake at one place, a close one or the open with a reason; chance
encounters, as many as a settlement's meetings, drawn by person, hour and companion; what came of it one roll, with a
side moved at most once a day and each quarrel begun or settled once. `regular` joins `how` (daily rounds at one close
place). 100 days of the fixture world: 11.0 s, slowest day 0.15 s, coin balanced, 2 quarrels. Not yet: a meeting's own
walk there and back (people are at the place for its hours), a festival or a service taking the evening's place beyond
the hours a service holds, the town-through-the-day check (section 7), Vesper-9's evenings (scenario 9) on a real world.

**Step 3 as built (2026-12-20).** `PrivateHeard` (sent only when it is the hero's) keeps `social.heard`.
`rules/social/telling.py`: what a person knows worth telling is their own open trouble (first-hand), a quarrel they are
in, a step of someone else's plan they saw (`seen_by`), and what they were told; `told` passes one, best first, at a
meeting or encounter whose roll came up `told`. The openness rules, the never-told list (no child, no kin or close
friend, no plan of one's own, an author's `shares` on a trouble), the weakening (one detail may drop each time after the
first) and the room order are as section 6 says; `forgotten` runs in the day's first part. The watch's case
(`crime/others._pieces`) gains a `hearsay` piece for each who heard of the plan behind it, naming no one and saying who
told them. Not yet: an undertaking's `ask_about` and `search` answered from those who know, doubts passed this way, a
member letting a fact slip to a close friend (`heat`), and the hero's own rows (step 4, from ambient talk).

**Step 4 as built (2026-12-21).** What shows. `meetings.robbed`: someone who found a wrong done them by an act (a
theft, a spoiling) since yesterday is called on first, a `call` from kin, a friend or a neighbour at their home or work.
`meetings.keep_away`: of two at odds, the one who likes the other less, when their daily rounds would put both at one
place in that one's free hours (never their home), goes to another place of their own day open then, for those hours;
kept beside the day's meetings in `today.away` (`MeetingsPlanned.away`), read by `held_at` below them, and seen as
whatever they do there. One person's keeping away never sets off another's. The hero's own `heard` rows come from
ambient talk's new topic `private` (between `pair` and `small_talk`): what one local would tell another by
`telling.worth`, said as code writes it (`telling.statement`: short of coin, owes money, wants out of their work, holds
a wrong against someone, two fallen out; never a plan's step, which is undertakings' talk, nor one whose name has
dropped out), and kept by the hero one step weaker, marked overheard; the one told learns it as told (Q-737). *Who they know* on the person's card
(`rules/social/view.py`, the lore entry's `who_they_know`, the web's card): quarrels the hero heard of, with how they
know, then one roof or one counter among people the hero has met; what the hero heard of their troubles joins *Since you
met*. The talk-lines gate on the topic (2026-12-21, Haiku low): it first showed people naming
themselves in the third person, so one's own matter is now said as "I am short of coin" or "Archon Malrec and I have
fallen out" (`telling.statement`'s `by`), while what the hero is told of it stays in the third; then 5 of 5 private
matters and 41 of 45 plans written, 33 at the first call. Read one by one, 4 of the 45 had someone speak of themselves by
name, so the check refuses that now (chatter's own rule), a name a line merely opens with is dropped, and the prompt
(`rpg.talk_lines` 5) says who says each line to whom. Two runs since: 39 and 34 of 45, private matters 5 and 4 of 5,
nobody shown naming themselves; what still fails is mostly a number or a time nobody gave. Not yet: a festival or a service taking the evening's place.

### Gates

The RPG suites, the playthrough suite and the published-world golden; the payload test with ties, meetings and private
things in place; the size gate; the turn overhead gate on a 30-day journey with every settlement active. Ambient talk's
and chatter's model gates at step 1, since their prompts change.

**A 200-day run of each shipped world must show:** nobody in two places; nobody kept from work, sleep or a service; no
warmth moved more than once a week; every quarrel with a reason; no private thing known to anyone who wasn't with
someone who knew it; no secret or confidence passed on; nobody at a meeting they couldn't have walked to; every cap
kept; no coin moved and no debt paid by anything here; the same run twice giving the same campaign.

**It also reports:** pairs who ever meet, hoped for over half in a town (from 20 to 29 in 100 today, 14 in Vesper-9);
friends and quarrels made and ended, and whether a town slowly drifts all warm or all cold; how far a private thing
travels.

### Scenarios (scripted model)

1. Two people friendly with each other have a drink while the hero is in another town. No words, no model call, and
   nothing written down.
2. The hero walks in on it: they are there together, and the talk knows they are friends.
3. Two argue twice in a fortnight: at odds, with a quarrel on record. The next week one leaves when the other comes in.
4. One of them has cooled a month later: made up, and their talk says so.
5. Someone saw Lucho by the counting house. They tell a friend, and the friend tells another, who can only say that
   "they say someone was about". A person who met none of them knows nothing.
6. The watch asks the third of them, and is sent to the second. It isn't evidence until the first is asked.
7. Someone knows a secret their author wrote, and something the hero confided. Neither is ever passed on.
8. A public event reaches the town: everybody knows it, as today.
9. Vesper-9, where everyone stands in one place all day: people now meet in the evenings, and are back by nine.
10. Someone robbed is called on by kin first, then a friend.
11. Two with "an old friend" written and no number don't start out cool.
12. Social life off: days are exactly as they are today.
13. Two smiths in one town who have never been in one place have no tie. Errands to one seller sooner or
    later make a `business` tie with the seller, and none with the other smith.
14. A porter changes work: new workmates from that day, and the old friend still a friend.
15. Two who work one shop on different shifts are workmates, and aren't counted together.
16. Twelve people stand in one village all day: nobody becomes a regular of anybody by it, and nothing private gets
    round.
17. An evening's drink is arranged, and one of the two has a step of an undertaking that evening: the step is done, the
    drink is missed.
18. A person's `never` fact, and one for a price, are never known to anybody else, close friends included.
19. One takes offence and the other doesn't notice: one side cools. A month on, that side forgives.
20. Someone who owes forty coins is comforted: they think better of their friend, and owe forty coins.
21. Two enemies who work at one forge both go to work. In the evening one of them drinks elsewhere.
22. A profile is written for someone the hero just met: nobody's warmth changes.
23. The hero is in the room with two people who fell out last night. They are stiff with each other, and no prompt says
    why.
24. The hero waits an evening at the tavern: those who meet there come and go, and nothing says who will come.
25. Two who were enemies make up. Sixty days on, and again after their row is gone, neither has jumped back to dislike.
26. A town's second slice of people arrives: nobody's neighbours change.
27. A person with eight ties falls out badly with a ninth: it is kept, and the mildest makes room.
28. (With NPC lives) Two with one trade who never taught each other have no `teaching` tie. A friend's introduction gets
    somebody to a teacher's door. The teacher may still say no.

## 13. Owner questions

All decided by the owner on 2026-12-20, each as recommended ("accept all recommended"; on Q-707, "i agree with
recommendations").

| Id | Question | Decided |
|---|---|---|
| Q-699 | **Should people have a social life of their own**, as a layer beside undertakings? | Yes. Undertakings give people something to do. This gives them each other |
| Q-700 | **When is it built?** Q-698 said ordinary meetings come last | After undertakings' steps 1 to 5, and **before** their later kinds, most of which need to know who knows whom. This changes the "last" of Q-698 |
| Q-701 | **May code decide who likes whom** where the author wrote nothing? | Yes, mildly (cool to friendly), from the campaign's seed and their characters. Anything stronger has to be written or to happen |
| Q-702 | **Does gossip replace word within a town?** | No. Public events stay known to the whole town, as decided for news. Only private things pass from person to person |
| Q-703 | **Can what people say be wrong?** | It can lose detail and certainty on the way, never turn false by itself. Lies come later |
| Q-704 | **May the game add an evening's visit to days an author wrote?** | Yes, only in people's free hours, and an author can mark someone `keeps_to_place`. Otherwise most people in the shipped worlds never meet |
| Q-705 | **What may happen between people while the hero is away?** | Friendship, quarrels, small help, making up. Never harm, coin, romance, or an end to a family or a job. Those need an undertaking |
| Q-706 | **May someone repeat what the hero told them in confidence?** | Not in this version |
| Q-707 | **Should the shipped worlds' people be given real days** where the author wrote one step for all 24 hours (eleven in Vesper-9, five in The Market Road)? | Yes, by hand, with work, evenings and sleep. Until then the rules guess the hours, and such a person never sleeps, so a burglar or the hero finds them awake at three in the morning. It is the first thing in undertakings' step 1 |
| Q-737 | **When the hero overhears one local tell another a private thing, does the listener come to know it too?** Before, only the hero's knowledge changed, so the same pair could tell it again later and the world's record disagreed with what the hero watched. | **Yes** (owner, 2026-12-21): the listener gains it as told, one step weaker (`telling.heard`, bounded by their room), so it is never told to them twice. **Built** (`ambient_talk._hearing`) |

## 14. The suggestions this came from (2026-12-20)

**The first,** forwarded by the owner: a layer for social life, with meetings, ties between people, gossip, a daily
rhythm, everyday interactions with consequences, a town that reacts, and continuity between visits.

**Taken:** the layer itself and its own note; meetings without the hero; sparse ties, apart from how people feel about
the hero; physical closeness for telling; no words written that nobody hears; and building it before the later kinds
(Q-700).

**Changed, and why:**

| It suggested | Here |
|---|---|
| Eight kinds of relationship | How they know each other, and warmth (section 3) |
| All news passed from person to person | Only private things (section 6, Q-702) |
| Stories distorted as they spread, and lies | They weaken but don't turn false. Lies later (Q-703) |
| Meetings first, ties second | Ties first: meetings are chosen by them |
| A greeting, a favour, flirting, teaching as events of their own | A greeting changes nothing, so it isn't recorded. Courting and teaching are undertakings' kinds. Favours wait (section 15) |
| Shops, shortages and the watch reacting | They do already, through the economy, politics and word |
| Market days | Not here: they would be the economy's |

**The second,** on jobs: work and daily rounds should work together without becoming two schedules, and the same trade
doesn't mean two people know each other. Both are taken (section 2). It asks for a full record of everyone's job,
employer, hours, workmates and status. Here that is worked out from what is already written, and only a change of job
is stored.

**A forwarded review of this note and undertakings.md together:** approve the direction, revise before building. What it
says of the code was checked there, and this draft is the answer.

| It found | What was done |
|---|---|
| Meetings that put people somewhere without a way there; no source for which places are open | One mechanism for both notes (undertakings.md, section 3) |
| Sharing a place taken for meeting, above all where one place is a whole village | Section 4, *Who is together* |
| An author's terms on what a person tells could be overridden | Section 6: written knowledge isn't gossip at all |
| Chance encounters undefined and unbounded | Section 4: half an hour at the same minute; drawn, 6 at most |
| `household` missing, `neighbour` really meaning "colleague", `faith` too easy | Section 3 |
| Whose warmth changes; every chat making friends | Section 5: each side by itself; a chat moves nothing |
| `helped` could pay a debt | Section 5 |
| Avoiding someone could empty a forge | Section 4: free hours only, with somewhere else to go |
| How two written sides combine; whether a later profile changes feelings | Section 3 |
| What is dropped when the store is full | Section 6 |
| The talk writer would have been told of quarrels the hero never saw | Section 8: what anyone could see, and never why |
| Yesterday's quarrel came too late for today's choice | Section 11 |

**Two things were done another way.** It asks for a match, between two people, to a fact's `when_trusted`. Written facts
aren't passed on at all, so only an author's trouble needs one. And it asks that a visible meeting divide the day as a
burglary does; meetings are asked for at their own minute instead, which costs a long journey nothing.

**An agent review against the code,** of the third draft: not satisfied as written, six medium points and a few low,
each small, and every step satisfied with them in. All taken:

| It found | What was done |
|---|---|
| A row dropped when full, or faded to 0, made someone's feelings jump | Section 3: fading goes back to the start, and only then does a row go |
| `regular`, `business` and `outside_the_law` had nothing to be read from | Section 3: kept words, and `regular` from daily rounds alone |
| Nothing recorded what the hero knows of people's ties | Section 6: the hero's own `heard`, from step 1 |
| Outcomes would have put whole towns into `bents` | Section 5 |
| A thing told couldn't say which detail was lost, or outlived what it was about | Section 6 |
| Keeping out of each other's way moved people outside the one order | Section 4 |
| **Low:** words that gave an undertaking's meeting away, neighbours parted by newcomers, looking back at midnight, the ill, whom one can call on | Sections 3, 4, 8, 11 |

**Forwarded amendments for NPC lives:** taken where they added something (the `teaching` tie, an ordinary meeting is no
lesson, ambitions as something told, separate switches, one size gate). The rest this note said already, or NPC lives
says for itself.

The agent also measured that on roads and daily rounds alone every pair in Market Square, Starfall and two of Vesper-9's
districts could meet, and 4 in 10 in Frost Haven, where three of the five live three hours out.

## 15. Out of scope

- Romance, affairs and weddings between the world's people (undertakings' `courtship`, with family's note).
- Lies told on purpose, slander, and favours owed.
- Private things travelling between settlements, or by letter.
- People moving home (undertakings' `relocate`).
- Groups with a life of their own: clubs, gangs, circles of friends.
- Companions' own friendships away from the hero.
