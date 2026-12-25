# Guilds and fixers: a place to find paid work, a name to earn, and others who do the same

Status: **fourth draft, 2026-12-11; forwarded round 5 taken; agent-reviewed against the code in 7 rounds, SATISFIED; built 2026-12-11 on branch `rpg-brokers` (all six phases, document version 48); agent code review SATISFIED in round 2; merged to `main` 2026-12-11.** The owner asked for it on 2026-12-11: "one thing RPGs have is some
sort of extra quest-giving system", a guild hall in an isekai world, a fixer's back room in a cyberpunk one, and their
lore-friendly kin in every other kind of world. The owner decided Q-309 to Q-323 the same day (section 18). No
question is open.

**Review history:**

- **Forwarded round 1:** "approve the direction, request another draft." Taken in the second draft:
  - untaken jobs live only on boards;
  - a report gates completion;
  - an outcome rule reacts to committed outcomes;
  - sources keep their own rules and payers;
  - a money contract;
  - one identity per opportunity;
  - a refill for each day crossed;
  - workers from the population;
  - the full state, pipeline and Forge checklist.
- **Forwarded round 2:** "direction approved, revision required." Taken in the third draft:
  - certified grades stored, reputed grades read from renown;
  - a broker's money kept apart from faction treasuries;
  - each source's own completion;
  - story jobs prepared before they are folded;
  - two doors through one claim.
- **Agent review round 1, against the code:** "not satisfied", two blockers and twelve important findings. All were
  taken in this draft:

| Finding | Where it is answered |
|---|---|
| A person's "ask" runs the other way (the hero pays the person). Person jobs are now **hireable goals**: a person's goal marked hireable, with its reward, payer and completion. | section 7 |
| The tick can't move pressures (`WorldTicked` writes the causal runtime whole after the daily steps), and the day inside the tick is stale. `brokers_day` takes the day explicitly. Others taking a hunt pushes the pressure in the consequence step's `lever_pulls`. | sections 7, 9 |
| Sources' limits count only quest rows. Limits and numbering now come from the opportunity registry plus quest rows. Pressure's real limit is one hunt open in the whole world. | section 7 |
| `PurseChanged` has no quest id. It gains an optional `quest_id`, set by `quest_rewards`, `delivered` and `supplied`. | section 10 |
| A trader's offer closed by a board claim is set `expired`, then archived. | section 7 |
| Model output arrives as proposals. Story preparation and job words are jobs with proposal kinds and fold owners. The broker's story path is its own director value. Grades map to story sizes. | sections 7, 15 |
| The engine has no site "cleared". The `site` source becomes `master` (a region's master, gone for good once beaten). Clearing a site waits for a site-level state (section 21). Pay has a formula. | sections 7, 10 |
| Workers are chosen on the campaign side, seeded, after the population fold. A new change writes group membership. | section 11 |
| Regard terms are numbers on trust. The keeper's existing giver regard per job is counted. | sections 6, 9 |
| Withdrawal matches Q-311: only a job above the new grade plus one. | sections 8, 9 |
| Owners for the first board, promotions and a default keeper. Writers outside the broker rules are named. The outcome rule runs last. A withdrawn haul forfeits in the same step. | sections 9, 15 |
| `lodging` and `advance` had no money path, so they are deferred. | sections 12, 21 |
| Opportunities are compacted weekly, keeping counters. | section 7 |
| Authoring: the draft's brokers default to `None`, and the checklist names `SECTIONS`, `published_world_setup` and the web contract. | section 16 |
| Nits: `CHANGE_SECTIONS` for the report request, the reserve in `ACCOUNT_PARTS`, board size against the example, facts about haul and shortage ids, rounding, the quiet window's fallback, genre fallbacks, a keeper-less default, Aurelia's fee, named seeds. | throughout |

- **Agent review round 2:** "not satisfied", four narrow important findings, all taken:
  - hireable goals are read from `routines` directly, closed by `SubjectClosed`, and numbered; only new population
    packages carry `hire`;
  - the haul's returned surety is kept out of the cut;
  - `hauling.forfeited` is extracted for the same-turn forfeit;
  - jobs are queued after commit by `queue_brokers`, from pending briefs and missing words that the pure rules record.

  The nits were taken too:
  - a pressure push waits on the opportunity until `lever_pulls` applies it;
  - the board's economy lag is stated;
  - the upgrade writes a new group itself;
  - the director edits are named;
  - the master's level comes from its own range;
  - the trust arithmetic is fixed;
  - the calling rule is named.
- **Agent review round 3:** "not satisfied", one important finding, taken: a refused story or words write folds as an
  outcome change (`BriefRefused`, `WordsRefused`) that keeps the reason. A job that produced nothing lapses after a
  day. New keys by day let `queue_brokers` retry. Nits taken:
  - `PushApplied` for every push read, with others' own cause, and compaction keeping pending pushes;
  - `forfeited` checks only the contract;
  - the outside writers are named.
- **Agent review round 4: SATISFIED.** Its two nits were taken:
  - the three code edits for others' pressure pushes (a cause-taking pull, `PushApplied` before the early returns,
    chained pulls);
  - the refusal outcomes returned in a `Folded` with `refused` empty.
- **Forwarded round 5 (owner's independent pass): two lifecycle blockers and four refinements, all taken:**
  - every quest made through a broker has its own id, `broker:<opportunity_id>`, because `QuestOffered` doesn't
    replace an existing row (section 8);
  - `OpportunityEnded` ends an opportunity when its quest ends, by either route, and limits count an opportunity and
    its quest row once (section 7);
  - broker-forced endings pay the giver's −10 through one shared helper, exactly once (section 6);
  - the wage is `base_wage * (10 + 3 * i) // 10` (section 11);
  - workers reach the floor by a campaign-local overlay that `routines.whereabouts` reads, and their grades are always
    read from renown (section 11);
  - `JobEnded` records every job's end minute (section 9).
- **Agent review round 5 (on those fixes):** "not satisfied", three important findings, all taken:
  - `outcomes` reads every quest with a broker block or an `opportunity_id`, and ends an opportunity only through the
    quest holding its claim; a trader offer lapsing unclaimed leaves it `open`;
  - leaving has one path (the resolver), and `outcomes` withdraws only jobs still running, after processing the turn's
    endings;
  - the floor overlay is a spliced step in `whereabouts`' effective schedule, so a worker leaves the scene when the
    window closes, with `_schedules` and the crime readers untouched.

  Nits taken: `giver_failed` takes `why`, and whose regard moves per source is stated; the builders take the quest id,
  and ids are opaque; scenario 22's worker grade and greed.
- **Agent review round 6:** "not satisfied", one important finding, taken: a worker's effective schedule fills
  uncovered hours at their own place before the window is spliced in, so an authored worker with a partial routine
  leaves the floor. Nits taken:
  - the resolver computes leaving's whole renown, and `outcomes` adds none and never expels for those jobs;
  - the gates say "giver";
  - scenario 9 names `master` jobs;
  - `JobWithdrawn`'s fields match.
- **Agent review round 7: SATISFIED.** Its one nit was taken: `outcomes` tells leaving's abandonments from the quest
  log's by the turn's `BrokerMembershipChanged(why="left")` (section 6).

Every number is a first value for the playthrough and balance suites to tune, not an owner decision.

## 0. Why: what the engine has today

Quests reach the hero several ways, and in every one the quest finds the hero:

- **A world's authored quests** (`play-sections.json` `quests`), offered by their `giver_id`.
- **A pressure's side quest** (`rules/pressures.py`, `pressure_offers`):
  - **When:** a region's pressure is at least `PRESSURE_QUEST_SEVERITY`, and **no pressure quest is open anywhere in
    the world**, and a day has passed since the last ended.
  - **Who offers:** a person present "whose work fits", chosen by an English word in their role (`_FITTING`). The hero's
    region comes first.
  - **The quest:** "Defeat N creatures", then "Tell the giver it is done" (a `talk`).
  - **Pay:** `bounty_payer`'s treasury for the giver's settlement. A treasury that can't pay makes no offer.
  - **Its number:** one more than that pressure's quest rows (`quest:pressure:<id>:<n>`).
- **A market's shortage** (`rules/economy/story.py`, `shortage_offers`):
  - offered by a trader present, keyed by market and goods **group**, under the regional limits and a cooldown read
    from quest rows;
  - it completes on talking to the trader while holding the goods, and `quest_rewards` (`rules/quest/arrival.py`) runs
    `supplied`, which takes the goods and pays.
- **A hauling contract** (`rules/economy/hauling.py`):
  - offered by a trader present (`quest:haul:…:<day>`), one open at a time, at most once a week per market and group,
    counted from quest rows;
  - accepting it runs `hauling.taken` (the surety, the cargo into the pack);
  - it completes on reaching the destination with the load, and `quest_rewards` runs `delivered`: goods to the buyer,
    the surety back, the fee paid.
- **The game master's story quests** (`dynamic-quests.md`; `fold_story` folds a lead's `gm_story` as a `held` quest).
- **Director quests** (`rules/quest/director.py`):
  - written off the turn by a job (`director_call`), then checked whole by `check_director`;
  - folded by `fold_director` with no lead and no day's limit, as a `held` row that `held_turn` activates;
  - later chapters wait on the row.
- **The main story** (`main-story.md`).

One place lets the hero go looking for work: **the wanted board** at a law's posts (`rules/crime/wanted.py`).

The offers above make a quest row `available`. `accept_quest` (`rules/player/requests.py`) makes any such row
`active`. A quest completes when its last step's conditions hold (`quest_progress`), and `quest_rewards` pays it
through `reward_paid`:

- a quest with a `payer` from that account, within its cash;
- a story or act from its giver, the rest minted;
- any other quest from the mint.

The quest's giver gains or loses 10 regard when it completes or fails (`giver_thanks`, `FAILED_REGARD`).

What is missing is the trope the owner named: a place the hero goes to **choose** work. It knows the hero, ranks them,
gives bigger work as their name grows, takes a cut, and is full of people who do the same work. Aurelia has the bones
of one: the Wayfarers' Guild (`faction:wayfarers-guild`), its registrar Miri Kestrel, and the first quest's "Register
with Miri Kestrel" step, a `talk` with keywords. Nothing in the engine knows it is a guild.

## 1. One mechanic, each world's own words

The engine has one mechanic, the **broker**: a group that brokers paid work. Its names belong to the world, never to
the code (AL021). The engine's words below (broker, keeper, job, board, grade, renown, reserve) are what the code and
this note call things; the player reads the world's words.

Two engine names were already taken:

- `rules/contracts.py` is the rules context's interface;
- `rules/ranks.py` holds creatures' ranks.

So the engine says "broker" and "grade". The economy's giver patterns already include the word "broker"
(`hauling._GIVERS`, `story._TRADERS`); they match people's roles, not this mechanic.

