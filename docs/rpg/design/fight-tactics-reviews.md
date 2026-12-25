# Reviews of Fight tactics

What each review of [plan](fight-tactics.md) found and what was done about it. The plan alone says what is to be built. Section
numbers are the plan's, as the draft that was read had them.

## First draft, 2026-12-22

**Codex review, round 1 (2026-12-22, at max effort).** Verdict: not satisfied, with two blocking points and six major ones. It read the code and ran nothing. It agreed
with the recommendations on Q-929 to Q-938.

| Review point | Second draft |
|---|---|
| R1-1, blocking. The road's guards stay an exception in `engaged`, `engaged_with` and `target_of`, so a foe on the map could strike a guard across the room | Taken: section 3 names the three places. Each keeps its exception for text fights only, and guards are chosen among like the party. Scenario 1 |
| R1-2, major. "Beside" and "within reach of a hand" are one word in the plan and one list in the code | Taken: two relations in section 3, what the one writer writes for each, and a table of which rule asks which. "Leaves" in section 5 means leaving the reach of a hand |
| R1-3, major. A person's tags hold only a rank, so they can't say that one's calling guards | Taken: `person_foe` asks the person's own role by the test companions already have, and writes the habit on the row (section 6) |
| R1-4, major. Stooping has no order for equal squares and no rule for standing up | Taken: section 9 says where on the way it stoops, how it enters stooping, and where its body lies when it stands up. Scenario 9 |
| R1-5, major. No health for a barrier and no end for a hazard | Taken: a table of the author's fields with ranges and defaults, and time counted in rounds of the fight (section 12). Scenario 16 |
| R1-6, major. Nothing about pushing and summoning in a text fight, nor about the ground when a fight leaves the map | Taken: a table of the four cases without squares, and `ground` is emptied when the squares go. Scenarios 14 and 15 |
| R1-7, blocking. A new version without an upgrade | Taken: `session/upgrades/fight_squares.py`, and what it writes (section 13) |
| R1-8, major. Foes in an open fight get no habit, place or size | Taken: the upgrade gives them, with their own square as the place of one that holds. Companions' squares come with the next command. Scenario 13 |

Found while checking, beyond the review:

- Soldiers who hold a place would have stood there for good against a hero who keeps five squares off and doesn't shoot: they gave up only when nobody was within six. They now give up after two of their turns running without a blow.
- `strikes_early` and `hero_reacts` have the hero written into them. Section 5 says they take both sides as arguments.
- The turn that opens a fight has no squares yet, so a power that leaves a barrier or a hazard can't be the one that opens it. Section 12 says so.
- A foe's summoned servant would have kept a won fight open. It goes before the fight's end is looked at. Scenario 17.

It didn't check the authoring schemas, World Forge's routes, the generated contracts or the web screens.

## Second draft, 2026-12-22

**Codex review, round 2 (2026-12-22, at high effort).** Verdict: not satisfied, with one blocking point and two major ones. It found all eight points of round 1 answered. It read the code and ran nothing.

| Review point | Third draft |
|---|---|
| R2-1, blocking. `local_map` reads `in_reach` from a foe's row; with the key gone a hero who opens the fight on somebody beside them would be walked to another square | Taken: that place asks `distance.in_reach` like every other reader, and a test looks for the key (section 3). It is the only one: the rest of `rules/combat` and the cards ask the function already. Scenario 18 |
| R2-2, major. Leaving the map doesn't clear the new relations | Taken, for all that has a meaning on the map only: one list of keys, used when the fight leaves the map and when somebody falls or flees (section 3). Scenario 19 |
| R2-3, major. A summoned ally is in no step of the order in which squares are given | Taken: the first step is everyone who fights for the hero, and a summoned creature of either side is placed by its maker (sections 3 and 12). Scenario 20 |

Found while checking, beyond the review:

- `distance.waiting` asks for foes only. It has to ask for companions and guards too, or one without a square could be struck (section 3).
- The review left open whether holders and shooters always come to blows. A miss counts as a blow for one that holds; one that keeps away goes straight for its target after two turns without sight; and the simulation has a check that every fight ends (sections 6 and 14). Scenario 21.

It didn't check the authoring schemas, World Forge's routes, the generated contracts or the web screens.

## Third draft, 2026-12-22

**Codex review, round 3 (2026-12-22, at high effort).** Verdict: not satisfied, with no blocking point and five major ones. It found the three points of round 2 answered. It read the code and ran nothing.

