# After Hollowmere: seven improvements

Status: **first draft, 2026-12-29; not reviewed, not built.** The owner asked for it after the Hollowmere playthrough
([playtest-hollowmere-2026-12-28.md](../playtest-hollowmere-2026-12-28.md)): "write the plan for 1-7 in a file. for
upkeep, have it an option to auto eat and drink, on by default". That option is decided. The open questions are
Q-1131 to Q-1141, at the end, each with a recommendation.

| # | What | Size | Stored shape |
|---|------|------|--------------|
| 0 | A day of the world costs far less to work out | small | none |
| 1 | The game remembers what it asked; lines are understood better | small, then ongoing | a new section |
| 2 | Letting days pass | medium | none expected |
| 3 | Eating and drinking by yourself | medium | none (a setting) |
| 4 | Companions' blows grow with their level | small | none |
| 5 | The Forge's promised rewards are paid | medium | world content |
| 6 | A drawn place no longer saves the whole world | medium | migration |
| 7 | Shorter lists of people; the price of a room | small | none |

**Build order:** 0, 1a, 3, 2, 4, 7, 5, 6, with 1b running beside them. 2 comes after 0, which makes it bearable, and
after 3, which feeds the hero through the days. Every number below is a first value for the playthrough suite and the
balance simulation to tune.

## 0. A day of the world costs far less

**Today.** Measured on 2026-12-29 on a copy of the playthrough's long campaign (2,310 turns, a 14 MB document): an hour
of world time takes 0.02 s to work out, a day 4.5 s and three days 15.8 s. So a week would take over half a minute, and
every ordinary turn that crosses midnight already pays the 4.5 s.

**Why.** In a profile of one day, about 70% goes to one question: `person_settlement` (`rules/word/reputation.py`) asks
`nearest_settlement` (`rules/word/travel.py`) for each person, and each asking builds the whole road network again. It
was built 3,289 times in the day. The askers are `rules/undertakings/people.residents`, the aspirations' steps
(`rules/aspirations/`) and the planning of meetings (`rules/social/meetings.py`).

**Change.** The day works out each place's nearest settlement once and hands it to those who ask. It is worked out again
only when roads close or open, or a settlement changes hands, ends or begins. It lives with the turn's own facts
(`TurnWorld`), never in a module-level cache, so rules stay pure.

**Done when**

- the same day gives exactly the same changes before and after (a comparison over 30 days of three worlds);
- a day of this campaign takes under 1 s, and a week under 6 s;
- `src/tests/rehearsal/rpg/turn_overhead.py` measures a midnight in a large campaign, so it cannot creep back.

If a week is still slow after this, profile again before building section 2.

## 1. Understanding typed lines

### 1a. The question the game asked

**What the player experiences.** "Which Tollens do you mean, the elder or the younger?" stays open until it is answered.
The player may look at their pack, ask the price of bread, and then type "the elder", and the game knows. A small strip
above the box shows the question, its choices, and a way to drop it.

**Today.** `_just_asked` (`session/turn/intent.py`) reads only the last turn told. The choices live in the browser
(`rpgTurnOffers.ts`), which keeps only the last turn's. One line in between loses both.

**Change**

- A clarify plan already has `options` and `option_actions` (`session/turn/planning.py`). When a turn ends in one, it
  also returns a new change, `QuestionAsked`: the question, the line it was asked about, each choice with its action, the
  place, and the turn. `QuestionClosed` ends it. One question is open at a time, and a new one replaces it.
- **An answer is matched by code first:** a line that is only one choice's name, or "the first", "the elder", "both"
  where both can be done. It then runs that choice's action with no model call. Two choices that fit are never guessed
  between.
- **Otherwise the model is told** the open question and its choices, as it is told `JUST_ASKED` today. It may say that the
  line answers it, or that it doesn't.
- **It closes** when it is answered or dropped, when the hero leaves the place, when a fight begins, when none of its
  choices can still be done, or after six turns. A choice is checked again when it is taken.
- The web strip reads the open question from the campaign, so it survives a reload and shows on another device.

**Stored shape.** A new section in `foundation/state/sections.py`, document version 83. The upgrade adds nothing: a
campaign without it has no open question.

