# Towns and homes: streets that make sense, a house for everybody, a room behind every door

Status: ninth draft, 2026-12-31. A proposal: nothing is built, and nothing is to be built before the pixel view is in (the owner, 2026-12-31), with one exception, which they agreed to on the same day: T0 and T1 come before the streets of [pixel-view.md](pixel-view.md) (its Q-1247). Reviewed by a Claude agent alone, because Codex had no usage left: five rounds, at the end of which it was satisfied with the sixth draft. The seventh, the eighth and the ninth each answer a review the owner brought, and the agent hasn't read them. What the reviews found is in [the record](towns-and-homes-reviews.md). Q-1240 to Q-1246 and Q-1255 were decided as recommended by the owner on 2026-12-31 (section 12).

**The owner, 2026-12-31:** "for people own time, i assume we would need to revise the city plan as well while we're at it: npcs get their own homes, proper town layouts that is unique per town, properly structured like a real town. all buildings having interiors (perhpase generated once user visits? not sure)".

It belongs with [peoples-own-time.md](peoples-own-time.md): an evening at home needs a home, and a walk to a friend needs a friend's door.

## The heart of it

**A town looks the way it does for a reason.** The smithy stands by the road the carts come in on, the tannery downstream where nobody has to smell it, the inn on the square. After an evening there you know your way, and you'd know the town again from its map with the names covered.

**Every light in a window is somebody's.** Hanne lives in the third house down Well Lane with her mother and two children. You can walk past it, knock on it, be asked in, or climb in at the back.

**No door is painted on.** Whatever has a door has a room behind it.

## 1. What there is today

Checked in the code.

| | Today | What is wrong or missing |
|---|---|---|
| **A town's plan** | `world/map_settlement_assembler.py`: 10,000 x 6,400 units, two straight roads that cross in the middle, four quarters with two by two lots each. The seed moves each building a little | **Every town is the same town.** A hamlet has 16 buildings, and so has a city |
| **What stands where** | The kinds (inn, market, smithy, healer, shrine, storehouse, house, stable, and what the world lists) are shuffled and dealt round to the 16 lots, whatever quarter they lie in | Two smithies, two healers, two inns and about two houses. Only the buildings the world itself names are real |
| **The land** | The atlas knows a place's size and setting (river, coast, hills, forest). The plan isn't told either | No town on a river has a river |
| **Gates** | At most four, in the order of the neighbours' ids | The north road may leave to the south, and a fifth road has no gate |
| **A world with one place more** | The seed mixes the ids of every place and road, so another place deals every town's kinds anew | A smithy turns into a stable |
| **A home** | By decision (Q-27) a person made for a town is at home "in no place" (`routines.HOME`). Most people the authors wrote have no home written either | Nobody can be visited |
| **At home on the map** | `map_people.people_at_home` draws each of them at one of the two houses or so, picked by their own id | A mother and her children sit in different houses |
| **Neighbours** | Drawn by seed: a household belongs to one of 2 to 16 blocks (`social/ties.py`) | It has nothing to do with who lives where on the map |
| **Rooms** | **Every unnamed building has a plan drawn by code already,** by its kind, and can be looked at once the hero has been in the town. A named one gets a plan designed by the model, once (Q-16) | Nobody can walk into an unnamed one, and nobody is in it. It looks the same whoever lives there |
| **A house that becomes a place** | Exists for what is built or bought in play: `PlaceRaised` gives it a row, a way in, a lot and an owner ([building-and-places.md](building-and-places.md), 8.3, 9.2) | Nobody else's house can |
| **Whose house** | Rules for shop, private and closed places: who may be in, when it is locked, who is wronged (`rules/whose_place.py`, `rules/crime/places.py`) | They work for any private place with sleepers. There are hardly any |

So three things are missing: a plan with sense in it, the tie between a household and a house, and the step from a drawn house to one that can be entered. The rest exists.

## 2. What the player sees

- **Arriving.** You come in by the north road and it is in the north. Down the hill the houses get closer together, and there's the square, with the inn on it. In a mining town the rows run round the pit. A fishing village has one street, and it is the quay.
- **Getting to know it.** At first most houses are just houses. Once you know Hanne and have been told where she lives, or have seen her go in, the house has her name on your map.
- **Evening.** Behind some windows there's light, and behind each lit one somebody is awake.
- **At a door.** You knock. Hanne opens, or her son does, or nobody. A stranger is spoken to on the step. Somebody they like, or who has a reason, is asked in.
- **Inside.** Four beds, a loom by the window, a fishing rod behind the door. It is the house of the people who live there, and the next one is different.
- **When things change.** Two people marry, and one house stands empty. A family leaves, and the shutters stay closed until somebody else moves in.

## 3. A town with a plan

### 3.1 How big

**A town has as many houses as it has households with people in them,** and some besides (Q-1240). How many that will be is known before anybody has been made: `population.unit_count`, from the size and the world's density, with the author's people counted among them. At normal density that is 5 people in a hamlet, 10 in a village, 30 in a town and 80 in a city; a quiet world has half, a busy one half as many again, 120 at most.

| Size, at normal density | Homes | Places of the world, and workshops | Sheds, barns, stores | Empty houses | Standing in all | Lots nobody has built on |
|---|---|---|---|---|---|---|
| Hamlet | 3 | 1-3 | 2-3 | 0-1 | 6-10 | 4 |
| Village | 5 | 3-6 | 3-5 | 1 | 12-17 | 6 |
| Town | 14 | 6-12 | 6-10 | 2 | 28-38 | 8 |
| City | 35 | 12-20 | 10-15 | 4 | 61-74 | 12 |

- **Homes follow the people:** one for every 2.3 of them, rounded up. In a busy or quiet world, or where the authors wrote more people than that, the first column moves with it; it stops at 56, and who is over that lodges (4.1).
- **2.3 is a guess, and it is counted before anything rests on it.** The plan is made before the people are, so nobody knows yet how many households there will be, or how many live over a shop. T0 counts it in the towns whose people have been made already. T3 counts again over 200 seeds for each size: households, homes lived in and empty, lodgers, and households in the lanes (4.1). If in more than one town in ten somebody has to live in the lanes, or more than a quarter of the homes stand empty, the number is changed. Towns whose plan is saved keep theirs. Both counts are written down as they are, by world and size, and not only whether they stayed under the limit: households for each town, people for each household, the share of empty homes, lodgers, doors in the lanes.
- **Nobody is invented to fill houses** (Q-1160: no nameless passers-by). The economy counts more households than that (some 60 for a village). Those are the farms and hamlets round about, which come in to market. The words and the map say so.
- **The map grows with the town.** A square stays 100 units. A hamlet is 80 x 52 squares, a village 100 x 64 as now, a town 140 x 90, a city 180 x 116. Whoever reads a town's map takes its size from the map, never from a constant; the pixel view does so already.
- **Lots nobody has built on are new.** Today a house the hero builds takes the place of a building that stood there. From now on there's open ground for it: twice `authored.PLOTS` (2, 3, 4, 6), which is the most plots an author may write for a town. When they are used up, a shed or an empty house goes, and never a home.
- **At the edge** there's ground for holdings, one or two in a hamlet and up to six at a town ([production-and-farming.md](production-and-farming.md), its section 3). Each piece has a lot number of its own, of the kind `field`. Nothing but a holding is put there.

### 3.2 How a plan is made

Code alone, from a seed, without a model. The maker is pure and lives in `world/`, beside the other makers of maps. In this order, because each step needs the one before:

