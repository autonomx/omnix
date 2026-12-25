# Reviews of The opening screen

What each review of [opening-screen.md](opening-screen.md) found and what was done about it. The plan alone says what is
to be built. Section numbers are the plan's, as the draft that was read had them.

## First draft, 2026-12-24

**Outside design review, handed over by the owner (2026-12-24).** Verdict: a strong proposal whose direction should be
kept, to be corrected first on five things: a player with only deleted campaigns, an explicit *Title screen*, who stands
beside the hero, a fresh recap, and when a stored card is out of date. Each point was checked in the code before the plan
was changed; nothing was run.

| Review point | Second draft |
|---|---|
| 2A. After an explicit *Title screen*, a reload within ten minutes would throw the player back into the campaign | Taken: a table of situations, where the player's own choice wins and survives a reload (section 2.1) |
| 2A. A reload during play returns to the campaign, with no time limit named | Taken in part: within ten minutes of the campaign being on screen. That time is renewed while it is shown, so reading isn't an absence. A tab the browser brings back the next day opens on the title screen |
| 2A. Bind what the tab remembers to the workspace, and check the campaign can still be entered | Taken, by asking the server rather than by keeping the workspace in the tab: a campaign is entered only if the title route has it as this workspace's and active (section 2.1) |
| 2B. A player who deleted every campaign would be treated as new | Taken: the title route names three states, and a page of its own shows what can be brought back. "Never made one" and "all gone for good" can't be told apart once the sweep has run, and get the same first visit (sections 1.2 and 2.2) |
| 2C. Is `active_members` who is present, or who belongs to the party? | Checked: who is present. It leaves out those told to wait, and those held captive carry the same mark. The plan now says so, and a test holds it (section 2.2) |
| 2D. How the recap changes with the chosen card, and never shows another campaign's | Taken: a route of its own, answers kept by campaign, a late one ignored (section 2.2) |
| 2D. Whole sentences from the end, markup taken out, nothing shown when there is no telling | Taken (section 2.2) |
| 2E. Every change to what a card shows raises the revision or invalidates the card | Taken as a rule. The code keeps it already: three places write a campaign's row, and each raises the revision. What can change without one stays off the card (section 2.2) |
| 2E. Include the version of a world's scenery | Taken another way: scenery isn't on the card but looked up beside it, under its own version (section 2.2) |
| 2F. Search all campaigns on the server, by pages, and keep deleted ones apart | Taken, with a route of its own. Today's list sends both kinds in one, so with many campaigns the deleted ones fall off its end (section 2.2) |
| 2G. The scenes need a home shared by the title screen and play | Taken: `sceneArt/`, beside `mapArt/` (section 5) |
| 3. *Try again* after a failed load, and a button that can't stay dead | Taken (sections 1.1 and 2.1) |
| 3. *Undo* and *Recently deleted* use one operation; days counted from the deletion | Taken (section 2.5) |
| 3. A repeated quick start gets the same answer, not a refusal | Taken: the campaign's id is made from the request's (section 2.3) |
| 3. A fallback for unknown scenery; stored with the world, never asked for at opening | Taken: piece by piece (section 2.4) |
| 4. Q-1085 to Q-1093 | Agrees with all nine. Its two conditions are in the plan: the heroes' abilities are tested (step 2), and *Title screen* wins (section 2.1) |
| 5. Ten more tests, and four more campaigns to test with | Taken, each in the step it belongs to (section 7) |
| 6. The same six steps, with the edge cases as part of each | Taken: "a step isn't done until" (section 7) |

Found while checking, beyond the review:

- **Bringing a campaign back as the first draft had it would have broken it.** Archiving raises the row's revision but
  not the document's own, nor its hash, and a turn is checked against the document's. With only the status turned back,
  every turn would be refused as out of date. Restoring now writes the whole document, and its test plays a turn
  (section 2.5).
- **The recap could have told what an undo took back.** The first draft read the newest stored telling, and the tellings
  of undone turns are kept (section 2.2).
- **A launch that fails archives what it has.** Two quick starts at the same moment with one id could have archived each
  other's campaign, and a failed one would have stood in *Recently deleted*. Hence a lock and a mark (section 2.3).
