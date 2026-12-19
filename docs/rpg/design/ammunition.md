# Ammunition

Status: **built, 2026-12-19, as lines 14 and 15 of the combined build order (section 13 says how it was built and what
was measured).** The plan's fourth draft passed an agent's review in round 4 (section 12). The owner
decided Q-640 on 2026-12-18: there is ammunition, the game keeps track of it, the player can buy it, and different
weapons take different types. Q-641 to Q-648 are decided too, each as recommended (section 10). **Q-641 and Q-648
changed after that review**, when the owner decided that a fight's turn is paid for in action points
([action-points.md](action-points.md), Q-649).

This replaces one sentence of [gear-and-items.md](gear-and-items.md), section 2: "There is no ammunition: a bow needs
no arrows."

**The aim.** Shooting is the safest way to fight: it reaches anyone, and the shooter needn't be beside the foe. Today it
also costs nothing. With ammunition, each shot is a small choice, and running low is something to plan for.

**What does not change.** Code counts every shot. The narrator never decides how many are left. No genre and no world
is named in the rules (AL021): a world says in its data what its weapons shoot.

**Words used here.** A **shooting weapon** is one whose blow is ranged: the kinds `bow`, `crossbow`, `pistol`, `rifle`
and `thrown`. A **shot** is one piece of ammunition. A **bundle** is 20 shots of one type, unless
the type says another number.

## 1. What the code does today

| Area | Today | Where |
|---|---|---|
| Weapons that shoot | Four kinds: `bow`, `crossbow`, `pistol` (a sling too), `rifle`. A fifth, `thrown`, also has a ranged blow | `rules/interactions/gear.py` |
| Whether a blow is a shot | The weapon is tagged `ranged`, or its name says bow, crossbow or sling. An ability with its own reach ignores what is in hand: Aimed Shot works with a sword | `distance.ranged_item`, `fight._hero_shoots` |
| What a shot uses up | Nothing. A javelin in hand strikes from afar and stays in hand | `fight._strike` |
| An "Arrow Bundle" | Exists as a starting item and is a curio: no rule reads it | `genesis/worlds/gear_kit.py` |
| Throwing a javelin or a bomb from the pack | Refused: "You cannot throw it yet" | `rules/interactions/items.py` |
| Changing weapons in a fight | A typed request is refused. The gear panel does it free, with no turn for the foes. The hero's armour and defence stay as they were when the fight began | `session/turn/planning.py`, `run._loadout_turn` |
| Shooting weapons in the bundled worlds | One authored bow, in the Market Road, as starting gear. Vesper-9 and Aurelia have none | `world-bundles/` |
| Who sells weapons | Three people in Aurelia, none that shoot. No one in the Market Road or Vesper-9 | `world-bundles/` |
| Buying by the count | Built, up to ten of an offer at once | `trade.MOST_AT_ONCE` |
| Selling | One thing at a time, for at least 1 copper | `trade.sell` |

## 2. Types of ammunition

A **type** is one kind of shot, such as arrows or pistol rounds. A weapon takes exactly one type.

| Weapon | The engine's type | Plain name |
|---|---|---|
| a sling (by its word, before its kind) | `stone` | sling stones |
| kind `bow` | `arrow` | arrows |
| kind `crossbow` | `bolt` | bolts |
| kind `pistol` | `light_round` | pistol rounds |
| kind `rifle` | `heavy_round` | rifle rounds |
| kind `thrown` | none | the weapon itself is used up (section 8) |

**Worlds use their own.** A world may list its own types, each with an id, a name for one and for many, the price of a
bundle (section 5) and whether spent ones can be picked up (section 6). A weapon's definition may name its type. So a
needler can take needles and a blaster charge cells, though both are of the kind `pistol`.

**How a weapon's type is found,** stopping at the first answer:

1. the weapon's own `ammunition`, which names a type, or `none`;
2. the world's type for that weapon's words ("needler": needles);
3. the world's type for the weapon's kind;
4. the engine's type for the weapon's words, then for its kind.

