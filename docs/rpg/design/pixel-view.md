# The pixel view: walk every place in the game, and fight there in turns or in real time

Status: **eleventh draft, 2026-12-31: the plan for the full implementation**, reviewed by a Claude agent alone (Codex had no usage left): satisfied
with the eighth draft after six rounds. The ninth added the three small points of that last round. The tenth takes in a second outside review, "approve with minor amendments", and the eleventh a third,
"approve with targeted amendments", each point checked in the code first; no agent has read these three. Nothing in the game is built. The fight bench is built outside the game and the owner is satisfied with it. What each review
said and what was done is in [pixel-view-reviews.md](pixel-view-reviews.md). The questions are in section 14; all are decided but two small ones the tenth draft brought, which are taken as recommended until the owner says otherwise. The owner has not yet asked for it to be built.

The owner tried five things on a page outside the game: a hand-made pixel town, nine towns drawn from the game's own map
data, a box where the model draws anything typed, live events, and a fight in turns and in real time. Then, 2026-12-31: "lets
write the plan for full implementation". With it:

- On nameless passers-by: none, as recommended (Q-1160).
- On walking: "i think it should [use game time] or else i can walk forever and time doesnt change" (Q-1158).
- On which town: "in the plan we can implement all" (Q-1156).
- "in another session, im writing plan for town layout, npc schedules, so that could affect how towns are designed".

Code was read on the branch `after-hollowmere` (`c1fdfc5431` to `8190b46e4d`), which this is to be built on once it is merged.

## 1. What the player gets

You open a campaign you already play and press *Walk*. The place you are in is there in pixels, whichever it is: the town, the
inn, the mine, the camp by the road. Its buildings are the real ones, the people in the street are those who are really out at
this hour, and the snow is the snow that is falling.

You walk with the keys or by clicking. The clock moves as you go: cross the town and half an hour is gone, the shop you
were heading for may be shutting, and you are a little hungrier. Stand still and the world waits for you.

You go up to someone and talk, and it is the same talk as today, in the same text box. You go in at a door and you are in
the inn.

A beast comes up out of the mine. A shadow and a noise come first, and people run indoors. You can talk to it, give it what
it wants, lead it off, fight it, or leave it to the town. The smithy it broke is broken tomorrow, and the news travels.

If you fight, it is the game's own fight, **in turns** as now or **in real time**, where everybody acts at once and Space stops
time. Beaten foes can be left alive, and you decide what becomes of them.

## 2. What this is not

- **It doesn't replace the map.** The drawn (SVG) map stays the map. The pixel view is a second way to look at the same campaign and can
  be left at any moment (Q-1157).
- **It has no rules of its own.** The page shows and asks; the engine decides. What the trial page made up (its reputation,
  its rewards, its things taken) isn't carried over.
- **No image generator.** All art is drawn by code. One wouldn't fit on the graphics card beside the other models.
- **It doesn't plan towns or people's days.** Other notes do (section 3).
- **Left out:** walking the wild country between places square by square (a road stays a journey, 5.7), a phone layout (a
  phone keeps the map), and more than one player.

## 3. What belongs to which plan

Four plans touch the same streets. Each thing has one owner.

| Thing | Owner | What the pixel view does with it |
|---|---|---|
| Where streets, houses and gates are; a town's size; homes; rooms behind doors | [towns-and-homes.md](towns-and-homes.md) | Draws whatever the town's map says |
| Who is where at what hour, evenings, opening hours, who stands in | [routines.md](routines.md) now, [peoples-own-time.md](peoples-own-time.md) later | Shows them, and has them walk to a door when their hour turns |
| Farming, fishing, mining and the rest | [production-and-farming.md](production-and-farming.md), [activities.md](activities.md) | Lends the ground, the walking and the art (section 11) |
| **The grid of open ground, walking, the board, the art, real-time fights, incidents** | **this note** | |

Three rules keep them apart:

1. **One ground for every place.** The pixel view never reads a town plan, a room design or a site drawing itself. It asks for *the
   ground* of a place (4.1) and gets the same kind of answer each time. When towns-and-homes changes the plan underneath, the ground
   changes and nothing in this note is rewritten.
2. **Sizes come from the map, never from a constant.** Towns will run from 80 × 52 squares to 180 × 116. Every step here is
   tested at those four sizes from the start, on made-up maps until real ones exist.
3. **It doesn't decide where anyone is.** If a street is empty at noon, that is answered in the notes about people's days.

**The order.** Both other notes put themselves after the pixel view, by the owner's word of the same day. That works, with one
cost. Today every generated town has the same layout, and a town the hero has visited keeps its layout for good (Q-1242). So
walking would be judged on towns that are all laid out alike, and every campaign played in the meantime keeps those. The making of
the plans is pure code, needs no pixel art, and shows on today's map. **So steps T0 and T1 of towns-and-homes come first (Q-1247)**,
before a street grid of step 1 is stored in any campaign, and the rest of it stays after. The code of step 1 can be written
meanwhile, since it reads whatever map there is.

**Before both comes a step of ours, the quiet turn (5.6).** The turn's own overhead was over its limit when it was last measured, and
towns-and-homes says that is put right before T1 begins, "by whoever owns it then". This plan needs it most, so this plan owns it (Q-1270).

**To settle with the other session,** whose note isn't changed from here:

- The public grounds its plans add to a town (its 3.4) lie on the town's own plan, so that one can walk onto the green from the street (4.2).
- Its order of work names the turn's overhead as something to be put right before T1 "by whoever owns it then". That is step A of this note.

## 4. The ground

### 4.1 What a ground is

For any place the hero can be, one read-only answer in three parts. The game keeps them apart already; this names them:

| Part | What is in it | When it changes | Its stamp today |
|---|---|---|---|
| **Layout** | Size, squares (which can be stood on, block sight, give cover), the ground under them, buildings, furniture, water, trees, and where each way out is | Never. Another layout is a new revision beside the old one | `definition_revision` and its hash |
| **State** | What has changed on it: a door forced, a barrel gone, a building damaged | By a turn | New: a hash of what has changed on this ground, taken over both places it is kept in (below). `map_state_revision` won't do: it rises with every step of the hero's. A count won't either: undo would set it back, and the page could take an old state for the present one |
| **Live** | Light, weather, who is here and where, which doors are open at this hour | All the time | `overlay_revision` |

- **The stamp of the state says only "is this the same ground as the one I drew?"** Undo a forced door and it is again what it was before, and that is right: the page may use its old picture. It is never asked whether a
  command is new, late or sent twice. That goes by the campaign's revision, which rises with undo too, and by the command's own id.
- A walk or a fight names the **layout** it is on. A change of weather or light, or somebody passing, never makes one invalid.
- **What has changed is kept in the campaign, not in the map.** Undo gives back the campaign's document and, of the map, only the hero's square (`rewind.py`, `stood_at`). A forced door kept
  in the map would still be forced after the turn that forced it was undone. So it is a section of the document, with a row only for what has changed, named by the ground and the thing (4.2) and written by the reducer
  like everything else. One function lays it over the layout, as the fighters are laid over it today (`fighters_on_grid`), and the drawing, a walk and a fight all read the ground through that function. Undo, save points, history and export then
  carry it without anything of their own.
- **A building's damage is written in one place only,** the one that has it today: `place_works`, under the building's own id. The new section never holds a word of it. The function that lays the changes over the layout reads
  the building's stage there and works out what follows from it: rubble, a doorway that is blocked, a wall one can see through. So a repair mends the picture, the walk and the fight with one change.
- **What a layout was made from is kept with it:** which version of the maker, the town plan's row, and what has been raised or found in play.
  A campaign goes on using its layout when the maker is improved. There is a new revision only when one of those things changes, a house raised, say, and
  then only the lots concerned are drawn anew: every other square stays as it was. This differs from drawn rooms, which are compared with a fresh
  drawing in every turn and replaced when it differs. Damage and ruin are state, not layout.
- A **way out** is a square, what it is (door, gate, path, stair), where it leads if the hero may know that, and whether it is open.

**The server leaves out what the hero can't know**, before anything is sent. Not the page: what the page has been sent, a player can read.

- A building the hero doesn't know comes with its kind and no name. The map's town definitions do name every place today (maps.md,
  "Known limit"), so this read doesn't simply pass them on.
- A hidden way out isn't in the answer until it has been found. Until then its square is plain wall in the layout that is sent.
- Somebody who is hiding, or a creature lying in wait, isn't in it until noticed.
- **That somebody is here, and where they stand, are two things.** Today's list of who is here gives the first. The grid gives the second, and only for squares the hero sees now, except in a drawn room, where it is given for everybody.
  A person who may be known to be here can still be somewhere the hero can't see. So:

  | Who | In streets and rooms | In a mine, a ruin, a cave, a wayside |
  |---|---|---|
  | Out in the open, going about their day | By name and square (Q-1276) | By square only where the hero sees now; else by name, if today's list names them |
  | Here, but not in the open: in a back room, behind a shut door | By name only, as in today's list. No square, and no hint that there is one | The same |
  | Hiding, lying in wait, not yet noticed | Not at all | Not at all |

  In streets this gives away a little more than the hero's eyes would: who is round the corner. It is **a known place, not sight**: nobody can be aimed at, spoken to from afar, noticed or noticed by, because of it. Whatever asks about sight asks the
  ground. It is only people the list names anyway. The view looks down from above, and a walk of 8 seconds goes by without asking the server, so people
  would otherwise appear out of nothing.
- **What the hero hasn't seen of a mine or a ruin isn't sent**, as now (`unknown_cells`, a `?`). The page can only walk squares it knows. The server marks what comes into sight along the way, square by square, as it walks it
  (today the page asks for that by itself, outside the turn), and the answer brings the new squares. In a part never seen, walks are therefore sent sooner, before the squares known so far run out: with eight squares of sight, about every second and a half. Step 2 measures that too.
- **In a fight, the hero's eyes decide** for everybody, in streets too, as they do now (`world/map_observer_runtime.py`). They reach 8 squares on a grid today, and as far as the walls let them in a drawn room. Streets get the room's rule
  (Q-1275), or a foe ten squares down the street wouldn't be seen. That is a limit on what the hero is *shown and offered*. The fight's own sight has none: a shot goes as far as the weapon and the walls allow (`TacticalGround.sees`), so today an
  archer ten squares off can shoot at a hero who isn't shown them. **What the picture shows isn't what the hero sees:** a rule never asks what is on the screen.

