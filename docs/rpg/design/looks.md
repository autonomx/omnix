# How things look: people, creatures and items

Owner decisions Q-283 to Q-293 (2026-12-11). Samples the owner approved: an SVG sheet of items, creatures and people,
and a sheet of creatures built only from parts (both private claude.ai pages, 2026-12-10).

## What the player experiences

Every person, creature and item the hero meets has a picture: a portrait in the bestiary, the people here and the
party; an icon in the inventory. The pictures are drawn in the world's art style (village, cyber), the same hand as the
maps. They appear at once, with no wait, and the same person always looks the same.

A world can be **painted** instead (Q-284). Its own people and creatures then show the images the World Forge made for
them. Things met in play show their drawn picture until the owner paints them in the World Forge, where a section
"Met in your campaigns" lists them with a count and a button (Q-288). Painting never runs during play (Q-287), but for
the player's own hero, at the player's own press (Q-1127, below).

## The look (Q-283, Q-285, Q-293)

One record says how a thing looks: its **look**. Both pictures come from it: the web's parts kit draws it, and the
World Forge turns it into an image prompt. A look holds only choices from closed lists (`world/looks/vocabulary.py`),
never drawing data: a model may choose a look's parts, never write SVG or shapes (Q-285).

- **A person's look:** skin, hair style and colour, beard, build, age band, an outfit family read from their role,
  its colour and trim, headwear and one accessory.
- **A creature's look:** a body plan (four-legged, bird, fish, insect, serpent, upright, blob, plant, hover), its
  build, a covering (fur, scales, feathers, chitin, skin, stone, metal, glass, bark, slime, mist, flame), a pattern,
  named colours (base, accent, eye; the style shades the base) and parts (head, legs, tail, wings, horns, extras).
- **An item's look:** its gear kind (`rules/interactions/gear.py`), a material and a colour; rare items glow.