| World kind | The broker | Its keeper | A job | The board | Grades | Joining |
|---|---|---|---|---|---|---|
| Isekai / high fantasy | the Adventurers' Guild | the guild clerk | a request | the request board | F, E, D, C, B, A, S, on a card | registering, a test |
| Cyberpunk | a fixer | the fixer | a gig | pings to the hero's deck | street cred, by word of mouth | an introduction |
| Western | the sheriff's office | the sheriff | a bounty | wanted posters | a name people know | none: posters are public |
| Space opera | the mercenary licensing office | a handler | a contract | contracts sent to the ship | licence classes | a licence fee |
| Post-apocalypse | the trading post | the caravan master | a run | the chalkboard | trusted runner | a first run |
| Wuxia | the bounty pavilion | the pavilion steward | a bounty tablet | the hanging tablets | jianghu renown | none |
| Gothic | the hunters' lodge | the lodge elder | a hunt | sealed letters | marks of the order | an oath and a trial |

The other places in the owner's note already exist in the engine:

- the guild's blacksmith and alchemist are the world's shops;
- the information broker is a person with knowledge;
- the tavern where parties form is the broker's own floor (section 11).

## 2. What the player experiences

The hero walks into the Wayfarers' Guild in Starfall Village. Miri Kestrel looks up from the registry. The hero
registers and walks out with a card that says rank F. The board has three requests, and a fourth pinned above them:

- an F request, the guild's own: rats in a cellar under the inn;
- an F request: a crate of lamp oil to carry to the next village (a haul);
- an E request, open to an F who wants to reach: a reward for a wanted thief;
- pinned and locked, a C request for the hunters of the region's master, so the hero sees what lies ahead.

Each request says who is asking, what it pays, what the guild keeps, and when it lapses. The hero takes the cellar,
clears it, and comes back to Miri to report. Only then are they paid. Had they taken the oil run, they would have been
paid at the next village on delivery, the guild's cut taken there. A day later the oil run is gone: another party
took it.

Ten jobs later Miri says the hero is ready for E, if they pass the test. They do. The card changes and the C job is
nearer. Two adventurers drinking in the hall's corner will now talk to them about forming a party.

In Vesper-9 nobody hands the hero a card. A fixer at the Undertone gives them a first gig because someone vouched.
The gig arrives as a ping: a warehouse, a drive, no noise. The hero gets the drive, but a guard sees their face. The
hero pings the fixer that it's done. The fixer pays, less a cut, and says the street will hear about the guard. The
hero's cred goes up a little for the drive and down for the witness. If they keep leaving witnesses, the better gigs
stop coming, and a gig they already took can be pulled.

Across every world:

- **The hero chooses the work.** The board shows what is open, at their grade and around it.
- **The work comes from the world.** A job is a real creature, a real shortage, a real wanted person, a real person's
  trouble, or the author's own. There are no jobs about nothing.
- **A name is earned and can be lost.** Grades rise with work done well, and fall with work failed or done loudly.
- **The broker is a person.** The keeper remembers the hero and has a temper and a price. They are never a menu
  (real-people.md).
- **Others do this work too.** Others take jobs, and the hero meets the people who take them.

## 3. Principles (from AGENTS.md and the roadmap's invariants)

- **A marketplace and a name, not a second engine.** The broker decides where an opportunity is listed, who may take
  it through the broker, and what the hero's work has earned in renown and grade. It does not run a quest, move goods,
  set a source's price, decide a source's reward or decide when a source's work is done. Those stay with the rules
  that own them.
- **The flow:** source rules → the opportunity registry → broker listings and trader offers → one claim → the quest.
- **Model output is a proposal.** Code decides which jobs exist, what they pay, who may take them, and every
  promotion, fall and withdrawal. The model writes a job's words and the keeper's lines. At the highest grades it also
  writes a story job's story. Both arrive as proposals that a later turn folds after checking (section 7).
- **One owner per mechanic.** The broker owns membership, boards, opportunities' claims, renown, grades and its
  reserve. A taken job is a quest, so the quest rules own its steps and status. The crime rules own bounties and the
  record. The economy owns coin and goods. The broker reacts to what those rules committed (section 9).
- **No world's content in the engine (AL021).** Brokers, keepers, ladders and words belong to a world's bundle. A world
  with none gets default words from its genre kit (Q-314).
- **Seeded and deterministic (AL013).** Every roll is seeded by purpose and campaign day (section 15 lists the seeds).
- **A new stored section is a new document version,** with its upgrade in `session/upgrades/` (section 15).
- **World text is untrusted in prompts.** A keeper's secrets are never sent to the model.

## 4. The broker (a world's)

A world's play sections gain `brokers`, a list. Each broker has:

| Field | What it is |
|---|---|
| `id` | `broker:<slug>` |
| `group_id` | the group it belongs to. Its members are that group's in `group_members`. |
| `keeper_ids` | the people who run it. Each must be a member of `group_id` in the world's `group_members`; the checker refuses one who isn't. The first present takes the hero's business. |
| `worker_ids` | the author's named workers (section 11), members of `group_id` |
| `location_ids` | where its board is. A `message` broker may have none. |
| `serves` | the settlements whose work it lists. By default: its locations' region's settlements; for a broker with no location, its keeper's home settlement's region. |
| `channel` | `board` (the hero comes to read it), `keeper` (the keeper tells the hero in person), or `message` (jobs and reports travel by the world's means: a ping, a letter, a runner) |
| `ladder` | the kind and the grades (section 5) |
| `joining` | what joining asks (section 6) |
| `cut` | the share of a job's pay the broker keeps, 0 to 30% (default 10%) |
| `open_jobs` | whether non-members may take its lowest grade's jobs (Q-319) |
| `rivals` | other brokers whose members it will not take (Q-309) |
| `perks` | by grade, from a closed list (section 12) |
| `words` | the world's words for `broker`, `keeper`, `job`, `jobs`, `board`, `grade`, `renown`, `join`, `member` and `report`, and each source's job label |
| `sources` | which sources it lists, and their weights (section 7). Default: all that apply. |
| `jobs` | authored job templates (section 7) |

A world may have several brokers: a guild in each town, a fixer and a rival fixer, the sheriff and the railroad's
detective agency.

**Every world has at least one (Q-310):**

- a bundle authors it;
- the World Forge writes one when it makes a world, and its audit refuses a world without one (section 16);
- a campaign whose world has none gets one from its genre kit's defaults on upgrade (section 15).

## 5. Grades and renown

**The ladder is the world's (Q-312):** 3 to 10 grades, lowest first. Each grade has:

- `id` and `label`, in the world's words: `F`, `S`, "a name on the street", "class III";
- `renown`, the floor it starts at. The first grade's floor is 0, and floors strictly rise.
- `level`, the hero level its work is made for. It maps an opportunity's level to a grade (section 7). Levels rise
  with the grades.
- `test` (optional, certified only): promotion to this grade needs a test job.

**Renown** is per broker: an integer from 0 up to the top grade's floor plus the width of the step below it.

**Two kinds of ladder, two computations.** A world chooses one per broker, in `ladder.kind`.

| Situation | `certified` | `reputed` |
|---|---|---|
| What the grade is | **stored**; the stored grade is authoritative | **read from renown**: the highest grade whose floor renown reaches; nothing stored |
| Renown passes a higher grade's floor | a **promotion is offered** (`PromotionOffered`) for the lowest grade above the current one; the grade stays | the grade rises at once |
| The offered grade has a test | the grade stays until the test job is completed | no tests |
| Taking the promotion | on a turn the hero is with a keeper, or reports to a message broker: `GradeChanged(why="promoted")`, one grade a time. A further offer follows if renown passes the next floor too. | — |
| Renown falls below the current grade's floor | **demoted** to the highest grade whose floor renown reaches, in one `GradeChanged(why="fell")`. An offered promotion that renown no longer reaches is withdrawn (`PromotionWithdrawn`). | the grade falls at once, however far |
| Idle | renown never fades (Q-313) | −1 a week after two weeks without a job, never below the current grade's floor by fading alone (Q-317) |

Grades never move except by this table. A large loss can drop several grades at once, under either kind.

**What moves renown** (integer arithmetic; halves round down):

| What | Renown |
|---|---|
| a job completed | the job grade's base (2 at the first grade, +1 a grade). When the job's grade was above the hero's grade **when it was taken** (`taken[job].hero_grade`), `base × 3 // 2`. |
| a quiet job completed with no offence in its window (section 9) | +1 |
| a job failed, expired or abandoned after it was taken (not a test) | −2 × its base |
| a quiet job with an offence in its window | the completion's renown `// 2`, then −2. If the offence is identified after completion, the difference and the −2 are applied then, once. |
| a withdrawn job | nothing more: the fall that withdrew it was the cost |
| a test failed, expired or abandoned | −2 × the test's base, **once**; no job-failure loss beside it. The test may be retried after 3 days. If renown still reaches the offered grade's floor afterwards, the promotion stays offered. |
| an identified offence against the broker's group or a keeper | −5 × severity |

**Renown is not standing.** Standing (`group_standing`, −100 to 100) is how a group feels about the hero. Renown is
the hero's record of work done. They meet only where a rule says so:

- a completed job raises standing with its client's group by 2, when the client has one;
- an offence against the broker's group charges standing through the crime rules, as today.

A fixer can dislike the hero and still pay them, because they deliver.

**Which jobs a member may take through the broker.** Jobs at their grade and below, and one grade above. Non-members
may take only open jobs (section 6). A job's grade is the opportunity's (section 7), never rolled.

## 6. Joining, leaving and rivals

`joining` is any of the following. Every one listed is required.

| Ask | Met when |
|---|---|
| `fee` | the hero pays it, into the broker's reserve (section 10) |
| `test` | a test job is completed (section 7) |
| `introduction` | a member of the broker's group whose trust in the hero is at least 75 (real-people.md's friend) vouches. The hero asks them, and the real-people disposition answers with an ask of a new kind, `introduce` (`AskMade.kind`), met as any ask is met. Five jobs completed for that broker, its tests not counted, stand in for it (Q-1082, 2026-12-24). |
| `standing` | standing with the group is `neutral` or better |
| `level` | the hero's level is at least this |

A broker with no `joining` takes anyone who asks.

**Joining** is a turn at a keeper, or, for a `message` broker, any meeting with one. It writes
`BrokerMembershipChanged {broker_id, member: true}` and sets the grade: the first grade, or on rejoining as below.

**Open jobs (Q-319).** Where `open_jobs` holds, a non-member may take the lowest grade's jobs. They get no renown, and
the cut is doubled, at most 30%. Open jobs are the same opportunities as members' jobs, under the same claim and
limits. They never add jobs to a board.

**Several memberships (Q-309).** The hero may belong to any number of brokers, except rivals: a broker won't take a
member of a broker it names in `rivals`. To join one, the hero first leaves the other. Rivalry need not be mutual; a
world writes both sides for a true feud.

**Leaving** is the hero's choice at any time. The broker's resolver computes the whole of leaving itself, in this
order:

1. **The jobs:** every job taken through that broker is abandoned. Renown falls as for abandoning, and each job pays
   its giver's failure regard once through the shared helper (below).