| Place | Its grid today | What is needed |
|---|---|---|
| A room, a drawn interior | The drawing is the grid | Nothing |
| A site: port, mine, ruin, cave | Its own ground, square for square (Q-67, Q-77) | Nothing |
| A stop on the road | A wayside's ground (Q-83) | Nothing |
| A place with a written grid | That grid | Art for its ground |
| **A town's streets** | **None.** A small hand-made board, or nothing | **4.2** |
| A venue in a city world, like most of Vesper-9 | Its room is drawn; there is no street outside | 4.3 |

### 4.2 Streets you can stand on

A new pure module makes a settlement's grid from the settlement's own map, as `interior_grid` does for a room. It reads the map
that is there: today the assembler's, later the town plan's.

- **One square is 100 map units**, so today's town is 100 × 64. The size is the map's own.
- **Buildings** are walls, each with a **door square** on the side its map gives, or at its foot if the map gives none. A
  building that is a place in the campaign opens. Until towns-and-homes, the others are shut and say so.
- **Roads** are plain ground; off the road is grass, snow or mud by the land and the weather; water and cliffs can't be walked.
  A gate is a way out.
- **Street furniture** (a well, carts, crates, a low wall) is placed by a seeded rule and gives cover. It has to be in the grid,
  not only in the drawing: whatever blocks a step or a shot must be the same for both views and the rules.
- **One grid can hold several places.** A town may have a green or a riverbank that is a place of its own in the campaign, where people spend
  their evenings. So each square says which place it belongs to, and several places can name the same grid. Going over the line between two
  changes the hero's place, as today's change of place does, but without its minutes (they have been walked) and without narration. A walk ends
  at the line (5.4). What isn't on the ground, a roof garden or a wall walk, is a grid of its own with a stair as the way out.
- **What goes by the place, and what by the ground.** Much in the game ends when the hero's place changes. A step onto the green mustn't shake off
  the watch. So places on one grid are **one ground**, and a single function answers "is this the same ground?":

  | By the ground | By the single place |
  |---|---|
  | The watch that was called and an arrest that is due (`rules/crime/reach.py`), who can notice a deed, hiding (`hiding.ends`), beaten foes (8), an incident (9) | Who is listed as here and who can be spoken to, what the place is called, its opening hours, who may be there, a meeting that is to be held there |
  | The state of the ground: a door forced, a barrel gone. It is kept once, under the ground's name and the thing's, and never under the place the hero stood in. A damaged building is kept under its own id (4.1), whichever place it was damaged from | |

  Somebody across the line is still shown; a click on them walks over first. For that the people of *every* place on the ground are worked out for the drawing. Today
  `people_on_grid` gives none at all when the list of who is here is for another place than the grid's. The one place a saved grid names today (`location_id`) becomes the place it
  is stored under, and no longer says where the hero is.
- **Every thing on a ground has a name that lasts:** made from its lot or its street, its kind and its number there. The number belongs to the *spot* on that lot or street the seeded rule keeps for such a thing, whether something ends up there or
  not. It is never a count of what came before: not over the whole ground, and not of what was actually placed. So a neighbour more, a cart left out because it was in the way, or the maker doing its work in another order renames nothing. A new revision of the layout gives the same thing the same name, so a forced door stays forced when a house is raised
  next to it. A change to something the new layout no longer has is passed over, not deleted.
- **A fight** may go over the line. It keeps the place it began in, and the
  hero's place is set by their square when it ends. What it breaks on the far side is kept for the ground, like everything else. The rules that compare places today are listed in step 1, and each is put in one of the two columns.
- **Every door and gate can be reached.** It is made in this order: buildings with their doors, then the streets, then a check from the
  gate to every door, then the furniture. A piece of furniture that would cut one off is moved or left out. Houses, water and cliffs are
  never cleared away to make room.
- **A door that still can't be reached** is tried on the building's other sides. If none will do, the place stays reachable by name, as on the
  map, and it goes into the log. In a shipped world that fails the test; a campaign under way never breaks over it.
- It is stored as a map definition with a revision, outside the campaign document, as drawn rooms are. **An exported campaign takes along** every street layout its maps stand on, checked by its hash as drawn rooms are. Today only drawn rooms
  travel (`campaign_transfer.py`), and other grounds are made anew on arrival, which a newer maker would make differently. A hero already standing
  somewhere is carried over to the nearest open square, and a fight finishes on the layout it began on (Q-65). The rule for the nearest
  square exists with its order for ties (`local_map._nearest_open`); new is that when several are carried over, each takes a square of their own,
  the hero first and then by id.

**This changes the map view too, for the better:** a fight in the street is then fought in that street and not on a placeholder, also in
campaigns under way, from the next time the hero comes to a town (Q-1159).

**To be measured first:** one command of the fight rule takes about 20 ms on 100 × 64 squares. A city has 3.3 times as many. If
it takes more than 40 ms there, the search for ways is bounded to what the fighter's points can reach.

### 4.3 Districts of a city world

In a world like Vesper-9 a venue has a room and no street outside. Streets for districts are towns-and-homes' last step, with a
note of its own (Q-1245), and this plan doesn't get ahead of it. Until then, a venue's door shows the ways on, by name and minutes, as the
map does. Choosing one is today's journey, shown as a walk along the district's street: a drawn strip with neon and
rain, picture only. A place there that the atlas calls a town, like Lantern Street, has streets like any town.

### 4.4 The people

- Those shown are those the engine says are here at this hour, and nobody else. Each stands where what they are doing puts them (at a
  stall, by the well, at the gate), by the kind of rule that puts the innkeeper behind the bar (`map_posts.posts`), now for streets too.
- When someone's hour turns they are seen to walk to a door or a gate and go through it. **That walk is picture only**, and so is small
  movement about a spot. The engine has them at their next place from the minute it says so. Speaking to someone on their way out is
  an ordinary talk turn, and is answered as today if they have gone.
- **Clicking somebody who moves** follows them while they are in sight and at most 20 squares off. Otherwise the hero stops where they were
  last seen.
- **No nameless extras (Q-1160).** Anyone you can see, you can talk to. The map's rooms draw unnamed figures for a crowd
  today; this view leaves them out and the words say that it is full.
- They are drawn from their look records, by the trial's figure drawing. Companions walk with the hero.
- **Counted before step 3:** how many people are outdoors in each hour, in each shipped world and in a Hollowmere campaign. The number goes
  to people's own time, whose evenings are what fills a street.

## 5. Walking

### 5.1 It costs game time, by distance

| | Squares to a game minute | So |
|---|---|---|
| Streets, sites and waysides | 4 | Across a village of 100 squares: 25 minutes, some 20 seconds of play |
| Rooms | 16 | Across a common room: a minute |

First values (Q-1248), settled after a whole day played on foot in step 3: from the inn to a shop, two talks, another building, and
back. They fit what the worlds say: in the starter town the inn is 5 minutes from the square. A step at a slant counts 1.4, never cuts a
corner, and bad ground costs more: these are the costs the game's own way-finder has (`map_instance_runtime`), and no others are made up. Hidden, the hero goes at half the pace (5.5). The campaign's pace of time stretches them like every other minute.

- **The clock moves with the feet, never with the wall.** Standing still costs nothing, and neither does looking about or reading.
  Leaving the page open overnight changes nothing.
- **What minutes do, they do here:** the light goes, shops shut, people move on, weather turns, needs rise.

### 5.2 Doors and gates

Going in at a door is today's travel turn, and so is coming out. Today it costs the road's minutes (inn to square, 5). In this view the
hero has already walked those, so **a door the hero is standing at costs one minute**. The page says "from the door" and the server
checks that the hero's square is that door's. The map and typed words cost what they cost now. **Coming out, the hero stands before the door
they came out by**, not on the square where they last stood; going in, on the open square nearest the door inside.

What a door asks today it asks here: locked, shut at this hour, somewhere the hero may not be, a coat needed, the hero in the cells
or too ill. The refusal is shown at the door.

A gate begins a journey, at the road's own minutes.

### 5.3 How it is saved

The page moves the hero at once and keeps count. It doesn't ask the server for each step. **The server's square is the true one.**

- **A walk is a structured action of its own, `walk`.** It says: an id of its own, the campaign revision the page last saw, the
  layout, the square it starts from, and every square of the way in order.
- **The server walks the way itself, square by square.** Each must be next to the last and open. It works out the minutes, and where something
  stops the hero (5.4) they stand on the square they had reached by then, not at the end of the way.
- **The answer** says how far the hero came, the square, the minutes and why they stopped, with the hour, the light, who is here now and what
  happened, and the next moment the hero knows of at which a walk will end. If that isn't where the page has them, the page puts them there.
- **It is sent** whenever the clock reaches a full ten minutes or that next moment, after about 8 seconds of steady walking at most,
  on stopping, and before anything else the player does. Outdoors ten minutes are 40 squares, about 8 seconds, so the hero is hardly ever put back.
- **Anything else waits for it.** A talk, a door, a fight or a typed line goes out only when the walk before it has been answered, so it always
  starts where the hero really stands, at the right hour. If the walk was cut short, what was to follow is not sent, and the page says why.
- **Sent twice, it happens once.** The same id gets the first answer again, as the fight's commands do now. If the answer was lost, the page
  sends the same one again.
- **Two windows.** A walk from a square where the hero no longer is, on a layout they have left, or from before another turn of theirs is refused, with
  the campaign as it stands, and the page draws that. The words for it exist (`edge/api/stale_view.py`). **New:** today a structured action is refused
  for any other revision at all (`_structured_turn`). For a walk the server looks at what the turns in between were, and the world's own work doesn't refuse it.
- **People don't block a walk; furniture and walls do.** The hero passes them but never stops on somebody's square: a walk that ends or is cut short
  there ends on the last free square before it. In a fight, bodies block as now.
- **Nobody puts the hero back.** After a talk in a drawn room the hero is shown beside the one they talked to, and placed there on the grid
  (`_beside_the_talk`, `map_people`). The first walk after it ends that: from then on they are shown on their own square, until the next talk.
- **Offline or slow:** at most one walk is on its way. If the last hasn't come back after two more are due, the hero stops. Close the page and at
  most the last few steps are lost.

**Written into the rules' tables,** so that no rule of the turn is missed: what the watch, the cells, illness, companions, a coat, and
the notice of others ask of a move today they ask of a walk. One thing differs: a rule that gives the hero until their next turn doesn't take a quiet walk for it (5.5).

### 5.4 What ends a walk

Today a turn passes its whole time at once, and what the world did meanwhile is worked out once, at the end. Only waiting, sleep,
journeys and a grave illness can be cut short. So a walk can't be played and then stopped in the middle. Instead:

**The world does its part at the end of a stretch, and that end is found before the stretch is played.** The server looks for the
earliest of these *that is later than now*, cuts the way at the square reached by then, and only then lets the time pass. (What is due already ends nothing;
otherwise a meeting that is on would end every walk before its first square.)