1. **The land.** What it is told and where that comes from:

   | It needs | Source |
   |---|---|
   | The size, and the setting (plain, coast, river, hills, mountain, forest, swamp, desert, lake) | The atlas's row for the place |
   | The land around (temperate, forest, mountain, desert, volcanic, swamp, tundra, coast, urban) | The atlas's region. It decides what is drawn between the houses, and the shape only where the setting says plain |
   | On which side the water is, and which way it runs | The atlas has no sides. `WorldGeography` has the rivers, the sea and every place's position: the side is the one the nearest water cell lies on. A river has to be within three world cells of the place, else the setting *river* gives a stream on a seeded side |
   | A mine or quarry | A mine is a place of its own, never part of a town. The nearest site of the kind `mine` that belongs to the town: a road of at most 15 minutes between them (`BUILDING_ROUTE_MINUTES`) |
   | The roads and where they go | The world's graph: every road from the town or one of its places to a place outside it |

   Mountain and hills give a slope, coast and lake a shore, forest and swamp trees or wet ground at the edge, desert and plain and all the rest open land. So there is a row for every setting and every terrain, and a test goes through them.
2. **The roads in.** One gate for each road that leaves, on the side its other end lies on the region's map. The busiest road (the shortest to the biggest neighbour, by id where two are the same) becomes the main street.
3. **The shape.** One of those that fit the land and the size:

   | Shape | Fits | What it looks like |
   |---|---|---|
   | One street | Hamlet, village | Houses on both sides of the road, gardens behind |
   | Round a green | Hamlet, village | A pond or a meadow in the middle |
   | Crossing | Village, town | Two roads that meet, not at a right angle and not in the exact middle |
   | Along the water | River, coast, lake | The quay is the main street, lanes run up from it. On a river there's a bridge or a ford where the road crosses |
   | Up the hill | Hills, mountain | A street that winds, terraces, and what matters at the top |
   | Round the works | A town with a mine, as above | Rows along the road to the mine, the owner's house apart from them. The mine stays the place it is |
   | Old core and suburbs | Town, city | A tight middle, a ring street, wider streets outside |
   | Blocks | A region whose terrain is urban | A grid with one old street that doesn't keep to it |

   **Which town gets which** is worked out for all the towns of a world together, from the world as the campaign began with it and from nothing that happened since. First come the towns whose author wrote a shape, which they keep. Then the others by their ids: each takes, by its seed, one of the fitting shapes used least so far. Last come towns that came to the world in play, in the order they came. So it doesn't matter which town the hero comes to first, and a new town moves no other.
   **A saved plan isn't asked.** It is what its town looks like, and it has no say in what the others get: otherwise the shape of a town nobody has seen would depend on which towns the hero went to before. The same world and the same version of the maker always deal the same. After a release with a new maker a town not yet visited may therefore get the shape of one that was saved by the old one.
   **A `map_id` changes nothing in this.** It names a small grid on which a scene at that place is set, some twelve squares by six, without houses or lots. Every place of the Market Road has one, and so have Frost Haven, Valecourt and Cinderhold, which are whole towns. They get a plan like the others, and the grid stays what it is.
   **The seed** is made of the world's id and the town's, and of nothing else: not of the campaign, nor of the list of places and roads, as today's is. So a town is the same town in every campaign of its world. Each step below draws from it under a name of its own, and streets come before houses: with more people or fewer it is the same town, with more houses or fewer.
4. **The heart.** Where the main streets meet, or in the middle of the quay: the square with its well or whatever the world has there. On it the market, the inn, and the shrine or the hall, **as far as the world has them in this town.** What it doesn't have isn't put there: a house stands in that spot, or it stays open.
5. **Work where it belongs.** The world's own buildings, by their role: the smithy and the stable by a gate, stores by the gate or the quay, the mill on the water, what stinks (tannery, butcher, dye works) downstream and at the edge, the healer in a side lane. A table by **kind of building**, never by a world's names. If the thing it asks for isn't there, the next best.
6. **Houses, and nobody's yet.** In the lanes, from the middle outwards: narrow and close in the middle, with a garden at the edge. The plan is made before the people are, so a house lot says only how big it is, where it stands, and whether it **can take a workshop** (its front is on a street that carts use, or on the water). Who lives there, and whether they work there, is the business of section 4.
7. **What goes with them.** A barn by the last farm, a shed in a yard, a wash place at the water, the graveyard behind the shrine.
8. **Open ground:** the lots nobody has built on, the edge for holdings, and **somewhere to go** (3.4).

**What always holds,** and a test checks it over 200 seeds for each size and setting:

- everything with a door can be reached on foot from every gate, and nothing overlaps. That is about the ground. Which doors the hero is *offered* is another question, and 4.3 answers it: a house missing from the list of ways still stands on the street, and one can walk up to it;
- a building of one of the world's own places is there, of its own kind, and there is **no second one** of a kind unless the world has two. That is said of the world's places and of buildings nobody can explain. A household's workshop may stand in the same town as the world's smithy;
- each building is something: a place of the world, a house, or an outbuilding. **None merely looks like a smithy.** A house becomes a workshop when a household that works at home gets it;
- a gate faces the way its road goes;
- no two towns of one world have the same shape, land and heart, as long as there are shapes left that fit, and as long as one version of the maker made them.

**An author can write it as well,** in an optional section of the world's source. Nobody can today. There are two ways:

- **A few words:** the shape, what stands on the square, names of streets and quarters. What isn't written is worked out.
- **The whole town:** streets, gates and every lot, in the form in which a plan is saved (3.3), so that only the check is new. Its ground and its buildings are kept as they were drawn: no lot is added, moved or left out, and the sixteen lots of the old plan (4.1) have nothing to do with it. If there are more households than houses, the rest lodge or live in the lanes, as anywhere.

**In a town drawn whole, each building says what it is,** and only a house is ever given to a household:

| Kind | What it is | Somebody's home? |
|---|---|---|
| A place | One of the world's own, by its id: the smithy, the hall, the shrine | Only for those who sleep there (4.1) |
| A house | With a word if it can take a workshop | Yes |
| An outbuilding | A barn, a shed, a store | Never |
| Open ground | A lot to build on, a field, a green | No |

So a workshop is a place of the world or a house that can take one, and a public building is always a place. A building without a kind is an outbuilding, and the world's check tells the author. The check refuses a place the world doesn't have, and a town that breaks what always holds (above).

### 3.3 It is made once and kept

**A plan is saved with the turn on which the hero first arrives,** or on which something is built there before that; for the town a campaign begins in, with the launch. It goes into a new part of the campaign, `town_plans`, with one row for each town.

- **The map can be opened before that.** A town's map is shown as soon as the hero knows the town or a place in it. Then the same maker is asked, from the same world, and nothing is saved. Whoever looks at the map of a town they have never been to sees what they'll find. If a release changes the maker in between, that map may look different on arrival; a town nobody has set foot in can bear it.
- **What is kept is the finished plan,** not its seed: shape, streets, and for each lot its number, its square, its size and its kind. About 3 KB for a town and 6 for a city, written once. So the rules for making plans can get better, and no house anybody knows ever moves.
- **A lot's number stays for good.** Buildings raised in play, open works and homes all point at it, as raised ones do today (`built.lot`).
- **Two readers, one plan.** The page's maps are drawn by `map_drawn`. The turn has maps of its own, for the hero's place and the ways (`map_world_integration`: `map_repository_for_session`, and `settlement_definition` for a town). Both get their town from one function, which reads the row in `town_plans`, else works the plan out. The row's revision goes into the key of both caches. The turn's map holds the town's places and gates as now; houses that became places aren't put on its roads.
- **The rules never call the maker.** What the rules need of a town, its lots and which are free, is handed in with the turn, as `Lots` are today by `campaign_drawn_maps.free_town_lots`.
- **A place found later,** like a cellar or a hut behind the mill, takes an outbuilding or open ground and moves nothing. **Its lot is kept with it from the day it is found** (`found.lot`). Today it is given the first free one anew with each drawing, and would wander whenever somebody moves house. One found before this change gets its number in the turn in which its town's homes are given out, before any household gets one.
- **Which campaigns** (Q-1242): new ones, and in those under way the towns the hero has never been to and where nothing has been built. A town you know stays as you know it.

