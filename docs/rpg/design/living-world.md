# The living world: word carried by travellers, the world's people's own lives, and a chronicle

Status: **first draft, 2026-12-17; not yet reviewed; not agent-reviewed against `main`; ready for owner decisions;
not built.** The owner asked for it on 2026-12-17, after family, news and reputation, and ambient talk were built
and merged to `main` (document version 54): "create a new plan file for that", where "that" was the review's
third step. That step named what those three plans left out of scope, and what the world now most visibly lacks:

- **word carried by travellers:** news reaches a settlement only by its own weight over the roads. A caravan, a
  person who moves and a traveller met on the road carry nothing (news-and-reputation.md, Q-424 and section 18);
- **the world's people's own lives:** no one in the world courts, marries, has a child or dies of age unless the
  hero is involved. The world's people with a birth date grow older and never die of it (family.md, section 18);
- **a chronicle:** what happened in the world is kept only as long as the document needs it. Word is dropped 60 days
  after its last arrival (Q-425) and the causal runtime keeps 12 events. Nothing records the campaign's history for
  the player or the game master.

**The heart of it is one rule, the same as the three plans it extends: code decides what happens; the model never
decides.** A caravan carries word because it arrived; a couple weds because their profiles and a seeded roll say
so; a chronicle row is a committed change written down. The model's only new work here is a newborn's name, a
proposal checked like any other.

Every number is a first value for the playthrough suite to tune, not an owner decision.

**Review history:**

- **First draft (2026-12-17):** carried word (caravans, people moved by a beat, travellers on the road), the world's
  people's lives (pairing, weddings, births, deaths of age), the chronicle outside the document; Q-444 to Q-460.

**Decided:** none yet. **Open:** Q-444 to Q-460, with recommendations (section 10).

## 0. Why: what the engine has today

- **Word travels by weight alone** (news-and-reputation.md, section 4; `rules/word/travel.py`). A transmission's
  arrivals are worked out once, when it starts: every settlement within its weight's reach (`REACH`: weight 1 the
  settlement only, 2 two days, 3 five, 4 ten, 5 thirty), on the quickest open path, divided by the era's means of
  word where it covers both. **Weight-1 word never leaves its settlement,** however much trade passes through. People
  who travel don't carry word (Q-424).
- **Caravans carry price news, their own way** (world-economy.md, section 17; `rules/economy/caravans.py`
  `_word`/`_heard`): an arriving caravan tells its destination's market of the origin's goods furthest from their
  base price, kept in the economy's counters (`economy/story.NEWS`) for traders, not as word. A caravan is a row in
  the economy book's `caravans` part (origin, destination, route, departure day, state `travelling`, `waiting`,
  `returning`, `arrived` or `lost`) kept `KEPT_DAYS` after it ends. Its loss day is rolled at departure.
- **People move by beats, not journeys** (`rules/routines.py`). A beat reached can take its person to another place,
  where they keep from then on. Nothing goes with them.
- **Travellers on the road** are a wayside card kind (`rules/wayside.py`, `traveller`): a stranger with wares, made
  for the encounter, gone when it ends. They tell nothing of where they came from.
- **The day's order in the world tick** (`session/turn/world_tick.py:141-153`): the economy's day, then family's day
  (`family_day`), then word's day (`word.day.daily`), each folded before the next, so word's day already sees the
  economy's arrivals and family's events of the same day.
- **Family's events as word** (family.md, section 13; `rules/word/world.py:235-261`): the hero's wedding, a match and
  a birth to the hero are word, weight 1, written by code. Deaths are read through `DEATH_CHANGES`
  (`foundation/state/family_book.py:31`: `companion_died`, `person_finished`); family's news, grief, feuds and
  estates follow every death on that list.
- **The world's people age** where they have a birth date (`foundation/state/kinship.py`, `AGES`: youth 12, adult
  18, elder 60), and their band moves with it. **No one dies of it,** and no one in the world pairs, weds or has a
  child: family's section 18 left it out, and politics' `marriage` move makes matches for the hero only
  (`rules/family/matches.py`).
