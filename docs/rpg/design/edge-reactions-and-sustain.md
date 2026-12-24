# Advantage, reactions, sustained abilities and a rules coverage table

Status: **built, 2026-12-19 (the notes after section 8 say how; steps 5a and 5b are in
[action-points.md](action-points.md), section 14).** The plan's seventh draft took forwarded reviews 1 to 6 and passed
an agent's review in round 7 (section 11); Q-619 to Q-639 were decided by the owner 2026-12-18. The owner asked whether Omnix should adopt D&D 5e, after
looking at Open Game Master, which enforces the 5e rules. The answer was no: our rules fit our worlds better. Four
ideas were worth taking, and this plan takes them, with the eight defects found on the way:

1. advantage and disadvantage, on the d20 rolls that can have them (section 2);
2. reactions in grid fights (section 3);
3. one sustained ability at a time (section 4);
4. a table that says which rules the code enforces, and which test proves each (section 5).

**Ideas only.** No text, names, tables or numbers come from the 5e reference rules or from Open Game Master. If a
later change copies 5e text, it must carry the attribution its licence (CC-BY-4.0) asks for.

**What does not change.** Code rolls, seeded by purpose and turn, and decides what a roll means. The narrator phrases
the committed outcome. There are still no classes, spell slots, armour class or challenge ratings. Nothing here names
a genre or a world (AL021).

**Checked against** `main` at 39d2053286, and again at 34dd3f9bc5 (document version 57, with the storyteller's takes),
which is also the pushed `main`. The fight, ability and grid code this plan is about is the same in both.

Question numbers: Q-619 to Q-639. Q-640 to Q-648 are [ammunition.md](ammunition.md)'s and Q-649 to Q-665
[action-points.md](action-points.md)'s, so the next free number is Q-666. (Q-618 is taken on branch
`rpg-play-screen-look`.)

**Action points change parts of this plan.** The owner decided on 2026-12-18 that a fight's turn is paid for in points
(Q-649). Until that plan is built, what is written here stands; when it is, its words win where the two differ:

| Here | With action points |
|---|---|
| Defending might become an edge (2.2, Q-621) | **It stays a number, and step 3 doesn't try it.** Points left unspent are the defence |
| The hero's movement, 60 a turn (3.3) | One point a square, two on difficult ground |
| A typed move or blow that spends the turn (3.3) | It costs points, and the turn goes on. Falling back, breaking away and charging still take all of it |
| A foe's closing is its whole turn (3.3) | In a text fight, yes in effect. On the grid it walks, and strikes if the points left pay for its blow: three squares and an ordinary one |
| A blow at a hero who walks away, at full strength (3.1, Q-624) | Decided as disadvantage, if the simulation agrees (Q-656). A first model on paper doesn't agree, so the owner is asked again, and full strength is recommended, as here. The blows are those of the foe's next turn, made early, as many as it has; in that turn it only closes in. Every creature today has one, so that is what 3.1 says: one blow a round either way |
| A foe left behind closes from any distance (3.3) | It runs, if it can't strike that turn: sixteen squares, or two for each point it has if that is more, and half as far over difficult ground |
| The edges kept in step 3 (2.2) | Measured again with points, since they were tried on turns of one blow |
| A foe struck by a polearm from two squares away spends a turn closing (3.2, Q-636) | It takes one step and strikes, so most of the polearm's gain is gone. Measured again, and put to the owner again with the numbers |
| Seeing a foe first gives the hero a turn while it closes (2.2, Q-622) | The same, by where it starts: a foe that doesn't begin beside the hero takes the nearest free square from which it can't walk up and strike that turn, five squares off for an ordinary one. If there is none, 3.3's list goes on as written |
| Step clear is the hero's action and passes the turn (3.4) | The same: the whole turn, and only as the first thing done. Four points go on it, and the rest are squares |
| Using an ability takes the turn (4.4, 4.5a) | It costs the ability's points. One striking ability a turn, as today; others can go beside it. Counts of turns are still turns |
| A foe that has lost a turn runs up in its next, without striking (2.2, 3.3) | It comes after the hero, two runs long (32 squares or more), and strikes in that same turn. Otherwise a hero could strike the weakness, walk off free, shoot while it comes, and do it again |
| Only a weakness has the lock: a foe must act before it costs it another turn (2.2, Q-638) | One lock for anything that takes a turn, and for every fighter, so a stun added later can't keep anyone from ever acting. It is shut while `loses_turn`, the `stunned` condition or a new note, `owed_a_turn`, stands on them, and `weakness_lock` goes. Stunned and reeling at once can't happen then: the second doesn't take hold |
| A foe's reach is 1 (3.2) | The same for one that shoots: how far it can shoot is no reach. It makes its shots early, as one that strikes makes its blows, and without the disadvantage of shooting beside someone |
| A weakness struck is a lost turn (2.2) | The same, and one weakness a turn, as today: the first blow that tries one spends it |
| One blow a turn in the simulation's bands (7) | Two or so, and a foe's health doubled for the fight, so a fight is as long as today |
| Reactions and step clear are step 5b (8) | Built after the points are on the grid, so they are built once. Steps 5a and 5b and the points reach players together |

## 1. What the code does today

| Area | Today | Where |
|---|---|---|
| The d20 | One function can roll twice and keep the lower. Nothing can keep the higher | `rolls.d20` |
| Who rolls a d20 | 19 places. 4 call that function (a check, a blow, foraging, reading the sky). 12 call `deterministic_roll(…, 1, 20)`: initiative, fleeing (two), nerve (two), bribes, crafting, smuggling, work, gathering, two in politics. 3 use `rng_for`, all in exploring | `rules/` |
| Disadvantage | Parting blows only | `fight._strike` |
| A move on the grid | Spends movement and changes the map. It tells the fight nothing | `tactical.grid_move` |
| Who is beside whom | Each foe's `engaged` list. A grid attack adds to it; a grid move never changes it | `rules/combat/distance.py` |
| Where foes first stand on the grid | On the nearest free square beside the hero, even when the fight says no one is engaged | `foes_take_the_field` |
| Parting blows | When the party falls back or breaks away, from each foe beside someone | `rules/combat/fight.py` |
| Seeing the foe first | Foes start unengaged. That it happened is not stored | `distance.begin` |
| A lasting ability effect | Only one is kept: hindering a foe's blows for some turns. Several can run at once | `hindered` in `fight.py` |

### The eight defects

Found while checking, and part of this plan:

| | Defect | Fix | Step |
|---|---|---|---|
| **D1** | **Armour was charged twice on sneaking**: as the roll's own term "Armour" (Q-185), and again inside `checks._gear_help`. A penalty of 2 took 4 | The term is the one charge | 0, **built** |
| **D2** | **Dice did not name what makes up their bonus**: a check, crafting, work, gathering and breaking away showed only the sum. dice.md says checks name it | Each of these dice carries its terms, and tests hold that they add up to the bonus. The hero's initiative die still names none: step 2 | 0, **built** |
| **D3** | **Walking away on the grid does nothing.** A foe beside the hero still counts as beside them after they move six squares off. On its turn it strikes, and is then drawn next to them | Who is beside whom is read off the squares (3.3) | 5 |
| **D4** | **29 of the 72 active abilities in the three bundled worlds have no effect any rule keeps.** They cost stamina or power, start a cooldown and give a little practice. "Silver Tongue" says +3 to the next persuasion, and no check reads it. 19 of them help a check; 10 only reveal a clue or warm a relationship | 19 get the effect they promise (4.1). 10 say "Story only" and stop costing anything (4.5) | 4a, 4b |
| **D5** | **Four abilities say they sharpen the hero's blows for two turns, and don't.** Gatebearer sharpens only the blow it makes itself. War Cry, Adrenal Surge and Know Their Weakness make no blow, so their bonus goes nowhere | Sustained: every blow while held (4.1) | 4b |
| **D6** | **A weakness can be struck every turn, and a lone foe then hardly ever acts.** In 40 test fights of ten turns, the same foe landed 429 blows on the hero, or 45 when its weakness was struck each turn | A foe that has lost a turn acts before it can lose another (Q-638) | 3 |
| **D7** | **With a companion, striking a weakness often does nothing.** "This foe loses its turn" is one note on the whole fight, and whoever acts next clears it. Tested: alone, the foe lost its turn after all 345 such hits; when a companion acted first, after none of 155 | The note belongs to the foe (2.4). It lands with D6, since alone it would make the lock worse | 3 |
| **D8** | **Restoring stamina does nothing in a fight.** Make Camp, Living Weave and Second Life give it back only outside one | The fight restores it, up to the hero's maximum (4.5a, Q-639) | 4d |

## 2. Advantage and disadvantage

### 2.1 The rule

- An **eligible d20 roll** may have an **edge**: a named cause that gives advantage or disadvantage.
- With **advantage** the d20 is rolled twice and the higher kept. With **disadvantage**, the lower.
- **Causes never stack.** Two causes of advantage are one advantage. Advantage and disadvantage together cancel,
  however many of each, and one die is rolled (Q-620).
- A natural 20, a natural 1 and a critical are read from the die that is kept.

**Eligible** means one of the 19 rolls in section 1. All of them go through the same function, but only blows and the
eleven check kinds have causes in this plan; the others roll one die until a rule names a cause for them. Percentage
chances (whether an encounter comes, who notices a theft), damage, and the d10 a fallen hero rolls for a mortal wound
never have an edge.

### 2.2 What is a number and what is an edge (Q-619)

The rule that keeps the two from piling up:

> **A number is what lasts: who you are, what you carry, how your body is, how someone feels about you, how hard the
> thing is. An edge is the situation of this moment. One cause is one or the other, never both.**

An edge is strong. For a hero with +3 on a moderate check (13):

| | Strong success | Success | At a cost | Failure |
|---|---|---|---|---|
| plain | 30% | 25% | 20% | 25% |
| +2 | 40% | 25% | 20% | 15% |
| **advantage** | **51%** | **29%** | **14%** | **6%** |
| −2 | 20% | 25% | 20% | 35% |
| **disadvantage** | **9%** | **21%** | **26%** | **44%** |

