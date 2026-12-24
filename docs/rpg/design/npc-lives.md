# NPC lives: what people want from life, and how they change

Status: **sixth draft, 2026-12-20, after four forwarded reviews and an agent review of all three notes against the code
(section 13), their points taken; Q-708 to Q-716 decided by the owner as recommended (2026-12-20). Built on branch
`rpg-lives`, on `main` since 2026-12-21 (section 11 says what each step has).** The
owner asked: "can npcs grow? as in have aspirations, goals, dreams, work towards somethig?", with a forwarded suggestion
(section 13).

Third of three notes. [Undertakings](undertakings.md) are what people are doing now. [Social life](social-life.md) is
whom they have. This note is **where their lives are going**. Without it people only answer trouble. With it they also
want something, and some of them get it.

Elara works for a smith and would like a place of her own. She learns, saves, falls out with him, and opens a stall. A
year on somebody is learning from her. The hero may have paid for the stall, caused the quarrel, or never met her.

Every number is a first value to tune, not an owner decision.

## 0. What the engine has today

| What | Where | What is missing |
|---|---|---|
| People's goals | a routine's `goals`, up to 12 **beats** each | In the shipped worlds everyone with a routine has goals, 33 people in all. In Aurelia and The Market Road not one goal has a beat, so nobody ever gets nearer. Vesper-9's eleven have one beat each, written beforehand. They colour what people say (`dialogue/plan._goals`), and no more |
| What they want, in words | a profile's `wants`, written by the model once someone has been with the hero | A sentence. No rule can read it, and it never changes |
| Pairing, weddings, births, deaths of age | `rules/family/lives.py`, by the **World lives** setting (On in a new game, Off in a campaign from before it) | Complete for family. Nothing about work, trade or ambition |
| Work | a person's `role`, a line of words matched by about twenty rules (who keeps a forge, who buys stolen goods, who lends) | It never changes. Nothing records a job somebody has taken since, and those rules, the description and the card would have to agree on it |
| Skill at a trade | nothing. Companions grow (`party/growth.py`), nobody else does | Who could teach, and who has learned |
| Offices | `rules/politics/succession.py` | Who holds one changes. Nobody *wants* one |
| Coming back to a town | `visited_locations`, a list of places | When the hero was last there, and what they had known of people then |

**The wishes are already there as words.** Brindle wants to "earn a guild rank" and "pay off goblin patent collectors",
Orik to "teach honest craft", Ines to "earn enough to buy her sister's debt back from Helix".

## 1. Principles

- **A direction, not a script.** An aspiration says what would count as getting there. Nobody writes the way.
- **Nearer only by what happened.** There is no percentage. How far someone has come is read from the world: they can do
  the trade or they can't, the stall stands or it doesn't. What is lost really is lost.
- **Two records, not three.** The suggestion has aspiration, goal and undertaking. The middle one is worked out: it is
  the first thing still missing. So it can never disagree with the other two.
- **Failing changes a direction.** It doesn't only end one.
- **What is already a trouble isn't an aspiration as well.** A debt, a quarrel still open or someone missing is a
  trouble, with undertakings to answer it.
- **Most people are content, and that is a life too.** A town where everybody is on the way up is as false as one where
  nobody is, and the player would stop recognising it.
- **Each consequence keeps its owner:** work and stalls undertakings' and the economy's, families family's, offices
  politics', quarrels social life's.
- **No model call for what the hero isn't there to hear.**

## 2. Aspirations

**Being content is having none.** It isn't recorded and isn't reached. A content person still has troubles, and still
answers them. Everyone else has one, from a closed list, so that code can tell when it is reached:

| Aspiration | Reached when | What is needed, in order | By which undertaking |
|---|---|---|---|
| `learn_trade` | they are `able` in the trade it names (section 4) | somebody to teach it; 30 days of practice | `learn` |
| `better_work` | 30 days on which they really did other work that is **better in the one way named at the start**, which never changes: `trade` (one they are able in), `away_from` (a named person they are at odds with) or `evenings_free` (no work after six) | a place with room that is better in that way; `able`, where it asks for it | `employment`, after `learn` if need be |
| `own_place` | one stall of theirs has **passed its second 30-day look** (undertakings.md, section 5). A second one starts from nothing | `able` to keep it; the sum; a pitch | `learn`, then `venture`, which raises the sum |
| `pass_it_on` | a pupil of theirs is `able` | being `able`; somebody who wants to learn it | `learn`, from the other side |
| `make_peace` | they **made it up** with one named person (the undertaking ended `mended`), and neither side is below 0 | a go-between both can bear | `make_peace`, for an old coolness that is nobody's open trouble |

**Two from the first draft are gone, `out_of_debt` and `find_someone`.** Both are troubles (`owes`, `missing`), troubles
come first, and a second record of the same wish could only disagree with the first. A debt also moves nothing between
two people of one town, whose coin is one account, so "I paid it off at last" would be an empty thing to live for until
people have purses.

**Coolness that fades by itself isn't peace made.** If time alone has brought both sides back to 0, the wish ends
`given_up`, with `passed` as its cause. Nobody says they made it up.

