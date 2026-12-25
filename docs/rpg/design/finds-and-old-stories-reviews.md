# Reviews of Finds and old stories

What each review of [finds-and-old-stories.md](finds-and-old-stories.md) found and what was done about it. The plan
alone says what is to be built. Section numbers are the plan's, as the draft that was read had them.

## First draft, 2026-12-23

**Outside design review, handed over by the owner (2026-12-23).** Verdict: a strong concept that needs revising before
it is built. Keep the three parts independent. Each point was checked in the code before the plan was changed.

| Review point | Second draft |
|---|---|
| Keep: three layers, no marker, a truth fixed before play, stories without a reward | Kept |
| 1. `look_closely` answers only for a quest's clue. Say how it is extended, and what each kind of thing gives | Taken: a table of outcomes, inscriptions as targets with ids of their own, and the close look's ten minutes, not one (section 3.2) |
| 2. Finding an object isn't reading it, and the sources should use the quests' names | Taken: a principle and a table of what counts, by source; `kind`, `id` and `way` as in the quests' clues (sections 2 and 4.2) |
| 3. A place that is noticed and an inscription that is read are two sources | Taken: `place` and `inscription`; the example's stone is the second (sections 3.1 and 4.2) |
| 4. Unread text must be withheld by rule, everywhere, by two protections, with one test of a whole campaign | Taken. All words are in one section of the world and rows only point to them, so a copied row can't carry them (sections 3.1 and 8) |
| 5. Somebody who knows a piece should use the facts and `KnowledgeShared` that exist | Taken (section 4.2) |
| 5. The hero telling somebody is new and needs a contract of its own | Taken: a topic offered by code, a button, a line read as telling and checked, once (section 5.1). Its pattern is urging somebody on in what they want from life |
| Hidden rooms: `hidden_here` doesn't see an authored hidden place; the ways in need a table | Taken: the place's own `roads` are read as well, and there is a table of five ways in (section 4.4) |
| Hidden rooms: who had a room and whose it is now are different things | Taken: `left_by` is history and gives no right; crime's rules say whose it is (sections 4.4 and 6) |
| What comes of it: `knows` and `fact` should use `EntryMet` and `FactSet` | Taken (section 5) |
| What comes of it: `gives` is vague | Taken: it is now `recognized`, a new name and description and nothing else (section 5; Q-1069) |
| Q-1040. A fact opens its quest exactly once, and later pieces neither open nor pay again | Taken, with the line in the journal (section 5) |
| Life stories are missing from the relations | Taken, with a table that keeps old stories, life stories, deep quests, news and memories apart (section 15) |
| Q-1035, Q-1036, Q-1037, Q-1039, Q-1040 | Agreed, and they stand |
| Q-1038. A fixed sum once for each story, none for single pieces | Taken: 20 experience, what the end of a life story gives (section 5) |
| Q-1041. The dead's things shouldn't simply be the finder's | Taken in another form. The family rules move an estate's coin and stalls only, never rooms and things, so for deaths before play the author names the owner (section 6) |
| Fourteen more scenarios | Taken, some of them joined: twenty in all (section 11) |
| World Forge checks for history, family, dates, places, owners and reach | Taken, as a table of refusals (section 10) |
| A story mustn't be lost with its only letter or witness | Taken as a rule: one `enough` set rests only on what stays where it is (section 4.1) |
| The order: reading and secrecy first, then stories, consequences, authoring, World Forge | Taken (section 11). The loader's part of the bundle work comes with step 1, because step 2's hand-made stories need it |
| Version the bundle apart from the campaign | Taken (section 10) |

Found while checking, beyond the review:

- `spots.unmarked` takes the kept-back keys only off rows that have an `item_id`, a `clue` or a `first_sight`. A thing's
  definition and a place's inscriptions aren't recognized, so `reads` would have been sent (section 8).
- Small talk, life stories and the written quests compare what a model writes with `unshown` and `withheld_lines`. A
  text kept out of the narration alone could have come out through one of them (section 8).
- `routines.paths_from` names every exit without asking whether it is hidden. An authored hidden place may therefore be
  in nobody's exits until it is found, and a check refuses one that is (section 4.4).
- A thing keeps its identity through sales, theft and defeats by the mark a quest's thing has. A letter uses the same
  mark instead of a new one (section 3.1).
