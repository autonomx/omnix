# Powers: magic, hacking, faith and gear on one set of rules, and each world's own way of having them

Status: **thirteenth draft, 2026-12-21. The owner accepted every recommendation in section 18 the same day (Q-751 to Q-783 and Q-809 to Q-817);
built on branch `rpg-powers`, all five steps, the code reviewed on 2026-12-22 (two rounds, satisfied), on `main` since the same day.** Four forwarded reviews approved the shape and asked for exact rules where two builders could have built two
games; agents read each draft from the second on, but for the fifth, against the code. Their points are taken in here or answered in the review
record. A reviewer new to it read the whole eleventh draft, then the changes in the twelfth and in this one, and is satisfied with all five steps
as ready to build. Checked against `main` at document version 67, by reading; nothing was run or played for it. The owner asked on 2026-12-21
whether the game has a magic system, and its equivalent for cyberpunk, modern and medieval worlds. The answer was: one ability system under every
world, renamed for each, in which magic and hacking don't yet play differently from a sword.

**The heart of it is the rule every plan keeps: code decides what happens; the model never decides.** What a power
costs, whom it reaches, whether it lands, what it leaves behind, what it risks and who noticed are decided by code from
closed data and seeded rolls named by purpose. The World Forge's model names a world's powers (a proposal checked like
any other) and the narrator phrases what was committed.

This note is the "powers plan" three others hand work to:

| From | What it left here | Where |
|---|---|---|
| [belief-and-culture.md](belief-and-culture.md), Q-466 | whether `divine` abilities need a creed, and what they cost | section 9, Q-769 |
| [disease-and-medicine.md](disease-and-medicine.md), out of scope | healing by powers beyond its Q-504 | sections 6 and 10 |
| [edge-reactions-and-sustain.md](edge-reactions-and-sustain.md), "What comes after", items 4 and 5 | kinds of damage, control, abilities for companions | sections 4, 5 and 8 |

Q-784 to Q-808, Q-839 to Q-841, Q-844 to Q-846 and Q-849 to Q-863 belong to [conduct-and-character.md](conduct-and-character.md), and Q-818 to
Q-838, Q-842, Q-843, Q-847 and Q-848 to [deep-quests.md](deep-quests.md). The next free question number is Q-865. This draft asks nothing new. What
each review found is in [powers-reviews.md](powers-reviews.md).

## 0. Why: what the engine has today

Functions are named rather than lines, since lines move.

- **One ability system.** A world's growth tree (`rules/player/tree.py`) holds paths, skills with ranks 0 to 5, abilities
  in tiers 1 to 4 and augments. An ability is paid from `stamina` or from the power pool, always stored as `mana` and
  named by the world: Mana in the Market Road, Aether in Aurelia, Bandwidth in Vesper-9.
- **Twelve sources of power, which change nothing.** `POWER_SOURCES` lists magic, technology, psionic, divine, occult,
  mutation and more. Every ability in an adopted tree already carries one, by default if not by choice. It is a label: no
  rule reads it.
- **A power that attacks is a stronger blow with the weapon in hand.** `ability_use.in_fight` turns its health damage
  into a bonus (every 4 is +1, `DAMAGE_PER_BONUS`). That bonus is **damage, not accuracy**: it is added once a
  turn, and `blows.strike` doubles it against a foe, since foes have doubled health. All else is the weapon's: `blows.strike` rolls the
  weapon's accuracy and damage, and halves the whole if the foe resists the weapon's **material**. So Arcane Bolt (−12) is
  a dagger's blow with 6 more damage, and an iron-proof creature halves it because the mage holds an iron dagger.
- **A power skill can't make a power hit harder or truer.** `tree.py` keeps the rank effects `hit`, `damage` and `critical`
  for weapon skills. All seven power skills in the three worlds give a larger pool, lower costs and shorter cooldowns. A
  mage's Arcane Bolt gets truer by training with daggers.
- **No kinds of damage and no areas.** Fireball (−20) strikes one foe. Nothing burns, and nothing is weak to fire as
  such: a weakness is tried by the words of a weapon's blow (`blows.weakness_of`).
- **Conditions that nothing causes.** `rules/combat/conditions.py` carries out `bleeding`, `burning` and `poisoned` (health
  lost each turn) and `stunned` (a lost turn). Nothing in play causes any of the four: a weakness struck costs a foe its turn
  by a mark of its own (`lost_turns.reel`). A
  creature's `condition_immunities` is stored and read by nothing.
- **Effects that are only told.** 22 of the three worlds' abilities have at least one effect no rule keeps, and 10 have
  only such effects ([edge-abilities-inventory.md](edge-abilities-inventory.md)). They say "Story only" (Q-631).
  Detect Magic and Vesper-9's Ping are among them. Ghost Door, which should open a way in, opens none.
- **Only the hero has powers.** Foes have named attacks (`points.attacks_used`) with a damage range, and no more. The
  `caster` tactic means "goes for whoever casts", not "casts". Companions strike; as they rise they pick +1 to hit, +2 health or +1
  on checks (`rules/party/paths.py`), never an ability. A hero's healing ability heals the hero alone, and a companion in the
  `support` role heals nobody.
- **Nothing wears out and nothing holds charges.** No item has either; only a ride can be broken.
- **No way of having power is different from another.** Every ability is bought with points on rising. There is no
  spellbook, no program to find, no price for failing, no ward or network to break into, and no law against any of it.

What is already right, and is kept: action points, squares and reach, readied and sustained abilities, the lock that stops
a foe losing two turns running (`rules/combat/lost_turns.py`), "Story only", and augments.

## 1. What the player experiences

Five short scenes, all on the same rules. The names are examples: each world gives its own.

- **Fantasy.** Three wolves stand together on the ice. Fireball takes all three; two still stand, one burning. The frost
  drake behind them only shrugs at cold and flinches from fire. The next town has outlawed sorcery: a warding charm goes
  unseen, a fireball in the square doesn't.
- **Cyberpunk.** The gang's drone ignores a threat and is ruined by a Short Circuit; the ganger with a chromed arm feels it
  too, and so would the hero with theirs. Before the job come two workings of an hour each: one opens the service door, the other
  blinds the cameras. A third intrusion into that company's places within a week tells it who has been there.
- **Modern.** No magic at all. A medic's kit treats a friend across the room; a flashbang dims everyone near it; a breaching
  charge opens the door and is heard. Without the kit in the bag, the medic's skill has nothing to work with.
- **Medieval, without magic.** The "powers" are a surgeon's hands, a siege engineer's fire pots and a captain's shout. The
  world has no power pool at all. The surgeon spends clean linen, the engineer the pots, and the captain their breath.
- **A world of faiths.** A lay healer of the River Mother can close a wound while they keep her ways. Having broken her taboo,
  they cannot, until penance is done. Nobody is told that a goddess decided it.

## 2. Principles

1. **One system, and no branch for a genre** (AL021, Q-751). The engine holds short closed lists: kinds of harm,
   conditions, shapes, ways of having power, risks. A world picks from them and names them. "Magic" appears in no rule.
2. **Different choices, not different words.** Each entry in a list must change what a sensible player does. One that
   doesn't is taken out. The test is the edge note's: a sword fight, a firefight and a fight against machines must each
   call for different choices.
3. **Nothing promised that isn't kept.** Every effect an ability can be written with has a rule that carries it out, or
   leaves the authoring list (Q-761).
4. **What lasts is a number, the moment is an edge** (Q-619). A condition that lasts never gives advantage or
   disadvantage.
5. **No second roll to resist, no slots, no classes.** The things [rules-coverage.md](../rules-coverage.md) lists as chosen
   not to have stay out: classes, spell slots, saving throws, long and short rests as resources, and the rest.
6. **Foes play by what the player can see.** A foe's strongest power is announced a turn before it lands (section 7).
7. **No god acts** (Q-466). A power of faith depends on the hero's own conduct, which code already records.
8. **What something is, and what it is paid in, are two things** (Q-752). A power may cost a pool, stamina, supplies, time,
   or nothing but a limit on its use.
9. **The same rules for whoever uses it** (Q-782): hero, companion or foe. Where a number comes from and what is paid may differ.
   Every difference that remains is in the table of section 7.
10. **A world that says nothing plays as it does today.** Learning by points, no risk, no law.

## 3. Before step 1: the contract of a power

**What a power is** (Q-752): an ability whose author gave it a `power`, naming one of the sources in its world's `powers`
section (section 9). Nothing is worked out from what it costs or from the words in its name. An ability without one is an
ordinary act of skill and keeps today's rules, whatever it is paid in. So the medic, the siege engineer, the captain and
the duellist can have powers in a world with no pool, and a swordsman's Power Strike needn't be one.

The mark is a new field because the `power_source` label is on every ability already and so separates nothing.

**Every power answers the same eight questions.** Each has a default, so an author writes only what differs.

| Part | What it says | If nothing is said |
|---|---|---|
| **Source** | which row of the world's `powers` it belongs to | it isn't a power |
| **How it is had** | the source's ways (section 9), or its own in their place (Q-781) | the source's |
| **What it needs** | a **tool** that is carried and not used up; a **creed** held; a **patron** in good standing | nothing |
| **What it uses up** | a **supply** (a kind of item, and how many); one use of a **device** | nothing |
| **What it costs** | the pool, stamina, or both (Q-780) | today's `resource_cost` |
| **How often, how long** | action points and cooldown in a fight; so many **uses** in a fight or in a day; outside a fight five minutes, as today, or hours for a working (section 10) | today's points and cooldown, and no limit of uses |
| **How it lands** | whom it may be aimed at, range, shape, what carries it, its skill, its effects (sections 4 to 6) | today's; but no carrier, and so no blow, unless one is written |
| **What follows** | its risk, and whether it shows (section 9) | the source's |

- **Three kinds of thing, and no item is two of them for one power.** A **tool** is carried and not used up: a deck, a surgeon's
  roll. A **supply** is used up: a flashbang, clean linen, a fire pot. A **device** holds a stated number of uses, all of which come
  back at dawn: a scanner, a charged wand. Devices are new: no item holds charges today. One stores a number and a day. It never stacks with another, and
  keeps its count whoever carries it. Nothing breaks or wears out.
- **Named exactly.** A tool, supply or device is a kind from the gear rules or an item of the world by its id. The rule
  never reads an item's name.
- **Uses** are the hero's own count for one power, so many in a fight **or** so many in a day, never both. A fight's limit it in fights only, and are
  all back when the next one begins. A day's are one count, in a fight and out of it, and are all back at dawn. A respec gives none back.
- **These come with step 4.** Until then a tree that names a tool, a supply, a device or a number of uses is refused, so what this plan says of them
  at steps 1 to 3 holds from step 4 on. The same goes for every other field here: before its step (section 12) it is refused, never quietly dropped.
- **Costs together.** `resource_cost` can already hold stamina and the pool in one ability. A supply or a device's use is
  added beside them. All are paid at once or not at all.
- **Shown before it is confirmed:** what it needs and whether the hero has it, everything it will use up and how many are left, whom
  it will catch, its risk, and any law the hero knows of.

**The order of one use**, for anybody:

1. Is it known, and are its needs met? If a weapon carries it, would today's rules let that weapon strike this target now? Can it touch this
   target, and is it strong enough for this lock or ward? Can all of it be paid? If not, it is refused with the reason, and nothing is spent.
2. Everything is paid. (A working pays when it ends, section 10.)
3. It is rolled, for each target. Aimed at a friend, oneself, a thing or a place, it has no roll.
4. Its effects are handed to the rules that own them: harm to combat, illness to the disease plan, locks to crime, word to
   word. The powers rules only put them in order.
5. The source's risk.
6. Who noticed.

**A power that does no harm, aimed at someone unwilling** (Q-811), has no carrier (section 4). It rolls to hit by the sum section 4 gives a power
carried by itself, so it names its skill too. There is no damage roll and no strong hit. On a hit its written effects land, unless the target is
immune (section 5); on a miss nothing does. It may name a kind of harm, which here decides one thing only: whom it can touch. **It may have any
shape:** a cloud that only silences rolls once for each one it catches, and harms none of them.

**One a turn.** Harmful or not, a power takes the turn's one use of an ability against a foe, as a striking ability does today. Two things stand
outside that, each for its own reason:

- **the 13 hindering abilities of adopted trees** keep the whole of today's rule: they land without a roll and aren't counted;
- **a plain power** (Q-817, section 4) rolls like any other, but is used like a weapon's blow, as often as the points allow.

**What is spent, and what comes back** (Q-810):

| What happened | Pool, stamina | Supply | Device's use | Cooldown, and one of its uses | Time |
|---|---|---|---|---|---|
| refused | kept | kept | kept | not begun | none |
| it worked, or missed | spent | spent | spent | begun | spent |
| a finding power with nothing to find | **given back** | spent | spent | begun | spent |
| a working, success or "at a cost", or a `seek` with no answer | spent | spent | spent | begun | spent |
| a working that failed | spent | half, rounded up | spent | begun | spent |
| a working broken off | kept | kept | kept | not begun | the hours so far |

"Gives back the cost" in this plan always means the pool and stamina, never anything else.

## 4. Step 1: a power's own blow

**A power that strikes says what carries it.** The Market Road's Arcane Bolt is "a dart of pure force", but Aurelia's Ember
Brand is "brandfire along the blade" and its Far Step ends in a bow shot. So a power gains `carried_by`:

- `itself`: the power's own blow, by the sums below. The Forge writes this unless the text puts it on a weapon.
- `weapon`: today's blow with the weapon in hand, whose bonus may have a kind of harm.
- **Nothing said**, on an ability without the `power` mark: today's rule, unchanged. That is every tree already adopted, so no running
  campaign's fights move (Q-776). On a power, nothing said means it strikes nobody: it is section 3's power that does no harm, and one with health
  damage written on it as well is refused before play.

**Shape, carrier and harm are three answers, not one:**

| | Carried by itself | Carried by a weapon | No carrier |
|---|---|---|---|
| **`one`** | its own blow | the weapon's blow | no damage: only what is written to land |
| **an area** | its own blow at each one caught | refused before play | no damage: a roll for each one caught, and only what is written to land |

