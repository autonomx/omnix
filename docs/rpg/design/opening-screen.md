# The opening screen: one button back into your story

**Status:** plan, sixth draft, 2026-12-24, after an outside review and three rounds of the Claude agent's, which ended
satisfied ([its reviews](opening-screen-reviews.md)). Codex had no usage left, so the agent reviewed alone. Built, all seven steps, on branch
`rpg-opening-screen` (what is owed: [current state](../current-state.md)). Checked against `main` at document version 80 by reading the code; nothing was run. The owner approved the look,
from a clickable mockup outside the repository ([RPG opening screen](https://claude.ai/artifact/7mH1JNhdZbxAhuUmytWXpZ),
private to the owner). Q-1085 to Q-1099 are decided, each as recommended (owner, 2026-12-24; section 9).

The owner asked for it on 2026-12-24, with a picture of another AI role-playing game's title screen: "one thing we need
to take a look is the opening of the rpg game to make it accessible for the user." On the mockup: "can we make it pop
out more, a bit more 3d looking." On where the art comes from, the owner agreed the same day: a few fixed scenes first,
then scenes that follow the saved campaign. On the finished look: "looks good enough. can we also add an option to be
able to generate the image using image generation that omnix already has?"

**The heart of it: opening the RPG shows your story and one large button.** A returning player sees where they stopped
and presses *Enter the world*. A new player picks one of three heroes and is playing. Nothing in the world moves, and no
model is called, until they enter. The one exception is a player who asks for a painted picture of their scene.

## 0. Why: what the engine has today

| What | Where | What it doesn't do |
|---|---|---|
| Opening the RPG goes straight into the stored or newest campaign | `RpgWorkspace.tsx` (the effect that sets `sessionId`) | There is no moment to choose. Every tab, rail and button is there at once |
| The world moves on after ten minutes away | `useRpgResumeAfterAway.ts` | It runs as soon as a campaign is selected, so only looking at the RPG spends a turn |
| A campaign menu: continue, new, load, save points, demo | `RpgCampaignMenu.tsx` | It is behind a header button. Rename and delete use the browser's own boxes |
| A made-up campaign (Alyndra) when there is none | `rpgUiPreview.ts`, read by `rpgUiState.ts` | A new player sees a game that isn't theirs and can't be played |
| Making a campaign: world, opening, hero | `RpgCreateCampaignWizard.tsx`, `RpgCampaignCharacterStep.tsx` | Many choices before the first line of story, and a page reload at the end |
| The starter world, The Market Road | `genesis/worlds/builtin_worlds.py` | It is installed at the first classic new game or demo, so a new player's world list is empty |
| Ready-made heroes in an opening: `protagonist_options` | `genesis/worlds/contracts.py` | Of The Market Road's openings only the demo has one |
| The campaign list, without reading saved games | `rpg_repository.list_campaign_summary_sources`, migration 0157 | A row has title, place, level and turns; no hero, hour or weather |
| Deleting a campaign: archived, really deleted after 30 days | `session_records.archive_session_in_postgres`, migration 0171 | Nothing brings one back |
| Portraits from a look, place kinds, weather and season | `world/looks/`, `rules/ecology.py`, `environment_snapshot.place_snapshot` | Used in play only |
| Painted pictures: a world's people, creatures, cover and maps, and what a campaign's hero met | `genesis/worlds/world_images.py`, `campaign_images.py`, `map_paint.py` | Painted from the World Forge only, and none is of the place where the hero stands |
| One picture behind every story, everywhere | `SCENE_ART_SRC` in `RpgStoryScene.tsx` | It is always Glimmerdeep Pass |

## 1. What the player sees

### 1.1 Coming back

The whole window is a scene. Over it, from top to bottom: the campaign's title, carved; the hero's name; one line, "Rusty
Flagon Tavern · Day 4, evening"; **When last we left**, two or three sentences of the last story text; and **Enter the
world**, the one large button, with "Nothing has moved since then" under it.

Below stand the campaigns as picture cards: the one in front, marked, and up to four others, as many as the window has
room for. Choosing one makes it the campaign in front: the scene, the
title, the line and the recap change together, and nothing else happens until *Enter the world*. The last campaign's
recap is never seen under another's title: until the new one has come, its place is empty.

The other choices are **Quick start**, **New campaign** and **All campaigns**. *Worlds*, *Settings* and *Picture* are
small, in the corner.

***Picture*** offers **Paint this scene**: Omnix's own image generation paints the place where the hero stands, in its
hour and season, and the painting takes the place of the drawing. It happens only when the player asks. The drawing
stays until the painting is ready, and whenever there is none (section 2.6).

On entering, the view moves into the scene and the play screen appears. If the player was away for ten minutes or more,
the resume turn runs then, as it does now, and its "While you were away" is the first thing in the story.

If something can't be loaded, the page says so in a sentence, with **Try again**. *Enter the world* works again after a
failed try. Nothing is entered by itself.

### 1.2 The first time

No campaign, and none that can be brought back: the scene is the road outside the Rusty Flagon. "Who are you?" stands
over three ready-made heroes, each a portrait, a name, what they are and one sentence. A click on one, then *Begin*, and
the story starts. Under them, small: *Make my own hero* and *Choose another world*.

**Somebody who deleted every campaign isn't new.** While one can still be brought back, the page says "You have no
campaign open" and shows the deleted ones as cards, each with *Bring back* and its days left. *Quick start* and *New
campaign* stand beside them. When the last one is really gone, it is the first visit again.

### 1.3 All campaigns

One page of cards, newest first, with a search field from ten campaigns on. The search looks through every campaign, not
only the cards on the page, by title, hero and place. Each card plays on a click, and has a menu: rename (in place),
save to a file, delete. *Import* is at the top.

Deleting takes the card away at once and shows "Deleted. Undo" for ten seconds. **Recently deleted** is a list of its
own, at the bottom: what can still be brought back, and for how many days. A deleted campaign is never among the others.

### 1.4 New campaign

Three steps, each with one question:

1. **Which world?** Covers, with a line each. The Market Road is always there.
2. **Where does it begin?** The world's openings, the recommended one chosen already.
3. **Who are you?** The opening's ready-made heroes if it has any, and *Make my own*, which is today's character step.

What today's wizard also offers (pace, danger, story premise, seed) stays, folded under *More choices* with the
player's saved defaults.

### 1.5 The look

As in the mockup, on every opening page:

- Night blue under a thin gold frame, the title in gold letters, the hero in a round portrait on each card.
- Drawn layers (sky, far, middle, figures, near) that shift with the mouse, and drift slowly without one.
- Buttons with a thick lower edge that sink when pressed. Cards that tilt toward the mouse, with the hero standing in
  front of the frame.
- `prefers-reduced-motion`: no drift, no tilt, no move into the scene; a short fade instead.
- On a phone: one column, *Enter the world* visible without scrolling, no tilt.
- Everything works by keyboard, focus starts on the large button, and the scene is `aria-hidden`.

## 2. How it works

### 2.1 The title screen stands before the workspace

- A new component, `RpgOpening`, is what the module loads. It shows the opening pages and mounts `RpgWorkspace` only
  when a campaign is entered, with that campaign's id. The workspace isn't mounted before, so its resume turn and its
  polling can't run early. That is the guarantee, not a flag.
- `RpgWorkspace` no longer picks a campaign by itself; the effect that falls back to the newest one goes.
- While the workspace loads, the scene stays in front of it and fades when the campaign is ready. A failed load unmounts
  the workspace, stays on the title screen, says why, and gives the button back.
- The play header's campaign button gets **Title screen**. It closes nothing in the campaign: every turn is saved as it
  is played.

**When it is shown** (Q-1086). The first line that fits decides:

| Situation | What the player gets |
|---|---|
| The page's address names a world being edited (`parseWorldEditorRoute`) | The world library with that editor, as now |
| They chose *Title screen* and haven't entered since | The title screen, after a reload too |
| The page is reloaded, or they come back from another part of Omnix, within ten minutes of being in the campaign | The same campaign, where it was, a fight included |
| The same after ten minutes or more | The title screen |
| The RPG is opened in a new tab, or for the first time | The title screen |

- A tab remembers this for itself in `sessionStorage`: `title`, or the campaign's id and when it was last in front of
  the player. That time is renewed while the campaign is on screen, so a long read isn't an absence. The resume turn is
  another matter and stays as it is: it counts from the last turn played, whichever road leads back in.
- **What a tab remembers is a wish, not a permission.** The title route is asked first, and the campaign is entered only
  if it is this workspace's and active. If it isn't, the player is on the title screen and the memory is cleared.
- The campaign last chosen, kept in `localStorage` today (`omnix:rpg:selected-session-id`), may at most choose which
  card stands in front. It never enters one, and **only the title screen reads or writes it.** Today five play panels
  (`RpgSettingsPanel`, `RpgVoicesPanel`, `RpgPromptsPanel`, `RpgLorePanel`, `RpgGameMasterPanel`) take their campaign
  from it. With two tabs, a click on another card in one would make the other's settings change the wrong campaign. In
  step 1 the workspace hands each of them the campaign that was entered.
- **What the workspace needs about its campaign comes with it:** `RpgOpening` passes the id, the title and when it was
  last played, from the card. Today the workspace looks the last two up in a list of the first 100 campaigns, and for
  one beyond them the resume turn would never run.
- **The world library has its home here.** It is mounted inside the play header today, through the campaign menu, so
  without a workspace nobody could reach World Forge. From step 1 *Worlds* in the corner opens it from `RpgOpening`, as
  a page of its own with a way back; the play header's way to it leads to the same page.
- The wizard and the world library end by entering the new campaign. Their `window.location.reload()` calls go: after a
  reload the player would be on the title screen again.

### 2.2 What it reads: a card for each campaign

`GET /api/rpg/title` returns the newest campaign's card, up to four more, and which of three states the player is in:

| State | When | What comes with it |
|---|---|---|
| `returning` | An active campaign exists | The cards |
| `only_deleted` | None is active, and one can be brought back | Those cards with their days left, and the ready-made heroes |
| `first_visit` | Neither: never made one, or all are gone for good | The starter world's ready-made heroes |

No turn, no model call, no write to a campaign. **So the ordinary load can't be used:** it stores the upgrade of an
older document as a turn. A card reads the stored document and upgrades it in memory only (`upcast_if_outdated`).

A **card** holds only what the hero knows, and is computed by code from the saved campaign:

| Field | From |
|---|---|
| Title, last played, turns, level | The list's own columns |
| Hero's name and look | The sheet, `looks.hero_look`, `looks.campaign_style` |
| Names and looks of the companions who are with the hero (at most three) | `rules/party/members.active_members`, as their cards show them |
| Place name, day and part of the day | The hero's place, the campaign's clock |
| Scene: ground, light, sky, season | Section 2.4 |

**Who stands beside the hero.** `active_members` is who travels with them, not who belongs to the party: it leaves out
everybody told to wait somewhere, and a member held captive is given the same mark (`waiting_at`) when they are taken.
Fights, rest and witnessing read the same function. So a companion left at an inn isn't in the picture. A test holds it.

**Where cards are kept.** A new table `omnix_rpg_campaign_cards`: workspace, campaign, the campaign's revision, the
card's version, the card. The route reads the stored card when its revision and version are current. Otherwise it loads
that one campaign, computes the card and stores it, never over a newer one.

**The rule: whatever is on a card either raises the campaign's revision when it changes, or isn't on the card.**

- Only three places in the code write a campaign's row: a turn's commit, a save outside a turn, and archiving. Each
  raises the revision when the document changes. Hero, companions, place, clock and weather are all read from that
  document, so a stored card can't be behind it. A test changes each of them, by a turn and by an edit, and reads the
  card again.
- What can change without a revision stays off the card: the story text (below), and a world's scenery (section 2.4),
  which is looked up beside the card under its own version.
- A look or a place's ground is worked out by code, so a change to that code can change a card too. A test keeps the
  cards of fixed campaigns; when one differs, the card's version must go up.

What this gives, and what it doesn't touch:

- A turn doesn't get slower: nothing is computed on the turn path.
- A list doesn't read saved games, except once after each change. *All campaigns* asks for twelve cards at a time.
- Old campaigns need no backfill, and a change to what a card holds is a new card version.
- The table is a cache. It isn't exported, and goes with its campaign (`ON DELETE CASCADE`, row-level security as its
  neighbours have).