- **Only looking would have changed older campaigns.** The ordinary load stores a document's upgrade as a turn. A card
  now upgrades in memory only (section 2.2).
- A change to the code that works out a look changes cards without any revision. A test of fixed cards asks for a new
  card version (section 2.2).
- The search needs the hero's name as a column; title and place are columns already (section 2.2).

## Third draft, 2026-12-24

Codex had no usage left (its limit resets on 2027-01-20), so the Claude agent reviews this plan alone.

**Claude agent review, round 1 (2026-12-24).** Verdict: not satisfied, for eight major points; none is blocking. It read
the code and ran nothing. Each point was checked in the code before the plan was changed.

| Review point | Fourth draft |
|---|---|
| A1-1, major. Only FLUX.2 klein can follow a drawing; with another active model every scene fails | Taken: scenes always name FLUX.2 klein, in the question, the load and the job (section 2.6, Q-1099) |
| A1-2, major. A model loaded beforehand stays loaded when no job follows, or it is cancelled | Taken: there is no load beforehand. The scene's job loads the model and frees it whatever came of it (section 2.6) |
| A1-3, major. "One loaded before stays" isn't so: the settings fill in `unload_after_generation: true` | Taken: the job says `false` in so many words, and what the job loaded is freed by the job (section 2.6) |
| A1-4, major. Free video memory isn't always checked, and the catalogue has no number for Krea 2 Turbo | Taken: the sentence is corrected, and what stays unchecked is said (section 2.6). Scenes load neither of those models |
| A1-5, major. Five play panels read the campaign from the browser's storage | Taken: the workspace hands it to them, in step 1 (section 2.1) |
| A1-6, major. A campaign beyond the first 100 gets no resume turn | Taken: `RpgOpening` passes what the workspace needs (section 2.1) |
| A1-7, major. World Forge lives inside the play header, and its address wasn't in the table | Taken: a page of its own from step 1, and the table's first line (sections 2.1 and 5) |
| A1-8, major. Places under a roof have weather in the snapshot, so it would rain in a tavern | Taken: the scene asks `weather.sheltered`. Under a roof there is no weather, hour or season, so one painting serves always; scenario 8 is corrected (sections 2.4, 2.6 and 8) |
| A1-9. A rejected picture comes back with the next *Paint* | Taken: *Remove* deletes the row (section 2.6) |
| A1-10. `generate_world_images` neither locks nor looks for an unfinished job | Taken: a function of its own (section 2.6) |
| A1-11. The service hides the reason for a failure | Taken: a short list of reasons, and rows for the service being off or busy (section 2.6) |
| A1-12. `session_images` and painting by name would take scenes too | Taken (section 2.6) |
| A1-13. The sync reads every job of the world | Taken: only the shown campaigns' scenes (section 2.6) |
| A1-14. A launch cut off before its binding is answered with a broken campaign | Taken: archived with the mark, and launched again under the next id (section 2.3) |
| A1-15. Archiving twice changes the times; older deletions have no stored time | Taken (section 2.5) |
| A1-16. A spot on the road isn't among the places | Taken (section 2.2) |
| A1-17. A card that can't be read is worked out again at every opening | Taken: the plain card is stored (section 2.2) |
| A1-18. What an archived world's painting does | Taken: shown, without its buttons (section 2.6) |
| A1-19. `NOT_TRACKED` and eight tests use `rpgUiPreview.ts` | Taken: moved first (section 5) |

Beyond the review, the owner decided Q-1094 to Q-1099 in advance: "go with recommended for all decisions".

What it didn't check: nothing was run; how a painting made from these drawings looks; a cloud server beyond the refusal;
whether another service can push the image model out of memory; `looks.md` and `maps.md` line by line; accessibility and
the phone layout.

## Fourth draft, 2026-12-24

**Claude agent review, round 2 (2026-12-24).** Verdict: not satisfied, for two major points; none is blocking. It called
all nineteen points of round 1 closed. It read the code and ran nothing. Each point was checked in the code first.

