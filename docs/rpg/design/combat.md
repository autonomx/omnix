# Combat (RQ-2.6): one rule, from the campaign to the changes

## What the player experiences

The hero attacks a creature the world knows ("I attack the Echo Wolf") or someone present ("I attack Bran"), and a
fight begins: everyone rolls for
initiative, and whoever is quicker than the hero strikes first. Each turn the hero strikes or tries to break away,
then everyone else whose turn comes before the hero's next acts: creatures strike the party, companions strike the
creatures. A won fight earns the creatures' experience and whatever they drop; a lost one is the setback of
[stakes.md](stakes.md); a fight fled from yields nothing.

## Rules

- **Who can be fought.** A creature of the world's bestiary (the campaign's creature definitions), or a person
  present. A person's numbers come from what they do: a fighter (guard, soldier, captain, hunter, scout...) level 3,
  22 health, defence 13, armour 1, 2-6 damage, +3; someone hardy (smith, porter, innkeeper...) level 2, 16, 11, 1-4,
  +1; anyone else 10 health, defence 10, 1-3. The hero does not turn on a companion (refused, no turn taken).
  Anything else (an object) is not this rule's: the turn takes the older path. There is no default foe.
- **Attacking someone** costs their trust (-40) and that of everyone awake there who saw it (-15), on the -100 to 100
  scale dialogue reads (wary below 0); the play screen's relationships list shows it.
- **The start.** The participants are the hero, the companions in the party, and the creature. Initiative is a
  seeded d20 plus each one's initiative bonus; ties go by id. Foes ahead of the hero act before the hero's first
  blow.
- **A blow.** A seeded d20 plus the attacker's accuracy, less any condition penalty (battered 2, wounded 1), against
  the target's defence; a hit deals a seeded roll in the attacker's damage range less the target's armour, at least
  1. The hero's and companions' numbers are their equipment's; a creature's are its definition's. The hero's level
  and attributes count too (progression.md): accuracy + (level - 1) / 3 + the better of the strength and dexterity
  modifiers, damage + the strength modifier, defence 10 + the dexterity modifier + level / 4 (values tuned by the
  balance simulation, RQ-5.3).
