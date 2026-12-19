# Action points

Status: **built, 2026-12-19 (section 14 says how, and what was measured).** The plan's sixth draft passed an agent's
review in round 9, after five forwarded ones (section 15), and every question is decided (section 11). The owner decided on 2026-12-18 that a fight's turn is
paid for in action points (Q-649), and that points belong to the character and prices to the thing used (Q-650). The
numbers were first values, tried in the simulation; section 14 names those it changed.

**The aim.** Today the hero gets one action a turn, and on the grid some movement as well. With points, a turn is
something to spend, and three things decide what it holds:

1. **how many points a fighter has**: from their dexterity, what they wear, what is installed in them, what they took;
2. **what each action costs**: each weapon, item and ability has a price of its own;
3. **what is left** this turn.

So a quick character acts more, and a light weapon strikes more often. Both are things a player can build toward.

**What does not change.** Code rolls and decides; the narrator phrases what happened. Turn order, conditions, nerve and
distance stay as [combat.md](combat.md) has them. Nothing here names a genre or a world (AL021). The idea of action
points is an old one in games; no other game's numbers, names or text are used.

## 1. What the code does today

| Area | Today | Where |
|---|---|---|
| A turn | One action, then everyone else acts. Every action ends with the turn being passed on | `_advance` and `_until_hero` in `rules/combat/fight.py` |
| Movement on the grid | 60 a turn, beside the action. An open square costs 10, a diagonal 14, a road 7, forest 15 | `movement_left`, `map_instance_runtime._find_path` |
| Defending | The whole turn, for +2 defence until the hero's next | `GUARD_BONUS` |
| Closing in a text fight | The whole turn, for the hero, a companion or a foe. A charge closes and strikes at once, hits harder, and leaves the hero open | `rules/combat/distance.py` |
| Time | Each action is a minute, and presses on hunger, thirst and the rest | `MINUTES_PER_TURN` |
| Changing weapons | Free on the gear panel | `run._loadout_turn` |
| A diagonal step | Refused when either square beside it is blocked, by a wall or by someone standing there | `map_instance_runtime._neighbors` |
| Damage, in order | The roll, a critical's extra, less armour (at least 1), halved if resisted, then the campaign's damage setting | `fight._strike` |
| Conditions | Run down as their bearer's own turn starts, not with each command | `runtime_turns._start_turn` |
| Attributes | 8 to 18 at the start, +1 for a point at each level. Dexterity already adds to hitting, defence, acting first, sneaking and picking locks. Strength adds to the damage of every blow, a shot's too | `fight.hero_parts` |
| A weapon's numbers | Its kind's place in the band for its level. At level 1 a blade does 1 to 3, at level 5 3 to 8, at level 10 6 to 14 | `rules/interactions/gear.py` |
| A foe's numbers | Health, damage, defence and so on from its definition. No attributes, no weapon, one blow a turn | `campaign_mechanics.instantiate_campaign_creature` |
| A drug's boost | Two to five on a check, on hitting or on defence, for an hour. The largest counts, never the sum | `survival.boost` |
| The die | Seeded by the fight, the round, the place in the order, the kind of blow and the two fighters | `combat_seed` |

**Two things in the code would break if a turn simply held several actions:**

- **The same die twice.** A second blow at the same foe in the same turn has the same seed, so it would roll exactly the
  same number.
- **Counters that run too fast.** Cooldowns, the story's pace and the gap between encounters are counted in campaign
  turns, and every command is one. Three actions a turn would run them down three times as fast.

**The second is already a defect (D9).** Today a step on the grid, or a command the fight refuses, counts as a campaign
turn. So a hero can walk back and forth, or type three things the game refuses, and an ability with a cooldown of three
is ready again, with no foe having acted. Section 7 fixes it, and the fix can land before the rest.

## 2. How many points

### From the character (Q-660)

| Dexterity | up to 11 | 12–13 | 14–15 | 16–17 | 18 and more |
|---|---|---|---|---|---|
| Points | 8 | 9 | 10 | 11 | 12 |

That is 8, and 1 more for each step of the modifier the game already uses, up to 12. Dexterity below 10 takes nothing
away: at seven points a sword would strike once and not twice, half the damage for one point lost.

- **Dexterity alone** gives points. Strength goes on adding to damage, and constitution to health.
- **Levels give none by themselves.** A level gives a point to spend, and raising dexterity is one way to spend it.
- **It is dexterity as the fight reads it**, after what hunger or thirst has worn away and what an effect adds. The
  limits of 8 and 12 come after that, so a starving hero still has 8.
- **It is worked out as the fighter's turn begins**, and stands for that turn. Nothing done in the turn changes it.

### From what they wear, carry and take (Q-662)

| From | Adds | At most |
|---|---|---|
| Something worn whose author gave it `points` | +1 | +1 from all of it together |
| An implant, rune or the like (the world's augments) | +1 | +1 from all of them together |
| A drug or an ability that quickens: one kind of bonus, whichever gives it | +1 or +2, for three of the hero's turns | the largest one running, never the sum |

**No one has more than 14.**

- **A drug, or an ability that quickens, counts from the hero's next turn.** Used in a turn, it adds nothing to that
  turn, so they can't be chained for free actions. Using one costs points like anything else.
- **Nothing counts twice.** What raises dexterity counts through dexterity, inside the 8 to 12. What gives `points`
  counts as a bonus, inside the 14. One thing may do one or the other, and the check refuses both.
- Taken before a fight, its three turns begin with the fight's first, if that comes within the hour.
- Worn pieces use the list of gear properties that exists, with one more, `points`. Drugs use the boosts that exist,
  with one more target.
- **A good make never gives points by itself.** Code gives rare things properties of its own choosing today. `points` is
  not among those: only an author can give it.
- **Training** that makes one kind of weapon a point cheaper, at a skill's highest rank, is a later possibility (Q-664).

### Foes and companions

- **Everyone else has 8**, unless their definition says otherwise, from 6 to 14. Foes have no attributes today, and this
  needs none. A quick creature may have 10, a slow one 6.
- A companion's own pieces and drugs don't count at first, as their own checks don't today.

## 3. What things cost

**The price belongs to the thing,** not to a class of things. A light revolver may cost 2 a shot, a heavy pistol 3 and a
long rifle 8, in the same world, because each says so.

**Whoever writes something new must give its price:** a weapon, an ability that strikes, a thing to use. The check on a
world refuses one without, and so does the check on what the game master designs in play. Otherwise two pistols meant
to differ would quietly become the same. The prices below for a *kind* are for what was written before points, and for
the kit's plain things.

A world written from now on carries a mark in its own data that says its things name their prices, set as it is begun or
forged. The check reads that mark when a world is published. A world without it is as it was, and plays at the kinds'
prices. Starting a game never makes this check, so nothing in an old world can be dropped for want of a price. The
bundled worlds get the mark with their prices (section 10, step 6), so their striking abilities and things to use need
one too.

A world's shared file has version 4 when the world has the mark **or** holds any of the new fields (a price, a list of
attacks, a limit a turn, a piece or drug that gives points), since an old world may gain one. An older Omnix then
refuses the file. Otherwise it would take it, and drop what it doesn't know.

**The prices, where a thing names none of its own:**

| Action | Points |
|---|---|
| Move one square, diagonals too | 1; onto difficult ground 2 |
| A blow or shot | **the weapon's own, 2 to 8.** If it names none, its kind's: knife 2; bare hands, thrown weapon and pistol 3; blade, blunt weapon, polearm and bow 4; rifle 5; heavy weapon and crossbow 8. With an empty shooting weapon in hand, bare hands' 3 |
| An ability | its own, 3 to 8. If it names none: the weapon's, when it strikes and isn't paid from the power pool; else 4. Never less than 3 |
| Use something carried: a potion, a drug, a bomb | its own, 2 to 8; else 4 (Q-654) |
| Take another weapon or a shield in hand | 4 |
| Reload | the weapon's own; else 3 for a pistol and 4 for anything else ([ammunition.md](ammunition.md), 13) |
| Open a door | 2 |
| Close in, in a text fight | 4 |
| An order to a companion; letting a held ability go | 0 |
| Shut a door; charge; step clear; fall back with the party; break away; go quietly, bribe, pay, parley or sneak past; guard a companion | **the whole turn** |

**The whole turn** means all the points, whatever their number, and only as the first thing done. Otherwise a hero could
strike and then fall back every turn, and a foe would spend its own turns closing and never strike. Stepping clear is
the same: with 12 points a hero could strike, step clear out of reach, and never be struck.

- **A charge** goes up to six squares, or any distance in a text fight, and costs nothing for the way. **All the
  turn's points then go into blows at that foe, at the weapon's price:** two with a sword at 8 points, three at 12,
  one with a hammer. Each is an ordinary blow, with its own dice, and armour counts against each. The first does 1
  more if it lands, as a charge's blow does today, doubled to 2 against a foe (below). Defence is 2 less until the
  next turn. What is left over is lost. A foe already beside the hero can't be charged: it is struck, at the weapon's
  price, and the turn goes on. A weapon that shoots can't charge, as today, so no revolver turns fourteen points into
  one blow.
- **Step clear** uses up all the points: four of them for drawing no blow, and the rest are squares. With 8 points
  that is up to four squares. Squares not walked are lost.
- **Falling back is the same on the grid**: typed there, it moves the hero as step clear does, the companions leave
  their foes too, and it takes the whole turn. Step clear moves the hero alone.
- **Shutting a door** takes the turn, since a hero with a bow could otherwise open it, shoot, and shut it again, and
  never be reached. No one opens or shuts a door on the map today; this is for when they can.
- **Two things give the turn back, as today:** a watch talked down to a warning, and a fine only part paid. The hero
  must be able to pay next, before the watch strikes.

**Attack modes.** A weapon's data is a list of the ways to use it, each with its price: at first one, the plain blow.
Aimed shots and bursts then need no new shape, only their own rules and balance (Q-663, a later step).

### What a blow does follows its price

This is the rule that makes prices work. If a 2-point revolver hit as hard as a 4-point sword, nothing else would be
worth carrying.

> **A weapon's numbers are written for a blow of four points. A blow does its price's share of them:** half at 2, three
> quarters at 3, twice at 8.

- **What every blow adds is shared too:** strength and weapon skill, and a critical's extra. If each of five cheap shots
  carried the whole of a strong hero's +4, the cheapest weapon would win every time.
- **The order of the sum:**
  1. the weapon's roll, strength, skill, and a critical's extra, added up;
  2. the price's share of that, rounded once, halves up. Rounding each part by itself would give a 2-point shot the
     whole of a +1;
  3. what comes once a turn (below), added whole;
  4. less armour, and at least 1;
  5. halved if the foe resists it, rounded down, and at least 1;
  6. for a blow at the party, the campaign's damage setting, and at least 1.

  Steps 4 to 6 are as today.
- **What can come only once a turn is doubled against a foe, and not shared:** an ability's own extra damage, a
  weakness that hurts more and a charge's extra. Foes have twice the health (below), so otherwise each would be worth
  half. **A bomb's damage is doubled too,** and then shared by its price (below). **Only harm to a foe is doubled.**
  What a foe does to the party never is, nor a bomb a foe throws.
- An ability that costs more or less than the weapon in hand does its own price's share of the weapon's numbers.
- A companion fights with their calling's numbers or their weapon's, whichever are larger, as today. The share is of
  those.