| Review point | Fifth draft |
|---|---|
| A2-1, major. A city's venues get no ground: they are sites, and `terrain_of` gives nothing in a settlement | Taken: an ordered list, in which a closed place in a settlement is a `room` and an open one a `street`. The Undertone and the Saint Voltage Market are in step 5's cases (sections 2.4 and 7) |
| A2-2, major. The table and the text disagree about a mine open to the sky; cellar, sewer, lair, tower, ruin, camp and grove aren't named, nor a ruined building | Taken: `sheltered` alone decides hour, season and weather, and the list names every kind (section 2.4). The painting's key and step 5 say the same |
| A2-3. `/generate` refuses before the code that would load; the mark has to get there | Taken: a field of the job's input, one load function shared with *Load*, and the reason in the stream too (section 2.6) |
| A2-4. One job can't have its own number of attempts | Taken: the error that ends a job at once (section 2.6) |
| A2-5. The document carries a binding before the campaign is bound; a cut-off launch nobody repeats stays in front; a repeat after a lost failure | Taken, without the mark it suggested: a quick start's campaign with no row in the binding table is passed over everywhere, and a repeat goes on to the next attempt (section 2.3) |
| A2-6. A cancelled scene job shows as failed | Taken (section 2.6) |
| A2-7. The scene's job may free a model somebody pressed *Load* for meanwhile | Taken: that *Load* keeps it (section 2.6) |

What it didn't check: nothing was run; how a painting looks, and whether FLUX.2 klein follows the guide; Aurelia's
places one by one; whether an image job's time limit now has to cover the load too; whether another service can push the
image model out of memory; a cloud server beyond the refusal; accessibility and the phone layout.

## Fifth draft, 2026-12-24

**Claude agent review, round 3 (2026-12-24).** Verdict: satisfied. No blocking or major point is open. It called all
seven points of round 2 closed, walked the cases of a cut-off quick start and the bundled worlds' places through the
rules, and read the code; it ran nothing. Its five new points are minor. Each was checked in the code first.

| Review point | Sixth draft |
|---|---|
| A3-1. An underground place whose name gives no kind of site is drawn as a room | Taken: line 3 also asks the exposure and the land (section 2.4) |
| A3-2. A cut-off launch nobody repeats is never cleaned up | Taken: the daily sweep takes it after a day (section 2.3) |
| A3-3. The old menu shows it until step 3 | Taken: its list passes over it too (section 2.3) |
| A3-4. A quick start's campaign imported without its binding would vanish | Taken: bound from the document, or refused with the reason (sections 2.3 and 7) |
| A3-5. `here` folds the sky into fewer words, and has no dawn | Taken: which words, and from where (section 2.4) |

Codex never read this plan: its usage limit was reached. The agent's verdict is the whole review.

What it didn't check: nothing was run; Aurelia's places one by one; whether an image job's time limit now has to cover
the load too; how paintings look, and whether FLUX.2 klein follows the guide; cloud servers beyond the refusal, and other
services taking the image model's memory; accessibility and the phone layout.

## The build, 2026-12-25

A Claude agent, not the one that reviewed the plan, read all seven steps on branch
`rpg-opening-screen`.

**Round 1.** Verdict: not satisfied, for one blocking point.

| Review point | What was done |
|---|---|
| R1-1, blocking. An answer kept from an earlier visit to the title could count the same absence twice | Fixed: visits are numbered over all of them, and *All campaigns* looks the last played time up afresh |
| R1-2. A picture asked for just before entering a world could still be posted | Fixed: it isn't posted, or is given up |
| R1-3. A painting job could be tried again after its model was let go | Fixed: its failures are final |
| R1-4. The menu's button lost the focus after a rename or a save | Fixed |
| R1-5. The world's lore opened from play changed the address | Fixed |
| R1-6. A missing image service had two reasons | Fixed: one |

**Round 2.** Verdict: satisfied. No blocking or major point is open, and the fixes broke nothing it could find.

| Review point | What was done |
|---|---|
| R2-1, minor. Leaving and coming back while the resume turn is still running can send a second one for the same absence | **Not taken,** an accepted limit: at most 12 more ticks, 120 minutes of game time. The bound would need the clock read on the turn's path, and the plan leaves the resume turn as it is |

What it didn't check: real paintings, a real model choosing scenery, and the look in a browser.