**Tests.** Asked, one other line, then answered; asked, three other lines, a reload, then answered; answered with words
that fit two choices; the asked-about person gone; and the question replaced by another. The intent set gains lines that
answer an older question, and lines that look like an answer but aren't.

### 1b. Better reading of the rest

**Today**, on 300 lines with Haiku at low effort: the right kind of action 83%, the right person or thing 88%, and an act
the player did not ask for 0 of 221. That last figure must not get worse: a wrong act costs more than a question.

1. **Sort the misses first.** Every miss of the 300, and of the lines the playthrough collected, goes under one cause:
   several acts, an odd question, the wrong person of two, a thing by another name, a kind of act confused with its
   neighbour. The rest of 1b is ordered by that count, not by guess.
2. **Lines with three acts.** `session/turn/second_act.py` handles one act more: it says what is left and offers it as
   one press. Make it a list: the first act is done, and the rest are said in order and offered one after another, up
   to three. Still one act a turn, so each has its own roll, time and stop (Q-1131).
3. **The person or thing.** Code narrows the candidates before the model reads: who was last spoken to, who is here,
   what is carried, what was just named. What remains two after that is asked, which 1a now makes cheap.
4. **Questions.** A question about the world ("who rules here?") should never become an act. Collect those that failed,
   and give each an answer from the engine or an honest "you don't know".

**Aim:** kind of action 88% and person or thing 92% on the whole 1,200 lines, with false acts still at or under 1.5%.
These are aims for the work. The gate's own limits in `current-state.md` change only when the owner says so.

## 2. Letting days pass

**What the player experiences.** "I let a week pass at home." The game answers with one page: what the hero did, what was
eaten and paid, what happened to the people who matter, and why it stopped if it stopped early: "On the fourth day Vosk
sends word: the hearing is tomorrow."

**Today.** The longest wait is 12 hours (`rules/waiting.py`), and the longest sleep 18 (`rules/rest_hours.py`). A child is
an infant for 60 days at the brisk pace. The world itself is ready: `move_on` (`session/turn/world_tick.py`) cuts a long
turn at each midnight and lives each day in order.

**Change: a mechanic of its own**, `days_pass` (a row in `rules/mechanics.py`, a resolver in
`session/turn/resolution.py`, its rule in `rules/days_passing.py`).

- **What can be asked:** "three days", "a week", "until the hearing", "until the child is born", "until spring". One turn
  passes at most 7 days, or 30 with "until something happens" (Q-1132).
- **Where:** a home, a rented room, an inn, paid by the night from the purse, or a camp with food enough. Not in a fight,
  in a cell, in the middle of a journey, or while hunted there. A refusal says why, and what would do.
- **Needs:** each day the hero sleeps, eats and drinks by section 3, and the company as it does now. The days stop when
  food and coin will not cover the next one. With the option of section 3 off, the hero still eats from the pack for
  these days, as on a journey: asking for a week is asking to live it.
- **What the hero does** is what they are there for: rest, or time with a partner or children when at home with them.
  Healing, lessons and tending go on at their own daily pace. No wage is earned (Q-1133). Affection from a quiet day
  counts at most once a week, so days cannot be passed to buy a vow.

**It stops at the end of the hour in which something needs the player:**

| Stops for | Already there |
|-----------|---------------|
| a court hearing, a contest, an undertaking coming due, a meeting agreed on | `expected_within` in `session/turn/acts/watching.py` |
| a flood or fire coming here; a grave illness of the hero or their kin | `cut_to`, `stop_at` |
| a quest's deadline within a day; a rent, debt or tax due that the purse cannot meet | new |
| a birth, a death or an arrest among kin and companions; a companion about to leave | new |
| someone coming to the hero with something to say or ask; an attack on the home or its settlement | new |
| war reaching the settlement; an office won, lost or challenged | new |

News that needs nothing of the hero does not stop it: it goes on the page. Before starting, the game names any deadline
that falls inside the days asked for, and offers to stop the day before it.

**How it is told.** The resolver gives the narrator a list in order, at most eight things, chosen by how near they are to
the hero (own household, own quests, the settlement, the wider world). The rest is in the journal. Repeats are added up:
the playthrough's animals would have been fed seven times in seven lines.

**Cost.** One model call for the narration, whatever the length. The web shows that days are passing if it takes over two
seconds.

