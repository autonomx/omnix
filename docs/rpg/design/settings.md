# Settings: the player tunes how their campaign plays (built 2026-12-07, uncommitted)

Owner decisions: roadmap §7 Q-46 (which settings), Q-47 (changed at any time, as a turn; a hardcore campaign's only
get harder), Q-48 (the New Game wizard's difficulty, economy, combat lethality and world activity become presets).
Rules in `rules/settings.py`; the panel is `web/src/features/rpg/RpgSettingsPanel.tsx`.

## What the player experiences

**More → Settings** opens a panel beside the story. Each setting is a row of choices, grouped: survival needs, time,
danger, economy & growth, the world. The player picks what they want and presses **Apply**: the story shows "Settings
changed: Thirst Off, Time pace Fast.", no game time passes, and the change holds from the next turn. **Undo** takes
it back like any turn. In a hardcore campaign the easier choices are greyed out: its settings only get harder.

A new campaign starts from the wizard's choices: Story difficulty means slow needs, fewer road encounters and easy
checks; Harsh the opposite; a relaxed economy low prices, a strict one high; safe or deadly combat gentle or deadly
blows; a quiet or living world a quiet or busy one. Before settings these choices were saved and read by no rule.

## Rules (deterministic; seeded rolls named by purpose)

| Setting | Choices (Normal first unless named) | What it scales | Where |
|---------|------------------------------------|----------------|-------|
| Hunger, Thirst, Fatigue | Off 0%, Slow 50%, **Normal 100%**, Fast 150% | each need's rise per turn (+1, +2, +1 on a standard turn) | `world_tick._needs` |
| Time pace | Slow 50%, **Normal**, Fast 200% | an ordinary action's minutes: look, wait a while, talk, trade, a check, a search, an ability or free action, each road | `run._paced`, `travel._leg` |
| Hostile encounters (`road_encounters`) | Off, Fewer 50%, **Normal**, More 150% | the chance a dangerous region's creature bars the way (severity above the floor), and a hostile band's (Q-89); planned (enemies.md): also champions (Off: none), while rooms, masters and the hunt are not rolled and stay | `pressures.road_encounter`, `wayside.due` |
| Others' fights | Off, Fewer, **Normal**, More | the chance of coming on others fighting in the wild (encounters.md) | `wayside.due` |
| Damage taken | Gentle 75%, **Normal**, Deadly 125% | each blow that lands on the hero or a companion (at least 1) | `fight._strike` |
| Prices | Low 85%, **Normal**, High 125% | every offer's price, before scarcity, trust and haggling; no reason is told | `trade.price_of` |
| Experience | Slow 50%, **Normal**, Fast 150%, Very fast 200% | every award (quests, fights, discoveries, checks) | `progression.gain` |
| Check difficulty | Easy −2, **Normal**, Hard +2 | every try's difficulty; experience and practice are paid by the try's own difficulty | `checks.check` |
| World activity | Quiet, **Standard**, Busy | the game master's events a day (1, 3, 5) and the world's pressures (50%, 100%, 150% of the hours the clock crosses, at most 12) | `direction.allows`, `world_tick` |
| Travellers, Situations, Game master specials | Off, Fewer, **Normal**, More | the chance of each kind of wayside encounter (encounters.md, Q-89); not a difficulty: a hardcore campaign may change them either way | `wayside.due` |
| Memories per person | 10, 20, **50**, 100, 200 | how many memories of the hero each person keeps (Q-68); lowering it drops nothing until that person next gains one (Q-73); not a difficulty, so a hardcore campaign may change it either way | `people_memory` (memory.md) |

- **A fraction is a seeded chance.** A percentage of a small figure (half of +1 hunger) rises by the whole part and
  by one more on a seeded roll the size of the rest (`settings.scaled`, `setting.<key>|<turn key>`), so a slow need
  rises on about every other turn, the same turns in a replay. Damage, prices, experience and minutes round.
- **A time the action names is not paced.** Sleeping until morning, waiting until evening or for three hours, a lost
  fight's hours and time away keep their length; `Resolution.paced` marks the ordinary ones. Travel paces its own
  roads, so its line names the paced minutes ("the way takes 280 minutes").
- **A change is a turn** (`settings` mechanic, owner `rules/settings.py:change`): the settings named, refused when
  one is not the game's, when nothing differs, or, in a hardcore campaign, when any of them is easier (a larger
  need, damage, price, check or encounter figure is harder; less experience is harder; time pace and world activity
  are neither). Like a wish noted for the game master, it counts no turn of the hero's and takes no time; the game's
  own line, no model call.
- **Defaults are the game as it played.** A setting a campaign does not keep reads as its default; at Normal every
  rule computes exactly what it did before (the published-world golden moved only its document hashes).

## State it changes (StateChange types)

`SettingsChanged` (`settings`: each named setting's new value; the others stand), written to
`simulation_state.campaign_rules.settings`, which the meta section owns beside `hardcore` and `story_quests`. New
campaigns keep every setting from the wizard's choices. Document version 21 (`campaign_state._to_v21_settings`)
gives an older campaign the settings its kept wizard choices name (`state.mechanics.setup_effects`), the defaults
when it kept none.

## What the narrator is told

Nothing: a settings turn is the game's own line. The rules' outcomes it scales (a need's level, a price, a blow) are
told as they always were.

## Scenarios

`src/tests/unit/rpg/test_settings.py` (each setting at its rule, the change and its refusals, the upgrade, the
panel's view) and `src/tests/rpg/playthrough/test_settings.py` (the wizard's Story preset, a change as a turn that
takes no time, thirst Off and time Fast followed by a look, Undo, hardcore refused easier and allowed harder).

## Out of scope

- **How many people a town has** (raised 2026-12-07): Q-26 makes it the world's setting, read when a town is first
  peopled and shared by every campaign of the world. A per-campaign count would reopen Q-26; it is a new question.
- The balance simulation's bands are measured at Normal only.
- The game master is not told the settings; world activity bounds its events, it does not steer them.