So an edge is worth about twice what a 2 is worth, and it must be rarer. This is why trust stays a number: a friend
would otherwise almost never refuse.

**Five candidates to become an edge** (Q-621), four of them still to be tried, each replacing its number. None is
settled by this table: each is changed alone, simulated, and kept only if the bands hold. One that fails keeps its
number, and the result is written here.

| Cause | Today | Candidate |
|---|---|---|
| Shooting while a foe stands beside you | −2 to hit | disadvantage |
| A companion ordered to flank | +2 to hit | advantage for that companion |
| Trying the same thing again, here, within two hours | +2 difficulty | disadvantage |
| Defending. **Not to be tried: it stays a number** (Q-649) | +2 defence | blows at you have disadvantage |
| Having charged | −2 defence | blows at you have advantage, until your next turn |

A parting blow when the party falls back or breaks away has disadvantage today, and keeps it.

**What the simulation decided (2026-12-18, `scripts/rpg_fight_players.py`, 60 seeds over three foes of the hero's
level, alone and with two companions).** Each was changed alone.

| Candidate | Alone | With two companions | Came up | Decided |
|---|---|---|---|---|
| Shooting beside a foe | win rate 0.76 → **0.54**, 13 → 17 rounds | 0.98 → 0.97 | every shot | **Stays −2.** A lone archer would lose almost as often as they win |
| Flanking | no companions | every companion flanking: 0.98 → 0.98, 5 → 4 rounds, foe's blows 4.85 → 4.32 | 51% to 100% of the companions' blows | **An edge** |
| Trying again | a check's failures: 34% the first time, 42% with +2 difficulty, 49% with disadvantage; strong successes 21% → 14% | | every second try | **An edge.** Trying the same thing twice should rarely be the answer, and no band covers it |
| Having charged | 0.62 → 0.62 | 0.95 → 0.95 | never alone, 5% of the foe's blows beside companions | **Stays −2 defence.** It hardly comes up in a text fight, so it isn't measured; tried again once a charge is worth its points |

**New causes** (Q-622):

| Cause | Effect |
|---|---|
| Your party saw the foe first (a scout ahead, a ready watch) | the party's first blow of the fight has advantage |
| A foe is reeling from its weakness | blows at it have advantage (how long: Q-637) |

**Seeing the foe first** needs a record, because nothing keeps it today. The fight stores `party_saw_first` when it
opens. This is not the opposite of `surprised`, which puts the foes first in the order when the party is caught
asleep; the two stay separate. The **first blow** is the first attack made by the hero or a companion, whoever acts
first: an attack, a charge, a shot or an ability that strikes. Making it spends the edge, hit or miss. Moving,
defending or using an item doesn't, and neither does a reaction.

**Reeling, as Q-622 words it, would not help the hero.** "Until it loses its turn" is over before the hero acts
again: the foe's skipped turn comes between the hero's two blows, so only companions who act in that gap would gain.
Q-637 lets it last through the hero's next turn. It ends once that turn **has been resolved** (taken or
lost), not when it begins, so companions acting in between gain too, and so does the hero's follow-up.

**It must not feed itself** (Q-638). Striking a weakness already takes a foe's turn on every hit (D6), and advantage
would make the next hit likelier. So each foe has a **lock**: from the hit that costs it a turn until it has taken one,
its weakness can't cost it another turn **and can't start or lengthen its reeling**.

| Event | Result |
|---|---|
| The hero strikes the weakness | The foe will lose its next turn. It is reeling. The lock is set at once |
| The foe's next turn comes | It loses it, **once**: the note is used up as the turn is lost. The lock stays |
| The weakness is struck again before the foe has acted | No lost turn, and reeling is not renewed |
| The hero's next turn has been resolved | That foe's reeling ends **before anyone else acts**, whatever the hero did with the turn. A companion later in the same round gets nothing from it |
| In that turn the hero struck another foe's weakness | The first foe stops reeling. The second reels until the hero's turn after |
| The foe takes a turn | The lock clears as that turn ends |
| The weakness is struck after that | It works in full again |

- **Any turn the foe takes clears it**: striking, closing in, calling an ally, or trying to flee and failing. **A turn
  it loses does not**, whatever took it (stunned or reeling).
- **Stunned and reeling at once is one lost turn, not two.** It uses up both causes, and the lock stays.
- **Reeling says when it ends.** It is stored on the foe as the round whose hero turn ends it, the one after the round
  of the blow. The hero has exactly one turn a round (checked over 840 of them), so no counter is needed and nothing
  clears every foe's reeling at once.
- The lock covers the lost turn and the reeling, nothing else. A weakness whose effect is extra damage still does the
  damage each time, and one that breaks a foe's nerve still does.
- Companions share one reeling foe. They can't add to it: only the hero's blow can use a weakness.

**What stays a number:** skill, attribute, level and gear; trust; wounds, fatigue, load and armour; a companion's help
on a check; cover, darkness and weather, which come in steps an edge would flatten; boosts and rites; the amounts
abilities carry; and the campaign's check setting.

### 2.3 What the player sees

- **The offer** (Q-124) says which die will be rolled and why, before the click: "Roll 2d20, keep the higher ·
  the troll is reeling". When causes cancel it says so: "One die: the troll is reeling, but it stands beside you as you
  shoot".
- **The dice:** both tumble and land, and the one not kept is dimmed. With several causes, each is named.
- **The line:** `You try to sneak: d20 8 (8 and 14, disadvantage: tried again) + 1 = 9 against 13, a success at a
  cost.`
- **A screen reader** hears both dice, which was kept and why.
- The offer never shows either roll, as now. Enemies' dice stay hidden (Q-125): only the log line says a blow was made
  at disadvantage.

### 2.4 In the code

- **One low-level roll both sides can import.** `rules/rolls.py` already imports the fight's `runtime_core`, and
  `runtime_core` rolls initiative itself, so initiative can't call `rolls` without a circle. The seeded roll and the
  kept-die rule therefore move to `foundation/core/` (a small module that imports nothing from `rules`).
  `runtime_core` re-exports `deterministic_roll`, so its callers stand. `rolls.d20` stays the rules' door to it.
- It takes the first roll, the second roll's seed and the causes, and returns the kept roll, the other roll and the
  edge. **The first roll keeps the seed it has today**, so a roll with no edge is exactly today's roll, and the
  published-world golden moves only where an edge applies.
- **The second roll has a seed of its own**, built as a parting blow's is today, and is drawn only when there is an
  edge. The three places in `exploration.py` draw from an `rng_for` stream: they keep their first natural roll, and
  the second never comes from that stream, which would shift every later draw.
- A test fails on any d20 in `src/app/apps/rpg` that doesn't go through it.
- The offer's and the turn's die (`rules/dice.py`, `DiceRoll`) gain `edge`, `other` (the roll not kept, never in an
  offer) and `edges` (the causes), and the generated web contract follows.
- `CheckResolved` and a blow's log entry gain `edge` and `other`, kept only when there is one.
- **A lost turn is kept on the fighter who loses it**, not on the fight: `loses_turn`, set by a weakness as it is struck
  and by the `stunned` condition as that fighter's own turn starts. The fight's one `pending_skip_turn_actor_id`, which
  both write today, goes away (D7). Reeling and its lock are kept on the foe: `weakness_lock` and `reeling_until` (a
  round).
- **Nothing in play stuns anyone today.** Creatures' rows name the `stunned` condition, but no rule puts it on a
  fighter. Its rules here are tested by planting it.
- **A stunned hero's lost turn** is part of step 3. Today it is never lost: `_until_hero` stops at the hero before
  reading the note, and the hero then acts as usual. Instead, the turn is lost **as it comes up**, in the same pass
  that plays the foes' turns: the note is used up, the hero's reaction doesn't come back, the turn counts as resolved
  (so reeling ends), and the pass goes on until it is the hero's turn to act, however many join on the way. Today it
  stops after twice the number in the order, counted as it starts, so one called ally would leave the fight on someone
  else's turn. The account says "You are stunned, and lose your turn". So the player is never asked for an action that
  would then be thrown away, and nothing can be paid for one.
- If a retry becomes an edge, it stops raising the difficulty. That also ends a small oddity: a retry pays more
  practice than a first try today, because the practice is worked out from the raised difficulty.

## 3. Reactions in grid fights

### 3.1 The rule

- **A fighter can react once between the starts of their turns.** The reaction comes back at the start of the next
  turn they actually take. A turn lost, by being stunned or by reeling from a weakness, gives nothing back.
- **No reaction** for anyone stunned, reeling, breaking, yielded, fled or down.
- A reaction is one of two things, and happens by itself (Q-625):
  - **A foe's:** the hero moves out of that foe's reach. It strikes as they leave.
  - **The hero's:** a foe in reach of the hero's weapon (3.2) flees, or in a text fight leaves them to turn on someone
    else. The hero strikes as it goes, by what they hold (below). On the grid a companion has no square, so a foe that
    turns on one has not moved: it stays beside the hero, and there is no blow.
- **A foe that tries to flee provokes the hero's reaction before it leaves.** If the blow brings it down, it does not
  flee. Otherwise its flee roll resolves. The attempt is what provokes: one that fails has still cost the hero their
  reaction, and the foe stays beside them.
- **The blow is an ordinary one:** wounds and criticals count, and **a guard takes it for the one they guard**, as
  with any blow. It has no edge of its own (Q-624), and takes no account of cover: foes' blows take none today, and
  the map can't be asked when the hero's comes. The hero's reaction counts for no extra practice, and can't use a
  weakness.

**What the hero holds decides their reaction:**

| In hand | Reaction |
|---|---|
| A melee weapon, or nothing | A blow with it |
| A thrown weapon | A blow by hand with it. It isn't thrown or used up |
| A weapon that shoots, and can shoot now | None |
| A weapon that shoots, with no ammunition left ([ammunition.md](ammunition.md)) | A blow as with bare hands |

