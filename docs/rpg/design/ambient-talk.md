# Talk around you: people who talk among themselves, and the hero who listens in or joins

Status: **ninth draft, 2026-12-17; forwarded reviews 1 to 5 taken (rounds 2 to 5: "architecture approved"); agent
review against `main` in 6 rounds, the last (of the lines' store) SATISFIED, every finding checked on `main` and
taken; every
owner question decided (2026-12-17); ready to build; not built.** The owner
raised it on 2026-12-13: "for a living world, i would like npcs, party members, to
converse with each other or with me like mantella mod in skyrim … though i dont want their conversation to pollute
the main conversation view as to distract from the main game, while i would be able to converse, interject with the
npcs and even gain quests through them."

It covers:

- **conversations:** two people within the hero's earshot talking among themselves, companions included;
- **its own channel:** where they appear on the play screen, apart from the scene;
- **hearing:** what the hero learns by being there, and when;
- **joining in:** the hero speaking into a conversation, and the quests that can come of it;
- **banter:** companions' camp talk, moved onto the same channel (Q-439, decided).

**The heart of it is one rule: code decides a conversation; the model only phrases it.** Who talks, about what, what
each speaker may say, and what the hero can learn are decided and committed in the turn. The lines are written
afterwards, off the turn's path, and checked speaker by speaker. A conversation can only voice what the engine already
holds. That is the difference from the reference: in it, the model improvises freely, and people promise quests and
tell facts the game doesn't have.

Every number is a first value for the playthrough suite to tune, not an owner decision.

**Review history:**

- **First draft (2026-12-13):** conversations planned by code and committed, lines written after the turn, an
  *Around you* strip, hearing in the turn, joining in through the talk turn, banter on the channel; Q-432 to Q-443.
- **Forwarded review round 1 (2026-12-13): "strong overall direction; keep the architecture; needs another draft".**
  Every finding was checked against `main` and holds. This draft takes each:

| Finding | Where it is answered |
|---|---|
| **Overhearing too broad:** a place may be a whole town's streets or a marketplace | **earshot** by the place's kind: a building's room and a camp are one earshot; a town's open ground or a wide site only the party's own talk; an author may set it per place (section 3); Q-434 revised |
| **Speaker-specific knowledge:** a conversation-wide permission lets one speaker claim what only the other knows; a memory isn't something a person would tell | each speaker has their **own may-say list**: what they know and share freely, what another speaker has said before them in the thread (to react to, attributed, never extended), memories of a closed tellable list, common knowledge of the place; the check is per speaker and in line order (sections 3, 8); joining a speaker who doesn't own the topic gives them only what they heard (section 6); Q-437, Q-438 revised |
| **Unread dots vs "reading changes nothing"** | a presentation-only **read marker**, kept in the browser by campaign and conversation id, never in the document, never sent with a turn (section 5); Q-433 revised |
| **Banter's settings conflict** | "Companion talk" governs banter, "Talk around you" governs everyone else, the strip shows while either is on; banter keeps its occasions and is never held back by the ambient caps, and the ambient step never runs on banter's occasions (section 7); Q-439, Q-440 revised |
| **Topic starvation** | a deterministic bounded-starvation rule: a kind passed over three times at a place goes first next (section 3); Q-435 revised |
| **One call vs a retry** | one call and at most one retry: a budget of two (sections 8, 9); Q-441 revised |
| **Closed threads** | readable afterwards in the journal's *Overheard* (those that carried something, and the last 20 of the rest); never in the strip (section 5) |
| **Late lines** | attached to their conversation wherever it is shown; never reopen a thread, never make knowledge (section 5) |
| **Stale pointers** | a pointer re-read when shown and when joined (sections 4, 6) |
| **Children's topics** | a child takes part only in `small_talk` and is never a conversation's subject: a classification by kind, not by reading text (section 3) |
| **Conversation identity** | at most one conversation a turn, so `talk:<revision>:<place>` is unique; tests for several conversations, rewinds, retries and late jobs (sections 3, 15) |
| **Later extensions:** conversations that evolve, companions' relationships, opportunities | recorded as later work, each expressing committed state and never changing it (section 13) |

- **Forwarded review round 2, of the second draft (2026-12-13): "architecture approved; make five refinements before
  handing it to an implementation agent".** Each is taken in this third draft:

| Finding | Where it is answered |
|---|---|
| **What the hero learns vs what was said:** the fallback gist, or six lines that never state it, can leave the hero knowing what the conversation never told them | **`must_say`** apart from **`may_say`**: what the hero learns must be said by its holder, and the check requires it; the gist always states the `must_say` (sections 3, 4, 8); Q-437 revised |
| **The permission table covers four of seven kinds** | a row for each kind: what its owner may say, and what the others may react to or repeat (section 3); Q-437 revised |
| **A new thread with no lines yet isn't unread** | the browser keeps whether a thread was opened and its line count then: new until opened, unread again when lines arrive after (section 5); Q-433 revised |
| **Closed threads have no stated store** | a conversation that gave the hero something writes a journal entry when it is heard; others leave `open` for a bounded `recent` list of 20; lines in the turn narrations; the journal's projection combines them (sections 5, 8) |
| **Both speakers should speak; the starvation counter when a kind has no topic** | at least one line each, the holder first on the topic (section 8); a kind with no topic at that moment is neither counted nor reset (section 3); Q-435 revised |

Round 2 recommends deferring voice (Q-442), which is this note's recommendation too: later, step 6.

- **Forwarded review round 3, of the third draft (2026-12-13): "architecturally approved, with a small final
  revision before the agent review against `main`".** Each finding is taken in this fourth draft; the three that
  name the repository were checked on `main`:

| Finding | Where it is answered |
|---|---|
| **The holder is undefined for `pair` and `small_talk`**, yet the holder speaks first and is joining's default | a **`lead_speaker`** for every conversation, chosen by code for each kind; the lead opens the topic and is joining's default addressee; holders stay holders of what they own (section 3); Q-437, Q-438 revised |
| **Three speakers named but never specified** | **two speakers** in this version; a topic about someone present who isn't speaking isn't chosen; three-person talk is later work (sections 3, 13); Q-434 revised |
| **`must_say` for `pair` teaches the hero nothing** | each `must_say` has a purpose: **`learn`** (the hero gains it: `hook`, `news`) or **`topic`** (it grounds the talk, or makes a pointer understood, and creates no knowledge) (section 3); Q-437 revised |
| **`heard` isn't bounded** | the document keeps the last **300** (`HEARD_KEPT`, an engine constant); what the hero learned stays with its owners for the campaign; an older conversation leaves the journal's *Overheard* (section 8); Q-433 revised |
| **A hook's ⚑ when `note_lead` refuses** | the ⚑ only when a lead was noted; the fact is learned either way (section 4) |
| **How much of a quest overhearing tells** | its hook and objective, never its reward, terms or an offer: stated in Q-437 for the owner to decide |
| **Gists for every kind** | a gist made by code for each kind, from named fields, each tested (section 3) |
| **Joining's second speaker** | their own `may_say` and, attributed, what was said in the conversation (section 6) |
| **Displayable only in the valid timeline** | checked on `main`: a rewind writes a new revision whose document is an earlier one's (rewind.md), so an undone turn's records leave the document, and revisions only grow, so an id never recurs; the rule: a conversation is shown only if its id is in the current document (section 8) |
| **Banter's occasion inferred, not reused** | checked on `main`: banter's occasion is `voice._occasion` (a rest, or a move of 60 minutes or more, `JOURNEY_MINUTES`); the ambient step calls it, made public, rather than its own test (section 3) |
| **Each companion's side of the split deed** | checked on `main`: `pair_split` keeps only the deed, but each member's relation row keeps its last bond moves with their deed and sign (`relationship_state.<id>.history`); a side is told only while that move is still kept (section 3) |
| **An agent-review checklist** | section 15 |

- **Forwarded review round 4, of the fourth draft (2026-12-13): "architecture approved; make the three corrections,
  then proceed to repository review rather than another design round".** Each is taken in this fifth draft:

| Finding | Where it is answered |
|---|---|
| **`the_hero` contradicts the "no one talked about in their hearing" rule**; the hero isn't named as outside the speaker pool | the hero is never a speaker; the exclusion is of **other people** present, and the hero is its one exception, for `the_hero` (section 3); Q-434 revised |
| **Joining the other speaker erased their own knowledge** | an addressee or a second speaker keeps **their own** eligible knowledge (their side of a `pair`, their memory of the deed, small talk, their own plan's permissions) and adds the lead's `must_say` only as attributed hearsay; for `hook` and `news` the fact never becomes theirs (section 6); Q-438 revised |
| **`heard` dropped the pointer and whether a lead was noted** | `heard` and `recent` keep `about` (the topic's stable reference), `pointer` (the quest's id) and `lead` (the `LeadNoted` id, or none), from which the journal re-reads (section 8) |
| **A stale *Join in*** | refused unless the conversation is still open, the hero is still at its place, and both speakers are still there, awake and eligible (section 6) |
| **"By the hearth" is stored nowhere** | no position within a room in this version: a thread shows its place and its speakers; nothing invents where they stand (sections 1, 5) |
| **The pair's lead by "the larger move"** | by absolute size, then by id; neither move kept, by id (section 3) |
| **The seeds' purposes** | all listed (section 8) |
| **Three more agent-review checks** | added to section 15's checklist |

Round 4 recommends taking Q-439 (banter on the channel) and deferring voice (Q-442): both are this note's
recommendations.

- **Agent review round 1, of the fifth draft against `main` (2026-12-17): not satisfied, 1 high and 10 normal
  findings, 10 minor; the architecture holds.** Each was checked on `main` and holds; this sixth draft takes each:

| Finding | Where it is answered |
|---|---|
| **High:** a companion's `ALSO:` line "yields" to the turn's reaction or interjection, but the line is written in the resolution and the reaction chosen later in `party_deeds` (`deeds.py:316-329`): the same timing problem party.md records | the other way round: a committed `ALSO:` line (`ConversationJoined.also_by`) is the turn's one member speaker, and `party_deeds` reads it and makes no spoken reaction, interjection or banter that turn; regard still moves (section 6) |
| **Normal:** `ambient_conversation` is the legacy path's kind, dropped as stale a tick later (`narration_jobs.py:208`); a store overwrites by id; the job framework tries 3 times | a new job kind, `talk_lines`, never dropped as stale; lines already stored for an id are never replaced; the framework's attempts are the two-call budget (section 8) |
| **Normal:** the narration store keeps 64 rows per campaign and kind, shared with turn narrations | lines under a kind of their own, `talk`: the last 64 conversations keep their lines, older ones show the gist; never in the scene's narration list (section 8); Q-433 |
| **Normal:** a hauling or shortage quest's hook states pay and surety | a quest topic says its title and objective only, and a quest whose title or objective names an amount (`plan.names_an_amount`) isn't a topic (section 3); Q-437 |
| **Normal:** a hook filtered on `note_lead` "would allow" can't then be refused by it | no such filter: a hook is a topic whenever its fact is shared freely; the ⚑ only on a `LeadNoted`; a companion's hook never notes a lead (`protected`) (sections 3, 4) |
| **Normal:** "offered" isn't read by `_offerable`: `QuestOffered` leaves `status` alone | the ⚑ lasts while `plan.offerable` lists the quest **and** its log row has no `offered_by` (sections 4, 8) |
| **Normal:** a rumour has no teller | `news` is led by a local of the place, picked by `talk:<place>:lead`; with no local there, no `news` (section 3) |
| **Normal:** no child classification on `main` | the child rule waits for family to be built; in this version no one is a child (section 3) |
| **Normal:** maps keyed by `talk:<revision>:…` don't keep age in JSONB key order | `heard` and `recent` are lists, oldest first; `open`'s oldest by its `minute` (section 8) |
| **Normal:** `won_a_fight` is noted for an assault the hero started | not tellable when its owner noted `attacked` or `saw_attack` in the same turn: an assault is crime's (section 3) |
| **Normal:** the golden and live campaigns would start making conversations at default normal | upgraded campaigns start with "Talk around you" off, new ones normal; the golden moves by the conversations it makes, explained in its commit (sections 10, 14, 15) |
| **Minor:** `for_price` and weighed facts; earshot from `land_of`; `crime.notice.asleep`; memories' `event`; `pair_split` keeps a kind; `REPLIES:` and `hold_reply`'s `joining`; banter's pair without memories; world-tick turns; `CHANGE_WRITES` and emitters; public helpers; the talk turn's latency gate | each taken where it is stated (sections 0, 3, 6, 7, 8, 15) |

- **Agent review round 2, of the sixth draft against `main` (2026-12-17): SATISFIED, no high findings; 2 normal and 7
  minor, each checked on `main` and taken:**

| Finding | Where it is answered |
|---|---|
| **Normal:** the assault test read memories of the same turn, but an assault is recorded when the fight starts and its win noted turns later; companions get no `saw_attack` | people's memory marks a `won_a_fight` from a fight `charged` with no `law` (an assault, `crime/acts.fight_offences`) as `assault`, for every owner, and it is never told (sections 0, 3, 8, 15) |
| **Normal:** `names_an_amount` finds coins only, so a hauling quest's title and objective pass it; the gate and scenario 16 said it was filtered | a hauling quest is talked of by title and objective, its pay and surety never said; the coin filter stays for titles or objectives that name coins (section 15) |
| **Minor:** weather used no upgrade: its registry default is off, and only `preset(new_game=True)` gives a new game its value | the same pattern; the upgrade writes no setting; the golden's launch path decides, stated in the build commit (sections 8, 10, 14, 15) |
| **Minor:** attempts are per job type, and the narration handler drops stale jobs for every kind | a job type of its own, `rpg.talk_lines`, `max_attempts` 2, its own handler (section 8) |
| **Minor:** `asleep` reads a routine, and the hero has none | used for speakers only; the hero is awake at any turn that can make a conversation, a rest being banter's occasion (section 3) |
| **Minor:** `party_deeds` also clears last turn's reaction | kept; only the spoken line is skipped (section 6) |
| **Minor:** `offered_by` doubles as a giver (a broker's board job) | noted; board jobs are never a `quest` topic (section 4) |
| **Minor:** banter's `ConversationHeard` and `last`, `passed`, a `none` place | banter writes `open` and `said` only, and is made at any place (sections 7, 8) |
| **Minor:** the held reply is for the same turn | worded so (section 0) |

- **Agent review round 3, a confirmation of round 2's corrections (2026-12-17): SATISFIED.** All nine hold on `main`.
  Its two minor points are taken: the assault rule names fights crime charged, and a fight where no law holds stays
  tellable (section 3); the check's retry is the second call within one attempt, the framework's second attempt
  only when no call was spent (section 8).

- **Forwarded review round 5, of the sixth draft (2026-12-17): "architecture approved; incorporate the five
  corrections, settle Q-432 to Q-443, proceed with step 1; no further general review".** Each correction is taken in
  this seventh draft; the two that name the repository were checked on `main`:

| Finding | Where it is answered |
|---|---|
| **`small_talk` has no `must_say`**, so neither the check nor the gist holds it to the subject picked | a `must_say` of purpose `topic`: one statement code builds from committed state for the subject picked (the weather or season from the environment, the place's trade from its role, the day's part from the clock); the gist states it (section 3) |
| **Worry-to-quest pointers have no matching rule** | only by a recorded link: a quest whose log row's `lead_topic` is the worried goal's topic key (`goal:<goal_id>`, as `rules/quest/story.py` writes it), offerable by the worried one; a need has no such link on `main`, so no pointer; never a model decision (sections 3, 4) |
| **Joining before the lines are written** | the joined speakers are given the committed plan (the gist and the lead's `must_say`, attributed) and, if validated lines are stored when the turn runs, those too, as attributed context; never knowledge; lines arriving later change nothing (section 6) |
| **The two-call budget and never-replace need durable, atomic guarantees** (checked: `put_turn_narrations` is `ON CONFLICT DO UPDATE`; the job framework keeps no per-run progress) | a store of its own, `omnix_rpg_talk_lines`, one row per conversation: a call is made only after its claim is committed (`calls_spent` raised atomically, never past 2), so a worker that dies after a call has spent it; lines stored by an update that sets them only where none are, so the first result wins; failure-injection tests (sections 8, 15) |
| **Matching by subject isn't matching a fact** | the check matches whole claims: the `must_say` stated without anything added to it, and any further claim (a cause, a motive, a number, a time, who did it) must be on its speaker's lists; adversarial cases in the unit tests and the model gate (sections 8, 15) |
| **One-time interjection, not a group conversation** | stated: joining is one talk turn with an added line, then ordinary talk with the addressee; the UI says *Join in*, never implies an ongoing group; group talk is later work (sections 6, 13) |
| **Failure conditions and long-campaign measures** | added to the gates (section 15) |

Its recommendations on Q-432 to Q-443 match this note's, Q-441 with durable enforcement (taken). Settling them is
the owner's.

- **Agent review round 4, of the lines' store against `main` (2026-12-17): not satisfied, 3 high, 4 normal and 3 minor
  findings; the claim and store-if-absent mechanics confirmed** (the handler runs outside any framework transaction,
  so a committed claim is durable before the call; an expired lease retried while attempts remain; both statements
  atomic in the repositories' plain SQL). Each was checked on `main` and is taken in this eighth draft:

| Finding | Where it is answered |
|---|---|
| **High:** the job store's identity hashes workspace, user, module, type and key, not the campaign (`job_store.create_job_once`), and `talk:<revision>:<place>` repeats across a player's campaigns | the key `rpg.talk_lines:<campaign id>:<conversation id>`, as every RPG job's names its session (section 8) |
| **High:** lines can't "arrive by the event log": nothing reads the narration events table, and the turn's stream is the gateway's, in memory, ended at the narration's final event | the session read and the turn's response carry the threads and their lines with a state each (`written`, `pending`, `gist`); the rail re-reads a lines-by-ids route while a thread is `pending` (section 5) |
| **High:** newest 320 by `minute` drops `heard`'s older entries behind conversations that gave nothing, ranks a rewound timeline's rows above the live one's, and a pruned row with claims left would restart at 1 | pruned by the document: only closed or written rows the document read no longer lists, at or below its revision; a row with claims left never; a row `closed` when its job ends without lines (section 8) |
| **Normal:** RPG migrations live in `src/app/apps/rpg/migrations`, numbered across every folder (latest `0226`); 0181's foreign keys and row-level security | the folder, `0227` or the next free number, cascading keys and `tenant_isolation` (section 8) |
| **Normal:** priority 20 is above every game-master job (5 to 9) and scene lore (10) | priority 3, below them (section 8) |
| **Normal:** which read decides liveness, and only before the first claim | `get_campaign(read_only=True)`, the `ambient_talk` section only, before each claim (section 8) |
| **Normal:** export and import | the transfer carries the listed conversations' rows beside narrations (section 8) |
| **Minor:** a save point restored after a rewind; registration, the job-types test and enqueue; the stale-drop wording | each stated (section 8) |

- **Agent review round 5, a confirmation of round 4's corrections (2026-12-17): not satisfied, 1 high, 2 normal, 2
  minor; the key, the folder, the liveness read, registration and delivery by re-reading confirmed, and the prune
  doable in one statement, safe against a later revision's job.** Each was checked and is taken in this ninth draft:

| Finding | Where it is answered |
|---|---|
| **High:** a third call in one interleaving: a worker past its lease, its first reply failing late, after the next attempt stored lines and a rewind and a prune removed the row, would re-insert at 1; and a claim could succeed on a closed row | the row is made at 0 by the after-commit hook before the job; a claim is an update only, never past 2, never on a closed row: no row, no call (section 8) |
| **Normal:** a row left `pending` forever when the last attempt dies by lease expiry (no handler code runs), an enqueue fails, or a job fails | `pending` only while not closed and its job (id from its key) is unfinished, else `gist`; the handler closes in a `finally`; the prune takes rows whose job finished (section 8) |
| **Normal:** narrations travel merged into the document, not beside it | `transfer["talk_lines"]` beside `narrative_responses` and `proposals`, written rows only, imported closed (section 8) |
| **Minor:** priority 3 and the ageing of waiting jobs | worded: below game-master jobs queued about the same time, through after a few minutes (section 8) |
| **Minor:** the session read and the turn response carrying threads | the contract change (`RpgLaunchResponse`, `RpgTurnResponse`, the web's generated types) and the byte budget stated (section 5) |

- **Agent review round 6, a confirmation of round 5's corrections (2026-12-17): SATISFIED.** The update-only claim
  stops a third call in every interleaving, a stale worker's included; `pending` is bounded by the job. Its wording
  points are taken (section 8): the row stores its `job_id` (the id hashes the enqueuing user, so no reader rebuilds
  it); a new workspace-scoped `live_job_ids` read (the existing `ended_job_ids` is unscoped and reads a job never made
  as pending); the prune reads the live ids first and stays one statement on its own table, with no join to the jobs
  table; section 15's prune test agrees with section 8.

**Decided** (owner, 2026-12-17): **all of Q-432 to Q-443.** Q-440, how often, yes as this plan states it (one
ambient conversation per place per in-game hour, three open, "Talk around you" off/fewer 25%/normal 50%/more 75%,
normal for a new game and off for one under way; the numbers tuned by the playthrough suite); Q-442, voice playback,
yes, in this version (build step 6), where the reviews had recommended deferring it; the other ten as recommended,
Q-439 included (banter moves to the channel). **Open:** none.

## 0. Why: what the engine has today

- **Talk is one to one, the hero first.** A talk turn (`session/turn/dialogue.py`, `hold_reply` and
  `settle_held_reply`) has one addressee. Their `DialoguePlan` (`rules/dialogue/plan.py`) decides what they may
  reveal and offer; one model call phrases the line, which ends with hidden `OFFERS:`, `REMEMBERS:` and, last,
  `REPLIES:` lines (`dialogue.py:156`; a reply started beside the turn's intent call is used only when its context
  matches, `take_held_reply`); the line is
  checked against the plan. Every quoted part of a talk answer is taken as the addressee's (`lore_links.spoken_spans`).
- **Companions speak between turns** (party.md, 8): one reaction or interjection a turn, chosen by code, in the turn's
  narration. **Banter** is built (`rules/party/voice.banter`, chosen in `rules/party/deeds.py`): on its occasion
  (`voice._occasion`: a rest, or a move that took `JOURNEY_MINUTES`, 60, or more), at the `banter` setting's chance ("Companion talk": off, fewer, normal, more), the pair whose
  regard is furthest from even talk among themselves. It **rides the narration call** (`member_banter`,
  `narration/narrative_engine/writer.py`), so it appears in the main scene. Q-170 had given camp banter "its own call,
  optional and off the critical path"; the build put it in the narration to add no call. A pair's last split deed is
  kept by kind (`party_state.pair_split`); each member's own judgement of a deed is a bond move kept, with its deed
  and sign, in their relation row's last moves (`relationship_state.<id>.history`, `RegardChanged`).
- **The line writer's second speaker isn't built.** party.md's `MEMBER:` field, a separate output for a companion's
  line in a talk answer, waits because the line is written in the resolution (`session/turn/dialogue.py`), before
  `party_deeds` (`rules/party/deeds.py`, a consequence step) chooses the turn's one member speaker, so no code knows
  the member's reaction in time.
- **People's knowledge is gated.** Each fact a person knows has `shares`: `freely` (the default), `when_trusted` with
  a `trust_needed`, `for_price` at its author's price, or `never` (`dialogue/disposition.py`); a freely shared fact
  of weight 2 or more is weighed by the speaker's willingness before it is told. Secrets never reach the model
  (`consequences.names_a_secret_here`, `for_the_model`). The plan also gives **common knowledge** of a place, a group,
  a person or a thing: only what the world states openly (`plan._common_knowledge`). The plan's helpers are private
  today (`_common_knowledge`, `_offerable`); this note makes the two it reads public, as `voice.occasion` below.
- **People's memories are of two sorts** (`rules/people_memory.py`): proposed by the line writer from talk with the
  hero (`confided`, `promised`, `lied`, `asked`, `did`), and witnessed by the rules (`kind: "saw"`, the type in its
  `event`: `won_a_fight`, `quest_done`, `gift`, `attacked`, `saw_attack`, `forced_a_lock`, `threatened`, `saw_threat`,
  `saw_killing`, `saw_death`, `saw_romance`, and members' `deed`). Some are private (a confidence), and some belong to
  crime's silence (a lock forced in someone's sight). `won_a_fight` is noted when a fight is won, for companions and
  those present, an assault the hero started included. The assault itself is recorded when the fight **starts**: crime
  records an `assault` act on its victim (`crime/acts.fight_offences`) and marks the fight `charged`, with no `law`
  (resisting the watch is `charged` with one); the victim's and witnesses' regard moves then too. So an assault and its
  win are usually turns apart, and only the fight's state links them.
- **Leads** (`rules/quest/leads.py`, dynamic-quests.md, 1) start the game master's stories: a pledge, or a hook fact
  the plan shared. `note_lead` holds the limits (one a turn, none while another is pending, none in a fight, the
  daily cap, none to a hidden or protected person: a companion's own story is theirs, party.md 7). A story's quest is
  offered when its giver is with the hero (`story_turn`). Offering a quest sets its log row's `offered_by` and leaves
  its `status` as it was (`QuestOffered` in the reducer).
- **Whereabouts** (`routines.whereabouts`) says where each person is at a minute: the hero's place, their day's
  place, companions with the hero. It says nothing of sleep; crime reads that with `crime.notice.asleep`.
- **A place is a town, a building or a site** (`world/map_atlas.PLACE_KINDS`), its kind read as `land.kind`
  (`survival.land_of`); the engine's readers take `interior`, `venue` and `room` as buildings too
  (`survival.py:896`), and an older place may have no `land`. A building (an inn, a hall, a smithy) is one drawn room
  (maps.md, "One layout"). A town place is its open ground: streets, a square, an open market. A site is a ruin, a
  camp, a forest, a port.
- **Text written after a turn lives outside the document.** A deferred narration lands in
  `omnix_rpg_turn_narrations` (`foundation/persistence/turn_narrations.py`, RQ-1.4): "a narration that finishes after
  its turn committed is therefore no change to the document and no campaign revision." The store keeps the last 64
  rows per campaign and `kind` (`TURN_NARRATIONS_KEPT`) and replaces a row written again under the same id. The
  `rpg.narration` job's kind `ambient_conversation` belongs to the old engine's path below (dropped as stale once the
  game is a tick past it); the job framework tries a job up to 3 times (`MAX_ATTEMPTS`).
- **Turns without the player.** A world-tick turn (`run_world_tick_turn`) runs `turn_consequences` too, while the
  player is away.
- **Presentation state lives in the browser.** The dice and the narration style are kept in `localStorage`
  (`rpgDiceSettings.ts`, `rpgNarrationStyle.ts`), never in the campaign.
- **The old social simulation's conversations** (`world/social/conversation_engine.py`, with
  `session/conversation_hooks.py` and the ambient path in `session/companion_turn_runtime.py`) are reached only from
  the creator's world simulation preview (`edge/services/adventure_world_service.advance_world_simulation`). They write
  lines with no plan and no check. This note doesn't build on them (Q-443), as the news plan doesn't build on the
  old rumour classes (news-and-reputation.md, Q-426).
- **The play screen** has the scene (`RpgSceneText.tsx`, `RpgStoryScene.tsx`), the player rail (`RpgPlayerRail.tsx`),
  and the bar's panels (Inventory, Character, Journal, World; `RpgPlayPanels.tsx`). The addressee is picked in
  `useRpgAddressee.ts`.

What is missing is a room that talks when the hero isn't talking to it: the drovers at the bar arguing about the
road, a companion asking the innkeeper about her brother, and the hero able to listen, or turn round and say
something.

## 1. What the player experiences

**A room that talks.** The hero walks into the Ferry Inn. The scene describes the room as it does today, and says
nothing about anyone's conversation. On the right, a strip, **Around you**, shows a thread with a dot:

- *Dace and Old Maren*. Dace, a companion, is asking the old woman about the ferry that stopped running.

The hero eats, haggles for a room, and an hour later a second thread appears:

- *Harl and Bren, drovers* ⚑. They're complaining that the bridge toll has doubled since the reeve's man took it
  over.

The player can ignore them; the dot stays until they look. Opening a thread shows a few lines of talk in the
speakers' own voices, with when it was said. Nothing in the main scene changes.

**Earshot.** Out in the market square, the hero hears nobody's talk but their own companions'. The square is the
whole open heart of the town; the drovers at the far stalls are out of earshot.

**Learning by being there.** One drover, Harl, knows the toll was doubled by the reeve's man, not the reeve, and
tells the other; the thread always shows him saying it, even before its lines are written ("Harl tells the other
drover that the reeve's man doubled the bridge toll without the reeve's leave"). Because the hero was in the room
and awake, they now know it, as if someone had told them: the journal lists it under *Overheard*, with where and from
whom. The other drover only grumbles and asks who the man is: he didn't know, and the lines never make him know more.

**Joining in.** The player clicks *Join in* on the drovers' thread and types "Who's the reeve's man?". It is an
ordinary talk turn, addressed to the drover who raised it, who answers as his plan allows. The other drover adds a
line of his own. The thread closes into the talk. If the drover has a quest of his own about the toll, his plan
offers it as it would to anyone who asked. Had the player addressed the other drover, he could only say what he
heard: "Ask Harl, he's the one who knows."

**A quest from overhearing.** Old Maren's talk with Dace touched a hook fact of hers (her grandson went to the old
mill and hasn't come back). Overhearing it notes a lead, as hearing it from her would have. The game master's story
job writes a quest from it, and Maren offers it the next time the hero speaks to her.

**Camp** (Q-439). At a rest, Dace and Ines bicker about the hero letting a beaten foe go. Their talk appears
as a thread, not in the scene; the scene tells the rest.

Across every world:

- **The scene stays the hero's.** Conversations never appear in it.
- **A conversation only voices what the engine holds,** and each speaker only what they know. No one promises a
  quest, tells a secret or states a fact that they don't have.
- **What the hero learns, they learn in the turn,** by being within earshot. Reading a thread changes nothing.
- **Joining in is talking,** with the same rules as walking up to someone.

## 2. Principles

- **Planned by code, phrased by the model** (Q-432). A conversation's speakers, topic, what each speaker may say,
  what the hero learns and its hook are decided by a pure rule and committed as a change. The model writes lines
  from that plan, after the turn, and they are checked against it, speaker by speaker.
- **One turn pipeline.** Planning a conversation and hearing it are part of a turn (`session/turn/run.py`). The lines
  are text, kept outside the document, like a deferred narration: no change and no revision.
- **The scene is the hero's** (Q-433). The narrator is never told of a conversation, and nothing of one is quoted in
  the scene.
- **What the hero knows is not what the player has read.** Knowledge is the turn's; a thread's read marker is the
  browser's, and nothing reads it but the strip.
- **Nothing new is learnable.** Overhearing gives only what a speaker would tell anyone: a rumour of their place, a
  fact they share freely, a hook. A secret, a fact that waits on trust, or a quest offer needs the hero to talk to
  them.
- **A conversation changes no one but the hero.** The people in it learn nothing from each other, gain no memory,
  and move no regard; it voices state, never writes it (section 13).
- **Not a second simulation.** This reveals the life the world's rules already keep (news, family, politics, the
  economy, companions, quests); it never makes a life of its own through dialogue. As those rules grow, conversations
  read them; they never stand in for them.
- **One owner per mechanic.** Talk is the dialogue step's; leads are `rules/quest/leads.py`'s; rumours and word are
  `rules/rumours.py`'s (the news plan's `rules/word/` once built); banter's choice and companions' reactions are the
  party's; memories are people's memory's; silence about crimes is crime's. This note's rule owns only choosing and
  recording conversations.
- **No world's content in the engine (AL021).** Topics are engine kinds; the lines are in the world's voice because
  they come from its people's profiles.
- **Seeded and by the clock.** Rolls are `rng_for(campaign seed, minute, purpose, stable_sub_index(place))`, purpose
  `talk:<place>`. No wall clock, no `uuid4` (AL013).
- **A new stored section is a new document version,** with its upgrade in `session/upgrades/`.

## 3. A conversation

**Earshot** (Q-434). A conversation is made only among people within the hero's earshot. In this version, earshot
is read from the place, with no distances or acoustics:

| A place's `talk` | Who can be overheard | Default for |
|---|---|---|
| `room` | everyone at the place | a building (one drawn room), a venue of a city's district included; a site of kind `camp` |
| `party` | only the hero's companions, among themselves | a town's open ground; every other site; a place with no kind |
| `none` | no one | nothing by default; an author sets it (a shrine, a library, a sickroom) |

The kind is read as the engine reads it elsewhere: `survival.land_of(place)["kind"]`, with `interior`, `venue` and
`room` taken as buildings (`survival.py:896`). A city of districts has no town for its venues to stand in, so the atlas
keeps a venue there as a site with a `settlement`, its district: it is read as a building (corrected 2026-12-19; until
then no place in Vesper-9 was a room, and only companions could be overheard there). An author may set `talk` on any place (section 11). Where a world gives a building's back room a place of its own,
its talk is that place's: a conversation in the back room isn't heard in the common room.

**When one starts** (Q-440). At the end of a turn, after every other consequence step (section 8), the rule looks at
the hero's place:

- the turn is the player's: a world-tick turn while the player is away (`run_world_tick_turn`) makes none, since no
  one is there to hear it;
- the place's `talk` isn't `none`, and the `ambient_talk` setting isn't off;
- the hero isn't in a fight, and the turn isn't one of banter's occasions (a rest is one, so the hero is always awake
  at the end of a turn that can make a conversation; the hero has no routine for `asleep` to read), as banter's own reader decides it (`voice._occasion`, made public as `voice.occasion`; never a second
  test of the step's own: section 7);
- no conversation began at this place within the last **60 in-game minutes**, and fewer than **3** are open here;
- a seeded roll at the setting's chance passes: fewer 25%, normal 50%, more 75% (section 10);
- a topic exists (below) with speakers for it.

The cap is by game time, not by turns: ten quick talk turns at the bar don't make ten conversations. A turn makes at
most one conversation (this step makes one; banter, on its own occasions, makes the only other kind), so its id is
unique.

**Who talks** (Q-434): **two people**, from those `routines.whereabouts` puts at the hero's place at the turn's end
minute, awake (`crime.notice.asleep`, the one reader of sleep), within earshot. **The hero is never a speaker**: they are outside the pool, never given words (section
8). Conversations of three are later work (section 13); in this version, a topic about **another person** present who
would not be one of its two speakers isn't chosen, so no one is talked about in their hearing without a say; `news`, told in the third
person, isn't chosen where anyone it is about is present, its two speakers included. The hero
is the one exception: a `the_hero` topic is about the hero, and needs them present (they may listen, or join in). The
speakers:

- the people of the place and companions alike, where the place is a `room` (a companion talking to a local is the
  most living part); only companions where it is `party`;
- never the hero's addressee this turn: they are talking to the hero;
- never someone hidden, or held by the law, or a foe;
- **a child**, once family is built (family.md, 4), takes part only in `small_talk`, and no topic is about a child.
  The restriction is by topic kind, which code assigns, never by reading the text. Built with family (2026-12-17):
  the kinds other than `small_talk` read the speakers who are not `kinship.minors`, and drop a topic whose subjects
  (its ids, and the people its `must_say` names) include one.

**What about** (Q-435): a closed list of topic kinds, each read from committed state:

| Kind | Read from | The hero learns (section 4) |
|---|---|---|
| `hook` | a speaker's knowledge fact marked as a hook, shared with anyone unasked: `shares: freely` and not weighed by willingness (weight 1) | the fact; and a lead, when `note_lead` notes one (section 4) |
| `news` | word that has reached the place's settlement, in its telling there, better than the hero has heard it (`rumours.news_here`, news-and-reputation.md, 6; built), never about the hero, with a local of the place to tell it; its people are the topic's subjects | the rumour, and the facts its telling carries |
| `quest` | a quest a speaker's plan would offer (`plan.offerable`) that isn't yet offered to the hero (no `offered_by` on its log row), whose title and objective name no amount (`plan.names_an_amount`) | a pointer, ⚑: never the offer |
| `worry` | an unhidden goal of a speaker's, or a need at its worst | nothing; a pointer only where a quest is recorded as answering it (below) |
| `the_hero` | a **tellable** memory of a speaker's about the hero (below), only if the hero is present; and the hero's reputation where the locals live (news-and-reputation.md, 7): one topic a settlement where word of the hero is heard there, its hearsay the must-say, told as what is said (`_reputation`) | nothing |
| `pair` | two companions' regard and the deed that last split them (`pair_split`), as banter reads them | nothing |
| `small_talk` | the weather, the season, the place's trade, the day's part | nothing |

**A quest answers a worry** only by a link the engine has recorded, never by likeness of text and never by the model:
a quest whose log row's `lead_topic` is the worried goal's topic key (`goal:<goal_id>`, which a story's quest records
from the lead it grew from, `rules/quest/story.py`), not ended, not yet offered to the hero, and offerable by the
worried one (`plan.offerable`). A need at its worst has no such link on `main`, so it carries no pointer. With no
recorded link, a worry is talked of with no ⚑.

**Tellable memories** are a closed list of witnessed memories (by their `event`) a person would talk about in
company: `won_a_fight`, `quest_done`, `gift`. A `won_a_fight` from an assault crime charged (a law held there and
recorded the act) is never tellable, for any owner, companions included: who talks of it is crime's. A fight where no
law holds, or on someone the law already wants, isn't crime's, and its win is tellable like any other. People's memory, which notes the win from the fight's state
(`_fallen`), marks it `assault: true` when that fight is `charged` with no `law`; the ambient rule reads the mark. A
memory noted before the mark existed has none and stays tellable. Never a memory from talk with the hero (`confided`, `promised`, `lied`, `asked`, `did`: what
was said to them is theirs), never crime's (`forced_a_lock`, `attacked`, `saw_attack`, `saw_killing`: crime's
noticers decide who talks of those, crime-and-law.md), never `threatened`, `saw_threat`, `saw_death` or
`saw_romance`.

**Which kind** (Q-435). The order above is a preference, with a bounded-starvation rule, all deterministic:

- each place keeps, per kind, how many times in a row that kind had a topic and was passed over (`passed`);
- a kind passed over **3** times goes first, the earliest in the order among such kinds;
- otherwise, the first kind in the order with a topic;
- when a conversation is made, the chosen kind's count is reset, and every other kind that **had a topic at that
  moment** is counted up. A kind with no topic then (no news at the place that hour) is neither counted nor reset: the
  count measures chances it was eligible for and lost, so it keeps its place in line until it has something to say.

So a busy inn with a new hook every hour still talks of its news, its worries and the hero now and then. A topic not
spoken of at this place in the last 7 days is chosen before one that was (`said`); within a kind, the topic newest in
the world first, then by id.

**The lead speaker** (Q-437). Every conversation has a **`lead_speaker`**, chosen by code: the one who opens the
topic, and joining's default addressee (section 6). Where a topic has one holder, the holder leads; where it hasn't,
code picks. A **local** is a person of the world at the place who isn't a companion. The **other speaker**: for
`pair`, the pair's other companion; otherwise one present and eligible, a local before a companion, then by a seeded
pick (`talk:<place>:second`).

| Kind | Holder | `lead_speaker` |
|---|---|---|
| `hook` | the fact's knower | the holder |
| `news` | the place's word: a rumour has a place, not a teller (`rules/rumours.py`) | a local, by a seeded pick (`talk:<place>:lead`); none, no `news` |
| `quest` | the person whose quest it is | the holder |
| `worry` | the worried one | the holder |
| `the_hero` | the memory's owner | the holder |
| `pair` | each companion, of their own side | the companion whose kept bond move at the split deed is the larger **by absolute size** (−5 leads +3: the angrier or the warmer, whichever was moved more); a tie, by id; one move kept, its owner; neither kept, the first by id |
| `small_talk` | no one | a local before a companion, then a seeded pick (`talk:<place>:lead`) |

**What each speaker must and may say** (Q-437). The plan gives each speaker their own lists, and nothing else:

- **`must_say`**: the least the conversation has to put into words. It belongs to the lead speaker, who says it, first
  on the topic. The check requires it in their lines (section 8), and the gist always states it. Each item has a
  **purpose**:
  - **`learn`**: the hero gains it when the conversation is heard (`hook`, `news`): what the hero knows and what the
    thread shows can't differ;
  - **`topic`**: it grounds the conversation, or makes a pointer understood (`quest`, `worry`, `the_hero`, `pair`,
    `small_talk`). It creates no knowledge: only a `learn` item is ever a hearing change (section 4).

  Every conversation has a `must_say`, so the check can always hold the lines to the topic code chose.
- **`may_say`**: what a speaker is allowed to say besides, grounded in what they hold.
- **what the others may do with it:** once the lead has said it, the other speaker may react to it, ask about it, or
  repeat it as the lead's ("so Harl says"), never add to it.

By kind:

| Kind | `must_say` (the lead's), and its purpose | `may_say` (the lead's) | The other speaker |
|---|---|---|---|
| `hook` | the fact (`shares: freely`, no `trust_needed`); `learn` | how it touches them; common knowledge of the people and places it names | react, ask, repeat as hearsay; nothing about the fact beyond what was said |
| `news` | the rumour as its telling carries it, with the facts the telling carries; `learn` | where they heard it; common knowledge of what it names | the same |
| `quest` | the need, by the quest's title and objective only (never its hook text, which may state pay or surety); `topic` | how it weighs on them | the same; never the reward, a price, terms, or asking anyone to take it on |
| `worry` | their unhidden goal, or their need at its worst, as stated (a brother gone, nothing to eat); `topic` | how they feel about it | the same; never a cause, a place or a fact about it that the world doesn't hold ("he went to the mill" only if a fact says so and its holder may say it) |
| `the_hero` | the deed, as the tellable memory records it (its kind, subject and day); `topic` | what they made of it | react; if they also hold a tellable memory of the same deed, tell it their own way |
| `pair` | the deed that split them, by its kind (`pair_split`), when their regard is below even; nothing when it isn't; `topic` | their own side of it: approving or objecting, by the sign of their own bond move at that deed while their relation row still keeps it (`relationship_state.<id>.history`), else no side; their regard as a tone (sniping, easy, even) | the same as the lead, of their own side: each companion holds their own side, and neither states the other's |
| `small_talk` | one statement of the subject picked, built by code from committed state: the weather or the season as the place's environment shows it ("the rain has set in"), the place's trade by its role, or the day's part from the clock; `topic` | anyone: the weather and the season as the place's environment shows them; what the sky will do only from a local of the region (`forecast.told`, as `plan.WEATHER` gives it); the place's trade by its role and description; the day's part | the same |

For every kind, anyone may also use **common knowledge** of the place and the speakers' public profiles
(`plan.common_knowledge`, `for_the_model`). No one, in any kind, says a fact `when_trusted`, `for_price` or `never`, a
freely shared fact weighed by willingness, a secret, a hidden goal or a leaning (a companion's leanings judge deeds, but are never sent to the model).

**What it never is:** a secret; a quest offered; a price, a promise or a threat; a plan between foes against the hero
(eavesdropping on plots is later work, section 13).

**The plan** is committed as `ConversationHeard` (section 8): its id (`talk:<revision>:<place>`, so a conversation
written for an undone turn names a revision the new timeline doesn't have, as `lead_id` does), the place, the minute,
the speakers and the lead, the topic kind and its reference, each speaker's `must_say` and `may_say`, what the hero
learns, and a **gist**: one sentence code writes from the plan, in the world's words for its people. The gist **always
states the `must_say`**, attributed to the lead speaker, from named fields only, never from the model:

| Kind | Gist | From |
|---|---|---|
| `hook` | *Harl tells Bren that* the reeve's man doubled the bridge toll without the reeve's leave. | the fact's own text |
| `news` | *Maren tells Dace that* the ferry has stopped running. | the rumour's telling's text |
| `quest` | *Harl talks of* the toll-keeper's ledger: someone must bring it to the reeve. | the quest's title and objective |
| `worry` | *Old Maren worries aloud:* her grandson hasn't come back. | the goal's or the need's text |
| `the_hero` | *Bren tells of* the day the hero won a fight against the Red Hand. | the memory's kind, subject and day, by code's phrase for the kind |
| `pair` | *Dace and Ines argue over* letting a beaten foe go. | the deed's kind only, as `pair_split` keeps it, by code's phrase for the kind; with no split, *Dace and Ines talk on the road.* |
| `small_talk` | *Maren and Bren talk about* the weather: the rain has set in. | the subject picked, and its statement from committed state |

The gist is shown at once, before any line is written, and is what the thread says if the lines never come, so
whatever happens to the lines, the thread shows what the hero learned from it. World text in a gist (a fact's, a
rumour's, a quest's) is shown as the world wrote it, as the journal shows it today.

## 4. Hearing

**The hero hears it in the turn** (Q-436). A conversation is only made within the hero's earshot while they are awake
(section 3), so whatever it gives the hero is heard when it is committed:

- a `news` topic: `WordHeard` with `how: "overheard"` at the place's telling (the news plan, built; the word read
  back by id, so the line keeps where it happened) and the facts its telling carries (`FactLearned`);
- a `hook` topic: `KnowledgeShared` from its holder, always; and `note_lead` with the fact as its topic, so a lead is
  noted under every limit it has today (one a turn, none pending, the daily cap). A lead is to its holder, and its
  story's quest is offered by them when the hero next talks to them (`story_turn`). A hook is a topic whether or not
  `note_lead` would note its lead: the step calls it, and reads what it returned. The thread's ⚑ and the journal's
  lead mark are shown **only when a `LeadNoted` was committed**: where `note_lead` refused (a lead already noted this
  turn, one pending, the cap, a companion's own hook, which is `protected`), the hero still knows the fact, and nothing
  promises work;
- a `quest` or `worry` topic: no change beyond the record. The ⚑ points at someone who would offer the hero work if
  asked (for a `worry`, only by section 3's recorded link). It is re-read each time the strip or the journal shows it and when the hero joins, and lasts while
  `plan.offerable` still lists the quest for its owner **and** its log row has no `offered_by` (offering sets that
  and leaves `status` alone, so `offerable` alone would keep an offered quest): where the quest has gone, been
  offered or been taken, the ⚑ is gone and the journal's pointer lapses. (`offered_by` doubles as a giver elsewhere:
  a broker's board job carries it from the start, `brokers/jobs.py`. Board jobs are offered by the board, never a
  `quest` topic, so the edge doesn't arise; a quest whose row names a giver only by `offered_by` reads as offered,
  which errs toward no ⚑.)
- others: nothing beyond the record.

Reading a thread is not a turn and changes nothing (Q-436). Listening takes no game time: the turn that made the
conversation already passed it.

**The journal** gains *Overheard*: each conversation that gave the hero something (a fact, a rumour, a lead, a
pointer), with the gist, where, when, who and its lines once written; it is recorded when it is heard (`heard`,
section 8).

## 5. The channel

**Around you** (Q-433): a strip in the player rail, under the hero's card.

- One row per open thread at the hero's place: who (an initial each in the tint the story gives their quotes, and
  their names), ⚑ for a live pointer or a lead, an unread dot, a mark that it opens, and the first two lines of the
  gist, without an opening that only says who talks to whom (2026-12-19). It never opens on its own and never takes focus. No position within the room is shown or
  stored in this version: `routines.whereabouts` gives a person's place, not where in it they stand, and nothing
  invents it (bubbles on the local map, later, would read `world/map_people`'s spots).
- **Listen** opens the lines, the speakers' names and tints as the scene marks quotes, with the in-game time. A play
  button reads the written lines aloud, each in its speaker's designed voice (Q-442, decided): only when the player
  presses it, never on its own, never during a live call. It plays the stored lines and makes nothing: no turn, no
  change, no knowledge. A thread with no lines yet shows no play button.
- **Join in** (section 6).
- Threads close when the hero leaves the place, when they are joined, or 3 in-game hours after they began. A closed
  thread leaves the strip. It stays readable in the journal's *Overheard* when it gave the hero something (among the last
  300), and otherwise among the last 20 closed threads (section 8 says where each part is kept).
- The strip is shown while either "Talk around you" or "Companion talk" is on (section 7). With no thread open it says
  that no one near is talking (2026-12-19; it was left out, so a quiet room looked broken), except on a phone.

**The read marker** (Q-433) is presentation only. The browser keeps, per campaign, in `localStorage` (as the dice and
narration style are), for each thread the player has opened: that it was opened, and how many lines it had then; the
last 200 threads. A thread is **unread**:

- from when it appears until the player opens it, whether or not its lines have been written (the gist alone is new);
- again, when it has more lines than it had when last opened (lines that arrived after a look at the gist).

The marker is never in the document, never sent with a turn, and nothing but the strip and the journal read it:
opening, closing and rereading a thread changes no state and makes no revision. On another device, threads show as
unread once.

**Late lines.** The lines of a conversation are attached to its id, wherever it is shown. Lines that finish after
the thread closed (the hero left, or joined) appear in the journal if it is listed there; they never reopen a thread,
never make knowledge, and never reach the scene.

**How the rail gets them.** The session read the play screen takes on load and after each turn
(`GET /api/rpg/sessions/{session_id}`, and the turn's response) gives the rail the open threads at the hero's place
(id, speakers, gist, kind, ⚑) and each thread's lines where they are stored, with a state per thread: `written`,
`pending` (its job may still write) or `gist` (no lines will come; section 8 says how each is read). The session
read already loads the whole document and merges narrations from their table (`with_narrations`); the lines of at most
three open threads are one more read by key. The journal's threads are not in it: the journal reads them when it
opens. This changes the API contract: `RpgLaunchResponse` and `RpgTurnResponse` gain the threads, and the web's
generated API types are regenerated; the threads count within the turn response's byte budget
(`traced_response.py`), and a test holds that they are never dropped silently. Lines are written by a worker, which can't reach the
turn's in-memory stream (`foundation/turn_stream.py`, which ends at the narration's final event, in the gateway's
process), and no route reads the narration events table today, so lines arrive **by re-reading**: while a thread the
player can see is `pending`, the rail re-reads a small lines-by-ids read (a new route, scoped to a campaign the player
owns, as the session read is) every few seconds, and stops once each is `written` or `gist`. The journal reads the
same way when it opens. A live event stream for the session is later work, not needed for this.

**The scene says nothing of conversations.** The narrator isn't told of them, so a thread never surfaces in the
prose; the scene may describe the room as busy, as it does today.

## 6. Joining in

**Join in** (Q-438) makes the next line a talk turn with:

- the addressee: by default, the conversation's `lead_speaker` (section 3); the player may pick the other speaker
  instead;
- `joining`: the conversation's id, sent with the turn, and part of the held reply's context (`hold_reply`), so a
  reply held for a joining turn is taken only by that turn (`take_held_reply`). The addressee's dialogue plan is
  given the conversation's `about` among the topics it is asked about (`build_plan` reveals only facts in those), and
  is told what was being said, **as
  far as they know it**, in two parts kept apart:
  - **their own:** everything they may say in their own right: their dialogue plan as today (their facts by `shares`
    and trust, their goals, their quests and wares), and their own side of this conversation from section 3's row
    for its kind (a `pair` companion's own side of the split deed, their own tellable memory of the deed in
    `the_hero`, the weather and trade in `small_talk`; for the lead, the topic and its `must_say`);
  - **heard here:** what the lead said in the thread that isn't their own, given as the lead's, so they can react to
    it, repeat it as hearsay, point to the lead, or say they don't know more. For `hook` and `news`, the fact stays
    the lead's: hearing it never makes it the other speaker's to tell as their own, and never adds to their
    knowledge.

  **What "heard here" is, when the lines are or aren't written.** The player may join as soon as the gist shows,
  before the lines exist. So "heard here" always starts from the committed plan: the gist and the lead's `must_say`,
  attributed to the lead. If validated lines are stored for the conversation when the joining turn runs, they are
  added, attributed to their speakers, as context for how the talk went. They are never knowledge: what either speaker
  may say stays their own lists and the committed plan, and lines that arrive after the turn has run change nothing
  it said or knew.

  The plan decides what they reveal and offer exactly as it does today, so a quest offered here is offered by
  `offers.py`'s rules, by the person whose quest it is;
- **the second speaker:** the conversation's other speaker may add one line, chosen by code before the call. The line
  writer returns it in a hidden line of its own, `ALSO:`, after `REMEMBERS:` and before `REPLIES:` (which stays last).
  `lore_links` attaches it to that person, gives it their tint and voice, and keeps it out of the addressee's spoken
  spans. The second line is checked against the same two parts for that speaker: **their own** (their `may_say` of
  section 3 and their own plan's permissions) and, **attributed**, what was **heard here**. It may share only what
  they share freely, and never offers. A line that fails the check is dropped, and the answer stands without it;
- **a companion's added line is the turn's one member speaker** (party.md, 8). The line is written in the resolution,
  before `party_deeds` chooses that turn's reaction, interjection or banter, so the order goes the line's way:
  `ConversationJoined` (committed by the dialogue step when the answer is settled) records `also_by`, the speaker whose
  `ALSO:` line passed, or none. `party_deeds` reads it among the turn's changes and, when `also_by` is a companion,
  speaks no reaction, interjection or banter that turn; it still clears last turn's reaction (the empty
  `PartyReacted()` it commits today), and the companions' judgements of a deed still move their regard
  (`RegardChanged`) as today, unspoken. When the second speaker is a companion, this is party.md's
  `MEMBER:` field, built with this rule;
- the pointer is re-read: a quest that has gone is not offered, and the line isn't told of it;
- `ConversationJoined` closes the thread. The talk carries on as any talk does; the others drift back to their day.

**One interjection, not a group conversation.** Joining is one talk turn, answered by the addressee with at most one
added line from the other speaker, and then ordinary one-to-one talk with the addressee. The player can't keep
addressing both, and the two don't go on answering each other across turns. The interface says *Join in* and then
shows ordinary talk; nothing in it implies an ongoing group. A group conversation, on the same planning and the same
per-speaker lists, is later work (section 13).

**Joining is checked when the turn runs, not when the button was shown.** It is refused, with the reason, unless:
the conversation is still in `open`; the hero is still at its place; both speakers are still there, awake and
eligible (section 3: not hidden, held or a foe); and the hero isn't in a fight. A *Join in* sent from a stale screen
(the thread lapsed, the hero moved, a speaker left) is refused that way, and the strip refreshes.

## 7. Banter and the two settings

**Two settings, each its own** (Q-439, Q-440):

- **"Companion talk"** (`banter`, today's setting) governs banter: whether and how often, with its occasions (a full
  rest, a journey's end) and its choice of pair (`voice.banter`) unchanged;
- **"Talk around you"** (`ambient_talk`, new) governs every other conversation;
- either may be on with the other off. The strip shows while either is on.

**Banter never competes with ambient talk.** The ambient step makes no ambient conversation on banter's occasions
(section 3), and
banter isn't held back by the ambient caps: it doesn't count toward the hour, and when a place already has three open
threads, banter's thread closes the one that began earliest (by its `minute`, then id). The conversation step turns
committed banter into a thread under "Companion talk" alone, whatever "Talk around you" says, and wherever banter
happens: a place's `talk` governs ambient conversations only, and banter is the party's, as today.

**Banter moves from the scene to this channel** (Q-439, decided). Banter's choice is unchanged (`party_deeds` still
commits banter's `PartyReacted` with its `with_id`), but instead of the narrator being told `member_banter`, the
conversation step, which runs after `party_deeds`, reads that committed banter and makes it a conversation of kind
`pair` with the two companions, with section 3's `pair` row (their regard and their own sides of the split deed). So
`ConversationHeard` has one maker, the conversation step. The scene tells the rest or the arrival, and the
companions' quarrel is a thread. This is what Q-170 first decided ("its own call, optional and off the critical
path"); the build put it in the narration only to add no call. Away from rests and journeys, the ambient step makes
`pair` topics too, as section 3 says.

Reactions and interjections stay in the scene either way: they are a companion speaking **to the hero about the
hero's deed**, part of the turn's story. A romance scene stays a scene (party.md, 10).

## 8. What is stored, owners and changes

**A new section, `ambient_talk`, in `simulation_state`** (a new document version; keys named once in
`foundation/state/sections.py` and `access.py`; kept in the document's key order). JSONB orders an object's keys
shorter first, then bytewise, so `talk:9:…` comes before `talk:10:…` only by chance: **no rule reads age from key
order**. What is kept in order is a list, and what is dropped as oldest is chosen by its `minute`, then its id:

- `open`: `{conversation id: {place, minute, speakers, lead_speaker, kind, about, must_say, may_say, learns, gist,
  pointer, lead}}`, the open threads, at most 3 per place, the oldest being the earliest `minute`. Its fields that
  later readers need:
  - `about`: the topic's **stable reference**, by kind: the fact's id (`hook`), the rumour's id (`news`), the quest's
    id (`quest`), the goal's id or the need (`worry`), the memory's id (`the_hero`; `reputation:<settlement>` for what is said of the hero), the pair's key and the deed's kind
    (`pair`), the subject picked (`small_talk`);
  - `pointer`: the quest's id when the conversation points at work (`quest`; a `worry` a quest answers), else none;
  - `lead`: the `LeadNoted`'s lead id when a hook's lead was noted, else none, so the journal tells "you learned
    this" from "this may become work";
- `heard`: a **list**, oldest first, of `{id, place, minute, speakers, lead_speaker, kind, about, learns, gist,
  pointer, lead}`, the record without the lists (which only the writer and joining need, while it is open), the last
  **300** conversations that gave the hero something (a fact, a rumour, a lead, a pointer), appended when it is heard,
  the first dropped (`HEARD_KEPT`, an engine constant). What the hero learned is never in this record alone: the fact, the
  rumour, the lead and the quest stay with their own owners for the campaign, so dropping an old record loses only
  its place in the journal's *Overheard*;
- `recent`: a list, oldest first, of the last **20** closed conversations that gave the hero nothing, in the same
  form, appended when it closes, the first dropped;
- `said`: `{place: {topic key: minute}}`, what was spoken of where, for 7 days;
- `passed`: `{place: {kind: count}}`, for the bounded-starvation rule;
- `last`: `{place: minute}`, when the last ambient conversation began there (banter's don't count).

**Where a conversation is kept** (Q-433):

| Part | Kept by | For how long |
|---|---|---|
| the plan, while it is open | `open` (`ConversationHeard`) | until it closes (`ConversationJoined`, `ConversationClosed`) |
| its record, when it gave the hero something | `heard`, written by `ConversationHeard` | the last 300; what it gave, with its owners, for the campaign |
| its record, when it gave nothing | `recent`, written by its closing change | the last 20 |
| its lines | `omnix_rpg_talk_lines`, a table of their own, one row per conversation (below) | while the document lists the conversation (`open`, `heard` or `recent`): pruned by the document, not by age (below), so every conversation the journal lists keeps its lines; where its lines never came, the record's gist stands in, and states the `must_say` |
| whether the player has read it | the browser (section 5) | the last 200 |

The journal's *Overheard* is a projection: it reads `heard` and `recent` from the document and joins the lines by
id. It re-reads what a record refers to from its owner, never from the record: a `pointer` through `plan.offerable`
and the quest's log row (the ⚑ shown only while the quest is still offerable by its owner and not yet offered to the
hero, section 4), a `lead` through the direction section (the lead
pending, made a story, or lapsed), the fact or rumour of `about` through the hero's knowledge. The game's own journal (`player_journal`, rebuilt each turn and capped at 200 entries) isn't used to keep them.
Nothing else in the document keeps a conversation, and every list is bounded.

**Shown only in the valid timeline.** A conversation is displayable only if its id is in the current document's
`open`, `heard` or `recent`. Lines are only ever joined to such a record, never listed from the lines' store by
themselves. This holds on `main`'s rewind (rewind.md): a rewind writes a new revision whose document is an earlier
revision's, so an undone turn's records leave the document with it, while the lines' store goes on (its rows stay,
unjoined, until pruned); and revisions only grow, so `talk:<revision>:<place>` never names two conversations, in
one timeline or across a rewind.

If the owner wants every overheard conversation readable for the whole campaign, the record would move to a store
of its own outside the document (a table by campaign and conversation id, written with the turn); Q-433 asks.

**The lines** are not in the document. They are written by a **job type of their own, `rpg.talk_lines`**, after
the turn commits, and kept outside the document as a deferred narration is: no change, no revision.
(Since 2026-12-19 their writer, prompt version 4, is told how each speaker speaks and what goes on between them, as
small talk's is: Q-675, [npc-chatter.md](npc-chatter.md), section 15, step 6. The check is the same.)

- **Registered** as a `JobHandlerSpec` in the RPG's `feature.py` with `max_attempts=2` (the job row takes it from the
  spec); the test that lists the RPG's job types (`test_rpg_turn_foreground_job.py`) gains it.
- **Enqueued** from the turn's after-commit hook (`rpg_turn_service.py`, beside the game master's `after_commit`),
  once per conversation the turn made: the hook first **creates the conversation's row** (`calls_spent` 0, not
  closed; a row that exists is left alone), then calls `create_job_once` and writes the returned job's id into the
  row's `job_id` (a reader never rebuilds the id, which hashes the enqueuing user). A failure of either is logged and never
  fails the turn; a row whose job was never made reads `gist` (below).
- **Its idempotency key names the campaign:** `rpg.talk_lines:<campaign id>:<conversation id>`, as every RPG job's
  key names its session (`narration_job.py`, `game_master_job.py`). The job store's identity hashes the workspace,
  user, module, type and key, not the campaign, and `talk:<revision>:<place>` repeats across a player's campaigns, so
  the conversation id alone would hand a second campaign the first one's finished job.
- **Its priority is 3, below game-master jobs queued about the same time** (direction 5, story 6, wayside and
  area-here 7, area-ahead and people 8, area-start 9; scene lore 10): lines are presentation, and those jobs feed play
  (EV-10's gate failed when area fills waited behind other work). A waiting job gains a point a minute
  (`job_repository.py`, the ageing in `config/runtime.py`), so a talk job passes a fresh direction job after about 3
  minutes and a fresh area fill after about 6, and is never starved.
- **Not an `rpg.narration` kind:** that type's attempts are 3 (`MAX_ATTEMPTS`), its handler drops a finished
  narration as stale after generation for every kind (`_generate_turn_narration_artifact`) and before it for the
  `ambient_conversation` kind, and that kind is the old engine's (Q-443). A conversation's lines are wanted whenever
  they come, since the journal shows them late (section 5).

**Their store, `omnix_rpg_talk_lines`**, a forward migration in the RPG's own folder (`src/app/apps/rpg/migrations`;
versions are unique across every folder, so the next free number, `0227` as of this draft), with its persistence
tests. It is shaped as `0181_rpg_turn_narrations.sql` is: `workspace_id` referencing `omnix_workspaces` and
`campaign_id` referencing `omnix_rpg_campaigns`, both `ON DELETE CASCADE` (deleting a campaign deletes its lines), and
the `tenant_isolation` row-level security policy. One row per conversation, keyed by workspace, campaign and
conversation id, with `calls_spent`, `closed`, `job_id`, the lines, and the conversation's `revision` and `minute`. Not
`omnix_rpg_turn_narrations`: its write is `ON CONFLICT DO UPDATE`, it keeps only 64 rows per kind, and nothing in it
can count spent calls, so it can't give either guarantee below. The table gives both, atomically and durably, whatever
retries, crashes or duplicate workers do (the job's handler runs outside any transaction of the framework's, so a
claim it commits is durable before the call):

- **at most two model calls in all.** Before each call, the job **claims** it: one statement,
  `UPDATE … SET calls_spent = calls_spent + 1 WHERE <its key> AND calls_spent < 2 AND NOT closed RETURNING`, committed.
  A claim never inserts: **no row, no call**, so a row that was pruned or closed can never restart the count. A call
  is made only when the claim returned a row. A worker that dies after a call has already spent it, and a worker
  whose lease expired while it was still waiting on the model (the framework releases the lease and starts the next
  attempt; the old worker finds out only when it publishes) still holds no third claim, so no retry, attempt,
  duplicate or stale worker can ever make a third. Within one attempt, a reply that fails the check is asked again
  with the reason, as the second claim; the framework's second attempt (`max_attempts` 2) only finds what claims are
  left;
- **the first stored lines win.** Lines are stored by one statement that sets them only where the row has none and
  isn't closed; a later result, a retry or a second worker stores nothing;
- **only for a live conversation.** Before **each** claim, the job reads the campaign's current document
  (`work.rpg.get_campaign(…, read_only=True)`, reading only `simulation_state.ambient_talk`; not
  `load_session_from_postgres`, which merges narrations and may upgrade the document) and goes on only while the
  conversation is in `open`, `heard` or `recent`. One rewound or dropped between the two claims makes no second call;
- **closed when done:** a job that ends without lines (the conversation no longer live, both replies failing, the
  model unavailable) marks the row `closed`; the handler does it in a `finally` on its last attempt, so an error
  closes the row too;
- **`pending` only while its job can still write.** A job whose last attempt dies by lease expiry is failed by the
  framework (`release_expired_leases`) without running any handler code, so nothing closes its row. The state is
  therefore read with the job: a row is `written` when it has lines; `pending` only while it isn't closed **and** its
  `job_id` is among the workspace's live jobs; `gist` otherwise: closed, a job finished or failed, no `job_id` (never
  made), or no row at all. The live jobs are read in one call, a new `PostgresJobRepository.live_job_ids(context,
  ids)` returning those of the given ids that are queued, waiting, retrying, leased, running or cancel-requested in
  this workspace (the existing `ended_job_ids` is unscoped, and would read a job never made as pending); the session
  read, the lines-by-ids route and the journal use it. So a job that died, failed, or was never made leaves no thread waiting, and the rail
  stops re-reading;
- **bounded, by the document, not by age:** after it stores or closes, the job reads the live job ids
  (`live_job_ids`) and, in the same transaction, prunes in one statement on its own table (no RPG SQL joins the jobs
  table) the campaign's rows that are done (closed, written, or whose `job_id` isn't live), whose `revision` is at or below the
  revision it read, and whose id is in none of `open`, `heard` or `recent` of the document it read. A row whose job can
  still claim is never pruned (and since a claim never inserts, a pruned row could not be revived anyway); rows from
  a later revision than the one read are left for a later job. Pruning by `minute` would be wrong twice: conversations that gave nothing outnumber those that gave something,
  and would push `heard`'s older entries out; and a rewind moves the clock back, so an undone timeline's rows would
  outrank the live one's. The rows kept are then at most the document's records: 300 + 20 + the open threads (3 a
  place), and the rows of jobs still running.

