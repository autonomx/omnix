# Maps: a world you can open from the whole world down to the room you stand in

Status: **plan, 2026-12-05.** The owner asked for four map levels (world, region, town, interior) drawn in code, and
a way for an existing world to have its maps generated from its lore. The owner settled browsing against travel
on 2026-12-05 (below). Everything else here is a proposal, built in the phases at the end.

## What the player experiences

- The map opens at the deepest level that holds where the hero is: the room, else the town, else the region.
- A breadcrumb (World › Region › Town › Room) goes up a level, and two buttons beside it zoom out a level and back
  in toward where the hero is (owner, 2026-12-05: buttons, not the mouse wheel, which only zooms the picture). Clicking a place goes down one: a region on the
  world map, a town or site on a region map, a building in a town. A double click on a place opens its map directly.
- The map is dragged from anywhere, a place too (a press that moves five pixels is a drag and selects nothing), and a
  little past its edges at any zoom, so the fitted map moves too. The wheel zooms the map and never scrolls the page
  behind it (the viewport listens to the wheel itself: React's listener is passive).
- A world or region map whose live overlay cannot say what the hero knows (stale after a definition change, or
  unavailable) keeps what its last ready overlay showed, or shows no place at all: it never draws or pins a place the
  hero has not found. The breadcrumb names each map once, even when a world's maps loop.
- **Browsing is free; travel is a turn** (owner, 2026-12-05). Looking at another map never moves the hero or
  changes the campaign. A known or discovered place can be opened. An interior opens only for a place the hero is
  in or has visited. "Travel here" stays a deliberate action that takes a turn; on a drawn map, going inside is
  that same travel (opening a building's interior is browsing), so a drawn map refuses "Enter".
- Every level is drawn in the world's art style (the code-drawn packs in `web/src/features/rpg/mapArt`: a fantasy
  village style and a cyberpunk style so far). Nothing is an image, so a map is drawn the moment it is opened.
  Light falls from the upper left. A room's walls show a lit top and a shaded face and cast a soft shadow, every
  piece of furniture stands on its own shadow, fires (and a city's neon strips) light the floor around them, and the
  floor wears the same way every time (seeded by the map). The floor darkens along the walls and into the corners, a
  tight darker shadow sits at each piece's foot, the floor gathers soft darker and paler patches, scuffs and (on tile
  and stone) cracks, the walls' stones weather, and wooden tops show grain, knots and cup rings (2026-12-10).
  How dark a room is depends on the place (owner, 2026-12-10): open ground none; the front room a building's door
  opens into dim and warm; a back room dark, a room with a forge darker; a cave (ground closed in by rock) darkest.
  The dark is lifted around every light (fires, candles, a city's strips, designed lights), and a dark room with no
  light of its own gets a lamp or two on its walls, the picture's, never something to use. The client finds the
  rooms from the grid (cut at the doorways, counted from the door); the engine's room names are not sent. What lies on furniture (cups, books, a stall's fruit) is
  the picture's detail, seeded by the piece; the furniture itself is only ever the engine's. On world and region
  maps, forest, hills, mountains and city cast a shadow, and the edges darken. No blur on those (they are large and
  panned); the room's few blurs are its own, per drawing.

## The four levels

| Level | Map id | What is on it | Built from |
|-------|--------|---------------|------------|
| World | `world:generated:atlas` | Each region as a land with its terrain, the sea, the roads between regions, region names | The atlas's region positions and terrain; the world graph's routes |
| Region | `region:generated:{region}` (as today) | Terrain (hills, forest, water, coast), towns and sites at their places, roads that follow the land | The atlas's terrain and place hints, seeded noise; the graph's routes |
| Town | `settlement:generated:{place}` (as today) | Streets and buildings; the world's own places in the town are buildings in it | The settlement assembler, with the atlas's buildings placed on its lots |
| Interior | `interior:generated:{place}` | Rooms, doors and furniture by the building's role; a site's ground (Q-67) | The interior assembler, from the role's plan, the site kind's plan or the place's design |

Parents link up (interior → town → region → world); a map object's `child_map_id` links down. A site (a port, a
ruin, a grove, a pass) has its own ground under its region, drawn like an interior ("Sites' own maps", below); one the
world gives an authored map of its own is drawn from that map, which stays its grid (Q-77).

## The atlas: what a world's maps are made from

The atlas is world content. The one a world's author adopts is kept in the world's metadata (`map_atlas`), which
bundles carry; a world whose published `maps` topic holds an `atlas` uses that when none is adopted. (Decision
2026-12-05, phase 3: metadata, as approved inventions are kept, instead of a new world revision: revisions are
hashed and signed through the generation pipeline, and the atlas is presentation that never changes a turn.) It
holds only what the lore decides and the code cannot guess:

- `art_style`: `village` or `cyber` (more packs later).
- For each region: its main terrain (`temperate`, `forest`, `mountain`, `desert`, `volcanic`, `swamp`,
  `tundra`, `coast`, `urban`) and where it lies (`north`, `south-east`, `center`, ...), and which side the sea is on.
- For each place: what it is (`town` with a size, `building` with its host town and role, or `site` with a kind)
  and where it sits in its region (`coast`, `river`, `hills`, `forest`, `plain`, and a direction).

Positions, coastlines, terrain cells, roads and every building's look are worked out by code from the atlas and the
world's seed, so the atlas stays small and the same atlas always draws the same maps.

A bundle's author may write it by hand (the world's `metadata.map_atlas`; Vesper-9's `map-atlas.json`), and one whose
`economy.settlements` names towns or districts should: a derived atlas reads a town from its lore's words, so a word
edited out of a description can cost a town its market, its stall and its work.

**With no atlas** a world still gets all four levels. The code derives a plan from the lore it has: the `maps`
topic's level for each place (`settlement` → town, `interior` → building, `encounter`/`dungeon` → site), a short
route (15 minutes or less) from a building to a town as "inside that town", region terrain from keywords in the
region's summary, and region positions from the route graph. The atlas makes this right; the fallback makes it
never empty.

## Generating the atlas from the lore

