# Finds and old stories: letters to read, rooms left behind, and what happened here

**Status:** built, all five steps, 2026-12-24, on branch `rpg-finds`, on `main` the same day (document
version 82, 76 on the branch; world bundles version 8, 6 on the branch; intent prompt 68). Where the code
differs from the text, and what was measured, is in section 16. The text is the twelfth draft of the plan, after an
outside review and ten rounds by a Claude reviewer ([finds-and-old-stories-reviews.md](finds-and-old-stories-reviews.md)),
checked against `main` at document version 75 by reading the code. Questions Q-1035 to Q-1041 and Q-1069 to Q-1072 (section
12) were decided by the owner on 2026-12-24, all as recommended.

The owner asked for it on 2026-12-23: "Investigation outside quests: old letters or abandoned rooms. Deep quests leaves
room for this." [deep-quests.md](deep-quests.md), section 10, kept spots and things free of any quest for this purpose.

**The heart of it: the world has things to find out that nobody asked the hero to find out.** A bricked-up room with a
child's bed in it. A letter that was never posted. The name scratched off the ferry's bell. A player who looks gets a
piece; one who keeps looking gets the story; and sometimes someone alive still wants to hear it. No quest marker says
it is there, and nothing is lost by walking past.

Code decides what a piece is, where it lies, when the pieces are enough and what follows. The author or World Forge
writes the words before play. The model tells what was found and never adds a piece.

There are three parts, each useful without the next:

- **A. Things that can be read** (section 3): letters, diaries, notices, inscriptions.
- **B. Old stories** (section 4): two to five pieces that together say what happened.
- **C. What comes of knowing** (section 5): somebody to tell, a hidden place, a fact, a quest.

Every number is a first value for the playthrough suite to tune, unless a question says otherwise.

## 0. Why: what the engine has today

| What | Where | What it doesn't do |
|---|---|---|
| Spots: somewhere to search in a place, with a first sight and things in it, unseen until searched | `rules/quest/spots.py` | They belong to the world already, but only a quest's clue gives a reason to have one |
| Searching a spot, looking round, looking closely at a thing | `rules/quest/searching.py` | `_sources` reads only the clues of quests' layers. `look_closely` returns nothing for a thing without the `clue` mark |
| One way of saying that nothing was found | `spots.NOTHING`, `keeps_spots` | Only in a place with spots. Elsewhere a search says one of three other things (`rules/checks.py`, `exploration.py`), and nothing a place itself shows can be found there |
| Things in the pack and on the ground | `world_items`, the item rows | **Nothing can be read.** No item has a text. A "Sealed letter" is a name and a description |
| Hidden places | `exploration.hidden_here`, `SiteFound` | Only those invented in play: it reads their roads from the campaign's lore layer. A hidden place in an authored world would never be found, its bundle's loader drops the mark, and several readers of the places don't ask about it (section 4.4) |
| What people know and when they say it | the world's `knowledge` facts, `rules/dialogue/plan.py`, `KnowledgeShared` | A quest's clue can hang on a fact (`quest/layer_steps.py`); nothing else can |
| What the hero knows of the world's entries | `rules/hero_knowledge.py`, `EntryMet` | Met by going, meeting, hearing; never by reading |
| Facts and what they change: a price, a place, a person's standing, a quest that opens | `rules/consequences.py`, `FactSet` | Set by quests' endings and decisions; a find could set one just as well |
| What nobody may be told | `quest/record.unshown`, `quest/layers.withheld_lines` | Know people's secrets and a quest's answers. Small talk, life stories and quests written in play are compared with them; the narrator and people's answers are not |
| Who owns a place or a thing, trespass and theft | `rules/crime/` | Right as they are: see section 6 |

## 1. What the player sees

The examples are not content of any bundle.

> **You:** I look through the desk.
> *Search · 15 against 13.* The drawers are empty but for a letter, folded small and never sealed.

> **You:** I read it.
> *"Marta, the boat goes on the ninth whether he agrees or not. Bring only what you can carry. E."*

> *(In the journal, under Old stories:)* **The house on Quay Street.** A letter about a boat on the ninth.

Later, in the churchyard, an old stone by the wall. *(Read)* *Edric Vane, drowned on the ninth of Thaw.* And then, from
what the hero now holds:

> **What happened here.** Marta Vane never left. She waited on the quay for a boat that had gone down in the night, and
> she kept the room as it was.

> The ferryman's wife is a Vane. *(Tell her about the house on Quay Street)*

## 2. Principles

1. **Nobody announces it.** No marker, no count, no hint that there is something in a room. A search that finds nothing
   says so in one sentence everywhere, `spots.NOTHING`: with spots or without, a poor roll or an empty place.
2. **Each piece is worth reading alone.** A player who finds one of three has read something good, not a fragment of a
   receipt.
3. **It can't go wrong.** An old story has no deadline, no failure and no wrong answer, and nothing that happens in
   play puts it out of reach for good (section 4.1). It may have to wait. It is not a small quest.
4. **Never needed.** No quest, road or power may depend on an old story.
5. **The dead stay consistent.** What a story says happened is part of the world's canon, checked before play against
   the people, places and dates it names.
6. **Text that isn't read isn't sent.** Until the hero reads a letter, neither the player's screen nor any prompt has
   its words. Section 8 makes this a rule of the code, with a test over the whole suite. It is also the only thing that
   keeps the narrator from telling: a model can't copy what it was never given.
7. **Finding is not reading.** Seeing a letter, taking it and reading it are three different things.

## 3. Part A: things that can be read

### 3.1 The texts, kept apart

A world has a section of its own, `texts`: `{<text id>: {form, text}}`. A text is at most 600 characters. Its `form`
(letter, diary, notice, ledger, inscription, recording) is what the screen draws. **Nothing else holds the words.** Two
kinds of row point to them:

- **A thing** carries `reads: <text id>`, and the mark a quest's thing carries today (`clue`, its lasting key). So it
  keeps its key when it is dropped, put away or picked up, never merges with another letter, and isn't lost in a
  defeat, all by rules that exist. **Sold, given away or destroyed, it is gone**, as a quest's thing is: the row is
  taken out of the campaign (`ItemRemoved`), and nobody has it to sell back.
