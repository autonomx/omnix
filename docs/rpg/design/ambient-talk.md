# Talk around you: people who talk among themselves, and the hero who listens in or joins

Status: **fifth draft, 2026-12-13; forwarded reviews 1 to 4 taken (rounds 2 to 4: "architecture approved"; round 4:
"make the three corrections, then proceed to repository review"); not yet agent-reviewed against `main` (its
checklist is in section 15); ready for owner decisions; not built.** The owner
raised it on 2026-12-13: "for a living world, i would like npcs, party members, to
converse with each other or with me like mantella mod in skyrim … though i dont want their conversation to pollute
the main conversation view as to distract from the main game, while i would be able to converse, interject with the
npcs and even gain quests through them."

It covers:

- **conversations:** two people within the hero's earshot talking among themselves, companions included;
- **its own channel:** where they appear on the play screen, apart from the scene;
- **hearing:** what the hero learns by being there, and when;
- **joining in:** the hero speaking into a conversation, and the quests that can come of it;
- **banter:** companions' camp talk, moved onto the same channel (a question for the owner).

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

**Decided:** none yet. **Open:** Q-432 to Q-443, with recommendations (section 12).

## 0. Why: what the engine has today

- **Talk is one to one, the hero first.** A talk turn (`session/turn/dialogue.py`, `hold_reply` and
  `settle_held_reply`) has one addressee. Their `DialoguePlan` (`rules/dialogue/plan.py`) decides what they may
  reveal and offer; one model call phrases the line, which ends with `OFFERS:` and `REMEMBERS:` lines; the line is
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
  line in a talk answer, waits because the line is written before the deeds rule judges the turn, so no code knows
  the member's reaction in time.
- **People's knowledge is gated.** Each fact a person knows has `shares`: `freely` (the default), `when_trusted` with
  a `trust_needed`, or `never` (`dialogue/disposition.py`). Secrets never reach the model
  (`consequences.names_a_secret_here`, `for_the_model`). The plan also gives **common knowledge** of a place, a group,
  a person or a thing: only what the world states openly (`plan._common_knowledge`).