- `--canaries` reads prompts only and has no way to allow a secret that was found out. Both are added (section 8).
- Telling a story to everybody would have been a way to collect regard. Only people the author names count (Q-1070).

Not checked: World Forge's prompts, the export and import of bundles beyond their version check, the web components, and
which of the maps leave a hidden place out today. The second draft hasn't been reviewed.

## Second draft, 2026-12-23

**Claude review, round 1 (2026-12-24).** Verdict: not satisfied, for one blocking and seven major points. It read the
code at document version 75 and ran nothing. Each point was checked in the code before it was acted on, and all of them
hold.

| Review point | Third draft |
|---|---|
| A1-1, blocking. The narration and people's answers aren't compared with withheld lines, though section 8 rests on it | Taken: section 8 says that for these two the only protection is that the words aren't in the prompt. Small talk, life stories and quests written in play are compared. Scenario 5 tests that |
| A1-2, major. No moment is given at which each text stops being withheld, and short names would refuse ordinary talk | Taken: a table in section 8, one row for each kind of text, and the rule for short sentences and short names |
| A1-3, major. Where in the turn a piece from a person is recorded, and whether a fact known earlier counts | Taken: a step `finds_turn` after `story_turn` and before `turn_facts`, which reads the kept record of what each person has let the hero know (sections 4.1, 4.3, 7) |
| A1-4, major. A sold or given thing is removed from the campaign, so it can't be followed or got back | Taken: sections 3.1, 3.2 and 5 say that it is gone. Whether that is right is Q-1071 |
| A1-5, major. `destroy` moves, boarded-up buildings and ruins can take what "stays put" | Taken: a table in section 4.1 and two checks; principle 3 now says "for good". Whether a story may wait for a mended building is Q-1072 |
| A1-6, major. A `place` source works only where there are spots, and a failed search has four wordings | Taken: a check (section 10), and one sentence everywhere (principle 1, step 1) |
| A1-7, major. Several readers of the places name a hidden one, and the loader drops the mark | Taken: section 4.4 lists them, with one shared function and a search of every reader as step 2's first work |
| A1-8, major. `SiteFound` is refused for a place already found | Taken: `knows` uses it only while the place is hidden, else `EntryMet` of the kind `heard_of` |
| A1-9, minor. Whether a kind of row may repeat, and a second quest through a `tell` | Taken: section 5 and the check |
| A1-10, minor. An inscription is neither a thing in the pack nor on the ground | Taken: a branch of its own, a target of the scene, recorded by `TextRead` alone (sections 3.2, 7) |
| A1-11, minor. Telling a story in disguise | Taken: section 5.1 |
| A1-12, minor. The version | Taken: checked at 75; 76 is the next free |

Found while checking, beyond the review:

- A story's `name` was to be shown with its first piece in one place and withheld until the story was known in
  another. It is shown from the first piece.
- Talk overheard in passing is worked out after the step where a story is judged, so a piece in it is recorded one turn
  later. The plan says so.

It didn't check the web side, World Forge's prompts, the shipped worlds' places one by one, or the intent prompt. The
list of readers in section 4.4 isn't known to be whole.

## Third draft, 2026-12-24

**Claude review, round 2 (2026-12-24).** Verdict: not satisfied, for one major point. All twelve points of round 1 are
closed. It read the code and ran nothing.

| Review point | Fourth draft |
|---|---|
| A2-1, major. The loader leaves no place unreached, so an authored hidden room gets a road from its region's capital at launch | Taken: section 4.4 now has three parts, and the second is that no road is made for a hidden place; the checks read the author's own roads; step 2 and scenario 17 |
| A2-2, minor. A quest written in play can't destroy anything, and a destroyed spot takes a marked thing in it along | Taken: the check is for authors' quests and covers a thing lying in the spot (section 4.1, scenario 22) |
| A2-3, minor. What a second source says once the piece is found | Taken: the piece's `log`, as for a clue already found; its own line is never shown (sections 4.2 and 8, scenario 6) |
| A2-4, minor. The table in section 4.1 was broken | Taken |
| A2-5, minor. A story could be completed while the player is away | Taken: `finds_turn` does nothing when `player` is false (section 4.3, scenario 23) |
| A2-6, minor. A short sentence that names somebody counts for more than word for word | Taken (section 8) |
| A2-7, minor. A `place` source is found by noticing, not by any look round | Taken (section 4.2) |
| A2-8, minor. More readers of the places | Taken: `wayside_call`, the meeting places and the market's way in the table; those that follow roads are covered by A2-1 (section 4.4) |

