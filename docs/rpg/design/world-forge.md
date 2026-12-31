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

## A world forged on Claude Haiku (2026-12-11, scratch database)

A quick-depth Cyberpunk 2099 run on Haiku 5.5 at low effort, with steps 1 to 3 in place: 15 topics in about 60 calls,
3.04M prompt tokens (mostly cache reads) and 0.53M written. What it found, and what is fixed (`e67fdb2c10`, `38b891b247`,
`24d6a2e27f`):

- **Topics' own checks failed them for nothing.** 85 "contradictions" were a dossier's related-entity ids read as
  prose; a batch of one entity could not name the others of its topic, so required links (connected places) came back
  empty. Both fixed: the contradiction check reads a dossier's prose only; a batch sees its topic's registry.
- **A topic held back by a review stayed held back.** Four topics were blocked while a topic they read waited for
  review; accepting it does not unblock them in that run, and the wizard's single "accept everything" call failed on
  them (a blocked topic has no candidate). The wizard now accepts the reviewed topics and retries only the blocked ones
  (what is accepted carries over): 4 topics, 7.9 minutes.
- **A retried run could not publish.** The topics it carried over were accepted in the run before it, so it did not
  know their decisions, and every dependant was a hash mismatch. The retry records them (`inherited_review_decisions`).
- **Batches numbered their rows from 001 each**, so a topic of several entities had duplicate fact, rule and thread
  ids (July's duplicate thread id was this, not old data). They are numbered across the topic now.
- **Then publication's 26 audits: about 20 fail** (Q-308). Most are `component_invalid` on structured "signatures"
  (an actor's incentives, a network's constraints, a route's, a market's, ordinary life, information, local narrative,
  economic scale, resource dependencies, countervailing powers): each wants a closed vocabulary (`primary_motive` one of
  security, status, belonging...) that the topic's contract lists by component but never by value, so the model writes
  a sentence. No game system and no design note outside World Forge reads these fields. The rest are spatial
  connectivity, starter-bubble plans, a few unresolved named claims, and people, groups and places without the profile
  dossier's fields (appearance, personality, backstory, speech style, goals, motives, secrets), which the people system
  does read. No model-forged world has published; the deterministic test generator writes all of these by construction.

**Q-308, decided 2026-12-11 (the owner took the recommendation).** Built:

- The advisory audits (`generation_compilation.ADVISORY_AUDITS`) still run; their reports are kept under the
  certification's `advisory_audits`, and a failure there blocks nothing. They are the signature vocabularies (actor,
  network, resource, economic scale, ordinary life, countervailing powers, local markets, information, local
  narrative, route effects), the portfolios' variety (conflict, mission) and the identity-leak prose heuristic. The
  starting market's canonical vendor is advisory too: no system reads `vendor_inventory_item_ids`, and a town's
  sellers are its population's, stocked from the world's items. Spatial reachability blocks on places reaching each
  other, and no longer on how a route's signature reads.
- Two checks that failed every forged world for nothing: the reference closure read a dossier's
  `presentation_source_fact_ids` and a structured fact's `field_id` as entity ids; named claims read the signatures.
- The contracts ask for what the systems read: a person's appearance, personality, backstory, speech style, motives
  and secrets; a group's values; a place's sensory profile; an item's kind and rarity from the gear's closed lists
  (gear-and-items.md, section 2), so a forged pistol fights as a pistol instead of a curio. A person's goals,
  factions and known facts, and a group's goals, are read from fields already asked for, not asked twice. A person
  answers for the first of their groups.
- A places topic written one place at a time comes back in pieces; its connections are completed as launch joins a
  world that names no roads: places of a region first, then across, to the depth's floor (`place_connections.py`).
- What the first forged world (Haiku 5.5, low effort, quick depth, classic fantasy) still met at publication, each
  fixed where it starts:
  - Named claims: a name ends with its sentence ("after the Sundering. She ..."), and a short form names the one
    entity whose name begins with it and "of" ("the Silent Winter" for "the Silent Winter of the Sealed Holds").
  - A structured fact compiled before its entity took its manifest id kept the provider's id, so publication found
    no fact for the field. Normalisation renames such facts, and every mention of them, after their entity
    (`generation_manifest_binding.realigned_structured_fact_ids`).
  - The presentation dropped an entity's `manifest_slot_id`, so no entity was manifest-owned. It is kept.
  - An origin event without a matching formation causal link is a warning: the origin field is the claim, and no
    system reads causal links.
  - A topic written one entity at a time has no lore page. It gets one, titled as the topic, gathered from its
    entities' short summaries and as hidden as they are (`topic_overview_document.py`).
  - A structurally recovered candidate asks for review; publication revalidates it in full, so once reviewed its
    finding may be waived. A minimum-viability stand-in stays an error.