"Can shoot now" is yes for a weapon that needs no ammunition, for every shooting weapon when the campaign doesn't count
it, and for all of them until the ammunition plan is built. `distance.ranged_item` can't answer this: thrown weapons
carry the `ranged` tag too, so it calls them weapons that shoot. Reactions ask a function of their own.

**Why a foe's blow on the grid is not at disadvantage,** when falling back's is. Falling back costs the party its
turn. On the grid the hero moves and still acts. A foe left behind spends its next turn closing, so a full blow keeps
moving away equal to standing still: one blow a round either way. At disadvantage, stepping away every turn would
always be right.

### 3.2 Reach

Reach is measured between footprints, as `grid_attack` measures it, so a large creature would reach from all of its
squares. Today every foe fills one square: the grid can hold larger ones, but no creature says it is larger.

| Who | Reach |
|---|---|
| A foe | 1. Creatures have no reach of their own in the data |
| The hero, reacting | the weapon's: 1, or 2 for a polearm |

**A polearm at two squares** changes something. Today a grid blow puts the two beside each other at any reach. With
engagement read off the squares, a foe struck from two squares away is not beside the hero, and must spend a turn
closing. That is a real gain for polearms, so it lands only if its own simulation holds (Q-636).

### 3.3 Moving has to mean something first

Reactions are worth nothing while D3 stands, so this comes with them.

**On the grid, the squares say who is beside the hero:** a foe is, when the hero is within its reach. What a foe's
list says about companions is left alone.

**A foe whose target is a companion** has nowhere to walk to, since companions have no squares. It fights them as in a
text fight, and the grid invents nothing:

- Closing on a companion takes its turn and puts them on its `engaged` list. It keeps its square.
- The hero stays on that list for as long as the squares say so. Today, closing on a companion takes the hero off it.
- Changing target is not moving: no one reacts to it, in either direction.
- If it turns back to the hero and they are within reach, it strikes. If not, it must close, as any foe does.
- The hero walking out of its reach draws its blow, whoever it was fighting.