- **A place** carries `inscriptions`: rows of an id, a `name` that is visible to anybody there ("the old stone by the
  wall"), and `reads`. A gravestone, a plaque, a wall.

The text id itself isn't sent either, since a name can tell. Every row that goes to the player or a prompt says only
that the thing can be read. That is no secret: a letter looks like a letter. Its name and description are, like any
thing's, visible before reading, so a check refuses one that gives its text away.

### 3.2 Reading is a close look

There is no new act. `look_closely` is extended to things that have a text and not only a clue. An **inscription** has
a branch of its own beside it in the turn's `_look_closer`, since it is neither in the pack nor on the ground: its id
is a target of the scene and stands in the view of what is here, by its `name`, in any place the hero is in. "Read the
letter", "what does it say" and "look closely at the letter" are the same reading. It needs no check and takes what a
close look takes, **ten minutes**.

| What is looked at | What the hero gets |
|---|---|
| A thing with nothing more to it | Its appearance, as today |
| A thing that can be read | Its text, exactly |
| A quest's clue | The quest's rules, unchanged |
| Both a clue and a text | The clue first, then the text |
| Already read | The text again; nothing is recorded twice. For an inscription this is read from `finds.read`, as no thing carries the mark of having been looked at |
| A thing that is itself a piece, with no text: a child's shoe | The piece's line (section 4.2) |

- **Where it lies.** A letter on a desk can be read without taking it. A letter in a spot has to be found first.
- **Read once, kept.** The journal has every text the hero read, as it was, at no cost in time, even when the thing is
  sold or lost.
- **Sold or given away unread, it stays unread.** Its words appear nowhere, now or later (Q-1071). The screen says
  before such a sale that the letter hasn't been read.
- Most readable things belong to no story. A notice about a lost goat is a good thing to find on a wall.

## 4. Part B: old stories

### 4.1 What one is

```json
{"id": "quay_street", "name": "The house on Quay Street",
 "truth": "Marta Vane waited for a boat that had gone down in the night.",
 "about": ["loc:quay_house", "npc:edda_vane"],
 "pieces": [
   {"id": "letter", "sources": [{"kind": "thing", "id": "thing:unposted_letter"}],
    "log": "A letter about a boat on the ninth."},
   {"id": "stone", "sources": [{"kind": "inscription", "id": "inscription:vane_stone"},
                               {"kind": "person", "id": "npc:sexton", "fact": "fact:edric_drowned"}],
    "log": "Edric Vane drowned on the ninth."},
   {"id": "room", "sources": [{"kind": "spot", "id": "spot:back_room"}],
    "line": "A bed made up, a bag packed, forty years of dust.", "log": "A room kept as it was."}],
 "enough": [["letter", "stone"], ["room", "stone"]],
 "told": "Marta Vane never left. She waited on the quay for a boat that had gone down in the night…",
 "comes_of_it": []}
```

- **Pieces:** two to five. Each has one or more `sources`, with the same names as a clue's sources: `kind`, `id` and,
  for a place, `way`. A piece whose words are a text has no `line` of its own.
- **Each source gives the whole piece by itself**, in its own way and its own words: the letter, or what the sexton says
  of it. The hero needs one of them, so whatever a set shows, it shows with any source of each piece. A thing that is
  part of a story is named by one of these before the story says what it was: the wall of the keep and Captain Bryn both
  speak of the sword that Hanne Orr was given.
- **Enough:** one or more sets of pieces that give the story away. Holding any one of them is enough. So everything
  `told` claims must be shown by **every** set by itself: what only one set shows can't be told. An extra piece that
  only colours the story belongs to no set.
- **It can't be put out of reach for good.** At least one `enough` set, the **standing set**, must rest on sources that
  stay where they are (`spot`, `place`, `inscription`), found without breaking the law and by searches that can be
  tried again. So a letter sold unread or a witness who died costs the player a way and not the story. Three things
  can still touch what stays:

  | What | Rule |
  |---|---|
  | Somebody who minds a quest puts a spot away (`destroy`, which marks it `gone` for good) | A check refuses a `destroy` move whose `takes` is any piece's source, or a spot with such a thing lying in it: whatever marked thing lies there goes with the spot. Only an author's quest can do this; one written in play may warn, offer or threaten and no more (`written.MOVES`) |
  | A fire or a siege shuts the building (`rules/places`) | The story waits (Q-1072). It goes on when the place is mended, or falls to a ruin, which is open ground. A check refuses `no_repair` on a place a standing set uses, since that could last for good. A hidden place can't have it: it has no row in `place_works` (section 4.4) |
  | A ruin | Its spots and inscriptions stay and can be searched. Only what the hero had built is ever cleared away |

- Pieces of one story are in at most three places, all in one region. It is an afternoon, not a campaign. A place's
  inside (`…:interior`), which has no region of its own, counts as being in its place's region.

### 4.2 Finding a piece

| Source | The piece is found when | Not yet when |
|---|---|---|
| `spot` | The spot is searched with success | |
| `place`, way `notice` | The hero **notices** there with success ("I look and listen"), as for a clue. A search that names no spot never finds one. `look_around` is reached only in a place that keeps spots, so a check refuses this source where there is none | |
| `inscription` | It is **read** | It is noticed, or stood beside |
| `thing` with a text | It is **read** | It is seen, or taken |
| `thing` without one | It is looked at closely | It is seen, or taken |
| `person`, with `fact` | That fact comes to the hero: told freely, on trust, for a price, or overheard | The person is met |

Showing the carving on a wall and being able to read it are different: a `place` source says what is noticed there, an
`inscription` has words and must be read.

- **Searching.** `searching._sources` yields the pieces after the quests' clues. A piece needs no question to be open;
  it is there from the first day. The search, the check, the bands and the silence are a clue's.
- **People.** The `fact` is an ordinary fact in the world's `knowledge`, with its own rule for when it is shared.
  Several people may know it: each is a source. The piece is judged from the campaign's own record of what each person
  has let the hero know (`dialogue.known_facts`), not from the change that wrote it. So it doesn't matter how or in
  which turn it came. Nothing new decides what a person says.
- **Both a clue and a piece in one spot:** both are shown, the clue first. A piece never answers a quest's question,
  and a check before play refuses a story whose `truth` or pieces give away a layer's answer.
- A piece is found once, by whichever source comes first. Another source of it, searched or looked at later, shows the
  piece's `log` again, as `search_spot` does for a clue already found, and never a line of its own. Nothing is recorded.
  A text can still be read there, since reading is its own record.

### 4.3 When it is enough

The turn on which the hero first holds an `enough` set ends with **what happened here**: the author's `told`, told by
the narrator in that scene's voice. The screen shows `told` itself as well, word for word in the journal. The hero
doesn't have to say the answer (Q-1035): nobody asked, so there is nobody to answer. It happens once, whichever set was
completed and however many are completed later. Pieces found after that add a line to the journal.

**When in the turn.** Searching and reading record their own pieces as they happen. One step, `finds_turn`, then runs
among the turn's consequences (`session/turn/consequences.py`), **after `story_turn` and before `turn_facts`**: it
records the pieces that people's facts give, judges every story, and says what comes of one that is known. A fact
it sets there is followed the same turn by `facts_lead_on`, so its quest opens then. Talk overheard in passing
(`conversations`) comes much later in that list; a piece in it is recorded at the next turn's `finds_turn`, which reads
the record. That is the one delay, and it is accepted.

The same list also runs with `player` false: for the time that passed while the player was away, and for turns that did
nothing in the world. `finds_turn` does nothing then, so a story is never told outside a scene. What people let the
hero know stays on record, and the next turn in the world finds it.

### 4.4 Rooms left behind

An abandoned room is an ordinary place with spots. `left_by` says who had it: a person living or dead, or only a name.
**It is history, and gives nobody any right**; whose the room is now is said by its owner (section 6).

How it is reached is one of the ways that exist:

| Way in | How the author writes it | What happens in play |
|---|---|---|
| An open door | An ordinary place and road | Nothing special |
| A lock | `access` and a lock on the place | Shut until opened by a key, a pick or force (`rules/crime/places.py`, `locks.py`). The place itself is on the map |
| A key | A thing whose `opens` names the place | As above. The key may lie anywhere, a spot too |
| Hidden | `hidden: true`, a `difficulty` and `roads` on the place | Found by exploring where a road of its comes out |
| Hidden, and told of by a story | The same, and a `knows` row (section 5) | Found when the story is known, without a roll |

**Hidden places need a small extension.** `hidden_here` and the reducer of `SiteFound` read a hidden place's roads from
the lore layer, which has only what was invented in play. They read the place's own authored `roads` as well. Until it
is found it has no exit from anywhere, and it is on no map, in no list of places and in no prompt; `SiteFound` then
joins the roads and it is a place like another. A check refuses an authored hidden place that has no `roads`, or that
anything else already leads to, and one where an opening starts.

**A room behind a hidden room** is itself `hidden`, and its `roads` name only the first. It is found by exploring from
there. No story can make it known (`knows`): its road would name the first room. A hidden place's own inside
(`…:interior`) is such a room, and a check refuses one that isn't marked: the loader would give it a road.

**This isn't so today, and step 2 has to make it so,** in three parts.

**The loader keeps the marks:** `hidden`, `difficulty`, `roads`, `inscriptions` and `left_by`. Two functions copy a
fixed list of a place's keys and drop them: `lore_sections.lore_location_rows`, where a place is filled in from its
lore entry (`_PLACE_CHOICES` and the keys named there), and `published_world_setup.py`. A mark written in the topology
passes through `published_locations` as it is.

**No road is made for it.** The loader leaves no place unreached: `joined_routes` gives each one a road from its
region's capital, and in a world that names no roads `lore_routes` joins every place of a region to every other. A
hidden room would be in the hero's exits from the first turn. So:

- both functions leave out every hidden place, `joined_routes` in its loop over rooms (`…:interior`) as well as in its
  main one;
- **a hidden place's `roads` are never a road of the place they name.** The house a hidden room opens from is joined as
  if the room weren't there: from its region's capital, or to every place of its region, as any other;
- World Forge's `place_connections.completed_connections`, which adds connections until every place is joined, passes
  hidden places by. Otherwise it would give one the author's road that the check then refuses;
- the check that nothing else leads there reads the author's own roads (the topology's and the exits written), never
  what `published_routes` returns, which three checks and World Forge's travel also use;
