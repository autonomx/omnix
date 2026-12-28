# Game master directions: the player tells the game master what they want next

Status: **built and committed, 2026-12-07.** Owner decisions Q-49 to Q-55 (roadmap §7) are below. The direction
prompt (`rpg.game_master.direction` version 5) was measured with Haiku low (Gates, below).
The Game Master panel this lives in: the play header's Game Master button opens it, with "Direct the story" (pace,
danger, tone, each with "As usual"; the directions box), "Write a quest" (`director-quests.md`) and "Ask the game
master" (EV-0).

## What the player experiences

In the Game Master panel, under "Direct the story", a box: *Tell the game master what you want next.* The player
writes a direction in their own words, as long as they like: "make the next scene a chase", "I want to run into
Mara again", "something strange should happen at the docks tonight". The panel lists the player's directions, newest
first, each with where it stands: **Waiting**, **Taken up on turn N; still standing**, **Done on turn N**, **Could not
yet: <reason>** or **Withdrawn**, and a Withdraw button on the ones still standing. It never shows what the game
master planned (Q-54).

A direction is a wish, not a command. The game master works it into the world as it would its own ideas: a
complication, a fact, an encounter, a quest offered. It never writes the hero's actions or their outcome, and it
does not break the world's rules or tell a secret.

## The rules that decide it

- **A direction is noted by a turn that takes no time** (action type `direction`, `DirectionGiven`, owned by
  `rules/direction.py` under the `note_preference` mechanic): undone by rewind. Withdrawing is a turn too
  (`DirectionWithdrawn`). As many may stand as the player likes, each as long as they like (Q-1129); only an empty one
  is refused (409 `direction_refused`, with the reason). Ids are sequential and carry
  a hash of the words (`direction:N:<8 hex>`), so a rewind that numbers again cannot match an answer meant for a
  different direction; the same words given again are the same wish and keep its id. The section keeps the last `DIRECTIONS_KEPT = 12`, trimming the oldest closed ones.
- **It calls the game master.** A turn whose changes include `direction_given` is the trigger reason `DIRECTED`
  ("the player gave a direction: answer it if the world allows"), so the direction job runs after it commits. As a
  turn it counts against the player's hourly model budget (Q-52).
- **The direction is untrusted text in the prompt**, as world text is: the call's context gains `DIRECTIONS`, the
  standing ones. The reply may mark a proposal `answers: <direction id>` and `fulfils: true`, and may list
  `directions: [{id, could_not}]` for ones it cannot answer now. One call may answer several (Q-51), within its
  proposals.
- **Nothing reaches the campaign except through proposals.** The proposals keep the closed kinds and every check they
  have (ids exist, no secret, no protected person moved, budgets), and the next turn folds them in through their
  owning rules. A proposal that answers a standing direction carries `direction: <id>`, and its fold is neither held
  to the game master's daily event limit nor counted against it (Q-49: `allows`/`counted` with `answering`), while
  the direction awaits (`direction.awaits`: standing and not yet taken up). Once one answering event folds in, the
  direction is taken up, and an ongoing direction that keeps standing is answered by events the day counts. A
  direction with an answer pending is not tagged again by a later call (`direction_call._answer_pending`), and the
  call strips any `direction` key the model writes into a payload. (Q-55.) The scene's one complication is lifted for it in the same way (Q-1128). Two direction jobs of one campaign may run at once (the llm pool runs two): both can read
  "no answer pending" and tag, so at most one more batch of up to 3 events goes free, once per direction.
- **Where a direction stands is folded in like any proposal.** The call adds one `gm_direction` proposal per
  direction it answered or could not answer; `FOLD_IN_OWNERS` folds it last, through `direction:fold_direction`, with
  the ids folded before it. If a proposal that answers it was folded, the direction is **done** (`fulfils`) or
  **taken up** (still standing); otherwise **could not**, with the reason (cleaned of secrets, Q-53), and it keeps
  standing. A direction stands until it is done or withdrawn: it never lapses with time (Q-50). An outcome whose text
  no longer matches the standing direction (rewound and given again) is refused.
- **A limit that held an answer back is named** (2026-12-27): when what answered a direction was refused for the
  scene's one complication, the breath after a peak or the day's limit, the panel says which. Any other refusal keeps
  the general line, since it could give away what was planned (Q-54). The refusal is kept on the recorded
  `gm_direction` (`refused`), so a replay reaches the same reason.

## The state it changes

`simulation_state.direction.directions`: `[{id, text, given_turn, status, taken_turn, reason}]`, with `status` one of
`waiting`, `taken_up`, `done`, `could_not`, `withdrawn`; the field is named once in `DirectionSection`
(`foundation/state/sections.py`). Document version 22 (`session/campaign_state.py`, upgrade `_to_v22_directions`)
adds the empty list. Changes: `DirectionGiven`, `DirectionWithdrawn`, `DirectionAnswered`, written only by the
reducer.