| Review point | Fourth draft |
|---|---|
| R3-1, major. The way of the new fields from the author to the fight isn't named, so one can be lost on it | Taken: a table in section 13 for each field, what World Forge and the game master may choose, the codes of what is refused, and a test that takes every field there and back. Scenario 24 |
| R3-2, major. Which answer carries the grid's new facts isn't said | Taken: section 15. The map's observe answer owns all that has a square; the turn's state gets none. What the hero may not know is cut from it |
| R3-3, major. A named square that is held by somebody, blocked or out of reach has no rule | Taken: section 8 says which squares can be held, where the order is kept, and what happens when the way closes later. Scenario 22 |
| R3-4, major. `keep_away` is written for foes against the party, and companions are told to use it | Taken: its lines speak of "the others" and hold for both sides. Scenario 23 |
| R3-5, major. A search of ways after every walk isn't in the cost | Taken: it isn't needed. `cut_off` asks for areas of open ground, parted once a command; section 13 counts every search and has a way out if the budget is passed |

Found while checking, beyond the review:

- `tactics` is copied from a creature's definition into the fight, but no schema takes it from an author and publication never writes it. Section 13 closes the gap.
- An order to `stay` writes `waiting_at` outside a fight, which would leave a companion behind when the fight ended. The order to hold is a stance of its own that never does.
- Two cases the review found without an answer have one: a target that falls before the walk is made or ended (section 4), and a big body half inside an area (section 11). Scenario 25.

It didn't check World Forge's generation or the game master's creature call on their way into `person_foe` and `_start`, nor what builds the observe answer.

## Fourth draft, 2026-12-22

**Codex review, round 4 (2026-12-22, at high effort).** Verdict: not satisfied, with no blocking point and two major ones. All five points of round 3 are closed. It read the code and ran nothing.

| Review point | Fifth draft |
|---|---|
| R4-1, major. An order to strike for one turn doesn't say how it sets aside the square a companion was told to hold | Taken: section 8. On that turn `stances` gives her no `post`; `hold_at` stays, so she goes back the turn after. Scenario 26 |
| R4-2, major. The way out when the cost is over budget can change whom a foe goes for, though the plan said it changes only the way | Taken: section 13 writes it as a change of rule, with how a foe chooses beyond the bound |

Found while checking, beyond the review:

- A power for one turn doesn't lift the post: the plan now says so.

It didn't check the whole of `_threat_fields`, `design_context` and `designed_type`, the observe answer's response contract, or what clears `hold_at` when a fight ends.

## Fifth draft, 2026-12-22

**Codex review, round 5 (2026-12-22, at high effort).** Verdict: not satisfied, with no blocking point and one major. Both points of round 4 are closed. It read the code and ran nothing.

| Review point | Sixth draft |
|---|---|
| R5-1, major. The way out when the cost is over budget says what foes do, and nothing of companions | Taken: a table in section 13 for every mover. An order's goal never changes; only those who choose among foes choose otherwise. What lies beyond the bound is read from one field for each goal, shared by all who go there. Scenario 27 |

Found while checking, beyond the review:

- The way "without people" that the fallback leaned on was itself a search with no bound. The field, kept for the command, takes its place.
- The plan now names what takes `hold_at` back at the end of a fight: the loop in `fight._told` that takes `strike_at` back today.

It didn't check the whole of `_threat_fields`, `design_context` and `designed_type`, nor the web's generated contract beyond the observe answer.

## Sixth draft, 2026-12-22

**Codex review, round 6 (2026-12-22, at high effort).** Verdict: not satisfied, with no blocking point and one major. R5-1 is closed. It read the code and ran nothing.

| Review point | Seventh draft |
|---|---|
| R6-1, major. The table of movers for a fight over budget leaves out a companion told to use a power for one turn | Taken (8, 13): such an order has no goal of its own to walk to. As in the code today, the power is used at the start of the turn from where they stand (`companion_powers.act`), an order that can't be carried out from there is refused when it is given (`on_whom`), and any walk after it goes by their role or order. Section 8's table of orders has a row for it, and the table of movers says so. Scenario 27 |
| R6-2, minor. `CombatEnded` would leave `ground` behind | Taken (11): the pipeline never applies that change, since only `foundation/state/extract.py` makes one, to read an outcome. Its branch empties `ground` all the same, and nothing reads `ground` but in an active fight |