- **Armour is taken from each blow whole.** So light, quick blows suffer most from it, and a heavy blow least. That is
  the choice between them: revolver for the unarmoured, hammer for the plated.
- The kinds' own step up or down in damage (a knife's less, a heavy weapon's more) goes, since the price replaces it.
  So do a knife's +1 to hit and a heavy weapon's −1, which were there to balance it. Reach, crushing, the bow's and the
  rifle's +1 and the rest stay.

**A price of 5, 6 or 7 is for a weapon used with something else.** It strikes once at 8 or 9 points, and leaves some to
walk with. A slow hero who only stands and shoots does worse with a rifle at 5 than with a bow at 4, and the authoring
prompt says so.

**What is used up follows its price as well.** What a potion heals or restores, and what a bomb does, are written for
four points, and an item does its price's share of them: half at 2, twice at 8. Otherwise seven bombs of 2 points,
each with its whole damage, would fit in a turn of 14. A cure works or doesn't, and of several boosts only the largest
counts, so those aren't shared. The share is rounded down once, after the doubling, and is at least 1.

**A potion that heals gives, worked out in this order:**

1. the share of the hero's health its rarity gives, **and at least 10, as today.** This least amount is for a potion of
   four points;
2. its price's share of that. So where a 4-point potion heals the least there is, 10, a 2-point one heals 5 and an
   8-point one 20;
3. half of it, if the hero is wounded, as today.

Seven 2-point potions then heal 35, as much as three and a half of 4 points. The least amount is never applied again
after the price, or the seven would heal 70.

- **Bombs have no limit a turn.** The plan began with one a turn, to go if the bands held without it, and they do, at
  level 1 and at levels 4 to 6 ([ammunition.md](ammunition.md), 13).
- **Potions have none either.** Three win no more than they did when each took a whole turn.
- **Any item, ability or attack may say how often it can be used in a turn.** The fight holds it to that.

The price is a weapon's to choose; what it does for that price is held to the band, so a world can't write a 2-point
cannon by mistake. Better weapons are better through their level and make, as today.

### Several blows in a turn

- **As many as the points pay for**, each at full strength. The second-blow penalty of the second draft is gone (Q-652):
  price and damage already balance a light weapon.
- **One striking ability a turn,** whichever it is, as today. Plain blows go beside it. Otherwise a hero with a light
  revolver could use four in a turn, each with its whole extra damage, and take four fifths of a foe's health. Abilities
  that heal, help or hinder without a blow can be used beside it, each once a turn. A cooldown, even one brought down to
  none, isn't over until the hero's next turn.
- **One weakness a turn,** as today: the first blow that tries one spends it, hit or miss. A plain blow tries none: the
  player has to name the weakness, as today. Otherwise it would be tried until it worked, or used on every foe in reach.
- Only the hero uses weaknesses, and companions use no abilities in a fight today. If they gain them, the first rule is
  theirs too.
- The first-blow edge is spent by the first blow. Reeling helps every blow of the turn it lasts through.
- **The fight itself holds these limits.** A second striking ability is refused by the rule, whoever asks for it: the
  screen, the typed line, or a model's reading of it. The screen only shows what the rule says.
- The hero's reaction is none of these: it is free, and one between turns (Q-657).

### Foes have twice the health in a fight (Q-661)

A hero with a sword now strikes twice a turn where today they strike once. Blows can't simply be halved: at level 1 a
sword does 1 to 3. So **what stands against the party has twice its health for the fight**, and the few amounts that
come once a turn are doubled with it (above). One constant does both. Foes' blows, the party's health, experience and
loot stay as they are.

**Two sizes of health, and one way between them:**

- **A definition's health is never changed.** It is doubled once, as the foe is made from its definition for a fight.
  It is never turned back, so the doubling never rounds, and nothing can be doubled twice.
- **One step does it, for every foe that joins a fight:** the first one, its group, a person, and an ally called in the
  middle. It comes before a boss's kept health is read, or 175 of 200 would first be cut down to 100. It never touches
  those who fight beside the hero, and it isn't in what makes a person or a creature, since the road weighs up both
  sides of a fight with those same numbers before there is one.
- **Everything kept about a fight is in the fight's size,** also the one thing that outlasts it: how much health a boss
  had left when the hero broke away. An example: a boss of 100 has 200 in the fight. The hero takes 50 and leaves. A
  boss gets back half of **all it is missing**, as today, so 175 is kept, and 175 of 200 is what it has when they meet
  again. Nothing outside the fight reads that number.
- **Health is always a whole number,** and the half it gets back is rounded up. In the next fight the same boss takes 7
  and has 168. It is missing 32, gets back 16, and 184 is kept. Each time it is left it comes nearer to its full health,
  as today, and never passes it. Today that half is rounded to the nearest even number, which is why the rule is
  written down. No fractions are kept.
- **An amount given as a number is doubled for a foe; a share of its health isn't,** since the share grows by itself.
  Phases, flight, nerve and the ally a boss calls are shares today. No creature heals itself, drains health or
  regenerates today, and no ability leaves a foe bleeding, burning or poisoned, though the fight can count such damage.
  Whatever adds one of these follows this rule, and healing stops at the fight's full health.
- **What is drained from a foe** heals the hero by half of it, since the hero's health isn't doubled.

On paper this gives back today's fights almost exactly. Share of the hero's health lost against one foe of their level,
with a sword (the same seeds, 5,000 fights each):

| Strength / dexterity | Level 1, today → points | Level 5 | Level 10 |
|---|---|---|---|
| 18 / 10 (8 points) | 11% → 12% | 20% → 20% | 29% → 28% |
| 16 / 12 (9) | 13% → 13% | 23% → 22% | 31% → 31% |
| 14 / 14 (10) | 17% → 17% | 26% → 25% | 34% → 33% |
| 12 / 16 (11) | 18% → 18% | 24% → 24% | 31% → 31% |
| 10 / 18 (12) | 22% → 15% | 23% → 15% | 29% → 19% |

**What the paper model shows, and the simulation must settle:**

- **Twelve points is a big step**, since a third sword blow fits: half as many blows again for one point. At level 10
  the quickest hero then loses 19%, where the strongest loses 28%. Taking one thing at a time from that quick hero
  shows what makes the difference:

  | The quick hero, 10 / 18, with a sword | Level 1 | Level 5 | Level 10 | Rounds at level 10 |
  |---|---|---|---|---|
  | As planned | 15% | 15% | 19% | 4.7 |
  | 8 points and not 12, or 11 at most | 22% | 23% | 28% | 7.1 |
  | Dexterity doesn't help hitting | 21% | 22% | 27% | 6.8 |
  | Dexterity doesn't help defence | 22% | 22% | 25% | 4.7 |
  | Dexterity doesn't help acting first | 15% | 16% | 19% | 4.9 |
  | *For comparison: the strong hero, 18 / 10* | 12% | 20% | 28% | 5.3 |

  At level 10 they gain most by ending the fight sooner. At levels 1 and 5 the points, hitting and defence are each
  worth about the same: take any one away, and they lose what the strong hero does at level 5, or more at level 1.
  **No cure is chosen here.** The simulation measures the parts (section 10), and the owner chooses with its numbers:
  a top of 11 points, no defence from dexterity, or leaving it, as the reward for a hero who gave up strength.
- **Other weapons lose about as much as a sword, averaged over those five heroes.** Here 1 is the sword's loss, and
  less is better:

  | Price | Level 1 | Level 5 | Level 10 | The same against 2 armour |
  |---|---|---|---|---|
  | Light revolver, 2 | 0.78 | 0.84 | 0.86 | 0.84, 1.19, 1.07 |
  | Knife or pistol, 3 | 0.94 | 0.97 | 0.98 | 0.97, 1.08, 1.04 |
  | Bow, 4 | 0.94 | 0.92 | 0.93 | 0.93, 0.93, 0.93 |
  | Rifle, 5 | 1.04 | 1.08 | 1.09 | 0.90, 0.99, 1.05 |
  | Heavy weapon or crossbow, 8 | 1.10 | 1.10 | 1.08 | 0.83, 0.92, 0.99 |

  At 7 a heavy weapon is only a weaker one: from 8 points to 13 it strikes once at either price.
- **One hero can be far from that average.** At level 5 a hero with 8 points loses 30% with a rifle and 20% with a
  sword. With 10 points, for two rifle shots, it is 18% against 25%.
- **Points matter in steps.** Going from 8 to 9 does nothing for a sword and gives a pistol a third shot. Leftover points
  should always buy something: a few squares, a potion, or defence.

The model has one foe that strikes once a turn, no movement, companions, abilities or criticals, and a hero of ordinary
health. It is a reason to try these numbers, not proof of them.

## 4. On the grid and in text

**It is one rule in both.** The points are the same, and a fight that leaves the grid keeps what is left of the turn.

### On the grid

- **The path is the one that costs the fewest points.** The pathfinder's estimate of the way left must change with the
  prices: today it counts a diagonal as dearer than a step.
- **Ground:** the price is the ground's alone, whichever way the step goes. Ground whose `movement_cost` is 10 or less
  costs 1, and any other costs 2. A road gives nothing extra in a fight. Away from fights, maps and roads cost what they
  do today.
- **Corners** stay as they are: no diagonal step past a wall or past someone standing beside it.
- **Typed moves cost what the same move costs on the map**, as the edge plan has it.

### When a turn ends by itself

**When the hero can afford nothing that could be done now, on the grid or in text.** The fight asks its own list of what
can be done, with the points left: a hero with one point ends their turn if every square beside them is a wall, a foe or
difficult ground, and not if one is free. Actions that cost nothing don't keep a turn open.

### In a text fight

- **A typed action doesn't end the turn** (Q-653). **One line is one action,** and the account says so when a line asked
  for more: "strike and step back" answers "You hit the wolf for 5. You haven't stepped back yet. Four points left."
- **"Keep striking"** (Q-665), a button and words: several ordinary blows in one command. Each blow has its own dice and
  its own result, exactly as if it had been asked for alone.
  - **It stops** when the points don't pay for another; when the foe falls, flees, yields, or can't be reached or seen
    any more; when a boss enters a new phase; when the shots run out; or when what is in hand changes, as when the last
    knife is thrown. The account says why, if points are left.
  - **Undo takes back all of it.** It is one command, so it is one line in the log. A charge of several blows is too.
- **"End turn" is a button and a word.** "Defend", "hold back" and "wait" mean the same. With all points left, it is
  exactly what defending is today.
- **A play setting, "End my turn for me",** with three choices. Each is about what the player wants, not about what is
  still possible: the turn ends even if the hero could drink, walk or use an ability.
  - *No*, at first.
  - *After a blow*, as the owner decided it (Q-653): after the first command that strikes. The points left count for
    defence. Its own text says what it costs: a hero with a sword strikes once where they could strike twice. **"Keep
    striking" still does what it says,** since the player asked for it, and the turn ends after it.
  - *When I can't strike again*, which suits a turn of several blows better: after a command that strikes, when the
    points left don't pay for another blow with what is in hand. Only walking never ends the turn.

## 5. Points left unspent

**Half the turn's points or more left: +1 defence until the next turn. All of them: +2** (Q-651). Less than half gives
nothing.

| The turn, with 8 points | Left | Defence |
|---|---|---|
| Hold back | 8 | +2, as defending today |
| One sword blow, or a potion, or closing in | 4 | +1 |
| Two sword blows | 0 | none, as a turn of striking today |
| Three shots with a light revolver | 2 | none |