Found while checking, beyond the review:

- `published_locations` drops a `hidden` mark as well, before the loader does.
- A close look isn't among the turns that do nothing in the world, so reading a last piece still completes the story in
  that turn.

It didn't check World Forge's prompts, bundles' export and import, the web components, the intent prompt, or whether a
stolen thing that is given back keeps its mark.

## Fourth draft, 2026-12-24

**Claude review, round 3 (2026-12-24).** Verdict: not satisfied, for three major points, all about hidden places. The
points of rounds 1 and 2 are closed. It read the code and ran nothing.

| Review point | Fifth draft |
|---|---|
| A3-1, major. Leaving out "a place whose only roads come from a hidden one" could cut off the house a hidden room opens from, contradicts the check, and lets such a place be named | Taken: the clause is gone. A place behind a hidden one is hidden itself, and a hidden place's `roads` are never roads of the place they name (section 4.4, the checks, scenario 17). An open place behind a hidden one needs no check of its own: the author's road between them already gets the hidden one refused |
| A3-2, major. The campaign's lore lists every place from the first turn | Taken: the lore never has a hidden place; step 2's search takes in the readers of the published world; the proof in section 8 covers the lore panel |
| A3-3, major. A place found by a story while the hero is elsewhere shows nowhere | Taken: the map also takes `exploration.found`, and the place is heard of as well as found (sections 4.4 and 5, scenario 17) |
| A3-4, minor. Homes, quests' steps and World Forge's connections can bring a hidden place into play | Taken: homes and connections pass it by; a check refuses the rest (sections 4.4 and 10) |
| A3-5, minor. Where a recognized thing is looked for, and a worn one's name on the sheet | Taken (section 5, scenario 20) |
| A3-6, minor. An inside counts as a second region | Taken (section 4.1) |
| A3-7, minor. Which function drops the mark | Taken (section 4.4) |

Found while checking, beyond the review:

- A world written as lore brings its own pages and entries, and the projection passes them through without going over
  the places. Leaving a hidden place out of the loop over places isn't enough there; its entry and page are taken out.
- Another entry's public words can name a hidden place. A check refuses that.
- The inside of a hidden place, if it isn't marked too, would get a road from the region's capital.

It didn't check whether a prompt reads the setup's own list of places, World Forge's prompts, bundles' export and
import, the web components, the intent prompt, or whether a stolen thing that is given back keeps its mark.

## Fifth draft, 2026-12-24

**Claude review, round 4 (2026-12-24).** Verdict: not satisfied, for two major points, both about hidden places. The
points of round 3 are closed. It read the code and ran nothing.

| Review point | Sixth draft |
|---|---|
| A4-1, major. "The maps leave a hidden place out" is not so: the definition the browser gets has its building and name | Taken: laid out with it, so that no house moves at the find, and shown without it, through one view over a session's maps (section 4.4, section 8's proof, scenario 17) |
| A4-2, major. Entering a found place without an entry has one invented, with a history and residents | Taken: from the find on it has the author's own page and entry, made from the campaign's row of the place (section 4.4, scenario 17). It needs a description, which a check asks for |
| A4-3, minor. A world written as lore names the place in more than pages and entries | Taken: facts, retrieval cards, relationships, indexes, story threads and what is marked as discovered too (section 4.4) |
| A4-4, minor. A letter may name the room; the check on names needs a rule | Taken: a letter may; the full name as whole words elsewhere (section 4.4, section 8) |
| A4-5, minor. `SiteFound` has words of its own | Taken: left empty there (section 5) |

Found while checking, beyond the review:

- The kept drawing is shared between campaigns, so the hidden place can't be taken out of that; one campaign may have
  found what another hasn't.
- The screen shows every object of a map while the overlay isn't there.
- Hidden places invented in play are in the maps' definitions today. The same view takes them out.

It didn't check which prompts read the setup's list of places, how the narrator's evidence picks from the lore, the
older map repository, bundles' export and import, World Forge's prompts, the intent prompt, or other web components.

## Sixth draft, 2026-12-24

**Claude review, round 5 (2026-12-24).** Verdict: not satisfied, for one major point, about the maps. The points of
round 4 are closed. It read the code and ran nothing.