`none` is for a weapon that needs nothing, such as a bow of light. The author says so, and the card shows "Needs no
ammunition". A weapon that shoots only by a tag or its name, with a kind outside the table, also needs none, and World
Forge warns its author.

**All shots of one type are alike:** no better arrows, and no fire arrows. Special shots belong with the kinds of
damage, in the general combat capabilities plan ([edge-reactions-and-sustain.md](edge-reactions-and-sustain.md),
section 9).

## 3. Keeping count

- Ammunition is an item in the pack, with a count. The pack has no limit (Q-216), so it doesn't weigh anything.
- **The hero's count of a type is all their stacks of it together.** Bought and found shots share one stack. Stolen ones
  keep a stack of their own with its marks, as any stolen thing does, and are used last.
- It is found, given, dropped, stolen and stored as any other stack. It can't be worn or used alone.
- **Reloading** (Q-641) came last, once fights had action points (step 8):
  - a `pistol` holds six shots and a `rifle` four, as first values. A weapon's definition may say another number, or
    that it holds none. Nothing else holds shots: a crossbow's price in points already counts its loading;
  - reloading costs what the weapon says, or else three points for a pistol and four for anything else. At four a
    pistol won over a tenth fewer fights (section 13);
  - it fills the weapon from the pack, as far as the shots there go. Shots still leave the pack as they are fired: being
    loaded is only a count on the fight;
  - every weapon is full as a fight opens, so there is nothing to keep outside one. A weapon put away keeps its count;
  - an empty weapon with shots left in the pack is refused as one with none is, and the refusal offers reloading.

## 4. Using it up

**One blow the hero makes with a shooting weapon uses one shot, whether it hits or not.**

| What the hero does | Uses |
|---|---|
| Shoots, typed or on the grid | 1 for each blow: a turn may hold several |
| Uses an ability that strikes, isn't paid from the power pool, and whose blow is ranged | 1 |
| Uses an ability paid from the power pool (a spell, a hack) | 0: nothing leaves the weapon |
| Uses an ability that only hinders, helps or heals | 0 |
| Is refused (out of sight, not ready, can't pay) | 0 |
| Is brought down by a faster foe before making the blow | 0 |

**An ability with a ranged reach of its own, not paid from the power pool, needs a shooting weapon in hand.** Without
one it is refused and nothing is paid. Otherwise a hero would put the empty bow away and go on using Aimed Shot for
nothing. An ability that names no reach uses the weapon in hand, so one used with a bow in hand is a shot.

An ability that shoots needs its shot as it needs its stamina: with none left it is refused, nothing is paid, and its
cooldown doesn't start.

**No hero starts with an ability they can't use.** Aimed Shot is a free starting ability on three of the paths (the
generic Scout, Aurelia's Wayfarer, the Market Road's Rogue), and the default pack holds a dagger. So a hero who has an
ability that needs a shooting weapon, and owns no such weapon, is given a plain one of the world's own (else the kit's
Shortbow) and a bundle for it: at launch, and once in a running campaign (Q-646). It goes in the pack; the dagger
stays in hand. The weapon is made at the hero's level, and is the cheapest common one the world defines, never a
thrown one, ties by id. An ability bought later gives nothing, and its card says what it needs before it is bought.

**The shot leaves the pack before anything else the fight works out.** A lost fight can take things: a robber one thing,
the watch everything. Both choose from the pack as it was at the start of the turn today, so if the last arrow had
just been shot, the reducer would refuse the whole turn. So once the blow is made, the rest of the fight reads the pack
without that shot, and the removal is the first of the fight's changes.

**With none left:**

- **A foe not beside the hero** can't be shot. It is refused with no turn taken, and says what can be done: "You have no
  arrows left. Draw another weapon, close in, or fall back."
- **A foe beside the hero** can still be struck with the empty weapon (Q-642): a melee blow with the damage, accuracy
  and price in points of bare hands. It isn't a shot, so shooting's penalty for a foe beside you doesn't count. On the
  grid, "beside" means within one square.
- **Charging** stays refused with a shooting weapon in hand, empty or not. Closing in is allowed, as today.
- **Outside a fight,** opening one with a shot is refused: "You have no arrows left. Draw another weapon."

