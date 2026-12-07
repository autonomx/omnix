# Director quests: a quest written from the director's own premise or story

Status: **built, 2026-12-06** (uncommitted), from the plan revised after a review the same day. Owner decisions Q-30
to Q-39 (roadmap §7); no question is open. Where the build differs from the plan below, "As built" at the end says
so.

A director writes a quest's premise, or its whole story, in their own words. The game master turns it into a complete
story quest: stages, several ways through each, someone working against the hero, a hidden truth, and endings that
follow from what the hero chose. This is the game master's story quest (`dynamic-quests.md`) with a different start:
a director's brief instead of a lead from conversation, and every chapter written before it is offered. The package's
shape, its redaction, its reveal and its endings are the same; how it folds, what lapses and the limits differ, as
below.

## Who directs (Q-30)

Both, with one writer and one preview:

- **A player, in their campaign.** "Write a quest" in the Game Master panel (`web/src/features/rpg/RpgGameMasterPanel.tsx`,
  the play header's Game Master button; in the quest log until 2026-12-07). The
  quest is that campaign's alone, as the game master's own stories are (Q-18).
- **A world's author, in World Forge.** A Stories page. The quest is the world's: it is published with the world and
  reaches campaigns played from it (campaigns created after it is published, Q-35; see "An author's story in a campaign").

## What the director writes and chooses

- **The brief:** a premise ("the ferry stopped running and nobody will say why") or a whole story with its scenes,
  people, twist and ending, up to 4,000 characters. It is untrusted text in the prompt, as world text is: a wish
  about the story, never a rule. It cannot raise a reward, grant a power, or move what a quest cannot move.
- **The size (Q-33).** A preset, or each number set by hand within Epic's:

  | Size | Chapters | Stages a chapter | Ways a stage | Endings | New people / places / items / creatures | Knowledge / opposition goals / beats |
  |------|----------|------------------|--------------|---------|------------------------------------------|---------------------------------------|
  | Short | 1 | 3 | 2 | 2 | 1 / 1 / 1 / 0 | 4 / 1 / 2 |
  | Standard | 1 | 4 | 3 | 3 | 3 / 2 / 2 / 1 (today's limits) | 8 / 2 / 4 (today's) |
  | Long | 2 | 4-5 | 3 | 3 | 4 / 3 / 3 / 1 | 10 / 2 / 6 |
  | Epic | 4 | 5 | 4 | 4 | 5 / 4 / 4 / 2 | 14 / 3 / 8 |
  | Custom | 1-4 | 3-5 | 2-4 | 2-4 | up to Epic's | scaled with chapters, up to Epic's |

  Beats are per opposition goal. The size is a ceiling and a floor: the checker refuses more than it allows, and for a
  director quest it also refuses fewer ways in a stage or fewer endings than asked (today's story checker allows one,
  `story.py:268,451`). Where today's checker truncates instead of refusing (beats `[:MAX_BEATS]`, `story.py:424`; a
  way's `sets` `[:6]`, `story.py:189`; effects `[:3]`, `story.py:465`), a director quest is refused, so the director
  never gets a story quietly cut short of what the preview showed.
  The prompt asks for the size. Today's entry limits (3/2/2/1, `story.py:42`) rest on Q-13's size measurement; the
  Long and Epic numbers are provisional until step 1 measures an Epic quest row (it is rewritten in two copies on
  every quest change, `reducer.py:281-283`) and lowers them if needed. The story beats a day (2) stay as they are.
- **The reward (Q-38):** set by code from the size and the hero's level, never proposed by the model. Each chapter
  pays within one level band (`budgets.quest_reward`, 40-160 % of its base), placed by size: Short 0.6 times the
  base, Standard 1.0, Long and Epic 1.6 for each chapter. So a two-chapter Long story pays up to 3.2 times the base
  and a four-chapter Epic up to 6.4 times: more in all, and no less a stage than a Standard story. The placings are
  one parameter.
- **Who gives it:** a person of the world the director picks, someone new the story makes (placed by the package), or
  the game master's choice.
- **Sealed or open (Q-31), for a player.** Sealed keeps what the game master adds hidden until play reveals it: the
  player wrote their premise, but not its twist. Open shows the whole story, in the preview and afterwards on the
  quest's card in the log, to the director only; the narrator and the play screen see it as they see any story. An
  author's preview is always open.

## Binding (Q-32)

Everything the director wrote is in the story. The game master may add (people, ways, a twist of its own when the
brief has none) but may not drop, merge away or contradict what the brief says.

- **Points.** Code splits the brief into points: its sentences, a short sentence joined to the one before. Before any
  call, a player's points are checked against the campaign's secrets (`consequences.names_a_secret_here`); a point
  that names one is refused with that reason and is never sent to the model. The refusal names the point, never the
  secret; that a player could guess at secrets by trying briefs is accepted (Q-57).
- **An author's own secret (Q-39).** An author's story may be about one of their world's secrets. The author picks
  the secret on the Stories page (or code finds the point that names it, with `names_a_secret` on the revision's
  secret fields), and it becomes the story's truth by reference: its keeper is the person who holds it, and the truth
  is that secret's text. Authoring is not play, so the writer is given it, as World Forge already works with a world's
  secrets; Q-12 (a speaker's secrets never in the speaker's prompt) is about play and still holds there. At the reveal
  stage, `SecretRevealed` makes it the keeper's to share, as any story's truth. The checker's rule that a story's text
  may not name a world secret (`story.py:304-305,573`) exempts that one secret, and only at and after the reveal
  stage, as the truth's own rule does. Any other world secret a point names is refused, as a player's is.
- **Placement.** The package returns `brief`: for each point, where it lands (the premise, the stakes, the truth, a
  stage's summary, a way, an opposition goal, an ending, a person's description) and in which chapter. The model's
  mapping is only a pointer: code reads the text at the placement itself.
- **The measure.** A new pure `meaning_overlap(point, text) -> float` in `rules/secrets.py`, on the same
  `meaning_words` the secret matcher uses: the share of the point's meaning words found in the text.
  (`names_a_secret` itself returns only yes or no at fixed thresholds, so it cannot be tuned.) A point is placed when
  the overlap at its placement is at least a threshold, provisionally 0.6, set finally by the eval. Code recomputes it
  at every check, after an author's edit too.
- **On every path, or on one.** A point placed in the premise, stakes, truth, a stage's summary, an opposition goal
  or a person's description is met on every path. A point placed only in one way or one ending is met only if the
  hero chooses it; it is allowed (a brief may say "if she sides with the smugglers ...") and is shown as "on a path"
  in the open preview and counted separately in the eval.
- **What the checker cannot see.** Word overlap finds a dropped point, not a contradicted one ("X is innocent" and "X
  is guilty" share their words). Contradiction is judged by the eval's judge, not refused by the checker; the unit
  gates test dropping and misplacing only.
- **What a quest cannot do.** A package has no change that kills, moves or rewrites a world's person or a world's
  history, so such a point has nowhere to land with its meaning. The prompt asks the model to return such points in
  `cannot`, each with a reason; code refuses the brief with that reason so the director can rewrite it, and the
  preview lists what a quest can do. The model's flag can be wrong, so the director may insist on a flagged point
  once; the next draft must then place it like any other point, or it is refused. A model that narrates such an
  outcome in a `told` line or an ending instead is caught by the judge, not the checker.

## Writing it

- **One job, one call per chapter.** Each call is given the brief's points, the options and the chapters already
  written, and returns one chapter. The first call also returns the premise, the truth, the opposition, the people
  and the endings; later calls add stages only, as `fold_chapter` does today (`story.py:634-655`), so every new
  person, place, item and creature an Epic story needs is made in chapter 1. `STORY_MAX_TOKENS` (6,000) and the
  120 s timeout apply per call (`story_call.py:30-31`).
- **Checked whole.** After the last call, the whole story is checked at once: binding across every chapter, the
  reveal, the reachable endings, and the story's facts: a story fact written by an earlier chapter or by an opposition
  beat may not be written by a later chapter, and within a chapter a fact may not be written by two stages. In play,
  the fold of a stored chapter refuses a write that contradicts a fact already held (`story.py:191-194`), and which
  value was left is not known at writing; this rule makes that refusal show up in the preview, not in play, and keeps
  the ending search below free of stage order.
- **The reveal across chapters.** `reveal_stage` becomes an index over the whole story's stages, not chapter 1's
  (`story.py:547-549`). The truth's words are refused before the reveal stage and allowed at and after it, in any
  chapter (today only chapter 1 is exempted, `story.py:565-572`). Unit gates cover a reveal in a later chapter and the
  truth mentioned before it.
- **Reachable endings, at Epic's size.** Today's check lists every path (`story.py:505`): 4^5 for one chapter, but
  4^20 for Epic. For a director quest, an ending may read at most 4 of the story's facts (the checker refuses more),
  and its search picks one setter for each fact it reads (a way of some stage, or an opposition beat), accepting a
  pick in which no two setters are different ways of the same stage; beats never conflict. That is at most the product
  of the facts' setter counts, small under the 4-fact cap, however many stages the story has. A unit test runs it on
  an Epic story within a time bound.
- **Later chapters and play.** A chapter written up front cannot see how play went, as a live chapter does
  (`story_call.py:251-255`). Later chapters branch on what the hero chose only through `fact` conditions and the
  endings' `when`. This is the price of checking binding and endings over the whole story, and the eval's judge
  scores it.
- **One repair.** A refused story is sent back once, with the reason, to one call, and the chapters after it are
  written again. Which call: a reason inside one later chapter's stages goes to that chapter; a reason about the
  premise, truth, opposition, people or endings, or one spanning chapters, goes to the first call; a point placed
  nowhere goes by its kind (a point about a person, the twist or the premise to the first call, a scene to the last
  chapter, with the earlier chapters given). One repair a story, not a chapter; a repair sent to the first call
  rewrites every later chapter too.
- **Model (Q-34):** the app's default model, as the game master's own stories (Q-22), at its default effort; to be
  revisited after the eval. Calls run as a job with progress shown. A Standard story took 57 s median and 90 s at
  most on Haiku low (`current-state.md`); an Epic story is four calls, and up to four more if its repair goes to the first
  call, so several minutes; the size's expected time, repair included, is shown before the director starts it.
- **No cosmetic choice.** A director quest's package is also refused if a way sets a fact that nothing later reads
  (a later condition, an opposition beat, an ending's `when` or `fail_when`), judged by fact (as built; planned by fact and value, which
  refused nearly every first draft). That is the judge's commonest complaint about the game master's own stories.
  At Epic's floors (4 ways in each of 20 stages) most ways must be read by later conditions, which may be hard for the
  model; the eval may lower the floors or exempt a stage's ways when a later stage reads one of them. Whether the
  AI-started stories get this check too is decided by their eval, not here.

## The preview

The draft is kept outside the campaign document until it is accepted, in a draft table (migration 0218, after the
uncommitted 0215-0217) scoped to a world or to a campaign, holding the brief, options, status and package. Unlike the
room-design table (0215), which touches no replay, a draft becomes play; so play never reads it (below). The director
may:

- **Accept.** For a player: the accept stores a proposal of a new kind, `director_quest`, whose payload is the package
  as accepted, and the next turn folds it (`session/turn/proposals.py`), as a `gm_story` is folded. The kind is
  registered in `FOLD_IN_OWNERS` (`session/turn/proposals.py:30` and `test_mechanic_owners.py:54`). Its proposal id
  is `director:<campaign>:<draft>:<revision>`, by the campaign's revision as chapter jobs are keyed
  (`game_master_job.py:98`): proposals insert `ON CONFLICT DO NOTHING` (`rpg_proposal_repository.py:46`), so an id
  from the draft alone could not be stored again after a rewind dropped it. Replay folds it from the turn's recorded
  proposal, never from the draft table. An author's accept saves the story into the world (below).
- **Regenerate with a note:** up to 300 characters, cleaned, a wish like a room redesign's note. The earlier draft is
  kept until the new one is ready, and one undo brings it back.
- **Discard.**
- **Author only: edit the text.** An author may edit any text field in the preview (a title, a `told` line, a
  description). The edited package is checked again whole, binding recomputed by code, so binding, secrets and the
  truth's place still hold. Its structure changes only by regenerating.

**Where a draft stands is read from the campaign.** A draft is waiting while a `director_quest` proposal for it is
pending: Accept, Regenerate and Discard are closed then, so nothing changes under a fold about to happen. It is
accepted when the campaign holds a quest with its draft id. A fold that refused it leaves the dropped proposal's
reason, which the draft panel shows, and the draft is ready to accept again. Rewinding past the accept (which drops
the pending proposal, `rpg_proposal_repository.py:58-62`) or past the turn that folded it therefore needs nothing:
the proposal is dropped or the quest is gone, and the draft is acceptable again, under a new proposal id.

**What a sealed draft shows.** Its premise, size, giver, reward, first stage, and the director's own points listed
with "each is in the story". A refusal reason is shown only as a fixed category (too long, a point not placed, a point
the quest cannot do, a world's secret, a size limit), never the checker's text, which can name what the game master
added. A refused point is the director's own text and is shown.

A campaign has one draft in progress at a time.

## The player's quest in play

- **The fold.** The story checker is split into a source-neutral `check_story(document, quest_id, giver, package,
  limits)` and two entry points: `fold_story` (a lead, as today) and a new `fold_director` (a draft). The director's
  fold has no lead: no `LeadUsed`, no `STORIES_PER_DAY`, no day's events (`allows`, `direction.py:101-104`;
  `counted("story")`, `direction.py:112-116`).
  Its quest id is `gm:<campaign>:director-<draft id>`. Its giver may be a person the package makes. The author's switch
  for game-master stories (`generation_on`, Q-21) does not stop it (Q-37): `fold_director` does not read the switch.
  An author's own stories are not affected by it either: the author wrote them.
- **Accepting it is taking it.** The player asked for this quest, so it is not offered again: it is `held`, shown on
  the log as "waiting for <giver>", until its giver is with the hero, and then `active`. A director quest never lapses
  while held (`HELD_DAYS`) or offered (`OFFER_DAYS`); the held view is a new case of `public_row`, which today shows no
  held quest (`story.py:757-758`).
- **A giver who is gone.** A held or offered director quest whose giver no longer exists (dead, removed by a pressure,
  a fight or a world change) becomes `expired`, with a line on the log saying why. This is the only way a held
  director quest ends without being played.
- **Stories under way.** A director quest counts toward `MAX_ACTIVE_STORIES` (2) while held as well as active:
  `_active_stories` (`requests.py:95-96`) counts held director rows too, so the move from held to active when the
  giver is met can never make a third story under way, and accepting one of the game master's offers sees them.
  "Write a quest" says so when two are under way; accept is refused then, and `fold_director` checks the limit again,
  since the campaign can change between the accept and the fold. Once active, it blocks leads as any active story
  does (`leads.py:72-74`, which counts active stories only).
- **Stored chapters.** The later chapters are kept on the quest row, in the campaign's resolved ids (the package's own
  keys are gone after the fold, `story.py:128`), redacted as `truth` is. At a chapter's end, `quest_progress` folds the
  next stored chapter in the same turn as a `QuestChapterAdded`, instead of setting `awaiting_chapter`
  (`progress.py:195-201`), so no chapter job is queued. That makes `quest_progress` a second emitter of
  `QuestChapterAdded` beside `fold_chapter`; neither `CHANGE_WRITES` (which already maps it to `quests`) nor
  `MECHANIC_OWNERS` records emitters, so a focused test pins that `quest_progress` emits it only for a director row.
- **Their people are protected.** `protected()` (`direction.py:122-138`) also reads a director quest's stored
  chapters, so the game master's moves and beats do not take the people a later chapter needs.
- **A stored chapter that no longer fits.** At its fold, a stored chapter is checked against the campaign as it is
  now (a fact set otherwise, a person dead or hidden, `story.py:162-164,191-194`). If it is refused, the story ends by
  its facts, as a chapter that never came does today (`CHAPTER_DAYS`, `story.py:736-742`), and the outcome card says
  the story could not go on.
- **No early ending at a chapter break.** For a director quest, endings are selected only at the last chapter's end
  (or by `fail_when` and deadlines), so the points placed in later chapters are played. Today `ending_reached` can end
  a story at any chapter break (`progress.py:195-196`).
- **Shape.** The new keys (`director`, `draft_id`, `brief` points, `sealed`, stored chapters) are optional keys on new
  rows, which needed no document version under the dynamic-quests precedent (`dynamic-quests.md`, "State").
  `reveal_stage` over the whole story means the same on an existing row, whose reveal is always in chapter 1. If step 1
  finds a change to an existing row's meaning after all, it is document version 20 (19 is the uncommitted population
  work), its upcaster in `session/campaign_state.UPCASTERS`.