Found while checking, beyond the review:

- Section 8 said that one holding a square uses a power "from where it can be used without leaving the square", which reads as if a power could ask for a walk. It never does.

## Seventh draft, 2026-12-22

**Claude agent review, round 1 (2026-12-22).** Verdict: not satisfied, with no blocking point, seven major and thirteen minor. It read the code and ran nothing. The owner had said to go on with the Claude review without waiting for Codex.

| Review point | Eighth draft |
|---|---|
| A1-1, major. Those who hold a place are engaged by the text turn before the map exists, so they enter beside the party and never get their place | Taken (3 rule 1, 6): they and their leader enter first, on their place, and the text turn's engagement ends with no free blow. The one the hero struck at by hand stands beside the hero and has that square for its place. Scenario 6 |
| A1-2, major. With squares given up at once, a fight can drop off the map in the middle of a turn | Taken (3, 13): `combat_state.on_grid`, written by `enter` and taken only by `leave_the_grid`. Scenario 28 |
| A1-3, major. The road's guards and summoned creatures have no turn of their own in the code | Taken (3, 12, 17): a table of what each does. They choose as a foe does with the sides reversed. Scenario 29 |
| A1-4, major. A front leaves the foe before them to help elsewhere | Taken (8): the first of today's three they can strike without leaving a foe's reach. A protector leaves one foe, not two. Scenario 33 |
| A1-5, major. The hero can defend somebody far away, pay for it and do nothing | Taken (7): the walk is part of it, and it is refused before payment when it can't be made. Scenario 31 |
| A1-6, major. After falling back, companions walk to the front again in the same round | Taken (8): falling back is their coming turn (`walked_back`). Scenario 31 |
| A1-7, major. The `support` role is given to nobody, and a mending power has no walk | Taken (8, 13): the role is dropped from the plan, and a mending power may be walked for. Scenario 30 |
| A1-8, minor. When the target is chosen, and whether it changes after the walk | Taken (4): one target for the turn, chosen first, as in the code today |
| A1-9, minor. The new meaning of `cut_off` changes how a hero gets out of a fight with no escape | Taken (3): breaking away asks `walled_off`, over the ground as drawn. Put to the owner as Q-958. Scenario 32 |
| A1-10, minor. The flanking examples don't hold by the plan's own rule | Taken (1, 7): the four pairs are explained and the examples corrected. Scenario 3 |
| A1-11, minor. The measuring scripts are asked for habits that don't exist yet | Taken (14, 17): rooms and companions first, habits with the step that builds them |
| A1-12, minor. Companions may take every square beside the hero before the foes engaged with them enter | Taken (3 rules 2 and 3) |
| A1-13, minor. Is one with only a bow in reach? | Taken (3): reach is a matter of squares alone; what they can do with it is asked where it is today |
| A1-14, minor. Those who wait stand idle through rounds played in one command | Taken (3): they are tried as their own turn comes too |
| A1-15, minor. A walk may run out on a friend's square | Taken (4): it stops at the last free one |
| A1-16, minor. What "once it has shown it" means, and where it is kept | Taken (13, 15): `shown` on the row, `habit` in the bestiary. How long it is kept is Q-960 |
| A1-17, minor. The cost of sight and cover isn't counted | Taken (13): rows in the table, and at most the 40 best squares looked at |
| A1-18, minor. "Alone" and "who comes for the hero" can't be told later from an author's `hold` | Taken (6, 13): settled once, as the row is fitted out. Whether such guards press is Q-959 |
| A1-19, minor. A pack ignores free blows, and a flight draws only the hero's | Taken (5, 6): one free blow at the most for a pack; everybody near strikes at one that flees. Measured in 14 |
| A1-20, minor. Ties in placing companions aren't settled | Taken (3 rule 2) |

Found while checking, beyond the review:

- The people of a drawn room have squares before the fight begins, so one of them who holds has that square as `post`.
- The guards of the road are in the first build step now, since that step gives them squares.

It didn't check World Forge's generation, the editor's fields, the release checks or bundle import beyond where the plan names them, `map_observer_service._shown`, `_grid_standing`, the web's contracts, the boss phase in `meetings.py`, powers.md beyond its section 7, or the geometry of sections 9 to 11.

## Eighth draft, 2026-12-22