- **People's memories are of two sorts** (`rules/people_memory.py`): proposed by the line writer from talk with the
  hero (`confided`, `promised`, `lied`, `asked`, `did`), and witnessed by the rules (`won_a_fight`, `quest_done`,
  `gift`, `attacked`, `saw_attack`, `forced_a_lock`, `threatened`, `saw_threat`, `saw_killing`, `saw_death`,
  `saw_romance`, and members' `deed`). Some are private (a confidence), and some belong to crime's silence (a lock
  forced in someone's sight).
- **Leads** (`rules/quest/leads.py`, dynamic-quests.md, 1) start the game master's stories: a pledge, or a hook fact
  the plan shared. `note_lead` holds the limits (one a turn, none while another is pending, none in a fight, the
  daily cap). A story's quest is offered when its giver is with the hero (`story_turn`).
- **Whereabouts** (`routines.whereabouts`) says where each person is at a minute: the hero's place, their day's
  place, companions with the hero.
- **A place is a town, a building or a site** (`world/map_atlas.PLACE_KINDS`). A building (an inn, a hall, a smithy)
  is one drawn room (maps.md, "One layout"). A town place is its open ground: streets, a square, an open market. A
  site is a ruin, a camp, a forest, a port.
- **Text written after a turn lives outside the document.** A deferred narration lands in
  `omnix_rpg_turn_narrations` (`foundation/persistence/turn_narrations.py`, RQ-1.4): "a narration that finishes after
  its turn committed is therefore no change to the document and no campaign revision." The `rpg.narration` job
  already has a low-priority kind, `ambient_conversation`.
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

**Camp** (if Q-439 is taken). At a rest, Dace and Ines bicker about the deserter the hero let go. Their talk appears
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
| `room` | everyone at the place | a building (one drawn room); a site of kind `camp` |
| `party` | only the hero's companions, among themselves | a town's open ground; every other site |
| `none` | no one | nothing by default; an author sets it (a shrine, a library, a sickroom) |

An author may set `talk` on any place (section 11). Where a world gives a building's back room a place of its own,
its talk is that place's: a conversation in the back room isn't heard in the common room.

**When one starts** (Q-440). At the end of a turn, after every other consequence step (section 8), the rule looks at
the hero's place:

- the place's `talk` isn't `none`, and the `ambient_talk` setting isn't off;
- the hero is awake and not in a fight, and the turn isn't one of banter's occasions, as banter's own reader decides
  it (`voice._occasion`, made public as `voice.occasion`; never a second test of the step's own: section 7);
- no conversation began at this place within the last **60 in-game minutes**, and fewer than **3** are open here;
- a seeded roll at the setting's chance passes: fewer 25%, normal 50%, more 75% (section 10);
- a topic exists (below) with speakers for it.

The cap is by game time, not by turns: ten quick talk turns at the bar don't make ten conversations. A turn makes at
most one conversation (this step makes one; banter, on its own occasions, makes the only other kind), so its id is
unique.

**Who talks** (Q-434): **two people**, from those `routines.whereabouts` puts at the hero's place at the turn's end
minute, awake, within earshot. **The hero is never a speaker**: they are outside the pool, never given words (section
8). Conversations of three are later work (section 13); in this version, a topic about **another person** present who
would not be one of its two speakers isn't chosen, so no one is talked about in their hearing without a say. The hero
is the one exception: a `the_hero` topic is about the hero, and needs them present (they may listen, or join in). The
speakers:

- the people of the place and companions alike, where the place is a `room` (a companion talking to a local is the
  most living part); only companions where it is `party`;
- never the hero's addressee this turn: they are talking to the hero;
- never someone hidden, or held by the law, or a foe;
- **a child** takes part only in `small_talk`, and no topic is about a child. The restriction is by topic kind, which
  code assigns, never by reading the text (family.md, 4).

**What about** (Q-435): a closed list of topic kinds, each read from committed state:

| Kind | Read from | The hero learns (section 4) |
|---|---|---|
| `hook` | a speaker's knowledge fact marked as a hook, `shares: freely`, whose lead `note_lead` would allow now | the fact; and a lead, when `note_lead` notes one |
| `news` | a rumour at the place the hero hasn't heard (`world.active_rumors`; the news plan's word that has reached the settlement, in its telling, once built) | the rumour, and the facts its telling carries |
| `quest` | a quest a speaker's plan would offer (`plan._offerable`) | a pointer, ⚑: never the offer |
| `worry` | an unhidden goal of a speaker's, or a need at its worst | nothing; a pointer if a quest answers it |
| `the_hero` | a **tellable** memory of a speaker's about the hero (below), only if the hero is present; once built, the hero's reputation there (news-and-reputation.md, 7) | nothing |
| `pair` | two companions' regard and the deed that last split them (`pair_split`), as banter reads them | nothing |
| `small_talk` | the weather, the season, the place's trade, the day's part | nothing |

**Tellable memories** are a closed list of witnessed kinds a person would talk about in company: `won_a_fight`,
`quest_done`, `gift`. Never a memory from talk with the hero (`confided`, `promised`, `lied`, `asked`, `did`: what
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
code picks. The **other speaker**: for `pair`, the pair's other companion; otherwise one present and eligible, a
local before a companion, then by a seeded pick (`talk:<place>:second`).

| Kind | Holder | `lead_speaker` |
|---|---|---|
| `hook` | the fact's knower | the holder |
| `news` | the rumour's teller, a local | the holder |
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
  - **`topic`**: it grounds the conversation, or makes a pointer understood (`quest`, `worry`, `the_hero`, `pair`). It
    creates no knowledge: only a `learn` item is ever a hearing change (section 4).
- **`may_say`**: what a speaker is allowed to say besides, grounded in what they hold.
- **what the others may do with it:** once the lead has said it, the other speaker may react to it, ask about it, or
  repeat it as the lead's ("so Harl says"), never add to it.

By kind:

| Kind | `must_say` (the lead's), and its purpose | `may_say` (the lead's) | The other speaker |
|---|---|---|---|
| `hook` | the fact (`shares: freely`, no `trust_needed`); `learn` | how it touches them; common knowledge of the people and places it names | react, ask, repeat as hearsay; nothing about the fact beyond what was said |
| `news` | the rumour as its telling carries it, with the facts the telling carries; `learn` | where they heard it; common knowledge of what it names | the same |
| `quest` | the need, as the quest's public summary states it: its hook and objective, as the quest log would show them once offered; `topic` | how it weighs on them | the same; never the reward, a price, terms, or asking anyone to take it on |
| `worry` | their unhidden goal, or their need at its worst, as stated (a brother gone, nothing to eat); `topic` | how they feel about it | the same; never a cause, a place or a fact about it that the world doesn't hold ("he went to the mill" only if a fact says so and its holder may say it) |
| `the_hero` | the deed, as the tellable memory records it (its kind, subject and day); `topic` | what they made of it | react; if they also hold a tellable memory of the same deed, tell it their own way |
| `pair` | the deed that split them, by its kind (`pair_split`), when their regard is below even; nothing when it isn't; `topic` | their own side of it: approving or objecting, by the sign of their own bond move at that deed while their relation row still keeps it (`relationship_state.<id>.history`), else no side; their regard as a tone (sniping, easy, even) | the same as the lead, of their own side: each companion holds their own side, and neither states the other's |
| `small_talk` | nothing | anyone: the weather and the season as the place's environment shows them; what the sky will do only from a local of the region (`forecast.told`, as `plan.WEATHER` gives it); the place's trade by its role and description; the day's part | the same |

For every kind, anyone may also use **common knowledge** of the place and the speakers' public profiles
(`plan._common_knowledge`, `for_the_model`). No one, in any kind, says a fact `when_trusted` or `never`, a secret, a
hidden goal or a leaning (a companion's leanings judge deeds, but are never sent to the model).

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
| `quest` | *Harl talks of* the bridge toll: someone must bring the reeve the toll-keeper's ledger. | the quest's hook and objective |
| `worry` | *Old Maren worries aloud:* her grandson hasn't come back. | the goal's or the need's text |
| `the_hero` | *Bren tells of* the day the hero won a fight against the Red Hand. | the memory's kind, subject and day, by code's phrase for the kind |
| `pair` | *Dace and Ines argue over* the deserter let go. | the deed's kind, by code's phrase for it; with no split, *Dace and Ines talk on the road.* |
| `small_talk` | *Maren and Bren talk about* the weather. | the subject picked |

The gist is shown at once, before any line is written, and is what the thread says if the lines never come, so
whatever happens to the lines, the thread shows what the hero learned from it. World text in a gist (a fact's, a
rumour's, a quest's) is shown as the world wrote it, as the journal shows it today.

## 4. Hearing

**The hero hears it in the turn** (Q-436). A conversation is only made within the hero's earshot while they are awake
(section 3), so whatever it gives the hero is heard when it is committed:

- a `news` topic: `RumourHeard` with `source: "overheard"` (once the news plan is built, `WordHeard` at the place's
  telling) and the facts its telling carries (`FactLearned`);
- a `hook` topic: `KnowledgeShared` from its holder, always; and `note_lead` with the fact as its topic, so a lead is
  noted under every limit it has today (one a turn, none pending, the daily cap). A lead is to its holder, and its
  story's quest is offered by them when the hero next talks to them (`story_turn`). The thread's ⚑ and the journal's
  lead mark are shown **only when a `LeadNoted` was committed**: where `note_lead` refused (a lead already noted this
  turn, one pending, the cap), the hero still knows the fact, and nothing promises work;
- a `quest` or `worry` topic: no change beyond the record. The ⚑ points at someone who would offer the hero work if
  asked. It is re-read (`plan._offerable`) each time the strip or the journal shows it and when the hero joins:
  where the quest has gone, been offered or been taken, the ⚑ is gone and the journal's pointer lapses;
- others: nothing beyond the record.

Reading a thread is not a turn and changes nothing (Q-436). Listening takes no game time: the turn that made the
conversation already passed it.

**The journal** gains *Overheard*: each conversation that gave the hero something (a fact, a rumour, a lead, a
pointer), with the gist, where, when, who and its lines once written; it is recorded when it is heard (`heard`,
section 8).

## 5. The channel

**Around you** (Q-433): a strip in the player rail, under the hero's card.

- One row per open thread at the hero's place: who (badges, names), the gist, ⚑ for a live pointer or a
  lead, and an unread dot. It never opens on its own and never takes focus. No position within the room is shown or
  stored in this version: `routines.whereabouts` gives a person's place, not where in it they stand, and nothing
  invents it (bubbles on the local map, later, would read `world/map_people`'s spots).
- **Listen** opens the lines, the speakers' names and tints as the scene marks quotes, with the in-game time.
- **Join in** (section 6).
- Threads close when the hero leaves the place, when they are joined, or 3 in-game hours after they began. A closed
  thread leaves the strip. It stays readable in the journal's *Overheard* when it gave the hero something (among the last
  300), and otherwise among the last 20 closed threads (section 8 says where each part is kept).
- The strip is shown while either "Talk around you" or "Companion talk" is on (section 7).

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
never make knowledge, and never reach the scene. The observer projection gives the rail the open threads at the
hero's place (id, speakers, gist, kind, ⚑, and the lines once written); lines arrive by the event log, as a deferred
narration does.

**The scene says nothing of conversations.** The narrator isn't told of them, so a thread never surfaces in the
prose; the scene may describe the room as busy, as it does today.

## 6. Joining in

**Join in** (Q-438) makes the next line a talk turn with:

- the addressee: by default, the conversation's `lead_speaker` (section 3); the player may pick the other speaker
  instead;
- `joining`: the conversation's id, sent with the turn. The addressee's dialogue plan is told what was being said, **as
  far as they know it**, in two parts kept apart:
  - **their own:** everything they may say in their own right: their dialogue plan as today (their facts by `shares`
    and trust, their goals, their quests and wares), and their own side of this conversation from section 3's row
    for its kind (a `pair` companion's own side of the split deed, their own tellable memory of the deed in
    `the_hero`, the weather and trade in `small_talk`; for the lead, the topic and its `must_say`);
  - **heard here:** what the lead said in the thread that isn't their own, given as the lead's, so they can react to
    it, repeat it as hearsay, point to the lead, or say they don't know more. For `hook` and `news`, the fact stays
    the lead's: hearing it never makes it the other speaker's to tell as their own, and never adds to their
    knowledge.

  The plan decides what they reveal and offer exactly as it does today, so a quest offered here is offered by
  `offers.py`'s rules, by the person whose quest it is;
- **the second speaker:** the conversation's other speaker may add one line, chosen by code before the call. The line
  writer returns it in a separate output field, `ALSO:`, beside `OFFERS:` and `REMEMBERS:`. `lore_links` attaches it
  to that person, gives it their tint and voice, and keeps it out of the addressee's spoken spans. The second line is
  checked against the same two parts for that speaker: **their own** (their `may_say` of section 3 and their own
  plan's permissions) and, **attributed**, what was **heard here**. It may share only what they share freely, and
  never offers. When the second speaker is a companion, this is party.md's `MEMBER:` field, built
  with this rule (here the topic is committed before the call, so the timing problem in section 0 doesn't arise). A
  companion's line counts as the turn's one member speaker (party.md, 8): a reaction or interjection that turn takes
  the place of it, and the field is empty;
- the pointer is re-read: a quest that has gone is not offered, and the line isn't told of it;
- `ConversationJoined` closes the thread. The talk carries on as any talk does; the others drift back to their day.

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

**Banter never competes with ambient talk.** The ambient step doesn't run on banter's occasions (section 3), and
banter isn't held back by the ambient caps: it doesn't count toward the hour, and when a place already has three open
threads, banter's thread closes the oldest.

Q-439 asks whether banter moves from the scene to this channel:

- **taken:** banter's choice is unchanged, but instead of telling the narrator `member_banter`, it makes a
  conversation of kind `pair` with the two companions, with the same per-speaker lists (a pair's talk draws on their
  regard, their split deed and their tellable memories). The scene tells the rest or the arrival, and the companions'
  quarrel is a thread. This is what Q-170 first decided ("its own call, optional and off the critical path"); the
  build put it in the narration only to add no call;
- **not taken:** banter stays in the narration, and `pair` topics are made by the ambient step only away from rests
  and journeys.

Reactions and interjections stay in the scene either way: they are a companion speaking **to the hero about the
hero's deed**, part of the turn's story. A romance scene stays a scene (party.md, 10).

## 8. What is stored, owners and changes

**A new section, `ambient_talk`, in `simulation_state`** (a new document version; keys named once in
`foundation/state/sections.py` and `access.py`; kept in the document's key order):

- `open`: `{conversation id: {place, minute, speakers, lead_speaker, kind, about, must_say, may_say, learns, gist,
  pointer, lead}}`, the open threads, at most 3 per place. Its fields that later readers need:
  - `about`: the topic's **stable reference**, by kind: the fact's id (`hook`), the rumour's id (`news`), the quest's
    id (`quest`), the goal's id or the need (`worry`), the memory's id (`the_hero`), the pair's key and the deed's kind
    (`pair`), the subject picked (`small_talk`);
  - `pointer`: the quest's id when the conversation points at work (`quest`; a `worry` a quest answers), else none;
  - `lead`: the `LeadNoted`'s lead id when a hook's lead was noted, else none, so the journal tells "you learned
    this" from "this may become work";
- `heard`: `{conversation id: {place, minute, speakers, lead_speaker, kind, about, learns, gist, pointer, lead}}`,
  the record without the lists (which only the writer and joining need, while it is open), the last **300**
  conversations that gave the hero something (a fact, a rumour, a lead, a pointer), written when it is heard, oldest
  dropped (`HEARD_KEPT`, an engine constant). What the hero learned is never in this record alone: the fact, the
  rumour, the lead and the quest stay with their own owners for the campaign, so dropping an old record loses only
  its place in the journal's *Overheard*;
- `recent`: the last **20** closed conversations that gave the hero nothing, in the same form, oldest dropped;
- `said`: `{place: {topic key: minute}}`, what was spoken of where, for 7 days;
- `passed`: `{place: {kind: count}}`, for the bounded-starvation rule;
- `last`: `{place: minute}`, when the last ambient conversation began there (banter's don't count).

**Where a conversation is kept** (Q-433):

| Part | Kept by | For how long |
|---|---|---|
| the plan, while it is open | `open` (`ConversationHeard`) | until it closes (`ConversationJoined`, `ConversationClosed`) |
| its record, when it gave the hero something | `heard`, written by `ConversationHeard` | the last 300; what it gave, with its owners, for the campaign |
| its record, when it gave nothing | `recent`, written by its closing change | the last 20 |
| its lines | `omnix_rpg_turn_narrations`, by conversation id | as long as that store keeps a turn's narration; where it no longer has them, the record's gist stands in, and states the `must_say` |
| whether the player has read it | the browser (section 5) | the last 200 |

The journal's *Overheard* is a projection: it reads `heard` and `recent` from the document and joins the lines by
id. It re-reads what a record refers to from its owner, never from the record: a `pointer` through `plan._offerable`
(the ⚑ shown only while the quest is still offerable by its owner), a `lead` through the direction section (the lead
pending, made a story, or lapsed), the fact or rumour of `about` through the hero's knowledge. The game's own journal (`player_journal`, rebuilt each turn and capped at 200 entries) isn't used to keep them.
Nothing else in the document keeps a conversation, and every list is bounded.

**Shown only in the valid timeline.** A conversation is displayable only if its id is in the current document's
`open`, `heard` or `recent`. Lines are only ever joined to such a record, never listed from the narration store by
themselves. This holds on `main`'s rewind (rewind.md): a rewind writes a new revision whose document is an earlier
revision's, so an undone turn's records leave the document with it, while the narration store's bookkeeping goes on
(its lines stay, unjoined); and revisions only grow, so `talk:<revision>:<place>` never names two conversations, in
one timeline or across a rewind.

If the owner wants every overheard conversation readable for the whole campaign, the record would move to a store
of its own outside the document (a table by campaign and conversation id, written with the turn); Q-433 asks.

**The lines** are not in the document. They are written by an `rpg.narration` job of kind `ambient_conversation`
(priority 20, below the player's turn), after the turn commits, and kept in `omnix_rpg_turn_narrations` under the
conversation's id, as a deferred narration is: no change, no revision. The job is enqueued once per conversation id
(a repeat returns the same job); a retry is the same job's second call, and a result for an id that already has lines
is ignored. A conversation from an undone turn is never shown (above).

**The writer** is given: each speaker's public profile (`for_the_model`: description, manner, values, unhidden
goals; never a secret, a leaning or a hidden goal), **each speaker's `must_say` and `may_say`** (section 3), the
topic, the order (the lead first on it), the gist, the place and the hour, and the world's era and voice. It writes
2 to 6 lines, at least one per speaker, each marked with its speaker by the output's form (a speaker id per line), not
by quotes in prose.

**The check** (Q-441), over the reply as a whole and per line, in order:

- **everyone speaks:** at least one line from each speaker; the lead speaker speaks first on the topic;
- **the `must_say` is said:** the lead's lines state it, by the same claim matching by subject the talk line and
  the narration use (Q-14); a reply that leaves it out fails;
- each line's speaker is one of the conversation's;
- what a line states is on **its speaker's** `must_say` or `may_say`, or was said earlier in the thread by the one
  whose it is, and is attributed to them; nothing is stated before the lead has said it;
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
  the news plan's deed step once built, so a deed done this turn can already be talked of).
- **The dialogue step** gains `joining`, the hearsay the other speaker is given, and the `ALSO:` field
  (`session/turn/dialogue.py`, `lore_links`).
- **The narration job** gains the conversation's prompt and per-speaker check, as a new kind of request; the prompt
  is versioned like the narrator's.
- **The web:** `RpgAroundYou.tsx` in the rail, with its read marker; `useRpgAddressee.ts` sends `joining`; the
  journal's *Overheard*.
- **What stays with its owner:** facts and rumours as today (`KnowledgeShared`, `RumourHeard`, `FactLearned`), leads
  (`note_lead`), offers (`offers.py`), banter's choice (`voice.banter`), memories (people's memory: overhearing makes
  no memory in this version), crime's witnesses.

**Changes:** `ConversationHeard` (the plan, section 3; it writes `open`, and `heard` when it gave the hero
something), `ConversationJoined` and `ConversationClosed` (left, lapsed, pushed out; each moves a conversation that
gave nothing into `recent`); the rest are today's changes.

**Settings:** `ambient_talk`, "Talk around you" (off, fewer, normal, more; default normal), in the play settings
beside "Companion talk".

**Seeds**, each `rng_for(campaign seed, minute, purpose, stable_sub_index(place))`, the minute being the turn's end:

| Purpose | Decides |
|---|---|
| `talk:<place>` | whether a conversation starts (the setting's chance) |
| `talk:<place>:lead` | the lead speaker of `small_talk`, among the eligible after the local-first rule |
| `talk:<place>:second` | the other speaker, where it isn't fixed (every kind but `pair`), after the local-first rule |

Ties within a kind's topics are by recency and id, never by a roll. A replay of the same turn reads the same seeds and
makes the same conversation.

## 9. Pacing and cost

- One model call per conversation, and at most one retry, off the turn's path: a turn never waits for either.
- At most one ambient conversation per place per in-game hour, three open; none while the hero sleeps or fights;
  none out of earshot. A busy evening at an inn makes a handful; a day of travel makes none, but banter.
- The writer can be the cheap model the gates use; that is a tuning choice, not a decision.

## 10. Settings

**"Talk around you"** (Q-440), off, fewer, normal or more, default normal. Off makes no ambient conversations; the
hero still learns everything by talking to people, as today. "Companion talk" stays banter's own (section 7).

## 11. Authoring and the World Forge

Nothing new is required: conversations read what worlds already have (people's profiles, knowledge with `shares` and
hooks, rumours, goals, quests). A world may set a place's **earshot**, `talk: room | party | none`, where the default
by kind is wrong: a great hall where only a corner is heard (`party`), a small shrine where no one talks (`none`), an
open-air camp of a town's own (`room`). The editor's place page gains the field.

## 12. Owner decisions and questions (Q-432 to Q-443)

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-432 | **Code plans, the model phrases.** A conversation's speakers, topic, each speaker's `must_say` and `may_say`, what the hero learns and a gist stating the `must_say` decided by a pure rule and committed in the turn; lines written after it, off the turn's path, checked, and kept outside the document like a deferred narration? | Yes. | step 1 (must settle) |
| Q-433 | **Its own channel.** *(Revised.)* An *Around you* strip in the player rail, collapsed, with an unread dot from a read marker the browser keeps, never the campaign (new until opened, unread again when lines arrive after); the narrator never told of conversations; closed threads readable in the journal, from bounded records in the document (the last 300 that gave the hero something, the last 20 others; what was learned stays with its owners for the campaign) with their lines from the turn narrations, shown only while their record is in the current document? (Alternatives: a panel in the bar beside the Journal; bubbles over people on the local map, later. If every overheard conversation must stay readable for the whole campaign: a store of its own outside the document.) | Yes, the rail strip, and bounded records. | step 1 for the records, step 3 for the strip (must settle) |
| Q-434 | **Earshot and who talks.** *(Revised.)* Earshot by a place's `talk`: `room` (a building, a camp) everyone there, `party` (a town's open ground, other sites) only companions among themselves, `none` by an author; two people awake within it, companions included (three later), the hero never one of them; no topic about another person present who isn't one of them, the hero (for `the_hero`) the one exception; never the hero's addressee that turn, someone hidden or held, or a foe; a child only in small talk? | Yes. | step 1 (must settle) |
| Q-435 | **What about.** *(Revised.)* A closed list of kinds (hook, news, quest, worry, the hero, pair, small talk) in that order of preference, each from committed state; a kind passed over three times at a place goes first, counting only chances when it had a topic; a topic not repeated at a place within 7 days; only tellable memories (a fight won, a quest done, a gift)? | Yes. | step 1 |
| Q-436 | **Hearing in the turn.** What a conversation gives the hero is heard when it is committed, the hero being within earshot and awake; reading a thread is free and changes nothing? (Alternative: a *listen* turn that takes a few minutes.) | Yes, heard in the turn. | step 1 (must settle) |
| Q-437 | **What overhearing can give, and what each speaker may say.** *(Revised.)* A rumour of the place, a fact shared freely, a hook that notes a lead under today's limits, a pointer (⚑) to someone with work, re-read when shown; never a secret, a fact waiting on trust, or a quest offer; a hook's ⚑ only when a lead was noted; **overhearing a quest tells its hook and objective, never its reward, terms or an offer**; every conversation has a `lead_speaker` chosen by code, who opens the topic and says its `must_say`, which the lines must state and the gist always states, each item marked `learn` (the hero gains it: hook, news) or `topic` (it grounds the talk, and creates no knowledge); the other speaker says only their own `may_say`, by a row for each kind, and reacts to or repeats (as hearsay) what the lead said; both speak; the people in a conversation learn nothing from each other? | Yes; and yes to the quest's hook and objective (enough to be worth asking about, nothing of its terms). | step 1 (must settle) |
| Q-438 | **Joining in.** *(Revised.)* A talk turn to the conversation's lead speaker (or the other speaker if the player picks them), the plan deciding as today; whoever is addressed, and the other speaker's one added line through a separate output field, keep **their own** knowledge (their plan, and their own side of this conversation's kind) and add what the lead said only as attributed hearsay, never as their own; joining checked when the turn runs (the thread open, the hero there, both speakers there and eligible); a companion's line counts as the turn's one member speaker? | Yes. | step 4 |
| Q-439 | **Banter on the channel.** *(Revised.)* Camp and journey's-end banter becomes a thread instead of a part of the narration, its occasions and choice unchanged, under its own setting, never held back by the ambient caps, as Q-170 first had it; reactions, interjections and romance scenes stay in the scene? | Yes. Raised as a question, not reopened in code. | step 5 |
| Q-440 | **How often.** *(Revised.)* One ambient conversation per place per in-game hour, three open, none asleep, fighting or on banter's occasions; a setting, "Talk around you" (off, fewer 25%, normal 50%, more 75%; default normal), apart from "Companion talk"? | Yes, as first values. | step 1 |
| Q-441 | **Without the model.** *(Revised.)* One call and at most one retry with the reason (a budget of two); after that, or with the model unavailable, the thread shows its gist (written by code) alone, and what it gave the hero is still heard? | Yes. | step 2 |
| Q-442 | **Voice, later.** A thread read aloud in its speakers' designed voices (designed-voices.md) on the player's request (a play button), never on its own, never during a live call? | Yes, later. | step 6 |
| Q-443 | **The old conversation engine.** `world/social/conversation_engine.py` and the ambient path it feeds, reached only from the creator's simulation preview: left as they are, never extended? | Yes. Deleting them belongs to a cleanup of the creator's previews, with the old rumour classes (Q-426). | |

**To tune through the playthrough suite, not decide:** the chances, the hour's cap, the open threads' number, the
starvation count, the 7 days, the 3 hours a thread stays open, the 20 closed threads kept in view, the lines' length.

## 13. Out of scope, and later

**Out of scope in this version:**

- Eavesdropping: sneaking up on a private talk, plotting foes, secrets said in confidence. Later, with stealth; it
  would be the one way overhearing gives a secret, under its own rules.
- Distances and acoustics within a place: earshot is the place's `talk`.
- Conversations away from the hero: people talking where the hero isn't makes nothing the hero could ever know.
- Conversations that change the world: no one learns from another, agrees to anything, sells anything or falls out
  in a thread. Knowledge moves only to the hero; regard moves only at deeds (party.md, 8).
- Conversations of three: a third person who is the topic's subject joining in, with their own lists, the lead still
  first. Later; in this version, a topic about someone present who isn't speaking isn't chosen.
- Group meetings, negotiations, agreements between the world's people.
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
fact is learned, nothing else changes.

## 15. Gates

**Unit tests (`rules/ambient_talk.py`):**

- **earshot:** a building and a camp `room`, a town's open ground and other sites `party`, an author's `talk`
  overriding; at a `party` place only companions talk; at `none` no one; a back room as its own place not heard from
  the common room.
- **when:** a conversation only with the hero awake, not fighting, and not on banter's occasions; the hour's cap by
  game minutes, not turns; three open at most; the setting's chances and off; the roll seeded by place and minute; at
  most one conversation a turn.
- **who:** two speakers from whereabouts at the turn's end; companions with locals; the addressee, the hidden, the
  held and foes never; the hero never; a child only in `small_talk`, and no topic about a child; a topic about another
  person present who wouldn't speak never chosen, and a `the_hero` topic chosen with the hero present.
- **the lead speaker:** the holder for `hook`, `news`, `quest`, `worry` and `the_hero`; for `pair`, the companion
  with the larger kept bond move at the split deed by absolute size (−5 before +3), a tie by id, one kept its owner,
  neither kept the first by id; for `small_talk`, a local before a companion, then `talk:<place>:lead`; the other
  speaker by `talk:<place>:second`; both stable on replay.
- **what about:** each kind from its state; the order; the bounded-starvation rule (a kind passed over three times
  going first, its count reset, the others with a topic counted up, a kind with no topic neither counted nor reset);
  a topic repeated within 7 days chosen after a fresh one;
  `when_trusted` and `never` facts and secrets never chosen; only tellable memories, never a confidence or a crime's;
  a quest topic carrying a pointer and no offer.
- **each speaker's lists:** for each of the seven kinds, the lead's `must_say` and `may_say` and the other speaker's
  as its row says; the lead alone given the topic's fact; the other given it only as the lead said it; common
  knowledge for both; a `worry` giving no cause or place the world doesn't hold; a `pair` giving each companion their
  own side from their own kept bond move at the deed, no side once it is no longer kept, never the other's or a
  leaning; `small_talk` with no `must_say` and a forecast only from a local.
- **`must_say`'s purposes:** `learn` for `hook` and `news`, and only those make hearing changes; `topic` for `quest`,
  `worry`, `the_hero` and `pair`, making none.
- **the gist:** for each kind, the sentence of section 3's table from its named fields, attributed to the lead,
  stating the `must_say` (a fact's text, a rumour's telling, a quest's hook and objective, a goal's or need's text, a
  memory's kind, subject and day, a deed's kind); who and what about for `small_talk` and a `pair` with no split.
- **hearing:** a news topic heard (`RumourHeard`, `source: "overheard"`) and its facts known; a hook topic shared
  always, its lead noted and its ⚑ shown, and with `note_lead` refusing (a lead already noted this turn, one
  pending, the daily cap) the fact known and no ⚑; nothing learned from the other kinds; no person's knowledge,
  memory or regard changed; the journal's *Overheard*.
- **pointers:** re-read when shown and when joined; gone when the quest is offered, taken or gone.
- **records:** the id holds the revision and is unique; threads closed on leaving, joining, lapsing and being pushed
  out by banter; a conversation that gave the hero something in `heard` from when it is heard, the 301st dropping the
  oldest while what it gave stays with its owners; one that gave nothing in `recent` from when it closes, the 21st
  dropping the oldest; `said`, `passed` and `last` pruned.
- **the valid timeline:** a conversation shown only while its id is in the current document; after a rewind, the
  undone turn's record gone with its document and its lines, still in the narration store, never joined; ids from
  revisions on either side of a rewind never equal.
- **join in:** the lead by default; the other speaker given **their own** knowledge (a `pair` companion's own side,
  their own `the_hero` memory, small talk, their plan) and the lead's words only as **heard here**, a `hook`'s or
  `news`'s fact never theirs to tell as their own; an offer only through `offers.py`, by its owner; the second
  speaker's line in `ALSO:`, attached by `lore_links`, out of the addressee's spans, checked against the same two
  parts; a companion's line yielding to a reaction or interjection that turn; refused when the thread is no longer
  open, the hero has left its place, a speaker has gone or is no longer eligible, or the hero is fighting.
- **the record:** `about`, `pointer` and `lead` kept from `open` into `heard` and `recent`; the journal re-reading the
  quest, the lead and the fact from their owners by them; a hook whose lead was noted told apart from one whose wasn't.
- **lines:** the check refusing a reply in which a speaker never speaks, the lead isn't first on the topic, or the
  `must_say` is never stated; a line by a non-speaker, a fact off its speaker's lists, a fact stated by the other
  before the lead said it, an unattributed repeat, a secret, a price, a promise, an offer, the hero quoted; one
  retry with the reason and no third call; the gist alone after it or with the model unavailable; the job enqueued
  once per id, a duplicate result ignored.
- **banter and the settings:** the ambient step reading banter's occasion from `voice.occasion` alone (a rest; a move
  of 60 minutes or more; a long wait without a move is not one); banter under "Companion talk" with "Talk around you"
  off, and the reverse; banter not counted toward the hour, closing the oldest of three open; (if Q-439 is taken)
  banter's choice unchanged, made a `pair` conversation, the narrator no longer told `member_banter`.

**To verify in the agent review against `main`** (round 3's checklist; three already checked, marked):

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
   a pointer's quest offered on asking; a pointer whose quest was taken elsewhere showing no ⚑.
7. Variety: an evening at an inn where a hook is always available; news, a worry and the hero still come up within
   the starvation bound.
8. Presentation integrity: opening, closing and rereading threads leaves the document and its revision unchanged.
9. Late lines: the hero leaves before the lines are written; the thread stays closed, the journal shows them, nothing
   more is learned.
10. Banter and ambient talk: each setting on with the other off; both on, banter at a rest with three threads open.
11. Rewind: a turn that made a conversation undone; its lines never appear, and the replayed turn's conversation has
    a new id.
12. Off: both settings off; no conversations, the strip hidden, the golden unchanged except the document version.
13. What was learned is what was said: a hook and a news conversation whose lines are written, whose first reply
    leaves the `must_say` out and is asked again, and whose lines never come (the model unavailable); in each, the
    thread (lines or gist) states what the hero learned.
14. Both speak: every conversation's lines have each speaker at least once, the lead first on the topic; a `pair`
    conversation has both companions' sides, its lead the one more moved; a `small_talk` conversation led by a local.
15. The journal across time: 310 conversations that gave something, the last 300 listed and every fact they gave
    still known; 25 that gave nothing, the last 20 listed; a conversation whose lines the turn narrations no longer
    keep, shown by its gist.
16. A quest overheard: its hook and objective in the thread, no reward or terms; asking its owner offers it as today.
17. The hero talked of: a `the_hero` conversation made with the hero present; the hero never given a line; a topic
    about another person present who isn't speaking never made.
18. A stale *Join in*: sent after the thread lapsed, after the hero moved, and after a speaker left; each refused
    with its reason.

**The published-world golden** changes at build step 1 (the section, the version), explained in its commit.

**Web tests:** the strip's rows; a new thread unread before its lines exist, cleared by opening without a request to
the server, unread again when lines arrive after; the journal's *Overheard* joining records and lines;
Listen, Join in sending `joining`, closing on leaving, late lines in the journal, shown while either setting is on;
the scene showing no thread.

**Model gates** (Haiku, low effort, as the RPG's gates run): the per-speaker check's pass rate on the dialogue quality
benchmark's places, and the speakers' voices told apart; the join-in answer continuing the topic, and the other
speaker answering only with hearsay.

## 16. Build order

1. **Conversations and hearing.** The section, the document version and upgrade; `rules/ambient_talk.py`: earshot,
   when (banter's occasion read from `voice.occasion`), two speakers and the lead, the kinds and their fairness, each
   kind's `must_say` (with its purpose) and `may_say` by speaker, what the hero learns, each kind's gist; the
   consequence step; hearing through today's changes and `note_lead`, the ⚑ only on a lead noted; `heard` (300) and
   `recent` (20); closing; the setting. Threads have gists only, and already show everything the hero learns.
2. **Lines.** The `ambient_conversation` request: the prompt, the check (both speakers, the lead first, the
   `must_say` stated, each line on its speaker's lists), the one retry, storage in the turn narrations, rewind, late
   lines.
3. **The channel.** The rail's *Around you*, the read marker (new until opened, unread again on new lines), the
   observer projection, the event, the journal's *Overheard* as a projection of `heard`, `recent` and the lines,
   shown only for records in the current document.
4. **Joining in.** `joining` on the talk turn, checked when the turn runs; each speaker's own knowledge and the lead's
   words as heard-here hearsay in the plan, the
   `ALSO:` field and its check, party.md's `MEMBER:` with it, pointers re-read; tests with the lead and the other
   speaker addressed, a speaker gone and a stale pointer.
5. **Banter on the channel,** if Q-439 is taken; both settings, each on with the other off; both companions speaking.
6. **Later:** voice (Q-442); bubbles on the local map; eavesdropping with stealth; the later topics of section 13.

## 17. The test of success

A player walks into a tavern and the room is alive: people argue about the toll, a companion asks after someone's
brother, and none of it gets in the way of what the player came to do. If they want to, they can listen, learn
something they would otherwise have had to ask for, and turn round and join in, and a quest can come of it. And
every word anyone says comes from something the world actually holds, said by someone who actually knows it, so the
quest that comes of it is real.