| What | How its moment is known beforehand |
|---|---|
| The next full ten minutes. People come and go, shops open and shut, light and weather turn | The clock. Days and opening hours turn on the half hour |
| The watch that somebody ran for | The alert's `arrives_at` |
| A hearing, a contest, a meeting, somebody's plan the hero means to be at | `awaited` in `session/turn/cut_short.py`, which ends waits today |
| Hunger or thirst reaches its next stage; a grave illness | The body's time is worked out first, as for a wait, and stops there. Tiredness has no such stop today: it ends in a sleep one can't help, which is something that came of the walk (5.5) |
| A flood or a wildfire reaches the place | As for a wait today (`cut_to`, `rules/nature/staying.py`) |
| An incident's next stage (9) | Its row says when |
| The line to another place; an incident's sign; somebody lying in wait; when hidden, the first square from which somebody awake gets their look (5.5) | The square, from the layout and what the server knows of who is where |

- **Whatever can't be known beforehand** (somebody decides to come up to the hero) comes with the world's part, so it falls at the end of a
  stretch by itself, and stands in the answer. A notice says why the walk ended.
- **What the hero can't know, the page isn't told.** A walk then ends sooner than the page thought, and the hero is put back a few squares. That is rare.
- **Every walk with a whole minute in it runs the world's part for its minutes,** also one that ends between two of these. Every short turn does so today, and it can't be
  left out: the world looks only for what falls due between the hour before the turn and the hour after it (`move_on`). Minutes passed over once are never looked at again, so
  a report, a step of somebody's plan or an hour of an illness that fell in them would be lost. If step A shows that this doesn't fit the figure of 5.6, the other way is a mark in
  the campaign, "the world has been played up to this minute", which every kind of turn then starts from. Leaving the world out without such a mark is not a way.
- **Ticks.** Today every turn counts its minutes rounded up to a full ten, from wherever the clock stands. Many short walks would be many ticks for few minutes, and
  people in a room would change their spots at every one (`map_people` picks them by the tick). A walk counts one tick **each time the clock passes a full
  ten minutes** (…:00, :10, :20), by the campaign's own minutes since it began: ⌊end ÷ 10⌋ − ⌊start ÷ 10⌋. From 09:56, eight minutes are one tick, and two minutes more are none; ten minutes from 09:56 are one, however they are cut up.
  Other turns count as today: a ten-minute talk is one tick wherever it starts, and a door of one minute is one as well. So the tick is a counter and no clock: with a talk among the walks it may run ahead of the minutes, as it does today.
  Nobody's day hangs on it, for where people are goes by the clock. What reads the tick as a length of time is gone through in step A.
- **The test of all this:** thirty short walks, and one long one over the same way, end in the same world: clock, ticks, illness stages, reports, other
  people's plans, who is where. What is thrown may differ. A need's part of a point is settled by a roll named by the turn today (`_accrue`, `rules/survival_body.py`), so needs are compared
  over many seeds and must agree on average. This is one more reason why each walk needs dice of its own (5.5): with the same name thirty times over, the same part would be won or lost thirty times.
- **And a mixed one, from 09:56:** walk four minutes, go through a door, talk, walk on. The minutes are the sum of all of them. The first walk is one tick (it reaches 10:00), the door and the talk count as they do today, and the second walk begins
  its own sum where the talk left the clock, so no full ten minutes is counted by two walks or lost between them. Cutting either walk up changes nothing.
- Parts of a minute are kept in the campaign until they make a whole one.

### 5.5 What a walk is to the rest of the game

- **It is a quiet turn** (what is said here is for walks; the stretches of a real-time fight are quiet turns too, with rules of their own in 7.4). No model, no story line, no journal entry. It is counted neither as a turn nor as a turn played (encounters, story pace and
  cooldowns read that count) and starts no work for the game master, but for one job (below).
- **Unless something came of it. That is judged by what came, not by a list of actions.** Most of it is no action at all: a quest's deadline passes, a loan falls due, the watch arrives, somebody comes up. A walk
  stays quiet only if all it has to say is who came or went, light, weather, what opened or shut, and that somebody is getting hungry, thirsty or tired (shown in the view as a notice; once going without costs health, it counts). Any other line for the hero, any choice put to them, a fight, an arrest, being seen while hidden, a collapse
  or a sleep one can't help makes it **a turn that counts**: it is counted, told, in the journal, starts the work a turn starts, and undo stops at it.
- **How that fits the pipeline.** Today the count, the turn's id and its dice are fixed before the world plays its part (`run_planned_turn`), and what comes of a walk is mostly known after. So:
  - What the law opens before the first step (an arrest that is due, a wanted hero stopped) is an ordinary turn from its start, with the count's dice.
  - Everything else: the walk **keeps its own id and dice to the end and is never played again for this**. What came of it is judged once every line is in, and only then are the two counts raised. The order for a walk: the
    stretch (`live`), what the hero knows, what is told of illness and of people changed (`told_and_changed`, which still brings lines), **the judgement, the counts**, then the story's pace (`pace_tracked`, which writes the count
    down), journal, telling, undo's mark and the work after the commit. An ability that ends on the way starts its wait from the count, so a walk passes `counted=False` there. Played again under another name, the dice could fall differently, and the one who came up would no longer come.
- **Every source of lines says what it is on a walk.** Some 45 steps run after every turn (`STEPS`, `session/turn/consequence_steps.py`); `move_on`, `live` (how the body stands, an ability that ended, coming somewhere) and
  `told_and_changed` have lines of their own. Each gets one of three marks: *quiet*, *makes it a turn* (whenever it has a line for the hero or something for them to answer), or *doesn't run on a walk*. A test fails for one without a mark. Step 7 adds
  a second mark to each, for the stretches of a real-time fight (7.4).
  - The third is allowed only where nothing is lost, and that can be tested: the step reads nothing but the campaign as it stands, and no step that comes after it needs what it does. One that reads what this turn changed, saw or how long it took can't
    find the same at the next turn. An offer of work (`pressure_offers`, `hauling`, `shortages`) can wait like that; a deadline can't. An exception has its reason written beside it.
  - A step is left out by its mark, not by the flag the world's own ticks use (`player=False`), which changes other steps as well. The marks are also what a walk saves time by (5.6).
- **A quiet walk isn't the "next turn" a rule gives the hero.** Several rules warn once and act at the next turn. That was a whole act; now a walk of a few seconds would use it up. Step 1 lists every rule that waits like that, by the turn's count, by the campaign's revision or
  by the day, and says for each what a walk is to it. The three known ones:

  | The rule | On foot |
  |---|---|
  | Asked to leave a place where one may not be, and still there: it is reported (`trespass.still_there`). Going is only a journey today, so walking to the door would count as refusing | Walking doesn't get it reported for five minutes. After that, or at any other act that isn't leaving, it does |
  | A companion who warned leaves at a later turn if nothing got better (`_tiered`, `rules/party/deeds.py`, which goes by the revision) | The warning holds till the next turn that counts |
  | A guard who asked to see a covered face pulls the cover off at the next turn (`rules/intrigue/uncover.py`) | After a full minute of walking on, that is a refusal, and he does |

  Today the first keeps only the turn of the warning (`warned_turn`) and the last only the day. Both must also keep the moment of the asking, the walked part of a minute with it (section 12).
- **A walk doesn't begin a conversation to overhear.** Today one may begin around the hero at any turn, by the clock and a roll, and its words are then written by a model. It may begin when the hero stops to do something else,
  as now.
- **It has a count of its own**, kept in the campaign: how many walks there have been. Its id and its dice are named by that count, for the turn's own count stands
  still and two walks would otherwise have the same id and throw the same dice.
