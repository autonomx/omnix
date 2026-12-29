# Main story: a campaign's grand arc, written act by act as the hero plays

Status: **built, on main since d61c0753d5 (2026-12-09).** Where it stands (reviews, model gates, the finale gate
passed on run 7) is in `../current-state.md`. The plan below is kept as written. The owner decided the shape as Q-91
to Q-95, the details as Q-96 to Q-103, and an expanding story as Q-104 to Q-109, several story threads at once as
Q-110 to Q-114 (Q-94 reversed), and the sample's review as Q-115 to Q-118, and the plan's last review as Q-119 to
Q-122 (roadmap §7). A sample arc for Aurelia is in `main-story-sample-aurelia.md`. The owner approved it as the model
gate's quality benchmark (Q-122). The rule that governs all of it does not change: deterministic code decides what
happens, and the model proposes (roadmap §4, §7).

A campaign can have a main story that starts small and grows into an epic. The hero arrives needing work and a room,
helps find a missing merchant, and only later learns that the merchant carried letters between nobles. The letters
lead to a civil war that someone orchestrated, and the war to something far older that the kingdoms were built to
keep down. The world's author, or the player's premise, says where the story is headed. The game master writes each
act when the hero reaches it, from what the hero did, so the story is not fixed in advance and can go where play
takes it. Beside it, other story threads grow from the hero's own play. Some cross the main story, and some never do.

The aim is a living world where epic stories grow from small events, from people who change over time, and from the
hero's decisions. It is not a predefined epic the player is pushed through.

This builds on the game master's story quests (`dynamic-quests.md`): an act is a story quest, with that note's
package, fold, redaction, reveal and endings. What is new is the thread around the acts:
- the direction that holds them together;
- the scope ladder;
- the record of what happened;
- the clock;
- crossings between threads;
- sequels.

## What the player experiences

**At first, nothing says "main story".** Act 1 looks like any quest: a missing merchant, a modest reward, a village
dispute. The hero is nobody in particular. No prophecy names them, and no king needs them.

**The story shows itself when an act reveals a link to an earlier one** (Q-105). The merchant's ledger names the lord
the bandits answered to. From then on the quest log has a **Stories** card for that thread. It shows:
- the thread's title, and as much of its premise as the hero has learned;
- how bold its force is, in words (Quiet, Stirring, Bold, Ascendant), once that force is known;
- the acts so far, each by title and how it ended;
- the current act, and whom to see about it ("Someone at the Hollowmere ferry wants a word").

**The stakes widen as the story goes on**: personal, then local, regional, national, ancient, epic. A later act can
still be small: the hero goes back to the village to settle the tavern keeper's family quarrel, and the quarrel turns
out to bear on the conspiracy. People from the first hours come back, and they have changed. The tavern keeper the
hero helped rebuild has become an information broker, and the guard who once fined them now commands a garrison.
They remember the hero from when the hero couldn't afford a room.

**The hero is free to go their own way.** While an act sits untouched, the story's force moves without them, and its
moves stay in the world: a trader stops trading, a person disappears, prices rise. The next act is written from that worse
position. Once the main story has grown to national stakes, its force can win if left alone long enough. The thread
then ends lost, with lasting changes to the world but without the hero's death.

**Other threads run beside it** (section 7). The hero's conversations, promises and discoveries can grow into stories
of their own, with their own acts and their own rising scope. They are not the main story. Some cross it through a
shared person, place or faction, some stay independent, and some end without the hero ever learning what they
meant.

When the main story ends, won or lost, the game master can offer a sequel built from how it ended.

## Owner decisions

| ID | Decision |
|----|----------|
| Q-91 | The world's author starts the arc (World Forge, or a bundle's main story). Optionally, the player writes a premise in the create-campaign wizard. |
| Q-92 | Fully open: the game master decides what the story is as it goes. No act after the opening and no ending is written in advance. Less predictable is wanted. |
| Q-93 | The force advances on a clock and can win; a setting sets how fast, and "Waits" stops it. |
| Q-94 | One arc at a time per campaign; when it ends, an optional sequel built from how it ended. **Changed 2026-12-08:** several story threads at once (section 7); one main thread, and sequels to it. |
| Q-95 | The arc sometimes pulls in the hero's other stories, never a story that began with the hero's own pledge. |

## Rules (deterministic; the model proposes, code decides)

### 1. Where an arc comes from (Q-91)

**The author's arc.** A world may carry one main story, saved in its metadata under `main_story`, a key only its
routes write. As with `director_stories` (`genesis/worlds/author_stories.py`), it is not in the canon, so no lore,
Hermes view, player view or other prompt reads it. The one reader is the arc writer's prompt (section 3), which gets
all of it. It holds:
- `title`, `premise` and `question` (the central question: "Who is draining the salt roads, and can they be
  stopped?"). They are hidden from the player until acts reveal them (Q-105).
- `force`: a faction, person or pressure of the world, by id, and what it wants: its public `aims` and its
  `hidden_aims`. The force itself is always hidden until an act reveals it (Q-105), so there is no flag for that.
- `opening`: optionally, the world's quests that open the arc, by id. They are the arc's **prologue**, not acts. They
  play as authored. They have no scope, count toward no limit and run no clock. An authored quest has no endings, so
  the record keeps each one's status (completed, failed, open) and the facts it set, as the prologue. The game master's act 1 is written when the last of them ends, however it ends, or 7 campaign
  days after the campaign starts, whichever comes first. A prologue quest still open then stays an ordinary quest.
- `openings`, optional: each opening's own way in (Q-144), a map from a scenario's id to the quests that are its
  prologue in place of `opening`, at most 12 openings (the first 12 by id). World Forge's form does not edit them, so
  a quest the world no longer has is dropped, not refused, and a stale entry never blocks the form or the launch (the
  author is not warned; the next save stores the cleaned map). The
  launch picks the campaign's own (`arc/setup.for_opening`) by the scenario's id: an import rewrites the keys with
  its scenarios' ids, and a lore opening's scenario qualified by the world on a second import
  (`scenario:<world>:<opening>`, the launching world's own id segment) also matches its key `scenario:<opening>`; an authored scenario sharing the slug never does. The thread stores the opening it began
  with. An opening not in the map starts on `opening`.
- `epic_facts`, optional: the world-level facts the author allows an Epic act to set (`gate_fate` in Aurelia), for
  the scope table (section 2b).
- `tone`, optional: a short line about the arc's feel ("slow-burning, political, few fights").

An author writes it on World Forge's Stories page, beside the stories of `director-quests.md`. A bundle carries it in
its world metadata, so it travels with the world and in the community catalog. A world with no `main_story` has no
arc, unless the player writes a premise.

**The player's premise.** The create-campaign wizard gains an optional field, *Main story*, up to 1,000 characters.
The player writes only the premise, a sentence or two such as "the story revolves around the return of the demon
king, and the hero is summoned to fight him", and the AI writes the rest (Q-96, owner 2026-12-08). The premise is
untrusted text in the prompt, as world text is: a wish about the story, never a rule.

**A premise says where the story ends up, not where it starts** (Q-108). The demon king's return is the truth of
the Ancient and Epic tiers. Act 1 still starts with someone who needs 20 silver for their rent. If the summoning is
how the hero arrives, nobody knows why yet, the hero included. The same holds for an author's arc: its premise and
question are its destination, and they come to light tier by tier (Q-105).

The game master's first call (`gm_arc_start`) takes the premise and the world's public canon and writes:
- the throughline: a title, the premise as the player will read it, and the central question;
- the force (its public and hidden aims);
- the tone;
- act 1.

The force must be one of the world's factions, people or pressures, or a new person (Q-87: the game master invents
people, never factions or creatures). The force's fighters come from the world's bestiary. So in Aurelia, "the
demon king" is a new person: perhaps a claimant rising among the Ashen Remnant's deserters, or the thing the Glass
Wights answer to. His armies are Glass Wights and the creatures the world already has. A premise that does not fit the
world's genre (a demon king in Vesper-9's city) is adapted to it: the world's nearest equivalent, told in the
world's own terms.

- In a world with no arc, the premise is where the arc starts.
- In a world with an arc, the premise replaces it (Q-96). The arc starts from the premise as in a world with none.
  The author's opening quests stay ordinary world quests, and an act may still draw on them, as on any canon.

**When it starts.** A main thread is set up when the campaign is created, before its first save, as the author's
stories are (Q-35). The other way a main thread begins is as a sequel to the campaign's own main thread (section 6).
Every thread starts with `ArcStarted` and its source: `author`, `premise` or `sequel` for a main thread, and
`grown`, `pledge` or `director` for a side thread (section 7).
- An author's arc starts with its throughline. The job that writes act 1 is queued as the prologue rule says above.
- A premise arc starts `forming`, holding only the premise. The first call's `gm_arc_start` folds the throughline and
  act 1 together (`ArcFormed`), and the arc is `running` from then on. If the call fails, it stalls as an act job
  does (section 3). Nothing is shown to the player meanwhile, since act 1 is not yet linked (Q-105).

**The opening's own story seeds do not undo the small start** (Q-118). A world's opening puts quests in the log at
the start: its intro quests, and the quests its story seeds lead to (`opening_quests`,
`genesis/worlds/published_world_setup.py`). Aurelia's three openings seed:
- the finale (Gateborn);
- the phone that rings from Earth (Gateborn);
- a princess who needs the hero's Earth knowledge (Guild Initiation);
- a general who asks the hero to witness his vow (Guild Initiation, Moonroot Expedition);
- a memory plague in the wells (Moonroot Expedition).