## An author's story in a campaign

- **Where it lives in the world.** As built, the accepted package is saved in the world's metadata under the reserved
  key `director_stories` (`genesis/worlds/author_stories.py`), not in its play sections or canon: nothing that reads
  the canon (lore, prompts, Hermes, `public_canon`, the player view) can reach its truth, endings or later chapters,
  and no exclusion list has to name it. The world's bundle carries its metadata, so a story travels with the world and
  in the community catalog (`world_bundle.RESERVED_WORLD_METADATA_KEYS` keeps it on import), unlike made people
  (Q-27), because the author wrote it (Q-36).
- **How it reaches a campaign (Q-35).** Only campaigns created after it is published get it, as other world changes
  reach campaigns. A campaign created from a revision that has stories folds them at creation, the moment `opening_quests` are made (`published_world_setup.py:701`): no first-turn rule,
  nothing to retry. Unlike opening quests, which are plain rows built before a document exists, a story needs the
  assembled campaign document (its manifest id for `gm:<campaign>` ids, `story.py:98-100`, the world model, budgets,
  `protected()`), and its fold returns reducer changes. So the creation step assembles the document, runs
  `check_story` on it, and applies the changes with `reduce` before the first save; a refused story is left out. Each
  is held until its giver is with the hero, then offered; declining dismisses it, its offer does not lapse, and a
  giver who is gone ends it as above. The people, places and items it makes are invented with the campaign's ids
  (`gm:<campaign>:...`).
