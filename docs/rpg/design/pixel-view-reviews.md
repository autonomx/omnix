# Reviews of The pixel view: walk every place in the game, and fight there in turns or in real time

What each review of [pixel-view.md](pixel-view.md) found and what was done about it. The plan alone says what is to be built. Section
numbers are the plan's, as the draft that was read had them.

## Second draft, 2026-12-31

**Outside review, passed on by the owner (2026-12-31).** Verdict: approve with amendments. It read the plan and not the code. Each
point was checked against the branch `after-hollowmere` (`c1fdfc5431`) and the fight bench.

| Review point | Third draft |
|---|---|
| O-1. One revision for everything would make a walk or a fight stale whenever the weather changes. Layout, state and what is live should be apart | Taken (4.1). The game has the three stamps already: definition revision and hash, `map_state_revision`, `overlay_revision`. The plan had lumped them together |
| O-2. The server should leave out hidden people, unfound ways and what is out of sight; the camera isn't the hero's sight | Taken (4.1), but ordinary people in the street are shown wherever they are: today's list of who is here names them all |
| O-3. "Clears what is in the way" could clear terrain or houses to reach a door | Taken (4.2): the order of making, furniture alone gives way, and what happens when a door still can't be reached |
| O-4. The walk command needs a contract: revisions, start, path, id, repeats, two windows, what waits for it | Taken (5.3). Command ids and the refusal of stale views exist (`rpg_tactical_spatial_routes.py`, `stale_view.py`) and are used. **One difference:** the world's own work between two walks doesn't refuse a walk, or steady walking would be refused for nothing the player did |
| O-5. Something may happen in the middle of a way that has been walked on the page already | Taken (5.3, 5.4): the server walks it in order and answers with how far. Beyond the review: walks are sent at the clock's own full ten minutes, so this is rare |
| O-6. With 14 points and acts 0.6 seconds apart, a turn's acts could need 8.4 seconds | **Doesn't arise**, and the plan says why now (7.2): the cheapest blow costs 2 points (`rules/action_points.py`, `PRICE_LEAST`), and a walk of many squares is one act. The most is 7 blows, 4.2 seconds. Taken: a test over every fighter there can be |
| O-7. Does the speed setting change the rule? | Said (7.2): no. A turn is 60 tenths; only how fast the page plays them changes |
| O-8. No order for things that happen at the same moment | Taken (7.2): the order the bench has, written down |
| O-9. The equality check is too narrow, and the sword's figure means the gate fails | The width is taken (7.5). **The sword's figure was wrong, not the rule**: it came from 28 fights. 1,200 a side give 80% in turns and 79% in real time for the sword, 79% and 83% for the bow. The gate now counts the margin of error |
| O-10. Real-time commands need ids and revisions, and undo must take everything back | Taken (7.4). Undo already rebuilds the whole earlier campaign (`session/turn/rewind.py`); a test in step 7 shows it for real time |
| O-11. Better a list of drawing steps than a program from the model | Taken (10), as what is tried first. The programs saved on the trial page use loops and sums, so the list has both; the sealed program stays as the way back if the list draws clearly worse |
| O-12. The model should be reached by the game's own way, not a special connection to the CLI | Taken (10) |
| O-13. One incident for each settlement, not one for the whole campaign | **Not taken** (9). An incident comes to where the hero is, and there is one hero. A second one elsewhere would run unseen, and what happens unseen has rules already: pressures, politics, news |
| O-14. Where people go when the nearest door is shut; named people safe from the creature's own blows; damage that lasts; a record of every ending | Taken (9) |
| O-15. What "beaten" means for beasts, machines and the dead; one final end; no timers | Taken (8). The game's table of kinds already says who speaks and who ever breaks, so no new list is made. Dragons never break by it, and so fall as now |
| O-16. T0 and T1 of towns-and-homes before step 1, not before step 3 | Taken (3, 13): before any street grid is stored. The code of step 1 can be written meanwhile |
| O-17. More cases in the checks of steps 2 and 7; the 150 ms from request to answer | Taken (13) |
| O-18. Sizes in pixels, zoom, how much is kept in memory, what the 60 pictures a second are measured with | Taken (6.2) |
| O-19. A genre without a pack shouldn't fall back without a word | Taken (6.2): the view says so once, and a test covers every kind the shipped worlds use |
| O-20. A step at a slant; ties when somebody is moved to the nearest square; clicking a moving person; the walk to a door as picture only | Taken (4.2, 4.4, 5.1). The way-finder has the cost of a slant (14 to 10) and cuts no corners; `_nearest_open` has its ties. New: several people carried over at once |
| O-21. The five open questions as proposed, Q-1248 only after a day's play, Q-1249 only with a free line of sight | Taken (14) |

