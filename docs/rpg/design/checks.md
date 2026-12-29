# RQ-5.2 Checks: try things outside a fight, see the roll, and fail forward

## What the player experiences

Persuading a guard, sneaking past a camp, climbing a wall, picking a lock or recalling lore is decided by a visible
roll: the screen shows d20 + skill against the difficulty and the margin. Failure changes the situation instead of
stopping the story: the guard grows suspicious, the climb costs time and a scrape, the lock jams but the noise draws
someone.

## Rules

- A check is planned (step 3) when the intent is one of: `persuade`, `intimidate`, `deceive`, `sneak`, `climb`,
  `pick_lock`, `recall_lore`, `search`, `notice`.
- Roll: `d20 (seeded: check.<kind>.<target>) + skill rank + attribute modifier + situational modifiers`
  (conditions, tools, relationship: +2 trusted, −2 hostile).
- Since the shared rules core (party.md step C, `rules/rolls.py`), the bonus is a list of named terms that the dice
  show. The hero's body counts on every check: each condition's `attack_penalty` (battered 2, wounded 1) and fatigue.
  On the body's own checks (`sneak`, `climb`, `pick_lock`), the load also counts (burdened 1, overloaded 3), and on
  `sneak`, the worn armour's `stealth_penalty` (Q-185). Talk and lore checks don't feel the load.
- Difficulty: trivial 5, easy 10, moderate 13 (default), hard 16, very hard 19, heroic 22. The world model can set a
  difficulty for a target (a locked door, a guarded gate); otherwise moderate.
- Outcome by margin: ≥ +5 strong success (extra benefit), ≥ 0 success, −1 to −4 success at a cost (time, HP,
  suspicion, noise), ≤ −5 failure with a consequence. A natural 20 is at least a success; a natural 1 at most a
  success at a cost.
- Retrying the same check on the same target in the same place within two hours has disadvantage, costs its time and
  teaches nothing: no practice and no experience (perks-and-styles.md, 3.3). At a person, two tries are the same unless
  the talk of each names one thing of theirs and the two differ (`CheckResolved.about`,
  `foundation/state/tries_book.py`).
- A first try is practice: a success 10 for moderate, scaled by difficulty; a success at a cost half of that, and so
  does a failure at moderate difficulty or harder. Only a success gives experience.
- **Perks** may act on a check, each where the rule that asks for it says so (`check`'s `second_chance` and
  `quick_work`; perks-and-styles.md, 4.2). In order: the roll with its edges (`try_again`), the first result,
  `second_chance`, the consequence and time of the final result (`quick_work`), practice, the record. What a perk did
  is said inside the roll's own line, since several callers replace the lines after it.

## State it changes

`CheckResolved` (recorded for the outcome card), plus the consequence's changes: `RelationshipChanged`,
`KnowledgeShared`, `LocationChanged`, `ItemAdded`, `HpChanged`, `TimeAdvanced`, `PressureChanged` (noise raises
alertness), `SkillXpGained`.

## What the narrator is told

The check (kind, roll, total, difficulty, margin band) and its consequence. The roll is shown in the outcome card;
the narration describes it.

## Scenarios

Persuade a shopkeeper for a discount (success at a cost: the price drops, relationship −1); sneak past a guard
(strong success); pick a lock and fail (noise raises a pressure); recall lore about a creature (success reveals its
weakness).

## As built (RQ-5.2 part 1)

`rules/checks.py`, on the turn pipeline (mechanic `check`; the grammar's `check` family, and "search" as a
manipulation of the scene). Skills: persuasion (persuade, deceive), intimidation, stealth (sneak, pick a lock),
athletics (climb), investigation (recall lore, search, notice); attributes charisma, strength, dexterity,
intelligence, wisdom (modifier (score - 10) // 2). A target's difficulty is its world record's `check_difficulty`
(a label or a number, or one per kind). Consequences: persuade +10 / +5 / +2 / -5 regard by band; intimidate 0 / -3
/ -5 / -10; deceive 0 / 0 / -2 / -15 (aimed at a crowd or a group, whoever of it is here gives way or does not,
and no one's regard moves); sneak or a lock that fails costs those present 5 or 2 regard; a climb at a
cost or failed costs 3 or 6 health; recalled lore tells a creature's tags and, on a success, its weakness; a search
or notice tells what lies here, and a notice among people overhears the word going about (news-and-reputation.md,
section 7). A search, a notice or a recall won at a cost takes ten minutes more, and says so. What gives a clumsy try away is seen by the awake only. Each check takes 10 minutes (20 where it says
so). `simulation_state.checks` keeps every check of the last two hours and never fewer than the last 20, 60 at most;
a retry is judged against them. While all 60 are recent, every try counts as a repeat. Not yet: the shopkeeper's
discount, the pressure a noise raises, lore as `KnowledgeShared`, the outcome card's roll (RQ-7.2).

## Out of scope

Opposed checks between NPCs, group checks.