Counting the share and not the points keeps a quick hero from having both more blows and more defence.

- It is worked out once, as the turn ends, and stands until that fighter's next turn begins.
- **Foes and companions follow the same rule.** A foe that names no attacks has one blow that uses up all it has left
  (section 6), so it has nothing left after it, as after a charge. Holding back gives it the same as anyone.
- **Blows made early** (section 6) count as that turn's.
- A charge, and everything else that takes the whole turn, leaves nothing, whatever points it had no use for.
- **A lost turn** (stunned, or reeling from a weakness) gives no points, and so no defence either.
- **Practice:** a turn with everything held back practises the defence skills, as defending does today.
- Nothing is carried over to the next turn.

The edge plan lists defending as a number that might become an edge (Q-621). With points it comes in steps, which an
edge can't, so **defending stays a number** and comes off that list.

## 6. Companions and foes

**They pay the same prices, and strike as often as their points allow** (Q-655).

- **Companions and allies** strike with their weapon at its price; a calling with no weapon strikes for four. With 8
  points and a sword that is twice a turn, as the hero does, which foes' doubled health expects.
- **A foe's definition holds its attacks:** one or several, each with a price, its numbers and, if its author wants, how
  often it can be used in a turn. A wolf might bite for 4, a gunman fire for 3.
- **Which ones it uses:** it takes them in the order its author wrote them. The first is used as often as its limit
  and the points allow, then the next with what is left. One it can't pay for is passed over, and the next is tried. A
  beast written as a heavy strike for 5, a claw for 3 and a bite for 2 makes the heavy strike and claws once with 8
  points. If the way cost it 4, it only claws. So it is the same each time, the author decides, and no foe works out
  the worst it could do. **Blows made early are chosen the same way.**
- **A creature's attacks are all blows or all shots, for now,** and the check refuses a mixture. A beast that bites once
  and then spits would otherwise do its worst from afar, where the check on its whole turn hadn't looked. One that does
  both belongs to the plan on how creatures fight.
- **A creature's numbers are what that attack does, as written.** The price's share is for weapons, whose numbers are
  kept for a blow of four. It is never taken of a creature's, whether its attacks are new or it names none. So there is
  one rule for creatures, and nothing that could be shared twice.
- **What is held to the level's band is the worst whole turn,** never a single attack. The check asks the fight's own
  rule which attacks the creature would use, for every number of points it could have left, and takes the most damage.
  A bite of 8 for 2 points is made four times with 8 points. That is 32, not 8, and is refused where the band ends at
  12, unless it may be used only once a turn. World Forge is told the same. An attack that costs more than the creature
  ever has is refused.
- **What makes a creature hit harder by a fixed number counts once a turn:** a boss's phase, its rank (an elder, an
  alpha), "brutal", its build (a brute, a striker); and so does one that takes away. A creature that strikes once a turn
  has it in its blow's numbers, exactly as today. One that can strike more often has it on the first blow that lands.
  What grows with its level changes each attack's numbers, as it changes its one blow's now.
- **The worst turn is checked only for a creature that names its attacks,** at each level it can have, before those
  extras. They are meant to lift it above its band: a striker of level 1 does 6 at most, where the band ends at 5. Since
  they count once a turn, they add the same to a creature of many blows as to one of a single blow. If its author gives
  it a rank, or makes it a boss, the band is raised by that rank's extra. One that names no attacks isn't checked, as
  today: a bundled alpha is written above its band, and keeps its numbers.
- **Armour counts against each blow,** so a foe of many small blows does little to an armoured hero. That is a real
  difference between creatures, and it is measured.
- **A foe that names no attacks strikes once, and the blow uses up all it has left.** It needs five points for it, so it
  can walk three squares first. Its numbers are those it has today, which were
  written as a whole turn's worth. So every creature in the bundled worlds keeps its danger, and none has to change.
  More points let such a foe walk further before it strikes, and give it neither a second blow nor defence for points
  it had no use for. A new creature may name attacks, and needn't.
- What they choose to do stays what their behaviour and role say today. Choosing more cleverly (holding back, keeping a
  distance, surrounding) belongs to the plan on how creatures fight.

**They use their points in one order:** whatever their behaviour asks first (fleeing, calling an ally, each the whole
turn); else get to their target, if the points reach; then strike while they can pay. They don't walk again after
striking. Whoever shoots, shoots, and doesn't walk.

| | In a text fight | On the grid |
|---|---|---|
| Beside its target | Strikes | The same |
| Not beside it | Closes in (4), then strikes if the rest pays: not with 8 points and a blow of five, as today | Walks to the hero, then strikes with what is left |
| A companion | As a foe, by their role | The same as in text: companions have no squares |

**Foes get a walk of their own on the grid.** Today, and in the edge plan, a foe left behind spends its whole turn
closing, from any distance. With 8 points and a blow of five, it follows three squares and strikes.

**A foe that would close in, but isn't beside its target and can't get there and strike this turn, runs.** A run takes
its whole turn and has a length of its own: **sixteen squares, or two for each point it has if that is more.** So a foe
of 6 or 8 points runs sixteen, one of 10 runs twenty. Otherwise a hero with 11 points and a light revolver could shoot,
walk nine squares, and never be caught. A foe already beside its target never runs, whatever it can afford.

- **The ground still counts.** Difficult ground takes two squares of the run for one, and walls, shut doors and
  corners stop it as they stop a walk.
- **Only a foe whose way is to close in runs.** One that shoots, shoots. One that shoots and sees no one does what it
  does today. Behaviour decides, and this rule only says how far.
- A speed of their own for creatures can come later, when one needs it.

| The hero walks away from such a foe | Blows taken in that round |
|---|---|
| Stands and fights | 1 |
| Walks away, any distance | 1, as they leave. The foe closes in, and doesn't strike again |
| Steps clear, up to three squares | 1, when it catches up |
| Steps clear, four or more | 0, and the hero has done nothing else |

### A foe that has lost a turn

A foe loses a turn to a weakness, or to a stun, though nothing stuns today. It doesn't react either. So a hero could
strike the weakness, walk off free, shoot while the foe runs up, and do it all again. On paper a hero with a bow would
never be struck. So:

> **In the next turn it takes, a foe that has lost one makes up for it. It has the run it missed besides this turn's,
> and strikes if that brings it to its target.** This is an action of its own, neither a walk nor a run.

- **It is two runs long:** 32 squares, or four for each point if that is more. Then it makes the ordinary blows its full
  points pay for, and nothing is paid for the way. If its target is farther off than that, it runs the 32 and doesn't
  strike.
- **Why that far:** a hero can't get farther away. The farthest is 26 squares, with 14 points: strike with a 2-point
  weapon, walk 12, and walk 14 more after the turn the foe lost. Difficult ground takes from both alike. On paper no
  way of leaving then beats standing, in 560 mixes of hero, weapon and foe. With one run, 205 of them do, by up to
  three quarters as much again. With no limit at all, as the fifth draft had it, the answers are the same as with two
  runs, also when the fight starts up to 60 squares off. So there is no need for a foe that crosses any distance.
- **It goes over the ground, square by square,** by the path a walk would take. It never passes a wall, a shut door or
  someone's square, and difficult ground takes two squares for one. The map shows the way it came, and the account says
  so: "The wolf comes after you, right across the yard, and bites". It doesn't appear beside the hero.
- **Only for a foe whose way is to close in.** One that shoots has an ordinary turn: it stays where it is, and shoots.
- **In a text fight** it closes in and strikes in the same turn. There a foe that is stunned or reels still makes its
  parting blow as the party falls back, as today.

**One note on the fighter says that it is owed this** (`owed_a_turn`). It is a yes or no, never a count:

| What happens | The note | The foe |
|---|---|---|
| It loses a turn, from whatever cause | Set, as the turn is lost | Does nothing |
| It is already to lose its next turn, or is owed one, and something else would take a turn from it: its weakness again, or a stun | Stays | **Loses no further turn,** and doesn't begin to reel. The account says it didn't take hold. A weakness that hurts more or breaks its nerve still does |
| It takes a turn | Cleared as that turn ends, whatever it did with it: struck, ran, fled, called an ally, or found no way through | Makes up for the lost one, as above |
| It takes that turn, having made its blows early | Cleared, and so is `struck_early` | Comes after the hero, two runs long, and doesn't strike. **Early blows win,** since that turn's blows are spent |
| It made its blows early, and then loses the turn they were for | Set; `struck_early` is cleared | In the turn after that, it has all of this, blows too |

- **So a foe's weakness can cost it every other turn, never two running.** Of eight turns in which the hero tries for
  it each time, the foe takes at least four, and in each it can come after them and strike. That still makes a
  weakness worth knowing: at best it halves what the foe does.
- **It is one lock for whatever takes a turn,** a weakness today and a stun later. The edge plan's lock (Q-638) is the
  same rule for weaknesses alone, so its own note on the foe goes when this one comes. A stun is refused as it is put
  on. Put on and left there, it would cost the next turn after all, since a turn is skipped today wherever the condition
  stands.
- **The lock is shut** while any of three things stands on a fighter: `loses_turn`, set as a weakness is struck; the
  `stunned` condition; or `owed_a_turn`, set as the turn is lost. So it never opens between the blow and the lost turn.
- **The lock holds for everyone,** the hero and companions too. Otherwise several foes that stun could keep a hero from
  ever acting. The long run is only for foes that close in.
- **When the two notes meet:** reeling lasts through the hero's next turn, so a foe left then makes no early blows. But
  if the hero strikes another foe's weakness in that turn, the first stops reeling, and may strike as they leave.

### The blow at a hero who walks away: asked again (Q-656)

The owner decided this blow has disadvantage, if the simulation agrees. **On paper it doesn't.** A hero who strikes and
then walks four squares, out of the foe's reach, takes only that one weakened blow a round. What they give up is the
blows those four points would have bought. The damage they do for the damage they take, where standing still is 1,
against a foe that strikes once a turn:

| | Foe hits 60% of the time | 45% | 30% |
|---|---|---|---|
| Disadvantage, 8 points and a sword | 0.83 | 1.11 | 1.67 |
| Disadvantage, 10 points and a knife | 1.11 | 1.48 | 2.22 |
| Full strength, 8 points and a sword | 0.50 | 0.50 | 0.50 |
| Full strength, 10 points and a knife | 0.67 | 0.67 | 0.67 |

So with disadvantage, striking and running beats standing for most heroes, every turn.

**Full strength alone isn't enough for foes with several blows.** Standing takes all of them, and leaving would take
one: against two blows a turn, a hero who strikes and walks off then does up to twice as well as one who stands. So:

> **A foe a hero walks away from makes the blows of its next turn at once, as they leave: every blow its points would
> pay for, at full strength. When that turn comes it doesn't strike. It closes in, at a run.** For every creature there
> is today, that is one blow.

- **Reach and range are two things.** A foe's **reach** is the squares it holds against whoever is beside it: one square
  around it. Leaving them is what sets this off. Its **range** is how far its shots go, and sets off nothing. A rifle
  that hits at thirty squares gives its bearer a reach of one, like anyone. If a creature is ever given a longer reach
  it will be for its size or its weapon's length, and never for a gun.
