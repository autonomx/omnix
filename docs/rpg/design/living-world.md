# The living world: word brought by travellers, the world's people's own lives, and a chronicle

Status: **sixth draft, 2026-12-17; agent review against `main` SATISFIED in its third round (rounds 1 and 2 NOT
SATISFIED; every finding checked against the code, and all but one held and are taken); forwarded review 1 taken
(one blocking finding the agent review missed); agent round 4 NOT SATISFIED and taken; agent round 5 SATISFIED,
its minor points taken; forwarded review 2 taken (one blocking, two important); agent rounds 6 and 7 NOT
SATISFIED and taken; **agent round 8 SATISFIED**, its minor points taken; forwarded review 3 taken (three
clarifications); **agent round 9 SATISFIED**; Q-444 to Q-463 decided by the owner 2026-12-17, every
recommendation accepted; built 2026-12-17, all five steps of section 13, on branch `rpg-living-world`
(model gates owed).** The owner asked
for it on 2026-12-17, after family, news and reputation, and ambient talk were built and merged to `main` (document
version 54): "create a new plan file for that", where "that" was the review's third step. That step named what
those three plans left out of scope, and what the world now most visibly lacks:

- **word brought by travellers:** news reaches a settlement only by its own weight over the roads. A caravan, a
  person who moves and a traveller met on the road bring nothing (news-and-reputation.md, Q-424 and section 18);
- **the world's people's own lives:** no one in the world courts, marries, has a child or dies of age unless the
  hero is involved. The world's people with a birth date grow older and never die of it (family.md, section 18);
- **a chronicle:** what happened in the world is kept only as long as the document needs it. Word is dropped 60 days
  after its last arrival (Q-425) and the causal runtime keeps 12 events. Nothing records the campaign's history for
  the player or the game master.

**The heart of it is one rule, the same as the three plans it extends: code decides what happens; the model never
decides.** A caravan brings word because it arrived; a couple weds because their profiles and a seeded roll say
so; a chronicle row is a committed change written down. The model's only new work here is a newborn's name, a
proposal checked like any other.

**This plan revises a decided answer.** Q-424 (news-and-reputation.md) decided that "travellers don't carry word".
Q-444, Q-446, Q-447 and Q-448 revise it for caravans, people moved by a beat or the game master, and travellers
met on the road; the owner accepted them on 2026-12-17.

Every number is a first value for the playthrough suite to tune, not an owner decision.

**Review history:**

- **First draft (2026-12-17):** carried word (caravans, people moved by a beat, travellers on the road), the world's
  people's lives (pairing, weddings, births, deaths of age), the chronicle outside the document; Q-444 to Q-460.
- **Agent review round 1 against `main` (2026-12-17): NOT SATISFIED; 4 blocking, 10 important, minor findings.**
  Section 0's facts held. Each finding was checked against the code. One did not hold: `direction.protected()` does
  include minors (`direction.py`, `found |= minors(simulation)`), so section 2's wording stands. The rest are taken:

| Finding | Where it is answered |
|---|---|
| **Blocking:** the kind `carried` exists: the hero passing word on (`tales._carry`, Q-421), which travels on by weight | the new kind is **`brought`**, with a `carrier`; why the hero's travels on and a carrier's doesn't (section 3) |
| **Blocking:** carries chain hop by hop at `distant`, never stopping, each one resetting Q-425's clock; one band worse ignores the journey's length (`band_of_days`, `telling.py:27`) | the band is the worse of the origin's band one step down and the journey's `band_of_days`; nothing at `far` or `distant` is brought; a brought telling is never brought on; at most three brought transmissions per word; a brought arrival doesn't move the drop clock (section 3); Q-445 |
| **Blocking:** `ChildExpected` and `ChildBorn` are the hero's: care, closeness, "Your child…", `in_play` (Brisk), and the same id | the world's terms in `family.lives.expecting`, born on their due day by family's day rule, `PersonBorn` with its own id and never `in_play`; `name_child` limited to the hero's own children (section 4) |
| **Blocking:** population profiles have no `marriage` or `children`, and made people's birth dates are approximate, so lives makes almost nothing | a missing `marriage` or `children` reads as `willing` (the profile writer's own words for "most people"); deaths of age read any birth record, approximate included (section 4); Q-452, Q-455 |
| the word of a death: `deeds.py` makes `death:` word only for two classes and only on a turn the hero saw; `records.DEATH_CHANGES` is a second list the tests hold equal to family's | a `PersonDied` branch in `family_word`, released at once; `PersonDied` on both lists (section 4) |
| an off-screen death's news dated from the hero's place at the turn's end; ties ended only in the consequence step, after the whole tick | `PersonDied` carries its place and day; family's news reads them; lives draws the news and ends the ties in its own day rule (section 4); Q-456 |
| word's day sees no changes and `BeatAdvanced` has no origin; the game master's `fold_move` makes `BeatAdvanced` too | `routines.advance` and `fold_move` make the brought transmission from the place before the move, through word's maker (section 3); Q-447 |
| caravans `arrived` home too; a lost row is pruned 7 days after its loss (`CARAVAN_KEPT_DAYS`) | arrivals filtered on `at` = the destination; the lost word made at the loss, released on the due day as held word (section 3) |
| the chronicle's write path: talk lines are queued after the commit; `turn_pipeline.changes` is reported, not whole | the selector runs on the turn's whole applied list in `run.py`; rows written inside `commit_turn`'s unit of work, skipped on an idempotent replay; none on the upgrade's commit (section 5) |
| `undone_by` breaks when a save point on an abandoned line is restored | rows shown by the current revision's line of descent, never by marks (section 5); Q-462 |
| seasons: six a year by default, uneven, a world's own; chances a season compound | chances stated a year, converted by each season's length; `family.lives` keeps an absolute season index (section 4) |
| the arc's cast and brokers' keepers are not protected; no person-to-person regard for a blessing | both excluded by reading their owners; a custom's blessing applies to the hero only (section 4); Q-453 |
| transfer: old revisions, untrusted text reaching the game master | imported rows take the import's revision, clamped and validated as talk rows are (section 5) |
| Q-424 decided "travellers don't carry word" | said at the top and in Q-444 |
| minor: "being there when it arrives" doesn't exist; the traveller's is a sixth way to hear and needs its own reading and a road; owner tables; the cap at expecting; both parents alive; "five events a season"; a row's text; `witnessed`; where the selector lives; seeds; the claim check gate; deletion and retention | sections 3, 4, 5, 9, 12 |

- **Agent review round 2 (2026-12-17): NOT SATISFIED; 3 important, minor findings.** Every round-1 fix was checked
  and held, the withdrawn finding confirmed withdrawn. Taken in this third draft:

| Finding | Where it is answered |
|---|---|
| **Important:** ending a dead elder's ties in the day rule disinherits the spouse: estates are settled by the consequence step, and `estate_heirs_of` counts only a partner tie not ended | the day rule settles the estate first, then the news, then the ties; the consequence step's `estates()` skips the person by its `done` guard (section 4); Q-456 |
| **Important:** compaction deletes turn rows up to its base while pinned save points below it stay restorable, so parents can't be read from turn rows | `commit_turn` writes each revision's parent into the chronicle's own `omnix_rpg_chronicle_lines` (section 5); Q-462 |
| **Important:** an import flattening every row onto one line counts abandoned lines' rows | export takes only the current line's rows (section 5); Q-463 |
| minor: the lost caravan's word is a `due` row, not word's `HELD` (crime's); keepers in `brokers/world`, the cast `arc/threads.cast_of`; `MECHANIC_OWNERS` not needed; a made person's origin at home; a move's journey days; travel's `target` passed to wayside; an economy change spanning days; the year's count for the caps; `PersonBorn` and notable weight in `family_word`, the lives `Wed`'s place; the name proposal's kind, fold and queue; `_dropped`'s filter listed | sections 3, 4, 9 |

- **Agent review round 3 (2026-12-17): SATISFIED.** Every round-2 fix was checked against the code and holds. Its
  four minor points are taken: the repository's `commit_turn` writes the parent for every commit, the upgrade's
  included; a term's start day kept on the born child for the year's count; `brought_through` starting at the
  current day when absent; the line read in one recursive query (sections 4, 5, 9).
- **Forwarded review round 1 (2026-12-17): "direction approved; revise with three findings before treating it as
  implementation-ready".** Its claims were checked against `main` and hold. Taken in this fourth draft:

| Finding | Where it is answered |
|---|---|
| **Blocking:** `commit_turn` is not the only place a revision moves: an out-of-turn document edit saves the next revision (`session_records._write_session`, `session_records.py:177-199`) and archiving increments it (`session_records.py:363-364`); round 3's claim was wrong, and the line of descent would break at either | recording a revision's parent is a shared persistence operation, `record_revision`, called by all three paths in their transactions, with a gate that every statement writing a campaign's revision calls it (section 5); Q-462 |
| **Important:** pairing must reserve both people, since the reducer checks `partner_free` change by change and a second tie would refuse the tick; births must count open terms against the settlement's cap and the couple's three, and one open term a couple | section 4, with tests (section 12) |
| **Important:** `witnessed` decides what the player may read, and the hero's final place after a tick proves nothing | `witnessed` only from code-recorded evidence; off-screen events known only through a `WordHeard` (section 5) |
| the naming job needs an idempotency key, a bounded retry and its route into the folds | its contract: key `lives_name:<child>`, a budget of two calls claimed durably, the `lives_name` fold (section 4) |
- **Agent review round 4 (2026-12-17): NOT SATISFIED; 2 important, minor findings.** A search of the whole
  repository found the three revision-moving updates complete, and four inserts that make roots. Taken:

| Finding | Where it is answered |
|---|---|
| **Important:** the gate as written can't pass: four inserts write the revision and can't call `record_revision`; archiving runs on a raw connection | the four roots listed; the gate requires `record_revision` for every `UPDATE` setting `revision` and an allowlist for every `INSERT`; `record_revision` takes a connection (section 5) |
| **Important:** `witnessed` rested on the hero among a word's witnesses, which the deeds maker never records (`deeds.py:95-111`) | evidence is the deeds step on a turn with `seen`, and a hearing where a word was made (section 5) |
| **Important:** the naming job's key `lives_name:<child>` repeats across campaigns and across a rewind's replayed birth, leaving the newborn unnamed for good | the key names the campaign and the birth's revision (section 4) |
| minor: where the budget of two is kept; `_write_session`'s second branch; tests for an import's and a legacy restore's roots | `omnix_rpg_lives_names` (section 4); sections 5, 12 |
- **Agent review round 5 (2026-12-17): SATISFIED.** Every round-4 fix holds: the three updates and four roots are
  the whole list, the gate is implementable, the deeds maker's words carry `source="seen"` and nothing else's do,
  and the naming key and budget match talk lines'. Its four minor points are taken: the `source` field named, the
  gate's scan scope (`src/`, `scripts/`, `.sql`, `SET` only), the budget rows cascading with their campaign, and no
  budget rows exported (sections 4, 5).
- **Forwarded review round 2 (2026-12-17): "approve the architecture, with three final amendments".** Each claim
  was checked against `main` and holds. Taken in this fifth draft:

| Finding | Where it is answered |
|---|---|
| **Blocking:** a caravan's word read at its arrival may be gone: `_dropped` drops a word 60 days after its last arrival (`day.py:202-216`) and a route's days have no bound (`routes.py:80`), so what the origin was telling when the caravan left can be dropped on the road | word takes a **cargo** at departure, in its own section, keyed by the caravan, and a word in a cargo is never dropped until the cargo is told or cleared (section 3); Q-444 |
| **Important:** "processed once a season" and "born on the due day" are two operations; a term due mid-season must not wait for the next season's turn | `lives` has a daily step (births due that day, whatever the setting) and a seasonal step (pairing, weddings, new terms, deaths of age), the daily one first (section 4) |
| **Important:** chronicle rows written by the service beside `commit_turn` could still be inserted on an idempotent replay | the rows are an argument of `commit_turn`, as `folded_proposals` are, inserted after its conditional `UPDATE` succeeds, with the turn row and the parent (section 5) |
| found in taking it: with the cargo, an 80-day caravan's word would be dropped the day after it arrived, since a brought arrival didn't move Q-425's clock (round 1's answer to unending chains) | a brought arrival counts toward the clock like any; the chain round 1 feared can't form, since a brought telling is never brought on and a word has at most three (section 3); Q-445 |
| tests: a caravan journey past 60 days, a person moved twice in one day, Family Off with World lives On, a birth between seasons' turns, the same submission twice, a restore below compaction's base | section 12 |
- **Agent review round 6 (2026-12-17): NOT SATISFIED; 1 blocking, 1 important, minor findings.** It confirmed that
  the departure-day rebuild is sound (`departed` is never rewritten), that brought arrivals counting toward the
  clock are bounded, that the tick runs its day rules once a midnight in order, that Family Off doesn't gate
  `family_day`, and both callers of `commit_turn`. Taken:

| Finding | Where it is answered |
|---|---|
| **Blocking:** a cargo could pin a word for ever: caravans leave a town weekly on routes often longer than a week, and a cargo took words with no brought transmission left or past their clock | a cargo takes only a word with a brought transmission left whose clock still runs at the departure; a word's life is then bounded (section 3) |
| **Important:** nothing wrote `word.cargo` or `brought_through` (AL019) | the change `WordCaravansRead`, reduced as `challenged` is, with its `_examples`, `CHANGE_WRITES` and `HARMS` entries (sections 3, 9) |
| minor: a long economy catch-up can create and prune a caravan word never sees; `due <= day`, not `==`; `lives` reduces between its two steps as `home_day` does; what stops a second chronicle insert when `submission_open` skips the replay check; citations | sections 3, 4, 5, 12 |

- **Agent review round 7 (2026-12-17): NOT SATISFIED; 1 important, 2 minor.** Every round-6 fix holds against the
  code, and the life bound holds once a brought arrival restarts the clock (a brought telling is never taken into a
  cargo, and each departure needs a brought transmission left). Taken:

| Finding | Where it is answered |
|---|---|
| **Important:** in a catch-up, a cargo taken and told in one reading, of a word eligible at `departed` and past its clock today, puts a `WordTransmitted` and a `WordDropped` of one word in one list, and the reducer refuses the tick | the reading runs before `_dropped` and passes it its cargoes and transmissions as pending (section 3), with a test |
| minor: a turned-back caravan pins a word for twice its route plus its wait; one reading taking and clearing one cargo | the bound stated with the way home; a cargo taken and told in one reading is never stored (section 3); tests (section 12) |
- **Agent review round 8 (2026-12-17): SATISFIED.** Every round-7 fix holds; pending passed to `_dropped` doesn't
  conflict with `_due` or `_exposures`. Its two minor points are taken: the reading is given the day's releases as
  pending, so a word released today at an origin is in a cargo leaving today; a lie brought today is exposed at the
  next day's reading, dated from its arrival, which is accepted (section 3).
- **Forwarded review round 3 (2026-12-17): "approve the architecture; add the seasonal-cursor and first-read
  boundary rules, and make the transfer-root behaviour explicit; then ready for implementation".** Each point holds:
  the draft left them implicit. Taken in this sixth draft:

| Finding | Where it is answered |
|---|---|
| **Important:** `family.lives.season` had no initial value: a new game opening mid-year, World lives turned On after years Off, and a settlement appearing late could each read as a backlog of seasons | a settlement with no cursor gets the current season as its baseline, no rolls; a new game's opening season is not processed; the season step moves the cursors while World lives is Off, so turning it On rolls nothing for the past (section 4) |
| **Important:** the first reading of the caravans skipped the current day by "after `brought_through`", unstated | the cut-in day stated: events on or before it are ignored, the next day's are the first read (sections 3, 9) |
| clarify: how imported rows at the import's revision are on the line, which has no parent row for a root | the line's query is seeded with the current revision itself; no root needs a row (section 5) |
| tests: a new game mid-season, World lives turned On mid-campaign, a late settlement; the cut-in day and the next; export, import, open, commit, both shown | section 12 |
- **Agent review round 9 (2026-12-17): SATISFIED.** The three clarifications hold: a campaign's revision only
  rises, so rows at the current revision are on its line, and a restore to a save point before the build counts no
  stale rows; the population's units show a settlement coming into the world; the cut-in day fits the catch-up
  rules. Its three minor points are taken: the goldens' `LivesSeason` and `WordCaravansRead` changes named; a
  caravan on the road at the build, lost after the cut-in day, still making its lost word; a test of a restore to a
  save point made before the build (sections 3, 12).

**Decided (2026-12-17):** Q-444 to Q-463, every recommendation in section 10 accepted (the owner: "yes", to "Do
you accept the recommendations for Q-444 to Q-463?"). Q-444 to Q-448 revise Q-424's "travellers don't carry word"
(news-and-reputation.md) for caravans, people moved by a beat or the game master, and travellers on the road.
**Open:** none. The next free question number is Q-464.

## 0. Why: what the engine has today

- **Word travels by weight alone** (news-and-reputation.md, section 4; `rules/word/travel.py`). A transmission's
  arrivals are worked out once, when it starts: every settlement within its weight's reach (`REACH`,
  `travel.py:25`: weight 1 the settlement only, 2 two days, 3 five, 4 ten, 5 thirty), on the quickest open path,
  divided by the era's means of word where it covers both. A telling's band is read from its days
  (`telling.band_of_days`: 0 `here`, up to 2 `near`, up to 9 `far`, beyond `distant`). **Weight-1 word never leaves
  its settlement,** however much trade passes through.
- **The hero can carry word** (Q-421, `rules/word/tales.py:232-257`): a transmission of kind `carried`, from the
  settlement where the hero tells it, at their best telling, travelling on by the word's weight, once per word and
  settlement. That is the hero's deliberate act. No one else carries word: Q-424 decided "travellers don't carry
  word".
- **Caravans bring price news, their own way** (world-economy.md, section 17; `rules/economy/caravans.py`
  `_word`/`_heard`), kept in the economy's counters (`economy/story.NEWS`) for traders, not as word. A caravan is a
  row in the economy book's `caravans` part: origin, destination, route, departure day, state (`travelling`,
  `waiting`, `returning`, `arrived`, `lost`) and, once `arrived`, where (`at`: its destination, or its origin for one
  come home). Its loss day is rolled at departure. A row is pruned `CARAVAN_KEPT_DAYS` (7, `figures.py:96`) after it
  ends.
- **People move by beats, not journeys** (`rules/routines.py`). A beat reached (`routines.advance`, which already
  calls word's maker for the beat's word, `routines.py:314`) can take its person to another place, where they keep
  from then on. The game master's `fold_move` makes the same `BeatAdvanced` (`routines.py:202`). `BeatAdvanced`
  names the new place, not the old.