- World Forge's check that every place can be reached (`spatial_graph_disconnected`) counts a hidden place as joined
  by its own `roads`;
- `SiteFound` alone joins them in play.

**Nobody names it.** These readers of the places do today:

| Reader | What it would do with a hidden place |
|---|---|
| The drawn maps, `DrawnMaps` and the older ones used when drawing fails (`map_repository_for_session`) | Put its building, with its name, in the definition the browser gets. Only the overlay leaves it out, and the screen shows everything while the overlay isn't there yet |
| `game_master/direction_call.py`, `area_call.py` | Send its name and description to the game master |
| `session/turn/scene.py`, the targets of a line | Let the player name it, and answer |
| `session/turn/travel.py`, `way_told` | Say "No road you know leads from here to …", which gives it away |
| `narration/game_master/wayside_call.py` | Send it, with its text, to the model that casts a region's cards |
| `undertakings/kinds/burgle.py`, `rules/pressures.py` | Pick it as the scene of a crime or a hunt |
| `rules/meeting_places.py`, `rules/economy/market_trade.py` | Could take it for a settlement's meeting place or the way to its market |
| `rules/quest/spots.shown_ground`, which `player_view` sends | Put its id and what lies openly in it in the player's payload from the first turn. The screen doesn't show it today |
| `rpg_map_routes._map_politics` | List it by its id among the governed places, with its region's ruler. It reads the world's places, not the graph the maps are made from |
| `rules/dialogue/quests_told.py`, a quest to defeat a creature without steps | Give its name in a person's prompt as where to go. The places no road reaches come last there, so only where fewer than two others are wild |
| `genesis/worlds/published_canon_projection.py` | List it in the campaign's lore, which the player can open from the first turn, with a page and an entry marked as known at the start |
| `published_places._npc_homes` | Give somebody a home there because their role or life story names it |
| `published_world_setup.creator_setup` | Keep a second list of every place, for the turn's engine. The player's view leaves it out, and none of the readers found puts it in a prompt; it is left out here too, and the test of section 8 watches it |

**The maps treat it as they treat a house raised in play.** Every town's drawing follows from the ids of all the
world's places **and roads** (`map_settlement_assembler._mixed_seed`), so one new road deals the houses of every town
anew. Raised places escape that: the maps are drawn as if there were none (`map_raised.base_graph`), and they are laid
on top. A hidden place does the same, before the find and after it.

- **Before,** it is in no map at all. `world_graph_source` leaves it out, and so do the two lists of places with a grid
  of their own (`_own_grids`, `authored_map_ids`). The town's map, the region's, the older maps and the overlay (all but
  its politics, see the table) are made from these, so nothing has to be hidden from a finished map. Asking for its
  inside answers as for a map that doesn't exist (404), not as for one not visited (403).
- **After,** its node in the graph carries the mark `found`, with its place in the list `exploration.found`.
  `base_graph` leaves out a found place and its roads as it does a raised one. Whatever gives a world's place its
  region or its town (`housed_graph`, `_region_definition`, `_own_positions`, `_window_members`) works on that base
  graph. No other house, gate, road or window of a region moves, in its town or in any other.
- **What it is** follows from where it is. Its words never decide whether it is a building or a site: "a bed from
  when this was a village" would make a town of it by `_derived_kind`. It is never a town. The place that **the first
  of its `roads`** leads to decides, in the author's order:
  - If that place is a town, a building in one, or a place found before in one, and is in the same region, and the
    road takes at most `BUILDING_ROUTE_MINUTES` (15; a road without a time counts as that, as today), the hidden place
    is a **building in that town**. Its role is read from its name, else it is a `house`.
  - In a district of a city that has no town of its own, it is a venue there, as a raised place is (`with_raised`),
    with its role read from its name. Its site follows from the role (`_role_site`), or a venue whose words speak of a
    port or a mine would be drawn as open ground (`AtlasPlace.ground`). A venue's own inside (`…:interior`) stays a
    part of that venue (`_without_venue_parts`).
  - Anywhere else it is a **site** near that place: its kind from its words as today, else a landmark. A cave outside
    the walls gets the road it would have, "an hour", and is no building in the town.
  - A row in the stored atlas gives **at most its role, its setting and, for a site, its site**, never its kind or its
    town. Such a row needn't be anybody's choice: `checked_atlas` writes one for every place, derived from its words
    where the model says nothing. The function reads the row from the atlas's document, since `checked_atlas` drops
    the rows of places the graph doesn't have, and takes only values of the closed lists. The atlas of the others is
    the base graph's.
- **The atlas is made without it.** World Forge's wizard and the Maps panel propose a world's atlas from
  `map_atlas_authoring._campaign_graph`. It leaves hidden places out as `world_graph_source` does, so they are in
  neither the digest the model gets, nor the plan derived, nor the proposal.
- **One function says it**, beside `with_raised` in `world/map_raised.py`, for the maps, the preview and the launch.
- **Where it stands.** A building in a town takes a lot after all others: the raised, the open works, the world's own.
  It is a free lot of its role if there is one, else any, else it is in the list beside the map. Its lot counts as a
  raised one does (`Lots.raised`), or `map_people` would count another number of houses and move everybody's marker.
  On a region's map a site stands near the place its road leads to, and its road is drawn after the world's own. A
  building's point is its town's. So a place whose road leads to a building, or to a place found before, is placed by
  that one's town or point; today's `beside` and `raised_anchors` find neither.
- **In which order.** Raised places are numbered by one count for the whole campaign (`places_book.next_id`). A found
  place notes how far that count was at the find (`found_after`, written by `SiteFound`). It is laid after the places
  raised up to then and before the next; several found in between go by their place in `exploration.found`. So a later
  one moves no earlier one, also on the same day. Their roads are drawn in the same order.
- **On the turn's own map** (`raised_anchors`), where a raised place stands beside another by its number, a found one
  goes by its own number at another distance, so that the two never share a point.
- **Its ground.** A launch writes each place's land once (`beginning.ground_places`): its region's terrain, its
  setting, its town. It reads the world's roads, and would leave a hidden room without a town: no law there, no
  market, and wild country about it. So the launch lays the hidden places by the function above as if all were found,
  in the order of their ids, but one behind another after that one. A room behind a house in a town is that town's,
  and so is a theft in it, whatever row the atlas has for it.
- **It gets that ground when it is found, not before.** The launch keeps it in a field of its own (`land_found`), and
  `SiteFound` makes it the place's `land`. Whatever asks for a town's places or buildings goes by `land`
  (`word/travel.places_of`, `condition.buildings_of`). With `land` written at the start, a siege could burn the "Old
  Chapel" nobody has found, and the news would name it in the street; a newcomer could be laid ill in it, and a town's
  real chapel would no longer be its last. Without it, nothing harms the room, nobody is put in it, no market or craft
  draws on a hidden mine and no count includes it, and none of these functions needs to know why.
  - **Where creatures live is worked out with the hidden places,** as it is today, once at launch and for good
    (`ecology.kind_habitats`). So `ecology._land` reads `land_found` where a place has no `land`, and with it
    `terrain_of`, `site_kind_of` and `region_land`. Otherwise a beast whose only cave is the hidden one would count as
    homeless and be given the region's open fields, and a bricked-up room would make a city region a ruin. It tells
    the player nothing: `whereabouts` names known places only.
  - The danger bands read `land_found` as well, by a line of their own: `derived_bands` counts hidden places on
    purpose, and one without a settlement counts as wild, which would make a city's district so.
  - Places the game master invents keep their `land` as today: it never names a settlement.
  - An author's own `yields` for a hidden mine don't go by `land` (`crafts/stands._rich`), so `borne` passes over
    hidden places itself.