- The world's Map page opens with **Maps from the lore** (`RpgWorldDrawnMaps.tsx`) and its **Generate maps from
  the lore** button. It is one structured model call on the World Forge's route
  (`genesis/worlds/map_atlas_authoring.py`, contract `rpg.world_map_atlas`, prompt `rpg.worlds_map_atlas.system`),
  made by the request itself rather than a durable job: the model reads the world's overview, regions (names and
  summaries), places (names, regions, map levels and descriptions) and routes with travel times, and proposes an
  atlas.
- The proposal is checked by code before it is kept: unknown ids are dropped, values outside the lists above are
  replaced by the fallback's, every place keeps the region the lore gives it, and a building's host must be a town
  in the same region. What survives waits in the world's metadata (`map_atlas_proposal`, with what the check
  corrected). The author previews the world and its regions as they would be drawn, every place shown, and adopts
  or discards it. With no model on the route the panel says so and the maps stay on the derived plan.
- Routes: `GET /api/rpg/worlds/{id}/map-atlas` (adopted, proposal, derived), `POST .../proposal`, `.../adopt`,
  `.../discard`, and `GET .../map-atlas/maps/{map_id}?which=proposal|adopted` for the preview. Both metadata keys
  are reserved from client metadata edits; an archived world's atlas is not changed.
- World text is untrusted data in the prompt. Only places, regions, routes and summaries are sent: no character,
  no secret.
- A new world gets its atlas at the end of World Forge, after publishing, best effort: the wizard marks it pending
  (its `maps` stage, so the progress says so while the model reads), then proposes and adopts it and goes on to the
  launch in that same step whatever happens, so it is tried once. A
  failed proposal is kept as the proposal's `error`; when only adopting fails, the proposal waits for the author.
- The preview and the derived plan read the world's places as its campaigns hold them (name, region, services; no
  tags). An archived world is refused before the model is asked. Bundles carry an adopted atlas but never the
  author's pending proposal.

## How campaigns use it (off the turn path)

- The turn does not change. The turn's map projection (`projected_map_state`) still reads only the campaign
  document, so replay and the published-world golden are unaffected.
- The atlas is read when maps are served (`campaign_map_inputs`): the world's adopted atlas, else the one in its
  latest published revision, kept a minute per workspace and world and dropped when an atlas is adopted, so an
  existing campaign gets its maps as soon as its world's atlas is adopted.
  Maps are presentation: travel times and routes still come from the world graph, never from the atlas.
- A campaign without a published world (one generated on its own) uses the fallback plan from its world graph.
- Places invented in play are placed by the same code from their seed and region, around the atlas's places.
- The lore is read in both shapes a published revision has: as authored (`canon.regions`, location rows in the
  topology) and as written from lore (places by bare id, their names, regions and descriptions in `canon.entities`,
  through `lore_sections`: only what anyone may know, never a hidden truth). The world's own genre sets the art
  style. The author's preview builds its graph as a campaign does (`session_world_model`).
- **A city world** (owner report, 2026-12-05: Vesper-9 was drawn as a village of nameless landmarks): its regions
  are districts and its places venues, with no towns. A cyber world's districts are urban unless their lore says
  otherwise. In a cyber world's urban district (only there: a fantasy region whose lore mentions a city keeps its
  towns), a place is read by its name first: a venue when it names what it is (a lounge, a bar), a site when it
  names one (docks are a port), else a venue when its lore says what it is (a club, a market, a clinic); a town only
  when its name says so. A place named after the one it is part of is read by its own words (a club's outskirts
  are no club). A venue with no town to stand in stays where it is on its
  district's map as a site that keeps its role (`AtlasPlace.role`): it has its own inside
  (`interior:generated:{place}`, under the district), which opens like any room, once the hero has been in it.
  A place whose author wrote its `site_kind` (a sewer under a market) is that site and no venue, whatever its lore says.
  A site of a kind no role reads as (a port, a mine, a cave) that also has a role, as docks with their stores, keeps its
  own open ground: the role says only what business is done there (`AtlasPlace.ground`).
  Its role is read from its name first (a night market whose lore mentions a shrine is a market). A venue's own
  rooms (`{venue}:interior` and anything under it, `map_atlas.venue_of_part`) are inside it, in a derived or a
  checked atlas alike: a hero there is in the venue, whose map opens. Its outskirts, or a place whose id merely
  extends the venue's, stand on their own.