- **Population** makes a town's people once per world, light until the hero gets involved, at most `MAX_COUNT`
  (120) a unit (`rules/population.py`). Its ties (`partner`, `parent`, `child`, `sibling`) are family's from then on.
- **What history is kept:**
  - the word section drops the world's word 60 days after its last arrival (`word/day.DROP_DAYS`), unless the hero
    heard it, it is about the hero, or a kept lie contradicts it (Q-425);
  - the causal runtime keeps its latest 12 events (`world/causal_runtime.MAX_KEPT_EVENTS`);
  - each turn row in PostgreSQL keeps its command, its state hashes, a presentation record of at most 20 KB
    (`session/foreground_turn_record.py`) and, since migration 0158, the JSON Patch of its state change
    (`state_delta_jsonb`), from which rewind rebuilds an earlier document. **The history is recoverable, but only as
    document diffs, not as events**, and a reader would have to replay patches to find what happened.
- **The game master's history:** the arc prompts read the world's knowledge whose topics are history topics
  (`rules/arc/acts.HISTORY_TOPICS`); the direction call reads the scene, the stalled story and the economy's event
  kinds. None of them is told what happened in the world last season.
- **Ambient talk** voices word that has reached the hero's settlement (`news`) and what is said of the hero
  (`the_hero`), and changes nothing (ambient-talk.md). Whatever this plan makes word, it can talk of, unchanged.

What is missing is the trope: a town hears of a killing three towns away because a carter brought it; the smith the
hero helped last spring has married and has a newborn; the old ferryman the hero knew has died, and his daughter
runs the ferry now; and the player can open the year's chronicle and read what the world went through, as far as
the hero knows it.

## 1. What the player experiences

**A medieval world.** The hero finished a bandit at a ford, a deed of weight 1: it stays at the nearest village. A
week later, in the market town two days away, a carter who came up from that village is talking about it at the
inn. The hero overhears it in the *Around you* strip, a little wrong, and unnamed.

**A season away.** The hero comes back to the river town after a long journey. The baker's daughter, whom the hero
once flirted with and then left alone, has married the cooper. The old ferryman has died; his son keeps the ferry.
The ferry, and the town, is still there; the hero is the one who missed it.

**A cyberpunk city.** A fixer's runner who moved from the Undertone to Meridian Stack, a goal's beat, brings the
blackout's word with him. The district hears it the day he arrives, not two days later when the feeds would have.

**The chronicle.** The journal's *Chronicle* lists, season by season, what the hero knows happened: the council's
decision, the war declared in the south, the wedding at the mill, their own deeds as the world told them. Things
the hero never heard of are not there. After the campaign ends, the epilogue opens the whole chronicle.

Across every world:

- **Word goes where people go,** not only where its weight would take it.
- **The world's people live their own lives,** at the world's pace, and the hero sees the results when they come
  back.
- **Nobody the story needs is taken:** companions, the people of open quests, and anyone the hero is courting are
  never paired off or killed by time.
- **The world remembers what happened,** and the player can read it, as far as the hero knows.

## 2. Principles

- **One owner per mechanic.** Word is word's (`rules/word/`); kin, couples, births and deaths of age are family's
  (`rules/family/`); caravans are the economy's; people's places are routines'. Each part of this plan is built by
  the owner it extends, never as a second system beside it.
- **Fixed when told** (Q-409). A carried transmission's arrival is set when it is made and stored, like every other.
- **Every event is a turn's change.** Off-screen lives happen in the world tick's day rules, as changes, reduced by
  the reducer and saved by the turn's commit; nothing happens between turns.
- **Seeded and by day.** Rolls are `rng_for(campaign seed, day, purpose, stable_sub_index(subject))`, with this
  plan's purposes in section 9. A long absence crosses its days in order, as politics' day scheduler does.
- **Children are never in danger** (family.md, Q-387). Births never fail, nothing ends a term, no minor dies of
  anything, and no minor is paired.
- **The story's people are protected.** `direction.protected()` (companions, the people open quests need, minors)
  and anyone with a romance stage with the hero are never paired by this plan or taken by age.
