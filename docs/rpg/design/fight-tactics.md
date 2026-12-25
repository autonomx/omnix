# Fight tactics: where you stand matters, and foes know it

Status: built 2026-12-23 and 24 on branch `rpg-fight-tactics`, all nine steps, document version 73 there and 77 on `main`, where it came the same day with perks and styles, from the fifteenth draft of 2026-12-22. Three Claude agents reviewed the build and were satisfied in the fourth round. What the build settled, its measurements and what waits for the owner are in section 21. Sections 0 to 20 are the plan as it was written, but for the numbers and rules that the measuring changed.
Reviews: [fight-tactics-reviews.md](fight-tactics-reviews.md); the Claude agent was satisfied with the tenth draft. It then read the eleventh against the web side, World Forge and the import and export of world bundles, which nobody had done before, and was satisfied with the fourteenth; the fifteenth takes its last two minor points. The owner's questions Q-929 to Q-938 and Q-958 to Q-962 (section 19) were decided on 2026-12-22, all as recommended.

The owner asked for foes that surround or keep their distance, and companions with their own squares, and noted that the summons,
barriers and hazards of the powers plan wait on some of this. Four notes pass work on to this one:

| Note | What it leaves |
|---|---|
| [edge-reactions-and-sustain.md](edge-reactions-and-sustain.md), "What comes after", items 2 and 3 | packs that surround, soldiers who hold a doorway, snipers who keep their distance and their cover, bosses who change how they fight; a size and a reach for creatures; squares for companions, so that guarding and flanking come from where people stand |
| the same, item 4 | pushing, and what can be put down on the field |
| [action-points.md](action-points.md), section 6 | foes that choose more cleverly than walking up and striking; creatures with both blows and shots; a pace of their own; cover from foes' shots |
| [powers.md](powers.md), sections 4 and 7, and what comes after | whether companions are caught in areas, decided again once they have squares; summoned creatures, barriers and hazards |

**The heart of it:** everybody in a fight on the map has a square, and where they stand decides whom they can strike, guard, get behind and
get away from. Each kind of foe uses that in its own way, and the player can see which way it is.

## 0. Why: what the engine has today

| | What the code does | Where |
|---|---|---|
| Who has a square | The hero, and each foe. Companions have none, and neither do those who fight beside the hero for a turn of the road (`ALLY`) | `distance.read_squares`, `TacticalField.enter` |
| Companions on the map | Drawn at a spot picked from their id, as if they were people of the place. The spot blocks a square and has nothing to do with the fight | `tactical_spatial.people_on_grid` |
| A foe going for the hero | Takes the cheapest way to a free square beside them, worked out for every foe as the hero's turn ends | `TacticalField.walks`, `others._closes` |
| A foe going for a companion | Pays 4 points and is beside them, wherever its own square is | `others._closes`, `points.CLOSE_IN` |
| Whom a foe goes for | Its tactics: nearest, weakest, caster, protect, pack, avenge. "Nearest" is one it is engaged with, else the first of the party. No squares are asked | `tactics.foe_target` |
| Where a foe goes | Beside its target. Nothing else exists: no going round, no holding a place, no keeping away. One that shoots never moves | `TacticalField.walks`, `distance.ranged_foe` |
| Guarding | The guard takes the blow wherever the two of them stand | `tactics.guard_of` |
| Flanking | An edge for a companion under that order, wherever they stand | `fighters.stances`, `blows._causes` |
| Cover | Helps a foe against the hero's shots. Nothing helps the hero against theirs, and a foe shoots without needing to see | `TacticalField.aim`, `blows.strike` |
| Size, reach, pace | None. A dragon fills one square, reaches one square and walks like a rat | `campaign_mechanics.instantiate_campaign_creature` |
| A boss's phases | Change its numbers, bare a weakness and call an ally. It fights the same way throughout | `CreaturePhase`, `blows.phase_entered` |

So the map is where the hero walks and the foes arrive. Standing still and striking is nearly always the best choice, as the figures in
action-points.md show.

## 1. What the player sees

*The names here are examples, not content of any bundle.*

- Three wolves come at the party. Two go for Ines, who stands apart, and one works round behind her. "Ines has a wolf on either side of
  her." She has a wall at her side; the player walks the hero next to her along it, and now no two wolves can stand on opposite sides of her.
- Two soldiers stand in a doorway and don't come out. Behind them their captain gives orders. Going at them is costly; shooting at
  them brings them out; the window round the side is open.
- A sniper on a gantry never lets the party near. Each time Mira gets to her, she takes a blow and is off again. The crates halfway
  give the hero cover from her shots.
- An ogre fills four squares and strikes at two squares' distance. It can't get through the cellar door without stooping, and while it
  stoops it is easy to hit.
- "Mira, hold the stairs." She does, and what comes up the stairs has to come past her.

## 2. Principles

1. **Squares are the fight's.** `combat_state.participants[*].cell` says where each fighter stands. Nothing about a fight is stored on the map.
2. **On the map, only squares say who is beside whom and whom a hand gets to.** Those are two different questions (section 3), and both are read from
   the squares for everybody, by one writer.
3. **The same rules for whoever uses them.** Cover, flanking, guarding, areas and the cost of walking away hold for the hero, companions and
   foes alike.
4. **Whom and where are two questions.** A foe's *tactics* say whom it goes for, as today. Its *habit* says where it goes to do it. An author
   can combine them freely.
5. **No roll and no model in a foe's choice.** It follows from the fight as it stands, with ties settled by a fixed order, so the same fight
   plays the same way twice.
6. **A habit has an answer.** For each there is something the party can do that works better than standing and striking (section 14 measures it).
7. **The player can read it.** What a foe has done once is named on its card, and every cost of a step is shown before it is taken.
8. **A fight without a map stays as it is.** It has no squares, so nothing here that needs one happens in it.

## 3. Everybody has a square

**Who gets one.** Every participant standing in the fight: hero, companions, those beside the hero for a turn (`ALLY`), foes. The hero's stays
where it is today, on the map's own record, since they walk there out of fights too.

**A companion in the fight is no longer drawn as one of the place's people.** `people_on_grid` leaves out whoever is a participant. The others
present keep their squares and stay in the way, as today. When the fight ends companions are drawn by the old rule again.

**When squares are given.** As today, at the end of a fight's first turn, and to later comers at the end of the turn they come in. `enter` gives them in
this order:

1. **Foes that hold a place, and before them the leader they hold it for** (section 6, `hold`): the leader by rule 4, each of them its `post`. The text fight engaged them with somebody as it began (`distance.begin` does that to every foe that doesn't shoot, unless the party saw them first), and they may have struck in that
   first turn. That engagement ends here, for them and for that leader, and no free blow is drawn: they fall back to their place, and the turn says so. One case is different: **the one the hero struck at by hand** in that turn (`_struck_by_hand`, which finds it today for the walk up to it). The hero went to it, so it belongs to rule 3, and of the
   squares rule 3 allows it takes the one that makes the best place by section 6. That square is its `post`. If it is the leader the hero struck at, those who hold for it have nothing left to hold, and press.
2. **Everyone who fights for the hero** (`foe_powers.fighting_for_the_hero`: companions, guards, and what one of them or the hero summoned), in the order of the fight: the free square with the shortest way to the hero. Among several as near, one whose role is `front` or `protector` takes the one nearest the middle of the place, one who is `ranged` or keeps back the
   one farthest from it, and then for everybody the highest and the leftmost. As many squares beside the hero as there are foes engaged with them are left free, as far as there are that many.
3. **Foes engaged with somebody**, in the order of the fight: a free square beside all of those they are engaged with; else beside the hero, if they are
   one of them; else beside the first of them; else, with every such square taken, the free one with the shortest way to the first of them. What the squares don't bear out of the text fight's engagements ends there.
4. **The other foes**, by today's rule, with "the hero" read as "anyone of the party": where it can't walk up and strike this turn, else out of reach, else within it.

One who has a square already keeps it: the people of a drawn room who turned foes have theirs from the room (`_people_turned_foes`). One of them who holds has it as `post`.

**A summoned creature,** on either side, is placed by its maker instead (`summoned_by`): after everyone else of its step, on the free square nearest its maker by way, however far that is when it was summoned without squares (section 12). While
its maker has no square it waits.

A foe that finds no square waits, as today. A companion or a guard who finds none waits by the same rule: they do nothing and nobody strikes them. Whoever waits is
tried again as their own turn comes, at the end of each turn of the hero's and as the hero's next command begins; with a square they have that turn. So nobody stands idle through the rounds that are played in one command while the hero is down. `distance.waiting`, which asks for foes only today, asks for everybody but the hero. Whoever goes down or flees gives up their square at once;
one who gets up again is given one as a later comer is.

**That a fight is on the map is written on the fight.** Today it is read from the rows: `on_the_grid` asks whether anybody has a `cell`, and `local_map` takes a fight in which nobody has one for a fight that begins. With squares given up at once, a hero alone who fells the only foe that had one, while another waits, would drop out of the map in the middle of a turn, and be walked up to somebody
again at its end. So `combat_state.on_grid` is written together with the first foe's `cell`, wherever that is written, and only `leave_the_grid` takes it away. There are two such places: `enter`, and `_people_turned_foes`, which gives the people of a drawn room theirs before it (`enter` has nobody new to place then and returns at once). `on_the_grid` asks that key, and so does `begins`. `begins` asks `off_grid` too, which it doesn't today: a fight that
has left the map would otherwise be taken for a new one at the end of every turn and be walked back onto it. When no foe has a square and none can be given one at the end of a turn, the fight leaves the map for good, as today, and **every** fighter's square goes. Scenario 28.

**Two relations, never one for both.** Today `engaged` answers two questions, because every hand reaches one square. With reaches of two squares they part:

- **Beside:** a square of the one touches a square of the other, with no wall's corner between (`TacticalField.touches`). It holds both ways.
- **In reach of a hand:** beside, or no farther than the striker's own reach and in their sight (`TacticalField._reaches`). It may hold one way only. It is a matter of squares alone: one who holds only a bow has a reach of 1 like anybody. Whether they can do something with it is asked by the rule that needs it, as today: a free blow needs something to strike with by hand
  (`can_react`), and the early blows of a foe that is left are those of its next turn, whatever they are (`strikes_early`).

`read_squares` stays the one writer, for everybody and not only for the hero, and it is run after every walk, push and entry, and when somebody's square is given up. It writes, on a participant's row:

| Key | On whom | What |
|---|---|---|
| `engaged` | a foe, as today | those of the other side **beside** it: the party and guards alike |
| `reaches` | everybody | those of the other side whom **their** hand gets to. The hero's takes the place of `in_reach` on each foe |
| `company` | everybody | those of their own side beside them |
| `opposite` | everybody | the pairs who reach them from opposite sides (section 7) |
| `cut_off` | a foe, as today | no way to anybody of the other side, over the ground, whoever stands on it. Today it means no way to the *hero* |
| `walled_off` | a foe with `no_escape` | no way to the hero over the bare ground, barriers not counted. Asked by breaking away alone (below) |

`cut_off` needs no search of ways. The open ground is parted once per command into **areas**, each all the squares that can be got to from one another by the rule of steps with nobody standing anywhere, and barriers taken as walls; it is parted again when a barrier
comes or goes. Two are cut off from each other when they stand in different ones. One so big that it only gets through by stooping isn't cut off, since it can stoop. Everything else that `read_squares` writes compares squares with squares.

**Breaking away asks something else.** `ways_out.break_away` lets the hero out of a fight with no escape only when each foe that bars it is `cut_off` today, that is, has no way to the hero. With the new meaning a finale's boss that can still get to a companion would bar a hero it can't get to, and a barrier the hero put up would open the way out. So it asks `walled_off`: the hero's square and the foe's are in different areas
of the ground as it was drawn. A barrier is never the way out of such a fight (Q-958). Scenario 32.

Rules in `rules/combat` read these and need no map. Which one each rule asks:

| Rule | It asks | Where today |
|---|---|---|
| A blow by hand; a power by hand; whether one must still walk | the striker's `reaches` | `_turn_of`, `_strikes`, `_nothing_to_do`, `companion_powers.can_strike`, `foe_powers.reaches`, `distance.in_reach` |
| Leaving, and the blow it draws; `parted`; stepping clear | the `reaches` of the one who is left | `TacticalField.leaves` and `clear`, `distance.parted`, `hero_acts.get_clear`, `ways_out` |
| One who keeps back strikes only who came for them | their own `reaches` | `others._aimed`, `companion_powers._looks_at` |
| Shooting at a disadvantage; the +5 of fleeing with nobody near | `engaged` | `blows.strike`, `nerve.flee` |
| Somebody stands too near a shooter (section 6) | `engaged` | new |
| Taking a blow for another | `company` | `tactics.guard_of` |
| Flanking | `opposite` | `blows._causes` |
| An area, one all around its user too | its squares (section 11) | `areas`, `foe_powers._locks` |

**Nothing reads `in_reach` from a row any more.** The key goes, and every reader asks `distance.in_reach`, which answers from the hero's `reaches` on the map and from `engaged` in text. All of `rules/combat` and the fight's cards do that already. One place reads the
row itself: `up_to_the_one_struck` in `session/turn/local_map.py`, which walks the hero to the one they opened the fight on. It has to ask `distance.in_reach` too, after its `ground.read`. Else a hero who struck somebody right beside them would be walked to another
square, since `approach` never answers with the one they stand on. Scenario 18. A test looks for `"in_reach"` as a key anywhere in the RPG.

**What squares gave goes with the squares.** One list in `distance`, `SQUARE_KEYS`, names all that has a meaning on the map only: `cell`, `reaches`, `company`, `opposite`, `cut_off`, `walled_off`, `post`, `idle`, `stooping`, `stepped_away`, `walked_back`, `burned`. `leave_the_grid` takes them
all off every row, and `ground` and `on_grid` off the fight. `stances` runs at the start of every command and would copy a held square to `post` again (section 8), so it does that only while the fight is `on_grid`. One who goes down or flees loses these keys on their own row, and `read_squares` takes them out of the others'. `engaged` stays as the squares last had it, as today, and the text rules go on from there. Scenario 19.

**The road's guards count by their squares.** Three places in the code make them an exception, and each keeps it for text fights only:

| Today | On the map |
|---|---|
| `distance.engaged` answers yes for any foe and any `ALLY` | asks the foe's list, as for the party |
| `distance.engaged_with` leaves out whoever isn't of the party (`living_party_ids`) | keeps everyone fighting for the hero (`foe_powers.fighting_for_the_hero`) |
| `others.target_of` sends every second foe to the first guard | is not asked: `foe_target` chooses among the party and the guards together (section 6) |

So a foe never strikes a guard across the room. The fight is lost when nobody of the *party* stands, guards or no guards, as today (`settle`).

**How a guard takes a turn.** An `ALLY` has neither a foe's turn nor a companion's in the code: `_turn_of` knows `foe`, which is the side "enemy", and `role`, which only the party has. So one of them never shoots, never uses a power and never calls, and strikes at the price of a plain blow. On the map each of them **chooses and moves as a foe does, with the sides reversed**: whom, by the `tactics` and where, by the `moves` on
their row (section 6), `press` for want of either. `foe_target` and the walk take the side they choose against as an argument. A guard who shoots does so, from their squares on. Their leader, wherever a rule asks for one (`protect`, `avenge`), is the hero. They have nothing of their own to hold: a caravan's guard has the calling of a guard, which would give a foe `hold` (section 6), and would then stand about while the caravan is robbed.
So for this side a calling never gives `hold`; only an author's `moves` does, and its place is the square rule 2 gave them.

| Where the code asks `foe` or `role` | A guard of the road, on the map | A summoned creature (section 12), on the map and in text |
|---|---|---|
| `_aimed`, `target_of` | `foe_target` against the foes | the same |
| `shoots`; `_nothing_to_do` | by their row (`ranged_foe`), as for a foe | the same |
| `_strikes`: which blow, at what price | the attacks of their row, if it has any; else the plain blow of today | the attacks of its row |
| `casts`, `foe_casting` | no: powers.md gives a guard none | its powers, against the foes. `foe_powers.joined` fits it out, and `fighting_for_the_hero` in `_turn_of`, `foe_powers` and `foe_casting` becomes "the other side" of whoever casts |
| `_behaves`: fleeing, calling | no | no: it doesn't flee, and calls nobody |

In a text fight a guard of the road does what they do today, roll for roll (scenario 15). Scenario 29. A creature summoned for the hero counts there as such a guard does: it is beside every foe (`distance.engaged`), and every third foe goes for the first of them, where every second one goes for a guard (`others.target_of`). That is meant. Standing between is what a servant is for, and text has no other way to say it. Section 14 measured what it is worth: with every second foe it was too much.

**In a text fight** there is no `reaches`, `company` or `opposite`: a hand gets to whoever is `engaged`, which `engage`, `parted` and `fall_back` go on writing as they do now, and guarding and
the flanking order work as they do today.

**Passing one's own.** Anyone may walk through a square held by their own side, and may not end there. So a companion in a corridor doesn't shut
the hero in. A square held by the other side, or by a bystander, can't be crossed. The rule that no one cuts a corner past a taken square holds only for those squares.

## 4. Each walks when their turn comes

Today every foe's walk is worked out as the hero's turn ends, so that no two end on one square. Once companions walk too, between
the foes, those plans would be out of date before they are used.

**So nobody's walk is worked out before their own turn.** `until_hero` already has the ground passed to it (`ground`). `_closes` asks it for a walk at that moment:
from the squares as they are, for this mover, toward this target, by this habit, with the points they have left. Whoever moved before has moved, so
no two can clash. When those who stand about leave no way at all, the mover goes along the way there would be without them as far as it is free, as today, and stands there. Where that would be a square one of their own stands on, which can be crossed and not held, they stop on the last free square before it; so does everyone whose points run out on such a square. `walks`, `walk_again`, `Walk.counted` and the squares "promised" go.

**One target for the whole turn, chosen first.** That is the order of today's `_turn_of`, and it stays: the target is chosen from the squares as the turn begins; what a power can do to *that one* is looked at from where the mover stands; then comes the walk to them, and then a second look for a quick power that reaches them from the new square; then the blows. A power that was prepared comes before all of it,
at whom or where it was put. If the target falls on the way, to a power of the mover's own, a hazard's harm or a free blow, the turn goes on without another walk (`stays` today): it takes whoever is in its reach, by its tactics, or nobody.

What stays as action-points.md section 6 and powers.md section 7 have it: the price of a square, what is paid before a walk by one that uses a power, a run in place of a
walk that leaves no blow, the free way of one owed a turn, no walk for one who is pinned, no second walk after a blow except where section 6 says so.

One thing changes. A foe whose turn comes twice before the hero's holds on its second today, because its walk is used up. Now it walks and
strikes on both, as it does in a text fight.

**Companions pay for their squares** as foes do: 1 point each, 2 on hard ground, from the points they have now. `CLOSE_IN` stays for text fights.

## 5. Walking away

| Who leaves the reach of whom | What it costs |
|---|---|
| The hero leaves a foe | As today: the foe makes the blows of its next turn at once |
| A companion or a guard leaves a foe | The same |
| A foe leaves the hero | As today: one free blow, once between their turns, if they hold something to strike with by hand |
| A foe leaves a companion or a guard | The same, by the same rule (`can_react`) |

"Leaves" means that a step takes the walker out of the reach of the one's hand (section 3), not that they were beside each other. So a step back from an ogre to two squares is still within its
reach and draws nothing, and the hero with a polearm holds a foe at two. `strikes_early` and `hero_reacts` take the one struck and the one who strikes as arguments, in place of the hero in both.

A companion walks away from a foe only when an order asks for it, or where section 8 says so for their role. A foe walks away only as section 6 lets it.

**A foe that takes flight leaves everybody's reach at once.** One whose nerve broke, and one that flees when it is hurt, takes a free blow from the hero today (`hero_reacts`). On the map each of the party and the guards whose hand reaches it and who can react has theirs, in the order of the fight, until it falls; then it rolls to get away, if it still stands. In a text fight it is the hero's alone, as today.

This is what a front line is: one who stands beside a foe makes it costly for it to go past.

## 6. How foes fight

### Whom: tactics, with squares

The list stays. On the map its words mean this:

| Tactics | On the map |
|---|---|
| `nearest` | Someone in its reach already. With nobody there, a foe goes for the hero if it gets at them by its next turn and draws no more than one free blow on the way; else for the one it can get in reach of for the fewest points. Ties: the hero, then the party's order. So those who stand beside a foe hold it, and being a square nearer to it doesn't draw it (measured: section 21, step 5) |
| `weakest`, `caster`, `avenge`, `protect` | The same one as today. But it leaves those beside it for them only if it can strike them this very turn and no more than one of the party would get a free blow; else it takes the nearest |
| `pack` | The first of its kind still standing chooses, and the others follow. It chooses the one who stands **most alone**: the fewest of their own side within 2 squares, then the lowest share of health, then the party's order. One that can't get at that one by its next turn, or would draw more than one free blow on the way, takes the nearest |

"The party" in this table is everyone who fights for the hero, the road's guards among them. The rule that every second foe goes for the first guard, and every third for what the hero summoned, stays for text fights (section 3).

### Where: a habit

A new field on a creature's row, `moves`, from a closed list:

| `moves` | What it does |
|---|---|
| `press` | Goes to its target by the cheapest way and strikes. What every foe does today |
| `surround` | Goes to its target too, but among the squares from which it can still strike this turn it takes one **opposite** one of its own side (section 7); else one that leaves such a square free for the next of them; else the cheapest |
| `hold` | Keeps a place, and strikes whoever comes to it |
| `keep_away` | Shoots, and doesn't let anyone stand beside it for long |

**`hold`.** Its place, `post`, is the square it is given on entering (section 3, rule 1). Its leader has theirs by then. Of the free squares that aren't beside the hero (the only one of the other side who has a square by then), those on the cheapest way between the leader and the hero come first (beside the leader for one whose
tactics are `protect`), and of those the ones with walls on two opposite sides, a doorway or a passage; then the one nearest the leader, the highest and the leftmost. One with no leader, or who leads, takes the square rule 4 would give it, or a doorway or passage no more than 2 steps from that. On its turn it strikes whoever it can reach from its place or from a
square one step from it, and then stays there; next turn it goes back if nobody is in reach. It gives up its place for the rest of the fight (`post` goes, `moves` becomes `press`) when:

- it or its leader lost health since its last turn to someone it can't get at from its place; or
- two of its turns running have passed in which it had nobody to strike (`idle`). A blow that missed was a blow.

So shooting at soldiers in a doorway brings them out, and a fight never stands still, however near the two sides stand. One who comes to a fight under way has no place to keep, and presses.

**`keep_away`.** Only for one with a shot (section 10). The same five lines hold for a foe and for a companion (section 8); "the others" are those of the other side who stand on the map. On its turn, the first that fits:

1. Exactly one of the others stands beside it and it didn't step away on its last turn: it walks to a square where none of them is beside it, from which it sees
   its target and can still pay for a shot. Among those: the farthest from the nearest of the others, then the best cover, then the cheapest, then the highest and the leftmost. It takes the free blow for leaving, and shoots. With no such square it goes on to line 2.
2. One or more of the others stand beside it: it strikes one of them by hand if it has a blow, its target if they are among them; else it shoots, at the disadvantage shooting beside a foe has today.
3. It can't see its target: it walks to the cheapest square that does, and shoots if it can still pay. If none is in reach this turn, it goes toward the cheapest.
4. It has no cover from its target, and a square with cover is within what it can walk and still shoot: it goes there and shoots.
5. It shoots from where it stands.

So two beside it pin it down, and so does a wall at its back. Its own side's people beside it change nothing.

**It always comes to blows.** It gives a turn to walking only without sight (3), and there each walk is a shorter way to a square with sight, whatever the others do; stepping away (1) and going for cover (4) are only done with the points
for a shot left. When no square with sight can be got to at all, it does what a foe that is cut off does today. Two who both keep away, a foe and a companion, shoot at each other from the first turn one sees the other. If each walks out of the
other's sight in turn, the one who saw nobody on two turns running goes straight for its target, as one that presses does, until it has shot or struck once.

**A foe with a power** follows powers.md section 7 as it is: what it does with the power comes first, and the habit decides only its walk. One that is to prepare a power doesn't move.

**Nerve and fleeing** stay as they are, but for whose blows a flight draws (section 5). A foe whose nerve breaks leaves the fight without walking it out.

### Where a habit comes from

1. The author's `moves`.
2. For a person: `keep_away` if they shoot (`distance.ranged_foe`), `hold` for a foe whose calling guards, else `press`. A person's tags in a fight can't say that: they hold a rank, and a guard, a bandit and a
   captain are all `fighter` there. But `person_foe` is given the person, so it asks their `role` by the test `member_role` already makes for a companion (`tactics._PROTECTOR_WORDS`, taken out as `guards_by_calling`), and writes `moves` on the row.
   So a soldier by calling presses, unless the author gives that person `moves: hold`; a person's row takes the field too.
   **Guards who come for the hero have no place to keep** (Q-959): in a fight that is an arrest or a hunt (`combat_state.law` or `hunters`), a person who would hold only by their calling presses. Those the hero goes at where they stand hold.
3. For a creature, by its archetype, which every creature has already:

| Archetype | Habit | Pace (section 9) |
|---|---|---|
| `brute`, `striker` | `press` | ordinary |
| `skirmisher` | `surround` | quick |
| `swarm` | `surround` | ordinary |
| `guardian` | `hold` | ordinary |
| `ranged` | `keep_away`, if it has a shot (`ranged_foe`); else `press` | ordinary |

The archetype alone gives no shot. It may come from a word like "spits" or "distance" in what a creature is said to be like, while `ranged_foe` asks its attacks, the tag `ranged`, or a word for a shooter in its name or role. One without a shot that kept away would do nothing at all.

An archetype may itself come from words in a name (`creature_kinds`). That list isn't lengthened here. An author's answer always stands above it.

`hold` for a lone foe with no leader would make a dull fight, so where only one foe begins the fight and it would hold by rule 2 or 3, it presses. This is settled once, as the row is fitted out (`habits.fitted`, section 13, which is told whether the foe is alone and in what kind of fight), since afterwards nobody could tell an author's `hold` from another.

### Bosses

A phase's row can also carry `moves`, `tactics` and `pace` (section 13 has their way from the author to the fight). They take the place of the creature's own as the phase begins (`phase_entered`). Phases are published whole, so a field the author left out arrives there empty; an empty one means "as before", and never takes the creature's own away. A warlord holds the dais until
half his health is gone, and then comes for whoever hurt him last. The phase the code itself gives a creature raised to boss (`meetings.py`) gains one: a `hold` becomes
`press`. Nothing else is made up for a boss.

## 7. Getting behind someone, and guarding them

**Flanking.** Two fighters of one side flank someone when the hands of both reach them, both are able to act (`can_react`'s conditions, less having reacted, asked as the blow falls), and they stand on
**opposite** sides. In the open there are four such pairs around one square: left and right, above and below, and the two slants. So one friend beside you closes one of them; a wall along your side closes three, and a friend next to you along that wall the fourth. A corridor one square wide has only the two ends. Which side one stands on is two answers, each −1, 0 or 1: whether their body lies wholly left of the target's, level with it or wholly right of it, and the same for above and below. Two are opposite when both answers of the one
are the reverse of the other's. That holds for bodies of any size and for a reach of two.
Each blow by hand of either then has the `flanking` edge that exists today (`rolls.EDGES`).

- It holds for foes as for the party. That makes a hero alone among three wolves worse off than today, which is the point and the danger. Section 14 measures it before it is kept.
- **A cap to begin from:** the edge goes to the first blow of each flanker's turn, not to every one.
- A creature of 2 or 3 squares a side is flanked like any other. One of kind `swarm` by archetype can't be: it has no back.
- On the map the order `flank` no longer gives the edge by itself. It sends the companion to such a square (section 8). In a text fight the order works as it does now, and foes have no flanking there.

**Guarding.** On the map a guard takes the blow only when they stand **beside** the one they guard (`company`), for a companion's order, a protector's own choice and a foe that protects its leader alike.
A companion's own turn is spent getting there first; a foe that protects has its place beside its leader if its habit is `hold`, and otherwise guards only while it happens to stand there. Between the hero's step and the guard's turn the hero may stand unguarded: the grid says so on each such square ("Mira won't be beside you").
A companion who guards on the map, by order or by role (added after the build, section 21):

- **takes one blow for another in a round**, whichever of the foes strikes it and whether by hand, shot or power. The next one goes to whom it was aimed at, or to the next guard beside them. Two guards take one each.
- **is ready for it**: +4 defence against that one blow (`tactics.GUARD_DEFENCE`), and none against the blows aimed at the guard.
- **stands where they can strike too**: with nobody in reach, they go to a square beside the ward from which a foe is in reach, if there is one, else to the side of the nearest foe. They don't leave the ward for a foe.

The hero who guards somebody and a foe that protects its leader take every blow, as before: the first gives a whole turn for it, the second is what makes a leader hard to get at.
In a text fight nothing changes, for companions either.

**The hero guarding one of the party.** To defend somebody (`defend` with a name) is the hero's whole turn, and sets `guards` on the hero. On the map it has to bring them together, or it would be paid for and do nothing. So the walk is part of it: the hero goes by the cheapest way to a square beside that one, for no more than the points of the turn, and draws the early blows of whoever they leave, which the card says
before. With no such square within those points it is refused before anything is paid, and the card isn't offered. In their next turn the one who is guarded stays beside the hero: they strike whom they reach from squares beside the hero and don't go farther, unless a standing order of the player's sends them. Scenario 31.

## 8. Companions on the map

What a companion does without being told, by the role they have today (`member_role`):

| Role | Whom | Where |
|---|---|---|
| front | the three of today in their order: whoever goes for the one of the party worst hurt, the hero's own target, the first. But the first of them they can strike this turn without leaving the reach of a foe; else, when none of the three can be struck so, the first in their reach in the order of the fight. Only with nobody in reach do they set out for one farther than a turn's walk | beside them, by choice opposite someone of the party. So a front holds the foe that stands before them, and doesn't turn their back on it to help elsewhere unless told to |
| protector | the ward as today; then whoever goes for the ward, if in reach, else whoever is | beside the one they guard, by choice on a square from which a foe is in reach, else on the side of the nearest foe; they strike whoever is in reach from there. To get to a ward who stands without them they leave the reach of one foe and take its blow; with two or more they stay and fight |
| ranged | as today, among those they see | `keep_away`'s five lines (section 6), without a change. Line 1 stands above section 5's rule for companions: they leave the one foe beside them and take its blow |
| keeps back | only who came for them | the square farthest from the nearest foe that they can walk to without leaving anyone's reach. Told to guard somebody or to hold a square, they strike as anyone with that order does (added in the review of `rpg-after-vesper`) |

The code has a fifth word, `support`, that nobody is given: `others._role` never says that one can heal, because a companion with a mending power uses it before their role is asked. It stays so.

**Who mends has to get there.** Today a mending power reaches anyone of the party, since companions stand nowhere. On the map it has its range like any power, so it is the one thing a companion walks for before using it. When `_by_themselves` would have them mend somebody (that one is below half their health, or is ill of what the power clears) who is out of its range, they walk to the
cheapest square it reaches from, if their points pay for both and they leave no foe's reach. If the points don't pay for both, they go toward that one as far as they can and do nothing else that a walk would hinder: they still strike whoever is in reach. If they can't leave, they do what their role does. Scenario 30.

- **A post comes first.** One who holds a square, or was told to guard somebody, doesn't walk off to mend by herself: she mends whom her power reaches from where that order has her stand, and nobody else (Q-962). The player put her there, and can see on the grid whom she reaches.
- **An order to mend does lift it**, as `strike` does: told to use a power that mends on somebody it doesn't reach, she walks for it, even out of a foe's reach, and takes the blow. `stances` gives her no `post` and no `guards` while that order stands; the turn after it is done she goes back.
- **When it takes more than one turn,** the order stays while she is on her way. Today `fight._told` takes every `power_order` back at the end of the turn. On the map it keeps one that mends, until the first of these:
  - the power is used, or it is no longer among those `left_to_them`: she is silenced, the last of the goods it needs is gone, or it turned on her;
  - the one it is for is mended enough by others (nothing for the power to heal or clear), or is down, or can't be got to (section 3's areas); or she goes down herself;
  - another order is given on a later turn, of whatever kind, or the party falls back together. `orders.order` takes the kept one back before it gives its own (`CompanionOrdered`, stance `power`, no power), because the reducer leaves a `power_order` standing when another kind of order comes. Two orders given in one turn stand side by side as today: the power first, then the blow;
  - the fight leaves the map, where everyone can be mended at once: then it is a power for one turn, as in any text fight;
  - the fight is over.

  When it lapses unused, the turn says so. `power_order` keeps the fight's `encounter` and the `round` it was given in, as `hold_at` keeps the first, and `stances` copies it only into that fight: so none is ever carried into the next. Both come with the change (`CompanionOrdered`, below), and `fight._told` passes the round on as it was when it writes the kept order back. If the reducer read the round itself, the fight would already be in the next one by then, and the kept order would look like one given in that turn. When the order named nobody, the one she sets out for is written into it as it is kept, and she doesn't turn round for another. The power, and what it costs, is paid for when it is used and not before.