**Claude agent review, round 2 (2026-12-22).** Verdict: not satisfied, with no blocking point, three major and fourteen minor. Of round 1's twenty points nineteen are closed; a remnant of A1-11 was left in the build order. It read the code and ran nothing. Every point was checked in the code and holds.

| Review point | Ninth draft |
|---|---|
| A1-11, minor, remnant. Step 1 of the build order still asked the simulation for squares and habits | Taken (17): rooms and companions first, as section 14 says |
| A2-1, major. A companion who holds a square or guards somebody would walk off to mend, or could never be sent to | Taken (8): a post comes before a walk of her own to mend; an order to mend lifts it for as long as it takes. Put to the owner as Q-962. Scenarios 26, 30 |
| A2-2, major. Nothing says when a foe or a companion uses a barrier, a hazard or a summoning, and the code that chooses drops them all | Taken (12, 13): a table of who uses each, when and where; where a barrier stands; the places in the code that must let such a power through. That nobody puts up a barrier unasked is Q-961. Scenario 34 |
| A2-3, major. `creature_keeps_away_without_a_shot` can't be asked by the schema, which knows only the row's id, and a refused row is left out silently | Taken (6, 13): asked in `creature_findings`, where lore and play are joined. World Forge and the game master drop the word instead. An archetype `ranged` without a shot presses. Scenario 24 |
| A2-4, minor. A caravan's guards would hold a place by their calling | Taken (3, 6): on the hero's side a calling never gives `hold`, and their leader is the hero. Scenario 29 |
| A2-5, minor. The fight's `law` and `hunters` are written after its fighters are made | Taken (13): `comes_for` is passed into `_start` |
| A2-6, minor. The reducer would drop `habit` from a bestiary note | Taken (13): named in `_noted`. Scenario 36 |
| A2-7, minor. The hero's own mending has no range | Taken (8): range and sight on the map, refused before payment. Scenario 30 |
| A2-8, minor. An order to mend that takes two turns is taken back after one | Taken (8): it stays while she is on her way, and is paid for when used |
| A2-9, minor. Orders are given without the ground | Taken (13): `resolution.py` passes it in |
| A2-10, minor. The people of a drawn room get squares outside `enter` | Taken (3): `on_grid` is written with the first foe's `cell`, wherever that is |
| A2-11, minor. A fight that left the map would be walked back onto it, today too | Taken (3): `begins` asks `off_grid`. Scenario 19 |
| A2-12, minor. `fell_back`, `struck_when_it_comes` and `_suffered` still go by names, the hero or the side | Taken (11). Scenario 35 |
| A2-13, minor. `size` is a number, and Forge's lists hold words | Taken (13): `ordinary`, `large`, `huge` |
| A2-14, minor. A pond gives cover, and one of a single square never has half | Taken (10): water and a drop give none, told apart by `ground_code`, which draws them. That only big bodies have half cover stays, and is said. Scenario 8 |
| A2-15, minor. A big body is drawn only when its upper left square is seen, and guards have no names | Taken (15) |
| A2-16, minor. In a text fight a summoned creature draws every second foe | Taken (3, 14): meant, said and measured. Scenario 15 |
| A2-17, minor. A front with none of the three in reach; "anyone of the hero's side" in rule 1; empty fields of a phase | Taken (6, 8). Scenario 24 |

Found while checking, beyond the review:

- A power that strikes and leaves a hazard wasn't said to work without squares. It strikes, and leaves nothing.
- A creature's hazard over nine squares is prepared in the open like any area; one of a single square is quick.

It didn't check the rest of `play_section_checks.py`, `tree.py`, the web's `rpgPlaySectionFields.ts`, `rpgTacticalGridModel.ts` and `rpgCombatState.ts`, the bodies of `actor_footprint_cells` and `visible_cells`, the figures of section 13's cost and section 14's bands, how often World Forge's saved threats pick `ranged`, or the sister plans beyond a search of powers.md.

## Ninth draft, 2026-12-22

**Claude agent review, round 3 (2026-12-22).** Verdict: not satisfied, with no blocking point, two major and five minor. Every point of round 2 is closed. It read the code and ran nothing. Every point was checked in the code and holds.