- **The chronicle is a record, never a state.** It is written from committed changes, read for presentation and
  the game master's context, and never read by a rule. It is outside the document, so it never changes a campaign's
  stored shape or a turn's hash.
- **No world's content in the engine (AL021).** Words for weddings, births and deaths are the world's
  `family_customs` and its words for word; the engine's are defaults by era.
- **A new stored section is a new document version,** with its upgrade in `session/upgrades/`.

## 3. Word carried by travellers

**A new kind of transmission, `carried`** (Q-444): word brought into a settlement by someone who came from
another, released there on the day they arrive. Its arrivals are that settlement alone, on that day, fixed when
made (Q-445: it doesn't travel on). It carries the band the carrier heard, one band worse than the origin's
telling (a second-hand telling: `here` becomes `near`), and the naming the origin's telling kept, under the bands'
naming rules (news-and-reputation.md, section 5). A carried word is made only where it improves on what the
settlement has: a word that hasn't reached it, or has reached it at a worse band or unnamed. It is otherwise
ordinary: heard as word is heard, told by locals asked for news, overheard in ambient talk, counted in reputation
where it names the hero.

**What a carrier carries:** the words that had reached their origin settlement by the day they left, that the
origin's people would tell (not held, not struck: crime's `report_due` holds an offence's word exactly as for any
transmission), most notable first, then the newest, at most `CARRIED_MOST` (3 for a caravan, 2 for a person or a
traveller).

**The carriers** (Q-444, Q-446, Q-447):

| Carrier | Where it comes from | When it tells | Owner of the carrier | What word reads |
|---|---|---|---|---|
| **a caravan** | its origin market's settlement, on its departure day | its arrival day, at the destination's settlement | the economy | the economy book's `caravans` part: a row `arrived` that day, with its origin, destination and departure day. Word's day runs after the economy's, so it reads the arrivals folded that day; the economy changes nothing |
| **a person moved by a beat** | the settlement they left, on the beat's day | the beat's day, at the settlement the beat took them to | routines | `BeatAdvanced`'s person and place, in the turn's changes or the tick's |
| **a traveller met on the road** | the settlement at the far end of the road the hero is on | when the hero meets them: a hearing, not a transmission (the traveller leaves the world with the card) | wayside | the card's road; word's `hear` with `how: traveller`, at the carried band |

A **caravan that is lost** carries nothing to its destination. Its loss is word of its own (Q-448): at the
destination, on the day it was due, weight 1, act `lost`, "the caravan from the origin never came" in the world's
words, written by code. A caravan that turns back carries its word home, to its origin, which already has it: it
makes none.

**Price news stays the economy's** (Q-449). A caravan's word of prices is the economy's counters, read by traders
and the economy's story, and is not word. A caravan carries both: its prices into the economy's counters as today,
and up to three words as `carried` transmissions.

**Bounds.** A carried transmission reaches one settlement, so it adds one arrival. A word gains at most one carried
transmission a settlement a day (the best carrier that day: the best band, then a caravan before a person). Word is
dropped by Q-425's rule as today; a carried arrival counts as an arrival for it.

**What it changes elsewhere:**

- the hero hears carried word as any word: asked, paid, being there when it arrives (the day's release where the
  hero is), overheard. A traveller's telling is a fifth way to hear (news-and-reputation.md, section 6);
- reputation (section 7) reads a carried arrival like any arrival: a deed carried far may make the hero known
  where its weight wouldn't have. It still counts only where named, and still fades;
- a lie (Q-428) carried to a settlement is believed there, and exposed there only on that settlement's evidence;
- crime's notice and family's kin news are not word that is carried: they keep their own days (Q-409, Q-430).

## 4. The world's people's own lives

**A new day rule of family's, `lives`** (`rules/family/lives.py`), run in family's day once a **season** turns
(the world's calendar's season; 60 days by default), for each settlement whose people are in the world (population
folded or authored), in id order. It makes four kinds of event, each a family change through the reducer's own
checks, each word through the maker as family's events already are.

**Pairing** (Q-450, Q-451). Two of the settlement's people become a `couple` (`KinTied`, id
`kin:lives:<a>:<b>:<day>`, the pair sorted) when, by code:

- both are `adult` (not `youth`, not `elder`; an elder may be widowed, not courted), both alive and in the world;
- neither has a current partner or a standing `separated` tie that forbids a new couple (`partner_free`, the
  one-partner invariant, family.md, section 3);
- neither's profile is `romance: closed`; neither's `marriage` is relevant yet;
- neither is in `direction.protected()`, nor has a romance stage with the hero above `none` (the hero's courtship is
  never ended by the world: Q-451), nor is a companion or the hero's partner;
- they are compatible by their profiles' values and temperament: a closed table of its own in `lives.py`, since
  romance's interest comes from affection with the hero and reads no profile pairing; and they share the settlement.

At most `PAIRS` a settlement a season by world activity (Quiet 0, Standard 1, Busy 2), the candidates ordered by
compatibility, then a seeded roll (purpose `lives:pair`). Kin within the reading's three ties are never paired.

**Weddings** (Q-450). A couple of at least one season becomes `wed` (`Wed`) when both profiles' `marriage` is
`wants` or `willing` and a seeded roll passes (purpose `lives:wed`), by the world's `family_customs` (a custom that
needs a blessing reads the elders' regard of each other, not the hero's). At most `WEDDINGS` a settlement a season
(Quiet 0, Standard 1, Busy 2). Word, weight 1 (+1 for a notable person), as family's `wed` word.