| Review point | Seventh draft |
|---|---|
| A5-1, major. A town's drawing follows from every place and every road of the world, so the road that joins a found place deals the houses of every town anew, though the place was laid out from the start | Taken, by the first of its two ways: a hidden place is in no map until it is found, and is then laid on top as a house raised in play is. The view over finished maps is gone (section 4.4, scenario 17) |
| A5-2, minor. On which side the found place's entry joins the lore, and that secrets are taken out of it | Taken: on the world's side, before the campaign's own is merged over it, and through `public_canon` with the whole canon (section 4.4, scenario 17) |
| A5-3, minor. The setup's list of places can be called settled | Taken (section 4.4, the table) |
| A5-4, minor. An export works out its own version | Taken: a test there for what is new, the supported numbers, a model for the sections (section 10) |

Found while checking, beyond the review:

- `SiteFound` has no day. It gets one, so that raised and found places are laid in the order they came.
- A raised place and a found one could get the same point on the turn's own map. They stand at different distances.
- A region with nothing but a hidden place would have no map before the find. A check refuses it.
- The places invented in play change every town's drawing today, whenever one is invented. That is left as it is.

It didn't check the older launch's modules in full, how lore cards are ranked, the revision document's fields, the
markers' bodies, or the web beyond earlier rounds.

## Seventh draft, 2026-12-24

**Claude review, round 6 (2026-12-24).** Verdict: not satisfied, for three major points, all about what a found place
is on the maps and on the ground. The points of round 5 are closed. It read the code and ran nothing.

| Review point | Eighth draft |
|---|---|
| A6-1, major. By its own words a hidden room can become a town, a ruin or a site: its description is read for what a place is | Taken, and further than suggested: what it is follows from the place its first road leads to, never from its description, and it is never a town (section 4.4). An atlas row, services, tags or a map level that make it one are refused (section 10) |
| A6-2, major. A room whose road leads to a building, or to a place found before, finds no town | Taken: the building's town is its town, and one found before can hold the next (section 4.4) |
| A6-3, major. The launch writes each place's land from the world's roads, so the room has no town: no law, wild country, a district that counts as wild | Taken: the launch lays hidden places by the same function as the maps, as if all were found (section 4.4, step 2, scenario 17) |
| A6-4, minor. Nobody is housed in a raised place, but somebody would be in a found one | Taken: `unit_at` and `staples.settlements` pass it over (section 4.4) |
| A6-5, minor. The order by days leaves the same day open | Taken another way: by the count that numbers the raised places, noted at the find, so no day is needed. The roads go in the same order (sections 4.4 and 7) |
| A6-6, minor. A found building changes the number of houses that people are dealt over | Taken: its lot counts as a raised one's (section 4.4) |
| A6-7, minor. A raised building taken down frees its lot as well | Taken: both are named (section 4.4) |
| A6-8, minor. Taking the place's entry out before secrets are removed loses the secrets it holds | Taken: it is taken out after `public_canon`. The words the found entry is made from are cleaned once at launch, so the second pass at every load is gone (section 4.4, scenario 17) |
| A6-9, minor. Smaller points: which functions work on the filtered graph, `SiteFound`'s default and its two emitters, a town's map that opens with the find | Taken (sections 4.4 and 7) |

Found while checking, beyond the review:

- If any road to a town made a building of it, a cave with a road from the gate would stand among the houses. Only a
  road of 15 minutes or less does, the limit the maps have for buildings today.
- A district of a city has no town, so a hidden room there is a venue, as a raised place is.
- Two places can hang on each other's town, so one behind another is laid after that one, whatever its id.

It didn't check how roads are drawn over the terrain, travel and wayside grounds this round, the older launch's
adapters, the World Forge creator's modules, the shipped atlases' rows, the markers' bodies or the web.

## Eighth draft, 2026-12-24

**Claude review, round 7 (2026-12-24).** Verdict: not satisfied, for one major point. The points of round 6 are closed,
the two that were taken another way among them. It read the code and ran nothing.