Found while checking, beyond the review:

- What the hero knows of places today is only where they have been (`map_world_integration.py`), so a name read from a sign has to be a fact of its
  own (5.6).
- Undo skips the world's own steps by the kind of turn (`undo_target`). A walk needs a kind of its own there (5.3).

It didn't check the code, and says nothing on how the plan fits the companion orders or the notes about people's days.

## Third draft, 2026-12-31

**Codex didn't review it.** Its run ended without a review: the Codex settings on this machine now name a local model it can't use with this account, and its own models have no
usage left until 20 January 2027. By the rule for that case a Claude agent reviews alone, from here to the end.

**Claude agent, round 1.** Not satisfied: 1 blocking, 10 major, 9 minor. It read the plan and the code on `after-hollowmere`; it ran and measured nothing. Each point
was checked in the code by whoever wrote the plan.

| Finding | Fourth draft |
|---|---|
| A1-1 (blocking). Nothing can stop a walk at the minute something happens: the turn passes its whole time and works the world out once at the end, and there is no world step "at a full ten minutes". Every short walk adds a whole tick | Taken (5.4). The end of a stretch is found before it is played, from a table of moments that are known beforehand; the world does its part only there; a walk counts ticks by the full ten minutes the clock passes. The third draft's claim was wrong |
| A1-2. Undo looks at the last 200 rows and would find nothing after half an hour's walking; the server doesn't know when a fight stood still | Taken (5.5, 7.4): each row says whether undo stops at it. Whether it stops at a walk something came of is Q-1271 |
| A1-3. 600 turns an hour, walks and stretches counted | Taken (5.5): quiet turns get a limit of their own. Q-1273 for invited players |
| A1-4. The first walk would let every beaten foe go | Taken (8): not while the hero stays on the same ground |
| A1-5. The last fight's record can't hold the tied up; the nameless would be paid twice or not at all | Taken (8, 12): a part of the campaign of its own. What the nameless are worth is Q-1272 |
| A1-6. After a talk in a room the hero is put back beside the one they talked to | Taken (5.3), with a case in step 2's checks |
| A1-7. Ids, dice and cards go by the turn's count, which a walk doesn't move; no rule for sneaking on foot | Taken (5.5): a count of its own. Sneaking is Q-1274 |
| A1-8. One street grid, but a town's public grounds are places of their own | Taken (4.2): each square names its place, and a walk ends at the line. To be settled with the other session (3) |
| A1-9. It isn't said when a town gets a new layout, and drawn rooms follow another rule | Taken (4.1): what a layout was made from is kept with it |
| A1-10. The turn's overhead is a hidden first step | Taken (3, 5.6, 13): step A, beginning with a measurement on a quiet machine. Q-1270 |
| A1-11. Rules the bench has are missing, and what lasts "a round" has no one count | Taken (7.2): four more rows, and a table of whose count each goes by |
| A1-12. Space while the server is ahead of the picture | Taken (7.2) |
| A1-13. Where the hero stands after a door | Taken (5.2) |
| A1-14. Letting the world's own work pass is new, not something the game does | Taken (5.3). The file for the words is `edge/api/stale_view.py`, not in the session as thought |
| A1-15. `map_state_revision` rises with every step; one kind of map event | Taken (4.1) |
| A1-16. The game master's waiting proposals would fall into a walk | Taken (5.5): they wait for the next turn that isn't quiet |
| A1-17. "Kill them all" with the watch near | Taken (8): one act, seen once |
| A1-18. Fleeing people have no doors in most towns yet | Taken (9): a rule about places; the picture finds the door |
| A1-19. The sealed program gives up two promises; more limits for the list | Taken (10): it is no longer the way back, but a decision with a plan of its own. The limits are added |
| A1-20. Step 2 tests incidents, which come in step 8; barrels change fights in a step that says rules don't change | Taken (13) |

