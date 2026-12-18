# Dice on screen: the hero's rolls, shown and rolled by the player

Status: **built, 2026-12-08** (branch `rpg-dice`), all four steps of the build order. The owner decided Q-123 to
Q-127 (roadmap §7). What was built, and where it differs from the plan below, is in "As built" at the end.

Every roll in the game is made by code, seeded from its purpose and the turn (`rules/combat/runtime_core.py`,
`deterministic_roll`; `foundation/core/determinism.py`). Today the player sees a roll only as a line of the game's own
account (`You try to sneak: d20 8 + 1 = 9 against 10, a failure.`), and only for a moment: it is the placeholder while
the storyteller writes, and the narration replaces it. This note puts the hero's rolls on screen as dice. When the
hero's action needs a roll, the game shows what will be rolled and against what, and the player clicks to roll it.

The rule that governs it does not change: code makes the roll and decides what it means; the narrator only phrases
the outcome (roadmap §4).

## What the player experiences

The player types "I slip into the brush past the bandits". Instead of an answer, a dice card appears under the line:

> **Sneak check** · Bonuses: +1 · Difficulty 10 · **[Roll d20]**

Nothing has happened in the world yet: no time has passed, and the player may type something else instead. They click
**Roll d20**. The die tumbles and lands on 8; the card shows `8 + 1 = 9` against 10 and **Failure**. Then the
narration comes in, telling what the failure led to.

In a fight, "I attack the bandit" shows **Attack · +3 · Defense 13**. On the roll, every die of the hero's in that turn
rolls at once: the attack's d20, its damage (shown as its range, `2-7`) if it hits, and initiative if the attack
started the fight. A miss has no damage die. The enemies' rolls are not shown as dice; what they did is in the story
and the fight log as now.

With **Click to roll** off, the action goes straight through, as today, and the dice show on the turn's card already
rolled (animated if animation is on). With **Dice animation** off, the dice appear already landed.

## Owner decisions

| ID | Decision |
|----|----------|
| Q-123 | Every roll the hero makes is shown as a die: checks, foraging, exploring, room hazards, fleeing, and the hero's rolls in a fight (initiative, attack, damage), several at once when a turn has several. The world's rolls stay hidden: whether an encounter comes, loot, sickness, weaving into the main story, people's own goals, site layouts, voices. |
| Q-124 | The player rolls (option B): when the hero's action needs a roll, the game shows it first (what is rolled, the bonus, the difficulty) and the player clicks Roll. The offer costs no turn and no time; typing something else drops it. |
| Q-125 | Only the hero's dice are shown; enemies' rolls are not. |
| Q-126 | The difficulty is shown before the roll. |
| Q-127 | Two display settings: Click to roll (on/off) and Dice animation (on/off). The animation can be turned off. |

Claude's choices inside these, open to change:
- Both settings default to on; Dice animation starts off when the system asks for reduced motion.
- The settings are display preferences kept on the device (as the narration style is, `omnix:rpg:narration-style`),
  not campaign settings: changing one is not a turn, and hardcore's "only harder" (Q-47) does not apply.
- A grid attack (the fight map's click) also shows the roll card when Click to roll is on, so every attack rolls
  the same way.
- Rolls the player did not choose (a room's hazard on entering, initiative when a fight starts) roll with the
  action's own die, with no click of their own.

## Rules

### 1. The roll offer (Q-124, Q-126)

- **When.** A turn request carries `roll_first` when Click to roll is on. If the action's plan rolls (a check,
  foraging, exploring, an attack, fleeing) and `roll_first` is set, the turn stops after planning and returns an
  **offer** instead of resolving. A plan that does not roll (talk, travel, trade) goes through as now, in the same
  request, so typed actions that need no roll cost no extra request.
- **Nothing is saved.** The offer is not a turn: no commit, no turn count, no state revision, no journal entry, no
  undo point, and no time. It rolls nothing, so the number is not known until the click, and asking again gives the
  same offer.
- **What it carries.** The reading as a card (`card_action`, `session/turn/run.py`) with `offered_turn`, and the
  preview:
  - what is rolled, in words (`Sneak check`, `Attack · the bandit`);
  - the die (`d20`);
  - the bonus, as the turn will add it (the skill, the attribute, equipment, conditions and fatigue);
  - the difficulty: a check's (with its retry penalty and the campaign's check setting), or a fight target's defense
    (with cover and guarding).
- **The same numbers as the turn.** The preview is computed by the functions the turn uses: `rules/checks.py` splits
  its difficulty and bonus into a pure `preview`, which `check` calls; combat does the same for accuracy and defense.
  A test holds the preview equal to the resolved roll's bonus and difficulty.