- **The hero's own mending has a range too.** `hero_acts.ability` asks today neither how far the one to be mended is nor whether they are seen. On the map it asks both: the range the ability names; for a power that names none, a power's own default; for an ability that is no power and names none, two squares, as far as a hand goes (`BY_HAND`). Out of range or sight it is refused before anything is paid, and the grid marks whom it reaches ("Aiming on the grid", section 15).
  The hero doesn't walk by themselves. Everyone is always in range of their own mending.

**Orders** (`ORDERS`, unchanged as a list):

| Order | In a fight on the map |
|---|---|
| `guard` | goes beside that person and stays with them, takes the blows meant for them, and strikes whoever attacks them, else whoever is in reach. When they can't get there the turn says so once, and that nobody is guarding that person, unless another is |
| `back` ("hang back") | keeps away from the foes and stays at the back: no first blow, no free blow and no power aimed at a foe, and no walking off to mend. One who struck them last and is in their reach they strike. With every way out past a foe's reach they stay where they are |
| `flank` | goes to a square opposite one of the party beside their target. If there is none in reach, they go beside it as usual, and the turn says they couldn't get round. With a foe named, it is that foe they go round, every round while that one stands (section 21, the review of the build) |
| `strike` | as today, for one turn, walking there if they must, also away from another foe |
| `power` | as today: used at the start of their turn, **from the square they stand on**, before any walk (section 4); one that mends is walked for, as above. An order that can't be carried out so is refused when it is given (`companion_powers.on_whom`), with what is in the way: too far, not in sight. If that comes about only later, before their turn, the order lapses as it does today (`chosen` passes it over), and the turn says so, which is new. With the power used or lapsed, the rest of the turn is their role's or their standing order's |
| `stay` | refused in a fight today. On the map it means **hold here**: they keep their square and strike what they reach. With a square named, they go there first. It lasts until another standing order or the end of the fight |
| `follow` | ends any of these, and they come beside the hero |
| `watch`, `scout` | mean nothing in a fight, as today |

**Holding a square.** The player gives `stay` by choosing a companion on the grid and then a square (section 15), or in words ("Mira, hold the stairs"). Words name a square only through the choices the reading is given: a person's name and "beside", or a door, passage or feature of the map with a name, each with a key and each standing for one square that code picks,
the nearest to the companion that can be held. The reading gives the key in a slot of its own, `place`. Words that fit none of the choices, and a key that isn't among them, mean the square they stand on, and the turn says that this is where she holds.

- **Which squares can be held.** One of the open squares the hero knows, on which they see nobody else stand, and to which the companion has a way as far as the hero can see, at whatever cost (in more than one turn, too). Any other is refused with its reason ("the crates are in the way", "Ossa stands there",
  "you haven't seen what is there", "she can't get there"), before anything is paid, and the order she had stays. Somebody out of the hero's sight is never a reason: the order is taken, and what she meets on the way is as when the way closes later.
- **Where it is kept.** `CompanionOrdered` gains `cell`, `encounter` and `round`, which the reducer writes as they are given (it writes only `power` and `target` of a `power_order` today), and a `stance` of its own for this, `hold`, beside `strike` and `power`: it leaves the standing order in place and never writes `waiting_at`, so nobody ordered so in a fight is left behind when it ends. The reducer keeps it as `hold_at: {encounter, cell}` on the party's row, and `stances` copies
  the cell to the participant's `post` only while `encounter` is this fight's `encounter_id` and the fight is `on_grid`. Any other standing order takes it away; so does the end of the fight: the loop over the companions in `fight._told` that takes `strike_at` back today
  (`CompanionOrdered` with that stance and no target) takes `hold_at` back in the same way (stance `hold`, no cell), once the fight is over. One left by a fight that ended by another road names an encounter that is no more, and does nothing.
- **`strike` for one turn lets her leave it.** On the turn her `strike_at` holds, `stances` gives her no `post`: she goes to the one she was sent at as if she held nothing. `hold_at` isn't touched, so the turn after, when
  `strike_at` is spent or its target is down, she has her post again and walks back to it. A power for one turn (`power`) lifts the post only when it mends and needs a walk (above); any other is used from where she stands.
- **If the way closes later,** or somebody comes to stand on the square, she goes as near as she can and strikes what she reaches from there. The order stays, and each turn she tries again. If she is pushed off it, she goes back.
- **A square under a locked power** (section 11) is held all the same: she was told to.

An order costs what it does today. In a text fight `stay` is still refused, and the answer says why. The answer to an order says what the companion will do, and which order of before it ends ("Mira stops guarding you. Mira will hang back …").

**Falling back together** (`get_clear` with the party) becomes a walk for each of them: each companion goes as far from the foes as their points take them, and each foe left strikes as they part, as today. **That walk is their coming turn**: without that, whoever is `front` would walk straight back in the same command, since the companions play right after the hero. `get_clear` writes `walked_back` on each who walked, `_turn_of` takes it off and passes that turn over,
and from the next one on they do what their role does. It is an order to all, so a held square is given up with it: the loop in `fight._told` that takes `hold_at` back at the end of a fight does so here too. One who is pinned, down or has nowhere to go stays, and has their turn. Scenario 31.

## 9. Size, reach and pace

Three fields on a creature's row, all optional. **Nothing guesses them from a name.** A row without them is what every creature is today. In the schemas an unset one is empty (`None`), not 1 or `ordinary`: the defaults below are given where a fighter is fitted out (`habits.fitted`). Otherwise nobody could tell an author's "1" from nothing said, and a word of World Forge's could never fill it (section 13).

| Field | Values | What it does |
|---|---|---|
| `size` | 1 (default), 2, 3 | the squares along each side of its body |
| `reach` | 1 or 2; by default 1, and 2 for size 2 and 3 | how far its blows by hand go. Never a shot |
| `pace` | `slow`, `ordinary` (default), `quick` | a slow one pays double for each square; a quick one pays half for its whole way, rounded up |

- **The body.** `cell` is its upper left square, and `footprint_width` and `footprint_height` of the map's own contract carry the size to the screen, which draws them already. It is beside, seen by and reached from any of its squares.
- **Its way** is one its whole body fits through. A step costs what the dearest of the squares it newly covers costs.
- **Stooping.** When no such way brings its target into its reach, it stoops: it takes one square, `cell` is that square and `stooping` is set. While it stoops, blows at it have an edge (a new cause, `stooping`). So a door is a help against an ogre, and never a way to be safe from it.
  - *Where on its way.* It goes whole to some place, stoops onto one of the squares its body covered there, and goes on as a creature of one square; it doesn't stand up again in the same walk. Of all such ways it takes the cheapest, then the one with most squares walked whole,
    then the place, then the square it stooped onto, each by the highest and then the leftmost.
  - *On entering*, when no place holds its whole body, it is given one square by `enter`'s own order, stooping.
  - *Standing up.* At the start of its own turn, for nothing and drawing no blows. Its body could lie in 4 ways over the square it stoops on (9 at size 3). Of those whose squares are all open and free it takes the one nearest its target, then the highest, then the leftmost;
    `cell` is then the upper left square of that body. With none it goes on stooping.
- **People** have size 1 and ordinary pace. Their reach is their weapon's, as the hero's is (`melee_reach`).
- **What it costs in an encounter's budget.** `ecology.toughness` counts health and blows. What reach 2 and a quick pace are worth was measured (section 14) before a number was written, as `POWERS_COST` was: nothing that shows in an ordinary fight, so none is written (section 21, step 6).

## 10. Shots, sight and cover

- **Whoever shoots must see the one they shoot at**, hero, companion or foe. One without sight walks to where they have it, or does something else.
- **Cover helps whoever has it.** `evaluate_cover`'s half and full (+2 and +5) are added to the defence of the hero and of companions against shots and powers that go as shots do, as they are for foes today. Fighters don't give cover. Two things in it change:
  - *What gives it.* Today any square beside the target that nobody can walk on does, a pond or a chasm too. Those give none. The code can tell them apart already: `map_grid_ground.ground_code` calls a square that can't be crossed but is seen across water or a drop by its name, and everything else a wall or rock. (A site with a grid of its own is drawn by it. A drawn room goes the other way, from the drawing to the grid, and its water is a square that blocks walking and not sight, so the same question gives the same answer.) So walls, rock, crates and counters give cover, and so does a barrier.
  - *How much.* The rule compares how many such squares there are with how many the body has, so one of a single square has full cover or none, and only a big body has half. That stays. Section 6's "best cover" and the grid's marks are to be read with that in mind.
- **The grid shows it.** Each square the hero can walk to says what cover it gives from the foes that shoot, the worst of them.
- **A creature with both blows and shots.** Today its first look decides that all its attacks are the one or the other. Now each attack counts by its own `mode`: beside someone it uses its blows, and otherwise its shots. `ranged_foe` then means
  "has a shot". The author's order still settles which of those that fit come first.

A text fight has neither sight nor cover, as today.

## 11. Areas catch whoever stands in them

Powers.md left companions out of areas because nobody could say where they stood. Now it can be said:

- **A big body** is caught when any of its squares is in the area, and once, however many are. When a burst is aimed at it, the middle is its square nearest whoever aims, then the highest, then the leftmost. The same holds for a hazard.
- **On the map an area is always its squares.** The hero's, a companion's or a foe's, it catches whoever stands in them when it comes: the whole harm for the one it was aimed at and half for the others, as today. The locks by name of powers.md section 7 are for text fights only:
  `foe_powers._locks`, `reaches`, `laid` and `struck_when_it_comes` do for every target on the map what they do for the hero today. `fell_back`, which takes the companions' names off a prepared power for nothing when the party falls back, does nothing on the map: there everybody has walked, and where they stand decides. So a power begun in the first turn, before there were squares, is put on squares whoever it is aimed at, or taken back if it can't reach them from there.
- **The hero's own areas catch companions too.** The squares are shown before it is used, and if one of the party stands in them the grid asks first, by name ("Mira is standing in it"). It asks for a hazard of the hero's in the same way (section 12), also one of a single square. The asking is the one there is for walking away from a foe: `fighting.asks_first` gives the same card back with the names on it, and the turn that comes with those names goes through. It answers only `turn.asks` with `leaving` today, and gains `catching`, the ids of those of the party who would be caught. If somebody else stands there by the time the turn runs, it asks again. A power used in words asks in the same way.
- **A companion never uses** one that would catch the hero or another of the party.
- **A foe never begins** one whose squares hold one of its own as it begins. Its fellows don't walk into squares that are locked, and one who was standing in them, or was pushed, is caught.
- **When companions act before it comes**, those standing in locked squares walk out first, if their points allow, unless they were told to stay.

The hero's own companions are caught by these rules too, once the grid has asked (Q-934).

**A prepared power is disturbed whoever prepares it.** `others._suffered` calls `foe_powers.hurt` only for the side "enemy". A summoned creature on the hero's side can prepare one too, so it asks whether the one hurt has a power prepared, and not whose side they are on.

## 12. What can be put on the ground, and pushing

With squares for everybody, the three things the powers plan put off can be said exactly. They are the last steps, and each stands by itself.

`combat_state.ground` is a list of what the fight has put on the field: `{id, kind, cells, by, until_round, …}`, with `health` for a barrier and its harm for a hazard. It goes with the fight.

| Kind | What it is | Rules |
|---|---|---|
| **barrier** | a wall of up to 3 squares in a row | Only on free squares, so it is shorter where there is less room: in a doorway one square wide it is that one square. Nobody walks through it. It stops sight if its row says so. A blow or a power aimed at it always hits, and takes its rolled damage from its health, with nothing off for armour. A foe with no other way to anyone strikes it |
| **hazard** | fire, gas, a live floor: 1 square, or 3 by 3 | Whoever walks or is pushed into one of its squares, or begins their turn in one, takes its harm. It is of one of the kinds of harm, so what resists it resists it here too. The way of everyone but the hero, who picks their own, counts each of its squares as 4 points dearer, so foes, companions and guards go round if they can. None of them ends a walk in one if another square serves, and a companion doesn't end one there at all unless an order asks for it: she strikes somebody else, or waits at its edge |

What the author writes in an ability's row, under `leaves`:

| Field | For | Values, and without it |
|---|---|---|
| `turns` | both | 1 to 5; 3 |
| `squares` | barrier; hazard | the most it covers, 1 to 3; 2. For a hazard `one` or `burst`; `one` |
| `health` | barrier | 5 to 40; 10. A person's blow does about 2 to 6 |
| `sight` | barrier | whether one sees through it; yes |
| `harm`, `damage_min`, `damage_max` | hazard | a kind of harm, which must be named; 1 to 8; 1 to 4 |