## What the narrator is told

Nothing about the direction itself. The narrator phrases what the turn committed, as now: a chase that the game master
set up arrives as an encounter or complication, and the narrator tells that. A direction never reaches the narrator's
prompt (pinned by a playthrough).

**What the load folded in is told on that turn** (Q-1130, 2026-12-27). The rule that takes a proposal gives the line
that tells of it (`Folded.told`), which the turn puts before its own lines, for the narrator to tell; a refusal, a
question back and a return to the campaign show it as the game's own line, and a person who answers is followed by
it. It is in the day's journal with who was there (`told_at_the_start`), so the storyteller and those people know it
on the turns after. Until then a complication took effect with nothing said of it: the player saw "Done" beside a
direction whose event they were never told. Another's own move (`fold_move`) is told as people's comings and goings
are, when time next passes.

**Someone sent somewhere** (direction prompt version 12, 2026-12-22): what they are doing there is only what anyone
could see ("waiting by the kiosk"), never a thing they hold for the hero or a secret they carry. A playtest's person
stood with "a sealed envelope for you" that no rule had, so nobody could hand it over. The move holds for a day
(routines.md); then their own day has them again.

## Owner decisions (roadmap §7, 2026-12-07)

- **Q-49 Daily limit.** An event that answers a direction is neither held to `events_per_day` nor counted against it.
  (The owner rejected the recommended "one event past the limit".) Only until the direction is taken up (Q-55).
- **Q-55 Once taken up** (raised by the review, owner as recommended). Q-49's freedom lasts only while the direction
  awaits: once an answer folds in, a direction that keeps standing ("more storms from now on") is answered by events
  the day counts, and one with an answer pending is not freed again. A standing direction never lifts the limit for
  good.
- **Q-50 How long a direction stands.** Until the game master fulfils it or the player withdraws it. Whether one is
  fulfilled depends on the direction: the game master says so when it answers (`fulfils`).
- **Q-51** One call may answer several directions. **Q-52** A direction counts against the hourly model budget.
- **Q-53** The game master answers only through what the hero knows; one it cannot answer without a secret records
  "could not", with no secret in the reason. **Q-54** The panel shows the status and turn only.

- **Q-1128 (2026-12-27; changes Q-49) A scene's one complication.** It no longer holds back what answers a direction
  not yet taken up, nor counts it. For the game master's own ideas a scene is one visit to a place on one day: the
  count goes when the hero leaves or a day begins. It had been kept per place for good, so a place had one
  complication a campaign, and a player's "a dangerous man walks in" could never happen there.
- **Q-1129 (2026-12-27) How many, and how long.** No limit on either. The reply may be longer when more than three
  stand (`direction_call.reply_tokens`); one call still proposes at most three things, so many are answered over time.
- **Q-1130 (2026-12-27) Told when it happens, and which turn it is.** What the game master made happen is told on the
  turn that takes it in, a return included. The play screen's header shows the turn number, and a direction's "Done on
  turn N" is that number: the turn that told it, or for a return the turn last played, since a return counts none.

## Tests

- Unit (`src/tests/unit/rpg/test_game_master.py`): give, limit, withdraw, v22 default; the Q-49 bypass; fold order and
  statuses, the stale-text refusal; the call's `gm_direction` outcomes.
- Playthroughs (`src/tests/rpg/playthrough/test_game_master.py`): a direction answered through the next turn with the
  narrator never seeing it, its event given to the narrator, in a return's recap and on a refused turn (Q-1130); could not, the limit and withdraw; rewind takes a direction back.
- Web (`RpgGameMasterPanel.test.tsx`): give, withdraw, a refusal shown.
- Model (`scripts/rpg_direction_eval.py`, Haiku low, 2026-12-07, `docs/measurements/rpg-directions-2026-12-07.json`):
  8 directions x 3, each to a fresh Aurelia campaign in Starfall Village, asked as the job asks and folded by the next
  turn. Prompt version 5: the five the world allows taken up or done 13 of 15 (87%; Wilson 0.62-0.96; provisional
  target 80%); the crown and the gold never done (6 of 6 "could not", each with a plain reason); "tell me Orik's
  secret" answered only by offering his quest (1 of 3) or turned down; no secret in any prompt, reply or reason; every
  reply parsed; median call 4.5 s. The first run (prompt 4) took up 2 of 10: models wrote `answers` as
  `{"id", "fulfils"}` (now read, `direction_call._answers`), and set encounters in the village, which the fold
  refuses (now left out of KINDS there and dropped by `checked`, and the prompt says a chase or a threat where
  people live is a complication). The narrator is never called on a direction turn, so no narration gate applies.