- **What sets it off:** the step that takes the hero out of that foe's reach. A step that stays within it draws
  nothing, and neither does any step between two squares that are both outside it, however well it can shoot there. A
  foe that can react does, once between its turns, so a hero who leaves, comes back and leaves again draws nothing the
  second time.
- **A foe that shoots does the same as one that strikes.** It fires its next turn's shots as the hero steps away, and
  when its turn comes it doesn't shoot. **These are ordinary shots, without the disadvantage of shooting beside
  someone:** they fall as the hero steps out of its reach. With the disadvantage, a hero with a gun would step up to a
  gunman, step back and shoot, every turn. The gunman's whole turn would then be spoilt, and on paper the hero does up
  to two thirds better than by standing anywhere. Without it, leaving a gunman is never better than the better place
  to stand. It does react, since a hero could else strike it and step behind a corner each turn, once foes' shots mind
  walls. Today they don't.
- **So no foe ever has two turns' blows between two of the hero's turns.** Whether it has acted yet in this round
  makes no difference: a foe makes one turn's blows for each turn it has, early or not.
- **With several foes, each one left does this.** Three foes around a hero make three turns' blows as the hero goes,
  which is what they would have made if the hero had stayed. Stepping clear is the way out of a ring.
- **One that can't react makes none:** stunned, reeling, breaking or down, as the edge plan says. It isn't marked as
  having struck early either.
- **Each blow has its own dice,** by its number and by being an early one, so it is never the roll that foe would have
  had in its own turn.
- **Only the blows are spent, not the points for the way.** If the blows came out of its points, a foe of four blows
  would have nothing left to follow with. On paper a hero who shoots would then do better by leaving in about half of
  all cases, by up to half as much again.
- **It is spent for that next turn, also if the turn is lost,** and then forgotten. It may still flee or call an ally.
  It makes no blow of any kind in that turn, a shot neither, so a foe that shoots stays where it is.
- **A foe that was fighting a companion does the same,** as the edge plan has it: it turns on the hero who passes. So a
  hero can draw a foe's turn onto themselves for a square or two. That isn't free, since they take all its blows, and
  the companion takes none. It is measured beside guarding, which costs the whole turn. If it is better than guarding,
  only a foe that is fighting the hero reacts. In its next turn the foe closes on whoever its behaviour picks.
- The blows stop if the hero falls.
- **In a text fight nothing changes:** falling back and breaking away draw a parting blow at disadvantage from each foe
  beside them, as today, and it isn't taken from the foe's next turn.

With this, the runs and step clear, **no way of leaving beats standing in the model.** It looked for the best sixteen
turns in a row: any mix of striking, shooting, walking off and stepping clear, for heroes of 8 to 14 points with
prices from 2 to 8, against foes of 6, 8, 10 and 14 points with one, two and four blows. A second model added a
weakness that costs a foe its turn, over eight turns, for the same heroes, prices and foes. At best leaving is equal
in both. They have one foe on open ground, so the simulation has the last word. **That is the recommendation**, and
for today's creatures it is what Q-624 first had: one blow a round, walking or standing. The hero's own reaction stays
one free blow, since foes don't strike and run.

### How a foe's walk is worked out

The fight's rules can't see squares, and the map can't be asked in the middle of the foes' turns. So the map writes a
**plan of the walk** for each foe that might make one: the square it ends on, the path there with what each step costs,
and whether the hero is then in its reach.

- **The plans are made as the hero's turn ends,** before anyone else acts, and not only when a square changes: a foe
  that just fell has left its square free.
- **In the order the foes act,** nearest square first, ties by row and column, so the same fight gives the same walks.
- **No two can clash, whichever of them happen.** Each plan keeps off every square someone stands on now, and off every
  square an earlier plan ends on. Some foes will then not walk after all (they fall, flee, or turn on a companion), and
  the others' plans still hold. The price is that a foe behind another in a corridor waits for it to move first.
- **A foe too far to strike this turn** has a plan for a run, as long as section 6 says: sixteen squares or more,
  whatever its points. It stops beside the hero, or where the run ends. One with no free square beside the hero goes
  as near as it can.
- **A foe that has lost a turn** has a plan two runs long.
- **The fight carries a plan out** as that foe's turn comes, setting its square and taking its points. It asks the map
  nothing. The hero doesn't move in that pass, so the plans stay true, and they are thrown away when it ends.