**Changing weapons in a fight costs four action points** (Q-648): half a turn at most, so an ordinary blow still fits
beside it. Typed or on the gear panel, it is the same action, and the hero's armour and defence in the fight are
worked out again. Taking up what is already in hand changes nothing and costs nothing. Everything else the panel does
with gear is refused in a fight: putting on armour or jewellery, taking things off, dropping them, handing them to a
companion or taking them back. In a fight the panel lists only what a fight allows, and "Wield" says what it costs.
Without this, the panel would stay a free way round running out.

## 5. Buying it

- **It is sold and priced by the bundle of 20.** One shot costs less than the smallest coin.
- **Every provisions stall sells it,** in every settlement, always, as it sells food and water (Q-82). It never sells
  out. So no hero is in a settlement that can't supply them, whoever is away, shut or dead. A person who sells weapons
  may sell it too, as an offer of their own in the world's data (Q-647), and is asked before the stall.
- **What the stalls sell:** the type of every shooting weapon in the world's own data, and of any the hero starts with
  from the kit. So arrows appear in a city of guns only for a hero who set out with a bow.
- **These offers are stored with the stall's others,** written at launch once the hero's pack is made. So what reads
  offers stays as it is: the list of what a line may name, the shop's card, what a seller says they sell. The one
  exception is `cheapest_offer`, below. A running campaign gets them by upgrade, as it got the tent.
- **A weapon of a new type can enter in play by two routes:** a thing the game master designs, and one a story quest
  brings. `inventions._item` shapes both, so it works out the stalls' offer, and the change carries it in a field of
  its own, for every stall. The reducer skips an offer a stall already has. A quest's reward given as an `item:` id
  the world doesn't define would be a third: it is made from its name alone today. Adopting a world is to refuse one;
  rewards in plain words are left alone.
- **A world whose abilities need a shooting weapon, but where no one sells one (a thrown weapon doesn't count),** has
  the kit's Shortbow and arrows at its stalls, and World Forge warns its author. Otherwise a hero there could buy an
  ability and never use it. Running Market Road campaigns are such a world: their only shooting weapon is an epic bow
  that no one sells. The Shortbow costs what it is worth at level 1.
- **How long it lasts.** With action points a bow shoots twice a turn or more, and a light revolver four times. Twenty
  shots are then ten turns of a bow, and five of the revolver. So a type for light, quick weapons should come in
  bundles of 40. The simulation settles the sizes with the prices.
- **The price** of a bundle is one of the world's own meals, as a first value; a world may set its own for a type. The
  balance simulation checks it (section 9).
- **How many.** The reading gets one more slot: whether the count is of shots or of bundles. Shots are rounded up to
  whole bundles: "buy 20 arrows" buys one, "buy 30" two, "buy 2" one. "Two bundles" buys two. With no count, one. At
  most ten bundles at once. The shop's card always counts bundles.
- **Selling it:** to a shop that buys weapons, or a person who sells ammunition; the stall buys nothing, as today. The
  price is half the bundle's, rounded down, and never more than half of what the stall here asks now, nor of the
  cheapest bundle of that type offered anywhere, as for every sale today. `cheapest_offer` compares whole bundles for
  ammunition, since its price for one shot would round to 0. A sale is of whole bundles from one stack: the count of
  shots named is rounded down, with no count it is one bundle, and less than a bundle is refused.
- **What shots are worth, anywhere else.** One shot is worth its share of its bundle's price. Whatever values them (a
  fence, the watch, what is paid back, a strongbox, what a robber takes) values the whole count and rounds down once at
  the end. Today a shot's share of the price would round to 0, and the code would then count it as a tool worth 40
  copper, so a fence would pay 320 for a stolen bundle that cost 8.
- **A hero who starts with a shooting weapon starts with a bundle for it.** The kit's "Arrow Bundle" becomes 20 arrows
  and is that bundle, not one more.

## 6. Finding it