| Review point | Tenth draft |
|---|---|
| A3-1, major. A barrier of a fixed 1 to 3 squares, "only on free squares", can't close a doorway or a corridor one square wide, which is what the plan's own scenarios do with it. Nothing said what an ordered one does with a foe already beside the one to be shielded | Taken (12): its number is the most it covers. It grows from its middle to either side and stops at what can't be walked on or is taken; only the middle has to be free and in sight. Ordered with no free square between, it is refused with that reason. Scenario 37 |
| A3-2, major. The order to mend that is kept has no end when the fight ends or she can no longer use the power, and the reducer doesn't drop it when another order comes | Taken (8, 13): a list of its endings; `encounter` and `round` in `power_order`; the one she sets out for is written into it. **One part done otherwise:** `orders.order` takes the kept order back, and the reducer isn't changed, since it can't tell a kept order from one given in the same turn, and those two stand side by side today. Scenario 30 |
| A3-3, minor. After a fight leaves the map, `stances` would copy the held square to `post` again | Taken (3, 8): it does so only while the fight is `on_grid` |
| A3-4, minor. The places that carry out a power know only somebody to strike or to mend, and the hazard has no row among those a companion chooses by | Taken (13): a table of the six places, and the hazard as the last row |
| A3-5, minor. Only a foe's way counted a hazard's squares as dearer | Taken (12): everyone's but the hero's, and a companion doesn't end a walk in one unless an order asks for it |
| A3-6, minor. `creature_findings` passes over rows without attacks or powers | Taken (13): `named` takes in every row with `moves`, its own or a phase's |
| A3-7, minor. A drawn room isn't drawn from its grid; it is the other way about | Taken (10): the sentence says both |

Found while checking, beyond the review:

- The party falling back together ends a kept order to mend, as it ends a held square.
- A fight that leaves the map while she is on her way: the power reaches everybody in text, so the order is one for a single turn again.
- What a barrier or a hazard needs of its squares was said twice in section 12, in two ways. A hazard lies on whatever can be walked on, whoever stands there.

It didn't time the 5 ms of section 13 or play out a balance. It didn't read the web's `rpgPlaySectionFields.ts`, `rpgTacticalGridModel.ts` and `rpgCombatState.ts`, look again at World Forge's prompts, `designed_type` and `lore_choices`, ask whether giving a companion a thing should have a range, or measure how wide the passages of the published worlds' own grids are.

## Tenth draft, 2026-12-22

**Claude agent review, round 4 (2026-12-22).** Verdict: satisfied, with nothing blocking or major open. All seven points of round 3 are closed, the part of A3-2 that was done otherwise among them. Five new points are minor. It read the code and ran nothing.

| Review point | Eleventh draft |
|---|---|
| A4-1, minor. A barrier placed by default takes its direction from the straight distance, and can lie along a way that turns. Nothing was said for equal distances, or for a foe named as the target | Taken otherwise than suggested (12): both directions are tried, and the one that leaves the foe the longer way wins, else across. The reviewer's own way, by the step onto the middle square, needs a further rule for each diagonal step. A named foe means between the hero and that foe. Scenario 37 |
| A4-2, minor. `CompanionOrdered` has to carry `encounter` and `round`, or the kept order looks new on the next turn | Taken (8, 13): the change carries both, the reducer writes them as given, and `_told` passes the round on. Scenario 30 |
| A4-3, minor. Nobody steps out of a hazard they already stand in | Taken (12): companions, guards and foes do, if they leave nobody's reach; a held square or an order keeps them. Scenarios 16 and 38 |
| A4-4, minor. A power that does something and leaves a barrier has no row | Taken (12, 13): it is refused, with a code of its own |
| A4-5, minor. Whether a hazard of the hero's asks first when one of the party stands there | Taken (11): it does. Scenario 38 |

It advises to take all five recommendations for Q-958 to Q-962.

It didn't time the 5 ms of section 13, play out the balance of section 14, read the web's `rpgPlaySectionFields.ts`, `rpgTacticalGridModel.ts` and `rpgCombatState.ts`, look again at World Forge's prompts, `designed_type` and `lore_choices`, or measure how wide the passages of the published worlds' own grids are.

The answers to these five minor points were not sent back to it.

## Eleventh draft, 2026-12-22

**Claude agent review, round 5 (2026-12-22).** A new reader, asked by the owner to read the plan against the web side, World Forge and the import and export of world bundles, which the four rounds before had left out. Verdict: not satisfied, with no blocking point, eight major and nine minor. It read the code and ran nothing. Every point was checked in the code and holds.