- **If foes act twice before the hero does** (after the hero's lost turn), a plan is used once. The second time, a foe
  in reach strikes and any other holds.
- Today the foes are placed after the pass, by id and not by turn. That step stays only for those who enter the field.

## 7. What counts actions, and what counts turns

Each action is its own command, saved as it is made, and can be undone by itself. "Keep striking" and a charge are one
command with several blows, saved and undone together. But a hero's turn is now several of
them, so each thing that happens "every turn" has to say which it means:

| Each action | Once, as the hero's turn ends |
|---|---|
| The points, the dice, health, conditions put on, a foe's fall and a nerve test | Everyone else acts |
| What it uses up: stamina, power, a potion, an arrow | The minute passes, with hunger, thirst and the world's own clock |
| An offence, and who saw it | Cooldowns, hindrances, a sustained ability's turns, reeling |
| What the hero learns of a foe | Foes walk on the grid, and new ones take the field |
| The save, the undo point and the line in the log | An order to a companion for one turn is used up |
| | Practice: the best blow landed, once a skill, however many were struck |
| | The story's pace, the run of quiet turns, and the gap between encounters |
| | The narrator (section 8) |

**Conditions need no change:** they run down as their bearer's own turn starts, so a second action never takes a turn
off one. A condition put on a foe in the hero's turn loses its first turn when that foe's turn comes, as today.

- **A fight that ends in the middle of a turn ends there.** The "once" column then happens at that moment, except that
  no one is left to act.
- **A counter of its own.** `turn_count` goes on numbering every command, since saves and the history use it. A new one,
  `played_turns`, is what cooldowns, the story's pace and encounters read. **In a fight only the end of the hero's turn
  moves it. Outside a fight every turn does, as today.** This is the fix for D9, and it can land alone, before points.
- **Who reads which counter.** A test holds the list, so a new reader has to choose:

| Reads `played_turns` | Goes on reading `turn_count` |
|---|---|
| Ability cooldowns, and the copy the screen shows | Whether a card or an offered roll is out of date |
| The story's pace: quiet turns, the last event, the last peak and the breath after it | The map's revision |
| What the breath holds back: encounters, complications, a force's move | The seed of a check, a search, a theft, a trade, a journey, and of a fight as it opens |
| **When a direction was given:** it is compared with the last peak, so both must count the same way | Dates on other records: what was designed, a quest |
| What the game master is told of the pace, and how often it designs new creatures | Whether someone asked to leave is still there; whether this is a campaign's first turn |

  **The run of quiet turns is something else,** and reads no counter. It is how long the hero has stood still. Today
  looking around, waiting, and a command that is refused or asked about each add one; doing something sets it back to
  none; and looking at a sheet or changing gear leaves it. That stays. Only in a fight does it wait for the end of the
  hero's turn, which sets it back to none, so that refused commands there no longer add to it.

- **Ids.** A turn's id comes from the world's clock, so commands that take no time share one, as steps on the grid do
  today. The narration of a whole turn is keyed by the interaction of the command that ended it, never by that id, and a
  test plays three actions in one minute.
- **The die:** a blow's seed gains its number in the turn, from the second on. The first blow keeps today's seed, so
  today's fights and the published-world golden don't move because of it. Only **blows** are counted. If steps were
  counted, a player could undo, take a step, and get a different roll.
- **Undo** goes back one action, its points with it. After the turn has ended, it goes back to before it ended. Doing
  the same thing again gives the same roll and the same result, as today. Undo skips commands with no words, as the
  world's own, so a button pressed in a fight always sends its words.

## 8. What the player sees

- **A bar of points** on the fight's bar and on the grid, as long as the hero's points this turn, with a number: "6 of
  9". Pointing at an action dims what it would cost.
- **Every action shows its price** before it is chosen: "Strike · 4", "Blink · 5". One the hero can't afford is shown
  dimmed, with the reason.
- **A weapon's card** says its price and what that means for this hero: "3 points a shot · 3 shots a turn". A shop shows
  the same, beside the weapon in hand.
- **The hero's sheet** says where their points come from: "9 points: 8, and 1 from dexterity". When dexterity is raised,
  the next step is named: "10 points at dexterity 14".
- **On the grid,** squares in reach of the points left are marked, and those from which the hero could still strike are
  marked apart.
- **End turn** says what it gives, when it gives something: "End turn · +1 defence".
- **After each action, a short result at once,** from the game's own account, with the dice: "You hit the wolf for 5.
  Four points left." No model is called for it, as for a grid command today.
- **The narrator speaks once, as the turn ends** (Q-659). It is given everything the hero did, in order, and what the
  others did. Blows of the same kind that follow one another come as one entry with their count and total, so a turn
  of five shots doesn't become five sentences. If the hero walked between them, they are two entries, so the order
  stays. A fight that ends is narrated at once.
- **A refusal says the price:** "That takes 4 points, and you have 2. You could step back, or end your turn."
- **A screen reader** hears the points left after each action, and the price on each button.

## 9. In the code

- **No new mechanic.** `fight` owns the points. **One function says how many points a fighter has**, with the parts it
  is made of, and **one says what an action costs.** The fight, the offer, the buttons, the grid, the cards and the
  refusals all ask these two.
- **The sums live in one place, and this is a rule of the plan, not a preference:** a module of the fight's own
  without state: how many points a fighter has, what an action costs, what a blow or an item does at its price, the
  size of a foe's health in a fight, which attacks a creature uses with so many points, and how far it runs. The
  simulation, the check on a world, World Forge, the game master's inventions and what the screens are sent all come
  from it. A test looks for the numbers elsewhere in the Python code. It imports only from `foundation` and is given
  the hero's parts, or it and the gear rules would each import the other.
- **The browser can't ask it,** so the server sends every action's price, what a square of each ground costs, and the
  points left. The web keeps only its search for a path, and the grid cases it shares with Python hold it to the same
  answers.
- **The fight, the simulation and the check on a world call the very same function** for which attacks a creature
  uses, for what a blow does, and for what a potion or a bomb does. None may keep a copy, however small. A test plays
  a thousand creatures, weapons and items in real fights, reads the results from the fight's own log, and compares
  them with what each of the others that uses them works out. It fails on the first that differs. The check on a world
  uses the first two only. Otherwise a creature could pass World Forge's check and fight differently.
- **The narrator is given what happened,** never the rules, and works out no number.

| Name | What it is |
|---|---|
| `max_points` | what this fighter's turn began with: the parts of section 2, added and capped |
| `points_left` | what remains this turn |
| `points` on an attack, item or ability | its price, in its definition; the kind's when it says none |
| `attacks` on a weapon or creature | the ways it strikes, each with a `mode`, `points` and, for a creature, its numbers |
| `a_turn` on an attack, item or ability | how often it can be used in a turn, when there is a limit |
| `unspent` | the defence a fighter's last turn left them |

- `fight()` splits in two. An action applies itself and takes its points. **Ending the turn** is a step of its own: it
  sets the defence, passes the turn and plays everyone else. Each place that calls `_advance` today goes through it, but
  for the two that give the turn back (section 3).
- **On a foe:** `struck_early`, set by its blows at a hero who leaves, and cleared as its next turn passes.
- **On any fighter:** `owed_a_turn`, set as they lose a turn, from a weakness or a stun, and cleared by the next turn
  they take. With `loses_turn` and the `stunned` condition it is the lock of section 6. Both notes are yes or no.
- **On the fight:** the hero's turn as one record: points at the start and left, blows struck, whether a striking
  ability and a weakness have been used, and what has been done and not yet told to the narrator. The grid's
  `tactical_state.movement_remaining` goes away.
- **The structured actions** gain "end turn" and "keep striking". The web's `movement_remaining` and `actions_remaining`
  become `points_left` and `max_points`, in the generated contract. The grid's copy of the path rules counts points.
- **The intent reading** learns "end turn" and "keep striking"; "defend" goes on meaning what the player expects.
- **World authoring:** the mark that prices are owed; prices on weapons, items and abilities, attacks on creatures,
  `points` as a gear property and a drug's effect, their checks, and the authoring prompt. The check on a creature's
  damage counts its whole turn.
- **Upgrades**, each once for a document, and each tried twice in a test:

| Version | Stored | In a running campaign |
|---|---|---|
| step 1 | `played_turns` | starts at the number `turn_count` has, so every cooldown stands |
| step 2 | the hero's turn on the fight; `unspent`; foes' doubled health; weapons' numbers without their kind's step | An open fight starts the hero's turn with all its points. Its foes' health and what they have left double together, and so does what is kept of a boss the hero left. Someone defending keeps their +2 until their next turn. A foe whose `weakness_lock` is shut gets `owed_a_turn` instead, unless its `loses_turn` is still set. Weapons are worked out again; what an author wrote is read as a four-point blow's numbers |
| step 7 | a drug's turns left | none is running |

- **No setting to turn points off** (Q-658). Two economies would mean balancing every world, weapon and ability twice.

## 10. Gates, and the build order

**Try it before building it into the game.** The rule is written on a branch and played by the simulation's heroes. It
merges only when the bands in [README.md](README.md) hold. If they can't be made to hold by changing the prices, the
plan comes back to the owner with the numbers.

**The edges kept by the edge plan's step 3 are measured again with points**, before this merges. Flanking, charging and
shooting beside a foe were tried on turns of one blow. One that no longer holds goes back to its number.

**The simulation** needs the edge plan's players (its step 2s), and these as well. Each is played by a strong, a
middling and a quick hero, at levels 1, 5 and 10, against one foe and several, armoured and not, with foes of one blow
a turn and of three:

- strike as often as possible, with a weapon of every price from 2 to 8;
- strike once and hold the rest; hold back every turn; charge whenever a foe isn't beside them, with 8, 10, 12 and 14
  points, against armour of 0, 2 and 4;
- strike and walk out of reach; shoot and walk away; step clear every turn;
- **strike a weakness that costs a foe its turn, walk off, and shoot until it arrives; then again**;
- step up to a foe that shoots and away again, then shoot; the same beside one that is shooting at a companion;
- try for the same foe's weakness eight turns running, alone and with one to three companions, beside it and from afar;
- shoot through a door and shut it, once doors can be opened on the map;
- walk in and out of reach of a foe that is fighting a companion; guard that companion;
- help themselves with an ability, then strike; a striking ability, then plain blows, with
  a weapon of 2 and of 8; a hindrance and a blow;
- several abilities that help or hinder in one turn, then a blow;
- a striking ability and a weakness in one turn; a striking ability and a bomb;
- one potion and a blow; two potions, and three at 12 and 14 points; a bomb and a blow; a potion and a bomb; one bomb
  of 8 points; two bombs and three, with the limit lifted; as many as fit of the cheapest potion and the cheapest bomb
  a world may write, at 2 points, for each number of points from 8 to 14;
- walk out of a ring of two, three and four foes, each with one blow and with three; leave and come back in one turn;
- walk and shoot over difficult ground, and round walls; fight foes that shoot;
- a drug, then strike; a drug in every fight; a hero with every extra point there is (14).

**And one fight with everything in it,** since most of these rules are tried above one at a time: a hero of 14 points
and a companion, against a foe that closes in, one that shoots, and one that is fighting the companion, on ground that
is partly difficult. The hero strikes a weakness, gets away over the difficult ground, and goes on from there. It is
played in **every order in which the four others can act** round the hero, 24 of them, each once with the hero first
and once last. Each order has some hundreds of fights, and averages are compared, all the orders together and then
each: another order rolls other dice, since the place in the order is part of the seed, so one fight each would show
only luck.

**What it measures:**

| Measure | What must hold |
|---|---|
| A sword struck as often as possible, at 8 to 11 points | Within three points in a hundred of today's share of fights won, and of health lost |
| Fights won, health lost and length in rounds, for each habit | The bands. No one habit is best against every kind of foe |
| **Each weapon price, over a whole fight**, averaged over heroes of 8 to 12 points | Against foes without armour, no price loses less than three quarters of the health a sword does, or more than a third over it. Against armour the dear ones come out ahead of the cheap. Each number of points is reported beside the average |
| What an ability's extra damage and a weakness each take off a foe, as a share of its health, and a charge at 8 points | Within a tenth of today's |
| What a bomb takes off a foe, as a share of its health, at 2, 4 and 8 points and at each rarity | Reported, since no bomb can be thrown today. The limit and the amounts are settled before the ammunition plan's step 7 |
| A charge at 10, 12 and 14 points, and against armour | No more damage than the same hero standing beside that foe does in a turn, but for its extra |
| Helping and hindering abilities used together | The bands hold; else one of each a turn |
| **Strong against quick**, at the same level, with the points spent on attributes equal. Damage dealt a turn, damage taken a foe's turn, rounds, fights won, and the same again without each of the things dexterity gives | Neither ahead by more than a tenth in health lost, averaged over the weapons. If one is, the owner chooses the cure with these numbers (section 3) |
| **The step from 11 points to 12** | Reported by itself, for each weapon |
| **What one more point is worth**, from 8 to 14 | Reported for each weapon. Fourteen points win no more than a third faster than twelve |
| A drug in every fight | Costs about what it earns: its price against the fight's reward |
| A potion in the same turn as a blow; two potions in a turn | Fights won with three potions rise by no more than a tenth. If the first fails, a potion costs 5. If the second does, one drink a turn, and that goes to the owner |
| A striking ability and a weakness in one turn, which can't be done today | The bands hold. On paper it takes 51% of a foe's health at level 5, where today's best turn takes 38%. If they don't, one or the other a turn |
| Two bombs in a turn, and three | The bands hold for a hero with three bombs; else the limit of one a turn stays |
| The most healing and the most damage that things used up can give in one turn, at each number of points and each price | Seven things at 2 points do no more than three and a half at 4. Three potions are held to the row above |
| Stepping up to a foe that shoots, and away again | Never better than the better of standing off and standing beside it |
| Leaving a ring of foes | Never better than standing in it, and stepping clear is better than walking out |
| How often a foe loses its turn or is hindered | No more than in the edge plan's own runs, and never two turns running |
| A weakness tried every turn, for eight turns | The bands hold, the foe takes at least half its turns, and the hero loses less health than one who never tries it. How much less is reported |
| The fight with everything in it, in every order | No foe makes more turns' blows than it had turns, counting those it lost, and one more for blows made early when the fight ends. Over all the orders together, getting away beats standing by no more than one in a hundred. A single order counts as standing out only past that and past three standard errors, since some hundreds of fights can't tell less. How far fights won and health lost differ between the orders is reported: acting first is worth something, as today, and what is looked for is an order that stands out |
| Striking and running, stepping clear every other turn, charging and stepping clear in turn, shooting and walking away | None beats standing and fighting, for the quickest hero against the slowest foe, with one to four blows a turn, and with foes that lose turns |
| Drawing a foe off a companion by passing it | No better than guarding, for the party's health |
| Q-656: the leaving blow as the whole turn's, as one blow, and at disadvantage | Reported, with how often leaving was the better choice |
| A polearm at two squares (Q-636) | Run again: a foe now takes one step and strikes |
| Commands a turn, and clicks a fight | Reported. Text fights should stay under two commands a turn on average, with "keep striking" |

**Tests of its own,** beside the usual suites (unit, playthrough, golden, PostgreSQL, lint):

- points: each step of dexterity, each extra and its cap, the cap of 14; a piece changed or a drug taken in a turn
  doesn't change that turn; a drug's three turns, begun before a fight and in one;
- each price: enough points, one too few, and none; a refusal changes nothing; a weapon, item or ability that names no
  price; one that does;
- a blow's share: each price, with and without strength, skill, a critical, armour and resistance, rounded once; what
  comes once a turn is doubled and not shared;
- a foe's blows at a hero who leaves: one, two and four; they stop if the hero falls, and the hero lies on the square
  they left from;
- **a foe that struck early doesn't strike in its next turn,** whether it acts before or after the hero in the order; it
  strikes in the turn after that; and the same when that next turn is lost, and with several foes left at once; a step
  within its reach draws nothing; leaving twice in a turn draws one; a stunned foe isn't marked; its dice aren't those
  of its own turn;
- a foe that can't strike runs, one that can doesn't, and one that shoots doesn't; a run over difficult ground, and one
  stopped by a shut door;
- **a foe that lost a turn** comes after the hero in its next and strikes, once: for a foe of 6, 8, 10 and 14 points, at
  one step, at the last its two runs reach (32, 32, 40 and 56 steps of the way) and one past that, where it only runs;
  over difficult ground, round a wall, and not through a wall, a shut door or someone; every square of its way is one a
  walk could take, and is shown; not a blow if it struck early; one that shoots stays and shoots; in a text fight too;
- **each row of section 6's table of the note** (`owed_a_turn`); a weakness tried eight turns running, against a lone
  foe and with one to three companions: it never loses two turns together; a stun in that time is refused, for the
  hero too, and the account says so;
- **reach and range:** stepping away from beside a gunman draws its shots, without the disadvantage of shooting so
  close, and it doesn't shoot in its turn; a step within its range but outside its reach draws nothing;
- foes' health is doubled once for the first foe, its group, a person, a called ally and an upgraded fight; never for
  those beside the hero, nor where the road weighs up two sides;
- **a boss left and met again, five times over,** keeps exactly the health the rule says, with odd numbers too, and its
  definition never changes; an upgrade run twice doubles nothing twice; a fight saved
  with a weakness's lock shut, before and after the turn is lost;
- two blows at one foe in a turn roll different dice; the first rolls today's; undo and a step don't change a roll;
- "keep striking" gives exactly what the same blows one by one give, and stops for each reason in section 4; undo takes
  back all of it;
- a second weakness in a turn does nothing, at another foe too, and a plain blow first doesn't spend it; a second
  striking ability is refused, and a helping one isn't; each is ready when it should be;
- a charge makes as many blows as the points pay for, armour against each; one at a foe beside the hero is an ordinary
  blow; one with a weapon that shoots is refused;
- each row of section 7's table, in a turn of one action and of four, and in a fight that ends in the middle of one;
- D9: steps on the grid and refused commands don't cool an ability, or lengthen the run of quiet turns;
- unspent points: none, just under half, half and all, with 8, 9 and 12; a lost turn; a charge; a foe of 8, 10 and 14
  points that names no attacks, after striking and after holding back;
- an item's share at 2, 4 and 8 points, for healing, restoring and a bomb; a 2-point potion for a hero with 18 health,
  wounded and not; a cure and a boost unshared; two kinds of bomb in a turn; a limit of one a turn, for an item, an
  ability and an attack; a foe's bomb isn't doubled;
- which attacks a creature uses, with every number of points left, with limits, and the same for blows made early; what
  the check on a world works out is what the fight then does;
- a run of sixteen squares with 6 and 8 points and twenty with 10; none by a foe beside its target, also one that can't
  pay for a blow; a fight that leaves the grid in the middle of a turn;
- a bundled creature fights as it does today, but for its health; one with three attacks strikes three times, and not
  after walking too far; a creature's numbers are never shared; the validator refuses one
  whose worst turn is over the band, though each attack alone is under it; a striker, an elder and a brutal champion
  aren't refused, and gain the same extra a turn with three attacks as with one blow;
- a new weapon, striking ability or thing to use without a price is refused, in a world with the mark and from the
  game master; a world without it is published, shared, installed and played, and loses nothing;
- the turn ends by itself on the grid with one point and no free square, and doesn't with one; each choice of the
  setting, also with "keep striking", and with a walk that leaves too little for a blow;
- a full ring, a wall, a corridor, difficult ground, a diagonal, and a corner that can't be cut;
- several foes with one way to the hero: never two on a square, whichever of them fall, flee or turn away first;
- a warning from the watch, and a fine part paid: the hero can still pay, and no one has acted in between;
- a fight that ends on the first action: the minute, the counters and the narration once, and no one else acts;
- undo after one action, after three and after the turn has ended: points, dice and results come out the same;
- one narration a round, holding everything the hero did, in order, and nothing that didn't happen;
- everything that takes the whole turn is refused after any other action, and no fight can get stuck by it;
- a direction given before a peak doesn't count as given after it, once the two counters differ.

**Models:** the game master's inventions, which must now name a price, and one that fits; the intent gate, for "end
turn", "keep striking" and "defend"; the narration gate, since the narrator is now given several actions at once; and
the latency gate, since a typed action still reads the player's words with a model.

### Build order

| Step | What | Needs | Size |
|---|---|---|---|
| 1 | `played_turns`, and D9 | | small |
| 2 | Points from dexterity, the turn split into actions and an end, prices, damage by price, foes' doubled health, unspent points, text fights; in the simulation first | 1, the edge plan's steps 2, 2s and 3 | large |
| 3 | The grid: points for squares, foes' own walk and run | 2, the edge plan's step 5a | large |
| 4 | What the player sees, and one narration a turn | 2, 3 | medium |
| 5 | Changing weapons for points | 2 | small |
| 6 | Prices and attacks in world data: weapons, items, abilities, creatures; the authoring prompt and World Forge; first weapons and creatures for the bundled worlds that use them | 2 | medium |
| 7 | Points from gear, implants and drugs | 2, 6 | medium |
| 8 | Aimed shots, bursts and other ways to use a weapon, if Q-663 says so; a plan of its own first | 6, ammunition | later |

### One order for the three plans

This plan, the edge plan ("edge" below) and [ammunition.md](ammunition.md), in the order recommended. Each line is its
own branch and review.

| | What | Step | Must come after |
|---|---|---|---|
| done | Armour counted once on sneaking; dice name their terms | edge 0 | |
| 1 | Cooldowns no longer run down on a grid step or a refused command (D9) | points 1 | |
| 2 | The rules coverage table | edge 1 | |
| 3 | One function for every d20, with advantage and disadvantage | edge 2 | |
| 4 | The simulation's players, and today's numbers | edge 2s | |
| 5 | Weaknesses, reeling, lost turns, and the edges to try | edge 3 | 3, 4 |
| 6 | Readied abilities; Story only costs nothing | edge 4a | 2 |
| 7 | Who is beside whom, from the squares | edge 5a | 4 |
| 8 | **Action points**, in text and on the grid, and for changing weapons | points 2, 3 and 5 | 1, 3, 4, 5, 7 |
| 9 | Reactions and step clear | edge 5b | 8 |
| 10 | What the player sees of all this | points 4 | 8, 9 |
| 11 | Prices and attacks in world data, with a price for every weapon, striking ability and thing to use in the bundled worlds | points 6 | 8 |
| 12 | Points from gear, implants and drugs | points 7 | 11 |
| 13 | Sustained abilities, the hindrance trial, stamina in a fight | edge 4b to 4d | 4, 6, 8 |
| 14 | Ammunition: types, buying it, weapons that shoot in the worlds | ammunition 1 to 3 | |
| 15 | Ammunition used up, picked up, thrown weapons, reloading | ammunition 5 to 8 | 4, 8, 14 |

- **Lines 7 to 11 reach players together,** so the first version anyone plays has real prices on the bundled worlds'
  weapons, and not only their kinds'. After line 7 alone, a hero could strike and walk off, and never be struck
  back. The simulation's word on line 8 waits for line 9 too, since it measures walking away and stepping clear.
- **Changing weapons is in line 8**, though it is a small step of its own. Until it lands, the gear panel changes
  weapons free, and in the middle of a turn that would let a hero strike with several.
- **Line 13 could come earlier,** right after 6, as the edge plan had it. What a sustained ability is worth depends on
  what a turn can hold, so its balance would then be worked out twice.
- **Line 14** depends on nothing. Its weapons get their prices with line 11, or their kinds' until then.

## 11. Owner questions

None is open.

### Decided

| Q | Question | Decision |
|---|---|---|
| Q-649 | **Are a fight's turns paid for in action points,** for movement and actions alike, with unspent points adding to defence? | Yes. Decided by the owner, 2026-12-18. |
| Q-650 | **Does everyone have the same number of points?** | No: points come from the character's attributes, and gear and drugs can add to them; each weapon and item has its own price. The owner's direction, 2026-12-18, as forwarded review 2 sets it out. The numbers named there (a 2-point revolver, a 3-point heavy pistol) are examples. |
| Q-653 | **A typed action doesn't end the turn,** with a button and words to end it, and a setting that can end it for the player, off at first? | Yes, as recommended. Decided by the owner, 2026-12-18. The setting keeps that choice and gains one more (section 4). |
| Q-654 | **A potion costs four points?** Today drinking is the whole turn. | Yes, as recommended, if the simulation holds; else five. Decided by the owner, 2026-12-18. It is now the price of one that names none. |
| Q-651 | **Unspent points give +1 defence when half or more are left, and +2 when all are,** whatever the number? | Yes. Holding back is then worth what defending is today, and a quick hero doesn't get more of it. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-652 | **No penalty on a second blow?** The second draft had one. | Yes, none. A blow's damage follows its price, so it isn't needed. But one striking ability and one weakness a turn, as today, since those aren't priced by the blow. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-655 | **Companions and foes strike as often as their points pay for?** | Yes. Today's creatures keep one blow until someone writes them more, and a foe's whole turn is held to its level's damage. They use their attacks in the order written. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-656 | **Asked again: a foe you walk away from makes the blows of its next turn at once, at full strength, and then only closes in?** Decided as one blow at disadvantage "if the simulation agrees". | Yes. For every creature there is today that is one blow a round, walking or standing, as Q-624 first had it. With disadvantage, striking and running every turn beats standing still for most heroes; with one blow only, it does against foes that strike several times (section 6). With it goes one more rule: a foe that has lost a turn has two runs' length in its next, and strikes. A foe that shoots does the same as one that strikes. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-657 | **Reactions stay free,** not paid from points saved? | Yes. Paying for them would ask the player to guess every turn. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-658 | **No setting to turn points off?** | None. It would mean balancing everything twice. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-659 | **The narrator speaks once a turn,** with a short result from the game after each action? | Yes. Otherwise a turn of three actions waits for a model three times. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-660 | **From 8 points to 12, by dexterity?** | Yes, as first values. A wider range (5 to 10 in the classic games) would make the quickest hero act twice as often as the slowest. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-661 | **Foes have twice the health in a fight,** since a hero now strikes about twice a turn? | Yes. On paper it gives today's fights back almost exactly. What comes once a turn is doubled with it: an ability's extra damage, a weakness's, a charge's and a bomb's. The alternative, halving every blow, doesn't work when a blow does 1 to 3. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-662 | **Gear +1, implants +1, drugs up to +2 for three turns, and never more than 14 in all?** | Yes. A drug counts from the next turn. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-663 | **Aimed shots and bursts?** | Later, in a plan of their own, after ammunition. The data has room for them from the start. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-664 | **May the highest rank in a weapon skill make that weapon a point cheaper?** | Not at first. It is the strongest bonus there is for a light weapon: 3 to 2 is half as many shots again. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-665 | **"Keep striking"**, one command for several blows at the same foe? | Yes. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |

Two of the ammunition plan's questions change with this: Q-641 (reloading: now recommended, as its last step) and Q-648
(changing weapons: four points, not the turn). And Q-636, the edge plan's polearm at two squares, comes back to the
owner with its new numbers, since a foe now needs one step and not a whole turn.

## 12. The risks, in one place

| Risk | What holds it |
|---|---|
| Cheap potions and bombs beat every weapon | They do their price's share; one bomb a turn; any item can have a limit; the most a turn can hold is measured |
| The same sum done twice, and differently | One module does it, everyone asks, and a test compares them |
| A foe kept from ever acting | It can't lose two turns running, whatever takes them; after one it makes up the run it missed, and strikes |
| Dexterity becomes the only attribute worth raising | The cap of 12; strong against quick is measured part by part, and the owner chooses the cure |
| The cheapest weapon wins | Damage, and everything added to it, follows the price; armour counts against each blow |
| Points pile up | A cap for each source, and 14 for all; a drug counts from the next turn |
| Striking and running | A foe left behind makes its next turn's blows at once; a foe out of reach runs; stepping clear takes the whole turn |
| A boss left and met again gains health, or loses some to rounding | Doubled once from its definition, and never turned back |
| Fights take many clicks | "Keep striking"; the turn ends by itself when nothing can be afforded; the setting |
| Worlds already made stop being balanced | Creatures keep one blow and their numbers; prices come from the kind when none is written |

## 13. Out of scope

- Firing modes and aimed shots, until Q-663's own plan.
- Points from level alone, and fewer points from wounds or load. Hunger and thirst count only as they wear dexterity.
- What a drug costs the body afterwards.
- Saving points to act in someone else's turn.
- A speed of their own for creatures.
- Foes that keep their distance or surround: how creatures fight is a plan of its own.
- Squares for companions.
- Several different actions in one typed line.
- Points outside a fight.

## 14. As built, and what was measured

**Steps 2, 3 and 5, with the edge plan's 5a and 5b** (branch `rpg-edge-coverage`, 2026-12-18), as one change, since
half of it would have let a hero strike and walk off unharmed:

- The sums are `rules/combat/points.py`. The hero's turn is a record on the fight (`combat.hero_turn`,
  `rules/combat/hero_turn.py`); what each action does is `hero_acts.py` and `ways_out.py`; the map the fight stands on
  is given to the rule as `world/tactical_field.TacticalField`. What an open fight holds changes shape with document
  version 59.
