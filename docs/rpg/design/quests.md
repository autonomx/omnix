# RQ-5.4 Quests: several steps, real branches, and the possibility of failing

## What the player experiences

A quest has steps the journal shows one at a time, sometimes with two ways forward ("convince the warden, or find
the back way in"). Quests can fail: a deadline passes, someone dies, the player sides against the giver. People in
the world offer quests in conversation (a `QuestOffered` from the dialogue plan), and the world's pressures create
side quests ("the roads are dangerous: clear the wolves from Skybridge Pass").

## Rules

- Quest model: `steps[]`, each with `conditions` (reach a place, talk to someone, hold an item, defeat a creature,
  pass a check, a pressure below a value), optional `branches` (alternative steps that complete the same stage),
  optional `deadline` (in-game hours) and `fail_conditions`.
- Progress is evaluated after every turn's changes (step 5) and world tick (step 6): a step completes when its
  conditions hold; the quest completes when its last stage does.
- Failure: a deadline passes or a fail condition holds → quest `failed`, a journal beat, and the giver's
  relationship −10 (unless the failure was the giver's own doing).
- Rewards as authored (coin, items, XP, relationship); defaults by step count when not written.
- Pressure side quests: when a pressure reaches 60 severity and no active quest targets it, a quest is offered by a
  person in the pressure's region whose role fits (guard, guild, elder) with a lever as its goal ("defeat 3 echo
  wolves"). At most one open pressure quest per pressure; ids are seeded (`next_turn_id("rpg.quest.arc")`).

## State it changes

`QuestOffered`, `QuestAccepted`, `QuestStepCompleted`, `QuestBranchChosen`, `QuestCompleted`, `QuestFailed`,
reward changes (`CoinChanged`, `ItemAdded`, `XpGained`, `RelationshipChanged`).

## Scenarios

Offer in conversation → accept → two steps → reward; a branch taken; a deadline failing a quest; a pressure crossing
60 producing a side quest that defeating creatures completes and that lowers the pressure.

## Out of scope

Quest chains across campaigns, procedurally generated main quests.

## As built (RQ-5.4, part 1)

A world authors a quest's `steps` (`rules/quest/progress.py`): stages done in order, each `all_of` conditions or
`any_of` alternatives (the branches); a condition is `reach` a place, `talk` to someone (a `DialogueExchanged` this
turn; with `about`, the hero's words must touch one of its words), `hold` an item, `defeat` a creature `count` times (tallied from won fights in `progress.counts`) or pass a
`check` (a `CheckResolved` not failed, of that kind and target). `_quests_advance` judges them after the turn's
changes and world tick (`session/turn/run.py`), and after a `world_tick` turn, so a deadline can run out while the
hero is away. The changes: `QuestProgressed` (the tallies), `QuestStepCompleted` (the stage, the branch taken and the
next objective, which the log shows), then `QuestStatusChanged` completed with the rewards (`quest_rewards`: coin,
items, and the XP named or 50 per step), or failed when `deadline_hours` have passed since `accepted_at_minute`
(stamped when the quest becomes active, at the opening for the quest a campaign starts on), with the giver's regard
−10 (`RegardChanged`). A quest without steps advances by its places, as before (`arrival.py`). On a dialogue turn
what the exchange led to is said after the person's line (`aftermath`), less the quest's own notices
(`QuestNotice`: a step done and the next, a quest complete), which the turn's What changed card shows (storytelling.md, 4). The starter world authors steps on three
quests (the tavern rumor, ask Bran or Mira; the cellar rats, three then the report; Elara's job, with a day's
deadline). A quest offered in conversation (RQ-2.2) fails against whoever offered it. Not yet: `fail_conditions`
beyond the deadline, a pressure below a value, and pressure side quests (part 2).

## As built (RQ-5.4, part 2)

A pressure's `levers` have a grammar (`world_play_sections.PressureLever`, checked at release against the bestiary
and the quests): `defeat:<creature id>` pulls once for each such creature felled, `quest:<quest id>` when that quest
is completed, each by its amount (`lower` or `raise`). After the quests have moved, `rules/pressures.py`
`lever_pulls` reads the turn's changes and `world.causal_runtime.pull_levers` moves the severities as one replayable
`lever_pulled` event at the runtime's tick (the history still replays to the same state; the next pressure tick
judges statuses, so a pressure eased below its resolution threshold resolves); `PressuresMoved` (49 types) carries the
runtime the pull left. `pressure_offers` then raises a side quest for the pressure of the hero's region when it is at
60 or more and no open quest answers it, offered by a person with the hero whose role fits (a guard, a captain, a
watch, a guild's, an elder...): defeat the strongest of its `defeat:` lever creatures below the hero's level, else
one of their level, never a boss, none fitting no offer yet (encounters.md; as many as push it back by 20, at most 3), then a word with the giver; 10 silver and the experience of its
steps. `QuestOffered` carries the new quest's row; accepting a title offered again takes the open offer. None of it
runs on a refused turn, a question back or a rewind (`session/turn/run.py` `turn_consequences`). Before this nothing
pulled a lever, so a pressure only ever rose. The starter world's levers were prose ("defeat the bandits at the
mill") and are now in the grammar (the quarry crate that raised its pressure had no deed behind it and is gone).
The balance simulation does quests of steps and takes a conversation it cannot play (no model) as answered; with
side quests the purse and the quests done are inside their bands. Not yet: a pressure below a value as a step
condition, fail conditions beyond the deadline.

## As built (with RQ-5.5)

A side quest from the pressures is offered one at a time and at most one a campaign day (`PRESSURE_QUEST_EVERY`,
from the last one's `offered_at_minute`): the hero's region's pressure first, else the most severe elsewhere, so a
hero whose home is safe is still asked about the roads beyond it. A `defeat:` lever pulls only the pressure of the
region the creature fell in (a world's derived pressures list every creature in every region); a `quest:` lever is
the quest's, wherever it was done.

## As built (the Aurelia playtest, 2026-10-26)

A quest's steps are a play section (`world_play_sections.QuestPlay`, written in **How It Plays** beside the economy,
routines, knowledge, pressures and bestiary): each step a summary and one or more `ways` (more than one: the quest
branches there), each way all of its conditions. The canon keeps them in the rules' own shape, beside the quest's
title, objective, places and rewards (`quest_canon_fields`: one way is `all_of`, several are `any_of`), so a world that
wrote steps in its canon (the Market Road) reads them back as its section (`quest_play_of`). A step's conditions are
checked at release: a place, person, item or creature the world lacks, or a check the game does not have
(`rules/checks.CHECK_KINDS`), is a finding. A quest can name its giver and a deadline. A new condition, `companion`
(someone named, or `anyone`, in the party), ends Aurelia's first night when a first companion is chosen. World Forge
drafts no steps: they are the author's, or since 2026-12-28 made from the quest's objective at launch. A way may say what came of it (`told`): the rules tell it when it is taken
(an ending's branch, a choice's consequence), and the canon keeps such a way as `{"all_of": [...], "told": ...}` among
the step's `any_of` (`progress.step_ways` reads every shape). What the hero's quests ask now leads the play screen's
suggestions (a creature to fight where the quest meets it, a place to set out for, someone here to talk to), and a
pressure's next side quest waits a day from when the last ended (`ended_at_minute`).

Aurelia's author wrote every quest's steps: before, each was places only, so the finale (confront Malrec, choose the
gate's fate) was done on arriving at the Hollow Meridian. Now the first night is reach the village, register with Miri,
choose a companion; the phone is Brindle's to mend, then followed to the ruins, then named by Elyra; the bridge is
Vael's vow, the crossing, and the gale spirit kept faith with (a word, a climb, or the mantas driven off); Orik's
daughter's memory is his story, the Loom, its Rootbound Knights (fought, or their broken oath named), Elyra's
restoring and the way home; the princess's engine is her summons, Valecourt, and the choice (repair, dismantle,
democratize); the finale is the Moonroot Key (Orik's quest's reward), the descent, Malrec, the Hollow Archon, and the
gate closed, kept open or made a guarded bridge.

## Somebody the quest needs dies (Q-838, 2026-12-21)

A step with several ways goes on by the ways that are left. When every way of the open step needs somebody who is dead,
the quest fails, its giver trusts the hero less, and the turn says who died and that it can't be done without them. Only
the open step is judged, after what the turn itself did, so what somebody gave before they died counts. Somebody who is
only away can come back, and fails nothing. A quest with layers has its own rule
([deep-quests.md](deep-quests.md), section 2).

## As built (the Vesper-9 playtest, 2026-12-22)

- One try does one quest's step: the one the player's line named, else the first that asks for that check. Before, one
  bluff at a door could finish two quests' steps.
- A story's stage needs something done by the hero. A way that asks only for facts an earlier stage sets is refused
  (`story_package.checked_stages`), and the prompts say so: the main story used to finish itself.
- Whom an open quest sends the hero to can be found: they stay in the reader's prompt however crowded the scene, the
  quest says where they are now, and "I go to Inspector Vale" looks for them (`intent._in_prompt`, `_away_named`,
  `requests._whom_to_find`). A person a step describes but the scene doesn't hold ("Kestrel's frightened insider") is
  met by that step's check, not asked about.
- Asked where a quest leaves the hero once none is open, the game names the last one finished (`requests.status`).
- An author's or a story's "the hero" is stored as "you" in every line the player reads (`wording.to_the_player`).

## As built (the Hollowmere playtest, 2026-12-28)

- **A quest done for a group's own person counts with the group.** When it completes, the hero's standing with the group
  its giver answers for (`consequences.group_members`) rises by 5 (`QUEST_STANDING`): four such quests make "respected"
  (20). A new band is told ("The Crown now regards you with respect."). Not for a broker's job, which has its own +2,
  nor where the author wrote what the quest's facts do to that group (`fact_effects`' `standing`). Before, only crimes,
  authored facts and brokers' jobs moved standing, so in a World Forge world backing a candidate was worth nothing.
- **World Forge quests get steps.** A forged world's quests were places only, so each was done on arrival. Steps are now
  made at launch from the quest's written objective, sentence by sentence (`genesis/worlds/quest_objectives.py`;
  [world-forge.md](world-forge.md), 4g): a word with the people it names, a try at the place it names, the choice it asks
  for, and last the word with the giver. "From one place to another" is being at the first, then the try at the last.
  A try there other than looking about counts only when its line was for that quest (a `check` condition's `about`):
  hiding from the watch finished an escort. A quest that says it is paid and not how much pays a sum by its steps. A
  sentence that would give a secret away is left out. A choice ("wake it, tune it, or let it sleep") is told to the giver, one way each.
- **One card per choice.** A step with several differently told ways, or the last step of an act, is a choice: its cards
  are the ways' own words, and "Ask Hesk about it" alone takes none. A step with one way by word shows that way's words
  too. A finished job's card is "Tell Orik it is done". Where somebody wants coin or persuading first, the cards are
  **Pay** and **Persuade**.
- **Said in the player's words.** A line that says what an open way says does that way, with the person it is with, however
  it was read; so does a try, a purchase or a deal the step asks for. One try still does one quest's step.
- **What an earlier choice closed stays closed.** A way that stands on the other side of a choice already made, or on a
  thing only the way not taken gave, is neither offered nor counted (`progress.hero_ways`, `left_behind`). Handing over
  the thing a way is about takes that way.
- **A way asks one act of the hero.** All of a way's conditions must hold on one turn, and a turn is one act, so a way that
  asked for two could never be done; the story writer is refused such a way, and an old one asks only for what is left.
- **Taking one on.** "I'll take the job" takes the quest the one spoken to offers, one quest put to several people is found
  by its own giver, and a quest can be asked about by name before and after it is taken. A person asked for work, asked
  what is wrong or offered help tells the quest they have, wherever they stand. Somebody a quest still needs is neither
  sent away by the game master nor kept indoors for good.
- **Told where to go.** A bounty tells the ground where its creature lives, only ground the hero can reach; the way into a
  hidden place is told as the road it comes out at. "3 of 5 so far" is told as the count moves.
- **Deadlines** are told in the log and on the card, with the day and the hour (`rules/quest/due.py`).

### Kept from the giver

A story can end without its giver being told how. That quest is done, and its giver speaks as one who has never heard how
it ended (`never_told_how_it_ended` in the dialogue plan, `rules/dialogue/quests_told.py`), not as one who knows. Whoever
was there at the end knows it as the hero settled it (`how_it_ended`); nobody else is given the ending.