- **It changes nobody else's ground.** The land of the open places is written first, from the atlas without the hidden
  ones. A district is one by its open venues alone (`unit_at`): a hidden venue makes none, and has no settlement where
  there is none, as its open neighbours have none.
- **After the find** it is a building or a site like any other. It may burn, and a story with a piece in it then waits
  (section 4.1).
- **Its plot** can be built on until the find, as nothing shows there. After it, it is a named building and isn't
  offered.
- **Two small moves are left:** a building work that is given up frees its lot, and so does a raised building that is
  taken down. A place laid after it, raised or found, could then go there.
- **A town's map opens** once the hero knows a building in it (`DrawnMaps.refusal`), as it does today. So a room found
  from afar opens its town's: they know where in it to go.
- **For the author,** the preview shows hidden places as if all were found, in the order of their ids, as the launch
  lays them. It adds them itself, with their roads and the mark `found`, to the graph from `_campaign_graph`, which no
  longer has them. World Forge peoples its towns by the maps without them.
- **A region** must have an open place besides, or its map would have nothing before the find. A check refuses it.
- **A hidden town** isn't possible. A check refuses services on a hidden place, a settlement's tags and the map level
  `settlement`: the older maps would make a town of any of these. A row of kind `town` in the atlas is no error, only
  passed over.

The same rule covers the places invented in play, which are in the maps' definitions today although they are hidden. A
running campaign that has one gets its towns drawn anew once, as happens today with every place that is invented.

**The lore has it from the find on, in the author's words.** Until then the projection makes neither page nor entry for
a hidden place. A world written as lore brings its own, and the projection passes those through as they are: there it
takes out whatever is about that place alone, its entry and its pages, and its rows among the facts, the retrieval
cards, the relationships, the indexes, the story threads and what is marked as discovered.

A found place without an entry would be worse than none: entering a place calls `ensure_turn_scene_lore`, which has the
model write an entry where there is none, or falls back on "a lived-in settlement" with a history and residents. A
bricked-up room would get neighbours. So every place in `exploration.found` that the world's author wrote gets the
author's page and entry, as an open place has them from the start: its name, region and description, marked as the
published world's (`canon_source`) and as known. Then nothing is written for it. One function makes them from the
campaign's own row of the place and adds them where a campaign's lore is put together, before anything is generated
for a scene, with a database and without. They are not put into the projected world that is kept for every campaign
of a revision. A place needs a description for this, so a check asks for one.

They join **on the world's side**: into a copy of the projected world, before the campaign's own lore is merged over it
(`_merge_published_world_canon`), where the campaign's rows win. A page the player had written anew would otherwise be
undone at the next load.

**Secrets are taken out while the whole canon is there to name them,** in both directions:

- **All the secrets** are those the canon holds and those written on a place's own row in the topology, which isn't
  part of the canon and which `public_canon` doesn't read today. Both are gathered, here and in the next two points.
- The projection takes a hidden place's own rows out only **after** `public_canon` has run, at each of the two places
  where it does. Taken out before, the place's secrets would no longer be known as secrets, and a sentence elsewhere
  that tells one would stay in the lore from the first turn.
- The hidden place's name and description in the campaign's row are cleaned once, at launch, of all the secrets, its
  own included (`without_secrets` with `secrets_held`). Today only a description filled in from the lore
  entry is, not one written on the place itself. The entry made at the find is then clean, and nothing has to be
  compared at a load. A place whose name holds a secret, or whose description is empty after this, is refused by a
  check before play.
- For a found place the maps read that cleaned row too. Today the revision's words win over the campaign's there
  (`map_drawn.campaign_lore`), and a model designs a building's inside from them.

**The author's other words.** A name or description that anybody can read may not name a hidden place either: another
place's, a person's public life, whatever remains of the lore. A check refuses it. It looks for the full name as whole
words, and tells the author to choose a more particular name than "Cellar" where that hits too much. A **letter** may
name the room. That is a clue, and whoever reads it and asks the way is answered as for any unknown place. The check
also refuses a home, a routine, an offer or a quest's step or clue in a hidden place, since `quests_told` and
`routines.whereabouts` would say where that is. The same goes for the other rows that put a person there, send the hero
there or give the place a state: section 10 has the whole list. A row of `place_works` would tell the hero of the ruin
on the first day (`authored.opening`): that a room lies in ruins is said in its description. A creed's hidden chapel
would pass the check as if it stood alone, and from the find on compete with the town's own
(`belief/world.primary_place`). A court, a jail and a group's place would draw people to it.

What a hidden place **may** have is what matters only to somebody standing in it: things and spots, inscriptions,
`left_by`, an owner, a lock or `access`, wards, `yields` and `finds`.

**A person may know of the room.** "They bricked up the back room after the fire" is the best way to hear of one. Such a
fact (`KnowledgeFact`) is treated as a letter is, under the rules facts already have: it is in nobody's prompt but its
own person's, where those rules let it in, and the name is free elsewhere from the turn the hero is told. Being told
doesn't find the room.

`rules/places/standing.py` reads places too, but follows roads, and so does what the screen offers as a next step
(`suggestions._exits`). Without a road neither comes to one. One function says whether a place is still hidden, and all
of the table ask it. This list is from a search and isn't known to be whole, so step 2 starts by going through every
reader of the world's `locations` **and every caller of `published_locations` and `lore_location_rows`**, which read
the world before it is a campaign's. Those that go by a place's `land` need nothing before the find. A hidden
place's name and description are marked in the test of section 8 as a story's words are.

**After the find, nobody moves in.** `population_unit.unit_at` passes over places that are hidden and places raised in
play, so that nobody is made to live or work there. A place of the author's that was found is neither, and a town first
visited after the find would get residents in the bricked-up room. It is passed over as a raised one is, and asked
about itself it answers with its town's people. The same goes for three more that would put a found room to use:
`staples.settlements` (a district's stall), `sick.bed_of` (the bed of somebody who moved to the town is its first
place by id) and `serving.kinds_in`, which would take a found "Old Chapel" by its name for a place of worship that
serves the town, and no longer spare the real one as the last. Step 2 goes through the callers of `places_of` and
`buildings_of` for more of this kind.

**Found from afar, it is on the map.** A last letter may be read at an inn across the city. The map today knows only
the places the hero has been, the ways out of where they stand, and their own works (`world_graph_source`). It
also takes the places in `exploration.found`, which `SiteFound` fills and nothing reads for the map. The roads of a
found room lead to places the hero may never have seen; those stay unknown, and asking the way answers as for any
place.

## 5. Part C: what comes of knowing

`comes_of_it` holds at most three rows, and may be empty: many stories are only that.

| Row | What it does | By |
|---|---|---|
| `tell` | A person it matters to can be told (section 5.1) | `StoryTold`, `RegardChanged`, `FactSet` |
| `knows` | An entry of the world the hero now has heard of: a person, a group, a creature, a place. A place still hidden is found as well, wherever the hero is | `EntryMet` of the kind `heard_of`, which never lowers what is known; for a place that is still hidden, `SiteFound` before it, with its `told` left empty: the story's `told` says it |
| `fact` | A fact, and whatever its author hangs on it: a price, somebody's standing, a quest that opens | `FactSet` |
| `recognized` | A thing in the story is known for what it is: it gets the author's other name and description (Q-1069) | `ThingRecognized` |