- **The click is the turn.** Roll sends the card turn (`_card_turn`) with the card, as any clicked card is played:
  no model call, the reading planned directly, the roll made then from its usual seed. The card turn already refuses
  a card from an older turn (`stale_card`). The play screen then asks again with the player's line and shows the new
  offer, so a roll is never made against numbers the player did not see.
- **Cards and suggestions.** A clicked suggestion or answer card whose plan rolls is offered the same way when
  `roll_first` is set; Roll then plays it.
- **The storyteller down.** The card turn needs no model, so a shown offer can still be rolled (RQ-8.8).

### 2. The dice on the turn (Q-123, Q-125)

- **`rolls`.** The turn response's presentation gains `rolls`: the hero's rolls in this turn, in order. Each has a
  label, the die (`d20`, or a damage range such as `2-7`), the natural roll, the bonus, the total, what it was against,
  and the result (`strong`, `success`, `cost`, `failure` for a check; hit, miss or critical for an attack).
- **Only the hero's.** Built from the turn's resolution: `CheckResolved`, foraging's and exploring's rolls, the
  hero's entries in the fight (initiative, `attack_roll`, the damage roll, the flee roll). The damage die's own roll
  is added to what the blow returns to the turn, not to the stored fight log. Enemies' rolls and the world's chance
  rolls are never in `rolls`.
- **Nothing new is stored.** `rolls` is presentation, like the outcome card's facts. No new state change and no new
  document version. A reloaded or older turn shows its dice already landed.