- **A heavy blow** (more than two fifths of a party member's maximum health at once) leaves them wounded.
- **Breaking away.** A d20 plus the hero's initiative bonus against 10 plus twice the quickest foe's; on success
  each foe still standing strikes once at disadvantage (a parting blow), and the fight ends; on failure the turn is
  spent.
- **Others' turns.** After the hero acts, everyone whose turn comes before the hero's next acts, each striking the
  first foe standing. Start-of-turn conditions (a stun from a weakness) apply as turns pass.
- **The end.** Every foe down: victory; a person beaten yields (alive), for no experience or spoils; each creature
  earns the experience of each (its `xp_value`, or 25 a level where the
  world gives none), and each loot drop on its seeded chance into the pack. The party down: defeat (stakes.md). Fled: nothing.
- **Abilities.** One of the hero's unlocked abilities, by name ("use Aimed Shot on the wolf", "cast Frost Arrow")
  or from the hotbar, is ready once its cooldown (in the hero's turns) is over and paid for in stamina or mana. What
  it does in a fight is its effects': a health-damage effect is a blow, +1 damage for every 4 points and sharper by
  its attack check's bonus; a heal restores the hero's health; a negative check on an enemy hinders the target's
  blows by that much for its turns. Aimed at a foe outside a fight, a striking ability opens the fight with it. An
  ability that is not ready, or not paid for, is refused in the game's words. Out of a fight an ability is paid for and
  begins its cooldown the same way; its heal heals, what it restores of the hero's own stamina or mana comes back, and
  the rest of what it does (a clue, a rumour) no rule keeps, so the story tells it; a striking one needs a foe to aim
  at. The hotbar holds the hero's active abilities, one to a slot (1 to 10): setting a slot is a turn that takes no
  time and writes no journal entry (`HotbarChanged`).
- **In a fight** the hero strikes ("attack" alone strikes the foe in front of them), breaks away, defends (their
  defence +2 until their next turn), uses an ability, or uses something carried (a potion), which spends their turn
  before the others act; the party's health is the party's, so a heal between blows holds. Leaving, resting,
  waiting, trading, talking it over or picking things up is refused in the game's own words; the turn is counted
  and nothing else changes.
- **Time.** A combat turn takes a minute of in-game time and presses on needs as a standard turn; a lost fight
  takes 8 hours.

- **On the grid** (the tactical routes) the fight is the same fight, seen on the map: each command is a
  structured-action turn whose only token is the campaign revision the player saw. A move spends the hero's
  movement for their turn (60, a fresh allowance each time the turn comes round; a square of open ground costs 10)
  and is the map's change, committed with the turn; an attack is the fight's blow, with the target's cover adding to
  its defence (half +2, full +5) and a blocked line of sight or a target out of reach refused. A refused grid command
  takes no turn. Grid turns tell no narrator: their lines are the game's own.

## State it changes

`CombatAdvanced` (the combat section as the turn leaves it), `RegardChanged` (attacking a person), `AbilityUsed` and
`ResourcesChanged` (an ability's cooldown and cost), `HpChanged`, `CompanionHpChanged`, `ConditionsChanged`
(wounds; battered on defeat), `ExperienceGained` and `LevelReached`, `ItemAdded` (loot), and on defeat
`DefeatRecorded`, `PurseChanged`, `ItemRemoved`, `LocationChanged`, `PresenceChanged`, or `CampaignEnded` in
hardcore; `TurnCounted`, `TimeAdvanced`.

## What the narrator is told

The blows in the order they fell, with what each left; wounds; the end of the fight and what it earned or cost.
The narrator may not add blows, damage or combatants.

## Scenarios

A fight to victory (experience and loot); a lost fight is a setback; hardcore defeat ends the campaign; fleeing
ends the fight with parting blows; a creature the world does not know is not fought by this rule; fighting a person
costs trust, and beaten they yield for nothing; a companion is not turned on; defending raises the hero's guard.

## Out of scope (RQ-2.6 part 2)

Ammunition (now planned: [ammunition.md](ammunition.md)), companion commands mid-fight, reactions on the grid (a blow
at a foe moving out of reach; now planned: [edge-reactions-and-sustain.md](edge-reactions-and-sustain.md)), guards
joining a fight in their town. A turn paid for in action points, in place of one action and 60 movement, is planned in
[action-points.md](action-points.md).

## As built (RQ-7.7 part 2: the fight on the local map)

The local map follows the hero (`session/turn/local_map.py`): arriving at a place the world draws a grid for makes
that place's map instance the campaign's (`LocalMapEntered`, `state.current_map_instance_id`), made on the first
visit with the hero at its arrival square and written in the turn's transaction; a place with no grid clears it.
A fight on that map puts its foes on it (`world/tactical_spatial.py` `foes_take_the_field`): a foe new to the fight
takes the free square nearest the hero, and when the foes have acted (every fight turn but the hero's grid move) a
foe not beside the hero closes in, by the map's own paths. Where a foe stands is the fight's
(`combat_state.participants[*].cell`), so rewind, replay and the state hash cover it; the map keeps only its own
actors, and the grid's view, moves and attacks see the fight's foes standing on it (`foes_on_grid`): a foe blocks the
way, and out of reach it cannot be struck from the grid. The grid names foes by the fight's names
(`actor_names`). The people of a place stand on its map the same way (`people_on_grid`): who is here is the
routines' (`present_npc_state`), so the map never stores them; each stands on an open square off the map's edge, picked
from the map and their id so they keep it between reads, and stands in the hero's way. Not yet: a creature's own
movement allowance (it always reaches the hero when a path exists).

## Planned: combat depth (party.md build step D)

Status: **plan, 2026-12-10, second revision.** The owner asked for it. It is built after the shared rules core
(party.md step C) and the party's steps 0 to 4, once fights with a levelled party have been played. The numbers below
are first values for the balance simulation to tune, not owner decisions.

**Review round 1** (forwarded by the owner, 2026-12-10): approve with refinements. All of them are taken here:
- nerve triggers are one-time events, with an exact difficulty and a fixed order;
- there is an outcome for every mix of ends;
- one rule decides who guards whom;
- targets are chosen every turn;
- distance is between a foe and a party member (**engagement**), not between a foe and the whole party;
- an ability's range comes from its own data;
- falling back moves the whole party;
- companions act by their calling;
- the balance simulation gains new measures.

**The aim.** A party's make-up should matter. A fighter, a scout and a healer should fight differently from three
fighters of the same levels and health.

**Who decides what.**
- **The fight decides**: initiative, targets, nerve, blows, damage, wounds, flight, surrender, experience and loot.
- **Its log records** each decision as an entry: who acted on whom, the roll, whether it hit, the damage, the health
  left, conditions, nerve results and the end. The narrator and the dice read the log.
- **The narrator only phrases the log.** A foe's fear, desperation or readiness to give up is told only from a nerve
  result or the health in the log. The narrator never decides it.

### Where it stands today

- **Nerve.** A creature's `behaviour` (encounters.md) can be `flees_when_hurt`: below 30% of its health it tries once
  to flee (`_behaves`). A `morale` weakness makes a struck foe flee at once, unless it is a boss. A person brought to 0
  always yields. Creature definitions carry a `morale_threshold` (default 35, written by World Forge and by
  inventions), but **no rule reads it**.
- **Targets.** Each foe strikes the first party member standing, in the participants' stored order, which is mostly
  the hero (`default_target_for_actor`). When the hero has allies on the road, every other foe turns on them instead
  (`_target_of`). Companions strike the first foe standing. A party member's `guards` redirects a blow aimed at the
  one they guard (`_guard_of`). Companions are seldom struck, so guarding rarely matters. On the grid, foes close in
  on the hero.
- **Distance.** Text fights have none. Weapons carry a `range` (1, or 4 for the catalog's bow), and the grid's reach
  reads it. Abilities name their attack: `melee_attack`, `ranged_attack`, or a plain `attack`. In text, a bow fights
  exactly as a sword does. (As it was before part 3, which gave text fights distance.)

### Build order within step D

1. **Targets:** foe tactics, companion roles and one guard rule. From here on, companions are struck.
2. **Morale and surrender.**
3. **Distance and ranged combat.** Its readings are scripted in the tests while it is built.
4. **The balance simulation** with the new measures, after each part and again at the end.
5. **The intent model gate** for the new readings, once the mechanics are stable.

### 1. Targets: whom each side strikes

**Foe tactics.** A foe chooses its target by its definition's `tactics`, from a closed list:
- `nearest`: today's rule, and the default;
- `weakest`: the party member with the lowest share of health left;
- `caster`: whoever used an ability or a heal since the foe's last turn, otherwise `nearest`;
- `protect`: it guards its side's leader (the guard rule below), and strikes whoever last struck the leader;
- `pack`: it strikes the same target as the first of its kind standing, as that one chooses this turn;
- `avenge`: it strikes whoever last struck one of its side, otherwise `nearest` (an alpha's, enemies.md section 8).

How the choice is made:
- **Chosen every turn.** A foe chooses at the start of each of its turns, from the fight as it stands. Nothing is
  assigned for the whole fight: a `weakest` foe follows health, and a `caster` foe follows the last ability used.
  Choosing costs nothing, but reaching a new target can cost a turn (section 3: a melee foe not engaged with its
  choice spends the turn engaging).
- **No roll.** The choice reads only the fight's state. Ties go by id.
- **Where tactics come from.** An authored definition names them, and World Forge gets the field. A world that names
  none has them derived from the creature's name and traits, as `behaviour` is today (`derived_behaviour`). A
  person's tactics come from their calling: a fighter is `weakest`; everyone else is `nearest`.

**Companion roles.** Companions no longer strike the first foe standing. Code gives each member a **role**, from their
calling, their weapon and the abilities they hold, as a person's fight numbers come from their calling today:

| Role | Who | What they do on their turn |
|---|---|---|
| `front` | a fighting calling (guard, soldier, hunter...) with a melee weapon | engage and strike the foe attacking the most hurt party member; otherwise the hero's target |
| `ranged` | a weapon tagged `ranged` | stay unengaged, and strike the foe with the least health left |
| `support` | holds a heal (from their companion path, party.md section 5) | heal the party member lowest below half health, with a power that mends if they hold one ([powers.md](powers.md) section 8: it is used before their role is asked); otherwise act by their weapon's role |
| `protector` | a guarding calling (guard, bodyguard, knight...) | guard the most hurt party member below half health, otherwise the hero, and strike whoever attacks the one they guard |
| `keeps_back` | a calling that doesn't fight (merchant, scholar...), with no ranged weapon | stay unengaged and defend (defence +2); strike only a foe engaged with them, or the one the hero tells them to strike |

- A ready, paid-for striking ability from their path is used when its target is in its range.
- **Orders come first.** A standing order (`guard Ines`, `flank`) or a one-turn target (party.md section 3) overrides
  the role for what it names. The rest of the role still applies.
- A member brought to 0 is down, and party.md section 4 and Q-183 decide what follows.

**One guard rule, for both sides.** Every blow is aimed at a target, chosen by tactics, a role, an order or the hero.
After that comes **at most one** redirect:
- If someone on the **target's own side** guards the target, the guard takes the blow. That someone is a companion
  with `guards`, or a foe with `protect` guarding its leader.
- Only the target's side can redirect. A companion's guard and a foe's `protect` can never act on the same blow.
- There are no chains: a blow that has been redirected once is never redirected again.
- If several guard the same target, the first in initiative order takes it. Someone who is down, fled or yielded
  guards no one.
- On the map a companion who guards does it once a round, with +4 defence against that blow
  ([fight-tactics.md](fight-tactics.md), section 7). The next blow goes to its target, or to the next guard. In a text
  fight they take every one.

Today's `_guard_of` is this rule for the party, and `protect` uses the same rule for foes.

**Part 1 built (2026-12-10, `rules/combat/tactics.py`):** a foe chooses at each of its turns by its tactics
(`foe_target`): its author's `tactics`, else a person's by calling (a fighter `weakest`, anyone else `nearest`), else
words in its name and traits (`pack` for wolves and hounds, `caster`, `protect`, `weakest`), else `nearest`; derived
when read, so no definition needs rewriting. A foe that turns on someone new is logged and told ("The Echo Wolf
turns on Ines."). A `caster` foe looks for the hero's ability (now logged as `ability`) or a `heal` entry. Members act
by their role (`member_role`, `member_target`), derived each turn from their calling and the weapon they hold, with a
one-turn target and a guard order first: `front`, `ranged`, `protector` (guards the most hurt below half, else the
hero, and strikes whoever attacks the ward) and `keeps_back` (guarding, +2 defence; strikes only what came for
them). `support` was waiting for a heal on the companion path; [powers.md](powers.md) section 8 gives it one, a power that mends. One guard rule
(`guard_of`) serves both sides in initiative order, once a blow. The leader (`leader`) is the one marked `leads`,
else `leader`, else the highest level. `nearest` is the first party member beside the foe (part 3), else the first
of the party standing.

### 2. Morale: foes break, people surrender

- **The threshold.** Every foe has a nerve threshold: the share of its health at which its nerve is tested. A creature
  takes it from its definition's `morale_threshold`, which is now read. A person takes it from their calling: a
  fighter 25, the hardy 35, anyone else 50.
- **The leader.** The participant its encounter marked `leads` (enemies.md section 12), otherwise a definition marked
  `leader: true`, otherwise the side's highest level (ties by id). A side of one has no leader.
- **Three triggers, each one-time for each foe:**
  - `hurt`: the first time the foe drops below its threshold;
  - `leader`: its side's leader is out (down, fled or yielded);
  - `half`: half of its side, rounded up, is out.

  A young creature (enemies.md section 8) has a fourth, `kin`: the first time one of its own group falls.

  Each trigger tests a given foe at most once in the fight. The triggers already used are kept on the participant
  (`nerve_tests`). A `flees_when_hurt` creature has no `hurt` test: below its threshold it tries to flee anyway, as today (30%, or by its rank: young 50%, elder 15%,
  alpha and champion never; enemies.md section 8). Its
  `leader` and `half` tests still apply.
- **When.** Right after the blow or event that fires a trigger, before the next actor's turn. When one event fires
  triggers for several foes, they are tested in initiative order. When one event fires several triggers for the same
  foe, it makes **one** test, and every trigger fired is marked used.
- **The test.** A seeded d20 named `nerve` (seeded by the fight, the foe and the triggers), plus the foe's level,
  against a difficulty counted **after** the event:
  - start at 12;
  - +2 for each of its side who is out;
  - −2 if its leader still stands. A leader who has just fallen doesn't count, and the leader's own tests never get
    this −2.

  The foe holds on a total at or above the difficulty. The roll is shown as dice (dice.md).
- **Breaking.**
  - A **person** surrenders at once: their status becomes `yielded`, and they are out of the fight, as a person beaten
    to 0 is today. No experience, no spoils. Q-182 applies: the hero lets them go, or finishes them only when asked to
    in words. With the party plan, letting a surrendered person go is a deed that favours `mercy`.
  - A **creature** spends its next turn trying to flee instead of striking, by the flee roll creatures already use
    (`_behaves`): a seeded d20 plus its initiative bonus, against 10 plus twice the best initiative bonus among the
    party still standing. It gets +5 when it is engaged with no one (section 3). If it gets away, it is `fled`. If
    not, it is **cornered**: it fights on, and is never tested and never tries to flee again.
- **Who never breaks.** Bosses (as with the `morale` weakness), the foes of no-escape finales, a definition with
  `behaviour: fearless`, champions, and creatures of a kind that never breaks (undead, constructs, elementals, plants
  and dragons: enemies.md section 6).
- **The end, for every mix.** The fight ends the moment no foe is still fighting, so the last foe to surrender ends it
  at once. Loot comes only from creatures brought down, as today.

| How the foes ended | Outcome | Experience |
|---|---|---|
| all down | victory | every creature down |
| some down, the rest fled or yielded | victory | the creatures down only |
| none down, at least one yielded (the rest fled or yielded) | victory | none |
| all fled | `enemy_fled` | none |

**Part 2 built (2026-12-10, `rules/combat/nerve.py`):** as above. The triggers are checked right after each blow, the
hero's included, and after a broken creature's flight, in initiative order; foes tested later in the same cascade
count those who broke before them (a bandit whose fellow just yielded may test `leader` and `half` at once). A
person's threshold comes from their fighting rank's tag, a creature's from `morale_threshold` (35 when unset). A
creature definition's `tactics`, `rank`, `creature_kind`, `leader` and `traits` now come into the fight. A nerve
test is told from the log ("Pell throws down their weapon and yields.", "The Echo Wolf loses its nerve.", "...turns
at bay") and shown as a die. A person who surrendered is one of Q-182's yielded, as one beaten to 0 is. The fight
ends the moment no foe is still fighting: a victory if one fell or yielded, `foe_fled` if all fled. Tests that read a
fight's experience now make their creatures fearless or switch nerve off, since a lone foe may now flee.

### 3. Distance: engagement, foe by party member

- **Engagement is pair by pair.** Distance is between one foe and one party member, not between a foe and the whole
  party. A foe is **engaged** with the party members it stands beside, and far from everyone else. In text, each foe
  stores this as `engaged`, a list of party member ids. On the grid nothing is stored: engaged means standing in
  adjacent squares. Both modes mean the same thing.

  For example, wolf A is engaged with the hero, and wolf B has gone for Ines. B is engaged with Ines only. The hero's
  sword can't reach B until the hero closes in on it.
- **How a fight starts.**
  - A foe that confronts the party, or a fight the hero opens by attacking: each foe starts engaged with the target
    its tactics choose.
  - A party that saw the foe first (scout ahead, or a ready watch): no one starts engaged.
  - A definition with a `ranged` attack never starts engaged.
- **Blows.**
  - A **melee** blow (a weapon not tagged `ranged`, of range 1 or 2, or a `melee_attack` ability) needs the attacker
    and the target to be engaged with each other.
  - **A melee weapon of range 2** (gear-and-items.md's `polearm`) strikes an engaged foe, like any melee blow. In a
    text fight its range adds nothing more. On the local map's grid it reaches 2 squares: `session/turn/tactical.py`
    takes a melee blow's reach from the weapon's `range` when the weapon isn't `ranged`. Today it reads `range` only
    for a `ranged_attack`, and a melee blow reaches 1.
  - A **ranged** blow (a weapon tagged `ranged`, or a `ranged_attack` ability) reaches anyone, at −2 to hit while the
    attacker is engaged with anyone. The −2 is one of the core's named terms.
  - **An ability's range** comes from its own data. An author's `range` wins. Otherwise `melee_attack` means melee and
    `ranged_attack` means ranged. Otherwise (a plain `attack`, or a spell that names none) it uses the range of the
    weapon in hand. No ability reaches beyond its range.
  - **Thrown weapons and bombs** (gear-and-items.md, Q-220) were built with [ammunition.md](ammunition.md), section 8:
    - a `thrown` weapon's blow is a ranged blow that uses up one of its stack;
    - a `bomb` is a ranged blow at one foe, with no weapon needed and no accuracy bonus, at the bomb's own damage
      (2-6 and up by its rarity, by its price; gear-and-items.md section 8). It is used up whether it hits or not.

    Until this step is built, both are refused without cost, as gear-and-items.md says.
  - A blow the hero can't land is refused in the game's words, and no turn is taken.
  - **Cures for fight conditions.** When this step, or an enemies.md affix, makes a foe inflict `poisoned`,
    `bleeding` or `burning`, an item's cure for it (gear-and-items.md section 8, `cure:<condition>`) is applied here.
    The item rule proposes the cure, and combat applies it in `CombatAdvanced`, since the fight's participants are
    combat's own state. Nothing inflicts those conditions today.
- **The hero's moves,** each taking the hero's turn:
  - **close in**: the hero engages a foe of their choice, with no blow;
  - **charge**: the hero engages and strikes in one turn, for +1 damage, and their defence is −2 until their next
    turn;
  - **fall back**, which repositions the party and is **not an escape**. The whole party falls back together, so the
    formation stays easy to follow. Every engagement ends. Each foe that was engaged strikes one parting blow, at
    disadvantage, at the member it was engaged with. The fight goes on: the party can shoot, or close in again.
- **Why only falling back draws parting blows.** Parting blows come only with falling back and breaking away. A melee
  foe needs a turn to engage again, so without that cost the party could fall back and shoot every turn and never be
  struck.
- **Companions** move by their role. A `front` member engages. `ranged` and `keeps_back` members stay unengaged. A
  member stays engaged until the foe falls, the foe turns to another target, or the party falls back.
- **Foes move.** A melee foe not engaged with its chosen target spends its turn engaging that target, and leaves any
  other engagement without a parting blow: foes don't kite, and the grid has no reactions either. A `ranged` foe stays
  unengaged and shoots.
- **Breaking away** gets +5 when no foe is engaged with any member of the party.
- **Readings:** "charge", "fall back", "close in" and "shoot". The grid keeps its own commands.

**Part 3 built (2026-12-10, `rules/combat/distance.py`):** each foe's row keeps `engaged`; those fighting beside the
hero for a turn of the road (`ally`) stand outside it, as before. A fight starts by `distance.begin`: each foe beside
its tactics' target, no one when the party saw it first (a scout ahead met, a watch that woke the camp), a ranged foe
never, and a foe the hero opened on with a melee blow beside the hero too. A ranged foe is one whose definition's
`attack` is `ranged` or whose tags say `ranged`; a person is one whose name or role is a shooter's (archer,
crossbowman...), and a band's strangers now bring their role into the fight for it. A member or a melee foe whose
target is not beside them spends the turn closing (`engage` in the log: "The Troll closes on you."), a foe leaving
its other engagements; a `keeps_back` member strikes only a foe beside them. A melee blow, or an ability whose reach
is melee, at a foe not beside the hero is refused in the game's words with no turn taken; with no foe named, the
hero's blow goes to one beside them. A ranged blow by anyone engaged takes the named term `Engaged` −2. An ability's
reach is its author's `range` (`melee`, `ranged`, or a number: up to 2 is melee), else its `melee_attack` or
`ranged_attack` check, else the weapon in hand's (`FightEffect.reach`). `close_in`, `charge` (+1 damage; defence −2
until the hero's next turn; a plain blow when already beside the foe; refused with a weapon that shoots) and
`fall_back` (parting blows at disadvantage from each foe beside someone, at the hero if beside them, else the first
beside it) are fight actions; outside a fight, closing in or charging opens the fight as an attack. Breaking away
gets +5 when no foe stands beside any of the party, and draws parting blows only from those beside someone. The
reading is the slot `fight_move` (`close_in`, `charge`, `fall_back`) on an attack, in intent prompt version 15;
"shoot" is a plain attack. On the hero's map the squares answer (`world/tactical_field.py`,
[action-points.md](action-points.md)): the hero's reach is a melee weapon's own `range`, a polearm's 2, through
`distance.melee_reach`; who stands beside whom is read from where they stand, after every command; and foes walk the
squares, so they strike, run up or hold by how far they have to come. Document version 35 stands an open fight's foes
beside every party member standing. Condition cures wait for something that inflicts the conditions.

### What the narrator is told

The log entries, in order: each foe's chosen target ("the wolves turn on Ines"), engagements made and ended, nerve
tests and their results, surrenders and flights, a member's heal or guard, and every blow as today. The narrator phrases
these and may add atmosphere. Its claims are checked against the log by subject (Q-14). It may show fear only where a
nerve test failed or the log's health is low, and it never adds a blow, a surrender or a flight.

### State, gates and scenarios

- **Document version** (party.md's step D row):
  - creature definitions gain `tactics` (derived for those that lack them) and `leader`;
  - participants gain `engaged` and `nerve_tests`;
  - roles are not stored: code derives them each turn from the calling, weapon and abilities.

  The upgrade gives an open fight's foes engagement with every party member standing, which is what a fight means
  today, and no tests used.
- **Changes:** `CombatAdvanced` carries all of it, as the combat section the turn leaves behind. A surrender is the
  participant's status `yielded`. A member's heal is `CompanionHpChanged`, with combat as its owner. There is no new
  change type.
- **Gates:**
  - the RPG suites;
  - the published-world golden: its fights change, and the diff is explained in the commit;
  - the intent model gate for the new readings;
  - the **balance simulation**, which measures, for a party of 1, 2 and 3 with "Companions can die" on: win rate,
    fight length, damage taken by each member, how often each member is the main target, and the rates of surrender,
    flight and member deaths. It also compares parties: a fighter, a scout and a support member against three
    fighters of the same levels and health. The gate holds that the party with a support member loses less health per
    fight, and that no single member takes most of the blows across a run.
- **Part 4 built (2026-12-10, `scripts/rpg_party_balance.py`):** the run fights each level-matched Aurelia creature
  by `nearest`, `weakest`, `avenge` and `caster` in turn, the simulated hero charging a foe not beside them, with a
  party of soldier, scout and scholar (a protector takes the blows aimed at the hero by design, so the run has none).
  It reports win rate, median rounds, lost health by member, the share of the foe's blows at its main target, members
  brought down, and the foe's surrenders and flights. Member deaths wait for party.md step 7 ("Companions can die"),
  and the support comparison for heal picks. Measured: the main target takes 70-81% of a lone foe's blows with one
  member and 60-68% with two or three, so "no single member takes most of the blows" holds for no make-up; this is
  an open question for the owner (current-state.md), and `test_party_balance.py` holds the spread as a ratchet.
- **Scenarios:**
  - a bandit passes its `hurt` test, then fails its `leader` test when the leader falls, and surrenders;
  - one blow that drops the leader and half the band gives each bandit one test, not two;
  - the last bandit surrenders and the fight ends at once, a victory with experience only for the creatures down;
  - a fearless creature never tests its nerve;
  - a creature that breaks and fails to flee is cornered, and is never tested again;
  - `weakest` wolves switch to Ines when her health drops below the hero's, and a `caster` foe goes for the companion
    who healed;
  - a companion guarding the hero takes the wolf's blow, and a bandit protecting its leader takes the hero's. Neither
    blow is redirected twice;
  - a party that scouted first starts unengaged, and the archer shoots twice before the melee foes engage;
  - a hero with a spear on the grid strikes a foe 2 squares away; in a text fight the spear needs the foe engaged;
  - a thrown javelin uses up one of the stack; a flask of oil thrown at an engaged foe hits or misses and is used up;
  - falling back moves the whole party and draws parting blows from the engaged foes only;
  - a sword, or a `melee_attack` ability, can't reach an unengaged foe, and the refusal takes no turn;
  - a scholar member keeps back and defends, and a support member heals the most hurt member below half health.

## Since the Vesper-9 playtest (2026-12-23)

**A look at the fight.** "How is it going?", a look round or a look at a foe in a fight tells how it
stands (`rules/combat/ways_out.how_it_stands`): each foe's state, the hero's side and the points left this turn. It
costs nothing.