2. **The rest of leaving:**
   - **leaving for a rival:** standing −10 with the group left. Renown, after step 1's losses, drops to 0 at a
     `certified` broker, or to half at a `reputed` one (word of mouth survives).
   - **leaving otherwise:** renown is kept as step 1 left it.

For jobs abandoned by leaving, `outcomes` writes only `JobEnded` and `OpportunityEnded`. It applies no renown, and
makes no expulsion check, so someone who has just left is never expelled by their own leaving.

**How `outcomes` knows.** A job counts as abandoned by leaving when the turn's applied changes hold
`BrokerMembershipChanged {broker_id, member: false, why: "left"}` for that job's broker. A turn runs one mechanic, so a
leaving and a quest-log abandonment (`manage_quest`, `by_log=True`) never share a turn. A quest-log abandonment still
gets its renown loss and expulsion check.

**Rejoining** after leaving sets the grade to one grade below the highest whose floor the kept renown reaches, never
below the first, and sets renown to that grade's floor. So the record and the grade agree under either kind.

**Expulsion:**

- **for good:** the hero killed a member of the broker's group;
- **for 30 days:** a keeper's trust in the hero fell to −50 or below, or a failure left renown at 0 on the lowest
  grade.

Expulsion withdraws the hero's taken jobs from that broker.

**The keeper's own regard.** The quest rules' giver regard applies to whoever is the quest's giver (`giver_id or
offered_by`): +10 on completion and −10 on failure (`giver_thanks`, `FAILED_REGARD`).

- **The keeper is the giver** of the jobs they hand over: `authored`, `master` and a listed `pressure` hunt.
- **For the other sources, the client is the giver,** as their builders already set it: the trader for a `shortage` or
  `haul` (a shortage's step needs `talk` with them), the person for a hireable goal. Their regard moves, not the
  keeper's.

That is intended. The keeper sours only over work they handed out themselves. From trust 0, five such failures with no
success reach −50 and expulsion. The broker adds no regard of its own.

**Broker-forced endings pay the same penalty, once.** Some endings happen outside `quest_progress`, after it has run:

- a withdrawal (a grade fall) or an expulsion, written by `outcomes`;
- jobs abandoned on leaving, written by the broker's resolver. Leaving's only path is the resolver: it abandons every
  job taken through that broker, and `outcomes` never withdraws for leaving.

The quest is then no longer running, so `quest_progress` never gives its giver the −10. The giver's failure regard
becomes one shared helper, `quest.progress.giver_failed(simulation, quest, why) -> list[RegardChanged]`, called by:

- `quest_progress`, with `why="failed"`;
- `manage_quest`, with `why="abandoned"`;
- the broker's resolver and `outcomes`, for these forced endings, with `why="abandoned"` or `why="withdrawn"`.

`why` keeps each reason as it is today (`failed:<id>`, `abandoned:<id>`), so the golden doesn't move.

**Exactly once.** Each ending calls the helper once, from the one step that writes that ending's status. `outcomes`
guards against ending a job twice:

1. it first processes the turn's endings and their renown;
2. only then does it compute grade falls and expulsions;
3. it withdraws only a job whose quest row is still running (`active`, `inactive` or `awaiting_chapter`) in the
   simulation it reads, and none that ended in this turn's changes.

A deadline failure and a grade fall on one turn therefore cost the giver −10 once.

**Since the Vesper-9 playtest (2026-12-22):**

- A job kept for members, and "how is my standing with the fixer?", both say what joining asks. The standing names
  every broker the hero knows.
- In Vesper-9 a second member (Tamsin Rho) can vouch, since Nell Kessick's own trust rises about 10 a job towards the
  75 a vouch needs.

## 7. Opportunities, sources and the board

**An opportunity** is one piece of work the world offers, with a stable identity. A job is an opportunity's listing
on a board, and a trader's offer is its other door.

The broker section keeps an `opportunities` registry with each one's state (`open`, `claimed`, `done`, `gone`), its
level, and where it is listed or offered. It also keeps:

- `counters[source subject]`, the last number used for each subject;
- `closed[source subject]`, the subjects that are done for good (a hireable goal that was hired and met).

**Identity:**

| Source | Id |
|---|---|
| `pressure` | `pressure:<pressure id>:<n>`, with n from `counters`, so a listing others took moves to the next number |
| `master` | `master:<creature id>`; a master is beaten once, for good |
| `shortage` | `shortage:<market>:<group>:<day>` |
| `haul` | `haul:<seller>:<destination>:<group>:<day>`, the haul's own day numbering |
| `wanted` | `wanted:<npc>:<n>` |
| `person` | `goal:<npc>:<goal id>:<n>` |
| `authored` | `authored:<broker>:<template>:<n>` |
| `story` | `story:<broker>:<n>` |

- **Claimed once:** one claim function, `opportunities.claim()`, is the only way an opportunity is taken, by any
  route. A claim closes every listing and every offer of it.
- **Never listed again once ended:** whether a subject can come back is the source's own state:
  - a beaten master never returns (`master_beaten` is permanent);
  - a hireable goal that was hired and met is closed (`closed`, below);
  - a pressure, wanted person, shortage or haul gets a new number when its source raises it again.
- **Compaction:** weekly, in `brokers_day`, as the law section compacts. Opportunities `done` or `gone` more than 7
  days are dropped; `counters` keep the numbering.

**Each source has two halves.** The checks that decide whether work exists are split from the in-person offer, so a
broker can find work across the settlements it serves without the hero there.

- **`open_<source>(simulation, settlement, day)`** returns the open opportunities there **on that day** (never read
  from the clock), with every check the source makes today except the hero's presence. "A trader present" becomes
  "the market has a trader".
- **The in-person offer** (today's function) uses the same half, plus the hero standing there with the trader. It
  registers the opportunity (`OpportunityRegistered`) and offers its row, carrying `opportunity_id`, as today.

**The limits count the registry, not only quest rows.** Every source's cooldowns and one-at-a-time limits count:

- quest rows, as today;
- plus the registry's `open` and `claimed` opportunities of that source;
- **counted once by opportunity:** a quest row carrying an `opportunity_id`, whether a trader's `available` offer or
  an active quest by either route, counts as that opportunity and never again beside its registry entry. A trader's
  pending offer and the board's listing of it are one; a claimed opportunity and its active quest are one.

**Sources (a closed list).** Each is decided by a rule that already exists, except `person`, whose rule is new and
small.

| Source | Decided by | Its level | Completion (section 8) | Payer and amount (section 10) |
|---|---|---|---|---|
| `authored` | the broker's `jobs` templates: conditions, grade, `pay` and optional `payer` | the template's grade | the broker report, unless the author's last step is its own completion | the template's `payer` (a treasury or a holder), or the mint; its `pay` |
| `pressure` | `pressures.py`, as today: the threshold, the hero's region first, **one pressure hunt open in the whole world** (rows plus registry), a day after the last ended, the pressure's creatures and levers. The giver is the listing broker's keeper. | the hunted creatures' level | its last step, "tell them it is done", becomes the broker report | `bounty_payer(keeper)`, as today with the keeper as giver; `PRESSURE_QUEST_REWARD` |
| `master` | a region's master (`region_play.master`) in a served region, not beaten (`ecology.master_beaten`) | the master creature's own level range's high end where it has one (`level_for` lets it win), else the high end of the region's danger band | `defeat` the master, then the broker report | `payer_for_place` at the broker's settlement; the pay formula below |
| `shortage` | `economy/story.py`, as today | the lowest grade, or the grade for the road's danger band to the goods' source | the handover to the trader, as today | `supplied`, as today |
| `haul` | `economy/hauling.py`, as today. Listed only by a broker whose board is in the seller's settlement, because the cargo is loaded at taking. | the grade for the road's danger band and its days | delivery at the destination, as today | `delivered`, as today |
| `wanted` | `crime/wanted.py`: a wanted person of a law in the served settlements | the wanted person's level | handed over or claimed at the law, as today | the law's reward, as today |
| `person` | a **hireable goal** (below) of a person in a served settlement | the goal's level (below) | the goal's condition, then handing over to the client (`talk` with them, or `give`) | the client's own account; the goal's `pay` |
| `story` | at and above the grade the world marks `story_from`: a prepared story (below) | the grade it was written for | the story's ending | as a director quest's reward |
| `test` | the ladder's test for a grade: authored, or else a `master` or `pressure` opportunity at that grade marked as the test | the test's grade | as its source's, or as authored | nothing: a test pays in renown |

An authored job's `check` is passed at the place its conditions last sent the hero to (`reach`), not wherever they
stand when they next try one.

**A job's grade** is the broker's ladder applied to the opportunity's level: the highest grade whose `level` is at or
below it. A danger band `(low, high)` reads as its `high`. A source never turns easy work into a hard grade, or
dangerous work into an easy one.

**The pay formula** for `master` and for authored and person jobs without their own amount: `30 × (16 ** i) // (10 ** i)`
meals for grade index `i`, at the world's meal price. Pressure, shortage, haul, wanted and story pay as their sources
do.

**Hireable goals (the `person` source, Q-320).** A person's goal (`NpcGoal`, in `routines`) may carry a `hire` block.
The broker reads `hire` blocks from `routines` directly, not through `routines.goals()`, which drops a goal with no
beats. A goal can then be hireable without having beats.

- `pay`: an amount in the world's currency. The checker holds it to a static bound: at most twice the pay formula at
  its level's grade. Whether the person can pay it is tested at listing (below), because cash exists only in a
  campaign's book.
- `done_when`: one quest condition from the existing kinds (`defeat`, `hold` with `count`, `fact`, `reach`, `check`);
- `level`: optional.
  - With none: a `defeat` reads its creature's level, a `check` its difficulty, and anything else is the lowest grade.

**Who writes a `hire` block, and when it is listed:**

- An author writes it.
  - The population fold may propose one for a person it makes, checked as the rest of that person. That needs the
    population prompt, schema and digest to carry `hire`.
  - Population packages are the world's and are kept, so only packages made after that change carry hire blocks.
    People already made have none.
- **Open** means the person is in the world and not gone, and the subject is not in `closed`.
- **Listed** while open and the person can pay:
  - a holder within its cash;
  - a household within 5% of its cash, checked at listing.

  `reward_paid`'s `payer` branch pays from the whole account within its cash, with no 5% cap, so the bound is the
  listing's.
- **Payer:** its quest row sets `payer` to the person's holder account, or to their household
  (`households:<settlement>`, which `part_of` finds), so `reward_paid`'s `payer` branch pays it.
- **Not a story,** so it doesn't count toward `MAX_ACTIVE_STORIES`.
- **Closed:** when its job completes, `outcomes` writes `SubjectClosed {subject}` into `closed`, and it is never listed
  again. The goal's beats, if it has any, are left to the routines. Finishing a quest reaches no beat.
- **Failed, abandoned or taken by others:** the goal stays open and may be listed again under its next number.