- **Redaction.** A roll against a hidden thing (a keeper's secret, an unrevealed thread) shows only what the roll line
  already shows: its kind and its target's public name.

### 3. The play screen

- **The dice card** replaces the plain roll line as the placeholder. On an offer it shows the check, bonus,
  difficulty and Roll; on a turn it shows the dice rolling, then landing, the sum, and the result.
- **The narration waits for the dice.** It streams as now, but the screen shows it once the dice have landed, so the
  story never tells the result before the die does. With animation off it shows at once.
- **Several dice** roll side by side, each labelled (Initiative, Attack, Damage).
- **Settings.** Click to roll and Dice animation sit with the play screen's display choices.
- **Accessibility.** The result is announced to screen readers (`Sneak: rolled 8, plus 1, 9 against 10, failure`);
  the Roll button is a button, reachable by keyboard; with animation off nothing moves.
- **The look is Omnix's own**, in the RPG themes (dark, light, Aurora, Liquid Glass).

## State it changes

None. No `StateChange`, no section, no document version, no mechanic owner. The API gains `roll_first` on the turn
request, the offer response (`roll_offer`, with no turn taken), and `rolls` in the turn's presentation; the generated
contract is regenerated.

## What the narrator is told

Unchanged. The narrator phrases the committed outcome, which already holds the roll's result.

## Gates

- RPG unit tests:
  - an offer saves nothing (turn count and revision unchanged) and carries the card and preview;
  - the preview equals the resolved roll's bonus and difficulty, for a check, a retry, a check setting and an attack
    with cover;
  - a stale offer is refused, and a fresh one is given;
  - a plan that does not roll ignores `roll_first`;
  - `rolls` holds every roll of the hero's in a turn, damage only on a hit, and never an enemy's or a world's roll.
- Web tests: the offer card, Roll, the dice landing on the response's numbers, narration held until they land, both
  settings, reduced motion, the screen reader line.
- The playthrough suite and the published-world golden run with `roll_first` off and are unchanged.
- No model gate: no prompt changes.

## Build order

1. `rolls` in the turn response, the dice card on the turn with its animation, and both settings (Click to roll off
   works end to end).
2. The offer for checks, foraging and exploring, and Roll as the card turn.
3. Fights: the attack and flee offers, initiative and damage dice beside the attack.
4. The grid attack's offer.

## As built (2026-12-08)

All four steps, on branch `rpg-dice`. No new state, change type, mechanic owner or document version.

**The dice.** `rules/dice.py` describes one roll (`die`: label, the die's `low` to `high`, natural, bonus, total,
what it was against and its label, result, and `chosen` for the roll of the hero's chosen action) and what an offer
shows of it (`offered`: never the natural roll or the total). Each rule that rolls for the hero returns its dice
beside its changes: `checks.check` (`CheckOutcome.rolls`, the die equal to `CheckResolved`), `survival.provision`
(foraging), `exploration.explore` and `exploration.hazard_dice` (a room's hazard, rolled by the same
`_hazard_roll` that `room_hazard` uses), and `combat/fight.fight` (`report["rolls"]`: initiative when the fight
begins, the attack and its damage on a hit, a sneak's or parley's check, an ability's blow, breaking away). A blow's
dice are added to what the blow returns after the fight log has kept it, so the stored log is unchanged. The enemies' blows make no dice. `Resolution.rolls` carries them to the turn,
`TurnOutcome.presentation.rolls` (`DiceRoll`) to the screen; the response budget keeps them when it trims a reply.

**The offer.** `session/turn/roll_offer.py`. The turn is resolved as always; when the player's setting asks for the
roll first (`X-Omnix-Rpg-Roll-First: 1`, held for the request like the narration style) and the resolution holds a
`chosen` die, the turn returns the offer instead of committing (`outcome: roll_offered`, `turn_taken: false`):
nothing is saved, no turn is counted, the revision stays. Since every roll is seeded by its purpose and the turn,
asking again gives the same offer, and the roll made on Roll is the one the rule made when it offered. The offer
carries the reading as a card (`offer_card`: a check's card, else the reading's own) marked `rolled` and
`offered_turn`; Roll plays that card (`_card_turn`), which never offers again and refuses a card from an earlier
turn (`stale_card`), after which the play screen sends the line again for a fresh offer. The grid's attack takes
`roll_first` in its body and answers the same way; Roll sends it again without it.

**The play screen.** `RpgDice.tsx`: the offer card (the die, what is rolled, the bonus, what it must beat, Roll),
and the dice tray (each die tumbles for 0.9 s, then lands on the game's roll with its sum, what it was against and
the result; a d20 drawn as one, a damage die named by its range). The tumble's faces are a show; the landing face
is the turn's. The turn's story (narration, people's lines, the outcome card) waits until its dice land, and auto-play
speaks it only then. A screen reader hears each roll in words once it lands. The two settings sit under the
composer (`rpgDiceSettings.ts`, kept on the device: `omnix:rpg:click-to-roll`, `omnix:rpg:dice-animation`); the
animation starts off when the system asks for reduced motion, and the CSS stops moving there too. An offer is shown
with the player's line and falls away when the next turn begins; it is not a turn of the story.

**Claude's choices inside the decisions:**
- **Exploring is never offered, and a search that finds nothing shows no die.** A die for a miss, or an offer
  before searching, would tell the player a hidden place is near. A search that finds a place shows its die.
- **Rolls the player did not choose roll with the action** (a room's hazard on arriving, initiative), as the plan
  says; a journey's arrival shows the hazard's die and, when a creature bars the way, that fight's opening dice.
- **The plan's preview function was not needed.** The plan had a pure `preview` beside each rule; resolving the turn
  and not committing it gives the same numbers by construction, and the playthrough test holds the offer's bonus
  and difficulty equal to the roll that follows.

**Limits:**
- A wayside encounter's road fight (`wayside.open_encounter` confronting the hero) shows no initiative die; its later
  turns show their dice as any fight's.
- An offer is held only on the screen: a reload drops it (nothing was taken).
- Turns from before the dice, and a campaign read again, show no dice: they are not stored.

**Gates (2026-12-08):** RPG unit suite green (with `test_dice.py`, 9 tests); the playthrough suite, 209 tests,
208 passed under two workers and the one failure (`test_game_master.py`, Windows out of socket buffers, WinError
10055, on a machine short of memory) passed when rerun; its new `test_dice.py` holds that an offer saves nothing, is
the same when asked again, rolls to the record and is refused when stale, and that a fight's attack and breaking
away are offered and rolled; the published-world golden unchanged; ruff clean; architecture lint at its
three non-RPG findings; web typecheck clean; the RPG web tests pass (the dice, the offer, the settings, the grid's
offer, the story held until the dice land). `src/test/appearance-contract.test.ts` fails on
`RpgQuestLog.css`, from the commit before, not touched here.

## Terms (party.md step C, 2026-12-10)

A roll's bonus now comes as **named terms** from the shared rules core (`rules/rolls.py`): each die carries `terms`
(`DiceTerm`: label and value, only those that add something), and the offer carries them too. Checks name the
skill, the attribute, trust, conditions, fatigue, and on the body's checks the load and the armour (Q-185). The
hero's blow names their weapon, level, strength or dexterity, weapon skill, an ability's sharpness, flanking, load,
conditions and fatigue. Foraging names wisdom, and exploring names the searching skill. Crafting, work and gathering
name the attribute used, and breaking away names initiative and the +5 for no foe beside you (2026-12-18; until then
these, and checks, showed only the sum). The play screen lists them
under the sum and under the offer's bonus ("Dexterity +2 · Wounded −1"). The bonus is always the sum of its terms, so
a term added later (a helper's "Ines +1") shows wherever it counts.