### 3.4 Somewhere to go

An evening needs a green or a riverbank to walk to ([peoples-own-time.md](peoples-own-time.md), section 1), and those have to be places of the campaign, or nobody can be there.

**A plan names at most two public grounds**: water's edge, green, orchard, wall walk, roof garden, by land and setting. If the world has no public open place of that sort in the town, they are raised as places together with the plan: open to all, nobody's, out of doors, with one plain line. That is two rows for a town. Where the world wrote one, like the ford on the Market Road, that one is used and drawn. **A town with the old plan gets them too,** at the edge of its map, in the turn in which its people get homes: evenings are the same everywhere.

- **They are laid over the world, like whatever comes in play,** with a mark of their own, `laid_out`, that names their town and their kind. `base_graph` leaves them and their roads out, or they would change the seed of every town with the old plan and deal its houses anew. `with_raised` puts them back, as open ground (a kind of its own, `ground`) that belongs to the town. The other functions of `world/map_raised.py` that know only *built* and *found* (`_came`, `beside`, `raised_anchors`, `source_row`) get an answer for grounds and for homes. Nothing is read from their words: a "village green" must not become a village on the map.
- **The written days of the town's people don't name them.** The people of a town are made once for a world and handed to every later campaign, and whoever's day names a place the campaign lacks is left out of it altogether (`fold_population`). So `unit_at` goes on leaving out what came in play, and packages made before this change stay good. People come to the green through their free evenings, as own time has it, which are worked out in the campaign itself.
- **What its row holds,** so that evenings find it: open to all, the town it belongs to (`land.settlement`), nothing that puts a roof over it, a road to the nearest of the town's places with the minutes of 4.4, and for water's edge the mark that there is water. Without that nobody could fish there.
- **It is nobody's default.** Some rules take a town's first public place by its id: a gathering (`undertakings/kinds/organize`), a revenge (`kinds/revenge`), the open ground people flee to in a district (`places/condition.open_ground`). They ask one function for it, which puts the places the world wrote before a ground that was laid out.

## 4. A home for everybody

### 4.1 Who lives together

