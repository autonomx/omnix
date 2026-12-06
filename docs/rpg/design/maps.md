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
  floor wears the same way every time (seeded by the map). What lies on furniture (cups, books, a stall's fruit) is
  the picture's detail, seeded by the piece; the furniture itself is only ever the engine's. On world and region
  maps, forest, hills, mountains and city cast a shadow, and the edges darken. No blur on those (they are large and
  panned); the room's few blurs are its own, per drawing.

## The four levels

| Level | Map id | What is on it | Built from |
|-------|--------|---------------|------------|
| World | `world:generated:atlas` | Each region as a land with its terrain, the sea, the roads between regions, region names | The atlas's region positions and terrain; the world graph's routes |
| Region | `region:generated:{region}` (as today) | Terrain (hills, forest, water, coast), towns and sites at their places, roads that follow the land | The atlas's terrain and place hints, seeded noise; the graph's routes |
| Town | `settlement:generated:{place}` (as today) | Streets and buildings; the world's own places in the town are buildings in it | The settlement assembler, with the atlas's buildings placed on its lots |
| Interior | `interior:generated:{place}` | Rooms, doors and furniture by the building's role | A new interior assembler, or the place's authored grid when it has one |

Parents link up (interior → town → region → world); a map object's `child_map_id` links down. Sites (ruins,
groves, passes) are markers on their region map; their tactical grids stay where they are today.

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
  Its role is read from its name first (a night market whose lore mentions a shrine is a market). A venue's own
  rooms (`{venue}:interior` and anything under it, `map_atlas.venue_of_part`) are inside it, in a derived or a
  checked atlas alike: a hero there is in the venue, whose map opens. Its outskirts, or a place whose id merely
  extends the venue's, stand on their own.
- Places the world puts in no region (an opening's added rooms and edges) stand in the region of the place they
  are named after, else of the place their road leads from (`map_drawn.housed_graph`), not in a region of their own.
  The play screen's map card draws the map of where the hero stands, small (`RpgMapThumbnail.tsx`: the last map of
  `/map-chain`, with the hero's marker); a campaign without drawn maps keeps the card's label.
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
there); after that, or when ready, the place is settled. A claim a stopped process left is taken again after 10 minutes. Designs are presentation, outside the
campaign document, so turns and replay never read them. The model's output is a proposal: the layout, reachability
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
- Where: each person has a spot of their own on the room's open floor (a floor code, under no furniture, not the
  doorway), picked from the room and their id; each turn they stand within `DRIFT` (2) squares of it, picked from the
  simulation's tick.
- The hero: beside the one they are talking to (`runtime_state.dialogue_focus`, while that person is here), on the
  open square next to them nearest the door; that person keeps their spot while the talk goes on. Away from talk the
  hero is at the door.

Tests: `test_drawn_maps.py` (open floor, the door, beside the one talked to, moving about a spot, nothing stored)
and `RpgMapThumbnail.test.tsx`. Open: people do not walk with a purpose (to the counter, out of the door); a person
who comes or goes simply appears or is gone.

## Out of scope

- Sites' own drawn maps (their tactical grids stay as they are).
- Moving the hero by clicking on the town or interior map (walking inside a place stays the tactical grid's; the
  hero's place in a drawn room follows the talk, above).
- Image backgrounds for these levels; the authored world-map image stays available where a world has one.