A look is **derived on read** from what the campaign already stores (a person's name, role and line; a creature's
name, kind, archetype, group and traits; an item's kind and words), seeded by the thing's id, in the world's art
style. Nothing is written to the campaign document, so it has no new version (Q-293). A look a model chose (below)
and a look a world's author wrote take the derived one's place.

Colours are named (`moss`, `ash`, `rust`, `bone`, `neon cyan`...), and the art style turns a name into paint, so a
look reads the same in every style and a model never picks a raw colour.

**The hero's portrait** (owner, 2026-12-19). The hero has a look too, read from their sheet (`hero_look`): dressed by
their class, or by what they are good at where the class's name says nothing of clothes ("Wayfarer"). Their pronouns
decide only whether a beard is possible, and of their backstory only words that can be nothing but looks are read
("bald", "scarred", "red-haired"), so "the old mill" never ages them. Their name is the seed: a level or a new class
never changes their face. The player view carries it on the sheet and in the fight, and the hero card shows it large.
In a painted world the hero is one of the campaign's targets (`person:player`), painted when the owner asks, as
everything met is. The player can have another picture of them at any time:

## A picture of the player's own (Q-1127)

The portrait on the hero's card is a button; "Change picture" appears on it when it is pointed at. It opens a dialog with four ways, each at the player's
own press:

- **Another drawing.** Another face, hair and colours (`hero_look`'s `drawing`), never the one shown now. Class, trade
  and what the backstory says of their looks stay. "The first drawing" brings back the one they came with.
- **A painting** of the hero as they are drawn now, by FLUX.2 klein. What it takes is said before (about 14 GB of video
  memory); the job loads the model if there is room and frees it afterwards. The game goes on meanwhile, and the
  finished painting is shown. A cloud server and an archived world offer none.
- **Their own picture**, uploaded (JPEG, PNG or WebP, at most 12 MB).
- **What there was:** the drawing, their last picture, or in a painted world the world's painting.

The choice is kept beside the campaign, as one image target of its world (`target_type` `hero`; no migration), never in
the document: it is no turn, and neither the story nor a rule reads it. World Forge doesn't list it. Another drawing or
an upload gives up a painting on its way. A campaign with no world has nowhere to keep a choice, and offers none. The
chosen face is drawn wherever the hero is drawn, on the title's cards too; the title's cards don't show a painted or
uploaded picture. Code: `session/hero_picture.py`, web `RpgHeroPortrait.tsx` and `RpgHeroPictureDialog.tsx`.

## Each style's vocabulary (Q-292)

A world's art style (`atlas.art_style`) chooses both how a look is drawn (outline, light, materials, glow) and which
parts may be chosen. Village and cyber are the first two. Cyber adds coverings (chrome, carbon, synth skin), parts
(rotors, sensor heads, cables, treads), patterns (hazard stripes, circuits, lights) and outfits (fixer, netrunner,
corporate, street doctor, enforcer). A new style is a drawing style plus its vocabulary; nothing names a world (AL021).

## Creatures a model designs (Q-286, changes Q-201)

Q-201's lazy job stays: the first time the bestiary shows a creature the game master designed, its look is claimed and
designed off the request, with the same model route (Sonnet 5.5 on the World Forge route), repository
(`omnix_rpg_creature_portraits`) and claim rules. The model now answers a **creature look** from the closed lists
instead of shapes; code checks every choice (`checked_creature_look`) and fills what is missing from the derived
look. Until it is ready, or with no model, the creature shows its derived look. Shapes portraits stored before this
change are read as no design (the derived look shows). A world's own creatures keep the derived look, or their
author's.

## The web's parts kit (Q-285)

`web/src/features/rpg/figures/` draws a look in the world's style:

- **People:** one generator, a bust in a round frame for portraits and a small top-down token.
- **Creatures:** one function per body plan, sharing tapered limbs, shaded masses, coverings, patterns and extras, in
  a card with the habitat's light.
- **Items:** one icon per gear kind, painted in the item's material.

Every drawing is deterministic (a redraw's markup is the same) and uses gradients, never filters, as the maps do.

## Painted mode (Q-284, Q-287 to Q-291)

- **The choice:** a world is drawn (the default) or painted, chosen in the World Forge (Q-284).
- **World generation** paints the world's own people and creatures as it does today.
- **Things met in play** become the World Forge's **campaign targets** (Q-288): image targets scoped to one
  campaign, built from that campaign's looks, only for what the hero has met (Q-289). Items are one target per kind
  and material (Q-290). A target's fingerprint is its look's, so a changed look marks its image out of date.
- **Painting** runs only when the owner presses the button; never during a turn or a live call (Q-287). The one painting
  asked for in play is the hero's own (Q-1127).
- **In play,** a session's images route serves the ready images by thing; the web shows an image where one is ready
  and the world is painted, and the drawing otherwise.
- Promoting a campaign's target to the world is left for later (Q-291).
- **Maps** in a painted world take painted surfaces and backdrops under their drawing (maps.md, "Painted maps";
  Q-300 to Q-303), from the same images route.

## Phases

1. **Looks:** `world/looks` (vocabulary, derivation for people, creatures and items); the player view carries each
   look where the thing is shown (bestiary, people here, party, inventory, combatants).
2. **The parts kit:** people, creature body plans and item icons in village and cyber; shown in the bestiary, people
   here, party and inventory.
3. **Designed looks:** Q-201's job answers a creature look (prompt v2); stored shapes portraits are ignored.
4. **Painted mode:** the world's choice, campaign targets (a migration scoping targets to a campaign), the World
   Forge section, and the play screen's images route.

## As built (2026-12-11, branch rpg-appearance)

- **Phase 1, built.** `world/looks/` derives every look; `campaign_style` reads the campaign's genre through the
  atlas's `art_style_of_genre`. The player view carries a look on each bestiary row, each person here (`talk_to`),
  each pack item, each party card and each fighter (a creature's keyed by its definition, as in the bestiary; a
  member's by their id, as here; the hero's from their sheet). The stored party card is left as it is.
- **Phase 2, built.** `web/src/features/rpg/figures/` draws the three: `CreatureFigure` (nine plans, a habitat card
  by terrain), `PersonFigure` (a bust; every outfit and headwear of both styles), `PersonBadge` (the bust in a round
  badge) and `ItemIcon` (every gear kind; a curio is the plain gem). Shown in the bestiary (the designed look once
  ready, the derived look before, marked while a design is chosen), beside each person here, on the party rail and
  the world panel's party, on the fight's cards (a creature's card above its name, a person's badge beside theirs)
  and in each pack slot. The top-down token is left.
- **Phase 3, built and checked.** `genesis/worlds/creature_portrait_authoring.py` answers a look (prompt
  `rpg.worlds_creature_portrait.system` v2, stored as `{"version": 2, "look": ...}`); the bestiary portraits route
  serves `look`. Real-model check 2026-12-11 (Sonnet 5.5 on the Claude CLI route): five creatures, village and cyber,
  2.8 to 3.4 s each, every choice from the lists (nothing dropped), each drawing true to its words
  (`docs/measurements/rpg-creature-look-prompt-v2-2026-12-11.json`).
- **Phase 4, built.** The world's choice is `pictures` in its metadata (`PUT /api/rpg/worlds/{id}/pictures`,
  default drawn). Migration 0226 scopes an image target to a campaign (`campaign_id`, which goes with the campaign);
  the world's own list, its Images status and what publication binds read only the world's own.
  `genesis/worlds/campaign_images.py` makes a campaign's targets from what its hero met (a creature the bestiary
  met, a person who remembers the hero or is in the party, an item kind and material carried), less the people and
  creatures the world paints itself, each prompted from its look (`rpg.worlds_campaign_images.*` v1) and
  fingerprinted by it. The World Forge's Images page starts with what every picture needs: the image model (chosen,
  loaded and freed there; nothing is sent to be painted until it is loaded, and it stays loaded through a batch) and
  "Pictures in play" (the choice). Below are three tabs: the world's own images, "Met in campaigns" and "Painted maps"
  (maps.md). Each has the same bar, which stays in reach as the pictures scroll: how many are ready, being made, to make
  and failed, why the failed ones failed, and the button that generates what is missing. Every picture has its own
  button too, and says its own failure. Play asks
  `GET /api/rpg/sessions/{id}/images`: in a painted world, the ready images by thing (the world's own portraits for
  its people and creatures, the campaign's for the rest); every figure shows its picture where one is ready and its
  drawing otherwise. A world reads its 20 most recent active campaigns.
- **Checks.** `src/tests/unit/rpg/test_looks.py` holds the vocabulary to the web: every gear kind, outfit, headwear
  and plan the engine may choose must have its own drawing (`test_the_web_kit_draws_every_word_the_engine_may_choose`),
  and a member and a creature look the same on every surface. `test_campaign_images.py` (unit) and
  `src/tests/rpg/session/test_rpg_campaign_images.py` (PostgreSQL) hold what is met, the world's own kept apart, a
  changed look made out of date, painting only on asking, and a deleted campaign taking its targets.
  `figures.test.tsx` holds the drawings deterministic; `pictures.test.tsx` and `RpgWorldCampaignPictures.test.tsx`
  the web's side of painted mode.

## Owner decisions

| # | Question | Answer |
|---|---|---|
| Q-283 | One record per thing's look? | Yes: drawn by the parts kit and painted from the same record. |
| Q-284 | Drawn or painted, and where chosen? | Both; drawn is the default; chosen per world in the World Forge. |
| Q-285 | What "generating an SVG" means? | A look from closed lists, drawn by a parts kit; models never write SVG or shapes. |
| Q-286 | Q-201's portraits? | The job stays; the model picks a creature look's parts instead of drawing shapes. |
| Q-287 | Image generation during play? | Never; things met in play are drawn until painted in the World Forge. |
| Q-1127 | May the player have another picture of their hero, in play? (changes Q-287 for the hero) | Yes, at their own press: another drawing, a painting, or a picture they upload. |
| Q-288 | Where things met in play live? | Campaign targets in the World Forge, images per campaign. |
| Q-289 | Which things get targets? | Only what the hero has met. |
| Q-290 | Item images? | One per kind and material, not one per item. |
| Q-291 | Promoting a campaign target to the world? | Later. |
| Q-292 | Other genres? | A style is a drawing style plus its vocabulary; village and cyber first. |
| Q-293 | A new document version? | No: looks are derived on read; designs and images are stored outside the document. |