Its smaller remarks are taken too: speaking aberrations, words for a creature's damage, what a foe keeps in its head between two blows (7.4), and the number of files that ask
whose turn it is, which is counted anew in step 6.

It didn't check: which places of Aurelia and Vesper-9 are towns by the atlas, `map_observer_runtime.py`, `foe_warnings.py`, the rules for parley and tolls, the web side,
and the notes on farming and activities.

## Fourth draft, 2026-12-31

**Claude agent alone (round 2): not satisfied.** The 20 findings of round 1 are closed. 4 major and 5 minor new ones, most of them about rules the fourth draft had brought
in. Each was checked in the code (`8190b46e4d`) and holds; all are taken.

| | Finding | Fifth draft |
|---|---|---|
| A2-1 major | A walk that moves only the clock loses its minutes for the world: `move_on` looks for what is due only between the hour before a turn and the hour after | 5.4: every walk with a whole minute runs the world's part, as every short turn does; a mark is the other way if that is too slow. Test: thirty short walks and one long one end in the same world (needs on average, since the part of a point is thrown for) |
| A2-2 major | With all proposals waiting, a town entered for the first time stays empty while the hero only walks | 5.5: decided kind by kind. What fills the world in is taken in at a full ten minutes, the rest waits; a new kind waits until somebody decides |
| A2-3 major | A step over the line between two places on one grid shakes off the watch, ends hiding and frees beaten foes | 4.2: such places are one ground, with a table of what goes by the ground and what by the place; a fight keeps the place it began in; the ground's state is kept once |
| A2-4 major | "The last such row" is wrong for undo after an undo: `undo_target` goes on from where that one returned to | 5.5: rows undo stops at and an undo's own rows, newest first, with today's walk back. Tests in 5.6 |
| A2-5 minor | What a walk is once something comes of it | 5.5: an ordinary turn from that moment, with the list |
| A2-6 minor | Who has had their look must be kept; the square for it is missing in 5.4; who is asked; `walk` must count as unseen | 5.4, 5.5, 9, 12 |
| A2-7 minor | Only moments later than now may count; floods and fires are missing; tiredness has no stop today | 5.4 |
| A2-8 minor | Undo over 200 small changes may take seconds | 5.6: at most a second at p95, and what to do if not |
| A2-9 minor | Step A lacks undo's column and the limit; who is let go when is said in two ways; what an uncounted turn still runs; the other note's order | 3, 5.6, 8, 13. The other session's note isn't changed from here |

Not checked by it: anything by running; whether something later tidies up minutes passed over; when slices of a town's people are written; the clean-up of old copies and rows; whether needs keep
their remainders over spans of one to three minutes; that days and opening hours turn on the half hour; the web side; the numbers of 7.5.

## Fifth draft, 2026-12-31

**Claude agent alone (round 3): not satisfied.** The nine findings of round 2 are closed. One major and two minor new ones. Each was checked in the code (`8190b46e4d`) and holds; all are taken.