- And in the wizard's later steps and at launch:
  - The tree's answer declared only its paths, skills, abilities and pools. A structured provider lets the model
    write what the schema declares, so the power source, augments, who installs them and who retrains a hero never
    came back, and no forged tree passed its checker. They are declared (`progression_authoring.TreeAnswer`). The
    checker also reads a role written as one string ("Oath-Warden") as its words.
  - A forged world keeps its quests as lore entities; launch read quests only from an authored `quests` section, so
    none was offered and the main story's prologue quests never entered the log. Launch reads them as it reads
    items (`lore_rows`), with the objective and rewards World Forge writes.
  - The opening's outskirts and frontier named no region, so no creature, which keeps to its regions, lived there.
    A part of a place out of doors lies in its place's region unless it names its own; an interior keeps none, as
    before (in a city region it would read as the city's ground, where nothing lives).
  - World Forge's place blueprints are plans, drawn when the hero first goes there. Publication launched with them,
    but a bundle's import certifies the release again and refused them as undrawn maps. A blueprint no release
    binds is marked not required before launch (`map_blueprint_publication`).
  - An opening prepared again after the world was published again reused the promotion from the older
    publication. A promotion older than the world's latest publication is no longer reused.
- The playthrough suite plays a forged world (`src/tests/rpg/playthrough/test_forged_world.py`): the quick-depth
  fantasy above, recorded by `record_forged_world.py`. It opens on its main story with its quests in the log, its
  items play as their kinds, its creatures are fought around the opening in their region's danger band, the hero
  grows on its own tree, and no one's secret is shown.

## What was left open, done (2026-12-11)

- **A forged world's troubles play.** Threats choose a `threat_level` (low, medium, high, extreme: the ratings their
  numbers come from, `rules/creature_kinds.THREAT_LEVELS`), so a region's roads are as dangerous as what lives there.
  Pressures choose the region they bear on (`region_id`), which of its dimensions (`region_dimension`) and how hard
  they press when the world starts (`intensity`: simmering 30, below the danger floor; pressing 50; boiling 65;
  `rules/pressures.py`). Launch plays a world's lore pressures beside its roads' danger when it has no `pressures`
  section (`published_pressures.lore_pressures`, the one reading the editor's draft also uses): each in its region (as
  written, else its first place's, else the world's first), eased by every quest that names it (`pressure_ids` or
  `local_pressure_ids`, 15 a quest) and, when it bears on trade, by felling the creatures of its region (8 each), which
  also makes them the encounters on its roads. A pressure written before these fields reads its dimension from its
  words and presses at 50. The readiness report counts a world's own pressures (written where it said how hard).
- **A structural repair that resolves names in reference lists writes no lore.** The standard-depth run's places
  topic failed its authorship proof: the model wrote place names in a story thread's `location_ids` and a document's
  `entities`, and the deterministic repair put the ids there. A member of a reference list (`entities`, any `*_ids`)
  is no lore path in the repair's proof (`generation_authorship_signing._reference_list_member`); lore beside it is
  still guarded, and which strings are lore, for signing, is unchanged.
- **The main story's preview (4b).** The campaign wizard has no World Forge path in the app (a player starts from a
  published world; the library makes worlds), so the preview lives where a library world is finished: the world's
  Main story page drafts one from the lore on request (`POST /api/rpg/worlds/{id}/main-story/proposal`,
  `main_story_drafting.propose_world_main_story`). The model drafts, `checked_main_story` decides with its repairs,
  and the draft fills the form unsaved; the author edits and saves it, or leaves it. A wizard run through the API
  still drafts and saves one, as before.

## The systems built since, brought to the Forge (2026-12-24)

Built 2026-12-24, on `main` 2026-12-25; not yet tried on a real model.