**Tests.** A week in one turn gives the same world as seven single days with nothing done in them (the day scheduler's own
promise, `test_day_scheduler.py`); one test for each row of the table; the 60 days of a child in nine lines or fewer; no
food and no coin; the hero with hunger switched off. Playthrough: a birth to a young child, at home. The golden doesn't
move, since no golden line asks for days.

## 3. Eating and drinking by yourself

**Decided by the owner (2026-12-29):** an option, on by default.

**What the player experiences.** Meals stop being chores. With food in the pack, or a coin and a seller at hand, the hero
eats and drinks when they need to, and nothing is said. The game brings up hunger only when it is about to matter: "You
have eaten the last of your food, and a meal here costs more than you have." A meal can still be chosen, for the company,
for a feast, or for what a good dish gives.

**Today.** A day in town costs 42 hunger and 85 thirst at the Normal pace. A plain meal gives back 13, a draught 25. So
three meals and three or four draughts a day, each a line of its own. On the road `provisions` (`rules/survival.py`)
already feeds the hero from the pack. In town only the companions are fed, by `members_fed` in `session/turn/body.py`.

**The setting.** `auto_meals`, group Survival, label **Eat and drink by yourself**, On or Off, On by default, shown only
while hunger or thirst is on. "You eat and drink from what you carry, or buy a plain meal nearby, before you go hungry.
Off: in town you eat when you say so." It meets the rule for settings (Q-564): without it a player types three lines a
day that decide nothing; no single default fits both those who enjoy the upkeep and those who don't; it stays out of the
New Game wizard. A campaign already begun has no value for it, so it reads as On (Q-1134).

**The rule** (`rules/survival.py`, used by `body_step` and by `cut_short.live_through`):

1. When a turn's time would take hunger to 45 or thirst to 45, below the warning at 60, the hero eats or drinks.
2. **Drink:** from the settlement's well or a safe river, free, filling the waterskin too; else from the waterskin.
3. **Food, in a settlement:** a plain meal from the provisions stall, at its price there. **Elsewhere, or with no coin:**
   from the pack, the plainest first. In town coin goes before the pack, so rations stay for the road (Q-1135).
4. **Never by itself:** what a quest needs, what is spoiled or known to be tainted, a dish with an effect of its own, a
   gift, anything stolen, or a drink with alcohol in it. Never against a fast the hero keeps.
5. **Never:** in a fight, asleep, in a cell, or in the middle of a talk. It is caught up at the next chance.
6. **Coin:** plain meals only, and never the last coin set aside for a rent or debt due that day. No haggling, no trust
   gained, no skill practised, and no time taken beyond the turn's own.
7. The company eats by the same rule and from the same purse, as now.

A meal the player chooses keeps everything it gives today. One eaten by itself gives only its food.

**What is said.** Nothing in the scene. The turn's receipt has one line for the day ("Meals and drink: 9 copper"). The
narrator is told only when the hero cannot be fed: once when the pack and purse run out, then at the warnings of today.

**What it does to the game.** Hunger remains a matter of the road, the wilds, prison, siege, famine and an empty purse.
Because the cost of living is now always paid, the economy gate is run with the option on: a hero who works must still
come out ahead.

**Tests.** A week in town leaves needs under the warning, with the purse less by three meals a day; no coin, food in the
pack; neither; only quest food; a fast; the option off, exactly as today; an old campaign without the key; and the
published-world golden, whose diff will show meals and is explained in the commit.

## 4. Companions' blows in high-level fights

**Today** (`rules/combat/fighters.numbers_of`). A companion strikes with the better of the weapon on record for them and
their calling's fixed numbers: fighter 2–6, hardy 1–4, townsfolk 1–3. A level gives them health and a little accuracy,
never a harder blow. Most companions have no weapon on record, so they strike at level 16 as they did at level 1.

**Change.** A companion with no weapon on record fights with what someone of their calling would carry at their level: a
share of `common_blade(simulation, level)`, which their powers already use.

| Level | Common blade | Fighter (all of it) | Hardy (three quarters) | Townsfolk (half) |
|------:|:---:|:---:|:---:|:---:|
| today, any | | 2–6 | 1–4 | 1–3 |
| 1 | 1–3 | 2–6 | 1–4 | 1–3 |
| 5 | 3–8 | 3–8 | 2–6 | 1–4 |
| 10 | 6–14 | 6–14 | 4–10 | 3–7 |
| 13 | 7–18 | 7–18 | 5–13 | 3–9 |
| 16 | 9–22 | 9–22 | 6–16 | 4–11 |