| | Finding | Sixth draft |
|---|---|---|
| A3-1 major | "From that moment an ordinary turn" doesn't fit the pipeline: count, id and dice are fixed before the world's part. And a list of mechanics misses most of what comes of a walk: some 45 steps run on every turn (deadlines, loans, offers, overheard talk) | 5.5: judged by what came. A walk keeps its own id and dice and is never played again; the counts are raised after the world's part. Only what the law opens before the first step is an ordinary turn from its start. Each step and each line of `move_on` has one of three marks, with a test. A walk doesn't begin a conversation to overhear |
| A3-2 minor | Proposals are taken in at the load, before the walk's length is known; all would be read every time; some fifteen kinds aren't sorted; a town whose job failed is never asked for again | 5.5: the first walk after the tick has gone up; only the kinds a walk takes are read; sorting in step A, whatever can answer a direction waits; the job for a town's people may be asked for by a walk |
| A3-3 minor | `people_on_grid` gives nobody when the list is for another place than the grid's: stepping over the line would empty the ground | 4.2: the people of every place on the ground are worked out for the drawing; what `location_id` means then |

It walked these cases and found them right: undo twice, undo after walks, a wanted hero beside the watch. Not checked by it: anything by running (so the speed of a walk with the world's part, and of undo over many
small changes, is open until step A); the clean-up of old copies; what else reads the tick as a length of time; the web side; the numbers of 7.5.

## Sixth draft, 2026-12-31

**Claude agent alone (round 4): not satisfied.** The three findings of round 3 are closed. One major and two minor new ones. Each was checked in the code (`8190b46e4d`) and holds; all are taken.

| | Finding | Seventh draft |
|---|---|---|
| A4-1 major | Several rules give the hero until their next turn, and a walk of a few seconds would use that up. Somebody told to get out would be reported at their first step to the door; a companion who warned would leave after three steps | 5.5: a quiet walk isn't that next turn; a table for the three known rules; step 1 lists the rest; two tests in step 2 |
| A4-2 minor | Where exactly the counts are raised: `told_and_changed` still brings lines, `pace_tracked` writes the count down, an ended ability starts its wait from it | 5.5: the order for a walk, spelled out; `counted=False` for the ability |
| A4-3 minor | The condition for leaving a step out can be made testable; not by `player=False`; lines also come from `live` and `told_and_changed`; is "You are hungry" a turn? | 5.5: all three; the body's lines are quiet until going without costs health |

It searched every reader of the two counts and found no dice in the world's part named by them. Not checked by it: anything by running; rules that wait by a day or a flag (hence the list in step 1); all 45 steps one by one; the
web side; the numbers of 7.5; the clean-up of old copies.

## Seventh draft, 2026-12-31

**Claude agent alone (round 5, one full look at the whole plan): not satisfied.** The three findings of round 4 are closed. Two major and three minor new ones. Each was checked in the code (`8190b46e4d`) and holds; all are taken.

| | Finding | Eighth draft |
|---|---|---|
| A5-1 major | A real-time stretch was called "a quiet turn like a walk's". By the walk's rule every blow makes it a turn that counts; if none counts, the hero's abilities are never ready again, since their wait goes by the turns played; and undo after a lost fight would give back half a second | 7.4: a table of what each kind of stretch is; a stretch ends at the hero's mark at the latest; where undo stops; a second mark for each step; rules that wait for the next turn count marks. Tests in step 7, through the turn pipeline |
| A5-2 major | A beaten foe that speaks but is nobody's record can't answer: only a person present can be spoken to | 8: a small speaker for as long as its row stands, with only the facts its encounter holds; test in step 5 |
| A5-3 minor | The minutes of grace on foot have nowhere to be kept | 5.5, 12 |
| A5-4 minor | With only 200 command ids kept, a move after an undo could be taken for a repeat and be lost without an error | 5.6: the map's own event number is always part of the id |
| A5-5 minor | By the bench's own figures the bow may fail the gate at the first run | 7.5 says so |

