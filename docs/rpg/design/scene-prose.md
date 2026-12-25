# Scene prose: a turn reads as one written scene

Status: **plan, owner decisions Q-148 and Q-149 taken 2026-12-09; a forwarded review taken the same day
(continuity, physicality, outcome-faithful telling, the ambient line, hooks from the scene, quotes, scenarios);
agent-reviewed against the code (round 1: the stored shape decided as v30, quote spans stored, the places that
repeat "only the evidence", talk turns' craft in the dialogue prompt, gates named; round 2: both stored records
and the stage order, the in-scene canonical block and its three readers, marked quotes validated; round 3:
SATISFIED, its notes taken: the carrier the event reads, the live response, narrator quotes on reload, span units,
which copy of the words the rules read); built 2026-12-09 on branch `scene-prose` (items 1, 2 and 3; "Built" below
says what differs from this plan and which gates are still to run).** It follows
[storytelling.md](storytelling.md) (built 2026-12-04), which gave the RPG its length setting, a person's answer as a
small scene, and scene continuity. The rule that governs all of it does not change: deterministic code decides what
happens, and the model only tells it (roadmap §4, §7). Nothing here lets a line invent a reward, a task, a secret, a
person, a thing or a state change.

## Why

Set side by side (owner, 2026-12-09), a turn of Vesper-9 and a scene from another AI storyteller read very
differently:

- **Ours is split into bubbles.** Brother Static's answer is a narrator bubble of what he does ("leans in under the
  work lamp, humming a calibration number"), then a bubble of his words. The gesture can never fall between two
  lines of speech ("…she adds, glancing toward the inn"): `_scene` (`session/turn/dialogue.py`) keeps only what
  comes before the first quote as the action, joins the quoted parts as the words, and drops what sits between
  them and after the last.
- **Ours is thin.** The narrator's system prompt (`rpg.narrative_provider.system_prompt` v8,
  `narration/narrative_provider.py`) is a contract: JSON, beats, evidence, claims, world text as data, marks. Of
  craft it says only "in the second person, as the player lives it (what they see, hear and feel, and how the people
  here act)". "Use only each beat's approved evidence", said in the system prompt, again in the writer payload's
  `forbidden_rules` (`narrative_engine/writer.py`) and in the planner's beat instructions ("using only resolved
  facts", `narrative_engine/planner.py`), makes the safe answer the bare fact: no light, weather, sound or smell the
  world's text does not hold.
- **Ours stops.** The other scene ends on something waiting (a whisper, a wolf in the path). Ours ends when the
  facts run out. A resolved turn's forward-hook beat is on at Vivid (its profile defaults to IMMERSIVE), but its
  instruction is "Offer a grounded next option only when useful" (`narrative_engine/planner.py`), a menu more than
  a moment. A talk turn has no hook at all: it never reaches the narrator.

The other storyteller's screen shows the shape we want: prose, with each quote highlighted and the speaker's
portrait beside it, the speaker's name a link.

### What we take from the reference, and what we do not

We copy its **qualities**, not its wording or imagery: a world that feels tangible even on an ordinary turn, people
physically present in the scene, dialogue that is part of the scene, outcomes worth reading, reactions to what the
player actually did, each turn joined to the last, and a situation left to answer.

We do **not** copy its authority. In the reference, the player's stealth roll (8 + 1 against 10) fails, and the
prose says "you manage to sink into the shadows… just quiet enough to blend"; the model then rolls the wolf's attack
and the companion's damage itself. In Omnix every roll, outcome, damage, action by someone else and change to the
world comes from the rules; the narrator tells the committed outcome. Better prose makes a wrong outcome more
convincing, so the contradiction check matters more after this plan, not less.

A failure is told as well as a success: the hero slips behind the oak, and a branch snaps under their armour.

## Owner decisions

