# Memory: the people of the world remember the hero (plan, 2026-12-07)

Owner decisions: roadmap §7 Q-68 (50 memories per person by default, configurable in Settings), Q-69 (when a
person's memory is full, the least important memory goes), Q-70 (memories do not fade; they stay until pushed out),
Q-71 (the line writer proposes them in a `REMEMBERS:` line), Q-72 (up to 5 reach a line, plus 2 open promises),
Q-73 (a lowered limit applies when a person next gains a memory), Q-74 (the witnessed events), Q-75 (a read-only
"Remembers" list on the person's card). All decided 2026-12-07; ready to build.

Today a person remembers the hero as numbers (trust, group standing, the facts they shared, the trades in the
ledger) and the last 8 exchanges with them, of which 2 reach their line once the scene is over. What the hero
confided, promised, lied about or did in front of them is gone after a few turns. This note keeps it for the
whole campaign, inside the campaign document, so Undo, transfer and replay work as they do for everything else.
It is not the chat's Memory v2: that store lives outside the campaign, writes after the turn and is model-owned
(see "Out of scope").

## What the player experiences

On day 1 the hero tells Orik their sister was taken. On day 50 the talk turns to her town, and Orik asks after
her. A promise the hero made comes up unprompted the first time they meet again ("Any word of your brother?"),
until it is kept or broken; then it is remembered as kept or broken. Someone who saw the hero kill a guard, or pull
a child from the river, remembers that too. A person places a memory in time ("back when you first came
through"). Settings has "Memories per person" (default 50). The person's card in the world rail lists what they
remember of the hero, read-only (Q-75).

## Rules (deterministic; seeded rolls named by purpose)

- **Proposal (model).** When the line writer answers the hero, it may propose up to 2 memories of the exchange,
  each `{kind, subject, text, importance}`: `kind` one of `confided`, `promised`, `lied`, `asked`, `did`;
  `subject` a topic of `speaker_topics` (a place, person, group, quest or fact id) or `hero`; `text` one sentence
  from the speaker's point of view; `importance` 1 to 5. It writes them in one more line after `OFFERS:`
  (`REMEMBERS: {"memories": [...]}`, an empty list when nothing is worth keeping), read as offers are
  (`rules/dialogue/offers.py`); no extra model call (Q-71).
- **Decision (code).** A proposal is kept only if its kind is known, its subject is one the speaker may be asked
  of, its text is at most 160 characters and names none of the speaker's secrets (`rules/secrets.names_a_secret`),
  and it says nothing the turn did not commit. Importance is clamped to 1 to 5. The model's words are a proposal;
  what is kept is decided here and recorded as a state change, so a replay never asks the model again.
- **Witnessing (rules, no model).** Events the rules already resolve write memories for each person present who
  saw them (Q-74): an attack on them or someone they stand with, a kill, a theft seen, a gift, a heal, a rescue,
  a quest done for them. Each has a fixed kind (`saw`), subject and importance. Not travel, trade (the ledger has
  it) or ordinary talk (the line writer proposes that).
- **Keeping (Q-68 to Q-70, Q-73).** Each person keeps at most `memory_per_person` memories (Settings, default 50).
  A new memory on the same subject and kind replaces the older one (a promise's status moves: `open` to `kept` or
  `broken`). When a person gains a memory and their list is over the limit, it is cut to the limit, least
  important first and, between equals, oldest first; a new memory less important than all those kept is not
  added. Lowering the limit drops nothing by itself: a list longer than the new limit is cut when that person
  next gains a memory. Nothing fades with time.
- **Recall (Q-72).** For a line, up to 5 of the speaker's memories reach the writer, ranked: subject among the
  reading's topics first, then importance, then recency; plus up to 2 open promises, if not already among them.
  No embeddings, no model in recall.

## State it changes (StateChange types)

- `MemoryNoted(npc_id, memory_id, day, kind, subject, text, importance, status)`: adds or replaces one memory,
  and drops the least important beyond the limit. `memory_id` comes from the turn's seeded ids (AL013).
- `SettingsChanged`: gains `memory_per_person` (a positive whole number, default 50). Changing it drops nothing;
  it is not a difficulty setting, so a hardcore campaign may raise or lower it (Q-73).
- Stored under `simulation_state.people_memory[npc_id]` (a list), owned by the npcs section. Build step: confirm
  whether the new key needs a new `CURRENT_SCHEMA_VERSION` with an upgrade (AGENTS.md), or is added only by the
  reducer when the first memory is noted.
- New mechanic `memory` in `PipelineMechanic`, `MECHANIC_OWNERS` and `CHANGE_WRITES`.

## What the narrator is told

The line writer's plan gains `remembers_of_hero`: the recalled memories, each with its day ("day 1: the hero
said their sister was taken by the Ashen Hand"). The prompt says the speaker may bring them up in their own words,
never as something new, and never states a memory it was not given. The narrator's claims about the past are
checked as they are now (Q-14, claims by subject). Memory text is world data in the prompt (untrusted), and a
speaker's secrets are never in it.

## Scenarios

- Day 1 confide, day 50 the topic comes up: the speaker is told the memory; on an unrelated topic they are not.
- A promise made, then kept by a quest step: the memory's status becomes `kept`; it no longer comes up unprompted.
- 51 memories at the default limit: the least important goes, not the oldest.
- Settings lowered from 50 to 10: no list changes; a person with 30 memories who gains one keeps their 10 most
  important (the new one among them if it ranks); Undo of that turn restores the 30.
- The person's card lists what they remember, newest first, with its day; it changes only through turns.
- A proposal naming a secret, or a subject the speaker cannot be asked of, is dropped.
- Undo of the day-1 turn removes the day-1 memory; transfer carries all memories.

## Out of scope

- The chat's Memory v2 store for the game world (its writes are outside the turn, so Undo, transfer and replay
  would not see them).
- Fading or forgetting with time (Q-70).
- People remembering one another; a person's memory is of the hero only.
- Remembering the player (not the hero) across campaigns: a separate question, where Memory v2 could fit.