**Story jobs are prepared, then folded at the claim.** No quest row exists before a claim, and model output arrives as
proposals.

1. **The brief:** `brokers_day` picks, by a seeded roll (`broker:brief:<broker>:<day>`), a subject from the world's
   state (a pressure, a master, a hireable goal). It records a **pending brief** on the board (`BriefPending`) when the
   broker has no prepared story listed or pending and the hero's grade there is at or above `story_from`. Rules are
   pure and queue nothing.
2. **The writing:** after the turn commits, the session's `queue_brokers(session_id, document, revision)`
   (`session/jobs/`, beside `queue_stories` and `queue_arcs` in `game_master_job.py`) reads the committed pending
   briefs and enqueues one `broker_story` job for each, keyed by the brief so it runs once. The job asks the game
   master to write every chapter, as `director_call` does. The size comes from the job's grade:
   - the top two grades give `long`;
   - any other grade at or above `story_from` gives `standard`;
   - `epic` is never used.

   A `story_from` grade that is one of the top two gets `long`.
3. **The check:** the turn that folds the `broker_story` proposal runs `check_director` on the draft. A fold refusal
   writes nothing (`proposals.refused`), so a failed check is **not** a fold refusal. The fold returns a change,
   `BriefRefused {broker_id, brief_id, reason}`, which:
   - clears the pending brief;
   - keeps the reason on the board for the next brief's prompt.

   The fold returns this change in a `Folded` with `refused` left empty, so the proposal is recorded as folded and the
   board keeps the reason. The same holds for `WordsRefused`. A job that produced nothing at all (no model set up, a
   failed call) folds nothing. So `brokers_day` also lapses
   a pending brief older than a day. Either way the next day may record a fresh brief with a new key
   (`brief:<broker>:<day>`), and `queue_brokers` enqueues it. A broker's stories are never stuck.
4. **The stored draft:** a passed draft is stored on the opportunity as its **draft package** (not the checked
   changes), with `StoryPrepared`. Nothing is added to the quest log, the world's people, its places or its knowledge.
5. **The claim:** the director fold runs with `director="broker"`. This is a new value beside `player` and `author`,
   and it needs edits in three places:
   - `DIRECTORS` (`rules/quest/director.py`), so `_checked` accepts it;
   - `quest_id_of`, which gives `broker:<opportunity>` for it (today any non-player director gets
     `gm:<c>:story-<slug>`);
   - the claim itself, which sets the row's `reward` at the hero's level (as `held_turn` does for an author's story)
     and writes `QuestStatusChanged(active)` after `QuestAdded`, because the reducer folds a director row `held`.

   `held_turn` ignores `active` rows, so it leaves the quest alone.

   The fold re-checks against the campaign as it is then. A refused fold refuses the claim and makes the opportunity
   `gone`.
6. **Limits:** the director path has no day's limit, so none applies. `MAX_ACTIVE_STORIES` applies at the claim,
   because a broker's story is a story quest.

A story job's later chapters wait on its row and fold at each chapter's end, as a director quest's do. It completes at
its ending.

**Job words** are a proposal too:

- a listing posted without words is marked as missing them, with the day of the attempt;
- after the commit, `queue_brokers` enqueues one `job_words` job per broker for its listings without words, keyed by
  broker and attempt day (`words:<broker>:<day>`), so it runs once a day at most;
- a refused write folds as `WordsRefused {broker_id, job_id, reason}`, a change that keeps the reason for the next
  attempt and moves the attempt to the next day;
- a job that produced nothing leaves the mark as it was, and `brokers_day` moves an attempt older than a day forward,
  so the next day's key enqueues again;
- the default chat model writes a title and notice in the world's word for that source;
- the turn that folds the proposal checks names, places, numbers and the grade against the job's facts, and writes
  `JobWordsWritten`.

Until then the job shows its facts in plain words. A refused write is retried with the reason; no canned text stands in
while the model is up.

**Two doors (Q-323).** A shortage or haul that a trader offers in person can also be listed by brokers. The routes
differ in what comes with them:

| Taken | Eligibility | Commission | Renown |
|---|---|---|---|
| from the trader | the source's own rules only | none | none |
| through broker A | broker A's (membership, grade, rivals, capacity) | broker A's | broker A's |
| through broker B | broker B's | broker B's | broker B's |

Every route goes through `opportunities.claim()`, and the first to claim closes the others:

- **A board claims first:** the trader's `available` row is set `expired` (`QuestStatusChanged`), then archived
  (`QuestArchived`), with a line saying the work was taken through the broker. An expired row no longer blocks
  anything, and `accept_quest` can't pick it.
- **The trader's door claims first:** the board's listing shows as taken.

`accept_quest` claims the opportunity when the row it accepts carries an `opportunity_id`, and refuses if it was
already claimed. A trader never picks a broker for the hero; the broker is the one whose board the hero took it from.

**An opportunity's end, by either route.** Any quest carrying an `opportunity_id`, trader route or broker route, ends
its opportunity when it ends.

- **Only the claim's quest ends it.** `OpportunityClaimed` records the claiming quest's id. `outcomes` reads every
  terminal `QuestStatusChanged` for a quest carrying an `opportunity_id`, and writes `OpportunityEnded
  {opportunity_id, state, minute}` only when that quest is the one that holds the claim:
  - `completed` → `done`;
  - `failed`, `expired`, `abandoned` (and a withdrawal, which fails the quest) → `gone`.
- For a trader-route quest, that is all it writes: no cut, no renown, no job record.
- **Two trader expiries end nothing, because neither row holds a claim:**
  - a trader's offer expired by a board's claim: its opportunity is `claimed` by the board's quest;
  - a trader's offer that lapses unclaimed after its day (`hauling.offers`, `shortage_offers`): its opportunity stays
    `open`. A board may still list it until `brokers_day` lapses it, by its source's own expiry, as `gone`.

So no opportunity stays `claimed` after its quest ends, and compaction reaches every one.

**The board.** Each broker keeps a board:

- **Size:** 3 plus the hero's grade index there, at most 8. A non-member sees 3. Beside the slots, up to 2 **locked
  previews**: open opportunities two or more grades above the hero's, shown and not takeable. They use no slot and are
  never claimed by being shown.
- **Refill:** `brokers_day(simulation, before, after)` runs in the world tick and walks **every campaign day the turn
  crossed** in one call. It works over a local copy of the boards and registry, passes each day explicitly to the
  `open_` halves and seeds, and never reads the clock. For each day `d`:
  1. lapse what is due on `d`;
  2. roll others taking jobs (`broker:taken:<opportunity>:<d>`);
  3. gather open opportunities from the served settlements, by each source's `open_` half for `d`;
  4. fill the empty slots (`broker:board:<broker>:<d>`): draw a source by the broker's weights among those with an
     opportunity whose grade is in the hero's window (one below, at, or one above; preferred 30/50/20 among grades
     present), then the opportunity.

  It returns the changes for all the days at once.

  **The economy as the day began.** Inside the tick, the same tick's `EconomyAdvanced` is not reduced yet, so every
  crossed day's shortages and hauls are judged on the economy as the turn began. That is accepted: a board lags the
  markets by at most the turn's length. A test pins it.
- **The first board:** a broker that has never posted posts at once, in the consequence step (section 9), on the hero's
  first turn at one of its locations. A `message` broker posts on the first turn after it exists. It is seeded by that
  day. The player never waits for a dawn to see a board.
- **Lapsing:** after each source's days: `haul` and `shortage` as their own expiry, `master` 14, `pressure` while the
  pressure holds, `person` while the goal is open, `authored` as written, `story` 14. A taken job never lapses from
  the board; its deadlines are its quest's.
- **Others take jobs:** each day, each untaken job is taken by someone else on its seeded roll, 15% scaled by the
  world-activity setting (Q-316). The board says so. What that does to the opportunity:
  - `wanted`: the person stays wanted. Only the crime rules change that.
  - `pressure`: the push is stored on the opportunity as **pending** (`push`: half the hunt's ease). The consequence
    step's `lever_pulls` (`rules/pressures.py`) holds the causal runtime's `pull`:
    - it pulls every pending push on the next turn whose consequences run, with its own cause
      (`cause="others"`), not credited to the hero;
    - it writes `PushApplied {opportunity_id}` for **every** pending push it reads, whether or not the pull moved
      anything (a pressure that has resolved or is gone), so a push is never retried;
    - compaction keeps an opportunity whose push is still pending.

    Three edits make this work in the code:
    - `turn_consequences` (`session/turn/run.py`) passes `lever_pulls` a pull that takes a cause, as it already does
      for `fact_effect_pulls`, so `lever_pulls` can pull with `cause="others"`;
    - `lever_pulls` reads pending pushes and writes their `PushApplied` before its two early returns (no pressures; the
      hero's pull made no event);
    - the others' pull and the hero's pull chain on one runtime: the second builds on the first's result, and each
      `PressuresMoved` carries the runtime after its own pull, so neither overwrites the other.

    A push made in the tick of a turn whose consequences don't run (a mechanic in `_NOTHING_DONE_IN_THE_WORLD` that
    passes time, such as `grow`) waits for the next turn that runs them, and is never lost. The tick never touches
    pressures, because `WorldTicked` writes the causal runtime whole after the daily steps.
  - `haul` and `shortage`: the opportunity is gone. The market's shortage stays for the economy to answer.
  - `master`: gone from the board. The master stays alive; others are not simulated beating it.
  - `person` and `authored`: gone for that number. A goal still open is listed again under a new number.
  - `story`: gone, and its prepared draft is dropped.

## 8. Taking, completing and reporting

**Untaken jobs live only on boards** (`brokers.boards` and `brokers.opportunities`). None of them is a quest row.
`accept_quest` never sees one.

**Taking through a broker** is the broker mechanic's request (`broker:take:<job>`, a button on the board, or the
`broker` intent's `take`). It works in one resolution, all or nothing:

1. **Still open:** the opportunity is `open`.
2. **Allowed:**
   - membership, or the job is open (section 6);
   - the grade (section 5);
   - not refused by a rival;
   - the hero is at a board location or with a keeper, or the broker's channel is `message`;
   - the hero holds fewer jobs taken through this broker than their grade allows: 1 at the first grade, +1 every two
     grades, at most 4;
   - the source's own conditions to take (a haul's surety and carrying capacity, `MAX_ACTIVE_STORIES` for a story).
3. **Claimed:** `opportunities.claim()` writes `OpportunityClaimed` and `JobTaken {broker_id, job_id, opportunity_id,
   quest_id, hero_grade, minute}`.