So: the job is enqueued once per conversation (its idempotency key; a repeat returns the same job), is never dropped
as stale, and after its two claims are spent the thread keeps its gist. A conversation from an undone turn is never
shown (above), and its job makes no call.

**A save point restored after a rewind** can bring back a conversation whose job ended as not live, or whose row was
pruned; the idempotent job doesn't run again, so that thread keeps its gist for good. **Export and import:** a
campaign's transfer (`session/persistence/campaign_transfer.py`) carries the **written** rows of the conversations its
document lists, as a list of their own, `transfer["talk_lines"]`, beside `narrative_responses` and `proposals` (not
with the narrations, which travel merged into the document), and the import writes them in its one transaction,
marked `closed`: an imported row has no claims and never reads `pending` with no job behind it. A conversation whose
lines didn't travel shows its gist.

**The writer** is given: each speaker's public profile (`for_the_model`: description, manner, values, unhidden
goals; never a secret, a leaning or a hidden goal), **each speaker's `must_say` and `may_say`** (section 3), the
topic, the order (the lead first on it), the gist, the place and the hour, and the world's era and voice. It writes
2 to 6 lines, at least one per speaker, each marked with its speaker by the output's form (a speaker id per line), not
by quotes in prose.

**The check** (Q-441), over the reply as a whole and per line, in order:

- **everyone speaks:** at least one line from each speaker; the lead speaker speaks first on the topic;
- **the `must_say` is said, whole:** the lead's lines state it. Claims are found by subject, as the talk line and
  the narration find them (Q-14), and then matched as **whole propositions**: who did what, to whom, how many, when,
  and why must agree with the item as committed. "The reeve's man doubled the bridge toll" is stated; "the reeve's
  man doubled the toll because he steals the difference" states it and adds a motive, and the added claim is checked
  as the next point;
- each line's speaker is one of the conversation's;
- every claim a line makes, including a cause, a motive, a number, a time or an actor added to a listed one, is on
  **its speaker's** `must_say` or `may_say`, or was said earlier in the thread by the one whose it is and is
  attributed to them; a claim on no list fails the reply; nothing is stated before the lead has said it;
- no secret (`names_a_secret_here`), no price, promise, offer or threat;
- the hero is never quoted; if present, they may be looked at or mentioned, never given words.

A failing reply is asked again **once**, with the reason (the RPG's rule: no canned line while the model is up). The
budget is two calls a conversation. If the second fails too, or the model is unavailable, the thread shows its gist
alone. What the hero learned was committed with the turn either way, and the thread shows it either way: in the
lead's lines, or in the gist.

**Owners:**

- **`rules/ambient_talk.py`**, a pure rule with a node in `scripts/rpg_system_map_data.py`: earshot, when a
  conversation starts, who, the kind and its fairness, each speaker's `must_say` and `may_say`, what the hero learns, the gist, closing
  threads.
- **`CONSEQUENCE_OWNERS`: the conversation step, last in `turn_consequences`**, after `broker_outcomes` (and after
  the news plan's deed step, built, so a deed done this turn can already be talked of). It runs after
  `party_deeds`, so it sees committed banter (section 7). It makes nothing in a world-tick turn.
- **The dialogue step** gains `joining` (in the held reply's context), the conversation's `about` in the plan's
  topics, the hearsay the other speaker is given, and the `ALSO:` line (`session/turn/dialogue.py`, `lore_links`).
- **`party_deeds`** reads `ConversationJoined.also_by` and, for a companion, speaks no reaction, interjection or
  banter that turn (section 6).
- **Made public:** `voice.occasion`, `plan.offerable`, `plan.common_knowledge` (today `_occasion`, `_offerable`,
  `_common_knowledge`), each unchanged; their callers move with them.
- **The job `rpg.talk_lines`**, a new job type beside `rpg.narration` (`session/jobs/`): the conversation's prompt
  and per-speaker check, its claims, `max_attempts` 2, no stale drop; the prompt is versioned like the narrator's.
- **Persistence:** `omnix_rpg_talk_lines`, its migration and its repository (claim a call, store lines if absent,
  make the row at 0 and record its `job_id`, read by ids with each one's state from the row and `live_job_ids` (a
  new job-repository read), close, prune by the document), the
  lines-by-ids route, and the transfer's rows,
  with their nodes in the system map.
- **The web:** `RpgAroundYou.tsx` in the rail, with its read marker; `useRpgAddressee.ts` sends `joining`; the
  journal's *Overheard*.
- **People's memory** marks a `won_a_fight` it notes from an assault (`assault: true`, section 3): a field on new rows
  only, read as absent on older ones, so no stored memory is reshaped.
- **What stays with its owner:** facts and word (`KnowledgeShared`, `WordHeard`, `FactLearned`), leads
  (`note_lead`), offers (`offers.py`), banter's choice (`voice.banter`), memories (people's memory: overhearing makes
  no memory in this version), crime's witnesses.

**Changes**, each with its one maker, listed in `CHANGE_WRITES` (`src/tests/unit/rpg/test_mechanic_owners.py`):

| Change | Made by | Writes |
|---|---|---|
| `ConversationHeard` | the conversation step (ambient conversations, and banter's under Q-439) | `open`, `said`, `passed`, `last`; `heard` when it gave the hero something. Banter's writes `open` and `said` only, never `last` or `passed` (it is outside the hour's cap and the starvation count) |
| `ConversationJoined` | the dialogue step, when the joining answer is settled; carries `also_by` | closes the thread: out of `open`, into `recent` when it gave nothing |
| `ConversationClosed` | the conversation step (left, lapsed, pushed out by banter) | the same |

The rest are today's changes (`KnowledgeShared`, `RumourHeard`, `FactLearned`, `LeadNoted`).

**Settings:** `ambient_talk`, "Talk around you" (off, fewer, normal, more), in the play settings beside "Companion
talk": registry default off, normal for a new game through `preset(new_game=True)`, as weather (section 10).

**Seeds**, each `rng_for(campaign seed, minute, purpose, stable_sub_index(place))`, the minute being the turn's end:

| Purpose | Decides |
|---|---|
| `talk:<place>` | whether a conversation starts (the setting's chance) |
| `talk:<place>:lead` | the lead speaker of `small_talk`, among the eligible after the local-first rule; the local who leads `news` |
| `talk:<place>:second` | the other speaker, where it isn't fixed (every kind but `pair`), after the local-first rule |

Ties within a kind's topics are by recency and id, never by a roll. A replay of the same turn reads the same seeds and
makes the same conversation.

## 9. Pacing and cost

- One model call per conversation, and at most one retry, off the turn's path: a turn never waits for either.
- At most one ambient conversation per place per in-game hour, three open; none while the hero sleeps or fights;
  none out of earshot. A busy evening at an inn makes a handful; a day of travel makes none, but banter.
- The writer can be the cheap model the gates use; that is a tuning choice, not a decision.

## 10. Settings

**"Talk around you"** (Q-440), off, fewer, normal or more: normal for a new campaign; **off for a campaign already
under way**, so it doesn't start learning facts and noting leads from talk the player never asked for; the player
turns it on. This follows weather's pattern exactly (`rules/settings.py`): the setting's registry default is `off`,
and only a campaign begun in the New Game wizard takes `normal`, through `preset(new_game=True)`. An older campaign
reads the default, so the upgrade writes no setting.
Off makes no ambient conversations; the hero still learns everything by talking to people, as today. "Companion talk" stays banter's own (section 7).

## 11. Authoring and the World Forge

Nothing new is required: conversations read what worlds already have (people's profiles, knowledge with `shares` and
hooks, rumours, goals, quests). A world may set a place's **earshot**, `talk: room | party | none`, where the default
by kind is wrong: a great hall where only a corner is heard (`party`), a small shrine where no one talks (`none`), an
open-air camp of a town's own (`room`). The editor's place page gains the field.

## 12. Owner decisions and questions (Q-432 to Q-443)

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-432 | **Code plans, the model phrases.** A conversation's speakers, topic, each speaker's `must_say` and `may_say`, what the hero learns and a gist stating the `must_say` decided by a pure rule and committed in the turn; lines written after it, off the turn's path, checked, and kept outside the document like a deferred narration? | **Decided (owner, 2026-12-17), as recommended:** yes. | step 1 (must settle) |
| Q-433 | **Its own channel.** *(Revised.)* An *Around you* strip in the player rail, collapsed, with an unread dot from a read marker the browser keeps, never the campaign (new until opened, unread again when lines arrive after); the narrator never told of conversations; closed threads readable in the journal, from bounded records in the document (the last 300 that gave the hero something, the last 20 others; what was learned stays with its owners for the campaign) with their lines from a store of their own (kept while the document lists the conversation, so every one the journal lists keeps its lines; where they never came, the gist), shown only while their record is in the current document? (Alternatives: a panel in the bar beside the Journal; bubbles over people on the local map, later. If every overheard conversation must stay readable for the whole campaign: a store of its own outside the document.) | **Decided (owner, 2026-12-17), as recommended:** yes, the rail strip, and bounded records. | step 1 for the records, step 3 for the strip (must settle) |
| Q-434 | **Earshot and who talks.** *(Revised.)* Earshot by a place's `talk`: `room` (a building, a camp) everyone there, `party` (a town's open ground, other sites) only companions among themselves, `none` by an author; two people awake within it, companions included (three later), the hero never one of them; no topic about another person present who isn't one of them, the hero (for `the_hero`) the one exception; never the hero's addressee that turn, someone hidden or held, or a foe; a child only in small talk, once family makes children; none in a world-tick turn while the player is away? | **Decided (owner, 2026-12-17), as recommended:** yes. | step 1 (must settle) |
| Q-435 | **What about.** *(Revised.)* A closed list of kinds (hook, news, quest, worry, the hero, pair, small talk) in that order of preference, each from committed state; a kind passed over three times at a place goes first, counting only chances when it had a topic; a topic not repeated at a place within 7 days; only tellable memories (a fight won, never an assault; a quest done; a gift)? | **Decided (owner, 2026-12-17), as recommended:** yes. | step 1 |
| Q-436 | **Hearing in the turn.** What a conversation gives the hero is heard when it is committed, the hero being within earshot and awake; reading a thread is free and changes nothing? (Alternative: a *listen* turn that takes a few minutes.) | **Decided (owner, 2026-12-17), as recommended:** yes, heard in the turn. | step 1 (must settle) |
| Q-437 | **What overhearing can give, and what each speaker may say.** *(Revised.)* A rumour of the place, a fact shared freely, a hook that notes a lead under today's limits, a pointer (⚑) to someone with work, re-read when shown; never a secret, a fact waiting on trust, or a quest offer; a hook's ⚑ only when a lead was noted; **overhearing a quest tells its title and objective, never its hook text, reward, terms or an offer, and a quest whose title or objective names an amount isn't talked of**; every conversation has a `lead_speaker` chosen by code, who opens the topic and says its `must_say`, which the lines must state and the gist always states, each item marked `learn` (the hero gains it: hook, news) or `topic` (it grounds the talk, and creates no knowledge); the other speaker says only their own `may_say`, by a row for each kind, and reacts to or repeats (as hearsay) what the lead said; both speak; the people in a conversation learn nothing from each other? | **Decided (owner, 2026-12-17), as recommended:** yes; and yes to the quest's title and objective (enough to be worth asking about, nothing of its terms). | step 1 (must settle) |
| Q-438 | **Joining in.** *(Revised.)* A talk turn to the conversation's lead speaker (or the other speaker if the player picks them), the plan deciding as today; whoever is addressed, and the other speaker's one added line through a separate output field, keep **their own** knowledge (their plan, and their own side of this conversation's kind) and add what the lead said only as attributed hearsay, never as their own; joining checked when the turn runs (the thread open, the hero there, both speakers there and eligible); a companion's added line, once it passes its check, is the turn's one member speaker, so that turn speaks no reaction, interjection or banter (regard still moving unspoken)? | **Decided (owner, 2026-12-17), as recommended:** yes. | step 4 |
| Q-439 | **Banter on the channel.** *(Revised.)* Camp and journey's-end banter becomes a thread instead of a part of the narration, its occasions and choice unchanged, under its own setting, never held back by the ambient caps, as Q-170 first had it; reactions, interjections and romance scenes stay in the scene? | **Decided (owner, 2026-12-17), as recommended:** yes, banter moves to the channel (Q-170's first answer, settled by the owner, not reopened in code). | step 5 |
| Q-440 | **How often.** *(Revised.)* One ambient conversation per place per in-game hour, three open, none asleep, fighting or on banter's occasions; a setting, "Talk around you" (off, fewer 25%, normal 50%, more 75%; normal for a new game, off for a campaign already under way, as weather), apart from "Companion talk"? | **Decided (owner, 2026-12-17): yes, as this plan states it**, its numbers first values for the playthrough suite to tune. | step 1 |
| Q-441 | **Without the model.** *(Revised.)* One call and at most one retry with the reason (a budget of two, enforced durably: each call claimed and committed before it is made, so no crash, retry or duplicate worker makes a third); after that, or with the model unavailable, the thread shows its gist (written by code) alone, and what it gave the hero is still heard? | **Decided (owner, 2026-12-17), as recommended:** yes, with the durable enforcement of section 8. | step 2 |
| Q-442 | **Voice.** A thread read aloud in its speakers' designed voices (designed-voices.md) on the player's request (a play button), never on its own, never during a live call? | **Decided (owner, 2026-12-17): yes, in this version** (the reviews had recommended deferring it). | step 6 |
| Q-443 | **The old conversation engine.** `world/social/conversation_engine.py` and the ambient path it feeds, reached only from the creator's simulation preview: left as they are, never extended? | **Decided (owner, 2026-12-17), as recommended:** yes. Deleting them belongs to a cleanup of the creator's previews, with the old rumour classes (Q-426). | |

**To tune through the playthrough suite, not decide:** the chances, the hour's cap, the open threads' number, the
starvation count, the 7 days, the 3 hours a thread stays open, the 20 closed threads kept in view, the lines' length.

## 13. Out of scope, and later

**Out of scope in this version:**

- Eavesdropping: sneaking up on a private talk, plotting foes, secrets said in confidence. Built since by
  stealth-and-intrigue.md (section 12); it is the one way overhearing gives a secret, under its own rules.
- Distances and acoustics within a place: earshot is the place's `talk`.
- Conversations away from the hero: people talking where the hero isn't makes nothing the hero could ever know.
- Conversations that change the world: no one learns from another, agrees to anything, sells anything or falls out
  in a thread. Knowledge moves only to the hero; regard moves only at deeds (party.md, 8).
- Conversations of three: a third person who is the topic's subject joining in, with their own lists, the lead still
  first. Later; in this version, a topic about someone present who isn't speaking isn't chosen.
- Group meetings, negotiations, agreements between the world's people.
- A group conversation with the hero: addressing either speaker turn after turn while both answer each other. Later,
  as a dialogue session of its own on the same planning and per-speaker lists; in this version, joining is one
  interjection (section 6).
- Talking out loud to a group in a live call. The live call stays one to one.
- Memories of being overheard, or of the hero joining in beyond what talk records today.
- Word passed person to person (news-and-reputation.md, 18): a conversation voices word that has reached its
  settlement; it never carries word anywhere.

**Later, on the same rule** (each expresses committed state and never changes it; the model's past lines are never
authority):

- **Conversations that follow the world:** the merchants complain of the toll; days later, of the toll-taker gone
  missing; after the council changes hands, of the new arrangement. Each from a world event or a fact that changed,
  never from what an earlier thread said.
- **Companions' lives in their talk:** friendship and rivalry, jealousy and romance stages, the hero's decisions they
  disagreed on, their goals, and what they lived through together (members' `deed` memories), each read from
  party state as `pair` reads regard today.
- **More openings:** a shortage of supplies, a dispute, an unusual visitor, a merchant wanting an escort, someone who
  knows something of the hero's current quest: each a topic kind reading a rule that already owns it (economy,
  politics, encounters, quests), and turned into work only by that rule's own offers and leads.

## 14. The upgrade

A new document version. The upgrade adds an empty `ambient_talk` section; no conversation is made for the past, no
fact is learned, no setting is written, nothing else changes. "Talk around you" reads its registry default, off
(section 10), so an upgraded campaign plays as before until the player turns it on.

## 15. Gates

**Unit tests (`rules/ambient_talk.py`):**

- **earshot:** a building and a camp `room`, a town's open ground and other sites `party`, an author's `talk`
  overriding; at a `party` place only companions talk; at `none` no one; a back room as its own place not heard from
  the common room; the kind read through `land_of`, an `interior`, `venue` or `room` kind a building, a place with no
  kind `party`.
- **when:** a conversation only with the hero not fighting and not on banter's occasions (a rest among them); none
  in a world-tick turn; the hour's cap by game minutes, not turns; three open at most; the setting's
  chances and off; the roll seeded by place and minute; at most one conversation a turn.
- **who:** two speakers from whereabouts at the turn's end, none asleep; companions with locals; the addressee, the
  hidden, the held and foes never; the hero never; a topic about another person present who wouldn't speak never
  chosen, and a `the_hero` topic chosen with the hero present. (A child only in `small_talk`, and no topic about a
  child: `test_a_child_speaks_only_in_small_talk_and_no_topic_is_about_one`.)
- **the lead speaker:** the holder for `hook`, `quest`, `worry` and `the_hero`; for `news`, a local by
  `talk:<place>:lead`, and no `news` topic with no local there; for `pair`, the companion
  with the larger kept bond move at the split deed by absolute size (−5 before +3), a tie by id, one kept its owner,
  neither kept the first by id; for `small_talk`, a local before a companion, then `talk:<place>:lead`; the other
  speaker by `talk:<place>:second`; both stable on replay.
- **what about:** each kind from its state; the order; the bounded-starvation rule (a kind passed over three times
  going first, its count reset, the others with a topic counted up, a kind with no topic neither counted nor reset);
  a topic repeated within 7 days chosen after a fresh one;
  `when_trusted`, `for_price` and `never` facts, freely shared facts weighed by willingness, and secrets never chosen;
  only tellable memories, never a confidence or a crime's; a `won_a_fight` from an assault (the fight `charged` with no
  `law`, won turns after it began) marked `assault` by people's memory for every owner, companions included, and
  never told; one from a fight the other side started, or from resisting the watch, told; a quest topic carrying a
  pointer and no offer; a quest already offered to the hero (`offered_by` set) never a topic; a quest whose title or
  objective names a coin amount never a topic; a hauling quest talked of by its title and objective, its pay and
  surety never said; a hook a topic whether or not `note_lead` would note its lead.
- **each speaker's lists:** for each of the seven kinds, the lead's `must_say` and `may_say` and the other speaker's
  as its row says; the lead alone given the topic's fact; the other given it only as the lead said it; common
  knowledge for both; a `worry` giving no cause or place the world doesn't hold; a `pair` giving each companion their
  own side from their own kept bond move at the deed, no side once it is no longer kept, never the other's or a
  leaning; `small_talk`'s `must_say` one statement from committed state for the subject picked (the environment's
  weather or season, the place's role, the clock's part of the day), and a forecast only from a local; a `worry`'s
  pointer only by a quest whose `lead_topic` is the goal's topic key, none for a need, none with no recorded link.
- **`must_say`'s purposes:** `learn` for `hook` and `news`, and only those make hearing changes; `topic` for `quest`,
  `worry`, `the_hero`, `pair` and `small_talk`, making none; every conversation with a `must_say`.
- **the gist:** for each kind, the sentence of section 3's table from its named fields, attributed to the lead,
  stating the `must_say` (a fact's text, a rumour's telling, a quest's title and objective and never its hook text, a
  goal's or need's text, a memory's kind, subject and day, a deed's kind only); who and what about for `small_talk` and a `pair` with no split.
- **hearing:** a news topic heard (`RumourHeard`, `source: "overheard"`) and its facts known; a hook topic shared
  always, its lead noted and its ⚑ shown, and with `note_lead` refusing (a lead already noted this turn, one
  pending, the daily cap, a companion's own hook) the fact known and no ⚑; nothing learned from the other kinds; no person's knowledge,
  memory or regard changed; the journal's *Overheard*.
- **pointers:** re-read when shown and when joined; gone when the quest is offered (its row's `offered_by` set,
  `status` unchanged), taken or gone.
- **records:** the id holds the revision and is unique; threads closed on leaving, joining, lapsing and being pushed
  out by banter (the earliest `minute` first); a conversation that gave the hero something appended to `heard` when
  it is heard, the 301st dropping the first while what it gave stays with its owners; one that gave nothing appended
  to `recent` when it closes, the 21st dropping the first; the order kept across a save and load with ids
  `talk:9:…` and `talk:10:…` (JSONB key order never read as age); `said`, `passed` and `last` pruned.
- **the valid timeline:** a conversation shown only while its id is in the current document; after a rewind, the
  undone turn's record gone with its document and its lines, still in the lines' store, never joined; ids from
  revisions on either side of a rewind never equal; a job for a rewound conversation making no call.
- **join in:** the lead by default; the other speaker given **their own** knowledge (a `pair` companion's own side,
  their own `the_hero` memory, small talk, their plan) and the lead's words only as **heard here**, a `hook`'s or
  `news`'s fact never theirs to tell as their own; an offer only through `offers.py`, by its owner; the second
  speaker's line in `ALSO:`, after `REMEMBERS:` and before `REPLIES:`, attached by `lore_links`, out of the
  addressee's spans, checked against the same two parts, dropped when it fails; `joining` in the held reply's
  context, a held reply without it not taken by a joining turn; the conversation's `about` among the plan's topics;
  "heard here" from the gist and the lead's `must_say` when no lines are stored, with the validated lines added when
  they are, and lines stored after the turn changing nothing it said; never more than one added line;
  `ConversationJoined.also_by` naming a companion whose line passed, and `party_deeds` then making no spoken
  reaction, interjection or banter that turn while the companions' regard still moves; with no `ALSO:` line, or a
  local's, `party_deeds` as today; refused when the thread is no longer open, the hero has left its place, a speaker
  has gone or is no longer eligible, or the hero is fighting.
- **the record:** `about`, `pointer` and `lead` kept from `open` into `heard` and `recent`; the journal re-reading the
  quest, the lead and the fact from their owners by them; a hook whose lead was noted told apart from one whose wasn't.
- **lines:** the check refusing a reply in which a speaker never speaks, the lead isn't first on the topic, or the
  `must_say` is never stated; a line by a non-speaker, a fact off its speaker's lists, a fact stated by the other
  before the lead said it, an unattributed repeat, a secret, a price, a promise, an offer, the hero quoted; one
  retry with the reason and no third call, a failed call counting toward the two; the gist alone after it or with
  the model unavailable; the job (`rpg.talk_lines`, `max_attempts` 2) enqueued once per id, never routed through the
  narration handler; a job finishing several ticks after its turn still storing its lines (no stale drop).
- **whole claims (fixed replies, no model):** the `must_say` stated exactly passing; stated with an added motive
  ("because he steals the difference"), an added or changed number ("tripled"), a changed actor ("the reeve"), a
  changed time ("since spring") or a changed cause each failing on the added or changed claim; the other speaker
  repeating it with an addition failing; a paraphrase that keeps every part of the proposition passing.
- **the lines' store (PostgreSQL, the scratch database):** the migration forward-only, its foreign keys cascading
  on a campaign's deletion and its `tenant_isolation` policy holding; the row made at 0 by the after-commit hook; a
  claim raising `calls_spent` to 1 and 2 and refusing a third, refusing on a closed row, and with no row claiming
  nothing and inserting nothing; lines stored once, a second store leaving the first, none stored on a closed row;
  reads by ids with `written`, `pending` (not closed, its job unfinished) and `gist` (closed, its job finished or
  failed by lease expiry, its job never made, no row); the prune taking only done rows (closed, written, or whose job isn't live) the document no longer lists, at
  or below the revision read, keeping a row with claims left, a later revision's rows, and `heard`'s oldest entry while
  many newer conversations gave nothing; after a rewind, the undone timeline's rows pruned and the live one's kept.
- **the job's identity:** two campaigns of one player with the same conversation id (`talk:9:<place>`) each get
  their own job and their own lines; the job registered with `max_attempts` 2 and priority 3, below the game master's
  jobs; enqueued after the commit, a failure to enqueue leaving the turn committed and the thread `gist`.
- **transfer:** an exported campaign carrying its written rows in `transfer["talk_lines"]`, the import writing them
  closed in its one transaction; a row that wasn't written not carried; an imported thread never `pending`.
- **failure injection:** the model unavailable (gist, no third call); a reply rejected twice (gist); a worker killed
  after a call and before storing (the retry sees the spent claim, at most one more call, never a third); the same
  job run twice at once and two workers storing for one conversation (one result kept, two calls in all); the player
  joining before the lines exist; a rewind while the job is pending (no call, nothing shown), and one between its
  two claims (no second call); a stale worker whose lease expired mid-call while the next attempt stored lines and a
  rewind and prune removed the row (its retry claims nothing); the last attempt killed (the row reads `gist`, the
  prune may take it); a job ending without lines closing its row (`gist`); a speaker leaving or becoming
  ineligible before the join (refused).
- **banter and the settings:** the ambient step reading banter's occasion from `voice.occasion` alone (a rest; a move
  of 60 minutes or more; a long wait without a move is not one); banter under "Companion talk" with "Talk around you"
  off, and the reverse; banter not counted toward the hour, closing the oldest of three open; banter's choice unchanged, its committed `PartyReacted` made a `pair` conversation by the conversation step, the
  narrator no longer told `member_banter`; banter's `ConversationHeard` writing `open` and `said`, never `last` or
  `passed`; banter's thread made at a `none` place too.
- **settings and the upgrade:** the registry default off; `preset(new_game=True)` giving normal; an upgraded
  campaign reading off with no setting written, making no conversation until the player turns it on.
- **the member speaker:** with `also_by` a companion, `party_deeds` still committing its clearing `PartyReacted()`
  when last turn had a reaction.
- **owners:** `ConversationHeard`, `ConversationJoined` and `ConversationClosed` in `CHANGE_WRITES`, each with its one
  maker (section 8); `voice.occasion`, `plan.offerable` and `plan.common_knowledge` public, their old callers moved.

**To verify in the agent review against `main`** (round 3's checklist; agent round 1 confirmed every row, with the
corrections it found taken above; the last four rows are round 1's own, for round 2 to verify):

| Component | What to verify |
|---|---|
| `DialoguePlan` | it can give one speaker's facts, `shares` and trust without another's, and nothing hidden |
| `plan._common_knowledge` | precise enough for each kind's `may_say`, and openly stated only |
| `plan._offerable` | can be read for a pointer without making an offer or any change |
| `voice.banter`, `voice._occasion` | reusable unchanged; `_occasion` public as `voice.occasion` (checked: a rest, or a move of `JOURNEY_MINUTES`, 60) |
| `pair_split`, `relationship_state.<id>.history` | each companion's committed side of the split deed (checked: the deed by kind in `pair_split`; each member's move, deed and sign in their last moves, `HISTORY_KEPT`) |
| `rng_for`, `stable_sub_index` | the seeds named here stable across replay and across turns |
| the turn narrations and the `rpg.narration` job | one job per id, a retry, a duplicate or late result handled idempotently |
| rewind | an undone turn's records leave the document (checked: rewind.md, a new revision with an earlier document; revisions only grow) |
| `note_lead`'s refusals | readable as "noted or not" for the ⚑, in the same step |
| dialogue knowledge on joining (round 4) | the plan can take a speaker's **own** side of a `pair`, their own `the_hero` memory and small talk alongside **heard here** hearsay, and a `hook`'s or `news`'s fact never becomes the other speaker's own |
| the record's projection (round 4) | `heard` and `recent` keep `about`, `pointer` and `lead` enough to re-read the quest, the lead and the fact from their owners after the thread leaves `open` |
| speaker eligibility (round 4) | the hero can never enter the speaker pool; `the_hero` is the one exception to "no topic about another person present who isn't speaking" |
| the member speaker (agent round 1) | `party_deeds` can read `ConversationJoined.also_by` among the turn's changes and skip its spoken reaction, interjection and banter, the regard moves kept |
| the `rpg.talk_lines` job (agent rounds 1, 2; review round 5) | a job type of its own with `max_attempts` 2 and its own handler (no stale drop); its own store, `omnix_rpg_talk_lines`, with an atomic, committed claim per call and a store-if-absent for lines (rounds 4 and 5: confirmed; its key, priority, folder, prune, delivery, row-first claims and `pending` state corrected) |
| the worry link (review round 5) | a story quest's log row keeps `lead_topic` (`rules/quest/story.py`), the goal's topic key, so a worry's pointer can be read from it without the model |
| the setting's default (agent rounds 1, 2) | weather's pattern: registry default off, `preset(new_game=True)` normal; the upgrade writes no setting (round 2: weather's precedent confirmed, `settings.py:141,205-210`) |
| the assault mark (agent rounds 1, 2) | `_fallen` reads the fight's state, in which `charged` with no `law` marks an assault (`crime/acts.fight_offences`), so people's memory can mark the `won_a_fight` it notes |

**Playthrough scenarios (`src/tests/rpg/playthrough`):**

1. A room that talks: the hero waits an hour at an inn; one conversation, then another after the hour; three at most;
   none while asleep.
2. Earshot: in a town's market square, the locals' talk isn't overheard and the companions' is; in the inn, both.
3. Knowledge integrity: a conversation in which one speaker knows the fact and the other doesn't; the second never
   states it but as the first's, and joining the second gives hearsay only of it; joining the second companion of a
   `pair` gives their own side of the deed, and joining a `the_hero` conversation's other speaker their own memory.
4. Overheard news: the rumour heard and its fact known, the journal listing it; asking the same person for news
   afterwards doesn't tell it again.
5. A quest from overhearing: a hook overheard, a lead noted, the story's quest offered by its holder at the next
   talk; a second hook overheard while that lead is pending, its fact known and no ⚑.
6. Joining in: the drovers' toll; the lead answers on the topic, the second drover adds a line, the thread closes;
   a pointer's quest offered on asking; a pointer whose quest was taken elsewhere showing no ⚑. Joining a
   conversation of a local and a companion, the companion adding a line, on a turn whose deed the companion judges:
   the line speaks, no reaction is spoken, and the companion's regard moves.
7. Variety: an evening at an inn where a hook is always available; news, a worry and the hero still come up within
   the starvation bound.
8. Presentation integrity: opening, closing and rereading threads leaves the document and its revision unchanged.
9. Late lines: the hero leaves before the lines are written; the thread stays closed, the journal shows them, nothing
   more is learned.
10. Banter and ambient talk: each setting on with the other off; both on, banter at a rest with three threads open.
11. Rewind: a turn that made a conversation undone; its lines never appear, and the replayed turn's conversation has
    a new id.
12. Off: both settings off; no conversations, the strip hidden. An upgraded campaign: "Talk around you" off, no
    conversation until the player turns it on.
13. What was learned is what was said: a hook and a news conversation whose lines are written, whose first reply
    leaves the `must_say` out and is asked again, and whose lines never come (the model unavailable); in each, the
    thread (lines or gist) states what the hero learned.
14. Both speak: every conversation's lines have each speaker at least once, the lead first on the topic; a `pair`
    conversation has both companions' sides, its lead the one more moved; a `small_talk` conversation led by a local.
15. The journal across time: 310 conversations that gave something, the last 300 listed and every fact they gave
    still known; 25 that gave nothing, the last 20 listed; each listed conversation shown with its lines where they
    came and by its gist where they didn't; the turn narrations unaffected by them.
16. A quest overheard: its title and objective in the thread, no reward or terms; asking its owner offers it as
    today, and the ⚑ is gone once offered; a hauling quest, whose hook states pay and surety, talked of by its title
    and objective, and neither its pay nor its surety said.
17. The hero talked of: a `the_hero` conversation made with the hero present; the hero never given a line; a topic
    about another person present who isn't speaking never made.
18. A stale *Join in*: sent after the thread lapsed, after the hero moved, and after a speaker left; each refused
    with its reason.
19. Joining early: *Join in* on a thread whose lines aren't written yet; the addressee answers from the gist and their
    own lists; the lines arriving afterwards change nothing the answer said.
20. A worry with work: a goal whose story quest exists (its `lead_topic` the goal) talked of with ⚑; the same worry with
    no such quest, and a need, with none.

**Measured over a long campaign** (the playthrough suite's balance runs, read by the owner, not pass or fail):
conversations per in-game hour at each setting; the share of each topic kind (hooks, news, worries, the hero and
pairs actually surfacing); speakers' variety (how many different people speak, and how often the same pair recurs);
how often a thread shows its lines rather than its gist; and, in the model gate, whether a join-in answer continues
the conversation rather than restarting it. Whether players open and join threads is a question for play, outside the
suite.

**The published-world golden** changes at build step 1 by the section and the version. Whether it also changes by
conversations depends on how its campaign is launched: through the New Game wizard (`new_game.py`,
`preset(new_game=True)`) it takes normal, and its turns make conversations and what they give the hero
(`KnowledgeShared`, `RumourHeard`, `FactLearned`, `LeadNoted`); through `campaign_state`'s `preset` without
`new_game` it reads off, and nothing more moves. The build's commit states which and explains every change; the
playthrough scenarios turn the setting on themselves either way.

**Web tests:** the strip's rows; a new thread unread before its lines exist, cleared by opening without a request to
the server, unread again when lines arrive after; the rail re-reading lines while a shown thread is `pending` and
stopping at `written` or `gist`; the journal's *Overheard* joining records and lines;
Listen, Join in sending `joining`, closing on leaving, late lines in the journal, shown while either setting is on;
the scene showing no thread; the play button (Q-442) only on a thread with lines, playing each line in its speaker's
voice on a press, never on its own, hidden during a live call, and sending no turn.

**Model gates** (Haiku, low effort, as the RPG's gates run): the per-speaker check's pass rate on the dialogue quality
benchmark's places, and the speakers' voices told apart; the join-in answer continuing the topic, and the other
speaker answering only with hearsay; **adversarial cases**: prompts that tempt a motive, a number or a culprit the
plan doesn't hold, each reply failing the check rather than reaching a thread. Joining changes the talk line's prompt (`joining`, the hearsay, `ALSO:`), so at
step 4 the existing dialogue-quality gate and the talk turn's latency gate run too, with an `ALSO:` line asked for.

## 16. Build order

1. **Conversations and hearing.** The section, the document version and upgrade; `rules/ambient_talk.py`: earshot,
   when (banter's occasion read from `voice.occasion`), two speakers and the lead, the kinds and their fairness, each
   kind's `must_say` (with its purpose) and `may_say` by speaker, what the hero learns, each kind's gist; the
   consequence step; hearing through today's changes and `note_lead`, the ⚑ only on a lead noted; `heard` (300) and
   `recent` (20); closing; the setting (registry default off, normal for a new game); the `assault` mark on
   `won_a_fight` in people's memory; `plan.offerable` and `plan.common_knowledge` made public. Threads have gists
   only, and already show everything the hero learns.
2. **Lines.** The `rpg.talk_lines` job type: the prompt, the check (both speakers, the lead first, the `must_say`
   stated whole, every claim on its speaker's lists), its registration (`max_attempts` 2, priority 3) and enqueue
   after the commit under a key naming the campaign, the lines' store `omnix_rpg_talk_lines` with its migration
   (`0227` or the next free number, in the RPG's folder), the row made at 0 before the job, update-only claims,
   store-if-absent, closing, the `pending` state read with the job, the prune by the
   document, the liveness read before each claim, the transfer's rows, no stale drop, rewind, late lines, the
   failure-injection tests.
3. **The channel.** The rail's *Around you*, the read marker (new until opened, unread again on new lines), the
   threads and their lines in the session read and the turn's response, the lines-by-ids route the rail re-reads
   while a thread is `pending`, the journal's *Overheard* as a projection of `heard`, `recent` and the lines, shown
   only for records in the current document.
4. **Joining in.** `joining` on the talk turn, checked when the turn runs; each speaker's own knowledge and the lead's
   words as heard-here hearsay in the plan, the
   `ALSO:` line and its check, `ConversationJoined.also_by` read by `party_deeds`, party.md's `MEMBER:` with it,
   pointers re-read; tests with the lead and the other speaker addressed, a speaker gone and a stale pointer; the
   dialogue-quality and latency gates.
5. **Banter on the channel** (Q-439): the narrator no longer told `member_banter`; both settings, each on with the other off; both companions speaking.
6. **Voice** (Q-442, decided): a thread's play button reading its lines aloud in each speaker's designed voice
   (designed-voices.md), on the player's request only, never on its own, never during a live call; a thread with no
   lines yet has nothing to play.
7. **Later:** bubbles on the local map; eavesdropping with stealth; group conversation; the later topics of section
   13.

## 17. The test of success

A player walks into a tavern and the room is alive: people argue about the toll, a companion asks after someone's
brother, and none of it gets in the way of what the player came to do. If they want to, they can listen, learn
something they would otherwise have had to ask for, and turn round and join in, and a quest can come of it. And
every word anyone says comes from something the world actually holds, said by someone who actually knows it, so the
quest that comes of it is real.