| Review point | Ninth draft |
|---|---|
| A7-1, major. World Forge's atlas has a derived row for every place, so a stored row brings the words of the description back: the room is a site outside the town, or a town | Taken, both halves: the atlas is made without hidden places, and a stored row gives at most role, site and setting, never kind or town (section 4.4, scenario 17). The check for a `town` row is gone, as such a row does nothing |
| A7-2, minor. A secret written on a place in the topology isn't in the canon | Taken: both are gathered (section 4.4) |
| A7-3, minor. The maps read the revision's words, not the campaign's cleaned row | Taken: for a found place the campaign's row wins (section 4.4) |
| A7-4, minor. A hidden place could change the land of the open ones, or supply a market | Taken: theirs is written first, a district is one by its open venues, a hidden mine supplies nobody, the danger bands count it on purpose. Step 2 goes through every reader of `land` (section 4.4) |
| A7-5, minor. Three wordings: the words that decide, a venue's role, a venue's inside | Taken (section 4.4) |

Found while checking, beyond the review:

- `unit_at` decides about a district by its shown venues, so a hidden venue where there is no open one has no
  settlement to be given.

It didn't check how roads are drawn over the terrain, the older launch's adapters in full, the World Forge creator's
modules, the markers' bodies, the web beyond earlier rounds, each of the many readers of the places, or the atlases of
the worlds in the live database.

## Ninth draft, 2026-12-24

**Claude review, round 8 (2026-12-24).** Verdict: not satisfied, for one major point. The points of round 7 are closed.
It read the code and ran nothing.

| Review point | Tenth draft |
|---|---|
| A8-1, major. With its ground written at launch, a hidden room is one of the town's buildings: a siege or a fire hurts it and the news names it, somebody ill is laid in it, it counts among the town's buildings | Taken another way, at the root: the launch keeps the ground in a field of its own and the find makes it the place's `land`. Until then whatever goes by `land` can't come to it, so no reader needs a check of its own. After the find it may burn like any building (section 4.4, section 7, scenario 17) |
| A8-2, minor. With the graph filtered, the preview has no hidden places to show | Taken: it adds them itself (section 4.4) |
| A8-3, minor. The stored row is dropped before it can be read | Taken: read from the atlas's document, against the closed lists (section 4.4) |
| A8-4, minor. A hidden venue with a port's or a mine's words would be open ground | Taken: a venue's site follows from its role (section 4.4) |
| A8-5, minor. A hidden mine still shows in the crafts | Closed by the answer to A8-1 |

Found while checking, beyond the review:

- After the find three functions would still put the room to use: a district's stall, the bed of somebody who moved to
  the town, and the count of chapels and inns that spares the last of its kind. They pass it over, as they should a
  place nobody lives in.
- The danger bands count hidden places on purpose, so they read the kept ground too.

It didn't check every reader of the places nor every caller of `places_of` and `buildings_of`, how roads are drawn over
the terrain, the markers' bodies, the World Forge creator's modules, the older launch's adapters in full, whether a
hidden place's words reach the models that draft a world's main story and ability trees, the web beyond earlier rounds,
or the atlases in the live database.

## Tenth draft, 2026-12-24

**Claude review, round 9 (2026-12-24).** Verdict: not satisfied, for one major point. The points of round 8 are closed,
and the ground given only at the find holds everywhere else it was traced. It read the code and ran nothing.

| Review point | Eleventh draft |
|---|---|
| A9-1, major. The creatures' habitats are worked out once at launch from every place, hidden ones too. Without `land` a beast whose only cave is the hidden one is stored as living in the open fields, and a hidden room makes a city region a ruin | Taken: `ecology._land` reads the kept ground where a place has no `land` (section 4.4, scenario 17) |
| A9-2, minor. A row of `place_works` for a hidden room is refused with a wrong reason, and accepted it would tell the hero of the ruin on the first day | Taken: refused with its own reason (sections 4.1, 4.4 and 10) |
| A9-3, minor. A creed's hidden chapel passes the check and competes with the town's own after the find | Taken: refused, and so are a court, a jail and a group's place, as every row that gives a hidden place a use or a state (sections 4.4 and 10) |
| A9-4, minor. What the find does with a place that has no kept ground isn't said | Taken: an invented place keeps its `land`; the field goes in the same write (section 7) |

Found while checking, beyond the review:

- An author's own `yields` for a hidden mine don't go by `land`, so `stands.borne` passes over hidden places itself.
  This was put into the tenth draft just before it was read.

It didn't check every caller of `settlement_of`, parts of `rules/places` (plots, the works' queue, raising), whether a
creature of a shipped world is really touched by the first point, the atlases in the live database, the World Forge
creator's modules, or the web beyond earlier rounds.