- **Its reward.** Set by code when it is offered, from the hero's level then, not at creation (a story folded at
  creation would otherwise always pay the level-1 band, `story.py:558-559`). A story's `QuestOffered` carries an empty
  `quest` (`dynamic-quests.md`, section 3), so it gains an optional `reward` field, not private, which the reducer
  writes to the row. A player's director quest needs none: its reward is set at its fold, a turn after the accept.
- **Checked where an author can fix it.** World Forge checks it against a new campaign of the world's latest revision
  (`author_stories.trial_document_of`) when the author saves it and after each text edit, and the Stories page checks
  every saved story again each time it is read, saying why one no longer fits (a giver deleted, a place renamed). As
  built, release certification does not check stories: a story that does not fit is left out of a campaign at its
  creation, with a log line. One
  refusal can still appear only per campaign, at creation: a made name that clashes with that campaign's people
  (`story.py:141`); such a story is left out of that campaign and nothing is recorded. A giver who dies later, before
  the hero meets them, ends the held story as `expired`, as a player's does.
- **Hidden entries.** A story may not refer to a hidden or secret entry of the world (`story.py:163`); the Stories
  page says so.

## What leaves the server

As a story quest's (`dynamic-quests.md`, "What leaves the server"): the turn outcome carries changes through
`public_change`, and the folded quest's new keys (`brief`, stored chapters) are added to its redaction, with a unit
test that a `director_quest` fold's turn outcome holds neither. Besides that, for an open draft its whole preview, to
its director only; a sealed draft as above. In play, an open quest's whole story goes only to its card in the log, for
the campaign's owner.