Sections 7.1, 7.3, 9, 10, 11 and the order of steps gave no finding. Not checked by it: anything by running; the web side, the drawing trial and the picture packs; parley, toll and gift, and the new cause `creature`, in detail; which mark
each of the 45 steps gets; the other notes this one leans on.

## Eighth draft, 2026-12-31

**Claude agent alone (round 6, the changed text and what it brings with it): satisfied.** The five findings of round 5 are closed; nothing blocking or major is open. Codex never read this plan. Three minor findings, each checked in the
code; all are taken in the ninth draft, which it did not read again.

| | Finding | Ninth draft |
|---|---|---|
| A6-1 minor | "A turn as today" for a typed line in a fight: today talk is refused in a fight and takes ten minutes, and a builder could count it as a turn played | 7.4: no minutes, no turn played, told once; 8: words and deeds for a beaten foe are no longer refused |
| A6-2 minor | A talk with a foe that has no record would leave its exchange and the focus in the campaign; `build_plan` gives nothing for it | 8: a plan of its own; what was said lives on its row |
| A6-3 minor | Nothing says what a real-time stretch does with waiting proposals | 7.4: none is taken in |

**Never checked in any round, and left to the steps that measure it:** anything by running (step A: the speed of a quiet turn, undo, growth of the history; step 7: the simulations); the web side; the drawing trial and the picture packs; the
marks of the some 45 steps one by one; the new cause `creature` in detail; whether today's encounters keep who sent them in a form a beaten foe can tell; the other notes this one leans on.

## Ninth draft, 2026-12-31

**Second outside review, passed on by the owner: approve with minor amendments.** It asked for a small amendment and not for another round of redesign, so no agent has read the tenth draft. Each point was checked in the code (`5e6dfbf0cb`) by reading; nothing was run.

| | What it said | What the code says | Tenth draft |
|---|---|---|---|
| O2-1 | Undo must also take back what changed on the map: a forced door, a barrel | Right. Undo gives back the document and, of the map, only the hero's square (`rewind.py`, `stood_at`). Kept in the map instance, as the ninth draft had it, both would have outlived the undo. Damage to buildings is in the document already | 4.1, 12: what has changed is a section of the document, laid over the ground when it is read, so there is nothing to compensate for. Tests in steps 1, 5 and 8 |
| O2-2 | Speed does change something: the time to react. And say what Space does when the server is ahead | The ninth draft said "changes no outcome", which holds only for the same orders at the same moments | 7.2, both |
| O2-3 | Tie ticks to fixed ten-minute boundaries | The tick is a plain counter, rounded up per turn; the clock is `absolute_minutes` | 5.4: the formula, with 09:56 as the example |
| O2-4 | That somebody is here isn't where they stand | Right. Today's grid gives a square only where the hero sees, except in drawn rooms; the ninth draft gave everybody's | 4.1: three kinds of people, and mines and ruins stay as today. **Taken in part:** in streets, people out in the open keep their square (Q-1276), for the reasons given there. While checking: sight on a grid is 8 squares, too short for a street (Q-1275) |
| O2-5 | Changes on a ground shared by several places | The ninth draft kept them once for the grid, but gave things no lasting name | 4.2: named by the ground and the thing; a test with a door, a barrel and a building, and a fight over the line |
| O2-6 | People who fled need a way back, also when the hero leaves | Missing | 9: only their day is set aside; the row has a last hour |
| O2-7 | Layouts must survive export and upgrades | Only drawn rooms travel with an export (`campaign_transfer.py`); other grounds are made anew | 4.2, 12, and a test in step 1 |
| O2-8 | Keep apart when a blow is decided, how long it occupies, and its picture; is it 4.2 or 3.6 seconds? | Both: 3.6 from the first to the last of seven, 4.2 for one who goes on striking. The bench also makes a blow wait for somebody still walking, which the plan had never said | 7.2: a table, and both figures |
| O2-9 | Test the real order of events; 8 points is a sign to look, no pass; find the cause before changing numbers | The plan could be read otherwise | 7.5, all three, and the cells are also added up |
| O2-10 | The 80 ms stand apart from the 150 | Meant so, not said | 5.6, step A |
| O2-11 | Invited players: campaigns of their own, with a limit for each and for all | Each plays alone today; the limit is per player | Q-1273, and a limit for the server |
| O2-12 | Everything lasting must survive a failure at four moments, once or not at all | Mostly so: a turn's document, maps and events are saved in one go | 5.6: the four moments; tests in steps A, 2, 5, 7 and 8; work after the save says how it is asked for again |