## Eleventh draft, 2026-12-24

**Claude review, round 10 (2026-12-24).** Verdict: **satisfied.** Nothing blocking or major is open. It also read the
whole plan as somebody who has to build it and found no part that can't be built as written. It read the code and ran
nothing.

| Review point | Twelfth draft |
|---|---|
| A10-1, minor. "Any row that gives a hidden place a use or a state" can't be coded, misses rows (a fact's `whereabouts`, a beat's move, the conditions of a broker's job and a goal's hire) and contradicts `yields`, which are allowed | Taken: a closed list of what is refused (section 10), and of what a hidden place may have (section 4.4) |
| A10-2, minor. A person's fact that names the room has no answer | Taken as advised: like a letter. In that person's prompts only, elsewhere from the turn the hero is told (sections 4.4 and 8) |
| A10-3, minor. Three more readers: the ground in the player's view, the map overlay's politics, a person's quest hints. The test marks neither a place's id nor its things | Taken: in the table of section 4.4, and both are marked (section 8) |
| A10-4, minor. The bundle's version rises in step 4, but steps 1 and 2 already ship worlds with the new parts | Taken: in step 1 (section 11) |
| A10-5, minor. Version 76 may be taken by then | Taken: the next one free at the merge (section 10) |

It didn't check every reader of the world's places nor every caller of `settlement_of`; `plots.py`, `raising.py`,
`standing.py` and the works' queue in full; the World Forge creator's modules; the drafting of the main story beyond
`arc/acts.py`; or the shipped worlds' creatures and stored atlases. Step 2 begins by going through the readers.
The twelfth draft's own changes weren't read again.

## Reviews of the build

The five steps as they stood on branch `rpg-finds` on 2026-12-24. Two agents read the code, each one half of it, and
ran probes of their own. What each round found was mended on the branch, with a test for each point.

### First round, 2026-12-24

**In play (reading, finding, telling, hidden places, what is withheld). Verdict: not satisfied.** One major finding, one
minor. It looked for a leak in payloads and prompts and found none.

**Written worlds (the loader, the checks, the editor, World Forge, the lore). Verdict: not satisfied.** Three major
findings, five minor.

| Review point | What was done |
|---|---|
| Play 1, major. Two stories known in one turn that lead to the same hidden place find it twice, which the reducer refuses | Mended: what one turn's stories lead to is given once |
| Play 2, minor. The journal lists a story by a place where a piece lies, even when that piece was found elsewhere, which says that something is there | Mended: by the place where its first piece was found, which the story keeps (section 7, `at`), else by a place it is about that the hero has been to |
| Worlds 1, major. The lore panel names a quest that a story opens, and the readable things, before anything is found | Mended: both are kept out of the lore until the hero has come upon them (`come_across`) |
| Worlds 2, major. If a world can't be read at World Forge's second step, the state that is written then loses the first story | Mended: a step changes what is kept at the moment of writing. Two steps at once keep both their stories |
| Worlds 3, major. The barred places are looked for among the open ones only. A piece may lie in a hidden room that is private, or whose only way in is through somebody's house | Mended: hidden places are read too, and one is barred when every way into it is |
| Worlds 4, minor. A hidden place's difficulty isn't checked | Mended: 1 to 20, or refused |
| Worlds 5, minor. The editor's new ids are free only in their own list | Mended: free in the whole draft, and an older row keeps its id |
| Worlds 6, minor. World Forge's writer is sent people kept from players, names with a secret in them, and the quests that a story opens | Mended |
| Worlds 7, minor. The plan says a text may have a `name` | Corrected in section 16 |
| Worlds 8, minor. A fact that a rule wants to be false counts as opening its quest | Mended |

**Found by the watch in the same round** (`--canaries`, widened to the quests that stories open and to the lore):

- the rooms of a site the game master invented were on the map, and named in a report, before the site was found;
- a waiting quest's title was in the lists of the intent and the game master's prompts.

Both are mended. Two shipped stories were changed as well, because readers given an `enough` set missed them: the hoist
stone on the Market Road now says what the owners paid for, and the lanterns in Vesper-9 say whose they were.

### Second round, 2026-12-24

**In play. Verdict: not satisfied.** Both findings of the first round are mended. One new major finding, three minor.