- **Picking up spent shots** (Q-643). When the hero holds the field, half of what they shot of each type is found,
  rounded down, for types that can be picked up: arrows, bolts and stones, not rounds or cells. The hero holds the
  field when the foes are beaten, have yielded or have fled. A fight the hero left or lost gives none back. The fight's
  account tells it: "You gather 4 arrows."
- **From creatures.** A creature whose definition names a type of ammunition may leave 2 to 8 of it, through the loot
  rule, seeded like any drop. One that only shoots by its nature, such as a spitting beast, leaves none. People leave
  nothing when beaten, as today.

## 7. Companions and foes

- **Companions don't count theirs** (Q-644). They look after their own. Counting theirs would mean moving arrows between
  packs, for little play.
- **Foes don't run out.** A foe's number of shots would be invisible to the player, so it would read as the foe
  behaving oddly.

## 8. Thrown weapons and bombs

These are ammunition that is its own weapon. Q-220 put them off until a ranged blow meant something, and now it does:

- **A `thrown` weapon** is a shooting weapon whose shot is itself: each blow from afar uses one of its stack. Against a
  foe beside the hero it strikes by hand and isn't used up. When the hero holds the field, **all** of them are picked
  up, with their own make and rarity; a unique one picked up is the same one, not a second. When the last has been
  thrown the hand is empty, and the next blow is with bare hands.
  - The throw's practice is worked out from the weapon that was thrown, though it has left the hand by then.
  - A weapon that raises a pool lowers it again as it leaves, as when it is sold or dropped.
  - An attack that names no foe goes to the one beside the hero, by hand. With none beside, it is a throw.
  - A quest's item is never thrown, as a lost fight would lose it for good. Throwing it is refused with no turn taken;
    it still strikes by hand.
- **A `bomb`** is thrown at one foe, and does its price's share of its own damage, doubled against a foe
  ([action-points.md](action-points.md), section 3), and is gone whether it hits or not (combat.md, part 3).
  The throw is the hero's blow. As many are thrown in a turn as its points pay for, unless the bomb's author says
  `a_turn`.

## 9. What the player sees, and the gates

**What the player sees:**

- The weapon's card and the hero card show the count: "Arrows · 14". At five or fewer it is marked low.
- The offer for a shot says what it uses: "Uses 1 arrow (14 left)".
- The last one says so in the account: "That was your last arrow."
- A shop's card says what a bundle holds and how many the hero has: "20 arrows · you have 14".
- The narrator is told the count when it is low or gone. It may not say the hero runs out, finds some or reloads unless
  the turn committed it.

**A campaign setting,** "Ammunition": counted, or not counted (Q-645), with counted as the default. Not counted means no
type of ammunition is used up or shown, and no ability needs a weapon for it. The stalls still list it, marked as not
needed, so the setting can be changed back at any time. Thrown weapons aren't used up
either. Bombs always are: they are things spent, like a potion. The rule on changing weapons (Q-648) stands either way.

**In the code:**

- No new mechanic. `fight` returns the shot's removal with its other changes and goes on with a trial copy of the state
  that has it applied, as the rules on offences already do. `trade` sells bundles. A weapon's type
  is worked out by one function that the fight, the offer, the card and the shop all ask.
- A new item kind, `ammunition`, in place of reading that item type as a curio. An item's row names its type.
- World authoring: the types, a weapon's `ammunition`, their checks, and the authoring prompt. An unknown type is
  refused when a world is adopted; in an installed world the weapon falls to the next way of finding its type.
- **What is stored, and its document versions** (Q-646):

| Step | Stored | In a running campaign |
|---|---|---|
| 1 | `ammunition` stacks | An Arrow Bundle becomes 20 arrows. For each type the hero's weapons take and they have none of, they are given a bundle |
| 2 | the stalls' offers | Every stall is given the types section 5 says it sells, and that of any shooting weapon the hero owns by then. An offer already there is left |
| 5 | on the fight, the shots the hero has used, by type | An open fight starts at none. A hero with an ability that needs a shooting weapon and no such weapon is given one, with its bundle; the stalls' offers are then written again |
| 7 | on the fight, the thrown weapons, with their own rows | an open fight starts at none |

Each of these is a version of its own with its upgrade. The setting needs no version: a campaign without it reads the
default.