| Review point | Twelfth draft |
|---|---|
| W1, major. The grid can neither aim an area or a barrier nor show whom mending reaches | Taken (8, 11, 12, 15): "Aiming on the grid". The observe request gains `aiming`, the answer the squares for that one power. `asks_first` gains `catching`. Scenario 45 |
| W2, major. `square` is never read from words, and `_slots` would let a model's through | Taken (8, 12, 15): `place` for words, `turned` for a barrier, and `_slots` drops what is a card's own. Scenarios 44, 45 |
| W3, major. A creature with only a new field isn't saved by the editor | Taken (13): one list instead of two. It mends `phases`, `no_escape` and `archetype` too. Scenario 39 |
| W4, major. World Forge's words are lost for every creature once an author publishes play for one | Taken (13): they are carried under names of their own, and fill only what the author left empty, so the schemas' defaults are empty. The two words lost today are mended with them. Scenario 40 |
| W5, major. The turn's state and the lore pages give the habit away | Taken (15): both by a named list. Scenario 41 |
| W6, major. No detector for the bundle's version | Taken (13): a table of where each field is asked for, and the rule the sister plans have. Scenario 42 |
| W7, major. The release gate for play sections never sees the growth tree | Taken (13): `tree_findings` and `tree_notes`; the drafting model is shown the creatures; what happens in play when the creature is gone. Scenario 43 |
| W8, major. The build order has no web side | Taken (17): a table by step |
| W9, minor. How a companion is chosen and let go of | Taken (15) |
| W10, minor. A drawn room calls every participant a foe | Taken (15): parted by side |
| W11, minor. The bestiary's panel lists its fields one by one | Taken (15) |
| W12, minor. The browser works out who is beside the hero | Taken (15): `tactical.beside`, from `reaches`. Scenario 46 |
| W13, minor. `told` has a `leaves` already, and a power that only leaves something fails three checks | Taken (13): `puts_down`, and "An ability that only leaves something" |
| W14, minor. Codes without words | Taken (13) |
| W15, minor. What an import does with a fault | Taken (13) |
| W16, minor. Only an ogre's first square can be clicked | Taken (15). Scenario 46 |
| W17, minor. The game master's prompt version, and projects approved earlier | Taken (13) |

Found while checking, beyond the review:

- `bestiary_mechanics` takes the behaviour from the play only when the lore row has one, so moving the lore word would have broken it. It asks the choice as well.

It didn't read `RpgHeldAbilities.tsx`, `RpgEntityPlayFields.tsx`, the turn's stream, the dice or the web's client for the bundle routes, ask whether the kinds of site have rooms a creature of size 3 fits in, or look at a live screen.

## Twelfth draft, 2026-12-22

**Claude agent review, round 6 (2026-12-22).** The same reader as in round 5. Verdict: not satisfied, with no blocking point, two major and seven minor. All seventeen points of round 5 are closed. It read the code and ran nothing. W18 to W20, W23, W24 and W26 were checked in the code, the others against the plan's own text; all hold.

| Review point | Thirteenth draft |
|---|---|
| W18, major. An ability with only `pushes` strikes nobody by today's code: it is paid for and does nothing | Taken (12, 13): "One that pushes". A power must have a `carried_by`; any other ability with `pushes` is a blow. Scenario 48 |
| W19, major. With no fight on, an ability that only leaves or summons is paid for and does nothing | Taken (12): `gives_nothing` refuses it before payment, and naming a foe opens no fight. Scenario 47 |
| W20, minor. World Forge's `kind` and `group` are lost like the other two words, and `_untouched` reads `kind` from the lore row | Taken (13): four words are carried, and both readers of the lore row are named. Scenario 40 |
| W21, minor. A companion out of sight has no row to be chosen by | Taken (15): the row stays, without `cell` |
| W22, minor. Asking for the carried words would raise the number of every forged world | Taken otherwise (13): the carried words are asked for nowhere, on a lore row or a stored one, since an older Omnix loses only what it loses today |
| W23, minor. `preparing` and `locked` give squares away, and "Canon Details" prints World Forge's words | Taken (15). Scenario 41 |
| W24, minor. A tree's faults are sentences, not codes | Taken (13): two tables, and which function finds which |
| W25, minor. The card of a power that only leaves something; mending abilities that are no powers; `grid_turn_summary` lacks the hero's abilities | Taken (13, 15) |
| W26, minor. `effect_errors` doesn't ask for `effect_ops`; the tree's prompt changes twice | Taken (13): version 8 with step 8, version 9 with step 9 |