**Births** (Q-452). A `wed` couple (or a `couple`, where the world's customs allow), both `adult`, both profiles'
`children` `wants` or `willing`, with fewer than three children of their own in the settlement, may be expecting
(`ChildExpected`, the world's calendar's term: 270 days, never Brisk, which is for the hero's own), at most
`BIRTHS` a settlement a season (Quiet 0, Standard 1, Busy 1), a seeded roll (purpose `lives:child`). Nothing ends
a term (Q-387). On the due day, `PersonBorn` makes a person of the world:

- an id from the parents and the day (`person:born:<first parent>:<day>`, the parents sorted), a birth date
  (`exact: true`), `parent` ties `by: birth` to both, the parents' household and home, a routine at home, a
  seeded temper and interests from the parents' profiles (purpose `lives:temper`), as family's births to the hero;
- **a name** proposed off the turn by the population writer's job, given the world's naming examples and the
  parents' names, checked (length, the world's script, not another person's name in the settlement) and folded as
  `ChildNamed`; until then, and if the model is gone, the person is described ("the cooper's newborn") and named
  nowhere (Q-455);
- no birth where the settlement holds `MAX_COUNT` people already; the couple stays as it is.

**Deaths of age** (Q-453). An `elder` with an exact birth date may die of age at a season's turn: a seeded roll
(purpose `lives:age`) at `AGE_CHANCE` (2% a season at 60, +1% for each five years over, at most 25%), raised by
half in a region under an economic `plague` event. **Never** a minor, a companion, the hero's partner or kin, anyone
in `direction.protected()`, anyone holding an office (politics' succession owns holders: a holder dies of age only
through politics, later), or anyone with a romance stage with the hero. A new change, `PersonDied` (cause `age` or
`illness`), sets them `dead` and joins `DEATH_CHANGES`, so family's news, grief, estates and the word of a death
follow unchanged; a death of age blames no one and starts no feud. A person with no exact birth date (an
approximate age, or none) never dies of age.

**The setting** (Q-454): **World lives**, On or Off. On by default for a new game; **Off for an upgraded campaign**,
which plays as before until the player turns it on (as ambient talk's "Talk around you"). Off means: no pairing,
weddings, births or deaths of age begin; a term already begun comes to its birth.

**Bounds.** A settlement makes at most five events a season. A long absence crosses each season in order, so a
year away is four seasons' events, capped by the population's `MAX_COUNT`. A world without ages or profiles makes
nothing (no one is `adult` by a known birth, no one has `romance` and `children`), and plays as before.

**What the hero sees:** word of each event, at its weight; the person card's kin line and state of mind (grief for a
death, as family's); ambient talk of them, as news; the chronicle (section 5). No message reaches the hero for the
world's people's lives: they hear as anyone hears.

## 5. The chronicle

**A record of what happened, kept outside the document** (Q-456): a PostgreSQL table, `omnix_rpg_chronicle`, one
row per notable committed event, written in the same transaction as the turn that committed it, as the turn row and
the talk lines are. It is never read by a rule, so it can't change what happens, and it is outside the document, so
it changes no campaign's stored shape and no turn's state hash.

**What is a row:** from the turn's committed changes, by a pure selector (`rules/word/chronicle.py`):

| Committed | Row |
|---|---|
| `WordMade` whose release weight is 2 or more, or any word whose actor or subject is the hero | the word: its act, actor, subjects, origin settlement, its text as code wrote it |
| a death (`DEATH_CHANGES`), a wedding, a birth, a match (the world's people's and the hero's) | the event, its people and place |
| politics' office filled, decision, war declared, peace | the event |
| a quest completed or failed; a main-story act, its end | the quest or the act, its title |
| an economic event begun or ended | the event, its kind and place |

Each row keeps `{campaign, revision, day, minute, kind, act, subjects, settlement, text, weight, word_id, source}`.
Its `text` is code's words, or the word's own text: never a narration, never a model's free text. The model's text
is in the turn's presentation record already.

**Who reads it** (Q-457, Q-458):

- **the player, as the journal's *Chronicle*:** the rows the hero knows, grouped by the world's seasons, newest
  first. A row is known when the hero heard its word (`word.heard`, kept for the campaign, Q-425), witnessed the
  event (the hero was present, or it is their own deed), or it is their own quest or story. The rest are not shown.
  After the campaign ends (the epilogue, or a hardcore defeat), the whole chronicle opens;
- **the game master,** as untrusted data, a bounded digest: the 12 most notable rows of the last season, and the
  rows naming the people or places of the scene, at most 20 in all, in the direction, area, story and arc calls. It
  is context for proposing; every proposal is still folded by its owning rule. The narrator is never given it: it
  phrases the turn's committed outcome only.

**Rewind** (Q-459). Rewind writes a new revision whose document is an earlier one's; history is never rewritten
(rewind.md). The chronicle keeps that rule: a rewind or restore turn marks the rows of the undone revisions
`undone_by` its own revision, in its transaction, and every reader skips them. Rows are never deleted while the
campaign lives. A restore of a save point undoes the rows after it the same way.

**Transfer.** Export and import carry the chronicle with the campaign (`campaign_transfer`), as they carry the talk
lines.

**Starting it** (Q-460). The chronicle starts empty at the build: no backfill. Rebuilding it from the patches of
turns already played is possible for campaigns at document version 53 and later (word's records are in the
patches), but no live campaign is that new, and a partial history would read as complete.

## 6. What the narrator, the line writer and the game master are told

- **The narrator:** carried word heard, as any word heard (its age and band); a death, wedding or birth among the
  world's people only as word the hero has heard or an event they witnessed. Never the chronicle.
- **The line writer:** a person's kin and grief as family's section 12 has them, so a widow speaks as one; up to two
  words of the place, as today, carried ones included.
- **The game master:** the chronicle digest (section 5), and the world's people's new ties through the people it
  already reads. It may bring a beat forward or propose a complication involving them; it never pairs, weds, makes
  a child or kills anyone: those are the day rule's.
- **The claim check:** refuses a narration that claims a wedding, a birth or a death that wasn't committed, by
  subject (Q-14), as family's section 12 does for the hero's.

## 7. Settings

- **World lives** (section 4): On (new games) or Off (upgraded campaigns). Independent of Family, which governs the
  hero's own family acts; Family Off doesn't stop the world's people's lives.
- **World activity** governs how many lives' events a settlement makes a season (section 4).
- Carried word and the chronicle have no setting: carried word is part of how word travels, and the chronicle only
  records.

## 8. Authoring and the World Forge

- **The world's `family_customs`** gain the words for a death of age and for a newborn, and whether a `couple` may
  have children; kits by era give defaults.
- **The naming examples** for newborns: the world's own names, from its people, sampled by code for the prompt;
  population.md's warning about examples leaking applies.
- **A person may be marked `settled`** by an author: never paired, wed or taken by age, as a person the world needs
  as they are (the old ferryman who must be there when the hero comes). Authored people with a story role are
  protected the same way where an open quest names them.
- **The three bundles:** the starter town's, Aurelia's and Vesper-9's people given birth dates where their lore
  gives ages, so lives has people to work with. Content work, in the author's words.

## 9. What is stored, owners and changes

**Stored in the document** (a new document version, keys named once in `foundation/state/sections.py` and
`access.py`):

- `family.lives`: `{settlement: last season processed}`, so a season is processed once; the newborns waiting for a
  name;
- the World lives setting;
- word's transmissions gain the kind `carried`, with `carrier` (`caravan:<id>`, `person:<id>`); no new section.

**Stored outside the document:** `omnix_rpg_chronicle` (section 5), a new migration (the next free number at build
time), with its repository in `foundation/persistence/`, written by the turn service's commit, carried by transfer,
and with persistence tests on scratch PostgreSQL.

**Owners:**

- **Word** (`rules/word/carried.py`, in word's day and consequence steps): carried transmissions from caravans'
  arrivals and beats' moves; the traveller's telling, read by wayside when it makes a `traveller` card; the lost
  caravan's word. The chronicle's selector (`rules/word/chronicle.py`), pure.
- **Family** (`rules/family/lives.py`, in `family_day`, before word's day): pairing, weddings, births and deaths of
  age; `PersonBorn` and `PersonDied` reduced through `foundation/state/family_book.py`; `DEATH_CHANGES` gains
  `person_died`.
- **Population** writes newborns' names off the turn (a job), folded as `ChildNamed`.
- **Wayside** asks word for a traveller's telling when it makes the card.
- **The turn service** writes the chronicle rows in the turn's transaction; the rewind and restore turns mark undone
  rows.
- **The economy, routines and politics** change nothing: word reads what they commit.

**Changes:** `PersonBorn`, `PersonDied`, `LivesSeason` (a settlement's season processed), and the existing
`KinTied`, `Wed`, `ChildExpected`, `ChildNamed`, and `WordTransmitted` (a `carried` transmission is a new
transmission of an existing word, `records.transmit`, as a crier's and a boast's are; its single arrival comes from a
`carried` builder beside `travel.transmission`, which reaches by weight). Each new type gets an `_examples` entry,
is classified for `HARMS` (`PersonDied` names a person: classified `HARMS`, so the reducer refuses it for a minor),
and is checked by
family's `DEATH_CHANGES` gate.

**Seeds:** each `rng_for(campaign seed, day, purpose, stable_sub_index(subject))`:

| Purpose | Day | Subject |
|---|---|---|
| `lives:pair` | the season's first day | the settlement, then the pair |
| `lives:wed` | the season's first day | the couple's tie |
| `lives:child` | the season's first day | the couple's tie |
| `lives:temper` | the birth's | the child |
| `lives:age` | the season's first day | the person |

## 10. Owner decisions and questions (Q-444 to Q-460)

The last column says what must be settled before which build step (section 13).

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-444 | **Carried word.** A `carried` transmission released at a settlement on the day a carrier arrives from another, carrying up to three (a caravan) or two (a person) of the words that had reached its origin by the day it left, most notable first, then the newest, one band worse than the origin's telling, its naming kept by the bands' rules, made only where it improves on what the settlement has? | Yes. | step 1 (must settle) |
| Q-445 | **Does carried word travel on?** A carried transmission reaches its destination alone, or starts a new transmission from there by its weight? | Its destination alone. Otherwise every word of weight 1 would cross the map on the trade roads, and weight would stop meaning anything. | step 1 (must settle) |
| Q-446 | **People who move.** A person a beat takes to another settlement carries word there on the beat's day? | Yes, two words. | step 1 |
| Q-447 | **Travellers on the road.** A wayside traveller tells the hero up to two words from the settlement at the road's far end, at the carried band, as a hearing (a fifth way to hear), never as a transmission? | Yes. | step 1 |
| Q-448 | **A lost caravan.** Word at its destination, weight 1, on the day it was due? | Yes. | step 1 |
| Q-449 | **Price news.** A caravan's prices stay the economy's counters, apart from word? | Yes, as news-and-reputation.md's section 18 has it. | step 1 |
| Q-450 | **The world's people pair, wed and have children,** off-screen, at each season's turn, in each peopled settlement, by code from their profiles and seeded rolls, at most one pairing, one wedding and one expecting a settlement a season at Standard (two, two and one at Busy; none at Quiet)? | Yes. | step 2 (must settle) |
| Q-451 | **Who is never paired.** Minors, elders, companions, the hero's partner, `direction.protected()`, an authored `settled` person, and anyone with a romance stage with the hero above `none`? Or may the world take someone the hero is courting? | Never someone the hero is courting. At `none`, they are free, and the hero can miss a chance. | step 2 (must settle) |
| Q-452 | **Births among the world's people.** On the world's calendar (270 days), never Brisk; a person made by code with a seeded temper; at most three children of a couple in the settlement; none past the population's cap? | Yes. | step 2 |
| Q-453 | **Deaths of age.** Elders with an exact birth date, by a seeded chance each season rising with age (2% at 60, +1% each five years, at most 25%), raised in a plague's region; never a protected person, a companion, the hero's partner or kin, an officeholder or someone the hero courts; a new `PersonDied` on `DEATH_CHANGES`, so news, grief and estates follow? | Yes. Officeholders die of age later, through politics' succession. | step 3 (must settle) |
| Q-454 | **The setting.** World lives, On for a new game, Off for an upgraded campaign until the player turns it on; independent of Family? | Yes. | step 2 |
| Q-455 | **A newborn's name.** Proposed off the turn by the population writer, checked, folded; described and unnamed until then, or for good if the model is gone? | Yes. No canned names. | step 2 |
| Q-456 | **The chronicle store.** A table outside the document, one row per notable committed event, written in the turn's transaction, never read by a rule? | Yes. | step 4 (must settle) |
| Q-457 | **What the player reads.** The journal's *Chronicle*: what the hero knows (heard, witnessed, their own), by season; the whole of it only after the campaign ends? | Yes. | step 4 |
| Q-458 | **What the game master reads.** A digest of at most 20 rows (the last season's most notable, and those naming the scene's people and places), as untrusted data, in the direction, area, story and arc calls; never the narrator? | Yes. | step 5 |
| Q-459 | **Rewind.** Rows of undone revisions marked `undone_by` the rewind's revision, never deleted, skipped by every reader? | Yes. | step 4 (must settle) |
| Q-460 | **No backfill.** The chronicle starts empty at the build? | Yes. | step 4 |

**To tune through the playthrough and balance suites, not decide:** how many words a carrier carries, the lives
caps by activity, compatibility's threshold, the wedding and birth chances, the chance of death by age, the digest's
size.

## 11. The upgrade

A new document version. The upgrade:

- adds `family.lives`, empty, and the World lives setting, **Off**;
- changes no word, tie, person or age; makes no event for the past;
- adds nothing for the chronicle, which is outside the document (its migration adds the table, empty).

## 12. Gates

**Unit tests:**

- **carried word:** a caravan arriving makes carried transmissions to its destination alone, on its arrival day,
  from the words that had reached its origin by its departure day, at most three, ordered, one band worse, naming
  kept by the bands' rules; none for a word the destination has at the same band or better; a held offence's word
  not carried; a lost caravan carrying nothing and making its own word on the day it was due; one turned back making
  none; a beat's person carrying two words on the beat's day; a traveller's telling heard by the hero, no
  transmission made; one carried transmission per word, settlement and day; the arrival stored and unchanged when a
  road later closes; reputation counting a carried named deed; price news unchanged in the economy's counters.
- **lives:** each pairing condition (minors, elders, partners, `separated` by custom, closed romance, protected,
  courted by the hero, companions, `settled`, kin within three ties) refused; the caps by activity; the ordering and
  the seeded roll; weddings by profile and custom; births by profile, children's count and the population's cap,
  the term on the world's calendar, the born person's ties, home, routine and temper; a name proposed, checked
  (refused for another's name) and folded, described while unnamed; deaths of age only for elders with an exact birth
  date, by the chance and the plague's raise, never a protected person, an officeholder, the hero's kin or someone
  courted; `PersonDied` on `DEATH_CHANGES` (the gate), refused by the reducer for a minor (`HARMS`); family's news
  and estates following a death of age with no blame and no feud; World lives Off making nothing new and a begun term
  coming to its birth; a season processed once; a long absence crossing each season in order.
- **chronicle:** the selector's rows for each committed kind and none for others; the text code's, never a
  narration; the turn's transaction writing the rows (a failed commit writing none); the hero's view filtered by
  heard, witnessed and their own; the whole after the campaign's end; the game master's digest bounded and ordered;
  the narrator never given it; a rewind and a restore marking rows `undone_by` and every reader skipping them;
  transfer carrying it; persistence tests on scratch PostgreSQL (`OMNIX_TEST_DATABASE_URL` set literally).
- **the upgrade:** a campaign at the previous version gains `family.lives` empty and World lives Off; nothing else
  moves; JSONB key order kept.

**Playthrough scenarios (`src/tests/rpg/playthrough`):**

1. A deed of weight 1 carried by a caravan to a town two days away, heard there by the hero from a local, unnamed.
2. A season away with World lives On: a couple paired and wed, a newborn named, an elder's death of age with grief
   and an heir to their stall; the hero hears each as word on coming back, and the chronicle lists what they heard.
3. Someone the hero courts stays unpaired through a year of seasons; someone the hero never spoke to is paired.
4. An upgraded campaign plays as before with World lives Off, and makes the events once it is turned On.
5. A rewind across a season's turn: the season's rows undone in the chronicle, made again by the replayed turn.

**The published-world golden** changes at the version and where a new game's World lives makes events in the
golden's days; explained in the commit. **The production-turn golden** likewise.

**Model gates:** the newborn-name proposal (Haiku low: in the world's script and register, no existing name, no
other world's names); the game master's direction, area, story and arc calls with the digest (proposals still fold at
the same rate; none claims an event not in the digest or the world).

## 13. Build order

1. **Carried word.** The `carried` transmission and its arrivals; caravans, beats and travellers as carriers; the
   lost caravan's word; reputation and lies reading it. No new section; word's tests and the playthrough's first
   scenario.
2. **The world's people's lives: pairing, weddings, births.** The section, the version and its upgrade (World lives
   Off), `lives.py` in family's day, `PersonBorn`, the newborn's name job, the setting.
3. **Deaths of age.** `PersonDied` on `DEATH_CHANGES` and `HARMS`, the chance and the plague, the exclusions;
   family's news, grief and estates following.
4. **The chronicle.** The migration, the repository, the selector, the turn service's write, rewind and restore
   marking, transfer, the journal's *Chronicle* page and the epilogue's whole view.
5. **The game master's digest.** The digest in the direction, area, story and arc calls, and their model gates.

Each step updates the RPG system map (`scripts/rpg_system_map_data.py`) for the files it adds, and
`docs/rpg/current-state.md` and the roadmap's section 11 as it lands.

## 14. Out of scope

- Gossip person to person, and a person carrying word on foot without a beat (news-and-reputation.md, section 18).
- People moving home on their own, migrations between settlements, and a settlement growing or shrinking beyond
  births and deaths.
- Officeholders dying of age (later, through politics' succession), and deaths of illness beyond a plague's raise.
- The world's people separating or ending their marriages on their own; affairs; plural marriage.
- The world's children growing up into lives of their own within a campaign beyond ageing on the calendar.
- A chronicle the player writes or edits; a world's authored pre-history in the chronicle; rebuilding it from old
  turns' patches.
- The game master acting on the chronicle beyond proposing through its owners.

## 15. The test of success

A player can do something small in one village and hear it told, a little wrong, in a town the trade road reaches.
They can come back after a long journey to find that people married, had children and died while they were gone,
by the world's own rules, with nobody the story needed taken from them. And they can open the chronicle and read
the world's last year as their hero knows it, with no line in it the game didn't commit.