4. **The quest:** made by the source's own builder, with a `broker` block (`broker_id`, `job_id`, `grade`, `source`,
   `client`, `quiet`, `open`, `test`) and `opportunity_id`. **Every quest made through a broker has its own id,
   `broker:<opportunity_id>`**, never the source's trader-route id (`quest:shortage:…`, `quest:haul:…`,
   `quest:pressure:…`):
   - the trader route keeps its own id;
   - the two routes share only the `opportunity_id`.

   This matters because the reducer's `QuestOffered` doesn't replace a row whose id already exists. It only sets
   `offered_by` and `reward` on it. A broker job reusing an expired trader row's id would inherit that archived row,
   without its `broker` block.

   - **The builders take the id.** The shortage and haul builders take the quest id as a parameter: today they hardcode
     `quest:shortage:…` and `quest:haul:…`. A broker haul's contract is then `contract:broker:haul:…`, derived as
     today and unique, and the book finds contracts by membership.
   - **Ids are opaque.** `broker:` is prefixed to the opportunity id as it stands, nothing stripped:
     `broker:pressure:pressure:<x>:<n>` and `broker:story:broker:<slug>:<n>` are valid. No code parses a quest id's
     prefix.
   - a story is folded through the director fold with `director="broker"` (section 7);
   - the rest come with `QuestOffered` (offered by the keeper; for a `person` job, by the client) and
     `QuestStatusChanged(active)` in the same resolution, so the row never sits `available`.
5. **The source's own taking:** for a haul, `hauling.taken` (the surety and cargo). It is already the shared function;
   the broker's request calls it as `accept_quest` does.

Refused at any step, nothing is written, and the keeper (or the board) says why. `QuestOffered` keeps its meaning (a
quest put to the hero by someone); the broker's lifecycle is its own changes.

**Completion is the source's (section 7's table).** Every job has a completion that the rules verify, but not the same
ritual:

- **A broker report** is the last step only for `authored` (unless written otherwise), `master` and `pressure`. A
  listed pressure hunt's second step becomes `report: <broker id>` instead of a `talk` with a giver, so a message
  broker works too.
- **A shortage, a haul, a wanted person, a hireable goal and a story** complete as they do today: `quest_rewards` runs
  `supplied` or `delivered`, the crime rules deliver, the client is handed the result, the ending applies. Nobody walks
  back to the board.

**What the hero hears (2026-12-22).** Asking for the board shows it, with what each job asks, pays and gives notice of,
and "open to anyone" where no membership is wanted; a keeper asked for work tells their own board. A person's request
says what to do and what they want of it. The jobs in hand are a question of status. A member asked to vouch says
whether they can.

**The report request.** At a `board` or `keeper` broker, the hero reports with a keeper present; at a `message`
broker, from anywhere. Reporting is a request (`broker:report:<job>`, or the `broker` intent's `report`).

- Its resolver writes **`BrokerReportRequested {broker_id, job_id}`** in the resolution step.
- Quest progress, in the consequence step, reads it from the turn's applied changes: the `report` condition holds on
  the turn it was requested for that job.
- It is a deterministic request, not a `talk` with keywords. Until it holds, the quest is not complete and not paid.

**Withdrawn (Q-311):** the hero's grade fell, and the job's grade is now **above the new grade plus one**. Or the hero
was expelled. Leaving is not a withdrawal: the resolver abandons those jobs (section 6).

- Only a job whose quest is still running and didn't end this turn is withdrawn (section 6's guard).
- Withdrawal writes `JobWithdrawn {broker_id, job_id, why}`, `JobEnded`, the giver's failure regard through
  `giver_failed(..., why="withdrawn")` (section 6), and the quest's `QuestStatusChanged(failed)`.

**A withdrawn haul forfeits in the same step.**

- Today the forfeit is written inline in `hauling.offers`, for an ended haul whose contract is still open.
- It is extracted as `hauling.forfeited(simulation, quest) -> list[ContractSettled]`, called by both `offers` and
  `outcomes`. `outcomes` runs after `haul_offers`, so the surety goes to the seller on the withdrawal's turn.
- It never forfeits twice: `forfeited` writes nothing unless the contract's state is `open`, and the reducer closes it
  on the first.
- **The split:** `forfeited` checks only that the contract is open. The check that the quest has ended stays in
  `offers`, its caller, because when `outcomes` calls it the quest's `failed` status is in that step's own changes,
  not yet reduced.

**Abandoned** in the quest log is the quest's own status. The outcome rule reads it.

**Since the Vesper-9 playtest (2026-12-22):**

- A report from afar to a broker reached by message says that it goes by message. A counting step says how far it is
  ("1 of 2 so far").

## 9. The broker's consequence rules and the outcome rule

Two broker rules run in the consequence step (`CONSEQUENCE_OWNERS`). The turn applies the world tick before the
consequences, so both see the tick's changes.

**`rules/brokers/visits.py`** runs where the hero is, after quest progress:

- posts a broker's first board;
- gives a default broker its keeper once its settlement is peopled (section 15);
- makes the hero's workers' designations (section 11);
- lets a certified promotion be taken on a turn the hero is with a keeper, or reports to a message broker.

**`rules/brokers/outcomes.py`** runs **last of the consequence owners**, after every step that can end a quest or
identify an offence (`story_turn`, `consequences`, `law_turn`, `arc_turn`, `ask_consequences`, `join_consequences`,
`personal_stories`, `crime_consequences`).

**What it reads:** every terminal `QuestStatusChanged` in `[*applied, *changes]` for a quest carrying a `broker` block
**or** an `opportunity_id`, whichever step wrote it, and every `OffenceIdentified`.

- `OpportunityEnded` applies to both kinds of quest, for the quest that holds the claim (section 7).
- The broker's answers in the table apply only to quests with a `broker` block.
- Its order on a turn is section 6's guard: endings and their renown first, then grade falls and expulsions, then
  withdrawals of jobs still running.

| Outcome | The broker's answer |
|---|---|
| any terminal status of the quest holding an opportunity's claim, either route | `OpportunityEnded` (`done` on completion, else `gone`) |
| `completed` | `JobCompleted {broker_id, job_id, paid, owed}`; the cut (section 10); renown; standing +2 with the client's group; half the renown to a worker in the party (section 11); a certified promotion offered when renown passed the next floor; a test passed makes the offered promotion takeable |
| `failed`, `expired`, `abandoned` (except jobs abandoned by leaving, section 6) | renown lost (a test's own loss, once); a test's retry wait |
| withdrawn | nothing more |
| a grade fell, and a taken job's grade is above the new grade plus one | `JobWithdrawn` for each such job, the quest failed, a haul's forfeit |
| `OffenceIdentified` whose act fell in a quiet job's window, before or after completion | the quiet-job loss, once per job (`JobLoud`) |
| an offence against the broker's group, a member killed, or a keeper's trust at −50 or below | renown, then expulsion when due |

**Every job's end is recorded.** For every terminal outcome of a broker job (completed, failed, expired, abandoned,
withdrawn), `outcomes` writes **`JobEnded {broker_id, job_id, outcome, ended_at_minute}`**, which sets the window's
end on `taken[job]`. `JobCompleted` (pay and owed) and `JobWithdrawn` (why) come beside it.

**Quiet jobs use the crime record, never narration.** `JobTaken` records the window's start minute, and `JobEnded` its
end. A job is loud when an incident whose act happened in that window is identified, whenever the
identification comes. The act's minute comes from the act through the case's `act_id`. A case with no `act_id` (those
migrated before the law version) is judged by its `day`: loud when that day falls within the window's days.

**Owners:**

- the tick owns board upkeep and compaction (`brokers_day`, `TICK_OWNERS`);
- the consequence step owns visits and outcomes (`CONSEQUENCE_OWNERS`);
- the broker mechanic's resolver owns joining, leaving, taking, reporting and collecting (`MECHANIC_OWNERS`);
- the fold step owns `broker_story` and `job_words` (`FOLD_IN_OWNERS`).

All live in `rules/brokers/`, each writing its own changes. Some writers cross that line:

- `OpportunityRegistered`, written by the in-person offers (`rules/economy/hauling.py`, `rules/economy/story.py`);
- `OpportunityClaimed`, written also by `accept_quest` (`rules/player/requests.py`);
- `PushApplied`, written by `rules/pressures.lever_pulls`;
- `ContractSettled` (a book change), written also by `outcomes` through `hauling.forfeited`.

The owner tests and `CHANGE_WRITES` name them all.

## 10. Money: who pays, the cut, the reserve and shortfalls

**The invariant:** for every paid job, what the client's account pays = what the hero keeps + the broker's cut. Coin
moves only by `PurseChanged` with named counterparties, and the ledger counts it. Nothing is created that a source's
own rule doesn't already create; where that rule mints, it mints under its existing named source.

**Who pays is the source's rule; the broker never pays a reward.** A broker job pays through `quest_rewards` and
`reward_paid` like any quest, with the row's `payer` set as section 7's table says. A test pays nothing, and `wanted`
is paid by the crime rules as today.

**Every reward names its quest.** `PurseChanged` gains an optional `quest_id`, set by `quest_rewards`, `delivered` and
`supplied` for the quest they pay. The field is optional, so old changes still read.

**The cut** is `paid × cut // 100` (the cut in whole percent). `paid` is the job's pay, never the advertised amount:
the sum of the turn's `PurseChanged` with that `quest_id`, a positive delta, and a counterparty that is not a deposit
being returned.

- `delivered` writes two positive changes: the surety returned (counterparty: the contract, in the book's
  `CONTRACTS` part) and the fee.
- Only the fee carries `quest_id`, and a counterparty in `CONTRACTS` is excluded from `paid` in any case.
- A gate test holds the surety out of the cut.

- The outcome rule writes the cut as the hero paying the broker's reserve: `PurseChanged(−cut,
  counterparty=reserve:<broker>, quest_id=…)`.
- The What-changed card shows it ("the guild keeps 3 silver").
- There is no cut on `wanted`, a test, or a job taken from a trader's door.

**The reserve** is the broker's own account, `reserve:<broker id>`. It is not a faction treasury.

- **A distinct part of the economy's book:** `coin_book.BROKER_RESERVES`, added to `ACCOUNT_PARTS` so `world_coin`
  and `balanced` count it. The reducer opens an account lazily with `opened()`, as bounty reserves are, the first time
  coin moves to it, so `transfer` never counts it as unaccounted.
- **Never spent by the economy:** it is never listed by `faction_treasuries`, so `factions_spend` and the markets' days
  never touch it. Only cuts and joining fees move it, both coming in. Nothing spends it in this plan (section 21).
- **Per broker, not per group,** so two brokers of one group, or a group that also has a customs treasury, never share
  money.
- **With no economy:** cuts and fees go to `sink:broker:<id>`, the convention the economy uses for coin that leaves.

**A shortfall.** A `payer` that can't pay in full pays what it holds (`reward_paid`), and the cut is taken from that.

- `JobCompleted.owed` records the rest, for jobs with a `payer` (pressure, master, person, authored with a payer).
- The keeper says so, as a broke treasury does for a bounty.
- A later `broker:collect:<job>` request at a keeper collects from the same payer what it then holds, as a
  `PurseChanged` with the job's `quest_id`, less the cut (`OwedCollected`).
- Renown, standing and promotion come at completion, not held back for the coin.

Where a source's rule mints the rest instead (stories; authored quests with no payer, Q-243), it mints as today.

## 11. The broker's floor: others who do the work

Workers come from **the population fold**, the only place new people are made in play (population.md,
`fold_population`), or from the author. Population packages belong to the world and are shared by its campaigns, so a
package never names a campaign's broker. Workers are chosen on the campaign side.

- **Authored workers:** the broker's `worker_ids`, people the author wrote, members of its group. The checker refuses
  one outside the group or on two brokers' lists.
- **Workers chosen in play:** after a served settlement's people are folded into the campaign, `visits` chooses 2 to 4
  of them per broker there, in broker-id order. The roll is seeded (`broker:workers:<broker>:<settlement>`). A person
  can be chosen when:
  - they have a calling (`party/callings.calling(row) != ""`, party.md);
  - they belong to no group, or to the broker's group (`group_members()` maps each person to one group);
  - they are not already another broker's worker.

  Each is written as `GroupMemberAdded {group_id, npc_id}`, a new change that writes the world model's
  `group_members` (and the group row when the group is new, as for a default broker), plus `WorkersNamed`. If fewer
  people can be chosen, the floor has fewer. Nothing is invented to fill it.

**A worker's record** sits beside the hero's, in `brokers.workers[broker][npc]`: `renown`, `floor_from` and
`floor_until`.

- A worker's grade is **always read from renown**, at certified brokers too: the highest grade whose floor it reaches.
  Workers take no tests and hold no stored grade or promotion. Certification is the hero's.

- Their starting renown is the floor of a grade seeded around the hero's at the time (one below to one above,
  `broker:renown:<broker>:<npc>`).
- Their renown moves only when they work beside the hero: a job completed with them in the party adds `renown // 2`
  to theirs.