Found while checking, beyond the review:

- `foe_powers.lands` would never choose a creature's power that only pushes. It says yes for one now (13).
- In which order an area pushes those it hits wasn't said (13).

It didn't look again at the game master's prompts and `designed_type`, or read the turn's stream, the dice and the web's client for the bundle routes, ask whether the kinds of site have rooms a creature of size 3 fits in, time anything, or look at a live screen. Whether a page of a real forged creature ever has fewer than two sections is open.

## Thirteenth draft, 2026-12-22

**Claude agent review, round 7 (2026-12-22).** The same reader. Verdict: not satisfied, for one major point; W19 to W26 are closed, and three minor points are new. It read the code and ran nothing. All four were checked in the code and hold.

| Review point | Fourteenth draft |
|---|---|
| W27, major. Two rules disagreed on whether a shove harms, and the fight doesn't read `contract.strikes`: `ability_use.in_fight` works it out for itself | Taken (12, 13, scenario 48): `in_fight` asks `contract.strikes`. A shove is a whole blow, harm included; without squares it is a plain blow and can open a fight. The row for what only pushes is a creature's alone. By hand unless its author wrote a range |
| W28, minor. "Canon Details" prints `archetype` and `fights_by`, from which the habit follows | Taken (15): both are left out, and the four carried words are named |
| W29, minor. No calling could learn a power that only leaves something | Taken (12, scenario 47): `does` gains `shields` (guard, scholar) and `leaves` (scholar) |
| W30, minor. "Marked so on its card", but such an ability has no card in a fight | Taken (12, 13, scenario 47): `refused` on the hero's list of abilities; the fight's cards go on leaving it out |

Found while checking, beyond the review:

- `_ability_errors` returns at once for what is no power, so the refusal of `leaves` there and the range of `pushes` have to be asked in that branch (13).

It didn't read sections 0 to 7, 10, 14 and 20 for changes, the game master's prompts and `designed_type`, how the three worlds are made, the turn's stream, the dice or the web's client for the bundle routes; ask whether the kinds of site have rooms a creature of size 3 fits in; time anything, or look at a live screen. Whether a page of a real forged creature ever has fewer than two sections is open.

## Fourteenth draft, 2026-12-22

**Claude agent review, round 8 (2026-12-22).** The same reader. Verdict: **satisfied**; W27 to W30 are closed and nothing blocking or major is open. Two minor points are new. It read the code and ran nothing. Both were checked in the code and hold.

| Review point | Fifteenth draft |
|---|---|
| W31, minor. `normalized_tree` drops `range` from what is no power, so a drafted shot that pushes would become a shove by hand | Taken (13, scenario 48): `tree.py` keeps it when the ability has `pushes`; it must be `melee` or `ranged`; the drafting model is told |
| W32, minor. A stray `shape` on a power that only leaves something makes it an attack that is paid for and opens a fight | Taken (13, scenario 48): `shape` and `rolls_with` are refused there. `carried_by` isn't: with it the power says that it strikes, and is one that strikes and leaves |
| Remark. `refused` would stand on powers the hero hasn't got | Taken (12) |

It didn't read sections 0 to 7, 10, 14 and 20 for changes, the game master's prompts and `designed_type`, how the three worlds are made, the turn's stream, the dice or the web's client for the bundle routes; follow a bundle's tree through a whole import; ask whether the kinds of site have rooms a creature of size 3 fits in; time anything, or look at a live screen. Whether a page of a real forged creature ever has fewer than two sections is open. The fifteenth draft's two small rules were not read again.

## The build, 2026-12-24

The nine steps as built, `b16d07b8a3..4f335d0ec2`. Three Claude agents read it, each a part of it, and ran the focused tests and their own scripts.

### Round 1

**Powers on the ground and the hero's own acts.** Verdict: **satisfied**, with three minor points. It played about 2,500 random fights with invariants asked after every command, and compared some 1,900 cards and 6,800 squares with what the turn then did.

| Review point | What was done |
|---|---|
| B1, minor. A power that strikes one foe and leaves a hazard put it on whatever square was sent, unasked for range or sight | Only a burst is put on a square; what another leaves lies under whoever it strikes |
| B2, minor. Talking the watch down to a warning dismissed whoever the hero had called, though the fight goes on | The fight is ended where it is known to end, after the warning |
| B3, minor. `ground` still held its rows in a fight that was over | Emptied with the end of the fight, beside the called creatures |