- **A knife costs 2, not 3.** At 3 a hero of 8 points strikes twice and leaves 2 points over, three quarters of a
  sword's damage, and the kit's hero starts with a knife. Over ten campaigns of 500 turns the reasonable player won 0.40
  of the starter world's fights, where the same ten won 0.57 before points. At 2 they win 0.60 there and 0.61 in
  Aurelia (0.73 before, over a third as many fights). Both are inside the bands.
- **One campaign is no measure.** A single lost fight early makes a poorer, weaker hero for hundreds of turns: ten
  campaigns on the same rules won from 0.33 to 0.73 of their fights. The playthrough's bands are now read from the
  median of twenty-eight (`rpg_balance_sim.typical`).
- **The late purse's floor is 100, not 200.** Over 42 campaigns each, Aurelia's middle hero kept 210 copper after 500
  turns before action points and 188 after, spending more (872 against 812) and winning more (0.65 against 0.62). So
  200 sat in the middle of what had always happened, and whether it held was chance.
- **Breaking away, and all that takes the whole turn, is refused once something has been done.** The line says so and
  offers the smaller thing.

**What the player sees (step 4).** The grid's view carries every square the points walk to, its price, whether a blow
could still be struck from it and how many blows going there draws (`TacticalField.choices`), so the browser's own
pathfinder is gone. The bar is `RpgActionPoints.tsx`; the cards show the price and refusal the server sends. A grid
command answers with the game's lines and the next cards, so what stands beside the map is never a turn old.