**Written worlds. Verdict: satisfied.** All eight findings of the first round are mended. One new minor finding.

| Review point | What was done |
|---|---|
| Play 1, major. A quest that a story opens by a fact's effect alone, with no `requires` of its own, is still offered in talk before the story is known | Mended where it is decided whether a quest may be offered (`rules/consequences.quest_open`), which its giver and the game master both ask. The main story's own offers leave it out too |
| Play 2, minor. A quest the hero already has counts as waiting while its fact isn't true, so it is missing from the lists | Mended: a quest in the log waits for nothing, unless it was only made and never offered. The watch over the suite does the same |
| Play 3, minor. An opened quest comes back into the lore as an entry, without its page | Mended |
| Play 4, minor. One lying copy with a story's mark takes an ordinary item, and all its other copies, out of the lore | Mended: the item stays if a copy without the mark lies anywhere, or if the marked copy has a name of its own |
| Worlds 1, minor. A page of the lore about the waiting quest and somebody else as well is shown, and may say what the quest asks for | Mended: the release refuses such a page (`hidden_checks.told_early_findings`) |

The three shipped worlds keep out of the lore exactly what they did before the fourth change: five entries on the
Market Road, two in Aurelia and three in Vesper-9.

**Found by the targeted tests in the same round.** Two tables that say how a step or a reason treats a hero in disguise
had no row for this build: `finds_turn` writes only what the hero knows, and `told_story` moves the regard for whoever
the person takes the hero for (section 5). Both rows are written; the code did this already. A third table, in
`test_lives_ways.py`, has no row for `places/condition:turned_out`. That was so before this branch began and is mended
on main.

### Third round, 2026-12-24

**In play. Verdict: not satisfied.** All of the second round's findings are mended. One new major finding, four minor.
The reviewer of the written worlds was satisfied in the second round and was not asked again.

| Review point | What was done |
|---|---|
| 1, major. A quest that waits for an old story is still offered when it is a companion's own story (`personal_story`) | Mended (`rules/party/stories.py`): the offer asks `quest_open`, as every other one does. Until the quest may be offered, no other story is written in its place |
| 2, minor. A new campaign's log can start with such a quest | Mended: the release refuses one that is an opening quest of a place or that a story seed leads to, and a main story that begins with one is refused where it is checked |
| 3, minor. A marked copy with a name of its own kept its item in the lore, though the item's own name and description may be what tells. The second round's change brought this in | Mended: a name shows nothing. The item stays only if another copy without the mark lies somewhere, somebody sells it or a creature carries it |
| 4, minor. The check for pages that tell a quest too early refused innocent worlds: a quest called "The Ferry" refused any page with a ferry | Mended: an article doesn't count as a word, and the title is looked for only in rows that name the quest |
| 5, minor. The same check read no world written as rows of people, places and things | Mended: it reads the lore as a new campaign gets it, entries included |

The three shipped worlds still keep the same five, two and three entries out of the lore, and pass the new checks.

### Fourth round, 2026-12-24

**In play. Verdict: satisfied.** All of the third round's findings are mended. Two new minor findings, both mended here
and reviewed in the fifth round.

| Review point | What was done |
|---|---|
| 1, minor. A companion whose own quest the world has closed for good never has a story, and so can never be wed. The third round's change brought this in | Mended (`rules/consequences.quest_shut`): a quest that is closed or forbidden counts as none of theirs. The game master may write another, and a vow waits only for that |
| 2, minor. A page that names the quest and a person had the quest's title looked for in everything about that person | Mended: only the page counts as naming the quest |

### Fifth round, 2026-12-24

The last of the five rounds the owner allowed. The reviewer of the written worlds read again what had changed there since
the second round.

**In play. Verdict: satisfied.** Both of the fourth round's findings are mended, and `quest_open` answers as it did
before it was split (80,000 answers on made-up campaigns compared).

**Written worlds. Verdict: satisfied.** The findings of rounds 1 and 2 stay mended. Two new minor findings.

The two findings about written worlds were mended after this round, with tests, and have not been reviewed.