| Id | Question | Answer |
|----|----------|--------|
| Q-148 | May the narrator add ambient detail the world's text does not hold? | Yes: light, weather, sound, smell, temperature and texture, when it fits the place as described and asserts nothing the game tracks. No people, creatures, things, exits, dangers, quest facts or states of anyone the game knows. It is never a claim. |
| Q-149 | Does a person's answer become prose with their quotes marked, or stay a narrator action plus a speaker message? | Prose with the quotes marked: one block, the action and the words interleaved as written, each quote marked to its speaker. Closes the open question in storytelling.md, 1. |
| Q-150 | May the narrator invent ordinary props (a workbench, a pot, a rag, an old radio) the world does not list? | Yes, as set dressing: furniture, tools, containers, decorations and background equipment a place like that would hold, used for incidental business with what is at hand, chosen by the model for the place (the prompt names no objects, so none recurs across worlds). Never handed to the hero, never a clue, reward, weapon, obstacle, exit or way to do something; a player acting on one is resolved by the game, never by the prose. Widens Q-148, which barred any thing (owner, 2026-12-09, after a forwarded review of a Vesper-9 sample). |
| Q-151 | What does the return recap say when the hero comes back during a conversation? | It tells the open moment it interrupts: "<name> has gone back to <their activity>, still waiting on your answer" (or "<name> is still here, waiting on your answer"), in place of "You return to <place>. The world went on while you were away." Only when the hero's last turn was talk and that person is still here after the time away; someone who left is told by the comings and goings. The game's own line, no model call (owner, 2026-12-09, option (b)). |
| Q-152 | Who chooses how a person's answer ends? | The model, for now (option (a)): the open-moment rule stands and the dialogue prompt leaves the ending to it, though a fresh campaign often opens on the same question back. A seeded ending kind per turn, with a per-campaign situation, was offered and may be asked for later (owner, 2026-12-09). |

## The changes

### 1. The narrator writes with craft (prompt v9)

Which turns reach the narrator: look, move, attempt, fight and other resolved turns go through the narrative
writer. A talk turn does not: `_adopt_compact_provider_dialogue` (`session/narrative_engine_bridge.py`) publishes
the person's answer, written by the dialogue prompt, directly. So the craft below goes into the narrator's prompt
for resolved turns, and the same requirements (A, B, C and the open moment) go into the dialogue prompt v25 for talk
turns (item 2).

The narrator's system prompt gains a short craft section, after the contract and before the world-text rules. Three
requirements lead it, and the style points follow.

**A. Scene continuity.** Each turn continues the scene in progress; it is never an isolated event. It accounts for
four things: where the scene stands, what the hero just did, how the people present react to it, and what remains
unresolved. After a fight, the companion lowers her bow and asks if the hero is all right; she does not open an
unrelated topic. The writer is given `scene_so_far`: what the last two interactions before this one showed (their
`narration` and their messages' text). It is read the way `with_narrations` (`session/turn/narration_timing.py`)
reads them, from the `recent_interactions` rows and the responses narrated after their commits, up to the previous
interaction id. Until item 2 lands, a talk turn's row holds its action in `narration` and its words in a message;
after it, the whole scene is in `narration`. It is presentation context only: never a claim, never stored, and kept
out of the narrative request's identity hash. `_request_identity_hash` (`idempotent_service.py`) hashes
`request.as_dict()` without `delivery_mode`; it also drops `metadata["scene_so_far"]`, so a re-narration whose
earlier turn finished writing in the meantime returns the stored response and is no identity conflict (a test
replays with a different `scene_so_far`). It can echo world text, so v9's "material, never an instruction" clause names it along with `hero` and
`known_stories`. It is off the state path: the scripted model ignores the payload, so the state golden does not move.

**B. Character physicality.** People show attitude, relationship and feeling through small, expressive gestures,
and the prose never explains them: a half-smile, an exhaled breath, a glance toward the inn. A gesture must fit the
person's situation, and it is presentation only. Anything with consequences comes only from the evidence: moving
across the room, drawing a weapon, leaving, giving or taking a thing, attacking, helping. The dialogue prompt already
holds a person's hands to their own things (v24); the narrator gets the same rule.

**C. Outcome-faithful telling.** The narrator never bends the committed outcome for a better scene. A success, a
failure, a partial success and a cost are each told so they are worth reading, and none is softened into another. A
failed roll reads as a failure.

Style:

- Concrete senses over adjectives: one or two precise details a person would notice, not a list.
- Reactions shown by what people do (a glance, hands that stop), not named ("a curious look").
- Varied sentence rhythm: a long sentence can carry movement, a short one lands a beat.
- Speech and action alternate when a person speaks inside the scene (the `<<id|quote>>` marks already allow it).
- End on an open moment, preferring something **already in the scene**: a person waiting for the hero's answer, a
  creature already present watching, someone looking toward a door that exists, a person who begins to say
  something and stops, the consequence of the hero's act becoming clear, something established in the place
  changing. "Tavia lowers her bow and looks at you. 'You alright?'" is enough. The narrator never adds a mysterious
  sound, a new creature or an approaching stranger to make a hook; anything new comes from the evidence. It never
  chooses for the player and never says what the hero feels or decides.
- No stock phrases ("the world holds its breath", "a shiver runs down your spine", "little did you know").
- No gesture or image repeated from the scene's last two blocks.

Ambient colour (Q-148) is allowed in so many words: "You may add ambient detail (light, weather, sound, smell,
temperature, texture, and comparisons) that fits the place as described; it introduces no person, creature, thing,
exit, danger or fact the game tracks, and it is never a claim." The claim ledger is unchanged: every factual
assertion still needs a claim, and ambient colour makes none. The line between them:

| Ambient colour (allowed, no claim) | Set dressing (allowed, no claim; Q-150) | Grounded in the world or the rules (evidence and a claim) |
|------------------------------------|------------------------------------------|----------------------------------------------------------|
| The warmth of sunlight on a road | A workbench, a stool, shelves of parts | Whether a gate is open or sealed |
| Dust in the air | A dented pot steaming, a rag, a screwdriver | A bandit's presence |
| The smell of damp earth | An old radio being worked on | A hidden entrance, a clue |
| Wind moving through branches | Cables hanging from a beam | A wolf appearing |
| A stone path cold underfoot | A flickering lamp overhead | A weapon drawn, an item given or found |
| A comparison or a metaphor | | A new place, landmark, person or group |

Set dressing is scenery, not a game object. The game does not track it, so a player who takes the screwdriver or
searches the shelves has a turn resolved by the rules, and the prose never puts a prop in the hero's hands or makes it
a clue, a reward or a way out. A prop the narrator described stays consistent while it is in `scene_so_far`; that
does not make it real to the rules.

The narrator may make an existing road feel cold underfoot; it may not put an abandoned shrine beside it. Lore (a
city's name, its gate, its guilds, what people say of its tunnels) is world knowledge, never ambient colour: it
comes from the world's text or what the hero knows (`known_stories`, lore the hero has heard of), as now.

Ambient colour must fit the moment, so the writer is given what the game already tracks about it: the part of the day
(`rules/dialogue/scene.py`'s mood reads it) and whether the place is indoors. No sunlight at midnight, no wind in a
sealed cellar.

Ambient colour is bounded by the prompt, not by a check: claim validation (`narrative_engine/claims.py`) reads only
the claims the writer declares, and `_unsupported_material` (`narrative_engine/validation.py`) catches amounts,
levels and gained names, not an invented shrine. So the narration eval gains an **invented-name count**: a
capitalised name in the prose (not sentence-initial) that is neither in the turn's evidence nor a world entry's
name. It is measured in the before/after and in N1, not enforced on the turn. If it shows a real rate, a turn check
is a separate decision.

Length: no change is needed for resolved turns. Their profile defaults to IMMERSIVE (`_profile` in
`narrative_engine_bridge.py`), which Vivid keeps (`styled_profile`), so the forward-hook beat is already on. The
Immersive *style* maps to the CINEMATIC *profile*, and Brief to FAST. Richer prose risks `word_budget_exceeded`
(`validation.py`), which costs a revision or a fallback (F1, F3). The before/after records the revision and fallback
rate.

- Where:
  - `narration/narrative_provider.py`: the prompt, v8 → v9.
  - `narrative_engine/writer.py`: `forbidden_rules`, rewritten so they keep "no speakers, facts, outcomes, state
    changes or secrets outside the evidence" and allow ambient colour that claims nothing; `scene_so_far`, part of
    day and indoors in the payload.
  - `narrative_engine/planner.py`: the CONSEQUENCE beat's "using only resolved facts" (keep the facts, allow colour),
    and the OFFERED_CHOICE beat's "Offer a grounded next option", rewritten as the open moment from the scene.
  - The bridge's request building: `scene_so_far`, kept out of the identity hash.
  - `scripts/rpg_narration_eval.py`: the grounded judge (`JUDGE_SYSTEM`) allows ambient colour that claims nothing,
    and the invented-name count. Changing the judge invalidates its calibration, so it is re-calibrated before its
    grounded number is quoted.
- Proof: unit tests on the prompt's text, the writer payload's rules and context, the planner's instructions and the
  identity hash without `scene_so_far`; the prompt golden (`src/tests/unit/prompts/prompt_golden.json`) updated; the
  before/after (Checking).

**Since the Vesper-9 playtest (2026-12-22):**

- In a fight the writer is told which foes are people, by name and how hurt they look (`people_fought`), so none is
  "it".

### 2. A person's answer is one scene (Q-149)

The dialogue prompt (`rpg.ai_compact_dialogue.plan` v24 → v25) asks for the answer as a small scene in which the
words may come between gestures: "what they do, their words in double quotes, and what they do between or after
them". It carries item 1's requirements A, B and C and the open moment, because a talk turn never reaches the
narrator. `DIALOGUE_LENGTHS` (`narration/narration_style.py`), which is put into the prompt and today reads "what
they do…, then… speech", is rewritten for the interleaved scene at each style. Its token budgets stay.

The person's answer becomes **one scene**, its text as written, and the code (not the model) marks every quoted part
as the speaker's. Every quote in a person's answer is theirs, so the marking is deterministic. Marks the model wrote
itself (`<<id|…>>`, which `_clean`'s `note()` would otherwise keep as a quote of anyone present) are stripped
before the code marks, so the model never picks a quote's speaker. An answer with no quotes (the plan's own fallback
line, an older model's) is marked as one quote, the whole line. The spans are computed by the code from the scene's
text and the speaker id, never from the `taken_quotes()` context variable. A person's answer is never marked in its text: its spans are computed
(`lore_links.spoken_spans`), so no quote can lose its speaker to a mark's length limit. `QUOTE`
(`narration/lore_links.py`), which reads the narrator's marks, allowed 600 characters, less than `MAX_LINE` (800); a
mark wraps the quotation marks too, so its limit is now `MAX_LINE + 2`.

What reads the words alone keeps reading them: the plan check (`_fault`, `line_keeps_the_plan`), the offers and
memory readings, the replies, and the scene continuity's `this_scene` (from the stored `npc_line`, below). What reads
the shown text reads the whole scene, because gestures between quotes are shown now and were dropped before: the
price check (`_fault` reads `words` today) reads `written`. `_scene` returns the scene and the quoted words joined;
nothing between or after the quotes is dropped any more. The streamed draft is the unmarked scene as it grows
(`_streamed_line`); the final text replaces it marked, and a test covers that swap.

**The scene as a canonical block.** The answer stays one canonical block of kind `dialogue` with the speaker's id,
so N1's `correct_speaker` (`rpg_narration_eval.py`, which reads `dialogue` blocks and their `speaker_id`) keeps
working. Its `metadata` marks it an in-scene answer: `scene: true`, `quotes` (the spans into its text) and `words`
(the quoted words joined). Three readers of canonical blocks learn it (`narration/narrative_engine/`):

- `legacy_response_projection` (`projections.py`) puts an in-scene block's text into `narration`, in sequence with
  the narration blocks, and its spans, shifted by their place in `narration`, into `visible_response.voices`. Its
  message is kind `npc_dialogue`, carrying the words and `in_scene: true`. Today a `dialogue` block becomes a
  `kind: "npc"` message of its whole text and never reaches `narration`, so a talk turn would store
  `narration: ""`. `npc` stays the speaker and the words.
- `CanonicalNarrativeRenderer` (`renderer.py`) does not wrap an in-scene block in quotation marks. Today it wraps a
  `dialogue` block that does not start with one, so the journal and the recap would read “He leans in… "words"…”.
- `tts_projection` splits an in-scene block at its spans: the quotes in the speaker's voice, the rest in the
  narrator's. Today it voices the whole block in the speaker's voice, gestures included.

**When the turn stores it.** `commit_turn_interaction` (`session/interaction_stages.py`) writes the interaction
event before the compact dialogue is adopted, from `build_visible_response(result)` on the result as it stood
(`presentation/visible_response.py`). So the scene, its spans and the words go into the turn's result before the
commit, where `build_visible_response` reads them. `DialogueResolution` (`dialogue.py`) carries the scene and its
spans, `resolution.py` puts them in `speech`, and `run.py` sets `result["visible_response"]` (one of the sources
`_iter_sources` reads; `first_call_semantic_advisory` is not one of them):

- `build_visible_response` keeps `voices` and a message's `in_scene` (today it rebuilds messages as kind, speaker
  id, speaker and text), and its `plain_text` is the scene, not `Speaker: "line"`.
- `_bounded_visible_response` (`session/interaction_timeline.py`) keeps them too.
- `with_links` (`lore_links.py`, run later by `_linked` in `turn_pipeline.py`) keeps spans already present and adds
  the narrator's marked quotes to them; it no longer overwrites them.
- The live response: `_adopt_compact_provider_dialogue` today overwrites the projection's `narration`, `messages` and
  `plain_text` (and their nested copies) with the action and the words. It takes them from the new projection
  instead: the scene, `voices` and the `in_scene` message.

Spans are Python string indices (code points), as `voices()` already counts them and `rpgVoices.narrationBlocks`
converts them. When the projection joins blocks into `narration` it shifts each block's spans by the text before it,
the `"\n\n"` joins included. A test pins both.

The words are kept in three places (the block's metadata, the `in_scene` message and `npc_line`). The rules read
`DialogueExchanged.npc_line`, as `this_scene` does now; the other two are copies for the projection and the screen.

**What a campaign stores (version 30).** A talk turn is stored in two places, and the play screen reloads from the
second:

- the interaction event (`session/interaction_timeline.py`): `narration`, `npc_line`, `speaker`, `speaker_id` and a
  bounded `visible_response`;
- the `recent_interactions` row, whose `visible_response` and `narration` the commit patches from the canonical
  projection (`consumer_publish.patch_session_canonical_projection`, the reducer's `_present_interaction`), along
  with its stored `canonical_narrative_response`. `rpgStoryState.ts` reloads from this row, and `with_narrations`
  reads it.

In both, after this change:

- `narration` holds the whole scene, plain text with the marks taken out, as shown.
- `visible_response.voices` holds the quote spans into `narration` (`{speaker_id, start, end}`), so a reloaded turn
  still shows and voices its quotes. Today the spans live only in the live response and are lost on reload.
- The `npc_dialogue` message stays in `visible_response.messages` with the words alone, marked `in_scene: true`, so
  the screen shows the words inside the scene and not as a second bubble.
- `npc_line`, `speaker` and `speaker_id` keep their meaning: the person's words alone, and who spoke them. They are
  read by `this_scene`, `presentation/dialogue_quality.py`, the timeline upgrade and `rpgStoryState.ts`.
  `_speaker_field` keeps filling them from the first `npc_dialogue` message's text, which is still the words; it
  does not change.
- The stored canonical block carries its `scene`, `quotes` and `words` metadata.

Version 30 (`CURRENT_SCHEMA_VERSION` is 29) marks that events and rows may now hold an in-scene answer: the keys
`voices` and `in_scene`, and the block metadata. Its upgrade from 29 changes no older event or row; it is the version
step only. Older turns keep their two-part shape and render as they did. Every reader handles both shapes, and a
campaign that crosses 29 → 30 is covered by the persistence upgrade tests and by the replay check (identical hashes
within each version). Every talk turn's `document_hash` in the published-world golden moves (it hashes
`runtime_state`), and the production-turn golden (`rpg-production-turn.json`, which pins the `npc_dialogue` message)
changes. Both are re-recorded and the diff explained in the commit. `RpgTurnResponse.visible_response` already types
`voices` (`presentation/turn_response.py`); the API contract is regenerated only if messages are typed and
`in_scene` needs adding, which is checked when building.

The quotation convention: only double quotes (straight `"` or curly `“ ”`) are speech, as `_QUOTED` reads them
now. A single-quoted line inside a person's words ("He looked at me and said, 'Leave before sunrise.' I haven't
seen him since.") stays part of their words; it is never another speaker. An unmatched quote is closed at the end,
as now (the answer cut off by its token budget). A person's answer has one speaker, so every double-quoted part is
theirs.

When several people speak in one of the narrator's blocks (item 1's resolved turns), each quote carries its own
speaker from the writer's `<<id|quote>>` mark. Today nothing checks that speaker but `lore_links.voices`, which
voices a quote only when its id is a person present. `validation.py` checks only `block.speaker_id`, and it never
sees a mark: `_unmarked` (`narrative_provider.py`) takes the marks out with `note()` before parsing and validation.
So `_unmarked` keeps each block's noted quotes in its `metadata`, and the validator checks them against the request's
`actor_ids` and `target_actor_id` and the people the turn's evidence names (`entity_refs`): a look turn has no
actors, but the people its evidence places here may speak. A quote marked to anyone else fails validation (a revision, as for any other
fault). The projection emits `voices` for every block whose metadata carries quotes, not only an in-scene answer, so
a resolved turn's narrator quotes survive a reload too (through the row patch and `with_narrations`); today they live
only in the live response, from `with_links`. The compact dialogue path is adopted without `NarrativeValidator` (`ValidationReport(passed=True)` in
`_adopt_compact_provider_dialogue`); its quotes are the code's own, all the speaker's.

Tests for the convention: a nested single quote, several quoted parts with action between them, a quote ending in
`?`, `!`, `,` or `…`, curly and straight quotes mixed, an unmatched quote, an answer with no quotes (the plan's own
line, an older model's), a quote longer than the limit, and a narrator's block where two people speak in turn.

- Where:
  - `session/turn/dialogue.py`: the prompt v25, `_scene`, `_clean`, `_fault`, `_Answer`, `resolve_dialogue`.
  - `narration/narration_style.py`: `DIALOGUE_LENGTHS`.
  - `DialogueResolution` (`dialogue.py`), `session/turn/resolution.py` (`speech`) and `session/turn/run.py`
    (`result["visible_response"]`): the scene, spans and words before the commit.
  - `presentation/visible_response.py`: `build_visible_response`.
  - `session/narrative_engine_bridge.py`: `_adopt_compact_provider_dialogue` (the block's metadata, `plain_text`).
  - `narration/narrative_engine/projections.py` (`legacy_response_projection`, `tts_projection`) and `renderer.py`.
  - `narration/lore_links.py`: `QUOTE`'s limit, the code's marking and spans, `with_links` keeping spans.
  - `narration/narrative_provider.py` (`_unmarked`) and `narrative_engine/validation.py`: marked quotes checked.
  - `session/interaction_timeline.py`, `session/campaign_state.py` (v30) and `session/upgrades/`.
- Tests that pin today's split and change with it: `unit/rpg/test_dialogue_scene.py`,
  `test_dialogue_line_stream.py`, `playthrough/test_party_and_quests.py`, `test_untrusted_world_text.py`, the
  projection and renderer tests, the production-turn golden, and the persistence upgrade tests for v30.
- Proof: a playthrough line to Brother Static comes back as one scene with an action between two quotes; the quotes
  are marked to him; his secret is still refused; an offer and a memory are still read; the interaction event and the
  `recent_interactions` row both hold the scene, its spans and his words; the journal does not wrap the scene in
  quotes; the voice plays his words in his voice and the gesture in the narrator's.

### 3. The screen shows prose with marked quotes

The play screen renders a narration's `voices` spans as quotes. Today they only drive audio
(`rpgVoices.narrationBlocks`), and after item 2 they come from the `recent_interactions` row's
`visible_response.voices` on a reloaded turn as well as from the live response (`rpgStoryState.ts`,
`rpgTurnEntries.ts`). A message marked
`in_scene` is not shown as its own bubble.

- A soft highlight in the speaker's tint, so three people in one scene are told apart at a glance. The tint is
  derived from the speaker id over a fixed palette checked for contrast in light and dark, and is the same everywhere
  the person appears in the story.
- The speaker's picture on the first quote of a run; later quotes by the same speaker carry the tint alone. Story
  messages show a letter avatar today (`rpgTurnEntries.ts`, `rpgStoryState.ts`), and nothing on the play screen
  shows a person's portrait. The picture is the person's portrait where the world gives one (to be found in the
  world's data when building; if worlds carry none, that is a separate piece of work), and otherwise the letter
  avatar in the speaker's tint.
- A quote that wraps keeps its padding on every line (`box-decoration-break: clone`, with the `-webkit-` form).
- A long speech (more than about three sentences) is an indented block with the picture at its side.
- The picture and the quote's name link open the person (EV-12). A play button replays that quote in their voice:
  this is new (`RpgSpeakButton` plays a whole message today) and is built on the same voice spans.
- The quotation marks stay in the text, so copying, reading without colour and screen readers still work.

The player's own move stays as it is, a short line above the turn's card.

- Where: `web/src/features/rpg/RpgStoryScene.tsx`, `rpgVoices.ts`, `rpgStoryState.ts`, `rpgTurnEntries.ts`, the
  speak button, and the scene's stylesheet (one per component, U2; no file over 600 lines).
- Component tests: a run of quotes, two speakers in turn, a wrapped quote, a long speech, a reloaded campaign (spans
  from the stored event), and an old two-message turn.
- Proof: the same Brother Static turn shows as one card with his quotes marked, live and after a reload; an older
  campaign's turn still shows as it did.

## Order

1 first (the biggest change in feel, prompt only), then 2, then 3. Each lands on its own with its checks.

## Checking

Model-dependent, so beyond focused tests:

- Focused unit tests for the changed modules, ruff, `scripts/architecture_lint.py`.
- Before/after sample, on the gate model (Haiku, low effort), at Vivid and at Immersive, kept beside this note.
  Each scenario tests a different kind of writing:

  | Scenario | What it shows |
  |----------|---------------|
  | Entering a new place | An opening with atmosphere: the place felt, established, no invented features |
  | First meeting a person | Introduction, physical presence, their first words |
  | Asking a person questions (three in a row) | Natural answers, gestures, continuity, no repeated gesture |
  | An attempt that succeeds, one that fails | The prose follows the rolled outcome; the failure reads as well |
  | A fight: a hit and a miss, a companion present | Tension, the rules' damage and actions only, the companion reacting |
  | Just after the fight | A natural way out of it; people react to what happened |
  | Two people present, both speaking | Correct speaker on every quote, one continuous prose |

  Worlds: *Last Call at the Undertone* (Vesper-9) for the talk scenarios, a world with fights and a companion
  (Aurelia) for the attempt and fight scenarios. Read against the qualities in "What we take", not the reference's
  wording.
  The before/after also records each scenario's revision and fallback rate and the invented-name count.
- The prompt golden (`src/tests/unit/prompts/prompt_golden.json`) after 1 and after 2.
- N1 narration gate (`scripts/rpg_narration_eval.py`: contradictions, speaker, near-duplicates, and grounded once
  the changed judge is re-calibrated) after 1 and after 2.
- EV-13 quote attribution (`scripts/rpg_lore_voice_eval.py`, "right speaker") after 2 and after 3.
- S1 trust: the injection corpus and `test_untrusted_world_text.py` after 1 and after 2 (`scene_so_far` and the
  interleaved scene carry world text).
- F1 latency and F3 model calls after 1 and after 2 (longer prose costs time, and a word-budget fault costs a
  revision).
- After 2: the RPG Python suites, the playthrough suite, the persistence upgrade tests, and the published-world and
  production-turn goldens, re-recorded with the diff explained in the commit (every talk turn's document hash moves).
- After 3: the web RPG tests and `npm --prefix web run build`, and U1 (the play screen at 360 and 1,440 px).
- After each item, `docs/rpg/current-state.md` and the roadmap's §11 log are updated with the gates' numbers.

## Built (2026-12-09, branch `scene-prose`)

All three items are built, with focused tests; six things differ from the plan above:

- **Spans, not marks, for a person's answer.** Its quotes are never written as `<<id|…>>` marks: the code computes
  their spans (`lore_links.spoken_spans`) and the block keeps them. Splitting a long quote is never needed.
- **The speaker's picture is their initial**, in their tint, on the first quote of a run and beside a long speech; it
  opens who they are. No world gives people portraits the play screen could show (out of scope, below).
- **The tint shows on hover** (owner, 2026-12-09, after seeing it built): the prose reads plain, and a quote takes
  its speaker's tint when pointed at or when its speaker's initial is focused. The initial stays on the first quote
  of a run, so who speaks is still seen at a glance.
- **Talk turns are told the scene so far too** (after a real Vesper-9 sample, 2026-12-09): the dialogue prompt is
  given `scene_so_far` (the last two turns as shown, gestures included). The exchanges it read before keep only the
  words, so the same gesture (a thumb wiped down the apron) and image (the pot ticking) came back on the next line.
- **Set dressing is allowed** (Q-150): the narrator's prompt, the writer's rules, the dialogue prompt and the
  narration judge say so.
- **A return during a conversation tells the moment** (Q-151): `run_world_tick_turn`'s recap names the person
  still waiting (`_still_waiting`, from `dialogue_focus` and the last interaction being talk).
- **The narrator's prompt names no example props** (v10): an example ("a rag to wipe hands on") turned up in
  every scene's prose; set dressing is chosen fresh for each place.
- **No per-quote replay button yet.** The turn's speak button plays the whole scene, each quote in its speaker's
  voice and the rest in the narrator's (`narrationBlocks`, from the stored spans after a reload too). A button per
  quote is left for later.

Run: the RPG Python suites without PostgreSQL, the prompt golden, ruff, the architecture lint, the web RPG tests
(512), the typecheck and the build. **Not run yet:** the playthrough suite, the persistence upgrade tests and the
published-world and production-turn goldens (all PostgreSQL; the scratch container was down and free commit under
the 15 GB floor), and the model gates (the before/after sample, N1 with the judge re-calibrated, EV-13, S1, F1, F3)
and U1.

## Since the improvements after Vesper-9 (2026-12-24)

Beside the last two turns, the writer is handed `told_before`: the start of up to four older tellings, those told in this
place first, then the newest (`session/scene_telling.py`), so a detail once told is not chosen again some other way. Each
timeline row keeps the place it was told in. Turns left behind by a rewind are not among them.

That alone didn't stop the repeats: in a 50-turn stay the same things came up as often as before. So code also counts the
small things of the last thirty tellings of the place and names those told three times, or twice in the last ten, at most
24, as `worn_out`, for the writer to leave out. It is a list of words (the one or two that stand after "the", "his" and the
like outside what is said), without the names of the place and of people. With only the last ten counted, a thing came
back as soon as it was off the list. `scripts/rpg_scenery_eval.py` measures it: the most repeated detail comes in 8 to 15 of
50 tellings now, against 12 to 26 before ([figures](../../measurements/rpg-scenery-2026-12-24.json)). The goal of 10 is met
in two or three of six stays. What still comes back is what a room is made of, such as an inn's bar and its hearth.

## Out of scope

- A different narration model (storytelling.md keeps that a separate choice).
- Keeping a person's past gestures in what an exchange stores (storytelling.md, 6: a new document version; raise it
  separately). Item 1's `scene_so_far` is read from what is already stored and never stored again.
- Enforcing the invented-name count on the turn (measured first; a separate decision).
- People's portraits, if worlds carry none today.
- Letting the model decide outcomes. It never does.