**When a power strikes.** One with a carrier strikes, **whether or not health damage is written on it**. (Today a strike is known only by that
written damage, and the tree's check refuses an amount of 0. Both must learn to read the carrier.)

- Carried by **itself**, it must name a kind of harm.
- Carried by a **weapon**, it may. With none, it is the weapon's blow and the bonus, and a resisted material halves the whole, as today.
- Its **bonus** is the harm written, without the minus sign, divided by 4 and rounded up: 3 for Arcane Bolt's −12, and 0 if none is written.
- So a striking power with no harm written **still does its blow's ordinary damage**. One that is meant only to hinder is written without a carrier
  (section 3), and the tool that writes trees says so to the author.

### To hit (Q-783)

| Term | Carried by the weapon (today's) | Carried by itself |
|---|---|---|
| die | d20 | d20 |
| weapon | its accuracy | none |
| level | (level − 1) ÷ 3, rounded down | the same |
| attribute | the better of strength and dexterity | the one its skill names |
| skill | the weapon skill's `hit` | its own skill's `hit` |

- **The same for both:** an attribute counts only when it helps; wounds, sickness, fatigue, a heavy load, cover, a foe's unspent points and edges;
  a ranged one is less true with a foe beside the user. So do today's three helps: the power's own help to its blow, and a running
  boost or a held ability, whichever is more.
- **Range.** One carried by a weapon reaches as far as today's blow with it. A `range` written on such a power is refused. Any other power has a
  `range` in squares, 6 if it says nothing, and needs its target in sight. The weapon in hand never changes it: 1 is a foe beside the hero, 2 is
  two squares off, with a dagger or a polearm. (Today's rule for an ability, `ability_use.in_fight`, takes 1 and 2 as the weapon's own reach.
  That stays for abilities that aren't powers.) **By hand** is a range of 1 or 2, and decides two things only: in a text fight such a power needs
  its target engaged with the hero, where a longer one reaches anybody; and it isn't ranged (next). (The rule reads a range already, but
  `normalized_tree` drops it, so a tree must learn to keep it.) `line` and `around` have the reach of their shape.
- **What counts as ranged,** for the foe beside the user: a range above 2, a `burst` and a `line`. One by hand and an `around` don't.
- **Cover in an area:** in a `burst`, whoever stands in the middle square has the cover they have from the user, and the others caught have none:
  it breaks right beside them. In a `line` or an `around`, everyone has the cover they have from the user. In a text fight there is none, as
  today.
- `hit` and `damage` mean the numbers the ranks give, not how many ranks there are. A power skill keeps pool, cost and cooldown as choices, and
  its author may now also choose `hit` and `damage`, under a weapon skill's caps: 1 or 2 a rank, 5 in all. A rank still gives one or
  two things. `critical` stays for weapons.
- **Every power carried by itself names its skill, and the skill names its attribute.** The name goes in a new field, `rolls_with`: a skill of
  the role `power` on the ability's own path. It isn't `requires_skill`, which decides whether an ability can be learned; `rolls_with` never
  does, and at rank 0 the skill simply adds nothing. Fireball, Searing Arc and Far Step name no skill today.
- **A power skill needs a pool only if it gives one.** Today `tree.py` refuses the role `power` in a world with no pool. It should refuse only a
  rank that enlarges a pool the world doesn't have, or the captain could never have such a skill.
- **No critical for a power carried by itself.** In this game a critical comes only from a weapon skill's `critical` ranks; without them a natural
  20 is a high roll and no more. Carried by a weapon, a power keeps the weapon's criticals, and **a critical counts as a strong hit**.

### Damage (Q-753, Q-809)

"Price" is what the blow costs in action points. A power that names none costs 4 when it carries itself, and the weapon's own price, 3 at
least, when a weapon does (`points.ability_price`). **The share** of a number is that number × price ÷ 4, to the nearest whole, halves
up (`points.share`). Every other division rounds down.

**Carried by the weapon**, in this order:

1. **Weapon part:** the share of (the weapon's roll + strength when it helps + the weapon skill's `damage` + a critical's most).
2. **Power part:** the bonus, and a weakness's 4 likewise, doubled against a foe.
3. **Armour**, less what the weapon pierces, comes off the weapon part. What is left of it comes off the power part, counted as the kind of
   harm says. Neither part goes below 0.
4. A **resisted material** halves the weapon part. A **resisted kind** halves the power part. A kind that can't touch the target
   leaves no power part; the blow itself still lands.
5. The two together, 1 at least.

The weapon's material and the power's kind are asked apart: neither ever stands in for the other. With no kind of harm, step 4 is today's: a
resisted material halves the sum of both.

**When the armour is more than the weapon part,** at a bonus of 3, doubled to 6. A blow for 3 points that rolls 3 has a weapon part of 2, and the
foe has armour 5. The weapon part is 0, and 3 of the armour is left over. Of a `heat` power it takes all 3: **3** are left. Of a `shock` power half
of 3, rounded down, is 1: **5**. Of a `mind` power nothing: **6**.

**Carried by itself**, in this order:

1. **Base:** the share of (a roll of the **common blade** + the attribute when it helps + the skill's `damage`).
2. Plus the bonus, and 4 more for a weakness that hurts more (below), both doubled against a foe.
3. Less the armour, counted as the kind of harm says. 1 at least.
4. Halved if the kind is resisted, 1 at least.
5. Halved for anyone in an area but the one aimed at, 1 at least.

Damage to the party then goes through the campaign's "damage taken" setting, as today.

**Worked through**, at level 3, for a price of 4 and a bonus of 5 (−20): the die gives 4, the attribute 2, the skill 1, and the foe has
armour 2. The roll's part is 7, and the bonus doubled is 10.

| | Carried by the weapon | Carried by itself |
|---|---|---|
| nothing resisted | 7 − 2, + 10 = **15** | 7 + 10 − 2 = **15** |
| the material resisted | 5 halved, + 10 = 2 + 10 = **12** | 15: there is no material |
| the kind resisted | 5 + 5 = **10** | 15 halved = **7** |
| both resisted | 2 + 5 = **7** | 7 |
| caught at the side of an area | – | 15 halved = **7**; if resisted too, **3** |

Fireball costs 5 points, so its roll's part is 9 and it does 17.

**The common blade** is a neutral measure, not an item: `gear.numbers("blade", level, position("common"), …)` with accuracy 0, the
middle of the world's own band for main-hand weapons at the user's level. The engine always knows it, even in a world where nobody
makes a blade.

| Level | Common blade | Bonus against a foe, −12 / −20 / −32 | A normal foe's health in a fight |
|---|---|---|---|
| 1 | 1 to 3 | 6 / – / – | 14 to 28 |
| 3 | 2 to 6 | 6 / 10 / – | 26 to 52 |
| 6 | 4 to 9 | 6 / 10 / – | 42 to 90 |
| 9 | 5 to 13 | 6 / 10 / 16 | 60 to 126 |

(The derived budgets; a world may set its own. −20 is a tier 2 amount and −32 a tier 4 one, open from levels 3 and 9.)

**What has to change for this:**

- The bomb's road (`blows.strike(attack=…)`) lets an attack bring its own damage, but its accuracy still comes from the weapon and the
  weapon skill. A power needs its own.
- **What asks today whether an ability is paid from the pool must ask what carries it instead:** ammunition, needing a weapon that shoots, and the
  price of one that names none (`ability_use._no_shot`, `needs_a_shooter`, `points.ability_price`). Otherwise the engineer's fire
  pots would need a bow and use up an arrow.
- **Its ammunition too:** `hero_acts.manner` lets anything paid from the pool pass without a shot and with an empty weapon. A power carried by a
  bow uses an arrow and is refused without one, whatever it is paid in. An ability without the mark keeps today's rule.
- A `focus` keeps its larger pool and gains nothing here.

**The rest of a mage's turn** (Q-817). A power aimed at a foe comes once a turn and costs 4 or 5 of 8 or more points. The other half is
ordinary blows, which a mage without strength or a weapon skill strikes badly. A path that lives by powers may therefore have one **plain** power.
It is built only if section 14's even fights show such a path more than 5 points behind without it. It is exactly this:

| Part | A plain power |
|---|---|
| carrier, shape | itself, `one`; it names a kind and a skill like any other |
| sums | section 4's, with the skill's and attribute's part, and **no bonus**; armour, resistance and a weakness count as always |
| what it leaves | nothing: no condition written, and none on a strong hit |
| price | 4 action points, and nothing else |
| how often | as the points allow; it isn't the turn's one power |
| what follows | no `backlash` or `trail`, whatever its source has: several rolls a turn would make it the riskiest power there is. The law and who notices count it like any other |
| who | the hero only. A companion has their weapon for this, and a foe its attacks |

### Kinds of harm (Q-754, Q-755)

A power names one. A plain weapon's blow has none and keeps its material. A **strong** hit beats the defence by 5 or more. Conditions in
the last column wait for step 2; `corroded` and `jolted` come with step 1.

| Kind | Against armour | Whom it touches | On a strong hit |
|---|---|---|---|
| `heat` | as usual | all | `burning` |
| `cold` | as usual | all | `slowed` |
| `shock` | half counts, rounded down | all | `jolted`, and from step 3 it breaks what the target was preparing or holding |
| `blast`, a blow of sheer force | as usual | all | `off_guard` |
| `corrosion` | as usual | all | `corroded` |
| `toxin` | as usual | nothing that isn't alive | `poisoned` |
| `mind` | none counts | nothing without a mind | `dimmed` |
| `signal` | none counts | only machines, and people with augments, the hero included | `silenced` if it has a power, else `dimmed` |
| `spirit` | none counts against undead and spirits | half harm to everyone else | `pinned`, on undead and spirits |

- **`jolted`:** until its own next turn the target has no reaction, and no defence from points it held back. Those are today's two marks
  (`reacted`, `unspent`), so nothing new is stored. What a `shock` breaks comes with step 3: a foe's breaks what the hero holds, and the
  hero's breaks what a foe prepares.
- **`corroded`:** armour 1 less until the fight ends, once for each strong hit, never below 0: 3 at most, 1 at most on a boss. It is the
  one thing in this plan that adds up, and combat keeps it on the fighter.
- **A kind is not a shape.** Any kind may strike one target or an area. A thunderclap may be a `blast` on one foe, and a
  cloud of spores a `toxin` in a burst.
- **Who is alive, minded or a machine** comes from the kind of creature already kept (`rules/creature_kinds.py`), and a creature's own row
  overrides it:

  | Kind | Alive | Has a mind | Machine |
  |---|---|---|---|
  | person, humanoid, beast, dragon, aberration | yes | yes | no |
  | vermin, plant | yes | no | no |
  | spirit | no | yes | no |
  | undead, elemental | no | no | no |
  | construct | no | no | yes |

  So a lich's row says it has a mind. A golem of clay counts as a machine unless its row says otherwise, which matters only in a world that has
  both golems and `signal`; its author is asked. **Augments** are recorded for the hero alone today. Anyone else with a chromed arm is touched
  by `signal` when their row says so, never by their look.
- **A creature stands to each kind in one of four ways, never two:**

  | Way | What happens |
  |---|---|
  | untouched | no harm and no condition from it. A power carried by itself is refused with the reason before anything is spent ("Nothing in it to deceive: it has no mind"). One carried by a weapon is only the weapon's blow, and the choice says so. An area passes over them |
  | resisting | rolled as usual, halved, 1 at least; conditions still land. `spirit`'s half harm to the living is this, so it isn't halved again |
  | as usual | the sums as written |
  | weak | as usual, and it sets off today's weakness rule (next) |

- **What a weakness to a kind does** is what today's row with the effect `damage` does: 4 more, added to the bonus before it is doubled, and on a
  hit the target reels, unless `lost_turns` says it is owed a turn. A creature's row may ask for `stun` or `morale` in its place, as weakness
  rows can today. No ability tries for a weakness now, so this is new for the hero's powers; a foe's and a companion's never do.
- **One try for a weakness a turn**, hit or miss, blows and powers together. One blow is one try even when it could find two: the weapon's words
  or material, and the power's kind. The first of the creature's own rows that fits counts, and the 4 is never added twice. In an area only the
  one aimed at can be found weak.
- **A world names the kinds it uses**, two to six of them. Vesper-9 might say Surge for `shock` and Intrusion for `signal`.
  The player's card always shows the world's name and what the kind does.

### Areas (Q-756)

A power has a shape: `one` (the default), `burst` (a chosen square and the eight around it), `line` (up to six squares away from the user) or
`around` (the eight squares about the user). An area is carried by itself, or by nothing if it does no harm; never by a weapon. It is always
meant for foes: a power that mends or helps is for `one`. Walls stop it: a `line` runs straight or diagonally and ends at the first wall, and a
`burst` reaches only squares in sight of its middle, by today's rule of sight (`world/tactical_field.py`).

- **Everything is for each target by itself:** its own roll to hit, damage roll, **bonus**, armour, resistance, strong hit and condition. Paid
  once. The one aimed at takes the whole, each other one half (step 5 above). Harm by the turn is halved for them too, 1 at least. Every other
  condition is whole for everyone it lands on, since half a silence is nothing.
- **Who is the one aimed at:** whoever stands in the chosen square; for `line` and `around`, the one the player names. If nobody does, or the
  power can't touch them, everyone caught takes half. So a fireball centred on something fire can't touch burns its neighbours at half: that is
  meant, and the choice shows it. An area with nobody in it that it can touch is refused.
- **A guard doesn't step into an area.** Whoever is caught is struck where they stand.
- On the grid the squares decide, and the choice shows who is caught before the player confirms. In a text fight, `burst` and
  `line` catch the target and up to two more, and `around` catches those engaged with the hero. The line under the choice names them.
- **Which two more:** the foes engaged with the same person as the target, in the fight's own order (`living_enemy_ids`). If the target is engaged
  with several people, that person is the hero, or else the first beside it, as when a foe parts from the party (`distance.parted`). If it
  is engaged with nobody, the two more are others engaged with nobody. So a pack still coming on can be caught together.
- **In a text fight companions aren't caught** by the hero's: nobody can say fairly where they stand. On the map they have squares, and whoever
  of them stands in the area is caught by half, once the player has been asked ([fight-tactics.md](fight-tactics.md), 11). Whom a foe's area
  catches is in section 7.
- People who aren't in the fight are never harmed by an area. Letting one off among them is a matter for the law
  (section 9).

## 5. Step 2, first half: conditions that count

One closed list (Q-757), kept in `status_effects`, where four of them already have a row. Each is a number the player can read.

| Condition | What it does | Length | Group |
|---|---|---|---|
| `burning`, `bleeding`, `poisoned` | health lost: its strength, 1 to 4; doubled against a foe | 2 turns | harm |
| `slowed` | 2 fewer action points, but never fewer than one blow costs | 2 turns | number |
| `dimmed` | −3 to hit | 2 turns | number |
| `off_guard` | −2 defence | 2 turns | number |
| `pinned` | can't walk, close in or flee; may strike whoever is in reach. One exception: in a text fight the party falls back together, and that takes them along | 1 turn | denial |
| `silenced` | can't use a power; loses the one it was preparing, readied or sustaining | 1 turn | denial |
| `stunned` | loses its turn, as today | 1 turn | lost turn |

- **Two names were changed** so that they don't clash with today's: "held" is what the code calls readied and sustained abilities
  (`held_abilities`), and `exposed` is a boss whose weakness is bare. The conditions are `pinned` and `off_guard`.
- **Strength** (Q-813) is the power's tier. A foe's power writes its own, 1 to 4; if it doesn't, it goes by the foe's level: 1, then 2 from
  level 3, 3 from 6 and 4 from 9, the levels at which the hero's tiers open.
- **Harm by the turn is worked out once, as it lands:** strength, doubled against a foe, halved if the target resists that kind (`heat` for
  `burning`, `toxin` for `poisoned`, none for `bleeding`), halved at the side of an area; 1 at least. Armour never counts, and a weakness adds
  nothing. A tier 1 fire leaves 2 a turn on a foe, 4 in all, beside the 9 to 11 of the blow.
- **Its loss is a loss like any other.** Today's tick only lowers health (`runtime_turns`). After it must come what comes after a
  blow: a boss's phase, defeat, the others' nerve, the end of the fight, and for the party the "damage taken" setting. So the last foe
  may burn to death and the fight is over.
- **`slowed` always leaves the price of one blow.** The points a fighter begins a turn with are 2 fewer, but not below the price of their cheapest
  blow, nor above what they would have had. That price is: for the hero, a blow with what is in hand; for a companion, one with their weapon
  (`fighters.blow_price`); for a foe, `points.least_blow`, which is 5 for a creature that names no attacks. Closing in is still paid from the same
  points, so a slowed foe may reach somebody and have too few left to strike. It does little to a foe already beside its target with one dear blow,
  and much to one with several cheap ones or some way to come. That is meant. Blows struck early (`strikes_early`) are those of its next turn, so
  they too are paid from the lowered number.

**When it is counted.** Today every row is counted, and dropped, at the start of its holder's turn (`tick_start_of_turn_status_effects`).
For a condition of one turn that isn't a stun, that would end it before the turn it was for. So:

- **Harm** strikes and is counted at the **start** of the holder's turn, as today. Two turns are two losses.
- **Numbers and denials** are counted at the **end** of the holder's turn. One turn means the holder's next whole turn.
- **What lands or is renewed during the holder's own turn** isn't counted at the end of that turn. `slowed` landing then takes points from
  their next turn, since this one's are already dealt out (`hero_turn.begin`). The row says so in a mark of its own (`fresh`), lifted at
  that turn's end. `normalize_status_effect` drops keys it doesn't know, so it must learn this one.
- **A lost turn is a turn for every row but the stun:** harm strikes at its start, and numbers and denials are counted at its end.
- **A stun** is used up at the start of the turn it takes, as today.
- **All of them end with the fight.** Lasting illness and injury belong to the disease and medicine plan. A foe's venom that
  should outlast a fight is that plan's `bite`, not this `poisoned`.

**When the same one lands again.** There is only ever one row of each condition on anybody, and they never stack.

| Group | While it lasts | After it ends |
|---|---|---|
| harm, number | the longer length and the larger number are kept: never added, never shortened | may land again at once |
| denial | nothing happens | can't land again until the holder has finished one turn without it |
| lost turn | as `lost_turns` says | as `lost_turns` says |

- **On its last turn** the same table holds. Harm or a number landing again renews the row to the full length, even in the turn at whose end it
  would have gone; a denial isn't renewed, and ends when it would have. Once a row is gone, the next is a new one.
- **How the recovery is kept:** a small `recovering` table on the fighter, one mark for each denial. It is set **however the denial ends**:
  counted out, cleared by a power, ended by `lost_turns` or by a boss's new phase. It is lifted at the end of the next turn the fighter
  **takes**. A lost turn doesn't lift it. It can't be a condition row, since those are dropped when they end and keep only a fixed set of keys.
- **`lost_turns` stays the only authority on lost turns,** and it must learn a third cause beside reeling and a stun: conditions that leave somebody
  **nothing to do**. At the start of the turn the rule looks for one of these:
  - somebody in reach to strike, or whom they can close in on;
  - a prepared power that is due, one they can begin, or a quick one they can use. A `silenced` fighter has none of the three.

  One whose nerve has broken has only fleeing to do. If there is nothing because of a condition, the turn is a lost one: `pinned` with nobody in
  reach, say. If `lost_turns` says they are owed a turn, the denials end instead. `silenced` alone never costs one, since everybody has a blow.
  No mix of conditions can cost anybody two turns running. (The hero can always defend, use an item or fall back, so a denial never costs them a
  turn.)

**Whether it lands at all.** There is no second roll to resist (principle 5). For each target that was hit, in this order: can it be touched, by
the power's kind and by the condition's own (`heat` for `burning`, `toxin` for `poisoned`); does the creature's `condition_immunities` name the
condition (read at last, and its checker in `runtime_materialization.py`, which knows five names, must learn these); is it recovering; is it
there already. The result says which. An **immune** target still takes the harm; one **untouched** by the kind takes nothing of the power's own
part, harm or condition. An ability can carry one condition itself, through `apply_status`, which lands on any hit. Its kind of harm may add one
more on a strong hit. If the two are the same condition, it lands once.

- **Bosses shorten it** (Q-758): a creature with phases or of the highest rank has every condition for one turn, and
  entering a new phase clears them all, `corroded` too. **`off_guard` alone keeps its two turns on a boss.** With one it would end with the
  boss's own turn, before the hero could strike again, and `blast` would be worth nothing there.
- **The hit that opens a phase:** its condition lands first and the phase then clears it with the rest, so it leaves nothing behind. (Today the
  phase begins inside `blows.strike`, so what lands must be settled there, from step 1 for `corroded`.) `recovering` marks stay, and a power
  the boss was preparing goes on unless the hit itself broke it.
- **The 13 abilities that hinder today** keep their own rule, a separate `hindered` mark which the next one replaces. When a
  bundle's abilities are rewritten (Q-777), each either stays or becomes a condition, never both.

Pushing and disarming are left out. Pushing needs the grid work of the edge note's items 2 and 3, and disarming needs foes
whose weapons are things.

## 6. Step 2, second half: finding, opening, mending

**Mending others** (Q-759). A healing power may be aimed at a companion within its range, in a fight or out of one. The amount,
cost and cooldown don't change. `clear_status` naming a condition from section 5 ends it. Naming an illness or injury is the
disease plan's Q-504, and this plan adds nothing to it. If that plan isn't built, `clear_status` ends only section 5's
conditions.

**Finding and opening** (Q-760). Each effect goes to the rule that already owns the thing, and gets only what the hero could
have learned some other way. **It works only on a power**, an ability with section 3's mark. An adopted tree has none, so there these effects stay
"Story only" (Q-776); a new tree can't write them on an ordinary ability. Mending needs no mark.

| Effect today told only | What it does | Owner |
|---|---|---|
| clue `hidden_route`, `hidden_context` | finds what is hidden here, as a search that succeeded, without its roll or half hour; once a day in a place | `rules/exploration.py` |
| clue `hidden_threat` | names the next danger of this site; it can't surprise the party | `rules/exploration.py` |
| clue `local_tracks` | names what lives here and which way it went; +2 on the next hunt | `rules/exploration.py` |
| clue `local_rumor` | one true piece of word known in this place that the hero hasn't heard | `rules/word` |
| clue `social_leverage` | what this person openly wants; +2 on the next check with them, in this conversation. Never a secret | `rules/aspirations`, checks |
| `unlock_scene_affordance`, `unlock_travel_option` | opens what the ability says it opens, if the ability's tier is enough for it | below |

- **An ability that opens says what it opens:** `locks`, or the wards of named sources (section 10). Locks and wards share today's scale of
  difficulty, on which an ordinary lock is 13. Tier 1 opens up to 13, tier 2 to 16, tier 3 to 19, tier 4 anything. One too strong for it is
  refused before anything is paid ("This is beyond Knock").
- **A lock stays a matter for `rules/crime/locks.py`:** the power takes the place of the check, and everything after it is today's rule. It
  is a `break_in`, and the lock stays open until its owner's day next turns. Who notices the break-in is read at a fixed band,
  since there is no check to give one: a quiet power as a `success`, an open one as an act done in the open.
- **If there is nothing to find, it says so** and gives back pool and stamina (section 3's table). "Nothing hidden here" is itself worth
  knowing.
- **What was found is kept where it was found.** The day a place was read, the danger that can no longer surprise, and the +2 for the next hunt are
  one row on the place; the hunt uses up its +2, and the day's turn clears the row. The +2 with a person is a mark on the conversation, gone
  with its first check or its end.
- **A person's secret is never revealed by a power**, and never sent to the model. Reading minds in this plan means what
  somebody openly wants.
- **No power makes anyone like the hero.** Trust comes from what the hero did, and a cast alone is no deed. `social_leverage` gives
  something true to talk about; what is said with it earns the trust by today's rules.

**The authoring list shrinks to what is kept** (Q-761). `modify_relationship`, `unlock_dialogue_option`, `modify_faction_alert`,
`modify_price_modifier`, `modify_reputation`, `apply_scene_status`, `create_hazard`, `clear_hazard`, `change_location_state`,
`add_world_rumor`, `advance_quest_signal`, `complete_objective` and `grant_temp_affordance` can't be written into a **new** tree.
A tree already adopted keeps them, marked "Story only", as now.

**Since the Vesper-9 playtest (2026-12-22):**

- Mending also reaches whoever fights beside the hero in this fight, companion or not. Aimed at anyone else it is
  refused, never spent on the hero.

## 7. Step 3: foes with powers

**A foe's powers are a list of their own, `powers`, beside its `attacks`** (Q-762). A row has a name, `power` (its source), points, `shape` and
`range`; `damage_min`, `damage_max` and `harm` if it harms; and if it likes a `condition`, a `strength` and a `rest` (turns before it can be used
again; none if not said). Foes get no pool: the player couldn't see it, and `rest` does the same work.

They aren't rows among the attacks, because four of today's rules read that list and would go wrong:

| Today's rule | What stays true |
|---|---|
| `attacks_of`, `attacks_used`: a creature that names no attacks has one plain blow | it keeps it, whatever powers it has |
| `ranged_foe`: one shot among its attacks makes the whole creature a shooter, and a world may not mix the two | a clawed hag with a power from afar still closes in |
| `once_a_turn`: what its build, rank or phase adds goes to the first named attack that lands | never to a power: its written damage is all of it |
| `worst_turn`: the world check that a creature's whole turn fits its level's band | read for attacks alone; powers have their own check, below |

`numbers_at` scales a power's damage to the level the creature is met at, as it does its attacks'. An ordinary attack gets none of these new
fields, so nothing can carry a condition or a kind of harm without being a power.

**The same rules, and every difference** (Q-782, Q-812). Hitting, armour, resistance, areas, conditions, wards and who notices are one set of
rules for all three. What differs is here, and nothing else does:

| | Hero | Companion | Foe |
|---|---|---|---|
| **To hit** | section 4 | the companion's own sum (section 8) | the creature's own accuracy, as for its attacks |
| **Damage before the bonus** | section 4 | a common blade's roll at their level, and nothing else (section 8) | written on the power |
| **Bonus** | from the power | from the power | none: it is in the written damage |
| **Doubled against a foe**, once a turn and by the turn | yes | yes | no: only foes have doubled health |
| **Strength of conditions** | tier | tier | written, or by level (section 5) |
| **Needs, and how it is had** | section 9 | section 8 | none: whoever wrote the creature decided |
| **Pays** | section 3 | action points, uses, and supplies | action points, and turns of rest |
| **How many a turn** | one aimed at a foe, and a plain one besides (Q-817) | one aimed at a foe | one, a prepared one that comes included |
| **`backlash`** | section 9 | yes | yes, if its source has it |
| **`trail`, and the offence of using it** | yes | yes | not kept: neither the trail nor the crime rules keep a record of a foe |
| **Stunned by a power** | never by a foe's: a turn in which the player may do nothing is the worst turn in the game | yes | yes |

**The strongest ones are prepared in the open** (Q-763): on one turn the foe gathers it, on its next it comes. This is asked of **powers
only**; an ordinary attack, however heavy, stays as it is. A power is prepared if any of these is true:

- it has an area;
- it carries a condition that can cost a turn (`pinned`, `stunned`);
- it **doesn't fit in an ordinary turn**: its `damage_max`, and the worst its attacks could do with any number of points up to those left (as
  `points.worst_turn` reads them), come to more than the top of the world's band for a lone creature of its level, with what its rank adds. That
  is the check worlds already pass for attacks alone (`creature_findings`). By the derived bands the top is 5 at level 1, 11 at level 5 and 18 at
  level 10.

Every other power is a **quick** one. It is worked out once for each foe, as it joins the fight, so one called in later has its own.

**How much a prepared one may do:** three times that top at most. If its damage is the only reason it is prepared, twice at least, since it costs
the foe two turns to use. The world check refuses anything else, at any level the creature can be met at, and says which way to change it.

(None of this is a share of the hero's health. A new hero has about 100 and foes of the first levels hit for 3 to 6, so a share large
enough to matter would never be reached.)

**What it costs in action points.** Preparing takes the foe's whole turn, whatever is left of it: it neither walks nor strikes, nothing more is
paid then, and no points count as unspent, so its defence gains nothing. The power's own price is paid on the turn it comes, before anything
else. If the foe has fewer points that turn than the price, having been slowed since, it pays all it has and the power still comes. The world
check refuses a price above the points the creature has in a turn.

**A foe's turn, in order.** The first that applies decides:

| | What | A power it was preparing |
|---|---|---|
| 1 | `lost_turns` says its turn is lost: a stun, reeling, or conditions that leave it nothing to do (section 5) | was broken as that landed |
| 2 | its nerve has broken: it tries to flee, as today | was broken the moment its nerve went |
| 3 | **a prepared power is due: it comes**, before anything its behaviour asks. The points left go to closing in and to its attacks | used |
| 4 | what its behaviour asks: fleeing when badly hurt, calling an ally | it has none |
| 5 | it has a power it must prepare that is rested and that **its target allows**: it begins the first such | begun |
| 6 | an ordinary turn: one quick power at most, closing in, and its attacks, in the order below | it has none |

- **Before 2,** a foe the map has no square for yet (`distance.waiting`) does nothing at all, as today.
- **One target.** Whom it goes for this turn is settled by today's rule before the table is read, and serves 5 and 6 alike. That rule is
  `others.target_of`: where others fight beside the party for a turn, such as a caravan's guards, every second foe goes for the first of them; the
  rest choose by their tactics. **A `pinned` foe chooses only among those in its reach**, if there are any: whom it could strike, or use a rested
  power on, from where it stands. If today's rule names somebody else, it takes the first of those in the party's order.
- **What a target allows.** A power is allowed if they are in range and **some part of it can land on them**: harm whose kind can touch them, or a
  condition they aren't immune to. So one that only stuns is never aimed at the hero. If all a quick one does is a condition, it isn't used on
  somebody who has that condition or is recovering from it. The foe never looks for somebody else because a power would suit
  them better. "The first such" is always in its author's order.
- **At 3,** a foe who would flee or call for help waits a turn. What was announced comes, unless it was stopped. It uses no quick power as well.
- **At 5,** a power that finds its target out of range is simply not begun. It stays rested, is asked again on the foe's next turn, and is never
  used as a quick one meanwhile. The foe goes on to 6, where it may use a quick power and closes in.
- **At 6, in this order,** in text and on the grid alike:
  1. From where it stands, the first of its quick powers, in its author's order, that is rested, payable, in range and allowed by the target. If there
     is one, it is used now.
  2. It closes in with the points left (below), unless it is beside its target already or is a creature that shoots, which never walks.
  3. If 1 found none and it now stands beside its target, it looks once more, the same way, with the points left.
  4. Its attacks get the rest.

  So one it can use at once always comes before one it must walk for, whatever their author's order; that order chooses among those of one look.
  It never walks for the sake of a power alone, and never stops short of its target to use one.
  - **One that struck early this round** skips 1, 3 and 4, and begins nothing at 5. It may only close in.
  - **If its power fells the one it goes for,** prepared or quick, it asks for a target again and strikes them only if it can from where it stands. It
    doesn't walk any more that turn, as after a blow today.
- **Closing in after a power,** prepared or quick, is paid from the points left. In a text fight, and on the grid toward anyone but the hero, it
  closes only if they cover the price (`points.CLOSE_IN`, 4). Toward the hero on the grid it goes as far as they pay for, strikes if they also
  pay for a blow, and never runs. One making up for a lost turn closes in free, as today.
- **The walk on the grid** is worked out for every foe as the hero's turn ends (`tactical_field.walks`), before the companions act. So:
  - a power it is to use **before** walking is taken off its points first, and one that is to prepare has no walk;
  - if it can use none before walking, any rested one its target would allow from beside them counts as a blow does today: a way that leaves
    enough for either is a walk and not a run. If neither fits, it runs, as today;
  - if by its own turn it isn't going to do what was counted on, its walk is worked out again, on squares nobody stands on or was promised. So one
    whose power a companion has just broken still comes on and strikes. A foe with a second turn in one pass still holds, as today.
- **`pinned` when it would flee:** at 2 it can't, and that turn is a lost one (section 5); its nerve stays broken and it tries on the next. At 4 it
  passes over fleeing, keeps its one try, and fights whoever is in reach.
- **Range:** for the hero on the grid, squares and sight, 6 squares if the row says nothing. An area must **also** hold the hero if its squares
  were laid now. A foe's `burst` is laid with its middle on their square, which must itself be in range and in sight. Everywhere else there are
  no squares: in a text fight, and for companions and guards on either. There a power by hand (range 1 or 2), or `around`, needs its target
  engaged with the foe, and any longer one reaches anybody in the fight. For foes' powers a guard counts as engaged with every foe, as today
  (`distance.engaged`); section 4's areas, which are the party's, don't count guards at all. So a caster in a text fight may begin from where it
  stands, without walking first.
- **Nothing is prepared before the hero's first turn in a fight.** Foes who are quicker act before it, but what the hero does on it was chosen before
  there was anything to see, and a power begun then would come before the player could answer it. So for them 5 is passed over, and they go on to 6.
- **Rest is counted in that foe's own turns**, lost ones too, beginning with its first turn after the power came or was broken: a rest of 2 means
  two whole turns without it. A stun or a reel breaks what was being prepared **as it lands**, so the turn it costs is the first of them. If harm
  by the turn breaks it as a turn of its own begins, that turn isn't counted. A prepared power rests 1 at least. All are rested as the foe joins
  the fight.
- **It is never an early blow or a parting one.** Those are ordinary attacks. If the hero walks away and the foe strikes early, it strikes with
  those, and what it was preparing still comes on its next turn: only that turn's ordinary blows are spent (`struck_early`). On that turn it uses
  no quick power and begins no other; it may still close in.
- **What it will strike is locked as it begins, and said.** On a square or on a person, by where the target stands:

  | | Power for one | Area |
  |---|---|---|
  | **anybody, on the grid** | locks **the one named**. They are clear of it if out of its range or its sight when it comes | locks its **squares**, which are shown. It strikes whoever stands in them **when it comes**, on whichever side ([fight-tactics.md](fight-tactics.md), 11): whoever steps out is clear, and whoever walks in is struck, named before or not |
  | **anybody in a text fight** | locks **the one named** | locks **the ones named**: the one it aims at and up to two more. Nobody joins them later, since there is no square to walk into |

- **Which two more:** those of the party engaged with the same foe as the one aimed at, the hero first and then in the party's order. If the one
  aimed at is engaged with several foes, that foe is the one using the power if it is among them, else the first of them in the fight's order. If
  with none, others engaged with none, and then any guards. For `around`, everyone of the party engaged with the foe itself, however many. "The
  party" here takes in anyone fighting beside them, such as a caravan's guards, who come after the companions in the order and, being engaged
  with every foe, are always among those who can be added.
- **On the grid nobody is locked by name for an area** since everybody has squares there. A foe begins none whose squares hold one of its own.
- **Every fight opens in text,** and one on a map gets its squares at the end of its first turn (`local_map`, `TacticalField.enter`). By then a foe may
  have begun something. As the squares are given:
  - an **area** is laid as squares, as if it began then, with the one it is aimed at where they now stand. The squares take the place of all its
    names. If it can't be laid so that it holds the one it is aimed at, it is **taken back** (below);
  - a **power for one** keeps the one it named. If they are out of its range or its sight, it is taken back;
  - whatever a foe that found no square itself was preparing is taken back.

  **Taken back** means as if it had never been begun: it is still rested, nothing is paid, and nothing is told of it. The turn it was begun in is gone,
  and the foe's next goes by the table, where 5 asks for range as always. This will be common for strong casters, because the map puts a
  foe who isn't beside the hero farther off than it could walk and still strike.

  The fight words its own lines before the map stage of a turn has run (`fight._told`, then `on_the_local_map`). So what is being prepared isn't
  worded there. It is worded from the fight as it stands **after** the map stage, and joined to the turn's lines then. The player reads and sees it as
  it is, and has a whole turn to step out.
- **When a fight leaves the map for good** (`distance.leave_the_grid`), nobody can say any longer who stands where. An area that had locked
  squares is lost at once: nothing is paid, its rest begins then, and the foe's next turn goes by the table. One line says that what it was
  gathering has come to nothing. Whatever was locked by name stays so, by the rules of a text fight.
- **When it comes,** it strikes those it locked who are still in the fight and haven't got clear. The one it was aimed at takes the whole and the
  others half, as in section 4. On the grid whoever stands in its squares is caught: the one it was aimed at takes the whole in a `line` or an
  `around`, and in a `burst` whoever is on its middle square; the others half. If none is left, it is spent on nothing, at its
  price, and its rest begins.
- The fight says four things: **what** is coming, **whom or where** it will strike, **when**, and **what would stop or soften it**. "The hag
  draws the cold in around her. Next turn it breaks over you and Mira. Hurting her badly would scatter it; falling back would spare you both."

Before it comes, the player can:

- **stop it**, with a **strong** hit with `shock`, silence, a stun or a weakness that makes it reel; by breaking its nerve; or by **hurting it
  badly**: more than 40% of its full health lost since it began, from anyone, by any number of blows, harm by the turn too. What it loses is
  **added up as it is lost**, on the foe (`preparing`), and healing takes nothing off that sum. The power is lost and its rest begins. (Adding up
  is deliberate. A single blow of that size, today's "heavy blow", is out of a hero's reach against a tough foe: about 10 against 28 health at
  level 1, and about 33 against 126 at level 9);
- **get clear**. On the grid, step out of the squares, or out of the range or sight of a power for one; companions walk out by
  themselves unless they were told to stay, and falling back clears nobody but by where they then stand. In a text fight, fall back, at its usual price: the whole
  turn, and a blow from each foe beside any of the party, at the hero first. The party falls back together, so all of the party who were named
  are spared, **even if other foes reach them again before it comes**. Guards aren't the party's to call back: they hold where they are, and are
  struck. Today falling back is refused when no foe stands beside anyone. While a power is being prepared it is allowed, and then costs only the
  turn;
- **soften it**: defend, or guard someone against one that isn't an area;
- finish the foe.

This opens one thing the edge note left out ("interrupting an ability"), in a narrow form. It happens on the player's own
turn, never as a prompt in the middle of the foes' turns, so Q-625 stands.

**Who gets them** (Q-764). Creatures whose authors wrote one, or who carry an explicit `power_user` mark naming a source of the world. The
`caster` tactic is **not** such a mark: it means "goes for whoever casts", and is also read from words in a name (witch, wraith). Never a normal
beast. A world adopted before this has no marks, and so no such foes.

**One in a group.** Where the engine makes a group up (`groups.composed_group`), only one of its members keeps its powers: its leader if they
have any, else the first who does. It is chosen last, once the group has been cut to its budget and its leader marked (`groups.led`). Until then
its cost counts the extra for powers once, on the dearest member who has any, so the choice can never put it over. It waits for groups
themselves, since today every encounter is met as its first creature alone (`GROUPS_MET` is off). A group an author wrote out keeps every power
they gave it.

**A mark without a written power gives this one**, worked out as the fighter joins the fight and kept on them. It serves people too, who have no
attacks to copy from. An author's own row always takes its place. Its damage is worked out **at the level the creature is met at and is final**:
`numbers_at` isn't put to it again.

| Part | Value |
|---|---|
| name | the world's names for the source and the kind ("Arcana: Cold") |
| kind of harm | one that the source's row lists, or else any the world uses (below), by a roll named `power:kind` |
| shape, range | `one`, 6 |
| points, rest | 4, 2 |
| `damage_max` | twice the top named above, what their rank adds included, so it is always prepared: 10 at level 1, 22 at level 5, 36 at level 10; 12 for an elder at level 1 |
| `damage_min` | half of that |
| condition | none of its own; its kind still adds one on a strong hit |

**Which kind it is.** From this step a source's row may list its `harm_kinds`, each one the world uses, or the world is refused: necromancy might
list `cold` and `spirit`. The list serves this power only; one an author wrote names its own kind. With no list the roll is among the world's
kinds, always leaving out `signal`, which can't touch most heroes, and `spirit` too if anything else is left, since it does most of them half
harm. The roll takes the campaign and the creature's own row in the world (its `definition_id`), or the person's id, and nothing of the fight. So
every hag of one kind throws the same thing, each time she is met.

**What it costs the danger budget.** Today `ecology.member_cost` reads level, rank and toughness, and nothing else; not even an affix counts. It
gains one factor: a creature with any power costs a quarter more. That is a **guess to begin from**, not a finding: section 14 measures it apart
for the mark's own power, for an author's, and for a boss's.

**Who counts as having a source**, wherever a rule asks: the hero or a companion who has a power from it; anyone else by the
`power_user` mark, which the Forge writes on people as well as creatures. Never by trade, look, name or an ordinary skill.

## 8. Step 3: companions with powers

A companion picks at levels 3, 5, 7 and 9 (`rules/party/paths.py`): +1 to hit, +2 health or +1 on checks. **An ability can't be picked
yet**, so this step builds that. One pick may then be a **power** (Q-765):

- It comes from the world's tree, fits their calling and is of a tier their level allows. Two powers at most for one companion, and never a
  working (section 10): only the hero works those. One that strikes must be carried by itself: section 4's weapon sum is made of the hero's
  skills.
- **What fits a calling** (`rules/party/callings.py` reads it from their role):

  | Calling | May pick a power that |
  |---|---|
  | guard | strikes, or weakens a foe |
  | scout | weakens a foe, or finds |
  | guide | finds, or mends |
  | merchant | opens, or finds |
  | scholar | does any of these |
  | none | mends, or weakens a foe |

  Those are five callings by trade, and none of them is a mage or a healer. So anyone with the `power_user` mark may also pick **any** power of the
  source it names.
- **Their sums.** A companion has a calling, a level, picks and gear, and no attributes or skills of their own. So:

  | | A companion's power, carried by itself |
  |---|---|
  | **to hit** | d20 + their calling's accuracy (3 for a fighter, 1 for the hardy, 0 for others) + (their level − 1) ÷ 3, rounded down + 1 for each `hit` pick − 1 with a need at its worst; then wounds, sickness, fatigue, cover, a foe beside them if ranged, a foe's unspent points and edges, as for their blows today. It is today's sum (`fighters.numbers_of`) **without the weapon's accuracy** |
  | **damage** | section 4's five steps, with the share of a common blade's roll at their own level as the base. No attribute, no skill, nothing of their weapon or of the calling's damage. Then the bonus doubled, armour, resistance and half at the side of an area |
  | **a power that doesn't harm** | rolls by the same sum to hit |
  | **weakness** | none: only the hero's powers try for one (section 4) |
  | **whom an area catches** | the text rule of section 4, in both kinds of fight, since they have no square: the target and up to two more; `around` those engaged with the companion. Never the hero or another companion |

- **What it costs of their turn:** its price in action points, out of the 8 they have, 4 if it says nothing, and that price sets the share in its
  damage. The points left go to ordinary blows. One power aimed at a foe a turn. They have no plain power (Q-817).
- **Each power has two counts, kept apart:** one use in each fight, and one use a day outside fights, which comes back at dawn. Neither uses up the
  other. They take the place of the pool, stamina and cooldown.
- **The rest of the contract holds for them as for the hero.** A tool must be carried, by them or by the party. A supply is used up. A risk falls
  on them, and a trail is theirs. Whoever is about sees it, and it is the same offence. The law keeps one record, the hero's, so that is where it
  goes, as for anything the party does together. **The record says who did it.** Today's act names only the companions who were there
  (`ActCommitted.companions`), so it gains a `doer`: a companion's id, or nothing for the hero. Witnesses, people speaking and the narrator are
  told the doer.
- **What the party has found, they may pick** (Q-816): a `study` power is found once, for all of them, and learned by each with their own points or pick.
- **A creed** is read from what is known of the companion: the one they hold. They won't use a power their creed forbids. No record of a
  companion's broken taboos exists, so none is asked for.
- **A power whose patron is a person can't be a companion's** (Q-816). No record says how a companion stands with that person, and the hero's
  standing isn't theirs.
- **They use it by themselves** by a plain rule, asked at the start of their turn, before they close in or strike. The first that applies and
  that they can pay for, and one a turn; their blows get the points left, and closing in after it is paid as section 7 says of a foe in a text
  fight: 4 points, or they stay where they are. On the grid they walk ([fight-tactics.md](fight-tactics.md), 7), and use no area that would catch
  the hero or another of the party:

  | | Power | Used by itself when | On |
  |---|---|---|---|
  | 1 | mends | somebody of the party is below half health | the one worst hurt (`tactics.most_hurt`) |
  | 2 | strikes, an area | it catches two foes or more | the foe they would go for anyway |
  | 3 | strikes one | a foe is preparing a power | that foe |
  | 4 | weakens | a foe is preparing and this would break it | that foe |
  | 5 | weakens | otherwise | the foe with the most health left who can have that condition and hasn't |

  - "The foe they would go for anyway" is today's rule (`tactics.member_target`), so orders and roles hold. In 3 to 5 as well, one who was ordered at
    a foe looks at no other, and one who keeps back looks only at a foe who came for them.
    - A power that weakens may be an area. It is asked for by rows 4 and 5 like any other, for the foe they name, and catches whom the table of
      sums above says.
  - If several foes are preparing, the one they would go for comes first, then the fight's order.
  - A power for one that strikes is kept for a foe who prepares. That is meant: it is theirs once in a fight.
  - Range is section 7's rule for a text fight seen from their side, and squares and sight on the grid. In text one by hand (range 1 or 2) or `around` needs the foe
    engaged with them, and a longer one reaches any foe who can be struck. A mending power reaches anyone of the party.
  - **Each row looks only at those the power can reach and can do something to.** If there are none, the next row is asked. A foe with no square yet is
    never among them, nor caught beside another.
  - One that finds or opens is used by order only. They never by themselves use one that the law here forbids while someone watches, or that uses up
    the party's last of a supply. **An order** names it at any time: "Mira, put them out." It sets aside these two hesitations, not what follows
    from them: the law still counts it.
- Trust and refusal work as for every order. A mending power gives the `support` role in combat.md something to do at last.

## 9. Step 4: how a world's powers are had, what they risk, who forbids them

A world has a `powers` section: one row for each source it uses. A row says **how it is had**, **what it risks** and **whether it shows**, for
every power of that source. A power may answer any of the three for itself instead (Q-781). All come from closed lists, and a row that says
nothing gets `drill`, no risk and quiet. **At step 1 a row is only a source and its name in the world.** Step 3 adds an optional list of its
kinds of harm (section 7). The other three are written at step 4, for new campaigns. One begun in between keeps the row it began with, and so
never gains finding, a risk or a law in the middle of its story (Q-776).

### How it is had (Q-766)

| Way | Rule | Examples |
|---|---|---|
| `drill` | points on rising, as today | a captain's shout, a duellist's art |
| `study` | points, **and** the power must be found: from a teacher who knows it, or from a writing of it | spells, programs, blueprints |
| `gear` | points, **and** a tool, supply or device the power names (section 3) | a deck, a medic's bag, a battle suit |
| `bond` | points, **and** good standing with a creed or a person the power names | prayers, a patron's gifts |
| `gift` | points only; can't be taught or found; always carries a risk (below) | mutants, psychics, the touched |

- **`study`** (Q-767). A path's free starting abilities and tier 1 need no finding. From tier 2, the ability shows in the tree as "not yet
  found". A writing is an ordinary item (a scroll, a chip, a manual) that loot, shops and quests can place, and it is used up; reading it takes
  an hour. A teacher is a person who has the trade: as with installing an augment (`rules/player/services.py`), it takes coin, time and somebody
  of the right kind. Unless the author writes otherwise, that is five meals' worth of coin and an hour for each tier, and a writing costs as much
  coin. These are first values. A writing names the power it holds by its id (`teaches_powers`, on the item), and so does a teacher for each one
  they teach (the same field, on the person), with a price and hours of their own if the author gives any; a writing's own price is the item's.
  (A person's `teaches` is taken: it says who they give lessons in a trade to, `rules/aspirations/lessons.py`. Neither field changes the other.)
  What was found stays found through a respec.
  - **It can always be found**, checked before play: for every `study` power there is a teacher or a writing. For tier 2 it is in the starting region
    of the world's own opening. For later tiers, and for a hero who begins at another of its openings, it is in a place that open roads reach from
    the start: none that needs a permit, or waits on the story (`permits._open_from_start`).
  - **If the last way to it is lost** (its only teacher is dead or gone for good, or its only writing is no longer where the author put it, and the
    party neither knows it nor has the writing), a writing of it is for sale from the next dawn at the market nearest to where that was. This is worked
    out from the world as it stands, and nothing is stored for it.
  - **The hero can always learn where.** "Not yet found" always says one true thing by itself: the region, and whether it is a teacher or a
    writing ("somebody in the Low Quarter teaches this"). Asked about it, people answer only from what they know. Someone who knows the teacher or
    has seen the writing names them; someone who has only heard gives the lead without the place; the rest say they don't know. Once the hero
    has met or been told of the person or place, the tree shows the name.
- **`gear`** (Q-768). What is missing is named and nothing is spent. A path that relies on a tool or device starts with it, and a
  plain replacement, and its supplies, are always for sale in the starting settlement.
- **`gift`.** The check before play refuses a gift whose risk, after the power's own answer has taken the place of the source's, is `none`. The Forge is
  told so. The check asks what is written, not what can happen: a gift that mends never rolls, so its `backlash` never comes, and that is fair. A
  player who sets the dangers of power to none (section 13) has chosen it, and their gifts are safe.
- **`bond`** (Q-769, and the answer to Q-466). The **power** names its creed, not the source, so one world's Blessings may belong to several
  faiths. Only a `divine` power may name a creed; a bond of any other source is with a person. The hero holds one creed at a time, so changing it
  makes the old faith's powers refuse; they aren't lost, and work again if the hero returns. The power rules ask belief one question, "is this
  hero in good standing with this creed, here?", and belief answers: the creed is held, nothing `unforgiven`, and no `anathema_here`. What a
  taboo is, what penance it takes and when it is forgiven stay wholly belief's. Rites already observed keep their own effects, and add nothing
  here. **No rule says a god did it.** When belief says no, the narrator is told only what code knows: "you haven't made this right yet, and the
  words don't come." With a person as the patron, standing is their trust in the hero, and the power stops if trust falls below neutral. **The
  hero's conduct counts too, for a creed's powers.** The owner has decided it in the conduct note (Q-793): the power also stops while the hero's
  own conduct stands at the second word or worse on the side their creed's tenet opposes. That note owns the rule and the line the player reads.
  The narrator, and any other model, is told only that the prayer failed, never why. This plan asks that note one more question. If conduct isn't
  built, or is switched off, only belief's answer counts.

**Since the Vesper-9 playtest (2026-12-22):**

- "Teach me" to someone who teaches one power is that lesson; with several, it is asked which. Someone who doesn't
  teach points to the person here who does, and a teacher elsewhere is said to be there.
- A lesson told is a lesson paid: the coin moves in the same change.

### What it risks (Q-770)

| Risk | Rule |
|---|---|
| `none` | as today |
| `backlash` | the power turns on its user, at a natural 1 |
| `trail` | those who own places come to know who has been at work in them |

**Backlash, exactly.** It is read from the die that aimed the power at its first target, after any edge has chosen which die counts. In an
area, the first is the one aimed at, or else the first in the order shown; the other targets' dice never cause it. A natural 1 isn't
a sure miss in this game, so it can come with a hit, and then both happen.

| The power | On a natural 1 |
|---|---|
| strikes, carried by itself | half of its own sums, before armour and without the doubling for foes, once, whatever the shape. For a foe, half of its written damage |
| strikes, carried by a weapon | half of its bonus, without the doubling. The weapon's part never turns back |
| aimed at a foe, no harm | pool and stamina are paid once more, or whatever is left of them; never supplies or a device's use. A companion can't use that power again until next dawn, in a fight or out of one. A foe's rests twice as long |
| no roll: mending, finding, opening, anything for a friend or oneself | **nothing, ever** |
| a working | its own four bands (section 10) |

It never takes the user below 1 health, never wounds, and leaves no condition. Its damage has a roll of its own (`power:backlash`), since a natural
1 has mostly missed and then no damage was rolled.

**Trail, exactly** (Q-814). Kept for each **user and owner**, across every place that owner has: the group a restricted place
belongs to (`group_of_place`), or else whoever `owner_of` names, which counts a shop's keeper and a home's first sleeper. A place with neither keeps none.

- **What leaves one:** a power that finds something there or opens it (the entry belongs to the place opened, even when it was worked from a road
  away), a working against a ward there, or a power aimed at one of the owner's people or machines there. Mending and helping one's own never do.
- **How it is counted:** each is one entry with its time, its place and the id of the act if it was an offence, at most one an hour. An entry is
  gone after **seven days**. When there are three, the owner learns who it was and the entries are cleared. So one a day is caught on the third
  day, and one every four days never.
- **What the owner learns:** who was at work there, no more. Each of the three uses that was an offence with an open case now has its doer
  named by today's rule (`crime/record.identify`, as from a witness). For the others **nothing follows by rule**: no trust lost, no door barred. It is
  a thing the owner knows and speaks from, as with word they have heard.
- The player sees the entries and when each one goes.

**Going beyond the pool** (Q-771). In a world that allows it, a power the hero can't afford may be used by paying what is missing in health,
three for each point: a new hero has about 100 health and a pool of 20 to 50, so one for one would triple the pool. The choice shows the price.
It is refused if it would leave them below 1, and it can wound as a heavy blow does. It makes up a shortfall of the pool and nothing else: a
power short of stamina, a supply or a use is refused, however much health there is. **Never for a power that heals or gives back a pool**, or
health would buy health. A world allows it on a source's row (`beyond_pool`), for the powers of that source. Not said, it is off.

### Who forbids it (Q-772, Q-773)

- **Where the law is written.** The world's `watch` rows already say who keeps the law of a place or a settlement (`crime/law.row_for`). A row
  gains `forbids`: a list of sources. So it holds wherever **that row** is the one that counts, and not wherever its watch does: one group may
  keep several towns, each by a row of its own, and only one of them may forbid sorcery. Whatever this plan keeps of such a law (the warning, the
  licence, what politics decided) goes by the **row's place** and the source, never by the group. Where there is no watch with a jail there is no
  offence, as with the curfew. An occupier, or whoever else takes the law of a town, takes over its row as it stands today (`war._occupy`,
  `authority.watch_taken`): what was forbidden stays forbidden, and a licence stays good, until their own sittings change it. The owner of a
  company's building, or of a network, forbids nothing by law. They have a ward, a trail and today's offences.
- **A new offence**, `forbidden_power`, on the model of the curfew (`rules/crime/curfew.py`): severity 2, and a fine of five meals with no part
  for value. Its act is named by the hour, the place and the source, so it counts once an hour in one place for each source, however many powers
  were used. **There is an act only if somebody noticed.** The curfew makes its act either way; copied here, a use nobody saw would hide a later
  one that was seen. A working's act bears the hour in which it ends, and one broken off makes none. Opening a lock with a power is a `break_in`
  besides (section 6), and the two are noticed separately.
- **Who can have noticed.** Three ways, and no other:
  1. An **open** power is noticed by everyone present and awake. (`seen_by_all` counts sleepers too, so it isn't used as it stands.) Every
     power whose harm is `heat`, `cold`, `shock` or `blast` is open, whatever its world says.
  2. A **quiet** one is noticed only by someone present and awake who has that source themselves, as section 7 says it is known.
  3. A ward whose job is to see (section 10). There are none before step 5.
- **What counts as evidence** is what those three saw. A trail names the user to an owner, but is no proof of
  this offence by itself. A burnt door or a wounded foe says nothing about who did it.
- **The hero is warned before they are ever charged.** The first time a use would be charged under one row's law against one source, and the hero
  hasn't been told of that law, whoever noticed warns them instead: one of the watch if any of them did, else the first who noticed; a ward does
  it by a sign of its own. There is no act and no offence, but a break-in done with it still counts. The warning covers every use of that turn.
  From then on the law is known, and the next use can be charged, in the same hour too. Someone who would have kept quiet about it warns nobody,
  and the law stays unknown.
  - The hero also knows the laws of the starting settlement, and any whose making reached them as news. So the news of such a sitting names the
    source, in the world's own word for it, which today's lines of a sitting have no room for.
  - A known law shows on the choice before it is confirmed: "Sorcery is forbidden here." One they don't know doesn't. Someone who merely mentions it
    in talk hasn't told them by this rule. The warning still comes once, and costs nothing.
- **A licence.** The author may write one beside the law, with its price (two meals if none is given), or write that there is none. It is an item
  whose `permit` names the watch's place and the source, in a form no road's `requires` can match. It is kept for good, and good for the hero and
  the party wherever that row is the one that counts: another town of the same watch wants its own.
  - It is sold at the permit office of the watch's settlement, or of the nearest one, and only while the law is in force.
  - Today only a town that sells road permits has such an office (`markets.derive`), and it is made once, as the campaign begins. So from this step
    one is also made wherever a watch's row forbids a source, or the polity that keeps the law there has a source it distrusts.
  - Q-338's promise about gates has nothing to do here.
- **Politics can bring it in or lift it** (Q-773), by two new proposals under the `order` issue, with the `law` authority:

  | Proposal | May be brought when | Sets |
  |---|---|---|
  | `forbid_power` | the polity's author wrote which **one** source it distrusts, and there is a place where it isn't forbidden now | at each place, the list in force there with that source added |
  | `allow_power` | that source is forbidden in one of those places now, by politics or from the start | at each place, the list in force there without it |

  Both answer `order` by 2, less than a crackdown does. A sitting brings only the two best proposals (`issues.matter`), and at 2 these would
  never be among them. So they stand first in the list, which settles ties, and a polity with a distrusted source prefers them by 1. That puts
  one of them among the two under every kit, and changes nothing for the other polities. **They don't take turns:** neither may be brought while
  one of the two that passed is still among the polity's kept decisions (60 days). What is decided is a policy, `forbidden_power`, over the
  places whose law the polity keeps (`issues.law_places`). Once there is one, its list takes the place of the watch row's, an empty list too. It
  is read at the place the row belongs to, so a town's policy doesn't reach a quarter with a watch and a law of its own. The one distrusted
  source is a field on the polity. The `faith` issue isn't used: it brings only an anathema or a pardon. A town ruled by a creed forbids a
  rival's powers the same way, by what its author wrote. A law politics brings in has a licence at two meals.
- **A campaign begun before step 4** never gets such a law: politics may name only a source whose row was written at step 4 or later (Q-776).

### What that makes of each kind of world

| World | Source, as named | Had by | Paid in | Risk | Shows | Forbidden by |
|---|---|---|---|---|---|---|
| fantasy | magic: Arcana | `study` | Mana | `backlash` | open | a town that fears it |
| cyberpunk | technology: Netcraft | `study` and `gear` (a deck) | Bandwidth | `trail` | quiet | the watch of some districts; elsewhere only wards and trails |
| modern | mundane: Training | `gear` | supplies, stamina | `none` | open | nobody, or a permit |
| medieval, no magic | martial, mundane | `drill`; the engineer `gear` | stamina, fire pots | `none` | open | nobody |
| faiths | divine: Blessings | `bond` | the pool, or once a day | `none` | open | a town ruled by a rival creed |
| after the fall | mutation: the Change | `gift` | the pool | `backlash` | open | a "clean" settlement |
| horror | occult: the Work | `study` | the pool, and beyond it | `backlash` | quiet | nearly every town |

A power may have two ways, and then needs both. The table is an example for authors. No code reads a world's genre.

## 10. Step 5: long workings, and wards to work against

This wasn't in the four steps first offered to the owner. It is where a ritual and a network break-in turn out to be the same rule,
so it is set out here, last, and can be left out without harming the rest.

### Workings (Q-774)

**A working is a power like any other**, an ability in the tree with section 3's whole contract, which is used outside a fight and takes hours.
It isn't something everyone of a source can do. What a working adds, or answers in its own way:

| Part | For a working |
|---|---|
| how it is had | as section 9: its tier, points, and the ways of its source |
| cost | one to eight hours, and at least one supply; pool, stamina or a device's use only if it says so. All of it must be at hand as it begins, and is paid as it ends (below) |
| target and range | by kind, below |
| how it lands | one check (check kind `working`), by `checks.check` and with all it adds: tools, companions' help, worn gear, what the body takes, the difficulty setting, practice, and a retry's disadvantage (the same working on the same thing, begun within two hours of the end of the last try). Three things differ: the attribute is the one its skill names; the skill's `hit` ranks stand in for `check` ranks; and the ten minutes a check takes aren't added to the hours. A scholar's calling helps it, and no other's. Against 8 + twice its tier, or the ward's strength |
| outcomes | the usual four bands. "At a cost" succeeds, and brings the source's risk. Failure pays all but half the supplies (section 3's table) |
| risk | `backlash`: a tenth of the user's full health for each tier, on "at a cost" or a natural 1, and **once** when it is both. `trail`: as any use |
| broken off | by a band, by the hero's own body, or because something it needs is gone (below). The hours so far are gone; supplies, pool, stamina and a device's use are kept |

**A working is one turn, as a rest is** (`rules/rest.py`): its hours pass inside that turn, and the hero does nothing else in them. So there is
never a second working under way, and nothing can be spent on something else meanwhile. That is why nothing is set aside or reserved.

**Only the hero works one.** A companion can help with the check, as with any.

**In what order**, since a turn resolves its action before the world moves (`run_planned_turn`):

1. As it begins: is it allowed, and is all of it at hand? Who is present now is who can notice.
2. The hours pass on the hero's body, awake, as in a wait of that length (`_lived`, stopping at a new stage of hunger or thirst). Any such stop, or a
   death's setback, breaks the working off. Something the hero means to be at doesn't stop it, but the choice says beforehand that it falls in those hours.
3. In the wild, one roll for a hostile band, half way through: a camp's own chance, times the hours, ÷ 8. To keep it exact, the roll is 1 to 800, and
   the band comes at or under the chance in a hundred times the hours. (`wayside.camp_due` gives a band and no chance today, so the chance is taken
   out of it as a function of its own, and a camp's roll stays as it is.) The party is awake, so it is never surprised. A band that comes breaks the
   working off. If hunger or death stops the hours before the half, there is no roll: whichever comes first ends it.
4. At the end, what it needs is **looked at again**. The party may have eaten or drunk it, and nothing else takes from the pack in those hours. If it
   isn't there, the working is broken off and says what was missing.
5. It is paid, the check is rolled, and it does what it does.
6. A collapse from fatigue, if there is one, comes now, as at the end of any turn, and undoes nothing. Only then does the world's own tick run, for
   all those hours.

Five kinds, each carried out by a rule that exists:

| Kind | On success | Bounds | Owner |
|---|---|---|---|
| `ward` | tonight's camp in the wild: the chance that a band comes is **halved**, and its weather counts as if a tent were pitched. Refused under a roof, where no band comes | never under 1 in 100 where it was above nothing; kept on the place until the next dawn, one a night; only for a camp the hero makes there, not a night on a journey; it says nothing of anyone who is hunting the hero for a reason | `wayside.camp_due`, `rest` |
| `seek` | the settlement or site where a named person or thing is as the hours end | someone or something the hero has met or heard of by name; the hero's region up to tier 2, the world above that | world state |
| `open` | a ward here gives way (below) | wards of the sources it names | below |
| `mend` | one broken ride made whole, or one companion's health restored in full | the ride is here and isn't stolen; a wounded companion is restored in full too, not by half, but the wound stays, and so does illness | rides, healing |
| `cleanse` | what Q-504 allows an ability to clear, for someone who isn't in a fight | the disease plan's own. Until that is built, a tree that names it is refused | the disease plan |

**`seek` has one answer when it has none:** "It finds nothing within its reach." It is the same whether they are too far, in
hiding by a secret the hero hasn't learned, dead, or were never real, so its silence gives nothing away. For the same reason
nothing is given back: pool, stamina and supplies are all spent, as for a working that succeeds. How code tells:

- **A person** is where `routines.whereabouts` has them at that minute. For one of the made people at home that is an empty place, as it is for
  the dead, so the two are told apart by what they are doing, and the settlement is read from their household. Someone whose whereabouts say they
  are hiding gets the no-answer, or it would find every wanted person; so does someone in a place that is `hidden` and that the hero hasn't
  found.
- **A thing** is an item of the world with a place or a holder; it is where that is. Anything else, a thing only told of in a quest's text among
  them, gets the no-answer.

### Wards (Q-775)

**A ward** is something a place has. An author, or the Forge, writes:

- its **source**: which power it is made of, one of the world's sources;
- its **strength**: a difficulty on today's scale, 10 (easy) to 22 (heroic), which one act opens by tier as it does a lock (section 6);
- **one job** (Q-815). It **bars** a way in, it **sees** (below), or it **holds** a record. A place that needs two
  has two wards, each opened by itself, by its own working or act;
- **another way to the same end**, if it bars or holds (below).

A sealed crypt, a bank's alarm, a company's network and holy ground are all wards. A plain lock isn't: it has no source,
and stays with the lock rules. A door may have both.

- **What one that sees does.** It sees every offence and every use of a power in its place, the hero's or a companion's, and tells the owner at once.
  Where a watch's law holds, an offence is reported on the spot (`record.reported`); it weighs nothing up, as a person would. Anything else the
  owner simply knows, and nothing follows by rule. The owner is a person or a group; the check before play refuses one that sees where there is neither.
- **Opened by** a working of the `open` kind, or in one act by an ability that opens (section 6), if its tier is enough. Either must name the
  ward's source. So a hacker doesn't open a crypt, unless an author wrote one who can.
- **When it gives way:** what is barred is open and what sees is blind, until the owner's day next turns, or for eight hours if no person owns it
  (a group's place counts so). That is the picked lock's own clock (`locks._until`), counted from the minute the working ends. What is held
  becomes known, once and for good.
- **What may be held** is a **record or a fact of the place**, written by the author with its id: a ledger, a name on a deed, where a tunnel
  leads. Never a person's secret, thoughts or feelings. The check before play refuses a ward that names one.
- **Its own opening.** A ward that sees doesn't see the act or the working that opens it. One that fails is seen by any ward, whatever its job, once,
  and its owner is told of that one. This makes no ward of another job a seeing one, and a ward that sees goes on seeing.
- **There is always another way.** Where a main story's step needs what is behind a ward that bars, or what a ward **holds**, something else gives it
  too: a key, a person who knows, a copy, another road. It is authored with the ward, and a check before play refuses a world where it is
  missing.
- **Working against a ward is breaking in**, whether or not it gives, as with a lock. There is no separate crime of hacking. It is worked from where
  a lock could be picked (`locks.lock_of`): inside for what is held or sees, and for a barred way from a road away too. Those present notice it as
  section 6 says, by a quiet power as at a `success` and by an open one as an act in the open; a failure is noticed as a `failure`. One that is broken
  off was no act.

A network with rooms of its own, walked through like a site, isn't planned (section 17).

**As built (step 5).** A tree writes `working: {"kind", "hours"}` on an ability, with a supply it takes and a skill it `rolls_with`; an `open` one names the
sources it opens. A place's row writes `wards`, each `{"id", "source", "strength", "job"}` with what its job asks for: `owner`, `from` (the place whose
road it bars; none is every road), `holds: {"fact", "text"}`, and `also` (a `key`, a `person` who knows, a `copy`).

- Every opened ward and warded camp is in the campaign's `powers` section. What a ward holds is taken out of the world as the model and the client see it,
  with who teaches what, until play brings it out.
- *Refused* before play: a ward written wrong, one that holds a person's secret, and a main story whose step needs what is behind one with no other way.
  An opening that isn't the main story's is left out where a ward stops it. *Noted* only: a ward of a source the tree lacks, and one with no other way
  that no story needs. A key or a copy the world places nowhere counts as one that can be had.
- A seeking for a thing there are several of names the first in the hero's region that can be told, else the first beyond it.
- A seeking is asked for by typing whom to seek; it has no card, since a card would name everybody the hero has heard of.
- An opening's band is always `success` to those who notice, and no power opens a cell's lock.
- **Not built:** the game master placing a teacher, a writing or a warded place (section 11): its designs have no field for one. `cleanse` waits for the
  disease plan. The three bundles have no working and no ward: their places and trees are for the owner to add to, or the Forge's.

## 11. What the narrator, the dialogue and the game master are told

- **The narrator** gets the power's name in its world, its kind of harm by the world's name, each one struck or missed, each condition
  begun or ended, a power being prepared and one broken off, the risk that came true, and whether anyone saw. It may not say that
  someone it wasn't told of was struck, that a god answered, or that something was found that wasn't.
- **What isn't a condition is told too.** `jolted` and `corroded` have no row in `status_effects`, so they are given by themselves as they begin and
  end, and the fight's display shows them beside the conditions: "jolted: no reaction until its turn", "armour −2 until the fight ends".
- **Claims are checked** as now, by subject (Q-14). A line that burns, freezes or blinds someone with no such condition is a false claim.
- **People speaking** know a power was used if they saw it or heard word of it, by the rules of word and witnesses. What they
  think of it comes from their creed and leanings. What a speaker privately holds, a patron's bond included, stays out of prompts.
- **The game master** may place a teacher, a writing or a warded place through the designs it can already propose, inside the same
  budgets. It can't give the hero a power, waive a risk or set a law.

## 12. State, owners and changes

Every name here is a proposal to be settled when its step is built. Each step that changes what a campaign stores is one new
document version with its upgrade in `session/upgrades/`.

| Step | Stored | New change | Owning rule |
|---|---|---|---|
| 1 | in the campaign's own copy of the tree and of its creatures: the `powers` rows; `power`, `harm`, `shape`, `range`, `carried_by` and `rolls_with` on an ability; an attribute on a power skill; how a creature stands to each kind. In a fight: `corroded` on a fighter. **All optional: a campaign without them is left as it is and plays by today's rules** | none: a blow is still a blow in the combat section | `rules/powers/contract.py` (steps 1, 2, 5 and 6 of a use), `rules/powers/harm.py` (the table); `rules/combat/blows.py`, `points.py` |
| 2 | `opens` on an ability: `locks`, and from step 5 the sources of wards; conditions in `status_effects`, `recovering` on a fighter; what a finding power read of a place, or of the person spoken with (section 6) | none for conditions; `PlaceRead`, `PersonRead` | `rules/combat/conditions.py`, `runtime_turns.py`; `rules/powers/finding.py` |
| 3 | `harm_kinds` on a source's row; `powers` on a creature's row and on a fighter; `power_user` on a creature or person; on a fighter `preparing` (which power, whom or which squares, how much health it has lost since it began), and on each of its powers how many turns it still rests; a companion's `powers` on their row in the party, with `power_uses`, the dawn each day's use comes back; this fight's uses on their row in the fight (`powers_used`); a `doer` on an act | `MemberPowerUsed` | `rules/combat/foe_powers.py`, `foe_casting.py`, `companion_powers.py`; `rules/party/member_powers.py`, `powers.py` |
| 4 | on an ability: `needs` (a tool, a creed, a patron), `takes` (a supply and how many, or a device), `uses` (how many, in a fight or a day), and `had_by`, `risk` and `shows` where it answers for itself; on a source's row: `had_by`, `risk`, `shows`, `beyond_pool`; `teaches_powers` on an item and on a person; the hero's uses, in `ability_state` by the ability's id: how many are gone, and the fight they belong to or the dawn they return; "Dangers of power" among the campaign's settings; powers found, by the party; trail entries by user and owner; a device's uses on its item; `forbids` and its licence on a watch row, the permit offices that sell one, the distrusted source on a polity, the policy when politics sets it; which laws the hero has been told of, each by its row's place and its source | `PowerFound`, `TrailChanged`, `DeviceUsed`, `PowerLawTold`; the hero's uses go by today's `AbilityUsed`, which gains two optional fields for them; the policy goes by `PolicyDecided` | `rules/ability_use.py` (the uses); `rules/powers/learning.py`, `rules/powers/risk.py`; the gear rules; `rules/politics`; `rules/crime` |
| 5 | `working` on an ability: its kind and its hours; a place's wards, as section 10 has them; which wards are open until when, and which have been told of a failed working; a camp's ward on its place until dawn | `WardOpened`, `WorkingDone` | `rules/powers/workings.py` |

- **A tree learns each field in its step.** `normalized_tree` builds an ability from a fixed set of keys and drops the rest without a word. So each step
  teaches it the ability's fields in that step's row, and the check before play reads the tree **as it was written**: one that names a field of a later
  step is refused, by name. An unknown key that isn't in this table is dropped as today. An effect's own fields are kept already.
- **The contract takes an actor**, and nothing in it assumes the hero: who uses it, what they pay from, who noticed, whose trail. Step 1
  uses it for the hero only, and step 3 for the other two (Q-782). The world's own people could use it later (Q-779).
- One new mechanic for step 2's finding, one for step 4's learning and one for step 5's workings, each in `PipelineMechanic`,
  `MECHANIC_OWNERS` and `CHANGE_WRITES`. Fights stay with combat's.
- One new check kind, `working`, for section 10. Everything else uses the kinds there are.
- **Rolls are named by purpose, and each has one identity**, so that loading and playing on gives the same dice, and two powers or two targets in one
  turn never share any:

  | Roll | Named by |
  |---|---|
  | `power:hit`, `power:damage` | the campaign; the fight, round and turn (`combat_seed`); who uses it; the power's id, or a foe's power's name; the target; which use of it this turn, when it isn't the first |
  | `power:backlash`, its damage only | the same, with the user as the target |
  | `power:working` | the campaign, the turn, the working's id, and what it is worked on. It takes the place of the name `checks.check` would give |
  | `power:band` | the campaign, the turn and the place (section 10) |
  | `power:kind` | the campaign, and the creature's `definition_id` or the person's id (section 7) |

  A blow a weapon carries is today's blow and keeps today's names, so old fights come out the same. Those have no campaign in them: a fight's id is
  the creature and the turn number, and two campaigns can share it. For powers the campaign's own seed is added. Whether a condition lands or a
  power turns back is never a roll of its own.
- A new package `rules/powers` needs a node in `scripts/rpg_system_map_data.py`. Every step updates its rows in
  [rules-coverage.md](../rules-coverage.md): that is where "Story only" and "partly" become "yes".

## 13. Settings

One, among the campaign's settings (Q-778), from step 4: **Dangers of power**: *as the world says* (default) or *none*. The second turns off
`backlash`, `trail` and going beyond the pool, and says so. A working's "at a cost" then costs no more than a success. It doesn't turn off the
law, which has its own rules, or the finding of powers, which is part of the world.

## 14. Balance bands

First values, all to be measured by the simulation before they are kept. "Points" are **percentage points of fights won**.

**How it is measured.** `scripts/rpg_fight_players.py` already plays matched fights by habit; a habit that lives by powers is added. A band of 5
points needs at least **2,000 fights for each side of each comparison** (the difference would then be known to about 3 points either way if the
fights had nothing in common), and one of 10 needs 500. The two sides are matched seed by seed, so the report works out the real margin from the
pairs as they were played, and a band is passed only if the whole of that margin lies inside it; if it straddles the edge, more fights are
played. Today's default of 40 seeds a fight is for looking, not for passing a gate.

**First look (2026-12-21, `scripts/rpg_power_fights.py`, 200 seeds a side).** Without a plain power the Market Road's mage won 4, 9, 15 and 29 points
fewer than its warrior against one foe at levels 1, 3, 6 and 9, and 6 to 54 fewer against three, so the plain power was built (Q-817). With it
the differences are -3.5, -4, -2 and -7 against one and -7, -3, -5.5 and -3 against three, each give or take 2 to 4: near the band, and not yet
passed at every level. The full 2,000 fights are owed.

**Foes to measure against.** One average caster would hide the worst case, so each of these is measured by itself, at levels 1, 3, 6 and 9:

| Foe | Why |
|---|---|
| strikes with its attacks and prepares a power between | the common one, and the one a good answer matters most against |
| has a power and only the plain blow | whether breaking the power leaves it harmless |
| an area from afar, with allies in front | whether getting clear is possible when somebody stands beside the party |
| the mark's own power (section 7) | it is given to creatures no author looked at |
| an author's power, on a boss and on an elite | they may reach three times the band's top |

Each run reports how often a prepared power was begun, broken, got clear of and landed; how many it hit; its damage and that of the attacks beside it;
and what a player who did nothing about it lost.

**Fights won**

- **One foe.** A path that lives by powers wins its even fights within 5 points of a path that lives by weapons, at levels 1, 3, 6 and 9,
  with common gear.
- **Groups.** A `burst` that catches three does twice one target's harm, by the turn as well. A powers path may beat a weapons path
  against groups by no more than 10 points.
- **Resistance.** Against a foe that resists their only kind, a powers path wins at most 20 points fewer. No path may
  have all its striking powers in one kind.
- **Foes.** Adding powers moves no region's early win rate by more than 5 points: the danger budget has to pay for them (section 7's factor,
  which is a guess until then).

**What it cost.** A fight won with nothing left isn't the same as one won easily, so each run also reports pool, stamina, supplies and health
spent, and rounds.

- A powers path runs dry within two group fights without a rest, and has something left after one even fight.
- A path with no pool, paid in supplies, spends no more coin a day than a bow's user does on arrows and bombs.
- Health lost in a won even fight is within 10% of full health of what a weapons path loses.

**Things that must not happen**

- No build keeps a foe from acting for more than half its turns, or keeps two of `slowed`, `dimmed` and `off_guard` on a boss for more than
  half its turns.
- Ignoring a prepared power costs the hero, by the end of the fight and **on average**, what two to three of that foe's ordinary turns would.
  Less than two and the foe did better to strike, since preparing took a turn. Answering it is possible for every path by level 3, on the
  grid and in text.
- Going beyond the pool, with every healing and pool-giving power in a tree, never ends with more health and pool than it began.

## 15. Authoring, the World Forge and the bundled worlds

- **The Forge** writes the `powers` section with the growth tree: which sources the world has, their ways, risks and names, the two
  to six kinds of harm it uses, and `power_user` on the people and creatures who have one. The world's own text decides; there is no genre
  switch. The writer's list of effects is the shorter one of section 6, so it can't promise what isn't kept.
- **Checks before a world is accepted:** every named kind, condition, way and source is in its list; a power with harm written on it has a
  carrier, and one carried by itself has a kind; no foe's power costs more points than the foe has; every power carried by itself or aimed at the
  unwilling has a skill with an attribute; no creature stands two ways to one kind; no path has only one kind; every tool, supply and device is a
  kind or an id that exists; every `study` power can be found where section 9 says, and the hero can be told where; only a `divine` power names a
  creed; every `gear` path starts with its thing; every `bond` power names a creed or person that exists; every `gift` ends with a risk; every
  kind a source lists is one the world uses; no area is carried by a weapon, or is meant to mend or help; no creature has two powers of one name;
  every source a watch forbids or a polity distrusts is one the world uses; every ward has a source and one job, and one that sees has an owner;
  another way to the same end if the main story needs it, and holds no secret; a world whose foes include machines or the undead gives each path
  something that touches them.
- **As built (step 4).** `genesis/worlds/power_checks.py` holds a tree against its world. It *refuses* one that names a tool, supply,
  device, creed or patron the world hasn't got: the Forge's draft goes back with the reasons, and such a tree can't be adopted. It only
  *notes* what play itself puts right or what bars nothing: a `study` power nobody teaches or sells a writing of (play sells a plain one at the
  nearest stall), a watch or a polity that names a source the tree lacks, a teacher of a power it lacks, a path none of whose kinds
  touches a machine or an undead the world has. A campaign keeps the powers to be found in its world model (`powers.to_find`), beside
  the offices that sell a licence (`licence_offices`).
- **The three bundles** (Q-777) are rewritten by hand, ability by ability, for the owner to read: the Market Road (magic; `study` and
  `backlash` from step 4), Aurelia (Aether, `study` or `gift`) and Vesper-9 (Netcraft, `study` with a deck, `trail`; today Short Circuit is
  its only attack paid in Bandwidth). The 25 drafted creatures get kinds of harm when they go in.
- **None of the three is modern, or medieval without magic.** The rules for those are tested on two small test worlds, not shipped ones.

## 16. Gates

Each step runs roadmap §6's set for a rules change: the RPG unit suites, the mechanic owners test, the PostgreSQL suites on a scratch
database, the full playthrough suite, the published-world golden with its diff explained, and section 14's measures. On top of
that:

| Step | Also |
|---|---|
| 1 | the contract: each refusal for its own reason with nothing spent, two costs paid together or not at all, every row of the table of what comes back that step 1 can reach; both damage sums, term by term, with section 4's worked numbers as tests, the armour that is more than the weapon part among them; the common blade in a world that has no blades, made neutral; every kind against every creature kind; a foe that resists iron isn't spared a power carried by itself; a stamina power carried by itself needs no bow and uses no arrow; a power with no harm written still strikes; a critical through a weapon is strong, and a natural 20 without one isn't; a weakness's 4, and its reel, once a turn, also where the weapon and the kind both fit; every mix of a kind that can't touch, a resistance and a condition's immunity on one target; an old tree's fights come out the same, roll for roll; who an area catches, on the grid and in text, is who the choice named; a fire centred on what fire can't touch; an area with no carrier: a roll for each, and no health lost; one carried by a weapon refused; a power whose weapon can't strike, refused with nothing spent; the same dice after a load, and different ones for two powers, two targets and two campaigns; a guard and an area; a power's range kept by the tree; ranges of 1, 2, 3 and none written, each with bare hands, a staff and a polearm; a range on a power a weapon carries refused; cover in a `burst`, in its middle and at its side; an `around` with a foe beside the user; each field of a later step refused by name; a campaign and a fight saved by the old version load, play and end the same; a test world with no pool; even fights with and without Q-817's plain power |
| 2 | every condition begins, counts and ends at the right end of the turn, one landed or renewed in the holder's own turn and on its last; each group landing again during, just after and later; an area that only silences, on three foes of which one is immune and one missed; no mix costs a foe two turns running (a generated test over all pairs, with foes of 6, 8 and 14 points, of one attack, several and none named); `slowed` always leaves the price of a blow, for hero, companion and foe; `jolted` and `corroded` told as they begin and end; the last foe and a boss's phase by burning; a denial ended early still leaves its recovery; an adopted tree's finding abilities cost and do what they did; each finding power with nothing to find; no secret in any prompt; narration gate, since the claims change |
| 3 | each row of the table of a foe's turn, alone and with every later row also true; a slowed foe with too few points for what is due; a target out of range, then in it; a target the kind can't touch, and one immune to all of it; a guard as the target, beside others, and after the party falls back; a power paid for and too few points left to close in, in text and on the grid; a `pinned` foe whose tactics name somebody out of reach; a `burst` at a hero out of range or behind a wall; a touch power after a walk; two quick powers, the first by its author out of range and the second in it; one that can pay for the way or the power but not both; one that struck early and was preparing nothing; a power that fells its target before the walk; a power broken by a companion after the walks were worked out; a foe with no square yet; the hero in the middle, at the side and out of a `burst`; burning that brings it past 40%; a foe healed between two blows, broken by their sum all the same; the hero walking into a locked square; a foe quicker than the hero, which prepares nothing before their first turn; a fight that gains its squares with a power under way: an area on the hero alone, on the hero with a companion, and on a companion with the hero, a power for one, a caster of 12 points on open ground, whose power is taken back, one whose foe finds no square, and each told and shown as it then stands, with nothing told of one taken back; a fight that leaves the map with squares locked and with names; a prepared power stopped or escaped in each of the ways, on the grid and in text, and landing when it isn't; the party falls back and is reached again; nobody named is left; a weak `shock` that doesn't stop it; a foe that is `pinned`, breaks, would flee or call for help, or strikes early, while its power is due; a creature with powers and no attacks keeps its plain blow, and one with claws and a power from afar closes in; a power too weak or too strong refused by the world check; the mark's own power the same in every fight, of a kind its source lists, and with no list never one the hero can't feel; one called in later; a power that begins only when rested and in range; a `caster` without the mark that has no power; the hero is never stunned by a foe; the same power used by hero, companion and foe differs only as section 7's table says; a companion's sums term by term, and their two counts; an act that names its doer; two casters in an author's group and one in the engine's; companions by themselves, each row of section 8's table alone and with every later one also true, and by order; intent gate for "Mira, use…"; latency |
| 4 | each way refused for its own reason; a writing or a teacher of a power that isn't in the tree refused, and an author's own price kept; a gift left without a risk by its own answer refused; health never paid for stamina; two faiths in one source; a taboo broken and forgiven; backlash for each row of its table and each kind of user, and never for a power without a roll; trails of two owners kept apart, one owner's places counted together, entries of seven days gone; a law known, unknown, licensed and unseen; a stranger warned by a person and by the watch, then charged in the same hour; two towns of one watch, only one of which forbids it: no offence in the other, and with both forbidding, a warning and a licence for each; a fight's uses and a day's, gone and come back, over a load and a respec; a source without `beyond_pool`; someone who keeps quiet and so warns nobody; a use nobody saw, then one that was seen, in one hour; two forbidden sources in one hour; no offence where there is no watch; a law brought in and lifted by politics, over one written in the world, under every kit, and not again within 60 days; polities that distrust nothing decide as they did before; a town occupied with such a law; a licence for sale in a town with no road permits, gone when the law is, and no good under another watch; a teacher who dies, and a writing that is lost; a prayer stopped by conduct, and no reason in any prompt; a quiet power before someone with the mark and someone without; someone who doesn't know where a power is taught says so; a campaign begun at step 1 gains no finding, risk or law; no loop of health and pool; a respec that keeps what was found |
| 5 | each working in each band, and broken off; a natural 1 that is also "at a cost" turning back once; something it needs eaten or drunk in its hours; hunger, a death and a band in the middle of one, in the wild and under a roof; an appointment inside its hours; a camp's ward used on another night; a ward with an owner, a group and nobody, still open when the working ends; a ward that sees, opened and not opened; the chance of a band for one hour and for eight, a camp's own roll unchanged; an offence seen by a ward with a watch's law and without; a stranger warned by a ward, then charged; `seek` for someone asleep at home and someone hiding, and the same words for each reason it fails; a ward of each job, opened by the right source and refused to the wrong one; a world where a ward that bars or one that holds blocks the main story is refused; intent gate |

A last test, played by a person, is in section 19.

## 17. Out of scope

- Spell slots, prepared lists, classes, saving throws and the rest of "Not our rules".
- Gods or spirits acting by any rule. Miracles.
- Barriers and hazards on the grid, and pushing: built later, as [fight-tactics.md](fight-tactics.md), 12 has them (`leaves` and `pushes` on an
  ability and on a creature's power).
- Summoned creatures and drones: built later too, as the same section has them (its step 9). Disarming (section 5).
- A network or spirit world with rooms of its own.
- Powers that control a person's will, erase a memory or read a secret. What a power may do to a person outside a fight is what a check could.
- Bringing back the dead.
- Things that wear out or break. A device has uses (section 3), and no more.
- Making powers of one's own, and mixing two into one.
- The world's other people using powers in their own lives (Q-779).

## 18. Questions for the owner, all decided

**All decided on 2026-12-21, each as recommended.** "**Settle first**" marks what the rest leans on: if one of these is answered differently, the
plan changes shape. The column **Review** is what the forwarded reviews said. It is advice, not a decision.

| Q | Question | Recommendation | Review | Needed before |
|---|---|---|---|---|
| Q-751 | **One set of rules for every kind of world**, each picking from closed lists and giving its own names, rather than a magic system, a hacking system and so on? | Yes. Separate systems would each need their own fights, foes, balance and tests. | yes | step 1, **settle first** |
| Q-752 | **What counts as a power**: an ability its author marks as one, by naming its source, whatever it is paid in? (Before: anything paid from the pool.) | Yes. The pool alone would have left out the medic, the siege engineer, the captain and the duellist. | revised as it asked | step 1, **settle first** |
| Q-753 | **A power carried by itself has its own blow**: its own skill, and the damage of a common blade of the user's level, plus the bonus written on it? | Yes: fights with ordinary gear stay balanced, and a mage's power no longer depends on their sword. Their other blows of the turn still do (Q-817). | yes, made exact | step 1, **settle first** |
| Q-754 | **Nine kinds of harm** (heat, cold, shock, blast, corrosion, toxin, mind, signal, spirit), a world using two to six? | Yes. If that is too many, `corrosion` is the first to go, then `toxin`. | yes, kept apart from shape | step 1, **settle first** |
| Q-755 | **Each kind behaves differently**, rather than being only something to resist? | Yes: otherwise they are only labels again. | yes | step 1 |
| Q-756 | **Areas**: full harm to the one aimed at, half to the others, each worked out alone, and companions never caught until they have squares? | Yes. | yes, made exact | step 1 |
| Q-757 | **Nine conditions**, landing with the power and with no roll to resist; harm counted at the start of a turn and the rest at its end; a recovery turn only for `pinned` and `silenced`? | Yes: fewer dice, and the attack roll already asked whether it landed. | revised as it asked | step 2, **settle first** |
| Q-758 | **Bosses** keep a condition one turn only, and shake all off on a new phase? | Yes. | yes | step 2 |
| Q-759 | **A healing power may be used on a companion**? | Yes. It could be built by itself, ahead of the rest. | yes | step 2 |
| Q-760 | **Finding powers find real things**, only what could be learned another way, never a secret, and never win trust by themselves? | Yes. | revised as it asked | step 2 |
| Q-761 | **Effects no rule keeps leave the authoring list** for new worlds? | Yes: "Story only" was a stopgap. | yes | step 2 |
| Q-762 | **Foes' powers are a list beside their attacks, with turns of rest**, and no pool? | Yes. | yes | step 3 |
| Q-763 | **Strong powers of foes are announced a turn ahead and can be broken**, with a way out in text fights too? It opens a little of what the edge note left out. | Yes: it is what makes a fight with a caster its own kind of fight. | yes, made exact | step 3, **settle first** |
| Q-764 | **Which foes get them**: those written with one, or marked `power_user`, which gives a plain one if none is written; never by their tactic or name? | Yes. | revised as it asked | step 3 |
| Q-765 | **Companions' powers**: two at most, by their picks, each once a fight and once a day outside one, of the sort their calling allows, under the same needs, risks and laws as the hero's? | Yes. | yes, made exact | step 3 |
| Q-766 | **Five ways of having power** (drill, study, gear, bond, gift)? | Yes: this is what makes a mage, a hacker, a medic and a priest play differently between fights. | yes, made exact | step 4, **settle first** |
| Q-767 | **`study` powers must be found from tier 2 up**, from a teacher or a writing, besides costing points? | Yes, with the promises that the next one can always be found and the hero always told where to look. It is the change most likely to annoy, so it is tried on Vesper-9 first. | yes | step 4 |
| Q-768 | **Tools, supplies and devices with uses**, named exactly by the power, shown before it is confirmed, and refused if missing? Devices with uses are new to the game. | Yes. If devices are one thing too many, a tool and a supply cover the medic and the engineer. | yes, made exact | step 4 |
| Q-769 | **A power of faith names its creed and needs it kept**, and no god is ever said to act? (Answers Q-466.) | Yes. | yes, creed for each power | step 4 |
| Q-770 | **Risks**: backlash on a natural 1 of a power that rolls, and a trail, kept for each user and owner, that names the user at the third use? | Yes; none unless the world says so. How the trail is counted is Q-814. | revised as it asked | step 4 |
| Q-771 | **Paying in health beyond the pool**, three for each point missing, where a world allows it, and never for healing? | Yes, off by default, and only if no loop of health and pool is found by test. | on that condition | step 4 |
| Q-772 | **A law against a source of power**, noticed only in the three ways of section 9; a stranger warned the first time? | Yes. | yes, made exact | step 4 |
| Q-773 | **Rulers may bring that law in or lift it**, through the politics already built? | Yes. | yes | step 4 |
| Q-774 | **Long workings**: powers of the tree that take hours, a supply and one check, of five kinds? | Yes, as its own step, last. | yes, later | step 5 |
| Q-775 | **Wards**: one rule for seals, alarms, networks and holy ground, each with a source, a strength and one job, opened only by what names that source? | Yes. It is the plan's answer to hacking, and the cheapest that is still a rule. | revised as it asked | step 5, **settle first** |
| Q-776 | **Running campaigns keep their own tree**, and so today's powers, with no kinds of harm, risks, laws, finding or opening, while healing a companion works for them at once? | Yes: nothing moves under a player mid-story. Moving a running campaign onto its world's rewritten tree could be offered later, like a respec. | yes, the exception written down | step 1 |
| Q-777 | **The three worlds' abilities rewritten by hand**, for you to read before they ship? | Yes, one world a step: the Market Road at 1 (its finding and risk at 4), Aurelia at 2, Vesper-9 at 4. | yes | step 1 |
| Q-778 | **One campaign setting, "Dangers of power"**: as the world says, or none? | Yes. | yes, renamed | step 4 |
| Q-779 | **Do the world's own people use powers in their lives**: a healer who mends, a thief who opens a ward? | Not now. The undertakings and NPC lives were just built; this is a plan of its own after step 5. Section 12's contract leaves room for it. | defer | not needed |
| Q-780 | **May a power cost more than one thing**: the pool and a supply, say? | Yes. A tree can already ask for stamina and the pool together. | its question, yes | step 1 |
| Q-781 | **May powers of one source differ** in what they need, how they are had, what they risk and whether they show? | Yes, each written on the power. The source's answer is only the default. | its question, yes | step 1 |
| Q-782 | **Are heroes, companions and foes under the same rules**, but for the differences in section 7's table? | Yes. | its question, yes | step 1, **settle first** |
| Q-783 | **What makes a power truer and stronger as the hero grows**: the attribute its skill names, and its skill's ranks, which would then be allowed `hit` and `damage`? | Yes. Today strength or dexterity and the weapon skill do it, so a mage trains with daggers to cast better. The other choice is to leave out the ranks and the attribute, which keeps skills as they are and makes powers weaker than weapons at high levels. | yes, made exact | step 1, **settle first** |
| Q-809 | **The damage sums, step by step**, as in section 4: weapon and power as two parts when a weapon carries it, one sum when it carries itself, and the bonus for every target of an area? | Yes. | its question | step 1, **settle first** |
| Q-810 | **What comes back when a power comes to nothing**: pool and stamina if there was nothing to find, all but the hours if a working is broken off, half the supplies if it fails? | Yes, as section 3's table. | its question | step 1 |
| Q-811 | **Does a power that does no harm roll to hit** an unwilling target, and take the turn's one power like a harmful one? | Yes. Otherwise weakening a foe would be certain, and free beside a strike. | its question | step 1 |
| Q-812 | **Foes' powers carry their source, its backlash and a strength**, but no trail and no offence? | Yes. A natural 1 that burns the sorcerer is fair, and worth seeing. | its question | step 3 |
| Q-813 | **How strong conditions are**: harm by the turn of 1 to 4 by tier, doubled on foes, halved by resistance; a slowed fighter always left the price of one blow; a turn's recovery for `pinned` and `silenced`; and `corroded`, the one thing that adds up? | Yes. The second draft's 3 to 6 would have made a fire's burning outdo the blow itself. | its question | step 2; `corroded` at 1 |
| Q-814 | **The trail counts the last seven days**, over all of an owner's places, and names the user at three? | Yes. Fading by one a day, as first written, would have let somebody break in daily for ever. | its question | step 4 |
| Q-815 | **One job for each ward**, and a ward that holds something is never the main story's only source of it? | Yes. | its question | step 5 |
| Q-816 | **Companions: no powers from a person as patron, and what the party finds is found for all**? | Yes, both. The first could be opened once companions' standing with others is kept. | its question | step 3; finding at 4 |
| Q-817 | **A plain power for paths that live by powers**: no pool, no bonus and no risk, used like a weapon's blow, so that a mage's whole turn is magic? | Yes, but only if the even fights of section 14 show such a path more than 5 points behind without it. You may want it for the feel of it alone. | raised by the agent's review | step 1 |

## 19. Build order, and the test of success

| Step | What | Rests on |
|---|---|---|
| 1 | the contract (section 3) first, by itself, with nothing yet using its new parts; then the sums, kinds of harm and areas; the Market Road's abilities rewritten | nothing |
| 2 | conditions; mending others; finding and opening; the shorter authoring list; Aurelia rewritten | 1 |
| 3 | foes' powers, prepared in the open; companions' powers | 1 and 2 |
| 4 | ways, tools, supplies and devices, risks and laws; the Forge's `powers` section; the Market Road's ways and risk; Vesper-9 rewritten | 1; creeds, politics and crime, all built |
| 5 | long workings; then wards | 4 |

The game is whole after each step, and the plan can stop after any of them. Steps 1 to 3 make fights different. Steps 4 and 5
make worlds different. The disease plan can be built before, after or between; the two meet only at `clear_status`.

**It has worked when** somebody plays the same three fights (a pack of beasts, a group with guns or bows, and a machine or a
walking corpse) as a mage in the Market Road and as a netrunner in Vesper-9, and can say afterwards, without being asked about
rules, what they did differently each time and why. And when they can tell which world they were in from how they came by their
powers and what those powers cost them, with the names hidden.