Among the three, `tell` and `knows` may each stand more than once, `fact` and `recognized` only once.

`recognized` changes nothing but those two. In particular it isn't a reward: nobody hands the thing over, and the
hero gets nothing they didn't have. It creates no thing, moves none, and leaves its owner, its price and its
powers as they were. The thing carries the mark of section 3.1, and is found by it as a quest's thing is
(`spots.thing`): in the pack, held by the law, lent to a companion, or lying in any place. So one the hero can't reach
at that moment is recognized all the same. If it is worn, the name on the hero's sheet, which is a copy
(`_show_worn`), changes too. One that was sold, given away or destroyed is no longer there: the row is left out, and
nothing says so. A place found some other way before the story was known is only heard of.

**Knowing the story is worth 20 experience, once** (Q-1038), as seeing a life story end is
(`life_stories/turns.ENDED_XP`). Single pieces and reading are worth none of their own. Coin comes only from a thing
found, at its price.

**A story may open one quest**, by a fact, through the rules for facts and quests that exist (Q-1040). The check counts
every fact the story can set, its `fact` row's and those of its `tell` rows: together they may open one quest at most.
A fact is set once, so the quest is offered once; pieces found later neither set it again nor pay anything. It is then
a quest like any other, with its own giver or none. The old story is closed, and the journal says that this quest came
from it.

### 5.1 Telling somebody

Nothing in the engine lets the hero tell a person a thing that matters to them, so this is a small act of its own and
not left to the narrator.

- **It is offered** when the hero knows the story, a `tell` row names a person who is present and awake, and that row
  isn't used. It is a topic of talk with that person (`dialogue/plan.speaker_topics`), as urging somebody on in what
  they want from life is today, and a button on their menu.
- **It happens** when the player presses the button, or says a line that is read as telling them this. Asking about it,
  hinting at it or mentioning the name isn't telling. Code checks the reading against the offer.
- **It gives**, once: the author's `line` of how they take it, a move of their regard from −15 to +15, a memory of it,
  and a fact if the row has one.
- **In disguise:** the regard goes to whoever they take the hero for, by the rule for every change to a person
  (`rules/intrigue/as_seen.py`). The row is used either way.
- **Not to everybody.** With a person no row names it is talk, and changes nothing (Q-1070).
- Giving that person a thing that is one of the story's pieces is an ordinary gift. It isn't telling.
- If the person has died, the row can't be used, and nothing says so.
- **What they say of their own must be theirs already.** A relative, a debt or a memory that ties them to the story
  stands in their own row, among their kin or among what they know, before their `line` may speak of it. A story
  doesn't invent a brother for somebody so that they have a reason to care.

## 6. Whose it is

**What a story says of the past gives nobody a claim today.** `left_by` and `truth` are history. Whose a thing or a
room is now is what the crime rules read already: the spot's `owner`, then the place's `owner_id`, then who lives or
works there (`spots.owner_of_thing`, `crime/places.owner_of`).

- In a living person's room, reading a letter where it lies is no theft. Being there uninvited is trespass, taking the
  letter is stealing. A person who inherited the room is such an owner, named by the author.
- A room with no owner, nobody living there and nobody working there is nobody's by those same rules, and so is what
  lies in it. That is the author's to say, by leaving the owner out. A check lists every room with `left_by` and no
  owner for the author to confirm.
- **People who die during play** aren't this plan's: the family rules settle their estate (`estate_heirs_of`,
  `EstateSettled`), and with no heir it goes to the treasury. Today that moves coin and stalls, not rooms and things.
  This plan neither changes that nor builds on it (Q-1041).

## 7. State it changes

- **In the world's row:** `texts` and `old_stories` (the world model), `reads` on things, `inscriptions`, `left_by`
  and, for a hidden place, `roads` on places. None of it changes in play.
- **On a hidden place in the campaign's own copy:** `land_found`, its ground, written by the launch. The find makes it
  the place's `land`, takes the field away in the same write and notes `found_after` (section 4.4). A place invented in
  play has no `land_found` and keeps the `land` it has. One found before this has no `found_after` and counts as 0, the
  earliest.
- **In the campaign:** a new section `finds`: `{read: {<text id>: {minute, at}}, stories: {<id>: {pieces: {<id>:
  minute}, at: <place>, known_at, told: {<npc>: minute}, opened: <quest id>}}}`.