## Gates

- **Unit:** size ceilings and floors, and refusal where today's checker truncates; binding (a dropped point, a point
  placed in the wrong words, a point on a path, an author's edit that breaks a point); a point naming a world secret
  refused before the call; every chapter checked whole; a later chapter rewriting an earlier chapter's or a beat's
  fact, and two stages of one chapter writing one fact; the
  reveal in a later chapter; the reachable-ending search at Epic size within a time bound, and an ending reading five
  facts refused; no cosmetic choice by fact; the sealed view and its refusal categories; held never lapsing;
  a held quest whose giver dies expiring; the story limit with held director quests, at accept, at fold and at the
  giver's meeting; `quest_progress` emitting `QuestChapterAdded` only for a director row; a stored chapter folding at a
  chapter's end, and refused there; no early ending; protection of a later chapter's people; the turn outcome's
  redaction; the waiting state while the proposal is pending; accepting again after a rewind (a new proposal id); an
  author's story folding at a campaign's creation, refused cleanly, and its reward set at the offer.
- **Repository gates:** `test_mechanic_owners`, architecture lint (0) and metrics (none worse), ruff; the director
  prompt's golden; the published-world golden with its diff explained; a PostgreSQL test of migration 0218 on the
  scratch database; web tests for the quest log's "Write a quest" and World Forge's Stories page, typecheck and build;
  generated API contracts (`edge/api/web_contracts.py`).