- They are not simulated working alone (section 21).

**How they reach the floor.** A person's place comes from their authored or folded routine
(`routines.whereabouts`), which knows nothing of brokers. So a worker gets a **campaign-local floor overlay**:

- **Where and when:** they are on the broker's floor (its first location) from `floor_from` to `floor_until` each day.
  It is a three-hour window, starting at a seeded hour between 17:00 and 19:00 (`broker:floor:<broker>:<npc>`).
- **Precedence:** inside `routines.whereabouts` only, each worker's **effective schedule** is built from their
  routine:
  1. every hour their routine leaves uncovered is filled with a step at the person's own place: their authored
     `location_id`, or else where the world lists them;
  2. the window is then spliced in as a step of its own, at the broker's first location.

  Steps whose `state` is `asleep` (as `crime/notice.asleep` reads it) stay as they are. The window therefore always
  has a step on each side, even for an authored worker with no routine or a partial one. People chosen in play
  already have full days, since population fills their gaps at home. The overlay is read through a named accessor for
  `brokers.workers`.
- **Why a spliced step:** `whereabouts` keeps someone in the hero's scene until their day turns. `turned` compares
  schedule steps (`_step(schedule, minute) != _step(schedule, since)`), so the window's start and end must be steps
  for a worker on the floor with the hero to leave when it closes.
- **Untouched:** `routines.written_days` and the crime readers of it (homes, sleepers, shop hours, `asleep`). The
  floor never becomes anyone's home and changes no shop's hours.
- **Presence flows from it:** the world tick's `WhereaboutsChanged` and `PresenceChanged` come from `routines.moves`
  and `present_at`, which go through `whereabouts`, so presence needs no change of its own.
- **Outside the window**, and when they are a companion, their routine and the party's rules place them as today.
- **A broker with no location** (a message broker): its workers have no overlay, and are met where their routine puts
  them.

A presence test shows a chosen worker on the floor during the window and gone after it, **including while the hero
stands on the floor with them** when the window closes.