| Review point | What was done |
|---|---|
| Worlds 1, minor. The check for lore that tells a quest too early looked only for the whole objective, to the letter: its first sentence alone passed, and so did a line break or a curly apostrophe | Mended: each sentence of five words or more is looked for as well, whatever its line breaks, apostrophes and closing mark. A paraphrase still passes, and section 16 of the plan now says so |
| Worlds 2, minor. The main story's writer was shown the quests that wait for an old story, and was refused if a draft began with one | Mended (`main_story_drafting.story_digest`): it isn't shown a quest that can't begin a story. The editor's form still lists them |
| Play 1, minor, older than this branch. A companion whose own story has failed can never be wed, though `party.md` asks only for a story that has ended and wasn't abandoned | Mended on the owner's word (2026-12-24): a story that failed is behind them like one that was completed (`rules/party/romance.py`). One that the hero gave up still isn't |

## The nine shipped stories, 2026-12-24

**Outside review of the stories, handed over by the owner (2026-12-24).** Verdict: keep the nine. Fix the source model,
what each sufficient set shows and the validation of consequences. The review was written from the stories as a reader
sees them (their pieces, truth, `told` and reactions), and each point was checked against the build.

| Review point | What was done |
|---|---|
| A piece should be able to have several sources, people included | Built already: one to six sources, a person's fact among them (section 4.2). Six of the nine have a piece that somebody can also tell |
| Every `enough` set must show by itself all that `told` says | Taken. The release refuses a name a set never shows (`story_grounds.told_problems`), and World Forge holds every statement against every set with a call of its own. In its first full run on the nine, that call asked for something in 11 of their 13 sets; on the texts as they ship it asks for nothing. In some the pieces now show more, in others `told` claims less |
| A person's reaction needs a tie the world already has | Taken (`story_grounds.tell_problems` and the same call). Orik's brother stands in what Orik knows. Three others were wrong and are mended: Bran's loan to the miller and Dex's yearly guest are now things they know, and Elyra, who grew from a tree, no longer speaks of having been a girl |
| More variety: not every mystery should end in a hidden act of heroism | Taken for World Forge: ten kinds of story, asked for in turn (section 10). The nine are kept, as the review advised, and still lean that way |
| Say what each kind of consequence does, `recognized` above all | It was defined (section 5); it now also says that it is no reward |
| World Forge: physical plausibility, and pieces worth reading by themselves | The first is looked for by the call; the second is asked of the writer and left to whoever reads the draft |
| Test every `enough` set separately, and keep the targets of 8 in 10 and 2 in 10 | Done so before and now (`scripts/rpg_old_story_eval.py`), with what each set doesn't show beside it |

**Second outside review, of the mended stories, handed over by the owner (2026-12-24).** Verdict: keep all nine and don't
rewrite them; correct the sets that aren't enough, give the pieces independent sources, and test drafts for variety and
for what their sets show.

| Review point | What was done |
|---|---|
| Nine lanterns: the names and the lanterns don't show that the nine were Odile's own dead | Mended: the tag on each lantern now says whose it was and what took them |
| Two winters of letters: the tree and the notices don't show who wrote the letters | Mended: they are no longer enough. The tree stays as an extra piece. The copybook now has Hale's name in it, and his desk is a second source of the same piece |
| The hundred of Skybridge: the stone and the poles don't show that the garrison had gone | Mended: the sill by the poles counts supper for one, nine times |
| Whatever a story tells must be shown by every set, as an absolute rule | Taken. The grounds call now names each claim and says which finds of each set show it, and code decides (`old_story_reader.unshown_claims`). Before, the model gave one verdict on the whole, and had passed the poles. The new call, on the nine with every set and every source, also asked for something in The last miller, The fifth name, The keeper who slept and One lift a night. Their pieces now show more or their stories tell less |
| Each source should establish a piece by itself, by its own method and text | Built already as a list of sources; now said as a rule (section 4.1) and tested: every set is held against `told` once with each source. What Rhea, Tomas and Oda say, the bell-cairns and the kitchen poles now give as much as the pieces they stand in for |
| The sword of The keeper who slept must be in the world before the story says whose it was | Mended: the keepers' wall gives a sword of the Watch for ten winters, Captain Bryn says that Hanne Orr took hers with her, and its description fits a watchman's sword |
| A player shouldn't be able to foresee what kind of thing comes out; most of the nine turn on somebody hiding something | Taken for World Forge: somebody who isn't told which kind was asked for reads the draft, and refuses one of another kind, or one that turns on something hidden where its kind doesn't. The nine still lean that way, as the review accepts |