**Gates,** beside the usual ones:

- A shot and its count commit together, and undo puts the shot back.
- **The last shot fired in the turn the fight is lost**, to a creature that robs the hero and to the watch that jails
  them: the turn commits both times.
- Each row of section 4's table, for every striking ability in the three bundled trees and the generic one. Each
  ranged one not paid in power is refused with a sword in hand and with no shots.
- A hero with an empty weapon and nothing else always has an action that isn't refused, in text and on the grid.
- Changing weapons costs its points from both routes; a shield taken up or put away changes the defence at once.
- The four ways a type is found; a sling in a world that says nothing; a weapon marked `none`.
- **No path of any bundled tree or the generic one starts with an ability its pack can't use,** and the same in a
  running campaign after step 5's upgrade.
- Every settlement of every bundled world sells each type section 5 says it should, at night and on a holy day, in a
  running campaign too, and after the game master designs a weapon of a new type or a story quest brings one. A typed
  "buy arrows" works for a hero who has none.
- No loop of buying and selling pays, with a stolen bundle and a fence too, and with a seller who asks less than the
  stall. "Buy 20 arrows", "buy 30", "buy 2", "buy two bundles" and "buy arrows" give 1, 2, 1, 2 and 1.
- Steps 1 to 4 change the published-world golden (new definitions, offers and versions), and each commit explains how.
  From then on, step 5 with the setting off changes the outcome of no turn in it.
- **Balance:** the bands hold for a hero who shoots, with the price above. The measures are the shots used in a fight,
  what they cost against what the fight earns, and how often a hero runs dry between two towns. This needs the
  simulation players of the edge plan's step 2s.
- The intent gate, for "buy 2 arrows", "buy two bundles of arrows", "pick up the arrows", "draw my sword", "throw the
  flask at the wolf" and "reload".

### Build order

| Step | What | Needs |
|---|---|---|
| 1 | Types, the item kind, how a weapon's type is found, starting bundles, the first upgrade. Nothing is used up yet | |
| 2 | Selling bundles at every stall, what shots are worth, the second upgrade | 1 |
| 3 | Content: shooting weapons for the bundled worlds, and someone who sells them (Q-647) | 1 |
| 4 | Changing weapons in a fight (Q-648): [action-points.md](action-points.md)'s step 5 | that plan's step 2 |
| 5 | Using shots up, running out, abilities that need a weapon and the weapon given for them, the setting, and what the player sees | 2, 3, 4, the edge plan's step 2s |
| 6 | Picking up, and what creatures leave | 5 |
| 7 | Thrown weapons and bombs | 5, 6 |
| 8 | Reloading, if Q-641 says yes, with its own simulation. One more document version: the shots in each weapon, on the fight | 5 |

Steps 2 to 4 come before step 5, so that no one can run out before there is somewhere to buy more and a way to draw
another weapon, and so that the balance simulation has weapons to measure.

## 10. Owner questions

None is open.

### Decided

| Q | Question | Decision |
|---|---|---|
| Q-640 | **Is there ammunition?** | Yes: counted, bought by the player, and each weapon takes its own type. Decided by the owner, 2026-12-18. It replaces gear-and-items.md's "no ammunition". |
| Q-641 | **Magazines and reloading**: should a pistol or rifle hold a few shots, and cost four action points to reload? | **Changed: yes, as the last step** (8), for `pistol` and `rifle`, if the simulation holds. It was "not at first" while a reload would have cost a whole turn. With points it makes a firefight play differently from archery. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-642 | **With none left, can the hero still strike a foe beside them** with the empty weapon, as with bare hands? | Yes. Otherwise a hero with only a bow could be stuck. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-643 | **Half the arrows, bolts and stones are picked up** when the hero holds the field? | Yes. It rewards winning, and archery stays cheaper than firearms. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-644 | **Companions don't count their ammunition?** | Yes, they don't. The hero's own is enough to manage. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-645 | **A setting to turn counting off**, with counting on by default? | Yes, as hunger and thirst have one. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-646 | **Running campaigns get a bundle** for each weapon they own that has none, and a hero whose ability needs a shooting weapon gets a plain one? New heroes get the same. | Yes. Without them an archer's next shot would be refused, and Aimed Shot, which some heroes start with, could never be used. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-647 | **Give the bundled worlds shooting weapons, and someone who sells them?** Vesper-9, a cyberpunk city, has none today, and neither it nor the Market Road has anyone who sells a weapon. | Yes: two or three for each world, sold by one person in each, who sells the ammunition too. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |
| Q-648 | **Changing weapons in a fight costs four action points**, on the gear panel too? Today the panel does it free, and armour or rings as well. | **Changed** from the whole turn. Yes, and other gear can't be changed until the fight is over. Otherwise running out of arrows costs nothing. Accepted as recommended, by the owner's word for all open decisions, 2026-12-18. |