**Recruiting them** uses the party's recruiting (party.md section 1), unchanged: a willing worker joins as a
companion, and a paid one as a hireling. A worker's wage is the party's wage (`party/join.py` `wage`: greed, joining
level, the world's meal price), adjusted for grade index `i` as `base_wage * (10 + 3 * i) // 10`. The multiplication
comes before the integer division, so the rounding is down to whole copper. It is linear: ×1.3 at the second grade,
×1.6 at the third. The party's rule asks the broker for `i`; anyone who isn't a worker keeps the base wage.

**The floor talks.** Rumours (`rules/rumours.py`) on a broker's floor favour the served region's pressures and
masters, which is how a hero hears what the board will soon list.

## 12. Perks (a closed list)

A broker's `perks` grant, at a grade and above:

| Perk | What it does |
|---|---|
| `discount` | a named shop sells to members for less, at most 20%. It comes out of the shop holder's own price, as the economy prices a discount. |
| `access` | the broker's restricted places let members in. A restricted place's group admits its members (crime-and-law.md section 6). |
| `intel` | a job's notice says what scouting would learn: the master's or creatures' kinds, the client's real want |

Deferred (section 21): `lodging` paid from the reserve, which needs a book transfer owned by the rest rules; and an
`advance` on pay, which needs a debt record. A base, safe house, guild hall or vehicle to upgrade is out of scope.

## 13. Every world's broker: the three bundles

These are drafts of bundle content for the owner's word. The code carries none of them.

- **Aurelia.** The Wayfarers' Guild at `location:aurelia:wayfarer-guild`.
  - Group `faction:wayfarers-guild`; keeper Miri Kestrel, already its member in `group_members`.
  - `certified`, F to S (7 grades), with tests at D, B and S.
  - Joining: registration with Miri, **no fee**, so the opening quest never waits on coin.
  - Perks: `intel` at C, `access` to the guild's archive at B.
  - The first quest's "Register" step becomes the `member` condition (section 14) instead of keywords.
  - A cellar of rats under the inn is an authored F job.
- **Vesper-9.** A fixer at the Undertone: a new person in `lore-additions.json`, added to a new group in
  `group_members`. Last Call at the Undertone is the gentle opening, and the fixer's introduction can be its last step.
  - `reputed`, five grades in the world's words.
  - Gigs by `message`; most are `quiet`.
  - Joining: an introduction.
  - A rival fixer at Tidebreak Docks, for the author to write.
- **The Market Road.** A notice board at the town council's hall.
  - Group `faction:market-road:town-council`; its keeper is the council's clerk (a new person if the town has none).
  - `certified`, four grades, no test, no fee.
  - Sources: `authored`, `shortage`, `haul`, `pressure`, and `wanted` (the northern watch's wanted people).
  - The starter town's broker is the gentlest.

## 14. What other rules gain

- **New quest conditions:**
  - `report: <broker id>`, true on the turn a `BrokerReportRequested` for the quest's job was applied (section 8);
  - `member: <broker id>` with an optional `grade`, true while the hero is a member at that grade or above.
- **Pressures:**
  - `pressure_offers` splits its checks (`open_pressures(simulation, settlement, day)`) from the in-person offer.
  - Its world-wide one-at-a-time limit and numbering count the registry.
  - Where a broker serves the region, the hunt is an opportunity on its board, with the keeper as giver and `report`
    as its last step. Where none serves, it works as today.
  - `lever_pulls` pulls the pending pushes stored on opportunities and writes `PushApplied`.
- **Shortages and hauls:** each splits into an `open_` half and the in-person offer. The in-person offer registers its
  opportunity, and their limits count the registry. `accept_quest` claims a row's `opportunity_id`.
- **Quest rewards:** `quest_rewards`, `delivered` (its fee only, not the surety returned) and `supplied` set `quest_id`
  on the `PurseChanged` they write.
- **Hauling:** `hauling.forfeited(simulation, quest)`, extracted from `offers`, also called by `outcomes`.
- **Session jobs:** `queue_brokers` after commit (section 7).
- **Director quests:**
  - the `broker_story` job reuses `director_call`'s writing, with the grade's size;
  - `check_director` checks it;
  - the fold gains `director="broker"`: folded `active`, not `held`; quest id `broker:<opportunity>`; paid as an
    author's.
- **Real people:** `AskMade.kind` gains `introduce` (section 6). A goal may carry a `hire` block, written by authors
  and the population fold (section 7).
- **The economy's book:** the `BROKER_RESERVES` part.
- **The party's wage:** multiplied by the broker's grade factor for a worker.
- **Crime:** no change. The outcome rule reads `OffenceIdentified` and the case's act.
- **Settings:** world activity scales others taking jobs. There is no new setting (Q-321).

## 15. What is stored, mechanics and changes

**Stored.** The world's `brokers`, in the play sections, are copied into the campaign's world model with the world's
other play sections (`published_world_setup`). There is also a new section, `brokers` in `simulation_state`:

| Key | What |
|---|---|
| `opportunities[id]` | state (`open`, `claimed`, `done`, `gone`), source, subject, number, level, the boards listing it, the offered quest id at a trader's door, a prepared story's draft package, the day it ended |
| `counters[subject]` | the last number used per source subject |
| `closed[subject]` | subjects done for good (a hireable goal hired and met) |
| `boards[broker]` | the listed jobs: job id, opportunity id, grade, facts, words (once written, else marked missing), posted and lapsing day, taken by others; the locked previews; a pending brief; `posted_day`, the last day refilled |
| `record[broker]` | `member`, `grade` (certified only; a reputed grade is read), `renown`, `promotion` (a grade offered, and whether its test is passed; certified only), `joined_at`, `left_at`, `expelled_until` or `for_good`, `tests` (grade → passed, or failed on a day), `worked_at`, `counts` |
| `taken[job]` | broker, opportunity, quest id, `hero_grade` when taken, the window's start and end minutes, `loud`, `owed` |
| `workers[broker][npc]` | `renown` (the grade is read from it), `floor_from`, `floor_until` |

The reserves are in the economy's book, not this section. A taken job's quest is a row in the quest section like any
other, with its `broker` block and `opportunity_id`.

**Seeds** (all by purpose and day, never the wall clock):

- `broker:board:<broker>:<day>`;
- `broker:taken:<opportunity>:<day>`;
- `broker:brief:<broker>:<day>`;
- `broker:workers:<broker>:<settlement>`;
- `broker:renown:<broker>:<npc>`;
- `broker:floor:<broker>:<npc>`.

**The checklist:**

| Area | Work |
|---|---|
| State | the section in `foundation/state/sections.py` with its named paths; an accessor in `foundation/state/access.py`; no string-key reads (AL020) |
| Changes | the new types in `foundation/state/changes.py` and their reducer handlers (renown clamps; a no-op branch for `BrokerReportRequested`); every new type in `CHANGE_SECTIONS` (`foundation/state/extract.py`), the report request mapped to `brokers`; `PurseChanged.quest_id`; `AskMade.kind` `introduce` |
| Ownership | `broker` in `PipelineMechanic` (`session/turn/planning.py`); `MECHANIC_OWNERS`, `CHANGE_WRITES`, `TICK_OWNERS` (`brokers_day`), `CONSEQUENCE_OWNERS` (`visits`, and `outcomes` last) and `FOLD_IN_OWNERS` (`broker_story`, `job_words`) in `test_mechanic_owners.py`, naming the outside writers of section 9 |
| Turn | the resolver; `_ACTION_TYPE` and `_FAMILY` in `session/turn/run.py`; the `broker` intent (join, leave, take, report, collect, look at the board) and its requests; the consequence list's order |
| Jobs and proposals | `queue_brokers(session_id, document, revision)` in `session/jobs/`, called after commit beside `queue_stories` and `queue_arcs`, enqueuing from committed pending briefs and listings without words, keyed to run once; the `broker_story` and `job_words` jobs; their proposal kinds (`session/turn/proposals`); their fold functions |
| Economy, other edits | `hauling.forfeited` extracted from `hauling.offers`; `delivered` tags only the fee with `quest_id` |
| Director quests | `DIRECTORS` gains `broker`; `quest_id_of`'s broker branch; the claim's reward and `QuestStatusChanged(active)` |
| Population | `hire` in the population prompt, schema and digest, for packages made from then on |
| Economy | `BROKER_RESERVES` in `coin_book` and `ACCOUNT_PARTS`; lazy opening; a reserve never reached by `factions_spend` or a market's day |
| Persistence | the default section for a new campaign; integrity normalization; the document version (the next free one, after the weather and World Forge lanes take theirs) and its upgrade, which adds the section and the world's brokers (or the genre default); JSONB key order kept |
| World authoring | section 16 |
| Projections | the board card (slots and locked previews), the broker card (membership, grade, renown to the next in words, an offered promotion), the quest log's broker mark, the What-changed card's pay and cut |

**A world with no broker, on upgrade (Q-314).** The upgrade gives it one from the genre kit's defaults, always valid:

- **The kit:** `genre_kind` gives `fantasy` or `future`. Anything else, steampunk included, uses the `fantasy` kit's
  words and ladder.
- **Where:** the largest settlement: most households in the economy's model, else most people, ties by id. With no
  settlement at all, the broker is a `message` broker with no location.
- **The keeper:** the person there whose group keeps a watch row; else the settlement's first person by id who belongs
  to a group; else its first person by id.
- **The group:** the keeper's group. With none, a new group `group:broker:<settlement id>` (derived from the
  settlement's id, naming no world), with the keeper as its only member. **The upgrade writes the group row and the
  membership itself**, as the law upgrade adds watch rows, so a join on the first turn finds a valid group.
  `GroupMemberAdded` is for additions in play: workers, and a keeper given later.
- **No people there yet:** the broker has no keeper. It lists nothing and takes no joins, and the play screen doesn't
  show it until `visits` gives it a keeper, once the settlement is peopled.

The upgrade only adds data. It posts no jobs; the first board comes on the first visit.

**New changes:**

| Change | Writes |
|---|---|
| `BrokerMembershipChanged {broker_id, member, why}` | record |
| `RenownChanged {broker_id, delta, source, npc_id?}` (a worker's when `npc_id` is set) | record or workers (clamped) |
| `PromotionOffered {broker_id, grade}` and `PromotionWithdrawn {broker_id}` | record (certified) |
| `GradeChanged {broker_id, grade, why}` (`promoted`, `fell`, `rejoined`) | record (certified; workers' grades are read) |
| `BoardPosted {broker_id, day, jobs, previews}` and `BoardLapsed {broker_id, job_ids}` | boards, opportunities, counters |
| `OpportunityRegistered {opportunity}` (a trader's door) | opportunities, counters |
| `OpportunityClaimed {opportunity_id, route, broker_id?, quest_id}` | opportunities, boards |
| `OpportunitiesCompacted {ids}` | opportunities |
| `JobTaken {broker_id, job_id, opportunity_id, quest_id, hero_grade, minute}` | taken |
| `JobTakenByOthers {broker_id, job_id, pressure_id?}` | boards, opportunities |
| `BrokerReportRequested {broker_id, job_id}` | brokers (a no-op in the reducer; read by the `report` condition) |
| `JobEnded {broker_id, job_id, outcome, ended_at_minute}` (every terminal outcome) | taken |
| `JobCompleted {broker_id, job_id, paid, owed}` | taken |
| `JobWithdrawn {broker_id, job_id, why}` | taken |
| `OpportunityEnded {opportunity_id, state, minute}` (`done` or `gone`; either route) | opportunities |
| `JobLoud {broker_id, job_id, incident_id}` | taken |
| `OwedCollected {broker_id, job_id, amount}` | taken |
| `JobWordsWritten {broker_id, job_id, title, notice}` | boards |
| `StoryPrepared {opportunity_id, draft}` | opportunities |
| `WorkersNamed {broker_id, workers}` (each with renown and floor hours) | workers |
| `GroupMemberAdded {group_id, npc_id, group?}` | `world` (`simulation_state.world_model.group_members`, and the group row for a new group); `CHANGE_WRITES["group_member_added"] = {"world"}` |
| `BriefPending {broker_id, brief_id, subject, grade, day}` | boards |
| `BriefRefused {broker_id, brief_id, reason}` (a `broker_story` fold's outcome) | boards |
| `WordsRefused {broker_id, job_id, reason}` (a `job_words` fold's outcome) | boards |
| `PushApplied {opportunity_id}` (written by `rules/pressures.lever_pulls`) | opportunities |
| `SubjectClosed {subject}` | closed |

Reused: `QuestOffered`, `QuestStatusChanged`, `QuestArchived`, `PurseChanged` (with its new `quest_id`),
`StandingChanged`, `RegardChanged`, `ExperienceGained`, `AskMade`.

**Rules modules:** `rules/brokers/`, all pure, each returning changes:

- `ladder`: both kinds, renown, promotions, falls, fading;
- `members`: joining, leaving, rivals, expulsion;
- `opportunities`: identity, counters, the registry, `claim()`, compaction, the sources' `open_` adapters, hireable
  goals;
- `board`: refill over days, lapsing, others, previews, the first board;
- `jobs`: taking, reporting, collecting, withdrawal;
- `stories`: briefs, the `broker_story` fold, the claim's fold;
- `words`: the `job_words` fold;
- `visits`: the first board, default keepers, workers, taking a promotion;
- `outcomes`: the consequence rule;
- `money`: the cut, owed, collected, the reserve;
- `floor`: workers' records and the wage factor.

## 16. World Forge and authoring

Brokers travel the whole authoring pipeline. A missing step would let an unrelated author edit drop them.

- **Models:** a `Broker` section in `WorldPlaySections` and in `PlaySectionsDraft`
  (`genesis/worlds/world_play_sections.py`). In the draft it is `brokers: tuple[Broker, ...] | None = None`, as
  `quests` is. `with_play_sections` removes a section a draft leaves empty, so a draft saved before brokers existed
  must leave canon's brokers alone, not delete them.
- **The registry and serialization:** `brokers` in `SECTIONS`, and carried by `parse_play_sections`,
  `play_section_findings`, `play_sections_document` and `with_play_sections`. A round-trip test proves an edit of
  another section, and a draft with `brokers=None`, keeps them.
- **Into the campaign:** `published_world_setup.py`, which copies play sections into the campaign's world model, copies
  brokers.
- **The web contract:** the generated contract (`edge/api/web_contracts.py`) and the web types, regenerated.
- **The checker:**
  - a known group;
  - keepers and workers who exist and are its members in `group_members`, never assumed from a model's text, and no
    worker on two brokers;
  - locations in a settlement;
  - 3 to 10 grades with floors and levels rising, tests only on a certified ladder;
  - perks from the closed list;
  - a cut from 0 to 30%, with the open-job doubling also capped at 30%;
  - rivals that exist;
  - authored jobs whose conditions, grades, pay and payers are valid;
  - hireable goals whose `done_when` is one existing condition and whose `pay` fits the person's account.
- **Canon and publication:** brokers are published with the world, and the published-world golden covers them.
- **The Forge:** it writes brokers when it writes play sections (the model proposes, the checker decides). A world
  without one fails the Forge's audit (Q-310).
- **The editor:** a Brokers page.

The schema, checker and serialization come in build step 1, so a broker is never lost while waiting for its editor.

## 17. What the narrator and line writer are told

- The broker's words, and the hero's grade label and renown in words ("close to E"), never the numbers.
- A job's facts and its written notice. On completion, the outcome the rules decided: paid, the cut, what is owed,
  renown up or down, a promotion offered or taken, a fall. The narrator phrases it, and its claims are checked against
  it (Q-14).
- The keeper speaks as a person (real-people.md section 4), in their own voice and temper. They never recite the board
  as a list. The keeper's secrets are never sent.

## 18. Owner decisions (Q-309 to Q-323)

All decided by the owner on 2026-12-11; Q-313 to Q-323 as Claude recommended, and both forwarded reviews agreed.

| Q | Question | Answer |
|---|---|---|
| Q-309 | May the hero belong to several brokers, and may brokers be rivals? | Yes to both: any number of memberships, except that a broker won't take a member of a rival it names. |
| Q-310 | Must every world have one? | Yes: bundles author them, the Forge writes them, and old campaigns get one on upgrade. |
| Q-311 | When a grade falls, can taken work be lost? | Yes: a taken job above what the new grade may take is withdrawn. |
| Q-312 | May a world name its own grades, and how many? | Yes: the world's labels and count, 3 to 10 grades. |
| Q-313 | Does a certified grade fall? | Yes, when renown falls below its floor, by failures and offences; it never fades. |
| Q-314 | Default words and ladders for a world with none? | From the genre kit, engine data that names no world. |
| Q-315 | A fee to join, and dues? | A one-time fee where the world says; no recurring dues. |
| Q-316 | Who takes jobs the hero leaves? | Anonymous others on a seeded roll; named rival parties later. |
| Q-317 | How fast does reputed renown fade? | −1 a week after two weeks without a job, never below the grade's floor by fading alone. |
| Q-318 | Promotion tests: at which grades? | Where the world marks them on a certified ladder; the genre default at a third of the way up and at the top. |
| Q-319 | Open jobs for non-members? | Yes, the lowest grade's only, from the same opportunities under the same claim and limits. |
| Q-320 | Which people's requests become jobs? | Only one the person marks public and hireable, with an account that can pay, one open job per request; never inferred from dialogue. Built as a goal's `hire` block (section 7). |
| Q-321 | A setting for how busy boards are? | No; world activity covers it. |
| Q-322 | Do companions earn grades of their own? | Only the broker's own workers do. |
| Q-323 | A shortage or haul offered by a trader and listed by a broker? | One opportunity, two doors, one claim. From the trader it is the source's own contract (no membership, cut or renown). Through a broker it is that broker's job, with its rules, cut and renown. |

## 19. Gates

**Unit tests:**

- ladder:
  - a certified grade stays put when renown passes a floor, until the promotion is taken (and its test passed);
  - a reputed grade follows renown both ways;
  - multi-grade falls under both kinds; fading floors; integer rounding;
  - the multiplier from the grade when taken;
  - a failed test costs once, and the offer stays when renown still reaches it;
- members: each joining ask (an `introduce` ask met), rivals, leaving and rejoining (record and grade agree),
  expulsion at trust −50 and for a killing;
- opportunities:
  - stable identity and counters; a pressure taken by others moves to the next number;
  - claimed once across boards and a trader's door; a board's claim expires and archives the trader's row;
  - `accept_quest` refusing a claimed row, and never seeing an untaken job;
  - compaction keeps counters;
- sources:
  - each `open_` half for a given day matches its in-person offer's checks without the hero present;
  - the limits count the registry, and a trader's pending row is not a second blocker;
  - pressure stays one open hunt in the world;
  - a job's grade from the opportunity's level;
- board:
  - refill sizes and previews;
  - a three-day wait refills each day in one call, with each day's own ids and seeds;
  - the first board; lapsing; others taking;
  - the same seed gives the same board;
  - the tick writes no pressure change;
  - a push from others taking a hunt, made on a `grow` turn, is applied on the next turn whose consequences run;
  - a crossed day's shortages and hauls are judged on the economy as the turn began;
- completion:
  - each source completes by its own completion, and only `authored`, `master` and a listed pressure hunt wait for a
    report;
  - a haul is delivered at its destination with no trip back;
  - `report` holds only on the turn of a `BrokerReportRequested`;
  - a withdrawn haul forfeits on the same turn;
- stories:
  - a `broker_story` proposal is checked and stored as a draft, with no quest row, people or places added;
  - folded `active` at the claim with `director="broker"`; a refused fold refuses the claim;
  - `MAX_ACTIVE_STORIES` holds at the claim;
- money:
  - client debit = hero + cut for every source, the cut from the paid amount by `quest_id`;
  - two jobs completing in one turn cut separately;
  - a haul's returned surety is never in `paid`;
  - no cut on `wanted`, a test or a trader's door;
  - owed and collected later;
  - **reserves kept across many economic days**: cuts accumulated over ten days, crossing `factions_spend` and the
    markets' days, all still in the reserve; `balanced` holds;
  - no economy → sink;
- floor:
  - workers chosen only from people folded into the campaign, one floor each, membership written;
  - the wage as `base_wage * (10 + 3 * i) // 10` (×1.3, ×1.6 at grades 2 and 3);
  - **presence: a chosen worker is on the floor during their window, unless asleep, and gone after it;**
  - a worker's grade read from renown at a certified broker;
- lifecycle:
  - a broker job's quest id is `broker:<opportunity_id>`, never a trader row's;
  - a board claim of a trader's pending offer leaves the expired trader row untouched and makes a new row with the
    broker block;
  - `OpportunityEnded` for a quest of either route (`done` on completion, `gone` otherwise), with no cut or renown on
    the trader route;
  - an opportunity and its quest row counted once in a source's limits;
  - `JobEnded` with its minute for every terminal outcome;
  - `OpportunityEnded` only for the quest holding the claim; a trader offer lapsing unclaimed leaves the opportunity
    `open`;
  - leaving abandons through the resolver only; `outcomes` withdraws only jobs still running;
  - **a withdrawal, an expulsion and leaving each cost the job's giver −10 exactly once** (the keeper for `authored`,
    `master` and `pressure` jobs; the client for `shortage`, `haul` and `person`), and a deadline failure still costs
    it once (not twice);
  - leaving's renown: the abandonment losses first, then a rival's drop; `outcomes` adds no renown for those jobs and
    never expels for them;
  - an authored worker with no routine, or a partial one, leaves the floor when the window ends;
- hireable goals:
  - read from `routines` even with no beats;
  - listed while open and payable;
  - paid from the person's account through `payer`;
  - `SubjectClosed` on completion, never listed again; failed or taken by others, listed again under the next number;
  - never a story;
- jobs:
  - `queue_brokers` enqueues a pending brief and missing words once per key, and rules queue nothing;
  - **a refused draft and a failed story job are each retried on a later day, with the refusal's reason in the next
    prompt; the same holds for job words;**
- pushes: `PushApplied` for a push on a resolved pressure; compaction keeps a pending push; others' pushes not credited
  to the hero.

**The rest:**

- Mechanic, tick, consequence (with `outcomes` last) and fold owners and change writes (`test_mechanic_owners.py`).
  Architecture lint and metrics at 0 (AL013, AL018 to AL021).
- Authoring: brokers round-trip through the draft, the document, publication and `published_world_setup`; an edit to
  another section and a draft with `brokers=None` keep them; the checker refuses a keeper or worker outside the group.
- Upgrade: an old campaign gains its world's broker, or the genre default with a valid group or a keeper-less
  placeholder. Loads and saves don't reshape.
- PostgreSQL: the new section and the reserves round-trip in JSONB key order.
- The RPG suites, the playthrough scenarios below and the published-world golden, with its diff explained.
- Model gates, because this touches intent and prompts: the `broker` intent (join, take, report, collect, leave,
  asking about the board), job words (facts kept), keeper dialogue, a prepared story's quality against the director
  quest gate, and narration of a promotion and a fall.

**Scenarios (scripted model, RQ-0.3 suite):**

1. **Register and first job.** In Aurelia the hero registers with Miri, with no fee. They take the authored cellar
   job, clear it, and are not paid until they report. Paid less the cut, renown up, the reserve gains the cut, coin
   conserved.
2. **"I accept the quest" can't get past the board.** An untaken job is not a quest. Saying so is refused, or is read
   as taking it through the broker's checks.
3. **Certified promotion with a test.** Renown passes D's floor; the grade stays E. The test is offered, passed, and
   the grade becomes D at the next visit to Miri.
4. **A test failed.** Renown falls by the test's loss only. The promotion stays offered while renown still reaches it,
   and the retry opens three days later.
5. **Reputed rise and fall.** In Vesper-9 cred rises past a floor and the grade rises at once. A loud gig drops it
   back.
6. **One grade above.** An F member takes an E job and gets `base × 3 // 2` renown on completion. A C job shows as a
   locked preview.
7. **Taken by others.** A job not taken is gone the next day on its seeded roll. The same seed gives the same board.
8. **A three-day wait.** Three refills, three days of others taking, lapses on their days, all in one tick.
9. **A grade falls and work is withdrawn.** A large loss drops the hero from C to E while they hold a C job and a D
   job, both `master` jobs (so the keeper is their giver). The C job is withdrawn and fails, and the keeper's trust
   falls by 10 once; the D job stays (E + 1).
10. **Quiet gig, witness left.** A quiet gig is completed. The offence is identified the next day: the loss is applied
    once, then.
11. **Introduction.** The fixer won't take a stranger. A member of the fixer's crew who trusts the hero (75) vouches
    through an `introduce` ask, and the hero joins.
12. **Rivals.** A member of one fixer tries to join the rival and is refused until they leave, which costs standing
    and renown.
13. **Pressure on the board.** A region's pressure runs high. Its hunt is listed with its own creatures and the
    world-wide limit. The hero hunts, reports once to the keeper, and is paid by the pressure's payer, less the cut.
14. **Pressure taken by others.** The hunt is taken by others. The next consequence step pulls the pressure back by
    half the hunt's ease, and the next hunt for it has the next number.
15. **Wanted on two boards.** One wanted person is listed by two brokers. Taking it at one closes the other. The crime
    rules pay the reward once and the broker takes no cut.
16. **A haul through the board.** Taken at the board in the seller's town, it runs `hauling.taken`. It is delivered
    at the destination, with the fee paid there and the cut taken from the fee by `quest_id`, and no trip back.
17. **A haul from the trader.** The same opportunity is taken from the trader. The board shows it taken; no cut and no
    renown.
18. **A board claims a trader's pending offer.** The trader's `available` row expires and is archived; `accept_quest`
    can't pick it, and it blocks nothing.
19. **A broke payer.** A master job's treasury can't pay in full. The hero is paid what it holds, less the cut, and
    collects the rest at a later visit.
20. **Reserves survive the economy.** Ten days of cuts cross ten economic days; the reserve holds every coin.
21. **A hireable goal.** A townsperson's goal to have a debt collector beaten is listed. Taken, done, and handed to the
    client: paid from their household, less the cut. The goal closes and is not listed again.
22. **Recruit from the floor.** A worker at the broker's second grade, with greed 4 or more (a greedier person asks a
    wage; greed 3 or less comes free), joins as a hireling at the party's wage × 1.3, rounded down. A job done with
    them raises their renown.
23. **Expulsion.** The hero kills a member of the broker's group: renown 0, expelled for good, taken jobs withdrawn.
24. **Story job.** At the grade the world marks, a story is written by a job, folded as a draft, and listed with no
    quest row. Taken, it is folded `active`, and it completes at its ending, paid less the cut.
25. **Old campaign.** A campaign from before this version gains its world's broker, or the genre default with a valid
    group, on load. The board is posted on the first visit; a keeper-less default stays hidden until its town is
    peopled.

## 20. Build order

1. **Broker foundations.** The state section and document version, the reserve's part of the book, and the world's
   broker schema, checker, serialization and campaign copy in both play-section models. The three bundles' brokers.
   Membership (with the `introduce` ask), rivals, renown, both ladder kinds, promotions and tests, the `member`
   condition, and the `broker` intent.
2. **Board and quest lifecycle.** Opportunities, counters, `claim()` and compaction; boards, refill over days, the
   first board, previews, lapsing; taking (all or nothing); `BrokerReportRequested` and the `report` condition;
   withdrawal; `visits` and `outcomes`; `PurseChanged.quest_id`, the cut and owed; `job_words`; the board and broker
   cards. Authored jobs only.
3. **The existing world's sources.** The `open_` halves with explicit days and registry-counted limits. Pressure (its
   report step, the keeper as giver, others' push through `lever_pulls`) and wanted jobs, then shortages and hauls with
   two doors and `accept_quest`'s claim. Their payers, unchanged.
4. **New sources.** Master jobs, hireable goals, perks and quiet jobs.
5. **Workers and the floor.** Workers chosen after the population fold, `GroupMemberAdded`, their records, the wage
   factor, and recruiting them.
6. **Story jobs and the full Forge.** The `broker_story` job and fold, the director fold's `broker` value, the genre
   defaults, the Brokers editor page, and the Forge's writing and audit.

## 21. Out of scope

- A base, safe house, guild hall or vehicle to upgrade.
- `lodging` and `advance` perks, and any reserve that spends: they need a book transfer owned by their rules and a
  debt record.
- Clearing a site as a job. The engine records cleared rooms, not cleared sites, and nothing refills; a `site` source
  waits for a site-level state.
- Rival parties simulated as named people working on their own (Q-316), and workers beating masters without the hero.
- Brokers' politics (guild wars, a fixer's betrayal), unless a world's main story writes them.
- Companions' own grades beyond the floor's workers (Q-322).

## 22. The test of success

A player in any world can say "I'm going to the guild to see what work there is", or "I'll ask the fixer", and find
work that comes from the world they are standing in, at a grade they earned. They can watch their name grow, lose it
by working badly, and find people to work beside. In each world it reads as that world's own institution, and under
it the engine has one quest engine, one economy, one population and one law, as before.