**Text fights** (`scripts/rpg_fight_players.py`, 180 fights a habit, hero alone, foes of the hero's level): striking as
often as possible wins 0.80 in 12 rounds, against 0.81 in 11 before points. Striking once and holding the rest wins 0.44, and every second turn 0.50. A weakness every turn wins 0.94 (0.92 before).

**Weapon prices** (`scripts/rpg_points_sim.py prices`, 120 fights each, a sword's numbers at every price), damage a
round averaged over heroes of 8 to 12 points, as a share of a sword's:

| Price | No armour | Armour 2 | Armour 4 |
|---|---|---|---|
| 2 | 1.12 | 0.83 | 0.87 |
| 3 | 1.01 | 0.91 | 0.79 |
| 5 | 0.94 | 1.05 | 1.15 |
| 6 | 0.90 | 1.07 | 1.28 |
| 7 | 0.87 | 1.09 | 1.39 |
| 8 | 1.01 | 1.28 | 1.71 |

So no price is out of its band, and the dear ones are for armour. From 12 points to 14 nothing grows by more than a
third, and from 11 to 12 a sword goes from 0.84 to 0.93 of its fights won.

**Strong against quick** (16 in one, 10 in the other): health lost, averaged over prices 3, 4, 5 and 8, is 0.44 and 0.41
in reach, 0.51 and 0.49 shooting. Neither is ahead by more than a tenth.

**One turn's ability and weakness together** win 0.94; the two by turns 0.94; blows alone 0.84. No limit is needed.

**On the map** (`map`, `ring` and `order`): standing and striking beats striking and running, stepping clear every other
turn, charging and stepping clear in turn, and shooting and walking away, for a hero of 8 points and for one of 12
against a foe of 6, with one to four blows a turn. A foe that loses turns doesn't change it. In a ring of two to four
foes, staying is best; stepping clear is as good as walking out, and better from a ring of four. In the fight with
everything in it, getting away is worse than standing in each of the 24 orders (0.90 to 0.97 of fights won, against 0.97
to 0.99), and no order stands out.

**Prices and attacks in world data (step 6).** An item's price is `points` on its definition (`a_turn` for a thing used
up), an ability's is on its row in the growth tree, and a creature's `points` and `attacks` stand beside its numbers in
the bestiary. Its snapshot keeps an item's price, so a campaign under way goes on as it was.

- The mark is `names_prices`, in the world's metadata from the day it is begun or forged and written into its canon as
  it is published. Publishing then refuses a weapon or a thing to use without a price (`play_section_checks.py`). An
  ability is asked as its tree is drafted: a tree adopted before goes on as it is.
- The worst whole turn asks `points.worst_turn` at each level the creature can be met at, after `numbers_at` has scaled
  it, as a fight does.
- World Forge chooses `action_points` for each thing from 2 to 8. The game master's items are refused without `points`.
- In the bundled worlds most things cost 4. A capstone costs 5 and a backstab 3; Brindle's Arc Baton costs 3. The Icefang Wolf bites
  twice for 7, where it bit once for 14; the Rootbound Knight has two attacks; the Sky Manta has 10 points and lashes
  twice. Vesper-9 names prices and has no weapons yet: they come with ammunition.

**Points from gear, implants and what quickens (step 7).** They are read as the hero's turn begins (`hero_turn.parts`),
each where its author wrote it:

- a worn piece's property `points` (`gear_properties.py`): no words give it and none is picked, so a good make alone
  never does;
- an augment's `points: 1` in the growth tree, kept beside the hero's augments as it is installed;
- a drug's `use: {effect: boost:points}`, +1, or +2 from rare upward; and an ability's `quicken`, +1, or +2 from tier 3.
  Both are the body's one boost of that name (`rules/combat/quickened.py`), so the largest counts. It waits an hour for
  a fight; the fight counts three of the hero's turns from the one after it was taken, and it ends with them, or with
  the fight once a turn has had it. While it runs, one as strong is refused, and kept.
- Nothing raises dexterity today, so there is nothing yet for the check to refuse as giving both.
- An item's authored `use` was never carried from a world to play; now it is, and one no rule knows keeps a world from
  publishing.

**A drug** (`drugs`, 180 fights each, a hero of 8 points): what a point is worth depends on the weapon, since only a
whole blow more counts.

| Fights won with a weapon of | None | +1 at 4 points | +2 at 4 points | +2, again as each ends | +2 before the fight |
|---|---|---|---|---|---|
| 3 points | 0.63 | 0.62 | 0.62 | 0.71 | 0.67 |
| 4 points | 0.74 | 0.76 | 0.76 | 0.70 | 0.74 |
| 5 points | 0.58 | 0.57 | 0.57 | 0.67 | 0.66 |

One drug costs a blow and earns about that. Taken again and again it wins eight more fights in a hundred at best and
costs a drug every four turns, and with the wrong weapon it is wasted. So it stays in its band, and needs no limit.

**What is used up** (with ammunition's steps): bombs, potions and reloading are measured in
[ammunition.md](ammunition.md), section 13. Neither bombs nor potions need a limit, and a pistol reloads for 3.

**Not measured:** a polearm at two squares.

## 15. Review record

**Agent review round 9 (2026-12-18)**, on the same draft: **satisfied.** Four minor points, all taken: the lock is
shut from the blow to the turn taken, by three things and not one, on any fighter (6, 9); the upgrade turns a shut
lock into the new note (9); some hundreds of fights can't show one in a hundred, so that is judged on all the orders
together (10); and a line of the edge plan that no longer happens is marked there.

**Agent review round 8 (2026-12-18)**, on the sixth draft: not satisfied, with one major finding and five minor ones.
It ran the models for catching up again, with a hero who sees first whether the weakness took hold, and agrees on two
runs. All were taken:

| Finding | Now |
|---|---|
| Stepping up to a gunman and away again would spoil its whole turn, each turn | Its early shots are ordinary ones (6), with a habit and a measure (10) |
| A foe of 10 or 14 points runs farther than 32 | Each tested at its own limit (10) |
| 24 orders with the same dice; one fight each | Not possible: some hundreds for each, and averages. Each order now has the hero first and last too (10) |
| Blows counted against turns fail when a turn is lost or a fight ends | The count says so (10) |
| A later stun: for whom, when refused, and with a weakness | One lock for everyone, refused as it is put on (6) |
| The comparing test asked more than the check does | Only what each uses, from real fights (9) |

**Forwarded review 5 (2026-12-18)**, on the fifth draft: the core stays; four points and one more scenario. It agrees
with every recommendation, Q-654, Q-656 and Q-660 provisionally. Each was checked in the code, in the edge plan and on
paper:

| Point | Sixth draft |
|---|---|
| The potion's least amount contradicts the price's share | **The rule was the one asked for:** the 10 first, then the price. But the sentence after it, on what would happen otherwise, read as if it were the rule. Written out in three steps, with the numbers for 2, 4 and 8 points (3) |
| A foe that loses turn after turn | The edge plan already keeps its weakness from costing it two running (Q-638), and this plan didn't say so. Now a table of every case, the early blows too. **Further than asked:** a stun that comes later must keep to it (6) |
| Catching up from any distance is too strong | Right. It is now an action of its own, two runs long, shown square by square. On paper that does all that "any distance" did, and one run doesn't (6) |
| A shooter that lost a turn shouldn't have to close in | It doesn't: it shoots (6) |
| Reach against a weapon's range | Two things, said apart. **A foe that shoots does make its shots early,** as ordinary shots; leaving it is then never better than standing (6) |
| A fight with several roles, in every order | Added. **An answer in part:** the orders can't have the same dice, or come out equal, since acting first is worth something. What must hold in each is said (10) |
| The same function for the check, the simulation and the fight | A rule now, with a test that compares them; for items and damage too (9) |
| An attack it can't pay for is passed over | Said (6) |
| The upgrade run twice on a campaign in a fight | It was there: each upgrade is tried twice (9, 10) |

**Agent review of the fifth draft (2026-12-18)**, round 7: satisfied, nothing major. In its own model, none of 1,050
ways of leaving beat standing with the new runs. Its eight minor points are all taken: healing's least amount comes
before the price's share; bombs can't be thrown today, and their limit is for all kinds together (3); a foe beside
someone who isn't its target may run (6); walking never ends a turn by the setting (4); no creature mixes blows and
shots, or the check on its worst turn would miss some (6); what the web is sent (9); and two wordings.

**Forwarded review 4 (2026-12-18)**, on the fourth draft: keep the direction; five points and some details. It agrees
with every open recommendation, Q-656 and Q-660 provisionally. Each was checked in the code and on paper:

| Point | Fifth draft |
|---|---|
| Cheap bombs and potions could beat weapons: seven bombs at 2 points | Right. What is used up does its price's share too, and may have a limit a turn. **Further than asked for bombs:** one a turn from the start, since three would fell a level 1 foe in one turn on paper. The simulation can lift it (3, 10) |
| A foe's run: sixteen squares, or where its points run out? | Sixteen, or two for each point if that is more, and never by a foe beside its target. The other sentence was wrong (6) |
| An old creature with ten points gets no defence for five left | The inconsistency was real. **The first of the two cures, not the second:** its one blow takes its whole turn, so nothing is left. With the second, giving an old creature more points would make it harder to hit every turn, for holding nothing back (5, 6) |
| When the early blows are set off; which attacks; several foes; foes that can't react; their dice | Each said. **How a creature chooses was said nowhere:** in the order its author wrote them, early or not (6) |
| A boss's health and halves | Whole numbers, the half rounded up. Checking found that it gets back half of all it is missing, not half of what that fight took, so it comes nearer to full each time, as today (3) |
| Doubling must not touch what a foe does to the hero | Said (3) |
| "Keep striking" with the setting "after a blow" | **A different answer:** the player asked for it, so it runs to its end, and then the turn ends (4) |
| The charge's extra; step clear's points; an ability that quickens; dexterity counted twice; "when I can't strike again"; limits on attacks; the order of entries for the narrator; "three attacks of 8" | All said or corrected (2, 3, 4, 6, 8) |
| One owner for the sums | Yes, a module of the fight's, which the check on a world and the screens ask (9) |

**Agent review round 6 (2026-12-18)**, on the same draft, read whole: **satisfied.** Five minor points, all taken:
creatures that name no attacks aren't checked, since a bundled one is above its band; a shared file is version 4 when
it holds any price; a new creature needn't name attacks; the door habit waits for doors; and two sentences from
earlier drafts.

**Agent review round 5 (2026-12-18)**, on the same draft: not satisfied, with one major finding and five minor ones.
Round 4's major finding is closed. All were checked and taken:

| Finding | Now |
|---|---|
| Checking the worst turn after rank and build would refuse ordinary creatures, since those are meant to pass the band | Checked before them (6) |
| A world file's version is worked out from what is in it, so it can't say whether prices are owed | A mark in the world's own data; starting a game never checks it (3) |
| After a lost turn: early blows as well, a field for it, "as if it charged", text fights | Each said (6, 9) |
| A creature with one cheap attack strikes more than once | "Strikes once a turn", not "has one attack" (6) |
| Open a door, shoot, shut it: 8 points, and no one can reach the hero | Shutting takes the turn (3) |
| The second model had fewer heroes and foes than claimed | The reviewer ran all of them: none of 980 is better than standing (6) |

**Agent review round 4 (2026-12-18)**, on the fourth draft: not satisfied, with one major finding and six minor ones. It
ran both models again and agreed that early blows shouldn't come out of a foe's points. All were checked and taken:

| Finding | Now |
|---|---|
| A foe that keeps losing its turn doesn't react, so a hero could strike its weakness, walk off and shoot for ever | A foe that has just lost a turn closes in from any distance and strikes in its next. **Further than asked:** within sixteen squares a hero with 12 points still gained a little; from any distance, nothing (6) |
| Early blows: a foe that shoots, one fighting a companion, the defence for points left, text fights | Each said (5, 6); drawing a foe off a companion is measured (10) |
| Where health is doubled, and that the obvious places are wrong | One step for every foe that joins, before a boss's kept health is read (3) |
| Ranks, builds and "brutal" add damage to each blow | Once a turn, as a boss's phase; the worst turn is checked after them (6; before them since round 5) |
| At levels 1 and 5 defence is worth as much as the points | Said (3) |
| Asking for a price would refuse worlds that exist | Only of worlds written from now on; a model check for the game master's (3, 10) |
| "After a blow" halves a sword hero's damage | The setting says so (4) |

**Forwarded review 3 (2026-12-18)**, on the third draft: a coherent system, to be kept; a fourth draft for five points.
Each was checked in the code and on paper:

| Point | Fourth draft |
|---|---|
| A boss that gets away could gain health each time | It couldn't be told from the draft, so it is written out, with an example. **A different answer:** nothing is turned back to the definition's size, since turning back is what rounds. Amounts as numbers are doubled, shares aren't (3) |
| A foe might strike as the hero leaves, and again with its whole turn | Right, and it was so. The blows are its next turn's, made early. **But not out of its points:** then a foe of many blows couldn't follow, and shooting and leaving would win. It still closes in (6) |
| Creatures' attacks need the same sums as weapons | The worst mix a creature can pay for is held to the band. **A different answer** on the share: a creature's numbers are what the attack does, so nothing is scaled, old or new (6) |
| The quick hero's gain may come from killing sooner, not from defence | True on paper, mostly. No cure is chosen before the simulation has measured each part; 11 to 12 is reported by itself (3, 10) |
| Running and difficult ground, foes that shoot, speed | Said (6). A run is at least sixteen squares, since a 6-point foe could be outrun by a hero with 13 or 14 |
| On the grid there isn't always a step for one point | One rule for both: the turn ends when nothing can be afforded (4) |
| A charge as one great blow gets round armour, and any weapon might do it | Right: up to three times as good against armour. **It is now as many ordinary blows as the points pay for.** Weapons that shoot can't charge today, which is said (3) |
| "Keep striking" against undo for each action; when it stops | Both said (4, 7) |
| New weapons should have to name a price | Yes, and striking abilities and things to use; the kinds' prices are for what exists (3) |
| The first version players get should have real prices | The bundled worlds' prices are in the same release (10) |
| Worn gear only with `points` written; one kind of bonus for drug and ability; helping abilities together; the order of rounding; criticals; the limits held by the rule itself | All said (2, 3, 10) |
| The setting's new words aren't what was decided | Both are choices now (4) |
| The run of quiet turns is confusing | Corrected: doing something sets it back, which the draft had wrong (7) |

**Agent review round 3 (2026-12-18)**, on the same draft: **satisfied.** Three minor points, all taken: a plain blow
doesn't spend the turn's weakness; companions have no abilities in a fight today; and a striking ability and a
weakness now fit in one turn, so that is played and has a cure (3, 10).

**Agent review round 2 (2026-12-18)**, on the same draft: not satisfied, with one major finding and four minor ones. The
other fixes of round 1 held. All were checked and taken:

| Finding | Now |
|---|---|
| "Once a turn" held for each ability, not for all of them: a light revolver could carry four, each with doubled damage | One striking ability and one weakness a turn, and no ability under 3 points (3, Q-652) |
| On the grid, a foe seen first starts two squares off, so it strikes at once | It starts where it can't strike that turn (the edge plan's table) |
| A knife's +1 to hit and a heavy weapon's −1 balanced a step in damage that is gone | Both go. Armour is shown at all three levels (3) |
| The charge couldn't meet its measure at 10 points or more; charging a foe beside the hero wasn't said | Measured at 8 points; that charge is an ordinary blow (3, 10) |
| A 7-point rifle as an example; fewer foes modelled than could be claimed | 8; the sentence covers every foe tried (3, 6) |

**Agent review round 1 (2026-12-18)**, on the third draft and everything changed with it: not satisfied, with four major
findings and eight minor ones. All were checked and taken:

| Finding | Now |
|---|---|
| With 10 points or more, a hero could strike, step clear, and never be struck | Step clear takes the whole turn, as the edge plan had it (3) |
| Full strength for the leaving blow only works against foes with one blow a turn; and a quick hero can outrun a foe for good | The foe strikes with its whole turn's blows; a foe that can't strike runs (6, Q-656). On paper leaving is then never better than standing |
| No price can meet the weapon gate at every number of points | The gate is on the average over 8 to 12, with each reported (10). Heavy weapons and crossbows cost 8, not 7 (3) |
| Doubled health halves what comes once a turn | An ability's extra damage, a weakness, a charge and a bomb are doubled too, and measured (3, 10) |
| Rounding each bonus favours the cheapest weapon | Added first, rounded once (3) |
| A sword's charge was worse than closing in and striking | It does the share of the whole turn's points (3) |
| A foe with ten points had +1 defence for nothing | Only for a turn in which it struck no one (5) |
| Hunger does take points away | Said, with the floor of 8 (2, 13) |
| The edges are tried on one-blow turns | Measured again with points (10) |
| The gear panel would change weapons free in the middle of a turn | Changing weapons moves into the same line of the order (10) |
| gear-and-items.md had no word of this | Pointers there |
| Prices a builder would have to guess: an ability with its own reach, an empty gun, a companion's numbers | Said (3) |

**Forwarded review 2 (2026-12-18)**, on the second draft: points should belong to the character and prices to the thing
used, as the owner wants. It rewrote the core of the plan:

| Point | Third draft |
|---|---|
| Points from an attribute, dexterity in our terms, not ten for everyone | Yes, 8 to 12, on our scale of 8 to 18 (2, Q-660) |
| Each weapon, item and ability has its own price, not a class's | Yes. The kind's price is only for what names none (3) |
| A list of attack modes | The data has it; the modes themselves are later (3, Q-663) |
| Gear, implants and drugs can add points, drugs from the next turn, with limits | Yes (2, Q-662) |
| No penalty on a second blow | Yes, **but something has to take its place:** damage follows the price, and so does everything added to it. Otherwise a strong hero's bonus, counted five times, makes the cheapest weapon the best (3) |
| Foes and companions strike as often as they can pay | Yes, with a foe's whole turn held to its level, and today's creatures left as they are (6, Q-655) |
| Unspent points counted by share | Yes (5) |
| A bar that fits the number of points | Yes (8) |
| A potion at 2 | **Kept at 4**, as the owner decided (Q-654): at 2, four fit in a turn, and a potion gives back 30% of a hero's health. An item may name another price |
| Not mentioned: a hero who strikes twice as often ends fights twice as fast | Foes have twice the health (3, Q-661) |

**Agent review, stopped part way (2026-12-18)**, on the second draft, when the direction changed. It gave no verdict.
What it had found about the parts that stay was checked and taken:

| Finding | Third draft |
|---|---|
| A direction's date and the last peak would have been counted differently, so the breath would always have been broken | Both read `played_turns` (7) |
| A warning from the watch doesn't pass the turn today; if it did, the hero could never pay | Those two cases give the turn back (3) |
| Between who is beside whom and reactions, walking away would have cost nothing | Those lines reach players together (10) |
| Striking and running beats standing, if the leaving blow is weakened | True on paper, for most heroes. Q-656 is asked again (6) |
| The polearm's gain (Q-636) is mostly gone, since a foe steps in and strikes | Said, and measured again (10, 11) |
| Not every reader of the turn counter was listed; the run of quiet turns reads none | Added (7) |
| The narration is keyed by the interaction, not by the turn's id | Corrected (7) |
| Undo skips a command with no words | Buttons send their words (7) |
| Walk plans: a fallen foe's square, and a second turn in one pass | Made as the turn ends; used once (6) |
| A typed "fall back" on the grid had no price | The whole turn (3) |
| On the grid a turn never ends by itself | Said (4) |
| The pathfinder's estimate | Said (4) |
| Doors had no price | 2 (3; shutting one takes the turn since round 5) |

**Forwarded review 1 (2026-12-18)**, on the first draft: the direction is strong; correct it, then have it reviewed
again before any build. It agrees with every open recommendation and with the build order. Each point was checked in
the code:

| Point | Second draft |
|---|---|
| A diagonal costs 1 in one place and, by today's numbers, 2 in another | It costs 1. The ground alone sets the price (2, 3). Corners can't be cut, as today |
| "Four points or fewer" assumes every foe's blow costs six | The walk and the blow must come to ten or less, in text too. Creatures have no weapon kinds today, so a definition may say quick, ordinary or slow (6) |
| A number isn't enough to walk by | A plan of the walk for each foe, made so that no two can clash whichever of them happen (6) |
| What counts as an attack; when damage is halved | A table, and the order: after armour and resistance (2) |
| A single knife blow may beat a sword in damage and defence | Yes, on paper at level 1. Damage taken is now measured, with the cures named (10) |
| Three cheap striking abilities in a turn | **A different answer:** they can't cost less than 5, so no turn holds more than two blows. And one ability can't be used twice in a turn, since its cooldown isn't over before the next (2, 7) |
| Piling up stuns and poison | **Nothing to pile up yet:** no ability stuns or poisons. Said, and left to the plan that adds them (5) |
| Two potions in a turn | Simulated. Five points each wouldn't stop it, so one drink a turn is the cure if one is needed (10) |
| A full inventory of what depends on a turn | Each reader of the counter, by name. Conditions already run by their bearer's turn. Looking found that commands which take no time share an id (7) |
| A fight that ends in mid-turn; the upgrade run twice | Tests (10) |
| One blow isn't one action, for foes and companions | Said (6) |
| "Strike and step back" might look as if both were done | The account says what wasn't (3) |