- **Travellers on the road** are a wayside card kind (`rules/wayside.py`, `traveller`): a stranger with wares, made
  for the encounter, gone when it ends. A wayside encounter records its place and region only.
- **How the hero hears** (`WordHeard.how`, `changes.py:979`): five ways today (asked, paid, overheard, a messenger,
  being where a source makes word: `records.hear_there`). A word's arrival in a settlement never makes the hero hear
  it by itself.
- **The day's order in the world tick** (`session/turn/world_tick.py:137-153`): beats, the arc, upkeep, the
  economy's day, brokers, family's day (`family_day`), carrying, then word's day (`word.day.daily(simulation,
  day)`), each folded before the next. Word's day is given the folded simulation, not the day's changes.
- **Family's events as word** (`rules/word/world.py:235-261`): the hero's wedding, a match and a birth to the hero
  are word, weight 1, written by code. The word of a death is made by the hero's deeds step (`deeds.py:180-190`) for
  `PersonFinished` and `CompanionDied` only, and only on a turn the hero saw. Deaths are listed twice and held equal
  by a test: `foundation/state/family_book.DEATH_CHANGES` (family's news, grief, feuds, estates) and
  `rules/word/records.DEATH_CHANGES`. A `death:` word is never dropped (`word/day.py:208`).
- **Family's births are the hero's** (`foundation/state/family_book.py:198-214`, `rules/family/home.py:132-172`):
  `family.expecting` is read every day, and its birth is a `ChildBorn` with care, closeness, the hero's message and
  `in_play: True` (Brisk ageing, `kinship.py:264`), id `person:born:<parent>:<day>`.
- **The world's people age** where they have a birth record (`kinship.AGES`: youth 12, adult 18, elder 60). Made
  people's records are approximate (`family/ages.born_from_age`, `exact: False`), authored ones exact where the
  author gave an age. **No one dies of age,** and no one in the world pairs, weds or has a child: family's section
  18 left it out, and politics' `marriage` move makes matches for the hero only (`rules/politics/matches.py`).
- **Population's profiles** carry a bio, temperament, values and the like (`population_authoring.py:46`), never
  `marriage` or `children`; `EXTENDED` profiles add leanings, romance and exclusive (`profiles.py:205`). The profile
  writer calls `willing` what "most people" are (`person_profile_authoring.py:52`). At most `MAX_COUNT` (120) people
  a unit (`population.py:37`).
- **The calendar** has six seasons of 60 days by default (`foundation/core/seasons.py:16`); a world may give its own,
  uneven ones.
- **What history is kept:**
  - the word section drops the world's word 60 days after its last arrival (`word/day.DROP_DAYS`), unless the hero
    heard it, it is about the hero, or a kept lie contradicts it (Q-425);
  - the causal runtime keeps its latest 12 events (`world/causal_runtime.MAX_KEPT_EVENTS`);
  - each turn row in PostgreSQL keeps its command, its state hashes, a presentation record of at most 20 KB
    (`session/foreground_turn_record.py`) and, since migration 0158, the JSON Patch of its state change
    (`state_delta_jsonb`), from which rewind rebuilds an earlier document. **The history is recoverable, but only as
    document diffs, not as events.** The turn result's `turn_pipeline.changes` are the reported changes
    (`run.py:90-93`), which drop what a world tick's and the economy's changes hold;
  - rewind and restore write a new revision whose document is an earlier one's (rewind.md); save points are listed
    whatever line they are on (`rpg_repository.py:782`), so a restore can return to an abandoned line.
- **The game master's history:** the arc prompts read the world's knowledge whose topics are history topics
  (`rules/arc/acts.HISTORY_TOPICS`); the direction call reads the scene, the stalled story and the economy's event
  kinds. None of them is told what happened in the world last season.
- **Ambient talk** voices word that has reached the hero's settlement and what is said of the hero, and changes
  nothing (ambient-talk.md). Whatever this plan makes word, it can talk of, unchanged.

What is missing is the trope: a town hears of a killing three towns away because a carter brought it; the smith the
hero helped last spring has married and has a newborn; the old ferryman the hero knew has died, and his daughter
runs the ferry now; and the player can open the year's chronicle and read what the world went through, as far as
the hero knows it.

## 1. What the player experiences

**A medieval world.** The hero finished a bandit at a ford, a deed of weight 1: it stays at the nearest village. A
week later, in the market town a day and a half away, a carter who came up from that village is talking about it
at the inn. The hero overhears it in the *Around you* strip, a little wrong, and unnamed.

**A long journey.** The hero comes back to the river town after most of a year away. The baker's daughter, whom
the hero spoke with once and never courted, has married the cooper and is expecting. The old ferryman has died; his
son keeps the ferry and the town still talks of the funeral. The hero is the one who missed it.

**A cyberpunk city.** A fixer's runner who moved from the Undertone to Meridian Stack, a goal's beat, brings the
blackout's word with him. The district hears it the day he arrives.

**The chronicle.** The journal's *Chronicle* lists, season by season, what the hero knows happened: the council's
decision, the war declared in the south, the wedding at the mill, their own deeds as the world told them. Things
the hero never heard of are not there. After the campaign ends, the epilogue opens the whole chronicle.

Across every world:

- **Word goes where people go,** not only where its weight would take it, and it wears out on the way.
- **The world's people live their own lives,** at the world's pace, and the hero sees the results when they come
  back.
- **Nobody the story needs is taken:** companions, the main story's cast, the people open quests and brokers need,
  officeholders, and anyone the hero is courting are never paired off or taken by age.
- **The world remembers what happened,** and the player can read it, as far as the hero knows.

## 2. Principles

- **One owner per mechanic.** Word is word's (`rules/word/`); kin, couples, births and deaths of age are family's
  (`rules/family/`); caravans are the economy's; people's places are routines'. Each part of this plan is built by
  the owner it extends, never as a second system beside it.
- **Fixed when told** (Q-409). A brought transmission's arrival is set when it is made and stored, like every other.
- **Every event is a turn's change.** Off-screen lives happen in the world tick's day rules, as changes, reduced by
  the reducer and saved by the turn's commit; nothing happens between turns.
- **Seeded and by day.** Rolls are `rng_for(campaign seed, day, purpose, stable_sub_index(subject))`, with this
  plan's purposes in section 9. A long absence crosses its days and seasons in order.
- **Children are never in danger** (family.md, Q-387). Births never fail, nothing ends a term, no minor dies of
  anything, and no minor is paired. `direction.protected()` already holds every minor.
- **The story's people are protected.** `direction.protected()`, the main story's cast, brokers' keepers,
  officeholders and anyone with a romance stage with the hero are never paired by this plan or taken by age.
- **The chronicle is a record, never a state.** It is written from committed changes, read for presentation and
  the game master's context, and never read by a rule. It is outside the document, so it never changes a campaign's
  stored shape or a turn's hash.
- **No world's content in the engine (AL021).** Words for weddings, births and deaths are the world's
  `family_customs` and its words for word; the engine's are defaults by era.
- **A new stored section is a new document version,** with its upgrade in `session/upgrades/`.

## 3. Word brought by travellers

**A new kind of transmission, `brought`** (Q-444): word that someone who came from another settlement brings into
one, released there on the day they arrive, with a `carrier` (`caravan:<id>`, `person:<id>`). **It reaches that
settlement alone** (Q-445). That is the difference from the hero's `carried` (Q-421): the hero tells the word on
purpose, at their best, once per settlement, so their telling travels on by the word's weight; a carrier only
passes on what their town was saying, by the way, and it goes no further.
 **Its band and naming** (Q-445): the worse of the origin settlement's band one step down (`here` becomes `near`) and
the journey's own band (`band_of_days` of the journey's days: a caravan's days on its route; for a person moved by a
beat or the game master, who makes no journey, `arrival_days` between the two settlements), so a nine-day caravan
brings `far`, as weight would have. Naming follows the bands' rules (news-and-reputation.md, section 5): a band that
drops names
drops them.

**What is brought:** the words that had reached the carrier's origin settlement by the day they left, told there
at `here` or `near` (nothing at `far` or `distant` is passed on), not by a `brought` transmission (**a brought
telling is never brought on**: no word crosses the map hop by hop), not held or struck there (crime's
`report_due`, as for any transmission), and improving on the destination: a word that hasn't reached it, or has
only at a worse band, or unnamed where this telling names. Most notable first, then the newest, at most three for a
caravan and two for a person. A caravan's cargo is cut to its most notable when it leaves; what a person or a
traveller brings is chosen from everything new to the destination, never from a list cut first. **A word has at most three `brought` transmissions in all.** A brought arrival
**counts toward Q-425's drop clock** like any arrival, so word brought late is kept 60 days where it came, as word
that arrived by weight is. Its reach is bounded all the same: a brought telling is never brought on, and a word has
at most three, so the latest of them plus 60 days is the most it is kept for.

**A caravan's cargo, taken at departure.** What a caravan brings is what its origin was telling when it left, and
by its arrival that word may be gone: `_dropped` drops a word 60 days after its last arrival (`day.py:202-216`) and a
route's days have no bound (`routes.py:80`). So word takes the caravan's **cargo** when it leaves:

- **the cut-in day:** the day word first reads the caravans, `brought_through` absent, is set as
  `brought_through` and read as already done: departures and arrivals on or before it are ignored, and the first
  caravan events read are the next day's. So no caravan already on the road at the build brings anything (it has
  no cargo), with no attempt to tell two events of that one day apart. Such a caravan lost after the cut-in day
  still makes its lost word (section 3's lost caravan): the loss is read after `brought_through`, and its word
  needs no cargo;
- word's day rule reads every caravan row whose `departed` day falls after `word.brought_through` (one economy change
  can span days, so a departure is read on the day word sees it, from the origin's arrivals on or before `departed`),
  and stores `word.cargo[<caravan id>]`: `{origin, destination, departed, words: [{word, band, named}]}`, the
  origin's tellings judged then (at `here` or `near`, not brought, not held or struck), **only of a word that still
  has a brought transmission left and whose drop clock still runs at the departure** (its last arrival plus
  `DROP_DAYS` not before `departed`), most notable first, then the newest, **at most six** (twice what it can
  bring, since by its arrival the destination may have some already);
- **a word in a cargo is never dropped:** `_dropped` skips it, as it skips held and due words. It is bounded: six a
  caravan, and the caravans on the road are the economy's, bounded by its trips. Since only a word whose clock
  still runs is taken, caravans leaving a town every week can't keep an old word pinned for ever: a word's life is
  at most its last arrival plus 60 days plus one pinned journey (out, up to `WAIT_DAYS` of waiting, and, for a
  caravan turned back, the way home, `caravans.py:99-108`), and its brought arrivals, at most three, each restart
  the clock once (a word's life is at most its last arrival by weight A, plus 60, plus three times P + 60, plus P,
  where P is the longest pinned journey);
- word's reading of the caravans is one change of its own, **`WordCaravansRead`** (`{through, taken, cleared}`:
  the day read through, the cargoes taken, the cargoes cleared), reduced into `brought_through` and `cargo` as
  `challenged` has its own path (`reducer.py:3276-3277`); the brought transmissions it tells are `WordTransmitted`.
  A cargo taken and told in the same reading is never stored: it is left out of `taken` and `cleared`;
- **the reading's place in word's day** (`day.daily`, `day.py:122-127`, whose list the tick reduces once,
  `world_tick.py:153`): after the releases and exposures, given their changes as pending (so a word released today at
  a caravan's origin is in the cargo of a caravan leaving today), **before `_dropped`**, and its cargoes and brought
  transmissions are passed to `_dropped` as pending, as `_exposures` is given the changes before it. `_dropped` reads
  the document as it was before the day's list, so without this a cargo taken and told in one catch-up reading, of a
  word eligible at `departed` and past its clock today, would put a `WordTransmitted` and a `WordDropped` of one word
  in one list, and the reducer would refuse the tick (`reducer.py:3234-3236`). A word in a pending cargo or brought
  in the reading is not dropped that day. A lie brought today is exposed at the next day's reading, since
  `_exposures` runs first, dated from its arrival (`R.expose`); this is accepted;
- **at the caravan's arrival** at its destination, word judges each cargo word against the destination as it is
  then (improving on it, and the word's three brought transmissions not used), brings the best three at the band
  stored and the journey's, and clears the cargo;
- a cargo is also cleared when its caravan comes home (`arrived` with `at` its origin), is lost (when its lost word
  is made), or its row is gone;
- the cargo is word's, in word's section, keyed by the caravan's id; the economy's row is unchanged and never
  written by word, and its price news stays on it as today (Q-450). A caravan on the road when this is built has no
  cargo and brings nothing.
- **word sees a departure on its own day** when the economy runs a day at a time, as it does in the world tick
  (`world_tick.py:141-153`: the economy's day, then word's; caravans arrive in the economy's second step and leave
  in its eighth, `caravans.py:5-16`), and a caravan that leaves and arrives inside one economy change of a few days
  has its cargo taken and told in the same reading. **When the economy catches up over many days at once**
  (`world.py:872`), the cargo is rebuilt from the origin's arrivals at `departed`, but a word word already dropped
  on a day between is not brought back, and "held or struck" is read as it stands at the reading; a caravan whose
  whole life, and its pruning 7 days after (`CARAVAN_KEPT_DAYS`), falls inside one catch-up is never seen, brings
  nothing, and its loss makes no word. This is accepted: a catch-up is rare, and nothing it misses is wrong, only
  untold.

A person moved by a beat or the game master, and a traveller on the road, tell on the day word reads them, so they
take no cargo.

**The carriers:**

| Carrier | Origin | When it tells | Made by | Reads |
|---|---|---|---|---|
| **a caravan** | its origin market's settlement, on its departure day | its arrival day, at the destination's settlement | word's day rule, which runs after the economy's day (`brought.py`) | the economy book's `caravans` rows: at their `departed` day, to take the cargo; `arrived` **with `at` the destination** (a caravan come home brings nothing), to tell it; every one whose departure or arrival day falls after the last day word read them (`word.brought_through`), since one economy change can span several days (`world.py:872`) |
| **a person moved by a beat** (Q-446) | the settlement they were in before the move | the beat's day, at the settlement the beat took them to | `routines.advance`, through word's maker, from the place before the move (a change to routines: one call) | the person's place in the simulation the move is planned on (`whereabouts`), or, for a made person at home with no place (`routines.py:171-174`), the settlement of their row's `location_id`, as family's news reads it (`news.py:168`). A person moved twice in one day brings word from where they were before the first move |
| **a person moved by the game master** (Q-447) | as a beat's | as a beat's | `routines.fold_move`, the same call. The move holds for a day, then the person's own day has them again (routines.md) | as a beat's |
| **a traveller met on the road** (Q-448) | the settlement the hero's journey is heading for (the traveller is coming from it): travel passes its `target` to `wayside.due` and `open_encounter`, which aren't given it today (`resolution.py:249`, `travel.py:936`); else the nearest settlement to the encounter's place by open path | when the hero meets them: a **hearing**, not a transmission (the traveller leaves the world with the card) | wayside, asking word's new reader `traveller_tells` when it makes a `traveller` card | the origin's telling, at the brought band, up to two words |

A traveller passes over a true word of the hero's own deed that names them: it is no news to the one who did it.
A lie told of them, or a deed told without their name, they do hear.

**A traveller's telling is a sixth way to hear** (Q-448): `WordHeard.how` gains `traveller`. It is read by its own
function, since `records.hear` works out the band at the settlement given, and the traveller's band is the
brought one.

**A lost caravan** (Q-449) brings nothing. Its loss is word of its own, made when the loss happens (the row is
pruned 7 days later, which can be before it was due): weight 1, act `lost`, at the destination, released **on the
day it was due** as a `due` row (`records.releases`, released by word's `_due`, `day.py:130-143`; not word's
`HELD` part, which is crime's): "the caravan from the origin never
came", in the world's words, written by code.

**Price news stays the economy's** (Q-450). A caravan's prices go into the economy's counters as today, apart from
word.

**Where the hero meets brought word:** asked for news, paying for it, overhearing it (ambient talk), and from a
traveller. Reputation reads a brought arrival like any arrival, where it names the hero; a deed brought far may
make the hero known where its weight wouldn't have, at the band the journey allows. A lie brought to a settlement is
believed there, and exposed there only on that settlement's evidence (Q-428). Crime's notice and family's kin news
are not word that is brought: they keep their own days (Q-409, Q-430).

## 4. The world's people's own lives

**A new part of family's day rule, `lives`** (`rules/family/lives.py`), in `family_day`, before word's day. It is
**two steps, run every day, in this order:**

1. **the day's births:** every world term whose due day has come (`due <= day`, as the hero's are read,
   `home.py:141`) is born (below), whatever the World lives setting. A birth never waits for a season's turn: a
   term due in a season's middle is born on its day, and a long absence crosses each due day in order, interleaved
   with the seasons' turns by day (the tick runs its day rules once for each midnight crossed, in order,
   `world_tick.py:239-246`);
2. **a season's turn:** each settlement whose people are in the world (population folded or authored), in id
   order, whose season has turned since it was last processed, is processed **once a season**: pairing, weddings,
   new terms and deaths of age, only while World lives is On. While it is Off, the step still runs and only moves
   each settlement's cursor to the current season (`LivesSeason`), with no rolls.

`family_day`'s result is reduced once (`world_tick.py:148`), so `lives` reduces its births before its season's
turn, as `home_day` reduces between its steps (`home.py:483-489`): the season's turn counts the day's newborns
among the couple's children, the open terms and the settlement's `MAX_COUNT`.

`family.lives.season` keeps each settlement's last **absolute season index** (the year times the world's season
count, plus the season), so a world's own uneven seasons, and a long absence crossing many, are each counted once
and in order. Chances are stated **a year** and converted by each season's length (`1 − (1 − p)^(length ÷ the
year's days)`), so six seasons a year or four come to the same thing.

**The cursor's baseline.** An empty cursor never means "every season since the calendar began". A settlement
with no entry in `family.lives.season` (every settlement of a new game on its first day, of an upgraded campaign,
and a settlement whose people first come into the world later) gets the **current absolute season index as its
baseline**, by a `LivesSeason`, with no rolls, and is first processed when the next season's turn is crossed. **A
new game's opening season is not processed**, even when the calendar opens at a season's first day: the first
pairings, weddings, terms and deaths of age come at the next turn. Since the step moves the cursors while World
lives is Off, turning it On after years of play rolls nothing for the years gone: the first processing is the
next season's turn. No settlement receives a backlog of seasons it wasn't processed for.

**Who may take part** (Q-453). Never a minor; never anyone in `direction.protected()` (companions, the people open
quests need, minors); never the main story's cast (`arc/threads.cast_of`), a
broker's keeper (`brokers/world.keepers`), an officeholder (politics' offices), an authored `settled` person
(section 8), the hero's partner or kin, or anyone with a romance stage with the hero above `none`. Someone the hero
never courted is free: the hero can miss a chance.