- **Playthrough:** a player writes a quest, accepts it, plays it through a chapter break to an ending; an author's
  story reaches a new campaign.
- **Eval (model):** a fixed set of briefs (premises, whole stories, one oversized for its size, one asking what a
  quest cannot do) on each size. It measures fold rate after the repair, binding coverage, contradiction as the judge
  reads it, the judge's stakes, choice and surprise, and the call time per size. Provisional targets: a fold rate of
  at least 80 % for Short and Standard and 60 % for Long and Epic (today 11 of 15 stories fold); the eval sets the
  binding threshold.
- After a gate's number changes, `docs/rpg/current-state.md` and the roadmap's §11 log.

## Build order

1. **The checker and the row.** Split `check_story` from `fold_story`; size limits as parameters, floors included;
   every chapter in one package and the rule on facts across chapters; the reveal across chapters; the bounded ending
   search; binding with `meaning_overlap` at the provisional threshold; no cosmetic choice; the reward by chapter and
   size (Q-38).
   Settle the quest row's shape (stored chapters, protection) here, and measure an Epic row's size before keeping
   Long's and Epic's entry limits. Unit tests.
2. **The writer.** The director prompt (new prompt id, golden), one call per chapter, one repair, the secret pre-check,
   the draft table (0218) and its job.