| Change | When |
|---|---|
| `SightSeen` (exists) | A thing was looked at closely. Not for an inscription, which its reducer would refuse |
| `SiteFound` (exists; new: its `found_after`, 0 for a change recorded without it, and that it moves `land_found` to `land` where there is one) | A hidden place is found, by exploring (`rules/exploration.py`), by a power (`rules/powers/finding.py`) or by a story |
| `TextRead` (text, from which thing or inscription, place) | A text is read for the first time |
| `PieceFound` (story, piece, source, place) | A piece is found |
| `StoryKnown` (story) | An `enough` set is held for the first time |
| `StoryTold` (story, person) | A `tell` row is used |
| `ThingRecognized` (thing's key, name, description) | A `recognized` row takes effect |

One turn can hold several, always in this order: `TextRead`, `PieceFound`, `StoryKnown`, what comes of it.
`rules/finds.py` owns them all. It is called by searching and by the close look for the first two, and by `finds_turn`
(section 4.3) for the pieces from people, `StoryKnown` and what comes of it.

Searching, reading and looking stay under the mechanics they have. **`tell_story` is the one new `PipelineMechanic`**,
since it is a new act. `MECHANIC_OWNERS`, `CHANGE_WRITES`, the system map and `rules-coverage.md` get their rows.

## 8. What is withheld, and what the narrator is told

**The rule:** until its moment, each of these is in **no payload to the player and no prompt to any model**. The second
column says when it may be shown. The third says when a model's own words stop being compared with it, which is
sometimes earlier: once the hero has a piece from the sexton, nobody need be kept from saying that Edric drowned, though
the stone is still unread and its text still isn't sent.

| What | Shown from | Compared until |
|---|---|---|
| A text that belongs to a piece | The hero reads it | That piece is found, by any source |
| Any other text | The hero reads it | The same |
| A piece's `log`, and the `line` of the source it was found by | The piece is found | The same |
| The lines of its other sources | Never. The piece was found another way (section 4.2) | The piece is found |
| A story's `name` | Its first piece is found: it heads the journal's entry | The same |
| Its `truth`, `told` and what comes of it | The story is known. `truth` itself is never shown | The same |

Two protections, which don't replace each other:

1. **The words aren't there.** `texts` and `old_stories` are read by `rules/finds.py` and nothing else. One function
   gives a text, and only when `finds.read` has it; one gives a story's card, with only what was found; one gives the
   words that are still to be compared with, and gives them only to the comparisons. Both sections
   stay out of the player's view, whose sections are a fixed list (`player_view.SIMULATION_VIEW`), and out of the
   context of every model call: scenes, talk, chatter, the game master's calls, undertakings and life stories. `reads`
   joins the keys no row is sent with (`spots._NOT_TOLD`). It must also be taken from the things' definitions and the
   places' inscriptions, which today's `spots.unmarked` doesn't recognize.
2. **What some models write is compared.** The words still in the third column join what small talk
   (`chatter.withheld`), life stories (`life_stories/brief.py`) and quests written in play (`quest/record.unshown`) are
   compared with, so one that hits on such a line by itself is refused. Two rules keep ordinary talk from being refused.
   Every row joins as a `QuestLine`: its short sentences count only word for word ("Bring only what you can carry"),
   except that one naming somebody ("Edric drowned") counts wherever a sentence has all its words.
   And a story's name joins only when it has four words of meaning or more, as `_telling` has it: "The house on Quay
   Street" is how the neighbours say where they live.

**The narrator and people's answers aren't compared** with any of this, as they aren't with a quest's clues today. For
them the first protection is the whole of it: nothing they are given holds the words. A comparison there would be new
work on every turn, against an accident. A person who knows a piece says it by the rule of their own fact, whatever
else is still withheld.

**The proof is one test over everything**, not one per place: the playthrough suite's `--canaries` option marks a
campaign's secrets and fails a test whose prompts hold one. Three things are added to it: each world's texts, stories
and hidden places are marked (of a place its name, its description, its id and the things in it), the marks are looked
for in every payload the suite receives and not only in prompts, the campaign's lore (`campaign_lore_payload`) and the
maps' definitions among them, and each mark is allowed from the turn its row in the table's second column says. A hidden
place's name is allowed from the turn it is found, or from the reading of a text or the hearing of a fact that names it;
before that, in the prompts of the person whose fact it is. Its id and its things are allowed from the find.

A world's author sees all of it in the editor and in an exported bundle, as they see the world's other secrets.

What the narrator gets:

- **On reading:** the text as written, marked as quoted world text. The screen shows it word for word in its own frame;
  the narrator describes the paper and the hand, and doesn't rewrite it.
- **On finding:** the piece's line. **On knowing:** `told`, once.
- A person who is a source has their fact as something they know, under the rules for facts. A person in `tell` has
  nothing until told, and then the author's `line`.

Written texts are untrusted data in prompts, as all world text is.

## 9. The web side

- **A reading panel** drawn by `form`: paper, a page, a stone, a screen. Plain text beneath for reading aloud and for
  screen readers. The voice reads it in the narrator's voice.
- **Pack and Around you:** a thing that can be read, and an inscription in the place, have **Read**. Nothing says
  before a find that a spot is worth searching.
- **Journal:** a part called **Old stories**, by place: the pieces found with their `log`, then what happened, then a
  quest that came of it. Nothing says how many are missing (Q-1036). A second part, **Papers**, has every text read.
- **A person's menu:** **Tell them about …**, only while section 5.1 offers it.

API contracts, component tests and CSS go with them.

## 10. World Forge, the editor and bundles

- **World Forge** writes old stories after people, places and quests, from what the world already has: a place with a
  past, a family with a gap. Two calls: the truth and its people, then the pieces. Its drafts go through the checks
  below, and a reader who isn't told the truth reads an `enough` set and says what happened; a draft they can't explain
  is refused. This is the test [written-layers.md](written-layers.md) proposes for clues.
- **What a draft must be**, from the outside review of the nine shipped stories (2026-12-24):

  | It must | How it is held to that |
  |---|---|
  | Differ from the stories the world has | Code names the kind of story wanted, out of ten: a tie between two people, an invention, a trade, somebody who left, a quarrel, a journey, a custom, a kindness, a wrong, a comedy. None comes back before every other was asked for. A call that isn't told which kind was asked for says of which it is, and whether somebody hid what comes out: only a tie, an invention, a wrong and a comedy may turn on that. What a story turns on shouldn't be foreseen, and most of what is forgotten was never hidden |
  | Show in **every** `enough` set by itself all that `told` says | The checks refuse a name a set never shows. A call of its own names each claim of `told` and says for each set which finds show it. Code decides from that: a claim that no find of a set shows, or that wasn't held against the set, refuses the draft, and so does a sentence nobody could place. The writer writes `told` again when the pieces are written, to fit them |
  | Give nobody a past for the story's sake | The checks refuse a relative or a name the world has nowhere. The same call refuses a tie to the story, a part in it, or a past against who they are |
  | Be possible | The same call looks for finds that contradict each other, or that couldn't have happened or lasted so |
  | Be worth reading piece by piece, in more than a stone and a diary | The writer is told so. Nothing checks it but whoever reads the draft |
- **Editor:** a page for old stories and one for texts, with the checks' findings.
- **Bundles** carry all of it through export and import. The new parts of a bundle belong to the bundle's own version,
  and the campaign's new section to the document's version: the two are raised separately. An export names the oldest
  version that can hold the world (`world_bundle.bundle_version`), so the new number needs a test of its own there,
  beside those for powers and professions: a world with texts, `reads`, inscriptions, old stories, `left_by` or a
  hidden place of its author's. The number joins `SUPPORTED_WORLD_BUNDLE_VERSIONS`, and the two new sections get a
  model in `parse_play_sections`. A bundle without the new parts imports as now.
- **Shipped worlds:** about six readable things and three old stories each to begin with (Q-1039). Written by hand or
  by World Forge, and read by the owner before they ship.
- **Written in play:** not in this plan's steps (Q-1037).

**Checks** (`old_story_problems`, beside `layer_checks`):

| About | What is refused |
|---|---|
| Shape | An unknown id or kind of source; fewer than two or more than five pieces; a text over its length; a piece without words |
| Reach | An `enough` set that can't be had; a story without a standing set (section 4.1); a `destroy` move that takes a piece's source; `no_repair` on a standing set's place; a `place` source where there is no spot; more than three places or one region; a hidden place without a description, or with none left once secrets are taken out, with a secret in its name, without `roads`, in a region with no open place, with a road of the author's from anywhere else, that is a town by its services, tags or map level, or where an opening starts; one behind another hidden place that names a second road, or stands in a `knows` row; a hidden place named in any of these: a home, a routine, an offer; a quest's step or clue; a condition of a broker's job or of a goal's hire; a fact's `whereabouts`; a goal beat's `move`, `visited` or `told_at`; `place_works` (a state, an outcome or a public work); a creed's observance place; a law's court or jail; the place of a group, a broker, a watch or a fair |
| Showing what it tells | A name in `told` that one of the `enough` sets never shows, unless it is the name of a place, a group or a region everybody knows; an `enough` set that holds another one |
| Who is told | A relative the person speaks of ("my brother") who is neither among their kin nor in what they know; a name they speak that neither the story nor the world has |
| History | A person named as dead who lives, or the other way round, in what a person says as well; a birth, death or wedding against the family's records; an event against the world's own history or dates |
| Places and owners | An owner who isn't in the world. Reported, not refused: a room with `left_by` and no owner |
| Telling too much | One piece that says the whole truth; a name or description that holds its own text; public words that name a hidden place (section 4.4); anything that answers a quest's layer |
| What comes of it | A `tell` to somebody dead; more than three rows, or a second `fact` or `recognized`; a `recognized` thing without the mark; more than one quest opened by all its facts together; a fact or an entry that doesn't exist |

**Old campaigns:** a new document version (82 as merged, 76 on the branch) adds an empty `finds`. A running campaign has its own copy of the world, so no story, text or room appears in it.

## 11. Build steps

| Step | What | Useful alone because |
|---|---|---|
| 1 | **Reading, and keeping it secret:** `texts`, `reads`, inscriptions, the extended close look, both protections of section 8 with their test, the one sentence for a search that finds nothing, the panel, Papers; the bundle's new version number with its test, the models of the new sections, export and import | A letter can be read |
| 2 | **Old stories:** the record, pieces in searching and reading, `finds_turn` with `enough`, the experience, the journal, authored hidden rooms with the loader's roads, the one function that lays them for the maps, the preview and the launch, their ground given at the find, every reader of the places, the callers of `places_of` and `buildings_of`, the checks; one story by hand in each shipped world | A place has something to find out |
| 3 | **People and consequences:** facts as pieces, telling somebody, `knows`, `fact` with its quest, `recognized` | Somebody cares |
| 4 | **Authoring:** the editor, the other shipped stories | Authors can make them |
| 5 | **World Forge** writes them, with the reader's test | New worlds have them from the start |

The bundle's version comes with step 1, since steps 1 and 2 already ship worlds with the new parts: under the old number
an older build would take such a bundle without knowing them.

### Scenarios for the playthrough suite

1. A letter unread: its text is in no payload to the player and in no prompt, for any kind of call. Read: it is in the
   journal, and still there after the letter is sold.
2. A search that finds nothing, in a place with a piece and in one without, with spots and without: the same words.
3. Two pieces of an `enough` set in either order: known once, told once.
4. A spot with a quest's clue and a piece, before and after the question opens.
5. After one piece: the narrator's request, and that of every other call of the turn, holds none of the truth. Small
   talk scripted to give it away is refused; the same line after the story is known is not.
6. A person who knows a piece tells it; its other source searched afterwards shows the piece's `log` and changes
   nothing.
7. Telling the ferryman's wife by the button and by words: regard once, a second telling nothing. A line that only asks
   about it, and one to somebody else: nothing.
8. A story whose fact opens a quest: offered once, the journal says where it came from, a later piece neither opens nor
   pays again.
9. A bundle out and in again: the same stories; an old bundle: imports as before; a broken `enough`: refused with its
   reason.
10. A campaign from before: nothing changes, and no story appears.
11. A letter found by a search, then taken, then read: the piece only at the last.
12. A letter with a quest's clue: the clue first, then the text.
13. A gravestone noticed: no piece. Read: the piece, ten minutes later.
14. A thing that is a piece without a text: looked at closely.
15. A person's fact told on trust, for a price, and overheard from hiding: the piece in that turn. Overheard in passing
    talk: the piece in the next. A fact the hero had before the story's other pieces: counted.
16. The person who knows dies or leaves, and the letter is sold unread: the words nowhere, and the story still found by
    the standing set. A building of that set shut by a fire: the story waits, and goes on when it is mended.
17. A locked room with its key in a spot. A hidden room found by exploring, and one by a story read in another town: on
    no map, in no lore page, in no prompt and not to be named in a line before, on the map after, wherever the hero is,
    with its roads. At launch no road, exit or suggestion names it, in a world with roads, in one without and in one
    written as lore, and **the house it opens from has the roads it would have without the room**, also where the author
    wrote it none. One found by exploring before its story is known: the story is known without an error. A room behind
    a hidden room: found from there and not before. No map's definition holds its name before, and its inside asked for
    by its id is a 404. After, every other building, gate and road stands where it stood, in that town **and in another
    one**, on the drawn maps and the older ones, in a world with a stored atlas and in one without. A second campaign of
    the same world still doesn't see it. A page of it written anew stays so after a load. Entered: the lore has the
    author's words, nobody is invented, and no model is called for it, also in a world written as lore. The room stands
    in the town of its house, also when its description speaks of a village, and whatever the atlas says: with no row
    for it, with one that calls it a site or a town, and in a world whose atlas was proposed with the room in it. A
    theft in it falls under that town's law; a town first visited after the find houses nobody in it. Before the find, a
    siege that hurts every building of the town and a fire neither hurt the room nor name it, and somebody ill who moved
    to the town doesn't lie in it, before or after. A cave an hour from the gate is a site outside. A beast whose only
    cave in its region is the hidden one keeps its habitats as written, and a city region has the same terrains as with
    the room's `land` written at launch. The land of the open places is what it would be without the room. A house
    bought on the day of the find, before it or after, moves nothing, and neither do the markers of the town's people. A
    sentence elsewhere that tells the room's secret is in no lore before the find, and none of its secrets is in its
    entry after.
18. A room with a living owner: trespass and theft as ever. One whose owner died before play and whose author named an
    heir: the heir's. One with no owner: nobody's.
19. Two `enough` sets completed one after the other: known once, 20 experience once.
20. A thing recognized: a new name and description, the same owner, price and place; the same while it is worn, on the
    sheet too, lent, and lying elsewhere. One sold before: nothing happens.
21. The sexton's fact told, the stone still unread: neighbours may speak of the drowning, and the stone's text is in no
    payload until it is read.
22. An author's quest whose minder would destroy a piece's spot, or the spot a piece's letter lies in: refused before
    play, with its reason.
23. The last piece overheard in passing, then hours pass while the player is away: the story is told on their next turn
    in the world, not before.

Gates: the RPG Python suites, the playthrough suite with `--canaries`, the published-world golden, narration (steps 1
and 2) and intent ("read it", "what does it say", "I tell her what became of Marta", with lines that only mention it).

## 12. Questions for the owner

The owner decided all of them on 2026-12-24, as recommended.

| # | Question | Recommendation, taken |
|---|---|---|
| Q-1035 | When the pieces are enough, is the story told, or must the player say it? | Told. Working it out and being tested on it is what deep quests are for |
| Q-1036 | Does the journal say that something is missing? | No, neither a count nor "there is more". It would turn a find into a checklist |
| Q-1037 | May the game master write old stories during play? | Not yet. The same thing for quests is still uneven and its proposal is paused. Look again when that is settled |
| Q-1038 | What is the reward? | The story, 20 experience once, and sometimes somebody's regard. Not coin, and nothing for single pieces |
| Q-1039 | How many in a shipped world? | Three stories and about six single texts to begin with, then as many as the owner likes reading |
| Q-1040 | May a find open a quest? | Yes, one at most, once, through a fact |
| Q-1041 | Whose are a dead person's things? | Whoever the world names as the owner now; nobody's only where the world leaves the owner out. Deaths during play stay with the family rules. The first draft gave them to the finder too easily |
| Q-1069 | May a story change what a thing is? | Only its name and description. A thing that gained worth or powers by being recognized would be a hidden reward, against Q-1038 |
| Q-1070 | Does telling a story to somebody the author didn't name do anything? | No. It is good talk, and people may remember it as talk. Otherwise it is a line to repeat to everybody for regard |
| Q-1071 | Is a letter sold or given away unread gone for good? | Yes, as a quest's thing is, with a word before the sale. The story has its standing set. Buying it back would need the game to keep what people were sold |
| Q-1072 | May a fire or a siege make a story wait? | Yes. Sparing every building with a piece in it would make them the ones that never burn, which a player would notice |

## 13. How we know it works

- No unread text and no unfound piece in any payload or prompt over the whole playthrough suite, by the marks of
  section 8.
- Readers who are given only an `enough` set tell what happened in at least 8 of 10 stories; given one piece, in at
  most 2 of 10.
- The owner reads the shipped stories and would want to find them.

## 14. Out of scope

- A board for linking clues, handwriting to compare, ciphers, languages the hero can't read.
- Writing letters or sending them; forging papers ([stealth-and-intrigue.md](stealth-and-intrigue.md) has false names).
- Investigating crimes that happen in play: those are crime's discoveries and the undertakings' traces.
- Reading a spellbook or a pattern to learn from it: powers and professions own that.
- Passing on the rooms and things of people who die in play. That belongs to the family rules, for every death and not
  only for stories.
- Collections with a reward for completing them.

## 15. Relation to other notes

Five things here deal in stories and what is known. They stay apart:

| | What it is | Who moves it | Can it be missed or lost |
|---|---|---|---|
| Old stories (this plan) | What happened before play | Nobody. It is there to be found | Missed, never lost |
| [Life stories](life-stories.md) | What a living person goes through now | That person, with the hero or without | It goes on without the hero |
| [Deep quests](deep-quests.md) | A question somebody asked, with layers | The hero, by finding clues and answering | It can fail or end otherwise |
| [News](news-and-reputation.md) | What happened in play and is being said | People who tell each other | It fades |
| [People's memories](memory.md) | What one person remembers of the hero | That person | It is cut to the most important |

| Note | How |
|---|---|
| [deep-quests.md](deep-quests.md) | Shares spots, first sights, close looks and the checks; a quest's clue always comes first |
| [life-stories.md](life-stories.md) | An old story may be about the family of somebody whose life story is going on. Neither opens or ends the other |
| [written-layers.md](written-layers.md) | Its reader's test is used on World Forge's drafts here |
| [delayed-consequences.md](delayed-consequences.md) | A story's fact may be one that waits |
| [crime-and-law.md](crime-and-law.md), [family.md](family.md) | Say whose a place and its things are, and what becomes of an estate |
| [memory.md](memory.md), [dialogue.md](dialogue.md) | People who know a piece tell it by their rules |
| [living-nature.md](living-nature.md) | Its floods and fires are news; this is about what is long past |

## 16. As built

Where the code differs from the text above, and why. The text is left as it was reviewed.

- **A hidden place of the author's isn't among the world's places at all until it is found** (section 4.4). The launch
  puts its row in `world_model.unfound`, and `SiteFound` moves it into `locations`, where its `land` already is. So
  none of the readers in the table of section 4.4 can come upon it, and one written later can't either; there is no
  `land_found`. Where creatures live and the danger bands read both (`rules/unfound.with_unfound`). Places the game
  master invents stay in `locations` with their mark, and the readers that make lists or prompts leave them out
  (`open_places`). The rooms of an invented site are as hidden as the site.
- **What only a story leads to is kept back with it.** A quest that opens by a fact an old story sets is named in no
  lore, no prompt's list of quests and no writer's digest until that fact holds, and nobody offers it: not its giver,
  the game master, the main story or a companion whose own story it is (`rules/consequences.quest_open`). A thing with words on it is in the lore from the
  turn the hero can come upon it (`rules/finds.quests_waiting`, `come_across`). Where only one copy of an ordinary
  item is a piece of a story, the item stays in the lore if the world has others of it: one lies somewhere, somebody
  sells it or a creature carries it. A release refuses a page or an entry of the lore that is about somebody or
  something else and says what such a quest asks for: the whole of its objective, or a sentence of five words or more,
  word for word. A paraphrase isn't caught. A quest's title is looked for only where the quest is named. The release
  also refuses such a quest as an opening quest of a place or of a story seed, and a main story can't begin with one.
- **A hidden place's `difficulty` is 1 to 20.** The search is a d20 with the hero's skill, which may be nothing, so
  beyond that a beginner could never find the place.
- **A hidden place behind a barred one is barred too** (section 4.1): if every way in comes out in somebody's house, a
  piece that lies there isn't one that can always be found.
- **`found_after` is always written by the find**, 0 included, and is the mark by which the maps know a found place.
- **Where things are:** the rule about hidden places in `rules/unfound.py`; the function that lays them on the maps in
  `world/map_hidden.py`; their lore in `genesis/worlds/hidden_lore.py`; the checks in `genesis/worlds/story_checks.py`,
  `hidden_checks.py` and `find_checks.py`, beside the other checks of a world, not beside `layer_checks`.
- **An inscription may have a `name`**, for the journal and the button.
- **An owner can be written on a place** (`owner_id`, `access`) in its lore entry, which the loader didn't read before.
- **A hidden place's spot is refused as a quest's clue too**, and a hidden place has no row in the world's atlas.
- **History** is checked against the family records, which are the dates a world has as data. An event told only in
  prose can't be judged by code; that is the author's and the reader's.
- **Telling is a card and a topic** (`mechanic.tell_story`), ten minutes and no roll. A `tell` row says who, their line,
  the regard and the memory, and may set a fact, which can open a quest.
- **What a drafted story puts into places is a section of the world's own, `place_finds`:** spots and inscriptions by
  the place's id, joined to it when the world is read, so a story can be added or taken away without touching a place's
  lore entry. The shipped stories, written by hand, have theirs in the places' own entries; both are read the same way.
- **World Forge writes a story in two calls and tests it in four** (`genesis/worlds/old_story_*.py`): the truth and its
  people, its kind; the pieces, then the grounds, the reader and the judge. It writes one source for each piece; an
  author can add others. It is asked for one of ten kinds of story, in turn. The
  model writes words and names no ids. What the release's own checks or one of the four refuse goes back to
  the writer, twice a call at most; a story takes 18 calls at most, and one that never holds is dropped and said to be. A new world gets up to two; an author drafts one at a time and saves it or doesn't.
- **The release finds a name by its capitals** (`story_grounds.py`). A name that only ever begins a sentence can't be
  told from an ordinary word, so one that a set never shows is then left to the grounds call and the reader.
- **What is kept back is watched** by the playthrough suite, not by one test: with `--canaries` every answer to the
  player and every prompt of a campaign is searched for the words of a text not read, a piece not found, a story's
  truth, and a place not found (`src/tests/rehearsal/rpg/kept_back.py`, written from section 8's table and not from the
  code it tests).

**What the blind reader measured (2026-12-24, one run each).** A model reads the pieces without the truth, and a second
call judges whether it worked out what happened. A third check, the grounds call, takes `told` apart into its claims and
holds each of them against one `enough` set by itself, and every reaction against what its speaker knows. Where a piece
has more than one source, the set is read with each. The nine shipped stories have 12 `enough` sets, which makes 23
readings, and 27 single pieces. Section 13 wants at least 8 of 10 from an `enough` set, and at most 2 of 10 from one
piece.

| The shipped stories, with Sonnet as the reader | Worked out from an `enough` set | Found sound by the grounds call | Worked out from one piece |
|---|---|---|---|
| As they were reviewed (earlier grounds call, 13 sets, first source only) | 13 of 13 | 2 of 13 | 6 of 27 |
| After the first mending (the same) | 13 of 13 | 9 of 13 | 5 of 27 |
| After the second (the same) | 12 of 13 | 10 of 13 | 6 of 27 |
| After the first outside review (the same) | 13 of 13 | 13 of 13 | 6 of 27 |
| As they ship, after the second outside review (claim by claim, each source) | 23 of 23 | 22 of 23 | 7 of 27 (26 %) |

| World Forge's drafts | Tried | Kept | Kept ones: worked out, sound on a second look | From one piece | Calls | Seconds |
|---|---|---|---|---|---|---|
| Sonnet as the writer, the checks as they are | 8 | 6 | 7 of 7, 6 of 7 | 2 of 25 (8 %) | 5 to 9 | 47 to 72 |
| Haiku as the writer, with the earlier checks | 4 | 2 | 2 of 2, 1 of 2 | 1 of 7 | 5 to 10 | 61 to 80 |

- **The shipped stories meet the first target and miss the second.** The same texts can differ by an answer or two
  between runs, so 23 of 23 is no promise of every reader. The stories were mended until the grounds call was content, so
  its figure says that the mending is done and not how good the call is.
- **Seven pieces give their story away alone:** the tally, the room, the carts, the copybook, the book, the poles and
  the threshold.
- **The one refusal is One lift a night,** without the card: nothing proves that Suri was in the cab. The strike book
  gives her the crane's nights and the glass gives Mikal its days, and the reader named her both times. It is left as a
  conclusion the hero draws, since proof would have given her away to the union as well.
- **The grounds call isn't sure either:** it passed that same set in the runs before this one, and refused one of
  Sonnet's kept drafts when the finished story was looked at again.
- **The kinds work in the drafts:** the six kept are of five kinds (two wrongs, a kindness, a custom, a journey, an
  invention), and a reader who wasn't told the kind says of none that somebody hid what they did. Of the nine shipped
  stories it says so of seven (eight in the run before). They are kept as they are; the next ones shouldn't be like them.
- **Two drafts were dropped by the rules in code,** one for an inscription whose name told its text and one for a `told`
  that named somebody no set shows.
- **Haiku as the writer** lost half of what it began, and hasn't been measured with the checks as they are. **As the
  reader** it worked out 1 of 15 sets of an earlier text of the stories, so Sonnet is the reader to measure with.

The reports are in `docs/measurements/`: `rpg-old-stories-sonnet-reader-2026-12-24.md` (as they ship) and
`rpg-old-stories-drafts-sonnet-2026-12-24.md`, both with the checks as they are; `rpg-old-stories-drafts-haiku-2026-12-24.md`
and `rpg-old-stories-haiku-2026-12-24.md` were made with the earlier ones. The runs between were not kept. No person has
read the stories blind yet; that and the owner's reading are owed.
