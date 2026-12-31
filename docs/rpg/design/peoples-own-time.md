# People's own time: work that ends, evenings, a day off

Status: seventh draft, 2026-12-31. Step 0 of [activities.md](activities.md) (its sections 6 and 8); where the two differ, this note holds. Reviewed by the Claude agent alone, because Codex had no usage left: an earlier review of three rounds, then a new one of four together with the notes beside it, at the end of which it was satisfied. What was found is in [the reviews](peoples-own-time-reviews.md). Q-1236 to Q-1239, Q-1256, Q-1257 and Q-1262 were decided as recommended by the owner on 2026-12-31 (section 11). **On hold since 2026-12-31** at the owner's wish, until the pixel view is in; part of step 0a is written and joined to nothing (section 12). It is the next thing after the pixel view, together with [towns and homes](towns-and-homes.md), which gives everybody a house and the town a plan; farming and the other activities follow.

**The owner, 2026-12-31:** people have occupations, take part in activities and like some better than others (*Bob fishes on his time off from the inn*). And: "for npc schedules, they should have work hours, eg. 9-5, then head home, or tavern, or meet up with friends or family, or other activities".

## The heart of it

**Work begins, and it ends.** At five the weaver ties off her thread and goes home. After supper she does something, and not the same thing every day: she sits with her sister, has a drink with the man from the tannery, walks to the river, or goes to bed early because the week was long.

**There is always a reason, and it can be found out.** She went to the river because she likes it and it was dry. She stayed in because it rained. Whoever asks her hears that, and it is true.

**Three plain things follow for the player.** You learn when to find whom. An evening in town looks different from a morning. And somebody's free time is where you get to know them, since at work they are working.

## 1. What there is today

Checked in the code.

| | Today | What is wrong or missing |
|---|---|---|
| **A day** | Steps from hour to hour, each with a place, a few words and a kind: work, home, leisure, duty (`canon.routines`, read by `rules/routines.py`) | It is the same every day of the year |
| **Hours of work** | Whatever the author wrote. On the Market Road: Bran 15 hours, Marta 15, Aldric 14, Elara 13, three people in a camp 16. Vesper-9 mostly 12 to 16, Aurelia 10 to 22 | **Nobody there has an evening worth the name.** Nothing asks an author or a maker for a sensible length |
| **Free hours** | Worked out from the day (`occupation.free_hours`). Whoever has none is given six to nine in the evening all the same | That is enough to plan a meeting. It isn't enough here: it would send people out while they work |
| **Going out** | Meetings: a drink, a meal, a call, an errand, company. One for every five grown people a day, six at most, and nobody two days running ([social-life.md](social-life.md)) | Everybody else does what they did yesterday |
| **A day off** | None. A creed's rest day shuts its believers' stalls, if the creed forbids work on it | Nobody ever has a free afternoon |
| **A counter** | A shop's hours are the ones its world gives it, or else every waking hour its keepers' written days have them there (`crime/places.py`). An inn's door is never shut by hours. For a meeting it counts as open while its keeper is awake (`meeting_places.open_for`) | None of them sees a keeper who is somewhere else today |
| **What they like** | Up to three free phrases on people made for a town | They colour talk, and nothing is done because of them |
| **Somewhere to go** | The Market Road's town has two places, the tavern and the square. Aurelia and Vesper-9 have more | **No water, no green, nobody's door.** An evening needs at least three places to choose from. [Towns and homes](towns-and-homes.md) gives a town its doors and its green (its 3.4 and 4) |
| **Work as code sees it** | What, where, which hours, whom for and with whom (`occupation.work_of`) | Which of the seventeen activities it is, and how they feel about it |

So the parts are there. What is new is hours that end, a choice for the free time, a day off, and a few likes to choose by.

## 2. Hours of work

**An ordinary working day is seven to nine hours, ten at most.** Which hours depends on the work:

| Work | Hours | Who |
|---|---|---|
| **By day** | 9 to 17, an hour earlier or later | Shops, workshops, clerks, teachers, officials |
| **Early** | 5 or 6 to 14 | Bakers, farmers, fishers, porters, shepherds |
| **An inn with two or more** | 6 to 14, and 14 to 22 or 15 to 23 | One opens, another closes |
| **An inn with one** | 7 to 12 and 17 to 22 | The afternoon is theirs |
| **By night** | 22 to 6 | Night guards, bakers of a big city, a bar in Vesper-9 |
| **Round the clock** | Three shifts of eight | Gates, a clinic, a pump, a reactor |
| **Late shop** | 12 to 20 | One in a settlement with three shops or more |

- **It is the world that says so.** A company in Vesper-9 may ask twelve hours. Then the author writes down why, and the people talk about it. A day of more than ten hours **without** a reason isn't accepted from an author or a maker.
- **Some steps belong to a story** and stay whatever they add up to: Tomas hauls crates by day, and after dusk moves sealed ones that nobody should see.
- **Sleep is seven hours or more.**
- **A bed and a meal can be had until ten at night** in every settlement that has an inn today. Plain meals and provisions come from the stall that is always there, as now. Other goods are bought by day, or in the late shop. Three exceptions: a campaign that keeps its old hours (Q-1236), an evening on which nobody is left to keep the inn (section 4), and the rest day of an innkeeper whose faith forbids work on it, as today (Q-1256). An innkeeper who is short of coin closes in the morning and not at night (Q-1262).
- **Whoever is awake and at their counter still sells,** on their own time too, as today: the game asks whether a seller is there and not whether they are at work. So Bran by his own hearth at three lets you a room. Bran at the river doesn't.
- **A closed door says when it opens,** as it does today.

**Where the hours live.** They stay data, written in the world. No rule shortens anybody's day behind the author's back, so what a page, a quest or a person says about opening hours can't disagree with what happens.

**The check** is one pure function, `hours.problems(schedule, reason="")`. It takes a written day and the author's reason for a long one, and gives a list of sentences, empty when all is well. It names:

- more than ten hours of work and duty in all, when there is no reason (steps marked as a story's aren't counted);
- fewer than seven hours of sleep;
- hours that overlap, or that nobody wrote anything for;
- a day in which no step says what kind it is.

It is built in 0a, where the trial's own days go through it. In 0b a world's own format gets two new optional fields, a reason for long hours on the job and the story's mark on a step, and the check is asked of authors' worlds and makers' people. A bundle without the fields stays valid.

**Which worlds change.** The Market Road, Aurelia and Vesper-9 get new hours for everybody, as a new revision of each. The Market Road's, as a proposal:

| Who | Works today | Then | Sleeps |
|---|---|---|---|
| Bran, the Rusty Flagon | 6-14, 17-24 | 7-12, 17-22 | 23-6 |
| Marta, the Frosted Flagon | 6-14, 17-24 | 7-12, 17-22 | 23-6 |
| Elara, her stall | 7-19, 23-24 | 9-17; supper at the Flagon 19-22 | 23-6 |
| Aldric, captain of the watch | 8-22 | 8-12 on the road, 12-17 in the square. His evening drink stays, and there people still bring him what they saw | 23-6 |
| Tomas, porter | 6-14, 16-22 | 6-14, and 19-22 with the sealed crates (a story's step) | 22-5 |
| Bryn, captain at Frost Haven | 6-20 | 8-17 | 22-6 |
| Wenna, shepherd | 6-20 | 6-11, 15-19 | 22-5 |
| Thorin, Elandra, Kael, in their camp | 6-22 | 8-17, the evening by the fire | 22-6 |
| Mira | No work | As now | 0-8 |

**The Market Road also gets one place more: the ford,** a bank by the water ten minutes from the square, with a map and a picture like its other places. Without it there is nowhere to go but the tavern. The rule for makers: a settlement with evenings has at least three places people go of their own accord, one of them in the open.

**A campaign under way keeps its people's days,** since it carries its world with it. Its people go out in the hours they truly have free, and somebody who works or duty-stands every waking hour there has none (Q-1236).

**What else reads these hours.** Some seventy files ask for somebody's day, work or whereabouts: who sees a theft, when a house stands empty, when a lesson or a job can be, who answers a call for the watch. They need no change for new hours (0b), but they give other answers. For evenings and days off (0c and 0d) some do need one, because they read the written day alone; section 4 names them. A shop that is empty from five is easier to rob, and there are more people in the tavern who can swear where you were. So after new hours the playthrough suite and the published-world golden are run, and each difference is explained or the hours are corrected.

## 3. After work

### 3.1 When somebody is free

**Own time is worked out from today's day,** in whole hours:

1. Take the hours they are awake. Take away work and duty (a day off gives those back, section 4), **the hours they stand in for somebody,** and what already holds them: a plan of their own, a service, a lesson, a meeting.
2. What is left in one piece is a **window**, if it is two hours or more. The day ends at bedtime or at midnight, whichever is first.
3. In a window that follows a shift and is three hours or more, **the first hour is spent at home:** supper, children, boots off. If their written day has them at supper in the inn in that hour, it is spent there.
4. **One outing a day,** in the longest window, or the later of two equal ones. They are back when the next shift begins, the way counted.
5. Whoever has no work has one window, from 14 to bedtime.
6. **No window, no outing.** The hours that `occupation.free_hours` gives to people who have none are not used here. Asked why, they say they were at work.

| Who | Works | Sleeps | Window | Free to go out |
|---|---|---|---|---|
| Bob, alone at his inn | 7-12, 17-22 | 23-6 | 12-17 | 13-17 |
| A weaver | 6-14 | 22-5 | 14-22 | 15-22 |
| A clerk | 9-17 | 23-7 | 17-23 | 18-23 |
| A night guard | 22-6 | 7-15 | 15-22 | 15-22, it follows sleep and not a shift |
| Tomas | 6-14, 19-22 | 22-5 | 14-19 | 15-19 |
| Wenna | 6-11, 15-19 | 22-5 | 11-15 (19-22 is shorter) | 12-15 |
| Mira | Nothing | 0-8 | 14-24 | 14-24 |
| Bran in an old campaign | 6-14, 17-24 | 0-6 | 14-17 | 15-17 |

This table is the first test.

### 3.2 The order of a day's planning

When the day turns, for the settlement the hero is in, **as the last thing of the day's turn-over,** after the families' news and the sick towns' day (`family_day` and `health_daily` in `session/turn/world_tick.py`). So whoever fell ill overnight isn't sent to the river. Yesterday's rows that have ended go at the same moment, and not before: `social.ended`, which looks back on the day, runs earlier in the same turn-over and still finds them.

1. **Days off, half days and who stands in** (section 4). From this follows who is at each counter and when. The hours of a stand-in are work like any other: nobody is asked to a meeting, a lesson or an outing in them, nor in sleep that was moved for them (section 4). The rules that run earlier in the turn-over and plan ahead (meetings, lessons, people's own undertakings: `social.begun`, `aspirations.lessons_day`, `undertakings/steps.plan`) don't wait for the rows. They ask `counters.kept` (section 4), which gives the same answer for any day, and take those hours as busy. Until 0d it gives none.
2. **Who isn't asked:** whoever `meetings.unavailable` names (held, ill, a child, with the hero, wanted for a scene or a story).
3. **Meetings,** drawn as they are today, earlier in the turn-over. Whoever has one today isn't asked for an evening. Somebody who is only called on at their work still has theirs.
4. **Everybody else,** one after another, in an order shuffled by the day's seed. Each choice sees the ones made before it.

**An evening isn't a meeting.** It has its own record. `meetings.plan` leaves out nobody because of it, and it doesn't count towards the meetings of a day or the chance encounters worked out from them.

**On arrival** somewhere the same is done once for that settlement and that day, except that no meetings are drawn: those there are count, as today. A mark says it has been done, so leaving and coming back changes nothing. The whole day is planned, from the day's seed, and what is over by then is simply over. Marks and rows stay until the day ends. Eight settlements can be planned in one day; in a ninth, people keep their written day.

**It is done before anybody is placed,** or the hero would see everybody at their written place for one turn and somewhere else in the next. A turn's own `move_on` is too late for that: the journey itself says who is there when it ends. So there is **one function for "the hero comes to a settlement"**: it returns the plan's change if that settlement has none for the day, and the change is applied before anybody is asked who is present. Every place that asks this for a hero who has just come somewhere uses it: `session/turn/travel_leg.py` (arriving, and turning back), `session/turn/passage_ride.py` (a stop, and the end of a ride), `rules/combat/stakes.py` (waking up after a defeat), `rules/crime/cells.py` and `rules/crime/court.py`. The full list is made in 0c by a search for `present_at`. In a town whose people have no homes yet it gives those out first ([towns-and-homes.md](towns-and-homes.md), 4.1), so that a first evening's visits have doors.

**When the hero arrives on another day than they left** (0:00 belongs to the new day), that function writes nothing. The journey is worked out from the campaign as it stood on leaving, and the days between haven't been lived yet: their meetings, illnesses, deaths and new jobs come only when `move_on` runs each midnight after it (`run_planned_turn`). A plan made on Thursday evening for Friday would send Hanne to the ford at the hour of the meeting she is given that night, and Bob would say he is there with her. So:

- **the arrival day's own turn-over gives out the homes, if there are none yet, and writes the plan,** last as always, from that day's state. At a midnight with the hero still on the road, only the settlement they reach **that same day** is planned, and none on the days before. `move_on` knows the minute of arrival (`on_road`);
- what the journey has to know beforehand, such as whether the gate is manned, it asks of `counters.kept`, which answers for any day;
- the people the journey itself wrote down as present are only a guess then, and hold nobody as a scene would. `move_on` places everybody afresh, and the lines that say who is here are made after it. The change itself says that its list is a guess, since after a defeat there is no `on_road` to tell by. **On such a turn nobody is told as coming or going,** and only those placed at the end count as met or seen (`comings_and_goings`, `family/news._met`, `party/voice` read that list today). The list isn't left empty, because the law asks it who saw the hero go in;
- waking after a defeat, a ride and a cell follow the same rule when their hours pass midnight.

**The border between two days.** Shifts and sleep don't stop at midnight, so a day's plan writes the rows of **every shift that touches its 24 hours, or whose moved sleep does:** those that began yesterday and are still running, today's, and tomorrow's early ones, whose stand-in has to go to bed this evening.

- Each row is kept by shift, day and person, and is written once. The next day's plan finds it and doesn't make a second one.
- What is known of tomorrow (days off, and who stands in with which sleep) is busy time in today's choice. So whoever stands in at two in the morning isn't at the tavern at ten.
- An illness known only today can't ask for sleep in hours that are past. Whoever could only have slept then can't stand in.
- The hero who arrives half an hour after midnight finds the night's stand-in at the gate, since that shift touches the new day.
- `move_on` cuts a turn at midnight and places people there before the new day is planned. After the planning they are placed once more, so that a stand-in whose hours begin at midnight stands there at midnight. **This second placing counts from the start of the piece of the turn that has just ended,** and not from the clock, which stands at midnight already (`world_tick._people` takes it from there): counted from the clock, nothing would have turned, and a stand-in who is talking to the hero would stay.

**Each beginning and each end turns somebody's day.** People stay with the hero until their own day turns to its next step (`routines`). So the start and the end of an outing, a stand-in's shift, a half day and a moved sleep all count as such steps. Whoever you are talking to when their evening begins says so and goes, as they do today when their work begins.

**Where it ranks.** Everything that holds people today stands above an outing: being held, ill, with the hero, in a scene; a plan, a service, a lesson, a meeting, a contest. Standing in comes below being held, ill, with the hero or in a scene, and above all the rest. The outing stands above their written day.

**One reading of today's day:** `routines.day_of(simulation, person, day)` is what `days_of` gives now (the written day, a new job, a new home, closing early), with whatever of the rows touches that day laid over it. The hours somebody works for the hero by the hour ([farming](production-and-farming.md): they stand with the steading, not in `jobs`) are laid over it in the same way, and are a plan like any other: busy for standing in, meetings and outings, and counted toward the twelve hours in one go and the seven hours of sleep. They rank above an outing and the written day, and below a stand-in's hours: nobody can be hired for hours in which they stand in, or sleep for it. Hired into the hours of an outing that is already in the rows, they go to work instead; the outing ends or falls away, and its line says so. Hours of their own shift that the hero takes are an absence at their counter. Closing early is applied once, last, to the day that has come of it (section 4). Whereabouts, sleep, the next step and the turning ask it, each for the day its minute belongs to. `days_of` stays as it is, for rules that plan ahead or ask what is usual. **A step is compared by its place, its start and its end, never by its number in the list,** since rows laid over a day shift the numbers: `whereabouts` and `crime/notice.next_step_minute` compare numbers today.

### 3.3 The choice

Each person gets the same steps. Every roll is seeded by the campaign, the day, the person and what it is for.

**First: is it a day for something they like?** One roll of a hundred for the person and the day. A loved thing takes 43 of the hundred (three days in seven), a liked one 14 (one in seven), in the order loved first, then as listed. All together never take more than 60. Outside those it is an ordinary day.

- **After three missed days for the same thing within ten,** it is tried every day without a roll, until they get to it. Then its misses are forgotten.
- **A tired person** doesn't go for what they only like. For what they love they still go.

**Second: can it be done?** The places the like can take them (section 5), nearest first, equals by id. Only for a walk somebody likes are those in reach taken in an order drawn for the day, so that a walker doesn't stand on the same bank all year. A place will do when all of this is true at the hour:

- it is open (`meeting_places.open_for`), and if it serves guests, **one of its keepers is at work or standing in,** not merely awake. A place with no keeper by name counts as open, as today;
- it is out of the bad weather, or indoors;
- it is within half an hour's walk of home by roads that are open **that day.** In a town with homes the way is counted from their own door, by the one rule for minutes in [towns-and-homes.md](towns-and-homes.md), 4.4, which gives the same number before and after a house becomes a place. Without homes, a home that is no place counts as at the settlement's middle, as for meetings (`meeting_places.point`). Roads: each road is asked with `ways.road_open`, without the hero's own permits. The ten minutes the game assumes inside one settlement count only when no road at all is written between the two places. If there is a road and it is shut, it is shut;
- fewer than eight of the named people will be there then, written evenings, meetings and earlier outings counted, those at work there not;
- nobody they are at odds with will be there then, and it isn't the thing they can't stand.

If no place will do, that is a **miss,** with its first reason: shut, weather, road, full, somebody there, or nobody to go with. The evening goes on with the third step.

**Third: an ordinary evening.** One roll over these weights. Only what can be done, by the same list, is on the table:

| Choice | Weight | More | Less |
|---|---|---|---|
| **Stay at home** | 30 | +15 with a partner or children there; +20 in bad weather; +25 when tired | |
| **Their usual evening,** a leisure step in the window, in their author's words | 25 | | Not there when the day has none |
| **The tavern** | 15 | +10 when they like company | Half when tired. Not there when their usual evening is that tavern |
| **A friend** | 10 | +5, +10 or +20 by their own warmth, 1, 2 or 3 | Half when tired. Not there without one |
| **Family who live elsewhere in town** | 10 | +15 when somebody there is ill, or a child was born in the last 30 days | Not there without any |
| **A walk,** to a public place in the open | 5 | +10 when it is dry | Not there in bad weather |

These figures are where the trial starts, not a result.

**Tired** means more than ten hours of work that day, having stood in that day, or having been out on each of the last three days.

**An ordinary evening counts as what they like when it is that:** a walk for whoever likes walking, a tavern evening for whoever likes company. It fulfils the like and ends its misses.

**The start and the length.** A walk takes an hour, a friend, family or the tavern two, a like two, and a loved one three if they fit. **Staying at home lasts until the window ends,** and gets a row like any other choice, so that somebody who stays in for the rain isn't at the tavern because it is written in their day. **Their usual evening is the written step, with its own hours,** and it begins when the step does. The start is drawn from the hours at which it fits; the tavern isn't before 17 if the window reaches that far, and never before eleven. If it can't be done at that hour, the later ones are tried, then the earlier ones. If somebody chose a friend and nobody they ask can come, they choose once more without that row.

### 3.4 Together

- **A friend** is somebody towards whom their own warmth is 1 or more, and whose warmth back is 0 or more, as for meetings. **At odds** is -2 or less on either side, as for meetings. People at odds never go together.
- **Whom they ask:** the warmest first, equals by the seed, three at most. Not the one they went with yesterday. It has to be somebody who isn't planned yet, isn't tired, and has two free hours at the same time.
- **The answer is yes** if that one likes the thing, or their own warmth is 1 or more; and never if it is what they can't stand. If the one asked is already going somewhere and doesn't keep that for themselves, they go along there instead. **Four people at most** on one outing.
- **A like says whether it is for being alone, with somebody, or either.** Alone: nobody is asked. With somebody: if nobody comes, it is a miss. Either: on half the days they ask, and go alone if nobody can.
- **Where friends go:** to something both like; else to something one of them loves and the other can stand; else the tavern; else a walk if it is dry; else one is at the other's home.
- **Family** means close kin in another household of the settlement. They sit at that household's home, when one of those kin is there and off work.
- **Nobody is visited at their work.** Whoever lives over their counter can be called on in their free hours only. In the others one goes there as a guest, which is the tavern's row and not a friend's.
- **A home that is no place on the map** is still where they are. With [towns and homes](towns-and-homes.md) it is a house in a street: the hero can knock, may be asked in, and somebody visiting is in that house too. Without it, the hero can't walk in and hears the next day where somebody was. **A visit's row names the door** (`home:<settlement>:<door>`), never the place behind it, and it is read when somebody asks. So an evening planned before the hero first walked into that house is still the same evening afterwards. `social/meetings._place_for` writes a meeting at somebody's home in the same way.

### 3.5 One evening, worked out

Hanne weaves from 6 to 14. She likes walking and company. Her warmth to Bob is 2, and his to her is 1. It is Thursday and dry, and she comes third in today's order. Bob hasn't been asked yet.

1. Her window is 14 to 22, the first hour is at home, so she can go out from 15 to 22.
2. Her roll for likes is 71. Walking has 0 to 13 and company 14 to 27. It is an ordinary day.
3. The table: home 30; no usual evening; the tavern 15 + 10, open from 17 when Bob works; a friend 10 + 10, since Bob is free from 13 to 17; no family; a walk 5 + 10. Together 90. Her second roll is 58: home has 0 to 29, the tavern 30 to 54, a friend 55 to 74.
4. She asks Bob. His warmth to her is 1, so he says yes. He loves fishing and she has nothing against it, so it is the ford, from 15 until ten to five, and he is behind his counter at five.
5. The day has a row for each of them, and two lines: *Thursday, the ford, with Bob, because she asked him.* Bob isn't asked again today.

### 3.6 What must come of it

**A tavern is still a tavern, a street still a street.** Hours that end send people home, behind a door. So there is a danger that a town looks **emptier** than it did. The measure: at half past seven on a dry evening, a third to a half of the grown people who are awake and not at work are somewhere the hero can go. Those who live where they work are counted apart, since Bran is at the Flagon whatever he chooses. If it is less, the weights are wrong.

**They are really there:** on the map, in the picture and in talk, at that place and not at another.

**What it doesn't do.** An evening out changes nobody's feelings for anybody by itself (Q-1238). That stays with meetings and with what comes of being together at one place, which exist (`rules/social/together.py`) and have more people in one room to work with. It costs no coin and makes none.

## 4. A day off

**How often is the world's to say, and the workplace's.** Without a word about it: one day in each week of the world's own calendar. A world may say every second week, or none, and so may one job in it. Whoever gets none says so (Q-1237).

**Which day:**

1. If their creed forbids work on its rest day, it is that day. Their stall is shut then already, and nobody stands in for them. A colleague at the same counter who doesn't share the creed works their own hours, as today, so the shop is open in those. At a post that can't wait it is only a wish, as in 2, and others stand in.
2. If they keep a creed whose rest day only asks for a service, they'd like that day. Everybody else has one drawn from the seed. It is drawn once for each person and is the same day every week.
3. Those who share a counter or a post choose in order of their ids, and nobody takes a day that is gone, nor the day before or after one while the week has room, so that the same person doesn't have to stand in twice running. Only when there are more of them than days in the week do two have the same.

A night shift belongs to the day on which it begins.

**What they get** depends on the work:

| Is somebody needed at the post? | Then |
|---|---|
| **No.** A weaver, a tanner, a clerk, a shepherd whose flock can stand in the fold | The whole day. Nobody stands in |
| **Yes, and others work there** | The whole day, if others can stand in, one of them or two between them. If not every hour can be covered, the post is shut for the quiet ones: the middle of the day at an inn, and anywhere else the hours farthest from the stand-in's own shift. If it can't be shut, there is no day off |
| **Yes, and they are alone** | Half a day: the first of two shifts, or the second half of one. Bran's morning, never his evening, so the inn still has a bed for you at night. A shop closes at one instead of five |
| **Yes, alone, and it can't wait** | None: the only healer, the only guard on a gate, a pump. They say so when asked |

- **Needed** are a counter that sells or serves, a guard's post, and a healer, all of which code can tell; and any other work whose author says so. **Can't wait** are the guard's and the healer's, and what an author says.
- **An inn never loses its evening.** With two keepers, whoever is left does what a lone innkeeper does: 7 to 12 and 17 to 22, in place of their own shift. That is ten hours. Want of coin takes nothing from the evening either (the table of closings below).
- **Who can stand in** (Q-1239): somebody who works at the same place for the same master, isn't held or ill and has no day off themselves; who works twelve hours at most in one go, their own shift next to it counted; has their seven hours of sleep, as below; and didn't stand in the day before. **Nobody is made up to fill a gap.**
- **Nobody's day is lost by standing in.** It costs free hours, and their own day off comes in the same week.
- **Their sleep moves with it.** If the hours they stand in cut into their written sleep, they sleep the seven hours before those hours begin, or the seven after they end, whichever is free of work. If neither is, they can't stand in. The moved sleep is part of the same row, so nobody is asleep and at the gate at once. *In one go* means until a rest of seven hours.
- **Past midnight:** rows are kept in minutes since the campaign began, not in hours of a day. One that runs past midnight stays until it has ended.
- **Illness uses the same rule,** with two differences: it may go on for days running, and while it does, and on the day after, nobody else has a day off at a post that has to be kept. So a guard who is ill for five days costs the others theirs, for a week at most (below). Whoever falls ill during a night shift finishes it, and is replaced from the next one: illness counts from the first shift that begins on that day. Today it counts from midnight (`health/sick.off_work` goes by the day), and would take a guard off the gate in the middle of the night. Somebody who is only a little ill and can't be replaced goes on working, as today (`health/sick.off_work`).
- **The door says when it opens, and where they are** if it is no secret: *Shut until five.* At an inn, whose door is open: *Nobody behind the bar until five. Bran is down by the ford.* That line is new, since no inn is ever shut today. They can be met there and talked to. They don't sell you a room from the river bank.
- **A town makes no less for it.** A settlement's sums are an average, and days off are in it already.
- **Left for later:** a boss who calls somebody back, somebody fetched for a wound who gets the time back, and worse goods from a worse stand-in. The first activity that needs one of them brings it.

**One night off at the gate, as an example and as a test.** Orrin has Thursday off, so his night from 22 to 6 is shared:

| | Thursday | Friday |
|---|---|---|
| **Wick** | Works 14-22, his own | Stands in 0-2 (from Thursday 22), sleeps 2-9, works 14-22 |
| **Sela** | Works 6-14, sleeps from 19 | Sleeps until 2, stands in 2-6, works 6-14, sleeps from 22 |
| **Orrin** | Comes off at 6, sleeps 7-15, free from then on | Sleeps 7-15, works from 22 |

**With the day free** the work hours are free hours, and section 3 applies: one outing, up to three hours, up to four for something they love. The rest is an ordinary day at home and in town.

### Who belongs to a post

A post's people are its keepers by name and whoever works at the same place for the same master (`occupation.works_of`). What happens to one of them changes who that is:

| What happened | What the post does |
|---|---|
| **Dead, or moved away for good** | They no longer belong to it. Whoever runs it now, an heir or a runner (`kinship.kept_stall`, `handed`), takes the keeper's place, hours and day off. If nobody does, it is shut, as today |
| **With the hero, held, or sent elsewhere for a while by a fact** | As with illness: the others stand in from the next shift, tonight's included. Back again, they count from the next turn of a day |
| **Ill** | The same, once they are too ill to work (`health/sick.off_work`) |
| **Away longer than a week** (Q-1257) | Standing in ends, and the others have their days off again. The post is kept in the hours those who are left work themselves. An inn with one of two left keeps a lone innkeeper's day. A gate with two of three left has a shift with nobody at it, and the door or the captain says so. Whoever would hire somebody new is a matter for the rules on jobs, not for this one. **The week is counted from** the day they joined the hero or were told to wait (`joined_at`, `waiting_since`; the earlier, when both are there), or were taken (`since`). A world's fact keeps no date, so the first planning that finds them gone writes the day down (section 7). **Their turn in the draw of days off is kept,** so nobody else's day jumps when they go or come back |
| **Taken on, or dismissed** | They belong to it, or don't, from the next turn of a day, **and their new hours begin then too.** Today a new job changes somebody's day at once (`routines.with_job`). Its row gets the day from which it holds, and until then keeps **the work that holds today,** whatever else has been changed since the morning: dismissed at noon and taken on elsewhere at three, they work at the old place until midnight. A dismissal, which removes the row today (`ventures.look`), leaves one until that turning. Then they have the day back that was written for them, as today, and with it their old work. If it is that work itself that has ended, the row says *no work*, which is new: a day without working hours, and a reason to look for some. Work, employer and counter all change on that day, not the hours alone, for everybody who asks the row (`role_of`, `handed`, `early._counter`). A change written **during** a turn-over holds from the day that begins |

**Whoever already has a plan that day doesn't stand in:** a step of an undertaking, a lesson, a meeting fixed before the need arose. The next one who can is taken. A day off is known beforehand, so whoever plans ahead sees those hours as busy (3.2, step 1).

### Who is at the counter: one answer for everybody

Opening hours are read today from the keeper's written day, in several places. A day off seen by one of them and not by another would give a shop that says it is open and sells nothing.

There are two questions, and today they are mixed up:

- **Is it kept now?** That is what a door says and what somebody plans by. **One reading answers it:** `counters.kept(simulation, place, day)`, who keeps a place that day, from when to when, and for whom they stand in. It is the hours the world gives the place, or else its keepers' **work** hours; less days off, half days and absences; plus those who stand in; **less everything that closes a seller today** (the table below).
- **Does somebody sell here now?** Yes when it is kept. Yes too when a keeper happens to be there and awake, like Bran by his hearth at three. The door still says five, and he still lets you a room.

**When it is kept, somebody sells.** There is a test of this timetable for every counter in every hour of a week. The other way round it needn't hold. On the day itself something else may still take a keeper away for a while, as today: a service, an errand, being held. That is laid over the timetable like illness, and the door says when they'll be back. Where a world gives a place longer hours than its keepers work, it is kept in the hours when both are true.

**What closes a counter today, and what `kept` does with it.** Each row has a test:

| Today | In `kept` |
|---|---|
| **No keeper by name, or a keeper with no written day** (`ALL_DAY`) | The same answer as today. It has no days off, since there is nobody to have one |
| **A world's fact has closed it, or the place can't be used** (`consequences.closed_providers`) | Shut, and the door gives the reason it gives today |
| **Closing early for want of coin** (`economy/early.closing`: once short for 30 days, two hours less a day, four hours at least; nothing is sold after that even with the keeper there) | Applied once, to the day as the rows have left it, and never below four hours. A shop loses its last hours. **An inn loses its morning's first hours and nothing else:** a lone innkeeper opens at nine and not at seven, and on a half day, when only the evening is left, nothing is taken (Q-1262). Where an inn has two keepers and the one who is short has only the evening, nothing is taken either. The line at the door, *shuts early these days* now, says of an inn that it opens late. `day_of`, `kept`, `early.shut_now` and `early.told`, which `rest.py` asks, all read this one result. `days_of`, the usual day, is cut by the same rule, and `day_of` begins from the day before that cut, so nothing is taken twice |
| **A creed's day without work** (`belief/days.stall_shut`) | Shut the whole day, asked for each seller as today: a colleague of another creed still sells in their own hours. A post that can't wait is manned by others. A believer's inn is shut as well, as today, and the door says for how long (Q-1256) |
| **Ill, held, away, dead, moved** | The table above |

**It works for any settlement that is planned or can be, and any day.** Where nobody is planned (social life switched off, or a ninth settlement on one day), nobody has a day off and `kept` gives the written hours. Everywhere else, which day somebody has off and who stands in follow from the seed, the written days and the people who work there. A week's pattern is worked out in one go, and it is the same every week (or every two, where days off are that far apart) while the people are the same, its last day counting as next to its first. So a shop in a town nobody has planned yet gives the same answer before you arrive as after.

**Once a day has been planned, its rows are the answer.** For a settlement and day that have rows, `kept` reads those and lays over them only what has taken somebody away since: illness, arrest, death, leaving with the hero. **When that happens, stand-in rows are added,** by the same rule and in the same turn, for those of that person's shifts that begin later in the day, **and for the hours in which they were to stand in themselves;** nobody else's row and nobody's day off changes. If nobody can, the post is empty for those hours, even one that can't wait, and the captain or the door says so. Whoever has the day off isn't fetched ("left for later", above). So a guard arrested at noon whose shift is from 22 to 6 has somebody at the gate tonight. It doesn't work the day out anew. Otherwise a hand taken on at noon would move everybody's day off in the middle of the day, and the door, the seller and the map would each say something else. The new hand counts from the next turning. A test takes somebody on, dismisses somebody and arrests somebody at noon, one of them with a shift that begins at 22, and compares the door, `providers_here` and the whereabouts each time, until the next morning.

**It is worked out once** for each settlement, day and state of the campaign, and kept in memory as whereabouts are, because `opens_next` can ask up to 48 times for one line on a door. The trial prints what it costs.

It is written and tested in 0a. In 0d these ask it, and `hours`, `open_at` and the rest are given the campaign and the day, not the world alone:

| Who asks | For what |
|---|---|
| `crime/places.py` (`hours`, `open_at`, `opens_next`), and `intrigue/doors.py` through it | Is the shop open, when does it open next. Through it: trespass, doors, visits, what the page says. A keeper who lives over the shop no longer keeps it open until bedtime |
| `meeting_places.open_for` | Can one meet there |
| `economy/wares.py` (`providers_here` and the day's list) | Does somebody sell here now. It knows already how an heir sells for a keeper who is gone, and the stand-in goes in the same place, its checks for illness, early closing and creed days included. Prices, stock and the till stay the keeper's |
| `dialogue/reach.service_hours`, `economy/trade.py` and `economy/wares._by_day` | What somebody says about their hours, what a refused sale gives as a reason, and what the page lists by day |
| `leisure.py` (*is at work now*) | Whether somebody has time for a game |
| `routines.next_out`, `crime/others.py`, `life_stories/learning.py`, `party/join.py` | They read `days_of` and mean a certain minute or day, so they ask `day_of` |
| `social/together.py` | Who was awake on a day gone by: `day_of` for that day, as long as its rows are kept |
| `undertakings/steps.plan`, meetings and lessons | Which hours are busy on a day to come |

**Sleep has one reading too.** Three functions answer it today. `crime/notice.asleep` reads the world's written day alone and so misses even a new job; `crime/scene.awake_at` takes a minute, and `occupation.awake_at` an hour, and both read `days_of`. Some twenty files call one of the three: who sees a theft, who hears a lock, who can be spoken to, who is up when two meet. For Wick at two in the morning they would all be wrong. In 0d there is one function, asleep or awake at this minute, from `routines.day_of`, and every caller that means a certain minute asks it (a search finds them; the other two go). Many of them hold only the world and not the campaign, so they are given it: that is most of the work in this step. Only planning ahead goes on asking for an hour of an ordinary day, and takes the stand-in's hours from `kept`. The night in the table above is its test: for each of the three guards and each hour, every one of these readers gives the same answer.

**Tomorrow** can be told as well. Whether somebody falls ill can't, and the door doesn't claim to know.

## 5. Who they are: work and likes

**The activity of somebody's work** is read from the words of their job by a closed table. The first row that fits counts. A word is matched from its beginning, as `aspirations/trades.py` does it, so *blacksmith* has its own entry and *passage* is no sage. The words come from `occupation.role_of`, so a new job counts at once.

| Activity | Id | Words in the job |
|---|---|---|
| Inns and services | `services` | innkeeper, tavern, barkeep, bartender, host, hosteller, barber, steward, servant, cleaner |
| Cooking | `cooking` | cook, baker, brewer, butcher, chef, distiller |
| Farming | `farming` | farmer, gardener, grower, vintner, miller, hydroponic |
| Animals | `animals` | shepherd, herder, drover, stable, groom, rancher, beekeeper |
| Fishing | `fishing` | fisher, angler, net-mender |
| Hunting | `hunting` | hunter, trapper, furrier |
| Woods | `woods` | woodcutter, forester, logger, charcoal, herbalist, forager |
| Mining | `mining` | miner, quarry, prospector, driller |
| Salvage | `salvage` | scavenger, salvager, scrapper, ragpicker |
| Power, water, air | `utilities` | reactor, pump, power, plumber, water carrier, lamplighter, stoker |
| Building | `building` | builder, mason, bricklayer, roofer, thatcher |
| Crafting | `crafting` | smith, blacksmith, armourer, foundry, weaver, tailor, tanner, carpenter, cobbler, potter, tinker, mechanic, engineer, jeweller |
| Research | `research` | scholar, scientist, alchemist, researcher, sage |
| Transport | `transport` | porter, carter, courier, driver, pilot, ferry, sailor, boatman |
| Exploring | `exploring` | scout, surveyor, explorer, cartographer, guide |
| Housing | `housing` | landlord, landlady, letting, caretaker |
| Trading | `trading` | merchant, trader, shopkeeper, stall, vendor, broker, pedlar, dealer |

When the words say nothing, the counter does: who serves guests is `services`, who sells from a stall is `trading`. So Marta, *keeper of the Frosted Flagon*, is `services`. What that can't tell either is `other`: the watch, priests, clerks, teachers. It is never a guess, and a world may say it outright.

**How they see their work:** proud of it, used to it, or sick of it. The author says so. Otherwise somebody whose wish is for other work is sick of theirs, and for the rest it is drawn: one in four proud, one in ten sick of it, the others used to it. It shows in what they say about the day, and later in whether they'd come and work for you.

**Up to three likes and one thing they can't stand,** from a closed list: the seventeen activities by the ids above, and `games` (one by its name, if the author gives it), `music`, `reading`, `walking`, `company`, `prayer` and `sleep`. Each like has how much (likes, loves), whether alone, with somebody or either, and a reason in one line if somebody wrote one.

| Like | Where it takes them |
|---|---|
| Fishing | A place by water: the land there is marked as water, coast or swamp, or the world says that it has some |
| Walking | An open public place that is neither home nor work |
| Games, music, company | A place that serves guests |
| Prayer | Their creed's place |
| Reading, crafting, cooking, sleep | Home, or a place their author names |
| Any other activity | A place their author names, else home, until the activity is built |

- **The author's come first.** World Forge and the town makers write them with the person, from the list.
- **For everybody else they are drawn once and kept.** The first time somebody's settlement is planned, their likes are drawn from the seed: first from their `interests` where the words fit, then from what lies within reach there. The table below says how. **They are written down then,** so a new place, a new building or a move changes nobody's nature.

| Drawn | To begin with |
|---|---|
| Has a like at all | 40 in 100. Whoever has `interests` that fit always has |
| How many | One: 70 in 100, two: 25, three: 5 |
| The first is loved | 50 in 100. The others are liked |
| For being alone, with somebody, either | 25, 25, 50. Games and company are always with somebody |
| Which | Evenly from what lies within reach, their own work left out |
| Something they can't stand | 20 in 100, from what they don't like |
| `interests` that fit | The words of the job table, and for the others their own name and the plain words for it (*cards*, *dice*, *songs*, *books*, *prayers*) |

- **Only what can be had here.** Without water nobody longs to fish, unless an author wrote it, and then that is a story.
- **A liking may come before its activity.** Bran is seen at the ford and says he likes it there. Nobody holds a fish, and nobody says what he caught, until fishing is built.
- **They mind when they can't.** After three misses they say so and are short with their guests, in what they say and not in their prices. There is no number for happiness.
- **It changes only for a reason that happened.** In this step only the author and the game master's existing tools can change it. Being taught, a new friend and an accident come with the activities.

## 6. What you notice

- **In the street:** at five shutters close and people walk home. At eight there's light in the Flagon and six people in it, and tomorrow two of them are others.
- **In talk:** *Are you free tonight?* gets a true answer: when they finish, and what they have in mind. *What did you do yesterday?* gets yesterday's. The model is given the line and words it. If there is no line, they say *the usual*.
- **On a person's page:** their work, when they work, and what you have seen or been told of what they like. Not what is true and you don't know.
- **Meeting them there:** whoever sits by the river is off work, and somebody who is alone by choice says so kindly.

**Not in this step:** being asked along, presents, choosing a job by what they like, getting better at something in free time, results one can hold. [activities.md](activities.md), 6.4 and 6.5, has them, and each comes with the first activity that needs it.

## 7. What is kept, and what it costs

**What the rules need and what people tell are kept apart.** No choice is ever made by reading the lines.

| Kept | For | How much |
|---|---|---|
| **Today:** outings, days off, stand-ins; who, what, where, with whom, from when to when, why | Whereabouts, counters | One row for each person who was asked, and one for each stand-in; those of tomorrow's early shifts besides; kept until it has ended; the settlements planned today, eight at most |
| **A few facts a person:** the days of their last three outings, whom they went with last and when, the days within ten on which they missed what, the last day they stood in, and since when a world's fact has kept them away | The choice | One small row a person, 400 people. When it is full, those of the settlement left longest ago go first |
| **Likes and view of work,** as drawn or as changed since | The choice, talk | In the same row |
| **Lines:** who, day, what, where, with whom, or what they missed and why | Talk | The last ten days, 10 a person for those the hero has met and 2 for others, 400 in all, the oldest first to go |
| **What the hero knows** of somebody's likes and hours | The page | 100 people |

All of it is ids and numbers, no sentences. It is one new section, `own_time`; besides it, a row in the book of jobs gets the day from which it holds and the work before it (section 4). A new document version comes with it, given when it is merged, and older campaigns begin with it empty.

- **Written once, never worked out again.** Asking about last week can't change last week.
- **No model is called.**
- **Ten days in one turn and in ten turns end the same,** because each day is planned at its own turning, from the seed and that day's state.
- **The cost:** under 50 milliseconds at the turn of a day for a settlement of forty named people, and under 150 for 120. It is measured in the trial, and so is one door's *opens next* (under 5). If it is more, fewer people are asked: those the hero has met, and as many others as fit. The rest keep their written day.
- **The setting that turns people's social life off** turns this off too: then everybody keeps their written day.

## 8. The trial: four people, two months

No picture, no game around it: the real rules, asked by a script that prints a diary. The town is made for it, with a tavern, a square, a weaving house, a tannery, a gate, a stall and a ford behind a bridge.

| Who | Lives by | Likes | What it tries |
|---|---|---|---|
| **Bob** | Keeps the inn alone, 7-12 and 17-22 | Loves fishing, alone or with somebody | A counter with nobody to stand in; weather; a place |
| **Hanne** | Weaves with two others, 6-14 | Likes walking, and company | Work that nobody has to man; going along with somebody |
| **Tam** | Tans hides, 6-14, and is sick of it | Loves growing things | A view of one's work; a like that stays at home |
| **Orrin** | Stands guard at the gate by night, 22-6 | Likes a game of draughts, with somebody | Night work; a post that can't be shut; the hours before a shift |

**Others who live there:** Jost and Lise, who weave with Hanne (Jost's written evening is at the tavern); Tam's wife; Sela and Wick, who have the gate from 6 to 14 and from 14 to 22; Greet, Bob's sister, and Nan, who keep the provisions stall from 6 to 14 and from 12 to 20.

So the day off is tried in all its forms: Hanne simply has hers; Bob has half of one; Orrin's night is shared between Sela and Wick, twelve hours each; and when Greet is off, Nan opens the stall later than usual. An inn with two keepers has a test of its own.

1. **An ordinary month.** With the names covered, can you tell the four apart?
2. **A month in which something happens:** three weeks of rain (the region's stored sky is set to it), the bridge to the ford shut for ten days (a flag that its road names), a quarrel between Bob and Hanne (their warmth goes to -2), Orrin ill in bed for five days. Does each of them answer in their own way, and for a reason you can point to?

**Before anybody reads it, it has to pass this.** The first two are judged over a year with each of twenty seeds, so that no lucky month decides. The month that is printed is the first seed's, whatever it looks like:

- what somebody loves is done six times a month or more on average, what they like twice or more;
- nobody does the same thing on more than half the days, ordinary evenings at the same place counted, staying at home not. If Bob fails this at the ford, friends stop going where he was yesterday, before the figure for loved things is touched;
- nobody the hero might need is out of reach for more than half a day without an answer on the door;
- everybody sleeps seven hours in every night and day, stand-ins too, and nobody is in two places;
- printed twice, it is the same to the letter.

**Beside the diary** the script prints what can be counted: evenings at home and out, how often each like was acted on or missed and why, days off and who stood in, and the longest time anybody couldn't be found. For the measure in 3.6 and for the cost it also runs a made town of forty and one of 120.

**Then it stops, and the owner reads.** If the four can't be told apart, the choices are changed, not the wording.

## 9. The order

| Step | What | Done when |
|---|---|---|
| **0a. The trial** | `rules/own_time/`: hours and the check, likes, who keeps a counter, the plan and its lines, pure and tested; the diary. Not joined to the turn | The owner has read both months and says yes |
| **0b. Hours** | The two fields; the three worlds' new hours and the ford; the makers' prompts ask for hours, and the check is asked of what they write | No day over ten hours without a reason; suites and golden explained |
| **0c. Evenings** | State, the plan at the turn of the day and on arrival, `day_of` and with it whereabouts and the turning of somebody's day | One plays a week, and people are where their line says |
| **0d. The day off** | Days off and stand-ins in the plan, the readers of section 4 asking who keeps a counter and who is asleep, the door | No shop says it is open and has nobody in it. Nobody is sent away without an answer |
| **0e. Knowing them** | Likes and work in talk and on the page, authored likes in the three worlds and from the makers | Asked about yesterday, everybody tells the truth |
| **0f. A week in the Market Road and one in Vesper-9** | Played as anybody would | One comes across somebody's free time **without looking for it** |

**With [towns and homes](towns-and-homes.md):** its steps T0 to T4 (the plan of a town, homes, doors) come before 0c, its rooms and flats (T5, T6) before 0f. 0a and 0b need none of it.

0b can be played by itself, and so can 0b with 0c. Until 0d nobody has a day off in the game, so in 0c the reading of section 4 gives the written hours, and an innkeeper goes out only between shifts.

**Tests that hold from 0c on:**

- the hero talks to somebody as their outing begins, and they go; the hero arrives at half past seven, on a journey that began after the evening's rows would have begun, and finds everybody where their row says, in that same turn; the same after waking up from a defeat, and on arriving at half past midnight;
- the hero leaves at eight in the evening for a town they know and arrives at nine the next morning, and does the same over three days: nobody there has a meeting and an outing in the same hours, nobody ill or dead has an evening, no town is planned while they are on the road, and every line is true the day after;
- the hero stands talking to a guard at midnight who has to stand in from then on, and the guard goes;
- the same week played once with every home still a door and once with every home entered beforehand gives the same evenings (with [towns-and-homes.md](towns-and-homes.md), section 9);
- a year in one town: every like is acted on, nobody does the same thing every evening, and somebody has never once been to the river;
- nobody the hero needs is out of reach for more than half a day without an answer on the door;
- a bed and a meal can be had every evening of that year, but for the three exceptions in section 2, and from an innkeeper who has been short of coin for a month as well;
- no coin or goods exist that wouldn't have without it;
- whoever stood in was free, worked there and kept to the limits of section 4;
- somebody ill, held, in a story, with the hero or in a plan of their own is never out for pleasure;
- two people at odds are never planned to go out together;
- on a night before work everybody has seven hours of sleep;
- evenings change none of the meetings drawn that day;
- leaving a town and coming back the same day changes nobody's evening;
- in each shipped world the same code gives evenings that belong there, and no place that isn't.

## 10. What could go wrong

| Danger | Against it |
|---|---|
| **The town looks empty after five** | The measure in 3.6; its weights are changed if it fails |
| **You arrive at night and everything is shut** | Bed, meal and provisions as in section 2; a late shop; doors that say when |
| **Everybody turns up at the tavern** | Eight at one place, tiredness, and home as the heaviest choice |
| **It reads like dice** | Likes and ties decide first, the seed only between what fits. The trial is there to find this out |
| **A quest needs somebody who went out** | Whoever a scene or a quest needs isn't asked, as for meetings today |
| **Burglars have it too easy** | Measured in 0b: how often other people's break-ins succeed before and after |
| **Three worlds change under tests that name hours** | 0b does nothing else, so each difference has one cause |
| **Two answers to "is it open?"** | One reading for all (section 4), and its rule that when a counter is kept, somebody sells |

## 11. Questions for the owner

All **decided as recommended** by the owner on 2026-12-31.

| Q | Question | Decided |
|---|---|---|
| Q-1236 | **Do campaigns under way get the shorter working days as well?** They carry their own copy of the world | No. Their people keep the hours you have learned, and get evenings and days off in the time they have. The price: whoever works every waking hour there has no evenings. New campaigns get the new hours |
| Q-1237 | **How often is a day off where work is hard?** You decided that the world and the workplace say so. What do our own worlds say? | Once a week everywhere, and every second week for the company jobs in Vesper-9 |
| Q-1238 | **May evenings together slowly bring two people closer?** | Not in this step. After the trial you will have seen who spends time with whom, and it can be decided from that |
| Q-1239 | **How long may somebody stand in for another?** | Twelve hours in one go with their own shift, and never two days running, except when somebody is ill or away |
| Q-1256 | **May an innkeeper whose faith forbids work close the inn on that day?** It is so today. It means a day in the week without a bed, in a town whose only innkeeper believes | Yes. It is who they are, the door says when it opens, and a creed says beforehand which day it is. Makers are asked not to give a town's only inn to such a keeper unless they mean it |
| Q-1257 | **How long do the others stand in for somebody who stays away?** For example somebody who travels with you | A week. Then they have their days off again, and the post is kept only in the hours those who are left work themselves. You see what it cost the town that you took somebody along |
| Q-1262 | **May an innkeeper who is short of coin close before ten at night?** Today whoever has been short for thirty days closes two hours early, inns too | No. An inn opens later in the morning instead. Money troubles should show, but not by leaving you without a bed |

None of the seven holds up the trial, which uses the recommendations.

## The test of success

You need Bran, and it is Thursday. You don't look it up. You go down to the ford.

## 12. Where step 0a stands

On hold since 2026-12-31. No turn of the game asks any of this code, and no pass of it is owed to anybody yet.

**Written:** `src/app/apps/rpg/rules/own_time/` (hours, likes, who keeps a counter, the town's day, the plan, its lines); the trial's town and diary in `scripts/rpg_own_time_town.py` and `scripts/rpg_own_time_diary.py`; tests in `src/tests/unit/rpg/test_own_time_hours.py` and `test_own_time_plan.py`, which pass. Two small additions to code the game uses change nothing in it: `works_of` in `rules/occupation.py`, and `hours_taken` in `rules/social/meetings.py`, which nobody passes yet.

**Measured,** a year with each of twenty seeds: every mark of section 8 passes but one. Orrin gets his game of draughts 1.6 times a month, and the mark is 2.

**Not done:** that mark; who is about at 19:30 and what a day costs in towns of 40 and 120; printing twice and comparing; a test of `hours_taken`; the system map's node, the rows in `rules-coverage.md`, lint; a review of the code. The owner has not been given the diary to read.

**To look at when it goes on:** Lise and Tam can go some two weeks without being anywhere the hero can walk up to them, because their work, their homes and what they love are all behind doors. With towns and homes one can knock on those doors.

**What the code doesn't have yet from the fourth draft:** who belongs to a post after a death, a move or a long absence; the closings of today in `kept`; reading a planned day from its rows; `day_of` and the one reading of sleep. The first two belong to 0a, the others to 0c and 0d. **And from the fifth:** rows across midnight and tomorrow's early shifts, stand-ins added during a day, want of coin taken from an inn's morning (0a); one function for the hero's coming to a settlement (0c).