3. **The player's flow.** The quest log's "Write a quest", options, preview (sealed and open), accept
   (`director_quest`, `FOLD_IN_OWNERS`, the waiting state), regenerate, undo, discard; `fold_director`; the story
   limit counting held director quests; stored chapters in play; held never lapsing, and expiring when the giver is
   gone.
4. **The author's flow:** World Forge's Stories page, open preview, text edits, a
   story about the world's own secret (Q-39: the truth by reference, its exemption from the secret rule, its
   `SecretRevealed`), the `stories` section and its exclusions, its fold at creation, certification, and the bundle
   and catalog (Q-36).
5. **The eval and the playthroughs.**

## Owner decisions

Q-30 to Q-33 settled the plan's scope; Q-34 to Q-39 were raised by the plan and its review and are answered in
roadmap §7: the default model (Q-34), new campaigns only (Q-35), stories in the bundle and catalog (Q-36), the
author's switch not stopping director quests (Q-37), a band a chapter (Q-38), and an author's own secret as a
story's truth (Q-39).

## As built

Built 2026-12-06 in the plan's order; uncommitted. Where it differs from the plan:

- **An author's stories live in world metadata** (`director_stories`), not in the play sections, and are not part of
  the canon (above). Fit is checked on the Stories page and when saving, not in release certification.