- This is not the summary trigger's work (migration 0157): weather and looks are computed in Python.

A campaign that can't be read this way (several on the live database are older than the engine) gets a plain card from
the list's columns: its title, its place, its art style's default scene. It is stored like any other card, so the
campaign isn't read again at every opening. It never hides the others.

A hero whose journey stopped on the road stands at a spot that isn't among the world's places (`wayside_spots`). The
card names it as play does ("the road between …", `world/map_drawn`), and its ground is `road`.

**The recap** has a route of its own, `GET /api/rpg/title/{campaign_id}/recap`, asked for the campaign in front only. It
is never stored: choosing another take doesn't change the revision, so a stored one could be stale.

- It is the last telling the play screen would show: the campaign's recent interactions with the take the player chose
  for each (`narration_timing.with_narrations`, over `chosen_response.py`). What an undo took back is passed over. Its
  tellings are still kept, so reading simply the newest would tell what no longer happened.
- Whole sentences from the end, as many as fit in 280 letters; one longer than that is cut at a word, with "…". Marks
  for style and voice, and everything that isn't shown in play, are taken out first.
- The web keeps each answer under its campaign's id and shows only the one of the campaign in front. An answer that
  comes late, for a card the player has left, changes nothing on the page.
- Before the first turn nothing was told yet: the words the opening scene is set with, which the play screen shows over
  an empty story, stand there. With neither, the recap's place isn't there. Nothing is made up for it.