- **Cards offered before it stay good**, since they go by the turn's count; each is checked again when it is used, as now, and those of a place the hero has left go.
- **The game master's waiting proposals** are taken in today by whichever turn comes next. Some would fall into the middle of a step, and others must not
  wait: a town's people come one slice a turn, and a town entered for the first time would stay empty for as long as the hero only walked in it. So each kind says which it is, in the table that names its
  rule (`FOLD_IN_OWNERS`), and a test fails for a kind that says nothing:
  - **What only fills the world in** (a town's people, an area's detail, a light person made full, a newborn's name, encounters cast ahead for a road) is taken in by a walk too, in the portions it has today.
  - **What the hero is told of or stopped by** (an encounter, a complication, a beat, an offer, a direction, a story's next part) waits for the next talk, door or typed line. So does everything that can answer a
    player's direction (`KINDS` in `direction_call.py`), so that the answer and what is told of it come together. *Waits* is the safe mark for a new kind.
  - The kinds not named here, such as word heard, rumours, facts, a person moved, an economic event or a broker's story, are sorted in step A.
  - **When:** they are taken in as a campaign is loaded, before anybody knows how long the walk will be. So it is the first walk after the tick has gone up since the last time; people come and go then anyway. Only the kinds a walk takes are read from the
    store, or every step would read all that wait and take none.
  - **The one job a walk does ask for** is a town's people, when the hero has come into a town on foot or it is only partly peopled. Otherwise, had that job once failed, walking alone would never ask again.
- **Undo** goes to the last thing the hero did that counts: a turn as today, **or a walk that something came of** (Q-1271). Quiet walks are passed over, and the hero stands on the square where they did it. Clock and square both go back; the
  game does that now (`session/turn/rewind.py`, `fighting.way_back`). **New:** today undo looks through the last 200 rows of the history and knows the hero's
  turns by their typed words. Half an hour of walking would fill those rows, and then there would be nothing to undo. So each row
  says itself whether undo stops at it. Undo asks for two sorts of rows, newest first: those it stops at, and those an earlier undo wrote. It walks back over them as it does
  now: at an undo's own row it goes on from the moment that one returned to, and what lies after that moment belongs to a line left behind and is passed over. The one test that changes: the next row is
  no longer the one *at* the point reached but the newest one at or before it, since quiet rows are missing in between. Rows from before are read as they are now.
- **The limit of 600 turns an hour** counts every turn today, whoever paid for it. It is there for the model's sake, so quiet turns leave it and get one of their own
  against runaway scripts, 10,000 an hour. Steady walking makes about 450, a real-time fight about 7,200.
- **Hidden, on foot (Q-1274).** Today the hero is hidden at a place, on one roll that is kept, and whoever comes there later looks once. It stays
  that: the same roll holds while they walk about on the same ground, at half the pace. New is one look more for each person awake: the first time the hero comes within
  five squares of them with nothing in between. Going round somebody costs minutes and saves that look. Leaving the ground ends the hiding, as leaving the place does today.
  - **Who has had that look is kept** with the hiding (its row holds the place, the roll and since when today), and with a visit made in hiding. Else each short walk would give everybody a new one.
  - The turn asks the ground it has on the server who is that near, and hands the rule their names. The rule still knows no squares, and nothing is asked of the page.
  - `walk` is marked in the table of mechanics as something that can be done unseen. Without the mark the first step would bring the hero out of hiding (`out_first`).

### 5.6 The quiet turn's own path

Walks and the stretches of a real-time fight (7.4) are saved turns, and there will be a great many. This comes first of all (step A), in the
game as it is.

1. **Measure.** The last figures for a turn's overhead in a campaign of 1 MB are 137 ms at the median and 191 at p95, where 150 is allowed, taken while the machine
   was busy. It is measured again on a quiet one.
2. **Repair what every turn pays,** if it is still over (Q-1270).
3. **A shorter way for quiet turns:** they skip what nothing they changed can touch: model, narration, journal, story pace, the working out of
   what people learnt when nothing was there to learn. What each skips is written in the table of mechanics and in the marks of the steps (5.5), not in the pipeline. The world's part isn't skipped (5.4). A turn that isn't counted exists
   today (setting a slot, letting go), but still runs a good deal, and `run.py` names those cases by hand: the story's pace (`pace_tracked`), the four mechanics without a journal
   entry, who learnt what (`told_and_changed`), and an id made from the tick (`turn:{tick}`), which would come twice when no tick passes. Each is gone through here.
4. **What is kept of them.** Each keeps its row with its small change, so that any moment can be rebuilt. But a full copy of the campaign is written every 20 revisions
   today, which in a real-time fight is 1 MB every ten seconds. For quiet turns the copy comes by the size of the changes since the last one (half the campaign's own size), and at
   the latest after 200.
5. **Undo's column and its query,** and the hourly limit for quiet turns (5.5). Both are needed before there is a second quiet row.
6. **Going back must stay quick.** A moment is rebuilt from the last full copy by applying every small change since and checking the whole document's hash after each
   (`document_at_revision`). With 200 small changes on 1 MB that may take seconds. If it misses the figure below, copies come more often, or the hash is checked at the copy and at the end of the chain
   only, where a mistake on the way shows as well.
7. **Command ids** are kept on the map for ever today, one more for each move. The last 200 are enough to know a repeat, if an id never comes round again. Today it can: undo sets the count of walks back,
   and `way_event` then looks for the id in the full list. With a short list it could miss one that is still in the table of map events; that one would be taken for a repeat (`append_event`), the minutes would pass and the hero would stay where they
   are, without an error. So the number of the map's own event, which never goes back, is always part of the id.

**Done when** a quiet turn, the world's part included, takes at most 80 ms at p95 at 1 MB, an hour of walking adds less than 2 MB to the history, and undo takes at most a second at p95 at 1 MB
and is right after 300 walks, twice in a row with walks between, and after an undo, a walk and another undo.
Those are first values, checked against what step A measures. **The 80 ms stand by themselves.** They are not a share of the 150 ms an ordinary turn may take, and meeting one says nothing about the other: step A shows both.

**Once, or not at all.** Whatever a player does that lasts (a walk, a stretch, a deed done to a beaten foe, an incident settled) must come through a failure at any of four moments done exactly once, or not done. A turn's document, its maps and their events
are saved in one go today, so most of this holds already; it is tested for each new kind of action, by breaking it off there:

| It breaks | Then |
|---|---|
| Before the server has taken it | Nothing has happened. The page sends it again with the same id |
| Taken, but not finished: the server stops halfway | Nothing is saved. What the same id gets when it is sent again is a new rule (below) |
| Saved, but the answer never arrives | The same id gets the first answer |
| Answered, but the page wasn't brought up to date (closed, crashed, drew something else) | What the page sends next is refused with the campaign as it stands, and the page draws that |

**A command whose server died.** Every command is claimed under its id before it is played, for 30 seconds. Today a claim whose playing has *begun* is never taken over, however old it is (`foreground_submission_repository.claim`): the turn may
have called the model already. After a crash that id is stuck for good. For a talk one can say it again; a walk or a stretch would leave the hero standing. So:

- **A walk or a stretch may be taken over** once its claim has run out. It calls no model and does nothing outside the database, so playing it again harms nobody. The claim says that it is of this kind, and runs out after 5 seconds instead of 30.
- **Taking over gives a new token, and only the newest can save.** The save already asks for the token, with the row locked, in the same go in which it writes the campaign (`persist_foreground_turn`). So if the first one wasn't dead but slow,
  it is refused at the end and leaves nothing. If it had just finished, there is nothing to take over: the repeat gets its answer.
- **Everything else keeps today's rule.** New is that the page is told "this wasn't finished" once the claim has run out, instead of waiting. The player may do it again, under a new id. If the first is still alive after all, only one of the two can be
  saved, for each says which revision of the campaign it goes on from.
- **Tested:** the server stopped halfway and the id sent again; the same id sent twice at once after that (one plays, the other gets its answer); and the first one waking up after it was taken over (nothing of it is saved).

Work that starts after the save (the telling, a town's people, a picture) can be lost with the server. Each kind says how it is asked for again, and goes by what is missing in the campaign, not by having been asked for once.

### 5.7 Roads between places

A road is a journey, as now. The picture is the hero walking a drawn road under the right sky while the turn is saved and
told. When something happens on the way, the wayside's ground opens and the hero stands on it.

### 5.8 What each thing is

| You do | What it is | Time | Model |
|---|---|---|---|
| Walk | The new quiet turn | by distance | no |
| Go up to someone and speak | Today's talk turn | the walk, then as today | as today |
| Go in or out at a door | Today's travel turn; the picture changes as soon as it is saved, the words follow | 1 minute | narration only |
| Leave by a gate | Today's journey | the road's | narration only |
| Look at a stall, a notice, a thing on the ground | Today's cards | as today | as today |
| Type anything | Today's turn | as today | as today |

**A sign can be read from the street (Q-1249).** The hero knows a place today once they have been there. A named building the hero
walks past becomes known, name and trade, as its sign would tell them: within three squares of its door, **with nothing in between**, by the
line of sight fights use. Not through a wall, and not because it is on the screen. A place that hides doesn't. Knowing a name is less
than having been there, so it is a fact of its own, and whatever asks "has the hero been there?" still hears no.

## 6. The board

### 6.1 The screen

- A button switches *Map* and *Walk*; the browser remembers which. The board takes the map's place, and can take the full
  width with the story laid over its lower edge.
- **The words stay where they are**: the story, the text box, the panels. Over a speaker's head stand their first few words, and the whole is in the story.
- Click a person, a door or a thing to walk there and do the likely thing. Keys: walk, talk, use, stop time, the nine slots.
- **Without a mouse, without colour, without motion:** everything has a key, sides in a fight differ by shape as well as colour, and
  "reduce motion" makes figures step and not glide. The list of who is here, as now, serves screen readers.

### 6.2 The drawing

- Canvas, 16 pixels to a square, shown twice, three or four times as large and never in between, so pixels stay square. At twice the size a
  1080p screen shows about 60 × 34 squares. That is the farthest out it goes; the map is for the whole town.
- The ground is drawn once in pieces of 32 × 32 squares (512 × 512 pixels, 1 MB a layer), when they come near the screen. A
  city of 180 × 116 is 24 pieces. The 48 last used are kept.
- **Aims:** a town shows within a second of its answer, 60 pictures a second at 1080p while walking through a city with 40 people out,
  lamps lit and snow falling, under 200 MB. Measured in step 3 while a voice and a local model run, since they share the card.
- The trial's code is carried over, reworked to the web feature's rules: small files, types, tests. It is about 5,000 lines with the fight.
- **An art pack** is a table and its drawing functions: ground, buildings by kind, furniture, people's clothes, light. Two packs, `village` and
  `cyber`, are the two art styles the map has. Packs for space, wasteland, steam and modern worlds come with the first world of their
  kind; they are data, not rules.
- **A world whose genre has no pack** uses the one its atlas names, as on the map, and the view says so once: "This world is drawn in the village
  style." A kind the pack doesn't know is drawn as the plainest of its sort and written to the log. In a shipped world neither may
  happen: a test goes through every ground and building kind they use.
- Sounds (steps, doors, blows) are made by code, as on the bench, with a volume of their own beside the world's music.

## 7. Fighting

### 7.1 In turns

The rules don't change. This is a new board over the fight that exists: the squares your points reach light up with their cost,
foes show what they could do to you there, a click walks or strikes, and *End turn* ends it. When the others act, the page plays
their moves one after another from what the server sent.

### 7.2 In real time: the same rules, on a clock

**A turn becomes six seconds of a fighter's own time.** Today a fighter gets their points at the start of their turn. In real time
the same points refill evenly over six seconds, so each fighter gets the same number either way, counted at each mark ("The points, exactly", below).

| The rule | In turns | In real time |
|---|---|---|
| Points | 8 to 14, all at once | The same number, refilling over 6 seconds, never more than one turn's worth |
| Prices | Knife 2, pistol 3, sword 4, rifle 5, heavy weapon 8, a square 1 | The same |
| A blow, a shot, a power | Dice, armour, cover, criticals, damage | The same code and the same dice |
| What takes a whole turn (defend, flee, charge) | Only as the first thing | Needs full points |
| Order at the start | Initiative | Whoever wins it starts first; the rest follow over the first six seconds |
| Poison, stun, cooldowns, powers that last | Counted at the bearer's own turn | Counted at the bearer's own **mark**, every 6 seconds |
| One reaction a turn | Comes back at your next turn | Comes back at your mark |
| Points not used | Defence, 1 or 2 | The same: points that would have refilled while you were full become defence. So do those left over after whole blows (14 points and a sword of 4: 2 left at the mark), or a fighter would save up a blow that turns don't give them |
| A lost turn (stunned) | You lose the turn | A turn's worth is taken off at your mark, and you do nothing until the next one. The points go on refilling |
| Striking before your turn (a reaction that spends it) | The next turn's points are spent | You owe a turn's worth: they are taken off, and you act again when you are back above nothing |
| A great power is gathered over a turn | It takes the whole turn and comes at the next | It takes six seconds in which the fighter does nothing else, and can't be begun after a blow since the last mark |
| Someone called or summoned | Acts from the next round | Their first turn's points come from the moment they arrive |

**The points, exactly.** *F* is a fighter's points for a turn. One rule stands above all: **by their k-th mark a fighter has been given k turns' worth, as in turns by the start of their k-th turn.** Everything else follows from it:

| | |
|---|---|
| **At the start** | The first marks lie evenly over the first six seconds, in the order of initiative. At their first mark each has exactly *F*, and nobody acts before it |
| **After that** | *F* ÷ 60 come with every tenth of a second, in whole sixtieths of a point, so that nothing is rounded. Only whole points can be spent |
| **The most one can hold** | *F*. What comes above it is lost as points and counts for defence at the next mark |
| **What is left at a mark** | It is kept, except what would be left over after whole blows (*F* modulo the price), if the fighter struck since the last mark: that goes to defence |
| **A blow before one's turn, or a turn lost** | *F* is taken off, so the points may go below nothing. They refill as always |
| **Someone who joins** | Begins with nothing. Their first mark is six seconds after they came, and by then *F* has come |
| **From turns to real time** | The hero keeps what they have left; their next mark is in six seconds. The others follow in the order of initiative, each with *F* at their first mark |
| **From real time to turns** | At the hero's mark. Each keeps what they would have at their own next mark, and that is their next turn's points. They do **not** begin with a full turn, and the button says how many points the first one will have |

The bench does most of this. In two things it doesn't, and the game must:

- **Back to turns** it gives everybody a full turn. Somebody who had just struck with all they had would get up to a turn's worth twice, and could do it again and again.
- **A stun** takes what one has *and* stops the refilling for six seconds. That costs one who has just spent everything a turn, as it should, but one who had saved their points two.

**Within six seconds a fighter can be ahead of turns, never at a mark by what they were given.** They can spend what has come since the last mark at once and needn't wait for the next. This is what comes of it for the hardest case there is, 14 points
and a blow of 2, striking whenever possible (worked out with the bench's own sums):

| Six seconds from the fighter's mark no. | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Blows in turns | 7 | 7 | 7 | 7 | 7 |
| Blows in real time | 10 | 10 | 7 | 7 | 7 |
| In hand at the mark | 14 | 7.8 | 1.8 | 1.8 | 1.8 |

So everybody opens faster than in turns, the quick ones most: six blows ahead here, one to three with a sword or a rifle. These are the next turn's points, spent early; it is never more than that, and it doesn't grow. It holds for both sides. The fights of 7.5 were played with it, but not with the two
changes above. The figures of
that section must hold with it, and fights that are over in the first two rounds are looked at by themselves.

**What lasts "a round" has one count each.** In turns there is one round for all; in real time everybody has marks of their own, so each rule that reads
the round is told whose:

| What | By whose count |
|---|---|
| Dice; the first round's rule that nothing is prepared before the hero could answer | The fighter who acts, by their own marks; the hero's first mark |
| Poison, stun, cooldowns, one reaction, one stepping in for a ward (`tactics.steps_in`), "since its last turn" (`tactics._provoked`) | The one who bears or does it, by their marks |
| A foe that reels, so that blows at it have advantage (`reeling_until`) | The hero's: till the hero's next mark is over |
| A companion called to the hero's side, a new order this round (`fighters.py`, `party/orders.py`) | The companion's marks |
| Fire or gas left on the ground (`leftovers.until_round`), how long the party fights on over a fallen hero (`DOWN_ROUNDS`), "this fight is going nowhere" | The fight's: 60 tenths since it began are one round |

A list of every place that reads the round is made in step 6, and a test fails for one that isn't in it.

**A blow is decided when it begins**, and the picture follows: your character is good at dodging, not you. That is what keeps the two
modes the same game.

- **Three lengths, kept apart.** Only the first two are rules:

  | | What it is | A blow or a power | A walk |
  |---|---|---|---|
  | **When it is decided** | The moment the points are paid and the dice thrown. Nothing that happens later changes it | When it begins | When it begins: the fighter is on the last square of it at once, with whatever strikes at them on the way, as in turns |
  | **How long it occupies the fighter** | They begin nothing else before it is over | 0.6 seconds | 0.15 seconds a square. The hero goes two squares at a time, so that a new order is taken up quickly |
  | **How long the picture takes** | Drawing. No rule waits for it or asks about it | As it looks best. Longer than 0.6 seconds, it is cut short by the next | The same 0.15 seconds a square |

  A great power that is gathered occupies its six seconds. **A blow at somebody still on their way waits** until their walk is over, or they would be seen struck where they no longer are. The bench does all this.
- **Who is hit on the way.** The squares of the rule count, and by them a walker is at the end of their walk (or of the hero's two squares) as it begins. So:

  | | |
  |---|---|
  | A foe whose reach the walk leaves, a square that burns | Belong to the walk, as in turns. They are worked out square by square as it begins, and a walker who falls lies where it happened. The picture shows each at its square |
  | An ordinary blow, a shot, a power at one person | Waits till the walk is over, and is looked at anew then: if they are out of reach by now, it isn't struck and costs nothing |
  | A blast or any other area | Goes by where the rule has everybody. It doesn't wait. The ring at the feet of one who is walking lies on the square they are going to, so what you aim at is what you hit, and a blast hurries the picture of the walker to it |
  | The way or its end is taken, or shut, before the walk begins | It isn't begun, nothing is paid, and the order looks for a way again. Once begun, the square is theirs and nobody else can take it |
  | The hero's longer way | Is looked at anew every two squares, and stops with a word where it can't go on |
- **The gap of 0.6 seconds is counted from the start of one blow to the start of the next,** also across a mark, so blows can be told apart. Nobody loses points by it: at 2 points a blow one can spend 3.3 points a second, and the most
  that ever come are 2.3 (14 in six seconds). So whoever strikes without stopping is never full, and gets down to what comes in within three marks, as in the table above: seven blows are then 4.2 seconds out of every six. In the first two spans the gap *does* set the
  pace: ten blows, where the points alone would allow fourteen. The rest come later, not never. A square costs 1 point and 0.15 seconds, so walking spends points twice as fast as the cheapest blow, and no mixture of the two is slower.
  **Waiting can cost something:** one who is full and waits for a foe to arrive gains defence instead of points, as one who ends a turn with points left.
  A test plays the schedule out, tenth by tenth, for every number of points and every price there can be: over six marks in a row, with walks in between, with points given back for a felled foe, with waiting, a blow before one's turn, a stun, somebody who joins, and both ways of
  changing the mode. At every mark what has been given must be right to the sixtieth, and nobody may be full for longer than a tenth while there was something they could strike.
- **What falls in the same tenth of a second has a fixed order:** first what is burning goes off, then each fighter in the order of
  initiative, their mark if it is due and otherwise one act, and then everybody's points refill. Whoever has fallen by then does nothing more.
- **Space stops time**, for as long as you like. Orders can be given while it is stopped. They line up with Shift, show as faint marks, and are
  carried out as the points for them come. Esc drops them.
- **Space can't take back what is saved.** The server is ahead of the picture, by one second of the fight at most and usually half of one. After Space the page asks for nothing more, plays on to the server's moment and stops there,
  with "stopping" on the screen for that long. An order given meanwhile holds from that moment on. A blow you see begin after pressing Space was struck already.
- **An order stands until it is done or changed (Q-1164).** Told to strike, the hero goes on striking that foe.
- **Companions** use the orders they have now: strike this one, hold here, guard, keep back. Q shows a companion's moves in the
  same slots.
- **Notices don't stop it (Q-1165).** They show for 4 to 6 seconds and fade while the fight goes on. A player can choose to have any
  of them pause it; all are off at first. A move that would hit your own side still waits for an answer.
- **Speed:** slow, normal, fast. A turn of the rule is always 60 tenths of a second. The setting only says how quickly the page plays them (in 9,
  6 or 4 seconds). It changes no points, no times, no dice, and isn't part of any command: the same orders at the same moments of the fight end the same at every speed. What it does change is how long you have to think and to press,
  so a slower fight is easier to play well. That is what it is for, and the setting says so.
- **It does stop** when the tab is hidden, when you start typing, and when the server is late.

**Which mode:** a setting of the campaign, turns by default (Q-1163), and a button in the fight. Switching takes effect at the
hero's next mark, so it can't win a free turn. A fight told in words only, with no board, is in turns. Real time comes to the
map view's board as well, after its stop (Q-1168).

### 7.3 What the bench taught, for both modes

| From the bench | In the game |
|---|---|
| Two bars for everyone, health and points, a notch to a point; what the looked-at move would take is marked on them | Drawing. The numbers are there |
| Nine numbered slots with icon, price, uses left and time to wait; the card with the words only for the one looked at (Q-1170). A hero with more moves chooses the nine | The hotbar exists; it is shown as slots |
| Blue for yours, red for foes, on the ring, the bars and the list; townspeople fade | Drawing |
| The odds before you commit: chance, harm, the walk, what hits back | The rule has no forecast today. One is added beside it, reading the same functions a blow does, and tested against thrown dice. **No sums in the page** |
| Great blows you can see coming | The rule exists (`rules/combat/foe_warnings.py`). It needs the red squares, and in real time a mark to land on |
| Barrels that blow up, crates for cover, a wall with a gap | Cover exists. Barrels are street furniture with one new rule, for rooms and streets alike |
| A pause, a sound, a knock back, signs over heads | Drawing. A knock back that moves somebody is the rule's own or doesn't happen |

### 7.4 What changes in the engine for real time

1. **One fighter's act at a time.** Today everyone after the hero plays in one go (`others.until_hero`, `_acts`). It becomes a loop over "the next act
   of this fighter": one walk, one blow, one power, or nothing more. What a foe keeps in its head between two blows today (points left, whether its power is used,
   whom it went for) lives in that loop's own variables and has to be written on the fight. In turns the loop runs to its end as now, **and every fight must come out
   exactly as before**: the same blows, dice and lines. That is proven before any real time exists.
2. **A clock in the fight's own state**, in tenths of a second, and for each fighter their points now, their next mark and how many
   they have had. Nothing in it is read from the computer's clock.
3. **A third door beside `open_fight` and `act`: `run`.** "Run this fight on to this moment, with these orders." Whoever is next in time
   does one act or passes their mark, until the moment asked for, a stop, or the end. Same input, same result.
4. **The dice stay as they are**, seeded by the fight, the round, the fighter and the number of the blow; the round is that fighter's
   own count of marks. Waiting or undoing can't be used for a better roll.
5. **Between acts it counts as the hero's turn**, so the parts of the game that ask whose turn it is go on working. About 30 files ask;
   they are listed anew in step 6 and each is checked.

**The page keeps time and says "run on to 14.2".** That number is part of the saved command, so the turn path never reads a
clock and a fight can be replayed. How the page cuts the time into stretches makes no difference either: the same orders at the same moments give the same fight. If the page closes, the fight stands still. Each command also has an id and says which moment it goes on
from: sent twice, it runs once, and one from a window that has fallen behind is refused with the fight as it stands.

**Keeping up.** The page asks for the next stretch when an order is given, and otherwise about every half second, never more
than one second ahead and one request at a time. A stretch goes no further than the hero's next mark, so there is at most one in it, at its end.
If the server can't keep up the fight slows down; it never skips anybody's act. **Undo** goes back to the last time the fight stood still (Q-1166): the server can't
see that by itself, so a command given while the player had stopped time says so, and its row is one undo stops at. Everything goes back with it: health, points, things
used up, who was hurt, what was damaged, the hour.

**The story** is told once at the end, and whenever you stop and ask (Q-1167). The fight's own short lines go by in the log.

**What a stretch is to the rest of the game.** It takes the short path of 5.6 and has a count of its own for its id, but the rule by which a walk becomes a turn that counts (5.5) isn't
for it. Every blow has a line, so by that rule every stretch would count, two a second. And if none ever counted, the hero's abilities would never be ready again: their wait goes by the turns played (`ready_at_turn`, `rules/ability_use.py`),
not by the round. So:

| | What it is |
|---|---|
| **A stretch between two marks of the hero** | What a command is today that leaves the hero's turn open (`turn_still_open`). Nothing is counted and no minute passes. The fight's lines go to the log and are kept, as `hero_turn` keeps a turn's now, but in sum (who did what to whom, not every blow), so that a long fight doesn't grow without end |
| **A stretch that ends at the hero's mark** | What the end of the hero's turn is today: the turns played go up by one, the minute passes, the world plays its part, practice and the story's pace are counted. It isn't told or written in the journal, and no work for the game master starts yet |
| **The stretch that ends the fight** | A turn that counts, with everything that follows a fight today: told with the lines kept, one entry in the journal, and then the work after a turn. **Undo doesn't stop at it,** or after a lost fight the player would get back only the last half second |
| **Stopping to type or to ask** | Told with what has been kept so far, and that isn't told again at the end. It takes no minutes (talk takes ten today) and is **no turn played**: only the hero's marks are, or a player could stop time, ask three things and have an ability ready again. Time stood still, so undo stops at it |
| **What the world brings meanwhile** (the watch comes, a deadline passes) | It comes with the minute, at a mark. It shows at once as a notice and is told at the end with the rest. Undo doesn't stop at it while the fight is on. If it asks something of the hero that can't wait, time stops |

- **Undo in a fight** stops at the commands given while time stood still, and at the act that opened the fight. A fight in which nobody ever stopped goes back to before it began.
- **The marks on the steps** (5.5) get a second column. What reads what this turn changed (somebody saw it, somebody fell) runs at every stretch in which something changed. What goes by time runs at the hero's mark only.
- **The game master's waiting proposals** are taken in by no stretch at all. They wait for the end of the fight or for a typed line; otherwise a town's people could be written in the middle of a blow.
- **Rules that wait for the "next turn"** (5.5) count the hero's marks here. A companion's warning goes by the campaign's revision and would otherwise be over after half a second.

### 7.5 Are the two modes equally hard?

**On the bench, so far as it was tried, yes.** The same plain player played the same starts in both modes, one hero and a companion against three foes:

| Fights in each mode | Held | Won in turns | Won in real time | Difference, with its margin (95%) |
|---|---|---|---|---|
| 1,200 | Sword | 80% | 79% | −1.6 ± 2.4 points |
| 1,200 | Bow | 79% | 83% | +3.6 ± 2.3 points |
| 480, health up by 40% | Sword | 60% | 58% | −1.7 ± 4.9 points |
| 480, health up by 40% | Bow | 59% | 62% | +3.8 ± 5.0 points |

The second draft said the sword was too good in real time. That came from 28 fights and was chance. The bow may gain a little; that is watched. The
hero's health left, over all fights, is 1 to 4 hundredths lower in real time. **Not tried:** powers, items, other weapons, other foes, more
fighters, and a player who steps back after each blow. The player who was "a second late" hardly differed from the quick one, but was late only when a foe fell, so that says little yet.

**The gate for step 7.** The scripts that measure fights today play both modes with the same players. In real time they play as the page does, not in one go from start to end: stretches of about half a second that end at the hero's mark, orders that
only count from the next stretch, blows waiting for somebody on their way, now and then a late answer or a stop.

- **The main fights** (each standard fight, sword and bow, about 2,500 a side): the difference in fights won, *with its margin*, stays within 5
  points; the hero's health left differs by at most a tenth.
- **The wide net** (500 a side in each cell): every kind of weapon, each kind of power, the hero's builds, each way a foe fights (`ARCHETYPES`), dear and
  cheap blows, stepping away after each blow, one against many, eight to ten fighters, stun, poison, cooldowns, reactions, saved points
  as defence, and each order a companion can have. A cell more than 8 points apart is run again at 2,500 and must then meet the 5.
  **The 8 only say where to look; they are no pass.** With 500 a side the margin is some 6 points, so a smaller difference is "not shown", not "equal". Every cell is listed with its margin, and the cells of one weapon, one kind of power and one way of
  fighting are also added up: those sums must meet the 5 as well, so that a small lean the same way in every cell isn't missed.
- **Not only who wins:** harm done and healed, blows and powers used by each side, and the length are compared too. A cell where the winners
  match and these don't is looked into.
- **A slow player**, a second late with every order, does at most 5 points worse than a quick one.
- **Boss fights keep their length in both:** 8 to 12 rounds alone, 6 to 10 with one or two companions, 5 to 8 with three (a
  round being six seconds).

**The bow will probably fail at the first run.** With the difference found above (+3.6 and +3.8) and a margin of about 2 points at 2,500 a side, it doesn't stay within 5. So step 7 most likely
begins with a small correction for bows. That is expected and no sign of something broken.

**If a cell fails, first find out why.** A mistake in the loop, a mark counted twice, the scripted player playing worse on a clock, or a real difference between the two modes: only for the last are the numbers of real time put right (the gap, the pace of walking,
how fast points refill), and then every cell is run again. The rules of fights in turns are never changed for it.

## 8. Foes who are beaten and alive

The owner asked for a choice not to kill, for typing what to do with a beaten foe, and for doing one thing to all of them. All three are on the bench. In the
game today a beaten *person the world knows* yields, and after the fight the hero finishes them or lets them go
(`rules/combat/yielded.py`). That rule grows; there is no second one beside it.

- **The setting: "Leave beaten foes alive."** Off at first, per campaign, and can be changed in the middle of a fight. With it on, any foe who
  could give up goes to their knees at no health, named or not. What that means goes by what they are:

  | By the table of kinds the game has (`rules/creature_kinds.py`, `speaks` and `breaks`) | At no health | What can be done |
  |---|---|---|
  | It breaks and it speaks: people, and those spirits and aberrations whose description says they talk | On their knees | Everything below |
  | It breaks and doesn't speak: beasts, vermin | Cowed, lying down | Kill, bandage, leave. It limps off when the hero goes. Never tied up or robbed |
  | It never breaks: the walking dead, machines, elementals, plants, dragons | Falls as now | Nothing new |

- **During the fight or after it**, walk up and choose: kill, knock out, tie up, let go, talk, or type it. Work with the hands costs a blow's
  points while the fight lasts; words cost none. While you talk, the clock stands still. Today a fight refuses talk, asking, taking and giving altogether (`_NOT_IN_A_FIGHT`, `session/turn/planning.py`); what is
  aimed at a beaten foe is taken out of that, in fights by turns too.
- **How long they stay.** Today the first turn after a fight that isn't only words lets every beaten foe go. A walk would do that at the first
  step. So walking about on the same ground (4.2) lets nobody go; that change to today's rule belongs to step 2, with the walk. **Those on their knees with nothing chosen** are free when the hero leaves the
  ground, starts another fight, or does something else that takes time, as today. Those tied up or knocked out aren't: for them the table below holds, also through another fight.
- **All at once**, after a won fight with two or more on their knees: *Kill them all*, *Knock them all out*, *Let them all go*. Those tied up
  stay so. It is done to one after another, and is one act: whoever sees it sees it once and the watch is called once. If something begins halfway, the rest stay on their knees.
- **Typing it is today's typed turn**, with the beaten foe as the one meant. The model says what was meant from a closed list (nothing, tied up,
  knocked out, killed, let go, taken from, bandaged, asked, threatened, not possible) and code decides. An unclear wish never
  kills. On the bench 20 of 20 typed deeds were judged sensibly, in 2.4 s at the median.

- **Who answers, when it is nobody's record.** Today only a person who is present can be spoken to (`speaker_for`, `session/turn/dialogue.py`). A bandit out of the book of creatures is no person of the world, and "Who sent you?" is what
  everybody will ask first. So a beaten foe that speaks is a small speaker of its own for as long as its row stands (below): name or description, kind, manner, and **the facts its encounter holds**: who was with it, what they were after, and who sent
  them, if the campaign knows. The answer is made by today's plan for talk, with only those facts to tell; whether it tells them is the check for talking in the table below. Asked anything else, or who sent it when nobody did, it doesn't
  know or says that nobody did. The model never makes up a master or a hideout, and the line is checked for such claims like any other. No full person is made of it: it needs a plan for talk of its own, since `build_plan` knows only people of the world. What was said
  stays on its row and goes with it, not among the talks with people, and nobody's regard or memory is written for it.

**Where it is kept.** Today what is beaten is read from the last fight's own record, holds only people the world knows, and is gone with the next fight. So they
get a small part of the campaign to themselves: who, where (place, layout, square), in what state, until when, what was taken from them, and for one that speaks and has no record what it needs to answer.

What the bench left out, and the game must have:

| | The rule |
|---|---|
| A threat or a plea | The check for talking that exists, with the fight just lost in the hero's favour. One try each |
| Things taken | They really change hands, through the rule for the spoils of a fight, and not twice |
| What a beaten foe is worth (Q-1272) | One the world knows: as today. Any other: the full experience as the fight ends, as if it had fallen, and it counts as beaten for the book of creatures and for quests. Its coin and things come only when they are taken, dead or alive, and once. A quest that asks for a death counts it when it dies |
| One end each | Killed, let go or taken by the watch is final and is written once. Knocked out and tied up can still become one of those |
| While tied up | They don't fight, trade or go anywhere, and can be talked to |
| Who sees it | Witnesses, companions and the law judge it as they judge finishing somebody today; tying up a wanted person is no crime, robbing a beaten one is |
| **Knocked out (Q-1250)** | Wakes after one to three hours, seeded, where they lay |
| **Tied up (Q-1250)** | Till freed; the watch takes a wanted one where there is a watch; otherwise loose after eight hours |
| **Let go, or woken (Q-1250)** | Someone the world knows remembers it and may act on it, for or against. One of a band goes back to it: the band knows the hero's face, and thinks better or worse of them. Nobody else comes back, and the world keeps no record of them |
| Waking where one can't lie | The hour that wakes them uses the nearest open square. If the place is burnt, or gone, they are simply away |
| Nothing chosen | Free when the hero leaves the ground, starts another fight, or does something else that takes time |

The later parts are facts that wait for their hour, which the game has ([delayed-consequences.md](delayed-consequences.md)). None is a timer
in the page.

## 9. Incidents: something comes to where people live

Today the game master can bring an encounter only where nobody lives. An **incident** comes to a place where people do. One at a
time in the whole campaign, where the hero is, with a beginning and an end. The model writes what it is and why; code decides everything that counts.

| The model proposes | From | Code decides |
|---|---|---|
| What comes | A creature the world has, or a designed one, checked as designed creatures are now | Its level, health, damage and reward, by the danger budget |
| What is noticed first | Words | How long before it arrives |
| Where it goes | A place in this settlement | Which square, and that a way out stays open |
| What it wants | A closed list: food, a thing, a person, revenge, shelter, to be left alone | What satisfies it, and the checks for talking |
| What can end it | A closed list: talk, give, lead away, fight, wait | What each costs and brings |
| What people say | Words, checked like all world text | Who is there to say it |

**How it runs.** A *sign*: a sound, a broken fence. *It arrives*; people run indoors and their day is set aside. *It acts* as time
passes, with the hero's turns, and may damage a building. *It is settled*, by the hero in one of the ways above, or after a time by the watch, or by it
taking what it wants. *What is left*: damage, a debt, a promise, a lair, a quest that asks why.

**Where people run** is a rule about places, not squares: a rule is told who is near (as for hiding, 5.5) but holds no squares of townspeople, who get theirs from their place when it is drawn. They run to the nearest open place under a roof, else home, else to
another public ground of the settlement, else out of sight until it is over. The picture finds the door. Most homes come with doors only in T3 and T4 of
towns-and-homes, and districts with streets in T7; until then "home" is said and the figure leaves by the nearest way out.

**How they come back.** Running away only sets their day aside. It isn't a new day, and nobody's place before it is remembered. The incident's row names who fled and where to; while it is open they are there, for every rule that asks. When it is
settled, by whomever, the row lets go of them, and each is where their own day has them *at that hour*: at the stall if it is still morning, at home if night has come. What has happened to them meanwhile (hurt, arrested, dead, called to a meeting) goes first.

**If the hero leaves in the middle of a fight with it,** they get away by the rules there are for getting away, blows at their back and all. What came is then kept as it was left, wounds included, as a boss is today (`ways_out.left_behind`, which gives a boss half of
what it lost back; here nothing is given back). The incident isn't settled by that. It goes on as below, what is wounded can still be dealt with by the watch, and one who comes back finds what is there now: the creature with those wounds, or what is left after its end.
It never begins again, and never at full strength. Companions and townspeople who were in the fight are no longer in it once it ends, as after every fight.

**If the hero leaves,** it goes on by the clock, with the world's part of whatever turn comes next, a journey or a night's sleep too. Its row has a last hour, set when it begins, by which the watch has dealt with it or it has taken what it wants. So nobody stays
in hiding because the hero went away, and the place in the campaign for the next incident is free again.

| What happens | Whose rule |
|---|---|
| A fight | The fight's own door, with watchmen and companions as allies |
| Talking it down, paying it off | Parley, toll and gift, as in encounters |
| A broken smithy | The condition of places, with one new cause, `creature`, and its own lines for each stage of damage. It stays broken until somebody repairs it, by the rules for repairs |
| Who saw it, what they think | People's memory, news and reputation |
| Killing something the town holds sacred, or a person | Crime and law, belief |
| "Why did it come?" | A quest offer, or a fact that waits for its day |

**However it ends, a record stays:** who saw it, who helped, what was damaged, what was taken or promised, and how it was settled. News, memories and
any later quest are told from that record.

**Limits.** No named person dies of it by itself, and it damages at most two buildings by one step each (Q-1161). That holds for its own blows too,
as long as the hero isn't fighting it: a named person it would kill is hurt and gets away. Once the hero fights it, the fight's own rules hold
for everyone in the fight. The game master's
limits hold: three events a day, a breath after a peak. One the player asks for is exempt from the day's limit. At first it comes **only when asked for**;
later a setting lets the game master start one, at most one a week of game time (Q-1162).

**It is a rule, not a picture.** In the map view it is told in the story and marked on the map, and can be played to its end.

## 10. Drawing what has never been seen

- **Most of the art is fixed code.** It costs nothing and is there at once.
- **Only new things are drawn by the model**: this creature, its lair, a strange object. It sees its own picture once and corrects it. It is asked
  through the game's own way to its models, like every other call, so any model can be set for it; on the owner's machine that is Sonnet
  5.6 through the CLI.
- **It writes a drawing, not a program.** On the trial page it wrote a program. In the game it writes a list of drawing steps: a palette, shapes, lines,
  spots of colour, shading, outline, mirror, layers, frames of movement, and two things that make fine work possible: repeat a step, and simple sums
  with the repeat's number. Our own code reads the list and draws it. Nothing the model wrote is ever run, so there is nothing to lock in, and
  the server can draw it with no page open.
- **Whether it draws as well is tried first**, outside the game: ten things from the trial page, drawn both ways side by side. Of the 61 programs saved
  there, 47 used loops and 33 used sums, which is why the list has both. If the list is clearly worse, we stop there and the stand-ins stay until
  the owner has decided. Running the model's programs in a sealed frame is possible, but it gives up two of the promises above (nothing the model wrote is run; the server
  draws). It would need a plan and a review of its own: whose page may send a picture up, that the server checks its size and writes it anew as plain pixels, and
  that it takes only the one it asked for.
- **The list has limits**, checked before anything is drawn: its length, how many steps it comes to when repeats are counted out, the size of the picture, the number of
  frames and colours, how deep repeats may lie in one another, how large a number may get, division by nothing, and the time it may take to draw. Over one of them, the model is told which and tries once more; then the stand-in stays.
- **Measured on the trial page** (eight events, none failed): the first sign after 3 seconds, a plan in 15 to 25, the creature in 20 to 45,
  everything in 39 to 83; 8 to 10 calls and 16,000 to 25,000 tokens of output. That was with Claude; a small local model hasn't been
  tried and may not manage it, and then the stand-in stays.
- **It is work off the turn**, in the queue behind the story. No turn waits for a picture. Until it is there, a shadowed shape of the right
  size stands in.
- **Drawn once, kept for the world**, and used again. A setting turns it off, for those who pay by the token.
- **Only pixels are saved and shared**, so a published world never carries the model's work to another player in any other form.

## 11. What the other plans get from this one

Farming and the other activities count on this view. What they can build on:

- **The ground (4.1)** of any place, theirs included: a holding is a place with a grid.
- **The square the hero faces**, and one key for "do it here".
- **Gathered acts.** A walk may carry acts done on the way ("watered these six beds"), sent together as walks are, shown at once and
  put back if refused. The act and its price belong to the activity's own rule. The shape of this is fixed with the first activity that
  needs it, not before.
- **Art by list.** A plan hands over a table of what it needs drawn: name, size in squares, states (seed, green, ripe, dead), by genre. This
  session draws it into the packs.
- **People's work seen**: a table from activity to pose and tool, which people's own time fills.

## 12. What is stored

| What | Where |
|---|---|
| A settlement's grid | The campaign's map definitions, with a revision, what it was made from and which place each square belongs to, outside the document. Never changed once saved |
| What has changed on a ground: doors forced, barrels gone | A new section of the campaign, by the ground's name and the thing's, only what has changed (4.1). Not the map instance: undo doesn't bring that back |
| Damage to buildings | `place_works`, as today, and nowhere else |
| That a command may be taken over | A column of its claim, from step A |
| The hero's square | The map instance, as now; undo puts it back by an event of its own |
| Who has had their look at a hidden hero | With the hiding, or the visit made in hiding |
| Parts of a minute walked; the count of walks and of real-time stretches | The campaign's clock section |
| Whether undo stops at a turn | A column of the history's row, from step A |
| When the hero was asked to leave, or to show their face, to the part of a minute | With the visit, and with the guard's look (5.5). Step 2's document version |
| Names read from signs | With what the hero knows, apart from the places they have been |
| The fight's clock and pools, the lines kept for the telling | The fight's own section, only while a real-time fight is on |
| Turns or real time, speed, which notices pause, beaten foes alive | The campaign's settings |
| Beaten foes: who, where, state, till when, what was taken, and what one without a record can answer | A part of the campaign of its own (8), and facts that wait for the hours |
| The incident: what, where, stage, last hour, its wounds, who fled and where to, what it did | A new section of the campaign, one row |
| Drawings | A new table: world, subject, pixels |
| Map or Walk, sound, width | This browser only |

`after-hollowmere` is at document version 87 and migration 0255. Each step here takes the next free ones when it is built.

**A campaign that is exported or brought up to a new version keeps its grounds.** The document carries what has changed; the export carries the street layouts (4.2); an upgrade never makes a layout anew.

New rules get their rows in the mechanics table and the coverage list and their nodes in the system map, and stay pure. No world's
names and no genre's words appear in them.

## 13. Build order

**First:** `after-hollowmere` merged into main, with the owner's playtest done, since it changes the fight rule and the turn.
The work then goes on main. The *Walk* button stays hidden behind a setting until the stop of step 3; until then nobody sees a
difference except better street fights.

At a **stop**, the owner tries it and says whether to go on.

| Step | What | Done when |
|---|---|---|
| **0. The bench** | Built outside the game | Done 2026-12-31, the owner is satisfied |
| **A. The quiet turn** | 5.6 with undo's column and the limit of its own, the ticks and the world's part of 5.4, and the marks of 5.5 on steps and proposals, in the game as it is. Nothing to see | The turn's overhead measured on a quiet machine and within its limit of 150 ms; and, apart from that, the figures of 5.6 hold for a made-up quiet turn that passes minutes, broken off at each of the four moments (5.6) and taken over after a crash, also by two at once and with the first one waking up again; the mixed row of 5.4 comes out as written there; the same minutes from 09:56, cut up in every way, are the same ticks; thirty short ones and one long one end in the same world, needs on average |
| *T0 and T1 of towns-and-homes* | *Towns with plans of their own. That note's work, not this one's* | *That note's own checks* |
| **1. The ground** | 4.1 and 4.2 for every settlement, at four sizes; the counts of 4.4 and the times of 4.2; the lists of rules that go by the place (4.2) and of rules that wait for the next turn (5.5) | A street fight in the map view is fought in that street, in all shipped worlds and a Hollowmere campaign. Every door can be reached and none is inside a building. What the hero can't know isn't in the answer. A forced door, a barrel gone and a damaged building are the same whichever of its places the ground is asked for, also when a fight that crossed the line did it. Each of them is undone with the turn that did it, also twice in a row with a step of the hero's in between. A campaign exported and brought in again, and one brought up to a new version, stand on the same streets with the same door forced. Somebody in a back room is named and has no square. Repaired, a damaged building is whole in the picture, for a walk and in a fight. A shot down the street, round a corner and out of a door does what 4.1 says, and a foe who can shoot at the hero is shown to them, unless it is hiding. A house raised in play changes its own lot and no other square, and renames nothing, nor does making the furniture in another order; a newer maker changes nothing in a campaign under way |
| **2. Walking** | Section 5, all of it, and that a walk lets no beaten foe go (8), tried through the API and a plain test board | A scripted day on foot: shops shut, needs rise, doors refuse as they do now, no walk is counted as a turn. And each of these comes out right: the same walk sent twice, an answer lost, a talk while a walk is on its way, two windows, the page closed, a new layout, a shop that shuts, the watch arriving or a hearing falling due halfway, thirty short walks against one long one, a walk begun while a meeting is on, undo after 300 walks, an arrest on a walk undone, more than 600 walks in an hour, a talk in a room followed by a walk and then any act (the hero stays on their square), sneaking past somebody twice (one look), a step onto the green (the watch still comes, the hero is still hidden, beaten foes stay), nobody vanishing or jumping as the line is crossed, a town never entered before that fills up while the hero only walks, also when its first job failed, a flood that comes, a quest's deadline that passes on the way (told, in the journal, and undo stops there), somebody who comes up (still there once it is a turn), asked to leave and walking to the door (nobody is told), a companion who has just warned is still there after three walks, a walk broken off at each of the four moments (5.6), a walk into the unknown part of a mine (nothing of it was sent before it was seen) |
| **3. The board** | Section 6: towns, rooms, sites, waysides, roads; both packs; people, light, weather, talk, doors | A morning in each shipped world, a whole day in Lamplit Rest (5.1), and the same campaign opens unchanged in the map view. **Stop: is walking there better than clicking the map?** |
| **4. Fights in turns on the board** | 7.1 and 7.3. The rules stay but for two additions, each with its row in the rules' coverage: the forecast, and barrels that blow up | Any fight, anywhere, can be played to its end in this view. **On a ground that was there before** (a drawn room, a site, a wayside, no ground at all), and with no barrel on it, every simulated fight is the same as before, blow for blow. Fights in a street can't be: step 1 gave them another ground and more to see. They have a set of their own from step 1 on, with bows and guns at long range, and it is that set which mustn't change here |
| **5. Beaten and alive** | Section 8, in both views | Each choice can be made, by button and by typing, and each has its aftermath a day later. After a walk among them, and after another fight, those tied up are still there; nothing is paid twice, also when a deed is broken off at each of the four moments (5.6), and undo gives the foe back as they were. A nameless bandit is asked who sent him, once where the campaign knows it and once where nobody did |
| **6. One act at a time** | 7.4, point 1 only | Every simulated fight is the same as before this step, blow for blow, those in streets too |
| **7. Real time** | The rest of 7.2 and 7.4 | The points come out right at every mark in the test of 7.2; the figures of 7.5 hold, in streets as well, both modes seeing alike; a stretch takes at most 150 ms, from request to answer with the saving, with ten fighters on a street in a campaign of 1 MB. A fight that is saved, closed, opened, undone and played on ends exactly as one that wasn't, and so does one cut into other stretches, or with a stretch broken off at each of the four moments (5.6). Played through the turn pipeline and not only the fight rule: an ability with a wait of 2 is ready after the same number of the hero's marks as of turns; undo after a lost fight lands where time last stood still, and without a stop before the fight; a fight of 20 marks is 20 turns played, one entry in the journal, one telling; the watch comes in the middle; a companion warns in the middle. **Stop** |
| **8. Incidents** | Section 9, in the map view first, then here | One can be settled in each of its ways, and the town still shows it a week later. Played through: the hero wounds the creature, runs, and comes back after an hour (it has those wounds), and in another game after a night (the watch has settled it, and it isn't there). Everybody who fled is back where their day has them at that hour, also when the hero left in the middle or slept through the end. Undo brings back the stage it was at, who had fled and what was whole; broken off at each of the four moments (5.6), it is settled once |
| **9. Things never seen** | Section 10, beginning with the ten things drawn both ways | A new creature is drawn while the game goes on, and is met again as the same picture |
| **10. The owner's evening** | A walk, some talk, an incident, a fight in each mode, in a fantasy world and in Vesper-9 | The owner decides whether it is shown to everyone; then the player guide, first-time help and the desktop release |

People's own time, the rest of towns and homes, and farming can start after step 4: from there on their picture is ready, and steps 5
to 9 touch fights and events, not streets or days.

**Checks.** Every step: the suites its files belong to, the line and architecture checks, the system map. Step 1: the published-world
goldens, whose difference is explained in the commit. Steps 1, 2 and 7: the latency gate and how fast a campaign's history grows (step A too). Steps 4 to 7:
all fight simulations before and after. Steps 5 and 8: the playthrough suite with the new scenes, and the intent and narration
gates, since prompts change.

**What could go wrong**

| Risk | What is done about it |
|---|---|
| Walking is a chore next to clicking a place | A click on a door or a person walks there by itself; the map is one key away; step 3 has a stop |
| The clock runs off while the player just looks about | It counts distance only; the scale is one number; the hour is always on the screen |
| Many small saves: some seven a minute of steady walking, two a second in a real-time fight | A path of their own, built and measured first (step A) |
| Today turns may take longer than their aim in a big campaign (p95 191 ms at 1 MB on a busy machine, aim 150) | Measured on a quiet one and put right in step A. Real time has its own figure in step 7, and slows down before it skips |
| Splitting a foe's turn changes fights in turns | A step of its own, which ends only when they match exactly |
| Two boards to keep up | Both read the same ground, the same choices and the same answers; neither holds a rule |
| Towns all look alike | T0 and T1 come first (Q-1247) |
| The streets are empty | Counted in step 1; answered by people's own time |
| Two sessions change the same files | The table in section 3. The town's map is theirs, the grid made from it is ours, and each tells the other before changing the line between them |

## 14. Questions

None holds anything up.

**New with the tenth draft, taken as recommended.** The outside review agrees with both. The owner hasn't said so in their own words yet; either can be changed until step 1.

| | Question | Taken |
|---|---|---|
| Q-1275 | How far does one see in a street during a fight? | As far as the walls let you, as in a room. Today foes more than 8 squares off aren't shown or offered as targets on a grid, though they can shoot at the hero from there. Mines, ruins and caves keep the 8. It changes which shots a player gets to take, so it has tests of its own (steps 1, 4, 7) |
| Q-1276 | Are people round the corner in a town shown where they are? | Yes, those who are out in the open: as a known place, not as sight. It lets nobody aim, notice or be noticed. The list of who is here names them today anyway. Never somebody in a back room or hiding, and not in a fight |

**Decided by the owner, 2026-12-31, all as recommended**

| | Question | Decision |
|---|---|---|
| Q-1270 | Is the turn's own overhead put right first, before towns get their new plans? It shows nothing on the screen | Yes. Walking and real time both stand on it, and the other plan asks for it too. If a quiet machine shows it within its limit, there is nothing to repair |
| Q-1271 | If something began during a walk (an arrest, a fight), does undo go back to before that walk? | Yes. Otherwise it would also take back the talk before it |
| Q-1272 | A foe without a name, left alive: what is it worth? | The full experience, or sparing would be punished. Coin and things only if you take them |
| Q-1273 | May players you have invited use real time from the start? | Yes, once quiet turns have their own limit. They cost no model. Each plays a campaign of their own, alone: this isn't several players in one fight. Besides the limit for each player there is one for the whole server, on how many stretches it works out at once; step 7 measures how many it can carry. Above it stretches wait and fights slow down |
| Q-1274 | How does hiding work on foot? | One roll holds while you stay in the place, at half pace; each person awake gets one more look when you first come within five squares in plain sight |

**Decided by the owner earlier the same day**

| | Question | Decision |
|---|---|---|
| Q-1156 | Which town? | **All of them**, and every other kind of place |
| Q-1158 | Does walking take game time? | **Yes** |
| Q-1160 | Nameless passers-by? | **No.** Everyone you see can be talked to |
| Q-1165 | Does a real-time fight stop by itself at notices? | **No.** They fade; pausing is a choice, off at first |
| Q-1170 | Cards or slots? | **Slots** with number keys |

**Taken as recommended.** The owner has seen these and asked for the full plan without objecting. Any can still be changed.

| | Question | Taken |
|---|---|---|
| Q-1157 | Beside the map, or instead of it? | Beside it, one button |
| Q-1159 | New streets for fights in campaigns already going? | Yes, from the next arrival in a town |
| Q-1161 | How much harm may an incident do? | Two buildings by one step, no named death by itself |
| Q-1162 | May the game master start one unasked? | Not at first; later a setting, at most one a week |
| Q-1163 | Turns or real time by default? | Turns |
| Q-1164 | Does the hero go on striking until told otherwise? | Yes |
| Q-1166 | How far does undo go in real time? | To the last time the fight stood still |
| Q-1167 | When is a real-time fight narrated? | At the end, and when you stop and ask |
| Q-1168 | Real time on the map view's board? | Yes, after step 7's stop |
| Q-1169 | Before or after the plan after Hollowmere? | After it is merged |

**Taken as recommended, after the outside review.** The review the owner passed on agreed with all five, some with a condition, which is
in the plan now; the owner said "continue". Any can still be changed.

| | Question | Taken |
|---|---|---|
| Q-1247 | May the first two steps of towns-and-homes (the plans of towns, on today's map) go before the pixel board? | Yes, and before step 1's streets are stored. Otherwise walking is judged in towns that are all laid out alike, and towns visited in the meantime keep that layout for good |
| Q-1248 | How fast does the clock run while walking? | 4 squares a game minute outdoors, 16 in a room: some 25 minutes across a village. For now: a whole day on foot in step 3 settles it |
| Q-1249 | Does the hero learn a building's name by walking past its sign? | Yes, within three squares and with nothing in between, unless the place hides |
| Q-1250 | What becomes of foes knocked out, tied up or let go? | As in section 8: awake in one to three hours; loose after eight, or taken by the watch; those the world knows remember it, and a band knows your face |
| Q-1251 | May people's own time and farming begin after step 4, before real time and incidents? | Yes, if a second session is free. They don't touch the same rules |