- **Whoever sleeps in a building lives there,** as now: the innkeeper over the inn, the guard in the barracks. The place has to be a building (`whose_place.building`).
- **Whoever sleeps on open ground of a settlement gets a house** like everybody else below. That is most of the people the authors wrote: Elara, Aldric and Tomas sleep "at" the market square, Marta "at" Frost Haven, which is a whole town, and it is much the same in Aurelia. The words mean a room (*above her stall*), and the place is a square. Taken as written, the people one knows best would be the ones without a door. So wherever days are made (`usual_days`, which does this already for those who moved) their sleep there, and whatever else is marked as *home* at that spot, is read as `HOME`. Our three worlds get words that fit, with their new hours (own time's step 0b), or a building of their own to sleep in where the author wants one, as with Marta's inn.
- **A camp in the wilds stays a camp.** Thorin sleeps in the pass and Wenna by the fold, and they have no house.
- **In a district** (section 6) a venue is somebody's home when it is under a roof and somebody sells, serves or lives in it, or it is closed to the public. Docks, a station or an open market are none, and whoever sleeps there gets a flat. Flats come with T6; until then those people sleep where they do today.
- **Whoever is the hero's household** lives where the hero does. For the hero's partner and children `home_of` answers what `family.home` says, and they take no lot. If the two part, whoever leaves gets a home like anybody who moves; the child goes with whoever the parting named (`_born_home`).
- **Everybody else belongs to a household:** the one written for them (`household`), else those tied as partners or as parent and child under age, else they live alone. A child without a grown-up goes to its nearest grown kin in the town, else to the household with most room, and is told as taken in. **Who looks after it is written down** with its home (4.2), child by child, since two children in one house may have different carers, and is the carer whom the family rules ask when the hero wants to adopt it. It isn't a `guardian` tie: a child with a guardian can't be adopted ([family.md](family.md), section 8), and half a town's orphans would be out of reach because of a housing rule. A child is never put in a house alone.
- **A household gets a house** drawn by the campaign's seed from those that suit it: people who work at home one that can take a workshop, poorer trades further out, a big household not the smallest. A household larger than any house gets the largest, and beds in the kitchen.
- **When the people are given homes.** A town's people come in slices of eight, over several turns. Homes are given out once, in the turn in which the last slice is in (`population.complete`), and until then own time plans no evening at anybody's home; if a slice never comes because the model is gone, on the next day's turning, to those who are there. In a town whose people are all written, on arrival. Until then the houses stand, nobody is said to live in them, and whoever is at home is told as "at home", as today.
- **Whoever comes later** (a newcomer, somebody made for a quest, a late slice) gets a home on the day they come: with their kin if they have any there, else an empty house, else they lodge.

**When there are more households than houses.** In this order:

1. Single people lodge: over the inn or a workshop, or with a household that has room, at most two lodgers in a house.
2. The others live **in the lanes the map doesn't show**: a door with a number and no building on the map. It is a home like any other, one can knock there, and the map has one spot for it, at the edge. A flat in a district is the same thing (section 6).

So nobody is ever without a home for want of a drawing.

**A town with the old plan** (one the hero already knew) has sixteen lots, whatever its size. There:

- the world's places keep theirs; what has been raised or bought keeps its own;
- **as many lots are held back as the hero may still have plots there** (`plots.left`), so that building goes on as it could before;
- the rest go to households by the rules above, those drawn as houses first. **A lot a household gets is a house from then on,** in name, on the map and inside, also when it was drawn as a smithy or an inn nobody kept (or as the workshop of whoever works there). It stays one when they leave: its row in `dwellings` stays, with nobody in it. **What doesn't change is the ground:** the lot, its number, its spot, the size of the building and the side its door is on, every road and gate, and the world's own places. That can be had, because the plan of today takes spot and size from the lot and the seed, and only the look from the kind. A lot nobody gets is drawn as it was;
- how many that is: in a hamlet or a village that is some five to nine lots, enough for nearly all. In a city hardly one is left, so **nearly everybody there lives in the lanes.** They have doors, can be visited, and have no house on the map;
- a house the hero buys takes a lot as well, though it doesn't count as a plot today. When nothing else is free it is one of those held back, and there is one fewer to build on.

### 4.2 What is kept

A new part `dwellings`: for each settlement, by the number of the door, who lives there, who lodges, for each child taken in who looks after it, whether they work there, and the id of the place once there is one (4.3). Some 30 short rows for a town. The use a lot is put to is kept here and never in the plan.

- **One function answers:** `rules/dwellings.py`, `home_of(simulation, npc_id)`: settlement, door, and place if it is one. For somebody who lives in a place of the world (over the inn, in the barracks) it gives the place and no door. There only those written or tied as a household are one: two guards in one barracks aren't kin.
- **One change type,** `DwellingSet`, for moving in, moving out, lodging and moving together.
- **Whoever hands out lots reads it.** Today a lot is free unless something was raised on it. From now on `lots_of`, `free_lots`, `plots.free` and `bought._raised` also leave out every lot somebody lives on or a found place keeps. An empty house counts as the last of the free ones, **but not one that has become a place** (4.3): its lot is never free again, or a building raised in play would stand on top of it. If the hero buys that one, nothing new is raised. A household only ever gets a lot nothing stood on, so no other building moves for it. The key of the kept drawing (`drawn_maps`) takes in the lots of `dwellings`: today it looks only at places and open works, and would show the old map after a move.
- **Neighbours are the people next door.** In towns with a plan the houses within a short distance on the same street; elsewhere the blocks by seed as before. Ties that exist already are kept. **Living next door makes nobody a friend.** It says who sees your light and hears your door, and how likely two people are to meet. What they think of each other comes from what happens between them, and when somebody moves, the friends they had stay friends.
- **Who moves:** a couple that marries, a grown child that leaves, somebody who moves to the town (`homes`, `LIVING`) or away, a death that leaves a child with relatives, a home that can't be used. The rules that decide these exist, except the last. They only say now which door.
- **Whose a home is** is another question than who lives there, and has a function of its own, `whose_home`. It answers in this order: **the hero's,** if they hold it; else **the household's** that lives there, all of them together; else **nobody's.** Lodgers own nothing. There are no deeds and no landlords among the townspeople (that is for the activity *building and housing*). So:

  | What happens | Whose it is then |
  |---|---|
  | Somebody of the household moves out or dies | The others', who stay |
  | The last of them leaves or dies | Nobody's: an empty house, locked, which the hero can buy or a household be given. Heirs get the coin, as today (`family/news.estates`), and not the house |
  | Only children are left | They go to whoever takes them in (4.1), and the house is empty |
  | The hero buys it, which they can only while it is nobody's | The hero's, whether anybody is in it or not |
  | The hero sells or loses it | Nobody's: an empty house again |

- **What says that a house is the hero's is their holding** (`holding_at`), as for everything they own today, and nothing is written in `dwellings` besides. Two records of one fact would part some day. A holding needs a place, so **buying a house opens it in the same turn** (4.3): a house the hero owns is never a mere number. From then on it is like any house they bought: rooms, repairs, taking it down. If it is taken down, its row in `dwellings` goes and its lot is open ground.
- **A house of the hero's is given to nobody,** however long it stands empty: no newcomer, no couple, nobody who lost their home. Letting it to somebody belongs to *building and housing*.
- **Where a rule wants one person for a household,** it gets the first of its `residents`. `whose_place.owner_of` takes the first who sleeps there today, by whatever order they come in. So the order is fixed: whoever has lived there longer comes first; of those who came together the grown-ups first, then by id. Whoever marries into a house doesn't become its head by their name. That person speaks for the household and owns no more of it than the others.

- **An empty house** stays empty until somebody moves in. The hero can buy it, and does so before any other (building-and-places.md, 9.2, `homes_last`): moves are settled when a day turns, so what the hero bought during the day is gone by then. If two households want the one empty house, a family with children comes first, then by id. **Nobody's home is ever sold from under them.**
- **A home that burns** with people living in it: they are out of it (fire already moves people to open ground, `places/condition.open_ground`), and that night they lodge: with kin, else next door, else at the inn. When it is mended they go back. **The lodging is a word beside their home, not in place of it:** for thirty days the door stays theirs, they stay its residents and owners, and it isn't an empty house, so nobody can buy it or be given it. After thirty days, or if it lies in ruins, they get a home like anybody who moves.

### 4.3 When a house becomes a place

**A house stays a number until something happens in it. Then it becomes a place first, and stays one.**

What does it: the hero buys it, or goes in, by whatever right or none; a scene of the hero's is set there, a birth or a deathbed they are at among them; an undertaking or a crime is aimed at it, or it burns or is damaged (Q-1255); a quest is given a home as its place. **Births and deaths the hero isn't at open nothing:** people are born and die of age in every town, year after year, and are told with the town's name, as today. Looking at it, walking past it, talking on the step, people being at home and **townspeople calling on each other** don't.

**Why not all at once?** Every row makes the world's part of the campaign longer, and that part is rewritten when somebody moves ([population.md](population.md), section 7). Thirty to eighty rows for each town would be paid for on every turn, for doors nobody opens.

- **Its id** is `home:<settlement>:<door>`. It can be worked out before the place exists, so a sentence, a quest, a visit or a click can name it.
- **Its name is a neutral one,** by street and door: "the third house in Well Lane". Names go into prompts, news and roads, and "Hanne's house" would tell what the hero mustn't know (4.6), and be wrong after she has moved. One function adds the household for a hero who knows it, also where a text names the place somebody is at: what is told of a quest (`dialogue/quests_told`), or where a companion was told to wait. It takes the name from the door.
- **A change of its own,** `HomeOpened`, writes the row: name, kind of ground, `access: private`, who lives there (`residents`), its door, and a road to the place the lot is nearest to. It writes no `owner_id`: `whose_place.owner_of` believes a written owner before whoever lives there, and would go on naming one who moved away years ago. Only the hero's holding writes one, and takes it away again when it ends, as today (`_owned_place`). It can't be `PlaceRaised`: that one takes only the next number of a building raised in play, and what is taken down can't come back.
- **Its walls are fixed in the same turn** (5.1), whoever or whatever opened it. The turn adds them and not the rule (3.3): a house that burns before anybody has been inside needs walls to come back to.
- **Its row says who lives there** because the rules for places read only the world (`whose_place`). `DwellingSet` and `HomeOpened` write row and part together, and a test compares them after every turn of a long play.
- **It isn't listed among the ways.** The square mustn't offer thirty doors. The road carries the mark `door`. One function gives a place's ways without such roads, and `routines.paths_from`, the scene's list (`session/turn/scene.py`), the page's exits and the narrator's prompt all use it. A home the hero knows can still be named, typed, clicked on the map or chosen under *People's houses*. One they don't know is as unknown to the reader of their words as a hidden place.
- **How many: no number is ever a reason not to open one.** If at some count burglars and fires had to look elsewhere, houses nobody has been in would be safe from then on, against Q-1255, and the town would be another because of what the hero did before. **But they add up,** since none is ever closed again. A town has about one fire in 500 days, a city one in 300, and a play of 400 days had three burglaries. At that rate ten thousand days bring some 75 burglaries, and 20 to 33 fires in each town, besides quests, other undertakings and the hero's visits. A burglary that is called off leaves an opened house too, and no other trace.
- **What is watched instead is what they cost,** in two ways. T4 measures a campaign with 200 homes open. And it plays **ten thousand days** in each shipped world, with three seeds each, since one run may be a lucky one; once, outside the everyday tests, and counts the opened homes by cause and by what has become of them (lived in, empty, in ruins). If more than 200 are open at the end, the measuring is done again with that many. Measured are the size of the document, saving and loading, the turn, the question who is in a house, the rules that go through all places, and the kept maps.
- **If saving and loading cost too much** (section 8), the rows of homes go into a part of the document of their own. Going through all places doesn't get dearer with them, because of the next rule.
- **Homes are left out unless a rule asks for them.** Some fifty loops in about forty files go through all the world's places today, and each of them would meet the homes as well: a stranger's kitchen as a place to trade, to travel to, to set a story in. So T4 gives three ways to ask, and no others:

  | Asked | Gives | For whom |
  |---|---|---|
  | **The world's places** | All but homes | Markets, travel and ways, meeting places, stories and creatures, what the model is told of the town, every list of names |
  | **The home behind a door** | One home, by its door, or none yet | Whoever has a door in hand: a visit, a knock, a quest, where somebody lies ill |
  | **Places and homes** | All | Fire and damage, repair, burglary, who finds what, prisoners, who is in there, whose it is, the map's drawing, a home's row when people move |

  Reading one place by its id stays as it is, for a home too. What the page shows of homes goes by what the hero knows (4.6), whichever way it was asked. **All fifty are gone through in T4, each with its answer, and a lint rule then forbids a loop over the raw places anywhere else.** It starts at none, not at a number that is to fall.
- **A house that has become a place never becomes a number again:** too many things point at places.
- **Why an event opens the house** and isn't worked out on the number alone: who finds a theft, who mends a house, who is driven out of it are rules about places. A second set of them for numbers would have to say the same for ever.

**What the existing rules say about such a row.** They ask whether a place *came in play*, and mean different things by it:

| Asked | A home | A public ground (3.4) |
|---|---|---|
| `came_in_play`: was it made after the town? | Yes: it is no part of the unit whose people are made, and no market's anchor | Yes, the same. Asked about itself it gives its town (`land.settlement`) |
| `is_wild`: does nobody live here? | No, by its id | No: it lies in a town |
| `built_of`, `bought.empty`: raised in play, and for sale if nobody's? | No. An empty house is sold through `dwellings`. One the hero has bought: yes, as any building of theirs | No |
| `buildings_of`: can it burn, be damaged, be mended? | Yes | No, it is open ground |
| `base_graph`, `with_raised`, `lots_of`: is it laid over the town, on which lot? | Yes, on its own lot | Yes, left out of the base graph and put back as `ground`. It takes no lot: the plan draws it, or in an old town the edge of the map |
| Can the model draw a plan for it (`designable`)? | Not by itself (section 5) | No |
| Is it a place where one can meet, that a story or a creature can be given? | Only as somebody's home | Yes, as any public place |

### 4.4 A number or a place: the same evening

**Whether the hero has ever been inside must make no difference to anybody else.** That holds only if every rule that asks for a home gets one answer for both. So there is **one resolver, and it is the last step, not the first:**

- **In a day, a step at home says `HOME`, always,** whether the house is a place or not. `days_of`, `usual_days` and the written days never name the home's place. So whoever reads days, and passes over `HOME` or compares with it, needs no change and finds no difference.
- **`whereabouts` names the door, never the place.** It gets a new field, `Whereabouts.door`: in which numbered house somebody is. (Whoever lives in a place of the world, over the inn or in the barracks, is at that place, as today.) For whoever is in a numbered house, their own or another's, `location_id` stays empty, **as it is today, and also when the house has become a place.** So whoever reads it needs no change: a guard at home still isn't fetched, a quest's record still doesn't say "at the third house in Well Lane" to somebody who has never heard of it, and the index of where people were last (`npc_index`) never holds a home.
- **A house that can't be used is nobody's door for the time.** `whereabouts` looks today whether the place somebody is at is out of use (`out_of_use`), and for an empty place that is never so. For a door it asks the place behind the door. So the lodging of those who live there (`DwellingSet`) is written together with the fire, and that night they are at the door they lodge at.
- **What decides the door,** in this order: the house they are kept in (by a talk with the hero, as a prisoner, told to wait there), the house they are visiting, their own.
- **Whoever means the inside of a house asks for it:** one function gives who is in a house, by its door or by its place. Every comparison of `whereabouts` with a place is one of two kinds: it means *who is in there*, and goes through that function, or it means *who is out in the open*, and says so in a word beside it. There are some fifty-seven calls of `whereabouts`. **The full list is made in T3 by a search,** and a lint rule keeps new comparisons out. Known today to mean the inside:
  - who is with the hero: `present_at`, `present_now`, and the page's list (`rpg_npc_spatial_routes`);
  - who sees or hears something there, who comes in, and who sets out for it: `crime/notice.present`, `arrived` and what else it compares, `crime/scene`, `crime/places`, `trespass.staying`;
  - **who finds what happened there:** `crime/discover` (a theft, a killing) and `word/day` (a body). Without it nothing done in an opened home would ever be found by those who live there;
  - **who watches a prisoner:** `intrigue/captives.watching`;
  - whose bed the hero is given: `family/help.bed_here`, which compares the sleeper's place with the hero's and asks `home_of` besides;
  - who is driven out by a fire (`condition.turned_out`, which goes by the index today and would find nobody; asked **before** the fire is written down, because afterwards they are at the door they lodge at), and who is there while something is cleared (`places/clearing`);
  - an undertaking in that house: its step, how many are awake there (`undertakings/steps._awake_at`), and what the hero sees of it (`undertakings/view`);
  - who is about to talk to in passing (`ambient_talk_topics`), and who came or went before the hero's eyes (`session/turn/world_tick`).

  **Whoever slept there and got up counts as having been up there.** The law's tick asks where people are only at the end of a piece of a turn, and a turn is cut only at midnight (`session/turn/world_tick`). Somebody who is at home just for their sleep is at work the minute they wake, and would never find what was stolen in the night. So `discover` and `staying` also take in whoever woke in that house during the piece.

  To be decided for each in T3, as they may mean the open: the watch on duty (`crime/watch`) and whoever follows somebody home (`intrigue/following.sets_out`, which already says "a house" for a home that is no place).
- **Whether two people are in the same spot** is asked of one function: the same door, else the same place. No rule compares the places of two people at home by itself. The same goes for somebody in the hero's scene: whether their day has them here is asked by door when the scene is in a house, and then they do what their day says (today that is a comparison of two places, and would leave them standing about in their own kitchen).
- **A fire in the street** is seen by the neighbours too: whoever is awake at a door nearby can be the one who finds it, whether that door is a place or not. Today nobody at home ever is (`crime/discover`).

Who reads days and passes over `HOME`, and stays as they are (each is held by a test): `social/ties._regular`; `social/meetings` (`keep_away`, the free hours); `powers/learning._mostly`; `quest/progress._comes_to` and `quest/record._where` (a quest never sends you to a home because somebody sleeps there; only one that names a home does, 4.3); `party/join._routine_place`; `occupation`; `dialogue/reach`; `crime/notice.asleep`; `family/help._sleeping` (but not `bed_here`, which uses it: above); `rest.home_near`; `routines.next_out` and `_never_out`; own time's plan of a day.

Who asks about homes today, and what they get:

| Who asks | Today | From now on |
|---|---|---|
| **Where somebody is**: `whereabouts`, `AT_THEIR_DOOR`, `_within_gates` in `routines`; `map_people.people_at_home`; `character/now` | "At home", nowhere | The door besides; the map draws them at that house, for a hero who may know it (4.6). `AT_THEIR_DOOR`, which today puts somebody who is never out into the square when a quest asks for them, stays only for those who have no door: whoever has one is at home, and can be knocked for |
| **Who sleeps here, whose is it**: `whose_place.sleepers`, `owner_of`, `household`, and with them `crime/places`, `trespass`, `strongbox`, `locks`, `arson`, `intrigue/doors`, `leisure`, `places/condition`, `dealings`, `talk`, `works`, `powers/trail`, `undertakings/moves` | From written days in the world alone | `sleepers` adds the row's `residents`. It leaves out sleep on open ground, by the same reading as 4.1: it reads the written days, and Elara's "bed" there is the market square. Then these need nothing of their own for the question whose house it is. Who is in it at the moment is the question above |
| **Who is one household**: `acquaintance.household` and `sleeps_in`, `family/help.household_of`, `undertakings/finding`, `word/` | A written word, or one building to sleep in | `dwellings`: the same door. A lodger is no kin and no household, but knows whoever lives there |
| **Who is next door**: `social/ties.neighbours` | A block by seed | The doors nearby |
| **Where the ill lie, are visited and cared for**: `health/sick.bed_of`, `health/asked`, `family/help.home_of` | A place where there's one, else the place they work at | The door; a call by the hero opens it |
| **Where one can meet**: `meeting_places.point` and `open_for`, `social/meetings._place_for`, `social/together` | A home in no place counts as at the market's anchor | The door, open while somebody of the household is up |
| **What can be robbed or burn**: `undertakings/kinds/burgle.targets`, `crime/others`, `crime/chest`, `places/causes.candidates` | Places only | Doors as well as places, in one order by the door's id, whether a place or not (Q-1255). **Only the choosing works with doors.** `HomeOpened` is written together with the beginning of the undertaking, since a burglar looks the place over on two days before the night (if they give it up, the house stays a place and nothing was taken); for a fire, together with the fire |
| **Fields the authors wrote**: `home_location_id`, `home_id`, `home` | Read by some twenty rules, each for itself | Read by `home_of` only, first of all, **and only when they name a building**: one that names a whole town says where somebody belongs, not where they sleep. The twenty ask `home_of`. The full list is made in T3 by a search, and a lint rule keeps new ones out |

**One rule for minutes.** The way from door to door is worked out from where the two stand on the plan, four squares a minute as the hero walks in the pixel view, at least one minute and at most thirty (`MEETING_REACH`), so nobody in a town is out of reach of the rest. For doors in the lanes or in a district it is the ordinary way inside a settlement, ten (`SAME_SETTLEMENT_WAY`). It asks the door, never the place. The road of a home that became a place is given the same number.

**What people do with it** is in [peoples-own-time.md](peoples-own-time.md), 3.3 and 3.4: a visit keeps the door (`home:<settlement>:<door>`), and it is read when somebody asks.

### 4.5 At the door

| | What happens |
|---|---|
| **Somebody is up** | They open. On the step you can talk, ask, give, trade a word, as anywhere. It takes the minute or two that talk takes |
| **You'd like to come in** | They ask in whom they are friendly with, whoever they asked to come, a companion of their kin, a healer to somebody ill, and somebody with business in the house. Others hear a reason in their own way. By the rules of standing, never by a roll that can be repeated |
| **After ten at night** | Only friends, and need |
| **Nobody answers** | You are told what can be seen: dark windows, or a light and no steps. A neighbour who is about can say where they went ([peoples-own-time.md](peoples-own-time.md), section 6) |
| **Without asking** | Lock, window, witnesses, whose things: the rules of crime, as for any private place |

- **Nobody asks at their own door.** Whoever lives or lodges there comes and goes, and so do townspeople who call on each other; no rule checks them. The hero goes freely into a house of their own, and into the home of somebody who travels with them, as now (`crime/places.let_in`). The second opens it like any other visit.
- **Being asked in lasts for that visit,** and it is kept where visits are kept already: the law's one row for where the hero is and may not be (`VisitChanged`) gets one manner more, `asked`, with who asked them. While it stands, `crime/places.let_in` lets the hero in, and nobody there takes them for an intruder. It ends when the hero leaves.
- **And when they are told to go.** Somebody of the household has had enough; or the last of them goes to bed or out, **and says so first.** A wait or a sleep the hero has begun stops at that moment, so nobody becomes an intruder while time passes. Then one of two things:
  - **A friend offers a bed or a floor.** The visit stays `asked`, with one word more for the offer, until the morning. Saying yes, lying down, or sitting by the fire for another hour is all the same: the hero is a guest.
  - **The others say good night,** or *please go now*. The visit is marked `warned`, with the minute and with who said it.
- **Ten minutes to say goodbye.** A word at the door, putting on a coat, a last question: none of that is a crime. Today's rule for an intruder (`trespass.still_there`: any later turn but leaving) would be too hard on a guest.
- **Still there after that,** they are where they may not be, and an act of trespass is written at that moment, open. The law's tick does it at the tenth minute, before it asks who is there (`trespass.staying`), so that the two never come in the wrong order, and it asks where everybody was **at that minute,** not at the end of the piece. **If whoever told them to go is still up and there,** it has that one decision in it, *asked them to go* (`WARN`), and `still_there` lets them report it, as it does now. **If they are asleep or have gone out,** they don't know: the act has no decision and names nobody as present, so whoever wakes or comes home finds the hero there and makes up their mind then, once (`trespass.staying` passes over everybody an act names already). **They decide as if there had been no warning,** since they know of none: today a visit marked `warned` turns every *asked them to go* into a call for the guard (`trespass.found_by`), and that is meant for whoever gave the warning. The act isn't written by `entered`: that one is for somebody who walks in. It asks everybody awake anew, and it says "You go into the house" to a hero who has been sitting there for hours. From there today's rules apply. Whoever knocks again another time, even the same evening, is a caller like any other.
- **The next day means knocking again,** except where somebody told you not to bother. That is one word more in the household's row in `dwellings`, and `let_in` reads it.
- **You can stay the night with friends,** where there's a bed or a floor. What they think of it the third time is theirs to say.

### 4.6 What the hero knows

A house is "a house" until the hero knows who lives there: by being told, by seeing somebody they know go in, by having been there. Then map, page and words use the name. Asking *Where does Hanne live?* is an ordinary question, and most people answer it, though not to everybody.

**It is kept by person, not by house:** *Hanne, this door, known since that day.* A change of its own writes it, `HomeLearned`, one row for each person, and a new door takes the place of the old. So three things stay apart:

| | What the hero has | What is shown |
|---|---|---|
| **The door** | Anybody can see it from the street | "The third house in Well Lane" |
| **Who lives there** | Rows that name this door | "Hanne's house" |
| **Whether that is still so** | The day it was learned or last seen to be true | After thirty days: "Hanne's house, when you were last there" or "as you were told" |

- **When people move, the hero isn't told by the map.** Hanne moves away while they are on the road, and a family they don't know moves in. The house goes on being shown as Hanne's, as they last knew it, in the same words it would have if she were still there: if her name vanished, that would be the news. Nothing says that others live there. She isn't drawn at her new door either, because that one they don't know. **A person is drawn at home only where they are and where the hero knows them to live.**
- **How they find out:** they knock and somebody else opens; they go in; somebody tells them; they meet her and it comes up. Then the old row goes, also when they don't learn where she is now or what the new people are called, and the house is "a house" again until they do.
- **Words go by the same rows.** What the narrator and the page say of a house before the hero has knocked is what the hero knows. Who opens is the truth.
- **That a house is empty** is learned as well: by trying the door, by asking, or by asking what is for sale.
- The hero's own household and whoever travels with them tell them, so for those it is always true.

**The rest is not told by accident.** Map, plan and windows are drawn for the hero, by the server: a door the hero doesn't know is sent as a house, without a name, a household or a trade. **Names, lit windows and the marks of damage are laid over the drawing** for this hero and this hour, as marks of damage are today. They are never part of the kept drawing of the town, which changes only when something is built, ruined or moved into: otherwise it would be drawn anew for every lamp.

**Lit windows are shown for all,** since anyone can see them: a home with somebody awake in it, after dark. That is true to the last window, and it says a lot about a street at eleven at night (Q-1246).

## 5. A room behind every door

The owner's question was whether interiors should be made when the hero first visits. **The answer: the plan costs nothing and is always there; what costs something waits until you go in** (Q-1241).

| | When | By whom | Cost |
|---|---|---|---|
| **The plan of any building** | When it is looked at. The same seed gives the same room. For a home the hero has never been in it is the plan of *a house* of that size, with nothing in it that is anybody's | Code, as today for unnamed buildings | None: nothing is saved, no model |
| **The room the hero walks into** | With the turn they enter; a home's walls with the turn it is opened (4.3) | The same plan, saved from then on, as today for a drawn room (Q-63); its walls and its pieces apart (5.1) | One grid |
| **A few words about it** | With the narration of that first visit | The narrator, from what is in the plan | No call of its own |
| **A plan of its own design** | On the first drawing of a place **the world has named**, as today (Q-16) | The model, in the background. Until then the code's plan stands | One call for each named place |

**A design adds nothing to the world.** What the model answers names a size, floors and furniture. Walls, doors and paths are laid by code, and whatever else it says is dropped (`checked_design`), as now. A chest it draws holds nothing, and a door it describes leads nowhere. What can be opened, taken, or left by comes from the campaign's own rows.

**Homes get no designed plan by themselves.** There may be hundreds, a call for each would cost time and money, and the player would wait at every door. Whoever wants one for a house can ask for it, as for any place now.

### 5.1 So that two homes aren't alike

The plan today knows only "house". **Once the hero has been inside,** it is told who lives there:

- **as many beds as people,** a cradle, a bed in the kitchen for the lodger;
- **their work,** if they do it at home: loom, bench, books, a rack of tools;
- **what they like** (own time, section 5): a rod behind the door, a fiddle on the wall, pots on the sill. One thing for each of the two people it says most about;
- **how well off they are,** from the trade: one room with a hearth, up to a hall and four rooms;
- **the world's setting,** by the furniture sets that exist: hearth or heater, chest or locker.

**It tells what is true, and it is true whether the hero knows it or not.** What is in a house comes from the house and its people. What the hero knows decides only what they are shown.

Someone who looks round Hanne's room before they know her learns that she weaves, has children, and that somebody fishes.

- **From the street you see a house.** Whoever opens the plan of a home they have never been in gets walls, a hearth and a table, and no beds to count. So the map gives away nothing that 4.6 keeps back.
- **The walls are the lot's.** Today a room's seed is its map's id, and its size grows with what stands in it, so the same house would be another room once it is a place, or once a child is born. For a home the seed is settlement and door, and the size comes from the size of the lot: small, middling, large (a door in the lanes, which has no lot, is small). What is put in has to fit: beds first, then the work, then the rest, and what doesn't fit is left out.
- **Two layers, kept apart.** The *shell* is the outline, rooms, floors, door, windows and hearth. It is saved in the turn the house becomes a place, by a visit, a fire or a burglar (4.3), and not worked out again, so that a later version of the maker moves no wall either. The *pieces* are laid in the saved shell. If people move in or out, if a child is born or a trade taken up, the pieces are other ones from then on, and the shell stays.
- **A burnt house looks burnt.** An opened home is a building like any other: in ruins its inside is the ruin code draws today ([building-and-places.md](building-and-places.md), 8.4), and after the rebuilding the old shell comes back. Damaged or shut, the room stays, with the mark and the words every building has.
- What can be taken, and what it is worth, is a matter for the rules of crime and the goods people own (`homes.GOODS`). Furniture is scenery.
- One floor. Stairs, cellars and attics only where the world names them.
- Sheds and barns have a plan as well: straw, tools, sacks.

### 5.2 Workplaces and empty houses

- A workshop, a store or a stall that belongs to a household has its plan with that work in it, and becomes a place by the same rule (4.3).
- Public grounds, houses and sheds are left out of what the model draws by itself (`map_drawn.designable`, which takes any place with a description today).
- An empty house is bare: a hearth, dust, something that was left behind.

## 6. Cities without a town map

In a city world like Vesper-9 most venues stand in districts, which are regions with streets between their sites. They have no lots.

1. **First, homes** (step T6). A district gets blocks in place of houses: two to four, with a name or number, by its terrain and wealth. A home is a door in one: *Block 4, eleventh floor, C*. The same part, the same knock, the same rule for becoming a place. **The floor is part of the address and nothing else.** The way there is the ordinary one inside a settlement (4.4), and the hero is at the door: no lobby, no lift, no stairs, no corridor. A district has no lots; the door's number is counted through its blocks. A flat is small and is drawn from a flat's plan. A made district has 25 people at normal density, so eleven doors, in a table row of its own.
2. **Later, streets** (step T7, Q-1245): a district drawn as ground of its own, on which its venues and blocks stand. It changes how one gets about in a city, so it needs its own look and a word from the owner first.

A place in such a world that the atlas calls a town, like Lantern Street, gets a plan with the shape *Blocks* like any other town.

**Genres are data.** Kinds of building, what they are called and where they like to stand are tables by setting. A station's ring with cabins or a camp of containers is a shape and a table more, and no other rule (AL021).

## 7. The pixel view

Both views draw one town from one plan. [pixel-view.md](pixel-view.md) says the same from its side: where streets, houses, gates and homes are belongs to this note, and it draws whatever the town's map says, at the size the map has.

| What the pixel view needs | From here |
|---|---|
| The grid of the streets | The town's map, drawn from the plan (3.3): lots, streets, gates, water, the side each door is on |
| A house that can be knocked on | Its door's id (4.3). Until T4 a building that isn't a place is shut there and says so |
| People who walk home in the evening and go in | `whereabouts` with the door (4.4) |
| Rooms | The same interiors, with a size that stays (5.1) |

**The order.** It puts T0 and T1 before its own streets (its Q-1247; the owner agreed on 2026-12-31): otherwise walking is judged in towns that are all laid out alike, and the towns visited meanwhile keep that layout for good. Nothing that has begun is moved: a visited town keeps its map.

Districts have no streets there until T7: a drawn strip of ground stands for them.

## 8. State and cost

| What | Where | How big |
|---|---|---|
| `town_plans` | A part of its own, one row for each town, written once | 1 KB for a hamlet, 6 for a city |
| `dwellings` | A part of its own, by settlement and door | 30 short rows for a town, written when people move |
| Homes that became places | Rows among the world's places, as for buildings raised in play (4.3 says when that would change) | One for each house opened, and its walls; measured with 200 and after ten thousand days |
| Two public grounds | The same | Two for a town that has none, old plan or new |
| The hero's knowledge of who lives where | Among what the hero knows of people | A door and a day for each person whose home they know |

- **A new version of the campaign's document,** with an upgrade that adds the two empty parts. Loading changes nothing else.
- **In campaigns under way** people get homes too, by the rule for a town with the old plan (4.1), in the first turn in which the hero is there. Nothing on the map moves. Some buildings that were nobody's become houses.
- **An ordinary turn costs nothing more** than one look-up for each person at home. Making a plan may take 50 ms once, on an arrival. Knocking is an ordinary talk turn.
- **What is measured:** the turn's overhead is over its limit already (184 to 204 ms where 150 is allowed). No step may add more than 2 ms to it, measured on a town of forty people and a city of 120, and from T4 on with 200 homes open. If the overhead is still over its limit when T1 begins, that is put right first: it is step A of [pixel-view.md](pixel-view.md) (its Q-1270), a step for T1 as much as for that note.

## 9. The order

After the pixel view's town, and together with people's own time: **homes come before evenings are switched on.**

| Step | What | Done when |
|---|---|---|
| **T0. A page of towns** | The maker of plans as a pure module with its tests, and a page that draws thirty towns side by side, from the shipped worlds and from seeds. Not joined to the game | **The owner looks: would you know each again?** Names covered, they pair eight of ten with their descriptions. The same town for a quiet, a normal and a busy world is one town, smaller and larger: shape, gates, main street and square are the same, and none of the three has a lane that leads nowhere, a house cut off from the rest or a building nobody can explain. The count behind 2.3 (3.1) |
| **T1. Plans in the game** | `town_plans`, launch and first arrival, both readers (`map_drawn`, `map_world_integration`) and the lots reading it, public grounds in the towns that get a plan | A new campaign in each shipped world; an old one, unchanged in the towns it knows; building and buying still work; the map looked at before the first arrival is the one found on it. Frost Haven, Valecourt and Cinderhold get a plan. A test world with a town drawn whole keeps every lot as it was drawn |
| **T2. Both views** | The pixel view's streets from the plan | The same town in both |
| **T3. A home for everybody** | `dwellings`, `home_of`, the resolver and every reader of 4.4 but the last two rows' new doings, moving, the lots people live on. For a town with the old plan, in one turn and in this order: its public grounds, the lots of what was found there, its homes. Own time's evenings are planned after that | A year in one town and in one with the old plan: nobody without a home, no child alone, every household under one roof, the hero can still build. The count over 200 seeds (3.1). No reader of a home asks anybody but `home_of` |
| **T4. Doors** | The three ways to ask for places, before any home is one (4.3). `HomeOpened` with the walls of the house (5.1), `HomeLearned` (4.6), knocking, being asked in, *People's houses*, robbery and fire at doors | You visit somebody in the evening, and the next day a burglar's evening goes by the rules of crime. At a house that is still a number: a fire, a burglary, a deathbed the hero is called to and a caller each come out right. The cost with 200 open, and the ten thousand days (4.3) |
| **T5. Rooms** | The pieces, by household | Five homes next to one another: from the rooms alone one can say whose is whose. In the homes opened before, the walls stay |
| **T6. Flats** | Blocks and doors in districts | The same in Vesper-9, without one line of the rules changed for it |
| **T7. Streets for districts** | Its own note first | Q-1245 |

**With own time:** 0a and 0b don't need homes. T0 to T4 come before 0c (evenings), T5 and T6 before 0f, its week in each world. T7 comes when Vesper-9's next activity does.

**After T1, T4 and T6 the owner plays.** Each step works by itself, and with T1 alone the towns are better already.

**Tests that hold from T4 on:**

- in 200 seeded towns of each size everything in 3.2 holds;
- a plan that was saved gives the same map after the maker of plans has been changed;
- every made and every written person has exactly one home, or a reason why not (on the road, in a cell, with the hero, in a camp in the wilds, and until T6 in a district);
- **a theft, a killing and a prisoner in a home that has become a place:** the first two are found by whoever lives there, once they are up, and the third is watched by whoever sits there; the same three in a building of the world come out as before;
- in each shipped world nobody's home is a square, a town or other open ground, but for the camps, which are listed by name;
- a hero who takes the bed a friend offers is no intruder in the night or in the morning, and one who says goodbye after a good night isn't either;
- a house that burns turns out everybody in it, also one nobody had ever been in;
- **with 200 homes open** a house that is still a number is robbed and another burns, and both go as they would have with none open;
- which shape a town gets is the same whichever towns were visited and saved before it;
- a house that was still a number burns, is mended, and is then visited for the first time: its shell is the one saved on the day of the fire;
- a burglary given up before the night leaves an opened house with everything in it, and nobody who thinks they were robbed;
- a home keeps its shell when its people move, when a child is born, after a fire and a rebuilding, and after the maker of rooms has been changed;
- a design that names a door, a treasure or a person adds none;
- the hero is in somebody else's home only by being asked in, with a key, with somebody who lives there, or by an act the rules of crime know. Whoever lives in a home goes in at any hour, unasked, and so does the hero in a house of their own;
- an opened home whose people move away or die is nobody's: its row names none of them, and the hero can buy it or a newcomer be given it;
- a house the hero bought stays theirs while it stands empty for a year in which newcomers come, a couple marries and a house burns; sold, it is given to the next who needs one; and nobody can buy one a household lives in;
- who speaks for a household stays the same when somebody marries into it, when a child is born, and after saving and loading;
- **Hanne moves away and another family moves in while the hero is elsewhere.** They come back not knowing. The map, the page and the prompt show the house as it was known, with the same words as if she still lived there, and name neither the new people nor her new door. They knock: somebody else opens, and her name is gone from the house;
- no list of places to trade, to travel to, to meet at or to set a story in has a home in it, with 200 open; a fire, a burglary, a repair and a prisoner find theirs;
- in a town drawn whole by its author no barn, hall or store is ever somebody's home;
- several children taken in by one household each keep their own carer, also after the household moves;
- two flats on different floors are the same way off, and the hero is never on a stair;
- `whereabouts` and the page agree on who is at home, at every hour of a week;
- **a week in a town played twice, once with every house a number and once with every house a place, is the same week:** the same evenings, meetings, ties, illnesses and robberies;
- **the map of a town with the old plan doesn't move.** A campaign saved before this change is loaded; its town's map, the page's and the turn's, is written down: every building, lot, gate and road. It is upgraded and its people get homes, and both are compared; and again after the hero has arrived in another town, after somebody has moved house, and after a place was found elsewhere. Two things are compared, each for itself:
  - *the ground:* roads, gates, lots and their numbers, the spot, size and door of every building, the world's own places. **All the same.** Only the public grounds at the edge have been added;
  - *what a building is called and drawn as:* changed only for lots a household got, and only into a house or that household's workshop. Names and windows are laid over it;
- people made for a world before this change are all there in a new campaign of it;
- whoever has never been in a house is sent nothing about who lives there;
- no town shown to the player with a plan has a smithy, an inn or a healer that is neither the world's nor a household's;
- no name of a world and no word of a genre in the rules.

## 10. Against what was decided

| Decided or built | What changes |
|---|---|
| Homes are abstract (Q-27) | **Reopened by the owner's wish of 2026-12-31.** Everybody has a house with a number. It is still no place until it is needed, which was the reason for Q-27 |
| Named places are designed by the model on first drawing (Q-16) | Stays. Homes aren't, unless asked |
| Raised places keep their lot; one a later plan has no lot for is listed (building-and-places.md, 8.4) | Can't happen any more in towns with a saved plan. For the others it stays |
| Bought houses take an unnamed lot, homes last (9.2) | They take an empty house first, then open ground, and never a lot somebody lives on |
| No nameless passers-by (Q-1160, decided) | Holds, for windows as well |
| Maps stay drawn by code, no pictures in play | Holds |
| A town the hero has visited keeps its layout for good (pixel-view.md, section 3) | The same, Q-1242 |
| A stranger's visit is the law's row (crime-and-law.md, section 6) | The same row also keeps a visit the hero was asked to (4.5) |

## 11. What could go wrong

| Danger | What is done |
|---|---|
| **Towns look made by a machine** | T0 is only for that. Few shapes, each worked out well, and the land decides. If the page doesn't convince, nothing is joined to the game |
| **A big town is empty** | Few houses, near one another; the evening's measure of own time (3.6); nobody invented |
| **It takes long to get about** | Going to a door is one act and costs the minutes the way takes, as today inside a settlement. The map shows where one knows somebody |
| **The list of ways overflows** | Homes stand apart from it, known ones only |
| **Every turn gets dearer** | Houses stay numbers until opened; two small parts; 2 ms at most, measured with 200 open and after ten thousand days; rules that go through all places don't meet homes, and there is a cure for saving (4.3) |
| **Visiting becomes a chore** | Nothing important is only behind a door. Whoever is at home answers the door |
| **Homes are robbed one after the other** | Private places with sleepers, witnesses next door, and the watch: rules that exist. How often a burglar goes out isn't changed; there are only more doors to choose from. That a street is robbed every night is looked at in T4 |
| **The two views part** | Both read the town's map. T0 and T1 go before its streets (its Q-1247) |
| **A reader of homes is forgotten** | The same week played both ways (section 9), and a lint rule |

**Left out:** several floors one can walk on (a flat's floor is a word in its address); walls the player moves; rents, tenants and dealing in houses (that is the activity *building and housing*); streets with traffic; a town that gets a new plan because it grew (it builds on open ground); pictures.

## 12. Questions for the owner

All **decided as recommended** by the owner on 2026-12-31.

| Q | Question | Decided |
|---|---|---|
| Q-1240 | **How big should a town look?** As many houses as there are households with real people (a town some 30 buildings), or as many as such a town would have (a hundred and more), most of them with nobody you can meet? | As many as have people. A door behind which nobody lives is what you want to be rid of |
| Q-1241 | **When are interiors made?** | Every building has a plan from code from the start, at no cost. It is saved when you go in. Only places the world names get a design by the model, as now |
| Q-1242 | **Which campaigns get the new towns?** | New ones, and in those under way the towns you have never been to. A town you know stays as it is, but its people get homes |
| Q-1243 | **Who is asked in?** | At the door you can talk to anybody. Inside: friends, those invited, those with business there. At night only friends, and need |
| Q-1244 | **Are there empty houses?** | Yes, one or two in a town. The hero can buy them and newcomers move in |
| Q-1245 | **Do the districts of a city world get streets of their own?** | Flats with doors now, streets later with a note of their own. It changes how one gets about in Vesper-9 |
| Q-1246 | **Does the map show who lives where from the start?** | No. You learn it. Lit windows are shown to all |
| Q-1255 | **Can houses you have never been in be robbed, or burn?** Today townspeople's crimes and fires only touch places, so everybody's home would be safe until you step into it | Yes. Otherwise your visit is what makes a house unsafe |

## The test of success

You haven't been to Aldermoor for half a year. You come over the bridge, and without looking at the map you turn left at the well, because that is where Hanne lives. There's light in the window. Her son opens; he has grown.