**All campaigns** has its own route, `GET /api/rpg/title/campaigns`: active or deleted, never both, twelve at a time,
with a search the server does over all of them. Today's list sends active and archived in one list of at most 500, 100
unless asked, so a deleted campaign can fall off its end. Title and place are columns already; the hero's name becomes
one, kept by the same trigger (migration 0157's way, old rows filled in once).

### 2.3 Quick start

- `POST /api/rpg/quick-start` with a hero's id. The server finds the hero in the starter world's opening, installs the
  world if needed (`ensure_builtin_world`), and launches as `launch_preset` does: that function already turns an
  opening's `protagonist_options` into a hero. The shared part becomes one function.
- The heroes shown on the first visit are read from the bundle (`world_source`), so nothing is installed by looking.
- **One request makes one campaign, however often it is sent.** The button is off while it runs, and the web sends an id
  with it. The campaign's own id is made from that id and the workspace; `launch_published_scenario` already takes one
  from its caller. A repeat finds the campaign and gets the same answer. The server holds a lock for that id while it
  launches: a launch that fails archives what it has, and a second one at the same moment would archive the first one's
  campaign.
- **A launch cut off in the middle isn't an answer.** The campaign is saved before the transaction that binds it to its
  world, and the saved document already carries its `world_binding`. So the question is asked of the table: a campaign
  of a quick start (its id says so, by its first letters) that has no row in `omnix_rpg_campaign_world_bindings` was
  never opened. It needs no mark of its own.
- **Nobody sees such a campaign.** Every title route passes over it, active or archived. So one whose player never
  tried again doesn't stand in front with its large button, and what a failed launch leaves isn't in *Recently deleted*:
  the player deleted nothing. The old menu's list, `GET /api/rpg/sessions`, passes over it from the same step.
- **It is cleaned up.** The daily sweep of archived campaigns also takes a quick start's campaign without a binding that
  is older than a day, archived or not. No launch is still running at that age.
- **An imported one is bound.** An import keeps a campaign's id, and a package without its transfer part carries no
  binding, so a quick start's campaign would vanish. The import then binds it from the document's own `world_binding`,
  and refuses, saying so, when that world isn't installed.
- **A repeat takes the first attempt that is whole.** An id is made from the workspace, the request and the number of
  the attempt. Under the lock the server goes through the attempts in order: one with its binding is the answer; one
  without is archived, unless it is already, and the next number is tried; where there is none, it launches. That also
  answers a repeat after a failure whose answer was lost. After three attempts the server says the launch failed.
- When no answer came, *Try again* sends the same id. When the server says the launch failed, the page says why, and
  *Try again* sends a new one. A bound campaign the player has deleted since is no answer either: it says so.
- *Quick start* for somebody with campaigns is the same page as section 1.2.
- The campaign is a normal one, with the player's saved defaults for pace and danger.

### 2.4 The scene

**The rule: code chooses the scene from the saved campaign, and draws it from parts that exist.** The model has no part
in opening the game.

The card's four values come from closed lists:

| Value | Choices | Read from |
|---|---|---|
| `ground` | `room`, `street`, and the habitat terrains (`road`, `fields`, `forest`, `mountain`, `snow`, `coast`, `ruin`, `underground`, …) | The place's kind, its site and its land, by the list below |
| `light` | `dawn`, `day`, `dusk`, `night`, `lamplight` | `lamplight` in a closed place; else `rules/weather.here`, whose `dusk` before noon is `dawn` |
| `sky` | the conditions of `climates.py`, or `none` | The condition `rules/weather.here` gives as its reason for the sky (its own `sky` folds them into fewer words); `none` where the place is `sheltered` or has a climate of its own |
| `season` | the six seasons, or `none` | `rules/weather.here`; `none` in a closed place |

**Under a roof there is no weather, no hour and no season.** `place_snapshot` gives a tavern, a cellar and a cave the
weather of their region; only a place with a climate of its own has none there. So the scene asks `weather.sheltered`,
the rules' own answer to whether rain reaches a place, and not the kind of site:

- A **closed place** is a sheltered one, except a sheltered camp or grove, and any whose land is `underground`. It is in
  lamplight at any hour, with no season, and nothing falls.
- A **sheltered camp or grove** (a spot of an invented site) is under the open sky by its kind. It keeps the hour and
  the season, and nothing falls there either, because by the rules none does.
- **Any other place** has its hour, season and weather, whatever its kind: the Old Quarry is a mine to the atlas and
  open to the rain by the rules, so it rains there. A ruined building has no roof, and `sheltered` says so.

**The ground, by the first line that fits:**

| | The place | `ground` |
|---|---|---|
| 1 | A spot on the road between two places | `road` |
| 2 | Ruined, or a site of the kind ruin | `ruin` |
| 3 | Sheltered, and a cave, mine, crypt, cellar, sewer or lair; or sheltered, no building, and `underground` by its exposure or its land | `underground` |
| 4 | A building, or any other sheltered place but a camp or a grove | `room` |
| 5 | A town, or a place in a settlement open to the sky | `street` |
| 6 | Any other | `ecology.terrain_of` |
| 7 | One that has none | `street` in a world with the art style `cyber`, else `road` |

Lines 4 and 5 are what a city needs. Its venues are sites to the atlas, not buildings, and `terrain_of` gives nothing
for a place in a settlement. So the Undertone, indoors, is a `room`, and the Saint Voltage Market, outdoors, a `street`
where it can rain. A cave or a mine open to the sky falls through to its land (line 6); so does an open tower.

The scene is what it was when the player stopped. The clock on the wall changes nothing: the world has not moved.

**First, fixed scenes.** Three are drawn, those of the mockup: a roadside inn at dusk, a city street in the rain, an old
grove. A campaign gets the city when its art style is `cyber`, the grove when its ground is `forest` or `jungle`, and
the inn otherwise. Hour and weather aren't shown yet.

**Then, scenes that follow the campaign.**

- Each ground has its own drawing in the two art styles, as layers built from pieces (`village`, `cyber`).
- Light is a set of colours over the pieces, the same in every scene, with lit windows and lamps from dusk on.
- Sky and season are layers of their own: rain, snow, fog, cloud, dust; leaves, blossom, snow on roofs and branches.
- The hero and their companions stand in the near layer, drawn by `PersonFigure` from the looks on the card.
- A ground without a drawing falls back to its nearest: `jungle` to `forest`, `snow` to `mountain`, `water` to `coast`,
  and in the end `road`.
- The same place always looks the same: small differences (how many trees, which roofs) are seeded by the place's id.

The same scenes replace the one fixed picture behind the story in play (`SCENE_ART_SRC`), so what the player leaves on
the title screen is what they find inside. (Q-1090)

**Last, a world's own scenery.** When a world is made, the model picks its scenery once: for each ground, which
silhouettes, trees, roofs and landmark pieces from closed lists, how dense, and which of the palette's colours. It
writes no SVG and no shapes, as looks.md rules for people (Q-285). The choice is checked, stored with the world as the
interiors' designs are, and never asked for during play or when the game opens. A special place may have its own choice.
A piece the lists don't have is replaced by the plain one for that ground, one by one, so one bad name doesn't cost the
world the rest. The web does the same for a piece it has no drawing for. A world without a choice uses the plain pieces.

The limit, said plainly: two forests in one world look related. What differs is the hour, the weather, the season, the
people in it and the small seeded things.

### 2.5 Bringing a campaign back

`POST /api/rpg/sessions/{id}/restore`. *Undo* and *Recently deleted* both call it; there is no second way.

- **It can't only turn the status back.** Archiving raises the row's revision but not the one inside the document
  (`runtime_state.state_revision`), nor its hash. A turn is checked against the document's number, so a campaign brought
  back that way would refuse every turn as out of date. Restoring writes the whole document in one transaction: the
  `archived` mark `false`, the row's next revision inside it, a new hash, a snapshot, and its chronicle row.
- **The proof is a turn.** The test archives, restores, and plays one.
- Archiving sets `updated_at` to now. It will keep the old time in the row's `metadata`, and restoring puts it back, so
  the campaign returns to its place in the list, and the time away is counted from the last play. A campaign deleted
  before this was built has no such time: its last turn's is taken, and without a turn, the time it was made.
- **Archiving an archived campaign changes nothing.** Today it raises the revision and sets the time again, so a second
  tab's *Delete* would store the deletion as the last play, and start the days left anew.
- The days left are counted from when it was deleted (the archived row's `updated_at`, which the sweep reads), never
  from the last play, and by the retention policy's own number, not a 30 written in the web code.
- Restoring an active campaign changes nothing and answers with it. Once the sweep has deleted it, the answer is
  `session_not_found`, and the page says it is gone.

### 2.6 A painted picture, when the player asks

**The rule: the drawing is the picture; a painting is an extra that somebody asked for.** The page never waits for one,
never starts one and never calls the image service by itself. That is Q-287's rule (never during play), kept: this page
stands before play, and one press paints one picture.

**What is painted.** The place, with nobody in it: sky, far and middle as one picture. It lies where those three layers
lay and moves as one. The hero, their companions, the near layer and the weather stay drawn, in front of it. So the page
keeps its depth, a companion who leaves is gone from the picture at once, and the hero's face doesn't change with each
painting. Buildings on a map stay drawn (Q-303); this is a view, not a map, and nothing on it is clicked. (Q-1094)

**What it is painted from.** As a map's backdrop is (Q-302): the browser draws the scene once more as a plain SVG,
without figures, near layer or weather, turns it into a picture, uploads it to `/api/image-generation/references`, and
the image model follows it.

- So a scene's drawing has to stand by itself as SVG markup: no outside picture and no style sheet. That binds step 5.
- The size is 1,344 × 768: under the model's limit of 1,048,576 points, and both sides multiples of 64, which the image
  job insists on. The model sees the guide at 512 points on its longer side, so it keeps the layout, not the detail.
- The prompt is written on the server from the closed values alone: ground, light, season, art style. It has no name and
  no world text: those would be untrusted, and image models paint words as lettering. It asks for no people, no text.

**When it is shown.** A painting belongs to a **key**: the place's id, ground, light, season and art style. (Q-1095)

- The weather isn't in the key. It is drawn over the painting as over the drawing, so rain doesn't cost a new one.
- In a closed place the key has neither hour nor season (section 2.4), so one painting of an inn's room serves always.
- When the story has moved on and the key is another, the drawing is back, and *Paint this scene* is offered again. The
  older painting is kept, and returns with its place, light and season.
- A changed drawing (a new release, step 7's scenery) doesn't take a painting away. *Paint again* makes a new one, and
  the old one stays until it is ready, or for good if it fails.
- *Remove picture* brings the drawing back. It deletes the target's row, not only its approval: a rejected picture would
  come back with the next *Paint*, while that is painting and for good if it fails. A job that waits is cancelled; one
  that is painting finishes, and its picture has no scene to go to. The file stays in Omnix's library, as others do.

**Where it is kept.** As a campaign target beside the others (`omnix_rpg_world_image_targets`, `campaign_id`), of the
new type `scene`, with `campaign:{id}:scene:{key}` as its id. No migration.

- It isn't in the campaign, raises no revision, and so isn't on the card (section 2.2). `GET /api/rpg/title` looks up the
  ready pictures beside the cards, in one query, with its answer's keys worked out from the cards.
- It goes with its campaign, and isn't exported, as the other campaign pictures.
- **Two readers must leave the type `scene` out.** The World Forge's "Met in your campaigns" (`campaign_images._listed`,
  which its *Paint* button chooses from, all or by name) would paint a scene without its guide. `session_images`, in a
  painted world, would send scenes to play among the portraits.
- A finished job reaches its target only when somebody reads (`sync_world_image_jobs`). The page's own question while
  painting does that, and so does the title route when a scene of the campaigns it shows is still queued or painting.
  Both ask for those scenes' jobs alone: today's function reads the job of every picture the world ever had.
- What is shown is the target's picture while it isn't rejected, whatever its job's state is. `session_images` asks for
  `ready`, and so would hide the old picture during *Paint again*.

**The routes.** `GET`, `POST` and `DELETE /api/rpg/title/{campaign_id}/picture`. `POST` takes the guide's asset and the
key the browser drew. The server works the key out again from the campaign and refuses another one (`scene_changed`), so
a painting never lands under a scene it doesn't show; the page then loads the card anew. A second press while one is
queued or painting gets the same job, from another tab too: the target's row is locked, and its last job looked at,
before one is made. `generate_world_images` does neither, so scenes have a function of their own.

**Who has the button.** Every campaign that has a world, in a drawn world too: the press is the choice. The world's own
setting (Q-284) still decides about people, things and maps. (Q-1096) It isn't there where nothing can be painted: on a
cloud server, which lends no image model, for a campaign without a world, and for one whose world is archived, whose
targets can't be written. There a painting made earlier is still shown, without *Paint again* or *Remove*. The title
answer says so with one value, `can_paint`, without asking the image service.

**Which model paints.** FLUX.2 klein, always, whichever image model is Omnix's active one. (Q-1099) It is the only one of
the three that can follow a drawing; Krea 2 Turbo and Z-Image Turbo refuse a job that comes with one. The panel's
question and the job both name it, so what is asked about is what is loaded.

**Before it paints, the page says what it takes.** *Picture* opens a small panel, and only then asks for the image
model's state (`GET /api/image-generation/model/status`):

| State | What the panel says |
|---|---|
| Image generation is off for this start | That it is off, and how to start Omnix with it |
| The image service doesn't answer | That it isn't running, and *Look again* |
| The model isn't downloaded | That, with a way to the Image Generation page, where it is downloaded |
| It is being downloaded, or loaded by something else | That, with how far it is where the service says so |
| Downloaded, not loaded | "This loads the image model, which needs about 14 GB of free video memory." **Load and paint** |
| Another image model is loaded | The same, and that the other one is freed for it |
| Loaded | **Paint this scene** |
| Queued, loading, painting | Where it stands |
| Failed | One of the reasons below, and *Try again* |

- **The job loads the model, and frees what it loaded.** (Q-1098) Today an image job with no model loaded fails
  (`image_model_not_loaded`), three times over, and a model loaded for it beforehand would stay in video memory if no job
  followed: the player enters and the waiting job is cancelled, the server answers `scene_changed`, the upload fails, the
  tab is closed. So a scene's job carries a mark, `load_if_needed`, a field of the image job's input that is handed on to
  the service. There `/generate` refuses today when no model is loaded, before it does anything else; with the mark it
  loads instead, through one function shared with *Load*: the same look at whether the files are complete, the same
  "loading" state for whoever asks, the same memory checks. Then it paints, and frees the model whatever came of it, on
  a failure too. A job cancelled while it waits has loaded nothing.
- **Pressing *Load* meanwhile keeps it.** Somebody who loads the same model on the Image Generation page while the
  scene is painted has asked for it to stay: that *Load* takes the job's claim on it away, and it isn't freed.
- **A model that was loaded before stays.** The job says `unload_after_generation: false` in so many words. Left out, the
  player's image settings fill it in, and those say `true` from the start.
- Every other image job stays as it is: without the mark, no model is loaded for it.
- **A refusal isn't tried again.** Not enough memory, a missing file or a picture the model refuses won't be better a
  second later. Attempts are counted for a kind of job, not for one job, so a job with the mark raises the error that
  ends it at once (`PermanentJobError`). *Try again* is the player's.
- **The reasons that reach the page are a short list:** not enough memory (how much is free, how much is needed, what
  could be closed), the model isn't downloaded, the service isn't running, and "The picture couldn't be painted" for the
  rest. Today the service answers every failure with `model_service_error`; the first of these gets its own words
  through, as a refused *Load* does, in the plain answer and in the stream of progress, whose `error` event says
  `model_service_error` too.
- **A cancelled job isn't a failed one.** The pictures' reader turns `canceled` into `failed`; for a scene, the panel is
  back at *Paint this scene*, or shows the older picture, and names no reason.
- "Nothing was loaded" is true of the model that was asked for. Another image model is freed before the check, as it is
  today, and the refusal then says that too.
- **The check that protects the computer has a gap.** Free system memory is checked only where
  `OMNIX_MODEL_LOAD_COMMIT_MB` is set, and only the desktop app sets it. Started from source, a load can use up Windows'
  memory and freeze the computer. Step 6 closes the gap first: without that setting the check takes the numbers from the
  same catalogue (`app/models/catalog.json`), for every way of loading an image model.
- What stays unchecked, for the other two models: free video memory (they keep most of themselves in system memory, and
  the check passes them over), and for Krea 2 Turbo system memory too, because nobody has measured it and the catalogue
  has no number. Its load writes a warning to the log. Scenes never load either.
- Entering the world while a picture waits: the page cancels a job that hasn't begun, and one being painted finishes and
  frees what it loaded. Nothing on the play screen can start one.

**In play** the painting shows behind the story wherever the drawn scene of the same key would (step 5, Q-1090). Play
finds it by the same lookup and only shows it. (Q-1097)

The limits, said plainly: a painting is one flat picture, a little soft on a very large window, and the drawn hero in
front of it is in another hand. The light is the hour it was painted for, and doesn't move within it. Whether that looks
good is for the owner to judge on real paintings before the step is done.

## 3. State it changes

**None in a campaign.** No change type, no new document version, no mechanic, no prompt.

In the database: a forward migration for `omnix_rpg_campaign_cards` (step 1) and one for the hero's name as a summary
column (step 3). Step 7 (a world's scenery) needs another only if the interiors' design table can't hold it. Painted
scenes (step 6) are rows of a new type in a table that exists. Restoring raises a campaign's revision, as archiving does;
it is no turn.

## 4. What the narrator is told

Nothing new. The narrator isn't called by the opening screen, and never hears of a painting.

## 5. The web side

A folder of its own, `web/src/features/rpg/opening/`:

| File | What |
|---|---|
| `RpgOpening.tsx` | Which page is shown, the world library among them; mounts the workspace on entering |
| `RpgTitlePage.tsx`, `RpgFirstVisit.tsx`, `RpgAllCampaigns.tsx`, `RpgNewCampaign.tsx` | The four pages |
| `CampaignCard.tsx`, `HeroCard.tsx`, `RaisedButton.tsx` | The parts they share |
| `ScenePicture.tsx` | The *Picture* panel (step 6): the image model's state, *Paint*, *Paint again*, *Remove* |
| `openingMemory.ts` | What a tab remembers, and the table of section 2.1 as one pure function |

The scenes don't belong to the opening, since play shows them too from step 5. They get a folder beside `mapArt/`,
`web/src/features/rpg/sceneArt/`: the layers, one file for each drawing, the function from a card's scene to a drawing,
and `useDepth.ts` (mouse and drift, as two CSS variables; it stops when the page is hidden or motion is reduced). It
imports nothing from `opening/`. In step 6 it learns to show a painting in place of its three back layers, and to draw
those as a guide. The part of `mapArt/mapGuide.tsx` that turns SVG markup into a PNG becomes a function both use.

- `RpgCampaignMenu.tsx` goes when its last use has moved: save points stay in the play header, as their own dialog.
- The preview campaign goes: `rpgUiPreview.ts` and every `source === 'preview'` check. The workspace now always has a
  campaign. First its `NOT_TRACKED` moves to `rpgUiRecords.ts`, and what the tests use of it to a file of fixtures. `rpgUiState.ts` (945 lines) gets shorter.
- `hero-alyndra.svg` and the Glimmerdeep pictures go when nothing reads them; the demo's map may still do so.
- The generated API types are rebuilt.
- Only `transform` and `opacity` are animated. The scene's code and drawings are loaded with the RPG, not with Omnix.

## 6. World Forge, the editor and bundles

- **The Market Road** gets three ready-made heroes in its recommended opening's `protagonist_options`. A changed bundle
  is a changed world id (`installed_world_id` hashes it), so a workspace that has the old one gets a second. Existing
  campaigns keep theirs. *New campaign* shows only the newest. The published-world golden changes by that id; the
  commit says so.
- **Aurelia and Vesper-9** get a cover each, drawn in code, and three heroes in their recommended opening. Aurelia has
  one picture of 400 × 225 points, too small for a cover; Vesper-9 has none.
- **The editor** already edits `protagonist_options` as JSON. That is enough for this plan.
- No world's names in the engine or the web code (AL021): heroes, covers and scenery come from the bundle.
- **World Forge** picks a world's scenery in step 7, next to its interiors. "Met in your campaigns" doesn't list painted
  scenes: they are made and removed on the title screen.

## 7. Build steps

Each step is useful alone and can go to `main` by itself.

1. **The title screen.** `RpgOpening`, the three fixed scenes, the title route and the card table, the recap, entering
   without a reload, *Title screen* in the header, the world library on a page of its own, the play panels bound to the
   entered campaign, the preview campaign removed. A player with no campaign gets today's
   wizard behind the new look until step 2.
2. **Quick start.** The three heroes in The Market Road, the first visit, `quick-start`.
3. **All campaigns.** The page, renaming in place, `restore`, undo, *Recently deleted*. The old menu goes.
4. **New campaign.** The three questions, covers for Aurelia and Vesper-9, their heroes, *More choices*.
5. **Scenes that follow the campaign.** Ground, light, sky, season and figures, in both art styles; the same scenes
   behind the story.
6. **A painted picture, when asked.** The memory check for a start from source, a job that loads its model and frees it,
   the `scene` target, the *Picture* panel, the painting in place of the back layers, on the title screen and in play.
7. **A world's own scenery.** Closed lists of pieces, the model's one choice for each world, special places.

**A step isn't done until** its edge cases hold. None is left for later:

| Step | Must hold |
|---|---|
| 1 | *Title screen*, then a reload: still the title screen. A reload in a fight: the same fight. A remembered campaign that is deleted or another workspace's: the title screen. The title route or a load fails: *Try again*, nothing entered, the button usable. Another card chosen: everything changes together, a late recap ignored. A new take shows; an undone turn doesn't. Only deleted campaigns: said so, with today's wizard, and *Bring back* from step 3. Two tabs, two campaigns: a card chosen in one leaves the other's settings with its own. A campaign that isn't among the first 100 resumes like any other. World Forge opens with no campaign at all, and a reload in its editor stays there |
| 2 | The same quick start sent twice, one after the other and at the same moment: one campaign, one answer. A launch cut off before the binding: the broken campaign isn't seen, repeated or not, and the repeat gives a whole one. A failure whose answer was lost: the repeat gives a whole campaign too. The sweep takes an unbound one after a day and never a bound one. A quick start's campaign imported without its transfer part is seen, or refused with the reason. Each hero can do on the first day what their sentence says: Wren tracks and shoots, Corin fights, Isolde casts |
| 3 | Campaign 43 of 50 is found by title, hero and place. A deleted one is never in the main list. Archive, restore and play a turn. Deleted in two tabs: the same days left, and the same last play when it is back. *Undo* and *Bring back* are one call. One day before the end can be brought back; after the sweep, a plain answer |
| 4 | Aurelia's and Vesper-9's heroes pass step 2's test |
| 5 | No rain or snow in a tavern, a cellar, a closed mine or the Undertone while it falls outside. Rain in the Old Quarry, in the Saint Voltage Market and on a ruined building, each with its hour. The Undertone is a room and the market a street. A hero stopped on the road has a scene and a place name. A companion told to wait, or held, isn't in the picture. None, one and three companions stand well |
| 6 | Opening the RPG asks the image service nothing and starts no job, with a painting and without. A refused load says why, once, and leaves nothing loaded. Entered while it waits: no model was loaded, and the panel offers *Paint* again, not a failure. A model the job loaded is freed after success and after failure; one loaded before stays, and so does one somebody pressed *Load* for meanwhile. A failure makes one attempt. With Krea 2 Turbo as the active model, FLUX.2 klein paints. *Paint* from two tabs: one job. *Remove*, then *Paint*: the removed picture isn't seen. A late painting of a scene the player has left shows only under its own key. A failed *Paint again* keeps the old picture. The World Forge's *Paint* never takes a scene, by name either, and play's pictures hold none. No button on a cloud server |
| 7 | An unknown piece becomes the plain one. Opening the game never asks for a choice. New scenery shows without a turn |

**Tests**, besides those:

- *Python:* a card from a campaign in each bundled world; a card holds no secret, unmet person or undiscovered place; an
  unreadable campaign gives a plain card; every value on a card, changed by a turn and by an edit, shows on the next
  one; a card of a campaign from an older document version leaves its revision as it was; no telling, no recap; the
  title routes make no turn and no model call. For step 5: a place of every site kind, sheltered and open, and every
  place of the bundled worlds, has a ground from the list. For step 6: the key from the card, the same for rain and sun and another
  for dusk outdoors, and one for every hour in a closed place; `scene_changed`; the prompt holds no world text; the picture goes with the campaign; removing it; a source
  start refuses a load with too little free memory.
- *Web:* the workspace isn't mounted before entering, and no resume request is sent (the first test to write); section
  2.1's table, line by line; an absence of ten minutes resumes once, after entering; every ground, light and sky has a
  drawing or a fallback; every drawing makes a guide by itself; the *Picture* panel in each of its states.
- *Browser:* returning, first visit, all campaigns and new campaign at 360 and 1,440 px; keyboard only; axe with no
  serious finding; reduced motion. The existing browser tests that open the RPG straight into play get a helper that
  enters first.

**Gates:** the RPG Python suites, the playthrough suite and the golden for steps 2 and 4 (bundles change); the browser
tests for every step. No gate of the language model until step 7. Step 6 ends with a look at real paintings, six scenes
in both art styles, made with the owner's leave because the image model takes the graphics card. **To be measured:**
opening to a usable title screen under one second with 50 campaigns and stored cards; the first opening, when no card is
stored; 60 frames a second on the owner's computer; time from *Begin* to the first story line, which nobody has
measured; time and memory of *Load and paint*, and of a painting alone.

With each step: `docs/rpg/current-state.md`, the roadmap's log, and the system map (`campaign_launch`, `world_tick`, and
a node for the opening).

## 8. Scenarios

1. **Back after a week.** The player opens the RPG, reads the recap, and closes it. The campaign has the same revision
   as before. Next day they enter: one resume turn, and "While you were away" counts from the last play.
2. **A new player.** First opening, one hero, *Begin*. They are in the Rusty Flagon after two clicks and no typing.
3. **The wrong delete.** The campaign is deleted, the ten seconds pass, and the player finds it under *Recently
   deleted*. It returns to its old place with everything in it.
4. **A reload in a fight.** The page is reloaded in the middle of a fight. The player is back in the fight, not on the
   title screen. Then they choose *Title screen* and reload: now they stay there.
5. **An old campaign.** A campaign from before the engine is in the list. It has a plain card, and the others are as
   they should be.
6. **Snow at the pass** (step 5). The player stopped at night, in snow, with one companion. The title screen shows the
   pass, the night, the snow and the two of them. Had the companion been told to wait in the village, the hero would
   stand there alone.
7. **Everything deleted.** The player deletes their only campaign and comes back the next day. They aren't asked who
   they are as if they were new: the campaign is there, with 29 days left. They bring it back and play on.
8. **A painting of the inn** (step 6). The player stops at the Rusty Flagon in the evening and presses *Paint this
   scene*. The drawing stays while it is painted, then gives way; the hero still stands in front. It rains outside, and
   nothing falls in the room. The next day they stop in the forest: the drawing is back. A week later they stop at the
   inn again, at noon, and the painting returns. On the road outside they would have had one for the evening, with
   tonight's rain drawn over it, and another for noon.
9. **No memory for it** (step 6). A language model fills the graphics card. *Load and paint* says how much is free and
   how much is needed. FLUX.2 klein wasn't loaded, the drawing is as before, and *Enter the world* works.

## 9. Questions for the owner

**Decided.** The owner took all of them as recommended on 2026-12-24, those on the painted picture (Q-1094 to Q-1099) in
advance: "go with recommended for all decisions". The outside review had agreed with the first nine, with a wish on two: that the heroes can do what they are said to (Q-1085, now a test of step 2), and that *Title screen* wins over
the ten minutes (Q-1086, now in section 2.1).

| Question | Decision |
|---|---|
| **Q-1085** Who are the three ready-made heroes of The Market Road? | The mockup's: Wren Ashby, a hunter (reads tracks, shoots straight); Corin Hale, a caravan guard (strong, owed three weeks' pay); Isolde Marrow, a hedge mage (frost and fire from an old schoolbook). They show three ways to play: skill, strength, magic |
| **Q-1086** When is the title screen shown? | On opening the RPG, but not on a reload or a return from another part of Omnix within ten minutes of play. Shown every time, it would get in the way of someone who switches a lot. Whoever chose *Title screen* stays there |
| **Q-1087** How long can a deleted campaign be brought back? | The 30 days it is kept anyway, in *Recently deleted*, besides the ten-second *Undo* |
| **Q-1088** Where does the level 14 demo go? | Into *New campaign*, as The Market Road's last opening, "Start in the middle". It isn't for a first visit: it starts with a full pack and three companions |
| **Q-1089** May the title screen show the last story text as it is, or should a model write a recap? | As it is. It is instant and free, and it is what the player read last. A written recap would mean a model call when the game opens |
| **Q-1090** Do the scenes also replace the picture behind the story in play? | Yes, in step 5. Today it shows Glimmerdeep Pass wherever the hero is |
| **Q-1091** Whose heroes for Aurelia and Vesper-9? | I draft three for each in step 4, and you read them before they go in, as with the opening quests |
| **Q-1092** Does the title screen carry a name of its own, such as the other game's "Open Game Master"? | No. The campaign's title is the largest thing on it; "Omnix RPG" stands small in the corner. On the first visit the world's name takes that place |
| **Q-1093** Is World Forge's painted art allowed as a cover or scene? | As a cover, when a world has a painted picture and its author chose it. Not as the scene, since a fixed picture can't follow the hour or the weather. The owner then asked for a painted scene as an option: section 2.6 paints it for its hour and leaves the weather drawn |
| **Q-1094** What does the image model paint: the place alone, or the hero and companions too? | The place alone. The hero, companions and weather stay drawn in front. The depth stays, the hero looks the same in every picture, and who is there is always right. Painted together it would be one hand, but flat, with another face each time |
| **Q-1095** What is shown when the story has moved on since the painting? | The drawing, until you ask for another. Each painting belongs to its place, hour and season, is kept, and returns with them. One picture for a whole campaign would soon show the wrong place |
| **Q-1096** Which campaigns can have one? | Every campaign that has a world, also where World Forge says "drawn". Pressing the button is the choice |
| **Q-1097** Is the painting also shown behind the story in play? | Yes, wherever the drawing of the same scene would be. It is never painted from there |
| **Q-1098** May the title screen load the image model? | Yes, with *Load and paint*, after saying what it needs. It frees the model again afterwards. Otherwise you would have to load it on the Image Generation page first, each time |
| **Q-1099** Which image model paints a scene? | FLUX.2 klein, always. The other two can't follow a drawing, and a painting that ignores it wouldn't fit the hero and the ground in front of it |

## 10. Out of scope

- Sound effects on the title screen. (Its music came later: [music.md](music.md).)
- Pictures painted by themselves: when the RPG opens, after a turn or on leaving a campaign (Q-287).
- Painted heroes and companions on the title screen, and a painting that moves or changes its light.
- A choice of image model (Q-1099) or a prompt of the player's own on the title screen.
- A model-written recap (Q-1089).
- Several heroes in one campaign, shared campaigns, cloud saves.
- The play screen itself, except the picture behind the story and the header's *Title screen*.
- Omnix's own start page.

## 11. Relation to other notes

- [looks.md](looks.md): portraits, art styles, and the rule that a model chooses parts and draws nothing (Q-285). Its
  painted mode (Q-284, Q-287 to Q-291) is what section 2.6 adds to: there a campaign's pictures are painted in the World
  Forge, and the scene is the one that is painted on the title screen.
- [maps.md](maps.md): place kinds, and designs made once and kept outside the campaign (Q-16). Its painted backdrops
  (Q-302) are the pattern for painting from a drawing.
- [weather-and-seasons.md](weather-and-seasons.md): the weather the scene shows is the one the rules read.
- [play-screen-look.md](play-screen-look.md): the table themes. The title screen uses the campaign's art style, not the
  player's theme, so a card looks the same whatever the theme is.
- [living-world.md](living-world.md): the resume turn is unchanged; it only waits until the player enters.

## 12. What was measured

**The title's answer on the built server, 2026-12-25,** with 50 campaigns of the starter town just begun, in the test
database: 0.157 s the first time and about 0.008 s after; 0.036 s when every card is worked out again. The first page of
*All campaigns* with no card stored: 0.073 s. So the goal of one second is met on the server. Not measured: campaigns
played for long, the browser's own time to a usable screen, and the rest of section 7's list.

**The mockup,** before anything was built, in a local browser: no sideways scrolling at 1,440 × 900 and 390 × 844, no page
errors, about 61 frames a second with four layers moving. It is not the game's code, and says nothing about loading.