**Who already trades from a place** (a provider, 14 of the shipped worlds' people) has a place of their own, so they
never want `own_place`. They aren't given `better_work` either. That is a limit of this version and no claim about
people: nobody can hand over a business yet (section 5). The world check refuses either as an author's mark on them.

**Later, each when its owner can carry it:** `belong` (a guild's grade), `office` and `a_cause` (politics), `a_family`
(World lives), `somewhere_else` (`relocate`), `mastery` (section 4), `wealth` (purses), `be_forgiven`.

**Aspirations add no new kind of undertaking.** One begun for an aspiration has its id in `why`, and the need it
answers.

### What is kept

A section `aspirations`, with **one row a person**, and only for those whose aspiration somebody has acted on or been
told. When one ends and another begins, the row is the same: the new one takes its place under a new id, and the old one
goes into `past`.

| Field | Example |
|---|---|
| `id` | from the campaign, the person and a number; never reused. `why`, and what people have heard, point to it |
| `wants`, `of` | `better_work`, `{away_from: npc:bran}`. **Typed by its kind**, as an undertaking's `aim` is: a trade, a person, a group of goods, a way of being better |
| `because` | an author, `nature`, or the event that made them want it |
| `since` | the day |
| `state` | `pursued`, `set_aside` (until a day), `reached`, `given_up`, `unfulfilled` (they died) |
| `tried` | the ways that failed, at most 6: the need (`teacher`), with whom or where, the cause (`refused`), the day, and the undertaking's id. Enough to decide by once the undertaking is forgotten. Two failures already end or turn a pursuit (section 6), so six is never reached; were it, the aspiration would be given up and nothing forgotten |
| `worked` | for `better_work`: the days done in this job. It counts only while the job is still better in the way named, and starts again with another job or another aspiration |
| `past` | their last 6 turns in life: the aspiration's id, its kind and what it was of, what became of it, the day, and through which event. So an old undertaking, something heard and the hero's card can all still name it |

Someone with no row has the aspiration section 3 gives them, the same each time it is asked. **What it is *of* is
settled when the row is written,** since only then is there a teacher, a price or a quarrel to look at:

| Aspiration | Of | Where it comes from |
|---|---|---|
| `learn_trade` | a trade somebody in their settlement is `able` in and they aren't, most likely one whose owner wants to `pass_it_on` | nature, weight 40 |
| `own_place` | a group of goods that has no new stall there yet: one they could sell, or else one of a trade taught in their settlement | nature, weight 25; then `learn_trade` reached |
| `better_work` | `evenings_free` | nature, weight 20 |
| | `trade`, the one they have just learned, if their work isn't of that trade already | `learn_trade` reached |
| | `away_from`, whoever runs their workplace | they have fallen out (-2 or worse), or `wronged` them |
| `pass_it_on` | their own trade | nature, weight 15, and 30 for an elder; then `own_place` reached |
| `make_peace` | the other person | a `quarrel` that ended unmended, or an author |

**How nature chooses,** in two draws from the seed:

1. whether they want anything at all: four adults in ten (Q-709);
2. if so, which, by the weights above among the kinds that can be theirs. The draws never change. Which kinds are open
   to them is read on the day the row is written, so a teacher who came or died before anyone knew of the wish can
   change it, unseen:

| Kind | Only for someone who |
|---|---|
| `learn_trade` | isn't yet `able` in every trade taught where they live |
| `own_place` | keeps no counter |
| `better_work`, `evenings_free` | keeps no counter, and works after six |
| `pass_it_on` | is `able` in a trade |

With none that can be theirs, they are content. `make_peace`, `away_from` and `trade` never come from nature: section 6
says when they come.

**What it is of waits for the row.** The row is written when section 3 says, the first time they act on it or tell
anyone, and its `of` is chosen then by the seed, by the purpose and the person, from what there is that day. While there
is nothing for it to be of (no teacher, no group of goods to sell, no taught trade to begin from), the wish isn't told
and leads to nothing.

## 3. Where one comes from

The first that fits:

1. **What has happened to them** (a row).
2. **An author's mark.** A goal in the bundle may carry `aspires`, one of the list above, and what it is `of`. The
   shipped worlds' goals are marked by hand where one fits: Orik's teaching is `pass_it_on`. **Most don't fit and stay
   words.** "Open a permanent gate to Earth" is the main story's, and "keep the inn full" is contentment. What Ines owes
   for her sister is an author's trouble. An author may also write `aspires: none`. **A goal has `aspires` or beats,
   never both,** and the world check refuses one that has: two things would be moving it. At most one goal of a person
   may be marked. A mark may carry `shares`, `freely`, `when_trusted` or `never`, in the words an author's facts have.
   Without it, theirs is told as anyone's is (section 8): being written by an author doesn't make it a secret.
3. **Their nature:** worked out from the campaign's seed, their bent (undertakings.md, section 4), and the age and the
   work **they came into the campaign with**: the written `role`, never a later job, and their age on its first day. A
   birthday or a new job can't change what they had always wanted. Four in ten adults want something. Someone under 25
   is twice as likely to want a trade or better work, and an elder to pass theirs on. Whoever has no `born`, as nobody
   in the shipped worlds has, counts as neither.

**Whose author said nothing about it has none** (Q-711): someone an author wrote, with goals, none of them marked.
**This means only goals written in the world at launch, for a person without `made`.** Made people get goals from code
and the model as the hero gets to know them: a job they would pay for (`hire`), the two that deepening adds at the first
real talk, the game master's. None of those counts, or everyone the hero talked to would lose what they wanted at that
very moment. World Forge is asked for the mark with each goal it writes. In a world forged before that, authored people
have none.

**It is fixed, in a row, from the moment it matters:** when they first act on it, or anybody is first told of it.

**The profile isn't asked.** Earlier drafts gave it a field, `aspires`. Nature answers for everyone already, the hero
would see no difference, and it would have gone wrong twice: the store keeps one extension a person for good, so whoever
was extended before would be asked again and again and refused each time; and a `wants` written together with an
ambition gives it away in prose. `wants` stays what it is, a sentence about who they are. Once the hero knows of an
aspiration, what is told of that person has its own line too, and where the two differ the line is what they are doing.

**What the world needs:** `NpcGoal` gains `aspires` with its typed `of` and `shares`, left out of the document when
unset, as `hire` is, and copied at launch.

**Never anyone** on undertakings' list of those not to be picked: minors, companions and the hero's partner or kin, the
main story's cast, people in office, brokers' keepers, the watch, whoever is marked `settled`. A child gets theirs on
coming of age. **When someone dies,** of whatever cause, their aspiration ends `unfulfilled`: neither given up nor
reached. The day's turn-over finds it by the person being dead, so no way of dying is missed.

## 4. A trade, and how well

**A job isn't a trade.** Work says what someone does all day (`occupation.work_of`). A trade is what they can do:
selling cloth doesn't make a weaver. Trades are a closed list in code, tied to the market's own fourteen groups of
goods:

| Trade | What it makes |
|---|---|
| `shopkeeping` | nothing. It sells any group |
| `smithing` | metal, tools, arms, armour |
| `weaving` | cloth |
| `carpentry` | timber |
| `masonry` | stone |
| `husbandry` | livestock |
| `cooking` | food, drink |
| `healing` | medicine |
| `fine_work` | luxury |
| `guarding` | nothing |

Fuel and materials are only sold. A world may give each its own name ("ripperdoc" for `healing`). Code goes by the id.

Three steps and no levels: `learning`, `able`, `master`.

### What someone can do to begin with

The first that fits:

1. the author's `trades` on the person, at most 3 of `{trade, level}`, the level optional. By hand for the shipped
   worlds;
2. **for someone made, code reads it from the `job` their maker gave them**, by a closed table of words for each trade,
   as a station's keepers are found today (`STATION_KEEPERS`). The maker isn't asked for anything new. A town's people
   are made once for a world and kept, so a new question would never reach the towns that exist;
3. anyone else has **no trade the game knows**. Nobody an author wrote is given one from the words of their role:
   `trades` is for saying it.

**Besides that, whoever trades from a place is `able` in `shopkeeping`,** and in a craft only where their own job names
it by the same table of words (a smith, not "a seller of tools"), authored or made, since that is what they live by. A
town's only smith is never a learner. **Selling a group's goods never makes anyone able to make them.**

For everyone else, a level not given is drawn by the seed, `learning` or `able` and never `master`, and age only moves
the odds: `able` for half of those at twenty, nine in ten at forty. A nineteen-year-old can be good and a man of forty
new to it.

### Learning one

| | |
|---|---|
| **Who can** | anyone `able` in it |
| **Who is free to** | with fewer than two pupils, and an hour both can keep. A pupil has one teacher |
| **Who will** | never someone who feels below 0 towards this pupil. Otherwise: what their author wrote (`teaches`: `anyone`, `friends` or `nobody`); else whoever wants to `pass_it_on`, or feels 1 or more towards the pupil, or has a warmth of 4 or more. Everyone else says no. How plainly someone speaks has nothing to do with it |
| **The arrangement** | made by a `learn` undertaking, which finds the teacher, asks, and ends when they agree. Thirty days of practice as one undertaking would fill a small town's two places for months |
| **What it leaves** | a `lessons` row: teacher, pupil, trade, where, at which hour and **on which days of the week** (three to six, as both are free), `days` so far, the last one. With social life on, a `teaching` tie comes of it. Every rule here reads the row and never the tie |
| **A day of practice** | an hour's lesson, or two hours together at work **of that trade**, with both of them there by `whereabouts` **for the whole of it**: two who work one place in different shifts don't count. Only for a pair with a row, and one a day at most. The lesson is a reservation, below an undertaking's and a service and above an ordinary meeting (undertakings.md, section 3). It is kept for **every agreed day until the arrangement ends**. Whatever ranks above it wins that day, the day isn't counted, and nothing has failed |
| **`learning` to `able`** | 30 such days, however far apart: five weeks at the quickest, ten by lessons alone. 90 days with none ends the arrangement, and the days already counted are kept |

The count is taken once, at the day's turn-over, and written as one change for them all. `whereabouts` is asked for the
day's 24 hours once, and every pair is read from that. It is asked with undertakings' "on the road" value (its section
11), as social life does: otherwise whoever is in the hero's scene now would read as having been there all day. Being in
the cells, away, called elsewhere or (once it exists) ill needs no rule: they weren't there. The days of new work that
`better_work` needs are counted in the same way: a day counts if they were at it for at least half of **that job's**
hours that day.

**`master` is only an author's, at first.** Earning it needs a better proof than time, and comes with `mastery`.

**What it is for:** who can teach, who is taken on, and who may open a stall. A stall needs `shopkeeping`, or the craft
that makes what it sells. `venture` asks this of everyone in the world, whether a trouble or an aspiration sent them,
and never of the hero. It moves no price and no quality yet, and who keeps a forge or a hearth for the hero to work at
is read as today.

**The times are fixed** in this version. Family pace, which the first draft used, is about children, and is hidden
when family is off.

**What someone can do now is never thrown away** to make room: a row for each trade whose level changed, at most 3 a
person. What someone came with is read from the world and takes no row. A row goes when the person has died,
or when somebody who was only `learning` hasn't practised for a year. How it came about is in their `past`, which is
bounded. Section 10 says what a full table does.

## 5. Working towards it

Undertakings' daily choice (its section 4) asks first for a trouble and then for an aspiration:

- **The next thing** is the first of its needs that isn't true in the world today. If that is only time (days of
  practice, a stall's next look), nothing is started.
- **A trouble they can do something about comes first,** and the aspiration waits. One that no kind can answer yet, or
  not here, stays open and doesn't hold their life up.
- **The same limits hold:** the caps on undertakings, one a person, 30 days' rest between two. Nothing about this makes
  a town busier. It changes *why* people do things.
- **Never by crime directly.** An aspiration isn't a motive for a lawless kind. The trouble it may leave behind can be
  one, by undertakings' own rules.

### How often a life turns

Two limits, and both are asked **before** something begins. Nothing already earned is ever held back: becoming able, or
a stall that has passed its looks. Someone whose next direction isn't due yet simply lives their days until it is. What
they wanted from the start, by author or nature, is no new direction, however often it is asked, and nor is taking up
again what they had set aside. A settlement with no named adult who could be picked has no turns at all.

| Limit | What it covers |
|---|---|
| **One person, once in 120 days** | taking up an aspiration after the first, or changing it |
| **One settlement, once in 300 days divided by its named adults** living on that day, rounded up, and never oftener than every five days | the same, and beginning a `venture` or an `employment` for an aspiration |

So a hamlet of ten has one at most every 30 days, and one of five every 60. It needs no fractions carried, only the day
of the last one. Over a year a hamlet of ten sees at most twelve, and most years fewer.

### Who a town can't lose

Two rules, for two reasons:

1. **Whoever keeps a counter stays at it.** That is everybody with a provider row. A stall has its keeper's own id, as
   every seller's has, so someone who sells already can't have a second. And taking over a counter, with its stock and
   its hours, is something nobody in the world can do yet. A stall they opened themselves frees them when it closes.
2. **Whoever is the only one in their settlement to do something people need of them stays too,** counter or none. A
   healer with nothing to sell has no provider row (`rules/population.py`), and the town would miss her all the same.

**What someone provides** has one answer, `occupation.services_of`, a typed list: the kinds on their provider row,
and, from a closed table, what is had from people without one: lending, officiating, dealing in stolen goods, mending,
and handing out work to the hero (hauls, shortages, hunts), by the rules that find such people today, and **healing from
the start**. No rule offers a healer's care yet, so until disease-and-medicine.md brings its one reader of
who is a healer (`is_healer`, its section 6), whoever is `able` in healing and works at it counts.
It is one more use of the twenty readers that move to `role_of`.

**Not all of it is needed.** The second rule is only for what a town can't do without: healing, mending and officiating,
a closed list in code. The only fence, lender or giver of work to the hero may go; the hero finds another or does
without.

Somebody else who **already does** it in that settlement lets the first one go. Somebody who could learn to doesn't,
until a handover exists.

## 6. When it goes wrong, and when it goes right

**A way that failed goes into `tried`.** What they do next is decided by what stopped them and who they are:

| What happened | What it may turn into |
|---|---|
| one way failed, another is open (another teacher, another place) | the same aspiration, the other way. Never the same need with the same person or place while it is in `tried` |
| two ways failed | by character: **set aside** for 180 days (cautious), or a **neighbour** of it (the rest). Coming back to it, they may ask again where they were refused more than 180 days ago |
| it has become impossible: the one they wanted peace with is dead, the trade is banned, no teacher is left to ask | given up, or a neighbour of it |
| somebody **set out to stop them**: spoiled a step, told a lie about them, broke an agreement | the same, and a `wronged` trouble with that person. A refusal is nobody's wrong: being told no leaves no trouble |
| a stay in the cells, a death in the family, a great loss | one chance in three of a new one, drawn again |
| a falling-out with whoever runs their workplace | one chance in three of `better_work`, `away_from` them, in place of what they wanted |
| a quarrel that ended unmended | one chance in three of `make_peace`, likewise |

The last three are new directions, so the limits of section 5 hold for them.

**Having to wait isn't failing.** A teacher in the cells, no hour both can keep, a town that has had its turn, a full
table: nothing goes into `tried`.

**Neighbours** are a short table in code: `own_place` leads to `better_work` or to none, `learn_trade` to `better_work`,
`better_work` to `learn_trade` or (later) `somewhere_else`, `pass_it_on` and `make_peace` to none. What the new one is
of comes from section 2's table, and where that has nothing for them, it is none.

**When it is reached:** two in three are content from then on. The others want something more: `learn_trade` leads to
`own_place`, or to `better_work` in the new trade, for someone who doesn't work in it already; `own_place` to
`pass_it_on`.

**What it costs them with others.** Sometimes the only way runs through somebody's enemy: the one person who could teach
her is at odds with her master. Then she weighs it: caution and a tie of 2 or more against how much is left to try.
Deciding is this note's. What her master feels about it is social life's: his side of the tie drops by one, with the
reason and the day, and hers needn't move. If she doesn't go, that way counts as tried. This is the choice between
loyalty and a future, made from ties and not from a script.

## 7. The person stays in step with the change

A changed life is only believable if nobody still speaks of the old one.

- **One record of the work someone has taken since,** `jobs`: what, where, for whom, which hours, since when, and the
  undertaking it came from. It belongs to `rules/occupation`, is written by one change, `WorkChanged`, and is built with
  undertakings' first step, since a stall changes someone's work too. It lasts as long as the job does. (An ended
  undertaking is kept only among the last twenty, so it couldn't be read from there.)
- **They really go there.** `routines.whereabouts` stays the only answer to where anyone is, and reads the row as a
  changed day. The new hours **take the place of** every written step marked `work`, not only of the hours they share.
  Else a woman who sells cloth from ten would still be at the forge from eight. Undertakings.md, section 3, has the
  whole rule, and what happens when a job ends: who takes them back, and who doesn't.
- **One reading of what someone is,** `occupation.role_of`: that job's name, else the written `role`. The rules that
  match `role` today to learn someone's **work** go through it, so that a cook who now sells cloth isn't still taken for
  the one who keeps the hearth.
- **A "now" line.** What an author or the model wrote of someone (`description`, `bio`) isn't rewritten. Every prompt
  that gets it also gets one line made by code from their last turn in life: "Since the spring she has kept her own
  stall in the square." It says what holds if the two disagree.
- **Their card** shows the same, as far as the hero knows it.
- **The portrait stays as it is.**
- **Their character stays too** (Q-713). What they want changes. Who they are doesn't, but for what
  [conduct-and-character.md](conduct-and-character.md) lets great events change.

## 8. What the hero sees

- **Asking.** What someone wants from life is theirs to tell, and **code decides whether they do:** to a hero they trust
  (20 or more), or to anyone with a candour of 4 or more. An author's `shares` on it comes first: `freely` to anyone,
  `when_trusted` only with that trust, `never` to nobody, friends included, so nobody can pass it on either. The model
  only puts it into words. `AspirationLearned` then keeps what was said and when, and it is on their card. Heard from
  somebody else, it is the hero's `heard` row instead. **One reading answers whether the hero knows,** from both, and
  the card, `goals_told` and every prompt ask it. Until then it goes to no prompt, beyond what their author lets be
  said.
- **A marked goal's own words are kept back too.** Today a goal's `summary` is said to anyone who asks: it goes to the
  speaker's prompt and topics (`dialogue/plan.py`), is a worry to be voiced in ambient talk, and is read by
  `people_memory`, `quest/leads` and the game master. All of them will read one function, `goals_told(simulation, npc)`.
  It leaves a marked goal out until the hero knows of it, by being told or by hearing it from someone else
  (social-life.md, section 6), words and topic both, and leaves it out for good once that aspiration has ended or
  changed, or they would go on wishing for what they have. `_first_goal` reads it too.
  - **The launch writes the same words a second time,** as plain text on the person (`published_world_setup.py`), and
    the speaker's prompt, the game master's view of people and the profile writer all read that copy. A marked goal is
    left out of it.
  - **The profile writer never gets a marked goal,** learned or not: what it writes of a person is shared by every
    campaign of that world. A profile written before this keeps its words, and its `wants` may already say what they
    want. So **while the hero doesn't know of a marked goal, that person's `wants` goes to no prompt**
    (`dialogue/profiles.told`, chatter, talk lines, the game master). This needs no look at the store, which no turn
    reads, and `never` stays never. A `bio` written before could still say it; the payload test looks for the goal's
    words there too.
- **The written `wants` and this are two lines,** and neither overwrites the other: who they are, and what they are
  after.
- **Coming back.** After 14 days or more away, up to **three** things that changed among people the hero has met **and**
  that can be seen where they stand: a new stall with her name over it, somebody else behind the bar. This needs one
  small thing on record, the **day the hero last left each settlement**, written by `SettlementLeft` when their place
  stops belonging to it (not from one house to the next). What has changed since has its own day already, in `jobs`, in
  the stalls and in `past`, and only people the hero had met by then count. Meetings are kept by the world's tick and
  not by day (`hero_knowledge`), so `SettlementLeft` keeps both.
  - **Only what can be seen** by whoever stands there. Never why, never what somebody had wanted.
  - **Never what the hero has heard since,** by word or in talk.
  - **Which three** is settled: a place of their own, then other work, then gone, then a pupil beside a teacher; within
    each, whoever the hero has most to do with, then by id.
- **The rest by word and talk.** An opening or a closing is news already. That somebody gave up is something a friend of
  theirs may tell (social-life.md, section 6).
- **The card, *Since you met*:** up to six turns in their life the hero knows of, each with how they know. A new stall
  tells them she has one, not that she had always wanted it.
- **Their own words.** People speak of what they are after, of getting there and of failing, in ambient talk and
  chatter, within what the hero may know.

### The hero's part

The moves are undertakings': pay, find, teach, warn, spoil, advise. Two things are added:

- **Encourage or talk out of it.** In talk, with a hero they trust, once a season for one person, and only about an
  aspiration the hero has been told of: they may take up, change or set it aside. Code decides by trust, character and
  whether it makes sense. It is never forced on them.
- **They remember.** When someone gets there, or doesn't, whoever had a hand in it that they know of is remembered for
  it: the hero through `people_memory`, others through their tie.

## 9. Settings

**People's ambitions:** On in a new game, Off in a campaign from before it, as World lives is (`settings.preset`). It
depends neither on World lives, nor on Family, nor on People's social life. Off: nobody begins anything for an
aspiration, and nobody takes up or changes one. What has been begun goes on: jobs, stalls, lessons and the days counted
in them, and what is earned by it. A death still ends what they wanted. How busy a town is follows "What people are up
to".

With social life off there are no new meetings, ties or gossip to draw on. Written ties, kin and workmates are still
read.

## 10. Storage, owners and changes

- **The section `aspirations`:** `people`, `trades`, `lessons`, `turned` (each settlement's last day, section 5),
  `known` (what the hero was told, and the day they `left`, for the last 12 settlements). `jobs` is occupation's. Under
  80 KB full. **The size gate fills all three notes' parts, the law's `others` and the pots together.**
- **When a table is full, something new waits. Nothing that holds is thrown out:**
  - `people`, 250: the dead make room. An ended row is cut to its state and last turn and stays, or nature would give
    them the old wish again. Full: nobody else acts on an aspiration or tells of it.
  - `trades`, 300: section 4 says what makes room. Full: no new lessons.
  - `lessons`, 40: an arrangement that ended makes room. Full: no new lessons.
  - `jobs`, 150: the dead make room, and whoever is back at their first work and parted well with everyone. A row that
    says `none` stays, or the old day would come back by itself. Full: nobody is taken on, and no stall opens.

  `past` keeps six turns for those the hero has met and the last one for anyone else. With four in ten wanting
  something, 250 rows are a campaign of over 600 named people. The two-year run reports how full each one gets, what
  made room, and how often someone had to wait for it. If new people can't find a teacher for want of rows, the number
  is wrong.
- **Changes:** `AspirationMoved` (taken, changed, set aside, reached, given up, unfulfilled, with its cause),
  `LessonsAgreed`, `LessonsCounted` (a day's, for all pairs), `LessonsEnded`, `TradeLevelMoved`, `AspirationLearned`
  (the hero's), `SettlementLeft`. `WorkChanged` is occupation's. Stalls stay the economy's.
- **Files:** `rules/aspirations/` with `kinds.py` (each one's needs), `nature.py`, `trades.py`, `turns.py` (failing,
  reaching, neighbours) and `view.py`. One mechanic, `aspiration`, with its rows in `MECHANIC_OWNERS`, `CHANGE_WRITES`
  and `rules-coverage.md`, and a system-map node. The name `lives` is taken by family's.
- **Where it runs:** at the end of the day's turn-over (`world_tick._turn_over`), once for every day crossed, however
  long the turn. What is there keeps its order: goals' beats, the story's clocks, the party, the economy, brokers,
  family, the animals, the day's word. A stall is looked at in undertakings' part, the third below, so one that passes
  its second look tonight is a wish reached at the next turn-over. It can't be reached and closed on one midnight. What
  the three notes put about is carried from the next day on. Among themselves:
  1. social life: what came of the day that ended, with its ties, troubles and things told;
  2. this note: lessons counted, levels, what has been reached or has failed, then a change of direction where one is
     due;
  3. undertakings: troubles, then who begins what, and today's steps;
  4. social life: today's meetings, in the hours that are left.
- **What leaves the server:** every change here is left out of a turn's report but `AspirationLearned`.
  **`PopulationFolded`, which exists, sends a made town's people whole** (`quest/story.public_change` has no rule for
  it), their jobs with them. It is trimmed to ids, as are `PersonProfiled` and `ProfileExtended`, which send a whole
  character. One payload test for all three notes searches every report, view, map, Journal, inspector and prompt for
  aspirations, next needs, levels and lessons the hero hasn't learned of, **by their words as well as by id**, with a
  town, a profile and an extension folded, and it walks every reader of goals. Two more cases: an old campaign, whose
  launch already copied goals onto people as text, and a hero who heard of an aspiration from a third person.
- **An old campaign** gains an empty section in a new document version. Nothing is said to have happened before.

## 11. Build order

It needs undertakings' steps 1 to 5 (with `jobs` and `role_of` in its first), social life's 1 to 3, and undertakings'
first group of later kinds. Each aspiration needs its kind built first:

| Aspiration | Needs |
|---|---|
| `learn_trade`, `pass_it_on` | `learn` |
| `better_work` | `employment` |
| `own_place` | `venture` (undertakings' step 1) |
| `make_peace` | `make_peace` with both of its ways in, the quarrel and the old coolness. It is in the work-and-debts group for this |

1. **Wanting.** The list, where one comes from, who is `able` in what to begin with, marks for the shipped worlds,
   `goals_told`, telling the hero and others, the "now" line, the three trims.
2. **Getting there.** Lessons, the next thing, the limits, reaching it, whom a town can't lose.
3. **Changing direction.** Failing, neighbours, what it costs with others, the hero's word.
4. **Coming back.** What changed, *Since you met*, what people say of it.
5. **The later aspirations**, one at a time with their owners.

**Step 1 as built (2026-12-20, branch `rpg-lives`, document version 66).** The part `aspirations`
(`foundation/state/aspirations_book.py`) with all seven changes, none sent but `AspirationLearned`. Where one comes from
(`rules/aspirations/nature.py`): the row, the author's mark (`NpcGoal.aspires`, `of`, `shares`; `none` is content; a
goal with `aspires` and beats, or a person marking two, is refused by the world's own checks), nothing for an author's
person whose goals are unmarked, else nature: four in ten by a seeded draw, a second by the weights among the kinds open
to them, under 25 twice as likely to want a trade or better work, an elder 30 to pass theirs on; never anyone
undertakings never picks. What it is of is settled when the row is written (`of_for`); whoever wants to
learn and has no trade of their own in mind takes the one somebody near wants to pass on. Trades
(`rules/aspirations/trades.py`): the ten of section 4, read from rows, the author's `trades`, a made person's job words
(`WORDS`) and, for whoever trades from a place, `shopkeeping` and the craft their own job names; a level not given is
drawn (able for half at twenty, nine in ten at forty, seven in ten with no age). `learn` reads it. Telling the hero
(`rules/aspirations/view.py`): the dialogue topic `aspiration` ("what they want from life"); code decides (an author's
`shares`, else trust 20 or candour 4) and the plan carries it in words with the row written and `AspirationLearned`;
otherwise they keep it to themselves, or are content. `goals_told` is read by the dialogue plan and its topics,
disposition, ambient talk's worries, people's memory, leads and the game master's story and direction views; the
launch's text copy on the person is filtered the same way at read time (`text_goals`), so an old campaign is covered
too; the profile's `wants` waits with a marked goal (`profiles.told`, the game master's member view). The "now" line
(`now_line`) is in the dialogue plan; chatter, talk lines and the game master don't have it yet. The three trims are in
`quest/story.public_change`. A setting, People's ambitions (Off in an old campaign, On in a new game). Not built: telling
others and the hero's heard rows of aspirations (social life's step 4), and World Forge asking for the mark.

**The marks, for Vesper-9 alone (2026-12-21, the owner's choice of world).** A person's `trades` now reach a campaign
from the world's lore row, as `kin` does, and never show on their public page. The world's checks refuse a trade or a
level that isn't one, more than three, a mark naming somebody the world doesn't have or making peace with nobody, and
`own_place` or `better_work` on whoever trades from a place. Three wishes: Brother Static would pass healing on (once
his opening quest is over; until then he is never picked), Ines Okoro would learn it, and Pell Sato would pass on
keeping a counter. Four of the twelve can never have one (three hold an office, one runs gigs), and the other five's
goals are the story's and stay words. In Aurelia's opening scenes everybody but Naia was ruled out (offices, the guild,
the watch, quests), so marks there would hardly show.
A running campaign keeps the world it began with: only a new game has any of this.

**Step 2 as built (2026-12-20).** Lessons (`rules/aspirations/lessons.py`): `will_teach` decides who teaches (never one
below zero with the pupil, then the author's word, then warmth or a wish to pass it on), `arrangement` finds a common
free hour (evening first) and three to six weekdays by the seed; `learn` writes `LessonsAgreed` and the learning level,
and drops the undertaking (`no_hour`) when there is none. The routine holds both at the teacher's place at the hour,
between service and a meeting, and a lesson's start or end turns the day. `lessons_day` counts the day before from the
day's whereabouts: thirty make the pupil able (`LessonsEnded learned`), ninety with none end it, a death ends it. The
next thing (`rules/aspirations/kinds.py`): the first still missing among an aspiration's needs (a trade, a place, a
stake, a ware, work that is better by `job_is_better`); time alone starts nothing. Someone with no trouble to answer may
take one of the ways as an undertaking (`undertakings.choose` owns the begin, with the undertaking's `why.aspiration`
and the row turned `acting`); a person turns at most once in 120 days and a town by its adults once in 300, never more
often than five; the only one in town doing a needed work (healing, smithing and the like, read locally by
`essential_alone`) doesn't go for other work. `lives_day` reaches a wish (able, a place, better work kept), and one in
three want something more; a death leaves it unfulfilled; `make_peace` only passes to given up after the quarrel ends
without mending. `settle_day` hands a finished undertaking to `after_undertaking`: mended is reached, a failed way is
kept in `tried` and isn't asked again. Departures from the plan: `pass_it_on` is `learn` from the teacher's side (need
`pupil`), not a kind of its own; there is no aspiration mechanic in `PipelineMechanic`, since the changes all come from
the undertakings and the world day. A hundred days of the test town with ambitions on: 11.6 s, the slowest day 0.15 s,
every coin kept.

**Step 3 as built (2026-12-21).** `rules/aspirations/turns.py`. A failed way (`after_undertaking`) with another open
keeps the aspiration; two failed within 180 days, or none left at all (`kinds.ways` finds nothing), and the cautious
(caution 4) set it aside for 180 days or give it up, the rest take a neighbour (the table of section 6, what it is of
from today; a counter-keeper has none), else set it aside or give it up. A refusal older than 180 days no longer counts
as tried. The one they wanted peace with dead is given up (`lives_day`). The hero seen spoiling a step of it leaves a
`wronged` trouble about the hero (`troubles.grudge`); a refusal leaves none; a common hour not found is waiting
(`dropped`), not failing. `events` reads the day: out of the cells (`crime.others.held_now`), a death in the family
(grief begun), a quarrel begun with whoever they work for (`occupation.work_of(...).for_`) and a quarrel that lapsed;
one in three turn, under the limits of section 5, once for each thing (its key kept in `because`). A teacher at odds
with their master (the master at -2 or colder toward the teacher): the cautious with a tie of 2 to the master pass
them over (left out of the ways, not written into `tried`); the rest go, and the master's side drops a step when the
lessons are agreed (`went_to_rival`). The hero's word: dialogue topics `urge_aspiration` and `dissuade_aspiration`,
offered only for an aspiration the hero knows; trust 20 and once a season (90 days, kept on the told row as `word`);
urging resumes one set aside, talking out sets a pursued one aside when they are cautious or trust the hero 40, never
in the middle of their lessons; the plan carries how they took it (`how_they_take_your_word_on_what_they_want`). Not
built: a great loss as a cause, a lie or a broken agreement as sabotage, others' ties as the cause of a wrong, and
"they remember" (section 8): both wait for step 4's telling. The model gate for the three topics
(2026-12-21, Haiku low, `rpg_owed_intent_gates.py --set aspiration`): the topic right in 17 of 17 lines, 16 of 17 right
in all; "I try to talk Mira out of..." was read as a persuasion check, with the right topic.

**Step 4 as built (2026-12-21).** `rules/aspirations/back.py`, read once a turn after the world's tick
(`session/turn/run.py`): the settlement the hero's place belongs to (`word.travel.settlement_of`; the road and the wilds
belong to none) at the turn's start and end. Leaving one writes `SettlementLeft` with the day, the minute and the tick;
coming into one left 14 or more days before shows up to three things (`ChangesSeen`, a new change kept in
`known.seen`, the last six a person), each a person the hero had met by the tick they left: a place of their own (a
stall row of `jobs` since), then other work (a hand's row since), then gone (dead, dated by the grief the death began;
a death nobody grieved isn't dated, so isn't shown), then a pupil at lessons; one thing a person; within each, the
stronger bond first, then by id. Never what was so already, nor what the hero has seen before. The hero sees one line
from code ("Since you were last here: ..."). *Since you met* is on the person's lore entry (`since_you_met`, up to six,
newest first): what was seen, and the aspiration they told while it is theirs. What the hero heard of them since joins it
(social life's step 4, built), and the web shows the card on the person's entry with *Who they know*. Not built:
people's own words of it in ambient talk and chatter.

**Step 5 as built (2026-12-21), two of the later aspirations,** each carried by a kind and an owner already there,
with no new kind of undertaking, change or document version. Built on Claude's recommendations; Q-731 to Q-734 are
open.

- **`be_forgiven`** (`of.with`, the one they wronged). It comes from what happened (section 6): a `wronged` trouble
  begun yesterday or today against someone whose warmth is 4 or more, one chance in three, when a new direction is
  due. It is carried by `make_peace` from the wronger's side: the same go-between and the same two talks, begun as
  *amends* (`aim.amends`), and peace made also forgives the other's open `wronged` against them (`TroubleSettled`,
  `forgiven`) and reaches it. A wrong let go or answered some other way gives it up (`passed`); nobody says they
  were forgiven. The one they wronged dead gives it up as impossible. No neighbour.
- **`mastery`** (`of.trade`). `master` is no longer only an author's: one already `able` learns more only from a
  `master` of the trade (`will_teach`), the arrangement is marked `to: master`, and 60 more days of practice
  (`TO_MASTER`) make them one. It is taken after reaching `learn_trade` (after `own_place` in the list of what more
  someone may want, before `better_work`), and only of a trade someone in their settlement is master of. Its
  neighbour is `pass_it_on`.

Not built, each waiting for its owner: `a_family` (World lives decides who pairs; courtship, lives-that-change.md,
carries the rest), `somewhere_else` (`relocate`), `office` and `a_cause` (politics, `organize`), `wealth` (purses),
`belong` (a guild's grade). Neither new one can be an author's mark yet: the world's `aspires` list is unchanged.

**The whole order:** undertakings 1 to 5; social life 1 to 3; undertakings' work and debts; this note 1 to 4; the other
later kinds; this note's 5.

### Gates

The RPG suites, the playthrough suite and the published-world golden; the payload test; the size and turn overhead
gates; the dialogue and intent gates at step 1 ("what do you want from life?" is a new thing to ask) and step 3.

**Two years of each shipped world must show** (each launched, with the same **made people folded in**, jobs included,
from a package kept with the test: a launched world holds only its authored people, one of whom would want anything.
**The package is a real one,** made once by the model that makes towns and recorded, so that the words of jobs, the
count of adults and who sells are what a game would have): no turn in life without an event behind it; no more of them
than section 5 allows; nobody left out on purpose ever picked; no settlement without a kind of service it had, for this
note's doing; no level without its days of practice; no trade lost; nothing earned held back; nobody's role, card, "now"
line, place of work and **where they really are in those hours** disagreeing; nobody with more than one aspiration; the
same run twice giving the same campaign.

**It also reports:** how many want something after two years, hoped for between a quarter and a half; how many masters
and stall-keepers there are beside day one; how long it takes, and how many have got there by day 60 and by day 120,
since few games last two years; how often it fails. A town that ends all masters, or all content, is tuned until it
doesn't.

### Scenarios (scripted model)

1. A worker wants a place of their own and isn't `able` in anything it could sell: they look for a teacher first. Once
   `able`, they try for a stall. Nobody wrote that order.
2. The stall fails. The trouble of owing comes first. When it is settled, or lapses, they look for better work instead,
   and nobody says the debt was paid if it lapsed.
3. Two in a hamlet could turn this month: one does, the other begins next month.
4. The only healer sells nothing and has no counter. She stays all the same. Where there are two, one may go.
5. The one who could teach her is her master's enemy. Cautious and fond of him, she doesn't go. Bold and cool towards
   him, she goes, and he is cooler with her.
6. The brother she wanted peace with has died, and she learns it: given up, with that as its cause. When she herself
   dies: `unfulfilled`.
7. Lessons with ten days in the cells among them, and a week when the teacher was needed elsewhere: those days don't
   count, and the thirtieth that does makes them `able`. Two meetings over a drink count for nothing.
8. A cook becomes a cloth-seller: the hearth rule no longer finds her, her card and every prompt have the "now" line,
   and the narrator doesn't put her in the kitchen.
9. The hero, away for a month, comes back: a met porter's new stall is pointed out, a stranger's isn't, and the one who
   gave up is heard of from a friend.
10. The hero talks at length to a made woman who wants a trade. Deepening gives her two goals of her own: she still
    wants the trade.
11. The hero asks someone who doesn't trust them what they want. They put it off, and no payload says what it is.
12. The hero talks someone out of it. A second try the same season does nothing.
13. An author's "open a permanent gate to Earth" has no mark: still words, and nobody acts on it.
14. A child comes of age and wants a trade.
15. A hawker who is `able` in shopkeeping opens a cloth stall and needs no teacher. Asked to teach weaving, she can't.
16. Becoming `able` in the month the settlement has had its turn: it happens all the same. Only a new direction waits.
17. Refused a place: no quarrel comes of it. Slandered by a rival, and knowing it: one does.
18. A friend was told "she wants a stall of her own". She has changed her mind since: the friend still says what they
    were told, as of that day.
19. The hero walks from the inn to the square and back: nothing is written. They leave town for three weeks, hear in an
    inn of one change, and are shown only the other on return.
20. Switched off in the middle of lessons: they go on and count. Nobody begins anything new.
21. A smith's helper from eight to six takes work at a stall from ten to four: at nine she is at home, not at the forge.
    The stall closes. Her old place would have her, so she is back at eight. Had they parted badly, she'd have no work.
    With a second job between, that place is asked first. At no hour does a day from an old job come back by itself.
22. Two who were cool haven't met for half a year, and both are back at 0: nobody says they made it up.
23. One teacher refuses. The undertaking is long forgotten, and still she isn't asked again this season. Another is.
24. A porter of 24 who wants a trade turns 25 and changes work, unseen: he still wants it.
25. Three places in the lessons table are left and five want to learn: two wait, and nothing counts as failed.
26. An able smith who says what he thinks, and isn't a warm man, is asked to teach a stranger: he says no, and says it
    plainly. His nephew, whom he likes, he takes.
27. An author's goal marked `pass_it_on` and `never`: her closest friend doesn't know it, asking her gets nothing, no
    ambient talk voices it, and no payload has its words. One with no mark is told to a friend like anyone's.
28. Someone learns a trade, is content for a year, and then wants a place: one row throughout, the trade in `past`.
29. A stall closes on day 50 and another opens the next day: on day 60 nothing is reached.
30. With People's social life off: lessons count, somebody becomes `able`, and no `teaching` tie or gossip comes of it.
31. A game begun in a world whose towns were made a year ago: their smiths are `able` smiths, and somebody wants to
    learn from one.
32. She has her stall. Her author's goal, "save for a stall of my own", is no longer in her mouth.
33. Of a hundred adults who could be picked, about forty want something. Nobody able in nothing wants to pass a trade
    on, and nobody with free evenings wants them.
34. A man who wants a trade waits for a teacher. On one day a weaver and a carpenter both come to live there: the same
    seed always picks the same one, and that one stays.
35. Work at A, then B, then a stall. The stall closes: B is asked first, then A, then nobody. No old day comes back
    unasked.
36. One aspiration reached, another taken and then changed: an old undertaking, a friend's `heard` row and the hero's
    card still name the first by its id.
37. A person profiled before this, whose goal is then marked `never`: no prompt has their `wants` until the hero is
    told.

## 12. Owner questions

All decided on 2026-12-20, as recommended.

| Id | Question | Decided |
|---|---|---|
| Q-708 | **Which aspirations first?** | The five of section 2: a trade, better work, a place of one's own, passing it on, making peace. Being content is having none. **Changed:** debts and people missing are left to troubles. Guild rank, office, a cause, a family, moving away, mastery and wealth come one at a time |
| Q-709 | **How many people want something?** | Four adults in ten, where the author doesn't say. The rest are content, and so are most of those who get there |
| Q-710 | **How often may a life turn?** | A new direction, stall or place of work for an aspiration at most once a month for every ten named adults, and a new direction once in 120 days for one person. **Changed:** what somebody has earned never waits for it |
| Q-711 | **May it happen to people an author wrote?** | Only where a goal of theirs is marked for it, or they were given none. I'd mark the shipped worlds' goals by hand. Never the main story's cast |
| Q-712 | **May someone the hero relies on change work or leave it?** | Yes, and the hero is told. **Changed:** but nobody who keeps a shop, an inn or any other counter (14 of the shipped worlds' people; the code needs this too), nor the only one in town to do something people need, such as a healer, until a full handover exists |
| Q-713 | **Can who they are change**, and not only what they want? (Changed later by Q-795, [conduct-and-character.md](conduct-and-character.md): rarely, by one step, for a reason.) | Not in the first version. Temper and kindness stay as they are. A changed character would alter what everyone has learned to expect of them |
| Q-714 | **May the hero steer what someone wants?** | Yes, by talking, with their trust, once a season a person. They may refuse |
| Q-715 | **Do people need levels or skills like the hero's?** | No. Learning, able, master, and only by days of practice that really took place. Master is only written by an author at first |
| Q-716 | **On by default?** | Yes in a new game, Off in older campaigns, as World lives is. Each has its own switch |
| Q-731 | **Where does `be_forgiven` come from, and how is it carried?** *Open, built as recommended.* | From a new wrong done by someone warm (4 or more), one in three, when a new direction is due; carried by `make_peace` as amends, which also forgives the wrong |
| Q-732 | **May an author mark `be_forgiven` or `mastery` on a goal?** *Open.* | Yes, with the pass over the shipped worlds' marks; until then the world's list is unchanged |
| Q-733 | **How is `mastery` earned, and who wants it?** *Open, built as recommended.* | 60 more days of practice with a master, after learning a trade, when a master of it lives there. Nature doesn't give it yet, so every draw it makes today stays the same |
| Q-734 | **Which later aspiration next?** *Open.* | `a_family`, once lives-that-change.md's questions are answered; the rest wait for purses, `relocate`, `organize` and a guild's grade |

## 13. The suggestion this came from (2026-12-20)

Aspirations above goals and undertakings; aspirations that change; growth that can be seen; limits, so that not everyone
is always on the way up; a third note built on the other two.

**Taken:** the note, one aspiration a person, progress only from real events, contentment as a choice, failure that
changes a direction, no calls for what nobody sees, steps of skill in place of levels, and being told only what one
knows.

**Changed, and why:**

| It suggested | Here |
|---|---|
| Three layers | Two. The goal in the middle is worked out (section 1) |
| A list of aspirations from respect to reform | Five that code can tell are reached. The rest wait for their owners |
| A smaller personal goal beside the main one | Not yet. One is enough to see whether a town feels alive |
| An apprentice who opens a forge | A market stall for now, since nothing yet makes beds, meals or a working forge for a new keeper (undertakings.md, section 5) |
| "Wealthy merchant", "expanded their land" | People have no coin or land of their own yet |

**Checking the code for it** showed that pairing, weddings, births and deaths of age among the world's people are
already built (`rules/family/lives.py`), which undertakings.md's `courtship` didn't know. It has been put right there.

**A forwarded review of the first draft,** with amendments written for the other two notes: keep the architecture,
revise before building. Checked in the code:

| It found | What was done |
|---|---|
| A job was taken for a skill | Section 4: trades apart from work, from authors and makers, never from age or words |
| Sixty days between two dates prove nothing | Section 4: days of practice, counted when both were there |
| `out_of_debt` in a town whose coin is one account | Section 2: gone, and `find_someone` with it. Both were troubles already |
| Nothing would have kept a new job once its undertaking was forgotten | Section 7: `jobs` and `WorkChanged`, occupation's |
| The profile's extension knows no such field; `wants` shouldn't be replaced | Section 3 |
| An aspiration could change without an event once somebody knew of it | Section 3: fixed when acted on **or told** |
| Family pace is about children | Section 4: fixed times |
| `quiet_life` was reached and unreached; `better_work` undefined; two ends to `learn_trade` | Section 2 |
| Current skill could have been dropped as history | Section 4 |
| The limit on turns could have held back what was earned, and starved a small place | Section 5 |
| A refusal made a feud | Section 6 |
| Someone able nearby isn't a replacement | Section 5 |
| When leaving is recorded, and which three are shown | Section 8 |
| Dying isn't giving up; one order for the day; Off for older saves | Sections 3, 9 and 10 |

**Done another way:** it would keep `out_of_debt` with an "any way it was closed" test, or put it off. Leaving it to the
trouble is simpler than either. It would carry fractions of a monthly quota; one date does the same. And earning
`master` waits, since nothing would use it yet.

**A second forwarded review, of the second draft:** keep the design, make the three notes agree. Checked in the code:

| It found | What was done |
|---|---|
| A new job doesn't move anyone | Section 7 and undertakings.md, section 3. **It was worse than it said:** the overlay that exists only adds a window, and the old job would have kept its other hours |
| 200 rows never dropped are full for ever | Sections 4 and 10: what makes room in each table, and what a full one does |
| `make_peace` needed a quarrel, and fading would have counted as peace | Section 2; undertakings.md, section 5. The kind is also built earlier now, or this aspiration would have waited for a later group |
| Who may teach was ambiguous; with social life off there is no tie | Section 4 |
| An undertaking's id isn't enough to know what was tried | Section 2, `tried` |
| Nature read age and work that change | Section 3: those they came with |
| More than one marked goal; a profile over an author | Section 3 |
| No real list of trades | Section 4, by the market's groups |
| Days of the week for lessons, presence for the whole hour, days really worked | Section 4 |
| When the hero is told | Section 8 |
| The order among the world's other daily rules | Section 10 |
| A list of services by type | Section 5. The provider rows are that list. Checking it showed that nobody who sells can open a second stall, so the rule became simpler: they stay |

**Already there:** telling an ambition to a friend and the `teaching` tie's new meaning were put into social-life.md
with the first review. **Done another way:** it would write a row for everybody at the first look. Working it out from
what never changes needs no rows.

**A third forwarded review, of the third draft:** keep the design. It had read this note without the other two as they
now stand. Checked in the code:

| It found | What was done |
|---|---|
| A healer who sells nothing has no provider row, so wasn't protected | **True** (`rules/population.py`). Section 5: two rules, and `services_of` |
| Who takes someone back when a job ends, and after several | Undertakings.md, section 3: how they parted is recorded, the last place is asked first |
| Candour is no willingness to teach | Section 4: can, free and will are three questions |
| "Their author marked it" could mean two things | Sections 3 and 8: `shares`; an author's aspiration is no secret by itself |
| One row a person, or one an aspiration? | Section 2: a person |
| Six failures and then? | Section 2: two end a pursuit, so six never come |
| Authored trades might have taken rows; the maker's could be anything | Section 4 |
| A missing answer and `none` differ | Section 3 |
| When days of work and a stall's days start again | Section 2 |
| Lessons as a standing reservation | Section 4 |

**Already there:** `make_peace` without a quarrel, and `teaching` without a master (undertakings.md, social-life.md),
and that a way of being better never changes.

**An agent review of all three notes, against the code.** Four high and seven medium points, each a rule to state or a
part to drop, with no decided question reopened. Checked again here, and all taken:

| It found | What was done |
|---|---|
| Deepening gives a made person goals at the first real talk, so whoever the hero got to know would have lost their aspiration | Section 3: only goals an author wrote, in the world at launch |
| The profile's field could never have reached anyone already extended, and would have been asked for without end | Section 3: no such field |
| A marked goal's words go to prompts and are said aloud today | Section 8: `goals_told` |
| Three existing changes send people whole to the browser | Section 10 |
| Towns are made once, so a question new to their maker reaches none that exist | Section 4: code reads the job |
| Nothing said what an aspiration is of, and two kinds could never have come from nature | Section 2, the second table |
| A stall could be reached and closed on one midnight | Sections 2 and 10 |
| Without marks on steps, the old work would have kept its hours | Undertakings.md, section 3 |
| The long runs would have tested worlds with almost nobody in them | Section 11, and undertakings.md's gates |
| Four rules read the schedule directly | Undertakings.md, section 3: `days_of` |
| **Low:** what a full `jobs` may drop, someone moved away from their job, ages nobody wrote, hours gone by, who hands out work, the day of leaving being enough | Sections 3 to 5, 8 and 10 |

The times are shorter than in the fourth draft (30 days of practice for 60, two looks for ninety days): by its count, a
stall from nothing would have taken most of a year.

**Its check of those changes** found nothing high, two medium points and seven low, all taken: the second copy of a
goal's words, `trade` for someone already in it, sellers who could have been learners of their own trade, chances for
wishes that come from events, and the rest where they belong. With them in, it counts steps 1 to 4 as satisfied and 5 in
direction.

**A fourth forwarded review, of the fifth draft:** keep it, stop adding kinds, make a few rules plain. Taken: the two
draws of nature spelled out, with the kinds each person can have in a table (the old sentence read as the opposite of
what it meant); what waits until it is of something; `past` keeping ids; whether the hero knows asked of one reading; an
older profile's `wants`; a craft never from selling; a work day by the job's own hours; what a town needs, narrower than
what someone provides; each aspiration's kind in the build order; a real made town for the gates. **Already there:**
`make_peace` in the earlier group (undertakings.md, step 6), the order of the day, and the chain of old workplaces, now
said in full. **Its short check of these** changed two of them: what someone wants is fixed in a row only when acted on
or told, as before, with its `of` chosen then; and an older profile's `wants` is kept out of prompts, since no turn can
know what the store holds.

**Its estimate with made people in:** 6 of 25 want something in Market Square and in Frost Haven, about 20 of 78 in
Valecourt, with a turn in life every five to fifteen days. Starfall, with four made people, has two, and three games in
ten there have none. Towns work and villages are thin. It is an estimate, since no real made town was looked at.

## 14. Out of scope

- Coin and land of their own for everyone (undertakings.md, section 18).
- Inns, forges and workshops opened by the world's people.
- Retiring, and leaving a business or a post to somebody.
- Companions' own ambitions: their stories are the party's.
- People in settlements the hero has never been to.

## 15. The test of success

The hero comes back to a town after a season. The girl who swept the forge has a stall, and tells them, not quite
looking up, that it nearly didn't happen. The man who was going to leave is still there, and says he likes it. Nobody
scripted either, and both can say why.