- **The closed blocks reach the model.** A polity, a culture, a creed, illnesses and games were asked for in a part of
  the request that the providers in use replace whole, and an answer that carried one was refused. They are now declared
  fields of their topic, and the request carries each one's shape and rules (`world_forge_play_blocks.py`, one table for
  both). A test reads the request a provider would send, not the contract it starts from
  (`test_world_forge_play_fields.py`). The authoring prompt is `world-topic-authoring-prompt-v3`.
- **People, places, regions, things and quests say how they play.** Optional flat fields the model picks from closed
  lists or ids (`world_forge_play_choices.py`): a person's occupation, group they lead, creed and devotion, trade and
  level, whether they heal, whom they are close to, at odds with, work beside or owe, whether they may join a hero,
  their source of power and how they fight; a region's wild land; a place's being its region's capital, a site of some
  kind, its land, whether it floods; a thing that hides a face, passes for a group's dress, or is food; a quest's place
  in the story and whose it is. Publication makes play's own structures of them. A choice the world can't hold is left
  out and told on the How It Plays page, never the entity.
- **The play-section draft is part of publication (4c).** `forged_play_sections.py`: a generated world whose author has
  saved no sections is published with what the lore gives for its sellers, routines, knowledge, pressures, brokers,
  watch, news and trades. Creatures' and quests' drafted rows stay out: they would say less than the lore does (a
  quest's steps come from its objective at launch, 4g). A
  section the world could not be published with is left out, and the editor says so. Imported worlds are left alone.
- **The readiness report has a row for each system built since (4a):** law, politics, belief, brokers, illnesses,
  games, professions and travel.
- **A new hero chooses one of the world's own paths** ([ability-trees.md](ability-trees.md)).

Left: one full generation on a real model, which alone can say how well a model answers the new questions.

## Step 4: a forged world plays every system

A world the library makes is lore: setting, places, groups, people, threats, quests, openings. Launch infers how it
plays (sellers, routines, knowledge, pressures, bestiary, quests' steps) and the wizard adds maps and a tree. The
systems built since (party, enemies, gear, economy, people's profiles and marks, the main story, and on their branches
crime, weather and appearance) read fields a forged world never writes, so it plays them thinly or not at all.

### 4a. What a world lacks, said per system

Built (`38b891b247`): `world_readiness.py`, one row per system with written and total counts where it is a list; the
play-sections view carries it and the editor's How It Plays page shows it. Item descriptions are not a row: they are
written the first time a player looks. The main story's preview (4b) is on the world's Main story page (below).

A readiness report over a world's published revision, one row per system: **written** (the author or World Forge
wrote it), **inferred** (launch derives it from the lore, as the play sections already say), or **missing** (the
system has nothing to play). Rows: people and their profiles, companions who can join, sellers and prices, routines,
knowledge, pressures, consequences (`fact_effects`), bestiary and habitats, quests and their steps, main story, ability
tree, atlas; and since 2026-12-24 law, politics, belief, brokers, illnesses, games, professions and travel. It extends the play
sections' `readiness` (`play_section_authoring.py`); the world editor's overview shows it, and the wizard shows it
before launch. A world launches with rows missing: the report says what the player will not meet.

### 4b. The main story and the wizard's preview (Q-98, decided 2026-12-08)

Generation writes a main story from the world's pressures and quests, in the shape an author writes on the Stories
page (`author_main_story.py`), as a model proposal checked by code. The wizard shows the world before launch: its
summary, people, openings, main story and the 4a report; the player accepts it or edits the main story. Today
submitting the wizard approves everything and every candidate is accepted unseen.

Built (`24d6a2e27f`): `main_story_drafting.py`, a wizard step after the tree. The model sees the world's overview and
what a story may name (forces, quests, facts; public text only), `checked_main_story` decides, refusals go back with
their reason (two repairs), and `author_main_story.save_main_story` keeps it, so the author edits it on the Stories
page. Tried once; a world none fits launches without one. The preview, where the author accepts or edits a draft, is
the Main story page's "Draft it from the lore" (2026-12-11, "What was left open" above).

### 4c. The wizard fills what the systems read

After publishing, `advance_wizard_world` runs, each as its own resumable step: the play-section draft (all nine
sections, `fact_effects`, `group_members` and `budgets` included), so the author sees what launch would infer;
companions (who can join, their personal stories, openness: party.md); then each merged branch's fields.

Built 2026-12-24, inside publication and not as steps of the wizard, so a world made in the library has it too:
"The systems built since" above. `fact_effects` and `budgets` are kept as written; nothing drafts them.

### 4d. The editor catches up

Fields the engine reads and the editor cannot write: a creature's `site_kinds` and `champion_names`, a section's
`group_members` and `budgets`, the world's laws (world-economy.md), a person's openness and marks (real-people.md),
item descriptions (item-descriptions.md).

### 4e. A forged world in the playthrough suite

A fixture world recorded from a real-model run (no model at test time), launched and played through the
scenarios that today run only on the bundled worlds, so a system that works only on hand-written worlds shows.

### 4f. Old stories (built 2026-12-24)

The wizard's last step writes up to two old stories for the world (`old_story_authoring.py`): what happened long ago, and
the pieces it is found by. The release's own checks and a reader who isn't told the truth decide; a story neither passes
is dropped, and the world is published without it. An author drafts one from the Old stories page.
[finds-and-old-stories.md](finds-and-old-stories.md), sections 10 and 16.

### 4f-2. What each reward is (built 2026-12-31)

After the old stories the wizard asks, quest by quest, what each reward its lore promises is: a thing, coin, standing, a
right, knowledge, a change in the world, or only words (`reward_authoring.py`, `reward_drafting.py`). Code says it where the
words leave no doubt; a model proposes the rest, is sent back twice with what doesn't hold, and what never holds is left
out and named. What was drafted is kept in the world's metadata (`forged_rewards`) and written into its publications until its author has quests of
their own on How It Plays. [after-hollowmere-plan.md](after-hollowmere-plan.md), section 5.

### 4g. A quest's steps from its own words (built 2026-12-28, the Hollowmere playtest)

A forged quest had no steps, so it was done by standing in its places: an escort was finished on reaching the town it set
out from. At launch each sentence of its objective becomes a step the rules can judge, the sentence kept as the step's
words (`genesis/worlds/quest_objectives.py`): a word with the people it names, a try at the place it names, the choice it
asks the hero to make (told to the giver, one way for each side of it), and last the word with the giver. A way "from"
one place "to" another is two steps: being at the first, then the try at the last. Looking about does a try; hiding,
climbing, persuading or recalling does it only when tried for this quest. A sentence that
tells somebody's secret is left out. A quest that says it is paid and never how much pays a sum by its steps. A quest
whose words name nobody and nowhere keeps its places. Steps an author writes on How It Plays are used as they are.

### 4h. What else the lore says of play (built 2026-12-28, the Hollowmere playtest)

- **The season** most of the lore speaks of is the one the campaign opens in; a world of "the present winter" opened in
  early spring (`genesis/worlds/lore_readings.py`).
- **What goes round of somebody's goal** stops at the first thing in it they keep quiet; it used to tell the secret too.
- **What people saw of the opening.** An opening names its first evidence and who can show it; those people now know it,
  and tell it freely, or once they trust the hero where they are the ones it accuses.
- **Offices.** A person whose title is an office of their group holds it; an office nobody holds is drafted `vacant`, so
  it can be stood for ([politics.md](politics.md), 12).
- **Who keeps the peace.** A group whose words make it the place's guard is its watch, so a forged world has law
  ([stealth-and-intrigue.md](stealth-and-intrigue.md), 17).
- **Plain gear.** Where nobody in the world sells a weapon, its tool stalls sell plain ones ([economy.md](economy.md)).
- **Names.** A place's rooms and a pressure's bounty are named in the world's words, not by their ids.

All of it is read at publication or launch: a campaign already begun keeps what it was launched with.

## Open questions for the owner

| Q | Question | Recommendation |
|---|----------|----------------|
| Q-304 | Entity batch size (one call per entity today): raise the default for Claude routes? | 3 on Claude routes, 1 on local models; measure dossier quality on one run first. |
| Q-305 | Two family members sharing a surname: the cast's registry refuses any shared name word. | Keep refusing in generated casts; an author can name a family by hand. |
| Q-306 | Should 4c wait for crime, weather and appearance to merge? | Build 4a, 4b and the play-section draft now; each branch's fields when it merges. |
| Q-307 | The July Cyberpunk 2099 world on live: regenerate it under today's schema, or archive it? | Regenerate its people, groups and places when 4b lands; it is the owner's world. |
| Q-308 | About 20 of publication's 26 audits failed every model-forged world. | **Decided 2026-12-11:** the recommendation (above). |