- **How long.** It is counted in rounds of the fight, because those go on whether its maker still stands or not. One made in round *r* with *n* turns has `until_round` *r + n*, and goes as that round begins (`next_turn`, before the first of the round has their turn).
  A barrier goes at once when its health is gone. A new one of the same power by the same maker takes the place of the old.
- **How often a hazard harms.** At most once for each person from the start of one of their turns to the start of the next (`burned` on their row, cleared as their turn begins and before the harm of standing in it is looked at). That loss is taken where a
  condition's is (`others.advance`, `_suffered`), so a fall, a boss's phase, the others' nerve and the end of the fight all follow from it. On a walk the harm comes at the square, and one it brings down goes no farther.
- **Who already stands in one** steps out of it. A companion, a guard or a foe whose turn begins in a hazard takes its harm, and then goes to the nearest square outside every hazard from which they can still strike whom they would strike, else to the nearest one outside, if they get there on their points and leave nobody's reach. One who holds a square, was ordered there, is pinned or has no such square stays and does what they would have done. Scenario 38.
- **On the last turn** of a fight nothing is left behind: what lies on the ground ends with `combat_state.active`.

**A summoned creature** is one of the world's own creatures, named by the power. It fights on its maker's side: for the hero or a companion as an `ALLY`, for a foe as an enemy, and takes its turns as section 3 says. It is made as an ally that answers a foe's call is made today (`_behaves`): `in_fight_size`, `foe_powers.joined`, `habits.fitted`, and a place in the order right after its maker, so its first turn comes in the same round.
It has the free square nearest its maker, within 2 squares. It has no place to hold: it presses where its row says `hold`.
One at a time for each maker. It is gone when its health is, when its maker is out of the fight (looked at before `settle`, so the last foe's servant doesn't keep a fight open), or when the fight ends. It leaves nothing, teaches nothing and doesn't count for the danger of what the hero beat.

**Who uses these, when, and where they put them.** A power that only leaves something harms nobody as it is used, so today's choosing would never take it: `left_to_them` keeps what is `aimed` or `mends`, and `foe_powers.lands` asks for harm or a condition. So:

| Kind | The hero | A companion by herself | A companion on order | A foe, or a summoned creature |
|---|---|---|---|---|
| **summon** | whenever they like, one at a time | when none of hers stands, after mending and before the powers that strike | the same as the hero | when none of its own stands; a summoned creature never does |
| **hazard** | aimed at a foe or a square, in range and sight | on her target's square, if none of her own side stands in it and no hazard lies there yet | on the one she is told | as a companion by herself |
| **barrier** | a square in range and sight, and whether it runs across the grid or down it | never | by the default below | never: a creature's power can't leave one (Q-961) |

- **A power that leaves a barrier does nothing else.** One that also harms, mends, pushes or lays a condition is refused (section 13). A companion would otherwise put up a barrier by herself whenever she struck.
- A power that strikes and leaves something is chosen by the table that is there for what strikes, less the times when its hazard would lie on one of the user's own side.
- **Which of the party may learn one.** A companion picks from the powers that do what suits their calling (`FITS`, `rules/party/member_powers.py`), and `does` would find nothing in a power that only leaves something. It gains two answers: `shields` for a barrier, which suits a guard and a scholar, and `leaves` for a hazard or a summoning, which suits a scholar. Somebody whose own source it is (`power_user`) may learn it as today.
- A creature's hazard over 3 by 3 squares is an area, so it is prepared in the open like any other (`in_the_open`); its squares are locked and shown, and it lies there when the power comes. One of a single square and a summoning are quick.
- **Where a barrier stands.** The square chosen is its middle. From there it grows along its row, first to the right or down, then to the left or up, and so on by turns until it has its number. A side on which the next square can't be walked on, or somebody stands there, is closed, and the rest goes to the other side if that is open. So a barrier of 2 shuts a doorway of one square and fills a passage of two, whichever of them is its middle.
  It is refused only when the middle itself isn't free or isn't in range and sight. The grid shows its squares before it is used, and the player turns it there (section 15); which way it runs goes with the card in a slot of its own, `turned` (`across` or `down`). In words, and in an order to a companion, nobody picks: its middle is the first free square on the way from the one it is to shield to the nearest foe. The one to be shielded is the one of the party who is named, else the hero; when a foe is named, it stands between the hero and that foe. Whether it runs across the grid or down it is found by trying both: the one that leaves that foe the longer way to the one shielded, or none at all; across, when they are equal. The straight distance wouldn't do, since a way can turn. If there is no free square, because the foe stands right beside the one to be shielded or only friends stand between, it is refused with those words. Scenario 37.