**There is one answer, and everyone asks for it the same way.** The fight's rules can't see where the hero stands (that
is the map's), so the answer is written, not worked out by each reader:

- `distance.read_squares(combat, hero_cell, ways, seen, reach)` writes the hero's part of every foe's `engaged` list
  from the squares, and marks each foe that is cut off (`cut_off`). `ways` is what the map says: which foes have a way
  to the hero over the ground; `seen`, which the hero can see; `reach`, how far their melee blow goes. In a grid fight
  only one other thing writes it: a foe closing on the hero puts them on its list, until the squares are next read and
  correct it. The two places where a grid blow writes it today no longer do.
- It runs whenever a square or a door changes: as the fight opens, after the hero moves or opens or shuts a door,
  after the foes take the field.
- Every reader goes through `distance`: whether a melee blow is allowed in a text fight, the penalty for shooting
  beside a foe, whom the hero strikes by default, whether a foe must close, breaking away, parting blows and
  reactions. One reader goes round it today (`tactics.foe_target`, which reads the list itself), and a test keeps any
  other from doing so.
- **Whether the hero can strike a foe on the grid is another question,** since a polearm reaches one that isn't beside
  them, and a spell one across the room. The second table below answers it, for a click and for words alike.
  Today words get no check of squares, sight or cover at all.
- **The hero's reaction comes in the middle of the foes' turns,** when the map can't be asked, so `read_squares` also
  marks each foe the hero's melee blow reaches (`in_reach`): near enough, and in sight, so never through a wall. A foe
  beside the hero always counts as in reach, one that has just closed included. In a text fight, beside is the only
  reach. The squares are read again when the hero changes weapon.
- **Typed moves move on the grid too, and cost what the same move costs there.** Today "fall back" typed in a grid
  fight leaves everyone on their squares, so the squares would put the foes straight back beside the hero.
  - **Every typed move uses the map's own path and the movement the hero has left**, as a click does: never through a
    wall, a shut door or anyone's square, and no further. A charge gets nothing extra.
  - Leaving another foe's reach on the way draws its blow, and asks first, as the same move on the map does (3.5).

| Typed | Where to | If the movement left isn't enough | The turn |
|---|---|---|---|
| "Fall back" | Step clear (3.4), to the nearest square out of every foe's reach | Refused: there is no going half way. "You can't get clear of them this turn" | Spent, unless refused. A foe beside a companion still strikes the companion as the party falls back, as in a text fight |
| "Close in" | The nearest square from which the hero's hand weapon reaches the foe | They go as far along the way as they can, and are told how far is left. Refused only with no movement, no way, or a foe already in reach: "You can reach it from here: strike it". With no foe named, it is the nearest one not in reach | Not spent, as for a click. The hero can still act |
| "Charge" | The same square, and then the blow | Refused: "They are too far off to charge". Closing in first is offered | Spent with the blow, unless refused |

A refusal spends nothing, not even movement. **A charge is one when the hero moved at least one square for it**; then it
hits harder and leaves them open, as in a text fight. Without a step it is an ordinary blow. Today's test is whether
the two were beside each other, and on the grid they are by the time the blow falls.

**Whom the hero can strike on the grid:**

| The hero uses | Reaches | With no foe named |
|---|---|---|
| A melee weapon, bare hands, or a thrown weapon by hand | Its reach in squares, 1 or 2, and in sight | One beside them, else one in reach |
| A shooting weapon, or a throw | Its range in squares, in sight, with cover | The first foe they can hit, in the fight's order |
| An ability with a reach of its own | That comes first, whatever is in hand. `melee`: the reach of a melee blow with what they hold. `ranged`: any foe in sight, with cover. A number: that many squares, in sight | As for a melee blow or a shot, whichever it is |
| An ability that names none | As the weapon in hand | The same |
| An ability that strikes no one | Not checked, as today | As today |

Cover counts for every blow the hero makes on their own turn on the grid, melee too, as for a click today.

Far Step, paid in mana, must go on reaching across the room with a sword in hand. `in_fight` turns an author's number
into `melee` or `ranged` today; it keeps the number too. ([ammunition.md](ammunition.md) later adds that a ranged
ability not paid from the power pool needs a weapon that shoots.)

The order is:

1. **The fight opens.** A foe the fight does not count as beside the hero starts **out of** reach, not next to them as
   today. Otherwise a party that saw the foe first would still start surrounded.
2. **The hero moves.** Reaction blows fall as each foe is left, then the squares are read. A foe left behind is no
   longer beside them; one they stepped next to is.
3. **The foes act, in their order.** A melee foe not beside its target closes on it, and that is its whole turn, as in
   a text fight (combat.md, part 3). A foe that shoots, shoots, and does not close. One that closes on the hero
   counts as beside them at once, so if it acts again before the foes take the field (a stunned hero's lost turn), it
   strikes. A foe the last reading of the squares marked as cut off doesn't close, so it can't strike through a wall.
4. **The foes take the field.** Only a foe that closed on the hero walks up. Today every foe does, archers too.
5. **A foe that found no square, because the ring is full,** stays where it is and is not beside the hero. Its turn is
   spent, and it tries again on the next. Otherwise it would strike from across the room, as it can today. One cut off
   by a wall waits until a reading of the squares finds a way.

**Where a foe starts, when the room is small or crowded.** Today it takes the nearest free square, even one behind a
wall, and if none is free it has no square at all: no one can see it, and a grid blow at it checks neither reach nor
cover. Instead, the first of these that exists, the nearest square first and ties by row and column. "A way" here is
over the ground, whoever is standing on it: a crowd is not a wall.

1. a free square out of the hero's reach, with a way to the hero;
2. a free square within reach, with a way to the hero. The foe is then beside the hero, because the squares say so. A
   party that saw it first still has its first-blow edge;
3. none: it waits off the field. It is beside no one, and neither strikes nor can be struck. It tries again each time
   the foes take the field.

A foe never starts behind a wall or on someone else's square.

**Waiting is not the same as being cut off,** and only waiting can end in a text fight:

| | What it is | What happens |
|---|---|---|
| **Waiting** | It has no square, because every square with a way to the hero is taken | Below |
| **Cut off** | It has a square, and a wall or a shut door lies between. This is someone who was already standing there when the fight began, or a foe the hero has shut out | It stays on its square and on the map. It can't close, and can be shot if it is in sight. The fight stays on the grid, so the wall goes on counting |

A foe that enters is never placed beyond a wall, so nobody waits *because* of one. If only cut-off foes are left, the
hero can go to them, shoot, or break away. A foe that bars escape doesn't while it is cut off, so no fight can be
stuck.

**When no foe is left on the field and those waiting still have no square, the fight leaves the grid.** This can happen
as the last foe on the map falls, or at the very start. A cut-off foe counts as on the field. **From then on it is a
text fight until it ends, and never goes back**, whoever joins or falls:

- those foes are ordinary opponents: they can be struck, and they act. Each starts beside no one, so a melee foe's
  first turn goes on closing;
- the grid's commands are refused with no turn taken, and say so: "There is no room to fight this out on the map: say
  what you do";
- no one reacts to the change, and nothing is lost: health, conditions, turn order and the round carry over.

It is tried in the same turn the last foe falls, so there is never a turn in which the hero has no one to fight.

### 3.4 Step clear (Q-626)

A new grid command, for leaving without being struck. The button says exactly what it costs:

> **No foe strikes as you leave. This is your action: the enemies then take their turns.**

The hero moves to a square out of every foe's reach, within the movement they have left; a square still in reach is
refused, with no turn taken. It moves the hero alone: companions stay beside the foes they were beside. No one reacts,
and the turn passes through the fight as any other action does. Foes left behind close; foes that shoot, shoot. In a
text fight, "fall back" and "break away" work as they do today.

### 3.5 What the player sees

- Squares that would draw a blow are marked, with a count: "2 foes would strike".
- A move that draws a blow asks once, naming them: "The wolf and the troll will strike as you go. **Move** · **Step
  clear** · Stay". Until the player chooses, the server refuses the move with no turn taken. The confirmation names
  the foes the player was shown; if they are no longer the same, it asks again.
- A hero brought down while leaving falls on the last square before they left that foe's reach. The rest of the move
  doesn't happen, and the fight ends or goes on as with any other blow.
- The hero's own reaction shows its dice, labelled "As it leaves · the wolf".

### 3.6 In the code

- The fight owns the blows. `fight()` gains two actions: `step_away`, with the foes left, which returns their blows
  and does not pass the turn; and `step_clear`, which makes none and does pass it.
- `grid_move` finds the path, lists the foes in the order the path leaves them (those left at the same square, in
  initiative order), asks the fight, cuts the path short if the hero fell, and only then makes the map's event. **The
  shortened map event and the fight's changes commit together, or neither does.**
- A participant gains `reacted`, set when it reacts and cleared when its turn starts and is not lost. Both
  ways of losing a turn, the `stunned` condition (`runtime_turns._start_turn`) and a weakness, set the same
  `loses_turn` (2.4), and both are tested. An open fight from before has no one who has reacted.
- The fight gains `off_grid`, set when it leaves the grid and never cleared. The foes' squares are dropped with it, and
  `foes_take_the_field` and `read_squares` do nothing from then on, for newcomers too.
- `_strike` redirects to a guard only for the kinds `attack` and `parting_blow` today. `reaction` joins them.
- The hero's reaction to a foe that flees happens in text fights too (Q-627). **Foes flee by two routes, and both need
  it before their roll:** a broken one in `nerve.flee`, and a badly hurt one inside `fight._behaves`. A foe whose nerve
  breaks at once from a weakness (`morale`) is gone with the hero's own blow, and draws no second one.
- What else reads a fight's last blow must not mistake a reaction for the hero's action: what people remember of a won
  fight (memory.md), the crime rules and weapon practice. Each gets a test.

**Limits.** Companions have no squares of their own in a fight, so they neither make nor draw grid reactions. Foes have
no movement allowance: one that closes gets there if there is a way. Both are a later plan's.

## 4. One sustained ability at a time

### 4.1 What the worlds' abilities do today, and what they become

Today an ability's effect is over as soon as it is used, except hindering. Two kinds are added. Both read data the
worlds already have, so no bundle changes.

- **Readied:** it helps the hero's next check of its kind ("+3 to the next persuasion"), then is spent.
- **Sustained:** it lasts while the hero holds it, **and they can hold only one.** An ability is sustained when its
  author says so (`sustained: true`), or when an effect on checks or the hero's own blows lasts two turns or more: 13
  of the 72. Another 12 last two turns and only hinder a foe. They work today, and stay as they are (Q-635).

There are four groups, and they don't carry the same risk, so they don't land together:

| Group | How many | Today | Becomes | Step |
|---|---|---|---|---|
| **Readied** | 11 | nothing | spent by the next check of its kind | 4a |
| **Story only** | 10 | nothing | says so, and costs nothing | 4a |
| **Sustained, for checks or the hero's own blows** | 12, and half of War Cry | nothing, or only the ability's own blow | lasts while held | 4b |
| **Hindrances** | 12, and the other half of War Cry | **works**: two turns, several at once | unchanged; a held version is only tried in the simulation | trial, Q-635 |

The first three repair what players already pay for. The last already works, and changing it would cut both ways: a −2
held ten turns is much stronger against one boss, and holding only one is much weaker against a group. So hindrances
keep today's rule, and don't count as the one ability held. War Cry's bonus to blows is held; its hindrance runs its
two turns.

The 25 that last two turns or more, by group (* also strikes):

- **Checks (9):** Blink, The Road Between, Shared Resonance, First Echo, Smoke and Mirrors, Arcane Mastery*, Living
  Legend, Talk to the Moth, Everyone Remembers You.
- **Own blows (3):** Gatebearer*, Know Their Weakness, Adrenal Surge. **Both (1):** War Cry.
- **Hindrances (12):** Hold the Gate, Pride of the Wall, Ward Weave, Thornwall*, Shield Wall, Champion, Pinning Shot*,
  Frost Ward, Suppressing Fire*, Last One Standing*, Black Ice, Null Ground.

Strikes, heals and anything instant are unchanged, and can be used while holding something.

**Every ability, effect by effect, is in [edge-abilities-inventory.md](edge-abilities-inventory.md)**, and the counts
here add up from it: of 72, 35 work in full, 8 in part and 29 not at all. The 8 are D5's four, Arcane Mastery (its blow
works, its help to checks doesn't) and D8's three. The 29 are 11 readied, 8 sustained and 10 story only.

### 4.2 What each authored check name means

Worlds write 12 names in 42 effects, and the code matches them by parts of words today. Every name gets one meaning:

| Name | Effects | Counts on |
|---|---|---|
| `enemy_attack` | 13 | the blows of the foe it is aimed at; the amount is negative |
| `melee_attack`, `ranged_attack` | 3, 5 | the hero's own blows of that reach |
| `attack` | 1 | the hero's own blows, either reach |
| `sneak`, `stealth` | 2, 2 | the `sneak` check **and the `steal` check**, as the stealth skill does (Q-257). `stealth` is another word for `sneak` |
| `persuade`, `intimidate`, `haggle`, `pick_lock`, `search` | 5, 1, 1, 2, 1 | that check |
| `check` | 6 | any of the eleven check kinds. Not blows, initiative, fleeing, crafting or work |

Five more names are allowed, though no ability uses them yet: `deceive`, `climb`, `recall_lore`, `notice`, and `steal`,
which would help stealing alone and not sneaking. **The
world validator refuses any other name**, and a sign that makes no sense (a bonus to `enemy_attack`, a penalty to the
hero's own check). A world already installed keeps playing: an effect with an unknown name is story only.

**The refusal belongs to adopting a tree, not to starting a campaign.** Today both run the same check
(`tree.validate_tree`), and a campaign whose world fails it silently starts on the generic tree (`growth.world_tree`).
With the new refusal added there, an installed world would lose all its own abilities over one odd name. So starting a
campaign checks only what it needs to be played. The bundled and generic trees hold no unknown name and no wrong sign.

**Passive abilities.** An author may also write passive abilities with effects. No rule applies one by itself, and no
bundled world has any, so the 72 don't count them. So that a new world can't sell what does nothing, adopting a tree
**refuses a passive ability that has effects**, and the authoring prompt stops asking for one; a passive may still
carry story hooks. In a world already installed, its effects are Story only. The coverage table gets a row for them
(not built).

In an ability that strikes, a one-turn bonus to blows sharpens that blow, as today. The mapping is data in one place,
written in step 1, and the coverage test, the validator and the rules all read it.

### 4.3 Readied (Q-632)

- It waits up to an hour of game time, then is gone.
- **One for each kind of check.** `stealth` and `sneak` are stored as `sneak`, so they share one place; `check` has its
  own. Several different ones may wait together: Silver Tongue and Name a Price can both be
  ready. Readying the same kind again replaces the first.
- **A check uses the largest help it has and spends only that.** Of two readied effects that fit (`persuade` and
  `check`), the larger is spent, or the older when they tie, and the other goes on waiting. If a boost, a rite or the
  sustained ability is at least as large, neither is spent.
- It is spent pass or fail, and never by an offer that wasn't taken.
- **Its price is paid and its cooldown starts when it is readied**, as for any ability today, not when it is spent.
  Waiting, running out or being replaced gives nothing back. Only a sustained ability's cooldown starts at its end.

### 4.4 Sustained

- **One at a time** (Q-628). Using a second sustained ability ends the first. The button says so beforehand: "ends
  Blink".
- **The first ends only when the second has started.** Readiness, cost, target and reach are all checked before
  anything changes. A use that is refused leaves the first running, with nothing paid.
- **How long** (Q-629): an hour of game time at most, and in a fight also ten of the hero's turns, whichever ends
  first. An effect on blows ends with the fight. The author's `duration_turns` then only marks an ability as sustained.
- **Across the edge of a fight,** both limits are stored: `ends_at`, the minute the hour is up, set once and never
  moved; and `turns_left`, which exists only during a fight.

| | What happens |
|---|---|
| Started outside, then a fight begins | `turns_left` starts at ten. `ends_at` stands. The hero's first turn counts |
| The fight ends, and it helps checks | Wherever it was started, it goes on until `ends_at`. `turns_left` is dropped |
| The fight ends, and it helps blows only | Wherever it was started, it ends (`fight_over`) |
| Another fight begins within the hour | `turns_left` starts at ten again. `ends_at` still stands, so nothing is ever held past the hour |

- **Using one takes what using an ability takes today:** in a fight the hero's action, after which the turn passes;
  outside one, the same few minutes. Letting go is free.
- **The order within that turn:** the new ability is checked in full; its price is paid; the old one ends; the new one
  starts; then the ability's own effect happens, a blow if it has one; then the turn passes. The blow gets the
  ability's bonus once, as today, and not a second time from the effect now held.
- **In a fight, the ten turns start after the turn it was used in.** They are counted as each of the hero's turns is
  resolved, and moving on the grid is not a turn. Gatebearer's own blow is followed by up to ten sharpened ones.
- **What it costs.** Its price once, when it starts. Its cooldown begins when it **ends**, so letting go has a cost too.
- **What ends it:**
  - the hero lets go (a click or words; no turn, no time);
  - the hero starts another;
  - the hero is stunned, goes down, or takes a **heavy blow**: more than two fifths of their health at once, the same
    line that wounds (stakes.md) (Q-630). A reaction blow can be one;
  - the foe it is aimed at falls, flees or yields, for one that has a target (none of the 13 does today);
  - the fight ends, for an ability that helps only blows;
  - its hour or its ten turns are up;
  - the hero rests or sleeps.
- **No piling up.** A check takes the largest of a boost, a rite, a readied ability and a sustained one, never their
  sum. `survival.check_help` already works this way for the first two.

A sustained effect keeps its author's amount and lasts much longer, so those amounts need the balance simulation's word
before each group lands (section 7).

**Every held or readied effect has a recorded life: started, active, ended.** Nothing begins or stops without a change
that says so:

| Moment | Recorded |
|---|---|
| Started | the ability, its target if it has one, what it gives, the turn, and when it will run out |
| Active | the stored row, the same facts, and nothing a reader has to work out |
| Ended | the ability, its target, how long it ran, and one cause from a closed list |

The causes are `let_go`, `replaced`, `stunned`, `downed`, `heavy_blow`, `target_gone`, `fight_over`, `rested` and
`ran_out`, and for a readied effect also `spent`, with the check it helped. Each start has exactly one end. The
narrator is given these records and never works one out for itself.

**Since the Vesper-9 playtest (2026-12-22):**

- Letting go of what isn't kept up is answered so and takes no time. The skills status says what is kept up and what
  waits.

### 4.5 Story only (Q-631)

**The label belongs to an effect, not to an ability.** Named Promise helps a persuasion and warms a relationship: the
first counts after step 4a, the second is marked Story only on the same card. An ability **costs nothing and has no
cooldown** only when none of its effects count. That is ten of them: those that only reveal a clue or change a
relationship ("Trail Sense", "Call a Favour"). Charging for nothing is the part that is wrong. Giving these effects
real rules is a plan of its own.

**The narrator is told which effects are story only, and may describe how they look but not claim a result:** no one
warms to the hero, no clue is found, no way opens, unless the turn committed it. The claim check holds it to that.

### 4.5a Stamina in a fight (D8, Q-639)

| Ability | Gives | Price | Cooldown |
|---|---|---|---|
| Make Camp | 12 stamina | none | 4 turns |
| Living Weave, Second Life | 30 health and 20 stamina | 28 mana | 6 turns |

**Built (step 4d).** Make Camp did nothing at all in a fight, and the player was not told. Each gives its stamina
in a fight as it does outside one: it takes the hero's action, starts its cooldown, and fills no further than the
maximum. This is a new way to pay for more abilities, Make Camp most of all since it is free, so it had its own simulation,
which holds (section 8). One that would give nothing back is refused with nothing paid.

`in_fight` carries what the ability restores, and the turn returns it as a `ResourcesChanged`, which the reducer
already holds to the pool's maximum. The fight itself writes no resource.

### 4.6 What the player sees

- A line on the hero card: "Holding **Blink**, +3 to sneaking · Let go".
- A readied ability shows the same way: "Ready: **Silver Tongue**, +3 to your next persuasion".
- Ability cards say Sustained or Readied, and mark each effect that is Story only.
- When something ends it, the turn's account says what and why: "The blow is too heavy: Blink ends".

The narrator is told what is held, what started and what ended and why. It may not end, extend or add one.

### 4.7 In the code

- The `ability` mechanic owns it (`rules/ability_use.py`), in two new keys of `state.ability_state`: `sustained` (one
  row or none) and `readied` (at most one row for each kind of check, under its one stored name).
- New changes: `AbilitySustained`, `SustainEnded`, `AbilityReadied` and `ReadiedEnded`, carrying the records of 4.4.
  The fight and the checks return them as they return any other change, and the reducer writes them. Replacing one
  sustained ability with another is one set of changes, so it can't half happen.
- World authoring may set `sustained`, and the validator and the authoring prompt say what it means.
- Only the hero sustains. Companions have no abilities yet, and creatures' lasting effects stay as they are.

## 5. The rules coverage table

### 5.1 What it is

`docs/rpg/rules-coverage.md`: one row for each rule a player would expect to count, saying whether it does.

| State | Meaning |
|---|---|
| **enforced** | Code computes it and applies it |
| **partly** | Some of it. The note says **which part works**, which doesn't, and when. An ability may offer such an effect only if its card says the same limit |
| **narrated** | Description only, and meant to stay so. It never stands for a changed relationship, a found clue or anything else the campaign would keep |
| **not built** | Something promises it, and no rule keeps it. The note names the plan, or says it is shown as Story only |

Some first rows, as they stand today:

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `check.persuade` | Persuading someone is a roll with four results | enforced | `rules/checks.py` | `playthrough/test_checks.py::…` | |
| `edge.parting_blow` | A parting blow keeps the lower of two dice | enforced | `rules/combat/fight.py` | `unit/rpg/test_fight_distance.py::…` | |
| `op.modify_next_check:enemy_attack` | An ability hinders a foe's blows | enforced | `rules/combat/fight.py` | … | |
| `op.modify_next_check:melee_attack` | An ability sharpens the hero's melee blows | partly | `rules/ability_use.py` | … | Works: the ability's own blow. Doesn't: the hero's later blows (D5) |
| `op.modify_next_check:persuade` | An ability helps the next persuasion | not built | | | Section 4 (D4) |
| `op.resource_delta:self.stamina` | An ability gives stamina back | partly | `rules/ability_use.py` | … | Works: outside a fight. Doesn't: in one (D8, Q-639) |
| `op.reveal_clue:weakness` | An ability reveals a foe's weakness | enforced | `rules/combat/fight.py` | … | In a fight |
| `op.reveal_clue:hidden_route` | An ability reveals a hidden way | not built | | | Story only (Q-631) |
| `op.modify_relationship` | An ability warms a relationship | not built | | | Story only (Q-631) |
| `reaction.leave_reach` | Walking away from a foe draws its blow | not built | | | Section 3 |

**An effect is listed by its operation and its parameter**, because that is where the truth differs: the same
`modify_next_check` works for `enemy_attack` and does nothing for `persuade`.

### 5.2 What keeps it true

`src/tests/scripts/test_rpg_rules_coverage.py` reads the table and the code, and fails when:

- **something has no row.** Each entry in the code's own closed lists needs exactly one: the 34 turn mechanics
  (`MECHANIC_OWNERS`), the 11 check kinds, the 20 ability effects (`EFFECT_OPS`), the 9 rank effects, the conditions
  and the edge causes. So does every operation with its parameter that a bundled world uses;
- **an enforced row has no proof:** its file must exist and its test must exist by name. `none yet` is allowed, and
  counted: the count may only fall;
- **a row that is not enforced has no note;**
- **a bundled world sells an effect whose row is not enforced or partly enforced** without it being marked Story only.
  Until step 4a adds that mark, the effects at fault are listed by name in the test, and the list may only shrink.

**Ability effects also get a real test, one for each row.** An ability with that one effect is used, and the thing it
should help is played twice on the same seeds, with and without it. The test compares **the number the effect should
move**: the check's bonus, the blow's bonus, the health or stamina given, or the change committed. It never compares
only who won: a real +3 often leaves a success a success. For a row that is not built, no number may move. That would
have caught D4, D5 and D8.

**What it can't do.** For every other row, it checks that the test exists, not that the test proves the rule. Whoever
adds a row says so in review. It is also not a 5e checklist: rules we chose not to have are listed once, in a short
"not our rules" section, so no one adds them by accident.

The table is written by hand (Q-633). The design notes stay the reason for each rule. Adding to `AGENTS.md`'s RPG
section: "A change to a rule updates its row in `docs/rpg/rules-coverage.md`."

## 6. State and versions

| Part | Stored | Document version |
|---|---|---|
| Edge on a record | `edge` and `other` on a check's record and a blow's log entry, only when there is one | none: an older record has no edge |
| Edge's new causes | `party_saw_first` on the fight; `loses_turn` on any fighter; on a foe `weakness_lock` and `reeling_until` (Q-637, Q-638) | one; all start empty, but for a lost turn carried over (below) |
| The grid | `off_grid` on the fight, `cut_off` and `in_reach` on a foe (5a); `reacted` on a participant (5b) | one each; an open fight is on the grid if its foes have squares; who is cut off or in reach is worked out at the next reading; and no one has reacted |
| Sustained and readied | `sustained` (with `ends_at`, and `turns_left` in a fight) and `readied` in `state.ability_state` | one; both start empty |

**A lost turn still owed when a campaign is upgraded is kept, whoever owes it.** A turn is saved only when the fight is
back at the hero or over. By then a foe's or a companion's note has been read, so the only one a save can hold is the
hero's own, from being stunned as their turn came up. Nothing stuns a hero today, and none of 960 saved states held any
note. The rule is fixed all the same. A `pending_skip_turn_actor_id` becomes `loses_turn` on the fighter it names, if
they are still standing; a foe gets the `weakness_lock` with it, since only a weakness can have left that note, and no
reeling. A note that names no one standing is dropped.

**A hero who owes a lost turn after the upgrade** loses it before their first command of any kind, a move on the grid
included: the others act, and then the command is played in full, or not at all if the hero has fallen. The upgrade's
fixtures cover a hero, a companion, a foe and a name that is gone.

**A foe already hindered when a campaign is upgraded** runs its turns out as it would have. The old record holds an
amount and a count of turns but not which ability made it, so it is never turned into a held ability by guessing.

The next free number is taken when each part merges. `main` is at 57.

New mechanics: none. `fight`, `ability` and `check` own everything here. The new change types go into `CHANGE_WRITES`
(`test_mechanic_owners.py`). The grid's new command and the confirmed move are structured actions of the kind that
exists.

## 7. Gates

**For every part:** the RPG unit suites, the playthrough suite, the published-world golden with its diff explained in
the commit, the balance simulation, ruff and the architecture lint. PostgreSQL tests run on the scratch database.

| Part | Its own tests |
|---|---|
| Fixes | Sneaking in armour takes its penalty once; the repaired dice's terms add up to their bonus |
| Coverage | The table's test; a planted kind with no row fails it; one test for each ability effect and parameter; the validator refuses an unknown check name |
| Edge | One die when causes cancel or there are none; a roll with no edge equals today's for all 19 places; exploring's later draws don't move; the offer never carries either roll; the offer's edge is the roll's edge; a companion's blow spends the first-blow edge and a move doesn't; being surprised gives no edge; reeling ends after the hero's next turn, taken or lost, whatever the initiative order and with 0 to 3 companions; the weakness lock's table (2.2) row by row: struck again before the lost turn and after it, a foe stunned before it can act, a foe whose first turn back goes on closing, a companion acting in between (D7), a lost turn used once and not again, stunned and reeling at once; two foes struck in turn each stop reeling at their own time; the upgrade's four cases (section 6), and a hero who owes a lost turn and then types a command, moves on the grid or falls first; two foes struck in turn, with a companion acting after the hero in the same round, who has no edge once the hero's turn is resolved. **A stunned hero** (planted): the turn is lost once and as it comes up, the foes act twice between the hero's two turns, the reaction doesn't come back, nothing is spent, no cooldown starts, and the player's next command is played in full; with an ally called during the lost turn, the pass still ends at the hero |
| Reactions | One between turns; not given back by a turn lost, for each way of losing one; none when stunned, reeling, breaking, yielded, fled or down; leaving two foes draws two blows, in path order; moving past a foe without leaving it draws none; a guard takes the blow; a foe that tries to flee is struck first, on both routes, and one that is brought down has not fled; a failed attempt still uses the reaction; **each row of the table in 3.1, in a text fight and on the grid: the thrown stack is unchanged, and a full bow never strikes**; a hero downed mid-move stays on that square, and the map and the fight agree; an unconfirmed or stale move takes no turn; undo puts back both the squares and the health |
| Companions on the grid | A foe turns from the hero to a companion, strikes them, and turns back: no square changes, no one reacts, the hero stays beside it while in reach |
| Beside | After every kind of move, every reader gives the squares' answer; nothing outside `distance` reads `engaged`; after a typed "fall back" on the grid the hero stands where step clear would put them and takes no blow, and a foe beside a companion strikes the companion and they part, as in a text fight; after step clear the companions are beside the foes they were beside; **a polearm: close in, then strike, then a melee ability, all typed; a typed blow or shot is refused or allowed exactly as a click is; an ability goes by its own reach, with Far Step used across the room with a sword in hand, and a heal with no foe near; a charge of one square is a charge and one of none is a blow; a polearm's reaction never goes through a wall; an unnamed shot doesn't pick the foe beside the hero when an earlier one can be hit**; **each typed move with enough movement and with too little, with a wall, a shut door or a person in the way, and leaving one foe's reach but not another's: never further than a click could go, and a refusal spends nothing**; a typed "close in" past another foe draws the blow the same move on the map draws |
| Placing | In a one-square room, a full room, a walled-off corner and a corridor: never through a wall, never on someone, the same squares each time; a waiting foe enters when a square frees; the fight leaves the grid when the last foe on it falls, and when every foe waits from the start, can then be won, and never returns to the grid, even when an ally is called; **a foe that begins behind a wall stays cut off, the fight stays on the grid, and it never strikes or is struck through the wall, whatever the hero types**; one that bars escape doesn't while cut off |
| Closing | A melee foe left behind spends its turn closing and lands no blow; a foe that shoots stays and shoots; a foe with no way is not beside the hero; a party that saw the foe first starts with none in reach; step clear draws no reaction and passes the turn |
| Readied | Spent by the right check and no other; largest, not sum; only the one used is spent; a sneak bonus helps stealing and a `steal` one doesn't help sneaking; the cooldown runs from readying; two different kinds wait together; `stealth` replaces `sneak` |
| Sustained | A second ends the first; a refused second changes nothing; each way of ending, with its reason; the cooldown runs from the end; every start has exactly one end; the turn's order (4.4); its own blow gets the bonus once; the tenth turn after it counts and the eleventh doesn't; **started outside and carried into a fight, started in a fight that ends, and carried into a second fight, each for an ability that helps checks and one that helps blows: it ends once, at the right limit, and never after its hour**; hindrances work as before, beside a held ability |
| Stamina | Given in a fight as outside one, never past the maximum, at low, middling and nearly full; saved and undone with the turn |
| Story only | No cost or cooldown only when no effect counts; the narrator's claim of a warmed relationship or a found clue is refused |

**Balance.** The bands in [README.md](README.md) must hold after each candidate of section 2.2 and after each group of
section 4.1, one at a time, so a broken band names its cause.

**The simulations can't measure this plan yet.** In a fight, `rpg_balance_sim.py`'s player attacks, flees or drinks a
potion, and `rpg_party_balance.py`'s hero attacks or charges every turn. Neither defends, uses an ability or moves on
the grid, orders a companion to flank, or tries the same check twice. So step 2s comes before step 3. The fight
simulation gains players who differ in one habit each, alone and with companions, over each world's own creatures:

- always strike; charge every turn; defend when hurt; use abilities when ready;
- shoot with a foe beside them; shoot and step away; step clear every turn; hold a polearm's distance;
- order one companion to flank, and then every companion;
- strike a foe's weakness whenever it has one; start the fight having seen the foe first.

**Trying again is not a fight**, so it gets a small simulation of its own: the real check rule, over the eleven kinds
and each difficulty, with a first try and a second within two hours. It compares the share of each of the four results
with +2 difficulty and with disadvantage.

**A candidate or a new cause (2.2) counts as measured only if the run used its edge**, and the report says how often.
One that never came up fails the gate, however good its numbers look. The first run records today's numbers, before
any rule changes. Then it gains these measures:

- the share of the hero's rolls that have an edge: 10% to 35%. More, and an edge has stopped being special. Beside it,
  without a band, each companion's and each foe's share, and every edge by its cause, by who had it and by whether it
  helped or hurt them;
- how often the hero defends and wins, against always striking, since defending gets much stronger;
- whether stepping away every turn beats standing still. It must not;
- **whether stepping clear every turn pays**: while cooldowns run down, or while companions do the fighting. Against
  foes that can't shoot it is free of blows, so this is the likeliest thing here to be abused;
- a polearm at two squares against a sword, with and without Q-636, against one foe and several. When creatures gain a
  size or a reach, it runs again;
- how often a foe loses its turn, with Q-637 and Q-638, alone and with 1 to 3 companions;
- **what stamina in a fight buys** (Q-639): stamina and mana spent, stamina given back, how often that paid for an
  ability the hero couldn't otherwise have used, and whether fights get longer, starting low, middling and nearly full.
  Measured under pressure too (a lone hero against an even and a stronger foe) as well as behind companions, so the
  cost of giving up a blow counts;
- how many blows the hero takes as reactions, and how often one ends a sustained ability;
- for each group of section 4.1 separately. Hindrances are a trial only (Q-635): held ten turns, one at a time, against
  today's two turns and several at once, for one boss and for groups of three to five.

**Models.** "Let go", "step clear" and "hold" are new readings, so the intent gate runs with steps 4 and 5. The
narration gate runs with step 4: the narrator is told of a new thing that can start and end, and of effects it may not
claim.

## 8. Build order

The coverage table comes first, not last: it is the cheapest part, it would have found D4, and each later part then
moves its own rows from "not built" to "enforced".

| Step | What | Needs | Size |
|---|---|---|---|
| **0** | D1 and D2. **Built 2026-12-18** | | small |
| 1 | The coverage table and its test, the meaning of every check name (4.2), and the validator's refusal | | medium |
| 2 | One function for every d20; `edge` on the dice, the offer and the screen; the initiative die's terms. Only parting blows use an edge, so nothing plays differently | | medium |
| 2s | The fight simulation's players (section 7), and today's numbers recorded | | medium |
| 3 | Section 2.2's candidates and new causes, one at a time, each with its simulation run; reeling, its lock, D6, D7 and a stunned hero's lost turn as one change | 2, 2s | medium |
| 4a | Readied abilities, and Story only. Make Camp refused in a fight | 1 | medium |
| 4b | Sustained abilities for checks and the hero's own blows | 4a, 2s | large |
| 4c | The hindrance trial, in the simulation only. Nothing changes in play without a new decision | 4b | small |
| 4d | Stamina in a fight (D8), if its simulation holds | 2s | small |
| 5a | Who is beside whom, from the squares: one writer, every reader, where foes start, typed moves (3.3) | 2s | large |
| 5b | Reactions, step clear, the marked squares | 5a, and [action-points.md](action-points.md)'s step 3 | medium |

Each step is its own branch and review. Steps 4 and 5 don't depend on each other. Step 4 is first because it repairs
abilities players are paying for now.

The system map changes with them: `rules_core` (the one d20 and its edge), `combat` (reactions) and `web_maps` (the
marked squares), in `scripts/rpg_system_map_data.py`. `docs/rpg/current-state.md` and the roadmap's section 11 get a
line as each step lands.

### Steps 1 to 4b as built (branch `rpg-edge-coverage`, 2026-12-18)

- **The turns played** (D9) are document version 58, the fighters' own lost turns version 59.
- **Readied and sustained abilities** are one module, `rules/held_abilities.py`, built together because they share
  everything but how they end. They are stored on the hero (`player_state.held_abilities`), where a check and a fight
  can read them, and not in `state.ability_state`, which no rule is given. A campaign without the key holds nothing, so
  there is no upgrade. A fight counts its own ten turns, in its section (`held`).
- `target_gone` (4.4) is not among the causes: a held ability helps only the hero's checks and blows, so none has a
  target. It comes back with the first that does.
- **An ability that is the story's alone gives no practice either**, or it could be used for nothing, over and over.
- **"Let go" is matched by code** to the name of what is held, so no model reads it and no prompt changed.
- Make Camp was refused in a fight until step 4d, below.

### Steps 4c and 4d as built (branch `rpg-edge-coverage`, 2026-12-19)

- **Stamina comes back in a fight (D8, Q-639).** One function says what an ability gives back, in a fight and outside
  one (`ability_use.restored`), never past what the pool holds. One that would give nothing is refused either way and
  nothing is paid: "You lack nothing Make Camp would give back."
- **Its simulation holds** (`scripts/rpg_points_sim.py stamina`: 60 seeds, each against the three foes the script
  fights). Using Make Camp whenever it is short, or whenever it is ready, moves the share of fights won by 0.044 at
  most, up or down, for a hero with 8, 40 or 90 stamina, alone or with two companions, also against foes 30% stronger.
  It helps only a hero who is nearly out of stamina: the four points it costs are worth about what the stamina buys.
- **Held abilities are worth holding** (`held`). Beside the same ability used without its help, a held one wins as
  often or more and, but for Adrenal Surge, loses less health. Adrenal Surge's own heal, used again and again, saves
  more health than holding it does.
- **The hindrance trial (Q-635)** (`hindrance`). Share of fights won, and of health lost:

| | None | Today's: -2 and -3, two turns each | Held: -3 for ten turns |
|---|---|---|---|
| One foe | 0.828, 0.509 | 0.789, 0.559 | 0.894, 0.437 |
| Three foes | 0.956, 0.301 | 0.944, 0.394 | 0.956, 0.320 |
| Five foes | 0.961, 0.319 | 0.950, 0.434 | 0.961, 0.337 |

  Today's rule no longer pays for its four points: the blow given up is worth more than the two turns. A held one is
  the stronger against one foe, as this plan expected, and worth about nothing against several. **Nothing changes in
  play:** Q-635 keeps today's rule until the owner decides otherwise.

### Step 0 as built

- `checks._gear_help` no longer takes the stealth penalty; the term "Armour" in `rolls.stealth_terms` is the one
  charge. Sneaking in medium armour is 1 easier than it was, and in heavy armour 2.
- The dice of checks, crafting, work, gathering and breaking away carry their terms (`rolls.attribute_term` names the
  attribute used). No total changed but D1's.
- Gates, on `main` at 34dd3f9bc5: the RPG unit suite, the published-world golden and the production-turn
  characterization (both unchanged), and ruff on the changed files all pass. The full playthrough suite passes but for
  two tests that fail the same way without this change: `test_companion_joins_and_follows[vesper]`, and
  `test_every_rpg_call_template_has_a_role` (the scripted model has no role for `rpg.lives_name`). The architecture
  lint's findings are the same as before the change; two of its tests also fail without it
  (`test_all_rules_are_exercised`, `test_tracked_transport_inventory_is_loaded_for_the_working_tree_scan`).

## 9. Out of scope

- 5e's classes, spells, slots, action types, saving throws and stat blocks, and its content.
- Advantage the player can save up and spend.
- Reactions beyond the two here: readied actions, interrupting an ability, blows on entering reach.
- Squares for companions, and a movement allowance or a reach of their own for creatures.
- Rules for clues, relationships and openings from abilities (Story only, Q-631).
- Abilities for companions.

### What comes after

Not part of this plan, and each needs one of its own. The order matters, since each rests on the one before:

1. **The drafted creatures.** 25 are written and checked, and in no bundle: 9 for the Market Road, 9 for Aurelia and 7
   for Vesper-9, which has none today ([enemies-world-drafts.md](enemies-world-drafts.md)). They wait only on Q-248 to
   Q-251. They need no new rules, and can go in at any time.
2. **How creatures fight, on the grid.** This is the next large investment in combat, and it starts with movement of
   their own. A pack surrounds and picks off whoever stands alone; soldiers hold a doorway and keep their leader
   behind them; a sniper keeps its distance and its cover; a boss changes how it fights, not only its numbers, from
   phase to phase. The targets, nerve and phases they need are built. A size and a reach for creatures belong here.
3. **Squares for companions,** so that guarding someone and flanking come from where people stand, not only from an
   order.
4. **General combat capabilities:** more shared mechanics that any setting can fill with its own content, never a
   branch for a genre (AL021). Its first two parts are the ones most worlds would use:
   - **Kinds of damage.** Today a foe can resist only the material of the hero's weapon, and an ability's blow has no
     kind of its own. One list of kinds (heat, cold, shock, blast and so on), on weapons, abilities, armour and
     creatures, would serve a fire-resistant beast and a shielded machine alike. The engine holds the list and what
     each kind does; a world chooses from it and gives its own names. A weapon's material stays a separate thing.
   - **Control** (slow, push, disarm, interrupt, disable). `apply_status` is already in the authoring list, and no rule
     keeps it. Each becomes a committed condition with a length and an effect on the numbers, never only words. Pushing
     needs the grid work of items 2 and 3.

   Deployed helpers (a summoned creature, a drone), barriers and hazards come after those. Ammunition is a plan of its
   own, decided by the owner 2026-12-18: [ammunition.md](ammunition.md). The test of the capabilities plan: a sword
   fight, a firefight and a fight against machines, on the same rules, must each call for different choices.
5. **Abilities for companions,** and with them the support role, which combat.md names and nothing fills yet.

## 10. Owner questions

All decided by the owner on 2026-12-18, each as recommended. None is open.

| Q | Question | Decision |
|---|---|---|
| Q-619 | **What lasts is a number, the moment is an edge**, and no cause is both? | Yes: one sentence that decides every later case. |
| Q-620 | **Causes never stack, and opposite ones cancel** however many of each? | Yes: one glance at the dice, and no hunting for more causes. |
| Q-621 | **The five conversions**: shooting beside a foe, flanking, trying again, defending, having charged? | Yes, each kept only if the balance bands hold. Defending and charging are the likeliest to stay numbers. |
| Q-622 | **The two new causes**: seeing the foe first, and a foe reeling from its weakness? | Yes: both reward play that earns little today. How long reeling counts is Q-637. |
| Q-623 | **Trust stays a number** (+2 or −2)? | Yes: with advantage a friend would fail you 6% of the time. |
| Q-624 | **A foe you walk away from strikes at full strength**, not at disadvantage? | Yes: otherwise stepping away every turn is always right. |
| Q-625 | **Reactions happen by themselves**, with no prompt for the hero's own? | Yes: a prompt would stop the round in the middle of the foes' turns. |
| Q-626 | **Step clear**: spend your action to move without being struck? | Yes: there should be a safe way out that costs something. |
| Q-627 | **The hero strikes a foe that flees in text fights too**, not only on the grid? | Yes: it is one fight, and a player may switch between the two in the middle of it. |
| Q-628 | **One sustained ability at a time**, a second ending the first? | Yes: this is what makes it a choice. The hindrances that work today are Q-635. |
| Q-629 | **How long it lasts**: the fight or ten turns, else an hour? | Yes, as first values. At today's two turns, holding only one would rarely matter. Also accepted (2026-12-18): one that helps checks goes on after the fight until its hour is up (4.4). |
| Q-630 | **A heavy blow breaks it**, with no roll, where 5e rolls on every hit? | Yes: no extra dice for every blow, and it uses a line the player already knows. |
| Q-631 | **Abilities with no effect in the rules say "Story only" and cost nothing**, until a rule keeps them? | Yes: ten remain after step 4. |
| Q-632 | **A readied ability waits an hour** and is spent by the next check of its kind, pass or fail? | Yes. |
| Q-633 | **The coverage table is written by hand and held by a test**, rather than generated? | Yes: the notes are the useful part, and code can't write them. |
| Q-634 | **Fix D1 and D2 now**, before anything else here is decided? | Yes: both are plain defects. Built as step 0. |
| Q-635 | **Do the 12 hindering abilities that already work join the one-at-a-time rule?** Each would last up to ten turns instead of two, but two could no longer run together. | Not now. They keep today's rule; the held version is tried in the simulation, against a boss and against groups, and comes back to the owner with the numbers. |
| Q-636 | **A foe struck with a polearm from two squares away is not beside the hero**, and must spend a turn closing? | Yes, if the simulation holds: it is what a polearm is for. |
| Q-637 | **A foe reeling from its weakness stays easy to hit through the hero's next turn?** | Yes, until that turn has been resolved, and together with Q-638. As Q-622 was worded, a hero alone gained nothing. |
| Q-638 | **A foe that loses its turn to its weakness must act before it can lose another?** | Yes, and reeling isn't renewed either until it has acted. It can still lose every other turn. A lone hero's fights get harder than today, and a party's get easier, since D7 is fixed with it. |
| Q-639 | **Do abilities that give stamina back do so in a fight too?** | Yes, as the hero's action, up to the maximum and with the usual cooldown, if the simulation holds. Make Camp costs nothing, so it is the one to watch. |

## 11. Review record

**Found later (2026-12-18)**, in the action points plan's fourth review round: a foe that loses its turn doesn't
react, and its closing clears the lock, so striking the weakness, walking off and shooting would never be answered.
These rules have the gap without points too. The cure is in the table at the top, and step 5b is built after points,
with it.

**Action points (2026-12-18).** The owner decided them after the last review below. The table at the top says what
changes here. The agent reviewed that table with the action points plan, and was satisfied in its third round.

**Forwarded assessment (2026-12-18)** of combat as it stands (7.5 out of 10): make what exists work together before
adding more. It agrees with this plan's scope and order. Checking it found that the simulations can't play what the
plan has to measure (step 2s, section 7). Its wider suggestions are in "What comes after" (section 9).

**Forwarded assessment 2 (2026-12-18)** of how well combat serves settings other than fantasy (8 out of 10): the shared
design is right, and its vocabulary should grow without branches for a genre, in a plan of its own after this one.
Agreed, and it is item 4 of "What comes after". Two corrections from the code: text fights do have distance (combat.md,
part 3; two notes still said otherwise, now corrected), and covering fire exists in a simple form, as Vesper-9's
Suppressing Fire hinders its target. Nothing in this plan's steps changes.

**Forwarded review 6 (2026-12-18)**, on the sixth draft: keep the design, and make five boundaries exact (9.4 out of 10
as a design). All five were checked in the code and taken, and so was its note on the order of this record. It numbers
them Q-649 to Q-653. They are corrections, not new questions, so those numbers stay free; the last one touches Q-629:

| Point | Seventh draft |
|---|---|
| Typed moves on the grid have no limit | The map's own path and movement; what happens when it isn't enough is said for each (3.3) |
| `ranged_item` counts thrown weapons as ones that shoot, so they would get no reaction; an empty bow isn't one that shoots either | A table, and a question of its own in the code: can it shoot now? (3.1) |
| The upgrade would drop a hero's pending lost turn | Right, and the hero's is the only one a save could hold. One note on each fighter now serves stuns and weaknesses, and the upgrade keeps it for anyone (2.4, 6) |
| The simulations don't exercise every candidate | Habits for flanking, charging and shooting up close; a check simulation for trying again; edges counted by cause and side (7) |
| A held ability that crosses into or out of a fight | Two limits, both stored, with a table (4.4) |

**Agent review round 7 (2026-12-18)**, on the seventh draft: **satisfied.** One minor point, taken: which blows count
cover (3.1, 3.3). When 5a lands, combat.md's note that a grid blow stands the hero beside its target must change with
it.

**Agent review round 6 (2026-12-18)**, on the seventh draft: the five fixes hold, but one brought a new major finding,
with three minor ones. All were checked and taken:

| Finding | Now |
|---|---|
| Major: the new rule gave abilities the weapon's reach, so a spell would not have crossed the room | A table of what reaches what; an ability's own reach comes first (3.3) |
| On the grid a charge would never have counted as one, and a polearm's always would | It does when the hero moved at least one square (3.3) |
| "Close in" on a foe already in reach; whom an unnamed shot is for | Both said (3.3) |
| A polearm's reaction could have gone through a wall | `in_reach` needs sight (3.3) |

**Agent review round 5 (2026-12-18)**, on the seventh draft: not satisfied, with one major finding and four minor ones.
All were checked in the code and taken:

| Finding | Now |
|---|---|
| Major: typed, a polearm could close in and then not strike, since the blow asked who is beside the hero | Reach is a question of its own; a typed blow gets the checks a click gets (3.3), and the hero's reaction uses the weapon's reach (3.1) |
| The table for crossing out of a fight differs from Q-629's words | Marked for the owner to confirm (10) |
| No habit would strike a weakness or see the foe first | Two more habits (7) |
| "Fall back" and step clear don't have the same blows | Said apart (3.4, 7) |
| The pass back to the hero could stop short when an ally is called | It goes on until it is the hero's turn (2.4) |

The four agent reviews below were all of the sixth draft, as each round corrected it.

**Agent review round 4 (2026-12-18)**: satisfied, with nothing new.

**Agent review round 3 (2026-12-18)**: satisfied. One minor point, taken: how a foe comes to be marked as cut off, where
the mark is kept, and that a wall and a full ring are different cases (3.3, 6).

**Agent review round 2 (2026-12-18)**: satisfied. One new minor, taken: the sentence added in round 1 contradicted the
rule that only the squares say who is beside whom, so closing is now named as the one exception (3.3).

**Agent review round 1 (2026-12-18)**, on the sixth draft: satisfied. It checked the claims about the code (the 19
d20 rolls, the 72 abilities, the table in 2.2, D3, D6, D7 and D8) and found them true. Its two minor points are taken:
a foe that closes is beside the hero at once, so a stunned hero's lost turn doesn't make it close twice (3.3); and what
an empty bow or a thrown weapon does as a reaction (3.1).

**Forwarded review 5 (2026-12-18)**, on the fifth draft: approval-ready (9.5 out of 10 as a design) once a stunned
hero's lost turn is part of step 3. All points taken, one with a different answer:

| Point | Sixth draft |
|---|---|
| Reeling ends before the next fighter acts | Said in the table of events, with a test of a companion acting later in the round (2.2, 7) |
| A stunned hero's lost turn needs its own work: detect it before the action, spend nothing, say why | **Different answer:** the turn is lost as it comes up, so no action is ever asked for and thrown away (2.4). In step 3, with its tests |
| The test of a foe behind a wall should stand out | Widened and marked (7) |
| A passive ability with effects could bring back the defect this plan removes | Refused when a tree is adopted; Story only in an installed world (4.2) |
| Stamina measured under pressure, not only behind companions | Added to the measures (7) |
| Later: a validated list of damage kinds, apart from material; control as real conditions | Added to "What comes after" (9) |

**Forwarded review 4 (2026-12-18)**, on the fourth draft: direction approved (9.3 out of 10 as a design). It checked the
pushed code and confirmed D7 and D8 there. Every point was checked, and all were taken, two of them with a different
answer:

| Point | Fifth draft |
|---|---|
| Use up a lost turn once; stunned and reeling together | Once; together they are one lost turn (2.2) |
| The upgrade must tell a weakness from a stun | **Different answer:** no saved fight holds a pending lost turn, so there is nothing to tell apart. A fixed rule covers an odd document all the same (6) |
| Reeling needs an expiry of its own | Stored on each foe as the round that ends it (2.2, 2.4) |
| A wall must not stop counting when the fight leaves the grid | Waiting and cut off are told apart; a cut-off foe keeps the fight on the grid (3.3) |
| Leaving the grid must be final | It is, for newcomers too (3.3, 3.6) |
| Typed "fall back" should meet the same blows as the same move on the map | **Different answer:** it spends the turn, so the same move on the map is step clear, which draws none. "Close in" and "charge" draw them (3.3) |
| Stamina in a fight changes the balance | Q-639, a step of its own, and its own measures (4.5a, 7) |
| `steal` is both covered and unused | `sneak` helps both checks; the name `steal` would help stealing alone (4.2) |
| When a readied ability's cooldown starts | When it is readied (4.3) |

**Forwarded review 3 (2026-12-18)**, on the third draft: direction approved (9.2 out of 10 as a design), with three
rules to settle and four corrections. All were checked in the code and taken. It agrees with the recommendation on
each open question; the decisions are still the owner's:

| Point | Fourth draft |
|---|---|
| When a weakness can work again, and whether it renews reeling | A lock on each foe, with a table of events (2.2). Checking it found D7: today another fighter's turn cancels the lost one. The lock covers the lost turn and reeling only, so a weakness that does extra damage still does |
| Foes whose target is a companion with no square | They fight as in a text fight; the squares alone decide about the hero; changing target is not moving (3.3) |
| Every foe left is waiting off the grid | The fight becomes a text fight, in the same turn, at the start too (3.3) |
| What using a sustained ability costs, and when the ten turns start | As today; the order within the turn; counted from the turn after (4.4) |
| The ability counts are hard to audit | An inventory, one row for each ability. Building it found D8 |
| `sneak` and `stealth` could take two places | Stored under one name (4.3) |
| Effect tests should compare the number, not the outcome | Said so (5.2) |
| "Partly" is vague | The note says what works and when, and the card says the same (5.1) |
| Settle the two grid rules before 5a | Done in this draft |

**Forwarded review 2 (2026-12-18)**, on the second draft: approved (9 out of 10 as a design), with four refinements and
a view on each open question. All were checked in the code and taken. Its views on the questions changed the
recommendations; the decisions are still the owner's:

| Point | Third draft |
|---|---|
| A. One source for who is beside whom | One writer from the squares, every reader through `distance`. One reader bypassed it, and a typed "fall back" would have contradicted the squares (3.3) |
| B. The reaction to a failed flight | The attempt provokes, before the roll. Foes flee by two routes, and the second draft covered one (3.1, 3.6) |
| C. Where foes start on difficult maps | A fixed order of fallbacks. Today a foe may start behind a wall, or with no square at all (3.3) |
| D. A recorded life for sustained effects | Started, active, ended, with a closed list of causes; readied effects too (4.4) |
| Q-635: defer | Recommendation changed: hindrances keep today's rule; the held version is a trial |
| Q-636: agree; test several sizes | Kept. Every foe fills one square today, so sizes are tested when creatures have them (3.2) |
| Q-637: agree; end it after the hero's turn resolves | Taken. Testing it found that a weakness already locks a lone foe (D6), hence Q-638 |
| Enemy behaviour as the next investment | First among the rules work in "What comes after" (section 9) |

**Forwarded review 1 (2026-12-18)**, on the first draft: "good direction, but revise before implementation". Every
point was checked in the code, and every one was taken:

| Point | Second draft |
|---|---|
| The commit and document version don't match the repository | The review read the pushed `main` (version 55), and the draft local `main` (56), 15 commits ahead. Both are named |
| Seeing the foe first is stored nowhere, and "first blow" is undefined | `party_saw_first` on the fight, apart from `surprised`; the first blow defined, a companion's included (2.2) |
| One shared d20 makes a circle with initiative | The low-level roll moves to `foundation/core/`; the second roll's seed and the three exploring rolls are spelled out (2.4) |
| "Any roll" is too wide | "Eligible d20 rolls", listed; percentages, damage and the mortal d10 out (2.1) |
| Authored check names aren't fully mapped | All 12 names and 42 effects mapped; the validator refuses others; moved up to step 1 (4.2) |
| The five conversions read as decided | Candidates, changed and simulated one at a time (2.2) |
| When a reaction comes back | At the start of the next turn actually taken; both ways of losing a turn covered (3.1, 3.6) |
| Reach ignored weapons and footprints | Measured by footprint and weapon (3.2); the polearm's gain is Q-636 |
| Step clear's cost is unclear | The button's exact words; it passes the turn (3.4) |
| The closing order is implicit | Five steps in order, with melee, shooting and blocked foes each tested (3.3) |
| Guards were left out of reactions | `reaction` joins the kinds a guard takes (3.1, 3.6) |
| Two-turn abilities treated as one group | Four groups, landing and simulated separately; the ones that work keep today's rule (4.1, Q-635) |
| How many readied abilities may wait | One for each check name; only the one used is spent (4.3) |
| Replacing a sustained ability when the new one is refused | The old one ends only after every check on the new one has passed (4.4) |
| The upgrade guessed an old hindrance's ability | It runs out as it would have (6) |
| Story only and coverage judged whole abilities | Both are by effect and parameter, with a test for each (4.5, 5.2) |
| "Narrated" could hide a promise no rule keeps | Narrated is description only; a promised effect is "not built"; the narrator may not claim it (4.5, 5.1) |

**Found while taking it:** reeling, as first worded, never helps the hero (Q-637); foes take the field next to the hero
even when the fight says none is beside them (3.3); stepping clear every turn may be abusable (section 7).