- Places the world puts in no region (an opening's added rooms and edges) stand in the region of the place they
  are named after, else of the place their road leads from (`map_drawn.housed_graph`), not in a region of their own.
  The play screen's map card draws the map of where the hero stands, small (`RpgMapThumbnail.tsx`: the last map of
  `/map-chain`, with the hero's marker); a campaign without drawn maps keeps the card's label. It zooms and pans
  like the room's grid (`RpgGridMinimap.tsx`), names a place under the pointer, and its globe icon shows the map
  one level above instead (the chain's last but one: a room's district, a town's region) and back; browsing only.
  The turn's own map record (`map_state.current_map_id`) is left as the turn writes it (it can still name the old
  `region:generated:world` for such a room): the map dialog opens at `/map-chain`, and uses that id only for a
  campaign with no drawn maps.

## Browsing on the server

- A map that is not the hero's active map is served with a browse overlay: places the hero knows are visible,
  others are hidden (on a town's map, its named buildings the hero does not know; its streets, lots and gates
  show), the hero's marker shows when they are on it, and no action is offered. Travel is offered on the hero's
  active map, by the turn's own overlay, and taken as a turn (the map-travel action).
- The world and region maps always open (they show only what the hero knows). A town's map is refused
  (403 `map_not_known`) until the hero knows the town or a place in it. An interior's definition is refused
  (`map_not_visited`) unless its place is the hero's or one they have visited. A town's unnamed buildings are not
  places of their own: their rooms open once the hero has been in the town. The refusals hold on the definition,
  overlay, map-action and map-chain routes.
- Nothing on a drawn map changes a campaign but a turn: travel to one of its world's places is the map-travel turn,
  `enter` is refused, and any other action that would change the campaign is refused (409
  `map_action_not_available`) rather than saved outside a turn. A fixture map's own moves keep their older
  out-of-turn record (`RPG_ENTRY_POINTS.md`).
- Drawn definitions are served `private, no-cache` with their ETag (an adopted atlas changes them), and the viewer
  fetches a definition again when its overlay names a newer one.
- `GET /api/rpg/sessions/{id}/map-chain` gives the maps from the world down to where the hero is that they may
  open; the viewer opens at its last.
- The hero's active map keeps the turn's own overlay (and its actions) when the turn's projection finds them on
  it; every other drawn map gets the browse overlay. Map actions on a drawn map use the drawn definitions; a
  named building keeps its lot's object id, so a turn's stored map state still names it.
- Known limit: world, region and town definitions name every place on them; the overlay hides the unknown ones.

## State it changes

None in a campaign. No `StateChange` type, no document version, no migration: the atlas is world content (two
world-metadata keys) and the maps are derived. Travel and entering stay the travel rule's.

## Tests

- Each assembler: deterministic for a seed; places where the atlas puts them; everything inside its bounds; roads
  connect the places the graph connects; buildings named by the atlas are in their town; interiors have a door
  and a path from it to every piece of furniture.
- The fallback plan for Aurelia's and the Market Road's lore; the atlas check (bad ids, bad values, wrong hosts).
- Browsing: a browse overlay changes nothing; an unvisited interior is refused; an undiscovered place is hidden.
- Web: each level's art layer for each pack; the breadcrumb; peek against travel.

## Phases

All four phases are built (2026-12-05; committed d11f6dec3a).

- Phase 1: `world/map_atlas.py`, `map_geography.py`, `map_atlas_assembler.py`, `map_interior_assembler.py`,
  `map_drawn.py`, `genesis/worlds/map_atlas_source.py`, the routes in `edge/api/feature_routes/rpg_map_routes.py`;
  tests in `src/tests/unit/rpg/test_drawn_maps.py` and the playthrough's `test_world_and_time.py`.
- Phase 2: `web/src/features/rpg/mapArt/` draws every level in code (`terrainScene.ts` and `terrain/` for the world
  and regions, `interiorScene.ts` and `interior/` for rooms, the settlement packs for towns), picked by the
  definition's `art_style`; the map dialog opens at the chain's last map, the breadcrumb names each level, a child
  map opens with **Open map**, and an unvisited room says so. `enter` is refused on a drawn map (going there is
  travel). Tests: `mapArt/drawnLevels.test.tsx`, `RpgMapSurface.test.tsx`, `RpgMapHierarchySurface.test.tsx`.
- Phase 3: `genesis/worlds/map_atlas_authoring.py`, the world atlas routes, the wizard's atlas step,
  `RpgWorldDrawnMaps.tsx`; tests in `src/tests/unit/rpg/test_world_atlas_authoring.py`, `test_wizard_world.py`, the
  playthrough's atlas test and `RpgWorldDrawnMaps.test.tsx`.
- Phase 4: the gates in `docs/rpg/current-state.md`.

Known limits: a coast region's own map draws no sea; on the world map a region's name can sit near a town's icon;
the preview draws with the world's seed, which may differ from a campaign's.

A drawing that fails is logged and the campaign is served its older maps. A move redraws nothing: the drawing is
kept by what it is drawn from (graph, seed, atlas, lore), and each request builds only the hero's view over it.
The derived plan reads region and place text through six word tables in `map_atlas.py` (counted by the scorecard's
word-list ratchet); the model's reading replaces them for any world with an adopted atlas.

1. **Layout (server):** the atlas contract, the fallback plan, the world and region assemblers with terrain, named
   buildings in towns, the interior assembler, the hierarchy, the browse overlay and the interior refusal.
2. **Drawing (web):** world, region and interior art for both packs; opening at the deepest level; breadcrumb and
   zoom between levels; peek and travel.
3. **From the lore:** the atlas job, the Maps panel's button and preview, World Forge running it for new worlds.
4. **Gates:** RPG suites, playthrough and golden (expected unchanged), the web suites; the system map and
   `docs/rpg/current-state.md`.

## Places designed from their description (Q-16)

Owner decision (2026-12-05, roadmap §7 Q-16): a building's inside is designed from its description, not chosen from
nine fixed role plans. The owner found the Vesper-9 club the Undertone drawn as an inn (common room, kitchen,
cellar): the role words read "club" as `inn`, and every inn has the same plan. A fixed catalog makes exploration
repetitive, so the model designs each new place's rooms and the pieces it needs, and new places bring new pieces.

**Shape of it.** A building's inside is designed the first time its map is drawn (a named building or venue with a
description, in the map routes): the place is claimed in `omnix_rpg_map_interior_designs` (migrations 0215 and 0216) and a
job off the request asks the design model for its plan: rooms, each room's furniture (a ready piece or a new one), a
size, a shape (square or round), each room's floor, and the new pieces drawn in a restricted shape format (rect,
circle, ellipse, line and poly in the piece's box, in cells; paints only by the art style's material names, so a
piece takes the world's look; no lettering). Deterministic code checks it (`map_interior_design.checked_design`:
names, sizes, counts, paints, finite numbers inside the box) and stores the checked document, which is read back
through the same check. Until the design is ready the role's plan is drawn, marked `design: "pending"`; the web
fetches the definition again when the overlay's revision changes, so the designed inside replaces it without a
reload. A place in the world's lore is stored for the world (`world:` scope, shared by its campaigns); a place the
story added is the campaign's own. New pieces join the library: a later place may reuse one by its id. A failed
design is tried once more, 15 minutes later (no model to ask uses up no try, and nothing is claimed while none is
there); after that, or when ready, the place is settled. A claim a stopped process left is taken again after 10 minutes. Designs are kept outside the
campaign document; the local grid made from one is stored with the turn that reads it ("One layout", below), so
replay reads that grid, never the design. The model's output is a proposal: the layout, reachability
and what is shown are the code's.

