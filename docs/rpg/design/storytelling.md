# Storytelling depth: the RPG tells a scene, not a summary

Status: **plan, accepted by the owner 2026-12-04.** Items are built in the order below and ticked off here as they
land. The rule that governs all of it does not change: deterministic code decides what happens, and the model only
tells it (roadmap §4, §7). Nothing here lets a line invent a reward, a task, a secret or a state change.

## Why

Playing Vesper-9's *Last Call at the Undertone* (2026-12-04) showed the gap against the Storyteller app, where the
player can take over a character and stay in the scene:

- **People answer with a bare quote.** The person's line is "one or two concise spoken sentences", capped at 90
  tokens, with "only the words they say: no … narration" (`session/turn/dialogue.py`, `_LINE_PROMPT`,
  `_LINE_OPTIONS`). There is no gesture, reaction or room around the words.
- **The narrator recites lore.** The narration engine builds its prose from the world's own sentences, and its claims
  are checked against them (`narration/narrative_engine/writer.py`, the claim ledger). The safe output is the lore
  entry itself: "His clothing, posture and working gear reflect his place in the surrounding community."
- **Game notices read as story.** Quest progress ("A Clean Signal: Show Brother Static… Next: …") and the plain look
  facts appear as narrator turns in the chat.
- **Each turn starts afresh.** The speaker gets little of the scene so far, so a conversation does not build.

The Storyteller has a fiction-writer prompt, pages of 400 to 800 words, a reply length setting (Auto, line, few,
scene, page; `apps/story/prompts.py`), and player moves that are attempts it narrates.

## The six changes

### 1. A person answers as a small scene

**Done 2026-12-04.** The prompt (`rpg.ai_compact_dialogue.plan` v11) asks for what they do, then their words in
quotes, at 250 tokens. `_scene` splits the answer: the action is the turn's narration (a narrator block before the
line), the quoted words are the speaker's message (so voices, EV-13, read only the words). The plan check reads both
parts. Haiku (low effort) answered Brother Static with a gesture at the bar lamp and two to four sentences of speech.

The person's reply is one or two sentences of action and body language, then their words, at about 250 tokens
instead of 90. The plan still decides what they may say (`rules/dialogue/plan.py`); `line_keeps_the_plan` still
refuses a secret or an invented task; the plan's own line still answers when the model cannot.

- Where: `session/turn/dialogue.py` (the prompt, the token budget, `MAX_LINE`, the parse of what comes back);
  the narration block it becomes (`narrative_engine_bridge.py`, the `dialogue` block).
- Open: whether the action part is the narrator's block and the words the speaker's (better for voices, EV-13), or
  one block with the speaker's words marked inside it.
- Proof: a playthrough line to Brother Static comes back with action and speech; a secret is still refused.

### 2. A narration style setting

**Done 2026-12-04, kept on the play screen rather than in the campaign.** A setting stored in the campaign document
would be a change outside a turn (or a new document version) for something that is presentation only, so the play
screen keeps it (`web/src/features/rpg/rpgNarrationStyle.ts`, a Narration choice beside Submit) and names it on each
turn (`X-Omnix-Rpg-Narration-Style`). The turn runs in its scope (`narration/narration_style.py`), and the narration
written after the commit inherits it. Vivid is the default and is the narrator's behaviour before the setting; Brief
asks for the fast profile (25 to 90 words), Immersive for the cinematic one (180 to 350); an important turn still
deepens (`adaptive_profile`). A person's answer is asked for a length in words per style (`DIALOGUE_LENGTHS`), with a
token budget of 200, 300 or 500. Haiku (low effort), on Brother Static: about 45 words at Brief, 110 at Immersive.
No field in the create-campaign wizard: the choice applies to every campaign on that browser.

The campaign settings gain **Narration: Brief / Vivid / Immersive**:

- **Brief** is today's length.
- **Vivid** is a short paragraph with sensory detail and reactions.
- **Immersive** is scene-length, closest to the Storyteller.

It sets the length and texture asked of both the narrator and the person's line. It is presentation only, so it is
stored with the campaign's settings and never changes the rules or the state hash.

- Where: the create-campaign wizard and in-game settings (web), the campaign's gameplay settings, the narration and
  dialogue prompts and their token budgets.
- Proof: the same turn at each setting asks for a different length; the rules' outcome is identical.

### 3. The narrator paraphrases lore

**Done 2026-12-05 (owner: yes, roadmap §7 Q-14).** `claims._semantic_support` matches an explicit claim by subject:
the entities its cited evidence is about (`entity_refs`, whose ids carry their names). A claim that names its
subject, or cites evidence about a single subject (the scene it tells), passes in any words; one that names someone
or somewhere the evidence is not about, and does not mention, is refused; evidence with no subject keeps the wording
check. Unchanged: the authority and scope checks, the rules' facts (`_unsupported_material`: amounts, levels, gains),
and secrets, which never reach the prompt. The narrator's prompt (`rpg.narrative_provider.system_prompt` v6) and the
writer's rules ask for the scene in its own words, in the second person, never reusing the evidence's sentences, and
the revision feedback no longer asks for claims "close to its wording". Haiku (low effort), a look at the Undertone,
twice: "letting the bass rolling up through the floorboards settle into your chest"; the lore's sentences did not
recur, and both answers passed the validator. Trade-off: an invented detail about the cited subject itself now
passes the claim check, as it largely did under two shared words before.

