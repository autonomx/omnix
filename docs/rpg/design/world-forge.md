# World Forge: from a model's world to one that plays every system

Started 2026-12-11 from the only world a real model forged, Cyberpunk 2099 (live, 2026-07-29, LM Studio
`google/gemma-4-e4b`), copied read-only to a scratch database and published with today's code. Branch `world-forge`.

## What the July world showed

- **It never published.** Run 2 (a manual retry, 2 h 37 min) ended in review with all 19 topics accepted, and stayed
  there: a retry had marked the stages publication rebuilds stale, and nothing could clear them; and every topic
  written from a reviewed topic counted as stale once that topic was accepted, as acceptance stamps the candidate.
- **It was expensive.** 5.69M prompt tokens for 0.22M written: one call per entity (plus a registry call), each sending
  the whole genre profile twice (about 15,200 tokens) and up to 40 facts from every dependency.
- **Its prose leaked ids** ("Ghost Echoes Server Farm (ent:places:003)"): 78 "presentation contradictions", each only
  clearable by regenerating its whole topic. Two of its ten people shared a name (Kael Rourke, Zane Kael).
- **Past those, July's own data** (a duplicate thread id; people, groups and places without the profile's structured
  fields) needs a regeneration under today's schema. The prose itself was good.

## Built (steps 1 to 3)

1. **A reviewed run publishes** (`1fd1a12ddf`): an unedited acceptance keeps its dependants current
   (`generation_publication_guard`); a retry no longer marks the stages publication rebuilds, and an old run's such
   marks block nothing (`generation_dependency_invalidation`, `generation_publication_transaction`).
2. **A call sends what its topic needs** (`3fe0a5139d`): the profile by its identity (`prompt_campaign_context`), 16
   facts of 240 characters a dependency. One pass over July's world: 3.91M prompt tokens before, 1.35M after.
3. **Prose names what it references** (`5a4b903e08`): both topic prompts say so (v2), and the materializer spells a
   known id in prose as its name (`generation_prose_references`), never in a structured field; the cast's registry
   call refuses two people sharing a name word, and recovery asks the model to rename.

## Step 4: a forged world plays every system

A world the library makes is lore: setting, places, groups, people, threats, quests, openings. Launch infers how it
plays (sellers, routines, knowledge, pressures, bestiary, quests' steps) and the wizard adds maps and a tree. The
systems built since (party, enemies, gear, economy, people's profiles and marks, the main story, and on their branches
crime, weather and appearance) read fields a forged world never writes, so it plays them thinly or not at all.

### 4a. What a world lacks, said per system

A readiness report over a world's published revision, one row per system: **written** (the author or World Forge
wrote it), **inferred** (launch derives it from the lore, as the play sections already say), or **missing** (the
system has nothing to play). Rows: people and their profiles, companions who can join, sellers and prices, routines,
knowledge, pressures, consequences (`fact_effects`), bestiary and habitats, quests and their steps, main story, ability
tree, atlas, item descriptions; climates, laws and the watch, and looks once their branches merge. It extends the play
sections' `readiness` (`play_section_authoring.py`); the world editor's overview shows it, and the wizard shows it
before launch. A world launches with rows missing: the report says what the player will not meet.

### 4b. The main story and the wizard's preview (Q-98, decided 2026-12-08)

Generation writes a main story from the world's pressures and quests, in the shape an author writes on the Stories
page (`author_main_story.py`), as a model proposal checked by code. The wizard shows the world before launch: its
summary, people, openings, main story and the 4a report; the player accepts it or edits the main story. Today
submitting the wizard approves everything and every candidate is accepted unseen.

### 4c. The wizard fills what the systems read

After publishing, `advance_wizard_world` runs, each as its own resumable step: the play-section draft (all nine
sections, `fact_effects`, `group_members` and `budgets` included), so the author sees what launch would infer;
companions (who can join, their personal stories, openness: party.md); then each merged branch's fields.

### 4d. The editor catches up

Fields the engine reads and the editor cannot write: a creature's `site_kinds` and `champion_names`, a section's
`group_members` and `budgets`, the world's laws (world-economy.md), a person's openness and marks (real-people.md),
item descriptions (item-descriptions.md).

### 4e. A forged world in the playthrough suite

A fixture world recorded from a real-model run (no model at test time), launched and played through the
scenarios that today run only on the bundled worlds, so a system that works only on hand-written worlds shows.

## Open questions for the owner

| Q | Question | Recommendation |
|---|----------|----------------|
| Q-299 | Entity batch size (one call per entity today): raise the default for Claude routes? | 3 on Claude routes, 1 on local models; measure dossier quality on one run first. |
| Q-300 | Two family members sharing a surname: the cast's registry refuses any shared name word. | Keep refusing in generated casts; an author can name a family by hand. |
| Q-301 | Should 4c wait for crime, weather and appearance to merge? | Build 4a, 4b and the play-section draft now; each branch's fields when it merges. |
| Q-302 | The July Cyberpunk 2099 world on live: regenerate it under today's schema, or archive it? | Regenerate its people, groups and places when 4b lands; it is the owner's world. |