Each makes the hero important in the first hour. So while a main thread runs:
- **What still opens:** the opening's intro quests, the arc's `opening` quests, and a seed the player picked
  themselves (the classic new game's hook).
- **What does not:** the opening's other seed quests are not put in the log. They stay world quests that their givers
  can offer in play, as any quest in the world can be. An act may also lean on them.
- **A seed quest with no giver** (Aurelia's *Voices in the Phone*) cannot be offered by anyone. It is withheld, not
  removed, and comes as an event: the phone rings. Precisely:
  1. The main thread's act 1 ends, however it ends.
  2. From the next turn on, the first turn that finds the hero at one of the quest's places offers it. A hero already
     there when act 1 ends gets it on the next turn, without leaving and coming back.
  3. It is offered once.

  So it still comes, but after the first small story, not in the first hour.
- **The finale's seed** stays held back (Q-102).

### 2. The throughline and the record

The game master decides what the story is (Q-92). Three things keep it one story and not a string of unrelated
quests:

- **The throughline is fixed for the arc:** its title, premise, question and force. Every act is written toward it.
  The hero learns it piece by piece (Q-105). The **parts** a thread can reveal are:
  - `link`: the first connection, written by the act that makes it as a one-line working premise ("Someone is taking
    the March's carts in the crown's name");
  - `title`;
  - `premise`;
  - `question`;
  - `force` (its name and public aims; hidden aims are never revealed as such).

  The thread's `revealed` list says which parts the hero knows, and only those reach the player view, the card and
  the narrator.
- **Reveals belong to ways.** A way of an act may carry `reveals: [parts]`. When the hero takes that way,
  `rules/arc.py` emits `ArcRevealed` for each part, reacting to the quest rule's `QuestStepCompleted` (State section),
  and the way's `told` line is where the hero learns it. An act names its link this way too.
- **Unrevealed parts stay out of the text.** As the secret check keeps a keeper's truth out of every line but the
  reveal stage's (`dynamic-quests.md` §3), a throughline check keeps unrevealed names out of an act's text. The fold
  refuses an act if any text other than a revealing way's `told` contains:
  - the thread's `title`, while it is unrevealed;
  - the force's name (a faction's or person's display name, or a new person's name), and a faction force's leader
    (the canon's `leader`: "Archon Malrec" and "Malrec"), while `force` is unrevealed.

  A name matches as a whole phrase, case ignored, at word boundaries: "the Glass Synod" is caught, "glass beads" and
  "glass-buttoned" are not. A single-word name matches only that word, as written and capitalised: "Stone" is
  caught, "the old stone bridge" is not (as built, 2026-12-08). The premise, the question and the force's
  hidden aims are sentences, not names, so no text match can police them. The prompt forbids them before their reveal
  (the aims always), and the quality gate's judge scores any act that gives one away.
- **Every act from act 2 on is tied to the story** (`ties_to_the_story`). The fold refuses an act whose cast,
  opposition, places or facts include neither:
  - the force or one of its people or places, nor
  - a person, place or fact from an earlier act of this thread.

  A force's place is its polity's seat. The act writer reads every person and place that ties, by id and name
  (`THREAD.ties`, from `acts.story_ties`), and a refusal names a few of them. Before the Hollowmere playthrough
  (2026-12-28) the seat did not count and the writer was told nothing, so act 2 was refused twice and the story stood
  still.

  Act 1 is exempt. It is a small story whose link the game master plants as a loose end, and reveals later.
- **A working title until the real one is revealed** (Q-116). When a thread's card first appears (the `link` is
  revealed), it carries the title of the act that revealed it ("Carts to Nowhere") and the link's working premise. When
  a way reveals the throughline's `title` ("The Meridian Tithe"), the card takes it (`ArcRetitled`), and the old title
  stays in `title_history`; the card shows it as an earlier revelation. A side thread works the same way. The retitle
  is never a bare rename: it happens on the turn the revealing way is taken, and that way's told line is the
  revelation that explains it.
- **The record** (`arc.record`) is what has happened, kept by code:
  - each act's title, scope, the ways the hero took (by label), the ending taken, and the facts it set;
  - the force's moves (section 4);
  - each crossing with another thread, and each woven story's ending (section 5, section 7);
  - each recurring person's line: what they were, did and became in each act (section 2a);
  - the game master's own **loose ends**: up to 3 open questions each act leaves for later ("the ferryman lied about
    the manifest"). They are written by the act and private to the arc writer.

  The arc writer gets the whole record. Past 8 entries, the older ones keep only their titles and endings, so the
  prompt stays bounded. Recurring people's lines are kept whole, because they carry the continuity.
- **The public part of the record** is what the hero saw happen:
  - each act's title, scope, the ways taken and the ending (its title and told line);
  - the force's moves as the rumour or news they were folded as;
  - recurring people's lines;
  - crossings and merges.

  It never holds the loose ends, an act's hidden truth, a way's `sets` or `on_failure` facts, the ground, or the
  unrevealed parts of the throughline. A crossing or merge with a thread that is still hidden stays out of the
  player's view of the public record until that thread is revealed, so a revealed card never betrays a hidden thread.
  Who sees what:

  | Reader | Sees |
  |--------|------|
  | The player (card, log, narrator) | a revealed thread's revealed parts and public record; nothing of a hidden thread |
  | Another thread's act writer, and a weaving story's writer | every unresolved thread's public record, revealed or not, with its id, scope and its facts' names (`arc:<thread>:<name>`), and a dormant thread's `dormant_until`, so that a crossing can wake it; never its unrevealed parts, notes or ground |
  | The thread's own act and move writers | its whole record, notes included |

### 2a. People who come back changed (Q-109)

The game master is asked to bring back people and places from earlier acts. It is not required in every act. When it
brings someone back, their circumstances, motives, relationships or importance should have moved with what has
happened in the world. The tavern keeper the hero helped in act 1 hears about suspicious travellers in act 2, belongs
to a merchant network in act 3, is courted by factions in act 4, and in the last act must decide whether to risk
everything for the hero.

Code can check that someone came back with something new, though not that it is meaningful. So:
- **Who counts as a person of an earlier act:** anyone an earlier act's package named by id, as its giver, keeper,
  one of its people, its opposition, or a person a way's condition reads (a `talk`, `give` or check target). A
  person only mentioned in told text is not one. An act's **cast** is the same set for the act being written.
- **A returning person must carry a change.** A person of an earlier act who is in this act's cast must have at least
  one of these in the package. Each is a change the package can already make (`dynamic-quests.md` §3):
  - a new goal (`GoalAdded`);
  - new knowledge or a secret (`KnowledgeAdded`, `SecretAdded`);
  - a fact effect on their whereabouts or standing (`FactEffectsAdded`);
  - a beat of a goal they hold.

  If none of these is present, the fold refuses the act. Someone who is merely mentioned is not checked. A changed
  title or role, as such, is not a change type: the package expresses it as a goal or as knowledge ("Pell speaks for
  the carters now").
- **Their line in the record.** The act names what each returning person has become (`returning: {person: line}`).
  The line is checked like the act's other texts (no secret, no unrevealed name). It is recorded (`ArcRecorded`,
  kind `person`) when the act ends, so the card does not show it before the hero meets them.
- **The change may ride with the line** (after the 2026-12-09 finale gate, where the writer gave the companion giver
  a line and no change, act after act): `returning: {person: {"line", "knows", "topics"}}`. Its `knows` is what
  they know now; the fold adds it as their knowledge row (checked as any other) unless the act already gives them
  one. The line alone is still no change. A bare line (`{person: line}`) is read as before.
- **Whether the change is meaningful** is measured by the quality gate's judge, across a run of acts (Gates).
- **Their memory carries it.** People's memory (`memory.md`, Q-68 to Q-75) already keeps what the hero confided,
  promised and did, so the tavern keeper remembers the hero from when they couldn't afford a room.

### 2b. The scope ladder (Q-104, Q-106)

Each act has a **scope**: Personal, Local, Regional, National, Ancient or Epic. The thread has an **established
scope**, the highest any of its acts has reached.

- **Act 1** of an author's or a premise's main thread is Personal or Local. A sequel's act 1 starts at the old
  thread's established scope, or one tier below (section 6). A grown thread's act 1 is the finished story, at Personal
  or Local, as the growth proposal says (section 7).
- **The established scope never falls, and rises at most one tier an act.** A Regional thread cannot jump to
  National stakes and then to Ancient in the next act.
- **An act may be smaller than the established scope** when it ties to the larger story: the hero comes back to the
  village for the tavern keeper's family quarrel in the middle of a national war, and the quarrel bears on the war.
  That is not a step back, and the established scope stays where it is.
- **How long each tier lasts is a guideline, not a limit** (Q-106). The prompt gives one to three acts a tier as a
  guide, and tells the writer how many acts the thread has spent at its scope. One story may spend one act at
  Personal and three at Regional; another may linger in regional politics. A great revelation may need more than one act at
  its tier: one to discover it, one to understand what it means now (Q-117).
- **The outer limits** (Q-110). These are the only hard limits. They exist because a fully open writer can wander,
  and nothing but code stops a thread circling one tier for ever.
  - Every thread has at most 20 acts, counted per thread. Act 20 ends it. A main thread's act 20 must be marked
    `finale: true`, and the fold refuses it otherwise.
  - A main thread's finale comes only at Epic scope.
  - **The runway.** Scope rises one tier an act at most, so a main thread must leave itself room to reach Epic by act
    20. When the acts left (counting the one being written) equal the tiers still to climb, every remaining act must
    rise one tier. The fold refuses one that does not. So a main thread at Regional by act 17 climbs National, Ancient
    and Epic in acts 18, 19 and 20. The prompt warns the writer when the acts left are within two of that point, so the
    climb comes from the story and not from the rule. The quality gate reports how often the runway forced a climb.
  - **The runway's invariant.** After every main-thread act folds, the acts left must be at least the tiers still to
    climb. The runway rule keeps this true. `rules/arc.py` also asserts it after every fold, so a bug in the rule
    shows as a refused fold and a test failure, not a thread that cannot end. For example, act 15 at Personal leaves 5
    acts for 5 tiers, and every act from 16 to 20 must climb.
  - Other threads may end at any scope. Act 20 ends them wherever they stand.
- **Scope sets the stakes code allows.** An act's reward is held to the hero's level budget as now. Its scope bounds
  what its endings, fact effects and force moves may change. The fold judges each change by its kind and target, and
  refuses one whose minimum scope is above the act's scope:

  | Change (kind and target) | Lowest scope |
  |--------------------------|--------------|
  | A person's whereabouts (`whereabouts`), regard, goal or knowledge; an item; one seller's prices, trade or free offer (`price`, `closes` or `waive` on a provider) | Personal |
  | A place's line (`place`); a quest of one settlement opened or closed (`quest`); a settlement's people | Local |
  | A region's prices (`price` on a region); a pressure moved by up to 10 (`pressure`, new) | Regional |
  | A faction's standing (`standing`); a pressure moved by more than 10; a faction's leader (the canon's `leader`), their whereabouts or fate | National |
  | Knowledge added on the world's history or cosmology topics; a creature of the bestiary's highest threat in the act | Ancient |
  | A fact in the author's `epic_facts` (the Gate's fate), by the main thread's finale only (Q-119) | Epic |

  Each row names the fact-effect kind that makes the change (`rules/consequences.py`). Every kind already exists
  except `pressure`, which the State section adds. Roads and routes have no kind, so no act or move closes a road;
  a closed way is told as a place's line or a seller who no longer trades.

  An act cannot topple a kingdom at Local scope: a faction leader's fate is National. A world without `epic_facts`
  lets Epic acts change what Ancient allows, at Epic stakes in the telling.

  **A fact is judged by what reads it.** Setting a fact is Personal on its own. But a fact may set off fact effects,
  the package's own or the world's (Aurelia's canon moves the crown's standing by 30 when `engine_fate` is
  `repaired`). So the fold finds every fact effect, the package's and the world's, whose `when` the act's facts could
  satisfy, and judges the fact at the highest scope among those effects' changes. A Personal act cannot set a fact the
  world answers with a National change.

**How a thread ends.** The act writer marks an act `finale: true` when the story is ready to end, within the outer
limits, and the finale's endings end the thread.

### 3. An act

An act is a story quest (`dynamic-quests.md` §2 to §5) with `arc: {id, act}`. It has one chapter: the arc is the
series, so an act does not use the story quest's chapters.

- **The job.** After the turn on which an act ends, or the arc starts, a job writes the next act with its own prompt
  template, `rpg.game_master.arc_act`. It uses the story job's model, effort, connection and time limit
  (`narration/game_master/story_call.py`, 240 s; it was 120 s until the Hollowmere playtest, whose third act took
  longer). A first call that fails is made once more in the same job.
- **Its key is bound to the timeline.** The key is `rpg.game_master:arc:{thread_id}:act:{n}:{revision}`, where
  `revision` is the state revision of the turn that queued it. The proposal carries it, and the fold refuses one
  whose revision is not in the current timeline. This is the `lead_id` rule (`dynamic-quests.md` §1): a job still
  running when its turn is undone cannot fold into the new timeline, even though "act n" is still the next number
  there. The move, sequel, start and grow jobs are bound the same way.
- **Its context:**
  - the throughline, and which parts of it the hero knows;
  - the record and the loose ends;
  - the established scope, the acts spent at it, and the tier guideline;
  - the other threads' public records (section 7), so crossings are possible;
  - the public canon (`for_the_model`: no world-authored secret);
  - standing directions (`game-master-directions.md`), since a direction may be about the main story;
  - the hero's level and budgets.

  Its standing instructions carry the storytelling the owner approved with the sample (Q-122):
  - the scope ladder is a limit, not a demand: an act need not be more dramatic than the one before it;
  - no other story has to be pulled into this one;
  - the hero has no special importance until their actions have earned it on the page;
  - keep the contrast between the ordinary beginning and the extraordinary end. The people met when the hero was
    nobody stay in the story, and the end comes back to them.

  Its result is a proposal of a new kind, `gm_arc_act`, which the next turn folds in.
- **The fold** is the story package's (`dynamic-quests.md` §3), with every check. It adds:
  - `ties_to_the_story` (section 2);
  - a returning person carries a change (section 2a);
  - the scope rules, and what the scope allows (section 2b);
  - the throughline check (section 2);
  - `act` is the next number, and the proposal's revision is in the timeline;
  - `finale` is allowed (section 2b);
  - creatures come from the world's bestiary only (Q-87). An act may name one of the world's own creatures (not one the game master designed for a region, Q-204), and invents none,
    unlike a story package's one invented creature;
  - **route coherence** (Q-122), a static walk of the act. Every way must be reachable: each item it holds is given
    by a way of an earlier stage or lies at a place; each fact it needs is set by an earlier way, an `on_failure`, a
    beat, or already holds; each person it reads has a whereabouts. Every stage must have a way that can be taken,
    and every ending except the last must have a reachable `when`. Fluent prose does not get an act past this: an act
    whose routes do not connect is refused.

  The act may carry its own hidden truth and keeper, as any story does, and its ways may reveal parts (section 2).
- **Which facts an act may write and read.** A story package's facts are its own: every fact it sets becomes
  `quest:<quest_id>:<name>`, it may read an outside fact only if that fact already holds, and it may not set a value
  that contradicts a fact that holds (`story._Package`). An act keeps all of that, and adds exactly three things:
  - **Thread facts.** A fact named `thread:<name>` in an act is stored as `arc:<thread_id>:<name>`, the thread's own,
    and outlives the act. Any later act of the same thread may read it, and may set it to a new value: a thread's
    story moves on. Thread facts are what a thread's record "holds".
  - **Another thread's facts, only through a crossing.** An act may set, or give a new value to, a thread fact of
    another thread only when its `crosses` names that fact, and the fold then checks the crossing (section 7). This is
    the one way an act changes another thread's state. Reading another thread's fact needs no crossing, but the
    fact must hold, as for any outside fact.
  - **Epic facts, the finale's alone** (Q-119). Only the main thread's finale, an act at Epic scope marked
    `finale: true`, may set a world fact named in the author's `epic_facts`, by its bare name (`gate_fate`), so the
    world's own fact effects answer it. Its endings decide which value. Reaching Epic is not the same as reaching the
    finale: an Epic act that is not the finale, and any side thread's act, is refused if it sets one. No other act
    may write a world fact.

  An act's endings read only facts that the act itself sets, its thread's facts, or outside facts that hold when it
  folds. A fact another thread may set later cannot be read, because the fold could not check it.
- **A way plans one mechanic.** A turn has one mechanic (`session/turn/planning.py`): a persuade or intimidate
  reading plans `check`, not `talk`. So a way cannot need both a `talk` and a check. A check aimed at a person is
  written as a check with that person as its target (`{check: persuade, target: <person>}`), which the package
  already supports. The fold refuses a way that combines `talk` with a check.
- **Two fields a way may carry, new for acts and story quests alike.** Both are needed for a story to fail forward and
  to hand the hero what it needs:
  - **`on_failure: {told, sets}`**, on a way whose condition includes a check. It fires when the turn's
    `CheckResolved` has the band `failure`, its kind and target match the way's check, the way is on the current
    stage, and the way's other conditions hold this turn. Then the quest rule emits the way's `on_failure` facts, and
    its told line becomes part of the turn's outcome. The way is not taken. Where the failure sets every fact that
    another way of the stage sets, that other way is what happened: the stage is done by it, with the failure's own
    line told (since the Hollowmere playtest; a way that `gives` is never taken so). If several ways on the stage match, each
    fires. A repeated failure emits the same facts again, which changes nothing. This is `checks.md`'s fail-forward,
    written into the story. Without it, a failed check in a story changes nothing. The fold checks the facts as it
    checks `sets`. The ending checker counts `on_failure` facts as set, so an ending that needs one can be reached.
  - **`gives: [item]`**, a package item handed to the hero when the way is taken (`ItemAdded`). Without it, a story's
    item can only lie at a place (`story_package.checked_entries` keeps `location_id`). The fold checks that the item is the
    package's own, and that a later way that holds it comes after the way that gives it.

  Check kinds are the engine's own: persuade, intimidate, deceive, sneak, climb, pick_lock, recall_lore, search and
  notice (`rules/checks.py`, `CHECK_KINDS`). A way may not name another.
- **The offer.** As a story quest's: held until its giver is with the hero, then offered. Three differences:
  - the giver must be in the hero's region or at a place the hero knows, so the card (once the link is revealed) or
    the quest log can say whom to see. A hidden place counts only once the hero knows it. The giver is never a
    hidden or secret person, nobody without a name, and never the unrevealed force, its leader, or anyone sharing
    the leader's family name: their name goes on the card. The act writer is shown who qualifies (`GIVERS`, from
    `acts.act_givers`, each marked when the hero has met them). The unrevealed force may still return in an act's
    cast, as the opposition, since the player's record drops it until the force is revealed;
  - **an act held 3 campaign days unoffered is offered by word.** The giver sends for the hero: the act moves to
    `available` with a notice naming whom to see and where, and the clock can run from then. An act is never stuck
    held because the hero never meets its giver;
  - **an act never expires, held or offered.** The one-day expiry of offered story quests (`dynamic-quests.md` §6)
    does not apply. An offered act left alone is neglected, and the clock answers it (section 4).
- **Limits.** Acts do not count toward the 2 active generated quests, the one new quest a day, or the game master's
  daily events. Opposition beats in an act share the stories' allowance (2 a day per story, 4 across all).
- **How an act ends, and what each way of ending does.** Every ending adds the act to the record with the ending
  taken, and queues the next act, except where noted.

  | Status | When | Ending recorded | Ground | Regard |
  |--------|------|-----------------|--------|--------|
  | `completed` | an ending's `when` holds at the last stage | that ending | -2 | the giver's thanks |
  | `failed` | its deadline runs out, or its `fail_when` holds | the first ending whose `when` holds, else the last (no-condition) ending | +2 | the giver -10, as now |
  | `abandoned` | the player abandons it in the log | the last (no-condition) ending | +2 | the giver -10 |
  | `expired`, closed | a fact effect closes it while held or offered | none (recorded as an interruption) | 0 | none; a replacement act is queued (Q-120) |
  | `failed`, by the force | the main thread is lost at ground 10 | the loss (section 4) | none | none; no next act is queued |
  | `expired`, by fading | its thread fades (section 7) | none | none | none; no next act is queued |

  Closing uses the existing status `expired`, with the reason in the record, so no new quest status is needed.

  **A closed act is replaced, never left dangling** (Q-120). Other stories change the world, and an act may stop
  making sense: the authorities shut down the smuggling ring the act was about.
  - **Only a held or offered act can be closed.** An act the hero has accepted is theirs. No fact effect closes it,
    and it runs to its own end: its endings, its deadline or its `fail_when`. The same holds for one of the world's
    own quests the hero has taken up: neither an act nor a force's move closes it.
  - **What closes it.** A `quest` fact effect that closes an act changes that act's thread. So it comes only from:
    - an act of the same thread;
    - an act of another thread, through a crossing that names it (section 7);
    - a world fact effect the author wrote.

    A force move never closes an act, its own thread's or another's, so a move cannot bypass the crossing rules.
  - **What follows.** The thread records the interruption (`ArcRecorded`: the act, and the facts that closed it). The
    job writing a replacement is queued at once with the same act number, and the act writer gets the closing facts
    and what they changed. The thread is never left pointing at an expired act. The clock does not run until the
    replacement is offered, as between any two acts.

  An act that fails or is abandoned therefore always records an ending, because a story quest's last ending has no
  condition. **That ending applies:** its facts are set and its fact effects hold, as for a completed act, but no
  reward is paid. It is a loss for that act, not the end of the thread. The deadline runs from when the hero accepts
  the act (`chapter_started_at_minute`), as a story quest's does. An act offered and never accepted has no deadline;
  the clock answers it instead (section 4).
- **If the job fails (stalled).** One rule covers every thread. The job retries once a campaign day. After its first
  failure the thread is `stalled`, and its clock does not run. After 3 failed days, the thread offers **Retry**, and
  for a side thread or a main thread alike **Let it go**, each a turn that takes no time. They appear on the card
  if the thread is revealed. Otherwise they appear in the Game Master panel, as "a story waits on the game master",
  with nothing more said. (As built, 2026-12-08: that bare card sits among the Stories cards above the quest log,
  with no title or record. A hidden main thread's sequel offer shows there too, with Begin and Decline.) A success returns the thread to `running` (`ArcResumed`). Let it go ends the thread
  `faded` with the reason `let_go`. For a main thread, that also means no sequel.

**Since the Vesper-9 playtest (2026-12-22):**

- A stage that asks only for facts an earlier stage set is refused, since the act would finish itself.
- **Try again** on a stalled story is offered once: it is gone while the act is being written, and comes back only if
  the new try fails too. A second press used to throw the work away.

**Since the Hollowmere playtest (2026-12-28):** an act or a premise's first call is checked by the writer's own job
before it is proposed (`arc_call._mended`, which tries the same fold the next turn will). A refused draft is asked
again at once, with the draft and the checks' reason (`PREVIOUS`), three drafts in all. The thread stalls only when
the third is refused too, or a call fails. Before this, each small slip in an otherwise good act (a price left off
an item, a person from outside the story) cost the story a campaign day.

### 4. The clock (Q-93)

The force has **ground**, `arc.ground`, from 0 to 10. The clock is the arc's own and is not a world pressure: the
world contains its own pressures after they escalate (Q-10), and that would stop an arc's force. A force move may
still raise a pressure.

- **Gaining ground.** While an act is open (`available`, `active` or `inactive`) and no stage of it has completed in
  the pace's interval, the force gains 1. Pace is a setting, **Story pace**, for every thread:
  - Waits: never;
  - Slow: every 3 campaign days;
  - Normal (default): every 2;
  - Fast: every day.

  Changing it is a turn, as every setting is (Q-47). As with every setting in hardcore, it can only be made harder
  there: only a faster pace than the current one is offered. The clock belongs to `rules/arc.py`, whose daily step
  the world tick calls, as it calls the routines' (`session/turn/world_tick.py`). "No stage completed in the
  interval" reads the act's `last_progress_minute`. `rules/arc.py` stamps it (`ArcProgressed`) when it sees the quest
  rule's `QuestStepCompleted` for the act. The quest rule never writes the `arc` section (State section). The
  intervals are first values for the balance simulation to tune.
- **Losing ground.** As in the table of section 3: an act completed -2, failed or abandoned +2. A woven story
  completed: -1. An act's endings may also set the thread's ground, within 0 to 10 and the cap below.
- **What the player sees.** The card's word: Quiet (0-2), Stirring (3-5), Bold (6-8), Ascendant (9). Never the number.
  Before the force is revealed, no word is shown.
- **The force moves.** When ground reaches 3, 6 or 9 for the first time in the thread, the force makes a move. Each
  threshold fires once per thread (`moves_fired`): ground that falls below and rises again does not fire it twice. A job, `rpg.game_master.arc_move`,
  proposes one (`gm_arc_move`). A move is a fact the force sets, with fact effects of the kinds the scope table names
  (`rules/consequences.py`, plus the new `pressure`), and a rumour of it:
  - prices raised, at a seller or across a region (`price`), or a seller who stops trading (`closes`);
  - a place's line changed (`place`);
  - a person's whereabouts (`whereabouts`), as the direction call's `gm_move_person` moves people;
  - a pressure raised (`pressure`);
  - an ordinary quest closed to the hero (`quest`; never an act, Q-120, nor one the hero has taken up).

  The proposal has every existing check, stays within what the thread's established scope allows (section 2b), and
  never moves a protected person or touches the hero. Folded in, the move
  goes into the record, and the next act is written from it.
- **Consequences accumulate** (Q-107). Every move stays in the world and in the record, and later acts are written
  from it. Ignoring the missing merchant gets him found dead, and the conspiracy goes on without the hero.
- **The force wins only at national stakes or above** (Q-107). Below National, ground stops at 8 (Bold): the force
  keeps moving and its moves keep piling up, but it cannot win a thread still at Personal, Local or Regional scope.
  From National up, ground 10 ends the thread lost. The act writer's last call writes the loss: its fact effects are
  lasting, and the hero learns of it as news. The open act becomes `failed` (no regard lost: the hero was not its
  cause alone). Other threads' forces never win their whole thread by the clock (Q-113, section 7), though they can
  win their objectives along the way.
- **Between acts,** while the next act is being written or is held before its offer, the clock does not run.

### 5. Weaving the hero's other stories in (Q-95)

- **Which stories.** Only a story quest from a *reveal* lead (`dynamic-quests.md` §1) can be woven. Never:
  - a story from a pledge;
  - a director quest the player wrote (Q-100);
  - an author's story;
  - an act itself.
- **How often.** When a thread is running and not stalled, a seeded roll named `rpg.arc.weave` decides, at 1 in 3.
  With several threads, the roll picks which one, by the same seeded roll.
- **How.** A woven story's job also gets that thread's throughline and the record's public part, and is asked to tie
  in. The fold marks it woven (`ArcWoven`) only if it passes `ties_to_the_story`. Otherwise it folds as an ordinary
  story, so a failed weave costs the player nothing.
- **What it does.** A woven story's ending goes into the record. Completing it pushes the force back by 1.
- **Woven or grown, never both** (Q-121). A story marked woven belongs to that thread, and its loose ends are that
  thread's. It is never proposed for growth into a thread of its own (section 7), so the same events never have two
  owners. A story whose weave did not happen stays free to grow.

### 6. Sequels (Q-94)

When the main thread ends (resolved by a finale, whatever its ending, or lost at 10 ground), the game master
proposes a sequel from how it ended (`gm_arc_sequel`): a full throughline, kept hidden like any other (Q-105), and
a one-line **offer** written only from what the hero already knows ("The Tithe is signed, but the carters of the
March have not stopped refusing"). The ended thread's card shows the offer, with Begin and Decline, each a turn. The
ended thread keeps its status (`resolved` or `lost`), and the offer lives in its own field (`sequel: {offered,
answered}`).
- **Begin** starts the sequel as the new main thread, with source `sequel`. Its act 1 is written at the old thread's
  established scope or one tier below, not at Personal again: the hero is no longer nobody. A sequel's finale still
  needs Epic, and comes no sooner than its act 3, so a sequel begun at Epic is a story and not a single scene.
- **Decline** leaves the campaign without a main thread, and its other threads go on.

### 7. Several story threads at once (Q-94 changed; Q-110 to Q-114)

Not every story revolves around one villain, and not every story converges. A campaign keeps several threads, each an
arc as described above (sections 2 to 5).

**Each thread stands on its own.** It has its own:
- throughline and central question;
- force and its objectives;
- scope and progression (with Q-110's limits);
- clock and consequences;
- recurring people;
- record and loose ends;
- resolution, and what a sequel might follow from it.

Each thread's writer sees the other threads' public records so that a crossing is possible. The prompt says it has no
obligation to use them, and the quality gate's judge scores connections that look manufactured. The world should feel
like this: the player spends 40 hours on a merchant conspiracy while a tavern keeper builds his network and an
excavation uncovers something old. Two of these meet, and the third goes on alone. Sixty hours later the player learns
what the excavation was about, or never does.

**Kinds of thread.**
- **The main thread** is the one the author's arc or the player's premise starts. There is at most one. Its finale
  waits for Epic scope (Q-110), and sequels follow it (section 6).
- **Grown threads** come from play (Q-112). When a finished story quest (`dynamic-quests.md`) leaves a loose end worth
  more, the game master may propose continuing it as a thread (`gm_thread_grow`). Only story quests grow, not acts: an
  act's loose ends belong to its own thread. A woven story does not grow either: it already belongs to a thread
  (Q-121). The growth job is queued when the story ends. It writes:
  - a full throughline (title, premise, question), hidden as any is (Q-105);
  - a force: a world faction, person or pressure, or a person of the story (Q-87);
  - the finished story's scope, Personal or Local;
  - the thread's first loose ends.

  The story becomes act 1, and the job writing act 2 is queued at once.

  The farmer's missing daughter is found, and she has joined smugglers. The farmer's story ends, but the smugglers go
  on, and a personal promise becomes a regional investigation.

  A grown thread may stay small, climb as far as its story takes it, or end at any scope. This works in any campaign:
  one with no main thread, and one created before this feature (Q-101 bars only the main thread there).
- **The hero's own threads.** A story that began with the hero's pledge, or a director quest the player wrote, may
  grow into a thread. Growing is not weaving: such a story is never woven into another thread (Q-95, Q-100), and its
  thread is never merged with another, in either direction. Other threads may still cross it. Tests cover growing,
  weaving and merging separately for these.

**How many at once** (Q-111): the main thread and at most two others.
- Every unresolved thread holds a slot: forming, hidden (not yet revealed), running, stalled and dormant ones alike.
- A resolved, lost, merged or faded thread frees its slot.

**Stalled, neglected and dormant are different things** (Q-115). A model failure must never cost the player a story.
Only the player's own choices, or the story's own logic, may let a thread fade.
- **Stalled (a technical failure).** The game master failed to write the next act. Section 3's rule holds for every
  thread: a daily retry, the clock still, and Retry and Let it go after 3 failed days. A stalled thread never fades
  by itself. Only the player's Let it go ends it.
- **Neglected (the player's choice).** An act is offered or taken, and the hero leaves it untouched while doing other
  things. The clock runs as usual, and the force's moves pile up in the world. A side thread whose ground has stood at
  8 (`at_cap_since`) for 14 campaign days, with no stage of its act completed (`last_progress_minute`), **fades** with
  the reason `neglected`. Its open act becomes `expired`. A revealed thread's card says the story moved on without the
  hero. A hidden thread simply ends, and the hero never knew it was a thread. Its slot is freed, and the moves it made
  stay in the world. A main thread is never neglected away: from National scope it can be lost, and below National it
  waits at 8.
- **Dormant (the story waiting).** The game master may end an act by putting the thread to sleep until something
  happens. The act names the condition (`dormant_until`), which must be one the rules already judge. It may name
  something that does not exist yet, since it waits for it:
  - a world fact holds, with a given value;
  - a thread fact of any thread holds (`arc:<thread>:<name>`), set by whichever act sets it;
  - a pressure has escalated (its severity is at or above its escalation threshold);
  - the hero reaches a place;
  - a person is at a place (their whereabouts).

  A dormant thread holds its slot, its clock does not run, and its card (if revealed) says it is waiting, without
  saying for what. Dormancy also stops the neglect count: `at_cap_since` is cleared when the thread falls asleep, and
  neglect starts counting again only from when it wakes and its ground next stands at 8. When the condition holds, the next act is written (`ArcWoke`).
  - A **side thread** unwoken 30 campaign days after `dormant_since` fades with the reason `dormant_expired`.
  - A **main thread** never fades this way. After 30 days, the next act is written anyway, from the record.
- **When every slot is full,** a story that could grow stays an ordinary finished story. Its growth is kept as a
  **candidate**: the story's id, its loose end, its ending and `kept_at_minute`. The arc section keeps the 3 newest
  candidates. When a slot frees, the game master is asked about the candidates, newest first. Code drops a candidate
  whose people or places no longer exist, or whose `kept_at_minute` is more than 30 campaign days ago.

**When a grown thread shows itself** (Q-105 applies):
- An ordinary grown thread stays hidden until its next act reveals why the old story was part of something larger.
- A thread grown from the hero's own pledge or director quest shows its card at once, since the hero chose to carry
  it on.

**How a thread ends.** Endings say what happened to the story, kept apart from the clock:
- **resolved:** a finale's ending was reached. It may be a bitter one: the hero failed to save someone, and the
  ending records that (`ending` and its told line). Act 20 ends a side thread `resolved` with the ending its facts
  select, as a story quest's last chapter does.
- **lost:** the main thread's force won on the clock (section 4). Only the main thread can end this way.
- **merged:** the thread became part of another (below).
- **faded:** a thread the hero let go (main or side), or a side thread neglected or asleep past its time (above), with
  the reason.

**Side threads' forces can win their objectives, not the thread** (Q-113). A side thread's antagonist can kidnap
someone, take a village, destroy evidence or carry a political aim. These are opposition beats and force moves, and
they stay in the world. The clock cannot end the thread in the antagonist's favour: a side thread's ground stops at
8. Only the main thread can be lost to its clock.

**Crossings** (Q-114). Threads meet through what they share: a person, a place, a faction, a fact, history, or the
hero's decisions. A crossing must be a causal connection, not the mere reuse of someone.
- **What counts.** An act of thread A crosses thread B only when the act's package changes something in B's record:
  - it sets one of B's thread facts, or gives it a new value (section 3, the one way an act writes another thread's
    facts);
  - it works toward the condition B sleeps on (`dormant_until`): it sets that fact, moves that pressure the way the
    condition needs, or moves that person;
  - it changes one of B's people (a person of one of B's acts, section 2a) by a change of section 2a;
  - it changes one of B's places by a fact effect on that place (`place`, its line).

  A new fact that only A's thread reads is not a crossing. The act names the crossing (`crosses: {thread, through,
  changes}`), and the fold checks that each named change is in the package and touches B's record as above. A
  `crosses` that names a change the package doesn't make, or one that touches nothing of B's, is refused. A thread's
  facts can be changed by another thread only this way.
- **When it is recorded.** Most crossings are recorded when the act folds. One working toward a dormant condition is
  recorded only when it wakes B. A fact effect applies when its facts come to hold, not at fold, and the condition may
  be met by something else entirely: a pressure can escalate on its own. So the fold checks only that the change moves
  toward the condition. When B wakes, `rules/arc.py` records the crossing with the act whose effect last moved it
  there, if one did. If the pressure escalated by itself, B wakes and no crossing is recorded.
- **What does not count.** A merchant who appears in both threads but whose part in B is untouched is not a crossing,
  and nothing is recorded. If the merchant is secretly carrying weapons for B's resistance, and A's act uncovers or
  changes that, it is a crossing.
- **The record** (`ArcCrossed`, in both threads): both thread ids, what they share, the act that made the connection,
  and what changed in each.
- **No obligation.** No thread is ever required to meet another, and the game master never has to make them
  converge.

**Merging** (Q-114). Two threads may become one only when they have truly become one storyline.
- The merging act is an act of the surviving thread. It ends the other thread's open act (`expired`) and continues
  its story. It counts toward the survivor's 20 acts and runway. The game master proposes it, and the fold decides.
- **The main thread keeps its identity.** A side thread merges into the main thread, never the other way round, so
  sequels still follow the main thread.
- **Two side threads may merge.** The older one survives.
- **Both histories are kept.** The merged thread's record is kept whole, under its own id and marked `merged_into`.
  The surviving thread's record gains a merge entry. Nothing either thread did is erased.
- **Scope holds.** A merge counts as an act of the surviving thread, so its established scope rises at most one tier.
  Two threads more than one tier apart cannot merge. They may cross and stay separate.
- **The hero's own threads never merge**, in either direction.

**The log** shows each revealed thread as its own card under Stories, the main thread first. A resolved, lost, merged
or faded thread moves to the log's archive with its acts and ending.

Some threads end without the hero ever learning what they meant: a thread's unrevealed parts stay hidden when it
ends, and nothing tells the hero what they missed.

## State it changes (StateChange types)

- **One writer of the `arc` section: the `rules/arc/` package** (written `rules/arc.py` elsewhere in this note). Its
  modules: `threads.py` (readers and limits), `setup.py` (the campaign's creation, Q-118's held seeds), `acts.py`
  (an act's checks and fold, the scope ladder, crossings, merges), `turn.py` (the consequence step), `clock.py` (the
  daily step, the ground and the moves), `growth.py` (weaving, growing a thread, candidates), `choices.py` (the
  player's choices and the sequel) and `view.py` (what leaves the server). It owns the arc in three roles, each
  registered in `src/tests/unit/rpg/test_mechanic_owners.py`:
  - a mechanic, `story_arc`, in `PipelineMechanic`, with rows in `MECHANIC_OWNERS` and `CHANGE_WRITES`, for the
    player's own arc turns (Retry, Let it go, Begin, Decline). Story pace is a campaign setting: `rules/settings.py`
    owns it, as it owns every setting, and `rules/arc.py` reads it;
  - a consequence owner (`CONSEQUENCE_OWNERS`): it reads the quest rule's `QuestStepCompleted` and `QuestStatusChanged`
    for an act, and emits `ArcProgressed`, `ArcRevealed` (from the way's `reveals`), `ArcRecorded`,
    `ArcGroundChanged` and the next act's job;
  - a tick owner (`TICK_OWNERS`), for the clock, dormancy and fading at the daily step.

  The quest rule keeps writing the quest log and facts only (including thread facts, `arc:<thread>:<name>`, which are
  facts, not the `arc` section). Proposal folds go through `FOLD_IN_OWNERS`, as below.
- **A new section,** `arc` (`foundation/state/sections.py`, `access.py`), holding `threads`, a list, and
  `candidates`, the newest 3 growths waiting for a slot (section 7). Each thread holds:
  - `id`, `main` (true for at most one), `source` (`author`, `premise`, `sequel`, `grown`, `pledge`, `director`);
  - `status` (`forming`, `running`, `stalled`, `dormant`, `resolved`, `lost`, `merged`, `faded`);
  - for an ended thread, its `ending`; if merged, `merged_into`; if faded, its reason (`let_go`, `neglected`,
    `dormant_expired`);
  - if dormant, `dormant_until` and `dormant_since`; if stalled, `failed_days`, `stalled_since` and, once the checks
    refused a written act, `refused`: the last three tries' reasons, joined by " | ", each cut to 380 characters.
    The next act or start call is told them as `THREAD.last_refused`; a written act, a resume or the thread's end
    clears them, and a call that failed adds none. A turn's report carries the stall without them, because the
    reasons can name hidden titles and world entries (added after the 2026-12-09 finale gate, where retries asked
    blind repeated the same mistake);
  - `sequel: {offered, answered}` for an ended main thread (section 6);
  - `title_history`: the working titles the card has shown;
  - the throughline (with the link's working premise) and `revealed` (which parts the hero knows);
  - `scope` (established) and each act's scope;
  - `ground`, `moves_fired` (the thresholds already fired) and `at_cap_since` (when ground reached its cap);
  - `record`;
  - `act` (the current act's quest id and number), with `last_progress_minute` (when a stage of it last completed);
  - `notes`: the loose ends, private.

  Each candidate holds the story's id, its loose end, its ending and `kept_at_minute`.
- **Changes:**
  - `ArcStarted {thread_id, source}`, `ArcFormed` (a premise thread's throughline arrives), `ArcActLinked {thread_id,
    quest_id, act, scope}`;
  - `ArcRevealed {thread_id, part}`, `ArcRetitled {thread_id, title}`, `ArcProgressed` (a stage of the act completed,
    stamping `last_progress_minute`);
  - `ArcGroundChanged {thread_id, delta, reason}`, `ArcRecorded` (an act's or a woven story's ending, a force move, a
    recurring person's line);
  - `ArcWoven {thread_id, quest_id}`;
  - `ArcCrossed {thread_ids, through, quest_id, changes}`;
  - `ArcMerged {from, into}`;
  - `ArcCandidateKept`, `ArcCandidateDropped`;
  - `ArcStalled`, `ArcResumed`, `ArcDormant {thread_id, until}`, `ArcWoke`, `ArcFaded {thread_id, reason}`,
    `ArcEnded {thread_id, outcome, ending}`;
  - `ArcSequelOffered`, `ArcSequelAnswered`.

  An act's own contents fold through the story package's existing changes. The way fields `on_failure` and `gives`
  emit `FactSet` and `ItemAdded` through the quest rule, which already owns a way's `sets`. An act's quest row also
  needs no new status: a closed act is `expired` (section 3).
- **Two additions to fact effects** (`rules/consequences.py`), for every fact effect, a world's or a package's:
  - **`pressure: {id, delta}`**, new: a pressure moved, once, when the condition comes to hold. `rules/pressures.py`,
    which owns `PressuresMoved`, reads the holding effects at its step and emits the move with the cause
    `fact_effect`, as it does for the hero's levers today. The world tick's escalation then works as for any move.
    **Provenance:** an effect a package wrote carries its source, the quest id and, for an act, the thread id, and
    `PressuresMoved` carries it in its cause. The pressure keeps the source of its last move. When a dormant thread
    wakes on that pressure, `rules/arc.py` credits the crossing to exactly that act. A world-authored effect has no
    thread, so it credits none.
  - **`waive` gains `days`**, optional: the offer is free each time while the condition holds, for that many days
    after it came to hold. Without `days`, a waive is free once, as today. Act 1 of the Aurelia sample needs it for a
    month's room.

  Both are engine changes, built with step 2 of the build order, and the world's play-section schema accepts them.
- **Proposal kinds:** `gm_arc_act`, `gm_arc_move`, `gm_arc_sequel`, `gm_arc_start` (the premise's first call) and
  `gm_thread_grow` (section 7), each with its `FOLD_IN_OWNERS` row.
- **A new document version** (the next after 26), whose upgrade gives every existing campaign an empty `arc`. A
  running campaign gets no main thread: neither its world's nor one from a premise (Q-101). A main thread begins when
  a campaign is created, or as a sequel to the campaign's own main thread (section 6). A running campaign's stories
  may still grow side threads (Q-112).

## What the narrator is told

- The parts of a thread's throughline the hero knows (`revealed`), and nothing before its link is revealed.
- The force's word (Quiet to Ascendant), once the force is known.
- The current act as a story quest's current stage (`dynamic-quests.md` §4).
- A force move as the rumour or news it was folded as.

Never sent: the loose ends, the unrevealed throughline, the ground number, the force's hidden aims, or a keeper's
truth.

**Redaction.** The redaction of `dynamic-quests.md` §4 applies to acts at every boundary: the player view, the raw
`game` payload, Hermes, the turn response, turn history and rewind previews.
- **The `arc` section** is projected:
  - a revealed thread shows its revealed parts, its card fields and the public part of its record;
  - an unrevealed thread, the candidates, `notes`, ground numbers, `at_cap_since`, `moves_fired` and `dormant_until`
    are removed. This is the player's side. Other threads' writers do see `dormant_until` and the public records of
    hidden threads (section 2's table), since a crossing needs them; prompts are not a player boundary.
- **Thread facts** (`arc:<thread>:<name>`) are redacted as a story's own facts are: the player sees a fact only
  through a told line.
- **A story row's new fields** are removed from the player view along with `told` and `sets`: an act's `arc` link
  (until revealed), `crosses`, `finale`, `dormant_until`, and the ways' `reveals`, `on_failure` and `gives`.
- **`TurnOutcome.applied_changes`** reports these changes by type and ids only:
  - `ArcStarted`, `ArcFormed`, `ArcActLinked` (for a thread not yet revealed);
  - `ArcGroundChanged`, `ArcRecorded`, `ArcCrossed`, `ArcMerged`;
  - `ArcCandidateKept`, `ArcCandidateDropped`, `ArcDormant`, and `ArcFaded` of a hidden thread.

  `ArcRevealed` and `ArcRetitled` are public: they carry what the hero has just learned.

## What the world's author writes

On World Forge's Stories page, a **Main story** section with:
- title, premise and question;
- the force, picked from the world's factions, people and pressures;
- its public aims and its hidden aims (`hidden_aims`);
- the opening quests, picked from the world's quests;
- tone.

Publication checks every id. A world written as lore (Vesper-9) keeps its groups, people and quests among its
entities, and the check reads them there when the world has no authored list. A preview writes act 1 against a trial campaign, as a director story's preview does
(`director-quests.md`, "The preview"), so the author sees what the arc's start becomes. The starter world's quests
tagged `"tier": "main"` are only a label today, and nothing reads it.

**Worlds World Forge makes (Q-98).** The generation writes a main story from its pressure plan, beside the quests it
already plans. It is shown in the wizard's preview, where the player accepts or edits it as part of the world's
approval.

**The bundled worlds (Q-99).** Claude drafts an arc for Aurelia, Vesper-9 and the starter town. Each is reviewed by
the owner before it is published, and reaches new campaigns only, as with Vesper's contract steps (2026-12-05). The
first draft, Aurelia's, is `main-story-sample-aurelia.md`; Vesper-9's and the starter town's are
`main-story-sample-vesper.md` and `main-story-sample-market-road.md`. All three are in their bundles (2026-12-09),
and a playthrough test launches each world and finds its main thread begun.

**An opening already under way (the owner set the demo aside, Q-145, 2026-12-09).** The starter world's demo
starts a level-14 campaign 73 turns in (its scenario's `starting_resources.turn`). Like a campaign already running
(Q-101), it begins no main story, so the demo has none.

**Each opening's own way in (Q-144, owner 2026-12-09).** An opening that is not the arc's own begins the main story
on its own first quest, at its own starting place and tied to the story (`openings` above). Claude drafted them for
the owner's review:
- the starter town: *A Spilled Load* (Market Square, a porter's spilled load and a glowing chip), *The Broken
  Milestone* (Northern Road, riders up the mill spur and handcarts from the quarry), *Dusk at the Quarry* (Old
  Quarry, fresh ruts) and *Runes in the Snow* (Glimmerdeep Pass, a cracked builders' ward); each reports back to
  the town;
- Vesper-9: *A Day for a Bunk* (Black Rain Station, Dex Marlowe's voucher) and *A Shift Nobody Worked* (Tidebreak
  Docks, Juno Rask and a broker's receipt);
- Aurelia: *A Page Cut from the Registry* (the Wayfarers' Guild, Miri and three Earthborn names) and *The Lost
  Scholar's Notes* (the Moonroot Ruins, Elyra and the Loom's list).
Q-118 still holds back each opening's other seeds while the main story runs.

**The finale gate's questions, decided (owner, 2026-12-09).**

- **A companion who travels with the hero.** In four of the six runs, the act writer brought back the companion
  giver from act 1 (Liora) with no new goal, knowledge, secret, whereabouts or standing, and Q-109 refused the act.
  It was the most common first-try refusal. The rule stays (Q-146): a companion who returns needs a change too.
  The returning entry may now carry that change (section 2a), and in run 7 no act was refused for it: the climb
  reached an Epic finale in 13 acts and the judge passed it, finale criteria included
  (`docs/rpg/current-state.md`).
- **A shield the world doesn't have.** A new person's shields may name only world ids or the package's own keys.
  Four of the six runs had an act refused for a shield. Three named a relative that neither the world nor the
  package has (a brother, a sister, a son), and one named an id that doesn't exist. Each time the whole act was
  refused. Now the unknown shield is dropped and the act stands (Q-147).

## Gates

- The RPG unit suites, with new tests for:
  - the clock at each pace;
  - the moves at 3, 6 and 9, the cap at 8 below National, and the loss at 10;
  - `ties_to_the_story`, and a returning person's change;
  - the scope ladder: act 1's scope, one tier an act, a smaller act, what a scope allows;
  - the outer limits;
  - reveals, and a thread hidden until its link is revealed;
  - weaving's roll and exemptions, crossings, merges, growing a thread;
  - redaction of loose ends and unrevealed parts.
- The playthrough suite with a scripted model, using the scenarios below.
- The published-world golden: unchanged in play for worlds without an arc; its diff is only the document version.
  The golden launches Aurelia's Gateborn opening, so once Aurelia's arc is published (Q-99), the golden's opening log
  changes too (Q-118: the seeds no longer enter it), and that diff is explained in the commit that publishes it.
- Model gates, on Sonnet 5.5 at low effort (owner, 2026-12-09: the act writer uses the default chat model, set to
  Sonnet 5.5; Haiku low stayed below the craft target), run by `scripts/rpg_arc_eval.py` on a disposable
  database (measurements in `docs/measurements/rpg-main-story-*.json`):
  - the act writer on a scripted run that climbs from Personal to National (about 8 acts). Its benchmark is the
    Aurelia sample's acts 1 and 2 (Q-122). Act 1 benchmarks natural dialogue, understated storytelling, personal
    stakes, and an ordinary quest made interesting. Act 2 benchmarks investigation, several approaches, returning
    people, conditional progress and failing forward. It measures how many acts fold, how many pass
    `ties_to_the_story`, and how many are refused for route coherence. A judge scores:
    - coherence across acts;
    - whether the stakes widen naturally rather than jump;
    - whether returning people's changes follow from what happened (Q-109);
    - whether the hero was made important too early, and whether their growing influence is earned on the page, act
      by act (Q-117);
    - whether the epic end keeps its emotional ties to the ordinary world of the beginning: the people the hero met
      when they were nobody still matter in the culmination (Q-117);
    - whether the hero knows enough, before the finale, to understand each of its choices (Q-117);
  - the move writer;
  - the premise's first call;
  - growing a thread from a finished story.

  The prompts go into the registry and the prompt golden.

## Scenarios (scripted model, RQ-0.3 suite)

- **Author's arc:** a world with `main_story` and an opening quest. The opening quest plays as the prologue, then act 1
  is written, offered at its giver, and completed. Ground falls by 2. With the prologue still open after 7 days, act 1
  is written anyway.
- **Premise only:** a world without an arc, with a wizard premise. The first call proposes the throughline and act 1,
  and they fold.
- **Ignored:** act 1 is offered and left alone at Normal pace. Ground reaches 3 on day 6, and a move folds as a seller
  who stops trading (`closes`) and a rumour. The next act is written with the move in the record.
- **Lost:** ground reaches 10. The arc ends lost, its fact effects hold, the open act fails, and a sequel is offered.
- **Woven:** a reveal lead with the weave roll succeeding. The story ties to the thread and is marked woven, and its
  ending is recorded.
- **Not woven:** a pledge lead with an arc running is never woven, whatever the roll.
- **Hidden until linked:** act 1 is a missing merchant, and the log shows no story card. Act 2 reveals the link, and
  the card appears with only the revealed parts.
- **Scope:** an act that jumps from Local to National is refused. A Local act in a National thread that ties to the
  story folds, and the established scope stays National. A Local act whose ending topples a ruler is refused.
- **Returning person:** the tavern keeper is in act 3's cast with no change, and the act is refused. With a new goal,
  it folds.
- **Not lost too early:** a Regional thread left alone stops at ground 8 and does not end.
- **Finale bounds:** a main thread's finale at National scope is refused. Act 20 must be a finale.
- **Runway:** a main thread at Regional after act 17 must climb in acts 18, 19 and 20. An act 18 that stays Regional
  is refused.
- **Threads:** a finished story grows into a thread. Its act gives a new value to a thread fact of the main thread,
  named in its `crosses`, and both records hold the crossing. The same change without `crosses` is refused. An act
  that only reuses a person of the main thread, without changing anything of it, records no crossing.
- **Facts an act may write:** an act setting a thread fact of its own thread folds, and a later act of the thread
  reads it. A Regional act setting `gate_fate` (an epic fact) is refused; an Epic act folds, and the world's fact
  effects answer it. An ending reading a fact another thread has not yet set is refused.
- **One mechanic a way:** a way that needs `talk` to Pell and a persuade check is refused. A persuade check with
  Pell as its target folds, and a persuade turn aimed at Pell takes it.
- **Dormant on a pressure:** a side thread sleeps until a pressure escalates. A main act's ending carries a
  `pressure` fact effect raising it, naming the crossing. When the ending's facts hold, `rules/pressures.py` moves the
  pressure past its threshold, the side thread wakes, and both records hold the crossing. In a second run the pressure
  escalates on its own first: the thread wakes, and no crossing is recorded. A `crosses` whose pressure effect lowers
  the pressure is refused.
- **Fact-effect additions:** a world's `pressure` effect moves its pressure once, with the cause `fact_effect`. A
  `waive` with `days: 30` gives the offer free each day for 30 days, and charges on day 31.
- **Slots:** with two side threads unresolved (one of them stalled), a third growth is kept as a candidate. When the
  player lets the stalled thread go, the candidate is offered to the game master. A candidate whose people are gone is
  dropped.
- **Stalled is not neglected:** a side thread whose act job fails for 10 days in a row is still there, with Retry
  and Let it go. It never fades by itself, and its clock stood still.
- **Neglected:** a side thread's act sits untouched, ground reaches 8, and 14 days later the thread fades as
  `neglected`. Its moves stay in the world.
- **Dormant:** an act ends with the thread asleep until the hero reaches Cloudspine. It wakes when they arrive, and
  the next act is written. If they never come, it fades after 30 days as `dormant_expired`.
- **Opening seeds:** a main thread runs in Aurelia's Gateborn opening. The log holds the intro quest only, not
  *Voices in the Phone* or the finale. *Voices in the Phone*, which has no giver, is offered after act 1 ends, when the
  hero is next in Starfall Village. In the Guild Initiation opening, the log holds no princess's summons. The princess
  offers it later, in Valecourt, when the hero meets her.
- **Working title:** the card appears as "Carts to Nowhere". A later act reveals "The Meridian Tithe", and the card
  takes it, keeping the first title in its history.
- **Visibility:** an ordinary grown thread has no card until its next act reveals the link. A pledge-born thread's card
  shows at once.
- **The hero's own:** a pledge-born story grows into a thread. It is never woven, and a merge of it in either
  direction is refused. Another thread's act may cross it.
- **Merge:** a Regional side thread merges into a National main thread. The main thread keeps its id, both records
  survive, and the scope stays National. A merge between a Local and a National thread is refused.
- **Side objectives:** a side thread's antagonist takes the village (a move), and the move stands. Its ground stops at
  8, and the thread does not end.
- **Bitter ending:** a side thread's finale ends with the hero failing to save the farmer's daughter. It is `resolved`
  with that ending, not `lost`.
- **Stalled:** a failed act job stalls the thread, with the clock still. It retries daily, and after 3 failed days
  the card (or, for a hidden thread, the Game Master panel) offers Retry and Let it go. Retry writes the act.
- **Failure forward:** a way's intimidate check fails, and its `on_failure` facts and told line apply. The way is not
  taken, and an ending that reads an `on_failure` fact is reachable.
- **Gives:** a way gives a package item, and a later way that holds it can be taken. A package whose way holds an item
  that no earlier way gives, and that lies nowhere, is refused.
- **Acts never expire:** an offered act is left alone for 10 days and stays offered. Its ground rises, and no expiry
  happens. A held act whose giver the hero never meets is offered by word on day 3.
- **A failed act records an ending:** an accepted act's deadline runs out, and the first ending whose facts hold is
  recorded, else its last. That ending's facts and fact effects apply, and no reward is paid. Ground rises by 2, and
  the next act is queued. An act offered and never accepted has no deadline, and its ground rises by the clock alone.
- **Failure forward, matched:** two ways on the current stage each need a persuade check, one on Pell and one on Orik.
  A failed persuade on Pell fires only the first way's `on_failure`. A way of a later stage with the same check does
  not fire.
- **Scope table:** a Local act whose ending sets a faction leader's fate is refused. At National it folds.
- **Waits:** at "Waits" pace, no ground is gained across 10 days.
- **Rewind:** undoing the turn that ended an act drops the pending `gm_arc_act` (`rewind.md`). A job still running
  when its turn is undone returns a proposal whose revision is not in the new timeline, and the fold refuses it, even
  though its act number is the next one. Undoing the turn on which a `pressure` effect fired restores the pressure,
  its source and any dormant thread it woke, and no crossing record survives from the undone timeline.
- **Epic facts, finale only (Q-119):** a main thread's Epic act that is not the finale sets `gate_fate` and is
  refused. A side thread's Epic act setting it is refused. The finale sets it, and the world's effects answer.
- **Runway's invariant:** after each main-thread fold, acts left ≥ tiers left. A main thread's act 20 without
  `finale: true` is refused.
- **Closed act (Q-120):** a held act is closed by another thread's act through a named crossing. The thread records
  the interruption, and a replacement act with the same number is written from the closing facts. An accepted act
  is not closed by the same effect. A force move that closes an act is refused.
- **Woven or grown (Q-121):** a woven story with a loose end is never proposed for growth. The same story, with the
  weave roll failing, grows.
- **Dormant pauses neglect:** a side thread at ground 8 for 10 days falls asleep, wakes 20 days later, and does not
  fade on its first day awake. Neglect counts again from when it is next at 8.
- **Giverless seed:** act 1 ends with the hero in Starfall Village, and *Voices in the Phone* is offered on the next
  turn, once.
- **Route coherence:** an act with a way that needs an item no way gives and no place holds, a fact nothing sets, or
  an ending that no way can reach is refused.
- **Hidden parts:** an act whose stage 2 told line names the force before any way reveals it is refused. A way with
  `reveals: [force]` names it, and folds. "Glass beads" and "glass-buttoned" in an Aurelia act do not match "the Glass
  Synod".

## Build order

1. The `arc` section, `rules/arc.py`, the clock and its setting, the story card, and the document version, with a
   scripted act writer.
2. The act writer (`narration/game_master/arc_call.py`), the move writer, the fold with the scope ladder, the
   returning-person check, reveals, redaction, the way fields (`on_failure`, `gives`), thread facts, and the two
   fact-effect additions (`pressure`, `waive` with `days`).
3. The author's main story: World Forge's Stories page, world metadata, bundle carriage and the preview.
4. The wizard's premise and the first call.
5. Weaving.
6. Several threads: growing a thread, crossings, merges, the Stories cards.
7. Sequels.

The section holds a list of threads from step 1, so step 6 adds behaviour, not a new document shape.

**The first milestone** is steps 1 to 4 proven on one complete scripted main thread, before any side thread is built.
It covers:
1. campaign creation and act 1;
2. acts progressing and folding, with every check;
3. facts, reveals and returning people;
4. the clock and its moves;
5. a finale that sets a real world fact (Aurelia's `gate_fate`), which the world's own effects answer.

No new narrative feature is added before it works in a real simulation.

**Threads do not depend on the main story.** Step 6 is built and tested in a campaign with no main thread as well as
with one. Growing, waking, crossing between two side threads, and fading all work without a main thread.
`rules/arc.py` treats the main thread as a thread with `main: true` and two extra rules (the finale at Epic, the
loss at 10), not as the root the others hang from.

## Out of scope

- Arcs that span campaigns.
- Arcs in group or party play beyond the hero's own.

## Owner decisions on the details (2026-12-08)

| ID | Decision |
|----|----------|
| Q-96 | A player's premise in a world with an arc replaces the author's arc. The player writes only the premise; the AI writes the rest (throughline, force, tone, act 1). |
| Q-97 | The finale may come from act 3, and act 7 must be the finale. **Replaced by Q-106** (and Q-110). |
| Q-98 | World Forge's generation writes a main story for the worlds it makes, from its pressure plan, shown in the wizard's preview to accept or edit. |
| Q-99 | Claude drafts arcs for the bundled worlds, for the owner to review, reaching new campaigns only. First a sample to judge quality (Aurelia). |
| Q-100 | A director quest the player wrote is never woven in. |
| Q-101 | Running campaigns get no arc. |
| Q-102 | While an arc runs, a world's authored finale is held back (its giver never offers it). The arc writer gets its public summary as one idea for an ending, free to use or not; the world's other quests stay. |
| Q-103 | The player does not see what the game master made of their premise before play: no preview in the wizard. The arc's title, question and force come to light as the story reveals them (Q-105). |

## Owner decisions: an expanding story (2026-12-08)

The owner described a story that starts small and widens (personal, then local, regional, national, ancient,
epic), and decided Q-104 to Q-109 with refinements from a review the owner forwarded.

| ID | Decision |
|----|----------|
| Q-104 | A scope ladder, enforced by code, on the thread's established (highest) scope: it never falls and rises at most one tier an act. A single act may be smaller when it ties to the larger story; returning to a personal story is not a step back. |
| Q-105 | The story stays hidden until an act reveals a link to an earlier one; its premise, question and force come out piece by piece. |
| Q-106 | One to three acts a tier is a guideline, not a limit (6 to 18 acts in all); stories may spend longer at a tier. Outer limits: Q-110. |
| Q-107 | Ignoring the story has accumulated consequences that stay in the world; the force can win only from National scope up. |
| Q-108 | A premise describes where the story ends up, not where it starts. |
| Q-109 | Recurring people and places are wanted, not required in every act; a returning person's circumstances, motives, relationships and importance evolve with what happened. Code checks that they come back with a change; the quality gate judges whether it is meaningful. |
| (Q-94 changed) | Several story threads evolve at once; some cross through people, factions, places, history and the hero's decisions, and some stay independent (section 7). |

## Owner decisions: several story threads (2026-12-08)

Decided with refinements from a second review the owner forwarded.

| ID | Decision |
|----|----------|
| Q-110 | At most 20 acts per thread; act 20 ends it. A main thread's finale only at Epic, guarded by the runway rule (once acts left equal tiers left, every act climbs). Side threads end at any scope. |
| Q-111 | One main thread and at most two other unresolved threads; forming, hidden, running, stalled and dormant threads hold slots; resolved, lost, merged and faded ones free them. A side thread stalled 7 days fades. A growth that finds no slot is kept as a candidate. |
| Q-112 | Any finished story with a loose end may grow into a thread, the hero's pledge stories and director quests included, in any campaign. Growing is not weaving. An ordinary grown thread is hidden until its next act reveals the link; one the hero started shows at once. |
| Q-113 | Side threads' antagonists can win objectives (moves and beats that stand), but the clock never ends a side thread in their favour. Thread endings: resolved (any finale, bitter ones included), lost (main thread's clock only), merged, faded. |
| Q-111 (amended by Q-115) | A side thread no longer fades after 7 stalled days: see Q-115. |
| Q-114 | A crossing is a causal connection: the act changes something in the other thread's record, and both records keep what was shared, which act, and what changed. Merging only when the stories have become one: the main thread keeps its identity, both histories are kept, the merge counts as an act under the scope ladder (threads more than a tier apart cannot merge), and the hero's own threads never merge. Each thread stands on its own; the writer sees others' public records with no obligation to use them. |

## Owner decisions: from the sample's review (2026-12-08)

The owner forwarded a third review, of the Aurelia sample. It approved the sample with revisions, which are decided
here.

| ID | Decision |
|----|----------|
| Q-115 | Stalled (the model failed), neglected (the player left it) and dormant (the story waits on a condition) are separate states. A stalled thread never fades by itself: it retries daily and offers Retry or Let it go. A neglected side thread fades after 14 days at ground 8. A dormant thread wakes on its condition or fades after 30 days. Replaces Q-111's 7-day fade. |
| Q-116 | A thread's card first carries a working title, the revealing act's; it takes the throughline's title when an act reveals it, keeping the first in its history. The retitle happens with the revelation that explains it, never as a bare rename. (Claude's choice; the owner kept it, 2026-12-08.) |
| Q-117 | The quality gate's judge also scores three things. First, emotional continuity: the epic end keeps the people met when the hero was nobody. Second, influence earned on the page. Third, a finale whose choices the hero understands. A great revelation may take more than one act at its tier: that is the guideline's room, not a rule. |
| Q-118 | While a main thread runs, the opening puts only its intro quests, the arc's opening and the player's own chosen hook in the log. Its other story seeds stay world quests, offered in play by their givers. A seed with no giver is withheld, not removed: it is offered once, on the first turn after act 1 ends that finds the hero at one of its places, including a place they are already at. (Claude's extension; the owner kept it, 2026-12-08.) |

## Owner decisions: the plan's last review (2026-12-08)

The owner gave a verdict on the fourth draft of the sample and a review of the plan.

| ID | Decision |
|----|----------|
| Q-119 | Only the main thread's finale (Epic, `finale: true`) may set an author's `epic_facts`. Other Epic acts, and every side thread's act, are refused if they try. A main thread's act 20 must be marked `finale: true`, and the runway's invariant (acts left at least tiers left) is asserted after every main-thread fold. |
| Q-120 | A fact effect may close an act only while it is held or offered; an accepted act runs to its own end. A closing changes that act's thread, so it comes only from that thread's act, another thread's act through a crossing, or a world effect the author wrote; a force move never closes an act. A closed act is recorded as an interruption and replaced at once by an act written from the closing facts. |
| Q-121 | A story is woven or grown, never both. A woven story belongs to that thread and is never proposed for growth; a story whose weave did not happen stays free to grow. |
| Q-122 | The fourth draft's acts 1 and 2 are the act writer's quality benchmark: act 1 for dialogue, understatement and personal stakes; act 2 for investigation, several approaches, returning people and failing forward. The fold checks route coherence: every way reachable, every ending reachable. The writer's standing instructions keep the sample's philosophy: no escalation for its own sake, no forced convergence, no unearned importance, and the ordinary beginning kept in the end. Brindle's `shards` hook is added to Aurelia. The first milestone is one complete scripted main thread through to a finale that sets a world fact. Side threads must work without a main thread. |

## Owner decisions: the finale gate and the openings (2026-12-09)

| ID | Decision |
|----|----------|
| Q-144 | Every opening gets its own first quest of the main story, at its own starting place and tied to the story (`openings`). Claude drafts them for the owner's review. |
| Q-145 | The demo is set aside for now; it begins no main story. |
| Q-146 | A travelling companion who returns in an act still needs a change (Q-109). |
| Q-147 | A new person's shield that names no one the world or the package has is dropped; the act is not refused. |