**Spike (2026-12-05).** Five places (two Vesper-9, three Aurelia) through Haiku 5.5, Sonnet 5.5 and Opus 5.5 (low
effort) and Sonnet 5.5 (high), rendered with the real interior art. No model broke the shape format. Sonnet 5.5 at
low effort is the design model: 3-6 recognisable pieces a place (the Undertone's salt pump, speaker stacks and
weapon-laden coat check; the shrine's star pool), about 22 s and $0.05 a place at API prices. Haiku was too sparse;
Sonnet at high effort drew finer detail that does not show at map size, at twice the time; Opus was no better and
tried to letter a sign. The layout was the weak part: it dropped the big centrepieces (the shrine's pool in every run).

**Phases** (all built 2026-12-05; committed d11f6dec3a).

1. **Layout:** `map_interior_assembler.InteriorPlan` (rooms, the front room first; pieces against the back wall, a
   side wall, free-standing, or `center`). A room's centrepieces are placed first, nearest its middle; a plan's
   building grows through the map's sizes until everything fits (else the smallest that places the most,
   centrepieces first). A role's own plan (`role_plan`) keeps its fixed size and lays out exactly as before (every
   role, 40 seeds, byte-identical). The spike's 15 Sonnet/Opus designs: every centrepiece placed, 216 of 228 pieces
   (was 194). Tests: `src/tests/unit/rpg/test_interior_plans.py`.
2. **Designs stored with their checker:** `world/map_interior_design.py` (the check and the stored document),
   `foundation/persistence/rpg_map_interior_design_repository.py` (claim, finish; a stale claim is taken again) and
   the table above. The definition carries the designed pieces (`pieces`) and `design` (`designed`, `pending`,
   `redesigning`) and `design_undo`; a
   definition without them keeps its revision. Tests: `test_interior_design.py`,
   `src/tests/rpg/session/test_rpg_map_interior_designs.py` (PostgreSQL). Designs are made when a place is first
   drawn (in a campaign or in the author's preview, below), not when the atlas is.
3. **Drawing generated pieces (web):** `mapArt/interior/drawnPieces.tsx` draws a designed piece's shapes over the
   art style's materials, clamped to its box, known paints only, with its own light pool; the ready pieces' shadows
   are shared. Tests: `drawnLevels.test.tsx` (a designed interior).
4. **The design call:** `genesis/worlds/map_interior_authoring.py`, prompt `rpg.worlds_map_interior.system` (prompt
   golden), through World Forge's route: Sonnet 5.5 on the Claude CLI (its effort is the route's), the route's own
   model elsewhere. The pieces a design wished for but did not draw are kept in its `missing`, the next ready pieces
   to write. Tests: `test_map_interior_authoring.py`.
5. **Rooms and floors:** a round building (its corners cut, every room still reached) and four floors: carpet,
   stone, an open yard, a dance floor, in both art styles.

**Redesign (owner, 2026-12-05).** A player who does not like a designed inside may have it redesigned, with an
optional note of what should change ("Redesign…" on an interior map; `POST
/api/rpg/sessions/{id}/maps/{map_id}/interior-design/redesign`). A redesign is the campaign's own: it is stored under
`campaign:` scope and never changes the world's design other campaigns share (owner's choice). The note is cleaned
(printable, one line, at most 300 characters) and sent to the model as `change`, beside the shown design as
`current`; the prompt reads the note as a wish about this building's rooms, furniture and look and never as a change
to its rules. The design shown stays drawn (`design: "redesigning"`) until the new one is ready; if the redesign
fails, it is kept. A redesign is not retried by itself. The replaced design is kept, so the player may undo once
(`.../interior-design/undo`, `design_undo` on the definition); undoing also forgets the note. Redesigning and undoing
are not turns. Tests: `test_map_interior_authoring.py`, `test_rpg_map_interior_designs.py`, and a playthrough in
`test_world_and_time.py` (the Undertone designed, redesigned with a note, undone; a region refused).

**The author's preview (2026-12-05).** World Forge's Map page draws a building's inside with the design the world's
campaigns share (`map_atlas_authoring.world_atlas_preview`, `world:` scope), and opening one that has none designs it
from its description, the same design a campaign's first visit would have made; the page looks again every few
seconds while it is on its way. The author may redesign it with a note, and undo it (`POST
/api/rpg/worlds/{id}/map-atlas/maps/{map_id}/interior-design/redesign` and `.../undo`, `rpg:author`): that changes the
world's design, so every campaign of the world draws the new one, except a campaign whose player redesigned the place
for themselves (their own design stands there). Undo follows the viewer: a player undoes only their campaign's
redesign, the author only the world's. A drawing with no model to ask marks no place as on its way
(`drawn_maps(can_design=False)`): the role's plan is drawn as it is. Tests: `test_drawn_maps.py`,
`test_map_interior_authoring.py`, `test_rpg_map_interior_designs.py`, a playthrough in `test_world_and_time.py` (the
author's first look designs the Undertone, the campaign shares it, the author redesigns and undoes it; a region, a
missing map and no model refused) and `RpgWorldDrawnMaps.test.tsx`.

## People in a room (owner ask, 2026-12-06)

The room the hero is in shows who is there and where the hero stands, and both change from turn to turn
(`world/map_people.py`, in the interior's browse overlay; the full map and the play screen's map card draw them).
It is a read-time projection of what the turns left, like `tactical_spatial.people_on_grid` on the tactical grid:
nothing is stored, no turn changes for it, and the same turn always reads the same way.

- Who: the people present at the hero's place, as the "Here" list names them (`present_npc_state`); none when the
  presence is recorded for another place.
- Where: where their doings put them (`world/map_posts.py`, 2026-12-28): the innkeeper behind the bar, the smith at
  the forge, a guest who drinks at a table, a guard by the way in. It is read from what the player is told already:
  what they are doing now (the routines' activity), then their role; a piece the activity names comes first ("at her
  stall"). Someone no word speaks for, or whose piece the room lacks, has a spot anywhere on the open floor (a floor
  code, under no furniture, not the doorway). The spot among those squares is picked from the room and their id; each
  turn they stand within `DRIFT` (2) squares of it and still at their post, picked from the simulation's tick. The
  unnamed crowd gathers at the tables and before the bar.
- What the furniture is: the drawing's, kept on the grid made from it (`metadata["furniture"]`), so both views place
  people alike. A grid from before 2026-12-28 has none, and its people stand anywhere, until the campaign's next turn
  there makes the grid's next revision ("One layout", 4).
- What it touches beyond the picture: the hero stands beside the one they talk to, so where that is, and where a fight
  begun there starts, follow the post.
- The hero: beside the one they are talking to (`runtime_state.dialogue_focus`, while that person is here), on the
  open square next to them nearest the door; that person keeps their spot while the talk goes on. Away from talk the
  hero is at the door.