- **Binding is found by code.** The checker scans every place a point could land (premise, stakes, truth, every
  stage's summary, ways and told lines, the opposition, new entries, knowledge and endings) and keeps the best at or
  over the threshold, preferring a place every path meets; the model's own `brief` mapping is not trusted.
- **A repair goes where the refusal points.** A reason naming a later chapter (or a stage id `c<n>s<m>`) rewrites that
  chapter and the ones after it; a point placed nowhere goes to the last chapter (any chapter may place it); anything
  else rewrites from the first call. The truth told before its reveal is refused with where it showed (`, in stage
  c2s1`, `, in the premise`), so the repair is aimed; a sealed view shows no reason. A world's secret named is
  refused without where, as a player may read an open draft. A
  point placed nowhere names its nearest place and asks for the whole point in one place, in its own words (the
  model had spread a two-sentence point over several places, none holding enough of it). A stage's ways count and a
  choice nothing reads name their stage (`not c3s2`, `in c2s3`); a stage id is read before a chapter number (a
  quoted label is model text), and a chapter's repair is told the chapters after it are written again. The prompt
  lets a stage after which nothing could read a new fact set none (the last stage, its endings reading earlier facts).
  A choice nothing reads is mended where it should be read: the check names the call (`Refused.call`), the chapter
  after the earliest one at fault (the last chapter if it is there), with a hint for the repair prompt only
  (`Refused.hint`, never stored or shown): read the kept chapter's facts here, or, in the setter's own chapter, read
  them in a later stage or let the way set none. Other refusals sent to a chapter get only "mend it in this chapter". Repairing the setter's own chapter (the second Long and Epic run: 2 of 6 and 0 of 6) only
  set the fact again, as the endings and beats that could read it are the first call's.
- **A failed call is asked again alone.** A call whose answer is not readable JSON, or that fails (in the third Long and
  Epic run, a 120 s timeout), is asked again from that call, the chapters before it kept, in the same budget of
  `REPAIRS`; it had rewritten the story from the first call, or failed the draft at once. Only the model's call is
  asked again: a fault of the code's own (a progress write, say) fails the job as before. A draft whose last attempt
  fails so reports that failure (`story`), not the refusal it was repairing; and the eval's `repaired`/`repairs` now
  count these retries too.
- **The whole story groups played chapters by their step ids,** as a director quest's `steps` holds every chapter
  folded so far.
- **A player's quest names no giver in the Game Master panel's form** (the game master picks one); an author picks a giver from
  the world's people and may build the story on one of its secrets.
- **An author's story reaches campaigns from the world as it is,** not from the release a campaign is launched from:
  a saved story folds into every campaign created after it, checked whole against that campaign; one that does not
  fit is left out with a log line.
- **Rewards** are the middle of the world's own quest-reward band for the hero's level (its budget row, else the
  derived one) times the size's pay (Q-38).
- **The ending search follows the ways' own fact conditions** (beyond the plan): taking a way to set an ending's fact
  also needs what that way's fact conditions read, so an ending only a forbidden combination reaches is refused.
  The search is bounded (`SEARCH_STEPS`); past the bound an ending is taken as reachable. Other conditions (places,
  people, items) are not searched.
- **No cosmetic choice is judged by the fact, not each value** (the first eval refused 8 of 12 drafts on a value
  nothing named, such as a way that leads to the fallback ending): a fact nothing later reads is refused, and every
  such fact is named in one refusal so one repair can mend them all.
- **Two repairs, not one,** and the prompt states SIZE's numbers as exact, the knowledge price band for the hero's
  level, and a design method (endings first, every fact read later).
- **Declining an offered story** is a quest-log action (`decline`, a card's `quest_action`): an author's offer does not
  lapse, so the player ends it; it costs no regard. A failed draft whose point the game master said a quest cannot do
  offers to keep that point and write it again (`options.insist`).
- **Known limit:** a refusal shown for a fold is matched to the draft's package; after a rewind that undoes a later
  successful fold of the same package, the earlier refusal may show again.
- **Files:** rules `rules/quest/director.py` (and `story.Limits`); writer `narration/game_master/director_call.py`
  (prompts `rpg.game_master.director` and `rpg.game_master.director_chapter`); drafts `session/director_drafts.py`,
  job `session/jobs/director_job.py` (`rpg.director`), table `omnix_rpg_director_drafts` (migration 0218,
  `foundation/persistence/rpg_director_draft_repository.py`); author stories `genesis/worlds/author_stories.py`; routes
  `edge/api/feature_routes/rpg_director_routes.py`; web `RpgDirectorPanel.tsx` (Game Master panel since 2026-12-07; the quest log before), `RpgWorldStoriesPanel.tsx`
  (World Forge), `RpgDirectorDrafts.tsx`, `api/rpgDirectorClient.ts`; eval `scripts/rpg_director_eval.py`.
- **Tests:** `src/tests/unit/rpg/test_director_quests.py` and `test_director_writing.py` (checker, writer with a fake
  model, views, edits, author stories folded at creation); playthrough `src/tests/rpg/playthrough/test_director_quests.py`
  (a player's quest across a chapter break to its ending; an author's story saved, edited and offered in a new
  campaign; migration 0218 and the repository through them); web `RpgDirectorPanel.test.tsx`.
- **Eval** (Haiku low, `docs/measurements/rpg-director-quests-2026-12-06.json`, 2026-12-06): Short 4 of 6 ready (one
  point not placed, one truth told before its reveal; the second now refused with where it showed), Standard 6 of 6
  (2 repaired); at both sizes the oversized and impossible briefs came back `cannot`. No secret reached a prompt. The
  judge's means over the 10 ready: stakes 3.9, choice 3.7, surprise 3.0 (its commonest weakness: the culprit is plain
  from the premise), no errand list. Calls: median 38 s (Short), 58 s (Standard). Short again after the binding
  refusal names the nearest place and asks for the point whole in one place
  (`rpg-director-quests-short-rerun-2026-12-06.json`): 6 of 6 ready, 4 repairs among 3 drafts, binding scores 0.6 to
  1.0; the oversized brief was written small instead of refused (no target names it); judge 3.4 / 3.3 / 3.1, one
  errand list in 7. Long and Epic (`rpg-director-quests-long-epic-2026-12-06.json`, 95 minutes): 3 of 6 ready each,
  under the 60% target. Four of the six misses were a late way setting a fact nothing reads (`closing_word`,
  `final_arrest`), one a stage with the wrong number of ways, one the oversized brief's new place with no road; the
  reasons named no stage, so each repair rewrote from call 1 (6 to 12 calls). Those refusals now name the stage
  (`in c2s3`, `not c3s2`), sending the repair to its chapter. Judge over the 6 ready: stakes 3.5, choice 4.3,
  surprise 3.3, no errand list. Calls: median 45 s, longest 115 s; an Epic draft took 6 to 11 minutes. Two more
  Long and Epic runs: repairs sent to the setter's chapter, 2 of 6 and 0 of 6 (the repair only set the fact again);
  sent to the reader's chapter (`Refused.call`), Long 4 of 6, Epic 3 of 6, two Epic misses being one call lost (an
  unreadable chapter rewrote the story from call 1; a 120 s timeout failed the draft). With the repair hint
  (`Refused.hint`) and a failed call asked again alone (`rpg-director-quests-long-epic-retry-2026-12-06.json`,
  80 minutes): Long 4 of 6 (67 %), Epic 5 of 6 (83 %), both over the 60 % target. Long's misses: the truth before
  its reveal (c1s4) and a new place with no road; Epic's: a point placed nowhere. The impossible brief was refused
  as `cannot`, the oversized one as `binding` (Long) and `story` (Epic); no secret in a prompt. Judge over the 9
  ready: stakes 3.9, choice 4.1, surprise 3.1, no errand list. An Epic draft took 4 to 12 minutes (5 to 12 calls).