**Pushing.** An attack or an ability may carry `pushes`, 1 to 3 squares. It is part of a blow, so what pushes also has to hit: whoever pushes rolls, needs the reach or the range, may be stopped by one who guards the target, and has used the one ability that strikes in a turn (section 13 says what that asks of the ability's row). When it hits, the target goes straight away from the striker (by the side of section 7), as far as the squares are free. It draws no free blows. Nobody moves one bigger than themselves. Pushed into a hazard, it takes the harm.

**Where there are no squares.** That is a text fight, one that has left the map, and the turn that opens any fight, since squares are given at its end.

| | Without squares | On the map |
|---|---|---|
| Only leaves a barrier or a hazard | In a fight, refused before anything is paid, with the reason, and marked so in the hero's list of abilities. No foe or companion chooses it then. With no fight on: below | Refused before payment if a barrier's middle isn't free, or the middle of either isn't in range and sight. A hazard lies only on squares that can be walked on, whoever stands there |
| Summons | In a fight, works: the creature joins the order, beside no one. When the fight gets its squares, it gets the one nearest its maker (section 3) | Refused before payment if there is no free square within 2 |
| Pushes or leaves a hazard, and does something else | The rest of it happens; nobody is moved and nothing is left, and the record says nothing of it | As above |
| A creature's power that only pushes, with no harm and no condition | No foe chooses it (`foe_powers.lands`, section 13) | As above |

The hero's own abilities never come to the last row: whatever of theirs pushes is a blow and does a blow's harm (section 13). So without squares a shove is a plain blow, and it can open a fight as one.

**With no fight on**, nothing is left and nothing summoned, since both live in the fight. Today such an ability would go to `ability_use.out_of_fight`, be paid for, begin its cooldown and do nothing. So `gives_nothing` (`rules/ability_use.py`), which is asked there and for a fight alike, refuses it first: "There is no fight to use Wall of Ash in." Naming a foe to aim it at opens no fight either, because it is no blow: the refusal is the same.
  A power that strikes and leaves something opens a fight as any that strikes does, by the table's row for it. An ability that also mends does its mending out of a fight as today, and leaves nothing. Scenario 47.

**Where the reason is read.** An ability for which `gives_nothing` speaks has no card in a fight today (`offers.ability_prices` passes it over), and that stays: a card is for what can be done. The reason stands in the hero's list of abilities. `card` (`rules/powers/card.py`), the live part of a power's row there (`growth_view`), gains `refused` with the words of `gives_nothing`, and `abilityPowerLines` (`rpgGrowthModel.ts`) shows them as "Not now: …". `growth_view` asks for the card of every power in the tree, so `refused` is given only for one the hero has. That goes for a wall with no fight on or in a fight without squares, and for a summoning whose creature is missing (section 13). Whoever names the ability in words gets the same sentence as the refusal.

**When a fight ends**, `ground` is empty: the turn that ends it writes the whole of `combat_state` (`CombatAdvanced`), and nothing reads `ground` but while the fight is `active`. The pipeline never applies `CombatEnded`: only
`foundation/state/extract.py` makes one, to tell what an outcome was. Its branch in the reducer empties `ground` as well, so that both ways of ending leave the same.

**When a fight leaves the map** (`leave_the_grid`), `ground` is emptied with the squares and all they gave (section 3), since there is nowhere left for it to lie, and the turn says that it was left behind. Summoned creatures stay, as every fighter does.

For the contract of powers (section 13 has the way of each field): an ability's row gains `leaves` (`barrier`, `hazard` or `summon`, with its numbers) and `pushes`. The workings `create_hazard`, `clear_hazard` and the rest
that powers.md refuses change a *place* for hours, and stay refused.

## 13. State, changes and owners

| Where | What is new |
|---|---|
| a participant | `cell` for companions and guards; `moves`, `size`, `reach`, `pace` copied from its definition; `post`, `idle` (its turns running with nobody to strike, or nobody in sight); `stooping`; `stepped_away` (its last turn); `stood_in` (the round in which a companion last took a blow for another); `walked_back`; `burned`; `summoned_by`; `shown` (its habit has been seen in this fight); what the squares say: `reaches`, `company`, `opposite`, `walled_off`. `in_reach` goes |
| `combat_state` | `ground`, `on_grid` |
| a kind's note in the bestiary | `habit`: the word the hero has seen it fight by (section 15), written by `EcologyAdvanced(bestiary=…)` as its weakness is |
| a creature's row, a boss's phase, a person's row | `moves`, `size`, `reach`, `pace`; a phase takes `moves`, `tactics`, `pace`; a person `moves` |
| a companion's order | `CompanionOrdered`: `cell`, `encounter`, `round`, and `hold` among the stances; on the party's row `hold_at` with `encounter` and `cell`, and `encounter` and `round` in its `power_order` (section 8) |
| an ability's row | `leaves`, `pushes` |

- No new kind of `StateChange`: a fight is written by `CombatAdvanced`, orders by `CompanionOrdered`. No new mechanic, so no new owner. The rows in `docs/rpg/rules-coverage.md` for the fight, orders and powers change.
- **Layers.** Choosing (whom, and by which habit) is pure and in `rules/combat`: `tactics.py`, and a new `habits.py` that ranks squares it is given. What needs the map (ways, sight, cover, squares) stays in `world/tactical_field.py`, reached through the ground that is passed in, as today. The new module needs a node in `scripts/rpg_system_map_data.py`.
- **Document version.** The next free number at merge, with its upgrade in `session/upgrades/fight_squares.py`, added to `UPCASTERS`. It changes only a campaign with a fight under way, and only what the document itself can say:
  - every participant gets `moves`, by section 6 from its creature's or person's row in the document (`definition_id`, `npc_id`), and `press` when that row is gone. No row has a size, a reach or a pace before this version, so each gets 1, 1 and `ordinary`;
  - a foe that has a square keeps it, and one that holds has that square as its `post`; one without a square waits for `enter` as before;
  - each foe's `in_reach` becomes the hero's `reaches`; `ground` is an empty list; `on_grid` is set when a foe has a square and the fight isn't `off_grid`. `engaged` stays as it is.

  The map isn't part of the document, so the upgrade gives nobody a square. The next command does: when a fight on the map has companions or guards without one, `fight` gives them theirs before anything else (`enter`, for that side alone), first beside the foes that count
  them as `engaged`, then by role; then `laid` puts a power aimed at one of them on its squares, and `read_squares` writes the rest. Nobody loses a turn. A fight in text gets the fields and is otherwise as it was.
- **One place that fits a fighter out.** `habits.fitted(row, source, *, alone, comes_for)` writes `moves`, `size`, `reach` and `pace`. `alone` and `comes_for` (an arrest or a hunt) are the two cases of section 6 in which one who would hold presses; the third, a guard on the hero's side, it reads from the row's `side`. `fight` writes `combat["law"]` and `combat["hunters"]` only after `_start` has made the fighters, so it passes `comes_for` into `_start`. It is called wherever a participant is made, at the start of a fight once all of its foes are known: `_start`, `person_foe`, an ally that answers a call (`_behaves`), a later comer, a summoned creature, and the upgrade. The other keys are written by the rule that uses them, and absent means no.
- **The bestiary's note.** The reducer builds it anew from a fixed list of keys (`_noted`), so `habit` has to be added there, or it is lost with the next one of the kind that is met.
- **What a power that leaves something passes through.** Each of these drops it today: `ability_use.in_fight` and `acts_in_a_fight` (what the hero can use in a fight), `companion_powers.Use` with a property `leaves` beside `aimed` and `mends`, `left_to_them`, `_by_themselves` and `on_whom` (section 12's table), `foe_powers.lands` and `reaches`, which `first` asks for a quick and a prepared one alike, and `orders._use`, which answers that it does nothing in the middle of a fight. Those choose it or let it through. These carry it out, and each knows only somebody to strike or to mend:

  | Where | Today | What it needs |
  |---|---|---|
  | `companion_powers.act` | whatever doesn't mend goes to `_let_off`, which strikes | lays or summons what the power leaves; `_let_off` only when it strikes as well |
  | `companion_powers._by_themselves` | mending, then what strikes, then what weakens | a summoning after mending; a power that only leaves a hazard last, after what weakens |
  | `foe_casting.quick` and `let_off` | strike the target | the same as `act` |
  | `foe_casting.comes` | with nobody in its squares, writes `power_spent` and stops | the hazard is laid on its squares all the same, and `power_spent` is written only for one that leaves nothing |
  | `hero_acts.ability` | takes a square (`to`) only for a power aimed as a burst | a square for a barrier and a hazard, and which way a barrier runs |
  | `fight_cards._companions_powers` | asks `on_whom` without the ground | the ground, to offer only what can be done from where she stands, or what she can walk to mend |
- **Orders get the ground.** `orders.order` and `_use` know only the campaign, and can say neither "too far" nor "not in sight" nor pick a square. `session/turn/resolution.py`, which calls `order`, passes the fight's ground in, as it does for the fight itself; in text it is `None`.
- **Published worlds** aren't rewritten. A creature without the new fields has size 1, reach 1, an ordinary pace and the habit of its archetype. That last part changes how fights in them play, and so the published-world golden; a running campaign takes it at once as well (Q-936).

### From the author to the fight

Each new field goes the whole way in the step that uses it. A field left out at one of these places is lost without a word, so a test takes one creature, one boss, one person and one ability with every new field set from the bundle's document to the participant's row and back out through the editor.

| Field | Written and checked | Published as | Into the fight | Who offers it |
|---|---|---|---|---|
| a creature's `moves`, `tactics`, `size`, `reach`, `pace` | `BestiaryPlay` and `CreaturePlay` (`world_play_sections.py`), and their names in `_BESTIARY_PLAY`, which tells play from lore and, from now on, also which rows of the editor's have any play (below) | `bestiary_mechanics`, only when the author wrote it | `instantiate_campaign_creature` copies them (`tactics` it copies already), then `habits.fitted` | the editor's `BESTIARY` rows (`rpgPlaySectionFields.ts`); World Forge and the game master as below |
| a phase's `moves`, `tactics`, `pace` | `CreaturePhase` | `phases`, which are published whole already | `phase_entered` | the editor's `PHASES` rows |
| `leaves`, `pushes` of a creature's power; `pushes` of its attack | `CreaturePower`, `CreatureAttack`. `_whole` refuses a power with neither damage nor a condition (`creature_power_does_nothing`); one that leaves or pushes does something | `powers` and `attacks`, whole already | `foe_powers`, `points.attacks_of` | the editor's `POWERS` and `ATTACKS` rows |
| blows and shots together | `_attacks_hold` no longer refuses the mix (`creature_attacks_mix_blows_and_shots` goes) | – | each attack's `mode` (section 10) | the words "all blows or all shots" go from the editor |
| `leaves`, `pushes` of an ability | `rules/powers/contract.py`: `ABILITY_FIELDS`, `_ability_errors`, `strikes`, and `told` for its card, under the key `puts_down`, since `told` has a `leaves` already: the condition ("Whoever it hits is …", `rpgGrowthModel.ts`). `pushes` may stand on an ability that is no power; `leaves` may not. "An ability that only leaves something" and "One that pushes", below | the world's growth tree as adopted; `tree.py` keeps what `ABILITY_FIELDS` names, but for `range` on what is no power, which it drops without a word; it keeps that too when the ability has `pushes` | `hero_acts`, `companion_powers` | the World Forge call that drafts the tree. The panel shows a tree and edits none, so it gets the words only |
| a person's `moves` | beside `power_user` and `harm`: `lore_sections.py`'s list of a person's fields, `published_canon_projection.py`, `world_bundle.py` | `session_world_model`, checked against the list | `person_foe` | the author's document. World Forge doesn't write it |

`tactics` is read from a creature's definition today and copied into the fight, but no schema takes it from an author and publication doesn't write it: only names and traits decide. This closes that gap along the way.

**A row that has only a new field.** The editor's saving and reading back ask "is there any play in this row?" by a list of their own (`_plays` in `play_section_authoring.py`: stats, behaviour, loot, points, attacks, harm, powers). A creature of which an author set only `size` would be saved as one with no play, which is to say not at all. `world_play_sections.py` has a second `_plays`, by `_BESTIARY_PLAY`.
The first goes and both places use the second. That mends the same loss for `phases`, `no_escape` and `archetype`, which happens today. Scenario 39.

**World Forge's threats** get three optional words among the closed lists of `_threat_fields`: `fights_from` (its `moves`), `build` (`ordinary`, `large` or `huge`, its `size`) and `pace_word`. They keep these names on the creature's lore row, where `_CREATURE_CHOICES` puts them, and **are not called there what the play field is called**. The reason is what happens today: as soon as an author publishes play for one creature, `with_play_sections` takes every key in `_BESTIARY_PLAY` off the lore rows of *all* creatures, to put the published play in their place. A word of World Forge's under such a key is lost with it, for creatures the author never touched.
Under a name of its own it stays. `lore_choices` turns the three words into `moves`, `size` and `pace` (one table for the numbers), and both who use it get them: `bestiary_mechanics` at a launch, and `play_section_generation._bestiary` for the play it proposes. Each fills a field only where the author left it empty.
Four of the words World Forge gives today are lost in the same way: `archetype`, `behaviour`, `kind` (what the creature is) and `group` (how many come together). They are mended here, because `moves` has its default from the archetype, and one half of the four would be no easier to explain than all of them. They are carried as `creature_archetype`, `creature_behaviour`, `creature_kind` and `creature_company`; `lore_choices` reads the new name first and the old one after it, so worlds already published read as before.
Two readers take these words from the lore row themselves and get the same rule: `bestiary_mechanics` takes the play's `behaviour` only when the row itself has one, and asks the choice as well then; `power_checks._untouched` asks `kind_of(row)`, to know what a kind of harm does nothing to. Scenario 40.
A project whose threats were approved before this has none of the three words, and its creatures fight by their archetype. Nothing asks for them later: they come when that topic is generated again.

**The game master's creature call** gets the same three, under the names of the play fields, since what it makes is a whole row and no lore: in `TYPE_RULE`, in the `LISTS` of `design_context`, and in `designed_type`, whose loop over a fixed list of keys takes them in and whose `_choice` refuses a word that isn't on the list as it does for `behaviour`. `rpg.game_master.creatures` becomes version 2; the call that designs an area uses `TYPE_RULE` too, so its version goes up with it, and the golden files of both change.
Neither World Forge nor the game master offers `reach`, `tactics`, phases or anything a power leaves: those are an author's. Neither writes attacks, so
such a creature has a shot only by a word for a shooter in its name or role, or by the tag `ranged` (`ranged_foe`). When one of theirs is to keep away and has none, `lore_choices` and `designed_type` drop the word, and it fights by its archetype: a model's slip isn't worth refusing the creature for.

**An ability that only leaves something** is no ability at all by today's rules, in two places. `tree.py` demands `effect_ops` of every active ability that isn't a striking power: `leaves` or `pushes` will do instead. And `_ability_errors` works out from `effect_ops` whether a power harms and is aimed at a foe, so for one with only `leaves` it would find no harm, and nothing to aim: a hazard's kind of harm is asked for in `leaves.harm`, by the tree's own `harm_kinds`, and such a power needs no `shape`, no `carried_by` and no `rolls_with`, since it hits nobody as it is used. With no `carried_by` and no `effect_ops`, a `shape` or a `rolls_with` on it is refused, and the sentence says that a hazard's size goes into `leaves`. A `shape: burst` is easily written there by mistake, and by that word alone `aimed_at_a_foe` would take the power for an attack: paid for, rolled against somebody, and good for opening a fight. Its range is asked for as any power's is, and `told` gives it for the card: today it gives a reach only to what is aimed or mends.

**One that pushes** has to be a blow, or nobody is there to be pushed. Today a power strikes when it has a `carried_by`, and any other ability when harm is written on it; one with only `pushes` would be paid for and touch nobody. That is said in two places: `contract.strikes`, which the tree's checks ask, and `ability_use.in_fight`, which works it out again for itself and is what the fight, the price, the cards and the question "does this need a foe" all go by (`resolution.py`, `hero_acts.ability`, `offers.py`). `in_fight` takes it from `contract.strikes` from now on, so that there is one answer. So:

- **A power** with `pushes` must have a `carried_by`, and with it whatever is asked of any power that strikes (`rolls_with`, a shape, a range). One without is refused.
- **Any other ability** with `pushes` strikes: `contract.strikes` says yes for it with harm or without. It is a whole blow with what is in hand, the weapon's harm included, as an ability with harm is today; harm written on it adds to that, and it pushes when it hits. It costs what such a blow costs, needs a foe to aim at, and opens a fight like any other.
  One whose row says nothing of its reach goes by hand (`in_fight` gives it `melee`): nobody shoves with an arrow. With a bow in hand it is what any ability by hand is then. An author who wants a shot that throws its target back writes `range: ranged`. On such an ability `range` is one of these two words, and `_ability_errors` refuses anything else.
- **A creature's power** needs nothing more: all it does today is rolled against whoever it takes, and one with `pushes` is too, whatever else it has. `foe_powers.lands`, which asks for harm or a condition before a foe chooses a power, says yes for `pushes` as well when the target is no bigger than the foe and the fight has squares. A creature's attack is a blow anyway.
- An area pushes everyone it hits, each straight away from its middle, or from the striker for a line and for `around`. The farthest from there goes first, so nobody stands in another's way.

**What is refused, and how it is said.** A creature's faults are found by the schema or by `creature_findings`, so in the editor and at release. An imported world comes in with them, as with any other finding today, and can't be launched until they are mended (`certify_world_release` reports them as missing). What is found is a code in the form the editor takes apart, `play_section_<what>:<section>:<id>`.
An ability's faults are found when a tree is drafted and when it is adopted, and they are **sentences**, as every fault of a tree is: `draft_tree` sends them back to the drafting model to mend, and the panel prints them as they are (`RpgWorldProgressionPanel.tsx`). `_ability_errors` finds what can be told from the ability's row alone, and `tree_findings` what needs the canon beside it.

| A creature's: the code | When |
|---|---|
| the schema's own | a value outside its list or range. As today, a row that fails its schema is refused in the editor and left out of an import |
| `creature_keeps_away_without_a_shot` | `moves: keep_away` on a creature or a phase, and `ranged_foe` says no. Asked in `play_section_checks.creature_findings`, which joins a creature's lore to its play already and runs for a draft and at release. It looks only at rows with attacks or powers today (`named`), and this fault is commonest on one that has neither, so `named` takes in every row with `moves`, its own or a phase's. The play's own row holds only an id, so it can't know that "archer" stands in the name. And a row its own validator refuses isn't reported everywhere: `play_sections_document` leaves it out without a word |
| `creature_power_leaves_a_barrier` | a creature's power whose `leaves` is a barrier |
| `summon_unknown_creature`, `summon_summons` | a creature's power summons one the world hasn't got, or one that can summon |

| An ability's: the sentence says that | Found by |
|---|---|
| `leaves` stands on what is no power; its kind is outside the three; a hazard names no kind of harm; a power that leaves a barrier does something else as well; one that only leaves something has a `shape` or a `rolls_with`; an ability that is no power and pushes has a `range` other than `melee` or `ranged`; a power pushes and has no `carried_by`; a number is outside its range | `_ability_errors`. It returns at once for what is no power, so what concerns such an ability, the range of the number in `pushes` included, is asked in that branch |
| it summons a creature the world hasn't got, or one that can summon | `tree_findings`. The release gate for play sections (`play_section_release_findings`) is no place for it: it never sees the growth tree |

- **When the creature goes later.** The tree was sound when it was adopted, and then somebody takes the creature out of the world, or an imported world has a tree and no such creature. `tree_notes` says it, with two codes of its own among its `TREE_NOTES` (`play_section_ability_summons_nobody` and `play_section_ability_summons_a_summoner`, each with the section and the ability's id, as its others have); a note stops nothing. In play the power is marked in the hero's list as one that can't be used and why (`refused`, section 12), is refused before anything is paid, and is passed over when a companion or a foe chooses. Scenario 43.
- **What the drafting model is told.** `lore_digest` shows it the places, the people's roles and the creeds, and no creatures, so it couldn't name one. Step 8 gives the vocabulary `pushes` and `leaves` with a barrier and a hazard, and `range: ranged` for an ability that pushes and is no power (today it is told of `range` for powers only); step 9 adds the summoning and gives the digest the creatures by id and name. So `rpg.worlds_progression_tree.system` becomes version 8 with the one and version 9 with the other.
- **Words for the codes.** The editor shows a code it doesn't know as it stands. Each code above, the two notes among them, gets its sentence in `describeFinding` (`rpgPlaySectionFields.ts`), and a test goes through all of them.
- **Warned of:** a creature of size 3 that lives only in kinds of site whose rooms can't hold it. It is a note ("it can be published"), so it is named in `_view`'s `notes` and has a sentence as well.

**A world's bundle and its version.** An older Omnix refuses a bundle whose number it doesn't know, which is better than taking it in and dropping what it can't read. So `bundle_version` (`world_bundle.py`) asks for the new fields, each in the step that brings it, as it does for conduct and powers today:

| Asked for | Where |
|---|---|
| `moves`, `size`, `reach`, `pace`, `tactics` | a creature's row and its phases, in the canon and in the play sections drafted for the world |
| `fights_from`, `build`, `pace_word` | a creature's lore row |
| `creature_archetype`, `creature_behaviour`, `creature_kind`, `creature_company` | nowhere. Every world World Forge makes from now on has them, so asking would raise the number of each of them. An older Omnix would only lose the four words as it loses them today |
| `moves` | a person's row |
| `leaves`, `pushes` | a creature's powers and attacks, and the abilities of the growth tree. An ability with `leaves` is a power, and has the higher number already; one that is no power and pushes is found only so |

It looks in those rows, and not for the word anywhere: `size` and `pace` stand in many others. The number is 5 as long as no released Omnix reads 5 (version 0.2.0, of 2026-11-27, reads 1 and 2), and else the next one. Two tests: a world with only one of the fields asked for gets the number, for each of them, and one with none, or with only the four carried words, keeps the number it has. Scenario 42.

**The three shipped worlds** get their creatures' fields by hand, and each is made in its own way. Market Road is one file, `world.source.json`. Aurelia's creatures are in `play-sections.json`, written by `author_play_sections.py`; its parts, the checksum in `materialize.py` and the one in its README go with it. Vesper-9 has no bestiary among its play sections yet, so it gets one, and its `materialize.py` names the bundle's number itself. A running campaign keeps the world it was launched from, so it has the archetypes' habits and none of these.

### Cost per turn

| What | Today | Then |
|---|---|---|
| searches of ways as the hero's turn ends | one from the hero, and one for each foe that walks | none |
| for each one whose turn it is | none | one, if they walk at all; a second, over the ground without the people, only when the first finds no way |
| after each walk, push and entry | a search from the hero (`read`) | squares compared with squares; no search |
| for each one who keeps away, on its turn | none | from each square its search reached within what it can pay: a line of sight to its target, and that square's cover from it (`evaluate_cover`). The squares are taken in the order the line of section 6 ranks them by what costs nothing to know (distance, price), and the first that has sight settles line 3. At a pace of 9 to 11 points on open ground that is up to some 200 squares, so no more than the 40 best by distance and price are looked at |
| for one who shoots, once | a line of sight for the hero's shots | the same for whoever shoots |
| once a command, and when a barrier comes or goes | none | parting the ground into areas: one pass over its squares |
| the hero's marks on the grid (observing, not the turn) | one search | the same one, and for each square the hero can walk to, cover from each foe that shoots and is in sight |

So ten fighters who all walk cost ten searches, at worst twenty, on a grid of at most a few hundred squares, where six foes cost seven or more today. A big body's search asks for up to nine squares at each step, and one that must stoop is searched for once more. The turn already runs over its target (p95 about 184 to 204 ms against 150), so this has a budget of its own: no more than 5 ms added at p95 in a fight of
four against six, two of them of size 2, measured as step 2 is built and again after step 6. No statement to the database is added.

**If it is over budget,** everybody's own search, foe's, companion's and guard's, stops at what they can pay for in two turns. What lies beyond is read from a **field**: one search over the bare ground outward from the one, or the square, they are going for. It is kept for the command, everyone going there reads the
same one, and it is made again only when that one moves or a barrier comes or goes. A mover follows it as far as it is free, which is the way without people that section 4 has already. **For those who choose whom to go for, this changes a rule, and is written as one if it is needed.** For those who were told, it changes nothing but the way:

| Mover | Its goal inside the bound | Nothing inside the bound |
|---|---|---|
| A foe; a companion or a guard who chooses among the foes (`front`, `ranged` without sight of anyone, one without a role) | As sections 6 and 8 say | The one fewest squares away in a straight line, of those they aren't cut off from (section 3), with the same ties. They may start towards one who is nearer but longer to get to. They choose afresh each turn, so the fault ends as they come closer |
| `pack` | As section 6: it looks no further than its next turn | As above |
| A companion with somebody or somewhere to go: `guard`, `protector`, `follow`, `strike`, `flank`, a held square | As section 8 says | The same one or the same square: the bound never changes an order. They walk by its field |
| A companion told to use a power this turn | None of its own: the power is used from where they stand (section 8), and any walk after it is by the row of their role or order | – |
| One who mends somebody out of their power's range | A square it reaches from, within this turn's points (section 8) | Toward that same one, by the field |
| `keeps_back` | Only the squares they can walk to this turn, so the bound never touches them | – |

So the cost is ten short searches and one field for each goal that lies far off. Whoever can't get to their goal at all is known from the areas, before any search. Scenario 27.

## 14. Is it a better fight? Measuring it

`scripts/rpg_fight_players.py` and `scripts/rpg_points_sim.py` already play fights by habit of the player. They gain rooms first (open ground, a doorway, a corridor, scattered cover) and companions in every fight, played by the game as it is; that gives the figures to compare with. Squares for companions, and then the habits, come to them with the steps that build them, since the scripts play by the game's own rules and have none of their own.

| What is asked | Kept if |
|---|---|
| Do ordinary fights stay as hard as they are? | For the standard fights, the best habit wins as often as now, within 5 points in 100, at levels 1, 5 and 9, alone and with two companions |
| Does it matter that a flight draws a blow from everybody near, and that a front holds what is before them? | The standard fights with two companions stay in the same band. If flights are cut down too often, one blow is drawn and no more: the first of them who can |
| Does flanking by foes crush a lone hero? | The same band against three or four of a kind. If not, the cap tightens: one flanked blow a round against any one person |
| Does each habit have an answer? | Against each of the four, some way of playing other than standing and striking wins more often or at less cost of health, by at least a tenth |
| Do the answers differ? | No single way of playing is the best against all four. This is the edge note's own test, that different fights must call for different choices |
| Does `keep_away` drag on? | No more than a third more rounds than the same foe fighting by `press` |
| Does every fight end? | Each habit against each and against each role of a companion, in every room, a wall between them included: none lasts over 40 rounds, and no three rounds running pass without a blow, a shot or a power from anybody while both sides can get at each other |
| What are reach 2 and a quick pace worth? | The figure goes into `ecology.toughness`. Measured: none is needed (section 21) |
| What is a summoned creature worth, on the map and in text, where it draws some of the foes? | The hero who summons wins no more than 10 in 100 oftener than the same hero using a power that strikes for the same price. If not, it draws fewer foes in text, or its maker pays more. Measured: every third foe, not every second (section 21) |

Numbers in sections 6 to 12 are to begin from. The ones that fail are changed, and this note with them.

## 15. What the narrator and the screen are told

- The turn's record already has a line for each thing that happens. New ones, each said once as it begins: someone is flanked and by whom; a foe takes its stand and where; it leaves it; it steps away; it stoops; a companion couldn't get round, or couldn't get to the one they guard.
- The narrator gets these facts and no squares or numbers. Its claims are checked against them as today.
- **On the grid:** companions with their own mark, to choose for orders; a foe's body at its size; what each step costs and loses (points, early blows, cover, a guard left behind); locked squares and what lies on the ground.
- **On a foe's card,** its habit in words, once it has shown it: "keeps its distance", "holds the door". Before that the card doesn't say.
  - *Shown* is the first time the hero sees it do what only that habit does: take its place or go back to it (`hold`), take a square opposite another of its side (`surround`), step away or go for cover (`keep_away`), come on over open ground past the point where another would have stopped to shoot or hold, which is simply its first walk up to somebody (`press`). The rule that makes the walk writes `shown` on the row, and the record's line comes from the same place.
  - *Kept* for a creature by its kind, in the bestiary, for the rest of the campaign (Q-960): the next one of that kind has its habit on the card from the start, unless a phase or its author gave this one another. A person's is known for that fight only.

**Which answer carries it.** The map's observe answer (`map_observer_service._shown`, sent as `RpgObserveMapResponse`) owns everything that has a square. The turn's state (`rpgCombatState.ts`, the order of the fight) gets no squares, and only the habit's words for its card. No route is added; the observe request gains one optional field, `aiming`.

| Part of the answer | What it gains | Built by |
|---|---|---|
| `projection.actors` | companions and guards at the squares they fight from; every body's `footprint_width` and `footprint_height`, which `RpgGridActor` has already | `foes_on_grid`, widened to every participant with a square; `people_on_grid` leaves those out |
| `tactical.squares[*]` | beside `cell`, `cost`, `strikes`, `blows`: `cover` (none, half, full), `leaves_guard` (who would no longer be beside the hero), `harm` (of the hazards on the way) | `TacticalField.choices` |
| `tactical.party[*]` | `actor_id`, `cell`, and `may_hold`: the squares a click may send them to, by section 8's rule | the same |
| `tactical.ground[*]` | `id`, `kind`, `cells`, its health as a word, the rounds it has left | `grid_turn_summary` |
| `tactical.locked[*]` | as `gathering` today, for whoever aims | the same |
| `tactical.beside[*]` | the ids of the foes that have the hero in their reach (`reaches`) | the same |
| `tactical.powers[*]` | each power of the hero's that wants a square or reaches only so far, and each ability of theirs that mends another, power or not, that they can pay for now: `id`, `name`, its price, and what it wants: somebody, a square, or a square and a way to run | the same |
| `tactical.aim` | only when the request says `aiming: <power>`: the squares it may be put on; for each of them where there is anything to say, the squares it takes and the ids of the party it would catch; for a barrier both ways; for one that mends, the ids it reaches | the fight's own rules (`hero_acts.aimed`, section 12's for barriers) |

- **Only what the hero may know.** Every list is cut to the squares they see now, and `squares` and `may_hold` to those they have ever seen, as `choices` does today for its own. `locked` is cut like the rest: a cloud gathering round a corner shows the squares the hero sees of it. One of the party who is out of sight keeps their row in `tactical.party`, without `cell`, so they can be chosen from the order of the fight. A foe out of sight isn't told by a gap in what is marked: `may_hold` counts it as no obstacle, and so does the order (section 8).
- **A big body** is drawn when any of its squares is seen. `map_observer_service._with_foes` asks only for `actor.cell`, its upper left one, so an ogre halfway round a corner would strike unseen. Its other squares aren't told apart: the drawing shows the whole.
- **Names.** `grid_turn_summary.actor_names` names only the foes today; it names guards and summoned creatures too.
- **What gives a habit away.** The turn's state sends the browser each fighter's whole row (`player_view._with_fighter_looks` adds the look and takes nothing off), so `moves` would be there to read before the hero has seen anything. It takes these off every row, by one named list: what the squares say (`SQUARE_KEYS`), `cell`, `post`, `moves`, `tactics`, `size`, `reach`, `pace`, `shown`, `idle`, and `ground` from the fight itself. Of `preparing`, which holds the squares it is gathering over, it leaves only the power's name, which the card shows. The word for the card is added as `habit`, once it was shown in this fight or stands in the bestiary.
  A creature's page in the world's lore takes the whole of its row less its secrets and its powers (`published_canon_projection.py`), and that would tell it to whoever reads up on wolves before the first fight. The play fields, World Forge's words, the four that are carried from now on among them (`creature_archetype`, `creature_behaviour`, `creature_kind`, `creature_company`, section 13), and `phases` stay off the page, and `moves` off a person's. The same words have a second way onto it: when what World Forge wrote gives a page fewer than two sections, `world_forge_dossiers.py` prints the entity's fields it hasn't used as "Canon Details". It leaves out `fights_from`, `build` and `pace_word` there, and `archetype` and `fights_by`, from which the habit follows; it prints those two today. Scenario 41.
- **The bestiary's panel** shows the habit beside the weakness. `player_view._bestiary` lists its fields one by one, so `habit` is added there, in the contract and in `RpgNarrativeTabs.tsx`.
- **Beside whom.** The grid works out for itself which foes stand beside the hero (`adjacentActors`), to offer "Step clear", and the card asks `engaged_with`. With a reach of two both can be wrong, and differ. Both take the server's `reaches`.
- **Which body was clicked.** `actorAt` in `RpgTacticalGrid.tsx` compares `actor.cell` alone, so three of an ogre's four squares would be empty floor under the pointer. It asks the footprint, for a click, for the line under the pointer and for the keyboard.
- **Typed.** `tactical` is a bare `dict[str, Any]` in `route_contracts.py` today. It becomes a `TypedDict` (`RpgGridTacticalBody`) in this change, the web's contracts are generated from it, and `rpgTacticalGridModel.ts` takes its types from there instead of its own copy.
- **The hold order** goes the way a companion's order goes from a card today: a turn whose reading is already filled in (`order`, the companion, and the slot `square` that `ReadingSlots` has for a burst), read by nobody. It isn't a move of the tactical routes. So its answer is a turn's, and the grid observes again after it.
- **What the model may fill.** `square` is a card's own and never read, which today only its comment says: `_slots` in `session/turn/intent.py` checks the form of a slot and would take one the model wrote. It drops `square` and `turned` from a model's answer. From words there is only `place`, one of the keys of section 8, and code turns it into a square. `place` changes what the intent prompt says, so its version, its golden and the intent gate come with step 3.
- **A drawn room** (`_grid_standing` in `rpg_map_routes.py`) draws the same people from the same rows, whoever is a participant from their `cell`. Today it calls every participant it sees a foe, which was true as long as only foes had squares. It parts them by `side`, and `GridStanding` gets a second list for the hero's own, drawn with the companions' mark.

**Choosing a companion on the grid.** A click on one of the party, or Enter with the cursor on them, chooses them: they are marked, their name stands above the grid with what they may be told, and the squares of `may_hold` are marked. While one is chosen, a click or Enter on such a square sends "hold here", and the hero's own ways of walking (a double click, Enter on a square, "Move here") are off, so no click can mean two things. Beside it stand "Follow me", "Guard me" and, for each foe in sight, "Go round". Escape, the same companion again or "Done" lets go of them, and so does the end of the turn.

- One who is out of the hero's sight isn't on the grid. The order of the fight lists everybody, and choosing their name there does the same, with the squares the hero knows.
- `fight_cards._moves` offers guarding and flanking only for the first companion. The cards stay as few as they are; the others get their orders from the grid, the order of the fight or words.
- The grid in the map's window (`RpgMapDialog.tsx`) has nothing to send a turn with. It shows all of this and orders nothing, as it moves nobody today.

**Aiming on the grid.** The cards for the hero's powers stay as they are: at most three, each with the aim that does most. `ways_to_aim` finds no aim for a power that only leaves a barrier or a hazard, since it is aimed at nobody, so its card carries none: with a grid it opens step 1 below for that power, and where the player has no grid before them (the drawn room, words) the same card uses it at the default place of section 12, a hazard on the nearest foe in its range and sight. One that summons needs no aim.
For any other aim the grid has "Use a power" with `tactical.powers`. That list and `aim` need the hero's abilities and what they can pay, and those are in the campaign's state and not in the simulation's, which is all `grid_turn_summary` is given today; it gets the document, as `_campaign_turn` has it.

1. Choosing one asks for the map again with `aiming`, and the grid marks where it may go. For a power that mends these are the people it reaches.
2. The cursor on a square shows what it would take: the squares, the foes on them, and by name whoever of the party stands there. A barrier shows its squares, and a button and the key R turn it.
3. A click or Enter picks the square, and "Use it here" sends it: a turn with a filled-in reading as above (the family `ability`, the power, and the target, or `square` and `turned`). If it catches one of the party, the answer is the question of section 11.
4. Escape or "Cancel" ends it, and nothing was spent. Walking and choosing companions are off while it lasts.

What is marked is worked out by the rule that carries the power out, so what the grid shows is what happens. It is asked for only for the one power being aimed, and not after every turn: for all of them at once it would be thousands of squares. A request for a power the hero hasn't got, or can't pay for, answers without `aim`.

## 16. With the other plans

| Plan | What it means there |
|---|---|
| edge-reactions-and-sustain.md | Items 2 and 3 are built here, and pushing of item 4. Its rule for a foe whose target is a companion (3.3) is replaced by sections 3 to 5 |
| action-points.md | Prices stay. "No one walks again after striking" stays: nobody here does. The walks worked out beforehand go |
| powers.md | Sections 4 and 7 as section 11 says; three new things a power can leave |
| party.md | `stay` means something in a fight; `guard` and `flank` ask for squares |
| enemies.md | Four fields on a creature; phases that change its way of fighting |
| crime-and-law.md | Whoever comes to a fight at an alarm gets a square as any later comer does |
| stealth-and-intrigue.md | An opening on foes who saw nothing (its section 10) comes before squares are given, and is unchanged by them |
| building-and-places.md | None |

## 17. Build order

| Step | What | Needs | Model gate |
|---|---|---|---|
| 1 | The simulation learns rooms and companions, played by the game as it is today, and gives the figures to compare with. Squares and habits come to it with the steps that build them (section 14) | | |
| 2 | Squares for everybody and the mark on the fight; `engaged` from squares; each walks at their own turn; walking away; the road's guards take their turns by section 3. Every foe and guard presses | 1 | |
| 3 | Companions by role and order; mending within range; falling back; guarding and flanking from squares, for the party and the hero. One who is `ranged` shoots from where they stand and doesn't walk yet. On the grid: choosing a companion, holding a square, and aiming for a power that mends | 2 | intent (`stay` with a place) |
| 4 | Sight and cover for everybody; creatures with blows and shots | 2 | |
| 5 | Habits, `keep_away` for companions among them; tactics by squares, foes' flanking, bosses' phases; the card | 3, 4 | narration |
| 6 | Size, reach and pace; stooping; the fields of a creature, a phase and a person in the editor, World Forge and the game master's call; the bundle's version; the three shipped worlds | 5 | Forge, the game master's creatures |
| 7 | Areas by squares for everybody; aiming one on the grid; the question before it catches one of the party | 3 | |
| 8 | Pushing, barriers and hazards, with their fields in the editor and the growth tree, their part of the bundle's version, and turning a barrier on the grid | 6, 7 | narration, the growth tree |
| 9 | Summoned creatures, with the same for theirs, and the creatures in what the tree's model is told | 6 | narration, the growth tree |

Each step ends with the simulation's bands of section 14, the RPG unit suites, the playthrough and the published-world golden, whose differences are explained. **And each has its part of the web side**, which ends with the contracts generated anew (`npm --prefix web run api:generate`, then `api:check`), the web tests and the build:

| Step | On the web side |
|---|---|
| 2 | `RpgGridTacticalBody` typed; `rpgTacticalGrid.fixture.json` with companions and guards; `beside` from the server; the drawn room's two sides; the squares taken off the turn's state |
| 3 | A companion chosen by click, by keyboard and from the order of the fight; hold, follow, guard; `aiming` for a power that mends |
| 4 | The cover each square gives |
| 5 | The habit on the card and in the bestiary's panel; that it can't be read before it is shown |
| 6 | Bodies of more squares; the editor's fields and the words for the codes |
| 7 | Aiming a burst |
| 8 | What lies on the ground; a barrier and its turning; the editor's `leaves` and `pushes`; what the ability's card tells of them; `refused` in the hero's list of abilities |
| 9 | A summoned creature's mark; an ability whose creature is missing, in the hero's list |

Step 5 brings `moves` into the fight from the archetype alone. What an author, World Forge or the game master writes comes with step 6, which is why the bundle's version and the three worlds are there.

**Playthrough scenarios**

1. A fight with two companions and two of a caravan's guards on a map: each has a square of their own, no two the same, and none is also drawn among the place's people. A foe across the room from the guards strikes neither until it has walked there.
2. A foe goes for a companion six squares off: it walks, takes two turns, and isn't beside them before it is.
3. Three wolves, a hero and a companion apart, the companion with a wall along one side of her: the pack goes for her, and two stand on opposite sides of her along the wall. One of those falls and the hero steps into its square: no two squares opposite each other are left, and no blow has the edge. In a second run, in the open, the hero beside her closes one pair of four, and a blow from another pair has it.
4. A companion told to flank with a wall behind the foe: goes beside it, has no edge, and the turn says so.
5. A guard two squares from the hero doesn't take the blow; next turn, beside them, does.
6. Two soldiers hold a door with their captain behind. The party didn't see them first, and the hero opened with a shot: on the map both stand in the door with nobody beside them, though the text turn had them engaged, and no free blow was drawn. Nobody goes near: on their third turn they come. In another run they are shot at: they come on their next. In a third the hero opened with a sword at one of them: that one stands beside the hero and
   has that square for its place, and the other is in the door. In a fourth they are the watch come to arrest the hero: they press.
7. A sniper with one of the party beside her steps away, takes a free blow and shoots; next turn she stays; with two beside her she doesn't step away.
8. The hero behind crates is shot at: the record shows the cover. Out of sight, the shooter walks. With a pond between them and nothing else, the hero has no cover.
9. A creature of size 2 at a door one square wide, coming at it slantwise: it stoops onto the same square every time the fight is played, is struck with an edge, and stands up on the other side where there is room. Beyond the door it strikes someone two squares off, who shoots back without the disadvantage; when they step from two squares to three, it has its blow.
10. A corridor one square wide: the hero walks through a companion, and a foe can't.
11. An area of the hero's with a companion in it: the grid asks; refused, nothing is paid; confirmed, she takes half.
12. A foe called in the middle of a fight, and no square free: it waits, and comes when one is.
13. A fight on the map open since before the change, with a companion, a creature that holds and one that shoots: the upgrade gives the foes their habits and leaves their squares; the companion has a square when the next turn begins; the holder's place is where it stood; nobody loses a turn. Upgrading twice changes nothing more.
14. The map can't be had any longer, with a barrier up and a summoned creature about: every fighter's square and the barrier go, the creature stays, and the fight goes on in text.
15. A fight without a map: the same rolls and the same end as before this plan. A power that leaves a hazard is refused there and costs nothing; one that strikes and pushes strikes; one that summons summons, and every third foe goes for what was summoned.
16. A barrier of 10 health in a corridor, made in round 2: struck for 6 and then 5 it is gone; in another run left alone it is gone as round 5 begins, though its maker fell in round 3. A foe that can't get out of a fire without leaving the hero's reach stands in it through two of its turns: it is harmed twice, and not a third time when it is pushed about inside it.
17. The last foe but its servant falls: the servant is gone and the fight is won.
18. The hero opens a fight on the map with a sword blow at somebody right beside them: they stand where they stood. At somebody four squares off: they are walked up to them, once.
19. A fight leaves the map with a holder at its door, two of the party on opposite sides of a foe, and an ogre stooping: no row has a square or anything the squares gave, nobody has the edge for flanking or stooping, and the text rules go on from who was beside whom. At the end of each later turn it is still in text, and the hero is walked nowhere.
20. A creature is summoned for the hero in the turn that opens the fight: at its end the companions have their squares and it stands nearest the one who called it. With no square free it waits, isn't struck, and comes when one is.
21. Two archers, one of them a companion, with a wall between: within five rounds one of them has shot.
22. A companion is told to hold a square. One that somebody stands on, a wall, one out of the map and one across a chasm are each refused with their own reason, at no cost, and her order before stays. A free one six squares off takes her two turns. A bystander steps onto it first: she stops beside it, and takes it when it is free.
    The fight ends: she is with the party, not waiting there.
23. A companion who shoots, with one foe beside her and another companion beside her too: she steps away from the foe, takes its blow and shoots. With two foes beside her she stays.
24. One creature, one boss's phase, one person and one ability, each with every new field, go from a bundle to a fight and back through the editor with nothing lost. `keep_away` without a shot is refused by its code, in the draft's findings and at release, and the creature's other fields are still there. An archer known only by the name in the lore passes. A creature said to spit, whose archetype is `ranged` for that and who has no attack of the kind, presses. A phase that gives only `moves` leaves the creature's tactics and pace as they were.
25. A creature of size 2 half inside a burst: harmed once. A foe behind a barrier across the only door is cut off as the barrier goes up, and isn't as it falls.
26. A companion holding a square is told to strike a foe she can't reach from it. She leaves the square for that turn and strikes; the turn after she goes back to it, with nobody saying so. Told to use a power that strikes, she uses it from the square or not at all. With the hero badly hurt out of her power's range she stays and strikes; told to mend the hero, she leaves the square, mends, and goes back the turn after.
27. With the bound of section 13 in force, a companion is told to guard somebody ten turns' walk off, behind a U of walls that opens the other way: she goes round and gets there, and never changes to another. A foe as far from everybody picks the nearest in a straight line that it isn't cut off from, and picks again next turn. One whose mending power is for somebody out of its range goes toward them. A companion told to use a power by hand on a foe that isn't in her reach is refused when the order is given, and it costs nothing; if the foe steps away between the order and her turn, the order lapses, the turn says so, and she does what her role would.
28. A hero alone, two rats, room on the map for one: the hero fells the one with a square and has points left. The fight stays on the map, the hero is walked nowhere, and the other rat comes to stand on it as its turn comes. With no room even then, the fight leaves the map at the end of the turn.
29. A caravan's guard with a bow, one with a sword, and a creature the hero summoned that has two named blows and a power: the first shoots from where they stand, the second walks up to the nearest foe and strikes, the third uses its power against a foe and strikes with a named blow. The guards have the calling of a guard and hold no place. The same guards in a text fight: the same rolls as before this plan.
30. The hero is at a third of their health and a companion who can mend by hand stands four squares off with nobody beside her: she walks to the hero and mends in the same turn. With a foe beside her she stays and strikes. Ten squares off she comes as far as she can. Told to mend somebody two turns' walk off, she mends them on the second with no second order, and the power is paid for then. If the fight ends while she is on her way, or she is silenced, or told to strike somebody on the second turn, the order is gone; in the next fight she mends nobody by it. The same when the order named nobody and is kept once: told on the next turn to strike the wolf, she strikes it and doesn't walk on to mend. The hero's own mending of a companion out of its range or behind a wall is refused and costs nothing; of themselves it never is.
31. The hero defends a companion three squares away: they walk there, and the next blow at her falls on the hero. One twelve squares away isn't offered, and asked for in words it is refused at no cost. Then the party falls back together: the companion in front has walked away from the foe when the foes' turns come, and hasn't walked back; the turn after, she goes at it again.
32. A finale nobody can break away from. The hero puts a barrier across the only door between them and the boss: breaking away is still refused. A chasm drawn on the map lies between them: it isn't, though the boss can get to a companion.
33. A front with a wolf beside her, while another wolf goes for the hero across the room: she strikes the one beside her. Told to strike the other, she leaves, takes a blow, and strikes it. A protector whose ward is attacked goes to them past one foe, and not past two. A wolf whose nerve breaks between the hero and two companions takes up to three blows before it is gone.
34. A foe that can summon and set a floor on fire, against a hero with a companion beside one of the foe's own: it summons on its first turn and not again while its servant stands; it sets no fire where the fire would catch its own, and does when the companion stands clear. A companion who can raise a barrier never does so by herself; told to shield the hero, she puts it across the way to the nearest foe.
35. The party falls back while a foe prepares a power that bursts around the hero: a companion who couldn't get out of its squares is caught, one who could isn't.
36. The hero knows how a kind fights, and beats another of it, whose weakness they find: the note still says how it fights.
37. A barrier of 2 put in a doorway one square wide is one square, and shuts it. In a passage two wide it fills both squares, whichever is its middle; in the open with somebody standing to its right, it grows to the left. A companion told to shield the hero, with a foe already beside the hero, is refused at no cost, and is told why. With the foe six squares off to the east behind a wall, and the way to it leading south through a passage two wide, the barrier runs across the passage and shuts it.
38. A fire is laid on the square of a companion with nobody beside her: she is harmed once, steps out on her turn and strikes from beside it. With a foe beside her whose reach she would leave, or told to hold that square, she stays. A foe does the same. A fire of the hero's own on a square where one of the party stands is asked about first.
39. An author gives one creature only `size: 2` and another only `moves: hold`, saves, opens the editor again and publishes: both are there each time and stand so in a fight. The same for one with only `phases`.
40. A world made by World Forge, with wolves that `surround` and come in packs, and an ogre said to be large. The author changes the loot of a rat and publishes: the wolves still surround, the ogre still has four squares, and each has the archetype, the behaviour, the kind and the company World Forge gave it. A growth tree adopted after that is checked against the same kinds as before. The author then writes `size: 1` for the ogre, and one square it is.
41. Before the hero has met a sniper: neither the turn's state nor the page about snipers has a word of how one fights. The same in a world made by World Forge, for a creature whose page has a single section. In the fight, once it has stepped away, the card and the bestiary say so. The browser is sent no square of a foe out of sight, by any answer.
42. A world in which one creature has only `pace: quick` is exported: the bundle has the higher number and an older reader refuses it. The same world without that has the number it has today. Brought in again, the creature is quick.
43. A growth tree with a power that summons a wolf: with no wolf in the world it is refused when it is drafted and when it is adopted. Adopted while there was one, and the wolf taken out after: a note says so, the world can still be launched, and in play the power is marked with the reason and costs nothing.
44. The player chooses the second of three companions on the grid and clicks a square: she is told to hold it, the hero doesn't walk, and after Escape a double click walks the hero again. All of it once more by keyboard, and for one who is behind a wall, from the order of the fight. "Mira, hold the moon" has her hold where she stands, and the turn says so.
45. A burst is aimed at a square by hand where it catches two foes and Mira: the grid names her before it is sent, the turn asks, the answer sends it, and she takes half. Moved one square on it catches nobody of hers and nothing is asked. A barrier is turned, and stands as it was shown. A model's answer with a `square` in it is read as if it had none.
46. An ogre is clicked on the lowest right of its four squares: the ogre is chosen. It is two squares from the hero, with nobody beside them: the grid and the card both offer "Step clear".
47. With no fight on, the hero uses a power that lays a fire, then one that summons a wolf, then the first again with a foe named: each is refused with its reason, nothing is paid, no cooldown runs and no fight begins, and the list of abilities shows the same reason. In a fight on a map both work, and the list shows none. A companion who is a guard may learn a wall and not the fire; a scholar both.
48. "Shove", an ability that is no power and has only `pushes: 2`: it is rolled like a blow with the weapon in hand, does that blow's harm and moves the foe two squares when it hits, does neither when it misses, a foe's guard takes it for the one it guards, and no second ability that strikes is to be had that turn. With a bow in hand it reaches only a foe beside the hero and takes no arrow. Used on somebody with no fight on, it opens one with a plain blow and moves nobody; with nobody named it is refused and costs nothing. In a text fight it is a plain blow. Drafted with `range: ranged`, it keeps that through the draft and the adoption, and is a shot that pushes and takes its arrow. A power that leaves a fire and has a `shape` as well is sent back to be mended. A power with `pushes` and no `carried_by` is refused when the tree is drafted, with a sentence the drafting model gets back.

## 18. Out of scope

- Fights with more than one group on each side, and battles (politics.md).
- Heights, climbing and flying. A flying creature walks as today.
- Facing. Flanking is by opposite squares; nobody has to turn round.
- Darting in, striking and leaving again in one turn: action-points.md lets nobody walk after striking.
- Bystanders who run, or join in.
- Hazards an author has laid in a room as ground of the fight. Those stay the check they are today. `ground` could carry them later.
- Squares for fights that have no map.

## 19. Questions for the owner

The owner decided all of them on 2026-12-22, as recommended. The last five came out of a review, after the others were decided.

| Q | Question | Recommendation, taken |
|---|---|---|
| Q-929 | **Does every companion get a square and walk by themselves**, with orders to direct them, rather than being moved by the player like a second hero? | Yes. Moving each by hand would make every turn as long as the party is large. "Hold here" with a click gives the control that matters |
| Q-930 | **Does flanking by foes give them the same edge** the party has? | Yes, with the cap of section 7, and only if the measured fights stay in their band. It is what makes being surrounded matter |
| Q-931 | **Does a guard have to stand beside the one they guard**? | Yes, on the map |
| Q-932 | **Are a creature's four habits** `press`, `surround`, `hold` and `keep_away`, with a default from its archetype? | Yes. Four that a player can tell apart are better than many |
| Q-933 | **Do cover and sight count for foes' shots** too? | Yes. Without it there is no reason for the hero to use cover |
| Q-934 | **Do the hero's own areas catch companions** who stand in them, after the grid has asked? | Yes: the same rules for everyone, and the player sees it first. The other choice is that the party is always spared, and then areas need no thought |
| Q-935 | **Size, reach and pace**, written by the author and never guessed from a name? | Yes. The starter worlds get theirs by hand |
| Q-936 | **Do running campaigns get the new habits at once**, from the archetypes their creatures already have? | Yes. Keeping two ways of fighting apart by campaign would have to be kept up for good |
| Q-937 | **Barriers, hazards, pushing and summoned creatures** as the last steps of this plan, rather than a plan of their own? | Yes. They need little more than what the steps before them build, and no other plan has them |
| Q-938 | **Does a foe's card name its habit** only after it has shown it? | Yes. Finding it out is part of the fight, and forgetting it isn't |

| Q | Question | Recommendation, taken |
|---|---|---|
| Q-958 | **Can a barrier the hero puts up be the way out of a fight that has no escape?** | No. Only the ground as it was drawn counts. Else one cheap power ends every finale |
| Q-959 | **Do the watch and bounty hunters who come for the hero hold a place,** as guards do where they are posted? | No: they came to take the hero, so they press. A guard the hero goes at where they stand holds |
| Q-960 | **How long does the hero remember how a kind of creature fights?** | For the rest of the campaign, by kind, in the bestiary, beside the weakness they found. A person's way is known for that fight only |
| Q-961 | **Do foes and companions put up barriers by themselves?** | No: the hero does, and a companion when told to. Where a wall belongs is a plan for the next few turns, and a rule that guesses it would mostly be in the party's way. Hazards and summoned creatures they use by a short table |
| Q-962 | **Does one who mends leave the square she was told to hold, or the one she was told to guard, when somebody is badly hurt out of her reach?** | Not by herself. Told to mend them, she goes, and comes back. An order that she sets aside by her own judgement is one the player can't rely on |

## 20. The test of success

A player who has fought wolves, soldiers in a doorway and a sniper tells the three fights apart by what they themselves did: kept together, drew them out, went from cover to cover. And with the companions' names
taken off the screen, they could still say who guarded whom, by where they stood.

## 21. What the build settled

Written step by step as each was built, in the order of section 16.

**Step 1, the game as it was.** `scripts/rpg_tactics_sim.py` plays the standard fights (levels 1, 5 and 9; one foe and three against the hero alone, two and four against the hero with two companions) in four rooms by
six ways of playing, 60 times each, and keeps the best way's figures in `scripts/rpg_tactics_baseline.json`. The best way won, on average over the four sizes of fight:

| Level | Open ground | Doorway | Corridor | Cover | Rounds |
|---|---|---|---|---|---|
| 1 | 0.97 | 0.97 | 0.97 | 0.97 | 6 |
| 5 | 0.90 | 0.90 | 0.90 | 0.91 | 12 |
| 9 | 0.54 | 0.54 | 0.54 | 0.55 | 16 |

The room made no difference, which is the plan's point. Standing and striking was the best way in 24 of the 48 fights, letting them come in 17, shooting in 6.

**Step 2, a square for everybody.** Document version 73 on that branch, 76 since the merge. A row says whose square it holds by `cell`; a companion's row has the side `party`, a road guard's `ally`. Two fights that were under way in text at the upgrade go on in text: a
fight comes onto the map when it begins or when the hero's next command finds the ground (section 3).

**Step 3, companions on the map.** What the note left open, and what was taken:

- A **run** (twice the points) is only for a whole turn's walk, as for the hero: whoever has done anything before it walks on what is left. The walk back to a post costs the turn's points, and a walk to mend somebody may be a run.
- A companion **sent at a foe** still mends one who is badly hurt within reach first, as in a text fight.
- The words that send a companion to a square name it only through choices the engine gives to the reading: beside somebody, by a way out, in a part of the place. The engine picks the square. Intent prompt version 43.
- **On the grid** a companion is chosen from their square or from the list "Who is here", which also holds those out of sight. They stay chosen after an order until Escape, a second pick of them, Done or the end of the turn, so that a
  double click can't walk the hero.
- A foe's square of one who strikes by hand is marked (`struck_by_hand`) until its own next turn, for the edge of standing opposite, which is had once a turn.

**The cost,** a hero and three companions against six on 30 by 22 squares, the command that ends the hero's turn, in ms:

| Room | Before: middle, p95 | After step 3: middle, p95 |
|---|---|---|
| Open | 26.2, 31.4 | 29.9, 36.6 |
| Doorway | 25.4, 29.1 | 29.8, 35.9 |
| Cover | 26.6, 33.8 | 29.3, 34.0 |

About 4 ms at p95 over the three rooms, inside the 5 ms allowed; the companions' and foes' own searches are most of it. Measured again after step 6.

**Step 4, sight and cover.** What the note left open, and what was taken:

- A square the grid offers the hero is marked with the worst cover it gives: nothing is marked where no foe shoots, and a square no shooter sees is marked as full cover.
- A foe's shot is let off by cover as a companion's is, one rule for both (`rules/combat/shooting.py`). A power that goes as shots do counts cover from where the one who casts stands.
- A creature with both blows and shots that walks to get somebody in sight and ends beside someone uses its blows, on whoever its tactics choose among those beside it.

**Step 5, habits.** What the note left open, and what was taken:

- A creature's public page says nothing of how it fights: everything `BESTIARY_PLAY` adds is hidden there, its archetype and behaviour included. What the hero has seen of it is told in words on its card in the fight and in the hero's own bestiary.
- `tactics` is one word, never a list.
- **Do fights stay as hard as they were?** (`scripts/rpg_tactics_sim.py bands`, 48 fights in each of the four rooms, measured again after step 9.) Won with the best way of playing, and in brackets before the plan:

| Level | Alone, one foe | Alone, three | With two, against two | With two, against four |
|---|---|---|---|---|
| 1 | 0.98 (0.97) | 0.98 (0.98) | 1.00 (0.97) | 0.98 (0.97) |
| 5 | 0.83 (0.85) | 0.95 (0.95) | 0.84 (0.86) | 0.91 (0.93) |
| 9 | 0.33 (0.35) | 0.77 (0.78) | 0.43 (0.44) | **0.49 (0.60)** |

- **`nearest` was changed for this** (section 6). As it was first written, a foe went for whoever a square's difference made the nearest. Companions stood nowhere before the plan and couldn't be singled out; now the one in front was met by several at once and fell early, and the party dealt less from then on. With two companions
  against four the hero won 0.80 instead of 0.91 at level 5, and 0.35 instead of 0.56 at level 9 (80 fights a room). Now a foe that nobody holds goes for the hero. Tried as well, and no better than chance: no flanking for foes, companions kept near the hero, companions striking the hero's target or the most hurt.
- **A finding for the owner: one of the twelve standard fights is still out of the band,** with two companions against four at level 9: 0.46 to 0.49, by the number of fights played, where it was 0.56 to 0.60. The corridor does most of it (0.35 to 0.39, the other rooms 0.48 to 0.54): there the companions can fill the squares in front of the foes, and the hero waits behind them.
  A companion's health at level 9 is 32 and the hero's 78. `MEMBER_HP_PER_LEVEL` (party.md, 5) is the lever, and it would change the fights in text too, so it is left as it is.
- **What is playing well worth in that fight?** (`scripts/rpg_tactics_sim.py skill`, asked by the owner after the build; 40 fights in each of the four rooms, the best of four ways of moving in each room.) The six ways of playing behind the 0.49 use nothing but blows and steps. "Plain" here is 0.64, because one of its four ways is to fight from the narrowest place near, which the comparison with the game before the plan leaves out.

| What the hero does beside their blows | Won | Health left | Won in the corridor |
|---|---|---|---|
| Nothing (plain) | 0.64 | 0.20 | 0.40 |
| Strikes the most hurt foe in reach | 0.65 | 0.21 | 0.47 |
| The same, and sends the companions at that foe | 0.71 | 0.17 | 0.55 |
| The same, and sends the companions round it | 0.72 | 0.15 | 0.78 |
| Has the companions guard them (before the change below: 0.32, 0.18, 0.30) | 0.73 | 0.41 | 0.75 |
| Uses powers (Champion, Second Wind, Cleave, Power Strike) | 0.82 | 0.46 | 0.65 |
| Drinks up to three common healing potions, below half health | 0.83 | 0.42 | 0.72 |
| Target, companions at it, powers and potions together | 0.97 | 0.64 | 0.93 |
| Nothing, with a real campaign's health (148, not 78) | 0.86 | 0.38 | 0.75 |
| Everything, with a real campaign's health | 1.00 | 0.66 | 1.00 |

  - A figure is good to about 0.07 either way, and in the corridor alone to about 0.15. So striking the most hurt foe shows no gain, and what the two orders add over all the rooms is not certain; what going round adds in the corridor is.
  - **The scripts' hero is weaker than a player's.** They have 30 health at level 1, where a new campaign's hero has about 100 (`session/new_game.STARTING_BUILDS`), so the figures of these scripts say how one version of the game compares with another, not how often a player wins.
  - **For the owner:** no companion health needs to change for this fight. No number of theirs was changed.
  - **Guarding was changed after this measurement,** by the owner's decision (section 7). It had halved the fights won, 0.32 against 0.64. The companions deal about two thirds of the party's damage, and a guard took every blow meant for the hero, without limit: they fell in round 6 instead of round 12. Beside the hero they often had no foe in reach either. Now a guard takes one blow in a round, with +4 defence against it, and picks a square from which they reach a foe. By how the hero moves, over the four rooms:

| How the hero moves | No guards | Guards, before | Guards, now |
|---|---|---|---|
| Lets them come | 0.54 | 0.22 | 0.73 |
| Stands and strikes | 0.41 | 0.29 | 0.41 |
| Stands and shoots | 0.44 | 0.21 | 0.38 |
| Keeps the narrowest place | 0.59 | 0.32 | 0.29 |

  - So the order is now good for a hero who waits for the foes, and costs nothing certain for one who stands and strikes or shoots. It is still a poor one for a hero who holds a narrow place: there a companion beside the hero often has no foe in reach.
- The players of the scripts now defend when they can't get at anybody. Before, a hero behind their own companions in a corridor waited for ever, and the script counted the fight as lost.

**Step 6, size, reach and pace.** What the note left open, and what was taken:

- A row says `size`, `reach` and `pace` only when they are not the usual ones. A companion's reach is worked out again from their weapon with each command; a person among the foes has no known weapon, and a reach of 1.
- One that is pinned doesn't stand up. One that stands up turns to the target chosen for that turn.
- The map draws the whole body, and any of its squares can be clicked.
- What a creature is comes from its author, else from World Forge's word, else from its lore's tags. The check for untouched creatures of a world (`power_checks._untouched`) reads its traits as a launch does.
- The kinds of site too narrow for size 3 are the cellar and the sewer only: every other plan has room for three by three.
- What makes a bundle need the higher number is in `genesis/worlds/fight_checks.py`.
- Of the shipped worlds, five creatures of Aurelia, six of Vesper-9 and those of Market Road got their fields. They are Claude's, and wait for the owner's review; each world's README names them.

**What reach and pace are worth** (levels 5 and 9, three foes against the hero alone and with two companions, open ground and cover, all six ways of playing, 16 times each). The hero won:

| The foes as they are | A tenth more health | A quarter more | Reach 2 | Quick | Slow | Size 2 |
|---|---|---|---|---|---|---|
| 0.56 | 0.54 | 0.50 | 0.61 | 0.58 | 0.58 | 0.58 |

None of the four makes the foe harder by as much as a tenth more health does. `ecology.toughness` stays as it is.

**Does each habit have an answer?** (level 5, 24 times each; won, and the health left. Measured before the change of `nearest`, which touches only the fights with companions.) Two players that use the ground were added for this: they go to the narrowest place near and fight from there.

| Against | Stand and strike | The other way that does best |
|---|---|---|
| `press` | 0.81, 0.55 | let them come: 0.85, 0.59; alone in the narrowest place 1.00, 0.75 against 0.96, 0.71 |
| `surround` | 0.83, 0.50 | alone in the narrowest place: 1.00, 0.75 against 0.96, 0.64 |
| `hold` | 0.81, 0.54 | stand and shoot: 0.90, 0.49 |
| `keep_away` | 0.96, 0.55 | stand and shoot: 0.98, 0.60; whoever waits for them in a corner loses (0.09) |

- The answers differ, and no way of playing is the best against all four: a corner is the best a lone hero can do against a pack and the worst against those who keep away.
- The tenth asked for in section 14 is reached against `surround` alone (0.11 of the hero's health) and nearly against `hold` (0.09 more fights won). Against the other two standing and striking is still about as good. **A finding for the owner,** with no number changed: the scripts play one way from start to end, and don't change it as a player does.
- `keep_away` takes 9.6 rounds where the same foe pressing takes 10.0. No fight is without an end: where both sides can get at each other the longest was 41 rounds, against `hold` by a hero who steps clear every other turn, and that one was a round over the 40.

**The cost, measured again,** both versions in turn on the same machine, in ms (middle, p95):

| | Before the plan | After step 6, not mended | After step 6 | The same with two foes of size 2 |
|---|---|---|---|---|
| Open ground | 27, 34 | p95 about 8 over the one before | 17.5, 26.5 | 18, 27 |

It had gone over the 5 ms, and searching was the least of it. Most went into working out worn gear and the points of a level again for every blow, and into copying the fight's record at every turn of the others. All three are mended (`worn_snapshots`, `budgets.derived`, `others.advance`), and a turn is quicker than before the plan. So the searches
of section 13 need no bound, and there is no scenario 27.

**Step 7, areas.** What the note left open, and what was taken:

- One of the user's own side never takes the whole of an area: half, on its middle square too, since it is never aimed at them.
- Guards who fight beside the hero are asked about like companions. If somebody else of theirs stands in it by the time the turn runs, it asks again, and names everybody in it.
- An area that is **laid** as the fight gets its squares isn't looked at for the foe's fellows, since it began before there were any.
- Foes don't keep out of squares that somebody on the hero's side has locked, as nobody tells them, and the hero may walk into any. Those who come late (section 3) enter wherever their way ends, locked or not.
- "Told to stay" is an order to hold a square, to guard somebody or to stay by them. Whoever holds to it is caught.
- The grid's "Use a power" also aims a power at one foe and a line. A power around the hero stays with the cards, since there is nothing to choose. A square is offered only if it catches a foe the hero sees; whoever they don't see isn't given away by it.
- Where the cards propose an area, each of the hero's own in it counts as two foes missed.
- **A mistake found on the way:** the card "Go anyway", for walking off while foes stand beside the hero, could not be made since it came in (edge-reactions-and-sustain.md, 3.5): the turn that should ask failed instead. It is mended here, with a test.

**Step 8, what powers leave and pushes.** What the note left open, and what was taken:

- **Ways through a fire.** The 4 a hazard's square adds is a weight for choosing the way. It isn't paid in points.
- A barrier that is seen through gives no cover.
- **Striking a barrier.** A foe strikes one only when barriers alone cut it off from everybody. It goes to the nearest of its squares, and strikes with blows and shots, never with a power. One that keeps its place stays there.
- **Stepping out of a fire.** One that the fire can't touch needn't, and one that prepares a power or flees doesn't do it first.
- **What a hazard does.** Its harm is doubled against foes, as that of the conditions is. Where several lie on one square, the strongest counts. Laying one harms nobody at once: it is laid after the strikes and the pushes, on squares settled before them.
- A barrier can't be laid again where the old one still stands.
- **Pushes.** Blows struck early or for free push nobody. Whoever stands on the middle of a burst is pushed away from the one who used it.
- **A creature's hazard.** The squares of a prepared one are locked with the power. If the map is lost meanwhile, a power aimed at one fighter keeps its aim and leaves nothing.
- **The hero is asked first** when the fire would lie under themselves, too.
- **Who isn't there.** A power that strikes nobody but does something else besides leaving a hazard lays it on the square chosen, or under the foe named if in range and sight, and else leaves nothing. One that only leaves a hazard goes under the nearest foe in range that it can touch.
- A companion's mending power that also leaves something only mends when she uses it by herself.
- A barrier turned "down" in a doorway reaches into the room.
- **On the grid.** `harm` on a square is the most the first hazard on the way could take, as the campaign sets the damage the hero takes. A power's `wants` has a third word, `way`, for a barrier, and the squares for it come twice, once for each way. A card that only leaves something opens the aiming when the story shows the grid, and is sent as it is without one.
- New kinds of entry in a fight's record: `ground_laid`, `ground_gone`, `ground_harm`, `barrier_struck` and `pushed`.
- The growth tree's prompt is at version 9 with this step, and at 10 with the next.

**Step 9, summoned creatures.** What the note left open, and what was taken:

- **What it is worth**, measured as section 14 asks: the four standard fights at levels 1, 5 and 9, the hero using the power up to three times, 100 fights of each kind. The creature that is called has a third or a half of the health and harm of one that would be a match for the hero, or is that match.

  | The hero wins, in 100 fights | On the map | In text |
  |---|---|---|
  | with a power that strikes, for the same price | 78 | 81 |
  | calling one worth a third | 85 | 86 |
  | calling one worth a half | 87 | 88 |
  | calling a match | 92 | 90 |

  In text the first try, where every second foe went for it, came to 11 above the power that strikes for a third, and 15 for a match. So **every third foe goes for it**. A guard of the road still draws every second.
- **A finding for the owner:** a creature that is itself a match for the hero is worth 13 in 100 on the map, over the bound of 10. A dearer power hardly changes that: at 6 points instead of 4 it is 12. So the price stays, and the growth tree's prompt asks for a creature weaker than a hero of the tier. Nothing refuses a stronger one, since a world may want one.
- A companion who is a scholar may learn to summon, as they may learn a power that harms an area.
- Where several reasons keep a power from being used, "already used this turn" is said before "one at a time".
- One whose maker is gone leaves with them, whether they fell, fled or yielded, and it never keeps a fight open. It leaves no spoils and no experience, teaches the bestiary nothing, and leads nobody.
- One for whom no square is free waits off the map: it isn't struck, and comes beside its maker when a square is.
- **On the grid** it has a broken ring, and its title says who called it ("Bram, called by Mira"). The view has `called` for that, from the creature to its maker.

**The review of the build.** What the plan left open and the review brought up:

- **"Go round" with a foe named.** On the map the order `flank` keeps the foe it names: she goes to that one's far side, and comes back to it every round, also when another is nearer. When they are down, or the fight is over, the order is the plain one again. In a text fight the name changes nothing, as before. While no way at all leads to that foe, she fights the others, and the turn says once that she finds no way round.
- **"The party's order"**, by which foes settle a tie and the lines name the party, is on the map that of the fight, the initiative rolled as it began. The rows' own order comes from their ids and would favour the same companion in every fight.
- The browser is told neither a foe's powers, its attacks nor its phases, as it isn't told its habit.
- While a power is aimed, the words beside the grid are those of the chosen square; before one is chosen, those of the square under the pointer or the cursor.