**Profiles** (Q-452). A missing `marriage` or `children` (every population-made person's, today) reads as
`willing`, the profile writer's own word for "most people". `romance: closed` and an authored `never` still mean
what they say.

**Pairing** (Q-451). Two adults of the settlement (not `elder`), alive and in the world, may become a `couple`
(`KinTied`, id `kin:lives:<a>:<b>:<day>`, the pair sorted) when neither has a current partner or a `separated` tie
that forbids it (`partner_free`, the one-partner invariant), neither is `romance: closed`, they are not kin within
three ties, and they are compatible by their profiles' values and temperament (a closed table of its own in
`lives.py`, since romance's interest comes from affection with the hero and reads no pairing of profiles). At most
`PAIRS` a settlement a year by world activity (Quiet 0, Standard 2, Busy 4), candidates ordered by compatibility,
then a seeded roll (purpose `lives:pair`). **A pair reserves both people:** once a pair is chosen, neither is a
candidate again in that season's selection, nor in any other change the same day rule makes, since the reducer
checks `partner_free` against the state as each change is applied (`family_book._tie_checked`) and a second tie
naming either would refuse the whole tick. **The year's count so far** is read from what is stored, not kept apart:
the `since` days of the settlement's `kin:lives:` ties, the `wed` days of its lives weddings, and each term's start
day, within the current year of the world's calendar. A term's start day is kept on the born child (`PersonBorn`'s
`expected_from`) as well as on the open term, so a term begun and born in the same year still counts.

**Weddings** (Q-451). A couple of at least a season becomes `wed` (`Wed`) when both read `wants` or `willing` for
`marriage` and a seeded roll passes (purpose `lives:wed`), at most `WEDDINGS` a settlement a year (Quiet 0,
Standard 2, Busy 4). A custom's `kin_blessing` is the hero's only: the world keeps no regard between its people.
Word, as family's `wed` word, with the lives `Wed` setting its `place` (the settlement). Family's word has a fixed
weight of 1 today; a notable person's +1 is a change to `family_word`, for weddings, births and deaths alike.

**Births** (Q-454). A `wed` couple (or a `couple` where the world's customs allow), both adults and alive, both
reading `wants` or `willing` for `children`, with no term of their own open, fewer than three children counting
their open terms, and room in the settlement (checked here, since nothing may end a term: its people **plus every
open term** below `MAX_COUNT`, so a settlement of 119 never starts two), may be expecting, at most `BIRTHS` a
settlement a year (Quiet 0, Standard 1, Busy 2), by a seeded roll (purpose `lives:child`). **The world's terms are
kept apart from the hero's:** `family.lives.expecting` (`LivesExpected`), never `family.expecting`, on the world's
calendar (270 days, never Brisk). On the due day, whatever turn crosses it, family's day rule commits
**`PersonBorn`**:

- an id `person:lives:<first parent>:<day>` (the parents sorted), apart from the hero's `person:born:…`;
- a birth record (`exact: true`), **never `in_play`**, so the child ages on the world's calendar;
- `parent` ties `by: birth` to both, the household and home of the living parent (a parent who died during the term
  leaves the child with the other; both gone, with close kin of the settlement, else the town's place for children,
  as family's care rule has it for the world);
- a routine at home and a seeded temper and interests from the parents' profiles (family's own purpose,
  `family:temper`);
- **its word:** a `PersonBorn` branch in `family_word` (there is none for a world's birth today), id
  `family:born:<child>`, act `born`, released at once at the home;
- **a name** proposed off the turn by the population writer: the commit's after-commit work queues a naming job for
  each newborn waiting, as it queues population's own work. **The job's contract:** its idempotency key is
  `lives_name:<campaign>:<child>:<revision of the birth>`: the campaign, since two campaigns of one world share
  authored parents and day numbers (as talk lines' key names its campaign, `talk_lines_job.py:41-43`), and the
  birth's revision, since after a rewind the same child is born again on the replayed line and its first proposal
  was dropped as undone (`drop_undone`, `rpg_turn_service.py:173-175`). One model call and at most one retry with
  the reason, a budget of two kept in its own row of `omnix_rpg_lives_names` (`{campaign, child, birth revision,
  calls_spent, state}`, inserted when the job is queued, each call claimed before it is made, as talk lines keep
  `calls_spent`, `rpg_talk_lines_repository.py:7-8`; a migration in step 2, cascading with its campaign and
  workspace under the chronicle's deletion and retention); after that the newborn stays described for good. Budget
  rows are never exported: an imported newborn still waiting gets a fresh key under the new campaign and is queued
  at its next commit. The job's answer is a proposal of kind `lives_name`,
  folded in `session/turn/proposals.py` by family's `lives.fold_name`, which checks it (length, the world's script,
  no other person's name in the settlement) and makes `LivesNamed`; until then, and for good if the model is gone,
  the person is described ("the cooper's newborn") and named nowhere (Q-458). Family's `name_child` act becomes the
  hero's own children's only.

**Deaths of age** (Q-455). An `elder`, by any birth record, exact or approximate (an approximate record is a seeded
day, `ages.born_from_age`, and ages like any), may die of age at a season's turn: a seeded roll (purpose
`lives:age`) at `AGE_CHANCE` a year: 1% at 60, doubling every eight years (2% at 68, 4% at 76, 8% at 84, 16% at 92),
at most 30%, doubled while an economic `plague` event covers their settlement or region (`events.py:58`). Never
anyone the exclusions above name. A person with no birth record never dies of age. A death of age blames no one and
starts no feud.

**`PersonDied`** (cause `age`, later `illness`) carries the person, the place where they died and the day (Q-456):

- it joins **both** `DEATH_CHANGES` lists (family's and word's, which the test holds equal), `HARMS` (it names a
  person: refused for a minor; since 2026-12-25 `harms` on the change's own class, and `_NAMED_BY_ID` is gone);
- **in the day rule, in this order** (the consequence step's order for other deaths, `outcomes.py:42-51`): the
  **estate** settled (`estates`), while the dead person's ties still stand, so a wed spouse inherits
  (`estate_heirs_of` counts only a partner tie not yet ended, `news.py:307-310`); then **family's news**
  (`news_of`), dated from the change's place and day, not from the hero's place at the turn's end; then the dead
  person's **ties ended** (`KinUntied`, `death`), so a later season in the same tick sees the widow free. The
  consequence step's `estates()` then skips the person by its `done` guard (`news.py:351`), and its `news_of` finds
  no hearers (it reads standing ties only), so nothing is settled or sent twice; grief follows the news;
- **its word**: a `PersonDied` branch in family's word (`family_word`), id `family:died:<person>`, act `died`, weight
  1 (+1 notable), released at once where they died. `deeds.py` stays the hero's deeds'.

**The setting** (Q-457): **World lives**, On or Off. On by default for a new game; **Off for an upgraded campaign**,
which plays as before until the player turns it on (as ambient talk's "Talk around you"). Off means: no pairing,
weddings, terms or deaths of age begin; a term already begun comes to its birth.

**Bounds.** A settlement's pairings, weddings and births each have their cap a year by activity; deaths of age are
bounded by their chance and by the number of elders. A long absence crosses each season in order, capped by the
population's `MAX_COUNT`. A world whose people have no ages makes no births and no deaths of age.

**What the hero sees:** word of each event, at its weight, as anyone hears; the person card's kin line and state of
mind (grief for a death, as family's); ambient talk of them, as news; the chronicle (section 5). No message reaches
the hero for the world's people's lives.

## 5. The chronicle

**A record of what happened, kept outside the document** (Q-459): a PostgreSQL table, `omnix_rpg_chronicle`, one
row per notable committed event. It is never read by a rule, so it can't change what happens, and it is outside the
document, so it changes no campaign's stored shape and no turn's state hash.

**How a row is made:** a pure selector, `rules/chronicle.py` (its own owner: it reads every owner's changes and
belongs to none of them), runs in `run.py` on the turn's **whole** applied list (world tick and folded proposals
included), before the changes are reduced to their report, and the rows go in the turn's result. **The rows are an
argument of the repository's `commit_turn`** (`chronicle_rows`, as `folded_proposals` are, `rpg_repository.py:481`;
narrations and interactions are already inserted inside it, `:592-610`), and `commit_turn` inserts them itself,
**after its conditional `UPDATE` of the campaign at the expected revision has succeeded** (`:566-588`), in its
transaction with the turn row and the revision's parent (`record_revision`). The turn service never writes a row
beside it. What stops a second insert depends on the path:

- **the idempotency check** (`rpg_repository.py:501-504`), when `submission_open` is false: a submission already
  committed returns before any insert;
- **the submission's claim and the transaction**, when `submission_open` is true, as the turn service passes it
  (`rpg_turn_service.py:200`), which skips that check: the service holds the submission's claim `FOR UPDATE`, a
  second turn row is refused by `UNIQUE (campaign_id, submission_id)` (`migrations/0006_rpg_campaigns_turns.sql:39`),
  and the `UPDATE` matches only the expected revision; any of these fails the whole transaction, rows included. The
  unique key alone isn't relied on, since compaction deletes turn rows.

So a failed commit writes none, a successful one writes the rows, the turn and the parent together, and a
submission already committed writes none again on either path. The upgrade's own commit
(`campaign_upgrade.py:87`) passes no rows.

| Committed | Row |
|---|---|
| `WordMade` whose release weight is 2 or more, or any word whose actor or subject is the hero | the word: its act, actor, subjects, origin settlement and what happened: a source's own checked line (a beat's, the game master's, politics'), else the deed told plainly by code (`telling.plain`), the hero as "the hero"; a crime of the hero's only found out later as "Someone ...". Never the word's `described`. A lie (`true` false) makes no row; its exposure does. Nor does an old win told again (`own:`), whose day is the telling's |
| a death (`DEATH_CHANGES`), a wedding, a birth, a match (the world's people's and the hero's) | the event, its people and place |
| politics' office filled (not a regency), decision (not a sitting where nothing pressed), war declared, peace | the event, one row with its word's id when the turn made one, so hearing the word makes it known; peace has no word |
| a quest completed or failed; a main-story act, its end | the quest or the act, its title |
| an economic event begun or ended | the event, its kind and place |

Rows the first build stored are put right as they are read (`chronicle.as_read`, by the page and the digest alike):
the hero's deeds it wrote as "a stranger" are told plainly, and the hero's lies and retold wins are left out. In the
digest alone, an offence of the hero's that no telling names them for has no doer (`chronicle.as_the_world_knows`):
the page is the hero's own knowledge, the digest is what people the model writes may act on.
The page shows a heard word's row in full even where the hero heard only a vague, nameless telling (owner,
2026-12-21).

Each row keeps `{campaign, revision, day, minute, kind, act, subjects, settlement, text, weight, word_id, source,
witnessed}`. Never a narration.

**`witnessed` is evidence, never inference** (Q-460). It decides what the player may read, so it is set only where
code recorded the hero at the event itself, and is false otherwise:

- the hero's own deed, act, quest or story step: their own changes;
- a word made by the hero's deeds step on a turn whose hero presence was captured: in the selector, a `WordMade`
  whose `source == "seen"` (the deeds maker's own source, `deeds.py:113`, used by no other word maker) on a turn
  whose `seen` was taken (before the world's tick, `run.py:315-319`; never on a world tick's own turn, `run.py:486`):
  the deeds maker keeps the hero and companions in its `party` and never among a word's witnesses
  (`deeds.py:95-111`), so the evidence is the step and its `seen`, not the witness list; this covers a companion's
  death in the hero's own fight;
- a word the hero heard where it was made (`records.hear_there`, a `WordHeard` with `how` `there`, in the turn's
  applied changes);
- never from where the hero ends the turn. A world tick crosses days and applies its day rules before the turn's
  result is assembled, so the hero's final place proves nothing about an off-screen wedding, birth or death on a
  day of the tick. Those are known only through a `WordHeard` of their word, like any news.

**Which rows count: the line of descent** (Q-462). Every revision has a parent: the revision before it, or, for a
rewind or a restore, the revision it restored. The rows that count are those whose revision is on the current
revision's line of descent. A rewind, a restore of a save point on any line, and a restore back onto an abandoned
line all read correctly, with nothing marked and nothing deleted. **The parents are the chronicle's own,** never
read from the turn rows, which compaction deletes up to its base (`declarations.py:133`) while pinned save points
below it stay restorable (`declarations.py:137-139`, `run.py:647`).

**Recording a revision's parent is a persistence invariant, not a turn's.** A campaign's revision moves in three
places on `main`, and each writes the new revision's parent into `omnix_rpg_chronicle_lines` (`{campaign,
revision, parent}`) through one shared repository operation, `record_revision(campaign, revision, parent)`, in the
same transaction as its `UPDATE omnix_rpg_campaigns`:

| Where the revision moves | Its parent |
|---|---|
| the repository's `commit_turn` (`rpg_repository.py:460`, `:564`): every turn, the upgrade's own commit included | `expected_revision`, or a rewind's or restore's `restored_revision` (`_command_marks`, `rpg_turn_service.py:268-273`) |
| an out-of-turn save of the stored document (`session_records._write_session`, `session_records.py:190`): an edit saved as the next revision (`:177-185`), or a save carrying a higher revision than stored (`:161-185`) | on both branches, the stored revision it replaces (`existing["revision"]`, bound at `:209`) |
| archiving a campaign (`session_records.py:363-364`, `revision = revision + 1`) | the revision before it |

**Roots.** A campaign row inserted with a revision starts a line, with no parent. There are four such inserts:
`create_campaign` (`rpg_repository.py:243`); `_write_session`'s insert (`session_records.py:126`), the path of a
transfer import (`campaign_transfer.py:150`) and of a legacy save, at whatever revision the document carries; the
legacy cutover's `_restore_campaign` (`declarations.py:211`, `cutover.py:527-529`); and the benchmark seed
(`scripts/seed_benchmark_data.py:169`). **The gate** scans the SQL in the Python strings of `src/` and `scripts/` and
in the `.sql` migrations, matching `revision` inside an `UPDATE`'s `SET` clause only (not a `WHERE … revision =`, nor
the `state_revision` and `settings_revision` columns): every `UPDATE omnix_rpg_campaigns` that sets `revision` must
call `record_revision` in the same function, and every `INSERT INTO omnix_rpg_campaigns` must be on a named allowlist
of these roots, so a new path can't be added without its parent or a decision that it is a root. `record_revision`
takes a connection, not only the repository, since archiving runs on a raw `database.transaction()` connection
(`session_records.py:359`). A revision made before the build has no row: the line stops there, which is correct,
since the chronicle starts empty (Q-463). Compaction never touches the table. The reader finds the line in one
recursive query from the current revision (or keeps it cached per campaign), never a read per revision. **The
query is seeded with the current revision itself,** whether or not it has a row in `omnix_rpg_chronicle_lines`,
and walks parents while rows exist. So a root (an imported campaign's revision, a new campaign's first) counts its
own rows at once, and after the next turn records it as that turn's parent, the walk reaches it and still counts
them. No root needs a row of its own, so the four root inserts stay without `record_revision`, as the gate's
allowlist has them.

**Who reads it** (Q-460, Q-461):

- **the player, as the journal's *Chronicle*:** the counting rows the hero knows, grouped by the world's seasons,
  newest first. A row is known when the hero heard its word (`word.heard`, kept for the campaign by Q-425's
  exemption), it is `witnessed`, or it is their own quest or story. After the campaign ends (the epilogue, or a
  hardcore defeat), the whole chronicle opens;
- **the game master,** as untrusted data, a bounded digest: the 12 most notable counting rows of the last season,
  and the rows naming the scene's people or places, at most 20 in all, in the direction, area, story and arc calls.
  It is context for proposing; every proposal is still folded by its owning rule. The narrator is never given it.

**Transfer** (Q-463). Export carries **only the rows on the current line of descent** (`campaign_transfer`): an
import starts a campaign with one line, so rows from abandoned lines would otherwise all count. On import, every row
takes the import's own revision (the old revision numbers mean nothing in the new campaign), its text is clamped,
and the rows are validated as the talk rows are (`campaign_transfer.py:96-106`), so an edited file can't put
anything into the game master's prompts that a turn didn't write. The import's revision is the new campaign's root,
the line's query starts there (above), so the imported history is on the imported line from the first read.

**Retention.** The table cascades with its campaign and workspace, and campaign deletion and retention (migration
0171's rules) cover it.

**Starting it** (Q-463). The chronicle starts empty at the build: no backfill. Rebuilding it from the patches of
turns already played is possible only from document version 53, and a partial history would read as complete.

## 6. What the narrator, the line writer and the game master are told

- **The narrator:** brought word heard, as any word heard (its age and band); a death, wedding or birth among the
  world's people only as word the hero has heard or an event they witnessed. Never the chronicle.
- **The line writer:** a person's kin and grief as family's section 12 has them, so a widow speaks as one; up to two
  words of the place, as today, brought ones included.
- **The game master:** the chronicle digest (section 5), and the world's people's new ties through the people it
  already reads. It may bring a beat forward or move a person (which brings word, Q-447); it never pairs, weds,
  makes a child or kills anyone: those are the day rule's.
- **The claim check:** refuses a narration that claims a wedding, a birth or a death that wasn't committed, by
  subject (Q-14), as family's section 12 does for the hero's.

## 7. Settings

- **World lives** (section 4): On (new games) or Off (upgraded campaigns). Independent of Family, which governs the
  hero's own family acts; Family Off doesn't stop the world's people's lives.
- **World activity** sets the lives caps (section 4).
- Brought word and the chronicle have no setting: brought word is part of how word travels, and the chronicle only
  records.

## 8. Authoring and the World Forge

- **The world's `family_customs`** gain the words for a death of age and for a newborn, and whether a `couple` may
  have children; kits by era give defaults.
- **The naming examples** for newborns: the world's own names, from its people, sampled by code for the prompt;
  population.md's warning about examples leaking applies.
- **A person may be marked `settled`** by an author or in the editor: never paired, wed or taken by age, as a person
  the world needs as they are (the old ferryman who must be there when the hero comes).
- **The three bundles:** people given ages where their lore has them, so lives has people to work with. Content
  work, in the author's words.

## 9. What is stored, owners and changes

**Stored in the document** (a new document version, keys named once in `foundation/state/sections.py` and
`access.py`):

- `family.lives`: `season` (`{settlement: absolute season index}`), `expecting` (the world's terms), and the
  newborns waiting for a name;
- the World lives setting;
- word's transmissions gain the kind `brought`, with `carrier`; word's section gains `brought_through` (the last
  day word read the caravans), a key named once in `foundation/state/word_book.py`, made when first needed as `challenged`
  is: absent, it is set to the current day and that day is read as done (the cut-in day, section 3), so caravans
  that left or arrived on or before it bring nothing; and `cargo`
  (`{caravan id: {origin, destination, departed, words: [{word, band, named}]}}`, section 3), named and made the
  same way.

**Stored outside the document:** `omnix_rpg_chronicle` (section 5), a new migration (the next free number at build
time), with its repository in `foundation/persistence/`, written by `commit_turn` from its `chronicle_rows`,
carried and validated by transfer, under deletion and retention, with persistence tests on scratch PostgreSQL.

**Owners:**

- **Word** (`rules/word/brought.py`): the caravans' cargo at departure and brought transmissions at arrival, in
  word's day rule; the reader routines calls at a move; `traveller_tells` for wayside; the lost caravan's word; the
  `PersonDied` word in `family_word`; `WordHeard.how` gains `traveller`; `records.DEATH_CHANGES` gains
  `person_died`; `day._dropped` skips a word in a cargo, as it skips held and due words (`day.py:208`);
  `family_word` gains the `PersonBorn` and `PersonDied` branches and a notable person's weight.
- **Family** (`rules/family/lives.py`, in `family_day`, before word's day): pairing, weddings, the world's terms and
  births, deaths of age, the news and tie endings of those deaths; `PersonBorn`, `PersonDied`, `LivesExpected`,
  `LivesNamed`, `LivesSeason` reduced through `foundation/state/family_book.py`; `DEATH_CHANGES` gains
  `person_died`; `news_of` reads a death's own place and day; `name_child` the hero's own children's only.
- **Routines:** `advance` and `fold_move` call word's maker for the brought transmission, from the place before the
  move.
- **Wayside:** asks `traveller_tells` when it makes a `traveller` card.
- **Population:** writes newborns' names off the turn (a job queued after the commit), proposed as `lives_name`
  and folded by family's `lives.fold_name` as `LivesNamed`.
- **The chronicle** (`rules/chronicle.py`): the selector; the turn service passes its rows to `commit_turn`, which
  writes them; the journal and the
  game master's calls read them.
- **The economy and politics** change nothing: word and family read what they commit.

**Changes:** `PersonBorn`, `PersonDied`, `LivesExpected`, `LivesNamed`, `LivesSeason`, `WordCaravansRead`, and the
existing `KinTied`, `KinUntied`, `Wed`, `WordMade`, `WordTransmitted` (a `brought` transmission, from a `brought`
builder beside `travel.transmission`) and `WordHeard`. Each new type gets an `_examples` entry and a `CHANGE_WRITES`
entry (`MECHANIC_OWNERS` maps the player's mechanics, and these are the tick's), and is classified for `HARMS`
(`WordCaravansRead` names no person and harms no one); `PersonDied` is on `HARMS`, both `DEATH_CHANGES` and
`_NAMED_BY_ID`, checked by family's `DEATH_CHANGES` gate.

**Seeds:** each `rng_for(campaign seed, day, purpose, stable_sub_index(subject))`:

| Purpose | Day | Subject |
|---|---|---|
| `lives:pair` | the season's first day | the settlement, then the pair |
| `lives:wed` | the season's first day | the couple's tie |
| `lives:child` | the season's first day | the couple's tie |
| `lives:age` | the season's first day | the person |
| `family:temper` (family's own) | the birth's | the child |

## 10. Owner decisions and questions (Q-444 to Q-463)

The last column says what must be settled before which build step (section 13).

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-444 | **Brought word** *(revises Q-424, "travellers don't carry word").* A `brought` transmission, with its carrier, released at a settlement on the day a carrier arrives from another, of the words their origin was telling at `here` or `near` when they left, most notable first, then the newest, up to three (a caravan) or two (a person), only where it improves on what the settlement has? | Yes. | step 1 (must settle) |
| Q-445 | **How far, and how worn.** A brought transmission reaches its destination alone; its band the worse of the origin's one step down and the journey's own days; nothing at `far` or `distant` brought; a brought telling never brought on; at most three per word; a caravan's word taken at its departure and kept from being dropped while it travels; a brought arrival counting toward Q-425's drop clock like any? | Yes. Otherwise weight-1 word would cross the map on the trade roads, and weight would stop meaning anything. | step 1 (must settle) |
| Q-446 | **People moved by a beat** bring two words, on the beat's day, from where they were before? | Yes. | step 1 |
| Q-447 | **People moved by the game master** (`fold_move`) the same? | Yes: the same change, the same rule. | step 1 |
| Q-448 | **Travellers on the road** tell the hero up to two words from the settlement they're coming from, at the brought band, a sixth way to hear (`WordHeard.how` `traveller`), never a transmission? | Yes. | step 1 (with wayside's card and `WordHeard`'s schema) |
| Q-449 | **A lost caravan.** Word at its destination, weight 1, made at the loss and released on the day it was due (a `due` row)? | Yes. | step 1 |
| Q-450 | **Price news** stays the economy's counters, apart from word? | Yes, as news-and-reputation.md's section 18 has it. | step 1 |
| Q-451 | **The world's people pair and wed,** off-screen, at each season's turn, by code from their profiles and seeded rolls, at most two pairings and two weddings a settlement a year at Standard (four at Busy, none at Quiet)? | Yes. | step 2 (must settle) |
| Q-452 | **Profiles without the fields.** A missing `marriage` or `children` (every population-made person's) read as `willing`? (Alternative: add both to the population writer's prompt, a model gate, and leave the old packages' people out.) | Read as `willing`: the profile writer's own word for most people; no model change. | step 2 (must settle) |
| Q-453 | **Who is never paired or taken.** Minors and `direction.protected()`, the main story's cast, brokers' keepers, officeholders, an authored `settled` person, the hero's partner and kin, and anyone with a romance stage with the hero above `none`? | Yes. At `none` the person is free, and the hero can miss a chance. | step 2 (must settle) |
| Q-454 | **Births among the world's people,** kept apart from the hero's: their own terms on the world's calendar (270 days, never Brisk), `PersonBorn` with its own id, never `in_play`; at most one a settlement a year at Standard (two at Busy); fewer than three children a couple; the population's cap checked at expecting? | Yes. | step 2 |
| Q-455 | **Deaths of age.** Elders by any birth record, exact or approximate, at 1% a year at 60, doubling every eight years, at most 30%, doubled under a plague where they live; never anyone Q-453 names; blaming no one? | Yes. Officeholders die of age later, through politics' succession. | step 3 (must settle) |
| Q-456 | **An off-screen death's estate and news.** In the day rule, in this order: the estate settled while the ties stand (a wed spouse inherits), the news drawn from where and when it happened (carried by `PersonDied`), then the dead person's ties ended; its word `family:died:<person>` released at once where they died? | Yes. | step 3 (must settle) |
| Q-457 | **The setting.** World lives, On for a new game, Off for an upgraded campaign until the player turns it on; independent of Family? | Yes. | step 2 |
| Q-458 | **A newborn's name.** Proposed off the turn by the population writer, checked, folded; described and unnamed until then, or for good if the model is gone? | Yes. No canned names. | step 2 |
| Q-459 | **The chronicle store.** A table outside the document, one row per notable committed event, selected from the turn's whole applied list, written inside the turn's commit, never read by a rule? | Yes. | step 4 (must settle) |
| Q-460 | **What the player reads.** The journal's *Chronicle*: what the hero knows (heard, witnessed, their own), by season; the whole of it only after the campaign ends? | Yes. | step 4 |
| Q-461 | **What the game master reads.** A digest of at most 20 rows (the last season's most notable, and those naming the scene's people and places), as untrusted data, in the direction, area, story and arc calls; never the narrator? | Yes. | step 5 |
| Q-462 | **Rewind and save points.** The rows that count are those on the current revision's line of descent, its parents recorded by every path that moves a revision (a turn's commit, an out-of-turn edit, archiving) through one shared persistence operation, never read from turn rows (which compaction deletes), nothing marked or deleted? | Yes. | step 4 (must settle) |
| Q-463 | **Starting and moving it.** No backfill: the chronicle starts empty; export takes only the current line's rows; an import gives them the import's revision, clamped and validated? | Yes. | step 4 |

**To tune through the playthrough and balance suites, not decide:** how many words a carrier brings, the lives caps
by activity, compatibility's threshold, the wedding and birth chances, the chances of death by age, the digest's
size.

## 11. The upgrade

A new document version. The upgrade:

- adds `family.lives`, empty, and the World lives setting, **Off**;
- changes no word, tie, person or age; makes no event for the past;
- adds nothing for the chronicle, which is outside the document (its migration adds the table, empty);
- keeps the document's JSONB key order.

## 12. Gates

**Unit tests:**

- **brought word:**
  - a caravan arriving makes brought transmissions to its destination alone, on its arrival day, from the words its
    origin told at `here` or `near` by its departure day, at most three, ordered;
  - the band the worse of one step down and the journey's days (a nine-day caravan brings `far`), naming by the
    bands' rules;
  - none for a word the destination has as well or better; none of a word brought to the origin; none past three a
    word; a held offence's word not brought;
  - a caravan come home bringing nothing; a lost caravan's word made at the loss and released on the day it was due,
    after its row is pruned;
  - a beat's and a game master's move bringing two words from the place before the move;
  - a traveller's telling heard by the hero as `traveller`, at the brought band, no transmission made;
  - **the cargo:** a caravan whose journey is longer than 60 days still brings a word its origin told at its
    departure, which without the cargo would have been dropped on the road; a word told at the origin after the
    departure not brought; a cargo of at most six, judged against the destination at the arrival; the cargo
    cleared at the arrival, the homecoming, the loss and a row gone, and the word dropped by its clock afterwards;
    a caravan on the road at the build bringing nothing; **the cut-in day:** a caravan that leaves or arrives on the
    day `brought_through` is first set read as done and bringing nothing, and one that leaves the next day taking
    its cargo and bringing it;
  - **no word pinned for ever:** caravans leaving a town every week, each on a route longer than a week, and a word
    of that town past its clock or with its three brought transmissions used: taken by no cargo, and dropped;
  - a caravan that leaves and arrives inside one economy change of a few days, its cargo taken and told in the
    same reading; a catch-up longer than a caravan's life and pruning, the caravan unseen and nothing made;
  - `WordCaravansRead` reduced into `brought_through` and `cargo`, its `_examples` and `CHANGE_WRITES` entries; a
    cargo taken and told in one reading never stored;
  - **the same reading and the drop:** a catch-up in which a caravan leaves and arrives, carrying a word eligible at
    `departed` and past its clock today: the word brought, not dropped, and the tick not refused;
  - a word brought three times, then dropped at its latest arrival plus 60, and taken by no cargo after its third;
  - a caravan turned back keeping its cargo pinned until it comes home, and clearing it then;
  - a person moved twice in one day bringing word from the place before the first move only;
  - the arrival stored and unchanged when a road later closes; a brought arrival keeping the word 60 days at its
    destination, and no longer;
    reputation counting a brought named deed; price news unchanged in the economy's counters.
- **lives:**
  - **reservations:** a settlement with one free person compatible with three makes one pair, never a second tie
    naming them (the tick reduces whole); a settlement at 119 people with two eligible couples starts one term; a
    couple with an open term starts no second one; two children and an open term count as three;
  - each exclusion refused: minors, elders for pairing, partners, `separated` by custom, closed romance, protected
    people, the arc's cast, brokers' keepers, officeholders, `settled`, the hero's partner and kin, the courted; kin
    within three ties;
  - a missing `marriage` or `children` read as `willing`, an authored `never` kept;
  - the caps a year by activity; chances converted by season length (six default seasons and a world's four uneven
    ones giving the same year); the absolute season index processing each season once, in order, across a long
    absence;
  - **the cursor's baseline:** a new game opening mid-season, and one opening on a season's first day, rolling
    nothing until the next season's turn; an upgraded campaign played years with World lives Off, then turned On,
    rolling nothing for the years gone and first processed at the next turn; a settlement whose people first come
    into the world late in a campaign given the current season as its baseline, with no backlog;
  - the world's terms kept in `family.lives.expecting`, never read by the hero's births; `PersonBorn` on the due day
    whatever turn crosses it, its own id, never `in_play`, ageing on the world's calendar; a parent dying during the
    term; the population's cap at expecting; `name_child` refusing a world child; a name proposed, checked (refused
    for another's name), folded; described while unnamed;
  - deaths of age for exact and approximate records, by the chance a year and the plague's doubling, never for
    anyone excluded; `PersonDied` on both `DEATH_CHANGES` lists (the equality test), `HARMS` (refused for a minor)
    and `_NAMED_BY_ID`; its news from its own place and day; the ties ended after the news is drawn, so a later
    season in the same tick sees the widow free; its word `family:died:…`; no blame, no feud; estates following;
  - **daily births and seasonal turns apart:** a term due in a season's middle born on its due day, not at the next
    season's turn; World lives turned Off while a term is open, the child born on its due day and nothing new
    begun; a long absence crossing two seasons' turns and a due day between them, each on its day, in order;
  - World lives Off making nothing new; Family Off with World lives On, the world's people still pairing, wedding,
    having children and dying of age, and the hero's own family acts still refused;
  - the naming job's key differing across two campaigns of one world and across a rewind's replayed birth; its
    budget of two claimed in `omnix_rpg_lives_names` before each call.
- **chronicle:**
  - the selector's rows for each committed kind, from the whole applied list of a talk turn, a world tick and a
    folded proposal, and none for others; the text code's or a source's checked line, never a narration;
    `witnessed`;
  - written by `commit_turn` from its `chronicle_rows` argument, after its conditional `UPDATE`: a failed commit
    writes none; the same submission committed twice writes its rows once, with one turn row and one parent, on
    both paths (with `submission_open` false, the idempotent replay; with it true, the second transaction rolled
    back whole); the upgrade's commit none;
  - the line of descent: a rewind, a restore of a save point, a restore back onto an abandoned line, an
    out-of-turn edit (a settings change) and archiving, each counting exactly the rows on the line; the gate that
    every statement writing a campaign's revision calls `record_revision`;
  - `witnessed` set only by evidence: the hero's own deeds, a word of the deeds step on a turn with `seen` (a
    companion's death in the hero's fight included), a hearing where it was made; false for an off-screen birth,
    wedding or death on a tick day even when the hero ends the turn in that settlement;
  - the hero's view filtered by heard, witnessed and their own; the whole after the campaign's end; the game
    master's digest bounded and ordered, and the narrator never given it;
  - each root insert starting a line: a transfer import and a legacy restore; the gate's allowlist of roots and its
    refusal of an `UPDATE` setting `revision` without `record_revision`;
  - the parents written by every revision path and surviving compaction: a restore of a pinned save point below
    compaction's base counting the right rows; a restore of a save point made before the build counting only the
    rows written after the restore;
  - transfer exporting only the current line's rows, an import taking its own revision, text clamped, bad rows
    refused; deletion and retention;
  - **the imported line:** a campaign with several chronicle rows exported and imported, its chronicle opened at
    once showing them all; then a turn committing a new event, and the chronicle showing both the imported history
    and the new event on the imported line; the line query seeded with a current revision that has no lines row;
  - persistence tests on scratch PostgreSQL (`OMNIX_TEST_DATABASE_URL` set literally).
- **the upgrade:** a campaign at the previous version gains `family.lives` empty and World lives Off; nothing else
  moves; JSONB key order kept.

**Playthrough scenarios (`src/tests/rpg/playthrough`):**

1. A deed of weight 1 brought by a caravan to a town a day and a half away, heard there by the hero from a local,
   unnamed; not brought on by the next caravan out of that town.
2. Most of a year away with World lives On: a couple paired and wed, a birth and a newborn named, an elder's death
   of age with grief and an heir to their stall; the hero hears each as word on coming back, and the chronicle lists
   what they heard.
3. Someone the hero courts stays unpaired through a year; someone the hero never spoke to is paired.
4. An upgraded campaign plays as before with World lives Off, and makes the events once it is turned On.
5. A rewind across a season's turn, then a restore back onto the abandoned line: the chronicle counts each line's
   rows.

**The published-world golden** changes at the version and where a new game's World lives makes events in the
golden's days, and shows `LivesSeason` changes with no events: each settlement's baseline on its first day rule,
and the cursor moved at each season's turn, World lives On or Off; and `WordCaravansRead` from the cut-in day on.
Each is named in the commit. **The production-turn golden** likewise.

**Model gates:** the newborn-name proposal (Haiku low: in the world's script and register, no existing name, no
other world's names); the game master's direction, area, story and arc calls with the digest (proposals fold at the
same rate; none claims an event not in the digest or the world); the narrator's claim check on the world's people's
weddings, births and deaths (none claimed that wasn't committed).

## 13. Build order

1. **Brought word.** The `brought` transmission and its builder; caravans in word's day rule; routines' moves;
   wayside's traveller and `WordHeard.how` `traveller`; the lost caravan's word. No new section.
2. **The world's people's lives: pairing, weddings, births.** The section, the version and its upgrade (World lives
   Off), `lives.py` in family's day with its season index, the world's terms and `PersonBorn`, profiles read as
   `willing`, the exclusions, the newborn's name job, `name_child` narrowed, the setting.
3. **Deaths of age.** `PersonDied` on both `DEATH_CHANGES`, `HARMS` and `_NAMED_BY_ID`; its news from its own place
   and day, the ties ended after, its word; the chances and the plague.
4. **The chronicle.** The migration, the repository, the selector on the whole applied list, the write in
   `commit_turn`, the line of descent, transfer, deletion and retention, the journal's *Chronicle* page and the
   epilogue's whole view.
5. **The game master's digest.** The digest in the direction, area, story and arc calls, and their model gates.

Each step updates the RPG system map (`scripts/rpg_system_map_data.py`) for the files it adds (`rules/chronicle.py`
needs a node or a path), and `docs/rpg/current-state.md` and the roadmap's section 11 as it lands.

## 14. Out of scope

- Gossip person to person, and a person bringing word on foot without a beat or the game master's move
  (news-and-reputation.md, section 18).
- People moving home on their own, migrations between settlements, and a settlement growing or shrinking beyond
  births and deaths.
- Officeholders dying of age (later, through politics' succession), and deaths of illness beyond a plague's
  doubling.
- The world's people separating or ending their marriages on their own; affairs; plural marriage; a blessing
  between the world's people.
- A chronicle the player writes or edits; a world's authored pre-history in the chronicle; rebuilding it from old
  turns' patches.
- The game master acting on the chronicle beyond proposing through its owners.

## 15. The test of success

A player can do something small in one village and hear it told, a little wrong, in a town the trade road reaches,
and nowhere beyond it. They can come back after a long journey to find that people married, had children and died
while they were gone, by the world's own rules, with nobody the story needed taken from them. And they can open the
chronicle and read the world's last year as their hero knows it, with no line in it the game didn't commit.