**The turn's own outcome (2026-12-22).** Its evidence is about the people and creatures it names
(`shadow.runtime_evidence`, `_told_of`), so what happened to them is matched by subject too; an outcome that names no
one keeps the wording check. A claim about the turn may name where it happens, and those the turn is about are no
strangers to any other claim.

The place and the people present go to the narrator as **source material**, and it is asked for a second-person
scene in its own words. Claims are checked **by subject** (it may say the Undertone is a nightclub in a pump
chamber, in any words) rather than by wording. Secrets stay out of the prompt, as now (owner decision Q-12).

- Where: the narrative engine's writer and claim ledger (`narration/narrative_engine/`, `response_generation/`).
- Owner question: the claim check is part of a settled decision (narration is checked against what happened). This
  keeps the check and loosens only how a claim is matched. Confirm before building.
- Proof: the look narration at the Undertone does not repeat the lore's sentences; an invented fact is still refused.

### 4. Game notices leave the story

**Done 2026-12-04, for quest progress.** Quest notices are `QuestNotice` lines (`rules/quest/progress.py`): the
narrator and the journal are still told them, and the chat leaves them out (a person's aftermath, a fixed result);
the What changed card shows the step and the next. The presentation layer now keeps a narration message as the
narrator's instead of relabelling it a person's line. The plain account of a look was already replaced by its
narration once that arrives (`rpgTurnUiStore.ts`). Other fixed lines stay for now.

Quest progress, the plain account of a look and other fixed lines appear only on the **What changed** card (the
outcome facts), not as narrator turns. The chat reads as continuous fiction; the card keeps the game's account.

- Where: the fixed narration a turn publishes (`session/turn/run.py`, `publish_fixed_narration`), the turn's outcome
  facts (`narration/presentation/outcome_facts.py`), the web's turn entries (`web/src/features/rpg/rpgTurnEntries.ts`).
- Keep: a clarification ("I don't see a bartender here…") and a refusal stay in the chat; they answer the player.
  A clarification asks only what the line leaves open and never supposes a thing not in the scene is here (the
  2026-12-06 playtest: "Do you want to eat the broth Brother Static slid over…?", broth no one had).
- A free action (what no rule decides) is told as an attempt with what is here and what the hero carries
  (`session/turn/resolution.py`, `FREE_ACTION_TOLD`), named by the player's own line, so a telling of the attempt is
  held to something: nothing neither here nor in the pack comes to hand, and no wound, goods or mind changes. It was
  told "You do so. … nothing comes of it that the world keeps", and the narrator served a meal of that broth and
  added "the world keeps no record of the moment".
- Proof: after the first step of *A Clean Signal*, the chat has the person's line and no quest notice; the card has
  the step and the next one.

### 5. Lines in quotes are spoken in character

**Done 2026-12-04.** The intent prompt (`rpg.turn_intent.readings` v5) reads words in quotation marks as the hero
speaking: talk, to the person named or addressed or the one being talked with, unless the action around them is
another deed ('"Stand back!" I swing at the guard' is an attack); a quoted question is asked of the person, never
recalled as lore. The dialogue prompt tells the speaker that the quoted words are the hero's own, to answer and never
reword. Haiku (low effort) read five of five quoted lines as meant, and an unquoted "What do I know about…?" stayed
a lore check. The chat already shows the hero's line as typed.

A line with quoted speech, such as `"Rough night?" I slide onto the stool`, is the hero speaking: the narration tells
it as the hero's words and action, and the person answers it. Plain "I ask…" keeps working.

- Where: the intent reading (the quoted words are the hero's line to the person addressed), the dialogue plan (the
  hero's words), the narration prompt.
- Proof: a quoted line to Brother Static reaches him as speech, and the narration keeps the hero's words as written.

### 6. Scene continuity

**Done 2026-12-04.** `rules/dialogue/scene.py` (`scene_context`, pure) gives the line's writer `this_scene` (the
exchanges of the last 8 ticks with anyone still here, oldest first, each saying who answered), `earlier_with_them`
(two older talks with this speaker), `just_happened` (the game's account of the hero's last two turns, from the
day's journal) and `mood` (the part of the day and how far the talk has gone). It replaces `recent_exchanges` in the
dialogue prompt (`rpg.ai_compact_dialogue.plan` v13); nothing is stored. Haiku answered a question about another
person present, and one about Oren, from what was said in the scene.
Not yet: the speaker's past gestures (item 1's action) are not kept, so a gesture can recur ("sets down a chipped
mug" twice). Keeping them changes what an exchange stores, a new document version; raise it before building.

The speaker gets the last few exchanges of this scene and its mood, so a conversation flows instead of restarting.
`recent_exchanges` exists in the plan; this widens it to the scene (the narrator's last beat as well as the spoken
lines) and adds the scene's mood as a short phrase.

- Where: `rules/dialogue/plan.py` (`recent_exchanges`), the dialogue prompt, the narration context.
- Proof: two lines in a row to the same person: the second answers in light of the first and repeats none of it.

## Order

1 and 4 first (the biggest change in feel for the least work), then 2, then 6 and 5, and 3 after the owner's answer.

## Checking

Focused tests per change (owner, 2026-12-04: no full gate runs for these): the dialogue and narration unit tests that
cover the changed module, plus one playthrough scenario at the Undertone. Prompt changes are model-dependent, so each
one ends with a short real-model look at a few turns of *Last Call at the Undertone*, compared before and after.

## Out of scope

- A different narration model (a separate choice; compare the live RPG's model with the Storyteller's first).
- Letting the model decide outcomes. It never does.