Tests: `test_drawn_maps.py` (open floor, the door, beside the one talked to, moving about a spot, nothing stored),
`test_interior_grid.py` (posts by doing and role, the same on both views) and `RpgMapThumbnail.test.tsx`.

## Walking (owner ask, 2026-12-28)

A figure that stands somewhere else after a turn walks there instead of jumping: the hero, people, foes and crowd on
the map and the play screen's map card, and every token of the tactical grid (`RpgMapWalker.tsx`, `rpgMapWalk.ts`).
It is the picture's alone. The server says only where everyone stands; the figure is drawn there at once, and the walk
is an animation of `translate` over it, so nothing waits for it and nothing reads a place on the way.

- The way: in a room and on the grid, the shortest open way round walls and furniture; between places, along the roads
  the hero knows; straight where neither leads there.
- In a fight, the way the rules counted: the tactical view gives the squares walked this round and the last
  (`tactical.walks`, from the fight's log), and a token walks those, one walk after another. The observer gets only
  the walks of those the hero sees now, and only the squares in sight, back from where the walk ended.
- A longer way takes longer, up to a cap. Sent on while walking, a figure goes on from where it is seen.
- No walk: on another map, on first being seen, for a mark that is not somebody (a quest, a danger's place), and with
  motion reduced.

Tests: `rpgMapWalk.test.ts`, `RpgMapWalker.test.tsx`, `test_map_presence.py`.

## Coming and going (2026-12-28)

Someone who arrives in a drawn room walks in from its door, and someone who leaves walks to the door and is gone
(`rpgMapComings.ts`), on the map, the map card and the grid. The server says who is at the hero's place and who is
dead (`map_people.who_is_here`, the overlay's and the grid's `people`), so the picture knows a person who left from one
who only moved out of sight, and nobody who died gets up and walks. No one comes or goes when the map is first drawn,
on another map, or with motion reduced. It is the picture's alone, as walking is.

## Night and weather (2026-12-28)

A drawn map is drawn under the hour and the sky the rules read (`DrawnMaps.environment`, from `rules/weather.py`):
night, dawn and dusk over the art, lit windows and lamps in a village (`mapArt/village/VillageNightLights.tsx`), snow
lying on the ground, rain, snow and wind in the air, fog and dust (`RpgMapEnvironment.tsx`).

- The weather is drawn only where the hero is: their region, their town, the open ground they stand on. The world map
  and maps they are not on have the hour's light alone, for the hero sees no other sky.
- A building's rooms and an underground place have no weather and are not darkened by the hour: a room's own light says
  how dark it is.
- A campaign from before the live weather has neither. A pack drawn at night already (cyber) is not darkened again.
- Its colours are the map's own (`mapArt/skyPalette.ts`), so no table theme tints the night with its accent.
- With motion reduced, the rain and snow stand still.

It changes no rule: what the dark and the weather do is `weather.py`'s. Tests: `test_map_presence.py`,
`RpgMapEnvironment.test.tsx`.

## A journey (2026-12-28)

When a turn takes the hero from one place to another, the play screen's map card first shows the map both places are on
(the deepest they share: the region, or the town) with the hero walking the road between, then the new place
(`useRpgMapJourney.ts`). `/map-chain` says where the hero stands on each map (`points`, `DrawnMaps.hero_points`) and at
which turn; the card keeps the last answer and draws the way from it to the new one. A journey broken on the road ends
at the stop ("Wayside grounds"), as the hero does.

It is drawn after the turn, while its story is read: the hero is already there, and nothing waits for it. None is drawn
for a change that is no new turn (an undo), a way too short to see, while the full map is open, or with motion reduced.
Tests: `useRpgMapJourney.test.tsx`, `test_map_presence.py`.

## One layout: the local grid is the drawn room (Q-63, owner 2026-12-07)

The owner started a Vesper-9 campaign in the Undertone: the play screen's Local map showed a bare 9×9 room (the
starter bubble's placeholder, `genesis/worlds/starter_bubble.build_starter_map_definitions`), while the World map
showed the designed club with Brother Static at the speakers and the hero at the door. Two layouts of one place, each
with people somewhere else. Owner decision: one layout.

**Rule.** A place whose drawn map is an interior (a named building, a venue, or a venue's room: `DrawnMaps.chain`
ends at an interior) has its local grid built from that drawing, cell for cell (24×16 cells; `CELL` map units each):

| Drawn code | On the grid |
|---|---|
| `x` outside, `#` wall | not walkable, blocks sight |
| floors `.` `,` `k` `r` `y` `n` | walkable floor (wood, tile, carpet, stone, yard, dance) |
| a furniture piece's cells | `f`: not walkable, does not block sight, so a piece beside a target is cover (`evaluate_cover`) |
| floor the furniture closes off from the door (behind a counter) | `p`: drawn as floor; not walkable, does not block sight |
| the door | walkable; the square inside it is the arrival |

Places without a drawn interior (towns, roads, wild places, sites' rooms, EV-10) keep their grids. A venue and its
rooms share its one drawing, so they share one grid: going from the club to its back room keeps the hero where they
stand.

**Where the turn meets the drawing.** Designs stay outside the campaign document, but the grid made from one is the
turn's: it is read at the turn that needs it and stored with the turn, so replay reads the stored grid, never the
design. A drawn grid is the campaign's own map definition (map id `drawn:{campaign}:{interior map id}`, tied to the
campaign as EV-10's site grids are, migration 0191), stored in the turn's commit with its first instance; each layout
it is made from is a new revision with its own instance (`{campaign}:map:{map id}:{revision}`), so a stored instance
is never rewritten. Its metadata names the drawing (`drawn_from`) and its doorway (`door`); its hash depends on the
layout and its furniture alone, so a design marked pending or redesigning changes nothing until they do. Both the turn and the
map routes draw through `genesis/worlds/campaign_drawn_maps.py`, sharing one kept drawing. A drawn grid travels with
an exported campaign (its definition beside its instance) and is checked against its hash on import.

**Phases.**

1. **Grid from the drawing (pure):** `world/map_interior_grid.interior_grid(definition, …)` turns an interior
   `MapDefinition` into a `GridMapDefinition` by the table above, with the arrival spawn inside the door and a zone
   for the inside. The interior layout guarantees every room and piece is reached, not every square, so floor the
   furniture closes off is marked (no one is put where they could never leave). Built 2026-12-07, with
   `map_people` reading furniture through the same `furniture_cells`. Tests: `test_interior_grid.py` (every role over
   three seeds and a designed round plan convert; the grid is the drawing cell for cell; every walkable square is
   reached from the arrival; closed-off floor; furniture gives cover and leaves the line of sight open).
2. **Arrival on the drawn grid** (built 2026-12-07): `session/turn/local_map.on_the_local_map` reads the room the
   hero's place is drawn in (`campaign_drawn_maps.drawn_room`, the deepest map of `DrawnMaps.chain`) and makes its
   grid; the campaign's newest drawn grid is used when its layout is the same, else a new revision is stored. The
   role's plan stands in while a design is on its way (Q-64): the arrival never waits for the model.
   `prepare_arrival` (EV-7) warms the drawing for a drawn destination instead of reading its placeholder grid.
   A campaign that opens in a drawn room stands on its grid from the launch (`published_launch` through
   `campaign_drawn_maps.drawn_opening`, the hero inside the door; the scenario's opening placements on the place's
   own grid still say who is there at the start). Found 2026-12-07: the owner's new Undertone campaign opened its map
   before any turn and saw the placeholder.
3. **One placement of people** (built 2026-12-07): `map_people.room_places` places everyone on a room's open squares
   for both views (`people_in_room` on the drawing, `people_on_drawn_grid` on the grid, which `people_on_grid` hands a
   drawn grid to): a spot by id drifting by the tick, the one the hero talks to holding still and the hero beside
   them outside a fight; elsewhere the hero is on the grid's square. In a fight no one drifts (people hold their own
   spots) and the hero and the foes keep the grid's squares. The local map view shows the hero where the rule does
   (`map_observer_service._with_foes`, with the campaign's runtime); the drawn room's overlay reads the grid
   (`rpg_map_routes._grid_standing`) and draws the foes as `danger` markers. A fight that begins mid-talk starts with
   the hero beside the one they talked to (Q-66): a map event in the turn moves them there, or a grid made that turn
   is made with them there. The same move is made outside a fight (a `talk:` map event): the hero walks up to the
   one they talk to on the grid itself, so the grid's square, the picture and what the hero sees agree. A drawn room
   is seen across, as far as its walls let (`map_observer_runtime.perception_for`; elsewhere sight stays 8 squares):
   found 2026-12-07 in the owner's Night Market, where the hero stood by the door on the grid, beside Oren Pike only
   in the picture, and the Local map drew neither of the two people the "Here" list named (ten squares off).
4. **When the drawing changes** (built 2026-12-07; a design lands after arrival, a redesign, an undo): at the next
   turn at that place the grid follows as a new revision, the hero on the same square if open, else the nearest open
   one. A fight under way never changes layout or map (Q-65: it finishes on the layout it began on); a fight that
   begins this turn may. A campaign standing on a placeholder grid in a drawn place moves to the drawn grid the same
   way. Never off the turn.
5. **Web** (built 2026-12-07): the Local map draws the room itself under the grid. The observer projection names
   the drawing (`grid.drawn_from`); `RpgTacticalGridArt.tsx` reads that interior (`useDrawnRoom`, the same query as
   the World map's) and draws its art (`MapArtLayer`) scaled to the grid's cells, the view cropped to the building as
   the World map crops it. The grid's squares become a thin outline over the art, walls and outside are left to the
   art, unknown squares are shaded and remembered ones dimmed; a grid without a drawing is drawn as before.
6. **Gates** (2026-12-07): RPG unit and RPG suites, the playthrough with the Undertone test (its grid is the drawing
   cell for cell; a design that lands makes revision 2; the overlay's hero is the grid's; talk, then a fight begun
   mid-talk, all on the same squares), the campaign transfer test (a drawn grid exported, removed and imported with
   its hash), the published-world golden re-recorded (the Wayfarers' Guild's local map is now its drawn grid; the
   production-turn golden is unchanged, as its campaign opens on the drawn grid), web RPG suites. The Vesper-9
   opening test now finds Brother Static on the drawn room's grid at his own spot, shown on the Local map when the
   hero sees his square from the door (on the placeholder, the scenario had put him beside the hero).

Owner answers (2026-12-07, roadmap §7): Q-64 the role's plan at once, the design at the next turn; Q-65 a fight
finishes on its layout; Q-66 a fight begun mid-talk starts with the hero beside the one they talked to. Tests:
`test_interior_grid.py` (one rule on both views; a fight holds everyone still), `test_rpg_tactical_spatial.py`,
`test_world_and_time.py::test_the_undertones_local_map_is_its_drawn_room`,
`test_rpg_campaign_transfer_integration.py`, `RpgTacticalGrid.test.tsx` ("in a drawn room").

## Sites' own maps (Q-67, owner 2026-12-07)

Owner report (2026-12-07): the hero reached Tidebreak Docks and the map card showed an almost empty district with
the hero's marker over the docks' own. The docks are a port, a site, and a site had no map of its own (the line
above was out of scope). Owner decision Q-67: every site gets a map, drawn by the AI on the first arrival, as
interiors are.

- **Which sites.** Every site of the world graph has its own ground, `interior:generated:{place}`, under its region
  (`DrawnMaps.grounds`), a venue standing on its own among them, but: a place that is part of a site
  (`{site}:interior` and under it) is in it; and a site the world gives a grid of its own keeps that grid: an
  authored map (its location's `map_id`, with the hazards, objects and spawn points the world put on it; Aurelia's
  Starfall Grove, Moonroot Ruins and Skybridge Pass), whose ground is drawn from it (Q-77, below), or a site's room
  (EV-10, `site_id`, laid out by the exploration rule), which has no drawn ground. "Authored" is a `map_id` on the
  world's own place row: a World Forge world's placeholder grids name none, so its sites are designed. The region
  map's marker opens the ground; the play screen's card draws it.
- **The layout.** A site is laid out by the interior assembler from a plan, like a building. Most sites are in the
  open (shape `open`): the ground runs to the map's edges with no walls, its areas lie side by side, the way in is at
  the bottom (labelled "Way in", no door frame), and its edge (`edge`) may be `water` along the far side (a port, a
  lake; a site on a coast that has no edge of its own), `rock` round it (a cave, a mine) or `cliffs` along its two
  sides (a pass). A piece placed `water` lies in the water beside the shore (a boat at a quay). A tower is walled
  round, a dungeon walled square. Until a site is designed, its kind's plan stands (`world/map_site_plans.py`: port,
  lake, grove, forest, camp, ruin, cave, mine, pass, shrine, tower, dungeon, landmark).
- **New terrain and pieces.** Floors gain grass (`g`); the grid gains water (`=`, blocks movement, not sight) and rock
  (`o`, blocks both). Eleven outdoor pieces are drawn without a design (`outdoorPieces.tsx`): tree, boulder, rubble,
  column, tent, campfire (it lights the ground), boat, crane, cart, well and statue. A design stored before them that
  drew its own piece of one of those names keeps its drawing; the indoor names stay reserved.
- **Designed from the description.** The first time a site's ground is drawn, it is designed as a building is (Q-16):
  the digest says what kind of site it is (`place.site`, the atlas's reading), and offers the shape `open`, the edges
  and the `water` placement to sites only (prompt `rpg.worlds_map_interior.system` version 3). A building's design
  that asks for `open` is drawn walled.
- **One layout.** A site's ground is its local grid, as a drawn room's is (Q-63 to Q-66): the hero arrives on the
  square inside the way in.

Tests: `test_site_plans.py` (every kind laid out whole, its edge, boats afloat, the grid), `test_drawn_maps.py` (sites' grounds, a tower walled, a site with its
own grid keeps it), `test_world_and_time.py::test_a_site_has_its_own_ground_and_its_local_map_is_that_ground` (the
docks), `drawnLevels.test.tsx` ("a site drawn on its own ground"). The published-world golden is unchanged: every site
its scenario reaches has an authored grid.

Open: the Wayfarers' Guild, a building with an authored grid, is drawn and played on its drawn room since Q-63:
whether its authored objects and hazards were carried over is not checked.

### A site's ground drawn from its authored map (Q-77, owner 2026-12-07)

Owner decision Q-77 (the question Q-67 left): a site the world gives an authored map has its ground drawn from that
map. The map stays the place's local grid, with everything the world put on it; only the drawing is new.

- **The drawing** (`world/map_grid_ground.py`) is the grid square for square, at the drawn maps' cell size: each
  terrain drawn by what its rule says it is, and its name where the rule leaves it open. One no one crosses but all
  see across is water (`=`) or a drop (`_`, a chasm or open air, drawn dark) as its name says, else rock (a fence or
  lava is impassable, but no chasm); one that also hides what is beyond is rock (`o`), or a wall (`#`) when the world
  calls it one; one that hides but may be walked through is woods, a tree on grass, when its name says so (fog is no
  tree); open ground looks as the world names it (paving `r`, a deck or bridge `.`, a road or path `y`), else grass.
  The grid's named areas are its labels, none a secret; the way in is where the turn puts an arriving hero
  (`map_instance_runtime.arrival_cell`), an arrival, never drawn as a door. Nothing is designed: no model is asked,
  the player cannot ask for a redesign, and World Forge's preview designs no place that keeps its own grid.
- **Where it is drawn.** The map routes read the world's own grids of its places with an authored map (a `map_id`
  on the world's place and no `site_id`: a site's room names a map too, but is no authored one), each at the revision
  the campaign stands on (its map instance's, else the newest), kept five minutes per campaign
  (`campaign_drawn_maps.authored_grids`), and give them to the drawing (`drawn_maps(authored=...)`), once per request;
  `DrawnMaps.ground_grid` names the grid a ground is drawn from. The turn never reads them, so for the turn the site
  has no ground, and `drawn_room` refuses a ground drawn from a grid in any case: the place's grid is never laid out
  again from its drawing. A part of such a site (`{site}:interior` and under it) is in it: on its ground for the map
  routes, with no ground of its own for the turn (its grid stays its own).
- **The card and the local map.** The card shows everyone where the grid has them (`GridStanding.people`, placed by
  the grid's own rule, `tactical_spatial.people_on_grid`; `map_people.people_on_ground`). `/map-chain` names the grid
  its last map is drawn from (`drawn_from_grid`), and the play screen's local grid on that map draws the ground under
  itself, with its labels (`useGridArtSource`, asked again each turn). Water and drops are drawn wherever they lie.

Tests: `test_drawn_maps.py` (the drawing from a grid; the ground given or not; the turn's room refused),
`test_world_and_time.py::test_an_authored_site_is_drawn_from_its_own_map_which_stays_its_grid` (Aurelia's grove:
chain, drawing, card, grid unchanged, no designer asked), `RpgTacticalGrid.test.tsx` (the ground under the grid only
when the chain names that grid). The published-world golden is unchanged (the turn reads no authored grid).

## Wayside grounds: where a journey stops (Q-83, Q-84, owner 2026-12-07)

The needs package stops a journey partway where going without would start to drain the hero's health, or a night's time
short of death once it does (Q-85: a journey never kills; needs.md). The
hero then stands on the road between two places, where there is no map: the card would show an empty region. Owner
decisions: every stop's ground is designed by the AI as a site's is (Q-83; its plan from the land stands until the
design lands), and a stop becomes a place of the campaign only when something happens there (Q-84: a camp, foraging,
a fight, something left behind); otherwise the campaign keeps nothing, and the same spot draws the same ground again.

- **The spot** (`world/map_wayside.py`, pure). `wayside_id(from_id, to_id, along)` names it:
  `wayside:{nn}:{a}|{b}`, `a` and `b` the road's two places in sorted order and `nn` the twentieth of the way from `a`
  (01 to 19, rounded: a stop at the very start or end is at that place); `wayside_spot(id)` reads it back. This is
  the contract with the needs lane: a hero stopped partway stands at `wayside_id(...)` (their `LocationChanged`), and
  the world map model accepts it as the current place when a road of the graph joins its two places
  (`map_world_integration._on_a_road`; it is no place the hero knows). A stop in the same twentieth of the same road
  is the same spot. A building's way to its own town is no road to stop on (no spot).
- **Where it lies.** On the world map's road between `a` and `b` (drawn whole there; a region map cuts a road at its
  edge), `nn`/20 of its length from `a`; its region is that of the nearer end (`a` up to 10). The region map is the
  same drawing for everyone (it never depends on the hero), so the spot is no object on it: the hero's marker stands
  at the spot, and the card's chain (world, region, the spot's ground) opens the ground.
- **The land** is read from the world grid (its shore marked) where the spot lies: plain, forest, hills, mountain,
  desert, swamp, tundra or volcanic ground, the coast, the edge of a settled place. A road keeps to easy ground, so a
  spot on open ground takes the commonest other land within three cells each way when ten of the 49 are that land (a
  valley road between hills is in the hills; a copse beside the road is not a forest). A river within a cell makes it
  a river's side (not in a desert or on the coast). A trail is drawn a cell wide.
- **Its plan** (`map_site_plans`, kind `wayside`): open ground, the road across it from the way in to the far edge,
  its verges by the land (trees in a forest, boulders and rockfall in hills, reeds and pools in a swamp, dunes and
  stones in a desert), water along the far side by a river or the sea. It is a site's ground
  (`interior:generated:{spot}`), so everything a ground has, it has: the card, the local grid (One layout: the hero
  arrives at the way in), people placed by the ground's rule.
- **Designed** (Q-83): the first time it is drawn, as any site's ground, off the request: its name is "The road
  between {a} and {b}" ("trail" for a trail), its description says what the land is and where the road leads, its
  kind is `wayside`, and its scope is the campaign's (it is none of the world's places). The design is kept outside
  the campaign document, as every design is (`omnix_rpg_map_interior_designs`), so a second stop at the spot shows the
  same ground; a player's redesign works as on any site.
- **Kept as a place** (Q-84) is campaign state: a place row the world model gains when something happens at the spot,
  so it is a known place on the maps and can be travelled to. It needs a document version, after the needs lane's
  (25), and is built after that lane lands. Until then a spot is drawn while the hero stands there.

- **The road on the ground.** An open plan may name a road (`InteriorPlan.road`: a road two cells wide, a trail
  one): it runs from the way in straight to the far edge, through rock in its way, over water only on a bridge
  (`bridge`, a river's), else to the water's edge; nothing is placed on it. A designed wayside keeps its road whatever
  its design lays out.

Built (2026-12-07, phases 1 to 4): the spot and its land (`world/map_wayside.py`), the plans by land
(`map_site_plans.wayside_plan`), the road (`map_interior_assembler`), `DrawnMaps.wayside`, `place_of`, `place_name`
and `description` (the chain, the ground, the kind, the parent region, who may open it, the hero's marker where they
stopped on the world and region maps), the design asked on the first drawing with the wayside's name and description
(the map routes), and the turn's local grid on the ground (`drawn_room` follows the chain). Not built: kept places
(phase 5, Q-84), after the needs lane; nothing makes a hero stop partway until that lane does. Tests:
`test_wayside_grounds.py` (the id; the chain, card, ground and design for a hero standing at a spot; the marker; the
drawing shared by every campaign; a stop on no road; a design keeps the road; every land's road, with and without a
trail; the land read; the turn's grid). On Aurelia, the halfway stops of its roads read forest, hills (Cloudspine's
valley road) and forest; the guild's way to its village is no spot. The published-world golden is unchanged (no
journey in its scenario stops on the road).

## Painted maps (Q-300 to Q-303, owner 2026-12-11)

The code draws every map, and keeps drawing it: where the land, roads, places, walls and pieces are, their names, the
fog and the light. A world whose pictures are painted (looks.md, "Painted mode") may also have two kinds of painted
picture under the drawing. Each is an image target of the world (`genesis/worlds/map_paint.py`), painted only when the
owner asks in the World Forge's "Painted maps" (a tab of the Images page, which calls the two kinds "Ground textures"
and "Whole maps", and makes all that are missing or one at a time), never during play: an image model takes more
memory than play can spare (the owner's reason for keeping maps drawn, 2026-12-10).

- **Surfaces** (Q-301). A fixed list of the kinds of ground the packs draw, by level: on the world and region maps
  sea, shore, grassland, desert, forest, hills, mountain, tundra, town land, volcanic, swamp and lake; on a town's map
  its ground and plazas; in a room or site its seven floors, its walls and the ground outside. One target each in the
  world's art style (`surface:{style}:{name}`), painted 512 pixels square as a seamless texture. The drawing fills the
  shape with it as an SVG pattern that repeats the picture four times, mirrored, so every edge meets its own
  reflection and a texture that does not tile cleanly still shows no seam. The paint covers the drawn tone at 85%,
  so the pack's colours hold a half-painted map together, and the drawing's edges, relief, shadows, wear and room
  darkness all lie over it as before (`web/src/features/rpg/mapArt/mapPaint.tsx`).
- **Backdrops** (Q-302). The world map and each region map, painted whole. The World Forge renders the map as play
  draws it, its land alone (no roads, places, names or vignette: `mapArt/mapGuide.tsx`), uploads it as an image
  reference, and the image model paints over it (Flux Klein, image to image), keeping every coast, forest, mountain
  and river where the guide put them. Play lays the backdrop over the map's bounds in place of the drawn land and its
  symbols, under the drawn roads, places and names. A backdrop is fitted to the terrain it was painted from: its key
  carries an FNV-1a fingerprint of the map's terrain rows (`backdrop:{map_id}:{terrain_key}`), computed alike by the
  engine and the web, so when the atlas changes the terrain the backdrop is out of date in the World Forge and play
  finds none and draws the land again. Its size follows the map's shape, 1024 pixels on the longer side.
- **Nothing else is painted** (Q-303): buildings, furniture, figures and markers stay drawn, so they keep their
  places, their light and their reading at every zoom.

Play reads both from `GET /api/rpg/sessions/{id}/images`, with the people, creatures and items. The world's own
image list, its status count and what publication binds leave map paint out (`WORLD_OWN_TARGETS`); paint for a map
the world no longer has, or in a style it no longer draws, is no longer offered.

## Out of scope

- Moving the hero by clicking on the town or interior map outside a fight (the hero's square in a drawn room follows
  the talk; in a fight, moves are the grid's, on the same layout: "One layout", above).
- Painted buildings, furniture, figures or markers (Q-303). The authored world-map image stays available where a
  world has one.
