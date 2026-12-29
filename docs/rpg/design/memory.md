# Memory: the people of the world remember the hero (built 2026-12-07, branch rpg-wizard-choices)

Owner decisions: roadmap §7 Q-68 (50 memories per person by default, configurable in Settings), Q-69 (when a
person's memory is full, the least important memory goes), Q-70 (memories do not fade; they stay until pushed out),
Q-71 (the line writer proposes them in a `REMEMBERS:` line), Q-72 (up to 5 reach a line, plus 2 open promises),
Q-73 (a lowered limit applies when a person next gains a memory), Q-74 (the witnessed events), Q-75 (a read-only
"Remembers" list on the person's card). All decided 2026-12-07 and built the same day; "As built" below records the
details the decisions left open.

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
- **Hearing (rules, no model; family.md, section 5).** News of a kinsman (a death, the hero's attack, a quest done
  for them) lands on its fixed day; family writes it as a memory of kind `heard` the next time the hero is with the
  one who heard it, its subject the hero when they blame the hero, else the kinsman. A death is importance 4, the
  rest 2, and recall weighs it as any memory of that importance. The line writer never proposes `heard`.
- **Keeping (Q-68 to Q-70, Q-73).** Each person keeps at most `memory_per_person` memories (Settings, default 50).
  A new memory on the same subject and kind replaces the older one (a promise's status moves: `open` to `kept` or
  `broken`). When a person gains a memory and their list is over the limit, it is cut to the limit, least
  important first and, between equals, oldest first; a new memory less important than all those kept is not
  added. Lowering the limit drops nothing by itself: a list longer than the new limit is cut when that person
  next gains a memory. Nothing fades with time.
- **Recall (Q-72).** For a line, up to 5 of the speaker's memories reach the writer, ranked: subject among the
  reading's topics first, then those of the hero, each by importance, then recency; plus up to 2 open promises, if not
  already among them. An attack, a killing or a threat they saw the hero do counts as a memory of the hero, though its
  subject is the victim: in the Hollowmere playtest a cook who had seen the hero attack her friend, asked whether she
  still held it against the hero, knew of no quarrel.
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

## As built

- **Code.** `rules/people_memory.py` owns the mechanic: `read_memories` and `remembered` (the writer's proposals),
  `witnessed` (what the rules saw), `recall` and `subjects` (what the line writer is told). `MemoryNoted` is reduced
  by `reducer._note_memory`; `rules/dialogue/plan.py` carries `remembers_of_hero` and `memory_subjects`;
  `session/turn/dialogue.py` splits the `REMEMBERS:` line off before the `OFFERS:` line and decides the shown
  answer's proposals (prompt `rpg.ai_compact_dialogue.plan` v20, 120 more tokens); `session/turn/consequences.turn_consequences`
  runs `witnessed` as its last step, wherever consequences run (a turn, what a load folded in, a return), so a quest
  the turn completed or that expired is seen. The `REMEMBERS:` mark starts a line (a speaker's "he remembers: ..."
  is their words), its reading stops at an `OFFERS` line whichever comes first, and both readings take only their
  first JSON value. A held reply (EV-9) still stands when the line's topics only widen `memory_subjects`.
- **Document version 24.** `simulation_state.people_memory` is a new top-level key, so it is a new version, as the
  population (19) and directions (22) were: an older campaign upgrades to an empty map; a new one gains the key with
  its first memory. Owned by the npcs section.
- **Registered** as a consequence owner (`CONSEQUENCE_OWNERS` in `test_mechanic_owners.py`), with `memory_noted`
  writing the npcs section (`CHANGE_WRITES`), not as a `PipelineMechanic`: no command of the player's plans a
  memory; it is judged after every turn, as what the hero knows is. The writer's proposals are part of `talk`.
- **Memories per person** is a closed choice like the other settings: 10, 20, 50 (default), 100 or 200.
  `MemoryNoted.keep` carries the limit the rule read, so the reducer reads no setting.
- **Replacement** is by kind, subject and, for `saw`, the event (`attacked`, `saw_attack`, `won_a_fight`,
  `forced_a_lock`, `gift`, `quest_done`): an attack seen and a gift are both of the hero, and both are kept; a second
  gift replaces the first. A promise settled keeps its words and day, with its new status.
- **Witnessed, today.** An attack on them (5) or seen (4, of the one attacked), a quest of theirs done (4), a gift to
  them (3), a lock forced in their sight (3: the engine has no theft, and a lock forced is the nearest wrong it
  sees), a persuasion that won them over (3, whatever its price; its words name the quest step it did, unless that
  would tell a secret of theirs; joining the hero is the party's to remember), coin they asked of the hero and were
  paid, with what it was for (3), a fight the hero won in their sight (its last blow leaves the foes' side defeated), for those present and
  companions (2). The engine has no rule that heals
  another or rescues anyone, so neither is remembered yet. A quest of theirs completed keeps the promises made on it
  (subject the quest, or the topic its story came from); failed, abandoned or expired breaks them.
- **"Nothing the turn did not commit"** is checked as: the memory's words share a word of meaning with the hero's
  line (every kind is of the hero's words or deeds, never what only the speaker said), and only the shown answer's
  proposals count; none when the plan's own line answers. An importance that is no number in 1 to 5 reads as 2.
- **Promises the line settles.** A promise on a place, a person or the hero has no quest to settle it, so the line
  writer may: told an open promise with its subject, it may propose it again as `promised` with `status` `kept` or
  `broken` when the hero's words keep or break it; the rules accept that only for a promise the speaker keeps open,
  which keeps its words and day. Open promises' subjects are always among `memory_subjects`.
- **Recall** fills its 5 with memories on the line's topics, then with memories of the hero themself; a memory on
  another topic waits for the talk to turn to it (the "unrelated topic" scenario). Each is told as "day 1, 49 days
  ago: ...". The writer is given the subjects a memory may take (`memory_subjects`: the line's topics with what each
  is, the speaker's quests under way, and `hero`).
- **The card** (Q-75) is the world rail's Here card: under the people here, "What Orik remembers" opens a read-only
  list by day, newest first, each with its day and a promise's standing (`here.talk_to[].remembers`); recall tells
  them by day too, so a day-1 promise settled on day 40 stays a day-1 memory.
- **Version 21's upgrade** builds on `settings.preset`, so a campaign older than version 21 now also gains
  `memory_per_person` at its default; one between 21 and 23 reads the default without it. Either way it reads 50.

## Out of scope

- The chat's Memory v2 store for the game world (its writes are outside the turn, so Undo, transfer and replay
  would not see them).
- Fading or forgetting with time (Q-70).
- People remembering one another; a person's memory is of the hero only.
- Remembering the player (not the hero) across campaigns: a separate question, where Memory v2 could fit.