**Movement, turns, habits, companions and the upgrade.** Verdict: **satisfied**, with two minor points. It played about 5,000 random fights on drawn ground with invariants asked after every turn, and 400 in text against the game before the plan: those came out the same, line for line.

| Review point | What was done |
|---|---|
| A1, minor. A companion who holds only a bow gave a free blow by hand, and so did a guard with nothing but shots | Asked of everybody on the hero's side, as section 5 says. Flanking stays as section 7 has it: whose hand reaches and who can act |
| A2, minor. Ties between companions went by their ids, not by the party's order | On the map they go by the order of the fight (section 21) |

**What the player sees, contracts, worlds and tools.** Verdict: not satisfied, for one major point.

| Review point | What was done |
|---|---|
| C1, major. A foe chosen on the grid was dropped on its way into the turn, because only people and things of the scene were known there: the power went at another of the kind, "Go round" kept no foe, and "Use it anyway" lost its target | The fighters of the fight are known there too. "Go round" now keeps the foe it names (section 8). `test_grid_cards.py` sends the grid's cards through the turn with two of a kind |
| C2, minor. The turn's state told the browser a foe's phases, powers and attacks | Taken off with the habit |
| C3, minor. The hash in Vesper-9's README was the old one | Written anew |
| C4, minor. "Use it anyway" could open the aiming a second time | A card that says whom it catches was aimed already |
| C5, minor. The card of an ability that pushes and is no power didn't say so | It does |
| C6, minor. With the keyboard nothing was shown before Enter, and the pointer changed the words of the chosen square | The cursor shows it, and the chosen square comes first |

### Round 2

Of `2729c280f9`. The fixes of round 1 hold, in the words of all three.

**Powers on the ground and the hero's own acts.** Verdict: **satisfied**. It compared some 1,500 cards, 840 aims and 4,200 choices of foes' powers, and played 194 upgraded fights.

| Review point | What was done |
|---|---|
| B4, minor. After the fight the turn's state still told the powers of a creature a foe had called | Taken off as for any foe |

**Movement, turns, habits, companions and the upgrade.** Verdict: not satisfied, for one major point. 400 text fights came out as before the plan again, and 500 fights with named flank orders showed no other fault.

| Review point | What was done |
|---|---|
| A3, major. A companion told to go round a named foe that no way leads to stood idle, and nothing said why | She fights whoever else there is, whatever her role, until a way opens, and the turn says once that she finds none (section 21) |
| A4, minor. On the way round the named foe she took a blow in passing that another way of the same length spares her | The way that leaves nobody's reach is tried first |

**What the player sees, contracts, worlds and tools.** Verdict: not satisfied, for one major point.

| Review point | What was done |
|---|---|
| C7, major. With "Click to roll" on, "Use it anyway" asked the same again after each click: the offered roll forgot what the player had confirmed. "Go anyway" and a few older questions had the same fault before this plan | What the chosen card confirmed goes on to the roll that is offered |
| C8, minor. The same standstill as A3 | See A3 |
| C9, minor. A power aimed next showed the words of the square pointed at for the one before | Each aim starts with no square |

### Round 3

Of `52f1049bfe`, by the two who weren't satisfied. Both found the same new fault, made by the fix of A3; what else round 2 asked for holds. Verdicts: not satisfied, for that one major point.

| Review point | What was done |
|---|---|
| A5 and R3-1, major. With another foe beside her, a companion sent round a named foe stayed and fought the one beside her, on open floor too: "no way" was asked only of ways that cost no blow | Asked of every way there is (`cut_off`). She takes the blow and goes, as section 21 says |
| R3-2, older than this plan. An offered check lost what it was about, so a claim was rolled as a plain lie, against another number | The offered check keeps it |
| R3-3, older than this plan. A typed "sneak into" was asked about again after the roll | The offered card keeps the way in |
| Older than this plan. A card made by hand with a list where a word belongs raises an error, and isn't refused | Left: no client of ours sends one |

### Round 4

Of `f8ed936550`. Verdict of both: **satisfied**, with nothing open. One played 370 random fights full of orders that name a foe, 2,460 turns of companions under them: nobody walked to and fro, and nobody stood idle with a foe in reach. The other played 400 small drawn maps and sent the claims and ways in as typed lines and as cards: the roll made was the roll offered. The third had been satisfied in both rounds it read.