What it asked to leave alone is unchanged: no second simulation, no image generator, no request for each square, turns by default, incidents only when asked for at first, and step 3 not waiting for people's own time.

## Tenth draft, 2026-12-31

**Third outside review, passed on by the owner: approve with targeted amendments.** It asked for a short list of changes and for none of the large decisions to be reopened, so no agent has read the eleventh draft. Each point was checked by reading the code (`5e6dfbf0cb`) and the bench. The point sums were worked out by a small script with the bench's rule for points; no fight was played and no test suite run.

| | What it said | What the code and the bench say | Eleventh draft |
|---|---|---|---|
| O3-1 | State the points in real time exactly, and work out the hardest case over several marks | The bench has one consistent rule, which the plan only hinted at. By each mark everybody has been given what turns would have given them. **The plan was wrong about the opening:** it reckoned with 7 blows in six seconds; with 14 points and a blow of 2 it is 10, 10, then 7. No points are lost by it. **Two mistakes on the bench, found on the way:** going back to turns gave everybody a full turn whatever they had just spent, and a stun cost somebody who had saved their points two turns instead of one | 7.2 "The points, exactly", the worked table, both mistakes put right, and what the test of step 7 must play out |
| O3-2 | Sight in streets changes fights, so step 4 can't ask that all of them stay the same | Right about step 4. The change is smaller than it looks: a shot has no limit of 8 squares today (`TacticalGround.sees`); the 8 only decides whom the hero is shown and offered. A foe could already shoot from outside it | Step 4: unchanged on grounds that were there before; streets have a set of their own from step 1. 4.1, Q-1275 |
| O3-3a | The hash of a ground says what it is, not whether a command is new | Agreed; the plan didn't say it. The campaign's revision rises with undo too | 4.1 |
| O3-3b | One record of a building's damage; names that don't move | The plan contradicted itself: 4.1 left damage in `place_works`, 4.2 kept it with the ground | 4.1, 4.2, 12: `place_works` alone. Names go by the spot, not by a count of what was placed; tested in step 1 |
| O3-4 | The hero leaves in the middle of a fight with what came | Missing. A boss that is left keeps its wounds today (`ways_out.left_behind`) | 9, 12, and two games played through in step 8 |
| O3-5 | Taking over a command whose server died, safely | **The plan was wrong:** it said the same id is simply played again. A claim whose playing has begun is never taken over today, so the id would be stuck. The save does ask for the claim's token already, with the row locked, so a second one with a new token is safe | 5.6: only for walks and stretches, with a new token; everything else as today, but the page is told. Three tests in step A |
| O3-6a | Movement in real time: what happens on the way | The bench does it for blows on leaving somebody's reach, burning squares and blows that wait; for blasts nothing was said | 7.2 "Who is hit on the way" |
| O3-6b | A mixed test for the hours: walk, door, talk, walk, from 09:56 | Only walks count by the ten-minute boundaries; other turns round up, as today | 5.4: said openly, with the mixed test; step A |
| O3-7 | Q-1275 and Q-1276: accept both; call the second a known position | "Known place, not sight" is what was meant | 4.1, 14. The owner hasn't confirmed them in their own words |