- The calling's numbers stay as the floor, so nobody gets weaker. A real weapon still counts when it is better, so giving
  a companion a good one is still worth it.
- The companion's page says what they fight with, and that a better weapon would help.
- Enemies' health is left alone. Lowering it would make the hero's own fights too short.

**Gate.** The balance simulation ([combat.md](combat.md)) at levels 5, 10, 13 and 16, for a party of one, two and three:
win rate, median rounds, and each one's share of the damage. A fight matched to the party's level must not end sooner than
its target. If it does, the shares go down, not the enemies up. A party of one must not move at all.

## 5. The rewards a forged world promises

**Today.** A quest pays the coin its lines name, the world items they name by id, and experience (`rules/quest/arrival.py`).
The Forge writes its rewards as prose, so the rest is promised and never paid. Hollowmere's eight quests promise a copy
of Vosk's dawn tally, a pit-pass, free lodging, a salvager's tether-line, a purse and the buyers' ledger. The
playthrough's fixes made a purse with no sum pay 50 copper a step. They did nothing for things.

**Change: each reward has a kind**, written in the quest's play section (`QuestPlay` in
`genesis/worlds/play_sections_quests.py`) beside its prose.

| Kind | Example from Hollowmere | What the engine does |
|------|-------------------------|----------------------|
| item | a salvager's tether-line | adds a world item, made if it does not exist |
| coin | a share of the strike purse | pays a sum fitting the quest's level |
| standing | standing with the bread queues | moves standing with a named group or person |
| right | a pass through the lower gate; free lodging | an item that opens a door or waives a price, by the effects there are (`WaiveEffect`, a gate's fact) |
| knowledge | the real meaning of the quickening beat | writes the lore the hero then knows |
| story | the party is remembered | nothing; it is said and marked as only said |

- A reward may belong to **one ending**, as several of Hollowmere's do ("depending on the choice").
- **Drafting.** The play-section draft (`genesis/worlds/world_play_sections.py`) asks for the kinds along with the steps.
  Code checks them: the ids exist, sums are within the level's budget, and an item has a name, a type and one use.
- **Before publication** (`genesis/worlds/play_section_checks.py`): every line of prose has a kind, and every quest gives
  at least one thing that is not only "story". A promise with no kind is a fault that the world's page names, with one
  press to have it drafted (Q-1136: it blocks publication).
- **The hero is told** in the reward's own words, and what was received is named.
- **Hollowmere itself:** its eight quests get their kinds, reviewed by the owner, and it is published again as version 2 in
  the catalogue. Campaigns under way keep the revision they began on (Q-1137).

**Tests.** Each kind paid once; an ending's reward only for that ending; a world with none of this reads as today; the
checks refuse a missing id and an unkinded line. One real-model run drafts the kinds for a new world, and a person reads
them.

## 6. Large worlds

**Today.** Drawing one place that was left for later (`materialize_deferred_location` in
`genesis/worlds/progressive_materialization.py`) publishes a whole new world revision, though only the topology, the
blueprint list and the provenance change. Of Hollowmere's revision (19.6 MB as compact JSON) the canon is 18.2 MB, and the
topology a few kilobytes. A hero who sees forty new places adds about a gigabyte of the same text.

**Change: a revision is kept in parts, each stored once.**

- A new table holds parts by the hash of their content. A revision's row keeps the small head and the hashes of its parts:
  the canon's large sections one by one, the entity manifest, the adventure seeds.
- Drawing a place then writes the head and the parts that changed. The canon's parts are shared by every revision that has
  the same ones.
- `RpgWorldScenarioRepository` hides it: `publish_world_revision` takes a whole document and `get_world_revision` returns
  one, identical, in JSONB key order, with the same content hash. Campaigns' documents already work this way
  (`foundation/persistence/document_parts.py`). Its ordering code is reused, not copied.
- **Migration 0254** adds the table and lets a row be in parts. Rows already there are read as they are. A separate,
  repeatable command moves them over in small batches after a backup, with a check that every document reads back
  the same.
- Parts no revision names any more are removed by a sweep run outside play, never within a turn.

**Two smaller savings**, each to be checked first:

- 6.5 MB of the canon is `generation_provenance` and 3.7 MB is `indexes`. If nothing reads the first in play, play stops
  loading it. If the second can be worked out from the rest, it need not be stored.
- Of the shared file's 84 MB of JSON, 18.9 MB is the drafting history of the world's topics. An export leaves it out by
  default (Q-1138).

**Done when** drawing one place in Hollowmere writes under 1 MB, reading a revision is no slower than today, a bundle
exported before imports after, and every revision of a copy of the live database reads back identical.

## 7. Smaller things

**Who is here.** In a town the People panel lists everyone, 20 to 30 at once (`talk_to` in
`edge/api/payloads/player_view.py`, `RpgWorldPeople.tsx`).

- The server puts them in order: companions and kin; those with something for the hero (a quest, a debt, a word to pass);
  those last spoken to; those who sell or serve; those the hero knows; the rest by name.
- The panel shows the first eight, then "and 17 more", which opens the rest with a box to filter by name or trade. Someone
  with something for the hero is never behind it.
- The scene's text names at most five, in the same order, and counts the others ("a dozen more at the benches"). Anyone can
  still be spoken to by name.

**The price of a room.** At the Lamplit Rest a week costs 1 gold 8 silver, as much as a house for a month.
`room_rent` (`rules/economy/property.py`) takes the higher of three days' wage and three nights at the cheapest lodging
there. A house is 20 days' wage a month, whatever the inns ask. So where nights are dear against wages, a room overtakes a
house.

- A week in a room costs at most a quarter of a house's month there, or one night where a single night costs more than
  that (Q-1139).
- Where one night costs more than a day's wage, the world's page says so before publication: that is the real fault in
  Hollowmere's prices, and its version 2 puts it right.

**Two sentences.** "The Marrow Guild has sat on day twenty-two of its treasury", and the wordless person who "says" their
thanks. Both are put right, with a test.

## Gates

| Section | What must pass |
|---------|----------------|
| all | the focused tests named above, ruff, the architecture lint, the file-length check, the system map, `rules-coverage.md` |
| 0, 2, 3, 4 | the playthrough suite, the published-world golden with its diff explained, the balance and economy simulations |
| 1 | the whole intent set (1,200 lines) and the latency gate, on Haiku at low effort |
| 2, 3 | the narration gate: new kinds of outcome are told |
| 1a, 6 | PostgreSQL tests on a scratch database; the upgrade and the migration on a copy of the live one |
| 5 | one real Forge run, and the owner's reading |

New settings, mechanics and changes get their rows in [settings.md](settings.md), `rules-coverage.md` and the mechanic
owners' test. At the end the Hollowmere campaign is played for a month of days, at home and on the road.

## Questions for the owner

| Q | Question | Recommendation |
|---|----------|----------------|
| Q-1131 | A line with three acts: do all in one turn, or the first and offer the rest? | The first, and offer the rest in order. Each act keeps its own roll and its own chance to go wrong. |
| Q-1132 | How many days may pass in one line? | Up to 7; up to 30 with "until something happens". |
| Q-1133 | Does a hero with a trade earn while days pass? | Not at first. A wage without work would beat playing; look again once the economy gate has run. |
| Q-1134 | Is eating by yourself also on in campaigns already begun? | Yes: "on by default" for everyone, and a line in the release notes. |
| Q-1135 | In town, buy a meal first or empty the pack first? | Buy a plain meal first and keep the rations for the road; the pack when there is no coin. |
| Q-1136 | Does a promise with no kind of reward block publishing a world? | Yes, with one press to have it drafted. |
| Q-1137 | Publish Hollowmere again once its rewards and prices are right? | Yes, as version 2, after the owner has read the eight quests. |
| Q-1138 | Leave a world's drafting history out of the file that is shared? | Yes by default, with a choice to include it for someone who will go on writing the world. |
| Q-1139 | How should a week in a room compare with a month in a house? | At most a quarter of it. |
| Q-1140 | Should a companion's better blow wait for a weapon the player gives them? | No: they grow by themselves, and a good weapon still beats it. |
| Q-1141 | Should days be allowed to pass at an inn, or only at home? | At an inn too, paid by the night. |