## 11. Out of scope

- Special shots: fire arrows, armour-piercing rounds (with the kinds of damage).
- Covering fire that uses several shots, and firing modes.
- Making ammunition at a workbench. Crafting could add it later with no new rule.
- Weapons that wear out.
- Laws that tax or ban ammunition. A world's laws on goods reach its markets today, not its shops or stalls.

## 12. Review record

**Action points (2026-12-18).** The owner decided them after the last review below. Q-641 (reloading), Q-648 (changing
weapons) and the steps they belong to changed with that. So did how fast shots are used, since a turn may now hold
several, and with it the size of a bundle. The agent reviewed it with the action points plan, and was satisfied in its
third round.

**Agent review round 4 (2026-12-18)**, on this draft: **satisfied.** Two minor points, both taken: only a reward given
as an `item:` id is refused, since most rewards are plain words (5); and a thrown weapon is neither the one given to a
hero nor counts as one on sale, since it takes no ammunition (4, 5). It agreed with every recommendation in section
10.

**Agent review round 3 (2026-12-18)**, on the third draft: not satisfied, with two major findings and three minor ones.
All were checked and taken:

| Finding | Fourth draft |
|---|---|
| A story quest brings new weapons too, and a reward can be made from its name alone | Both routes carry the stalls' offer; adopting a world refuses a reward it doesn't define (5) |
| The Market Road defines a bow that no one sells, so a hero there could still be stuck | The Shortbow is sold wherever no one sells a shooting weapon (5) |
| The Shortbow's price, the given weapon's level and which one it is | Said (4, 5) |
| A seller cheaper than the stall could be bought from and sold to at a gain | Capped by the cheapest bundle anywhere too (5) |
| What happens when a quest's item is thrown | Refused, no turn taken (8) |

**Agent review round 2 (2026-12-18)**, on the second draft: not satisfied, with four major findings and five minor ones.
Every finding was checked in the code, and all were taken, the first with a different answer:

| Finding | Third draft |
|---|---|
| About ten places read the stored offers themselves and would miss offers worked out on reading, the list of what a line may name first | **Different answer:** the offers are stored with the stall's others, as the tent's was, so no reader changes (5) |
| Three starting paths have Aimed Shot and no shooting weapon | They are given one, in running campaigns too; a world with no such weapon has the Shortbow at its stalls (4, 5, Q-646) |
| One shot was valued at 40 copper, so a fence paid 320 for a bundle of 8 | Valued as a twentieth of the bundle, over the whole count (5) |
| A weapon seller who is away, shut or dead leaves a town with no supply; "deals in weapons" was undefined | The stall always sells it; who buys it back is said exactly (5) |
| "Buy two bundles" and "buy 2 arrows" read the same | A slot for the unit, and both in the intent gate (5, 9) |
| The last thrown weapon's practice, its pool, uniques, an unnamed target, quest items | Each decided (8) |
| Wielding what is in hand; what the panel lists in a fight | No turn; only what a fight allows (4) |
| The golden can't stay the same; a robber takes one thing, not a stack | Corrected (9, 4) |

**Agent review round 1 (2026-12-18)**, on the first draft: not satisfied. Every finding was checked in the code, and all
were taken:

| Finding | Second draft |
|---|---|
| Blocker: the test for which abilities shoot missed some, and a ranged ability ignores what is in hand | By the pool it is paid from and its reach; a shooting weapon must be in hand (4) |
| Blocker: the last shot fired as the fight is lost would make the reducer refuse the turn | The shot leaves the pack first, and everything after reads the pack without it (4) |
| The gear panel changes weapons free in a fight | One rule for both routes, Q-648 (4) |
| "Buy 20" would give 10, or 200; one shot costs less than a coin | Bundles of 20; a count is rounded up to bundles (5) |
| Selling shots one at a time paid more than a bundle cost | Whole bundles only (5) |
| Laws don't reach shops, and a ban would have contradicted a sure supply | Out of scope (11) |
| "What its world's weapons shoot" was undefined | The world's own weapons and the hero's, worked out when offers are read (5) |
| One document version didn't cover the steps; content came last | A table of what each step stores; content and weapon changes before shots are used up (9) |
| Slings, unclassified weapons, an empty weapon's cases, what "won" means, loot, bombs' target, stolen stacks, a hero felled first | Each decided where it belongs (2, 3, 4, 6, 8) |

## 13. As built, and what was measured

Built on 2026-12-19. What a weapon takes, and the types, are `rules/interactions/ammunition.py`; what a fight does with
shots is `rules/combat/shots.py`; stalls are `rules/economy/ammunition_trade.py`.

**Where it differs from the plan:**

- **One document version, 60, not four.** The steps landed together, and the upgrade can be run twice with no harm.
- **What a fight holds needs no upgrade:** an open fight without the new records reads as none used, none thrown and a
  full weapon.
- **A pistol's reload costs 3, not 4.** See below.
- **Bombs have no limit a turn.** The plan began with one and said the limit goes if the bands hold without it.
- **A typed "equip the hunting bow" takes the best of several of one name.** The gear panel still takes the exact one
  chosen. The simulated player once went round and round between two bows.
- The count is told in the account from five left, and when a loaded weapon is empty.
- A weapon's author writes `holds` and `reload` beside its `points`; a creature's writes `ammunition`. Publishing
  refuses numbers out of bounds and types nobody knows.

**Reloading** (`scripts/rpg_points_sim.py loading`, 480 fights a row, fights won). A pistol that is never loaded wins
0.72:

| A pistol holds | Reload for 4 | For 3 | For 2 |
|---|---|---|---|
| 6 | 0.60 | **0.68** | 0.68 |
| 8 | 0.64 | 0.69 | |
| 12 | 0.67 | | |

Q-641 said yes if the simulation held, so the price became 3. A rifle wins 0.45 whatever it holds and whatever
reloading costs: at 5 points a shot it has points over each turn to load with. It stays at four shots and 4 points.

**Bombs** (`bombs`, 480 fights a row at levels 4 to 6, 400 at level 1). What one that hits takes off a foe's health:

| | 2 points | 4 points | 8 points |
|---|---|---|---|
| Common, level 1 | 16% | 33% | 65% |
| Common, levels 4 to 6 | 6% | 13% | 25% |
| Legendary, level 1 | 24% | 57% | 114% |
| Legendary, levels 4 to 6 | 10% | 22% | 44% |

Against 0.77 of fights won with none at levels 4 to 6, three bombs win 0.75 to 0.80, one a turn or as many as the points
pay for. At level 1 nearly every fight is won with or without them (0.99). So a limit changes nothing.

**Potions** (`potions`, 480 fights a row). Three healing potions of 4 points win 0.92, against 0.77 with none. Before
points, when one took the whole turn, three won 0.91. So points raise it by about one in a hundred, and potions need
neither a higher price nor a limit.

**A whole campaign** (`rpg_balance_sim.py`, 42 campaigns of 500 turns). In the starter town the hero shoots about
three times a fight, pays about a fifteenth of what they spend for it, and the middle campaign has one turn in 500
with an empty pack. In Aurelia most heroes fight by hand. Both stay inside their bands
([action-points.md](action-points.md), section 14, says which floor moved and why), and Aurelia's early share of fights won,
out of its band since the guild came, is inside it.
